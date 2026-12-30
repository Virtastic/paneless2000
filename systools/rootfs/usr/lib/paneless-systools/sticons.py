"""Windows 2000 icon loading for the PANELESS admin tools.

Icons are original Win2K SP4 resources (built by admintools/tools/build_icons.py) stored as
<icondir>/{16,32,16@2,32@2}/<name>.png.  Everything is handed to GTK as cairo surfaces with
a device scale, so at GDK_SCALE=2 the native @2 (nearest-neighbour) art is used: crisp, never
blurred.
"""
import os

import cairo
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gdk, GdkPixbuf, Gtk  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
ICON_DIR = os.environ.get('PANELESS_SYSTOOLS_ICONS') or os.path.join(_HERE, 'icons')
_UNUSED = (
    os.path.join(_HERE, '../../../share/paneless/admintools/icons'))

_cache = {}


def scale():
    try:
        env = int(os.environ.get('GDK_SCALE', '0'))
        if env > 0:
            return env
    except ValueError:
        pass
    scr = Gdk.Screen.get_default()
    try:
        return max(1, scr.get_monitor_scale_factor(0)) if scr else 1
    except Exception:
        return 1


SCALE = None


def _scale():
    global SCALE
    if SCALE is None:
        SCALE = 2 if scale() >= 2 else 1
    return SCALE


def _pixbuf(name, size, sc):
    d = '%d%s' % (size, '@2' if sc == 2 else '')
    p = os.path.join(ICON_DIR, d, name + '.png')
    if not os.path.exists(p):
        p = os.path.join(ICON_DIR, str(size), name + '.png')
        if not os.path.exists(p):
            return None
        pb = GdkPixbuf.Pixbuf.new_from_file(p)
        if sc != 1:
            pb = pb.scale_simple(size * sc, size * sc, GdkPixbuf.InterpType.NEAREST)
        return pb
    return GdkPixbuf.Pixbuf.new_from_file(p)


def _disabled(surf, px):
    """Windows DrawState(DSS_DISABLED): dark pixels -> grey silhouette with white emboss."""
    w = h = px
    src = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(src)
    cr.set_source_surface(surf, 0, 0)
    cr.paint()
    src.flush()
    data = src.get_data()
    stride = src.get_stride()
    mask = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            o = y * stride + x * 4
            b, g, r, a = data[o], data[o + 1], data[o + 2], data[o + 3]
            if a > 128 and (r + g + b) < 3 * 160:
                mask[y * w + x] = 1
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    od = out.get_data()
    st = out.get_stride()
    k = max(1, px // 16)

    def put(x, y, v):
        if 0 <= x < w and 0 <= y < h:
            o = y * st + x * 4
            od[o:o + 4] = bytes((v, v, v, 255))
    for y in range(h):
        for x in range(w):
            if mask[y * w + x]:
                put(x + k, y + k, 255)
    for y in range(h):
        for x in range(w):
            if mask[y * w + x]:
                put(x, y, 128)
    out.mark_dirty()
    return out


def surface(name, size=16, overlay=None, disabled=False):
    """cairo surface (device-scaled) for icon `name`, optionally with a Win2K overlay icon."""
    sc = _scale()
    key = (name, size, overlay, disabled, sc)
    if key in _cache:
        return _cache[key]
    px = size * sc
    if disabled and os.path.exists(os.path.join(ICON_DIR, str(size), name + '-dis.png')):
        name, disabled = name + '-dis', False
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
    cr = cairo.Context(out)
    for n in (name, overlay):
        if not n:
            continue
        pb = _pixbuf(n, size, sc)
        if pb is None:
            continue
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
    if disabled:
        out = _disabled(out, px)
    out.set_device_scale(sc, sc)
    _cache[key] = out
    return out


def image(name, size=16, overlay=None, disabled=False):
    return Gtk.Image.new_from_surface(surface(name, size, overlay, disabled))


def window_icons(name):
    res = []
    for s in (16, 32):
        p = os.path.join(ICON_DIR, str(s), name + '.png')
        if os.path.exists(p):
            res.append(GdkPixbuf.Pixbuf.new_from_file(p))
    return res
