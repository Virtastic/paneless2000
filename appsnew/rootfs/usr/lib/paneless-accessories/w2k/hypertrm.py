"""HyperTerminal (hypertrm.exe) for PANELESS: Windows 2000's window, toolbar and dialogs around a real terminal (VTE), over a real serial
port or a Telnet connection (commlink.py). Connections are saved as .ht files in ~/.config/paneless/hypertrm.

Telephone calls are in htdial.py; without a modem the fields for dialling are greyed; what is not built (Zmodem, Kermit, printing, Input
Translation) is greyed too.
  hypertrm [file.ht] [/t host[:port]]"""
import json
import paneless_scheme
import os
import re
import subprocess
import sys
import time

import cairo
import gi
gi.require_version("Vte", "2.91")
gi.require_version("Pango", "1.0")
from gi.repository import Gio, Pango, Vte  # noqa: E402
import paneless_a11y as a11y  # noqa: E402
from paneless_menu import popup_at

from .common import (FACE, HILIGHT, SHADOW, Gdk, GLib, Gtk, MenuBuilder, about, config_dir, draw_text, fill, help_topics, install_css,  # noqa: E402
                     message)
from .commlink import BAUD, Serial, Telnet, ports  # noqa: E402
from .res import dialog, w2kdlg  # noqa: E402
from . import htdial, xmodem  # noqa: E402

SHARE = os.environ.get("PANELESS_HT_SHARE", "/usr/share/paneless/hypertrm")
ICON = "paneless-hypertrm"
CSS = b'''.w2k-mssans, .w2k-mssans * { font-family: "PANELESS MS Shell Dlg", "Tahoma"; font-size: 8pt; }
.w2k-mssans checkbutton label, .w2k-mssans radiobutton label { padding-left: 3px; }
vte-terminal { padding: 0; }
entry.w2k-flat { background: none; border: none; border-image: none; box-shadow: none; padding: 0; }
.ht-menu > menuitem { min-height: 17px; padding: 0 6px 2px 6px; }
.ht-scroll:disabled slider { background: none; border: none; border-image: none; box-shadow: none; }
scrollbar.ht-scroll button.up:disabled, scrollbar.ht-scroll button.down:disabled { box-shadow: none; }'''
BLACK, DARK = (0, 0, 0), (0x40 / 255,) * 3
TCP = "TCP/IP (Winsock)"
PORT = {"speed": "9600", "bits": "8", "parity": "None", "stop": "1", "flow": "Hardware"}
DEFAULTS = {"name": "", "icon": 100, "via": "", "host": "", "tcpport": 23, "country": "", "area": "", "phone": "", "usecodes": True, "redial": False, "port": dict(PORT), "winkeys": False, "backspace": 0, "emulation": 0,
            "ident": "ANSI", "lines": 500, "sound": False, "cursor": 1, "blink": True, "sendlf": False, "echo": False, "linedelay": 0, "chardelay": 0,
            "addlf": False, "sevenbit": False, "wrap": True, "toolbar": True, "statusbar": True, "font": {"Font": "Terminal", "Size": 6, "Bold": False,
                                                                                                         "Italic": False}}
EMU = ((930, "ANSI"), (931, "ANSI"), (935, "VT100"), (939, "VT220"))
VGA = ("000000 800000 008000 808000 000080 800080 008080 c0c0c0 808080 ff0000 00ff00 ffff00 0000ff ff00ff 00ffff ffffff").split()


def S(n, default=""):
    return w2kdlg().S("hypertrm", n, default)


def rgba(h):
    c = Gdk.RGBA()
    c.parse("#" + h)
    return c


def folder():
    return config_dir("hypertrm")


def com_name(dev):
    return next((n for n, d, _w in ports() if d == dev), os.path.basename(dev))


def icon_image(n):
    from cplbase import surface
    s = surface("hticons-%d-32" % n, "ico")
    return Gtk.Image.new_from_surface(s) if s else Gtk.Image()


def mssans(d):
    d.page.get_style_context().add_class("w2k-mssans")
    return d


def tool_image(i):
    s = cairo.ImageSurface.create_from_png(os.path.join(SHARE, "toolbar.png"))
    da = Gtk.DrawingArea()
    da.set_size_request(16, 16)

    def draw(w, cr):
        o = 0 if w.get_sensitive() else 1
        if o:                                                 # greyed: white shadow under a grey shape
            for d, c in ((1, HILIGHT), (0, SHADOW)):
                cr.save()
                cr.rectangle(d, d, 16, 16)
                cr.clip()
                cr.set_source_rgb(*c)
                p = cairo.SurfacePattern(s)
                p.set_filter(cairo.FILTER_NEAREST)
                p.set_matrix(cairo.Matrix(x0=16 * i - d, y0=-d))
                cr.mask(p)
                cr.restore()
        else:
            cr.rectangle(0, 0, 16, 16)
            cr.clip()
            cr.set_source_surface(s, -16 * i, 0)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
    da.connect("draw", draw)
    return da


class Tool(Gtk.Button):
    """23 x 22, always raised, as on the real toolbar."""

    def __init__(self, i, tip, cb):
        super().__init__()
        self.set_can_focus(False)
        self.get_style_context().add_class("ht-tool")
        self.i = tool_image(i)
        self.add(self.i)
        self.set_size_request(23, 22)
        self.set_tooltip_text(tip)
        self.connect("clicked", lambda *_: cb())
        self.connect("draw", self._draw)

    def _draw(self, w, cr):
        down = bool(self.get_state_flags() & Gtk.StateFlags.ACTIVE)
        fill(cr, 0, 0, 23, 22, FACE)
        a, b, c = (DARK, HILIGHT, SHADOW) if down else (HILIGHT, DARK, SHADOW)
        fill(cr, 0, 0, 22, 1, a); fill(cr, 0, 0, 1, 21, a)
        fill(cr, 0, 21, 23, 1, b); fill(cr, 22, 0, 1, 22, b)
        if not down:
            fill(cr, 1, 20, 21, 1, c); fill(cr, 21, 1, 1, 20, c)
        cr.translate(3 + down, 3 + down)
        self.i.emit("draw", cr)
        return True


class Window(Gtk.Window):
    def __init__(self):
        super().__init__(title=S(100))
        self.set_icon_name(ICON)
        self.set_wmclass("hypertrm", S(100))
        self.s, self.path, self.dirty = json.loads(json.dumps(DEFAULTS)), None, False
        self.link, self.since, self.state, self.timer = None, 0, 513, 0
        self.capture, self.paused, self.queue, self.busy = None, False, [], 0
        self.xfer = self.waiting = None
        box = Gtk.VBox()
        self.add(box)
        self.mb = MenuBuilder(self)
        bar = self.mb.build(self.menus())
        bar.get_style_context().add_class("ht-menu")
        box.pack_start(bar, False, False, 0)
        self.tools = Gtk.Fixed()
        self.tools.set_size_request(-1, 28)
        self.tools.connect("draw", lambda w, cr: (fill(cr, 0, 0, w.get_allocated_width(), 1, SHADOW), fill(cr, 0, 1, w.get_allocated_width(), 1, HILIGHT)) and False)
        self.b = {}
        for n, x, i, tip, cb in (("new", 0, 0, 130, self.new), ("open", 23, 1, 131, self.open), ("call", 54, 2, 132, self.call),
                                 ("hang", 77, 3, 133, self.hang), ("send", 108, 4, 134, self.send), ("recv", 131, 5, 135, self.receive),
                                 ("prop", 162, 6, 136, self.properties)):
            self.b[n] = Tool(i, S(tip), cb)
            self.tools.put(self.b[n], x, 4)
        box.pack_start(self.tools, False, False, 0)
        # the terminal: always 80 x 24, in its own frame; a larger window shows grey around it
        self.term = t = Vte.Terminal()
        t.set_size(80, 24)
        t.set_scroll_on_output(True)
        t.set_scroll_on_keystroke(True)
        t.set_audible_bell(True)
        t.set_mouse_autohide(False)
        def colours(*_):                                      # the terminal has the window colours of Display > Appearance
            fg, bg = (paneless_scheme.colors()[k].lstrip("#") for k in ("WindowText", "Window"))
            t.set_colors(rgba(fg), rgba(bg), [rgba(c) for c in VGA])
            t.set_color_cursor(rgba(fg))
        colours()
        h = Gtk.Settings.get_default().connect("notify::gtk-theme-name", colours)
        t.connect("destroy", lambda *_: Gtk.Settings.get_default().disconnect(h))
        t.set_bold_is_bright(False)
        t.set_allow_bold(False) if hasattr(t, "set_allow_bold") else None
        t.connect("commit", self.typed)
        t.connect("button-press-event", self.context)
        t.connect("selection-changed", lambda *_: self.edit_state())
        t.connect_after("draw", lambda w, cr: fill(cr, 0, 0, w.get_allocated_width(), 1, BLACK) and False)   # the edge runs over the first row
        self.pane = Gtk.Layout()
        self.pane.connect("draw", self.frame)
        self.pane.put(t, 10, 7)
        row = Gtk.HBox()
        row.pack_start(self.pane, True, True, 0)
        sb = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=t.get_vadjustment())
        sb.set_size_request(16, -1)
        self.sb = sb
        sb.get_style_context().add_class("ht-scroll")

        def full(a=t.get_vadjustment()):                      # nothing to scroll back to: a disabled bar without a box, grey arrows
            on = a.get_upper() - a.get_lower() > a.get_page_size()
            sb.set_sensitive(on)
            (sb.get_style_context().remove_class if on else sb.get_style_context().add_class)("paneless-full")
        for sig in ("changed", "value-changed"):
            t.get_vadjustment().connect(sig, full)
        full()
        fr = Gtk.EventBox()                                   # the sunken edge round terminal and scroll bar
        fr.set_border_width(0)
        al = Gtk.Box()
        al.set_margin_top(2); al.set_margin_start(2); al.set_margin_end(2); al.set_margin_bottom(2)
        al.pack_start(row, True, True, 0)
        row.pack_end(sb, False, False, 0)
        fr.add(al)
        fr.connect("draw", self.edge)
        box.pack_start(fr, True, True, 0)
        self.status = Gtk.DrawingArea()
        self.status.set_size_request(-1, 18)
        self.status.connect("draw", self.draw_status)
        a11y.text(self.status, lambda: ", ".join(self.said))
        box.pack_start(self.status, False, False, 0)
        self.connect("key-press-event", self.key)
        self.connect("delete-event", lambda *_: self.quit())
        Gdk.Keymap.get_for_display(Gdk.Display.get_default()).connect("state-changed", lambda *_: self.status.queue_draw())
        self.apply()
        self.snap()
        box.show_all()
        self.term.grab_focus()

    def menus(self):
        return [("_File", [("_New Connection", None, self.new), ("_Open...", None, self.open), ("_Save", None, self.save),
                           ("Save _As...", None, self.save_as), "-", ("Page Set_up...", None, None), ("_Print...", None, None), "-",
                           ("P_roperties", None, self.properties), "-", ("E_xit", "<Alt>F4", self.quit)]),
                ("_Edit", [("_Copy", "<Control>c", self.copy), ("_Paste to Host", "<Control>v", self.paste), "-", ("_Select All", None, lambda: self.term.select_all())]),
                ("_View", [("check", "_Tool Bar", None, lambda on: self.show_bar("toolbar", on), True), ("check", "_Status Bar", None, lambda on: self.show_bar("statusbar", on), True),
                           "-", ("_Font...", None, self.font), "-", ("Sna_p", None, self.snap)]),
                ("_Call", [("_Call ", None, self.call), ("_Wait for a Call", None, self.wait_call), ("_Stop Waiting", None, self.stop_waiting), "-", ("_Disconnect", None, self.hang)]),
                ("_Transfer", [("_Send File...", None, self.send), ("_Receive File...", None, self.receive), ("_Capture Text...", None, self.capture_text),
                               ("Send _Text File...", None, self.send_text), "-", ("Capture to _Printer", None, None)]),
                ("_Help", [("_Help Topics", None, lambda: help_topics(self, "hypertrm")), "-", ("_About HyperTerminal", None, lambda: about(self, S(100), ICON))])]

    # -- look
    def edge(self, w, cr):
        a = w.get_allocation()
        fill(cr, 0, 0, a.width, a.height, FACE)
        fill(cr, 0, 0, a.width, 1, SHADOW); fill(cr, 0, 0, 1, a.height, SHADOW)
        fill(cr, 1, 1, a.width - 2, 1, DARK); fill(cr, 1, 1, 1, a.height - 1, DARK)
        fill(cr, a.width - 1, 0, 1, a.height, HILIGHT)
        return False

    def frame(self, w, cr):
        """The two nested edges the real program draws around its 80 x 24 characters."""
        if not Gtk.cairo_should_draw_window(cr, w.get_bin_window()):
            return False
        a = w.get_allocation()
        fill(cr, 0, 0, a.width, a.height, FACE)
        x, y, r, b = 3, 3, 3 + self.tw + 16, 3 + self.th + 12     # outer rectangle, right and bottom exclusive
        fill(cr, x, y, r - x, b - y, HILIGHT)
        fill(cr, r - 1, y, 1, b - y, BLACK); fill(cr, x, b - 1, r - x, 1, BLACK)
        fill(cr, r - 2, y + 1, 1, b - y - 2, SHADOW); fill(cr, x + 1, b - 2, r - x - 2, 1, SHADOW)
        fill(cr, x + 2, y + 2, r - x - 5, 1, FACE); fill(cr, x + 2, y + 2, 1, b - y - 5, FACE)
        fill(cr, x + 3, y + 3, r - x - 7, 1, SHADOW); fill(cr, x + 3, y + 3, 1, b - y - 7, SHADOW)
        fill(cr, x + 4, y + 4, r - x - 8, 1, BLACK); fill(cr, x + 4, y + 4, 1, b - y - 9, BLACK)
        fill(cr, r - 5, y + 3, 1, b - y - 7, SHADOW); fill(cr, x + 5, b - 5, r - x - 9, 1, SHADOW)
        return False

    def draw_status(self, w, cr):
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, 18, FACE)
        km = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
        st = {510: lambda: "%s %s" % (S(510), self.clock()), 513: lambda: S(513), 514: lambda: S(514), 525: lambda: S(525), 412: lambda: "%s %s" % (S(510), self.clock())}[self.state]()
        dev = S(930)
        if self.link and self.state == 510:
            p = self.s["port"]
            dev = S(523) if self.s["via"] == TCP else S(522) if htdial.is_modem(self.s["via"]) else "%s %s-%s-%s" % (p["speed"], p["bits"], p["parity"][0], p["stop"])
        said = self.said = []
        for a, b, t, on in ((0, 137, st, True), (140, 218, S(EMU[self.s["emulation"]][0]), True), (221, 306, dev, True), (309, 370, S(516), km.get_scroll_lock_state()),
                            (373, 415, S(517), km.get_caps_lock_state()), (418, 457, S(518), km.get_num_lock_state()), (460, max(520, W - 1), S(519), bool(self.capture))):
            fill(cr, a, 0, b - a, 1, SHADOW); fill(cr, a, 0, 1, 18, SHADOW)
            fill(cr, a, 17, b - a + 1, 1, HILIGHT); fill(cr, b, 0, 1, 18, HILIGHT)
            cr.save()
            cr.rectangle(a + 1, 1, b - a - 2, 16)
            cr.clip()
            if on and t:
                said.append(t)
            draw_text(cr, w, t, a + 2 + (not on), 2 - (not on), BLACK if on else SHADOW)
            cr.restore()
        if not self.is_maximized():
            fill(cr, W - 13, 5, 13, 13, FACE)
            for i in range(12):                               # the size grip
                for k in range(i + 1):
                    if k % 4 != 3:
                        fill(cr, W - 2 - i + k, 5 + i, 1, 1, SHADOW if k % 4 else HILIGHT)
        return False

    def clock(self):
        t = int(time.monotonic() - self.since)
        return "%d:%02d:%02d" % (t // 3600, t // 60 % 60, t % 60)

    def snap(self):
        """View > Snap: the window just fits the terminal."""
        self.unmaximize()
        self.resize(self.tw + 42, 19 + 28 * self.s["toolbar"] + self.th + 22 + 18 * self.s["statusbar"])

    def show_bar(self, k, on):
        self.s[k] = on
        (self.tools if k == "toolbar" else self.status).set_visible(on)

    def set_font(self):
        f = self.s["font"]
        d = Pango.FontDescription()
        d.set_family(f["Font"])
        d.set_size(int(f["Size"] * Pango.SCALE))
        d.set_weight(Pango.Weight.BOLD if f.get("Bold") else Pango.Weight.NORMAL)
        d.set_style(Pango.Style.ITALIC if f.get("Italic") else Pango.Style.NORMAL)
        self.term.set_font(d)
        self.tw, self.th = 80 * self.term.get_char_width(), 24 * self.term.get_char_height()
        self.term.set_size_request(self.tw, self.th)
        self.pane.set_size(self.tw + 24, self.th + 20)
        self.pane.queue_draw()

    def font(self):
        from .fontdlg import choose
        f = choose(self, self.s["font"], effects=False)   # a terminal has one font, no colour or lines of its own
        if f:
            self.s["font"] = {k: f.get(k) for k in ("Font", "Size", "Bold", "Italic")}
            self.dirty = True
            self.set_font()
            self.snap()

    def apply(self):
        """Settings -> terminal."""
        s, t = self.s, self.term
        self.set_font()
        t.set_scrollback_lines(int(s["lines"]))
        t.set_cursor_shape(Vte.CursorShape.UNDERLINE if s["cursor"] else Vte.CursorShape.BLOCK)
        t.set_cursor_blink_mode(Vte.CursorBlinkMode.ON if s["blink"] else Vte.CursorBlinkMode.OFF)
        t.set_backspace_binding(Vte.EraseBinding.ASCII_DELETE if s["backspace"] == 1 else Vte.EraseBinding.ASCII_BACKSPACE)
        t.feed(b"\x1b[?7h" if s["wrap"] else b"\x1b[?7l")
        self.mb.items["Tool Bar"].set_active(s["toolbar"])
        self.mb.items["Status Bar"].set_active(s["statusbar"])
        self.update()

    def update(self):
        s, on = self.s, self.link is not None
        self.set_title("%s - %s" % (s["name"] or S(104), S(100)))
        up = on and self.state == 510
        ready = bool(s["via"])
        for n, v in (("hang", on), ("send", up), ("recv", up)):
            self.b[n].set_sensitive(v)
        free = not on and not self.waiting
        self.mb.items["Wait for a Call"].set_sensitive(free and htdial.is_modem(s["via"]))
        self.mb.items["Stop Waiting"].set_sensitive(bool(self.waiting))
        for n, v in (("Call ", free), ("Disconnect", on), ("Send File...", up), ("Receive File...", up), ("Send Text File...", up), ("Save", ready), ("Save As...", ready)):
            self.mb.items[n].set_sensitive(v)
        self.edit_state()
        self.status.queue_draw()

    def edit_state(self):
        self.mb.items["Copy"].set_sensitive(self.term.get_has_selection())
        self.mb.items["Paste to Host"].set_sensitive(self.link is not None and self.state == 510)

    # -- keyboard and data
    def key(self, w, ev):
        """'Terminal keys': Ctrl+C and the function keys go to the other computer, not to the menus."""
        if self.term.has_focus() and not self.s["winkeys"] and not ev.state & Gdk.ModifierType.MOD1_MASK and \
                (ev.state & Gdk.ModifierType.CONTROL_MASK or ev.keyval in range(Gdk.KEY_F1, Gdk.KEY_F12 + 1)):
            return self.term.event(ev)
        return False

    def typed(self, _t, text, _n):
        d = text.encode("utf-8")
        if self.s["backspace"] == 2 and d == b"\x08":
            d = b"\x08 \x08"
        self.transmit(d, True)

    def transmit(self, d, local=False):
        if not self.link or self.state != 510 or self.xfer:
            return
        s = self.s
        if s["echo"]:
            self.show_data(d.replace(b"\r", b"\r\n"))
        if s["sendlf"]:
            d = d.replace(b"\r", b"\r\n")
        if (s["chardelay"] or s["linedelay"]) and len(d) > 1:
            self.queue += [d[i:i + 1] for i in range(len(d))] if s["chardelay"] else [x for x in d.splitlines(True)]
            if not self.busy:
                self.busy = GLib.timeout_add(1, self._slow)
        else:
            self.link.write(d)

    def _slow(self):
        self.busy = 0
        if self.queue and self.link:
            d = self.queue.pop(0)
            self.link.write(d)
            if self.queue:
                self.busy = GLib.timeout_add(max(1, self.s["chardelay"] + (self.s["linedelay"] if d[-1:] in b"\r\n" else 0)), self._slow)
        else:
            self.queue = []
        return False

    def got(self, d):
        if self.xfer:
            self.xfer.got(d)
            return
        s = self.s
        if s["sevenbit"]:
            d = bytes(c & 127 for c in d)
        if s["addlf"]:
            d = d.replace(b"\r\n", b"\r").replace(b"\r", b"\r\n")
        self.show_data(d)

    def show_data(self, d):
        self.term.feed(d)
        if self.capture and not self.paused:
            try:
                self.capture.write(d)
                self.capture.flush()
            except OSError:
                self.stop_capture()
                message(self, S(100), S(498), "error")

    def copy(self):
        self.term.copy_clipboard_format(Vte.Format.TEXT)

    def paste(self):
        t = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
        if t:
            self.transmit(t.replace("\r\n", "\r").replace("\n", "\r").encode("utf-8"))

    def context(self, w, ev):
        if ev.button != 3:
            return False
        m, up = Gtk.Menu(), self.link is not None and self.state == 510
        for e in (("Send File...", self.send, up), ("Receive File...", self.receive, up), ("Print...", None, False), None,
                  ("Copy", self.copy, self.term.get_has_selection()), ("Paste to Host", self.paste, up), None, ("Select All", self.term.select_all, True), None,
                  ("Snap", self.snap, True)):
            if e is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            it = Gtk.MenuItem(label=e[0])
            it.set_sensitive(bool(e[1]) and e[2])
            if e[1]:
                it.connect("activate", lambda _i, cb=e[1]: cb())
            m.append(it)
        m.attach_to_widget(self.term)
        m.show_all()
        self.m = m
        m.popup_at_pointer(ev)
        return True

    # -- the line
    def call(self):
        if self.link or self.waiting:
            return
        s = self.s
        if not s["via"]:
            if not self.describe():
                return
        if htdial.is_modem(s["via"]):
            return self.call_modem()
        if s["via"] == TCP:
            if not s["host"]:
                message(self, S(100), S(619), "error")
                return
            self.state = 514
            self.link = Telnet(s["host"], int(s["tcpport"]), s["ident"], self.got, self.lost, self.up)
        else:
            try:
                self.link = Serial(s["via"], s["port"], self.got, self.lost)
            except Exception as e:                            # not there, in use, no permission, or a speed the port cannot do
                busy = getattr(e, "errno", 0) == 16
                message(self, S(100), S(609) if busy else S(610).replace("%s", com_name(s["via"])), "error")
                self.link = None
                self.update()
                return
            self.up()
            return
        self.update()

    # -- through a modem (htdial.py)
    def the_modem(self):
        m = htdial.find(self.s["via"])
        if m is None:
            message(self, S(100), S(620).replace("\n", " "), "error")
        return m

    def call_modem(self):
        if not self.s["phone"]:
            message(self, S(100), S(40808), "error")
            return self.properties()
        if not htdial.tapirules.ensure_location(self):
            return message(self, S(100), S(616), "error")
        H = sys.modules[__name__]
        what = htdial.Connect(self, H).run()
        m = what and self.the_modem()
        if not m:
            return
        self.state = 514
        self.status.queue_draw()
        line = htdial.Dial(self, H, m, what).run()
        self.state = 513
        if line:
            self.joined(line)
        self.update()

    def joined(self, line):
        self.waiting = None
        self.link = htdial.ModemLink(line, self.got, self.lost)
        self.up()

    def wait_call(self):
        m = self.the_modem()
        if m:
            self.waiting, self.state = htdial.Waiting(m, self.joined, self.not_waiting), 525
            self.update()

    def not_waiting(self, used):
        self.stop_waiting()
        message(self, S(100), S(609) if used else S(620).replace("\n", " "), "error")

    def stop_waiting(self):
        if self.waiting:
            w, self.waiting, self.state = self.waiting, None, 513
            w.stop()
        self.update()

    def sound(self, name):
        if self.s["sound"]:
            try:
                subprocess.Popen(["canberra-gtk-play", "-i", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                self.error_bell()

    def up(self):
        self.state, self.since = 510, time.monotonic()
        if not self.timer:
            self.timer = GLib.timeout_add(1000, self._second)
        self.sound("dialog-information")
        self.update()

    def _second(self):
        if self.state != 510:
            self.timer = 0
            return False
        self.status.queue_draw_area(0, 0, 138, 18)
        return True

    def lost(self, why):
        was = self.state
        self.link = None
        self.ended()
        if was == 514:
            message(self, S(100), S(618).replace("%s", self.s["host"]).replace("%d", str(self.s["tcpport"])), "error")

    def ended(self):
        self.state, self.queue = 513, []
        if self.xfer:
            self.xfer.finish(378)
        self.sound("dialog-information")
        self.update()

    def hang(self):
        if self.link:
            ln, self.link = self.link, None
            ln.close()
            self.ended()

    # -- connections
    def may_leave(self):
        if self.link and message(self, S(100), S(108).replace("\r", "\n"), "warning", ("Yes", "No")) != "Yes":
            return False
        self.hang()
        self.stop_waiting()
        if self.dirty and self.s["via"]:
            r = message(self, S(100), S(106).replace("%s", self.s["name"]), "question", ("Yes", "No", "Cancel"))
            if r not in ("Yes", "No"):
                return False
            if r == "Yes":
                self.save()
        return True

    def new(self):
        if self.may_leave():
            self.s, self.path, self.dirty = json.loads(json.dumps(DEFAULTS)), None, False
            self.term.reset(True, True)
            self.apply()
            if self.describe():
                self.call()

    def describe(self):
        """Connection Description, then Connect To, then the port's properties."""
        if not self.ask_name() or not self.ask_line():
            self.s["via"] = ""
            self.update()
            return False
        self.dirty = True
        self.update()
        return True

    def ask_name(self, title=None):
        s = self.s
        d = mssans(dialog(self, "hypertrm", 600, title=title, custom={101: lambda c: icon_image(s["icon"]), 108: lambda c: Icons(s["icon"])}))
        p = d.page
        p.text(106, s["name"])
        ok = p.w[1]
        ok.set_sensitive(bool(s["name"]))
        p.w[106].connect("changed", lambda e: ok.set_sensitive(bool(e.get_text().strip())))
        p.w[106].set_activates_default(True)
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            n = p.text(106).strip()
            if any(c in n for c in '/\\:*?"<>|') or n.startswith("."):
                message(d, S(100), S(111), "warning")
                continue
            s["name"], s["icon"] = n, p.w[108].n
            d.destroy()
            return True
        d.destroy()
        return False

    def ask_line(self):
        s = self.s
        d = mssans(dialog(self, "hypertrm", 2900, custom={**NET, 101: lambda c: icon_image(s["icon"])}))
        p = d.page
        p.text(103, s["name"])
        f = Line(p, s)
        enter_ok(d)
        d.show_all()
        f.chosen()
        if htdial.is_modem(f.via() or ""):
            p.w[109].grab_focus()
        while d.run() == Gtk.ResponseType.OK:
            e = f.store()
            if e:
                message(d, S(100), S(e), "error")
                continue
            d.destroy()
            return s["via"] == TCP or htdial.is_modem(s["via"]) or port_sheet(self, s)
        d.destroy()
        return False

    def properties(self, parent=None):
        if not self.s["via"] and not self.s["name"]:
            if self.describe():
                self.call()
            return
        Properties(self, parent).run()

    def files(self, title, save, name="", pats=((208, 209), (200, 201)), start=None):
        d = Gtk.FileChooserDialog(title=title, transient_for=self, action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Save" if save else "Open", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        for a, b in pats:
            f = Gtk.FileFilter()
            f.set_name(S(a))
            f.add_pattern("*" if S(b) == "*.*" else S(b))
            if S(b) != "*.*":
                f.add_pattern(S(b).lower())
            d.add_filter(f)
        if start:
            d.set_current_folder(start)
        if save:
            d.set_do_overwrite_confirmation(True)
            d.set_current_name(name)
        r = d.run()
        fn = d.get_filename()
        d.destroy()
        return fn if r == Gtk.ResponseType.OK else None

    def open(self):
        fn = self.files(S(207), False, start=folder())
        if fn and self.may_leave() and self.load(fn):
            self.call()

    def load(self, fn):
        try:
            with open(fn, encoding="utf-8") as f:
                v = json.load(f)
            if v.pop("format") != "HyperTerminal":
                raise ValueError
        except (OSError, ValueError, KeyError, AttributeError):
            message(self, S(100), S(710).replace("%s", os.path.basename(fn)), "error")
            return False
        n = json.loads(json.dumps(DEFAULTS))
        n.update({k: x for k, x in v.items() if k in n and isinstance(x, type(n[k]))})
        self.s, self.path, self.dirty = n, fn, False
        self.term.reset(True, True)
        self.apply()
        self.snap()
        return True

    def save(self):
        self.write(self.path or os.path.join(folder(), self.s["name"] + ".ht"))

    def save_as(self):
        fn = self.files(S(206), True, self.s["name"] + ".ht", start=os.path.dirname(self.path or "") or folder())
        if fn:
            fn += "" if fn.lower().endswith(".ht") else ".ht"
            self.s["name"] = os.path.basename(fn)[:-3]
            self.write(fn)
            self.update()

    def write(self, fn):
        try:
            with open(fn + ".new", "w", encoding="utf-8") as f:
                json.dump(dict(self.s, format="HyperTerminal"), f, indent=1)
            os.replace(fn + ".new", fn)
            self.path, self.dirty = fn, False
        except OSError:
            message(self, S(100), S(497).replace("%s", os.path.basename(fn)), "error")

    # -- transfer menu
    def capture_text(self):
        if self.capture:
            m = Gtk.Menu()
            for t, cb in (("_Stop", self.stop_capture), ("_Resume" if self.paused else "_Pause", self.pause_capture)):
                it = Gtk.MenuItem.new_with_mnemonic(t)
                it.connect("activate", lambda _i, cb=cb: cb())
                m.append(it)
            m.attach_to_widget(self.term)
            m.show_all()
            self.m = m
            popup_at(m, self.pane, Gdk.Gravity.NORTH_WEST, Gdk.Gravity.NORTH_WEST, None)
            return
        d = mssans(dialog(self, "hypertrm", 2300, closers=(124,)))
        p = d.page
        base = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser("~")
        p.text(107, os.path.basename(base))
        p.text(105, os.path.join(base, S(238)))

        def browse():
            fn = self.files(S(230), True, S(238), ((231, 232), (233, 234)), base)
            if fn:
                p.text(105, fn)
        p.click(123, browse)
        xmodem.default(d, 124, 105)
        d.show_all()
        if d.run() == 124:
            try:
                self.capture = open(os.path.expanduser(p.text(105)), "ab")
                self.paused = False
            except OSError:
                message(d, S(100), S(497).replace("%s", p.text(105)), "error")
        d.destroy()
        self.status.queue_draw()

    def stop_capture(self):
        self.capture.close()
        self.capture = None
        self.status.queue_draw()

    def pause_capture(self):
        self.paused = not self.paused

    def send_text(self):
        fn = self.files(S(212), False, pats=((231, 232), (233, 234)))
        if fn:
            try:
                with open(fn, "rb") as f:
                    d = f.read()
            except OSError:
                message(self, S(100), S(801), "error")
                return
            self.transmit(d.replace(b"\r\n", b"\r").replace(b"\n", b"\r"))

    def send(self):
        xmodem.ask_send(self)

    def receive(self):
        xmodem.ask_receive(self)

    def quit(self):
        if self.may_leave():
            if self.capture:
                self.stop_capture()
            Gtk.main_quit()
        return True


class Icons(Gtk.ScrolledWindow):
    """The icon list of Connection Description: one row, scrolled sideways."""

    def __init__(self, n):
        super().__init__()
        self.n = n
        self.set_shadow_type(Gtk.ShadowType.IN)
        self.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.NEVER)
        self.da = Gtk.DrawingArea()
        self.da.set_size_request(17 * 44, 36)
        self.da.set_can_focus(True)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.da.connect("draw", self._draw)
        a11y.items(self.da, lambda: [a11y.item(i, "list item", "Icon %d" % (i + 1), i * 44, 0, 44, 36, "spf" + ("S" + ("F" if self.da.has_focus() else "") if self.n == 100 + i else "")) for i in range(17)],
                   lambda i: self.pick(100 + int(i)), "list", "Icon")
        self.da.connect("button-press-event", lambda w, ev: (w.grab_focus(), self.pick(100 + min(16, int(ev.x) // 44))))
        self.da.connect("key-press-event", self._key)
        self.add(self.da)

    def pick(self, n):
        self.n = max(100, min(116, n))
        a = self.get_hadjustment()
        a.clamp_page((self.n - 100) * 44, (self.n - 99) * 44)
        self.da.queue_draw()
        return True

    def _key(self, _w, ev):
        d = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -1, Gdk.KEY_Down: 1, Gdk.KEY_Home: -99, Gdk.KEY_End: 99}.get(ev.keyval)
        return self.pick(self.n + d) if d else False

    def _draw(self, w, cr):
        from cplbase import surface
        h = w.get_allocated_height()
        fill(cr, 0, 0, w.get_allocated_width(), h, HILIGHT)
        for i in range(17):
            if 100 + i == self.n:
                fill(cr, i * 44, 0, 44, h, (0x0a / 255, 0x24 / 255, 0x6a / 255))
            s = surface("hticons-%d-32" % (100 + i), "ico")
            if s:
                cr.set_source_surface(s, i * 44 + 6, (h - 32) // 2)
                cr.paint()
        return True


def hidden(c):
    """A control the template keeps hidden until the program shows it: the TCP/IP fields."""
    if c.cls.upper() == "EDIT":
        w = Gtk.Entry()
        w.set_width_chars(1)
    else:
        w = Gtk.Label(xalign=0, yalign=0)
        w.set_text_with_mnemonic(w2kdlg().mnemonic(c.text))
    w.set_no_show_all(True)
    return w


NET = {i: hidden for i in (205, 213, 214, 206, 207)}


class Line:
    """The fields shared by Connect To (2900) and the Connect To page of Properties (2400)."""

    def __init__(self, page, s):
        self.p, self.s = page, s
        self.list = ports()
        names = htdial.modems() + [(d, n) for n, d, _w in self.list]
        if s["via"] and s["via"] != TCP and s["via"] not in dict(names):
            names.insert(0, (s["via"], os.path.basename(s["via"].rpartition(":")[2]) + " (not connected)"))
        names.append((TCP, S(524)))
        page.combo(111, names, s["via"] or names[0][0])
        country, area = htdial.home()
        page.combo(114, htdial.countries(), s["country"] or country)
        page.text(107, s["area"] if s["country"] else area)
        page.text(109, s["phone"])
        page.w[109].set_activates_default(True)
        page.w[107].set_max_length(10)
        page.w[109].set_max_length(60)
        if 116 in page.w:
            page.check(116, s["usecodes"])
            page.check(119, s["redial"])
            page.w[116].connect("toggled", lambda *_: self.chosen())
        page.text(214, s["host"])
        page.text(207, str(s["tcpport"]))
        page.w[214].set_activates_default(True)
        page.w[111].connect("changed", lambda *_: self.chosen())
        xmodem.list_keys(page, ((110, 111),))

    def via(self):
        return self.p.w[111].get_active_id()

    def chosen(self):
        p, tcp = self.p, self.via() == TCP
        for ids, on in (((105, 113, 114, 106, 107, 108, 109, 118), not tcp), ((205, 213, 214, 206, 207), tcp)):
            for i in ids:
                if i in p.outer:
                    p.outer[i].set_no_show_all(not on)
                    p.outer[i].set_visible(on)
        for lab, ed in ((213, 214), (206, 207)):
            p.w[lab].set_mnemonic_widget(p.w[ed])
        phone = htdial.is_modem(self.via() or "")
        codes = phone and (p.check(116) if 116 in p.w else True)
        for i, on in ((113, codes), (114, codes), (106, codes), (107, codes), (108, phone), (109, phone), (105, phone), (118, codes), (116, phone), (119, phone)):
            p.sensitive(i, on)
        p.sensitive(115, not tcp)
        d = next((w for _n, dv, w in self.list if dv == self.via()), None)
        p.w[111].set_tooltip_text("%s, %s" % (d, self.via()) if d else None)

    def store(self):
        s, v = self.s, self.via()
        if v == TCP:
            h, n = self.p.text(214).strip(), self.p.text(207).strip()
            if not h or any(c.isspace() for c in h) or not n.isdigit() or not 0 < int(n) < 65536:
                return 619
            s["host"], s["tcpport"] = h, int(n)
        if htdial.is_modem(v):
            area, phone = self.p.text(107).strip(), self.p.text(109).strip()
            if area and not area.isdigit() or not re.fullmatch(r"[0-9A-Da-d ()+.,/*#!@$TPWtpw-]*", phone):
                return 615
            if not phone and "phone" in s and 116 not in self.p.w:
                return 40808
            s["country"], s["area"], s["phone"] = self.p.w[114].get_active_id() or s["country"], area, phone
            if 116 in self.p.w:
                s["usecodes"], s["redial"] = self.p.check(116), self.p.check(119)
        s["via"] = v
        return 0


def enter_ok(d):
    """Enter in a closed drop-down list is OK, as in Windows (GTK would open the list)."""
    def key(_w, ev):
        f = d.get_focus()
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and f is not None and f.get_ancestor(Gtk.ComboBox):
            d.response(Gtk.ResponseType.OK)
            return True
        return False
    d.connect("key-press-event", key)


def port_sheet(parent, s):
    """COMn Properties (serialui.dll)."""
    m = w2kdlg()
    d = Gtk.Dialog(title="%s Properties" % com_name(s["via"]), transient_for=parent, modal=True)
    d.set_resizable(False)
    d.connect("realize", lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
    nb = Gtk.Notebook()
    nb.get_style_context().add_class("paneless-sheet")
    T = lambda n: m.S("serialui", n)
    p = m.DlgPage("serialui", 119, skip=(1059,))
    p.get_style_context().add_class("w2k-mssans")
    nb.append_page(p, Gtk.Label(label=T(342)))
    p.set_margin_start(2); p.set_margin_end(2); p.set_margin_top(1); p.set_margin_bottom(3)
    a = d.get_content_area()
    a.set_border_width(5)
    a.pack_start(nb, False, False, 0)
    c = s["port"]

    def show(c):
        p.combo(1048, [str(b) for b in sorted(BAUD)], c["speed"])
        p.combo(1050, [T(n) for n in (241, 242, 243, 244)], c["bits"])
        p.combo(1052, [T(n) for n in (250, 251, 252, 253, 254)], c["parity"])
        p.combo(1054, [T(n) for n in (255, 256, 257)], c["stop"])
        p.combo(1056, [T(n) for n in (260, 261, 262)], c["flow"])
    show(c)
    xmodem.list_keys(p, ((1047, 1048), (1049, 1050), (1051, 1052), (1053, 1054), (1055, 1056)))
    p.click(1058, lambda: show(PORT))
    for t, r in (("OK", Gtk.ResponseType.OK), ("Cancel", Gtk.ResponseType.CANCEL), ("_Apply", Gtk.ResponseType.APPLY)):
        d.add_button(t, r).set_size_request(75, 23)
    d.set_default_response(Gtk.ResponseType.OK)
    d.set_response_sensitive(Gtk.ResponseType.APPLY, False)
    p.watch(lambda: d.set_response_sensitive(Gtk.ResponseType.APPLY, True))
    d.show_all()
    p.child_focus(Gtk.DirectionType.TAB_FORWARD)              # the first field, not the tab
    enter_ok(d)
    while True:
        r = d.run()
        if r in (Gtk.ResponseType.OK, Gtk.ResponseType.APPLY):
            for k, i in (("speed", 1048), ("bits", 1050), ("parity", 1052), ("stop", 1054), ("flow", 1056)):
                c[k] = p.w[i].get_active_text() or c[k]
            d.set_response_sensitive(Gtk.ResponseType.APPLY, False)
        if r != Gtk.ResponseType.APPLY:
            break
    d.destroy()
    return r == Gtk.ResponseType.OK


class Properties:
    def __init__(self, win, parent=None):
        self.win = win
        self.s = s = json.loads(json.dumps(win.s))
        m = w2kdlg()
        d = self.d = Gtk.Dialog(title="%s Properties" % s["name"], transient_for=parent or win, modal=True)
        d.set_resizable(False)
        d.connect("realize", lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        nb = Gtk.Notebook()
        nb.get_style_context().add_class("paneless-sheet")
        a = self.a = m.DlgPage("hypertrm", 2400, custom={**NET, 101: lambda c: icon_image(s["icon"])})
        b = self.b = m.DlgPage("hypertrm", 2500)
        for p in (a, b):
            p.get_style_context().add_class("w2k-mssans")
            p.set_margin_start(2); p.set_margin_end(2); p.set_margin_top(1); p.set_margin_bottom(3)
            nb.append_page(p, Gtk.Label(label=p.title))
        ar = d.get_content_area()
        ar.set_border_width(5)
        ar.pack_start(nb, False, False, 0)
        for t, r in (("OK", Gtk.ResponseType.OK), ("Cancel", Gtk.ResponseType.CANCEL)):
            d.add_button(t, r).set_size_request(75, 23)
        d.set_default_response(Gtk.ResponseType.OK)
        a.text(103, s["name"])
        self.line = Line(a, s)
        a.click(117, self.icon)
        a.click(115, self.configure)
        b.check(325 if s["winkeys"] else 324, True)
        b.check((332, 333, 334)[s["backspace"]], True)
        b.combo(322, [(i, S(n)) for i, (n, _t) in enumerate(EMU)], s["emulation"])
        b.on(322, "changed", lambda c: b.text(336, EMU[int(c.get_active_id())][1]))
        b.text(336, s["ident"])
        b.text(328, str(s["lines"]))
        b.check(304, s["sound"])
        b.click(326, self.setup)
        b.click(327, self.ascii)
        b.sensitive(330, False)
        xmodem.list_keys(b, ((321, 322),)) if 321 in b.w else None

    def icon(self):
        w, keep = self.win, self.win.s
        w.s = self.s
        try:
            if w.ask_name():
                self.a.text(103, self.s["name"])
                self.d.set_title("%s Properties" % self.s["name"])
                self.a.w[101].set_from_surface(icon_image(self.s["icon"]).get_property("surface"))
        finally:
            w.s = keep

    def configure(self):
        self.s["via"] = self.line.via()
        if htdial.is_modem(self.s["via"]):                        # the modem's own box
            return htdial.configure(self.d, self.s["via"])
        port_sheet(self.d, self.s)

    def setup(self):
        s = self.s
        d = mssans(dialog(self.d, "hypertrm", 3500))
        p = d.page
        p.check(113 if s["cursor"] else 112, True)
        p.check(114, s["blink"])
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            s["cursor"], s["blink"] = int(p.check(113)), p.check(114)
        d.destroy()

    def ascii(self):
        s = self.s
        d = mssans(dialog(self.d, "hypertrm", 2700))
        p, f = d.page, ((401, "sendlf"), (402, "echo"), (404, "addlf"), (405, "sevenbit"), (406, "wrap"))
        for i, k in f:
            p.check(i, s[k])
        p.text(408, str(s["linedelay"]))
        p.text(411, str(s["chardelay"]))
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            for i, k in f:
                s[k] = p.check(i)
            for i, k in ((408, "linedelay"), (411, "chardelay")):
                s[k] = min(9999, int(p.text(i))) if p.text(i).isdigit() else 0
        d.destroy()

    def run(self):
        d, w, s, b = self.d, self.win, self.s, self.b
        d.show_all()
        self.line.chosen()
        self.a.child_focus(Gtk.DirectionType.TAB_FORWARD)
        enter_ok(d)
        while d.run() == Gtk.ResponseType.OK:
            e = self.line.store()
            if e:
                message(d, S(100), S(e), "error")
                continue
            s["winkeys"] = b.check(325)
            s["backspace"] = next(i for i, c in enumerate((332, 333, 334)) if b.check(c))
            s["emulation"] = int(b.w[322].get_active_id())
            s["ident"] = b.text(336).strip() or "ANSI"
            s["lines"] = min(100000, int(b.text(328))) if b.text(328).isdigit() else 500
            s["sound"] = b.check(304)
            if s != w.s:
                again = w.link and any(s[k] != w.s[k] for k in ("via", "host", "tcpport", "country", "area", "phone"))
                port = w.link and s["port"] != w.s["port"] and s["via"] != TCP
                w.s, w.dirty = s, True
                if again:
                    w.hang()
                elif port:
                    try:
                        w.link.configure(s["port"])
                    except Exception:
                        message(d, S(100), S(610).replace("%s", com_name(s["via"])), "error")
                w.apply()
            break
        d.destroy()


def main(argv):
    GLib.set_prgname("hypertrm")
    install_css(CSS)
    w = Window()
    args = argv[1:]
    w.show()
    if len(args) > 1 and args[0].lower() in ("/t", "-t"):
        h, _, n = args[1].rpartition(":") if args[1].count(":") == 1 else (args[1], "", "")
        w.s.update(name=h or args[1], via=TCP, host=h or args[1], tcpport=int(n) if n.isdigit() else 23)
        w.apply()
        w.call()
    elif args and os.path.exists(args[0]):
        if w.load(args[0]):
            w.call()
    else:
        GLib.idle_add(lambda: w.describe() and w.call() and False)
    Gtk.main()
    return 0
