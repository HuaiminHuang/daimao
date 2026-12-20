# 参与呆猫开发

开始前先看[设计边界](design.md)。新接入一个助手时，请先读[适配器接入指南](adapters.md)和[本机事件协议](protocol.md)。编排表演见[动作模块](animation.md)。安装与打包变更见[版本约定](versions.md)。其他入口见[指南目录](index.md)。

## 提交与合并

采用 [GitHub Flow](https://docs.github.com/en/get-started/using-github/github-flow)：从最新 `main` 创建短分支，如 `fix/session-timeout`，一个分支和 PR 只解决一个问题。提交和 PR 标题采用[约定式提交](https://www.conventionalcommits.org/zh-hans/v1.0.0/)：`类型(可选范围): 中文摘要`，例如 `fix(session): 解除绑定后恢复独立模式`。常用类型有 `feat`、`fix`、`docs`、`test`、`ci`。

1. 逐项暂存，核对 `git diff --cached --check`、`git diff --cached` 和公开署名，再运行下方公开检查。`python3 -IB scripts/public_files.py` 从索引检查路径、普通文件类型、大小、文本和常见凭据模式。它无法识别全部私人内容，也不会检查已经删除的历史文件，推送前请复核分支上的每个提交。
2. PR 指向 `main`，关联 Issue，说明改动前后的可复现结果、跳过项、影响范围与回退方式。请勿提交私人路径、账号、会话、密钥或完整日志。未经授权不得上传角色文件、母版、图集、截图或录屏，Issue 和 PR 附件也适用。
3. 处理评审意见并等检查通过后，将单一主题整理成一个提交。可使用 **Squash and merge**；如需保留已核验的公开署名，可在 `main` 未前进时快进至已通过检查的同一提交。确认 PR 状态为已合并，再删除短分支。参见 [Microsoft 分支指南](https://learn.microsoft.com/en-us/azure/devops/repos/git/git-branching-guidance?view=azure-devops)和[流程依据](research/workflow.md)。

## 公开检查依赖

- Linux、Bash、Git、Python 3.10+、PyYAML 和支持 WebP 的 Pillow；临时目录需支持硬链接和 Unix 套接字。
- Ruff、Microsoft Pyright、Node.js 22+ 与 npm。Pyright 按 Python 3.10 检查 `daimao`、`scripts`、`tests` 根目录及 `tests/adapters`、`tests/desktop`、`tests/release` 下的 Python 文件；`tests/blender` 仅检查启动器测试 `test_studio.py`。保留缺失导入诊断；GTK、GI、Cairo 等动态绑定和终端选测依赖 `pexpect` 的例外仅限对应导入行。
- `ffmpeg`（支持 `libvpx-vp9`）和 `ffprobe`。CI 使用 Ubuntu 24.04 的 `ffmpeg` 软件包。已有两者时，在仓库根目录执行以下命令，临时安装其余检查工具：

```bash
tools="$(mktemp -d)/check"
scripts/setup-check "$tools"
export PATH="$tools/venv/bin:$tools/node_modules/.bin:$PATH"
scripts/check-public
```

[`scripts/setup-check`](../scripts/setup-check) 与 CI 共用，联网安装[固定版本的 Python 检查依赖](../requirements/check.txt)和 Pyright。默认用 `python3 -m venv`；系统缺少 `ensurepip` 时可用已有的 `uv`。目标目录不得已存在。脚本不写入项目、系统 Python 或助手配置。已安装时只需重新设置 `PATH`，删除自建的临时目录即可移除这套工具。实际运行桌宠仍使用[系统 GTK 环境](development.md#准备开发和检查工具)。

`scripts/check-public` 使用临时 `HOME` 和清空选测开关的环境，依次运行 Ruff、Pyright、Python 测试（含合成媒体）和 Node 测试。缺少依赖会报错；任一组失败，脚本在收集各组结果后返回非零。日志中的 `skipped` 是未执行项，不能计入通过数。公开检查无需登录、真实宿主、Blender 或角色素材。分组命令和选测条件见[测试说明](testing.md)。

[CI](../.github/workflows/ci.yml) 在面向 `main` 的 PR 和推送到 `main` 时运行同一入口。依赖更新由 Dependabot 每周仅检查 GitHub Actions；合并更新前核对官方版本和完整提交 SHA。

## 发布与回退

1. 在 PR 中核对 `bin/daimao --version`、包内清单、安装显示名、演示命令和文档。分别检查旧版素材可用、新版独有动作正确过滤、受管入口升级和回退，记录[分组实测](testing.md)的环境与跳过原因。
2. 合并后再次确认远端 `main` 指向预期提交、公开检查成功，版本标签尚未占用。使用带注释的 `v主.次.修订` 标签，只推送该标签。核对标签解析出的提交与已验证的 `main` 一致。
3. 在 GitHub Release 说明中列出本版用户可见变化、依赖、素材要求、已知限制和回退步骤。发布后核对源码链接、目标提交、草稿和预发布状态、附件列表。若有问题，提交修正并发布新修订，保留旧标签。
4. 本地冻结母版、制作源码及各自摘要，按版本分目录保存。升级前备份配置与受管入口，在隔离目录演练撤销和重装。回退时先退出活动窗口，选旧版素材，必要时切换到匹配的源码标签再重建客户端入口。
