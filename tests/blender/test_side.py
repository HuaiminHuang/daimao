"""Intent and timing of the travelling profiles and the two little stage gags."""

import math
import unittest

from tests.blender import MOTION, motion_path, run_script


class SideTest(unittest.TestCase):
    def setUp(self):
        path = MOTION / "side.py"
        self.assertTrue(path.exists(), "missing side and accessory performances")
        self.clips = run_script(path)["CLIPS"]

    def test_all_clips_can_join_the_main_timeline_without_a_cut(self):
        at_side = {"SideIn": "enter", "SideRun": "hold", "SideLook": "hold", "SideOut": "exit"}
        self.assertTrue(set(at_side) | {"Shades", "Ten", "WorkIn", "WorkOut"} <= set(self.clips))
        home = self.clips["SideRun"][2](0)
        for name, (n, kind, fn) in self.clips.items():
            self.assertEqual(kind, at_side.get(name, "once"))
            for f, rest in ((0, kind in ("hold", "exit")), (n, kind in ("hold", "enter"))):
                row = fn(f)
                for k in set(row) | set(home):
                    self.assertAlmostEqual(
                        row.get(k, 0), home.get(k, 0) if rest else 0, 6, msg=(name, f, k)
                    )
            for i in range(2 * n + 1):
                p = fn(i / 2)
                self.assertTrue(all(math.isfinite(v) for v in p.values()))
                for k in ["blink", "mouth", "glint", "shades", "ten"]:
                    self.assertTrue(0 <= p.get(k, 0) <= 1, (name, i, k))

    def test_side_hops_turn_in_flight_and_blink(self):
        for name in ("SideIn", "SideOut"):
            n, _, pose = self.clips[name]
            turns = []
            for i in range(1, n):
                p = pose(i)
                if abs(p["yaw"] - pose(i - 0.5)["yaw"]) > 0.001:
                    self.assertGreater(p["jump"], 0, (name, i))
                    turns.append(p)
            self.assertGreater(len(turns), 4)
            self.assertGreater(max(p["blink"] for p in turns), 0.9)

    def test_side_loop_runs_then_stops_to_look_back(self):
        n, _, run = self.clips["SideRun"]
        self.assertEqual(n, 24)
        self.assertLess(run(6)["yaw"], -48)
        self.assertGreater(run(6)["stepL"], 0.1)
        self.assertGreater(run(18)["stepR"], 0.1)
        for i in range(n):
            self.assertFalse(min(run(i)["stepL"], run(i)["stepR"]) > 1e-6)
        n, _, look = self.clips["SideLook"]
        self.assertGreater(max(look(i)["turn"] for i in range(n)), 44)
        self.assertGreater(sum(look(i)["turn"] > 38 for i in range(n)), 10)

    def test_pop_gags_have_windup_hold_and_clear_read(self):
        n, _, shade = self.clips["Shades"]
        self.assertGreater(sum(shade(i)["shades"] > 0.99 for i in range(n)), 16)
        glints = [i for i in range(n) if shade(i)["glint"] > 0.02]
        self.assertLessEqual(len(glints), 12)
        self.assertTrue(glints and all(shade(i)["shades"] > 0.99 for i in glints))
        n, _, ten = self.clips["Ten"]
        self.assertGreater(sum(ten(i)["ten"] > 0.99 for i in range(n)), 15)
        self.assertGreater(max(ten(i)["blink"] for i in range(16)), 0.9)

    def test_work_in_and_out_bridge_velocity_and_keep_both_feet_down(self):
        with motion_path():
            from locomotion import working

        eps = 0.0001
        for name in ("WorkIn", "WorkOut"):
            n, _, fn = self.clips[name]
            for k, angle in working(0).items():
                v = working(eps)[k] / eps
                actual = -fn(n - eps)[k] / eps if name == "WorkIn" else fn(eps)[k] / eps
                self.assertAlmostEqual(v, actual, delta=0.0008, msg=(name, k))
            for i in range(n + 1):
                self.assertEqual(fn(i)["stepR"] + fn(i)["stepL"], 0)


if __name__ == "__main__":
    unittest.main()
