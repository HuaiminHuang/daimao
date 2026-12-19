"""Small discoveries and stage performances. All cue times are zero-based at 30 Hz."""

from math import cos, pi, sin, tau

from side import pulse


def arc(t, points):
    """Cubic path through timed 3D marks. Carry speed through a passing mark,
    but stop an axis at its local extremum to keep the paw inside the arc.
    """
    if t <= points[0][0]:
        return points[0][1:]
    if t >= points[-1][0]:
        return points[-1][1:]

    def tangent(i, j):
        if i == 0 or i == len(points) - 1:
            return 0
        a, b, c = points[i - 1:i + 2]
        left = (b[j] - a[j]) / (b[0] - a[0])
        right = (c[j] - b[j]) / (c[0] - b[0])
        return 2 * left * right / (left + right) if left * right > 0 else 0

    i = next(i for i in range(len(points) - 1) if t < points[i + 1][0])
    a, b = points[i:i + 2]
    dt = b[0] - a[0]
    u = (t - a[0]) / dt
    v = 1 - u
    return tuple(
        a[j] if a[j] == b[j] else
        (1 + 2 * u) * v**2 * a[j] + (1 + 2 * v) * u**2 * b[j]
        + u * v * dt * (v * tangent(i, j) - u * tangent(i + 1, j))
        for j in range(1, len(a))
    )


def guide(pose, side, weight, point):
    """Hand a free paw to a moving mark in hood space, then back to its FK swing."""
    pose["guide" + side] = weight
    if weight:
        for axis, coord in zip("XYZ", point):
            pose["paw" + axis + side] = coord


def listen(f):
    # A sound to the left. The near ear and gaze catch it a beat before the body.
    hear = pulse(f, 0, 4, 25, 31)
    check = pulse(f, 3, 14, 25, 43)
    incline = pulse(f, 7, 19, 27, 46)
    question = pulse(f, 21, 26, 26, 33)
    flick = pulse(f, 0, 4, 4, 10) - 0.36 * pulse(f, 6, 10, 10, 17)
    release = pulse(f, 30, 35, 35, 48)
    settle = pulse(f, 39, 45, 45, 54)
    return dict(
        lookX=-0.92 * hear, lookY=0.5 * question,
        turn=-22 * check + 3 * settle, tilt=-12 * incline + 4 * question,
        nod=-5 * check - 6 * question + 5 * release,
        blink=pulse(f, 30, 33, 34, 38), mouth=0.21 * question,
        lean=3.6 * check, sway=-0.069 * incline, twist=-8 * check,
        rise=0.037 * check - 0.043 * release, peek=0.044 * incline,
        earR=-8 * flick + 4 * release, earL=9 * incline + 5 * flick - 4 * settle,
        foldL=0.37 * incline, foldR=0.08 * release,
        upL=-12 * check, upR=9 * check + 7 * question,
        outL=5 * incline, outR=13 * check, tie=6 * release, flick=-7 * incline,
    )


def rub(f):
    # A sleepy double rub. The hood yields, then springs back as the paw falls.
    heavy = pulse(f, 0, 12, 40, 53)
    lift = pulse(f, 6, 19, 39, 56)
    rubs = sin(tau * (f - 18) / 11) * pulse(f, 14, 19, 37, 43)
    wake = pulse(f, 41, 49, 49, 60)
    relax = pulse(f, 48, 55, 55, 66)
    p = dict(
        blink=0.45 * heavy + 0.55 * pulse(f, 9, 15, 41, 49) + 0.84 * pulse(f, 52, 55, 56, 61),
        lookY=-0.49 * heavy + 0.34 * wake, mood=-0.25 * heavy,
        mouth=0.3 * pulse(f, 0, 13, 18, 31),
        tilt=11 * lift - 3.0 * rubs - 4 * relax, turn=5 * lift,
        nod=10 * heavy + 2 * rubs - 7 * wake, chin=-0.033 * heavy,
        sway=0.042 * lift, rise=-0.061 * heavy + 0.025 * wake - 0.012 * relax,
        lean=6 * heavy, squash=0.35 * heavy, breath=0.38 * wake,
        upL=35 * lift, outL=8 * lift, waveL=14 * rubs, upR=-16 * heavy, outR=6 * lift,
        earL=11 * lift + 4 * rubs - 5 * wake, earR=7 * heavy + 5 * relax,
        foldL=0.36 * lift, foldR=0.18 * heavy, tie=-5 * lift + 6 * wake,
    )
    # Reach *out*, then up, rather than interpolating through the chin.
    x, y, z = arc(f, (
        (4, .29, -.64, -1.21), (10, .39, -1.16, -.88), (15, .36, -1.364, -.23),
        (18, .33, -1.35, .015), (41, .33, -1.35, .015),
        (48, .46, -1.28, -.64), (54, .39, -.98, -1.12), (59, .29, -.64, -1.23),
    ))
    guide(p, "L", pulse(f, 1, 7, 54, 61), (x + .115 * rubs, y, z + .062 * rubs))
    return p


def peekaboo(f):
    # One paw peels away to peek. Both close again before the reveal.
    hide = pulse(f, 6, 17, 46, 61)
    peep = pulse(f, 20, 28, 36, 43)
    blink = pulse(f, 9, 14, 48, 55) - peep
    lean = pulse(f, 2, 16, 42, 57)
    bloom = pulse(f, 47, 57, 60, 72)
    settle = pulse(f, 57, 65, 65, 78)
    p = dict(
        blink=blink, winkL=peep, lookX=-0.72 * peep, lookY=0.34 * peep,
        mood=0.93 * bloom, mouth=0.65 * bloom,
        tilt=-5 * lean - 11 * peep + 9 * bloom, turn=-9 * peep + 4 * bloom,
        nod=12 * lean - 10 * peep - 9 * bloom + 6 * settle,
        rise=-0.105 * lean + 0.042 * peep + 0.05 * bloom - 0.058 * settle,
        lean=5 * lean - 4 * bloom, sway=-0.083 * peep + 0.052 * bloom,
        squash=0.6 * lean - 0.38 * bloom + 0.27 * settle,
        upL=36 * hide + 24 * bloom, upR=29 * hide + 27 * bloom,
        outL=16 * hide + 25 * bloom, outR=19 * hide + 24 * bloom,
        earL=16 * lean - 6 * bloom + 8 * settle, earR=12 * lean - 13 * peep + 6 * settle,
        foldL=0.58 * lean, foldR=0.54 * lean - 0.44 * peep,
        tie=8 * lean - 11 * bloom + 6 * settle, flick=8 * peep,
    )
    # Stagger the two entrances. Keep the peeking wrist on an outside arc
    # all the way to the cheek, even as the head turns into that hand.
    guide(p, "R", pulse(f, 1, 7, 67, 76), arc(f, (
        (3, -.61, -.30, -1.14), (8, -.69, -1.01, -.86), (12, -.53, -1.31, -.32),
        (16, -.359, -1.368, .005), (20, -.359, -1.368, .005),
        (25, -.85, -1.21, -.18), (29, -1.06, -1.04, -.36),
        (35, -1.02, -1.07, -.44), (39, -.71, -1.29, -.21),
        (44, -.359, -1.368, .005), (47, -.359, -1.368, .005),
        (53, -.88, -1.21, .016), (58, -1.29, -.85, -.12), (62, -1.28, -.55, -.55),
        (68, -.89, -.39, -1.07), (74, -.61, -.30, -1.14),
    )))
    guide(p, "L", pulse(f, 2, 8, 66, 75), arc(f, (
        (4, .27, -.63, -1.24), (10, .51, -1.18, -.77), (14, .44, -1.362, -.16),
        (17, .359, -1.368, .059), (48, .359, -1.368, .059),
        (53, .85, -1.19, .123), (57, 1.26, -.78, .156), (61, 1.36, -.68, -.1),
        (67, .86, -.83, -.95), (73, .27, -.63, -1.24),
    )))
    return p


# Timed arcs: wind up at the chest, flick between the cheeks in eight-frame
# accents, open high, trace a low circle and finish with a one-sided salute.
LEAD = (
    (3, 0.52, -0.91, -1.19), (12, 1.02, -0.86, -0.73),
    (20, 0.62, -1.28, -0.22), (27, 0.34, -1.35, -0.76),
    (36, 0.98, -1.01, -0.21), (43, 1.18, -0.74, -0.71),
    (52, 0.87, -0.96, 0.47), (59, 0.93, -0.82, 0.57),
    (68, 1.13, -0.84, -0.31), (76, 0.46, -1.21, -1.06),
    (84, 0.09, -1.45, -0.37), (91, 0.52, -1.36, -0.15),
    (99, 1.12, -0.86, 0.26), (106, 1.26, -0.71, -0.04),
    (116, 0.62, -0.96, -1.01),
)
ANSWER = (
    (1, -0.61, -0.30, -1.14), (6, -0.72, -1.12, -0.79), (11, -0.55, -1.29, -0.13),
    (19, -0.98, -0.83, -0.87), (28, -0.75, -1.21, -0.08),
    (36, -0.49, -1.25, -0.87), (44, -1.26, -0.79, -0.27),
    (53, -0.91, -0.98, 0.53), (61, -0.74, -1.04, 0.32),
    (69, -0.15, -1.46, -0.27), (76, -0.34, -1.22, -0.97),
    (85, -1.19, -0.71, -0.46), (92, -1.12, -0.55, -0.91),
    (100, -0.62, -0.35, -1.31), (114, -0.44, -0.58, -1.07),
)


def dance(f):
    body = pulse(f, 1, 11, 100, 119)
    opening = pulse(f, 0, 6, 6, 11)
    sequence = pulse(f, 4, 11, 36, 45)
    high = pulse(f, 41, 52, 59, 71)
    scoop = pulse(f, 60, 75, 75, 88)
    pose = pulse(f, 83, 98, 104, 118)
    end = pulse(f, 102, 110, 110, 120)
    phase = tau * (f - 7) / 16
    swing = sequence * sin(phase)
    accent = sequence * sin(phase - 0.62)
    bob = sequence * cos(2 * phase)
    p = dict(
        sway=-0.096 * swing + 0.081 * scoop - 0.094 * pose,
        bank=-6 * swing + 4 * high - 7 * pose,
        twist=14 * swing - 13 * scoop + 9 * pose,
        rise=-0.089 * opening - 0.038 * bob + 0.071 * high - 0.084 * scoop + 0.044 * pose - 0.058 * end,
        lean=5 * opening - 5 * high + 7 * scoop - 4 * pose,
        squash=0.56 * opening + 0.38 * bob - 0.46 * high + 0.55 * scoop + 0.41 * end,
        tilt=12.4 * accent - 8 * high + 9 * scoop - 13 * pose + 4 * end,
        turn=-10 * swing + 17 * scoop - 11 * pose,
        nod=8 * opening + 3 * bob - 11 * high + 10 * scoop - 8 * pose + 7 * end,
        blink=pulse(f, 1, 4, 5, 9) + pulse(f, 69, 73, 75, 80),
        winkR=pulse(f, 94, 98, 104, 109),
        lookX=-0.34 * swing + 0.55 * scoop, lookY=0.57 * high - 0.54 * scoop,
        mood=0.88 * body, mouth=0.26 * sequence + 0.71 * high + 0.53 * pose,
        earL=4 * accent + 8 * scoop + 7 * end, earR=-5 * accent - 5 * high + 7 * scoop + 5 * pose,
        foldL=0.27 * scoop, foldR=0.21 * opening + 0.31 * pose,
        tie=-5 * bob - 7 * high + 10 * scoop + 6 * end, flick=11 * accent - 7 * pose,
    )
    for side, off, path in (("L", 7, LEAD), ("R", 15, ANSWER)):
        t = (f - off) % 16
        lift = sin(pi * t / 8) ** 2 if 0 < t < 8 and 7 < f < 39 else 0.0
        kick = pulse(f, 87, 98, 102, 110) if side == "L" else 0.0
        p["step" + side] = 0.135 * lift + 0.154 * kick
        p["stride" + side] = (0.036 - 0.123 * cos(pi * t / 8)) * lift - 0.118 * kick
        p["toe" + side] = 11 * lift - 15 * kick
        p["up" + side] = 14 * body + 27 * high
        p["out" + side] = 17 * body
        guide(p, side, pulse(f, 0, 5, 105, 118), arc(f, path))
    return p


# Wrist yaw across the portrait, pitch toward the viewer and reach. The
# short take shows off a find; the long take offers it for a game of chase.
PRESENT = (
    (0, 28, 24, 0), (11, 10, 18, .1), (20, 2, 12, .14),
    (23, 2, 42, .22), (30, -13.9, 115, .58), (34, -24, 129, .8), (39, -14, 119, .4),
    (46, 5, 28, .09), (56, 27, 24, 0),
)
CHASE = (
    (0, 29, 26, 0), (13, 20, 14, .08), (21, 6, 13, .12), (28, 1, 17, .13),
    (32, -2, 58, .25), (38, -7.8, 119, .59), (46, -34, 139, .99), (54, -10, 140, .83),
    (61, -33, 141, 1), (68, -11, 133, .78), (77, 1, 82, .31),
    (83, 1, 27, .07), (89, -2, 80, .30), (97, -11, 128, .91),
    (105, -30, 141, 1), (113, -8, 133, .91), (122, 0, 69, .52),
    (130, 6, 12, .08), (137, -5, 19, .16), (150, 28, 28, 0),
)

# Place the grip in stage space. Dip the wrist as the stem passes the high
# diagonal, then reach forward with the soft tip below the chin.
OFFER = (
    (0, .58, .72, 1.06), (15, .743, .666, 1.166), (23, .813, .48, 1.063), (30, .875, .192, .831),
    (34, .857, .055, .675), (39, .765, .48, .599), (46, .665, .932, .604),
    (54, .716, .862, .736), (62, .664, .925, .618), (68, .752, .605, .695),
    (76, .855, .015, .74), (83, .87, .28, .982), (90, .871, .038, .71),
    (94, .833, .29, .7), (99, .754, .694, .671), (105, .674, .926, .604),
    (113, .711, .735, .678), (121, .875, .054, .73),
    (130, .757, .456, 1.031), (136, .826, .759, 1.095), (150, .58, .72, 1.06),
)
OFFER_SHORT = (
    (0, .58, .72, 1.06), (14, .784, .63, 1.17), (22, .846, .36, 1.053), (26, .823, .13, .782),
    (28.5, .805, .218, .695), (34, .674, .921, .658), (42, .82, .13, .764),
    (48, .753, .79, 1.13), (56, .58, .72, 1.06),
)

# Eye direction and head turn. On each approach the eyes leave the seed
# head a little before the chin dips to make eye contact with the viewer.
GAZE = (
    (0, 0, 0, 0), (10, .8, .41, 8), (18, .85, .63, 11), (27, .67, .42, 7),
    (32, .63, .11, 5), (37, .38, -.4, 4), (42, -.06, -.61, 2),
    (53, -.06, -.61, 2), (61, -.52, -.78, -3), (65, -.23, -.85, -4),
    (70, .45, -.62, 1), (75, .62, -.19, 5), (83, .8, .61, 9),
    (89, .72, .3, 8), (96, .39, -.57, 5), (102, -.09, -.36, 2),
    (109, -.08, -.34, 2), (116, .49, -.25, 4), (122, .67, .28, 8),
    (130, .5, .43, 6), (139, .43, .09, 4), (150, 0, 0, 0),
)
GAZE_SHORT = (
    (0, 0, 0, 0), (12, .83, .52, 10), (19, .74, .62, 11), (26, .59, .32, 7),
    (29, .37, -.18, 5), (33, -.04, -.45, 2), (36, -.04, -.45, 2),
    (40, .39, -.33, 3), (45, .59, .31, 7), (49, .48, .17, 5), (56, 0, 0, 0),
)


def _stroke(f, short):
    cues = PRESENT if short else CHASE
    end = cues[-1][0]
    stand = pulse(f, 0, 17, end - 16, end)
    offer = pulse(f, 2, 16, end - 16, end)
    grass = pulse(f, 6, 14, 41, 51) if short else pulse(f, 6, 15, end - 16, end - 5)
    anticipation = pulse(f, 0, 5, 5, 12)
    settle = pulse(f, end - 17, end - 10, end - 10, end)
    check = pulse(f, 4, 12, 20, 32)
    look_x, look_y, turn = arc(f, GAZE_SHORT if short else GAZE)
    sweep, pitch, reach = arc(f, cues)
    x, d, z = arc(f, OFFER_SHORT if short else OFFER)
    lag = arc(f - 3.5, cues)[0] - sweep
    trailing = arc(f - 5.5, cues)[0] - sweep
    nod = pulse(f, 27, 33, 34, 42) if short else pulse(f, 61, 69, 70, 81) + pulse(f, 98, 106, 107, 119)
    curious = pulse(f, end - 33, end - 23, end - 17, end - 6)
    glance = pulse(f, 5, 12, 19, 30)
    recover = pulse(f, end - 31, end - 21, end - 16, end - 6)
    blink = pulse(f, 2, 5, 6, 10)
    mouth = .53 * pulse(f, 9, 16, 20, 26 if short else 29)
    # Open the wrist away from the hood as the stem appears and disappears.
    yaw = 8 * (pulse(f, 1, 9, 11, 16) + pulse(f, end - 17, end - 11, end - 10, end - 3))
    roll = 13 * pulse(f, 2, 8, 10, 16) + 17 * pulse(f, end - 18, end - 11, end - 8, end - 2)
    flex = .49 * (arc(f - 4, cues)[1] - pitch)
    tip = -15 + 1.24 * trailing + 4 * cos(f * .44)
    # The tip lags the wrist in two planes. Flatten the arc in front of
    # the chest so the cheek and the lowest edge of the frame stay clear.
    if short:
        dolly = .915 * pulse(f, 1, 22, 37, 55)
        follow = pulse(f, 22, 30, 35, 43)
        meet = pulse(f, 20, 32, 36, 47)
        dip = pulse(f, 26, 34, 35, 42)
        close = pulse(f, 21, 32, 37, 45)
        cross = pulse(f, 28, 32, 36, 42)
        roll += 5.9 * cross + 2 * pulse(f, 27, 30, 33, 36) - .69 * pulse(f, 27, 29, 32, 36)
        flex -= 14 * cross
        drop = 25 * close - 2 * cross
        look_y = .93 * look_y + .18 * meet - .035 * close
        mouth += .46 * pulse(f, 28, 34, 38, 47)
        smile = .67 * pulse(f, 21, 32, 36, 47)
        aside = .043 * pulse(f, 21, 27, 30, 36)
        wink = bow = tilt = 0
    else:
        dolly = pulse(f, 1, 27, 121, 149)
        follow = pulse(f, 26, 40, 68, 79) + pulse(f, 86, 99, 114, 127)
        meet = pulse(f, 25, 43, 67, 83) + pulse(f, 84, 101, 115, 128)
        dip = pulse(f, 59, 66, 68, 76) + pulse(f, 96, 106, 107, 118)
        close = pulse(f, 30, 44, 65, 76) + pulse(f, 90, 100, 114, 121)
        cross = pulse(f, 36, 42, 64, 70) + pulse(f, 95, 101, 108, 114)
        roll += 4.9 * cross + 1.22 * pulse(f, 36, 42, 51, 59)
        roll += .9 * pulse(f, 44, 51, 55, 61) + .97 * pulse(f, 104, 109, 111, 115)
        tip += 6 * (pulse(f, 34, 40, 42, 46) + pulse(f, 94, 99, 102, 105))
        tip += 21 * pulse(f, 52, 56, 58, 62)
        flex -= 16 * cross
        drop = 25 * close - 13.5 * cross
        look_y = .93 * look_y + .18 * meet + .145 * close
        look_y -= .27 * pulse(f, 86, 98, 110, 120) + .044 * pulse(f, 34, 42, 58, 71)
        blink += pulse(f, 74, 77, 78, 82)
        mouth += .56 * pulse(f, 48, 59, 65, 74) + .71 * pulse(f, 109, 119, 125, 137)
        smile = .68 * pulse(f, 29, 43, 65, 79) + .74 * pulse(f, 91, 105, 125, 136)
        aside = 0
        wink = pulse(f, 112, 116, 119, 124)
        bow = 6 * pulse(f, 107, 117, 122, 128)
        tilt = -6 * pulse(f, 102, 116, 118, 124)
    return dict(
        grass=grass, offer=offer, sweep=sweep * offer + yaw, pitch=pitch * offer + roll, extend=reach,
        dolly=dolly, gripX=x * offer, gripD=d * offer, gripZ=z * offer,
        bend=grass * (-10 + .98 * lag + 4 * sin(f * .32)),
        tipBend=grass * tip, tipDrop=grass * (drop + 5 * sin(.32 * f)) - 4 * meet,
        bendDepth=grass * flex - 12 * close + 5 * meet,
        blink=blink, winkR=wink, lookX=look_x, lookY=look_y, turn=turn + 3 * pulse(f, 14, 21, 25, 32),
        mouth=mouth, mood=.19 * offer + smile,
        tilt=2 * glance - 5 * dip - 6 * recover + tilt,
        nod=4 * pulse(f, 1, 5, 5, 11) + 17 * dolly + 20.5 * meet + 3.8 * dip - 3 * recover + bow,
        lean=-19 * stand + 6 * meet, twist=24 * stand - 3 * meet, peek=.042 * meet, chin=.036 * meet,
        sway=-.104 * stand - .018 * meet - .028 * offer - aside, bank=-2 * glance + 2 * meet,
        rise=-.06 * pulse(f, 0, 5, 5, 13) - .01 * stand - .045 * dip - .017 * dolly
             - .043 * pulse(f, end - 15, end - 9, end - 9, end),
        squash=.37 * anticipation - .27 * check + .34 * nod + .23 * settle,
        upL=26 * offer + 12 * reach, outL=24 * offer, upR=-18 * stand, outR=9 * stand,
        earL=-5 * check + 9 * nod + 4 * settle, earR=6 * check - 4 * curious + 6 * settle,
        foldL=.18 * nod, foldR=.22 * curious, tie=7 * nod - 5 * stand, flick=-8 * check + 7 * follow,
    )


# The sweep is defined in wrist space: each stamp addresses a position on
# that curve. On the long take, draw back for a feint before the last offer.
# Eyelids and the small ear accents follow the performance clock.
SHOW = ((0, 0), (5, 5), (22, 14), (39, 20), (53, 26), (69, 33), (80, 36),
        (99, 42), (116, 47), (130, 50), (144, 56))
TEASE = ((0, 0), (5, 5), (23, 17), (44, 27), (69, 43), (80, 50), (101, 63),
         (123, 75), (138, 83), (156, 98), (172, 108), (198, 87), (221, 101),
         (241, 113), (257, 125), (277, 134), (300, 150))
MARKS = {
    "FoxtailIdle": ((26, "发现草穗"), (47, "腕部翻转"), (69, "递到眼前"), (99, "收回端详")),
    "Foxtail": ((23, "眼神追穗"), (44, "露出下巴"), (74, "第一次递近"), (98, "扫过视线"),
                (138, "再挑起"), (172, "假意送出"), (198, "突然抽回"), (228, "再给一次"),
                (246, "眨眼告别")),
}


def foxtail(f, short=False):
    stamp, = arc(f, SHOW if short else TEASE)
    p = _stroke(stamp, short)
    p["blink"] = pulse(f, 2, 5, 6, 10)
    if short:
        encore = pulse(f, 91, 106, 114, 133)
        p["blink"] += pulse(f, 98, 101, 102, 107)
        p["earR"] -= 7 * encore
        p["foldL"] += .14 * encore
        p["tilt"] += 4 * encore
        p["mouth"] += .27 * pulse(f, 105, 112, 115, 124)
    else:
        p["blink"] += pulse(f, 122, 125, 126, 131) + pulse(f, 189, 192, 193, 197)
        bluff = pulse(f, 162, 178, 192, 208)
        # At the reversal blend the authored bend with the delay measured
        # on the performance clock. Roll the wrist down first, then out,
        # so the trailing bristles pass under the chin and around the cheek.
        back = .4 * pulse(f, 166, 173, 197, 204)
        for key, delay, gain in (("bend", 3.5, .98), ("tipBend", 5.5, 1.24)):
            earlier, = arc(f - delay, TEASE)
            p[key] += gain * back * (arc(earlier, CHASE)[0] - arc(stamp - delay, CHASE)[0])
        p["pitch"] += 3.9 * pulse(f, 177, 184, 187, 193)
        p["sweep"] += 2.3 * pulse(f, 179, 187, 189, 196)
        p["earL"] += 9 * bluff
        p["earR"] -= 6 * bluff
        p["foldL"] += .28 * bluff
        p["mouth"] += .38 * pulse(f, 155, 163, 171, 182)
        p["winkR"] = pulse(f, 240, 244, 248, 253)
        p["tilt"] += 3.5 * bluff
        p["flick"] += 8 * pulse(f, 163, 184, 192, 207)
    return p


FLIGHT = (
    (0, -1.72, 1.16, 2.42), (11, -1.19, 1.31, 2.91),
    (23, -0.71, 1.43, 2.48), (32, -1.39, 1.41, 2.25),
    (41, -1.21, 1.37, 2.17), (58, -1.06, 1.3, 1.94),
    (79, -1.1, 1.35, 2.08), (89, -0.82, 1.42, 2.65),
    (98, -0.2, 1.44, 2.54), (106, 0.11, 1.48, 2.26),
    (113, 0.47, 1.47, 2.76), (124, 1.12, 1.32, 2.58),
    (139, 1.77, 1.27, 3.12),
)


def flutter(f):
    follow = pulse(f, 6, 19, 74, 100)
    offer = pulse(f, 17, 39, 79, 102)
    perch = pulse(f, 39, 53, 76, 88)
    careful = pulse(f, 48, 59, 65, 75)
    touch = pulse(f, 92, 106, 107, 117)
    sneeze = pulse(f, 104, 112, 112, 123)
    peek = pulse(f, 110, 125, 129, 150)
    size = pulse(f, 1, 10, 129, 139)
    x, depth, z = arc(f, FLIGHT)
    p = dict(
        butterfly=size, bugX=x * size, bugD=depth * size, bugZ=z * size,
        bugTilt=size * (21 * sin(f * 0.16) * (1 - perch) - 7 * perch),
        flap=size * (32 + 28 * sin(tau * f / 6.5) * (1 - perch) + 14 * perch * cos(tau * f / 19)),
        perch=perch,
        lookX=-0.91 * pulse(f, 1, 6, 81, 100) + 0.91 * pulse(f, 105, 114, 130, 141),
        lookY=0.73 * pulse(f, 4, 9, 21, 40) - 0.29 * perch + 0.67 * pulse(f, 78, 92, 96, 108) + 0.48 * peek,
        turn=-22 * follow + 25 * peek, tilt=-12 * offer + 6 * careful + 10 * peek,
        nod=-10 * follow + 11 * perch - 8 * touch + 19 * sneeze - 12 * peek,
        blink=pulse(f, 61, 65, 67, 72) + pulse(f, 102, 106, 114, 119),
        mouth=0.23 * follow + 0.67 * sneeze + 0.19 * peek, mood=0.91 * careful - 0.39 * sneeze,
        lean=-3 * follow + 5 * careful + 8 * sneeze - 4 * peek, twist=-8 * follow + 13 * peek,
        sway=-0.061 * offer + 0.071 * peek, rise=0.042 * follow - 0.035 * perch - 0.119 * sneeze + 0.044 * peek,
        squash=0.8 * sneeze - 0.3 * peek, breath=0.5 * careful,
        earR=9 * offer - 6 * touch + 12 * sneeze, earL=-4 * follow + 12 * sneeze + 8 * peek,
        foldR=0.18 * careful + 0.49 * sneeze, foldL=0.37 * sneeze + 0.19 * peek,
        tie=13 * sneeze - 8 * peek, flick=9 * offer - 13 * peek,
        upL=-16 * offer + 13 * touch, outL=6 * offer + 13 * sneeze,
        upR=28 * offer - 14 * sneeze, outR=36 * offer, reachR=0.077 * offer,
    )
    guide(p, "R", offer, (-1.16 + 0.084 * careful, -1.053, -0.57 + 0.081 * careful))
    return p


CLIPS = {
    "Listen": (54, "once", listen),
    "Rub": (66, "once", rub),
    "Peekaboo": (78, "once", peekaboo),
    "Dance": (120, "once", dance),
    "FoxtailIdle": (144, "once", lambda f: foxtail(f, True)),
    "Foxtail": (300, "once", foxtail),
    "Flutter": (150, "once", flutter),
}
