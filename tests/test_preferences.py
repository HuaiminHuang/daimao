import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from daimao.motion import Director, Frame
from daimao.state import View

LENGTHS = dict(Idle=150, Wave=3, Dance=2, SideIn=2, SideRun=3, SideLook=4, SideOut=3,
               SleepIn=2, Sleep=14, SleepOut=3, ThinkingIn=2, Thinking=12, ThinkingOut=2,
               DragIn=2, Drag=8, DragOut=2)


class RoutineTest(unittest.TestCase):
    def setUp(self):
        self.d = Director(LENGTHS, 0)
        self.tick = 0

    def step(self, count, state="idle"):
        frames = []
        for _ in range(count):
            frames.append(self.d.advance(View(state, "", 1, True), self.tick / 30))
            self.tick += 1
        return frames

    def test_reject_incomplete_acts(self):
        d = Director(dict(Idle=150, SideRun=1, Sleep=10), 0)
        for name in ("Side", "Sleep", "Dance"):
            with self.assertRaises(ValueError):
                d.request(name)

    def routine(self, *args):
        self.assertTrue(hasattr(self.d, "set_routine"))
        self.d.set_routine(*args)

    def test_whole_side_and_manual_return(self):
        self.routine("loop", "Side")
        self.assertEqual(self.d.shows["Side"], 15)
        self.assertIsNone(self.d.shows["Sleep"])
        self.assertNotIn("Pet", self.d.shows)
        self.step(1)
        self.d.request("Wave")
        self.assertEqual([f.clip for f in self.step(18)],
                         ["SideIn"] + ["SideRun"] * 6 + ["SideLook"] * 4 +
                         ["SideOut"] * 3 + ["Wave"] * 3 + ["SideIn"])

    def test_task_and_drag_leave_and_resume_sleep(self):
        self.routine("loop", "Sleep")
        self.assertEqual(self.step(5)[-1].clip, "Sleep")
        self.assertEqual([f.clip for f in self.step(6, "thinking")],
                         ["SleepOut"] * 3 + ["ThinkingIn"] * 2 + ["Thinking"])
        self.assertEqual(self.step(5)[-1].clip, "Sleep")
        self.d.drag(True)
        self.assertEqual(self.step(6)[-1].clip, "Drag")
        self.d.drag(False)
        self.assertEqual(self.step(12)[-1].clip, "Sleep")
        self.d.request("Dance")
        self.assertIn(Frame("Dance", 1), self.step(10))
        self.assertEqual(self.step(5)[-1].clip, "Sleep")

    def test_interval_waits_again_after_one_shot(self):
        self.routine("interval", "Dance", 10)
        self.assertEqual(self.step(1), [Frame("Dance", 1)])
        self.assertEqual(self.step(1), [Frame("Dance", 2)])
        self.assertEqual({f.clip for f in self.step(300)}, {"Idle"})
        self.assertIn(Frame("Dance", 1), self.step(85))
        self.routine("idle")
        self.assertEqual({f.clip for f in self.step(2000)}, {"Idle"})
        with self.assertRaises(ValueError):
            self.routine("interval", "Sleep", 30)

    def test_pinning_the_playing_show_counts_it_as_the_first_play(self):
        self.d.request("Wave")
        self.assertEqual(self.step(1), [Frame("Wave", 1)])
        self.routine("loop", "Wave")
        self.routine("interval", "Wave", 5)
        self.assertEqual(self.step(2), [Frame("Wave", 2), Frame("Wave", 3)])
        self.assertEqual({f.clip for f in self.step(150)}, {"Idle"})
        self.assertIn(Frame("Wave", 1), self.step(3))

    def test_side_run_finishes_both_laps_then_rests_when_pinned(self):
        self.routine("loop", "Side")
        self.assertEqual(self.step(4)[-1], Frame("SideRun", 2))
        self.routine("interval", "Side", 5)
        self.assertEqual([f.clip for f in self.step(11)],
                         ["SideRun"] * 4 + ["SideLook"] * 4 + ["SideOut"] * 3)
        self.assertEqual({f.clip for f in self.step(150)}, {"Idle"})
        self.assertIn(Frame("SideIn", 1), self.step(3))

    def test_interval_edit_keeps_elapsed_rest_and_never_queues_a_second_play(self):
        self.routine("interval", "Dance", 30)
        self.assertEqual(self.step(1), [Frame("Dance", 1)])
        self.routine("interval", "Dance", 10)
        self.assertEqual(self.step(1), [Frame("Dance", 2)])
        self.assertEqual({f.clip for f in self.step(90)}, {"Idle"})
        self.routine("interval", "Dance", 5)
        self.assertEqual({f.clip for f in self.step(60)}, {"Idle"})
        self.assertIn(Frame("Dance", 1), self.step(3))

    def test_new_interval_show_starts_at_the_next_cut(self):
        self.routine("interval", "Dance", 30)
        self.assertEqual(self.step(1), [Frame("Dance", 1)])
        self.routine("interval", "Wave", 5)
        self.assertEqual(self.step(2), [Frame("Dance", 2), Frame("Wave", 1)])

    def test_loop_no_skips_after_stall(self):
        self.routine("loop", "Wave")
        self.assertEqual([f.number for f in self.step(4)], [1, 2, 3, 1])
        self.tick += 1000
        self.assertEqual(self.step(1), [Frame("Wave", 2)])

    def test_interval_survives_rebind_without_random_delay(self):
        self.routine("interval", "Wave", 10)
        self.d.rebind(0)
        self.assertIn(Frame("Wave", 1), self.step(320))


class ConfigTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, HOME=temp.name, XDG_CONFIG_HOME=temp.name + "/cfg")
        env.start()
        self.addCleanup(env.stop)
        self.path = Path(temp.name) / "cfg/daimao/preferences.json"
        self.assertIsNotNone(importlib.util.find_spec("daimao.preferences"))
        from daimao import preferences
        self.p = preferences

    def test_private_atomic_round_trip(self):
        pref = self.p.Preferences("mint", "moon", "interval", "Wave", 60)
        self.assertEqual(self.p.load(LENGTHS), self.p.Preferences())
        self.assertFalse(self.path.exists())
        self.p.save(pref)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777, 0o700)
        self.assertNotIn("source", json.loads(self.path.read_text()))
        self.assertEqual(self.p.load(LENGTHS), pref)
        with patch("os.replace", side_effect=OSError), self.assertRaises(OSError):
            self.p.save(self.p.Preferences())
        self.assertEqual(self.p.load(LENGTHS), pref)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(self.p.load({"Idle": 150}).mode, "random")

    def test_preview_requires_explicit_boolean_and_survives_relaunch(self):
        self.path.parent.mkdir(mode=0o700, parents=True)
        for raw in ('{"skin":"mint"}', '{"codex_preview":"false"}', '{"codex_preview":1}'):
            self.path.write_text(raw)
            self.assertFalse(self.p.load(LENGTHS).codex_preview)
        self.p.save(self.p.Preferences(codex_preview=True))
        self.assertTrue(self.p.load(LENGTHS).codex_preview)
        self.p.save(self.p.Preferences(codex_preview=False))
        self.assertNotIn("codex_preview", json.loads(self.path.read_bytes()))

    def test_corruption_and_symlink(self):
        self.path.parent.mkdir(mode=0o700, parents=True)
        for data in (b"{", b"\xff", b"[]", b'{"skin":[]}', b'{"interval":true}',
                     b'{"mode":"loop","show":"Pet"}', b'{"mode":"interval","show":"Sleep"}'):
            self.path.write_bytes(data)
            self.assertEqual(self.p.load(LENGTHS), self.p.Preferences())
        target = self.path.with_suffix(".other")
        self.path.rename(target)
        self.path.symlink_to(target)
        self.p.save(self.p.Preferences())
        self.assertFalse(self.path.is_symlink())
        self.assertIn("Sleep", target.read_text())

    def test_rollback_keeps_appearance_and_leaves_unavailable_pin_on_disk(self):
        pref = self.p.Preferences("mint", "moon", "interval", "Nibble", 75)
        self.p.save(pref)
        raw = self.path.read_bytes()
        self.assertEqual(self.p.load(LENGTHS), self.p.Preferences("mint", "moon", "random", None, 75))
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(self.p.load(dict(LENGTHS, Nibble=240)), pref)

    def test_unknown_pin_and_invalid_intervals_remain_invalid_on_rollback(self):
        for name, seconds in (("missing", 30), ("Nibble", -1), ("Nibble", True)):
            self.p.save(self.p.Preferences("mint", "moon", "loop", name, seconds))
            self.assertEqual(self.p.load(LENGTHS), self.p.Preferences())
