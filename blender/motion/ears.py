"""Two torsional springs per ear, driven by evaluated head travel in 3D.

All rotations are baked. Root and tip respond to different acceleration,
velocity and stiffness. A cyclic pre-roll solves the periodic initial state.
"""

from math import tanh

import bpy
from mathutils import Euler, Matrix, Vector


def head_frame(row, bones):
    mat = None
    for n in ("Root", "Body", "Head"):
        b = bones[n]
        local = Matrix.LocRotScale(
            Vector(row[n, "location"]), Euler(row[n, "rotation_euler"]), Vector(row[n, "scale"])
        )
        if mat is None:
            mat = b.convert_local_to_pose(local, b.matrix_local)
        else:
            mat = b.convert_local_to_pose(
                local, b.matrix_local, parent_matrix=mat, parent_matrix_local=b.parent.matrix_local
            )
    return mat @ bones["Head"].matrix_local.inverted()


def spring(rows, kind, fps, bisect=False):
    bones = bpy.context.scene.objects["Daimao"].data.bones
    n = len(rows) - 1
    heads = [head_frame(x, bones) for x in rows]
    loop = kind in ("loop", "hold")

    def ix(i):
        return i % n if loop else min(n, max(0, i))

    def smooth(t):
        x = max(0.0, min(1.0, t))
        return x * x * (3 - 2 * x)

    for suffix, side in (("L", 1), ("R", -1)):
        root = "Ear." + suffix
        tip = "EarTip." + suffix
        # A local marker for each ear captures the opposite fore/aft
        # accelerations during yaw, including centrifugal and tangential terms.
        axis = Vector((side * 0.37, 0.162, 0.85)).normalized()
        free = [h @ Vector((side * 0.93, 0.133, 3.43)) for h in heads]
        gravity = Vector((0.0, 0.0, -9.81))
        load = []
        for i, h in enumerate(heads):
            prev, here, nxt = free[ix(i - 1)], free[ix(i)], free[ix(i + 1)]
            accel = (prev + nxt - 2 * here) * (fps * fps)
            velocity = (nxt - prev) * (0.5 * fps)
            inv = h.to_3x3().normalized().transposed()
            force = inv @ (-accel - 1.85 * velocity + gravity) - gravity
            torque = axis.cross(force) / .68
            # The thin base yields more in the fore/aft direction. Ease off
            # for large impulses so a turn or a landing cannot snap the tips.
            torque.x *= 1 + .37 / (1 + (torque.x/40)**2)
            load.append(torque)
        omega = 16.4 if side == 1 else 15.8
        omega2 = 20.9 if side == 1 else 19.9
        x = Vector()
        v = Vector()
        y = Vector()
        w = Vector()
        states = []

        def limited(x, a):
            return Vector(
                (a * tanh(x.x / a), a * 0.74 * tanh(x.y / (a * 0.74)), a * 0.46 * tanh(x.z / (a * 0.46)))
            )

        def forces(i, load=load):
            return 0.17 * load[ix(i - 1)] + 0.66 * load[ix(i)] + 0.17 * load[ix(i + 1)]

        for i in range(-n * 3 if loop else 0, n + 1):
            if i >= 0:
                states.append((limited(x, 0.195), limited(y, 0.27)))
            a, b = forces(i), forces(i + 1)
            # Semi-implicit integration. The end of the ear bends further
            # as the stiffer lower portion begins to return to equilibrium.
            dt = 1 / (fps * 6.0)
            for step in range(6):
                torque = a.lerp(b, (step + 0.5) / 6)
                dd = 0.76 * torque - 2 * 0.49 * omega * v - omega**2 * x
                tipdd = 1.17 * torque - 0.36 * dd - 2 * 0.43 * omega2 * w - omega2**2 * y
                v += dt * dd
                x += dt * v
                w += dt * tipdd
                y += dt * w
        # The player can leave a work/drag loop after either planted step.
        # Return to the shared ear pose there as well as at the wrap.
        period = n // 2 if bisect else n
        fade = 7 * fps / 24
        for f, row in enumerate(rows):
            for j, name in enumerate((root, tip)):
                angle = states[f][j].copy()
                if loop:
                    # Keep equal endpoint velocity while returning to the shared
                    # pose. Subtract a smooth local offset, never reset velocity.
                    closest = round(f / period) * period
                    weight = 1 - smooth(abs(f - closest) / min(period / 2, fade))
                    angle -= states[closest][j] * weight
                else:
                    angle *= smooth(f / (3 * fps / 24)) * smooth((n - f) / min(fade, n / 3))
                if f % period == 0:
                    continue
                a = bones[name].matrix_local.to_3x3()
                delta = a.transposed() @ Euler(angle).to_matrix() @ a
                row[name, "rotation_euler"] = tuple(
                    (delta @ Euler(row[name, "rotation_euler"]).to_matrix()).to_euler()
                )
