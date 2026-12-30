#!/usr/bin/python3
"""Log Off / Shut Down / Restart: ask every program to close, then cover the screen with Windows 2000's status box.

ask()  (imported by shutdown-dialog.py)  closes the windows one after another, the way Windows does. A program that asks
       "Do you want to save the changes?" is waited for; when its window is still there after the answer (Cancel), logging off
       stops. Without this the X server simply went away under the programs and unsaved text was lost without a question.
end_session.py --box  the status box ("Please wait...", drawn by the logon screen's own code). Started early so that it is there
       at once; reads "show logout|halt|reboot" on stdin, quits when stdin closes before that. SIGUSR1 = "Windows is shutting
       down...". It steps aside for any window that opens, and goes away when the session manager cancels, or after LIMIT s.
"""
import fcntl
import os
import signal
import subprocess
import sys
import time

GRACE = 4         # s a window may stay after its question was answered (it may be saving) before that means "Cancel"
FRONT = 2         # s without an answer: bring the program to the front, its question may be behind other windows
STUCK = 20        # s without an answer: "End Program" (Windows' own WaitToKillAppTimeout)
WINE = "/usr/lib/paneless/wine/paneless-wine"
SYNC = "/usr/local/bin/paneless-mobsync"
WINE_END = 12     # s the Windows programs without a window of their own (notification area) get for their WM_ENDSESSION
EXIT = 2          # s that closed programs get to finish writing their settings (behind the box)
LIMIT = 100       # s the box may stay; the session manager itself gives a silent program 60 s
SAVING, LEAVING = "Saving your settings...", "Windows is shutting down..."     # winlogon.exe, strings 1687 and 1684
LOCK = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~"), "paneless-end-session.lock")


# ---------------------------------------------------------------------------------------------- programs
class Asker:
    def __init__(self):
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Wnck", "3.0")
        gi.require_version("GdkX11", "3.0")
        from gi.repository import Gdk, GdkX11, GLib, Gtk, Wnck
        self.Gtk, self.GLib, self.Wnck = Gtk, GLib, Wnck
        self.screen = Wnck.Screen.get_default()
        self.kinds = (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG, Wnck.WindowType.UTILITY)
        self.pids, self.box = set(), None
        self.skip = {os.getpid()} | {int(p) for p in os.environ.get("PANELESS_ASK_SKIP", "").split() if p.isdigit()}   # our caller
        self.clock = Gdk.Window.new(None, self._attr(Gdk), Gdk.WindowAttributesType.X | Gdk.WindowAttributesType.Y)
        self.now = lambda: GdkX11.x11_get_server_time(self.clock)

    @staticmethod
    def _attr(Gdk):
        a = Gdk.WindowAttr()
        a.window_type, a.wclass = Gdk.WindowType.TEMP, Gdk.WindowWindowClass.INPUT_ONLY
        a.x = a.y = -10
        a.width = a.height = 1
        a.event_mask = Gdk.EventMask.PROPERTY_CHANGE_MASK
        return a

    def windows(self):
        """All program windows, top one first."""
        end = time.monotonic() + 0.05
        while self.Gtk.events_pending() and time.monotonic() < end:
            self.Gtk.main_iteration_do(False)
        self.screen.force_update()
        return [w for w in reversed(self.screen.get_windows_stacked())
                if w.get_window_type() in self.kinds and w.get_pid() not in self.skip]

    def ask(self):
        asked = set()
        while True:
            w = next((w for w in self.windows() if not w.is_skip_tasklist() and w.get_xid() not in asked), None)
            if w is None:
                return True
            asked.add(w.get_xid())
            if w.get_pid():
                self.pids.add(w.get_pid())
            # An open dialog box first (= its Cancel): a program ignores the close button of a window that is waiting for one,
            # and was then "not responding" (Outlook Express with a wizard open). Ten at most: some come back.
            for _ in range(10):
                d = self.dialog(w)
                if d is None or d.get_xid() in asked:
                    break
                asked.add(d.get_xid())
                if not self.close(d):
                    return False
            if w.get_xid() in {x.get_xid() for x in self.windows()} and not self.close(w):
                return False

    def end_wine(self):
        """Windows programs also expect WM_QUERYENDSESSION and WM_ENDSESSION: those in the notification area save their settings then,
        and a program may ask or say no, which stops the log off, as in Windows. True = go on."""
        if not os.access(WINE, os.X_OK) or not any(self.wineserver()):
            return True
        before = {x.get_xid() for x in self.windows()}
        try:
            p = subprocess.Popen([WINE, "end"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            return True
        start, seen = time.monotonic(), set()
        while p.poll() is None:
            time.sleep(0.03)
            asking = [x for x in self.windows() if x.get_xid() not in before]
            if asking:                                       # its question: as much time as the user wants
                start = time.monotonic()
                if asking[0].get_xid() not in seen:
                    seen.add(asking[0].get_xid())
                    asking[0].activate(self.now())
            elif time.monotonic() - start > WINE_END:
                try:
                    os.killpg(p.pid, signal.SIGTERM)          # the helper, not the programs: they end with the session
                except OSError:
                    pass
                return True
        return p.returncode != 1                              # 1: a program said no

    @staticmethod
    def wineserver():
        for d in os.listdir("/proc"):
            if d.isdigit():
                try:
                    if os.stat("/proc/" + d).st_uid == os.getuid():
                        with open("/proc/%s/comm" % d) as f:
                            if f.read().startswith("wineserver"):
                                yield int(d)
                except OSError:
                    pass

    def dialog(self, w):
        """The top dialog box that belongs to this window and has no taskbar button of its own."""
        def mine(x):
            t = x.get_transient()
            return t == w or t is None and w.get_pid() and x.get_pid() == w.get_pid()
        return next((x for x in self.windows() if x.get_xid() != w.get_xid() and x.is_skip_tasklist() and
                     x.get_window_type() == self.Wnck.WindowType.DIALOG and mine(x)), None)

    def close(self, w):
        """True = the window is gone, False = the user wants to stay."""
        xid, pid, name = w.get_xid(), w.get_pid(), w.get_name()
        before = {x.get_xid() for x in self.windows()}
        start, answered, seen, front = time.monotonic(), None, set(), False
        w.close(self.now())
        try:
            while True:
                time.sleep(0.03)
                wins = {x.get_xid(): x for x in self.windows()}
                if xid not in wins:
                    return True
                t = time.monotonic()
                question = [x for i, x in wins.items() if i not in before and
                            (pid and x.get_pid() == pid or x.get_transient() == wins[xid] or x.get_name().startswith("End Program - "))]
                if question:
                    answered = None
                    if question[0].get_xid() not in seen:
                        seen.add(question[0].get_xid())
                        self.drop_box()
                        if wins[xid].is_minimized():
                            wins[xid].unminimize(self.now())
                        question[0].activate(self.now())
                elif seen:
                    answered = answered or t
                    if t - answered > GRACE:
                        return False
                elif self.box:
                    if self.answer == "end":              # the program's X connection, never a process number it told us
                        subprocess.run(["xkill", "-id", str(xid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                        self.answer, start, self.box = None, t, None
                    elif self.answer:
                        return False
                elif t - start > STUCK:
                    self.end_program(name)
                elif t - start > FRONT and not front:
                    front = True
                    wins[xid].activate(self.now())
        finally:
            self.drop_box()

    def end_program(self, name):
        """winsrv.dll's box for a program that answers but does not end."""
        sys.path.insert(1, "/usr/local/lib/paneless/popups")
        import popdlg
        self.answer = None
        d = popdlg.Dialog("End Program - " + name, 232, 134, lambda what: setattr(self, "answer", what))
        popdlg.no_letters(d)
        d.icon("application-x-executable", 7, 8)
        d.text(36, 8, 185, 24, "The system cannot end this program because it is waiting for a response from you.")
        d.text(36, 32, 185, 16, "To return to Windows and check the status of the program, click Cancel.")
        d.text(36, 60, 185, 30, "If you choose to end the program immediately, you will lose any unsaved data. "
                                "To end the program now, click End Now.")
        d.button(123, 112, 46, 14, "_End Now", "end")
        d.button(175, 112, 46, 14, "Cancel", "cancel", default=True)
        d.realize()
        d.get_window().set_user_time(self.now())        # or the window manager opens it behind the program
        d.popup()
        d.present_with_time(self.now())
        self.box = d

    def drop_box(self):
        if self.box and not self.answer:
            self.box.on_answer = None
            self.box.destroy()
        self.box = None

    def settle(self):
        """The windows are gone; give the programs themselves a moment to end (ours stay resident, they do not count)."""
        def busy(p):
            try:
                with open("/proc/%d/cmdline" % p, "rb") as f:
                    c = f.read()
                return bool(c) and b"paneless" not in c and b"xfce" not in c
            except OSError:
                return False
        end = time.monotonic() + EXIT
        while any(busy(p) for p in self.pids) and time.monotonic() < end:
            time.sleep(0.05)


def only_one():
    """A second Log Off while an earlier one still waits at a question takes over from it."""
    f = open(LOCK, "a+")
    for _ in range(40):
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.seek(0)
            old = f.read().strip()
            if _ == 0 and old.isdigit():                # holds the lock, so the number is a live process of this user
                os.kill(int(old), signal.SIGTERM)
            time.sleep(0.05)
            continue
        f.truncate(0)
        f.write(str(os.getpid()))
        f.flush()
        return f
    return None


def start_box():
    try:
        return subprocess.Popen([os.path.realpath(__file__), "--box"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return None


def synchronize(a):
    """Offline Files and Synchronization Manager: what is to be synchronized at logoff. Returns at once when there is nothing or no server"""
    if not os.path.exists(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/nonexistent", "paneless-offline.json")):
        return
    try:
        p = subprocess.Popen([SYNC, "--logoff"], stdin=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return
    while p.poll() is None:                          # its window has a Stop button; this program goes on drawing meanwhile
        a.windows()
        time.sleep(0.05)


def finish(choice, box):
    """-> (go on?, process number of the box or 0)"""
    lock = only_one()
    if lock is None:
        return False, 0
    a = Asker()
    if not a.ask() or not a.end_wine():
        return False, 0
    synchronize(a)
    pid = 0
    if box is not None:
        try:
            box.stdin.write(b"show %s\n" % choice.encode())
            box.stdin.flush()
            import select
            if select.select([box.stdout], [], [], 2)[0] and box.stdout.readline():
                pid = box.pid
        except OSError:
            pass
    a.settle()
    return True, pid


# ---------------------------------------------------------------------------------------------- status box
def status_box():
    import importlib.machinery
    import importlib.util
    sys.dont_write_bytecode = True
    ld = importlib.machinery.SourceFileLoader("greeter", "/usr/share/paneless-greeter/paneless-greeter.py")
    g = importlib.util.module_from_spec(importlib.util.spec_from_loader("greeter", ld))
    ld.exec_module(g)
    import gi
    gi.require_version("Wnck", "3.0")
    from gi.repository import Gdk, Gio, GLib, Gtk, Wnck
    conf = g.load_conf(g.CONFIG)
    scale = g.choose_scale(conf)
    g.apply_settings(conf, scale)
    words = sys.stdin.readline().split()
    if len(words) != 2 or words[0] != "show":
        return
    app = g.Greeter(g.MockBackend(), conf, scale, "wait", cover=True)
    win = app.win
    label = next(c for c in app.wait.get_children() if isinstance(c, Gtk.Label))
    label.set_text(SAVING)
    root = Gdk.get_default_root_window()
    blue = Gdk.RGBA(*app.bg)
    wait, arrow = (Gdk.Cursor.new_from_name(win.get_display(), n) for n in ("wait", "left_ptr"))
    win.get_window().set_cursor(wait)
    screen = Wnck.Screen.get_default()
    screen.force_update()
    kinds = (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG)
    old = {w.get_xid() for w in screen.get_windows()}
    start = [time.monotonic()]

    def leaving():
        label.set_text(LEAVING)
        start[0] = time.monotonic()
        return True

    def tick():
        if time.monotonic() - start[0] > LIMIT:
            Gtk.main_quit()
            return False
        new = [w for w in screen.get_windows() if w.get_xid() not in old and w.get_window_type() in kinds]
        if new and win.get_visible():             # a program has something to say: never cover it
            win.hide()
        elif not new:
            if not win.get_visible():
                win.show()
            win.get_window().raise_()
        root.set_background_rgba(blue)            # xfdesktop leaves a black screen behind when it ends
        root.set_cursor(arrow if new else wait)
        return True

    def state(_c, _s, _p, _i, signal_name, args):
        if signal_name == "ShutdownCancelled" or signal_name == "StateChanged" and args.unpack()[1] == 1:     # 1 = idle again
            Gtk.main_quit()

    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGUSR1, leaving)
    # systemd ends the session's programs while the X server is still up: stay until that goes, but never hold it up for long
    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, lambda: GLib.timeout_add_seconds(8, Gtk.main_quit) and True)
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        bus.signal_subscribe(None, "org.xfce.Session.Manager", None, "/org/xfce/SessionManager", None, Gio.DBusSignalFlags.NONE, state)
    except GLib.Error:
        pass
    GLib.timeout_add(150, tick)
    for _ in range(50):
        if not Gtk.events_pending():
            break
        Gtk.main_iteration_do(False)
    Gdk.Display.get_default().sync()
    print("up", flush=True)
    Gtk.main()
    root.set_cursor(arrow)      # logging off was cancelled: the desktop is back
    Gdk.Display.get_default().sync()


if __name__ == "__main__" and sys.argv[1:] == ["--box"]:
    status_box()
