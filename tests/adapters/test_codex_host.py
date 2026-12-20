"""Opt in with DAIMAO_CODEX_BIN pointing to the native Linux Codex executable."""

import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = os.environ.get("DAIMAO_CODEX_BIN", "")


@unittest.skipUnless(BIN, "set DAIMAO_CODEX_BIN for offline Codex acceptance")
class CodexHostTest(unittest.TestCase):
    def test_real_hook_inventory_and_delivery(self):
        # Keep the test driver and observer read-only, separate from the working directory.
        result = subprocess.run(
            [
                "bwrap",
                "--unshare-all",
                "--die-with-parent",
                "--new-session",
                "--ro-bind",
                "/usr",
                "/usr",
                "--symlink",
                "usr/bin",
                "/bin",
                "--symlink",
                "usr/lib",
                "/lib",
                "--symlink",
                "usr/lib64",
                "/lib64",
                "--proc",
                "/proc",
                "--dev",
                "/dev",
                "--tmpfs",
                "/tmp",
                "--tmpfs",
                "/home",
                "--dir",
                "/home/test",
                "--dir",
                "/home/runtime",
                "--ro-bind",
                str(Path(BIN).resolve(strict=True)),
                "/codex",
                "--ro-bind",
                str(ROOT / "daimao"),
                "/src/daimao",
                "--ro-bind",
                str(Path(__file__).with_name("test_codex.py")),
                "/src/tests/adapters/test_codex.py",
                "--ro-bind",
                __file__,
                "/src/tests/adapters/test_codex_host.py",
                "--dir",
                "/work",
                "--chdir",
                "/work",
                "python3",
                "-IB",
                "-c",
                "import sys; sys.path[:0] = ['/src', '/src/tests/adapters']; "
                "from test_codex_host import check_host; check_host()",
            ],
            env=dict(
                PATH="/usr/bin:/bin",
                HOME="/home/test",
                CODEX_HOME="/home/test/.codex",
                XDG_RUNTIME_DIR="/home/runtime",
            ),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def request(server, number, method, **params):
    print(json.dumps(dict(id=number, method=method, params=params)), file=server.stdin, flush=True)
    for line in server.stdout:
        message = json.loads(line)
        if message.get("id") == number:
            if "error" in message:
                raise AssertionError(message)
            return message["result"]
    raise AssertionError(f"app-server closed before replying to {method}")


def list_hooks():
    # Start fresh for each inventory so uninstall is checked against disk.
    with subprocess.Popen(
        ["/codex", "app-server"], text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as server:
        request(
            server,
            1,
            "initialize",
            clientInfo=dict(name="daimao", version="1"),
            capabilities=dict(experimentalApi=True),
        )
        print('{"method":"initialized"}', file=server.stdin, flush=True)
        (entry,) = request(server, 2, "hooks/list", cwds=[os.getcwd()])["data"]
        if entry["cwd"] != os.getcwd() or entry.get("errors"):
            raise AssertionError(entry)
        return entry["hooks"]


def check_host():
    from test_codex import EVENTS

    from daimao import codex
    from daimao.listener import Listener

    check = unittest.TestCase()
    home = Path(os.environ["CODEX_HOME"])
    check.assertTrue(codex.install(home))
    hooks = list_hooks()
    names = {name[0].lower() + name[1:]: name for name in EVENTS}
    check.assertCountEqual([hook["eventName"] for hook in hooks], names)
    for hook in hooks:
        check.assertEqual(hook["trustStatus"], "untrusted")
        check.assertIs(hook["enabled"], True)
        check.assertEqual(hook["handlerType"], "command")
        check.assertEqual(hook["sourcePath"], str(home / "hooks.json"))
        check.assertEqual(hook["command"], "python3 -I /src/daimao/codex.py --daimao-codex-v1")

    # Exercise the observer independently; Codex never dispatches a hook or turn.
    with Listener() as listener:
        for hook in hooks:
            name = names[hook["eventName"]]
            payload = dict(hook_event_name=name, session_id="session", prompt="private")
            expected = dict(source="codex", session="session", event=EVENTS[name])
            if name != "SessionEnd":
                payload["turn_id"] = expected["turn"] = "turn"
            if name in ("PreToolUse", "PostToolUse"):
                payload["tool_use_id"] = expected["id"] = "call"
            result = subprocess.run(
                hook["command"],
                shell=True,
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                timeout=2,
            )
            check.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""), name)
            check.assertEqual(listener.drain(), [expected], name)

    check.assertTrue(codex.uninstall(home))
    check.assertEqual(list_hooks(), [])
