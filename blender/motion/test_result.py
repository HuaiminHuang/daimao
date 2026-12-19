import runpy
import unittest
from pathlib import Path

LIMITS = {
    "jump": (0, 0.28),
    "rise": (-0.16, 0.065),
    "sway": (-0.105, 0.105),
    "lean": (-13, 15),
    "bank": (-8, 8),
    "nod": (-17, 23),
    "tilt": (-18, 18),
    "chin": (-0.09, 0.05),
    "tie": (-17, 17),
    "blink": (0, 1),
    "mouth": (0, 1),
    "mood": (-1, 1),
    "lookY": (-1, 1),
    "squash": (-1, 1),
    "cheer": (0, 1),
    "cover": (0, 1),
    "lookX": (-1, 1),
    "turn": (-15, 15),
    "twist": (-16, 16),
}
for side in "LR":
    for key, bounds in [
        ("ear", (-8, 22)),
        ("fold", (-0.14, 0.86)),
        ("up", (-30, 80)),
        ("out", (-17, 55)),
        ("wave", (-30, 30)),
        ("reach", (-0.05, 0.14)),
    ]:
        LIMITS[key + side] = bounds


class ResultTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).with_name("result.py")
        self.assertTrue(source.exists(), "Missing result motion library")
        self.clips = runpy.run_path(str(source))["CLIPS"]

    def test_half_frames_and_rest_joins(self):
        self.assertEqual(set(self.clips), {"Done", "Error", "Wave"})
        for name, (n, mode, sample) in self.clips.items():
            self.assertEqual(mode, "once")
            neutral = dict.fromkeys(sample(0), 0.0)
            for end, near in [(0, 0.0001), (n, n - 0.0001)]:
                self.assertEqual(sample(end), neutral, name)
                self.assertLess(max(map(abs, sample(near).values())), 1e-6)
            for i in range(n * 2 + 1):
                pose = sample(i / 2)
                self.assertEqual(pose.keys(), neutral.keys())
                for key, value in pose.items():
                    lo, hi = LIMITS[key]
                    self.assertIsInstance(value, float)
                    self.assertTrue(lo <= value <= hi, (name, i / 2, key, value))

    def test_done_spreads_before_lift_and_cushions_one_landing(self):
        n, _, pose = self.clips["Done"]
        self.assertAlmostEqual(n / 24, 2, delta=0.2)
        air = [i for i in range(n) if pose(i)["jump"] > 0]
        self.assertEqual(air, list(range(min(air), max(air) + 1)))
        self.assertLess(min(pose(i)["rise"] for i in range(min(air))), -0.08)
        peak = max(air, key=lambda i: pose(i)["jump"])
        self.assertGreater(pose(peak)["jump"], 0.15)
        self.assertGreater(pose(peak)["mood"], 0.7)
        self.assertGreater(pose(peak)["cheer"], 0.9)
        for side in "LR":
            self.assertTrue(
                any(pose(i)["out" + side] > 25 and pose(i)["up" + side] < 20 for i in range(peak))
            )
            self.assertGreater(pose(peak)["up" + side], 65)
            self.assertGreater(pose(max(air) + 1)["up" + side], 55)
        after = [pose(i)["rise"] for i in range(max(air) + 1, n)]
        self.assertLess(min(after), -0.07)
        self.assertGreater(max(after[after.index(min(after)) :]), 0)
        self.assertGreater(pose(24)["blink"], .98, "Close the eyes through the landing")

    def test_error_keeps_eyes_clear_and_looks_up_with_one_ear_still_low(self):
        n, _, pose = self.clips["Error"]
        poses = [pose(i) for i in range(n)]
        self.assertFalse(any(p.get("cover", 0) for p in poses))
        self.assertLess(max(p["nod"] for p in poses), 14)
        self.assertGreater(sum(abs(p["tilt"]) > 7 and p["lookY"] > .35 and
                               p["blink"] < .1 and max(p["foldL"], p["foldR"]) > .35
                               for p in poses), 5)
        self.assertTrue(any(p["mood"] < -.25 and p["lookY"] < -.35 for p in poses))
        self.assertTrue(any(p["blink"] == 1 for p in poses))

    def test_wave_two_diminishing_sweeps_one_paw(self):
        n, _, pose = self.clips["Wave"]
        turns = []
        for i in range(n):
            p = pose(i)
            self.assertLess(abs(p["upR"]), 15)
            w = p["waveL"]
            if p["upL"] > 45 and abs(w) > 10:
                if not turns or turns[-1] * w < 0:
                    turns.append(w)
                elif abs(w) > abs(turns[-1]):
                    turns[-1] = w
        self.assertEqual(len(turns), 4)
        self.assertLess(abs(turns[-1]), abs(turns[1]))


if __name__ == "__main__":
    unittest.main()
