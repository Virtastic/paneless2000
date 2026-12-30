#!/usr/bin/python3
"""Windows 2000-style "Shut Down Windows" / "Log Off Windows" dialogs for PANELESS.

Prints the chosen action (logout|halt|reboot|suspend|hibernate) on stdout and
exits 0; exits 1 on Cancel. For the first three it also asks all programs to close
(end_session.py) and prints the process number of the status box after the action.
It ends nothing itself: paneless-shutdown plays the logoff sound and carries the action out.

usage: shutdown-dialog.py shutdown|logoff
       shutdown-dialog.py ask logout|halt|reboot      no dialog, only the programs; exits 10 on Cancel there
       shutdown-dialog.py pick shutdown|logoff        only the dialog, asks no program (Windows Security)
"""
import base64
import getpass
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

LAST = os.path.join(os.path.expanduser("~"), ".config", "paneless", "shutdown-last")
HELP = 99                              # after Cancel, like Win2K (RESPONSE_HELP goes left)
ART = "/usr/share/paneless/security"     # msgina banner + stripe (security/), 411 px wide
# Win2K's own Shut Down Windows icon (shell32.dll icon resource 262, 32x32, matches the real
# dialog pixel for pixel); doubled with nearest-neighbour on HiDPI like the other theme bitmaps.
SHUTDOWN_ICON = (
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAABc0lEQVR42r2XYa6EIAyEy4Z72ZtR"
    "b1ZOxvuxNroIbUF8JBuyhjgfA0wxgNGIqFT/AyxswRJGxJ/nzLwUJHiF6yYgygTCMAARlZTSbVDO"
    "2QSZdSq2HtaC27Z1QUS4BpFeHO2BxB4ZIgIRLQVpQUR9HaXnYRBEBGau90qplz3qWyQdALsb5Cpo"
    "bVQHgA/EK/YAQMxrg1hH9hlAaaRFSQDhBJmcPAAAfFxJUb4cd6D0OAk/fgdC243XAYJ0Zbm4A2Bv"
    "O/ImQM4ZmBmI6Aii/fsLVv1cdAokwc405J+jN7vxjljvRzERFRG/5vqZ5fMgPfGbAxKtdUHRQVzi"
    "/iXIOQ+C6OICcLna2cVIissIiDX7CiSoALgdQpndIFbrjYvq8Ue/I42Zdsdol9LiKa31PeA6O0u4"
    "PhFBqQBDIJorGkDUKgAiqiD10sxcTLzBajri+E5oao4mexfEsLyrNVtainUBtYSfAtxALl9CQ+9e"
    "VVzLC+/8n/YHjG8RaRvatfsAAAAASUVORK5CYII=")


def banner(widget):
    """Win2K's Shut Down Windows opens with the msgina "Windows 2000 Professional" banner
    (411x72) and its 5 px stripe, flush with the frame. Native 2x art on HiDPI."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    scale = max(1, widget.get_scale_factor())
    for name in ("banner-small", "stripe"):
        path = "%s/%s-%dx.png" % (ART, name, 2 if scale >= 2 else 1)
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(path)
        except Exception:
            continue
        surf = Gdk.cairo_surface_create_from_pixbuf(pb, 2 if scale >= 2 else 1, None)
        img = Gtk.Image.new_from_surface(surf)
        img.set_halign(Gtk.Align.START)
        box.pack_start(img, False, False, 0)
    return box


def shutdown_icon(widget):
    """The 32x32 Win2K Shut Down Windows icon; falls back to the theme's system-shutdown."""
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type("png")
        loader.write(base64.b64decode(SHUTDOWN_ICON))
        loader.close()
        pb = loader.get_pixbuf()
        scale = 2 if widget.get_scale_factor() >= 2 else 1
        if scale == 2:
            pb = pb.scale_simple(64, 64, GdkPixbuf.InterpType.NEAREST)
        return Gtk.Image.new_from_surface(Gdk.cairo_surface_create_from_pixbuf(pb, scale, None))
    except Exception:
        return Gtk.Image.new_from_icon_name("system-shutdown", Gtk.IconSize.DIALOG)


CSS_EXTRA = b"""
#paneless-shutdown { -GtkDialog-content-area-border: 0; }
#paneless-shutdown button:not(.combo) { margin: 0; padding: 2px 0 4px 0; }  /* exact 75x23, label as Win2K */
"""


class BoxLabel(Gtk.Label):
    """A wrapping label with a fixed W x H size (a Win2K static control): GtkFixed asks its
    children for their plain preferred height, which for a wrapping GtkLabel is the height at
    its narrowest width."""
    def __init__(self, w, h):
        super().__init__(xalign=0, yalign=0)
        self._w, self._h = w, h
        self.set_line_wrap(True)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.CONSTANT_SIZE

    def do_get_preferred_width(self):
        return self._w, self._w

    def do_get_preferred_height(self):
        return self._h, self._h


def login1_can(method):
    """Ask logind (org.freedesktop.login1.Manager.Can*) whether an action is allowed."""
    try:
        out = subprocess.run(
            ["gdbus", "call", "--system", "--dest", "org.freedesktop.login1",
             "--object-path", "/org/freedesktop/login1",
             "--method", "org.freedesktop.login1.Manager." + method],
            capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return True
    return "'yes'" in out or "'challenge'" in out or not out


def options():
    user = getpass.getuser().rpartition('\\')[2]
    opts = [
        ("logout", "Log off %s" % user,
         "Ends your session, leaving the computer running on full power."),
        ("halt", "Shut down",
         "Ends your session and shuts down Windows so that you can safely turn off power."),
        ("reboot", "Restart",
         "Ends your session, shuts down Windows, and starts Windows again."),
    ]
    try:                               # "Disable Logoff" (gpedit.msc)
        import paneless_policy
        opts = opts[1:] if paneless_policy.on("NoLogoff") else opts
    except ImportError:
        pass
    if not login1_can("CanPowerOff"):      # "Shut down the system" (Local Security Policy): only Log off and Stand by are left
        opts = [o for o in opts if o[0] not in ("halt", "reboot")]
    if login1_can("CanSuspend"):
        opts.append(("suspend", "Stand by",
                     "Maintains your session, keeping the computer running on low power "
                     "with data still in memory."))
    if os.path.exists("/etc/systemd/sleep.conf.d/90-paneless-hibernate.conf") and os.path.exists("/hiberfil.sys"):      # "Enable hibernate support"
        opts.append(("hibernate", "Hibernate",
                     "Saves your session and turns off the computer. The next time the "
                     "computer is started, your session will be restored."))
    return opts


def read_last(valid):
    try:
        with open(LAST) as f:
            v = f.read().strip()
    except OSError:
        v = ""
    return v if v in valid else "halt" if "halt" in valid else valid[0]


def write_last(v):
    try:
        os.makedirs(os.path.dirname(LAST), exist_ok=True)
        with open(LAST, "w") as f:
            f.write(v + "\n")
    except OSError:
        pass


def over(d, xid):
    """Opened from Windows Security: belongs to its full-screen background, which otherwise drops below the taskbar."""
    try:
        import gi
        gi.require_version("GdkX11", "3.0")
        from gi.repository import GdkX11
        w = GdkX11.X11Window.foreign_new_for_display(d.get_display(), xid)
        if w is not None:
            d.get_window().set_transient_for(w)
    except Exception as e:
        print("shutdown-dialog:", e, file=sys.stderr)


def base_dialog(title):
    d = Gtk.Dialog(title=title)
    d.set_resizable(False)
    d.set_position(Gtk.WindowPosition.CENTER_ALWAYS)
    d.set_keep_above(True)
    d.set_skip_taskbar_hint(True)      # as in Windows: no taskbar button
    d.set_border_width(6)
    if os.environ.get("PANELESS_OVER", "").isdigit():
        d.connect("realize", over, int(os.environ["PANELESS_OVER"]))
    return d


def shutdown_dialog():
    opts = options()
    keys = [o[0] for o in opts]
    d = base_dialog("Shut Down Windows")
    d.set_icon_name("system-shutdown")
    d.set_border_width(0)
    d.set_name("paneless-shutdown")
    css = Gtk.CssProvider()            # banner flush with the frame; Win2K control sizes (below)
    css.load_from_data(CSS_EXTRA)
    Gtk.StyleContext.add_provider_for_screen(d.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    area = d.get_content_area()
    area.set_spacing(0)
    area.pack_start(banner(d), False, False, 0)

    # Below the banner, everything sits where Win2K's dialog template puts it (pixels measured on the
    # real 1x dialog, client area 411 px wide; GTK doubles them at 2x): icon at (20,11),
    # question at (66,11), drop-down list 260x21 at (66,33), description 260 px wide at (66,65),
    # OK / Cancel / Help 75x23 at x 164 / 245 / 326, y 133, 11 px above the bottom edge.
    fixed = Gtk.Fixed()
    fixed.set_size_request(411, 167)
    fixed.put(shutdown_icon(d), 20, 11)
    lbl = Gtk.Label(label="What do you want the computer to do?", xalign=0)
    fixed.put(lbl, 66, 11)
    combo = Gtk.ComboBoxText()
    for k, text, _ in opts:
        combo.append(k, text)
    combo.set_active_id(read_last(keys))
    combo.set_size_request(260, 21)
    for cell in combo.get_cells():     # Win2K item: 15 px high (13 px text + 1 above/below), text at x+1
        cell.set_padding(max(0, cell.get_padding()[0] - 1), 1)
    fixed.put(combo, 66, 33)
    desc = BoxLabel(260, 52)
    fixed.put(desc, 66, 65)

    def on_changed(c):
        k = c.get_active_id()
        desc.set_text(next((o[2] for o in opts if o[0] == k), ""))
    combo.connect("changed", on_changed)
    on_changed(combo)
    area.pack_start(fixed, False, False, 0)

    for i, (text, resp) in enumerate((("OK", Gtk.ResponseType.OK), ("Cancel", Gtk.ResponseType.CANCEL),
                                      ("Help", HELP))):
        b = Gtk.Button(label=text)
        b.set_size_request(75, 23)
        b.connect("clicked", lambda _b, r=resp: d.response(r))
        fixed.put(b, 164 + 81 * i, 133)
        if resp == Gtk.ResponseType.OK:
            b.set_can_default(True)
            ok = b
    action_box = d.get_action_area().get_parent()   # GtkDialog's (empty) button row: not used
    action_box.set_no_show_all(True)
    action_box.hide()

    # Win2K: OK keeps the default ring and Enter presses it while the list has the focus. The combos
    # GTK module does this session-wide; done here too so it holds when the module is not loaded.
    def keep_default(w):    # the list's internal toggle button must not take the default
        if isinstance(w, Gtk.Button):
            w.set_receives_default(False)
        if isinstance(w, Gtk.Container):
            w.forall(keep_default)
    combo.forall(keep_default)

    def on_key(_w, ev):
        if ev.keyval not in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter):
            return False
        focus = d.get_focus()
        if isinstance(focus, Gtk.Button) and focus.get_ancestor(Gtk.ComboBox) is None:
            return False    # Enter on a focused push button presses that button
        d.response(Gtk.ResponseType.OK)
        return True
    d.connect("key-press-event", on_key)
    d.show_all()
    ok.grab_default()
    combo.grab_focus()
    while True:
        resp = d.run()
        if resp != HELP:
            break
        try:    # Win2K: Help opens the "Shutting down your computer" topic; dialog stays
            subprocess.Popen(["paneless-help"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
    k = combo.get_active_id()
    d.destroy()
    if resp != Gtk.ResponseType.OK or not k:
        return None
    write_last(k)
    return k


def logoff_dialog():
    # Placed as on the real dialog (guidebookgallery.org, 288x123 with frame, client area 282x98):
    # key at (21,18), question at (74,24), Yes / No 65x23 at x 74 / 149, y 62
    d = base_dialog("Log Off Windows")
    d.set_icon_name("system-log-out")
    d.set_border_width(0)
    d.set_name("paneless-logoff")
    css = Gtk.CssProvider()
    css.load_from_data(b"#paneless-logoff { -GtkDialog-content-area-border: 0; }"
                       b"#paneless-logoff button { margin: 0; padding: 2px 0 4px 0; min-width: 0; }")
    Gtk.StyleContext.add_provider_for_screen(d.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    fixed = Gtk.Fixed()
    fixed.set_size_request(282, 98)
    # the 48x48 image of shell32.dll's Log Off icon, whose key is 31x32 at (9,8); pixel-doubled at 2x
    # (theme 48x48@2)
    icon = Gtk.Image.new_from_icon_name("system-log-out", Gtk.IconSize.DIALOG)
    icon.set_pixel_size(48)
    fixed.put(icon, 12, 10)
    fixed.put(Gtk.Label(label="Are you sure you want to log off?", xalign=0), 74, 24)
    for i, (text, resp) in enumerate((("_Yes", Gtk.ResponseType.OK), ("_No", Gtk.ResponseType.CANCEL))):
        b = Gtk.Button(label=text, use_underline=True)
        b.set_size_request(65, 23)
        b.connect("clicked", lambda _b, r=resp: d.response(r))
        fixed.put(b, 74 + 75 * i, 62)
        if i == 0:
            b.set_can_default(True)
            yes = b
    d.get_content_area().set_spacing(0)
    d.get_content_area().pack_start(fixed, False, False, 0)
    action_box = d.get_action_area().get_parent()   # GtkDialog's (empty) button row: not used
    action_box.set_no_show_all(True)
    action_box.hide()
    fixed.show_all()
    yes.grab_default()
    yes.grab_focus()
    d.show_all()
    resp = d.run()
    d.destroy()
    return "logout" if resp == Gtk.ResponseType.OK else None


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "shutdown"
    if mode == "pick":
        choice = logoff_dialog() if sys.argv[2:] == ["logoff"] else shutdown_dialog()
        print(choice or "")
        return 0 if choice else 1
    box = []

    def early():        # the status box gets ready behind the dialog, so that it is there at once after OK
        if end_session is not None and not box:
            box.append(end_session.start_box())
        return False
    try:
        sys.path.insert(1, os.path.dirname(os.path.realpath(__file__)))
        import end_session
    except Exception as e:
        print("shutdown-dialog:", e, file=sys.stderr)
        end_session = None
    if mode == "ask":
        choice = sys.argv[2]
    else:
        GLib.timeout_add(400, early)
        choice = logoff_dialog() if mode == "logoff" else shutdown_dialog()
    if not choice:
        return 1
    pid = 0
    if choice in ("logout", "halt", "reboot") and end_session is not None:
        try:
            early()
            go_on, pid = end_session.finish(choice, box[0])
        except Exception as e:      # our fault: end the session without asking, as before
            print("shutdown-dialog:", e, file=sys.stderr)
            go_on = True
        if not go_on:
            return 10
    print(choice, pid or "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
