# Linux 本地：Codex 与 DSH 的任务信号

**呆猫可以表现处理阶段，不能据此计算完成百分比。** Codex 轻接入用官方 Hooks；DSH 优先用进程内 `session/event`。两端 `Stop` 都是**准备收尾**，都可能续跑，不能据此庆祝成功或判定用户中断。

核对范围：本机 `codex --version` 为 `0.177.4`，对照[同版本 14 个事件][C]与[官方 Hooks 文档][H]；DSH 为 `~/deepseek-harness/package.json:3` 的 `0.2.1-rc.5` 源码（本地 HEAD `cc0aa870757170c5cf60ea155e597905534808ee`），下列本地路径相对其 `packages/`。仅核实接口，未做两个后端的实机事件回放。

| 观察点 | Codex 官方 Hooks [H][C] | DSH 原生事件（源码见下） |
|---|---|---|
| 会话 | `SessionStart` 也涵盖恢复、清空、压缩、分叉；`SessionEnd` 是主线程收回，切换窗口不立即触发。子代理另有 `SubagentStart/Stop`。 | `session/created`、`session/disposed` 是进出运行时；`agent/status` 只有 `running/idle`，空闲不代表成功。① |
| 轮次与活动 | `UserPromptSubmit` 在提交前，仍可被拦截。`Pre/PostModelRequest` 按尝试触发，含重试；`Pre/PostCompact` 表示压缩。 | `turn/start` → 零至多个 `step/start`、`step/end` → `turn/end`。`agent/assistant-stream` 可见实时活动；`todo/write` 是可替换的清单快照。①② |
| 工具 | `PreToolUse` 是尝试，`PostToolUse` 是有输出，Bash 非零也可触发；长命令可能延后回报，托管搜索等不覆盖。 | `tool/call.callId` 对 `tool/result.message.toolCallId`，看 `message.isError`；工具出错仍可继续。② |
| 等待 | `PermissionRequest` 在询问**前**，可被自动裁决；[无 `tool_use_id`][P]，也无对应裁决或通用待输入 Hook。只能提示“可能需确认”。 | `approval/asked` → `approval/decided` 按 `id` 配对，表示审批链未决，不保证已弹窗。`user-questions/request` 见下；`llm/retry` → `llm/retry-started` 按 `retryId` 表示重试退避。③ |
| 结束、错误 | [`Stop`][S] 的 `block` 可要求继续，`stop_hook_active` 只表示此前续过。`PostModelRequest.status` 的 `completed/failed/cancelled` 仅属单次请求；无通用轮次终态 Hook。 | 以 `turn/end.data.reason.kind` 为准：`completed`（可零步骤）、`blocked`、`max-tokens`、`error`、`aborted`。`agent/error` 可补充异常，`agent/request-error` 仍可重试。①② |
| 中断 | [`Interrupt`][I] 明确表示用户打断主线程活动轮次，不覆盖子代理、空闲或崩溃。 | 实时取消是 `aborted`，再看 `reason.reason.kind`：`user/parent/hook/disposed`。`interrupted` 是崩溃后恢复或冷读补记，`forked` 只用于分叉种子。② |

## 接入与漏报

- **Codex**：用户级 `$CODEX_HOME/hooks.json`（默认 `~/.codex/hooks.json`），新增或修改后需 `/hooks` 信任。命令从 stdin 收 JSON，按 `session_id + turn_id` 关联，工具加 `tool_use_id`，子代理按 `agent_id` 区分。多来源可重复；同步命令会阻塞，异步可能乱序或在会话结束时被取消。观察器应快速静默退出 0。[H] 若能接管客户端连接，[App Server][A] 可在所接线程看 `thread/status/changed` 的[等待标记][F]及 `turn/completed` 的 `completed/interrupted/failed`；这不是 Hook 能力。
- **DSH**：在目标运行时挂载插件，`ctx.on('session/event', (session, event) => …)` 在内存追加后通知，异常隔离，不等于已落盘。按 `session.id + event.seq` 去重，按会话和 `data.turn` 归轮；审批事件归当前打开的轮次。`user-questions/request` 是应答链，只有排在应答者之前才可包裹 `next()`，须透传结果和异常；超时 `pending` 后仍可补答，不能一直显示阻塞。SDK 的 `session.event`、`session.status` 只覆盖连接的运行时，不能据此旁听其他 CLI。①③④
- **DSH 兼容桥**：需另装并挂载 `dsh-hooks-codex` 及协议依赖，显式指定 `configPath`。只跑同步 command：`SessionStart`、`UserPromptSubmit`、`PreToolUse`、`PostToolUse`、`Stop`。提交映射到有消息的 `agent/pre-step`，不保证每轮一次；`Stop` 映射到 `agent/turn-stopping`，可 `steer` 续步，`stop_hook_active` 恒假，取消或异常可绕过。⑤

**展示建议**：只转发标识、事件类别、时间和结果枚举，丢弃正文、参数、输出与错误原文。等待按未决请求集合维护；轮次终止清理前台等待，失联或缺尾降为未知。步骤、工具数、token 和清单都没有固定工作总量。

### DSH 源码定位

1. `core/session/src/index.ts:43–82`；`core/agent/src/runtime-types.ts:245–280,338–393`。
2. `core/session/src/types.ts:189–233,282–386,494–501`；`core/agent-loop/src/agent.ts:305–390`；`llm/llm/src/message.ts:173–180`；`todo/tool-todo/src/types.ts:11–43`。
3. `interaction/user-approval/src/index.ts:198–233`；`interaction/user-questions/src/{types.ts:128–162,index.ts:222–268,projection.ts:235–300}`；`llm/llm-retry/src/types.ts:6–48`。
4. `sdk/README.zh.md:12`；`sdk/server/src/server.ts:103–141`；`sdk/protocol/src/types.ts:136–142`。
5. `experimental/hooks-codex/src/config.ts:11–82`、`src/index.ts:49–57,87–103,188–273,282–329`；`../docs/upgrade-guide/v0.2.1-alpha.1/experimental-package-composition/guide.zh.md:12–19`。

[C]: https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/hooks/src/lib.rs
[H]: https://developers.openai.com/codex/hooks/
[P]: https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/hooks/src/events/permission_request.rs
[S]: https://developers.openai.com/codex/hooks/#stop
[I]: https://developers.openai.com/codex/hooks/#interrupt
[A]: https://developers.openai.com/codex/app-server/
[F]: https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/app-server-protocol/schema/typescript/v2/ThreadActiveFlag.ts
