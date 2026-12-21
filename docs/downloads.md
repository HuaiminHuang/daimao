# 呆猫 V0.6 下载与安装

[GitHub Release][release] 上的素材按用途分包。**美术素材禁止商用**，可按[素材条款](../ASSETS.md)署名分享和非商业二创。项目自有代码和技术文档采用 [MIT](../LICENSE)。第三方角色、商标等权利归各自权利人。

| 想做什么 | 需要下载 | 解压后 |
| --- | --- | --- |
| 在浏览器看 65 个动作 | [离线动作库][viewer] | 用 Chrome 或 Edge 打开 `daimao-v0.6-viewer/index.html`，保留同目录的视频。[逐帧与串播](viewer.md) |
| 在 Linux 运行高清桌宠 | [程序源码][source]和下方全部 8 个高清包 | 使用 `daimao-v0.6/`，可独立陪伴或跟随一个助手 |
| 在 Codex 终端、Mini 或 DSH 窗口内显示 | [程序源码][source]和[图集包][hosts] | 使用 `daimao-v0.6-hosts/`，无需下载高清包 |
| 为第三方 dsh-pet 准备素材 | [dsh-pet 视频包][dsh] | 内含 52 段透明 WebM 和示例配置。保留 `dsh-pet/` 内部结构，先备份个人配置。[格式说明](viewer.md) |

源码压缩包保留首次发布时的 README。成品素材、[软件许可][mit]和[版权声明][terms]随后补充到同一发布页。无需下载 Blender；母版、游戏文件、第三方参考片和个人配置不随包分发。

## 高清桌宠

下载 **全部 8 包**，共约 3 GB。下载和解压请预留至少 6 GB 空间，建议使用全新的空目录。

[01][p1] · [02][p2] · [03][p3] · [04][p4] · [05][p5] · [06][p6] · [07][p7] · [08][p8] · [SHA256SUMS.txt][sums]

每个 ZIP 都能单独解压。将 8 个 ZIP 和校验清单放进同一个目录，在该目录执行以下 Bash 命令。需要 `sha256sum` 和 `unzip`。校验失败时重新下载对应编号，**不要拼接 ZIP**。

```bash
(
  set -e
  for n in 01 02 03 04 05 06 07 08; do
    grep -F "  daimao-v0.6-desktop-$n-of-08.zip" SHA256SUMS.txt | sha256sum -c -
  done
  mkdir assets
  for n in 01 02 03 04 05 06 07 08; do
    unzip -q "daimao-v0.6-desktop-$n-of-08.zip" -d assets
  done
)
```

解压后 `assets/daimao-v0.6/` 下应有 `manifest.json`、`frames/` 和 `licenses/`。请勿混入旧版帧。安装[Linux 运行依赖](desktop.md#运行独立桌宠)，解压源码并进入含 `bin/daimao` 的源码目录。替换下面的绝对路径后执行：

```sh
export DAIMAO_ASSETS="/绝对路径/到/assets/daimao-v0.6"
bin/daimao check --full
bin/daimao run --size 240 --settings
```

完整检查应报告 **65 段、7348 帧、768×768 RGBA、30 fps**。已经运行桌宠时，先退出旧窗口再换素材。保留旧目录即可[切回旧版](versions.md#升级或临时回退)。

## Codex 与 DSH 图集

仅需一个 [图集包][hosts]。可用下面的命令在下载目录校验，再解压：

```sh
grep -F '  daimao-v0.6-hosts.zip' SHA256SUMS.txt | sha256sum -c -
unzip daimao-v0.6-hosts.zip
```

前往源码目录，给所选入口的安装命令加上 `--assets "/绝对路径/到/daimao-v0.6-hosts"`。安装和启用方式见 [Codex 终端](pet.md)、[桌面 Mini](codex-desktop.md) 或 [DSH 窗口内](dsh-install.md)。图集包只带一张用于菜单图标的待机原帧，不能用来运行高清桌宠。

## 核对其他附件

下载[校验清单][sums]，在附件所在目录执行 `sha256sum --ignore-missing -c SHA256SUMS.txt`。只会核对清单中本地已有的文件，请确认每个所需文件都显示 `OK`。清单不包含 GitHub 自动生成的源码归档。

[release]: https://github.com/HuaiminHuang/daimao/releases/tag/v0.6.0
[source]: https://github.com/HuaiminHuang/daimao/archive/refs/tags/v0.6.0.zip
[mit]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/MIT-LICENSE.txt
[terms]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/ASSETS.md
[sums]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/SHA256SUMS.txt
[viewer]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-viewer.zip
[hosts]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-hosts.zip
[dsh]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-dsh-pet.zip
[p1]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-desktop-01-of-08.zip
[p2]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-desktop-02-of-08.zip
[p3]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-desktop-03-of-08.zip
[p4]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-desktop-04-of-08.zip
[p5]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-desktop-05-of-08.zip
[p6]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-desktop-06-of-08.zip
[p7]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-desktop-07-of-08.zip
[p8]: https://github.com/HuaiminHuang/daimao/releases/download/v0.6.0/daimao-v0.6-desktop-08-of-08.zip
