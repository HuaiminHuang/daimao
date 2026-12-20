# 从源码开始开发呆猫

在 Linux 仓库根目录操作。先用合成事件检查 Codex 状态，再按需安装图形环境。公开源码不含角色素材，以下演示和公开检查都可以在没有助手账号、Blender 或 OpenCode 的环境里运行。

## 先跑一次 Codex 轮次

准备 Git 和 Python 3.10+。在已检出的仓库中运行：

```sh
git status --short --branch
python3 -IB scripts/adapter-demo codex
python3 -B -m unittest tests/desktop/test_sessions.py tests/desktop/test_codex_retry.py
```

在演示输出里找 `contender`、`short` 和 `end`：两个会话一起处理，短调用更新文字，A 收尾后 B 继续。演示使用私有临时 Socket，不安装 Hooks。换成 `python3 -IB scripts/adapter-demo dsh` 可对照 DSH 的单轮规则。两边的预期结果见[适配器指南](adapters.md#十秒钟跑通接收端)。

## 准备开发和检查工具

1. 完整公开检查需要 Bash、Git、Python 3.10+ 与 `venv`、Node.js 22+ 和 npm、含 `libvpx-vp9` 的 FFmpeg 与 `ffprobe`。先用 `node --version` 核对主版本。按[贡献指南](contributing.md#公开检查依赖)用 `scripts/setup-check` 在新目录安装与 CI 一致的检查工具。只检查[仓库依赖方向](design.md#仓库结构与依赖)可直接运行 `python3 -B -m unittest tests/release/test_architecture.py`，仅需 Python 标准库。
2. 改桌宠窗口时，使用系统 Python 安装 GTK 3 和 Cairo 绑定。Debian/Ubuntu 可用下方命令。`bin/daimao` 使用系统 Python，虚拟环境里的包对该入口不可见。

   ```sh
   sudo apt-get install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 \
     python3-pil fonts-noto-cjk xvfb xauth xdotool dbus-daemon bubblewrap
   /usr/bin/python3 -I -c 'import gi, cairo, PIL; gi.require_version("Gtk", "3.0"); gi.require_foreign("cairo")'
   DAIMAO_XVFB=1 GDK_BACKEND=x11 xvfb-run -a dbus-run-session -- \
     /usr/bin/python3 -B -m unittest tests/desktop/test_codex_panel.py
   ```

   这组测试在独立显示器和临时配置中打开合成桌宠，覆盖设置、预览、并发提示与跳转。只在隔离显示里启用 `DAIMAO_XVFB`。有获授权的完整帧序列时，可按[桌宠启动说明](desktop.md#运行独立桌宠)单独试用。
3. 改回调或安装流程时，按[真实宿主选测](testing.md#选测真实宿主与图集)设置 `DAIMAO_CODEX_BIN`。它要求原生可执行文件和可用的用户命名空间。修改动作母版时另看 [Blender 工作区](../blender/README.md)。

## 改动从哪里开始

| 目标 | 代码与验证 |
| --- | --- |
| 新增或排查助手事件 | 先查[协议](protocol.md)，核对 `daimao/listener.py` 收包和 `daimao/turn.py` 单轮规则，再看 `daimao/state.py` 怎样汇总会话。 |
| 调整 Codex 反馈 | `daimao/reactions.py` 定义可配置范围；`daimao/motion.py` 控制切点；`daimao/panel/reaction_editor.py` 独立预览。运行 `test_codex_reactions.py` 与 `test_codex_panel.py`。 |
| 调整宿主或制作流程 | 先看[依赖图](design.md#仓库结构与依赖)。传给桌宠的事件见[本机协议](protocol.md)；导出和安装共同使用的格式见 `daimao/contracts/`。 |
| 新增测试 | 在 `tests/` 下按模块选目录，新功能单独建 `test_*.py` 或 `*.test.mjs`。用[测试说明](testing.md)里的命令按文件验证，最后跑 `scripts/check-public`。 |

## 可选：使用 OpenCode 技能

按 [OpenCode V2 安装说明](https://opencode.ai/docs/) 选择本机安装方式，例如 `npm install -g @opencode/cli`。本仓库提供一份可审阅的[项目启动技能模板](skills/daimao-dev/SKILL.md)。只想手动开发时可以直接照着模板执行。

在项目根目录运行以下命令，将模板复制到本地技能目录。`-n` 会保留同名文件；更新时先用 `diff` 核对个人改动。

```sh
mkdir -p .opencode/skills/daimao-dev
cp -n docs/skills/daimao-dev/SKILL.md .opencode/skills/daimao-dev/SKILL.md
git check-ignore .opencode/skills/daimao-dev/SKILL.md
opencode
```

在 OpenCode 里输入 `@daimao-dev 检查开发环境并运行 Codex 合成演示`。若找不到技能，检查目录名、`SKILL.md` 大小写及[技能发现和权限](https://opencode.ai/docs/skills/)。无需导入任何人的模型、账号、MCP 或插件配置。只提交 `docs/skills/` 中经过审阅的模板；`.opencode/`、本机配置、角色素材和真实会话均留在本地。移除本地副本即可停用该项目技能。
