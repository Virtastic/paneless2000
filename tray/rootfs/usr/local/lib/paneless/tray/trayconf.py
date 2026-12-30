"""PANELESS: which notification-area icons the user wants. One "name=0|1" line each in ~/.config/paneless/tray.conf.

  volume          "Show volume control on the taskbar"       (Sounds and Multimedia, Sounds)
  power           "Always show icon on the taskbar"          (Power Options, Advanced; off = only on batteries)
  language        "Enable indicator on taskbar"              (Keyboard, Input Locales; only with two or more locales)
  hotkey.sticky   Shift five times turns StickyKeys on       (Accessibility Options, and the question itself)
  hotkey.filter   Shift for eight seconds: FilterKeys        (likewise)
  hotkey.mouse, hotkey.contrast, hotkey.toggle  the shortcuts of MouseKeys, High Contrast and ToggleKeys
  status.sticky, status.filter, status.mouse   their icons ("Show ... status on screen")
  togglekeys      ToggleKeys itself                          (off until switched on)
  timeout         "Turn off accessibility features after idle for" timeout.minutes   (off until switched on)
  sound.sticky    "Make sounds when modifier key is pressed"; access.warn and access.sound: General, Notification
  net.<adapter>   "Show icon in taskbar when connected"      (<connection> Properties; net.conn:<uuid> for VPN and broadband)
  dial.complete   Connection Complete is shown; dial.progress, dial.prompt, dial.redials, dial.wait:<uuid>  Options of a connection (dialer.py)

All are on until switched off. Used by paneless-tray, paneless-nettray and the dialogs named above.
"""
import os

PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "paneless", "tray.conf")


def _load():
    d = {}
    try:
        with open(PATH, encoding="utf-8") as f:
            for line in f:
                k, eq, v = line.strip().partition("=")
                if eq and not k.startswith("#"):
                    d[k.strip()] = v.strip()
    except OSError:
        pass
    return d


def get(name, default=True):
    return _load().get(name, "1" if default else "0") not in ("0", "false", "no", "off")


def number(name, default):
    v = _load().get(name, "")
    return int(v) if v.isdigit() else default


def put(name, on):
    """on: a yes or no, or a number"""
    d = _load()
    d[name] = str(on) if not isinstance(on, bool) and isinstance(on, int) else "1" if on else "0"
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines("%s=%s\n" % kv for kv in sorted(d.items()))
    os.replace(tmp, PATH)


def watch(cb):
    """cb() after every change; keep the returned object."""
    from gi.repository import Gio
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    mon = Gio.File.new_for_path(PATH).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
    mon.connect("changed", lambda *_: cb())
    return mon


def status_icon(title):
    """A tray icon that docks under its Windows name. The panel orders and remembers icons by the title they
    have when they dock; Gtk.StatusIcon() docks at once, titled after the program (g_get_prgname), and a later
    set_title() comes too late. Create an icon only when it is to be seen: every hide and show docks anew."""
    from gi.repository import GLib, Gtk
    name = GLib.get_prgname()
    GLib.set_prgname(title)
    try:
        icon = Gtk.StatusIcon()
        icon.set_title(title)
    finally:
        GLib.set_prgname(name)
    return icon
