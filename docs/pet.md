# 安装呆猫图集：Codex 终端 `/pets`

终端使用九行 V1 图集，桌面版 [Mini](codex-desktop.md) 使用十七行 V3 图集。两个包可以装在同一个 `CODEX_HOME` 中，首次安装后分别选中「我呆呆的猫 V0.4」。无需安装 [Codex Hooks](codex.md) 或启动 GTK 桌宠。

## 安装

需要 Linux、Python 3.10+ 和支持 WebP 的 Pillow。**角色素材仅保留在本地**，仅有源码无法安装。先确认素材根目录下有 `codex/daimao/pet.json` 和 `codex/daimao/spritesheet.webp`。

在仓库根目录执行，确保 `CODEX_HOME` 与目标客户端一致（默认 `~/.codex`）：

```sh
python3 -m daimao install pet
python3 -m daimao status pet
```

可在 `install pet` 后加 `--assets /素材根目录`。默认依次查找 `DAIMAO_ASSETS`、用户数据目录中已有的 `daimao/v0.4`、仓库内的 `blender/local/v0.4`。指定的目录应包含 `codex/`。

安装程序将两个文件复制到 `$CODEX_HOME/pets/daimao/`，最后写入摘要记录 `.daimao-v1.sha256`。重复安装相同内容不会覆盖文件。`已登记` 表示安装记录与文件通过校验；`status` 不检查客户端是否加载、选中，也不比较源图集版本。已登录桌面版可能将 V1 同步到账号，详见 [Mini 版本说明](codex-desktop.md#仍能看到旧版呆猫)。

若只有完整 PNG 和清单，在仓库根目录用 `DAIMAO_ASSETS="/素材根目录" python3 blender/motion/codex_sheet.py` 打包。该命令将替换素材目录内的同名导出文件，随后仍需安装。只为两个 Codex 客户端渲染所需帧，见 [Blender 导出](../blender/README.md#导出与回看)。

## 选择呆猫

- **终端**：打开 Codex，输入 `/pets` 并回车，找到「我呆呆的猫 V0.4」，查看预览后按回车选中。若提示 `Pets unavailable`，可退出 tmux，在支持 Kitty 图形协议的终端中重试。
- **桌面版**：另用 `bin/daimao install mini`，按 [Mini 设置说明](codex-desktop.md) 刷新列表，确认已选中「我呆呆的猫 V0.4」。

终端内动作的选择和播放速度由客户端控制。V0.4 独立 GTK 桌宠和[离线评审视频](viewer.md)采用 30 fps。

## 卸载、更新和冲突

只想停用时，在终端用 `/pets off`。要移除受管的本地 V1 文件，执行：

```sh
python3 -m daimao uninstall pet
```

卸载只删除校验通过的 `daimao/`，保留 `daimao-mini/`、其他角色、账号副本和客户端选择配置。更新时先卸载，再用 `--assets` 指定目标版本安装，随后重启终端 Codex 确认选中状态。V0.3「呆猫」和新版共用包 ID `daimao`，终端偏好仍为 `custom:daimao`。

若提示 `unmanaged or changed directory` 或 `modified files`，请检查是否手动复制过文件、缺少记录、摘要不符或多出文件。`未登记` 也可能表示目录无法读取或校验失败。先把有冲突的整个 `daimao/` 目录备份到 `pets/` 之外，确认保留了自己的改动，再安装。避免并发编辑；操作中断可能留下不完整目录。路径不能含符号链接或 `..`，文件须为只有一个硬链接的普通文件。摘要仅用于检测改动。

## 图集规格和验收

新版清单仅含 `id: daimao`、`displayName: 我呆呆的猫 V0.4`、`spritesheetPath: spritesheet.webp` 三项。安装程序也接受 V0.3 的 `displayName: 呆猫`。九行 V1 包省略 `spriteVersionNumber`，请勿直接标成 V3。安装程序解码单帧 1536×1872 RGBA WebP，逐行检查 6、8、8、4、5、8、6、6、6 个有效格。每格 192×208，须同时包含全透明和可见像素，行尾未用格可留空。

- **V0.4 正式图集**：46 张不同的 PNG 经重复取帧和左右镜像组成 57 个有效格，文件 823,482 字节。官方 `validate_atlas.py` 返回 0 错误、0 警告，全透明像素的非零 RGB 残留为 0。角色边缘距格边至少 19 像素。
- **轮廓对照**：保留相机画幅，内部用 Lanczos，轮廓在预乘 Alpha 下经 2.4 源像素高斯滤波后用 BOX 缩小。对 57 格逐一测量，最大相邻 Alpha 步差由 233 降至 135（满量程 255），单格 Alpha 总面积的最大相对变化约 0.035%。
- **Codex CLI 0.177.4**：在断网沙箱的伪终端中通过 `/pets` 列表、预览、选中、选择持久化和卸载检查。预览和选中时收到的 Kitty PNG 与正式图集首格的 RGBA 像素逐一相同。临时 `config.toml` 的 `[tui]` 写入 `pet = "custom:daimao"`，卸载后保留此设置，重启后列表中已无呆猫。该测试不检查实体终端显示或完整动画。
- **与桌面版共存**：同目录同时安装 V1、V3 时，终端仍选中 `custom:daimao`。单独卸载 V1 后，V3 仍通过安装校验，但不会作为终端伙伴显示。

在仓库根目录运行第一条命令可用合成图集做单元测试。第二条为可选的真实终端验收，使用临时配置，无需登录或提交消息：

```sh
python3 -B -m unittest discover -s tests -p test_pet.py
DAIMAO_CODEX_TUI=1 python3 -B -m unittest discover -s tests -p test_codex_tui.py -v
```

终端验收需要 `pexpect`、支持 `bwrap --unshare-all` 的 Linux 和[脚本指定位置](../tests/test_codex_tui.py)的 Codex CLI 0.177.4 原生程序。脚本固定读取 `blender/local/v0.4/codex/`。缺少 `daimao/` 图集时跳过两项，缺少 `daimao-mini/` 时只跳过共存检查。
