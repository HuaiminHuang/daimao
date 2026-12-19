"""Garden pantomimes. Stage coordinates are (screen right, toward lens, up), at 30 Hz."""

from itertools import pairwise
from math import cos, radians, sin, tau

from performances import arc
from side import pulse

ROOT = ("Root", (0, 0, 0))
CAN = "GardenCan"
DROPS = tuple(f"Dew{i}" for i in range(7))
CLODS = tuple(f"Clod{i}" for i in range(7))
JOINTS = dict.fromkeys(("Loam", "Shoot", "Daisy", *DROPS, *CLODS), ROOT)
JOINTS["Carrot"] = JOINTS["Greens"] = ("Paw.L", (.58, -.49, .971))
JOINTS[CAN] = ("Paw.R", (-.58, -.49, .971))


def _aim(p, side, weight, point):
    p["stage" + side] = weight
    for axis, value in zip("XDZ", point):
        p["stage" + axis + side] = value if weight else 0


def harvest(f):
    see = pulse(f, 7, 15, 108, 120)
    stoop = pulse(f, 26, 59, 100, 114)
    tug = pulse(f, 61, 78, 79, 93)
    strain = tug + pulse(f, 93, 103, 105, 111)
    pop = pulse(f, 103, 114, 115, 132)
    study = pulse(f, 120, 136, 157, 174)
    offer = pulse(f, 157, 177, 195, 221)
    shake = sin(f*1.48)*strain
    tilt = -8*tug + 9*pop - 18*study + 14*offer + 2*shake
    show = pulse(f, 1, 14, 198, 215)
    x, d, z = arc(f, (
        (60, .81, 1.06, .43), (78, .79, 1.07, .52), (93, .81, 1.06, .42),
        (103, .8, 1.08, .48), (114, .69, 1.42, 1.76), (128, .61, 1.45, 1.29),
        (145, .55, 1.48, 1.47), (158, .64, 1.44, 1.4), (178, .81, 1.57, 1.65),
        (195, .81, 1.57, 1.65), (218, .59, 1.16, 1.08),
    ))
    x += .009*shake
    p = {
        "gardenPick": show, "gardenTime": f if show else 0,
        "cropX": x if show else 0, "cropD": d if show else 0, "cropZ": z if show else 0,
        "cropTilt": tilt, "lookX": .89*see+.75*study, "lookY": -.94*see-.54*study,
        "turn": 17*see+21*study, "tilt": 8*see-10*study+5*offer,
        "nod": 15*see+6*stoop-9*strain-9*pop+9*study-5*offer,
        "lean": 15*stoop-7*strain-6*pop+4*study, "rise": -.17*stoop+.09*strain+.05*pop,
        "squash": .75*stoop-.42*strain, "sway": .17*stoop-.055*pop+.055*study,
        "blink": pulse(f, 21, 24, 25, 29)+strain+pulse(f, 154, 157, 158, 163),
        "mouth": .32*see-.25*strain+.84*pop+.53*offer, "mood": -.7*strain+.95*offer,
        "earL": 11*stoop-10*pop+6*offer, "earR": -8*see+14*strain-9*pop,
        "foldL": .46*strain, "foldR": .3*strain, "tie": 13*pop-7*stoop, "flick": 9*strain,
        "outR": 23*stoop+19*pop, "upR": 12*stoop+28*pop+17*offer, "upL": 28*pop+23*offer,
    }
    # Pad rests against the near shoulder of the carrot, below the leaf fan.
    _aim(p, "L", pulse(f, 29, 58, 210, 228), (x-.24, d+.1, z))
    return p


def _handle(f):
    # Lower the rim while the paw is still outstretched. The head is
    # already leaning over the sprout as the can comes back.
    return arc(f, (
        (7, -.64, .8, .93), (26, -.58, 1.33, 1.33), (39, -.45, 1.43, 1.54),
        (67, -.48, 1.44, 1.48), (99, -.43, 1.43, 1.54), (119, -.64, 1.43, 1.25),
        (140, -.82, .97, .86),
    ))


def _tip(f):
    return 39*pulse(f, 24, 39, 100, 116) + 3*pulse(f, 52, 69, 72, 89)


def bloom(f):
    watch = pulse(f, 5, 21, 214, 249)
    pour = pulse(f, 16, 40, 101, 127)
    wait = pulse(f, 110, 135, 151, 177)
    wonder = pulse(f, 148, 164, 172, 188)
    smile = pulse(f, 174, 188, 214, 249)
    bed = pulse(f, 0, 15, 225, 247)
    p = {
        "gardenBed": bed, "gardenTime": f if bed else 0,
        "gardenCan": pulse(f, 11, 24, 119, 138), "gardenTip": _tip(f),
        "lookX": .91*watch, "lookY": -.95*watch+.51*smile+.32*wonder,
        "turn": 21*watch, "nod": 16*watch+5*wait-11*wonder-8*smile,
        "tilt": 6*pour-11*wait+9*smile, "lean": 7*pour+12*wait-4*wonder+4*smile,
        "rise": -.062*pour-.12*wait+.051*wonder, "sway": .077*pour+.13*wait+.06*smile,
        "squash": .55*wait, "blink": pulse(f, 108, 112, 113, 117)+pulse(f, 173, 176, 177, 182),
        "mouth": .18*pour+.77*wonder+.52*smile, "mood": .32*pour+.97*smile,
        "earL": 8*pour-8*wonder+7*smile, "earR": 12*wait-9*wonder,
        "foldR": .33*wait, "tie": -5*wait+7*wonder, "upR": 26*pour, "outR": 14*pour,
        "upL": 15*pour+27*wonder+19*smile, "outL": 8*wait+13*wonder,
    }
    _aim(p, "R", pulse(f, 0, 15, 137, 154), _handle(f))
    # Keep the spare paw behind the swinging can.
    _aim(p, "L", pulse(f, 3, 21, 124, 148), (.57, .52, 1.02))
    return p


CLIPS = {"Harvest": (234, "once", harvest), "Bloom": (258, "once", bloom)}
MARKS = {
    "Harvest": ((16, "发现萝卜"), (58, "俯身握住"), (78, "没拔动"), (93, "沉肩再来"),
                (114, "带土拔出"), (145, "歪头端详"), (181, "亮给你看")),
    "Bloom": ((24, "提壶"), (44, "倾壶洒水"), (101, "收住水流"), (123, "破土"),
              (144, "展叶"), (164, "花瓣绽放"), (195, "看花笑")),
}


def _rain(stage, f):
    # Reconstruct each launch independently, including the pour's changing angle.
    for i, bone in enumerate(DROPS):
        age = (f-44-2.5*i) % 17.5
        launch = f-age
        if not (33 <= launch <= 105 and age <= 14):
            stage.place(bone, 0, (0, 0, 0))
            continue
        u = age/14
        x, d, z = _handle(launch)
        a = radians(_tip(launch))
        x += cos(a)+.19*sin(a)
        z += .19*cos(a)-sin(a)
        dx = 1.02+.065*sin(launch)-x
        dz = .14-z-.16
        point = x+dx*u, d+.04*sin(i)*u, z+.16*u+dz*u*u
        size = pulse(age, 0, 1, 13, 14)
        stage.place(bone, size, point, (0, -90+72*u, 0))


def pose(stage):
    v = stage.v
    f = v("gardenTime")
    pick, bed = v("gardenPick"), v("gardenBed")
    bx, bd = (.81, 1.06) if pick else (1.02, 1.43)
    stage.place("Loam", pick+bed, (bx, bd, 0))
    point = v("cropX"), v("cropD"), v("cropZ")
    if pick and f >= 58:
        x, d, z = stage.grip("L")
        point = x+.24, d-.1, z
    rot = (0, v("cropTilt"), 0)
    # Reveal the tapered root as it clears the ground plane.
    stage.place("Carrot", min(pick, point[2]/.76), point, rot)
    stage.place("Greens", pick, point, rot)
    for i, bone in enumerate(CLODS):
        if not pick:
            stage.place(bone, 0, (0, 0, 0))
            continue
        u = min(1, max(0, (f-103-i*.85)/(17+i)))
        x = bx+(-1)**i*(.37+.072*i)*u
        z = .12*(1-u)+(1.1+.28*(i%4))*4*u*(1-u)*.32+.05*u
        stage.place(bone, pick*pulse(u, 0, .09, .81, 1), (x, bd+.24*sin(i)*u, z), (0, 240*u, 0))

    can = v("gardenCan")
    stage.place(CAN, can, stage.grip("R") if can else (0, 0, 0), (0, v("gardenTip"), 0))
    _rain(stage, f if bed else 0)
    grow = bed*(.26*pulse(f, 111, 125, 222, 242)+.74*pulse(f, 126, 156, 222, 242))
    sway = 8*pulse(f, 127, 144, 145, 161)-6*pulse(f, 151, 164, 167, 186)
    a = radians(sway)
    stage.place("Shoot", grow, (bx, bd, .12), (0, sway, 0))
    flower = bed*(pulse(f, 148, 166, 218, 233)+.13*pulse(f, 154, 165, 166, 176))
    stage.place("Daisy", flower, (bx+grow*sin(a), bd, .12+grow*cos(a)), (0, sway+22*flower, 0))


def install(tools):
    style, oval, bar = tools.style, tools.ellipsoid, tools.bar
    dirt = style("Cocoa soil", (.21, .081, .042))
    clay = style("Ochre gravel", (.45, .21, .084))
    leaf = style("Basil", (.058, .44, .14))
    lime = style("Spring pea", (.39, .79, .08))
    orange = style("Tangerine", (1, .21, .016))
    gold = style("Marigold", (1, .55, .051), .31, .17)
    cream = style("Buttercream", (1, .9, .58))
    rose = style("Wild rose", (1, .15, .28))
    teal = style("Lagoon enamel", (.012, .42, .48), .23, .24)
    blue = style("Bottle green", (.009, .13, .16))
    water = style("Rain", (.034, .59, 1), .2, .06, .33)
    origin = (0, 0, 0)
    tools.spin("Earth", "Loam", origin, ((.39, 0), (.42, .035), (.31, .103), (.13, .15)), dirt)
    for i, bone in enumerate(CLODS):
        a = i*tau/7
        mat = clay if i%2 else dirt
        oval("Crumb", bone, origin, (.045, .037, .057), mat)
        oval("Pebble", "Loam", (.33*cos(a), .27*sin(a), .066), (.087, .078, .062), mat)

    def blade(parent, base, dx, dz, width, mat):
        x, y, z = base
        outline = [(u*dx-v*dz, u*dz+v*dx) for u, v in
                   ((0, 0), (.45, -width), (.76, -width*.83), (1, 0),
                    (.73, width), (.39, width*.8))]
        tools.shape("Folded leaf", parent, base, outline, .048, mat, .009)
        bar("Vein", parent, (x, y-.024, z), (x+.72*dx, y-.024, z+.72*dz), .01, lime)

    tools.spin("Taproot", "Carrot", origin, ((.011, -.75), (.053, -.61), (.15, -.34),
               (.203, -.17), (.2, -.11), (.16, -.065), (.055, -.043)), orange, bevel=.013)
    for x, y, z in ((.069, -.18, -.19), (-.054, -.16, -.28), (.032, -.11, -.43)):
        oval("Carrot stripe", "Carrot", (x, y, z), (.065, .012, .014), gold)
    bar("Stalk", "Greens", (0, 0, -.054), (0, 0, .16), .051, leaf)
    for i, dx in enumerate((-.18, .06, .29)):
        blade("Greens", (0, -.035*i, .07), dx, .44-.41*abs(dx), .21, lime if i == 1 else leaf)

    # Enamel pail with a loop grip, rolled rims, flared sprinkler and sun badge.
    tools.spin("Pitcher", CAN, (.46, 0, 0), ((.178, -.28), (.23, -.24), (.235, .02),
               (.19, .13), (.146, .15), (.146, .21)), teal, bevel=.012)
    for r, z in ((.157, .205), (.223, -.238)):
        tools.spin("Rolled rim", CAN, (.46, 0, z), ((r, -.021), (r, .021)), gold, bevel=.009)
    tools.spin("Opening", CAN, (.46, 0, .227), ((.128, 0), (.128, .007)), blue)
    loop = ((.31, 0, .103), (.16, 0, .2), (.044, 0, .16), (0, 0, 0),
            (.05, 0, -.154), (.16, 0, -.203), (.29, 0, -.17))
    for start, end in pairwise(loop):
        bar("Loop", CAN, start, end, .039, blue)
        oval("Bend", CAN, end, (.039,)*3, blue)
    bar("Spout", CAN, (.59, 0, -.16), (.96, 0, .155), .061, teal)
    bar("Ferrule", CAN, (.9, 0, .105), (.96, 0, .155), .084, gold)
    bar("Sprinkler", CAN, (.96, 0, .155), (1, 0, .19), .108, blue)
    tools.disc("Badge", CAN, (.46, -.231, -.081), .102, .033, cream)
    tools.star("Sun", CAN, (.46, -.254, -.081), .064, gold)
    for bone in DROPS:
        oval("Drop", bone, origin, (.037, .037, .059), water)
        oval("Spark", bone, (-.009, -.032, .012), (.012, .009, .017), cream)

    bar("Stem", "Shoot", origin, (0, 0, 1), .036, leaf)
    blade("Shoot", (0, 0, .24), -.39, .28, .21, leaf)
    blade("Shoot", (0, 0, .42), .34, .26, .23, leaf)
    oval("Bud", "Shoot", (0, 0, .98), (.088, .076, .12), lime)
    for i in range(8):
        a = i*tau/8
        oval("Petal", "Daisy", (.197*cos(a), -.04, .197*sin(a)), (.117, .075, .117),
             rose if i%2 else cream)
    oval("Pollen", "Daisy", (0, -.109, 0), (.151, .085, .151), gold)
    for i in range(6):
        a = i*tau/6
        oval("Floret", "Daisy", (.084*cos(a), -.18, .084*sin(a)), (.018,)*3, cream)
