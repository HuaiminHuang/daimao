import unittest
from unittest.mock import patch

from daimao.motion import Director, Frame
from daimao.state import CodexSessions
from tests.desktop.fixtures import A, B, packet
from tests.fixtures_daimao import LENGTHS


class RandomIdleTest(unittest.TestCase):
    def setUp(self):
        delay = patch("daimao.motion.uniform", min)
        delay.start()
        self.addCleanup(delay.stop)
        self.sessions = CodexSessions()
        self.player = Director(LENGTHS, 0)
        self.tick = 0

    def play(self, ticks, *events):
        for event in events:
            self.sessions.feed(event, self.tick / 30)
        frames = []
        for _ in range(ticks):
            now = self.tick / 30
            frames.append(self.player.advance(self.sessions.view(now), now))
            self.tick += 1
        return frames

    def test_idle_body_pauses_while_either_session_has_a_hint(self):
        self.play(9 * 30)
        frames = self.play(4 * 30, packet(A), packet(B), packet(A, "permission"), packet(B, "permission"))
        frames += self.play(4 * 30, packet(A, "stopping"), packet(B, "permission"))
        frames += self.play(75, packet(B, "stopping"))
        # Idle resumes at 19.5 s with 13 s left. The next breath ends at 35 s.
        frames += self.play(35 * 30 - self.tick)
        self.assertEqual({f.clip for f in frames}, {"Idle"})
        self.assertEqual(frames[-1], Frame("Idle", 150))
        self.assertNotEqual(self.play(1)[0].clip, "Idle")

    def test_nearly_due_draw_still_needs_five_continuous_seconds(self):
        self.player = Director(dict(LENGTHS, ThinkingOut=90), 0)
        self.play(21 * 30)
        self.play(90, packet(A), packet(B))
        self.play(75, packet(A, "stopping"), packet(B, "stopping"))
        frames = self.play(200)
        start = frames.index(Frame("Idle", 1))
        self.assertEqual(frames[start:start + 150], [Frame("Idle", n) for n in range(1, 151)])
        self.assertNotEqual(frames[start + 150].clip, "Idle")

    def test_task_takes_next_side_exit_and_shortened_run_stays_unseen(self):
        short = dict(Idle=150, Wave=3, SideIn=2, SideRun=3, SideLook=4, SideOut=3,
                     ThinkingIn=2, Thinking=12, ThinkingOut=2)
        self.player = Director(short, 0)
        self.player.request("Wave")
        self.play(3)
        self.player.request("Side")
        self.assertEqual(self.play(3)[-1], Frame("SideRun", 1))
        self.assertEqual(self.play(1, packet(A)), [Frame("SideRun", 2)])
        self.assertEqual(self.sessions.view(self.tick / 30).label, "处理中")
        self.assertEqual(self.play(5, packet(B), packet(A, "stopping")), [
            Frame("SideRun", 3), Frame("SideOut", 1), Frame("SideOut", 2),
            Frame("SideOut", 3), Frame("ThinkingIn", 1),
        ])
        frames = self.play(30 * 30, packet(B, "stopping"))
        self.assertEqual([f.clip for f in frames if f.clip in ("SideIn", "Wave")], ["SideIn"] * 2)

    def test_busy_at_due_breath_keeps_time_but_does_not_queue_a_show(self):
        self.play(22 * 30 + 11)
        with patch("daimao.motion.choice", side_effect=min) as choose:
            frames = self.play(30, packet(A), packet(A, "permission"))
            frames += self.play(75, packet(A, "stopping"))
            frames += self.play(5 * 30)
            self.assertEqual({f.clip for f in frames}, {"Idle"})
            choose.assert_not_called()
            self.assertTrue(any(f.clip != "Idle" for f in self.play(80)))
            choose.assert_called_once()

    def test_manual_plays_count_and_last_five_survive_round_boundary(self):
        shows = ("Wave", "Bow", "Caught", "Dance", "Look", "Pet", "Rub")
        self.player = Director(dict.fromkeys(shows, 1) | {"Idle": 150}, 0)
        for name in ("Wave", *shows[:-1]):
            self.player.request(name)
            self.assertEqual(self.play(1), [Frame(name, 1)])
        # Only Rub is unseen; after that, Wave and Bow are outside the last five.
        def prefer(names):
            return next((n for n in ("Caught", "Wave") if n in names), min(names))

        with patch("daimao.motion.choice", prefer):
            frames = self.play(70 * 30)
        self.assertEqual([f.clip for f in frames if f.clip != "Idle"], ["Rub", "Wave", "Caught"])

    def test_tiny_albums_can_repeat_but_never_draw_sleep_or_an_incomplete_side(self):
        for names, expected in (
            ((), []),
            (("Wave",), ["Wave"] * 3),
            (("Wave", "Pet"), ["Pet", "Wave", "Pet"]),
        ):
            with self.subTest(names=names), patch("daimao.motion.choice", min):
                self.tick = 0
                lengths = dict(Idle=150, SideIn=1, SleepIn=1, Sleep=10, SleepOut=1)
                self.player = Director(lengths | dict.fromkeys(names, 1), 0)
                frames = self.play(70 * 30)
                self.assertEqual([f.clip for f in frames if f.clip != "Idle"], expected)
