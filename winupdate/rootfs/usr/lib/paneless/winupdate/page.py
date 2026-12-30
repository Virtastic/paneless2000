# PANELESS Windows Update - the page: a small retained layout engine drawn with cairo and Pango.
# There is no web engine here on purpose: descriptions and changelogs are text from outside, and
# nothing in them can become a link, a script or a button. Only code in app.py makes those.
import os, re, sys
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Pango, PangoCairo
import cairo
import paneless_a11y as a11y

SHARE = os.environ.get('PANELESS_WU_SHARE', '/usr/share/paneless/winupdate')


def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


# colours of the version 4 site
BANNER = rgb('6487dc'); TOCBG = rgb('8caae6'); TOCEDGE = rgb('2459c3'); BOXEDGE = rgb('5582d2'); BOXHEAD = rgb('0148b2')
BOXBODY = rgb('edf2fc'); TOCSEL = rgb('c7d8fa'); LINK = '#3333ff'; LINKHOT = '#6666ff'; DIM = '#999999'; SUBHEAD = '#215dc6'
HEADING = '#5a7edc'; RULE = rgb('0148b2'); SILVER = rgb('c0c0c0'); FACE = rgb('d4d0c8'); WHITE = (1, 1, 1); BLACK = (0, 0, 0)
TABLEHEAD = rgb('6681d9'); TABLEALT = rgb('d6dff5')

# The site asked for Tahoma 8pt, Verdana 10 px and, for headings, Franklin Gothic Medium at 175% (19 px) with no second choice.
# Windows 2000 has no Franklin Gothic (XP brought it), so its Internet Explorer drew headings in Arial, hard-edged as all its text.
# Both fonts are the CD's letters as pixels, with GDI's widths (winupdate-text/tools/make-page-font.py); font lists hide 'PANELESS ' names.
TAHOMA = ('Tahoma', 11); VERDANA = ('PANELESS Update Text', 10); ARIAL = ('PANELESS Update Heading', 19)
OURS = (('wine-paneless-look', 'Windows program support'), ('marco-common', 'Window frames'), ('libmarco-private', 'Window frames'), ('marco', 'Window frames'),
        ('xfce4-panel', 'Taskbar'), ('libxfce4panel', 'Taskbar'))        # packages rebuilt for this system: what they are, in Windows terms


def plain(t):
    """Text as people may read it: a package rebuilt for this system goes by its Windows name, without our version mark."""
    if 'paneless' not in t.lower():
        return t
    out = []
    for l in t.split('\n'):
        l = l.replace(OURS[0][0], OURS[0][1])
        if '+paneless' in l.lower():
            name, _, rest = l.partition(' ')
            l = next((n for p, n in OURS if name.startswith(p)), name) + ' ' + rest
            l = re.sub(r'\s*\S+\s*\u2192\s*\S+', '', l) if '\u2192' in l else re.sub(r'(?i)\s*\S*\+paneless[\w.+~-]*\)?', '', l)
        l = re.sub(r'(?i)(?<![\w/.-])paneless(?![\w/.-])', 'Windows 2000', l); out.append(re.sub(r'(?i)paneless', 'windows', l))
    return '\n'.join(out)


def clean(t):
    """control characters dropped, tabs as spaces, no internal names"""
    return plain(''.join(c for c in str(t) if c >= ' ' or c in '\n\t').replace('\t', '    '))


def esc(t):
    """Outside text -> Pango markup, everything escaped."""
    return GLib.markup_escape_text(clean(t))


def fill(cr, x, y, w, h, c):
    cr.set_source_rgb(*c); cr.rectangle(x, y, w, h); cr.fill()


_surf = {}


def image(name, scale):
    """PNG drawn for this scale (name-1x / name-2x); returns (surface, w, h) in logical pixels."""
    k = 2 if scale >= 2 else 1
    if (name, k) not in _surf:
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file('%s/%s-%dx.png' % (SHARE, name, k))
            _surf[name, k] = (Gdk.cairo_surface_create_from_pixbuf(pb, k, None), pb.get_width() // k, pb.get_height() // k)
        except GLib.Error:
            _surf[name, k] = (None, 0, 0)
    return _surf[name, k]


def themed(name, size, scale):
    key = ('icon', name, size, scale)
    if key not in _surf:
        s = None
        try:
            t = Gtk.IconTheme.get_default()
            pb = t.load_icon_for_scale(name, size, scale, Gtk.IconLookupFlags.FORCE_SIZE)
            if pb.get_width() != size * scale:
                pb = pb.scale_simple(size * scale, size * scale, GdkPixbuf.InterpType.NEAREST)
            s = Gdk.cairo_surface_create_from_pixbuf(pb, scale, None)
        except (GLib.Error, AttributeError):
            pass
        _surf[key] = s
    return _surf[key]


def paint(cr, s, x, y, alpha=1.0):
    if s is not None:
        cr.save(); cr.set_source_surface(s, x, y); cr.get_source().set_filter(cairo.FILTER_NEAREST); cr.paint_with_alpha(alpha); cr.restore()


def focus_rect(cr, x, y, w, h):
    cr.set_source_rgb(0, 0, 0)
    x, y, w, h = int(x), int(y), int(w), int(h)
    for i in range(0, w, 2):
        cr.rectangle(x + i, y, 1, 1); cr.rectangle(x + i, y + h - 1, 1, 1)
    for j in range(0, h, 2):
        cr.rectangle(x, y + j, 1, 1); cr.rectangle(x + w - 1, y + j, 1, 1)
    cr.fill()


class A:
    """A link inside Text. cb runs on click; tip shows as a tooltip and in the status bar."""
    def __init__(self, text, cb, tip='', enabled=True, bold=False):
        self.text, self.cb, self.tip, self.enabled, self.bold = text, cb, tip, enabled, bold


class B(str):
    """bold run"""


# ------------------------------------------------------------------------------------------------ blocks
class Block:
    h = 0

    def layout(self, cv, w):
        self.w = w
        return 0

    def draw(self, cv, cr, x, y):
        pass

    def targets(self, x, y):
        """clickable parts: (rect, object with .cb/.tip/.enabled, id)"""
        return ()

    def parts(self, x, y):
        """what a screen reader reads, from top to bottom: (rect, role, name, object that can be pressed or None)"""
        return ()


class Gap(Block):
    def __init__(self, h):
        self.gap = h

    def layout(self, cv, w):
        self.h = self.gap
        return self.h


class Rule(Block):
    def __init__(self, colour=SILVER, h=1):
        self.c, self.h = colour, h

    def layout(self, cv, w):
        self.w = w
        return self.h

    def draw(self, cv, cr, x, y):
        fill(cr, x, y, self.w, self.h, self.c)


class Text(Block):
    """One paragraph. runs: str | B | A | ('#rrggbb', str)."""
    def __init__(self, *runs, font=TAHOMA, colour='#000000', bold=False, align='left', nowrap=False, line=0, indent=0,
                 linkcolour=LINK, hot=LINKHOT, underline='hover', ellipsis=False):
        self.runs, self.font, self.colour, self.bold, self.align = runs, font, colour, bold, align
        self.nowrap, self.line, self.linkcolour, self.hotcolour, self.underline = nowrap, line, linkcolour, hot, underline
        self.ellipsis = ellipsis
        self.hot = None; self.lo = None; self._mk = None

    def links(self):
        return [r for r in self.runs if isinstance(r, A)]

    def markup(self):
        out = []
        for r in self.runs:
            if isinstance(r, A):
                if not r.enabled:
                    out.append('<span foreground="%s">%s</span>' % (DIM, esc(r.text)))
                else:
                    hot = r is self.hot
                    u = hot if self.underline == 'hover' else self.underline
                    t = '<span foreground="%s">%s</span>' % (self.hotcolour if hot else self.linkcolour, esc(r.text)); t = '<b>%s</b>' % t if r.bold else t
                    out.append('<u>%s</u>' % t if u else t)
            elif isinstance(r, B):
                out.append('<b>%s</b>' % esc(r))
            elif isinstance(r, tuple):
                out.append('<span foreground="%s">%s</span>' % (r[0], esc(r[1])))
            else:
                out.append(esc(r))
        m = ''.join(out)
        # GDI never joined letters: no ligatures
        return '<span font_features="liga=0,clig=0,dlig=0">%s</span>' % ('<b>%s</b>' % m if self.bold else m)

    def layout(self, cv, w):
        if self.lo is None:
            self.lo = cv.create_pango_layout('')
            fd = Pango.FontDescription(); fd.set_family(self.font[0]); fd.set_absolute_size(self.font[1] * Pango.SCALE)
            self.lo.set_font_description(fd)
            self.lo.set_wrap(Pango.WrapMode.WORD_CHAR)
        mk = self.markup()
        if mk != self._mk:
            self._mk = mk; self.lo.set_markup(mk, -1)
        self.w = w
        if self.nowrap and not self.ellipsis:
            self.lo.set_width(-1)
        else:
            self.lo.set_width(max(10, int(w)) * Pango.SCALE)
            if self.ellipsis:
                self.lo.set_ellipsize(Pango.EllipsizeMode.END); self.lo.set_height(-1)
        self.tw, th = self.lo.get_pixel_size()
        self.dy = 0
        if self.line:
            n = self.lo.get_line_count(); th = max(th, n * self.line) if n > 1 else self.line
            self.dy = (self.line - self.lo.get_pixel_size()[1]) // 2 if n == 1 else 0
        self.h = th
        return th

    def ox(self):
        return {'left': 0, 'center': (self.w - self.tw) // 2, 'right': self.w - self.tw}[self.align]

    def draw(self, cv, cr, x, y):
        cr.set_source_rgb(*rgb(self.colour)); cr.move_to(round(x + self.ox()), round(y + self.dy))
        PangoCairo.show_layout(cr, self.lo)
        for r in self.runs:
            if isinstance(r, A) and r is cv.focused and cv.show_focus:
                for rect, a in self.rects():
                    if a is r:
                        focus_rect(cr, x + rect[0] - 1, y + rect[1], rect[2] + 2, rect[3])

    def rects(self):
        """pixel rectangles of the links, one per line touched"""
        out, pos = [], 0
        for r in self.runs:
            s = r.text if isinstance(r, A) else r[1] if isinstance(r, tuple) else r
            n = len(clean(s).encode())
            if isinstance(r, A) and n:
                it = self.lo.get_iter()
                while True:
                    ln = it.get_line_readonly(); _, lr = it.get_line_extents()
                    a, b = max(pos, ln.start_index), min(pos + n, ln.start_index + ln.length)
                    if a < b:
                        x0 = ln.index_to_x(a, False) / Pango.SCALE; x1 = ln.index_to_x(b - 1, True) / Pango.SCALE
                        # x is relative to the line start
                        lx = lr.x / Pango.SCALE
                        out.append(((self.ox() + lx + min(x0, x1), self.dy + lr.y / Pango.SCALE, abs(x1 - x0), lr.height / Pango.SCALE), r))
                    if not it.next_line():
                        break
            pos += n
        return out

    def targets(self, x, y):
        for (rx, ry, rw, rh), a in self.rects():
            if a.enabled:
                yield (x + rx, y + ry, rw, rh), a, self

    def parts(self, x, y):
        words = clean(''.join(r.text if isinstance(r, A) else r[1] if isinstance(r, tuple) else r for r in self.runs)).strip()
        links = {}
        for (rx, ry, rw, rh), a in self.rects() if self.links() else ():
            links.setdefault(id(a), ((x + rx, y + ry, rw, rh), 'link', clean(a.text), a))      # a link over two lines is one link
        if words and not (len(links) == 1 and next(iter(links.values()))[2].strip() == words):
            yield (x, y, self.w, self.h), 'label', words, None
        yield from links.values()


class Img(Block):
    def __init__(self, name=None, icon=None, size=32, cb=None, tip=''):
        self.name, self.icon, self.size, self.cb, self.tip, self.enabled = name, icon, size, cb, tip, True
        self.iw = size

    def layout(self, cv, w):
        self.w = w
        if self.name:
            self.s, self.iw, self.h = image(self.name, cv.get_scale_factor())
        else:
            self.s, self.h = themed(self.icon, self.size, cv.get_scale_factor()), self.size
        return self.h

    def draw(self, cv, cr, x, y):
        paint(cr, self.s, round(x), round(y))

    def targets(self, x, y):
        if self.cb:
            yield (x, y, self.iw, self.h), self, self

    def parts(self, x, y):
        if self.cb:
            yield (x, y, self.iw, self.h), 'link', plain(getattr(self, 'tip', '') or 'Picture'), self


class Button(Block):
    """A page button: Win2K push button, 22 px high, text + 34 px wide (as measured on the site)."""
    def __init__(self, text, cb, enabled=True, minw=0, align='left', tip='', h=22, pad=34):
        self.pad = pad; self.text, self.cb, self.enabled, self.minw, self.align, self.tip, self.bh = text, cb, enabled, minw, align, tip, h
        self.t = Text(text, nowrap=True)

    def layout(self, cv, w):
        self.w = w; self.h = self.bh
        self.t.layout(cv, w); self.bw = max(self.minw, self.t.tw + self.pad)
        return self.h

    def bx(self):
        return {'left': 0, 'center': (self.w - self.bw) // 2, 'right': self.w - self.bw}[self.align]

    def draw(self, cv, cr, x, y):
        x = round(x + self.bx()); y = round(y); w, h = self.bw, self.h
        down = cv.pressed is self and cv.hover is self
        fill(cr, x, y, w, h, FACE)
        if cv.focused is self:      # default/focused button: black frame, as IE draws it
            fill(cr, x, y, w, 1, BLACK); fill(cr, x, y + h - 1, w, 1, BLACK); fill(cr, x, y, 1, h, BLACK); fill(cr, x + w - 1, y, 1, h, BLACK)
            i = 1
        else:
            i = 0
        g, d = rgb('808080'), rgb('404040')
        if down:
            fill(cr, x + 1, y + 1, w - 2, 1, g); fill(cr, x + 1, y + 1, 1, h - 2, g); fill(cr, x + 1, y + h - 2, w - 2, 1, g); fill(cr, x + w - 2, y + 1, 1, h - 2, g)
        else:
            fill(cr, x + i, y + i, w - 2 * i, 1, WHITE); fill(cr, x + i, y + i, 1, h - 2 * i, WHITE)
            fill(cr, x + i, y + h - 1 - i, w - 2 * i, 1, d); fill(cr, x + w - 1 - i, y + i, 1, h - 2 * i, d)
            fill(cr, x + i + 1, y + h - 2 - i, w - 2 * i - 2, 1, g); fill(cr, x + w - 2 - i, y + i + 1, 1, h - 2 * i - 2, g)
        o = 1 if down else 0
        tx, ty = x + (w - self.t.tw) // 2 + o, y + (h - self.t.h) // 2 + o
        if self.enabled:
            self.t.colour = '#000000'; self.t.draw(cv, cr, tx, ty)
        else:
            self.t.colour = '#ffffff'; self.t.draw(cv, cr, tx + 1, ty + 1); self.t.colour = '#808080'; self.t.draw(cv, cr, tx, ty)
        if cv.focused is self and cv.show_focus:
            focus_rect(cr, x + 4, y + 4, w - 8, h - 8)

    def targets(self, x, y):
        if self.enabled:
            yield (x + self.bx(), y, self.bw, self.h), self, self

    def parts(self, x, y):
        yield (x + self.bx(), y, self.bw, self.h), 'push button', plain(self.text), self


class V(Block):
    """Vertical stack with CSS-like padding, background and border. pad/border = (top, right, bottom, left)."""
    def __init__(self, *kids, pad=(0, 0, 0, 0), bg=None, border=None, bc=BLACK, minh=0, on_draw=None, cb=None, tip=''):
        self.kids, self.pad, self.bg, self.border, self.bc, self.minh, self.on_draw = list(kids), pad, bg, border or (0, 0, 0, 0), bc, minh, on_draw
        self.cb, self.tip, self.enabled = cb, tip, True

    def layout(self, cv, w):
        self.w = w
        t, r, b, l = (self.pad[i] + self.border[i] for i in range(4))
        y = t; self.pos = []
        for k in self.kids:
            self.pos.append(y); y += k.layout(cv, w - l - r)
        self.h = max(y + b, self.minh)
        return self.h

    def _span(self, y0, y1):
        """index range of the children that touch y0..y1 (own coordinates)"""
        import bisect
        a = max(0, bisect.bisect_right(self.pos, y0) - 1); b = bisect.bisect_left(self.pos, y1)
        return range(a, b)

    def draw(self, cv, cr, x, y):
        if self.bg:
            fill(cr, x, y, self.w, self.h, self.bg)
        t, r, b, l = self.border
        if t: fill(cr, x, y, self.w, t, self.bc)
        if b: fill(cr, x, y + self.h - b, self.w, b, self.bc)
        if l: fill(cr, x, y, l, self.h, self.bc)
        if r: fill(cr, x + self.w - r, y, r, self.h, self.bc)
        if self.on_draw:
            self.on_draw(cv, cr, x, y, self)
        c = cr.clip_extents()
        for i in self._span(c[1] - y, c[3] - y):
            self.kids[i].draw(cv, cr, x + self.pad[3] + l, y + self.pos[i])

    def targets(self, x, y):
        if self.cb:
            yield (x, y, self.w, self.h), self, self
        for k, p in zip(self.kids, self.pos):
            yield from k.targets(x + self.pad[3] + self.border[3], y + p)

    def parts(self, x, y):
        inner = [p for k, pos in zip(self.kids, getattr(self, 'pos', ())) for p in k.parts(x + self.pad[3] + self.border[3], y + pos)]
        if self.cb:                                 # the whole box is one thing to click
            yield (x, y, self.w, self.h), 'link', ' '.join(p[2] for p in inner) or plain(self.tip), self
        else:
            yield from inner


class H(Block):
    """Row. cells: (block, width or None for the rest, vertical align 't'/'m'/'b')."""
    def __init__(self, *cells, gap=0, pad=(0, 0, 0, 0), bg=None, minh=0):
        self.cells = [(c + ('t',))[:3] if isinstance(c, tuple) else (c, None, 't') for c in cells]
        self.gap, self.pad, self.bg, self.minh = gap, pad, bg, minh

    def layout(self, cv, w):
        self.w = w; inner = w - self.pad[1] - self.pad[3] - self.gap * (len(self.cells) - 1)
        fixed = sum(c[1] if c[1] >= 1 else inner * c[1] for c in self.cells if c[1] is not None)
        flex = max(1, sum(c[1] is None for c in self.cells)); x = self.pad[3]; self.xs = []; mh = 0
        for b, cw, _ in self.cells:
            cw = (inner - fixed) // flex if cw is None else cw if cw >= 1 else int(inner * cw)
            self.xs.append((x, cw)); mh = max(mh, b.layout(cv, cw)); x += cw + self.gap
        self.h = max(self.minh, mh + self.pad[0] + self.pad[2]); self.ih = self.h - self.pad[0] - self.pad[2]
        return self.h

    def _y(self, i):
        b, _, va = self.cells[i]
        return self.pad[0] + {'t': 0, 'm': (self.ih - b.h) // 2, 'b': self.ih - b.h}[va]

    def draw(self, cv, cr, x, y):
        if self.bg:
            fill(cr, x, y, self.w, self.h, self.bg)
        for i, (b, _, _) in enumerate(self.cells):
            b.draw(cv, cr, x + self.xs[i][0], y + self._y(i))

    def targets(self, x, y):
        for i, (b, _, _) in enumerate(self.cells):
            yield from b.targets(x + self.xs[i][0], y + self._y(i))

    def parts(self, x, y):
        for i, (b, _, _) in enumerate(self.cells if hasattr(self, 'xs') else ()):
            yield from b.parts(x + self.xs[i][0], y + self._y(i))


class Bar(Block):
    """IE's blocky progress bar: sunken 15 px field with 7x11 highlight blocks, or a running block when value is None."""
    def __init__(self, value=0.0, h=15):
        self.value, self.h = value, h; self.phase = 0

    def layout(self, cv, w):
        self.w = w
        return self.h

    def draw(self, cv, cr, x, y):
        w, h = self.w, self.h; hl = rgb('0a246a')
        fill(cr, x, y, w, h, rgb('808080')); fill(cr, x + 1, y + 1, w - 1, h - 1, WHITE); fill(cr, x + 1, y + 1, w - 2, h - 2, FACE)
        n = (w - 4) // 8
        if self.value is None:
            on = {(self.phase + i) % n for i in range(5)}
        else:
            on = range(min(n, int(round(n * min(1.0, max(0.0, self.value))))))
        for i in on:
            fill(cr, x + 2 + i * 8, y + 2, 7, h - 4, hl)


def Heading(t):
    return Text(t, font=ARIAL, colour=HEADING)


# ------------------------------------------------------------------------------------------------ canvas
class Canvas(Gtk.DrawingArea):
    """Shows one block, scrolls it itself (no X window size limit), and runs links and buttons."""
    def __init__(self, bg=WHITE, status=None, scroll=True):
        super().__init__()
        self.bg, self.status, self.root = bg, status or (lambda t: None), None
        self.focused = self.hover = self.pressed = None; self.show_focus = False
        self.adj = Gtk.Adjustment(value=0, lower=0, upper=1, step_increment=40, page_increment=200, page_size=1)
        self.adj.connect('value-changed', lambda a: self.queue_draw())
        self.scroll = scroll; self.on_focus = None; self._t = None; self._hovtext = None; self._w = 0
        self.set_can_focus(True); self.set_has_tooltip(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                        | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK | Gdk.EventMask.KEY_PRESS_MASK
                        | Gdk.EventMask.TOUCH_MASK)
        self.connect('draw', self._draw); self.connect('size-allocate', lambda w, a: self.relayout())
        self.connect('button-press-event', self._press); self.connect('button-release-event', self._release)
        self.connect('motion-notify-event', self._motion); self.connect('leave-notify-event', lambda *a: self._set_hover(None, None))
        self.connect('scroll-event', self._scroll); self.connect('key-press-event', self._key)
        self.connect('focus-in-event', lambda *a: self.queue_draw()); self.connect('query-tooltip', self._tip)
        self.connect('notify::scale-factor', lambda *a: self.relayout())
        a11y.items(self, self.a11y_parts, self.a11y_press, 'document web', 'Windows Update')
        self._drag = Gtk.GestureDrag.new(self); self._drag.set_touch_only(True)
        self._drag.connect('drag-begin', lambda g, x, y: setattr(self, '_drag0', self.adj.get_value()))
        self._drag.connect('drag-update', lambda g, dx, dy: self.adj.set_value(self._drag0 - dy))

    def a11y_parts(self):
        """the page for a screen reader"""
        out, self._parts, top = [], {}, round(self.adj.get_value())
        for n, ((x, y, w, h), role, name, o) in enumerate(self.root.parts(0, 0) if self.root is not None else ()):
            self._parts[str(n)] = o
            state = '' if o is None else ('pf' if o.enabled else 'd') + ('F' if o is self.focused else '')
            out.append(a11y.item(str(n), role, name, x, y - top, w, h, state))
        return out

    def a11y_press(self, key):
        o = self._parts.get(key)
        if o is not None and o.enabled and o.cb:
            GLib.idle_add(lambda: o.cb() and False)

    def set(self, block, top=True):
        self.root = block; self.focused = self.hover = self.pressed = None; self._hovtext = None
        self.status('')
        if top:
            self.adj.set_value(0)
        self.relayout()

    def relayout(self):
        a = self.get_allocation()
        if self.root is None or a.width < 2:
            return
        h = self.root.layout(self, a.width); self._t = None
        self.adj.configure(min(self.adj.get_value(), max(0, h - a.height)), 0, max(h, a.height), 40, max(40, a.height - 40), a.height)
        self.need = h
        self.queue_draw()

    def natural(self, w):
        return self.root.layout(self, w)

    def all_targets(self):
        if self._t is None and self.root is not None:
            self._t = list(self.root.targets(0, 0))
        return self._t or []

    def at(self, x, y):
        y += round(self.adj.get_value())
        for r, o, b in reversed(self.all_targets()):
            if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]:
                return o, b
        return None, None

    def _draw(self, w, cr):
        a = self.get_allocation()
        fill(cr, 0, 0, a.width, a.height, self.bg)
        if self.root is not None:
            self.root.draw(self, cr, 0, -round(self.adj.get_value()))
        return False

    def _set_hover(self, o, b):
        if o is self.hover:
            return
        if self._hovtext is not None:
            self._hovtext.hot = None; self._hovtext.layout(self, self._hovtext.w); self._hovtext = None
        self.hover = o
        if isinstance(b, Text) and isinstance(o, A):
            b.hot = o; b.layout(self, b.w); self._hovtext = b
        win = self.get_window()
        if win:
            win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'pointer') if o is not None and not isinstance(o, Button) else None)
        self.status(plain(getattr(o, 'tip', '') or ''))
        self.queue_draw()

    def _motion(self, w, ev):
        self._set_hover(*self.at(ev.x, ev.y))
        return False

    def _press(self, w, ev):
        self.grab_focus()
        if ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS:
            o, b = self.at(ev.x, ev.y); self._set_hover(o, b); self.pressed = o; self.show_focus = False
            if o is not None:
                self.focused = o
            self.queue_draw()
        return True

    def _release(self, w, ev):
        o, self.pressed = self.pressed, None
        self.queue_draw()
        if o is not None and ev.button == 1 and self.at(ev.x, ev.y)[0] is o and o.cb and o.enabled:
            GLib.idle_add(lambda: o.cb() and False)
        return True

    def _scroll(self, w, ev):
        ok, dx, dy = ev.get_scroll_deltas()
        if not ok:
            dy = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(ev.direction, 0)
        self.adj.set_value(self.adj.get_value() + dy * 48)
        self._set_hover(*self.at(ev.x, ev.y))
        return True

    def _tip(self, w, x, y, kb, tip):
        t = getattr(self.hover, 'tip', '') if self.hover is not None else ''
        if not t:
            return False
        tip.set_text(plain(t))
        return True

    def step_focus(self, d):
        """Tab order inside the page; False when it runs out, so Tab moves on to the next frame."""
        seen, order = set(), []
        for r, o, b in self.all_targets():
            if id(o) not in seen and o.enabled:
                seen.add(id(o)); order.append((r, o))
        ids = [o for r, o in order]
        i = ids.index(self.focused) + d if self.focused in ids else (0 if d > 0 else len(ids) - 1)
        if not 0 <= i < len(ids):
            self.focused = None; self.queue_draw()
            return False
        self.focused, self.show_focus = ids[i], True
        r = order[i][0]; v, p = self.adj.get_value(), self.adj.get_page_size()
        if r[1] < v or r[1] + r[3] > v + p:
            self.adj.set_value(max(0, r[1] - p / 3))
        self.status(plain(getattr(self.focused, 'tip', '') or ''))
        self.queue_draw()
        return True

    def _key(self, w, ev):
        k = Gdk.keyval_name(ev.keyval); a = self.adj
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        if k in ('Tab', 'ISO_Left_Tab'):
            return self.step_focus(-1 if k == 'ISO_Left_Tab' or ev.state & Gdk.ModifierType.SHIFT_MASK else 1)
        if k in ('Return', 'KP_Enter') or (k == 'space' and isinstance(self.focused, Button)):
            o = self.focused
            if o is not None and o.enabled and o.cb:
                GLib.idle_add(lambda: o.cb() and False)
                return True
            return False
        step = {'Up': -40, 'Down': 40, 'Page_Up': -a.get_page_increment(), 'Page_Down': a.get_page_increment(), 'space': a.get_page_increment()}.get(k)
        if step:
            a.set_value(a.get_value() + step)
        elif k == 'Home':
            a.set_value(0)
        elif k == 'End':
            a.set_value(a.get_upper())
        else:
            return False
        return True


class Frame(Gtk.Box):
    """A canvas with its own Win2K scroll bar, like one frame of the page. auto: the bar hides when not needed."""
    def __init__(self, bg=WHITE, status=None, auto=True):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.cv = Canvas(bg, status)
        self.bar = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.cv.adj)
        self.pack_start(self.cv, True, True, 0); self.pack_start(self.bar, False, False, 0)
        self.bar.set_no_show_all(True); self.auto = auto
        self.cv.adj.connect('changed', self._need); self._pend = 0
        self.bar.show() if not auto else None

    def _need(self, a):
        if not self.auto:
            self.bar.set_sensitive(a.get_upper() > a.get_page_size() + 0.5)
            return
        want = a.get_upper() > a.get_page_size() + 0.5
        if want != self.bar.get_visible() and not self._pend:
            self._pend = GLib.idle_add(self._apply)

    def _apply(self):
        self._pend = 0; a = self.cv.adj
        self.bar.set_visible(a.get_upper() > a.get_page_size() + 0.5)
        return False
