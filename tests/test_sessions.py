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
        self.assertEqual(s.link, 3)
        self.assertEqual(s.uri(3), "codex://threads/" + C)
        self.assertEqual(s.view(13).state, "working")
        self.assertIn("2", s.view(13).label)
        self.assertIsNone(s.link)
        s.feed(packet(A, "stopping"), 14)
        self.assertEqual(s.view(14).state, "thinking")
        s.feed(packet(B, "stopping"), 15)
        self.assertEqual(s.view(15).state, "stopping")
        self.assertEqual(s.link, 2)
        self.assertEqual(s.view(17.5).state, "idle")
        self.assertEqual({r.number: r.label for r in s.rows}, {1: "已收尾", 2: "已收尾", 3: "已收尾"})
        self.assertNotIn(A, repr(s.rows))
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
        self.assertEqual({r.number: r.label for r in s.rows}, {1: "处理中", 2: "状态未知"})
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
        self.assertLessEqual(len(s.rows), 64)
        self.assertIsNone(s.uri(1))

    def test_orphan_and_foreign_events_cannot_create_entries_or_links(self):
        s = self.sessions
        s.feed(packet(A, source="dsh", seq=1), 0)
        self.assertFalse(s.view(0).connected)
        s.feed(packet(A, "tool_end", id="t"), 0)
        s.feed(packet(B, "interrupted"), 1)
        s.feed(packet(B), 2)
        self.assertTrue(s.view(2).connected)
        self.assertEqual(s.rows, ())
        self.assertIsNone(s.uri(1))
        for i, bad in enumerate(("file:///tmp", A + "?x", A + "/../", A + "\n", A.replace("-", "")), 1):
            s.feed(packet(bad), 3)
            s.feed(packet(bad, "stopping"), 4)
            self.assertEqual(s.view(4).state, "stopping")
            self.assertIsNone(s.link)
            self.assertIsNone(s.uri(i))
            self.assertNotIn(bad, repr(s.rows))

    def test_unrelated_session_disposal_never_evicts_recent_links(self):
        s = self.sessions
        s.feed(packet(A), 0)
        s.feed(packet(A, "stopping"), 1)
        for i in range(100):
            s.feed(dict(source="codex", session=str(i), event="session_end"), 2)
        self.assertEqual(s.view(2).state, "stopping")
        self.assertEqual(s.link, 1)
        self.assertEqual(s.uri(1), "codex://threads/" + A)

    def test_only_known_openable_sessions_are_exposed_to_the_panel(self):
        s = self.sessions
        for key in (A, "no-link", B):
            s.feed(packet(key), 1)
        s.feed(packet(C, "interrupted"), 2)
        s.feed(packet(B, "stopping"), 3)
        self.assertEqual(s.thread_ids(), {1: A, 3: B})
        s.feed(packet(A, "stopping"), 3)
        s.view(3)
        self.assertEqual(s.link, 1)
        self.assertEqual([r.number for r in s.rows], [2, 1, 3])

    def test_active_rows_stay_in_place_when_tool_status_changes(self):
        s = self.sessions
        for session in (A, B, C):
            s.feed(packet(session), 1)
        s.view(1)
        order = [r.number for r in s.rows]
        s.feed(packet(A, "tool_start", id="tool"), 2)
        s.feed(packet(B, "permission"), 2)
        s.view(2)
        self.assertEqual([r.number for r in s.rows], order)
