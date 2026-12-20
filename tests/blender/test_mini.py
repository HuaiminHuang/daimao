"""The desktop's local V3 track layout differs from the CLI's nine rows."""

import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tests.blender import MOTION, motion_path


class DesktopPetTest(unittest.TestCase):
    @motion_path()
    def test_clockwise_gaze_and_camera_relative_running_headings(self):
        self.assertIsNotNone(importlib.util.find_spec("mini_poses"), "Missing directional poses")
        import mini_poses

        looks = [mini_poses.look(n) for n in range(16)]
        for i, p in enumerate(looks):
            self.assertAlmostEqual(p["lookX"], math.sin(i * math.pi / 8))
            self.assertAlmostEqual(p["lookY"], math.cos(i * math.pi / 8))
            self.assertAlmostEqual(math.hypot(p["lookX"], p["lookY"]), 1)
        self.assertLess(looks[0]["nod"], -8)
        self.assertGreater(looks[4]["turn"], 10)
        self.assertGreater(looks[8]["nod"], 8)
        self.assertLess(looks[12]["turn"], -10)
        for angle in range(0, 360, 45):
            steps = [mini_poses.run(angle, t) for t in (0, 6, 12, 18)]
            for pose in steps:
                self.assertAlmostEqual((pose["yaw"] - 28 + angle) % 360, 180)
            self.assertEqual([p["stepL"] > .1 for p in steps], [False, True, False, False])
            self.assertEqual([p["stepR"] > .1 for p in steps], [False, False, False, True])

    def test_desktop_pack_uses_the_right_rows_and_keeps_the_cli_art(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = MOTION / "codex_sheet.py"
            shutil.copyfile(script.resolve().parents[2] / "daimao/albums/v0.5.json", root / "manifest.json")
            marker = root / "codex/daimao/pet.json"
            marker.parent.mkdir(parents=True)
            marker.write_bytes(b"do not change")

            def png(folder, n, code):
                folder.mkdir(parents=True, exist_ok=True)
                im = Image.new("RGBA", (768, 768))
                im.paste((code, n, 35, 255), (180, 150, 500, 700))
                im.save(folder / f"{n:04}.png", compress_level=1)

            for i in range(16):
                png(root / "mini-poses/Look", i + 1, 100)
            for heading in range(0, 360, 45):
                for n in range(1, 5):
                    png(root / f"mini-poses/Run{heading}", n, heading // 45 + 120)
            for i, name in enumerate(("Idle", "Wave", "Done", "Error", "Waiting", "Working", "Thinking")):
                count = next(c["frames"] for c in json.loads((root / "manifest.json").read_text())["clips"]
                             if c["name"] == name)
                png(root / "frames" / name, 1, i + 1)
                for n in range(2, count + 1):
                    os.link(root / f"frames/{name}/0001.png", root / f"frames/{name}/{n:04}.png")
            proc = subprocess.run([sys.executable, "-B", script, "--mini"], env=dict(os.environ, DAIMAO_ASSETS=tmp),
                                  text=True, capture_output=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(marker.read_bytes(), b"do not change")
            d = root / "codex/daimao-mini"
            self.assertEqual(json.loads((d / "pet.json").read_text()), {
                "id": "daimao-mini", "spriteVersionNumber": 3,
                "displayName": "我呆呆的猫 V0.5", "spritesheetPath": "spritesheet.webp",
            })
            with Image.open(d / "spritesheet.webp") as atlas:
                self.assertEqual((atlas.size, atlas.mode), ((1536, 3536), "RGBA"))
                for row, code in enumerate((1, 122, 126, 2, 3, 4, 5, 6, 7, 100, 100, 120, 124, 121, 127, 123, 125)):
                    for col in range(8):
                        pixel = atlas.getpixel((col * 192 + 90, row * 208 + 98))
                        if col >= 4 and row not in (9, 10):
                            self.assertEqual(pixel, (0, 0, 0, 0))
                        else:
                            self.assertEqual((pixel[0], pixel[3]), (code, 255))
                            if code >= 100:
                                self.assertEqual(pixel[1], col + (9 if row == 10 else 1))
