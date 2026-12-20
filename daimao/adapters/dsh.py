"""Manage two separate Cordis overlays without editing a user's profile."""

import base64
import fcntl
import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path

from ..release import REPO
from . import dsh_sheet

SOURCE = REPO / "adapters" / "dsh"
DIRECTORY = "dsh-plugin-daimao"
UI_DIRECTORY = "dsh-plugin-daimao-ui"
FILES = ("index.js", "package.json", "cordis.patch.yml")
RECEIPT = ".daimao-install-v1.json"


def _files(directory: Path, ui: bool) -> dict[str, bytes]:
    files = (*FILES, "client.js") if ui else FILES
    if directory.is_symlink() or any(not stat.S_ISREG((directory / name).lstat().st_mode) for name in files):
        raise RuntimeError(f"Expected regular plugin files in {directory}")
    return {name: (directory / name).read_bytes() for name in files}


def _payload(ui: bool, assets: Path | None) -> dict[str, bytes]:
    files = _files(SOURCE.with_name("dsh-ui") if ui else SOURCE, ui)
    if ui:
        marker = b"__DAIMAO_WEBP_BASE64__"
        table = b"'__DAIMAO_TIMELINE__'"
        client = files["client.js"]
        if assets is None or client.count(marker) != 1 or client.count(table) != 1:
            raise ValueError("DSH 客户端需要呆猫图集和有效的插件模板")
        sheet, version = dsh_sheet.read_versioned(assets)
        data = base64.b64encode(sheet)
        plan = json.dumps(dsh_sheet.timeline(version), separators=(",", ":")).encode()
        files["client.js"] = client.replace(table, plan).replace(marker, data)
    # The bundled patch uses a package name. An unpacked --patch overlay
    # resolves a relative module next to the patch without package installation.
    files["cordis.patch.yml"] = files["cordis.patch.yml"].replace(
        b"name: " + (UI_DIRECTORY if ui else DIRECTORY).encode(), b"name: ./index.js", 1
    )
    return files


def _receipt(files: dict[str, bytes]) -> bytes:
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    return json.dumps(hashes, sort_keys=True).encode("ascii")


def status(home: Path, *, ui=False) -> dict:
    """Report files on disk; the running Web process may use other overlays."""
    target = home.absolute() / (UI_DIRECTORY if ui else DIRECTORY)
    result = {"installed": False, "patch": str(target / "cordis.patch.yml")}
    if home.is_symlink():
        raise RuntimeError("Refusing a symlinked DSH profile")
    try:
        mode = target.lstat().st_mode
    except FileNotFoundError:
        return result
    expected = {*FILES, RECEIPT}
    if ui:
        expected.add("client.js")
    if (
        not stat.S_ISDIR(mode)
        or {p.name for p in target.iterdir()} != expected
        or any(not stat.S_ISREG(p.lstat().st_mode) for p in target.iterdir())
        or (target / RECEIPT).read_bytes() != _receipt(_files(target, ui))
    ):
        raise RuntimeError(f"Unmanaged or modified overlay; inspect {target} manually")
    result["installed"] = True
    return result


def _change(home: Path, enable: bool, ui: bool, assets: Path | None = None) -> dict:
    # Serialize cooperating installers without leaving a lock file in the profile.
    fd = os.open(home, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        target = home / (UI_DIRECTORY if ui else DIRECTORY)
        current = status(home, ui=ui)
        if current["installed"] == enable:
            if enable and _receipt(_payload(ui, assets)) != (target / RECEIPT).read_bytes():
                raise RuntimeError("Overlay version changed; uninstall then install again")
            return current
        with tempfile.TemporaryDirectory(dir=home, prefix=".daimao-") as tmp:
            stage = Path(tmp) / target.name
            if enable:
                stage.mkdir(mode=0o700)
                files = _payload(ui, assets)
                for name, data in files.items():
                    (stage / name).write_bytes(data)
                (stage / RECEIPT).write_bytes(_receipt(files))
                stage.rename(target)
            else:
                target.rename(stage)
        return status(home, ui=ui)
    finally:
        os.close(fd)


def install(home: Path, *, ui=False, assets=None) -> dict:
    return _change(home, True, ui, assets)


def uninstall(home: Path, *, ui=False) -> dict:
    if not home.exists():
        return status(home, ui=ui)
    return _change(home, False, ui)


def launch_web(home: Path, *, cli: str, port: int, no_open: bool):
    """Run DSH Web with the overlays installed in the selected DSH_HOME."""
    if not 0 <= port <= 65535:
        raise ValueError("invalid port")
    home = home.absolute()
    command = [cli, "web"]
    for ui in (False, True):
        state = status(home / "profiles/web", ui=ui)
        if state["installed"]:
            command.extend(["--patch", state["patch"]])
    if len(command) == 2:
        raise ValueError("请先在当前 DSH_HOME 执行 install dsh-ui 或 install dsh")
    command.extend(["--host", "127.0.0.1", "--port", str(port)])
    if no_open:
        command.append("--no-open")
    os.execvpe(cli, command, dict(os.environ, DSH_HOME=str(home)))
