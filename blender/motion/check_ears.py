"""Check roots, tip travel and inertial separation on the actual deformed mesh."""

import json
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

s = bpy.context.scene
rig = s.objects["Daimao"]
dg = bpy.context.evaluated_depsgraph_get()
ad = rig.animation_data
assert all("EarTip." + k in rig.pose.bones for k in "LR"), "Missing separately weighted left and right tips"
ears = [s.objects["Ear." + side] for side in "LR"]
hood = s.objects["Hood"]


def points(o):
    ev = o.evaluated_get(dg)
    xyz = np.empty((len(ev.data.vertices), 3), dtype=np.float32)
    ev.data.vertices.foreach_get("co", xyz.ravel())
    m = np.array(hood.matrix_world.inverted() @ ev.matrix_world)
    return xyz @ m[:3, :3].T + m[:3, 3]


def check_mesh(o):
    obj = o.evaluated_get(dg)
    mesh = obj.data
    mesh.calc_loop_triangles()
    tris = [tuple(t.vertices) for t in mesh.loop_triangles]
    verts = [v.co for v in mesh.vertices]
    tree = BVHTree.FromPolygons(verts, tris, all_triangles=True)
    bad = [(i, j) for i, j in tree.overlap(tree) if i < j and set(tris[i]).isdisjoint(tris[j])]
    assert not bad, (ad.action.name, s.frame_current, o.name, len(bad))
    pile = s.objects[o.name + " • Pile"]
    geom = pile.evaluated_get(dg).evaluated_geometry()
    xform = obj.matrix_world.inverted() @ pile.matrix_world
    hair = geom.curves.points
    gap = max(tree.find_nearest(xform @ hair[i].position)[3] for i in range(0, len(hair), 138))
    assert gap < 0.001, (o.name, gap)
    return gap


ad.action = bpy.data.actions["Lean"]
ad.action_slot = ad.action.slots[0]
s.frame_set(1)
rest = [points(o) for o in ears]
tip = [np.flatnonzero(coords[:, 2] > coords[:, 2].max() - 0.04) for coords in rest]
data = {}
for name in dict.fromkeys(m.name for m in sorted(s.timeline_markers, key=lambda x: x.frame)):
    ad.action = bpy.data.actions[name]
    ad.action_slot = ad.action.slots[0]
    paths = []
    maxroot = 0.0
    for f in range(1, ad.action["frames"] + 2):
        s.frame_set(f)
        clouds = [points(o) for o in ears]
        for now, before in zip(clouds, rest):
            maxroot = max(maxroot, float(np.max(np.abs(now[: 72 * 6] - before[: 72 * 6]))))
        paths.append([v[ids].mean(axis=0) for v, ids in zip(clouds, tip)])
    tracks = np.array(paths)
    span = np.ptp(tracks[:, :, 1], axis=0)
    side_diff = float(np.ptp(tracks[:, 0, 1] - tracks[:, 1, 1]))
    vel = np.linalg.norm(np.diff(tracks, axis=0), axis=2)
    assert maxroot < 0.0001, (name, maxroot)
    assert vel.max() < 0.31, (name, vel.max())
    if name == "Idle":
        assert .032 < span.min() < .125, (name, "soft ear travel during breathing", span)
    if name == "Working":
        assert .235 < span.min() < .46, (name, "follow the forward step", span)
    if name in ("SideIn", "SideLook", "Done", "Working"):
        assert span.min() > 0.04, (name, span)
    if name in ("SideIn", "SideLook"):
        assert side_diff > 0.13, (name, side_diff)
    hair_gap = 0.0
    for i, o in enumerate(ears):
        for f in {
            int(tracks[:, i, 1].argmax()),
            int(tracks[:, i, 1].argmin()),
            int(tracks[:, i, 2].argmin()),
        }:
            s.frame_set(f + 1)
            hair_gap = max(hair_gap, check_mesh(o))
    data[name] = {
        "depth": span.round(4).tolist(),
        "relative_depth": round(side_diff, 4),
        "max_speed": round(float(vel.max()), 4),
        "root_drift": maxroot,
        "fur_gap": hair_gap,
    }
    print(name, data[name], flush=True)
(Path(bpy.data.filepath).resolve().parent / "ears-check.json").write_text(json.dumps(data, indent=2) + "\n")
print("PASS: local ear travel, stable bases, no intersections and attached pile at extrema")
