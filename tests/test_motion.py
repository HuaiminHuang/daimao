import importlib.util
import unittest
from unittest.mock import patch

from daimao.state import View

# Independent fixture: frame indices are one-based on disk.
LENGTHS = {
    "Idle": 150,
    "Look": 78,
    "ThinkingIn": 18,
    "Thinking": 75,
    "ThinkingOut": 14,
    "WorkIn": 8,
    "Working": 32,
    "WorkOut": 8,
    "WaitingIn": 15,
    "Waiting": 75,
    "WaitingOut": 13,
    "Done": 60,
    "SideIn": 30,
    "SideRun": 30,
    "SideLook": 65,
    "SideOut": 35,
    "Shades": 75,
    "Walk": 30,
    "Wave": 55,
    "Caught": 55,
    "Pet": 48,
    "DragIn": 19,
    "Drag": 40,
    "DragOut": 33,
    "Error": 70,
    "Gong": 78,
    "Drum": 100,
    "Ten": 75,
    "Clear": 90,
    "Photo": 120,
    "SleepIn": 105,
    "Sleep": 105,
    "SleepOut": 85,
    "Bow": 83,
    "Listen": 54,
    "Rub": 66,
    "Peekaboo": 78,
    "Dance": 120,
    "FoxtailIdle": 56,
    "Foxtail": 150,
    "Flutter": 150,
    "Groove": 32,
    "WorkLand": 8,
}


class MotionTest(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("daimao.motion"), "missing scheduler")
        from daimao.motion import Director

        self.player = Director(LENGTHS, now=0)
        self.ticks = 0

    def play(self, state, count, serial=1):
        seen = []
        for _ in range(count):
            frame = self.player.advance(View(state, "", serial, True), self.ticks / 30)
            self.ticks += 1
            self.assertTrue(1 <= frame.number <= LENGTHS[frame.clip])
            if not seen or frame.clip != seen[-1]:
                seen.append(frame.clip)
        return seen

    def test_idle_preserves_full_rate_and_omits_seam_key(self):
        frames = [self.player.advance(View("idle", "", 0, False), i / 30) for i in range(303)]
        self.assertEqual([f.number for f in frames], list(range(1, 151)) * 2 + [1, 2, 3])

    def test_refresh_jitter_does_not_slow_the_animation_clock(self):
        idle = View("idle", "", 0, False)
        frames = [self.player.advance(idle, tick * 0.019) for tick in range(301)]
        self.assertEqual((frames[-1].clip, frames[-1].number), ("Idle", 22))

    def test_state_changes_do_not_skip_entrances_or_exits(self):
        played = {}
        # The status can change even during an entrance. Every authored bridge
        # must remain intact, regardless of the destination requested next.
        for state, count in (("thinking", 8), ("working", 90), ("waiting", 68), ("thinking", 50)):
            for _ in range(count):
                pose = self.player.advance(View(state, "", 1, True), self.ticks / 30)
                self.ticks += 1
                played.setdefault(pose.clip, []).append(pose.number)
        for name, count in (("ThinkingOut", 14), ("WorkIn", 8), ("WorkOut", 8),
                            ("WaitingIn", 15), ("WaitingOut", 13)):
            self.assertEqual(played.get(name), list(range(1, count+1)), name)
        self.assertEqual(played["ThinkingIn"], list(range(1, 19)) * 2)

    def test_a_late_callback_does_not_cut_across_the_blink(self):
        self.play("idle", 49)
        blink = self.player.advance(View("idle", "", 0, False), 4.0)
        self.assertEqual((blink.clip, blink.number), ("Idle", 50))
        self.assertEqual(self.player.advance(View("idle", "", 0, False), 4.01), blink)

    def test_urgent_turn_preserves_every_frame_of_the_landing(self):
        self.player.drag(True)
        self.play("idle", 24)
        self.player.drag(False)
        frames = [self.player.advance(View("thinking", "", 1, True), i / 30) for i in range(24, 100)]
        self.assertEqual([f.number for f in frames if f.clip == "DragOut"], list(range(1, 34)))
        self.assertEqual(frames[-1].clip, "Thinking")

    def test_work_alternates_every_two_laps_until_a_planted_exit(self):
        self.play("working", 14)
        for clip in ("Working", "Working", "Groove") * 2:
            for number in range(1, 33):
                frame = self.player.advance(View("working", "", 1, True), self.ticks / 30)
                self.ticks += 1
                self.assertEqual((frame.clip, frame.number), (clip, number))
        self.assertEqual(self.play("waiting", 30), ["WorkOut", "WaitingIn", "Waiting"])

    def test_shared_work_steps_only_leave_at_the_next_footfall(self):
        from daimao.motion import next_pose

        for clip, mid in (("Working", "WorkLand"), ("Groove", "WorkOut")):
            for f in range(32):
                advance = (clip, f + 1)
                steady = ("Working", 0) if f == 31 else advance
                leaving = {15: (mid, 0), 31: ("WorkOut", 0)}.get(f, advance)
                self.assertEqual(next_pose(clip, f, 32, "Working"), steady)
                self.assertEqual(next_pose(clip, f, 32, "Waiting"), leaving)

    def test_mid_work_exit_finishes_then_restarts_a_fresh_pair(self):
        self.play("working", 14 + 32 + 8)
        self.assertEqual(self.play("waiting", 9), ["Working", "WorkLand"])
        self.assertEqual(self.play("working", 7 + 8 + 64), ["WorkLand", "WorkIn", "Working"])
        self.assertEqual(self.play("working", 1), ["Groove"])

    def test_groove_resumes_after_a_one_frame_approval_without_a_second_windup(self):
        self.play("working", 14 + 64 + 12)
        self.assertEqual(self.play("waiting", 1), ["Groove"])
        self.assertEqual(self.play("working", 20), ["Groove", "Working"])

    def test_quiet_interval_restarts_after_a_task(self):
        self.play("idle", 21 * 30)
        self.play("thinking", 60)
        self.assertEqual(self.play("idle", 22 * 30), ["Thinking", "ThinkingOut", "Idle"])

    def test_leaving_held_poses_eases_back_before_the_next_clip(self):
        from daimao.motion import Director

        for state, clip, entry, peaks, safe, deadline in (
            ("thinking", "Thinking", 18, [21, 36, 44, 55], (7, 69), 13),
            ("waiting", "Waiting", 15, [24, 31, 48, 60], (7, 69), 13),
            ("idle", "Sleep", 105, [31, 49, 80], (10, 96), 16),
        ):
            for peak in peaks:
                with self.subTest(clip=clip, peak=peak):
                    player = Director(LENGTHS, now=0)
                    if clip == "Sleep":
                        player.request("Sleep")
                    view = View(state, "", 1, True)
                    frames = [player.advance(view, i / 30) for i in range(entry + peak)]
                    frame = frames[-1]
                    self.assertEqual((frame.clip, frame.number), (clip, peak))
                    for tick in range(len(frames), len(frames) + deadline):
                        next_frame = player.advance(View("interrupted", "", 1, True), tick / 30)
                        if next_frame.clip != clip:
                            self.assertEqual(next_frame.clip, clip + "Out")
                            break
                        self.assertLessEqual(abs(next_frame.number - frame.number), 3)
                        frame = next_frame
                    else:
                        self.fail(f"{clip} did not start its exit in {deadline} ticks")
                    self.assertTrue(frame.number <= safe[0] or frame.number >= safe[1], frame)

    def test_manual_show_leaves_idle_without_skipping_a_breath_or_blink(self):
        self.play("idle", 31)
        self.player.request("Pet")
        self.assertEqual(self.play("idle", 8), ["Idle", "Pet"])
        self.player.reset(0)
        self.ticks = 0
        self.play("idle", 46)
        self.player.request("Gong")
        frames = [self.player.advance(View("idle", "", 1, True), i / 30) for i in range(46, 55)]
        self.assertEqual([(f.clip, f.number) for f in frames], [("Idle", n) for n in range(47, 56)])
        self.ticks = 55
        self.assertIn("Gong", self.play("idle", 5))

    def test_auto_shows_wait_for_natural_breaths_and_avoid_recent_choices(self):
        idle = View("idle", "", 1, True)
        shows = []
        prev = self.player.advance(idle, 0)
        self.assertEqual((prev.clip, prev.number), ("Idle", 1))
        quiet = 1
        for i in range(1, 30 * 240):
            frame = self.player.advance(idle, i / 30)
            if frame.clip == "Idle":
                if prev.clip == "Idle":
                    self.assertEqual(frame.number, prev.number % 150 + 1)
                quiet += 1
            elif frame.number == 1:
                self.assertIn(frame.clip, {"Listen", "Rub", "Wave", "Caught", "FoxtailIdle"})
                self.assertNotIn(frame.clip, shows[-2:])
                self.assertIn(prev.number, (71, 150))
                self.assertTrue(22 * 30 <= quiet <= 45 * 30)
                shows.append(frame.clip)
                quiet = 0
            else:
                self.assertEqual((frame.clip, frame.number), (prev.clip, prev.number + 1))
            prev = frame
        self.assertGreaterEqual(len(shows), 5)

    def test_only_short_foxtail_can_play_automatically(self):
        def prefer_foxtail(options):
            self.assertNotIn("Foxtail", options)
            return "FoxtailIdle" if "FoxtailIdle" in options else options[0]

        with patch("daimao.motion.choice", prefer_foxtail):
            self.assertEqual(self.play("idle", 46 * 30), ["Idle", "FoxtailIdle", "Idle"])

    def test_task_during_a_show_finishes_the_shot_and_uses_latest_status(self):
        for clip in ("Listen", "Rub", "Peekaboo", "FoxtailIdle", "Foxtail"):
            self.player.reset(0)
            self.player.request(clip)
            frames = []
            for i in range(LENGTHS[clip] + 1):
                state = "idle" if i == 0 else "waiting" if i < 10 else "thinking"
                frames.append(self.player.advance(View(state, "", 1, True), i / 30))
            self.assertEqual([(f.clip, f.number) for f in frames[:-1]],
                             [(clip, i) for i in range(1, LENGTHS[clip] + 1)])
            self.assertEqual(frames[-1].clip, "ThinkingIn")

    def test_a_three_frame_tool_and_transient_approval_do_not_queue(self):
        self.assertIn("Thinking", self.play("thinking", 32))
        self.assertNotIn("WorkIn", self.play("working", 3))
        self.play("thinking", 36)
        self.play("working", 47)
        self.play("waiting", 1)
        self.assertNotIn("Waiting", self.play("working", 85))

    def test_stop_permission_and_interrupt_never_latch_wait_or_celebrate(self):
        self.play("thinking", 35)
        for state in ("permission", "stopping", "request_failed", "interrupted", "unknown", "idle"):
            clips = self.play(state, 66)
            self.assertFalse(set(clips) & {"Done", "Clear", "Photo", "Error", "Waiting"})
        self.assertEqual(self.play("idle", 10), ["Idle"])

    def test_codex_permission_does_not_hide_another_sessions_motion(self):
        from test_sessions import A, B, packet

        from daimao.state import CodexSessions

        tracker = CodexSessions()
        for data in (packet(A), packet(B), packet(A, "tool_start", id="tool")):
            tracker.feed(data, 0)
        for tick in range(120):
            now = tick / 30
            if tick == 30:
                tracker.feed(packet(B, "permission"), now)
            if tick == 75:
                tracker.feed(packet(A, "tool_end", id="tool"), now)
            view = tracker.view(now)
            clip = self.player.advance(view, now).clip
            if tick >= 30:
                self.assertIn("可能", view.label)
            if 30 <= tick < 75:
                self.assertIn(clip, ("Working", "Groove"))
            if tick == 119:
                self.assertEqual(clip, "Thinking")

    def test_codex_new_turn_restarts_work_delay_even_under_another_permission_hint(self):
        from test_sessions import A, B, packet

        from daimao.state import CodexSessions

        for hint in (False, True):
            with self.subTest(hint=hint):
                self.player.reset(0)
                tracker = CodexSessions()
                if hint:
                    tracker.feed(packet(B), 0)
                    tracker.feed(packet(B, "permission"), 0)
                clips = []
                for tick in range(12):
                    now = tick / 30
                    if tick == 4:
                        tracker.feed(packet(A, "stopping", turn="0"), now)
                    if tick in (0, 4):
                        tracker.feed(packet(A, turn=str(tick)), now)
                        tracker.feed(packet(A, "tool_start", turn=str(tick), id="t"), now)
                    clips.append(self.player.advance(tracker.view(now), now).clip)
                # The second turn crosses 180 ms at tick 10, then the breath settles.
                self.assertEqual(clips, ["Idle"] * 11 + ["WorkIn"])

    def test_codex_continuous_tools_across_sessions_share_one_work_delay(self):
        from test_sessions import A, B, packet

        from daimao.state import CodexSessions

        tracker = CodexSessions()
        for session in (A, B):
            tracker.feed(packet(session), 0)
        clips = []
        for tick in range(35):
            now = tick / 30
            if tick % 3 == 0:
                n = tick // 3
                current, other = (A, B) if n % 2 == 0 else (B, A)
                tracker.feed(packet(current, "tool_start", id=str(n)), now)
                if n:
                    tracker.feed(packet(other, "tool_end", id=str(n - 1)), now)
            view = tracker.view(now)
            self.assertEqual(view.state, "working")
            clips.append(self.player.advance(view, now).clip)
        self.assertNotIn("WorkIn", clips[:5])
        self.assertIn("Working", clips)

    def test_one_celebration_per_completion_and_only_latest_request(self):
        self.play("working", 32)
        self.assertEqual(self.play("done", 195).count("Done"), 1)
        self.assertEqual(self.play("done", 120), ["Idle"])
        self.play("thinking", 37, 2)
        self.assertEqual(self.play("error", 170, 2).count("Error"), 1)
        self.assertNotIn("Error", self.play("idle", 20, 2))

    def test_result_survives_label_timeout_until_the_first_neutral_pose(self):
        from daimao.state import Tracker

        for show, event, result in (("Flutter", "completed", "Done"), ("Sleep", "error", "Error")):
            with self.subTest(show=show):
                tracker = Tracker("dsh")
                self.player.reset(0)
                self.player.request(show)
                frames = []
                for tick in range(300):
                    now = tick / 30
                    if tick in (1, 2):
                        tracker.feed(dict(source="dsh", session="s", turn="t", seq=tick,
                                          event="start" if tick == 1 else event), now)
                    view = tracker.view(now)
                    if tick == 78:
                        self.assertEqual((view.state, view.label), ("idle", ""))
                    frames.append(self.player.advance(view, now))
                start = 150 if show == "Flutter" else 105 + 85
                self.assertEqual(frames[start].clip, result)
                self.assertEqual([f.number for f in frames if f.clip == result],
                                 list(range(1, LENGTHS[result] + 1)))

    def test_same_result_in_successive_turns_only_keeps_the_latest(self):
        self.player.request("Dance")
        self.play("idle", 1)
        self.play("done", 1)
        self.play("done", 1, 2)
        self.assertEqual(self.play("idle", 230, 2), ["Dance", "Clear", "Idle"])

    def test_pending_result_is_cancelled_by_a_new_request_or_source(self):
        for action in ("thinking", "idle", "rebind", "Pet", "drag"):
            with self.subTest(action=action):
                self.player.reset(0)
                self.ticks = 0
                self.player.request("Flutter")
                self.play("idle", 1)
                self.play("error", 75)
                serial = 1
                if action == "rebind":
                    self.player.rebind(self.ticks / 30)
                elif action == "Pet":
                    self.player.request(action)
                elif action == "drag":
                    self.player.drag(True)
                    self.player.drag(False)
                else:
                    serial = 2
                    self.play(action, 1, serial)
                expected = ["Flutter", "Pet", "Idle"] if action == "Pet" else ["Flutter", "Idle"]
                self.assertEqual(self.play("idle", 200, serial), expected)

    def test_short_tools_in_different_turns_do_not_share_a_windup(self):
        self.play("working", 5)
        self.assertEqual(self.play("working", 5, 2), ["Idle"])

    def test_resume_after_suspension_drops_an_expired_result(self):
        self.player.request("Dance")
        self.play("idle", 1)
        self.play("done", 1)
        self.ticks += 3600 * 30
        self.assertEqual(self.play("idle", 150), ["Dance", "Idle"])

    def test_side_run_takes_next_exit_even_if_result_was_brief(self):
        self.player.request("Side")
        self.play("idle", 35)
        self.play("done", 1)
        self.assertEqual(self.play("idle", 130), ["SideRun", "SideOut", "Done", "Idle"])

    def test_drag_release_rereads_current_task_without_stale_success(self):
        self.play("thinking", 40)
        self.player.drag(True)
        self.assertIn("Drag", self.play("thinking", 74))
        self.assertEqual(self.play("done", 80), ["Drag"])
        self.player.drag(False)
        clips = self.play("waiting", 80, 2)
        self.assertIn("DragOut", clips)
        self.assertIn("Waiting", clips)
        self.assertNotIn("Done", clips)

    def test_side_show_returns_to_neutral_and_gags_are_single_shots(self):
        self.player.request("Side")
        self.assertEqual(self.play("idle", 225), ["SideIn", "SideRun", "SideLook", "SideOut", "Idle"])
        for name in ("Drum", "Gong", "Photo", "Clear", "Shades", "Ten",
                     "Listen", "Rub", "Peekaboo", "Dance", "FoxtailIdle", "Foxtail", "Flutter"):
            self.player.request(name)
            # Allow the current breath or blink to settle.
            frames = []
            for _ in range(LENGTHS[name] + 16):
                frames.append(self.player.advance(View("idle", "", 1, True), self.ticks / 30))
                self.ticks += 1
            self.assertEqual(
                [f.number for f in frames if f.clip == name], list(range(1, LENGTHS[name] + 1))
            )
            self.assertEqual({f.clip for f in frames}, {name, "Idle"})
            self.assertEqual(frames[-1].clip, "Idle")
        with self.assertRaises(ValueError):
            self.player.request("Working")

    def test_wake_and_source_reset_clear_pending_actions(self):
        self.player.request("Sleep")
        self.assertIn("Sleep", self.play("idle", 125))
        thinking = View("thinking", "", 1, True)
        poses = [self.player.advance(thinking, (self.ticks + i) / 30) for i in range(120)]
        self.ticks += len(poses)
        waking = [pose.number for pose in poses if pose.clip == "SleepOut"]
        self.assertEqual(waking, list(range(1, 86)))
        self.assertEqual(poses[-1].clip, "Thinking")
        self.player.request("Ten")
        self.player.reset(self.ticks / 30)
        self.assertEqual(self.play("idle", 151), ["Idle"])

    def test_rebind_during_drag_preserves_drag_and_drops_prior_turn(self):
        self.player.drag(True)
        self.play("working", 38)
        self.player.rebind(self.ticks / 30)
        self.assertEqual(self.play("idle", 40), ["Drag"])
        self.player.drag(False)
        self.assertEqual(self.play("idle", 70), ["Drag", "DragOut", "Idle"])

    def test_source_switch_during_side_run_omits_the_next_lap_and_look(self):
        self.player.request("Side")
        self.assertEqual(self.play("idle", 36), ["SideIn", "SideRun"])
        self.player.request("Gong")
        self.player.rebind(self.ticks / 30)
        frames = [self.player.advance(View("idle", "", 2, False), i / 30) for i in range(36, 110)]
        self.assertEqual([f.number for f in frames if f.clip == "SideRun"], list(range(7, 31)))
        self.assertEqual([f.number for f in frames if f.clip == "SideOut"], list(range(1, 36)))
        self.assertEqual({f.clip for f in frames}, {"SideRun", "SideOut", "Idle"})

    def test_side_look_returns_to_front_before_responding_to_latest_turn(self):
        self.player.request("Side")
        self.play("idle", 114)
        self.assertEqual(self.play("waiting", 10), ["SideLook"])
        self.assertEqual(self.play("done", 4), ["SideLook"])
        self.assertEqual(self.play("thinking", 107, 2),
                         ["SideLook", "SideOut", "ThinkingIn", "Thinking"])

    def test_pause_during_a_landing_continues_one_pose_at_a_time(self):
        self.player.drag(True)
        self.play("idle", 24)
        self.player.drag(False)
        self.play("idle", 20)
        frame = self.player.advance(View("idle", "", 0, False), 44 / 30)
        self.assertEqual(frame.clip, "DragOut")
        after = self.player.advance(View("working", "", 1, True), 3700)
        self.assertEqual((after.clip, after.number), ("DragOut", frame.number + 1))
        self.assertEqual(self.player.advance(View("waiting", "", 1, True), 3700.01), after)


if __name__ == "__main__":
    unittest.main()
