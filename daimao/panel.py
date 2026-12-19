"""GTK controls for a running Companion. No event payloads or task commands."""

from gi.repository import Gdk, GLib, Gtk, Pango  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

from .appearance import SCENES, SKINS
from .assets import SIZES
from .motion import FPS, SHOWS

MODES = {"random": "随机小动作", "idle": "纯待机", "loop": "连续循环", "interval": "间隔播放"}
GROUPS = {
    "互动": {"Pet", "Caught", "Wave", "Look", "Listen", "Rub", "Peekaboo", "Bow",
             "CupEar", "Hesitate", "Hush", "Wash"},
    "玩耍": {"FoxtailIdle", "Foxtail", "Nibble", "Flutter", "Toss", "Fumble", "ReachHop"},
    "户外": {"Walk", "Side", "Trail", "Row", "Duckling", "Harvest", "Bloom"},
    "战斗": {"Boxer", "FanStrike", "Parasol", "Potion", "Dizzy"},
    "表演": {"Drum", "Gong", "Horn", "Dance", "Shuffle", "Encore", "Shades", "Ten", "Clear", "Photo"},
    "休息": {"Sleep", "DozePeek"},
}
CAPTIONS = {
    "Idle": "待机", "Thinking": "思考", "Working": "工作", "Work": "工作", "WorkLand": "工作收尾",
    "Waiting": "等待确认", "Drag": "拖动", "Groove": "工作律动", "Done": "完成", "Error": "出错",
}


def caption(clip):
    if clip.startswith("Side"):
        return SHOWS["Side"]
    name = clip.removesuffix("In").removesuffix("Out")
    return SHOWS.get(clip, SHOWS.get(name, CAPTIONS.get(name, name)))


def group(name):
    return next((label for label, members in GROUPS.items() if name in members), "更多")


def label(text="", dim=False):
    widget = Gtk.Label(label=text, xalign=0)
    if dim:
        widget.get_style_context().add_class("dim-label")
    return widget


def combo(title, values, current):
    widget = Gtk.ComboBoxText()
    widget.get_accessible().set_name(title)
    for key, text in values.items():
        widget.append(str(key), text)
    widget.set_active_id(str(current))
    return widget


def line(*children, expand=None):
    box = Gtk.Box(spacing=8)
    for child in children:
        box.pack_start(child, child is expand, child is expand, 0)
    return box


class Panel(Gtk.Window):
    def __init__(self, pet, sources):
        super().__init__(title="呆猫 · 任务面板")
        self.pet = pet
        self.sources = sources
        self.syncing = False
        self.shows = pet.director.shows
        prefs = pet.preferences
        self.selected = prefs.show or next(iter(self.shows), None)
        self.set_position(Gtk.WindowPosition.CENTER)
        monitor = pet.window.get_display().get_monitor_at_window(pet.window.get_window())
        area = monitor.get_workarea()
        self.set_default_size(min(480, area.width - 40), min(610, area.height - 88))
        header = Gtk.HeaderBar(title=self.get_title(), show_close_button=True)
        self.set_titlebar(header)
        outer = Gtk.ScrolledWindow()
        outer.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.add(outer)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=11, margin=16)
        outer.add(body)
        self.now = label()
        self.now.set_ellipsize(Pango.EllipsizeMode.END)
        body.add(line(label("正在播放", True), self.now, expand=self.now))
        self.source = combo("任务来源", sources, pet.source)
        self.size = combo("显示大小", {n: f"{n} px" for n in SIZES}, pet.size)
        self.skin = combo("衣服配色", SKINS, prefs.skin)
        self.scene = combo("桌面场景", SCENES, prefs.scene)
        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        body.add(grid)
        for i, (title, widget) in enumerate((("任务来源", self.source), ("大小", self.size),
                                             ("衣服配色", self.skin), ("场景", self.scene))):
            widget.set_hexpand(True)
            grid.attach(label(title), i % 2 * 2, i // 2, 1, 1)
            grid.attach(widget, i % 2 * 2 + 1, i // 2, 1, 1)
        body.add(Gtk.Separator())
        self.mode = combo("常驻模式", MODES, prefs.mode)
        self.interval = Gtk.SpinButton.new_with_range(5, 600, 5)
        self.interval.set_value(prefs.interval)
        self.interval.set_numeric(True)
        self.interval.get_accessible().set_name("两次播放之间待机的秒数")
        body.add(line(label("空闲时"), self.mode, label("间隔"), self.interval, label("秒"), expand=self.mode))
        self.summary = label(dim=True)
        self.summary.set_line_wrap(True)
        self.summary.set_max_width_chars(36)
        body.add(self.summary)
        self.search = Gtk.SearchEntry(placeholder_text="搜索动作名或英文名  (Ctrl+F)")
        self.search.get_accessible().set_name("搜索动作")
        groups = dict.fromkeys(group(name) for name in self.shows)
        self.category = combo("动作分类", {"all": f"全部 · {len(self.shows)}",
                                           **{k: k for k in groups}}, "all")
        body.add(line(self.search, self.category, expand=self.search))
        self.viewport = viewport = Gtk.ScrolledWindow()
        viewport.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        viewport.set_min_content_height(110)
        viewport.set_shadow_type(Gtk.ShadowType.IN)
        body.pack_start(viewport, True, True, 0)
        self.list = Gtk.ListBox(activate_on_single_click=False)
        self.list.set_placeholder(label("没有匹配的动作，请换个关键词或分类"))
        viewport.add(self.list)
        self.rows = []
        for name, frames in self.shows.items():
            row = Gtk.ListBoxRow()
            row.name = name
            title = label(SHOWS[name])
            title.set_ellipsize(Pango.EllipsizeMode.END)
            title.set_tooltip_text(f"{SHOWS[name]} · {name}")
            duration = "睡到唤醒" if frames is None else f"{frames / FPS:.2f} 秒"
            button = Gtk.Button.new_from_icon_name("media-playback-start-symbolic", Gtk.IconSize.BUTTON)
            button.set_relief(Gtk.ReliefStyle.NONE)
            button.set_tooltip_text("点播 · " + SHOWS[name])
            button.get_accessible().set_name("点播" + SHOWS[name])
            button.set_can_focus(False)
            button.connect("clicked", lambda _, r=row: self._play(r))
            content = line(title, label(duration, True), button, expand=title)
            content.set_margin_start(12)
            content.set_margin_end(5)
            row.add(content)
            self.list.add(row)
            self.rows.append(row)
        self.play = Gtk.Button(label="点播")
        self.play.get_style_context().add_class("suggested-action")
        self.pin = Gtk.Button(label="设为常驻")
        self.selection = label()
        self.selection.set_ellipsize(Pango.EllipsizeMode.END)
        body.add(line(self.selection, self.pin, self.play, expand=self.selection))
        self.message = label(dim=True)
        self.message.set_line_wrap(True)
        self.message.set_max_width_chars(36)
        body.add(self.message)
        self.list.connect("row-selected", self._select)
        self.list.connect("row-activated", lambda _, row: self._play(row))
        self.search.connect("changed", self._filter)
        self.search.connect("activate", lambda _: self._play(self.list.get_selected_row()))
        self.category.connect("changed", self._filter)
        self.pin.connect("clicked", self._pin)
        self.play.connect("clicked", lambda _: self._play(self.list.get_selected_row()))
        self.mode.connect("changed", lambda w: self._routine(w.get_active_id()))
        self.interval.connect("value-changed", lambda w: self._apply(interval=w.get_value_as_int()))
        self.skin.connect("changed", lambda w: self._apply(skin=w.get_active_id()))
        self.scene.connect("changed", lambda w: self._apply(scene=w.get_active_id()))
        self.source.connect("changed", self._source)
        self.size.connect("changed", self._size)
        self.connect("key-press-event", self._key)
        self.show_all()
        self.list.set_filter_func(self._matches)
        self.list.select_row(next((r for r in self.rows if r.name == self.selected), None))
        self._sync()
        self.search.grab_focus()
        timer = GLib.timeout_add(200, self._sync)
        self.connect("destroy", lambda *_: GLib.source_remove(timer))

    def _key(self, _, event):
        if event.keyval == Gdk.KEY_Escape:
            self.destroy()
        elif event.state & Gdk.ModifierType.CONTROL_MASK and event.keyval == Gdk.KEY_f:
            self.search.grab_focus()
        else:
            return False
        return True

    def _matches(self, row):
        key = self.category.get_active_id()
        query = self.search.get_text().strip().casefold()
        return (key == "all" or key == group(row.name)) and query in (SHOWS[row.name] + row.name).casefold()

    def _filter(self, *_):
        self.list.invalidate_filter()
        row = next((r for r in self.rows if self._matches(r)), None)
        self.list.select_row(row)
        self.viewport.get_vadjustment().set_value(0)

    def _select(self, _, row):
        self.selected = row.name if row else None
        self.selection.set_text(SHOWS[self.selected] if self.selected else "未选择动作")
        self.pin.set_sensitive(bool(row))
        self._sync()

    def _play(self, row):
        if row and self.play.get_sensitive():
            self.list.select_row(row)
            self.pet.play(row.name)
            self.message.set_text("已点播 · " + SHOWS[row.name] + "，将在动作衔接处播放")

    def _pin(self, _):
        interval = self.pet.preferences.mode == "interval" and self.selected != "Sleep"
        self._routine("interval" if interval else "loop")

    def _routine(self, mode):
        if self.syncing:
            return
        if mode in ("interval", "loop"):
            if not self.selected or mode == "interval" and self.selected == "Sleep":
                self.message.set_text("间隔播放需选择限时动作；打盹请选择连续循环。")
                self._sync()
                return
            self._apply(mode=mode, show=self.selected)
        else:
            self._apply(mode=mode, show=None)

    def _apply(self, **changes):
        if self.syncing:
            return
        try:
            self.pet.configure(**changes)
            self.message.set_text("已保存 · 任务和拖动会优先响应")
        except OSError:
            self.message.set_text("本次已生效，无法保存。请检查配置目录权限。")
        self._sync()

    def _source(self, widget):
        if not self.syncing:
            try:
                self.pet.bind(widget.get_active_id())
                self.message.set_text("任务来源仅本次有效，重启后需重新选择。")
            except OSError:
                self.message.set_text("无法监听，请检查其他呆猫进程。")
            self._sync()

    def _size(self, widget):
        if not self.syncing:
            self.pet.resize(int(widget.get_active_id()))

    def _sync(self):
        pet = self.pet
        prefs = pet.preferences
        self.syncing = True
        self.source.set_active_id(pet.source)
        self.size.set_active_id(str(pet.size))
        self.mode.set_active_id(prefs.mode)
        self.syncing = False
        self.interval.set_sensitive(prefs.mode == "interval")
        free = pet.view.state == "idle" and not pet.director.dragging
        self.list.set_sensitive(free)
        self.play.set_sensitive(free and self.selected is not None)
        status = pet.label or self.sources[pet.source]
        self.now.set_text(f"{caption(pet.frame.clip)}    ·    {status}")
        self.now.set_tooltip_text(self.now.get_text())
        if prefs.mode == "random":
            summary = "待机约 22–42 秒后，随机做一个小动作。"
        elif prefs.mode == "idle":
            summary = "空闲时只播待机，仍可点播或互动。"
        else:
            summary = "常驻 · " + SHOWS[prefs.show]
            if prefs.show == "Sleep":
                summary += "，被唤醒后会再入睡。"
            elif prefs.mode == "interval":
                summary += f"，每次播完待机 {prefs.interval} 秒。"
            else:
                summary += "，点播或任务结束后继续。"
        self.summary.set_text(summary)
        if not self.message.get_text():
            self.message.set_text("选中动作后可设为常驻 · 回车点播 · Esc 关闭")
        return True
