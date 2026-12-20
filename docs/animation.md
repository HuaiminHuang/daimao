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

旧动作有一部分由 [timing.retime](../blender/motion/timing.py) 把 24 Hz 的原始时标换成 30 Hz。给它们补标记或修改 `pulse` 前先看模块引入的函数：[side.pulse](../blender/motion/side.py) 接收四个时间点，`rest.pulse` 的最后一个参数表示停留量。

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
4. 先运行[公开检查](contributing.md)，再用有权使用的本地工程完成[重建与检查](../blender/README.md#v06-重建与检查)。半帧检查握点、双脚、耳尖和运镜；成片对照起势、接触、回正、跨段和打断后的姿态。正式产物与报告留在本地。

## 单独试看手腕和步态

V0.6 的[正式编排](../blender/motion/score.py)采用[试演编排](../blender/motion/motion_study.py)的 `MAIN` 机位和对应动作、姿势标记。用自己的 V0.2 本地母版，在仓库根目录执行。第一遍用 `--study`，第二遍从新建目录开始，把末尾的 `--study` 换成 `--study-alt`。两次只换相机，动作和帧号一致。省略这两个参数时构建完整 V0.6。

```sh
python3 -B -m unittest tests.blender.test_motion_study
unset PROBE TAKES
study=$(mktemp -d blender/local/study.XXXXXXXX) || exit 1
DAIMAO_ASSETS="$study" ./blender/studio -b blender/local/v0.2/Daimao-v0.2.blend \
  -t 3 --python-exit-code 1 -P blender/motion/build.py -- --study || exit 1
for check in validate contacts check_study check_ears; do
  ./blender/studio -b "$study/Candidate.blend" -t 3 --python-exit-code 1 \
    -P "blender/motion/$check.py" || exit 1
done
```

打开候选的 `Showcase`，以 30 fps 看下列四处。试演清单标为 `study`，只含 7 段，不能安装成正式图集。摇草沿用 V0.5 的编排，保留台沿、对焦与原机位，两套试演都不重建这段动作。`check_study.py` 检查画面边缘、拳头和彩球是否遮眼，以及双爪与球的接触；原有的 `check_shot.py` 只用于完整母版。

| `Showcase` 帧号 | 内容 | `--study` | `--study-alt` |
|---|---|---|---|
| 1–198 | 连拳 | 固定正面 | 同一固定正面 |
| 199–368 | 起跑、连跑、回望、收势 | 右移 16°，仰拍 5° | 右移 8°，俯拍 28° |
| 369–544 | 抛接 | 用 50 帧转到左侧 66°，俯拍 25° | 右侧 31° 仰拍 8°，转到右侧 73° 仰拍 4° |
| 545–755 | 漏接追球 | 右侧 56°，俯拍 24° | 右侧 60°，平视 |

左右以默认相机面向角色时为准。表中角度是动作主体期间相机相对舞台正前方的角度，侧跑时身体还会向左转 46°。除固定正面的连拳外，镜头在起势时进入，收势时回到待机位，跑步两轮与回头共用同一机位。

- **打拳**：全程沿用待机正面机位。第 1–20 帧先后向两侧迈步，脚向外倾。第 26、36、45 帧从胸前交替打短拳，一爪前送，另一爪回到胸口。双爪使用舞台坐标，只跟随部分身体和头部的横移，避免仰头时把拳带到眼前。第 110 帧起每 3–4 帧换手，头向两侧交替倾斜，下巴划弧，肩膀慢一帧跟上。第 156 帧打出最后一拳，再分两步收脚、闪身、放下双爪。`validate.py` 每半帧检查支撑脚贴地且无滑动，第 22–156 帧双脚保持宽站位。`check_study.py` 测前两拳相对衣服的高度和出拳行程。要细看换手，在 `Boxer` 中按 1、1.5、…、198.5 帧查看 396 个姿势，第 199 帧只用于检查衔接。
- **侧跑**：连播两轮 `SideRun`，每轮 20 帧。观察跨轮时左脚前送和双爪反摆，以及提前从 `SideIn` 或 `SideRun` 转入 `SideOut` 的姿势。原来的 `Walk`、`Trail` 仍留在正式编排中。
- **彩球**：托球时双爪沿球面往胸前收，离手后再回收，球的抛物线不变。第 57、61、77、93 帧对照送球、跟随、球顶和接球前的空隙，第 97 帧对照接住和扑空，第 123 帧检查追上反弹后的双爪握点。
