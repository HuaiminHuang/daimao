# 在 ChatGPT 桌面版的 Codex Mini 中使用呆猫

桌面 Mini 的「我呆呆的猫 V0.5」使用 **V3 图集**，包含 16 个视线方向和八方向小跑。同名的[终端 `/pets`](pet.md) 使用 V1 图集。V3、V1 表示客户端格式，两个包独立安装，无需启动 GTK 桌宠或信任 [Hooks](codex.md)。

## 安装和显示

1. 在 Linux 上准备 Python 3.10+、支持 WebP 的 Pillow 和本地素材 `codex/daimao-mini/pet.json`、`codex/daimao-mini/spritesheet.webp`。请确认安装命令和桌面进程使用同一个 `CODEX_HOME`（默认 `~/.codex`）。在仓库根目录执行：

   ```sh
   bin/daimao install mini --assets "/绝对路径/到/v0.5"
   bin/daimao status mini
   ```

   `--assets` 指向包含 `codex/` 的目录，省略时按[素材查找顺序](versions.md#选择素材)选择。`status mini` 提示实际登记的名称；`已登记` 表示 `$CODEX_HOME/pets/daimao-mini/` 中的文件与安装记录通过校验，不能确认客户端已加载或选中。

2. 在已登录的客户端打开 **设置 → 迷你界面和智能伙伴 → 我的智能伙伴**。也可用 `codex://settings` 打开设置。
3. 刷新列表，查看预览，选择与 `status mini` 提示一致的「我呆呆的猫 V0.5」或回退后的「我呆呆的猫 V0.4」。
4. 显示迷你界面（Mini），在实际小窗中确认角色和动作。若列表里找不到新版，先核对 `$CODEX_HOME/pets/daimao-mini/` 的安装状态，再刷新列表。

### 更新和回退

已登记且未改动的 V0.4 包可直接执行上面的安装命令升级，无需先卸载。同版重新导出后也可更新，内容相同则跳过。要回退，请指定保留的 V0.4 **Mini** 导出，再刷新列表并核对实际小窗：

```sh
bin/daimao install mini --assets "/绝对路径/到/v0.4"
bin/daimao status mini
```

独立导出只需上述两个文件。若根目录有 `manifest.json`，完整动作清单必须与图集显示名的版本相符。请只使用可信导出；安装器无法从像素判断制作版本。安装与回退保留终端包、客户端选择和账号数据。

### 仍能看到旧版「呆猫」

V0.4 验收时，已登录的 Linux 客户端可将本地 V1/V2 迁移到账号。已有映射可能遮住同 ID 的本地更新：替换 `daimao` 后刷新，Mini 的六张实际画面仍匹配旧图集。当时的迁移流程跳过 V3。行为可能随客户端版本、账号或工作区而变。

若本机文件已更新，先核对 `CODEX_HOME`、`status mini` 和预览，再检查同一账号的网页版智能伙伴设置。本地卸载会保留账号副本。更新本地包无需删除账号旧卡；删除账号卡片可能永久移除图集并影响其他客户端的选择。

## 为什么和播放器不同

Mini 用 **192×208** 的格子存一个姿势，换格节奏由客户端决定。V3 的 76 个有效格包含方向变体，无法容纳 V0.5 的 65 段连续动作。提高源帧分辨率或调整 GTK 的 `--size` 都不会改变 Mini 的格子大小。

**V0.4 实测环境**中，V3 待机四格共 6.6 秒，小跑每格 120 毫秒。Mini 使用 `image-rendering: pixelated`，在 2.5 倍屏幕上，224 CSS 像素宽的画布占 560 个物理像素，单格放大约 2.92 倍。角色轮廓内约 66% 的行、列与前一行、列完全相同。缩小 Mini 可缓解台阶感；同机 Chromium 对照中，112 CSS 像素时重复行比例约 32%。

准备完整 PNG 序列后，用应用菜单「呆猫 → 跟随 Codex（高清大图）」或运行 `bin/daimao run --source codex --size 280`。[独立桌宠](codex.md#高清播放与版本切换)在 2× 下使用 560 像素宽的画布，从 768×768 原帧平滑缩放，按 30 fps 播放。任务联动另需[配置并核对 Hooks](codex.md)。只看动作也可以打开[离线评审页](viewer.md)。

## 从母版导出

已有 V3 图集可跳过。准备有权使用的 V0.5 母版、与[包内清单](../daimao/albums/v0.5.json)逐字节一致的 `manifest.json` 和 `frames/` 中的采样帧（[render.py](../blender/motion/render.py) 的 `--codex` 选出的帧已足够）。当前打包器校验完整动作清单，只导出 V0.5。请在仓库根目录执行，替换示例中的母版路径：

```sh
export DAIMAO_ASSETS="/绝对路径/到/v0.5"
./blender/studio -b "/绝对路径/到/V0.5母版.blend" -t 3 --python-exit-code 1 -P blender/motion/mini_poses.py
python3 blender/motion/codex_sheet.py --mini
```

[方向姿势脚本](../blender/motion/mini_poses.py)从 `Lean` 开始，渲染 48 张补充 PNG 和摘要，拒绝覆盖已有的 `mini-poses/`；已生成则跳过这一步。[打包脚本](../blender/motion/codex_sheet.py)会替换 `codex/daimao-mini/` 下的同名导出文件。视线和小跑从 `mini-poses/` 读取，其余从 `frames/` 读取。编号从 1 起，例：31 对应 `0031.png`。

| 图集行（从上到下） | 源动作 | PNG 编号（从左到右） |
| --- | --- | --- |
| `idle` | `Idle` | 1、31、72、96 |
| `running-right`、`running-left` | `Run90`、`Run270` | 各 1–4 |
| `waving` | `Wave` | 17、24、30、45 |
| `jumping` | `Done` | 10、22、31、49 |
| `failed` | `Error` | 26、35、42、35 |
| `waiting` | `Waiting` | 7、30、39、60 |
| `running` | `Working` | 10、17、26、1 |
| `review` | `Thinking` | 1、22、45、59 |
| 视线（两行） | `Look`，从正上方起顺时针 | 1–8、9–16 |
| 其余六个跑动方向 | `Run0`、`Run180`、`Run45`、`Run315`、`Run135`、`Run225` | 各 1–4 |

画面完整缩至 192×192，上下各留 8 像素透明边。V3 清单的 `id` 为 `daimao-mini`、`spriteVersionNumber` 为整数 `3`。图集为单帧 1536×3536 RGBA WebP，17 行，每行 8 列；两行视线各用 8 格，其余各用 4 格，未用列须全透明。导出后仍需安装并刷新列表。

## 停用和卸载

只想收起小窗时隐藏 Mini 即可。只想在桌面版换角色时，在「我的智能伙伴」中另选一个，终端选择不受影响。

用安装时的 `CODEX_HOME` 运行 `bin/daimao uninstall mini`。卸载只移除校验通过的 `daimao-mini` 目录，保留客户端选择配置和终端包。手动复制的包、摘要记录缺失或文件冲突请见[卸载、更新和冲突](pet.md#卸载更新和冲突)。

## V0.5 图集和缩放对照

正式 V3 图集为 1,169,228 字节。76 个有效格中有 75 幅不同的画面：失败行的第 2、4 格都用 `Error` 第 35 帧，让抬眼动作来回摆动。16 个视线格互不相同。全部格子均与原帧或方向姿势的导出结果匹配，最小透明边距 20 像素，完全透明处无 RGB 残留。V1 官方校验器只适用于[终端图集](pet.md#v05-实测)。

[导出器](../blender/motion/codex_sheet.py)在预乘颜色上用半径 2.4 原帧像素的高斯模糊处理轮廓，再用 BOX 缩小。完全不透明的区域沿用 Lanczos 缩小的细节。用同一批原帧直接以 Lanczos 缩小作对照，V3 格内水平或竖直相邻像素的最大 Alpha 差从 234 降到 136（满量程 255），各格 Alpha 总量最多变化 0.039%。完全不透明区域的 633,317 个像素与对照图的 RGB 一致。放大后能否看到台阶，还取决于宿主如何缩放图格。

从待机、挥爪、跳跃、失败、等待、工作和审阅七行各取四格。左两档用离线 Chromium 复现 `pixelated` 缩放，右两档用 GTK 的绘图代码从同一批原帧重绘。表中比例按每格可见区域内与上一行完全相同的像素行数计算，再对 28 格取平均，数值越高，放大后的台阶越明显。

| 画面 | Mini 模拟 112 CSS px | Mini 模拟 224 CSS px | GTK 280 逻辑 px | GTK 384 逻辑 px |
|---|---:|---:|---:|---:|
| 屏幕倍率 | 2.5× | 2.5× | 2× | 2× |
| 物理宽度 | 280 px | 560 px | 560 px | 768 px |
| 相邻行重复 | 31.55% | 65.90% | 0% | 0% |

再把两档 Mini 模拟扩展到 V0.4 和 V0.5 各自的全部 76 格。304 张 Chromium 截图都能匹配到正确的版本和对应图格。V0.5 在 112、224 CSS px 下，全部格的平均重复行分别为 31.52%、65.90%。

另用[临时配置启动测试](#可选复现未登录启动测试)在 Xvfb 中打开 Linux ChatGPT 26.1209.32027。V0.5 的两个文件与原包一致，12 秒后截图显示登录页。观察期间没有检测到客户端读取 `pet.json` 或 `spritesheet.webp`。这次只确认了未登录启动，无法据此判断 Mini 是否已加载新版。

核对登录后的选择，还要观察实际 Mini。只看轮廓有误判风险：去除透明留白、折叠重复行列后，两版有 3 个小跑姿势的 Alpha 完全相同。比对时再检查预乘后的颜色，允许少量取整误差。不能区分的画面留作未知。同版多个格子都匹配时，单张截图无法确定播放到了哪一格。

## V0.4 验收记录

- **V3 图集**：单帧无损 WebP，1536×3536，17 行、76 个有效格，1,161,508 字节。可见轮廓离格边至少 19 像素，完全透明处 RGB 残留为零。
- **已登录 Linux ChatGPT 26.1209.32027**：刷新后选中「我呆呆的猫 V0.4」。在实际 Mini 取样 7.45 秒，观察到 5 次变化、4 种不同的画面。折叠相邻重复行列后，四张画面的 Alpha 均逐像素匹配新版图集。该检查确认选中版本及画面变化，未覆盖每种方向和任务状态。
- **未登录的临时会话**：窗口显示登录页，观察期间未见读取图集。终端与 Mini 共存另见[真实终端测试](pet.md#图集规格和验收)。

## 可选：复现未登录启动测试

[桌面测试](../tests/adapters/test_codex_desktop.py)的 GUI 部分默认跳过。启用后会启动真实的 `/usr/lib/chatgpt/ChatGPT`，通过 `LOCAL_ROOT` 从 `blender/local/v0.5/codex/daimao-mini/` 复制图集，不读取 `DAIMAO_ASSETS`。须事先备齐两个导出文件。需要 `prlimit`、`dbus-run-session`、`xvfb-run`、`xauth`、`xdotool`、系统 Python 3 和支持 X11 的 Pillow。在仓库根目录执行：

```sh
out=$(mktemp -d) &&
TMPDIR="$out" DAIMAO_CODEX_DESKTOP_OUTPUT="$out" python3 -B -m unittest discover -v -s tests/adapters -p test_codex_desktop.py
```

测试使用临时 `HOME`、`CODEX_HOME`、XDG 目录、浏览器数据目录、独立 D-Bus 会话和 Xvfb 虚拟屏幕。`TMPDIR` 宜用较短的路径，以免 Chromium 创建的 Unix 套接字超出长度限制。`DAIMAO_CODEX_DESKTOP_OUTPUT` 只用于保存截图。测试限制代理和域名解析，但仍使用当前系统用户，未隔离文件系统和网络命名空间，无法保证所有子进程断网。

测试报告文件读取事件和本地 PNG 路径。通过表示副本一致、找到可见窗口并取得截图。具体页面需人工查看；登录后的选择和动画需另行确认。
