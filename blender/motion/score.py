"""Continuous cue sheets evaluated directly at production time, never from rendered frames."""

import json

import encore
import interact
import locomotion
import performances
import rest
import result
import side
import task

FPS = 30
SUBSTEPS = 2
ORDER = (
    "Idle Listen FoxtailIdle Look Rub Peekaboo ThinkingIn Thinking ThinkingOut WorkIn Working Working Groove WorkOut "
    "WaitingIn Waiting WaitingOut WorkLand WorkIn Working Groove Working WorkOut Done "
    "SideIn SideRun SideRun SideLook SideOut Shades Walk Walk Wave Caught Pet "
    "DragIn Drag DragOut Error Dance Foxtail Gong Drum Ten Clear Photo Flutter SleepIn Sleep SleepOut Bow"
).split()


def retime(clip):
    """Preserve authored duration to the nearest output frame and hit both join poses exactly."""
    cues, kind, sample = clip
    frames = (cues * FPS + 12) // 24
    return frames, kind, lambda f: sample(f * cues / frames)


CLIPS = {}
for module in (rest, locomotion, task, result, interact, side, encore):
    for name, clip in module.CLIPS.items():
        CLIPS[name] = clip if name in ("WorkIn", "Working", "WorkOut") else retime(clip)
CLIPS["Groove"] = (32, "loop", locomotion.groove)
CLIPS["WorkLand"] = (8, "once", lambda f: side.bridge(f, False, 16))
CLIPS.update(performances.CLIPS)


def manifest():
    assert set(ORDER) == CLIPS.keys()
    clips = []
    for name in dict.fromkeys(ORDER):
        frames, kind, _ = CLIPS[name]
        clips.append(dict(name=name, kind=kind, frames=frames, file=f"webm/{name}.webm"))
    return dict(fps=FPS, clips=clips, sequence=ORDER)


if __name__ == "__main__":
    print(json.dumps(manifest(), indent=2))
