# 给动作库加一段表演

以下用 `Toss` 和 `Fumble` 演示。它们共用抛球前的起势，之后分别接住与漏接。可以先用系统 Python 复查节拍，等动作意图清楚了再启动 Blender。

## 1. 分清三个时间轴

| 位置 | 起点 | `Toss` 离爪 | `Toss` 接住 |
|---|---:|---:|---:|
| `sample(f)`、`MARKS` | 0 | 56 | 96 |
| Blender Action、PNG 和评审页段内帧号 | 1 | 57 | 97 |
| 60 Hz 骨骼采样序号 | 0 | 112 | 192 |

新动作按 30 fps 编排。一个长度为 `n` 的片段对 `0, 0.5, …, n` 采样，最后一个姿势供衔接，只渲染 `0…n-1` 的整数帧。`Fumble` 在第 96 帧（源码时标）扑空，102 帧触地，122 帧才兜住。剪掉中间的反应会让观众误以为球从爪间瞬移。

在仓库根目录执行：

```sh
PYTHONPATH=blender/motion python3 -B - <<'PY'
from score import CLIPS, MARKS

for name in ("Toss", "Fumble", "Nibble"):
    frames, kind, sample = CLIPS[name]
    print(name, kind, f"{frames / 30:.2f} s")
    for f, title in MARKS[name]:
        p = sample(f)
        print(f"{f + 1:>3}  {title}  眨眼 {p.get('blink', 0):.2f}")
PY
python3 -B -m unittest discover -s tests/blender -p test_ball.py
```

旧动作有一部分由 [score.retime](../blender/motion/score.py) 把 24 Hz 的原始时标换成 30 Hz。给它们补标记或修改 `pulse` 前先看模块引入的函数：[side.pulse](../blender/motion/side.py) 接收四个时间点，`rest.pulse` 的最后一个参数表示停留量。

## 2. 选择现有模块或加一个模块

[repertoire.py](../blender/motion/repertoire.py) 集中登记新表演。这里的插件是仓库内随母版一起构建的 Python 模块。只有制作时加载，桌宠播放导出的文件。接入助手另见[事件适配器](adapters.md)。

| 文件 | 适合参考 |
|---|---|
| [acting.py](../blender/motion/acting.py) | 目光先行、轮换支撑脚、轻跳、抬爪、停拍和谢幕 |
| [ball.py](../blender/motion/ball.py) | 共用起势、球的抛物线、双爪张合与缓冲 |
| [river.py](../blender/motion/river.py) | 双爪握桨、波纹、独立小鸭的脚步和受力反馈 |
| [grove.py](../blender/motion/grove.py) | 拔取、惯性泥粒、水滴与植物分阶段生长 |
| [fan.py](../blender/motion/fan.py) | 折扇的九片扇叶、旋伞轴和格挡后的反冲 |
| [closeups.py](../blender/motion/closeups.py) | 嘴部接触、饮水仰角、吹奏换气、双爪落地后枕爪 |

新增模块应满足以下约定：

1. `CLIPS` 从唯一的英文动作名映射到 `(帧数, "once", sample)`。`sample(f)` 返回可重复计算的数值字典，接受半帧。一次性动作在两端恢复 `Lean`，未使用通道归零。`MARKS` 为同名动作给出升序的 `(源码帧号, 中文分解名)`，至少三处。中间一项会生成 `Pose • 动作名` 资产。
2. `JOINTS` 声明独占骨骼名、父骨及静止头端位置。`install(tools)` 创建网格和材质。`pose(stage)` 每次都放置本模块全部道具，无道具时可用空字典和空函数。按需用 `stage.v(key)` 取值，缺省为零。尺寸小于 `0.01` 时骨骼进入 `Park`，对应网格应同时退出视口和渲染。
3. 新模块加入 `STAGE_ACTS`，动作插入 `score.ORDER`，并在 `test_stories.py` 与模块测试中覆盖。新运镜可在 `LENSES` 指定方位角、俯角、距离、画幅宽度和注视点。试做时用新名字，避免覆盖其他模块的条目。

动作模块顶层保持可由系统 Python 导入。`bpy`、`mathutils` 和依赖图操作集中在制作侧；桌宠代码不导入 Blender。

## 3. 确定握点和机位

舞台坐标为 `(x, depth, z)`：向画面右、向观众、向上。`L` 是猫自己的左爪，正面视图在右。`stage.place(骨骼名, 尺寸, 位置, 旋转)` 的位置是舞台绝对坐标，XYZ 欧拉角用度数。道具局部 `-Y` 朝向观众。`Root` 的转身和起跳最后带动整套姿势。骨骼的静止坐标和舞台目标分别由 [binding.py](../blender/motion/binding.py) 与 [props.py](../blender/motion/props.py) 转换。

先给 `stageL/R` 混合权重及 `stageX/D/Z` 加左右后缀的目标，球爪半径固定为 `0.276`。需要贴嘴时，`closeups.aim` 根据当前 `Jaw` 和面部方向反推握点。清障会沿衣服、脸或帽子的表面法线推开球爪。手持物应通过 `stage.grip("L")` 或 `stage.grip("R")` 读取**清障后的球心**。两只爪同时握持时，还需检查另一侧在道具局部空间是否滑动。

收放道具也要留出空间。`Row` 的右爪握住桨柄，左爪在桨叶经过后才从后方合拢。收桨时先松开左爪。单爪握持期间由 `oarPitch` 和 `oarSweep` 控制桨轴，完全展开后再用两个握点定轴。若从头到尾都用双爪定轴，桨叶会在缩放时穿过左爪。`Bloom` 落壶时先降壶口再收爪，`Parasol` 格挡时把伞柄末端向前送，给低头动作留出余量。

先查三维接触，再查相机投影。比如喝药时让瓶口贴唇，镜头转向侧面才能看到瓶身倾斜；枕爪时要看见身体、地面支撑和抬头的高度差。摇草的低机位、可见台沿、对焦和补光用 [portrait.py](../blender/motion/portrait.py) 的独立镜头。咬草沿用同一骨骼链，穗尖需要进入嘴部接触区。

## 4. 让播放器看见新动作

1. 在[共享动作表](../daimao/contracts/animation.py)的 `SHOWS` 登记中文名，给[任务面板](../daimao/panel/window.py)的 `GROUPS` 加分类。可用的限时行为自动加入[待机抽样](reactions.md)，需要验证整段时长和任务到来时的安全切点。
2. 新版清单从 `python3 -B blender/motion/score.py` 生成。在新版本路径比较结果和差异，按[版本约定](versions.md)登记，保留已发布的旧合同。仅添加道具或调整曲线也要重新烘焙、渲染并重建各出口；帧数相同无法证明画面来自同一母版。
3. 评审页自动使用 `SHOWS` 和 `MARKS`。要给第三方 dsh-pet 添加入口，更新 [dsh_pack.py](../blender/motion/dsh_pack.py) 及测试。Codex 和 DSH 内嵌图集有独立槽位和预算，不会自动增加行数。
4. 先运行[公开检查](contributing.md)，再用有权使用的本地工程完成[重建与检查](../blender/README.md#v05-重建与检查)。半帧检查握点、双脚、耳尖和运镜；成片对照起势、接触、回正、跨段和打断后的姿态。正式产物与报告留在本地。
