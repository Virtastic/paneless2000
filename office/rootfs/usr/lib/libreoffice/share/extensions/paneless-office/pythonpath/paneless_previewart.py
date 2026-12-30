# The toolbar of Word 2000's Print Preview: one row that is painted here (buttons, the zoom box, the small arrow at the end) and the two lists that
# drop from it.  Pictures are drawn by ourselves, letter by letter below; the printer and the arrow with the question mark are those of the other
# toolbars.  Colours come from the scheme in use, so High Contrast needs nothing of its own.
import functools
import io
import sys
import zipfile

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
import cairo
from gi.repository import Gdk, Gtk, Pango, PangoCairo

ZIPS = "/usr/share/libreoffice/share/config/images_office2000%s.zip"
INK = {"k": "ButtonText", "w": 0xFFFFFF, "g": 0x808080, "s": 0xC0C0C0, "t": 0x008080, "c": 0x00FFFF, "b": 0x000080}
ART = {
    "magnifier": ("...kkkkkkkk.....", "..kwwwwwwwkk....", ".kkwwwwwwwkwk...", "kwkwkkkkkwkkkk..", "kwkkwwwwwkkwwk..", "kwkwwccwwwkbwk..", "kwkwcwwwwwkwwk..", "kwkwcwwwwwkbwk..",
                 "kwkwwwwwcwkwwk..", "kwkkwwwcwkkbwk..", "kwwwkkkkkkkwwk..", "kwbbbbbwwkkkwk..", "kwwwwwwwwwkkkk..", "kwbbbbbbbwwkkkk.", "kwwwwwwwwwww.kkk", "kkkkkkkkkkkk..k."),
    "one": ("................", ".kkkkkkkkkkkkkk.", "ktgtgtgtgtgtgtgk", "kgtgkkkkkkkktgtk", "ktgtkwwwwwwkgtgk", "kgtgkwbbbwwktgtk", "ktgtkwwwwwwkgtgk", "kgtgkwbbbbwktgtk",
           "ktgtkwwwwwwkgtgk", "kgtgkwbbbbwktgtk", "ktgtkwwwwwwkgtgk", "kgtgkwwwwwwktgtk", "ktgtkkkkkkkkgtgk", "kgtgtgtgtgtgtgtk", ".kkkkkkkkkkkkkk.", "................"),
    "many": ("................", ".kkkkkkkkkkkkkk.", "ktgtgtgtgtgtgtgk", "kgkkkkkgtkkkkktk", "ktkwwwktgkwwwkgk", "kgkwwwkgtkwwwktk", "ktkwwwktgkwwwkgk", "kgkkkkkgtkkkkktk",
            "ktkkkkktgkkkkkgk", "kgkwwwkgtkwwwktk", "ktkwwwktgkwwwkgk", "kgkwwwkgtkwwwktk", "ktkkkkktgkkkkkgk", "kgtgtgtgtgtgtgtk", ".kkkkkkkkkkkkkk.", "................"),
    "ruler": ("................", "kkkkkkkkk.......", "kwwwwwwwk.......", "kwwkkkkkkkkkkkk.", "kwwkwwkwwwwkwwk.", "kwwkgwwwkwwwwwk.", "kwwkwgwwwwwkwwk.", "kwkkkkkkkkkkkkk.",
              "kwwk......k.....", "kkwk.....kgk....", "kwwk....kgggk...", "kkwk...kgggggk..", "kwwk...kkkkkkk..", "kkkk...ksssssk..", ".......kkkkkkk..", "................"),
    "shrink": ("............bb..", "kkkkkkk....b..b.", "kbbbbbkkk.....b.", "kwwwwwkwk...b.bb", "kbbbbbkbkkk..bb.", "kwwwwwkwkwk..b..", "kbbbbbkbkbk.....", "kwwwwkkkkkkk....",
               "kbbbbkwwwwwkkk..", "kwwwwkbbbbwkwk..", "kbbbbkwwwwwkbk..", "kkkkkkbbbbwkwk..", "..kwwkwwwwwkbk..", "..kkkkbbbbwkwk..", ".....kwwwwwkkk..", ".....kkkkkkk...."),
    "full": ("................", ".kkkkkkkkkkkkkk.", "ktttttttttttttgk", "ktkkkkkkkkkkkwtk", "ktkcwcwcwcwckwtk", "ktkwcgggggcwkwtk", "ktkcwcwcwcwckwtk", "ktkwcgggggcwkwtk",
             "ktkcwcwcwcwckwtk", "ktkwcgggggcwkwtk", "ktkcwcwcwcwckwtk", "ktkkkkkkkkkkkwtk", "ktwwwwwwwwwwwwtk", "kgttttttttttttgk", ".kkkkkkkkkkkkkk.", "................"),
    "page": ("kkkkkkkkkkkkkkk.", "kwwwwwwwwwwwwwk.", "kwwwkwwwkkkkkwk.", "kwwkkkwwwwwwwwk.", "kwkkwkkwkkkkkwk.", "kwkkkkkwwwwwwwk.", "kwkwwwkwkkkkkwk.", "kwwwwwwwwwwwwwk.",
             "kwkkkkkkkkkkkwk.", "kwwwwwwwwwwwwwk.", "kwkkkkkkkkkkkwk.", "kwwwwwwwwwwwwwk.", "kwkkkkkkkkkkkwk.", "kwwwwwwwwwwwwwk.", "kkkkkkkkkkkkkkk.", "................"),
}
GLASS = ("....kkkkk.......", "...kwwwwwk......", "..kwwwwwwwk.....", ".kwwwwkwwwwk....", ".kwwwwkwwwwk....", ".kwwkkkkkwwk....", ".kwwwwkwwwwk....", ".kwwwwkwwwwk....",
         "..kwwwwwwwk.....", "...kwwwwwkk.....", "....kkkkkkkk....", ".........kkkk...", "..........kkkk..", "...........kkkk.", "............kkk.", "................")
STOCK = {"print": "sc_print", "help": "sc_extendedhelp"}                  # from the pictures of the other toolbars
HIGH, WIDE, TALL, TOP = 31, 25, 24, 4                                     # the row; one button in it and its distance from the row's top
ZOOMS = ("500%", "200%", "150%", "100%", "75%", "50%", "25%", "Page Width", "Whole Page", "Two Pages")
LEAST = 20                                                                # Writer shows no page smaller than that


def log(*a):
    print("paneless preview:", *a, file=sys.stderr, flush=True)


def safe(f):
    """called by GTK or by Office: an error goes to the log, never back to them"""
    @functools.wraps(f)
    def g(*a, **k):
        try:
            return f(*a, **k)
        except Exception as e:
            log(f.__name__, type(e).__name__, e)
            return False
    return g


def colors():
    try:
        import paneless_scheme
        return {k: int(v[1:], 16) for k, v in {**paneless_scheme.STANDARD, **paneless_scheme.colors()}.items()}
    except Exception:
        return {"ButtonFace": 0xD4D0C8, "ButtonShadow": 0x808080, "ButtonHilight": 0xFFFFFF, "ButtonText": 0, "GrayText": 0x808080, "ButtonDkShadow": 0x404040,
                "Window": 0xFFFFFF, "WindowText": 0, "Hilight": 0x0A246A, "HilightText": 0xFFFFFF, "ButtonLight": 0xD4D0C8, "WindowFrame": 0}


def light(c):
    return (c >> 16) * 3 + (c >> 8 & 255) * 6 + (c & 255) > 1280


def fill(g, x, y, w, h, c):
    g.set_source_rgb((c >> 16) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
    g.rectangle(x, y, w, h)
    g.fill()


def edge(g, x, y, w, h, a, b):
    """one line around: a at the left and the top, b at the right and the bottom"""
    fill(g, x, y, w - 1, 1, a)
    fill(g, x, y, 1, h - 1, a)
    fill(g, x, y + h - 1, w, 1, b)
    fill(g, x + w - 1, y, 1, h, b)


def draw_art(g, rows, x, y, c, ink=None):
    for j, row in enumerate(rows):
        i = 0
        while i < len(row):
            n = i + 1
            while n < len(row) and row[n] == row[i]:
                n += 1
            if row[i] != ".":
                p = INK[row[i]]
                fill(g, x + i, y + j, n - i, 1, ink if ink is not None else c[p] if isinstance(p, str) else p)
            i = n


_stock = {}


def stock(name, c):
    kind = "" if not light(c["ButtonText"]) else "white" if c["ButtonText"] != 0x00FF00 else "green"
    if (name, kind) not in _stock:
        with zipfile.ZipFile(ZIPS % kind) as z:
            _stock[name, kind] = cairo.ImageSurface.create_from_png(io.BytesIO(z.read("cmd/%s.png" % STOCK[name])))
    return _stock[name, kind]


def picture(g, name, x, y, c, on=True):
    """a picture of 16 x 16; greyed as Office does it: its dark parts, light and one pixel lower, then in grey"""
    if name in STOCK:
        s = stock(name, c)
        if on:
            g.set_source_surface(s, x, y)
            g.get_source().set_filter(cairo.FILTER_NEAREST)
            g.paint()
        else:
            for d, k in ((1, "ButtonHilight"), (0, "ButtonShadow")):
                v = c[k]
                g.set_source_rgb((v >> 16) / 255, (v >> 8 & 255) / 255, (v & 255) / 255)
                p = cairo.SurfacePattern(s)
                p.set_filter(cairo.FILTER_NEAREST)
                p.set_matrix(cairo.Matrix(x0=-x - d, y0=-y - d))
                g.mask(p)
        return
    rows = ART[name]
    if on:
        draw_art(g, rows, x, y, c)
    else:
        dark = tuple("".join(p if p in "kbt" else "." for p in r) for r in rows)
        draw_art(g, dark, x + 1, y + 1, c, c["ButtonHilight"])
        draw_art(g, dark, x, y, c, c["ButtonShadow"])


def words(widget, g, text, x, y, c, under=None):
    l = widget.create_pango_layout(text)
    if under is not None:
        a = Pango.AttrList()
        u = Pango.attr_underline_new(Pango.Underline.LOW)
        u.start_index, u.end_index = under, under + 1
        a.insert(u)
        l.set_attributes(a)
    w, h = l.get_pixel_size()
    g.set_source_rgb((c >> 16) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
    g.move_to(x, y - h // 2)
    PangoCairo.show_layout(g, l)
    return w


def cursor(plus=True):
    """the pointer over a page while the Magnifier is on: a glass with + or -"""
    d = Gdk.Display.get_default()
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 16, 16)
    g = cairo.Context(s)
    rows = GLASS if plus else tuple("".join("w" if r in (3, 4, 6, 7) and i == 6 else p for i, p in enumerate(row)) for r, row in enumerate(GLASS))
    draw_art(g, rows, 0, 0, {"ButtonText": 0})
    k = d.get_monitor(0).get_scale_factor()
    big = cairo.ImageSurface(cairo.FORMAT_ARGB32, 16 * k, 16 * k)
    g = cairo.Context(big)
    g.scale(k, k)
    g.set_source_surface(s, 0, 0)
    g.get_source().set_filter(cairo.FILTER_NEAREST)
    g.paint()
    big.flush()
    big.set_device_scale(k, k)
    return Gdk.Cursor.new_from_surface(d, big, 6, 6)


class Popup:
    """a window that drops from the toolbar and goes with a click elsewhere or Esc"""
    def __init__(self, owner, x, w, h, gone):
        self.gone, self.size = gone, (w, h)
        self.win = Gtk.Window(type=Gtk.WindowType.POPUP)
        self.win.set_type_hint(Gdk.WindowTypeHint.COMBO)
        self.win.set_transient_for(owner.get_toplevel())
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(w, h)
        self.win.add(self.area)
        self.win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.area.connect("draw", lambda _w, g: self.draw(g) and False)
        self.win.connect("motion-notify-event", self.moved)
        self.win.connect("button-press-event", self.pressed)
        self.win.connect("button-release-event", self.released)
        self.win.connect("key-press-event", self.key)
        self.win.connect("grab-broken-event", lambda *_: self.close())
        _, ox, oy = owner.get_window().get_origin()
        a = owner.get_allocation()
        if not owner.get_has_window():
            ox, oy = ox + a.x, oy + a.y
        self.at = ox + x, oy + TOP + TALL
        self.win.move(*self.at)
        self.win.show_all()
        self.fresh = Gtk.get_current_event_time()
        Gdk.Display.get_default().get_default_seat().grab(self.win.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None)
        self.win.grab_add()

    def where(self, ev):
        return int(ev.x_root - self.at[0]), int(ev.y_root - self.at[1])

    @safe
    def moved(self, _w, ev):
        self.over(*self.where(ev), bool(ev.state & Gdk.ModifierType.BUTTON1_MASK))
        self.area.queue_draw()
        return True

    @safe
    def pressed(self, _w, ev):
        x, y = self.where(ev)
        if not (0 <= x < self.size[0] and 0 <= y < self.size[1]):
            self.close()
        return True

    @safe
    def released(self, _w, ev):
        x, y = self.where(ev)
        if 0 <= x < self.size[0] and 0 <= y < self.size[1]:
            v = self.value()
            self.close()
            if v is not None:
                self.take(v)
        elif ev.time - self.fresh > 400 and y > 0:                 # drawn with the button held and let go outside
            self.close()
        return True

    @safe
    def key(self, _w, ev):
        name = Gdk.keyval_name(ev.keyval)
        if name == "Escape":
            self.close()
        elif name in ("Return", "KP_Enter", "space"):
            v = self.value()
            self.close()
            if v is not None:
                self.take(v)
        else:
            self.arrow(name)
            self.area.queue_draw()
        return True

    def close(self):
        if self.win is None:
            return
        w, self.win = self.win, None
        w.grab_remove()
        Gdk.Display.get_default().get_default_seat().ungrab()
        w.destroy()
        self.gone()


class List(Popup):
    """the list of the zoom box"""
    ROW = 13

    def __init__(self, owner, x, w, gone, now, take):
        self.at_row, self.take = ZOOMS.index(now) if now in ZOOMS else None, take
        super().__init__(owner, x, max(w, 74), len(ZOOMS) * self.ROW + 2, gone)

    def over(self, x, y, _down):
        if 0 <= x < self.size[0] and 1 <= y < self.size[1] - 1:
            self.at_row = (y - 1) // self.ROW

    def arrow(self, name):
        n = -1 if self.at_row is None else self.at_row
        self.at_row = max(0, min(len(ZOOMS) - 1, {"Down": n + 1, "Up": n - 1, "Home": 0, "End": len(ZOOMS) - 1}.get(name, n)))

    def value(self):
        return None if self.at_row is None else ZOOMS[self.at_row]

    @safe
    def draw(self, g):
        c, (w, h) = colors(), self.size
        fill(g, 0, 0, w, h, c["WindowFrame"])
        fill(g, 1, 1, w - 2, h - 2, c["Window"])
        for i, t in enumerate(ZOOMS):
            y = 1 + i * self.ROW
            if i == self.at_row:
                fill(g, 1, y, w - 2, self.ROW, c["Hilight"])
            words(self.area, g, t, 4, y + self.ROW // 2, c["HilightText" if i == self.at_row else "WindowText"])


class Pages(Popup):
    """Multiple Pages: rows by columns, drawn with the mouse; it grows while the button is held, as far as the pages can still be shown"""
    CELL, EDGE, FOOT = 26, 4, 20

    def __init__(self, owner, x, gone, most, take):
        self.most, self.take, self.pick = most, take, (0, 0)
        self.grid = [min(2, most[0]), min(3, most[1])]
        super().__init__(owner, x, *self.measure(), gone)

    def measure(self):
        return self.grid[1] * self.CELL + 2 * self.EDGE, self.grid[0] * self.CELL + self.EDGE + self.FOOT

    def over(self, x, y, down):
        c, r = (x - self.EDGE) // self.CELL + 1, (y - self.EDGE) // self.CELL + 1
        if x < 0 or y < 0 or not down and (x >= self.size[0] or y >= self.size[1]):
            self.pick = 0, 0
            return
        if down:
            self.grid = [max(self.grid[0], min(r, self.most[0])), max(self.grid[1], min(c, self.most[1]))]
            self.grow()
        self.pick = max(1, min(r, self.grid[0])), max(1, min(c, self.grid[1]))

    def grow(self):
        if self.measure() != self.size:
            self.size = self.measure()
            self.area.set_size_request(*self.size)
            self.win.resize(*self.size)

    def arrow(self, name):
        r, c = self.pick
        r, c = {"Down": (r + 1, c), "Up": (r - 1, c), "Right": (r, c + 1), "Left": (r, c - 1)}.get(name, (r, c))
        self.pick = max(1, min(r, self.most[0])), max(1, min(c, self.most[1]))
        self.grid = [max(self.grid[0], self.pick[0]), max(self.grid[1], self.pick[1])]
        self.grow()

    def value(self):
        return self.pick if self.pick[0] else None

    @safe
    def draw(self, g):
        c, (w, h) = colors(), self.size
        fill(g, 0, 0, w, h, c["ButtonFace"])
        edge(g, 0, 0, w, h, c["ButtonLight"], c["ButtonDkShadow"])
        edge(g, 1, 1, w - 2, h - 2, c["ButtonHilight"], c["ButtonShadow"])
        for r in range(self.grid[0]):
            for k in range(self.grid[1]):
                x, y = self.EDGE + k * self.CELL, self.EDGE + r * self.CELL
                if r < self.pick[0] and k < self.pick[1]:
                    fill(g, x + 1, y + 1, self.CELL - 2, self.CELL - 2, c["Hilight"])
                edge(g, x + 1, y + 1, self.CELL - 2, self.CELL - 2, c["ButtonShadow"], c["ButtonShadow"])
                draw_art(g, ART["page"], x + 5, y + 5, {"ButtonText": 0})
        t = "%d x %d Pages" % self.pick if self.pick[0] else "Cancel"
        tw = self.area.create_pango_layout(t).get_pixel_size()[0]
        words(self.area, g, t, (w - tw) // 2, h - self.FOOT // 2 - 1, c["ButtonText"])


class Note(Popup):
    """what a button does: the note that What's This shows"""
    WIDE = 250

    def __init__(self, owner, x, gone, text):
        self.text = owner.create_pango_layout(text)
        self.text.set_width(self.WIDE * Pango.SCALE)
        w, h = self.text.get_pixel_size()
        super().__init__(owner, x, w + 14, h + 12, gone)

    def over(self, *_):
        pass

    def value(self):
        return None

    def arrow(self, _name):
        self.close()

    @safe
    def draw(self, g):
        c, (w, h) = colors(), self.size
        fill(g, 0, 0, w, h, c["WindowFrame"])
        fill(g, 1, 1, w - 2, h - 2, c.get("InfoWindow", 0xFFFFE1))
        a = c.get("InfoText", 0)
        g.set_source_rgb((a >> 16) / 255, (a >> 8 & 255) / 255, (a & 255) / 255)
        g.move_to(7, 6)
        PangoCairo.show_layout(g, self.text)


class Row(Gtk.EventBox):
    """items: (name, tip), "|" or ("close", tip); do(name) for a click, state(name) -> (possible, pressed)"""
    ITEMS = (("print", "Print"), "|", ("magnifier", "Magnifier"), ("one", "One Page"), ("many", "Multiple Pages"), "|", ("zoom", "Zoom"), "|", ("ruler", "View Ruler"),
             ("shrink", "Shrink to Fit"), "|", ("full", "Full Screen"), "|", ("close", "Close Preview"), "|", ("help", "Context Sensitive Help"))

    def __init__(self, do, state, hidden=()):
        super().__init__()
        self.do, self.state, self.hidden, self.hot, self.down, self.open, self.last = do, state, set(hidden), None, None, None, None
        self.asking = False
        self.set_name("paneless-preview")
        self.set_visible_window(True)
        self.set_app_paintable(True)
        self.set_size_request(-1, HIGH)
        self.set_has_tooltip(True)
        self.entry = Gtk.Entry()
        self.entry.set_has_frame(False)
        self.entry.set_width_chars(5)
        self.entry.set_max_length(10)
        self.css = Gtk.CssProvider()
        self.entry.get_style_context().add_provider(self.css, 900)
        self.fixed = Gtk.Fixed()
        self.fixed.put(self.entry, 0, 0)
        self.add(self.fixed)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("draw", self.paint)
        self.connect("motion-notify-event", self.moved)
        self.connect("leave-notify-event", self.left)
        self.connect("button-press-event", self.pressed)
        self.connect("button-release-event", self.released)
        self.connect("query-tooltip", self.tip)
        self.entry.connect("activate", lambda e: self.do("zoom", e.get_text()))
        self.entry.connect("key-press-event", self.typed)
        self.get_accessible().set_name("Print Preview")
        self.entry.get_accessible().set_name("Zoom")
        self.places = []
        self.arrange()

    def arrange(self):
        """[(name, tip, x, width)]"""
        x, out, last = 11, [], "|"
        for it in self.ITEMS:
            if it == "|":
                if last != "|":
                    out.append(("|", None, x, 8))
                    x += 8
            elif it[0] in self.hidden:
                continue
            else:
                w = {"zoom": 66, "close": 0}.get(it[0], WIDE) or self.create_pango_layout("Close").get_pixel_size()[0] + 14
                out.append((it[0], it[1], x, w))
                if it[0] == "zoom":
                    self.fixed.move(self.entry, x + 4, TOP + 4)
                    self.entry.set_size_request(w - 22, 14)
                x += w
            last = it
        out.append(("more", "More Buttons", x + 2, 13))
        self.places = out
        self.entry.set_visible("zoom" not in self.hidden)
        self.entry.set_no_show_all("zoom" in self.hidden)
        self.queue_draw()

    def tint(self, c):
        if self.last != c:
            self.last = c
            self.css.load_from_data(("entry { min-height: 14px; padding: 0; margin: 0; border: none; border-image: none; box-shadow: none; outline: none; background-image: none;"
                                     " background-color: #%06x; color: #%06x; }" % (c["Window"] or 0x010101, c["WindowText"])).encode())    # pure black is made white in style sheets while High Contrast Black is on

    @safe
    def paint(self, _w, g):
        c = colors()
        self.tint(c)
        wide = self.get_allocated_width()
        fill(g, 0, 0, wide, HIGH, c["ButtonFace"])
        for i in range(5):                                          # the grip, as LibreOffice draws it on the other toolbars
            y = 5 + i * 4
            fill(g, 4, y, 2, 2, c["ButtonHilight"])
            fill(g, 3, y - 1, 2, 2, c["ButtonShadow"])
        for name, _tip, x, w in self.places:
            if name == "|":
                fill(g, x + 3, TOP, 1, TALL, c["ButtonShadow"])
                fill(g, x + 4, TOP, 1, TALL, c["ButtonHilight"])
                continue
            on, pressed = self.state(name)
            if name == "zoom":
                self.box(g, x, w, c)
                continue
            down = self.down == name and self.hot == name or self.open == name
            if pressed and not down:
                fill(g, x, TOP, w, TALL, c["ButtonFace"])
                a = c["ButtonHilight"]
                g.set_source_rgb((a >> 16) / 255, (a >> 8 & 255) / 255, (a & 255) / 255)
                if self.hot != name and not light(c["ButtonText"]):                    # the light grain of a button that is switched on
                    for j in range(TALL):
                        for i in range(j % 2, w, 2):
                            g.rectangle(x + i, TOP + j, 1, 1)
                    g.fill()
            if on and (pressed or down):
                edge(g, x, TOP, w, TALL, c["ButtonShadow"], c["ButtonHilight"])
            elif on and self.hot == name and self.down is None:
                edge(g, x, TOP, w, TALL, c["ButtonHilight"], c["ButtonShadow"])
            k = 1 if on and (pressed or down) else 0
            if name == "close":
                words(self, g, "Close", x + 7 + k, TOP + TALL // 2 + k, c["ButtonText"], 0)
            elif name == "more":
                for i in range(3):
                    fill(g, x + 4 + i + k, TOP + TALL - 8 + i + k, 5 - 2 * i, 1, c["ButtonText"])
            else:
                picture(g, name, x + (w - 16) // 2 + k, TOP + 4 + k, c, on)
        return False

    def box(self, g, x, w, c):
        """the sunken field with its raised arrow button"""
        y, h, d = TOP + 1, 21, self.open == "zoom"
        fill(g, x + 1, y, w - 2, h, c["Window"])
        edge(g, x + 1, y, w - 2, h, c["ButtonShadow"], c["ButtonHilight"])
        edge(g, x + 2, y + 1, w - 4, h - 2, c["ButtonDkShadow"], c["ButtonLight"])
        b = x + w - 16
        fill(g, b, y + 2, 13, h - 4, c["ButtonFace"])
        if d:
            edge(g, b, y + 2, 13, h - 4, c["ButtonShadow"], c["ButtonShadow"])
        else:
            edge(g, b, y + 2, 13, h - 4, c["ButtonLight"], c["ButtonDkShadow"])
            edge(g, b + 1, y + 3, 11, h - 6, c["ButtonHilight"], c["ButtonShadow"])
        for i in range(3):
            fill(g, b + 4 + i + d, y + 9 + i + d, 5 - 2 * i, 1, c["ButtonText"])

    def ask(self, on):
        self.asking = on
        w = self.get_window()
        if w is not None:
            w.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "help") if on else None)

    def hit(self, x, y):
        return next((n for n, _t, a, w in self.places if n != "|" and a <= x < a + w and TOP <= y < TOP + TALL), None)

    def x_of(self, name):
        return next((x for n, _t, x, _w in self.places if n == name), 0)

    @safe
    def moved(self, _w, ev):
        h = self.hit(ev.x, ev.y) if ev.window == self.get_window() else None
        if h != self.hot:
            self.hot = h
            self.queue_draw()
        return True

    @safe
    def left(self, _w, _ev):
        if self.hot is not None:
            self.hot = None
            self.queue_draw()
        return False

    @safe
    def pressed(self, _w, ev):
        name = self.hit(ev.x, ev.y)
        if self.asking and ev.type == Gdk.EventType.BUTTON_PRESS:
            self.do("explain", name)
            return True
        if ev.button != 1 or ev.type != Gdk.EventType.BUTTON_PRESS or ev.window != self.get_window():
            return True
        if name is None or not self.state(name)[0]:
            return True
        self.hot = name
        if name in ("many", "more", "zoom"):
            self.do(name, None)
        else:
            self.down = name
        self.queue_draw()
        return True

    @safe
    def released(self, _w, ev):
        name, self.down = self.down, None
        self.queue_draw()
        if name is not None and self.hit(ev.x, ev.y) == name:
            self.do(name, None)
        return True

    @safe
    def tip(self, _w, x, y, _keys, tip):
        name = self.hit(x, y)
        t = next((t for n, t, *_ in self.places if n == name), None) if name else None
        if not t or self.open:
            return False
        tip.set_text(t)
        r = Gdk.Rectangle()
        r.x, r.y, r.width, r.height = self.x_of(name), TOP, WIDE, TALL
        tip.set_tip_area(r)
        return True

    @safe
    def typed(self, _w, ev):
        name = Gdk.keyval_name(ev.keyval)
        if name == "Escape":
            self.do("back", None)
            return True
        if name in ("Down", "Up"):
            self.do("zoom", None)
            return True
        return False
