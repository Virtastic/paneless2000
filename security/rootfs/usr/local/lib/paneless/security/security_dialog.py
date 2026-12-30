#!/usr/bin/python3
"""Windows 2000 "Windows Security" dialog (Ctrl+Alt+Del inside a session) for PANELESS.

Layout (client 416x275, Win2K px) measured from a Win2K Professional capture (Microsoft
TechNet "Locking and Unlocking a User Desktop", w2kab192): small msgina banner + stripe,
"Logon Information" group, Task Manager hint, two rows of three 127x23 buttons.
Like Winlogon, the dialog sits on a plain desktop (the Winlogon desktop colour) that hides
the user's windows and taskbar.

Buttons: Lock Computer -> paneless-lock; Log Off... / Shut Down... -> the existing PANELESS
"Log Off Windows" / "Shut Down Windows" dialogs (sounds/: shutdown-dialog.py + paneless-shutdown);
Change Password... -> Win2K Change Password dialog (passwd through a PTY);
Task Manager -> paneless-taskmgr; Cancel/Esc -> close.

usage: paneless-security [--no-backdrop] [--screen changepw]
"""
import argparse
import datetime
import getpass
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w2k  # noqa: E402
from w2k import Gdk, GLib, Gtk  # noqa: E402

sys.path.append("/usr/local/lib/paneless")
try:
    import policy                      # gpedit.msc (admintools/)
except ImportError:
    policy = None

SHUTDOWN_DIALOG = os.environ.get("PANELESS_SHUTDOWN_DIALOG", "/usr/local/lib/paneless/shutdown-dialog.py")


def which(cmd):
    return shutil.which(cmd) or shutil.which(cmd, path="/usr/local/bin:/usr/bin:/bin")


def logon_time():
    """Session start time: logind (unix timestamp), else the session leader's start time."""
    sid = os.environ.get("XDG_SESSION_ID")
    if sid and which("loginctl"):
        try:
            out = subprocess.run(["loginctl", "show-session", sid, "-p", "Timestamp", "--value",
                                  "--timestamp=unix"], capture_output=True, text=True, timeout=3).stdout.strip()
            if out.startswith("@"):
                return datetime.datetime.fromtimestamp(float(out[1:]))
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    try:
        import psutil
        me = os.getuid()
        best = None
        for p in psutil.process_iter(["name", "uids", "create_time"]):
            if p.info["uids"] and p.info["uids"].real == me and p.info["name"] in (
                    "xfce4-session", "lightdm", "systemd", "gnome-session-binary", "Xsession"):
                t = p.info["create_time"]
                if p.info["name"] != "systemd" and (best is None or t < best):
                    best = t
        if best:
            return datetime.datetime.fromtimestamp(best)
    except Exception:
        pass
    return datetime.datetime.now()


class Backdrop(Gtk.Window):
    """The Winlogon desktop: a plain, full-screen area of the desktop colour."""

    def __init__(self):
        super().__init__(title="Windows Security")
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.connect("draw", self._draw)
        self.set_app_paintable(True)
        disp = Gdk.Display.get_default()
        m = disp.get_primary_monitor() or disp.get_monitor(0)
        g = m.get_geometry()
        self.move(g.x, g.y)
        self.set_default_size(g.width, g.height)
        self.fullscreen()

    def _draw(self, _w, cr):
        cr.set_source_rgb(*w2k.DESKTOP)
        cr.paint()
        return True


class SecurityApp:
    def __init__(self, backdrop=True):
        self.user = getpass.getuser()
        self.domain, self.name = w2k.domain_and_name(self.user)
        self.fullname = w2k.full_name(self.user)
        self.logon = logon_time()
        self.backdrop = Backdrop() if backdrop else None
        if self.backdrop:
            self.backdrop.show_all()
        self.dlg = None
        self.busy = False
        self.build()

    # ------------------------------------------------------------ dialog
    def build(self):
        d = w2k.FixedDialog("Windows Security", 416, 275, icon_file="msgina-keys", winlogon=True,
                            parent=self.backdrop)
        d.set_keep_above(True)
        d.set_position(Gtk.WindowPosition.CENTER)
        d.banner()
        d.group(11, 90, 396, 85, "Logon Information")
        who = f"{self.domain}\\{self.name}"
        line = (f"{self.fullname} is logged on as {who}." if self.fullname
                else f"You are logged on as {who}.")
        d.label(line, 22, 110)
        d.label("Logon Date:", 22, 144)
        d.label(w2k.us_datetime(self.logon), 100, 144)
        d.label("Use the Task Manager to close an application that is not responding.", 11, 187)
        lock = d.button("Loc_k Computer", 11, 211, self.on_lock, w=127, default=True)
        out = d.button("_Log Off...", 145, 211, self.on_logoff, w=127)
        off = d.button("_Shut Down...", 279, 211, self.on_shutdown, w=127)
        pw = d.button("_Change Password...", 11, 240, self.on_changepw, w=127)
        tm = d.button("_Task Manager", 145, 240, self.on_taskmgr, w=127)
        if policy:
            off.set_sensitive(not policy.on("NoClose"))
            tm.set_sensitive(not policy.on("DisableTaskMgr"))
            lock.set_sensitive(not policy.on("DisableLockWorkstation"))
            pw.set_sensitive(not policy.on("DisableChangePassword"))
            out.set_sensitive(not policy.on("NoLogoff"))
        d.button("Cancel", 279, 240, self.quit, w=127)
        d.cancel_cb = self.quit
        d.connect("delete-event", lambda *_: (self.quit(), True)[1])
        d.connect("key-press-event", self.letter)
        self.dlg = d
        d.present_keyboard()
        lock.grab_focus()

    @staticmethod
    def letter(d, ev):
        """A window with nothing to type in takes the underlined letters without Alt, too"""
        if ev.state & Gtk.accelerator_get_default_mod_mask() & ~Gdk.ModifierType.SHIFT_MASK:
            return False
        return d.mnemonic_activate(Gdk.keyval_to_lower(ev.keyval), d.get_mnemonic_modifier())

    def show(self):
        self.dlg.present_keyboard()

    def hide(self):
        self.dlg.hide()

    def quit(self, *_):
        Gtk.main_quit()

    def spawn(self, argv):
        try:
            subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError as e:
            print("paneless-security:", argv[0], e, file=sys.stderr)
            return False

    def leave_then(self, argv):
        """Close the Winlogon desktop, return to the user's desktop and run argv."""
        self.dlg.hide()
        if self.backdrop:
            self.backdrop.hide()
        while Gtk.events_pending():
            Gtk.main_iteration()
        self.spawn(argv)
        GLib.timeout_add(50, self.quit)

    # ------------------------------------------------------------ actions
    def on_lock(self):
        self.leave_then([which("paneless-lock") or "xflock4"])

    def on_taskmgr(self):
        self.leave_then([which("paneless-taskmgr") or "xfce4-taskmanager"])

    def _ask_shutdown(self, mode):
        """Run the PANELESS Log Off / Shut Down dialog over the Winlogon desktop; Cancel
        returns to Windows Security (as in Win2K)."""
        sd = which("paneless-shutdown")
        if not os.path.exists(SHUTDOWN_DIALOG):
            self.leave_then([sd or "xfce4-session-logout"] + (["--logoff-prompt"] if mode == "logoff" else []))
            return
        self.hide()

        def done(pid, status, out):
            choice = out.get("data", "").strip()
            if choice in ("logout", "halt", "reboot", "suspend", "hibernate"):
                # leave the Winlogon desktop first: a program may ask "Do you want to save the changes?" (paneless-shutdown)
                self.leave_then([sd, f"--{choice}"] if sd else ["xfce4-session-logout", f"--{choice}"])
            else:
                self.show()

        try:
            env = dict(os.environ)
            win = self.backdrop.get_window() if self.backdrop else None
            if hasattr(win, "get_xid"):
                env["PANELESS_OVER"] = str(win.get_xid())
            pid, _i, o, _e = GLib.spawn_async([sys.executable, SHUTDOWN_DIALOG, "pick", mode],
                                              envp=["%s=%s" % kv for kv in env.items()],
                                              flags=GLib.SpawnFlags.DO_NOT_REAP_CHILD,
                                              standard_output=True)
        except GLib.Error as e:
            print("paneless-security:", e.message, file=sys.stderr)
            self.show()
            return
        out = {"data": ""}
        ch = GLib.IOChannel.unix_new(o)

        def rd(c, cond):
            if cond & GLib.IO_IN:
                s = os.read(o, 4096)
                if s:
                    out["data"] += s.decode(errors="replace")
                    return True
            return False
        GLib.io_add_watch(ch, GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, rd)
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, pid, lambda p, s: GLib.timeout_add(
            30, lambda: (done(p, s, out), False)[1]))

    def on_logoff(self):
        self._ask_shutdown("logoff")

    def on_shutdown(self):
        self._ask_shutdown("shutdown")

    def on_changepw(self):
        import changepw
        self.hide()
        changepw.ChangePasswordDialog(parent=self.backdrop, user=self.user,
                                      on_close=lambda changed: self.show())


def main():
    ap = argparse.ArgumentParser(description="PANELESS Windows Security dialog")
    ap.add_argument("--no-backdrop", action="store_true", help="don't hide the desktop")
    ap.add_argument("--screen", choices=["security", "changepw"], default="security")
    a = ap.parse_args()
    app = SecurityApp(backdrop=not a.no_backdrop and not os.environ.get("PANELESS_NO_BACKDROP"))
    if a.screen == "changepw":
        app.on_changepw()
    Gtk.main()


if __name__ == "__main__":
    main()
