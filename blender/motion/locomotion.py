"""Lean-relative motion. Work beats use 30 Hz; Walk and Bow use the original 24 Hz cues."""

from math import cos, pi, sin, tau


def _feet(p, f, half, working):
    # Leave both soles still across the weight transfer. All three foot
    # channels share a zero-slope envelope, including the toe rotation.
    for side, start in (("L", 0), ("R", half)):
        t = (f - start - (2 if working else 1)) / (half - (3 if working else 2))
        lift = sin(pi * t) ** 2 if 0 < t < 1 else 0.0
        sweep = -cos(pi * t)
        if working:
            p["step" + side] = (0.116 if side == "L" else 0.104) * lift
            p["stride" + side] = (0.055 + 0.056 * sweep) * lift
            p["toe" + side] = (7 + 13 * sweep) * lift
        else:
            p["step" + side] = 0.157 * lift
            p["stride" + side] = (0.035 + 0.20 * sweep) * lift
            p["toe" + side] = (4 + 31 * sweep) * lift
    return p


def working(f, brisk=False):
    f %= 32
    a = tau * f / 32
    if not brisk:
        a -= 0.09 * sin(2 * a)
    weight, beat = sin(a), sin(2 * a)
    # Warp the swing around the same two chest passes. The paw extends
    # early, rolls over a little late, then opens on the way back.
    push = sin(a + (0.08 if brisk else 0.44) * weight**2)
    roll = sin(a - (0.12 if brisk else 0.35) * weight**2)
    bounce = weight**2
    p = {
        "sway": -0.098 * weight,
        "bank": -5.6 * weight,
        "twist": 12.5 * push,
        "rise": 0.041 * bounce - 0.029 * beat,
        "squash": 0.29 * beat - 0.18 * bounce,
        "forward": 0.025 * push**2,
        "lean": 2.8 * push**2,
        "tilt": 6.1 * roll,
        "turn": -8.8 * weight,
        "nod": 3.7 * beat + 2.3 * bounce,
        "lookY": -0.13 * bounce,
        "lookX": -0.27 * push,
        "earL": 2.8 * roll + 2 * beat,
        "earR": -3.2 * roll + 2 * beat,
        "foldL": 0.098 * roll**2,
        "foldR": 0.075 * roll**2,
        "tie": 6 * beat,
        "flick": 9 * roll,
    }
    # The right paw is higher at rest; give the left a larger upstroke.
    for side, sign, extra in (("R", 1, 5), ("L", -1, 13)):
        x = sign * push
        p["reach" + side] = 0.09 * x + 0.045 * x * x
        p["punch" + side] = max(0.0, x) ** (2.2 if brisk else 1.65)
        p["up" + side] = 24 * sign * weight + extra * bounce
        p["out" + side] = -12 * x + 8 * bounce - 4 * beat
        p["wave" + side] = 19 * sign * roll
    return _feet(p, f, 16, True)


def groove(f):
    """Two short double steps. Keep Working's incoming velocity at each splice."""
    t = f % 16
    k = tau * t / 16
    accent = sin(k) ** 2
    # At the chest pass the velocity ratio is (1 - 2 * .09) / 2. Vary
    # amplitude instead of accelerating the wrist through the cheek.
    p = working(2 * t, brisk=True)
    for key in p:
        if not key.startswith("punch"):
            p[key] *= .41 + .24 * accent
    p["tilt"] += 3.2 * accent * sin(k)
    # The second pair flicks higher and rounds out towards the cheeks.
    p["blink"] = _ease(f, 8.5, 11) - _ease(f, 12, 15.5)
    p["mood"] = 0.69 * sin(k / 2) ** 2
    p["mouth"] = (0.15 if f < 16 else 0.36) * sin(k / 2) ** 2
    for side, start in (("L", 0), ("R", 8)):
        u = (t - start - 0.5) / 7
        lift = sin(pi * u) ** 2 if 0 < u < 1 else 0.0
        p["step" + side] = 0.095 * lift
        p["stride" + side] = (0.062 - 0.085 * cos(pi * u)) * lift
        p["toe" + side] = (6 - 11 * cos(pi * u)) * lift
        p["punch" + side] *= 0.56 if f < 16 else 0.68
        p["out" + side] += (6 if f < 16 else 13) * accent
    return p


def walk(f):
    f %= 24
    a = tau * f / 24
    weight, beat = sin(a), sin(2 * a)
    swing = sin(a - 0.51 * weight**2)
    p = {
        "sway": -0.094 * weight,
        "bank": -4.5 * weight,
        "twist": 11 * swing,
        "rise": 0.043 * weight**2 - 0.032 * beat,
        "squash": 0.32 * beat,
        "forward": 0.021 * weight**2,
        "lean": 3.5 * weight**2,
        "tilt": 2.7 * swing,
        "turn": -3 * weight,
        "nod": 2.5 * beat,
        "earL": 3 * swing + 2 * beat,
        "earR": -3 * swing + 2 * beat,
        "tie": 8 * beat,
        "flick": 12 * swing,
    }
    for side, x in (("L", -swing), ("R", swing)):
        p["up" + side] = 16 * x - 4 * x * x
        p["reach" + side] = 0.047 * x
        p["out" + side] = 9 * x * x - 4 * x
        p["wave" + side] = 9 * x
    return _feet(p, f, 12, False)


def _ease(f, start, end):
    t = min(1.0, max(0.0, (f - start) / (end - start)))
    return t * t * (3 - 2 * t)


def bow(f):
    def pose(start, arrive, release, end):
        return _ease(f, start, arrive) - _ease(f, release, end)

    # Open out before lifting. The wrist finishes the wave while the
    # shoulder is already descending. Hands sweep back clear of the hood.
    greet = pose(0, 7, 14, 22)
    spread = pose(0, 5, 17, 25)
    lift = pose(3, 9, 15, 24)
    wave = pose(6, 9, 9, 12) - pose(9, 12, 12, 16) + 0.8 * pose(12, 16, 16, 21)
    chest = pose(17, 29, 40, 58)
    head = pose(20, 31, 43, 61)
    sweep = pose(19, 30, 41, 56)
    rebound = pose(54, 60, 60, 66)
    ears = pose(23, 34, 44, 62)
    p = {
        "sway": -0.064 * greet,
        "bank": -4 * greet,
        "twist": -6 * lift,
        "rise": 0.039 * greet - 0.133 * chest + 0.016 * rebound,
        "lean": -4 * greet + 14.6 * chest,
        "forward": 0.067 * chest,
        "squash": -0.22 * greet + 0.55 * chest,
        "nod": -6 * lift + 22.7 * head - 2.8 * rebound,
        "peek": 0.063 * head,
        "chin": -0.073 * head,
        "tilt": -7 * greet + 2 * wave,
        "turn": 5 * greet,
        "lookY": 0.24 * greet - 0.65 * pose(16, 22, 42, 54),
        "blink": pose(18, 23, 45, 53),
        "mood": 0.66 * pose(1, 8, 51, 65),
        "mouth": 0.31 * pose(4, 9, 13, 19),
        "upL": 66 * lift + 6 * wave - 23 * sweep,
        "outL": 39 * spread + 11 * wave + 19 * sweep,
        "reachL": 0.054 * lift - 0.044 * sweep,
        "waveL": 26 * wave,
        "upR": -10 * greet - 27 * sweep,
        "outR": 13 * greet + 20 * sweep,
        "reachR": -0.045 * sweep,
        "waveR": -11 * sweep,
        "earL": 6 * lift + 13 * ears - 4 * rebound,
        "earR": -3 * greet + 16 * ears - 5 * rebound,
        "foldL": 0.57 * ears - 0.09 * rebound,
        "foldR": 0.5 * ears - 0.08 * rebound,
        "tie": 14 * pose(24, 32, 36, 50) - 7 * pose(48, 57, 57, 65),
        "flick": 10 * lift - 4 * wave,
    }
    return p


CLIPS = {
    "Working": (32, "loop", working),
    "Walk": (24, "loop", walk),
    "Bow": (66, "once", bow),
}
