# Daimao 呆猫

一只为 Linux 桌面设计的猫。独处时会发呆、追着空气看；绑定 **Codex 或 DeepSeek Harness（DSH）** 后，呆猫用动作告诉你：正在处理、忙着执行，还是需要你确认。

**当前阶段：设计评审。** 仓库收录产品方案、动作分镜、研究依据和验收场景，尚无可安装版本。

[整体方案](docs/design.md) · [动作提案](docs/reactions.md) · [协作地图](https://github.com/HuaiminHuang/daimao/issues/1) · [术语表](GLOSSARY.md)

## 第一版要做什么

- **固定角色，独立陪伴**：无需安装 AI 助手即可使用；优先验证 Linux 下的透明窗口、缩放、拖动和点击穿透。
- **一次绑定一个助手**：可在设置中选择独立模式、Codex 或 DSH。只观察任务状态，不代替用户审批。
- **看得懂的动作**：托腮表示处理，低位交替摆爪表示执行，抱爪停步表示等待。明确成功才举高双爪；无法得知总量时不显示百分比。

## 怎么参与

从[协作地图](https://github.com/HuaiminHuang/daimao/issues/1)选择一个问题，在对应议题下描述**使用场景、预期表现和判断依据**。有具体修改建议也可以提交文档 PR。

| 方向 | 可讨论的问题 | 阅读材料 |
|---|---|---|
| 角色表演 | [哪些表情适合日常？](https://github.com/HuaiminHuang/daimao/issues/10) | [四幕提案与唱跳 MV 时间码](docs/reactions.md) |
| 视觉质量 | [多大尺寸仍然清晰？](https://github.com/HuaiminHuang/daimao/issues/7) | [动作衔接与对照方法](docs/motion.md) |
| 会话选择 | [同一助手有多个会话时跟随谁？](https://github.com/HuaiminHuang/daimao/issues/6) | [设置与绑定](docs/design.md#设置草图) |
| 消息提示 | [收尾时怎样提示？](https://github.com/HuaiminHuang/daimao/issues/9) · [何时打断动作？](https://github.com/HuaiminHuang/daimao/issues/8) | [从信号到动作](docs/design.md#从信号到动作) |

反馈缩放效果时，请附窗口尺寸、系统缩放倍率和桌面环境。讨论事件顺序时，列出事件名即可，无需贴出私有会话内容。

## 设计依据

| 问题 | 调查 |
|---|---|
| 为什么换片顺畅不等于动作自然？ | [PC2005-cloud/dsh-pet v0.4.13 源码笔记](docs/research/playback.md) · [上游项目](https://github.com/PC2005-cloud/dsh-pet) |
| 旧版动作为什么清晰度不一？ | [源图、显示尺寸和换姿时序实测](docs/research/scale.md) |
| 哪些任务状态可以确认，哪些只能提示？ | [Codex 与 DSH 回调对照](docs/research/signals.md) |

## 参考与致谢

感谢 [PC2005-cloud/dsh-pet](https://github.com/PC2005-cloud/dsh-pet) 的公开实现与社区创作者的作品。呆猫是非官方设计项目，角色原型、模组、视频与动态表情见[来源索引](docs/research/character.md)。第三方素材仅链接供研究参考，未随仓库分发。
