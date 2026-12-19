# 呆猫 V0.5 离线评审

**V0.5 正式渲染、浏览器原速检查和客户端实测尚未完成。** 以下数量由[动作清单](../daimao/albums/v0.5.json)计算，操作按[评审页源码](../blender/motion/viewer.py)说明。公开仓库不附角色素材。

生成评审页后，用支持透明 VP9 WebM 的 Chrome 或 Edge 直接打开 `blender/local/v0.5/index.html`，先确认页头是 V0.5。播放无需服务端、网络或 FFmpeg。

在获授权的环境中移动评审页时，保留以下相对位置。清单已嵌入页面，播放时无需另带 PNG 或 Blender 工程。

| 文件 | 用途 |
|---|---|
| `index.html` | 入口、动作目录和播放控件 |
| `webm/` | 清单 `clips` 中每个动作对应一个 768×768 的透明视频 |
| 页面引用的 `review-*.webm` | `sequence` 各段共用一条连续轨道，段间只更新界面，不切换视频源 |

- **整套串播**：目录有 65 段、7286 帧。按 `sequence` 以 30 fps 串播，含重复段共 73 段、7490 帧，约 4 分 9.67 秒。目录高亮、段号、进度条和帧号跟随当前段。串播顺序用于看稿，桌宠实际按[任务和点播规则](reactions.md)换动作。
- **检查接缝**：可选 0.25×、0.5×、1×，切换动作时保留速度。空格或点击画面暂停。Home / End 定位当前段首尾，← / → 可跨段逐帧。拖进度条会暂停并定位到当前段内的指定帧。
- **单个动作**：点目录或按 ↑ / ↓ 进入单段。进入、退出和单次动作默认播完停在末帧，循环和保持动作默认复读。按 L 或点「循环」切换当前动作或整套循环。切换动作会重新采用其默认值。
- **看边缘**：切换深浅底色和 180、320、大尺寸。大尺寸随可用空间缩放。

## 用中文关键帧看表演

在「动作目录」搜中文动作名、英文名（忽略大小写）或分解姿势，例如「扑空」。点匹配的动作，再点画面下方带帧号的中文按钮，暂停到该姿势。搜索只筛选目录；先移出搜索框再用快捷键，↑ / ↓ 仍按完整目录切换。

V0.5 的 22 段新动作和两段改编的狗尾巴草有[分解标记](../blender/motion/score.py)。页面显示**段内帧号，从 1 开始**，比源码 `MARKS` 的编号多 1。这里的关键帧是看表演的定位点，与视频编码的关键帧分开。旧版清单不会套用新版标记。

| 搜索或对照 | 在页面点这些帧 | 复核重点 |
|---|---|---|
| 狗尾巴草 | `FoxtailIdle` 48 腕部翻转 → 70 递到眼前；`Foxtail` 173 假意送出 → 199 突然抽回 → 229 再给一次；`Nibble` 80 轻咬 → 145 闭眼拉住 → 202 打喷嚏 | 分别为 144、300、240 帧。缩到 180，看草穗和嘴、眼的位置。 |
| `Toss` / `Fumble` | 都从 57 送球离爪到 77 仰望球顶；97 对照合爪接住和扑空。漏接后看 103 触地弹起 → 123 兜住球 | 慢放看离爪、触地、接住时球有没有跳位。 |
| 拔胡萝卜 / 浇水等花开 | `Harvest` 79 没拔动 → 115 带土拔出；`Bloom` 102 收住水流 → 124 破土 → 165 花瓣绽放 | 原速看停顿是否够读懂，深浅底下看泥土、水滴和花瓣边缘。 |
| 旋伞格挡 / 趴着探头 | `Parasol` 63 受力后缩 → 81 探头偷看；`DozePeek` 85 右耳先听 → 120 抬眼寻找 | 看遮挡时能否读出眼神，回正时镜头是否平稳。 |

## 重新生成

以下命令均在仓库根目录运行。默认素材根目录为 `blender/local/v0.5`，可设置 `DAIMAO_ASSETS` 指向另一份已授权的导出目录。先备齐该版 `manifest.json` 和 `frames/<动作名>/0001.png` 起的 768×768 RGBA 帧。编码需要 Pillow、支持 `libvpx-vp9` 的 FFmpeg；串播还需 `concat`、`setts` 和 ffprobe。

```sh
python3 blender/motion/webm.py
python3 blender/motion/viewer.py
```

第一步用[编码器](../blender/motion/webm.py)生成 `webm/`，回解检查并写 `webm-check.json`。先看几段可改用 `python3 blender/motion/webm.py --takes Idle Toss Fumble`。单段视频已备齐时，只需运行第二步。

细小的半透明水滴可能在压缩后消失，改变画面的可见底边。如果回解只发现透明度或底边超差，编码器会对该段改用 VP9 无损模式重试一次，再逐帧检查。报告中的 `lossless: true` 表示此次使用无损模式；文件可能较大，颜色仍按 YUVA 4:2:0 取样。检查失败时保留已有视频，修正并重新导出后再组装串播。

生成器检查现有单段的帧率、时长、帧数、关键帧和每帧 Alpha 附加数据。按 `sequence` 直接复制 VP9 视频流，按全局帧号重排毫秒时间戳，并对整条轨道复查。它刷新 `index.html`，另存按内容命名的预览轨道，保留已有视频。串播所需素材缺失时仅生成单段页，补齐后需重新运行。

串播保留原动作的全部姿态，不插帧、不淡化接缝。手动选片和整套末尾回到开头仍可能有加载或定位延迟。

## 从 PNG 另行导出客户端素材

这些导出独立于评审视频，按目标选择命令：

```sh
python3 blender/motion/dsh_pack.py
python3 blender/motion/codex_sheet.py
python3 blender/motion/codex_sheet.py --mini
```

[Codex 图集导出器](../blender/motion/codex_sheet.py)按表采样，终端 V1 写到 `codex/daimao/`，桌面 Mini V3 写到 `codex/daimao-mini/`，各含 `pet.json` 和 `spritesheet.webp`。Mini 另需 `mini-poses/` 下的视线和跑步帧。详见[版本与本地图集](versions.md)。

[dsh-pet 打包器](../blender/motion/dsh_pack.py)生成 `dsh-pet/daimao-config.json` 和 `dsh-pet/daimao-animation/` 下的 1024×576 透明 WebM。若旧包中有已停用的视频，请先将旧 `dsh-pet/` 移到别处备份，打包器会拒绝清单外文件。

宿主默认待机权重 80，「日常」20，后者包括举起狗尾巴草、舔爪洗脸、合爪侧听、光点去哪了和掩嘴偷笑等。「户外」「玩耍」「战斗」「小剧场」默认权重均为零。咬狗尾巴草和趴着探头归「玩耍」，摇狗尾巴草归「小剧场」。`Side.webm` 依次拼入 `SideIn → SideRun → SideRun → SideLook → SideOut`。

宿主的 `Working.webm` 循环播放 `Working → Working → Groove`，按每段 32 帧计，共 96 帧、3.2 秒。评审目录中可单看工作、加速踏步和半步收势。检查前两者从同一 Lean 姿势出发并以相同速度衔接。`WorkLand` 为 8 帧单次动作，供独立运行时在 Working 前半段退出，不拼入宿主循环。

## 验证

```sh
python3 blender/motion/test_viewer.py -v
node blender/motion/check_viewer.cjs
```

第一条用合成透明视频测试封装与逐帧解码。设置 `VIEWER_BROWSER` 为支持沙箱的 Chrome / Chromium 可执行文件并让 Node 能找到 `playwright`（必要时设置 `NODE_PATH`），可同时运行交互测试。

第二条[原速检查](../blender/motion/check_viewer.cjs)需要上述浏览器环境及完整评审页和视频，沿用 `DAIMAO_ASSETS`。脚本使用临时 HOME 和离线浏览器上下文，若目录内有 `manifest.json`，会与页面内嵌清单逐项核对。先确认版本，脚本按页面清单计算预期值。

**V0.5 验收目标**：关闭循环，整套只加载一次，7490 次画面回调，全局帧号 0–7489 连续，72 个段间切点，时长误差不超过 1 毫秒，无掉帧、无中途等待或跳转，最大帧间隔小于 67 毫秒。系统负载会影响间隔。另手动看 `Bow → Idle` 的循环接缝，脚本不测末尾重新定位。

在 Linux 上将 `DAIMAO_PET_HOST` 指向备有 `node_modules/dsh-pet`（0.4.14）和 `electron/electron` 的目录。用以下命令另做[宿主检查](../blender/motion/host_smoke.py)：

```sh
python3 -B blender/motion/host_smoke.py "${DAIMAO_ASSETS:-blender/local/v0.5}/dsh-pet" --cadence
```

脚本在临时目录中启动宿主，检查抽到的状态视频的 30 fps 时间戳、透明度和恢复。`sourceFrames` 为源视频帧数；`all.fps` 和 `stable.fps` 为显示回调间隔估算值，后者只计首个可见回调 250 毫秒后完全显现的样本。工作和等待各观察至少两个完整周期的时长。

## V0.4 历史实测

以下仅对应[旧版清单](../daimao/albums/v0.4.json)的 43 段、2686 帧，串播含重复段共 51 段。不能据此判断 V0.5 表现。

V0.4 在 Chrome 156.0.8078.47 中以原速播放 96.333 秒，单次加载，解码与画面回调均为 **2890 帧**。第 0–2889 帧连续，50 个段间切点，0 掉帧。帧间隔 p95 为 33.4 毫秒，最大 35.4 毫秒，切点处最大 33.4 毫秒。另按原帧对照 50 处切点及 `Bow → Idle` 的首尾接缝；末尾重新定位的等待时间不计入上述测量。

同一批 PNG 另导出 30 个 1024×576 的 dsh-pet 视频。dsh-pet 0.4.14、Electron 44.7.0 开启沙箱，按待机 → 工作 → 等待 → 成功 → 待机试播。各段稳定区间依次为 30.00、29.54、29.90、30.00、30.00 fps，p95 均为 33.4 毫秒。五段的掉帧计数增量合计 4，工作段另少 1 次画面回调。该采样覆盖宿主切换和循环，不能代表其余每段的持续帧率。
