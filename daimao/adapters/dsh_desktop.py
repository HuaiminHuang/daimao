"""Dedicated Linux DSH Desktop profile and application-menu entry."""

import fcntl
import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
from contextlib import ExitStack
from pathlib import Path

from ..assets import data_home
from ..launcher import _quote
from ..release import REPO
from . import dsh

SANDBOX = Path("/opt/google/chrome/chrome-sandbox")
PLUGINS = {"insert": [
    {"id": "daimao-observer", "name": "./dsh-plugin-daimao/index.js"},
    {"id": "daimao-ui", "name": "./dsh-plugin-daimao-ui/index.js"},
]}
# Retain the v1 receipt and the original JSON on a clean install. DSH changes
# the outer array to a block sequence when it writes its first preferences.
PATCH = json.dumps([PLUGINS], indent=2).encode() + b"\n"
INSERT = b"- " + json.dumps(PLUGINS).encode() + b"\n"


def _check_sandbox():
    info = SANDBOX.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
            or stat.S_IMODE(info.st_mode) != 0o4755 or not os.access(SANDBOX, os.X_OK)):
        raise RuntimeError(f"{SANDBOX}：需要 root 所有、权限 4755 的 Chrome 沙箱")


def _build(source: Path):
    app = source / "apps/desktop"
    dist = app / "node_modules/electron/dist"
    build = source / ".dsh-build/linux-check"
    project = build / "desktop-project"
    primary = build / "primary-runtime"
    for path in (app / "package.json", app / "lib/main.js", project / "desktop-runtime.json"):
        if not path.is_file():
            raise ValueError(f"DSH Linux 构建不完整：{path}")
    for path in (dist / "electron", primary / "dependencies/node/bin/node"):
        if not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError(f"DSH Linux 缺少可执行文件：{path}")
    _check_sandbox()
    return app, dist, project, primary


def _entry(assets: Path):
    icon = str(assets / "frames/Idle/0001.png")
    if any(c in icon for c in "\r\n\0"):
        raise ValueError("unsupported icon path")
    icon = icon.replace("\\", "\\\\")
    return f"""[Desktop Entry]
Type=Application
Name=DSH Desktop · 呆猫
Comment=DeepSeek Harness 客户端与窗口内呆猫
Exec={_quote(REPO / 'bin/daimao')} dsh-desktop
Icon={icon}
Terminal=false
Categories=Development;
""".encode()


def _receipt(source: Path, assets: Path):
    settings = json.dumps([str(source), str(assets)]).encode()
    digest = hashlib.sha256(settings + PATCH + _entry(assets)).hexdigest()
    return settings + b"\n" + digest.encode()


def _regular(path: Path):
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(mode):
        raise RuntimeError(f"拒绝操作非普通文件：{path}")
    return True


def _unchanged(path, before):
    if not _regular(path) or path.read_bytes() != before:
        raise RuntimeError("DSH Desktop 正在修改设置，请退出后重试")


def _remove(path, before):
    _unchanged(path, before)
    path.unlink()


def _create(path: Path, data: bytes, rollback: ExitStack):
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".daimao-") as tmp:
        stage = Path(tmp) / path.name
        stage.write_bytes(data)
        stage.chmod(0o600)
        path.hardlink_to(stage)  # Publish only a complete file, without clobbering.
        rollback.callback(_remove, path, data)


def _preferences(raw: bytes, installed: bool) -> bytes:
    """Validate the owned insertion; return all other settings byte for byte."""
    if installed and raw == PATCH:
        return b""
    try:
        import yaml
    except ImportError:
        raise RuntimeError("读取 DSH Desktop 偏好需要 PyYAML，请为运行呆猫的 Python 安装 PyYAML") from None

    class PreferenceLoader(yaml.SafeLoader):
        def compose_node(self, parent, index):
            event = self.peek_event()
            if event.anchor is not None or getattr(event, "tag", None) is not None:
                raise ValueError
            return super().compose_node(parent, index)

        def construct_mapping(self, node, deep=False):
            # Check decoded keys before SafeLoader can merge or overwrite them.
            keys = set()
            for key, _ in node.value:
                if key.tag != "tag:yaml.org,2002:str" or key.value in keys:
                    raise ValueError
                keys.add(key.value)
            return super().construct_mapping(node, deep)

    try:
        text = raw.decode()
        if installed:
            # DSH retains the JSON flow map inside its first YAML item.
            # Compare pairs, including duplicates, without normalizing the tail.
            decoder = json.JSONDecoder(object_pairs_hook=tuple)
            row, end = decoder.raw_decode(text, 2)
            if not text.startswith("- {") or row != decoder.decode(INSERT[2:].decode()):
                raise ValueError
            if not text.startswith("\n", end):
                raise ValueError
            text = text[end + 1:]
            if not text:
                return b""
        first = next((line for line in text.split("\n")
                      if line.strip() and not line.lstrip().startswith("#")), "")
        if not first.startswith("- "):
            raise ValueError
        rows = yaml.load(text, Loader=PreferenceLoader)
        if not isinstance(rows, list) or not rows:
            raise ValueError
        for row in rows:
            if (not isinstance(row, dict) or "insert" in row or not isinstance(row.get("id"), str)
                    or any(row["id"] == plugin["id"] or row.get("name") == plugin["name"]
                           for plugin in PLUGINS["insert"])):
                raise ValueError
        return text.encode()
    except (ValueError, RecursionError, yaml.YAMLError):
        # A parser diagnostic can include the user's configuration.
        raise RuntimeError("DSH Desktop 补丁格式或插件登记已更改，请核对 profiles/desktop/cordis.patch.yml") from None


def _replace(path, before, after):
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".daimao-") as tmp:
        stage = Path(tmp) / path.name
        stage.write_bytes(after)
        stage.chmod(0o600)
        _unchanged(path, before)
        stage.replace(path)


def _uninstall(config, patch, settings, entry, entry_data, receipt, raw):
    profile = config.parent
    fd = os.open(profile, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        # Share the overlay installer's lock while moving both plugins aside.
        fcntl.flock(fd, fcntl.LOCK_EX)
        stage = Path(tempfile.mkdtemp(dir=profile, prefix=".daimao-"))
        with ExitStack() as cleanup, ExitStack() as rollback:
            # If restoration itself fails, never recursively delete the backup.
            rollback.callback(stage.rmdir)
            for ui, name in ((True, dsh.UI_DIRECTORY), (False, dsh.DIRECTORY)):
                target = profile / name
                backup = target.rename(stage / name)
                rollback.callback(backup.rename, target)
                if not dsh.status(stage, ui=ui)["installed"]:
                    raise RuntimeError("DSH Desktop 插件已更改")
            for path, data in ((entry, entry_data), (receipt, raw)):
                tmp = cleanup.enter_context(tempfile.TemporaryDirectory(dir=path.parent, prefix=".daimao-"))
                backup = Path(tmp) / path.name
                os.link(path, backup, follow_symlinks=False)
                _remove(path, data)
                rollback.callback(path.hardlink_to, backup)
            # Commit the only file shared with Desktop last.
            if settings:
                _replace(config, patch, settings)
            else:
                _remove(config, patch)
            rollback.pop_all()
        shutil.rmtree(stage)
    finally:
        os.close(fd)


def _state(action: str, assets: Path | None = None, source: Path | None = None):
    data = data_home()
    root = data / "daimao/dsh-desktop"
    profile = root / "home/profiles/desktop"
    config = profile / "cordis.patch.yml"
    receipt = root / ".install-v1"
    entry = data / "applications/daimao-dsh-desktop.desktop"
    installing = action == "install"
    if installing:
        if source is None:
            raise ValueError("请用 --root 指定已构建的 DSH Linux 源码目录")
        if assets is None:
            raise ValueError("请用 --assets 指定素材目录")
        source = source.expanduser().resolve()
        assets = assets.expanduser().absolute()
        _build(source)

    # Check parents before looking through them, including dangling links.
    for directory in (*reversed(data.parents), data, entry.parent, root.parent, root,
                      root / "home", profile.parent, profile, root / "userData", root / "agents"):
        if directory.is_symlink() or directory.exists() and not directory.is_dir():
            raise RuntimeError(f"拒绝使用非普通目录：{directory}")
        if installing and directory in (data, root.parent, root):
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)

    with ExitStack() as stack:
        if root.exists():
            fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
            stack.callback(os.close, fd)
            fcntl.flock(fd, fcntl.LOCK_EX)
        patch = config.read_bytes() if _regular(config) else None
        present = [_regular(entry)]
        present.extend(dsh.status(profile, ui=ui)["installed"] for ui in (False, True))
        if _regular(receipt):
            raw = receipt.read_bytes()
            paths = json.loads(raw.split(b"\n", 1)[0])
            if (not isinstance(paths, list) or len(paths) != 2
                    or not all(isinstance(p, str) and Path(p).is_absolute() for p in paths)):
                raise RuntimeError(f"安装记录损坏：{receipt}")
            saved_source, saved_assets = map(Path, paths)
            if (not all(present) or raw != _receipt(saved_source, saved_assets)
                    or patch is None or entry.read_bytes() != _entry(saved_assets)):
                raise RuntimeError(f"DSH Desktop 文件已更改或缺失，请检查 {root} 和 {entry}")
            settings = _preferences(patch, installed=True)
            if installing:
                if (source, assets) != (saved_source, saved_assets):
                    raise RuntimeError("安装路径已更改，请先卸载原入口")
                for ui in (False, True):
                    dsh.install(profile, ui=ui, assets=assets)
            if action == "uninstall":
                _uninstall(config, patch, settings, entry, _entry(saved_assets), receipt, raw)
                return None
            return root, saved_source

        if any(present):
            raise RuntimeError(f"保留已有 DSH Desktop 文件，请检查 {profile} 和 {entry}")
        if patch is not None:
            _preferences(patch, installed=False)
        if not installing:
            return None
        assert source is not None and assets is not None
        for directory in (entry.parent, root / "home", profile.parent, profile,
                          root / "userData", root / "agents"):
            directory.mkdir(mode=0o700, exist_ok=True)
        with ExitStack() as rollback:
            for ui in (False, True):
                dsh.install(profile, ui=ui, assets=assets)
                rollback.callback(dsh.uninstall, profile, ui=ui)
            _create(receipt, _receipt(source, assets), rollback)
            _create(entry, _entry(assets), rollback)
            if patch is None:
                _create(config, PATCH, rollback)
            else:
                _replace(config, patch, INSERT + patch)
            rollback.pop_all()
        return root, source


def manage(action: str, assets: Path | None, source: Path | None = None) -> bool:
    if action not in ("install", "status", "uninstall"):
        raise ValueError(action)
    return _state(action, assets, source) is not None


def launch() -> int:
    installed = _state("status")
    if not installed:
        raise RuntimeError("请先安装 dsh-desktop")
    root, source = installed
    app, dist, project, primary = _build(source)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("DSH_", "ELECTRON_")) and key != "NODE_OPTIONS"}
    env.update(
        DSH_HOME=str(root / "home"), DSH_AGENTS_HOME=str(root / "agents"),
        DSH_DESKTOP_DSH_DIR=str(project), DSH_DESKTOP_PRIMARY_RUNTIME_DIR=str(primary),
        DSH_DESKTOP_USER_DATA_DIR=str(root / "userData"), DSH_DESKTOP_OPEN_DEVTOOLS="0",
        DSH_TELEMETRY_DISABLED="1", CHROME_DEVEL_SANDBOX=str(SANDBOX),
    )
    # A symlink to the executable would resolve back to the invalid bundled helper.
    # Remove only the links and executable created by this invocation.
    with ExitStack() as cleanup:
        runtime = Path(tempfile.mkdtemp(prefix=".electron-", dir=root))
        cleanup.callback(runtime.rmdir)
        exe = runtime / "electron"
        try:
            exe.hardlink_to((dist / "electron").resolve(strict=True))
        except OSError:
            with exe.open("xb") as out:
                cleanup.callback(exe.unlink)
                with (dist / "electron").open("rb") as src:
                    shutil.copyfileobj(src, out)
            exe.chmod(0o700)
        else:
            cleanup.callback(exe.unlink)
        for item in dist.iterdir():
            if item.name not in ("electron", "chrome-sandbox"):
                link = runtime / item.name
                link.symlink_to(item.resolve(strict=True))
                cleanup.callback(link.unlink)
        args = [exe, "--enable-sandbox", f"--user-data-dir={root}/userData", app]
        return subprocess.run(args, env=env).returncode
