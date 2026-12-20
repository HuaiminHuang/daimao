"""Opt-in: render two frames from a local master, then damage and resume."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tests.blender import MOTION, motion_path


@unittest.skipUnless(os.getenv("BLENDER_MASTER"), "requires BLENDER_MASTER")
class RenderTest(unittest.TestCase):
    def test_codex_pass_reuses_cached_source_frames_and_repairs_missing_pose(self):
        # Reuse the opt-in production cache so this check costs one new frame.
        master = Path(os.environ["BLENDER_MASTER"]).resolve()
        cache = master.parent / "frames"
        if not (cache / "SideRun/hashes.json").is_file():
            self.skipTest("requires the local Codex source frames")
        import shutil

        with motion_path():
            from codex_sheet import export, render_plan

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            shutil.copyfile(master.parent / manifest.name, manifest)
            plan = render_plan(json.loads(manifest.read_text()))
            original = {}
            for name, numbers in plan.items():
                folder = root / "frames" / name
                folder.mkdir(parents=True)
                shutil.copyfile(cache / name / "hashes.json", folder / "hashes.json")
                for n in numbers:
                    if (name, n) == ("Error", 39):
                        continue
                    path = folder / f"{n:04}.png"
                    shutil.copyfile(cache / name / path.name, path)
                    original[path] = path.stat().st_mtime_ns
            result = subprocess.run(
                ["blender/studio", "-b", master, "-t", "3", "--python-exit-code", "1", "-P",
                 MOTION / "render.py", "--", "--output", root / "frames", "--codex"],
                text=True, capture_output=True,
            )
            self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-1000:])
            self.assertEqual(len(list((root / "frames").glob("*/*.png"))), 46)
            self.assertTrue(all(p.stat().st_mtime_ns == t for p, t in original.items()))
            self.assertTrue((export(root) / "spritesheet.webp").is_file())

    def test_repair_only_broken_frames(self):
        source = MOTION / "render.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def render():
                cmd = [
                    "blender/studio",
                    "-b",
                    os.environ["BLENDER_MASTER"],
                    "--python-exit-code",
                    "1",
                    "-P",
                    str(source),
                    "--",
                    "--output",
                    str(root),
                    "--takes",
                    "Idle",
                    "--limit",
                    "2",
                ]
                run = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                self.assertEqual(run.returncode, 0, run.stdout[-1000:])

            render()
            frames = sorted((root / "Idle").glob("*.png"))
            self.assertEqual([p.name for p in frames], ["0001.png", "0002.png"])

            def check(frame):
                with Image.open(frame) as im:
                    self.assertEqual((im.mode, im.size), ("RGBA", (768, 768)))
                    self.assertEqual(im.getchannel("A").getextrema(), (0, 255))

            check(frames[0])
            stamp = frames[0].stat().st_mtime_ns
            frames[1].write_bytes(frames[1].read_bytes()[:-1024])
            render()
            check(frames[1])
            self.assertEqual(frames[0].stat().st_mtime_ns, stamp)
            self.assertEqual(list(root.glob("*/*.partial.png")), [])
            self.assertEqual(len(json.loads((root / "Idle" / "hashes.json").read_text())["frames"]), 2)


if __name__ == "__main__":
    unittest.main()
