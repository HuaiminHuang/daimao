"""Texture and colour variation on the real shader paths, in linear space."""

import bpy

scene = bpy.context.scene
hood = scene.objects["Hood"]
assert scene.objects["Ear.R"].active_material == scene.objects["Jacket"].active_material == hood.active_material


def source(socket, kind):
    node = socket.links[0].from_node
    assert node.type == kind, node.type
    return node


def shader(m):
    root = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    return source(root.inputs["Surface"], "BSDF_PRINCIPLED")


def ratio(ramp):
    low, high = ramp.color_ramp.elements
    return high.color[2] / low.color[2]


coat = shader(hood.active_material)
colour = source(coat.inputs["Base Color"], "VALTORGB")
grain = source(colour.inputs[0], "TEX_NOISE")
bump = source(coat.inputs["Normal"], "BUMP")
assert source(bump.inputs["Height"], "TEX_NOISE") == grain
assert 1.45 < ratio(colour) < 1.9, "Missing fine indigo tonal variation"
assert .14 <= bump.inputs["Strength"].default_value < .30 and bump.inputs["Distance"].default_value < .006
assert grain.inputs["Vector"].links[0].from_socket.name == "Generated", "Grain must stick to the surface"
assert 85 < grain.inputs["Scale"].default_value < 135, "Subpixel grain will shimmer"
pile = next(m for m in bpy.data.materials if m.name == "Pile • Indigo")
fibres = source(shader(pile).inputs["Base Color"], "VALTORGB")
assert 1.68 < ratio(fibres) < 2.08
assert source(fibres.inputs[0], "HAIR_INFO")
assert shader(scene.objects["Pupil.L"].active_material).inputs["Emission Strength"].default_value == 0
print("PASS: fleece grain and strand contrast", ratio(colour), ratio(fibres))
