"""Codex session rows and opt-in local previews for the GTK panel."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import localtime, monotonic, strftime, time

from gi.repository import Gtk, Pango  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

from ..reactions import STATES
from ..state import SessionRow
from ..thread_index import previews
from .widgets import label, line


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


class ThreadButton(Gtk.Button):
    """Keep the click target and keyboard focus while a session changes state."""

    def __init__(self, row: SessionRow):
        super().__init__()
        number = label(f"#{row.number}", True)
        number.set_width_chars(3)
        self.heading = label()
        self.heading.set_ellipsize(Pango.EllipsizeMode.END)
        self.status = label()
        self.stamp = label(dim=True)
        self.snippet = label(dim=True)
        self.snippet.set_ellipsize(Pango.EllipsizeMode.END)
        action = label("打开 ↗" if row.can_open else "—")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.add(line(number, self.heading, self.status, self.stamp, action, expand=self.heading))
        box.add(self.snippet)
        self.add(box)
        self.set_tooltip_text("在 Codex 打开 ↗" if row.can_open else "无会话链接")
        self.set_sensitive(row.can_open)
        self.show_all()

    def update_row(self, row: SessionRow, stamp, title, intro):
        self.heading.set_text(title or row.label)
        self.status.set_text(row.label)
        self.status.set_visible(bool(title))
        self.stamp.set_text(stamp)
        self.snippet.set_text("开头 · " + intro if intro else "")
        self.snippet.set_visible(bool(intro))
        self.get_accessible().set_name(
            f"会话 #{row.number} {title} {row.label} {stamp} {intro} {self.get_tooltip_text()}"
        )


class SessionList(Gtk.Box):
    def __init__(self, open_thread):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.open_thread = open_thread
        self._buttons = {}
        self._shown = None
        self._reader = ThreadPoolExecutor(max_workers=1)
        self._pending = None
        self._ids = {}
        self._details = {}
        self._next_read = 0
        self.connect("destroy", lambda *_: self._reader.shutdown(wait=False, cancel_futures=True))

    def _sync_previews(self, ids):
        if ids != self._ids:
            if self._pending:
                self._pending.cancel()
                self._pending = None
            self._details = {n: text for n, text in self._details.items() if ids.get(n) == self._ids.get(n)}
            self._ids = ids
            self._next_read = 0
        if self._pending and self._pending.done():
            self._details = self._pending.result()
            self._pending = None
        if ids and not self._pending and monotonic() >= self._next_read:
            home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
            self._pending = self._reader.submit(previews, home, ids)
            self._next_read = monotonic() + 5

    def sync(self, tracker, view, show_previews):
        rows = view.rows
        self._sync_previews(view.thread_ids() if show_previews else {})
        if self._shown == (tracker, rows, self._details):
            return
        self._shown = (tracker, rows, self._details)
        for key in self._buttons.keys() - {(tracker, row.number) for row in rows}:
            self._buttons.pop(key).destroy()
        offset = time() - monotonic()
        for position, row in enumerate(rows):
            key = tracker, row.number
            if key not in self._buttons:
                button = self._buttons[key] = ThreadButton(row)
                button.connect("clicked", lambda _, n=row.number: self.open_thread(tracker, n))
                self.add(button)
            button = self._buttons[key]
            self.reorder_child(button, position)
            stamp = strftime("%H:%M:%S", localtime(offset + row.changed))
            button.update_row(row, stamp, *self._details.get(row.number, ("", "")))
