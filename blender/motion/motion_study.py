"""Boxing, running and ball takes shared by the 30 Hz score and camera studies."""

from math import cos, pi, sin, sqrt, tau

import ball
from performances import arc
from side import CLIPS as SIDE_CLIPS
from side import ease, profile, pulse
from timing import retime

HITS = (25, 35, 44, 52, 60, 67, 74, 81, 87, 93, 99, 104,
        109, 113, 116, 120, 123, 127, 130, 134, 137, 141, 144, 148, 151, 155)


def punch(f, offset):
    # A probing jab gets a longer wind-up than a punch in the final flurry.
    for i in range(offset, len(HITS), 2):
        t = HITS[i]
        before = min(5, t-HITS[i-1]) if i else 5
        after = min(6, HITS[i+1]-t) if i+1 < len(HITS) else 6
        if t-before <= f <= t+after:
            phase = (f-t)/(before if f < t else after)
            return cos(pi*phase/2)**2
    return 0


def stance(p, f):
    # Lift before spreading; plant each foot before the other leaves.
    for side, start, stop in (("R", 0, 157), ("L", 10, 177)):
        open_step = pulse(f, start, start+4, start+5, start+9)
        close_step = pulse(f, stop, stop+5, stop+7, stop+12)
        wide = pulse(f, start+2, start+7, stop+2, stop+10)
        p["step"+side] = .115*open_step + .12*close_step
        p["sidestep"+side] = .114*wide
        p["splay"+side] = 14*wide
        p["sway"] += (.064 if side == "R" else -.064)*(open_step+close_step)


def boxer(f):
    guard = pulse(f, 0, 17, 176, 198)
    drive = pulse(f, 14, 31, 155, 166)
    back = pulse(f, 156, 164, 165, 176)
    duck = pulse(f, 44, 52, 53, 63) + pulse(f, 73, 81, 82, 92) + pulse(f, 161, 171, 172, 182)
    # The eyes lead the shoulders through a high cross, duck and return.
    turn, lift = arc(f, (
        (0, 0, 0), (15, -5, 0), (25, 6, .12), (35, -7, .16), (44, -13, .5),
        (52, -23, 0), (61, 12, .2), (73, -16, .92), (82, -23, 0),
        (92, 14, .1), (104, -7, .35), (114, 0, 0), (141, 0, 0),
        (155, -13, .83), (163, 17, 1), (173, -20, 0), (183, 5, 0), (198, 0, 0),
    ))
    # The head takes a little longer than four punches to come around.
    # Turn first, roll through the beat and let the shoulders follow one frame later.
    rock = pulse(f, 89, 107, 149, 160)
    phase = tau*(f-103)/16
    wave = rock*cos(phase)
    chin = rock*sin(phase)
    shoulder = rock*cos(phase-tau/16)
    turn += 11*rock*cos(phase+tau/16)
    left, right = punch(f, 0), punch(f, 1)
    rapid = ease(f, 76, 107)
    weight = (left-right)*(1-.75*rapid)
    load = sum((-1)**i*pulse(f, t-9, t-6, t-5, t) for i, t in enumerate(HITS[:3]))
    coil = abs(load)
    brace = pulse(f, 8, 21, 161, 185)
    p = dict(
        lean=4*guard + 3*drive - 8*back + 7*duck - 5*lift - 2*coil, forward=.075*drive-.065*back-.02*coil,
        rise=-.05*guard-.073*brace-.052*duck+.058*lift+.04*chin-.047*coil,
        squash=.47*duck-.14*lift+.2*coil,
        nod=4*guard - 6*drive + 21*duck - 15*lift - 8*chin - 3*rock, turn=turn,
        tilt=.44*turn+14.5*wave, bank=5.5*shoulder-2*load, twist=8*weight+5*shoulder+.48*turn-5*load,
        sway=.055*weight+.075*shoulder-.081*duck-.045*load, tie=7*drive-6*duck, flick=9*shoulder+12*weight,
        mouth=.4*drive+.22*back, mood=-.38*guard, lookY=.24*guard+.25*duck, lookX=-.02*turn,
        blink=pulse(f, 3, 6, 7, 11) + pulse(f, 168, 171, 172, 176),
    )
    stance(p, f)
    # Keep the guard near the chest. A hood-space target sweeps the fists
    # through the full head turn and turns short jabs into high hooks.
    center = -.075 + .55*p["sway"] + .006*turn + .06*wave
    for hit, recover, side, sign in ((left, right, "L", 1), (right, left, "R", -1)):
        p["stage"+side] = guard
        if guard:
            p["stageX"+side] = center + sign*(.355-.15*hit+.02*recover)
            p["stageD"+side] = 1.035+.27*hit-.025*recover+.09*duck
            p["stageZ"+side] = (1.12+.29*p["rise"]+.05*lift-.18*duck+.03*chin
                                +(.17+.07*rapid)*hit-.035*recover)
    return p


def run(f):
    # The seam is the passing pose, with the left foot moving forward.
    a = tau*(f % 20)/20
    swing = sin(a)
    p = profile(1, yaw=12, turn=16, lean=5, rise=-.045*cos(2*a), squash=.29*cos(2*a),
                sway=-.044*cos(a), twist=8*swing, nod=2*sin(2*a), tie=-8*cos(2*a),
                upL=-25*swing+11, upR=25*swing+6, reachL=-.18*swing, reachR=.18*swing,
                flick=10*swing, jump=.082*max(0, -cos(2*a))**2)
    for side, offset in (("L", 0), ("R", 10)):
        t = (f-offset+10) % 20 - 10
        lift, stride, toe = arc(t, (
            (-7, 0, 0, 0), (-5, .13, -.235, -17), (-2, .25, -.17, -10),
            (0, .21, 0, 5), (4, .103, .244, 15), (5, .072, .228, 10), (7, 0, 0, 0),
        ))
        p["step"+side], p["stride"+side], p["toe"+side] = lift, stride, toe
    return p


def bridge(name):
    n, kind, sample = retime(SIDE_CLIPS[name])

    def take(f):
        p = sample(f)
        # Open the profile toward the viewer. Turn with the hop, then brake
        # or accelerate on the grounded foot, including an early SideOut.
        facing = p["yaw"] / -58
        p["yaw"] += 12*facing
        p["turn"] += 16*facing
        if name == "SideLook":
            p["turn"] -= 16*pulse(f, 5, 20, 46, 62)
        if name != "SideIn" and f < 6:
            t = f
        elif name != "SideOut" and f > n-6:
            t = f-n
        else:
            return p
        w = 1-ease(abs(t), 0, 6)
        # Approach only the grounded pass; do not blend in a partial jump.
        for key, value in run(2*sin(t/2)).items():
            p[key] += w*(value-p[key])
        return p

    return n, kind, take


def juggling(name):
    n, kind, sample = ball.CLIPS[name]

    def take(f):
        p = sample(f)
        if not p.get("stageL"):
            return p
        # Roll the cradle towards the chest along the ball's surface.
        # Once clear of the ball, let the paws settle close to the jacket.
        tuck = .17*pulse(f, 12, 41, 104, 137) + .105*pulse(f, 104, 115, 135, 159)
        relax = pulse(f, 56, 69, 81, 96)
        half = sqrt(.516**2 - .235**2 - .065**2)
        narrow = half - sqrt(half**2 + .065**2 - (.065+tuck)**2)
        for side, sign in (("L", 1), ("R", -1)):
            p["stageD"+side] -= tuck + .125*relax
            p["stageX"+side] -= sign*narrow*p["ballSize"]
        free = pulse(f, 60, 70, 80, 90)
        p["stageXR"] += .27*free
        p["stageXL"] += .036*free
        p["stageZR"] += .07*free
        p["stageZL"] -= .037*free
        p["sway"] -= .105*pulse(f, 30, 47, 55, 68)
        if name == "Fumble":
            p["sway"] += .145*pulse(f, 96, 112, 126, 149)
        return p

    return n, kind, take


# Keep Foxtail outside both camera reels.
ORDER = "Boxer SideIn SideRun SideRun SideLook SideOut Toss Fumble".split()
_ACTING = {
    "Boxer": (198, "once", boxer),
    "SideIn": bridge("SideIn"),
    "SideRun": (20, "hold", run),
    "SideLook": bridge("SideLook"),
    "SideOut": bridge("SideOut"),
    "Toss": juggling("Toss"),
    "Fumble": juggling("Fumble"),
}

# Azimuth relative to Portrait, elevation, distance, gate width, target X/D/Z.
# The right paw is on screen left. Frame the projected prop as well as the head.
MAIN = {
    "Side": (16, -5, 9, 4.12, -.15, .22, 1.72),
    "Toss": (-66, 25, 9.6, 4.5, -.22, .43, 1.72),
    "Fumble": (56, 24, 10, 4.72, .32, .67, 1.63),
}
REVERSE = {
    "Side": (8, 28, 9, 4.36, -.18, .29, 1.80),
    "Toss": (73, -4, 9.6, 4.5, .27, .54, 1.72),
    "Fumble": (60, 0, 9.6, 4.5, .27, .54, 1.72),
}


def framed(name, lenses):
    if name == "Boxer":
        return _ACTING[name]
    n, kind, sample = _ACTING[name]
    profile_shot = name.startswith("Side")
    pan, tilt, distance, width, x, depth, height = lenses["Side" if profile_shot else name]

    def take(f):
        p = sample(f)
        # Keep one camera through the running loop and every possible cut to
        # SideOut. Let the actor turn to look back without counter-rotating.
        if profile_shot:
            w = {"SideIn": ease(f, 0, n), "SideOut": 1-ease(f, 0, n)}.get(name, 1)
        else:
            # Ease the wide throw angle in over 50 frames, before release.
            move = 50 if name == "Toss" and pan < 0 else min(48, n//4)
            w = pulse(f, 0, move, n-move, n)
        azimuth, elevation = pan, tilt
        if name == "Toss" and pan > 0:
            # From the low side, see the chest behind the hands at release;
            # open the profile as the ball rises so its descent clears the eyes.
            start = 1-ease(f, 53, 89)
            azimuth -= 42*start
            elevation -= 4*start
        p.update(shot=w, orbit=azimuth*w, overhead=elevation*w, distance=distance*w,
                 span=width*w, centerX=x*w, centerD=depth*w, centerZ=height*w)
        return p

    return n, kind, take


CLIPS = {name: framed(name, MAIN) for name in _ACTING}
ALTERNATES = {name: framed(name, REVERSE) for name in _ACTING}
MARKS = {
    **ball.MARKS,
    "Boxer": ((16, "抱架"), (25, "短拳"), (35, "换手"), (53, "下潜"), (81, "转肩"),
              (109, "加速"), (130, "连击"), (155, "末拳"), (171, "闪身"), (180, "收势")),
}
