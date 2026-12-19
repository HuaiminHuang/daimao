"""Percussion and a high-five curtain call. All movements return to Lean."""

from math import exp, sin

from side import ease, pulse


def drum(f):
    def hit(times):
        return max(pulse(f, t - 4, t, t, t + 4) for t in times)

    left = hit((24, 38, 45, 53, 62))
    right = hit((17, 31, 41, 49, 62))
    reach = pulse(f, 4, 13, 66, 78)
    last = pulse(f, 55, 61, 63, 70)
    pause = pulse(f, 60, 64, 68, 74)
    beat = max(left, right)
    return dict(
        drum=pulse(f, 2, 10, 69, 78),
        play=reach,
        hitL=left,
        hitR=right,
        rise=0.031 * reach - 0.044 * beat - 0.027 * last,
        squash=0.38 * beat - 0.18 * reach,
        blink=pulse(f, 2, 5, 6, 10) + pulse(f, 58, 61, 63, 67),
        turn=4 * reach + 5 * (right - left),
        tilt=4 * (right - left) - 8 * pause,
        lean=-3 * reach + 4 * beat,
        nod=3 * reach + 5 * beat - 7 * pause,
        twist=10 * reach + 5 * (right - left),
        sway=0.052 * (right - left),
        upL=6 * reach,
        outL=23 * reach,
        upR=-3 * reach,
        outR=19 * reach,
        mood=0.42 * reach + 0.48 * pause,
        mouth=0.42 * pause,
        lookY=-0.53 * reach + 0.7 * pause,
        earL=-3 * reach + 5 * left + 5 * last,
        earR=-3 * reach + 6 * right + 4 * last,
        tie=6 * beat - 4 * reach,
        flick=7 * (left - right),
    )


def gong(f):
    present = pulse(f, 3, 14, 46, 59)
    strike = pulse(f, 18, 24, 24, 29)
    jump = pulse(f, 24, 29, 29, 38)
    wobble = (
        16 * sin(0.86 * (f - 24)) * exp(-0.112 * max(0, f - 24)) * pulse(f, 23, 24, 45, 52)
        if f >= 24
        else 0.0
    )
    peek = pulse(f, 32, 39, 44, 54)
    return dict(
        gong=pulse(f, 6, 13, 48, 54),
        carry=present,
        strike=strike,
        wobble=wobble,
        rise=0.057 * jump - 0.048 * strike,
        squash=0.32 * strike - 0.41 * jump,
        upL=9 * present - 6 * jump,
        upR=26 * present,
        outR=19 * present,
        outL=33 * present,
        lookX=-0.37 * present + 0.71 * jump,
        lookY=-0.34 * present + 0.69 * jump,
        nod=7 * strike - 14 * jump + 4 * peek,
        turn=-8 * present + 14 * jump,
        tilt=-5 * strike + 13 * peek,
        lean=4 * strike - 9 * jump,
        twist=8 * present,
        blink=pulse(f, 20, 23, 24, 27) + pulse(f, 37, 39, 40, 43),
        earL=12 * jump - 3 * peek,
        earR=15 * jump + 5 * peek,
        foldR=0.37 * jump,
        mouth=0.8 * jump,
        mood=-0.32 * peek,
        tie=13 * strike - 7 * jump,
    )


def clear(f):
    # Look up to ask for a high five, leap, hold the wink for the snapshot,
    # notice that the other paw is still up, then sheepishly put it away.
    ask = pulse(f, 0, 6, 8, 15)
    coil = pulse(f, 6, 12, 12, 17)
    jump = max(0.0, 0.194 * (1 - ((f - 21) / 5) ** 2))
    land = pulse(f, 23, 28, 28, 35)
    high = pulse(f, 11, 21, 46, 65)
    freeze = pulse(f, 28, 34, 46, 54)
    good = pulse(f, 12, 22, 51, 66)
    shy = pulse(f, 48, 54, 57, 70)
    return dict(
        jump=jump,
        high=high,
        burst=pulse(f, 24, 32, 39, 49),
        rise=0.022 * ask - 0.107 * coil + 0.039 * high - 0.131 * land - 0.018 * shy,
        squash=0.69 * coil + 0.93 * land - 0.32 * jump,
        bank=-3 * high,
        nod=-9 * ask + 12 * coil - 8 * high + 7 * land + 7 * shy,
        tilt=11 * freeze - 6 * shy,
        turn=6 * high + 9 * shy,
        sway=-0.078 * high,
        lean=6 * coil - 5 * high + 3 * land,
        blink=pulse(f, 8, 12, 13, 17) + pulse(f, 53, 56, 57, 61),
        winkL=pulse(f, 28, 33, 44, 49),
        lookX=0.56 * shy,
        lookY=0.65 * ask,
        upL=71 * high - 12 * coil,
        outL=41 * high,
        upR=8 * ask - 17 * high,
        outR=31 * high,
        waveL=18 * freeze,
        mood=0.98 * good,
        mouth=0.86 * good - 0.33 * freeze,
        earL=8 * coil - 4 * high + 11 * land,
        earR=7 * coil + 9 * land + 9 * shy,
        tie=-6 * high + 13 * land,
    )


def photo(f):
    # An apparently empty instant photo, two ears, then the late guest.
    raise_frame = pulse(f, 26, 42, 74, 91)
    sheet = pulse(f, 3, 14, 77, 91)
    duck = pulse(f, 0, 14, 17, 25)
    reach = pulse(f, 34, 50, 70, 86)
    surprise = pulse(f, 17, 25, 26, 34)
    smile = pulse(f, 32, 46, 71, 90)
    wink = pulse(f, 45, 51, 68, 77)
    tilt = pulse(f, 36, 49, 68, 88)
    return dict(
        paper=sheet,
        shutter=sheet * (1 - ease(f, 28, 43)),
        printLift=raise_frame,
        printTilt=5 * pulse(f, 4, 12, 16, 24) - 3.5 * raise_frame,
        holdCard=reach,
        rise=-0.144 * duck + 0.057 * surprise - 0.048 * raise_frame,
        squash=0.81 * duck - 0.26 * surprise + 0.29 * smile,
        lean=9 * duck - 3 * smile,
        turn=7 * duck + 6 * tilt,
        twist=10 * reach,
        nod=14 * duck - 7 * surprise - 6 * smile,
        tilt=-12 * tilt,
        sway=0.085 * smile,
        lookX=-0.59 * surprise,
        lookY=0.87 * surprise,
        blink=pulse(f, 6, 11, 17, 22) + pulse(f, 75, 79, 81, 87),
        winkR=wink,
        earL=17 * duck + 11 * pulse(f, 21, 24, 24, 29) - 3 * tilt,
        earR=15 * duck + 8 * tilt,
        foldL=0.35 * duck,
        foldR=0.45 * duck + 0.12 * tilt,
        mouth=0.87 * smile,
        mood=0.91 * smile,
        upR=19 * reach,
        upL=16 * reach,
        outL=14 * reach,
        outR=13 * reach,
        tie=7 * surprise - 6 * smile,
        burst=pulse(f, 47, 54, 60, 71),
    )


CLIPS = {
    "Drum": (80, "once", drum),
    "Gong": (62, "once", gong),
    "Clear": (72, "once", clear),
    "Photo": (96, "once", photo),
}
