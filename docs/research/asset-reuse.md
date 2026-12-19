# 呆猫素材能在哪些宿主复用？

2026-12-18 调研，12 月 19 日更新：**角色制作已选定 Blender 长期母版。** V0.4 用 [GTK 独立窗口](../gtk-checks.md)显示完整动作，另为 [dsh-pet](../viewer.md)、[DSH 窗口内 UI](../dsh-ui.md)、[Codex 终端](../pet.md)和[桌面 Mini](../codex-desktop.md)分别导出。以下保留历史包调查和选型依据。

## 手头已经有的材料

本地 `tiki-pet-2.0/originals/呆猫-dsh-pet动画包.zip` 内含 `pet/kit-t-config.json` 和 `pet/kit-t-animation/`。按 [dsh-pet v0.4.14 的角色包结构][pack]检查：

- 配置引用 25 个不同的动画名，均能找到同名 WebM。与本地 `cache/` 逐个比对，25 个文件字节相同。用 `ffprobe` 读取视频流，都是 512×288、24 fps、VP9；用 FFmpeg 指定 `libvpx-vp9` 解码，`alphaextract` 提取的每段首帧均有 0 和 255 两种端点。
- 对压缩包中配置的 `animations` 和 `animationWeights` 分别运行[上游 `animationsValid`、`weightsValid`][validate]，两者均返回 `true`。这是字段检查，未在真实宿主加载，未验证桌面交互或事件回放。
- 历史包的 `working` 仍为已取消的动作。试装副本应先替换该槽并移除旧文件。原包缺少圆爪版播放器运行时的头身变形；[呼吸](scale.md)实测角色仅高 187–188 像素。可用它测试加载、透明和点击，不能拿它决定新角色的画质上限。
- 素材与人物授权单独核实。上游[软件许可][license]要求复制或分发实质性代码时保留版权和许可声明。它无法证明对[第三方角色](character.md)及衍生素材有分发权。历史包、第三方模型和私有工程均不随这份笔记分发。

## 同一套桌面动画，三个运行选项

| 选项 | 借用上游的部分 | 尚需实现或验证 |
|---|---|---|
| 独立陪伴 | [Linux 独立模式][linux]自带 Electron 和本机服务，无需 DSH。隐藏默认宠物，启用呆猫。 | 本机 Wayland 已有 XWayland；实测置顶、点击穿透、拖动和高 DPI。核查[固定命中区和脚线][hit]，尤其是头部与透明边距。 |
| 绑定 DSH | DSH 插件接收会话事件，按[六档][states]选片：思考、执行、工具返回、等批准、成功、错误。 | 验证多会话取舍、播到一半收到批准请求时的衔接。同一状态只有一个非终态候选时，[上游循环整片][switch]，不会自动识别进入、循环和退出。 |
| 绑定 Codex，仍显示 Linux 浮窗 | 独立模式用同一个角色包；[上游控制台][demo]有外部状态示例。 | [Codex 观察器](signals.md)选定会话、合并事件，向本机 `POST /dsh-pet-7340/work-status` 发送如 `{"state":"working","task":null}`，结束或解绑用 `DELETE` 清空。`Stop` 可能续跑，不发成功。 |

[外部接口][api]仅有一个外部状态槽，最后写入生效；没有会话仲裁和自动过期。省略 `task` 会保留旧文案，应显式清空。它会和 DSH 内部状态竞争，所以绑定 Codex 时建议使用[没有 DSH 会话订阅的独立模式][ctx]，避免两个来源同时驱动。外层还需处理切换绑定、进程退出和过期状态。接口[只监听本机且无鉴权][http]，不转发公网，不传提示词、命令行或文件内容。

## 另一个目标：直接出现在 Codex 的 `/pets` 中

本机 Codex CLI 0.177.4 从 [`$CODEX_HOME/pets/<id>/pet.json`][manifest] 读取清单。默认图片 `spritesheet.webp`，也可指定 `spritesheetPath`。[总尺寸校验][dims]固定为 1536×1872；[默认网格][grid]为 8 列 × 9 行，每格 192×208。自定义网格仍须精确覆盖整张图。不要直接交付其他客户端的扩展图集。

例如，1 秒 24 帧的执行循环，WebM 可以保留全部帧；CLI [默认 `running` 只取 6 帧][tracks]，需要挑选左右脚落地、重心经过中间等关键姿势，再看实际节奏。`running`、`waiting`、`failed` 会循环，不能照搬只演一次的失败动作。另有左右移动、挥爪、跳跃等默认行。终端宠物[只呈现当前会话且依赖终端图形协议][pets]。若只需要 Linux 桌面联动，可跳过这套导出。

## 值得长期保存什么

1. **制作工程**：有权使用的模型、骨架、权重、表情、材质与贴图、相机、灯光、色彩管理、Blender 版本和每个动作的 Action。另记动作帧率、落脚帧、可切换帧和循环区间。用独立副本测试改动，避免换材质时把所有动作一起改坏。
2. **中间帧**：统一相机和基准脚线的透明 PNG 序列。画面要给举爪和跳跃留空间，禁止逐帧自动居中。渲染自带透明通道，可省去[上游绿幕制作流程][make]中的抠像。对照[显示尺寸](../motion.md#5-怎样评审清晰度)按角色实际像素量验收。
3. **发布文件**：dsh-pet 采用透明 VP9 WebM 和配置，按[16:9 桌面容器][stage]构图；Codex CLI 另行采样排图。只调整事件映射时改配置或观察器；改动作时重出受影响的片段和图集；改骨架、脸型或材质时对全部动作复检。

首轮只测待机、候选踏步循环、抱爪等待。让等待请求分别落在左脚着地、右脚悬空、两脚并拢三个时刻，记录提示延迟和换片跳动。若上游直接切片已能接受，继续维护角色包和适配层；若脚滑或跳姿明显，再评估最小播放器改动。另见 [Blender 辅助工具与检查方法](blender-tools.md)。

[pack]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/CONFIG.md#L60-L137
[validate]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/dsh-pet/src/host/config/validate.ts#L24-L113
[license]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/LICENSE
[linux]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/INSTALL.md#L67-L96
[hit]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/dsh-pet/runtime/electron-helper/pointer-target.js#L11-L42
[states]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/dsh-pet/src/shared/work-status.ts#L9-L21
[switch]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/dsh-pet/runtime/electron-helper/events.js#L48-L102
[demo]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/tools/api-tester.html#L1437-L1499
[api]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/dsh-pet/src/host/routes/state.ts#L107-L152
[ctx]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/dsh-pet/src/standalone/context.ts#L144-L154
[http]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/API.md#L1-L10
[manifest]: https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/tui/src/pets/model.rs#L185-L201
[dims]: https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/tui/src/pets/model.rs#L266-L358
[grid]: https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/tui/src/pets/catalog.rs#L10-L15
[tracks]: https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/tui/src/pets/model.rs#L477-L584
[pets]: https://developers.openai.com/codex/pets
[make]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/MAKE-YOUR-OWN-PET.md
[stage]: https://github.com/PC2005-cloud/dsh-pet/blob/v0.4.14/dsh-pet/runtime/electron-helper/index.html#L40-L50
