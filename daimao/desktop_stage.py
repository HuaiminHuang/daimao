"""Position the GTK window and use the same layers for painting and X11 shapes."""

import math
from functools import lru_cache

import cairo  # pyright: ignore[reportMissingImports]
from gi.repository import Gdk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

from .bounce import Flight

LABEL = 38


def _surface(width, height, scale):
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * scale, height * scale)
    image.set_device_scale(scale, scale)
    return image


def _compress(image, size, scale, foot, amount):
    # Recompute the silhouette from the short-lived result, including holes.
    surface = _surface(size, size, scale)
    ctx = cairo.Context(surface)
    ctx.translate(0, foot * amount)
    ctx.scale(1, 1 - amount)
    ctx.set_source_surface(image)
    ctx.paint()
    return surface, Gdk.cairo_region_create_from_surface(surface)


@lru_cache(maxsize=8)
def _shadow(size, scale, lift, composited):
    radius = round(size * 0.045)
    surface = _surface(size, 2 * radius, scale)
    ctx = cairo.Context(surface)
    ctx.translate(size / 2, radius)
    fraction = lift / (size * 0.30)
    ctx.scale(size * (0.23 - 0.08 * fraction), radius * (1 - 0.35 * fraction))
    if composited:
        shade = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
        shade.add_color_stop_rgba(0, 0.08, 0.06, 0.16, 0.35 - 0.16 * fraction)
        shade.add_color_stop_rgba(1, 0.08, 0.06, 0.16, 0)
        ctx.set_source(shade)
    else:
        # Binary ShapeBounding cannot represent a translucent gradient.
        ctx.scale(0.8, 0.6)
        ctx.set_source_rgb(0.23, 0.22, 0.31)
    ctx.arc(0, 0, 1, 0, math.tau)
    ctx.fill()
    return surface, Gdk.cairo_region_create_from_surface(surface)


class Stage:
    def __init__(self, window, size, enabled):
        self.window = window
        self.size = size
        self.enabled = enabled
        self.flight = None
        self.offset = self.lift = 0
        self.layers = []
        self._dimensions = None
        self._cutout = False

    @property
    def width(self):
        return max(240, self.size)

    @property
    def foot(self):
        return LABEL + round(0.928 * self.size)

    def anchor(self):
        x, y = self.window.get_position()
        return x + self.width // 2, y + self.offset + self.foot

    def grab(self):
        x, y = self.anchor()
        if self.flight:
            # Rebase the new drag on the visible feet, discarding all momentum.
            self.flight = None
            return self.move(x, y - self.lift)
        return x, y

    def bounds(self, x, y):
        display = self.window.get_display()
        area = display.get_monitor_at_point(int(x), int(y)).get_workarea()
        left, top = area.x + self.width // 2, area.y + self.foot
        right = left + max(0, area.width - self.width)
        bottom = top + max(0, area.height - self.size - LABEL)
        return left, top, right, bottom

    def move(self, x, y, bounds=None):
        left, top, right, bottom = bounds or self.bounds(x, y)
        x = round(min(max(x, left), right))
        y = round(min(max(y, top), bottom))
        # Near the top, put the unused headroom below the ground instead.
        pad = min(round(self.size * 0.30), bottom - top) if self.enabled or self.flight else 0
        self.offset = min(pad, y - top)
        self.lift = min(self.offset, round(self.flight.z)) if self.flight else 0
        dimensions = self.width, self.size + LABEL + pad
        if dimensions != self._dimensions:
            self._dimensions = dimensions
            self.window.set_size_request(*dimensions)
            self.window.resize(*dimensions)
        self.window.move(x - self.width // 2, y - self.foot - self.offset)
        return x, y

    def enable(self, enabled):
        self.enabled = enabled
        if self.flight:
            self.flight.settle()
        else:
            self.move(*self.anchor())

    def resize(self, size):
        x, y = self.anchor()
        self.flight = None
        self.size = size
        self.move(x, y)

    def release(self, x, y, event, velocity, now):
        bounds = self.bounds(event.x_root, event.y_root)
        x, y = self.move(x, y, bounds)
        if velocity:
            self.flight = Flight(x, y, velocity, self.size, bounds, now)

    def advance(self, now, paused):
        if flight := self.flight:
            if not flight.advance(now, paused):
                self.flight = None
            self.move(flight.x, flight.y, flight.bounds)
        compression = self.flight.compression if self.flight else 0
        return self.offset, self.lift, compression, self.window.get_screen().is_composited()

    def compose(self, body, mat, caption, link, scale, layout):
        offset, lift, compression, composited = layout
        self.caption_y = offset - lift
        x = (self.width - self.size) // 2
        self.layers = []
        inputs, visible = cairo.Region([]), cairo.Region([])

        def add(layer, left, top, clickable=False):
            image, region = layer
            self.layers.append((image, left, top))
            if composited and not clickable:
                return
            shape = region.copy()
            shape.translate(left, top)
            if clickable:
                inputs.union(shape)
            if not composited:
                visible.union(shape)

        if mat:
            add(mat, x, offset + LABEL)
        elif self.enabled or self.flight:
            shadow = _shadow(self.size, scale, lift, composited)
            add(shadow, x, offset + self.foot - round(self.size * 0.045))
        if compression:
            body = _compress(body[0], self.size, scale, self.foot - LABEL, compression)
        add(body, x, self.caption_y + LABEL, True)
        if caption:
            add(caption, 0, self.caption_y, bool(link))
        if window := self.window.get_window():
            window.input_shape_combine_region(inputs, 0, 0)
            if not composited or self._cutout:
                window.shape_combine_region(None if composited else visible, 0, 0)
            self._cutout = not composited
        self.window.queue_draw()

    def draw(self, widget, ctx):
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)
        for image, left, top in self.layers:
            ctx.set_source_surface(image, left, top)
            ctx.paint()
        return True
