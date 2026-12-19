import os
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
