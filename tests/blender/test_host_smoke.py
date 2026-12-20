"""Opt-in Linux integration test: python3 -B -m unittest tests.blender.test_host_smoke"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.blender import MOTION

ROOT = Path(os.getenv("DAIMAO_PET_HOST", ".")).resolve()


def fixture(root):
    folder = root / "blocks"
    assets = folder / "daimao-animation"
    assets.mkdir(parents=True, exist_ok=True)
    clips = ["idle", "working", "waiting", "success", "error"]
    for name, color in zip(clips, ["cyan", "blue", "orange", "green", "red"]):
        duration = 3.2 if name == "working" else 2
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color={color}:s=120x120:r=30:d={duration},format=yuva420p,pad=320:180:100:30:color=black@0",
                "-c:v",
                "libvpx-vp9",
                "-threads",
                "2",
                str(assets / (name + ".webm")),
            ],
            check=True,
            cwd=root,
            env={"PATH": "/usr/bin:/bin", "HOME": str(root), "TMPDIR": str(root)},
        )
    data = {
        "pets": [
            {
                "id": "block1",
                "name": "Blocks",
                "display": "desktop",
                "size": 320,
                "workStatusEnabled": True,
                "balanceEnabled": False,
            }
        ],
        "animations": {
            "idle": ["idle"],
            "turn": [],
            "drag": [],
            "clicks": [],
            "moves": {"default": {}, "actions": []},
            "categories": [],
            "events": {
                "balance": ["idle"],
                "workStatus": ["working", "working", "idle", "waiting", "success", "error"],
            },
        },
        "animationWeights": {"idle": 100, "turn": 0, "move": 0},
    }
    (folder / "daimao-config.json").write_text(json.dumps(data))
    return folder


@unittest.skipUnless(os.getenv("DAIMAO_PET_HOST"), "set DAIMAO_PET_HOST for dsh-pet")
class Standalone(unittest.TestCase):
    def smoke(self, *flags):
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        run = subprocess.run(
            [sys.executable, "-B", MOTION / "host_smoke.py", fixture(Path(tmp.name)), *flags],
            text=True,
            stdout=subprocess.PIPE,
            env={
                "PATH": os.environ["PATH"],
                "HOME": str(ROOT),
                "DAIMAO_PET_HOST": str(ROOT),
                "TMPDIR": str(ROOT),
            },
        )
        self.assertEqual(run.returncode, 0)
        self.assertNotRegex(run.stdout, r"(?i)https?://|127\.0\.0\.1|token|file://")
        return json.loads(run.stdout)

    def test_cadence_excludes_fade_and_separates_switches(self):
        report = self.smoke("--cadence")
        self.assertTrue(report["sandboxed"])
        rows = report["cadence"]["segments"]
        self.assertEqual([r["state"] for r in rows], ["idle", "working", "waiting", "success", "idle"])
        for row in rows:
            self.assertEqual(row.get("sourceFrames"), 96 if row["state"] == "working" else 60)
            if row["state"] in {"working", "waiting"}:
                self.assertGreaterEqual(row["stable"]["spanMs"], 2000 * row["durationSec"])
            self.assertAlmostEqual(row["stable"]["fps"], 30, delta=4)
            self.assertGreater(row["stable"]["frames"], 20)
            self.assertGreater(row["stable"]["spanMs"], 900)
            self.assertGreaterEqual(row["stable"]["maxMs"], row["stable"]["p95Ms"])
            self.assertGreater(row["stable"]["p95Ms"], 30)
            self.assertGreaterEqual(row["stable"]["dropped"], 0)
        for row in rows[1:]:
            self.assertGreater(row["visibleMs"], 0)
            self.assertGreater(row["opaqueMs"], row["visibleMs"])
            self.assertGreater(row["handoffMs"], 0)
            self.assertGreater(row["all"]["frames"], row["stable"]["frames"])

    def test_alpha_playback_and_recovery(self):
        report = self.smoke()
        self.assertNotIn("cadence", report)
        self.assertEqual(report["pet"], "block1")
        self.assertTrue(report["sandboxed"])
        self.assertEqual(
            [s["file"] for s in report["samples"]],
            [
                "idle.webm",
                "working.webm",
                "waiting.webm",
                "success.webm",
                "idle.webm",
                "error.webm",
                "idle.webm",
            ],
        )
        for sample in report["samples"]:
            self.assertEqual(sample["alpha"], [0, 255])
            self.assertEqual(sample["codec"], "vp9")
            self.assertEqual(sample.get("fps"), 30)
            self.assertEqual(sample["sourceAlpha"], [0, 255])
            self.assertGreater(sample["frames"], 1)


if __name__ == "__main__":
    unittest.main()
