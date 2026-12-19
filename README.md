# Daimao 呆猫

呆猫是 Linux 桌宠。它能独自待在桌面上，也能跟随 **Codex 或 DeepSeek Harness（DSH）**，用动作和短提示告诉你：正在处理、忙着执行，还是需要确认。

> **仅克隆仓库无法显示呆猫。** 公开内容为代码、动作清单、测试和文档。受第三方素材授权限制，暂不分发角色包、图集或 Blender 母版；仓库也不含私人凭据。没有素材可直接[运行合成数据测试](docs/testing.md)。

**V0.4** 采用独立圆球爪。[Blender 母版](blender/README.md)的[单段动作](blender/motion/manifest.json)共 43 段、2686 帧。母版、独立桌宠和 DSH 窗口内动画按 30 fps 制作或播放。独立桌宠空闲时会侧耳听、揉眼睛或举起狗尾巴草。点播「摇狗尾巴草」时，呆猫会面向你摇上 5 秒。出错时它会垂下耳朵，歪头抬眼，双爪留在低处。

**在 Codex 旁看高清动作**：安装下方独立桌宠后，选「跟随 Codex（高清大图）」或执行 `bin/daimao run --source codex --size 280`。完整动作来自 768×768 原帧，任务联动需要[自行核对并信任 Hooks](docs/codex.md)。Codex 内置伙伴使用另一套[固定图集](docs/codex-desktop.md#为什么和播放器不同)，单格 192×208，时序由客户端控制，放大后能看到像素台阶。

## 运行独立桌宠

需要 Linux 的 X11 或 XWayland 桌面、Python 3.10+、GTK 3、PyGObject、PyCairo、GI 的 Cairo 绑定、Pillow 和中文字体。`bin/daimao` 使用 `/usr/bin/python3 -I`，请确保系统 Python 能加载这些依赖。无需安装 Blender 或 AI 助手。

自备有权使用的 V0.4 素材，根目录应包含 `manifest.json` 和 `frames/动作名/0001.png` 起的完整 768×768 RGBA 序列。在仓库根目录执行：

```sh
export DAIMAO_ASSETS="/绝对路径/到/v0.4"
bin/daimao check --full
bin/daimao run --size 240
```

`check --full` 逐帧解码并检查透明度和边界。也可在 `check`、`run` 或安装命令后指定 `--assets 目录`。未指定时依次使用 `DAIMAO_ASSETS`、已有的 `${XDG_DATA_HOME:-$HOME/.local/share}/daimao/v0.4`、仓库内 `blender/local/v0.4`。

- **左键**轻点摸头，按住拖动；指针停在脸旁会触发偷看。透明区域和提示文字允许点击穿透。
- **右键**选「任务来源」（独立陪伴、Codex、DSH）、「显示大小」（140、180、240、280、320、384 px）、空闲时的「点播动作」或「退出呆猫」。
- 首次启动默认独立陪伴。同一桌面会话再运行 `bin/daimao run --play Foxtail` 可向现有窗口点播，省略 `--source` 保留当前来源。换素材前先退出。详见[动作与点播参数](docs/reactions.md)。

### 安装到应用菜单

保持上面的素材路径，以当前用户运行：

```sh
bin/daimao install desktop
bin/daimao status desktop
```

从应用菜单搜索「呆猫」。安装器写入用户数据目录的 `applications/daimao.desktop`，并将 `~/.local/bin/daimao` 链接到仓库启动器。它不复制源码或素材，也不开启自启动。菜单记录素材绝对路径；命令行仍按上述规则查找。**保留仓库和素材目录**，移走前用同一解释器和素材路径运行 `bin/daimao uninstall desktop`，只移除受管入口。

## 接入助手

| 想在哪里看到呆猫 | 安装与使用 |
|---|---|
| Codex GUI · [桌面版 Mini](docs/codex-desktop.md) | `bin/daimao install mini` 安装 17 行 V3 图集。在「迷你界面和智能伙伴」中刷新，选中「我呆呆的猫 V0.4」并显示 Mini。 |
| Codex CLI · [终端 `/pets`](docs/pet.md) | `bin/daimao install pet` 安装 9 行 V1 图集，终端内用 `/pets` 选中「我呆呆的猫 V0.4」。两处内置伙伴均无需 Hooks 或 GTK。 |
| 独立桌宠跟随 [Codex Hooks](docs/codex.md) | `bin/daimao install codex`，重启 Codex，在 `/hooks` 核对并手动信任，再用 `bin/daimao run --source codex`。 |
| DSH GUI · [Web](docs/dsh-ui.md) / [Linux Desktop](docs/dsh-desktop.md) | Web 安装 `dsh-ui` 后用 `bin/daimao dsh-web` 启动；Desktop 需本机构建，使用[独立入口](docs/dsh-install.md)。窗口内跟随主视图。 |
| 独立桌宠跟随 [DSH Observer](docs/dsh.md) | Web 另装 `dsh` 并用 `bin/daimao dsh-web` 启动；专用 Desktop 已带观察器。桌宠运行 `bin/daimao run --source dsh`。 |

**本地图集打包**：有完整 PNG 时，在上面设置好 `DAIMAO_ASSETS` 的终端中按需执行 `python3 blender/motion/codex_sheet.py`（终端）或 `python3 -m daimao.dsh_sheet`（DSH 窗口内 832 格图集）。Mini 还需要[由母版渲染的 48 张视线与方向姿势](docs/codex-desktop.md#从母版导出)，再执行 `python3 blender/motion/codex_sheet.py --mini`。需要支持 WebP 的 Pillow，会覆盖同名导出文件，请先备份。安装、更新与撤销分别见 [Codex 图集](docs/pet.md)和 [DSH 安装指南](docs/dsh-install.md)。

### 隐私与提示边界

独立陪伴关闭监听。绑定后，Hooks 或 Observer 经同一用户的 [Unix 套接字](docs/protocol.md)单向传递事件类别、关联标识和必要序号；不转发对话正文、命令、工具结果或密钥。桌宠只在内存中跟踪状态。Codex 会向 Hook 脚本提供完整输入，信任前请审查脚本和路径。

独立桌宠一次跟随一个来源的一轮任务，切换窗口不会换绑。提示可能漏报，Codex `Stop` 只表示收尾，结果未知。审批和回答仍在助手里完成。详见[状态与会话规则](docs/design.md)和[术语表](GLOSSARY.md)。

## 怎么参与

从[协作地图](https://github.com/HuaiminHuang/daimao/issues/1)选择一个问题，在对应议题下描述**使用场景、预期表现和判断依据**。有具体修改建议也可以提交文档 PR。

| 方向 | 可讨论的问题 | 阅读材料 |
|---|---|---|
| 角色表演 | [哪些表情适合日常？](https://github.com/HuaiminHuang/daimao/issues/10) | [四幕提案与唱跳 MV 时间码](docs/reactions.md) |
| 视觉质量 | [多大尺寸仍然清晰？](https://github.com/HuaiminHuang/daimao/issues/7) | [动作衔接与对照方法](docs/motion.md) |
| 会话选择 | [同一助手有多个会话时跟随谁？](https://github.com/HuaiminHuang/daimao/issues/6) | [显示位置与会话选择](docs/design.md#选择显示位置) |
| 消息提示 | [收尾时怎样提示？](https://github.com/HuaiminHuang/daimao/issues/9) · [何时打断动作？](https://github.com/HuaiminHuang/daimao/issues/8) | [从事件到提示](docs/design.md#从事件到提示) |

反馈缩放效果时，请附窗口尺寸、系统缩放倍率和桌面环境。讨论事件顺序时，列出事件名即可，无需贴出私有会话内容。

## 设计依据

| 问题 | 调查 |
|---|---|
| 为什么换片顺畅不等于动作自然？ | [PC2005-cloud/dsh-pet v0.4.13 源码笔记](docs/research/playback.md) · [上游项目](https://github.com/PC2005-cloud/dsh-pet) |
| 现有动作怎样接入 dsh-pet 和 Codex？ | [v0.4.14 角色包、外部状态与 Codex 图集](docs/research/asset-reuse.md) |
| Blender 能减少哪些返工？ | [插件、动作检查与单机渲染实测](docs/research/blender-tools.md) |
| 旧版动作为什么清晰度不一？ | [源图、显示尺寸和换姿时序实测](docs/research/scale.md) |
| 哪些任务状态可以确认，哪些只能提示？ | [Codex 与 DSH 回调对照](docs/research/signals.md) |

## 参考与致谢

感谢 [PC2005-cloud/dsh-pet](https://github.com/PC2005-cloud/dsh-pet) 的公开实现与社区创作者的作品。呆猫是非官方设计项目，角色原型、模组、视频与动态表情见[来源索引](docs/research/character.md)。第三方素材仅链接供研究参考，未随仓库分发。
