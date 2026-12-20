# 呆猫 Linux 桌宠 · 实现与设计边界

呆猫可以独立陪伴，也可以提示助手的工作阶段、需要用户处理的交互和本轮结果。回复问题、审批、取消和重试都在助手中完成。桌宠不向助手发送决定，也不根据工具数量或等待时间推算进度。

## 仓库结构与依赖

从 [`bin/daimao`](../bin/daimao) 进入[命令分派](../daimao/__main__.py)。`run` 启动桌宠，`check` 校验素材，`install`、`status`、`uninstall` 按目标加载安装代码。比如 `status codex` 只需 Python 标准库，不加载 DSH、桌宠播放器或 GTK。

下图实线表示代码依赖，虚线表示跨进程传递的数据。

```mermaid
flowchart TD
    CLI["bin/daimao → daimao/__main__.py"] --> GTK["desktop.py · panel/"]
    CLI --> Hosts["daimao/adapters/ 宿主安装与回调"]
    CLI --> Album["assets.py · release.py"]
    GTK --> Core["turn.py · state.py · motion.py"]
    GTK --> Album
    GTK --> Socket["listener.py"]
    Socket --> Core
    Hosts -. Codex 事件 .-> Socket
    JS["adapters/dsh/ 宿主 JS"] -. DSH 事件 .-> Socket
    Hosts -->|仅 DSH 内嵌版生成转场表| Core
    Hosts --> Format["daimao/contracts/ 共享格式"]
    Core --> Format
    Album --> Format
    Studio["blender/ 制作与导出"] --> Format
    Studio --> Album
    Studio -. 清单与 PNG .-> Album
```

| 改动位置 | 放什么 | 怎样验证 |
|---|---|---|
| `daimao/` 主程序 | `turn` 跟踪一轮，`state` 汇总会话，`reactions` 选反馈，`motion` 控制切点，`idle_draw` 管待机抽样。`bounce` 单独计算轨迹。以上模块均可脱离桌面运行。 | `tests/desktop/` 下的状态、动作和物理测试 |
| `daimao/desktop.py`、`desktop_stage.py`、`panel/` | GTK 窗口、绘制和输入；面板按窗口、会话列表、行为编辑和共用控件拆开。面板从现有桌宠取得状态，不启动助手。 | [隔离显示测试](testing.md#选测独立桌宠) |
| `daimao/adapters/`、根目录 `adapters/` | 前者是 Python 回调与安装代码；后者是 DSH 要加载的 JS 和补丁。顶层 `daimao/codex.py` 等旧入口保留给已安装命令。 | `tests/adapters/`，先用[合成事件](adapters.md)验证 |
| `blender/motion/` | 制作、导出与离线评审。`daimao/contracts/animation.py` 共享帧号、名称和节拍，`contracts/codex.py` 共享图集元数据。版本清单在 `daimao/albums/`。导出工具不导入安装器，运行时不导入 `bpy`。 | `tests/blender/`，母版和宿主按需选测 |
| `scripts/`、`.github/workflows/` | 开发环境与公开检查。 | `tests/release/`，包括安装、升级和代码依赖 |

新增模块时，先用 `python3 -B -m unittest tests/release/test_architecture.py` 核对方向。这个[独立测试](../tests/release/test_architecture.py)检查直接导入，并在不加载第三方包的进程里读取偏好、查询 Codex 安装状态。动态加载与真实宿主行为另用集成测试验证。设计参考见[GitHub 项目对照](research/repository-architecture.md)。

## 选择显示位置

| 入口 | 状态来自哪里 | 多会话时跟随谁 |
|---|---|---|
| 独立 GTK 窗口 | 右键「任务来源」选择独立陪伴、Codex 或 DSH；后两者经[本机协议](protocol.md)接收事件 | Codex 汇总多个会话，DSH 锁定最先开始的一轮。切换前台窗口不改变跟踪状态 |
| DSH Web / Linux Desktop 窗口内 | `dsh-ui` 从宿主会话插槽取状态，在窗口右下角绘制 | 跟随主视图保留的会话；欢迎页或无状态时空闲 |
| Codex 内置伙伴 | [终端 `/pets`](pet.md) 或[桌面版 Mini](codex-desktop.md) 使用安装的角色图集 | 由 Codex 宿主管理，独立于 [Hooks](codex.md) |

独立桌宠和 DSH 窗口内显示可并用。例如桌宠已经跟随会话 A，用户在 DSH 切到 B 回答问题，窗口里的猫可显示等待，桌宠仍显示 A 的工具活动。安装、退出和保留用户配置的范围见 [DSH 接入](dsh-install.md)。

## 从事件到提示

新增 Harness 可以先[用合成事件跑通适配器](adapters.md)，验证首包、会话竞争、长短工具调用和收尾动作。

`daimao/listener.py` 校验本机连接与报文边界，`daimao/turn.py` 的 `valid_event` 校验字段，`Tracker` 维护当前来源、轮次和未决项。`daimao/state.py` 的 `CodexSessions` 汇总每个 Codex 会话的状态，`daimao/desktop.py` 据此更新文字和动作目标。右键菜单中的「等待首个事件」和「已收到事件」只反映本次绑定的收包情况，安静期间没有心跳可判断是否断线。

| 观察到的事实 | 独立桌宠提示 | 如何恢复 |
|---|---|---|
| 开始一轮或有模型、步骤等活动 | 处理中 | 有活动工具时转为「正在执行」；最后一个工具结束后继续处理 |
| DSH 提出审批 | 需要确认 | 对应裁决解除该项，自动裁决也可能很快解除 |
| DSH 调用 `ask_user_question` | 等待回答 | 对应结果解除该项；若还有审批，先显示审批 |
| Codex `PermissionRequest` | 可能需要确认 | 弱信号会淡出，后续活动可提前清除 |
| Codex 当前模型请求失败，且没有活动工具或确认提示 | 本次请求失败 | 单次尝试的提示；重试可继续处理，2.5 秒无新活动后该会话回到空闲 |
| Codex `Stop` | 可跳转时显示「#编号 收尾 ↗」，否则提示「收尾中，结果未知」 | 允许本轮继续，不推断成功 |
| DSH 明确正常结束或报告错误、受阻、令牌上限 | 本轮已完成 / 本轮出错 | 释放轮次；正常结束只说明本轮完成 |
| 中断、结果不明或活动会话销毁 | 已中断 / 状态未知 | 释放轮次，不补播旧结果 |

同一轮的并行调用分别配对，等待优先于执行。当前会话的新一轮可以替换缺少终态的旧轮。Codex 每个会话独立计时，优先显示可能需要确认、正在执行、处理中；一轮收尾时其余工作继续。任务面板可按需从[本机索引读取标题和开头](codex.md#信号和限制)，不参与动作调度。DSH 在锁释放后可由其他会话接管。静默过久会解除等待。切换来源清空会话和最近记录，切回独立陪伴或退出会关闭监听。具体规则见[协议](protocol.md)和 [DSH 映射](dsh.md)。

窗口内 UI 单独使用 DSH 的 `pendingInteraction` 表示等待，问答和审批共用这一状态。仅在观察到同一轮运行、随后明确关闭时显示相应结果，打开历史会话不会重演完成。两条路径都无需复制任务正文来驱动角色。

## 桌面交互与播放

`bin/daimao run` 首次默认独立陪伴。同一桌面会话再次启动可控制已有窗口，省略 `--source` 时保留原来源。更换素材目录需先退出。左键轻触、悬停或拖动角色，右键可切换来源、调整大小、空闲时点播或退出。缩放以脚底为锚点，移动受显示器工作区约束。窗口不接收键盘焦点，透明区域和普通提示允许点击穿透。带 ↗ 的收尾提示可点击[打开对应会话](preferences.md#查看和打开-codex-会话)。

Linux 桌面使用 GTK 3、Cairo 和 X11/XWayland。Blender 母版用于制作素材，运行时读取本地清单和透明 PNG，按显示尺寸与倍率缓存画面。文字按状态刷新，动作由 `daimao/motion.py` 选择合适的切换点；短工具可能已经结束，画面无需追播所有中间状态。窗口内 UI 使用安装时嵌入的 WebP 和从同一套切换规则生成的播放表。

角色制作见 [Blender 工作区](../blender/README.md)，动作与衔接见[动作说明](motion.md)，桌面验证见 [GTK 检查](gtk-checks.md)。模型和闲置表演可独立更新，任务事实与协议不依赖具体姿势。
