import runpy
import unittest
from pathlib import Path


class EncoreTest(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).with_name("encore.py")
        self.assertTrue(path.is_file(), "missing percussion and victory animation")
        self.clips = runpy.run_path(str(path))["CLIPS"]

    def test_neutral_handoffs(self):
        self.assertEqual(set(self.clips), {"Drum", "Gong", "Clear", "Photo"})
        for name, (n, kind, fn) in self.clips.items():
            self.assertEqual(kind, "once")
            for f in (0, n):
                for k, v in fn(f).items():
                    self.assertAlmostEqual(v, 0.0, places=6, msg=(name, k))
            for f in range(n * 2 + 1):
                self.assertEqual(fn(f / 2).keys(), fn(0).keys())

    def test_right_left_call_response_and_unison_finish(self):
        _, _, fn = self.clips["Drum"]
        for t, side, other in [(17, "R", "L"), (24, "L", "R"), (31, "R", "L"), (45, "L", "R")]:
            self.assertEqual(fn(t)["hit" + side], 1.0)
            self.assertLess(fn(t)["hit" + other], 0.3)
            self.assertEqual(fn(t)["drum"], 1.0)
        self.assertEqual(fn(62)["hitL"], 1.0)
        self.assertEqual(fn(62)["hitR"], 1.0)

    def test_gong_wobble_and_surprise(self):
        n, _, fn = self.clips["Gong"]
        self.assertEqual(fn(24)["strike"], 1.0)
        self.assertEqual(fn(24)["gong"], 1.0)
        self.assertGreater(max(fn(i)["wobble"] for i in range(n)), 8)
        self.assertLess(min(fn(i)["wobble"] for i in range(n)), -4)
        self.assertGreater(fn(29)["mouth"], 0.5)

    def test_victory_high_five_and_freeze(self):
        n, _, fn = self.clips["Clear"]
        self.assertGreater(max(fn(i)["jump"] for i in range(n)), 0.1)
        frames = [i for i in range(n) if fn(i)["high"] > 0.95]
        self.assertGreaterEqual(len(frames), 10)
        self.assertGreater(max(fn(i)["winkL"] for i in frames), 0.9)
        self.assertGreater(max(fn(i)["burst"] for i in frames), 0.95)

    def test_photobomb_reveals_ears_then_freezes(self):
        n, _, fn = self.clips["Photo"]
        self.assertEqual(fn(17)["paper"], 1.0)
        self.assertEqual(fn(27)["shutter"], 1.0)
        self.assertGreater(fn(26)["rise"], fn(17)["rise"] + 0.1)
        self.assertEqual(fn(49)["shutter"], 0.0)
        self.assertEqual(fn(56)["paper"], 1.0)
        self.assertGreater(fn(56)["winkR"], 0.9)
        self.assertGreater(fn(56)["burst"], 0.9)
        self.assertGreater(sum(fn(i)["winkR"] > 0.9 for i in range(n)), 11)


if __name__ == "__main__":
    unittest.main()
