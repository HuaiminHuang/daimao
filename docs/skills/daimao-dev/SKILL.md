---
name: daimao-dev
description: 检查呆猫 Linux 开发环境、运行离线 Codex 合成演示，或为改动选择按模块执行的测试。
disable-model-invocation: true
---

以下路径均相对于呆猫仓库根目录。先运行 `git status --short --branch`，读 `AGENTS.md`。

1. **环境检查**：按 `docs/development.md` 核对当前任务需要的工具和版本。列出缺项和对应安装步骤。仅在用户明确授权后安装系统包、配置助手或更改服务。
2. **启动验证**：运行 `python3 -IB scripts/adapter-demo codex`。按 `docs/adapters.md` 核对并行、短调用和收尾接力。涉及 DSH 时另跑 `python3 -IB scripts/adapter-demo dsh`，按单轮规则核对。
3. **修改验证**：按 `docs/testing.md` 选择直接覆盖改动的模块测试。GUI 自动化只用 Xvfb、私有 D-Bus 和临时配置；图形或母版依赖不齐时注明跳过项。交付代码前运行 `scripts/check-public`。
4. **报告**：分别列出通过、失败、跳过和仍需人工判断的项目。区分合成事件、原生客户端和真实桌面。公开结果只含合成示例。
