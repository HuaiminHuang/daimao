"""Palette and stage artwork; the default path requires no extra pixel work."""

import math

from PIL import Image, ImageChops

SKINS = {"original": "原色 · 蓝莓", "mint": "薄荷青", "rose": "樱花粉"}
SCENES = {"none": "无脚垫", "meadow": "晨露草甸", "moon": "星月绒垫"}


def recolor(image, skin):
    if skin == "original":
        return image
    r, g, b, alpha = image.split()
    # Fade the mask at the edges of the blue-violet gamut. Keep dark ink,
    # near-neutrals, aqua highlights and fully transparent padding intact.
    band = ImageChops.subtract(b, ImageChops.lighter(r, g)).point(lambda v: (v - 6) * 28)
    hue = ImageChops.subtract(g, r, offset=128)
    mask = ImageChops.darker(band, hue.point(lambda v: (176 - v) * 10))
    # The hood casts a deep shadow on the jacket. In that range distinguish
    # the cooler cloth from the warmer outlines by hue, not by brightness.
    fabric = ImageChops.lighter(hue.point(lambda v: (v - 124) * 58), b.point(lambda v: (v - 47) * 17))
    mask = ImageChops.darker(mask, fabric)
    mask = ImageChops.darker(mask, alpha.point(lambda v: v * 255))
    light = b.point(lambda v: v * .96 + min(9, .075 * v))
    middle = Image.blend(r, b, .60)
    shade = g.point(lambda v: v * .93 + min(7, .09 * v))
    channels = (shade, light, middle) if skin == "mint" else (light, shade, middle)
    return Image.composite(Image.merge("RGBA", (*channels, alpha)), image, mask)


def tinted_png(path, skin):
    import sys

    import cairo  # pyright: ignore[reportMissingImports]

    with Image.open(path, formats=["PNG"]) as png:
        image = png.convert("RGBA")
    box = image.getbbox()
    if box:
        image.paste(recolor(image.crop(box), skin), box)
    order = "BGRa" if sys.byteorder == "little" else "aRGB"
    data = bytearray(image.convert("RGBa").tobytes("raw", order))
    return cairo.ImageSurface.create_for_data(memoryview(data), cairo.FORMAT_ARGB32, *image.size)


def mat(scene, size, scale):
    """Draw once per scene/zoom. The visual region never enters the input mask."""
    import cairo  # pyright: ignore[reportMissingImports]
    from gi.repository import Gdk  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size * scale, size * scale)
    surface.set_device_scale(scale, scale)
    c = cairo.Context(surface)
    c.scale(size / 300, size / 300)
    night = scene == "moon"

    def oval(x, y, w, h, color):
        c.save()
        c.translate(x, y)
        c.scale(w, h)
        c.arc(0, 0, 1, 0, math.tau)
        c.restore()
        if isinstance(color, tuple):
            c.set_source_rgba(*color)
        else:
            c.set_source(color)
        c.fill()

    oval(150, 282, 126, 17, (.09, .08, .21, .15))
    oval(150, 280, 122, 17, (.24, .22, .46) if night else (.21, .49, .42))
    velvet = cairo.LinearGradient(0, 257, 0, 294)
    velvet.add_color_stop_rgb(0, *((.32, .29, .60) if night else (.43, .72, .59)))
    velvet.add_color_stop_rgb(1, *((.64, .59, .86) if night else (.81, .92, .65)))
    oval(150, 276, 122, 18, velvet)
    c.save()
    c.translate(150, 276)
    c.scale(1, .13)
    c.arc(0, 0, 115, 0, math.tau)
    c.restore()
    c.set_source_rgba(1, .98, .84, .75)
    c.set_line_width(1.3)
    c.set_dash([4, 4])
    c.stroke()
    c.set_dash([])
    oval(150, 277, 75, 10, (.11, .10, .24, .16))
    oval(150, 278, 53, 7, (.10, .10, .24, .10))
    if night:
        # Two intersecting arcs form a crescent with an open, transparent sky.
        c.arc(52, 256, 17, .32, 4.83)
        c.arc_negative(60, 249, 15, 4.32, .99)
        c.set_source_rgb(1, .88, .55)
        c.fill()
        for x, y, radius in ((72, 241, 5), (238, 253, 9), (258, 233, 6), (266, 259, 4)):
            for i in range(8):
                a = i * math.pi / 4
                r = radius * (.32 if i % 2 else 1)
                c.line_to(x + r * math.cos(a), y + r * math.sin(a) * 1.3)
            c.set_source_rgb(1, .95, .74)
            c.fill()
    else:
        for x, y, angle, length in ((54, 275, -.86, 24), (54, 275, -.17, 32),
                                    (54, 275, .7, 22), (247, 274, -.6, 17), (247, 274, .64, 29)):
            c.save()
            c.translate(x, y)
            c.rotate(angle)
            c.move_to(0, 0)
            c.curve_to(-9, -10, -6, -length, 0, -length)
            c.curve_to(6, -length, 9, -10, 0, 0)
            c.set_source_rgb(*((.32, .68, .51) if angle < 0 else (.62, .82, .40)))
            c.fill()
            c.move_to(0, 0)
            c.line_to(0, -length * .72)
            c.set_source_rgba(.98, 1, .72, .7)
            c.stroke()
            c.restore()
        for i in range(5):
            a = math.tau * i / 5
            oval(248 + 6 * math.sin(a), 250 + 6 * math.cos(a), 4, 4, (1, .99, .90))
        oval(248, 250, 4, 4, (1, .74, .27))
    for x, y, r in ((39, 243, 2), (69, 266, 2.5), (84, 282, 1.5), (219, 280, 2), (260, 271, 2)):
        oval(x, y, r, r, (1, 1, .92, .88))
    return surface, Gdk.cairo_region_create_from_surface(surface)
