"""X11 measurements for isolated GTK acceptance tests."""

import ctypes as c

from PIL import Image


def input_mask(xid, size):
    """Read ShapeInput in physical pixels from the server, independently of GDK."""
    x = c.CDLL("libX11.so.6")
    ext = c.CDLL("libXext.so.6")
    x.XOpenDisplay.restype = c.c_void_p
    display = c.c_void_p(x.XOpenDisplay(None))
    if not display:
        raise RuntimeError("XOpenDisplay failed")
    ext.XShapeGetRectangles.restype = c.POINTER(c.c_short * 4)
    count, order = c.c_int(), c.c_int()
    rects = ext.XShapeGetRectangles(display, c.c_ulong(xid), 2, c.byref(count), c.byref(order))
    try:
        mask = Image.new("L", size)
        for i in range(count.value):
            left, top, width, height = rects[i]
            mask.paste(255, (left, top, left + width, top + height))
        return mask
    finally:
        x.XFree(rects)
        x.XCloseDisplay(display)
