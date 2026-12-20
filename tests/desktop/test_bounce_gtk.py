"""Synthetic frames and X11 input; only run under an isolated Xvfb."""

import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from daimao.assets import Album
from tests.desktop.fixtures import A, B, packet
from tests.desktop.x11 import input_mask
from tests.fixtures_daimao import album


@unittest.skipUnless(os.getenv("DAIMAO_XVFB") == "1", "isolated Xvfb only")
class BounceWindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.album = Album(album(Path(temp.name)))

    def setUp(self):
        from daimao import desktop

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, XDG_RUNTIME_DIR=temp.name, XDG_CONFIG_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)
        self.now = time.monotonic()
        clock = patch.object(desktop, "monotonic", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.Gtk = desktop.Gtk
        self.pet = desktop.Companion(self.album, size=240)
        self.addCleanup(self.pet.close)
        self.w = self.pet.window
        self.scale = self.w.get_scale_factor()
        self.w.move(180, 200)
        self.paint()

    def paint(self, seconds=0.0):
        self.now += seconds
        self.pet.refresh()
        clock = self.w.get_frame_clock()
        frame = clock.get_frame_counter()
        deadline = time.monotonic() + 2
        while clock.get_frame_counter() == frame:
            if time.monotonic() > deadline:
                self.fail("no frame from GTK")
            self.Gtk.main_iteration_do(False)
            time.sleep(0.001)
        self.w.get_display().sync()

    def mouse(self, x, y, *actions):
        s = self.scale
        subprocess.run(["xdotool", "mousemove", str(x * s), str(y * s), *actions], check=True, timeout=3)
        self.paint()

    def throw(self):
        x, y = self.pet.anchor()
        self.mouse(x, y - 100, "mousedown", "1", "sleep", "0.025", "mousemove",
                   str((x + 70) * self.scale), str((y - 100) * self.scale), "mouseup", "1")

    def mask(self):
        return input_mask(self.w.get_window().get_xid(), tuple(n * self.scale for n in self.w.get_size()))

    def box(self, mask):
        bounds = mask.getbbox()
        if not bounds:
            self.fail("empty silhouette")
        return bounds

    def pixels(self):
        import cairo  # pyright: ignore[reportMissingImports]
        from PIL import Image

        w, h = self.w.get_size()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        self.w.draw(cairo.Context(surface))
        return Image.frombytes("RGBA", (w, h), bytes(surface.get_data()), "raw", "BGRA").getchannel("A")

    def test_fast_release_needs_opt_in_and_stops_at_current_ground_on_disable(self):
        self.throw()
        self.paint(0.05)
        self.assertEqual(self.pet.anchor(), (370, 461))
        self.pet.configure(bounce=True)
        self.paint()
        self.assertEqual(self.pet.anchor(), (370, 461))
        self.throw()
        self.paint(0.05)
        x, y = self.pet.anchor()
        self.assertGreater(x, 450)
        self.assertEqual(y, 461)
        self.pet.configure(bounce=False)
        for _ in range(10):
            self.paint(0.05)
            self.assertEqual(self.pet.anchor(), (x, y))
        self.assertEqual(self.w.get_size(), (240, 278))
        self.assertFalse(self.pet.director.dragging)

    def test_top_edge_keeps_original_ground_range_across_zoom_and_toggle(self):
        self.w.move(180, 0)
        self.paint()
        self.pet.configure(bounce=True)
        self.paint()
        self.assertEqual(self.pet.anchor(), (300, 261))
        self.assertEqual(self.w.get_position()[1], 0)
        self.pet.resize(320)
        self.paint()
        self.assertEqual(self.pet.anchor(), (300, 335))
        self.assertEqual(self.w.get_position()[1], 0)
        self.pet.resize(180)
        self.paint()
        self.assertEqual(self.pet.anchor(), (300, 335))
        self.pet.configure(bounce=False)
        self.paint()
        self.assertEqual(self.pet.anchor(), (300, 335))
        self.assertEqual(self.w.get_size(), (240, 218))

    def test_shadow_is_grounded_and_only_painted_body_receives_clicks(self):
        self.pet.configure(bounce=True)
        self.paint()
        self.throw()
        heights = []
        s = self.scale
        for _ in range(18):
            self.paint(0.03)
            mask = self.mask()
            _, top, _, bottom = self.box(mask)
            feet = self.pet.anchor()[1] - self.w.get_position()[1]
            pixels = self.pixels()
            self.assertAlmostEqual(self.box(pixels)[1], top / s, delta=2)
            self.assertFalse(mask.getpixel((120 * s, feet * s)))
            heights.append((bottom - top) / s)
            if len(heights) == 6:
                self.assertLess(bottom / s, feet - 35)
                self.assertTrue(pixels.getpixel((120, feet)))
                self.assertFalse(mask.getpixel((78 * s, top + 80 * s)))
                self.assertTrue(mask.getpixel((120 * s, top + 80 * s)))
        self.assertLess(min(heights), max(heights) - 6)

    def test_grab_stops_at_visible_body_then_follows_the_same_point(self):
        self.pet.configure(bounce=True, scene="moon")
        self.paint()
        self.throw()
        for _ in range(3):
            self.paint(0.05)

        def position():
            x, y = self.w.get_position()
            return x + 120, y + self.box(self.mask())[1] // self.scale + 80

        x, y = position()
        self.mouse(x, y, "mousedown", "1")
        try:
            self.paint(0.05)
            self.assertEqual(position(), (x, y))
            self.mouse(x - 30, y + 20)
            self.paint(0.05)
            self.assertEqual(position(), (x - 30, y + 20))
        finally:
            self.mouse(x - 30, y + 20, "mouseup", "1")

    def test_codex_status_passes_through_then_link_holds_still_for_click(self):

        pet = self.pet
        pet.bind("codex")
        pet.configure(bounce=True)
        self.paint()
        self.throw()
        for data in (packet(A), packet(B), packet(A, "tool_start", id="job")):
            pet.tracker.feed(data, self.now)
        self.paint(0.05)
        self.assertIn("执行", pet.label)
        self.assertGreater(self.box(self.mask())[1] / self.scale, 80)
        pet.tracker.feed(packet(B, "stopping"), self.now)
        self.paint()
        self.assertIn("#2", pet.label)
        x, y = self.w.get_position()
        center = self.box(self.mask())[1] // self.scale + 15
        self.assertGreater(center, 38)
        self.assertLess(center, 90)
        with patch.object(self.Gtk, "show_uri_on_window", return_value=True) as launch:
            self.mouse(x + 120, y + center, "mousedown", "1")
            try:
                self.paint(0.05)
                self.assertEqual(self.w.get_position(), (x, y))
            finally:
                self.mouse(x + 120, y + center, "mouseup", "1")
            self.assertEqual([call.args[1] for call in launch.call_args_list], ["codex://threads/" + B])
        self.paint(0.05)
        self.assertGreater(self.w.get_position()[0], x)
        self.assertEqual(pet.view.state, "working")
