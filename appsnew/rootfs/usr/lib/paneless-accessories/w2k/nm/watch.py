"""Is somebody else in front of the screen? Lock Computer and Switch User put the logon screen in front, and this session is then not the active one. What the
others see, hear or control ends in that moment; nothing of it comes back by itself."""
import os

from .ui import GLib

LOGIN, OBJ = "org.freedesktop.login1", "/org/freedesktop/login1"
SESSION, MANAGER, PROPS = LOGIN + ".Session", LOGIN + ".Manager", "org.freedesktop.DBus.Properties"


class Watch:
    def __init__(self, gone, back=None):
        """gone(): locked, switched to another user, or about to sleep. back(): in front again"""
        from gi.repository import Gio
        self.gone, self.back, self.away, self.bus, self.at, self.subs = gone, back, False, None, "", []
        none = Gio.DBusSignalFlags.NONE
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            self.at = self.session()
        except GLib.Error as e:
            print("lock:", e.message)
        if self.at:
            self.subs = [self.bus.signal_subscribe(LOGIN, PROPS, "PropertiesChanged", self.at, None, none, lambda *_: self.look()),
                         self.bus.signal_subscribe(LOGIN, SESSION, "Lock", self.at, None, none, lambda *_: self.gone()),
                         self.bus.signal_subscribe(LOGIN, MANAGER, "PrepareForSleep", OBJ, None, none, lambda *a: self.sleep(a[5].unpack()[0]))]
            self.look()

    def call(self, path, iface, method, args, kind):
        from gi.repository import Gio
        return self.bus.call_sync(LOGIN, path, iface, method, args, GLib.VariantType(kind), Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]

    def session(self):
        i = os.environ.get("XDG_SESSION_ID")
        try:
            if i:
                return self.call(OBJ, MANAGER, "GetSession", GLib.Variant("(s)", (i,)), "(o)")
        except GLib.Error:
            pass
        user = self.call(OBJ, MANAGER, "GetUser", GLib.Variant("(u)", (os.getuid(),)), "(o)")
        return self.call(user, PROPS, "Get", GLib.Variant("(ss)", (LOGIN + ".User", "Display")), "(v)")[1]

    def sleep(self, begins):
        if begins:
            self.gone()
        elif self.back and not self.away:                               # awake again, and nobody has locked it
            self.back()

    def look(self):
        try:
            p = self.call(self.at, PROPS, "GetAll", GLib.Variant("(s)", (SESSION,)), "(a{sv})")
            now = not p.get("Active", False) or bool(p.get("LockedHint", False))
        except GLib.Error:
            now = True                                                  # the session ends, or nobody can say
        was, self.away = self.away, now
        if now and not was:
            self.gone()
        elif was and not now and self.back:
            self.back()

    def end(self):
        for s in self.subs:
            self.bus.signal_unsubscribe(s)
        self.subs = []
