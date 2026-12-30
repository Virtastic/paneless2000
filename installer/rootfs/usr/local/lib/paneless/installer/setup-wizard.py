#!/usr/bin/env python3
"""The inner pages of "Windows 2000 Professional Setup", after the Welcome page (setup-welcome.py).

The pages follow the CD's own dialogs (syssetup.dll 96, 53, 54, 104, 114, 50; netshell.dll 21007) and the wording of its
text-mode disk pages. All the work is done by the stock installation engine (setup_engine.py).

Exit codes, read by paneless-setup:
  0   finished (the computer restarts, or the box after a failed installation was closed)
  10  quit by the user, nothing was written
  11  Back on the first page: show the Welcome page again
  anything else: open the stock installer. Only possible before "Install" was confirmed.
"""
import datetime
import getpass
import importlib.util
import math
import os
import re
import signal
import subprocess
import sys
import threading
import zoneinfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import setup_engine as eng  # noqa: E402

import cairo  # noqa: E402
import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402

ART = os.environ.get("PANELESS_SETUP_WIZART", "/usr/share/paneless/installer/wizard")
ICONS = os.environ.get("PANELESS_SETUP_ICONS", "/usr/share/icons/Win2K/32x32")
ART16 = ART + "16"                      # the CD's own 16-colour drawings of the pictures that have more colours
HERE = os.path.dirname(os.path.abspath(__file__))
THEME16 = os.environ.get("PANELESS_SETUP_THEME16", os.path.join(HERE, "theme16", "gtk-3.0"))      # written by make-theme16
TITLE = "Windows 2000 Professional Setup"
QUIT, BACK, STOCK = 10, 11, 20
W, H, HEAD, SEP = 498, 362, 58, 313     # client area, header band, line above the buttons (measured, installer/refs/)
OX, OY = 11, 71                         # where a page's dialog starts in the client area
CSS = b"""
.paneless-setup-white { background-color: #ffffff; }
.paneless-setup-face { background-color: #d4d0c8; }
"""   # the width of "< Back" and "Next >": class paneless-wizard-button in the theme
USER_RE = r"[a-z_][a-z0-9_-]*"
HOST_RE = r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?"

# the same four slides as in the stock pages (installer/tools/render_provision.py)
SLIDES = [
    ("Installing Windows 2000", "Setup is installing Windows 2000 Professional on your computer.", [
        ("setup", "Please wait while Setup installs Windows 2000.  This may take several minutes."),
        ("apps/preferences-system-power", "Keep your computer connected to its power adapter.  Do not close the lid or turn it off "
         "until Setup is complete.")]),
    ("Finding Your Way Around", "Your programs, files and settings are only a few clicks away.", [
        ("places/computer", "My Computer shows the disks and drives in your computer, and Control Panel."),
        ("places/folder-documents", "My Documents is the place for your letters, pictures and other files."),
        ("apps/preferences-system", "Use Control Panel to change the display, sounds, power options and other settings.")]),
    ("Windows 2000 on Your Computer", "Setup installs support for the features of this computer.", [
        ("devices/input-mouse", "On a Pixelbook you can use the touch screen or the pen wherever you would use the mouse.  "
         "Fold the screen back to use it as a tablet."),
        ("devices/input-keyboard", "Its Search key opens the Start menu.  The keys in the top row change the brightness and the volume."),
        ("apps/preferences-system-power", "To make the battery last longer, open Power Options in Control Panel.")]),
    ("After Setup Is Complete", "Setup is still installing Windows 2000.  When it has finished:", [
        ("setup", "Click Finish, and remove the USB flash drive or CD while the computer restarts."),
        ("apps/system-users", "Log on with the user name and password that you chose during Setup."),
        ("apps/update-manager", "To keep your computer up to date, click Start, and then click Windows Update.")]),
]


def dx(v):
    return int(v * 1.5 + 0.5)


def dy(v):
    return int(v * 1.625 + 0.5)


def load_welcome():
    """setup-welcome.py as a module: its drawing code"""
    s = importlib.util.spec_from_file_location("setup_welcome", os.path.join(HERE, "setup-welcome.py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


LOOK = None                             # setup-welcome.py while the pages have the 16 colours of GUI-mode Setup, else None


def look16():
    """The real GUI-mode Setup runs in 16 colours: a copy of the theme in these colours on top of the theme (for this program only, not for
    what it starts), a title bar and frame like those of the Welcome page, 16-colour icons. If anything is missing: the normal look."""
    global LOOK
    try:
        if not os.path.exists(os.path.join(THEME16, "gtk.css")):
            return
        m, sheets = load_welcome(), []
        for f, prio in (("gtk.css", Gtk.STYLE_PROVIDER_PRIORITY_SETTINGS + 1), ("over.css", 860)):
            p = Gtk.CssProvider()
            p.load_from_path(os.path.join(THEME16, f))
            sheets.append((p, prio))
        for p, prio in sheets:
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, prio)
        LOOK = m
    except Exception as e:
        eng.log("normal look: %s: %s" % (type(e).__name__, str(e)[:200]))


class Frame:
    """The title bar and frame of a window, drawn in the window itself (the window manager's has the desktop's colours). They lie in the
    margins of the window's only child; the window manager still moves the window, and the X asks to close it as its X does."""
    TOP, SIDE = 22, 3

    def __init__(self, win, bottom=3):
        self.win, self.live, self.down, self.over = win, True, False, False
        win.set_decorated(False)
        c = win.get_child()
        c.set_margin_top(self.TOP)
        c.set_margin_bottom(bottom)
        c.set_margin_start(self.SIDE)
        c.set_margin_end(self.SIDE)
        win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
        win.connect_after("draw", self.draw)
        win.connect("button-press-event", self.press)
        win.connect("button-release-event", self.release)
        win.connect("motion-notify-event", self.motion)
        win.connect("window-state-event", self.active)
        self.on = True

    def closable(self, live):
        if live != self.live:
            self.live, self.down = live, False
            self.win.queue_draw()

    def active(self, w, ev):
        """What the window manager says: an open list or menu takes the keyboard for itself, but the title bar stays blue then."""
        on = bool(ev.new_window_state & Gdk.WindowState.FOCUSED)
        if on != self.on:
            self.on = on
            w.queue_draw()
        return False

    def draw(self, w, cr):
        m, fw, fh = LOOK, w.get_allocated_width(), w.get_allocated_height()
        m.bevel(cr, 0, 0, fw, fh, m.SILVER, m.BLACK, m.WHITE, m.GREY)
        on = self.on
        m.rect(cr, 3, 3, fw - 6, 18, m.NAVY if on else m.GREY)
        cr.save()
        cr.rectangle(3, 3, fw - 6 - 20, 18)
        cr.clip()
        m.text(cr, w.get_title() or "", 5, 5, m.font("Tahoma", 11, bold=True), m.WHITE if on else m.SILVER)
        cr.restore()
        m.draw_close(cr, fw - 21, 5, enabled=self.live, pressed=self.down and self.over)
        return False

    def on_x(self, ev):
        x = self.win.get_allocated_width() - 21
        return x <= ev.x < x + 16 and 5 <= ev.y < 19

    def mine(self, ev):
        """Not in the page: clicks that no control wanted arrive here too, some with the coordinates of the control's own window."""
        return ev.window == self.win.get_window() and 0 <= ev.y < self.TOP - 1

    def press(self, w, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS or not self.mine(ev):
            return False
        if ev.button == 1 and self.on_x(ev):
            self.down = self.over = self.live
            w.queue_draw()
        elif ev.button == 1:
            w.begin_move_drag(1, int(ev.x_root), int(ev.y_root), ev.time)
        elif ev.button == 3 and self.live:
            w.get_window().show_window_menu(ev)
        return True

    def motion(self, w, ev):
        if self.down and self.over != self.on_x(ev):
            self.over = not self.over
            w.queue_draw()
        return False

    def release(self, w, ev):
        if ev.button != 1 or not self.down:
            return False
        self.down = False
        w.queue_draw()
        if self.on_x(ev):
            w.close()                   # a "delete-event", as from the window manager
        return True


def surface(name, scale):
    """A bitmap of the CD; at 2x every pixel is doubled."""
    for p in ([os.path.join(ART16, name + ".png")] if LOOK else []) + [os.path.join(ART, name + ".png"), os.path.join(ICONS, name + ".png")]:
        if os.path.exists(p):
            pb = GdkPixbuf.Pixbuf.new_from_file(p)
            if scale > 1:
                pb = pb.scale_simple(pb.get_width() * scale, pb.get_height() * scale, GdkPixbuf.InterpType.NEAREST)
            return Gdk.cairo_surface_create_from_pixbuf(pb, scale, None)
    return None


class Lines(Gtk.DrawingArea):
    """An etched line."""
    def __init__(self, w):
        super().__init__()
        self.set_size_request(w, 2)
        self.connect("draw", self.draw_it)

    def draw_it(self, _w, cr):
        for y, c in ((0, 128 / 255), (1, 1)):
            cr.set_source_rgb(c, c, c)
            cr.rectangle(0, y, self.get_allocated_width(), 1)
            cr.fill()
        if LOOK:                        # it ends with a white pixel (installer/refs/)
            cr.rectangle(self.get_allocated_width() - 1, 0, 1, 1)
            cr.fill()


class Text(Gtk.Label):
    """Text that wraps at a fixed width. Gtk.Fixed asks a wrapping label for its height at its smallest width, which made the
    window taller; this one always answers for the width it really gets."""
    width = 0

    def do_get_preferred_height(self):
        return self.get_preferred_height_for_width(self.width) if self.width else Gtk.Label.do_get_preferred_height(self)

    def wrap_at(self, w):
        self.width = w
        self.set_line_wrap(True)
        self.set_size_request(w, -1)
        self.set_max_width_chars(1)


class Page(Gtk.Fixed):
    title = sub = ""
    next_label, can_back, can_next, can_close = "_Next >", True, True, True

    def __init__(self, wiz):
        super().__init__()
        self.wiz = wiz
        self.set_size_request(W, SEP - HEAD - 2)
        self.build()

    def at(self, w, x, y):              # client coordinates -> this page
        self.put(w, x, y - HEAD - 2)
        return w

    def du(self, w, x, y):              # the CD's dialog units
        return self.at(w, OX + dx(x), OY + dy(y))

    def text(self, s, x, y, w=None, target=None):
        lab = Text(xalign=0, yalign=0)
        if target is not None:
            lab.set_text_with_mnemonic(s.replace("_", "__").replace("&", "_"))
            lab.set_mnemonic_widget(target)
        else:
            lab.set_text(s)
        if w:
            lab.wrap_at(dx(w))
        return self.du(lab, x, y)

    def icon(self, name, x=21, y=7):
        im = Gtk.Image()
        im.set_from_surface(surface(name, self.wiz.scale))
        return self.du(im, x, y)

    def entry(self, x, y, w, secret=False, limit=0):
        e = Gtk.Entry(activates_default=True)
        e.set_width_chars(1)
        e.set_size_request(dx(w), dy(14))
        if secret:
            e.set_visibility(False)
            e.set_invisible_char("*")
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        if limit:
            e.set_max_length(limit)
        return self.du(e, x, y)

    def button(self, label, x, y, cb, w=50):
        b = Gtk.Button.new_with_mnemonic(label.replace("&", "_"))
        b.set_size_request(dx(w), 23)
        b.connect("clicked", cb)
        return self.du(b, x, y)

    def build(self):
        pass

    def enter(self):                    # shown
        pass

    def leave(self):                    # Next pressed: call self.wiz.forward() when all is well
        self.wiz.forward()


class Prepare(Page):
    """syssetup.dll 72, Installing Devices."""
    title, sub = "Installing Devices", "Setup is detecting devices on your computer."
    can_back = can_next = False

    def build(self):
        self.icon("setup")
        self.text("Please wait while Setup detects the devices on your computer, such as the keyboard and the disks.  "
                  "This may take a minute.", 53, 7, 245)
        self.bar = Gtk.ProgressBar()
        self.bar.set_size_request(dx(275), dy(11))
        self.du(self.bar, 21, 58)
        self.tick = 0

    def enter(self):
        self.wiz.work(self.wiz.engine.prepare, self.ready)
        self.steps = GLib.timeout_add(500, self.pulse)

    def pulse(self):
        if self.wiz.page is not self:
            return False
        # Windows 2000 fills this bar once, from left to right; blocks that run to and fro did not exist yet. The engine says nothing
        # while it starts (seconds on a disk, a minute from a USB stick): slower and slower up to the middle, then one step an answer.
        self.tick += 0.5
        f = min(1.0, 0.5 + self.wiz.answers / 22) if self.wiz.answers else 0.5 * (1 - math.exp(-self.tick / 25))
        self.bar.set_fraction(max(self.bar.get_fraction(), f))
        return True

    def ready(self, how):
        if how == "running":
            return self.wiz.show("progress")
        self.bar.set_fraction(1.0)
        self.wiz.forward()


class Regional(Page):
    """syssetup.dll 96."""
    title, sub = "Regional Settings", "You can customize Windows 2000 for different regions and languages. "
    locale = None

    def build(self):
        self.icon("globe")
        self.text("The system locale and user locales control how numbers, currencies, and dates appear.", 53, 7, 253)
        self.loc = self.text("", 53, 30, 250)
        self.text("To change system or user locale settings, click Customize.", 53, 61)
        self.b1 = self.button("&Customize...", 245, 58, self.pick_locale)
        self.du(Lines(dx(257)), 53, 78)
        self.text("The keyboard layout controls the characters that appear when you type.", 53, 85, 245)
        self.kbd = self.text("", 53, 101, 250)
        self.text("To change the keyboard layout, click Customize.", 53, 131)
        self.b2 = self.button("C&ustomize...", 245, 128, self.pick_keyboard)

    def enter(self):
        if self.locale is None:
            e = self.wiz.engine
            self.wiz.work(lambda: (e.locale(), eng.locale_names(), e.keyboards()), self.loaded)

    def loaded(self, r):
        loc, self.names, (setting, layouts) = r
        self.locale = loc if loc in self.names else "en_US.UTF-8"
        self.layouts = []               # (layout, variant, name)
        for x in layouts:
            for v in x.get("variants") or [{"code": "", "name": x["name"]}]:
                name = v["name"] if v["name"].startswith(x["name"].split(" (")[0]) or not v["code"] else "%s - %s" % (x["name"], v["name"])
                self.layouts.append((x["code"], v["code"], name))
        self.layouts.sort(key=lambda t: t[2].lower())
        want = (setting.get("layout"), setting.get("variant") or "")
        self.layout = next((t for t in self.layouts if t[:2] == want), None) or next(t for t in self.layouts if t[:2] == ("us", ""))
        self.show_choice()

    def show_choice(self):
        n = self.names[self.locale]
        self.loc.set_text("The system locale is set to %s, and the user locale is set to %s for all users on the computer." % (n, n))
        self.kbd.set_text("Each user will use the %s keyboard layout." % self.layout[2])

    def pick_locale(self, _b):
        rows = sorted(((c, n) for c, n in self.names.items()), key=lambda t: t[1].lower())
        r = self.wiz.choose("Regional Options", "Your &locale (location):", rows, self.locale)
        if r:
            self.locale = r
            self.show_choice()

    def pick_keyboard(self, _b):
        rows = [(i, t[2]) for i, t in enumerate(self.layouts)]
        r = self.wiz.choose("Keyboard Layout", "&Keyboard layout:", rows, self.layouts.index(self.layout))
        if r is not None:
            self.layout = self.layouts[r]
            self.show_choice()

    def leave(self):
        self.wiz.work(lambda: self.wiz.engine.set_region(self.locale, self.layout[0], self.layout[1], getpass.getuser()),
                      lambda _r: self.wiz.forward())


class Network(Page):
    """In the place and style of netshell.dll 21007. It shows the real state; joining a wireless network is done by the
    same window as on the desktop."""
    title, sub = "Networking Settings", "This page lets you connect this computer to a network."

    def build(self):
        self.icon("net")
        self.state = self.text("", 53, 7, 245)
        self.text("If your computer is connected to the Internet, Setup also installs the latest updates.  "
                  "You can also connect later, after Setup is complete.", 53, 40, 245)
        self.wt = self.text("To connect to a wireless network, click Wireless.", 53, 75)
        self.wb = self.button("&Wireless...", 245, 72, self.wireless)
        self.text("If you do not want to connect to a network now, click Next.", 53, 100, 245)
        self.child = None

    def enter(self):
        self.refresh()
        GLib.timeout_add_seconds(2, self.refresh)

    def refresh(self):
        if self.wiz.page is not self:
            return False
        wired, wifi, radio = self.look()
        if wired or wifi:
            how = "the wireless network %s" % wifi if wifi else "a network by cable"
            self.state.set_text("This computer is connected to %s." % how)
        elif radio:
            self.state.set_text("This computer is not connected to a network.")
        else:
            self.state.set_text("This computer is not connected to a network.  To connect it, plug in a network cable.")
        self.wt.set_sensitive(radio)
        self.wb.set_sensitive(radio)
        return True

    @staticmethod
    def look():
        """(a cable connection is up, name of the wireless network, there is a wireless adapter)"""
        wired, wifi, radio = False, "", False
        try:
            out = subprocess.run(["nmcli", "-t", "-e", "no", "-f", "TYPE,STATE,CONNECTION", "device"], capture_output=True, text=True,
                                 timeout=5, env=dict(os.environ, LC_ALL="C.UTF-8")).stdout
        except (OSError, subprocess.SubprocessError):
            return False, "", False
        for line in out.splitlines():
            t, st, name = (line.split(":", 2) + ["", ""])[:3]
            if t == "wifi":
                radio = True
                if st == "connected":
                    wifi = name or "you chose"
            elif t == "ethernet" and st == "connected":
                wired = True
        return wired, wifi, radio

    def wireless(self, _b):
        if self.child is None or self.child.poll() is not None:
            try:
                self.child = subprocess.Popen(["/usr/local/bin/paneless-wireless"], stdin=subprocess.DEVNULL,
                                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                self.wb.set_sensitive(False)


class Personalize(Page):
    """syssetup.dll 53."""
    title = "Personalize Your Software"
    sub = "Setup uses the information you provide about yourself to personalize your Windows 2000 software."

    def build(self):
        self.icon("name")
        self.text("Type your full name.", 53, 7, 242)
        self.name = self.entry(132, 35, 163, limit=100)
        self.text("Na&me:", 54, 37, target=self.name)
        org = self.entry(132, 55, 163)
        org.set_sensitive(False)        # nothing in the system keeps it
        self.text("&Organization:", 54, 57, target=org).set_sensitive(False)

    def enter(self):
        self.name.grab_focus()

    def leave(self):
        n = " ".join(self.name.get_text().split())
        if not n:
            return self.wiz.tell("Setup cannot continue until you enter your name.", self.name)
        if re.search(r"[:,=\x00-\x1f]", n):
            return self.wiz.tell("The name cannot contain any of these characters:  :  ,  =", self.name)
        self.name.set_text(n)
        self.wiz.forward()


class Account(Page):
    """syssetup.dll 54; the account is the user's own one instead of Administrator."""
    title, sub = "Computer Name and Password", "You must provide a name and a password for your computer."

    def build(self):
        self.icon("computer")
        self.text("Setup has suggested a name for your computer.  If your computer is on a network, your network administrator "
                  "can tell you what name to use.", 53, 7, 242)
        self.host = self.entry(138, 35, 157, limit=63)
        self.text("&Computer name:", 54, 37, target=self.host)
        self.icon("keys", 21, 57)
        self.text("Setup creates a user account for you.  You use this account to log on, and when you need full access to "
                  "your computer.", 53, 57, 248)
        self.user = self.entry(138, 82, 157, limit=32)
        self.text("&User name:", 53, 85, target=self.user)
        self.pw = self.entry(138, 101, 157, secret=True)
        self.text("&Password:", 53, 104, target=self.pw)
        self.pw2 = self.entry(138, 120, 157, secret=True)
        self.text("C&onfirm password:", 53, 123, target=self.pw2)
        self.made = ("", "")

    def enter(self):
        full = self.wiz.pages["personalize"].name.get_text()
        first = re.sub(r"[^a-z0-9]", "", (full.split() or [""])[0].lower().translate(str.maketrans("äöüéèêáàâíóúñç", "aoueeeaaaiounc")))
        first = re.sub(r"^[0-9]+", "", first) or "user"
        if self.user.get_text() == self.made[0]:
            self.user.set_text(first)
        if self.host.get_text() == self.made[1]:
            self.host.set_text(first[:50] + "-pc")
        self.made = (first, first[:50] + "-pc")
        self.pw.grab_focus()

    def leave(self):
        host, user, pw = self.host.get_text().strip(), self.user.get_text().strip(), self.pw.get_text()
        if not re.fullmatch(HOST_RE, host):
            return self.wiz.tell("The computer name is not valid.  Use letters, numbers and hyphens (-) only.  "
                                 "It cannot begin or end with a hyphen.", self.host)
        if not re.fullmatch(USER_RE, user):
            return self.wiz.tell("The user name is not valid.  Use small letters, numbers, hyphens (-) and underscores (_) only.  "
                                 "It must begin with a letter.", self.user)
        if not pw:
            return self.wiz.tell("You must type a password.", self.pw)
        if pw != self.pw2.get_text():
            self.pw.set_text("")
            self.pw2.set_text("")
            return self.wiz.tell("The passwords you entered do not match.  Type the password again in both boxes.", self.pw)
        name = self.wiz.pages["personalize"].name.get_text()
        e = self.wiz.engine

        def send():
            ok = e.check_username(user)
            if ok == "OK":
                e.set_identity(name, user, pw, host)
            return ok

        def sent(ok):
            if ok == "OK":
                return self.wiz.forward()
            self.wiz.tell({"ALREADY_IN_USE": "This user name is already in use.  Type a different one.",
                           "SYSTEM_RESERVED": "This user name is reserved for the system.  Type a different one.",
                           "TOO_LONG": "This user name is too long.  Type a shorter one."
                           }.get(ok, "The user name is not valid.  Type a different one."), self.user)
        self.wiz.work(send, sent)


class DateTime(Page):
    title, sub = "Date and Time Settings", "Set the correct time zone for your Windows computer."

    def build(self):
        self.icon("clock")
        self.text("Date && Time".replace("&&", "&"), 53, 7)
        self.day = self.text("", 53, 20, 150)
        self.clock = self.text("", 210, 20, 80)
        self.combo = Gtk.ComboBoxText()
        self.combo.set_size_request(dx(242), -1)
        self.du(self.combo, 53, 57)
        self.text("&Time Zone", 53, 45, target=self.combo)
        dst = Gtk.CheckButton.new_with_mnemonic("Automatically adjust clock for _daylight saving changes")
        dst.set_active(True)
        dst.set_sensitive(False)        # the system always does
        self.du(dst, 53, 80)
        self.text("The date and time come from your computer's clock.  They are corrected from the Internet when this computer "
                  "is connected.", 53, 104, 245)
        self.zones = []
        self.combo.connect("changed", lambda _c: self.tick())

    def enter(self):
        if not self.zones:
            self.wiz.work(lambda: (self.wiz.engine.timezone(), eng.time_zones()), self.loaded)
        GLib.timeout_add_seconds(1, self.tick)

    def loaded(self, r):
        now, self.zones = r
        ids = [z for _t, z in self.zones]
        if now and now not in ids and "/" in now and not now.startswith("Etc/"):
            self.zones.insert(0, (now.replace("_", " "), now))     # the detected place itself
            ids.insert(0, now)
        for t, _z in self.zones:
            self.combo.append_text(t)
        self.combo.set_active(ids.index(now) if now in ids else ids.index("America/New_York"))
        self.tick()

    def tick(self):
        i = self.combo.get_active()
        if self.wiz.page is self and i >= 0:
            t = datetime.datetime.now(zoneinfo.ZoneInfo(self.zones[i][1]))
            self.day.set_text(t.strftime("%A, %B ") + "%d, %d" % (t.day, t.year))
            self.clock.set_text(t.strftime("%I:%M:%S %p").lstrip("0"))
        return self.wiz.page is self

    def leave(self):
        z = self.zones[self.combo.get_active()][1]
        self.wiz.work(lambda: self.wiz.engine.set_timezone(z), lambda _r: self.wiz.forward())


WHY = {"readonly": "write-protected", "inuse": "in use", "group": "part of a group of disks", "unknown": "cannot be used here"}


class Disks(Page):
    """The list of USETUP.EXE's partition page, as a wizard page."""
    title, sub = "Select a Disk", "Setup installs Windows 2000 on the disk you select."

    def build(self):
        self.text("The following list shows the disks of this computer, with their existing partitions and unpartitioned space.",
                  21, 2, 275)
        # number of the disk or -1, text, size, can be selected
        self.store = Gtk.ListStore(int, str, str, bool)
        self.view = Gtk.TreeView(model=self.store, headers_visible=False, enable_search=False)
        for i, right in ((1, 0.0), (2, 1.0)):
            r = Gtk.CellRendererText(xalign=right, ypad=0)
            if i == 1:
                r.set_property("ellipsize", Pango.EllipsizeMode.END)
            c = Gtk.TreeViewColumn("", r, text=i, sensitive=3)
            c.set_expand(i == 1)
            self.view.append_column(c)
        # GTK selects the first row by itself when the list gets the focus: only a click or a key of the user may choose a disk
        self.asked = False
        self.view.get_selection().set_select_function(lambda _s, m, p, _c: self.asked and m[p][3])
        self.view.connect("button-press-event", self.touched)
        self.view.connect("key-press-event", self.touched)
        self.view.get_selection().connect("changed", self.changed)
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_size_request(dx(275), dy(76))
        sw.add(self.view)
        self.du(sw, 21, 22)
        self.note = self.text("", 21, 102, 275)
        self.text("To keep another operating system, encrypt the disk or set up partitions yourself, click Advanced.",
                  21, 128, 215)
        self.button("&Advanced...", 246, 127, self.advanced)
        self.disks = []

    def touched(self, _w, e):
        if e.type != Gdk.EventType.KEY_PRESS or not e.state & (Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.CONTROL_MASK) and \
                Gdk.keyval_name(e.keyval) in ("Up", "Down", "Home", "End", "Page_Up", "Page_Down", "space",
                                              "KP_Up", "KP_Down", "KP_Home", "KP_End", "KP_Page_Up", "KP_Page_Down"):
            self.asked = True
        return False

    def enter(self):
        self.asked = False
        self.store.clear()
        self.note.set_text("")
        self.wiz.buttons()
        self.wiz.work(self.wiz.engine.disks, self.loaded)

    def loaded(self, disks):
        self.disks = disks
        self.store.clear()
        real = [d for d in disks if not d.start_medium]
        small = "too small, Setup needs %d MB" % (-(-self.wiz.engine.min_size // eng.MB))
        for d in real:
            t = "Disk %d   %s" % (d.number, d.model or "Hard disk")
            if d.why:
                t += "   (%s)" % (small if d.why == "small" else WHY[d.why])
            self.store.append((d.number, t, "%d MB" % d.mb, d.usable))
            for what, mb in d.contents():
                self.store.append((-1, "        " + what, "%d MB" % mb, False))
        if not real:
            self.note.set_text("Setup did not find any hard disk on which it can install Windows 2000.")
        elif not any(d.usable for d in real):
            self.note.set_text("Windows 2000 cannot be installed on any of these disks.  To quit Setup, click the Close button.")
        elif len(real) == 1:            # nothing is chosen in advance when there is a choice
            self.asked = True
            self.view.get_selection().select_path(0)
        self.changed()
        self.view.grab_focus()

    def chosen(self):
        m, it = self.view.get_selection().get_selected()
        return next((d for d in self.disks if d.number == m[it][0] and d.usable), None) if it else None

    def changed(self, *_a):
        d = self.chosen()
        if d:
            self.note.set_text("Setup will erase the whole of disk %d.  You are asked again before anything is changed." % d.number)
        elif any(x.usable for x in self.disks):
            self.note.set_text("Select the disk on which you want to install Windows 2000, and then click Next.")
        self.can_next = d is not None
        self.wiz.buttons()

    def advanced(self, _b):
        if self.wiz.ask("Setup will open its other pages, where you can keep another operating system, encrypt the disk or set up "
                        "partitions yourself.  You need to answer the questions of Setup again there.\n\nDo you want to continue?"):
            self.wiz.stock("chosen by the user", tell=False)

    def leave(self):
        d = self.chosen()
        if d:
            self.wiz.work(lambda: self.wiz.engine.make_plan(d), lambda _p: self.wiz.forward())


class Confirm(Page):
    """The last page before anything is written. Enter means Back here."""
    title, sub = "Erase the Disk", "Setup is ready to install Windows 2000."
    next_label = "_Install"

    def build(self):
        self.icon("disk")
        self.head = self.text("", 53, 7, 245)
        self.facts = self.text("", 65, 24, 233)
        self.bold = self.text("", 53, 78, 245)
        self.text("To erase this disk and install Windows 2000 on it, click Install.\n"
                  "To return to the previous page without changing the disk, click Back.", 53, 112, 245)

    def enter(self):
        d = self.wiz.engine.disk
        boot, root = self.wiz.engine.plan
        had = [w.replace("  ", " ") for w, _m in d.contents()]
        had = ", ".join(had[:3]) + (", and %d more" % (len(had) - 3) if len(had) > 3 else "")
        if not had or had == "Unpartitioned space":
            had = "No partitions"
        self.head.set_text("You have asked Setup to install Windows 2000 on this disk:")
        self.facts.set_text("Disk %d:  %s\nSize:  %d MB (%.1f GB)\nContains:  %s\nNew partitions:  %d MB for startup, %d MB for Windows 2000" % (
            d.number, d.model or "Hard disk", d.mb, d.size / 1e9, had, boot["size"] // eng.MB, root["size"] // eng.MB))
        self.facts.set_lines(6)
        self.bold.set_markup("<b>CAUTION: All data on disk %d (%s, %d MB) will be lost.</b>" % (
            d.number, GLib.markup_escape_text(d.model or "Hard disk"), d.mb))
        self.wiz.back.grab_default()
        self.wiz.back.grab_focus()

    def leave(self):
        self.wiz.work(self.wiz.engine.confirm, lambda _r: self.wiz.show("progress"))


class Progress(Page):
    """syssetup.dll 104 with the slides, then 114, Performing Final Tasks."""
    can_back = can_next = can_close = False
    TASKS = (("components", "Installs components"), ("settings", "Saves settings"), ("updates", "Installs updates"),
             ("cleanup", "Removes any temporary files used"))

    def build(self):
        self.slide = Gtk.Fixed()
        self.at(self.slide, 0, HEAD + 2)
        self.text("Status:", 21, 121)
        self.status = self.text("", 49, 121, 245)
        self.bar = Gtk.ProgressBar()
        self.bar.set_size_request(dx(275), dy(11))
        self.du(self.bar, 21, 132)
        self.n, self.final = 0, False

    def enter(self):
        self.wiz.forget_password()
        self.wiz.inhibit()
        self.show_slide()
        GLib.timeout_add_seconds(20, self.next_slide)
        GLib.timeout_add_seconds(1, self.measure)
        self.p = self.wiz.progress = eng.Progress(self.wiz.engine, lambda: GLib.idle_add(self.update))
        self.p.start()

    def put_text(self, s, x, y, w):
        lab = Text(label=s, xalign=0, yalign=0)
        lab.wrap_at(w)
        self.slide.put(lab, x, y)

    def show_slide(self):
        for c in self.slide.get_children():
            self.slide.remove(c)
        self.title, self.sub, items = SLIDES[self.n]
        y = 14
        for name, s in items:
            im = Gtk.Image()
            im.set_from_surface(surface(name, self.wiz.scale))
            self.slide.put(im, OX + dx(21), y)
            self.put_text(s, OX + dx(53), y + (0 if len(s) > 75 else 9), dx(245))
            y += 56
        self.slide.show_all()
        self.wiz.header()

    def next_slide(self):
        if self.wiz.page is not self or self.final:
            return False
        self.n = (self.n + 1) % len(SLIDES)
        self.show_slide()
        return True

    def show_tasks(self):
        """The arrow stands at what the engine is doing now, a check mark at what it has reported as done."""
        for c in self.slide.get_children():
            self.slide.remove(c)
        self.title, self.sub = "Performing Final Tasks", "Setup must complete a final set of tasks."
        im = Gtk.Image()
        im.set_from_surface(surface("setup", self.wiz.scale))
        self.slide.put(im, OX + dx(21), OY + dy(7) - HEAD - 2)
        self.put_text("Please wait while Setup:", OX + dx(55), OY + dy(7) - HEAD - 2, dx(240))
        order = [k for k, _t in self.TASKS]
        now = order.index(self.p.phase) if self.p.phase in order else -1
        for i, (k, t) in enumerate(self.TASKS):
            y = OY + dy(27 + 12 * i) - HEAD - 2
            self.put_text(t + (" (left out: no connection to the update service)" if k == "updates" and i < now and not self.p.updates else ""),
                          OX + dx(65), y, dx(235))
            if i == now or i < now and (k != "updates" or self.p.updates):
                m = Gtk.Image()
                m.set_from_surface(surface("arrow" if i == now else "check", self.wiz.scale))
                self.slide.put(m, OX + dx(55), y + 2)
        self.bar.set_fraction(max(0, now) / len(order))
        self.slide.show_all()
        self.wiz.header()

    def measure(self):
        if self.wiz.page is not self:
            return False
        if self.p.phase == "copy":
            f = self.p.copied()
            if f is not None:
                self.bar.set_fraction(max(self.bar.get_fraction(), f))
        return True

    def update(self):
        if self.wiz.page is not self:
            return False
        self.status.set_text(self.p.text or "Preparing the installation...")
        if self.p.phase == "done":
            self.wiz.show("finish")
        elif self.p.phase == "error":
            self.wiz.show("failed")
        elif self.p.phase in [k for k, _t in self.TASKS]:
            self.final = True
            self.show_tasks()
        return False


class Failed(Page):
    title, sub = "Setup Was Not Completed", "An error stopped the installation of Windows 2000."
    can_back, next_label = False, "Close"

    def build(self):
        self.icon("setup")
        self.text("Windows 2000 is not completely set up on your computer.  Setup reported this error:", 53, 7, 245)
        self.why = self.text("", 53, 32, 245)
        self.why.set_selectable(True)
        self.text("The disk you selected may already have been changed, and this computer may not start from it.\n\n"
                  "To try again, click Close, restart the computer from the CD or USB flash drive, and then run Windows 2000 Setup "
                  "again.", 53, 80, 245)

    def enter(self):
        self.why.set_text(self.wiz.progress.error[:600])
        self.wiz.back.set_can_focus(False)

    def leave(self):
        self.wiz.finish(0)


class Finish(Page):
    """syssetup.dll 50, on the page with the big picture like the Welcome page."""
    can_back = can_close = False
    next_label = "Finish"
    big = True

    def enter(self):
        self.wiz.next.grab_focus()

    ASK = "/usr/local/lib/paneless/shutdown-dialog.py"

    def leave(self):
        self.wiz.work(self.ask, self.asked, lambda _e: self.asked(0))

    def ask(self):
        """A document may be open on the CD's desktop: let the programs ask for it first (Setup itself is not asked)."""
        env = dict(os.environ, PANELESS_ASK_SKIP=str(os.getpid()))
        return subprocess.run(["python3", self.ASK, "ask", "reboot"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL).returncode

    def asked(self, code):
        if code == 10:                          # Cancel there: back to this page, Finish can be clicked again
            self.wiz.present()
            return
        self.wiz.work(self.wiz.engine.reboot, lambda _r: None, self.other_way)
        GLib.timeout_add_seconds(90, self.other_way)

    def other_way(self, _e=None):
        """Setup is complete and the engine did not restart the computer: ask the system itself."""
        subprocess.Popen(["systemctl", "reboot"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return False


ORDER = [("prepare", Prepare), ("regional", Regional), ("network", Network), ("personalize", Personalize), ("account", Account),
         ("datetime", DateTime), ("disks", Disks), ("confirm", Confirm), ("progress", Progress), ("finish", Finish), ("failed", Failed)]


class Wizard(Gtk.Window):
    def __init__(self):
        super().__init__(title=TITLE, resizable=False)
        self.set_wmclass("paneless-setup-wizard", "paneless-setup-bootstrap")     # "bootstrap": the background keeps itself under it
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)      # no icon in the title bar, as on the CD's pages
        self.set_icon_name("paneless-setup")
        self.scale = self.get_scale_factor()
        self.engine, self.result, self.busy, self.answers, self.cookie = eng.Engine(), STOCK, False, 0, None
        self.progress = None
        real = eng.call

        def counted(*a, **k):
            r = real(*a, **k)
            self.answers += a[1] != "/meta/status"
            return r
        eng.call = counted

        fx = Gtk.Fixed()
        fx.set_size_request(W, H)
        self.add(fx)
        self.frame = Frame(self, bottom=2) if LOOK else None    # 504 x 386, as measured (installer/refs/); the last line of H is empty
        if LOOK:                        # exactly where the Welcome page was: the window manager would leave out the taskbar
            d = Gdk.Display.get_default()
            g = (d.get_primary_monitor() or d.get_monitor(0)).get_geometry()
            self.set_position(Gtk.WindowPosition.NONE)
            self.move(g.x + (g.width - LOOK.WIN_W) // 2, g.y + (g.height - LOOK.WIN_H) // 2)
        self.white = Gtk.EventBox()
        self.white.get_style_context().add_class("paneless-setup-white")
        self.white.set_size_request(W, HEAD)
        hf = Gtk.Fixed()
        self.white.add(hf)
        self.t1, self.t2 = Gtk.Label(xalign=0), Gtk.Label(xalign=0)
        hf.put(self.t1, 22, 10)
        hf.put(self.t2, 44, 25)
        im = Gtk.Image()
        im.set_from_surface(surface("header", self.scale))
        hf.put(im, W - 54, 5)
        fx.put(self.white, 0, 0)
        self.hline = Lines(W - 1 if LOOK else W)
        fx.put(self.hline, 0, HEAD)
        self.stack = Gtk.Fixed()
        fx.put(self.stack, 0, HEAD + 2)
        self.cover = Gtk.DrawingArea()
        self.cover.set_size_request(W, SEP)
        self.cover.connect("draw", self.draw_finish)
        self.cover.set_no_show_all(True)
        fx.put(self.cover, 0, 0)
        fx.put(Lines(W), 0, SEP)
        self.back, self.next = Gtk.Button.new_with_mnemonic("< _Back"), Gtk.Button.new_with_mnemonic("_Next >")
        for b, x, cb in ((self.back, 251, self.on_back), (self.next, 326, self.on_next)):
            b.get_style_context().add_class("paneless-wizard-button")
            b.set_size_request(75, 23)
            b.set_can_default(True)
            b.connect("clicked", cb)
            fx.put(b, x + 1 if LOOK else x, 327)
        self.pages = {n: c(self) for n, c in ORDER}
        self.page = None
        self.connect("delete-event", self.on_close)
        self.connect("key-press-event", self.on_key)
        self.connect("realize", lambda _w: self.functions())
        self.set_mnemonics_visible(True)        # GUI-mode Setup underlines the letters all the time
        self.connect("notify::mnemonics-visible", lambda w, _p: w.get_mnemonics_visible() or w.set_mnemonics_visible(True))
        fx.show_all()

    # -- look
    def functions(self):
        gw = self.get_window()
        if gw:
            f = Gdk.WMFunction.MOVE
            if self.page is None or self.page.can_close:
                f |= Gdk.WMFunction.CLOSE
            gw.set_functions(f)
        if self.frame:                  # greyed while nothing can be stopped; it stays so after an error (setup-backdrop.py does the same)
            self.frame.closable(self.page is None or self.page.can_close and not isinstance(self.page, Failed))

    def header(self):
        self.t1.set_markup("<b>%s</b>" % GLib.markup_escape_text(self.page.title))
        lay = self.t2.create_pango_layout(self.page.sub)         # broken here: a label that wraps would make the band taller
        lay.set_width(390 * Pango.SCALE)
        b = self.page.sub.encode()
        self.t2.set_text("\n".join(b[x.start_index:x.start_index + x.length].decode().strip() for x in lay.get_lines_readonly()))

    def draw_finish(self, w, cr):
        if not hasattr(self, "wel"):
            self.wel = LOOK or load_welcome()
            self.art = self.wel.Art()
        m = self.wel
        m.rect(cr, 0, 0, W, SEP, m.WHITE)
        m.draw_watermark(cr, self.art, 0, 0, w.get_scale_factor())
        m.heading(cr, "Completing the Windows 2000\nSetup Wizard", 173, 28)
        m.text(cr, "You have successfully completed Windows 2000 Setup.\n\nIf there is a CD or a USB flash drive in your computer, "
               "remove it.  Then, to restart your computer, click Finish.", 173, 65, m.font("Tahoma", 11), m.BLACK, width=296)
        return True

    # -- moving
    def show(self, name):
        if self.page:
            self.stack.remove(self.page)
        self.page = self.pages[name]
        eng.log("page " + name)
        self.stack.put(self.page, 0, 0)
        self.page.show_all()
        big = getattr(self.page, "big", False)
        self.cover.set_visible(big)
        self.white.set_visible(not big)
        self.hline.set_visible(not big)
        self.header()
        self.next.set_label(self.page.next_label)
        self.buttons()
        self.functions()
        if self.page.can_next or self.page.can_close:
            self.next.grab_default()
        else:
            self.set_focus(None)                # no ring on a greyed button
            self.set_default(None)
        self.page.enter()
        if self.page.can_next and (self.get_focus() is None or not self.get_focus().is_visible()):
            self.next.grab_focus()

    def buttons(self):
        p = self.page
        if p:
            self.back.set_sensitive(p.can_back and not self.busy)
            self.next.set_sensitive(p.can_next and not self.busy)
            p.set_sensitive(not self.busy or p.can_next is False and p.can_back is False)

    def names(self):
        return [n for n, _c in ORDER]

    def forward(self):
        self.show(self.names()[self.names().index(next(n for n, p in self.pages.items() if p is self.page)) + 1])

    def on_next(self, _b):
        if not self.busy and self.page.can_next:
            self.page.leave()

    def on_back(self, _b):
        if self.busy or not self.page.can_back:
            return
        i = self.names().index(next(n for n, p in self.pages.items() if p is self.page))
        if i == 1:
            self.leave_engine()
            return self.finish(BACK)
        self.show(self.names()[i - 1])

    def on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.on_close()
            return True
        return False

    def on_close(self, *_a):
        if self.engine.confirmed and not isinstance(self.page, Failed):
            return True                 # no way out while the disk is being written
        if self.busy and isinstance(self.page, Confirm):
            return True                 # Install was clicked: it is being decided right now
        if isinstance(self.page, Failed):
            self.finish(0)
        elif self.ask("Windows 2000 is not completely set up on your computer.  If you quit Setup now, you will need to run Setup "
                      "again to set up Windows 2000.\n\nDo you want to quit Setup?") and not self.engine.confirmed:
            self.leave_engine()
            self.finish(QUIT)
        return True

    def leave_engine(self):
        """The next start of Setup, ours or the stock one, finds an engine without our answers."""
        self.forget_password()
        if self.engine.touched and not self.engine.confirmed:
            self.engine.restart_server(wait=False)

    def finish(self, code):
        self.result = code
        if self.progress:
            self.progress.stop()
        self.uninhibit()
        self.destroy()
        Gtk.main_quit()

    # -- work outside the main loop
    def work(self, fn, done, failed=None):
        self.busy = True
        self.buttons()
        self.pointer("wait")

        def finished(ok, r):
            if not self.busy or self.result != STOCK:
                return False
            self.busy = False
            self.pointer(None)
            self.buttons()
            if ok:
                done(r)
            elif failed:
                failed(r)
            elif self.engine.confirmed:
                self.show("progress")   # the word was sent: only the engine knows what became of it
            else:
                self.stock(r)
            return False

        def run():
            try:
                r = (True, fn())
            except Exception as e:
                eng.log("failed: %s: %s" % (type(e).__name__, str(e)[:300]))
                r = (False, "%s: %s" % (type(e).__name__, e))
            GLib.idle_add(finished, *r)
        threading.Thread(target=run, daemon=True).start()

    def pointer(self, name):
        gw = self.get_window()
        if gw:
            gw.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), name) if name else None)

    def stock(self, reason, tell=True):
        """Hand over to the stock installer, with a fresh engine."""
        if self.engine.confirmed:
            return
        eng.log("stock pages: %s" % reason)
        if tell:
            self.box(Gtk.MessageType.WARNING, Gtk.ButtonsType.OK, "Setup cannot continue with these pages.  It will start again with its "
                     "other pages.\n\nNothing has been changed on your disks.").run_and_close()
        self.forget_password()
        self.busy = True
        self.buttons()
        self.pointer("wait")

        def run():
            try:
                if self.engine.touched:
                    self.engine.restart_server()
            except Exception as e:
                eng.log("restart: %s" % e)
            GLib.idle_add(self.finish, STOCK)
        threading.Thread(target=run, daemon=True).start()

    def forget_password(self):
        a = self.pages["account"]
        a.pw.set_text("")
        a.pw2.set_text("")

    # -- boxes
    def box(self, kind, buttons, text):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=kind, buttons=buttons, text=text, title="Windows 2000 Setup")
        if LOOK:
            Frame(d)

        def run_and_close():
            r = d.run()
            d.destroy()
            return r
        d.run_and_close = run_and_close
        return d

    def tell(self, text, focus=None):
        self.box(Gtk.MessageType.WARNING, Gtk.ButtonsType.OK, text).run_and_close()
        if focus:
            focus.grab_focus()

    def ask(self, text):
        d = self.box(Gtk.MessageType.QUESTION, Gtk.ButtonsType.YES_NO, text)
        d.set_default_response(Gtk.ResponseType.NO)
        b = d.get_widget_for_response(Gtk.ResponseType.NO)
        b.grab_focus()
        return d.run_and_close() == Gtk.ResponseType.YES

    def choose(self, title, label, rows, current):
        """A list to choose from: rows = [(key, text)]. Returns the key or None."""
        d = Gtk.Dialog(title=title, transient_for=self, modal=True, resizable=False)
        if LOOK:
            Frame(d)
        ok, cancel = d.add_button("OK", Gtk.ResponseType.OK), d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        for b in (ok, cancel):
            b.set_size_request(75, 23)
        d.set_default_response(Gtk.ResponseType.OK)
        store = Gtk.ListStore(int, str)
        for i, (_k, t) in enumerate(rows):
            store.append((i, t))
        view = Gtk.TreeView(model=store, headers_visible=False, enable_search=False)
        view.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(ypad=0), text=1))
        view.connect("row-activated", lambda *_a: d.response(Gtk.ResponseType.OK))
        typed = ["", 0]

        def typing(_w, e):
            """Typing goes to the first line that begins with these letters, as in a Windows list box."""
            c = chr(Gdk.keyval_to_unicode(e.keyval) or 0)
            if not c.isprintable() or e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK) or c == " " and not typed[0]:
                return False
            typed[0] = (typed[0] if e.time - typed[1] < 1500 else "") + c.lower()
            typed[1] = e.time
            j = next((j for j, (_k, t) in enumerate(rows) if t.lower().startswith(typed[0])), None)
            if j is not None:
                view.set_cursor(j)
                view.scroll_to_cell(j, None, True, 0.4, 0)
            return True
        view.connect("key-press-event", typing)
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.set_size_request(330, 230)
        sw.add(view)
        lab = Gtk.Label(xalign=0)
        lab.set_text_with_mnemonic(label.replace("&", "_"))
        lab.set_mnemonic_widget(view)
        box = d.get_content_area()
        box.set_border_width(8)
        box.set_spacing(5)
        box.pack_start(lab, False, False, 0)
        box.pack_start(sw, True, True, 0)
        box.show_all()
        i = next((i for i, (k, _t) in enumerate(rows) if k == current), 0)
        view.set_cursor(i)
        view.scroll_to_cell(i, None, True, 0.4, 0)
        view.grab_focus()
        r = d.run()
        m, it = view.get_selection().get_selected()
        key = rows[m[it][0]][0] if r == Gtk.ResponseType.OK and it else None
        d.destroy()
        return key

    # -- the screen stays on while the files are copied
    def inhibit(self):
        try:
            self.saver = Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION, Gio.DBusProxyFlags.DO_NOT_LOAD_PROPERTIES, None,
                                                        "org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver",
                                                        "org.freedesktop.ScreenSaver", None)
            self.cookie = self.saver.call_sync("Inhibit", GLib.Variant("(ss)", (TITLE, "Setup is running")), 0, 3000, None).unpack()[0]
        except GLib.Error:
            self.cookie = None

        def awake():
            if self.result != STOCK:
                return False
            try:
                subprocess.run(["xset", "s", "reset"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            except (OSError, subprocess.SubprocessError):
                pass
            return True
        GLib.timeout_add_seconds(50, awake)

    def uninhibit(self):
        if self.cookie is not None:
            try:
                self.saver.call_sync("UnInhibit", GLib.Variant("(u)", (self.cookie,)), 0, 3000, None)
            except GLib.Error:
                pass


def main():
    GLib.set_prgname("paneless-setup-wizard")
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    p = Gtk.CssProvider()
    p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    look16()
    w = Wizard()
    w.show("prepare")
    Gtk.Window.show(w)
    w.present_with_time(Gdk.CURRENT_TIME)
    try:
        gi.require_version("GdkX11", "3.0")
        from gi.repository import GdkX11
        w.present_with_time(GdkX11.x11_get_server_time(w.get_window()))
    except (ImportError, ValueError, TypeError):
        pass
    Gtk.main()
    return w.result


if __name__ == "__main__":
    sys.exit(main())
