"""Exercise the standalone exporter in a disposable synthetic project."""

import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image


class WebmTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.script = Path(__file__).with_name("webm.py").resolve()
        location = patch.dict(os.environ, {"DAIMAO_ASSETS": str(self.root)})
        location.start()
        self.addCleanup(location.stop)
        clips = [{"name": "Move", "frames": 3}, {"name": "Still", "frames": 1}]
        (self.root / "manifest.json").write_text(json.dumps({"fps": 30, "clips": clips}))
        self.folder = self.root / "frames/Move"
        self.target = self.root / "webm/Move.webm"
        for clip in clips:
            folder = self.root / "frames" / clip["name"]
            folder.mkdir(parents=True)
            for i in range(1, clip["frames"] + 1):
                im = Image.new("RGBA", (768, 768), (0, 255, 0, 0))
                im.paste((240, 48, 32, 255), (100 * i + 1, 160, 100 * i + 81, 704))
                im.paste((240, 48, 32, 128), (500, 200, 600, 300))
                im.save(folder / f"{i:04}.png")
        (self.folder / "0004.png").write_bytes(b"ignore stale extra frame")

    def export(self, *args, ok=True):
        run = subprocess.run(
            [sys.executable, self.script, *args], cwd=self.root, capture_output=True, text=True
        )
        self.assertEqual(run.returncode == 0, ok, run.stderr)
        return json.loads((self.root / "webm-check.json").read_text())["clips"]

    def test_exact_frames_straight_color_footline_and_alpha(self):
        report = self.export()
        self.assertEqual(set(report), {"Move", "Still"})
        self.assertEqual(report["Move"]["decoded_frames"], 3)
        self.assertEqual(report["Move"]["source_bbox"], [101, 160, 600, 704])
        self.assertEqual(report["Move"]["issues"], [])
        info = json.loads(
            subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", self.target])
        )
        (stream,) = info["streams"]
        self.assertEqual((stream["codec_name"], stream["r_frame_rate"]), ("vp9", "30/1"))
        data = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-c:v",
                "libvpx-vp9",
                "-i",
                self.target,
                "-fps_mode",
                "passthrough",
                "-pix_fmt",
                "rgba",
                "-f",
                "rawvideo",
                "-",
            ]
        )
        size = 768 * 768 * 4
        self.assertEqual(len(data), size * 3)
        for i, x in enumerate((101, 201, 301)):
            im = Image.frombytes("RGBA", (768, 768), data[i * size : (i + 1) * size])
            self.assertEqual(
                im.getchannel("A").point(lambda a: 255 if a > 64 else 0).getbbox(), (x, 160, 600, 704)
            )
            self.assertGreater(im.getpixel((x, 400))[0], 190)
            for actual, expected in zip(im.getpixel((550, 250)), (240, 48, 32, 128)):
                self.assertAlmostEqual(actual, expected, delta=8)

    def test_faint_moving_droplet_preserves_the_bottom_of_the_picture(self):
        manifest = {"fps": 30, "clips": [{"name": "Move", "frames": 24}]}
        (self.root / "manifest.json").write_text(json.dumps(manifest))
        with Image.open(self.folder / "0001.png") as base:
            for i in range(24):
                image = base.copy()
                image.putpixel((541 + i % 3, 711), (200, 240, 255, 16 + i))
                image.save(self.folder / f"{i + 1:04}.png")
        clip = self.export("--takes", "Move")["Move"]
        self.assertEqual(clip["issues"], [])
        self.assertEqual(clip["decoded_frames"], 24)
        for box in clip["decoded_boxes"]:
            self.assertAlmostEqual(box[3], 712, delta=2)
        self.assertTrue(self.export("--takes", "Move")["Move"]["reused"])

    def test_retry_cannot_replace_good_movie_with_invisible_frames(self):
        self.export("--takes", "Move")
        before = self.target.read_bytes()
        faint = Image.new("RGBA", (768, 768))
        faint.paste((24, 85, 165, 1), (80, 80, 348, 520))
        faint.save(self.folder / "0002.png")
        clip = self.export("--takes", "Move", ok=False)["Move"]
        self.assertTrue(clip.get("lossless"), "missing lossless retry")
        self.assertIn((2, "alpha_mismatch"), [(i["frame"], i["code"]) for i in clip["issues"]])
        self.assertNotIn("webm_sha256", clip)
        self.assertEqual(self.target.read_bytes(), before)

    def test_resume_repair_and_source_change(self):
        self.export("--takes", "Move")
        self.assertFalse((self.root / "webm/Still.webm").exists())
        stamp = self.target.stat().st_mtime_ns
        self.export()
        self.assertEqual(stamp, self.target.stat().st_mtime_ns)
        self.target.write_bytes(self.target.read_bytes()[:-50])
        self.assertFalse(self.export("--takes", "Move")["Move"]["reused"])
        shutil.copy(self.folder / "0003.png", self.folder / "0001.png")
        self.assertEqual(self.export()["Move"]["source_bbox"], [201, 160, 600, 704])

    def test_partial_run_does_not_adopt_old_report(self):
        path = self.root / "webm-check.json"
        path.write_text(json.dumps({"fps": 24, "clips": {"Still": {"frames": 1}}}))
        self.assertEqual(set(self.export("--takes", "Move")), {"Move"})
        self.assertEqual(json.loads(path.read_text())["fps"], 30)

    def test_refuse_redirected_output(self):
        other = self.root / "other"
        other.mkdir()
        self.target.parent.symlink_to(other)
        run = subprocess.run([sys.executable, self.script], capture_output=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse(list(other.iterdir()))

    def test_bad_frames_all_reported_and_no_partial_output(self):
        im = Image.new("RGBA", (768, 768))
        im.save(self.folder / "0001.png")
        im.paste("black", (0, 0, 768, 768))
        im.save(self.folder / "0002.png")
        im.paste((0, 0, 0, 0), (1, 0, 768, 768))
        im.save(self.folder / "0003.png")
        issues = self.export(ok=False)["Move"]["issues"]
        for frame, code in [(1, "empty"), (2, "opaque_background"), (3, "edge")]:
            self.assertIn((frame, code), [(a["frame"], a["code"]) for a in issues])
        self.assertFalse(self.target.exists())
        self.assertTrue((self.root / "webm/Still.webm").exists())

    def test_missing_and_invalid_frames_preserve_frame_indices(self):
        (self.folder / "0001.png").unlink()
        Image.new("RGB", (768, 768)).save(self.folder / "0002.png")
        clip = self.export("--takes", "Move", ok=False)["Move"]
        self.assertEqual(clip["source_boxes"], [None, None, [301, 160, 600, 704]])
        self.assertEqual([issue["frame"] for issue in clip["issues"]], [1, 2])

    def test_decoder_counts_real_frames_and_detects_alpha_substitution(self):
        self.export("--takes", "Move")
        verify = runpy.run_path(str(self.script))["verify"]
        result = verify(self.target, [Image.new("L", (768, 768))] * 4)
        self.assertEqual(result["decoded_frames"], 3)
        self.assertEqual(
            [issue["code"] for issue in result["issues"]], ["alpha_mismatch"] * 3 + ["decoded_frame_count"]
        )


if __name__ == "__main__":
    unittest.main()
