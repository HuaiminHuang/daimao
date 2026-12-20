import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/adapter-demo"


class AdapterDemo(unittest.TestCase):
    def run_demo(self, source):
        with tempfile.TemporaryDirectory() as root:
            result = subprocess.run(
                [sys.executable, "-IB", SCRIPT, source], cwd=root,
                env={"HOME": root, "XDG_RUNTIME_DIR": root, "TMPDIR": root},
                capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(list(Path(root).iterdir()), [])
            return result

    def test_first_packet_contention_and_tool_duration(self):
        for source in ("codex", "dsh"):
            with self.subTest(source=source):
                result = self.run_demo(source)
                self.assertEqual(result.returncode, 0, result.stderr)
                rows = {row["step"]: row for row in map(json.loads, result.stdout.splitlines())}
                self.assertFalse(rows["bound"]["connected"])
                self.assertTrue(rows["first"]["connected"])
                self.assertEqual(rows["first"]["serial"], 0)
                self.assertEqual(rows["contender"]["serial"], 1)
                if source == "codex":
                    self.assertIn("2 个会话", rows["contender"].get("label", ""))
                    self.assertEqual(rows["end"]["serial"], 2)
                self.assertEqual(rows["short"]["state"], "working")
                self.assertNotIn("WorkIn", rows["short"]["clips"])
                self.assertIn("Working", rows["long"]["clips"])
                self.assertEqual(rows["end"]["state"], "done" if source == "dsh" else "thinking")
                self.assertEqual("Done" in rows["end"]["clips"], source == "dsh")
                self.assertEqual(rows["takeover"]["serial"], 2)
                self.assertEqual(rows["takeover"]["state"], "thinking")

    def test_reject_unregistered_source(self):
        result = self.run_demo("other")
        self.assertEqual(result.returncode, 2)
        self.assertIn("other", result.stderr)
