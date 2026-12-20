# 给第三方 Harness 接入呆猫

先确定要在哪个窗口显示。独立桌宠接收本机事件；嵌入宿主的 UI 直接读取主视图状态。两条路径可独立使用。接入前先用合成事件确认你的宿主能提供哪些信号。

## 十秒钟跑通接收端

Linux、Python 3.10+，在仓库根目录执行：

```sh
python3 -IB scripts/adapter-demo codex
python3 -IB scripts/adapter-demo dsh
python3 -B -m unittest discover -s tests/adapters -p test_adapter_demo.py
```

每次在 `/tmp` 下新建私有临时目录，在演示进程内设置绝对 `XDG_RUNTIME_DIR`，只连接自己创建的 `daimao/events.sock`，退出时清理。忽略外部 `TMPDIR` 和已有桌宠的运行目录。演示只读公开动作清单，使用模拟时钟，不启动 GTK、Codex、DSH 或模型，不需账号、素材和安装步骤。它从 **v1 合成报文** 开始，经过真实 `Listener → Tracker → Director`；宿主回调到报文的映射由下文的适配器测试覆盖。

每行输出一个 JSON 对象。`session` 是这次发包方；`serial` 是当前驱动动作的轮次编号。`state` 和 `label` 是该阶段末尾的状态和提示，`clips` 依次列出这段时间实际调度的动作。读输出时注意：

| 步骤 | 应观察到什么 |
| --- | --- |
| `bound → first` | 绑定后 `connected=false`。A 的孤立 `tool_end` 让它变为 `true`，仍为 `idle`、`serial=0`。v1 没有握手包或 ACK，这只说明接收端见过合法的当前来源报文，无法证明宿主仍在线。 |
| `owner → contender` | A 的 `start` 开轮。B 的 `start` 到达后，Codex 显示两个会话，DSH 仍只接纳 A。 |
| `short → returned → long → settle` | A 的两次工具调用都立即显示 `working`。100 毫秒的短调用不迈步，持续 2 秒的调用经过约 180 毫秒门槛和转场后进入 `Working`。工具返回，状态恢复 `thinking`，身体还可能在收势。 |
| `end → takeover` | DSH 的 `completed` 释放锁，播放 `Done`，随后 B 的 `thinking` 开轮。Codex 的 A 收尾时，B 已在处理，继续托腮，无需等待 B 的下一个事件。 |

## 把宿主差异留在适配器

Python 适配器集中在 [`daimao/adapters/`](../daimao/adapters/)，新代码可用 `from daimao.adapters import codex, dsh`。原有的 `daimao.codex`、`daimao.dsh`、`daimao.dsh_desktop`、`daimao.dsh_sheet` 和 `daimao.pet` 公开导入仍可用。仓库根目录的 [`adapters/`](../adapters/) 存放 DSH 加载的 JavaScript 插件和 Cordis 补丁。

- **Codex**：[登记与撤销](../daimao/adapters/codex.py)沿用 `python3 -I /绝对路径/daimao/codex.py --daimao-codex-v1`。这个[固定入口](../daimao/codex.py)按自身位置加载观察器，保留隔离模式的模块搜索路径。[终端和 Mini 图集](../daimao/adapters/pet.py)独立安装。
- **DSH**：[插件管理和 Web 启动](../daimao/adapters/dsh.py)与 [Desktop 专用配置和启动](../daimao/adapters/dsh_desktop.py)共用插件安装记录。插件版本变化时，先撤销旧版再安装新版，详见[安装说明](dsh-install.md)。

1. **只观察主会话。** [Codex Hook](../daimao/adapters/codex_hook.py) 的 `_observe` 从 stdin 收到完整输入，过滤 `agent_id`，按 `EVENTS` 映射。[DSH Observer](../adapters/dsh/index.js) 的 `apply` 监听 `session/event` 和 `session/disposed`，过滤子代理和委派会话，在内存中关联当前轮、调用和审批。看不到可靠轮次时丢弃，不猜测前台窗口。
2. **强制最小化。** 用白名单新建报文，禁止透传原对象或仅删几个敏感字段。只允许来源、事件类别、不含正文的会话和轮次标识、配对所需的 `id`，以及 DSH 的 `seq`。标识若包含路径、用户名、问题或命令，应在宿主侧换成不透明关联值；无法可靠关联就不发。不得把提示、回复、工具名或参数、结果、审批内容、文件名、目录、错误正文或密钥塞入 ID、队列、日志或异常输出。接收端会拒绝多余字段，但无法识别合法字符串里藏的正文。
3. **按证据映射。** Codex `PermissionRequest` 是弱提示，`Stop` 不能推断成功。DSH `ask_user_question` 只按工具名分类，返回按调用 ID 配对；审批独立配对，优先于问答。只有明确的整轮结果才发成功或失败；DSH `turn/end` 的 `aborted` 映射中断，未知原因映射 `unknown`。工具返回、审批结束和静默超时都不能证明成功。
4. **单向尽力投递。** 遵守[协议 v1](protocol.md)的字段、权限、序号和长度约束。每连接一条 UTF-8 JSON 加 LF，含 LF 最多 4096 字节，写完关闭，接收端等 EOF。限制时间和队列，不可用时静默放弃，不阻塞宿主决策。相同 UID 的其他程序也能发包；不得据此批准、执行、回复或自动信任任何插件。审批始终留在宿主里。

**独立桌宠**：`standalone` 关闭监听。`codex`、`dsh` 二选一，同一用户的多个实例共用入口。DSH 一次只跟随一个 `(session, turn)`，Codex 由 [CodexSessions](../daimao/state.py) 为每个会话单独维护一个 [Tracker](../daimao/turn.py)，再按优先级汇总。切换来源会丢弃待收连接、重置跟踪和待播动作。动作门槛与收势交给 [Director](../daimao/motion.py)，适配器无需发送动作名。详见[动作响应](reactions.md)。

**DSH 窗口内 UI**：[dsh-ui](../adapters/dsh-ui/) 与 Observer 分开安装。`package.json` 声明 Web 客户端，服务端 `index.js` 的 `apply` 为空。`client.js` 通过 `conversation.composer.dock` 观察主视图，在 `shell.overlay` 绘图。只取运行标志、活动调用数量、待交互标志和末轮编号、开闭及结束类别；不得读取正文或外传宿主数据。只为观察到的开放轮次展示对应结果，切换视图不重播历史。它不发 v1 消息，也不受桌宠绑定影响。安装时由 `daimao/adapters/dsh.py` 填入 [dsh_sheet](../daimao/adapters/dsh_sheet.py) 校验的本地图集和生成的转场表。见 [UI 边界](dsh-ui.md)。Codex 自带的 [Mini](codex-desktop.md) 和 [终端伙伴](pet.md) 也由宿主控制。

## 注册一个新来源的改动清单

当前使用显式白名单。未知 `source` 会被丢弃；不要借用 `codex` 或 `dsh`，也不要按消息提供的路径加载代码。

| 位置 | 需要决定或修改的内容 |
| --- | --- |
| 宿主侧新适配器与测试 | 先列出可信的开轮、配对、等待和终态信号，确定 ID 生命周期与顺序保证。用合成回调断言完整输出白名单、子代理过滤、重复与丢包、接收端缺席时宿主仍正常。 |
| `daimao/turn.py` | 扩展 `_EVENTS`、`Tracker.bind`，检查 `valid_event` 和 `Tracker.feed` 的来源分支。DSH 的 `seq` 约束、补缺和销毁通知有专门语义，不能直接套在无序号的宿主上。能复用现有状态时保持 `View` 和动作层不变。 |
| `daimao/state.py` | 在 `tracker_for` 选择单轮跟踪或会话汇总，明确同一来源下多个会话怎样交接。 |
| `daimao/listener.py` | `_decode` 复用 `valid_event`。保留重复键拒绝、同 UID 和帧边界检查。 |
| `daimao/__main__.py`、`daimao/desktop.py`、`daimao/launcher.py` | 分别检查 `run --source` 的 `choices`、`SOURCES` 与 `Companion.bind`、桌面快捷操作。[任务面板](preferences.md)的来源列表使用 `SOURCES`，重启时不会擅自恢复绑定。若提供安装功能，另接 `install/status/uninstall` 的目标和分派；显式选择、可撤销、保留用户改动，信任由用户手动确认。 |
| 协议、演示与验收 | 更新 [协议表](protocol.md)、使用说明、`scripts/adapter-demo` 的来源选项和场景。补 `test_listener.py`、`test_state.py`、`test_motion.py`、`test_cli.py` 及相关桌面测试，尤其验证跨来源拒收、换绑清理和错误结果不会庆祝。 |

快速检查现有发送端（Node.js 22+；清空选测变量，避免进入真实宿主测试）：

```sh
env -i PATH="$PATH" LANG=C.UTF-8 python3 -B -m unittest discover -s tests/adapters -p test_codex.py
env -i PATH="$PATH" LANG=C.UTF-8 python3 -B -m unittest discover -s tests/adapters -p test_adapter_layout.py
env -i PATH="$PATH" LANG=C.UTF-8 node --test tests/adapters/dsh.test.mjs tests/adapters/dsh-ui.test.mjs
```

安装边界和选测环境见 [Codex Hooks](codex.md)、[DSH Observer](dsh.md) 和[测试说明](testing.md)。
