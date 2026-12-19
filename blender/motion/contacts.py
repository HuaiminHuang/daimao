"""Free paw, cowl and facial clearance on the baked half-frame grid, in world units."""

import json
import os
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

root = Path(bpy.data.filepath).resolve().parent
spec = json.loads((root / "manifest.json").read_text())
s = bpy.context.scene
rig = s.objects["Daimao"]
ad = rig.animation_data
dg = bpy.context.evaluated_depsgraph_get()
shapes = ["Hood", "Face", "Jacket", "Belly"]
assert not any(o.name.startswith("Sleeve.") for o in s.objects), "Remove visible arms including fur"
trees = {n: BVHTree.FromObject(s.objects[n], dg) for n in shapes}
cam = s.camera.matrix_world.inverted()


def clearance(o, point):
    m = s.objects[o].matrix_world
    local = m.inverted() @ point
    q, n, _, _ = trees[o].find_nearest(local)
    return (point - m @ q).length * (1 if (local - q).dot(n) > 0 else -1)


def point(o):
    return s.objects[o].matrix_world.translation


def stats():
    out = {}
    for side in "LR":
        p = point("Paw." + side)
        out["hood" + side] = clearance("Hood", p)
        out["face" + side] = clearance("Face", p)
        out["chest" + side] = clearance("Jacket", p)
        out["floor" + side] = p.z - .276
        out["screen" + side] = ((cam @ p) - (cam @ point("Hood"))).xy.length
        out["feet" + side] = -clearance("Belly", point("Foot." + side))
    out["hands"] = (point("Paw.L") - point("Paw.R")).length
    return out


# Soft fingertip contacts may compress the short pile by at most 0.015 units.
limits = {"hood": 0.261, "face": 0.27, "chest": 0.261, "hands": 0.544, "feet": -0.245, "floor": -.001}
failures = []
report = {}
for clip in spec["clips"]:
    name = clip["name"]
    if os.getenv("TAKES") and name not in os.environ["TAKES"].split(","):
        continue
    ad.action = bpy.data.actions[name]
    ad.action_slot = ad.action.slots[0]
    lows = defaultdict(lambda: (10, 0))
    for tick in range(2 * clip["frames"]):
        f = tick / 2
        s.frame_set(int(f) + 1, subframe=f % 1)
        row = stats()
        for k, v in row.items():
            lows[k] = min(lows[k], (round(v, 4), f))
    report[name] = dict(lows)
    print(
        name,
        " ".join(f"{k}={v:.3f}@{f}" for k, (v, f) in lows.items() if k[:3] in {"hoo", "fac", "che", "han"}),
        flush=True,
    )
    for k, (v, f) in lows.items():
        for key, limit in limits.items():
            if k.startswith(key) and v < limit:
                failures.append((name, f, k, v))
    if name == "Thinking":
        assert lows["screenR"][0] > 0.44
(root / "contact-check.json").write_text(json.dumps(report, indent=2) + "\n")
assert not failures, failures
print("PASS: ball-to-ball, hood, face, chest and foot clearances")
