"""Timing and staging contracts for the new one-shot performances."""

import math
import unittest
from itertools import groupby

import score

PANTOMIMES = "Wash CupEar Hesitate Hush ReachHop Boxer Dizzy Trail Shuffle Encore".split()
WITH_PROPS = "Toss Fumble Row Duckling Harvest Bloom FanStrike Parasol".split()
INTIMATE = "Nibble Potion Horn DozePeek".split()


def takes(name):
    n, kind, sample = score.CLIPS[name]
    return [sample(t / 2) for t in range(n * 2 + 1)]


class StoryTest(unittest.TestCase):
    def test_library_has_contact_breakdowns_and_returns_to_the_common_pose(self):
        missing = set(PANTOMIMES + WITH_PROPS + INTIMATE) - score.CLIPS.keys()
        self.assertFalse(missing)
        for name in PANTOMIMES + WITH_PROPS + INTIMATE + ["Foxtail", "FoxtailIdle"]:
            n, kind, sample = score.CLIPS[name]
            self.assertEqual(kind, "once")
            self.assertEqual(score.ORDER.count(name), 1)
            marks = score.MARKS[name]
            frames = [f for f, title in marks if title.strip() and any(sample(f).values())]
            self.assertGreaterEqual(len(marks), 3)
            self.assertEqual(len(frames), len(marks))
            self.assertEqual(frames, sorted(set(frames)))
            self.assertTrue(0 < min(frames) < max(frames) < n)
            for pose in (sample(0), sample(n)):
                for key, value in pose.items():
                    self.assertAlmostEqual(value, 0, places=6, msg=(name, key))

    def test_nibble_pauses_at_the_lips_for_three_distinct_bites(self):
        self.assertIn("Nibble", score.CLIPS)
        rows = takes("Nibble")
        self.assertGreaterEqual(len(rows), 7 * 60)
        close = [i for i, row in enumerate(rows) if row.get("bite", 0) == 1]
        self.assertGreater(len(close), 3 * 60)
        self.assertEqual(close, list(range(min(close), max(close) + 1)))
        chewing = [rows[i] for i in close]
        bites = [list(g) for tight, g in groupby(chewing, lambda p: p["mouth"] < .31) if tight]
        self.assertEqual(len(bites), 3)
        self.assertGreater(min(map(len, bites)), 6)
        self.assertGreater(max(p["mouth"] for p in chewing), .7)
        self.assertGreater(max(p["blink"] for p in chewing), .95)
        self.assertGreater(max(p["tilt"] for p in chewing) - min(p["tilt"] for p in chewing), 7)
        self.assertTrue(all(.6 < p["grass"] < .85 for p in chewing))
        self.assertTrue(all(p["mouth"] > .19 for p in chewing))

    def test_nibble_approaches_below_the_eye_and_bites_the_bristles(self):
        import closeups

        lip = (.05, 1.05, 1.55)
        normal = (0, math.sqrt(.75), -.5)
        for tick, p in enumerate(takes("Nibble")):
            if p["nibble"] < 1:
                continue
            f = tick / 2
            closeups.aim(p, lip, normal)
            a, b = map(math.radians, (p["pitch"], p["sweep"]))
            axis = math.sin(b), math.sin(a)*math.cos(b), math.cos(a)*math.cos(b)
            # The fluffy surface extends beyond the axis of the seed head.
            tip = [p[f"stage{k}L"] + 1.88*p["grass"]*u for k, u in zip("XDZ", axis)]
            if 48 <= f <= 54 or 168 <= f <= 173:
                self.assertLess(tip[2], lip[2] + .21, f)
                self.assertGreater(tip[1], lip[1] + .07, f)
            if p["bite"] == 1:
                self.assertTrue(.045 < math.dist(lip, tip) < .072, f)
                self.assertAlmostEqual(tip[0], lip[0], places=5)
                self.assertGreater(tip[1], lip[1])

    def test_tilt_to_drink_and_breath_phrasing_differ(self):
        self.assertTrue({"Potion", "Horn"} <= score.CLIPS.keys())
        drink, horn = (takes(name) for name in ("Potion", "Horn"))
        sip = [p for p in drink if p["sip"] > .999]
        self.assertGreater(len(sip), 120)
        self.assertLess(min(p["nod"] for p in sip), -29)
        self.assertGreater(max(p["bottleTip"] for p in sip) - min(p["bottleTip"] for p in sip), 30)
        notes = [list(g) for sound, g in groupby(horn, lambda p: p["note"] > .5) if sound]
        self.assertGreaterEqual(len(notes), 3)
        self.assertGreater(max(map(len, notes)), 1.4 * min(map(len, notes)))
        self.assertTrue(all(p["blow"] == 1 and p["mouth"] > .25 for g in notes for p in g))
        for name in INTIMATE:
            for p in takes(name):
                self.assertTrue(all(map(math.isfinite, p.values())), name)
                self.assertTrue(0 <= p.get("blink", 0) <= 1.000001, name)
                self.assertTrue(0 <= p.get("mouth", 0) <= 1.000001, name)

    def test_bottle_and_trumpet_come_out_in_the_paw_without_flipping(self):
        import closeups

        for name, bone, key, side in (("Potion", "Flask", "bottle", "R"), ("Horn", "Horn", "horn", "L")):
            with self.subTest(name=name):
                angles = []
                for p in takes(name):
                    if not .01 < p[key + "Size"] < 1:
                        continue
                    closeups.aim(p, (.1, .83, 1.69), (0, 1, 0))
                    stage = Stage(p)
                    closeups.pose(stage)
                    size, point, (tilt, _, turn) = stage.parts[bone]
                    angles.append(tilt)
                    a, b = map(math.radians, (tilt, turn))
                    length = (.48 if name == "Potion" else .655) * size
                    middle = (point[0] + length * math.sin(a) * math.sin(b),
                              point[1] + length * math.sin(a) * math.cos(b),
                              point[2] + length * math.cos(a))
                    gap = math.dist(stage.grip(side), middle)
                    surface = .276 + (.229 if name == "Potion" else .115) * size
                    self.assertLess(abs(gap - surface), .025, (name, size, gap))
                self.assertGreater(len(angles), 20)
                self.assertLess(max(angles) - min(angles), 12)

    def test_sleepy_look_up_does_not_move_the_supporting_paws(self):
        self.assertIn("DozePeek", score.CLIPS)
        low = [p for p in takes("DozePeek") if p["prone"] == 1]
        self.assertGreater(len(low), 4 * 60)
        for side in "LR":
            self.assertTrue(all(p["stage" + side] == 1 for p in low))
            for axis in "XDZ":
                track = [p["stage" + axis + side] for p in low]
                self.assertLess(max(track) - min(track), .0001)
            self.assertAlmostEqual(low[0]["stageZ" + side], .276)
        self.assertGreater(low[0]["blink"], .9)
        self.assertGreater(low[-1]["blink"], .9)
        self.assertGreater(sum(p["blink"] < .05 and p["nod"] < 0 for p in low), 55)
        self.assertGreater(max(p["earL"]-p["earR"] for p in low), 5)

    def test_peek_turns_towards_the_viewer_and_drink_keeps_a_three_quarter_face(self):
        for name, start, end, limit in (("DozePeek", 115, 130, 24), ("Potion", 54, 129, 52)):
            with self.subTest(name=name):
                for p in takes(name)[2*start:2*end + 1]:
                    # Lean faces 3° left of the neutral camera.
                    self.assertLess(abs(p["turn"] - 3 - p["orbit"]), limit)
        peek = score.CLIPS["DozePeek"][2]
        self.assertGreater(peek(96)["lookX"], .4)
        self.assertGreater(peek(119)["turn"] - peek(96)["turn"], 20)

    def test_horn_is_supported_under_the_tube_away_from_the_mouthpiece(self):
        import closeups

        for p in takes("Horn"):
            if p["blow"] != 1:
                continue
            closeups.aim(p, (0, 0, 0), (0, 0, 1))
            a, b = map(math.radians, (p["hornTip"], p["hornTurn"]))
            x, d, z = p["stageXR"], p["stageDR"], p["stageZR"] - .04
            reach = x*math.sin(b) + d*math.cos(b)
            height = z*math.sin(a) - reach*math.cos(a)
            along = z*math.cos(a) + reach*math.sin(a)
            self.assertTrue(.49 < along < .60, along)
            self.assertLess(height, -.08)
            self.assertAlmostEqual(math.hypot(x*math.cos(b) - d*math.sin(b), height), .38, delta=.012)

    def test_notes_float_up_and_shrink_before_the_next_attack(self):
        import closeups

        notes = {"Quaver": [], "QuaverEcho": []}
        for p in takes("Horn"):
            stage = Stage(p)
            closeups.pose(stage)
            for key, track in notes.items():
                size, (_, _, z), _ = stage.parts[key]
                track.append((size, z))
        for key, track in notes.items():
            phrases = [list(g) for visible, g in groupby(track, lambda row: row[0] >= .01) if visible]
            self.assertEqual(len(phrases), 4)
            for phrase in phrases:
                self.assertGreater(max(size for size, _ in phrase), .6)
                self.assertGreater(phrase[-1][1] - phrase[0][1], .7)
            for tick, ((a, _), (b, _)) in enumerate(zip(track, track[1:]), 1):
                self.assertLess(abs(a - b), .22, (key, tick / 2))

    def test_camera_returns_to_idle_and_uses_separate_staging_for_each_story(self):
        self.assertTrue(set(WITH_PROPS + INTIMATE) <= score.CLIPS.keys())
        for name in WITH_PROPS + INTIMATE:
            rows = takes(name)
            turn = [r.get("orbit", 0) for r in rows]
            self.assertLess(max(abs(a-b) for a,b in zip(turn, turn[1:])), 1.25, name)
            self.assertGreater(max(abs(x) for x in turn), 4, name)
            self.assertTrue(all(not p.get("dolly") for p in rows))
        self.assertGreater(max(p["overhead"] for p in takes("Row")), 10)
        self.assertLess(min(p["overhead"] for p in takes("Horn")), -5)
        self.assertGreater(max(abs(p["orbit"]) for p in takes("DozePeek")), 23)

    def test_no_prop_leaks_into_another_performance(self):
        self.assertTrue(set(WITH_PROPS) <= score.CLIPS.keys())
        from repertoire import STAGE_ACTS

        owners = {}
        for mod in STAGE_ACTS:
            for k in mod.JOINTS:
                self.assertNotIn(k, owners)
                owners[k] = mod
        for name, (n, _, sample) in score.CLIPS.items():
            for f in (0, n * .24, n * .5, n * .82, n):
                stage = Stage(sample(f))
                for mod in STAGE_ACTS:
                    mod.pose(stage)
                self.assertEqual(stage.parts.keys(), owners.keys())
                for bone, (size, _, _) in stage.parts.items():
                    if name not in owners[bone].CLIPS or f in (0, n):
                        self.assertLess(size, .01, (name, f, bone, size))


class Stage:
    def __init__(self, p):
        self.p = p
        self.parts = {}

    def v(self, key):
        return self.p.get(key, 0)

    def grip(self, side):
        return (.137, .637, 1.054) if side == "L" else (-.556, .327, 1.118)

    def place(self, bone, size, point, rot=(0, 0, 0)):
        assert bone not in self.parts
        assert all(map(math.isfinite, (size, *point, *rot)))
        self.parts[bone] = size, point, rot
