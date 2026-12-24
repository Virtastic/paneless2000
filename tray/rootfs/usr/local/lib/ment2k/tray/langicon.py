"""MENT2K: the language indicator (internat.exe): the active input locale's two letters on the taskbar, shown only while there is
more than one. A click offers the locales, a right click Properties. Keyboard Properties > Input Locales switches it off."""
import ctypes
import os
import re
import subprocess

import gi
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo
import cairo
import trayconf

COUNTRY = {'us': 'English (United States)', 'gb': 'English (United Kingdom)', 'ca': 'English (Canada)',
           'de': 'German (Germany)', 'at': 'German (Austria)', 'ch': 'German (Switzerland)', 'fr': 'French (France)',
           'es': 'Spanish (Traditional Sort)', 'latam': 'Spanish (Mexico)', 'it': 'Italian (Italy)',
           'pt': 'Portuguese (Portugal)', 'br': 'Portuguese (Brazil)', 'nl': 'Dutch (Netherlands)'}


def lang_code(layout):
    """The two letters of the taskbar's language box (the language's, not the country's)."""
    return {'us': 'EN', 'gb': 'EN', 'ca': 'EN', 'au': 'EN', 'za': 'EN', 'at': 'DE', 'ch': 'DE', 'be': 'FR', 'latam': 'ES',
            'br': 'PT', 'jp': 'JA', 'cn': 'ZH', 'kr': 'KO', 'cz': 'CS', 'dk': 'DA', 'gr': 'EL', 'se': 'SV', 'ua': 'UK',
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


class XkbState(ctypes.Structure):
    _fields_ = [("group", ctypes.c_ubyte), ("locked_group", ctypes.c_ubyte), ("base_group", ctypes.c_ushort),
                ("latched_group", ctypes.c_ushort), ("rest", ctypes.c_ubyte * 16)]


CORE_KBD, NEW_KEYBOARD, STATE, GROUP_STATE = 0x100, 0, 2, 0x10


class LangIcon:
    def __init__(self, tray):
        self.tray, self.icon, self.d, self.layouts, self.pending = tray, None, None, [], 0
        x = self.x = ctypes.CDLL("libX11.so.6")
        x.XOpenDisplay.restype = ctypes.c_void_p
        for f in ("XkbGetState", "XkbLockGroup", "XkbSelectEvents", "XkbSelectEventDetails", "XPending", "XNextEvent", "XFlush",
                  "XConnectionNumber", "XkbQueryExtension"):
            getattr(x, f).argtypes = [ctypes.c_void_p] + {"XkbGetState": [ctypes.c_uint, ctypes.c_void_p],
                "XkbLockGroup": [ctypes.c_uint, ctypes.c_uint], "XkbSelectEvents": [ctypes.c_uint, ctypes.c_ulong, ctypes.c_ulong],
                "XkbSelectEventDetails": [ctypes.c_uint, ctypes.c_uint, ctypes.c_ulong, ctypes.c_ulong], "XNextEvent": [ctypes.c_void_p],
                "XkbQueryExtension": [ctypes.c_void_p] * 5}.get(f, [])
        self.d = x.XOpenDisplay(None)                # an own connection: GTK knows nothing of these events
        if not self.d or not x.XkbQueryExtension(self.d, None, None, None, None, None):
            self.d = None
            return
        x.XkbSelectEvents(self.d, CORE_KBD, 1 << NEW_KEYBOARD, 1 << NEW_KEYBOARD)
        x.XkbSelectEventDetails(self.d, CORE_KBD, STATE, GROUP_STATE, GROUP_STATE)
        x.XFlush(self.d)
        GLib.io_add_watch(x.XConnectionNumber(self.d), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, self.on_x)
        self.read_layouts()

    def on_x(self, _fd, cond):
        if cond & GLib.IO_HUP:
            return False
        ev = (ctypes.c_long * 24)()
        while self.x.XPending(self.d):
            self.x.XNextEvent(self.d, ev)
            kind = ctypes.cast(ctypes.addressof(ev) + 5 * ctypes.sizeof(ctypes.c_long), ctypes.POINTER(ctypes.c_int))[0]
            if kind == NEW_KEYBOARD and not self.pending:       # several in a row when the layouts change
                self.pending = GLib.timeout_add(300, self.read_layouts)
        self.update()
        return True

    def read_layouts(self):
        self.pending = 0
        try:
            out = subprocess.run(["setxkbmap", "-query"], capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        m = re.search(r"^layout:\s*(\S+)", out, re.M)
        self.layouts = [n for n in (m[1].split(",") if m else []) if n]
        self.update()
        return False

    def active(self):
        st = XkbState()
        self.x.XkbGetState(self.d, CORE_KBD, ctypes.byref(st))
        return min(st.locked_group, len(self.layouts) - 1)

    def update(self):
        if not self.d:
            return
        icon = self.tray.shown("lang_icon", "Language indicator", self.press, self.update,
                               len(self.layouts) > 1 and trayconf.get("language"))
        if icon:
            lay = self.layouts[self.active()]
            icon.set_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(self.picture(lang_code(lay)))))
            icon.set_tooltip_text(name(lay))

    @staticmethod
    def picture(code):
        scale = max(1, Gdk.Screen.get_default().get_monitor_scale_factor(0))
        d = os.path.join(GLib.get_user_cache_dir(), "ment2k-tray")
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
            self.tray.menu(ev, ("P_roperties", lambda: GLib.spawn_async(["ment2k-cpl2", "keyboard", "Input Locales"],
                                                                         flags=GLib.SpawnFlags.SEARCH_PATH)))
            return True
        m, first, now = Gtk.Menu(), None, self.active()
        for i, lay in enumerate(self.layouts):
            it = Gtk.RadioMenuItem(label="%s  %s" % (lang_code(lay), name(lay)), group=first)
            first = first or it
            it.set_active(i == now)
            it.connect("activate", lambda w, n=i: w.get_active() and self.switch(n))
            m.append(it)
        m.show_all()
        m.connect("selection-done", lambda *_: GLib.idle_add(m.destroy))
        m.popup(None, None, Gtk.StatusIcon.position_menu, icon, ev.button, ev.time)
        return True

    def switch(self, n):
        self.x.XkbLockGroup(self.d, CORE_KBD, n)
        self.x.XFlush(self.d)
