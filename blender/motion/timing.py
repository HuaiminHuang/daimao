"""Shared conversion from the original 24 Hz cues to the output frame grid."""

FPS = 30


def retime(clip):
    """Preserve duration to the nearest output frame and hit both join poses exactly."""
    cues, kind, sample = clip
    frames = (cues * FPS + 12) // 24
    return frames, kind, lambda f: sample(f * cues / frames)
