import json
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from daimao import preferences
from daimao.bounce import Flick, Flight


class BouncePreferenceTest(unittest.TestCase):
    def test_opt_in_round_trip_and_rollback(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, XDG_CONFIG_HOME=home):
            path = Path(home) / "daimao/preferences.json"
            path.parent.mkdir(mode=0o700)
            path.write_text('{"bounce":true,"codex_preview":true,"skin":"mint"}')
            enabled = preferences.load({})
            self.assertEqual(enabled.skin, "mint")
            self.assertTrue(enabled.bounce)
            preferences.save(replace(enabled, bounce=False))
            self.assertNotIn("bounce", json.loads(path.read_text()))
            self.assertFalse(preferences.load({}).bounce)
            preferences.save(enabled)
            self.assertEqual(preferences.load({}), enabled)
            for value in (1, "true", None):
                path.write_text(json.dumps({"bounce": value}))
                self.assertIs(preferences.load({}).bounce, False)


class ThrowTest(unittest.TestCase):
    def test_release_uses_only_recent_intentional_motion(self):
        for distance, elapsed, pause in ((50, 200, 0), (80, 40, 90), (6, 3, 0), (60, 0, 0)):
            flick = Flick(0, 0, 0)
            flick.sample(distance, 0, elapsed)
            self.assertIsNone(flick.release(distance, 0, elapsed + pause))
        # A pause, then a quick diagonal flick straddling X11's timestamp wrap.
        flick = Flick(300, 0, 0xFFFFFE00)
        flick.sample(0, 0, 0xFFFFFFF0)
        flick.sample(48, -36, 24)
        self.assertEqual(flick.release(48, -36, 32), (1000, -750))

    def test_horizontal_throw_rises_above_fixed_ground_row_then_lands(self):
        flight = Flight(200, 400, (1400, 0), 240, (120, 261, 1160, 883), 0)
        peaks, peak, squashed = [], 0, False
        for i in range(1, 121):
            moving = flight.advance(i / 60)
            self.assertEqual(flight.y, 400)
            if flight.z > 0:
                peak = max(peak, flight.z)
            elif peak:
                peaks.append(peak)
                peak = 0
            if flight.compression:
                squashed = True
                self.assertEqual(flight.z, 0)
            if not moving:
                break
        else:
            self.fail("still moving after two seconds")
        self.assertTrue(squashed)
        self.assertEqual((flight.z, flight.compression), (0, 0))
        self.assertGreater(flight.x, 320)
        self.assertIn(len(peaks), (2, 3))
        self.assertGreater(peaks[0], 35)
        for high, low in zip(peaks, peaks[1:]):
            self.assertLess(low, high / 2)

    def test_corners_reflect_both_axes_inside_release_monitor(self):
        bounds = (-1500, -600, -240, 120)
        for x, vx in ((-1490, -1800), (-250, 1800)):
            for y, vy in ((-590, -1800), (110, 1800)):
                flight = Flight(x, y, (vx, vy), 180, bounds, 0)
                for i in range(1, 61):
                    active = flight.advance(i / 30)
                    self.assertTrue(-1500 <= flight.x <= -240)
                    self.assertTrue(-600 <= flight.y <= 120)
                    if not active:
                        break
                self.assertLess((flight.x - x) * vx, 0)
                self.assertLess((flight.y - y) * vy, 0)

    def test_no_catch_up_after_hidden_frame_and_switch_off_drops_in_place(self):
        flight = Flight(200, 400, (1400, 900), 240, (120, 261, 1160, 883), 0)
        self.assertTrue(flight.advance(0.10))
        self.assertTrue(flight.advance(180))
        self.assertGreater(flight.z, 10)
        ground = flight.x, flight.y
        flight.settle()
        for i in range(1, 25):
            previous = flight.z
            active = flight.advance(180 + i / 60)
            self.assertEqual((flight.x, flight.y), ground)
            self.assertLessEqual(flight.z, previous)
            if not active:
                break
        else:
            self.fail("switching off did not settle promptly")
        self.assertEqual((flight.z, flight.compression), (0, 0))
