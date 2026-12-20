"""Check evaluated prop visibility, profile poses and handoffs on the saved file."""

from math import degrees

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

s = bpy.context.scene
rig = s.objects["Daimao"]
ad = rig.animation_data
assert {"Shades", "Glint", "Score", "Beater.L", "Beater.R", "Drum", "Gong", "Confetti",
         "Butterfly", "Wing.L", "Wing.R", "Reed", "Plume", "PlumeTip"} <= set(
    rig.data.bones.keys()
), "Missing accessory controls"


def play(name, f):
    ad.action = bpy.data.actions[name]
    ad.action_slot = ad.action.slots[0]
    s.frame_set(int(f) + 1, subframe=f % 1)


def visible(n):
    o = s.objects[n]
    return not o.hide_render and not o.hide_viewport


def check(eyewear, glint, sign):
    for name, value in [("Lens.L", eyewear), ("Flash", glint), ("Score disc", sign)]:
        assert visible(name) == value, (ad.action.name, s.frame_current, name)


play("Lean", 0)
check(False, False, False)
play("SideRun", 18)
assert abs(degrees(rig.pose.bones["Root"].rotation_euler.y) + 46) < .01
assert s.objects["Foot.L"].matrix_world.translation.z > 0.41
play("SideLook", 29)
assert abs(degrees(rig.pose.bones["Root"].rotation_euler.y) + 46) < .01
play("Shades", 28)
check(True, False, False)
play("Shades", 36)
check(True, True, False)
for side in "LR":
    lens = s.objects["Lens." + side]
    eye = s.objects["Pupil." + side]
    local = s.objects["Hood"].matrix_world.inverted()
    assert (local @ lens.matrix_world.translation).y < (local @ eye.matrix_world.translation).y - 0.035
play("Ten", 29)
check(False, False, True)
offset = s.objects["Score disc"].matrix_world.translation - s.objects["Paw.R"].matrix_world.translation
assert 0.55 < offset.length < 0.95, offset
for f, side in [(21, "R"), (30, "L"), (77.5, "R"), (77.5, "L")]:
    play("Drum", f)
    assert visible("Shell") and visible("Mallet." + side)
    top = s.objects["Skin"].matrix_world.translation
    tip = s.objects["Mallet." + side].matrix_world.translation
    assert 0.068 < tip.z - top.z < 0.101, (f, side, top, tip)
    assert (tip - top).xy.length < 0.45
play("Gong", 30)
assert visible("Bronze") and visible("Mallet.L") and not visible("Shell")
assert (
    s.objects["Mallet.L"].matrix_world.translation - s.objects["Boss"].matrix_world.translation
).length < 0.23
play("Clear", 47)
assert visible("Star.0")
play("Idle", 0)
check(False, False, False)
assert not any(visible(n) for n in ["Shell", "Bronze", "Star.0", "Mallet.L", "Mallet.R"])
assert {"Snapshot", "Shutter"} <= set(rig.data.bones.keys()), "Photo frame controls"
assert not visible("Print") and not visible("Slide")
play("Photo", 21)
assert visible("Print") and visible("Slide")
play("Photo", 70)
assert visible("Print") and not visible("Slide") and visible("Star.0")
frame = s.objects["Print"]
surface = BVHTree.FromObject(frame, bpy.context.evaluated_depsgraph_get())
for f in range(20, 98):
    play("Photo", f)
    for side in "LR":
        paw = s.objects["Paw." + side].matrix_world.translation
        if visible("Slide"):
            slide = s.objects["Slide"]
            local = slide.matrix_world.inverted() @ paw
            assert local.y > 0.294, (f, side, "paw through blue panel", local.y)
        gap = surface.find_nearest(frame.matrix_world.inverted() @ paw)[-1]
        assert gap > 0.237, (f, side, "paw through lower rim", gap)
        if 63 <= f <= 85:
            assert gap < 0.30, (f, side, "paw detached", gap)
cam = s.camera.matrix_world.inverted()


def screen(name):
    return (cam @ s.objects[name].matrix_world.translation).xy


def distance(a, b):
    return (screen(a) - screen(b)).length


for side in "LR":
    # A profile step should still be legible on a 180 px desktop.
    extents = []
    for f in range(10):
        play("SideRun", f + (10 if side == "R" else 0))
        cam = s.camera.matrix_world.inverted()
        extents.append(abs(screen("Foot.L").x - screen("Foot.R").x))
    assert max(extents) > 0.21, (side, max(extents))
play("Idle", 0)
cam = s.camera.matrix_world.inverted()
for f in range(13, 86):
    play("Drum", f)
    for side in "LR":
        mallet = "Mallet." + side
        assert min(distance(mallet, x) for x in ("Mouth", "Pupil.L", "Pupil.R")) > 0.16, (
            f,
            side,
            "obscures face",
        )
    assert distance("Mallet.L", "Mallet.R") > 0.166, (f, "mallets overlap")
for f in (0, 150):
    play("Flutter", f)
    assert not any(visible(n) for n in ("Thorax", "Forewing.L", "Forewing.R"))
for f in range(53, 77):
    play("Flutter", f)
    assert all(visible(n) for n in ("Thorax", "Forewing.L", "Forewing.R"))
    root = rig.matrix_world @ rig.pose.bones["Butterfly"].head
    delta = root - s.objects["Paw.R"].matrix_world.translation
    assert delta.xy.length < 1e-4 and 0.36 < delta.z < 0.405, (f, "perch slipped", delta)
play("Peekaboo", 18)
for side in "LR":
    assert distance("Paw." + side, "Pupil." + side) < 0.22, side
play("Peekaboo", 32)
assert distance("Paw.R", "Pupil.R") > 0.43
assert distance("Paw.L", "Pupil.L") < 0.22
for f in range(0, 70):
    play("Error", f)
    for side in "LR":
        assert screen("Pupil." + side).y - screen("Paw." + side).y > 0.5, (f, "face covered", side)

# The grass bends at its own joints while the grip stays centered on a rigid ball.
assert rig.pose.bones["Reed"].parent.name == "Paw.L"
assert rig.pose.bones["Plume"].parent.name == "Reed"
assert rig.pose.bones["PlumeTip"].parent.name == "Plume"
dg = bpy.context.evaluated_depsgraph_get()
surfaces = {}
for part in ("Hood", "Face", "Jacket", "Belly", "Paw.R"):
    obj = s.objects[part]
    bounds = np.array(obj.bound_box)
    surfaces[part] = (BVHTree.FromObject(obj, dg), bounds.min(axis=0)-.025, bounds.max(axis=0)+.025)


def check_grass(part):
    # Check the fully deformed vertices, including the growing and shrinking
    # tip. Most frames never reach the padded bounding box of any surface.
    obj = s.objects[part].evaluated_get(dg)
    vertices = np.empty((len(obj.data.vertices), 3), dtype=np.float32)
    obj.data.vertices.foreach_get("co", vertices.ravel())
    for body, (tree, low, high) in surfaces.items():
        mat = np.array(s.objects[body].matrix_world.inverted() @ obj.matrix_world)
        local = vertices @ mat[:3, :3].T + mat[:3, 3]
        for point in local[np.all((local >= low) & (local <= high), axis=1)]:
            v = Vector(point)
            q, normal, _, distance = tree.find_nearest(v)
            assert (v-q).dot(normal) > 0 and distance > .012, (ad.action.name, s.frame_current, part, body)


for name, end in (("Foxtail", 300), ("FoxtailIdle", 144)):
    for f in (0, end):
        play(name, f)
        assert not any(visible(n) for n in ("Stem", "Seed head", "Awns"))
    tip_path = []
    for tick in range(0, 2 * end + 1):
        play(name, tick / 2)
        if not visible("Stem"):
            continue
        assert visible("Seed head") and visible("Awns")
        for part in ("Stem", "Blade.L", "Blade.R", "Seed head", "Awns"):
            check_grass(part)
        grip = rig.matrix_world @ rig.pose.bones["Reed"].head
        assert (grip - s.objects["Paw.L"].matrix_world.translation).length < 1e-4, (name, tick, "slip")
        tip = cam @ rig.matrix_world @ rig.pose.bones["PlumeTip"].tail
        if tip_path:
            assert (tip - tip_path[-1]).length < .46, (name, tick, "grass jump")
        tip_path.append(tip)
    assert len(tip_path) > end
    if name == "Foxtail":
        for axis, extent in ((0, 1.5), (1, 1.0), (2, .75)):
            values = [p[axis] for p in tip_path]
            assert max(values) - min(values) > extent, (axis, max(values), min(values))

# A nearest point can jump from the face to the underside of the hood
# without either pose intersecting. Scrub the fast passes at 60 Hz.
for name, start, end, side in (
    ("Peekaboo", 0, 78, "R"), ("Peekaboo", 0, 78, "L"), ("Rub", 8, 15, "L"),
    ("Rub", 44, 52, "L"), ("Groove", 0, 32, "R"), ("Groove", 0, 32, "L"),
    ("Shades", 0, 75, "L"), ("Dance", 3, 12, "R"), ("Foxtail", 0, 300, "L"),
):
    prev = velocity = None
    for i in range(2 * start, 2 * end + 1):
        play(name, i / 2)
        point = s.objects["Paw." + side].matrix_world.translation.copy()
        if prev is not None:
            step = point - prev
            assert step.length < 0.208, (name, i / 2, side, "paw pop", step.length)
            if velocity is not None:
                assert (step - velocity).length < 0.078, (name, i / 2, side, "paw kink", step - velocity)
            velocity = step
        prev = point
print("PASS: profile movement, prop drivers, grip, peek, butterfly perch, grass and resets")
