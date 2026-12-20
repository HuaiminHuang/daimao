import unittest

from daimao.state import Tracker


def codex(event, **fields):
    return dict(source="codex", event=event, session="private", turn="one") | fields


def dsh(seq, event, **fields):
    return codex(event, **fields) | {"source": "dsh", "seq": seq}


class TrackerTests(unittest.TestCase):
    def test_binding_isolates_sources_and_snapshots(self):
        t = Tracker()
        t.feed(codex("start"), 0)
        self.assertFalse(t.view(0).connected)
        t.bind("codex")
        t.feed(codex("start"), 1)
        t.feed(codex("tool_start", id="secret"), 2)
        before = t.view(2)
        self.assertTrue(before.connected)
        self.assertEqual(before.state, "working")
        self.assertNotIn("private", repr(before))
        self.assertNotIn("secret", repr(before))
        self.assertRegex(before.label, "[一-龥]")
        with self.assertRaises(AttributeError):
            setattr(before, "state", "done")
        t.bind("dsh")
        t.feed(codex("interrupted"), 3)
        self.assertFalse(t.view(3).connected)
        self.assertEqual(t.view(3).label, "")
        t.feed(dsh(0, "start"), 4)
        self.assertGreater(t.view(4).serial, before.serial)
        self.assertEqual(t.view(4).state, "thinking")
        t.bind("standalone")
        t.feed(dsh(1, "completed"), 5)
        self.assertEqual(t.view(5).state, "idle")

    def test_malformed_packets_cannot_connect_or_advance_sequence(self):
        t = Tracker("dsh")
        for packet in [
            None,
            [],
            {},
            dsh(10, []),
            dsh(10, "alien"),
            dsh(10, "permission"),
            dsh(10, "stopping"),
            dsh(10, "step_end"),
            dsh(10, "step_failed", id="a"),
            dsh(10, "thinking", id="a"),
            dsh(10, "start", text="secret"),
            dsh(10, "start", id="x"),
            dsh(10, "tool_start"),
            dsh(10, "approval_end", id={}),
            dsh(10, "question_start"),
            dsh(10, "question_end", id="a", answer="private"),
            dsh(10, "start", session=""),
            dsh(10, "start", turn=None),
            dsh(10, "start", turn="a" * 257),
            dsh(True, "start"),
            dsh(1.5, "start"),
            dsh(-1, "start"),
            codex("start", source="dsh"),
        ]:
            with self.subTest(packet=packet):
                t.feed(packet, 0)
                self.assertFalse(t.view(0).connected)
        t.feed(dsh(0, "start", turn="字" * 256), 1)
        self.assertEqual(t.view(1).state, "thinking")

    def test_codex_cannot_claim_success_or_strong_approval(self):
        t = Tracker("codex")
        for packet in [
            codex("completed"),
            codex("error"),
            codex("start", seq=1),
            codex("approval_start", id="x"),
            codex("approval_end", id="x"),
            codex("question_start", id="x"),
            codex("step_failed"),
            codex("step_end", id=""),
            codex("thinking", id=42),
        ]:
            t.feed(packet, 0)
            self.assertFalse(t.view(0).connected)

    def test_parallel_tools_and_approvals_pair_independently(self):
        t = Tracker("dsh")
        for seq, (event, key, expected) in enumerate(
            [
                ("start", None, "thinking"),
                ("tool_start", "x", "working"),
                ("tool_start", "y", "working"),
                ("approval_start", "x", "waiting"),
                ("approval_start", "y", "waiting"),
                ("approval_end", "x", "waiting"),
                ("approval_end", "x", "waiting"),
                ("thinking", None, "waiting"),
                ("approval_end", "y", "working"),
                ("tool_end", "x", "working"),
                ("tool_end", "x", "working"),
                ("tool_end", "y", "thinking"),
                ("tool_start", "x", "thinking"),
                ("approval_start", "x", "thinking"),
            ]
        ):
            fields = {"id": key} if key else {}
            t.feed(dsh(seq, event, **fields), seq)
            self.assertEqual(t.view(seq).state, expected, seq)

    def test_questions_and_approvals_wait_independently_of_running_tools(self):
        t = Tracker("dsh")
        t.feed(dsh(0, "start"), 0)
        t.feed(dsh(1, "tool_start", id="cmd"), 1)
        t.feed(dsh(2, "question_start", id="a"), 2)
        self.assertEqual((t.view(2).state, t.view(2).label), ("waiting", "等待回答"))
        t.feed(dsh(3, "approval_start", id="a"), 3)
        t.feed(dsh(4, "question_start", id="b"), 4)
        t.feed(dsh(5, "question_end", id="a"), 5)
        self.assertEqual(t.view(5).label, "需要确认")
        t.feed(dsh(6, "approval_end", id="a"), 6)
        self.assertEqual(t.view(6).label, "等待回答")
        t.feed(dsh(7, "question_end", id="b"), 7)
        self.assertEqual(t.view(7).state, "working")
        t.feed(dsh(8, "question_start", id="c"), 8)
        t.feed(dsh(9, "interrupted"), 9)
        t.feed(dsh(10, "question_end", id="c"), 10)
        self.assertEqual(t.view(10).state, "interrupted")

    def test_session_lock_sequence_and_late_turns(self):
        t = Tracker("dsh")
        t.feed(dsh(10, "start"), 0)
        t.feed(dsh(12, "tool_start", id="x"), 1)
        for packet in [
            dsh(11, "error"),
            dsh(12, "completed"),
            dsh(13, "start", session="other"),
            dsh(14, "completed", turn="old"),
        ]:
            t.feed(packet, 2)
            self.assertEqual(t.view(2).state, "working")
        t.feed(dsh(15, "completed"), 3)
        done = t.view(3)
        self.assertEqual(done.state, "done")
        for packet in [
            dsh(16, "tool_end", id="x"),
            dsh(17, "completed"),
            dsh(18, "start"),
            dsh(19, "thinking"),
        ]:
            t.feed(packet, 4)
            self.assertEqual(t.view(4), done)
        t.feed(dsh(0, "start", session="new"), 4)
        self.assertGreater(t.view(4).serial, done.serial)
        self.assertEqual(t.view(4).state, "thinking")
        t.feed(dsh(1, "error", session="new"), 5)
        t.feed(dsh(9, "start", turn="old"), 6)
        self.assertEqual(t.view(6).state, "error")

    def test_out_of_order_ends_only_close_their_own_older_calls(self):
        for family, busy in [("tool", "working"), ("approval", "waiting"), ("question", "waiting")]:
            with self.subTest(family=family):
                t = Tracker("dsh")
                t.feed(dsh(0, "start"), 0)
                t.feed(dsh(2, family + "_start", id="a"), 1)
                t.feed(dsh(3, family + "_start", id="b"), 2)
                t.feed(dsh(5, family + "_end", id="b"), 3)
                for seq in (1, 3, 5):
                    t.feed(dsh(seq, family + "_end", id="a"), 4)
                    self.assertEqual(t.view(4).state, busy)
                t.feed(dsh(4, family + "_end", id="a"), 5)
                self.assertEqual(t.view(5).state, "thinking")

    def test_stale_turn_expires_without_a_poll_before_next_request(self):
        t = Tracker("codex")
        t.feed(codex("start"), 0)
        t.feed(codex("tool_start", id="x"), 1)
        t.feed(codex("start", session="other"), 3600)
        self.assertEqual(t.view(3600).state, "thinking")
        t.feed(codex("interrupted"), 3601)
        self.assertEqual(t.view(3601).state, "thinking")

    def test_sequence_is_consumed_even_when_turn_does_not_match(self):
        t = Tracker("dsh")
        t.feed(dsh(1, "start"), 0)
        t.feed(dsh(2, "tool_start", id="x"), 1)
        t.feed(dsh(3, "thinking", turn="other"), 2)
        t.feed(dsh(4, "thinking"), 3)
        t.feed(dsh(3, "tool_end", id="x"), 4)
        self.assertEqual(t.view(4).state, "working")

    def test_terminal_hold_and_no_replay(self):
        for event, state in [
            ("completed", "done"),
            ("error", "error"),
            ("unknown", "unknown"),
            ("interrupted", "interrupted"),
        ]:
            with self.subTest(event=event):
                t = Tracker("dsh")
                t.feed(dsh(1, "start"), 0)
                t.feed(dsh(2, event), 1)
                t.feed(dsh(3, event), 3)
                self.assertEqual(t.view(3).state, state)
                self.assertEqual(t.view(4.1).state, "idle")
                t.feed(dsh(4, "tool_start", id="x"), 5)
                self.assertEqual(t.view(5).state, "idle")
                self.assertTrue(t.view(5).connected)

    def test_codex_weak_hint_expires_and_work_clears_it(self):
        t = Tracker("codex")
        t.feed(codex("thinking"), 0)
        t.feed(codex("tool_start", id="x"), 1)
        t.feed(codex("permission"), 2)
        self.assertEqual(t.view(2).state, "permission")
        self.assertIn("可能", t.view(2).label)
        self.assertEqual(t.view(12).state, "working")
        t.feed(codex("permission"), 13)
        t.feed(codex("tool_end", id="x"), 13)
        self.assertEqual(t.view(13).state, "thinking")
        t.feed(codex("tool_end", id="y"), 14)
        t.feed(codex("tool_start", id="y"), 15)
        self.assertEqual(t.view(15).state, "thinking")

    def test_stop_can_resume_until_another_request_takes_over(self):
        t = Tracker("codex")
        t.feed(codex("start"), 0)
        serial = t.view(0).serial
        t.feed(codex("stopping"), 1)
        self.assertEqual(t.view(1).state, "stopping")
        t.feed(codex("thinking"), 2)
        self.assertEqual(t.view(2).state, "thinking")
        t.feed(codex("stopping"), 3)
        self.assertEqual(t.view(10).state, "idle")
        t.feed(codex("thinking"), 11)
        self.assertEqual(t.view(11).serial, serial)
        self.assertEqual(t.view(11).state, "thinking")
        t.feed(codex("stopping"), 12)
        t.feed(codex("start", turn="two"), 13)
        t.feed(codex("interrupted"), 14)
        self.assertGreater(t.view(14).serial, serial)
        self.assertEqual(t.view(14).state, "thinking")

    def test_codex_step_ends_refresh_only_an_active_turn(self):
        t = Tracker("codex")
        t.feed(codex("step_end"), 0)
        self.assertEqual(t.view(0).serial, 0)
        t.feed(codex("start"), 1)
        t.feed(codex("tool_start", id="a"), 2)
        t.feed(codex("step_end"), 299)
        self.assertEqual(t.view(303).state, "working")
        t.feed(codex("stopping"), 304)
        t.feed(codex("step_end", session="other"), 305)
        t.feed(codex("step_end"), 307)
        self.assertEqual(t.view(307).state, "idle")
        t.feed(codex("start", session="other"), 308)
        self.assertEqual(t.view(308).serial, 2)

    def test_a_late_failure_cannot_hide_a_retry_or_a_stop(self):
        t = Tracker("codex")
        t.feed(codex("thinking", id="first"), 0)
        t.feed(codex("thinking", id="retry"), 1)
        t.feed(codex("step_failed", id="first"), 2)
        self.assertEqual(t.view(2).state, "thinking")
        t.feed(codex("stopping"), 3)
        t.feed(codex("step_failed", id="retry"), 4)
        t.feed(codex("thinking", id="retry"), 5)
        self.assertEqual(t.view(5).state, "stopping")
        self.assertEqual(t.view(5.5).state, "idle")
        t.feed(codex("thinking", id="another"), 6)
        self.assertEqual(t.view(6).state, "thinking")

    def test_failed_attempt_preserves_tools_and_only_gives_way_after_the_hint(self):
        t = Tracker("codex")
        t.feed(codex("thinking", id="first"), 0)
        t.feed(codex("tool_start", id="tool"), 1)
        t.feed(codex("step_failed", id="first"), 2)
        self.assertEqual(t.view(3).state, "working")
        t.feed(codex("tool_end", id="tool"), 4)
        t.feed(codex("thinking", id="next"), 5)
        t.feed(codex("step_failed", id="next"), 6)
        t.feed(codex("start", session="other"), 7)
        t.feed(codex("step_failed", id="next"), 8)
        self.assertEqual(t.view(8).state, "request_failed")
        self.assertEqual(t.view(8.5).state, "idle")
        t.feed(codex("thinking", session="other"), 9)
        self.assertEqual(t.view(9).serial, 2)
        self.assertEqual(t.view(9).state, "thinking")

    def test_only_explicit_interrupt_finishes_an_unsuccessful_attempt(self):
        t = Tracker("codex")
        t.feed(codex("step_failed", id="alone"), 0)
        self.assertEqual(t.view(0).serial, 0)
        t.feed(codex("thinking", id="m"), 1)
        t.feed(codex("step_failed", id="m"), 2)
        self.assertEqual(t.view(2).state, "request_failed")
        t.feed(codex("interrupted"), 3)
        t.feed(codex("thinking", id="retry"), 4)
        self.assertEqual(t.view(4).state, "interrupted")

    def test_disposal_after_stop_preserves_the_original_deadline_and_closes_the_turn(self):
        for end in (codex("session_end"), dict(source="codex", session="private", event="session_end")):
            for when in (2, 20):
                with self.subTest(end=end, when=when):
                    t = Tracker("codex")
                    t.feed(codex("start"), 0)
                    t.feed(codex("stopping"), 1)
                    t.feed(end, when)
                    t.feed(codex("thinking"), when + 0.1)
                    self.assertEqual(t.view(when + 0.1).state, "stopping" if when == 2 else "idle")
                    self.assertEqual(t.view(max(3.5, when + 0.2)).state, "idle")
                    t.feed(codex("start", session="next"), when + 2)
                    self.assertEqual(t.view(when + 2).state, "thinking")

    def test_interruption_and_session_disposal_release_lock(self):
        t = Tracker("codex")
        t.feed(codex("start"), 0)
        t.feed(codex("permission"), 1)
        t.feed(codex("interrupted"), 2)
        t.feed(codex("thinking"), 3)
        self.assertEqual(t.view(3).state, "interrupted")
        t.feed(codex("start", session="next"), 4)
        end = {"source": "codex", "event": "session_end", "session": "next"}
        t.feed(end | {"session": "private"}, 5)
        self.assertEqual(t.view(5).state, "thinking")
        t.feed(end, 6)
        self.assertEqual(t.view(6).state, "unknown")
        t.feed(codex("start", turn="two"), 7)
        self.assertEqual(t.view(7).state, "thinking")

    def test_disposing_dsh_does_not_consume_the_first_persisted_event_after_resume(self):
        t = Tracker("dsh")
        t.feed(dsh(5, "start"), 0)
        t.feed(dsh(6, "completed"), 1)
        end = {"source": "dsh", "event": "session_end", "session": "private", "seq": 7}
        t.feed(end, 2)
        t.feed(dsh(7, "start", turn="two"), 3)
        self.assertEqual(t.view(3).state, "thinking")
        t.feed(end, 4)
        self.assertEqual(t.view(4).state, "thinking")
        t.feed(dsh(8, "tool_start", turn="two", id="again"), 5)
        self.assertEqual(t.view(5).state, "working")

    def test_lost_upstream_cannot_leave_permanent_approval(self):
        t = Tracker("dsh")
        t.feed(dsh(1, "start"), 0)
        t.feed(dsh(2, "approval_start", id="a"), 1)
        self.assertEqual(t.view(30).state, "waiting")
        self.assertIn(t.view(3600).state, {"idle", "unknown"})
        t.feed(dsh(3, "completed"), 3601)
        self.assertEqual(t.view(3610).state, "idle")
        self.assertTrue(t.view(3610).connected)
        t.feed(dsh(0, "start", session="new"), 3611)
        self.assertEqual(t.view(3611).state, "thinking")
