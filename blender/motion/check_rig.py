"""Check the saved rig and actual deformations in Blender, never save here."""

import bpy
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from mathutils import Vector

scene = bpy.context.scene
rig = scene.objects["Daimao"]
p = rig.pose.bones
assert {"Pupil.L", "Pupil.R", "Muzzle", "Jaw", "Scarf", "ScarfTip"} <= set(p.keys()), (
    "Missing independent controls"
)
assert scene.objects["Tie"].find_armature() == rig
assert not any(o.name.startswith("Sleeve.") for o in bpy.data.objects), "Remove sleeve skins and their pile"
for v in scene.objects["Tie"].data.vertices:
    assert abs(sum(g.weight for g in v.groups) - 1) < 1e-5
for side in "LR":
    arm, paw = ("Arm." + side, "Paw." + side)
    obj = scene.objects[paw]
    assert obj.parent == rig and obj.parent_type == "BONE" and obj.parent_bone == paw
    assert p[paw].parent == p[arm] and not p[paw].bone.use_connect
    assert not p[arm].bone.use_deform
    assert not any(x.parent_bone == arm for x in scene.objects), "An arm skin is still attached"
    assert (obj.location - p[paw].bone.head_local).length < 1e-5, "Use the center as the paw pivot"
    radii = [v.co.length for v in obj.data.vertices]
    assert 0.26 < min(radii) and max(radii) < 0.29 and max(radii) - min(radii) < 1e-5
    assert not obj.hide_render and not obj.hide_viewport
    assert scene.objects["Pupil." + side].parent_bone == "Pupil." + side
    assert scene.objects["Smile." + side].parent_bone == "Muzzle"
assert scene.objects["Mouth"].parent_bone == "Jaw"
assert scene.objects["Tongue"].parent_bone == "Jaw"
for name in ("Mouth", "Tongue"):
    assert scene.objects[name].data.shape_keys is None, f"{name} inherited lip-end deformation"
assert scene.render.fps / scene.render.fps_base == 30 and scene.render.film_transparent
assert scene.camera.name == "Portrait"


def play(name, f):
    ad = rig.animation_data
    ad.action = bpy.data.actions[name]
    ad.action_slot = ad.action.slots[0]
    scene.frame_set(int(f), subframe=f % 1)
    assert action_get_channelbag_for_slot(ad.action, ad.action_slot)


def pos(name):
    return scene.objects[name].matrix_world.translation.copy()


def local(name):
    return scene.objects["Hood"].matrix_world.inverted() @ pos(name)


def sample(name):
    o = scene.objects[name].evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [o.matrix_world @ v.co for v in o.data.vertices]


play("Lean", 1)
for name, expected in [
    ("Paw.L", (0.4081, -0.6462, 1.055)),
    ("Paw.R", (-0.3167, -0.6751, 1.1605)),
    ("Face", (0.178, -0.745, 1.991)),
    ("Pupil.L", (0.505, -0.988, 2.061)),
]:
    tolerance = 0.08 if name.startswith("Paw.") else 0.002
    assert (pos(name) - Vector(expected)).length < tolerance, (name, pos(name))
hands = [pos("Paw." + side) for side in "LR"]
neutral = sample("Tie")
foot = pos("Foot.L")
eye = local("Pupil.L")
if "Probe" in bpy.data.actions:
    play("Probe", 13)
    assert pos("Foot.R").z > foot.z + 0.09
    assert (pos("Foot.L") - foot).length < 0.0001
    assert local("Pupil.L").x > eye.x + 0.01
    assert (sample("Tie")[0] - neutral[0]).length > 0.1
    assert scene.objects["Ear.L"].data.shape_keys.key_blocks["Fold"].value > 0.5
    assert local("Tongue").y < -0.94
    assert scene.objects["Mouth"].dimensions.x > 0.13
    assert scene.objects["Tongue"].dimensions.x > 0.08
    play("Probe", 25)
    assert local("Ring.R").y > -0.88
    assert local("Blink.L tip 1").y < -0.92
    for side in "LR":
        assert scene.objects["Smile." + side].data.shape_keys.key_blocks["Pout"].value > 0.9
    play("Probe", 37)
    assert (sample("Tie")[0] - neutral[0]).length < 1e-4
    print("PASS: binding, gaze, eyelids, mouth, ear folds and scarf")
else:
    assert "Showcase" in bpy.data.actions
    play("Idle", 1)
    assert all((pos("Paw." + side) - home).length < 1e-5 for side, home in zip("LR", hands))
    # At the longest half-lidded holds the pupil must still read as round.
    for name, f in (("Thinking", 44), ("Waiting", 46), ("Error", 23)):
        play(name, f)
        for side in "LR":
            eye_size = scene.objects["Pupil." + side].dimensions
            assert eye_size.z / eye_size.x > 0.64, (name, f, "squashed pupil", side, eye_size)
    play("Done", 31)
    assert local("Ring.R").y > -0.88 and local("Blink.L tip 1").y < -0.92, "close through landing"
    # The mouth opens twice in both cuts; the one-eye smile is reserved for
    # the return in the long take. Check the actual jaw and eyelid movement.
    for name, f in (("Foxtail", 19), ("Foxtail", 62), ("FoxtailIdle", 19), ("FoxtailIdle", 36)):
        play(name, f)
        assert local("Tongue").y < -.94 and scene.objects["Mouth"].dimensions.x > .08, (name, f)
        assert all(local("Ring." + side).y < -.91 for side in "LR"), (name, f)
    play("Foxtail", 118)
    assert local("Ring.R").y > -.88 and local("Blink.R tip 1").y < -.92
    assert local("Ring.L").y < -.91 and local("Blink.L tip 1").y > -.9
    # A moving lid should hide the top first. Scaling the entire eye would
    # pull the lower rim up by the same amount, creating a thin black oval.
    def rim(f):
        play("Idle", f)
        inv = scene.objects["Hood"].matrix_world.inverted()
        return [inv @ p for p in sample("Ring.L")]

    rest_ring = rim(1)
    half_ring = rim(48.5)
    drop = max(p.z for p in rest_ring) - max(p.z for p in half_ring)
    lift = min(p.z for p in half_ring) - min(p.z for p in rest_ring)
    assert 0.047 < drop < 0.154 and lift < drop * 0.7, (drop, lift)
    play("Dance", 1)
    bag = action_get_channelbag_for_slot(rig.animation_data.action, rig.animation_data.action_slot)
    for side in "LR":
        path = p["Paw." + side].path_from_id("location")
        assert any(k.co.x % 1 == 0.5 for c in bag.fcurves if c.data_path == path for k in c.keyframe_points)
    for action in bpy.data.actions:
        if not action.get("kind"):
            continue
        assert action.asset_data and len(action.slots) == 1
        play(action.name, 1)
        ref = {b.name: b.matrix.copy() for b in p}
        play(action.name, 1 + action["frames"])
        if action["kind"] in ("once", "loop", "hold", "reel"):
            for b in p:
                assert (
                    max(abs(x - y) for u, v in zip(b.matrix, ref[b.name]) for x, y in zip(u, v)) < 0.0001
                ), (action.name, b.name)
    print("PASS: Blender action endpoints")
