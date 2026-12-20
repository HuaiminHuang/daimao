"""Timing and readability of the authored poses, sampled on the Blender key grid."""

import importlib.util
import json
import unittest
from math import isfinite
from pathlib import Path

from tests.blender import motion_path


class ScoreTest(unittest.TestCase):
    @motion_path()
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("score"), "No continuous motion score")
        import score

        self.score = score
        self.clips = score.CLIPS

    def rows(self, name):
        count, _, sample = self.clips[name]
        return [sample(i / 2) for i in range(2 * count + 1)]

    def test_continuous_30hz_export_matches_the_review_order(self):
        data = self.score.manifest()
        album = Path(__file__).resolve().parents[2] / "daimao/albums/v0.5.json"
        self.assertEqual(data, json.loads(album.read_text()))
        self.assertEqual(data["fps"], 30)
        self.assertEqual(set(data["sequence"]), self.clips.keys())
        self.assertEqual([c["name"] for c in data["clips"]], list(dict.fromkeys(data["sequence"])))
        self.assertEqual(data["version"], "0.5")
        self.assertGreaterEqual(sum(c["frames"] for c in data["clips"]), 6500)
        self.assertGreaterEqual(len(data["clips"]), 65)
        self.assertNotIn("Twirl", data["sequence"])
        for name in self.clips:
            rows = self.rows(name)
            self.assertTrue(all(isfinite(x) for row in rows for x in row.values()), name)
        # Keep the two hand-authored breaths and the brief close at their real time.
        idle = self.rows("Idle")
        self.assertEqual(len(idle), 301)
        self.assertEqual([i for i, p in enumerate(idle) if p["blink"] == 1], [98, 99, 100])
        self.assertGreater(idle[55]["breath"], idle[205]["breath"])
        self.assertNotEqual(idle[25]["breath"], idle[26]["breath"])

    def test_added_performances_rejoin_lean_and_do_not_slide(self):
        for name in ("Listen", "Rub", "Peekaboo", "Dance", "Foxtail", "FoxtailIdle", "Flutter", "Groove", "WorkLand"):
            self.assertIn(name, self.clips)
            samples = self.rows(name)
            for row in (samples[0], samples[-1]):
                for key, value in row.items():
                    if key == "yaw":
                        value -= 360 * round(value / 360)
                    self.assertAlmostEqual(value, 0, places=6, msg=(name, key))
            for i, pose in enumerate(samples):
                for key in ("blink", "winkL", "winkR", "mouth", "guideL", "guideR", "butterfly"):
                    self.assertTrue(-1e-6 <= pose.get(key, 0) <= 1.000001, (name, i, key))
                if not pose.get("jump"):
                    self.assertFalse(pose.get("stepL", 0) and pose.get("stepR", 0), (name, i))
                if i and pose.get("yaw") != samples[i - 1].get("yaw"):
                    self.assertGreater(pose["jump"], 0, (name, i, pose))
                    self.assertGreater(samples[i - 1]["jump"], 0, (name, i))

    def test_codex_long_idle_exposures_read_as_two_open_eyed_glances(self):
        with motion_path():
            from codex_sheet import MINI_ROWS, ROWS

        idle = self.clips["Idle"][2]
        for samples in (ROWS[0][-1], MINI_ROWS[0][1]):
            holds = [idle(n - 1) for n in samples]
            self.assertTrue(all(p["blink"] < .02 for p in holds))
            self.assertLess(min(p.get("lookX", 0) for p in holds), -.3)
            self.assertGreater(max(p.get("lookX", 0) for p in holds), .3)
            self.assertGreater(max(abs(p["tilt"]) for p in holds), 2)
            self.assertLess(max(abs(p["turn"]) for p in holds), 6)
        for tick in range(301):
            f = tick / 2
            if min(abs(f - splice) for splice in (0, 71.25, 150)) <= 8:
                p = idle(f)
                self.assertTrue(all(abs(p[k]) < .001 for k in ("lookX", "lookY", "turn", "tilt")))

    def test_brisk_work_has_four_distinct_impulses_and_phase_matched_exits(self):
        groove = self.rows("Groove")
        for offset, foot in ((0, "L"), (16, "R"), (32, "L"), (48, "R")):
            beat = groove[offset:offset+17]
            self.assertGreater(max(p["step" + foot] for p in beat), 0.075)
            self.assertLess(abs(beat[-1]["step" + foot]), 1e-6)
            self.assertLess(abs(beat[0]["step" + foot]), 1e-6)
        work = self.clips["Working"][2]
        for clip, moment, phase in [("Groove", 0, 0), ("Groove", 16, 0), ("WorkLand", 0, 16)]:
            action = self.clips[clip][2]
            dt = 0.00001
            for key in ("sway", "upL", "upR", "twist", "tilt", "rise"):
                actual = (action(moment+dt)[key] - action(moment)[key]) / dt
                expected = (work(phase+dt)[key] - work(phase)[key]) / dt
                self.assertAlmostEqual(actual, expected, delta=.001, msg=(clip, moment, key))
        self.assertGreater(max(p["turn"] for p in self.rows("Working")), 5)
        self.assertLess(min(p["turn"] for p in self.rows("Working")), -5)

    def test_listen_rub_and_peek_are_distinct(self):
        ear = self.rows("Listen")
        self.assertGreater(max(abs(p["earL"]-p["earR"]) for p in ear), 10)
        self.assertGreater(max(abs(p["turn"]) for p in ear), 14)
        self.assertTrue(any(abs(p["lookX"])>.6 and abs(p["turn"])<4 for p in ear))
        rub = self.rows("Rub")
        self.assertGreater(sum(p["blink"]>.92 and p["guideL"]>.93 for p in rub), 20)
        self.assertGreater(max(p["guideL"] for p in rub), .99)
        peek = self.rows("Peekaboo")
        self.assertGreater(sum(min(p["guideL"],p["guideR"])>.95 for p in peek), 14)
        # Keep the free paw outside the hood while it leaves and re-covers the eye.
        self.assertTrue(any(p["guideL"]>.9 and p.get("pawXR", 0)<-.92 and p["blink"]<.1 for p in peek))
        for p in peek[34:93]:
            self.assertLess(p["pawYR"], -1.0)

    def test_foxtail_is_offered_facing_forward_with_a_delayed_tip(self):
        for name, frames in (("Foxtail", 300), ("FoxtailIdle", 144)):
            self.assertIn(name, self.clips)
            self.assertEqual(self.clips[name][0], frames)
            poses = self.rows(name)
            self.assertTrue(all(abs(p.get("yaw", 0)) < 5 and abs(p["turn"]) < 14 for p in poses))
            self.assertTrue(all(not p.get("jump") for p in poses))
            self.assertGreater(sum(p["grass"] > .99 and p["blink"] < .1 for p in poses), frames)
            self.assertGreater(max(abs(p["tipBend"]) for p in poses), 10)
            self.assertTrue(any(p["offer"] > .9 and p["lookY"] > .35 for p in poses))
        full = self.rows("Foxtail")
        self.assertLess(min(p["sweep"] for p in full), -22)
        self.assertGreater(max(p["pitch"] for p in full), 100)
        strokes = [i for i, p in enumerate(full[1:], 1) if p["sweep"] < -17 <= full[i-1]["sweep"]]
        self.assertGreaterEqual(len(strokes), 4)
        self.assertTrue(all(full[i]["tipBend"] > 6 for i in strokes))

    def test_camera_descends_before_the_close_pass_and_gaze_returns_to_viewer(self):
        for name, (n, _, action) in self.clips.items():
            views = [action(i/2).get("dolly", 0) for i in range(2*n+1)]
            self.assertEqual((views[0], views[-1]), (0, 0))
            if name not in ("Foxtail", "FoxtailIdle"):
                self.assertFalse(any(views), name)
                continue
            self.assertGreaterEqual(max(views), .65)
            self.assertLessEqual(max(views), 1)
            self.assertLess(max(abs(a-b) for a,b in zip(views, views[1:])), .055)
        full = self.rows("Foxtail")
        self.assertTrue(all(p["dolly"] == 1 for p in full if p["extend"] > .9))
        self.assertTrue(any(p["lookX"] > .5 and p["lookY"] > .3 for p in full[:48]))
        self.assertGreater(sum(p["pitch"] > 95 and p["lookY"] < -.24 and p["nod"] > 12 for p in full), 32)
        self.assertGreater(sum(abs(p["lookX"]) < .22 and p["dolly"] == 1 and p["blink"] < .1 for p in full), 12)
        self.assertTrue(any(p["lookX"] > .25 and p["lookY"] > .10 for p in full[-60:]))

    def test_eyes_follow_the_wrist_before_meeting_the_lens(self):
        # The tuft is still high on screen right on both approaches. Looking
        # to the opposite cheek here anticipates the sweep by almost 1/3 s.
        for name, right, contact in (
            ("Foxtail", (23, 48, 53, 123, 138, 150, 198, 258), (69, 75, 82, 167, 172, 228)),
            ("FoxtailIdle", (26, 47, 56, 99), (69, 76)),
        ):
            sample = self.clips[name][2]
            for f in right:
                self.assertGreater(sample(f)["lookX"], .28, (name, f))
            for f in contact:
                p = sample(f)
                self.assertLess(abs(p["lookX"]), .16, (name, f))
                self.assertLess(p["lookY"], -.21, (name, f))
                self.assertLess(p["blink"], .05, (name, f))
        self.assertLess(self.clips["Foxtail"][2](98)["lookX"], -.3)
        for name in ("Foxtail", "FoxtailIdle"):
            rows = self.rows(name)
            for k in ("lookX", "lookY"):
                self.assertLess(max(abs(a[k]-b[k]) for a, b in zip(rows, rows[1:])), .15)

    def test_foxtail_reacts_to_the_find_then_winks_during_the_return(self):
        for name, present, smile in (("Foxtail", 74, 98), ("FoxtailIdle", 50, 76)):
            sample = self.clips[name][2]
            # Let the first surprised expression settle back into the curved
            # mouth before the viewer gets a smile on the forward stroke.
            self.assertGreater(sample(26)["mouth"], .35, name)
            self.assertLess(sample(present)["mouth"], .1, name)
            self.assertGreater(sample(smile)["mouth"], .35, name)
            self.assertGreater(sample(smile)["mood"], sample(26)["mood"] + .25)
            rows = self.rows(name)
            for k in ("mouth", "mood"):
                self.assertLess(max(abs(a[k]-b[k]) for a, b in zip(rows, rows[1:])), .15)
        wink = [p for p in self.rows("Foxtail") if p["winkR"] > .95]
        self.assertGreaterEqual(len(wink), 5)
        self.assertTrue(all(p["blink"] == 0 and p["mouth"] > .4 and p["dolly"] > .95 for p in wink))
        self.assertFalse(any(p["winkR"] for p in self.rows("FoxtailIdle")))

    def test_lens_reaches_the_underside_before_the_head_tips_forward(self):
        sample = self.clips["Foxtail"][2]
        lift, meet = sample(44), sample(74)
        self.assertGreater(lift["dolly"], .98)
        self.assertGreater(meet["nod"] - lift["nod"], 15)
        self.assertLess(lift["pitch"], 30)
        self.assertGreater(meet["pitch"], 125)
        for name in ("Foxtail", "FoxtailIdle"):
            rows = self.rows(name)
            self.assertTrue(any(p["bendDepth"] < -12 and p.get("tipDrop", 0) > 6 for p in rows))

    def test_dance_and_visitor_contain_follow_through(self):
        dance = self.rows("Dance")
        self.assertTrue(any(p["stepL"]>.1 and p["guideR"]>.8 for p in dance))
        self.assertTrue(any(p["stepR"]>.1 and p["guideL"]>.8 for p in dance))
        self.assertGreater(max(p["tilt"] for p in dance)-min(p["tilt"] for p in dance), 20)
        flutter = self.rows("Flutter")
        self.assertTrue(any(p["butterfly"]==1 and p["perch"]==1 for p in flutter))
        self.assertGreater(sum(p["perch"]==1 for p in flutter), 25)
        self.assertGreater(max(p["flap"] for p in flutter), 40)
        self.assertGreater(max(p["lookX"] for p in flutter)-min(p["lookX"] for p in flutter), 1)


if __name__ == "__main__":
    unittest.main()
