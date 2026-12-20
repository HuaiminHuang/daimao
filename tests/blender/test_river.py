import math
import unittest
from itertools import pairwise

from tests.blender import MOTION, motion_path


class Stage:
    def __init__(self, cues):
        self.cues = cues
        self.bones = {}

    def v(self, key):
        return self.cues.get(key, 0)

    def grip(self, side):
        return tuple(self.v("stage" + axis + side) for axis in "XDZ")

    def place(self, bone, size, point, rot=(0, 0, 0)):
        assert bone not in self.bones, bone
        self.bones[bone] = size, point, rot


class RiverTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue((MOTION / "river.py").exists(), "missing river clips")
        with motion_path():
            import river

        self.river = river

    def samples(self, name):
        n, _, fn = self.river.CLIPS[name]
        for i in range(2 * n + 1):
            stage = Stage(fn(i / 2))
            self.river.pose(stage)
            yield i / 2, stage

    def test_handoffs_and_parking(self):
        for name, lo, hi in [("Row", 240, 330), ("Duckling", 180, 270)]:
            n, mode, fn = self.river.CLIPS[name]
            self.assertTrue(lo <= n <= hi and mode == "once")
            self.assertTrue(all(0 <= t < n and text for t, text in self.river.MARKS[name]))
            for f, stage in self.samples(name):
                self.assertEqual(stage.bones.keys(), self.river.JOINTS.keys())
                self.assertEqual(stage.cues.keys(), fn(0).keys())
                self.assertFalse(
                    any(
                        stage.v(k)
                        for k in ("yaw", "jump", "stepL", "stepR", "strideL", "strideR", "toeL", "toeR")
                    )
                )
                for size, pt, angles in stage.bones.values():
                    self.assertTrue(0 <= size <= 1.5 and all(map(math.isfinite, (*pt, *angles))))
                if f in (0, n - 1, n):
                    self.assertFalse(any(stage.cues.values()))
                    self.assertFalse(any(b[0] for b in stage.bones.values()))

    def test_grip_and_distinct_catches(self):
        catches, wet, spray, wake, deck = [], False, [], [], []
        for f, s in self.samples("Row"):
            size, origin, rot = s.bones["Paddle"]
            if size < 1:
                continue
            self.assertEqual(s.v("stageR"), 1)
            self.assertEqual(s.v("stageL"), 1)
            self.assertEqual(origin, s.grip("R"))
            x, y, z = map(math.radians, rot)
            self.assertEqual(z, 0)
            axis = (-math.sin(y) * math.cos(x), -math.sin(x), -math.cos(y) * math.cos(x))
            self.assertLess(
                math.dist(s.grip("L"), tuple(a + 0.78 * b for a, b in zip(origin, axis))), 0.001
            )
            tip = tuple(a + 1.92 * b for a, b in zip(origin, axis))
            self.assertTrue(-0.14 < tip[2] and tip[0] < 1.75)
            if tip[2] < 0 and not wet:
                catches.append(f)
            wet = tip[2] < 0
            if s.bones["Spray0"][0] > 0.4:
                spray.append((f, s.bones["Spray0"][1][2]))
            if s.bones["Wake"][0] > 0.2:
                wake.append(f)
            _, (dx, _, height), tilt = s.bones["Lotus"]
            self.assertEqual((height, tilt[:2]), (0, (0, 0)))
            deck.append(dx)
        self.assertGreaterEqual(len(catches), 3)
        self.assertGreater(len({b - a for a, b in pairwise(catches)}), 1)
        self.assertGreater(max(deck) - min(deck), 0.025)
        for t in catches:
            self.assertTrue(any(t < f < t + 50 and h > 0.18 for f, h in spray))
            self.assertTrue(any(t < f < t + 45 for f in wake))

    def test_blade_passes_the_released_paw_on_both_size_changes(self):
        for f, s in self.samples("Row"):
            size, origin, rot = s.bones["Paddle"]
            if not 0 < size < 1:
                continue
            x, y, _ = map(math.radians, rot)
            axis = (-math.sin(y) * math.cos(x), -math.sin(x), -math.cos(y) * math.cos(x))
            # A .17-wide half-blade near its tip passes the lower grip.
            for along, radius in ((1.29, .04), (1.52, .145), (1.79, .17), (1.92, 0)):
                point = tuple(a + along * size * b for a, b in zip(origin, axis))
                self.assertGreater(math.dist(point, s.grip("L")), .276 + size * radius, f)

    def test_duck_stays_assembled_during_entrance_and_exit(self):
        for _, s in self.samples("Duckling"):
            size, head, _ = s.bones["DuckHead"]
            _, body, _ = s.bones["DuckBody"]
            self.assertLessEqual(math.dist(body, head), 0.49 * size)
            for side in "LR":
                self.assertLessEqual(math.dist(body, s.bones["Web." + side][1]), 0.4 * size)

    def test_crown_yields_to_the_paw_only_at_the_bottom_of_each_stroke(self):
        for f, s in self.samples("Duckling"):
            if not (97 <= f <= 170):
                continue
            head = s.bones["DuckHead"][1]
            gap = math.dist(head, s.grip("L")) - .526
            if gap > .075:
                self.assertLess(s.v("duckPat"), .05, (f, "duck dipped before contact"))
            if f in (112, 146):
                self.assertGreater(s.v("duckPat"), .9)
                self.assertLess(abs(gap), .015)
                self.assertGreater(s.grip("L")[2] - head[2], .5)
            if f in (98, 133, 170):
                self.assertGreater(gap, .1)

    def test_waddle_and_pat(self):
        planted, contacts, travel = {}, [], []
        for f, s in self.samples("Duckling"):
            size, head, _ = s.bones["DuckHead"]
            if size < 1:
                continue
            travel.append(head[0])
            down = []
            for side in "LR":
                _, foot, _ = s.bones["Web." + side]
                self.assertGreaterEqual(foot[2], 0)
                if foot[2] < 1e-7:
                    down.append(side)
                    if side in planted:
                        self.assertLess(math.dist(planted[side], foot), 0.001)
                    planted[side] = foot
                else:
                    planted.pop(side, None)
            self.assertTrue(down)
            if s.v("stageL") == 1:
                distance = math.dist(head, s.grip("L"))
                self.assertGreater(distance, 0.49)
                if distance < 0.524:
                    contacts.append(f)
        self.assertGreater(max(travel) - min(travel), 0.55)
        self.assertGreater(len(contacts), 12)
