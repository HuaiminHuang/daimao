import os
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fixtures_daimao import album

from daimao.assets import Album
from daimao.motion import Frame


@unittest.skipUnless(os.getenv("DAIMAO_XVFB") == "1", "isolated Xvfb only")
class PanelTest(unittest.TestCase):
    def setUp(self):
        from daimao.desktop import Companion
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=tmp.name, XDG_RUNTIME_DIR=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.tmp = Path(tmp.name)
        self.pet = Companion(Album(album(self.tmp / "art")))
        self.addCleanup(self.pet.window.get_display().sync)
        self.addCleanup(self.pet.close)
        self.assertTrue(hasattr(self.pet, "open_panel"))
        self.panel = self.pet.open_panel()

    def tab(self, title):
        return next(button for button in self.panel.tabs.get_children()
                    if button.get_child().get_text().startswith(title))

    def test_standalone_opens_actions_and_keeps_status_above_three_pages(self):
        p = self.panel
        self.assertTrue(p.search.get_mapped())
        self.assertFalse(p.source.get_mapped())
        self.assertIs(p.get_focus(), p.search)
        self.tab("设置").clicked()
        self.assertTrue(p.now.get_mapped())
        self.assertFalse(p.search.get_mapped())
        for control in (p.source, p.size, p.skin, p.scene):
            self.assertTrue(control.get_mapped())
        self.tab("会话").clicked()
        self.assertTrue(p.now.get_mapped())
        self.assertFalse(p.source.get_mapped())
        self.assertTrue(p.thread_title.get_mapped())
        self.assertIn("Codex", p.thread_title.get_text())
        self.assertFalse(p.preview.get_mapped())
        self.assertNotIn("回车点播", p.message.get_text())
        self.tab("动作").clicked()
        self.assertTrue(p.now.get_mapped())
        self.assertIn("回车点播", p.message.get_text())
        for control in (p.search, p.category, p.play, p.pin, p.mode):
            self.assertTrue(control.get_mapped())

    def test_only_codex_opens_on_sessions_by_default(self):
        from daimao.desktop import Companion

        for source in ("dsh", "codex"):
            with self.subTest(source=source):
                pet = Companion(Album(self.tmp / "art"), source)
                try:
                    p = pet.open_panel()
                    self.assertEqual(p.preview.get_mapped(), source == "codex")
                    self.assertEqual(p.search.get_mapped(), source == "dsh")
                finally:
                    pet.close()

    def test_session_count_and_status_update_without_leaving_settings(self):
        from test_sessions import A, B, packet

        p, pet = self.panel, self.pet
        self.tab("设置").clicked()
        p.source.set_active_id("codex")
        p.source.grab_focus()
        focus = p.get_focus()
        for data in (packet(A), packet(B), packet(B, "stopping")):
            pet.tracker.feed(data, time.monotonic())
        pet.refresh()
        self.wait_for(lambda: pet.label in p.now.get_text())
        self.assertTrue(p.source.get_mapped())
        self.assertIs(p.get_focus(), focus)
        self.assertIn("1", self.tab("会话").get_child().get_text())
        self.tab("会话").clicked()
        self.assertIn("最近记录 1", p.thread_title.get_text())
        pet.tracker.feed(packet(A, "stopping"), time.monotonic())
        self.wait_for(lambda: "最近记录 2" in p.thread_title.get_text())
        self.assertIn("0", self.tab("会话").get_child().get_text())

    def test_reopening_remembers_last_page_even_after_source_change(self):
        self.tab("设置").clicked()
        self.assertIs(self.pet.open_panel(), self.panel)
        self.assertTrue(self.panel.source.get_mapped())
        self.panel.destroy()
        self.pet.bind("codex")
        reopened = self.pet.open_panel()
        self.assertTrue(reopened.source.get_mapped())
        self.assertFalse(reopened.preview.get_mapped())
        self.assertFalse((self.tmp / "daimao/preferences.json").exists())

    def test_ctrl_f_returns_to_action_search_with_filters_intact(self):
        from gi.repository import Gdk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

        p = self.panel
        p.search.set_text("Wave")
        p.category.set_active_id("互动")
        for page in ("会话", "设置"):
            self.tab(page).clicked()
            event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
            event.keyval = Gdk.KEY_f
            event.state = Gdk.ModifierType.CONTROL_MASK
            p.emit("key-press-event", event)
            self.assertTrue(p.search.get_mapped())
            self.assertIs(p.get_focus(), p.search)
            self.assertEqual(p.search.get_text(), "Wave")
            self.assertEqual(p.category.get_active_id(), "互动")

    def test_play_menu_opens_actions_during_task_but_disables_direct_play(self):
        from test_sessions import A, packet

        from daimao.desktop import LABEL

        p, pet = self.panel, self.pet
        self.tab("设置").clicked()
        p.source.set_active_id("codex")
        pet.tracker.feed(packet(A), time.monotonic())
        self.wait_for(lambda: not p.play.get_sensitive())
        x, y = pet.window.get_position()
        scale = pet.window.get_scale_factor()
        subprocess.run(["xdotool", "mousemove", str((x + pet.width // 2) * scale),
                        str((y + LABEL + 130) * scale), "click", "3"], check=True, timeout=3)
        self.wait_for(lambda: pet._popup is not None)
        assert pet._popup is not None
        menu = {item.get_label(): item for item in pet._popup.get_children()}
        self.assertFalse(menu["快捷点播"].get_sensitive())
        self.assertTrue(menu["点播动作"].get_sensitive())
        catalog = {item.get_label(): item for item in menu["点播动作"].get_submenu().get_children()}
        self.assertFalse(catalog["互动"].get_sensitive())
        catalog["打开动作页…"].activate()
        self.assertIs(pet.panel, p)
        self.assertTrue(p.search.get_mapped())
        self.assertFalse(p.play.get_sensitive())

    def test_find_play_and_pin(self):
        p = self.panel
        self.assertIs(self.pet.open_panel(), p)
        p.search.set_text("挥爪")
        self.assertEqual([row.name for row in p.rows if row.get_child_visible()], ["Wave"])
        p.search.emit("activate")
        self.assertIn("Wave", [self.pet.director.advance(self.pet.view, time.monotonic() + i / 30).clip
                                for i in range(18)])
        p.search.set_text("sIde")
        p.pin.clicked()
        self.assertEqual(self.pet.preferences.show, "Side")
        self.assertEqual(self.pet.preferences.mode, "loop")
        p.source.set_active_id("codex")
        self.assertEqual(self.pet.source, "codex")
        p.size.set_active_id("180")
        self.assertEqual(self.pet.size, 180)
        p.destroy()
        self.assertIsNot(self.pet.open_panel(), p)

    def test_change_skin_invalidates_display_and_cache(self):
        pet = self.pet
        frame = Frame("Idle", 1)
        before, shape = pet.images.get(frame, 240, 1)
        self.panel.skin.set_active_id("mint")
        after, new_shape = pet.images.get(frame, 240, 1)
        self.assertNotEqual(bytes(before.get_data()), bytes(after.get_data()))
        self.assertEqual(shape, new_shape)
        self.panel.scene.set_active_id("moon")
        from daimao.preferences import load
        self.assertEqual(load(pet.director.lengths).scene, "moon")
        self.assertEqual(load(pet.director.lengths).skin, "mint")

    def test_codex_rows_open_only_the_selected_thread_and_clear_on_rebind(self):
        from gi.repository import Gtk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]
        from test_sessions import A, B, packet

        p, pet = self.panel, self.pet
        p.source.set_active_id("codex")
        self.tab("会话").clicked()
        with patch.object(Gtk, "show_uri_on_window", return_value=True) as launch:
            for data in (packet(A), packet(B), packet(B, "stopping")):
                pet.tracker.feed(data, time.monotonic())
            pet.refresh()
            p._sync()
            self.assertFalse(launch.called)
            self.assertEqual(pet.view.state, "thinking")
            self.assertFalse(p.play.get_sensitive())
            buttons = p.sessions.get_children()
            self.assertEqual(len(buttons), 2)
            for button in buttons:
                self.assertNotIn(A, button.get_accessible().get_name())
            next(b for b in buttons if "#2" in b.get_accessible().get_name()).clicked()
            self.assertEqual(launch.call_args.args[1], "codex://threads/" + B)
            p.source.set_active_id("dsh")
            self.assertFalse(p.sessions.get_children())
            self.assertEqual(launch.call_count, 1)

    def test_failed_open_yields_to_new_stop_and_permission(self):
        from gi.repository import Gtk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]
        from test_sessions import A, B, packet

        pet = self.pet
        pet.bind("codex")
        for data in (packet(A), packet(B), packet(B, "stopping")):
            pet.tracker.feed(data, time.monotonic())
        pet.refresh()
        with patch.object(Gtk, "show_uri_on_window", return_value=False):
            pet.open_thread(pet.tracker, 2)
        pet.refresh()
        self.assertIn("无法打开", pet.label)
        pet.tracker.feed(packet(A, "permission"), time.monotonic())
        pet.refresh()
        self.assertIn("确认", pet.label)
        self.assertIn("#2", pet.label)
        self.assertEqual(pet._link, 2)

    def wait_for(self, ready):
        from gi.repository import Gtk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

        end = time.monotonic() + 2
        while not ready():
            if time.monotonic() >= end:
                self.fail("panel did not update")
            Gtk.main_iteration_do(False)
            time.sleep(0.005)

    def test_three_codex_rows_fit_without_scrolling(self):
        from test_sessions import A, B, C, packet

        p, pet = self.panel, self.pet
        p.source.set_active_id("codex")
        self.tab("会话").clicked()
        for data in (packet(A), packet(B), packet(C), packet(B, "permission"), packet(C, "stopping")):
            pet.tracker.feed(data, time.monotonic())
        pet.refresh()
        p._sync()
        self.wait_for(lambda: p.sessions.get_children()[-1].get_allocated_height() > 1)
        view = p.sessions.get_parent()
        self.assertGreaterEqual(view.get_allocated_height(), p.sessions.get_allocated_height())

    def test_preview_is_local_to_the_panel_and_can_be_hidden(self):
        from test_sessions import A, B, packet
        from test_thread_index import create_index

        from daimao.state import CodexSessions

        p, pet = self.panel, self.pet
        create_index(self.tmp)
        with patch.dict(os.environ, CODEX_HOME=str(self.tmp)):
            p.source.set_active_id("codex")
            self.tab("会话").clicked()
            assert isinstance(pet.tracker, CodexSessions)
            self.assertFalse(p.preview.get_active())
            p.preview.set_active(True)
            pet.tracker.feed(packet(A), time.monotonic())
            pet.tracker.feed(packet(B), time.monotonic())
            pet.tracker.feed(packet(A, "stopping"), time.monotonic())
            pet.refresh()

            def text():
                return [button.get_accessible().get_name() for button in p.sessions.get_children()]

            self.wait_for(lambda: "检查报表" in str(text()))
            self.assertEqual(len(text()), 2)
            first = next(line for line in text() if "#1" in line)
            self.assertIn("检查报表", first)
            self.assertIn("核对今天的合计", first)
            self.assertNotIn("检查报表", pet.label + repr(pet.view.rows))
            self.assertNotIn("核对今天的合计", str(pet.view))
            p.preview.set_active(False)
            self.assertNotIn("检查报表", str(text()))
            self.assertNotIn("核对今天的合计", str(text()))
            self.assertEqual(len(text()), 2)

    def test_hidden_panel_drops_text_and_ignores_late_lookups(self):
        from test_sessions import A, packet
        from test_thread_index import create_index

        p = self.panel
        create_index(self.tmp)
        with patch.dict(os.environ, CODEX_HOME=str(self.tmp)):
            p.source.set_active_id("codex")
            self.tab("会话").clicked()
            self.pet.tracker.feed(packet(A), time.monotonic())
            p.preview.set_active(True)
            self.wait_for(lambda: any("检查报表" in b.get_accessible().get_name()
                                      for b in p.sessions.get_children()))
            p.hide()
            p._sync()
            self.assertNotIn("检查报表", p.sessions.get_children()[0].get_accessible().get_name())
            p.show()
            p._sync()
            p.source.set_active_id("standalone")
            p.source.set_active_id("codex")
            self.assertFalse(p.sessions.get_children())

    def test_index_opens_only_on_visible_sessions_tab(self):
        from test_sessions import A, packet
        from test_thread_index import create_index

        p, pet = self.panel, self.pet
        create_index(self.tmp)
        with (patch.dict(os.environ, CODEX_HOME=str(self.tmp)),
              patch.object(sqlite3, "connect", wraps=sqlite3.connect) as connect):
            p.source.set_active_id("codex")
            self.tab("会话").clicked()
            p.preview.set_active(True)
            self.tab("动作").clicked()
            pet.tracker.feed(packet(A), time.monotonic())
            self.wait_for(lambda: "1" in self.tab("会话").get_child().get_text())
            self.tab("设置").clicked()
            pet.tracker.feed(packet(A, "stopping"), time.monotonic())
            self.wait_for(lambda: "0" in self.tab("会话").get_child().get_text())
            self.assertFalse(connect.called)
            self.tab("会话").clicked()

            def title():
                return p.sessions.get_children()[0].get_accessible().get_name()

            self.wait_for(lambda: "检查报表" in title())
            self.tab("动作").clicked()
            self.assertNotIn("检查报表", title())

    def test_recent_sessions_scroll_independently_of_actions_and_settings(self):
        from gi.repository import Gtk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]
        from test_sessions import packet

        p = self.panel
        p.source.set_active_id("codex")
        self.tab("会话").clicked()
        for n in range(20):
            self.pet.tracker.feed(packet(str(n)), time.monotonic())
            self.pet.tracker.feed(packet(str(n), "stopping"), time.monotonic())
        self.pet.refresh()
        p._sync()
        self.wait_for(lambda: p.sessions.get_children()[-1].get_allocated_height() > 1)
        sessions = p.thread_scroll.get_vadjustment()
        sessions.set_value(80)
        self.assertEqual(sessions.get_value(), 80)
        self.tab("动作").clicked()
        actions = p.viewport.get_vadjustment()
        self.wait_for(lambda: actions.get_upper() > actions.get_page_size() + 40)
        actions.set_value(40)
        self.tab("设置").clicked()
        extra = Gtk.Label(label="更多设置", height_request=800, visible=True)
        p.settings_box.add(extra)
        settings = p.source.get_ancestor(Gtk.ScrolledWindow).get_vadjustment()
        self.wait_for(lambda: settings.get_upper() > settings.get_page_size() + 120)
        settings.set_value(120)
        self.tab("会话").clicked()
        self.assertEqual(sessions.get_value(), 80)
        self.assertEqual(actions.get_value(), 40)
        self.assertEqual(settings.get_value(), 120)

    def test_keyboard_focus_stays_with_same_thread_during_parallel_updates(self):
        from gi.repository import Gtk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]
        from test_sessions import A, B, packet

        p, pet = self.panel, self.pet
        p.source.set_active_id("codex")
        self.tab("会话").clicked()
        for session in (A, B):
            pet.tracker.feed(packet(session), time.monotonic())
        pet.refresh()
        p._sync()
        selected = next(w for w in p.sessions.get_children() if "#2" in w.get_accessible().get_name())
        selected.grab_focus()
        self.assertIs(p.get_focus(), selected)
        for data in (packet(A, "tool_start", id="cmd"), packet(B, "stopping"), packet(A, "stopping")):
            pet.tracker.feed(data, time.monotonic())
            pet.refresh()
            p._sync()
            self.assertIs(p.get_focus(), selected)
        self.assertIn("已收尾", selected.get_accessible().get_name())
        with patch.object(Gtk, "show_uri_on_window", return_value=False) as launch:
            selected.clicked()
            pet.refresh()
            self.assertEqual(launch.call_args.args[1], "codex://threads/" + B)
            self.assertIn("无法打开", pet.label)
            self.assertNotIn(B, pet.label)

    def test_retarget_interval_and_clear_empty_selection(self):
        p = self.panel
        p.search.set_text("Wave")
        p.mode.set_active_id("interval")
        p.interval.set_value(75)
        p.search.set_text("Dance")
        p.pin.clicked()
        self.assertEqual(self.pet.preferences.mode, "interval")
        self.assertEqual(self.pet.preferences.show, "Dance")
        self.assertEqual(self.pet.preferences.interval, 75)
        p.search.set_text("no-such-show")
        self.assertFalse(p.pin.get_sensitive())
        self.assertFalse(p.play.get_sensitive())

    def test_current_library_groups_and_legacy_filter(self):
        from daimao import panel
        from daimao.desktop import Companion

        self.assertNotIn("Nibble", self.panel.shows)
        self.panel.destroy()
        pet = Companion(Album(album(self.tmp / "new", current=True)))
        self.addCleanup(pet.close)
        p = pet.open_panel()
        self.assertEqual(len(p.rows), 43)
        self.assertNotIn("更多", {panel.group(row.name) for row in p.rows})
        for title, names in [("咬狗尾巴草", ["Nibble"]), ("浇水", ["Bloom"]), ("抛绣球", ["Toss"])]:
            p.search.set_text(title)
            self.assertEqual([row.name for row in p.rows if row.get_child_visible()], names)
        p.search.set_text("")
        p.category.set_active_id("战斗")
        self.assertEqual({row.name for row in p.rows if row.get_child_visible()},
                         {"Boxer", "FanStrike", "Parasol", "Potion", "Dizzy"})
        p.search.set_text("旋伞")
        p.pin.clicked()
        self.assertEqual(pet.director.show, "Parasol")
        self.assertEqual(pet.frame, Frame("Parasol", 1))

    def test_click_through_mat(self):
        from gi.repository import Gtk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

        from daimao.desktop import LABEL

        pet = self.pet
        pet.window.move(50, 70)
        self.panel.scene.set_active_id("meadow")
        while Gtk.events_pending():
            Gtk.main_iteration()
        x, y = pet.window.get_position()
        scale = pet.window.get_scale_factor()
        subprocess.run(["xdotool", "mousemove", str((x + 45) * scale),
                        str((y + LABEL + 220) * scale), "mousedown", "1"], check=True)
        try:
            while Gtk.events_pending():
                Gtk.main_iteration()
            self.assertIsNone(pet._press)
        finally:
            subprocess.run(["xdotool", "mouseup", "1"], check=True)


@unittest.skipUnless(os.getenv("DAIMAO_XVFB") == "1" and os.getenv("DAIMAO_GTK_PLAYLIST"),
                     "opt-in full playlist on isolated Xvfb")
class PlaylistTest(unittest.TestCase):
    def test_panel_plays_every_frame_then_wakes_into_a_pinned_loop(self):
        from daimao.desktop import Companion, GLib  # pyright: ignore[reportAttributeAccessIssue]
        from daimao.motion import SHOWS

        library = Album(Path(os.environ["DAIMAO_GTK_PLAYLIST"]))
        library.check()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=tmp.name, XDG_RUNTIME_DIR=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        pet = Companion(library, "standalone", 280)
        self.addCleanup(pet.close)
        panel = pet.open_panel()
        pet.window.move(40, 120)
        panel.move(430, 40)
        panel.mode.set_active_id("idle")
        scale = pet.window.get_scale_factor()
        self.assertEqual(scale, int(os.getenv("GDK_SCALE", "1")))
        count, total = {"0.4": (21, 2046), "0.5": (43, 6646)}[library.version]
        names = [row.name for row in panel.rows]
        self.assertEqual(len(names), count)
        self.assertEqual(len(set(names)), count)
        names.remove("Sleep")
        names.append("Sleep")

        def choose(name, *, pin=False):
            panel.search.set_text(SHOWS[name])
            row = next(r for r in panel.rows if r.name == name)
            self.assertTrue(row.get_child_visible(), name)
            panel.list.select_row(row)
            button = panel.pin if pin else panel.play
            self.assertTrue(button.get_sensitive(), name)
            button.clicked()

        def frames(name):
            parts = {
                "Side": ("SideIn", "SideRun", "SideRun", "SideLook", "SideOut"),
                "Sleep": ("SleepIn", "Sleep", "SleepOut"),
            }.get(name, (name,))
            return [Frame(clip, i + 1) for clip in parts for i in range(library.lengths[clip])]

        painted = []
        loop = GLib.MainLoop()
        target = 0

        def observe(clock):
            if pet.window.get_mapped() and (not painted or painted[-1][1] != pet.frame):
                painted.append((time.monotonic(), pet.frame, pet.images.bytes))
                if len(painted) > target:
                    loop.quit()

        pet.window.get_frame_clock().connect("after-paint", observe)

        def stop_wait():
            loop.quit()
            return GLib.SOURCE_CONTINUE  # wait_for always removes the timer

        def wait_for(index):
            nonlocal target
            if len(painted) <= index:
                target = index
                timeout = GLib.timeout_add_seconds(18, stop_wait)
                try:
                    loop.run()
                finally:
                    GLib.source_remove(timeout)
                if pet.failed or len(painted) <= index:
                    self.fail(f"playback stopped at {pet.frame}, selection: {panel.selected}")
            return painted[index][1]

        self.assertEqual(wait_for(2).clip, "Idle")
        choose(names[0])
        start = len(painted)
        while wait_for(start).clip == "Idle":
            start += 1
            self.assertLess(start, 90, "first selection did not start")
        index = start
        for pos, name in enumerate(names):
            take = frames(name)
            # Queue each request during the preceding act. Exit Sleep at the
            # seam after one complete cycle, so even SleepOut is checked.
            if name == "Sleep":
                cue = take.index(Frame("Sleep", library.lengths["Sleep"]))
                wait_for(index + cue)
                choose("Wave", pin=True)
            else:
                wait_for(index + len(take) // 2)
                choose(names[pos + 1])
            wait_for(index + len(take) - 1)
            for i, expected in enumerate(take):
                self.assertEqual(painted[index + i][1], expected, f"{name} at step {i + 1}")
            index += len(take)
        self.assertEqual(index - start, total)
        wait_for(index + library.lengths["Wave"])
        for i, expected in enumerate(frames("Wave") + [Frame("Wave", 1)]):
            self.assertEqual(painted[index + i][1], expected)
        self.assertEqual((pet.preferences.mode, pet.preferences.show), ("loop", "Wave"))
        peak = max(cost for _, _, cost in painted)
        self.assertLessEqual(peak, 96 * 1024 * 1024)
        elapsed = painted[index][0] - painted[start][0]
        print(f"V{library.version} {scale}x: {count} shows, {total} frames, "
              f"{total / elapsed:.2f} fps, cache peak {peak / 2**20:.1f} MiB", flush=True)
