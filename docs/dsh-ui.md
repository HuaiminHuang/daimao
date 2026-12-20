# DSH 呆猫 UI（可选）

安装器将 `adapters/dsh-ui/` 复制到本地包 `dsh-plugin-daimao-ui`，在副本的 `client.js` 中填入 Base64 图集和 JSON 转场表。`daimao.dsh_sheet.timeline()` 使用与 GTK 共用的 `next_pose` 生成转场表。插件运行时无需访问外部 URL 或启动 GTK。

从本地 V0.6、V0.5 或 V0.4 的清单及 768×768 RGBA 帧重新导出：

```sh
DAIMAO_ASSETS="$PWD/blender/local/v0.6" python3 -m daimao.dsh_sheet
```

输出到素材根目录的 `dsh-ui/animation.webp`。三版均按 30 fps 保留 18 段的全部帧。每帧以左上角 `(80, 15)` 为起点，取 608×741 固定画幅，缩至每格 128×156，按行写入 32 列的单张无损透明 WebP。角色触及画幅边界时导出会报错。

| 版本 | 图集尺寸 | 有效帧 | 最后一段 `FoxtailIdle` | RGBA 像素内存（另有解码和浏览器开销） |
| --- | --- | --- | --- | --- |
| V0.6 / V0.5 | 4096×4524 | 920（末行留 8 个全透明空格） | 144 帧，4.8 秒 | 约 70.7 MiB |
| V0.4 | 4096×4056 | 832 | 56 帧，约 1.87 秒 | 约 63.4 MiB |

`FoxtailIdle` 从第 777 格起完整播放一遍。长版 `Foxtail`（V0.6 和 V0.5 为 300 帧，V0.4 为 150 帧）不收入 DSH 图集。

导出和安装均限制文件大小为 16 MiB，并检查尺寸、每格透明度及边界。安装 `dsh-ui` 时只需图集，安装器按图集尺寸选取对应转场表。若同时存在 `manifest.json`，它必须是与图集布局一致的普通文件，不能使用符号链接。V0.5 与 V0.6 共用布局；没有清单时按 V0.5 布局播放，无法从尺寸推断制作版本。请勿自行缩放或补行。重新导出后按[安装说明](dsh-install.md)卸载再安装对应入口。不要将角色文件或生成包提交到 Git。

## 显示及状态

Web 和 Desktop 共用 `web` Client。`shell.overlay` 在右下角常驻一张画布，宽度随窗口在 64–124 CSS 像素之间调整，欢迎页也可见。画布不接收鼠标事件，不进入 Tab 序列。`conversation.composer.dock` 只观察会话，不占输入区空间。切换会话复用画布；卸载时取消动画并释放位图。图集通过 Blob 和 `createImageBitmap` 在内存中解码，失败时不显示画布。

画布显式设置 `image-rendering: auto`，避免缩放时继承宿主的 `pixelated`。`canvas[data-daimao]` 表示主视图会话的目标状态；`data-clip` 和 `data-frame` 表示实际播放的动作和帧号（从 1 开始）。转场期间两者可能不同。

| 值 | 触发条件 | Blender 动作 |
| --- | --- | --- |
| `idle` | 空闲、取消、无明确结果，或缺少状态钩子 | Idle、Listen、Rub、Peekaboo、FoxtailIdle |
| `thinking` | `useSession` 报告运行中，未观察到工具执行 | Thinking |
| `working` | 运行中且 `useChat` 的 `legacy.runningCalls.length` 非零 | Working、Groove |
| `waiting` | `useSessionStatus` 中本会话有 `pendingInteraction`，优先于工作 | Waiting |
| `done` | 已观察到运行中的开放轮次，随后同一轮 `turn/end` 原因为 `completed` | Done |
| `error` | 同上，原因为 `error`、`blocked` 或 `max-tokens` | Error（垂耳歪头抬眼） |

`thinking` 不区分推理和回复生成。插件只取时间线末轮编号、开闭状态和结束原因类别，不读取文本、工具参数或审批内容。历史完成记录不触发庆祝。

- 正常播放为 30 fps，每次整格覆盖透明像素，不交叉淡化。页面恢复时一次只走一帧。启用“减少动态效果”时，每种状态只显示一张代表帧。
- 新工具执行先等 180 毫秒再起步。持续工作时按 Working、Working、Groove 循环，每段 32 帧。退出时等到第 16 或 32 帧落脚；Working 半步接 WorkLand，其余接 WorkOut。落脚前已恢复执行就继续原来的圈数。内嵌版与独立桌宠共用这套节奏，各自跟随自己的会话和播放时钟。
- 连续空闲时，每播完 5–9 轮 Idle（约 25–45 秒）插入一次侧耳听、揉眼睛、躲猫猫或正面举狗尾巴草。四种动作等权随机轮换，每组各播一次，组间也避免紧邻重复。任务到来时状态先更新，当前花样播完再接新动作，后台暂停期间不排队。
- 完成或失败的状态提示持续 2.5 秒。同一会话同一轮里，若花样尚未播完，提示到期后仍可接上一次结果动作。

## 离线验证

以下测试以本地 React 18、模拟插槽和合成状态驱动真实 Chromium，独立于 DSH 宿主安装验收。`DAIMAO_UI_MODULES` 指向含 `react`、`react-dom` 和 `playwright` 的绝对 `node_modules` 路径。可设置 `DAIMAO_UI_CHROMIUM` 为 Chromium 可执行文件绝对路径。

```sh
work=$(mktemp -d)
HOME="$work" TMPDIR="$work" DAIMAO_UI_MODULES=/path/to/node_modules \
  DAIMAO_UI_CHROMIUM=/path/to/chrome xvfb-run -a node --test tests/adapters/dsh-ui.test.mjs
```

未设置 `DAIMAO_UI_MODULES` 时仅测试包和插槽注册。浏览器测试默认读取本地 V0.6 图集，可用 `DAIMAO_ASSETS` 指向隔离素材目录。测试在父层设置 `pixelated` 后检查画布计算样式仍为 `auto`，要求待机每秒可见变化次数大于 26 且不超过 32。另检查输入焦点、点击穿透、跨会话隔离、卸载及延迟解码后的释放。

[画布测试](../tests/adapters/dsh-ui.test.mjs)分两步看落脚和衔接：

1. **按实际时钟播放**。连续执行到第二次 `Groove`，提交等待状态。第 16 帧落脚后应完整播放 `WorkOut`，再转入抱爪。
2. **逐帧推进**。检查长时间待机和结果动作，再从 `Working` 第 6 帧切到等待。应走完第 7–16 帧，接 `WorkLand` 全部 8 帧。抱爪结束后检查完整的出错动作和返回待机。

两步合计覆盖整张图集的有效格。每格至少一次将画布实际像素与单独裁出的参考格比对，要求 Alpha 相同、预乘后的颜色相同。日志中的 `920 cells`（V0.4 为 `832 cells`）表示覆盖的格数，帧率只统计按实际时钟播放的部分。

### V0.5 实测

正式图集为 **11,032,520 字节**。逐格对照 768×768 原帧的固定取景和缩放结果，920 格的透明度和预乘颜色全部匹配，每段内部没有重复格。最小透明边距是 1 像素，出现在 `Done` 第 29 帧。末行 8 个空格全透明。

- **换姿与收势**：正式目录复测使用 Chrome 156.0.8078.47，待机每秒可见 29.76 次变化。按实际时钟连续记录 434 帧，平均 29.98 fps，帧间隔 p95 为 34.0 毫秒，最大 45.2 毫秒。加上逐帧推进，画布像素覆盖全部 920 格。故意跳过 `WorkLand` 首帧后，测试会在 `Working` 第 16 帧后报错。
- **缩放**：开启「减少动态效果」，每个状态取一张代表帧，分别检查 64、90、124 CSS 像素宽和 1、1.5、2、2.5 倍屏幕。72 张实拍中，可见区域内都没有与相邻行或列完全相同的整行或整列。按缩放比例折算后，Alpha 总量与图格相比最多相差 0.29%。这项检查使用本地 React 插槽，真实客户端联测见 [DSH Web 与独立桌宠](dsh.md#同一轮同时看-web-和独立桌宠)。

### V0.4 历史实测

V0.4 正式图集为 **9,642,388 字节**。Chromium 实测待机每秒 29.56 次变化，连续采样 434 帧约 29.64 fps，帧间隔 p95 为 36.9 毫秒，最大 115.1 毫秒。短版摇草逐帧检查两轮共 112 帧。另在 124 CSS 像素宽、设备倍率 1、1.5、2、2.5 下检查缩放，角色可见区未出现整行或整列连续重复。实际帧间隔受宿主负载和后台节流影响。
