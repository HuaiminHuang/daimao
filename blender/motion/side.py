"""Profile and prop performances use the original 24 Hz cues; the work bridges use 30 Hz."""

from math import cos, pi, sin, tau

from locomotion import working


def ease(f, a, b):
    t = min(1.0, max(0.0, (f - a) / (b - a)))
    return t * t * t * (10 + t * (6 * t - 15))


def pulse(f, a, b, c, d):
    return ease(f, a, b) - ease(f, c, d)


def profile(w, **offsets):
    p = dict(
        yaw=-58.0,
        turn=-12.0,
        tilt=2.0,
        nod=3.0,
        lean=3.0,
        upL=-11.0,
        upR=4.0,
        outL=6.0,
        outR=19.0,
        reachR=0.052,
        reachL=-0.025,
        earL=2.0,
        earR=-2.0,
        tie=4.0,
        flick=-6.0,
        lookX=-0.28,
        blink=0.0,
        sway=0.0,
        rise=0.0,
        jump=0.0,
        squash=0.0,
        bank=0.0,
        twist=0.0,
        breath=0.0,
        mood=0.0,
        lookY=0.0,
        stepL=0.0,
        stepR=0.0,
        strideL=0.0,
        strideR=0.0,
        toeL=0.0,
        toeR=0.0,
    )
    return {k: v * w + offsets.get(k, 0.0) for k, v in p.items()}


def side_in(f):
    glance = pulse(f, 0, 4, 9, 17)
    coil = pulse(f, 1, 6, 6, 10)
    lift = pulse(f, 6, 11, 11, 16)
    w = ease(f, 6.5, 15)
    land = pulse(f, 13, 17, 17, 23)
    ear = pulse(f, 14, 19, 19, 24)
    return profile(
        w,
        lookX=-0.65 * glance,
        turn=-17 * glance + 5 * land,
        jump=0.136 * lift,
        blink=pulse(f, 6, 9, 10, 13),
        sway=0.048 * coil - 0.036 * land,
        rise=-0.087 * coil + 0.016 * lift - 0.066 * land,
        squash=0.7 * coil - 0.4 * lift + 0.54 * land,
        tilt=-6 * glance + 2 * lift,
        nod=5 * coil - 9 * lift + 4 * land,
        upL=-8 * coil + 17 * lift,
        upR=9 * coil - 10 * lift,
        outL=14 * lift,
        outR=12 * lift,
        toeL=9 * lift,
        stepR=0.046 * lift,
        earL=-6 * lift + 8 * ear,
        earR=-2 * lift + 6 * land,
        tie=-7 * lift + 7 * ear,
        flick=14 * lift,
    )


def side_run(f):
    # Two soft jogging steps, feet stationary across the weight transfers.
    phase = tau * (f % 24) / 24
    u = phase - 0.5 * sin(2 * phase)
    weight = sin(u)
    accent = sin(2 * u)
    push = sin(u + 0.26 * weight * weight)
    high = weight * weight
    p = profile(
        1.0,
        sway=-0.084 * weight,
        bank=-3 * weight,
        twist=8 * push,
        rise=0.063 * high - 0.023 * accent,
        squash=0.32 * accent - 0.3 * high,
        turn=3 * push,
        nod=4 * accent,
        lean=3.3 * high,
        upL=-31 * push + 9 * high,
        upR=29 * push + 9 * high,
        outL=12 * high + 4 * accent,
        outR=9 * high - 4 * accent,
        reachL=-0.155 * push,
        reachR=0.137 * push,
        tie=10 * accent,
        flick=7 * weight,
        earL=3.4 * accent - 3.5 * weight,
        earR=4 * accent + 3 * weight,
    )
    for side, k in [("L", 0), ("R", 12)]:
        t = (f - k - 1) / 10.0
        if 0 < t < 1:
            a = sin(pi * t) ** 2
            p["step" + side] = 0.164 * a
            # With the feet almost aligned in profile, the heel needs to
            # clear its partner in silhouette on the way forward.
            p["stride" + side] = (0.105 - 0.51 * cos(pi * t)) * a
            p["toe" + side] = (5 - 33 * cos(pi * t)) * a
    return p


def side_look(f):
    eyes = pulse(f, 2, 6, 34, 40)
    head = pulse(f, 5, 16, 37, 49)
    pivot = pulse(f, 8, 20, 35, 52)
    over = pulse(f, 11, 16, 16, 22)
    blink = pulse(f, 7, 10, 11, 14) + pulse(f, 38, 41, 42, 46)
    hush = pulse(f, 14, 26, 29, 44)
    ear = pulse(f, 21, 24, 24, 30) - 0.42 * pulse(f, 27, 30, 30, 36)
    return profile(
        1.0,
        turn=66 * head + 6 * over,
        twist=14 * pivot,
        nod=-7 * head + 4 * hush,
        tilt=-12 * hush,
        lean=-4 * pivot,
        lookX=0.99 * eyes - 0.52 * hush,
        blink=blink,
        lookY=0.36 * hush,
        rise=0.049 * pivot - 0.031 * hush,
        breath=0.58 * hush,
        sway=0.06 * pivot,
        upL=21 * pivot,
        upR=-21 * pivot,
        outL=-10 * pivot,
        earL=8 * ear - 4 * head,
        earR=7 * head,
        tie=-5 * pivot,
        flick=9 * head,
    )


def side_out(f):
    turn = ease(f, 7.5, 16)
    eyes = pulse(f, 0, 4, 11, 19)
    coil = pulse(f, 2, 7, 7, 11)
    lift = pulse(f, 7, 12, 12, 17)
    land = pulse(f, 14, 19, 19, 26)
    salute = pulse(f, 11, 17, 19, 27)
    ear = pulse(f, 17, 21, 21, 28)
    return profile(
        1 - turn,
        lookX=0.69 * eyes,
        turn=16 * eyes - 5 * land,
        jump=0.12 * lift,
        blink=pulse(f, 7, 10, 11, 15),
        sway=-0.03 * coil + 0.025 * land,
        rise=-0.084 * coil + 0.027 * lift - 0.077 * land,
        squash=0.64 * coil - 0.39 * lift + 0.61 * land,
        tilt=6 * eyes - 4 * land,
        nod=3 * coil - 8 * lift + 6 * land,
        upL=23 * salute,
        upR=-15 * lift,
        outL=19 * salute,
        outR=11 * lift,
        toeR=9 * lift,
        stepL=0.059 * lift,
        earL=-4 * lift + 7 * ear,
        earR=-3 * lift + 9 * land,
        tie=-9 * lift + 8 * ear,
        flick=-11 * lift,
    )


def shades(f):
    # A slow check of the room. The paw sets the frames on the bridge,
    # then the glint crosses the far lens just after the ear settles.
    watch = pulse(f, 0, 6, 10, 18)
    cool = pulse(f, 6, 20, 43, 59)
    hand = pulse(f, 5, 15, 22, 31) + pulse(f, 36, 44, 48, 58)
    push = pulse(f, 14, 19, 19, 24)
    dip = pulse(f, 1, 8, 8, 17) + 0.7 * pulse(f, 42, 49, 49, 57)
    return dict(
        lookX=0.74 * watch,
        tilt=5 * watch - 9 * cool,
        turn=7 * watch - 6 * cool,
        nod=7 * dip - 8 * cool + 4 * push,
        blink=pulse(f, 8, 11, 14, 17) + pulse(f, 44, 47, 48, 52),
        rise=-0.056 * dip + 0.036 * cool,
        lean=3 * dip - 4 * cool,
        upL=53 * hand,
        outL=21 * hand,
        upR=-19 * cool,
        outR=8 * cool,
        fit=hand,
        shades=pulse(f, 11, 16, 45, 50),
        rim=-0.078 * pulse(f, 10, 14, 14, 20) + 0.032 * push,
        glint=pulse(f, 25, 29, 30, 35),
        mood=0.73 * cool,
        earL=-5 * push + 8 * dip,
        earR=6 * watch + 4 * cool,
        tie=6 * push,
    )


def ten(f):
    dip = pulse(f, 0, 9, 10, 20) + 0.48 * pulse(f, 43, 50, 50, 60)
    lift = pulse(f, 10, 19, 43, 54)
    pop = pulse(f, 13, 19, 19, 25)
    nod = pulse(f, 24, 29, 29, 35)
    b = pulse(f, 10, 17, 17, 22)
    return dict(
        blink=pulse(f, 2, 6, 10, 15) + pulse(f, 45, 48, 49, 53),
        rise=-0.095 * dip + 0.064 * pop + 0.024 * lift,
        lean=6 * dip - 5 * lift,
        sway=0.09 * lift,
        tilt=12 * lift - 5 * dip,
        turn=-6 * lift,
        nod=12 * dip - 7 * pop + 7 * nod - 5 * lift,
        earL=-5 * pop + 5 * nod,
        earR=9 * dip - 4 * lift,
        upR=25 * lift - 20 * dip,
        outR=49 * lift,
        upL=-11 * lift + 6 * nod,
        ten=pulse(f, 12, 18, 43, 49),
        show=lift,
        flag=9 * b - 6 * nod + 3 * pop,
        lookX=-0.42 * pop,
        mood=0.96 * lift,
        mouth=0.66 * lift,
        tie=6 * dip - 8 * pop,
    )


def bridge(f, enter, phase=0):
    # Match velocity of the 32-frame groove precisely at each splice.
    t = f / 8
    x = -8 * (1 - t) * t * t if enter else 8 * t * (1 - t) * (1 - t)
    p = working(x + phase)
    for side in "LR":
        for k in ("step", "stride", "toe"):
            p[k + side] = 0.0
    p["blink"] = pulse(f, 1, 3, 4, 7) if enter else 0.0
    p["rise"] -= 0.036 * pulse(f, 0, 4, 4, 8)
    return p


CLIPS = {
    "SideIn": (24, "enter", side_in),
    "SideRun": (24, "hold", side_run),
    "SideLook": (52, "hold", side_look),
    "SideOut": (28, "exit", side_out),
    "Shades": (60, "once", shades),
    "Ten": (60, "once", ten),
    "WorkIn": (8, "once", lambda f: bridge(f, True)),
    "WorkOut": (8, "once", lambda f: bridge(f, False)),
}
