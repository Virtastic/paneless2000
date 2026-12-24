"""The Windows 2000 common "Color" dialog (comdlg32 CHOOSECOLOR), laid out from its template.

choose(parent, rgb, title="Color") -> (r, g, b) floats, or None. Custom colours are kept for the session and in
~/.config/ment2k/colors/colors.ini.
"""
import cairo

from .common import Gtk, Gdk, fill, thin_sunken, sunken, load_ini, save_ini, FACE, WHITE, BLACK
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
    """8 columns of colour boxes with the dotted focus frame around the chosen one."""

    def __init__(self, colours, rows, pick):
        super().__init__()
        self.colours, self.rows, self.pick, self.sel = colours, rows, pick, None
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", self.draw)
        self.connect("button-press-event", self.press)

    def cell(self, i):
        cw, ch = self.get_allocated_width() / 8, self.get_allocated_height() / self.rows
        return int(i % 8 * cw), int(i // 8 * ch), int(cw), int(ch)

    def draw(self, w, cr):
        for i, c in enumerate(self.colours):
            x, y, cw, ch = self.cell(i)
            sunken(cr, x + 3, y + 3, cw - 6, ch - 6, tuple(v / 255 for v in c))
            if i == self.sel:
                cr.set_source_rgb(*BLACK)
                for k in range(0, cw, 2):
                    cr.rectangle(x + k, y, 1, 1)
                    cr.rectangle(x + k, y + ch - 1, 1, 1)
                for k in range(0, ch, 2):
                    cr.rectangle(x, y + k, 1, 1)
                    cr.rectangle(x + cw - 1, y + k, 1, 1)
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
        if self.rgb in self.basic.colours:
            self.basic.sel = self.basic.colours.index(self.rgb)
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
    def on_map(self, w, ev):
        W, H = w.get_allocated_width() - 2, w.get_allocated_height() - 2
        h = min(MAX - 1, max(0, int(ev.x * MAX / W)))
        s = min(MAX, max(0, int((H - ev.y) * MAX / H)))
        self.hls = (h, s, self.hls[2])
        self.rgb = to_rgb(*self.hls)
        self.show()
        return True

    def on_lum(self, w, ev):
        H = w.get_allocated_height() - 8
        self.hls = self.hls[:2] + (min(MAX, max(0, int((H - ev.y + 4) * MAX / H))),)
        self.rgb = to_rgb(*self.hls)
        self.show()
        return True

    def draw_map(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        if self._map is None:
            s = cairo.ImageSurface(cairo.FORMAT_RGB24, 60, 48)
            c = cairo.Context(s)
            for j in range(48):
                for i in range(60):
                    fill(c, i, j, 1, 1, tuple(v / 255 for v in to_rgb(i * 4, MAX - j * 5, 120)))
            self._map = s
        cr.save()
        cr.scale(W / 60, H / 48)
        cr.set_source_surface(self._map, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        cr.restore()
        thin_sunken(cr, 0, 0, W, H)
        x, y = int(self.hls[0] * (W - 2) / MAX) + 1, H - 1 - int(self.hls[1] * (H - 2) / MAX)
        for dx, dy, ww, hh in ((-10, -1, 6, 3), (5, -1, 6, 3), (-1, -10, 3, 6), (-1, 5, 3, 6)):
            fill(cr, x + dx, y + dy, ww, hh, BLACK)
        return True

    def draw_lum(self, w, cr):
        H, bw = w.get_allocated_height() - 8, w.get_allocated_width() - 14
        fill(cr, 0, 0, bw + 14, H + 8, FACE)
        for j in range(H):
            q = MAX - j * MAX // max(1, H - 1)
            fill(cr, 0, 4 + j, bw, 1, tuple(v / 255 for v in to_rgb(self.hls[0], self.hls[1], q)))
        thin_sunken(cr, 0, 4, bw, H)
        y = 4 + H - 1 - int(self.hls[2] * (H - 1) / MAX)
        for k in range(5):
            fill(cr, bw + 2 + k, y - k, 1, 2 * k + 1, BLACK)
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
