"""Tiny synthetic album, using the same frame numbers and canvas as Blender."""

import json
import os
from pathlib import Path

from PIL import Image, ImageDraw

# Independent fixture: frame indices are one-based on disk.
LENGTHS = {
    "Idle": 150,
    "Look": 78,
    "ThinkingIn": 18,
    "Thinking": 75,
    "ThinkingOut": 14,
    "WorkIn": 8,
    "Working": 32,
    "WorkOut": 8,
    "WaitingIn": 15,
    "Waiting": 75,
    "WaitingOut": 13,
    "Done": 60,
    "SideIn": 30,
    "SideRun": 30,
    "SideLook": 65,
    "SideOut": 35,
    "Shades": 75,
    "Walk": 30,
    "Wave": 55,
    "Caught": 55,
    "Pet": 48,
    "DragIn": 19,
    "Drag": 40,
    "DragOut": 33,
    "Error": 70,
    "Gong": 78,
    "Drum": 100,
    "Ten": 75,
    "Clear": 90,
    "Photo": 120,
    "SleepIn": 105,
    "Sleep": 105,
    "SleepOut": 85,
    "Bow": 83,
    "Listen": 54,
    "Rub": 66,
    "Peekaboo": 78,
    "Dance": 120,
    "FoxtailIdle": 56,
    "Foxtail": 150,
    "Flutter": 150,
    "Groove": 32,
    "WorkLand": 8,
}


def dsh_sheet(root: Path, missing=-1):
    path = root / "dsh-ui/animation.webp"
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGBA", (4096, 4056))
    for i in range(832):
        if i != missing:
            x, y = i % 32 * 128 + 12, i // 32 * 156 + 10
            image.paste((45, i % 251, 180, 255), (x, y, x + 104, y + 136))
    image.save(path, lossless=True, method=0)
    return path


def atlas(root: Path):
    directory = root / "codex/daimao"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "pet.json").write_text(json.dumps({
        "id": "daimao", "displayName": "呆猫", "spritesheetPath": "spritesheet.webp",
    }))
    image = Image.new("RGBA", (1536, 1872))
    for row, count in enumerate((6, 8, 8, 4, 5, 8, 6, 6, 6)):
        for col in range(count):
            x, y = col * 192 + 48, row * 208 + 40
            image.paste((55, 60 + col * 12, 180 + row, 255), (x, y, x + 96, y + 140))
    path = directory / "spritesheet.webp"
    image.save(path, lossless=True)
    return path


def album(root: Path, *, current=False, manifest=None):
    root.mkdir(parents=True, exist_ok=True)
    entries = []
    data = {"fps": 30, "clips": entries}
    lengths = LENGTHS
    if current or manifest:
        from daimao.release import CURRENT_MANIFEST

        data = json.loads((manifest or CURRENT_MANIFEST).read_bytes())
        lengths = {row["name"]: row["frames"] for row in data["clips"]}
    for i, (clip, count) in enumerate(lengths.items()):
        entries.append({"name": clip, "frames": count})
        folder = root / "frames" / clip
        folder.mkdir(parents=True)
        image = Image.new("RGBA", (768, 768))
        draw = ImageDraw.Draw(image)
        draw.ellipse((200, 160, 567, 699), (80, 70, 140 + (i * 3) % 116, 255))
        draw.rectangle((220, 380, 280, 460), (0, 0, 0, 0))
        first = folder / "0001.png"
        image.save(first)
        for n in range(2, count + 1):
            os.link(first, folder / f"{n:04}.png")
    (root / "manifest.json").write_text(json.dumps(data))
    return root
