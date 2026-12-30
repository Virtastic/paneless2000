"""Original Windows 2000 bitmaps for the accessories (accessories2/): PNGs made from the programs' own resources,
the bitmap "System" font, and dialogs laid out from the programs' own templates (through cpl2's w2kdlg)."""
import json
import os
import sys

import cairo

from .common import Gtk, Gdk, message, FACE

SHARE = os.environ.get("PANELESS_ACC_SHARE", "/usr/share/paneless-accessories")
_cache = {}


def surface(name):
    """PNG from the share dir as a cairo surface (1 image pixel = 1 logical pixel), or None."""
    if name not in _cache:
        try:
            if name == 'mspaint/tools.png':                 # button pictures take the colours of the scheme
                import paneless_scheme
                from gi.repository import Gdk, GdkPixbuf
                pb = paneless_scheme.glyphs(GdkPixbuf.Pixbuf.new_from_file(os.path.join(SHARE, name)))
                _cache[name] = Gdk.cairo_surface_create_from_pixbuf(pb, 1, None)
            else:
                _cache[name] = cairo.ImageSurface.create_from_png(os.path.join(SHARE, name))
        except Exception:
            _cache[name] = None
    return _cache[name]


def blit(cr, surf, x, y, sx=0, sy=0, w=None, h=None, zoom=1):
    """BitBlt/StretchBlt: a rectangle of surf at x,y; nearest neighbour, so 2x displays get doubled pixels."""
    if surf is None:
        return
    w = surf.get_width() - sx if w is None else w
    h = surf.get_height() - sy if h is None else h
    cr.save()
    cr.rectangle(x, y, w * zoom, h * zoom)
    cr.clip()
    cr.translate(x, y)
    cr.scale(zoom, zoom)
    cr.set_source_surface(surf, -sx, -sy)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()


class SysFont:
    """The 8x16 "System" bitmap font (vgasys.fon): what a DC draws with when no font is selected."""

    def __init__(self):
        self.surf = surface("sysfont.png")
        try:
            with open(os.path.join(SHARE, "sysfont.json"), encoding="utf-8") as f:
                j = json.load(f)
            self.height, self.glyphs = j["height"], j["glyphs"]
        except (OSError, ValueError, KeyError):
            self.height, self.glyphs = 16, {}

    def width(self, s):
        return sum(self.glyphs.get(c, (0, 8))[1] for c in s)

    def draw(self, cr, s, x, y):
        for c in s:
            gx, gw = self.glyphs.get(c, (None, 8))
            if gx is not None:
                blit(cr, self.surf, x, y, gx, 0, gw, self.height)
            x += gw
        return x


# ---------------------------------------------------------------- dialogs from the original templates

_dlg = None
_DLG_CSS = b"""
.paneless-dlgpage button.paneless-button { min-width: 0; min-height: 0; padding: 0 2px 2px 2px; }
.paneless-dlgpage entry.w2k-plain, .paneless-dlgpage entry.w2k-plain:focus { background: none; background-color: transparent;
  border: none; box-shadow: none; border-image: none; padding: 0; min-height: 0; }
"""


def w2kdlg():
    """cpl2's template renderer (/usr/lib/paneless/cpl2/w2kdlg.py), loaded on first use."""
    global _dlg
    if _dlg is None:
        p = os.environ.get("PANELESS_CPL2_LIB", "/usr/lib/paneless/cpl2")
        if p not in sys.path:
            sys.path.insert(0, p)
        own = "cplbase" not in sys.modules              # Control Panel has its style sheets already: again they shift its pages
        argv, sys.argv = sys.argv, sys.argv[:1]         # the framework reads sys.argv at import
        try:
            import w2kdlg as m
        finally:
            sys.argv = argv
        import cplbase
        for css in (cplbase.cpl.CSS, _DLG_CSS) if own else (_DLG_CSS,):
            prov = Gtk.CssProvider()
            prov.load_from_data(css)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                     Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        _dlg = m
    return _dlg


def fix_page(page):
    """Enter answers with the default button from edit boxes; check boxes and radio buttons without BS_MULTILINE
    keep their text on one line, like Windows."""
    for cid, w in page.w.items():
        if isinstance(w, Gtk.Entry):
            w.set_activates_default(True)
        elif isinstance(w, Gtk.CheckButton) and not page.ctrl[cid].style & 0x2000:
            lab = w.get_child()
            if isinstance(lab, Gtk.Label):
                lab.set_line_wrap(False)


def dialog(parent, module, dlg_id, title=None, custom=None, closers=()):
    """Modal dialog from <module>'s template. d.page is the DlgPage; OK/Cancel answer RESPONSE_OK/CANCEL, and each
    id in closers answers with that id. Every other push button stays greyed until a click handler is set."""
    m = w2kdlg()
    d = m.dialog(parent, module, dlg_id, title=title, custom=custom)
    for cid in closers:
        d.page.click(cid, lambda c=cid: d.response(c))
    ok = d.page.w.get(1)
    if isinstance(ok, Gtk.Button):
        ok.set_can_default(True)
        d.set_default(ok)
        ok.grab_default()
    fix_page(d.page)
    return d


__all__ = ["surface", "blit", "SysFont", "dialog", "fix_page", "w2kdlg", "message", "FACE", "SHARE"]
