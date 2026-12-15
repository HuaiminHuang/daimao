# dsh-pet v0.4.13：片段怎样接上，任务怎样插入

**双缓冲解决等画面，成套动作解决接姿势。** [PC2005-cloud/dsh-pet v0.4.13][version] 的桌面端能等新片首帧再换层；睡觉另有成套的入睡、循环和醒来。普通任务切换没有统一等待[安全切点](../../GLOSSARY.md)的步骤。以下为源码核对，未逐帧检验素材或实测 Linux 播放。

## 源码事实

| 场景 | 桌面端怎样处理 |
|---|---|
| 自主活动 | [播完再选][idle]：待机、转向、移动、分类动作按权重抽取；不能走就改抽原地动作。常规抽取尽量排除当前片段，单候选允许重复；固定位置时转向和移动的份额归分类动作。[抽取][pick] · [权重与回退][weights] |
| 预载与换层 | [收到切换请求才给后台视频设源][swap]，同名同播放方式的在途请求去重。`loadeddata` 或 `readyState ≥ 2` 后置前，清旧层 `onended` 并暂停旧层；默认[透明度过渡 180 ms][css]，[减少动态效果时关闭][reduce]。这是按需准备，不代表提前一段预测预载。浏览器端另用 [fetch 整片转 Blob][web]。 |
| 成套行为 | 宿主[排除缺段套组，一次选定同套三段][set]。入睡播完才循环；循环中叫醒则换醒来段，播完清状态再自播。入睡途中点击改播点击回应，跳过醒来；睡着拖动只改位置。[叫醒][wake] · [推进][ended] · [点击][click] · [拖动][drag] |
| 任务插入与恢复 | [新任务状态可直接换片][tick]；非终态单候选循环、多候选播完轮换，成功或失败单次播放。回空闲时[关掉前台工作循环，等本遍结束][stop]。点击播完或拖拽松手，按当时保存的非终态重选，否则先播一次待机；不会续播被打断的旧时间点。[恢复][resume] · [松手][release] |
| 走位 | [位移读取视频 `currentTime`][motion]，起步前和收步后留在原地，只在中间时窗插值。代码提供同步办法；留多久、脚底是否滑动取决于片段和参数。 |

### 宿主如何避免频繁换片

- [按会话记录未结束的工具调用][ledger]，一个工具返回时还有其他调用就保持工作中；[多会话只展示一条][priority]，优先级为等待用户 > 错误 > 成功 > 工作 > 思考 > 工具返回，同档取较大 `seq`。工具返回不等于轮次成功。[事件映射][events]
- [发布前比较状态、文案和会话][bridge]。只延后距上次发布不足 5 秒的 `working → result`，到点重读最新快照；反向和终态不受这条限制。另有[成功延迟判定][settle]：后续事件使旧判定失效，仍有工作则不报成功，活动查询异常则放行。
- **边界**：桌面端[睡着时跳过任务更新][sleepTick]，[冻结时在写入 `workState` 之前返回][stop]，解冻按[本地缓存恢复][thaw]，不能据此保证恢复到宿主最新状态。另见[换源守卫][swap]：错误或 10 秒超时会清 `pending`，但就绪回调仅在 `pending` 存在且代号不同时拒绝；超时后的迟到首帧仍可能换层。

## 给呆猫的建议与验收

1. **先做一套织毛衣。** 拿针时准备编织循环，循环时备好收针。标出手、针、线团与脚底的安全切点；任务改变可先提示，到切点收针再换行为。逐帧看拿针接循环、循环自接、循环接收针；关掉淡化也应无跳姿、道具闪现或滑脚。
2. **分开保存任务状态和当前行为。** 工具密集返回时合并短暂变化，等待用户及时提示。用「两工具并行 → 一个返回 → 拖动期间另一个结束 → 松手」验证不提前庆祝、不恢复过期工作；睡醒或解除绑定时重读当前状态，独立模式回日常行为。5 秒是上游取值，需按呆猫片长和提示延迟实测。
3. **只允许当前请求提交画面。** 区分目标片段与实际前台片段，失败保留可见帧并允许重试。模拟慢解码、超时后迟到、旧层 `ended` 和连续点击，检查无空白、无旧片抢回前台、无重复推进。可参考上游[浏览器端回归用例][tests]。

[version]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/package.json#L1-L4
[idle]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/playback.js#L250-L286
[pick]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/shared/pickers.ts#L9-L15
[weights]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/shared/pickers.ts#L80-L111
[swap]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/playback.js#L11-L104
[css]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/index.html#L45-L63
[reduce]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/index.html#L420-L424
[web]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/client/pet/animation/animation.ts#L160-L189
[set]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/host/sleep.ts#L60-L87
[wake]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/playback.js#L201-L235
[ended]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/playback.js#L296-L321
[click]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/input.js#L401-L418
[drag]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/input.js#L116-L123
[tick]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/events.js#L50-L102
[stop]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/events.js#L14-L48
[resume]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/playback.js#L327-L396
[release]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/input.js#L171-L176
[motion]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/motion.js#L11-L37
[ledger]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/host/plugin/session-watch.ts#L98-L114
[priority]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/host/work-status.ts#L149-L183
[events]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/host/work-status.ts#L59-L97
[bridge]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/host/plugin/work-status-bridge.ts#L18-L59
[settle]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/host/plugin/completion-settle.ts#L46-L90
[sleepTick]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/events.js#L389-L396
[thaw]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/runtime/electron-helper/sprite/playback.js#L163-L169
[tests]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.13/dsh-pet/src/client/pet/animation/animation.test.ts#L157-L279
