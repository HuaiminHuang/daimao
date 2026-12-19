"""Contact-driven business: a grassy tip, a flask, a brass bell and a sleepy peek.

Pitches turn local +Z toward the lens. Positions use screen-right/depth/height.
The lip landmark comes from the current jaw, before the wrists are solved.
"""

from math import cos, radians, sin, tau

from performances import arc
from side import pulse

ROOT = ("Root", (0, 0, 0))
JOINTS = {
    "Flask": ("Paw.R", (-.58, -.49, .971)),
    "Horn": ("Paw.L", (.58, -.49, .971)),
    "Quaver": ROOT,
    "QuaverEcho": ROOT,
    "Fizz": ROOT,
}


def nibble(f):
    # Two short exploratory bites, a long pull with closed eyes, then a beat
    # checking the bristles before the little sneeze.
    hold = pulse(f, 3, 29, 203, 236)
    inspect = pulse(f, 6, 22, 39, 58) + pulse(f, 163, 181, 201, 222)
    touch = pulse(f, 38, 64, 161, 182)
    expect = pulse(f, 26, 42, 48, 60)
    tap = (pulse(f, 68, 76, 82, 90) + pulse(f, 97, 104, 109, 118)
           + pulse(f, 128, 135, 148, 158))
    pull = pulse(f, 121, 139, 146, 160)
    tickle = pulse(f, 182, 191, 193, 206)
    sneeze = pulse(f, 194, 201, 202, 214)
    recover = pulse(f, 203, 215, 220, 237)
    brush = pulse(f, 11, 27, 201, 224)
    # Take the bristles around the near eye on the way up, then draw a
    # low arc under the cheek both when offering and releasing the tip.
    around = pulse(f, 6, 22, 27, 45)
    under = pulse(f, 36, 49, 54, 64) + pulse(f, 161, 170, 174, 184)
    tilt = 6 * inspect + 3 * expect - 5 * tap - 7 * pull + 4 * recover
    x, d, z = arc(f, (
        (4, .34, .83, .98), (22, .79, 1.09, 1.02), (36, .85, 1.15, .93),
        (51, .84, 1.32, .79), (162, .86, 1.33, .74), (181, .87, 1.23, .92),
        (192, .99, 1.06, .84), (207, .86, 1.19, .92), (231, .45, .81, .98),
    ))
    return dict(
        bite=touch, nibble=hold, chew=tap, grass=.692 * brush,
        nibbleX=x*hold, nibbleD=d*hold, nibbleZ=z*hold,
        brushX=.2*around*hold, brushD=.09*under, brushZ=-.20*under,
        bristles=(.056 + .001*tap + .009*pull)*touch, lipLift=.008*tap*pull,
        pitch=(12 + 6 * inspect - 8 * tickle)*hold - (37 - 4*pull)*touch,
        sweep=(8 - 13 * inspect + 9 * sneeze)*hold - (54 + 6 * pull - 3*tap)*touch,
        bend=(4 * sin(tau * f / 28) - 8) * brush * (1 - touch),
        tipBend=(5 * sin(tau * (f-5) / 28) - 11) * brush * (1 - touch),
        tipDrop=9 * (sneeze - inspect) * (1 - touch),
        lookX=.77 * inspect + .24 * touch - .58 * recover,
        lookY=.43 * inspect - .84 * touch - .35 * tickle + .21 * recover,
        turn=14 * inspect + 8 * touch - 11 * sneeze, tilt=tilt,
        blink=(pulse(f, 3, 6, 7, 12) + pulse(f, 101, 105, 108, 113) + pulse(f, 131, 138, 150, 158)
               + pulse(f, 192, 198, 204, 211)),
        mouth=.79 * pulse(f, 44, 59, 166, 179) - .57 * tap + .59 * sneeze + .22 * recover,
        mood=.26 * hold + .39 * tap - .58 * tickle + .51 * recover,
        nod=-4 * inspect + 14 * touch + 2.6 * tap - 11 * pull - 8 * tickle + 16 * sneeze,
        lean=3 * inspect + 5 * touch - 8 * pull + 7 * sneeze,
        twist=9 * hold - 4 * tap, sway=.06 * inspect - .065 * pull - .035 * recover,
        rise=.04 * inspect - .053 * touch + .086 * pull - .106 * sneeze + .03 * recover,
        squash=.22 * tap + .48 * sneeze, breath=.43 * sin(f / 14) * hold,
        earL=8 * tap - 7 * expect + 12 * sneeze, earR=8 * inspect - 6 * pull + 9 * sneeze,
        foldL=.23 * tap + .33 * sneeze, foldR=.15 * expect + .43 * sneeze,
        upL=24 * hold, upR=-12 * inspect + 13 * pull, outR=10 * hold + 15 * sneeze,
        tie=6 * tap + 12 * sneeze, flick=-8 * inspect,
    )


def potion(f):
    hold = pulse(f, 0, 25, 186, 209)
    ready = pulse(f, 0, 7, 202, 209)
    see = pulse(f, 5, 18, 35, 53)
    sip = pulse(f, 30, 54, 129, 148)
    gulp = sum(pulse(f, k, k+6, k+7, k+15) for k in (54, 77, 105))
    bottom = pulse(f, 82, 115, 122, 140)
    sigh = pulse(f, 134, 152, 157, 179)
    perk = pulse(f, 152, 168, 181, 205)
    return dict(
        flask=hold, sip=sip, bottleSize=pulse(f, 13, 27, 170, 186),
        bottleTip=166 * ready - 58 * sip - 45 * bottom - 7 * gulp,
        bottleTurn=-23 * ready + 2 * sip,
        fizz=pulse(f, 116, 135, 160, 182), sparkleAge=(f-115) if 115 < f < 182 else 0,
        nod=14 * see - 15 * sip - 23 * bottom - 5 * gulp + 11 * sigh - 8 * perk,
        turn=-15 * see + 10 * sip + 7 * perk, tilt=7 * see - 8 * sigh + 5 * perk,
        lookX=-.7 * see - .36 * sip + .45 * perk, lookY=-.85 * see + .75 * bottom + .31 * perk,
        blink=(pulse(f, 26, 29, 30, 35) + pulse(f, 78, 83, 87, 94)
               + pulse(f, 113, 119, 151, 162)),
        mood=.23 * hold + .72 * perk,
        mouth=.47 * pulse(f, 42, 51, 133, 141) + .22 * gulp + .73 * sigh,
        rise=-.063 * see + .031 * sip + .039 * bottom - .065 * sigh + .053 * perk,
        breath=.23 * sip + .66 * sigh, lean=5 * see - 9 * sip - 7 * bottom + 5 * sigh,
        sway=-.057 * see + .052 * sip, twist=6 * hold - 9 * bottom,
        earL=5 * see - 6 * bottom + 10 * sigh, earR=7 * gulp - 6 * perk + 7 * sigh,
        foldL=.21 * see + .27 * sigh, foldR=.23 * sigh,
        tie=9 * gulp - 6 * bottom + 7 * sigh, upL=26 * hold, upR=29 * hold,
    )


def horn(f):
    hold = pulse(f, 0, 26, 202, 227)
    ready = pulse(f, 0, 7, 220, 227)
    wind = pulse(f, 22, 35, 38, 48) + .76 * pulse(f, 85, 94, 95, 105)
    blow = pulse(f, 24, 43, 141, 163)
    note = sum(pulse(f, a, a + 3, b, b + 4) for a, b in ((46, 56), (64, 79), (102, 134)))
    glory = pulse(f, 96, 121, 131, 149)
    echo = pulse(f, 150, 169, 183, 209)
    return dict(
        trumpet=hold, blow=blow, note=note, hornSize=pulse(f, 14, 27, 188, 202),
        hornTip=125 * ready - 20 * blow - 10 * note - 26 * glory + 8 * echo,
        hornTurn=47 * ready + 8 * blow + 9 * glory,
        trill=f if 42 < f < 177 else 0,
        nod=9 * hold - 12 * wind - 6 * blow - 6 * note - 12 * glory + 8 * echo,
        turn=12 * hold + 11 * blow - 36 * echo, tilt=-4 * hold + 6 * glory - 9 * echo,
        lookX=.64 * hold - 1.5 * echo, lookY=-.5*hold + .39 * blow + .79 * glory + .71 * echo,
        mouth=.48 * wind + .39 * pulse(f, 37, 43, 141, 155) + .34 * note + .31 * echo,
        blink=pulse(f, 34, 38, 41, 45) + pulse(f, 98, 104, 132, 145) + pulse(f, 187, 190, 191, 197),
        mood=.76 * blow - .42 * echo,
        breath=.84 * wind - .41 * note, squash=.28 * note - .23 * glory,
        lean=-5 * wind + 5 * note - 9 * glory + 3 * echo,
        sway=.092 * blow - .064 * echo, bank=4 * blow, twist=15 * blow - 7 * echo,
        rise=.049 * wind - .048 * note + .096 * glory - .067 * echo,
        earL=9 * note - 6 * wind + 6 * echo, earR=6 * note - 9 * echo,
        foldL=.14 * note + .33 * echo, foldR=.19 * glory,
        upL=25 * hold, upR=30 * hold, tie=9 * note + 5 * echo, flick=-7 * wind + 9 * glory,
    )


def doze_peek(f):
    # Keep the two supporting balls planted as the chin leaves them. The
    # turn toward the sound starts with one ear, then the eyes, then the head.
    lower = pulse(f, 9, 52, 220, 261)
    plant = pulse(f, 2, 43, 225, 266)
    reach = pulse(f, 1, 18, 240, 267)
    drowsy = pulse(f, 12, 36, 86, 98) + pulse(f, 142, 153, 222, 237)
    sound = pulse(f, 76, 84, 98, 118)
    peek = pulse(f, 90, 111, 130, 166)
    turn = pulse(f, 98, 116, 132, 151)
    resettle = pulse(f, 142, 166, 200, 226)
    yawn = pulse(f, 204, 219, 224, 246)
    shake = pulse(f, 235, 247, 249, 269)
    air = cos(tau * f / 79) * lower
    p = dict(
        prone=lower, breath=.19 * air + .71 * yawn,
        lean=61 * lower, rise=-.012 * lower + .016 * peek + .02 * shake,
        chin=.038 * lower + .046 * peek, peek=-.115 * peek,
        turn=-10 * lower + 42 * turn + 12 * resettle,
        tilt=-6 * lower + 10 * pulse(f, 90, 111, 130, 160) + 13 * resettle + 7 * shake,
        nod=18 * lower + .69 * air - 26 * peek - 9 * yawn - 5 * shake,
        blink=drowsy + pulse(f, 129, 132, 133, 138) + pulse(f, 246, 249, 250, 256),
        lookX=.64 * pulse(f, 85, 93, 129, 143), lookY=.47 * peek,
        mouth=.19 * peek + .73 * yawn, mood=.43 * resettle + .25 * shake,
        earL=9 * lower + 6 * sound - 4 * peek, earR=12 * lower - 13 * sound - 7 * shake,
        foldL=.28 * lower - .19 * peek, foldR=.34 * lower - .33 * sound,
        tie=-12 * lower + 7 * shake, flick=8 * turn,
    )
    for side, x in (("L", .008), ("R", -.684)):
        p["stage" + side] = plant
        p["stageX" + side] = x * reach
        p["stageD" + side] = (1.55 - .14 * (1-lower)) * reach
        p["stageZ" + side] = (.276 + .59 * (1 - plant)) * reach
    return p


CLIPS = {
    "Nibble": (240, "once", nibble), "Potion": (210, "once", potion),
    "Horn": (228, "once", horn), "DozePeek": (270, "once", doze_peek),
}
MARKS = {
    "Nibble": ((24, "发现绒穗"), (64, "送到嘴边"), (79, "轻咬"), (106, "再试一口"),
               (144, "闭眼拉住"), (181, "仔细端详"), (201, "打喷嚏")),
    "Potion": ((23, "端详瓶子"), (54, "瓶口贴唇"), (83, "咕嘟"), (117, "仰头喝完"), (170, "精神了")),
    "Horn": ((35, "吸气"), (49, "短音"), (73, "应答"), (123, "吹长音"), (175, "听见回声")),
    "DozePeek": ((54, "趴下"), (84, "右耳先听"), (119, "抬眼寻找"), (176, "侧脸枕爪"), (221, "打哈欠")),
}


def _axis(pitch, turn):
    a, b = radians(pitch), radians(turn)
    return (sin(a)*sin(b), sin(a)*cos(b), cos(a))


def _along(p, axis, delta):
    return tuple(x + u * delta for x, u in zip(p, axis))


def aim(p, lip, normal, up=(0, 0, 1)):
    """Spin around a fixed contact, then clear both paws against the fleece."""
    def target(side, weight, mark):
        p["stage" + side] = weight
        for axis, v in zip("XDZ", mark):
            p["stage" + axis + side] = v

    if p.get("nibble"):
        a, b = radians(p["pitch"]), radians(p["sweep"])
        direction = (sin(b), sin(a) * cos(b), cos(a) * cos(b))
        # Bite the flexible ends, keeping the seed core outside the cheek.
        # As the jaw closes on the long pull, roll the tip up with the lip.
        tip = _along(_along(lip, normal, p["bristles"]), up, p["lipLift"])
        grip = _along(tip, direction, -1.88 * p["grass"])
        target("L", p["nibble"], tuple(
            p["nibble" + k] * (1-p["bite"]) + x * p["bite"] + p["brush" + k]
            for k, x in zip("XDZ", grip)
        ))
    drink = p.get("flask", 0)
    hold = drink or p.get("trumpet", 0)
    if not hold:
        return
    if drink:
        rest = (-.26, 1.34, 1.61)
        touch, angle, heading = p["sip"], p["bottleTip"], p["bottleTurn"]
        radius, offset = .493, .48
    else:
        rest = (.016, 1.33, 1.49)
        touch, angle, heading = p["blow"], p["hornTip"], p["hornTurn"]
        radius, offset = .382, .655
    mouth = _along(lip, normal, .043 if drink else .04)
    origin = tuple(a * (1-touch) + b * touch for a, b in zip(rest, mouth))
    across = (cos(radians(heading)), -sin(radians(heading)), 0)
    for side, sign in (("L", 1), ("R", -1)):
        if not drink and side == "R":
            # Carry the horn just below the taper so the near wrist does
            # not cover the mouthpiece on either the short or the long note.
            center = _along(origin, _axis(angle, heading), .536)
            support = _along(center, _axis(angle - 90, heading), -.132)
            target(side, hold, _along(support, across, -.358))
        else:
            center = _along(origin, _axis(angle, heading), offset)
            target(side, hold, _along(center, across, sign * radius))


def pose(stage):
    v = stage.v
    # Invert the leading paw target after clearance. As the prop comes out
    # of the paw, scale the prop's radius and reach but keep the paw round.
    for bone, key, side, reach, radius in (
        ("Flask", "bottle", "R", .48, .493), ("Horn", "horn", "L", .655, -.382),
    ):
        size, angle, heading = (v(key + k) for k in ("Size", "Tip", "Turn"))
        origin = (0, 0, 0)
        if size:
            across = (cos(radians(heading)), -sin(radians(heading)), 0)
            center = _along(stage.grip(side), across, radius * size + (.276 if side == "R" else -.276) * (1-size))
            origin = _along(center, _axis(angle, heading), -reach * size)
        stage.place(bone, size, origin, (angle, 0, heading))
    t = v("sparkleAge") / 67
    stage.place("Fizz", v("fizz"), (-.07, 1.29, 1.03 + t*1.52), (0, 17*sin(tau*t), 0))
    for name, delay, size in (("Quaver", 0, 1), ("QuaverEcho", 9, .68)):
        age = v("trill") - delay
        # Finish each ascent before reusing its bone for the next note.
        beats = ((46, 64), (64, 92), (103, 124), (124, 152))
        start, end = next(((a, b) for a, b in beats if a <= age < b), beats[0])
        t = (age - start)/(end - start)
        scale = size * pulse(t, 0, .26, .61, 1)
        stage.place(name, scale, (1.10 + .44*t - .36*delay/9, 1.34, 1.88 + .97*t),
                    (0, 16 * sin(t * tau), 0))


def install(tools):
    style, spin, bar, oval = tools.style, tools.spin, tools.bar, tools.ellipsoid
    green = style("Flask • celadon", (.066, .57, .39), .22, .11)
    dark = style("Flask • jade", (.018, .18, .124), .25, .14)
    cream = style("Ivory lacquer", (.982, .837, .53))
    gold = style("Horn • yellow brass", (.95, .51, .087), .27, .59)
    bell = style("Horn • inner bell", (.42, .132, .036), .32, .49)
    berry = style("Horn • mulberry", (.41, .024, .071), .38, .12)
    glow = style("Sparkling herbs", (.67, 1, .22), .42, 0, .63)
    song = style("Notes • coral", (.98, .143, .093), .39, .17, .22)
    spin("Flask lip", "Flask", (0, 0, 0), ((.078, 0), (.095, .01), (.096, .058), (.076, .07)),
         gold, bevel=.008)
    spin("Bottle", "Flask", (0, 0, 0), ((.075, .065), (.073, .19), (.106, .23),
         (.203, .278), (.228, .323), (.229, .656), (.21, .706), (.183, .728)), green, bevel=.013)
    for z in (.31, .67):
        spin("Bottle sash", "Flask", (0, 0, z), ((.222, -.035), (.235, -.014), (.235, .013),
             (.222, .033)), dark, bevel=.006)
        spin("Gilded thread", "Flask", (0, 0, z), ((.239, -.008), (.239, .008)), gold, bevel=.004)
    for sign in (-1, 1):
        tools.disc("Seal", "Flask", (0, sign * .225, .492), .13, .027, cream)
        for side in (-1, 1):
            bar("Herb", "Flask", (0, sign*.245, .420), (side*.05, sign*.245, .545), .01, dark)
            oval("Leaflet", "Flask", (side*.055, sign*.245, .537), (.033, .012, .047), dark)
    for x, z, r in ((-.85, .03, .043), (.92, -.18, .054), (-.92, -.35, .074), (.77, .24, .07)):
        tools.star("Fizz", "Fizz", (x, 0, z), r, glow)
        oval("Bubble", "Fizz", (x*.88, 0, z-.21), (r*.46,)*3, glow)
    spin("Mouthpiece", "Horn", (0, 0, 0), ((.061, 0), (.075, .02), (.058, .063), (.041, .084),
         (.041, .207)), gold, bevel=.006)
    spin("Horn neck", "Horn", (0, 0, 0), ((.04, .16), (.081, .27), (.098, .51),
         (.122, .77), (.164, .88)), berry, bevel=.005)
    for z, r in ((.24, .082), (.35, .098), (.637, .126), (.756, .137)):
        spin("Key ring", "Horn", (0, 0, z), ((r, -.021), (r+.007, 0), (r, .021)), gold, bevel=.005)
    # A true, flared cavity with a rolled edge; readable from the side and inside.
    rings = ((.128, .79), (.148, .87), (.184, .934), (.271, 1.037), (.374, 1.1),
             (.392, 1.112), (.396, 1.136), (.38, 1.149), (.361, 1.124), (.252, 1.056),
             (.166, .948), (.116, .865), (.108, .79))
    bell_mesh = spin("Trumpet bell", "Horn", (0, 0, 0), rings, gold, n=64)
    bell_mesh.data.materials.append(bell)
    for poly in bell_mesh.data.polygons:
        if poly.index >= 8*64:
            poly.material_index = 1
    for key in ("Quaver", "QuaverEcho"):
        oval("Note head", key, (0, 0, 0), (.105, .057, .073), song)
        bar("Note stem", key, (.077, 0, 0), (.077, 0, .315), .025, song)
        tools.shape("Note flag", key, (.077, 0, .315),
                    ((-.023, 0), (.116, -.041), (.137, -.16), (.082, -.113), (-.018, -.091)), .039, song)
