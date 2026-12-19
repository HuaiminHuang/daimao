"""Plum fan and jade parasol. Stage coordinates, zero-based cues at 30 Hz."""

from math import cos, radians, sin, tau

from performances import arc
from side import pulse


def _paw(p, side, weight, xyz):
    p["stage" + side] = weight
    for axis, value in zip("XDZ", xyz):
        p["stage" + axis + side] = value if weight else 0


def fan_strike(f):
    draw = pulse(f, 0, 14, 19, 32)
    coil = pulse(f, 32, 52, 55, 68)
    high = pulse(f, 55, 71, 76, 93)
    dip = pulse(f, 77, 91, 94, 106)
    low = pulse(f, 94, 108, 115, 137)
    bow = pulse(f, 142, 157, 162, 178)
    snap = pulse(f, 21, 28, 29, 37)
    chase = pulse(f, 42, 53, 79, 95)
    reset = pulse(f, 85, 95, 113, 137)
    p = {
        "fanSize": pulse(f, 10, 19, 172, 183),
        "fanOpen": pulse(f, 21, 30, 125, 134),
        "lookX": .74*draw - .96*chase + .91*reset,
        "lookY": -.8*draw + .46*high - .59*dip - .35*low,
        "turn": 13*draw + 16*coil - 10*high - 7*dip + 30*low,
        "twist": 8*draw + 27*coil - 11*high - 8*dip + 32*low,
        "sway": .07*draw + .115*coil - .12*high - .08*dip + .14*low,
        "rise": -.06*draw + .05*snap - .094*coil + .065*high - .128*dip - .08*low - .063*bow,
        "lean": 5*draw - 5*coil + 4*high + 8*dip + 5*low + 7*bow,
        "tilt": -8*snap + 9*coil - 8*high + 10*low,
        "nod": 9*draw - 7*snap - 4*high + 6*dip + 15*bow,
        "blink": pulse(f, 24, 27, 28, 32) + bow,
        "mouth": .48*snap + .52*pulse(f, 60, 66, 70, 76) + .7*pulse(f, 97, 103, 108, 116),
        "earL": 11*snap - 14*high + 13*low, "earR": -8*coil + 13*high - 9*low,
        "flick": 16*high - 20*low, "tie": 9*snap - 9*dip + 7*bow,
        "stepR": .083*pulse(f, 48, 55, 55, 63) + .05*pulse(f, 138, 143, 143, 149),
        "stepL": .095*pulse(f, 85, 92, 92, 100) + .05*pulse(f, 124, 130, 130, 136),
    }
    w = pulse(f, 0, 10, 183, 191)
    _paw(p, "L", w, arc(f, (
        (8, .47, .71, .79), (16, .61, .95, .88), (29, .73, 1.25, 1.39),
        (39, .62, 1.25, 1.32), (54, .75, 1.06, 1.08), (63, .16, 1.52, 1.58),
        (71, -.75, 1.42, 1.37), (77, -.75, 1.42, 1.37), (92, -.66, 1.23, .92),
        (101, .16, 1.47, .82), (108, .73, 1.16, .87), (116, .73, 1.16, .87),
        (126, .72, 1.24, 1.3), (135, .6, 1.24, 1.2), (146, .18, 1.35, 1.25),
        (159, .18, 1.35, 1.12), (170, .18, 1.35, 1.24), (184, .49, .8, .86),
    )))
    _paw(p, "R", w, arc(f, (
        (9, -.63, .57, 1.07), (29, -.44, 1, 1.26), (54, -.62, 1.06, 1.25),
        (67, -.96, .55, .94), (91, -.96, .48, .97), (109, -.64, .8, 1.41),
        (130, -.59, .83, 1.03), (146, -.372, 1.35, 1.25), (159, -.372, 1.35, 1.12),
        (170, -.372, 1.35, 1.24), (184, -.54, .65, 1.04),
    )))
    p["fanAngle"], p["fanPitch"], p["fanYaw"] = arc(f, (
        (0, 0, 0, 0), (15, 76, 8, 0), (29, 31, 3, -8), (38, 30, 6, 0),
        (54, 78, 4, 16), (63, 6, 8, 0), (71, -88, 6, -9), (77, -88, 6, -9),
        (92, -64, 8, 0), (101, 24, 16, 0), (108, 77, 9, -12), (116, 77, 9, -12),
        (126, 35, 6, 0), (134, 33, 4, 0), (146, 65, 6, 0), (170, 65, 6, 0),
        (181, 86, 0, 0), (191, 0, 0, 0),
    ))
    return p


def parasol(f):
    lift = pulse(f, 2, 24, 30, 43)
    brace = pulse(f, 27, 44, 53, 62)
    recoil = pulse(f, 53, 62, 63, 80)
    peek = pulse(f, 67, 80, 83, 98)
    coil = pulse(f, 81, 98, 101, 118)
    hit = pulse(f, 102, 124, 129, 150)
    proud = pulse(f, 135, 153, 189, 207)
    nod = pulse(f, 187, 198, 200, 212)
    p = {
        "parasolSize": pulse(f, 7, 19, 217, 228), "canopy": pulse(f, 25, 39, 205, 216),
        "lookX": -.79*lift - .76*peek + .98*pulse(f, 91, 102, 128, 146) - .64*proud,
        "lookY": .5*lift + .65*recoil + .47*proud,
        "turn": -17*lift + 10*brace + 14*recoil - 16*peek - 35*coil + 15*hit - 10*proud,
        "twist": -11*lift + 14*brace + 6*recoil - 38*coil + 25*hit - 7*proud,
        "lean": 7*brace - 13*recoil + 4*peek - 5*coil + 9*hit + 4*nod,
        "forward": .06*brace - .13*recoil + .08*hit,
        "sway": .1*brace + .16*recoil + .14*peek - .14*coil + .115*hit + .045*proud,
        "rise": .035*lift - .084*brace - .127*recoil + .045*peek - .1*coil + .009*hit - .05*nod,
        "tilt": -6*lift + 11*recoil + 13*peek - 10*coil + 9*hit - 8*proud,
        "nod": -11*recoil + 4*peek + 5*coil - 6*proud + 16*nod,
        "blink": pulse(f, 51, 54, 61, 69) + nod, "winkR": pulse(f, 70, 76, 81, 88),
        "mouth": .24*lift + .82*recoil + .61*hit + .24*proud,
        "earL": -16*recoil + 11*peek + 14*hit, "earR": 13*recoil - 14*hit + 7*nod,
        "foldR": .6*recoil, "tie": 17*recoil - 9*coil, "flick": -19*hit + 9*proud,
        "stepL": .088*pulse(f, 54, 60, 60, 69) + .105*pulse(f, 99, 108, 108, 117),
        "stepR": .079*pulse(f, 72, 80, 80, 89) + .073*pulse(f, 129, 136, 136, 145),
    }
    w = pulse(f, 0, 9, 227, 237)
    # Push the heel clear of the cowl as the open canopy tips forward.
    _paw(p, "R", w, arc(f, (
        (8, -.64, .64, .9), (24, -.71, 1, 1.21), (42, -.33, 1.42, 1.46),
        (53, -.24, 1.43, 1.5), (62, -.17, 1, 1.32), (69, -.29, 1.11, 1.4),
        (80, -.6, 1.04, 1.29), (98, -.81, .92, .98), (111, -.36, 1.43, .88),
        (118, .42, 1.5, 1.10), (124, .71, 1.35, 1.44), (129, .71, 1.35, 1.44),
        (141, -.09, 1.35, 1.04), (152, -.76, 1.06, 1.17), (192, -.76, 1.06, 1.17),
        (202, -.72, 1.09, 1.06), (216, -.69, .95, 1.15), (228, -.65, .62, .89),
    )))
    _paw(p, "L", w, arc(f, (
        (9, .37, .73, 1), (26, .52, .86, 1.13), (51, .33, 1.28, 1.41),
        (62, .42, .98, 1.27), (78, .69, .82, 1.35), (98, .42, 1.13, 1.15),
        (114, .91, .68, 1.02), (128, .98, .57, .97), (153, .51, .87, 1.05),
        (190, .51, .87, 1.05), (206, .36, .92, .94), (228, .29, .74, 1.04),
    )))
    # Local X is the shaft: a roll never changes its pointing direction.
    p["rollSilk"], p["elevationSilk"], p["headingSilk"] = arc(f, (
        (0, 0, 0, 0), (8, 0, 44, -125), (24, -9, 56, -113),
        (42, 14, 14, -96), (53, 14, 14, -96), (62, -8, 23, -101),
        (69, 4, 12, -98), (80, 0, 21, -112), (98, -31, 34, -111),
        (111, 14, -1, -83), (124, 89, 11, -45), (129, 89, 11, -45),
        (141, 118, 6, -93), (150, 120, 29, -111), (192, 480, 29, -111),
        (202, 480, 24, -111), (216, 480, 50, -119), (228, 480, 26, -129),
        (232, 0, 0, 0),
    ))
    return p


CLIPS = {"FanStrike": (192, "once", fan_strike), "Parasol": (240, "once", parasol)}
MARKS = {
    "FanStrike": ((15, "腰间取扇"), (29, "弹开展梅"), (54, "侧身蓄势"), (71, "上扫定住"),
                  (92, "沉肩换脚"), (108, "低扫定住"), (134, "合扇"), (157, "拱手还礼")),
    "Parasol": ((24, "举伞"), (42, "开伞成盾"), (53, "迎击"), (62, "受力后缩"),
                (80, "探头偷看"), (98, "侧身压低"), (124, "回旋反击"), (171, "转伞"), (198, "点头")),
}
LEAVES = tuple(f"Fan.{i}" for i in range(9))
JOINTS = {key: ("Paw.L", (.58, -.49, .971)) for key in LEAVES}
JOINTS["Parasol.Stem"] = ("Paw.R", (-.58, -.49, .971))
JOINTS["Parasol.Silk"] = ("Paw.R", (-.58, -.49, .971))


def pose(stage):
    v = stage.v
    palm = stage.grip("L")
    for i, leaf in enumerate(LEAVES):
        angle = v("fanAngle") + (i - 4)*13*v("fanOpen")
        stage.place(leaf, v("fanSize"), palm, (v("fanPitch"), angle, v("fanYaw")))
    palm = stage.grip("R")
    tilt, heading = v("elevationSilk"), v("headingSilk")
    stage.place("Parasol.Stem", v("parasolSize"), palm, (0, -tilt, heading))
    a, b = radians(tilt), radians(heading)
    x, d, z = palm
    tip = (x + .94*cos(a)*cos(b), d - .94*cos(a)*sin(b), z + .94*sin(a))
    stage.place("Parasol.Silk", v("canopy"), tip, (v("rollSilk"), -tilt, heading))


def _plum(r):
    return [(r*(.82 + .18*cos(5*t))*cos(t), r*(.82 + .18*cos(5*t))*sin(t))
            for t in (tau*i/40 for i in range(40))]


def _fan(tools, gilt, cream, ink):
    reds = (tools.style("Pomegranate", (.68, .019, .047)),
            tools.style("Persimmon", (.98, .095, .036)))
    angles = [radians(i * 1.76) for i in range(-4, 5)]

    def band(inner, outer):
        return [(r*sin(a), r*cos(a)) for r, path in ((inner, angles), (outer, angles[::-1]))
                for a in path]

    for i, leaf in enumerate(LEAVES):
        y = (4-i)*.016
        tools.shape("Pleat", leaf, (0, y, 0), band(.36, .928), .009, reds[i % 2], .003)
        tools.shape("Brocade", leaf, (0, y, 0), band(.921, .967), .015, gilt, .006)
        tools.shape("Bamboo", leaf, (0, y, 0),
                    [(-.024, -.09), (.024, -.09), (.018, .46), (-.018, .46)], .014, ink)
        if i % 2 == 0:
            tools.shape("Plum", leaf, (0, y-.007, .735 if i % 4 else .61),
                        _plum(.076 if i % 4 else .061), .006, cream, .002)
    tools.disc("Pivot", LEAVES[-1], (0, -.28, 0), .066, .035, gilt)
    tools.disc("Pivot jewel", LEAVES[-1], (0, -.303, 0), .037, .021, reds[0])


def _silk(tools, gilt, cream, ink):
    jade = tools.style("Kingfisher silk", (.012, .34, .33), .38)
    coral = tools.style("Coral lacquer", (.94, .075, .051), .32)
    stem, silk = "Parasol.Stem", "Parasol.Silk"
    tools.bar("Handle", stem, (-.32, 0, 0), (.96, 0, 0), .037, ink)
    tools.bar("Heel", stem, (-.33, 0, 0), (-.28, 0, 0), .056, gilt)
    tools.ellipsoid("Silk sleeve", stem, (.66, 0, 0), (.275, .084, .084), jade)
    tools.bar("Runner", stem, (.405, 0, 0), (.465, 0, 0), .068, gilt)
    tools.bar("Ferrule", stem, (.9, 0, 0), (1.02, 0, 0), .065, gilt)
    tools.ellipsoid("Finial", stem, (1.02, 0, 0), (.07, .057, .057), coral)

    # Each strip is a closed sweep of quadrilateral sections. Batch the
    # twelve ribs and the six blossoms by material on the same spinning bone.
    def strips(name, paths, mat, bevel):
        verts, faces = [], []
        for path, cyclic in paths:
            start = len(verts)
            n = len(path[0])
            for section in path:
                verts.extend(section)
            for j in range(len(path) if cyclic else len(path)-1):
                a = start + j*n
                b = start + ((j+1) % len(path))*n
                for k in range(n):
                    h = (k+1) % n
                    faces.append((a+k, a+h, b+h, b+k))
            if not cyclic:
                faces.extend((tuple(range(start, start+n)), tuple(range(len(verts)-n, len(verts)))))
        tools.mesh(name, silk, (0, 0, 0), verts, faces, mat, bevel, True)

    def point(a, r, h):
        return (h - .32*r, r*cos(a), r*sin(a))

    def ring(name, lo, hi, height, mat, bevel):
        back = -.012 if name == "Silk" else -height
        profile = ((lo, back), (hi, back), (hi, height), (lo, height))
        path = [[point(tau*i/96, r, h) for r, h in profile] for i in range(96)]
        strips(name, [(path, True)], mat, bevel)

    ring("Silk", .029, .721, .009, jade, .004)
    ring("Rolled hem", .69, .735, .029, gilt, .014)
    ring("Silk piping", .632, .651, .017, cream, .005)
    ring("Sunburst", .06, .19, .022, coral, .008)
    ribs, flowers, hearts = [], [], []
    for i in range(12):
        a = tau*i/12
        ribs.append(([[point(a+t, r, h) for t, h in
                       ((-.014, 0), (.014, 0), (.014, .019), (-.014, .019))]
                      for r in (.17, .704)], False))
        if i % 2:
            continue
        a += tau/24
        for batch, outline, h in (
            (flowers, _plum(.125), .018),
            (hearts, [(.031*cos(tau*j/16), .031*sin(tau*j/16)) for j in range(16)], .027),
        ):
            batch.append(([[point(a+y/.44, .44+x, depth) for x, y in outline]
                           for depth in (.004, h)], False))
    strips("Gilt rays", ribs, gilt, .002)
    strips("Six plum seals", flowers, cream, .002)
    strips("Stamens", hearts, coral, .002)


def install(tools):
    gilt = tools.style("Cloud gold", (.98, .54, .096), .29, .45)
    cream = tools.style("Ivory thread", (1, .884, .61), .48)
    ink = tools.style("Black bamboo", (.062, .013, .024), .32)
    _fan(tools, gilt, cream, ink)
    _silk(tools, gilt, cream, ink)
