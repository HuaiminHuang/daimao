# 沿用现有启动方式，Codex 能可靠投影哪些状态？

**本地桌面端和交互式 CLI 都以实际收到的主会话 Hooks 为准。** 可以提示提交、处理、部分工具调用、可能需要确认、单次采样失败、收尾和明确中断。压缩、提问工具和再次尝试有更细的上游证据。现有接入无法确认用户此刻必须操作，也不能确认整轮成功或失败。即使能确认轮次完成，也不能证明测试通过。

范围：[研究问题][issue]与[主地图][map]。2026-12-20 核对 OpenAI 公开文档、[Codex Rust 0.179.0][release] 和[呆猫基线][base]。以下区分版本源码、既往隔离记录和本次合成复测，不推定桌面端内置版本与 CLI 同步。

## 两端能拿到什么

| 入口 | 证据与条件 | 不能外推到 |
|---|---|---|
| 本地交互式 CLI | 普通用户 Hook 要启用、加载并获信任，可在 `/hooks` 核对。[既往隔离记录][local]中，CLI 0.177.4 的终端轮次覆盖未信任、正常回复、中断、拒绝请求、工具调用和自动重试。 | 未信任时无回调；[非交互 JSONL][exec] 另有轮次事件，不能套用到原交互启动方式。 |
| 本地桌面端 | 官方提供[桌面 Hook 审核入口][trust]。桌面内置 Codex 0.177.3 的隔离测试验证了处理器登记、模拟投递及该程序的终端轮次；[宿主测试][host]只核对列表并用合成输入调用命令。 | 未验证实际 GUI 的每条触发路径、弹窗或连接导出。[云端编排][cloud]仅支持全局 MCP Hooks，本机命令型观察器不能据此承诺覆盖。 |
| 自有 App Server 客户端 | 前轮隔离模拟在测试客户端自己的连接上观察到等待标志和整轮结果；下文按[官方协议][events]和[服务端源码][flags]核对含义。 | 没有证明可从既有桌面端或 CLI 被动获得这些通知。本次没有运行宿主、连接现有服务或访问私人会话。 |

官方当前说明中，ChatGPT 桌面端的 Codex 默认可代审，CLI 通常请用户审核；配置或托管策略可改变选择。[自动审核说明][review]描述的是产品默认值，不能据此判断某次请求交给了谁。

## 单会话覆盖矩阵

**直接**指收到后能断言的最小事实，不保证送达。**细分**指上游可区分而当前反馈合并的信息。**默认**是证据不足时的现行处理。两端共用[发送端白名单][sender]、[协议 v1][v1]和[跟踪规则][tracker]；最后一列仅供对照。

按[现有行为规则][defaults]，任务文字先更新，身体在安全切点换动作。短工具调用可以显示执行而不迈步。弱确认不触发持续抱爪，收尾不庆祝，单次失败不触发整轮出错动作。

| 场景 | 两端本地 Hooks：直接证据 | 细分与默认反馈 | 自有 App Server 客户端 |
|---|---|---|---|
| 空闲与开轮 | [UserPromptSubmit][submit] 表示尝试提交，仍可被阻止。[SessionStart][session] 也可能是恢复、清空、压缩或分叉。 | `start` 或 `thinking` 可开轮。孤立工具、提示或结果不开轮。空闲只表示当前无活动反馈；收到过事件无法证明仍在线。 | [`turn/started`][turns] 带轮次标识；线程 `idle` 无结果含义。 |
| 思考与压缩 | [Pre/PostModelRequest][model] 表示模型请求尝试及其结果；[PreCompact][compact] 可被拦截，[PostCompact][postcompact] 表示压缩后。 | 可保留压缩前后、手动或自动触发，以及请求的[采样、前台或后台压缩类别][kinds]。当前合并为 `thinking` / `step_end`，后者只刷新活动计时。不能据此断言正在推理、压缩占满前台或进度百分比。 | [条目事件][items]可区分 `reasoning` 和 `contextCompaction`，无需解释内容。 |
| 工具执行与返回 | [PreToolUse / PostToolUse][tools] 按 `tool_use_id` 关联尝试和输出。托管搜索等可能无回调；长命令可能迟报，非零退出也可能有[返回][posttool]。 | `tool_start` 显示「正在执行」，最后一个 `tool_end` 后通常回到处理。前置可被阻止，缺尾不能证明仍在运行；应区分下文的仅审核情形。工具返回不判定整轮结果。 | [条目][items]有独立 ID、类型和各自的结果，单项结束与轮次结束分开。 |
| 等待审批或回答 | [PermissionRequest][permission] 在裁决前发生；可能自动放行或拒绝。[事件表][catalog]没有配对的裁决或通用待回答回调。 | `permission` 最多提示「可能需要确认」5 秒，新活动可清除。提问工具可细分为尝试调用，当前仍按普通工具处理。不能持续提示「需要确认」「等待回答」。 | [线程标志][flags]可区分待审批与待输入；未决、阻塞和真人看见提示是三件事。 |
| 请求失败与重试 | [同一次生成][retry]共用 `request_id`，每次尝试递增 `attempt_number`。`failed`、`cancelled`、`completed` 只说明本次请求。 | 仅可配对的 `sampling` 失败发 `step_failed`。无活动工具或确认提示时显示「本次请求失败」2.5 秒；新尝试恢复处理。缺标识、压缩失败或取消按 `step_end`，不推断中断。 | [`error.willRetry`][errors] 为真时轮次仍活跃，最终结果另看 `turn/completed`。 |
| 收尾、续跑与真正结束 | [Stop][stop] 可被要求继续；`stop_hook_active` 只说明曾续跑。[Interrupt][interrupt] 表示用户打断主线程活动轮次。[SessionEnd][end] 是会话回收，切换窗口未必触发。 | `stopping` 清工具，提示收尾 2.5 秒，同轮新请求可恢复。匹配中断显示「已中断」。活动轮被回收按未知，已收尾则保留原到期点。无整轮成败 Hook；静默按下文超时处理。 | [`turn/completed`][terminal] 的 `turn.status` 区分 `completed`、`interrupted`、`failed`。通知名称本身不说明结果。 |

## 哪些信息在适配器处丢失

- **工具与提问。** [输入结构][schema]中 `review_only=true` 明确表示只审核，无执行也无后置回调。当前仍会投影为执行。若要消除这类误报，可在发送前排除。对支持的本地函数，[工具分派][dispatch]可在宿主侧按[内置名称][names]识别 `request_user_input`，只保留类别与调用标识。它在[处理器][question]中仍可能校验失败或取消，阻塞性取决于模式；[异步提问][async]发出即返回。不能把调用至返回一概当作等人，也不能通过回复文字猜测提问。
- **压缩与重试。** `PreCompact` 和后台压缩的模型前置回调都能变成不带 ID 的 `thinking`，接收端无法还原类别。[压缩输入][trigger]有触发方式，缺少逐次压缩 ID。采样则已保留 `尝试号:请求标识`，可识别同一生成的再次尝试；不同请求不能仅凭相邻认作重试。一次打开响应流内部的传输恢复[不另发一对回调][retry]。无法预告退避时长或保证还会重试。
- **审批。** [审批输入][schema]缺少 `tool_use_id` 和审批请求 ID，[裁决逻辑][decision]允许其他处理器先决定。下一个工具返回、提示超时或用户点击呆猫都不能充当批准、拒绝或回答证据。

## 缺失和乱序：用合成事件复核

用同一合成会话、同一轮次逐条送入 [`CodexSessions`][sessions]，时间取单调秒。`1:r`、`2:r` 是同一采样的两次尝试，`c` 是独立工具标识。以下是本次观察到的现状，含误报情形。

| 到达次序 | 实际反馈与限制 |
|---|---|
| `start → tool_end(c) → tool_start(c)` | 已开轮时，先结束会抑制迟到的同 ID 开始。把 `tool_end(c)` 移到开轮前，它被忽略，迟到的开始仍显示执行。 |
| `start → thinking(1:r) → thinking(2:r) → step_failed(1:r)` | 旧失败单独迟到，不覆盖第二次尝试。若两次 `thinking` 也倒序，旧开始成为最近一次，旧失败仍会误报。跟踪器按到达顺序记录当前 ID。 |
| `start → tool_start(c) → thinking(1:r) → step_failed(1:r) → stopping → tool_end(c)` | 工具活动时不改报失败；迟到的结束不延长收尾。同轮新请求能恢复；若迟到的是从未见过的工具开始，也可能误恢复执行。 |
| `start → stopping → session_end` | 收尾仍按原时限消失，同轮迟到请求不能重开。若无轮次号的 `session_end` 先于开轮到达，无法预先封住该轮；迟到时也无法分辨同一会话的新旧轮。 |
| 开轮后仅收到 `permission` | 5 秒后回到处理，距最后有效更新 300 秒转未知，再过 2.5 秒空闲。已收尾或暂停在请求失败提示的轮次，提示结束后空闲，超时静默释放。长任务和失联无法靠静默区分。 |

[异步 Hook][delivery]可排队、乱序，未完成时可能随会话结束被取消。当前只有 `SessionEnd` 同步；监听缺席、超限或超时可丢包。Codex v1 没有序号、心跳、补发或回放；新 `start` 可替换漏尾旧轮，绑定内仅记住最近 1024 个已关闭轮次。不能从到达顺序重建完整历史。[发送端][sender]与[状态测试][state-tests]可复核这些边界。

## 为什么自有客户端的证据不能直接采用

1. [App Server][lifecycle]需要连接和初始化。线程状态变化通知只带[线程标识与状态][status]，两个等待标志由未决计数产生，可同时存在；相同状态不重复通知。结束或中断会清计数，`idle` 无法区分成败。[请求输入][input]还区分是否阻塞，[上游测试][input-test]覆盖两种模式。`serverRequest/resolved` 也可能来自[轮次清理][resolved]，无法证明真人作答。
2. 轮次和条目事件涉及[线程订阅][events]。审批是由客户端响应的[服务器请求][approvals]；[只读线程查询][read]不订阅，返回的[线程对象][thread]仍可含预览。公开接口未证明原启动方式下两端都会向外部观察者只转交必要标识和状态，且不改变订阅、连接或审批。也不能用携带输入与回复的[旧通知][notify]补整轮结果。
3. 本次只计入[现有适配器][sender]按白名单生成的来源、类别和不透明标识。Hook 进程会收到并解析可能含正文的完整输入；它不打开会话文件，不以正文判断状态，不向桌宠转发正文。若边界要求连进程都不能收到正文，当前命令 Hook 也不满足。面板[可选预览和点击跳转][panel]独立于任务证据。

适配器按 `session_id` 与 `turn_id` 归轮，缺轮次标识时仅接受会话回收。忽略带子代理标识的事件，默认跳过显式 `transcript_path: null` 的临时会话，因而也会漏掉主动临时会话；字段缺省时仍可能混入[后台采样][local]。协议没有窗口或进程标识，无法据此区分同一用户的桌面端和 CLI。

**复核范围。** 本次通过[合成发送端测试][sender-tests] 12 项、[状态测试][state-tests] 20 项，另用合成回调核实仅审核与提问都映射为工具开始、手动与后台压缩都映射为处理，并复核上表顺序。未重复前轮 App Server 模拟。待确认的是目标桌面版与 CLI 在各自版本、信任和执行环境下的实际回调覆盖，以及是否有宿主正式提供只含状态的旁路；在此之前，强等待和整轮成败不列入现有接入的验收承诺。

[issue]: https://github.com/HuaiminHuang/daimao/issues/40
[map]: https://github.com/HuaiminHuang/daimao/issues/39
[base]: https://github.com/HuaiminHuang/daimao/tree/7405e57375d5936bbeb3ccd8e3b79e7488732c75
[release]: https://github.com/openai/codex/releases/tag/rust-v0.179.0
[defaults]: ../reactions.md#哪一轮任务能让它动
[local]: ../codex.md#v05-隔离联测
[panel]: ../preferences.md#查看和打开-codex-会话
[host]: ../../tests/test_codex_host.py
[sender]: ../../daimao/codex.py#L14-L88
[tracker]: ../../daimao/state.py#L150-L295
[sessions]: ../../daimao/state.py#L339-L438
[v1]: ../protocol.md
[sender-tests]: ../../tests/test_codex.py
[state-tests]: ../../tests/test_state.py
[trust]: https://developers.openai.com/codex/hooks/#plugin-bundled-hooks
[cloud]: https://developers.openai.com/codex/hooks/#hooks-with-cloud-orchestration
[review]: https://developers.openai.com/codex/sandboxing/auto-review/
[exec]: https://developers.openai.com/codex/non-interactive-mode/#make-output-machine-readable
[submit]: https://developers.openai.com/codex/hooks/#userpromptsubmit
[session]: https://developers.openai.com/codex/hooks/#sessionstart
[model]: https://developers.openai.com/codex/hooks/#premodelrequest-and-postmodelrequest
[compact]: https://developers.openai.com/codex/hooks/#precompact
[postcompact]: https://developers.openai.com/codex/hooks/#postcompact
[tools]: https://developers.openai.com/codex/hooks/#tool-coverage
[posttool]: https://developers.openai.com/codex/hooks/#posttooluse
[permission]: https://developers.openai.com/codex/hooks/#permissionrequest
[stop]: https://developers.openai.com/codex/hooks/#stop
[interrupt]: https://developers.openai.com/codex/hooks/#interrupt
[end]: https://developers.openai.com/codex/hooks/#sessionend
[delivery]: https://developers.openai.com/codex/hooks/#limitations
[catalog]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/hooks/src/lib.rs#L28-L44
[schema]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/hooks/src/schema.rs#L279-L337
[trigger]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/hooks/src/schema.rs#L380-L415
[decision]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/hooks/src/events/permission_request.rs#L1-L14
[kinds]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/hooks/src/events/model_request.rs#L110-L143
[retry]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/hook_runtime/sampling.rs#L1-L102
[dispatch]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/tools/registry.rs#L1332-L1404
[names]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/tools/handlers/mod.rs#L96-L104
[question]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/tools/handlers/request_user_input.rs#L63-L101
[async]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/tools/handlers/request_user_input_async.rs#L130-L147
[notify]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/hooks/src/legacy_notify.rs#L16-L45
[lifecycle]: https://developers.openai.com/codex/app-server/#lifecycle-overview
[events]: https://developers.openai.com/codex/app-server/#events
[turns]: https://developers.openai.com/codex/app-server/#turn-events
[items]: https://developers.openai.com/codex/app-server/#items
[errors]: https://developers.openai.com/codex/app-server/#errors
[approvals]: https://developers.openai.com/codex/app-server/#approvals
[resolved]: https://developers.openai.com/codex/app-server/#toolrequestuserinput
[read]: https://developers.openai.com/codex/app-server/#read-a-stored-thread-without-resuming
[thread]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server-protocol/schema/typescript/v2/Thread.ts
[status]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server-protocol/schema/typescript/v2/ThreadStatusChangedNotification.ts
[flags]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server/src/thread_status.rs#L418-L463
[input]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server/src/bespoke_event_handling.rs#L822-L859
[input-test]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server/tests/suite/v2/request_user_input.rs#L49-L175
[terminal]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server/src/bespoke_event_handling.rs#L1602-L1647
