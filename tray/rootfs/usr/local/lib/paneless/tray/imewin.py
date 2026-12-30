"""PANELESS: the windows of the input methods as Windows 2000 had them: status bar, composition (reading) window and candidate window, in
the shapes of MS-IME 2000 (jp), the Korean IME (ko), MS-PinYin98 (py), the older Chinese IMEs (wpy) and New Phonetic / New ChangJie (tw).
They only draw and report clicks; ime.py knows what is typed. No window here ever takes the focus."""
import os

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gtk, Pango, PangoCairo
import cairo

import inputs

PIC = os.path.join(inputs.DIR, "pic")
FONT = {"jp": "Noto Sans CJK JP", "ko": "Noto Sans CJK KR", "chs": "Noto Sans CJK SC", "cht": "Noto Sans CJK TC"}
_pics = {}


def pic(name):
    if name not in _pics:
        _pics[name] = GdkPixbuf.Pixbuf.new_from_file(os.path.join(PIC, name + ".png"))
    return _pics[name]


def put(cr, name, x, y):
    p = pic(name)
    Gdk.cairo_set_source_pixbuf(cr, p, x, y)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.rectangle(x, y, p.get_width(), p.get_height())
    cr.fill()


class Pop(Gtk.Window):
    """A window without a frame that never takes the focus. draw_all(cr) paints it and fills self.spots: [(x, y, w, h, tip, what a click does)]"""

    def __init__(self, fam):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.fam, self.spots, self.down = fam, [], None
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_app_paintable(True)
        self.set_type_hint(Gdk.WindowTypeHint.TOOLTIP)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.set_has_tooltip(True)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_press)
        self.connect("button-release-event", self.on_release)
        self.connect("query-tooltip", self.on_tip)

    def colour(self, name):
        ok, c = self.get_style_context().lookup_color({"face": "theme_bg_color", "text": "theme_fg_color", "sel": "theme_selected_bg_color",
                                                       "seltext": "theme_selected_fg_color", "window": "theme_base_color"}[name])
        return (c.red, c.green, c.blue) if ok else {"face": (212 / 255, 208 / 255, 200 / 255), "sel": (10 / 255, 36 / 255, 106 / 255),
                                                    "seltext": (1, 1, 1), "window": (1, 1, 1)}.get(name, (0, 0, 0))

    def box(self, cr, x, y, w, h, col):
        cr.set_source_rgb(*(self.colour(col) if isinstance(col, str) else col))
        cr.rectangle(x, y, w, h)
        cr.fill()

    def edge(self, cr, x, y, w, h, *rings):
        """rings from outside in: (top left colour, bottom right colour)"""
        for a, b in rings:
            self.box(cr, x, y, w, 1, a); self.box(cr, x, y, 1, h, a)
            self.box(cr, x, y + h - 1, w, 1, b); self.box(cr, x + w - 1, y, 1, h, b)
            x, y, w, h = x + 1, y + 1, w - 2, h - 2

    def raised(self, cr, x, y, w, h):
        self.edge(cr, x, y, w, h, ("face", DK), (HI, SH))

    def button(self, cr, x, y, w, h):
        self.edge(cr, x, y, w, h, (HI, DK), ("face", SH))

    def layout(self, s, size=9, face=None):
        lay = self.create_pango_layout(s)
        lay.set_font_description(Pango.FontDescription("%s %s" % (face or FONT.get(self.fam, "Tahoma"), size)))
        return lay

    def width(self, s, size=9, face=None):
        return self.layout(s, size, face).get_pixel_size()[0]

    def text(self, cr, s, x, y, h, col="text", size=9, face=None):
        """S from x, in the middle of the row y .. y + h; returns its width"""
        lay = self.layout(s, size, face)
        w, lh = lay.get_pixel_size()
        for dx, c in ((1, HI), (0, SH)) if col == "grey" else ((0, col),):
            cr.set_source_rgb(*(self.colour(c) if isinstance(c, str) else c))
            cr.move_to(x + dx, y + (h - lh) // 2 + dx)
            PangoCairo.show_layout(cr, lay)
        return w

    def spot(self, x, y, w, h, tip, act):
        self.spots.append((x, y, w, h, tip, act))

    def at(self, x, y):
        for s in self.spots:
            if s[0] <= x < s[0] + s[2] and s[1] <= y < s[1] + s[3]:
                return s
        return None

    def on_draw(self, _w, cr):
        self.spots = []
        w, h = self.get_size()
        self.box(cr, 0, 0, w, h, "face")
        self.draw_all(cr, w, h)
        return True

    def on_press(self, _w, ev):
        if ev.type == Gdk.EventType.BUTTON_PRESS:
            s = self.at(ev.x, ev.y)
            self.down = s if ev.button == 1 and s and s[5] else None
            if ev.button == 1 and self.down is None:
                self.grabbed(ev)
            elif ev.button == 3:
                self.context(ev)
        return True

    def on_release(self, _w, ev):
        s, self.down = self.down, None
        if s and s[0] <= ev.x < s[0] + s[2] and s[1] <= ev.y < s[1] + s[3]:
            s[5](ev)
        return True

    def on_tip(self, _w, x, y, _key, tip):
        s = self.at(x, y)
        if not s or not s[4]:
            return False
        tip.set_text(s[4])
        r = Gdk.Rectangle(); r.x, r.y, r.width, r.height = s[:4]
        tip.set_tip_area(r)
        return True

    def grabbed(self, ev):
        pass

    def context(self, ev):
        pass

    def place(self, x, y, w, h, above=None):
        """At x, y with this size, wholly on its monitor; ABOVE: the top of the line of text, when there is no room below it"""
        g = Gdk.Display.get_default().get_monitor_at_point(int(x), int(y)).get_workarea()
        if y + h > g.y + g.height and above is not None:
            y = above - h
        x = max(g.x, min(x, g.x + g.width - w))
        y = max(g.y, min(y, g.y + g.height - h))
        self.set_size_request(w, h)
        self.resize(w, h)
        self.move(int(x), int(y))
        if not self.get_visible():
            self.show()
        elif self.get_window():
            self.get_window().raise_()
        self.queue_draw()


HI, SH, DK, BLACK = (1, 1, 1), (.5, .5, .5), (.25, .25, .25), (0, 0, 0)


# ------------------------------------------------------------------ the bar with the state
class Status(Pop):
    """The IME's own bar. ITEMS: what stands in it, from ime.py: [(picture, width of its place, tip, action or None)]"""

    def __init__(self, fam, look, moved, menu):
        super().__init__(fam)
        self.look, self.items, self.moved, self.menu, self.drag = look, [], moved, menu, None
        self.connect("motion-notify-event", self.on_motion)

    def size(self):
        if self.look == "jp":
            return 171, 28
        if self.look == "ko":
            return 6 + 22 * len(self.items), 28
        if self.look in ("py", "tw"):
            return 16 + 19 * len(self.items), 24
        return 6 + sum(i[1] for i in self.items), 26 if self.look == "wpy" else 30

    def draw_all(self, cr, w, h):
        if self.look == "jp":
            self.raised(cr, 0, 0, w, h)
            put(cr, "jp-196", 4, 4)
            for x in (3, 7):
                self.edge(cr, x, 11, 3, 13, (HI, SH))
            x = 15
            for name, width, tip, act in self.items:
                if name == "caps":                              # the two lamps: only CAPS is known here
                    on = Gdk.Keymap.get_default().get_caps_lock_state()
                    if on:
                        self.edge(cr, x, 4, 21, 10, (SH, HI))
                    put(cr, "jp-128", x + 1, 5)
                    put(cr, "jp-130", x + 1, 16)
                    self.spot(x, 3, 21, 10, "CAPS Lock", None)
                    self.spot(x, 14, 21, 10, "KANA Lock", None)
                else:
                    put(cr, name, x, 5)
                    self.spot(x - 1, 4, 20, 20, tip, act)
                    if act is None:
                        self.veil(cr, x, 5, 18, 18)
                x += width
            return
        if self.look in ("py", "tw"):
            self.raised(cr, 0, 0, w, h)
            for x in (3, 6):
                self.edge(cr, x, 3, 3, h - 6, (HI, SH))
            x, y, step = 13, 4, 19
        else:
            self.edge(cr, 0, 0, w, h, (BLACK, BLACK)) if self.look == "wpy" else self.raised(cr, 0, 0, w, h)
            x, y, step = 3, 3, 0
        for name, width, tip, act in self.items:
            if name.startswith("="):                            # a button with letters: the IME's name
                self.button(cr, x, y, width, 20)
                self.text(cr, name[1:], x + (width - self.width(name[1:])) // 2, y, 20)
            elif self.look == "ko":
                self.edge(cr, x, y, 22, 22, (SH, HI))
                put(cr, name, x + 1, y + 1)
            else:
                put(cr, name, x, y)
            if act is None and not name.startswith("="):
                self.veil(cr, x, y, step or width, 20)
            self.spot(x, y, step or width, 22 if self.look == "ko" else 20, tip, act)
            x += step or width

    def veil(self, cr, x, y, w, h):
        """Nothing behind this button here: greyed"""
        cr.set_source_rgba(*self.colour("face"), .6)
        cr.rectangle(x, y, w, h)
        cr.fill()

    def grabbed(self, ev):
        x, y = self.get_position()
        self.drag = (ev.x_root - x, ev.y_root - y)

    def on_motion(self, _w, ev):
        if self.drag and ev.state & Gdk.ModifierType.BUTTON1_MASK:
            self.move(int(ev.x_root - self.drag[0]), int(ev.y_root - self.drag[1]))
        else:
            self.drag = None

    def on_release(self, w, ev):
        if self.drag:
            self.drag = None
            self.moved(*self.get_position())
            return True
        return super().on_release(w, ev)

    def context(self, ev):
        self.menu(ev)


# ------------------------------------------------------------------ composition
class Comp(Pop):
    """What is typed and not yet turned into characters, for the IMEs that show it beside the text"""

    def __init__(self, fam, look):
        super().__init__(fam)
        self.look, self.s, self.caret = look, "", 0

    def show_at(self, s, caret, x, y, top):
        self.s, self.caret = s, caret
        w = self.width(s, 10) + 14
        if self.look == "wpy":
            self.place(x, y, max(116, w), 27, top)
        else:
            self.place(x, y, w, 21, top)

    def draw_all(self, cr, w, h):
        if self.look == "wpy":
            self.edge(cr, 0, 0, w, h, (BLACK, BLACK))
            self.edge(cr, 3, 3, w - 6, h - 6, (SH, HI))
            x = 6
        else:
            self.raised(cr, 0, 0, w, h)
            x = 5
        self.text(cr, self.s, x, 0, h, size=10)
        self.box(cr, x + self.width(self.s.encode()[:self.caret].decode("utf-8", "ignore") if self.caret >= 0 else self.s, 10), h // 2 - 7, 1, 14, "text")


# ------------------------------------------------------------------ candidates
class Cand(Pop):
    TITLE = {"newphonetic": "同音字詞候選", "newchangjie": "同碼字詞候選"}

    def __init__(self, fam, look, eng, pick, page, ends, close):
        super().__init__(fam)
        self.look, self.eng, self.pick, self.page, self.ends, self.close_it = look, eng, pick, page, ends, close
        self.rows, self.cur, self.prev, self.next, self.count = [], -1, False, False, ""
        self.add_events(Gdk.EventMask.SCROLL_MASK)
        self.connect("scroll-event", lambda _w, ev: self.page(-1 if ev.direction == Gdk.ScrollDirection.UP else 1)
                     if ev.direction in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.DOWN) else None)

    def show_at(self, rows, cur, prev, nxt, count, x, y, top):
        self.rows, self.cur, self.prev, self.next, self.count = rows[:10], cur, prev, nxt, count
        wide = max([self.width(r, 12 if self.look == "jp" else 9) for r in self.rows] or [0])
        if self.look == "jp":
            size = 24 + max(65, wide + 8) + 21, 203
        elif self.look == "ko":
            size = 320 + sum(self.more(i) for i in range(9)), 30
        elif self.look == "py":
            size = 28 + sum(self.width("%d.%s" % (i + 1, r), 12) + 8 for i, r in enumerate(self.rows)), 25
        elif self.look == "tw":
            size = max(130, 60 + wide + 14), 202 if self.eng == "newphonetic" else 178
        else:
            size = max(176, wide + 40), 32 + 16 * 10
        self.place(x, y, *size, top)

    def draw_all(self, cr, w, h):
        getattr(self, "draw_" + self.look)(cr, w, h)

    def cell(self, i, x, y, w, h):
        self.spot(x, y, w, h, None, lambda ev, n=i: self.pick(n))

    def draw_jp(self, cr, w, h):
        self.edge(cr, 0, 0, w, h, ("face", BLACK), (HI, SH))
        self.edge(cr, 21, 2, 2, 172, (SH, HI))
        lw = w - 24 - 21
        for i in range(9):
            y, there = 2 + 19 * i, i < len(self.rows)
            self.text(cr, str(i + 1), 8, y, 19, "text" if there else "grey", 10)
            if there:
                sel = i == self.cur
                if sel:
                    self.box(cr, 24, y, lw, 19, "sel")
                self.text(cr, self.rows[i], 26, y, 19, "seltext" if sel else "text", 12)
                self.cell(i, 3, y, lw + 21, 19)
        x = w - 19
        self.box(cr, x, 3, 16, 171, tuple((1 + c) / 2 for c in self.colour("face")))
        for y, d, on in ((3, -1, self.prev or self.cur > 0), (158, 1, self.next or self.cur < len(self.rows) - 1)):
            self.box(cr, x, y, 16, 16, "face")
            self.button(cr, x, y, 16, 16)
            for dx, col in ((1, HI), (0, SH)) if not on else ((0, BLACK),):
                for n in range(4):
                    self.box(cr, x + 7 - n + dx, y + (6 + n if d < 0 else 9 - n) + dx, 1 + 2 * n, 1, col)
            self.spot(x, y, 16, 16, None, (lambda ev, d=d: self.page(d)) if on else None)
        self.edge(cr, 4, 175, w - 8, 2, (SH, HI))
        for x, n, tip in ((5, "jp-166", "Displays menu"), (26, "jp-167", "Arranges the candidate list by categories")):
            put(cr, n, x, 180)
            cr.set_source_rgba(*self.colour("face"), .6); cr.rectangle(x, 180, 18, 18); cr.fill()
            self.spot(x, 180, 18, 18, tip, None)
        self.text(cr, self.count, w - 8 - self.width(self.count, 9), 182, 16)

    def draw_ko(self, cr, w, h):
        def part(x0, n, to):                                    # a piece of the original's picture, 320 x 30
            cr.save()
            cr.rectangle(to, 0, n, 30); cr.clip()
            put(cr, "kr-114", to - x0, 0)
            cr.restore()
        part(0, 30, 0)
        x = 30
        for i in range(9):
            more = self.more(i)
            for n in range(0, more, 4):                         # wider for a word: its middle again and again
                part(48 + 29 * i, min(4, more - n), x + 18 + n)
            part(30 + 29 * i, 18, x)
            part(48 + 29 * i, 11, x + 18 + more)
            if i < len(self.rows):
                if i == self.cur:
                    self.box(cr, x + 12, 6, 15 + more, 18, "sel")
                self.text(cr, self.rows[i], x + 13, 4, 22, "seltext" if i == self.cur else BLACK, 10)
                self.cell(i, x, 4, 28 + more, 22)
            x += 29 + more
        part(291, 29, x)
        for x, d, on, n in ((15, -1, self.prev, "kr-120"), (x + 2, 1, self.next, "kr-119")):
            if on:
                put(cr, n, x + 3, 8)
            self.spot(x, 4, 13, 22, None, (lambda ev, d=d: self.page(d)) if on else None)

    def more(self, i):
        """Korean: how much wider than the original's one-character cell the word I needs its cell"""
        return max(0, self.width(self.rows[i], 10) - 14) if i < len(self.rows) else 0

    def draw_py(self, cr, w, h):
        self.raised(cr, 0, 0, w, h)
        x = 5
        for i, r in enumerate(self.rows):
            n = self.text(cr, "%d." % (i + 1), x, 2, 21, size=12)
            tw = self.width(r, 12)
            if i == self.cur:
                self.box(cr, x + n - 1, 3, tw + 2, 19, "sel")
            self.text(cr, r, x + n, 2, 21, "seltext" if i == self.cur else "text", 12)
            self.cell(i, x, 3, n + tw, 19)
            x += n + tw + 8
        self.button(cr, w - 19, 5, 15, 15)
        name = "py-272" if self.next or not self.prev else "py-264"
        put(cr, name, w - 20, 5)
        self.spot(w - 19, 5, 15, 15, None, (lambda ev: self.page(1 if self.next else -1)) if self.next or self.prev else None)

    def draw_tw(self, cr, w, h):
        self.raised(cr, 0, 0, w, h)
        self.box(cr, 4, 4, w - 8, 18, "sel")
        self.text(cr, self.TITLE.get(self.eng, ""), 7, 4, 18, "seltext")
        self.box(cr, w - 21, 6, 16, 14, "face")
        self.button(cr, w - 21, 6, 16, 14)
        put(cr, "tw-536", w - 19, 7)
        self.spot(w - 21, 6, 16, 14, None, lambda ev: self.close_it())
        for y, n, on, act in ((24, "tw-520", self.prev, lambda ev: self.page(-1)), (45, "tw-528", self.next, lambda ev: self.page(1)),
                              (66, "tw-512", self.prev, lambda ev: self.ends(-1)), (97, "tw-544", False, None)):
            self.edge(cr, 4, y, 20, 20, (HI, SH))
            put(cr, n, 5, y + 1)
            if not on:
                cr.set_source_rgba(*self.colour("face"), .6); cr.rectangle(5, y + 1, 18, 18); cr.fill()
            self.spot(4, y, 20, 20, None, act if on else None)
        lh = 150
        self.box(cr, 26, 24, w - 30, lh, "window")
        self.edge(cr, 26, 24, w - 30, lh, (SH, HI))
        for i, r in enumerate(self.rows[:9]):
            y = 28 + 16 * i
            sel = i == self.cur
            if sel:
                self.box(cr, 36, y, 24 + self.width(r) + 7, 16, "sel")
            self.text(cr, str(i + 1), 41, y, 16, "seltext" if sel else "text")
            self.text(cr, r, 60, y, 16, "seltext" if sel else "text")
            self.cell(i, 28, y, w - 34, 16)
        if self.eng == "newphonetic":                           # similar sounds: the engine has no such list
            self.text(cr, "相近音", 6, 178, 20, "grey")
            self.edge(cr, 48, 178, w - 54, 20, (SH, HI))
            self.box(cr, w - 24, 180, 16, 16, "face")
            self.button(cr, w - 24, 180, 16, 16)
            for n in range(4):
                self.box(cr, w - 17 - n, 190 - n, 1 + 2 * n, 1, SH)

    def draw_wpy(self, cr, w, h):
        self.edge(cr, 0, 0, w, h, (BLACK, BLACK))
        old = self.eng not in ("phonetic", "changjie", "quick", "array")
        if old:
            put(cr, "wpy-CANDSEL", 4, 4); put(cr, "wpy-CANDINF1", 22, 4)
            arrows = ((55, "CANDH", self.prev, lambda ev: self.ends(-1)), (42, "CANDU", self.prev, lambda ev: self.page(-1)),
                      (29, "CANDD", self.next, lambda ev: self.page(1)), (16, "CANDE", self.next, lambda ev: self.ends(1)))
        else:
            put(cr, "ph-290", 4, 4)
            arrows = ((56, "306", self.prev, lambda ev: self.ends(-1)), (38, "304", self.prev, lambda ev: self.page(-1)),
                      (20, "308", self.next, lambda ev: self.page(1)))
        for x, n, on, act in arrows:
            name = "wpy-" + n + ("" if on else "P") if old else "ph-%d" % (int(n) + (0 if on else 1))
            put(cr, name, w - x - (3 if old else 0), 6 if old else 4)
            self.spot(w - x - 3, 4, 16, 16, None, act if on else None)
        self.edge(cr, 3, 23, w - 6, h - 26, (SH, HI))
        for i, r in enumerate(self.rows):
            y = 27 + 16 * i
            n = self.text(cr, "%d:" % ((i + 1) % 10), 5, y, 16)
            self.text(cr, r, 7 + n, y, 16, "sel" if i == self.cur and i else "text")
            self.cell(i, 4, y, w - 8, 16)
