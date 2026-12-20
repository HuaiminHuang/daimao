"""Public adapter entry points must work across an in-place checkout update."""

import hashlib
import json
import os
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from daimao.listener import Listener
from daimao.release import REPO


class AdapterCompatibility(unittest.TestCase):
    def test_existing_isolated_hook_runs_and_can_be_removed(self):
        from daimao import codex as legacy
        from daimao.adapters import codex

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            script = REPO / "daimao/codex.py"
            command = shlex.join(["python3", "-I", str(script), "--daimao-codex-v1"])
            handler = {"type": "command", "command": command, "timeout": 1, "async": True}
            config = home / "hooks.json"
            config.write_text(json.dumps({"hooks": {"PreToolUse": [{"hooks": [handler]}]}}))
            self.assertTrue(codex.install(home))
            hooks = json.loads(config.read_text())["hooks"]
            self.assertEqual(hooks["PreToolUse"], [{"hooks": [handler]}])
            self.assertTrue(legacy.status(home))
            self.assertFalse(legacy.install(home))

            # The host may be working in a project containing its own Python modules.
            (home / "json.py").write_text("raise RuntimeError('imported project code')")
            (home / "daimao.py").write_text("raise RuntimeError('imported project code')")
            env = dict(PATH=os.environ["PATH"], HOME=tmp, XDG_RUNTIME_DIR=tmp, PYTHONPATH=tmp)
            payload = dict(hook_event_name="PreToolUse", session_id="s", turn_id="t",
                           tool_use_id="call", prompt="private", tool_input={"command": "private"})
            with patch.dict(os.environ, XDG_RUNTIME_DIR=tmp), Listener() as listener:
                run = subprocess.run(command, shell=True, input=json.dumps(payload), text=True,
                                     capture_output=True, cwd=home, env=env, timeout=2)
                self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))
                self.assertEqual(listener.drain(), [
                    dict(source="codex", event="tool_start", session="s", turn="t", id="call")
                ])
            self.assertTrue(codex.uninstall(home))
            self.assertEqual(json.loads(config.read_text())["hooks"], {})

    def test_v1_overlay_can_be_replaced_and_removed_from_either_api(self):
        from daimao import dsh as legacy
        from daimao.adapters import dsh

        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            target = profile / "dsh-plugin-daimao"
            target.mkdir()
            old = {"index.js": b"// previous release", "package.json": b"{}", "cordis.patch.yml": b"[]"}
            for name, data in old.items():
                (target / name).write_bytes(data)
            receipt = {name: hashlib.sha256(data).hexdigest() for name, data in old.items()}
            (target / ".daimao-install-v1.json").write_text(json.dumps(receipt, sort_keys=True))
            self.assertTrue(dsh.status(profile)["installed"])
            with self.assertRaises(RuntimeError):
                dsh.install(profile)
            self.assertFalse(dsh.uninstall(profile)["installed"])
            self.assertTrue(legacy.install(profile)["installed"])
            plugin = REPO / "adapters/dsh/index.js"
            self.assertEqual((target / "index.js").read_bytes(), plugin.read_bytes())
            self.assertEqual(dsh.install(profile)["patch"], str(target / "cordis.patch.yml"))
            self.assertFalse(legacy.uninstall(profile)["installed"])
            self.assertFalse(target.exists())

    def test_codex_atlas_installed_through_original_api_remains_managed(self):
        from daimao import pet as legacy
        from daimao.adapters import pet
        from tests.fixtures_daimao import atlas

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            assets = Path(tmp) / "art"
            atlas(assets)
            self.assertTrue(legacy.install(home, assets))
            self.assertEqual(pet.installed_name(home), "呆猫")
            self.assertFalse(pet.install(home, assets))
            self.assertTrue(pet.uninstall(home))
            self.assertFalse(legacy.status(home))
