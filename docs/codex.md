# 用 Codex Hooks 驱动呆猫

用 Codex 事件驱动独立的 GTK 桌宠（Linux、Python 3.10+）。只想在 [终端 `/pets`](pet.md) 或 [桌面版 Mini](codex-desktop.md) 显示呆猫时，分别安装 `pet` 或 `mini`，无需信任 Hook。

Codex 在事件发生时启动短命令，把 JSON 写入标准输入。呆猫只观察，不提供审批决定、追加上下文或修改会话。

## 安装和信任

1. 在准备长期保留、只有可信人员能修改的仓库目录下，检查 `daimao/codex.py`，执行：

   ```sh
   python3 -m daimao install codex
   python3 -m daimao status codex
   ```

   `已登记` 只表示当前仓库的 11 个处理器都在配置中，不能确认 Codex 已加载、启用或信任它们。`未登记` 也可能是部分缺失。

2. 用同一个 `CODEX_HOME` 重新启动 Codex，打开 `/hooks`。逐项核对来源为自己的 `hooks.json`，命令形如 `python3 -I /绝对路径/daimao/codex.py --daimao-codex-v1`。只手动信任已检查的条目。安装程序不会写入信任记录或绕过检查。脚本会收到可能含敏感信息的完整输入；信任前请确认 `PATH` 中的 `python3` 和脚本路径可靠，更新代码后也要重新检查。

3. 在同一用户、同一 `XDG_RUNTIME_DIR` 的 X11 或 XWayland 桌面中，回到仓库目录运行。需要 GTK 3、PyGObject、Cairo 及其 Python 和 GI 绑定、Pillow 和中文字体。准备本地 V0.4 的 `manifest.json` 和 `frames/动作名/0001.png` 起的完整 768×768 RGBA 序列（43 段、2686 帧、30 fps）。只有 Codex 图集无法启动 GTK 桌宠。

   ```sh
   export DAIMAO_ASSETS="/绝对路径/到/v0.4"
   python3 -m daimao check --full
   python3 -m daimao run --source codex --size 280
   ```

   已有窗口时，也可右键选「任务来源 → Codex」。只接收切换后的新事件。没有反应时，先由本人在 `/hooks` 检查是否加载、启用且已信任，再检查两边的环境变量。

## 切换和移除

右键选「任务来源 → 独立陪伴」或执行 `python3 -m daimao run --source standalone` 可关闭监听。同一桌面会话再次运行 `run` 时，省略 `--source` 会保留当前来源；更换素材目录前请先退出桌宠。

切换来源或退出桌宠后，Codex 仍可调用已信任的脚本。要移除处理器，请用安装时的仓库和 `CODEX_HOME` 执行以下命令，再重启 Codex 并在 `/hooks` 核对：

```sh
python3 -m daimao uninstall codex
```

安装和卸载只合并 `$CODEX_HOME/hooks.json`（默认 `~/.codex/hooks.json`），重复执行不会重复登记。写入时使用同目录临时文件原子替换，权限为 `0600`，JSON 排版可能改变。请避免同时用其他编辑器修改。路径含符号链接、JSON 损坏、键重复或目标事件的基本结构异常时停止操作。卸载保留第三方配置，可能留下空的 `hooks` 对象。

**移动或删除仓库前先卸载。** 卸载按当前脚本绝对路径和完整处理器配置匹配。已经移动仓库或手改过条目时，请核对旧路径并手动清理残留项，再重启 Codex。

## 信号和限制

按[本机事件协议](protocol.md)发送事件类别、来源、会话和轮次标识，工具另带调用标识。命令不读会话文件，不落日志，不发送正文、工具参数、结果、错误原文或工作目录。没有监听端、输入异常或超时会静默丢弃，正常退出码为 0。

| Codex 事件 | 呆猫事件 | 含义 |
| --- | --- | --- |
| `UserPromptSubmit` | `start` | 提交尝试，后续仍可能被拦截 |
| `PreModelRequest`、`PostModelRequest`、`PreCompact`、`PostCompact` | `thinking` | 请求、重试或压缩；单次请求结果不能判定整轮成败 |
| `PreToolUse`、`PostToolUse` | `tool_start`、`tool_end` | 按 `tool_use_id` 配对；部分工具无回调，结束也可能是非零退出 |
| `PermissionRequest` | `permission` | 可能需要确认，也可能自动裁决；无对应裁决事件 |
| `Stop` | `stopping` | 准备收尾，仍可能续跑 |
| `Interrupt` | `interrupted` | 用户打断主线程活动轮次 |
| `SessionEnd` | `session_end` | 会话被回收，可能晚于切换窗口 |

忽略带 `agent_id` 的子代理事件。只有 `SessionEnd` 可以没有 `turn_id`；其他事件缺轮次时直接忽略，不推测最近轮次。没有可靠的整轮完成、失败或进度百分比信号。

按照 [Codex Hooks 规则](https://developers.openai.com/codex/hooks/)，除同步的 `SessionEnd` 外都登记为异步命令，可能排队、乱序或随会话结束被取消。每条命令配置 1 秒超时；脚本观察阶段另设 400 毫秒上限，套接字操作超时 50 毫秒。超过 4 MiB 的输入会丢弃。只做即时提示，无重放或补发。

## V0.4 隔离验收记录

[宿主测试](../tests/test_codex_host.py) 在临时环境中分别运行 Codex CLI 0.177.4 和桌面内置 Codex 0.177.3 的 App Server。两者的 `hooks/list` 均识别全部 11 项，状态为启用、未信任。测试逐条调用返回的命令，输入模拟事件，本机监听端收到预期信号；卸载后重启 App Server，列表为空。

测试未触发真实对话，也未授予个人信任。它只覆盖处理器登记、模拟事件传递和卸载。V0.4 角色随真实会话的表现仍待复验；实际使用前须由本人在 `/hooks` 审核并决定是否信任。
