"""Linux entry points. Hook management runs without loading the GUI."""

import argparse
import os
import sys
from pathlib import Path

from . import __version__, codex, dsh, dsh_desktop, launcher, pet
from .assets import SIZES, Album, default_root
from .motion import FPS, SHOWS, available_shows


def parser():
    cli = argparse.ArgumentParser(prog="daimao", description="呆猫 · Linux 桌面伙伴")
    cli.add_argument("--version", action="version", version=__version__)
    commands = cli.add_subparsers(dest="action", required=True)
    run = commands.add_parser("run", help="启动或切换桌宠")
    run.add_argument(
        "--source",
        choices=["standalone", "codex", "dsh"],
        help="首次启动默认独立陪伴，已启动时保留当前来源",
    )
    run.add_argument("--play", choices=SHOWS, help="启动时点播一次")
    run.add_argument("--settings", action="store_true", help="打开任务面板，设置常驻动作、衣服和场景")
    run.add_argument("--size", type=int, choices=SIZES, help="独立桌宠的逻辑画布宽度，按屏幕倍率绘制")
    check = commands.add_parser("check", help="检查动作清单和 PNG 帧")
    check.add_argument("--full", action="store_true", help="逐帧解码并检查透明度")
    web = commands.add_parser("dsh-web", help="在本机用呆猫补丁启动 DSH Web")
    web.add_argument("--cli", default="dsh", help="DSH 可执行文件")
    web.add_argument("--port", type=int, default=0)
    web.add_argument("--no-open", action="store_true")
    commands.add_parser("dsh-desktop", help="启动带呆猫的 DSH Linux Desktop")
    manage = []
    for action, help_text in (("install", "安装"), ("uninstall", "移除"), ("status", "检查安装状态")):
        cmd = commands.add_parser(action, help=help_text)
        cmd.add_argument("target", choices=("codex", "dsh", "dsh-ui", "dsh-desktop", "desktop", "pet", "mini"))
        if action == "install":
            cmd.add_argument("--root", type=Path, help="仅 dsh-desktop：已构建的 DSH Linux 源码根目录")
        manage.append(cmd)
    for cmd in [run, check, *manage]:
        cmd.add_argument("--assets", type=Path, default=default_root(), help="包含 manifest.json 的目录")
    for cmd in [web, *manage]:
        cmd.add_argument("--dsh-home", type=Path, default=os.getenv("DSH_HOME") or Path.home() / ".dsh")
    return cli


def manage(args):
    action, target = args.action, args.target
    home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
    note = ""
    if getattr(args, "root", None) and target != "dsh-desktop":
        raise ValueError("--root 仅适用于 install dsh-desktop")
    if target in ("dsh", "dsh-ui"):
        profile = args.dsh_home / "profiles/web"
        ui = target == "dsh-ui"
        result = (dsh.install(profile, ui=ui, assets=args.assets) if action == "install"
                  else getattr(dsh, action)(profile, ui=ui))
        installed = result["installed"]
        if installed:
            note = f"\n补丁：{result['patch']}\n启动：python3 -m daimao dsh-web（沿用相同 DSH_HOME）"
    elif target == "dsh-desktop":
        installed = dsh_desktop.manage(action, args.assets, getattr(args, "root", None))
        if installed:
            note = "\n启动：应用菜单 → DSH Desktop · 呆猫，或 daimao dsh-desktop（独立配置）。"
    elif target == "desktop":
        installed = launcher.manage(action, args.assets)
    elif target in ("pet", "mini"):
        mini = target == "mini"
        if action == "install":
            pet.install(home, args.assets, mini=mini)
        elif action == "uninstall":
            pet.uninstall(home, mini=mini)
        name = pet.installed_name(home, mini=mini)
        installed = name is not None
        if installed and mini:
            note = (
                "\n桌面版：设置 → 迷你界面和智能伙伴（Mini & Pets）→ 我的智能伙伴，"
                f"刷新后选择「{name}」并显示迷你界面。"
            )
        elif installed:
            note = f"\n终端：在 /pets 中选择「{name}」。桌面版 Mini 请另用 daimao install mini。"
    else:
        if action != "status":
            getattr(codex, action)(home)
        installed = codex.status(home)
        if installed:
            note = "\n在 Codex 中打开 /hooks 核对并选择信任。"
    print(f"{target}：{'已登记' if installed else '未登记'}{note}")
    return int(installed != (action != "uninstall"))


def main():
    args = parser().parse_args()
    if args.action == "dsh-desktop":
        return dsh_desktop.launch()
    if args.action == "dsh-web":
        if not 0 <= args.port <= 65535:
            raise ValueError("invalid port")
        home = args.dsh_home.absolute()
        command = [args.cli, "web"]
        for ui in (False, True):
            state = dsh.status(home / "profiles/web", ui=ui)
            if state["installed"]:
                command.extend(["--patch", state["patch"]])
        if len(command) == 2:
            raise ValueError("请先在当前 DSH_HOME 执行 install dsh-ui 或 install dsh")
        command.extend(["--host", "127.0.0.1", "--port", str(args.port)])
        if args.no_open:
            command.append("--no-open")
        os.execvpe(args.cli, command, dict(os.environ, DSH_HOME=str(home)))
    if args.action in ("run", "check"):
        album = Album(args.assets)
        album.check(full=getattr(args, "full", False))
        if args.action == "check":
            print(f"呆猫 V{album.version}：{len(album.lengths)} 段，{sum(album.lengths.values())} 帧，768×768 RGBA，{FPS} fps")
            return 0
        if args.play and args.play not in available_shows(album.lengths):
            raise ValueError(f"V{album.version} 素材中动作不可用：{args.play}")
        if not os.getenv("DISPLAY"):
            raise RuntimeError("未找到 DISPLAY，请在 X11 或启用 XWayland 的桌面中运行")
        os.environ["GDK_BACKEND"] = "x11"
        from .desktop import run

        return run(album, args.source, args.size, args.play, open_panel=args.settings)
    return manage(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        sys.exit(f"呆猫：{exc}")
