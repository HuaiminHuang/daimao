"""Verify the animated portrait projection, including the camera embedded in the combined take."""

import json
from math import degrees, pi, tan
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

scene = bpy.context.scene
camera = scene.camera
rig = scene.objects["Daimao"]
ad = rig.animation_data
root = Path(bpy.data.filepath).parent
dg = bpy.context.evaluated_depsgraph_get()
assert bpy.app.background
# Measure the actual silhouettes of the deformed meshes. The 12px border
# below reserves room for pile, which is checked again in the PNG exports.
for obj in scene.objects:
    if obj.type == "CURVES":
        obj.hide_viewport = True


def play(name, t):
    if ad.action.name != name:
        ad.action = bpy.data.actions[name]
        ad.action_slot = ad.action.slots[0]
    scene.frame_set(1 + int(t), subframe=t % 1)


def camera_pose():
    return [*camera.location, *camera.rotation_euler, camera.data.lens, float(camera.data.type == "PERSP")]


def project(name):
    o = scene.objects[name].evaluated_get(dg)
    xyz = np.empty((len(o.data.vertices), 3), dtype=np.float32)
    o.data.vertices.foreach_get("co", xyz.ravel())
    m = np.array(camera.matrix_world.inverted() @ o.matrix_world)
    p = xyz @ m[:3, :3].T + m[:3, 3]
    assert (-p[:, 2]).min() > camera.data.clip_start, (name, scene.frame_current, "lens collision")
    data = camera.data
    depth = -p[:, 2:]
    blur = np.zeros_like(depth)
    if data.type == "PERSP":
        focal_px = 768 * data.lens / data.sensor_width
        p[:, :2] *= focal_px / (768 * depth)
        if data.dof.use_dof:
            # Thin-lens blur radius in pixels. The focus plane is perpendicular
            # to the optical axis and passes through the face.
            origin = data.dof.focus_object.matrix_world.translation
            focus = -(camera.matrix_world.inverted() @ origin).z
            focal = data.lens / 1000
            aperture = focal / data.dof.aperture_fstop
            blur = focal_px * aperture / 2 * abs(1 / depth - 1 / focus) / (1 - focal / focus)
    else:
        p[:, :2] /= data.ortho_scale
    return 768 * (.5 + p[:, :2] * [1, -1]), blur


# A separating line between the projected convex hulls protects cheeks, mouth
# and chin too. The finite set of axes gives a conservative lower bound.
angles = np.linspace(0, 2*pi, 48, endpoint=False)
axes = np.vstack((np.cos(angles), np.sin(angles)))


def clearance(face, prop):
    far = (face[0] @ axes + face[1]).max(axis=0)
    near = (prop[0] @ axes - prop[1]).min(axis=0)
    return float((near - far).max())


def center(name):
    p = world_to_camera_view(scene, camera, scene.objects[name].matrix_world.translation)
    return np.array([p.x, 1 - p.y]) * 768


play("Idle", 0)
home = camera_pose()
assert camera.data.type == "ORTHO"
assert not camera.data.dof.use_dof
home_light = scene.objects["Bounce"].data.energy
feet = [scene.objects["Foot." + side] for side in "LR"]
planted = np.array([obj.matrix_world for obj in feet])
for name, t in (("Foxtail", 74), ("FoxtailIdle", 69)):
    play(name, t)
    gap = clearance(project("Face"), project("Awns"))
    assert gap > 5, (name, t, "plume over face", gap)
play("Foxtail", 77)
assert camera.data.type == "PERSP" and camera.location.z < -.65, "Camera must pass below the feet"
assert camera.rotation_euler.x > pi/2 + .61
assert camera.data.dof.use_dof and camera.data.dof.focus_object == scene.objects["Face"], "Focus on the eyes"
assert scene.objects["Bounce"].data.energy > home_light, "Fill the shadow under the hood"
lamps = [scene.objects[n].data for n in ("Chin fill", "Plume rim")]
assert all(light.energy > 60 for light in lamps)
ledge = ("Ledge top", "Ledge inlay", "Ledge base")
assert all(scene.objects[n].parent_bone == "Ledge" for n in ledge)
assert rig.pose.bones["Ledge"].parent.name == "Root"


def shot():
    return [*camera_pose(), camera.data.dof.aperture_fstop, float(camera.data.dof.use_dof),
            scene.objects["Bounce"].data.energy, *(light.energy for light in lamps),
            *rig.pose.bones["Ledge"].scale, float(scene.objects["Ledge top"].hide_render)]


report = {}
for name, left, right in (("Foxtail", 12, 756), ("FoxtailIdle", 92, 676)):
    n = bpy.data.actions[name]["frames"]
    boxes, pupil, base, stroke, brush, poses = [], [], [], [], [], []
    gap, horizon, chin = {}, [], []
    for i in range(2*n+1):
        play(name, i/2)
        poses.append(shot())
        pupil.append([center(part) for part in ("Ring.L", "Ring.R")])
        assert np.allclose(planted, [obj.matrix_world for obj in feet], atol=1e-5), (name, i/2, "foot slip")
        support = ["Foot.L", "Foot.R"]
        on_stage = not scene.objects[ledge[0]].hide_render
        assert all(scene.objects[o].hide_render != on_stage for o in ledge)
        if on_stage:
            support.extend(ledge)
        if camera.location.z < -.5:
            assert on_stage and min(rig.pose.bones["Ledge"].scale) > .999
            focal = 768 * camera.data.lens / camera.data.sensor_width
            horizon.append(384 + focal * tan(camera.rotation_euler.x - pi/2))
        foreground = ["Paw.L", "Paw.R"]
        if not scene.objects["Awns"].hide_render:
            foreground.extend(("Stem", "Blade.L", "Blade.R", "Seed head", "Awns"))
        objects = ["Hood", "Face", "Ear.L", "Ear.R", "Jacket", "Belly", "Tie", *support, *foreground]
        parts = {part: project(part) for part in objects}
        base.append(max(parts[o][0][:, 1].max() for o in support))
        chin.append(parts["Hood"][0][:, 1].max() - parts["Face"][0][:, 1].max())
        for part in foreground:
            distance = clearance(parts["Face"], parts[part])
            gap[part] = min(gap.get(part, (1e9, 0)), (distance, i/2))
            assert distance > 5, (name, i/2, part, "face clearance incl. blur", distance)
        if min(rig.pose.bones["Reed"].scale) > .99:
            # Once extended, the plume must grow from perspective alone.
            assert np.allclose(rig.pose.bones["Plume"].scale, [1, 1, 1], atol=1e-5)
            tip = parts["Awns"][0]
            brush.append((i / 2, np.ptp(tip, axis=0).max(), np.ptp(tip, axis=0).min()))
            stroke.append(tip.mean(axis=0))
            for eye in pupil[-1]:
                assert np.linalg.norm(tip - eye, axis=1).min() > 39, (name, i/2, "eye contact")
        box = [*np.min([(p-b).min(axis=0) for p,b in parts.values()], axis=0),
               *np.max([(p+b).max(axis=0) for p,b in parts.values()], axis=0)]
        bottom = 744 if name == "FoxtailIdle" else 756
        assert left < box[0] and box[2] < right and 27 < box[1] and box[3] < bottom, (name, i/2, box)
        boxes.append(box)
    assert np.allclose(home, poses[0][:len(home)]) and np.allclose(poses[0], poses[-1])
    assert not camera.data.dof.use_dof and scene.objects["Bounce"].data.energy == home_light
    assert all(light.energy == 0 for light in lamps) and not on_stage
    assert np.ptp(base) < 2, (name, "floor drift", np.ptp(base))
    assert max(abs(np.diff(base))) < 1.2, (name, "floor pop")
    assert horizon and max(horizon) > 790, (name, "horizon inside frame")
    assert np.linalg.norm(np.diff(pupil, axis=0), axis=2).max() < 23, (name, "head pop")
    assert np.linalg.norm(np.diff(stroke, axis=0), axis=1).max() < 46, (name, "grass pop")
    if name == "Foxtail":
        assert 840 < max(horizon) < 947, (name, "vanishing points", max(horizon))
        assert chin[88] > chin[148] + 15, ("show underside before lowering head", chin[88], chin[148])
        sizes = np.array(brush)
        large = sizes[:, 1].max()
        offered = np.median(sizes[(sizes[:, 0] > 22) & (sizes[:, 0] < 36), 1])
        assert large > 1.72 * offered and large > 355, (name, "little perspective", offered, large)
        assert np.ptp(stroke, axis=0)[0] > 295, "sweep across the portrait"
    marker = next(m for m in scene.timeline_markers if m.name == name)
    for i in range(0, 2*n + 1, 7):
        play("Showcase", marker.frame - 1 + i/2)
        assert np.allclose(shot(), poses[i], atol=.0001), (name, i, "reel mismatch")
    report[name] = dict(
        height=min(row[2] for row in poses),
        tilt=degrees(max(row[3] for row in poses) - pi/2),
        box=[*np.min(boxes, axis=0)[:2], *np.max(boxes, axis=0)[2:]],
        max_base_step=max(abs(np.diff(base))), base_drift=np.ptp(base), peak_brush=max(r[1] for r in brush),
        horizon=max(horizon), min_face_clearance_px_and_frame=gap,
        max_tip_step=np.linalg.norm(np.diff(stroke, axis=0), axis=1).max(),
        max_eye_step=np.linalg.norm(np.diff(pupil, axis=0), axis=2).max(),
        max_chin=max(chin),
        offered_brush=np.median([r[1] for r in brush if 22 < r[0] < 36]),
    )
    print(name, json.dumps(report[name], default=float))
play("Working", 7.5)
assert np.allclose(camera_pose(), home)
assert all(light.energy == 0 for light in lamps) and all(scene.objects[o].hide_render for o in ledge)
(root / "camera-check.json").write_text(json.dumps(report, indent=2, default=float) + "\n")
print("PASS: close perspective, stable feet, crop and camera handoff")
