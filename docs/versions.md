# 呆猫版本与本地图集

程序版本为 `0.5.0`。`daimao.release` 提供 `SERIES`（`v0.5`）、`CURRENT_MANIFEST`
（包内 `daimao/albums/v0.5.json`）和 `LOCAL_ROOT`（仓库内 `blender/local/v0.5`）。
分发 Python 包时请同时包含 `daimao/albums/v0.4.json` 和 `v0.5.json`。
运行时无需 Blender 源文件。历史清单保留 V0.4 的 43 段、2686 帧，不随新版本重写。

## 选择素材

显式 `--assets` 优先。未指定时依次选择：

1. 非空的 `DAIMAO_ASSETS`；
2. 用户数据目录中的 `daimao/v0.5`；
3. 已生成 `manifest.json` 的 `blender/local/v0.5`；
4. 用户数据目录中的 `daimao/v0.4`；
5. `blender/local/v0.4`。

用户数据目录取绝对路径 `XDG_DATA_HOME`，否则使用 `~/.local/share`。
已安装目录存在即选中，清单损坏会报错。尚未导出清单的 V0.5 本地工作目录不会遮住旧版。
仅有独立 Codex 图集时，可用 `--assets` 指向包含 `codex/` 的目录。

`Album(root).version` 返回 `"0.5"` 或 `"0.4"`。清单缺少 `version` 时只按 V0.4
校验。`fps` 和每个 `frames` 必须是 JSON 整数。每段名称唯一、帧数与该版规范一致；
`sequence`、`kind`、`file` 如有提供也须匹配。旧版精简清单仍可用。
`Album.lengths` 保持名称到帧数的映射。清单校验不读取 PNG，检查实际帧请用 `daimao check`。

同一父目录下的 `v0.4`、`v0.5` 之间可直接执行 `bin/daimao install desktop --assets 新目录` 更新应用菜单。安装器只替换与本仓库模板逐字节一致的启动项；自定义菜单、其他目录和已有的个人命令保持原样。已经运行的桌宠要先退出才能切换素材目录。

## 打包和更新 Codex

打包器写出当前版本 `pet.json` 前，必须先用 `Album(root)` 校验完整动作清单，
并确认 `f"v{album.version}" == SERIES`。只检查本次采样的帧号无法区分两版。
请从对应版本的素材重新导出，勿给旧图集改名。安装时若素材根目录有 `manifest.json`，
其版本须与图集显示名一致。仅有 `pet.json` 和 WebP 的独立导出可单独安装；
安装器无法从像素推断其制作版本。V0.3「呆猫」只支持独立终端包和已登记的终端安装。

用 `daimao install pet --assets /素材根目录` 或 `daimao install mini --assets /素材根目录`
分别更新。当前显示名均为「我呆呆的猫 V0.5」，包 ID 仍为 `daimao` 和 `daimao-mini`。
终端 V1 与 Mini V3 是客户端格式版本。已有 V0.4 包及同版重新导出的包可直接更新；
指定兼容的旧导出可回退。内容相同则跳过。`status` 显示实际登记的名称。
安装器不改客户端选择、其他角色和账号数据。

安装器核对目录内容、图集格式和 `.daimao-v1.sha256`，拒绝接管缺少记录、
额外文件、改动或链接。摘要用于检测改动，无法证明来源。请只安装可信导出。
新文件在同级临时目录写入并复核，首次发布禁止覆盖，更新使用 Linux `renameat2`
原子交换。系统不支持时安装失败，原包保留。交换后复核失败会尝试交换回去。
请避免并发手动编辑；进程被强杀、回滚或清理失败可能留下隐藏目录，处理前请先备份。
