"""MENT2K: the keyboard shortcuts and taskbar icons of the accessibility features.
  Shift five times      StickyKeys on (after the question), or off
  Shift for 8 seconds   FilterKeys on (after the question), or off
The X server recognises both by itself once its "AccessX keys" control is on. "Use shortcut" in Accessibility Options and "Turn off
keyboard shortcut" in the question are hotkey.sticky and hotkey.filter in tray.conf. The features themselves are xfsettingsd's
(xfconf "accessibility"). The icons show while a feature is on; the StickyKeys one fills in the keys that are held."""
import ctypes
import subprocess

from gi.repository import Gdk, GLib, Gtk, Pango
import batmeter
import trayconf

SLOW, BOUNCE, STICKY, MOUSE, HOTKEYS = 1 << 1, 1 << 2, 1 << 3, 1 << 4, 1 << 6       # XkbSlowKeysMask..., XkbAccessXKeysMask
CORE_KBD, STATE, CONTROLS, MODS, ENABLED = 0x100, 2, 3, 0x0F, 1 << 31
FEATURE = {STICKY: ("StickyKeys", "hotkey.sticky", "/StickyKeys",       # winlogon.exe strings 4672-4692, 4880
                    "By pressing the SHIFT key five times you have turned on the StickyKeys feature. With this feature, you can "
                    "lock down the CTRL, ALT, or SHIFT keys. This is useful if you are unable to hold down more than one key at a time."),
           SLOW: ("FilterKeys", "hotkey.filter", "/SlowKeys",
                  "By holding down the right SHIFT key for eight or more seconds, you have turned on the FilterKeys feature. With this "
                  "feature, the keyboard repeat rates, acceptance rate and bounce rates are set for users with disabilities.")}
ASK = "\n\nClick OK to turn this feature on.  If you do not want to use the feature, click Cancel."


NARROW = Gtk.CssProvider()                                          # the template's width, whatever the theme's padding
NARROW.load_from_data(b"button { min-width: 0; padding-left: 0; padding-right: 0; }")


class ControlsEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int), ("display", ctypes.c_void_p),
                ("time", ctypes.c_ulong), ("xkb_type", ctypes.c_int), ("device", ctypes.c_int), ("changed", ctypes.c_uint),
                ("enabled", ctypes.c_uint), ("enabled_changes", ctypes.c_uint), ("num_groups", ctypes.c_int),
                ("keycode", ctypes.c_ubyte), ("event_type", ctypes.c_byte), ("req_major", ctypes.c_byte), ("req_minor", ctypes.c_byte)]


class StateRec(ctypes.Structure):
    _fields_ = [("group", ctypes.c_ubyte), ("locked_group", ctypes.c_ubyte), ("base_group", ctypes.c_ushort),
                ("latched_group", ctypes.c_ushort), ("mods", ctypes.c_ubyte), ("base_mods", ctypes.c_ubyte),
                ("latched_mods", ctypes.c_ubyte), ("locked_mods", ctypes.c_ubyte), ("rest", ctypes.c_ubyte * 12)]


class AccessKeys:
    def __init__(self, tray):
        self.tray, self.box, self.on = tray, None, 0
        tray.sticky_icon = tray.filter_icon = tray.mouse_icon = None
        x = self.x = ctypes.CDLL("libX11.so.6")
        p, u, m = ctypes.c_void_p, ctypes.c_uint, ctypes.c_ulong
        x.XOpenDisplay.restype = x.XkbGetMap.restype = p
        for f, a in (("XkbGetMap", [p, u, u]), ("XkbGetControls", [p, m, p]), ("XkbFreeKeyboard", [p, u, ctypes.c_int]),
                     ("XkbSelectEventDetails", [p, u, u, m, m]), ("XkbChangeEnabledControls", [p, u, u, u]), ("XPending", [p]),
                     ("XNextEvent", [p, p]), ("XFlush", [p]), ("XConnectionNumber", [p]), ("XkbQueryExtension", [p] * 6),
                     ("XkbGetState", [p, u, p])):
            getattr(x, f).argtypes = a
        self.d = x.XOpenDisplay(None)
        if not self.d or not x.XkbQueryExtension(self.d, None, None, None, None, None):
            self.d = None
            return
        x.XkbSelectEventDetails(self.d, CORE_KBD, CONTROLS, ENABLED, ENABLED)
        x.XkbSelectEventDetails(self.d, CORE_KBD, STATE, MODS, MODS)
        self.on = self.read()
        self.apply()
        GLib.io_add_watch(x.XConnectionNumber(self.d), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, self.on_x)

    def read(self):
        k = self.x.XkbGetMap(self.d, 0, CORE_KBD)
        if not k:
            return 0
        on = 0
        if not self.x.XkbGetControls(self.d, ENABLED, k):           # XkbDescRec: Display*, 2 shorts, 2 KeyCodes, ctrls*
            c = ctypes.c_void_p.from_address(k + 16).value
            on = ctypes.c_uint.from_address(c + 12).value if c else 0
        self.x.XkbFreeKeyboard(k, 0, 1)
        return on

    def set(self, mask, on):
        self.x.XkbChangeEnabledControls(self.d, CORE_KBD, mask, mask if on else 0)
        self.x.XFlush(self.d)

    def apply(self):
        """At the start and after every change of the settings"""
        if self.d:
            self.set(HOTKEYS, any(trayconf.get(f[1]) for f in FEATURE.values()))
            self.update()

    def on_x(self, _fd, cond):
        if cond & GLib.IO_HUP:
            return False
        ev = (ctypes.c_long * 24)()
        while self.x.XPending(self.d):
            self.x.XNextEvent(self.d, ev)
            e = ctypes.cast(ev, ctypes.POINTER(ControlsEvent)).contents
            if e.xkb_type == CONTROLS:
                self.on = e.enabled
                if not e.enabled & HOTKEYS and any(trayconf.get(f[1]) for f in FEATURE.values()):
                    self.set(HOTKEYS, True)                         # another program wrote the controls as a whole
                if not e.req_major:                                 # the keyboard did it, not a program
                    for mask in FEATURE:
                        if e.enabled_changes & mask:
                            self.pressed(mask, bool(e.enabled & mask), e.time)
        self.update()
        return True

    # ---- the shortcut
    def pressed(self, mask, on, when):
        _title, key, prop, _text = FEATURE[mask]
        if not trayconf.get(key):
            self.set(mask, not on)
        elif on:
            self.set(mask, False)                                   # not before OK
            self.ask(mask, when)
        else:
            self.store(prop, False)

    @staticmethod
    def store(prop, on):
        subprocess.Popen(["xfconf-query", "-c", "accessibility", "-p", prop, "--create", "-t", "bool", "-s", "true" if on else "false"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ask(self, mask, when):
        """winlogon.exe dialog 4656"""
        if self.box:
            self.box.present_with_time(when & 0xFFFFFFFF)
            return
        title, key, prop, text = FEATURE[mask]
        mx, my = batmeter.mx, batmeter.my
        d = self.box = Gtk.Dialog(title=title)
        d.set_resizable(False)
        d.set_keep_above(True)
        d.set_position(Gtk.WindowPosition.CENTER)
        fx = Gtk.Fixed()
        area = d.get_content_area()
        area.set_border_width(0)
        area.pack_start(fx, False, False, 0)
        d.connect("show", lambda w: w.get_action_area().hide())
        lab = Gtk.Label(xalign=0, yalign=0)
        lay = lab.create_pango_layout(text + ASK)                   # own line ends: a wrapping GtkLabel asks for far more height
        lay.set_width(mx(200) * Pango.SCALE)
        raw = (text + ASK).encode()
        lab.set_text("\n".join(raw[ln.start_index:ln.start_index + ln.length].decode().strip() for ln in lay.get_lines_readonly()))
        fx.put(lab, mx(9), my(7))
        more = max(0, lay.get_pixel_size()[1] - my(60))             # longer than the template's box: the rest moves down
        fx.set_size_request(mx(269), my(85) + more)
        off = Gtk.CheckButton.new_with_mnemonic("_Turn off keyboard shortcut for this accessibility feature")
        fx.put(off, mx(9), my(72) + more - 3)
        for i, (name, resp) in enumerate((("OK", 1), ("Cancel", 2), ("_Settings...", 3))):
            b = Gtk.Button.new_with_mnemonic(name)
            b.set_size_request(mx(50), my(14))
            b.get_style_context().add_provider(NARROW, Gtk.STYLE_PROVIDER_PRIORITY_USER)
            b.connect("clicked", lambda _b, r=resp: d.response(r))
            fx.put(b, mx(215), my(7 + 16 * i))
            if resp == 2:
                b.set_can_default(True)
                cancel = b

        def done(_d, resp):
            hot = off.get_active()
            self.box = None
            d.destroy()
            if hot:
                trayconf.put(key, False)
            if resp == 1:
                self.set(mask, True)
                self.store(prop, True)
            elif resp == 3:
                self.options()
        d.connect("response", done)
        d.show_all()
        cancel.grab_default()
        cancel.grab_focus()
        d.present_with_time(when & 0xFFFFFFFF)

    # ---- the icons
    @staticmethod
    def options(tab="Keyboard"):
        try:
            GLib.spawn_async(["ment2k-cpl2", "access", tab], flags=GLib.SpawnFlags.SEARCH_PATH)
        except GLib.Error:
            pass

    def update(self):
        tray = self.tray
        for attr, title, mask, tab in (("sticky_icon", "StickyKeys", STICKY, "Keyboard"), ("filter_icon", "FilterKeys", SLOW | BOUNCE, "Keyboard"),
                                       ("mouse_icon", "MouseKeys", MOUSE, "Mouse")):
            icon = tray.shown(attr, title, lambda _i, ev, t=tab: ev.type == Gdk.EventType._2BUTTON_PRESS and self.options(t) or True,
                              self.update, bool(self.on & mask) and trayconf.get("status." + attr.split("_")[0]))
            if not icon:
                continue
            name = title.lower()
            if mask == STICKY:
                st = StateRec()
                self.x.XkbGetState(self.d, CORE_KBD, ctypes.byref(st))
                held = st.latched_mods | st.locked_mods
                name += "-%d" % (bool(held & 1) | bool(held & 4) << 1 | bool(held & 8) << 2 | bool(held & 0x40) << 3)
            tray.set_icon(icon, name + "-16.png", "preferences-desktop-accessibility")
            icon.set_tooltip_text(title)
