# 在 Linux 启动高清桌宠

## 运行独立桌宠

需要 X11 或 XWayland、Python 3.10+、GTK 3、PyGObject、PyCairo、GI 的 Cairo 绑定、Pillow 和中文字体。`bin/daimao` 使用 `/usr/bin/python3 -I`，请确保该解释器能加载这些库。播放不需要 Blender 或助手账号。

[下载并解压 V0.6 的 8 个高清包](downloads.md#高清桌宠)，也可以继续使用已有的 V0.5 或 V0.4 素材。根目录需有 `manifest.json` 和 `frames/动作名/0001.png` 起的完整 768×768 RGBA 序列。备好后在仓库根目录执行：

```sh
export DAIMAO_ASSETS="/绝对路径/到/daimao-v0.6"
bin/daimao check --full
bin/daimao run --size 240 --settings
```

`check --full` 逐帧解码并检查透明度和边界。`--assets 目录` 可覆盖环境变量。自动查找、旧版兼容和回退规则见[版本约定](versions.md)。

- **左键**轻点摸头，按住拖动；指针停在脸旁会触发偷看。点带 ↗ 的收尾提示可打开对应 Codex 会话。透明区域、脚垫和其他提示文字允许点击穿透。
- **右键**切换任务来源、显示大小，点播或退出。大小可选 140、180、240、280、320、384 逻辑像素；2× 下最大画布为 768 像素宽。
- **面板**里按 Ctrl+F 搜中文或英文动作名，回车点播，也可以设为常驻。配色、场景、常驻模式与间隔保存到[用户偏好](preferences.md)。大小和任务来源只在本次运行中有效。

首次启动默认独立陪伴。运行时可从另一个终端执行 `bin/daimao run --settings` 或 `bin/daimao run --play Nibble`。在同一桌面会话复用已有窗口，省略 `--source` 会保留当前来源。换素材前先退出桌宠。旧版只能点播已有动作，见[完整列表](reactions.md)。

## 安装到应用菜单

保持素材路径，以当前用户运行：

```sh
bin/daimao install desktop
bin/daimao status desktop
```

从应用菜单搜索「呆猫」。安装器在用户数据目录写入 `applications/daimao.desktop`，并将 `~/.local/bin/daimao` 链接到仓库启动器。它不复制源码或素材，也不开启自启动。保留仓库和素材目录；移动前用原素材路径执行 `bin/daimao uninstall desktop`。自定义入口不会被接管。

## 跟随任务

选「跟随 Codex（高清大图）」或执行 `bin/daimao run --source codex --size 280`。先按 [Codex Hooks](codex.md) 安装、审查并亲自确认信任。使用 DSH 时，按[安装指南](dsh-install.md)配置观察器，执行 `bin/daimao run --source dsh`。

独立桌宠一次跟随一个来源，可[汇总多个 Codex 会话](preferences.md#查看和打开-codex-会话)，DSH 每次跟随一轮。独立陪伴关闭监听。绑定后，发送端经同一用户的 [Unix 套接字](protocol.md)传递事件类别、关联标识和必要序号。审批和回答仍在助手内完成；`Stop` 只表示 Codex 收尾。助手内置的伙伴可单独启用，见[各窗口区别](design.md)。
