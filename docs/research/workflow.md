# 呆猫的提交、合并与发布

本文记录 V0.4 基线的选型依据。基线已通过 [PR #11](https://github.com/HuaiminHuang/daimao/pull/11) 合并并发布为 [v0.4.0](https://github.com/HuaiminHuang/daimao/releases/tag/v0.4.0)。V0.5 起的日常步骤见[贡献指南](../contributing.md)，提交前统一执行 [`scripts/check-public`](../../scripts/check-public)，选测条件见[测试说明](../testing.md)。

## V0.4 基线：必须先确认的边界

- **先交付 V0.4，再开始 V0.5。** 基线只收已完成的代码、清单、合成测试和文档。按[公开范围](../../README.md)逐项暂存，检查 `git diff --cached --name-status`、`git diff --cached --check` 和完整暂存差异，另核对二进制文件与提交署名。排除私人路径、账号、密钥、日志和真实客户端数据。[忽略规则](../../.gitignore)对[已跟踪文件无效](https://git-scm.com/docs/gitignore)。
- **未经授权不上传角色文件。** 母版、参考图、角色包、帧、图集及含角色的录屏均不得进入提交、PR 附件、CI 产物或 Release。公开验收只用[合成素材测试](../testing.md#只有公开源码)，跳过项单列。

## 依据与建议

本机安装的 Microsoft Python Environments 1.46.0 扩展含 [`run-pre-commit-checks`](https://github.com/microsoft/vscode-python-environments/blob/8604c95d6054d2409d5968b93fea913450fd4a3f/.github/skills/run-pre-commit-checks/SKILL.md)，本地说明与链接版本逐字节一致。其强制 lint、类型检查和单测的 npm 命令仅适用于该扩展。未发现 Microsoft 或 GitHub 官方通用 Git 流程技能。以下为本仓库建议，分支前缀、提交格式和合并方式均属项目选择。

1. **提交前**：从 `main` 切 `release/v0.4` 短分支。按[现有配置](../../ruff.toml)运行 `ruff check .`，再跑[三组公开测试](../testing.md#只有公开源码)：Python、Node 和动作工具。每次提交完成一个可独立回退的改动，标题用中文说明结果，例如「补齐 V0.4 桌宠安装与卸载测试」。[GitHub Flow](https://github.com/github/docs/blob/92b5c4d58ad626ce9babb7aef4e37f687f76f1ca/content/get-started/using-github/github-flow.md)
2. **合并**：PR 指向 `main`，写明问题、范围、关联 Issue、验证结果与跳过项。解决评审意见并通过必需检查后合并；单一主题可 squash，基线若已拆成独立提交则保留历史。合并后删除短分支。[Microsoft 分支指南](https://learn.microsoft.com/en-us/azure/devops/repos/git/git-branching-guidance?view=azure-devops) · [PR 指南](https://learn.microsoft.com/en-us/azure/devops/repos/git/pull-requests?view=azure-devops)
3. **发布**：在 `main` 验证通过的合并结果上标记 `v0.4.0`，发布说明注明源码范围与素材限制。确认交付后再从该基线切 `feature/v0.5-主题`。仅在并行维护旧版时保留发布分支；通用修复先入主线，再按需回移。[Microsoft 发布流程](https://learn.microsoft.com/en-us/devops/develop/how-microsoft-develops-devops#release-branches) · [GitHub Release 与标签](https://github.com/github/docs/blob/92b5c4d58ad626ce9babb7aef4e37f687f76f1ca/content/repositories/releasing-projects-on-github/about-releases.md)

## GitHub Actions 建议

在目标为 `main` 的 `pull_request` 和推送到 `main` 的 `push` 上运行相同公开检查。使用 GitHub 托管的 Linux runner，配置 `permissions: contents: read`、checkout 的 `persist-credentials: false`，不注入私密凭据，不用 `pull_request_target` 执行 PR 代码。[工作流语法](https://github.com/github/docs/blob/92b5c4d58ad626ce9babb7aef4e37f687f76f1ca/content/actions/reference/workflows-and-actions/workflow-syntax.md) · [安全指南](https://github.com/github/docs/blob/92b5c4d58ad626ce9babb7aef4e37f687f76f1ca/content/actions/reference/security/secure-use.md) · [checkout 权限](https://github.com/actions/checkout/blob/3d3c42e5aac5ba805825da76410c181273ba90b1/README.md#recommended-permissions)

以下版本已从官方仓库核对发布标签、提交及 `action.yml`。[仓库 CI](../../.github/workflows/ci.yml) 使用完整提交 SHA。在 V0.5 的编码器修复中，[PR 检查](https://github.com/HuaiminHuang/daimao/actions/runs/50554203055)和[合并后的主分支检查](https://github.com/HuaiminHuang/daimao/actions/runs/50554530079)均通过。后续更新需重新验证目标提交。

| 固定引用 | 官方定义 |
| --- | --- |
| `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` | [v7.0.1](https://github.com/actions/checkout/blob/3d3c42e5aac5ba805825da76410c181273ba90b1/action.yml) |
| `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` | [v7.1.0](https://github.com/actions/setup-python/blob/6d4fd22b20465ccc0f7354476588e8df7c9ca0e0/action.yml) |
| `actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce` | [v7.2.0](https://github.com/actions/setup-node/blob/8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce/action.yml) |
