"""Check the release CLI and encode short reels using only synthetic RGBA frames."""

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

NAMES = set(
    "Idle Look Thinking Working Waiting Done Walk Wave Caught Pet Drag "
    "Error SleepIn Sleep SleepOut Bow Shades Ten Clear Drum Gong Side Photo "
    "Listen Rub Peekaboo Dance FoxtailIdle Foxtail Flutter "
    "Wash CupEar Hesitate Hush ReachHop Boxer Dizzy Trail Shuffle Encore "
    "Toss Fumble Row Duckling Harvest Bloom FanStrike Parasol Nibble Potion Horn DozePeek".split()
)


class ManifestTest(unittest.TestCase):
    def test_cli_rejects_wrong_release_or_incomplete_manifest_before_reading_frames(self):
        script = Path(__file__).resolve().with_name("dsh_pack.py")
        albums = script.parents[2] / "daimao/albums"
        current = json.loads((albums / "v0.5.json").read_text())
        short = json.loads((albums / "v0.5.json").read_text())
        next(row for row in short["clips"] if row["name"] == "Groove")["frames"] = 31
        missing = {**current, "clips": [r for r in current["clips"] if r["name"] != "WorkLand"]}
        no_kind = json.loads((albums / "v0.5.json").read_text())
        del next(row for row in no_kind["clips"] if row["name"] == "Working")["kind"]
        old = json.loads((albums / "v0.4.json").read_text())
        for data, message in ((short, "invalid clip: Groove"), (missing, "incomplete clip list"),
                              (no_kind, "invalid clip: Working"), (old, "v0.5"), (current, "0001.png")):
            with self.subTest(message=message), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "manifest.json").write_text(json.dumps(data))
                result = subprocess.run([sys.executable, script], cwd=root, capture_output=True,
                                        env=dict(os.environ, DAIMAO_ASSETS=tmp), text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse((root / "dsh-pet").exists())


class PackTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pack = self.root / "dsh-pet"
        self.media = self.pack / "daimao-animation"
        self.config = self.pack / "daimao-config.json"
        with patch.dict(os.environ, DAIMAO_ASSETS=str(self.root)):
            self.packager = runpy.run_path(str(Path(__file__).with_name("dsh_pack.py")))
        names = NAMES - {"Side"} | {"SideIn", "SideRun", "SideLook", "SideOut", "Groove"}
        self.lengths = {name: 32 if name in {"Working", "Groove"} else 2 for name in names}
        for i, x in enumerate((128, 384), 1):
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-filter_threads",
                    "1",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=black@0:s=768x768,format=rgba,"
                    f"drawbox=x={x}:y=320:w=160:h=384:c=red:t=fill:replace=1,"
                    "drawbox=x=560:y=128:w=80:h=80:c=white@0.5:t=fill:replace=1",
                    "-frames:v",
                    "1",
                    "-threads",
                    "1",
                    self.root / f"{i:04}.png",
                ],
                check=True,
            )
        for name, count in self.lengths.items():
            folder = self.root / "frames" / name
            folder.mkdir(parents=True)
            for i in range(count):
                src = 2 if name == "Groove" else 1 if name == "Working" else i + 1
                shutil.copy(self.root / f"{src:04}.png", folder / f"{i+1:04}.png")

    def run_pack(self):
        jobs = self.packager["_plan_reels"](self.lengths)
        self.packager["_encode_reels"](jobs)

    def test_native_mapping_and_complete_media(self):
        self.run_pack()
        config = json.loads(self.config.read_text())
        (pet,) = config["pets"]
        self.assertTrue(pet["workStatusEnabled"])
        self.assertFalse(pet["balanceEnabled"])
        a = config["animations"]
        self.assertEqual(
            a["events"]["workStatus"], ["Thinking", "Working", "Thinking", "Waiting", "Done", "Error"]
        )
        self.assertEqual(a["sleep"], [{"start": ["SleepIn"], "loop": ["Sleep"], "end": ["SleepOut"]}])
        self.assertEqual(a["drag"], ["Drag"])
        self.assertEqual(a["turn"], [])
        self.assertEqual(a["moves"]["actions"], [])
        actions = [n for cat in a["categories"] for n in cat["actions"]]
        categories = {c["id"]: set(c["actions"]) for c in a["categories"]}
        self.assertLessEqual({"Listen", "Rub", "Peekaboo", "FoxtailIdle", "CupEar", "Wash"}, categories["日常"])
        self.assertLessEqual({"Dance", "Foxtail", "Flutter"}, categories["小剧场"])
        self.assertIn("Walk", actions)
        optional = {n for c in a["categories"] if not c["weight"] for n in c["actions"]}
        self.assertIn("Foxtail", optional)
        self.assertLessEqual({"Nibble", "Row", "DozePeek", "Toss", "Horn"}, optional)
        self.assertNotIn("FoxtailIdle", optional)
        self.assertNotIn("Foxtail", categories["日常"])
        self.assertLessEqual({"Drum", "Gong", "Clear", "Shades", "Ten", "Side", "Photo"}, optional)
        self.assertEqual(
            sum(config["animationWeights"].values()) + sum(cat["weight"] for cat in a["categories"]), 100
        )
        refs = actions + a["idle"] + a["clicks"] + a["drag"]
        for pool in [*a["events"].values(), *a["sleep"][0].values()]:
            refs.extend(pool)
        self.assertEqual(set(refs), NAMES)
        self.assertEqual({p.name for p in self.media.iterdir()}, {n + ".webm" for n in NAMES})
        count = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-count_frames",
                "-select_streams",
                "v",
                "-show_entries",
                "stream=nb_read_frames",
                "-of",
                "csv=p=0",
                self.media / "Side.webm",
            ]
        )
        self.assertEqual(int(count), 10, "turn, run twice, glance, turn back")
        pixels = subprocess.check_output([
            "ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", self.media / "Working.webm",
            "-vf", "alphaextract,crop=1:1:380:400", "-fps_mode", "passthrough", "-f", "rawvideo", "-"
        ])
        self.assertEqual([x > 128 for x in pixels], [True]*64 + [False]*32)

    def test_alpha_footline_motion_and_resume(self):
        self.run_pack()
        idle = self.media / "Idle.webm"
        stream = json.loads(
            subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", idle])
        )["streams"][0]
        self.assertEqual(
            [stream[k] for k in ("codec_name", "width", "height", "r_frame_rate")],
            ["vp9", 1024, 576, "30/1"],
        )
        alpha = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-threads",
                "1",
                "-c:v",
                "libvpx-vp9",
                "-i",
                idle,
                "-filter_threads",
                "1",
                "-vf",
                "alphaextract",
                "-threads",
                "1",
                "-f",
                "rawvideo",
                "-",
            ]
        )
        self.assertEqual(len(alpha), 2 * 1024 * 576)
        for i, x in enumerate([380, 572]):

            def sample(col, row, i=i):
                return alpha[(i * 576 + row) * 1024 + col]

            self.assertGreater(sample(x, 525), 248)
            self.assertLess(sample(x, 531), 7)
            self.assertLess(sample(952 - x, 525), 7)
            self.assertLess(sample(100, 320), 7)
            self.assertAlmostEqual(sample(670, 120), 127, delta=6)
        stamps = {p: p.stat().st_mtime_ns for p in self.media.iterdir()}
        bad = self.media / "Pet.webm"
        bad.write_bytes(b"corrupt")
        # A remux can preserve the source tag and nominal rate but shift every PTS.
        shifted = self.root / "shifted.webm"
        subprocess.run([
            "ffmpeg", "-v", "error", "-i", idle, "-c", "copy", "-output_ts_offset", "1", shifted,
        ], check=True)
        shifted.replace(idle)
        stamps[idle] = idle.stat().st_mtime_ns
        shutil.copy(self.root / "0002.png", self.root / "frames/Walk/0001.png")
        shutil.copy(self.root / "0001.png", self.root / "frames/Groove/0001.png")
        self.run_pack()
        self.assertGreater(bad.stat().st_size, 100)
        self.assertEqual({p.stem for p, t in stamps.items() if p.stat().st_mtime_ns != t}, {"Pet", "Walk", "Working", "Idle"})

    def test_missing_first_frame_aborts(self):
        (self.root / "frames/Idle/0001.png").unlink()
        with self.assertRaisesRegex(FileNotFoundError, "Idle/0001.png"):
            self.run_pack()
        self.assertFalse(self.config.exists())

    def test_refuse_unrelated_files(self):
        self.media.mkdir(parents=True)
        (self.media / "old.webm").touch()
        with self.assertRaisesRegex(ValueError, "old.webm"):
            self.run_pack()
        self.assertFalse(self.config.exists())

    def test_refuse_redirected_pack(self):
        other = self.root / "other"
        other.mkdir()
        self.pack.symlink_to(other)
        with self.assertRaisesRegex(ValueError, "Unexpected package link"):
            self.run_pack()
        self.assertFalse(list(other.iterdir()))


if __name__ == "__main__":
    unittest.main()
