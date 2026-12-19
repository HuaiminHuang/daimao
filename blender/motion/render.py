"""Render complete actions or just the source frames needed for the Codex atlas."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import bpy


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(clip, folder, numbers, master):
    name = clip["name"]
    action = bpy.data.actions[name]
    assert (clip["frames"], clip["kind"]) == (action["frames"], action["kind"])
    scene = bpy.context.scene
    ad = scene.objects["Daimao"].animation_data
    ad.action = action
    ad.action_slot = action.slots[0]
    folder.mkdir(parents=True, exist_ok=True)
    record = folder / "hashes.json"
    try:
        state = json.loads(record.read_text())
        if state["master"] != master or not isinstance(state["frames"], dict):
            raise ValueError("changed master")
    except (OSError, KeyError, TypeError, ValueError):
        state = {"master": master, "frames": {}}
    hashes = state["frames"]
    start = time.monotonic()
    reused = 0
    for i in numbers:
        path = folder / f"{i:04d}.png"
        if path.is_file() and hashes.get(path.name) == digest(path):
            reused += 1
            continue
        scene.frame_set(i)
        temp = path.with_suffix(".partial.png")
        scene.render.filepath = str(temp)
        bpy.ops.render.render(write_still=True)
        data = temp.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[25] == 6 and data[-8:-4] == b"IEND", path
        temp.replace(path)
        hashes[path.name] = hashlib.sha256(data).hexdigest()
        temp = record.with_suffix(".partial.json")
        temp.write_text(json.dumps(state, sort_keys=True, indent=2) + "\n")
        temp.replace(record)
    print(f"PASS {name}: {len(numbers)} frames ({reused} reused), {time.monotonic() - start:.1f}s", flush=True)


def main():
    assert bpy.app.background and bpy.data.filepath
    base = Path(bpy.data.filepath).resolve()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=base.parent / "frames")
    parser.add_argument("--takes", nargs="+")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--codex", action="store_true", help="only render unique Codex atlas source frames")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    if args.codex and (args.takes or args.limit is not None):
        parser.error("--codex selects its own takes and frame numbers")
    scene = bpy.context.scene
    settings = scene.render
    assert settings.film_transparent and settings.image_settings.color_mode == "RGBA"
    assert settings.image_settings.file_format == "PNG"
    assert (settings.resolution_x, settings.resolution_y, settings.resolution_percentage) == (768, 768, 100)
    assert scene.camera.name == "Portrait"
    manifest = json.loads((base.parent / "manifest.json").read_text())
    assert manifest["fps"] == settings.fps / settings.fps_base == 30
    clips = {c["name"]: c for c in manifest["clips"]}
    selected = args.takes or list(clips)
    if set(selected) - clips.keys() or (args.limit is not None and args.limit <= 0):
        parser.error("invalid action name or frame limit")
    if args.codex:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from codex_sheet import render_plan

        plan = render_plan(manifest)
    else:
        plan = {name: range(1, min(clips[name]["frames"], args.limit or clips[name]["frames"]) + 1)
                for name in selected}
    master = digest(base)
    for name, numbers in plan.items():
        render(clips[name], args.output.resolve() / name, numbers, master)


main()
