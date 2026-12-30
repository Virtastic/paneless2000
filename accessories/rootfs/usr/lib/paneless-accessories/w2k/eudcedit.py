"""Private Character Editor - a replica of Windows 2000's eudcedit.exe in GTK3.

Menus, dialogs, texts, tools and pointers come from eudcedit.exe. The characters are real: they are stored as a TrueType font in the user's
font folder (EUDC.TTE, codes E000 to F8FF, 64 by 64 dots), which every program then takes them from; Character Map lists it as
"All Fonts (Private Characters)". A character can also be linked to one font only: then that font gets a file of its own and a fontconfig rule.
Fonts of old Windows versions and input method tables cannot be imported and no input method takes a link: greyed."""
import json
import math
import os
import struct
import subprocess
from xml.sax.saxutils import escape

import cairo
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402

from .common import (Gtk, Gdk, GLib, Pango, PangoCairo, MenuBuilder, about, app_window, help_topics, load_ini, message, save_ini,
                     FACE, WHITE, BLACK, SHADOW, HILIGHT, DKSHADOW, fill, edge, sunken, draw_text)
from .res import SHARE, blit, dialog, surface, w2kdlg
from . import filetools, pixfont
import paneless_a11y as a11y

APP, MOD, ICON = "Private Character Editor", "eudcedit", "paneless-eudcedit"
N, ASCENT, FIRST, LAST = 64, 52, 0xE000, 0xF8FF
FONTS = os.path.join(GLib.get_user_data_dir(), "fonts")
RULES = os.path.join(GLib.get_user_config_dir(), "fontconfig", "conf.d", "60-private-characters.conf")
PRIVATE = " (Private Characters)"
ALL = "All Fonts"
TOOLS = ["pencil", "brush", "line", "rect", "frect", "ellipse", "fellipse", "select", "freeform", "eraser"]
TIPS = [103, 32785, 104, 105, 106, 107, 108, 109, 32794, 32803]
PEN, RED, GREY = (0, 0, 0), (1, 0, 0), (.5, .5, .5)


def S(n, *a):
    s = w2kdlg().strings(MOD).get(n, "")
    return s % a if a else s


# ---------------------------------------------------------------- a character is N*N dots in a bytearray
def blank():
    return bytearray(N * N)


def rows_of(d):
    return [d[y * N:y * N + N] for y in range(N)]


def read_font(path):
    """{code: dots} of a file this program wrote. ValueError: any other font"""
    with open(path, "rb") as f:
        b = f.read(64 << 20)
    try:
        n = struct.unpack_from(">H", b, 4)[0]
        tab = {b[12 + 16 * i:16 + 16 * i]: struct.unpack_from(">II", b, 20 + 16 * i) for i in range(n)}
        t = {k: b[o:o + s] for k, (o, s) in tab.items()}
        em = struct.unpack_from(">H", t[b"head"], 18)[0]
        up = struct.unpack_from(">h", t[b"hhea"], 4)[0]
        unit = em // N
        if em % N or up != ASCENT * unit or struct.unpack_from(">h", t[b"head"], 50)[0] != 1:
            raise ValueError("another font")
        loca = struct.unpack(">%dI" % (len(t[b"loca"]) // 4), t[b"loca"])
        sub = t[b"cmap"][12:]
        k = struct.unpack_from(">H", sub, 6)[0] // 2
        ends = struct.unpack_from(">%dH" % k, sub, 14)
        starts = struct.unpack_from(">%dH" % k, sub, 16 + 2 * k)
        deltas = struct.unpack_from(">%dH" % k, sub, 16 + 4 * k)
        out = {}
        for a, z, d in zip(starts, ends, deltas):
            for c in range(a, z + 1):
                if FIRST <= c <= LAST:
                    g = (c + d) & 0xFFFF
                    out[c] = dots_of(t[b"glyf"][loca[g]:loca[g + 1]], unit)
        return out
    except (KeyError, IndexError, struct.error, ZeroDivisionError) as e:
        raise ValueError(str(e)) from e


def dots_of(g, unit):
    d = blank()
    if not g:
        return d
    n = struct.unpack_from(">h", g)[0]
    ends = struct.unpack_from(">%dH" % n, g, 10)
    m = ends[-1] + 1
    p = 12 + 2 * n
    if n < 1 or g[p - 2:p] != b"\0\0" or set(g[p:p + m]) != {1}:
        raise ValueError("another font")
    dx = struct.unpack_from(">%dh" % m, g, p + m)
    dy = struct.unpack_from(">%dh" % m, g, p + 3 * m)
    pts, x, y = [], 0, 0
    for a, b in zip(dx, dy):
        x, y = x + a, y + b
        if x % unit or y % unit:
            raise ValueError("another font")
        pts.append((x // unit, ASCENT - y // unit))
    first = 0
    for e in ends:
        c = pts[first:e + 1]
        first = e + 1
        for (x0, y0), (x1, y1) in zip(c, c[1:] + c[:1]):
            if x0 != x1 and y0 != y1 or not (0 <= x0 <= N and 0 <= y0 <= N):
                raise ValueError("another font")
            if x0 == x1:                              # every dot to the right of an upright edge changes sides
                for yy in range(min(y0, y1), max(y0, y1)):
                    for xx in range(x0, N):
                        d[yy * N + xx] ^= 1
    return d


def char_dots(font, ch):
    """a character of any font as dots, as high as the cell"""
    s = cairo.ImageSurface(cairo.FORMAT_A8, N, N)
    cr = cairo.Context(s)
    o = cairo.FontOptions()
    o.set_antialias(cairo.ANTIALIAS_NONE)
    o.set_hint_style(cairo.HINT_STYLE_NONE)
    lay = PangoCairo.create_layout(cr)
    PangoCairo.context_set_font_options(lay.get_context(), o)
    PangoCairo.context_set_resolution(lay.get_context(), 96)
    fd = Pango.FontDescription.from_string(font)
    fd.set_absolute_size(N * Pango.SCALE)
    lay.set_font_description(fd)
    lay.set_text(ch, -1)
    h = lay.get_extents()[1].height / Pango.SCALE
    fd.set_absolute_size(N * N / h * Pango.SCALE)
    lay.set_font_description(fd)
    cr.move_to(max(0, (N - lay.get_extents()[1].width / Pango.SCALE) // 2), ASCENT - lay.get_baseline() / Pango.SCALE)
    PangoCairo.show_layout(cr, lay)
    s.flush()
    b, st = s.get_data(), s.get_stride()
    d = blank()
    for y in range(N):
        for x in range(N):
            d[y * N + x] = b[y * st + x] > 127
    return d


def small(d, size, color=(0, 0, 0)):
    """the dots as a picture of size x size device dots"""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, N, N)
    b, st = s.get_data(), s.get_stride()
    for y in range(N):
        for x in range(N):
            if d[y * N + x]:
                b[y * st + 4 * x + 3] = 255
    s.mark_dirty()
    return s


# ---------------------------------------------------------------- the fonts on the disk
class Links:
    """which file belongs to which font: {"": "EUDC.TTE", "Arial": "ARIAL.TTE"}"""

    def __init__(self, ini):
        self.ini = ini
        try:
            m = json.loads(ini["eudcedit"].get("links", "{}"))
            self.map = {str(k): os.path.basename(str(v)) for k, v in m.items() if str(v).upper().endswith(".TTE")}
        except (ValueError, AttributeError):
            self.map = {}
        self.map[""] = "EUDC.TTE"
        self.font = ini["eudcedit"].get("font", "")
        if self.font not in self.map:
            self.font = ""
        self.chars = {}

    @property
    def file(self):
        return self.map[self.font]

    @property
    def shown(self):
        return self.font or ALL

    def load(self):
        p = os.path.join(FONTS, self.file)
        self.chars = read_font(p) if os.path.exists(p) else {}

    def store(self):
        """write the font (or take it away with its last character) and tell the font system"""
        os.makedirs(FONTS, exist_ok=True)
        p = os.path.join(FONTS, self.file)
        ink = {c: d for c, d in self.chars.items() if any(d)}
        if ink:
            filetools.write_file(p, pixfont.build(self.shown + PRIVATE, {c: (N, rows_of(d)) for c, d in ink.items()}, N, ASCENT))
        elif os.path.exists(p):
            os.remove(p)
        self.rules()

    def rules(self):
        """the private characters come right after the font itself, first its own, then those for all fonts: without a rule another font with
        something at the same code (OpenSymbol has) would be asked first"""
        there = {f for f in self.map if os.path.exists(os.path.join(FONTS, self.map[f]))}
        fams = sorted({f.get_name() for f in PangoCairo.FontMap.new().list_families() if PRIVATE not in f.get_name()} | there - {""}) if there else []
        x = ""
        for f in fams:
            own = [f] * (f in there) + [ALL] * ("" in there)
            if own:
                x += '  <match target="pattern">\n    <test name="family"><string>%s</string></test>\n    <edit name="family" mode="append" binding="same">%s</edit>\n' \
                     "  </match>\n" % (escape(f), "".join("<string>%s</string>" % escape(o + PRIVATE) for o in own))
        if x:
            os.makedirs(os.path.dirname(RULES), exist_ok=True)
            filetools.write_file(RULES, ('<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">\n<!-- Written by Private '
                                         "Character Editor -->\n<fontconfig>\n%s</fontconfig>\n" % x).encode())
        elif os.path.exists(RULES):
            os.remove(RULES)
        s = self.ini["eudcedit"]
        s["links"], s["font"] = json.dumps(self.map), self.font
        save_ini(MOD, self.ini)
        try:
            subprocess.Popen(["fc-cache", FONTS], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass


def families(widget):
    return sorted({f.get_name() for f in widget.get_pango_context().list_families() if not f.get_name().startswith("PANELESS ") and PRIVATE not in f.get_name()}, key=str.lower)


# ---------------------------------------------------------------- the table of characters in Select Code and Reference
class Table(Gtk.Box):
    COLS, HEAD, LEFT = 16, 17, 42

    def __init__(self, ctrl, first, last, paint, picked, twice):
        super().__init__()
        _x, _y, w, h = ctrl.px()
        self.first, self.last, self.paint, self.picked, self.twice, self.code = first, last, paint, picked, twice, first
        self.cw = (w - 17 - self.LEFT - 4) // self.COLS
        self.ch = self.cw + 1
        self.rows = (h - self.HEAD - 4) // self.ch
        self.da = Gtk.DrawingArea()
        self.da.set_size_request(w - 16, h)
        self.da.set_can_focus(True)
        a11y.live(self.da, lambda: ('canvas', 'Code %04X' % self.code, ''))
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.SCROLL_MASK)
        self.adj = Gtk.Adjustment(value=0, lower=0, upper=(last - first) // 16 + 1, step_increment=1, page_increment=self.rows, page_size=self.rows)
        self.adj.connect("value-changed", lambda *_: self.da.queue_draw())
        self.da.connect("draw", self.draw)
        self.da.connect("button-press-event", self.press)
        self.da.connect("key-press-event", self.key)
        self.da.connect("scroll-event", self.wheel)
        for s in ("focus-in-event", "focus-out-event"):
            self.da.connect(s, lambda *_: self.da.queue_draw())
        self.pack_start(self.da, True, True, 0)
        self.bar = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.adj)
        self.bar.set_size_request(16, h)
        self.pack_start(self.bar, False, False, 0)

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        sunken(cr, 0, 0, W, H)
        fill(cr, 2, 2, W - 4, self.HEAD, FACE)
        fill(cr, 2, 2, self.LEFT, H - 4, FACE)
        for c in range(self.COLS):
            draw_text(cr, w, "%X" % c, 2 + self.LEFT + c * self.cw, 4, align="center", w=self.cw)
        top = int(self.adj.get_value())
        for r in range(self.rows):
            base = self.first + 16 * (top + r)
            if base > self.last:
                break
            y = 2 + self.HEAD + r * self.ch
            draw_text(cr, w, "%04X" % base, 2, y + 6, align="center", w=self.LEFT)
            for c in range(self.COLS):
                x = 2 + self.LEFT + c * self.cw
                fill(cr, x, y, self.cw, 1, SHADOW)
                fill(cr, x, y, 1, self.ch, SHADOW)
                if base + c > self.last:
                    continue
                self.paint(cr, w, base + c, x + 1, y + 1, self.cw - 1, self.ch - 1)
                if base + c == self.code:
                    cr.set_source_rgb(*((0, 0, .5) if w.has_focus() else GREY))
                    cr.set_line_width(2)
                    cr.rectangle(x + 2, y + 2, self.cw - 3, self.ch - 3)
                    cr.stroke()
        return False

    def go(self, code, tell=True):
        self.code = min(max(code, self.first), self.last)
        r = (self.code - self.first) // 16
        top = int(self.adj.get_value())
        self.adj.set_value(min(max(top, r - self.rows + 1), r))
        self.da.queue_draw()
        if tell:
            self.picked(self.code)

    def press(self, w, ev):
        w.grab_focus()
        c, r = int(ev.x - 2 - self.LEFT) // self.cw, int(ev.y - 2 - self.HEAD) // self.ch
        if 0 <= c < 16 and 0 <= r < self.rows and ev.button == 1:
            self.go(self.first + 16 * (int(self.adj.get_value()) + r) + c)
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                self.twice()
        return True

    def key(self, _w, ev):
        k = Gdk.keyval_name(ev.keyval)
        step = {"Left": -1, "Right": 1, "Up": -16, "Down": 16, "Page_Up": -16 * self.rows, "Page_Down": 16 * self.rows,
                "Home": self.first - self.code, "End": self.last - self.code}.get(k)
        if step is None or not self.first <= self.code + step <= self.last and abs(step) <= 16:
            return step is not None
        self.go(self.code + step)
        return True

    def wheel(self, _w, ev):
        d = {Gdk.ScrollDirection.UP: -3, Gdk.ScrollDirection.DOWN: 3}.get(ev.direction, 0)
        self.adj.set_value(self.adj.get_value() + d)
        return True


def shape_box(get):
    """the "Shape" picture of the dialogs"""
    def make(_c):
        da = Gtk.DrawingArea()
        a11y.control(da, 'image', 'Preview')

        def draw(w, cr):
            W, H = w.get_allocated_width(), w.get_allocated_height()
            sunken(cr, 0, 0, W, H)
            z = max(1, min(W, H) - 6) / N
            d = get()
            if d is not None:
                cr.translate((W - z * N) // 2, (H - z * N) // 2)
                cr.scale(z, z)
                cr.set_source_surface(small(d, N))
                cr.paint()
            return False
        da.connect("draw", draw)
        return da
    return make


# ---------------------------------------------------------------- the drawing
class Canvas(Gtk.DrawingArea):
    def __init__(self, own=None):
        super().__init__()
        self.app, self.dots = own, blank()
        self.sel = self.lift = self.drag = self.ghost = None
        self.connect("draw", self.draw)
        a11y.control(self, 'canvas', 'Picture')
        if own:
            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
            self.connect("button-press-event", self.press)
            self.connect("motion-notify-event", self.motion)
            self.connect("button-release-event", self.release)

    def geo(self):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        z = max(1, min(W - 4, H - 4) // N)
        return z, (W - z * N) // 2, (H - z * N) // 2

    def draw(self, w, cr):
        z, x0, y0 = self.geo()
        fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), FACE)
        sunken(cr, x0 - 2, y0 - 2, z * N + 4, z * N + 4)
        d = self.ghost or self.dots
        cr.set_source_rgb(*((.75, .75, .75) if self.app and self.app.outline else BLACK))
        for y in range(N):
            x = 0
            row = d[y * N:y * N + N]
            while x < N:
                if row[x]:
                    e = x
                    while e < N and row[e]:
                        e += 1
                    cr.rectangle(x0 + x * z, y0 + y * z, (e - x) * z, z)
                    x = e
                x += 1
        cr.fill()
        if self.app and self.app.grid and z > 2:
            cr.set_source_rgb(*GREY)
            for i in range(1, N):
                cr.rectangle(x0 + i * z, y0, 1, z * N)
                cr.rectangle(x0, y0 + i * z, z * N, 1)
            cr.fill()
        if self.app and self.app.outline:
            cr.set_source_rgb(*RED)
            cr.set_line_width(1)
            for c in pixfont.outlines(rows_of(d)):
                cr.move_to(*((v * z + o + .5) for v, o in zip(c[0], (x0, y0))))
                for p in c[1:]:
                    cr.line_to(p[0] * z + x0 + .5, p[1] * z + y0 + .5)
                cr.close_path()
            cr.stroke()
        if self.sel:
            cr.set_line_width(1)
            pts = [(x * z + x0 + .5, y * z + y0 + .5) for x, y in self.path()]
            for color, off in (((1, 1, 1), 0), ((0, 0, 0), 3)):
                cr.set_source_rgb(*color)
                cr.set_dash([3, 3], off)
                cr.move_to(*pts[0])
                for p in pts[1:]:
                    cr.line_to(*p)
                cr.close_path()
                cr.stroke()
            cr.set_dash([])
        return False

    def path(self):
        k, v = self.sel
        if k == "free":
            return v
        x, y, w, h = v
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]

    def mask(self):
        """the dots inside the selection"""
        k, v = self.sel
        if k == "rect":
            x, y, w, h = v
            return {(a, b) for b in range(y, y + h) for a in range(x, x + w) if 0 <= a < N and 0 <= b < N}
        out = set()
        for b in range(N):
            xs = []
            for (xa, ya), (xb, yb) in zip(v, v[1:] + v[:1]):
                if (ya <= b + .5) != (yb <= b + .5):
                    xs.append(xa + (b + .5 - ya) * (xb - xa) / (yb - ya))
            xs.sort()
            for l, r in zip(xs[::2], xs[1::2]):
                out |= {(a, b) for a in range(max(0, math.ceil(l - .5)), min(N, math.ceil(r - .5)))}
        return out

    # ---- shapes
    @staticmethod
    def line(a, b):
        (x0, y0), (x1, y1) = a, b
        n = max(abs(x1 - x0), abs(y1 - y0)) or 1
        return {(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n)) for i in range(n + 1)}

    @staticmethod
    def box(a, b, full):
        x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if full or x in (x0, x1) or y in (y0, y1)}

    @staticmethod
    def round(a, b, full):
        x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0 + 1) / 2, (y1 - y0 + 1) / 2
        ins = {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1}
        return ins if full else {(x, y) for x, y in ins if not {(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)} <= ins}

    def put(self, pts, ink, to=None):
        d = self.dots if to is None else to
        for x, y in pts:
            if 0 <= x < N and 0 <= y < N:
                d[y * N + x] = ink

    def at(self, ev):
        z, x0, y0 = self.geo()
        return math.floor((ev.x - x0) / z), math.floor((ev.y - y0) / z)

    def press(self, _w, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS or ev.button not in (1, 3) or self.drag:
            return True
        p, t, ink = self.at(ev), self.app.tool, ev.button == 1
        if t in ("select", "freeform"):
            if self.sel and p in self.mask():                       # take it along
                self.app.keep()
                if self.lift is None:
                    m = self.mask()
                    self.lift = {q for q in m if self.dots[q[1] * N + q[0]]}
                    self.put(m, 0)
                    self.under = bytearray(self.dots)
                self.drag = ("move", p, self.sel, self.lift)
            else:
                self.drop_sel()
                q = (min(max(p[0], 0), N), min(max(p[1], 0), N))
                self.drag = (t, q, [q])
        else:
            self.drop_sel()
            self.app.keep()
            self.drag = (t, p, ink)
            self.stroke(p, p)
        self.queue_draw()
        return True

    def stroke(self, a, b):
        t, _p, ink = self.drag
        if t in ("pencil", "brush", "eraser"):
            pts = self.line(a, b)
            if t != "pencil":
                pts = {(x + i, y + j) for x, y in pts for i in (0, 1) for j in (0, 1)}
            self.put(pts, 0 if t == "eraser" else ink)
            self.drag = (t, b, ink)
        else:
            f = {"line": lambda: self.line(a, b), "rect": lambda: self.box(a, b, False), "frect": lambda: self.box(a, b, True),
                 "ellipse": lambda: self.round(a, b, False), "fellipse": lambda: self.round(a, b, True)}[t]
            self.ghost = bytearray(self.dots)
            self.put(f(), ink, self.ghost)

    def motion(self, _w, ev):
        self.app.pointer(self)
        if not self.drag:
            return True
        p = self.at(ev)
        t = self.drag[0]
        if t == "move":
            dx, dy = p[0] - self.drag[1][0], p[1] - self.drag[1][1]
            k, v = self.drag[2]
            self.sel = (k, [(x + dx, y + dy) for x, y in v] if k == "free" else (v[0] + dx, v[1] + dy, v[2], v[3]))
            self.lift = {(x + dx, y + dy) for x, y in self.drag[3]}
            self.dots = bytearray(self.under)
            self.put(self.lift, 1)
        elif t == "select":
            (xa, ya), (xb, yb) = self.drag[1], (min(max(p[0] + 1, 0), N), min(max(p[1] + 1, 0), N))
            w, h = abs(xb - xa), abs(yb - ya)
            self.sel = ("rect", (min(xa, xb), min(ya, yb), w, h)) if w and h else None
        elif t == "freeform":
            z, x0, y0 = self.geo()
            q = (min(max(round((ev.x - x0) / z), 0), N), min(max(round((ev.y - y0) / z), 0), N))
            if q != self.drag[2][-1]:
                self.drag[2].append(q)
            self.sel = ("free", list(self.drag[2]))
        else:
            self.stroke(self.drag[1], p)
        self.queue_draw()
        return True

    def release(self, _w, _ev):
        if self.drag and self.ghost:
            self.dots, self.ghost = self.ghost, None
        if self.drag and self.drag[0] == "freeform" and self.sel and (len(self.sel[1]) < 3 or not self.mask()):
            self.sel = None
        self.drag = None
        self.queue_draw()
        return True

    def drop_sel(self):
        self.sel = self.lift = None
        self.queue_draw()


class Reference(Gtk.Box):
    """the second window with a character to look at: caption, close box, picture"""

    def __init__(self, title, canvas, close=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.canvas, self.title, self.close, self.down = canvas, title, close, False
        cap = Gtk.DrawingArea()
        a11y.live(cap, lambda: ('label', self.title, ''))
        cap.set_size_request(-1, 20)
        cap.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        cap.connect("draw", self.draw)
        cap.connect("button-press-event", self.press)
        cap.connect("button-release-event", self.release)
        self.pack_start(cap, False, False, 0)
        self.pack_start(canvas, True, True, 0)

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), 20
        fill(cr, 0, 0, W, H, FACE)
        draw_text(cr, w, self.title, 0, 3, align="center", w=W)
        if self.close:
            blit(cr, surface("eudcedit/bmp%d.png" % (139 if self.down else 138)), W - 20, 3)
        return False

    def press(self, w, ev):
        self.down = bool(self.close) and ev.x >= w.get_allocated_width() - 20
        w.queue_draw()
        return True

    def release(self, w, ev):
        go, self.down = self.down and ev.x >= w.get_allocated_width() - 20, False
        w.queue_draw()
        if go:
            self.close()
        return True


# ---------------------------------------------------------------- the program
class Editor:
    def __init__(self):
        self.win = app_window(APP, ICON, True)
        self.ini = load_ini(MOD)
        if not self.ini.has_section("eudcedit"):
            self.ini["eudcedit"] = {}
        s = self.ini["eudcedit"]
        self.links = Links(self.ini)
        self.code, self.tool, self.old, self.clip, self.saved = None, "pencil", None, None, blank()
        self.grid, self.outline = s.get("grid", "1") == "1", False
        self.reference = ("Arial", "A")
        self.mb = MenuBuilder(self.win)
        tool = lambda n: ("radio", "tool", ["_Pencil", "_Brush", "Straight _Line", "Hollow _Rectangle", "_Filled Rectangle", "Hollow _Ellipse", "F_illed Ellipse",  # noqa: E731
                                            "Rectangular _Selection", "Freef_orm Selection", "Er_aser"][n], None, lambda: self.pick(TOOLS[n]), n == 0)
        bar = self.mb.build([
            ("_File", [("_Font Links...", None, self.font_links), ("_Import Bitmap Font...", None, None), ("I_mport IME Table...", None, None), "-",
                       ("E_xit", None, self.quit)]),
            ("_Edit", [("_Undo", "<Control>z", self.undo), "-", ("Cu_t", "<Control>x", self.cut), ("C_opy", "<Control>c", self.copy),
                       ("_Paste", "<Control>v", self.paste), ("_Delete", "Delete", self.delete), ("Cop_y Character...", None, self.copy_char), "-",
                       ("_Select Code...", "<Control>o", self.select_code), ("Sa_ve Character", "<Control>s", self.save), ("Save Character _As...", None, self.save_as),
                       ("IME _Link...", None, None)]),
            ("_View", [("check", "_Guidebar", None, lambda on: self.show_bar("guide", on), s.get("guide", "1") == "1"),
                       ("check", "_Toolbar", None, lambda on: self.show_bar("tools", on), s.get("tools", "1") == "1"),
                       ("check", "G_rid", "<Control>g", self.set_grid, self.grid), "-", ("_Next Code", "<Control>n", lambda: self.step(1)),
                       ("_Prev Code", "<Control>p", lambda: self.step(-1)), "-", ("check", "_Show Outline", None, self.set_outline, False)]),
            ("_Tools", [("sub", "_Item", [tool(n) for n in range(10)]), ("_Flip/Rotate...", None, self.flip)]),
            ("_Window", [("_Reference...", None, self.open_reference), ("_Close Reference", None, self.close_reference)]),
            ("_Help", [("_Help Topics", "F1", lambda: help_topics(self.win, MOD)), "-", ("_About", None, lambda: about(self.win, APP, ICON))])])
        self.canvas = Canvas(self)
        self.refbox = None
        self.pictures = {}
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(bar, False, False, 0)
        self.guide = Gtk.DrawingArea()
        a11y.text(self.guide, lambda: " ".join(t for t in (S(61295), S(61297), S(61246), "%04X" % self.code if self.code is not None else "", S(61241), self.links.shown,
                                                           S(61242), self.links.file) if t))
        self.guide.set_size_request(-1, 28)
        self.guide.connect("draw", self.draw_guide)
        box.pack_start(self.guide, False, False, 0)
        row = Gtk.Box()
        self.toolbox = self.make_tools()
        row.pack_start(self.toolbox, False, False, 0)
        self.panes = Gtk.Box(homogeneous=True)
        self.panes.pack_start(Reference(S(61239), self.canvas), True, True, 0)
        row.pack_start(self.panes, True, True, 0)
        box.pack_start(row, True, True, 0)
        self.win.add(box)
        filetools.restore_place(self.win, s, 640, 480)
        self.win.connect("delete-event", lambda *_: not self.may_quit())
        self.win.connect("destroy", lambda *_: Gtk.main_quit())
        self.win.show_all()
        for k, w in (("guide", self.guide), ("tools", self.toolbox)):
            w.set_visible(s.get(k, "1") == "1")
        self.update()
        GLib.idle_add(self.begin)

    def begin(self):
        self.load()
        self.select_code()
        return False

    def load(self):
        try:
            self.links.load()
        except (OSError, ValueError):
            message(self.win, APP, S(61231), "warning")
            self.links.font, self.links.chars = "", {}
            try:
                self.links.load()
            except (OSError, ValueError):                    # EUDC.TTE itself is something else: it is left alone until something is saved
                pass

    # ---- what is shown
    def update(self):
        it, on = self.mb.items, self.code is not None
        for n in ("Cut", "Copy", "Delete"):
            it[n].set_sensitive(on and bool(self.canvas.sel))
        for n in ("Copy Character...", "Save Character", "Save Character As...", "Next Code", "Prev Code", "Flip/Rotate...", "Reference..."):
            it[n].set_sensitive(on)
        it["Paste"].set_sensitive(on and self.clip is not None)
        it["Undo"].set_sensitive(self.old is not None)
        it["Close Reference"].set_sensitive(self.refbox is not None)
        self.win.set_title("%s" % APP)
        self.guide.queue_draw()
        self.canvas.queue_draw()

    def draw_guide(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        fill(cr, 0, 0, W, 1, SHADOW)
        fill(cr, 0, 1, W, 1, HILIGHT)
        x = 6
        for label, text, n in ((S(61295), S(61297), 62), (S(61246), "%04X" % self.code if self.code is not None else "", 42),
                               (S(61241), self.links.shown, 130), (S(61242), self.links.file, 90)):
            x += draw_text(cr, w, label, x, 8)[0] + 5
            edge(cr, x, 4, n, 20, SHADOW, HILIGHT)
            cr.save()
            cr.rectangle(x + 1, 5, n - 2, 18)
            cr.clip()
            draw_text(cr, w, text, x + 4, 8)
            cr.restore()
            x += n + 12
        return False

    def make_tools(self):
        g = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        g.set_margin_start(3)
        g.set_margin_end(3)
        g.set_margin_top(3)
        self.buttons = {}
        for i, n in enumerate(TOOLS):
            da = Gtk.DrawingArea()
            da.set_size_request(24, 22)
            da.set_halign(Gtk.Align.CENTER)
            da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            da.connect("draw", self.draw_tool, i)
            da.connect("button-press-event", lambda _w, _e, i=i: (self.radio(i), True)[1])
            da.set_tooltip_text(S(TIPS[i]).partition("\n")[2].strip() or S(TIPS[i]).partition("\\n")[2])
            a11y.live(da, lambda i=i, da=da: ('radio button', da.get_tooltip_text() or '', 'pc' + ('C' if TOOLS[i] == self.tool else '')), lambda i=i: self.radio(i))
            self.buttons[n] = da
            g.pack_start(da, False, False, 0)
        return g

    def draw_tool(self, _w, cr, i):
        on = TOOLS[i] == self.tool
        if on:
            fill(cr, 0, 0, 24, 22, FACE)
            for y in range(22):
                for x in range(y % 2, 24, 2):
                    cr.rectangle(x, y, 1, 1)
            cr.set_source_rgb(*WHITE)
            cr.fill()
            edge(cr, 0, 0, 24, 22, DKSHADOW, HILIGHT)
        else:
            fill(cr, 0, 0, 24, 22, FACE)
            edge(cr, 0, 0, 24, 22, HILIGHT, DKSHADOW)
        blit(cr, surface("eudcedit/bmp2.png"), 4 + on, 3 + on, 16 * i, 0, 16, 15)
        return False

    def radio(self, i):
        self.mb.items[["Pencil", "Brush", "Straight Line", "Hollow Rectangle", "Filled Rectangle", "Hollow Ellipse", "Filled Ellipse", "Rectangular Selection",
                       "Freeform Selection", "Eraser"][i]].set_active(True)

    def pick(self, n):
        self.tool = n
        if hasattr(self, "buttons"):
            for b in self.buttons.values():
                b.queue_draw()
            if n not in ("select", "freeform"):
                self.canvas.drop_sel()
            self.pointer(self.canvas, True)
            self.update()

    def pointer(self, w, new=False):
        """the program's own pointer for the tool"""
        win = w.get_window()
        n = {"pencil": 109, "brush": 113, "eraser": 161, "select": 0, "freeform": 0}.get(self.tool, 114)
        if win is None or not new and getattr(self, "shown_cursor", None) == n:
            return
        self.shown_cursor = n
        if n not in self.pictures:
            c = None
            try:
                with open(os.path.join(SHARE, "eudcedit/cursors.json"), encoding="utf-8") as f:
                    hx, hy = json.load(f)[str(n)]
                k = w.get_scale_factor()
                pb = GdkPixbuf.Pixbuf.new_from_file(os.path.join(SHARE, "eudcedit/cur%d.png" % n)).scale_simple(32 * k, 32 * k, GdkPixbuf.InterpType.NEAREST)
                c = Gdk.Cursor.new_from_surface(w.get_display(), Gdk.cairo_surface_create_from_pixbuf(pb, k, None), hx, hy)
            except (OSError, ValueError, KeyError, GLib.Error):
                pass
            self.pictures[n] = c or Gdk.Cursor.new_from_name(w.get_display(), "crosshair")
        win.set_cursor(self.pictures[n])

    def show_bar(self, k, on):
        if hasattr(self, "guide"):
            {"guide": self.guide, "tools": self.toolbox}[k].set_visible(on)
            self.ini["eudcedit"][k] = "%d" % on

    def set_grid(self, on):
        self.grid = on
        self.ini["eudcedit"]["grid"] = "%d" % on
        self.canvas.queue_draw()

    def set_outline(self, on):
        self.outline = on
        self.canvas.queue_draw()

    # ---- editing
    def keep(self):
        self.old = bytearray(self.canvas.dots)
        GLib.idle_add(lambda: (self.update(), False)[1])

    def undo(self):
        if self.old is not None:
            self.canvas.dots, self.old = self.old, bytearray(self.canvas.dots)
            self.canvas.drop_sel()
            self.update()

    def copy(self):
        c = self.canvas
        if c.sel:
            m = c.mask()
            self.clip = {q for q in m if c.dots[q[1] * N + q[0]]}
            self.shape = c.sel
        self.update()

    def cut(self):
        self.copy()
        self.delete()

    def delete(self):
        c = self.canvas
        if c.sel:
            self.keep()
            c.put(c.mask(), 0)
            c.drop_sel()
        self.update()

    def paste(self):
        c = self.canvas
        if self.clip is None or self.code is None:
            return
        self.keep()
        if self.tool not in ("select", "freeform"):
            self.radio(7)
        c.under, c.lift, c.sel = bytearray(c.dots), set(self.clip), self.shape
        c.put(c.lift, 1)
        self.update()

    def flip(self):
        def pic(n):
            return lambda _c: Gtk.Image.new_from_surface(surface("eudcedit/icon%d.png" % n))
        d = dialog(self.win, MOD, 132, title=S(61275), custom={226: pic(130), 227: pic(131), 228: pic(127), 229: pic(128), 230: pic(129), 231: pic(162)})
        d.page.check(173, True)
        d.show_all()
        r = d.run()
        how = next(k for k in (173, 174, 175, 176, 177) if d.page.check(k))
        d.destroy()
        if r != Gtk.ResponseType.OK:
            return
        self.keep()
        c, sel = self.canvas, self.canvas.sel
        x, y, w, h = (sel[1] if sel and sel[0] == "rect" else (0, 0, N, N))
        src = {(a, b) for a in range(w) for b in range(h) if c.dots[(y + b) * N + x + a]}
        m = {173: lambda a, b: (w - 1 - a, b), 174: lambda a, b: (a, h - 1 - b), 175: lambda a, b: (h - 1 - b, a), 176: lambda a, b: (w - 1 - a, h - 1 - b),
             177: lambda a, b: (b, w - 1 - a)}[how]
        c.put({(x + a, y + b) for a in range(w) for b in range(h)}, 0)
        c.put({(x + a, y + b) for a, b in (m(*q) for q in src)}, 1)
        if sel and how in (175, 177):
            c.sel = ("rect", (x, y, min(h, N - x), min(w, N - y)))
        c.lift = None
        self.update()

    # ---- codes
    def changed(self):
        return self.code is not None and self.canvas.dots != self.saved

    def may_leave(self):
        """asks for a drawing that is not saved"""
        if not self.changed():
            return True
        r = message(self.win, APP, S(61234), "warning", ("Yes", "No", "Cancel"))
        return r == "No" or r == "Yes" and self.save()

    def open_code(self, code):
        self.code = code
        self.saved = bytearray(self.links.chars.get(code) or blank())
        self.canvas.dots, self.old = bytearray(self.saved), None
        self.canvas.drop_sel()
        self.update()

    def step(self, d):
        if self.code is not None and self.may_leave():
            self.open_code(FIRST + (self.code + d - FIRST) % (LAST - FIRST + 1))

    def save(self, code=None):
        code = self.code if code is None else code
        if code is None:
            return False
        was = self.links.chars.get(code)
        self.links.chars[code] = bytearray(self.canvas.dots)
        try:
            self.links.store()
        except OSError:
            if was is None:
                del self.links.chars[code]
            else:
                self.links.chars[code] = was
            message(self.win, APP, S(61233), "error")
            return False
        self.code, self.saved = code, bytearray(self.canvas.dots)
        self.update()
        return True

    def code_box(self, title, start):
        """Select Code and Save Character As -> the code, or None"""
        d = None
        cache = {}

        def paint(cr, _w, c, x, y, w, h):
            dots = self.links.chars.get(c)
            if dots and any(dots):
                if c not in cache:
                    cache[c] = small(dots, N)
                z = min(w, h) - 2
                cr.save()
                cr.translate(x + (w - z) // 2, y + (h - z) // 2)
                cr.scale(z / N, z / N)
                cr.set_source_surface(cache[c])
                cr.get_source().set_filter(cairo.FILTER_GOOD)
                cr.paint()
                cr.restore()

        def picked(c):
            if d is not None:
                d.page.text(123, "%04X" % c)
                d.page.w[125].queue_draw()

        def etched(_c):
            return w2kdlg().Etched("frame")
        tab = []

        def table(ctrl):
            tab.append(Table(ctrl, FIRST, LAST, paint, picked, lambda: d.response(Gtk.ResponseType.OK)))
            return tab[0]
        d = dialog(self.win, MOD, 107, title=title, custom={122: table, 125: shape_box(lambda: self.links.chars.get(tab[0].code)), 215: etched, 219: etched, 220: etched})
        for cid in (225, 123, 142, 143, 133, 137):                     # the texts lie on the frames, which the template lists after them
            o = d.page.outer[cid]
            r = o._w2k_rect
            d.page.remove(o)
            d.page.put(o, r[0], r[1])
        d.page.text(137, self.links.shown)
        d.page.text(143, self.links.file)
        d.page.text(237, "")
        tab[0].go(start)
        tab[0].da.grab_focus()
        d.show_all()
        r = d.run()
        code = tab[0].code
        d.destroy()
        return code if r == Gtk.ResponseType.OK else None

    def select_code(self):
        if not self.may_leave():
            return
        c = self.code_box(S(61216), self.code or FIRST)
        if c is not None:
            self.open_code(c)

    def save_as(self):
        c = self.code_box(S(61217), self.code or FIRST)
        if c is not None:
            self.save(c)

    # ---- a character of another font
    def char_box(self, title, private):
        """Copy Character and Reference -> (font, dots, text for the caption), or None"""
        st = {"font": self.reference[0], "code": ord(self.reference[1])}
        d, tab = None, []

        def dots(c):
            if st["font"] == ALL + PRIVATE:
                return self.links.chars.get(c)
            return char_dots(st["font"], chr(c)) if 0x20 < c < 0xD800 or 0xE000 <= c < 0xFFFE else None

        def paint(cr, w, c, x, y, cw, ch):
            if not (0x20 < c < 0xD800 or 0xE000 <= c < 0xFFFE):
                return
            lay = w.create_pango_layout(chr(c))
            lay.set_font_description(Pango.FontDescription.from_string("%s 12" % st["font"]))
            a = lay.get_pixel_extents()[1]
            cr.set_source_rgb(*BLACK)
            cr.save()
            cr.rectangle(x, y, cw, ch)
            cr.clip()
            cr.move_to(x + (cw - a.width) // 2, y + (ch - a.height) // 2)
            PangoCairo.show_layout(cr, lay)
            cr.restore()

        def picked(c):
            st["code"] = c
            if d is not None and not st.get("typing"):
                d.page.text(109, "%04X" % c)
            if d is not None:
                d.page.w[110].queue_draw()

        def table(ctrl):
            tab.append(Table(ctrl, 0x20, 0xFFFF, paint, picked, lambda: d.response(Gtk.ResponseType.OK)))
            return tab[0]

        def field(_c):
            e = Gtk.Entry(max_length=4, width_chars=1)
            e.set_alignment(.5)
            return e
        d = dialog(self.win, MOD, 105, title=title, custom={116: table, 109: field, 110: shape_box(lambda: dots(st["code"])), 218: lambda _c: w2kdlg().Etched("frame")})
        for cid in (111, 115):
            o = d.page.outer[cid]
            r = o._w2k_rect
            d.page.remove(o)
            d.page.put(o, r[0], r[1])
        d.page.text(111, st["font"])

        def typed(e):
            t = e.get_text()
            if len(t) == 4 and all(ch in "0123456789abcdefABCDEF" for ch in t) and int(t, 16) >= 0x20:
                st["typing"] = True
                tab[0].go(int(t, 16))
                st["typing"] = False
        d.page.w[109].connect("changed", typed)

        def other():
            f = self.font_box(d, st["font"])
            if f:
                st["font"] = f
                d.page.text(111, f)
                tab[0].da.queue_draw()
                d.page.w[110].queue_draw()
        d.page.click(106, other)
        tab[0].go(st["code"])
        tab[0].da.grab_focus()
        d.show_all()
        got = None
        while d.run() == Gtk.ResponseType.OK:
            t = d.page.text(109)
            if len(t) == 4 and int(t, 16) == st["code"] if all(ch in "0123456789abcdefABCDEF" for ch in t) and t else False:
                self.reference = (st["font"], chr(st["code"]))
                got = dots(st["code"]) or blank()
                break
            message(d, APP, S(61223), "warning")
        d.destroy()
        return got

    def font_box(self, parent, font):
        d = dialog(parent, MOD, 1543)
        p = d.page
        fams = families(d)
        p.combo(1136, fams, font if font in fams else None)
        names = {"Regular": "", "Italic": " Italic", "Bold": " Bold", "Bold Italic": " Bold Italic"}
        p.combo(1137, list(names), "Regular")
        sample = p.w.get(1092)
        if sample is None:                                         # the template keeps it hidden and paints there
            sample = Gtk.Label(label="AaBbYyZz")
            r = [w2kdlg().mx(9), w2kdlg().my(77), w2kdlg().mx(158), w2kdlg().my(42)]
            sample.set_size_request(r[2], r[3])
            sample._w2k_rect = tuple(r)
            p.put(sample, r[0], r[1])

        def show(*_):
            f = p.text(1136)
            if f in fams:
                at = Pango.AttrList()
                at.insert(Pango.attr_font_desc_new(Pango.FontDescription.from_string("%s%s 18" % (f, names.get(p.text(1137), "")))))
                sample.set_attributes(at)
        for c in (1136, 1137):
            p.w[c].connect("changed", show)
        show()
        d.show_all()
        out = None
        while d.run() == Gtk.ResponseType.OK:
            f = p.text(1136)
            if f in fams:
                out = f + names.get(p.text(1137), "")
                break
            message(d, APP, S(61236), "warning")
        d.destroy()
        return out

    def copy_char(self):
        got = self.char_box(S(61249), True)
        if got is not None:
            self.keep()
            self.canvas.dots = got
            self.canvas.drop_sel()
            self.update()

    def open_reference(self):
        got = self.char_box(S(61222), False)
        if got is None:
            return
        if self.refbox is None:
            c = Canvas()
            self.refbox = Reference(S(61240), c, self.close_reference)
            self.panes.pack_start(self.refbox, True, True, 0)
            self.refbox.show_all()
        self.refbox.canvas.dots = got
        self.refbox.canvas.queue_draw()
        self.update()

    def close_reference(self):
        if self.refbox is not None:
            self.refbox.destroy()
            self.refbox = None
            self.update()

    # ---- File > Font Links
    def font_links(self):
        if not self.may_leave():
            return
        d = dialog(self.win, MOD, 121)
        p = d.page
        tv, fams = p.w[144], families(d)
        store = tv.get_model()
        new = dict(self.links.map)

        def fill_list():
            store.clear()
            for f in fams:
                store.append([None, f + ("  (%s)" % new[f] if f in new else ""), f])

        def cur():
            m, i = tv.get_selection().get_selected()
            return m[i][2] if i else None

        def state(*_):
            one, f = p.check(223), cur()
            p.sensitive(144, one)
            p.sensitive(146, one and f is not None)
            p.sensitive(167, one and f in new)
        fill_list()

        def save_as():
            f = cur()
            os.makedirs(FONTS, exist_ok=True)
            a = filetools.file_dialog(d, True, [(S(61293).split("|")[0].strip(), ["*.tte"])], title="Save As", folder=FONTS,
                                      name=new.get(f, "".join(c for c in f if c.isalnum())[:8].upper() + ".TTE"), confirm=False)
            if not a:
                return
            n = os.path.basename(a.path)                              # the name counts: these files all lie in the font folder
            n = n if n.lower().endswith(".tte") else n + ".TTE"
            if n.lower() == "eudc.tte":
                return message(d, APP, S(61232), "warning")
            if not all(c.isalnum() or c in " ._-" for c in n) or n.lower() in [v.lower() for k, v in new.items() if k != f]:
                return message(d, APP, S(61229), "warning")
            new[f] = n
            row = fams.index(f)
            fill_list()
            tv.get_selection().select_path(row)
            state()

        def remove():
            f = cur()
            new.pop(f, None)
            row = fams.index(f)
            fill_list()
            tv.get_selection().select_path(row)
            state()
        p.click(146, save_as)
        p.click(167, remove)
        p.check(223 if self.links.font else 222, True)
        if self.links.font in fams:
            tv.get_selection().select_path(fams.index(self.links.font))
            GLib.idle_add(lambda: (tv.scroll_to_cell(fams.index(self.links.font), None, True, .5, 0), False)[1])
        for c in (222, 223):
            p.w[c].connect("toggled", state)
        tv.get_selection().connect("changed", state)
        state()
        d.show_all()
        while True:
            r = d.run()
            if r != Gtk.ResponseType.OK:
                break
            f = cur() if p.check(223) else ""
            if f is None or f not in new:
                message(d, APP, S(61236), "warning")
                continue
            os.makedirs(FONTS, exist_ok=True)
            self.links.map, self.links.font = new, f
            self.links.rules()                                      # a font taken off the list keeps its file, but no longer its rule
            self.load()
            d.destroy()
            self.code = None
            self.canvas.dots = blank()
            self.update()
            return self.select_code()
        d.destroy()

    def may_quit(self):
        if not self.may_leave():
            return False
        filetools.remember_place(self.win, self.ini["eudcedit"])
        save_ini(MOD, self.ini)
        return True

    def quit(self):
        if self.may_quit():
            self.win.destroy()


def main(_argv):
    Editor()
    Gtk.main()
