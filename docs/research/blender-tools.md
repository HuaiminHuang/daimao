# 呆猫 · Blender MCP 与动作检查工具

2026-12-18，按下列 GitHub 固定提交静态核查。12 月 19 日已在项目中安装 MCP for Blender 和选定的技能，见[本机工作区](../../blender/README.md)。另见[素材复用与宿主适配](asset-reuse.md)。

**建议先用 Blender 5.2 LTS 和 `EL4CTEO/blender-skills` 检查已保存的副本。** 需要边摆姿势边看图时，再接一个 MCP。按[动作设计](../motion.md#2-一条完整的任务表演)，把「踏步摆爪」单独测循环；「落脚 → 并步 → 抱爪」另看连续帧，确认支撑脚没滑、圆爪没穿脸。

## 实时看图：ahujasid/mcp-for-blender

- **名称与版本。** 原 `ahujasid/blender-mcp` 已更名，第三方项目，新包名 `mcp-for-blender`。上游提供 [Linux 设置说明](https://github.com/ahujasid/mcp-for-blender/blob/4cae3ff6fd797c89a04a954a27f837d7dbcebc78/README.md#L36-L70)。该提交的[服务端](https://github.com/ahujasid/mcp-for-blender/blob/4cae3ff6fd797c89a04a954a27f837d7dbcebc78/pyproject.toml#L1-L6)为 2.6.7，要求 Python ≥3.10；[随包插件](https://github.com/ahujasid/mcp-for-blender/blob/4cae3ff6fd797c89a04a954a27f837d7dbcebc78/src/blender_mcp/bundled/addon.py#L34-L40)为 2.9，声明 Blender ≥3.0。两者版本号独立。
- **建议自检。** 先用 [`get_addon_status()`](https://github.com/ahujasid/mcp-for-blender/blob/4cae3ff6fd797c89a04a954a27f837d7dbcebc78/src/blender_mcp/server.py#L618-L636) 核对版本与插件匹配情况，保持 `update=false`；用 [`get_scene_info()`](https://github.com/ahujasid/mcp-for-blender/blob/4cae3ff6fd797c89a04a954a27f837d7dbcebc78/src/blender_mcp/server.py#L781-L794) 确认对象，再用 [`look(mode="frames", view="camera", frames=[1,2,24,25], shading="solid")`](https://github.com/ahujasid/mcp-for-blender/blob/4cae3ff6fd797c89a04a954a27f837d7dbcebc78/src/blender_mcp/server.py#L1697-L1740) 看示例接缝。`angles` 可对照耳尖和脸盘。插件的[原生截图后备路径](https://github.com/ahujasid/mcp-for-blender/blob/4cae3ff6fd797c89a04a954a27f837d7dbcebc78/addon.py#L2479-L2501)仍需 3D 视区，不能据此保证纯后台截图可用。
- **安全。** 只在工程副本上用，保留本机监听。套接字无认证、无加密，默认可执行任意 Python；[`BLENDER_MCP_SAFE_MODE=1`](https://github.com/ahujasid/mcp-for-blender/blob/4cae3ff6fd797c89a04a954a27f837d7dbcebc78/src/blender_mcp/safe_mode.py#L1-L30) 只过滤 MCP 提交的脚本，仍允许保存文件，无法隔离直连插件的进程。上游称内容收集需同意，但默认发送使用记录；建议设 [`DISABLE_TELEMETRY=true`](https://github.com/ahujasid/mcp-for-blender/blob/4cae3ff6fd797c89a04a954a27f837d7dbcebc78/README.md#L932-L964)。

## 可重复检查：EL4CTEO/blender-skills 2.1.1

[Core](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/skills/blender-core/SKILL.md#L7-L27) 支持 Blender 5.2 LTS、5.3（该系列推荐 5.3.1）。后台工具只需宿主 Python ≥3.9 和 Blender，可脱离 MCP；先用 `--which`、`env_report` 核对实际程序、帧率和单位。[Ubuntu CI 配置](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/.github/workflows/ci.yml#L144-L152)列出 5.2.3、5.2.5、5.3.0、5.3.1，不能从 MCP 的最低版本推断这套脚本兼容 4.x。

1. **绑定。** [Rigging](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/skills/blender-character-rigging/SKILL.md#L14-L50) 的 `rigify_build --fit` 只缩放预设骨架，短腿、肩肘和爪的转轴要手工定位。`bind_mesh` 会替换指定网格的骨架修改器；先备份，再用 `rig_check` 查权重、`stress_poses` 试举爪和屈膝。看 `missing_roles`，缺骨的动作没有测到。
2. **循环。** [Animation](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/skills/blender-animation/SKILL.md#L37-L60) 提供重定向和烘焙。[`loop_check`](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/skills/blender-animation/scripts/loop_check.py#L51-L138) 比较首尾位移和旋转，并各取相邻两帧查角速度突变或骤降。`loops=true` 只说明首尾对齐；验收看 `pass=true`，要求 `pops`、`hitches` 都为空。`--fix` 把首帧曲线值写到末帧，不能修滑脚或节拍。若 1、25 帧相同，播放 1–24 帧即可。
3. **交付三维文件时。** [`check_export`](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/skills/blender-export-pipelines/scripts/check_export.py#L220-L328) 在独立后台进程清空场景再导入 GLB/FBX 等。`--require skin animation` 只查存在性；指定源网格和 `--frames 1-25` 才能逐帧比世界坐标，查 `positions.worst_frame`、`max_error_m`。[`--track-vertices`](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/skills/blender-export-pipelines/references/verify-delivery.md#L19-L42) 要求首帧能唯一配对、各自顶点顺序随时间稳定。只交付渲染帧时可跳过此项，另验最终播放、透明边缘和动作衔接。

## 备选：EL4CTEO/rust-blender-mcp

[上游声明](https://github.com/EL4CTEO/rust-blender-mcp/blob/da7657f32e64124507d8cba354f24cc4f27ad577/README.md#L23-L28)支持 Linux、Blender ≥4.2，可用 `--exec off` 关闭脚本执行。值得选它的理由是 [`look(view="compare")`](https://github.com/EL4CTEO/rust-blender-mcp/blob/da7657f32e64124507d8cba354f24cc4f27ad577/crates/bridge/src/ops/look.rs#L837-L854) 能并排显示两张图并放大差异。固定相机和光照后，可查首尾帧耳尖或足底偏移；单对图片无法判定接缝速度是否自然。

## 从姿势到桌面呈现

- [Blender 官方源码镜像](https://github.com/blender/blender)里可以直接查 Rigify 的[双足](https://github.com/blender/blender/blob/v4.5.3/scripts/addons_core/rigify/metarigs/Basic/basic_human.py)和[四足猫](https://github.com/blender/blender/blob/v4.5.3/scripts/addons_core/rigify/metarigs/Animals/cat.py)预设。呆猫站立、交替踩拍、双爪抱胸，优先试简化双足骨架，耳朵和帽子单独调。预设没有配套的角色网格、材质或动作。
- 可选 [SpriteSheetMaker 5.3.1](https://github.com/ManasMakde/SpriteSheetMaker/releases/tag/5.3.1)（要求 Blender 5.1+），可试用[正交相机、固定尺寸、逐行导出](https://github.com/ManasMakde/SpriteSheetMaker/blob/5.3.1/README.md)。只给 dsh-pet 出片时无需安装。给 Codex CLI 排图时还要检查每行的帧数、动作语义和脚底位置。
- 建议把工作分成三次看图：先固定正面和侧面检查轮廓；再用低采样连续帧检查滑脚、穿模和节拍；最后解码交付文件，在深浅两种底色上以实际桌面大小检查边缘与眼睛。视口满意后仍须检查最终成片。

## 单机渲染实测

Ubuntu，i5-13500HX、RTX 4060 Laptop 8 GB、约 14 GiB 系统可见内存。临时使用 Python 3.11 和 [Blender `bpy` 4.5.3](https://pypi.org/project/bpy/4.5.3/)，Cycles 只启用 OptiX 独显。这里测的是本机渲染能力，5.2 的技能脚本兼容性另验。

正交相机、环体与球体、双面光源、程序凹凸和织物光泽，透明 RGBA PNG。短毛组在两个物体上分别添加 48,000 和 12,000 根毛发。最大反弹 4，固定采样，保留渲染数据。每格测 4 次，去掉首次后取 3 次中位数，包含写 PNG 的时间。

| 正方形边长 | 16 采样，表面材质 | 16 采样，另加短毛 | 64 采样，短毛、OptiX 降噪、每次转动环体 |
|---|---:|---:|---:|
| 512 px | 0.042 秒 | 0.081 秒 | 0.477 秒 |
| 1024 px | 0.159 秒 | 0.283 秒 | 1.210 秒 |
| 2048 px | 0.614 秒 | 1.094 秒 | 4.105 秒 |

九份 PNG 均核对尺寸、RGBA 和透明度范围。另把 512 px 无毛测试图编码为单帧 VP9 WebM，指定 `libvpx-vp9` 解码后可提取透明通道。低采样短毛噪点明显，降噪后毛尖也会变软，应对照最终桌面大小。只用最后一列粗算，24 帧约需 29 秒（1024）或 99 秒（2048）。未测角色骨骼变形、复杂毛发、连续播放闪烁或长时间满载；这些数值不能作为角色出片承诺。

试做建议：先 512 检查轮廓与姿势，1024 出一轮完整对照。只在实际缩放或高 DPI 下能看到收益时，才投入 2048 批量渲染。工作时关闭占用内存较大的程序，优先串行出片。

## 估算制作投入

以下是规划估算，按熟悉 Blender 的一人、一天 8 小时、单角色固定主视角、手工调整关键姿势、轻量绒感、少量修改计算。无已授权可直接使用的绑定模型，也未取得外包报价。

| 工作 | 预计人工 | 返工风险 |
|---|---:|---|
| 用历史包检查宿主、切换、缩放 | 0.5–1 人日 | 只做兼容性验证，未含正式打包 |
| 模型、脸部、材质与灯光 | 2–4 人日 | 比例或材质变更会影响全部动作 |
| 双足骨架、蒙皮、表情与极限姿势 | 1–3 人日 | 短臂抱爪、举爪遮脸最易出问题 |
| 待机、踏步候选、抱爪与接缝 | 2–4 人日 | 循环节奏、接触位置与打断 |
| 固定相机、批量导出与 WebM 复查 | 0.5–1 人日 | 色彩、透明边缘与命中框 |
| 可选的 Codex CLI 图集适配 | 0.5–1.5 人日 | 假设所需动作齐全，缺少的行另做 |

模型、绑定、三段样片与 WebM 输出合计约 5.5–12 人日。之后简单表情预计 1–4 小时，带进出和循环的工作动作约 0.5–2 人日。精细毛发、复杂唱跳、系统性改骨架、后端观察器和正式发行另估。按实际日费率乘人日即可换算预算，先以一段小样校准。
