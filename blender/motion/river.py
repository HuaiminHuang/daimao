"""A lotus ferry and a small visitor. Stage depth increases toward the lens."""

from math import asin, atan2, cos, degrees, dist, pi, radians, sin, tau

from side import ease, pulse

JOINTS = {
    key: ("Root", (0, 0, 0))
    for key in (
        "Lotus",
        "Paddle",
        "Wake",
        "Eddy",
        "Spray0",
        "Spray1",
        "Spray2",
        "DuckBody",
        "DuckHead",
        "Web.L",
        "Web.R",
    )
}


def target(p, side, weight, point):
    p["stage" + side] = weight
    for axis, coord in zip("XDZ", point):
        p["stage" + axis + side] = coord if weight else 0


def row(f):
    # Reach, bury, draw toward the hip, lift and feather. The last pull lingers.
    lotus = pulse(f, 0, 19, 268, 287)
    paddle = pulse(f, 13, 28, 251, 270)
    grip = pulse(f, 2, 23, 256, 283)
    start = max((t for t in (32, 86, 145, 197) if f >= t), default=32)
    t = f - start
    dip = pulse(t, 0, 11, 24, 35)
    draw = pulse(t, 7, 28, 30, 52)
    follow = pulse(t, 13, 32, 33, 53)
    lift = pulse(t, 24, 35, 36, 51)
    rest = pulse(f, 237, 250, 254, 276)
    p = dict(
        lotus=lotus,
        paddle=paddle,
        riverTime=f if lotus else 0,
        drift=0.021 * lotus * sin(tau * (f - 12) / 56) - 0.012 * follow,
        lean=4 * grip - 8 * draw,
        sway=0.055 * grip - 0.118 * draw,
        rise=-0.047 * dip + 0.023 * lift,
        bank=3 * dip - 3 * follow,
        twist=5 * grip - 11 * draw,
        squash=0.22 * dip,
        nod=6 * dip - 4 * lift - 5 * rest,
        tilt=4 * draw - 3 * grip + 6 * rest,
        turn=9 * grip - 10 * follow,
        lookX=0.69 * grip - 0.73 * draw,
        lookY=-0.65 * grip + 0.63 * lift + 0.55 * rest,
        mood=0.4 * grip + 0.5 * rest,
        mouth=0.27 * draw + 0.42 * rest,
        blink=sum(pulse(f, b, b + 3, b + 4, b + 8) for b in (19, 116, 224, 265)),
        earL=8 * follow - 5 * dip,
        earR=6 * dip - 5 * lift,
        foldL=0.28 * follow,
        tie=7 * follow - 4 * dip,
        flick=-9 * lift,
    )
    angle = radians(59 - 15.2 * dip + 4 * lift)
    sweep = radians(-9 + 17 * draw)
    upper = (-0.36 + 0.1 * dip - 0.11 * draw, 1.24 - 0.12 * draw, 1.34 - 0.027 * dip + 0.046 * lift)
    axis = (sin(angle) * cos(sweep), -sin(sweep), -cos(angle) * cos(sweep))
    target(p, "R", grip, upper)
    # Reach for the shaft from behind once the wide blade has passed.
    # Release it in reverse before the paddle shrinks into the upper paw.
    lower = tuple(a + 0.78 * b for a, b in zip(upper, axis))
    release = 1 - pulse(f, 20, 28, 251, 261)
    target(p, "L", grip, (lower[0], lower[1] - .58 * release, lower[2]))
    p["oarPitch"] = -degrees(angle) if paddle else 0
    p["oarSweep"] = degrees(sweep) if paddle else 0
    p["splashAge"] = t - 26 if lotus else 0
    return p


def duckling(f):
    size = pulse(f, 0, 15, 203, 224)
    watch = pulse(f, 6, 30, 197, 223)
    lean = pulse(f, 51, 88, 166, 201)
    ask = pulse(f, 74, 92, 97, 115)
    lower = pulse(f, 98, 108, 121, 134) + pulse(f, 134, 144, 154, 169)
    pat = pulse(f, 105, 112, 121, 127) + pulse(f, 141, 146, 154, 161)
    answer = pulse(f, 114, 126, 128, 140) + pulse(f, 149, 161, 163, 179)
    hello = pulse(f, 174, 186, 190, 205)
    p = dict(
        duckSize=size,
        duckTime=f if size else 0,
        duckAsk=ask,
        duckPat=pat,
        duckNod=answer,
        duckBye=hello,
        turn=19 * watch - 6 * lean,
        tilt=8 * watch - 12 * ask + 4 * answer,
        nod=13 * watch + 5 * answer - 5 * ask,
        lean=4 * watch + 3 * lean,
        sway=0.074 * watch + 0.05 * lean,
        rise=-0.044 * watch - 0.067 * lean - 0.026 * answer,
        squash=0.36 * lean,
        lookX=0.92 * watch - 0.37 * lean,
        lookY=-0.93 * watch,
        mouth=0.43 * ask + 0.32 * hello,
        mood=0.5 * watch + 0.42 * pat,
        blink=sum(pulse(f, b, b + 4, b + 6, b + 11) for b in (40, 116, 151, 197)),
        earL=9 * watch - 8 * ask,
        earR=7 * answer - 6 * hello,
        foldL=0.28 * lean,
        outR=12 * lean,
        upR=-8 * lean,
        tie=5 * answer - 6 * ask,
    )
    # Rise on the near side of the cowl before reaching across. Follow the
    # crown down only during the two contacts, then leave room for its nod.
    weight = pulse(f, 61, 85, 189, 211)
    reach = pulse(f, 74, 94, 173, 198)
    crown = .658 + .058 * ask - .035 * pat - .026 * answer
    target(p, "L", weight, (
        .31 + .50 * reach + .06 * lower,
        1.54 - .28 * reach - .032 * lower,
        1.39 + .065 * hello + lower * (crown + .517 - 1.39),
    ))
    return p


CLIPS = {"Row": (288, "once", row), "Duckling": (225, "once", duckling)}
MARKS = {
    "Row": (
        (18, "荷叶舒展"),
        (43, "落桨"),
        (66, "提桨带水"),
        (97, "再划"),
        (156, "换重心"),
        (208, "最后一划"),
        (250, "顺流歇息"),
    ),
    "Duckling": (
        (16, "小鸭现身"),
        (48, "摇摆走近"),
        (92, "仰头打量"),
        (115, "轻抚"),
        (150, "再摸一下"),
        (186, "点头道别"),
    ),
}


def pose(stage):
    v, place = stage.v, stage.place
    leaf = v("lotus")
    place("Lotus", leaf, (v("drift"), 0, 0))
    a = stage.grip("R")
    rx, ry = v("oarSweep"), v("oarPitch")
    if v("paddle") == 1:
        b = stage.grip("L")
        dx, dd, dz = (q - p for p, q in zip(a, b))
        rx = degrees(asin(max(-1, min(1, -dd / dist(a, b)))))
        ry = degrees(atan2(-dx, -dz))
    place("Paddle", v("paddle"), a, (rx, ry, 0))

    age = v("splashAge")
    ripple = pulse(age, -18, -11, 2, 22)
    place(
        "Wake",
        leaf * ripple * (0.62 + 0.61 * ease(age, -15, 21)),
        (1.02, 1.54 - 0.68 * ease(age, -19, 2), 0.008),
    )
    place("Eddy", leaf * (0.88 + 0.1 * sin(v("riverTime") * 0.12)), (-1.13, 0.32, 0.002))
    for i in range(3):
        u = min(1, max(0, (age - i * 1.6) / (15 - 1.5 * i)))
        fly = max(0, 4 * u * (1 - u))
        place(
            f"Spray{i}",
            leaf * min(1, fly * 3),
            (1.08 + (0.48 - 0.19 * i) * u, 0.89 + 0.14 * u, 0.025 + (0.32 - 0.053 * i) * fly),
            (0, 18 + 55 * u, 0),
        )

    size = v("duckSize")
    t = (v("duckTime") - 16) / 10
    # Alternate feet, with a half step at either end. Pivot at the sole.
    feet = []
    base = 1.54 - 0.6 * ease(t, 0, 6)

    def duck_part(name, x, d, z, rot):
        place(name, size, (base + size * (x - base), 1.06 + size * (d - .76), size * z), rot)

    for i, side in enumerate("RL"):
        x = 1.54 + 0.095 * (2 * i - 1)
        z = 0
        for j in range(i, 6, 2):
            x -= (0.12 if j in (0, 5) else 0.24) * ease(t, j, j + 1)
            if j < t < j + 1:
                z = 0.073 * sin(pi * (t - j)) ** 2
        feet.append(x)
        duck_part("Web." + side, x, 0.8 + 0.058 * (2 * i - 1), z, (0, 0, -32))
    rock = sin(pi * t) * pulse(t, -0.4, 0.5, 5.5, 6.4)
    x = sum(feet) / 2 + 0.034 * rock
    bob = 0.026 * rock**2
    ask, pat, nod, bye = (v("duck" + k) for k in ("Ask", "Pat", "Nod", "Bye"))
    duck_part("DuckBody", x, 0.76, 0.3 + bob - 0.021 * pat, (0, 8 * rock, -43 + 6 * rock))
    duck_part(
        "DuckHead",
        x - 0.061 - 0.061 * ask + 0.028 * rock,
        0.91,
        0.658 + bob + 0.058 * ask - 0.035 * pat - 0.026 * nod,
        (-13 - 14 * ask + 18 * nod + 13 * bye, 5 * rock + 9 * ask, -36 - 18 * ask + 24 * bye),
    )


def install(tools):
    style, ball = tools.style, tools.ellipsoid
    jade = style("Lotus • jade", (0.042, 0.43, 0.22))
    lime = style("Lotus • young leaf", (0.38, 0.81, 0.19))
    water = style("Brook • turquoise", (0.087, 0.67, 0.92), 0.22, 0, 0.16)
    foam = style("Brook • bubbles", (0.53, 0.96, 1), 0.2, 0, 0.25)
    wood = style("Oar • cedar", (0.46, 0.14, 0.039))
    honey = style("Oar • honey", (0.98, 0.55, 0.13))
    origin = (0, 0, 0)
    # Central flat standing area with a curled, scalloped lip and a radial cleft.
    n = 64

    def leaf(j, r, h):
        a = j * tau / n
        notch = max(0, 1 - abs(j - 28) / 2) ** 2
        radius = r * (1 + 0.028 * sin(7 * a) - 0.27 * notch)
        curl = 0.053 * sin(5 * a) + 0.082 * sin(a)
        return (1.34 * radius * cos(a), 0.91 * radius * sin(a), h + curl * max(0, (r - 0.76) / 0.24))

    profile = ((0.58, -0.115), (0.85, -0.067), (1, 0.124), (0.99, 0.156), (0.965, 0.164), (0.76, 0))
    vertices = [leaf(j, r, h) for r, h in profile for j in range(n)]
    tools.mesh("Lotus bowl", "Lotus", origin, vertices, tools.loops(n, len(profile)), jade, smooth=True)
    for j in range(0, n, 4):
        tools.bar("Leaf vein", "Lotus", leaf(j, 0.76, 0.001), leaf(j, 0.965, 0.165), 0.009, lime)
    for j in (6, 25, 27, 54, 56):
        ball("Dew", "Lotus", leaf(j, 0.92, 0.143), (0.042, 0.042, 0.035), foam)

    tools.spin("Cedar shaft", "Paddle", origin, [(0.047, -1.55), (0.038, -0.91), (0.044, 0.29)], wood, n=16)
    ball("Palm rest", "Paddle", (0, 0, 0.305), (0.123, 0.058, 0.055), honey)
    for z in (-1.27, -1.19):
        tools.spin("Binding", "Paddle", (0, 0, z), [(0.05, -0.026), (0.05, 0.026)], honey, n=16)
    blade = [(-0.04, -1.29), (-0.145, -1.52), (-0.17, -1.79), (-0.12, -1.89), (0, -1.92)]
    tools.shape(
        "Willow blade",
        "Paddle",
        origin,
        blade + [(-x, z) for x, z in reversed(blade[:-1])],
        0.063,
        honey,
        0.018,
    )
    tools.shape(
        "Blade inlay",
        "Paddle",
        (0, -0.032, 0),
        [(0, -1.43), (0.055, -1.72), (0, -1.85), (-0.055, -1.72)],
        0.009,
        wood,
    )
    for key in ("Wake", "Eddy"):
        for i, (lo, hi, r) in enumerate(((0.12, 2.82, 0.29), (3.3, 6.1, 0.29), (3.7, 5.6, 0.44))):
            points = []
            for j in range(17):
                a = lo + (hi - lo) * j / 16
                for k in range(6):
                    b = tau * k / 6
                    tube = 0.019 * (0.3 + 0.7 * sin(j * pi / 16))
                    points.append(
                        ((r + tube * cos(b)) * cos(a), (0.5 * r + tube * cos(b)) * sin(a), tube * sin(b))
                    )
            tools.mesh(
                "Ripple", key, origin, points, tools.loops(6, 17), water if i < 2 else foam, smooth=True
            )
    for i in range(3):
        ball("Splash", f"Spray{i}", origin, (0.035, 0.035, 0.068), water)

    down = style("Duckling • down", (1, 0.72, 0.063), 0.61)
    wing = style("Duckling • butter", (1, 0.86, 0.23), 0.62)
    orange = style("Duckling • tangerine", (1, 0.239, 0.017))
    ink = style("Duckling • espresso", (0.032, 0.012, 0.007), 0.21)
    blush = style("Duckling • cheeks", (1, 0.33, 0.14))
    body, head = "DuckBody", "DuckHead"
    ball("Down", body, origin, (0.266, 0.336, 0.245), down)
    ball("Tail", body, (0, 0.296, 0.089), (0.121, 0.155, 0.103), wing)
    ball("Crown", head, origin, (0.256, 0.249, 0.25), down)
    ball("Lower bill", head, (0, -0.257, -0.083), (0.108, 0.09, 0.035), orange)
    ball("Upper bill", head, (0, -0.26, -0.055), (0.126, 0.115, 0.043), orange)
    for sign, side in ((1, "L"), (-1, "R")):
        ball("Wing", body, (sign * 0.219, 0.025, 0.02), (0.083, 0.205, 0.128), wing)
        ball("Eye", head, (sign * 0.131, -0.208, 0.024), (0.038, 0.031, 0.045), ink)
        ball("Catchlight", head, (sign * 0.131 - 0.008, -0.235, 0.04), (0.011,) * 3, foam)
        ball("Cheek", head, (sign * 0.172, -0.177, -0.048), (0.044, 0.021, 0.025), blush)
        ball("Nostril", head, (sign * 0.044, -0.306, -0.019), (0.011, 0.013, 0.007), wood)
        ball("Web", "Web." + side, (0, -0.047, 0.04), (0.088, 0.133, 0.04), orange)
        ball("Ankle", "Web." + side, (0, 0, 0.082), (0.045, 0.044, 0.069), orange)
