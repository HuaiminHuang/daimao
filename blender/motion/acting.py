"""One-shot acting cues, in frames at 30 Hz. MARKS shares the sample's zero origin."""

from math import cos, pi, sin, tau

from performances import arc, guide
from side import pulse


def _breath(f, end):
    return .42 * sin(tau * f / 84) * pulse(f, 0, 13, end - 16, end)


def _path(p, side, f, points):
    # Blend at the low ends of the path. At face height the guide owns the paw.
    a, b = points[0][0], points[-1][0]
    guide(p, side, pulse(f, a, a + 8, b - 9, b), arc(f, points))


def _steps(p, f, beats):
    """Return signed weight transfer. Each beat is (foot, start, end, lift, stride)."""
    weight = 0.
    for side in "LR":
        step = stride = toe = 0.
        for foot, a, b, height, reach in beats:
            if side != foot or not a < f < b:
                continue
            t = pi * (f - a) / (b - a)
            lift = sin(t)**2
            step = height * lift
            stride = (reach - .08 * cos(t)) * lift
            toe = (6 - 11 * cos(t)) * lift
            weight = lift if side == "R" else -lift
        p["step" + side], p["stride" + side], p["toe" + side] = step, stride, toe
    return weight


def _flight(f, apex, half):
    u = (f - apex) / half
    return max(0., 1 - u*u)


def wash(f):
    lick = pulse(f, 16, 23, 25, 32)
    brush = pulse(f, 31, 49, 55, 74)
    comb = pulse(f, 77, 94, 100, 120)
    proud = pulse(f, 113, 127, 132, 149)
    p = dict(
        breath=_breath(f, 150), lookX=.44 * pulse(f, 0, 5, 23, 34) - .58 * pulse(f, 65, 72, 87, 94),
        lookY=-.85 * pulse(f, 2, 9, 29, 40) + .36 * proud,
        mouth=.72 * lick, mood=.68 * proud,
        blink=pulse(f, 35, 42, 59, 69) + pulse(f, 85, 92, 104, 112),
        nod=8 * pulse(f, 5, 16, 28, 39) + 6 * lick + 11 * brush + 7 * comb - 7 * proud,
        tilt=13 * brush - 10 * comb + 4 * proud, turn=8 * lick - 13 * brush + 11 * comb,
        sway=.064 * brush - .048 * comb, lean=5 * lick + 4 * brush + 3 * comb,
        rise=-.057 * lick - .069 * brush - .045 * comb + .042 * proud,
        earL=10 * brush - 4 * proud, earR=8 * comb - 3 * proud,
        foldL=.46 * pulse(f, 45, 53, 57, 68), foldR=.33 * pulse(f, 91, 98, 101, 111),
        waveL=17 * brush, waveR=-12 * comb, flick=7 * (comb - brush),
    )
    _path(p, "L", f, (
        (3, .29, -.64, -1.21), (12, .41, -1.16, -.87), (18, .17, -1.34, -.57),
        (25, .12, -1.32, -.44), (32, .35, -1.38, -.62), (42, .88, -1.12, .08),
        (50, 1.02, -.83, .49), (56, 1.22, -.69, .27), (66, 1.12, -.81, -.54),
        (73, .76, -.82, -1.06), (82, .29, -.64, -1.21),
    ))
    _path(p, "R", f, (
        (69, -.61, -.30, -1.14), (79, -.7, -1.08, -.79), (89, -.82, -1.19, .05),
        (96, -.97, -.94, .39), (104, -1.18, -.78, -.07), (114, -.86, -.96, -.83),
        (125, -.61, -.30, -1.14),
    ))
    return p


def cup_ear(f):
    hear = pulse(f, 1, 6, 52, 63)
    hold = pulse(f, 7, 23, 78, 102)
    incline = pulse(f, 26, 44, 55, 76)
    again = pulse(f, 56, 65, 72, 89)
    release = pulse(f, 84, 96, 97, 113)
    p = dict(
        breath=_breath(f, 114), lookX=-.86 * hear + .47 * again, lookY=.38 * hold,
        nod=-8 * hold + 10 * incline + 6 * release, tilt=-15 * incline + 6 * again,
        turn=-19 * pulse(f, 7, 22, 54, 76) + 7 * again,
        mouth=.28 * pulse(f, 9, 17, 22, 32) + .19 * again, blink=pulse(f, 76, 79, 81, 86),
        rise=.046 * hold - .066 * incline - .04 * release, sway=-.078 * incline,
        twist=-8 * hold, peek=.046 * incline, chin=.026 * again,
        earR=-8 * hear - 5 * again, earL=11 * incline, foldL=.32 * incline,
        tie=5 * release, flick=6 * incline,
    )
    # Hood units: the two .276-radius balls almost touch at .694 separation.
    for side, sign in (("L", 1), ("R", -1)):
        x, y, z = arc(f, ((3, .55, -.59, -1.18), (14, .56, -1.09, -.94),
                         (23, .347, -1.18, -.81), (80, .347, -1.18, -.81),
                         (93, .63, -.99, -1.03), (107, .59, -.57, -1.2)))
        guide(p, side, pulse(f, 3, 13, 93, 107), (sign*x + .1*incline, y, z + .07*again))
    return p


def hesitate(f):
    spot = pulse(f, 0, 6, 39, 49)
    hover = pulse(f, 6, 23, 52, 73)
    miss = pulse(f, 47, 59, 62, 76)
    check = pulse(f, 67, 83, 98, 119)
    puzzled = pulse(f, 88, 96, 104, 127)
    p = dict(
        breath=_breath(f, 132), lookX=.87 * spot + .26 * check - .55 * puzzled,
        lookY=-.37 * hover - .57 * miss - .72 * pulse(f, 64, 71, 96, 112),
        turn=18 * hover + 8 * miss - 8 * puzzled, tilt=-5 * hover + 14 * check,
        nod=5 * hover + 11 * miss + 6 * check - 7 * puzzled,
        mouth=.36 * pulse(f, 54, 62, 67, 75), mood=-.49 * puzzled,
        firefly=pulse(f, 0, 8, 38, 49), sparkle=f if 0 < f < 49 else 0,
        blink=pulse(f, 35, 38, 39, 44) + pulse(f, 103, 107, 108, 113),
        rise=.028 * hover - .091 * miss + .036 * puzzled, lean=7 * miss,
        sway=.07 * hover + .048 * miss - .062 * check, twist=9 * hover,
        earL=-5 * spot + 10 * miss, earR=9 * puzzled, foldR=.28 * puzzled,
        waveL=24 * check, upR=-13 * hover, outR=13 * miss, tie=7 * miss,
    )
    _path(p, "L", f, (
        (5, .29, -.64, -1.21), (16, .6, -1.17, -.93), (25, .72, -1.29, -.49),
        (39, .72, -1.29, -.49), (45, .63, -1.23, -.55), (59, .76, -1.55, -.87),
        (65, .75, -1.54, -.86), (76, .52, -1.45, -.62), (85, .35, -1.39, -.38),
        (98, .42, -1.38, -.45), (111, .58, -1.15, -.94), (125, .29, -.64, -1.21),
    ))
    return p


def hush(f):
    sneak = pulse(f, 4, 23, 40, 62)
    caught = pulse(f, 41, 53, 63, 80)
    shy = pulse(f, 70, 88, 97, 119)
    peek = pulse(f, 95, 105, 111, 126)
    p = dict(
        breath=_breath(f, 126), lookX=-.78 * pulse(f, 0, 6, 36, 43) + .87 * pulse(f, 37, 42, 50, 59),
        lookY=.61 * caught - .93 * shy + .48 * peek,
        turn=-29 * sneak + 8 * caught - 10 * shy, twist=-20 * pulse(f, 7, 27, 49, 77),
        nod=5 * sneak - 9 * caught + 15 * shy - 5 * peek, tilt=-6 * sneak + 11 * shy,
        blink=pulse(f, 13, 17, 19, 24) + pulse(f, 73, 79, 92, 101),
        mouth=.44 * pulse(f, 7, 13, 15, 22) + .33 * caught, mood=.59 * peek,
        rise=-.046 * sneak + .067 * caught - .095 * shy, sway=-.075 * sneak + .049 * shy,
        lean=6 * shy, squash=.39 * shy, upL=-15 * sneak + 10 * caught, outL=15 * caught,
        earL=-8 * caught + 13 * shy, earR=8 * sneak + 11 * shy, foldL=.36 * shy, foldR=.29 * shy,
        flick=-8 * sneak + 5 * shy,
    )
    _path(p, "R", f, (
        (5, -.61, -.3, -1.14), (15, -.62, -1.13, -.81), (24, -.12, -1.36, -.32),
        (44, -.12, -1.36, -.32), (55, -.06, -1.37, -.28), (67, -.08, -1.37, -.31),
        (79, -.52, -1.19, -.79), (91, -.71, -.78, -1.06), (103, -.61, -.3, -1.14),
    ))
    return p


def reach_hop(f):
    first, second = _flight(f, 36, 8), _flight(f, 83, 9)
    gather = pulse(f, 11, 22, 23, 32) + pulse(f, 57, 67, 68, 79)
    land = pulse(f, 39, 48, 49, 58) + pulse(f, 87, 96, 97, 111)
    reach = pulse(f, 23, 35, 39, 50) + pulse(f, 69, 82, 86, 98)
    scan = pulse(f, 1, 7, 41, 54) - pulse(f, 50, 58, 91, 108)
    p = dict(
        breath=_breath(f, 126), jump=.125 * first + .158 * second,
        lookX=-.61 * scan, lookY=.77 * pulse(f, 2, 9, 92, 106),
        tilt=8 * scan - 4 * land, turn=-11 * scan, nod=-6 * abs(scan) - 7 * reach + 9 * land,
        blink=pulse(f, 44, 47, 48, 52) + pulse(f, 93, 96, 98, 104),
        mouth=.66 * reach, mood=-.33 * pulse(f, 97, 105, 110, 124),
        rise=-.108 * gather + .043 * reach - .113 * land, squash=.76 * gather - .35 * reach + .73 * land,
        lean=6 * gather - 4 * reach + 5 * land, sway=-.061 * scan, bank=-4 * scan,
        stepL=.047 * first, stepR=.06 * second, strideL=-.063 * first, strideR=-.078 * second,
        earL=9 * land - 5 * reach, earR=8 * gather + 8 * land, foldR=.23 * land,
        tie=-8 * reach + 11 * land, flick=8 * scan,
    )
    for side, sign, apex, high in (("R", -1, 36, .38), ("L", 1, 83, .54)):
        _path(p, side, f - apex, (
            (-27, sign*.55, -.56, -1.17), (-16, sign*.74, -1.02, -.93),
            (-9, sign*.92, -1.1, -.52), (0, sign*1.04, -.92, high),
            (4, sign*1.14, -.83, high - .08), (13, sign*1.16, -.78, -.72),
            (24, sign*.59, -.6, -1.16),
        ))
    return p


def boxer(f):
    guard = pulse(f, 3, 19, 96, 119)
    coil = pulse(f, 21, 33, 34, 44) - pulse(f, 51, 60, 62, 73)
    jab = pulse(f, 34, 43, 44, 54)
    cross = pulse(f, 62, 72, 74, 86)
    back = pulse(f, 80, 92, 98, 113)
    push = jab + cross
    p = dict(
        breath=_breath(f, 126), lookX=.49 * pulse(f, 0, 6, 22, 34) - .36 * cross,
        lookY=.28 * guard, mouth=.54 * push, mood=-.38 * guard,
        blink=pulse(f, 12, 15, 16, 21) + pulse(f, 88, 91, 92, 97),
        turn=6 * coil - 5 * jab + 7 * cross, tilt=7 * coil - 4 * jab + 6 * cross,
        nod=5 * guard + 6 * abs(coil) - 8 * push - 5 * back,
        twist=15 * coil - 16 * jab + 19 * cross, forward=.088 * push - .075 * back,
        rise=-.053 * guard - .052 * abs(coil) + .066 * push + .034 * back,
        lean=4 * guard + 4 * push - 8 * back, squash=.49 * abs(coil) - .22 * push,
        earL=8 * guard - 5 * jab, earR=7 * guard - 6 * cross,
        foldL=.26 * abs(coil), foldR=.18 * guard, tie=9 * push, flick=12 * coil,
    )
    weight = _steps(p, f, (("R", 82, 98, .129, -.11), ("L", 99, 111, .08, -.065)))
    p["sway"] = .078 * weight - .059 * coil + .06 * (jab - cross)
    for side, sign, hit in (("L", 1, 43), ("R", -1, 72)):
        _path(p, side, f, (
            (2, sign*.52, -.58, -1.17), (11, sign*.67, -1.09, -.86),
            (20, sign*.53, -1.24, -.46), (hit-18, sign*.52, -1.26, -.45),
            (hit-9, sign*.89, -.96, -.67), (hit, sign*.32, -1.69, -.35),
            (hit+2, sign*.31, -1.68, -.36), (hit+12, sign*.54, -1.25, -.51),
            (96, sign*.56, -1.22, -.49), (108, sign*.72, -.98, -.94),
            (120, sign*.52, -.58, -1.17),
        ))
    return p


def dizzy(f):
    shock = pulse(f, 0, 9, 10, 21)
    stars = pulse(f, 10, 23, 88, 111)
    phase = tau * (f - 15) / 39
    rock = sin(phase) * stars
    lag = sin(phase - .84) * stars
    dip = pulse(f, 75, 90, 94, 108)
    shake = sin(tau * (f - 94) / 15) * pulse(f, 90, 98, 110, 122)
    clear = pulse(f, 113, 124, 130, 147)
    p = dict(
        breath=_breath(f, 150), stars=stars, dizzyAngle=phase if stars else 0,
        lookX=.85 * cos(phase) * stars - .43 * clear,
        lookY=.68 * rock + .52 * shock, mood=-.64 * stars, mouth=.63 * shock + .27 * stars + .38 * clear,
        blink=pulse(f, 3, 7, 12, 19) + pulse(f, 85, 92, 112, 119) + pulse(f, 130, 133, 134, 139),
        sway=.123 * rock, bank=8 * rock, twist=-9 * lag, tilt=14 * lag + 3 * shake,
        turn=13 * rock + 14 * shake - 7 * clear, nod=-11 * shock + 7 * lag + 11 * dip - 6 * clear,
        rise=.061 * shock - .052 * stars - .036 * rock**2 - .074 * dip + .048 * clear,
        lean=-6 * shock + 6 * dip, squash=.64 * dip, earL=9 * stars + 5 * lag,
        earR=10 * stars - 6 * lag, foldL=.37 * stars, foldR=.27 * stars, flick=-10 * lag,
        upL=19 * shock + 18 * stars - 17 * lag, outL=27 * stars + 9 * rock,
        upR=15 * shock + 14 * stars + 17 * lag, outR=26 * stars - 8 * rock,
    )
    _steps(p, f, (("R", 17, 34, .129, .05), ("L", 36, 54, .119, -.05),
                  ("R", 56, 72, .081, .03)))
    return p


def trail(f):
    order = pulse(f, 3, 13, 19, 31)
    march = pulse(f, 25, 35, 105, 117)
    halt = pulse(f, 106, 116, 117, 126)
    salute = pulse(f, 117, 133, 148, 162)
    glance = pulse(f, 148, 168, 176, 197)
    p = dict(
        breath=_breath(f, 198), lookX=-.82 * pulse(f, 0, 5, 17, 24) + .94 * pulse(f, 144, 151, 173, 183),
        lookY=.42 * order + .37 * salute, mouth=.39 * pulse(f, 16, 21, 22, 27) + .31 * glance,
        blink=pulse(f, 23, 26, 27, 32) + pulse(f, 110, 114, 115, 120) + pulse(f, 178, 181, 182, 187),
        earR=-8 * order + 6 * halt, earL=7 * order - 6 * glance, foldL=.18 * order,
    )
    # Six high steps. Lead each foot with the opposite paw; break cadence at attention.
    weight = _steps(p, f, [("LR"[i % 2], 28 + i*14, 40 + i*14, .157, .114) for i in range(6)])
    swing = sin(pi * (f - 27) / 14) * march
    p.update(
        sway=.085 * weight + .061 * glance, bank=4 * weight, twist=-11 * swing + 18 * glance,
        lean=-4 * salute + 5 * halt, rise=.045 * order + .04 * abs(weight) - .075 * halt + .055 * salute,
        tilt=-9 * order + 4 * swing + 8 * glance, nod=-5 * order + 9 * pulse(f, 16, 22, 23, 29)
        + 3 * swing**2 + 7 * halt - 8 * salute, turn=-18 * order + 6 * swing + 33 * glance,
        upR=19 * swing, upL=-21 * swing - 12 * salute,
        punchR=max(0, swing)**2, punchL=max(0, -swing)**2, tie=6 * swing**2, flick=8 * swing,
    )
    _path(p, "R", f, (
        (111, -.61, -.3, -1.14), (120, -.85, -1.07, -.74), (127, -1.09, -.96, -.09),
        (134, -.86, -1.09, .32), (147, -.86, -1.09, .32), (155, -1.16, -.81, -.23),
        (164, -.95, -.63, -.97), (175, -.61, -.3, -1.14),
    ))
    return p


def shuffle(f):
    # Two airborne pivots bracket a long-short-short phrase and its reply.
    enter, exit_hop = _flight(f, 23, 8), _flight(f, 141, 8)
    side = pulse(f, 17, 29, 135, 147)
    spring = pulse(f, 2, 10, 11, 19) + pulse(f, 121, 128, 129, 137)
    land = pulse(f, 26, 34, 35, 43) + pulse(f, 145, 153, 154, 166)
    freeze = pulse(f, 94, 104, 118, 130)
    p = dict(
        breath=_breath(f, 168), yaw=-39 * side, jump=.107 * enter + .119 * exit_hop,
        blink=pulse(f, 7, 10, 12, 17) + pulse(f, 70, 73, 74, 78),
        winkL=pulse(f, 99, 103, 114, 120), mood=.86 * side,
        mouth=.43 * enter + .62 * freeze + .47 * exit_hop,
        lookX=-.83 * pulse(f, 0, 6, 20, 33) + .65 * pulse(f, 88, 96, 135, 148),
        lookY=.57 * freeze,
    )
    weight = _steps(p, f, (
        ("L", 36, 50, .133, .1), ("R", 51, 60, .087, -.07), ("L", 61, 70, .09, .06),
        ("R", 72, 86, .145, .12), ("L", 87, 96, .092, -.05),
    ))
    kick = pulse(f, 97, 105, 117, 125)
    p.update(stepR=p["stepR"] + .149 * kick, strideR=p["strideR"] - .11 * kick,
             toeR=p["toeR"] - 9 * kick)
    weight += kick
    swing = sin(tau * (f - 35) / 36) * pulse(f, 29, 41, 88, 100)
    p.update(
        sway=.103 * weight + .034 * freeze, bank=6 * weight + 3 * freeze,
        twist=-11 * side + 12 * swing, turn=-13 * side + 8 * swing + 24 * freeze,
        tilt=9 * swing - 13 * freeze + 6 * land, nod=7 * spring + 6 * land - 7 * freeze - 4 * abs(weight),
        rise=-.084 * spring - .075 * land + .044 * abs(weight) + .021 * freeze,
        squash=.55 * (spring + land) - .22 * freeze, lean=5 * spring - 4 * freeze,
        earL=8 * land - 6 * swing, earR=9 * spring + 6 * swing + 7 * freeze,
        foldR=.24 * freeze, tie=9 * land, flick=9 * swing,
        upR=16 * side - 19 * swing - 22 * freeze, outR=12 * side + 11 * freeze,
        upL=14 * side + 22 * swing, outL=13 * side, waveL=18 * freeze,
    )
    _path(p, "L", f, (
        (83, .39, -.68, -1.18), (93, .76, -1.13, -.69), (104, 1.15, -.91, .33),
        (118, 1.15, -.91, .33), (129, 1.09, -.81, -.68), (140, .45, -.65, -1.16),
    ))
    return p


# A short pickup, two rubbed beats and a clap. Pass the melody from side to
# side, gather low, then hold the last vowel through the leap and open out.
_NOTES = (
    (13, 4, .56), (27, 5, .68), (43, 5, .62), (57, 7, .79),
    (79, 8, .88), (94, 4, .55), (109, 7, .8), (126, 5, .72),
    (142, 8, .91), (158, 5, .64), (170, 4, .58), (182, 5, .73),
    (210, 14, .97), (233, 6, .68),
)


def encore(f):
    rub = pulse(f, 15, 23, 44, 51) * sin(tau * (f - 23) / 16)
    clap = pulse(f, 47, 56, 57, 68)
    call = pulse(f, 60, 78, 90, 106) - pulse(f, 94, 111, 122, 139)
    answer = pulse(f, 124, 142, 149, 165)
    run = pulse(f, 149, 159, 179, 190)
    beat = sin(tau * (f - 152) / 24) * run
    coil = pulse(f, 178, 192, 194, 205)
    jump = _flight(f, 210, 10)
    open_up = pulse(f, 192, 210, 215, 232)
    land = pulse(f, 215, 224, 225, 235)
    bow = pulse(f, 237, 257, 269, 290)
    thanks = pulse(f, 274, 287, 289, 300)
    singing = pulse(f, 3, 15, 233, 247)
    p = dict(
        breath=_breath(f, 300), jump=.158 * jump,
        mouth=sum(level * pulse(f, t-width, t, t+2, t+width+2) for t, width, level in _NOTES),
        mood=.8 * singing + .57 * thanks,
        blink=pulse(f, 50, 54, 57, 62) + pulse(f, 97, 100, 101, 106)
        + pulse(f, 184, 189, 194, 201) + pulse(f, 245, 253, 270, 280),
        winkR=pulse(f, 135, 140, 146, 153),
        lookX=.77 * pulse(f, 56, 63, 84, 96) - .83 * pulse(f, 91, 97, 117, 130)
        + .44 * answer + .32 * beat,
        lookY=.44 * singing - .77 * coil + .48 * open_up - .75 * bow,
    )
    weight = _steps(p, f, (
        ("R", 65, 91, .137, -.079), ("L", 97, 121, .141, -.085),
        ("R", 129, 151, .128, .12), ("L", 153, 163, .105, .08),
        ("R", 165, 175, .109, .079), ("L", 177, 187, .101, .065),
    ))
    p.update(
        sway=.089 * weight + .037 * rub + .041 * call, bank=6 * weight + 3 * rub,
        twist=13 * call - 8 * answer + 11 * beat - 9 * coil,
        turn=21 * call + 8 * answer - 6 * beat + 6 * thanks,
        tilt=-5 * rub - 11 * call + 13 * answer + 7 * beat - 6 * open_up + 5 * thanks,
        nod=-4 * singing + 7 * clap + 3 * rub + 4 * beat + 12 * coil - 8 * open_up
        + 10 * land + 22 * bow - 6 * thanks,
        rise=.034 * singing - .041 * rub**2 - .082 * clap + .031 * abs(weight)
        - .143 * coil + .025 * open_up - .132 * land - .127 * bow + .037 * thanks,
        lean=4 * clap + 6 * coil - 6 * open_up + 4 * land + 14 * bow,
        squash=.44 * clap + .72 * coil - .43 * open_up + .68 * land + .48 * bow,
        earL=5 * rub + 7 * call + 9 * land + 11 * bow, earR=-6 * call + 8 * coil + 9 * bow,
        foldL=.25 * bow, foldR=.22 * coil + .28 * bow, tie=10 * land - 8 * open_up + 9 * bow,
        flick=9 * call + 6 * beat, upL=-13 * bow, upR=-12 * bow, outL=9 * bow, outR=11 * bow,
    )
    for side, sign in (("L", 1), ("R", -1)):
        # The paws slide past one another vertically, then part before the clap.
        lead = side == "L"
        high, low = (1.14, -.88, .21), (.53, -1.23, -.68)
        x, y, z = arc(f, (
            (1, .53, -.56, -1.17), (11, .64, -1.06, -.96), (21, .347, -1.21, -.79),
            (43, .347, -1.21, -.79), (50, .69, -1.16, -.69), (57, .347, -1.25, -.68),
            (65, .64, -1.18, -.87), (79, *(high if lead else low)), (89, *(high if lead else low)),
            (99, .84, -1.14, -.53), (111, *(low if lead else high)), (121, *(low if lead else high)),
            (132, .71, -1.21, -.57), (143, .52 if lead else 1.25, -1.25 if lead else -.72, -.21),
            (155, .83, -1.1, -.71), (181, .83, -1.1, -.71), (193, .48, -1.12, -1.03),
            (201, 1.07, -.93, -.54), (211, 1.21, -.75, .41), (216, 1.29, -.68, .31),
            (226, 1.19, -.76, -.56), (237, .83, -.85, -.91), (249, .53, -.56, -1.17),
        ))
        guide(p, side, pulse(f, 1, 11, 236, 249),
              (sign*x, y - .13 * sign * beat, z + sign * (.14 * rub + .34 * beat)))
        p["step" + side] += (.051 if lead else .006) * jump
        p["stride" + side] += .083 * sign * jump
    return p


CLIPS = {
    "Wash": (150, "once", wash),
    "CupEar": (114, "once", cup_ear),
    "Hesitate": (132, "once", hesitate),
    "Hush": (126, "once", hush),
    "ReachHop": (126, "once", reach_hop),
    "Boxer": (126, "once", boxer),
    "Dizzy": (150, "once", dizzy),
    "Trail": (198, "once", trail),
    "Shuffle": (168, "once", shuffle),
    "Encore": (300, "once", encore),
}

_BEATS = {
    "Wash": {"舔爪": 24, "抹耳根": 50, "梳另一侧": 96},
    "CupEar": {"合爪": 24, "侧耳": 48, "再听": 71},
    "Hesitate": {"悬爪": 30, "探空": 60, "看爪底": 86},
    "Hush": {"掩嘴": 31, "被发现": 56, "害羞": 89},
    "ReachHop": {"蓄力": 22, "右爪够高": 36, "左爪够高": 83},
    "Boxer": {"抱架": 32, "左直拳": 43, "右直拳": 72, "撤步": 90},
    "Dizzy": {"失衡": 26, "打晃": 46, "定神": 125},
    "Trail": {"听令": 15, "正步": 48, "敬礼": 140, "回望": 170},
    "Shuffle": {"侧踏": 43, "踢步": 79, "亮相": 110},
    "Encore": {"搓拍": 27, "应唱": 142, "腾跃": 210, "谢幕": 262},
}
MARKS = {name: tuple((f, title) for title, f in beats.items()) for name, beats in _BEATS.items()}
JOINTS = dict.fromkeys(("Spark", "StarA", "StarB", "StarC"), ("Root", (0, 0, 0)))


def install(tools):
    spark = tools.style("Spark • firefly", (.74, .96, .18), .38, 0, .83)
    gold = tools.style("Stars • daffodil", (.98, .59, .05), .32, .2, .39)
    tools.star("Firefly rays", "Spark", (0, 0, 0), .087, gold)
    tools.ellipsoid("Light", "Spark", (0, -.026, 0), (.053, .042, .055), spark)
    for i, name in enumerate(("StarA", "StarB", "StarC")):
        r = .127 - i*.017
        points = [
            (r*m*sin(j*tau/10), r*m*cos(j*tau/10))
            for j, m in enumerate([1, .5]*5)
        ]
        tools.shape("Dizzy star", name, (0, 0, 0), points, .048, gold, .009)
        tools.ellipsoid("Stardust", name, (.143, 0, .05), (.025,)*3, gold)


def pose(stage):
    t = stage.v("sparkle") / 49
    stage.place("Spark", stage.v("firefly"), (1.54 - .48*t, 1.25, 1.83 - .68*t + .07*sin(t*tau)),
                (0, 25*sin(t*tau), 0))
    for i, key in enumerate(("StarA", "StarB", "StarC")):
        u = stage.v("dizzyAngle") + i*tau/3
        stage.place(key, stage.v("stars"), (1.27*cos(u), .42 + sin(u), 2.84 + .23*sin(u)),
                    (0, 33*cos(u*3), 0))
