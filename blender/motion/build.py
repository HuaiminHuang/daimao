"""Build a new motion master only from V0.2. Key slots are rig-owned in Blender 5.2."""

import json
import os
import sys
from math import pi, sin, tau
from pathlib import Path

import bpy
from bpy_extras.anim_utils import action_ensure_channelbag_for_slot

source = Path(__file__).resolve().parent
out = Path(os.getenv("DAIMAO_ASSETS") or source.parent / "local/v0.4/candidate").resolve()
sys.path.insert(0, str(source))
import ears
import portrait
from binding import install, pose, rig, s
from score import CLIPS, FPS, ORDER, SUBSTEPS, manifest

assert bpy.app.background and Path(bpy.data.filepath).name == "Daimao-v0.2.blend"
assert rig.animation_data.action is None and not rig.animation_data.nla_tracks
assert s.render.fps / s.render.fps_base == 24
s.render.fps = FPS
s.render.fps_base = 1.0
if any(
    (out / path).exists() for path in ("Daimao-v0.4.blend", "frames", "Candidate.blend", "Probe.blend", "manifest.json")
):
    raise FileExistsError(f"Choose a fresh DAIMAO_ASSETS folder for the candidate: {out}")
out.mkdir(parents=True, exist_ok=True)
probe = os.getenv("PROBE")
install()
neutral = pose({})
ad = rig.animation_data


def channel(bone, key):
    b = rig.pose.bones[bone]
    if key in ("Fold", "Pout", "Park", "LowerLid", "CloseLid", *portrait.CHANNELS):
        return b.path_from_id() + f'["{key}"]'
    return b.path_from_id(key)


def write_curves(action, samples, steps=1):
    ad.action = action
    if not action.slots:
        action.slots.new(rig.id_type, rig.name)
    ad.action_slot = action.slots[0]
    bag = action_ensure_channelbag_for_slot(action, ad.action_slot)
    for (bone, path), values in neutral.items():
        data_path = channel(bone, path)
        for axis, value in enumerate(values):
            # The four V0.2 poses need defaults on all the newly added bones.
            if not samples and (curve := bag.fcurves.find(data_path, index=axis)):
                if action.name == "Lean":
                    curve.keyframe_points[0].co.y = value
                    curve.update()
                continue
            curve = bag.fcurves.ensure(data_path, index=axis, group_name=bone)
            pts = curve.keyframe_points
            series = [x[bone, path][axis] for x in samples] if samples else [value]
            if bone == "Root" and path == "rotation_euler" and axis == 1:
                # A full spin ends at -2π. Preserve that winding into the
                # next clip so scrubbing the last half-frame never spins back.
                for i in range(1, len(series)):
                    series[i] += tau * round((series[i - 1] - series[i]) / tau)
            # Preserve exact sampled timing, collapse constant stretches.
            last = len(series) - 1
            keys = [
                (i / steps + 1, x)
                for i, x in enumerate(series)
                if i == 0 or i == last or abs(x - series[i - 1]) > 1e-7 or abs(x - series[i + 1]) > 1e-7
            ]
            pts.add(len(keys))
            pts.foreach_set("co", [v for pair in keys for v in pair])
            for k in pts:
                k.interpolation = "LINEAR"
            curve.update()
    return action


for a in list(bpy.data.actions):
    write_curves(a, [])
ad.action = None


def create(name, kind, samples, steps=SUBSTEPS):
    a = bpy.data.actions.new(name)
    a.use_fake_user = True
    a.asset_mark()
    a["kind"] = kind
    frames, tail = divmod(len(samples) - 1, steps)
    assert tail == 0
    a["frames"] = frames
    a["samples_per_frame"] = steps
    a.asset_data.description = f"Daimao · {kind} · {frames} frames · {FPS} fps · {steps * FPS} Hz keys"
    write_curves(a, samples, steps)
    a.use_frame_range = True
    a.frame_start = 1
    a.frame_end = frames + 1
    a.use_cyclic = kind in ("loop", "hold", "reel")
    ad.action = None
    return a


def set_stage(a):
    ad.action = a
    ad.action_slot = a.slots[0]
    s.frame_start = 1
    s.frame_end = a["frames"]
    s.frame_set(1)
    s.camera = s.objects["Portrait"]
    s.cycles.samples = 48
    s.cycles.use_animated_seed = False
    s.render.resolution_x = s.render.resolution_y = 768
    s.render.resolution_percentage = 100
    s.render.filepath = "//renders/showcase_"
    s.name = "Daimao • Motion"
    rig.select_set(False)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_camera_zoom = 7
    bpy.context.view_layer.update()


if probe:

    def test(f):
        t = sin(pi * ((f - 1) % 12 + 1) / 24) ** 2 if f else 0.0
        if f <= 12:
            return pose(dict(mouth=t, lookX=t, tie=15 * t, stepR=0.14 * t, foldL=0.6 * t))
        if f <= 24:
            return pose(
                dict(
                    mouth=1 - t,
                    lookX=1 - t,
                    tie=15 * (1 - t),
                    stepR=0.14 * (1 - t),
                    foldL=0.6 * (1 - t),
                    blink=t,
                    mood=-t,
                )
            )
        return pose(dict(blink=1 - t, mood=t - 1))

    set_stage(create("Probe", "once", [test(f) for f in range(37)], steps=1))
    path = str(out / "Probe.blend")
else:
    library = {}
    for name in dict.fromkeys(ORDER):
        n, kind, fn = CLIPS[name]
        rows = [pose(fn(i / SUBSTEPS)) for i in range(n * SUBSTEPS + 1)]
        ears.spring(rows, kind, FPS * SUBSTEPS, bisect=name in ("Working", "Groove", "Drag"))
        library[name] = rows
        create(name, kind, rows)
    reel = []
    for name in ORDER:
        s.timeline_markers.new(name, frame=len(reel) // SUBSTEPS + 1)
        reel.extend(library[name][:-1])
    reel.append(neutral)
    set_stage(create("Showcase", "reel", reel))
    path = str(out / "Candidate.blend")
    (out / "manifest.json").write_text(json.dumps(manifest(), indent=2) + "\n")
    print(
        "Clips:", len(CLIPS), "unique frames:", sum(v[0] for v in CLIPS.values()), "showcase:", s.frame_end
    )
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
