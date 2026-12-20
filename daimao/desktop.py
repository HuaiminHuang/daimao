"""GTK3/X11 window. Only the visible silhouette accepts pointer events."""

import math
import signal
import sys
from collections import OrderedDict
from dataclasses import replace
from time import monotonic

import cairo  # pyright: ignore[reportMissingImports]
import gi  # pyright: ignore[reportMissingImports]
from PIL import Image

from . import preferences
from .appearance import mat, tinted_png
from .assets import SIZES, Album, data_home
from .listener import Listener
from .motion import SHOWS, Director
from .reactions import wording
from .state import CodexSessions, tracker_for

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
try:
    gi.require_foreign("cairo")
except ImportError:
    # Also support a user-only extraction of the matching python3-gi-cairo.
    gi.__path__.append(str(data_home() / "daimao/gtk/usr/lib/python3/dist-packages/gi"))
    gi.require_foreign("cairo")

# PyGObject resolves namespaces at runtime via GObject introspection.
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

SOURCES = {"standalone": "独立陪伴", "codex": "Codex", "dsh": "DSH"}
LABEL = 38
CACHE_LIMIT = 96 * 1024 * 1024


def _trim(surface, scale):
    """Drop only transparent padding. Keep the original pixel origin for Cairo."""
    pixels = surface.get_width()
    # On little-endian Linux the native ARGB32 bytes are BGRA. Only the
    # fourth byte matters when Pillow measures the alpha bounds.
    if sys.byteorder != "little" or surface.get_format() != cairo.FORMAT_ARGB32:
        return surface
    view = Image.frombuffer("RGBA", (pixels, pixels), surface.get_data(), "raw", "RGBA", 0, 1)
    box = view.getbbox()
    if not box or box == (0, 0, pixels, pixels):
        return surface
    left, top, right, bottom = box
    slim = cairo.ImageSurface(cairo.FORMAT_ARGB32, right - left, bottom - top)
    context = cairo.Context(slim)
    context.set_source_surface(surface, -left, -top)
    context.paint()
    slim.set_device_offset(-left, -top)
    slim.set_device_scale(scale, scale)
    return slim


def _badge(label, state, width, scale):
    """Use the same painted pixels for the caption and the X11 visual shape."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * scale, LABEL * scale)
    surface.set_device_scale(scale, scale)
    ctx = cairo.Context(surface)
    layout = PangoCairo.create_layout(ctx)
    layout.set_text(label, -1)
    layout.set_font_description(Pango.FontDescription("Sans Medium 13px"))
    layout.set_width(194 * Pango.SCALE)
    layout.set_ellipsize(Pango.EllipsizeMode.END)
    ink, _ = layout.get_pixel_extents()
    mid, y = width / 2, LABEL / 2
    ctx.set_source_rgba(0.082, 0.091, 0.17, 0.93)
    ctx.arc(mid + ink.width / 2 + 1, y, 15, -math.pi / 2, math.pi / 2)
    ctx.arc(mid - ink.width / 2 - 1, y, 15, math.pi / 2, 3 * math.pi / 2)
    ctx.close_path()
    ctx.fill()
    tint = {
        "waiting": (1.0, 0.85, 0.42),
        "error": (1.0, 0.69, 0.61),
        "done": (0.61, 1.0, 0.79),
    }.get(state, (1.0, 1.0, 1.0))
    ctx.set_source_rgb(*tint)
    ctx.move_to(round(mid - ink.width / 2 - ink.x), round(y - ink.height / 2 - ink.y))
    PangoCairo.show_layout(ctx, layout)
    return surface, Gdk.cairo_region_create_from_surface(surface)


class Images:
    """Premultiplied, pre-scaled display frames with a bounded LRU cache."""

    def __init__(self, album):
        self.album = album
        self.cache = OrderedDict()
        self.bytes = 0
        self.skin = "original"

    def set_skin(self, skin):
        if self.skin != skin:
            self.skin = skin
            self.cache.clear()
            self.bytes = 0

    def get(self, frame, size, scale):
        key = (frame, size, scale)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        path = self.album.path(frame)
        try:
            raw = (cairo.ImageSurface.create_from_png(str(path)) if self.skin == "original"
                   else tinted_png(path, self.skin))
        except cairo.Error as exc:
            raise ValueError(f"无法解码 {path}") from exc
        pixels = size * scale
        if pixels == raw.get_width():
            image = raw
        else:
            image = cairo.ImageSurface(cairo.FORMAT_ARGB32, pixels, pixels)
            ctx = cairo.Context(image)
            ctx.scale(pixels / raw.get_width(), pixels / raw.get_height())
            ctx.set_source_surface(raw)
            ctx.get_source().set_filter(cairo.FILTER_GOOD)
            ctx.paint()
        # Hit testing uses the uncropped canvas, including holes in the silhouette.
        image.set_device_scale(scale, scale)
        region = Gdk.cairo_region_create_from_surface(image)
        if region.is_empty():
            raise ValueError(f"空白画面：{path}")
        image.set_device_scale(1, 1)
        image = _trim(image, scale)
        image.set_device_scale(scale, scale)
        cost = image.get_stride() * image.get_height()
        while self.cache and self.bytes + cost > CACHE_LIMIT:
            oldest, old_size, old_scale = next(iter(self.cache))
            # At maximum zoom the full five-second idle may not fit. Evicting
            # its first frame now would force a decode on every subsequent tick.
            if oldest.clip == frame.clip == "Idle" and (old_size, old_scale) == (size, scale):
                return image, region
            _, (old, _) = self.cache.popitem(last=False)
            self.bytes -= old.get_stride() * old.get_height()
        self.cache[key] = image, region
        self.bytes += cost
        return image, region


class Companion:
    def __init__(self, album: Album, source="standalone", size=240, app=None):
        self.images = Images(album)
        self.tracker = tracker_for("standalone")
        self._link = self._link_press = None
        self.director = Director(album.lengths, monotonic())
        self.preferences = prefs = preferences.load(album.lengths)
        self.director.set_routine(prefs.mode, prefs.show, prefs.interval)
        self.images.set_skin(prefs.skin)
        self._mat_key = self._mat = None
        self.panel = None
        self.source = "standalone"
        self.listener = None
        self._poll_id = None
        self._last_read = 0.0
        self.view = self.tracker.view(monotonic())
        self.label = ""
        self.frame = None
        self.image = None
        self._rendered = None
        self._badge_key = None
        self._caption = None
        self._notice = ""
        self._notice_until = 0.0
        self._hover = None
        self._press = None
        self._popup = None
        self._closed = False
        self.failed = False
        self.size = size
        self.window = w = Gtk.Window(title="呆猫 · Daimao")
        if app:
            w.set_application(app)
        visual = w.get_screen().get_rgba_visual()
        if visual is None or not w.get_display().supports_input_shapes():
            raise RuntimeError("桌面缺少透明视觉或 X11 输入形状支持")
        w.set_visual(visual)
        w.set_app_paintable(True)
        w.set_decorated(False)
        w.set_resizable(False)
        w.set_keep_above(True)
        w.set_skip_taskbar_hint(True)
        w.set_skip_pager_hint(True)
        w.set_accept_focus(False)
        w.set_focus_on_map(False)
        w.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        w.set_size_request(self.width, size + LABEL)
        w.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        w.connect("draw", self._draw)
        w.connect("button-press-event", self._button)
        w.connect("motion-notify-event", self._motion)
        w.connect("button-release-event", self._release)
        w.connect("leave-notify-event", self._leave)
        w.connect("destroy", self._shutdown)
        display = w.get_display()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        area = monitor.get_workarea()
        w.move(area.x + area.width - self.width - 24, area.y + area.height - size - LABEL - 18)
        try:
            self.bind(source)
            w.realize()
            self.refresh()
            w.show_all()
            # Decode during GTK's update phase. A free-running timeout could
            # replace a slow first-pass frame before GTK got to paint it.
            w.add_tick_callback(self._tick)
        except BaseException:
            self.close()
            raise

    @property
    def width(self):
        return max(240, self.size)

    @property
    def foot(self):
        return LABEL + round(0.928 * self.size)

    def anchor(self):
        x, y = self.window.get_position()
        return x + self.width // 2, y + self.foot

    def _move(self, x, y):
        display = self.window.get_display()
        area = display.get_monitor_at_point(int(x + self.width / 2), int(y + self.foot)).get_workarea()
        x = min(max(x, area.x), area.x + area.width - self.width)
        y = min(max(y, area.y), area.y + area.height - self.size - LABEL)
        self.window.move(round(x), round(y))

    def resize(self, size):
        x, y = self.anchor()
        self.size = size
        self.window.set_size_request(self.width, size + LABEL)
        self.window.resize(self.width, size + LABEL)
        self._move(x - self.width // 2, y - self.foot)
        self.refresh()

    def bind(self, source):
        if source not in SOURCES:
            raise ValueError("未知来源")
        if source == self.source:
            return
        if source == "standalone":
            self._disconnect()
        elif not self.listener:
            self.listener = Listener()
            # A hidden window can lose its frame clock for an entire task.
            self._poll_id = GLib.timeout_add(100, self._poll_if_paused)
        else:
            # No callback queued by the previous binding can be replayed.
            self.listener.discard()
        self.source = source
        self.tracker = tracker_for(source)
        self._link = self._link_press = None
        self.view = self.tracker.view(monotonic())
        self.director.rebind(monotonic())
        if source == "codex":
            self.director.set_reactions(self.preferences.reactions)
        self._notice_until = 0.0
        self._hover = None

    def play(self, name):
        if self.view.state == "idle" and not self.director.dragging:
            self.director.request(name)

    def open_panel(self, page=None):
        from .panel import Panel

        def closed(panel):
            setattr(self, "_panel_page", panel.pages.get_visible_child_name())
            self.panel = None

        if self.panel is None:
            self.panel = Panel(self, SOURCES, page or getattr(self, "_panel_page", None))
            self.panel.connect("destroy", closed)
        elif page:
            self.panel.pages.set_visible_child_name(page)
        self.panel.present()
        return self.panel

    def open_thread(self, sessions, number):
        if sessions is not self.tracker or not isinstance(sessions, CodexSessions):
            return
        uri = sessions.uri(number)
        if uri:
            try:
                if Gtk.show_uri_on_window(self.window, uri, Gtk.get_current_event_time()):
                    return
            except GLib.Error:
                pass
        self._notice = "无法打开会话，请检查 Codex"
        self._notice_until = monotonic() + 3

    def configure(self, **changes):
        prefs = replace(self.preferences, **changes)
        if changes.keys() & {"mode", "show", "interval"}:
            self.director.set_routine(prefs.mode, prefs.show, prefs.interval)
        if "reactions" in changes and self.source == "codex":
            self.director.set_reactions(prefs.reactions)
        self.preferences = prefs
        self.images.set_skin(prefs.skin)
        self.refresh()
        preferences.save(prefs)

    def _tick(self, widget, clock):
        if self._closed:
            return False
        try:
            self.refresh()
        except (OSError, ValueError, cairo.Error) as exc:
            print(f"呆猫：{exc}", file=sys.stderr)
            self.failed = True
            self.close()
            return False
        return True

    def _read_events(self, now):
        self._last_read = now
        if self.listener:
            for packet in self.listener.drain():
                self.tracker.feed(packet, now)
        view = self.tracker.view(now)
        if view != self.view:
            self._notice_until = 0.0
        self.view = view

    def _poll_if_paused(self):
        now = monotonic()
        if now - self._last_read >= 0.1:
            self._read_events(now)
        return True

    def refresh(self):
        now = monotonic()
        self._read_events(now)
        if self._hover and now >= self._hover:
            if self.frame and self.frame.clip == "Idle" and not self._popup and not self._press:
                self.play("Caught")
            self._hover = 0.0
        label = wording(self.view, self.preferences.reactions) if self.source == "codex" else self.view.label
        self._link = self.view.link
        if label and (not self._link or self.view.state == "stopping"):
            label = f"{SOURCES[self.source]} · {label}"
        self.label = self._notice if now < self._notice_until else label
        if now < self._notice_until:
            self._link = None
        self.frame = self.director.advance(self.view, now)
        scale = self.window.get_scale_factor()
        key = self.frame, self.size, scale, self.label, self.preferences
        if self._rendered == key:
            return
        self.image, region = self.images.get(self.frame, self.size, scale)
        mat_key = self.preferences.scene, self.size, scale
        if self._mat_key != mat_key:
            self._mat = mat(*mat_key) if self.preferences.scene != "none" else None
            self._mat_key = mat_key
        badge_key = self.label, self.view.state, self.width, scale
        if badge_key != self._badge_key:
            self._caption = _badge(*badge_key) if self.label else None
            self._badge_key = badge_key
        window = self.window.get_window()
        if window:
            shape = region.copy()
            shape.translate((self.width - self.size) // 2, LABEL)
            if self._link and self._caption:
                shape.union(self._caption[1])
            window.input_shape_combine_region(shape, 0, 0)
            if not self.window.get_screen().is_composited():
                # Xvfb and legacy X servers need a binary visual cutout too.
                if self._mat:
                    floor = self._mat[1].copy()
                    floor.translate((self.width - self.size) // 2, LABEL)
                    shape.union(floor)
                if self._caption:
                    shape.union(self._caption[1])
                window.shape_combine_region(shape, 0, 0)
        self._rendered = key
        self.window.queue_draw()

    def _draw(self, widget, ctx):
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)
        if self._mat:
            ctx.set_source_surface(self._mat[0], (self.width - self.size) // 2, LABEL)
            ctx.paint()
        if self.image:
            ctx.set_source_surface(self.image, (self.width - self.size) // 2, LABEL)
            ctx.paint()
        if self._caption:
            ctx.set_source_surface(self._caption[0])
            ctx.paint()
        return True

    def _button(self, widget, event):
        if event.type != Gdk.EventType.BUTTON_PRESS:
            return True
        self._hover = 0.0
        if event.button == 3:
            self._menu(event)
        elif event.button == 1 and event.y < LABEL:
            self._link_press = self._link
        elif event.button == 1:
            self._press = (event.x_root, event.y_root, *self.window.get_position())
        return True

    def _motion(self, widget, event):
        if self._press:
            px, py, x, y = self._press
            dx, dy = event.x_root - px, event.y_root - py
            if self.director.dragging or dx * dx + dy * dy >= 25:
                self.director.drag(True)
                self._move(x + dx, y + dy)
        elif self._hover is None and LABEL <= event.y < LABEL + self.size * 0.66:
            self._hover = monotonic() + 0.35
        return True

    def _release(self, widget, event):
        if event.button == 1 and self._link_press:
            number, self._link_press = self._link_press, None
            if (number == self._link and self._caption
                    and self._caption[1].contains_point(int(event.x), int(event.y))):
                self.open_thread(self.tracker, number)
            return True
        if event.button == 1 and self._press:
            self._press = None
            if self.director.dragging:
                self.director.drag(False)
            else:
                self.play("Pet")
        return True

    def _leave(self, *args):
        self._hover = None
        return False

    def _choose(self, source):
        try:
            self.bind(source)
        except OSError:
            self._notice = "无法监听，请检查其他呆猫进程"
            self._notice_until = monotonic() + 3

    def _menu(self, event):
        self._popup = menu = Gtk.Menu()

        def item(parent, text, fn=None):
            button = Gtk.MenuItem.new_with_label(text)
            if fn:
                button.connect("activate", lambda _: fn())
            parent.append(button)
            return button

        def submenu(text, options, selected, action):
            child = Gtk.Menu()
            button = item(menu, text)
            button.set_submenu(child)
            for key, label in options.items():
                item(child, ("✓  " if selected == key else "    ") + label, lambda k=key: action(k))
            return button

        title = SOURCES[self.source]
        if self.source != "standalone":
            title += " · " + (self.view.label or ("已收到事件" if self.view.connected else "等待首个事件"))
        item(menu, title).set_sensitive(False)
        item(menu, "任务面板与设置…", self.open_panel)
        menu.append(Gtk.SeparatorMenuItem())
        submenu("任务来源", SOURCES, self.source, self._choose)
        submenu("显示大小", {n: f"{n} px" for n in SIZES}, self.size, self.resize)
        shows = {name: SHOWS[name] for name in self.director.shows}
        short = ("Wave", "Foxtail", "Nibble", "Row", "Dance", "Side", "DozePeek", "Sleep")
        submenu("快捷点播", {k: shows[k] for k in short if k in shows}, None,
                self.play).set_sensitive(self.view.state == "idle")
        from .panel import GROUPS

        catalog = Gtk.Menu()
        item(menu, "点播动作").set_submenu(catalog)
        item(catalog, "打开动作页…", lambda: self.open_panel("actions"))
        catalog.append(Gtk.SeparatorMenuItem())
        for title, names in GROUPS.items():
            entries = {k: label for k, label in shows.items() if k in names}
            if entries:
                child = Gtk.Menu()
                category = item(catalog, title)
                category.set_sensitive(self.view.state == "idle")
                category.set_submenu(child)
                for key, text in entries.items():
                    item(child, text, lambda k=key: self.play(k))
        menu.append(Gtk.SeparatorMenuItem())
        item(menu, "退出呆猫", self.close)
        menu.connect("deactivate", lambda _: setattr(self, "_popup", None))
        menu.show_all()
        menu.popup_at_pointer(event)

    def _disconnect(self):
        if self._poll_id is not None:
            GLib.source_remove(self._poll_id)
            self._poll_id = None
        if self.listener:
            self.listener.close()
            self.listener = None

    def _shutdown(self, *_):
        self._closed = True
        if self.panel:
            self.panel.destroy()
        self._disconnect()

    def close(self):
        if not self._closed:
            self.window.destroy()


def run(album, source, size, play, open_panel=False):
    if not Gtk.init_check()[0]:
        raise RuntimeError("无法连接 X11 DISPLAY，请检查 XWayland")
    app = Gtk.Application(
        application_id="io.github.HuaiminHuang.Daimao", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE
    )
    pet = None

    def launch(_, command):
        nonlocal pet
        try:
            _, mode, pixels, show, path, *options = command.get_arguments()
            dimension = int(pixels)
            if mode == "-":
                mode = pet.source if pet else "standalone"
            if mode not in SOURCES or (dimension and dimension not in SIZES):
                raise ValueError("启动参数无效")
            if str(album.root) != path:
                raise ValueError("切换素材目录前请先退出当前呆猫")
            if not pet:
                pet = Companion(album, mode, dimension or 240, app)
            else:
                pet.bind(mode)
                pet.refresh()
                if dimension:
                    pet.resize(dimension)
            if show != "-":
                pet.play(show)
            if options == ["settings"]:
                pet.open_panel()
        except (ValueError, OSError, RuntimeError, cairo.Error) as exc:
            print(f"呆猫：{exc}", file=sys.stderr)
            return 1
        return 0

    def stop(*_):
        if pet:
            pet.close()
        app.quit()

    app.connect("command-line", launch)
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    try:
        args = ["daimao", source or "-", str(size or 0), play or "-", str(album.root)]
        status = app.run(args + (["settings"] if open_panel else []))
    finally:
        if pet:
            pet.close()
    return status or int(pet is not None and pet.failed)
