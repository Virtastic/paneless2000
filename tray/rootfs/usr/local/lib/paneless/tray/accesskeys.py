"""PANELESS: the keyboard shortcuts, tones and taskbar icons of the accessibility features.
  Shift five times                        StickyKeys on (after the question), or off
  Shift for 8 seconds                     FilterKeys
  left Alt + left Shift + Num Lock        MouseKeys
  left Alt + left Shift + Print Screen    High Contrast (schemes/apply)
  Num Lock for 5 seconds                  ToggleKeys: a tone with every Caps Lock, Num Lock and Scroll Lock
The X server recognises the first two by itself once its "AccessX keys" control is on; the next two are seen as raw
key presses (nothing is taken away from a program), the last in the state of the modifiers. "Use shortcut" in Accessibility Options and "Turn off keyboard shortcut" in the question are hotkey.* in
tray.conf. Sticky, Filter and MouseKeys themselves are xfsettingsd's (xfconf "accessibility"); ToggleKeys, the StickyKeys tones and
"Turn off accessibility features after idle" live here. The icons show while a feature is on; the StickyKeys one fills in the keys
that are held."""
import ctypes
import os
import subprocess

from gi.repository import Gdk, GLib, Gtk, Pango
import accesstones
import batmeter
import trayconf

SLOW, BOUNCE, STICKY, MOUSE, HOTKEYS = 1 << 1, 1 << 2, 1 << 3, 1 << 4, 1 << 6       # XkbSlowKeysMask..., XkbAccessXKeysMask
CORE_KBD, STATE, CONTROLS, MODS, ENABLED = 0x100, 2, 3, 0x0F, 1 << 31
FEATURE = {STICKY: ("StickyKeys", "hotkey.sticky", "/StickyKeys",       # winlogon.exe strings 4672-4692, 4880
                    "By pressing the SHIFT key five times you have turned on the StickyKeys feature. With this feature, you can "
                    "lock down the CTRL, ALT, or SHIFT keys. This is useful if you are unable to hold down more than one key at a time."),
           SLOW: ("FilterKeys", "hotkey.filter", "/SlowKeys",
                  "By holding down the right SHIFT key for eight or more seconds, you have turned on the FilterKeys feature. With this "
                  "feature, the keyboard repeat rates, acceptance rate and bounce rates are set for users with disabilities."),
           MOUSE: ("MouseKeys", "hotkey.mouse", "/MouseKeys",
                   "By pressing the left SHIFT, left ALT, and NUM LOCK keys, you have turned on the MouseKeys feature. With this feature, "
                   "you can use the numeric keypad to move the mouse and use the mouse buttons."),
           "contrast": ("HighContrast", "hotkey.contrast", None,
                        "By pressing the left SHIFT, left ALT, and PRINT SCREEN keys, you have turned on the HighContrast feature. With "
                        "this feature, the display colors are changed for easier visibility."),
           "toggle": ("ToggleKeys", "hotkey.toggle", None,
                      "By holding down the NUM LOCK key for five seconds, you have turned on the ToggleKeys feature. With this feature, "
                      "your computer will beep each time you press the CAPS LOCK, NUM LOCK, or SCROLL LOCK key.")}
SERVER = (STICKY, SLOW)                                             # recognised by the X server
TABS = {"contrast": "Display", MOUSE: "Mouse"}
SCHEMER = "/usr/local/lib/paneless/schemes/apply"
SHIFT, LOCK, ALT, NUM = 1, 2, 8, 16                                 # core modifiers
SHIFT_L, ALT_L = 50, 64                                             # X key codes (evdev)
GENERIC, RAW_KEY = 35, 13                                           # GenericEvent, XI_RawKeyPress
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


class Cookie(ctypes.Structure):                                    # XGenericEventCookie
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int), ("display", ctypes.c_void_p),
                ("extension", ctypes.c_int), ("evtype", ctypes.c_int), ("cookie", ctypes.c_uint), ("data", ctypes.c_void_p)]


class RawEvent(ctypes.Structure):                                  # XIRawEvent, its beginning
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int), ("display", ctypes.c_void_p),
                ("extension", ctypes.c_int), ("evtype", ctypes.c_int), ("time", ctypes.c_ulong), ("deviceid", ctypes.c_int),
                ("sourceid", ctypes.c_int), ("detail", ctypes.c_int)]


class EventMask(ctypes.Structure):
    _fields_ = [("deviceid", ctypes.c_int), ("mask_len", ctypes.c_int), ("mask", ctypes.c_char_p)]


class AccessKeys:
    def __init__(self, tray):
        self.tray, self.box, self.on = tray, None, 0
        self.held, self.locked, self.latched, self.both, self.idle = 0, 0, 0, 0, 0
        self.quiet = self.when = 0
        tray.sticky_icon = tray.filter_icon = tray.mouse_icon = None
        x = self.x = ctypes.CDLL("libX11.so.6")
        p, u, m = ctypes.c_void_p, ctypes.c_uint, ctypes.c_ulong
        x.XOpenDisplay.restype = x.XkbGetMap.restype = p
        for f, a in (("XkbGetMap", [p, u, u]), ("XkbGetControls", [p, m, p]), ("XkbFreeKeyboard", [p, u, ctypes.c_int]),
                     ("XkbSelectEventDetails", [p, u, u, m, m]), ("XkbChangeEnabledControls", [p, u, u, u]), ("XPending", [p]),
                     ("XNextEvent", [p, p]), ("XFlush", [p]), ("XConnectionNumber", [p]), ("XkbQueryExtension", [p] * 6),
                     ("XkbGetState", [p, u, p]), ("XkbLockModifiers", [p, u, u, u]), ("XDefaultRootWindow", [p]),
                     ("XKeysymToKeycode", [p, m]), ("XQueryKeymap", [p, p]), ("XGetEventData", [p, p]), ("XFreeEventData", [p, p])):
            getattr(x, f).argtypes = a
        x.XDefaultRootWindow.restype, x.XKeysymToKeycode.restype = m, ctypes.c_ubyte
        self.d = x.XOpenDisplay(None)
        if not self.d or not x.XkbQueryExtension(self.d, None, None, None, None, None):
            self.d = None
            return
        x.XkbSelectEventDetails(self.d, CORE_KBD, CONTROLS, ENABLED, ENABLED)
        x.XkbSelectEventDetails(self.d, CORE_KBD, STATE, MODS, MODS)
        self.on = self.read()
        self.root = x.XDefaultRootWindow(self.d)
        self.keys = {MOUSE: x.XKeysymToKeycode(self.d, 0xFF7F), "contrast": x.XKeysymToKeycode(self.d, 0xFF61)}     # Num_Lock, Print
        st = self.state()
        self.locked = st.locked_mods
        Gdk.Keymap.get_for_display(Gdk.Display.get_default()).connect("state-changed", self.on_scroll)
        self.scroll = Gdk.Keymap.get_for_display(Gdk.Display.get_default()).get_scroll_lock_state()
        try:
            xi, major, minor = ctypes.CDLL("libXi.so.6"), ctypes.c_int(2), ctypes.c_int(2)
            xi.XIQueryVersion.argtypes, xi.XISelectEvents.argtypes = [p, p, p], [p, m, p, ctypes.c_int]
            xi.XIQueryVersion(self.d, ctypes.byref(major), ctypes.byref(minor))
            xi.XISelectEvents(self.d, self.root, ctypes.byref(EventMask(1, 4, bytes([0, 1 << RAW_KEY - 8, 0, 0]))), 1)   # XIAllMasterDevices
        except (OSError, AttributeError):
            pass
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
            self.set(HOTKEYS, any(trayconf.get(FEATURE[f][1]) for f in SERVER))
            if self.idle:
                GLib.source_remove(self.idle)
            self.idle = GLib.timeout_add_seconds(20, self.on_idle) if trayconf.get("timeout", False) else 0
            self.update()

    def state(self):
        st = StateRec()
        self.x.XkbGetState(self.d, CORE_KBD, ctypes.byref(st))
        return st

    def left_both(self):
        down = (ctypes.c_ubyte * 32)()
        self.x.XQueryKeymap(self.d, down)
        return all(down[c >> 3] >> (c & 7) & 1 for c in (SHIFT_L, ALT_L))

    def on_key(self, e):
        """The kernel keeps Alt+Print Screen to itself (SysRq) until Alt is let go: then it comes after the two keys, not with them."""
        now, self.when = GLib.get_monotonic_time(), e.time
        if e.detail == self.keys[MOUSE] and self.left_both():
            num = self.locked & NUM                                 # Num Lock itself stays as it was
            self.x.XkbLockModifiers(self.d, CORE_KBD, NUM, num)
            self.x.XFlush(self.d)
            self.quiet = now + 300000
            self.pressed(MOUSE, not self.on & MOUSE, e.time)
        elif e.detail == self.keys["contrast"] and (self.left_both() or now - self.both < 600000):
            self.both = 0
            self.pressed("contrast", not self.contrast(), e.time)

    @staticmethod
    def contrast():
        return os.path.exists(os.path.join(GLib.get_user_config_dir(), "paneless", "before-high-contrast.json"))

    def on_scroll(self, keymap):
        now = keymap.get_scroll_lock_state()
        if now != self.scroll:
            self.scroll = now
            if trayconf.get("togglekeys", False):
                accesstones.play("high" if now else "low")

    def on_state(self):
        """Num Lock for five seconds; the tones of ToggleKeys and StickyKeys"""
        st = self.state()
        if st.base_mods & (SHIFT | ALT) == SHIFT | ALT and self.left_both():
            self.both = 1 << 62                                     # until one of them is let go
        elif self.both == 1 << 62:
            self.both = GLib.get_monotonic_time()
        num = bool(st.base_mods & NUM) and not st.base_mods & ~NUM & 0xFF
        if num and not self.held:
            self.held = GLib.timeout_add(5000, self.num_held)
        elif not num and self.held:
            GLib.source_remove(self.held)
            self.held = 0
        changed, self.locked = self.locked ^ st.locked_mods, st.locked_mods
        if changed & (LOCK | NUM) and trayconf.get("togglekeys", False) and GLib.get_monotonic_time() > self.quiet:
            accesstones.play("high" if self.locked & changed & (LOCK | NUM) else "low")
        latched, self.latched = self.latched, st.latched_mods
        if self.on & STICKY and trayconf.get("sound.sticky"):
            if st.latched_mods & ~latched:
                accesstones.play("latch")
            elif changed & ~(LOCK | NUM):
                accesstones.play("lock" if st.locked_mods & changed else "unlatch")

    def num_held(self):
        self.held = 0
        self.pressed("toggle", not trayconf.get("togglekeys", False), self.when)
        return False

    def on_idle(self):
        """"Turn off accessibility features after idle for" """
        info = (ctypes.c_long * 8)()                                # XScreenSaverInfo: window, state, kind, til_or_since, idle (ms)
        try:
            xss = ctypes.CDLL("libXss.so.1")
            xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p]
            if not xss.XScreenSaverQueryInfo(self.d, self.root, info):
                return True
        except (OSError, AttributeError):
            return True
        idle = info[3] / 60000
        if idle >= trayconf.number("timeout.minutes", 5):
            for mask in (STICKY, SLOW, MOUSE):
                if self.on & (mask | BOUNCE if mask == SLOW else mask):
                    self.store(FEATURE[mask][2], False)
                    if mask == SLOW:
                        self.store("/BounceKeys", False)
            if trayconf.get("togglekeys", False):
                trayconf.put("togglekeys", False)
            if self.contrast():
                self.switch("contrast", False)
        return True

    def on_x(self, _fd, cond):
        if cond & GLib.IO_HUP:
            return False
        ev = (ctypes.c_long * 24)()
        while self.x.XPending(self.d):
            self.x.XNextEvent(self.d, ev)
            if ev[0] & 0xFFFFFFFF == GENERIC:
                if self.x.XGetEventData(self.d, ev):
                    c = ctypes.cast(ev, ctypes.POINTER(Cookie)).contents
                    if c.evtype == RAW_KEY:
                        self.on_key(ctypes.cast(c.data, ctypes.POINTER(RawEvent)).contents)
                    self.x.XFreeEventData(self.d, ev)
                continue
            e = ctypes.cast(ev, ctypes.POINTER(ControlsEvent)).contents
            if e.type >= 64 and e.xkb_type == STATE:
                self.on_state()
            elif e.type >= 64 and e.xkb_type == CONTROLS:
                self.on = e.enabled
                if not e.enabled & HOTKEYS and any(trayconf.get(FEATURE[f][1]) for f in SERVER):
                    self.set(HOTKEYS, True)                         # another program wrote the controls as a whole
                if not e.req_major:                                 # the keyboard did it, not a program
                    for mask in SERVER:
                        if e.enabled_changes & mask:
                            self.pressed(mask, bool(e.enabled & mask), e.time)
        self.update()
        return True

    # ---- the shortcut
    def pressed(self, mask, on, when):
        _title, key, _prop, _text = FEATURE[mask]
        if not trayconf.get(key):
            if mask in SERVER:
                self.set(mask, not on)
        elif on and trayconf.get("access.warn"):
            if mask in SERVER:
                self.set(mask, False)                               # not before OK
            if trayconf.get("access.sound"):
                accesstones.play("on")
            self.ask(mask, when)
        else:
            if trayconf.get("access.sound"):
                accesstones.play("on" if on else "off")
            self.switch(mask, on)

    def switch(self, mask, on):
        prop = FEATURE[mask][2]
        if prop:
            if mask in SERVER:
                self.set(mask, on)
            self.store(prop, on)
        elif mask == "toggle":
            trayconf.put("togglekeys", on)
        else:
            subprocess.Popen([SCHEMER, "--high-contrast", "on" if on else "off"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    @staticmethod
    def store(prop, on):
        subprocess.Popen(["xfconf-query", "-c", "accessibility", "-p", prop, "--create", "-t", "bool", "-s", "true" if on else "false"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ask(self, mask, when):
        """winlogon.exe dialog 4656"""
        if self.box:
            self.box.present_with_time(when & 0xFFFFFFFF)
            return
        title, key, _prop, text = FEATURE[mask]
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
                self.switch(mask, True)
            elif resp == 3:
                self.options(TABS.get(mask, "Keyboard"))
        d.connect("response", done)
        d.show_all()
        cancel.grab_default()
        cancel.grab_focus()
        d.present_with_time(when & 0xFFFFFFFF if when else Gdk.CURRENT_TIME)

    # ---- the icons
    @staticmethod
    def options(tab="Keyboard"):
        try:
            GLib.spawn_async(["paneless-cpl2", "access", tab], flags=GLib.SpawnFlags.SEARCH_PATH)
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
                st = self.state()
                held = st.latched_mods | st.locked_mods
                name += "-%d" % (bool(held & 1) | bool(held & 4) << 1 | bool(held & 8) << 2 | bool(held & 0x40) << 3)
            tray.set_icon(icon, name + "-16.png", "preferences-desktop-accessibility")
            icon.set_tooltip_text(title)
