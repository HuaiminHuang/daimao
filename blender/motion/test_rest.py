"""Run with python -B test_rest.py."""

import unittest
from pathlib import Path
from runpy import run_path

source = Path(__file__).with_name("rest.py")
CLIPS = run_path(str(source))["CLIPS"] if source.exists() else {}


def samples(name):
    n, _, pose = CLIPS[name]
    return [pose(i / 2) for i in range(2 * n + 1)]


class RestTests(unittest.TestCase):
    def setUp(self):
        self.assertEqual(
            {k: v[1] for k, v in CLIPS.items()},
            {"Idle": "loop", "Look": "once", "SleepIn": "enter", "Sleep": "hold", "SleepOut": "exit"},
        )

    def test_standing_within_rig_limits(self):
        limits = {}
        for names, lo, hi in [
            ("rise", -0.16, 0.065),
            ("sway", -0.105, 0.105),
            ("forward peek", -0.09, 0.09),
            ("lean", -13, 15),
            ("twist", -16, 16),
            ("bank", -8, 8),
            ("breath squash lookX lookY mood", -1, 1),
            ("blink mouth", 0, 1),
            ("nod", -17, 23),
            ("tilt flick", -18, 18),
            ("turn", -32, 32),
            ("chin", -0.09, 0.05),
            ("earL earR", -8, 22),
            ("foldL foldR", -0.14, 0.86),
            ("tie", -17, 17),
            ("upL upR", -30, 80),
            ("outL outR", -17, 55),
            ("reachL reachR", -0.05, 0.14),
            ("waveL waveR", -30, 30),
            ("jump stepL stepR strideL strideR toeL toeR", 0, 0),
        ]:
            for key in names.split():
                limits[key] = lo, hi
        for name in CLIPS:
            poses = samples(name)
            for i, p in enumerate(poses):
                self.assertEqual(p.keys(), poses[0].keys())
                for k, v in p.items():
                    lo, hi = limits[k]
                    self.assertIsInstance(v, float)
                    self.assertTrue(lo <= v <= hi, (name, i / 2, k, v))

    def test_neutral_and_dozing_joins_are_at_rest(self):
        held = CLIPS["Sleep"][2](0)
        for name, (n, mode, pose) in CLIPS.items():
            neutral = dict.fromkeys(pose(0), 0.0)
            self.assertEqual(pose(0), held if mode in ("hold", "exit") else neutral)
            self.assertEqual(pose(n), held if mode in ("hold", "enter") else neutral)
            for t, dt in [(0, 0.001), (n, -0.001)]:
                near = pose(t + dt)
                for k, v in pose(t).items():
                    self.assertAlmostEqual((near[k] - v) / dt, 0, delta=0.0001)

    def test_idle_two_breaths_one_short_blink_and_independent_ears(self):
        frames = samples("Idle")
        self.assertEqual(len(frames), 241)
        b = [p["breath"] for p in frames]
        self.assertEqual(sum(x < 0.3 <= y for x, y in zip(b, b[1:])), 2)
        self.assertLess(max(abs(p["rise"]) for p in frames), 0.03)
        closed = [i for i, p in enumerate(frames) if p["blink"] > 0.01]
        self.assertIn(len(closed), range(8, 16))
        self.assertEqual(closed, list(range(min(closed), max(closed) + 1)))
        self.assertEqual(max(p["blink"] for p in frames), 1)
        self.assertTrue(any(abs(p["earL"] - p["earR"]) > 2 for p in frames))

    def test_eyes_lead_then_half_second_upward_fixation_then_question(self):
        frames = samples("Look")
        first = next(p for p in frames if p["lookX"] < -0.6)
        self.assertEqual((first["turn"], first["twist"]), (0, 0))
        self.assertLess(min(p["turn"] for p in frames), -12)
        up = [i for i, p in enumerate(frames) if p["nod"] < -10 and p["lookY"] > 0.6]
        self.assertGreaterEqual(len(up), 23)
        self.assertEqual(len(up), max(up) - min(up) + 1)
        self.assertTrue(any(abs(p["tilt"]) > 9 and abs(p["lookY"]) < 0.1 for p in frames[max(up) + 1 :]))

    def test_yawn_before_standing_nap_and_two_paw_stretch(self):
        yawn = max(samples("SleepIn"), key=lambda p: p["mouth"])
        self.assertGreater(yawn["mouth"], 0.8)
        self.assertGreater(yawn["blink"], 0.85)
        self.assertLess(yawn["nod"], -5)
        nap = samples("Sleep")
        self.assertTrue(
            all(p["blink"] == 1 and p["nod"] > 10 and p["rise"] > -0.1 and p["mouth"] == 0 for p in nap)
        )
        self.assertGreater(max(p["rise"] for p in nap) - min(p["rise"] for p in nap), 0.015)
        self.assertTrue(
            any(
                min(p["upL"], p["upR"]) > 40 and min(p["outL"], p["outR"]) > 20 and p["rise"] > 0.03
                for p in samples("SleepOut")
            )
        )


if __name__ == "__main__":
    unittest.main()
