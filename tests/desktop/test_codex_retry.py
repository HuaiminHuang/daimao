"""Ordering guarantees for Codex sampling attempts within a single turn."""

import unittest

from daimao.state import CodexSessions
from tests.desktop.fixtures import A, B, packet


class CodexRetries(unittest.TestCase):
    def setUp(self):
        self.sessions = CodexSessions()

    def send(self, at, event, attempt, session=A, turn="one"):
        self.sessions.feed(packet(session, event, id=attempt, turn=turn), at)
        return self.sessions.view(at).state

    def test_late_start_and_failure_do_not_replace_a_newer_attempt(self):
        self.send(0, "thinking", "10:req:part")
        self.send(1, "thinking", "9:req:part")
        self.assertEqual(self.send(2, "step_failed", "9:req:part"), "thinking")
        self.assertEqual(self.send(3, "step_failed", "10:req:part"), "request_failed")

    def test_old_attempt_cannot_resume_a_stop_or_extend_a_timeout(self):
        self.send(0, "thinking", "2:req")
        self.send(299, "thinking", "1:req")
        self.assertEqual(self.sessions.view(300).state, "unknown")
        self.send(303, "thinking", "2:req", B)
        self.sessions.feed(packet(B, "stopping"), 305)
        self.assertEqual(self.send(306, "thinking", "1:req", B), "stopping")

    def test_late_start_from_previous_request_does_not_hide_a_real_failure(self):
        self.send(0, "thinking", "2:earlier")
        self.send(1, "thinking", "1:later")
        self.send(2, "thinking", "1:earlier")
        self.assertEqual(self.send(3, "step_failed", "1:later"), "request_failed")

    def test_attempt_numbers_are_local_to_request_session_and_turn(self):
        self.send(0, "thinking", "2:req")
        self.send(1, "thinking", "1:next")
        self.assertEqual(self.send(2, "step_failed", "1:next"), "request_failed")
        self.assertEqual(self.send(3, "thinking", "1:req", B), "thinking")
        self.assertEqual(self.send(4, "step_failed", "1:req", B), "request_failed")
        self.sessions.feed(packet(A, turn="two"), 5)
        self.send(6, "thinking", "1:req", turn="two")
        self.assertEqual(self.send(7, "step_failed", "1:req", turn="two"), "request_failed")
