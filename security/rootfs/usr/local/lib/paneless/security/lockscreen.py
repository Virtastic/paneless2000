#!/usr/bin/python3
"""Windows 2000 "Computer Locked" / "Unlock Computer" screens for PANELESS.

Locking uses LightDM's own lock (light-locker asks LightDM to show the greeter on a new
VT; the user session's X display is never shown and light-locker blanks it). LightDM then
starts the greeter with the *lock hint*; this module is what the greeter shows in that case.
Authentication and the return to the existing session are done by LightDM (PAM), never by
this code: a crash here simply leaves the session locked.

Layout measured from Win2K Professional captures (Microsoft TechNet "Locking and Unlocking
a User Desktop", w2kab193/w2kab194): small msgina banner, lock icon (msgina.dll #115),
"This computer is in use and has been locked." ...; Ctrl-Alt-Del opens "Unlock Computer".

Use from a LightDM greeter whose backend offers hint_user() / login(user, pw, cb) /
start_session(user, None) (the PANELESS greeter's LightDMBackend does):
    import lockscreen; lockscreen.LockScreen(backend, scale=scale); Gtk.main()
Standalone preview: lockscreen.py --mock [--screen locked|unlock|error] [--scale 2]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acctpolicy  # noqa: E402
import w2k  # noqa: E402
from w2k import Gdk, GLib, Gtk  # noqa: E402

TXT_LOCKED = "This computer is in use and has been locked."
TXT_PRESS = "Press Ctrl-Alt-Del to unlock this computer."
TXT_FAILED = ("The system could not log you on.  Make sure your User name and domain are correct, "
              "then type your password again.  Letters in passwords must be typed using the correct "
              "case.  Make sure that Caps Lock is not accidentally on.")
TXT_LOGOFF = "This will log off the current user.  Any unsaved work will be lost."
TXT_INTERNAL = "The current user could not be logged off due to an internal error."
UNLOCK_TIMEOUT = 120          # seconds of inactivity before Unlock Computer returns to Computer Locked


class DrawnDialog(Gtk.Fixed):
    """A Win2K dialog drawn in full (frame + caption), for screens without a window manager.
    Client coordinates are offset by the 3 px frame and the 18+1 px caption: (3, 22)."""

    OX, OY = 3, 22

    def __init__(self, title, cw, ch, closable=False):
        super().__init__()
        self.title, self.cw, self.ch, self.closable = title, cw, ch, closable
        self.W, self.H = cw + 6, ch + 25
        self.set_size_request(self.W, self.H)
        self.set_has_window(True)
        self.ops = []
        self.connect("draw", self._draw)
        self.show_mnemonics = True
        self.close_cb = None
        if closable:
            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            self.connect("button-press-event", self._press)

    def _press(self, _w, ev):
        if self.closable and self.W - 21 <= ev.x <= self.W - 5 and 5 <= ev.y <= 19 and self.close_cb:
            self.close_cb()
            return True
        return False

    def _draw(self, w, cr):
        w2k.window_frame(cr, self.W, self.H)
        w2k.caption(cr, w, 3, 3, self.W - 6, self.title)
        if self.closable:
            w2k.caption_button(cr, self.W - 21, 5)
        cr.save()
        cr.translate(self.OX, self.OY)
        cr.rectangle(0, 0, self.cw, self.ch)
        cr.clip()
        w2k.fill(cr, 0, 0, self.cw, self.ch, w2k.FACE)
        for op in self.ops:
            op(cr, w)
        cr.restore()
        return False

    def paint(self, fn):
        self.ops.append(fn)

    def label(self, s, x, y, width=None, mnemonic=False):
        self._said = getattr(self, "_said", []) + [(x, y, s)]
        self.paint(lambda cr, w: w2k.text(cr, w, x, y, s() if callable(s) else s, width=width,
                                          mnemonic=mnemonic, show_mnemonic=self.show_mnemonics))

    def icon(self, file_name, names, x, y, size=32):
        def op(cr, w):
            s = w2k.icon_surface(w, names, size, file_name=file_name)
            if s is not None:
                cr.set_source_surface(s, x, y)
                cr.paint()
        self.paint(op)

    def button(self, s, x, y, cb, w=75, h=23):
        b = Gtk.Button.new_with_mnemonic(s)
        b.set_size_request(w, h)
        b.set_can_default(True)
        b.connect("clicked", lambda *_: cb())
        self.put(b, x + self.OX, y + self.OY)
        return b

    def entry(self, x, y, w, h=20, password=False, text=""):
        e = Gtk.Entry()
        e.set_size_request(w, h)
        if password:
            e.set_visibility(False)
            e.set_invisible_char("*")
        e.set_text(text)
        self.put(e, x + self.OX, y + self.OY)
        by = next((s for lx, ly, s in reversed(getattr(self, "_said", [])) if lx < x and abs(ly - y) < 10 and isinstance(s, str)), "")
        if by and e.get_accessible() is not None:                  # the painted text in front of it, never what is typed
            e.get_accessible().set_name(by.replace("&", "").replace("_", "").rstrip(":"))
        return e


class MockBackend:
    def hint_user(self):
        return os.environ.get("USER", "user")

    def login(self, user, password, cb):
        GLib.timeout_add(400, lambda: (cb(password == "password", []), False)[1])

    def cancel(self):
        pass

    def start_session(self, user, preferred):
        print("paneless-lock: unlocked (mock)")
        Gtk.main_quit()
        return True


class LockScreen:
    def __init__(self, backend, conf=None, scale=1, start_screen="locked"):
        w2k.install_css()
        self.logged_off = None        # called when an administrator has logged the user off: the logon screen (paneless-greeter-lockaware.py)
        self.backend = backend
        self.user = backend.hint_user() or os.environ.get("USER", "")
        self.domain = w2k.computer_name()
        self.fullname = w2k.full_name(self.user)
        self.win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        self.win.get_style_context().add_class("paneless-sec")
        self.win.set_decorated(False)
        self.win.connect("delete-event", lambda *_: True)
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        g = mon.get_geometry()
        self.mx, self.my, self.mw, self.mh = g.x, g.y, g.width, g.height
        self.win.move(0, 0)
        w_all = max(m.get_geometry().x + m.get_geometry().width for m in
                    (disp.get_monitor(i) for i in range(disp.get_n_monitors())))
        h_all = max(m.get_geometry().y + m.get_geometry().height for m in
                    (disp.get_monitor(i) for i in range(disp.get_n_monitors())))
        self.sw, self.sh = w_all, h_all
        self.win.set_default_size(w_all, h_all)
        self.win.set_app_paintable(True)
        self.win.connect("draw", self._desk)
        self.layer = Gtk.Fixed()
        self.win.add(self.layer)
        self.win.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.TOUCH_MASK |
                            Gdk.EventMask.BUTTON_PRESS_MASK)
        self.win.connect("key-press-event", self._key)
        self.current = None
        self.idle_src = None
        self.busy = False
        self.win.show_all()
        self.win.fullscreen()
        self.win.present()
        {"unlock": self.show_unlock, "error": lambda: (self.show_unlock(), self.failed())}.get(
            start_screen, self.show_locked)()

    # ---------------------------------------------------------------- screen
    def _desk(self, _w, cr):
        cr.set_source_rgb(*w2k.DESKTOP)
        cr.paint()
        return False

    def _show(self, dlg):
        if self.current is not None:
            self.layer.remove(self.current)
        self.current = dlg
        x = self.mx + (self.mw - dlg.W) // 2
        y = self.my + (self.mh - dlg.H) // 2
        self.layer.put(dlg, x, y)
        dlg.show_all()
        self.win.set_focus_visible(True)
        self.win.set_mnemonics_visible(True)

    def who(self):
        u = f"{self.domain}\\{self.user}"
        return f"{u} ({self.fullname})" if self.fullname else u

    def show_locked(self):
        self._stop_idle()
        d = DrawnDialog("Computer Locked", 411, 192)
        d.paint(lambda cr, w: w2k.banner(cr, w))
        d.icon("msgina-locked", ["system-lock-screen"], 11, 92)
        d.label(TXT_LOCKED, 57, 91)
        d.label(f"Only {self.who()} or an administrator can unlock this computer.", 57, 113, width=340)
        d.label(TXT_PRESS, 57, 167)
        d.add_events(Gdk.EventMask.TOUCH_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        d.connect("touch-event", self._touch)
        self.locked_dlg = d
        self._show(d)
        self.win.set_focus(None)

    def _touch(self, _w, ev):
        # Tablet mode (no keyboard on a folded Pixelbook): a tap stands in for Ctrl-Alt-Del
        if ev.type == Gdk.EventType.TOUCH_END:
            self.show_unlock()
        return True

    def show_unlock(self):
        d = DrawnDialog("Unlock Computer", 411, 258)
        d.paint(lambda cr, w: w2k.banner(cr, w))
        d.icon("msgina-locked", ["system-lock-screen"], 22, 93)
        d.label(TXT_LOCKED, 74, 92)
        d.label(f"Only {self.who()} or an administrator can unlock this computer.", 74, 114, width=330)
        d.label("&User name:", 74, 165, mnemonic=True)
        d.label("&Password:", 74, 192, mnemonic=True)
        self.e_user = d.entry(140, 162, 190, text=self.user)
        self.e_pass = d.entry(140, 189, 190, password=True)
        self.b_ok = d.button("OK", 167, 225, self.on_ok)
        self.b_cancel = d.button("Cancel", 248, 225, self.show_locked)
        self.b_opt = d.button("_Options >>", 330, 225, self.on_options)
        self.e_pass.connect("activate", lambda *_: self.on_ok())
        self.e_user.connect("activate", lambda *_: self.e_pass.grab_focus())
        for e in (self.e_user, self.e_pass):
            e.connect("changed", lambda *_: self._poke())
        self.unlock_dlg = d
        self._show(d)
        self.win.set_default(self.b_ok)
        self.b_ok.grab_default()
        self.e_pass.grab_focus()
        self._poke()

    def on_options(self):
        # Win2K: "Options >>" adds the "Log on to:" domain row; on a stand-alone computer it
        # only lists this computer. Shown read-only.
        d = self.unlock_dlg
        if getattr(d, "expanded", False):
            return
        d.expanded = True
        d.ch += 27
        d.H += 27
        d.set_size_request(d.W, d.H)
        for b in (self.b_ok, self.b_cancel, self.b_opt):
            d.move(b, b.get_parent().child_get_property(b, "x"), 225 + 27 + d.OY)
        self.b_opt.set_label("_Options <<")
        self.b_opt.set_use_underline(True)
        d.label("&Log on to:", 74, 219, mnemonic=True)
        c = Gtk.ComboBoxText()
        c.append_text(self.domain)
        c.set_active(0)
        c.set_sensitive(False)
        c.set_size_request(190, 21)
        d.put(c, 140 + d.OX, 216 + d.OY)
        d.show_all()
        x = self.mx + (self.mw - d.W) // 2
        y = self.my + (self.mh - d.H) // 2
        self.layer.move(d, x, y)

    # ---------------------------------------------------------------- input
    def _key(self, _w, ev):
        st = ev.state & Gtk.accelerator_get_default_mod_mask()
        ctrl_alt = (st & Gdk.ModifierType.CONTROL_MASK) and (st & Gdk.ModifierType.MOD1_MASK)
        if ctrl_alt and ev.keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete, Gdk.KEY_BackSpace):
            if self.current is getattr(self, "locked_dlg", None):
                self.show_unlock()
            return True
        if getattr(self, "msg", None) is not None:
            if self.msg.pair and ev.keyval != Gdk.KEY_Escape:       # two buttons: Enter and Space press the one that has the keyboard
                if ev.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Left, Gdk.KEY_Right):
                    self.msg.pair[self.msg.pair[0].has_focus()].grab_focus()
                    return True
                return ev.keyval not in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space)
            if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Escape, Gdk.KEY_space):
                self.msg.close_cb()
            return True
        if self.current is getattr(self, "unlock_dlg", None):
            self._poke()
            box = {Gdk.KEY_u: self.e_user, Gdk.KEY_p: self.e_pass}.get(Gdk.keyval_to_lower(ev.keyval)) if st == Gdk.ModifierType.MOD1_MASK else None
            if box is not None and not self.busy:      # the captions are drawn, so their underlined letters are done here
                box.grab_focus()
                return True
            if ev.keyval == Gdk.KEY_Escape and not self.busy:
                self.show_locked()
                return True
        else:
            return True               # Computer Locked: swallow everything else
        return False

    def _poke(self):
        self._stop_idle()
        self.idle_src = GLib.timeout_add_seconds(UNLOCK_TIMEOUT, self._idle)

    def _stop_idle(self):
        if self.idle_src:
            GLib.source_remove(self.idle_src)
            self.idle_src = None

    def _idle(self):
        self.idle_src = None
        if not self.busy:
            self.show_locked()
        return False

    # ---------------------------------------------------------------- auth (LightDM/PAM)
    def block(self, on):
        """Modal input blocker (Win2K disables the owner without greying it)."""
        if on and getattr(self, "blocker", None) is None:
            b = Gtk.EventBox()
            b.set_visible_window(False)
            b.set_above_child(True)
            b.set_size_request(self.sw, self.sh)
            self.layer.put(b, 0, 0)
            b.show()
            self.blocker = b
        elif not on and getattr(self, "blocker", None) is not None:
            self.layer.remove(self.blocker)
            self.blocker = None

    def on_ok(self):
        if self.busy:
            return
        user = self.e_user.get_text().strip() or self.user
        self.busy = True
        self.block(True)
        gw = self.win.get_window()
        if gw:
            gw.set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), "wait"))

        def done(ok, messages):
            self.busy = False
            if gw:
                gw.set_cursor(None)
            self.block(False)
            if ok:
                if self.log_off_first(user):
                    return
                if not self.backend.start_session(user, None):
                    self.failed()
            elif messages is None:          # cancelled in the Change Password box
                self.e_pass.set_text("")
                self.win.present()
                self.e_pass.grab_focus()
            else:
                self.failed(acctpolicy.logon_refused(messages))
        self.backend.login(user, self.e_pass.get_text(), done)

    def log_off_first(self, admin):
        """an administrator, and the computer is locked by somebody else: as in Windows he unlocks it by logging that user off -> True"""
        if self.logged_off is None or admin.lower() == self.user.lower():
            return False
        try:
            import adminlogoff
            if not adminlogoff.is_admin(admin) or not adminlogoff.sessions(self.user):
                return False
        except Exception as e:
            print("paneless-greeter: log off:", type(e).__name__, e, file=sys.stderr)
            return False
        password = self.e_pass.get_text()
        self.backend.cancel()

        def go():
            self.busy = True
            self.block(True)
            self._stop_idle()
            adminlogoff.LogOff(self.user, admin, password, over)

        def over(ok):
            self.busy = False
            self.block(False)
            if ok:
                self._stop_idle()
                win, after = self.win, self.logged_off
                after()
                win.destroy()
            else:
                self._poke()
                self.failed(TXT_INTERNAL)
        self.failed(TXT_LOGOFF, go)
        return True

    def failed(self, text=None, go=None):
        """Win2K message box drawn in place (title of the owner dialog). go: a question, OK calls it, Cancel is the default"""
        text = text or TXT_FAILED
        tw, th = w2k.text_size(self.win, text, width=413)
        cw = 62 + min(tw, 413) + 13
        m = DrawnDialog("Unlock Computer", cw, 62 + max(32, th), closable=True)
        m.icon(None, ["dialog-warning"], 11, 11)
        m.label(text, 62, 11, width=413)
        overlay_prev = self.current

        def close():
            self.layer.remove(m)
            self.block(False)
            self.e_pass.set_text("")
            self.e_pass.grab_focus()
            self.msg = None

        def yes():
            close()
            go()
        x = (cw - (75 if go is None else 156)) // 2
        ok = m.button("OK", x, m.ch - 34, close if go is None else yes)
        m.pair = None
        if go is not None:
            m.pair = ok, m.button("Cancel", x + 81, m.ch - 34, close)
            ok = m.pair[1]
        m.close_cb = close
        self.block(True)
        x = self.mx + (self.mw - m.W) // 2
        y = overlay_prev.get_parent().child_get_property(overlay_prev, "y") + 40
        self.layer.put(m, x, y)
        m.show_all()
        ok.grab_focus()
        self.msg = m


def main():
    ap = argparse.ArgumentParser(description="PANELESS Computer Locked screen")
    ap.add_argument("--mock", action="store_true", help="preview without LightDM (password: password)")
    ap.add_argument("--screen", choices=["locked", "unlock", "error"], default="locked")
    ap.add_argument("--scale", type=int, default=0)
    a = ap.parse_args()
    if a.scale:
        try:
            gi = __import__("gi")
            gi.require_version("GdkX11", "3.0")
            from gi.repository import GdkX11
            GdkX11.X11Display.set_window_scale(Gdk.Display.get_default(), a.scale)
        except Exception:
            pass
    if not a.mock:
        print("lockscreen.py runs inside the LightDM greeter (see INTEGRATION.md); use --mock to preview",
              file=sys.stderr)
        return 2
    LockScreen(MockBackend(), start_screen=a.screen)
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
