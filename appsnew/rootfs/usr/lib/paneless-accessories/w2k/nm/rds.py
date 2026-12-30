"""Remote Desktop Sharing (mnmsrvc.exe): this computer, from elsewhere, with NetMeeting and the password of Remote Desktop Sharing.

Runs only while it is turned on, as a program of the user who turned it on. It listens while NetMeeting itself is closed, takes only secure calls,
one at a time, and shows a sign all the time while somebody is connected. It never unlocks a locked computer."""
import os
import subprocess
import sys

from . import store
from .phone import Phone, answering
from .store import clean
from .watch import Watch
from .ui import Gdk, GLib, Gtk, S, ask, w2kdlg

NAME, BUSY, CONF = "org.paneless.RemoteDesktopSharing", "org.paneless.RemoteDesktopSharing.InUse", "org.paneless.NetMeeting"
TITLE = "NetMeeting Remote Desktop Sharing"


class NoMedia:
    """no sound and no picture of a camera, ever"""
    sending, users = False, ()

    def stop(self):
        pass


def locked():
    """the logon screen is in front: what is behind it stays there"""
    def ask(*a):
        try:
            return subprocess.run(["loginctl", *a, "--value"], capture_output=True, text=True, timeout=3).stdout.split()
        except (OSError, subprocess.TimeoutExpired):
            return []
    me = os.environ.get("XDG_SESSION_ID") or "".join(ask("show-user", str(os.getuid()), "-p", "Display"))
    # Lock Computer puts the logon screen in front: this session is then not active
    return ask("show-session", me, "-p", "Active") != ["yes"] or ask("show-session", me, "-p", "LockedHint") == ["yes"]


class Desk(Phone):
    def why_not(self, c, m, meeting):
        if self.in_call():
            return 486, "busy"
        if not c.secure:
            return 488, "secure"
        if not m or meeting:
            return 488, "secure"
        return None

    @answering
    def on_incoming(self, c, sdp, msg):
        nm = msg.get("x-netmeeting")
        from .net import data_line
        no = self.why_not(c, data_line(sdp) if nm else None, "meeting=1" in nm)
        r = store.rds()
        if no or not r.get("on") or "key" not in r:
            return self.net.do(c.reject, *((no[0], [("X-NetMeeting-Why", no[1])]) if no else (480, [])))
        ok = self.net.check_password(c, r, r.get("tickets") or ())
        if ok == "wait":
            return self.net.do(c.reject, 480, [("X-NetMeeting-Why", "wait")])
        if ok is not True:
            if ok is False:
                self.ui.log(c, 1403)
            return self.net.do(self.net.ask_password, c, r, "rds" if ok is None else "rdsagain", "")
        if locked():
            return self.net.do(c.reject, 480, [("X-NetMeeting-Why", "locked")])
        c.offer = sdp
        self.ui.log(c, 1402)
        self.accept(c)


class Service:
    def __init__(self, gapp):
        from gi.repository import Gio
        self.Gio, self.gapp = Gio, gapp
        self.set, self.log_, self.tools, self.win = store.Settings(), store.Log(lambda s, fn: GLib.timeout_add_seconds(s, lambda: fn() and False)), {}, None
        self.phone = self.sharer = self.sign = self.owner = self.late = None
        self.watch = Watch(self.nobody_here)
        sys.path.insert(0, "/usr/local/lib/paneless/tray")
        import trayconf
        self.icon = trayconf.status_icon(TITLE)
        self.icon.set_from_icon_name("paneless-mnmsrvc")
        self.icon.connect("popup-menu", self.menu)
        self.icon.connect("activate", lambda *_: self.menu(self.icon, 0, Gtk.get_current_event_time()))
        Gio.bus_watch_name(Gio.BusType.SESSION, CONF, Gio.BusNameWatcherFlags.NONE, lambda *_: self.listen(False), lambda *_: self.listen(True))
        self.tip()

    def nobody_here(self):
        """Lock Computer, another user in front, or going to sleep: the connection ends, it never shows or moves what lies behind the logon screen"""
        if self.sharer:
            self.over()
        elif self.phone and self.phone.in_call():
            self.phone.hangup()

    def tip(self):
        self.icon.set_tooltip_text(TITLE + (": %s is connected" % self.who() if self.sharer else "" if self.phone else ": not active"))

    def who(self):
        return next((p["name"] for p in self.phone.people.values()), "Somebody") if self.phone else ""

    # -- listening
    def listen(self, on):
        """not while NetMeeting itself runs: it has the telephone then"""
        self.want = on
        if self.late:
            GLib.source_remove(self.late)
            self.late = None
        if not on:
            if self.phone:
                self.over()
                self.phone.stop()
                self.phone = None
            return self.tip()
        r = store.rds()
        if self.phone or not r.get("on") or "key" not in r:
            return
        self.set = store.Settings()
        self.phone = Desk(lambda f, *a: GLib.idle_add(lambda: f(*a) and False, priority=GLib.PRIORITY_DEFAULT), self.set, self, NoMedia(), False)
        if not self.phone.start():
            self.phone.stop()
            self.phone = None
            self.late = GLib.timeout_add_seconds(3, self.again)
        self.tip()

    def again(self):
        self.late = None
        self.listen(True)
        return False

    want = True

    def activate(self):
        """"Activate Remote Desktop Sharing": also as an answer to a second start of this program"""
        r = store.rds()
        if not r.get("on"):
            return self.quit()
        if self.want:
            self.listen(True)

    def turn_off(self):
        if self.sharer and not self.sure():
            return
        store.save_rds(dict(store.rds(), on=False))
        try:
            os.remove(os.path.join(GLib.get_user_config_dir(), "autostart", "paneless-mnmsrvc.desktop"))
        except OSError:
            pass
        self.quit()

    def sure(self):
        return ask(self.win, TITLE, "%s is connected to this computer. Do you want to end the connection?" % self.who())

    def exit(self):
        if not self.sharer or self.sure():
            self.quit()

    def quit(self):
        self.over()
        self.watch.end()
        self.log_.flush()
        if self.phone:
            self.phone.stop()
        self.icon.set_visible(False)
        self.gapp.quit()

    def menu(self, icon, button, t):
        m = self._m = Gtk.Menu()
        for lab, cb, on in (("_Activate Remote Desktop Sharing", lambda: self.listen(True), not self.phone and self.want), ("_Turn off Remote Desktop Sharing", self.turn_off, True),
                            ("_Send Files", lambda: self.tool("ft").open(), bool(self.sharer)), (None, None, 0), ("E_xit", self.exit, True)):
            i = Gtk.MenuItem.new_with_mnemonic(lab) if lab else Gtk.SeparatorMenuItem()
            if lab:
                i.set_sensitive(on)
                i.connect("activate", lambda _i, cb=cb: cb())
            m.append(i)
        m.show_all()
        m.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, t)

    # -- somebody is there
    def data_ready(self, p):
        from .share import Sign
        from .sharer import Sharer
        if self.watch.away or locked():
            return self.phone.hangup()
        if not p.call.known:                                            # so that strangers with wrong passwords cannot keep this caller out
            self.phone.say({"t": "ticket", "v": store.new_ticket()}, to=p.id)
        self.sharer = Sharer(self.phone, self.changed, None, None, lambda x, y: self.sign and self.sign.pointer(x, y))
        self.sharer.f = Gdk.Display.get_default().get_monitor(0).get_scale_factor()
        self.sign = Sign(self.phone.hangup, "Disconnect")
        self.owner = self.Gio.bus_own_name(self.Gio.BusType.SESSION, BUSY, self.Gio.BusNameOwnerFlags.NONE, None, None, None)
        self.sharer.allow = True
        self.sharer.share([], True, True)
        self.sharer.control(p.id)
        self.tip()

    def changed(self):
        s = self.sharer
        if s and self.sign and s.sharing():
            who = self.name_of(s.who) if s.who else ""
            self.sign.show(TITLE + (": %s controls this computer" % who if who else ": %s is connected" % self.who()), who)
        elif s and self.sign:                                           # the helper has died: nothing is shown any more
            self.over()

    def disconnected(self, _p):
        self.over()

    def over(self):
        s, self.sharer = self.sharer, None
        if not s:
            return
        s.stop()
        self.sign.end()
        self.sign = None
        self.Gio.bus_unown_name(self.owner)
        for t in self.tools.values():
            t.meeting_changed()
        if self.phone and self.phone.in_call():
            self.phone.hangup()
        if store.rds().get("lock", True) and not self.watch.away:
            subprocess.Popen(["paneless-lock"], start_new_session=True)
        self.tip()

    def on_message(self, who, h, blob):
        k = h.get("k")
        if h["t"] == "file":
            return self.tool("ft").on_message(who, self.name_of(who), h, blob)
        s = self.sharer
        if h["t"] != "share" or not s:
            return
        try:
            if k in ("mouse", "key", "raise"):
                s.act(who, h)
            elif k == "ack":
                s.acked(who)
            elif k == "req":                                            # the person at this computer has moved the mouse meanwhile
                s.control(who)
            elif k == "rel" and s.who == who:
                s.control(None)
        except (KeyError, TypeError, ValueError):
            pass

    def tool(self, k):
        if k not in self.tools:
            from .files import Files
            self.tools[k] = Files(self)
        return self.tools[k]

    def name_of(self, i):
        return clean(self.phone.people.get(i, {}).get("name", "")) or S(312)

    def log(self, c, what):
        self.log_.add(c.name, c.address, what)

    def people_changed(self):
        self.changed()
        self.tip()
        for t in self.tools.values():
            t.meeting_changed()

    def left(self, i, _info):
        for t in self.tools.values():
            t.gone(i)

    def connected(self, _p):
        pass

    def joined(self, _i, _info):
        pass

    def stop_ring(self, _c, _missed):
        pass

    def call_failed(self, *_a):
        pass


def main(argv):
    from gi.repository import Gio
    GLib.set_prgname("mnmsrvc")
    if not store.rds().get("on"):
        print("Remote Desktop Sharing is turned off. NetMeeting, Tools > Remote Desktop Sharing turns it on.", file=sys.stderr)
        return 0                                                        # nothing to do is no error
    w2kdlg()
    g = Gtk.Application(application_id=NAME, flags=Gio.ApplicationFlags.FLAGS_NONE)
    st = {}

    def activate(_g):
        if "s" in st:
            return st["s"].activate()
        st["s"] = Service(g)
        g.hold()
    g.connect("activate", activate)
    return g.run(argv[:1])
