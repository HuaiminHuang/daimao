"""User-local desktop entry. Do not edit autostart or any existing launcher."""

import os
import sys
import tempfile
from pathlib import Path

from .assets import REPO, Album, data_home


def _quote(path):
    text = str(path)
    if any(c in text for c in "\r\n\0"):
        raise ValueError("unsupported path in desktop entry")
    text = text.replace("%", "%%")
    for c in ("\\", '"', "`", "$"):
        text = text.replace(c, "\\" + c)
    return '"' + text.replace("\\", "\\\\") + '"'


def _entry(root: Path, *, generation=3):
    root = root.absolute()
    cmd = f"{_quote(sys.executable)} -I {_quote(REPO / 'bin/daimao')} run --assets {_quote(root)}"
    path = str(REPO).replace("\\", "\\\\")
    icon = str(root / "frames/Idle/0001.png").replace("\\", "\\\\")
    items = [
        ("Standalone", "独立陪伴", "--source standalone"),
        ("Codex", "跟随 Codex", "--source codex"),
        ("DSH", "跟随 DSH", "--source dsh"),
        ("Drum", "太鼓加油", "--play Drum"),
        ("Photo", "赶上合照", "--play Photo"),
    ]
    if generation >= 2:
        items.append(("CodexHD", "跟随 Codex（高清大图）", "--source codex --size 280"))
    if generation >= 3:
        items.append(("Settings", "任务面板与设置", "--settings"))
    text = f"""[Desktop Entry]
Type=Application
Name=呆猫
Comment=独立陪伴，或跟随 Codex 与 DSH 的任务状态
Path={path}
Exec={cmd}
Icon={icon}
Terminal=false
Categories=Utility;
Actions={"".join(key + ";" for key, _, _ in items)}
"""
    for key, label, arg in items:
        text += f"\n[Desktop Action {key}]\nName={label}\nExec={cmd} {arg}\n"
    return text.encode("utf-8")


def manage(action: str, root: Path):
    target = data_home() / "applications/daimao.desktop"
    link = Path.home() / ".local/bin/daimao"
    entry = REPO / "bin/daimao"
    if link.is_symlink() and link.readlink() != entry or link.exists() and not link.is_symlink():
        raise ValueError(f"{link}：保留已有命令，请先核对")
    expected = _entry(root)
    # Only replace a known, byte-identical template with the same paths.
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError(f"{target}：保留已有的启动项，请检查路径或本地更改")
    previous = target.read_bytes() if target.exists() else None
    if previous not in (None, expected, _entry(root, generation=1), _entry(root, generation=2)):
        raise ValueError(f"{target}：保留已有的启动项，请检查路径或本地更改")
    if action == "install":
        album = Album(root)
        album.check()
        if previous is None:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(expected)
        elif previous != expected:
            with tempfile.TemporaryDirectory(dir=target.parent) as temp:
                staged = Path(temp) / target.name
                staged.write_bytes(expected)
                if target.is_symlink() or target.read_bytes() != previous:
                    raise ValueError("更新期间启动项被修改")
                os.replace(staged, target)
        if not link.is_symlink():
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(entry)
    elif action == "uninstall":
        target.unlink(missing_ok=True)
        link.unlink(missing_ok=True)
    return target.exists() and link.is_symlink()
