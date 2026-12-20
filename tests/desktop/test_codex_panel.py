"""Isolated GTK checks for the Codex behavior editor and its private rehearsal."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from time import monotonic
from unittest.mock import patch

from daimao.assets import Album
from daimao.preferences import load
from tests.desktop.fixtures import A, B, C, packet
from tests.fixtures_daimao import album


@unittest.skipUnless(os.getenv("DAIMAO_XVFB") == "1", "isolated Xvfb only")
class CodexPanel(unittest.TestCase):
    def setUp(self):
        from daimao.desktop import Companion

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=tmp.name, XDG_RUNTIME_DIR=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.album = Album(album(Path(tmp.name) / "art"))
        self.pet = Companion(self.album, "codex")
        self.addCleanup(self.pet.close)
        self.panel = self.pet.open_panel()

    def send(self, number, event, **fields):
        self.pet.tracker.feed(packet((A, B, C)[number - 1], event, **fields), monotonic())
        self.pet.refresh()

    def test_hidden_task_does_not_count_as_idle_when_frame_clock_resumes(self):
        pet = self.pet
        pet.window.hide()
        start = monotonic()
        with patch("daimao.motion.uniform", min):
            pet.director.reset(start)
        for second, signal in [(20, packet(A)), (60, packet(A, "stopping")), (63, None)]:
            if signal:
                pet.tracker.feed(signal, start + second)
            with patch("daimao.desktop.monotonic", return_value=start + second):
                pet._poll_if_paused()
        self.assertEqual(pet.view.state, "idle")
        clips = [pet.director.advance(pet.view, start + 63 + i / 30).clip for i in range(230)]
        self.assertEqual(set(clips[:149]), {"Idle"})
        self.assertTrue(any(clip != "Idle" for clip in clips[149:]))

    def test_edit_preview_save_undo_and_restore(self):
        p = self.panel.editor
        p.state.set_active_id("thinking")
        p.mode.set_active_id("fixed")
        p.choices[0].set_active_id("Wave")
        p.text.set_text("正在琢磨")
        before = self.pet.view
        p.preview.clicked()
        self.assertEqual(self.pet.view, before)
        self.assertFalse(self.pet.preferences.reactions)
        self.assertIn("正在琢磨", p.sample.get_text())
        p.save.clicked()
        self.assertEqual(load(self.album.lengths).reactions["thinking"].shows, ("Wave",))
        self.send(1, "start")
        self.assertIn("正在琢磨", self.pet.label)
        self.assertEqual(self.pet.view.rows[0].label, "处理中")
        p.text.set_text("临时")
        p.undo.clicked()
        self.assertEqual(p.text.get_text(), "正在琢磨")
        p.restore.clicked()
        self.assertEqual(load(self.album.lengths).reactions, {})
        self.assertIn("处理中", self.pet.label)

    def test_preview_obeys_permission_and_stop_deadlines_and_stops_when_hidden(self):
        self.pet.open_panel("settings")
        editor = self.panel.editor
        editor.state.set_active_id("permission")
        with patch("daimao.panel.reaction_editor.monotonic", return_value=100) as clock:
            from gi.repository import GLib  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

            def advance(seconds):
                clock.return_value = 100 + seconds
                source = GLib.MainContext.default().find_source_by_id(editor.timer)
                source.set_ready_time(0)
                for _ in range(30):
                    GLib.MainContext.default().iteration(False)
                    if source.get_ready_time() > 0:
                        break
                self.assertGreater(source.get_ready_time(), 0)
                return editor.sample.get_text()

            editor.preview.clicked()
            self.assertIn("处理中", advance(5.1))
            editor.example.set_active_id("mixed")
            clock.return_value = 100
            editor.preview.clicked()
            self.assertIn("收尾", editor.sample.get_text())
            middle = advance(3)
            self.assertIn("可能需要确认", middle)
            self.assertNotIn("收尾", middle)
            self.assertIn("正在执行", advance(5.1))
            self.pet.open_panel("actions")
            self.assertIsNone(editor.timer)

    def test_tasks_from_other_sources_are_unchanged(self):
        p = self.panel.editor
        p.state.set_active_id("thinking")
        p.text.set_text("想一想")
        p.save.clicked()
        self.pet.bind("dsh")
        self.pet.tracker.feed(dict(source="dsh", session="a", turn="t", event="start", seq=1), monotonic())
        self.pet.refresh()
        self.assertIn("处理中", self.pet.label)
        self.pet.bind("codex")
        self.send(1, "start")
        self.assertIn("想一想", self.pet.label)

    def test_bounce_toggle_is_live_and_preserves_codex_settings_and_turn(self):
        self.pet.open_panel("settings")
        self.send(1, "start")
        editor = self.panel.editor
        editor.text.set_text("想一想")
        editor.save.clicked()
        self.assertFalse(self.panel.bounce.get_active())
        tracker = self.pet.tracker
        for enabled in (True, False):
            self.panel.bounce.set_active(enabled)
            self.assertIs(self.pet.preferences.bounce, enabled)
            self.assertIs(self.pet.tracker, tracker)
            self.assertIn("想一想", self.pet.label)
            self.assertEqual(load(self.album.lengths), self.pet.preferences)

    def test_overlap_is_explained_and_rehearsal_never_rebinds(self):
        for number in (1, 2, 3):
            self.send(number, "start")
        self.send(1, "permission")
        self.send(2, "tool_start", id="tool")
        self.send(3, "stopping")
        self.panel._sync()
        detail = self.panel.roles.get_text()
        for expected in ("提示 #1", "动作 #2", "跳转 #3"):
            self.assertIn(expected, detail)
        p = self.panel.editor
        p.example.set_active_id("mixed")
        p.preview.clicked()
        self.assertEqual(self.pet.view.link, 3)
        self.assertIn("收尾", p.sample.get_text())
        p.example.set_active_id("short")
        p.preview.clicked()
        self.assertIn("执行", p.sample.get_text())
        self.assertEqual(self.pet.view.hint, 1)

    def test_duplicate_choices_and_misleading_links_are_not_saved(self):
        p = self.panel.editor
        p.mode.set_active_id("sequence")
        for item in p.choices[:2]:
            item.set_active_id("Wave")
        p.save.clicked()
        self.assertFalse(self.pet.preferences.reactions)
        p.choices[1].set_active_id("Pet")
        p.text.set_text("#2 ↗")
        p.save.clicked()
        self.assertFalse(self.pet.preferences.reactions)
        p.text.set_text("")
        p.save.clicked()
        self.assertEqual(self.pet.preferences.reactions["thinking"].shows, ("Wave", "Pet"))

    def test_installed_hook_path_to_socket_and_three_distinct_targets(self):
        from gi.repository import Gtk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

        import daimao

        hook = Path(daimao.__file__).with_name("codex.py")
        editor = self.panel.editor
        editor.state.set_active_id("permission")
        editor.text.set_text("或需确认")
        editor.save.clicked()
        for n, event in [(1, "UserPromptSubmit"), (2, "UserPromptSubmit"), (3, "UserPromptSubmit"),
                         (1, "PermissionRequest"), (2, "PreToolUse"), (3, "Stop")]:
            payload = dict(hook_event_name=event, session_id=f"01900000-0000-7000-8000-{n:012d}",
                           turn_id="t", tool_use_id="call", prompt="synthetic-private")
            subprocess.run([sys.executable, "-I", str(hook)], input=json.dumps(payload),
                           text=True, check=True, timeout=3)
        self.pet.refresh()
        self.panel._sync()
        self.assertEqual(self.pet.label, "#3 收尾 ↗ · 2会话 · 或需确认")
        self.assertNotIn("synthetic-private", repr(self.pet.view))
        with patch.object(Gtk, "show_uri_on_window", return_value=True) as open_uri:
            self.pet.open_thread(self.pet.tracker, self.pet.view.link)
            self.assertEqual(open_uri.call_args.args[1], "codex://threads/01900000-0000-7000-8000-000000000003")
        self.assertIn("动作 #2", self.panel.roles.get_text())
        self.assertIn("等待", self.panel.roles.get_text())
