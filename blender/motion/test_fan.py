import math
import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace


class Stage:
    def __init__(self, row):
        self.row = row
        self.calls = {}

    def v(self, key):
        return self.row.get(key, 0)

    def grip(self, side):
        # Deliberately offset from the raw targets to catch bypassed clearance.
        return tuple(self.v("stage" + a + side) + .02 for a in "XDZ")

    def place(self, bone, size, loc, rot=(0, 0, 0)):
        if bone in self.calls:
            raise AssertionError(bone)
        self.calls[bone] = size, loc, rot


class FanTest(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).with_name("fan.py")
        self.assertTrue(path.exists(), "missing martial performances")
        self.module = runpy.run_path(str(path))
        self.clips = self.module["CLIPS"]

    def sample(self, name, f):
        s = Stage(self.clips[name][2](f))
        self.module["pose"](s)
        return s

    def test_handoffs_ground_and_grips(self):
        self.assertEqual(set(self.clips), {"FanStrike", "Parasol"})
        for name, (n, kind, fn) in self.clips.items():
            fan = name == "FanStrike"
            self.assertTrue(150 <= n <= 210 if fan else 180 <= n <= 270)
            self.assertEqual(kind, "once")
            marks = self.module["MARKS"][name]
            self.assertGreaterEqual(len(marks), 5)
            self.assertTrue(all(0 <= t < n and label for t, label in marks))
            for f in (0, n - 1, n):
                self.assertFalse(any(fn(f).values()))
            steps = set()
            for i in range(2 * n + 1):
                s = self.sample(name, i / 2)
                self.assertTrue(all(map(math.isfinite, s.row.values())))
                self.assertEqual(s.v("yaw"), 0)
                self.assertEqual(s.v("jump"), 0)
                self.assertEqual(min(s.v("stepL"), s.v("stepR")), 0)
                steps.update(k for k in "LR" if s.v("step" + k) > .04)
                self.assertEqual(s.calls.keys(), self.module["JOINTS"].keys())
                for bone, (size, loc, rot) in s.calls.items():
                    self.assertTrue(0 <= size <= 1)
                    self.assertTrue(all(map(math.isfinite, (*loc, *rot))))
                    if size:
                        self.assertEqual(bone.startswith("Fan"), fan)
                        grip = s.grip("L" if fan else "R")
                        if bone == "Parasol.Silk":
                            self.assertAlmostEqual(math.dist(loc, grip), .94)
                            self.assertGreater(loc[1], grip[1])
                        else:
                            self.assertEqual(loc, grip)
            self.assertEqual(steps, {"L", "R"})

    def test_two_distinct_stops_then_salute(self):
        fn = self.clips["FanStrike"][2]
        self.assertEqual(fn(18)["fanOpen"], 0)
        self.assertGreater(fn(52)["twist"], 15)
        for f, direction in ((71, -1), (108, 1)):
            self.assertGreater(fn(f)["stageXL"] * direction, .48)
            self.assertEqual(fn(f)["stageXL"], fn(f + 5)["stageXL"])
            angles = [rot[1] for size, _, rot in self.sample("FanStrike", f).calls.values() if size]
            self.assertGreater(max(angles) - min(angles), 100)
        self.assertGreater(fn(71)["stageZL"] - fn(108)["stageZL"], .45)
        p = fn(157)
        self.assertEqual(p["fanOpen"], 0)
        self.assertAlmostEqual(p["stageXL"] - p["stageXR"], .552, places=2)
        self.assertGreater(p["nod"], 10)

    def test_silhouette_has_margin_before_camera_and_clearance(self):
        for name, (n, _, _) in self.clips.items():
            for i in range(2*n):
                s = self.sample(name, i/2)
                if s.v("stageL") == s.v("stageR") == 1:
                    self.assertGreaterEqual(math.dist(s.grip("L"), s.grip("R")), .551)
                for bone, (size, loc, rot) in s.calls.items():
                    if not size:
                        continue
                    a, b, c = map(math.radians, rot)
                    x, _, z = loc
                    x, z = x-.02, z-.02
                    if bone.startswith("Fan"):
                        for edge in (-.12, 0, .12):
                            u, w = math.sin(edge), math.cos(edge)
                            dx = math.cos(c)*(math.cos(b)*u + math.sin(b)*math.cos(a)*w)
                            dx += math.sin(c)*math.sin(a)*w
                            dz = math.cos(b)*math.cos(a)*w - math.sin(b)*u
                            self.assertLess(abs(x+.967*size*dx), 1.74, i/2)
                            self.assertGreater(z+.967*size*dz, .12, i/2)
                    elif bone == "Parasol.Silk":
                        dx = math.cos(b)*math.cos(c)
                        rim = abs(x-.235*size*dx) + .735*size*math.sqrt(1-dx*dx)
                        self.assertLess(rim, 1.74, i/2)
                        self.assertGreater(z+size*(.235*math.sin(b)-.735*math.cos(b)), .12)

    def test_shield_recoil_riposte_and_spin(self):
        fn = self.clips["Parasol"][2]
        self.assertEqual(fn(46)["canopy"], 1)
        self.assertGreater(fn(53)["stageDR"] - fn(62)["stageDR"], .25)
        self.assertLess(fn(62)["lean"], -5)
        self.assertGreater(fn(124)["stageXR"] - fn(98)["stageXR"], .95)
        self.assertGreater(fn(124)["twist"] - fn(98)["twist"], 40)
        a, b = [self.sample("Parasol", t).calls["Parasol.Silk"] for t in (150, 192)]
        self.assertGreater(b[2][0] - a[2][0], 350)
        self.assertGreater(fn(198)["nod"], 10)

    def test_shaft_heel_stays_in_front_of_the_cowl_while_bracing(self):
        for tick in range(84, 111):
            f = tick / 2
            s = self.sample("Parasol", f)
            _, _, (_, pitch, yaw) = s.calls["Parasol.Stem"]
            axis = -math.cos(math.radians(pitch)) * math.sin(math.radians(yaw))
            # Reserve room for the end cap even as the head starts to
            # recoil two frames after impact. Paw clearance alone misses it.
            rear = s.v("stageDR") - .33 * axis - .056 * math.sqrt(1 - axis**2)
            self.assertGreater(rear, 1.07 if f <= 53 else 1.03, f)

    def test_geometry_budget_and_closed_meshes(self):
        objects = []

        def part(name, bone, *args, **kw):
            objects.append(bone)

        def mesh(name, bone, offset, verts, faces, *args, **kw):
            part(name, bone)
            edges = {}
            for face in faces:
                for a, b in zip(face, face[1:] + face[:1]):
                    self.assertGreater(math.dist(verts[a], verts[b]), 1e-6)
                    edge = tuple(sorted((a, b)))
                    edges[edge] = edges.get(edge, 0) + 1
            self.assertEqual(set(edges.values()), {2}, name)

        self.module["install"](SimpleNamespace(
            style=lambda name, *args, **kw: name, mesh=mesh, spin=part,
            disc=part, shape=part, bar=part, ellipsoid=part,
        ))
        self.assertEqual(set(objects), set(self.module["JOINTS"]))
        self.assertLessEqual(len(objects), 48)
