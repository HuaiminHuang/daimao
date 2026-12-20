"""Observe the stock Codex TUI pet during one offline Responses turn."""

import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path


class Kitty:
    """Decode the direct PNG transfers emitted by Codex 0.177.x over a PTY."""

    def __init__(self):
        self.pending = b""
        self.payload = bytearray()

    def feed(self, data):
        from PIL import Image

        self.pending += data
        while True:
            start = self.pending.find(b"\x1b_G")
            if start < 0:
                self.pending = self.pending[-2:]
                return
            self.pending = self.pending[start:]
            end = self.pending.find(b"\x1b\\")
            if end < 0:
                return
            header, _, chunk = self.pending[3:end].partition(b";")
            self.pending = self.pending[end + 2:]
            if not chunk:
                continue
            fields = header.split(b",")
            if b"a=T" in fields:
                self.payload.clear()
            self.payload.extend(chunk)
            if b"m=1" not in fields:
                with Image.open(BytesIO(base64.b64decode(self.payload, validate=True))) as image:
                    assert image.format == "PNG" and image.size == (192, 208)
                    yield image.convert("RGBA").tobytes()
                self.payload.clear()


class KittyTest(unittest.TestCase):
    def test_fragmented_png_and_a_second_pose_are_both_preserved(self):
        from PIL import Image

        def sample(color):
            buf = BytesIO()
            image = Image.new("RGBA", (192, 208), color)
            image.save(buf, format="PNG")
            data = base64.b64encode(buf.getvalue())
            return image.tobytes(), (
                b"\x1b_Ga=T,f=100,m=1;" + data[:40] + b"\x1b\\"
                b"\x1b_Gm=0,q=2;" + data[40:] + b"\x1b\\"
            )

        first, a = sample((120, 60, 20, 255))
        second, b = sample((120, 60, 20, 200))
        wire = a + b"text\x1b_Ga=d,d=I,i=3;\x1b\\" + b
        decoder = Kitty()
        frames = []
        for offset in range(0, len(wire), 13):
            frames.extend(decoder.feed(wire[offset:offset + 13]))
        self.assertEqual(frames, [first, second])

    def test_invalid_transfer_cannot_be_counted_as_a_pose(self):
        with self.assertRaises(ValueError):
            list(Kitty().feed(b"\x1b_Ga=T,f=100,m=0;!!!!\x1b\\"))


@unittest.skipUnless(os.getenv("DAIMAO_CODEX_TUI") == "1", "opt-in Codex TUI")
class CodexTurnTest(unittest.TestCase):
    def test_synthetic_atlas_during_an_offline_turn(self):
        from tests.fixtures_daimao import atlas

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            atlas(root)
            self.check_turn(root)

    def test_exported_atlas_during_an_offline_turn(self):
        from daimao.release import LOCAL_ROOT

        if not (LOCAL_ROOT / "codex/daimao/spritesheet.webp").is_file():
            self.skipTest("local Codex atlas absent")
        self.check_turn(LOCAL_ROOT)

    def check_turn(self, root):
        result = offline_turn(root)
        self.assertTrue(result["answer"])
        self.assertEqual(result["initial"], 0)
        for phase in ("working", "review"):
            poses = result[phase]
            self.assertEqual(set(poses), set(range(6)))
            self.assertTrue(all(b == (a + 1) % 6 for a, b in zip(poses, poses[1:])), (phase, poses))
        self.assertEqual(result["final"], 0)


def offline_turn(root):
    from daimao import pet

    binary = Path(os.environ.get("DAIMAO_CODEX_BIN") or Path.home() / (
        ".local/lib/node_modules/@openai/codex/node_modules/@openai/"
        "codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex"
    ))
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        pet.install(home, root)
        # Both the local Responses endpoint and the terminal run inside the
        # same network namespace. Only the temporary pet installation is shared.
        result = subprocess.run(
            [
                "bwrap", "--unshare-all", "--die-with-parent", "--new-session",
                "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin",
                "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home",
                "--dir", "/home/test/.codex", "--dir", "/work", "--chdir", "/work",
                "--ro-bind", binary.resolve(strict=True), "/codex",
                "--ro-bind", home / "pets", "/home/test/.codex/pets",
                "--ro-bind", Path(__file__).resolve(), "/turn.py",
                "python3", "-IB", "/turn.py", "--capture",
            ],
            env=dict(PATH="/usr/bin:/bin", HOME="/home/test", CODEX_HOME="/home/test/.codex",
                     LANG="C.UTF-8", TERM="xterm-kitty"),
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, timeout=30, check=True,
        )
    return json.loads(result.stdout)


def provider(started, finish):
    class Responses(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path != "/v1/responses" or not body["stream"] or "Local sample" not in str(body["input"]):
                self.send_error(400)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()

            def emit(kind, **kwargs):
                event = "response." + kind
                payload = json.dumps(dict(type=event, **kwargs))
                self.wfile.write(f"event: {event}\ndata: {payload}\n\n".encode())
                self.wfile.flush()

            header = dict(id="resp_test", object="response", model=body["model"], created_at=1700000000)
            emit("created", response=dict(header, status="in_progress", output=[]))
            started.set()
            if not finish.wait(12):
                return
            message = dict(id="msg_test", type="message", role="assistant")
            part = dict(type="output_text", text="SAMPLE_OK", annotations=[])
            done = dict(message, status="completed", content=[part])
            emit("output_item.added", output_index=0, item=dict(message, status="in_progress", content=[]))
            emit("output_text.delta", output_index=0, content_index=0, item_id=message["id"], delta=part["text"])
            emit("output_item.done", output_index=0, item=done)
            emit("completed", response=dict(header, status="completed", output=[done]))

    return Responses


def capture():
    import pexpect  # pyright: ignore[reportMissingModuleSource]
    from PIL import Image

    assert Path.home() == Path("/home/test") and [n for _, n in socket.if_nameindex()] == ["lo"]
    home = Path(os.environ["CODEX_HOME"])
    tiles = {}
    with Image.open(home / "pets/daimao/spritesheet.webp") as sheet:
        for row in (0, 7, 8):
            for col in range(6):
                x, y = col * 192, row * 208
                tile = sheet.crop((x, y, x + 192, y + 208)).convert("RGBA")
                tiles[tile.tobytes()] = (row, col)
    assert len(tiles) == 18, "idle, working and review must have identifiable poses"
    started, finish = threading.Event(), threading.Event()
    with ThreadingHTTPServer(("127.0.0.1", 0), provider(started, finish)) as server:
        port = server.server_port
        config = (
            'model_providers.offline={name="Offline",'
            f'base_url="http://127.0.0.1:{port}/v1",wire_api="responses"}}'
        )
        args = [
            "--no-alt-screen", "-c", 'model_provider="offline"', "-c", config,
            "-c", "check_for_update_on_startup=false", "-c", 'tui.pet="custom:daimao"',
        ]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with pexpect.spawn("/codex", args, dimensions=(45, 130)) as child:
                return observe(child, started, finish, tiles)
        finally:
            finish.set()
            server.shutdown()


def observe(child, started, finish, tiles):
    frames = Kitty()
    text = bytearray()
    poses = []
    working, review = [], []
    sent = False
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        raw = child.read_nonblocking(65536, timeout=6)
        if b"\x1b[6n" in raw:
            child.send(b"\x1b[1;1R")
        if b"\x1b[c" in raw:
            child.send(b"\x1b[?62;4c")
        text.extend(raw)
        for pixels in frames.feed(raw):
            if pixels not in tiles:
                raise AssertionError("terminal image differs from the installed V1 atlas")
            row, col = tiles[pixels]
            if poses and poses[-1] == (row, col):
                continue  # A PTY repaint can resend a pose.
            poses.append((row, col))
            if row == 7 and started.is_set() and not finish.is_set():
                working.append(col)
                if len(set(working)) == 6:
                    finish.set()
            elif row == 8 and finish.is_set():
                review.append(col)
            elif row == 0 and review:
                return dict(initial=poses[0][0], working=working, review=review,
                            final=row, answer=b"SAMPLE_OK" in text)
        if not sent and poses and b"To get started" in text:
            # Delimit the paste so the submit key cannot become a newline
            # inside Codex's input burst.
            child.send(b"\x1b[200~Local sample\x1b[201~")
            child.send(b"\r")
            sent = True
    raise AssertionError(
        f"incomplete turn: sent={sent}, request={started.is_set()}, rows={set(poses)}, "
        f"work={working}, review={review}"
    )


if __name__ == "__main__" and sys.argv[1:] == ["--capture"]:
    print(json.dumps(capture()))
