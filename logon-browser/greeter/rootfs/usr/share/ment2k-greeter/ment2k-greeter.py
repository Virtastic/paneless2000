#!/usr/bin/python3
"""MENT2K greeter: a LightDM greeter that reproduces the Windows 2000 Professional logon
sequence 1:1 (Welcome to Windows -> Log On to Windows -> Logon Message / Shut Down Windows
-> Please wait...).

Everything is laid out in Win2K logical pixels measured from real Win2K captures, and
GDK's integer window scale doubles it on HiDPI panels (Pixelbook 2400x1600 -> scale 2),
with banner art rendered natively for 1x and 2x.

Runs under LightDM via python3-gi + gir1.2-lightdm-1 (liblightdm-gobject), or standalone
with --mock (no LightDM; password "password" is accepted) for development/screenshots.
Config: /etc/lightdm/ment2k-greeter.conf (see the shipped file for keys).
"""
import argparse
import configparser
import os
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import GLib, Gdk, GdkPixbuf, Gtk, Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

try:
    gi.require_version("GdkX11", "3.0")
    from gi.repository import GdkX11  # noqa: E402
except (ValueError, ImportError):
    GdkX11 = None

DATADIR = os.environ.get("MENT2K_GREETER_DATA", "/usr/share/ment2k-greeter")
CONFIG = "/etc/lightdm/ment2k-greeter.conf"

FACE = (0xd4 / 255, 0xd0 / 255, 0xc8 / 255)
WHITE = (1, 1, 1)
SHADOW = (0x80 / 255,) * 3
DKSHADOW = (0x40 / 255,) * 3
SELECT = (0x0a / 255, 0x24 / 255, 0x6a / 255)
CAPTION_A = (0x0a / 255, 0x24 / 255, 0x6a / 255)
CAPTION_B = (0xa6 / 255, 0xca / 255, 0xf0 / 255)

TXT_LOGON_FAILED = ("The system could not log you on. Make sure your User name and domain are "
                    "correct, then type your password again. Letters in passwords must be typed "
                    "using the correct case. Make sure that Caps Lock is not accidentally on.")
SHUTDOWN_CHOICES = [
    ("shutdown", "Shut down", "Ends your session and shuts down Windows so that you can safely turn off power."),
    ("restart", "Restart", "Ends your session, shuts down Windows, and starts Windows again."),
    ("suspend", "Stand by", "Maintains your session, keeping the computer running on low power with data "
                            "still in memory. The computer wakes up when you touch the mouse or keyboard."),
    ("hibernate", "Hibernate", "Saves your session and turns off the computer. The next time you turn on "
                               "the computer, your session is restored."),
]


def hexrgb(s):
    s = s.strip().lstrip("#")
    return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4))


# ======================================================================= backends
class LightDMBackend:
    """Thin wrapper over liblightdm-gobject."""

    def __init__(self):
        gi.require_version("LightDM", "1")
        from gi.repository import LightDM
        self.L = LightDM
        self.g = LightDM.Greeter()
        self.g.connect("show-prompt", self._on_prompt)
        self.g.connect("show-message", self._on_message)
        self.g.connect("authentication-complete", self._on_complete)
        self.g.connect_to_daemon_sync()
        self._cb = None
        self._password = None
        self._messages = []
        self.new_password = None      # security/expiredpw.py: the Change Password box for a password that must be changed
        self._answers, self._asked = [], False

    def users(self):
        try:
            return [u.get_name() for u in self.L.UserList.get_instance().get_users()]
        except Exception:
            return []

    def hint_user(self):
        return self.g.get_select_user_hint() or ""

    def login(self, user, password, cb):
        self._cb, self._password, self._messages = cb, password, []
        self._answers, self._asked, self._user = [], False, user
        if self.g.get_in_authentication():
            self.g.cancel_authentication()
        self.g.authenticate(user)

    def cancel(self):
        self._cb = None
        if self.g.get_in_authentication():
            self.g.cancel_authentication()

    def _on_prompt(self, g, text, ptype):
        if ptype == self.L.PromptType.SECRET and self._password is not None:
            pw, self._password = self._password, None
            g.respond(pw)
        elif ptype == self.L.PromptType.SECRET and self._answers:
            g.respond(self._answers.pop(0))
        elif ptype == self.L.PromptType.SECRET and self.new_password is not None:
            # the password was right but must be changed: PAM asks for the old one, the new one and the new one again;
            # when it does not accept the new one, for that twice more
            first, self._asked, said, self._messages = not self._asked, True, self._messages, []
            try:
                self.new_password.ask(said, first, self._answer_new, self._give_up, self._user)
            except Exception as e:
                print("ment2k-greeter: change password:", type(e).__name__, e, file=sys.stderr)
                self._give_up([])
        else:            # one-time password and the like: not supported by the Win2K dialog
            self._give_up(self._messages + [text])

    def _answer_new(self, *answers):
        if self.g.get_in_authentication():
            self._answers = list(answers)
            self.g.respond(self._answers.pop(0))
        else:
            self._give_up([])

    def _give_up(self, messages=None):
        """LightDM reports nothing after a cancelled logon: without this the dialog stayed greyed for ever.
        messages None: the user pressed Cancel, no error box."""
        self._answers = []
        cb, self._cb = self._cb, None
        if self.g.get_in_authentication():
            self.g.cancel_authentication()
        if cb:
            cb(False, messages)

    def _on_message(self, g, text, mtype):
        if text:
            self._messages.append(text)

    def _on_complete(self, g):
        cb, self._cb = self._cb, None
        if not cb:
            return
        ok = g.get_is_authenticated()
        if self._asked and self.new_password is not None:
            self._answers = []
            self.new_password.finished(ok, lambda: cb(ok, None))
        else:
            cb(ok, self._messages)

    def _session_for(self, user, preferred):
        if preferred:
            return preferred
        try:
            u = self.L.UserList.get_instance().get_user_by_name(user)
            if u and u.get_session():
                return u.get_session()
        except Exception:
            pass
        hint = self.g.get_default_session_hint()
        if hint:
            return hint
        sessions = self.L.get_sessions()
        return sessions[0].get_key() if sessions else None

    def start_session(self, user, preferred):
        try:
            return self.g.start_session_sync(self._session_for(user, preferred))
        except GLib.Error as e:
            print("ment2k-greeter: start_session failed:", e.message, file=sys.stderr)
            return False

    def can(self, action):
        return {"shutdown": self.L.get_can_shutdown, "restart": self.L.get_can_restart,
                "suspend": self.L.get_can_suspend, "hibernate": self.L.get_can_hibernate}[action]()

    def power(self, action):
        fn = {"shutdown": self.L.shutdown, "restart": self.L.restart,
              "suspend": self.L.suspend, "hibernate": self.L.hibernate}[action]
        try:
            fn()
        except GLib.Error as e:
            print("ment2k-greeter: power action failed:", e.message, file=sys.stderr)


class MockBackend:
    """Stand-in for LightDM: users Admin/user, password 'password'."""

    def users(self):
        return ["Admin", "user"]

    def hint_user(self):
        return ""

    def login(self, user, password, cb):
        GLib.timeout_add(900, lambda: (cb(password == "password", []), False)[1])

    def cancel(self):
        pass

    def start_session(self, user, preferred):
        print(f"[mock] start session for {user!r} ({preferred or 'default'})", flush=True)
        GLib.timeout_add(1500, Gtk.main_quit)
        return True

    def can(self, action):
        return action in ("shutdown", "restart", "suspend")

    def power(self, action):
        print(f"[mock] power: {action}", flush=True)
        Gtk.main_quit()


# ======================================================================= art
class Art:
    def __init__(self, scale, conf):
        self.scale = scale
        self.k = 2 if scale >= 2 else 1
        pixel = conf.get("banner", "native") == "pixel"
        self.cache = {}
        self.banner = self._surface("banner", pixel)
        self.banner_small = self._surface("banner-small", pixel)
        self.stripe = self._surface("stripe", pixel)
        self.close = self._surface("close", True)
        self.arrow = self._surface("arrow", True)

    def _load(self, path):
        return GdkPixbuf.Pixbuf.new_from_file(path) if os.path.exists(path) else None

    def _surface(self, name, pixel):
        """1x: authentic capture (falls back to the vector render). 2x: native render
        (or nearest-neighbour doubled 1x when banner=pixel)."""
        pb, k = None, 1
        if self.k == 2 and not pixel:
            pb, k = self._load(f"{DATADIR}/{name}-2x.png"), 2
        if pb is None:
            pb = self._load(f"{DATADIR}/{name}-1x.png") or self._load(f"{DATADIR}/{name}-render-1x.png")
            k = 1
            if pb is not None and self.k == 2:
                pb, k = pb.scale_simple(pb.get_width() * 2, pb.get_height() * 2, GdkPixbuf.InterpType.NEAREST), 2
        if pb is None:
            return None
        return Gdk.cairo_surface_create_from_pixbuf(pb, k, None)

    def icon(self, names, size):
        theme = Gtk.IconTheme.get_default()
        for n in names:
            try:
                pb = theme.load_icon_for_scale(n, size, self.scale, Gtk.IconLookupFlags.FORCE_SIZE)
                if pb:
                    return Gdk.cairo_surface_create_from_pixbuf(pb, self.scale, None)
            except GLib.Error:
                continue
        return None


# ======================================================================= widgets
def baseline_of(widget, text=None):
    lay = widget.create_pango_layout(text or "Hg")
    return lay.get_baseline() / Pango.SCALE


class Dialog(Gtk.Fixed):
    """A Win2K dialog window (frame, gradient caption, optional banner) drawn in-place.
    Children are positioned at measured Win2K coordinates."""

    def __init__(self, app, title, w, h, banner=None, closable=False):
        super().__init__()
        self.app, self.title, self.w, self.h, self.banner_kind = app, title, w, h, banner
        self.set_size_request(w, h)
        self.set_has_window(False)
        self.connect("draw", self._draw)
        self.focus_order = []
        self.default_button = None
        self.cancel_cb = None
        self.icons = []          # (surface, x, y)
        self.stripe_offset = 0.0
        if closable:
            b = Gtk.Button()
            b.get_style_context().add_class("caption")
            b.set_can_focus(False)
            b.set_size_request(16, 14)
            da = Gtk.DrawingArea()
            da.connect("draw", self._draw_close)
            b.add(da)
            b.connect("clicked", lambda *_: self.cancel())
            self.put(b, w - 21, 5)

    def set_height(self, h):
        self.h = h
        self.set_size_request(self.w, h)
        self.queue_draw()

    # ---- building helpers
    def label(self, text, x, baseline, wrap=None, mnemonic_for=None, selectable=False):
        lab = Gtk.Label()
        if mnemonic_for is not None:
            lab.set_text_with_mnemonic(text)
            lab.set_mnemonic_widget(mnemonic_for)
        else:
            lab.set_text(text)
        lab.set_xalign(0)
        if wrap:
            lab.set_line_wrap(True)
            lab.set_line_wrap_mode(Pango.WrapMode.WORD)
            lab.set_size_request(wrap, -1)
            lab.set_max_width_chars(1)
        self.put(lab, x, round(baseline - baseline_of(lab)))
        lab.baseline = baseline
        return lab

    def button(self, text, x, y, cb, w=75, h=23, default=False):
        b = Gtk.Button()
        lab = Gtk.Label()
        lab.set_text_with_mnemonic(text)
        lab.set_mnemonic_widget(b)
        lab.set_valign(Gtk.Align.START)
        lab.set_halign(Gtk.Align.CENTER)
        # caption baseline sits 15 px below the button top in every Win2K dialog
        lab.set_margin_top(max(0, round(15 - 1 - baseline_of(lab))))
        b.add(lab)
        b.set_size_request(w, h)
        b.set_can_default(True)
        if cb:
            b.connect("clicked", lambda *_: cb())
        b.connect("focus-in-event", self._button_focus)
        b.connect("focus-out-event", self._button_unfocus)
        self.put(b, x, y)
        if default:
            self.default_button = b
            b.get_style_context().add_class("w2k-default")
        self.focus_order.append(b)
        return b

    def entry(self, x, y, w=241, h=20, password=False):
        e = Gtk.Entry()
        e.set_size_request(w, h)
        e.set_has_frame(True)
        e.set_activates_default(True)
        if password:
            e.set_visibility(False)
            e.set_invisible_char("*")
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        self.put(e, x, y)
        self.focus_order.append(e)
        e.connect("focus-in-event", lambda *_: self._restore_default())
        return e

    def icon(self, surface, x, y):
        if surface:
            self.icons.append((surface, x, y))

    def _button_focus(self, b, *_):
        for w in self.focus_order:
            if isinstance(w, Gtk.Button):
                w.get_style_context().remove_class("w2k-default")
        b.get_style_context().add_class("w2k-default")

    def _button_unfocus(self, b, *_):
        GLib.idle_add(self._restore_default_if_unfocused)

    def _restore_default_if_unfocused(self):
        top = self.get_toplevel()
        f = top.get_focus() if isinstance(top, Gtk.Window) else None
        if not isinstance(f, Gtk.Button) or f not in self.focus_order:
            self._restore_default()
        return False

    def _restore_default(self):
        for w in self.focus_order:
            if isinstance(w, Gtk.Button):
                w.get_style_context().remove_class("w2k-default")
        if self.default_button is not None:
            self.default_button.get_style_context().add_class("w2k-default")

    def cancel(self):
        if self.cancel_cb:
            self.cancel_cb()

    # ---- painting
    def _draw_close(self, da, cr):
        a = da.get_allocation()
        s = self.app.art.close
        if s:
            cr.set_source_surface(s, (a.width - 8) // 2 - 1 + 0, (a.height - 7) // 2)
            cr.paint()
        return False

    def _draw(self, _w, cr):
        w, h = self.w, self.h
        R = lambda x, y, ww, hh, c: (cr.set_source_rgb(*c), cr.rectangle(x, y, ww, hh), cr.fill())
        R(0, 0, w, h, FACE)
        R(1, 1, w - 3, 1, WHITE)
        R(1, 1, 1, h - 3, WHITE)
        R(w - 2, 1, 1, h - 2, SHADOW)
        R(1, h - 2, w - 2, 1, SHADOW)
        R(w - 1, 0, 1, h, DKSHADOW)
        R(0, h - 1, w, 1, DKSHADOW)
        # caption
        g = cairo.LinearGradient(3, 0, w - 3, 0)
        g.add_color_stop_rgb(0, *CAPTION_A)
        g.add_color_stop_rgb(1, *CAPTION_B)
        cr.set_source(g)
        cr.rectangle(3, 3, w - 6, 18)
        cr.fill()
        lay = self.create_pango_layout(self.title)
        fd = Pango.FontDescription.from_string("Tahoma Bold")
        fd.set_absolute_size(11 * Pango.SCALE)
        lay.set_font_description(fd)
        cr.set_source_rgb(1, 1, 1)
        cr.move_to(5, 16 - lay.get_baseline() / Pango.SCALE)
        if self.app.scale >= 2 and self.app.fake_bold:
            # Wine's tahomabd.ttf outlines are barely bold above ~12 px; embolden by stroking
            PangoCairo.layout_path(cr, lay)
            cr.fill_preserve()
            cr.set_line_width(0.55)
            cr.stroke()
        else:
            PangoCairo.show_layout(cr, lay)
        # banner + stripe
        art = self.app.art
        if self.banner_kind:
            surf = art.banner if self.banner_kind == "big" else art.banner_small
            bh = 88 if self.banner_kind == "big" else 72
            if surf:
                cr.set_source_surface(surf, 3, 22)
                cr.paint()
            else:
                R(3, 22, w - 6, bh, (252 / 255, 252 / 255, 250 / 255))
            if art.stripe:
                cr.save()
                cr.rectangle(3, 22 + bh, w - 6, 5)
                cr.clip()
                off = self.stripe_offset % (w - 6)
                for dx in (-off, -off + (w - 6)):
                    cr.set_source_surface(art.stripe, 3 + dx, 22 + bh)
                    cr.paint()
                cr.restore()
        for surf, x, y in self.icons:
            cr.set_source_surface(surf, x, y)
            cr.paint()
        return False


class W2KCombo(Gtk.DrawingArea):
    """Win2K drop-down list (CBS_DROPDOWNLIST): sunken field, highlighted when focused,
    scroll-bar style arrow button. The list pops up inside the desk (no popup window needed)."""

    def __init__(self, app, items, w=260, h=21):
        super().__init__()
        self.app, self.items, self.sel = app, items, 0
        self.w, self.h = w, h
        self.set_size_request(w, h)
        self.set_can_focus(True)
        self.get_style_context().add_class("w2k-combo")
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self._draw)
        self.connect("button-press-event", lambda *_: (self.grab_focus(), self.toggle_popup()))
        self.connect("key-press-event", self._key)
        self.connect("focus-in-event", lambda *_: self.queue_draw())
        self.connect("focus-out-event", lambda *_: self.queue_draw())
        self.on_changed = None
        self.popup = None

    def set_active(self, i):
        self.sel = max(0, min(len(self.items) - 1, i))
        self.queue_draw()
        if self.on_changed:
            self.on_changed(self.sel)

    def _key(self, _w, ev):
        k = ev.keyval
        alt = ev.state & Gdk.ModifierType.MOD1_MASK
        if self.popup is not None:
            if k in (Gdk.KEY_Up, Gdk.KEY_Down):
                self.popup.move(-1 if k == Gdk.KEY_Up else 1)
                return True
            if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space) or (alt and k in (Gdk.KEY_Up, Gdk.KEY_Down)) or k == Gdk.KEY_F4:
                self.set_active(self.popup.hot)
                self.close_popup()
                return True
            if k == Gdk.KEY_Escape:
                self.close_popup()
                return True
            return True
        if k == Gdk.KEY_F4 or (alt and k in (Gdk.KEY_Up, Gdk.KEY_Down)):
            self.toggle_popup()
            return True
        if k in (Gdk.KEY_Up, Gdk.KEY_Left):
            self.set_active(self.sel - 1)
            return True
        if k in (Gdk.KEY_Down, Gdk.KEY_Right):
            self.set_active(self.sel + 1)
            return True
        if k == Gdk.KEY_Home:
            self.set_active(0)
            return True
        if k == Gdk.KEY_End:
            self.set_active(len(self.items) - 1)
            return True
        ch = Gdk.keyval_to_unicode(k)
        if ch:
            c = chr(ch).lower()
            n = len(self.items)
            for j in range(1, n + 1):
                i = (self.sel + j) % n
                if self.items[i].lower().startswith(c):
                    self.set_active(i)
                    return True
        return False

    def toggle_popup(self):
        if self.popup is not None:
            self.close_popup()
        else:
            self.popup = W2KList(self)
            self.app.show_popup(self.popup, self)
        return True

    def close_popup(self):
        if self.popup is not None:
            self.app.hide_popup(self.popup)
            self.popup = None
            self.grab_focus()

    def _draw(self, _w, cr):
        w, h = self.w, self.h
        R = lambda x, y, ww, hh, c: (cr.set_source_rgb(*c), cr.rectangle(x, y, ww, hh), cr.fill())
        R(0, 0, w, h, WHITE)
        R(0, 0, w - 1, 1, SHADOW)
        R(0, 0, 1, h - 1, SHADOW)
        R(1, 1, w - 3, 1, DKSHADOW)
        R(1, 1, 1, h - 3, DKSHADOW)
        R(1, h - 2, w - 2, 1, FACE)
        R(w - 2, 1, 1, h - 2, FACE)
        # arrow button 16x17 at (w-18, 2)
        bx, by, bw, bh = w - 18, 2, 16, h - 4
        pressed = self.popup is not None
        R(bx, by, bw, bh, FACE)
        if pressed:
            R(bx, by, bw, 1, SHADOW)
            R(bx, by, 1, bh, SHADOW)
            R(bx, by + bh - 1, bw, 1, SHADOW)
            R(bx + bw - 1, by, 1, bh, SHADOW)
        else:
            R(bx + 1, by + 1, bw - 2, 1, WHITE)
            R(bx + 1, by + 1, 1, bh - 2, WHITE)
            R(bx, by + bh - 1, bw, 1, DKSHADOW)
            R(bx + bw - 1, by, 1, bh, DKSHADOW)
            R(bx + 1, by + bh - 2, bw - 2, 1, SHADOW)
            R(bx + bw - 2, by + 1, 1, bh - 2, SHADOW)
        if self.app.art.arrow:
            p = 1 if pressed else 0
            cr.set_source_surface(self.app.art.arrow, bx + (bw - 7) // 2 + p, by + (bh - 4) // 2 + p)
            cr.paint()
        # text field
        focused = self.has_focus() and self.popup is None
        if focused:
            R(3, 3, w - 22, h - 6, SELECT)
        lay = self.create_pango_layout(self.items[self.sel])
        cr.set_source_rgb(*(WHITE if focused else (0, 0, 0)))
        cr.move_to(5, 15 - lay.get_baseline() / Pango.SCALE)
        PangoCairo.show_layout(cr, lay)
        return False


class W2KList(Gtk.DrawingArea):
    ITEM_H = 13

    def __init__(self, combo):
        super().__init__()
        self.combo = combo
        self.hot = combo.sel
        self.w = combo.w
        self.h = self.ITEM_H * len(combo.items) + 2
        self.set_size_request(self.w, self.h)
        self.get_style_context().add_class("w2k-list")
        self.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", self._draw)
        self.connect("motion-notify-event", self._motion)
        self.connect("button-release-event", self._release)

    def move(self, d):
        self.hot = max(0, min(len(self.combo.items) - 1, self.hot + d))
        self.queue_draw()

    def _index(self, y):
        return max(0, min(len(self.combo.items) - 1, int((y - 1) // self.ITEM_H)))

    def _motion(self, _w, ev):
        i = self._index(ev.y)
        if i != self.hot:
            self.hot = i
            self.queue_draw()
        return True

    def _release(self, _w, ev):
        self.combo.set_active(self._index(ev.y))
        self.combo.close_popup()
        return True

    def _draw(self, _w, cr):
        cr.set_source_rgb(0, 0, 0)
        cr.rectangle(0, 0, self.w, self.h)
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(1, 1, self.w - 2, self.h - 2)
        cr.fill()
        for i, t in enumerate(self.combo.items):
            y = 1 + i * self.ITEM_H
            if i == self.hot:
                cr.set_source_rgb(*SELECT)
                cr.rectangle(1, y, self.w - 2, self.ITEM_H)
                cr.fill()
            lay = self.create_pango_layout(t)
            cr.set_source_rgb(*(WHITE if i == self.hot else (0, 0, 0)))
            cr.move_to(3, y + 11 - lay.get_baseline() / Pango.SCALE)
            PangoCairo.show_layout(cr, lay)
        return False


# ======================================================================= application
class Greeter:
    def __init__(self, backend, conf, scale, start_screen=None, cover=False):
        self.backend, self.conf, self.scale = backend, conf, scale
        self.art = Art(scale, conf)
        self.fake_bold = conf.getboolean("fake-bold-at-2x", True)
        self.bg = hexrgb(conf.get("background", "#3a6ea5"))
        self.session = conf.get("session", "").strip() or None
        self.state_file = os.path.join(GLib.get_user_cache_dir(), "ment2k-greeter", "state")
        self.stack = []          # dialogs, top = active
        self.shields = {}
        self.anim_id = None

        self.win = Gtk.Window(type=Gtk.WindowType.POPUP if cover else Gtk.WindowType.TOPLEVEL)   # cover: see logon-cover
        self.win.set_title("Log On to Windows")
        self.win.set_decorated(False)
        scr = self.win.get_screen()
        self.W, self.H = self._screen_logical_size(scr)
        self.win.set_default_size(self.W, self.H)
        self.win.move(0, 0)
        self.win.connect("key-press-event", self._key)
        self.win.connect("delete-event", lambda *_: True)
        self.desk = Gtk.Fixed()
        self.desk.get_style_context().add_class("desk")
        self.desk.connect("draw", self._draw_desk)
        self.win.add(self.desk)
        # dialogs are centred on the primary monitor
        mon = self._primary_geometry()
        self.mx, self.my, self.mw, self.mh = mon.x, mon.y, mon.width, mon.height

        self.build_logon()
        self.win.show_all()
        self.win.realize()
        try:
            self.win.get_window().set_cursor(Gdk.Cursor.new_from_name(self.win.get_display(), "default"))
        except Exception:
            pass
        if not cover:
            self.win.present()

        screen = start_screen or ("welcome" if conf.getboolean("require-ctrl-alt-del", False) else "logon")
        if screen == "welcome":
            self.show_welcome()
        else:
            self.show_dialog(self.logon, *self._logon_pos())
            if screen == "collapsed":
                self.toggle_options()
            elif screen == "error":
                self.password.set_text("secret")
                self.on_login_result(False, [])
            elif screen == "shutdown":
                self.show_shutdown()
            elif screen == "wait":
                self.hide_dialog(self.logon)
                self.show_wait()
            elif screen == "list":
                self.show_shutdown()
                GLib.idle_add(lambda: (self.sd_combo.grab_focus(), self.sd_combo.toggle_popup(), False)[2])

    # ---------------------------------------------------------------- geometry
    def _screen_logical_size(self, scr):
        disp = scr.get_display()
        x0 = y0 = 0
        x1 = y1 = 0
        for i in range(disp.get_n_monitors()):
            g = disp.get_monitor(i).get_geometry()
            x1, y1 = max(x1, g.x + g.width), max(y1, g.y + g.height)
        return (x1 - x0 or 640), (y1 - y0 or 480)

    def _primary_geometry(self):
        disp = self.win.get_display()
        m = disp.get_primary_monitor() or disp.get_monitor(0)
        return m.get_geometry()

    def _place(self, dlg, x=None, y=None):
        if x is None:
            x = self.mx + (self.mw - dlg.w) // 2
        if y is None:
            y = self.my + (self.mh - dlg.h) // 2
        return max(0, x), max(0, y)

    def _draw_desk(self, _w, cr):
        cr.set_source_rgb(*self.bg)
        cr.paint()
        return False

    # ---------------------------------------------------------------- dialog stack
    def show_dialog(self, dlg, x=None, y=None, modal=True):
        if self.stack and modal:
            sh = Gtk.EventBox()
            sh.set_visible_window(False)
            sh.set_above_child(True)
            sh.set_size_request(self.W, self.H)
            self.desk.put(sh, 0, 0)
            sh.show()
            self.shields[dlg] = sh
        if dlg.get_parent() is None:
            self.desk.put(dlg, *self._place(dlg, x, y))
        dlg.show_all()
        self.stack.append(dlg)
        self._activate(dlg)

    def hide_dialog(self, dlg):
        if dlg in self.stack:
            self.stack.remove(dlg)
        if dlg.get_parent() is not None:
            self.desk.remove(dlg)
        sh = self.shields.pop(dlg, None)
        if sh is not None:
            self.desk.remove(sh)
        if self.stack:
            self._activate(self.stack[-1], refocus=True)

    def _activate(self, dlg, refocus=True):
        if dlg.default_button is not None:
            self.win.set_default(dlg.default_button)
        else:
            self.win.set_default(None)
        if refocus:
            target = getattr(dlg, "initial_focus", None) or (dlg.focus_order[0] if dlg.focus_order else None)
            if target is not None:
                target.grab_focus()

    def show_popup(self, popup, combo):
        dlg = combo.get_parent()
        a = combo.get_allocation()
        self.desk.put(popup, a.x, a.y + a.height)
        popup.show()

    def hide_popup(self, popup):
        if popup.get_parent() is not None:
            self.desk.remove(popup)

    def _key(self, _w, ev):
        if not self.stack:
            return False
        dlg = self.stack[-1]
        k = ev.keyval
        st = ev.state & Gtk.accelerator_get_default_mod_mask()
        if getattr(dlg, "is_welcome", False):
            ctrl_alt = (st & Gdk.ModifierType.CONTROL_MASK) and (st & Gdk.ModifierType.MOD1_MASK)
            if ctrl_alt and k in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete, Gdk.KEY_BackSpace):
                self.hide_dialog(dlg)
                self.show_dialog(self.logon, *self._logon_pos())
                return True
        focus = self.win.get_focus()
        if isinstance(focus, W2KCombo) and focus.popup is not None:
            return focus._key(focus, ev)
        if k in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            order = [w for w in dlg.focus_order if w.get_visible() and w.get_sensitive() and w.get_mapped()]
            if order:
                back = k == Gdk.KEY_ISO_Left_Tab or (st & Gdk.ModifierType.SHIFT_MASK)
                i = order.index(focus) if focus in order else -1
                i = (i + (-1 if back else 1)) % len(order)
                order[i].grab_focus()
                if isinstance(order[i], Gtk.Entry):
                    order[i].select_region(0, -1)
            return True
        if k == Gdk.KEY_Escape:
            dlg.cancel()
            return True
        if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not isinstance(focus, Gtk.Entry):
            if isinstance(focus, Gtk.Button) and focus in dlg.focus_order:
                focus.clicked()
            elif dlg.default_button is not None and dlg.default_button.get_sensitive():
                dlg.default_button.clicked()
            return True
        # keep keyboard focus inside the active dialog (mnemonics of covered dialogs are ignored)
        if focus is not None and not focus.is_ancestor(dlg) and focus is not dlg:
            self._activate(dlg)
        if st & Gdk.ModifierType.MOD1_MASK and len(self.stack) > 1:
            return self._mnemonic_in(dlg, k)
        return False

    def _mnemonic_in(self, dlg, k):
        ch = chr(Gdk.keyval_to_unicode(k) or 0).lower()
        if not ch.strip():
            return True
        for w in dlg.get_children():
            lab = w.get_child() if isinstance(w, Gtk.Button) else w
            if isinstance(lab, Gtk.Label) and lab.get_mnemonic_keyval() and \
                    chr(Gdk.keyval_to_unicode(lab.get_mnemonic_keyval())).lower() == ch:
                lab.mnemonic_activate(False)
                return True
        return True

    # ---------------------------------------------------------------- stripe animation
    def animate(self, dlg, on):
        if self.anim_id:
            GLib.source_remove(self.anim_id)
            self.anim_id = None
        if on:
            def tick():
                dlg.stripe_offset += 6
                dlg.queue_draw_area(0, 100, dlg.w, 30)
                return True
            self.anim_id = GLib.timeout_add(40, tick)
        else:
            dlg.stripe_offset = 0
            dlg.queue_draw()

    # ---------------------------------------------------------------- Log On to Windows
    def _logon_pos(self):
        # Win2K puts the logon dialog at y = H/3 - 86 (74 @480, 114 @600), not centred
        return self.mx + (self.mw - 417) // 2, self.my + max(0, self.mh // 3 - 86)

    def build_logon(self):
        d = Dialog(self, "Log On to Windows", 417, 256, banner="big")
        self.logon = d
        self.username = Gtk.Entry()
        self.password = Gtk.Entry()
        d.label("_User name:", 12, 144, mnemonic_for=self.username)
        d.label("_Password:", 12, 172, mnemonic_for=self.password)
        for e, y in ((self.username, 130), (self.password, 157)):
            e.set_size_request(243, 20)
            e.set_activates_default(True)
            d.put(e, 87, y)
            d.focus_order.append(e)
            e.connect("focus-in-event", lambda *_: d._restore_default())
        self.password.set_visibility(False)
        self.password.set_invisible_char("*")
        self.password.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        self.dialup = Gtk.CheckButton()
        lab = Gtk.Label()
        lab.set_text_with_mnemonic("_Log on using dial-up connection")
        lab.set_mnemonic_widget(self.dialup)
        lab.set_margin_top(2)          # caption baseline 199 with the 13x13 box at y=188
        self.dialup.add(lab)
        self.dialup.set_sensitive(self.conf.getboolean("dialup-enabled", True))
        d.put(self.dialup, 87, 187)
        d.focus_order.append(self.dialup)
        self._dialup_label = lab
        self.btn_ok = d.button("OK", 86, 219, self.on_ok, default=True)
        self.btn_cancel = d.button("Cancel", 167, 219, self.on_logon_cancel)
        self.btn_cancel.set_sensitive(False)
        self.btn_shutdown = d.button("_Shutdown...", 248, 219, self.show_shutdown)
        self.btn_options = d.button("_Options <<", 329, 219, self.toggle_options)
        if not self.conf.getboolean("show-shutdown", True):
            self.btn_shutdown.set_sensitive(False)
        self.expanded = True
        d.cancel_cb = None
        # last / hinted user
        user = self.backend.hint_user() or self._load_last_user()
        if not user:
            users = self.backend.users()
            user = users[0] if len(users) == 1 or self.conf.getboolean("mock", False) else ""
        self.username.set_text(user)
        d.initial_focus = self.password if user else self.username

    def toggle_options(self):
        d = self.logon
        self.expanded = not self.expanded
        lab = self.btn_options.get_child()
        lab.set_text_with_mnemonic("_Options <<" if self.expanded else "_Options >>")
        self.dialup.set_visible(self.expanded)
        y = 219 if self.expanded else 191
        for b, x in ((self.btn_ok, 86), (self.btn_cancel, 167), (self.btn_shutdown, 248), (self.btn_options, 329)):
            d.move(b, x, y)
        d.set_height(256 if self.expanded else 228)

    def _load_last_user(self):
        if not self.conf.getboolean("remember-last-user", True):
            return ""
        try:
            with open(self.state_file) as f:
                for line in f:
                    if line.startswith("last-user="):
                        return line.split("=", 1)[1].strip()
        except OSError:
            pass
        return ""

    def _save_last_user(self, user):
        if not self.conf.getboolean("remember-last-user", True):
            return
        try:
            os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
            with open(self.state_file, "w") as f:
                f.write(f"last-user={user}\n")
        except OSError:
            pass

    def _set_logon_busy(self, busy):
        for w in (self.username, self.password, self.dialup, self.btn_ok, self.btn_shutdown, self.btn_options):
            w.set_sensitive(not busy)
        self.btn_cancel.set_sensitive(False)
        self.animate(self.logon, busy)

    def on_ok(self):
        user = self.username.get_text().strip()
        if not user:
            self.username.grab_focus()
            return
        self._set_logon_busy(True)
        self.backend.login(user, self.password.get_text(), self.on_login_result)

    def on_logon_cancel(self):
        self.backend.cancel()
        self._set_logon_busy(False)

    def on_login_result(self, ok, messages):
        self._set_logon_busy(False)
        user = self.username.get_text().strip()
        if ok:
            self._save_last_user(user)
            self.hide_dialog(self.logon)
            self.show_wait()
            GLib.timeout_add(350, self._start_session, user)
            return
        if messages is None:           # already told, or cancelled by the user
            self.password.set_text("")
            self.win.present()
            self.password.grab_focus()
            return
        text = TXT_LOGON_FAILED
        extra = [m for m in messages if m and "password" not in m.lower()[:9]]
        if extra:
            text = "\n\n".join(extra)

        def after():
            self.password.set_text("")
            self.password.grab_focus()
        self.message_box("Logon Message", text, "info", after)

    def _start_session(self, user):
        if not self.backend.start_session(user, self.session):
            self.hide_dialog(self.wait)
            self.show_dialog(self.logon, *self._logon_pos())
            self.message_box("Logon Message", "Windows could not start your session. Contact your "
                             "system administrator.", "error", None)
        return False

    # ---------------------------------------------------------------- Logon Message
    def message_box(self, title, text, kind, on_close):
        # Win2K MessageBox: icon at (11,11) of the client area, text at x=59 (client),
        # OK button 75x23 centred, 12 px margins.
        probe = Gtk.Label(label=text)
        probe.set_line_wrap(True)
        probe.set_line_wrap_mode(Pango.WrapMode.WORD)
        wrap = 330
        probe.set_size_request(wrap, -1)
        probe.set_max_width_chars(1)
        _, nat_h = probe.get_preferred_height_for_width(wrap)
        lay = probe.get_layout()
        lay.set_width(wrap * Pango.SCALE)
        ink, logical = lay.get_pixel_extents()
        text_w = logical.width
        text_h = max(nat_h, logical.height)
        cw = 3 + 59 + text_w + 18
        cw = max(cw, 75 + 24 + 6)
        client_top = 21
        text_top = client_top + 11 + (8 if text_h < 32 else 0)
        btn_y = client_top + max(11 + 32, text_top - client_top + text_h) + 13
        h = btn_y + 23 + 12 + 3
        d = Dialog(self, title, cw, h, banner=None, closable=True)
        icon = self.art.icon({"info": ["dialog-information", "gtk-dialog-info"],
                              "error": ["dialog-error", "gtk-dialog-error"]}.get(kind, ["dialog-information"]), 32)
        d.icon(icon, 3 + 11, client_top + 11)
        lab = Gtk.Label(label=text)
        lab.set_line_wrap(True)
        lab.set_line_wrap_mode(Pango.WrapMode.WORD)
        lab.set_size_request(wrap, -1)
        lab.set_max_width_chars(1)
        lab.set_xalign(0)
        d.put(lab, 3 + 59, text_top)

        def close():
            self.hide_dialog(d)
            if on_close:
                on_close()
        b = d.button("OK", (cw - 75) // 2, btn_y, close, default=True)
        d.initial_focus = b
        d.cancel_cb = close
        self.show_dialog(d)
        return d

    # ---------------------------------------------------------------- Shut Down Windows
    def show_shutdown(self):
        choices = [c for c in SHUTDOWN_CHOICES if self.backend.can(c[0])] or SHUTDOWN_CHOICES[:2]
        d = Dialog(self, "Shut Down Windows", 417, 269, banner="small", closable=True)
        d.icon(self.art.icon(["system-shutdown", "computer", "gnome-computer"], 32), 21, 109)
        combo = W2KCombo(self, [c[1] for c in choices])
        self.sd_combo = combo
        d.label("_What do you want the computer to do?", 69, 121, mnemonic_for=combo)
        d.put(combo, 69, 132)
        d.focus_order.append(combo)
        desc = d.label(choices[0][2], 69, 175, wrap=262)
        combo.on_changed = lambda i: desc.set_text(choices[i][2])

        def ok():
            action = choices[combo.sel][0]
            self.hide_dialog(d)
            self.backend.power(action)

        def cancel():
            combo.close_popup()
            self.hide_dialog(d)
        d.button("OK", 167, 232, ok, default=True)
        d.button("Cancel", 248, 232, cancel)
        d.button("_Help", 329, 232, None)
        d.cancel_cb = cancel
        d.initial_focus = combo
        self.show_dialog(d)

    # ---------------------------------------------------------------- Welcome to Windows
    def show_welcome(self):
        d = Dialog(self, "Welcome to Windows", 417, 256, banner="big")
        d.is_welcome = True
        d.icon(self.art.icon(["input-keyboard", "keyboard", "preferences-desktop-keyboard"], 32), 21, 128)
        d.label("Press Ctrl-Alt-Delete to begin.", 69, 140)
        d.label("Requiring users to press Ctrl-Alt-Delete before logging on helps keep your "
                "computer secure.", 69, 166, wrap=330)
        d.label("For more information, click Help.", 69, 205)
        d.button("_Help", 328, 219, None, default=True)
        self.show_dialog(d, *self._place(d, None, self.my + max(0, self.mh // 3 - 86)))

    # ---------------------------------------------------------------- Please wait...
    def show_wait(self):
        d = Dialog(self, "Please wait...", 417, 144, banner="small")
        d.label("Loading your personal settings...", 14, 124)
        self.wait = d
        self.show_dialog(d, None, self.my + round(self.mh * 152 / 600))
        self.animate(d, True)


# ======================================================================= setup
def load_conf(path):
    cp = configparser.ConfigParser(interpolation=None)
    cp.read_dict({"greeter": {}})
    cp.read(path)
    return cp["greeter"]


def choose_scale(conf):
    want = conf.get("scale", "auto").strip()
    if want.isdigit() and int(want) > 0:
        return int(want)
    disp = Gdk.Display.get_default()
    m = disp.get_primary_monitor() or disp.get_monitor(0)
    g = m.get_geometry()
    sf = m.get_scale_factor()
    w, h = g.width * sf, g.height * sf
    mm = m.get_height_mm()
    dpi = (h / (mm / 25.4)) if mm and mm > 0 else 96
    return 2 if (h >= 1440 or dpi >= 168) else 1


def apply_settings(conf, scale):
    disp = Gdk.Display.get_default()
    if GdkX11 is not None and isinstance(disp, GdkX11.X11Display):
        GdkX11.X11Display.set_window_scale(disp, scale)
    s = Gtk.Settings.get_default()
    # Win2K had no font smoothing: crisp mono Tahoma at 1x. At 2x mono rendering of the
    # (Wine) Tahoma outlines looks uneven, so 'auto' turns on greyscale smoothing there.
    aa_opt = conf.get("antialias", "auto").strip().lower()
    aa = (scale >= 2) if aa_opt == "auto" else aa_opt in ("1", "true", "yes", "on")
    s.set_property("gtk-xft-antialias", 1 if aa else 0)
    s.set_property("gtk-xft-hinting", 1)
    s.set_property("gtk-xft-hintstyle", "hintfull")
    s.set_property("gtk-xft-rgba", "none")
    s.set_property("gtk-xft-dpi", 96 * 1024)
    s.set_property("gtk-font-name", "Tahoma 8")
    s.set_property("gtk-enable-animations", False)
    s.set_property("gtk-cursor-blink-time", 1060)     # Win2K caret: 530 ms on / 530 ms off
    if os.environ.get("MENT2K_NOBLINK"):          # deterministic screenshots
        s.set_property("gtk-cursor-blink", False)
    s.set_property("gtk-auto-mnemonics", True)        # underlines appear when Alt is held (Win2K)
    theme = conf.get("theme-name", "MENT2K")
    if theme:
        s.set_property("gtk-theme-name", theme)
    icons = conf.get("icon-theme-name", "Idk2k")
    if icons:
        s.set_property("gtk-icon-theme-name", icons)
    cur = conf.get("cursor-theme-name", "Chicago95_Standard_Cursors")
    if cur:
        s.set_property("gtk-cursor-theme-name", cur)
    s.set_property("gtk-cursor-theme-size", int(conf.get("cursor-size", "24")) * int(scale))    # device pixels: GTK does not double it
    css = Gtk.CssProvider()
    css.load_from_path(os.path.join(DATADIR, "ment2k-greeter.css"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)


def main():
    ap = argparse.ArgumentParser(description="MENT2K Windows 2000 LightDM greeter")
    ap.add_argument("--mock", action="store_true", help="run without LightDM (password: password)")
    ap.add_argument("--screen", choices=["welcome", "logon", "collapsed", "error", "shutdown", "list", "wait"])
    ap.add_argument("--scale", type=int)
    ap.add_argument("--config", default=CONFIG)
    args = ap.parse_args()
    conf = load_conf(args.config)
    if args.mock:
        conf["mock"] = "true"
    scale = args.scale or choose_scale(conf)
    apply_settings(conf, scale)
    backend = MockBackend() if args.mock else LightDMBackend()
    Greeter(backend, conf, scale, args.screen)
    Gtk.main()


if __name__ == "__main__":
    main()
