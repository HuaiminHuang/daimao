# 呆猫使用与开发指南

选择你要看的窗口。**独立桌宠**能播放完整动作库；助手内置的伙伴有各自的格式和时序。[下载对应素材](downloads.md)前请阅读[非商业使用条款](../ASSETS.md)。只有源码也能[模拟任务事件](adapters.md#十秒钟跑通接收端)和[运行公开测试](testing.md#只有公开源码)。

已经在用 V0.4 或 V0.5？按[升级与回退清单](versions.md#升级或临时回退)逐个更新已安装的入口。

## 在哪里看

| 入口 | 需要的素材 | 指南 |
|---|---|---|
| Linux 高清桌宠 | 768×768 透明 PNG 和清单 | [启动与菜单](desktop.md) · [任务面板](preferences.md) · [拖拽弹跳](bounce.md) · [全部点播动作](reactions.md) |
| 独立桌宠跟随一个助手 | 同上，另需事件发送端 | [Codex Hooks](codex.md) · [DSH 观察器](dsh.md) |
| Codex 内置伙伴 | 终端 V1 或桌面 Mini V3 图集 | [终端 `/pets`](pet.md) · [桌面 Mini](codex-desktop.md) |
| DeepSeek Harness 窗口内 | DSH 专用图集和 `dsh-ui` 插件 | [安装与撤销](dsh-install.md) · [Web](dsh-ui.md) · [Linux Desktop](dsh-desktop.md) |
| 离线评审与第三方 dsh-pet | 透明 WebM 及相应入口 | [逐帧、串播与打包](viewer.md) |

## 开发与维护

| 要做什么 | 阅读顺序 |
|---|---|
| 第一次开发、运行合成示例或配置 OpenCode | [开发环境与可选技能](development.md) |
| 理解架构、状态与隐私 | [仓库结构与依赖](design.md#仓库结构与依赖) → [术语表](../GLOSSARY.md) → [协议](protocol.md) |
| 接入另一个助手 | [适配器和双来源演示](adapters.md) → [测试条件](testing.md) |
| 编排一段表演 | [造型与动作设计](motion.md) → [动作模块](animation.md) → [Blender 工作区](../blender/README.md) |
| 打包或升级 | [版本与依赖](versions.md) → [GTK 验收](gtk-checks.md) → [宿主与媒体测试](testing.md) |
| 提交或发布源码 | [贡献指南](contributing.md) · [代理入口](../AGENTS.md) · [协作地图](https://github.com/HuaiminHuang/daimao/issues/1) |

## 研究记录

- 造型和表演：[来源索引](research/character.md)、[逐片动作观察](research/motion-v05.md)、[补充检索与去重](research/motion-discovery.md)。
- 制作和播放：[Blender 工具](research/blender-tools.md)、[旧版清晰度](research/scale.md)、[素材与授权](research/asset-reuse.md)、[dsh-pet 源码笔记](research/playback.md)。
- 宿主事件与协作：[回调对照](research/signals.md)、[开发流程依据](research/workflow.md)、[GitHub 项目架构对照](research/repository-architecture.md)。
