"""Bake the moving portrait into the selected rig Action, including the reel."""

from math import atan2, cos, pi, radians, sin, tan

import bpy
from props import HALF_DEPTH, HALF_WIDTH, LEDGE, LEDGE_ANGLE, ledge_scale, stage

SPAN = 4.16
HEIGHT = 1.779
FAR = 768.0
NEAR = 2.72
CHANNELS = ("CameraX", "CameraY", "CameraZ", "Elevation", "Lens", "Projection", "Focus", "FStop",
            "Bounce", "ChinFill", "PlumeRim", "Azimuth")
projection = {}


def lower_edge(dolly, distance, height):
    """Lowest ray tangent to the ledge as the viewpoint passes floor level."""
    k = ledge_scale(dolly)
    angle = radians(28) - LEDGE_ANGLE
    center = distance + .195 * cos(radians(28))
    rays = []
    for _, inset, radius, bottom, _, bevel in LEDGE:
        reach = ((HALF_WIDTH - inset - radius) * sin(angle)
                 + (HALF_DEPTH - inset - radius) * cos(angle) + radius)
        # Bevel endpoints and 45-degree tangent, on both near and far edges.
        for dx, dz in ((0, 1), (.293, .293), (1, 0)):
            for side in (-1, 1):
                z = k * (bottom + dz * bevel)
                d = center + side * k * (reach - dx * bevel)
                rays.append(atan2(z-height, d))
    return min(rays)


def framing(dolly):
    """Level the orthographic view, then bring the lens in from near-parallel rays.

    Travel in reciprocal distance: the parallax grows steadily, including at
    the handoff. Match the projection of the floor, so the feet stay planted.
    """
    if dolly <= .16:
        v = min(1, dolly / .11)
        level = v**2 * (3 - 2 * v)
        hitch = min(1, max(0, (dolly - .11) / .024))
        d = 8 + (FAR - 8) * hitch
        height = HEIGHT + .55 * (1 - level)
        tilt = atan2(HEIGHT - height, d)
        lens = 50 + (36 * FAR / SPAN - 50) * hitch
        mode = "ORTHO"
    else:
        u = max(0, (dolly - .19) / .81)
        d = 1 / ((1 - u) / FAR + u / NEAR)
        height = HEIGHT - (HEIGHT + .865) * u
        tilt = atan2(HEIGHT + (1.47 - HEIGHT) * u**2 - height, d)
        lens = 36 * HEIGHT / (SPAN * tan(tilt - lower_edge(dolly, d, height)))
        mode = "PERSP"
    # Keep the eyes sharp and soften only the closest part of the seed head.
    aperture = .72 + 52 * (1 - dolly)**2
    light = dolly**1.6
    return (*stage(0, d, height), pi/2 + tilt, lens, projection[mode], float(dolly > .5), aperture,
            21 + 18 * dolly**2, 92 * light, 127 * light, radians(28))


def orbit(v):
    """Orbit a point on the stage while holding the framing at its depth."""
    w = v("shot")
    u = max(0, (w - .16)/.84)
    angle = radians(v("orbit"))
    tilt = (1-w) * atan2(.55, 8) + radians(v("overhead"))
    # Match the fixed orthographic gate on the far rail. Only start
    # changing width once the camera has switched to perspective.
    width = SPAN + (v("span") / w - SPAN) * u*u*(3 - 2*u)
    d = 1 / ((1-u)/FAR + u*w/v("distance"))
    mode = "PERSP" if w > .13 else "ORTHO"
    # The orthographic camera can move freely along its viewing ray. Travel
    # out before the lens takes over to keep the first perspective step tiny.
    if w <= .11:
        d = (8**2 + .55**2)**.5 * (1-w/.11) + FAR * w/.11
    lens = 50 if w <= .11 else 36*d/width
    target = stage(v("centerX"), v("centerD"), HEIGHT*(1-w) + v("centerZ"))
    extent = d*cos(tilt)
    origin = target + stage(sin(angle)*extent, cos(angle)*extent, d*sin(tilt)) - stage(0, 0, 0)
    return (*origin, pi/2 - tilt, lens, projection[mode], 0, 52.72, 21, 0, 0, radians(28)+angle)


def install(camera, rig, control):
    # The native drivers work with auto-execution disabled and keep the camera
    # in sync when an animator selects a different Action in the Dope Sheet.
    data = camera.data
    projection.update({i.identifier: i.value for i in data.bl_rna.properties["type"].enum_items})
    data.ortho_scale = SPAN
    scene = rig.users_scene[0]
    data.dof.focus_object = scene.objects["Face"]
    assert data.sensor_width == 36 and data.clip_end > FAR + 5
    assert abs(camera.rotation_euler.z - radians(28)) < .00001
    root = rig.pose.bones["Root"]

    def softbox(name, position, size, color):
        lamp = bpy.data.lights.new(name, scene.objects["Fill"].data.type)
        obj = bpy.data.objects.new(name, lamp)
        scene.objects["Fill"].users_collection[0].objects.link(obj)
        obj.location = stage(*position)
        obj.rotation_euler = (stage(0, .3, 1.7) - obj.location).to_track_quat("-Z", "Y").to_euler()
        lamp.size, lamp.color, lamp.energy = size, color, 0
        return lamp

    paths = (
        (camera, "location", 0), (camera, "location", 1), (camera, "location", 2),
        (camera, "rotation_euler", 0), (data, "lens", -1), (data, "type", -1),
        (data, "dof.use_dof", -1), (data, "dof.aperture_fstop", -1),
        (scene.objects["Bounce"].data, "energy", -1),
        (softbox("Chin fill", (-2.21, 3.1, 1.44), 2.4, (.97, .96, 1)), "energy", -1),
        (softbox("Plume rim", (2.48, -.1, 2.54), 2.3, (.72, .89, 1)), "energy", -1),
        (camera, "rotation_euler", 2),
    )
    for key, value, (obj, path, i) in zip(CHANNELS, framing(0), paths):
        control(root, key, value, -FAR, 10000)
        driver = obj.driver_add(path, i).driver
        driver.type = "AVERAGE"
        target = driver.variables.new().targets[0]
        target.id = rig
        target.data_path = root.path_from_id() + f'["{key}"]'


def pose(out, v):
    shot = orbit(v) if v("shot") else framing(v("dolly"))
    for key, value in zip(CHANNELS, shot):
        out["Root", key] = (value,)
