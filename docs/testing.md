# 在 Linux 上测试呆猫

## V0.6 验收范围

- [新版编排](../tests/blender/test_motion_study.py)在正式清单和试演中逐半帧核对七段表演。检查开架、短拳换手、侧跑两次腾空、提前回正，以及抛球、扑空和反弹后的握点。`--study-alt` 保留同一表演的另一套机位。[构建和检查命令](animation.md#单独试看手腕和步态)
- [升级与回退](versions.md#怎样确认回退完整)使用临时用户目录和合成素材。公开检查覆盖 V0.4、V0.5、V0.6 清单、Codex 两种图集和 DSH 两种布局。GTK 点播按 V0.6 的 43 项、6698 帧核对。
- README 的动态图和 MP4 展示二维动作节拍。下方 V0.5、V0.4 的正式素材、帧率和客户端记录只对应当时的版本。

## V0.5 验收记录

按用途选择测试。只有仓库源码时，从[公开测试](#只有公开源码)开始。备有获授权的本地素材时，再按下表找相应检查。部分场景共用同一组测试，不能跨行累加。下文的帧率来自本次 Linux 测量，机器负载和宿主版本都会影响结果。

`scripts/check-public` 检查了 167 个公开文件，Ruff 和 Pyright 通过。默认环境下，Python 主套件 179 项通过、33 项跳过，动作与媒体 112 项通过、6 项跳过，Node 7 项通过、13 项跳过。

在有本地素材和相应宿主的环境中，另按下面的条件分组运行。把默认跳过的 **52 项**按完整测试名与 33 条成功命令的记录对照，全部找到通过结果。不同倍率、客户端版本或多次运行覆盖同一项时只计一次。启用 Blender 母版、浏览器和 dsh-pet 后，动作与媒体整组 118 项通过；启用 DSH 宿主和图形环境后，Node 整组 20 项通过。早期失败和重复测量中的波动见[串播与接缝](viewer.md#串播与接缝)和[终端实测](pet.md#v05-实测)。

| 范围 | 检查了什么 |
|---|---|
| [制作](../blender/README.md#已完成的验证) | 重新打开 Blender 5.2.6 LTS 母版，九项检查通过。对照骨骼、耳尖、足底、球爪和道具接触，再看试片。 |
| [原帧与视频](viewer.md#v05-实测) | 65 段、7286 帧完整解码。Chrome 原速串播 7490 帧，72 个段间切点，0 掉帧。[第三方 dsh-pet](viewer.md#第三方-dsh-pet) 另测，工作和等待循环时有少量掉帧。 |
| [GTK 桌宠](gtk-checks.md#v05-实测) | 1×、2× 各组 72 项中 71 项通过，余下的点播测试用正式素材单独通过，每档 43 项、6646 帧。另查 36 个截图场景、八轮待机、常驻间隔、任务中断和五分钟超时。 |
| [Codex](codex.md#v05-隔离联测) | 两版原生程序各跑六轮，含中断、模型拒绝、重试和工具调用。[终端 V1](pet.md#v05-实测)与[桌面 Mini V3](codex-desktop.md#v05-图集和缩放对照)分开验证。 |
| [DSH](dsh.md#真实宿主-gui-冒烟范围) | [Web](dsh-ui.md#v05-实测) 与 [Linux Desktop](dsh-desktop.md#v05-双窗口实测) 分别对照窗口内角色和独立桌宠。覆盖问答、拒绝、中断与后续轮次。 |
| [升级与回退](versions.md#怎样确认回退完整) | 临时用户目录内从 `v0.4.0` 更新六个安装目标，重复安装后回退。旧版重新识别全部目标，其他角色和测试配置保持不变。 |

**范围说明**：桌面自动化在虚拟显示和临时配置中运行。助手联测使用真实客户端和本地模拟回复，不要求个人账号信任 Hooks 或向模型发送项目内容。公开测试可按本文命令复现；实测中的额外逐帧对照、截图与个人配置均留在本机。

## V0.4 验收记录

下表列出启用本地素材和宿主后的测试范围。部分命令重复覆盖同一测试，行数不直接相加。脚本默认只跑无需个人配置的部分。

| 范围 | 结果 |
|---|---|
| Python 桌宠、安装器、协议、Codex CLI 和 DSH app-boot | 152 项中 133 项通过。其余 19 项依赖下列 GUI、正式素材或 Desktop 环境，已分组运行。 |
| GTK / D-Bus | 1×、2× 各 15 项通过；正式素材另测两种倍率，八轮待机 29.71–30.19 fps。[帧率与命中](gtk-checks.md) |
| Codex | [终端](pet.md)的 V1 单独安装与 V1/V3 共存两项通过；[桌面版](codex-desktop.md)文件访问监测和未登录启动两项通过。另在已登录 Mini 对照新版图集。两个版本的 App Server 均识别 [11 个 Hooks](codex.md#v04-隔离验收记录)，个人会话信任与任务驱动不在隔离测试内。 |
| DSH | [Node 与 Web](dsh.md#真实宿主-gui-冒烟范围) 17 项、Linux Desktop Host 与 Electron GUI 2 项均通过。 |
| Blender、媒体和评审工具 | 开启三组选测，76 项通过。正式素材另做[母版检查](../blender/README.md#v04-历史记录)、[原速串播和 dsh-pet 播放检查](viewer.md#v04-历史实测)。 |

## 只有公开源码

一次跑完公开检查：按[贡献指南](contributing.md#公开检查依赖)准备工具，在仓库根目录执行 [`scripts/check-public`](../scripts/check-public)。它会运行 Ruff、Pyright 和下列两组测试。Git 检出的仓库还会检查索引中的公开文件。解压源码包在本机运行时会跳过索引检查；`CI=true` 时缺少 Git 检出会报错。

只想分组运行测试时，准备 Python 3.10+、PyYAML、支持 WebP 的 Pillow（建议 10+）、Node.js 22+。动作与媒体测试还需要 `ffmpeg` 和 `ffprobe`，FFmpeg 需支持 `libvpx-vp9`。临时目录应支持硬链接和 Unix 套接字。

下面用 `env -i` 只保留命令搜索路径、主目录和语言设置，避免继承选测开关。无需私人素材、助手账号、桌面会话或 Blender。

```sh
# 全部 Python 测试，含动作、合成图集和透明视频
env -i PATH="$PATH" HOME="$HOME" LANG=C.UTF-8 python3 -B -m unittest discover -s tests -t . -v

# DSH 观察器和 UI 插槽注册
env -i PATH="$PATH" HOME="$HOME" LANG=C.UTF-8 node --test --test-concurrency=1 tests/*/*.test.mjs
```

只跑一个模块时，将 `-s tests` 换成 `-s tests/desktop`（桌宠和会话）、`-s tests/adapters`（助手接入）、`-s tests/release`（依赖、命令行、安装和发布）或 `-s tests/blender`（动作和媒体）。单文件示例：`python3 -B -m unittest tests/blender/test_ball.py`、`node --test tests/adapters/dsh.test.mjs`。新增 Python 测试目录时保留 `__init__.py`，以便 `unittest` 递归发现。

改目录或导入关系先跑 `python3 -B -m unittest tests/release/test_architecture.py`。它只用标准库，检查[模块依赖](design.md#仓库结构与依赖)和隔离启动。Codex 状态专项可用 `python3 -B -m unittest tests/desktop/test_sessions.py tests/desktop/test_codex_retry.py tests/desktop/test_codex_reactions.py`。

[合成素材](../tests/fixtures_daimao.py)用几何图形模拟帧序列和图集。`test_studio.py` 用临时脚本检查启动参数。输出中的 `skipped` 或 `SKIP` 表示该项没有运行；默认测试无法判断正式角色的造型、动作观感或真实客户端表现。

## 选测：独立桌宠

准备[桌宠依赖](desktop.md#运行独立桌宠)、`xvfb-run`、`xauth`、`xdotool` 和 `dbus-run-session`。测试会移动指针、点击和拖动，**只在隔离的虚拟屏幕中启用 `DAIMAO_XVFB=1`**。以下测试默认使用合成素材：

```sh
DAIMAO_XVFB=1 GDK_BACKEND=x11 xvfb-run -a dbus-run-session -- \
  python3 -B -m unittest discover -s tests/desktop -p test_desktop.py -v
DAIMAO_XVFB=1 GDK_BACKEND=x11 xvfb-run -a \
  python3 -B -m unittest discover -s tests/desktop -p test_session.py -v
DAIMAO_XVFB=1 GDK_BACKEND=x11 xvfb-run -a dbus-run-session -- \
  python3 -B -m unittest tests/desktop/test_panel.py tests/desktop/test_codex_panel.py tests/desktop/test_bounce_gtk.py -v
```

第二项自行创建私有 D-Bus，检查重复启动能否控制已有窗口。可给这一条另加 `DAIMAO_TEST_ALBUM=/绝对路径/到/v0.6`。第三项检查任务面板、搜索和常驻。Codex 多会话用合成事件和临时 SQLite 索引验证，点击测试在 GTK 调用系统打开链接的边界核对目标，避免唤起个人客户端。各组可用 `GDK_SCALE=1` 和 `GDK_SCALE=2` 分别验证；大倍率下给 `xvfb-run` 加 `-s '-screen 0 2560x1800x24 -nolisten tcp'`。有完整本地素材时，另用 `bin/daimao check --full --assets /绝对路径/到/v0.6` 检查全部 PNG。

正式 GTK 截图与输入区域检查固定读取仓库内 `blender/local/v0.6`。按 [GTK 检查](gtk-checks.md)备齐依赖后运行 `DAIMAO_GTK_ALBUM=1 python3 -IB tests/desktop/test_gtk_album.py`。可用 `DAIMAO_GTK_SHEET` 指定尚不存在的拼图文件。另用 `DAIMAO_GTK_PLAYLIST` 指向完整的 V0.6、V0.5 或 V0.4 目录，检查[逐项点播与唤醒](gtk-checks.md#逐项点播与唤醒)。

## 选测：真实宿主与图集

以下开关建议只给目标命令设置。Python 单项命令示例：

```sh
DAIMAO_CODEX_BIN=/绝对路径/到/codex \
  python3 -B -m unittest discover -s tests/adapters -p test_codex_host.py -v
```

其他 Python 项替换上面的变量和文件名；Node 项运行 `node --test tests/adapters/文件名`。路径使用绝对路径。涉及 `bwrap` 的测试需 Bubblewrap 和可用的 Linux 用户命名空间。真实 GUI 测试可能启动浏览器或 Electron，临时配置不能保证断网。请用隔离环境，保留沙箱，勿提供个人登录信息或公开本地截图。

| 测试文件 | 启用条件与范围 |
|---|---|
| `test_codex_host.py` | `DAIMAO_CODEX_BIN` 指向原生可执行文件。用 `bwrap` 检查 [Hooks](codex.md) 登记、模拟投递和卸载，无需图集。 |
| `test_codex_tui.py` | `DAIMAO_CODEX_TUI=1`，另需 `pexpect`、`bwrap`、脚本指定的 CLI 和 `blender/local/v0.6/codex/daimao/`。与 V3 共存测试还需 `daimao-mini/`。见[终端 `/pets`](pet.md)。 |
| `test_codex_turn.py` | `DAIMAO_CODEX_TUI=1`，可用 `DAIMAO_CODEX_BIN` 指向 Linux 原生 Codex。需要 `bwrap` 及系统 Python 的 `pexpect` 和 Pillow。[模拟回复时的实际换姿](pet.md#检查任务中的换姿)可用合成图集复现，正式图集另测。 |
| `test_codex_desktop.py` | `DAIMAO_CODEX_DESKTOP_OUTPUT` 指向私有临时目录。需脚本指定的桌面客户端和 `blender/local/v0.6/codex/daimao-mini/`，只检查[未登录启动与截图](codex-desktop.md)。 |
| `test_dsh.py`、`dsh.test.mjs` | 前者用 `DSH_APP_BOOT` 指向构建后的 app-boot JS，后者用 `DSH_SOURCE` 指向已构建的 DSH 源码根目录。 |
| `dsh-web.test.mjs` | 设置 `DSH_SOURCE` 或 `DSH_CLI_MODULES`（包含 `@deepseek-ai/dsh` 的 `node_modules`），用 `bwrap` 检查[原生 Web 观察器](dsh.md#离线-web-集成验收)。 |
| `dsh-ui.test.mjs` | `DAIMAO_UI_MODULES` 指向含 React 18、React DOM 和 Playwright 的 `node_modules`。按 [UI 验证](dsh-ui.md#离线验证)在 Xvfb 运行；可用 `DAIMAO_ASSETS` 指向含 `dsh-ui/animation.webp` 的目录。 |
| `dsh-client.test.mjs` | Web 入口变量任选其一，另设 `DAIMAO_UI_MODULES`（需 Playwright）和 `DAIMAO_UI_CHROMIUM`（浏览器路径）。用本地模拟服务验证工具问答和[出错、中断后的下一轮](dsh.md#出错和中断后再发起一轮)。再设 `DAIMAO_DSH_GTK_ALBUM` 可[核对同一轮在 Web 和独立桌宠上的动作](dsh.md#同一轮同时看-web-和独立桌宠)。 |
| `test_dsh_desktop_host.py` | `DAIMAO_DSH_DESKTOP_ROOT` 指向[已构建的 Linux 源码树](dsh-desktop.md)。观察器测试需 `bwrap`，另设 `DAIMAO_DSH_DESKTOP_GUI=1` 才运行 Electron。 |

真实 DSH Web 客户端和 Electron 测试会重建子进程环境，请将完整素材放在 `blender/local/v0.6`，包括 `dsh-ui/animation.webp`。Web 与独立桌宠一起测时，两者都采用 `DAIMAO_DSH_GTK_ALBUM` 指定的目录。详见 [DSH GUI 测试范围](dsh.md#真实宿主-gui-冒烟范围)。

## 选测：制作与评审工具

用 `python3 -B -m unittest discover -s tests/blender -p test_viewer.py -v` 单独运行评审页测试。按需在命令前设置相应变量，并替换文件名：

- `test_viewer.py`：`VIEWER_BROWSER` 指向支持沙箱的 Chromium，Node 需能加载 Playwright。合成短片用 `--from-first-frame` 等待第 0 帧回调，再原速播放。正式视频另用 `node blender/motion/check_viewer.cjs` 检查点击后的直接起播；两种方式和判断条件见[离线评审](viewer.md#验证)。
- `test_host_smoke.py`：`DAIMAO_PET_HOST` 指向已准备好的第三方 dsh-pet 环境，使用合成视频。它与 DeepSeek Harness 的 Observer 是两套入口。
- `test_render.py`：仅在已准备好 [Blender 工作区](../blender/README.md)时设置 `BLENDER_MASTER` 指向获授权的 `.blend` 母版。它在临时目录渲染两帧待机，损坏第二帧再检查能否只修复该帧。母版旁有完整清单、Codex 采样帧和对应的 `hashes.json` 时，另在临时副本中去掉 `Error` 第 39 帧，检查能否补回这一帧并复用其余 45 帧。只在空闲显卡上串行运行。
