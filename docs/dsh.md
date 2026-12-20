# DeepSeek Harness · 窗口内 UI 与原生观察器

先看[安装、启动和撤销](dsh-install.md)。Web 可以单独加载 `dsh-ui` 或 `dsh`，专用 Linux Desktop 入口同时加载两者。两者都只观察，审批和问答仍在 DSH 里处理。

## 窗口内：跟随主视图

`adapters/dsh-ui/client.js` 在 `shell.overlay` 绘制一个不接管鼠标和键盘的画布，欢迎页也能显示。`conversation.composer.dock` 只负责按会话采集状态。画布选择 `useSessions` 中首个 `retainedBy.mainView > 0` 的会话；没有匹配状态时显示空闲。切换会话不受独立桌宠的轮次锁限制。

- `pendingInteraction` 优先，问答与审批共用等待状态。运行中有 `legacy.runningCalls` 时显示执行，否则显示处理。状态取自宿主，可能与套接字事件的先后略有差异。
- 只有先看到运行中的开放轮次，随后看到同一轮关闭，才依据 `completed` 或 `error`、`blocked`、`max-tokens` 短暂显示完成或出错。取消和单纯打开历史记录不会触发完成。
- `canvas[data-daimao]` 表示目标状态，`data-clip` 表示实际播放片段。例如工具开始时目标可先变为 `working`，画面会等 180 毫秒再起步，待机花样也会先播完。窗口内状态直接取自宿主，无需启动独立桌宠或连接其套接字。
- 安装器嵌入[无损 WebP 图集和播放表](dsh-ui.md)（18 段，V0.6 和 V0.5 共 920 帧，V0.4 共 832 帧）。画布按 30 fps 播放，缩放使用 `image-rendering: auto`。启用减少动态效果时显示代表帧；解码失败时不画猫。动作切换见[动作说明](motion.md)。

## 独立桌宠：观察主会话

`adapters/dsh/index.js`（`dsh-plugin-daimao`）是零依赖的 Node ESM 插件。它只在 Linux 上订阅当前进程的 `session/event` 和 `session/disposed`，不读历史会话，不拦截请求、审批或用户问答。

Web 组合的 `sessions` 服务来自 base 层。`daimao-observer` 在根层声明对该服务的依赖。按 DSH `scopeTarget` 的过滤规则，无作用域标签的监听器可接收各会话作用域的事件，仍遵守对象自身的过滤器。插件不设置 `global: true`，跳过 `header.origin === 'subagent'` 或 `delegationDepth > 0` 的子代理。仅有 `parentSession` 的普通分叉仍可单独工作。

## [本机协议 v1](protocol.md) 映射

| DSH 通知 | 呆猫事件 | 规则 |
|---|---|---|
| `turn/start` | `start` | `session.id` 和十进制字符串形式的 `data.turn` 标识一轮 |
| `step/start`、`llm/retry`、`llm/retry-started`、`compaction/start` | `thinking` | 仅限当前轮；重试退避和重新尝试都属于活动，不传 `retryId` |
| `tool/call`、`tool/result` | `question_start`、`question_end` | 调用名严格等于 `ask_user_question`；返回按原调用 ID 分类，不传问题或答案 |
| 其他 `tool/call`、`tool/result` | `tool_start`、`tool_end` | `data.callId` 配对 `data.message.toolCallId`；工具报错也只结束该调用 |
| `approval/asked`、`approval/decided` | `approval_start`、`approval_end` | 按 `data.id` 关联当前打开的轮次；未决审批可能被自动裁决 |
| `turn/end` | `completed` | 仅 `data.reason.kind === 'completed'`，包括零步骤完成 |
| `turn/end` | `error` | `error`、`blocked` 或 `max-tokens`，表示本轮未正常完成 |
| `turn/end` | `interrupted` | 实时 `aborted`，含用户、上级、钩子或销毁导致的取消 |
| `turn/end` | `unknown` | 其余原因，包括恢复补记 `interrupted` 和分叉标记 `forked` |
| `session/disposed` | `session_end` | 仅已观察到事件的主会话，省略 `turn` 并清理状态 |

按 Session 实例记录最后的 `event.seq`，丢弃重复或倒序事件。过滤后序号可以有间隔。销毁通知没有上游事件序号，使用最后观察到的序号加一；该值仅用于本次生命周期，恢复同名会话时可能与首个新事件重合。每轮用一张表记录工具和问答的未决 ID 及分类，另一张表记录审批，忽略重复结束和无法配对的结束。热加载时已经开始的轮次不会补发，插件从下一个 `turn/start` 开始转发。独立压缩、消息、流式正文和空闲状态均不转发。

观察器可转发多个主会话。独立桌宠由 `start` 或 `thinking` 锁定一轮，其他会话不能抢占，切换 DSH 标签页也不会转移锁。当前会话的新轮 `start` 可以替换遗漏结束的旧轮。审批和问答同时存在时先显示「需要确认」，审批全部结束后仍有问答则显示「等待回答」。问答返回后若还有普通工具，恢复「正在执行」，否则显示「处理中」。只收到工具结果不会宣告整轮成功。

## 传输边界

每次回调只提取协议允许的字段并排队，立即返回。每个插件实例按回调顺序逐条异步发送，每条独占一个 Unix 流连接，写完关闭，不读回复。连接前检查目录和套接字的类型、当前 UID 及 `0700` / `0600` 权限。路径过长、权限异常、接收端缺席或连接失败均静默丢弃；不记录日志、不重发。套接字设有超时且不阻止进程退出。发送队列满时丢弃新消息；拥塞或退出时可能丢失终态。

## 离线 Web 集成验收

在仓库根目录运行。需要符合 DSH 版本要求的 Node、Linux 用户命名空间和 Bubblewrap（`bwrap`）。两种入口可任选其一，也可同时指定；未指定的入口会跳过。

```sh
# 已构建的源码树，包含 apps/cli/lib/bin.js
DSH_SOURCE=/path/to/deepseek-harness node --test tests/adapters/dsh-web.test.mjs

# 独立安装，目录下有 @deepseek-ai/dsh/lib/bin.js 及其依赖
DSH_CLI_MODULES=/path/to/cli/node_modules node --test tests/adapters/dsh-web.test.mjs
```

测试在 `TMPDIR` 下创建临时目录。Bubblewrap 只读挂载运行时和指定的程序目录，隔离主目录、网络、进程及 Web profile。不会继承用户凭据、打开浏览器或连接现有 Web 服务。隔离不可用时测试失败。Web 子进程绑定隔离网络内的 `127.0.0.1` 随机端口，未认证的 HTTP 请求应返回 `401`。

临时 profile 加载官方 base、Web，分别验证插件包的 `dsh.bundle.patch` 和安装器生成的额外 `--patch` 两种入口。独立测试插件在 Loader 就绪后驱动两个场景：

1. 在新建的 SessionStore 会话中追加合成事件，接收 `start → thinking → approval_start → approval_end → completed → session_end`。不同版本可能在宣布会话时追加事件，验收从上游实际序号开始比对。
2. 真实 AgentLoop 接收一条测试消息，测试插件在首个 `agent/pre-step` 拒绝进入步骤。确认没有 `step/start`，终态为 `blocked`，接收 `start → error`。

测试通过独立 Unix 套接字检查消息的顺序、字段和序号，最后关闭测试子进程并删除临时目录。它不覆盖浏览器登录、真实审批弹窗、模型请求或桌宠渲染。

## 真实宿主 GUI 冒烟范围

**V0.5 Web 联测**：正式目录启用全部 Node 选测，20 项通过，无跳过。其中 6 项覆盖 `0.2.1-rc.5` 源码构建、`0.2.2-rc.5` 安装包和安装包的自定义模型入口，每个入口各跑工具问答和四轮恢复。再加入 GTK 重跑这 6 项，两个窗口都按预期换姿，每个场景结束时都回到待机。

**V0.5 Linux Desktop**：`0.3.0-alpha.1` 的 Host 和 Electron GUI 两项均通过。从两个临时应用菜单启动客户端和独立桌宠，复测了工具问答、偏好保存与重装。另在 Electron 里复测同样的四轮恢复顺序。见[双窗口实测](dsh-desktop.md#v05-双窗口实测)。

**V0.4 历史记录**：同样三个 Web 入口，启用浏览器和官方宿主的 Node 测试共 17 项通过，无跳过。Linux Desktop `0.3.0-alpha.1` 的 Host 和 Electron GUI 两项通过。另从临时应用菜单检查了沙箱、插件加载、模型流式响应、偏好落盘、重启、卸载重装和数据保留。检查使用私有临时配置；公开仓库不含服务凭据或会话内容。

测试用本地模拟提供方驱动真实宿主：提交消息、执行测试工具、弹出 `ask_user_question`、在宿主中选择并提交、恢复处理、完成后回到空闲，并检查仍可输入草稿。这里的恢复指提交答案后继续同一轮。审批配对另有事件测试，不能据此推断所有版本的审批弹窗都已验证。

- `tests/adapters/dsh-client.test.mjs`：Web 使用上面的源码或 CLI 入口，另需 `DAIMAO_UI_MODULES`（含 Playwright 的 `node_modules`）和 `DAIMAO_UI_CHROMIUM`（Chromium 可执行文件）。还覆盖安装包的自定义模型配置。
- `tests/adapters/test_dsh_desktop_host.py`：通过 `DAIMAO_DSH_DESKTOP_ROOT` 指向准备好的 Linux 构建，`DAIMAO_DSH_DESKTOP_GUI=1` 启用 Electron 场景，同时核对观察器输出的会话、轮次、事件和序号。
- `tests/adapters/dsh.test.mjs`、`tests/desktop/test_state.py` 覆盖问答分类、审批、并发、乱序和会话恢复；`tests/adapters/test_dsh.py`、`tests/adapters/test_dsh_entry.py` 覆盖安装撤销和偏好保护。未提供可选宿主环境时，跳过的测试不计入验收。

### 出错和中断后再发起一轮

[Web 客户端测试](../tests/adapters/dsh-client.test.mjs)对每个入口分别运行工具问答和四轮恢复两个场景，各用一个全新的临时配置。按下节设置好环境变量后，可用 `node --test --test-name-pattern=recovers tests/adapters/dsh-client.test.mjs` 单独运行恢复场景。省略 `DAIMAO_DSH_GTK_ALBUM` 时只核对 Web。

恢复场景在同一会话连续提交四次。每轮先看到托腮，结束后等到待机才提交下一轮。两个场景都在动作检查点读取画布，要求超过 1000 个完全不透明的像素，防止空画布只凭标签通过。恢复场景还记录期间出现过的结果状态和动作，防止把「误报成功后又回到待机」当作中断通过。

| 轮次 | 操作 | Web 画布 | 独立桌宠（可选） |
|---|---|---|---|
| 1 | 本地模型服务返回 HTTP 400 | `Error` | 本轮出错，`Error` |
| 2 | 新请求正常回复 | `Done` | 本轮已完成，击掌 `Clear` |
| 3 | 请求尚未返回时点击宿主的停止按钮 | 无成功或出错动作 | 已中断，无成功或出错动作 |
| 4 | 再发新请求并正常回复 | `Done` | 本轮已完成，合照 `Photo` |

独立桌宠按接纳的[轮次序号](reactions.md#执行与收势)轮换庆祝动作。出错和中断也占序号。结束后检查输入框仍能接受草稿；测试不会发送这份草稿。

### 同一轮同时看 Web 和独立桌宠

在 Web 客户端测试上加 `DAIMAO_DSH_GTK_ALBUM`，指向同一版的完整 PNG、清单与 `dsh-ui/animation.webp`。还需[桌宠依赖](desktop.md#运行独立桌宠)、`xvfb-run`、`xauth` 和 `dbus-run-session`。例如：

```sh
DSH_CLI_MODULES=/path/to/cli/node_modules \
DAIMAO_UI_MODULES=/path/to/web/node_modules \
DAIMAO_UI_CHROMIUM=/path/to/chrome \
DAIMAO_DSH_GTK_ALBUM=/path/to/v0.6 \
  node --test tests/adapters/dsh-client.test.mjs
```

Web 客户端加载窗口内 UI 和观察器。测试在同一个临时运行目录启动[独立桌宠](../tests/adapters/dsh_companion.py)，使用私有 Xvfb 和 D-Bus。独立桌宠的任务信号全部来自观察器。工具问答场景只在网页输入和回答，每一步都等两个窗口分别出现对应动作：

`待机 → 处理 → 踏步 → 变奏 → 等待回答 → 恢复处理 → 完成 → 待机`。

Web 检查可见画布及当前动作；GTK 从 `after-paint` 记录轮次、动作和标签，区分「等待回答」与「需要确认」。第二次处理必须出现在回答之后。两个窗口有各自的刷新时钟，测试不要求逐帧同步。若缺少指定的素材或 GTK 依赖，已启用的这项检查会报错；只测 Web 时省略 `DAIMAO_DSH_GTK_ALBUM`。

两种场景都用本地测试服务提供回复，每个场景只有一个主会话。双窗口联测无法判断个人模型的连通性。多会话竞争另见[事件测试](../tests/desktop/test_state.py)。
