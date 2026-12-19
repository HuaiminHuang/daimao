# 呆猫 V0.4 离线评审

已有本地评审素材时，用支持透明 VP9 WebM 的 Chrome 或 Edge 直接打开 `blender/local/v0.4/index.html`。播放无需服务端、网络或 FFmpeg。公开仓库提供[评审页源码](../blender/motion/viewer.py)和[动作清单](../blender/motion/manifest.json)，不附角色素材。

在获授权的环境中移动评审页时，保留以下相对位置。清单已嵌入页面，播放时无需另带 PNG 或 Blender 工程。

| 文件 | 用途 |
|---|---|
| `index.html` | 入口、动作目录和播放控件 |
| `webm/` | 清单 `clips` 中每个动作对应一个 768×768 的透明视频 |
| 页面引用的 `review-*.webm` | `sequence` 各段共用一条连续轨道，段间只更新界面，不切换视频源 |

- **整套串播**：V0.4 目录有 43 段独立动作、2686 帧。Showcase 按 `sequence` 顺序以 30 fps 播放，含重复段共 51 段、2890 帧。目录高亮、段号、进度条和帧号跟随当前段。
- **检查接缝**：可选 0.25×、0.5×、1×，切换动作时保留速度。空格或点击画面暂停。Home / End 定位当前段首尾，← / → 可跨段逐帧。拖进度条会暂停并定位到当前段内的指定帧。
- **单个动作**：点目录或按 ↑ / ↓ 进入单段。进入、退出和单次动作默认播完停在末帧，循环和保持动作默认复读。按 L 或点「循环」切换当前动作或整套循环。切换动作会重新采用其默认值。
- **看边缘**：切换深浅底色和 180、320、大尺寸。大尺寸随可用空间缩放。

在目录里找「狗尾巴草」可分别点播「举起狗尾巴草」`FoxtailIdle`（56 帧，约 1.867 秒）和「摇狗尾巴草」`Foxtail`（150 帧，5 秒）。两段默认单次播放。检查长版是否一直面向正面；再点「出错」`Error`（70 帧），确认耳朵垂下、歪头抬眼时双爪保持低位，脸部清晰可见。

## 重新生成

先按[导出与回看](../blender/README.md#导出与回看)备齐单段 WebM。在仓库根目录运行 `python3 blender/motion/viewer.py`。默认读取 `blender/local/v0.4/manifest.json` 和 `webm/`，可用 `DAIMAO_ASSETS` 指定另一份素材目录。需要带 `concat`、`setts` 的 FFmpeg 和 ffprobe。

生成器检查现有单段的帧率、时长、帧数、关键帧和每帧 Alpha 附加数据。按 `sequence` 直接复制 VP9 视频流，按全局帧号重排毫秒时间戳，并对整条轨道复查。它刷新 `index.html`，另存按内容命名的预览轨道，保留已有视频。串播所需素材缺失时仅生成单段页，补齐后需重新运行。

串播保留原动作的全部姿态，不插帧、不淡化接缝。手动选片和整套末尾回到开头仍可能有加载或定位延迟。

## dsh-pet 与单段动作的对应关系

`python3 blender/motion/dsh_pack.py` 从同一素材目录的 PNG 生成 `dsh-pet/daimao-config.json` 和 `dsh-pet/daimao-animation/`。若旧包中有已停用的视频，请先将旧 `dsh-pet/` 移到别处备份，打包器会拒绝清单外文件。

「日常」包含侧耳听、揉眼睛、举起狗尾巴草（`FoxtailIdle.webm`）和躲猫猫。「小剧场」包含摇摆舞、摇狗尾巴草（`Foxtail.webm`）和追蝴蝶。「小剧场」和「散步」默认权重为零。`Side.webm` 依次拼入 `SideIn → SideRun → SideRun → SideLook → SideOut`。

宿主的 `Working.webm` 循环播放 `Working → Working → Groove`，按每段 32 帧计，共 96 帧、3.2 秒。评审目录中可单看工作、加速踏步和半步收势。检查前两者从同一 Lean 姿势出发并以相同速度衔接。`WorkLand` 为 8 帧单次动作，供独立运行时在 Working 前半段退出，不拼入宿主循环。

## 验证

V0.4 在 Chrome 156.0.8078.47 中以原速播放 96.333 秒，单次加载，解码与画面回调均为 **2890 帧**。第 0–2889 帧连续，50 个段间切点，0 掉帧。帧间隔 p95 为 33.4 毫秒，最大 35.4 毫秒，切点处最大 33.4 毫秒。另按原帧对照 50 处切点及 `Bow → Idle` 的首尾接缝；末尾重新定位的等待时间不计入上述测量。

同一批 PNG 另导出 30 个 1024×576 的 dsh-pet 视频。dsh-pet 0.4.14、Electron 44.7.0 开启沙箱，按待机 → 工作 → 等待 → 成功 → 待机试播。各段稳定区间依次为 30.00、29.54、29.90、30.00、30.00 fps，p95 均为 33.4 毫秒。五段的掉帧计数增量合计 4，工作段另少 1 次画面回调。该采样覆盖宿主切换和循环，不能代表其余每段的持续帧率。

```sh
python3 blender/motion/test_viewer.py -v
node blender/motion/check_viewer.cjs
```

第一条用合成透明视频测试封装与逐帧解码。设置 `VIEWER_BROWSER` 为支持沙箱的 Chrome / Chromium 可执行文件并让 Node 能找到 `playwright`（必要时设置 `NODE_PATH`），可同时运行交互测试。

第二条[原速检查](../blender/motion/check_viewer.cjs)使用独立临时 HOME 和离线浏览器上下文，需要上述浏览器环境及完整的 V0.4 评审页和视频，沿用 `DAIMAO_ASSETS`。脚本关闭循环，按清单检查时长、回调数、首尾帧、切点数和帧号连续性，要求仅加载一次、无掉帧，最大帧间隔小于两帧时长向上取整后的 67 ms。系统负载会影响实测间隔。

已准备 `DAIMAO_PET_HOST` 的 Linux 环境可运行 `python3 -B blender/motion/host_smoke.py blender/local/v0.4/dsh-pet --cadence`。脚本在临时目录中启动 dsh-pet 0.4.14，检查抽到的状态视频的 30 fps 时间戳、透明度和恢复。`sourceFrames` 为源视频帧数；`all.fps` 和 `stable.fps` 为显示回调间隔估算值，后者只计首个可见回调 250 ms 后完全显现的样本。工作和等待各观察至少两个完整周期的时长。合成测试不能代替正式素材验收。
