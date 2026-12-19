"""Daimao task poses, 24 fps. R is the paw on the viewer's left."""


def _ease(f, start, end):
    t = (f - start) / (end - start)
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    return t**3 * (10 + t * (6 * t - 15))


def _beat(f, start, peak, release, end):
    return _ease(f, start, peak) - _ease(f, release, end)


def _thinking(f):
    # The eyes check a second point. The head follows only a few degrees,
    # keeping the weight of the cheek on the same paw.
    inhale = _beat(f, 0, 24, 24, 60)
    glance = _beat(f, 13, 17, 41, 46)
    follow = _beat(f, 17, 29, 44, 57)
    press = _beat(f, 24, 34, 36, 49)
    ear = _beat(f, 29, 38, 38, 53)
    return dict(
        lookX=0.66 - 0.85 * glance,
        lookY=0.49 + 0.24 * glance,
        blink=0.035 + 0.094 * press,
        mood=-0.18 - 0.14 * press,
        rise=-0.028 + 0.013 * inhale,
        breath=-0.32 + 0.79 * inhale,
        sway=-0.038 - 0.006 * press,
        bank=-2.6 - 0.5 * press,
        lean=3.5,
        turn=6.0 - 8 * follow,
        tilt=-10.0 - 2.4 * press,
        nod=2.0 - 2 * follow,
        chin=-0.026 - 0.009 * press,
        peek=0.022,
        upR=38.0 - 0.9 * press,
        outR=2.0,
        reachR=0.069,
        waveR=15.0 + 3 * press,
        twist=12.0,
        cradle=1.0,
        upL=3.0 + 0.8 * inhale,
        outL=-6.0,
        reachL=0.012,
        earR=6.0 + 2 * ear,
        earL=-2.0 + 1.3 * follow,
        foldR=0.09 + 0.045 * ear,
        tie=2.0 - 1.4 * inhale,
    )


def _waiting(f):
    # Keep the clasp rigid in chest space; both paws ride the same breath.
    inhale = _beat(f, 0, 23, 23, 60)
    soften = _beat(f, 30, 36, 37, 46)
    settle = _beat(f, 32, 40, 40, 54)
    return dict(
        upL=14.0,
        upR=5.0,
        outL=-14.0,
        outR=-3.0,
        reachL=0.024,
        reachR=0.024,
        lookY=0.78 - 0.29 * soften,
        blink=0.118 * soften,
        mood=-0.32,
        rise=-0.045 + 0.015 * inhale,
        breath=-0.4 + 0.88 * inhale,
        lean=4.0 - 0.6 * inhale,
        peek=0.039,
        chin=0.016 - 0.006 * settle,
        nod=-10.0 + 1.9 * settle,
        tilt=2.5 + 0.9 * settle,
        earL=5.0 + 1.4 * settle,
        earR=4.0 + 1.1 * settle,
        foldL=0.075 + 0.03 * settle,
        foldR=0.055 + 0.025 * settle,
        tie=3.0 - 1.5 * inhale,
    )


def _transition(hold, f, duration, entering, timing):
    """Stagger groups while using the loop boundary as the single pose source."""
    pose = hold(0)
    for key, value in pose.items():
        start, end = timing.get(key, (1, duration - 1))
        weight = _ease(f, start, end)
        pose[key] = value * (weight if entering else 1.0 - weight)
    return pose


def _thinking_in(f):
    p = _transition(
        _thinking,
        f,
        14,
        True,
        {
            "lookX": (0, 4),
            "lookY": (1, 5),
            "turn": (2, 9),
            "upR": (3, 11),
            "reachR": (3, 8),
            "waveR": (5, 12),
            "cradle": (3, 11),
            "tilt": (5, 14),
            "chin": (7, 14),
            "nod": (7, 14),
            "earR": (7, 14),
            "foldR": (8, 14),
            "tie": (5, 14),
        },
    )
    # Arc forward before bringing the paw back under the cheek.
    p["reachR"] += 0.035 * _beat(f, 3, 7, 7, 12)
    p["nod"] -= 3 * _beat(f, 2, 7, 7, 13)
    return p


def _thinking_out(f):
    p = _transition(
        _thinking,
        f,
        11,
        False,
        {
            "lookX": (0, 4),
            "lookY": (0, 4),
            "tilt": (0, 8),
            "chin": (0, 6),
            "upR": (2, 10),
            "reachR": (4, 11),
            "waveR": (2, 8),
            "foldR": (4, 11),
            "earR": (3, 11),
            "cradle": (2, 10),
        },
    )
    p["reachL"] += 0.026 * _beat(f, 1, 6, 6, 11)
    return p


def _waiting_in(f):
    p = _transition(
        _waiting,
        f,
        12,
        True,
        {
            "lookY": (0, 4),
            "upL": (1, 8),
            "upR": (1, 8),
            "outL": (2, 9),
            "outR": (2, 9),
            "nod": (3, 11),
            "earL": (5, 12),
            "earR": (4, 11),
            "tie": (5, 12),
        },
    )
    p["rise"] -= 0.019 * _beat(f, 0, 6, 6, 12)
    return p


def _waiting_out(f):
    return _transition(
        _waiting,
        f,
        10,
        False,
        {
            "lookY": (0, 4),
            "nod": (0, 8),
            "outL": (0, 7),
            "outR": (0, 7),
            "upL": (2, 9),
            "upR": (2, 9),
            "earL": (3, 10),
            "earR": (3, 10),
            "tie": (4, 10),
        },
    )


CLIPS = {
    "ThinkingIn": (14, "enter", _thinking_in),
    "Thinking": (60, "hold", _thinking),
    "ThinkingOut": (11, "exit", _thinking_out),
    "WaitingIn": (12, "enter", _waiting_in),
    "Waiting": (60, "hold", _waiting),
    "WaitingOut": (10, "exit", _waiting_out),
}
