"""Build and validate the full cadence DSH overlay and its playback table."""

import os
import stat
import tempfile
from io import BytesIO
from pathlib import Path

from ..assets import Album
from ..motion import FPS, WORK_CYCLE, WORK_DELAY_MS, Frame, entry, next_pose

# One fixed camera gate, including airborne feet and both raised paws.
GATE = (80, 15, 688, 756)
CELL = (128, 156)
COLUMNS = 32
CLIPS = {
    "Idle": 150,
    "ThinkingIn": 18, "Thinking": 75, "ThinkingOut": 14,
    "WorkIn": 8, "Working": 32, "WorkOut": 8,
    "WaitingIn": 15, "Waiting": 75, "WaitingOut": 13,
    "Done": 60, "Error": 70,
    "WorkLand": 8, "Groove": 32,
    "Listen": 54, "Rub": 66, "Peekaboo": 78,
    "FoxtailIdle": 56,
}
STILLS = {"Idle": 0, "Thinking": 15, "Working": 7, "Waiting": 18, "Done": 21, "Error": 30}
# Only the standalone sheet's layout can be inferred from its dimensions.
# V0.6 changes no task tiles, so it shares the V0.5 layout.
LAYOUTS = {"0.4": CLIPS, "0.5": {**CLIPS, "FoxtailIdle": 144}}
LAYOUTS["0.6"] = LAYOUTS["0.5"]
SIZES = {
    version: (COLUMNS * CELL[0], ((sum(clips.values()) + COLUMNS - 1) // COLUMNS) * CELL[1])
    for version, clips in LAYOUTS.items()
}
FILE = "dsh-ui/animation.webp"
LIMIT = 16 * 1024 * 1024


def timeline(version="0.4"):
    """Compile the native player's next pose for every task and source frame."""
    clips = LAYOUTS[version]
    offsets = {}
    position = 0
    for name, length in clips.items():
        offsets[name] = position
        position += length
    steps = {}
    for goal in STILLS:
        row = []
        for clip, length in clips.items():
            for i in range(length):
                dest, n = next_pose(clip, i, length, goal) or (entry(goal), 0)
                row.append(offsets[dest] + n)
        steps[goal.lower()] = row
    return {
        "fps": FPS, "cell": CELL, "columns": COLUMNS, "offsets": offsets, "next": steps,
        "workCycle": [offsets[clip] for clip in WORK_CYCLE], "workDelayMs": WORK_DELAY_MS,
        "still": {name.lower(): offsets[name] + i for name, i in STILLS.items()},
    }


def _position(i):
    return i % COLUMNS * CELL[0], i // COLUMNS * CELL[1]


def _validate(data):
    from PIL import Image

    if len(data) > LIMIT:
        raise ValueError(f"{FILE}：图集过大")
    if data[:4] != b"RIFF" or int.from_bytes(data[4:8], "little") + 8 != len(data):
        raise ValueError(f"{FILE}：WebP 不完整")
    try:
        with Image.open(BytesIO(data), formats=["WEBP"]) as sheet:
            versions = [v for v, size in SIZES.items() if size == sheet.size]
            if (not versions or any(LAYOUTS[v] != LAYOUTS[versions[0]] for v in versions)
                    or sheet.mode != "RGBA" or getattr(sheet, "n_frames", None) != 1):
                raise ValueError(f"{FILE}：需要 V0.4、V0.5 或 V0.6 的完整透明任务图集")
            version = versions[0]
            alpha = sheet.getchannel("A")
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError(f"{FILE}：无法解码") from exc
    count = sum(LAYOUTS[version].values())
    for i in range(count):
        x, y = _position(i)
        cell = alpha.crop((x, y, x + CELL[0], y + CELL[1]))
        box = cell.getbbox()
        if (not box or not box[0] or not box[1] or box[2] == CELL[0] or box[3] == CELL[1]
                or cell.getextrema() != (0, 255)):
            raise ValueError(f"{FILE}：第 {i + 1} 格为空、触边或透明度异常")
    if count % COLUMNS and alpha.crop((*_position(count), *alpha.size)).getbbox():
        raise ValueError(f"{FILE}：末行多余格必须全透明")
    return version


def read_versioned(root: Path) -> tuple[bytes, str]:
    """Identify the layout from the exact bytes embedded by the installer."""
    path = root / FILE
    if path.parent.is_symlink() or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"{path}：需要本地普通文件")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        data = stream.read(LIMIT + 1)
    version = _validate(data)
    manifest = root / "manifest.json"
    try:
        info = manifest.lstat()
    except FileNotFoundError:
        return data, version
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"{manifest}：需要本地普通文件")
    album_version = Album(root).version
    if LAYOUTS[album_version] != LAYOUTS[version]:
        raise ValueError(f"{manifest}：动作版本与任务图集不一致")
    return data, album_version


def read(root: Path):
    return read_versioned(root)[0]


def export(root: Path):
    from PIL import Image

    album = Album(root)
    sheet = Image.new("RGBA", SIZES[album.version])
    i = 0
    for clip, count in LAYOUTS[album.version].items():
        if album.lengths[clip] != count:
            raise ValueError(f"{clip}：需要 {count} 帧")
        for n in range(1, count + 1):
            path = album.path(Frame(clip, n))
            with Image.open(path, formats=["PNG"]) as frame:
                if frame.size != (768, 768) or frame.mode != "RGBA":
                    raise ValueError(f"{path}：需要 768×768 RGBA")
                box = frame.getbbox()
                if (not box or box[0] <= GATE[0] or box[1] <= GATE[1]
                        or box[2] >= GATE[2] or box[3] >= GATE[3]):
                    raise ValueError(f"{path}：请检查构图和透明度")
                tile = frame.resize(CELL, Image.Resampling.LANCZOS, box=GATE)
            sheet.paste(tile, _position(i))
            i += 1
    path = album.root / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        new = Path(temp) / path.name
        sheet.save(new, lossless=True, method=4)
        sheet.close()
        with new.open("rb") as stream:
            _validate(stream.read(LIMIT + 1))
        new.replace(path)
    return path
