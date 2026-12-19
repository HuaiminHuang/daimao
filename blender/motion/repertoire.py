"""Independent stage acts share one set of landmarks and one camera rig."""

import acting
import ball
import closeups
import fan
import grove
import river
from side import pulse

STAGE_ACTS = (acting, ball, river, grove, fan, closeups)

# Azimuth, downward tilt, distance, width, focal point (right, depth, height).
# Give the thrown ball room at the top and the plants room near the floor.
LENSES = {
    "Toss": (-12, 6, 9, 4.26, -.08, .62, 1.77),
    "Fumble": (10, 9, 10, 4.42, .04, .66, 1.67),
    "Row": (15, 14, 8.8, 4.42, .02, .53, 1.50),
    "Duckling": (10, 9, 8.5, 4.15, .13, .46, 1.61),
    "Harvest": (-12, 8, 9.2, 4.32, .19, .55, 1.62),
    "Bloom": (12, 10, 9, 4.46, .02, .64, 1.60),
    "FanStrike": (5, -3, 8.6, 4.48, -.03, .56, 1.72),
    "Parasol": (6, 7, 9, 4.46, -.14, .63, 1.65),
    "Nibble": (-16, 3, 7.6, 3.94, -.03, .48, 1.76),
    "Potion": (52, 14, 9, 4.26, -.06, .20, 1.77),
    "Horn": (-22, -7, 8.4, 4.36, .18, .58, 1.84),
    "DozePeek": (32, 14, 7.9, 3.84, -.19, .70, 1.12),
}


def framed(name, clip):
    if name not in LENSES:
        return clip
    n, kind, sample = clip
    pan, tilt, distance, width, x, d, z = LENSES[name]
    move = 71 if name == "DozePeek" else min(56, n // 4)

    def take(f):
        cue = sample(f)
        w = pulse(f, 0, move, n - move, n)
        cue.update(shot=w, orbit=pan*w, overhead=tilt*w, distance=distance*w, span=width*w,
                   centerX=x*w, centerD=d*w, centerZ=z*w)
        return cue

    return n, kind, take


CLIPS = {name: framed(name, clip) for mod in STAGE_ACTS for name, clip in mod.CLIPS.items()}
MARKS = {name: marks for mod in STAGE_ACTS for name, marks in mod.MARKS.items()}
