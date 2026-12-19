"""Run with python -B test_task.py; frame numbers start at zero."""

import unittest
from pathlib import Path
from runpy import run_path


class TaskMotion(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).with_name("task.py")
        self.assertTrue(source.is_file(), "missing task motion library")
        self.clips = run_path(str(source))["CLIPS"]

    def test_triplets_join_at_rest_and_return_to_lean(self):
        self.assertEqual(
            set(self.clips),
            {
                "ThinkingIn",
                "Thinking",
                "ThinkingOut",
                "WaitingIn",
                "Waiting",
                "WaitingOut",
            },
        )
        for name in ("Thinking", "Waiting"):
            n, a, enter = self.clips[name + "In"]
            length, b, hold = self.clips[name]
            m, c, leave = self.clips[name + "Out"]
            self.assertEqual((a, b, c), ("enter", "hold", "exit"))
            self.assertEqual(length, 60)
            self.assertTrue(8 <= n <= 16 and 8 <= m <= 16)
            neutral = dict.fromkeys(hold(0), 0.0)
            self.assertEqual(enter(0), neutral)
            self.assertEqual(enter(n), hold(0))
            self.assertEqual(hold(length), hold(0))
            self.assertEqual(leave(0), hold(0))
            self.assertEqual(leave(m), neutral)
            for fn, end in ((enter, n), (hold, length), (leave, m)):
                for t, dt in ((0, 0.0001), (end, -0.0001)):
                    nearby = fn(t + dt)
                    for key, value in fn(t).items():
                        self.assertAlmostEqual(
                            (nearby[key] - value) / dt, 0, delta=0.001, msg=(name, t, key)
                        )

    def test_half_frames_stay_in_range_with_feet_planted(self):
        bounds = {
            "cradle": (0, 1),
            "twist": (-16, 16),
            "rise": (-0.16, 0.065),
            "sway": (-0.105, 0.105),
            "lean": (-13, 15),
            "bank": (-8, 8),
            "nod": (-17, 23),
            "tilt": (-18, 18),
            "turn": (-32, 32),
            "chin": (-0.09, 0.05),
            "peek": (-0.09, 0.09),
            "tie": (-17, 17),
            "blink": (0, 1),
            **dict.fromkeys(("breath", "lookX", "lookY", "mood"), (-1, 1)),
        }
        for side in "LR":
            bounds.update(
                {
                    "ear" + side: (-8, 22),
                    "fold" + side: (-0.14, 0.86),
                    "up" + side: (-30, 80),
                    "out" + side: (-17, 55),
                    "reach" + side: (-0.05, 0.14),
                    "wave" + side: (-30, 30),
                }
            )
        for name, (n, _, fn) in self.clips.items():
            for i in range(2 * n + 1):
                pose = fn(i / 2)
                self.assertEqual(pose.keys(), fn(0).keys())
                for k, value in pose.items():
                    lo, hi = bounds[k]
                    self.assertIsInstance(value, float)
                    self.assertTrue(lo <= value <= hi, (name, i / 2, k, value))

    def test_gaze_precedes_single_paw_and_shifts_while_supported(self):
        early = self.clips["ThinkingIn"][2](3)
        self.assertGreater(early["lookX"], 0.4)
        self.assertEqual(early["upR"], 0)
        poses = [self.clips["Thinking"][2](f) for f in range(61)]
        for p in poses:
            self.assertGreater(p["cradle"], 0.92)
            self.assertGreater(p["upR"], 30)
            self.assertLess(p["upL"], 10)
            self.assertLess(p["tilt"], -5)
        self.assertGreater(max(p["lookX"] for p in poses) - min(p["lookX"] for p in poses), 0.5)

    def test_long_holds_keep_round_eyes_when_checking_back(self):
        for name in ("Thinking", "Waiting"):
            poses = [self.clips[name][2](i / 2) for i in range(120)]
            self.assertLess(max(p["blink"] for p in poses), .22, name)

    def test_wait_holds_paws_together_through_a_small_glance(self):
        poses = [self.clips["Waiting"][2](f) for f in range(60)]
        for p in poses:
            self.assertEqual((p["upL"], p["upR"], p["outL"], p["outR"]), (14, 5, -14, -3))
            self.assertGreater(p["lookY"], 0.4)
            self.assertLess(p["nod"], -4)
        self.assertGreater(max(p["lookY"] for p in poses) - min(p["lookY"] for p in poses), .22)
        self.assertGreater(sum(p["blink"] == 0 for p in poses), 40)
        excursion = max(p["rise"] for p in poses) - min(p["rise"] for p in poses)
        self.assertTrue(0.005 < excursion < 0.025)


if __name__ == "__main__":
    unittest.main()
