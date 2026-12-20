# GTK 高清桌宠：腾空时怎样保住脚底、影子和点击区域

**一个 GTK 3 顶层窗口可以分层画，也可以只让身体和可跳转的提示接收点击。现有高度却没有为腾空留出确定的余量。** 建议先验证向上扩展的单窗口：用地面点 `(X,Y)` 定位脚垫和影子，独立高度 `Z` 只抬起身体与头顶提示。靠近工作区上边时压低可见高度，保留原来的落点。以下是[研究问题][question]的几何分析与静态验证；[拖拽弹跳的手感和开关取舍][map]仍待确认。

## 现有窗口能装下什么

源码基线 `7405e57`。[启动入口][backend]指定 X11（含 XWayland）。[窗口][window]无边框、不取焦点，要求 RGBA 视觉和输入形状支持。[六档画布][sizes]边长为 `S`，提示条高 `L=38`。按[定位与缩放代码][geometry]，申请窗口宽 `W=max(240,S)`、高 `H=S+L`；脚底相对左上角为 `(W/2,F)`，`F=L+round(0.928S)`。这是定位基准，不能用某一帧含道具的轮廓底边代替。下表单位为逻辑像素。

| S | W × H | F | 锚点到底边 H−F |
|---:|---:|---:|---:|
| 140 | 240 × 178 | 168 | 10 |
| 180 | 240 × 218 | 205 | 13 |
| 240 | 240 × 278 | 261 | 17 |
| 280 | 280 × 318 | 298 | 20 |
| 320 | 320 × 358 | 335 | 23 |
| 384 | 384 × 422 | 394 | 28 |

[当前绘制][draw]把身体方画布放在 `((W−S)/2,38)`，上方整条留给[随时可能出现的任务提示][badge]。若保持原尺寸和提示位置，身体上移 `z` 后，要让可见像素不进入提示条，身体顶端至少要有 `z` 行透明留白；单凭窗口尺寸保证的余量为 **0**。即使没提示，上移超过 38 也要依赖具体帧留白。[X Shape 规范][shape]规定输出受有效裁切区限制，增加绘制层不能画到窗口外。未测正式帧，不能把留白当成可用跳高。

## 三种办法与边界

| 方案 | 能解决什么 | 风险与代价（推断） |
|---|---|---|
| 原尺寸内分层 | 复用现有画布、脚垫和帧缓存，适合试很小的位移 | 需逐帧核对可见边界和提示间距，临时出现提示时也不能挡住耳朵或跳转入口。只移动整个窗口会把影子一起抬高。 |
| 单窗口向上预留 `P`，内部再分层 | 身体、提示、影子共用一次布局，飞行中可保持窗口尺寸不变 | 增加重绘面积；若直接把 `F` 改成 `F+P` 再沿用原限位，最高落点会下移 `P`。需按下述方法分配余量。 |
| 身体和提示共用原窗，影子与脚垫另开一窗 | 两窗之间可以留很大的空隙；地面窗可设空输入区域 | [移动][move]和[置顶][above]都是请求。两窗可能错帧、遮挡或跨屏后错位；还需同步显隐、退出和倍率。上沿仍限制身体。空区域要显式设置，不能用恢复默认形状代替。 |

**单窗口推导。** 设工作区为 `[左,右) × [上,下)`，先按原范围限制 `X∈[左+W/2,右−W/2]`、`Y∈[上+F,下−(H−F)]`。假定工作区能装下原窗，取 `0≤P≤工作区高−H`，窗口高 `H+P`。令 `g=min(P,Y−上−F)`，窗口左上角为 `(X−W/2,Y−F−g)`。这样贴顶时多余空间留在下方，贴底时全部留在上方。取 `z=min(g,max(0,round(Z)))`，同一次取整用于绘制和命中：

- 脚垫画布顶为 `g+L`，影子中心在 `(W/2,g+F)`，两者随地面点走。影子下缘超出 `H−F` 的部分在贴底时会被裁；优先限制半径。[现有脚垫][mat]自带暗椭圆，需看叠加后是否过黑。
- 身体画布顶为 `g+L−z`，提示条顶为 `g−z`。例如 `S=280、P=64`，窗口高 382；距原最高落点只有 12 时，最多显示 12 的高度。64 只用于算例。贴顶时 `z=0`，若模拟仍在飞行，何时呈现触地或再次升起需另验，避免看似已经落地又突然跳起。
- [当前按脚底选屏再限位][geometry]。继续用地面点选屏；[屏间空隙会返回附近屏][monitor]，[工作区][area]取不到时会退回整屏。负坐标、不同高度的接缝和停靠栏都要按各屏原点算；整窗限在一屏时过缝可能跳位。换屏、改大小或切换开关后按实际分配重算，保留地面点；若原窗也放不下，单靠限位无解，需另定缩小策略。[窗口管理器可能忽略移动][move]，[调整大小也受约束][resize]。

## 点击、显示和刷新要共用同一次布局

1. **分开两种轮廓。** [图像缓存][cache]在裁透明边前取身体区域，保留孔洞。复制并平移它，只在有跳转时并入按提示条原点平移的提示形状，交给 [ShapeInput][input]（X11 要求 Shape 1.1）。影子、脚垫、空隙和普通提示均穿透。[按下、悬停、释放][events]目前依赖固定 `38` 分界和未平移的提示区域；应改用当帧区域和局部坐标，释放时再核对同一会话。中途抓回要从屏上身体位置保留抓点，避免把 `z` 当成鼠标位移。
2. **无合成器时另建视觉裁切。** [现有分支][draw]用 [ShapeBounding][bounding]并入脚垫和全部提示；新影子只进视觉层。[GDK 取区域][alpha]只覆盖不透明度超过 50% 的部分，单独的淡影可能整个消失。可试二值小影或省略淡影。[合成开启][composited]时可用 RGBA 柔边；监听[合成状态变化][changed]，恢复合成时清除旧视觉裁切。按[X Shape][shape]，有效输入还要与默认输入区和窗口边界形状相交，旧裁切会同时影响显示和点击。
3. **分开换姿和位移。** [动作调度][motion]按 30 fps 推进，[GTK 帧回调][tick]自身不保证重绘。[现有刷新][refresh]遇到帧、尺寸、倍率、文字和偏好不变就返回。即使姿势未变，也需处理 XY 移窗；局部偏移、影子、提示可点击性或合成状态变化时要更新对应形状并重绘。隐藏时保留现有任务轮询，恢复时防止积累的时间变成一次大位移。
4. **复用图像。** `[帧,尺寸,倍率]` 对应的表面与区域可复用，换肤清缓存；不要为每个高度重新解码。[倍率][scale]把逻辑坐标映射到设备像素，区域平移无需再乘一次；倍率变化要更新身体、脚垫和提示。按每像素 4 字节估算，`W=384、P=64` 每张完整表面多 `4WP×倍率²`，1× 为 96 KiB，2× 为 384 KiB。[整窗重绘][queue]的实际耗时、缓冲数量及进程内存未测；96 MiB 上限只计[缓存的帧表面][cache]。
5. **即时开关。** [面板][panel]可把更改直接交给[当前窗口][configure]，无需重启或重新绑定。建议切换时立即作废旧手势的弹跳资格和待执行的甩出，保留普通拖动；重新开启只接纳新手势。收势期间仍要同步画面、命中和任务文字，动作沿用[安全切点][design]。默认值、是否写入[偏好文件][prefs]、飞行中关闭怎样落定均未决定。

## 实测范围与下一步

先用整数坐标验算上面的单窗口公式：六档 `S`，工作区顶取 −700、0、24，高取 280、422、600、1080，跳过放不下原窗的组合。`P` 取 0、最大可留高度、二者之间不超过 64 的最大值（去重），遍历原范围内的每个 `Y`，`Z` 依次代入 0、1、64、`P`、`2P`。334,740 次代入均保持窗口纵向不越界、地面锚点不变，提示条顶不出窗。这里只检验算式。

在隔离的 Xvfb（2560×1800、无窗口管理器和合成器）、私有 D-Bus、临时 HOME 下，GTK 3.24.52、`GDK_BACKEND=x11`、`GDK_SCALE=1/2`：

- [现有合成测试][tests]每档 6 项通过：连续换姿、隐藏收任务、脚底缩放、贴顶放大、透明孔与身体拖动、收尾跳转（拦截系统打开调用）。按[选测说明][testing]给 `test_desktop.py` 加 `-k paints_consecutive -k unmapped_window -k anchors -k zoom_near -k passes_through -k click_stop_badge` 可复测。
- **独立静态几何检查**：在 280×382 的无边框窗口中，用 `(左,上,宽,高)` 定义身体 `(80,102−z,120,220)`，扣孔 `(90,162−z,10,10)`；提示 `(100,68−z,80,30)`，地面块 `(100,356,80,8)`。先设输入再设视觉形状，调用 `queue_draw()`，等 `after-paint` 后同步，照[服务端读回方法][readback]分别查 `XShapeGetRectangles` 的 2 和 0。两倍率 × `z=0/64` × 提示可点或穿透，共 8 组，两种掩膜与按倍率展开的预期逐像素相同。另测单独 25% 不透明度地面块，GDK 取到空区域。
- **刷新时差**：从地面可点提示切到上移 64、普通提示时，刚设完形状就同步读回，1× 的输入顶已到 38，视觉裁切顶仍为 68，绘制后才到 4；2× 分别为 76、136、8 个设备像素。与 GDK 3.24.52 [直接提交输入形状][submit]、[更新阶段应用视觉形状][update]一致。不能把两次调用当作原子操作；这次没测时差长度或实际漏点率。

几何检查未播放角色、模拟抛物线或测手感。后续按[GTK 验收基线][checks]分别核对每帧实际轮廓和 `after-paint` 间隔，另测快速抓回、飞行中提示出现与消失、连续开关、四边和跨屏。真实合成 X11、XWayland、混合倍率下的闪烁、偏移和穿透仍需实机验证；`Drag`、`DragOut` 配合影子能否表现重量、回弹及落脚是否自然，留给用户看过原型后判断。

[question]: https://github.com/HuaiminHuang/daimao/issues/49
[map]: https://github.com/HuaiminHuang/daimao/issues/47
[backend]: ../../daimao/__main__.py#L119-L124
[window]: ../../daimao/desktop.py#L175-L216
[sizes]: ../../daimao/assets.py#L12
[geometry]: ../../daimao/desktop.py#L221-L246
[badge]: ../../daimao/desktop.py#L60-L85
[draw]: ../../daimao/desktop.py#L361-L394
[mat]: ../../daimao/appearance.py#L47-L87
[cache]: ../../daimao/desktop.py#L35-L143
[events]: ../../daimao/desktop.py#L396-L432
[motion]: ../../daimao/motion.py#L306-L321
[refresh]: ../../daimao/desktop.py#L305-L378
[panel]: ../../daimao/panel.py#L283-L304
[configure]: ../../daimao/desktop.py#L296-L303
[design]: ../design.md#桌面交互与播放
[prefs]: ../../daimao/preferences.py#L14-L75
[tests]: ../../tests/test_desktop.py
[testing]: ../testing.md#选测独立桌宠
[readback]: ../../tests/test_gtk_album.py#L82-L103
[checks]: ../gtk-checks.md#通过条件与诊断输出
[shape]: https://www.x.org/releases/current/doc/xextproto/shape.html
[move]: https://docs.gtk.org/gtk3/method.Window.move.html
[above]: https://docs.gtk.org/gtk3/method.Window.set_keep_above.html
[resize]: https://docs.gtk.org/gtk3/method.Window.resize.html
[monitor]: https://docs.gtk.org/gdk3/method.Display.get_monitor_at_point.html
[area]: https://docs.gtk.org/gdk3/method.Monitor.get_workarea.html
[input]: https://docs.gtk.org/gdk3/method.Window.input_shape_combine_region.html
[bounding]: https://docs.gtk.org/gdk3/method.Window.shape_combine_region.html
[alpha]: https://docs.gtk.org/gdk3/func.cairo_region_create_from_surface.html
[composited]: https://docs.gtk.org/gdk3/method.Screen.is_composited.html
[changed]: https://docs.gtk.org/gdk3/signal.Screen.composited-changed.html
[tick]: https://docs.gtk.org/gtk3/method.Widget.add_tick_callback.html
[scale]: https://docs.gtk.org/gtk3/method.Widget.get_scale_factor.html
[queue]: https://docs.gtk.org/gtk3/method.Widget.queue_draw.html
[submit]: https://github.com/GNOME/gtk/blob/6a0b360d473f7c546314738c0c8dd9829eb9d3c2/gdk/gdkwindow.c#L7182-L7212
[update]: https://github.com/GNOME/gtk/blob/6a0b360d473f7c546314738c0c8dd9829eb9d3c2/gdk/gdkwindow.c#L3935-L3968
