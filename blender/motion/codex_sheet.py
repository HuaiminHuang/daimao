"""Export the nine-row Codex CLI atlas or the desktop Mini V3 atlas."""

import argparse
import json
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# model.rs: with_default_animations, idle_animation. Numbers here are PNG
# numbers (motion time f + 1). Each row's final pose has a longer exposure.
WALK = (3, 6, 8, 11, 13, 16, 18, 1)
ROWS = (
    # state, source, original length, samples
    # Even the shortest idle exposure is 660 ms: avoid a sustained blink.
    ("idle", "Idle", 150, (1, 31, 56, 72, 96, 126)),
    ("running-right", "SideRun", 20, WALK),
    ("running-left", "SideRun", 20, WALK),
    ("waving", "Wave", 55, (17, 24, 30, 45)),
    ("jumping", "Done", 60, (10, 17, 22, 31, 49)),
    # Rock between the droop and the upward glance; never replay the shock.
    ("failed", "Error", 70, (26, 31, 35, 39, 42, 39, 35, 31)),
    ("waiting", "Waiting", 75, (7, 19, 30, 39, 47, 60)),
    # Both walking cycles finish on a planted pose, then wrap to the lift.
    ("running", "Working", 32, (6, 10, 17, 22, 26, 1)),
    ("review", "Thinking", 75, (1, 22, 36, 45, 59, 70)),
)


# Mini V3 uses four beats per state, eight per half-circle of gazes.
# Headings start at twelve o'clock and increase clockwise.
MINI_ROWS = (
    ("Idle", (1, 31, 72, 96)),
    ("Run90", (1, 2, 3, 4)),
    ("Run270", (1, 2, 3, 4)),
    ("Wave", (17, 24, 30, 45)),
    ("Done", (10, 22, 31, 49)),
    ("Error", (26, 35, 42, 35)),
    ("Waiting", (7, 30, 39, 60)),
    ("Working", (10, 17, 26, 1)),
    ("Thinking", (1, 22, 45, 59)),
    ("Look", range(1, 9)),
    ("Look", range(9, 17)),
    *((f"Run{angle}", (1, 2, 3, 4)) for angle in (0, 180, 45, 315, 135, 225)),
)


def render_plan(manifest):
    """Unique source frames for Blender; no Pillow or desktop deps in Blender."""
    if manifest["fps"] != 30:
        raise ValueError("This sampling plan requires 30 fps")
    lengths = {clip["name"]: clip["frames"] for clip in manifest["clips"]}
    needed = {}
    for _, name, length, numbers in ROWS:
        if lengths.get(name) != length:
            raise ValueError(f"Expected {name} with {length} frames; check sampling plan")
        needed.setdefault(name, set()).update(numbers)
    return {name: sorted(numbers) for name, numbers in needed.items()}


def _tile(frame):
    """Reduce the portrait without sharpening the silhouette that Mini magnifies."""
    from PIL import Image, ImageFilter

    size = (192, 192)
    detail = frame.resize(size, Image.Resampling.LANCZOS)
    # The desktop host uses pixelated scaling. Soften only the cutout, by
    # 0.6 atlas pixels. Premultiplication keeps hidden RGB out of the fur.
    border = frame.convert("RGBa").filter(ImageFilter.GaussianBlur(2.4))
    border = border.resize(size, Image.Resampling.BOX).convert("RGBA")
    alpha = border.getchannel("A")
    border.paste(detail, mask=alpha.point([0] * 255 + [255]))
    border.putalpha(alpha)
    return border


def export(root, *, mini=False):
    from PIL import Image, ImageOps

    from daimao.contracts.codex import MANIFEST, MINI_MANIFEST
    from daimao.release import parse_album

    path = root / "manifest.json"
    text = path.read_text(encoding="utf8")
    try:
        parse_album(text, for_export=True)
        render_plan(json.loads(text))
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc

    manifest = MINI_MANIFEST if mini else MANIFEST
    rows = MINI_ROWS if mini else [(name, numbers) for _, name, _, numbers in ROWS]
    sheet = Image.new("RGBA", (192 * 8, 208 * len(rows)))
    for row, (name, numbers) in enumerate(rows):
        folder = "mini-poses" if mini and (name == "Look" or name.startswith("Run")) else "frames"
        for col, number in enumerate(numbers):
            path = root / folder / name / f"{number:04d}.png"
            with Image.open(path) as frame:
                if frame.format != "PNG" or frame.size != (768, 768) or frame.mode != "RGBA":
                    raise ValueError(f"{path}: expected 768x768 RGBA PNG")
                if frame.getchannel("A").getbbox() is None:
                    raise ValueError(f"{path}: empty frame")
                # Keep the full camera gate, including sway and airborne feet.
                tile = _tile(frame)
            if not mini and ROWS[row][0] == "running-right":
                tile = ImageOps.mirror(tile)
            sheet.paste(tile, (192 * col, 208 * row + 8))

    out = root / "codex" / manifest["id"]
    out.mkdir(parents=True, exist_ok=True)
    # Desktop's validator requires zero RGB at zero alpha, even in a WebP.
    sheet.paste((0, 0, 0, 0), mask=sheet.getchannel("A").point([255] + [0] * 255))
    sheet.save(out / manifest["spritesheetPath"], lossless=True, exact=True)
    (out / "pet.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mini", action="store_true", help="desktop V3 with 16 gazes and eight run directions")
    from daimao.release import LOCAL_ROOT

    root = Path(os.getenv("DAIMAO_ASSETS") or LOCAL_ROOT)
    print(export(root, mini=parser.parse_args().mini))
