"""Exercise the real application process inside a private D-Bus and X11 session."""

import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(os.getenv("DAIMAO_XVFB") == "1", "isolated Xvfb only")
class SessionTest(unittest.TestCase):
    def test_second_launch_controls_existing_window_without_silently_unbinding(self):
        from tests.fixtures_daimao import album

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            root = os.getenv("DAIMAO_TEST_ALBUM") or album(folder / "art")
            env = dict(
                os.environ,
                XDG_RUNTIME_DIR=tmp,
                DAIMAO_ASSETS=str(root),
                NO_AT_BRIDGE="1",
                GIO_USE_VFS="local",
                GTK_USE_PORTAL="0",
                XDG_CURRENT_DESKTOP="Xvfb",
                GSETTINGS_BACKEND="memory",
                XDG_CONFIG_HOME=str(folder / "config"),
            )
            env.pop("DBUS_SESSION_BUS_ADDRESS", None)
            env.pop("WAYLAND_DISPLAY", None)
            result = subprocess.run(
                ["dbus-run-session", "--", sys.executable, __file__, "--exercise"],
                env=env,
                capture_output=True,
                text=True,
                timeout=24,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            for text in ("Traceback", "CRITICAL", "Gtk-WARNING", "Gdk-WARNING"):
                self.assertNotIn(text, result.stderr)


def exercise():
    case = unittest.TestCase()
    sock = Path(os.environ["XDG_RUNTIME_DIR"]) / "daimao/events.sock"
    command = [sys.executable, "-m", "daimao", "run"]

    def windows():
        return subprocess.check_output(
            ["xdotool", "search", "--sync", "--onlyvisible", "--name", "Daimao"],
            text=True,
            timeout=5,
        ).splitlines()

    def launch(*args):
        subprocess.run([*command, *args], timeout=4, check=True)

    proc = subprocess.Popen([*command, "--source", "codex", "--size", "180"])
    try:
        (first,) = windows()
        case.assertTrue(sock.is_socket())
        # Use the same 560 physical pixels as a 224 px Mini at 250% on a
        # 2x GTK display. The existing instance must accept the new size too.
        launch("--source", "codex", "--size", "280")
        geometry = subprocess.check_output(["xdotool", "getwindowgeometry", "--shell", first], text=True)
        case.assertIn(f"WIDTH={280 * int(os.environ.get('GDK_SCALE', 1))}", geometry.splitlines())
        launch("--size", "320")
        case.assertTrue(sock.is_socket(), "resize disconnected Codex")
        launch("--play", "Drum")
        launch("--play", "Dance")
        case.assertTrue(sock.is_socket(), "playing a show disconnected Codex")
        launch("--settings")
        launch("--settings")
        panels = subprocess.check_output(
            ["xdotool", "search", "--sync", "--onlyvisible", "--name", "呆猫 · 任务面板"],
            text=True, timeout=4,
        )
        case.assertEqual(len(panels.splitlines()), 1)
        case.assertEqual(windows(), [first])
        case.assertTrue(sock.is_socket(), "opening settings disconnected Codex")
        launch("--source", "standalone")
        case.assertFalse(sock.exists())
        launch("--source", "dsh")
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(str(sock))
            client.sendall(b'{"source":"dsh","event":"start","session":"demo","turn":"0","seq":1}\n')
        case.assertEqual(windows(), [first])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
    case.assertEqual(proc.returncode, 0)
    case.assertFalse(sock.exists())


if __name__ == "__main__":
    if sys.argv[1:] == ["--exercise"]:
        exercise()
    else:
        unittest.main()
