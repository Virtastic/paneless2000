"""On-Screen Keyboard (osk.exe) of Windows 2000: its own five key tables (keys.json, read out of the program: 101 keys with the standard ones
in it, 102, 106, Block Layout), its menu, Typing Mode, Scanning Options and Font.

The window never takes the focus: a key goes to the window that has it, through the X server's own test extension, so every program
takes it for a real key. Shift, Ctrl and Alt wait for the next key, as in the original; pressed twice they are sent alone.
Letters come from the keyboard layout in use. It starts only when somebody starts it."""
import ctypes
import json
import os
import struct
import subprocess
import sys

import cairo
import gi

from .common import Gdk, GLib, Gtk, MenuBuilder, app_window, help_topics, load_ini, message, save_ini
from .res import SHARE, blit, dialog, surface, w2kdlg
from gi.repository import Gio, Pango, PangoCairo

try:
    import paneless_a11y as a11y
except ImportError:
    a11y = None

ICON = "paneless-osk"
LIGHT, DARK, BACK = (0xd4 / 255, 0xd0 / 255, 0xc8 / 255), (0.5, 0.5, 0.5), (0x0a / 255, 0x24 / 255, 0x6a / 255)
# scan codes behind 0xE0, and those of Japanese keyboards -> the kernel's key numbers (the others are the same number)
EXT = {0x52: 110, 0x47: 102, 0x49: 104, 0x53: 111, 0x4f: 107, 0x51: 109, 0x48: 103, 0x4b: 105, 0x50: 108, 0x4d: 106, 0x1c: 96, 0x35: 98,
       0x37: 55, 0x2a: 99, 0x38: 100, 0x10: 97}
JAPAN = {125: 124, 115: 89, 123: 94, 121: 92, 112: 93}
MODS = {42: 1, 54: 1, 29: 4, 97: 4, 56: 8, 100: 8}                       # -> ShiftMask, ControlMask, Mod1Mask
LOCKS = {58: "caps", 69: "num", 70: "scroll"}
PICS = {"IDB_UPUPARW": "up", "IDB_DNUPARW": "down", "IDB_LFUPARW": "left", "IDB_RHUPARW": "right", "IDB_KANJI": "kanji", "IDB_KANA": "kana",
        "IDB_HENKAN": "henkan", "IDB_MHENKAN": "mhenkan", "IDB_BITMAP7": "eisu", "winlogoUp": "flag", "MenuKeyUp": "menu"}
SAID = {"esc": "Escape", "psc": "Print Screen", "slk": "Scroll Lock", "brk": "Break", "pau": "Pause", "bksp": "Backspace", "ins": "Insert", "hm": "Home",
        "pup": "Page Up", "nlk": "Num Lock", "tab": "Tab", "del": "Delete", "end": "End", "pdn": "Page Down", "lock": "Caps Lock", "ent": "Enter",
        "shft": "Shift", "ctrl": "Control", "alt": "Alt", "up": "Up Arrow", "down": "Down Arrow", "left": "Left Arrow", "right": "Right Arrow",
        "flag": "Windows key", "menu": "Application key", "kanji": "Kanji", "kana": "Kana", "henkan": "Henkan", "mhenkan": "Muhenkan", "eisu": "Eisu"}
SWITCH = ((29, "Space"), (30, "Enter"), (31, "F2"), (32, "F3"), (33, "F4"), (34, "F5"), (35, "F6"), (36, "F7"), (37, "F8"), (38, "F9"), (39, "F12"))
SWITCH_CODE = {29: 57, 30: 28, 31: 60, 32: 61, 33: 62, 34: 63, 35: 64, 36: 65, 37: 66, 38: 67, 39: 88}


def S(n, default=""):
    return w2kdlg().S("osk", n, default)


# ---------------------------------------------------------------- the X server
class XKeyEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int), ("display", ctypes.c_void_p), ("window", ctypes.c_ulong),
                ("root", ctypes.c_ulong), ("subwindow", ctypes.c_ulong), ("time", ctypes.c_ulong), ("x", ctypes.c_int), ("y", ctypes.c_int),
                ("x_root", ctypes.c_int), ("y_root", ctypes.c_int), ("state", ctypes.c_uint), ("keycode", ctypes.c_uint), ("same_screen", ctypes.c_int)]


class XEvent(ctypes.Union):
    _fields_ = [("type", ctypes.c_int), ("xkey", XKeyEvent), ("pad", ctypes.c_long * 24)]


ON_ERROR = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


class Keys:
    """A connection of our own: sends keys (XTEST) and listens to the one key that selects while scanning."""

    def __init__(self, on_switch):
        self.x, self.t = ctypes.CDLL("libX11.so.6"), ctypes.CDLL("libXtst.so.6")
        self.x.XOpenDisplay.restype = ctypes.c_void_p
        self.x.XDefaultRootWindow.restype = self.x.XInternAtom.restype = ctypes.c_ulong
        self.d = ctypes.c_void_p(self.x.XOpenDisplay(None))
        if not self.d:
            raise OSError("no X server")
        self.root = ctypes.c_ulong(self.x.XDefaultRootWindow(self.d))
        self.on_switch, self.code, self.ev = on_switch, None, XEvent()
        GLib.io_add_watch(self.x.XConnectionNumber(self.d), GLib.IOCondition.IN, self.read)

    def read(self, *_):
        while self.x.XPending(self.d):
            self.x.XNextEvent(self.d, ctypes.byref(self.ev))
            if self.ev.type == 2 and self.code and self.ev.xkey.keycode == self.code + 8:
                self.on_switch()
        return True

    def calm(self, window):
        """The window manager marks a new window without the keyboard as one that calls for attention: not this one, it never takes it."""
        atom = lambda n: self.x.XInternAtom(self.d, n, 0)
        e = XEvent()
        e.type = 33                                                      # ClientMessage
        e.pad[4], e.pad[5], e.pad[6] = window, atom(b"_NET_WM_STATE"), 32
        e.pad[7], e.pad[8], e.pad[10] = 0, atom(b"_NET_WM_STATE_DEMANDS_ATTENTION"), 1
        self.x.XSendEvent(self.d, self.root, 0, 0x180000, ctypes.byref(e))
        self.x.XFlush(self.d)

    def grab(self, code):
        """The key goes to us only, whatever Caps Lock and Num Lock say. None lets it go."""
        if self.code:
            for m in (0, 2, 16, 18):
                self.x.XUngrabKey(self.d, self.code + 8, m, self.root)
        self.code = code
        if code:
            gdk = ctypes.CDLL("libgdk-3.so.0")
            gdk.gdk_error_trap_push()                                    # another program may have this key already: then it stays there
            for m in (0, 2, 16, 18):
                self.x.XGrabKey(self.d, code + 8, m, self.root, 0, 1, 1)
            self.x.XSync(self.d, 0)
            gdk.gdk_error_trap_pop_ignored()
        self.x.XFlush(self.d)

    def send(self, code, mods=()):
        was = self.code
        if was:
            self.grab(None)                                              # what we type ourselves must reach the program
        for m in mods:
            self.t.XTestFakeKeyEvent(self.d, m + 8, 1, 0)
        self.t.XTestFakeKeyEvent(self.d, code + 8, 1, 0)
        self.t.XTestFakeKeyEvent(self.d, code + 8, 0, 0)
        for m in reversed(mods):
            self.t.XTestFakeKeyEvent(self.d, m + 8, 0, 0)
        self.x.XSync(self.d, 0)
        if was:
            self.grab(was)


class Heir:
    """A window closes or is minimized: the window manager gives the keyboard to the topmost window, which is this one as long as it stays
    always on top, and as it never takes it, no window had it and nothing could be typed. The next window gets it from here then."""

    def __init__(self, win):
        gi.require_version("Wnck", "3.0")
        from gi.repository import Wnck
        self.Wnck, self.win, self.wait = Wnck, win, 0
        Wnck.set_client_type(Wnck.ClientType.PAGER)
        self.screen = s = Wnck.Screen.get_default()
        s.connect("window-opened", lambda _s, w: w.connect("state-changed", self.soon))
        for n in ("window-closed", "active-window-changed"):
            s.connect(n, self.soon)

    def soon(self, *_):
        if not self.wait:
            self.wait = GLib.timeout_add(150, self.look)

    def look(self):
        self.wait = 0
        g = self.win.get_window()
        a, own = self.screen.get_active_window(), g.get_xid() if g else 0
        if g and (a is None or a.is_minimized() or a.get_xid() == own):
            T = self.Wnck.WindowType
            all_ = [w for w in reversed(self.screen.get_windows_stacked()) if w.get_xid() != own and not w.is_minimized()
                    and w.is_visible_on_workspace(self.screen.get_active_workspace() or w.get_workspace())]
            for w in [w for w in all_ if w.get_window_type() in (T.NORMAL, T.DIALOG, T.UTILITY)] + [w for w in all_ if w.get_window_type() == T.DESKTOP]:
                w.activate(now(self.win))
                break
        return False


class Joystick:
    """The game port of today: the first joystick or game pad."""

    def __init__(self, on_switch):
        self.on_switch, self.fd, self.watch = on_switch, None, 0

    def open(self):
        self.close()
        for n in range(8):
            try:                                                         # it has a joystick's or game pad's buttons (some tablets are "js", too)
                with open("/sys/class/input/js%d/device/capabilities/key" % n) as f:
                    bits = "".join("%016x" % int(x, 16) for x in f.read().split())
                if not int(bits, 16) >> 0x120 & 0xffffffff:
                    continue
                self.fd = os.open("/dev/input/js%d" % n, os.O_RDONLY | os.O_NONBLOCK)
            except (OSError, ValueError):
                continue
            self.watch = GLib.io_add_watch(self.fd, GLib.IOCondition.IN | GLib.IOCondition.HUP | GLib.IOCondition.ERR, self.read)
            return True
        return False

    def read(self, _fd, cond):
        try:
            data = os.read(self.fd, 512)
        except BlockingIOError:
            return True
        except OSError:
            data = b""
        if not data:                                                     # pulled out
            self.watch = 0
            self.close()
            return False
        for i in range(0, len(data) - 7, 8):
            _t, value, kind, _n = struct.unpack_from("IhBB", data, i)
            if kind == 1 and value:
                self.on_switch()
        return True

    def close(self):
        if self.watch:
            GLib.source_remove(self.watch)
        if self.fd is not None:
            os.close(self.fd)
        self.fd, self.watch = None, 0


# ---------------------------------------------------------------- one key
class Key:
    def __init__(self, n, r):
        self.n = n
        self.low, self.up, self.sends, self.y, self.x, self.h, self.w, self.kind, self.show, self.letter, codes = r
        self.pic = PICS.get(self.low)
        self.code = {"lwin": 125, "rwin": 126, "App": 127}.get(self.sends) or (
            119 if codes[0] == 225 else EXT.get(codes[1], 0) if codes[0] == 224 else JAPAN.get(codes[0], codes[0]))
        self.mod = MODS.get(self.code, 0)
        self.lock = LOCKS.get(self.code)
        self.dark = self.kind == 2
        self.pad = self.code in range(71, 84) or self.code in (55, 96, 98) or self.code == 69


class Board(Gtk.DrawingArea):
    """The keys. Its size is the window's; the tables count in units of 3 x 2 2/3 pixels."""

    def __init__(self, app):
        super().__init__()
        self.app, self.keys, self.down, self.under, self.lit = app, [], None, None, ()
        self.units = 202
        E = Gdk.EventMask
        self.add_events(E.BUTTON_PRESS_MASK | E.BUTTON_RELEASE_MASK | E.POINTER_MOTION_MASK | E.LEAVE_NOTIFY_MASK)
        self.connect("draw", self.draw)
        self.connect("button-press-event", self.press)
        self.connect("button-release-event", self.release)
        self.connect("motion-notify-event", self.motion)
        self.connect("leave-notify-event", lambda *_: self.point(None))
        if a11y:
            a11y.items(self, self.names, lambda k: app.hit(self.keys[int(k)]), "panel", "Keys")

    def load(self, table, standard):
        self.keys = [Key(i, r) for i, r in enumerate(table) if r[8] == 3 or r[8] == (2 if standard else 1)]
        self.units = max(k.x + k.w for k in self.keys) + 1
        self.down = self.under = None
        self.lit = ()
        self.refresh()

    def rect(self, k):
        a, b = self.get_allocated_width() / self.units, self.get_allocated_height() / 57
        x, y = round(k.x * a), round(k.y * b)
        return x + 1, y, max(4, round(k.w * a)), max(4, round((k.y + k.h) * b) - y)

    def at(self, x, y):
        for k in self.keys:
            kx, ky, w, h = self.rect(k)
            if kx <= x < kx + w and ky <= y < ky + h:
                return k
        return None

    def refresh(self):
        self.queue_draw()
        if a11y:
            a11y.changed(self)

    def names(self):
        out = []
        for k in self.keys:
            t = k.pic or self.app.text(k)
            n = SAID.get(t, t) or "Space"
            on = "P" if self.app.held(k) or k is self.down else ""
            out.append(a11y.item(k.n, "toggle button" if k.mod or k.lock else "push button", n, *self.rect(k), states="p" + on + ("S" if k in self.lit else "")))
        return out

    def draw(self, _w, cr):
        cr.set_source_rgb(*BACK)
        cr.paint()
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        desc = self.app.font_desc()
        for k in self.keys:
            x, y, w, h = self.rect(k)
            on = k is self.down or self.app.held(k) or k in self.lit
            face = (0, 0, 0) if on else DARK if k.dark else LIGHT
            ink = (1, 1, 1) if on else LIGHT if k.dark else (0, 0, 0)
            cr.set_source_rgb(*face)
            cr.rectangle(x + 1, y, w - 2, h)                             # round corners of one pixel
            cr.rectangle(x, y + 1, w, h - 2)
            cr.fill()
            cr.save()
            cr.rectangle(x, y, w, h)
            cr.clip()
            if k.pic:
                s = surface("osk/%s.png" % ("menu-dn" if k.pic == "menu" and on else k.pic))
                if s:
                    px, py = x + (w - s.get_width()) // 2, y + (h - s.get_height()) // 2
                    if k.pic in ("flag", "menu"):
                        blit(cr, s, px, py)
                    else:                                                # a shape in the colour of the letters
                        cr.set_source_rgb(*ink)
                        p = cairo.SurfacePattern(s)
                        p.set_filter(cairo.FILTER_NEAREST)
                        p.set_matrix(cairo.Matrix(x0=-px, y0=-py))
                        cr.mask(p)
            else:
                t = self.app.text(k)
                if t:
                    lay = PangoCairo.create_layout(cr)
                    lay.set_font_description(desc)
                    a = Pango.AttrList()
                    if self.app.font.get("Underline"):
                        a.insert(Pango.attr_underline_new(Pango.Underline.SINGLE))
                    if self.app.font.get("Strikeout"):
                        a.insert(Pango.attr_strikethrough_new(True))
                    lay.set_attributes(a)
                    lay.set_text(t, -1)
                    lw, lh = lay.get_pixel_size()
                    cr.set_source_rgb(*ink)
                    cr.move_to(x + (w - lw) // 2, y + (h - lh) // 2 + 1)
                    PangoCairo.show_layout(cr, lay)
            cr.restore()
        return True

    # mouse, pen and finger (GTK turns a touch into a click)
    def press(self, _w, ev):
        if ev.button != 1 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        k = self.at(ev.x, ev.y)
        if k:
            self.down = k
            self.app.stop_hover()
            self.app.hit(k)
            self.refresh()
        return True

    def release(self, *_):
        if self.down:
            self.down = None
            self.refresh()
        return True

    def motion(self, _w, ev):
        self.point(self.at(ev.x, ev.y))
        return False

    def point(self, k):
        if k is not self.under:
            self.under = k
            self.app.hover(k)


# ---------------------------------------------------------------- the program
class Osk:
    def __init__(self):
        with open(os.path.join(SHARE, "osk", "keys.json")) as f:
            self.tables = json.load(f)
        self.ini = load_ini("osk")
        c = self.ini["osk"]

        def number(name, default, lo, hi):
            try:
                v = int(c.get(name, default))
            except ValueError:
                v = default
            return v if lo <= v <= hi else default
        self.number = number
        get = lambda n, d: c.get(n, "1" if d else "0") == "1"
        self.standard, self.block, self.top, self.click = get("Standard", 0), get("Block", 0), get("AlwaysOnTop", 1), get("ClickSound", 0)
        self.notice = get("Notice", 1)
        self.keyset = c.get("Keys", "")
        km = Gdk.Keymap.get_default()
        if self.keyset not in ("101", "102", "106"):
            self.keyset = "106" if "jp" in self.layouts() else "101"
        self.mode = c.get("Mode", "click") if c.get("Mode") in ("click", "hover", "scan") else "click"
        self.hover_ms, self.scan_ms = number("Hover", 1000, 500, 3000), number("Scan", 500, 500, 3000)
        self.port, self.key, self.switch = get("Port", 0), get("Key", 1), number("SwitchKey", 29, 29, 39)
        self.font = {"Font": c.get("Font", "MS Shell Dlg"), "Size": number("FontSize", 8, 1, 200), "Bold": get("FontBold", 1), "Italic": get("FontItalic", 0),
                     "Underline": get("FontUnderline", 0), "Strikeout": get("FontStrikeout", 0)}
        self.latched, self.timer, self.scan_timer, self.scan, self.flash = [], 0, 0, None, 0
        self.x = Keys(self.selected)
        self.joy = Joystick(self.selected)

        w = self.win = app_window(S(1, "On-Screen Keyboard"), ICON, True)
        w.set_accept_focus(False)
        w.set_focus_on_map(False)
        w.connect("realize", lambda g: g.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.RESIZE | Gdk.WMFunction.MINIMIZE | Gdk.WMFunction.CLOSE))
        w.connect("destroy", lambda *_: self.end())
        w.connect("configure-event", self.moved)
        self.menu = m = MenuBuilder(w)
        E = lambda *a: a
        self.building = True
        bar = m.build([
            ("_File", [E(self.um_label(), None, self.utility), "-", E("E_xit", None, w.destroy)]),
            ("_Keyboard", [E("radio", "k", "_Enhanced Keyboard", None, lambda: self.choose(standard=False), not self.standard),
                           E("radio", "k", "_Standard Keyboard", None, lambda: self.choose(standard=True), self.standard), "-",
                           E("radio", "l", "_Regular Layout", None, lambda: self.choose(block=False), not self.block),
                           E("radio", "l", "_Block Layout", None, lambda: self.choose(block=True), self.block), "-",
                           E("radio", "n", "10_1 keys", None, lambda: self.choose(keyset="101"), self.keyset == "101"),
                           E("radio", "n", "10_2 keys", None, lambda: self.choose(keyset="102"), self.keyset == "102"),
                           E("radio", "n", "10_6 keys", None, lambda: self.choose(keyset="106"), self.keyset == "106")]),
            ("_Settings", [E("check", "_Always on Top", None, self.set_top, self.top), "-", E("check", "_Use Click Sound", None, self.set_click, self.click), "-",
                           E("_Typing Mode ...", None, self.typing_mode), "-", E("_Font ...", None, self.choose_font)]),
            ("_Help", [E("_Contents", None, lambda: help_topics(w, "osk")), "-", E("_About On-Screen Keyboard...", None, self.about)])])
        self.um_item = bar.get_children()[0].get_submenu().get_children()[0]
        bar.get_children()[0].connect("activate", lambda *_: self.um_item.set_label(self.um_label()))
        self.building = False
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(bar, False, False, 0)
        self.board = Board(self)
        self.board.set_size_request(202, 76)
        box.pack_start(self.board, True, True, 0)
        w.add(box)
        km.connect("state-changed", lambda *_: self.board.refresh())
        km.connect("keys-changed", lambda *_: self.board.refresh())
        self.fill()
        w.set_keep_above(self.top)
        self.place()
        w.connect("map-event", self.shown)
        w.show_all()
        self.heir = Heir(w)
        self.mode_start()

    # -- what is on the keys
    @staticmethod
    def layouts():
        try:
            out = subprocess.run(["setxkbmap", "-query"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3).stdout.decode()
            return next((l.split(":", 1)[1].strip().split(",") for l in out.splitlines() if l.startswith("layout")), [])
        except (OSError, subprocess.SubprocessError):
            return []

    def fill(self):
        self.board.load(self.tables["block" if self.block else self.keyset], self.standard)
        for n in ("102", "106"):                                         # not with Block Layout (the original's Help says so)
            self.menu.items["%s keys" % n].set_sensitive(not self.block)

    def text(self, k):
        if not k.letter or not k.code or k.letter != 1 or k.pad or k.pic or k.code == 57:
            return k.up if self.shift() and k.up and k.up != k.low and not k.code == 119 else k.low if k.low != "jp" else ""
        km = Gdk.Keymap.get_default()
        st = Gdk.ModifierType(0)
        if self.shift():
            st |= Gdk.ModifierType.SHIFT_MASK
        if km.get_caps_lock_state():
            st |= Gdk.ModifierType.LOCK_MASK
        if any(m.code == 100 for m in self.latched):                     # AltGr shows its own letters
            st |= Gdk.ModifierType.MOD5_MASK
        ok, val, *_ = km.translate_keyboard_state(k.code + 8, st, self.group())
        if not ok or not val:
            return "" if k.low == "jp" else k.low
        name = Gdk.keyval_name(val) or ""
        if name.startswith("dead_"):
            return DEAD.get(name[5:], "")
        u = Gdk.keyval_to_unicode(val)
        return chr(u) if u > 32 else "" if k.low == "jp" else k.low

    def group(self):
        class St(ctypes.Structure):
            _fields_ = [("group", ctypes.c_ubyte), ("locked", ctypes.c_ubyte)] + [("n%d" % i, ctypes.c_ushort) for i in range(2)] + [("r", ctypes.c_ubyte * 12)]
        s = St()
        return s.group if self.x.x.XkbGetState(self.x.d, 0x100, ctypes.byref(s)) == 0 else 0

    def shift(self):
        return any(m.mod == 1 for m in self.latched) or bool(Gdk.Keymap.get_default().get_modifier_state() & 1)

    def held(self, k):
        if k in self.latched:
            return True
        km = Gdk.Keymap.get_default()
        if k.mod in (1, 4):
            return bool(km.get_modifier_state() & k.mod)
        return {"caps": km.get_caps_lock_state, "num": km.get_num_lock_state, "scroll": km.get_scroll_lock_state}[k.lock]() if k.lock else False

    def font_desc(self):
        f = self.font
        d = Pango.FontDescription()
        d.set_family("PANELESS MS Shell Dlg" if f["Font"] in ("MS Shell Dlg", "Microsoft Sans Serif", "MS Sans Serif") else f["Font"])
        d.set_weight(Pango.Weight.BOLD if f["Bold"] else Pango.Weight.NORMAL)
        d.set_style(Pango.Style.ITALIC if f["Italic"] else Pango.Style.NORMAL)
        d.set_absolute_size(round(f["Size"] * 96 / 72) * Pango.SCALE)
        return d

    # -- a key is chosen
    def hit(self, k):
        if self.click:
            subprocess.Popen(["canberra-gtk-play", "-f", os.path.join(SHARE, "osk", "click.wav")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if k.mod:
            if k in self.latched:                                        # twice: the key alone (Alt opens the menu bar)
                self.latched.remove(k)
                self.x.send(k.code, [m.code for m in self.latched])
            else:
                self.latched.append(k)
        elif k.code:
            mods, self.latched = [m.code for m in self.latched], []
            self.x.send(k.code, mods)
        self.board.refresh()

    # -- hovering
    def stop_hover(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def hover(self, k):
        self.stop_hover()
        if self.mode == "hover" and k:
            self.timer = GLib.timeout_add(self.hover_ms, self.hovered, k)

    def hovered(self, k):
        self.timer = 0
        if self.board.under is k:
            self.show_down(k)
        return False

    def show_down(self, k):
        """The key looks pressed for a moment."""
        self.board.down = k
        self.hit(k)

        def up():
            if self.board.down is k:
                self.board.down = None
                self.board.refresh()
            return False
        GLib.timeout_add(150, up)

    # -- scanning: rows, then the groups of the row, then the keys of the group
    def rows(self):
        by = {}
        for k in self.board.keys:
            by.setdefault(k.y, []).append(k)
        return [sorted(r, key=lambda k: k.x) for _y, r in sorted(by.items())]

    @staticmethod
    def groups(row):
        out = [[row[0]]]
        for a, b in zip(row, row[1:]):
            if b.x - a.x - a.w > 1 or len(out[-1]) == 5:
                out.append([])
            out[-1].append(b)
        return out

    def mode_start(self):
        self.stop_hover()
        if self.scan_timer:
            GLib.source_remove(self.scan_timer)
        self.scan_timer, self.scan, self.board.lit = 0, None, ()
        self.x.grab(None)
        self.joy.close()
        if self.mode == "scan":
            if self.key:
                self.x.grab(SWITCH_CODE[self.switch])
            if self.port and not self.joy.open():
                GLib.idle_add(lambda: self.say(S(17), "warning") and False)
                if not self.key:
                    self.board.refresh()
                    return
            self.level(self.rows())
            self.scan_timer = GLib.timeout_add(self.scan_ms, self.step)
        self.board.refresh()

    def level(self, parts, up=None):
        self.scan = [parts, 0, 0, up]
        self.board.lit = tuple(parts[0])
        self.board.refresh()

    def step(self):
        parts, at, turns, up = self.scan
        at += 1
        if at == len(parts):
            at, turns = 0, turns + 1
            if up and turns == 2:                                        # nothing chosen twice: back to the rows
                self.level(self.rows())
                return True
        self.scan = [parts, at, turns, up]
        self.board.lit = tuple(parts[at])
        self.board.refresh()
        return True

    def selected(self):
        if self.mode != "scan" or not self.scan or not self.scan_timer:
            return
        part = self.scan[0][self.scan[1]]
        GLib.source_remove(self.scan_timer)
        self.scan_timer = GLib.timeout_add(self.scan_ms, self.step)
        if len(part) == 1:
            self.level(self.rows())
            self.show_down(part[0])
        else:
            g = self.groups(part) if self.scan[3] is None else [[k] for k in part]
            self.level(g if len(g) > 1 else [[k] for k in part], True)

    # -- menus
    def choose(self, standard=None, block=None, keyset=None):
        if self.building:
            return
        w, h = self.win.get_size()
        if standard is not None and standard != self.standard:           # the window becomes a third narrower, or wider again
            self.standard = standard
            self.win.resize(max(210, w * 2 // 3 if standard else w * 3 // 2), h)
        if block is not None:
            self.block = block
            if block and self.keyset != "101":
                self.menu.items["101 keys"].set_active(True)
        if keyset:
            self.keyset = keyset
        self.latched = []
        self.fill()
        self.mode_start()
        self.save()

    def set_top(self, on):
        if not self.building:
            self.top = on
            self.win.set_keep_above(on)
            self.save()

    def set_click(self, on):
        if not self.building:
            self.click = on
            self.save()

    def say(self, text, kind="info"):
        def front():
            for d in Gtk.Window.list_toplevels():
                if isinstance(d, Gtk.MessageDialog) and d.get_mapped():
                    d.present_with_time(now(d))
            return False
        GLib.timeout_add(100, front)
        self.back(lambda: message(self.win, S(1, "On-Screen Keyboard"), text, kind))

    def run(self, d):
        """Our boxes lie over the keyboard, also when it is always on top."""
        d.set_keep_above(self.top)
        was = Gdk.Screen.get_default().get_active_window()
        d.show_all()
        d.present_with_time(now(d))                                      # the keyboard has no focus to hand on: ask for it
        return self.back(d.run, was)

    def back(self, fn, was=None):
        """After a box of ours the window that was typed into goes on."""
        was = was or Gdk.Screen.get_default().get_active_window()
        r = fn()
        if was is not None and not was.is_destroyed():
            GLib.idle_add(lambda: was.focus(now(self.win)) and False)
        return r

    def typing_mode(self):
        d = dialog(self.win, "osk", 184)
        p = d.page
        v = {"hover": self.hover_ms // 100, "scan": self.scan_ms // 100}
        opts = [self.port, self.key, self.switch]
        show = lambda n: "%.1f" % (n / 10)

        def read(e):
            try:
                return max(5, min(30, round(float(e.get_text().replace(",", ".")) * 10)))
            except ValueError:
                return None

        def look(*_):
            for on, ids in ((p.check(14), (1062, 20, 18, 1044)), (p.check(15), (1063, 21, 19, 1045, 1040))):
                for i in ids:
                    p.sensitive(i, on)
        for cid, ed, key in ((18, 20, "hover"), (19, 21, "scan")):
            e = p.w[ed]
            e.set_text(show(v[key]))

            def step(n, e=e, key=key):
                x = read(e)
                e.set_text(show(max(5, min(30, (v[key] if x is None else x) + n))))
            p.w[cid].cb = step

            def key_step(_w, ev, step=step):
                n = {Gdk.KEY_Up: 1, Gdk.KEY_Down: -1}.get(ev.keyval)
                if n:
                    step(n)
                return bool(n)
            e.connect("key-press-event", key_step)
            e.set_activates_default(True)
        p.check({"click": 1005, "hover": 14, "scan": 15}[self.mode], True)
        for i in (1005, 14, 15):
            p.on(i, "toggled", look)
        p.click(1040, lambda: self.scanning(d, opts))
        look()
        if self.run(d) == Gtk.ResponseType.OK:
            self.mode = "hover" if p.check(14) else "scan" if p.check(15) else "click"
            h, s = read(p.w[20]), read(p.w[21])
            self.hover_ms, self.scan_ms = (h or v["hover"]) * 100, (s or v["scan"]) * 100
            self.port, self.key, self.switch = opts
            self.save()
            d.destroy()
            self.mode_start()
        else:
            d.destroy()

    def scanning(self, parent, opts):
        d = dialog(parent, "osk", 185)
        p = d.page
        p.combo(1043, [S(i, t) for i, t in SWITCH], next(n for n, (i, _t) in enumerate(SWITCH) if i == opts[2]))
        p.check(1041, opts[0])
        p.check(1042, opts[1])
        look = lambda *_: p.sensitive(1043, p.check(1042))
        p.on(1042, "toggled", look)
        look()
        if self.run(d) == Gtk.ResponseType.OK:
            opts[:] = [p.check(1041), p.check(1042), SWITCH[max(0, p.w[1043].get_active())][0]]
        d.destroy()

    def choose_font(self):
        from .fontdlg import choose
        f = self.back(lambda: choose(self.win, dict(self.font, Font="Microsoft Sans Serif" if self.font["Font"] == "MS Shell Dlg" else self.font["Font"]), effects=False))
        if f:
            self.font.update({k: f[k] for k in self.font if k in f})
            self.board.refresh()
            self.save()

    def about(self):
        d = dialog(self.win, "osk", 148, custom={1067: link}, closers=())
        p = d.page
        self.picture(p)
        p.sensitive(1047, False)                                         # the maker's advertisement: there is nothing to go to any more
        pic = Gtk.Image()
        pic.set_from_surface(surface("osk/madenta.png"))
        Gtk.Fixed.put(p, pic, *p.ctrl[1059].px()[:2])
        self.run(d)
        d.destroy()

    @staticmethod
    def picture(p):
        for c in p.ctrls:
            if c.text == "APP_OSK":
                i = Gtk.Image.new_from_icon_name(ICON, Gtk.IconSize.DND)
                i.set_pixel_size(32)
                Gtk.Fixed.put(p, i, *c.px()[:2])

    def first_use(self):
        d = dialog(self.win, "osk", 266, custom={1086: link})
        self.picture(d.page)
        self.run(d)
        if d.page.check(1058):
            self.notice = False
            self.save()
        d.destroy()
        return False

    # -- Utility Manager
    def um_file(self):
        return os.path.join(GLib.get_user_config_dir(), "paneless", "utilman.json")

    def um_conf(self):
        try:
            with open(self.um_file()) as f:
                c = json.load(f)
            return c if isinstance(c, dict) else {}
        except (OSError, ValueError):
            return {}

    def um_label(self):
        return (S(27) if self.um_conf().get("clients", {}).get("osk", True) else S(26)).replace("&", "_")

    def utility(self):
        c = self.um_conf()
        on = not c.setdefault("clients", {}).get("osk", True)            # Windows 2000 is delivered with it on the list
        c["clients"]["osk"] = on
        if len(c) == 1:
            c["narrator"] = True                                         # Utility Manager's own default, no file until now
        if not on:
            c["osk"] = False
            try:
                os.remove(os.path.join(GLib.get_user_config_dir(), "autostart", "paneless-utilman-osk.desktop"))
            except OSError:
                pass
        os.makedirs(os.path.dirname(self.um_file()), exist_ok=True)
        with open(self.um_file() + ".new", "w") as f:
            json.dump(c, f)
        os.replace(self.um_file() + ".new", self.um_file())
        self.um_item.set_label(self.um_label())                          # now, so that the menu opens wide enough

    # -- window
    def place(self):
        c = self.ini["osk"]
        w, h = self.number("Width", 0, 210, 9999), self.number("Height", 0, 95, 9999)
        if not w or not h:
            w, h = (411 if self.standard else 606), 171                  # 612 x 195 with its frame, as in the original
        d = Gdk.Display.get_default()
        a = (d.get_primary_monitor() or d.get_monitor(0)).get_workarea()
        w, h = min(w, a.width - 8), min(h, a.height - 30)
        self.win.set_default_size(w, h)
        try:
            x, y = int(c["X"]), int(c["Y"])
        except (KeyError, ValueError):
            x, y = a.x + (a.width - w - 6) // 2, a.y + a.height - h - 24
        self.win.move(max(a.x, min(x, a.x + a.width - w - 6)), max(a.y, min(y, a.y + a.height - h - 24)))

    def shown(self, w, _ev):
        """Three times and never at every change: the window manager writes the state anew each time it is asked"""
        for ms in (150, 800, 2500):
            GLib.timeout_add(ms, lambda: self.x.calm(w.get_window().get_xid()) if w.get_mapped() else None)
        return False

    def moved(self, *_):
        self.at = self.win.get_position() + self.win.get_size()
        return False

    def save(self):
        c = self.ini["osk"]
        put = lambda n, v: c.__setitem__(n, str(int(v)) if isinstance(v, (bool, int)) else str(v))
        for n, v in (("Standard", self.standard), ("Block", self.block), ("Keys", self.keyset), ("AlwaysOnTop", self.top), ("ClickSound", self.click),
                     ("Mode", self.mode), ("Hover", self.hover_ms), ("Scan", self.scan_ms), ("Port", self.port), ("Key", self.key), ("SwitchKey", self.switch),
                     ("Notice", self.notice), ("Font", self.font["Font"]), ("FontSize", self.font["Size"]), ("FontBold", self.font["Bold"]),
                     ("FontItalic", self.font["Italic"]), ("FontUnderline", self.font["Underline"]), ("FontStrikeout", self.font["Strikeout"])):
            put(n, v if v is not None else False)
        for n, v in zip(("X", "Y", "Width", "Height"), getattr(self, "at", ())):
            put(n, v)
        try:
            save_ini("osk", self.ini)
        except OSError:                                                  # a full disk: it goes on with what it has
            pass

    def end(self):
        self.save()
        self.x.grab(None)
        self.joy.close()
        GLib.timeout_add(200, lambda: os._exit(0))                       # an open box has its own loop
        if Gtk.main_level():
            Gtk.main_quit()


DEAD = {"grave": "`", "acute": "\u00b4", "circumflex": "^", "tilde": "~", "diaeresis": "\u00a8", "abovering": "\u00b0", "cedilla": "\u00b8", "caron": "\u02c7",
        "macron": "\u00af", "breve": "\u02d8", "abovedot": "\u02d9", "doubleacute": "\u02dd", "ogonek": "\u02db", "stroke": "/", "belowdot": ".",
        "greek": "\u00b5", "iota": "\u037a", "tonos": "\u0384"}


def now(w):
    try:
        gi.require_version("GdkX11", "3.0")
        from gi.repository import GdkX11
        return GdkX11.x11_get_server_time(w.get_window())
    except (ImportError, ValueError, TypeError):
        return Gdk.CURRENT_TIME


def link(c):
    u = c.text.replace("<A>", "").replace("</A>", "")
    b = Gtk.Label(xalign=0)
    b.set_markup('<a href="%s">%s</a>' % (u, u))
    return b


def main(argv):
    GLib.set_prgname("osk")
    try:                                                                 # one keyboard is enough
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        r = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName",
                          GLib.Variant("(su)", ("org.paneless.OnScreenKeyboard", 4)), None, 0, 2000, None).unpack()[0]
        if r != 1:
            return 0
    except GLib.Error:
        pass
    o = Osk()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, lambda: o.win.destroy() or False)      # Utility Manager > Stop, log off
    if o.notice:
        GLib.idle_add(o.first_use)
    Gtk.main()
    return 0
