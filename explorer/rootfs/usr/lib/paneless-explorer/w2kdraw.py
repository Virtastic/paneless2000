# PANELESS Explorer - Windows 2000 drawing primitives (system colours, 3D edges, icons, text)
import os, math, re
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, Pango, PangoCairo, Gio, GLib
import cairo

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'res')

from paneless_scheme import color  # noqa: E402


def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


# the colours of the scheme in use (Display Properties > Appearance)
FACE = color('ButtonFace')
SHADOW = color('ButtonShadow')
DKSHADOW = color('ButtonDkShadow')
HILIGHT = color('ButtonHilight')
LIGHT = color('ButtonLight')
WINDOW = color('Window')
TEXT = color('WindowText')
SEL = color('Hilight')
SELTEXT = color('HilightText')
GRAYTEXT = color('GrayText')
INFOBK = color('InfoWindow')
LINK = color('HotTrackingColor', plain='#0000ff')       # Internet Explorer's blue in Windows' own colours
WVLINE = rgb('6699cc')      # web view title rule


def set_rgb(cr, c):
    cr.set_source_rgb(*c)


def fill(cr, x, y, w, h, c):
    cr.set_source_rgb(*c)
    cr.rectangle(x, y, w, h)
    cr.fill()


def hline(cr, x, y, w, c):
    fill(cr, x, y, w, 1, c)


def vline(cr, x, y, h, c):
    fill(cr, x, y, 1, h, c)


def edge(cr, x, y, w, h, tl, br):
    """1 px 3D edge: top/left colour tl, bottom/right colour br."""
    hline(cr, x, y, w - 1, tl)
    vline(cr, x, y, h - 1, tl)
    hline(cr, x, y + h - 1, w, br)
    vline(cr, x + w - 1, y, h, br)


def raised_thin(cr, x, y, w, h):       # BDR_RAISEDINNER (toolbar hot button, grip)
    edge(cr, x, y, w, h, HILIGHT, SHADOW)


def sunken_thin(cr, x, y, w, h):       # BDR_SUNKENOUTER (pressed toolbar button, status panes)
    edge(cr, x, y, w, h, SHADOW, HILIGHT)


def sunken_field(cr, x, y, w, h):      # EDGE_SUNKEN (edit boxes, list view client edge)
    edge(cr, x, y, w, h, SHADOW, HILIGHT)
    edge(cr, x + 1, y + 1, w - 2, h - 2, DKSHADOW, LIGHT)


def raised_button(cr, x, y, w, h):     # EDGE_RAISED (push buttons, header items)
    edge(cr, x, y, w, h, LIGHT, DKSHADOW)
    edge(cr, x + 1, y + 1, w - 2, h - 2, HILIGHT, SHADOW)


def etched_h(cr, x, y, w):
    hline(cr, x, y, w, SHADOW)
    hline(cr, x, y + 1, w, HILIGHT)


def etched_v(cr, x, y, h):
    vline(cr, x, y, h, SHADOW)
    vline(cr, x + 1, y, h, HILIGHT)


def dotted_rect(cr, x, y, w, h, c=(0, 0, 0)):
    """Win32 DrawFocusRect look: alternating pixels."""
    cr.save()
    cr.set_source_rgb(*c)
    for i in range(0, w, 2):
        cr.rectangle(x + i, y, 1, 1)
        cr.rectangle(x + i, y + h - 1, 1, 1)
    for j in range(0, h, 2):
        cr.rectangle(x, y + j, 1, 1)
        cr.rectangle(x + w - 1, y + j, 1, 1)
    cr.fill()
    cr.restore()


def checker(cr, x, y, w, h):
    """Dithered white/face pattern of a checked toolbar button."""
    cr.save()
    fill(cr, x, y, w, h, FACE)
    cr.set_source_rgb(1, 1, 1)
    for j in range(h):
        for i in range((j + x + y + 1) % 2, w, 2):
            cr.rectangle(x + i, y + j, 1, 1)
    cr.fill()
    cr.restore()


def arrow_down(cr, cx, y, c=TEXT, size=3):
    """Small black dropdown triangle, e.g. 5x3 (size 3)."""
    cr.set_source_rgb(*c)
    for i in range(size):
        cr.rectangle(cx - (size - 1) + i, y + i, (size - i) * 2 - 1, 1)
    cr.fill()


# ---------------------------------------------------------------------------------------------
# Images

_pix_cache = {}


def res_surface(name, scale=1):
    """A bitmap resource, drawn pixel-doubled (nearest) at 2x so it stays crisp."""
    key = (name, scale)
    s = _pix_cache.get(key)
    if s is None:
        path = os.path.join(RES, name)
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(path)
        except GLib.Error:
            pb = None
        if pb is None:
            s = False
        else:
            if scale > 1:
                pb = pb.scale_simple(pb.get_width() * scale, pb.get_height() * scale, GdkPixbuf.InterpType.NEAREST)
            s = Gdk.cairo_surface_create_from_pixbuf(pb, scale, None)
        _pix_cache[key] = s
    return s or None


def paint_surface(cr, surf, x, y, alpha=1.0):
    if surf is None:
        return
    cr.save()
    cr.set_source_surface(surf, x, y)
    pat = cr.get_source()
    pat.set_filter(cairo.FILTER_NEAREST)
    if alpha >= 1:
        cr.paint()
    else:
        cr.paint_with_alpha(alpha)
    cr.restore()


_icon_cache = {}


def _gicon_key(gicon):
    try:
        return gicon.to_string()
    except Exception:
        return str(id(gicon))


def icon_surface(gicon, size, scale=1):
    """Gio.Icon / icon name -> cairo surface from the Win2K icon theme."""
    if isinstance(gicon, str):
        gicon = Gio.ThemedIcon.new_with_default_fallbacks(gicon)
    key = (_gicon_key(gicon), size, scale)
    s = _icon_cache.get(key)
    if s is not None:
        return s or None
    theme = Gtk.IconTheme.get_default()
    pb = None
    try:
        if isinstance(gicon, Gio.FileIcon):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_size(gicon.get_file().get_path(), size * scale, size * scale)
        else:
            info = theme.lookup_by_gicon_for_scale(gicon, size, scale, Gtk.IconLookupFlags.FORCE_SIZE)
            if info is None:
                info = theme.lookup_icon_for_scale('text-x-generic' if size < 48 else 'unknown', size, scale,
                                                   Gtk.IconLookupFlags.FORCE_SIZE)
            if info is not None:
                pb = info.load_icon()
    except GLib.Error:
        pb = None
    if pb is not None:
        w = size * scale
        if pb.get_width() != w or pb.get_height() != w:
            # pixel art: never smooth-scale Win2K icons (2x = nearest)
            pb = pb.scale_simple(w, w, GdkPixbuf.InterpType.NEAREST if pb.get_width() * 2 == w or
                                 pb.get_width() == w * 2 else GdkPixbuf.InterpType.BILINEAR)
        s = Gdk.cairo_surface_create_from_pixbuf(pb, scale, None)
    _icon_cache[key] = s or False
    return s


def clear_icon_cache():
    _icon_cache.clear()


def paint_icon(cr, surf, x, y, selected=False, ghost=False, size=32):
    """Draw an icon; selected = ILD_BLEND50 with the highlight colour (Win2K selected icon look)."""
    if surf is None:
        return
    cr.save()
    cr.push_group()
    cr.set_source_surface(surf, x, y)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    if selected:
        cr.set_operator(cairo.OPERATOR_ATOP)
        cr.set_source_rgba(SEL[0], SEL[1], SEL[2], 0.5)
        cr.rectangle(x, y, size, size)
        cr.fill()
    cr.pop_group_to_source()
    cr.paint_with_alpha(0.5 if ghost else 1.0)
    cr.restore()


def overlay_link(cr, x, y, size, scale, name='link'):
    """Shortcut arrow (bottom left): Windows 2000's own, shell32's icon 30; name 'share': the hand of a shared folder, icon 29."""
    n = 32 if size >= 32 else 16
    key = (name, n, scale)
    if key not in _icon_cache:
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file('/usr/share/paneless/overlays/%s-%d.png' % (name, n))
            _icon_cache[key] = Gdk.cairo_surface_create_from_pixbuf(
                pb.scale_simple(n * scale, n * scale, GdkPixbuf.InterpType.NEAREST), scale, None)
        except GLib.Error:
            _icon_cache[key] = False
    if _icon_cache[key]:
        paint_surface(cr, _icon_cache[key], x, y + size - n)


# ---------------------------------------------------------------------------------------------
# Text

def font_desc(widget, bold=False, size_px=None, family=None):
    fd = widget.get_pango_context().get_font_description().copy()
    if family:
        fd.set_family(family)
    if bold:
        fd.set_weight(Pango.Weight.BOLD)
    if size_px:
        fd.set_absolute_size(size_px * Pango.SCALE)
    return fd


def layout(widget, text, fd=None, width=None, wrap=False, ellipsize=False, lines=0, align=None):
    lo = widget.create_pango_layout(text)
    if fd is not None:
        lo.set_font_description(fd)
    if width is not None:
        lo.set_width(int(width * Pango.SCALE))
        if wrap:
            lo.set_wrap(Pango.WrapMode.WORD_CHAR)
        if ellipsize:
            lo.set_ellipsize(Pango.EllipsizeMode.END)
        if lines:
            lo.set_height(-lines)
    if align is not None:
        lo.set_alignment(align)
    return lo


def text_size(lo):
    ink, logical = lo.get_pixel_extents()
    return logical.width, logical.height


def draw_layout(cr, lo, x, y, c=TEXT):
    cr.save()
    cr.set_source_rgb(*c)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lo)
    cr.restore()


def draw_centered(cr, lo, x, width, y, c=TEXT):
    """The name under an icon: every line in the middle of the name's own box, half a pixel to the left (Pango rounds to the right)."""
    cr.save()
    cr.set_source_rgb(*c)
    it = lo.get_iter()
    while True:
        ln = it.get_line_readonly()
        cr.move_to(x + (width - ln.get_pixel_extents()[1].width) // 2, y + it.get_baseline() / Pango.SCALE)
        PangoCairo.show_layout_line(cr, ln)
        if not it.next_line():
            break
    cr.restore()


TITLE_LINE = 21


# widths of Tahoma Bold at 17 px, the letters from 32 to 255, from the font's own table for that size (hdmx): Windows takes these, FreeType
# rounds the letter "o" down to 10 and every title with an "o" was too narrow
TITLE_WIDTHS = '568>;D=588;>575:;;;;;;;;;;66>>>:@<<;=::==89<:?==;=<;:=;A<;;8:8>;9:;9;:7;;56:5@;;;;797;:?::9;;;>.................................56;;;;;;9@9<>7@;9>999;;6999<CCC:<<<<<<A;::::8888=======>=====;;;::::::@9::::5555;;;;;;;>;;;;;:;:'


class Title:
    """The big title of a web view, set letter by letter as Windows does"""

    def __init__(self, widget, text, width):
        fd = Pango.FontDescription()
        fd.set_family('Tahoma')
        fd.set_weight(Pango.Weight.BOLD)
        fd.set_absolute_size(17 * Pango.SCALE)
        self.lo = layout(widget, 'x', fd)
        o = cairo.FontOptions()
        o.set_antialias(cairo.ANTIALIAS_NONE)
        o.set_hint_style(cairo.HINT_STYLE_FULL)
        o.set_hint_metrics(cairo.HINT_METRICS_ON)
        PangoCairo.context_set_font_options(self.lo.get_context(), o)
        self.lo.context_changed()
        self.base = (self.lo.get_baseline() + Pango.SCALE // 2) // Pango.SCALE
        self.width = width
        self.lines = ['']
        for w in re.findall(r'[^ -]*-|[^ -]+ ?| ', text):          # a line ends after a blank or a hyphen
            if width and self.lines[-1] and self.size(self.lines[-1] + w.rstrip()) > width:
                self.lines.append('')
            while width and len(w) > 1 and self.size(w.rstrip()) > width:       # a name longer than a line
                n = 1
                while self.size(w[:n + 1]) <= width:
                    n += 1
                self.lines[-1:] = [w[:n], '']
                w = w[n:]
            self.lines[-1] += w

    def advance(self, c):
        k = ord(c) - 32
        if 0 <= k < len(TITLE_WIDTHS) and TITLE_WIDTHS[k] != '.':
            return ord(TITLE_WIDTHS[k]) - 48
        self.lo.set_text(c, -1)                                     # a letter of another alphabet
        return self.lo.get_pixel_size()[0]

    def size(self, s):
        return sum(self.advance(c) for c in s)

    def draw(self, cr):
        for k, s in enumerate(self.lines):
            x = 0
            for c in s:
                w = self.advance(c)
                self.lo.set_text(c, -1)
                cr.move_to(x, self.base + 17 * k)
                PangoCairo.show_layout_line(cr, self.lo.get_line_readonly(0))
                x += w


def title_layout(widget, text, width=None):
    """The big title of a web view ("My Computer", "Search Results"): Tahoma Bold, 13 point = 17 px, with the CD
    file's own instructions, as in Win2K (the letters are pixel for pixel those of the real screenshots).
    13 point type on 13 point lines (folder.htt): the lines of a longer title stand 17 px apart. Returns (title, height)."""
    t = Title(widget, text, width)
    return t, TITLE_LINE + 17 * (len(t.lines) - 1)


def draw_title(cr, title, x, y):
    if cr.get_target().get_device_scale()[0] > 1:   # 2x: the same letters with every pixel doubled, as everywhere else
        one = cairo.ImageSurface(cairo.FORMAT_A8, max(title.size(l) for l in title.lines) + 24, TITLE_LINE + 17 * len(title.lines))
        draw_title(cairo.Context(one), title, 4, 4)
        pat = cairo.SurfacePattern(one)
        pat.set_filter(cairo.FILTER_NEAREST)
        pat.set_matrix(cairo.Matrix(x0=4 - x, y0=4 - y))
        cr.save()
        cr.set_source_rgb(*TEXT)
        cr.mask(pat)
        cr.restore()
        return
    cr.save()
    cr.set_source_rgb(*TEXT)
    cr.translate(x, y)
    title.draw(cr)
    cr.restore()


def win_ellipsize(widget, text, fd, width):
    """Win32 DT_END_ELLIPSIS: 'Dokumente und Ei...' (three dots)."""
    lo = layout(widget, text, fd)
    if text_size(lo)[0] <= width:
        return text
    lo3 = layout(widget, '...', fd)
    dots = text_size(lo3)[0]
    lo2 = layout(widget, text, fd)
    # binary search on characters
    lo_, hi = 0, len(text)
    while lo_ < hi:
        mid = (lo_ + hi + 1) // 2
        lo2.set_text(text[:mid], -1)
        if text_size(lo2)[0] + dots <= width:
            lo_ = mid
        else:
            hi = mid - 1
    return text[:lo_] + '...'                        # with the space before the dots ("Modem ...")
