"""Check saved Action assets, cue timing, and grips in a fresh Blender process."""

import json
import sys
from math import degrees
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from repertoire import LENSES

scene = bpy.context.scene
rig = scene.objects["Daimao"]
ad = rig.animation_data
actions = bpy.data.actions
assert "Toss" in actions, "Missing V0.5 stage actions"
assert bpy.app.background and ad.action.name == "Showcase"


def play(name, f):
    if ad.action.name != name:
        ad.action = actions[name]
        ad.action_slot = ad.action.slots[0]
    scene.frame_set(1 + int(f), subframe=f % 1)


def pos(name):
    return scene.objects[name].matrix_world.translation.copy()


def joint(name):
    return rig.matrix_world @ rig.pose.bones[name].head


def gap(bone, obj):
    return (joint(bone) - pos(obj)).length


def project(point):
    p = world_to_camera_view(scene, scene.camera, point)
    return p.xy * scene.render.resolution_x


def check_reveals():
    # The fan and shield can cross the face during the swing. At the stop
    # the audience needs to see the reaction, including the far eye.
    dg = bpy.context.evaluated_depsgraph_get()
    problems = []
    for name, frames in (("FanStrike", (71, 77, 92, 108)), ("Parasol", (80, 124, 128, 171))):
        for f in frames:
            play(name, f)
            assert scene.camera.data.type == "PERSP"
            camera = scene.camera.matrix_world.translation
            for side in "LR":
                ray = pos("Ring." + side) - camera
                hit, _, _, _, obj, _ = scene.ray_cast(dg, camera, ray.normalized(), distance=ray.length)
                if hit and obj.parent_bone.startswith(("Paw.", "Fan.", "Parasol.")):
                    problems.append((name, f, "eye behind prop", side, obj.name))
    for name, frame, minimum in (("Potion", 54, 40), ("DozePeek", 119, 64)):
        play(name, frame)
        separation = (project(pos("Ring.L")) - project(pos("Ring.R"))).length
        if separation <= minimum:
            problems.append((name, frame, "eyes merge in profile", separation))
    assert not problems, problems


def check_sightlines():
    # A forepaw can miss an object in 3D yet hide it from the audience.
    for f in range(8, 40):
        play("Hesitate", f)
        spark, paw = pos("Light"), pos("Paw.L")
        assert (spark - paw).length > .35, ("spark in paw", f)
        assert (project(spark) - project(paw)).length > 66, ("spark hidden by paw", f)
    for name, frames in (("Horn", (49, 73, 123)), ("Potion", (54, 83, 117))):
        for f in frames:
            play(name, f)
            mouth = project(pos("Mouth"))
            separation = min((mouth - project(pos("Paw." + side))).length for side in "LR")
            assert separation > 56, (name, f, "paw over mouth", separation)
            if name == "Potion":
                base = scene.objects["Bottle"].matrix_world @ Vector((0, 0, .72))
                assert (project(base) - mouth).length > 100, (name, f, "bottle end-on")
    for f in (54, 119, 176):
        play("DozePeek", f)
        head = project(pos("Hood"))
        body = project(scene.objects["Belly"].matrix_world @ Vector((0, .11, .53)))
        assert abs(head.x - body.x) > 120, (f, "torso hidden behind head")


def check_projection():
    # At the switch the lens is still on the far rail. Match the old
    # orthographic width there before the dolly-in begins.
    cam = scene.camera
    for name in LENSES:
        n = actions[name]["frames"]
        for start, step in ((0, .5), (n, -.5)):
            play(name, start)
            assert cam.data.type == "ORTHO"
            width = cam.data.ortho_scale
            for i in range(1, 60):
                play(name, start + i*step)
                if cam.data.type == "PERSP":
                    gate = 768 * cam.data.sensor_width / cam.data.lens
                    assert abs(gate-width) < .003, (name, start, "projection pop", gate)
                    break
            else:
                raise AssertionError((name, "no perspective transition"))


def prop_report():
    """Check the moving ends of rigid props, including the handoffs."""
    dg = bpy.context.evaluated_depsgraph_get()
    head = {scene.objects[n]: BVHTree.FromObject(scene.objects[n], dg) for n in ("Face", "Hood")}
    report = {}
    for name, items, start, end in (
        ("Bloom", ("Pitcher", "Rolled rim", "Opening"), 100, 138),
        ("Parasol", ("Handle", "Heel"), 24, 68),
    ):
        play(name, start)
        parts = [scene.objects[n] for n in items]
        clouds = {part: [v.co.copy() for v in part.evaluated_get(dg).data.vertices] for part in parts}
        nearest = (float("inf"),)
        for tick in range(2 * start, 2 * end + 1):
            f = tick / 2
            play(name, f)
            for target, tree in head.items():
                matrix = target.matrix_world
                inv = matrix.inverted()
                for part, points in clouds.items():
                    if part.hide_render:
                        continue
                    transform = inv @ part.matrix_world
                    for point in points:
                        p = transform @ point
                        q, normal, _, _ = tree.find_nearest(p)
                        gap = (matrix @ p - matrix @ q).length
                        if (p - q).dot(normal) < 0:
                            gap = -gap
                        nearest = min(nearest, (gap, f, part.name, target.name))
        report[name] = nearest

    play("Row", 50)
    blades = {scene.objects[n]: BVHTree.FromObject(scene.objects[n], dg)
              for n in ("Willow blade", "Blade inlay")}
    nearest = (float("inf"),)
    for tick in (*range(26, 61), *range(498, 541)):
        f = tick / 2
        play("Row", f)
        paw = pos("Paw.L")
        for blade, tree in blades.items():
            if blade.hide_render:
                continue
            matrix = blade.matrix_world
            q = tree.find_nearest(matrix.inverted() @ paw)[0]
            nearest = min(nearest, ((matrix @ q - paw).length - .276, f, blade.name, "Paw.L"))
    report["Row"] = nearest
    assert all(.005 < gap[0] < 1 for gap in report.values()), ("prop clearance", report)
    return report


def support_report():
    faces = {n: BVHTree.FromObject(scene.objects[n], bpy.context.evaluated_depsgraph_get())
             for n in ("Face", "Hood")}

    def chin_distance(point):
        def gap_to(name, mesh):
            matrix = scene.objects[name].matrix_world
            contact = mesh.find_nearest(matrix.inverted() @ point)[0]
            return (matrix @ contact - point).length
        return min(gap_to(name, mesh) for name, mesh in faces.items())

    planted = {}
    rest, raised = [], []
    for tick in range(68, 472):
        f = tick / 2
        play("DozePeek", f)
        paws = [pos("Paw." + side) for side in "LR"]
        for side, point in zip("LR", paws):
            assert point.z >= .275, (f, side, "floor", point.z)
            if 52 <= f <= 220:
                assert point.z <= .277, (f, side, "floating support", point.z)
                drift = (planted.setdefault(side, point) - point).length
                assert drift < .003, (f, side, "support slid", drift)
        if 55 <= f <= 83 or 166 <= f <= 202:
            rest.append(min(map(chin_distance, paws)))
        if 112 <= f <= 130:
            raised.append(min(map(chin_distance, paws)))
    assert .27 < min(rest) <= max(rest) < .295, ("chin off paws", min(rest), max(rest))
    assert min(raised) > max(rest) + .075, ("no peek", min(raised))
    return {"rest": [min(rest), max(rest)], "raised": min(raised)}


def nibble_report():
    # The flexible hairs reach beyond the rigid core. Test the deformed
    # tips against the actual mouth, including its squash during each bite.
    dg = bpy.context.evaluated_depsgraph_get()
    lip, face = (scene.objects[k] for k in ("Mouth", "Face"))
    cheek = BVHTree.FromObject(face, dg)
    bounds = np.array(face.bound_box)
    radius = np.max(np.abs(lip.bound_box), axis=0)
    jaw, eye = [], []
    gap_face = float("inf")

    def relative(source, target, points):
        m = np.array(target.matrix_world.inverted() @ source.matrix_world)
        return points @ m[:3, :3].T + m[:3, 3]

    for tick in range(24, 449):
        f = tick / 2
        play("Nibble", f)
        brush = scene.objects["Awns"].evaluated_get(dg)
        if brush.hide_render:
            assert f < 15 or f > 220
            continue
        assert gap("Reed", "Paw.L") < .001, f
        xyz = np.empty((len(brush.data.vertices), 3), dtype=np.float32)
        brush.data.vertices.foreach_get("co", xyz.ravel())

        # Every strand in grass.py has two rings of three vertices and
        # a single tip. Only those tips should reach the mouth.
        ends = xyz[6::7]
        if 64 <= f <= 161:
            local = relative(brush, lip, ends)
            jaw.append(float(np.min(np.linalg.norm(local / radius, axis=1))))
            assert jaw[-1] < 1.1, ("bristles missed mouth", f, jaw[-1])
        local = relative(brush, face, xyz)
        near = np.all((local >= bounds.min(axis=0)) & (local <= bounds.max(axis=0)), axis=1)
        for xyz_face in local[near]:
            point = Vector(xyz_face)
            q, normal, _, dist = cheek.find_nearest(point)
            signed = dist if (point-q).dot(normal) >= 0 else -dist
            assert signed > 0, ("bristles in cheek", f, signed)
            gap_face = min(gap_face, signed)
        camera = scene.camera
        points = relative(brush, camera, xyz)
        if camera.data.type == "ORTHO":
            xy = points[:, :2] / camera.data.ortho_scale
        else:
            xy = -points[:, :2] / points[:, 2:] * (camera.data.lens / camera.data.sensor_width)
        px = (xy + .5) * scene.render.resolution_x
        for side in "LR":
            center = project(pos("Ring." + side))
            eye.append(float(np.min(np.linalg.norm(px - np.array(center), axis=1))))
            assert eye[-1] > 32, ("bristles over eye", f, side, eye[-1])
    assert len(jaw) == 195 and np.isfinite(gap_face)
    return {"lip_radii": [min(jaw), max(jaw)], "eye_px": min(eye), "face_local": gap_face}


def check_closeups():
    report = {"DozePeek": support_report()}
    for name, part, start, end, lip in (
        ("Potion", "Flask lip", 54, 129, .043), ("Horn", "Mouthpiece", 43, 141, .04),
    ):
        distances, grips = [], []
        for tick in range(2 * start, 2 * end + 1):
            play(name, tick / 2)
            matrix = scene.objects[part].matrix_world
            distances.append((pos("Mouth") - matrix.translation).length)
            for side, sign in (("L", 1), ("R", -1)):
                grip = matrix.inverted() @ pos("Paw." + side)
                if name == "Potion":
                    error = (grip - Vector((sign * .493, 0, .48))).length
                else:
                    # Either paw may rotate around the tube to support it from below.
                    assert .33 < grip.z < .72 and sign * grip.x > .25
                    radius = .098 + (.122-.098) * (grip.z - .51) / .26
                    error = abs(grip.xy.length - radius - .276)
                grips.append(error)
        assert max(abs(d-lip) for d in distances) < .001, (name, "lip missed", min(distances), max(distances))
        assert max(grips) < (.003 if name == "Potion" else .015), (name, "grip slipped", max(grips))
        report[name] = {"lip": [min(distances), max(distances)], "grip_error": max(grips)}
    report["Nibble"] = nibble_report()
    return report


def check_pose_asset(name):
    action = actions[name]
    assert action.asset_data is not None
    assert len(action.pose_markers) >= 3, name
    pose = actions["Pose • " + name]
    assert pose.asset_data is not None
    stamp = pose["source_frame"]
    assert stamp in [m.frame for m in action.pose_markers]
    play(name, stamp - 1)
    before = {b.name: b.matrix.copy() for b in rig.pose.bones}
    play(pose.name, 0)
    for b in rig.pose.bones:
        assert max(abs(c) for row in (before[b.name] - b.matrix) for c in row) < .0001, (name, b.name)


clearances = prop_report()
assets = [a.name.removeprefix("Pose • ") for a in actions if a.name.startswith("Pose • ")]
assert len(assets) == 24
for name in assets:
    check_pose_asset(name)
check_reveals()
check_sightlines()
check_projection()
report = check_closeups()
report["prop_clearance"] = clearances
duck = []
for name, frames in (("Toss", (23, 45, 56, 96, 119)), ("Fumble", (23, 49, 56, 122, 149))):
    for f in frames:
        play(name, f)
        for side in "LR":
            d = gap("Ball", "Paw." + side)
            assert .5 < d < .538, (name, f, side, d)
play("Fumble", 102)
assert abs(joint("Ball").z - .246) < .001
for f in range(30, 250):
    play("Row", f)
    assert gap("Paddle", "Paw.R") < .0001, f
    shaft = scene.objects["Cedar shaft"].matrix_world
    local = shaft.inverted() @ pos("Paw.L")
    assert local.xy.length < .002 and abs(local.z + .78) < .025, (f, local)
for tick in range(32, 406):
    f = tick / 2
    play("Duckling", f)
    d = gap("DuckHead", "Paw.L")
    duck.append(d)
    # Sum of the crown and paw radii is .526. Catch a collision on the
    # way up to the first pat as well as slippage during the second.
    assert d > .506, ("duck contact", f, d)
    if f in (112, 146):
        assert .51 < d < .54, (f, d)
    if f < 99 or 130 <= f <= 135 or f > 169:
        assert d > .551, ("unintended duck contact", f, d)
for f in range(32, 105):
    play("Bloom", f)
    assert gap("GardenCan", "Paw.R") < .0001, f
for f in range(62, 197):
    play("Harvest", f)
    assert abs(gap("Carrot", "Paw.L") - .26) < .001, f
play("Row", 98)
assert scene.camera.data.type == "PERSP" and degrees(scene.camera.rotation_euler.x) < 80
play("Idle", 0)
assert scene.camera.data.type == "ORTHO"
assert abs(degrees(scene.camera.rotation_euler.z) - 28) < .001
for name in ("Cedar shaft", "Lotus bowl", "Crown", "Ball lining", "Petal", "Taproot"):
    assert scene.objects[name].hide_render and scene.objects[name].hide_viewport
report["Duckling"] = {"minimum": min(duck), "pats": [duck[2*f-32] for f in (112, 146)]}
Path(bpy.data.filepath).with_name("stage-check.json").write_text(json.dumps(report, indent=2) + "\n")
print("PASS: saved cue sheets, pose assets, ball, oar, garden, duck and close-up contacts", report)
