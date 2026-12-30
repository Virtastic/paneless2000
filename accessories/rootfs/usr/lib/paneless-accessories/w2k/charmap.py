"""Character Map - a replica of Windows 2000 charmap.exe (GTK3).

The dialog is charmap.exe's own template (UCE); the grid, its scroll bar, the selection frame, the magnified character
and the status line use the sizes charmap.exe computes at 96 dpi (accessories2/INTEGRATION.md has the arithmetic).
"""
import os
import subprocess
import sys
import unicodedata

from .common import (Gtk, Gdk, GLib, Pango, PangoCairo, app_window, help_topics, load_ini, save_ini, FACE, WINDOW, TEXT,
                     SHADOW, HILIGHT, fill, hline, vline)
from . import res
import paneless_a11y as a11y  # noqa: E402

ICON = "charmap"   # Win2K theme: charmap.exe 111 (apps2 icon overlay)
COLS, ROWS = 20, 10
CELL_W, CELL_H = 19, 25                    # (432-1)/(20+2), 337/(10+3)
GRID = (27, 45, COLS * CELL_W + 3, ROWS * CELL_H + 3)
SCROLL = (GRID[0] + GRID[2] + 1, GRID[1] + 1, CELL_W, ROWS * CELL_H + 1)
ZOOM_W, ZOOM_H = (CELL_W + 5) * 3, CELL_H * 2 + 4
STATUS_H = 24                              # twice 9 points
FULL_H, BASIC_H = 478, 381                 # client height with and without the advanced part
ADVANCED = (129, 130, 700, 701, 201, 202, 131, 132, 133)

# charmap.exe strings 437-1258: the character sets, with the Python codec that decodes them
CHARSETS = [("Unicode", None)] + [(n, "cp%d" % c) for c, n in (
    (437, "DOS: United States"), (720, "DOS: Arabic"), (737, "DOS: Greek"), (775, "DOS: Baltic"),
    (850, "DOS: Western Europe"), (852, "DOS: Central Europe"), (855, "DOS: Cyrillic"), (857, "DOS: Turkish"),
    (862, "DOS: Hebrew"), (866, "DOS: Cyrillic II"), (874, "Windows: Thai"), (932, "Windows: Japanese"),
    (936, "Windows: Simplified Chinese"), (949, "Windows: Korean"), (950, "Windows: Traditional Chinese"),
    (1250, "Windows: Central Europe"), (1251, "Windows: Cyrillic"), (1252, "Windows: Western"),
    (1253, "Windows: Greek"), (1254, "Windows: Turkish"), (1255, "Windows: Hebrew"), (1256, "Windows: Arabic"),
    (1257, "Windows: Baltic"), (1258, "Windows: Viet Nam"))]
# strings 10101-10145: the Unicode subranges
SUBRANGES = [
    ("Latin", ((0x20, 0x24F), (0x1E00, 0x1EFF))), ("General Punctuation", ((0x2000, 0x206F),)),
    ("Currency", ((0x20A0, 0x20CF),)), ("Super/Subscript", ((0x2070, 0x209F),)),
    ("Letterlike Symbols", ((0x2100, 0x214F),)), ("Number Forms", ((0x2150, 0x218F),)), ("Arrows", ((0x2190, 0x21FF),)),
    ("Mathematical Operators", ((0x2200, 0x22FF),)), ("Miscellaneous Technical", ((0x2300, 0x23FF),)),
    ("Control Pictures & OCR", ((0x2400, 0x245F),)), ("Enclosed Alphanumerics", ((0x2460, 0x24FF),)),
    ("Box Drawings", ((0x2500, 0x257F),)), ("Block Elements & Geometric Shapes", ((0x2580, 0x25FF),)),
    ("Symbols & Dingbats", ((0x2600, 0x27BF),)), ("Spacing Modifier Letters", ((0x250, 0x2FF),)),
    ("Combining Diacritical Marks", ((0x300, 0x36F), (0x20D0, 0x20FF))), ("Greek", ((0x370, 0x3FF), (0x1F00, 0x1FFF))),
    ("Cyrillic", ((0x400, 0x4FF),)), ("Armenian", ((0x530, 0x58F),)), ("Hebrew", ((0x590, 0x5FF), (0xFB1D, 0xFB4F))),
    ("Arabic", ((0x600, 0x6FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFE))), ("Devanagari", ((0x900, 0x97F),)),
    ("Bengali", ((0x980, 0x9FF),)), ("Gurmukhi", ((0xA00, 0xA7F),)), ("Gujarati", ((0xA80, 0xAFF),)),
    ("Oriya", ((0xB00, 0xB7F),)), ("Tamil", ((0xB80, 0xBFF),)), ("Telugu", ((0xC00, 0xC7F),)),
    ("Kannada", ((0xC80, 0xCFF),)), ("Malayalam", ((0xD00, 0xD7F),)), ("Thai", ((0xE00, 0xE7F),)),
    ("Lao", ((0xE80, 0xEFF),)), ("Tibetan", ((0xF00, 0xFFF),)), ("Georgian", ((0x10A0, 0x10FF),)),
    ("Korean Hangul", ((0x1100, 0x11FF), (0x3130, 0x318F), (0xAC00, 0xD7A3))),
    ("Japanese Hiragana/Katakana", ((0x3040, 0x30FF),)), ("Chinese Bopomofo", ((0x3100, 0x312F),)),
    ("CJK Ideographs", ((0x3400, 0x9FFF),)), ("CJK Symbols & Punctuation", ((0x3000, 0x303F),)),
    ("Ideographic Symbols", ((0x3200, 0x33FF),)), ("CJK Compatibility Form", ((0xF900, 0xFAFF), (0xFE30, 0xFE4F))),
    ("Small Form Variants", ((0xFE50, 0xFE6F),)), ("Fullwidth Forms", ((0xFF01, 0xFF5E), (0xFFE0, 0xFFE6))),
    ("Halfwidth Forms", ((0xFF61, 0xFFDC), (0xFFE8, 0xFFEE))), ("Private Use Characters", ((0xE000, 0xF8FF),))]


def codec_chars(codec):
    """Every character of a code page, in code order."""
    out = []
    for hi in ([b""] if codec not in ("cp932", "cp936", "cp949", "cp950") else [b""] + [bytes([h]) for h in range(0x81, 0xFF)]):
        for lo in range(0x21 if not hi else 0x40, 0x100):
            try:
                ch = (hi + bytes([lo])).decode(codec)
            except (UnicodeDecodeError, LookupError):
                continue
            if len(ch) == 1 and unicodedata.category(ch) not in ("Cc", "Cn", "Co"):
                out.append(ch)
    return out


def char_name(ch):
    n = unicodedata.name(ch, "")
    return n.title() if n else "Private Use" if unicodedata.category(ch) == "Co" else ""


def font_list():
    """[(family, icon)] of the installed fonts; the icon index is charmap.exe's bitmap column (TT, O)."""
    out = {}
    try:
        r = subprocess.run(["fc-list", ":", "family", "fontformat", "file"], capture_output=True, text=True, timeout=20)
        for line in r.stdout.splitlines():
            path, _, rest = line.partition(": ")
            fam = rest.split(":")[0].split(",")[0].replace("\\", "").strip()
            if not fam or fam.startswith((".", "PANELESS ")):
                continue
            kind = 3 if "fontformat=CFF" in rest else 0 if "TrueType" in rest else None
            if kind == 0 and fam not in out:
                try:
                    with open(path, "rb") as f:
                        kind = 2 if b"DSIG" in f.read(12 + 16 * 40) else 0      # signed TrueType = OpenType
                except OSError:
                    pass
            if fam not in out or kind is not None:
                out.setdefault(fam, kind)
    except (OSError, subprocess.SubprocessError):
        pass
    return sorted(out.items(), key=lambda t: t[0].lower())


def make_page():
    m = res.w2kdlg()

    class Page(m.DlgPage):
        """The template with charmap.exe's own window heights."""
        height = BASIC_H

        def do_get_preferred_height(self):
            return self.height, self.height

    def line(_c):                            # a rich edit and a multi-line edit in the template, both one line high
        e = Gtk.Entry()
        e.set_width_chars(1)
        return e
    return Page("charmap", "UCE", custom={104: line, 132: line})


class CharMap:
    def __init__(self):
        self.win = app_window("Character Map", ICON)
        self.win.connect("destroy", self.quit)
        self.win.connect("key-press-event", lambda _w, ev: ev.keyval == Gdk.KEY_F1 and (help_topics(self.win, "charmap") or True))
        self.ini = load_ini("charmap")
        sec = self.ini["charmap"]
        self.chars, self.view = [], []
        self.sel = self.top = 0
        self.zoom = None
        self.found = False                   # the Search button reads "Reset"
        self.group = None                    # chosen Unicode subrange
        self.group_win = None

        p = self.page = make_page()
        res.fix_page(p)
        self.win.add(p)
        self.combo_font = p.w[105]
        self.fonts = font_list()
        self.fill_fonts(sec.get("Font", "Arial"))
        self.entry, self.goto, self.search = p.w[104], p.w[701], p.w[132]
        self.entry.connect("changed", lambda e: self.copy_btn.set_sensitive(bool(e.get_text())))
        p.click(103, lambda: self.add_char(self.view[self.sel]) if self.view else None)
        p.click(102, self.copy)
        p.click(100, lambda: help_topics(self.win, "charmap"))
        self.copy_btn = p.w[102]
        self.copy_btn.set_sensitive(False)

        self.grid = self.area(GRID, self.draw_grid)
        self.grid.set_can_focus(True)
        self.grid.set_has_tooltip(True)
        self.grid.connect("query-tooltip", self.on_tooltip)
        self.grid.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.SCROLL_MASK |
                             Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.BUTTON_MOTION_MASK)
        for sig, cb in (("button-press-event", self.on_press), ("button-release-event", self.on_release),
                        ("motion-notify-event", self.on_motion), ("scroll-event", self.on_scroll),
                        ("key-press-event", self.on_key), ("focus-in-event", self.on_focus),
                        ("focus-out-event", self.on_focus)):
            self.grid.connect(sig, cb)
        self.adj = Gtk.Adjustment(value=0, lower=0, upper=1, step_increment=1, page_increment=ROWS, page_size=ROWS)
        self.adj.connect("value-changed", self.on_adj)
        sb = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.adj)
        self.place(sb, SCROLL)
        self.status = self.area((0, BASIC_H - STATUS_H, 441, STATUS_H), self.draw_status)
        self.zoom_area = self.area((0, 0, ZOOM_W, ZOOM_H), self.draw_zoom)
        self.zoom_area.set_no_show_all(True)

        p.combo(130, [n for n, _ in CHARSETS], sec.get("CodePage", "Unicode"))
        p.combo(202, ["All", "Unicode Subrange"], 0)
        self.goto.set_max_length(4)
        self.goto.set_alignment(0)
        p.w[133].connect("clicked", self.do_search)
        p.w[133].set_sensitive(False)
        self.search.connect("changed", self.search_changed)
        self.search.connect("activate", self.do_search)
        self.goto.connect("changed", self.do_goto)
        p.w[130].connect("changed", lambda *_: self.reload())
        p.w[202].connect("changed", self.group_changed)
        self.combo_font.connect("changed", self.font_changed)
        self.font = self.combo_font.get_active_text()
        self.adv = p.w[119]
        self.adv.connect("toggled", self.toggle_adv)
        p.w[103].set_can_default(True)
        self.win.set_default(p.w[103])
        self.reload()
        self.win.show_all()
        self.adv.set_active(sec.get("Advanced", "0") == "1")
        self.toggle_adv(self.adv)
        self.grid.grab_focus()

    def place(self, w, r):
        w._w2k_rect = r
        w.set_size_request(r[2], r[3])
        self.page.put(w, r[0], r[1])
        return w

    def area(self, r, draw):
        a = Gtk.DrawingArea()
        a.connect("draw", draw)
        a11y.live(a, lambda: ("status bar" if draw == self.draw_status else "panel", self.said(), ""))
        return self.place(a, r)

    # ------------------------------------------------------------ fonts
    def fill_fonts(self, want):
        """The font list with charmap.exe's type icons (bitmap 110), also in front of the chosen name."""
        c, sheet = self.combo_font, res.surface("charmap/fonts.png")
        icons = {}
        if sheet:
            for k in (0, 2, 3):
                icons[k] = Gdk.pixbuf_get_from_surface(sheet, k * 20, 0, 20, 12)
            pr = Gtk.CellRendererPixbuf()
            pr.set_fixed_size(22, 14)
            c.pack_start(pr, False)
            c.reorder(pr, 0)
            c.set_cell_data_func(pr, lambda _l, cell, m, it: cell.set_property(
                "pixbuf", icons.get(self.fonts[m.get_path(it)[0]][1])))
        for f, _k in self.fonts:
            c.append_text(f)
        names = [f for f, _k in self.fonts]
        c.set_active(next((names.index(f) for f in (want, "Arial", "Liberation Sans", "Tahoma") if f in names), 0))

        def show_icon(*_):
            i = c.get_active()
            c.get_child().set_icon_from_pixbuf(Gtk.EntryIconPosition.PRIMARY,
                                               icons.get(self.fonts[i][1]) if 0 <= i < len(self.fonts) else None)
        c.connect("changed", show_icon)
        show_icon()

    def font_changed(self, c):
        name = c.get_active_text()
        if not name or name == self.font:
            return
        if self.entry.get_text() and self.ini["charmap"].get("NoFontWarning", "0") != "1":
            d = res.dialog(self.win, "charmap", 102)                 # "Previously selected characters may not be ..."
            d.show_all()
            r = d.run()
            if d.page.w[1001].get_active():
                self.ini["charmap"]["NoFontWarning"] = "1"
            d.destroy()
            if r != Gtk.ResponseType.OK:
                c.set_active([f for f, _k in self.fonts].index(self.font))
                return
        self.font = name
        self.reload()

    def font_desc(self, height):
        """The chosen font with a character cell (ascent + descent) of this many pixels, like a positive lfHeight."""
        fd = Pango.FontDescription()
        fd.set_family(self.font or "Sans")
        fd.set_absolute_size(100 * Pango.SCALE)
        m = self.grid.get_pango_context().get_metrics(fd, None)
        cell = (m.get_ascent() + m.get_descent()) / Pango.SCALE or 115
        fd.set_absolute_size(max(4, height * 100 / cell) * Pango.SCALE)
        return fd

    def reload(self):
        """The characters the font really has, in the chosen set and group."""
        ctx = self.grid.get_pango_context()
        fd = Pango.FontDescription()
        fd.set_family(self.font or "Sans")
        fd.set_absolute_size(20 * Pango.SCALE)
        fnt = ctx.load_font(fd)
        codec = CHARSETS[max(0, self.page.w[130].get_active())][1]
        src = codec_chars(codec) if codec else (chr(c) for c in range(0x21, 0xFFFE) if not 0xD800 <= c < 0xE000)
        has = getattr(fnt, "has_char", None)
        self.chars = [ch for ch in src if (has is None or has(ch)) and unicodedata.category(ch) != "Cc"
                      and (unicodedata.category(ch) != "Cn")]
        self.fd, self.fd_big = self.font_desc(CELL_H - 6), self.font_desc(ZOOM_H - 5)
        fe = Pango.FontDescription()
        fe.set_family(self.font or "Sans")
        at = Pango.AttrList()
        at.insert(Pango.attr_font_desc_new(fe))
        self.entry.set_attributes(at)
        self.filter()

    def filter(self):
        v = self.chars
        if self.group is not None and self.page.w[202].get_active() == 1:
            v = [c for c in v if any(a <= ord(c) <= b for a, b in SUBRANGES[self.group][1])]
        if self.found:
            q = self.search.get_text().strip().upper()
            v = [c for c in v if q in unicodedata.name(c, "").upper()]
        self.view, self.sel, self.top = v, 0, 0
        self.adj.set_upper(max((len(v) + COLS - 1) // COLS, ROWS))
        self.adj.set_value(0)
        self.page.w[103].set_sensitive(bool(v))
        self.redraw()

    def redraw(self):
        self.grid.queue_draw()
        self.status.queue_draw()

    # ------------------------------------------------------------ advanced view
    def toggle_adv(self, w):
        on = w.get_active()
        for i in ADVANCED:
            self.page.outer[i].set_visible(on)
        if not on:
            self.page.w[202].set_active(0)
            if self.found:
                self.do_search()
            self.search.set_text("")
            if self.page.w[130].get_active() != 0:
                self.page.w[130].set_active(0)
        self.page.height = FULL_H if on else BASIC_H
        self.status._w2k_rect = (0, self.page.height - STATUS_H, 441, STATUS_H)
        self.page.set_size_request(441, self.page.height)
        self.page.queue_resize()
        self.win.resize(441, self.page.height)

    def group_changed(self, c):
        if c.get_active() != 1:
            self.group = None
            if self.group_win:
                self.group_win.destroy()
            self.filter()
            return
        w = self.group_win = Gtk.Window(title="Group By")
        w.set_transient_for(self.win)
        w.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        w.set_default_size(200, 260)
        w.connect("realize", lambda g: g.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.RESIZE | Gdk.WMFunction.CLOSE))
        store = Gtk.ListStore(str, int)
        for i, (n, r) in enumerate(SUBRANGES):
            if any(a <= ord(ch) <= b for ch in self.chars for a, b in r):
                store.append([n, i])
        tv = Gtk.TreeView(model=store, headers_visible=False)
        tv.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=0))
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(tv)
        w.add(sw)

        def chosen(s):
            m, it = s.get_selected()
            if it:
                self.group = m[it][1]
                self.filter()

        def closed(*_):
            self.group_win = None
            c.set_active(0)
        tv.get_selection().connect("changed", chosen)
        w.connect("destroy", closed)
        w.show_all()

    def search_changed(self, *_):
        self.page.w[133].set_sensitive(bool(self.search.get_text().strip()))
        if self.found:
            self.do_search()

    def do_search(self, *_):
        """Search shows the matches and turns into Reset, which shows everything again."""
        if not self.found and not self.search.get_text().strip():
            return
        self.found = not self.found
        self.page.w[133].set_label("_Reset" if self.found else "Sea_rch")
        self.filter()

    def do_goto(self, e):
        try:
            cp = int(e.get_text(), 16)
        except ValueError:
            return
        if len(e.get_text()) == 4 and self.view:
            self.select(next((i for i, c in enumerate(self.view) if ord(c) >= cp), len(self.view) - 1))

    # ------------------------------------------------------------ grid
    def on_adj(self, adj):
        self.top = int(round(adj.get_value()))
        self.grid.queue_draw()

    def draw_grid(self, w, cr):
        fill(cr, 0, 0, GRID[2], GRID[3], WINDOW)
        lay = PangoCairo.create_layout(cr)
        lay.set_font_description(self.fd)
        cr.set_source_rgb(*TEXT)
        for c in range(COLS + 1):
            cr.rectangle(1 + c * CELL_W, 1, 1, ROWS * CELL_H + 1)
        for r in range(ROWS + 1):
            cr.rectangle(1, 1 + r * CELL_H, COLS * CELL_W + 1, 1)
        cr.fill()
        for i in range(self.top * COLS, min(len(self.view), (self.top + ROWS) * COLS)):
            r, c = divmod(i - self.top * COLS, COLS)
            lay.set_text(self.view[i], -1)
            tw, th = lay.get_pixel_size()
            cr.move_to(2 + c * CELL_W + (CELL_W - 1 - tw) // 2, 2 + r * CELL_H + (CELL_H - 1 - th) // 2)
            PangoCairo.show_layout(cr, lay)
        r, c = divmod(self.sel - self.top * COLS, COLS)
        if self.view and 0 <= r < ROWS:                      # a frame around the cell and, with the focus, a dotted box
            x, y = 2 + c * CELL_W, 2 + r * CELL_H
            for a in ((x, y - 2, CELL_W - 1, 1), (x, y + CELL_H, CELL_W - 1, 1), (x - 2, y, 1, CELL_H - 1),
                      (x + CELL_W, y, 1, CELL_H - 1)):
                cr.rectangle(*a)
            if w.has_focus():
                w1, h1 = CELL_W - 2, CELL_H - 2
                for k in range(0, w1 + 1):
                    for yy in (0, h1):
                        if (k + yy) % 2 == 0:
                            cr.rectangle(x + k, y + yy, 1, 1)
                for k in range(1, h1):
                    for xx in (0, w1):
                        if (k + xx) % 2 == 0:
                            cr.rectangle(x + xx, y + k, 1, 1)
            cr.fill()
        return True

    def show_zoom(self, i):
        """The magnified character lies over the dialog, centred on its cell."""
        self.zoom = i
        if i is None or not self.view:
            self.zoom_area.hide()
            return
        r, c = divmod(i - self.top * COLS, COLS)
        x = GRID[0] - (ZOOM_W - CELL_W) // 2 + c * CELL_W
        y = GRID[1] - (ZOOM_H - CELL_H) // 2 + r * CELL_H
        self.zoom_area._w2k_rect = (x, y, ZOOM_W, ZOOM_H)
        self.page.move(self.zoom_area, x, y)
        self.zoom_area.show()
        self.page.queue_resize()
        self.zoom_area.queue_draw()

    def draw_zoom(self, w, cr):
        if self.zoom is None or self.zoom >= len(self.view):
            return True
        W, H = ZOOM_W, ZOOM_H
        fill(cr, 0, 0, W - 2, H - 2, TEXT)
        fill(cr, 1, 1, W - 4, H - 4, WINDOW)
        cr.set_source_rgb(*TEXT)
        for a in ((W - 2, 1, 1, H - 2), (0, H - 2, W - 1, 1), (W - 1, 2, 1, H - 2), (1, H - 1, W - 1, 1)):
            cr.rectangle(*a)
        cr.fill()
        lay = PangoCairo.create_layout(cr)
        lay.set_font_description(self.fd_big)
        lay.set_text(self.view[self.zoom], -1)
        tw, th = lay.get_pixel_size()
        cr.rectangle(1, 1, W - 4, H - 4)
        cr.clip()
        cr.move_to((W - tw) // 2 - 1, (H - th) // 2 - 1)
        PangoCairo.show_layout(cr, lay)
        return True

    def index_at(self, x, y):
        c, r = int((x - 1) // CELL_W), int((y - 1) // CELL_H)
        i = (self.top + r) * COLS + c
        return i if 0 <= c < COLS and 0 <= r < ROWS and i < len(self.view) else None

    def on_tooltip(self, w, x, y, _kbd, tip):
        i = self.index_at(x, y)
        if i is None or self.zoom is not None:
            return False
        tip.set_text(self.describe(self.view[i]))
        return True

    def select(self, i):
        if not self.view:
            return
        self.sel = max(0, min(len(self.view) - 1, i))
        row = self.sel // COLS
        self.top = min(max(self.top, row - ROWS + 1), row)
        self.adj.set_value(self.top)
        self.redraw()

    def on_focus(self, *_):
        self.grid.queue_draw()
        return False

    def on_press(self, w, ev):
        self.grid.grab_focus()
        i = self.index_at(ev.x, ev.y)
        if i is None or ev.button != 1:
            return True
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            self.add_char(self.view[i])
            return True
        if ev.type == Gdk.EventType.BUTTON_PRESS:
            self.select(i)
            self.show_zoom(i)
        return True

    def on_motion(self, w, ev):
        i = self.index_at(ev.x, ev.y)
        if self.zoom is not None and i is not None and i != self.zoom:
            self.select(i)
            self.show_zoom(i)
        return True

    def on_release(self, w, ev):
        self.show_zoom(None)
        return True

    def on_scroll(self, w, ev):
        d = 1 if ev.direction == Gdk.ScrollDirection.DOWN else -1 if ev.direction == Gdk.ScrollDirection.UP else 0
        if ev.direction == Gdk.ScrollDirection.SMOOTH:
            d = ev.delta_y
        self.adj.set_value(self.adj.get_value() + d * 3)
        return True

    def on_key(self, w, ev):
        name = Gdk.keyval_name(ev.keyval)
        n = len(self.view)
        row = self.sel - self.sel % COLS
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        moves = {"Left": self.sel - 1, "Right": self.sel + 1, "Up": self.sel - COLS if self.sel >= COLS else self.sel,
                 "Down": self.sel + COLS if self.sel + COLS < n else self.sel, "Page_Up": self.sel - COLS * ROWS,
                 "Page_Down": self.sel + COLS * ROWS, "Home": 0 if ctrl else row, "End": n - 1 if ctrl else row + COLS - 1}
        if name in moves:
            self.select(moves[name])
            return True
        if name in ("Return", "KP_Enter", "space") and n:
            self.add_char(self.view[self.sel])
            return True
        return False

    def add_char(self, ch):
        pos = self.entry.get_position()
        self.entry.insert_text(ch, pos)
        self.entry.set_position(pos + 1)

    def copy(self, *_):
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(self.entry.get_text(), -1)
        cb.set_can_store(None)                   # else store() does nothing and the text is gone with this window
        cb.store()

    # ------------------------------------------------------------ status line
    @staticmethod
    def describe(ch):
        return "U+%04X: %s" % (ord(ch), char_name(ch))

    @staticmethod
    def keystroke(ch):
        """What to type for a character that has no key of its own."""
        try:
            b = ch.encode("cp1252")
        except UnicodeEncodeError:
            return ""
        return "Keystroke: Alt+%04d" % b[0] if b[0] >= 0x80 else ""

    def said(self):
        """the character that is chosen, for screen readers"""
        ch = self.view[self.sel] if self.sel < len(self.view) else ""
        return " ".join(t for t in (ch, self.describe(ch), self.keystroke(ch)) if t) if ch else ""

    def draw_status(self, w, cr):
        W, H = 441, STATUS_H
        fill(cr, 0, 0, W, H, FACE)
        hline(cr, 6, W - 9, 2, SHADOW)
        vline(cr, 6, 2, H - 3, SHADOW)
        hline(cr, 8, W - 9, H - 3, HILIGHT)
        vline(cr, W - 8, 2, H - 3, HILIGHT)
        if not self.view:
            return True
        lay = w.create_pango_layout("")
        fd = Pango.FontDescription("Tahoma")
        fd.set_absolute_size(12 * Pango.SCALE)
        lay.set_font_description(fd)
        ch = self.view[self.sel]
        key = self.keystroke(ch)
        cr.set_source_rgb(*TEXT)
        cr.save()
        cr.rectangle(9, 3, (W - 18) if not key else W * 23 // 32, H - 6)
        cr.clip()
        lay.set_text(self.describe(ch), -1)
        cr.move_to(11, 3)
        PangoCairo.show_layout(cr, lay)
        cr.restore()
        if key:
            lay.set_text(key, -1)
            cr.move_to(W - 11 - lay.get_pixel_size()[0], 3)
            PangoCairo.show_layout(cr, lay)
        return True

    def click_targets(self):
        """For tools/clicktest.py."""
        p = self.page
        for i in (103, 102, 100, 119, 133):
            yield "button %d %s" % (i, p.w[i].get_label()), p.w[i].clicked
        for i, n in ((105, 3), (130, 17), (202, 1)):
            yield "list %d" % i, lambda i=i, n=n: p.w[i].set_active(n)
        yield "Go to Unicode", lambda: self.goto.set_text("00C4")
        yield "scroll", lambda: self.adj.set_value(5)

    def quit(self, *_):
        sec = self.ini["charmap"]
        sec["Font"] = self.font or ""
        sec["Advanced"] = "1" if self.adv.get_active() else "0"
        sec["CodePage"] = CHARSETS[max(0, self.page.w[130].get_active())][0]
        try:
            save_ini("charmap", self.ini)
        except OSError:
            pass
        Gtk.main_quit()


def main(argv=None):
    CharMap()
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
