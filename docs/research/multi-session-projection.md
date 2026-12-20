# 五类多会话场景下，dsh-pet 和呆猫各自显示谁？

**dsh-pet 在宿主选一个会话，工作气泡、行为档位和气泡跳转共用已发布的快照。呆猫绑定 Codex 时分别选任务状态、身体行为和收尾入口。** 例如 A 可能需要确认、B 正在执行、D 刚收尾：呆猫能同时提示 A 的状态、继续 B 的踏步，点击目标则是 D。头顶只标出 D 的编号，要找 A 得看面板。[上游选择与发布][bridge] · [呆猫汇总][view] · [面板][panel]

对应[研究题](https://github.com/HuaiminHuang/daimao/issues/41)与[主地图](https://github.com/HuaiminHuang/daimao/issues/39)。基线为 [dsh-pet 0.4.14][version] 和[呆猫 7405e57][hooks]。下文两列是分别构造的输入：前者接 DSH 原生事件，后者是 Linux 独立桌宠只绑定 Codex。`result` 指工具返回等阶段，`Stop` 指可能继续的收尾；都不证明任务成功或测试通过。[DSH 映射][map] · [本机协议][protocol]

## 五条合成时间线：离线实测

每例重置，按 A、B、C… 顺序开轮。DSH 先发 `turn/start` 和首条非静默 `user/message`；Codex 先发 `start`，使用合成的标准 UUID，编号依次为 #1、#2、#3…。时间从本例首个动作起算，单位秒；同刻按书写顺序送达。`A:80` 表示 A 的事件序号为 80，允许省略中间不影响本例的事件。[监听器][watch] · [开轮与编号][view]

实测读数是 dsh-pet 的**已发布状态与会话**、呆猫的 **`View` 文字、活动、执行者和链接编号**。呆猫文字省略窗口可能另加的来源前缀。第二例还推进了动作调度器。实际气泡、画面和点击效果按后文源码推断。

| 场景 | dsh-pet：DSH 原生 | 呆猫：Codex |
|---|---|---|
| 1. 同状态并行 | 0 A:80 调工具；0.1 B:3 也调工具，仍是 **A `working`**。B 再到 80 仍是 A，到 81 才换 **B**。即使两边工具详情相同，发布的会话也换了。[同档比较][pick] | 0 A、0.1 B 各开一个标识相同的工具调用，显示「2 个会话 · 正在执行」，执行者 **A**，无头顶链接。0.2 A 再开一项，顺序不变；0.3 A 两项都返回，执行者换 **B**，文字不变，A 回到处理。[汇总][view] |
| 2. 不同活动接力 | 0 A:3 执行、B 思考；0.1 B:4 开工具、A:4 返回，发布 **B `working`**。0.4 B:5 返回，内部已选 B `result`，到 5.099 发布值仍是 B `working`，5.1 才换 `result`。另跑一次，1 时 A:6 又执行，5.1 仍是 **A `working`**，未补发 B。[延迟发布][bridge] | 同样在 0、0.1、0.4 交接和返回。执行者 **A → B → 无**，0.4 变「2 个会话 · 处理中」，无头顶链接。从待机第 1 帧开始，按 30 Hz 采样，调度步 6 已进 `WorkIn`，14 进 `WorkOut`，22 进 `ThinkingIn`，40 到 `Thinking`。短接力甚至没进踏步循环。[调度][motion] · [切点][cuts] |
| 3. 等待与执行并存 | 0 A 执行，1 B `approval/asked`，改发 **B `waiting`**。只补 `approval/decided`，6 和 306 仍是 B；B `turn/end: aborted` 清掉后才露出 A。本例没有后续工具事件，不能据等待画面断言审批仍未决。[映射][map] · [结束处理][apply] | 0 A 执行，1 B `permission`，显示「2 个会话 · 可能需要确认」，活动仍为 **A 执行**，无头顶链接。6 提示到期，B 回处理，文字恢复执行；改在 1.1 给 B `thinking` 则当时恢复。若两个会话都只剩 `permission`，活动为空。[计时][track] · [汇总][view] |
| 4. 收尾与工作并存 | 0 A 执行，1 B 普通轮 `completed`。先保留 A；B 无后台活动时，2.5 发布 **B `success`**，7.5 清 B 后恢复 A。另测 B 有后台任务，判定时不写成功，B 保留原 `thinking`；移除后台任务本身没有触发补发。[判定][settle] · [清理][cleanup] | 0 A 执行，1 B `stopping`，状态和活动仍是 **A 执行**，文字为「#2 收尾 ↗ · 1会话 · 执行中」，链接指 **B**。1.2 的 `step_end` 不续期，3.5 链接消失，面板仍有「已收尾」；4 B 同轮新请求恢复处理，仍用 #2。[收尾][track] · [汇总][view] |
| 5. 多个提示或结果同时到达 | 1 依次 A:20、B:3 请求审批，C 出错，D 普通轮完成。工作状态一直是 **A `waiting`**；网页通知记录却先是 C，2.5 变 D。3 依次中止 A、B，两次发布依次是 **B `waiting`、C `error`**；6 露出 **D `success`**，7.5 空闲。D 只剩 1.5 秒展示机会。[优先级][pick] · [通知与计时][cleanup] | 0 B 执行；1 依次 A 提醒、C 和 D 收尾、E 中断。显示「#4 收尾 ↗ · 2会话 · 可能需确认」：**A 提醒、B 执行、D 可点**。最近记录依次 E、D、C。2 D 同轮续跑，链接退回仍有效的 C，活动数变 3；3.5 链接消失，6 提醒消失、仍显示执行。[汇总][view] · [同刻用例][ties] |

**没有活动和可点击收尾时。** 另测同一时刻先送 B 中断、再送 A 结果未知，呆猫显示「状态未知」，2.5 秒后空闲，面板两行都保留。若标识均不可跳转，先送 A 单次请求失败、再送 B 收尾，则显示「收尾中，结果未知」，无链接。[普通提示选择][view] · [链接校验][uri]

**外部 API 对照实测。** 保持原生 A:80 执行。外部 X 写 `working` 和合成详情 X，已发布的仍是 A；外部 Y 只写 `waiting`，发布值变为 `waiting`、详情 **X**、会话 **空**。再写 `error` 并清空详情，推进 301 秒仍是该错误；删除外部条目才恢复 A。这里测的是宿主存储，气泡另有收起时间。[写入路由][api] · [外部序号][external] · [发布][bridge]

## 按源码解释：从状态到可见行为和跳转

### dsh-pet：先选一条，再等客户端读到

1. **谁领先。** 各会话保留一个档位和详情，按 `waiting > error > success > working > thinking > result` 选；空表为 `null`。同档只用严格大于比较 `seq`，相等保留 `Map` 遍历先遇到的条目，更新已有键不改变位置。[DSH 0.2.2-rc.5][seq] 的 `seq` 是本会话日志位置，跨会话数值大小不能推断到达先后。监听器缺序号用 0；同会话同档旧序号不推进状态，换档却可接受较小序号，单改详情也不推进序号。例 1 另注入 B:4 的迟到错误，确实盖过了 B:81 的执行。[监听][watch] · [选取][pick] · [写入][store]
2. **详情怎么来。** `turn/start` 清详情、等首条用户消息再写思考；开启静默的定时轮会清条目。审批或 `ask_user_question` 进入等待，没有按审批裁决逐项解除的分支。有详情的并行工具按调用标识记账，返回后还剩这类操作就维持执行并取最后一项，清空后回到清单详情。换档可保留旧详情，因此等待或终态未必显示对应的通用文案。[开轮][watch] · [工具账本][ledger] · [映射][map] · [写入][apply]
3. **何时发布。** 宿主比较状态、详情和会话，只有序号改变不会重发。仅把已发布 `working` 到候选 `result` 的整份变更推迟到距上次发布满 5 秒，跨会话也适用；期间沿用旧文案和目标，到点重读。普通轮成功另等 1.5 秒才查**该会话**的后台任务或子代理；查询不可用时放行，后续同会话事件可取消。子代理或委派会话的成功清掉；目标续跑中间轮完成通常为 `result`。原生成功和错误约 5 秒后按会话清理，遮挡期间照计；普通活动没有同样的超时兜底。[发布][bridge] · [收尾][apply] · [活动判据][activity] · [延迟][delay] · [取消][settle] · [清理][cleanup]
4. **能看到什么。** Web 和 Electron 首拉仅给工作状态记基线，之后按计数变化读最新值，可能错过两次读取之间的中间档。假定已启用联动、清醒、未锁定且工作气泡可见：优先显示 `task`，否则抽该档配置文案，缺文案可只播行为。非终态循环或档内轮换，终态单播；同档换会话可重新选行为、更新文本，但不会重启终态气泡的 10 秒计时。宿主更早换档或清空也会改变展示。[Web 读取][web] · [Web 表现][cue] · [气泡][bubble] · [时长][duration] · [桌面读取][poll] · [桌面表现][electron]
5. **点向哪里。** 工作气泡取已读快照的会话；Web 尝试直接打开，Electron 写 `focusSession` 并请求唤起宿主，页面只消费时间戳更新且不超过 10 秒的信号。网页系统通知另用一个后写覆盖的 `notify` 条目，点击跟随通知自带的会话，能与工作气泡不同。例 5 的两次连续发布也未必都被看到。[绑定][runtime] · [气泡点击][click] · [桌面点击][electron] · [转交][focus] · [页面消费][consume] · [通知][cleanup] · [导航][jump]

**外部入口丢失什么。** 独立模式没有原生会话事件。`POST /dsh-pet-7340/work-status` 只改一个共享的 `api` 条目，用自己的递增序号参与同档比较；响应只说明该条目写入了什么。省略 `task` 沿用、`null` 清除。发布时去掉会话标识，无气泡跳转，也无法还原各写入者的并发数、未决项、轮次、结果顺序或被覆盖的工作。外部终态没有原生的 5 秒清理，须覆盖或 `DELETE`；下载进度还共用该条目，下载收尾可在 12 秒后清掉它。[独立模式][standalone] · [前缀][prefix] · [路由][api] · [计数][external] · [发布][bridge] · [下载][download]

### 呆猫：一次采样，分别看提示、身体和入口

- **任务状态与文字。** 每会话跟踪一轮，Codex 无 `seq`。只把 `permission > working > thinking` 计入活动数，同档取遍历首个。收到事件前后单会话 `View` 变化才把该会话移到末尾；同档新增工具、单纯刷新计时或时钟到期不必换位。没有活动才用可跳转收尾，再退到其他未过期提示（含无链接收尾、单次请求失败、中断、未知），按变化时间取最新，相同取遍历后者。GTK 一批报文只取一次快照，批内起止的工具可能完全看不见。[事件来源][hooks] · [汇总][view] · [刷新][refresh]
- **身体。** 从各会话当前状态另找首个执行者，否则有处理就托腮。某会话自身的弱确认会暂时遮住它自己的执行；只剩弱确认、收尾或中断时以待机为目标，不抱爪、不庆祝。连续执行跨会话共用 180 毫秒起步延迟；某次采样已无执行，或同一执行者换轮，起步计时重置。已开始的动作片段按安全切点退出，届时看最新目标。[活动选择][view] · [起步延迟][timing] · [目标][motion] · [切点][cuts] · [接力测试][handoff]
- **入口。** 遍历时最后一个仍在收尾且标识为规范 UUID 的会话提供头顶链接，优先于其他普通通知；同时有活动就拼接活动数和短提示。按下和松开须命中同一编号。面板活动行按编号，最近记录按变化时间倒序，同刻按反向遍历顺序；可打开行各自跳转。标题与预览默认关闭，不参与选择。[链接校验][uri] · [选择][view] · [点击][release] · [面板][panel] · [预览][prefs]
- **丢包、乱序与恢复。** 只有 `start`、`thinking` 能开轮；同轮工具先到结束会抑制迟到开始，漏结束则新思考也可能仍显示执行。`permission` 最多 5 秒，可被新活动清掉；`stopping` 清活动工具，提示 2.5 秒，迟到的结束不续期。未关闭时同轮可续跑；收尾后 `session_end` 保留原期限但关闭该轮。单次请求失败无工具或确认时才暂停提示，重试可恢复。普通活动连续 300 秒无有效更新按未知关闭，暂停中的轮次静默过期；别的会话不受牵连。面板最多 64 个会话，先淘汰较早的非活动记录，全活跃则拒绝新会话；另记最近 1024 个已关闭轮次。[配对][pairs] · [跟踪与期限][track] · [容量][capacity] · [协议][protocol]

**另两条 DSH 路径。** 呆猫独立窗口若改绑 DSH，锁定首个有效轮次，按会话防序号回放，不比较不同会话的序号抢占。离线给 A 开轮，再给 B 开轮和审批，仍跟 A；A 完成后 B 新的 `thinking` 才接管，未补播 B 的审批。DSH 窗口内的呆猫则看主视图保留的首个会话。这两条路径不参与上表的 Codex 汇总。[观察器][observer] · [锁与释放][track] · [窗口内选择][embedded]

## 验证范围

- **离线实测**：Node.js 26.8.2 加载上述固定版本 `registerSessionWatch`、`WorkStatusStore`、`createSessionNotify`、发布桥和 `PollStateStore`，用内存事件、模拟活动查询和虚拟时钟读发布值；外部路径直接调用 `handleStateRoutes`，未发网络请求给客户端。Python 给 `CodexSessions.feed/view` 和 DSH `Tracker` 注入合成事件、单调时间；例 2 用 V0.5 清单帧数，每步先发事件再 `Director.advance`。另跑[会话测试][ties]、[状态测试][tests]、[动作测试][handoff]，共 65 项通过。
- **仅源码推断**：客户端轮询、气泡文案与行为选择、真实点击和窗口唤起。未运行真实宿主、个人客户端、图形界面或网络联测；表中秒数是模拟时钟上的边界，无法证明事件送达率、屏幕可见时长或跳转成功率。

[version]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/package.json#L1-L3
[seq]: https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/session/src/index.ts#L781-L793
[watch]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/plugin/session-watch.ts#L177-L240
[ledger]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/plugin/session-watch.ts#L93-L137
[apply]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/plugin/session-watch.ts#L241-L303
[map]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/work-status.ts#L18-L97
[pick]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/work-status.ts#L149-L174
[store]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/work-status.ts#L184-L253
[bridge]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/plugin/work-status-bridge.ts#L16-L59
[activity]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/notify-events.ts#L26-L87
[delay]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/plugin/session-activity.ts#L8-L30
[settle]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/plugin/completion-settle.ts#L46-L90
[cleanup]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/plugin/session-notify.ts#L32-L116
[web]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/client/pet/multi.ts#L327-L390
[cue]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/client/pet/card/cue-effects.ts#L126-L176
[bubble]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/client/pet/card/bubble-slots.ts#L360-L365
[duration]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/client/pet/timings.ts#L8
[poll]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/runtime/electron-helper/events.js#L472-L521
[electron]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/runtime/electron-helper/events.js#L11-L115
[runtime]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/client/pet/card/runtime.ts#L145-L147
[click]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/client/pet/card/bubble-slots.ts#L471-L483
[focus]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/shared/focus-session.ts#L9-L37
[consume]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/client/pet/multi.ts#L214-L266
[jump]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/client/notify.ts#L123-L152
[standalone]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/standalone/context.ts#L147-L154
[prefix]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/shared/constants.ts#L29
[api]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/routes/state.ts#L107-L152
[external]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/plugin/setup.ts#L247-L259
[download]: https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/src/host/plugin/download-report.ts#L23-L46
[hooks]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/codex.py#L14-L61
[protocol]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/docs/protocol.md#L34-L45
[prefs]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/docs/preferences.md#L5-L16
[view]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/state.py#L367-L438
[pairs]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/state.py#L64-L88
[track]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/state.py#L150-L298
[capacity]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/state.py#L321-L365
[uri]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/state.py#L301-L308
[refresh]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/desktop.py#L317-L347
[release]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/desktop.py#L396-L425
[panel]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/panel.py#L326-L354
[timing]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/motion.py#L8-L9
[motion]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/motion.py#L210-L251
[cuts]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/daimao/motion.py#L110-L149
[observer]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/adapters/dsh/index.js#L78-L130
[embedded]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/adapters/dsh-ui/client.js#L156-L171
[ties]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/tests/test_sessions.py#L160-L179
[handoff]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/tests/test_motion.py#L246-L315
[tests]: https://github.com/HuaiminHuang/daimao/blob/7405e57375d5936bbeb3ccd8e3b79e7488732c75/tests/test_state.py
