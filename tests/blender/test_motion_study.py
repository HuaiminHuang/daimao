"""Read the gestures at playback speed; sample the joins at bake speed."""

import math
import unittest
from itertools import groupby

from tests.blender import motion_path

with motion_path():
    import ball
    import score
    from motion_study import ALTERNATES, CLIPS, MARKS, ORDER


def poses(name):
    n, _, sample = CLIPS[name]
    return [sample(i) for i in range(n)]


class MotionStudy(unittest.TestCase):
    def test_full_score_includes_the_front_jabs_run_and_high_throw(self):
        self.assertEqual(score.CLIPS["Boxer"][0], 198)
        self.assertEqual(score.CLIPS["SideRun"][0], 20)
        for name, (n, kind, sample) in CLIPS.items():
            actual = score.CLIPS[name]
            self.assertEqual(actual[:2], (n, kind))
            for tick in range(2*n+1):
                self.assertEqual(actual[2](tick/2), sample(tick/2), (name, tick))
        self.assertEqual(score.MARKS["Boxer"], MARKS["Boxer"])

    def test_review_reel_stays_separate_from_the_release(self):
        study = score.manifest(CLIPS, ORDER, "study")
        self.assertNotEqual(study["version"], score.manifest()["version"])
        self.assertNotIn("Foxtail", study["sequence"])
        self.assertNotIn("Foxtail", ALTERNATES)
        self.assertIn("Foxtail", score.manifest()["sequence"])
        self.assertEqual(study["sequence"].count("SideRun"), 2)
        for name, (n, kind, sample) in CLIPS.items():
            if kind == "once":
                self.assertTrue(all(0 < f < n for f, _ in MARKS[name]))
                for end in (0, n):
                    for key, value in sample(end).items():
                        self.assertAlmostEqual(value, 0, places=6, msg=(name, end, key))

    def test_boxer_builds_speed_then_stops_in_guard_before_relaxing(self):
        frames = poses("Boxer")
        self.assertTrue(180 <= len(frames) <= 210)
        hits = []
        for hand in "LR":
            depth = [p.get("stageD" + hand, 0) for p in frames]
            hits.extend((i, hand) for i in range(1, len(depth)-1)
                        if depth[i] > 1.24 and depth[i-1] < depth[i] >= depth[i+1])
        hits.sort()
        self.assertGreaterEqual(len(hits), 24)
        intervals = [b-a for (a, _), (b, _) in zip(hits, hits[1:])]
        self.assertTrue(all(8 <= t <= 11 for t in intervals[:2]))
        self.assertLessEqual(max(intervals), 11)
        self.assertTrue(any(6 <= t <= 10 for t in intervals))
        self.assertTrue(all(t in (3, 4) for t in intervals[-5:]))
        self.assertGreaterEqual(len(frames)-hits[-1][0], 30)
        self.assertGreater(max(p["nod"] for p in frames[hits[-1][0]:]), 15)
        self.assertGreater(max(p["turn"] for p in frames)-min(p["turn"] for p in frames), 35)
        # Limit the combined head rotation through a duck. The baked ear tips
        # carry extra momentum when the turn and nod peak together.
        head = [(p["turn"], p["nod"], p["tilt"]) for p in frames]
        self.assertLess(max(math.dist(a, b) for a, b in zip(head, head[1:])), 9.5)
        for (a, hand), (b, other) in zip(hits, hits[1:]):
            self.assertNotEqual(hand, other)
            p = frames[a]
            self.assertTrue(.20 < p["stageD"+hand] - p["stageD"+other] < .35)
            self.assertTrue(.12 < p["stageZ"+hand] - p["stageZ"+other] < .32)
            self.assertTrue(.53 < p["stageXL"] - p["stageXR"] < .68)

    def test_boxer_steps_out_then_holds_the_wide_stance_through_the_last_punch(self):
        n, _, sample = CLIPS["Boxer"]
        frames = [sample(i/2) for i in range(2*n+1)]
        for side in "LR":
            for key, minimum in (("sidestep", .10), ("splay", 10)):
                marks = [p.get(key+side, 0) for p in frames]
                self.assertGreater(min(marks[42:311]), minimum)
                self.assertEqual(len(set(marks[42:311])), 1)
                for i, (a, b) in enumerate(zip(marks, marks[1:])):
                    if a != b:
                        self.assertGreater(min(p["step"+side] for p in frames[i:i+2]), .005)
        for i, p in enumerate(frames):
            self.assertEqual(min(p["stepL"], p["stepR"]), 0)
            if 42 <= i <= 310:
                self.assertEqual(p["stepL"] + p["stepR"], 0)

    def test_first_two_jabs_stay_at_chest_height_as_the_shoulders_turn(self):
        sample = CLIPS["Boxer"][2]
        for f, hand in ((25, "L"), (35, "R")):
            prep, hit = sample(f-5), sample(f)
            self.assertGreater(abs(hit["twist"] - prep["twist"]), 8)
            self.assertGreater(hit["rise"] - prep["rise"], .025)
            self.assertLess(abs(hit["nod"]), 9)
            path = [sample(f-t/2) for t in range(11)]
            for axis, limit in (("X", .26), ("Z", .24), ("D", .32)):
                values = [p["stage"+axis+hand] for p in path]
                self.assertLess(max(values)-min(values), limit)
            self.assertLess(hit["stageZ"+hand], 1.31)

    def test_fast_paws_hold_a_compact_guard_as_the_head_swings(self):
        sample = CLIPS["Boxer"][2]
        for i in range(218, 311):
            p = sample(i/2)
            self.assertLess(abs((p["stageXL"]+p["stageXR"])/2), .34)
            for side in "LR":
                self.assertTrue(.98 < p["stageD"+side] < 1.4)
                self.assertTrue(.94 < p["stageZ"+side] < 1.45)

    def test_duck_and_windup_share_the_same_crouch(self):
        # Stacking both drops buries the support foot behind the belly.
        sample = CLIPS["Boxer"][2]
        for start, end in ((45, 61), (74, 92)):
            duck = [sample(i/2) for i in range(start*2, end*2)]
            self.assertGreater(max(p["nod"] for p in duck), 16)
            self.assertGreater(min(p["rise"] for p in duck), -.20)

    def test_head_swings_from_cheek_to_cheek_while_the_fists_alternate(self):
        frames = poses("Boxer")[109:156]
        # A clear silhouette change on both sides of centre, several times
        # with the lens locked. The chin travels up and down during the sweep.
        sides = [p["tilt"] > 0 for p in frames if abs(p["tilt"]) > 11]
        swings = [len(list(group)) for _, group in groupby(sides)]
        self.assertGreaterEqual(len(swings), 6)
        self.assertGreaterEqual(min(swings[1:-1]), 2)
        for key, span in (("tilt", 35), ("turn", 20), ("nod", 15), ("bank", 9)):
            values = [p.get(key, 0) for p in frames]
            self.assertGreater(max(values)-min(values), span, key)

    def test_two_flight_phases_and_a_moving_loop_seam(self):
        frames = poses("SideRun")
        flights = [list(group) for air, group in groupby(frames, lambda p: p["jump"] > .01) if air]
        self.assertEqual(len(flights), 2)
        for group in flights:
            self.assertGreaterEqual(len(group), 3)
            peak = max(group, key=lambda p: p["jump"])
            self.assertGreater(abs(peak["strideL"]-peak["strideR"]), .4)
            self.assertGreater(peak["jump"], .055)
        self.assertGreater(abs(frames[1]["strideL"] - frames[-1]["strideL"]), .1)
        for side in "LR":
            self.assertTrue(any(p["jump"] == p["step"+side] == p["stride"+side] == 0 for p in frames))

    def test_profile_joins_including_urgent_exit(self):
        for before in ("SideIn", "SideRun", "SideLook"):
            n, _, sample = CLIPS[before]
            for after in ("SideRun", "SideLook", "SideOut"):
                other = CLIPS[after][2]
                for key in sample(n).keys() | other(0).keys():
                    self.assertAlmostEqual(sample(n).get(key, 0), other(0).get(key, 0), places=5)
                for key in ("strideL", "reachL", "reachR"):
                    self.assertAlmostEqual(sample(n)[key]-sample(n-.5)[key],
                                           other(.5)[key]-other(0)[key], delta=.016)

    def test_boxing_keeps_the_idle_front_camera_throughout(self):
        for library in (CLIPS, ALTERNATES):
            n, _, sample = library["Boxer"]
            for tick in range(2*n+1):
                p = sample(tick/2)
                for key in ("shot", "orbit", "overhead", "dolly", "yaw"):
                    self.assertEqual(p.get(key, 0), 0, (tick/2, key))

    def test_camera_leaves_the_front_and_holds_through_the_action(self):
        for name, start, end in (("Toss", 89, 102), ("Fumble", 55, 123)):
            for label, library in (("main", CLIPS), ("alt", ALTERNATES)):
                with self.subTest(name=name, camera=label):
                    sample = library[name][2]
                    frames = [sample(i/2) for i in range(2*start, 2*end+1)]
                    self.assertTrue(all(abs(p.get("orbit", 0)) >= 30 for p in frames))
                    for key in ("orbit", "overhead", "span", "distance", "centerX", "centerD", "centerZ"):
                        self.assertEqual(len({p[key] for p in frames}), 1)
        self.assertGreater(poses("Toss")[76]["overhead"], 20)
        self.assertGreater(ALTERNATES["SideRun"][2](10)["overhead"], 20)
        for p in poses("SideRun"):
            self.assertGreater(abs(p["yaw"]-p["orbit"]), 55)

    def test_low_throw_view_opens_out_before_the_catch(self):
        sample = ALTERNATES["Toss"][2]
        self.assertTrue(20 <= sample(56)["orbit"] <= 40)
        self.assertLess(sample(56)["overhead"], -5)
        self.assertGreater(sample(89)["orbit"], 60)
        for f in range(53, 89):
            self.assertTrue(0 <= sample(f+1)["orbit"] - sample(f)["orbit"] < 2.6)
        self.assertEqual(len({p["orbit"] for p in poses("Toss")[55:103]}), 1)

    def test_alternate_cameras_preserve_the_same_performance_and_return_home(self):
        camera = {"shot", "orbit", "overhead", "distance", "span", "centerX", "centerD", "centerZ"}
        for name, (n, kind, sample) in CLIPS.items():
            alt_n, alt_kind, alt = ALTERNATES[name]
            self.assertEqual((n, kind), (alt_n, alt_kind))
            if name != "Boxer":
                self.assertGreater(abs(sample(n/2)["overhead"] - alt(n/2)["overhead"]), 5)
            for tick in range(2*n+1):
                a, b = sample(tick/2), alt(tick/2)
                self.assertEqual({k: v for k, v in a.items() if k not in camera},
                                 {k: v for k, v in b.items() if k not in camera})
            for take in (sample, alt):
                for f in (0, n):
                    if kind == "once" or (kind == "enter" and f == 0) or (kind == "exit" and f == n):
                        self.assertFalse(any(take(f).get(key, 0) for key in camera))
                    else:
                        loop = CLIPS if take is sample else ALTERNATES
                        self.assertEqual([take(f)[key] for key in sorted(camera)],
                                         [loop["SideRun"][2](0)[key] for key in sorted(camera)])

    def test_free_paws_follow_the_ball_without_splaying(self):
        for name in ("Toss", "Fumble"):
            frames = poses(name)
            for p in frames[70:81]:
                self.assertLess(p["stageXL"] - p["stageXR"], 1.1)
                self.assertLess(abs(p["stageXR"]), .75)
            for side in "LR":
                depths = [p["stageD"+side] for p in frames[49:103]]
                self.assertLess(max(depths), 1.34, name)
                self.assertLess(max(p["stageD"+side] for p in frames[70:81]), 1.08, name)
                self.assertLess(max(abs(b-a) for a, b in zip(depths, depths[1:])), .09)
            for f in range(56, 97):
                for axis in "XDZ":
                    self.assertEqual(frames[f]["ball"+axis], ball.CLIPS[name][2](f)["ball"+axis])
            for i in range(44, 2 * (122 if name == "Fumble" else 96) + 40):
                p = CLIPS[name][2](i/2)
                for side in "LR":
                    gap = math.dist([p["stage"+a+side] for a in "XDZ"], [p["ball"+a] for a in "XDZ"])
                    self.assertGreater(gap, .508, (name, i/2, side))
                    if i <= 112 or i >= (244 if name == "Fumble" else 192):
                        self.assertLess(gap, .527)
