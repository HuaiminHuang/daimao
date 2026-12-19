"""Linux event socket owned and polled by the desktop thread."""

import errno
import fcntl
import json
import os
import socket
import stat
import struct
from contextlib import ExitStack
from pathlib import Path
from time import monotonic

from .state import _valid

_NAME = "events.sock"
_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_LIMIT = 4096
_CLIENTS = 64
_BACKLOG = 128
_CREDENTIALS = struct.Struct("iII")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def _decode(data):
    if not data.endswith(b"\n") or data.count(b"\n") != 1:
        return
    try:
        packet = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(packet, dict):
            return
        source = packet.get("source")
        if source in ("codex", "dsh") and _valid(packet, source):
            # JSON escapes can introduce unpaired surrogates even in valid UTF-8.
            for value in packet.values():
                if isinstance(value, str):
                    value.encode("utf-8")
            return packet
    except (ValueError, RecursionError):
        pass


def _directory(path):
    """Walk without following links, creating only the private leaf."""
    fd = os.open(path.anchor, _DIR)
    try:
        for part in path.parent.parts[1:]:
            parent = fd
            fd = os.open(part, _DIR, dir_fd=parent)
            os.close(parent)
        try:
            os.mkdir(path.name, 0o700, dir_fd=fd)
        except FileExistsError:
            pass
        return os.open(path.name, _DIR, dir_fd=fd)
    finally:
        os.close(fd)


def _unlink(directory, node):
    # Keep the inode pinned until after comparison, even if the name was reused.
    try:
        current = os.lstat(_NAME, dir_fd=directory)
        if os.path.samestat(current, os.fstat(node)):
            os.unlink(_NAME, dir_fd=directory)
    except FileNotFoundError:
        pass


def _check_socket(node):
    info = os.fstat(node)
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
        raise FileExistsError("unsafe events.sock")


def _reclaim(directory):
    try:
        node = os.open(_NAME, os.O_PATH | os.O_NOFOLLOW, dir_fd=directory)
    except FileNotFoundError:
        return
    try:
        _check_socket(node)
        with socket.socket(socket.AF_UNIX) as probe:
            probe.setblocking(False)
            if probe.connect_ex(f"/proc/self/fd/{node}") != errno.ECONNREFUSED:
                raise OSError(errno.EADDRINUSE, "events.sock in use")
        _unlink(directory, node)
    finally:
        os.close(node)


class Listener:
    def __init__(self):
        runtime = Path(os.environ.get("XDG_RUNTIME_DIR", ""))
        path = runtime / "daimao" if runtime.is_absolute() else Path(f"/tmp/daimao-{os.getuid()}")
        self.path = path / _NAME
        if len(os.fsencode(self.path)) > 107:
            raise OSError(errno.ENAMETOOLONG, "Unix socket path too long")

        with ExitStack() as stack:
            directory = _directory(path)
            stack.callback(os.close, directory)
            info = os.fstat(directory)
            if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise PermissionError("unsafe daimao directory")
            # Serialize recovery, bind/listen and shutdown without a lock file.
            fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
            _reclaim(directory)
            self._server = stack.enter_context(socket.socket(socket.AF_UNIX))
            self._server.setblocking(False)
            self._server.bind(f"/proc/self/fd/{directory}/{_NAME}")
            node = os.open(_NAME, os.O_PATH | os.O_NOFOLLOW, dir_fd=directory)
            stack.callback(os.close, node)
            _check_socket(node)
            stack.callback(_unlink, directory, node)
            os.chmod(f"/proc/self/fd/{node}", 0o600)
            self._server.listen(_BACKLOG)
            self._stack = stack.pop_all()
        self._pending = {}

    def drain(self) -> list[dict]:
        """Poll older clients first; an incomplete frame never stalls the rest."""
        now = monotonic()
        packets = []
        for client, (deadline, data) in list(self._pending.items()):
            if now >= deadline:
                client.close()
                del self._pending[client]
            else:
                self._read(client, data, packets)

        for _ in range(_CLIENTS):
            try:
                client, _ = self._server.accept()
            except OSError:
                break
            try:
                client.setblocking(False)
                creds = client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, _CREDENTIALS.size)
                if _CREDENTIALS.unpack(creds)[1] != os.getuid():
                    client.close()
                    continue
            except OSError:
                client.close()
                continue
            data = bytearray()
            self._pending[client] = (now + 1.0, data)
            self._read(client, data, packets)
            if len(self._pending) > _CLIENTS:
                client.close()
                del self._pending[client]
        return packets

    def _read(self, client, data, packets):
        # Both observers finish writing immediately. Require EOF so a second
        # frame in a later write cannot slip past the one-frame rule.
        try:
            for _ in range(4):
                chunk = client.recv(_LIMIT + 1 - len(data))
                if not chunk:
                    packet = _decode(data)
                    if packet is not None:
                        packets.append(packet)
                    break
                data.extend(chunk)
                if len(data) > _LIMIT:
                    break
            else:
                return
        except BlockingIOError:
            return
        except OSError:
            pass
        client.close()
        del self._pending[client]

    def _drop_clients(self):
        for client in self._pending:
            client.close()
        self._pending.clear()

    def discard(self):
        """Start a new binding without carrying over half-written packets."""
        self._drop_clients()
        # Linux allows backlog+1 connections. Bound the loop even if senders
        # keep connecting during the switch.
        for _ in range(_BACKLOG + 1):
            try:
                client, _ = self._server.accept()
            except BlockingIOError:
                break
            client.close()

    def close(self):
        self._drop_clients()
        self._stack.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
