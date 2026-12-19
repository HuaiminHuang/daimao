"""DSH needs the complete task clips, including every bridge and eyelid pose."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from fixtures_daimao import album
from PIL import Image


class TransitionTest(unittest.TestCase):
    def test_every_tile_can_reach_each_task_without_stalling_or_leaving_the_sheet(self):
        from daimao.dsh_sheet import timeline

        plan = timeline()
        targets = {"idle": 0, "thinking": 168, "working": 265, "waiting": 320, "done": 408, "error": 468}
        self.assertEqual(set(plan["next"]), set(targets))
        for state, first in targets.items():
            row = plan["next"][state]
            self.assertEqual(len(row), 832)
            self.assertTrue(all(0 <= tile < 832 for tile in row))
            for start in range(832):
                current = start
                for _ in range(151):  # The longest full loop spans 150 frames.
                    if current == first:
                        break
                    current = row[current]
                else:
                    self.fail(f"unreachable {state} from {start}")

    def test_foxtail_idle_finishes_once_before_each_task(self):
        from daimao.dsh_sheet import timeline

        plan = timeline()
        self.assertNotIn("Foxtail", plan["offsets"])
        self.assertEqual(plan["offsets"].get("FoxtailIdle"), 776)
        for state, entry in dict(idle=0, thinking=150, working=257, waiting=305, done=408, error=468).items():
            self.assertEqual(plan["next"][state][776:], [*range(777, 832), entry], state)

    def test_both_work_loops_exit_on_their_authored_foot_plants(self):
        from daimao.dsh_sheet import timeline

        rows = timeline()["next"]
        # Groove returns to the same stance twice; Working switches feet.
        for start, halfway in ((265, 538), (546, 297)):
            self.assertEqual(rows["working"][start + 31], 265)
            for state in ("idle", "waiting", "thinking", "done", "error"):
                self.assertEqual(rows[state][start + 15], halfway)
                self.assertEqual(rows[state][start + 31], 297)


class DshSheet(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = album(Path(temp.name))
        self.assertIsNotNone(importlib.util.find_spec("daimao.dsh_sheet"), "missing full-rate export")
        from daimao.dsh_sheet import export

        self.export = export

    def test_keep_original_order_all_the_way_through_the_last_tile(self):
        # A constant camera crop must preserve the jump and all transition frames.
        names = (
            ("Idle", 150), ("ThinkingIn", 18), ("Thinking", 75), ("ThinkingOut", 14),
            ("WorkIn", 8), ("Working", 32), ("WorkOut", 8), ("WaitingIn", 15),
            ("Waiting", 75), ("WaitingOut", 13), ("Done", 60), ("Error", 70),
            ("WorkLand", 8), ("Groove", 32), ("Listen", 54), ("Rub", 66), ("Peekaboo", 78),
            ("FoxtailIdle", 56),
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
            self.assertEqual((sheet.size, sheet.mode, sheet.n_frames), ((4096, 4056), "RGBA", 1))
            for i, color in enumerate(colors):
                x, y = (i % 32) * 128, (i // 32) * 156
                self.assertEqual(sheet.getpixel((x + 64, y + 78)), color, i)
                self.assertEqual(sheet.getpixel((x + 64, y + 140))[3] == 0, 408 <= i < 468)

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
