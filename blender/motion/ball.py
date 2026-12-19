"""Two 30 Hz takes with one shared wind-up and a stitched spiral ball."""

from math import cos, pi, sin, sqrt, tau

from performances import arc
from side import ease, pulse

JOINTS = {"Ball": ("Root", (0, 0, 0))}
RADIUS = .246
ORIGIN = (0, 0, 0)


def install(tools):
    seam = tools.style("Ball • piping", (.32, .033, .012), .56)
    colors = (
        tools.style("Ball • persimmon", (.95, .059, .015), .54),
        tools.style("Ball • custard", (1, .81, .43), .58),
        tools.style("Ball • marigold", (1, .36, .018), .51),
    )
    tools.ellipsoid("Ball lining", "Ball", ORIGIN, (.243,) * 3, seam)
    # Inset each panel from its twisting meridians, leaving the dark welt exposed.
    for i in range(6):
        verts = []
        faces = []
        for j in range(33):
            lat = (j / 16 - 1) * (pi / 2 - .13)
            for k in range(13):
                lon = tau * (i + .026 + .948 * k / 12) / 6 + .67 * sin(lat)
                r = RADIUS * cos(lat)
                verts.append((r * cos(lon), r * sin(lon), RADIUS * sin(lat)))
                if j and k:
                    n = len(verts) - 1
                    faces.append((n - 14, n - 13, n, n - 1))
        tools.mesh(f"Ball gore {i}", "Ball", ORIGIN, verts, faces, colors[i % 3], smooth=True)
    for sign in (-1, 1):
        tools.ellipsoid(f"Ball button {sign}", "Ball", (0, 0, sign * .238),
                        (.042, .042, .009), colors[1])


def pose(stage):
    v = stage.v
    stage.place("Ball", v("ballSize"), tuple(v("ball" + a) for a in "XDZ"),
                rot=(19, v("ballRoll"), -12))


RELEASE = (-.62, 1.48, 1.46)
FLOOR = (.75, 1.8, RADIUS)


def _flight(t, duration, start, end):
    x, d, z = (a + (b - a) * t / duration for a, b in zip(start, end))
    return x, d, z + .00435 * t * (duration - t)


def _paths(f, miss):
    """Return ball center, cradle center and extra half-width of the open paws."""
    catch = 122 if miss else 96
    landing = (.99, 1.8, .942) if miss else (.18, 1.48, 1.46)
    if f <= 56:
        point = arc(f, (
            (10, -.18, 1.15, 1.14), (22, -.23, 1.21, 1.28),
            (34, -.32, 1.31, 1.39), (49, -.69, 1.25, .91),
            (54, -.66, 1.42, 1.14), (56, *RELEASE), (58, -.57, 1.5, 1.8),
        ))
        return point, point, 0
    if f >= catch:
        t = f - catch
        absorb = (
            (0, *landing), (5, .97, 1.73, .81), (13, .8, 1.55, 1.08),
            (25, .38, 1.36, 1.36),
        ) if miss else (
            (-2, .14, 1.48, 1.8), (0, *landing), (2, .22, 1.45, 1.15),
            (6, .25, 1.36, .96), (17, .1, 1.32, 1.36),
        )
        point = arc(t, (*absorb, (34, -.12, 1.29, 1.25), (45, -.24, 1.31, 1.34),
                        (62, -.21, 1.19, 1.13), (73, -.19, 1.1, 1.15)))
        return point, point, 0

    follow = ((54, -.66, 1.42, 1.14), (56, *RELEASE), (57, -.596, 1.5, 1.60),
              (60, -.51, 1.53, 1.76),
              (70, -.27, 1.38, 1.38))
    if miss:
        # Close a beat too early, then sweep around the bounce from behind.
        point = (_flight(f - 56, 46, RELEASE, FLOOR) if f <= 102
                 else _flight(f - 102, 28, FLOOR, (1.086, 1.8, RADIUS)))
        cradle = arc(f, (*follow, (86, -.32, 1.24, 1.34), (96, -.27, 1.16, 1.21),
                         (105, .43, 1.21, 1.02), (114, .86, 1.68, 1.04),
                         (122, *landing), (127, .97, 1.73, .81)))
        spread = .18 * pulse(f, 56, 68, 84, 95) + .14 * pulse(f, 96, 108, 112, 122)
    else:
        point = _flight(f - 56, 40, RELEASE, landing)
        cradle = arc(f, (*follow, (81, -.1, 1.32, 1.31), (92, .1, 1.48, 1.75),
                         (95, .16, 1.48, 1.60), (96, *landing), (98, .22, 1.45, 1.15)))
        spread = .19 * pulse(f, 56, 68, 84, 96)
    return point, cradle, spread


def _play(f, miss):
    t = f - (122 if miss else 96)
    guide = ease(f, 1, 13) - ease(t, 64, 78)
    if not guide:
        return {}
    size = ease(f, 12, 22) - ease(t, 48, 61)
    center, cradle, spread = _paths(f, miss)
    roll = 8 - 23 * ease(f, 30, 49) + 7 * min(46 if miss else 40, max(0, f - 56))
    if miss:
        roll += 3 * min(20, max(0, f - 102))
    p = {"ballSize": size, "ballRoll": roll + 13 * ease(t, 0, 9) - 31 * ease(t, 12, 34)}
    p.update(zip(("ballX", "ballD", "ballZ"), center))
    x, d, z = cradle
    width = sqrt((.276 + RADIUS - .006)**2 - .235**2 - .065**2)
    for side, sign in (("L", 1), ("R", -1)):
        p["stage" + side] = guide
        p["stageX" + side] = x + sign * (.293 + size * (width - .293) + spread)
        p["stageD" + side] = d - .065
        p["stageZ" + side] = z - .235

    study = pulse(f, 2, 10, 36, 51)
    dip = pulse(f, 33, 48, 49, 57)
    lift = pulse(f, 47, 59, 64, 79)
    sky = pulse(f, 42, 54, 77, 92)
    down = ease(f, 79, 93) - ease(t, 17, 32)
    chase = pulse(f, 79, 103, 124, 150) if miss else 0
    startle = pulse(f, 89, 98, 103, 114) if miss else 0
    sink = pulse(t, -5, 5, 6, 18)
    relief = pulse(t, 8, 19, 29, 49)
    present = pulse(t, 30, 44, 48, 70)
    shift = -.076 * dip + .055 * down + .081 * chase - .036 * present
    track = -.6 * pulse(f, 18, 39, 54, 75) + (.84 if miss else .42) * (
        ease(f, 58, 80) - ease(t, 7, 25))
    flutter = pulse(f, 52, 63, 64, 74) - .48 * pulse(f, 65, 74, 75, 87)
    p.update(
        lookX=track, lookY=-.73 * study + .97 * sky - .79 * down + .33 * startle,
        blink=pulse(f, 32, 35, 36, 41) + pulse(t, 1, 4, 5, 10) + pulse(t, 50, 53, 54, 59),
        turn=17 * track + 6 * chase, nod=7 * study - 15 * lift - 6 * sky + 10 * down,
        tilt=-5 * dip + 7 * chase - 6 * present, lean=4 * dip - 4 * lift + 4 * sink,
        mouth=.28 * sky + .66 * startle + .32 * relief, mood=relief - .65 * startle,
        rise=-.096 * dip + .071 * lift - .084 * sink + .035 * relief - .038 * chase,
        squash=.48 * dip - .24 * lift + .5 * sink, breath=.5 * relief,
        sway=shift, bank=36 * shift, twist=8 * track, tie=8 * flutter - 6 * sink,
        earL=10 * flutter + 9 * startle - 7 * sink + 5 * present,
        earR=7 * flutter - 8 * startle - 10 * sink + 6 * relief,
        foldL=.31 * dip + .34 * sink, foldR=.22 * dip + .38 * chase,
    )
    for side, beats in (("L", (41, 91, 111) if miss else (41,)), ("R", (101, 137) if miss else (81,))):
        lift_foot = sum(pulse(f, b, b + 4, b + 4, b + 9) for b in beats)
        p["step" + side] = .067 * lift_foot
        p["toe" + side] = 5 * lift_foot
        p["stride" + side] = .042 * lift_foot
    return p


CLIPS = {
    "Toss": (176, "once", lambda f: _play(f, False)),
    "Fumble": (211, "once", lambda f: _play(f, True)),
}
_START = ((22, "双爪托球"), (49, "沉身蓄力"), (56, "送球离爪"), (76, "仰望球顶"))
MARKS = {
    "Toss": (*_START, (96, "合爪接住"), (102, "屈身卸力"), (140, "捧球亮相")),
    "Fumble": (*_START, (96, "扑空"), (102, "触地弹起"), (116, "追上反弹"),
               (122, "兜住球"), (147, "缓过神"), (166, "捧球亮相")),
}
