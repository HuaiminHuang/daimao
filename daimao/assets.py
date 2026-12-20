"""Versioned portrait sequences shared by the desktop and export tools."""

import os
import struct
from contextlib import suppress
from pathlib import Path

from .contracts.animation import Frame
from .release import ALBUM_VERSIONS, LOCAL_ROOT, parse_album
from .release import REPO as REPO
from .xdg import data_home

# Logical canvas widths. At 2x, the largest renders at the native 768 px.
SIZES = (140, 180, 240, 280, 320, 384)


def default_root():
    if value := os.environ.get("DAIMAO_ASSETS"):
        return Path(value).expanduser()
    base = data_home() / "daimao"
    for version in ALBUM_VERSIONS:
        installed = base / f"v{version}"
        if installed.is_dir():
            return installed
        local = LOCAL_ROOT.with_name(f"v{version}")
        if (local / "manifest.json").is_file():
            return local
    return LOCAL_ROOT.with_name(f"v{ALBUM_VERSIONS[-1]}")


class Album:
    def __init__(self, root: Path):
        self.root = root.absolute()
        manifest = self.root / "manifest.json"
        try:
            self.version, self.lengths = parse_album(manifest.read_text(encoding="utf-8"))
        except ValueError as exc:
            versions = "、".join(f"V{v}" for v in ALBUM_VERSIONS)
            raise ValueError(f"{manifest}：需要呆猫 {versions} 的完整 30 fps 动作清单") from exc

    def path(self, frame: Frame):
        return self.root / "frames" / frame.clip / f"{frame.number:04}.png"

    def check(self, full=False):
        for clip, count in self.lengths.items():
            for n in range(1, count + 1):
                path = self.path(Frame(clip, n))
                with path.open("rb", buffering=0) as stream:
                    # A launch reads just the two ends of thousands of PNGs.
                    # Avoid pulling their image data into the page cache.
                    if not full:
                        with suppress(AttributeError, OSError):
                            os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_RANDOM)
                    header = stream.read(26)
                    if header[:8] != b"\x89PNG\r\n\x1a\n" or header[16:] != struct.pack(
                        ">IIBB", 768, 768, 8, 6
                    ):
                        raise ValueError(f"{path}：需要 768×768 RGBA PNG")
                    stream.seek(-12, 2)
                    if stream.read(12) != b"\0\0\0\0IEND\xaeB`\x82":
                        raise ValueError(f"{path}：PNG 不完整")
                if full:
                    from PIL import Image

                    try:
                        with Image.open(path, formats=["PNG"]) as image:
                            alpha = image.getchannel("A")
                    except OSError as exc:
                        raise ValueError(f"{path}：无法解码") from exc
                    box = alpha.getbbox()
                    if alpha.getextrema() != (0, 255) or not box or 0 in box[:2] or 768 in box[2:]:
                        raise ValueError(f"{path}：透明通道或构图异常")
