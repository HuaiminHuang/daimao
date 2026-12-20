# GTK 正式素材验收

在仓库根目录运行。[验收脚本](../tests/test_gtk_album.py)固定读取
`blender/local/v0.5/manifest.json` 和 `frames/动作名/0001.png` 起的完整序列。
[V0.5 清单](../daimao/albums/v0.5.json)含 65 段、7286 帧，30 fps，768×768 RGBA。
脚本核对动作名、逐段帧数和所有 PNG 的头尾，窗口只抽样播放。要逐帧解码并检查透明通道和构图，另跑
`bin/daimao check --full --assets blender/local/v0.5`。

需要 GTK 3、PyGObject、PyCairo、gi-cairo、支持 XCB 的 Pillow、中文字体、Node.js 22+、
`xvfb-run`、`xauth`、`xdotool`、`xsetroot`、`dbus-run-session`、libX11 和 libXext。

```sh
out=$(mktemp -d)
DAIMAO_GTK_ALBUM=1 DAIMAO_GTK_SHEET="$out/gtk.png" python3 -IB tests/test_gtk_album.py
printf '%s\n' "$out/gtk.png"
```

默认跳过。`DAIMAO_GTK_ALBUM=1` 启用验收；省略 `DAIMAO_GTK_SHEET` 只做检查，指定的文件必须尚不存在。
`DAIMAO_ASSETS` 和 `DAIMAO_TEST_ALBUM` 不改变此脚本的素材目录。
脚本自行设置 `GDK_BACKEND=x11`，依次以 `GDK_SCALE=1`、`2` 启动
Xvfb 和私有 D-Bus，使用临时 HOME 和独立运行目录，每个缩放限时 85 秒。若本地已有
`~/.local/share/daimao/gtk`，临时数据目录会链接该目录以加载 gi-cairo。
测试只向 Codex 钩子脚本和 DSH 适配器注入合成事件，不启动助手或发送模型请求。
其余[虚拟桌面测试](testing.md#选测独立桌宠)使用 `DAIMAO_XVFB=1`，其中 `test_session.py` 可用 `DAIMAO_TEST_ALBUM` 指定素材目录。

## 逐项点播与唤醒

要检查任务面板里的每一项，给[面板测试](../tests/test_panel.py)单独设置 `DAIMAO_GTK_PLAYLIST`，指向含清单和完整 PNG 的素材目录。**只在隔离的 Xvfb 上运行**。下面的命令为两个倍率分别创建虚拟屏幕和私有 D-Bus；测试用临时目录保存偏好，不接入助手。

```sh
for scale in 1 2; do
  DAIMAO_XVFB=1 GDK_BACKEND=x11 GDK_SCALE="$scale" \
  DAIMAO_GTK_PLAYLIST="$PWD/blender/local/v0.5" \
    xvfb-run -a -s '-screen 0 2560x1800x24 -nolisten tcp' dbus-run-session -- \
    python3 -B -m unittest discover -s tests -p test_panel.py -k PlaylistTest -v || exit 1
done
```

画布宽 280 逻辑像素。测试按中文名查找并点播，在上一段中途点下一项，用 GTK `after-paint` 核对每次换帧的动作名和帧号。小跑要跑两圈再回头。最后进入打盹，熟睡一圈后把「挥爪」设为常驻，检查完整醒来动作、挥爪一轮以及下一轮首帧。

每个倍率下，V0.5 的 43 项共 6646 帧，约 3 分 42 秒；将路径换成 `v0.4` 可复测 21 项、2046 帧。帧数和平均帧率计到醒来结束，不含额外的常驻挥爪。相同姿势的重复重绘只计一次，漏帧、错序或图像缓存超过 96 MiB 会报错。此项不截图，画面内容和透明区另用上面的拼图检查。

## 280 px 与高清入口

执行 `bin/daimao install desktop` 后，应用菜单「呆猫」的「跟随 Codex（高清大图）」使用完整 PNG 序列，等效于 `bin/daimao run --source codex --size 280`。普通「跟随 Codex」不指定大小。V0.4 到 V0.5 可[更新同一受管菜单](versions.md#选择素材)。

`tests/test_cli.py` 检查菜单参数和旧入口卸载；`tests/test_session.py` 检查已运行的窗口切换到 280 逻辑像素后，实际宽度为 `280 × GDK_SCALE`。正式素材检查在 280、384 px 下对照原帧和低分辨率放大样本，拼图和两轮帧率测量覆盖 240、384 px。

## V0.4 实测

窗口在 GTK 帧时钟的更新阶段解码和换帧，`after-paint` 统计实际画面。帧时钟暂停时，独立的低频检查继续读取任务事件，避免隐藏窗口后积压请求。虚拟屏幕下两种倍率分别通过 15 项桌面和单实例测试，含隐藏、恢复和连续画面检查。

| 倍率 | 宽度 | 首轮待机 | 第二轮待机 | 轮末图像缓存 |
|---|---:|---:|---:|---:|
| 1× | 240 px | 30.16 fps | 30.00 fps | 13.8 MiB |
| 1× | 384 px | 29.96 fps | 29.99 fps | 81.6 MiB |
| 2× | 240 px | 30.19 fps | 30.00 fps | 54.7 MiB |
| 2× | 384 px | 29.71 fps | 30.00 fps | 95.6 MiB |

正式拼图的 36 个场景通过颜色、标签、输入轮廓和交互检查。另在真实 2× 桌面启动高清入口，窗口 560×636、画布 560×560 物理像素，约 3 秒采样为 30.08 fps。采样只覆盖当次播放时段。

## 如何读结果

拼图上半为 1×，下半为 2×，每组 3 行，每行从左到右 6 张。图注标出缩放、逻辑宽度、动作名和实际渲染帧号（从 1 开始）。

| 行 | 宽度 | 检查顺序 |
|---|---:|---|
| 1 | 240 px | 待机、点击、拖动、DSH 处理、执行、需要确认 |
| 2 | 240 px | DSH 恢复执行、明确完成、Codex 处理、执行、可能需要确认、收尾中（结果未知） |
| 3 | 384 px | 待机、侧身回头、DSH 执行、等待回答、拖动、落地 |

第三行检查两处文字先于动作变化的情形：执行信号到达时仍在 `SideLook`，经 `SideOut` 回正再工作；拖动时收到问题返回，文字恢复「正在执行」，松手后经 `DragOut` 落地再工作。

## 通过条件与诊断输出

- 拼图从 X11 根窗口截取，统一缩至 240 px 宽。像素检查在缩小前进行：
  用原帧缩放后的不透明区域核对颜色，用 alpha ≥ 128 的轮廓对比服务端 `ShapeInput`。
  `shape delta` 是不同的物理像素数，须小于身体画布面积的 1%。
  `bottom` 是输入区域底边距窗口顶部的逻辑像素数。待机和等待须在脚底锚点 ±3 px 内
  （240 px 时为 261，384 px 时为 394）。另检查 240 → 320 → 240 和 240 → 384 缩放时锚点不动。
- `xdotool` 实测透明区、文字区、身体点击和拖动。文字居中偏差超过 3 个逻辑像素或
  标签区近黑面积超过 50 平方逻辑像素会在两组检查结束时报错；若指定了拼图路径，会先保存拼图。目检文字是否完整、底色是否
  贴合胶囊、动作是否对应。无合成器的 Xvfb 只能验证 X11 二值裁切。
- 每个缩放在 240 和 384 px 各连续测两轮待机，每轮至少 5 秒。用 GTK `after-paint`
  记录的画面变化次数除以实际秒数，四种组合的每一轮都须保持 `Idle`、达到 **30 ± 1.5 fps**，
  轮末图像缓存不超过 **96 MiB**。这是验收门槛。单核 CPU 占用和每个缩放的进程峰值 RSS
  仅供诊断；RSS 包含截图和比对开销。
- 子进程须正常退出，标准错误中不得出现 `Traceback`、`CRITICAL` 或 `WARNING`。
