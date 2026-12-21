# Daimao 呆猫

一只住在 Linux 桌面上的小猫。独处时洗脸、追光点、趴着偷看；跟随 **Codex** 或 **DeepSeek Harness（DSH）** 时，托腮表示正在处理，踏步表示正在执行。你可以随时切回独立陪伴。

[下载素材](docs/downloads.md) · [快速开始](#快速开始) · [43 项点播](docs/reactions.md#全部-43-个点播入口) · [任务面板](docs/preferences.md) · [设计与实现](docs/design.md) · [升级与回退](docs/versions.md)

![呆猫动作画面：左边把狗尾巴草递向镜头，中间在胸前出拳，右边坐在荷叶上划桨](https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-showcase-0.6.jpg)

从左到右：**摇狗尾巴草、左右直拳、划荷叶舟**。三张画面截自动作渲染，拼图时加了底色和阴影。

**[下载 V0.6 成品素材](docs/downloads.md)**：想先看表演，下载离线动作库；想在 Linux 桌面养猫，下载全部 8 个高清包；只用 Codex 或 DSH 窗口内的伙伴，下载图集包即可。程序源码和素材分开下载。

项目自有代码采用 [MIT](LICENSE)，允许商用。**[美术素材禁止商用](ASSETS.md)**，允许按条款署名分享和非商业二创。呆猫是非官方社区作品，造型参考 CAPCOM《怪物猎人：崛起》的「猫系列」（Kit T.）。角色和商标等权利归各自权利人。[来源与致谢](docs/research/character.md) · [版权声明与反馈](ASSETS.md#非官方声明与权利反馈)

## V0.6 看什么

高清桌宠按 **30 fps** 播放 **768 × 768** 透明原帧。[动作库](daimao/albums/v0.6.json)有 **65 个片段、7348 帧**，其中包括起步、循环和收势。面板把它们组合成可点播或常驻的 43 项表演。

| 点播名 | 看哪里 | 动作设计 |
| --- | --- | --- |
| `Boxer` 左右直拳 | 先看双脚，再看前两拳 | 两脚先后迈开，固定正面。第 26、36 帧在胸前换手，随后加快到每 3–4 帧一拳。头和肩膀有自己的节奏，6.6 秒共 26 拳。 |
| `Side` 小跑 · 回头偷看 | 看两轮交界处的落脚 | 斜仰拍，每轮 20 帧、两次腾空。跑完两轮回头再跳回正面；任务到来时可以在段末提前收势。 |
| `Toss` 双爪抛绣球 | 看彩球离爪后的空隙 | 斜俯拍，双爪收在胸前。第 57 帧送球，第 77 帧到顶，第 97 帧接住，身体跟着下沉。 |
| `Fumble` 漏接 · 追弹球 | 对照上一段的第 97 帧 | 同样的起手，这次合爪太早。第 103 帧球触地反弹，第 123 帧才兜住。 |

## 快速开始

### 只有源码：先跑一轮模拟任务

在仓库根目录执行。需要 Python 3.10+，无需素材、图形桌面或助手账号。

```sh
bin/daimao --version
python3 -IB scripts/adapter-demo codex
python3 -IB scripts/adapter-demo dsh
```

每行 JSON 对应一次状态变化。对照 `short` 和 `long` 两行：短调用时，`label` 已是「正在执行」，`clips` 仍是 `Thinking`；持续执行时，才会出现 `ThinkingOut → WorkIn → Working`。再看 `end`，两种助手提供的结束信号不同。[读懂演示输出](docs/adapters.md)

### 在桌面上播放

先按[下载指南](docs/downloads.md)解压高清包。需要 X11 或 XWayland、GTK 3、PyGObject、PyCairo、GI 的 Cairo 绑定、Pillow 和中文字体。把路径换成含 `manifest.json` 和 `frames/` 的素材根目录。播放时无需 Blender。

```sh
export DAIMAO_ASSETS="/绝对路径/到/daimao-v0.6"
bin/daimao check --full
bin/daimao run --size 240 --settings
```

第一次启动默认独立陪伴。在动作页按 **Ctrl+F** 搜索 `Boxer`，回车点播；也可以另开终端运行 `bin/daimao run --play Toss`，复用已打开的窗口。已有 V0.4 或 V0.5 素材可继续使用，实际动作随所选版本变化。[安装到应用菜单](docs/desktop.md) · [旧版升级](docs/versions.md)

## 在桌面上相处

![任务面板示意：选择任务来源、切换配色和场景，把咬狗尾巴草设为常驻](docs/art/panel.svg)

- **互动**：轻点摸头，停在脸旁会引来偷看。慢拖可以摆放；开启[拖拽弹跳](docs/bounce.md)后，快速甩出会腾空、碰壁折返，半路还能抓回来。弹跳默认关闭。
- **常驻**：可以只留呼吸和眨眼，循环一个动作，或每隔一段时间演一次。默认随机模式从 42 项限时表演中优先抽取完整播放次数最少的，尽量避开最近五次。任务占用的时间不会计入待机等待。[抽样与打断](docs/reactions.md#常驻与打断)
- **会话**：一次绑定一个助手。Codex 可以同时跟踪多个会话；点击带 ↗ 的收尾提示返回对应会话，错过时可从会话页打开。DSH 独立桌宠跟随最先开始的有效轮次，直到该轮释放。[面板与行为配置](docs/preferences.md)

## 为什么文字先变，动作稍后才变

假设呆猫正在踏步，DSH 此时请求审批。头顶立即显示「需要确认」。播放器等到第 16 或 32 帧双脚落稳，再用 8 帧收势。若这时审批已经结束，就按最新状态继续，省掉一次过时的抱爪。已经开始的单段表演会演完，长动作可能需要等近 10 秒。

```text
Codex Hooks / DSH 观察器
          ↓ 本机事件
    校验来源、会话和轮次
          ├─→ 任务状态 → 头顶文字与会话列表
          └─→ 行为选择 → 等待安全切点 → 播放下一帧
```

- [事件与轮次](daimao/turn.py)校验事件，[会话汇总](daimao/state.py)决定当前提示。Codex 的 `PermissionRequest` 只提示「可能需要确认」，`Stop` 只表示收尾。另一个会话还在工作时，身体可以继续踏步。
- [行为配置](daimao/reactions.py)决定如何表达状态，[播放器](daimao/motion.py)决定什么时候换姿势。GTK 和 DSH 窗口内动画共用安全切点规则。可在面板里单独预览短调用、状态变化和多会话并存。
- **隐私边界**：任务事件只传递必要状态，桌宠不靠聊天正文推断进度。会话标题和开头预览默认关闭；开启后仅在会话页可见时只读查询本机 Codex 索引。审批、回答和重试均在助手内完成。[本机协议](docs/protocol.md) · [预览与共享屏幕](docs/preferences.md#查看和打开-codex-会话)

## 选择显示位置

| 想在哪里看 | 需要什么 | 使用指南 |
| --- | --- | --- |
| Linux 桌面独立窗口 | 完整 PNG 序列，按需接入事件 | [高清桌宠](docs/desktop.md) · [Codex Hooks](docs/codex.md) · [DSH 观察器](docs/dsh.md) |
| Codex 终端或桌面 Mini | 各自的 V1 九行或 V3 十七行图集，由客户端控制播放 | [终端 `/pets`](docs/pet.md) · [桌面 Mini](docs/codex-desktop.md) |
| DSH Web / Linux Desktop 内 | 18 段任务图集，跟随当前主视图会话 | [安装与撤销](docs/dsh-install.md) · [显示规则](docs/dsh-ui.md) |
| 浏览器离线逐帧看动作 | 透明 WebM、串播文件和本地评审页 | [评审与打包](docs/viewer.md) |

## 从动作脚本到一帧画面

![小剧场道具示意：小黄鸭坐着荷叶舟，绣球划过夜空，岸边长着狗尾巴草](docs/art/pond.svg)

1. **写姿势**：[编排表](blender/motion/score.py)给每段登记帧数、播放方式和采样函数。抛球与漏接共用起手曲线，之后分别计算飞行、触地和握点。
2. **烘焙与检查**：在本地母版上以 60 Hz 采样，每半帧检查接缝、足底和球爪。还要从相机看一遍：爪子在三维空间里没有碰到脸，投影到屏幕上仍可能遮眼。[试演与换机位](docs/animation.md#单独试看手腕和步态)
3. **分开导出**：高清窗口读取原帧，Codex 按宿主槽位选帧，DSH 保留任务转场，离线评审页按编排串播。制作依赖留在 Blender 一侧。[母版流程](blender/README.md) · [仓库分层](docs/design.md#仓库结构与依赖)

想对照出拳、腾空和接球的时机，可以看[二维节拍示意](docs/art/motion.svg)或[下载 MP4（6.6 秒）](https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-motion-0.6.mp4)。示意里的小狐狸按[动作脚本](blender/motion/motion_study.py)采样绘制。

准备开发环境后，在仓库根目录运行 `scripts/check-public`，用合成素材验证播放、打包和安装。真实窗口、母版和客户端各有独立的选测条件。

[指南目录](docs/index.md) · [开发环境](docs/development.md) · [测试说明](docs/testing.md) · [贡献与发布](docs/contributing.md)
