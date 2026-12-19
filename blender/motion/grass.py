"""A bristled foxtail with a hand grip, flexible spike and separately lagging tip."""

from math import cos, pi, sin, tau
from random import Random

from mathutils import Matrix, Vector

JOINTS = {
    "Reed": ("Paw.L", (.58, -.49, .971)),
    "Plume": ("Reed", (.58, -.49, 2.106)),
    "PlumeTip": ("Plume", (.58, -.49, 2.45)),
}


def install(rig, mesh, loops, style):
    stem = style("Foxtail • stem", (.21, .42, .048), .61)
    leaf = style("Foxtail • blade", (.39, .68, .068), .54)
    seed = style("Foxtail • green gold", (.54, .73, .082), .67, glow=.20)
    lime = style("Foxtail • lime", (.50, .63, .117), .74, glow=.112)
    silk = style("Foxtail • silk", (.74, .82, .65), .73, glow=.112)
    ivory = style("Foxtail • sunlit tips", (.78, .83, .71), .68, glow=.14)

    def center(z):
        return .05 * sin(pi * z / 1.135)

    verts = []
    for i in range(33):
        z = -.39 + 1.537 * i / 32
        r = .026 - .009 * i / 32
        for j in range(12):
            a = j * tau / 12
            verts.append((center(z) + r * cos(a), r * sin(a), z))
    mesh("Stem", "Reed", (0, 0, 0), verts, loops(12, 33), stem, smooth=True)
    for side, sign, height in (("L", 1, .34), ("R", -1, .49)):
        verts = []
        for i in range(17):
            t = i / 16
            z = height + .3 * t - .09 * t**3
            w = .039 * sin(pi * t)**.82 + .002
            x = center(z) + sign * (.18 * t**1.4 + .007)
            y = -.029 * sin(pi * t)
            for dx, dy in ((0, -.012), (w, 0), (0, .009), (-w, 0)):
                verts.append((x + dx, y + dy, z))
        mesh("Blade." + side, "Reed", (0, 0, 0), verts, loops(4, 17), leaf, smooth=True)

    def bend(obj):
        # A continuous falloff across the two joints keeps the fine awns
        # anchored to the same moving section of the seed head.
        obj.parent_type = "OBJECT"
        obj.parent_bone = ""
        obj.matrix_parent_inverse = Matrix.Identity(4)
        low, high = (obj.vertex_groups.new(name=n) for n in ("Plume", "PlumeTip"))
        for v in obj.data.vertices:
            t = max(0, min(1, (v.co.z - .112) / .477))
            w = t * t * (3 - 2 * t)
            low.add([v.index], 1 - w, "REPLACE")
            high.add([v.index], w, "REPLACE")
        mod = obj.modifiers.new("Plume flex", "ARMATURE")
        mod.object = rig

    def radius(t):
        return .011 + .076 * max(0, sin(pi * t))**.34 * (1.045 - .12 * t)

    verts = []
    for i in range(41):
        t = i / 40
        for j in range(24):
            a = j * tau / 24
            verts.append((radius(t) * cos(a), radius(t) * sin(a), .672 * t - .012))
    core = mesh("Seed head", "Plume", (0, 0, 0), verts, loops(24, 41), seed, smooth=True)
    bend(core)

    # Phyllotaxis with a repeatable scatter. The geometry is saved in the
    # .blend, so neither animation playback nor rendering uses random sampling.
    rng = Random(133)
    verts, faces, colors = [], [], []
    count = 7600
    for i in range(count):
        t = (i + rng.random()) / count
        angle = i * pi * (3 - 5**.5) + rng.uniform(-.065, .065)
        radial = Vector((cos(angle), sin(angle), 0))
        tangent = Vector((-radial.y, radial.x, 0))
        start = radial * (.91 * radius(t)) + Vector((0, 0, .672 * t - .012))
        length = rng.uniform(.079, .118)
        slope = .58 + .99 * (1 - t) + rng.uniform(-.19, .19)
        axis = radial * sin(slope) + Vector((0, 0, cos(slope)))
        cross = tangent.cross(axis)
        size = rng.uniform(.00067, .0022)
        offset = len(verts)
        for u, r in ((0, size), (.42, size * .61)):
            pos = start + axis * (length * u) + Vector((0, 0, .014 * u * u))
            for j in range(3):
                a = tau * j / 3
                verts.append(pos + (tangent * cos(a) + cross * sin(a)) * r)
        verts.append(start + axis * length + Vector((0, 0, .018)))
        faces.append((offset, offset + 1, offset + 2))
        color = rng.random()
        colors.append(0)
        for j in range(3):
            a, b = offset + j, offset + (j + 1) % 3
            faces.extend(((a, b, b + 3, a + 3), (a + 3, b + 3, offset + 6)))
            colors.extend((int(color > .9), 2 if color + t * .06 > .36 else 1))
    brush = mesh("Awns", "Plume", (0, 0, 0), verts, faces, lime)
    brush.data.materials.append(silk)
    brush.data.materials.append(ivory)
    for poly, material in zip(brush.data.polygons, colors):
        poly.material_index = material
        poly.use_smooth = True
    bend(brush)
