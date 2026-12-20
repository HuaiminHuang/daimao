"""Offline, opt-in acceptance test for the Linux Codex 0.177.4 TUI."""

import base64
import os
import re
import tempfile
import time
import unittest
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

from daimao.release import LOCAL_ROOT

ASSETS = LOCAL_ROOT
SHEET = ASSETS / "codex/daimao/spritesheet.webp"


@unittest.skipUnless(os.getenv("DAIMAO_CODEX_TUI") == "1", "opt-in Codex TUI")
@unittest.skipUnless(SHEET.is_file(), "local Codex atlas absent")
class CodexTuiTest(unittest.TestCase):
    @contextmanager
    def picker(self, home):
        import pexpect  # pyright: ignore[reportMissingModuleSource]

        binary = Path.home() / (
            ".local/lib/node_modules/@openai/codex/node_modules/@openai/"
            "codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex"
        )
        args = [
            "--unshare-all",
            "--die-with-parent",
            "--clearenv",
            "--ro-bind",
            str(binary),
            "/bin/codex",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--tmpfs",
            "/tmp",
            "--dir",
            "/home/test",
            "--dir",
            "/work",
            "--chdir",
            "/work",
            "--bind",
            str(home),
            "/home/test/.codex",
            "--setenv",
            "HOME",
            "/home/test",
            "--setenv",
            "CODEX_HOME",
            "/home/test/.codex",
            "--setenv",
            "PATH",
            "/bin",
            "--setenv",
            "TERM",
            "xterm-kitty",
            "--setenv",
            "LANG",
            "C.UTF-8",
            "/bin/codex",
            "--no-alt-screen",
            "-c",
            'model_provider="offline"',
            "-c",
            'model_providers.offline={name="Offline", '
            'base_url="http://127.0.0.1:1/v1",wire_api="responses"}',
            "-c",
            "check_for_update_on_startup=false",
        ]
        child = pexpect.spawn(
            "bwrap", args, dimensions=(45, 130), env={"PATH": "/usr/bin:/bin"}, cwd=str(home.parent)
        )

        def step(keys=b""):
            if keys:
                child.send(keys)
            data = bytearray()
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                try:
                    chunk = child.read_nonblocking(65536, timeout=0.7 if data else 5)
                except pexpect.TIMEOUT:
                    break
                data.extend(chunk)
                if b"\x1b[6n" in chunk:
                    child.send(b"\x1b[1;1R")
                if b"\x1b[c" in chunk:
                    child.send(b"\x1b[?62;4c")
            raw = bytes(data)
            text = re.sub(rb"\x1b_G.*?\x1b\\|\x1b\[[0-9;?<>:]*[a-zA-Z~]", b"", raw)
            return text.decode(errors="replace"), raw

        try:
            welcome, _ = step()
            self.assertIn("OpenAI Codex (v0.177.4)", welcome)
            self.assertIn("To get started, describe a task", welcome)
            self.assertNotRegex(welcome.lower(), "sign in|log in|trust|approve")
            command = r"/pets\s+choose or hide the terminal pet"
            self.assertRegex(step(b"/pe")[0], command)
            self.assertRegex(step(b"ts")[0], "› " + command)
            menu, _ = step(b"\r")
            self.assertIn("Select Pet", menu)
            self.assertIn("Type to filter pets", menu)
            yield step
        finally:
            child.close(force=True)

    def assert_preview(self, raw):
        from PIL import Image

        # Kitty sends each PNG in a sequence of base64 chunks.
        chunks = []
        for header, payload in re.findall(rb"\x1b_G([^;]*);([^\x1b]*)\x1b\\", raw):
            if b"a=T" in header:
                chunks = []
            if payload:
                chunks.append(payload)
        self.assertTrue(chunks, "missing Kitty graphics transmission")
        with Image.open(BytesIO(base64.b64decode(b"".join(chunks)))) as image:
            with Image.open(SHEET) as atlas:
                frame = atlas.crop((0, 0, 192, 208))
                self.assertEqual(image.size, frame.size)
                self.assertTrue(
                    image.convert("RGBA").tobytes() == frame.convert("RGBA").tobytes(),
                    "preview differs from the first idle frame",
                )

    def test_custom_pet_preview_selection_and_removal(self):
        self.check_terminal_pack(with_mini=False)

    @unittest.skipUnless((ASSETS / "codex/daimao-mini/spritesheet.webp").is_file(), "Mini atlas absent")
    def test_v3_keeps_terminal_selection_on_v1_and_is_not_a_terminal_fallback(self):
        self.check_terminal_pack(with_mini=True)

    def check_terminal_pack(self, *, with_mini):
        from daimao import pet

        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "codex"
            if with_mini:
                self.assertTrue(pet.install(home, ASSETS, mini=True))
            self.assertTrue(pet.install(home, ASSETS))
            with self.picker(home) as step:
                last, preview = step(b"\x1b[F")  # End
                self.assertIn("› 我呆呆的猫 V0.6", last)
                self.assert_preview(preview)
                selected, graphic = step(b"\r")
                self.assertIn("Ask Codex", selected)
                self.assert_preview(graphic)
            config = home / "config.toml"
            self.assertRegex(config.read_text(), r'(?m)^\[tui\]\n(?:[^\[\n].*\n)*pet = "custom:daimao"$')
            self.assertTrue(pet.uninstall(home))
            if with_mini:
                self.assertTrue(pet.status(home, mini=True))
            self.assertIn('pet = "custom:daimao"', config.read_text())
            with self.picker(home) as step:
                last, _ = step(b"\x1b[F")
                self.assertIn("› Stacky", last)
                self.assertNotIn("我呆呆的猫 V0.6", last)
                self.assertNotIn("呆猫", last)
