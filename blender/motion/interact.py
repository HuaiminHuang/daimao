"""Daimao V0.3 interaction poses. Times in frames at 24 fps, starting at zero."""

from math import cos, sin, tau


def _ease(f, start, end):
    t = max(0.0, min(1.0, (f - start) / (end - start)))
    return t * t * (3.0 - 2.0 * t)


def _pulse(f, start, peak, release, end):
    return _ease(f, start, peak) - _ease(f, release, end)


def pet(f):
    # The hood yields first. Rub into the hand before slowly opening the eyes.
    press = _pulse(f, 0, 6, 9, 16)
    dip = _pulse(f, 1, 7, 10, 17)
    spring = _pulse(f, 10, 17, 17, 25)
    rub = _pulse(f, 6, 19, 22, 36)
    smile = _pulse(f, 2, 8, 25, 38)
    ears = _pulse(f, 2, 8, 11, 19)
    perk = _pulse(f, 13, 20, 20, 29)
    return dict(
        rise=-0.132 * dip + 0.041 * spring,
        squash=0.86 * dip - 0.3 * spring,
        nod=16 * press - 10 * spring - 4 * rub,
        chin=-0.068 * press + 0.032 * rub,
        sway=0.052 * rub,
        bank=3 * rub,
        tilt=-4 * press + 13 * rub,
        turn=7 * rub,
        blink=_pulse(f, 0, 5, 25, 35),
        mood=smile,
        mouth=0.21 * rub,
        earL=19 * ears - 6 * perk,
        earR=14 * ears - 3 * perk + 6 * rub,
        foldL=0.66 * ears,
        foldR=0.52 * _pulse(f, 3, 9, 12, 21),
        upL=10 * smile,
        upR=4 * smile,
        outL=-12 * smile,
        outR=-3 * smile,
        tie=10 * ears - 7 * perk,
        flick=-8 * rub,
    )


def caught(f):
    # Trigger after hover dwell. Recenter the pupils behind closed lids.
    glance = _pulse(f, 0, 3, 24, 26)
    sneak = _pulse(f, 3, 9, 18, 28)
    shut = _pulse(f, 17, 25, 26, 28)
    snap = _pulse(f, 25, 29, 32, 39)
    stare = _pulse(f, 25, 28, 36, 44)
    return dict(
        lookX=-0.89 * glance,
        lookY=0.16 * glance,
        blink=0.55 * _pulse(f, 4, 9, 26, 28) + 0.45 * shut,
        turn=-14 * sneak,
        tilt=-6 * sneak,
        sway=-0.045 * sneak,
        peek=0.047 * sneak,
        nod=5 * sneak + 8 * shut - 8 * snap,
        rise=-0.033 * sneak + 0.054 * snap,
        lean=-6 * snap,
        mouth=0.38 * snap,
        mood=-0.29 * stare,
        earL=9 * sneak - 6 * snap,
        earR=-5 * sneak - 7 * snap,
        foldR=0.32 * _pulse(f, 27, 31, 31, 39),
        outL=12 * stare,
        outR=10 * stare,
        tie=9 * _pulse(f, 28, 32, 32, 42),
    )


def _held(weight, swing=0.0, kick=0.0, tuck=0.0):
    """Shared suspension pose; opposite paw reaches as each foot pulls up."""
    w = weight
    p = dict(
        jump=0.232 * w + 0.023 * tuck,
        rise=-0.028 * w,
        squash=-0.31 * w,
        chin=0.036 * w,
        sway=0.071 * swing,
        bank=6 * swing,
        twist=-9 * kick,
        nod=6 * w + 5 * tuck,
        tilt=-9 * swing,
        turn=-7 * swing,
        blink=0.0,
        lookY=0.68 * w - 0.42 * tuck,
        lookX=-0.39 * swing,
        mood=-0.74 * w,
        mouth=0.29 * w + 0.36 * tuck,
        tie=7 * w + 8 * tuck,
        flick=-15 * swing,
    )
    for side, sign in [("L", 1), ("R", -1)]:
        k = sign * kick
        p["step" + side] = 0.074 * w + 0.064 * k
        p["stride" + side] = 0.103 * k
        p["toe" + side] = -6 * w + 14 * k
        p["up" + side] = (19 if side == "L" else 9) * w - 31 * k
        p["out" + side] = 34 * w - 11 * k
        p["wave" + side] = -21 * k
        p["ear" + side] = 9 * w + 8 * sign * swing
        p["fold" + side] = 0.21 * w + 0.31 * tuck
    return p


def drag_in(f):
    p = _held(_ease(f, 3, 11))
    pull = _pulse(f, 0, 4, 5, 12)
    lag = _pulse(f, 3, 8, 8, 15)
    p["jump"] = 0.232 * _ease(f, 2, 9) + 0.043 * lag
    p["chin"] = 0.036 * _ease(f, 0, 3)
    p["nod"] -= 14 * pull
    p["mouth"] += 0.52 * pull
    p["rise"] += 0.044 * pull
    for side in "LR":
        p["up" + side] -= 22 * lag
        p["fold" + side] += 0.4 * lag
    return p


def drag(f):
    # One pendulum arc each way, two kick pairs. Pause at the splice.
    if f == 0 or f == 32:
        return _held(1.0)
    t = tau * f / 32
    phase = t - 0.5 * sin(2 * t) / 2 - 0.5 * sin(4 * t) / 4
    return _held(1.0, sin(phase), sin(2 * phase), 0.5 * (1 - cos(4 * phase)))


def drag_out(f):
    # Reach down before contact; let the knees and then ears absorb the weight.
    p = _held(1.0 - _ease(f, 0, 8))
    p["jump"] = 0.232 * (1.0 - _ease(f, 0, 9))
    land = _pulse(f, 8, 12, 12, 18)
    settle = _pulse(f, 13, 18, 18, 26)
    flop = _pulse(f, 9, 14, 14, 22)
    p["rise"] += -0.092 * land + 0.019 * settle
    p["squash"] += 0.68 * land - 0.14 * settle
    p["nod"] += 12 * land - 4 * settle
    p["blink"] = _pulse(f, 7, 10, 12, 17)
    p["tie"] += 10 * flop
    for side in "LR":
        p["out" + side] += 20 * _pulse(f, 2, 9, 11, 21)
        p["ear" + side] += 13 * flop
        p["fold" + side] += 0.41 * flop
    return p


CLIPS = {
    "Pet": (38, "once", pet),
    "Caught": (44, "once", caught),
    "DragIn": (15, "enter", drag_in),
    "Drag": (32, "hold", drag),
    "DragOut": (26, "exit", drag_out),
}
