"""Standing performances on the original 24 fps cue grid."""


def ease(f, start, end):
    """Quintic ease; zero speed and acceleration at both ends."""
    if f <= start:
        return 0.0
    if f >= end:
        return 1.0
    t = (f - start) / (end - start)
    return t**3 * (10 + t * (6 * t - 15))


def pulse(f, start, peak, end, hold=0):
    return ease(f, start, peak) - ease(f, peak + hold, end)


def idle(f):
    # Shorter inhale, longer release. The second breath is quieter.
    air = pulse(f, 0, 22, 57) + 0.83 * pulse(f, 57, 82, 120)
    lift = pulse(f, 1, 25, 58) + 0.83 * pulse(f, 58, 85, 120)
    blink = pulse(f, 37, 39, 43, 1)
    twitch = pulse(f, 73, 76, 82) - 0.3 * pulse(f, 82, 85, 92)
    # Two small glances also read in the four long holds of Mini. The
    # pupils lead the head, and both settle before either breath splice.
    notice = pulse(f, 9, 16, 37, hold=11)
    check = pulse(f, 65, 72, 96, hold=10)
    left = pulse(f, 13, 25, 49, hold=5)
    right = pulse(f, 68, 81, 106, hold=5)
    return dict(
        breath=0.72 * air,
        rise=0.018 * lift,
        squash=-0.09 * air,
        nod=-1.1 * lift + 0.7 * pulse(f, 37, 41, 48) - 1.25 * left + 1.3 * right,
        lookX=-.46 * notice + .54 * check, lookY=.21 * notice - .16 * check,
        tilt=-2.7 * left + 3.6 * right, turn=-3.5 * left + 4.1 * right,
        mood=.26 * left + .19 * right,
        sway=0.006 * (pulse(f, 0, 28, 62) - pulse(f, 62, 89, 120)),
        upL=0.9 * air,
        upR=0.65 * lift,
        blink=blink,
        earL=4.6 * twitch - 0.65 * lift,
        foldL=0.07 * twitch,
        earR=-0.8 * lift + 1.8 * pulse(f, 78, 83, 94) - 3.1 * notice,
        tie=0.9 * pulse(f, 5, 29, 60) + 0.7 * pulse(f, 62, 89, 120),
    )


def look(f):
    # Gaze darts left, then cuts diagonally up while the head catches up.
    left = pulse(f, 5, 15, 29)
    sky = pulse(f, 14, 25, 49, 12)
    body = pulse(f, 10, 22, 48, 12)
    ask = pulse(f, 37, 51, 62, 2)
    return dict(
        lookX=-0.91 * pulse(f, 0, 4, 22, 7) + 0.32 * pulse(f, 14, 21, 41, 15),
        lookY=0.84 * pulse(f, 10, 18, 41, 18),
        turn=-21 * left + 5 * sky,
        nod=-14 * sky + 1.7 * ask,
        tilt=-4 * left + 13 * ask,
        peek=0.024 * ask,
        twist=-5.5 * pulse(f, 9, 18, 32),
        lean=-4 * body,
        sway=-0.036 * body + 0.018 * ask,
        rise=0.027 * body,
        breath=0.54 * body,
        earR=-5 * pulse(f, 3, 9, 20) + 4 * pulse(f, 40, 52, 62),
        earL=4 * pulse(f, 14, 22, 33) - 3 * ask,
        flick=5 * pulse(f, 9, 19, 30) - 4 * pulse(f, 42, 54, 62),
        mouth=0.17 * pulse(f, 19, 28, 46, 8),
    )


# Exhaled, eyes shut, arms hanging at slightly different heights.
DOZE = dict(
    blink=1.0,
    mouth=0.0,
    mood=0.12,
    breath=0.0,
    rise=-0.064,
    squash=0.26,
    lean=6.0,
    sway=-0.019,
    nod=16.0,
    chin=-0.031,
    tilt=-7.0,
    earL=10.0,
    earR=13.0,
    foldL=0.28,
    foldR=0.34,
    tie=-4.0,
    upL=-10.0,
    upR=-14.0,
    outL=0.0,
    outR=0.0,
    reachL=0.0,
    reachR=0.0,
)


def doze(weight, **offsets):
    return {key: weight * value + offsets.get(key, 0.0) for key, value in DOZE.items()}


def sleep_in(f):
    heavy = pulse(f, 0, 14, 28)
    yawn = pulse(f, 12, 32, 53, 5)
    inhale = pulse(f, 9, 29, 54, 4)
    drop = ease(f, 44, 76)
    dip = pulse(f, 53, 66, 83)
    return doze(
        drop,
        blink=0.54 * ease(f, 0, 14) + 0.46 * ease(f, 16, 29) - 0.35 * pulse(f, 40, 50, 62) - drop,
        mouth=0.94 * yawn,
        mood=-0.22 * yawn,
        breath=0.96 * inhale,
        rise=0.043 * inhale - 0.014 * heavy - 0.017 * dip,
        nod=4 * heavy - 12 * yawn + 4 * dip,
        tilt=4 * yawn,
        lean=-4 * inhale,
        chin=0.024 * yawn,
        squash=-0.26 * inhale,
        upR=17 * pulse(f, 11, 30, 54, 6),
        upL=6 * inhale,
        reachR=0.044 * yawn,
        outR=-5 * yawn,
        earL=6 * pulse(f, 18, 34, 57) + 4 * pulse(f, 58, 69, 84),
        earR=5 * pulse(f, 21, 38, 59) + 3 * pulse(f, 61, 71, 84),
        tie=5 * pulse(f, 16, 35, 57) + 4 * pulse(f, 57, 70, 84),
    )


def sleep(f):
    air = pulse(f, 0, 31, 84)
    lift = pulse(f, 2, 35, 84)
    lag = pulse(f, 5, 39, 84)
    return doze(
        1.0,
        breath=0.86 * air,
        rise=0.026 * lift,
        squash=-0.22 * air,
        nod=-3.1 * lag,
        chin=0.009 * lift,
        tilt=1.2 * lag,
        upL=2 * air,
        upR=1.6 * lift,
        earL=-2 * lag,
        earR=-1.4 * lift,
        foldL=-0.05 * lag,
        foldR=-0.04 * lift,
        tie=2.4 * lag,
    )


def sleep_out(f):
    # One ear stirs. Open the arms before lifting; lower before folding in.
    sleepy = 1 - ease(f, 6, 29)
    stretch = pulse(f, 12, 31, 57, 6)
    spread = pulse(f, 7, 22, 63, 23)
    settle = pulse(f, 48, 57, 68)
    return doze(
        sleepy,
        blink=0.55 * (1 - ease(f, 4, 16))
        + 0.5 * pulse(f, 18, 30, 48, 5)
        + 0.45 * (1 - ease(f, 39, 52))
        - sleepy,
        breath=0.97 * stretch,
        rise=0.054 * stretch - 0.012 * settle,
        lean=-6 * stretch,
        squash=-0.34 * stretch + 0.1 * settle,
        nod=-11 * stretch + 3 * settle,
        tilt=4 * stretch,
        mood=0.64 * stretch,
        mouth=0.26 * stretch,
        upL=54 * pulse(f, 15, 32, 54, 6),
        upR=49 * pulse(f, 18, 35, 56, 4),
        outL=38 * spread,
        outR=34 * spread,
        reachL=0.064 * stretch,
        reachR=0.052 * stretch,
        earL=-5 * pulse(f, 0, 5, 14) - 3 * stretch + 4 * settle,
        earR=-4 * pulse(f, 5, 11, 19) - 4 * stretch + 3 * pulse(f, 51, 59, 68),
        tie=7 * pulse(f, 19, 37, 57) - 3 * pulse(f, 54, 61, 68),
    )


CLIPS = {
    "Idle": (120, "loop", idle),
    "Look": (62, "once", look),
    "SleepIn": (84, "enter", sleep_in),
    "Sleep": (84, "hold", sleep),
    "SleepOut": (68, "exit", sleep_out),
}
