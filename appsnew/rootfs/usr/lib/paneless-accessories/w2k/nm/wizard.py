"""The wizards: first start, Audio Tuning, Remote Desktop Sharing."""
import os
import re
import subprocess
import sys

from . import store
from .ui import OK, Bar, GLib, Gtk, Page, S, Wizard, ask, nm_dialog, tell
from .watch import Watch
from ..common import message

SPEED = {1082: 0, 1083: 1, 1085: 2, 1084: 3}
SAMPLE = "/usr/share/paneless/media/The Microsoft Sound.wav"
NAMES = {206: "first", 207: "last", 1046: "email", 1048: "location", 1050: "comments"}


def good_mail(t):
    return bool(re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~@-]{1,128}", t))


def check_person(parent, first, last, email):
    if not (first.strip() and last.strip() and email.strip()):
        tell(parent, S(20013))
        return False
    if not good_mail(email.strip()):
        tell(parent, S(20032))
        return False
    return True


# ---------------------------------------------------------------- Audio Tuning Wizard
class Audio:
    """its pages, for the first start and for Tools > Audio Tuning Wizard. Levels and volumes are the real ones."""

    def __init__(self, settings):
        from . import media
        self.m, self.set = media, settings
        self.sources, self.sinks = media.devices("sources"), media.devices("sinks")
        self.player = self.meter = self.watch = None
        self.best = 0
        self.none = lambda _w: not self.sinks and not self.sources
        some = lambda _w: not self.none(_w)
        self.pages = [Page(20115, skip=some), Page(20110, skip=self.none), Page(20111, self.dev, self.dev_ok, skip=self.none),
                      Page(20112, self.play, skip=lambda _w: not self.sinks), Page(20113, self.rec, self.rec_ok, skip=lambda _w: not self.sources),
                      Page(20117, self.bad, skip=lambda _w: self.none(_w) or bool(self.sources) and self.best > 4), Page(20114, skip=self.none)]

    def dev(self, _w, p):
        for i, l, k in ((1072, self.sources, "mic"), (1085, self.sinks, "spk")):
            p.combo(i, l, self.set[k] if self.set[k] in [n for n, _d in l] else self.m.default("sources" if k == "mic" else "sinks"))
            p.sensitive(i, bool(l))

    def dev_ok(self, _w, p):
        self.set["mic"], self.set["spk"] = p.w[1072].get_active_id() or "", p.w[1085].get_active_id() or ""

    def play(self, w, p):
        p.text(1172, S(61729))
        for i in (1172, 1173):
            p.w[i].set_line_wrap(True)
        t = p.w[1000]
        t.set_range(0, 10)
        t.set_value(self.m.volume("sinks", self.set["spk"]) / 10)
        t.connect("value-changed", lambda b: self.volume("sinks", "spk", b))
        p.click(1001, lambda: self.test(w, p))
        p.on_leave = self.stop

    def volume(self, kind, k, bar):
        v = int(bar.get_value() * 10)
        self.set[k + "vol"] = v
        self.m.set_volume(kind, v, self.set[k])

    def test(self, _w, p):
        b = p.w[1001]
        if self.player:
            return self.stop(b)

        def over(failed):
            self.player = None
            b.set_label(S(61734).replace("&", "_"))
            if failed:
                p.text(1173, S(61732))
        self.player = self.m.Player(SAMPLE, self.set["spk"], True, over)
        b.set_label(S(61735).replace("&", "_"))

    def stop(self, b=None):
        if self.player:
            self.player.stop()
            self.player = None
        if self.meter:
            self.quiet()
        if self.watch:
            self.watch.end()
            self.watch = None
        if b:
            b.set_label(S(61734).replace("&", "_"))

    def quiet(self):
        if self.meter:
            self.meter.stop()
            self.meter = None

    def rec(self, _w, p):
        t = p.w[1004]
        t.set_range(0, 10)
        t.set_value(self.m.volume("sources", self.set["mic"]) / 10)
        t.connect("value-changed", lambda b: self.volume("sources", "mic", b))
        bar = Bar(black=True)
        r = p.outer[1007]._w2k_rect
        p.remove(p.outer[1007])
        bar._w2k_rect = (r[0], r[1] - 1, r[2], 8)
        p.put(bar, r[0], r[1] - 1)
        self.best = 0

        def level(v):
            self.best = max(self.best, v)
            bar.level(v)
            if v >= 100 and t.get_value() > 2:                          # too loud: the wizard turns it down by itself
                t.set_value(t.get_value() - 1)

        def listen():
            self.quiet()
            self.meter = self.m.Meter(self.set["mic"], level)
        listen()
        self.watch = Watch(self.quiet, listen)                          # not while the computer is locked
        p.on_leave = self.stop

    def rec_ok(self, _w, _p):
        self.stop()

    def bad(self, _w, p):
        p.icon(1081, "conf-20116-32")
        for i in (1079, 1080):
            p.w[i].set_line_wrap(True)
        p.text(1079, S(20033))
        p.text(1080, S(20034))

    def done(self):
        self.set["tuned"] = True
        self.set.save()


def audio_wizard(parent, settings):
    a = Audio(settings)
    keep = {k: settings[k] for k in ("mic", "spk")}
    if Wizard(parent, "Audio Tuning Wizard", a.pages).go():
        a.done()
    else:
        settings.update(keep)
    a.stop()


# ---------------------------------------------------------------- the first start
def first_run(settings):
    """False: cancelled, NetMeeting does not start"""
    s = settings
    if not s["first"]:
        n = (GLib.get_real_name() or "").split()
        if n and n[0] != "Unknown":
            s["first"], s["last"] = n[0], " ".join(n[1:])
    put = {"desktop": True, "quick": True}

    def person(_w, p):
        for i, k in NAMES.items():
            p.text(i, s[k])
            p.w[i].set_max_length(64 if k != "comments" else 128)

    def person_ok(w, p):
        if not check_person(w, p.text(206), p.text(207), p.text(1046)):
            return False
        for i, k in NAMES.items():
            s[k] = p.text(i).strip()

    def directory(_w, p):
        p.w[1055].append_text(S(61758))
        p.w[1055].get_child().set_text(s["server"])
        p.check(1065, s["logon"])
        p.check(1054, s["unlisted"])

        def on(*_):
            p.sensitive(1004, p.check(1065))
            p.sensitive(1055, p.check(1065))
            p.sensitive(1054, p.check(1065))
        p.w[1065].connect("toggled", on)
        on()

    def directory_ok(w, p):
        s["logon"], s["unlisted"], s["server"] = p.check(1065), p.check(1054), store.clean(p.text(1055), 128)
        if s["logon"] and not s["server"]:
            tell(w, S(20040))
            return False

    def speed(_w, p):
        p.check(next(i for i, v in SPEED.items() if v == s["speed"]), True)

    def speed_ok(_w, p):
        s["speed"] = next(v for i, v in SPEED.items() if p.check(i))

    def shortcuts(_w, p):
        p.check(0, put["desktop"])
        p.check(1, put["quick"])

    def shortcuts_ok(_w, p):
        put["desktop"], put["quick"] = p.check(0), p.check(1)

    a = Audio(s)
    pages = [Page(121), Page(20124, person, person_ok), Page(102, directory, directory_ok), Page(20119, speed, speed_ok), Page(186, shortcuts, shortcuts_ok)] + a.pages
    ok = Wizard(None, S(301), pages).go()
    a.stop()
    if ok:
        s["ready"] = True
        a.done()
        for k in put:
            if put[k]:
                shortcut(k)
    return ok


def shortcut(where):
    """a shortcut to NetMeeting on the desktop, or a button in Quick Launch"""
    if where == "quick":
        return quick_launch()
    d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser("~/Desktop")
    copy_link(os.path.join(d, "NetMeeting.desktop"))


def trust(p):
    """after the last change to a shortcut that the user has asked for: Explorer starts it without a question"""
    if "/usr/lib/paneless-explorer" not in sys.path:
        sys.path.append("/usr/lib/paneless-explorer")
    try:
        import shortcuts
        shortcuts.trust(p)
    except (ImportError, ValueError) as e:                              # then Explorer asks once
        print("shortcut:", e)


def copy_link(p):
    try:
        with open("/usr/share/applications/paneless-netmeeting.desktop", encoding="utf-8") as f:
            t = f.read()
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o755)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(t)
        trust(p)
        return True
    except OSError as e:
        print("shortcut:", e)
        return False


def quick_launch():
    """one more button of the panel behind the last one of Quick Launch, made like those (a launcher with one file)"""
    def q(*a):
        r = subprocess.run(["xfconf-query", "-c", "xfce4-panel", *a], capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else ""
    ids = [x.strip() for x in q("-p", "/panels/panel-1/plugin-ids").splitlines() if x.strip().isdigit()]       # whole lines: the heading has a number, too
    if not ids or not all(q("-p", "/plugins/plugin-" + i).strip() for i in ids):
        return                                                          # not the panel we know: leave it alone
    have = [i for i in ids if "paneless-ql-" in q("-p", "/plugins/plugin-%s/items" % i)]
    if not have or any("paneless-ql-conf" in q("-p", "/plugins/plugin-%s/items" % i) for i in have):
        return
    new = str(max(int(x) for x in re.findall(r"/plugins/plugin-(\d+)", q("-l")) + ids) + 1)
    d = os.path.join(GLib.get_user_config_dir(), "xfce4", "panel", "launcher-" + new)
    os.makedirs(d, exist_ok=True)
    if not copy_link(os.path.join(d, "paneless-ql-conf.desktop")):
        return
    for line in q("-p", "/plugins/plugin-" + have[-1], "-l", "-v").splitlines():       # what the other buttons are set to
        p, _, v = line.partition(" ")
        k = p.rsplit("/", 1)[-1]
        if v.strip() in ("true", "false"):
            q("-p", "/plugins/plugin-%s/%s" % (new, k), "-n", "-t", "bool", "-s", v.strip())
    q("-p", "/plugins/plugin-" + new, "-n", "-t", "string", "-s", "launcher")
    q("-p", "/plugins/plugin-%s/items" % new, "-n", "-a", "-t", "string", "-s", "paneless-ql-conf.desktop")
    if q("-p", "/plugins/plugin-" + new).strip() != "launcher" or "paneless-ql-conf.desktop" not in q("-p", "/plugins/plugin-%s/items" % new):
        return
    ids.insert(ids.index(have[-1]) + 1, new)
    q("-p", "/panels/panel-1/plugin-ids", "-n", "-a", *sum((["-t", "int", "-s", i] for i in ids), []))
    subprocess.Popen(["xfce4-panel", "-r"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


# ---------------------------------------------------------------- Remote Desktop Sharing
def rds_password(parent, change, bad_old=None):
    """dialog 246. The verifier of the new password, or None. The password itself is kept nowhere."""
    d = nm_dialog(parent, 246)
    d.get_style_context().add_class("paneless-no-letter-keys")
    p = d.page
    for i in (1194, 1181):
        p.sensitive(i, change)
    for i in (1181, 1196, 1186):
        p.w[i].set_max_length(128)
    d.show_all()
    out = None
    if not change:
        p.w[1196].grab_focus()
    while d.run() == OK:
        old, new, again = (p.w[i].get_text() for i in (1181, 1196, 1186))
        have = store.rds()
        if change and not store.proven(have, "x", "", store.proof(old, have["salt"], "x", "")):
            message(d, S(61745), S(61744), "error")
            p.w[1181].set_text("")
            p.w[1181].grab_focus()
        elif not new:
            message(d, S(61745), S(61757), "warning")
        elif new != again:
            message(d, S(61747), S(61746), "error")
            p.w[1196].set_text("")
            p.w[1186].set_text("")
            p.w[1196].grab_focus()
        elif len(new) < 7:
            message(d, S(61763), S(61764), "error")
            p.w[1196].grab_focus()
        else:
            out = store.make_verifier(new)
            if change:
                message(d, S(61749), S(61748), "info")
            break
    d.destroy()
    return out


def saver_locks():
    """the screen saver of this system starts and asks for the password"""
    from cplbase import xfq
    return xfq("xfce4-screensaver", "/saver/enabled", "true").strip() == "true" and xfq("xfce4-screensaver", "/lock/enabled", "true").strip() == "true"


def rds_wizard(parent, settings):
    """True: Remote Desktop Sharing is set up. Windows 2000 took the administrator's name and password; here it gets a password of its own: the
    computer's own password would have to be handed to another machine, and nothing here may ask for it."""
    got = {}

    def own(_w, p):
        texts = [w for w in p.get_children() if isinstance(w, Gtk.Label)]
        texts.sort(key=lambda w: w._w2k_rect[1])
        for w, t in zip(texts, ("When you use NetMeeting to call this computer from another computer, you will be asked to supply a password to connect.",
                                "It is a password of its own. Do not use the one you log on to this computer with.",
                                "Anyone who knows the password can see and control this computer. Click Next to choose it.")):
            w.set_text(t)

    def own_ok(w, _p):
        if "key" not in got:
            v = rds_password(w, False)
            if not v:
                return False
            got.update(v)

    def lock(_w, p):
        p.check(1000 if settings["rdslock"] else 1001, True)
        low = max(p.w[i]._w2k_rect[1] + p.w[i]._w2k_rect[3] for i in (1000, 1001))
        note = Gtk.Label(label="While this computer is locked, nobody can connect to it.", xalign=0, wrap=True)
        note.set_size_request(300, -1)
        note.set_max_width_chars(48)
        p.put(note, p.w[1000]._w2k_rect[0], low + 14)

    def done(_w, p):                                                    # the session shares its desktop, so it must stay
        for w in p.get_children():
            if isinstance(w, Gtk.Label) and "log off" in w.get_text():
                w.set_text("Stay logged on, go to another computer, and then call this computer using NetMeeting.")

    def lock_ok(_w, p):
        got["lock"] = p.check(1000)
    ok = Wizard(parent, "Remote Desktop Sharing Wizard", [Page(185), Page(109, own, own_ok), Page(20131, lock, lock_ok), Page(110, done)]).go()
    if ok:
        store.save_rds({"on": True, "salt": got["salt"], "key": got["key"], "lock": got.get("lock", True)})
    return ok


def rds_settings(app):
    """Tools > Remote Desktop Sharing"""
    s, r = app.set, store.rds()
    if s["background"]:
        if not ask(app.win, S(301), S(20076)):
            return
        s["background"] = False
        s.save()
        app.autostart()
    if "key" not in r:
        rds_wizard(app.win, s)
        return app.rds_changed()
    d = nm_dialog(app.win, 20132)
    p = d.page
    p.check(6001, r.get("on", False))

    def wiz():
        if rds_wizard(d, s):
            p.check(6001, True)

    def change():
        v = rds_password(d, True)
        if v:
            store.save_rds(dict(store.rds(), tickets=[], **v))            # who knew the old password is a stranger again
    p.click(1003, wiz)
    p.click(6003, change)
    d.show_all()
    if d.run() == OK:
        store.save_rds(dict(store.rds(), on=p.check(6001)))
    d.destroy()
    app.rds_changed()
