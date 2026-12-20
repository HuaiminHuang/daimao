"""Measure motion on evaluated Blender poses rather than assuming the input signals survive."""

import json
from pathlib import Path

import bpy
import numpy as np

root = Path(bpy.data.filepath).resolve().parent
spec = json.loads((root / "manifest.json").read_text())
s = bpy.context.scene
rig = s.objects["Daimao"]
ad = rig.animation_data
dg = bpy.context.evaluated_depsgraph_get()
assert ad.action.name == "Showcase"
assert s.render.fps / s.render.fps_base == spec["fps"] == 30
assert s.frame_end == sum(bpy.data.actions[n]["frames"] for n in spec["sequence"])
cam = s.camera
view = cam.matrix_world.inverted()


def world(name):
    return s.objects[name].matrix_world.translation


def points(o):
    mesh = o.evaluated_get(dg).data
    xyz = np.empty(3 * len(mesh.vertices), dtype=np.float32)
    mesh.vertices.foreach_get("co", xyz)
    return xyz.reshape(-1, 3)


def pose():
    return np.array([list(v) for b in rig.pose.bones for v in (b.head, b.tail)])


feet = [s.objects["Foot." + side] for side in "LR"]
soles = [points(o) for o in feet]
home = np.array([o.matrix_world for o in feet])
fur = [o for o in s.objects if o.type == "CURVES"]


def counts():
    return [len(g.curves.curves) for o in fur for g in [o.evaluated_get(dg).evaluated_geometry()]]


base = counts()
assert min(base) > 500
results = {}
first = None
prev = None
for item in spec["clips"]:
    name = item["name"]
    ad.action = bpy.data.actions[name]
    ad.action_slot = ad.action.slots[0]
    poses = []
    minZ = 10
    maxZ = -10
    stuck = 0
    paw_path = []
    pivot_error = 0
    contacts = []
    wide_stance = spec.get("version") in ("study", "0.6") and name == "Boxer"
    stance_widths = []
    last_planted = [None, None]
    for tick in range(2 * item["frames"] + 1):
        f = 1 + tick / 2
        s.frame_set(int(f), subframe=f % 1)
        coords = pose()
        assert np.isfinite(coords).all()
        poses.append(coords)
        if counts() != base:
            raise AssertionError((name, f, counts(), base))
        height = [
            (points @ np.array(o.matrix_world[2][:3]) + o.matrix_world[2][3]).min()
            for points, o in zip(soles, feet)
        ]
        minZ = min(minZ, *height)
        maxZ = max(maxZ, min(height))
        root_pose = rig.pose.bones["Root"].matrix @ rig.data.bones["Root"].matrix_local.inverted()
        root_pose.translation.z = 0
        expected = np.array(root_pose) @ home
        actual = np.array([o.matrix_world for o in feet])
        planted = np.max(np.abs(actual - expected), axis=(1, 2)) < 1e-5
        if wide_stance:
            # The fighter can plant on new marks. Require ground contact
            # there, then use the same no-slip check as at the home marks.
            planted = np.abs(height) < .001
            assert planted.any(), (name, f, "unsupported step", height)
            if 22 <= f <= 156:
                assert planted.all(), (name, f, "raised foot during punches", height)
                width = (view @ world("Foot.L")).x - (view @ world("Foot.R")).x
                assert .65 < width < .82, (name, f, "stance width", width)
                stance_widths.append(width)
        for j in range(2):
            if planted[j] and last_planted[j] is not None:
                assert np.max(np.abs(last_planted[j] - actual[j])) < 1e-5, (name, f, "foot slip", j)
            last_planted[j] = actual[j] if planted[j] else None
        if not planted.any() and not tick % 2:
            stuck += 1
        if planted.all() and not tick % 2:
            contacts.append(int(f))
        paw_path.append([list(view @ world("Paw." + side)) for side in "LR"])
        for side in "LR":
            paw = "Paw." + side
            obj = s.objects[paw]
            assert not obj.hide_render and not obj.hide_viewport
            for bone in (paw, "Arm." + side):
                assert max(abs(x - 1) for x in rig.pose.bones[bone].scale) < 1e-5, (bone, name, f)
            m = np.array(obj.matrix_world)[:3, :3]
            assert np.allclose(m.T @ m, np.eye(3), atol=1e-5), (name, f, paw, "deformed ball")
            pivot_error = max(pivot_error, (world(paw) - rig.matrix_world @ rig.pose.bones[paw].head).length)
    assert pivot_error < 1e-5, (name, "off-center paw", pivot_error)
    if first is None:
        first = poses[0]
    if prev is not None:
        assert np.allclose(poses[0], prev, atol=0.0001), name
    prev = poses[-1]
    if item["kind"] in ("loop", "hold", "once"):
        assert np.allclose(poses[0], prev, atol=0.0001), name
    delta = np.linalg.norm(np.diff(poses[::2], axis=0), axis=2)
    paths = np.array(paw_path)
    speed = np.linalg.norm(np.diff(paths, axis=0), axis=2)
    accel = np.linalg.norm(np.diff(paths, n=2, axis=0), axis=2)
    span = np.ptp(paths, axis=0)
    results[name] = {
        "minimum_sole": round(float(minZ), 5),
        "air_frames": stuck,
        "jump": round(float(maxZ), 4),
        "paw_center_error": pivot_error,
        "paw_travel_xyz": span.round(4).tolist(),
        "paw_step_60hz": round(float(speed.max()), 5),
        "paw_accel_60hz": round(float(accel.max()), 5),
        "peak_paw_step": int(speed.max(axis=1).argmax()) / 2 + 1,
        "max_joint_delta": round(float(delta.max()), 5),
        "peak_frame": int(np.argmax(delta.max(axis=1))) + 1,
    }
    if wide_stance:
        results[name]["stance_width"] = round(min(stance_widths), 4)
    if name in ("Working", "Groove", "Walk"):
        results[name]["both_planted"] = contacts
    if name in ("Working", "Groove"):
        assert {1, 17, 33}.issubset(contacts)
        assert span[:, 2].min() > 0.33 and span[:, 1].min() > 0.26, (name, span)
    if name == "Dance":
        assert span[:, 0].min() > 0.66 and span[:, 1].min() > 1.08, span
    assert speed.max() < 0.24 and accel.max() < 0.085, (name, "abrupt paw movement", results[name])
    assert delta.max() > 0.001 and minZ > -0.002, (name, minZ)
    if spec.get("version") in ("study", "0.6") and name == "SideRun":
        assert 6 <= stuck <= 12 and .055 < maxZ < .18, (name, stuck, maxZ)
    elif name in ("ReachHop", "Shuffle", "Encore"):
        assert 1 <= stuck <= 42 and .05 < maxZ < .18, (name, stuck, maxZ)
    elif not name.startswith("Drag") and name not in ("Done", "SideIn", "SideOut", "Clear"):
        assert not stuck, (name, stuck)
    print(name, results[name], flush=True)
assert np.allclose(prev, first, atol=0.0001)
(root / "motion-check.json").write_text(json.dumps(results, indent=2) + "\n")
print("PASS: joins, rigid round paws, planted feet and stable hair counts at 60 samples/s")
