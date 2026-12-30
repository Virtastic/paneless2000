#!/usr/bin/python3
"""LightDM greeter entry point that adds the Win2K "Computer Locked" screens to the PANELESS
"Log On to Windows" greeter (logon-browser/) without modifying it.

LightDM starts the greeter with a *lock hint* when a session is locked (light-locker /
dm-tool lock). The PANELESS greeter module is loaded unchanged; only its Greeter class is
wrapped: lock hint -> lockscreen.LockScreen (Computer Locked / Unlock Computer), otherwise the
normal Win2K logon sequence. Any problem loading either part falls back to the plain
PANELESS greeter, and if that is missing, to lightdm-gtk-greeter, so logging in never breaks.
"""
import importlib.util
import os
import subprocess
import sys
import traceback

GREETER = os.environ.get("PANELESS_GREETER", "/usr/share/paneless-greeter/paneless-greeter.py")
LIB = os.path.dirname(os.path.abspath(__file__))


def fallback():
    for g in (GREETER, "/usr/sbin/lightdm-gtk-greeter"):
        if os.path.exists(g):
            os.execv(sys.executable if g.endswith(".py") else g,
                     ([sys.executable, g] if g.endswith(".py") else [g]) + sys.argv[1:])
    sys.exit(1)


def session_user():
    """Owner of a live graphical session on seat0 (not the greeter), or "".

    light-locker locks through LightDM's SwitchToGreeter, which sets no lock hint (only
    `dm-tool lock` / Seat.Lock does), and neither path sets select-user. Windows 2000 has
    no user switching, so a greeter that appears while a user session is open is a lock."""
    def run(*a):
        return subprocess.run(["loginctl"] + list(a), capture_output=True, text=True,
                              timeout=3).stdout
    try:
        for line in run("list-sessions", "--no-legend").splitlines():
            sid = line.split()[0] if line.split() else ""
            if not sid:
                continue
            p = dict(kv.split("=", 1) for kv in run(
                "show-session", sid, "-p", "Name", "-p", "Class", "-p", "Type", "-p", "Seat",
                "-p", "State").splitlines() if "=" in kv)
            if (p.get("Class") == "user" and p.get("Type") in ("x11", "wayland")
                    and p.get("Seat") == "seat0" and p.get("State") in ("active", "online")):
                return p.get("Name", "")
    except Exception:
        traceback.print_exc()
    return ""


def hold_power_button():
    """While a session is locked, logind takes the power button and turns the computer off at once: the programs of the locked
    session cannot ask "Do you want to save the changes?" behind this screen, their text was lost. So here it does nothing
    (holding it down still turns the computer off). The logon screen without a session keeps it. -> to be kept open"""
    try:
        from gi.repository import Gio, GLib
        _v, fds = Gio.bus_get_sync(Gio.BusType.SYSTEM, None).call_with_unix_fd_list_sync(
            "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "Inhibit",
            GLib.Variant("(ssss)", ("handle-power-key", "Winlogon", "A user is logged on", "block")), GLib.VariantType("(h)"),
            Gio.DBusCallFlags.NONE, 3000, None, None)
        return fds.steal_fds()
    except Exception:
        traceback.print_exc()


def main():
    try:
        spec = importlib.util.spec_from_file_location("paneless_greeter", GREETER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.path.insert(0, LIB)
        import lockscreen
    except Exception:
        traceback.print_exc()
        fallback()
        return
    try:                                        # a member of a domain: "Log on to:" and what the domain answers; else nothing
        sys.path.append("/usr/local/lib/paneless/domain")
        import domainlogon
        domainlogon.install(mod, lockscreen)
    except ImportError:
        pass
    except Exception:
        traceback.print_exc()
    orig = mod.Greeter
    new_password = None
    try:
        import expiredpw
        new_password = expiredpw.ExpiredPassword()
    except Exception:
        traceback.print_exc()

    def greeter(backend, conf, scale, start_screen=None):
        g = getattr(backend, "g", None)
        backend.new_password = new_password
        try:                                    # a bare X server shows a black X over every window that sets no pointer
            # Not with GDK: its pointer belongs to the mouse device and beats every later one of the session (the user's
            # X server is this one), so the desktop kept the logon screen's arrow, tiny at 2x and deaf to Mouse Properties.
            env = dict(os.environ, XCURSOR_THEME=conf.get("cursor-theme-name", "Chicago95_Standard_Cursors"),
                       XCURSOR_SIZE=str(int(conf.get("cursor-size", "32")) * int(scale)))
            subprocess.run(["xsetroot", "-cursor_name", "left_ptr"], env=env, timeout=2)
        except Exception:
            traceback.print_exc()
        try:                                    # Accessibility Options > "Apply all settings to logon desktop"
            sys.path.append("/usr/local/lib/paneless/access")
            import accessdefaults
            accessdefaults.greeter(backend)
        except Exception:
            traceback.print_exc()
        try:                                    # paneless-greeter.css dresses every button: give drop-down lists the theme's look back
            from gi.repository import Gdk, Gtk
            css = Gtk.CssProvider()
            css.load_from_path("/usr/share/themes/PANELESS/gtk-3.0/paneless-combos.css")
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        except Exception:
            traceback.print_exc()
        try:
            locked = bool(g is not None and g.get_lock_hint())
        except Exception:
            locked = False
        owner = session_user()
        locked = locked or bool(owner)
        if owner and not backend.hint_user():
            backend.hint_user = lambda: owner      # "Only WIN2K-PRO\\<owner> ... can unlock"
        if os.environ.get("PANELESS_TEST_LOCK_HINT") == "1":     # development/screenshots only
            locked = True
        if locked:
            backend.power_button = hold_power_button()
            try:
                screen = lockscreen.LockScreen(backend, conf, scale)

                try:                                  # locked and left alone: standby after the minutes of Power Options
                    import lockstandby
                    import pwd
                    backend.standby = lockstandby.Standby(pwd.getpwnam(owner or backend.hint_user()).pw_uid)
                except Exception:
                    backend.standby = None
                    traceback.print_exc()

                def logged_off():                     # by an administrator: from here on it is the logon screen
                    if backend.standby:
                        backend.standby.stop()
                    if backend.power_button:
                        for fd in backend.power_button:
                            os.close(fd)
                    backend.power_button = None
                    screen.next = orig(backend, conf, scale)
                screen.logged_off = logged_off
                return screen
            except Exception:
                traceback.print_exc()
        return orig(backend, conf, scale, start_screen)

    mod.Greeter = greeter
    mod.main()


if __name__ == "__main__":
    main()
