# DSH 呆猫 UI（可选）

安装器将 `adapters/dsh-ui/` 复制到本地包 `dsh-plugin-daimao-ui`，在副本的 `client.js` 中填入 Base64 图集和 JSON 转场表。`daimao.dsh_sheet.timeline()` 使用与 GTK 共用的 `next_pose` 生成转场表。插件运行时无需访问外部 URL 或启动 GTK。

从本地 V0.4 的 768×768 RGBA 帧重新导出：

```sh
DAIMAO_ASSETS="$PWD/blender/local/v0.4" python3 -m daimao.dsh_sheet
```

输出 `blender/local/v0.4/dsh-ui/animation.webp`。以左上角 `(80, 15)` 为起点固定裁取 608×741，缩至每格 128×156。**18 段共 832 帧**，按行排满 32 列 × 26 行的单张无损透明 WebP。4096×4056 的 RGBA 像素约占 63.4 MiB，另有解码和浏览器开销。安装器限制文件大小为 16 MiB，检查单张 RGBA 图集的尺寸及每格透明度、边界。重新导出后按[安装说明](dsh-install.md)卸载再安装对应入口。不要将角色文件或生成包提交到 Git。

最后 56 格为正面举狗尾巴草的 `FoxtailIdle`，每次完整播放一遍。150 帧长版 `Foxtail` 仅供原生桌宠、播放器和小剧场点播，不收入 DSH 图集。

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
- 新工具执行先等 180 毫秒再起步。持续工作时按 Working、Working、Groove 循环，每段 32 帧。退出时等到第 16 或 32 帧落脚；Working 半步接 WorkLand，其余接 WorkOut。
- 连续空闲时，每播完 5–9 轮 Idle（约 25–45 秒）插入一次侧耳听、揉眼睛、躲猫猫或正面举狗尾巴草。四种动作等权随机轮换，每组各播一次，组间也避免紧邻重复。任务到来时状态先更新，当前花样播完再接新动作，后台暂停期间不排队。
- 完成或失败的状态提示持续 2.5 秒。同一会话同一轮里，若花样尚未播完，提示到期后仍可接上一次结果动作。

## 离线验证

以下测试以本地 React 18、模拟插槽和合成状态驱动真实 Chromium，独立于 DSH 宿主安装验收。`DAIMAO_UI_MODULES` 指向含 `react`、`react-dom` 和 `playwright` 的绝对 `node_modules` 路径。可设置 `DAIMAO_UI_CHROMIUM` 为 Chromium 可执行文件绝对路径。

```sh
work=$(mktemp -d /tmp/opencode/daimao-ui.XXXXXX)
HOME="$work" TMPDIR="$work" DAIMAO_UI_MODULES=/path/to/node_modules \
  DAIMAO_UI_CHROMIUM=/path/to/chrome xvfb-run -a node --test tests/dsh-ui.test.mjs
```

未设置 `DAIMAO_UI_MODULES` 时仅测试包和插槽注册。浏览器测试默认读取本地 V0.4 图集，可用 `DAIMAO_ASSETS` 指向隔离素材目录。测试在父层设置 `pixelated` 后检查画布计算样式仍为 `auto`，要求待机每秒可见变化次数大于 26 且不超过 32。另检查动作衔接、输入焦点、点击穿透、跨会话隔离、卸载及延迟解码后的释放，并用逐帧推进检查长时间待机和结果动作。

V0.4 正式图集为 **9,642,388 字节**。Chromium 实测待机每秒 29.56 次变化，连续采样 434 帧约 29.64 fps，帧间隔 p95 为 36.9 毫秒，最大 115.1 毫秒。短版摇草逐帧检查两轮共 112 帧。另在 124 CSS 像素宽、设备倍率 1、1.5、2、2.5 下检查缩放，角色可见区未出现整行或整列连续重复。实际帧间隔受宿主负载和后台节流影响。
