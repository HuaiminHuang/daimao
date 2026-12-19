"""Small stage props with bone ownership and explicit inactive states."""

from math import cos, pi, radians, sin, tau
from types import SimpleNamespace

import bmesh
import bpy
import grass
from mathutils import Euler, Matrix, Vector
from repertoire import STAGE_ACTS

RIGHT = Vector((cos(radians(28)), sin(radians(28)), 0.0))
FRONT = Vector((RIGHT.y, -RIGHT.x, 0.0))
UP = Vector((0.0, 0.0, 1.0))
FACE = Matrix.Rotation(radians(28), 3, "Z")
PLATE = Matrix.Rotation(radians(90), 3, "X")
DEFS = {
    "Shades": ("Head", (0, -1.068, 2.055)),
    "Glint": ("Shades", (-0.336, -1.144, 2.143)),
    "Score": ("Paw.R", (-0.58, -0.49, 0.971)),
    "Drum": ("Root", (0, 0, 0)),
    "Gong": ("Paw.R", (-0.58, -0.49, 0.971)),
    "Beater.R": ("Paw.R", (-0.58, -0.49, 0.971)),
    "Beater.L": ("Paw.L", (0.58, -0.49, 0.971)),
    "Confetti": ("Root", (0, 0, 0)),
    "Snapshot": ("Root", (0, 0, 0)),
    "Shutter": ("Root", (0, 0, 0)),
    "Butterfly": ("Root", (0, 0, 0)),
    "Wing.L": ("Butterfly", (0, 0, 0)),
    "Wing.R": ("Butterfly", (0, 0, 0)),
    "Ledge": ("Root", (0, .025, 0)),
    **grass.JOINTS,
    **{k: value for act in STAGE_ACTS for k, value in act.JOINTS.items()},
}

# Each tier is specified by inset, corner radius, bottom, depth and bevel.
# The portrait lens also uses this profile to hold the lower edge still.
LEDGE = (
    ("Ledge top", 0, .11, -.06, .06, .017),
    ("Ledge inlay", .02, .08, -.066, .012, .003),
    ("Ledge base", .044, .08, -.0965, .035, .01),
)
HALF_WIDTH, HALF_DEPTH, LEDGE_ANGLE = .965, .364, radians(-13)


def ledge_scale(dolly):
    t = max(0, min(1, (dolly-.14)/.53))
    return t*t*(3-2*t)


def stage(x, d, z):
    return RIGHT * x + FRONT * d + UP * z + Vector((0, -0.17, 0))


def coordinates(point):
    delta = point - stage(0, 0, 0)
    return tuple(delta.dot(axis) for axis in (RIGHT, FRONT, UP))


def style(name, rgb, rough=0.47, metal=0.0, glow=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1.0)
    n = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    n.inputs["Base Color"].default_value = m.diffuse_color
    n.inputs["Metallic"].default_value = metal
    n.inputs["Roughness"].default_value = rough
    if glow:
        n.inputs["Emission Color"].default_value = m.diffuse_color
        n.inputs["Emission Strength"].default_value = glow
    return m


def install(rig, attach, control):
    group = bpy.data.collections.new("07  •  Stage props")
    bpy.context.scene.collection.children.link(group)
    for key in DEFS:
        control(rig.pose.bones[key], "Park", 1.0, 0.0, 1.0)
    ink = style("Lacquer • ink", (0.008, 0.008, 0.017), 0.27)
    glass = style("Midnight lenses", (0.012, 0.028, 0.066), 0.21, 0.36)
    gleam = style("Lens edge", (0.075, 0.115, 0.194), 0.24, 0.27)
    light = style("Spotlight", (1.0, 0.886, 0.51), 0.23, 0.25, 0.86)
    vanilla = style("Enamel • bone", (0.998, 0.844, 0.582), 0.4)
    red = style("Vermilion", (0.67, 0.031, 0.025), 0.38)
    cherry = style("Stained wood", (0.418, 0.023, 0.009), 0.41)
    gold = style("Hammered brass", (0.971, 0.467, 0.073), 0.28, 0.68)
    amber = style("Bronze bell", (0.786, 0.263, 0.021), 0.36, 0.65)
    rope = style("Flax", (0.864, 0.587, 0.226), 0.62)
    wood = style("Maple", (0.594, 0.283, 0.078), 0.47)
    black = style("Rosewood", (0.069, 0.018, 0.009), 0.41)
    paper = style("Instant print", (0.93, 0.91, 0.811), 0.67)
    sky = style("Soft sky", (0.19, 0.438, 0.66), 0.53)

    def mesh(name, parent, offset, verts, faces, mat, bevel=0.0, smooth=False):
        data = bpy.data.meshes.new(name)
        data.from_pydata(verts, [], faces)
        data.update()
        bm = bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(data)
        bm.free()
        if smooth:
            for poly in data.polygons:
                poly.use_smooth = len(poly.vertices) == 4
        o = bpy.data.objects.new(name, data)
        group.objects.link(o)
        data.materials.append(mat)
        o.location = Vector(DEFS[parent][1]) + Vector(offset)
        attach(o, parent)
        if bevel:
            mod = o.modifiers.new("Soft bevel", "BEVEL")
            mod.width = bevel
            mod.segments = 3
            mod.limit_method = "ANGLE"
        for k in ("hide_viewport", "hide_render"):
            d = o.driver_add(k).driver
            d.type = "AVERAGE"
            target = d.variables.new().targets[0]
            target.id = rig
            target.data_path = rig.pose.bones[parent].path_from_id() + '["Park"]'
        return o

    def loops(n, count, close=True):
        faces = [
            (i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
            for i in range(count - 1)
            for j in range(n)
        ]
        if close:
            faces.extend((tuple(range(n)), tuple(range(n * (count - 1), n * count))))
        return faces

    def spin(name, parent, loc, rings, mat, orient=None, bevel=0.0, n=48):
        vertices = [
            Vector((r * cos(j * tau / n), r * sin(j * tau / n), z)) for r, z in rings for j in range(n)
        ]
        if orient is not None:
            vertices = [orient @ v for v in vertices]
        return mesh(name, parent, loc, vertices, loops(n, len(rings)), mat, bevel, True)

    def disc(name, parent, loc, r, h, mat):
        return spin(name, parent, loc, [(r, -h / 2), (r, h / 2)], mat, PLATE, min(0.012, h * 0.23), 64)

    def ellipsoid(name, parent, loc, radii, mat):
        n, rings = 32, 16
        x, y, z = radii
        verts = [(x * sin(a) * cos(b), y * sin(a) * sin(b), z * cos(a))
                 for a in (pi * i/rings for i in range(1, rings))
                 for b in (tau * j/n for j in range(n))]
        faces = loops(n, rings - 1, False)
        for pole, offset in ((z, 0), (-z, len(verts) - n)):
            faces.extend((offset + i, offset + (i+1) % n, len(verts)) for i in range(n))
            verts.append((0, 0, pole))
        obj = mesh(name, parent, loc, verts, faces, mat)
        for poly in obj.data.polygons:
            poly.use_smooth = True
        return obj

    def bar(name, parent, start, end, r, mat):
        a, b = Vector(start), Vector(end)
        return spin(
            name,
            parent,
            a,
            [(r, 0), (r, (b - a).length)],
            mat,
            (b - a).to_track_quat("Z", "Y").to_matrix(),
            r * 0.34,
            16,
        )

    def shape(name, parent, loc, outline, depth, mat, e=0.004):
        return mesh(
            name,
            parent,
            loc,
            [(x, y, z) for y in (-depth / 2, depth / 2) for x, z in outline],
            loops(len(outline), 2),
            mat,
            e,
        )

    def star(name, parent, loc, r, mat):
        edge = [
            (
                (1 if j % 2 == 0 else 0.25) * r * cos(j * pi / 4),
                1.32 * (1 if j % 2 == 0 else 0.25) * r * sin(j * pi / 4),
            )
            for j in range(8)
        ]
        return shape(name, parent, loc, edge, 0.022, mat, 0.003)

    def rounded(rx, rz):
        def f(x):
            return (1 if x >= 0 else -1) * abs(x) ** 0.76

        return [
            (rx * f(cos(t)) * (1 + 0.1 * f(sin(t))), rz * f(sin(t)))
            for t in (i * tau / 48 for i in range(48))
        ]

    grass.install(rig, mesh, loops, style)
    tools = SimpleNamespace(style=style, mesh=mesh, loops=loops, spin=spin, disc=disc,
                            bar=bar, shape=shape, star=star, ellipsoid=ellipsoid)
    for act in STAGE_ACTS:
        act.install(tools)

    # Horizontal parallel edges give the low shot a visible vanishing point,
    # even on a transparent desktop. The top stays at the contact plane.
    layers = (
        style("Ledge • violet", (.135, .16, .44), .44),
        style("Ledge • gilt", (.85, .49, .14), .34, .35, .15),
        style("Ledge • underside", (.042, .058, .19), .44),
    )
    orientation = Matrix.Rotation(LEDGE_ANGLE, 3, "Z")
    for (name, inset, radius, bottom, height, bevel), mat in zip(LEDGE, layers):
        rim = []
        for index, (dx, dy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for step in range(9):
                angle = pi/2 * (index + step/8)
                rim.append(((HALF_WIDTH - inset - radius)*dx + radius*cos(angle),
                            (HALF_DEPTH - inset - radius)*dy + radius*sin(angle)))
        vertices = [orientation @ Vector((x, y, z)) for z in (bottom, bottom+height) for x, y in rim]
        mesh(name, "Ledge", (0, 0, 0), vertices, loops(len(rim), 2), mat, bevel)

    # One paper frame with a real through-hole. A blue panel slides down
    # inside its perimeter, revealing the animated face from the ears down.
    def window(x, bottom, top):
        return [(-x, bottom), (x, bottom), (x, top), (-x, top)]

    outer = window(1.393, -1.505, 1.505)
    inner = window(1.242, -1.044, 1.354)
    verts = [
        (x, y, z)
        for contour, y in [(outer, -0.033), (inner, -0.033), (inner, 0.033), (outer, 0.033)]
        for x, z in contour
    ]
    mesh(
        "Print",
        "Snapshot",
        (0, 0, 0),
        verts,
        [tuple(i % 16 for i in face) for face in loops(4, 5, False)],
        paper,
        0.017,
    )
    shape("Slide", "Shutter", (0, 0, 0), window(1.265, -1.218, 1.218), 0.033, sky, 0.008)
    heart = []
    for j in range(48):
        t = tau * j / 48
        heart.append(
            (
                0.0082 * 16 * sin(t) ** 3,
                0.0082 * (13 * cos(t) - 5 * cos(2 * t) - 2 * cos(3 * t) - cos(4 * t)),
            )
        )
    shape("Heart", "Snapshot", (0.984, -0.039, -1.247), heart, 0.023, red)
    for i, w in enumerate((0.397, 0.227)):
        shape(
            "Ink", "Snapshot", (-1.19 + w, -0.04, -1.202 - 0.123 * i), window(w, -0.026, 0.026), 0.016, sky
        )
    for i, x in enumerate([-0.055, 0.072, 0.199]):
        disc("Album stamp", "Snapshot", (x, -0.043, -1.274), 0.036, 0.02, gold)
    for side, sign in (("L", 1), ("R", -1)):
        x = 0.254 * sign
        shape("Frame." + side, "Shades", (x, 0, 0), rounded(0.25, 0.209), 0.078, ink, 0.018)
        shape("Lens." + side, "Shades", (x, -0.044, 0), rounded(0.212, 0.167), 0.026, glass, 0.009)
        shape(
            "Reflection." + side,
            "Shades",
            (x, -0.059, 0.013),
            [(-0.174, -0.073), (-0.132, -0.127), (0.084, 0.136), (0.011, 0.145)],
            0.009,
            gleam,
            0.003,
        )
        disc("Pin." + side, "Shades", (sign * 0.465, -0.043, 0.092), 0.017, 0.016, gold)
        bar(
            "Temple." + side,
            "Shades",
            (sign * 0.471, 0.012, 0.09),
            (sign * 0.587, 0.326, 0.042),
            0.029,
            ink,
        )
    bar("Bridge", "Shades", (-0.08, -0.009, 0.013), (0.08, -0.009, 0.013), 0.047, ink)
    star("Flash", "Glint", (0, 0, 0), 0.132, light)
    star("Flash small", "Glint", (-0.123, 0.001, -0.121), 0.042, light)
    bar("Score grip", "Score", (0, 0, -0.273), (0, 0, 0.56), 0.053, cherry)
    disc("Score disc", "Score", (0, 0, 0.712), 0.398, 0.084, red)
    disc("Score face", "Score", (0, -0.041, 0.712), 0.324, 0.03, vanilla)
    shape(
        "One",
        "Score",
        (-0.123, -0.066, 0.712),
        [
            (-0.092, 0.093),
            (-0.015, 0.173),
            (0.04, 0.173),
            (0.04, -0.174),
            (-0.03, -0.174),
            (-0.03, 0.078),
            (-0.062, 0.048),
        ],
        0.021,
        red,
    )
    radius = 0.032
    path = [Vector((0.097 * cos(t), -0.067, 0.148 * sin(t))) for t in (j * tau / 40 for j in range(40))]
    verts = [
        p
        + Vector(
            (
                radius * cos(k * tau / 12) * cos(i * tau / 40),
                radius * sin(k * tau / 12),
                radius * cos(k * tau / 12) * sin(i * tau / 40),
            )
        )
        for i, p in enumerate(path)
        for k in range(12)
    ]
    mesh(
        "Zero",
        "Score",
        (0.107, 0, 0.712),
        verts,
        [tuple(x % 480 for x in quad) for quad in loops(12, 41, False)],
        red,
        0,
        True,
    )
    # The gentle barrel shape is laced all the way around for side views.
    spin(
        "Shell",
        "Drum",
        (0, 0, 0),
        [(0.44, 0.053), (0.507, 0.13), (0.542, 0.38), (0.508, 0.67), (0.465, 0.745)],
        cherry,
        bevel=0.012,
    )
    for i, z in enumerate([0.098, 0.67]):
        spin(
            "Taiko binding " + str(i),
            "Drum",
            (0, 0, z),
            [(0.526, -0.05), (0.535, 0), (0.526, 0.05)],
            black,
            bevel=0.01,
        )
    spin(
        "Skin",
        "Drum",
        (0, 0, 0.754),
        [(0.518, -0.049), (0.526, 0.006), (0.492, 0.021)],
        vanilla,
        bevel=0.008,
    )
    for i in range(20):
        p = i * tau / 20
        a, b = p + pi / 20, p + pi / 10

        def ring(t, z, r):
            return (r * cos(t), r * sin(t), z)

        bar("Lace", "Drum", ring(p, 0.145, 0.525), ring(a, 0.63, 0.548), 0.014, rope)
        bar("Lace", "Drum", ring(a, 0.63, 0.548), ring(b, 0.145, 0.525), 0.014, rope)
        bar("Stud", "Drum", ring(p, 0.679, 0.522), ring(p, 0.679, 0.558), 0.025, gold)
    for side in "LR":
        bone = "Beater." + side
        bar("Handle." + side, bone, (0, 0, -0.24), (0, 0, 0.553), 0.037, wood)
        bar("Wrapping." + side, bone, (0, 0, 0.397), (0, 0, 0.52), 0.043, red)
        spin(
            "Mallet." + side,
            bone,
            (0, 0, 0.56),
            [
                (0.034, -0.074),
                (0.067, -0.058),
                (0.081, -0.019),
                (0.081, 0.019),
                (0.067, 0.058),
                (0.034, 0.074),
            ],
            vanilla,
            bevel=0.009,
            n=24,
        )
    for i in (-1, 1):
        bar("Cord", "Gong", (i * 0.034, 0, 0.02), (i * 0.19, 0, -0.358), 0.023, red)
    spin(
        "Bronze",
        "Gong",
        (0, 0, -0.696),
        [
            (0.421, -0.06),
            (0.448, 0.02),
            (0.43, 0.06),
            (0.394, 0.025),
            (0.306, 0.044),
            (0.231, 0.071),
            (0.128, 0.08),
        ],
        gold,
        PLATE,
        0.008,
        72,
    )
    disc("Gong band", "Gong", (0, -0.07, -0.696), 0.235, 0.019, amber)
    spin(
        "Boss",
        "Gong",
        (0, -0.087, -0.696),
        [(0.135, 0), (0.131, 0.025), (0.088, 0.053), (0.052, 0.058)],
        gold,
        PLATE,
        0.005,
    )
    for i, (x, z, r) in enumerate(
        [
            (-1.22, 0.91, 0.082),
            (-1.39, 0.56, 0.041),
            (-1.21, -0.18, 0.05),
            (0.91, 1.18, 0.06),
            (1.32, 0.72, 0.109),
            (1.48, 0.28, 0.054),
            (1.17, -0.31, 0.06),
        ]
    ):
        star("Star." + str(i), "Confetti", (x, 0.02, z), r, light if i % 2 else gold)

    # A palm-sized visitor. The hinges, the enameled wing patterns and the
    # antennae all live on the rig, so the prop also works in profile.
    cinnamon = style("Butterfly • rim", (0.173, 0.026, 0.041))
    tangerine = style("Butterfly • citrus", (1.0, 0.237, 0.018), glow=0.18)
    honey = style("Butterfly • honey", (1.0, 0.649, 0.084), glow=0.32)
    aqua = style("Butterfly • aqua", (0.086, 0.806, 0.752), glow=0.25)
    spin("Thorax", "Butterfly", (0, -0.017, 0), [
        (0.009, -0.103), (0.027, -0.034), (0.025, 0.045), (0.011, 0.077)
    ], cinnamon, bevel=0.006, n=20)
    disc("Butterfly head", "Butterfly", (0, -0.017, 0.073), 0.033, 0.045, cinnamon)
    for side, sign in (("L", 1), ("R", -1)):
        parent = "Wing." + side
        tip = (sign * 0.062, -0.017, 0.153)
        bar("Feeler." + side, "Butterfly", (0, -0.017, 0.08), tip, 0.005, cinnamon)
        disc("Feeler tip." + side, "Butterfly", tip, 0.013, 0.014, honey)
        for label, panel, center, colour in (
            ("Forewing", [(0.009, -0.025), (0.031, 0.081), (0.105, 0.168), (0.212, 0.202),
                          (0.256, 0.178), (0.261, 0.118), (0.226, 0.031), (0.108, -0.03)],
             (0.128, 0.08), tangerine),
            ("Hindwing", [(0.011, -0.015), (0.148, 0.027), (0.193, -0.044), (0.176, -0.103),
                          (0.12, -0.139), (0.064, -0.123), (0.031, -0.085)],
             (0.103, -0.055), honey),
        ):
            depth = -0.02 if label == "Forewing" else 0.008
            shape(label + "." + side, parent, (0, depth, 0), [(sign*x, z) for x,z in panel],
                  0.02, cinnamon, 0.009)
            x0, z0 = center
            inset = [(sign * (x0 + 0.81 * (x - x0)), z0 + 0.81 * (z - z0)) for x, z in panel]
            shape(label + " enamel." + side, parent, (0, depth - 0.012, 0), inset, 0.009, colour)
        disc("Wing spot." + side, parent, (sign * 0.189, -0.042, 0.125), 0.043, 0.012, honey)
        disc("Wing highlight." + side, parent, (sign * 0.107, -0.042, 0.075), 0.022, 0.011, light)
        disc("Hindwing spot." + side, parent, (sign * 0.121, -0.016, -0.069), 0.03, 0.012, aqua)


def controller(name, out, bone, loc, rot, size):
    out[bone, "location"] = tuple(loc)
    out[bone, "rotation_euler"] = tuple(rot)
    out[bone, "scale"] = (max(0.01, size),) * 3
    out[bone, "Park"] = (float(size < 0.01),)


def v3(name, offset):
    return Vector(DEFS[name][1]) + Vector(offset)


def aim_paw(p, side, sign, v, hood):
    def mix(point, f):
        return p.lerp(point, f)

    if side == "L":
        fit = v("fit")
        p = mix(hood @ Vector((0.651, -1.341, -0.04 + v("rim"))), fit)
        if fit:
            p += hood.to_3x3() @ Vector((.06, -.26, -.10)) * (4 * fit * (1 - fit))
        p = mix(hood @ Vector((1.076, -0.986, 0.055)), v("high"))
        p = mix(
            stage(0.388 - 0.40 * v("strike"), 1.322 + 0.108 * v("strike"), 1.17 - 0.101 * v("strike")),
            v("carry"),
        )
    else:
        p = mix(stage(-1.238, 0.792, 1.36 + 0.105 * v("ten")), v("show"))
        p = mix(stage(-0.591, 1.174, 1.508), v("carry"))
    if v("play"):
        t = v("hit" + side)
        p = mix(stage(-0.055 + sign * (0.755 - 0.097 * t), 1.207, 1.33 - 0.122 * t), v("play"))
    reach = v("holdCard")
    # Lift the glove over the edge before setting it down on the print.
    p = mix(stage(0.735 * sign, 1.607, 1.344 + 0.046 * sign + 0.352 * (1 - reach)), reach)
    if v("offer"):
        if side == "L":
            target = stage(*(v("grip" + axis) / v("offer") for axis in "XDZ"))
            p = mix(target, v("offer"))
        else:
            reach = v("extend")
            p = mix(stage(-.54 - .028 * reach, -.456 + .047 * reach, 1.088 + .052 * reach), v("offer"))
    if weight := v("stage" + side):
        p = mix(stage(*(v("stage" + axis + side) for axis in "XDZ")), weight)
    return p


def pose(out, v, rig, paws):
    bones = rig.data.bones

    def control(name, size, loc=(0, 0, 0), rot=(0, 0, 0)):
        controller(name, out, name, loc, rot, size)

    def absolute(name, size, p, orient, parent):
        b = bones[name]
        tgt = orient @ b.matrix_local.to_3x3()
        m = Matrix.LocRotScale(p, tgt.to_quaternion(), Vector((1, 1, 1)))
        local = b.convert_local_to_pose(
            m, b.matrix_local, parent_matrix=parent, parent_matrix_local=b.parent.matrix_local, invert=True
        )
        control(name, size, local.translation, local.to_euler())

    control(
        "Shades",
        v("shades"),
        (0.298 * (1 - v("shades")), v("rim") - 0.18 * (1 - v("shades")), 0.065 * (1 - v("shades"))),
    )
    control("Glint", v("glint"))
    absolute(
        "Confetti",
        v("burst"),
        stage(-0.08, 1.35 + 0.44 * v("paper"), 1.83),
        FACE,
        bones["Root"].matrix_local,
    )
    absolute("Drum", v("drum"), stage(-0.055, 1.207, 0), FACE, bones["Root"].matrix_local)

    def grip(side):
        return paws[side].translation

    def ry(deg):
        return FACE @ Matrix.Rotation(radians(deg), 3, "Y")

    size = v("butterfly")
    flight = stage(*(v("bug" + axis) / size if size else 0 for axis in "XDZ"))
    position = flight.lerp(grip("R") + UP * 0.38, v("perch"))
    absolute("Butterfly", size, position, ry(v("bugTilt")), bones["Root"].matrix_local)
    for side, sign in (("L", 1), ("R", -1)):
        control("Wing." + side, float(size >= 0.01), rot=(0, -sign * radians(v("flap")), 0))

    control("Ledge", ledge_scale(v("dolly")))
    size = v("grass")
    # Keep the lateral arc independent of pitch as the stem passes horizontal.
    tilt = FACE @ Matrix.Rotation(radians(v("pitch")), 3, "X") @ Matrix.Rotation(radians(v("sweep")), 3, "Y")
    absolute("Reed", size, grip("L"), tilt, paws["L"])
    visible = float(size >= .01)
    control("Plume", visible, rot=(radians(v("bendDepth")), 0, -radians(v("bend"))))
    control("PlumeTip", visible, rot=(radians(v("tipDrop")), 0, -radians(v("tipBend"))))

    center = stage(0, 1.49, 1.614 + 0.523 * v("printLift"))
    angle = ry(v("printTilt"))
    absolute("Snapshot", v("paper"), center, angle, bones["Root"].matrix_local)
    t = v("shutter")
    slide = center + angle @ Vector((0, 0.057, (0.155 - 1.218) * v("paper") + 1.218 * t))
    absolute("Shutter", t, slide, angle, bones["Root"].matrix_local)
    if t >= 0.01:
        out["Shutter", "scale"] = (v("paper"), t, v("paper"))
    absolute("Score", v("ten"), grip("R"), ry(v("flag") - 5), paws["R"])
    absolute("Gong", v("gong"), grip("R"), FACE @ Matrix.Rotation(radians(v("wobble")), 3, "X"), paws["R"])
    for side, sign in [("L", 1), ("R", -1)]:
        gong = side == "L" and v("carry") > 0
        # The raised stick leans slightly out, leaving the muzzle readable.
        angle = -65 - 49 * v("strike") if gong else -sign * (-6 + 137 * v("hit" + side))
        size = v("gong") if gong else v("drum")
        absolute("Beater." + side, size, grip(side), ry(angle), paws[side])

    def place(name, size, point, rot=(0, 0, 0)):
        if size < .01:
            control(name, 0)
            return
        parent = DEFS[name][0]
        basis = bones["Root"].matrix_local if parent == "Root" else paws[parent[-1]]
        orient = FACE @ Euler(tuple(map(radians, rot))).to_matrix()
        absolute(name, size, stage(*point), orient, basis)

    context = SimpleNamespace(v=v, place=place, grip=lambda side: coordinates(grip(side)))
    for act in STAGE_ACTS:
        act.pose(context)
    # An inactive accessory retains one stable pose between performances.
    for name in DEFS:
        if out[name, "Park"][0]:
            out[name, "location"] = (0, 0, 0)
            out[name, "rotation_euler"] = (0, 0, 0)
