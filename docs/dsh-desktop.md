# DSH Linux Desktop · 呆猫

在呆猫仓库根目录运行以下命令。若已将 `daimao` 加入 `PATH`，可用它替代 `bin/daimao`。

```sh
bin/daimao install dsh-desktop --root "/path/to/dsh-linux"
bin/daimao status dsh-desktop
bin/daimao dsh-desktop
```

`--root` 必填，指向可信、已构建的 DSH Linux 源码根目录。若要指定呆猫素材，在安装命令后追加 `--assets "/path/to/v0.5"`，该目录应含 UI 插件所需图集和图标 `frames/Idle/0001.png`。安装后也可以从应用菜单搜索 **DSH Desktop · 呆猫**，再固定到任务栏。首次打开时按 DSH 的提示完成设置。窗口内呆猫和 Harness 观察器随客户端加载，不需要另开 Web 服务。

## 本机构建要求

请用发行版的软件包管理器为系统 Python 安装 **PyYAML**。`bin/daimao` 使用隔离模式，可用 `/usr/bin/python3 -I -c 'import yaml'` 检查依赖是否可见。首次设置后，Desktop 会把插件登记改写成 YAML 并追加个人偏好。此后启动、检查状态、重装和卸载都需要 PyYAML；缺少依赖时会提示并停止。原始 JSON 补丁仍可直接识别。

此入口针对 DSH Linux `0.3.0-alpha.1` 的开发构建。源码树应包含以下路径，并保留构建生成的依赖和链接：

```text
apps/desktop/package.json
apps/desktop/lib/main.js
apps/desktop/node_modules/electron/dist/electron
.dsh-build/linux-check/desktop-project/desktop-runtime.json
.dsh-build/linux-check/desktop-project/node_modules/
.dsh-build/linux-check/primary-runtime/dependencies/node/bin/node
```

安装器不下载或编译 DSH。应用菜单项直接调用呆猫仓库的 `bin/daimao`，请保留两个仓库和素材目录。安装和启动均要求 `/opt/google/chrome/chrome-sandbox` 是 root 所有、权限 `4755` 的可执行普通文件。启动器在专用目录中临时硬链接 Electron，无法硬链接时复制；其余依赖通过符号链接使用，跳过源码树内的 `chrome-sandbox`。启动时设置 `CHROME_DEVEL_SANDBOX` 并传入 `--enable-sandbox`。系统沙箱不可用时请检查 Chrome 安装和系统安全策略。

## 文件与撤销

`$XDG_DATA_HOME` 未设置或为相对路径时使用 `~/.local/share`。入口位于其下的 `applications/daimao-dsh-desktop.desktop`。专用数据位于 `daimao/dsh-desktop/`：

- `home/` 是专用 `DSH_HOME`；`userData/` 保存 Electron 设置，`agents/` 是专用 `DSH_AGENTS_HOME`。启动器不导入原 DSH 配置。客户端仍以当前用户身份运行，可访问用户授权的项目。
- `home/profiles/desktop/cordis.patch.yml` 的首项由呆猫管理，按顺序注册 `./dsh-plugin-daimao/index.js` 和 `./dsh-plugin-daimao-ui/index.js`。后续各项由 Desktop 保存，例如聊天界面、主题和首次设置选项。
- `.install-v1` 记录安装路径与校验值。`status` 检查磁盘登记和插件完整性，不检测运行中的窗口或构建是否仍可启动。

安装、重装或卸载前请完全退出客户端，避免同时写入偏好。卸载命令：

```sh
bin/daimao uninstall dsh-desktop
```

卸载会移除菜单入口、两个插件、安装记录和补丁首项。只有插件登记时才删除整个补丁文件；其后的可识别偏好、注释和换行逐字节保留。会话、凭据和 Electron 设置也会保留。重装会在保留的偏好前重新插入插件登记。

只有构建和素材路径相同、两个插件内容也相同时，重复安装才会沿用现有副本。更换路径、升级插件或更新嵌入图集时，先用原入口卸载，再按文首命令安装并检查状态。若提示 Desktop 正在修改设置，确认客户端已退出后重试。

仅兼容已识别的插件登记和以 `- id: …` 等形式保存的普通 YAML 偏好列表。遇到重复键、锚点、别名、合并键、显式标签、额外的 `insert`、与呆猫插件冲突的 ID 或入口路径时，命令会停止。受管文件被改动或替换成符号链接时也会停止。请先备份并在本机核对提示中的文件，保留个人偏好；不要把含有私密信息的配置贴到公开日志中。
