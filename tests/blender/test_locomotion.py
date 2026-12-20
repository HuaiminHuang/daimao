"""Frame numbers start at zero."""

import unittest

from tests.blender import motion_path

with motion_path():
    from locomotion import CLIPS

LIMITS = {
    "rise": (-0.16, 0.065),
    "sway": (-0.105, 0.105),
    "forward": (-0.09, 0.09),
    "lean": (-13, 15),
    "twist": (-16, 16),
    "bank": (-8, 8),
    "breath": (-1, 1),
    "squash": (-1, 1),
    "nod": (-17, 23),
    "tilt": (-18, 18),
    "turn": (-32, 32),
    "peek": (-0.09, 0.09),
    "chin": (-0.09, 0.05),
    "tie": (-17, 17),
    "flick": (-18, 18),
    "blink": (0, 1),
    "lookX": (-1, 1),
    "lookY": (-1, 1),
    "mouth": (0, 1),
    "mood": (-1, 1),
}
for side in "LR":
    for name, bounds in {
        "ear": (-8, 22),
        "fold": (-0.14, 0.86),
        "up": (-30, 80),
        "out": (-17, 55),
        "reach": (-0.05, 0.14),
        "wave": (-30, 30),
        "step": (0, 0.18),
        "stride": (-0.13, 0.13),
        "toe": (-22, 22),
    }.items():
        LIMITS[name + side] = bounds


class Locomotion(unittest.TestCase):
    def setUp(self):
        self.assertEqual(set(CLIPS), {"Working", "Walk", "Bow"})

    def test_neutral_and_velocity_at_joins(self):
        h = 0.00001
        for name, (n, mode, sample) in CLIPS.items():
            self.assertEqual(mode, "once" if name == "Bow" else "loop")
            for key, start in sample(0).items():
                self.assertEqual((start, sample(n)[key]), (0, 0))
                v0, v1 = sample(h)[key] / h, -sample(n - h)[key] / h
                self.assertAlmostEqual(v0, v1, delta=0.0001, msg=(name, key))
                if mode == "once":
                    self.assertAlmostEqual(v0, 0, delta=0.0001)

    def test_ranges_and_stationary_support(self):
        for name, (n, _, sample) in CLIPS.items():
            keys = sample(0).keys()
            for i in range(4 * n + 1):
                p = sample(i / 4)
                self.assertEqual(p.keys(), keys)
                for key, value in p.items():
                    if key.startswith("punch"):
                        self.assertTrue(0 <= value <= 1)
                        continue
                    lo, hi = LIMITS[key]
                    self.assertIsInstance(value, float)
                    self.assertTrue(lo <= value <= hi, (name, i / 4, key, value))
                planted = [s for s in "LR" if p.get("step" + s, 0) == 0]
                self.assertGreaterEqual(len(planted), 2 if name == "Bow" else 1)
                for s in planted:
                    self.assertEqual((p.get("stride" + s, 0), p.get("toe" + s, 0)), (0, 0))

    def test_work_paws_lead_opposite_steps(self):
        n, _, sample = CLIPS["Working"]
        self.assertEqual(n, 32)
        for base, foot, paw, sign in [(0, "L", "R", -1), (16, "R", "L", 1)]:
            poses = [sample(base + i / 2) for i in range(33)]

            def peak(key, poses=poses):
                return max(range(len(poses)), key=lambda idx: poses[idx][key])

            push, lift = peak("reach" + paw), peak("step" + foot)
            self.assertTrue(2 <= lift - push <= 6)
            self.assertGreater(poses[push]["reach" + paw], 0.09)
            self.assertGreater(poses[push]["punch" + paw], 0.8)
            self.assertGreater(poses[push]["up" + paw] - poses[push]["up" + foot], 30)
            self.assertGreater(sign * poses[lift]["sway"], 0.05)
            self.assertTrue(0.08 < poses[lift]["step" + foot] < 0.14)
            self.assertEqual(poses[-1]["step" + foot], 0)

    def test_walk_swings_back_then_forward_without_root_travel(self):
        n, _, sample = CLIPS["Walk"]
        for foot, paw in ("LR", "RL"):
            poses = [sample(i / 2) for i in range(2 * n)]
            strides = [p["stride" + foot] for p in poses]
            self.assertLess(min(strides), -0.04)
            self.assertGreater(max(strides), 0.08)
            self.assertLess(strides.index(min(strides)), strides.index(max(strides)))
            front = poses[strides.index(max(strides))]
            self.assertGreater(front["up" + paw], front["up" + foot])
            self.assertGreater(front["toe" + foot], 0)

    def test_bow_wave_hold_and_slow_recovery(self):
        n, _, sample = CLIPS["Bow"]
        poses = [sample(i) for i in range(n + 1)]
        low = [i for i, p in enumerate(poses) if p["nod"] >= 21 and p["lean"] >= 13]
        self.assertGreaterEqual(len(low), 8)
        wave = [p["waveL"] for p in poses[: low[0]] if p["upL"] > 50]
        self.assertGreater(max(wave) - min(wave), 30)
        self.assertTrue(all(poses[i]["blink"] > 0.9 for i in low))
        self.assertGreaterEqual(n - low[-1], 16)


if __name__ == "__main__":
    unittest.main()
