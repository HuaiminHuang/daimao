# 用 Codex Hooks 驱动呆猫

用 Codex 事件驱动独立的 GTK 桌宠（Linux、Python 3.10+）。只想在 [终端 `/pets`](pet.md) 或 [桌面版 Mini](codex-desktop.md) 显示「我呆呆的猫 V0.6」时，分别安装 `pet`（V1）或 `mini`（V3），无需信任 Hook。两种内置伙伴都用 192×208 的格子，动作和播放节奏由客户端控制。

Codex 在事件发生时启动短命令，把 JSON 写入标准输入。呆猫只观察，不提供审批决定、追加上下文或修改会话。个人环境需要本人在 `/hooks` 中检查并决定是否信任。

## 高清播放与版本切换

独立窗口需要 X11 或 XWayland、GTK 3、PyGObject、Cairo 及其 Python 和 GI 绑定、Pillow 和中文字体。素材根目录须有 `manifest.json` 和从 `frames/动作名/0001.png` 起的完整 768×768 RGBA 序列。V0.6 为 65 段、7348 帧，V0.5 为 65 段、7286 帧，V0.4 为 43 段、2686 帧，均为 30 fps。仅有 Codex WebP 或 `--codex` 采样帧无法启动桌宠。

先在仓库根目录检查素材并试播，无需安装 Hooks：

```sh
export DAIMAO_ASSETS="/绝对路径/到/v0.6"
bin/daimao check --full
bin/daimao run --source standalone --size 280
```

`--size` 是逻辑画布宽度，可选 140、180、240、280、320、384。2× 屏幕上，280 从原帧平滑缩至 560 像素，384 对应原宽 768 像素。用右键或 `bin/daimao run --settings` 打开[任务面板](preferences.md)，点播当前素材支持的动作。大小和外观设置仅作用于独立窗口。

**升级或回退**：先退出已有桌宠，把上面的路径改为目标版本目录，重新检查并启动。也可在 `check`、`run` 后显式指定 `--assets "/绝对路径/到/v0.4"`。已安装应用菜单时，可用 `bin/daimao install desktop --assets "/绝对路径/到/v0.4"` 切回同一父目录下的旧素材，限制见[版本说明](versions.md#选择素材)。仅切换素材无需重装 Hooks，也不会更换终端或 Mini 图集。

## 安装和信任

1. 在准备长期保留、只有可信人员能修改的仓库目录下，检查 [Hook 入口](../daimao/codex.py)和它加载的[事件观察器](../daimao/adapters/codex_hook.py)，执行：

   ```sh
   python3 -m daimao install codex
   python3 -m daimao status codex
   ```

   `已登记` 只表示当前仓库的 11 个处理器都在配置中，不能确认 Codex 已加载、启用或信任它们。`未登记` 也可能是部分缺失。

2. 用同一个 `CODEX_HOME` 重新启动 Codex，打开 `/hooks`。逐项核对来源为自己的 `hooks.json`，命令形如 `python3 -I /绝对路径/daimao/codex.py --daimao-codex-v1`。只手动信任已检查的条目。安装程序不会写入信任记录或绕过检查。脚本会收到可能含敏感信息的完整输入；信任前请确认 `PATH` 中的 `python3` 和脚本路径可靠，更新代码后也要重新检查。

3. 确保 Codex 和桌宠使用同一用户、同一 `XDG_RUNTIME_DIR`。在上面设置过 `DAIMAO_ASSETS` 的终端中运行：

   ```sh
   bin/daimao run --source codex --size 280
   ```

   已安装应用菜单时可选「呆猫 → 跟随 Codex（高清大图）」。已有窗口时，也可右键选「任务来源 → Codex」。只接收切换后的新事件。没有反应时，先由本人在 `/hooks` 检查是否加载、启用且已信任，再检查两边的环境变量。

## 切换和移除

右键选「任务来源 → 独立陪伴」或执行 `python3 -m daimao run --source standalone` 可关闭监听。同一桌面会话再次运行 `run` 时，省略 `--source` 会保留当前来源；更换素材目录前请先退出桌宠。

切换来源或退出桌宠后，Codex 仍可调用已信任的脚本。要移除处理器，请用安装时的仓库和 `CODEX_HOME` 执行以下命令，再重启 Codex 并在 `/hooks` 核对：

```sh
python3 -m daimao uninstall codex
```

安装和卸载只合并 `$CODEX_HOME/hooks.json`（默认 `~/.codex/hooks.json`），重复执行不会重复登记。写入时使用同目录临时文件原子替换，权限为 `0600`，JSON 排版可能改变。请避免同时用其他编辑器修改。路径含符号链接、JSON 损坏、键重复或目标事件的基本结构异常时停止操作。卸载保留第三方配置，可能留下空的 `hooks` 对象。

**移动或删除仓库前先卸载。** 卸载按当前脚本绝对路径和完整处理器配置匹配。已经移动仓库或手改过条目时，请核对旧路径并手动清理残留项，再重启 Codex。

## 信号和限制

独立桌宠分别跟踪不同会话的工具、请求、确认提示和收尾。在[任务面板](preferences.md#查看和打开-codex-会话)查看每个会话的最新状态，或点击带 ↗ 的收尾提示打开对应聊天。切换聊天标签页不会改变汇总规则。

**标题和预览**由任务面板单独读取，默认关闭。启用后，仅在会话页可见时后台只读查询 `$CODEX_HOME/state_数字.sqlite`（默认目录 `~/.codex`）中版本号最高的索引。只查询本次绑定已接收的标准 UUID，在 `threads` 表中优先取 `name`，缺少时取 `title`，用 `preview` 显示开头。新会话出现时刷新，会话页保持打开时约每 5 秒重查一次。索引属于 Codex 内部实现，版本不同、数据库繁忙或两端 `CODEX_HOME` 不同都可能只显示编号。关闭预览、离开会话页、隐藏面板或切换来源后停止查询并清除预览。

在[设置页](preferences.md#设置-codex-状态与动作)可修改每种状态的提示和动作。预览用合成事件运行独立的会话跟踪和播放，不连接 Codex，也不改变实际绑定。

按[本机事件协议](protocol.md)发送事件类别、来源、会话和轮次标识，工具和可配对的模型请求另带 `id`。命令不读会话文件，不落日志，不发送正文、工具参数、结果、错误原文或工作目录。没有监听端、输入异常或超时会静默丢弃，正常退出码为 0。

| Codex 事件 | 呆猫事件 | 含义 |
| --- | --- | --- |
| `UserPromptSubmit` | `start` | 提交尝试，后续仍可能被拦截 |
| `PreModelRequest`、`PreCompact` | `thinking` | 发起请求、重试或压缩；同轮可以继续 |
| `PostModelRequest` 报告可配对的采样请求 `failed` | `step_failed` | 短暂提示「本次请求失败」，同轮重试可恢复处理 |
| 其余 `PostModelRequest`、`PostCompact` | `step_end` | 单次请求或压缩结束，只刷新活动轮次的静默计时 |
| `PreToolUse`、`PostToolUse` | `tool_start`、`tool_end` | 按 `tool_use_id` 配对；部分工具无回调，结束也可能是非零退出 |
| `PermissionRequest` | `permission` | 可能需要确认，也可能自动裁决；无对应裁决事件 |
| `Stop` | `stopping` | 准备收尾，仍可能续跑 |
| `Interrupt` | `interrupted` | 用户打断主线程活动轮次 |
| `SessionEnd` | `session_end` | 会话被回收，可能晚于切换窗口 |

忽略带 `agent_id` 的子代理事件。只有 `SessionEnd` 可以没有 `turn_id`；其他事件缺轮次时直接忽略，不推测最近轮次。没有可靠的整轮完成、失败或进度百分比信号。

**为什么收尾后有时又显示处理中？** 桌面端可在 `turn/completed` 后发起 `thread/sample`。用内置 Codex 0.177.3 和 CLI 0.177.4 的 App Server 离线复测时，临时会话也会发出 `UserPromptSubmit`、`PreModelRequest`，随后可能直接发 `SessionEnd`。旧版会把它计为第二轮，关闭时显示「状态未知」。

现在默认跳过明确带 `transcript_path: null` 的临时会话。只判断字段是否为 `null`，不打开、记录或转发路径；省略该字段的宿主仍按原规则处理。这个信号也覆盖主动开的临时会话。如果需要跟随它们，可仅为对应的 Codex 进程设置 `DAIMAO_CODEX_EPHEMERAL=1`。对桌面端启用此选项也会重新接收后台采样。

`kind=sampling` 时，用 Codex 给出的 `attempt_number:request_id` 配对同一次模型请求。仅传关联标识，不传服务商的 `response_id`、模型名、用量或错误详情。标识缺失或过长时退回普通的 `thinking` 和 `step_end`。单次请求的 `cancelled` 也不会代替 `Interrupt`。

除同步的 `SessionEnd` 外都登记为异步命令，可能排队、乱序或随会话结束被取消。例如先收到 `Stop`，再收到 `PostModelRequest`，呆猫仍会在收尾后回到待机；同轮的新请求可以再次启动处理。更新代码后请重启独立窗口，让发送端和接收端都识别新事件。已有的 11 项登记命令保持不变。

每条命令配置 1 秒超时；脚本观察阶段另设 400 毫秒上限，套接字操作超时 50 毫秒。超过 4 MiB 的输入会丢弃。只做即时提示，无重放或补发。

## V0.5 隔离联测

分别在两个原生程序的临时配置里运行[宿主测试](../tests/adapters/test_codex_host.py)。App Server 的 `hooks/list` 都列出了 11 项已启用、未信任的命令。逐项用合成报文调用这些命令，监听端都收到预期事件。卸载后重新启动 App Server，两边的列表都为空。

在 Linux 隔离环境中，用临时 `CODEX_HOME`、本地模拟回复和 V0.5 素材，同时观察原生终端发送的图像和独立窗口实际绘制的姿势。分别运行 Codex CLI 0.177.4 和桌面内置 Codex 0.177.3，每版六轮。每轮开始时 11 项均未信任；需要事件的轮次只在临时配置里核对并信任测试脚本。

| 情形 | 独立窗口实测 |
|---|---|
| 跳过信任 | 无 Hook 事件，保持待机。终端内置伙伴仍会换姿。 |
| 正常回复 | 处理、收尾、待机。 |
| 用户中断 | 结束活动轮次，回到待机。 |
| 模拟服务拒绝请求 | 未收到 `Stop`，短暂显示「本次请求失败」，回到待机。 |
| 调用本地只读 MCP 工具 | 托腮、起步、连续踏步、变奏、收势、再次托腮，收尾后待机。 |
| 响应流中断后自动重试 | 同轮两次请求分别配对，先提示本次失败，再恢复处理，最终收尾并待机。 |

12 轮终端图像都能匹配到图集，独立窗口最后都回到待机。嵌套 Bubblewrap 时两版 Codex 均报告内部沙箱需要创建用户命名空间；这些轮次不执行 shell 命令。此项未验证个人账号的信任设置、外部模型或 Mini 小窗。可独立复测[登记与模拟投递](testing.md#选测真实宿主与图集)和[终端换姿](pet.md#检查任务中的换姿)。

后续的多会话联测也使用这两版 App Server 和本地模拟回复。保持 A 运行，让 B 先收尾并发起 `thread/sample`。两版都能从临时索引读出 A、B 各自的标题，B 收尾后仍显示 A 在处理，后台采样没有多出第三条记录。另在 Xvfb 中向三个合成会话发送事件，实际点击收尾提示和两行任务。临时 `codex://` 处理程序收到三次预期目标。此项验证到系统转交链接为止，未操作个人账号的聊天窗口。

## V0.4 隔离验收记录

[宿主测试](../tests/adapters/test_codex_host.py) 在临时环境中分别运行 Codex CLI 0.177.4 和桌面内置 Codex 0.177.3 的 App Server。两者的 `hooks/list` 均识别全部 11 项，状态为启用、未信任。测试逐条调用返回的命令，输入模拟事件，本机监听端收到预期信号；卸载后重启 App Server，列表为空。

测试未触发真实对话，也未授予个人信任。它只覆盖处理器登记、模拟事件传递和卸载。V0.4 角色随真实会话的表现仍待复验；实际使用前须由本人在 `/hooks` 审核并决定是否信任。
