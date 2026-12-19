"""Exercise the offline wrapper without opening a Blender window."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path


class StudioTest(unittest.TestCase):
    def test_default_opens_animation_master_and_preserves_background_arguments(self):
        with tempfile.TemporaryDirectory() as home:
            executable = Path(home) / ".local/opt/blender-5.2.6-linux-x64/blender"
            executable.parent.mkdir(parents=True)
            executable.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n")
            executable.chmod(0o700)
            repo = Path(__file__).resolve().parents[1]

            def studio(*args):
                return subprocess.check_output(
                    [repo / "blender/studio", *args],
                    cwd=home,
                    env={"HOME": home, "PATH": os.environ["PATH"]},
                    text=True,
                ).splitlines()

            flags = ["--offline-mode", "--disable-autoexec"]
            self.assertEqual(studio("-b", "v 2.blend"), flags + ["-b", "v 2.blend"])
            self.assertEqual(studio(), flags + [str(repo / "blender/local/v0.4/Daimao-v0.4.blend")])
