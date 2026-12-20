"""DSH needs the complete task clips, including every bridge and eyelid pose."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tests.fixtures_daimao import album


class TransitionTest(unittest.TestCase):
    def test_work_cycle_uses_two_steps_then_a_variation(self):
        from daimao.dsh_sheet import timeline

        film = timeline("0.5")
        self.assertEqual(film["workCycle"], [265, 265, 546])
        self.assertEqual(film["workDelayMs"], 180)

    def test_every_tile_can_reach_each_task_without_stalling_or_leaving_the_sheet(self):
        from daimao.dsh_sheet import timeline

        for version, count in (("0.4", 832), ("0.5", 920), ("0.6", 920)):
            with self.subTest(version=version):
                self.check_routes(timeline(version), count)

    def check_routes(self, plan, count):
        self.assertEqual(plan["fps"], 30)
        targets = {"idle": 0, "thinking": 168, "working": 265, "waiting": 320, "done": 408, "error": 468}
        self.assertEqual(set(plan["next"]), set(targets))
        for state, first in targets.items():
            row = plan["next"][state]
            self.assertEqual(len(row), count)
            self.assertTrue(all(0 <= tile < count for tile in row))
            for start in range(count):
                current = start
                for _ in range(163):  # 144 FoxtailIdle frames plus ThinkingIn.
                    if current == first:
                        break
                    current = row[current]
                else:
                    self.fail(f"unreachable {state} from {start}")

    def test_foxtail_idle_finishes_once_before_each_task(self):
        from daimao.dsh_sheet import timeline

        self.check_tail(timeline(), 832)
        self.check_tail(timeline("0.5"), 920)

    def check_tail(self, plan, count):
        self.assertEqual(len(plan["offsets"]), 18)
        self.assertNotIn("Foxtail", plan["offsets"])
        self.assertEqual(plan["offsets"].get("FoxtailIdle"), 776)
        for state, entry in dict(idle=0, thinking=150, working=257, waiting=305, done=408, error=468).items():
            self.assertEqual(plan["next"][state][776:], [*range(777, count), entry], state)

    def test_both_work_loops_exit_on_their_authored_foot_plants(self):
        from daimao.dsh_sheet import timeline

        rows = timeline()["next"]
        # Groove returns to the same stance twice; Working switches feet.
        for start, halfway in ((265, 538), (546, 297)):
            self.assertEqual(rows["working"][start + 31], 265)
            for state in ("idle", "waiting", "thinking", "done", "error"):
                self.assertEqual(rows[state][start + 15], halfway)
                self.assertEqual(rows[state][start + 31], 297)


class StandaloneSheet(unittest.TestCase):
    def test_malformed_manifest_path_cannot_turn_an_album_into_a_standalone_sheet(self):
        from daimao.adapters import dsh
        from tests.fixtures_daimao import dsh_sheet

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dsh_sheet(root)
            manifest = root / "manifest.json"
            manifest.mkdir()
            with self.assertRaisesRegex(ValueError, "manifest.json"):
                dsh._payload(True, root)
            manifest.rmdir()
            manifest.symlink_to("missing")
            with self.assertRaisesRegex(ValueError, "manifest.json"):
                dsh._payload(True, root)

    def test_install_uses_only_the_sheet_for_timing_and_rejects_incomplete_or_extra_frames(self):
        from daimao.adapters import dsh, dsh_sheet

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "dsh-ui/animation.webp"
            path.parent.mkdir()
            for height, count in ((4056, 832), (4524, 920), (4524, 919), (4524, 921)):
                with self.subTest(height=height, count=count):
                    with Image.new("RGBA", (4096, height)) as image:
                        for i in range(count):
                            image.putpixel((i % 32 * 128 + 64, i // 32 * 156 + 78), (1, 2, 3, 255))
                        image.save(path, lossless=True, method=0)
                    if count not in (832, 920):
                        with self.assertRaises(ValueError):
                            dsh_sheet.read(root)
                        continue
                    self.assertEqual(dsh_sheet.read(root), path.read_bytes())
                    client = dsh._payload(True, root)["client.js"].decode()
                    plan, _ = json.JSONDecoder().raw_decode(client.split("const film = ", 1)[1])
                    self.assertEqual(plan["next"]["idle"][776:], [*range(777, count), 0])


class DshSheet(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = album(Path(temp.name))
        self.assertIsNotNone(importlib.util.find_spec("daimao.dsh_sheet"), "missing full-rate export")
        from daimao.dsh_sheet import export

        self.export = export

    def test_export_current_sheet_and_refuse_an_old_sheet_beside_a_new_album(self):
        from daimao import dsh_sheet

        old = self.export(self.root)
        current = album(self.root / "new", current=True)
        new = current / "dsh-ui/animation.webp"
        new.parent.mkdir()
        new.write_bytes(old.read_bytes())
        with self.assertRaisesRegex(ValueError, "manifest.json"):
            dsh_sheet.read(current)
        self.assertEqual(self.export(current), new)
        with Image.open(new) as sheet:
            self.assertEqual(sheet.size, (4096, 4524))
            self.assertEqual(sheet.getchannel("A").getpixel((3008, 4446)), 255)
            self.assertIsNone(sheet.crop((3072, 4368, 4096, 4524)).getbbox())
        self.assertEqual(dsh_sheet.read(current), new.read_bytes())
        self.assertEqual(dsh_sheet.read_versioned(current)[1], "0.6")
        from daimao.release import CURRENT_MANIFEST

        (current / "manifest.json").write_bytes(CURRENT_MANIFEST.with_name("v0.5.json").read_bytes())
        self.assertEqual(dsh_sheet.read_versioned(current)[1], "0.5")
        (current / "manifest.json").unlink()
        self.assertEqual(dsh_sheet.read_versioned(current)[1], "0.5")

    def test_keep_original_order_all_the_way_through_the_last_tile(self):
        # A constant camera crop must preserve the jump and all transition frames.
        manifest = json.loads((self.root / "manifest.json").read_text())
        tail = next(c["frames"] for c in manifest["clips"] if c["name"] == "FoxtailIdle")
        height = {56: 4056, 144: 4524}[tail]
        names = (
            ("Idle", 150), ("ThinkingIn", 18), ("Thinking", 75), ("ThinkingOut", 14),
            ("WorkIn", 8), ("Working", 32), ("WorkOut", 8), ("WaitingIn", 15),
            ("Waiting", 75), ("WaitingOut", 13), ("Done", 60), ("Error", 70),
            ("WorkLand", 8), ("Groove", 32), ("Listen", 54), ("Rub", 66), ("Peekaboo", 78),
            ("FoxtailIdle", tail),
        )
        colors = []
        for track, (clip, count) in enumerate(names):
            for n in range(1, count + 1):
                path = self.root / "frames" / clip / f"{n:04}.png"
                path.unlink()
                image = Image.new("RGBA", (768, 768))
                colors.append((track + 1, n, 153, 255))
                image.paste(colors[-1], (115, 64, 615, 594 if clip == "Done" else 712))
                image.save(path, compress_level=1)
        result = self.export(self.root)
        self.assertEqual(result, self.root / "dsh-ui/animation.webp")
        with Image.open(result) as sheet:
            self.assertEqual((sheet.size, sheet.mode, getattr(sheet, "n_frames", None)), ((4096, height), "RGBA", 1))
            for i, color in enumerate(colors):
                x, y = (i % 32) * 128, (i // 32) * 156
                self.assertEqual(sheet.getpixel((x + 64, y + 78)), color, i)
                pixel = sheet.getpixel((x + 64, y + 140))
                assert isinstance(pixel, tuple)
                self.assertEqual(pixel[3] == 0, 408 <= i < 468)

    def test_changed_framing_is_detected_before_replacing_a_good_sheet(self):
        previous = self.root / "dsh-ui/animation.webp"
        previous.parent.mkdir()
        previous.write_bytes(b"known-good")
        frame = self.root / "frames/Idle/0001.png"
        image = Image.new("RGBA", (768, 768))
        image.paste((127, 55, 45, 255), (80, 50, 425, 710))
        image.save(frame)
        with self.assertRaisesRegex(ValueError, "Idle"):
            self.export(self.root)
        self.assertEqual(previous.read_bytes(), b"known-good")
