"""Codex atlas metadata shared by the offline exporter and installer."""

from ..release import SERIES

SHEET = "spritesheet.webp"
MANIFEST = dict(id="daimao", displayName=f"我呆呆的猫 {SERIES.upper()}", spritesheetPath=SHEET)
MINI_MANIFEST = dict(MANIFEST, id="daimao-mini", spriteVersionNumber=3)
