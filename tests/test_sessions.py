import unittest

from daimao import state

A = "01900000-0000-7000-8000-000000000001"
B = "01900000-0000-7000-8000-000000000002"
C = "01900000-0000-7000-8000-000000000003"


def packet(session, event="start", **fields):
    return dict(source="codex", event=event, session=session, turn="one") | fields


class ConcurrentSessions(unittest.TestCase):
    def setUp(self):
        self.sessions = state.CodexSessions()

    def test_hint_activity_and_link_identify_independent_sessions(self):
        s = self.sessions
        for key in (A, B, C):
            s.feed(packet(key), 0)
        s.feed(packet(A, "permission"), 1)
        s.feed(packet(B, "tool_start", id="t"), 1)
        s.feed(packet(C, "stopping"), 1)
        mixed = s.view(1)
        self.assertEqual((mixed.hint, mixed.actor, mixed.link), (1, 2, 3))
        self.assertEqual(mixed.activity, "working")
        s.feed(packet(B, "tool_end", id="t"), 2)
        self.assertEqual((s.view(2).activity, s.view(2).actor), ("thinking", 2))
        s.feed(packet(B, "interrupted"), 3)
        self.assertIsNone(s.view(3).actor)
        self.assertEqual((s.view(6).hint, s.view(6).actor, s.view(6).link), (1, 1, None))
        self.assertIsNone(s.view(400).hint)
        self.assertEqual(mixed.actor, 2)

    def test_closed_turns_survive_full_history_and_eviction(self):
        s = self.sessions
        s.feed(packet(A), 0)
        s.feed(packet(A, "interrupted"), 1)
        for n in range(63):
            s.feed(packet(str(n)), 2)
            s.feed(packet(str(n), "stopping"), 3)
        s.feed(packet(B, "interrupted"), 4)
        s.feed(packet(B, "thinking"), 6)
        self.assertEqual(s.view(6).state, "idle")
        self.assertEqual(s.uri(1), "codex://threads/" + A)
        s.feed(packet(C), 7)
        self.assertIsNone(s.uri(1))
        s.feed(packet(A), 8)
        self.assertEqual(sum(row.active for row in s.view(8).rows), 1)
        s.feed(packet(A, turn="two"), 9)
        self.assertEqual(sum(row.active for row in s.view(9).rows), 2)

    def test_eviction_uses_timeout_deadline_even_without_refresh(self):
        s = self.sessions
        s.feed(packet(A), 0)
        for n in range(63):
            name = B if not n else str(n)
            s.feed(packet(name), 280)
            s.feed(packet(name, "stopping"), 290)
        s.feed(packet(C), 900)
        self.assertEqual(s.uri(1), "codex://threads/" + A)
        self.assertIsNone(s.uri(2))
        row = s.view(900).rows[1]
        self.assertEqual((row.number, row.changed, row.label), (1, 300, "状态未知"))

    def test_hint_and_silence_expire_at_deadlines_after_a_gap(self):
        s = self.sessions
        s.feed(packet(A), 0)
        s.feed(packet(A, "permission"), 1)
        self.assertEqual(s.view(90).rows[0].changed, 6)
        s.feed(packet(A, "thinking"), 100)
        self.assertEqual(s.view(900).rows[0].changed, 400)

    def test_stop_target_survives_unrelated_interrupt_and_invalid_link(self):
        s = self.sessions
        for key in (A, B, C, "no-link"):
            s.feed(packet(key), 0)
        s.feed(packet(A, "permission"), 1)
        s.feed(packet(B, "stopping"), 2)
        s.feed(packet(C, "interrupted"), 2.1)
        self.assertIn("#2", s.view(2.1).label)
        s.feed(packet("no-link", "stopping"), 3)
        snapshot = s.view(3)
        self.assertIn("确认", snapshot.label)
        self.assertEqual(snapshot.link, 2)
        self.assertIsNone(s.view(4.5).link)
        self.assertEqual(snapshot.link, 2)
        self.assertEqual(snapshot.thread_ids(), {1: A, 2: B, 3: C})

    def test_priority_and_handoff_without_losing_another_sessions_tools(self):
        s = self.sessions
        for name in (A, B, C):
            s.feed(packet(name), 0)
        s.feed(packet(A, "tool_start", id="same"), 1)
        work = s.view(1)
        self.assertEqual(work.state, "working")
        self.assertIn("3", work.label)
        s.feed(packet(B, "tool_start", id="same"), 2)
        s.feed(packet(C, "permission"), 3)
        self.assertEqual(s.view(3).state, "permission")
        self.assertEqual(s.view(8).state, "working")
        s.feed(packet(B, "tool_end", id="same"), 9)
        s.feed(packet(C, "stopping"), 10)
        self.assertEqual(s.view(10).state, "working")
        self.assertEqual(s.view(10).link, 3)
        self.assertEqual(s.uri(3), "codex://threads/" + C)
        self.assertEqual(s.view(13).state, "working")
        self.assertIn("2", s.view(13).label)
        self.assertIsNone(s.view(13).link)
        s.feed(packet(A, "stopping"), 14)
        self.assertEqual(s.view(14).state, "thinking")
        s.feed(packet(B, "stopping"), 15)
        self.assertEqual(s.view(15).state, "stopping")
        self.assertEqual(s.view(15).link, 2)
        self.assertEqual(s.view(17.5).state, "idle")
        self.assertEqual({r.number: r.label for r in s.view(18).rows}, {1: "已收尾", 2: "已收尾", 3: "已收尾"})
        self.assertNotIn(A, repr(s.view(18).rows))
        self.assertNotIn(B, repr(s.view(18)))

    def test_resuming_reuses_number_and_old_end_cannot_override_new_turn(self):
        s = self.sessions
        s.feed(packet(A), 1)
        s.feed(packet(A, "stopping"), 2)
        s.feed(packet(B), 3)
        s.feed(packet(A, "thinking", id="retry"), 5)
        self.assertIn("2", s.view(5).label)
        s.feed(packet(A, turn="two"), 6)
        s.feed(packet(A, "interrupted"), 7)
        s.feed(packet(B, "session_end"), 8)
        self.assertEqual(s.view(8).state, "thinking")
        self.assertEqual({r.number: r.label for r in s.view(8).rows}, {1: "处理中", 2: "状态未知"})
        self.assertEqual(s.uri(1), "codex://threads/" + A)
        self.assertIsNone(s.uri(3))

    def test_active_session_survives_other_timeouts_and_eviction(self):
        s = self.sessions
        s.feed(packet(B), 0)
        s.feed(packet(A), 290)
        s.feed(packet(A, "tool_start", id="tool"), 291)
        self.assertEqual(s.view(301).state, "working")
        for i in range(100):
            s.feed(packet(str(i)), 302)
            s.feed(packet(str(i), "stopping"), 302)
        self.assertEqual(s.view(306).state, "working")
        self.assertEqual(s.uri(2), "codex://threads/" + A)
        self.assertLessEqual(len(s.view(306).rows), 64)
        self.assertIsNone(s.uri(1))

    def test_orphan_and_foreign_events_cannot_create_entries_or_links(self):
        s = self.sessions
        s.feed(packet(A, source="dsh", seq=1), 0)
        self.assertFalse(s.view(0).connected)
        s.feed(packet(A, "tool_end", id="t"), 0)
        s.feed(packet(B, "interrupted"), 1)
        s.feed(packet(B), 2)
        self.assertTrue(s.view(2).connected)
        self.assertEqual(s.view(2).rows, ())
        self.assertIsNone(s.uri(1))
        for i, bad in enumerate(("file:///tmp", A + "?x", A + "/../", A + "\n", A.replace("-", "")), 1):
            s.feed(packet(bad), 3)
            s.feed(packet(bad, "stopping"), 4)
            self.assertEqual(s.view(4).state, "stopping")
            self.assertIsNone(s.view(4).link)
            self.assertIsNone(s.uri(i))
            self.assertNotIn(bad, repr(s.view(4).rows))

    def test_unrelated_session_disposal_never_evicts_recent_links(self):
        s = self.sessions
        s.feed(packet(A), 0)
        s.feed(packet(A, "stopping"), 1)
        for i in range(100):
            s.feed(dict(source="codex", session=str(i), event="session_end"), 2)
        self.assertEqual(s.view(2).state, "stopping")
        self.assertEqual(s.view(2).link, 1)
        self.assertEqual(s.uri(1), "codex://threads/" + A)

    def test_only_known_openable_sessions_are_exposed_to_the_panel(self):
        s = self.sessions
        for key in (A, "no-link", B):
            s.feed(packet(key), 1)
        s.feed(packet(C, "interrupted"), 2)
        s.feed(packet(B, "stopping"), 3)
        self.assertEqual(s.view(3).thread_ids(), {1: A, 3: B})
        s.feed(packet(A, "stopping"), 3)
        view = s.view(3)
        self.assertEqual(view.link, 1)
        self.assertEqual([r.number for r in view.rows], [2, 1, 3])

    def test_active_rows_stay_in_place_when_tool_status_changes(self):
        s = self.sessions
        for session in (A, B, C):
            s.feed(packet(session), 1)
        order = [r.number for r in s.view(1).rows]
        s.feed(packet(A, "tool_start", id="tool"), 2)
        s.feed(packet(B, "permission"), 2)
        self.assertEqual([r.number for r in s.view(2).rows], order)
