import math
import runpy
import unittest
from itertools import groupby
from pathlib import Path


def runs(samples, key, threshold):
    return [list(group) for active, group in groupby(samples, lambda p: p.get(key, 0) > threshold) if active]


class ActingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).with_name("acting.py")
        module = runpy.run_path(str(path)) if path.exists() else {}
        cls.clips = module.get("CLIPS", {})
        cls.marks = module.get("MARKS", {})

    def samples(self, name):
        n, _, sample = self.clips[name]
        return [sample(f) for f in range(n + 1)]

    def test_pose_library_and_lean_joins(self):
        self.assertEqual(set(self.clips), set(
            "Wash CupEar Hesitate Hush ReachHop Boxer Dizzy Trail Shuffle Encore".split()))
        self.assertEqual(self.clips.keys(), self.marks.keys())
        for name, (n, kind, sample) in self.clips.items():
            self.assertEqual(kind, "once")
            lo, hi = (8, 12) if name == "Encore" else (3, 7)
            self.assertTrue(lo <= n / 30 <= hi)
            for f in (0, n):
                for key, value in sample(f).items():
                    self.assertAlmostEqual(value, 0, msg=(name, f, key))
            marks = self.marks[name]
            self.assertTrue(2 <= len(marks) <= 4)
            self.assertEqual(len({f for f, label in marks}), len(marks))
            for f, label in marks:
                self.assertRegex(label, r"^[一-龥]{1,6}$")
                self.assertIs(type(f), int)
                self.assertTrue(0 < f < n and any(sample(f).values()))
            poses = self.samples(name)
            for key in ("breath", "blink", "mouth", "lookX"):
                self.assertGreater(max(abs(p[key]) for p in poses), .1, (name, key))

    def test_contact_and_clearance_at_bake_rate(self):
        for name, (n, _, sample) in self.clips.items():
            prev = sample(0)
            for tick in range(2 * n + 1):
                p = sample(tick / 2)
                where = name, tick / 2
                self.assertTrue(all(map(math.isfinite, p.values())), where)
                jump = p.get("jump", 0)
                self.assertTrue(0 <= jump <= .17, where)
                self.assertLessEqual(jump + min(p.get("step" + s, 0) for s in "LR"), .17, where)
                if not jump or not prev.get("jump"):
                    self.assertAlmostEqual(p.get("yaw", 0), prev.get("yaw", 0), msg=where)
                self.assertLessEqual(abs(p["tilt"]), 17, where)
                if not jump:
                    self.assertEqual(min(p.get("step" + s, 0) for s in "LR"), 0, where)
                for s in "LR":
                    if not jump and not p.get("step" + s):
                        self.assertFalse(p.get("stride" + s) or p.get("toe" + s), where)
                if all(p.get("guide" + s) == 1 for s in "LR"):
                    left, right = ([p["paw" + a + s] for a in "XYZ"] for s in "LR")
                    self.assertGreaterEqual(.799 * math.dist(left, right), .552, where)
                prev = p

    def test_private_gestures(self):
        wash = self.samples("Wash")
        lick, = runs(wash, "mouth", .5)
        self.assertLess(abs(lick[len(lick)//2]["pawXL"]), .25)
        self.assertLess(next(i for i, p in enumerate(wash) if p.get("pawZL", -2) > .28),
                        next(i for i, p in enumerate(wash) if p.get("pawZR", -2) > .18))
        listen = self.samples("CupEar")
        close = [p for p in listen if p.get("guideL") == p.get("guideR") == 1
                 and p["pawXL"] - p["pawXR"] < .74]
        self.assertGreater(len(close), 30)
        self.assertLess(abs(close[0]["tilt"]), 6)
        self.assertGreater(max(abs(p["tilt"]) for p in close), 11)
        hover, probe, inspect = (self.clips["Hesitate"][2](f) for f, _ in self.marks["Hesitate"])
        self.assertLess(probe["pawYL"], hover["pawYL"] - .16)
        self.assertGreater(inspect["pawZL"], probe["pawZL"] + .25)
        self.assertLess(inspect["lookY"], -.4)
        cover, caught, shy = (self.clips["Hush"][2](f) for f, _ in self.marks["Hush"])
        self.assertLess(abs(cover["pawXR"]), .24)
        self.assertGreater(abs(cover["turn"] - caught["turn"]), 18)
        self.assertGreater(shy["nod"], 10)

    def test_alternation_and_recovery(self):
        hops = runs(self.samples("ReachHop"), "jump", .01)
        self.assertEqual(len(hops), 2)
        for group, side in zip(hops, "RL"):
            self.assertGreater(max(group, key=lambda p: p["jump"])["pawZ" + side], .25)
        boxer = self.samples("Boxer")
        hits = [min(range(len(boxer)), key=lambda i: boxer[i].get("pawY" + s, 0)) for s in "LR"]
        self.assertGreater(hits[1] - hits[0], 10)
        for i, s, other in zip(hits, "LR", "RL"):
            self.assertLess(boxer[i]["pawY" + s], boxer[i]["pawY" + other] - .35)
        self.assertLess(min(p["strideR"] for p in boxer[hits[1]:]), -.06)
        dizzy = self.samples("Dizzy")
        self.assertTrue(all(0 <= p["stars"] <= 1 for p in dizzy))
        self.assertGreater(len(runs(dizzy, "stars", .95)[0]), 30)
        self.assertGreaterEqual(len(runs(dizzy, "turn", 8)), 2)

    def test_march_dance_and_curtain(self):
        march = self.samples("Trail")
        for side in "LR":
            self.assertGreaterEqual(len(runs(march, "step" + side, .08)), 2)
        salute = [p for p in march if p.get("pawZR", -2) > .2]
        self.assertGreater(len(salute), 8)
        self.assertTrue(all(not (p["stepL"] or p["stepR"]) for p in salute))
        dance = self.samples("Shuffle")
        self.assertGreater(max(abs(p["yaw"]) for p in dance), 25)
        self.assertGreaterEqual(len(runs(dance, "stepL", .04)), 2)
        freeze = next(f for f, title in self.marks["Shuffle"] if title == "亮相")
        for key in ("stepR", "strideR", "sway", "tilt", "pawZL"):
            held = [p[key] for p in dance[freeze-4:freeze+5]]
            self.assertAlmostEqual(min(held), max(held), msg=key)
        song = self.samples("Encore")
        self.assertGreaterEqual(len(runs(song, "mouth", .5)), 7)
        self.assertGreater(max(p["jump"] for p in song), .12)
        self.assertGreater(max(p["nod"] for p in song[-60:]), 18)


if __name__ == "__main__":
    unittest.main()
