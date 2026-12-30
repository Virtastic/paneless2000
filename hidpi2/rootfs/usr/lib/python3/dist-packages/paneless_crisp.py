"""PANELESS hidpi2: crisp Windows 2000 bitmaps at integer scales (GTK3).

A 1x GdkPixbuf handed to GTK (Gtk.Image.set_from_pixbuf, a CellRendererPixbuf "pixbuf",
Gdk.cairo_set_source_pixbuf on a scale-2 window) is drawn bilinear at 2x: blurry. Windows
2000 at "2x" is every bitmap pixel as a 2x2 block. These helpers turn a 1x pixbuf into a
nearest-neighbour doubled cairo surface that carries the device scale, so GTK draws it at
its logical size, pixel-exact. At scale 1 everything is the plain pixbuf, unchanged.

Works under python3 -I. Every app imports it guarded (try/except ImportError) and keeps its
old code path as the fallback.
"""
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk  # noqa: E402

__all__ = ["scale", "doubled", "surface", "set_image", "image", "pixbuf_cells", "nearest_source"]


def scale(widget=None):
    """Integer window scale: the widget's (its screen's monitor 0 before realize), else the
    default screen's. The session sets it through xsettings (Gdk/WindowScalingFactor), so
    GDK_SCALE is normally unset and must not be relied on."""
    try:
        if widget is not None:
            return max(1, int(widget.get_scale_factor()))
        scr = Gdk.Screen.get_default()
        return max(1, int(scr.get_monitor_scale_factor(0))) if scr else 1
    except Exception:
        return 1


_dbl = {}


def doubled(pb, k):
    """pb scaled k times, nearest neighbour (cached per pixbuf object)."""
    if pb is None or k <= 1:
        return pb
    key = (id(pb), k)
    hit = _dbl.get(key)
    if hit is not None and hit[0] is pb:
        return hit[1]
    big = pb.scale_simple(pb.get_width() * k, pb.get_height() * k, GdkPixbuf.InterpType.NEAREST)
    _dbl[key] = (pb, big)          # keep pb alive so id() stays unique
    return big


_surf = {}


def surface(pb, k=None, widget=None):
    """cairo surface of a 1x pixbuf for scale k: nearest-doubled, device scale k."""
    if pb is None:
        return None
    k = k or scale(widget)
    key = (id(pb), k)
    hit = _surf.get(key)
    if hit is not None and hit[0] is pb:
        return hit[1]
    s = Gdk.cairo_surface_create_from_pixbuf(doubled(pb, k), k, None)
    _surf[key] = (pb, s)
    return s


def set_image(img, pb):
    """Gtk.Image.set_from_pixbuf, crisp at 2x."""
    k = scale(img)
    if pb is None or k <= 1:
        img.set_from_pixbuf(pb)
    else:
        img.set_from_surface(surface(pb, k))


def image(pb):
    img = Gtk.Image()
    set_image(img, pb)
    return img


def pixbuf_cells(layout, renderer, column):
    """Use instead of layout.add_attribute(renderer, "pixbuf", column) for a model column
    holding 1x pixbufs (TreeViewColumn, IconView, ComboBox...)."""
    def data(_layout, cell, model, it, _):
        pb = model[it][column]
        k = scale(_layout if isinstance(_layout, Gtk.Widget) else None)
        if pb is None or k <= 1:
            cell.set_property("pixbuf", pb)
        else:
            cell.set_property("surface", surface(pb, k))
    layout.set_cell_data_func(renderer, data, None)


def nearest_source(cr, pb, x, y):
    """Gdk.cairo_set_source_pixbuf for a 1x bitmap, sampled nearest-neighbour (crisp on a
    scale-2 cairo context; identical at 1x)."""
    import cairo
    Gdk.cairo_set_source_pixbuf(cr, pb, x, y)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
