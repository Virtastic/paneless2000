"""WordPad - a replica of Windows 2000 wordpad.exe (GTK3, GtkTextView + tags).

Layout measured from a real Windows 2000 capture (refs/gbg-wordpad.png):
  menu bar | rebar band "Toolbar" (30 px incl. etched line, 23x22 buttons, groups 8 px apart)
  | rebar band "Format Bar" (28 px: font/size/script combos 21 px high, B I U Color | L C R | Bullets)
  | Ruler (25 px; white 1/8-inch scale, first-line/left-indent hourglass + box)
  | text (client edge, 14 px inset) | status bar "For Help, press F1" + 2 indicator panes.
Toolbar glyphs, ruler markers and strings are the original wordpad.exe resources.
Files: .rtf (own reader/writer, rtf.py; pictures and the Clipboard: rich.py), .txt (encoding and line ends stay
as they are, w2k/filetools.py), .doc/.docx/.wri/.odt via `soffice --headless --convert-to rtf` when LibreOffice is
installed.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import cairo
import gi
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
from gi.repository import GdkPixbuf, Pango  # noqa: E402
import paneless_a11y as a11y  # noqa: E402
from paneless_menu import popup_at

from w2k.common import (Gtk, Gdk, GLib, PangoCairo, MenuBuilder, about, help_topics, app_window, message,
                        FACE, WHITE, BLACK, SHADOW, DKSHADOW, HILIGHT, fill, raised, pushed, edge,
                        hline, vline, thin_sunken, draw_text, install_css, load_ini, save_ini)
from w2k import filetools
import paneless_scheme  # noqa: E402
from . import ole, rich, rtf
from .dlu import DluDialog, selected_row

APP = "WordPad"
ICON = "wordpad"            # wordpad.exe icon 128 (Start menu, About box)
WIN_ICON = "wordpad-document"  # wordpad.exe icon 154: the title-bar icon
SHARE = os.environ.get("PANELESS_WORDPAD_SHARE", "/usr/share/paneless-wordpad")
DPI = 96.0
TWPX = DPI / 1440
BULLET = 720             # MFC's bullet indent, 1/2 inch
PF0 = ("left", False, 0, 0, 0, ())      # alignment, bullet, left, first line, right, tab stops (twips)
# units of Options: name, twips per unit, ruler small / medium / large division, units per number, dragging step, sign
UNITS = [("Inches", 1440, 180, 720, 1440, 1, 90, '"'), ("Centimeters", 568, 142, 284, 568, 1, 142, " cm"),
         ("Points", 20, 120, 720, 720, 36, 100, " pt"), ("Picas", 240, 240, 1440, 1440, 6, 120, " pi")]
FORMATS = ("Text", "Rich Text", "Word", "Write", "Embedded")
TEXT_INSET = 14          # RichEdit left inset = ruler 0
READY = "For Help, press F1"
SIZES = ["8", "9", "10", "11", "12", "14", "16", "18", "20", "22", "24", "26", "28", "36", "48", "72"]
SCRIPTS = ["Western", "Central European", "Cyrillic", "Greek", "Turkish", "Baltic"]
COLORS = [("Black", (0, 0, 0)), ("Maroon", (128, 0, 0)), ("Green", (0, 128, 0)), ("Olive", (128, 128, 0)),
          ("Navy", (0, 0, 128)), ("Purple", (128, 0, 128)), ("Teal", (0, 128, 128)), ("Gray", (128, 128, 128)),
          ("Silver", (192, 192, 192)), ("Red", (255, 0, 0)), ("Lime", (0, 255, 0)), ("Yellow", (255, 255, 0)),
          ("Blue", (0, 0, 255)), ("Fuchsia", (255, 0, 255)), ("Aqua", (0, 255, 255)), ("White", (255, 255, 255)),
          ("Automatic", None)]
# status-bar prompts (wordpad.exe string table, first half of each "prompt\ntooltip" string)
PROMPT = {
    "New...": "Creates a new document", "Open...": "Opens an existing document",
    "Save": "Saves the active document", "Save As...": "Saves the active document with a new name",
    "Print...": "Prints the active document", "Print Preview": "Displays full pages",
    "Page Setup...": "Changes page layout settings", "Send...": "Sends the document through electronic mail",
    "Exit": "Quits the application; prompts to save documents", "Undo": "Reverses the last action",
    "Cut": "Cuts the selection and puts it on the Clipboard",
    "Copy": "Copies the selection and puts it on the Clipboard", "Paste": "Inserts Clipboard contents",
    "Paste Special...": "Inserts Clipboard contents with options", "Clear": "Erases the selection",
    "Select All": "Selects the entire document", "Find...": "Finds the specified text",
    "Find Next": "Repeats the last find", "Replace...": "Replaces specific text with different text",
    "Toolbar": "Shows or hides the toolbar", "Format Bar": "Shows or hides the format bar",
    "Ruler": "Shows or hides the ruler", "Status Bar": "Shows or hides the status bar",
    "Options...": "Sets Options", "Date and Time...": "Inserts today's date and/or time",
    "Object...": "Inserts new embedded object", "Font...": "Changes the font of the selection",
    "Bullet Style": "Inserts a bullet on this line", "Paragraph...": "Formats current or selected paragraph(s)",
    "Tabs...": "Sets Tabs", "Help Topics": "Lists Help topics",
    "About WordPad": "Displays program information, version number, and copyright",
}

TXT_EXT = (".txt", ".text", ".log", ".ini", ".bat", ".cfg", ".conf", ".csv", ".md")
CONVERT_EXT = (".doc", ".docx", ".wri", ".odt", ".sxw", ".wpd", ".htm", ".html")


def strip_pixbuf(name):
    try:
        return GdkPixbuf.Pixbuf.new_from_file(os.path.join(SHARE, name))
    except GLib.Error:
        return None


def disabled_variant(pb):
    """Win2K disabled toolbar glyph: dark pixels become a grey shape with a white copy at +1,+1."""
    w, h = pb.get_width(), pb.get_height()
    src = pb.get_pixels()
    rs, n = pb.get_rowstride(), pb.get_n_channels()
    out = bytearray(w * h * 4)
    mask = [[False] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            o = y * rs + x * n
            r, g, b = src[o], src[o + 1], src[o + 2]
            a = src[o + 3] if n == 4 else 255
            mask[y][x] = a > 0 and (r + g + b) < 3 * 192
    for y in range(h):
        for x in range(w):
            o = (y * w + x) * 4
            if mask[y][x]:
                out[o:o + 4] = bytes((0x80, 0x80, 0x80, 255))
            elif x > 0 and y > 0 and mask[y - 1][x - 1] and (x % 16) != 0:
                out[o:o + 4] = bytes((255, 255, 255, 255))
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(out)), GdkPixbuf.Colorspace.RGB, True, 8, w, h, w * 4)


def blit(cr, pb, sx, sy, w, h, dx, dy):
    """Draw a w x h cell of strip pb crisply (nearest-neighbour at GDK_SCALE=2)."""
    if pb is None:
        return
    cr.save()
    cr.rectangle(dx, dy, w, h)
    cr.clip()
    Gdk.cairo_set_source_pixbuf(cr, pb, dx - sx, dy - sy)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()


def dither(cr, x, y, w, h):
    """Checked toolbar button face: 50% white/face checkerboard (COLOR_3DHILIGHT brush)."""
    fill(cr, x, y, w, h, FACE)
    cr.set_source_rgb(*WHITE)
    for j in range(y, y + h):
        for i in range(x + ((j + x + 1) % 2), x + w, 2):
            cr.rectangle(i, j, 1, 1)
    cr.fill()


class TBButton(Gtk.DrawingArea):
    """Toolbar button of a Win2K (non-flat) toolbar: 23x22, raised; pressed/checked sunken."""

    def __init__(self, strip, dstrip, index, tip, on_click, toggle=False, dropdown=False):
        super().__init__()
        a11y.live(self, lambda: ('toggle button' if self.toggle else 'push button', self.get_tooltip_text() or '', 'p' + ('P' if self.checked else '') + ('' if self.enabled else 'd')), self._read)
        self.strip, self.dstrip, self.index = strip, dstrip, index
        self.on_click = on_click
        self.toggle = toggle
        self.checked = False
        self.enabled = True
        self.pressed = self.inside = False
        self.set_size_request(23, 22)
        self.set_tooltip_text(tip)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("draw", self._draw)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", self._release)
        self.connect("enter-notify-event", lambda *a: self._hover(True))
        self.connect("leave-notify-event", lambda *a: self._hover(False))

    def _read(self):
        """pressed by a screen reader"""
        if self.enabled and self.on_click:
            if self.toggle:
                self.checked = not self.checked
            self.on_click(self)

    def set_checked(self, on):
        if on != self.checked:
            self.checked = on
            self.queue_draw()

    def set_enabled(self, on):
        if on != self.enabled:
            self.enabled = on
            self.queue_draw()

    def _hover(self, inside):
        self.inside = inside
        self.queue_draw()

    def _draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        down = self.pressed and self.inside
        if self.checked and not down:
            dither(cr, 0, 0, W, H)
            edge(cr, 0, 0, W, H, DKSHADOW, HILIGHT)
            edge(cr, 1, 1, W - 2, H - 2, SHADOW, FACE)
            off = 1
        elif down:
            fill(cr, 0, 0, W, H, FACE)
            edge(cr, 0, 0, W, H, DKSHADOW, HILIGHT)
            edge(cr, 1, 1, W - 2, H - 2, SHADOW, FACE)
            off = 1
        else:
            raised(cr, 0, 0, W, H)
            off = 0
        gx, gy = (W - 16) // 2 + off, (H - 16) // 2 + off
        if self.enabled:
            blit(cr, self.strip, self.index * 16, 0, 16, 16, gx, gy)
        else:
            blit(cr, self.dstrip, self.index * 16, 0, 16, 16, gx, gy)
        return True

    def _press(self, w, ev):
        if ev.button == 1 and self.enabled:
            self.pressed = True
            self.queue_draw()
        return True

    def _release(self, w, ev):
        if ev.button != 1 or not self.pressed:
            return True
        self.pressed = False
        self.queue_draw()
        if self.inside and self.enabled and self.on_click:
            if self.toggle:
                self.checked = not self.checked
            self.on_click(self)
        return True


class Band(Gtk.EventBox):
    """A rebar band: 2 px etched line on top; contents left-aligned; band edge (etched vertical
    line) right after the contents, like the Win2K rebar with two short bands."""

    def __init__(self, height, pad_left=6, pad_top=3):
        super().__init__()
        self.set_visible_window(True)
        self.box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.box.set_margin_start(pad_left)
        self.box.set_margin_top(2 + pad_top)
        self.box.set_valign(Gtk.Align.START)
        self.box.set_halign(Gtk.Align.START)
        self.add(self.box)
        self.set_size_request(-1, height)
        self.end_pad = 6
        self.connect("draw", self._draw)

    def _draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        hline(cr, 0, W - 1, 0, SHADOW)
        hline(cr, 0, W - 1, 1, HILIGHT)
        a = self.box.get_allocation()
        x = a.x + a.width + self.end_pad
        if x < W - 2:
            vline(cr, x, 2, H - 1, SHADOW)
            vline(cr, x + 1, 2, H - 1, HILIGHT)
        self.propagate_draw(self.box, cr)
        return True

    def gap(self, w=8):
        g = Gtk.Box()
        g.set_size_request(w, 1)
        self.box.pack_start(g, False, False, 0)

    def add_widget(self, wdg):
        self.box.pack_start(wdg, False, False, 0)
        return wdg


class Ruler(Gtk.DrawingArea):
    H = 25

    def __init__(self, app):
        super().__init__()
        a11y.live(self, lambda: ('ruler', 'Ruler', ''))
        self.app = app
        self.set_size_request(-1, self.H)
        self.first = strip_pixbuf("ruler-first.png")
        self.left = strip_pixbuf("ruler-left.png")
        self.box = strip_pixbuf("ruler-box.png")
        self.connect("draw", self._draw)
        self.digit_font = Pango.FontDescription.from_string("PANELESS MS Shell Dlg 8")
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
        self.connect("button-press-event", self._press)
        self.connect("motion-notify-event", self._motion)
        self.connect("button-release-event", self._release)

    def _draw(self, w, cr):
        W = self.get_allocated_width()
        fill(cr, 0, 0, W, self.H, FACE)
        x0 = 4 + 2 + TEXT_INSET      # text area client edge (2) + inset, window client x = 4 in Win2K
        x0 = self.app.text_origin_x() + 1      # measured: the scale starts 1 px right of the text, its marks stand 2 px higher
        # page width for "Wrap to window": the visible text width
        right = W - 2
        # the white scale with a sunken edge; rows 2..17
        y0 = 2
        hline(cr, x0 - 1, right, y0, SHADOW)
        hline(cr, x0 - 1, right, y0 + 1, BLACK)
        fill(cr, x0, y0 + 2, right - x0, 13, WHITE)
        vline(cr, x0 - 1, y0, y0 + 16, BLACK)
        hline(cr, x0 - 1, right, y0 + 15, FACE)
        hline(cr, x0 - 1, right, y0 + 16, WHITE)
        # ticks: small divisions dots (2 px), medium ones lines (5 px), large ones numbers
        _n, tpu, small, medium, large, label, _step, _sign = self.app.unit()
        cr.set_source_rgb(*BLACK)
        for i in range(1, int((right - x0) / (small * TWPX)) + 1):
            tw = i * small
            x = x0 + int(round(tw * TWPX))
            if x >= right:
                break
            if tw % large == 0:
                lay = PangoCairo.create_layout(cr)
                lay.set_font_description(self.digit_font)
                lay.set_text(str(tw // tpu), -1)
                tw_, th = lay.get_pixel_size()
                cr.move_to(x - tw_ // 2 - 1, y0 + 2 + (11 - th) // 2 + 1)
                PangoCairo.show_layout(cr, lay)
            elif tw % medium == 0:
                cr.rectangle(x, y0 + 6, 1, 5)
            else:
                cr.rectangle(x, y0 + 7, 1, 2)
            cr.fill()
        tabs = self.app.current_pf()[5]
        # default tab stops every 1/2 inch, after the paragraph's own ones: grey marks below the scale
        cr.set_source_rgb(*SHADOW)
        for i in range(1, int((right - x0) / (DPI / 2)) + 1):
            if not tabs or i * 720 > tabs[-1]:
                cr.rectangle(x0 + int(round(i * DPI / 2)), y0 + 16, 1, 2)
        cr.fill()
        cr.set_source_rgb(*BLACK)
        for t in tabs:
            x = x0 + int(round(t * TWPX))
            cr.rectangle(x, y0 + 7, 2, 6)
            cr.rectangle(x, y0 + 11, 6, 2)
        cr.fill()
        # indent markers for the current paragraph
        li, fi = self.app.current_indent_px()
        fx = x0 + li + fi - 5
        lx = x0 + li - 5
        rx = x0 + int((self.app.text_width() - self.app.current_pf()[4]) * TWPX) - 5
        if rx < right:
            blit(cr, self.left, 0, 0, 9, 8, rx, 11)
        blit(cr, self.first, 0, 0, 9, 8, fx, 1)
        blit(cr, self.left, 0, 0, 9, 8, lx, 11)
        blit(cr, self.box, 0, 0, 9, 6, lx, 19)
        return True

    # Dragging: the upper marker is the first line, the lower one the left indent, the box both, the right one the right
    # indent. A click on the scale sets a tab stop; one dragged off the ruler is gone.
    drag = None

    def _press(self, _w, ev):
        if ev.button != 1:
            return True
        x0 = self.app.text_origin_x()
        _a, _b, li, fi, ri, tabs = self.app.current_pf()
        x, y = ev.x - x0, ev.y

        def near(tw):
            return abs(x - tw * TWPX) <= 5
        if near(li + fi) and y < 10:
            what = ("first", None)
        elif near(li) and y >= 10:
            what = ("both" if y >= 19 else "left", None)
        elif near(self.app.text_width() - ri) and y >= 10:
            what = ("right", None)
        else:
            t = next((t for t in tabs if near(t)), None)
            if t is None:
                t = self._snap(x)
                if t <= 0 or y > 19:
                    return True
                self.app.format_paras(tabs=tuple(sorted(set(tabs + (t,)))))
                self.drag = ("tab", t)
                return True
            what = ("tab", t)
        self.app.snapshot_paras()
        self.drag = what
        return True

    def _snap(self, x):
        step = self.app.unit()[6]
        return int(round(x / TWPX / step)) * step

    def _motion(self, _w, ev):
        if not self.drag:
            return True
        what, old = self.drag
        tw = self._snap(ev.x - self.app.text_origin_x())
        _a, _b, li, fi, ri, tabs = self.app.current_pf()
        if what == "tab":
            off = not -12 < ev.y < self.H + 12
            rest = tuple(t for t in tabs if t != old)
            if off or tw > 0:
                self.app.format_paras(False, tabs=rest if off else tuple(sorted(set(rest + (tw,)))))
                self.drag = ("tab", None if off else tw)
            return True
        tw = max(0, min(self.app.text_width() - 720, tw)) if what != "right" else tw
        if what == "first":
            self.app.format_paras(False, fi=tw - li)
        elif what == "both":
            self.app.format_paras(False, li=max(tw, -fi))
        elif what == "left":
            self.app.format_paras(False, li=tw, fi=li + fi - tw)
        else:
            self.app.format_paras(False, ri=max(0, min(self.app.text_width() - max(li, li + fi) - 720, self.app.text_width() - tw)))
        return True

    def _release(self, *_):
        self.drag = None
        self.app.tv.grab_focus()
        return True


class StatusBar(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        a11y.text(self, lambda: self.text)
        self.text = READY
        self.set_size_request(-1, 18)
        self.connect("draw", self._draw)

    def set_text(self, t):
        self.text = t or READY
        self.queue_draw()

    def _draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        # Win2K status bar: text pane is flat (SBT_NOBORDERS-like for the simple pane), two indicator panes
        draw_text(cr, self, self.text, 2, 2, h=H - 2)
        for x, w_ in ((W - 74, 26), (W - 46, 28)):
            thin_sunken(cr, x, 2, w_, H - 2)
        self._grip(cr, W - 1, H - 1)
        return True

    def _grip(self, cr, W, H):
        # three diagonal ridges (white, grey, grey) like DFCS_SCROLLSIZEGRIP
        for k in range(3):
            base = 12 - 4 * k
            for j, c in enumerate((HILIGHT, SHADOW, SHADOW)):
                d = base - j
                if d <= 0:
                    continue
                cr.set_source_rgb(*c)
                for t in range(d):
                    cr.rectangle(W - 1 - t, H - 1 - (d - 1 - t), 1, 1)
                cr.fill()


class WordPad:
    def __init__(self, path=None):
        self.path = None
        self.kind = "rtf"          # rtf | txt
        self.dirty = False
        self.undo_stack, self.redo_stack = [], []
        self._last_snap = 0.0
        self._loading = False
        self.find_text, self.find_case, self.find_word = "", False, False
        self.cur = rtf.DEFAULT_FMT      # typing format
        self.ini = load_ini("wordpad")
        self.sec = self.ini["wordpad"]
        self.enc, self.eol = "ansi", "\r\n"
        self.shown = []                   # packages whose contents are open: (mark, file)
        self.pics, self.clip, self.view = rich.Pictures(), rich.Clip(), None
        self.recent = [p for p in (self.sec.get("file%d" % i) for i in range(1, 5)) if p]

        install_css((u"""
        .w2k-wordpad-text { font-family: Arial; font-size: 10pt; }
        .w2k-wordpad-text text { background-color: #ffffff; color: #000000; }
        .w2k-wp-menubar { padding: 0; min-height: 0; }
        .w2k-wp-menubar > menuitem { min-height: 18px; padding-top: 0; padding-bottom: 1px; }
        scrolledwindow.w2k-client-edge, scrolledwindow.w2k-client-edge.frame {
            border-style: solid; border-width: 2px; border-radius: 0; box-shadow: none;
            border-image: -gtk-scaled(url("file://%(share)s/client-edge.png"), url("file://%(share)s/client-edge@2.png")) 2 2 2 2 stretch; }
        /* Win2K drop-down combo: one sunken white field (2px client edge) holding the text and the
           raised 16x17 arrow button; the theme's own rule styles the non-editable "Western" combo */
        combobox.w2k-fmtcombo > box > button cellview { margin: 0 1px 2px 0; }
        button.w2k-dlu { min-width: 0; padding: 0 2px; }
        combobox.w2k-fmtcombo * { font-family: "PANELESS MS Shell Dlg", Tahoma; font-size: 8pt; }
        combobox.w2k-fmtcombo > box > entry {
            border: 1px solid; border-right-width: 0; border-radius: 0;
            border-color: #808080 #ffffff #ffffff #808080;
            box-shadow: inset 1px 1px #404040, inset 0 -1px #d4d0c8;
            background-color: #ffffff; margin: 0; padding: 0 0 2px 2px; min-height: 17px; }
        combobox.w2k-fmtcombo > box > entry + button, combobox.w2k-fmtcombo > box > entry + button:checked,
        combobox.w2k-fmtcombo > box > entry + button:active {
            border: 1px solid; border-left-width: 0; border-radius: 0;
            border-color: #808080 #ffffff #ffffff #808080;
            box-shadow: inset -1px -1px #d4d0c8, inset 0 1px #404040;
            background-color: #ffffff; padding: 1px 1px 1px 0; margin: 0; min-width: 16px; min-height: 17px; }
        """ % {"share": SHARE}).encode())
        self.win = app_window("Document - WordPad", ICON, resizable=True)
        self.win.set_icon_name(WIN_ICON)
        filetools.restore_place(self.win, self.sec, 592, 384)
        self.win.connect("delete-event", self.on_close)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(vb)
        self.vb = vb

        self.std = paneless_scheme.glyphs(strip_pixbuf("tb-standard.png"))
        self.fmt = paneless_scheme.glyphs(strip_pixbuf("tb-format.png"))
        self.std_d = disabled_variant(self.std) if self.std else None
        self.fmt_d = disabled_variant(self.fmt) if self.fmt else None

        mb = self.mb = MenuBuilder(self.win)
        bar = mb.build([
            ("_File", [("_New...", "<Control>n", self.new), ("_Open...", "<Control>o", self.open),
                       ("_Save", "<Control>s", self.save), ("Save _As...", None, self.save_as), "-",
                       ("_Print...", "<Control>p", self.print_), ("Print Pre_view", None, self.preview),
                       ("Page Set_up...", None, self.page_setup), "-",
                       ("Recent File", None, None), "-",
                       ("Sen_d...", None, self.send), "-", ("E_xit", None, self.quit)]),
            ("_Edit", [("_Undo", "<Control>z", self.undo), "-",
                       ("Cu_t", "<Control>x", self.cut), ("_Copy", "<Control>c", self.copy),
                       ("_Paste", "<Control>v", self.paste), ("Paste _Special...", None, self.paste_special),
                       ("Cle_ar", "Delete", self.clear), ("Select A_ll", "<Control>a", self.select_all), "-",
                       ("_Find...", "<Control>f", self.find), ("Find _Next", "F3", self.find_next),
                       ("R_eplace...", "<Control>h", self.replace), "-",
                       ("Lin_ks...", None, None), ("Object P_roperties", "<Alt>Return", None),
                       ("_Object", None, self.object_menu)]),
            ("_View", [("check", "_Toolbar", None, lambda on: self.show_band(self.tb_band, on, "toolbar"), True),
                       ("check", "_Format Bar", None, lambda on: self.show_band(self.fmt_band, on, "formatbar"), True),
                       ("check", "_Ruler", None, lambda on: self.show_band(self.ruler, on, "ruler"), True),
                       ("check", "_Status Bar", None, lambda on: self.show_band(self.status, on, "statusbar"), True), "-",
                       ("_Options...", None, self.options)]),
            ("_Insert", [("_Date and Time...", None, self.date_time), ("_Object...", None, self.insert_object)]),
            ("F_ormat", [("_Font...", None, self.font_dialog), ("check", "_Bullet Style", None,
                                                                 lambda on: self.set_bullet(on), False),
                         ("_Paragraph...", None, self.paragraph), ("_Tabs...", None, self.tabs)]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(self.win, "wordpad")), "-",
                       ("_About WordPad", None, lambda: about(self.win, "WordPad", ICON))]),
        ])
        bar.get_style_context().add_class("w2k-wp-menubar")
        self._menu_prompts(bar)
        self.menubar, self.object_item = bar, self.mb.items["Edit"].get_submenu().get_children()[-1]
        self._menus_ready = True
        self.mb.items["Edit"].get_submenu().connect("show", self._edit_menu)
        self.recent_menu()
        vb.pack_start(bar, False, False, 0)

        # ---- Toolbar band
        self.tb_band = Band(30)
        self.btn = {}
        groups = [[("new", 0, "New", self.new), ("open", 1, "Open", self.open), ("save", 2, "Save", self.save)],
                  [("print", 3, "Print", self.print_), ("preview", 4, "Print Preview", self.preview)],
                  [("find", 5, "Find", self.find)],
                  [("cut", 6, "Cut", self.cut), ("copy", 7, "Copy", self.copy), ("paste", 8, "Paste", self.paste),
                   ("undo", 9, "Undo", self.undo)],
                  [("date", 10, "Date/Time", self.date_time)]]
        for gi_, g in enumerate(groups):
            if gi_:
                self.tb_band.gap(8)
            for key, idx, tip, cb in g:
                b = TBButton(self.std, self.std_d, idx, tip, lambda w, cb=cb: cb())
                self.btn[key] = self.tb_band.add_widget(b)
        vb.pack_start(self.tb_band, False, False, 0)

        # ---- Format band
        self.fmt_band = Band(30, pad_left=6, pad_top=3)
        self.font_combo = self._combo(self._font_names(), 160, entry=True)
        self.size_combo = self._combo(SIZES, 50, entry=True)
        self.script_combo = self._combo(SCRIPTS, 120, entry=False)
        self.script_combo.set_active(0)
        for c, gap in ((self.font_combo, 8), (self.size_combo, 8), (self.script_combo, 8)):
            self.fmt_band.add_widget(c.w2k_field)
            self.fmt_band.gap(gap)
        for c, n in ((self.font_combo, "Font"), (self.size_combo, "Font Size"), (self.script_combo, "Font Script")):
            a11y.name(c, n)
        self.font_combo.get_child().connect("activate", lambda e: self.apply_font(e.get_text()))
        self.font_combo.connect("changed", self._font_changed)
        self.size_combo.get_child().connect("activate", lambda e: self.apply_size(e.get_text()))
        self.size_combo.connect("changed", self._size_changed)
        fgroups = [[("bold", 0, "Bold", True), ("italic", 1, "Italic", True), ("underline", 2, "Underline", True),
                    ("color", 3, "Color", False)],
                   [("left", 4, "Align Left", True), ("center", 5, "Center", True), ("right", 6, "Align Right", True)],
                   [("bullets", 7, "Bullets", True)]]
        for gi_, g in enumerate(fgroups):
            if gi_:
                self.fmt_band.gap(8)
            for key, idx, tip, tog in g:
                b = TBButton(self.fmt, self.fmt_d, idx, tip, lambda w, k=key: self.fmt_click(k, w), toggle=tog)
                self.btn[key] = self.fmt_band.add_widget(b)
                b.set_valign(Gtk.Align.START)
                b.set_margin_top(0)
        self.fmt_band.end_pad = 6
        vb.pack_start(self.fmt_band, False, False, 0)

        # ---- Ruler: separated from the format band by the rebar's bottom etched line
        sep = Gtk.DrawingArea()
        sep.set_size_request(-1, 2)
        sep.connect("draw", lambda w, cr: (hline(cr, 0, w.get_allocated_width(), 0, SHADOW),
                                          hline(cr, 0, w.get_allocated_width(), 1, HILIGHT)) and True)
        self.rebar_bottom = sep
        vb.pack_start(sep, False, False, 0)
        self.ruler = Ruler(self)
        vb.pack_start(self.ruler, False, False, 0)

        # ---- text
        self.buf = Gtk.TextBuffer()
        self.tv = Gtk.TextView(buffer=self.buf)
        self.tv.get_style_context().add_class("w2k-wordpad-text")
        self.tv.set_wrap_mode(Gtk.WrapMode.WORD)
        self.tv.set_left_margin(TEXT_INSET)
        self.tv.set_right_margin(4)
        self.tv.set_top_margin(1)
        self.tv.set_accepts_tab(True)
        self.tv.connect_after("draw", self._draw_bullets)
        self.tv.set_tabs(self._tab_array(0, ()))
        self.tv.connect("button-press-event", self._button)
        self.tv.connect("popup-menu", lambda *_: self.context_menu(None) or True)
        self.tv.connect("event-after", self._word_select)
        self.tv.connect("size-allocate", lambda *_: self.wrap_changed())
        self.tv.connect("drag-drop", self._drop_own)
        for n in rich.RTF_TARGETS[:2]:                       # a selection dragged out of the window takes its formats along
            self.buf.get_copy_target_list().add(Gdk.Atom.intern(n, False), 0, 0x5254)
        self.tv.connect("drag-data-get", self._drag_rtf)
        filetools.accept_files(self.tv, self._dropped)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_shadow_type(Gtk.ShadowType.NONE)
        sw.get_style_context().add_class("w2k-client-edge")
        sw.add(self.tv)
        self.sw = sw
        vb.pack_start(sw, True, True, 0)
        self.status = StatusBar()
        vb.pack_start(self.status, False, False, 0)

        self.buf.connect("insert-text", self._before_insert)
        self.buf.connect_after("insert-text", self._after_insert)
        self.buf.connect("delete-range", self._before_delete)
        self.buf.connect("changed", self._changed)
        self.buf.connect("mark-set", self._mark_set)
        self.tv.connect("key-press-event", self._key)
        self.tags = {}
        self._pending_insert = None

        self.win.show_all()
        self.format_options()
        self._sync_ui()
        if path:
            self.load(path)
        else:
            self.update_title()
        self.tv.grab_focus()

    # ------------------------------------------------------------ UI helpers
    def _combo(self, items, width, entry):
        c = Gtk.ComboBoxText.new_with_entry() if entry else Gtk.ComboBoxText()
        for it in items:
            c.append_text(it)
        c.set_size_request(width, 21)
        c.set_valign(Gtk.Align.START)
        c.get_style_context().add_class("w2k-fmtcombo")
        c.w2k_field = c
        if entry:
            e = c.get_child()
            e.set_width_chars(1)
            e.set_has_frame(True)
        else:                                                      # 21 px high like the other two, its text 2 px higher
            for cell in c.get_cells():
                cell.set_property("ypad", 0); cell.set_property("xpad", 0)
        c.set_focus_on_click(False)
        return c

    def _font_names(self):
        fams = self.win.get_pango_context().list_families()
        names = sorted({f.get_name() for f in fams if not f.get_name().startswith("PANELESS ")}, key=str.lower)
        return names

    def _menu_prompts(self, bar):
        for label, item in self.mb.items.items():
            p = PROMPT.get(label)
            if p:
                item.connect("select", lambda w, p=p: self.status.set_text(p))
                item.connect("deselect", lambda w: self.status.set_text(READY))
        for top in bar.get_children():
            sub = top.get_submenu()
            if sub:
                sub.connect("deactivate", lambda *a: self.status.set_text(READY))

    # what Options keeps for each kind of document
    def section(self):
        ext = os.path.splitext(self.path or "")[1].lower()
        return "Text" if self.kind != "rtf" else "Word" if ext in (".doc", ".docx") else "Write" if ext == ".wri" else "Rich Text"

    def opt(self, fmt, key):
        return self.sec.getint(fmt.replace(" ", "").lower() + key, fallback=1)

    def set_opt(self, fmt, key, v):
        self.sec[fmt.replace(" ", "").lower() + key] = str(int(v))

    def _edit_menu(self, m):
        m.connect("hide", lambda *_: self.mb.items["Paste"].set_sensitive(True)) if not self._edit_hook else None      # for Ctrl+V
        self._edit_hook = True
        has = rich.offers(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD))
        self.mb.items["Paste"].set_sensitive(bool(has))
        self.mb.items["Paste Special..."].set_sensitive(bool(has))

    def format_options(self):
        """Show the bars and the word wrap this kind of document is set to."""
        fmt = self.section()
        for key, label in (("toolbar", "Toolbar"), ("formatbar", "Format Bar"), ("ruler", "Ruler"), ("statusbar", "Status Bar")):
            on = bool(self.opt(fmt, key))
            self.mb.items[label].set_active(on)
            self.show_band({"toolbar": self.tb_band, "formatbar": self.fmt_band, "ruler": self.ruler, "statusbar": self.status}[key], on)
        self.wrap = self.opt(fmt, "wrap")
        self.tv.set_wrap_mode(Gtk.WrapMode.NONE if self.wrap == 0 else Gtk.WrapMode.WORD_CHAR)
        self.sw.set_policy(Gtk.PolicyType.AUTOMATIC if self.wrap == 0 else Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.wrap_changed()

    wrap, right_edge, _edit_hook = 1, 4, False

    def wrap_changed(self):
        """Wrap to ruler: the text is as wide as on paper (or as the window, when that is narrower)."""
        edge_ = 4
        if self.wrap == 2:
            edge_ = max(4, self.tv.get_allocated_width() - TEXT_INSET - int(self.text_width() * TWPX))
        if edge_ != self.right_edge:
            self.right_edge = edge_
            self.tv.set_right_margin(edge_)
            for n, t in self.tags.items():
                if n.startswith("ind:"):
                    t.set_property("right-margin", edge_ + int(int(n.split(":")[3]) * TWPX))

    def unit(self):
        return UNITS[max(0, min(3, self.sec.getint("units", fallback=0)))]

    def text_width(self):
        """Width between the margins of the page, in twips."""
        ps = self.page()
        return int(round(ps.get_page_width(Gtk.Unit.POINTS) * 20))

    page_setup_obj = None

    def page(self):
        if self.page_setup_obj is None:
            ps = self.page_setup_obj = Gtk.PageSetup()
            for k, d in (("left", 1800), ("right", 1800), ("top", 1440), ("bottom", 1440)):
                getattr(ps, "set_%s_margin" % k)(self.sec.getint("margin" + k, fallback=d) / 20, Gtk.Unit.POINTS)
        return self.page_setup_obj

    def show_band(self, w, on, key=None):
        if key:
            self.set_opt(self.section(), key, on)
        w.set_visible(on)
        if w in (self.tb_band, self.fmt_band):
            self.rebar_bottom.set_visible(self.tb_band.get_visible() or self.fmt_band.get_visible())

    def text_origin_x(self):
        """x of ruler 0 in ruler coordinates = left of text (client edge + inset)."""
        try:
            a = self.sw.get_allocation()
            ra = self.ruler.get_allocation()
            return a.x - ra.x + 2 + TEXT_INSET
        except Exception:
            return 2 + TEXT_INSET

    def current_pf(self):
        return self.para_fmt(self.buf.get_iter_at_mark(self.buf.get_insert()))

    def current_indent_px(self):
        pf = self.current_pf()
        return int(pf[2] * TWPX), int(pf[3] * TWPX)

    @staticmethod
    def _tab_array(start, tabs):
        """Tab stops in pixels from where the paragraph starts: its own ones, then one every 1/2 inch."""
        stops = [t - start for t in tabs if t > start]
        last = max(tabs, default=start)
        n = max(last, start) // 720 + 1
        stops += [(n + k) * 720 - start for k in range(max(2, 44 - n))]
        ta = Pango.TabArray.new(len(stops), True)
        for k, t in enumerate(stops):
            ta.set_tab(k, Pango.TabAlign.LEFT, int(round(t * TWPX)))
        return ta

    # ------------------------------------------------------------ tags
    def tag(self, name):
        t = self.tags.get(name)
        if t:
            return t
        kind, _, val = name.partition(":")
        props = {}
        if kind == "fam":
            props["family"] = val
        elif kind == "size":
            props["size-points"] = float(val)
        elif kind == "bold":
            props["weight"] = Pango.Weight.BOLD
        elif kind == "italic":
            props["style"] = Pango.Style.ITALIC
        elif kind == "underline":
            props["underline"] = Pango.Underline.SINGLE
        elif kind == "strike":
            props["strikethrough"] = True
        elif kind == "fg":
            c = Gdk.RGBA()
            c.parse(val)
            props["foreground-rgba"] = c
        elif kind == "align":
            props["justification"] = {"center": Gtk.Justification.CENTER, "right": Gtk.Justification.RIGHT,
                                      "justify": Gtk.Justification.FILL}[val]
        elif kind == "ind":
            li, fi, ri, tabs, hang = val.split(":")
            li, fi, ri = int(li), int(fi), int(ri)
            tabs = tuple(int(t) for t in tabs.split(",") if t)
            if hang == "b" and fi < 0:                     # after a bullet the first line starts at the left indent, too
                start, fi = li, 0
            else:
                start = li + min(fi, 0)
                if fi < 0:
                    tabs = tuple(sorted(set(tabs + (li,))))
            props["left-margin"] = max(0, TEXT_INSET + int(start * TWPX))
            props["indent"] = int(fi * TWPX)
            props["right-margin"] = self.right_edge + int(ri * TWPX)
            props["tabs"] = self._tab_array(start, tabs)
        t = self.buf.create_tag(name, **props)
        self.tags[name] = t
        return t

    def char_tags(self, f):
        names = ["fam:" + f.font, "size:%g" % f.size]
        if f.bold:
            names.append("bold")
        if f.italic:
            names.append("italic")
        if f.underline:
            names.append("underline")
        if f.strike:
            names.append("strike")
        if f.color:
            names.append("fg:#%02x%02x%02x" % f.color)
        return [self.tag(n) for n in names]

    def fmt_at(self, it):
        """Character format at iter (of the character before it, like RichEdit's insertion format)."""
        i = it.copy()
        if not i.starts_line():
            i.backward_char()
        font, size, b, ital, u, s, col = self.cur.font, self.cur.size, False, False, False, False, None
        have_font = have_size = False
        for t in i.get_tags():
            n = t.get_property("name") or ""
            if n.startswith("fam:"):
                font, have_font = n[4:], True
            elif n.startswith("size:"):
                size, have_size = float(n[5:]), True
            elif n == "bold":
                b = True
            elif n == "italic":
                ital = True
            elif n == "underline":
                u = True
            elif n == "strike":
                s = True
            elif n.startswith("fg:#"):
                h = n[4:]
                col = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        if self.buf.get_char_count() == 0 or (not have_font and not have_size and i.equal(it)):
            return self.cur
        return rtf.Fmt(font, size, b, ital, u, s, col)

    _tail_pf = None

    def para_fmt(self, it):
        align, bullet, li, fi, ri, tabs = PF0
        i = it.copy()
        i.set_line_offset(0)
        if i.is_end() and self._tail_pf:
            # an empty last paragraph has no characters to carry tags
            return self._tail_pf
        for t in i.get_tags():
            n = t.get_property("name") or ""
            if n.startswith("align:"):
                align = n[6:]
            elif n == "bullet":
                bullet = True
            elif n.startswith("ind:"):
                a, b, c, d = n[4:].split(":")[:4]
                li, fi, ri, tabs = int(a), int(b), int(c), tuple(int(t) for t in d.split(",") if t)
        return align, bullet, li, fi, ri, tabs

    def set_para_fmt(self, start_line, end_line, **ch):
        """ch: any of align, bullet, li, fi, ri, tabs; the rest stays as each paragraph has it."""
        for ln in range(start_line, end_line + 1):
            s = self.buf.get_iter_at_line(ln)
            e = s.copy()
            if not e.ends_line():
                e.forward_to_line_end()
            e.forward_char()            # include the paragraph mark
            old = dict(zip(("align", "bullet", "li", "fi", "ri", "tabs"), self.para_fmt(s)))
            align, bullet, li, fi, ri, tabs = pf = tuple({**old, **ch}.values())
            if s.equal(e):
                self._tail_pf = pf
                continue
            for n, t in self.tags.items():
                if n == "bullet" or n.startswith(("align:", "ind:")):
                    self.buf.remove_tag(t, s, e)
            if align != "left":
                self.buf.apply_tag(self.tag("align:" + align), s, e)
            if bullet:
                self.buf.apply_tag(self.tag("bullet"), s, e)
            if li or fi or ri or tabs:
                self.buf.apply_tag(self.tag("ind:%d:%d:%d:%s:%s" % (li, fi, ri, ",".join(map(str, tabs)), "b" if bullet else "")), s, e)

    def format_paras(self, snap=True, **ch):
        a, b = self._sel_lines()
        if snap:
            self._snapshot("format", a, b)
        self.set_para_fmt(a, b, **ch)
        self.dirty = True
        self.tv.queue_draw()
        self._sync_ui()

    def snapshot_paras(self):
        self._snapshot("format", *self._sel_lines())

    # ------------------------------------------------------------ editing hooks
    def _before_insert(self, buf, it, text, n):
        if self._loading:
            return
        self._snapshot("typing" if len(text) == 1 else "insert", it.get_line(), it.get_line())
        self._pending_insert = (it.get_offset(), self.para_fmt(it))

    def _after_insert(self, buf, it, text, n):
        if self._loading or self._pending_insert is None:
            return
        start_off, pf = self._pending_insert
        self._pending_insert = None
        s = buf.get_iter_at_offset(start_off)
        e = it.copy()
        # pasted/typed text takes the typing format
        buf.remove_all_tags(s, e)
        for t in self.char_tags(self.cur):
            buf.apply_tag(t, s, e)
        # new paragraphs inherit the paragraph format of the one they were split from
        if pf != PF0 or self._tail_pf:
            self.set_para_fmt(s.get_line(), e.get_line(), **dict(zip(("align", "bullet", "li", "fi", "ri", "tabs"), pf)))

    def _before_delete(self, buf, s, e):
        if not self._loading:
            self._snapshot("delete", s.get_line(), e.get_line())

    def _changed(self, buf):
        if not self._loading and not self.dirty:
            self.dirty = True
        self._sync_edit_buttons()

    def _mark_set(self, buf, it, mark):
        if mark is buf.get_insert() and not self._loading:
            self.cur = self.fmt_at(it)
            self._sync_ui()

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_F1:
            help_topics(self.win, "wordpad")
            return True
        st = ev.state & Gtk.accelerator_get_default_mod_mask()
        if st == Gdk.ModifierType.CONTROL_MASK:
            k = Gdk.keyval_to_lower(ev.keyval)
            m = {Gdk.KEY_b: "bold", Gdk.KEY_i: "italic", Gdk.KEY_u: "underline", Gdk.KEY_l: "left",
                 Gdk.KEY_e: "center", Gdk.KEY_r: "right"}
            if k in m:
                b = self.btn[m[k]]
                if b.toggle and m[k] in ("bold", "italic", "underline"):
                    b.set_checked(not b.checked)              # draws it too: with "b.checked =" the button stayed up after Ctrl+B
                self.fmt_click(m[k], b)
                return True
            if k == Gdk.KEY_y:
                self.redo()
                return True
        return False

    # ------------------------------------------------------------ undo
    # One step is the paragraphs a change was about to touch, as they were: (first line, paragraphs, lines in the document,
    # cursor, kind). So a step costs as much as the change, not as much as the document.
    def _step(self, a, b, kind):
        n = self.buf.get_line_count()
        a, b = max(0, min(a, n - 1)), max(0, min(b, n - 1))
        return a, self.to_doc(a, b).paras, n, self.buf.get_iter_at_mark(self.buf.get_insert()).get_offset(), kind

    _hold = False

    def _snapshot(self, kind, a=0, b=1 << 30):
        if self._hold:
            return
        now = time.monotonic()
        if kind in ("typing", "delete") and self.undo_stack and now - self._last_snap < 1.5:
            first, paras, total, _c, k = self.undo_stack[-1]
            if k == kind and first <= a and b < first + len(paras) + self.buf.get_line_count() - total:
                self._last_snap = now
                self.redo_stack.clear()
                return
        self._last_snap = now
        self.undo_stack.append(self._step(a, b, kind))
        del self.undo_stack[:-100]
        self.redo_stack.clear()

    def _swap(self, src, dst):
        if not src:
            return
        first, paras, total, cur, kind = src.pop()
        last = first + len(paras) + self.buf.get_line_count() - total - 1
        dst.append(self._step(first, last, kind))
        self._loading = True
        try:
            s = self.buf.get_iter_at_line(first)
            e = self.buf.get_iter_at_line(last)
            if not e.ends_line():
                e.forward_to_line_end()
            at_end = e.is_end()
            self.buf.delete(s, e)
            self._put_paras(self.buf.get_iter_at_line(first).get_offset(), paras)
            if at_end and not paras[-1].runs:
                p = paras[-1]
                self._tail_pf = (p.align, p.bullet, p.li, p.fi, p.ri, p.tabs)
        finally:
            self._loading = False
        self.buf.place_cursor(self.buf.get_iter_at_offset(min(cur, self.buf.get_char_count())))
        self.tv.scroll_mark_onscreen(self.buf.get_insert())
        self.dirty, self._last_snap = True, 0
        self._sync_ui()

    def undo(self):
        self._swap(self.undo_stack, self.redo_stack)

    def redo(self):
        self._swap(self.redo_stack, self.undo_stack)

    # ------------------------------------------------------------ document <-> buffer
    def to_doc(self, a=0, b=1 << 30, start=None, end=None):
        """The paragraphs a..b, or the text between two iters."""
        doc = rtf.Document()
        doc.paras = []
        if start is not None:
            a, b = start.get_line(), end.get_line()
        for ln in range(a, min(b, self.buf.get_line_count() - 1) + 1):
            s = self.buf.get_iter_at_line(ln)
            e = s.copy()
            if not e.ends_line():
                e.forward_to_line_end()
            p = rtf.Para(*self.para_fmt(s))
            if start is not None:
                s, e = (start if ln == a else s), (end if ln == b else e)
            i = s.copy()
            while i.compare(e) < 0:
                j = i.copy()
                if not j.forward_to_tag_toggle(None) or j.compare(e) > 0:
                    j = e.copy()
                f = self._fmt_of(i)
                text = self.buf.get_slice(i, j, True)
                at = i.get_offset()
                for k, part in enumerate(re.split("(\ufffc)", text)):
                    if k % 2:
                        pb = self.buf.get_iter_at_offset(at).get_pixbuf()
                        if pb is not None:
                            p.add(self.pics.pic(pb), f)
                    else:
                        p.add(part, f)
                    at += len(part)
                i = j
            doc.paras.append(p)
        if not doc.paras:
            doc.paras.append(rtf.Para())
        return doc

    def _fmt_of(self, i):
        font, size, b, ital, u, s, col = rtf.DEFAULT_FMT
        for t in i.get_tags():
            n = t.get_property("name") or ""
            if n.startswith("fam:"):
                font = n[4:]
            elif n.startswith("size:"):
                size = float(n[5:])
            elif n == "bold":
                b = True
            elif n == "italic":
                ital = True
            elif n == "underline":
                u = True
            elif n == "strike":
                s = True
            elif n.startswith("fg:#"):
                h = n[4:]
                col = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        return rtf.Fmt(font, size, b, ital, u, s, col)

    def _put(self, off, text, f):
        """Insert one run; returns the offset after it."""
        it = self.buf.get_iter_at_offset(off)
        if isinstance(text, rtf.Pic):
            self.buf.insert_pixbuf(it, self.pics.pixbuf(text))
            a, b = self.buf.get_iter_at_offset(off), self.buf.get_iter_at_offset(off + 1)
            for t in self.char_tags(f):
                self.buf.apply_tag(t, a, b)
        else:
            self.buf.insert_with_tags(it, text, *self.char_tags(f))
        return off + len(text)

    def _put_paras(self, off, paras, keep=None):
        """Insert paragraphs at off (the last one gets no paragraph mark). keep: paragraph format for the first one."""
        for idx, p in enumerate(paras):
            ln = self.buf.get_iter_at_offset(off).get_line()
            for text, f in p.runs:
                off = self._put(off, text, f)
            if idx < len(paras) - 1:
                off = self._put(off, "\n", p.runs[-1][1] if p.runs else self.cur)
            pf = keep if keep and idx == 0 else (p.align, p.bullet, p.li, p.fi, p.ri, p.tabs)
            if pf != PF0 or keep:
                self.set_para_fmt(ln, ln, **dict(zip(("align", "bullet", "li", "fi", "ri", "tabs"), pf)))
        return off

    def from_doc(self, doc):
        self._loading = True
        try:
            self.buf.set_text("")
            self._tail_pf = None
            self._put_paras(0, doc.paras)
            if doc.paras and doc.paras[0].runs:
                self.cur = doc.paras[0].runs[0][1]
            self.buf.place_cursor(self.buf.get_start_iter())
        finally:
            self._loading = False

    def insert_doc(self, doc):
        """Put a piece of formatted text in place of the selection."""
        sel = self.buf.get_selection_bounds()
        it = self.buf.get_iter_at_mark(self.buf.get_insert())
        s, e = sel or (it, it)
        self._snapshot("insert", s.get_line(), e.get_line())
        self._loading = True
        try:
            if sel:
                self.buf.delete(s, e)
            it = self.buf.get_iter_at_mark(self.buf.get_insert())
            here = self.para_fmt(it)
            rest = here if not it.ends_line() or it.starts_line() else None
            fresh = it.starts_line() and it.ends_line() and here == PF0
            off = self._put_paras(it.get_offset(), doc.paras, None if fresh else here)
            if rest and len(doc.paras) > 1:                # what followed the cursor keeps its own paragraph format
                ln = self.buf.get_iter_at_offset(off).get_line()
                if doc.paras[-1].runs == [] or not self.buf.get_iter_at_offset(off).ends_line():
                    self.set_para_fmt(ln, ln, **dict(zip(("align", "bullet", "li", "fi", "ri", "tabs"), rest)))
        finally:
            self._loading = False
        self.buf.place_cursor(self.buf.get_iter_at_offset(off))
        self.tv.scroll_mark_onscreen(self.buf.get_insert())
        self.dirty = True
        self._sync_ui()

    # ------------------------------------------------------------ format actions
    def _selection_or_none(self):
        b = self.buf.get_selection_bounds()
        return b if b else None

    def apply_char(self, **changes):
        sel = self._selection_or_none()
        if not sel:
            self.cur = self.cur._replace(**changes)
            self._sync_ui()
            return
        s, e = sel
        self._snapshot("format", s.get_line(), e.get_line())
        so, eo = s.get_offset(), e.get_offset()
        i = so
        # walk runs so each keeps its other attributes
        while i < eo:
            it = self.buf.get_iter_at_offset(i)
            j = it.copy()
            if not j.forward_to_tag_toggle(None) or j.get_offset() > eo:
                j = self.buf.get_iter_at_offset(eo)
            f = self._fmt_of(it)._replace(**changes)
            jo = j.get_offset()
            a, b = self.buf.get_iter_at_offset(i), self.buf.get_iter_at_offset(jo)
            for n, t in list(self.tags.items()):
                if n.split(":")[0] in ("fam", "size", "bold", "italic", "underline", "strike", "fg"):
                    self.buf.remove_tag(t, a, b)
            for t in self.char_tags(f):
                a, b = self.buf.get_iter_at_offset(i), self.buf.get_iter_at_offset(jo)
                self.buf.apply_tag(t, a, b)
            i = jo if jo > i else i + 1
        self.cur = self.cur._replace(**changes)
        self.dirty = True
        self._sync_ui()

    def apply_font(self, name):
        name = (name or "").strip()
        if name:
            self.apply_char(font=name)
        self.tv.grab_focus()

    def apply_size(self, text):
        try:
            v = float(text)
        except (TypeError, ValueError):
            message(self.win, APP, "The number must be between 1 and 1638.", "warning")
            return
        if not 1 <= v <= 1638:
            message(self.win, APP, "The number must be between 1 and 1638.", "warning")
            return
        self.apply_char(size=v)
        self.tv.grab_focus()

    def _font_changed(self, c):
        if self._syncing:
            return
        if c.get_active() >= 0:
            self.apply_font(c.get_active_text())

    def _size_changed(self, c):
        if self._syncing:
            return
        if c.get_active() >= 0:
            self.apply_size(c.get_active_text())

    _syncing = False

    def _sel_lines(self):
        sel = self.buf.get_selection_bounds()
        if sel:
            return sel[0].get_line(), sel[1].get_line()
        ln = self.buf.get_iter_at_mark(self.buf.get_insert()).get_line()
        return ln, ln

    def fmt_click(self, key, w):
        if key == "bold":
            self.apply_char(bold=w.checked)
        elif key == "italic":
            self.apply_char(italic=w.checked)
        elif key == "underline":
            self.apply_char(underline=w.checked)
        elif key == "color":
            self.color_menu(w)
        elif key in ("left", "center", "right"):
            self.format_paras(align=key)
        elif key == "bullets":
            self.set_bullet(w.checked)
        self.tv.grab_focus()

    def set_bullet(self, on):
        if self._syncing:
            return
        _a, was, li, fi, _r, _t = self.current_pf()
        if on != was:
            start = li + fi
            self.format_paras(bullet=on, li=start + BULLET if on else start, fi=-BULLET if on else 0)

    def color_menu(self, w):
        m = Gtk.Menu()
        for name, c in COLORS:
            it = Gtk.MenuItem()
            box = Gtk.Box(spacing=6)
            sw = Gtk.DrawingArea()
            sw.set_size_request(24, 12)

            def draw_sw(da, cr, c=c):
                fill(cr, 0, 0, 24, 12, BLACK)
                rgb = (c[0] / 255, c[1] / 255, c[2] / 255) if c else (0, 0, 0)
                fill(cr, 1, 1, 22, 10, rgb)
                return True
            sw.connect("draw", draw_sw)
            box.pack_start(sw, False, False, 0)
            box.pack_start(Gtk.Label(label=name, xalign=0), True, True, 0)
            it.add(box)
            it.connect("activate", lambda _i, c=c: self.apply_char(color=c))
            m.append(it)
        m.show_all()
        m.attach_to_widget(w, None)
        popup_at(m, w, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def _sync_ui(self):
        if not hasattr(self, "btn"):
            return
        self._syncing = True
        try:
            f = self.cur
            self.btn["bold"].set_checked(f.bold)
            self.btn["italic"].set_checked(f.italic)
            self.btn["underline"].set_checked(f.underline)
            it = self.buf.get_iter_at_mark(self.buf.get_insert()) if hasattr(self, "buf") else None
            align, bullet = ("left", False)
            if it is not None:
                align, bullet = self.para_fmt(it)[:2]
            for k in ("left", "center", "right"):
                self.btn[k].set_checked(align == k)
            self.btn["bullets"].set_checked(bullet)
            bs = self.mb.items.get("Bullet Style")
            if bs is not None:
                bs.set_active(bullet)
            fe = self.font_combo.get_child()
            if fe.get_text() != f.font:
                fe.set_text(f.font)
            se = self.size_combo.get_child()
            s = "%g" % f.size
            if se.get_text() != s:
                se.set_text(s)
        finally:
            self._syncing = False
        if hasattr(self, "ruler"):
            self.ruler.queue_draw()
        self._sync_edit_buttons()

    def _sync_edit_buttons(self):
        if not hasattr(self, "buf"):
            return
        has_sel = bool(self.buf.get_selection_bounds())
        self.btn["cut"].set_enabled(has_sel)
        self.btn["copy"].set_enabled(has_sel)
        self.btn["undo"].set_enabled(bool(self.undo_stack))
        for k in ("Cut", "Copy", "Clear"):
            if k in self.mb.items:
                self.mb.items[k].set_sensitive(has_sel)
        if "Undo" in self.mb.items:
            self.mb.items["Undo"].set_sensitive(bool(self.undo_stack))
        ob = self.mb.items.get("Object")
        if ob is not None and getattr(self, "_menus_ready", False):
            pic = self.selected_picture()
            ob = self.object_item
            name, verbs = self.object_verbs(pic)
            if (name, len(verbs)) != self._verbs:
                self._verbs = (name, len(verbs))
                ob.set_label(name + " _Object" if name else "_Object")
                ob.set_submenu(self.mb.menu([(t, None, cb) for t, cb in verbs]) if len(verbs) > 1 else None)
                if len(verbs) > 1:
                    ob.get_submenu().show_all()
            ob.set_sensitive(bool(verbs))

    def _draw_bullets(self, tv, cr):
        win = tv.get_window(Gtk.TextWindowType.TEXT)
        if win is None or "bullet" not in self.tags:
            return False
        if not Gtk.cairo_should_draw_window(cr, win):
            pass
        vis = tv.get_visible_rect()
        it, _ = tv.get_line_at_y(vis.y)
        end_y = vis.y + vis.height
        bt = self.tags["bullet"]
        while True:
            if it.has_tag(bt):
                r = tv.get_iter_location(it)
                f = self._fmt_of(it) if not it.ends_line() else self.cur
                pf = self.para_fmt(it)
                x, y = tv.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, TEXT_INSET + int((pf[2] + pf[3]) * TWPX), r.y)
                lay = tv.create_pango_layout("•")
                fd = Pango.FontDescription.from_string("Arial")
                fd.set_size(int(f.size * Pango.SCALE))
                lay.set_font_description(fd)
                cr.set_source_rgb(0, 0, 0)
                cr.move_to(x, y)
                PangoCairo.show_layout(cr, lay)
            if not it.forward_line():
                break
            if tv.get_iter_location(it).y > end_y:
                break
        return False

    # ------------------------------------------------------------ files
    def update_title(self):
        name = os.path.basename(self.path) if self.path else "Document"
        # Explorer default: hide known extensions
        if self.path and os.path.splitext(name)[1].lower() in (".rtf", ".txt", ".doc", ".wri"):
            name = os.path.splitext(name)[0]
        self.win.set_title("%s - WordPad" % name)

    def maybe_save(self):
        if not self.dirty:
            return True
        name = os.path.basename(self.path) if self.path else "Document"
        r = message(self.win, APP, "Save changes to %s?" % name, "warning", ("Yes", "No", "Cancel"))
        if r == "Yes":
            return self.save()
        return r == "No"

    def new(self):
        d = DluDialog(self.win, "New", 185, 112)
        d.label("New document type:", 7, 7, 111, 8)
        tv = d.listbox(["Word 6 Document", "Rich Text Document", "Text Document", "Unicode Text Document"],
                       7, 17, 114, 87, selected=1)
        d.button("OK", 127, 17, 50, 14, Gtk.ResponseType.OK, default=True)
        d.button("Cancel", 127, 34, 50, 14, Gtk.ResponseType.CANCEL)
        r = d.run_modal()
        row = selected_row(tv)
        d.destroy()
        if r != Gtk.ResponseType.OK or not self.maybe_save():
            return
        self._loading = True
        self.buf.set_text("")
        self._loading = False
        self.path = None
        self.kind = {0: "rtf", 1: "rtf", 2: "txt", 3: "utxt"}.get(row, "rtf")
        self.enc, self.eol, self._tail_pf = "utf-16-le" if self.kind == "utxt" else "ansi", "\r\n", None
        self.word_source = self.lossy = False
        self.cur = rtf.DEFAULT_FMT if self.kind == "rtf" else rtf.DEFAULT_FMT._replace(font="Courier New")
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.dirty = False
        self.update_title()
        self.format_options()
        self._sync_ui()

    SAVE_TYPES = [("Word for Windows 6.0 (*.doc)", ["*.doc"]), ("Rich Text Format (*.rtf)", ["*.rtf"]),
                  ("Text Documents (*.txt)", ["*.txt"]), ("Text Documents - MS-DOS Format (*.txt)", ["*.txt"]),
                  ("Unicode Text Documents (*.txt)", ["*.txt"])]
    OPEN_TYPES = [("Word for Windows (*.doc)", ["*.doc", "*.docx"]), ("Windows Write (*.wri)", ["*.wri"]),
                  ("Rich Text Format (*.rtf)", ["*.rtf"]), ("Text Documents (*.txt)", ["*.txt"]), ("All Documents (*.*)", ["*"])]

    def open(self):
        if not self.maybe_save():
            return
        ext = os.path.splitext(self.path or "")[1].lower()
        a = filetools.file_dialog(self.win, False, self.OPEN_TYPES, folder=self.path and os.path.dirname(self.path),
                                  current={".rtf": 2, ".txt": 3, ".wri": 1}.get(ext, 0))
        if a:
            self.load(a.path)

    # ---- recently used files (File menu, the last four)
    def recent_menu(self):
        m = self.mb.items["File"].get_submenu()
        for w in getattr(self, "recent_items", ()):
            w.destroy()
        ph = self.mb.items["Recent File"]
        ph.set_visible(not self.recent)
        ph.set_no_show_all(bool(self.recent))
        at, self.recent_items = m.get_children().index(ph), []
        here = os.path.dirname(self.path or "") or os.getcwd()
        for k, p in enumerate(self.recent):
            name = os.path.basename(p) if os.path.dirname(p) == here else p.replace(GLib.get_home_dir() + "/", "", 1)
            if len(name) > 40:
                name = name[:12] + "..." + name[-25:]
            it = Gtk.MenuItem.new_with_mnemonic("_%d %s" % (k + 1, name.replace("_", "__")))
            it.connect("activate", lambda _i, p=p: self.open_recent(p))
            it.connect("select", lambda *_: self.status.set_text("Opens this document"))
            it.connect("deselect", lambda *_: self.status.set_text(READY))
            m.insert(it, at + k)
            it.show()
            self.recent_items.append(it)

    def open_recent(self, p):
        if self.maybe_save() and not self.load(p):
            self.recent.remove(p)
            self.recent_menu()

    def used(self, p):
        ini = load_ini("wordpad")                          # another WordPad may have written it meanwhile
        old = [q for q in (ini["wordpad"].get("file%d" % i) for i in range(1, 5)) if q]
        self.recent = ([p] + [q for q in old if q != p])[:4]
        for i, q in enumerate(self.recent):
            ini["wordpad"]["file%d" % (i + 1)] = q
        try:
            save_ini("wordpad", ini)
        except OSError:
            pass
        self.recent_menu()

    def _dropped(self, path):
        """A picture dropped on the text goes into it, any other file is opened."""
        if self.kind == "rtf" and GdkPixbuf.Pixbuf.get_file_info(path)[0] is not None:
            self.insert_picture_file(path)
        elif self.maybe_save():
            self.load(path)

    def load(self, fn):
        ext = os.path.splitext(fn)[1].lower()
        converted = lossy = False
        try:
            with open(fn, "rb") as fh:
                data = fh.read()
        except OSError as e:
            message(self.win, APP, "Unable to open %s.\n%s" % (filetools.shown_path(fn), e.strerror), "warning")
            return False
        try:
            if data[:5] == b"{\\rtf":
                doc = rtf.parse(data)
                kind = "rtf"
                # rtf.py reads past these; a plain Save would delete them from the file
                lossy = re.search(rb"\\(shp|trowd|footnote|header[lrf]?|footer[lrf]?)(?![a-z])", data) is not None
            elif ext in CONVERT_EXT or data[:4] in (b"\xd0\xcf\x11\xe0", b"PK\x03\x04") or data[:2] in (b"\x31\xbe", b"\x32\xbe"):
                conv = self._convert(fn)
                if conv is None:
                    message(self.win, APP, "Can not load %s files.\n\nMicrosoft Word is not installed."
                            % ext.lstrip(".").upper(), "warning")
                    return False
                doc = rtf.parse(conv)
                kind = "rtf"
                converted = True
            else:
                doc, kind = None, None
        except Exception as e:  # noqa: BLE001
            message(self.win, APP, "An unexpected error occurred while loading the document.  It may appear "
                    "truncated.\n\n%s" % e, "warning")
            return False
        self.enc, self.eol, self._tail_pf = "ansi", "\r\n", None
        if doc is None:
            text, self.enc, self.eol = filetools.decode_text(data)
            kind = "utxt" if self.enc.startswith("utf-16") else "txt"
            text = text.replace("\0", " ").replace("\ufffc", " ")
            self.cur = rtf.DEFAULT_FMT._replace(font="Courier New")
            self._loading = True
            self.buf.set_text("")
            self.buf.insert_with_tags(self.buf.get_start_iter(), text, *self.char_tags(self.cur))
            self.buf.place_cursor(self.buf.get_start_iter())
            self._loading = False
        else:
            self.from_doc(doc)
        if doc is not None and doc.paras and doc.paras[0].runs:
            self.cur = doc.paras[0].runs[0][1]
        self.path = os.path.abspath(fn)
        self.kind = kind
        self.word_source = converted        # any converted format (.htm too): never written back as RTF
        self.lossy = lossy
        self.dirty = False
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.update_title()
        self.format_options()
        self._sync_ui()
        self.used(self.path)
        try:
            Gtk.RecentManager.get_default().add_item(GLib.filename_to_uri(self.path, None))
        except Exception:  # noqa: BLE001
            pass
        return True

    def _convert(self, fn):
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if not soffice:
            return None
        out = tempfile.mkdtemp(prefix="paneless-wordpad-")
        prof = "file://" + os.path.join(out, "profile")
        self.win.get_window().set_cursor(Gdk.Cursor.new_from_name(self.win.get_display(), "wait"))
        while Gtk.events_pending():
            Gtk.main_iteration()
        try:
            subprocess.run([soffice, "-env:UserInstallation=" + prof, "--headless", "--convert-to", "rtf",
                            "--outdir", out, fn], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=120, check=False)
            res = os.path.join(out, os.path.splitext(os.path.basename(fn))[0] + ".rtf")
            if os.path.exists(res):
                with open(res, "rb") as fh:
                    return fh.read()
            return None
        except (OSError, subprocess.TimeoutExpired):
            return None
        finally:
            self.win.get_window().set_cursor(None)
            shutil.rmtree(out, ignore_errors=True)

    def save(self):
        if not self.path or getattr(self, "word_source", False):
            if getattr(self, "word_source", False) and self.path:
                r = message(self.win, APP, "WordPad cannot save documents created by Word 97.  Would you like "
                            "to save in a different format?", "warning", ("Yes", "No"))
                if r != "Yes":
                    return False
            return self.save_as()
        if getattr(self, "lossy", False):
            r = message(self.win, APP, "This document contains tables, page headers or other items that WordPad "
                        "cannot save.  They will be lost.\n\nWould you like to save it under a different name?", "warning",
                        ("Yes", "No", "Cancel"))
            if r == "Yes":
                return self.save_as()
            if r != "No":
                return False
            self.lossy = False
        return self._write(self.path, self.kind)

    def save_as(self):
        kind_idx = {"rtf": 1, "txt": 2, "dos": 3, "utxt": 4}.get(self.kind, 1)
        if self.section() == "Word" and not getattr(self, "word_source", False):
            kind_idx = 0
        base = os.path.splitext(os.path.basename(self.path))[0] if self.path else "Document"
        a = filetools.file_dialog(self.win, True, self.SAVE_TYPES, folder=self.path and os.path.dirname(self.path),
                                  name=base + (".doc", ".rtf", ".txt", ".txt", ".txt")[kind_idx], current=kind_idx)
        if a is None:
            return False
        fn, kind = a.path, ("rtf", "rtf", "txt", "dos", "utxt")[a.index]
        if kind != "rtf" and self.kind == "rtf" and self._has_formatting():
            r = message(self.win, APP, "You are about to save the document in a Text-Only format, which will "
                        "remove all formatting. Are you sure you want to do this?", "warning", ("Yes", "No"))
            if r != "Yes":
                return False
        if not os.path.splitext(fn)[1]:
            fn += ".doc" if a.index == 0 else ".rtf" if kind == "rtf" else ".txt"
            # the dialog asked about the name without the extension
            if os.path.exists(fn) and message(self.win, APP, "%s already exists.\nDo you want to replace it?"
                                              % fn, "warning", ("Yes", "No"), "No") != "Yes":
                return False
        if self._write(fn, kind):
            self.path, self.kind, self.word_source, self.lossy = fn, kind, False, False
            self.update_title()
            self.format_options()
            self.used(fn)
            return True
        return False

    def _has_formatting(self):
        doc = self.to_doc()
        for p in doc.paras:
            if (p.align, p.bullet, p.li, p.fi, p.ri, p.tabs) != PF0:
                return True
            for t, f in p.runs:
                if isinstance(t, rtf.Pic) or f.bold or f.italic or f.underline or f.color:
                    return True
        return False

    def _write(self, fn, kind):
        try:
            if kind == "rtf":
                data = rtf.write(self.to_doc()).encode("latin-1", "replace")
            else:
                text = self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), True)
                if kind != self.kind:
                    self.enc, self.eol = {"utxt": "utf-16-le"}.get(kind, "ansi"), "\r\n"
                if kind == "dos":
                    data = text.replace("\n", "\r\n").encode("cp437", "replace")
                else:
                    data = filetools.encode_text(text, self.enc, self.eol)
            filetools.write_file(fn, data)
        except PermissionError:
            message(self.win, APP, "Unable to write to %s.\nThe file is read-only or in use, or you do not have permission to "
                    "change it." % filetools.shown_path(fn), "warning")
            return False
        except OSError as e:
            message(self.win, APP, "Unable to write to %s.\n%s" % (filetools.shown_path(fn), e.strerror), "warning")
            return False
        self.dirty = False
        return True

    # ------------------------------------------------------------ printing
    def _pages(self, new_layout):
        """Lay the document out for paper, in points. new_layout() makes a Pango layout at 72 dpi. Returns one list per page of
        (kind, x, y, thing): a layout line at its base line, a picture, or a bullet's layout."""
        ps = self.page()
        PT = Gtk.Unit.POINTS
        W, H = ps.get_page_width(PT), ps.get_page_height(PT)
        x0, y0 = ps.get_left_margin(PT), ps.get_top_margin(PT)
        pages, y = [[]], 0.0
        plain = self.kind != "rtf"
        for p in self.to_doc().paras:
            lay = new_layout()
            at, text, pics = Pango.AttrList(), b"", {}

            def add(a, i, j):
                a.start_index, a.end_index = i, j
                at.insert(a)
            for t, f in p.runs:
                i, text = len(text), text + (t.encode("utf-8", "replace"))
                j = len(text)
                if isinstance(t, rtf.Pic):
                    pb = self.pics.pixbuf(t)
                    w, h = pb.get_width() * .75, pb.get_height() * .75
                    k = min(1, W / w, H / h)
                    r = Pango.Rectangle()
                    r.x, r.y, r.width, r.height = 0, int(-h * k * Pango.SCALE), int(w * k * Pango.SCALE), int(h * k * Pango.SCALE)
                    add(Pango.attr_shape_new(r, r), i, j)
                    pics[i] = (self.pics.image(t) or pb, w * k, h * k)
                    continue
                fd = Pango.FontDescription()
                fd.set_family(f.font)
                fd.set_size(int(f.size * Pango.SCALE))
                fd.set_weight(Pango.Weight.BOLD if f.bold else Pango.Weight.NORMAL)
                fd.set_style(Pango.Style.ITALIC if f.italic else Pango.Style.NORMAL)
                add(Pango.attr_font_desc_new(fd), i, j)
                if f.underline:
                    add(Pango.attr_underline_new(Pango.Underline.SINGLE), i, j)
                if f.strike:
                    add(Pango.attr_strikethrough_new(True), i, j)
                if f.color:
                    add(Pango.attr_foreground_new(*(c * 257 for c in f.color)), i, j)
            f = p.runs[0][1] if p.runs else self.cur
            fd = Pango.FontDescription()
            fd.set_family(f.font)
            fd.set_size(int(f.size * Pango.SCALE))
            lay.set_font_description(fd)
            li, fi, ri, tabs = p.li / 20, p.fi / 20, p.ri / 20, p.tabs
            if p.bullet and fi < 0:
                start, ind = li, 0
            else:
                start, ind = li + min(fi, 0), fi
                if fi < 0:
                    tabs = tuple(sorted(set(tabs + (p.li,))))
            ta = self._tab_array(int(start * 20), tabs)
            tp = Pango.TabArray.new(ta.get_size(), False)
            for k in range(ta.get_size()):
                tp.set_tab(k, Pango.TabAlign.LEFT, int(ta.get_tab(k)[1] * .75 * Pango.SCALE))
            lay.set_tabs(tp)
            lay.set_width(int(max(36, W - start - ri) * Pango.SCALE))
            lay.set_indent(int(ind * Pango.SCALE))
            lay.set_wrap(Pango.WrapMode.WORD_CHAR)
            lay.set_alignment({"center": Pango.Alignment.CENTER, "right": Pango.Alignment.RIGHT}.get(p.align, Pango.Alignment.LEFT))
            lay.set_justify(p.align == "justify")
            lay.set_text(text.decode("utf-8", "replace"), -1)
            lay.set_attributes(at)
            it, first = lay.get_iter(), True
            while True:
                line = it.get_line_readonly()
                _ink, log = it.get_line_extents()
                h, base = log.height / Pango.SCALE, (it.get_baseline() - log.y) / Pango.SCALE
                if y + h > H + .01 and pages[-1]:
                    pages.append([])
                    y = 0.0
                if first and p.bullet:
                    b = new_layout()
                    bd = fd.copy()
                    bd.set_family("Arial")
                    b.set_font_description(bd)
                    b.set_text("\u2022", -1)
                    pages[-1].append(("text", x0 + li + min(fi, 0), y0 + y + base - b.get_baseline() / Pango.SCALE, b))
                pages[-1].append(("line", x0 + start + log.x / Pango.SCALE, y0 + y + base, (line, lay)))
                for i, (pb, w, ph) in pics.items():
                    if line.start_index <= i < line.start_index + line.length:
                        px = lay.index_to_pos(i).x / Pango.SCALE
                        pages[-1].append(("pic", x0 + start + px, y0 + y + base - ph, (pb, w, ph)))
                y, first = y + h, False
                if not it.next_line():
                    break
            if plain:
                continue
        return pages

    @staticmethod
    def _draw_page(cr, items):
        for kind, x, y, th in items:
            cr.save()
            cr.set_source_rgb(0, 0, 0)
            cr.move_to(x, y)
            if kind == "line":
                PangoCairo.show_layout_line(cr, th[0])
            elif kind == "text":
                PangoCairo.show_layout(cr, th)
            else:
                pb, w, h = th
                cr.translate(x, y)
                cr.scale(w / pb.get_width(), h / pb.get_height())
                Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
                cr.paint()
            cr.restore()

    def _print_op(self):
        op = Gtk.PrintOperation()
        op.set_job_name(self.win.get_title())
        op.set_default_page_setup(self.page())
        op.set_use_full_page(True)
        op.set_unit(Gtk.Unit.POINTS)
        st = {}

        def begin(op, ctx):
            st["pages"] = self._pages(ctx.create_pango_layout)
            op.set_n_pages(len(st["pages"]))
        op.connect("begin-print", begin)
        op.connect("draw-page", lambda op, ctx, n: self._draw_page(ctx.get_cairo_context(), st["pages"][n]))
        return op

    def print_(self):
        try:
            self._print_op().run(Gtk.PrintOperationAction.PRINT_DIALOG, self.win)
        except GLib.Error as e:
            message(self.win, APP, str(e), "warning")

    def preview(self):
        from w2k.preview import Preview
        if self.view:
            return
        cr = cairo.Context(cairo.PDFSurface(None, 10, 10))
        pc = PangoCairo.create_context(cr)
        PangoCairo.context_set_resolution(pc, 72)
        fo = cairo.FontOptions()
        fo.set_hint_metrics(cairo.HINT_METRICS_OFF)
        fo.set_hint_style(cairo.HINT_STYLE_NONE)
        PangoCairo.context_set_font_options(pc, fo)
        pages = self._pages(lambda: Pango.Layout.new(pc))

        def closed():
            self.view = None
            self.format_options()
            self.tv.grab_focus()

        def go():
            self.view.close()
            self.print_()
        self.view = Preview(self.win, self.vb, [lambda cr, p=p: self._draw_page(cr, p) for p in pages], self.page(), go,
                            keep=(self.status,), show=self.status.set_text, closed=closed)

    def page_setup(self):
        ps = Gtk.print_run_page_setup_dialog(self.win, self.page(), Gtk.PrintSettings())
        if ps:
            self.page_setup_obj = ps
            for k in ("left", "right", "top", "bottom"):
                self.sec["margin" + k] = str(int(round(getattr(ps, "get_%s_margin" % k)(Gtk.Unit.POINTS) * 20)))
            self.wrap_changed()
            self.ruler.queue_draw()

    def send(self):
        if not self.path or self.dirty:
            if not self.save():
                return
        try:
            subprocess.Popen(["xdg-email", "--attach", self.path])
        except OSError:
            message(self.win, APP, "An error occurred while sending the document.", "warning")

    # ------------------------------------------------------------ edit
    def cut(self):
        if self.buf.get_has_selection():
            self.copy()
            self.buf.delete_selection(True, True)

    def copy(self):
        sel = self.buf.get_selection_bounds()
        if not sel:
            return
        doc = self.to_doc(start=sel[0], end=sel[1])
        pic = self.selected_picture()
        self.clip.put(rtf.write(doc, True), doc.plain_text(), self.pics.image(pic) or self.pics.pixbuf(pic) if pic is not None else None)

    def paste(self, how=None):
        """how: "rtf", "image" or "text"; else the best the Clipboard has."""
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        has = rich.offers(cb)
        for k in ([how] if how else ["rtf", "files", "wave", "text", "image"]):
            if k not in has or (k in ("image", "files", "wave") and self.kind != "rtf"):
                continue
            if k == "files":
                files = [f for f in rich.read_files(cb) if os.path.isfile(f)]
                for f in files:
                    self.insert_file(f)
                if files:
                    return
                continue
            if k == "wave":
                d = rich.read_wave(cb)
                if d is not None and len(d) <= ole.LIMIT:
                    self.insert_raw(ole.group(ole.Obj("SoundRec", "Wave Sound.wav", "Wave Sound", d)))
                    return
                continue
            if k == "text" or self.kind != "rtf":
                text = cb.wait_for_text()
                if text:
                    self.buf.begin_user_action()
                    self.buf.delete_selection(True, True)
                    self.buf.insert_at_cursor(text.replace("\r\n", "\n").replace("\ufffc", ""))
                    self.buf.end_user_action()
                    self.tv.scroll_mark_onscreen(self.buf.get_insert())
                    return
            elif k == "rtf":
                doc = rich.read_rtf(cb)
                if doc is not None:
                    self.insert_doc(doc)
                    return
            else:
                pb = cb.wait_for_image()
                if pb is not None:
                    self.insert_picture(pb)
                    return

    def paste_special(self):
        has = rich.offers(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD))
        kinds = [(k, t) for k, t in (("files", "Package"), ("wave", "Wave Sound"), ("rtf", "Rich Text (RTF)"), ("text", "Unformatted Text"), ("image", "Device Independent Bitmap"))
                 if k in has and (self.kind == "rtf" or k == "text")]
        if not kinds:
            self.win.get_display().beep()
            return
        from w2k.res import dialog
        what = {"rtf": "formatted text", "text": "text without any formatting", "image": "a picture"}
        d = dialog(self.win, "oledlg", 1003)
        p = d.page
        for cid in (506, 507, 508, 501, 509, 99):          # linking and icons need an OLE server; the program hides them
            p.hide(cid)
        p.text(502, "Unknown Source" if "image" not in has else "Bitmap Image")
        lst = Gtk.ListStore(str)
        for _k, t in kinds:
            lst.append([t])
        tv = Gtk.TreeView(model=lst)
        tv.set_headers_visible(False)
        tv.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=0))
        box = p.w[505]
        for c in (box.get_children() if isinstance(box, Gtk.Container) else ()):
            box.remove(c)
        if isinstance(box, Gtk.ScrolledWindow):
            box.add(tv)
        else:
            c = p.ctrl[505]
            sw = Gtk.ScrolledWindow()
            sw.set_shadow_type(Gtk.ShadowType.IN)
            sw.add(tv)
            x, y, w, h = c.px()
            p.hide(505)
            sw.set_size_request(w, h)
            p.put(sw, x, y)
        sel = tv.get_selection()

        def show(*_):
            i = selected_row(tv)
            if i is not None:
                k, t = kinds[i]
                p.text(510, "Inserts the contents of the clipboard into your document as %s." % what[k] if k in what else
                       "Inserts the contents of the clipboard into your document so that you may activate it using %s." % (
                           "Sound Recorder" if k == "wave" else "the program which created it"))
        sel.connect("changed", show)
        sel.select_path(Gtk.TreePath(0))
        tv.connect("row-activated", lambda *_: d.response(Gtk.ResponseType.OK))
        d.show_all()
        show()
        r, i = d.run(), selected_row(tv)
        d.destroy()
        if r == Gtk.ResponseType.OK and i is not None:
            self.paste(kinds[i][0])

    # ------------------------------------------------------------ pictures
    def selected_picture(self):
        sel = self.buf.get_selection_bounds()
        if sel and sel[1].get_offset() - sel[0].get_offset() == 1:
            pb = sel[0].get_pixbuf()
            if pb is not None:
                return self.pics.pic(pb)
        return None

    def insert_picture(self, pb):
        doc = rtf.Document()
        doc.paras[0].add(rtf.Pic(rich.encode(pb)), self.cur)
        self.insert_doc(doc)

    def insert_picture_file(self, path):
        try:
            self.insert_picture(GdkPixbuf.Pixbuf.new_from_file(path).apply_embedded_orientation())
            return True
        except GLib.Error:
            message(self.win, APP, "Unable to open %s.\nThe picture is damaged or of a type that WordPad does not know." % filetools.shown_path(path), "warning")
            return False

    # ------------------------------------------------------------ objects
    _verbs = ("", 0)

    def insert_raw(self, raw):
        doc = rtf.Document()
        doc.paras[0].add(rtf.Pic(raw), self.cur)
        self.insert_doc(doc)

    def insert_file(self, path, parent=None):
        """A picture as a picture, a sound as a sound, every other file as a package"""
        if GdkPixbuf.Pixbuf.get_file_info(path)[0] is not None:
            return self.insert_picture_file(path)
        try:
            self.insert_raw(ole.group(ole.from_file(path)))
            return True
        except ole.TooLarge:
            message(parent or self.win, "Insert Object", "%s is too large to be put into a document." % filetools.shown_path(path), "warning")
        except OSError:
            message(parent or self.win, "Insert Object", "Unable to open file %s. Access denied." % filetools.shown_path(path), "warning")
        return False

    def object_verbs(self, pic):
        """(the name of its type, [(menu text, what it does)]); the first is what a double click does"""
        if pic is None:
            return "", []
        cls = re.search(r"\\objclass\s+([^{}\\]*)", pic.raw[:4096]) if pic.raw.startswith("{\\object") else None
        if not pic.raw.startswith("{\\object") or cls and re.match(r"PBrush|Paint\.Picture", cls.group(1)):
            return "Bitmap Image", [("_Edit", self.edit_picture)]
        kind = ole.KINDS.get(cls.group(1).strip().lower()) if cls else None
        if kind == "Package":
            return kind, [("Activate _Contents", self.open_object), ("_Edit Package", self.edit_package)]
        if kind == "Wave Sound":
            return kind, [("_Play", self.open_object), ("_Edit", self.edit_sound)]
        return "", [("_Object", self.open_object)]

    def object_menu(self):
        """Edit > ... Object; with a submenu GTK calls this when that opens"""
        if self._verbs[1] < 2:
            self.open_object()

    def open_object(self):
        pic = self.selected_picture()
        name = self.object_verbs(pic)[0]
        if name == "Bitmap Image":
            self.edit_picture()
            return
        obj = ole.read(pic.raw) if pic is not None else None
        if obj is None:
            if pic is not None:
                message(self.win, APP, "The server application, source file, or item cannot be found.\nMake sure the application is properly installed, "
                        "and that it has not been deleted, moved, renamed, or corrupted.", "warning")
            return
        sel = self.buf.get_selection_bounds()
        if obj.kind == "Wave Sound":
            self.run_with(["paneless-sndrec32", "/play", "/close"], obj, None)
            return
        for mark, path in self.shown:                      # it is open already: the same file, with what was changed in it
            if not mark.get_deleted() and self.buf.get_iter_at_mark(mark).equal(sel[0]) and os.path.exists(path):
                subprocess.Popen(["xdg-open", path], start_new_session=True)
                return
        if ole.is_program(obj) and message(
                self.win, APP, "%s in this document is a program or contains commands.\nIt may contain viruses or do other harm to your computer. "
                "Open it only\nif you are certain that it comes from a trustworthy source.\n\nDo you want to open it?" % obj.name, "warning",
                ("Yes", "No"), "No") != "Yes":
            return
        self.run_with(["xdg-open"], obj, self.buf.create_mark(None, sel[0], True))

    def edit_sound(self):
        obj = ole.read(self.selected_picture().raw)
        if obj is not None:
            self.run_with(["paneless-sndrec32"], obj, self.buf.create_mark(None, self.buf.get_selection_bounds()[0], True))

    def run_with(self, cmd, obj, mark):
        """Opens the contents with a program. With a mark, what is saved there comes into the document as long as WordPad runs"""
        path = None
        try:
            path = ole.lay_out(obj)
            proc = subprocess.Popen(cmd + [path], start_new_session=True)
        except OSError:
            if path:
                shutil.rmtree(os.path.dirname(path), ignore_errors=True)
            message(self.win, APP, "Failed to launch server application.", "warning")
            return
        if mark is None:                                   # only shown: gone when the program ends
            GLib.timeout_add(500, lambda: proc.poll() is None or bool(shutil.rmtree(os.path.dirname(path), ignore_errors=True)))
            return
        if cmd == ["xdg-open"]:                            # it ends at once; /tmp is emptied when the computer starts
            self.shown.append((mark, path))
            GLib.child_watch_add(GLib.PRIORITY_DEFAULT, proc.pid, lambda *_: None)
            alive = lambda: not mark.get_deleted()
        else:
            alive = lambda: proc.poll() is None

        def changed():
            with open(path, "rb") as f:
                d = f.read(ole.LIMIT + 1)
            if d == obj.data or len(d) > ole.LIMIT:
                return
            now = ole.read(self.object_at(mark) or "")
            if now is None or now.name != obj.name:
                return
            now.data = obj.data = d
            self.replace_at(mark, ole.write(now, ole.picture_of(self.object_at(mark))))
        self.follow(path, changed, alive, mark, cmd != ["xdg-open"])

    def follow(self, path, changed, alive, mark, clean):
        """Looks at a file twice a second; changed() is called when it was written and has been left alone since"""
        last = [self._stamp(path), None]

        def look():
            now = self._stamp(path)
            if now is not None and now != last[0]:
                if now == last[1] or not alive():
                    last[0] = now
                    try:
                        changed()
                    except OSError:
                        pass
                last[1] = now
            if alive():
                return True
            if mark is not None and not mark.get_deleted():
                self.buf.delete_mark(mark)
            if clean:
                shutil.rmtree(os.path.dirname(path), ignore_errors=True)
            return False
        GLib.timeout_add(500, look)

    @staticmethod
    def _stamp(path):
        try:
            s = os.stat(path)
            return s.st_mtime_ns, s.st_size, s.st_ino
        except OSError:
            return None

    def object_at(self, mark):
        pb = self.buf.get_iter_at_mark(mark).get_pixbuf()
        return self.pics.pic(pb).raw if pb is not None else None

    def replace_at(self, mark, raw):
        """The object at the mark, or at the place of the mark when there is none yet"""
        it = self.buf.get_iter_at_mark(mark)
        if it.get_pixbuf() is not None:
            e = it.copy()
            e.forward_char()
            self.buf.select_range(it, e)
        else:
            self.buf.place_cursor(it)
        self.insert_raw(raw)

    def edit_package(self, new=False):
        """Object Packager with the package; File > Update brings it back"""
        pic = None if new else self.selected_picture()
        at = self.buf.get_selection_bounds() or (self.buf.get_iter_at_mark(self.buf.get_insert()),)
        mark = self.buf.create_mark(None, at[0], True)
        folder = tempfile.mkdtemp(prefix="paneless-package-")
        path = os.path.join(folder, "object")
        with open(path, "w", encoding="latin-1") as f:
            f.write(pic.raw if pic is not None else "")
        name = os.path.basename(self.path) if self.path else "Document"
        try:
            proc = subprocess.Popen(["paneless-packager", "--object", path, name])
        except OSError:
            shutil.rmtree(folder, ignore_errors=True)
            message(self.win, APP, "Failed to launch server application.", "warning")
            return

        def changed():
            with open(path, encoding="latin-1") as f:
                raw = f.read()
            if ole.read(raw) is not None:
                self.replace_at(mark, raw)
        self.follow(path, changed, lambda: proc.poll() is None, mark, True)

    def new_sound(self):
        from w2k.sndwave import Sound
        import io
        b = io.BytesIO()
        b.close = lambda: None                             # wave closes what it writes to
        Sound(22050, 1).write(b)
        at = self.buf.get_selection_bounds() or (self.buf.get_iter_at_mark(self.buf.get_insert()),)
        off = at[0].get_offset()
        self.insert_raw(ole.group(ole.Obj("SoundRec", "Wave Sound.wav", "Wave Sound", b.getvalue())))
        s = self.buf.get_iter_at_offset(off)
        e = s.copy()
        e.forward_char()
        self.buf.select_range(s, e)
        self.edit_sound()

    def edit_picture(self):
        """Open the selected picture in Paint; what is saved there appears here."""
        pic = self.selected_picture()
        img = self.pics.image(pic) if pic is not None else None
        if img is None:
            return
        sel = self.buf.get_selection_bounds()
        self.paint(img, self.buf.create_mark(None, sel[0], True))

    def paint(self, img, mark):
        folder = tempfile.mkdtemp(prefix="paneless-wordpad-")
        path = os.path.join(folder, "Bitmap Image in WordPad.bmp")
        img.savev(path, "bmp", [], [])
        stamp = [os.stat(path).st_mtime_ns]
        try:
            proc = subprocess.Popen(["paneless-mspaint", path])
        except OSError:
            shutil.rmtree(folder, ignore_errors=True)
            message(self.win, APP, "Failed to launch server application.", "warning")
            return

        def look():
            try:
                now = os.stat(path).st_mtime_ns
            except OSError:
                now = stamp[0]
            if now != stamp[0]:
                stamp[0] = now
                try:
                    pb = GdkPixbuf.Pixbuf.new_from_file(path)
                except GLib.Error:
                    stamp[0] = 0                           # still being written: look again
                    pb = None
                it = self.buf.get_iter_at_mark(mark)
                if pb is not None and it.get_pixbuf() is not None:
                    e = it.copy()
                    e.forward_char()
                    self.buf.select_range(it, e)
                    self.insert_picture(pb)
            if proc.poll() is None:
                return True
            if not mark.get_deleted():
                self.buf.delete_mark(mark)
            shutil.rmtree(folder, ignore_errors=True)
            return False
        GLib.timeout_add(500, look)

    # ------------------------------------------------------------ mouse
    def context_menu(self, ev):
        """WordPad's own right-click menu (menu 152)."""
        m, has = Gtk.Menu(), self.buf.get_has_selection()
        name, verbs = self.object_verbs(self.selected_picture())
        extra = ()
        if len(verbs) > 1:
            extra = (None, (name + " _Object", verbs, True))
        elif verbs:
            extra = (None, ("_Edit Bitmap Image Object" if name else "_Object", verbs[0][1], True))
        for e in ((("Cu_t", self.cut, has), ("_Copy", self.copy, has), ("_Paste", self.paste, True), None,
                   ("_Font...", self.font_dialog, True), ("_Bullet Style", None, True), ("P_aragraph...", self.paragraph, True))
                  + extra):
            if e is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            if e[1] is None:
                it = Gtk.CheckMenuItem.new_with_mnemonic(e[0])
                it.set_active(self.current_pf()[1])
                it.connect("toggled", lambda w: self.set_bullet(w.get_active()))
            else:
                it = Gtk.MenuItem.new_with_mnemonic(e[0])
                if isinstance(e[1], list):
                    it.set_submenu(self.mb.menu([(t, None, cb) for t, cb in e[1]]))
                else:
                    it.connect("activate", lambda _i, cb=e[1]: cb())
            it.set_sensitive(e[2])
            m.append(it)
        m.attach_to_widget(self.vb, None)            # not to the text: its font would come along
        m.show_all()
        if ev is not None:
            m.popup_at_pointer(ev)
        else:
            popup_at(m, self.tv, Gdk.Gravity.CENTER, Gdk.Gravity.NORTH_WEST, None)

    anchor = None

    def _button(self, _w, ev):
        if ev.window != self.tv.get_window(Gtk.TextWindowType.TEXT):
            return False
        x, y = self.tv.window_to_buffer_coords(Gtk.TextWindowType.TEXT, int(ev.x), int(ev.y))
        it = self.tv.get_iter_at_location(x, y)
        it = it[1] if isinstance(it, tuple) else it
        self.anchor = None
        if ev.button == 3:
            sel = self.buf.get_selection_bounds()
            if it.get_pixbuf() is not None:
                e = it.copy()
                e.forward_char()
                self.buf.select_range(it, e)
            elif not sel or not it.in_range(*sel):
                self.buf.place_cursor(it)
            self.context_menu(ev)
            return True
        if ev.button == 1 and it.get_pixbuf() is not None and not self.buf.get_has_selection():
            r = self.tv.get_iter_location(it)
            if r.x <= x < r.x + r.width and ev.type == Gdk.EventType.BUTTON_PRESS:
                e = it.copy()
                e.forward_char()
                self.buf.select_range(it, e)               # a click on a picture selects it
                self.tv.grab_focus()
                return True
        if ev.button == 1 and ev.type == Gdk.EventType.DOUBLE_BUTTON_PRESS and self.selected_picture() is not None:
            self.open_object()
            return True
        if ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS and not ev.state & Gdk.ModifierType.SHIFT_MASK:
            sel = self.buf.get_selection_bounds()              # pressed on the selection: it will be dragged, not drawn anew
            self.anchor = None if sel and it.in_range(*sel) else it.get_offset()
        return False

    def _word_select(self, _w, ev):
        """Options > Automatic word selection: a selection drawn over more than one word grows by whole words."""
        if ev.type != Gdk.EventType.MOTION_NOTIFY or self.anchor is None or not self.sec.getint("wordsel", fallback=1):
            return
        st = ev.get_state()
        st = st[1] if isinstance(st, tuple) else st
        sel = self.buf.get_selection_bounds()
        if not st & Gdk.ModifierType.BUTTON1_MASK or not sel:
            return
        a = self.buf.get_iter_at_offset(self.anchor)
        i = self.buf.get_iter_at_mark(self.buf.get_insert())
        lo, hi = (a, i) if a.compare(i) <= 0 else (i, a)
        if not re.search(r"\S\s+\S", self.buf.get_slice(lo, hi, True)):
            if self.buf.get_iter_at_mark(self.buf.get_selection_bound()).get_offset() != self.anchor:
                self.buf.move_mark(self.buf.get_selection_bound(), a)
            return
        if lo.inside_word() and not lo.starts_word():
            lo.backward_word_start()
        if hi.inside_word() and not hi.starts_word():
            hi.forward_word_end()
            while hi.get_char() == " " and hi.forward_char():
                pass
        if a.compare(i) <= 0:
            self.buf.select_range(hi, lo)
        else:
            self.buf.select_range(lo, hi)

    def _drag_rtf(self, w, _ctx, sd, info, _t):
        sel = self.buf.get_selection_bounds()
        if info == 0x5254 and sel:
            w.stop_emission_by_name("drag-data-get")
            sd.set(sd.get_target(), 8, rtf.write(self.to_doc(start=sel[0], end=sel[1]), True).encode("latin-1", "replace"))

    def _drop_own(self, w, ctx, x, y, t):
        """Text dragged inside the document keeps its formats and pictures."""
        if Gtk.drag_get_source_widget(ctx) is not w:
            return False
        w.stop_emission_by_name("drag-drop")
        sel = self.buf.get_selection_bounds()
        bx, by = w.window_to_buffer_coords(Gtk.TextWindowType.WIDGET, x, y)
        it = w.get_iter_at_location(bx, by)
        it = it[1] if isinstance(it, tuple) else it
        if sel and not (it.compare(sel[0]) >= 0 and it.compare(sel[1]) <= 0):
            doc = self.to_doc(start=sel[0], end=sel[1])
            a, b, to = sel[0].get_offset(), sel[1].get_offset(), it.get_offset()
            self._snapshot("insert", min(sel[0].get_line(), it.get_line()), max(sel[1].get_line(), it.get_line()))
            self._hold = True
            try:
                if ctx.get_selected_action() != Gdk.DragAction.COPY:
                    self.buf.delete(sel[0], sel[1])
                    if to > a:
                        to -= b - a
                self.buf.place_cursor(self.buf.get_iter_at_offset(to))
                self.insert_doc(doc)
            finally:
                self._hold = False
        Gtk.drag_finish(ctx, True, False, t)
        return True

    def clear(self):
        self.buf.delete_selection(True, True)

    def select_all(self):
        self.buf.select_range(self.buf.get_start_iter(), self.buf.get_end_iter())

    def _search(self, text, start, case, word):
        flags = Gtk.TextSearchFlags.TEXT_ONLY
        if not case:
            flags |= Gtk.TextSearchFlags.CASE_INSENSITIVE
        it = start
        while True:
            r = it.forward_search(text, flags, None)
            if not r:
                return None
            s, e = r
            if not word or ((s.starts_word() or s.is_start()) and (e.ends_word() or e.is_end())):
                return s, e
            it = e

    def find(self):
        d = DluDialog(self.win, "Find", 236, 62)
        e = d.entry(47, 7, 128, 12, self.find_text)
        d.label("Fi_nd what:", 4, 8, 42, 8, e)
        cw = d.check("Match _whole word only", 4, 26, 100, 12, self.find_word)
        cc = d.check("Match _case", 4, 42, 64, 12, self.find_case)

        def go():
            self.find_text, self.find_word, self.find_case = e.get_text(), cw.get_active(), cc.get_active()
            self.find_next()
        d.button("_Find Next", 182, 5, 50, 14, default=True, cb=go)
        d.button("Cancel", 182, 23, 50, 14, Gtk.ResponseType.CANCEL)
        d.set_modal(False)
        d.show_all()
        d.connect("response", lambda dd, r: dd.destroy())

    def find_next(self):
        if not self.find_text:
            self.find()
            return
        ins = self.buf.get_iter_at_mark(self.buf.get_selection_bound())
        sel = self.buf.get_selection_bounds()
        start = sel[1] if sel else self.buf.get_iter_at_mark(self.buf.get_insert())
        r = self._search(self.find_text, start, self.find_case, self.find_word)
        if r is None:
            message(self.win, APP, "WordPad has finished searching the document.", "info")
            return False
        self.buf.select_range(r[0], r[1])
        self.tv.scroll_to_iter(r[0], 0.1, False, 0, 0)
        return True

    def replace(self):
        d = DluDialog(self.win, "Replace", 230, 94)
        e1 = d.entry(54, 7, 114, 12, self.find_text)
        d.label("Fi_nd what:", 4, 9, 48, 8, e1)
        e2 = d.entry(54, 24, 114, 12, "")
        d.label("Re_place with:", 4, 26, 48, 8, e2)
        cw = d.check("Match _whole word only", 5, 46, 104, 12, self.find_word)
        cc = d.check("Match _case", 5, 62, 59, 12, self.find_case)

        def sync():
            self.find_text, self.find_word, self.find_case = e1.get_text(), cw.get_active(), cc.get_active()

        def nxt():
            sync()
            self.find_next()

        def rep():
            sync()
            sel = self.buf.get_selection_bounds()
            if sel:
                t = self.buf.get_text(sel[0], sel[1], False)
                if (t == self.find_text) if self.find_case else (t.lower() == self.find_text.lower()):
                    self.buf.begin_user_action()
                    self.buf.delete(sel[0], sel[1])
                    self.buf.insert_at_cursor(e2.get_text())
                    self.buf.end_user_action()
            self.find_next()

        def rep_all():
            sync()
            if not self.find_text:
                return
            self._snapshot("format")
            self._hold = True
            it = self.buf.get_start_iter()
            n = 0
            while True:
                r = self._search(self.find_text, it, self.find_case, self.find_word)
                if not r:
                    break
                m = self.buf.create_mark(None, r[1], False)
                self.buf.delete(r[0], r[1])
                self.buf.insert(r[0], e2.get_text())
                it = self.buf.get_iter_at_mark(m)
                self.buf.delete_mark(m)
                n += 1
            self._hold = False
            message(self.win, APP, "WordPad has finished searching the document.", "info")

        d.button("_Find Next", 174, 4, 50, 14, default=True, cb=nxt)
        d.button("_Replace", 174, 21, 50, 14, cb=rep)
        d.button("Replace _All", 174, 38, 50, 14, cb=rep_all)
        d.button("Cancel", 174, 55, 50, 14, Gtk.ResponseType.CANCEL)
        d.set_modal(False)
        d.show_all()
        d.connect("response", lambda dd, r: dd.destroy())

    # ------------------------------------------------------------ insert / format dialogs
    def date_time(self):
        now = time.localtime()
        fmts = ["%#m/%#d/%Y", "%#m/%#d/%y", "%m/%d/%y", "%m/%d/%Y", "%y/%m/%d", "%Y-%m-%d", "%d-%b-%y",
                "%A, %B %d, %Y", "%B %d, %Y", "%A, %d %B, %Y", "%d %B, %Y", "%#I:%M:%S %p", "%I:%M:%S %p",
                "%#H:%M:%S", "%H:%M:%S"]
        items = []
        for f in fmts:
            f2 = f.replace("%#", "%-")
            s = time.strftime(f2, now)
            if s not in items:
                items.append(s)
        d = DluDialog(self.win, "Date and Time", 185, 112)
        d.label("_Available formats:", 7, 7, 111, 8)
        tv = d.listbox(items, 7, 17, 113, 87)
        d.button("OK", 127, 17, 50, 14, Gtk.ResponseType.OK, default=True)
        d.button("Cancel", 127, 34, 50, 14, Gtk.ResponseType.CANCEL)
        r = d.run_modal()
        row = selected_row(tv)
        d.destroy()
        if r == Gtk.ResponseType.OK and row is not None:
            self.buf.delete_selection(True, True)
            self.buf.insert_at_cursor(items[row])

    def insert_object(self):
        if self.kind != "rtf":
            self.win.get_display().beep()
            return
        from w2k.res import dialog
        d = dialog(self.win, "oledlg", 1000)
        p = d.page
        for cid in (2114, 2116, 2115, 2104, 2110, 2105, 2102, 2113, 99):
            p.hide(cid)                                    # controls, links and icons need OLE
        lst = Gtk.ListStore(str)
        kinds = [("Bitmap Image", self.new_picture), ("Package", lambda: self.edit_package(True)), ("Wave Sound", self.new_sound)]
        for k in kinds:
            lst.append([k[0]])
        tv = Gtk.TreeView(model=lst)
        tv.set_headers_visible(False)
        tv.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=0))
        tv.get_selection().select_path(Gtk.TreePath(0))
        sw = Gtk.ScrolledWindow()
        sw.set_shadow_type(Gtk.ShadowType.IN)
        sw.add(tv)
        x, y, w, h = p.ctrl[2103].px()
        p.hide(2103)
        sw.set_size_request(w, h)
        p.put(sw, x, y)
        p.w[2111].set_mnemonic_widget(tv)                 # Alt+T
        tv.connect("row-activated", lambda *_: d.response(Gtk.ResponseType.OK))

        def mode(*_):
            new = p.check(2100)
            sw.set_visible(new)
            for cid, on in ((2111, new), (2112, not new), (2107, not new), (2106, not new)):
                p.outer[cid].set_visible(on)
            i = selected_row(tv)
            p.text(2109, "Inserts a new %s object into your document." % kinds[i or 0][0] if new else
                   "Inserts the contents of the file as an object into your document so that you may activate it using the program which created it.")
        tv.get_selection().connect("changed", mode)

        def browse():
            a = filetools.file_dialog(d, False, [("All Files (*.*)", ["*"])], title="Browse")
            if a:
                p.text(2107, a.path)
        p.click(2106, browse)
        p.check(2100, True)
        for cid in (2100, 2101):
            p.w[cid].connect("toggled", mode)
        d.show_all()
        mode()
        while d.run() == Gtk.ResponseType.OK:
            if p.check(2100):
                make = kinds[selected_row(tv) or 0][1]
                d.destroy()
                make()
                return
            path = filetools.real_path(p.text(2107).strip().strip('"'))
            if not path or not os.path.isfile(path):
                message(d, "Insert Object", "File %s does not exist." % p.text(2107).strip(), "warning")
            elif self.insert_file(path, d):
                break
        d.destroy()

    def new_picture(self):
        pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 320, 240)
        pb.fill(0xffffffff)
        at = self.buf.get_selection_bounds() or (self.buf.get_iter_at_mark(self.buf.get_insert()),)
        off = at[0].get_offset()
        self.insert_picture(pb)
        self.paint(pb, self.buf.create_mark(None, self.buf.get_iter_at_offset(off), True))

    def font_dialog(self):
        from w2k import fontdlg
        c = self.cur
        f = fontdlg.choose(self.win, {"Font": c.font, "Size": int(c.size) if c.size == int(c.size) else c.size, "Bold": c.bold,
                                      "Italic": c.italic, "Underline": c.underline, "Strikeout": c.strike,
                                      "TextColor": c.color or (0, 0, 0)})
        if f:
            col = tuple(f["TextColor"])
            self.apply_char(font=f["Font"], size=float(f["Size"]), bold=f["Bold"], italic=f["Italic"], underline=f["Underline"],
                            strike=f["Strikeout"], color=c.color if col == (c.color or (0, 0, 0)) else col)

    def _inch(self, tw):
        """A measurement in the unit set in Options."""
        u = self.unit()
        return ("%.2f" % (tw / u[1])).rstrip("0").rstrip(".") + u[7]

    def _parse_inch(self, s):
        m = re.fullmatch(r"\s*(-?\d*[.,]?\d*)\s*(\"|in|inch|inches|cm|pt|pi)?\s*", s.lower())
        if not m:
            return None
        tpu = {None: self.unit()[1], "cm": 568, "pt": 20, "pi": 240}.get(m.group(2), 1440)
        try:
            return int(round(float(m.group(1).replace(",", ".") or 0) * tpu))
        except ValueError:
            return None

    def paragraph(self):
        it = self.buf.get_iter_at_mark(self.buf.get_insert())
        align, bullet, li, fi, ri, _t = self.para_fmt(it)
        d = DluDialog(self.win, "Paragraph", 185, 112)
        d.group("Indentation", 7, 7, 114, 75)
        e1 = d.entry(52, 19, 60, 14, self._inch(li))
        d.label("_Left:", 13, 21, 29, 8, e1)
        e2 = d.entry(52, 40, 60, 14, self._inch(ri))
        d.label("_Right:", 13, 42, 29, 8, e2)
        e3 = d.entry(52, 60, 60, 14, self._inch(fi))
        d.label("_First line:", 13, 63, 36, 8, e3)
        cb = d.combo(["Left", "Right", "Center"], 52, 89, 60, 45,
                     {"left": 0, "right": 1, "center": 2}.get(align, 0))
        d.label("_Alignment:", 13, 91, 37, 8, cb)
        d.button("OK", 128, 10, 50, 14, Gtk.ResponseType.OK, default=True)
        d.button("Cancel", 128, 27, 50, 14, Gtk.ResponseType.CANCEL)
        r = d.run_modal()
        vals = [self._parse_inch(e.get_text()) for e in (e1, e2, e3)]
        a = ["left", "right", "center"][max(cb.get_active(), 0)]
        d.destroy()
        if r != Gtk.ResponseType.OK:
            return
        if None in vals:
            message(self.win, APP, "This is not a valid measurement.", "warning")
            return
        if vals[0] + min(vals[2], 0) < 0 or vals[0] + max(vals[2], 0) + vals[1] >= self.text_width():
            message(self.win, APP, "This is not a valid measurement.", "warning")
            return
        self.format_paras(align=a, li=vals[0], fi=vals[2], ri=vals[1])

    def tabs(self):
        d = DluDialog(self.win, "Tabs", 186, 119)
        d.group("_Tab stop position", 7, 7, 114, 103)
        e = d.entry(13, 18, 101, 12)
        tv = d.listbox([], 13, 32, 101, 50)
        stops, busy = set(self.current_pf()[5]), []

        def fill_list(pick=None):
            busy.append(1)
            m = tv.get_model()
            m.clear()
            for t in sorted(stops):
                m.append([self._inch(t)])
            if pick in stops:
                tv.get_selection().select_path(Gtk.TreePath(sorted(stops).index(pick)))
            busy.pop()

        def add():
            t = self._parse_inch(e.get_text()) if e.get_text().strip() else 0
            if t is None or t < 0 or t > 31680:
                message(d, APP, "This is not a valid measurement.", "warning")
                return False
            if t and t not in stops and len(stops) >= 32:
                message(d, APP, "Cannot set more than 32 tabs.", "warning")
                return False
            if t:
                stops.add(t)
                fill_list(t)
            return True

        def drop():
            t = self._parse_inch(e.get_text())
            near = next((s for s in stops if t is not None and abs(s - t) < 8), None)
            if near is not None:
                stops.discard(near)
                e.set_text("")
                fill_list()

        def clear_all():
            stops.clear()
            e.set_text("")
            fill_list()

        def picked(*_):
            i = selected_row(tv)
            if i is not None and not busy:
                e.set_text(self._inch(sorted(stops)[i]))
        tv.get_selection().connect("changed", picked)
        d.button("_Set", 13, 87, 48, 14, cb=add)
        d.button("Cl_ear", 66, 87, 48, 14, cb=drop)
        d.button("OK", 128, 10, 50, 14, Gtk.ResponseType.OK, default=True)
        d.button("Cancel", 128, 27, 50, 14, Gtk.ResponseType.CANCEL)
        d.button("Clear A_ll", 128, 44, 50, 14, cb=clear_all)
        fill_list()
        e.grab_focus()
        ok = d.run_modal()
        while ok == Gtk.ResponseType.OK and not add():     # OK also sets what is typed in the box
            ok = d.run()
        d.destroy()
        if ok == Gtk.ResponseType.OK:
            self.format_paras(tabs=tuple(sorted(stops)))

    def options(self):
        """Property sheet of wordpad.exe's pages 158 (Options) and 159 (one for each kind of document)."""
        from w2k.res import fix_page, w2kdlg
        m = w2kdlg()
        d = Gtk.Dialog(title="Options", transient_for=self.win, modal=True)
        d.set_resizable(False)
        nb = Gtk.Notebook()
        nb.set_border_width(5)
        first = m.DlgPage("wordpad", 158)
        first.check((1024, 1025, 1026, 1027)[UNITS.index(self.unit())], True)
        first.check(1029, bool(self.sec.getint("wordsel", fallback=1)))
        pages = [("Options", first)]
        bars = ((1028, "toolbar"), (1029, "formatbar"), (1030, "ruler"), (1031, "statusbar"))
        for f in FORMATS:
            p = m.DlgPage("wordpad", 159)
            p.check((1027, 1026, 1025)[self.opt(f, "wrap")], True)
            for cid, key in bars:
                p.check(cid, bool(self.opt(f, key)))
            pages.append((f, p))
        for t, p in pages:
            fix_page(p)
            p.set_margin_start(2)
            p.set_margin_end(2)
            nb.append_page(p, Gtk.Label(label=t))
        d.get_content_area().pack_start(nb, True, True, 0)
        for t, resp in (("OK", Gtk.ResponseType.OK), ("Cancel", Gtk.ResponseType.CANCEL)):
            b = d.add_button(t, resp)
            b.set_size_request(75, 23)
        d.set_default_response(Gtk.ResponseType.OK)
        d.show_all()
        nb.set_current_page(1 + FORMATS.index(self.section()))
        if d.run() == Gtk.ResponseType.OK:
            self.sec["units"] = str(next(i for i, c in enumerate((1024, 1025, 1026, 1027)) if first.check(c)))
            self.sec["wordsel"] = str(int(first.check(1029)))
            for f, p in pages[1:]:
                self.set_opt(f, "wrap", next(i for i, c in enumerate((1027, 1026, 1025)) if p.check(c)))
                for cid, key in bars:
                    self.set_opt(f, key, p.check(cid))
            self.save_settings()
            self.format_options()
            self.ruler.queue_draw()
        d.destroy()

    # ------------------------------------------------------------ close
    def on_close(self, *a):
        if not self.maybe_save():
            return True
        self.save_settings()
        self.clip.keep()
        Gtk.main_quit()
        return False

    def save_settings(self):
        try:
            filetools.remember_place(self.win, self.sec)
            for i in range(4):
                self.sec["file%d" % (i + 1)] = (self.recent[i] if i < len(self.recent) else "")
            save_ini("wordpad", self.ini)
        except (OSError, ValueError):
            pass

    def quit(self):
        if not self.on_close():
            self.win.destroy()


def main(argv=None):
    argv = argv or sys.argv
    args = [a for a in argv[1:] if not a.startswith("-")]
    WordPad(args[0] if args else None)
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
