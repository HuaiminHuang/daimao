# 呆猫 · Blender 工作区

**V0.2 为确认造型，V0.6 为当前动作库。** 备好本地环境和工程后，在仓库根目录运行 `./blender/studio` 默认打开 `blender/local/v0.6/Daimao-v0.6.blend`。只看动作可用[离线评审页](../docs/viewer.md)。新增表演详见[动作模块](../docs/animation.md)。

公开仓库提供[动作源码与清单](motion/)，V0.6 的[成品素材](../docs/downloads.md)由 GitHub Release 单独提供。母版、参考图、角色造型生成器和工程存档不公开。重建需要自备有权使用的 V0.2 母版及匹配的工具环境。[MIT](../LICENSE) 适用于项目自有代码；成品美术遵循[非商业使用条款](../ASSETS.md)。

## 查看母版

修改前另存工作副本，保留快照并单独备份本地文件。V0.4 历史工程 SHA-256：`eba2e067d3493e3c208ff1e6078872e3bdacb0303d52348ec6ee784b5abde89f`。

V0.6 工程有 92 根骨骼和 94 个 Action：4 个造型姿势、[65 段动作](../docs/motion.md)、24 个 `Pose • 动作名` 单帧姿势和 `Showcase`。单段合计 7348 帧，按 60 Hz 烘焙半帧关键帧，30 fps 播放和导出。`Showcase` 按[清单](../daimao/albums/v0.6.json)的 `sequence` 重复部分动作，共 73 段、7542 帧（约 4 分 11 秒），可按时间线标记定位。

- 选中骨架 `Daimao`，在动作编辑器切换 Action，在曲线编辑器调整关键帧。眼神、口型、围巾、道具和四肢都可单独调整。单段播放范围设为 `1…frames`；第 `frames + 1` 帧是衔接姿势，不导出。`Showcase` 有独立曲线，手改单段不会同步到展示段。
- `Ear.L/R` 和 `EarTip.L/R` 分段控制双耳，保留 `Fold` 下折。重建时按头部运动计算左右耳各自的惯性和回弹，循环先预跑再写入关键帧。改头部动作后需同步修耳朵或从脚本重建。
- 双爪没有袖子及其绒毛，保留 `Arm.L/R → Paw.L/R` 的骨骼层级。每只爪是半径 0.276 的独立球体，绕球心转动。眼皮由 `LowerLid`、`CloseLid` 形态键控制。摇草从 `Paw.L` 经 `Reed → Plume → PlumeTip` 传递运动，叶片、穗头和细芒随草茎弯曲。
- 新动作和两段摇草在动作编辑器有中文姿势标记。资产浏览器切到「当前文件」，搜索 `Pose •` 找到代表姿势。每项记录原动作和从 1 开始的帧号，含道具、眼神和镜头；修改单帧资产不会反向修改原动作。

<a id="v03-重建与检查"></a>

## V0.6 重建与检查

在仓库根目录、同一个 shell 中执行。`build.py` 只接受后台打开的 `Daimao-v0.2.blend`，不会继承后续母版的手改。默认输出到 `blender/local/v0.6/candidate`；下面新建目录，避免改写母版或报告。一次只启动一个 Blender，先保存桌面上其他工作，检查内存、显存和磁盘余量。

```sh
m=blender/motion
unset PROBE TAKES
DAIMAO_ASSETS=$(mktemp -d blender/local/motion.XXXXXXXX) || exit 1
export DAIMAO_ASSETS
candidate="$DAIMAO_ASSETS/Candidate.blend"
./blender/studio -b blender/local/v0.2/Daimao-v0.2.blend -t 3 --python-exit-code 1 -P "$m/build.py" || exit 1
cmp daimao/albums/v0.6.json "$DAIMAO_ASSETS/manifest.json" || exit 1
./blender/studio -b "$candidate" -t 3 --python-exit-code 1 -P blender/check.py || exit 1
for check in check_fleece check_rig check_stage check_extras check_study check_shot validate contacts check_ears; do
  ./blender/studio -b "$candidate" -t 3 --python-exit-code 1 -P "$m/$check.py" || exit 1
done
```

逐项确认 `PASS`。`check_study` 在完整串播里逐半帧检查连拳、侧跑和抛球的构图与接触。每次重新打开候选，检查不保存工程。`blender/check.py` 查制作环境（含 Rigify、本机 MCP 插件与 OptiX）、材质和骨架；`check_fleece` 查蓝莓绒面的着色路径和颗粒；`check_rig` 查绑定、动作槽与首尾姿势；`check_extras` 查侧身、握持、蝴蝶和草等道具的显隐与复位。其余报告写在候选旁：

| 报告 | 检查范围 |
|---|---|
| `stage-check.json` | `check_stage` 复核 24 个姿势资产、投影和道具握点，测量咬草、喝药、吹号、枕爪和小鸭接触；`prop_clearance` 记录收桨与出桨、落壶和举伞时的净距 |
| `ears-check.json` | `check_ears` 查 65 段耳根、耳尖轨迹，极值帧查耳网格自交和毛根贴合 |
| `motion-check.json` | `validate` 以 60 Hz 查 65 段接缝、圆爪轨迹、支撑脚、足底高度和毛发数量 |
| `contact-check.json` | `contacts` 确认没有可见袖子，查 65 段双爪间距及与地面、脸、头套、胸前的距离和脚部接触；`TAKES=Working,Walk` 可限定片段，会改写报告 |
| `camera-check.json` | `check_shot` 按真实 `Portrait` 相机逐半帧投影长短摇草，查景深下的脸部净距、裁切、台沿与脚线，抽查 `Showcase` 镜头一致性及回正复位 |

`prop_clearance` 在指定区间逐半帧采样，报告每段的 `[最小净距, 源码时标, 道具部件, 接近部位]`。`Row` 检查桨叶和嵌饰到左爪球面的距离；`Bloom`、`Parasol` 检查壶身、壶口和伞柄到脸及头套表面的有符号距离。三项都需大于 0.005 个场景单位。定位到 Blender 时间线时给源码时标加 1。短绒、采样间隔和未测部件仍需看连续画面和换片。

单测绑定可在另一个空目录用 `PROBE=1` 运行 `build.py`，只生成 `Probe.blend`，再用 `check_rig.py` 检查。

### 导出与回看

沿用上面的候选与 `DAIMAO_ASSETS`。`render.py` 读工程旁的清单，写同级 `frames/`，续跑按各段 `hashes.json` 复用工程与帧哈希都匹配的 PNG。系统 Python 制作脚本默认读写 `blender/local/v0.6`，需支持 WebP 的 Pillow；视频另需支持 `libvpx-vp9`、`concat` 和 `setts` 的 FFmpeg 及 ffprobe。

**只做 Codex**：`--codex` 按[采样表](motion/codex_sheet.py)只渲染 46 张不同的源帧，不能与 `--takes`、`--limit` 合用。前两条生成[终端](../docs/pet.md) V1 的 `codex/daimao/`（8 列 × 9 行）。[桌面 Mini](../docs/codex-desktop.md#从母版导出) 复用其中一部分，另从母版渲染 48 张视线和小跑姿势，导出 V3 的 `codex/daimao-mini/`（8 列 × 17 行）。两套输出各有 `spritesheet.webp` 和 `pet.json`。

```sh
./blender/studio -b "$candidate" -t 3 --python-exit-code 1 -P "$m/render.py" -- --codex || exit 1
python3 "$m/codex_sheet.py" || exit 1
./blender/studio -b "$candidate" -t 3 --python-exit-code 1 -P "$m/mini_poses.py" || exit 1
python3 "$m/codex_sheet.py" --mini
```

**全量导出**：目标为 7348 张 768×768 透明 PNG（30 fps，Cycles GPU、OptiX、48 采样）。单卡机器上按顺序运行。试片可在渲染命令的 `-P "$m/render.py"` 后加 `-- --takes Foxtail FoxtailIdle Nibble --output "$DAIMAO_ASSETS/sample"`。全量帧备齐后按需运行各打包命令。若还需要 Mini，补跑上方最后两条；`mini-poses/` 已存在时先核对母版摘要，复用或移走备份。

```sh
./blender/studio -b "$candidate" -t 3 --python-exit-code 1 -P "$m/render.py" || exit 1
bin/daimao check --full || exit 1
python3 "$m/webm.py" || exit 1
python3 "$m/viewer.py"
python3 "$m/codex_sheet.py"
python3 -m daimao.dsh_sheet
python3 "$m/dsh_pack.py"
```

- **离线评审**：`webm.py` 编码 65 段透明 VP9 WebM，回解检查帧数、透明度和底边，见 `webm-check.json`。可用 `--takes Idle Working` 选段。备齐后由 `viewer.py` 生成 `index.html` 和连续的 `review-*.webm`，回看还需保留 `webm/`。详见[评审操作](../docs/viewer.md)。
- **DSH 窗口内图集**：`daimao.dsh_sheet` 从 18 段 PNG 逐帧生成 `dsh-ui/animation.webp`，920 格，单格 128×156。见[图集规格](../docs/dsh-ui.md)和[切点与显示尺寸](../docs/motion.md)。
- **dsh-pet**：`dsh_pack.py` 仅导出当前版本。先按[版本清单](../docs/versions.md)核对帧率、顺序、片段、帧数、类型和文件名，再从 PNG 生成 `dsh-pet/daimao-config.json` 和 `dsh-pet/daimao-animation/` 下的透明 WebM（1024×576）。侧身系列合成 `Side`，两圈 `Working` 接一圈 `Groove` 合成 96 帧工作视频。详见[宿主与素材格式](../docs/research/asset-reuse.md)。

### 已完成的验证

**V0.5 母版**：在 Blender 5.2.6 LTS 中从 V0.2 重建。重新打开保存的工程，工作区、骨架、绒面、道具、舞台、镜头、耳朵、运动及接触共九项检查通过。本地清单与[包内清单](../daimao/albums/v0.5.json)逐字节一致。以下数值来自本次导出，距离采用场景单位；投影按 768×768 画幅计算。

- **重心与球爪**：65 段共 14,637 个半帧采样点（含各段结束姿势），足底最低 0.00016，球爪轴心偏差小于 0.000001。接触另测 14,572 个点，双爪球心最小间距 0.552，恰为两个半径之和。
- **双耳**：7,351 次整帧采样，耳根最大漂移小于 0.000002。两只耳尖的前后移动范围在 `Idle` 中为 0.0373、0.0473，在 `Working` 中为 0.2371、0.2600。另在前后极值和最低点检查耳朵自交及毛根贴合。
- **道具**：`Row` 桨叶到左爪最小净距 0.20294，`Bloom` 壶口、`Parasol` 伞柄到头套分别为 0.01494、0.02545。`Nibble` 源码时标 64–161 的 195 个半帧采样点都有细芒进入唇部接触区。细芒投影距眼睛中心至少 38.77 像素。

| V0.5 摇草动作 | 最大仰角 | 穗宽峰值 | 支撑底边漂移 | 双爪、草与脸的最小间隙 |
|---|---:|---:|---:|---:|
| `Foxtail` | 40.64° | 414.76 px | 0.781 px | 11.28 px（叶片） |
| `FoxtailIdle` | 34.90° | 350.87 px | 0.781 px | 7.03 px（细芒） |

正式导出另见[视频与串播](../docs/viewer.md#v05-实测)、[任务面板](../docs/gtk-checks.md#v05-实测)和[各入口实测](../docs/testing.md#v05-验收记录)。

#### V0.4 历史记录

**V0.4 正式母版**：该版七项检查通过，本地清单与[历史清单](../daimao/albums/v0.4.json)一致。球爪轴心最大偏差小于 0.000001 个场景单位，耳根最大漂移小于 0.000002。摇草按半帧抽样，计算景深模糊后的投影净距。短绒不参与几何检查，另用两段共 206 张成片复核边缘。

| 动作 | 最大仰角 | 穗宽峰值 | 支撑底边漂移 | 双爪、草与脸的最小间隙 |
|---|---:|---:|---:|---:|
| `Foxtail` | 40.64° | 414.33 px | 0.781 px | 11.37 px（叶片） |
| `FoxtailIdle` | 34.90° | 350.22 px | 0.779 px | 7.05 px（细芒） |

**媒体与宿主**：启用正式母版、浏览器和 dsh-pet 选测，76 项全部通过。另完成 2686 张 PNG 全量解码、43 个透明 WebM 的回解和 30 个 dsh-pet 视频的打包。Chrome 原速串播 2890 帧、50 个段间切点，未检测到跳帧或掉帧。dsh-pet 0.4.14 / Electron 44.7.0 稳定段为 29.54–30.00 fps，有少量掉帧。详见[播放验收](../docs/viewer.md#v04-历史实测)、[GTK 实测](../docs/gtk-checks.md#v04-实测)和[各入口的测试范围](../docs/testing.md#v04-验收记录)。

#### 复测命令

缺少相应变量时部分测试会跳过。

- `BLENDER_MASTER`：V0.6 工程文件路径（如 `export BLENDER_MASTER="$candidate"`），同目录需有 `manifest.json`。测试会在临时目录渲染并验证损坏修复。另一个测试需要本地 Codex 源帧缓存。
- `DAIMAO_PET_HOST`：含 `node_modules/dsh-pet` 和 `electron/electron` 的 Linux 测试目录，需 `xvfb-run` 和可用的沙箱。
- `VIEWER_BROWSER`：支持沙箱的 Chrome / Chromium 可执行文件路径，Node 需能加载 Playwright。

```sh
python3 -B -m unittest discover -s tests/blender -v
```

另用完整角色包检查宿主切换和帧间隔，沿用上面的 `DAIMAO_ASSETS`：

```sh
python3 -B blender/motion/host_smoke.py "$DAIMAO_ASSETS/dsh-pet" --cadence
```

**V0.3 历史对照**：24 fps，34 段、1584 帧；当时已验证 34 段评审 WebM 和 23 个 dsh-pet 视频。`dsh-pet@0.4.14`、Electron 44.7.0 沙箱中，稳定段帧间隔 p95 约 50.1 ms；从请求到完全可见通常为 251–298 ms，`Done` 回 `Idle` 约 861 ms。

## V0.1 静态姿势

1. `Portrait` 是主相机，身体向侧面，头转向观众。默认实体视图显示基本色，按 `F12` 查看实际灯光和材质。`Front`、`Three-quarter`、`Side`、`Back` 按身体朝向命名，换相机不重置头部姿势。
2. 默认隐藏叠加层，`Shift+Alt+Z` 切换叠加层。选中 `01 • Pose` 下的 `Daimao` 骨架，进入姿态模式，在资产浏览器的「当前文件」中使用 `Lean`（探头）、`Peek`（偷看）、`Paws`（抱爪）、`Sleepy`（闭眼）。这四项均为单帧姿势。标准休息姿态只供绑定；要回到探头站姿使用 `Lean`。
3. `Eye.L/R` 与 `Lid.L/R` 分别控制圆眼和闭眼线条。`Sleepy` 将睁眼部件收进脸内，日常姿态收起闭眼线条。调整脸型后要复查两套部件。
4. V0.1 的兜帽与双耳共用网格。该版主相机下兜帽高度约为全高的 58.8%，宽度约为 54.9%。

<a id="v02-造型候选"></a>

## V0.2 确认造型

打开 `./blender/studio blender/local/v0.2/Daimao-v0.2.blend`。V0.2 的 `Portrait` 相机下，含双耳的头套网格高约占站姿全高的 59.7%，宽约占 56.4%（不含绒毛）。

- `02 • Hood` 内的 `Hood`、`Ear.L`、`Ear.R` 各有独立网格。蓝色帽口属于 `Hood`，奶油色 `Face` 在表情集合里。单独看帽口可隐藏表情集合、双耳和 `06 • Short pile`。
- 转动 `Head` 带动整头。左右耳骨控制各自的耳尖，耳根按权重留在头套上。`Fold` 形态键控制耳尖下折。`Match hood normals` 按 `Seam` 顶点组混合接触处法线。修改头套轮廓后，需要复查耳根贴合、脸盘下沿以及 `Pile coverage` 顶点组。
- `06 • Short pile` 使用独立毛发曲线。选中对应的 `• Pile` 对象，在几何节点修改器里调整密度、长度、根部半径、颜色材质。视口密度为成片的 32%，按 `F12` 核对全密度。双爪保留原有形状与绑定。
- 造型评审时按[帽口与耳根参考](../docs/research/character.md#帽口与耳根)做同高、多角度对照。在相同灯光下先看分件和接缝，再开启短绒核对轮廓。V0.2 已去掉额外高光；新增动作仍需检查穿插、脚滑、耳尖轨迹及循环接缝。

制作环境为 Linux x64、Blender 5.2.6 LTS。参见[工具与渲染记录](../docs/research/blender-tools.md)。如启用 MCP for Blender，注意插件本地端口没有鉴权，勿转发端口，用完停止服务。
