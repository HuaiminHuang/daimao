"""Small GTK controls shared by the task panel pages."""

from gi.repository import Gtk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

from ..contracts.animation import SHOWS

CAPTIONS = {
    "Idle": "待机", "Thinking": "思考", "Working": "工作", "Work": "工作", "WorkLand": "工作收尾",
    "Waiting": "等待确认", "Drag": "拖动", "Groove": "工作律动", "Done": "完成", "Error": "出错",
}


def caption(clip):
    if clip.startswith("Side"):
        return SHOWS["Side"]
    name = clip.removesuffix("In").removesuffix("Out")
    return SHOWS.get(clip, SHOWS.get(name, CAPTIONS.get(name, name)))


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
