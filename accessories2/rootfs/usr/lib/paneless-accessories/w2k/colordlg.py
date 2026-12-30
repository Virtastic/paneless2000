"""The Windows 2000 common "Color" dialog (comdlg32 CHOOSECOLOR), laid out from its template.

choose(parent, rgb, title="Color") -> (r, g, b) floats, or None. Custom colours are kept for the session and in
~/.config/paneless/colors/colors.ini.
"""
import cairo

from .common import Gtk, Gdk, fill, thin_sunken, sunken, load_ini, save_ini, FACE, WHITE, BLACK
import paneless_a11y as a11y  # noqa: E402
from .res import dialog

# comdlg32.dll, 48 COLORREFs (0x00BBGGRR)
BASIC = [int(v, 16) for v in """8080FF 80FFFF 80FF80 80FF00 FFFF80 FF8000 C080FF FF80FF 0000FF 00FFFF 00FF80 40FF00 FFFF00 C08000
C08080 FF00FF 404080 4080FF 00FF00 808000 804000 FF8080 400080 8000FF 000080 0080FF 008000 408000 FF0000 A00000 800080 FF0080
000040 004080 004000 404000 800000 400000 400040 800040 000000 008080 408080 808080 808040 C0C0C0 400040 FFFFFF""".split()]
MAX = 240                                       # hue, saturation and luminosity run from 0 to 240 (hue to 239)


def ref(v):
    return v & 255, v >> 8 & 255, v >> 16 & 255


def to_hls(r, g, b):
    """Windows' integer RGBtoHLS."""
    hi, lo = max(r, g, b), min(r, g, b)
    lum = ((hi + lo) * MAX + 255) // 510
    if hi == lo:
        return 160, 0, lum
    d = hi - lo
    sat = (d * MAX + (hi + lo) // 2) // (hi + lo) if lum <= MAX // 2 else (d * MAX + (510 - hi - lo) // 2) // (510 - hi - lo)
    rd, gd, bd = (((hi - c) * (MAX // 6) + d // 2) // d for c in (r, g, b))
    hue = bd - gd if r == hi else MAX // 3 + rd - bd if g == hi else 2 * MAX // 3 + gd - rd
    return hue % MAX, sat, lum


def to_rgb(h, s, lum):
    """Windows' integer HLStoRGB."""
    if s == 0:
        return (lum * 255 // MAX,) * 3
    m2 = (lum * (MAX + s) + MAX // 2) // MAX if lum <= MAX // 2 else lum + s - (lum * s + MAX // 2) // MAX
    m1 = 2 * lum - m2

    def part(x):
        x %= MAX
        if x < MAX // 6:
            return m1 + ((m2 - m1) * x + MAX // 12) // (MAX // 6)
        if x < MAX // 2:
            return m2
        if x < MAX * 2 // 3:
            return m1 + ((m2 - m1) * (MAX * 2 // 3 - x) + MAX // 12) // (MAX // 6)
        return m1
    return tuple(min(255, (part(h + o) * 255 + MAX // 2) // MAX) for o in (MAX // 3, 0, -(MAX // 3)))


class _Grid(Gtk.DrawingArea):
    """8 columns of colour boxes, 20 x 17, 25 and 22 px apart; the chosen one has a black frame and, as the last one used, dots round it."""

    def __init__(self, colours, rows, pick):
        super().__init__()
        a11y.items(self, lambda: [a11y.item(i, 'radio button', 'Color, red %d, green %d, blue %d' % tuple(int(v) for v in c), *self.cell(i), 'pc' + ('C' if i == self.sel else '')) for i, c in enumerate(self.colours)],
                   None, 'panel', 'Colors')
        self.colours, self.rows, self.pick, self.sel = colours, rows, pick, None
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", self.draw)
        self.connect("button-press-event", self.press)

    def cell(self, i):
        return i % 8 * 25, i // 8 * 22, 25, 22           # comdlg32: whole pixels, the rest of the frame stays empty

    def draw(self, w, cr):
        for i, c in enumerate(self.colours):
            x, y, cw, ch = self.cell(i)
            sunken(cr, x + 3, y + 3, 20, 17, tuple(v / 255 for v in c))
        if self.sel is not None:
            x, y, cw, ch = self.cell(self.sel)
            cr.set_source_rgb(*BLACK)
            for px, py, pw, ph in ((2, 2, 22, 1), (2, 20, 22, 1), (2, 2, 1, 19), (23, 2, 1, 19)):
                cr.rectangle(x + px, y + py, pw, ph)
            cr.fill()
            cr.set_source_rgb(*(1 - v for v in FACE))                    # DrawFocusRect turns the grey round
            for px, py in [(i, j) for i in range(cw + 1) for j in (0, ch)] + [(i, j) for j in range(1, ch) for i in (0, cw)]:
                if (px + py) % 2 == 0:
                    cr.rectangle(x + px, y + py, 1, 1)
            cr.fill()
        return True

    def press(self, w, ev):
        for i in range(len(self.colours)):
            x, y, cw, ch = self.cell(i)
            if x <= ev.x < x + cw and y <= ev.y < y + ch:
                self.sel = i
                self.pick(self, i)
                self.queue_draw()
        return True


class ColorDialog:
    def __init__(self, parent, rgb, title="Color"):
        self.rgb = tuple(int(round(v * 255)) for v in rgb)
        self.hls = to_hls(*self.rgb)
        self.ini = load_ini("colors")
        saved = self.ini["colors"].get("custom", "").split()
        self.custom = [ref(int(v, 16)) for v in saved] if len(saved) == 16 else [(255, 255, 255)] * 16
        self.slot, self.busy, self._map = 0, False, None
        grid = {720: lambda c: self.basic, 721: lambda c: self.cust,
                710: lambda c: self.area(self.draw_map, self.on_map), 702: lambda c: self.area(self.draw_lum, self.on_lum),
                709: lambda c: self.area(self.draw_cur, None)}
        self.basic = _Grid([ref(v) for v in BASIC], 6, self.pick)
        self.cust = _Grid(self.custom, 2, self.pick)
        self.d = d = dialog(parent, "comdlg32", "CHOOSECOLOR", title=title, custom=grid)
        self.p = p = d.page
        p.hide(713)
        p.hide(1038)                            # Help is only there when the program asks for it
        # the luminosity bar needs room for its arrow
        x, y, w, h = p.outer[702]._w2k_rect
        p.move_ctrl(702, x=x, y=y - 4, w=w + 14, h=h + 8)
        self.full = p.dw
        self.basic.sel = self.basic.colours.index(self.rgb) if self.rgb in self.basic.colours else 0
        css = Gtk.CssProvider()
        css.load_from_data(b"entry { padding-left: 1px; }")         # so narrow a field has no margin (measured)
        for cid in (703, 704, 705, 706, 707, 708):
            p.w[cid].get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        p.click(719, self.expand)
        p.click(712, self.add_custom)
        for k, cid in enumerate((703, 704, 705, 706, 707, 708)):
            p.on(cid, "changed", lambda e, k=k: self.typed(k))
        self.show()
        d.show_all()
        self.fold(True)

    def area(self, draw, cb):
        a = Gtk.DrawingArea()
        a.connect("draw", draw)
        if cb:
            a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_MOTION_MASK)
            a.connect("button-press-event", cb)
            a.connect("motion-notify-event", cb)
        return a

    def fold(self, small):
        p = self.p
        edge = p.outer[710]._w2k_rect[0] - 4
        for w in p.get_children():
            if w._w2k_rect[0] >= edge and w not in (p.outer[713], p.outer[1038]):
                w.set_visible(not small)
        p.dw = 148 if small else self.full
        p.set_size_request(-1, -1)
        p.queue_resize()
        self.d.resize(1, 1)

    def expand(self):
        self.p.sensitive(719, False)
        self.fold(False)

    def pick(self, grid, i):
        other = self.cust if grid is self.basic else self.basic
        other.sel = None
        other.queue_draw()
        if grid is self.cust:
            self.slot = i
        self.set_rgb(grid.colours[i])

    def set_rgb(self, rgb):
        self.rgb = tuple(rgb)
        self.hls = to_hls(*self.rgb)
        self.show()

    def show(self):
        self.busy = True
        for cid, v in zip((703, 704, 705, 706, 707, 708), self.hls + self.rgb):
            if self.p.text(cid) != str(v):
                self.p.text(cid, str(v))
        self.busy = False
        for cid in (710, 702, 709):
            self.p.outer[cid].queue_draw()

    def typed(self, k):
        if self.busy:
            return
        t = [self.p.text(c) for c in (703, 704, 705, 706, 707, 708)]
        if not t[k].isdigit():
            return
        if k < 3:
            self.hls = tuple(min(MAX - (i == 0), int(v or 0)) for i, v in enumerate(t[:3]))
            self.rgb = to_rgb(*self.hls)
        else:
            self.rgb = tuple(min(255, int(v or 0)) for v in t[3:])
            self.hls = to_hls(*self.rgb)
        self.show()

    def add_custom(self):
        self.custom[self.slot] = self.rgb
        self.slot = (self.slot + 1) % 16
        self.cust.queue_draw()

    # hue/saturation field, luminosity bar, current colour
    # The arithmetic is comdlg32's own (read out of its code): 60 columns of 4, 30 rows of 8, a bar of 31 steps.
    def on_map(self, w, ev):
        W, H = w.get_allocated_width() - 2, w.get_allocated_height() - 2
        x, y = min(W - 1, max(0, int(ev.x) - 1)), min(H - 1, max(0, int(ev.y) - 1))
        self.hls = (x * (MAX - 1) // (W - 1), MAX - y * MAX // (H - 1), self.hls[2])
        self.rgb = to_rgb(*self.hls)
        self.show()
        return True

    def on_lum(self, w, ev):
        H = w.get_allocated_height() - 10
        self.hls = self.hls[:2] + (MAX - min(H - 1, max(0, int(ev.y) - 5)) * MAX // (H - 1),)
        self.rgb = to_rgb(*self.hls)
        self.show()
        return True

    def draw_map(self, w, cr):
        W, H = w.get_allocated_width() - 2, w.get_allocated_height() - 2
        if self._map is None:
            s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
            c = cairo.Context(s)
            for j in range(30):
                y0, y1 = 8 * H * j // MAX, 8 * H * (j + 1) // MAX
                for i in range(60):
                    x0, x1 = 4 * W * i // MAX, 4 * W * (i + 1) // MAX
                    fill(c, x0, y0, x1 - x0, y1 - y0, tuple(v / 255 for v in to_rgb(i * 4, MAX - j * 8, 120)))
            self._map = s
        cr.set_source_surface(self._map, 1, 1)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        thin_sunken(cr, 0, 0, W + 2, H + 2)
        x, y = self.hls[0] * W // (MAX - 1) + 1, (MAX - self.hls[1]) * (H - 1) // MAX + 1
        cr.rectangle(1, 1, W, H)
        cr.clip()
        for dx, dy, ww, hh in ((-9, -1, 5, 3), (5, -1, 5, 3), (-1, -9, 3, 5), (-1, 5, 3, 5)):
            fill(cr, x + dx, y + dy, ww, hh, BLACK)
        return True

    def draw_lum(self, w, cr):
        H, bw = w.get_allocated_height() - 10, w.get_allocated_width() - 14
        fill(cr, 0, 0, bw + 14, H + 10, FACE)
        low = H                                         # from the bottom up: black 4 px, then steps of 8, white fills the rest
        for q in range(0, MAX + 1, 8):
            top = 0 if q == MAX else ((H + 4) * MAX - H * (q + 8)) // MAX if q else H - 4
            fill(cr, 1, 5 + top, bw - 2, low - top, tuple(v / 255 for v in to_rgb(self.hls[0], self.hls[1], q)))
            low = top
        thin_sunken(cr, 0, 4, bw, H + 2)
        y = 5 + (MAX - self.hls[2]) * (H - 1) // MAX
        for k in range(5):
            fill(cr, bw + 1 + k, y - k, 1, 2 * k + 1, BLACK)
        return True

    def draw_cur(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, tuple(v / 255 for v in self.rgb))
        thin_sunken(cr, 0, 0, W, H)
        return True

    def run(self):
        ok = self.d.run() == Gtk.ResponseType.OK
        self.d.destroy()
        if not ok:
            return None
        self.ini["colors"]["custom"] = " ".join("%02X%02X%02X" % (b, g, r) for r, g, b in self.custom)
        try:
            save_ini("colors", self.ini)
        except OSError:
            pass
        return tuple(v / 255 for v in self.rgb)


def choose(parent, rgb, title="Color"):
    return ColorDialog(parent, rgb, title).run()


__all__ = ["choose", "ColorDialog", "to_hls", "to_rgb", "WHITE"]
