"""Run in a dedicated Xvfb display: see docs/testing.md."""

import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from daimao.assets import Album
from daimao.motion import Frame
from tests.desktop.fixtures import A, B, packet
from tests.fixtures_daimao import album


@unittest.skipUnless(os.getenv("DAIMAO_XVFB") == "1", "isolated Xvfb only")
class DesktopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.storage.cleanup)
        cls.base = Path(cls.storage.name)
        cls.album = Album(album(cls.base / "art"))

    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("daimao.desktop"), "missing desktop")
        from daimao.desktop import Companion, Gtk  # pyright: ignore[reportAttributeAccessIssue]

        self.Gtk = Gtk
        env = patch.dict(
            os.environ, {"XDG_RUNTIME_DIR": str(self.base), "XDG_CONFIG_HOME": str(self.base / "config")}
        )
        env.start()
        self.addCleanup(env.stop)
        self.pet = Companion(self.album, "standalone", 180)
        self.addCleanup(self.shutdown)
        self.pet.window.move(120, 210)
        self.update()

    def update(self):
        while self.Gtk.events_pending():
            self.Gtk.main_iteration()
        self.pet.refresh()
        self.Gtk.main_iteration_do(False)

    @property
    def frame(self) -> Frame:
        frame = self.pet.frame
        if frame is None:
            self.fail("Companion did not prepare its first frame")
        return frame

    def wait(self, check, timeout=2):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.update()
            if check():
                return
            time.sleep(0.01)
        self.fail(f"timed out: {self.pet.frame} {self.pet.view}")

    def shutdown(self):
        self.pet.close()
        while self.Gtk.events_pending():
            self.Gtk.main_iteration()

    def send(self, **data):
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(str(self.base / "daimao/events.sock"))
            client.sendall(json.dumps(data).encode() + b"\n")

    def wait_for_gtk(self, check, timeout=1):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.Gtk.main_iteration_do(False)
            if check():
                return
            time.sleep(0.002)
        self.fail(f"GTK did not update: {self.pet.frame} {self.pet.view}")

    def test_shown_window_paints_consecutive_poses_without_manual_refresh(self):
        seen = []

        def painted(clock):
            frame = self.frame
            if not seen or frame != seen[-1]:
                seen.append(frame)

        self.pet.window.get_frame_clock().connect("after-paint", painted)
        self.wait_for_gtk(lambda: len(seen) == 8)
        self.assertTrue(all(f.clip == "Idle" for f in seen))
        self.assertEqual([f.number for f in seen], list(range(seen[0].number, seen[0].number + 8)))

    def test_unmapped_window_receives_tasks_without_playing_hidden_frames(self):
        self.pet.bind("dsh")
        self.pet.window.hide()
        self.wait_for_gtk(lambda: not self.pet.window.get_mapped())
        paused = self.pet.frame
        packet = dict(source="dsh", session="one", turn="1")
        self.send(**packet, seq=0, event="start")
        self.send(**packet, seq=1, event="approval_start", id="a")
        self.wait_for_gtk(lambda: self.pet.view.state == "waiting")
        self.assertEqual(self.pet.frame, paused)
        self.pet.window.show()
        self.wait_for_gtk(lambda: self.frame.clip == "WaitingIn")
        self.assertIn("确认", self.pet.label)

    def test_status_changes_before_pose_and_binding_discards_old_sessions(self):
        self.assertFalse((self.base / "daimao/events.sock").exists())
        self.pet.bind("dsh")
        packet = dict(source="dsh", session="other", turn="2")
        self.send(**packet, seq=0, event="start")
        self.wait(lambda: self.frame.clip == "Thinking")
        self.send(**packet, seq=1, event="approval_start", id="x")
        self.wait(lambda: self.pet.view.state == "waiting")
        self.assertIn("确认", self.pet.label)
        self.assertNotEqual(self.frame.clip, "Waiting")
        self.wait(lambda: self.frame.clip == "Waiting")
        self.pet.bind("codex")
        self.send(**packet, seq=3, event="completed")
        self.update()
        self.assertFalse(self.pet.view.connected)
        self.assertEqual(self.pet.label, "")
        self.assertIn(self.frame.clip, ("Waiting", "WaitingOut"))
        self.wait(lambda: self.frame.clip == "WaitingOut")
        self.wait(lambda: self.frame.clip == "Idle")
        self.pet.bind("standalone")
        self.assertFalse((self.base / "daimao/events.sock").exists())

    def test_rebind_returns_the_working_paw_and_ignores_a_late_completion(self):
        self.pet.bind("dsh")
        old = dict(source="dsh", session="one", turn="2")
        self.send(**old, event="start", seq=0)
        self.send(**old, event="tool_start", seq=1, id="job")
        self.wait(lambda: self.frame.clip == "Working" and self.frame.number >= 5)
        self.pet.bind("codex")
        self.send(**old, event="completed", seq=2)
        self.update()
        self.assertEqual(self.frame.clip, "Working")
        self.assertEqual(self.pet.label, "")
        self.send(source="codex", session="two", turn="3", event="start")
        self.wait(lambda: self.pet.view.state == "thinking")
        self.assertEqual(self.pet.label, "Codex · 处理中")
        self.wait(lambda: self.frame.clip == "WorkLand")
        self.wait(lambda: self.frame.clip == "ThinkingIn")
        self.wait(lambda: self.frame.clip == "Thinking")

    def test_rebind_discards_connections_accepted_before_the_switch(self):
        self.pet.bind("codex")
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(str(self.base / "daimao/events.sock"))
            client.sendall(b'{"source":"dsh","event":"start","session":"stale","turn":"0","seq":0}\n')
            self.update()
            self.pet.bind("dsh")
        self.update()
        self.assertFalse(self.pet.view.connected)
        self.send(source="dsh", event="start", session="new", turn="0", seq=0)
        self.send(source="dsh", event="tool_start", session="new", turn="0", seq=1, id="x")
        self.wait(lambda: self.pet.view.state == "working")

    def test_variation_keeps_execution_label_until_approval_then_lands(self):
        self.pet.bind("dsh")
        packet = dict(source="dsh", session="long", turn="0")
        self.send(**packet, event="start", seq=0)
        self.send(**packet, event="tool_start", seq=1, id="job")
        self.wait(lambda: self.frame.clip == "Groove", timeout=4)
        self.assertEqual(self.pet.label, "DSH · 正在执行")
        self.send(**packet, event="approval_start", seq=2, id="ask")
        self.wait(lambda: self.pet.view.state == "waiting")
        self.assertIn("确认", self.pet.label)
        self.assertEqual(self.frame.clip, "Groove")
        self.wait(lambda: self.frame.clip == "WorkOut")
        self.wait(lambda: self.frame.clip == "Waiting")

    def test_real_codex_process_to_desktop(self):
        self.pet.bind("codex")
        for hook, expected in (
            ("UserPromptSubmit", "thinking"),
            ("PreToolUse", "working"),
            ("PermissionRequest", "permission"),
            ("Stop", "stopping"),
        ):
            data = json.dumps(
                dict(session_id="s", turn_id="t", tool_use_id="1", hook_event_name=hook, prompt="SECRET")
            )
            run = subprocess.run(
                [sys.executable, "-I", "daimao/codex.py", "--daimao-codex-v1"],
                input=data,
                text=True,
                capture_output=True,
                timeout=2,
                check=True,
            )
            self.assertEqual(run.stdout + run.stderr, "")
            self.wait(lambda expected=expected: self.pet.view.state == expected)
            self.assertNotIn("SECRET", self.pet.label)
        self.assertNotIn("完成", self.pet.label)

    def test_click_stop_badge_opens_its_session_while_another_keeps_working(self):
        pet = self.pet
        self.wait(lambda: pet.window.get_position() == (120, 210))
        pet.bind("codex")
        for data in (packet(A), packet(B), packet(A, "tool_start", id="call"), packet(B, "stopping")):
            self.send(**data)
        self.wait(lambda: "#2" in pet.label)
        self.wait(lambda: self.frame.clip == "Working")
        self.assertEqual(pet.view.state, "working")
        x, y = pet.window.get_position()
        scale = pet.window.get_scale_factor()
        pet.window.get_display().sync()
        with patch.object(self.Gtk, "show_uri_on_window", return_value=True) as launch:
            point = ["xdotool", "mousemove", str((x + pet.width // 2) * scale), str((y + 19) * scale)]
            subprocess.run([*point, "mousedown", "1"], check=True)
            try:
                self.wait(lambda: pet._link_press == 2, timeout=1)
            finally:
                subprocess.run(["xdotool", "mouseup", "1"], check=True)
            self.wait(lambda: launch.called)
            self.assertEqual(launch.call_args.args[1], "codex://threads/" + B)
            self.assertEqual(launch.call_count, 1)
            self.assertIsNone(pet._press)
            self.assertEqual(pet.view.state, "working")

    def test_real_dsh_sender_to_desktop(self):
        self.pet.bind("dsh")
        subprocess.run(
            [
                "node",
                "--input-type=module",
                "-e",
                """
            import {apply} from './adapters/dsh/index.js'
            import {setTimeout} from 'node:timers/promises'
            const callbacks = {}
            apply({on: (k, v) => callbacks[k] = v})
            const s = {id:'a', header:{}}
            const send = (type,seq,data) => callbacks['session/event'](s,{type,seq,data})
            send('turn/start',0,{turn:0})
            send('tool/call',1,{turn:0,callId:'c'})
            send('approval/asked',2,{id:'a'})
            await setTimeout(120)
        """,
            ],
            check=True,
        )
        self.wait(lambda: self.pet.view.state == "waiting")
        self.send(source="dsh", session="a", turn="0", event="completed", seq=3)
        self.wait(lambda: self.frame.clip == "Done")
        self.assertIn("完成", self.pet.label)

    def test_size_anchors_the_feet_and_draws_at_physical_resolution(self):
        self.wait(lambda: self.pet.window.get_position() == (120, 210))
        before = self.pet.anchor()
        self.pet.resize(320)
        self.wait(lambda: self.pet.window.get_size()[1] >= 320)
        after = self.pet.anchor()
        self.assertLessEqual(max(abs(a - b) for a, b in zip(before, after)), 1)
        pix, shape = self.pet.images.get(Frame("Idle", 1), 320, 2)
        # The synthetic silhouette is 368 by 540 in the 768 px source.
        self.assertEqual(pix.get_device_scale(), (2, 2))
        self.assertAlmostEqual(pix.get_width(), 368 * 640 / 768, delta=3)
        self.assertAlmostEqual(pix.get_height(), 540 * 640 / 768, delta=3)
        self.assertTrue(shape.contains_point(160, 160))
        self.assertFalse(shape.contains_point(11, 11))
        self.assertFalse(shape.contains_point(105, 170))

    def test_zoom_near_top_clamps_to_screen_instead_of_hiding_the_head(self):
        self.pet.window.move(120, 90)
        self.wait(lambda: self.pet.window.get_position() == (120, 90))
        self.pet.resize(320)
        self.wait(lambda: self.pet.window.get_size()[1] >= 320)
        self.assertEqual(self.pet.window.get_position(), (80, 0))

    def test_mouse_passes_through_a_transparent_hole_but_grabs_a_paw(self):
        # Under Xvfb there is no window manager. Hit-testing still occurs on
        # the X server; verify with real pointer events, not only the mask.
        self.wait(lambda: self.pet.window.get_position()[0] == 120)
        x, y = self.pet.window.get_position()
        w, h = self.pet.window.get_size()
        scale = self.pet.window.get_scale_factor()

        def move(u, v, *actions):
            px = round((x + w / 2 + u) * scale)
            py = round((y + h - 180 + v) * scale)
            # --sync waits forever on an already stationary pointer.
            subprocess.run(["xdotool", "mousemove", str(px), str(py), *actions], check=True, timeout=3)
            self.update()

        move(-32, 98, "click", "1")
        self.assertEqual(self.frame.clip, "Idle")
        move(0, 98, "click", "1")
        self.wait(lambda: self.frame.clip == "Pet")
        move(0, 98, "mousedown", "1")
        move(50, 124)
        self.wait(lambda: self.pet.director.dragging)
        subprocess.run(["xdotool", "mouseup", "1"], check=True)
        self.wait(lambda: not self.pet.director.dragging)
        self.assertGreater(self.pet.window.get_position()[0], x + 35)

    def test_album_loaded_without_immediate_unbounded_cache(self):
        for i in range(1, 151):
            self.pet.images.get(Frame("Idle", i), 384, 2)
        self.assertLessEqual(self.pet.images.bytes, 96 * 1024 * 1024)
        self.assertGreater(self.pet.images.bytes, 0)

    def test_second_idle_loop_reuses_every_frame_at_double_scale(self):
        images = self.pet.images
        first = [images.get(Frame("Idle", i), 320, 2)[0] for i in range(1, 151)]
        self.assertLessEqual(images.bytes, 96 * 1024 * 1024)
        for i, image in enumerate(first, 1):
            self.assertIs(images.get(Frame("Idle", i), 320, 2)[0], image)

    def test_click_and_shows_do_not_resolve_a_request(self):
        self.pet.bind("dsh")
        self.send(source="dsh", session="s", turn="0", seq=1, event="start")
        self.send(source="dsh", session="s", turn="0", seq=2, event="approval_start", id="a")
        self.wait(lambda: self.pet.view.state == "waiting")
        self.pet.play("Gong")
        self.wait(lambda: self.frame.clip == "Waiting")
        self.assertEqual(self.pet.view.state, "waiting")


if __name__ == "__main__":
    unittest.main()
