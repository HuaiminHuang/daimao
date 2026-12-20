# 呆猫的程序、宿主与制作依赖

检索日期：2026-12-20。以下链接指向四个上游项目的固定提交。

**建议保留现有目录，先用测试守住两处交接：宿主交付事件，制作层交付清单和帧。** 这样改轮次规则时可以单独验证任务状态，改动作时也能独立检查导出结果。无需引入新框架或依赖。

## Python 主程序

**入口与依赖分组。** PyPA 的 [sampleproject](https://github.com/pypa/sampleproject/blob/621e4974ca25ce531773def586ba3ed8e736b3fc/pyproject.toml#L116-L154) 分列运行依赖、开发与测试选项，并把命令映射到函数。呆猫可沿用这种分类，保留源码启动方式：[`bin/daimao`](../../bin/daimao) 用系统 Python 3.10+ 的隔离模式启动，保留调用者工作目录。[命令分派](../../daimao/__main__.py)到 `run` 时再加载[桌宠窗口](../../daimao/desktop.py)所需的 GTK 3、Cairo 和 Pillow。合成事件演示只需 Python。

**依赖方向。** [Import Linter 的禁止导入规则](https://github.com/seddonym/import-linter/blob/14eb871f2d80db3925dde6ad01ed29615c395a60/docs/contract_types/forbidden.md#L3-L12)默认检查直接和间接依赖。建议先用标准库 `ast` 在单测里检查直接导入：[`turn`](../../daimao/turn.py) 管单轮，[`state`](../../daimao/state.py) 汇总会话，[`motion`](../../daimao/motion.py) 依据 `View` 调度行为；三者都不应导入窗口、宿主适配器或 `bpy`。允许 [DSH 图集工具](../../daimao/adapters/dsh_sheet.py)引用 `motion`，让内嵌版与 GTK 共用[安全切点规则](../reactions.md)。

## 宿主与制作层

**宿主回调。** [pytest](https://github.com/pytest-dev/pytest/blob/2ff92706a723ffaa2fd9ec1662ef97b94404888d/doc/en/how-to/writing_hook_functions.rst#L12-L37) 注册插件时核对参数名，调用时只传实现声明的参数。呆猫的 Python 适配器放在 `daimao/adapters/`，DSH 加载的 JavaScript 插件放在根目录 `adapters/`。保留已安装的 `python3 -I /绝对路径/daimao/codex.py --daimao-codex-v1`；[固定入口](../../daimao/codex.py)按自身位置加载观察器。它与 [DSH Observer](../../adapters/dsh/index.js) 仅按 [v1 白名单](../protocol.md)发包。沿用[兼容性测试](../../tests/adapters/test_adapter_layout.py)的做法，给合成回调加入正文，逐项比对输出，确认正文未外传。[DSH 内嵌 UI](../adapters.md) 直接观察主视图，单独测试。

**制作与播放。** Godot 编辑器调用 Blender 将 [`.blend` 转成 glTF](https://github.com/godotengine/godot-docs/blob/c82889b34184d838c6a6a5361ffb7809099d3fe8/tutorials/assets_pipeline/importing_3d_scenes/available_formats.rst#L11-L16)，运行和导出时使用[转换后的场景](https://github.com/godotengine/godot-docs/blob/c82889b34184d838c6a6a5361ffb7809099d3fe8/tutorials/assets_pipeline/importing_3d_scenes/available_formats.rst#L61-L65)。呆猫可继续在[制作阶段](../../blender/README.md)比对候选清单与版本清单，导出 PNG；桌宠由 [`Album`](../../daimao/assets.py) 按清单查帧。用[合成素材](../../tests/fixtures_daimao.py)检查缺帧和尺寸错误，母版与角色素材留在本地。

## 独立验证

先跑 `python3 -IB scripts/adapter-demo codex`，换成 `dsh` 对照两种规则：第二个会话开轮时，Codex 汇总两个会话，DSH 仍跟随首个有效轮次。[演示](../adapters.md)从报文开始，宿主回调映射另测。

按[测试说明](../testing.md)用 `python3 -B -m unittest discover -s tests/desktop -t .` 单跑桌宠，替换末级目录可测 `adapters`、`release` 或 `blender`。最后跑 [`scripts/check-public`](../../scripts/check-public)：另需 Ruff、Pyright、PyYAML、支持 WebP 的 Pillow、Node.js 22+、含 `libvpx-vp9` 的 FFmpeg 和 ffprobe，无需账号、正式素材或 Blender。
