# 在 DeepSeek Harness 中启用和移除呆猫

在可信的呆猫仓库根目录，用当前 Linux 用户执行 `bin/daimao`（Python 3.10+）。先选入口：

| 想在哪里看 | 安装目标 | 怎样启动 |
|---|---|---|
| Web 窗口右下角 | `dsh-ui` | `bin/daimao dsh-web` |
| 独立桌宠跟随 Web 任务 | `dsh` | `bin/daimao run --source dsh` 和 `bin/daimao dsh-web` |
| DSH Linux Desktop | `dsh-desktop`，自带上述两个插件的独立副本 | 应用菜单「DSH Desktop · 呆猫」或 `bin/daimao dsh-desktop` |

Web 可同时安装两个插件。窗口内显示无需 GTK；观察器自身不画猫。专用 Desktop 若也要显示独立桌宠，另开 `bin/daimao run --source dsh`。两处如何选择会话见[信号映射](dsh.md)。

**素材**：仅安装 `dsh` 不需要素材。`dsh-ui` 和 `dsh-desktop` 需要支持 WebP 的 Pillow 和 [V0.6、V0.5 或 V0.4 的 `dsh-ui/animation.webp`](dsh-ui.md)，专用菜单还使用 `frames/Idle/0001.png`。用 `DAIMAO_ASSETS` 指向素材根目录，或给安装命令加 `--assets "/path/to/assets"`。有完整 PNG 和清单时可在仓库根目录用 `DAIMAO_ASSETS="/path/to/assets" python3 -m daimao.dsh_sheet` 生成或替换该图集。安装器将图集和播放表嵌入插件副本；更新素材后需重新安装。独立桌宠还需要 GTK 3、PyGObject、Cairo 绑定、X11 或 XWayland 及本地动作素材，见[桌面验证](gtk-checks.md)。

## Web：沿用现有配置

先保存工作并停止使用该配置的 Web 服务，确认实际运行的 `dsh` 和已有的 `profiles/web` 目录。安装器不创建缺失的 Web profile，也拒绝将符号链接用作该目录。以下变量指向 **DSH 根目录**，可换成自定义绝对路径。省略 `--dsh-home` 时依次使用 `DSH_HOME`、`~/.dsh`。安装、检查、启动和撤销应选同一目录。

```sh
home="${DSH_HOME:-$HOME/.dsh}"
bin/daimao install dsh-ui --dsh-home "$home"
bin/daimao status dsh-ui --dsh-home "$home"

# 可选：让独立桌宠也能收到事件
bin/daimao install dsh --dsh-home "$home"
bin/daimao status dsh --dsh-home "$home"

bin/daimao dsh-web --dsh-home "$home"
```

`dsh-web` 设置子进程的 `DSH_HOME`，按观察器、UI 的顺序为已安装项各传一次 `--patch`，至少需要一项。默认仅监听 `127.0.0.1`，端口由系统分配。可用 `--cli /path/to/dsh`、`--port` 和 `--no-open`。不要公开含登录令牌的启动链接。`status` 核对磁盘文件和安装记录，不能证明当前服务已加载补丁或副本与最新素材一致。

**已有额外 `--patch` 或自定义启动参数**：直接调用实际的 DSH CLI，保留原有补丁及其顺序，再加已安装的呆猫补丁。所有 `--patch` 放在 `web` 后、`--host` 等 Web 选项前。示例中的第一项换成原补丁路径；未安装的项删掉。

```sh
profile="$home/profiles/web"
DSH_HOME="$home" dsh web \
  --patch "/path/to/existing.yml" \
  --patch "$profile/dsh-plugin-daimao/cordis.patch.yml" \
  --patch "$profile/dsh-plugin-daimao-ui/cordis.patch.yml" \
  --host 127.0.0.1 --port 0 --no-open
```

某些启动脚本固定了目录或丢弃参数。检查最终命令，避免重复加载同一插件的 bundle 和补丁，或与现有 `daimao-observer`、`daimao-ui` 登记冲突。插件代码以宿主权限运行，遇到信任提示请自行核对。安装器只在副本中将入口改为 `./index.js`，无需向 profile 安装 npm 包。

### 退出、停用与清理 Web

关闭标签页后服务可能仍在运行。先在启动终端用 `Ctrl+C` 停止前台服务，或用原服务管理器停止它。改回原启动命令、仅去掉呆猫的 `--patch` 即可停用。要删除插件，按需执行：

```sh
bin/daimao uninstall dsh-ui --dsh-home "$home"
bin/daimao uninstall dsh --dsh-home "$home"
```

受管目录是 `$home/profiles/web/` 下的 `dsh-plugin-daimao-ui/` 和 `dsh-plugin-daimao/`。各含 `index.js`、`package.json`、`cordis.patch.yml` 和 `.daimao-install-v1.json`，UI 另有 `client.js`。安装器在 profile 内暂存、重命名，只管理对应目录，保留原 YAML、依赖、锁文件和会话。Python 接口 `daimao.dsh.install/status/uninstall` 接收的是具体 **profile** 的 `Path`，UI 传 `ui=True`，安装 UI 还要传 `assets`。

## Linux Desktop：独立入口

需要可信、已构建的 DSH Linux 源码树、可用的 Chrome 沙箱以及用于解析偏好的 PyYAML，详见[构建与沙箱要求](dsh-desktop.md)。安装器不下载 DSH。保留两个仓库和素材路径。安装或重装前先完全退出专用客户端。

```sh
bin/daimao install dsh-desktop --root "/path/to/dsh-linux"
bin/daimao status dsh-desktop
bin/daimao dsh-desktop
```

首次在专用窗口内完成设置。此入口自行指定 `DSH_HOME`，不使用 Web 的 `--dsh-home`，不导入原客户端配置，也无需启动 Web。独立配置仍以当前用户权限访问项目。

**先在 DSH 中退出整个客户端**，待进程结束再执行 `bin/daimao uninstall dsh-desktop`。以绝对路径 `$XDG_DATA_HOME` 为基准，未设置或为相对路径时用 `~/.local/share`：

- 移除 `applications/daimao-dsh-desktop.desktop` 和 `daimao/dsh-desktop/.install-v1`。启动时创建的 `.electron-*` 临时运行目录在启动器正常返回时清理。
- 在 `daimao/dsh-desktop/home/profiles/desktop/` 移除两个受管插件及 `cordis.patch.yml` 中呆猫的首项登记。只有该登记时才删除补丁文件；DSH 写入的可识别偏好按原字节保留，重装时可继续使用。
- 保留 `daimao/dsh-desktop/` 下的 `home/`、`agents/`、`userData/`，其中可能有会话、凭据和偏好。不要为移除插件而删除整个数据目录。

**独立桌宠单独退出**：右键「退出呆猫」，或切回「独立陪伴」停止监听。若另装了 `install desktop`，用相同素材路径执行 `bin/daimao uninstall desktop`，移除对应的 `applications/daimao.desktop` 和 `~/.local/bin/daimao` 链接。这与 `dsh-desktop` 是两个入口。

**升级与重装**：相同内容可重复安装，安装器不会直接覆盖旧版本。只更新图集时，Web 停服后仅需卸载再安装 `dsh-ui`，可保留 `dsh`；专用 Desktop 须退出后卸载再安装 `dsh-desktop`，更换构建或素材路径也一样。两个入口各自更新，重装后再查 `status` 并启动。

发现同名外部文件、受管文件被改动、额外插件文件、可疑链接或无法识别的 Desktop 补丁时，先备份并核对报错路径。不要覆盖用户配置、重写校验记录或强制删除目录。安装和卸载期间避免并发编辑。
