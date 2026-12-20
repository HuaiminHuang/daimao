# Issue tracker: GitHub

正式需求与工单维护在 [HuaiminHuang/daimao](https://github.com/HuaiminHuang/daimao/issues)。用 `gh` 操作。`.scratch/` 只保存本地草稿。发布需求时创建 Issue，追溯需求时读正文、评论和引用的版本文档，区分历史决定与当前要求。

**PRs as a request surface: no.** PR 用于评审实现。引用 `#编号` 时，先用 `gh pr view` 区分 PR 和 Issue，再沿提交或 PR 中的引用查需求。

## 读写

写入前运行 `gh repo view --json nameWithOwner` 核对目标。只向 `HuaiminHuang/daimao` 写入，不在参考仓库开工单。正文、评论与附件遵守[公开范围](../contributing.md#提交与合并)，只用合成示例和脱敏结果。

```sh
repo=HuaiminHuang/daimao
gh issue list -R "$repo" --state open --json number,title,labels
gh issue view "$n" -R "$repo" --json number,title,body,labels,comments
gh issue create -R "$repo" --title "$title" --body-file "$body"
gh issue comment "$n" -R "$repo" --body-file "$comment"
gh issue edit "$n" -R "$repo" --add-label "$label"
gh issue edit "$n" -R "$repo" --remove-label "$label"
gh issue close "$n" -R "$repo"
```

按需单独执行。`n` 为工单编号，`body` 和 `comment` 为已核对的正文文件路径。使用[分诊标签](triage-labels.md)；关闭前先评论说明处理结果，已关闭的工单用 `gh issue comment` 补充。

## 子工单与依赖

使用 `wayfinder` 时，按 `wayfinder:map` 查找主工单，沿子工单顺序选择未分配且无未关闭阻塞项的工作。认领时先用 `gh issue edit "$n" -R "$repo" --add-assignee @me`，完成后将决定与链接写回主工单。保留已有 `wayfinder:*` 分类。

优先使用 GitHub 原生关联。以下命令兼容缺少 `--parent` 或 `--blocked-by` 的 `gh`。`parent`、`child`、`blocker` 是工单编号；写入关联时取数字 `.id`。

```sh
child_id=$(gh api "repos/$repo/issues/$child" --jq .id)
gh api --method POST "repos/$repo/issues/$parent/sub_issues" -F sub_issue_id="$child_id"
blocker_id=$(gh api "repos/$repo/issues/$blocker" --jq .id)
gh api --method POST "repos/$repo/issues/$child/dependencies/blocked_by" -F issue_id="$blocker_id"
gh api "repos/$repo/issues/$child" --jq .issue_dependencies_summary.blocked_by
```

无法创建原生关联时，在子工单正文顶部写 `Part of #编号` 或 `Blocked by: #编号`，并在主工单的任务列表中链接子工单。查询缺少计数时逐条核对，所有阻塞项关闭后才能开始。
