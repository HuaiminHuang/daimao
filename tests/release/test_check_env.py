"""The setup command must not install over an existing environment."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SETUP = Path(__file__).resolve().parents[2] / "scripts/setup-check"


class CheckEnvironment(unittest.TestCase):
    def test_existing_directory_and_symlink_are_rejected_before_installation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tools = root / "my tools"
            tools.mkdir()
            alias = root / "link"
            alias.symlink_to(tools)
            for target in (tools, alias):
                result = subprocess.run(
                    ["bash", SETUP, target], cwd=tmp, env=dict(HOME=tmp, PATH=os.defpath),
                    capture_output=True, text=True, timeout=3,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("已存在", result.stderr)
                self.assertEqual(list(tools.iterdir()), [])
