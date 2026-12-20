"""Extend the saved V0.2 rig in memory. All animation lives on the armature."""

from math import radians

import bpy
import closeups
import portrait
import props
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

s = bpy.context.scene
rig = s.objects["Daimao"]
sides = (("L", 1), ("R", -1))
ZERO = (0.0, 0.0, 0.0)
UNIT = (1.0, 1.0, 1.0)
RADIUS = 0.276
surfaces = {}


def attach(o, name):
    b = rig.data.bones[name]
    inv = b.matrix_local.copy()
    inv.translation = b.tail_local
    o.parent = rig
    o.parent_type = "BONE"
    o.parent_bone = name
    o.matrix_parent_inverse = inv.inverted()


def control(b, key, value, low, high):
    b[key] = float(value)
    b.id_properties_ui(key).update(min=float(low), max=float(high), default=float(value))


def follow(owner, bone, key):
    # A single-property driver works even with Python auto-execution disabled.
    d = owner.driver_add("value").driver
    d.type = "AVERAGE"
    var = d.variables.new()
    var.targets[0].id = rig
    var.targets[0].data_path = bone.path_from_id() + '["' + key + '"]'


def ellipse(name, loc, radii, colour):
    # Use an unkeyed mesh: copying the Pout driver here would replace the
    # ellipsoid with a moving lip end, including an invalid copied shape key.
    src = s.objects["Blink.L tip 0"]
    assert src.data.shape_keys is None
    o = src.copy()
    o.data = src.data.copy()
    o.name = o.data.name = name
    src.users_collection[0].objects.link(o)
    for v in o.data.vertices:
        for i, r in enumerate(radii):
            v.co[i] *= r / 0.022
    o.location = loc
    o.rotation_euler.x = radians(17)
    mat = src.active_material.copy()
    mat.name = name + " • Plush"
    mat.diffuse_color = (*colour, 1)
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = mat.diffuse_color
    o.data.materials[0] = mat
    attach(o, "Jaw")


def eyelids(side, joint):
    """Fold the upper rim first. The pupil disappears under it before the ink arc takes over."""
    for key in ("LowerLid", "CloseLid"):
        control(joint, key, 0, 0, 1)
    for part, radius, center, cut in (
        ("Ring", .172, 0, .034), ("White", .137, 0, .003), ("Pupil", .117, .026, .003)
    ):
        eye = s.objects[part + "." + side]
        basis = eye.shape_key_add(name="Basis", from_mix=False)
        half = eye.shape_key_add(name="LowerLid", from_mix=False)
        shut = eye.shape_key_add(name="CloseLid", from_mix=False)
        follow(half, joint, "LowerLid")
        follow(shut, joint, "CloseLid")
        for src, lower, closed in zip(basis.data, half.data, shut.data):
            x, y, z = src.co
            u = x / radius
            top = cut + .028 * (x / .172)**2
            level = center + .88 * z
            lower.co.z = min(level, top) + .05 * max(0, level - top) - center
            # End on the same shallow curve and round terminals as Blink.
            closed.co.x = .143 * u
            closed.co.z = -.017 + .039 * u**2 + .022 * z / radius - center
            closed.co.y = y + (-.012 if part == "Ring" else .067)
    lid = s.objects["Blink." + side]
    for point, height in zip(lid.data.splines[0].bezier_points, (2.022, 1.991, 2.022)):
        point.co.z = height - lid.location.z
    for i in (0, 1):
        s.objects[f"Blink.{side} tip {i}"].location.z = 2.022


def fleece():
    """Keep the original midtone, widening only the variation between fibres."""
    hood = s.objects["Hood"].active_material
    for mat, amount in ((hood, .236), (bpy.data.materials["Pile • Indigo"], .294)):
        nodes = mat.node_tree.nodes
        ramp = next(n for n in nodes if n.type == "VALTORGB").color_ramp
        low, high = ramp.elements
        mean = tuple((a + b)*.5 for a, b in zip(low.color[:3], high.color[:3]))
        for stop, factor in ((low, 1-amount), (high, 1+amount)):
            stop.color = (*[factor*c for c in mean], 1)
    nodes = hood.node_tree.nodes
    bump = next(n for n in nodes if n.type == "BUMP")
    bump.inputs["Strength"].default_value = .196
    bump.inputs["Distance"].default_value = .0036
    next(n for n in nodes if n.type == "TEX_NOISE").inputs["Scale"].default_value = 99


def install():
    fleece()
    # Only the in-memory copy of V0.2 is edited. Remove child curves first:
    # a hidden sleeve would still leave strands growing out of the jacket.
    for side, _ in sides:
        sleeve = s.objects["Sleeve." + side]
        pile = s.objects[sleeve.name + " • Pile"]
        assert pile.parent == sleeve and len(sleeve.children) == 1
        for obj, store in ((pile, bpy.data.hair_curves), (sleeve, bpy.data.meshes)):
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data.users == 0:
                store.remove(data)
        paw = s.objects["Paw." + side]
        for v in paw.data.vertices:
            v.co = v.co.normalized() * RADIUS
        paw.data.update()
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones

    def bone(name, parent, head, tail):
        b = bones.new(name)
        b.head, b.tail = head, tail
        b.parent = bones[parent]

    for side, sign in sides:
        # Retain the FK swing for the pose library. The unconnected child can
        # translate freely, and now rotates about the center of the ball.
        bones["Arm." + side].use_deform = False
        paw = bones["Paw." + side]
        paw.use_connect = False
        offset = s.objects[paw.name].location - paw.head
        paw.tail += offset
        paw.head += offset
        bone("Pupil." + side, "Eye." + side, (0.245 * sign, -0.998, 2.034), (0.245 * sign, -0.998, 2.15))
        bone("EarTip." + side, "Ear." + side, (0.716 * sign, 0.064, 3.043), (0.955 * sign, 0.16, 3.49))
    bone("Muzzle", "Head", (0, -0.99, 1.826), (0, -0.99, 1.937))
    bone("Jaw", "Muzzle", (0, -0.978, 1.735), (0, -0.978, 1.811))
    bone("Scarf", "Body", (0, 0.292, 1.39), (0.143, 0.55, 1.04))
    bone("ScarfTip", "Scarf", (0.143, 0.55, 1.04), (0.48, 1.09, 0.59))
    for name, (parent, origin) in props.DEFS.items():
        bone(name, parent, origin, Vector(origin) + Vector((0, 0, 0.19)))
    bpy.ops.object.mode_set(mode="OBJECT")
    p = rig.pose.bones
    groups = {}
    for b in p:
        b.rotation_mode = "XYZ"
        part = b.name.split(".")[0]
        if part in {"Arm", "Paw", "Foot"}:
            group, index = "Limbs", 4
        elif part in {"Eye", "Pupil", "Lid", "Muzzle", "Jaw"}:
            group, index = "Expression", 3
        elif part in {"Scarf", "ScarfTip", "Ear", "EarTip"}:
            group, index = "Follow-through", 2
        elif b.name in props.DEFS:
            group, index = "Props", 5
        else:
            group, index = "Core", 1
        if group not in groups:
            groups[group] = rig.data.collections.new(group)
        for c in list(b.bone.collections):
            c.unassign(b.bone)
        groups[group].assign(b.bone)
        b.bone.color.palette = f"THEME{index:02}"
    for name in ("Head", "Arm.L", "Arm.R", "Paw.L", "Paw.R"):
        p[name].bone.inherit_scale = "NONE"
    for side, _ in sides:
        name = "Paw." + side
        attach(s.objects[name], name)
        p[name].lock_scale = p["Arm." + side].lock_scale = (True, True, True)
    props.install(rig, attach, control)
    portrait.install(s.objects["Portrait"], rig, control)
    scarf = s.objects["Tie"]
    scarf.parent_type = "OBJECT"
    scarf.parent_bone = ""
    scarf.matrix_parent_inverse = Matrix.Identity(4)
    roots = [scarf.vertex_groups.new(name=n) for n in ("Scarf", "ScarfTip")]
    for v in scarf.data.vertices:
        t = min(1, max(0, (1.29 - v.co.z) / 0.48))
        u = t * t * (3 - 2 * t)
        for group, w in zip(roots, (1 - u, u)):
            group.add([v.index], w, "REPLACE")
    mod = scarf.modifiers.new("Scarf flex", "ARMATURE")
    mod.object = rig
    scarf.modifiers.move(1, 0)
    control(p["Muzzle"], "Pout", 0, 0, 1)
    for o in list(s.objects):
        if o.name.startswith("Smile."):
            attach(o, "Muzzle")
            o.shape_key_add(name="Basis")
            k = o.shape_key_add(name="Pout")
            follow(k, p["Muzzle"], "Pout")
            if o.type == "CURVE":
                for pt, dz in zip(k.data, (-0.016, 0.039, 0.091, 0.051, -0.018, -0.087)):
                    for a in (pt.co, pt.handle_left, pt.handle_right):
                        a.z += dz
                        a.y -= 0.016 * max(0, dz / 0.091)
            else:
                for v in k.data:
                    v.co.z -= 0.016 if o.name.endswith("0") else 0.087
    ellipse("Mouth", (0, -0.971, 1.72), (0.102, 0.019, 0.105), (0.036, 0.006, 0.012))
    ellipse("Tongue", (0, -0.976, 1.677), (0.064, 0.013, 0.037), (0.82, 0.185, 0.20))
    for side, sign in sides:
        attach(s.objects["Pupil." + side], "Pupil." + side)
        eyelids(side, p["Lid." + side])
        ear = s.objects["Ear." + side]
        joint = p[ear.name]
        upper = ear.vertex_groups.new(name="EarTip." + side)
        lower = ear.vertex_groups[ear.name]
        for v in ear.data.vertices:
            f = soft((v.co.z - 0.175) / 0.622)
            w = lower.weight(v.index)
            lower.add([v.index], w * (1 - f), "REPLACE")
            upper.add([v.index], w * f, "REPLACE")
        control(joint, "Fold", 0.14, 0, 1)
        follow(ear.data.shape_keys.key_blocks["Fold"], joint, "Fold")
        # Preserve original rest positions through Fold shape changes.
        attr = ear.data.attributes.new("plant", "FLOAT_VECTOR", "POINT")
        for v, a in zip(ear.data.vertices, attr.data):
            a.vector = v.co
    g = bpy.data.node_groups["Daimao • Short pile"]
    rest = next(
        n
        for n in g.nodes
        if n.type == "INPUT_ATTRIBUTE" and n.inputs["Name"].default_value == "rest_position"
    )
    rest.inputs["Name"].default_value = "plant"
    # All other pile-bearing objects move rigidly in local space.
    for o in s.objects:
        if o.type == "CURVES":
            o.parent.add_rest_position_attribute = False
    bpy.context.view_layer.update()
    for name in ("Hood", "Face", "Jacket"):
        surfaces[name] = BVHTree.FromObject(s.objects[name], bpy.context.evaluated_depsgraph_get())


def rotation(x=0, y=0, z=0):
    return Euler(tuple(map(radians, (x, y, z)))).to_matrix()


def clamp(x):
    return max(0.0, min(1.0, x))


def soft(t):
    u = clamp(t)
    return u * u * (3 - 2 * u)


def solve_paws(out, values):
    """Translate the two unconnected paw controls along arcs clear of the fleece.

    Compute in character space before root motion. The result is native editable
    animation; the saved file does not need the solver or an active Python driver.
    """
    bones = rig.data.bones

    def joint(name, parent):
        b = bones[name]
        local = Matrix.LocRotScale(
            Vector(out[name, "location"]), Euler(out[name, "rotation_euler"]), Vector(out[name, "scale"])
        )
        return b.convert_local_to_pose(
            local, b.matrix_local, parent_matrix=parent, parent_matrix_local=b.parent.matrix_local
        )

    def transform(name, mat):
        return mat @ bones[name].matrix_local.inverted()

    body = joint("Body", bones["Root"].matrix_local)
    skull = joint("Head", body)
    head = transform("Head", skull)
    hood = head @ Matrix.Translation(s.objects["Hood"].location)
    face = head @ Matrix.Translation(s.objects["Face"].location)
    jacket = transform("Body", body)
    if any(values.get(k) for k in ("nibble", "trumpet", "flask")):
        jaw = transform("Jaw", joint("Jaw", joint("Muzzle", skull)))
        lip = jaw @ s.objects["Mouth"].location
        def direction(axis):
            world = (head.to_3x3() @ Vector(axis)).normalized()
            return props.coordinates(props.stage(0, 0, 0) + world)

        values = values.copy()
        closeups.aim(values, props.coordinates(lip), direction((0, -.979, -.20)), direction((0, 0, 1)))

    def clear(p, ob, mat, r, margin=.026):
        v = mat.inverted() @ p
        q, n, _, _ = surfaces[ob].find_nearest(v)
        gap = p - mat @ q
        # Use the continuous distance gradient at edges between facets.
        # A penetrated point must still follow the outward surface normal.
        normal = gap.normalized() if (v - q).dot(n) > 0 else (
            mat.to_3x3().inverted().transposed() @ n
        ).normalized()
        need = r - gap.dot(normal)
        # Round the contact curve over a short band, preserving actual contact.
        if need <= -margin:
            return p
        if need < margin:
            need = (need + margin) ** 2 / (4 * margin)
        return p + normal * need

    def v(k):
        return values.get(k, 0.0)

    parents = {}
    wrists = {}
    for side, sign in sides:
        arm = "Arm." + side
        paw = "Paw." + side
        a = joint(arm, body)
        w = joint(paw, a)
        parents[side], wrists[side] = a, w
        p = w.translation.copy()

        def target(p, x, y, z, weight, sign=sign):
            return p.lerp(hood @ Vector((sign * x, y, z)), clamp(weight))

        # Art direction in hood space keeps the cheek touch when the head tilts.
        punch = v("punch" + side)
        roll = v("wave" + side) / 19
        p = target(p, 0.54 + 0.14 * roll, -1.265, -0.49 + 0.132 * roll, punch)
        if punch:
            p += hood.to_3x3() @ Vector((sign * .07, -.075, -.15)) * (4 * punch * (1 - punch))
        trail = v("punchR" if side == "L" else "punchL")
        p = target(p, 0.98, -0.24, -1.155, 0.78 * trail)
        if side == "R":
            p = target(p, 0.65, -1.054, -0.704, v("cradle"))
        lift = soft((v("up" + side) - 14) / 45)
        spread = soft((v("out" + side) - 5) / 31)
        if side == "R":
            p = target(p, 1.395, -0.54, -0.36, lift * spread * 0.87)
        else:
            p = target(p, 0.94 + 0.01 * v("outL"), -0.78, -0.29 + 0.39 * roll, lift * spread * 0.8)
        p = target(p, 1.514, -0.55, 0.042 if side == "L" else 0.14, v("cheer"))
        if v("guide" + side):
            mark = Vector(tuple(v("paw" + axis + side) for axis in "XYZ"))
            p = p.lerp(hood @ mark, clamp(v("guide" + side)))
        p = props.aim_paw(p, side, sign, v, hood)
        w.translation = p

    # When the chin settles, fade out the extra clearance around the face
    # and cowl. Their normals point down and would push the paws through the floor.
    prone = v("prone")
    face_gap = RADIUS + .005 * (1 - prone)
    face_band = .026 - .024 * prone
    for _ in range(4):
        for w in wrists.values():
            p = clear(w.translation, "Jacket", jacket, RADIUS - 0.006)
            p = clear(p, "Hood", hood, RADIUS - 0.006, face_band)
            w.translation = clear(p, "Face", face, face_gap, face_band)
        delta = wrists["L"].translation - wrists["R"].translation
        if delta.length < 2 * RADIUS:
            shift = delta.normalized() * (RADIUS - delta.length / 2)
            wrists["L"].translation += shift
            wrists["R"].translation -= shift

    for side, w in wrists.items():
        b = bones["Paw." + side]
        local = b.convert_local_to_pose(
            w, b.matrix_local, parent_matrix=parents[side], parent_matrix_local=b.parent.matrix_local,
            invert=True,
        )
        out[b.name, "location"] = tuple(0 if abs(x) < 1e-6 else x for x in local.translation)
    props.pose(out, v, rig, wrists)


def pose(values):
    """Local animation channels for one sample, with head and feet independently stabilized."""
    out = {}
    basis = {b.name: b.matrix_local.to_3x3() for b in rig.data.bones}

    def write(name, loc=ZERO, rot=ZERO, scale=UNIT):
        for path, v in [("location", loc), ("rotation_euler", rot), ("scale", scale)]:
            out[name, path] = tuple(v)

    def orient(name, delta):
        a = basis[name]
        return (a.transposed() @ delta @ a).to_euler()

    def val(k):
        return values.get(k, 0.0)

    write("Root", (0, val("jump"), 0), (0, radians(val("yaw")), 0))
    portrait.pose(out, val)
    body = rotation(23 + val("lean"), val("bank"), val("twist"))
    width = 1 + 0.022 * val("squash") + 0.011 * val("breath")
    write(
        "Body",
        (val("sway"), 0.171 + val("rise"), -0.187 + val("forward")),
        orient("Body", body),
        (width, 1 - 0.055 * val("squash") + 0.019 * val("breath"), width),
    )
    aim = rotation(2 + val("nod"), -2 + val("tilt"), 25 + val("turn"))
    write(
        "Head",
        (0, 0.157 + val("chin"), 0.102 + val("peek")),
        orient("Head", body.transposed() @ aim),
        (0.799,) * 3,
    )
    write("Scarf", rot=orient("Scarf", rotation(val("tie") * 0.57, 0, -val("flick") * 0.5)))
    write("ScarfTip", rot=orient("ScarfTip", rotation(val("tie") * 0.86, 0, -val("flick") * 0.8)))
    mood = val("mood")
    mouth = clamp(val("mouth"))
    write("Muzzle", scale=(1 + 0.105 * max(0, mood), 1 - 0.12 * mood, 1))
    out["Muzzle", "Pout"] = (clamp(-mood),)
    write(
        "Jaw",
        (0, 0.058 * (1 - mouth), 0.014 * mouth - 0.096 * (1 - clamp(mouth * 5))),
        scale=(0.31 + 0.69 * mouth, 0.055 + 0.945 * mouth, 0.5 + 0.5 * mouth),
    )
    for side, sign in sides:

        def c(k, side=side):
            return val(k + side)

        blink = clamp(val("blink") + c("wink"))
        lid = "Lid." + side
        close = soft((blink - .5) / .39)
        out[lid, "LowerLid"] = (soft(blink * 2) - close,)
        out[lid, "CloseLid"] = (close,)
        write("Eye." + side, (0, 0, -.155 * soft((blink - .88) / .10)))
        gaze = 1 - soft(blink / .69)
        dx, dz = val("lookX") * gaze, val("lookY") * gaze
        write("Pupil." + side, (.032 * dx, .024 * dz, -.006 * sign * dx))
        write(lid, (0, 0, -.14 * (1 - soft((blink - .76) / .12))))
        ear = "Ear." + side
        write(ear, rot=orient(ear, rotation(0, sign * c("ear"))) if c("ear") else ZERO)
        ex, ey, ez = out[ear, "rotation_euler"]
        out[ear, "rotation_euler"] = (ex, ey, ez + radians(0.64))
        out[ear, "Fold"] = (clamp(0.14 + c("fold")),)
        write("EarTip." + side)
        foot = "Foot." + side
        shift = Vector((0, -c("stride"), c("step")))
        angle = rotation(-c("toe"))
        if c("sidestep") or c("splay"):
            # Step along the same stage axis used for props. The foot pivots
            # above its centre, so tipping it changes the height of its sole.
            shift += props.RIGHT * (sign * c("sidestep"))
            angle = Matrix.Rotation(radians(sign * c("splay")), 3, props.FRONT) @ angle
            pivot = rig.data.bones[foot].head_local
            shoe = s.objects[foot]
            bottom = min(angle[2].dot(shoe.location + v.co - pivot) for v in shoe.data.vertices)
            shift.z -= pivot.z + bottom
        write(
            foot,
            basis[foot].transposed() @ shift,
            orient(foot, angle),
        )
        # Rotate in the torso plane, keeping the silhouette broad at high lifts.
        arm = "Arm." + side
        paw = "Paw." + side
        rest = rotation(-22, 0, -18) if sign == 1 else rotation(-34, 0, 28)
        swing = rotation(-c("up"), 0, sign * c("out"))
        rot = rotation(-23) @ swing @ rotation(23) @ rest
        lift = clamp((c("up") - 12) / 50)
        spread = clamp(c("out") / 42)
        extra = Vector((sign * spread * lift * 0.28, -c("reach") - 0.105 * lift, 0.042 * lift))
        write(arm, basis[arm].transposed() @ rotation(-23) @ (extra * 0.33), orient(arm, rot))
        write(
            paw,
            basis[paw].transposed() @ rot.transposed() @ rotation(-23) @ (extra * 0.67),
            orient(paw, rotation(0, sign * c("wave"))),
        )
    solve_paws(out, values)
    return out
