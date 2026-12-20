"""Measure framing, eye visibility and catches on the baked camera comparison."""

import json
from pathlib import Path

import bpy
import numpy as np

scene = bpy.context.scene
rig = scene.objects["Daimao"]
camera = scene.camera
dg = bpy.context.evaluated_depsgraph_get()
root = Path(bpy.data.filepath).parent
spec = json.loads((root / "manifest.json").read_text())
assert spec["version"] in ("study", "0.6") and rig.animation_data.action.name == "Showcase"
assert scene.render.resolution_x == scene.render.resolution_y == 768
for obj in scene.objects:
    if obj.type == "CURVES":
        obj.hide_viewport = True


def joint(name):
    return rig.matrix_world @ rig.pose.bones[name].head


def project(name):
    obj = scene.objects[name].evaluated_get(dg)
    xyz = np.empty((len(obj.data.vertices), 3), dtype=np.float32)
    obj.data.vertices.foreach_get("co", xyz.ravel())
    m = np.array(camera.matrix_world.inverted() @ obj.matrix_world)
    p = xyz @ m[:3, :3].T + m[:3, 3]
    assert (-p[:, 2]).min() > camera.data.clip_start, (name, scene.frame_current)
    if camera.data.type == "PERSP":
        xy = -p[:, :2]/p[:, 2:] * camera.data.lens/camera.data.sensor_width
    else:
        xy = p[:, :2]/camera.data.ortho_scale
    return 768*(.5 + xy*[1, -1])


# A separating line between silhouettes protects the entire eye even in
# profile, where the projected rim is much narrower than in a frontal view.
theta = np.arange(48)*np.pi/48
axes = np.vstack([np.cos(theta), np.sin(theta)])


def eye_gap(bounds, eye):
    a = bounds @ axes
    b = project("Ring."+eye) @ axes
    return max((a.min(axis=0)-b.max(axis=0)).max(), (b.min(axis=0)-a.max(axis=0)).max())


def check_ball(name, f, ball):
    catch = 96 if name == "Toss" else 122
    if not 22 <= f <= catch+40:
        return
    if name == "Fumble" and f == 102:
        assert abs(joint("Ball").z-.246) < .001
    for side in "LR":
        space = eye_gap(ball, side)
        assert space > 5, (name, "eye", side, f, space)
        gap = (joint("Ball")-joint("Paw."+side)).length - .522
        assert gap > -.014, (name, f, side, gap)
        if f <= 56 or f >= catch:
            assert gap < .005, (name, f, side, gap)


parts = ("Ear.L", "Ear.R", "Foot.L", "Foot.R", "Paw.L", "Paw.R", "Hood", "Jacket", "Tie")
start = 1
review = {"Boxer", "SideIn", "SideRun", "SideLook", "SideOut", "Toss", "Fumble"}
assert review <= set(spec["sequence"])
for name in spec["sequence"]:
    count = bpy.data.actions[name]["frames"]
    if name not in review:
        start += count
        continue
    margin = (384, "", 0)
    for tick in range(2*count):
        scene.frame_set(start + tick//2, subframe=(tick % 2)/2)
        visible = {part: project(part) for part in parts}
        if name == "Boxer":
            # Relative to the jacket, keep early jabs below the chin even
            # when the face turns up. Also bound the visible wind-up arc.
            if tick == 0:
                windup = {}
            for peak, side in ((25, "L"), (35, "R")):
                if peak-5 <= tick/2 <= peak:
                    paw = visible["Paw."+side]
                    center = (paw.min(axis=0)+paw.max(axis=0))/2
                    if tick/2 == peak-5:
                        windup[side] = center
                    travel = np.abs(center-windup[side])
                    assert travel.max() < 55, (name, side, tick/2, "wide swing", travel)
                    if tick/2 == peak:
                        jacket = visible["Jacket"]
                        height = (jacket[:, 1].min()+jacket[:, 1].max())/2 - center[1]
                        assert 15 < height < 60, (name, side, "jab height", height)
            for hand in "LR":
                for eye in "LR":
                    gap = eye_gap(visible["Paw."+hand], eye)
                    assert gap > 0, (name, hand, eye, tick/2, gap)
        if name in ("Toss", "Fumble") and not scene.objects["Ball lining"].hide_render:
            visible["Ball lining"] = project("Ball lining")
            check_ball(name, tick/2, visible["Ball lining"])
        for part, p in visible.items():
            margin = min(margin, (float(min(p.min(), 768-p.max())), part, start+tick/2))
    print(name, "closest edge in pixels, mesh, reel frame", margin, flush=True)
    assert margin[0] > 12, margin
    start += count
assert start == scene.frame_end+1
print("PASS: framing, eye clearance, throws and catches")
