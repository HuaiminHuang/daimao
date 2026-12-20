import math
import unittest

from tests.blender import MOTION, motion_path


class Stage:
    def __init__(self, p, shift=0):
        self.p = p
        self.shift = shift
        self.parts = {}

    def v(self, key):
        return self.p.get(key, 0)

    def grip(self, side):
        return tuple(self.v("stage" + axis + side) + self.shift for axis in "XDZ")

    def place(self, bone, size, point, rot=(0, 0, 0)):
        if bone in self.parts:
            raise AssertionError(bone)
        self.parts[bone] = size, point, rot


class Garden(unittest.TestCase):
    def setUp(self):
        self.assertTrue((MOTION / "grove.py").is_file(), "missing garden module")
        with motion_path():
            import grove

        self.g = grove

    def test_geometry_for_each_control(self):
        parents = set()

        class Tools:
            def style(self, name, rgb, *args):
                return name

            def part(self, name, parent, *args, **kwargs):
                parents.add(parent)

            ellipsoid = spin = bar = disc = shape = star = part

        self.g.install(Tools())
        self.assertEqual(parents, self.g.JOINTS.keys())

    def sample(self, name, f, shift=0):
        s = Stage(self.g.CLIPS[name][2](f), shift)
        self.g.pose(s)
        return s

    def test_contract(self):
        for name, lo, hi in (("Harvest", 180, 270), ("Bloom", 210, 300)):
            n, mode, fn = self.g.CLIPS[name]
            self.assertEqual(mode, "once")
            self.assertTrue(lo <= n <= hi)
            marks = [f for f, label in self.g.MARKS[name] if label]
            self.assertTrue(len(marks) >= 5 and sorted(set(marks)) == marks and marks[-1] < n)
            for f in (0, n-1, n):
                self.assertFalse(any(fn(f).values()))
                self.assertFalse(any(v[0] for v in self.sample(name, f).parts.values()))
            for i in range(n*2):
                s = self.sample(name, i/2)
                self.assertEqual(s.parts.keys(), self.g.JOINTS.keys())
                self.assertTrue(all(map(math.isfinite, s.p.values())))
                for key in ("jump", "yaw", "stepL", "stepR", "toeL", "toeR", "strideL", "strideR"):
                    self.assertEqual(s.v(key), 0)
                for size, (x, d, z), rot in s.parts.values():
                    self.assertTrue(size >= 0 and abs(x) < 1.8 and 0 <= z < 3.58)
                    self.assertTrue(all(map(math.isfinite, (*rot, d))))

    def test_two_tugs_and_grip(self):
        def height(f):
            return self.sample("Harvest", f).parts["Carrot"][1][2]

        self.assertGreater(height(78), height(60)+.06)
        self.assertLess(height(93), height(78)-.06)
        self.assertGreater(height(114), 1.4)
        for i in range(120, 390):
            s = self.sample("Harvest", i/2)
            self.assertEqual(s.v("stageL"), 1)
            scale, point, _ = s.parts["Carrot"]
            self.assertAlmostEqual(math.dist(point, s.grip("L")), .26)
            self.assertGreaterEqual(point[2] - .75*scale, 0)
        self.assertGreater(self.sample("Harvest", 109).parts["Clod0"][0], 0)
        self.assertEqual(self.sample("Harvest", 144).parts["Clod0"][0], 0)
        s = self.sample("Harvest", 145, .035)
        self.assertAlmostEqual(math.dist(s.grip("L"), s.parts["Carrot"][1]), .26)
        self.assertEqual(s.parts["Carrot"][1], s.parts["Greens"][1])

    def test_pour_then_germinate(self):
        for f in range(45, 100):
            s = self.sample("Bloom", f, .02)
            self.assertEqual(s.v("stageR"), 1)
            size, point, rot = s.parts["GardenCan"]
            self.assertEqual(size, 1)
            self.assertEqual(point, s.grip("R"))
            self.assertGreater(rot[1], 30)
            self.assertGreaterEqual(sum(k.startswith("Dew") and v[0] > 0
                                        for k, v in s.parts.items()), 4)
        path = [self.sample("Bloom", f).parts["Dew0"][1] for f in range(44, 59)]
        self.assertGreater(path[-1][0], path[0][0]+.35)
        self.assertAlmostEqual(path[-1][2], .14)
        for a, b, c in zip(path, path[1:], path[2:]):
            self.assertLess(c[2]+a[2]-2*b[2], 0)
        self.assertEqual(self.sample("Bloom", 60).parts["Shoot"][0], 0)
        self.assertGreater(self.sample("Bloom", 139).parts["Shoot"][0], .5)
        self.assertEqual(self.sample("Bloom", 139).parts["Daisy"][0], 0)
        self.assertGreater(self.sample("Bloom", 191).parts["Daisy"][0], .95)

    def test_lower_can_in_front_of_the_cowl_before_pulling_it_back(self):
        # At germination the cat leans over the pot. Allow for the back
        # edge of the rolled rim, still visible as the can shrinks.
        for tick in range(244, 257):
            f = tick / 2
            s = self.sample("Bloom", f)
            size, (_, depth, _), _ = s.parts["GardenCan"]
            self.assertGreater(depth - .157 * size, 1.14, f)
