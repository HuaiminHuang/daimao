"""Exercise the release guard on a temporary Git index, never on the user's files."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GUARD = Path(__file__).resolve().parents[2] / "scripts/public_files.py"


class PublicFiles(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.env = dict(HOME=work.name, PATH=os.environ["PATH"], LANG="C.UTF-8")
        self.git("init", "-q")
        self.stage("README.md", b"# Public docs")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True)

    def stage(self, path, content):
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        self.git("add", "--", path)

    def run_check(self):
        return subprocess.run(
            [sys.executable, "-IB", GUARD], cwd=self.root, env=self.env, text=True, capture_output=True
        )

    def test_python_and_node_tests_belong_in_module_directories(self):
        for path in ("tests/blender/test_ball.py", "tests/adapters/dsh.test.mjs", "tests/fixtures_daimao.py"):
            self.stage(path, b"")
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stderr)
        misplaced = (
            "blender/motion/test_example.py",
            "daimao/test_example.py",
            "tests/example.test.mjs",
            "daimao/tests/desktop/test_example.py",
        )
        for path in misplaced:
            self.stage(path, b"")
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        for path in misplaced:
            self.assertIn(path, result.stderr)

    def test_local_untracked_art_is_allowed_but_staged_private_files_are_rejected(self):
        (self.root / "movie.webm").touch()
        self.stage("docs/diagram.svg", b"<svg></svg>")
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stderr)
        for path in ("blender/local/notes.md", "demo.webp", ".credentials.yaml", "old.blend1", ".env.live"):
            self.stage(path, b"private")
        (self.root / "link").symlink_to("README.md")
        self.git("add", "link")
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        for path in ("blender/local/notes.md", "demo.webp", ".credentials.yaml", "old.blend1", ".env.live", "link"):
            self.assertIn(path, result.stderr)

    def test_reads_staged_bytes_even_when_worktree_is_cleaned_and_never_echoes_secrets(self):
        secret = "github_pat_" + "X" * 54
        self.stage("sample.txt", secret.encode())
        (self.root / "sample.txt").write_text("already removed from working copy")
        self.stage("archive.txt", b"abc\0binary")
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("sample.txt", result.stderr)
        self.assertIn("archive.txt", result.stderr)
        self.assertNotIn(secret, result.stderr + result.stdout)
