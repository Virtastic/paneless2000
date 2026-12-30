"""Narrator (narrator.exe): a small screen reader, as in Windows 2000. It listens to the desktop's accessibility service (AT-SPI: what
has the focus, which window came to the front, what was typed) and speaks through speech-dispatcher.

Typed characters come from the text that appears in the field, never from the keyboard, and password fields are left out: what somebody
types on a log-on or lock screen is not read aloud.
What lies under the pointer is read when the pointer rests on it, unless Narrator itself has moved it.
Keys: Ctrl+Shift+Space reads the window, Ctrl+Shift+Enter the current item or text, Ctrl alone stops the voice."""
import json
import locale
import os
import sys

os.environ["NO_AT_BRIDGE"] = "1"                              # our own window is read directly; asking ourselves over the bus would hang
import gi  # noqa: E402
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, Gio  # noqa: E402

from .common import Gdk, GLib, Gtk, config_dir, help_topics, install_css, message  # noqa: E402
from .res import dialog, w2kdlg  # noqa: E402
from .speech import NoSpeech, Speech  # noqa: E402

os.environ.pop("NO_AT_BRIDGE", None)                          # not for the programs we start
ICON = "paneless-narrator"
CSS = b'''.w2k-mssans, .w2k-mssans * { font-family: "PANELESS MS Shell Dlg", "Tahoma"; font-size: 8pt; }
.w2k-mssans checkbutton label, .w2k-mssans radiobutton label { padding-left: 3px; }'''
DEFAULTS = {"events": True, "typed": True, "mouse": False, "minimized": False, "notice": True, "module": "", "voice": "", "speed": 5, "volume": 9,
            "pitch": 5}
BOXES = ((1078, "events"), (1018, "typed"), (1080, "mouse"), (1081, "minimized"))
R = Atspi.Role
WORDS = {R.PUSH_BUTTON: "button", R.TOGGLE_BUTTON: "button", R.CHECK_BOX: "check box", R.RADIO_BUTTON: "radio button", R.MENU_ITEM: "menu item", R.MENU: "menu",
         R.CHECK_MENU_ITEM: "menu item", R.RADIO_MENU_ITEM: "menu item", R.TEXT: "editable text", R.ENTRY: "editable text", R.PASSWORD_TEXT: "password",
         R.COMBO_BOX: "combo box", R.LIST_ITEM: "list item", R.LIST: "list", R.TABLE_CELL: "list item", R.TREE_ITEM: "tree item", R.PAGE_TAB: "tab",
         R.SLIDER: "slider", R.SPIN_BUTTON: "spin box", R.LINK: "link", R.ICON: "icon", R.TERMINAL: "text", R.FRAME: "window", R.DIALOG: "dialog box",
         R.ALERT: "message", R.WINDOW: "window", R.TREE_TABLE: "list", R.TABLE: "list", R.TREE: "tree view", R.DOCUMENT_WEB: "web page", R.HEADING: "heading"}
WORDS.update({R.TABLE_COLUMN_HEADER: "column heading", R.STATUS_BAR: "status bar", R.CALENDAR: "calendar", R.CANVAS: "picture", R.IMAGE: "picture"})
HOLD = (R.LIST, R.TABLE, R.TREE_TABLE, R.TREE, R.CANVAS, R.IMAGE, R.DOCUMENT_WEB, R.TERMINAL)        # under the pointer: only what lies in them
TOP = (R.FRAME, R.DIALOG, R.ALERT, R.WINDOW, R.FILE_CHOOSER)


def S(n):
    return w2kdlg().S("narrator", n)


class Reader:
    """AT-SPI -> words."""

    def __init__(self, app):
        self.app, self.focus, self.window, self.pw, self.status = app, None, None, False, None
        self.last = ("", 0)
        Atspi.set_timeout(400, 2000)
        Atspi.init()
        self.bus = None
        try:                                                  # programs that wait for a screen reader before they answer (Firefox, Qt, Chromium)
            self.bus = Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None, "org.a11y.Bus", "/org/a11y/bus",
                                                      "org.freedesktop.DBus.Properties", None)
            self.was = self.bus.call_sync("Get", GLib.Variant("(ss)", ("org.a11y.Status", "IsEnabled")), 0, 2000, None).unpack()[0]
            self.enable(True)
        except GLib.Error:
            self.bus = None
        self.li = Atspi.EventListener.new(self.event)
        for e in ("object:state-changed:focused", "object:state-changed:checked", "object:state-changed:selected", "object:active-descendant-changed",
                  "object:text-changed:insert", "window:activate", "object:announcement", "object:notification", "object:property-change:accessible-value"):
            self.li.register(e)
        self.at, self.rest, self.read, self.tops = None, 0, None, (0, [])
        GLib.timeout_add(150, self.pointer)
        self.dev = None
        try:
            self.dev = Atspi.Device.new()
            self.dev.add_key_watcher(self.key)
        except Exception:                                     # an older service: reading works, the keys do not
            pass

    def enable(self, on):
        if self.bus:
            try:
                self.bus.call_sync("Set", GLib.Variant("(ssv)", ("org.a11y.Status", "IsEnabled", GLib.Variant("b", on))), 0, 2000, None)
            except GLib.Error:
                pass

    def close(self):
        self.enable(self.was) if self.bus and not self.was else None

    # -- events
    def event(self, e):
        try:
            self.handle(e)
        except GLib.Error:                                    # the program went away or does not answer
            pass

    def handle(self, e):
        a, t, s = e.source, e.type, self.app.s
        if a is None:
            return
        if t.startswith("object:text-changed:insert"):
            if s["typed"] and not self.pw and isinstance(e.any_data, str) and len(e.any_data) == 1:
                st = a.get_state_set()
                if st.contains(Atspi.StateType.FOCUSED) and a.get_role() != R.PASSWORD_TEXT:
                    self.app.say({" ": "space", "\n": "enter", "\t": "tab"}.get(e.any_data, e.any_data))
            return
        if t.startswith(("object:announcement", "object:notification")):
            if isinstance(e.any_data, str):
                self.say(a, e.any_data)
            return
        if t.startswith("object:property-change:accessible-value"):
            if self.same(a) and a.get_role() in (R.SLIDER, R.SPIN_BUTTON):
                self.say(a, self.value(a))
            return
        if t.startswith("window:activate"):
            self.window = a
            self.say(a, a.get_name() or (WORDS.get(a.get_role(), "") if a.get_role() != R.WINDOW else ""))          # a menu's window has no name: its lines speak
            return
        if t.startswith("object:active-descendant-changed"):
            a = e.any_data if isinstance(e.any_data, Atspi.Accessible) else a.get_child_at_index(e.detail1)
        elif not e.detail1:
            if t.startswith("object:state-changed:checked") and self.same(a):
                self.say(a, "unchecked")
            return
        elif t.startswith("object:state-changed:checked"):
            if self.same(a):
                self.say(a, "checked")
            return
        role = a.get_role()
        if t.startswith("object:state-changed:selected") and role not in (R.MENU_ITEM, R.MENU, R.CHECK_MENU_ITEM, R.RADIO_MENU_ITEM):
            return
        if role in TOP:
            return
        if role not in WORDS or role in (R.LIST, R.TREE, R.TABLE, R.TREE_TABLE):       # painted controls: the part with the focus speaks
            for i in range(min(a.get_child_count(), 400)):
                c = a.get_child_at_index(i)
                if c is not None and c.get_state_set().contains(Atspi.StateType.FOCUSED):
                    a, role = c, c.get_role()
                    break
        self.focus, self.pw = a, role == R.PASSWORD_TEXT
        self.say(a, self.describe(a, role), role)
        if s["mouse"]:
            self.follow(a)

    def same(self, a):
        return self.focus is not None and a.path == self.focus.path

    def say(self, a, text, role=None):
        now = GLib.get_monotonic_time()
        if self.app.s["events"] and text and (text != self.last[0] or now - self.last[1] > 1200000):    # the same news often comes twice
            self.last = (text, now)
            self.app.say(text)

    def describe(self, a, role=None, most=300):
        role = role or a.get_role()
        st = a.get_state_set()
        name = a.get_name() or ""
        if not name:
            for r in a.get_relation_set():
                if r.get_relation_type() == Atspi.RelationType.LABELLED_BY:
                    name = r.get_target(0).get_name() or ""
        out = [name.replace("_", ""), WORDS.get(role, "")]
        has = lambda x: st.contains(x)
        if role in (R.CHECK_BOX, R.CHECK_MENU_ITEM, R.RADIO_BUTTON, R.RADIO_MENU_ITEM):
            out.append("checked" if has(Atspi.StateType.CHECKED) or has(Atspi.StateType.PRESSED) else "unchecked")
        if role == R.TOGGLE_BUTTON and has(Atspi.StateType.PRESSED):
            out.append("pressed")
        if role in (R.TEXT, R.ENTRY) and a.get_text_iface():
            n = Atspi.Text.get_character_count(a)
            out.append("contains " + Atspi.Text.get_text(a, 0, min(n, most)) if n else "empty")
        if role in (R.SLIDER, R.SPIN_BUTTON) and a.get_value_iface():
            out.append(self.value(a, role))
        if not has(Atspi.StateType.SENSITIVE) and role not in TOP:
            out.append("unavailable")
        return ", ".join(x for x in out if x)

    # -- the pointer
    def pointer(self):
        """What the pointer rests on for 0.3 s is read once"""
        _s, x, y = Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
        if (x, y) != self.at:
            first = self.at is None
            self.at, self.rest = (x, y), 0 if first else 1
        elif self.rest:
            self.rest += 1
            if self.rest > 2:
                self.rest = 0
                if self.app.s["events"]:
                    try:
                        self.under(x, y)
                    except GLib.Error:
                        pass
        return True

    def windows(self):
        """All windows on the screen: menus first, then the active window, the desktop last"""
        now = GLib.get_monotonic_time()
        if now - self.tops[0] > 1500000:
            out, d = [], Atspi.get_desktop(0)
            for i in range(d.get_child_count()):
                try:
                    a = d.get_child_at_index(i)
                    for k in range(min(a.get_child_count(), 40)) if a and a.get_process_id() != os.getpid() else ():
                        w = a.get_child_at_index(k)
                        if w and w.get_state_set().contains(Atspi.StateType.SHOWING):
                            r = Atspi.Component.get_extents(w, Atspi.CoordType.SCREEN)
                            rank = 0 if w.get_role() == R.WINDOW else 1 if w.get_state_set().contains(Atspi.StateType.ACTIVE) else 3 if a.get_name() == "xfdesktop" else 2
                            out.append((rank, len(out), r, w))
                except GLib.Error:                            # a program that is just ending
                    continue
            self.tops = (now, sorted(out, key=lambda t: t[:2]))
        return self.tops[1]

    def under(self, x, y):
        k = Gdk.Display.get_default().get_monitor(0).get_scale_factor()
        x, y = x * k, y * k
        if any(w.is_active() and w.get_window() and self.inside(w.get_window().get_frame_extents(), x // k, y // k) for w in Gtk.Window.list_toplevels()):
            return                                            # our own window reads itself
        for _rank, _n, r, w in self.windows():
            if not self.inside(r, x, y):
                continue
            self.left = 150
            a = self.deepest(w, x, y)
            key = (a.path, a.get_process_id()) if a is not None else None
            if key and key != self.read:
                up, n = a, ""
                for _ in range(3):                            # a picture in the notification area: its window has the name
                    n = n or up.get_name() or ""
                    up = up.get_parent() if not n else up
                    if n or up is None:
                        break
                self.say(a, self.describe(a) if a.get_name() or not n or a.get_role() != R.ICON else n + ", icon")
            self.read = key
            return

    def deepest(self, a, x, y):
        """The control at this place. A program answers with its first child there, which may lie behind the others, and never with a part that
        belongs to another program (notification area): then the children are asked themselves, the last one first."""
        if self.left <= 0:
            return None
        self.left -= 1
        role = a.get_role()
        if role in (R.MENU_ITEM, R.CHECK_MENU_ITEM, R.RADIO_MENU_ITEM) and not a.get_child_count():
            return a
        try:
            c = Atspi.Component.get_accessible_at_point(a, x, y, Atspi.CoordType.SCREEN)
        except GLib.Error:
            c = None
        c = None if c is not None and c.path == a.path else c
        got = self.deepest(c, x, y) if c is not None else None
        n = a.get_child_count()
        if got is None and role not in (R.TABLE, R.TREE_TABLE, R.TREE, R.LIST, R.COMBO_BOX):
            for i in range(min(n, 60) - 1, -1, -1):
                k = a.get_child_at_index(i)
                self.left -= 1
                if k is None or self.left <= 0 or c is not None and k.path == c.path or not k.get_state_set().contains(Atspi.StateType.SHOWING):
                    continue
                if self.inside(Atspi.Component.get_extents(k, Atspi.CoordType.SCREEN), x, y):
                    got = self.deepest(k, x, y)
                    if got is not None:
                        break
        if got is None and role not in TOP and role not in HOLD and (role in WORDS or role == R.LABEL):
            return a
        return got

    @staticmethod
    def inside(r, x, y):
        return r.x <= x < r.x + r.width and r.y <= y < r.y + r.height

    @staticmethod
    def value(a, role=None):
        """a slider in percent of its way, a field with arrows as its number"""
        v, low, high = Atspi.Value.get_current_value(a), Atspi.Value.get_minimum_value(a), Atspi.Value.get_maximum_value(a)
        return "%d percent" % round(100 * (v - low) / (high - low)) if (role or a.get_role()) == R.SLIDER and high > low else "%g" % v

    def follow(self, a):
        c = a.get_component_iface()
        if not c:
            return
        r = Atspi.Component.get_extents(a, Atspi.CoordType.SCREEN)
        if r.width > 0 and r.height > 0 and r.x > -9999:
            d = Gdk.Display.get_default()
            k = Gdk.Display.get_default().get_monitor(0).get_scale_factor()            # the service counts real pixels
            x, y = (r.x + min(r.width // 2, 40 * k)) // k, (r.y + r.height // 2) // k
            self.at, self.rest = (x, y), 0                    # moved by us: what lies there was just read
            d.get_default_seat().get_pointer().warp(d.get_default_screen(), x, y)

    # -- keys
    def key(self, _d, down, code, sym, mods, text, *_):
        ctrl, shift = bool(mods & 4), bool(mods & 1)
        if down and sym in (Gdk.KEY_Control_L, Gdk.KEY_Control_R):
            self.app.speech.quiet()
        elif down and ctrl and shift and sym == Gdk.KEY_space:
            GLib.idle_add(self.read_window)
        elif down and ctrl and shift and sym in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            GLib.idle_add(self.read_item)

    def read_item(self):
        try:
            self.app.say(self.describe(self.focus, None, 1900) if self.focus else "")
        except GLib.Error:
            pass
        return False

    def read_window(self):
        if self.app.win.is_active():
            self.app.say(self.app.own_text())
            return False
        out, n = [], [0]

        def walk(a, depth):
            if a is None or depth > 14 or n[0] > 250 or len(out) > 60:
                return
            n[0] += 1
            st, role = a.get_state_set(), a.get_role()
            if not st.contains(Atspi.StateType.SHOWING):
                return
            if role in WORDS and role not in TOP and role not in (R.LIST, R.TABLE, R.TREE_TABLE, R.TREE):
                out.append(self.describe(a, role))
            elif role == R.LABEL:
                out.append(a.get_name() or "")
            for i in range(min(a.get_child_count(), 60)):
                walk(a.get_child_at_index(i), depth + 1)
        try:
            if self.window:
                out.append(self.window.get_name() or "")
                walk(self.window, 0)
        except GLib.Error:
            pass
        self.app.say(". ".join(x for x in out if x))
        return False


class Narrator:
    def __init__(self):
        self.file = os.path.join(config_dir("narrator"), "narrator.json")
        self.s = dict(DEFAULTS)
        try:
            with open(self.file) as f:
                self.s.update({k: v for k, v in json.load(f).items() if type(v) is type(DEFAULTS.get(k))})
        except (OSError, ValueError, AttributeError):
            pass
        try:
            self.speech = Speech()
        except (NoSpeech, OSError):
            message(None, S(14), S(13), "error")
            sys.exit(1)
        self.voice()
        d = self.win = Gtk.Window(title=w2kdlg().load("narrator", 101)[0][2] or "Narrator")
        d.set_icon_name(ICON)
        d.set_wmclass("narrator", "Narrator")
        d.set_resizable(False)
        d.set_position(Gtk.WindowPosition.CENTER)
        d.connect("realize", lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.MINIMIZE | Gdk.WMFunction.CLOSE))
        p = self.p = w2kdlg().DlgPage("narrator", 101)
        p.get_style_context().add_class("w2k-mssans")
        d.add(p)
        for i, k in BOXES:
            p.check(i, self.s[k])
            p.on(i, "toggled", lambda b, k=k: self.toggle(k, b.get_active()))
        p.click(1009, lambda: help_topics(d, "narrator"))
        p.click(1010, self.voice_box)
        p.click(1000, self.exit)
        d.connect("delete-event", lambda *_: self.exit() or True)
        d.connect("set-focus", self.own_focus)
        d.connect("notify::is-active", lambda *_: d.is_active() and self.s["events"] and self.say("Narrator, dialog box"))
        self.reader = Reader(self)

    def toggle(self, k, on):
        self.s[k] = on
        self.save()
        if self.s["events"]:
            self.say("checked" if on else "unchecked")

    def save(self):
        with open(self.file + ".new", "w") as f:
            json.dump(self.s, f, indent=1)
        os.replace(self.file + ".new", self.file)

    def say(self, t):
        self.speech.say(t)

    def own_focus(self, _w, w):
        if w is not None and w.get_toplevel().is_active() and self.s["events"]:
            self.say(self.own(w))

    def own(self, w):
        t = (w.get_label() or "").replace("_", "") if isinstance(w, Gtk.Button) else ""
        return t + (", check box, " + ("checked" if w.get_active() else "unchecked") if isinstance(w, Gtk.CheckButton) else ", button" if t else "")

    def own_text(self):
        return "Narrator. " + ". ".join(w.get_text() if isinstance(w, Gtk.Label) else self.own(w) for w in self.p.w.values() if w.get_visible())

    def voice(self):
        s, v = self.s, self.speech
        if not s["voice"] and locale.getlocale()[0]:
            v.set("LANGUAGE", locale.getlocale()[0].replace("_", "-"))
        if s["module"]:
            v.set("OUTPUT_MODULE", s["module"])
        if s["voice"]:
            v.set("SYNTHESIS_VOICE", s["voice"])
        for k, n in (("RATE", s["speed"]), ("PITCH", s["pitch"]), ("VOLUME", s["volume"])):
            v.set(k, (n - 5) * 25)                            # 1...9 -> -100...100; 100 is the service's normal, full volume

    def voice_box(self):
        d = dialog(self.win, "narrator", 110)
        p, keep = d.page, dict(self.s)
        p.get_style_context().add_class("w2k-mssans")
        lang = (locale.getlocale()[0] or "en").split("_")[0].lower()
        allv = self.speech.voices()
        vs = [v for v in allv if v[2].lower().split("-")[0] == lang] or [v for v in allv if v[2].lower().startswith("en")] or allv
        tv = p.w[1036]
        st = tv.get_model()
        for m, n, l in vs:
            st.append(("", "%s, %s" % (n, {"espeak-ng": "eSpeak", "espeak": "eSpeak"}.get(m, m)), (m, n)))
        mine = (locale.getlocale()[0] or "en_US").replace("_", "-").lower()     # nothing chosen yet: the voice of the system's language
        at = next((i for i, r in enumerate(st) if r[2] == (self.s["module"], self.s["voice"])),
                  next((i for i, v in enumerate(vs) if v[2].lower() == mine), 0))
        if len(st):
            tv.set_cursor(Gtk.TreePath(at))
            GLib.idle_add(lambda: tv.scroll_to_cell(Gtk.TreePath(at)) and False)

        def changed(*_):
            self.voice()
            self.say(S(17))

        def picked(sel):
            m, i = sel.get_selected()
            if i:
                self.s["module"], self.s["voice"] = m[i][2]
                changed()
        tv.get_selection().connect("changed", picked)

        def arrows(e, ev):
            d = {Gdk.KEY_Up: 1, Gdk.KEY_Down: -1}.get(ev.keyval)
            if d and e.get_text().isdigit():
                e.set_text(str(max(1, min(9, int(e.get_text()) + d))))
            return bool(d)
        for ud, ed, k in ((1030, 1031, "speed"), (1033, 1032, "volume"), (1035, 1034, "pitch")):
            p.text(ed, str(self.s[k]))
            p.updown(ud, ed, 1, 9)

            def typed(e, k=k):
                if e.get_text().isdigit() and 1 <= int(e.get_text()) <= 9 and int(e.get_text()) != self.s[k]:
                    self.s[k] = int(e.get_text())
                    changed()
            p.w[ed].connect("changed", typed)
            p.w[ed].connect("key-press-event", arrows)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.save()
        else:
            self.s.update({k: keep[k] for k in ("module", "voice", "speed", "volume", "pitch")})
            self.voice()
        d.destroy()

    def notice(self):
        d = dialog(self.win, "narrator", 123, custom={1062: icon, 1087: link})
        d.page.get_style_context().add_class("w2k-mssans")
        d.connect("set-focus", self.own_focus)
        d.show_all()
        self.say("%s. %s" % (d.get_title(), " ".join(d.page.w[i].get_text() for i in (1084, 1085, 1089, 1087, 65535) if i in d.page.w)))
        d.run()
        if d.page.check(1083):
            self.s["notice"] = False
            self.save()
        d.destroy()

    def exit(self):
        d = dialog(self.win, "narrator", 122)
        d.page.get_style_context().add_class("w2k-mssans")
        d.connect("set-focus", self.own_focus)
        d.show_all()
        self.say(S(9))
        r = d.run()
        d.destroy()
        if r == Gtk.ResponseType.OK:
            self.end()

    def end(self):
        self.reader.close()
        self.speech.quiet()
        GLib.timeout_add(300, lambda: os._exit(0))            # an open dialog box has its own loop, which main_quit does not end
        Gtk.main_quit()


def icon(_c):
    i = Gtk.Image()
    i.set_from_icon_name(ICON, Gtk.IconSize.DND)
    return i


def link(c):
    b = Gtk.Label(xalign=0)
    u = c.text.replace("<A>", "").replace("</A>", "")
    b.set_markup('<a href="%s">%s</a>' % (u, u))
    return b


def main(argv):
    GLib.set_prgname("narrator")
    install_css(CSS)
    try:                                                      # one voice is enough: a second start ends here
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        r = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName",
                          GLib.Variant("(su)", ("org.paneless.Narrator", 4)), None, 0, 2000, None).unpack()[0]
        if r != 1:
            return 0
    except GLib.Error:
        pass
    n = Narrator()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, n.end)    # Utility Manager > Stop, log off
    if n.s["minimized"]:
        n.win.iconify()
    n.win.show_all()
    if n.s["notice"] and not n.s["minimized"]:
        GLib.idle_add(lambda: n.notice() and False)
    Gtk.main()
    return 0
