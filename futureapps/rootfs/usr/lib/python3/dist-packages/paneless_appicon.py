"""PANELESS futureapps: a program's own icon at 16 and 32 px (and @2) without blurring.

Programs installed later often bring one large picture only (512x512 PNG, or an SVG). GTK takes
whichever size its theme lookup finds and scales that with one bilinear pass, which is soft at 16 px.
This picks the exact size when the program ships it, renders an SVG at the exact size, and otherwise
reduces the best larger picture by area averaging and sharpens the result a little. The picture stays
the program's own; nothing is replaced or recoloured.

Works under python3 -I. Callers import it guarded and keep their old code path as the fallback.
"""
import os

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

__all__ = ["surface", "pixbuf"]
_cache = {}


def _sharpen(pb, amount):
    """3x3 unsharp mask on premultiplied colour; alpha is left alone (no halo on the outline)."""
    w, h, rs, n = pb.get_width(), pb.get_height(), pb.get_rowstride(), pb.get_n_channels()
    src = pb.get_pixels()
    out = bytearray(src)
    for y in range(h):
        for x in range(w):
            i = y * rs + x * n
            a = src[i + 3] if n == 4 else 255
            if a < 8:
                continue
            tot = 0
            acc = [0, 0, 0]
            for yy in range(max(0, y - 1), min(h, y + 2)):
                for xx in range(max(0, x - 1), min(w, x + 2)):
                    j = yy * rs + xx * n
                    al = src[j + 3] if n == 4 else 255
                    tot += al
                    for c in range(3):
                        acc[c] += src[j + c] * al
            for c in range(3):
                v = src[i + c] + amount * (src[i + c] - acc[c] / tot)
                out[i + c] = 0 if v < 0 else 255 if v > 255 else int(v + 0.5)
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(out)), GdkPixbuf.Colorspace.RGB,
                                           n == 4, 8, w, h, rs)


def _fit(pb, px):
    """pb on a px*px square, reduced crisply; small pictures are enlarged by whole pixels only."""
    w, h = pb.get_width(), pb.get_height()
    if (w, h) == (px, px):
        return pb
    big = max(w, h)
    if big <= px:
        k = px // big
        pb = pb.scale_simple(w * k, h * k, GdkPixbuf.InterpType.NEAREST) if k > 1 else pb
    else:
        nw, nh = max(1, round(w * px / big)), max(1, round(h * px / big))
        pb = pb.scale_simple(nw, nh, GdkPixbuf.InterpType.TILES if big % px == 0 else GdkPixbuf.InterpType.BILINEAR)
        pb = _sharpen(pb, min(0.9, 0.35 + 0.1 * (big / px)))
    w, h = pb.get_width(), pb.get_height()
    if (w, h) == (px, px):
        return pb
    sq = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, px, px)
    sq.fill(0)
    if not pb.get_has_alpha():
        pb = pb.add_alpha(False, 0, 0, 0)
    pb.copy_area(0, 0, w, h, sq, (px - w) // 2, (px - h) // 2)
    return sq


def _files(gicon, size, k):
    """Candidate files of a GIcon, best first."""
    if isinstance(gicon, Gio.FileIcon):
        p = gicon.get_file().get_path()
        return [p] if p else []
    if not isinstance(gicon, Gio.ThemedIcon):
        return []
    theme = Gtk.IconTheme.get_default()
    for name in gicon.get_names():
        if name.startswith("/"):
            if os.path.exists(name):
                return [name]
            continue
        if not theme.has_icon(name):
            continue
        out = []
        inf = theme.lookup_icon_for_scale(name, size, k, 0)
        if inf is not None and inf.get_filename():
            out.append(inf.get_filename())
        for s in sorted((x for x in theme.get_icon_sizes(name) if x > 0), key=lambda x: (x < size * k, x % (size * k) != 0, x)):
            inf = theme.lookup_icon(name, s, 0)
            if inf is not None and inf.get_filename() and inf.get_filename() not in out:
                out.append(inf.get_filename())
        return out
    return []


def pixbuf(gicon, size, k=1):
    """The icon at size*k device pixels, or None if it cannot be found or read."""
    px = size * k
    files = _files(gicon, size, k)
    if not files:
        return None
    try:
        key = (files[0], os.stat(files[0]).st_mtime_ns, px)
    except OSError:
        return None
    if key in _cache:
        return _cache[key]
    best = None
    for f in files:
        try:
            if f.lower().endswith((".svg", ".svgz")):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(f, px, px, True)
            else:
                pb = GdkPixbuf.Pixbuf.new_from_file(f)
        except GLib.Error:
            continue
        w = max(pb.get_width(), pb.get_height())
        if w == px:
            best = pb
            break
        # a larger picture beats a smaller one; whole multiples beat the rest
        rank = (w < px, w % px != 0, w if w > px else -w)
        if best is None or rank < best_rank:
            best, best_rank = pb, rank
    if best is None:
        return None
    _cache[key] = _fit(best, px)
    return _cache[key]


def surface(gicon, size, k=1):
    pb = pixbuf(gicon, size, k)
    return Gdk.cairo_surface_create_from_pixbuf(pb, k, None) if pb is not None else None
