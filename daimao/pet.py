"""Manage the Codex CLI and desktop Mini atlases independently."""

import fcntl
import hashlib
import json
import os
import stat
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

SHEET = "spritesheet.webp"
MANIFEST = dict(id="daimao", displayName="我呆呆的猫 V0.4", spritesheetPath=SHEET)
LEGACY_MANIFEST = dict(MANIFEST, displayName="呆猫")
MINI_MANIFEST = dict(MANIFEST, id="daimao-mini", spriteVersionNumber=3)
MINI_COUNTS = (4,) * 9 + (8, 8) + (4,) * 6
RECEIPT = ".daimao-v1.sha256"
LIMITS = {"pet.json": 4096, SHEET: 32 * 1024 * 1024}
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


@contextmanager
def _directory(path, create=False):
    fd = os.open(path.anchor or ".", DIR_FLAGS)
    try:
        for part in path.parts:
            if part == path.anchor:
                continue
            if part == "..":
                raise ValueError("parent traversal in pet path")
            try:
                child = os.open(part, DIR_FLAGS, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                os.mkdir(part, 0o700, dir_fd=fd)
                child = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _read(fd, name, limit):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError(f"{name}: expected a regular file with one link")
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError(f"{name}: too large")
        return data


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("pet.json: duplicate key")
    return obj


def _validate(files, mini):
    from PIL import Image

    manifest = json.loads(files["pet.json"].decode("utf-8"), object_pairs_hook=_unique)
    expected = (MINI_MANIFEST,) if mini else (MANIFEST, LEGACY_MANIFEST)
    if manifest not in expected:
        raise ValueError("pet.json: expected the daimao export")
    data = files[SHEET]
    if int.from_bytes(data[4:8], "little") + 8 != len(data):
        raise ValueError("invalid WebP container length")
    counts = MINI_COUNTS if mini else (6, 8, 8, 4, 5, 8, 6, 6, 6)
    height = len(counts) * 208
    try:
        with Image.open(BytesIO(data), formats=["WEBP"]) as image:
            if image.size != (1536, height) or image.mode != "RGBA" or getattr(image, "n_frames", None) != 1:
                raise ValueError(f"expected one 1536x{height} RGBA WebP")
            image.load()
            alpha = image.getchannel("A")
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("cannot decode spritesheet.webp") from exc
    # Default Codex tracks; unused cells at the ends of rows may be blank.
    for row, count in enumerate(counts):
        if mini and count < 8 and alpha.crop((count * 192, row * 208, 1536, (row + 1) * 208)).getbbox():
            raise ValueError(f"unexpected artwork in unused columns: {row}")
        for col in range(count):
            x, y = col * 192, row * 208
            low, high = alpha.crop((x, y, x + 192, y + 208)).getextrema()
            if low != 0 or high == 0:
                raise ValueError(f"missing transparency or empty tile: {row}, {col}")
    return manifest["displayName"]


def _bundle(fd, mini):
    files = {name: _read(fd, name, limit) for name, limit in LIMITS.items()}
    name = _validate(files, mini)
    files[RECEIPT] = b"".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n".encode() for name, data in files.items()
    )
    return files, name


def _snapshot(fd, folder):
    if set(os.listdir(fd)) != {*LIMITS, RECEIPT}:
        raise ValueError(f"pets/{folder}: unmanaged or changed directory")
    result = {}
    for name in (*LIMITS, RECEIPT):
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
        result[name] = (info.st_ino, info.st_ctime_ns, info.st_size)
    return result


def _create(parent, folder, source):
    os.mkdir(folder, 0o700, dir_fd=parent)
    fd = os.open(folder, DIR_FLAGS, dir_fd=parent)
    try:
        # Write the receipt last. An interrupted install remains unmanaged.
        for name, data in source.items():
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            with os.fdopen(os.open(name, flags, 0o600, dir_fd=fd), "wb") as stream:
                stream.write(data)
    finally:
        os.close(fd)


def _folder(mini):
    return "daimao-mini" if mini else "daimao"


def _manage(home, action, mini, source=None):
    folder = _folder(mini)
    with _directory(home / "pets", create=source is not None) as parent:
        fcntl.flock(parent, fcntl.LOCK_EX)
        try:
            fd = os.open(folder, DIR_FLAGS, dir_fd=parent)
        except FileNotFoundError:
            if source is None:
                return False
            _create(parent, folder, source)
            return True
        try:
            before = _snapshot(fd, folder)
            receipt = _read(fd, RECEIPT, 512)
            current, display_name = _bundle(fd, mini)
            target = os.stat(folder, dir_fd=parent, follow_symlinks=False)
            if (
                receipt != current[RECEIPT]
                or not os.path.samestat(target, os.fstat(fd))
                or before != _snapshot(fd, folder)
            ):
                raise ValueError(f"pets/{folder}: modified files")
            if action == "status":
                return display_name
            if action == "install":
                if current != source:
                    raise ValueError("uninstall the previous pet before updating")
                return False
            if action == "uninstall":
                for name in current:
                    os.unlink(name, dir_fd=fd)
                os.rmdir(folder, dir_fd=parent)
            return True
        finally:
            os.close(fd)


def installed_name(home: Path, *, mini=False) -> str | None:
    try:
        name = _manage(home, "status", mini)
        return name if isinstance(name, str) else None
    except (OSError, ValueError):
        return None


def status(home: Path, *, mini=False) -> bool:
    return installed_name(home, mini=mini) is not None


def install(home: Path, assets: Path, *, mini=False) -> bool:
    folder = _folder(mini)
    with _directory(assets / "codex" / folder) as fd:
        source, _ = _bundle(fd, mini)
    return _manage(home, "install", mini, source)


def uninstall(home: Path, *, mini=False) -> bool:
    try:
        return _manage(home, "uninstall", mini)
    except FileNotFoundError:
        return False
