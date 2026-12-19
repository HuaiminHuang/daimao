"""Render the V3 Mini cursor and travel poses from an unmodified motion master."""

import hashlib
import json
import os
import sys
import tempfile
from math import cos, pi, sin
from pathlib import Path


def look(index):
    # Screen space, clockwise from twelve o'clock. Feet stay on Lean's marks.
    angle = index * pi / 8
    x, y = sin(angle), cos(angle)
    return dict(lookX=x, lookY=y, turn=18 * x, nod=-12 * y, tilt=3.5 * x,
                sway=.038 * x, lean=-2 * y, earL=3 * x - y, earR=-3 * x - y,
                upL=3 * y + 2 * x, upR=3 * y - 2 * x)


def run(heading, t):
    from side import side_run

    # Portrait looks in from 28 degrees. Keep the two alternating strides
    # in phase across all eight headings so a change of direction can cut in.
    p = side_run(t)
    p.update(yaw=28 + 180 - heading, turn=p["turn"] - 13, lookX=0)
    return p


def render():
    import bpy
    from mathutils.bvhtree import BVHTree

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import binding
    import portrait

    from daimao.release import CURRENT_MANIFEST

    scene, rig = binding.s, binding.rig
    master = Path(bpy.data.filepath).resolve()
    root = Path(os.getenv("DAIMAO_ASSETS") or master.parent).resolve()
    assert bpy.app.background and scene.camera.name == "Portrait" and scene.render.film_transparent
    assert (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage) == (768, 768, 100)
    assert scene.render.fps == 30 and scene.render.pixel_aspect_x == scene.render.pixel_aspect_y
    assert not scene.sequence_editor or not scene.sequence_editor.strips
    assert (root / "manifest.json").read_bytes() == CURRENT_MANIFEST.read_bytes()
    ad = rig.animation_data
    ad.action = bpy.data.actions["Lean"]
    ad.action_slot = ad.action.slots[0]
    scene.frame_set(1)
    ad.action = None
    dg = bpy.context.evaluated_depsgraph_get()
    for name in ("Hood", "Face", "Jacket"):
        binding.surfaces[name] = BVHTree.FromObject(scene.objects[name], dg)
    prop = scene.camera.data.bl_rna.properties["type"]
    portrait.projection.update({item.identifier: item.value for item in prop.enum_items})
    output = root / "mini-poses"
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Back up the previous poses first: {output}")
    frames = {"Look": [look(n) for n in range(16)]}
    for heading in range(0, 360, 45):
        frames[f"Run{heading}"] = [run(heading, t) for t in (2, 8, 14, 20)]
    hashes = {}
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp) / "mini-poses"
        for name, poses in frames.items():
            (stage / name).mkdir(parents=True)
            for i, pose in enumerate(poses, 1):
                for (bone, key), values in binding.pose(pose).items():
                    b = rig.pose.bones[bone]
                    if key in ("location", "rotation_euler", "scale"):
                        setattr(b, key, values)
                    else:
                        b[key] = values[0]
                bpy.context.view_layer.update()
                path = stage / name / f"{i:04}.png"
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
                hashes[str(path.relative_to(stage))] = hashlib.sha256(path.read_bytes()).hexdigest()
            print(f"PASS {name}: {len(poses)}", flush=True)
        state = dict(master=hashlib.sha256(master.read_bytes()).hexdigest(), frames=hashes)
        (stage / "hashes.json").write_text(json.dumps(state, indent=2) + "\n")
        stage.rename(output)


if __name__ == "__main__":
    render()
