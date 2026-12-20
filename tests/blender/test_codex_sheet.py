"""Exercise the exporter on synthetic, frame-coded PNGs only."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps

from tests.blender import MOTION, motion_path


class SheetTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.script = MOTION / "codex_sheet.py"
        self.manifest = self.root / "manifest.json"
        self.albums = self.script.parents[2] / "daimao/albums"
        shutil.copyfile(self.albums / "v0.6.json", self.manifest)
        self.output = self.root / "codex/daimao"

    def run_export(self):
        return subprocess.run(
            [sys.executable, "-B", self.script],
            cwd=self.root,
            env=dict(os.environ, DAIMAO_ASSETS=str(self.root)),
            capture_output=True,
            text=True,
        )

    def test_render_plan_shares_mirrored_and_repeated_frames(self):
        with motion_path():
            import codex_sheet

        plan = codex_sheet.render_plan(json.loads(self.manifest.read_text()))
        self.assertEqual(set(plan), {"Idle", "SideRun", "Wave", "Done", "Error", "Waiting", "Working", "Thinking"})
        self.assertEqual(sum(map(len, plan.values())), 46)
        self.assertEqual(list(plan["SideRun"]), [1, 3, 6, 8, 11, 13, 16, 18])
        self.assertEqual(list(plan["Error"]), [26, 31, 35, 39, 42])
        self.assertEqual(list(plan["Idle"]), [1, 31, 56, 72, 96, 126])

    def test_pixelated_zoom_softens_the_silhouette_without_blurring_interior_lines(self):
        with motion_path():
            import codex_sheet

        source = Image.new("RGBA", (768, 768), (255, 0, 0, 0))
        draw = ImageDraw.Draw(source)
        draw.polygon([(116, 80), (381, 246), (657, 70), (608, 681), (165, 669)], fill=(48, 52, 130, 255))
        draw.ellipse((239, 279, 522, 506), fill=(246, 220, 197, 255))
        draw.ellipse((274, 319, 343, 390), outline=(20, 15, 17, 255), width=6)
        draw.arc((297, 364, 451, 444), 32, 144, fill=(20, 15, 17, 255), width=5)
        original = self.root / "source.png"
        source.save(original)
        for name, numbers in codex_sheet.render_plan(json.loads(self.manifest.read_text())).items():
            folder = self.root / "frames" / name
            folder.mkdir(parents=True)
            for number in numbers:
                os.link(original, folder / f"{number:04d}.png")
        result = self.run_export()
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(self.output / "spritesheet.webp") as sheet:
            tile = sheet.crop((0, 8, 192, 200))
        # A nearest-neighbour viewer repeats each alpha step over ~3 physical
        # pixels. Bound the edge contrast and preserve the area and footline.
        alpha = tile.getchannel("A")
        for axis in (alpha, alpha.transpose(Image.Transpose.TRANSPOSE)):
            diff = ImageChops.difference(axis.crop((0, 0, 191, 192)), axis.crop((1, 0, 192, 192)))
            self.assertLessEqual(diff.getextrema()[1], 154)

        def coverage(a):
            return sum(i * count for i, count in enumerate(a.histogram())) / 255

        expected = coverage(source.getchannel("A")) / 16
        self.assertAlmostEqual(coverage(alpha), expected, delta=expected * .003)
        self.assertEqual(alpha.point(lambda a: 255 if a >= 128 else 0).getbbox()[3], 170)
        ref = source.resize((192, 192), Image.Resampling.LANCZOS)
        center = (58, 70, 132, 128)
        self.assertEqual(tile.crop(center).tobytes(), ref.crop(center).tobytes())
        # Hidden red must not bleed into the purple hood.
        colors = tile.crop((0, 0, 192, 64)).getcolors(192 * 64)
        self.assertLess(max(r for _, (r, g, b, a) in colors if a > 24), 60)

    def test_default_tracks_and_fixed_camera(self):
        rows = [
            ("Idle", [1, 31, 56, 72, 96, 126]),
            ("SideRun", [3, 6, 8, 11, 13, 16, 18, 1]),
            ("SideRun", [3, 6, 8, 11, 13, 16, 18, 1]),
            ("Wave", [17, 24, 30, 45]),
            ("Done", [10, 17, 22, 31, 49]),
            ("Error", [26, 31, 35, 39, 42, 39, 35, 31]),
            ("Waiting", [7, 19, 30, 39, 47, 60]),
            ("Working", [6, 10, 17, 22, 26, 1]),
            ("Thinking", [1, 22, 36, 45, 59, 70]),
        ]
        for r, (name, numbers) in enumerate(rows):
            folder = self.root / "frames" / name
            if folder.exists():
                continue
            folder.mkdir(parents=True)
            for n in set(numbers):
                im = Image.new("RGBA", (768, 768))
                # Hair tips can disappear when resampling while an adjacent
                # saturated strand leaves a one-bit color in the empty texel.
                im.paste((30, 205, 90, 2), (71, 200, 180, 289))
                im.paste((235, 80, 10, 255), (180, 198, 211, 208))
                bottom = 600 if (name, n) == ("Done", 22) else 700
                im.paste((r + 1, n, 147, 255), (112, 80 + n // 2, 512, bottom))
                im.paste((255, 255, 255, 128), (520, 300, 600, 400))
                im.save(folder / f"{n:04}.png", compress_level=1)
        result = self.run_export()
        self.assertEqual(result.returncode, 0, result.stderr)
        pet = json.loads((self.output / "pet.json").read_text(encoding="utf8"))
        self.assertEqual(pet["id"], "daimao")
        self.assertEqual(pet["displayName"], "我呆呆的猫 V0.6")
        self.assertEqual(pet["spritesheetPath"], "spritesheet.webp")
        self.assertNotIn("animations", pet)
        with Image.open(self.output / pet["spritesheetPath"]) as sheet:
            self.assertEqual((sheet.format, sheet.mode, sheet.size), ("WEBP", "RGBA", (1536, 1872)))
            empty = sheet.getchannel("A").point([255] + [0] * 255)
            hidden = Image.new("RGB", sheet.size)
            hidden.paste(sheet.convert("RGB"), mask=empty)
            self.assertIsNone(hidden.getbbox(), "Desktop rejects color under zero alpha")
            for r, (_, numbers) in enumerate(rows):
                for c in range(8):
                    x, y = c * 192, r * 208
                    tile = sheet.crop((x, y, x + 192, y + 208))
                    if c >= len(numbers):
                        self.assertIsNone(tile.getbbox())
                        continue
                    if r == 1:
                        tile = ImageOps.mirror(tile)
                    self.assertEqual(
                        tile.getpixel((88, 96)), (2 if r == 2 else r + 1, numbers[c], 147, 255)
                    )
                    self.assertEqual(tile.getpixel((140, 96))[3], 128)
                    self.assertEqual(tile.getpixel((96, 178))[3] > 0, (r, c) != (4, 2))
                    self.assertEqual(tile.getpixel((96, 195))[3], 0)

    def test_rejects_changed_cycle_length(self):
        data = json.loads(self.manifest.read_text())
        next(c for c in data["clips"] if c["name"] == "Working")["frames"] = 40
        self.manifest.write_text(json.dumps(data))
        result = self.run_export()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Working", result.stderr)
        self.assertFalse(self.output.exists())

    def test_rejects_old_art_and_incomplete_album_before_sampling(self):
        data = json.loads(self.manifest.read_bytes())
        data["clips"] = [row for row in data["clips"] if row["name"] != "Nibble"]
        self.manifest.write_text(json.dumps(data))
        for version in (None, "0.4", "0.5"):
            if version:
                shutil.copyfile(self.albums / f"v{version}.json", self.manifest)
            result = self.run_export()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("manifest.json", result.stderr)
            self.assertNotIn("0001.png", result.stderr)
            self.assertFalse(self.output.exists())

    def test_rejects_retimed_manifest_before_loading_images(self):
        data = json.loads(self.manifest.read_text())
        data["fps"] = 24
        self.manifest.write_text(json.dumps(data))
        result = self.run_export()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("fps", result.stderr)
        self.assertFalse(self.output.exists())

    def test_rgb_frame_cannot_replace_transparency(self):
        path = self.root / "frames/Idle/0001.png"
        path.parent.mkdir(parents=True)
        Image.new("RGB", (768, 768)).save(path)
        result = self.run_export()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RGBA", result.stderr)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
