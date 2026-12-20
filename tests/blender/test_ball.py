"""Stage-space checks before the rig's fleece clearance pass."""

import importlib.util
import math
import unittest

from tests.blender import motion_path


class Sample:
    def __init__(self, cues):
        import ball

        self.v = lambda key: cues.get(key, 0)
        self.placements = []
        ball.pose(self)
        (self.bone, self.size, self.center, self.rot), = self.placements

    def place(self, bone, size, point, rot=(0, 0, 0)):
        self.placements.append((bone, size, point, rot))

    def paw(self, side):
        return tuple(self.v("stage" + axis + side) for axis in "XDZ")


class BallTest(unittest.TestCase):
    @motion_path()
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("ball"), "Missing ball choreography")
        import ball

        self.clips = ball.CLIPS
        self.marks = ball.MARKS
        self.joints = ball.JOINTS

    def test_idle_joins_marks_and_support(self):
        self.assertEqual(set(self.clips), {"Toss", "Fumble"})
        for name, (frames, kind, fn) in self.clips.items():
            low = 150 if name == "Toss" else 180
            self.assertTrue(low <= frames <= low + 60)
            self.assertEqual(kind, "once")
            marks = [f for f, label in self.marks[name] if label]
            self.assertEqual(marks, sorted(set(marks)))
            self.assertTrue(0 <= marks[0] < marks[-1] < frames)
            for f in (0, frames - 1, frames):
                self.assertFalse(any(fn(f).values()))
                self.assertEqual(Sample(fn(f)).size, 0)
            for tick in range(frames * 2):
                p = fn(tick / 2)
                self.assertTrue(all(map(math.isfinite, p.values())))
                s = Sample(p)
                self.assertIn(s.bone, self.joints)
                self.assertEqual(s.v("yaw"), 0)
                self.assertEqual(s.v("jump"), 0)
                self.assertTrue(any(all(s.v(k + side) == 0 for k in ("step", "stride", "toe"))
                                    for side in "LR"))
                for side in "LR":
                    self.assertGreaterEqual(s.v("step" + side), 0)
                    self.assertLessEqual(abs(s.v("toe" + side)), 100 * s.v("step" + side))

    def test_cradle_release_miss_and_recovery(self):
        for name, (_, _, fn) in self.clips.items():
            catch = 96 if name == "Toss" else 122
            self.assertGreater(fn(54)["lookY"], .55)
            self.assertLess(fn(94)["lookY"], -.3)
            for tick in range(44, 2 * (catch + 42)):
                f = tick / 2
                s = Sample(fn(f))
                self.assertEqual(s.size, 1)
                x, d, z = s.center
                self.assertTrue(abs(x) <= 1.55 and .246 - 1e-6 <= z <= 3.33)
                if z > 1.5:
                    self.assertGreaterEqual(d, 1.4)
                self.assertGreaterEqual(math.dist(s.paw("L"), s.paw("R")), .552)
                for side in "LR":
                    self.assertEqual(s.v("stage" + side), 1)
                    gap = math.dist(s.center, s.paw(side)) - .276 - .246
                    self.assertGreaterEqual(gap, -.014, (name, f, side, gap))
                    if f <= 56 or f >= catch:
                        self.assertLessEqual(gap, .005)
                        self.assertLess(s.paw(side)[2], z - .14)
                    if name == "Fumble" and 94 <= f <= 102:
                        self.assertGreater(gap, .055)

    def test_free_flight_and_rebound(self):
        for name, start, end in (("Toss", 56, 96), ("Fumble", 56, 102), ("Fumble", 102, 122)):
            fn = self.clips[name][2]
            path = [Sample(fn(i / 2)).center for i in range(start * 2, end * 2 + 1)]
            for a, b, c in zip(path, path[1:], path[2:]):
                acc = [4 * (x - 2 * y + z) for x, y, z in zip(a, b, c)]
                self.assertAlmostEqual(acc[0], 0)
                self.assertAlmostEqual(acc[1], 0)
                self.assertAlmostEqual(acc[2], -.0087, delta=.0001)
            peak = max(p[2] for p in path)
            if start == 102:
                self.assertAlmostEqual(path[0][2], .246)
                self.assertTrue(1 < peak < 1.3)
            else:
                self.assertGreater(peak, 3.1)

    def test_follow_through_and_miss_silhouette(self):
        for name, (_, _, fn) in self.clips.items():
            for side in "LR":
                path = [Sample(fn(i / 2)).paw(side) for i in range(26, 310)]
                for a, b, c in zip(path, path[1:], path[2:]):
                    self.assertLess(math.dist(a, b), .11)
                    self.assertLess(math.hypot(*(x - 2*y + z for x, y, z in zip(a, b, c))), .03)
            if name == "Fumble":
                miss = Sample(fn(96))
                self.assertGreater(miss.center[0] - miss.paw("L")[0], .36)
