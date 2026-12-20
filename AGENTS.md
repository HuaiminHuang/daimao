# 呆猫协作入口

先用 `git status --short --branch` 确认工作区。根据本次改动选择入口：

- **任务、窗口、皮肤或常驻**：[显示与会话](docs/design.md)、[任务面板](docs/preferences.md)。任务文字立即更新，动画在允许的姿势切换。GTK 与 DSH 内嵌版共用 `daimao/motion.py` 的切点规则。
- **新助手、回调或插件**：[适配器指南](docs/adapters.md)、[本机协议](docs/protocol.md)。用 `python3 -IB scripts/adapter-demo codex` 或 `dsh` 复现轮次。首个有效请求锁定一轮；保持事件最小化，不转发会话正文。
- **动作、道具或镜头**：[动作模块](docs/animation.md)、[母版流程](blender/README.md)。先跑对应的 `tests/blender/test_*.py`。母版重建使用独立空目录，单卡机器一次只运行一个受限 Blender 作业。缺少母版时只报告实际跑过的合成测试。
- **图集、升级或回退**：[版本约定](docs/versions.md)、[入口索引](docs/index.md)。保留历史清单，用临时 HOME 验证新装、重复安装、受管更新、自定义内容保护和撤销。

测试按模块放在 `tests/` 的子目录，共用样本可留在 `tests/`。运行 `scripts/check-public`，按[测试说明](docs/testing.md)补跑受影响的选测。GUI 自动化使用隔离显示与测试配置。交付时列出通过、跳过和仍需人工确认的部分。

提交和发布遵循[贡献指南](docs/contributing.md)。仅暂存本次涉及的公开文件。角色素材、参考片、母版、截图、个人路径、配置与凭据留在本地；公开说明使用原创示意图和合成数据。

## Agent skills

### Issue tracker

需求、工单、依赖和评审追溯使用 GitHub Issues。见[操作约定](docs/agents/issue-tracker.md)。

### Triage labels

分诊、流转和关闭工单时使用[标签表](docs/agents/triage-labels.md)。

### Domain docs

探索、命名或重构前，按[领域文档](docs/agents/domain.md)核对术语与决策。
