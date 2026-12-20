"""Public task playback and preferences, with synthetic Codex turns only."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from daimao import preferences
from daimao.motion import Director
from daimao.reactions import Rule, wording
from daimao.state import CodexSessions
from tests.desktop.fixtures import A, B, C, packet

LENGTHS = dict(Idle=150, Wave=3, Pet=4, Dance=120, WorkIn=8, Working=32, WorkOut=8,
               WorkLand=8, Groove=32, ThinkingIn=2, Thinking=20, ThinkingOut=2)


class CodexPlayback(unittest.TestCase):
    def setUp(self):
        self.sessions = CodexSessions()
        self.director = Director(LENGTHS, 0)
        self.tick = 0

    def send(self, event, number=1, **fields):
        self.sessions.feed(packet((A, B, C)[number - 1], event, **fields), self.tick / 30)

    def play(self, count):
        frames = []
        for _ in range(count):
            now = self.tick / 30
            frames.append(self.director.advance(self.sessions.view(now), now).clip)
            self.tick += 1
        return frames

    def test_sequence_changes_only_at_cut_and_short_tool_does_not_start_a_show(self):
        self.director.set_reactions({
            "thinking": Rule("sequence", ("Wave", "Pet")),
            "working": Rule("fixed", ("Pet",)),
        })
        self.send("start")
        self.assertEqual(self.play(1), ["Wave"])
        self.send("tool_start", id="short")
        self.assertEqual(self.play(2), ["Wave"] * 2)
        self.send("tool_end", id="short")
        self.assertEqual(self.play(7), ["Pet"] * 4 + ["Wave"] * 3)
        self.send("stopping")
        self.assertEqual(set(self.play(20)), {"Idle"})

    def test_mixed_sessions_keep_hint_and_jump_while_body_follows_worker(self):
        rules = {
            "permission": Rule("fixed", ("Wave",), "可能需要你"),
            "working": Rule("fixed", ("Pet",)),
        }
        self.director.set_reactions(rules)
        for n in range(1, 4):
            self.send("start", n)
        self.send("permission")
        self.send("tool_start", 2, id="call")
        self.send("stopping", 3)
        view = self.sessions.view(0)
        self.assertEqual(wording(view, rules), "#3 收尾 ↗ · 2会话 · 可能需要你")
        self.assertIn("确认", view.label)
        self.assertEqual(self.play(10), ["Idle"] * 6 + ["Pet"] * 4)
        self.send("stopping", 2)
        self.assertEqual(self.play(7), ["Wave"] * 3 + ["Idle"] * 4)

    def test_random_choices_do_not_repeat_and_restoring_defaults_finishes_the_pose(self):
        self.director.set_reactions({"thinking": Rule("random", ("Wave", "Pet"))})
        self.send("start")
        self.assertCountEqual(self.play(7), ["Wave"] * 3 + ["Pet"] * 4)
        first = self.play(1)[0]
        self.director.set_reactions({})
        self.assertEqual(self.play(LENGTHS[first]), [first] * (LENGTHS[first] - 1) + ["ThinkingIn"])

    def test_muted_state_keeps_status_and_does_not_trigger_random_idle(self):
        self.director.set_reactions({"thinking": Rule("quiet")})
        self.send("start")
        self.assertEqual(set(self.play(1800)), {"Idle"})
        self.assertEqual(self.sessions.view(60).state, "thinking")

    def test_expired_failure_does_not_replay_after_retry(self):
        self.director.set_reactions({"request_failed": Rule("fixed", ("Pet",))})
        self.send("thinking", id="try")
        self.play(3)
        self.send("step_failed", id="try")
        self.play(1)
        self.send("thinking", id="retry")
        self.assertNotIn("Pet", self.play(30))

    def test_same_hint_does_not_play_twice_when_another_session_takes_over(self):
        self.director.set_reactions({"permission": Rule("fixed", ("Wave",)), "thinking": Rule("quiet")})
        self.send("start")
        self.send("permission")
        self.assertEqual(self.play(4), ["Wave"] * 3 + ["Idle"])
        self.send("start", 2)
        self.play(2)
        self.send("stopping", 2)
        self.assertNotIn("Wave", self.play(15))
        # A fresh hint in the same turn should still play.
        self.send("thinking")
        self.play(1)
        self.send("permission")
        self.assertIn("Wave", self.play(15))

    def test_editing_another_state_does_not_restart_a_sequence(self):
        rule = Rule("sequence", ("Wave", "Pet"))
        self.director.set_reactions({"thinking": rule})
        self.send("start")
        self.assertEqual(self.play(3), ["Wave"] * 3)
        self.director.set_reactions({"thinking": rule, "working": Rule("quiet")})
        self.assertEqual(self.play(4), ["Pet"] * 4)

    def test_temporary_hint_explains_wait_only_until_its_action_starts(self):
        self.director.set_reactions({"permission": Rule("fixed", ("Wave",))})
        self.director.request("Pet")
        self.play(1)
        self.send("start")
        self.send("permission")
        self.assertEqual(self.play(3), ["Pet"] * 3)
        self.assertEqual(self.director.transition, "cut")
        self.assertEqual(self.play(1), ["Wave"])
        self.assertIsNone(self.director.transition)


class CodexSettings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.path = Path(tmp.name) / "daimao/preferences.json"

    def test_save_restore_and_omit_defaults_for_older_readers(self):
        rules = {"thinking": Rule("random", ("Wave", "Pet"), "想一想")}
        prefs = preferences.Preferences(skin="mint", reactions=rules)
        preferences.save(prefs)
        self.assertEqual(preferences.load(LENGTHS), prefs)
        self.assertEqual(preferences.load({"Idle": 150}).reactions, {})
        self.assertEqual(preferences.load(LENGTHS), prefs)
        preferences.save(preferences.Preferences())
        self.assertNotIn("reactions", json.loads(self.path.read_bytes()))

    def test_invalid_or_overlong_binding_retains_other_settings(self):
        preferences.save(preferences.Preferences())
        for bad in (None, 3, {"mode": "fixed", "shows": ["Dance"]},
                    {"mode": "fixed", "shows": ["Sleep"]}, {"mode": "random", "shows": ["Wave", "Wave"]},
                    {"text": "#4 收尾 ↗"}, {"text": "a\nb"}, {"text": "\ud800"},
                    {"mode": "fixed", "shows": "Wave"}, {"mode": "sequence", "shows": [[]]}):
            data = {"skin": "mint", "reactions": {"working": bad, "thinking": {"mode": "quiet"}}}
            self.path.write_text(json.dumps(data))
            self.assertEqual(preferences.load(LENGTHS), preferences.Preferences(
                skin="mint", reactions={"thinking": Rule("quiet")}))
