"""Opt-in desktop smoke test. Inspect the private Xvfb frame manually."""

import ctypes
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, contextmanager
from pathlib import Path

OUTPUT = os.environ.get("DAIMAO_CODEX_DESKTOP_OUTPUT")
FILES = ("pet.json", "spritesheet.webp")


@contextmanager
def watch_pack(target):
    # Separate queues let us detect IN_ACCESS without reading file names or logs.
    libc = ctypes.CDLL(None, use_errno=True)
    queues = {}
    with ExitStack() as stack:
        for name in FILES:
            fd = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
            if fd < 0:
                raise OSError(ctypes.get_errno(), "inotify_init1")
            stack.callback(os.close, fd)
            if libc.inotify_add_watch(fd, os.fsencode(target / name), 1) < 0:
                raise OSError(ctypes.get_errno(), "inotify_add_watch")
            queues[fd] = name
        yield lambda: {queues[fd] for fd in select.select(list(queues), [], [], 0)[0]}


@unittest.skipUnless(sys.platform == "linux", "Linux inotify")
class AccessTest(unittest.TestCase):
    def test_capture_entry_loads_without_the_checkout_on_sys_path(self):
        with tempfile.TemporaryDirectory() as temp:
            child = subprocess.run(
                [
                    sys.executable, "-IB", "-S", "-c",
                    "import runpy, sys; capture = runpy.run_path(sys.argv[1])['capture']; "
                    "sys.exit(0 if callable(capture) else 1)",
                    Path(__file__).resolve(),
                ],
                cwd=temp, env={"HOME": temp}, capture_output=True, text=True, timeout=10,
            )
        self.assertEqual(child.returncode, 0, child.stderr)

    def test_only_reports_files_read_after_staging(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            for name in FILES:
                (target / name).write_bytes(b"test input")
            with watch_pack(target) as reads:
                self.assertEqual(reads(), set())
                (target / FILES[0]).read_bytes()
                self.assertEqual(reads(), {"pet.json"})
                (target / FILES[1]).read_bytes()
                self.assertEqual(reads(), set(FILES))


@unittest.skipUnless(OUTPUT, "set DAIMAO_CODEX_DESKTOP_OUTPUT to a private scratch directory")
class CodexDesktopTest(unittest.TestCase):
    def test_pack_and_visible_app_window(self):
        # Only the parent stages the atlas. The isolated capture process
        # loads this same file without access to the package on sys.path.
        from daimao.release import LOCAL_ROOT

        pack = LOCAL_ROOT / "codex/daimao-mini"
        # Chromium puts a Unix socket in TMPDIR. Keep the working directory
        # separate from the proof folder: even a 51-byte output path can
        # exceed Linux's 108-byte sockaddr_un limit after Chromium's suffix.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            home = root / "home"
            target = home / ".codex/pets" / pack.name
            target.mkdir(parents=True)
            for name in FILES:
                shutil.copyfile(pack / name, target / name)
                self.assertTrue((target / name).read_bytes() == (pack / name).read_bytes())
            (root / "run").mkdir(mode=0o700)
            proxy = "http://127.0.0.1:1"
            env = dict(
                PATH="/usr/bin:/bin", HOME=str(home), CODEX_HOME=str(home / ".codex"),
                TMPDIR=temp, LANG="C.UTF-8", SHELL="/bin/sh", NO_AT_BRIDGE="1",
                XDG_RUNTIME_DIR=str(root / "run"), XDG_CONFIG_HOME=str(home / ".config"),
                XDG_DATA_HOME=str(home / ".local/share"), XDG_CACHE_HOME=str(home / ".cache"),
                HTTP_PROXY=proxy, HTTPS_PROXY=proxy, ALL_PROXY=proxy,
                http_proxy=proxy, https_proxy=proxy, all_proxy=proxy, NODE_USE_ENV_PROXY="1",
                NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1",
            )
            with watch_pack(target) as reads:
                result = subprocess.run(
                    [
                        "prlimit", "--core=0", "xvfb-run", "-a",
                        "-s", "-screen 0 1440x960x24 -nolisten tcp",
                        "dbus-run-session", "--", "/usr/bin/python3", "-IB", "-c",
                        "import runpy,sys; runpy.run_path(sys.argv[1])['capture']()",
                        Path(__file__).resolve(),
                    ],
                    env=env, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, timeout=40,
                )
                print("IN_ACCESS:", sorted(reads()))
            self.assertEqual(result.returncode, 0, "Isolated GUI failed")
            self.assertTrue(result.stdout.startswith(b"\x89PNG\r\n\x1a\n"))
            with tempfile.NamedTemporaryFile(dir=OUTPUT, suffix=".png", delete=False) as frame:
                frame.write(result.stdout)
            print("Frame:", frame.name)


def capture():
    import time

    from PIL import ImageGrab

    root = Path.cwd()
    if not Path(os.environ["XAUTHORITY"]).resolve().is_relative_to(root):
        raise SystemExit(10)
    app = subprocess.Popen(
        [
            "/usr/lib/chatgpt/ChatGPT", "--enable-sandbox", f"--user-data-dir={root / 'profile'}",
            "--proxy-server=127.0.0.1:1", "--host-resolver-rules=MAP * ~NOTFOUND",
            "--disable-background-networking", "--disable-quic",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )
    try:
        for _ in range(12):
            time.sleep(1)
            if app.poll() is not None:
                raise SystemExit(11)
        visible = subprocess.run(
            ["xdotool", "search", "--onlyvisible", "--name", "ChatGPT|Codex"],
            stdout=subprocess.DEVNULL,
        )
        if visible.returncode:
            raise SystemExit(12)
        image = ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
        if image.size != (1440, 960) or image.getcolors(16) is not None:
            raise SystemExit(13)
        image.save(sys.stdout.buffer, "PNG")
    finally:
        if app.poll() is None:
            os.killpg(app.pid, signal.SIGTERM)
            try:
                app.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(app.pid, signal.SIGKILL)
                app.wait()
