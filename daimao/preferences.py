"""Desktop-only settings. Task sources are deliberately session-local."""

import json
import os
import stat
import tempfile
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from .motion import SHOWS, available_shows, validate_routine
from .reactions import Rule, decode_rules

SKINS = {"original": "原色 · 蓝莓", "mint": "薄荷青", "rose": "樱花粉"}
SCENES = {"none": "无脚垫", "meadow": "晨露草甸", "moon": "星月绒垫"}


@dataclass(frozen=True, slots=True)
class Preferences:
    skin: str = "original"
    scene: str = "none"
    mode: str = "random"
    show: str | None = None
    interval: int = 30
    codex_preview: bool = False
    bounce: bool = False
    reactions: dict[str, Rule] = field(default_factory=dict)


def _path():
    base = Path(os.getenv("XDG_CONFIG_HOME", ""))
    if not base.is_absolute():
        base = Path.home() / ".config"
    return base / "daimao" / "preferences.json"


def _check_directory(path):
    info = path.parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise PermissionError("配置目录不安全")


def load(lengths):
    try:
        path = _path()
        _check_directory(path)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size > 4096:
                return Preferences()
            data = json.loads(stream.read(4097))
            if not isinstance(data, dict):
                return Preferences()
            shows = available_shows(lengths)
            data["reactions"] = decode_rules(data.get("reactions"), shows)
            prefs = Preferences(**data)
        if prefs.skin not in SKINS or prefs.scene not in SCENES:
            return Preferences()
        if type(prefs.codex_preview) is not bool or type(prefs.bounce) is not bool:
            return Preferences()
        validate_routine(SHOWS, prefs.mode, prefs.show, prefs.interval)
        if prefs.show and prefs.show not in shows:
            # A previous album can still use the same colours and mat. Keep
            # the original pin on disk until the user saves a new preference.
            return replace(prefs, mode="random", show=None)
        return prefs
    except (OSError, TypeError, ValueError, RecursionError):
        return Preferences()


def save(prefs):
    path = _path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    _check_directory(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as output:
        tmp = Path(output.name)
        try:
            data = asdict(prefs)
            # Earlier releases reject unknown keys.
            for key in ("codex_preview", "bounce", "reactions"):
                if not data[key]:
                    del data[key]
            json.dump(data, output)
            output.flush()
            os.fsync(output.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
