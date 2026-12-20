"""Edit one Codex state at a time. Rehearse locally with a separate clock and player."""

from dataclasses import asdict
from time import monotonic

import cairo  # pyright: ignore[reportMissingImports]
from gi.repository import GLib, Gtk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

from .motion import SHOWS, Director
from .panel_widgets import caption, combo, label, line
from .reactions import CHOICE_COUNTS, MAX_TEXT, MODES, STATES, Rule, candidates, decode_rules, wording
from .state import CodexSessions


def roles(view, transition):
    parts = []
    if view.hint:
        parts.append(f"提示 #{view.hint} {STATES[view.state]}")
    if view.actor:
        parts.append(f"动作 #{view.actor}")
    if view.link:
        parts.append(f"跳转 #{view.link} ↗")
    if transition:
        parts.append("等待 180 毫秒" if transition == "delay" else "等待安全切点")
    return "   ·   ".join(parts)


def _example(state, example):
    """Use the real projection and deadlines, with no listener or local index."""
    sessions = CodexSessions()
    states = {"mixed": ("permission", "working", "stopping"), "short": ("working",)}
    for n, status in enumerate(states.get(example, (state,)), 1):
        base = dict(source="codex", session=f"00000000-0000-4000-8000-{n:012d}", turn="preview")
        sessions.feed(dict(base, event="start"), 0)
        if status == "working":
            sessions.feed(dict(base, event="tool_start", id="tool"), 0)
            if example == "short":
                initial = sessions.view(0)
                sessions.feed(dict(base, event="tool_end", id="tool"), 0.12)
                return lambda elapsed: initial if elapsed < 0.12 else sessions.view(elapsed)
        elif status == "request_failed":
            sessions.feed(dict(base, event="step_failed", id="1:example"), 0)
        elif status != "thinking":
            sessions.feed(dict(base, event=status), 0)
    return sessions.view


class ReactionEditor(Gtk.Box):
    def __init__(self, pet, apply):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.pet = pet
        self.apply = apply
        self.timer = None
        self.state = combo("Codex 状态", STATES, "thinking")
        self.mode = combo("行为方式", MODES, "default")
        self.add(line(self.state, self.mode, expand=self.state))
        self.text = Gtk.Entry(max_length=MAX_TEXT)
        self.text.get_accessible().set_name("自定义提示")
        self.add(line(label("提示"), self.text, expand=self.text))
        names = {"": "未选择", **{k: SHOWS[k] for k in candidates(pet.director.shows)}}
        self.choices = [combo(f"候选动作 {i}", names, "") for i in range(1, 4)]
        self.rows = []
        for i, widget in enumerate(self.choices, 1):
            row = line(label(f"动作 {i}"), widget, expand=widget)
            row.set_no_show_all(True)
            self.add(row)
            self.rows.append(row)
        self.note = label(dim=True)
        self.note.set_line_wrap(True)
        self.note.set_max_width_chars(32)
        self.add(self.note)
        self.save = Gtk.Button(label="保存")
        self.save.get_style_context().add_class("suggested-action")
        self.undo = Gtk.Button(label="撤销编辑")
        self.restore = Gtk.Button(label="恢复此项默认")
        self.add(line(self.restore, self.undo, self.save, expand=self.save))
        self.example = combo("预览情景", {"single": "当前状态", "short": "短调用 → 处理",
                                       "mixed": "确认、执行与收尾并存"}, "single")
        self.preview = Gtk.Button(label="本地预览")
        self.add(line(self.example, self.preview, expand=self.example))
        self.sample = label()
        self.sample.set_line_wrap(True)
        self.sample.set_max_width_chars(24)
        self.picture = Gtk.DrawingArea()
        self.picture.set_size_request(112, 112)
        self.picture.connect("draw", self._draw)
        self.result = line(self.picture, self.sample, expand=self.sample)
        self.result.set_no_show_all(True)
        self.add(self.result)
        self.connect("unmap", self._stop)
        self.connect("destroy", self._stop)
        self.preview.connect("clicked", self._preview)
        self.mode.connect("changed", self._layout)
        self.state.connect("changed", self._load)
        self.undo.connect("clicked", self._load)
        self.restore.connect("clicked", self._save, True)
        self.save.connect("clicked", self._save, False)
        self._load()

    def _layout(self, *_):
        mode = self.mode.get_active_id()
        count = max(CHOICE_COUNTS[mode])
        for i, row in enumerate(self.rows):
            row.set_visible(i < count)
            for child in row.get_children():
                child.show()
        repeat = self.state.get_active_id() in ("thinking", "working")
        self.note.set_text(("处理、执行期间循环播放。" if repeat else "每次出现只播一次。")
                           + "可选 3 秒以内的动作，轮换或随机选 2–3 个。")

    def _load(self, *_):
        self._stop()
        state = self.state.get_active_id()
        rule = self.pet.preferences.reactions.get(state, Rule())
        self.mode.set_active_id(rule.mode)
        self.text.set_placeholder_text(f"留空沿用「{STATES[state]}」")
        self.text.set_text(rule.text)
        for i, widget in enumerate(self.choices):
            widget.set_active_id(rule.shows[i] if i < len(rule.shows) else "")
        self._layout()

    def _draft(self, restore=False):
        state = self.state.get_active_id()
        rules = self.pet.preferences.reactions.copy()
        rules.pop(state, None)
        if restore:
            return rules
        names = tuple(w.get_active_id() for w, row in zip(self.choices, self.rows)
                      if row.get_visible() and w.get_active_id())
        rule = Rule(self.mode.get_active_id(), names, self.text.get_text().strip())
        if rule != Rule():
            data = asdict(rule)
            data["shows"] = list(names)
            parsed = decode_rules({state: data}, self.pet.director.shows)
            if not parsed:
                self.note.set_text("请选足互不重复的动作。提示不能包含 #、↗ 或控制字符。")
                return None
            rules.update(parsed)
        return rules

    def _save(self, _, restore):
        rules = self._draft(restore)
        if rules is not None:
            self.apply(reactions=rules)
            self._load()

    def _stop(self, *_):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
        self.result.hide()

    def _preview(self, _):
        self._stop()
        rules = self._draft()
        if rules is None:
            return
        player = Director(self.pet.director.lengths, 0)
        player.set_reactions(rules)
        sample = _example(self.state.get_active_id(), self.example.get_active_id())
        start = monotonic()

        def advance():
            elapsed = monotonic() - start
            view = sample(elapsed)
            frame = player.advance(view, elapsed)
            self.sample.set_text(f"预览 · {wording(view, rules) or '空闲'}\n正在播放：{caption(frame.clip)}")
            try:
                self.image, _ = self.pet.images.get(frame, 112, self.get_scale_factor())
            except (OSError, ValueError, cairo.Error):
                self.note.set_text("预览失败，请检查本地素材。")
                self.result.hide()
                self.timer = None
                return False
            self.picture.queue_draw()
            if elapsed >= 10:
                self.timer = None
                return False
            return True

        if advance():
            self.result.show()
            self.picture.show()
            self.sample.show()
            self.timer = GLib.timeout_add(33, advance)

    def _draw(self, _, ctx):
        ctx.set_source_surface(self.image)
        ctx.paint()
