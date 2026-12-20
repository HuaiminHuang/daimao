import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "daimao" / "codex.py"
EVENTS = {
    "UserPromptSubmit": "start",
    "PreModelRequest": "thinking",
    "PostModelRequest": "step_end",
    "PreCompact": "thinking",
    "PostCompact": "step_end",
    "PreToolUse": "tool_start",
    "PostToolUse": "tool_end",
    "PermissionRequest": "permission",
    "Stop": "stopping",
    "Interrupt": "interrupted",
    "SessionEnd": "session_end",
}


class CodexTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "codex"
        self.home.mkdir()
        self.path = self.home / "hooks.json"
        self.env = dict(
            PATH=os.environ["PATH"], HOME=temp.name, CODEX_HOME=str(self.home), XDG_RUNTIME_DIR=temp.name
        )
        directory = self.root / "daimao"
        directory.mkdir(mode=0o700)
        self.server = socket.socket(socket.AF_UNIX)
        self.addCleanup(self.server.close)
        self.server.bind(str(directory / "events.sock"))
        self.server.listen()
        self.server.settimeout(0.25)

    def invoke(self, payload, command=None):
        result = subprocess.run(
            command or [sys.executable, "-I", str(SCRIPT)],
            shell=command is not None,
            env=self.env,
            cwd=self.root,
            input=payload if isinstance(payload, bytes) else json.dumps(payload).encode(),
            capture_output=True,
            timeout=2,
        )
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

    def receive(self):
        with self.server.accept()[0] as conn:
            with conn.makefile("rb") as stream:
                raw = stream.read()
        self.assertLessEqual(len(raw), 4096)
        self.assertTrue(raw.endswith(b"\n"))
        self.assertEqual(raw.count(b"\n"), 1)
        return json.loads(raw)

    def test_only_protocol_fields_cross_socket(self):
        for hook, event in EVENTS.items():
            with self.subTest(hook=hook):
                payload = dict(
                    hook_event_name=hook,
                    session_id="s",
                    prompt="secret",
                    cwd="/secret",
                    transcript_path="/private",
                    status="failed",
                    tool_input={"command": "secret"},
                    tool_response="private",
                    last_assistant_message="private",
                    error="secret",
                )
                expected = dict(source="codex", session="s", event=event)
                if hook != "SessionEnd":
                    payload["turn_id"] = expected["turn"] = "t"
                if hook in ("PreToolUse", "PostToolUse"):
                    payload["tool_use_id"] = expected["id"] = "call"
                self.invoke(payload)
                self.assertEqual(self.receive(), expected)

    def test_no_guessed_turn_subagent_or_invalid_packet(self):
        valid = dict(hook_event_name="Stop", session_id="s", turn_id="t")
        for payload in (
            b"{",
            b"[]",
            b"\xff",
            dict(valid, turn_id=None),
            dict(valid, turn_id=" "),
            dict(valid, agent_id="child"),
            dict(valid, session_id=42),
            dict(valid, turn_id="x" * 257),
            dict(valid, hook_event_name="PreToolUse"),
            dict(valid, hook_event_name="Unknown"),
        ):
            self.invoke(payload)
        with self.assertRaises(TimeoutError):
            self.server.accept()

    def test_delayed_post_hook_cannot_restart_a_stopping_turn(self):
        from daimao.state import Tracker

        for before, after in (("PreModelRequest", "PostModelRequest"), ("PreCompact", "PostCompact")):
            with self.subTest(after=after):
                tracker = Tracker("codex")
                for now, name in enumerate(("UserPromptSubmit", before, "Stop", after)):
                    self.invoke(dict(hook_event_name=name, session_id="s", turn_id="one"))
                    tracker.feed(self.receive(), now)
                self.assertEqual(tracker.view(3).state, "stopping")
                self.assertEqual(tracker.view(4.5).state, "idle")

                # The host can still start another attempt in the same turn.
                self.invoke(dict(hook_event_name=before, session_id="s", turn_id="one"))
                tracker.feed(self.receive(), 5)
                self.assertEqual(tracker.view(5).state, "thinking")
                self.assertEqual(tracker.view(5).serial, 1)

    def test_background_sample_cannot_take_over_after_stop(self):
        from daimao.state import Tracker

        tracker = Tracker("codex")
        main = dict(session_id="main", turn_id="one", transcript_path="/private")
        for now, name in enumerate(("UserPromptSubmit", "Stop")):
            self.invoke(dict(main, hook_event_name=name))
            tracker.feed(self.receive(), now)
        self.assertEqual(tracker.view(1).state, "stopping")

        # thread/sample creates a different session without an agent_id.
        sample = dict(session_id="sample", transcript_path=None)
        for name in ("UserPromptSubmit", "PreModelRequest", "PostModelRequest", "Stop"):
            self.invoke(dict(sample, turn_id="two", hook_event_name=name, kind="sampling"))
        self.invoke(dict(sample, hook_event_name="SessionEnd", reason="other"))
        with self.assertRaises(TimeoutError):
            self.receive()

        self.assertEqual(tracker.view(3.5).state, "idle")
        self.invoke(dict(main, session_id="next", turn_id="three", hook_event_name="UserPromptSubmit"))
        tracker.feed(self.receive(), 4)
        self.assertEqual((tracker.view(4).state, tracker.view(4).serial), ("thinking", 2))

    def test_explicit_ephemeral_opt_in_still_excludes_subagents(self):
        self.env["DAIMAO_CODEX_EPHEMERAL"] = "1"
        data = dict(session_id="s", turn_id="t", transcript_path=None, hook_event_name="UserPromptSubmit")
        self.invoke(dict(data, agent_id="child"))
        self.invoke(data)
        self.assertEqual(self.receive(), dict(source="codex", event="start", session="s", turn="t"))
        with self.assertRaises(TimeoutError):
            self.receive()

    def test_failed_sampling_is_correlated_without_forwarding_model_details(self):
        from daimao.state import Tracker

        tracker = Tracker("codex")
        data = dict(session_id="s", turn_id="one", kind="sampling", request_id="r", attempt_number=1)
        self.invoke(dict(data, hook_event_name="PreModelRequest"))
        start = self.receive()
        self.assertEqual(start, dict(source="codex", event="thinking", session="s", turn="one", id="1:r"))
        tracker.feed(start, 0)
        self.invoke(dict(data, hook_event_name="PostModelRequest", status="failed",
                         error="private", response_id="sensitive", token_usage={"input": 123}))
        failed = self.receive()
        self.assertEqual(failed, dict(start, event="step_failed"))
        tracker.feed(failed, 2)
        self.assertEqual(tracker.view(2).label, "本次请求失败")
        self.assertEqual(tracker.view(4.5).state, "idle")

        self.invoke(dict(data, hook_event_name="PreModelRequest", attempt_number=2))
        retry = self.receive()
        self.assertEqual(retry, dict(start, id="2:r"))
        tracker.feed(retry, 5)
        self.assertEqual(tracker.view(5).state, "thinking")
        self.assertEqual(tracker.view(5).serial, 1)
        self.invoke(dict(data, hook_event_name="PostModelRequest", attempt_number=2, status="completed"))
        self.assertEqual(self.receive(), dict(retry, event="step_end"))

    def test_non_sampling_or_incomplete_status_does_not_invent_a_failure(self):
        base = dict(hook_event_name="PostModelRequest", session_id="s", turn_id="t",
                    request_id="r", attempt_number=1, status="failed", kind="sampling")
        for change in ({"kind": "background_compaction"}, {"kind": "foreground_compaction"},
                       {"status": "cancelled"}, {"status": "other"}, {"request_id": ""},
                       {"attempt_number": 0}, {"attempt_number": True}, {"request_id": "x" * 256}):
            with self.subTest(change=change):
                self.invoke(base | change)
                packet = self.receive()
                self.assertEqual(packet["event"], "step_end")
                self.assertLessEqual(len(packet.get("id", "")), 256)

    def test_missing_listener_does_not_affect_approval(self):
        self.server.close()
        self.invoke(dict(hook_event_name="PermissionRequest", session_id="s", turn_id="t"))

    def test_stalled_stdin_exits_without_output(self):
        with subprocess.Popen(
            [sys.executable, "-I", str(SCRIPT)],
            env=self.env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as process:
            try:
                self.assertEqual(process.wait(timeout=0.85), 0)
                self.assertEqual(process.communicate(), (b"", b""))
            finally:
                if process.poll() is None:
                    process.kill()

    def test_merge_run_and_remove_preserves_other_settings(self):
        from daimao import codex

        other = {"type": "command", "command": "echo daimao/codex.py", "extra": 1}
        original = {
            "unknown": True,
            "hooks": {
                "Stop": [{"hooks": [other], "matcher": ".*", "future": 2}],
                "Future": [{"hooks": [other]}],
            },
        }
        self.path.write_text(json.dumps(original))
        before = self.path.stat()
        self.assertFalse(codex.status(self.home))
        self.assertTrue(codex.install(self.home))
        self.assertNotEqual(before.st_ino, self.path.stat().st_ino)
        self.assertTrue(codex.status(self.home))
        self.assertFalse(codex.install(self.home))
        data = json.loads(self.path.read_text())
        for event in EVENTS:
            groups = data["hooks"][event]
            self.assertEqual(len(groups), 2 if event == "Stop" else 1)
            (handler,) = groups[-1]["hooks"]
            self.assertEqual(handler["timeout"], 1)
            if event != "SessionEnd":
                self.assertIs(handler["async"], True)
        self.invoke(
            dict(hook_event_name="Stop", session_id="s", turn_id="t"),
            data["hooks"]["Stop"][-1]["hooks"][0]["command"],
        )
        self.assertEqual(self.receive()["event"], "stopping")
        data["hooks"]["Stop"][-1]["hooks"].append(other)
        self.path.write_text(json.dumps(data))
        self.assertTrue(codex.uninstall(self.home))
        self.assertFalse(codex.uninstall(self.home))
        self.assertFalse(codex.status(self.home))
        original["hooks"]["Stop"].append({"hooks": [other]})
        self.assertEqual(json.loads(self.path.read_text()), original)

    def test_missing_home_and_private_new_file(self):
        from daimao import codex

        self.home.rmdir()
        self.assertFalse(codex.uninstall(self.home))
        self.assertFalse(self.home.exists())
        self.assertTrue(codex.install(self.home))
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(set(json.loads(self.path.read_text())["hooks"]), set(EVENTS))
        self.assertTrue(codex.uninstall(self.home))
        self.assertFalse(codex.status(self.home))

    def test_refuse_damaged_config_and_symlinks(self):
        from daimao import codex

        for text in (
            "{",
            "[]",
            '{"hooks":null}',
            '{"hooks":{},"hooks":{}}',
            '{"hooks":{"Stop":[{"hooks":[{"type":"command"}]}]}}',
            '{"hooks":{"Stop":[{"hooks":42}]}}',
            '{"x":NaN}',
        ):
            self.path.write_text(text)
            for action in (codex.install, codex.uninstall):
                with self.assertRaises(ValueError):
                    action(self.home)
                self.assertEqual(self.path.read_text(), text)
        target = self.root / "target"
        target.write_text("{}")
        self.path.unlink()
        self.path.symlink_to(target)
        for action in (codex.install, codex.uninstall):
            with self.assertRaises((ValueError, OSError)):
                action(self.home)
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(target.read_text(), "{}")
        self.path.unlink()
        alias = self.root / "alias"
        alias.symlink_to(self.home)
        with self.assertRaises((ValueError, OSError)):
            codex.install(alias)
        self.assertFalse(self.path.exists())
