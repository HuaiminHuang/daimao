import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "daimao" / "codex.py"
EVENTS = {
    "UserPromptSubmit": "start",
    "PreModelRequest": "thinking",
    "PostModelRequest": "thinking",
    "PreCompact": "thinking",
    "PostCompact": "thinking",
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
