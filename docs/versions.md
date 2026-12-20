# 呆猫版本与本地图集

程序版本为 `0.6.0`。`daimao.release` 提供 `SERIES`（`v0.6`）、`CURRENT_MANIFEST`
（包内 `daimao/albums/v0.6.json`）和 `LOCAL_ROOT`（仓库内 `blender/local/v0.6`）。
分发 Python 包时请附带 `daimao/albums/` 的三份清单。运行时无需 Blender 源文件。

| 版本 | 动作片段 | 独立帧 | 点播 | 如何辨认 |
|---|---:|---:|---:|---|
| [V0.6](../daimao/albums/v0.6.json) | 65 | 7348 | 43 | `Boxer` 198 帧，`SideRun` 20 帧 |
| [V0.5](../daimao/albums/v0.5.json) | 65 | 7286 | 43 | `Boxer` 126 帧，`SideRun` 30 帧 |
| [V0.4](../daimao/albums/v0.4.json) | 43 | 2686 | 21 | `FoxtailIdle` 56 帧，缺少 `Boxer` |

## 升级或临时回退

先备份源码、素材和个人配置，保存工作，退出桌宠和有关客户端，停止正在使用该配置的 DSH Web 服务。尽量保持仓库位置不变：桌面菜单和 Codex Hooks 会引用它的绝对路径。先选目标目录，再逐个更新实际使用的入口。以下命令均在 V0.6 仓库根目录运行。

```sh
album="$PWD/blender/local/v0.6"
bin/daimao --version
bin/daimao check --full --assets "$album"
```

`check --full` 适用于完整 PNG 素材。只有独立图集时跳过这一项，按下表检查相应安装状态。各入口可以分别更新。

| 入口 | 要更新什么 | 重启后核对 |
|---|---|---|
| [高清桌宠](desktop.md) | `bin/daimao install desktop --assets "$album"` | 点播「左右直拳」，对照上表时长。切换任务来源后，用对应助手发起一轮。 |
| [Codex 终端](pet.md) | `bin/daimao install pet --assets "$album"` | `bin/daimao status pet` 显示目标版本；在 `/pets` 核对预览和选择。 |
| [Codex Mini](codex-desktop.md) | `bin/daimao install mini --assets "$album"` | `bin/daimao status mini` 显示目标版本；刷新「我的智能伙伴」，再看实际小窗。 |
| [DSH Web](dsh-install.md#web沿用现有配置) | 在原 `--dsh-home` 下卸载再安装 `dsh-ui`，安装时加 `--assets "$album"`。观察器代码变化时才需要重装 `dsh`。 | 用相同目录启动，检查右下角的猫和问答前后的等待动作。 |
| [DSH Linux Desktop](dsh-desktop.md) | 完全退出后卸载 `dsh-desktop`，再用原 `--root` 和目标 `--assets` 安装。 | 从应用菜单启动，检查窗口内角色、偏好和模型选择。 |

临时回退时保留 V0.6 程序，将 `album` 改为同级 `v0.5` 或 `v0.4` 目录，重复所需行。若常驻的是旧版没有的动作，V0.4 会保留配色和脚垫，暂时改用随机小动作。只要没有保存新偏好，换回新版就能恢复原常驻动作。

如需同时回退程序，先备份偏好、关闭[拖拽弹跳](bounce.md)，按当前版说明撤销受管入口，然后从 [v0.5.0](https://github.com/HuaiminHuang/daimao/releases/tag/v0.5.0) 或 [v0.4.0](https://github.com/HuaiminHuang/daimao/releases/tag/v0.4.0) 按旧版说明重新安装。保留旧源码中的 `blender/motion/manifest.json`，V0.4 运行时会读取它。移动源码前还需[撤销旧路径的 Hooks](codex.md)。更新脚本后，重新核对来源与信任。

### 怎样确认回退完整

V0.6 的[菜单测试](../tests/release/test_cli.py)用临时 `HOME` 和合成素材演练 V0.4 → V0.6 → V0.5 → V0.6 → V0.4，另测重复安装、自定义启动项保护和卸载。[Codex 测试](../tests/adapters/test_pet.py)分别检查终端与 Mini 的受管更新和角色选择。

以下是 **V0.5 当时的实测**。用临时 `HOME`、两版正式图集和完整 PNG 演练了下列步骤。保留仓库绝对路径，先用 `v0.4.0` 的程序安装六个目标：`desktop`、`pet`、`mini`、`dsh`、`dsh-ui` 和 `dsh-desktop`。加入另一个测试角色、测试凭据、桌宠偏好和 DSH 偏好，再记录各文件的内容摘要、权限和链接目标。

1. 切换到 V0.5 程序，按上表升级。第一次安装后，其他角色、终端选择、Hooks 和两个 DSH 配置中的测试数据保持不变。重复安装后，目录与第一次安装后的记录一致。
2. 在 V0.5 程序中分别加载两版素材。偏好设为薄荷青、晨露草甸、每隔 8 秒「咬狗尾巴草」。加载 V0.4 时回到随机小动作，换回 V0.5 后自动恢复咬草。
3. 还原 V0.4 的受管包、菜单和补丁，核对临时用户目录与升级前的记录完全一致。换回 `v0.4.0` 程序，六个目标的 `status` 均能重新识别。

以上检查覆盖磁盘上的安装。客户端可能仍持有上一版图像，需按上表重启或刷新，再看实际窗口。

## 选择素材

显式 `--assets` 优先。未指定时依次选择：

1. 非空的 `DAIMAO_ASSETS`；
2. 依次检查 `v0.6`、`v0.5`、`v0.4`。每版先看用户数据目录中的 `daimao/版本`，再看已生成 `manifest.json` 的 `blender/local/版本`；
3. 都没找到时沿用旧版的 `blender/local/v0.4` 作为报错路径。

用户数据目录取绝对路径 `XDG_DATA_HOME`，否则使用 `~/.local/share`。
已安装目录存在即选中，清单损坏会报错。尚未导出清单的本地工作目录不会遮住旧版。
仅有独立 Codex 图集时，可用 `--assets` 指向包含 `codex/` 的目录。

`Album(root).version` 返回 `"0.6"`、`"0.5"` 或 `"0.4"`。清单缺少 `version` 时只按 V0.4
校验。`fps` 和每个 `frames` 必须是 JSON 整数。每段名称唯一、帧数与该版规范一致；
`sequence`、`kind`、`file` 如有提供也须匹配。旧版精简清单仍可用。
`Album.lengths` 保持名称到帧数的映射。清单校验不读取 PNG，检查实际帧请用 `daimao check`。

同一父目录下的 `v0.4`、`v0.5`、`v0.6` 之间可直接执行 `bin/daimao install desktop --assets 新目录` 更新应用菜单。安装器只替换与本仓库模板逐字节一致的启动项；自定义菜单、其他目录和已有的个人命令保持原样。已经运行的桌宠要先退出才能切换素材目录。

## 打包和更新 Codex

打包器写出当前版本 `pet.json` 前，先用 `parse_album(text, for_export=True)` 校验当前版本的完整动作清单，
再核对采样计划。只检查采样的帧号无法区分各版。
请从对应版本的素材重新导出，勿给旧图集改名。安装时若素材根目录有 `manifest.json`，
其版本须与图集显示名一致。仅有 `pet.json` 和 WebP 的独立导出可单独安装；
安装器无法从像素推断其制作版本。V0.3「呆猫」只支持独立终端包和已登记的终端安装。

用 `daimao install pet --assets /素材根目录` 或 `daimao install mini --assets /素材根目录`
分别更新。当前显示名均为「我呆呆的猫 V0.6」，包 ID 仍为 `daimao` 和 `daimao-mini`。
终端 V1 与 Mini V3 是客户端格式版本。已有 V0.4、V0.5 包及同版重新导出的包可直接更新；
指定兼容的旧导出可回退。内容相同则跳过。`status` 显示实际登记的名称。
安装器不改客户端选择、其他角色和账号数据。

安装器核对目录内容、图集格式和 `.daimao-v1.sha256`，拒绝接管缺少记录、
额外文件、改动或链接。摘要用于检测改动，无法证明来源。请只安装可信导出。
新文件在同级临时目录写入并复核，首次发布禁止覆盖，更新使用 Linux `renameat2`
原子交换。系统不支持时安装失败，原包保留。交换后复核失败会尝试交换回去。
请避免并发手动编辑；进程被强杀、回滚或清理失败可能留下隐藏目录，处理前请先备份。
