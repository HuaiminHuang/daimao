import unittest
from pathlib import Path
from runpy import run_path

LIMITS = dict(
    jump=(0, 0.28),
    rise=(-0.16, 0.065),
    sway=(-0.105, 0.105),
    forward=(-0.09, 0.09),
    lean=(-13, 15),
    twist=(-16, 16),
    bank=(-8, 8),
    nod=(-17, 23),
    tilt=(-18, 18),
    turn=(-32, 32),
    peek=(-0.09, 0.09),
    chin=(-0.09, 0.05),
    tie=(-17, 17),
    flick=(-18, 18),
    blink=(0, 1),
    mouth=(0, 1),
)
for key in ("lookX", "lookY", "breath", "squash", "mood"):
    LIMITS[key] = (-1, 1)
for side in "LR":
    for key, bounds in dict(
        ear=(-8, 22),
        fold=(-0.14, 0.86),
        up=(-30, 80),
        out=(-17, 55),
        reach=(-0.05, 0.14),
        wave=(-30, 30),
        step=(0, 0.18),
        stride=(-0.13, 0.13),
        toe=(-22, 22),
    ).items():
        LIMITS[key + side] = bounds


class InteractionTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).with_name("interact.py")
        self.assertTrue(source.is_file(), "Missing interaction motion library")
        self.clips = run_path(str(source))["CLIPS"]

    def test_half_frame_limits_and_contacts(self):
        for name, (n, _, pose) in self.clips.items():
            for i in range(2 * n + 1):
                p = pose(i / 2)
                self.assertEqual(p.keys(), pose(0).keys())
                for key, value in p.items():
                    lo, hi = LIMITS[key]
                    self.assertIsInstance(value, float)
                    self.assertTrue(lo <= value <= hi, (name, i / 2, key, value))
                if not p.get("jump"):
                    self.assertFalse(p.get("stepL") and p.get("stepR"))
                for side in "LR":
                    if not p.get("step" + side):
                        self.assertFalse(p.get("stride" + side) or p.get("toe" + side))

    def test_neutral_and_stationary_joins(self):
        modes = dict(Pet="once", Caught="once", DragIn="enter", Drag="hold", DragOut="exit")
        self.assertEqual({k: v[1] for k, v in self.clips.items()}, modes)
        held = self.clips["Drag"][2](0)
        for n, mode, pose in self.clips.values():
            neutral = dict.fromkeys(pose(0), 0.0)
            self.assertEqual(pose(0), held if mode in ("exit", "hold") else neutral)
            self.assertEqual(pose(n), held if mode in ("enter", "hold") else neutral)
            for end, dt in [(0, 0.00001), (n, -0.00001)]:
                near = pose(end + dt)
                for key, value in pose(end).items():
                    self.assertLess(abs((near[key] - value) / dt), 0.001, key)

    def test_pet_compresses_then_rebounds_still_smiling(self):
        pet = self.clips["Pet"][2]
        self.assertLess(pet(7)["rise"], -0.1)
        self.assertGreater(pet(7)["nod"], 10)
        self.assertGreater(pet(17)["rise"], 0.02)
        for f in (7, 17, 24):
            self.assertGreater(pet(f)["blink"], 0.9)
            self.assertGreater(pet(f)["mood"], 0.5)

    def test_caught_eyes_lead_and_snap_open_facing_forward(self):
        pose = self.clips["Caught"][2]
        self.assertGreater(abs(pose(3)["lookX"]), 0.7)
        self.assertLess(abs(pose(3)["turn"]), 2)
        for f in range(9, 18):
            self.assertTrue(0.45 <= pose(f)["blink"] <= 0.65)
            self.assertGreater(abs(pose(f)["lookX"]), 0.6)
        self.assertLess(pose(21)["blink"], 0.9)
        self.assertEqual(pose(26)["blink"], 1)
        for key in ("blink", "lookX", "turn"):
            self.assertEqual(pose(28)[key], 0)

    def test_lift_alternating_kicks_and_soft_landing(self):
        self.assertGreater(self.clips["DragIn"][2](8)["jump"], 0.2)
        n, _, drag = self.clips["Drag"]
        poses = [drag(f) for f in range(n)]
        self.assertTrue(all(p["jump"] > 0.18 for p in poses))
        for side, other in ("LR", "RL"):
            self.assertTrue(
                any(
                    p["step" + side] - p["step" + other] > 0.09 and p["up" + other] - p["up" + side] > 20
                    for p in poses
                )
            )
        land = self.clips["DragOut"][2]
        self.assertEqual(land(9)["jump"], 0)
        self.assertLess(land(12)["rise"], -0.06)
        self.assertGreater(land(18)["rise"], 0)


if __name__ == "__main__":
    unittest.main()
