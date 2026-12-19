import json
import os
import socket
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from daimao.listener import Listener

START = dict(source="codex", event="start", session="会话", turn="1")
TOOL = dict(source="dsh", event="tool_start", session="s", turn="2", id="x", seq=0)


def line(packet):
    return json.dumps(packet, ensure_ascii=False).encode() + b"\n"


class ListenerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, XDG_RUNTIME_DIR=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.directory = Path(tmp.name) / "daimao"
        self.path = self.directory / "events.sock"

    def connect(self):
        client = socket.socket(socket.AF_UNIX)
        self.addCleanup(client.close)
        client.settimeout(0.5)
        client.connect(str(self.path))
        return client

    def send(self, payload):
        with self.connect() as client:
            client.sendall(payload)

    def test_split_utf8_does_not_block_other_clients(self):
        with Listener() as listener, self.connect() as slow:
            data = line(START)
            split = data.index("会".encode()) + 1
            slow.sendall(data[:split])
            self.send(line(TOOL))
            self.assertEqual(listener.drain(), [TOOL])
            slow.sendall(data[split:])
            slow.shutdown(socket.SHUT_WR)
            self.send(line(START))
            self.send(line(TOOL))
            self.assertEqual(listener.drain(), [START, START, TOOL])
            self.assertEqual(listener.drain(), [])

    def test_reject_trailing_data_even_across_polls(self):
        with Listener() as listener, self.connect() as client:
            client.sendall(line(START))
            self.assertEqual(listener.drain(), [])
            client.sendall(b"secret")
            client.shutdown(socket.SHUT_WR)
            self.send(line(TOOL))
            self.assertEqual(listener.drain(), [TOOL])

    def test_byte_limit_includes_newline(self):
        with Listener() as listener:
            exact = line(START).rjust(4096)
            self.send(b" " + exact)
            self.send(exact)
            self.assertEqual(listener.drain(), [START])

    def test_invalid_input_and_private_fields_never_forwarded(self):
        invalid = [
            b"",
            b"\xff\n",
            b"null\n",
            b"[]\n",
            b"{\n",
            b"[" * 1800 + b"]" * 1800 + b"\n",
            line(START)[:-1],
            line(START) * 2,
            b"\n" + line(START),
            b'{"session":"secret",' + line(START)[1:],
            line(START).replace(b'"1"', b'"\\ud800"'),
            line(dict(START, prompt="secret")),
            line(dict(TOOL, command="secret")),
            line(dict(START, source=[])),
            line(dict(START, source="other")),
            line(dict(START, event="completed")),
            line(dict(START, session="")),
            line(dict(START, turn="界" * 257)),
            line(dict(START, id="secret")),
            line(dict(TOOL, seq=True)),
            line(dict(TOOL, seq=-1)),
        ]
        end = dict(source="codex", event="session_end", session="界" * 256)
        with Listener() as listener:
            for payload in invalid:
                self.send(payload)
            self.send(line(end))
            self.assertEqual(listener.drain(), [end])
            self.assertEqual(list(self.directory.iterdir()), [self.path])

    def test_peer_uid_must_match(self):
        with Listener() as listener:
            self.send(line(START))
            with patch("os.getuid", return_value=os.getuid() + 1):
                self.assertEqual(listener.drain(), [])
            self.send(line(TOOL))
            self.assertEqual(listener.drain(), [TOOL])

    def test_pending_connections_bounded_expire_and_release_descriptors(self):
        def fds():
            return len(os.listdir("/proc/self/fd"))

        before = fds()
        with Listener() as listener:
            clients = [self.connect() for _ in range(80)]
            baseline = fds()
            with patch("daimao.listener.monotonic", return_value=0):
                clients[0].sendall(b"{")
                self.assertEqual(listener.drain(), [])
                self.assertEqual(listener.drain(), [])
                self.assertLessEqual(fds() - baseline, 64)
            with patch("daimao.listener.monotonic", return_value=2):
                self.assertEqual(listener.drain(), [])
                self.assertEqual(clients[0].recv(1), b"")
            for client in clients:
                client.close()
            self.send(line(START))
            self.assertEqual(listener.drain(), [START])
            with self.connect() as pending:
                self.assertEqual(listener.drain(), [])
                listener.close()
                self.assertEqual(pending.recv(1), b"")
        self.assertEqual(fds(), before)

    def test_private_endpoint_and_idempotent_cleanup(self):
        with Listener() as listener:
            self.assertEqual(listener.path, self.path)
            self.assertTrue(self.path.is_socket())
            self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
            self.assertEqual(listener.drain(), [])
        self.assertFalse(self.path.exists())
        with Listener():
            listener.close()
            self.assertTrue(self.path.is_socket())

    def test_duplicate_even_if_path_unlinked(self):
        with Listener():
            with self.assertRaises(OSError):
                Listener()
            self.assertTrue(self.path.is_socket())
            self.path.unlink()
            with self.assertRaises(OSError):
                Listener()

    def test_preserve_live_socket_reclaim_after_crash(self):
        self.directory.mkdir(0o700)
        with socket.socket(socket.AF_UNIX) as other:
            other.bind(str(self.path))
            other.listen()
            before = self.path.stat()
            with self.assertRaises(OSError):
                Listener()
            self.assertTrue(os.path.samestat(before, self.path.stat()))
        with Listener():
            with socket.socket(socket.AF_UNIX) as client:
                client.connect(str(self.path))

    def test_reject_symlinks_public_directory_and_file(self):
        target = self.directory.with_name("target")
        target.mkdir(0o700)
        self.directory.symlink_to(target)
        with self.assertRaises(OSError):
            Listener()
        self.directory.unlink()
        self.directory.mkdir()
        self.directory.chmod(0o777)
        with self.assertRaises(OSError):
            Listener()
        self.directory.chmod(0o700)
        self.path.symlink_to(target / "missing")
        with self.assertRaises(OSError):
            Listener()
        self.assertTrue(self.path.is_symlink())
        self.path.unlink()
        self.path.write_text("keep")
        with self.assertRaises(OSError):
            Listener()
        self.assertEqual(self.path.read_text(), "keep")

    def test_close_preserves_replacement_socket(self):
        with Listener():
            self.path.unlink()
            with socket.socket(socket.AF_UNIX) as other:
                other.bind(str(self.path))
        self.assertTrue(self.path.is_socket())

    def test_replacement_during_bind_is_never_chmodded_or_removed(self):
        bind = socket.socket.bind

        def replace(server, address):
            bind(server, address)
            self.path.unlink()
            self.path.write_text("keep")
            self.path.chmod(0o640)

        with patch.object(socket.socket, "bind", replace):
            with self.assertRaises(OSError):
                with Listener():
                    pass
        self.assertEqual(self.path.read_text(), "keep")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o640)
