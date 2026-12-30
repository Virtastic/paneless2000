"""Render text with Pango/Cairo into BGRA bytes for GL textures."""
import gi
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo
import cairo

SERIF_FALLBACK = "Liberation Serif, Times, DejaVu Serif, serif"


def font_desc(family, px, bold=False, italic=False):
    fams = family
    low = family.lower()
    if "times" in low:
        fams = family + ", " + SERIF_FALLBACK
    elif "arial" in low:
        fams = family + ", Liberation Sans, DejaVu Sans, sans-serif"
    elif "tahoma" in low:
        fams = family + ", PANELESS Tahoma, Liberation Sans, sans-serif"
    fd = Pango.FontDescription()
    fd.set_family(fams)
    fd.set_absolute_size(max(1, px) * Pango.SCALE)
    fd.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.NORMAL)
    fd.set_style(Pango.Style.ITALIC if italic else Pango.Style.NORMAL)
    return fd


def render(text, family, px, rgb, bold=False, italic=False, bg=None, antialias=True):
    """-> (bgra_bytes, w, h) tightly sized around the text's logical extents."""
    tmp = cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4)
    cr = cairo.Context(tmp)
    lay = PangoCairo.create_layout(cr)
    lay.set_font_description(font_desc(family, px, bold, italic))
    lay.set_text(text or " ", -1)
    ink, log = lay.get_pixel_extents()
    w, h = max(1, log.width + 2), max(1, log.height)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(surf)
    if bg is not None:
        cr.set_source_rgb(*[c / 255.0 for c in bg])
        cr.paint()
    fo = cairo.FontOptions()
    fo.set_antialias(cairo.ANTIALIAS_GRAY if antialias else cairo.ANTIALIAS_NONE)
    fo.set_hint_style(cairo.HINT_STYLE_FULL)
    PangoCairo.context_set_font_options(lay.get_context(), fo)
    PangoCairo.update_layout(cr, lay)
    cr.set_source_rgb(*[c / 255.0 for c in rgb])
    cr.move_to(1 - log.x, -log.y)
    PangoCairo.show_layout(cr, lay)
    surf.flush()
    return bytes(surf.get_data()), w, h


def layout_path(cr, text, family, px, bold=False, italic=False):
    """Append the outline of text (baseline/left at the current point, else 0,0) to cairo context cr; return advance."""
    lay = PangoCairo.create_layout(cr)
    lay.set_font_description(font_desc(family, px, bold, italic))
    lay.set_text(text or " ", -1)
    ink, log = lay.get_pixel_extents()
    base = lay.get_baseline() / Pango.SCALE
    x0, y0 = cr.get_current_point() if cr.has_current_point() else (0.0, 0.0)
    cr.move_to(x0 - log.x, y0 - base)
    PangoCairo.layout_path(cr, lay)
    return log.width, ink
