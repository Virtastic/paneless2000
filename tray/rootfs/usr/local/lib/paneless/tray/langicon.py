"""PANELESS: the language indicator (internat.exe): the active input locale's two letters on the taskbar, shown only while there is
more than one. A click offers the locales, a right click Properties. Keyboard Properties > Input Locales switches it off.
It also keeps which input locale each window uses, once the owner has set input locales in the control panel (inputs.py), listens to the key
sequences of single locales, and loads the input methods (ime.py) only while there is one in the list."""
import ctypes
import os
import re
import subprocess
import sys

import gi
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo
import cairo
import inputs
import trayconf

COUNTRY = {'us': 'English (United States)', 'gb': 'English (United Kingdom)', 'ca': 'English (Canada)',
           'de': 'German (Germany)', 'at': 'German (Austria)', 'ch': 'German (Switzerland)', 'fr': 'French (France)',
           'es': 'Spanish (Traditional Sort)', 'latam': 'Spanish (Mexico)', 'it': 'Italian (Italy)',
           'pt': 'Portuguese (Portugal)', 'br': 'Portuguese (Brazil)', 'nl': 'Dutch (Netherlands)'}


def lang_code(layout):
    """The two letters of the taskbar's language box: the first two of Windows' own short name of the language (JPN, CHS, KOR), not the ISO code."""
    return {'us': 'EN', 'gb': 'EN', 'ca': 'EN', 'au': 'EN', 'za': 'EN', 'at': 'DE', 'ch': 'DE', 'be': 'FR', 'latam': 'ES',
            'br': 'PT', 'jp': 'JP', 'cn': 'CH', 'tw': 'CH', 'kr': 'KO', 'cz': 'CS', 'dk': 'DA', 'gr': 'EL', 'se': 'SV', 'ua': 'UK',
            'il': 'HE', 'in': 'HI', 'rs': 'SR', 'si': 'SL', 'ee': 'ET', 'ir': 'FA', 'vn': 'VI', 'by': 'BE',
            'al': 'SQ', 'ba': 'BS', 'ara': 'AR'}.get(layout, layout.upper()[:2])


def name(layout):
    if layout in COUNTRY:
        return COUNTRY[layout]
    try:
        with open("/usr/share/X11/xkb/rules/evdev.lst", encoding="utf-8") as f:
            m = re.search(r"^! layout$.*?^\s+%s\s+(.+?)$" % re.escape(layout), f.read(), re.M | re.S)
        return m[1] if m else layout.upper()
    except OSError:
        return layout.upper()


def code_of(entry):
    return inputs.locales()[entry[0]][0] if entry[0] else lang_code(inputs.keyboard(entry)[0])


def name_of(entry):
    return inputs.locales()[entry[0]][2] if entry[0] else name(inputs.keyboard(entry)[0])


class XkbState(ctypes.Structure):
    _fields_ = [("group", ctypes.c_ubyte), ("locked_group", ctypes.c_ubyte), ("base_group", ctypes.c_ushort),
                ("latched_group", ctypes.c_ushort), ("mods", ctypes.c_ubyte), ("more", ctypes.c_ubyte * 8), ("buttons", ctypes.c_ushort),
                ("rest", ctypes.c_ubyte * 8)]


CORE_KBD, NEW_KEYBOARD, STATE, GROUP_STATE, MOD_STATE = 0x100, 0, 2, 0x10, 1
MOD_KEYS, LEFT_ALT, RIGHT_ALT = {37, 105, 50, 62, 64, 108, 133, 134, 66, 77}, 64, 108       # Ctrl, Shift, Alt, Windows, the two locks
PROPERTY_NOTIFY, KEY_PRESS, PROPERTY_MASK = 28, 2, 1 << 22
SHIFT, LOCK, CONTROL, ALT, NUM = 1, 2, 4, 8, 16
ULONG, VOID, UINT, INT = ctypes.c_ulong, ctypes.c_void_p, ctypes.c_uint, ctypes.c_int
ON_ERROR = ctypes.CFUNCTYPE(INT, VOID, VOID)


class LangIcon:
    def __init__(self, tray):
        self.tray, self.icon, self.d, self.pending = tray, None, None, 0
        self.entries, self.groups, self.use, self.kept = [("00000409", "00000409")], [("us", "")], [0], False
        self.cur, self.win, self.wins, self.ime, self.chord, self.spoiled = 0, 0, {}, None, 0, False
        self.grabs, self.codes, self.keys = [], {}, {}
        if not hasattr(tray, "ime_icon"):
            tray.ime_icon = None
        x = self.x = ctypes.CDLL("libX11.so.6")
        x.XOpenDisplay.restype = VOID
        for f in ("XkbGetState", "XkbLockGroup", "XkbSelectEvents", "XkbSelectEventDetails", "XPending", "XNextEvent", "XFlush",
                  "XConnectionNumber", "XkbQueryExtension", "XDefaultRootWindow", "XInternAtom", "XSelectInput", "XGetWindowProperty", "XFree",
                  "XGrabKey", "XUngrabKey", "XKeysymToKeycode", "XQueryKeymap",
                  "XChangeProperty", "XDeleteProperty"):
            getattr(x, f).argtypes = [VOID] + {"XkbGetState": [UINT, VOID],
                "XkbLockGroup": [UINT, UINT], "XkbSelectEvents": [UINT, ULONG, ULONG],
                "XkbSelectEventDetails": [UINT, UINT, ULONG, ULONG], "XNextEvent": [VOID], "XkbQueryExtension": [VOID] * 5,
                "XInternAtom": [ctypes.c_char_p, INT], "XSelectInput": [ULONG, ctypes.c_long],
                "XGetWindowProperty": [ULONG, ULONG, ctypes.c_long, ctypes.c_long, INT, ULONG, VOID, VOID, VOID, VOID, VOID],
                "XGrabKey": [INT, UINT, ULONG, INT, INT, INT], "XUngrabKey": [INT, UINT, ULONG], "XKeysymToKeycode": [ULONG], "XQueryKeymap": [VOID],
                "XChangeProperty": [ULONG, ULONG, ULONG, INT, INT, VOID, INT], "XDeleteProperty": [ULONG, ULONG]}.get(f, [])
        x.XDefaultRootWindow.restype = x.XInternAtom.restype = ULONG
        x.XKeysymToKeycode.restype = ctypes.c_ubyte
        self.d = x.XOpenDisplay(None)                # an own connection: GTK knows nothing of these events
        if not self.d or not x.XkbQueryExtension(self.d, None, None, None, None, None):
            self.d = None
            return
        x.XkbSelectEvents(self.d, CORE_KBD, 1 << NEW_KEYBOARD, 1 << NEW_KEYBOARD)
        x.XkbSelectEventDetails(self.d, CORE_KBD, STATE, GROUP_STATE, GROUP_STATE)
        x.XFlush(self.d)
        GLib.io_add_watch(x.XConnectionNumber(self.d), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, self.on_x)
        os.makedirs(os.path.dirname(inputs.PATH), exist_ok=True)
        self.files = []
        for p in (inputs.PATH, inputs.KEYS):                # the control panel wrote another list
            mon = Gio.File.new_for_path(p).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
            mon.connect("changed", lambda *_: self.soon())
            self.files.append(mon)
        self.read_layouts()

    def soon(self):
        if not self.pending:                                # several in a row when the layouts change
            self.pending = GLib.timeout_add(300, self.read_layouts)

    # ---------------------------------------------------------------- what the X server tells
    def on_x(self, _fd, cond):
        if cond & GLib.IO_HUP:
            return False
        self.drain()
        return True

    def drain(self):
        """Everything that has come. Also called after a question to the X server outside of on_x: its answer can bring events along, and then
        nothing is left on the connection that would wake us."""
        ev = (ctypes.c_long * 24)()
        while self.x.XPending(self.d):
            self.x.XNextEvent(self.d, ev)
            typ = ctypes.cast(ev, ctypes.POINTER(INT))[0]
            if typ == PROPERTY_NOTIFY:
                if ev[5] == self.a_active:                  # XPropertyEvent: type, serial, send_event, display, window, atom
                    self.window_changed()
                elif ev[5] == self.a_list:                  # a window that comes later can have the number of one that is gone
                    there = set(self.prop(self.root, self.a_list))
                    self.wins = {w: st for w, st in self.wins.items() if w in there or not w}
                continue
            if typ == KEY_PRESS:
                self.key(ctypes.cast(ctypes.addressof(ev) + 84, ctypes.POINTER(UINT))[0])       # XKeyEvent.keycode
                continue
            kind = ctypes.cast(ctypes.addressof(ev) + 5 * ctypes.sizeof(ctypes.c_long), ctypes.POINTER(INT))[0]
            if typ > 63 and kind == NEW_KEYBOARD:
                self.soon()
            elif typ > 63 and kind == STATE:
                n = ctypes.cast(ev, ctypes.POINTER(UINT))   # XkbStateNotifyEvent: what it was then, not what it is when we get to it
                key = ctypes.cast(ev, ctypes.POINTER(ctypes.c_ubyte))
                self.chord_changed(n[17], n[23], key[96] if key[97] == KEY_PRESS else 0)
                self.group_changed()
        self.update()

    def state(self):
        st = XkbState()
        self.x.XkbGetState(self.d, CORE_KBD, ctypes.byref(st))
        return st

    def read_layouts(self):
        self.pending = 0
        try:
            out = subprocess.run(["setxkbmap", "-query"], capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        q = dict(re.findall(r"^(layout|variant|options):[ \t]*(\S*)", out, re.M))
        lay, var = (q.get("layout") or "us").split(","), q.get("variant", "").split(",")
        now = [(n, var[i] if i < len(var) else "") for i, n in enumerate(lay) if n]
        old = (self.entries, self.kept)
        self.entries, self.kept = inputs.load(now)
        if self.kept:
            self.groups, self.use = inputs.plan(self.entries)
        else:
            self.groups, self.use = now, list(range(len(now)))
        self.options = q.get("options", "")
        if (self.entries, self.kept) != old:
            # every window keeps its input locale; one whose locale was removed gets the default
            at = {n: self.entries.index(e) for n, e in enumerate(old[0]) if e in self.entries}
            self.wins = {w: {"cur": at.get(st["cur"], 0), "ime": {}} for w, st in self.wins.items()}
            self.cur = at.get(self.cur, 0)
            self.track(self.kept and (len(self.entries) > 1 or any(map(inputs.engine, self.entries))))
            if not self.kept:
                self.cur = min(self.state().locked_group, len(self.entries) - 1)
        self.keys = inputs.load_keys()
        self.grab_keys()
        self.start_ime()
        self.apply()
        self.drain()
        return False

    # ---------------------------------------------------------------- each window its own input locale
    tracking = False

    def track(self, on):
        if on == self.tracking:
            return
        self.tracking = on
        x = self.x
        if on and not hasattr(self, "root"):
            self.root = x.XDefaultRootWindow(self.d)
            self.a_active, self.a_for, self.a_state, self.a_full, self.a_type, self.a_desk, self.a_dock, self.a_list = (
                x.XInternAtom(self.d, n, 0) for n in (b"_NET_ACTIVE_WINDOW", b"WM_TRANSIENT_FOR", b"_NET_WM_STATE", b"_NET_WM_STATE_FULLSCREEN",
                                                      b"_NET_WM_WINDOW_TYPE", b"_NET_WM_WINDOW_TYPE_DESKTOP", b"_NET_WM_WINDOW_TYPE_DOCK",
                                                      b"_NET_CLIENT_LIST"))
            mine = self.d                                   # a window can be gone before we ask it something: no reason to fall over
            x.XSetErrorHandler.restype, x.XSetErrorHandler.argtypes = VOID, [VOID]
            prev = []

            def on_error(d, e):
                return 0 if d == mine or not prev[0] else ctypes.cast(prev[0], ON_ERROR)(d, e)
            self.on_error = ON_ERROR(on_error)
            prev.append(x.XSetErrorHandler(self.on_error))
        x.XSelectInput(self.d, self.root, PROPERTY_MASK if on else 0)
        x.XkbSelectEventDetails(self.d, CORE_KBD, STATE, GROUP_STATE | MOD_STATE, GROUP_STATE | (MOD_STATE if on else 0))
        x.XFlush(self.d)
        if on:
            self.window_changed()

    def prop(self, win, atom):
        """A property of 32 bit values, [] when it is not there"""
        typ, fmt, n, left, data = ULONG(), INT(), ULONG(), ULONG(), VOID()
        if self.x.XGetWindowProperty(self.d, win, atom, 0, 4096, 0, 0, ctypes.byref(typ), ctypes.byref(fmt), ctypes.byref(n), ctypes.byref(left),
                                     ctypes.byref(data)) or not data.value:
            return []
        out = list(ctypes.cast(data, ctypes.POINTER(ULONG))[:n.value]) if fmt.value == 32 else []
        self.x.XFree(data)
        return out

    def window_changed(self):
        win = (self.prop(self.root, self.a_active) or [0])[0]
        for _i in range(8):                                 # a dialog box belongs to its window, as in Windows (one thread, one input locale)
            up = (self.prop(win, self.a_for) or [0])[0] if win else 0
            if up in (0, self.root):
                break
            win = up
        self.kind = self.prop(win, self.a_type) if win else []
        self.full = win and self.a_full in self.prop(win, self.a_state)
        if not win or win == self.win and win in self.wins:     # a menu or the taskbar: nothing changes
            return
        self.win = win
        self.cur = self.mine()["cur"]
        self.apply()
        self.update()

    def mark(self, on):
        """ime.py: something is being composed (keys/paneless-keys-module.c asks for this)"""
        atom, one = self.x.XInternAtom(self.d, b"_PANELESS_COMPOSING", 0), (ctypes.c_ulong * 1)(1)
        if on:
            self.x.XChangeProperty(self.d, self.x.XDefaultRootWindow(self.d), atom, 6, 32, 0, one, 1)      # 6: XA_CARDINAL
        else:
            self.x.XDeleteProperty(self.d, self.x.XDefaultRootWindow(self.d), atom)
        self.x.XFlush(self.d)

    def mine(self):
        """What the window in use has set; a new one begins with the default input locale"""
        return self.wins.setdefault(self.win if self.tracking else 0, {"cur": 0 if self.tracking else self.cur, "ime": {}})

    def has_window(self):
        return bool(self.win) and not self.full and not (self.a_desk in self.kind or self.a_dock in self.kind)

    # ---------------------------------------------------------------- switching
    def group_changed(self):
        """The X server's own key sequence, as it was before the owner set input locales here, or another program"""
        g = self.state().locked_group
        if not self.kept:
            self.cur = min(g, len(self.entries) - 1)
            return
        if g == self.use[self.cur] or len(self.entries) < 2:
            return
        self.cur = self.use.index(g) if g in self.use else 0
        self.mine()["cur"] = self.cur
        self.apply()

    def switch(self, n):
        self.cur = n
        self.mine()["cur"] = n
        self.apply()
        self.update()

    def apply(self):
        """Keyboard and input method as the input locale in use wants them"""
        g = self.use[self.cur] if self.cur < len(self.use) else 0
        if self.state().locked_group != g:
            self.x.XkbLockGroup(self.d, CORE_KBD, g)
            self.x.XFlush(self.d)
        if self.ime:
            e = self.entries[self.cur]
            st = self.mine()["ime"].setdefault(self.cur, None) or self.ime.fresh(e)
            self.mine()["ime"][self.cur] = st
            self.ime.use(e, st)

    def start_ime(self):
        want = [inputs.engine(e) for e in self.entries if inputs.engine(e)] if self.kept else []
        if want and self.ime is None and os.path.exists("/usr/bin/fcitx5"):
            try:
                import ime
                self.ime = ime.Ime(self)
            except Exception as e:                          # the indicator works without it
                print("paneless-tray: ime:", e, file=sys.stderr)
        if self.ime:
            self.ime.run(want)

    # ---------------------------------------------------------------- the key sequence of one input locale
    def sequences(self):
        """[(modifier, keysym, entry number)]"""
        out = []
        for i, e in enumerate(self.entries):
            m = re.match(r"(ctrl|alt)\+(?:shift\+)?([0-9]|grave|asciitilde)\Z", self.keys.get("%s:%s" % e, ""))
            if m:
                out.append((ALT if m[1] == "alt" else CONTROL, ord(m[2]) if m[2].isdigit() else 0x60, i))
        return out

    def grab_keys(self):
        for code, mods in self.grabs:
            self.x.XUngrabKey(self.d, code, mods, self.x.XDefaultRootWindow(self.d))
        self.grabs, self.codes = [], {}
        for mod, sym, i in self.sequences() if self.kept else ():
            code = self.x.XKeysymToKeycode(self.d, sym)
            if code:
                self.codes[code] = i
                for extra in (0, LOCK, NUM, LOCK | NUM):
                    self.grab(code, mod | SHIFT | extra)
        self.x.XFlush(self.d)

    def grab(self, code, mods):
        self.x.XGrabKey(self.d, code, mods, self.x.XDefaultRootWindow(self.d), 0, 1, 1)
        self.grabs.append((code, mods))

    def key(self, code):
        self.spoiled = True
        if code in self.codes:
            self.switch(self.codes[code])

    left = True

    def chord_changed(self, mods, buttons, pressed):
        """Left Alt+Shift or Ctrl+Shift alone, let go again: the next input locale. With another key or a click in between it was that program's
        own sequence (Ctrl+Shift+arrow), which the X server's way of switching breaks; so this is done here."""
        need = {"alt": ALT | SHIFT, "ctrl": CONTROL | SHIFT}.get(self.keys.get("switch")) if self.kept and len(self.entries) > 1 else None
        if pressed in (LEFT_ALT, RIGHT_ALT):
            self.left = pressed == LEFT_ALT
        held = need and mods & 255 & ~(LOCK | NUM) == need
        if held and not self.chord:
            self.spoiled = bool(buttons) or need & ALT and not self.left
            self.chord = GLib.timeout_add(10, self.look_again)
            self.look_chord()
        elif self.chord and not held:
            GLib.source_remove(self.chord)
            self.chord = 0
            if not self.spoiled:
                self.switch((self.cur + 1) % len(self.entries))

    def look_again(self):
        self.look_chord()
        if self.x.XPending(self.d):
            self.drain()
        return bool(self.chord)

    def look_chord(self):
        bits = (ctypes.c_ubyte * 32)()
        self.x.XQueryKeymap(self.d, bits)
        if {i * 8 + b for i in range(32) for b in range(8) if bits[i] >> b & 1} - MOD_KEYS or self.state().buttons:
            self.spoiled = True

    # ---------------------------------------------------------------- the icons
    def update(self):
        if not self.d:
            return
        icon = self.tray.shown("lang_icon", "Language indicator", self.press, self.update,
                               len(self.entries) > 1 and trayconf.get("language"))
        if icon:
            e = self.entries[self.cur]
            icon.set_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(self.picture(code_of(e)))))
            icon.set_tooltip_text(name_of(e) if not inputs.engine(e) else inputs.layouts()[e[1]][0])
        self.ime_icon()

    def ime_icon(self):
        if not self.ime:
            return
        p = self.ime.picture()
        icon = self.tray.shown("ime_icon", "Input Method", self.ime_press, self.ime_icon, bool(p) and trayconf.get("language"))
        if icon and p:
            icon.set_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(self.scaled(p[0]))))
            icon.set_tooltip_text(p[1])

    @staticmethod
    def scaled(pic):
        """An IME's 16 x 16 picture, doubled dot for dot on a sharp screen"""
        src = os.path.join(inputs.DIR, "pic", pic + ".png")
        scale = max(1, Gdk.Screen.get_default().get_monitor_scale_factor(0))
        f = os.path.join(GLib.get_user_cache_dir(), "paneless-tray", "ime-%s@%d.png" % (pic, scale))
        if scale == 1:
            return src
        if not os.path.exists(f):
            os.makedirs(os.path.dirname(f), exist_ok=True)
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 16 * scale, 16 * scale)
            cr = cairo.Context(s)
            cr.scale(scale, scale)
            cr.set_source_surface(cairo.ImageSurface.create_from_png(src))
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
            s.write_to_png(f)
        return f

    def ime_press(self, _icon, ev):
        if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button in (1, 3):
            self.ime.bar_menu(ev)
        return True

    @staticmethod
    def picture(code):
        scale = max(1, Gdk.Screen.get_default().get_monitor_scale_factor(0))
        d = os.path.join(GLib.get_user_cache_dir(), "paneless-tray")
        f = os.path.join(d, "lang-%s@%d.png" % (code, scale))
        if not os.path.exists(f):
            os.makedirs(d, exist_ok=True)
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 16 * scale, 16 * scale)
            cr = cairo.Context(s)
            cr.set_source_rgb(10 / 255, 36 / 255, 106 / 255)     # the highlight colour of Windows Standard
            cr.paint()
            cr.scale(scale, scale)
            lay = PangoCairo.create_layout(cr)
            lay.set_font_description(Pango.FontDescription("Tahoma 8"))
            lay.set_text(code, -1)
            w, h = lay.get_pixel_size()
            cr.set_source_rgb(1, 1, 1)
            cr.move_to((16 - w) // 2, (16 - h) // 2)
            PangoCairo.show_layout(cr, lay)
            s.write_to_png(f)
        return f

    def press(self, icon, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS or ev.button not in (1, 3):
            return True
        if ev.button == 3:
            self.tray.menu(ev, ("P_roperties", lambda: GLib.spawn_async(["paneless-cpl2", "keyboard", "Input Locales"],
                                                                         flags=GLib.SpawnFlags.SEARCH_PATH)))
            return True
        m, first = Gtk.Menu(), None
        langs = [e[0] for e in self.entries]
        for i, e in enumerate(self.entries):
            what = name_of(e)
            if inputs.engine(e):                            # an input method goes by its own name
                what = inputs.layouts()[e[1]][0]
            elif e[0] and langs.count(e[0]) > 1:
                what += " - " + inputs.layouts()[e[1]][0]
            it = Gtk.RadioMenuItem(label="%s  %s" % (code_of(e), what), group=first)
            first = first or it
            it.set_active(i == self.cur)
            it.connect("activate", lambda w, n=i: w.get_active() and (self.switch(n), self.drain()))
            m.append(it)
        m.show_all()
        m.connect("selection-done", lambda *_: GLib.idle_add(m.destroy))
        m.popup(None, None, Gtk.StatusIcon.position_menu, icon, ev.button, ev.time)
        return True
