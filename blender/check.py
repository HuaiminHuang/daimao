"""Open the saved file in Blender before running this workspace smoke test."""

import bpy
from mathutils import Vector

scene = bpy.context.scene
assert bpy.app.version[:2] == (5, 2)
addons = bpy.context.preferences.addons
assert "rigify" in addons and "daimao_mcp" in addons
assert addons["daimao_mcp"].preferences.bind_address == "127.0.0.1"
cycles = addons["cycles"].preferences
assert any(d.use and d.type == "OPTIX" for d in cycles.devices)
assert scene.render.film_transparent and scene.render.image_settings.color_mode == "RGBA"
assert scene.camera.data.type == "ORTHO"
assert scene.render.fps / scene.render.fps_base == (30 if "Groove" in bpy.data.actions else 24)
rig = next(o for o in scene.objects if o.type == "ARMATURE")
for bone in ("Head", "Paw.L", "Paw.R", "Ear.L", "Ear.R", "Foot.L", "Foot.R"):
    assert bone in rig.pose.bones, bone
for obj in scene.objects:
    if obj.type in {"MESH", "CURVE"} and not obj.hide_render:
        rigid = obj.parent == rig and obj.parent_type == "BONE" and obj.parent_bone in rig.pose.bones
        assert obj.active_material and (rigid or obj.find_armature() == rig), obj.name
assert not [im for im in bpy.data.images if im.source == "FILE" and im.filepath and not im.packed_file]


# In side view the cowl should lead the feet, with the seat behind the heels.
def depth(name):
    obj = scene.objects[name]
    return [(obj.matrix_world @ Vector(c)).y for c in obj.bound_box]


assert scene.objects["Face"].matrix_world.translation.y < -0.61, "Head should lean forward"
assert max(depth("Belly")) > max(depth("Foot.L")) + 0.36, "Seat should sit behind the feet"
assert "Portrait" == scene.camera.name
assert {"Lean", "Peek", "Paws"} <= {a.name for a in bpy.data.actions if a.asset_data}
dg = bpy.context.evaluated_depsgraph_get()
parts = [
    scene.objects[name].evaluated_get(dg) for name in ("Hood", "Ear.L", "Ear.R") if name in scene.objects
]
verts = [part.matrix_world @ v.co for part in parts for v in part.data.vertices]
top = max(v.z for v in verts)
bottom = min(v.z for v in verts)
assert 0.54 < (top - bottom) / top < 0.615, "Head should span about 58% of standing height"
control = rig.pose.bones["Head"]
before = scene.objects["Face"].matrix_world.translation.copy()
control.rotation_mode = "XYZ"
control.rotation_euler.y += 0.25
bpy.context.view_layer.update()
assert (scene.objects["Face"].matrix_world.translation - before).length > 0.03
print("PASS: project environment, RGBA, bone hierarchy, materials and head movement")
