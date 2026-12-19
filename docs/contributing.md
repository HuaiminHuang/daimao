# 参与呆猫开发

开始前先看[设计边界](design.md)。新接入一个助手时，请先读[适配器接入指南](adapters.md)和[本机事件协议](protocol.md)。

## 提交与合并

采用 [GitHub Flow](https://docs.github.com/en/get-started/using-github/github-flow)：从最新 `main` 创建短分支，如 `fix/session-timeout`，一个分支和 PR 只解决一个问题。提交和 PR 标题采用[约定式提交](https://www.conventionalcommits.org/zh-hans/v1.0.0/)：`类型(可选范围): 中文摘要`，例如 `fix(session): 解除绑定后恢复独立模式`。常用类型有 `feat`、`fix`、`docs`、`test`、`ci`。

1. 逐项暂存，核对 `git diff --cached --check`、`git diff --cached` 和公开署名，再运行下方公开检查。`python3 -IB scripts/public_files.py` 从索引检查路径、普通文件类型、大小、文本和常见凭据模式。它无法识别全部私人内容，也不会检查已经删除的历史文件，推送前请复核分支上的每个提交。
2. PR 指向 `main`，关联 Issue，说明改动前后的可复现结果、跳过项、影响范围与回退方式。请勿提交私人路径、账号、会话、密钥或完整日志。未经授权不得上传角色文件、母版、图集、截图或录屏，Issue 和 PR 附件也适用。
3. 处理评审意见并等检查通过后，将单一主题整理成一个提交。可使用 **Squash and merge**；如需保留已核验的公开署名，可在 `main` 未前进时快进至已通过检查的同一提交。确认 PR 状态为已合并，再删除短分支。参见 [Microsoft 分支指南](https://learn.microsoft.com/en-us/azure/devops/repos/git/git-branching-guidance?view=azure-devops)和[流程依据](research/workflow.md)。

## 公开检查依赖

- Linux、Bash、Git、Python 3.10+、PyYAML 和支持 WebP 的 Pillow；临时目录需支持硬链接和 Unix 套接字。
- Ruff、Microsoft Pyright、Node.js 22+ 与 npm。Pyright 按 Python 3.10 检查 `daimao`，保留缺失导入诊断。GTK、GI 和 Cairo 仅供桌面运行时使用，动态绑定的例外应限于具体导入行。
- `ffmpeg`（支持 `libvpx-vp9`）和 `ffprobe`。CI 使用 Ubuntu 24.04 的 `ffmpeg` 软件包。已有两者时，在仓库根目录执行以下命令，临时安装其余检查工具：

```bash
tools=$(mktemp -d)
python3 -m venv "$tools/venv"
source "$tools/venv/bin/activate"
python -m pip install --only-binary=:all: ruff==0.17.5 Pillow==12.1.1 PyYAML==6.0.3
npm install --prefix "$tools" --ignore-scripts --no-audit --no-fund pyright@1.1.414
export PATH="$tools/node_modules/.bin:$PATH"
scripts/check-public
```

`scripts/check-public` 使用临时 `HOME` 和清空选测开关的环境，依次运行 Ruff、Pyright、Python 主套件、合成媒体测试和 Node 测试。缺少依赖会报错；任一组失败，脚本在收集各组结果后返回非零。日志中的 `skipped` 是未执行项，不能计入通过数。公开检查无需登录、真实宿主、Blender 或角色素材。分组命令和选测条件见[测试说明](testing.md)。

[CI](../.github/workflows/ci.yml) 在面向 `main` 的 PR 和推送到 `main` 时运行同一入口。依赖更新由 Dependabot 每周仅检查 GitHub Actions；合并更新前核对官方版本和完整提交 SHA。
