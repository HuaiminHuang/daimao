# 安装呆猫图集：Codex 终端 `/pets`

当前角色名为「我呆呆的猫 V0.5」。终端使用九行 V1 图集（`daimao`），桌面版 [Mini](codex-desktop.md) 使用十七行 V3 图集（`daimao-mini`）。V1、V3 是客户端格式。两包可在同一个 `CODEX_HOME` 中分别安装、选择和回退，无需 Hooks 或 GTK。**V0.5 尚未在真实客户端验收**，下文操作依据当前源码和测试。

## 安装

需要 Linux、Python 3.10+ 和支持 WebP 的 Pillow。**角色素材仅保留在本地**，仅有源码无法安装。先确认素材根目录下有 `codex/daimao/pet.json` 和 `codex/daimao/spritesheet.webp`。

在仓库根目录执行，确保 `CODEX_HOME` 与目标客户端一致（默认 `~/.codex`）：

```sh
bin/daimao install pet --assets "/绝对路径/到/v0.5"
bin/daimao status pet
```

`--assets` 指向包含 `codex/` 的目录。省略时依次选用非空的 `DAIMAO_ASSETS`、已安装的 `daimao/v0.5`、有清单的 `blender/local/v0.5`、已安装的 `daimao/v0.4`、`blender/local/v0.4`。选定目录后，缺图集不会继续向下查找。用户数据目录及清单规则见[版本说明](versions.md)。

安装程序将两个文件和摘要记录 `.daimao-v1.sha256` 发布到 `$CODEX_HOME/pets/daimao/`。`status pet` 显示实际登记的名称；`已登记` 表示本地文件与记录通过校验，不能确认客户端已加载或选中。已登录桌面版可能将 V1 同步到账号，详见 [Mini 版本说明](codex-desktop.md#仍能看到旧版呆猫)。

**自行打包**：准备 V0.5 完整动作清单和 `frames/` 下所需的 46 张 768×768 RGBA PNG（可用 [render.py](../blender/motion/render.py) 的 `--codex` 生成），执行 `DAIMAO_ASSETS="/绝对路径/到/v0.5" python3 blender/motion/codex_sheet.py`。这会替换同名导出文件，随后仍需安装。当前[打包器](../blender/motion/codex_sheet.py)拒绝 V0.4 清单，即使采样帧齐全也不能用于导出 V0.5。

## 选择呆猫

打开或重启终端 Codex，输入 `/pets` 并回车，找到 `status pet` 提示的名称，查看预览后按回车选中。若提示 `Pets unavailable`，可退出 tmux，在支持 Kitty 图形协议的终端中重试。只安装 Mini 无法提供终端所需的 V1 图集。

终端由客户端选择动作和播放速度，每格只有 192×208，无法播放完整 PNG 序列。想看高清连续动作，可用[独立 GTK 桌宠](codex.md#高清播放与版本切换)或[离线评审页](viewer.md)。`--size` 只调整独立窗口。

## 卸载、更新和冲突

**更新或回退无需先卸载。** 已登记且校验通过的包可直接重复执行 `install pet`。指定 V0.5 可升级或刷新同版，内容相同则跳过。要回退，使用保留的 V0.4 终端导出，随后重启 Codex 并用 `/pets` 核对：

```sh
bin/daimao install pet --assets "/绝对路径/到/v0.4"
bin/daimao status pet
```

两种包都允许仅带 `pet.json` 和 WebP 的可信独立导出。若素材根目录有 `manifest.json`，安装器会校验完整清单并要求版本与显示名一致；没有清单时无法从像素判断版本。请勿改名冒充新版。V0.3「呆猫」仅兼容独立终端导出及已登记的终端安装。

只想停用时用 `/pets off`。`bin/daimao uninstall pet` 只删除校验通过的 `daimao/`，保留 `daimao-mini/`、其他角色、账号副本和客户端选择配置（终端标识为 `custom:daimao`）。

两种包都先在同级临时目录写入并复核。首次安装禁止覆盖，更新使用 Linux `renameat2` 原子交换；系统不支持时操作失败，原包保留。交换后复核失败会尝试换回。避免并发编辑；异常中断或清理失败可能留下隐藏目录，处理前先备份。

若提示 `unmanaged or changed directory` 或 `modified files`，请检查是否手动复制过文件、缺少记录、摘要不符或多出文件。`未登记` 也可能表示目录无法读取或校验失败。先将冲突的整个 `daimao/` 或 `daimao-mini/` 目录移到 `pets/` 外备份，确认保留了自己的改动，再安装。路径不能含符号链接或 `..`，文件须为只有一个硬链接的普通文件。摘要仅用于检测改动。

## 图集规格和验收

当前 `pet.json` 仅含 `id: daimao`、`displayName: 我呆呆的猫 V0.5`、`spritesheetPath: spritesheet.webp` 三项。九行 V1 包省略 `spriteVersionNumber`，请勿直接标成 V3。安装程序解码单帧 1536×1872 RGBA WebP，逐行检查 6、8、8、4、5、8、6、6、6 个有效格。每格须同时包含全透明和可见像素，行尾未用格可留空。

### V0.4 历史实测

- **V0.4 正式图集**：46 张不同的 PNG 经重复取帧和左右镜像组成 57 个有效格，文件 823,482 字节。官方 `validate_atlas.py` 返回 0 错误、0 警告，全透明像素的非零 RGB 残留为 0。角色边缘距格边至少 19 像素。
- **轮廓对照**：保留相机画幅，内部用 Lanczos，轮廓在预乘 Alpha 下经 2.4 源像素高斯滤波后用 BOX 缩小。对 57 格逐一测量，最大相邻 Alpha 步差由 233 降至 135（满量程 255），单格 Alpha 总面积的最大相对变化约 0.035%。
- **Codex CLI 0.177.4**：在断网沙箱的伪终端中通过 `/pets` 列表、预览、选中、选择持久化和卸载检查。预览和选中时收到的 Kitty PNG 与正式图集首格的 RGBA 像素逐一相同。临时 `config.toml` 的 `[tui]` 写入 `pet = "custom:daimao"`，卸载后保留此设置，重启后列表中已无呆猫。该测试不检查实体终端显示或完整动画。
- **与桌面版共存**：同目录同时安装 V1、V3 时，终端仍选中 `custom:daimao`。单独卸载 V1 后，V3 仍通过安装校验，但不会作为终端伙伴显示。

### V0.5 待验收

在仓库根目录运行第一条命令可用[合成图集](../tests/test_pet.py)检查安装、更新、回退和冲突保护。第二条为可选的真实终端验收，使用临时配置，无需登录或提交消息：

```sh
python3 -B -m unittest discover -s tests -p test_pet.py
DAIMAO_CODEX_TUI=1 python3 -B -m unittest discover -s tests -p test_codex_tui.py -v
```

终端验收需要 `pexpect`、支持 `bwrap --unshare-all` 的 Linux 和[脚本指定位置](../tests/test_codex_tui.py)的 Codex CLI 0.177.4 原生程序。脚本通过 `LOCAL_ROOT` 读取 `blender/local/v0.5/codex/`，不使用 `DAIMAO_ASSETS`。缺少 `daimao/` 的 WebP 时跳过两项，缺少 `daimao-mini/` 的 WebP 时只跳过共存检查。跳过不代表通过。

### 检查任务中的换姿

只有源码时也可以验证终端工作动画。准备 Linux 原生 Codex、Bubblewrap，以及系统 `/usr/bin/python3 -I` 能导入的 `pexpect` 和 Pillow。在仓库根目录运行：

```sh
DAIMAO_CODEX_TUI=1 DAIMAO_CODEX_BIN=/绝对路径/到/codex \
  python3 -B -m unittest discover -s tests -p test_codex_turn.py -v
```

[轮次测试](../tests/test_codex_turn.py)先将图集装到私有临时目录。Codex 和模拟的 Responses 服务在同一个隔离网络中运行，只有回环接口。脚本向伪终端提交固定的测试文字，等工作行的六个姿势全部出现后返回一条本地回复。它逐张解码 Kitty PNG，比对 192×208 RGBA 像素，并核对待机、工作、审阅和回到待机的顺序。连续重绘同一姿势只记一次。

合成图集可以独立运行；有本地 V0.5 终端图集时还会复测正式文件。此项无需登录、模型密钥或 Hooks 信任。它只能观测终端发送的帧，无法判断实体终端的缩放和显示延迟，也不覆盖桌面 Mini。
