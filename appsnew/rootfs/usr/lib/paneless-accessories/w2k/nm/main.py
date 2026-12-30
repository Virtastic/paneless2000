"""NetMeeting's main window (conf.exe) and what holds the program together."""
import os
import re
import subprocess
import sys
import time

from . import dialogs, store, ui
import paneless_a11y as a11y  # noqa: E402
from .dialogs import Options
from .phone import Phone, address
from .store import clean
from .watch import Watch
from .ui import FACE, HILIGHT, ICON, SHADOW, Bar, Fixed, Gdk, GLib, Gtk, S, Status, Strip, ask, ask_once, blit, fill, pic, small, sunken, tell, w2kdlg
from ..common import MenuBuilder, help_topics

NAME, RDS_BUSY = "org.paneless.NetMeeting", "org.paneless.RemoteDesktopSharing.InUse"
KEYS = {"1": 157, "2": 158, "3": 159, "4": 160, "5": 161, "6": 162, "7": 163, "8": 164, "9": 165, "*": 156, "0": 167, "#": 166}


def picture(w, h, raw):
    """BGRx bytes -> cairo surface (window thread only)"""
    import cairo
    return cairo.ImageSurface.create_for_data(bytearray(raw), cairo.FORMAT_RGB24, w, h, w * 4)


def paint(cr, s, x, y, w, h, mirror=False):
    """a video picture into its frame, with its own proportions"""
    k = min(w / s.get_width(), h / s.get_height())
    dw, dh = s.get_width() * k, s.get_height() * k
    cr.save()
    cr.rectangle(x, y, w, h)
    cr.clip()
    cr.translate(x + (w - dw) / 2 + (dw if mirror else 0), y + (h - dh) / 2)
    cr.scale(-k if mirror else k, k)
    cr.set_source_surface(s, 0, 0)
    cr.paint()
    cr.restore()


class App:
    def __init__(self, gapp, settings):
        from . import media
        self.gapp, self.set, self.media_mod, self.log_ = gapp, settings, media, store.Log(lambda s, fn: GLib.timeout_add_seconds(s, lambda: fn() and False))
        self.media = media.Media(settings, self)
        self.phone = Phone(lambda f, *a: GLib.idle_add(lambda: f(*a) and False, priority=GLib.PRIORITY_DEFAULT), settings, self, self.media)
        self.rings, self.tools, self.mine, self.theirs, self.note = {}, {}, None, None, ""
        self.icon, self.ips, self.preview, self.loud, self.leaving = None, [], None, 0, False
        self.win = None

    def begin(self):
        """False: another telephone program has the ports"""
        for _ in range(12):
            if self.phone.start():
                break
            time.sleep(0.3)                                             # Remote Desktop Sharing lets go of them just now
            self.phone = Phone(self.phone.post, self.set, self, self.media)
        else:
            tell(None, S(366), "error")
            return False
        self.media_mod.clean_echo()
        self.win = Window(self)
        self.watch = Watch(self.nobody_here)
        self.phone.away = lambda: self.watch.away
        self.tray()
        self.refresh()
        return True

    def nobody_here(self):
        """the computer was locked, or another user is in front: what this room and this desktop show ends. The call itself goes on, one hears the others"""
        t = self.tools.get("share")
        if t and t.sharer.sharing():
            t.sharer.stop()
        self.media.send_video(False)
        self.media.use_camera("preview", False)
        if self.phone.in_call():
            self.mute(mic=True)
        self.refresh()

    # ---------------------------------------------------------------- calls
    def place(self, text, secure=None, gateway=False, parent=None):
        """error text number or 0"""
        dial = re.fullmatch(r"[\d\s().+*#-]+", text or "") and not re.fullmatch(r"\s*\d{1,3}(\.\d{1,3}){3}\s*", text or "")
        err = self.phone.place(text, secure, gateway or bool(dial and self.set["gateway_on"]))
        if not err:
            h = [text] + [x for x in self.set["history"] if x != text]
            self.set["history"] = h[:20]
            self.set.save()
            self.win.fill_history()
            self.say(S(603, text), 603)
            self.wait = Wait(self, S(603, text))
        return err

    def say(self, text, icon=None):
        self.note = (text, icon)
        self.refresh()

    def calling(self, text, _c):
        self.say(S(604), 604)

    def ringing(self, text):
        self.say(S(606, text), 606)
        if self.wait:
            self.wait.say(S(606, text))

    def _no_wait(self):
        w, self.wait = getattr(self, "wait", None), None
        if w:
            w.close()

    wait = None

    def call_failed(self, err, text, _c):
        self._no_wait()
        self.say("")
        tell(self.win, S(err, text) if isinstance(err, int) else err)

    def need_password(self, d, c, kind, name, salt, nonce):
        self._no_wait()
        self.say("")
        again = kind.endswith("again")
        pw = dialogs.rds_logon(self, c, again) if kind.startswith("rds") else dialogs.meeting_password(self, name or self.names.get(d["raw"], ""), again)
        if name:
            self.names[d["raw"]] = name
        if pw:
            err = self.phone.answer_password(d, c, pw, salt, nonce, kind)
            if err:
                tell(self.win, S(err, d["text"]))
            else:
                self.wait = Wait(self, S(603, d["text"]))

    names = {}

    def other_certificate(self, d, ip, print_):
        """a computer that let us in before shows another certificate now. Nothing was sent to it yet"""
        self._no_wait()
        self.say("")
        if ask(self.win, S(301), "The certificate of %s is not the one it had when you last connected. Somebody could be between you and that computer, or NetMeeting was set up again there.\n\n"
               "The number is now %s.\n\nDo you want to continue?" % (ip, store.number(print_)), "_Yes", "_No"):
            err = self.phone.trust(d, print_)
            if err:
                tell(self.win, S(err, d["text"]))
            else:
                self.wait = Wait(self, S(603, d["text"]))

    def ring(self, c, joining):
        if self.phone.auto and not c.secure or self.phone.auto and self.phone.secure_now():
            return self.answer(c, True, True)
        self.rings[c.id] = dialogs.Ring(self, c, joining)

    def stop_ring(self, c, missed):
        r = self.rings.pop(c.id, None)
        if r:
            r.close()
        if missed:
            self.log(c, 1404)

    def answer(self, c, yes, auto=False):
        self.rings.pop(c.id, None)
        self.log(c, 1402 if yes else 1403)
        if yes:
            self.phone.accept(c, auto)
        else:
            self.phone.ignore(c)

    def log(self, c, what):
        self.log_.add(c.name, c.address, what)

    def connected(self, p):
        self._no_wait()
        self.say("")
        if p.auto or self.watch.away:                                   # nobody is there: media.start has left microphone and camera off
            self.win.mutes()
        elif self.preview or "preview" in self.media.users:             # viewed before the call: it is sent now, as the help says
            if p.av and p.video:
                self.media.send_video(True)
        if p.av and self.preview is None:
            self.media.use_camera("preview", False)
        self.refresh()

    def data_ready(self, p):
        self.phone.say({"t": "vq", "q": self.set["quality"]}, to=p.id)
        self.refresh()

    def disconnected(self, _p):
        for t in self.tools.values():
            t.meeting_changed()
        self.refresh()

    def people_changed(self):
        for t in self.tools.values():
            t.meeting_changed()
        self.refresh()

    def joined(self, i, _info):
        if self.phone.conf.host == self.phone.conf.id:
            self.tool("wb")                                             # the host's Whiteboard is what a newcomer gets
        for t in self.tools.values():
            t.newcomer(i)

    def left(self, i, _info):
        for t in self.tools.values():
            t.gone(i)

    def hang_up(self):
        if self.phone.dialing:
            self.phone.cancel()
            self._no_wait()
            return self.say("")
        if not self.phone.in_call():
            return
        if self.phone.is_host() and len(self.phone.parties) > 1 and not ask(self.win, S(301), S(307)):
            return
        ft = self.tools.get("ft")
        if ft and ft.busy() and not ask(self.win, S(301), S(2075 if ft.sending else 2077, m="nmft")):
            return
        self.phone.hangup()

    def on_message(self, who, h, blob):
        t = h["t"]
        if t == "vq":
            q = h.get("q")
            p = self.phone.av
            if p and p.id == who and isinstance(q, int):
                self.media.prefer(q)
        elif t == "tool":
            self.refresh()
        elif t in ("chat", "wb", "file", "share"):
            tool = self.tool({"file": "ft"}.get(t, t), who != self.phone.conf.id)
            if tool:
                tool.on_message(who, self.name_of(who), h, blob)

    def name_of(self, i):
        return self.phone.people.get(i, {}).get("name", S(312))

    # ---------------------------------------------------------------- chat, Whiteboard, files, sharing
    def tool(self, k, remote=False):
        if k not in self.tools:
            if k == "chat":
                from .chat import Chat as T
            elif k == "wb":
                from .board import Board as T
            elif k == "ft":
                from .files import Files as T
            else:
                from .share import Share as T
            self.tools[k] = T(self)
        return self.tools[k]

    def open_tool(self, k):
        if not self.phone.conf.may(k):
            return tell(self.win, S(21) + "\n\n" + {"share": "Sharing", "wb": "Whiteboard", "chat": "Chat", "ft": "File Transfer"}[k])
        if k in ("chat", "wb") and self.phone.is_host() and self.phone.conf.props:
            self.phone.conf.open_tools.add(k)
            self.phone.say({"t": "tool", "tool": k, "on": True})
        self.tool(k).open()

    def share_state(self, i):
        t = self.tools.get("share")
        return t.state_of(i) if t else S(126)

    def own_ip(self):
        from .net import own_addresses
        return own_addresses()

    # ---------------------------------------------------------------- what the media engine tells
    def on_picture(self, kind, w, h, raw):
        setattr(self, kind, picture(w, h, raw) if raw else None)
        if self.win:
            self.win.video.queue_draw()
            if self.preview:
                self.preview.area.queue_draw()

    def on_level(self, mic, spk):
        if self.win:
            if mic is not None:
                self.win.bars["mic"].level(mic)
            if spk is not None:
                self.win.bars["spk"].level(spk)

    def on_camera(self, _on):
        if self.win:
            self.refresh()

    def on_media(self, what):
        if what == "nomic":
            return
        tell(self.win, {"busy": S(1200), "camera": "The camera is in use by another program or was disconnected."}[what])

    def on_mic_too_loud(self):
        now = time.monotonic()
        if now - self.loud > 1:
            self.loud = now
            self.win.sliders["mic"].set_value(self.win.sliders["mic"].get_value() - 3)

    def mute(self, mic=None, spk=None):
        self.media.mute(mic, spk)
        self.win.mutes()

    def send_video(self, on):
        """the button Start Video, Tools > Video > Send, and the preview before a call"""
        if on and not self.media.has_camera():
            return tell(self.win, "There is no camera connected to this computer.")
        if self.phone.av and self.phone.av.video:
            self.media.send_video(on)
        else:
            self.media.use_camera("preview", on)
        self.refresh()

    def video_on(self):
        return self.media.sending if self.phone.av and self.phone.av.video else "preview" in self.media.users

    def options_changed(self, old):
        s = self.set
        self.phone.net.do(setattr, self.phone.net.sip, "name", s.name)
        self.phone.net.do(self.phone.conf.me.update, dict(s.me(), ver="3.01"))
        if (old["camera"], old["size"], old["speed"]) != (s["camera"], s["size"], s["speed"]):
            self.media.restart_camera()
        if old["quality"] != s["quality"] and self.phone.av and self.phone.av.id:
            self.phone.say({"t": "vq", "q": s["quality"]}, to=self.phone.av.id)
        self.autostart()
        self.tray()
        self.rds_changed()
        self.refresh()

    # ---------------------------------------------------------------- the icon beside the clock, running in the background
    def autostart(self):
        d = os.path.join(GLib.get_user_config_dir(), "autostart")
        p = os.path.join(d, "paneless-netmeeting.desktop")
        if self.set["background"]:
            os.makedirs(d, exist_ok=True)
            store.write(p, b"[Desktop Entry]\nType=Application\nName=NetMeeting\nExec=conf /background\nIcon=paneless-netmeeting\nX-PANELESS-Command=C:\\Program Files\\NetMeeting\\conf.exe\n")
        elif os.path.exists(p):
            os.remove(p)

    def rds_changed(self):
        """Remote Desktop Sharing runs only while it is turned on: as a program of this user, started at the logon"""
        p = os.path.join(GLib.get_user_config_dir(), "autostart", "paneless-mnmsrvc.desktop")
        if store.rds().get("on"):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            store.write(p, b"[Desktop Entry]\nType=Application\nName=NetMeeting Remote Desktop Sharing\nExec=mnmsrvc\nIcon=paneless-netmeeting\n")
            subprocess.Popen(["mnmsrvc"], start_new_session=True)
        elif os.path.exists(p):
            os.remove(p)

    def tray(self):
        want = self.set["tray"] or self.set["background"]
        if want and not self.icon:
            sys.path.insert(0, "/usr/local/lib/paneless/tray")
            import trayconf
            self.icon = trayconf.status_icon("NetMeeting")
            self.icon.set_from_icon_name(ICON)
            self.icon.set_tooltip_text("NetMeeting")
            self.icon.connect("activate", lambda *_: self.show())

            def menu(icon, button, t):
                m = Gtk.Menu()
                for lab, cb in (("_Open NetMeeting", self.show), ("_Stop NetMeeting", self.quit)):
                    i = Gtk.MenuItem.new_with_mnemonic(lab)
                    i.connect("activate", lambda _i, cb=cb: cb())
                    m.append(i)
                m.show_all()
                self._m = m
                m.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, t)
            self.icon.connect("popup-menu", menu)
        elif not want and self.icon:
            self.icon.set_visible(False)
            self.icon = None

    def show(self):
        if not self.win.get_visible() and self.set["pos"]:
            self.win.move(*self.set["pos"])
        self.win.show()
        self.win.present()

    def close(self):
        """the X, Call > Exit"""
        if self.set["background"]:
            if self.phone.in_call() and not self.leave_ok():
                return
            self.phone.hangup()
            self.media.use_camera("preview", False)
            for t in self.tools.values():
                t.close_window()
            self.set["pos"] = list(self.win.get_position())
            return self.win.hide()
        self.quit()

    def leave_ok(self):
        ft = self.tools.get("ft")
        many = self.phone.is_host() and len(self.phone.parties) > 1
        if ft and ft.busy():
            return ask(self.win, S(301), S(347 if many else 346))
        return not self.phone.in_call() or ask(self.win, S(301), S(311 if many else 302))

    def quit(self):
        if self.leaving or not self.leave_ok():
            return
        was = self.phone.in_call()
        for t in list(self.tools.values()):
            if t.finish() is False:
                return
        if self.phone.in_call() and not was and not self.leave_ok():     # somebody was let in while a question was open
            return
        self.leaving = True
        for r in list(self.rings.values()):
            r.close()
        self.set["pos"] = list(self.win.get_position())
        self.set.save()
        self.media.use_camera("preview", False)
        self.watch.end()
        self.log_.flush()
        self.phone.stop()
        self.win.hide()
        self.gapp.quit()

    def refresh(self):
        if self.win and not self.leaving:
            self.win.refresh()


class Wait:
    """dialog 153: the call is on its way"""

    def __init__(self, app, text):
        self.app = app
        p = self.page = w2kdlg().DlgPage("conf", 153)
        w = self.win = Gtk.Window(title=S(301), transient_for=app.win)
        w.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        w.set_resizable(False)
        w.set_icon_name(ICON)
        w.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        w.add(p)
        w.connect("realize", lambda x: x.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        w.connect("delete-event", lambda *_: self.stop() or True)
        w.connect("key-press-event", lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (self.stop() or True))
        r = p.outer[136]._w2k_rect
        Gtk.Fixed.remove(p, p.outer[136])
        self.n = 0
        da = Gtk.DrawingArea()
        da._w2k_rect = r[:2] + (32, 32)
        from cplbase import paint as icon

        def draw(_w, cr):
            icon(cr, "conf-2-32", 0, 0, "ico")
        da.connect("draw", draw)
        p.put(da, *r[:2])
        p.click(2, self.stop)
        self.at = p.outer[2]._w2k_rect[0]
        self.wide = p.get_size_request()[0]
        self.say(text)
        w.show_all()

    def say(self, text):
        p = self.page
        p.text(1051, text)
        t = min(420, p.create_pango_layout(text).get_pixel_size()[0] + 6)
        p.w[1051].set_ellipsize(3)
        p.move_ctrl(1051, w=t)
        p.move_ctrl(2, x=self.at + t - 12)
        p.dw = (self.wide + t - 12) * 2 // 3
        p.set_size_request(self.wide + t - 12, p.get_size_request()[1])

    def stop(self):
        self.app.hang_up()

    def close(self):
        if self.win:
            self.win.destroy()
            self.win = None


# ---------------------------------------------------------------- My Video in a window of its own
class MyVideo:
    def __init__(self, app):
        self.app, self.paused = app, False
        w = self.win = Gtk.Window(title="%s - %s" % (S(19), S(3012)))
        w.set_icon_name(ICON)
        w.set_resizable(False)
        w.set_keep_above(app.set["ontop"])
        a = self.area = Gtk.DrawingArea()
        a11y.control(a, "image", "My Video")
        a.set_size_request(180, 148)
        a.connect("draw", self.draw)
        a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        a.connect("button-press-event", lambda _a, ev: app.win.video_menu(ev, True) if ev.button == 3 else False)
        w.add(a)
        w.connect("destroy", lambda *_: self.gone())
        app.media.use_camera("window", True)
        w.show_all()

    def draw(self, a, cr):
        W, H = a.get_allocated_width(), a.get_allocated_height()
        sunken(cr, 0, 0, W, H, (0, 0, 0))
        if self.app.mine:
            paint(cr, self.app.mine, 2, 2, W - 4, H - 4, self.app.set["mirror"])
        self.win.set_title("%s - %s" % (S(19), S(3013) if self.app.media.sending else S(3012)))
        return True

    def gone(self):
        self.app.preview = None
        self.app.media.use_camera("window", False)
        self.app.refresh()


# ---------------------------------------------------------------- the main window
class Window(Gtk.Window):
    def __init__(self, app):
        super().__init__(title=S(301))
        self.app, s = app, app.set
        self.set_icon_name(ICON)
        self.set_resizable(False)
        self.set_keep_above(s["ontop"])
        w2kdlg()
        self.busy_ = False
        self.connect("delete-event", lambda *_: app.close() or True)
        self.connect("key-press-event", self.keys)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(box)
        self.mb = MenuBuilder(self)
        box.pack_start(self.mb.build(self.spec()), False, False, 0)
        f = self.f = Fixed()
        f.get_style_context().add_class("w2k-mssans")
        f.connect("draw", lambda w, cr: (fill(cr, 0, 0, w.get_allocated_width(), 1, SHADOW), fill(cr, 0, 1, w.get_allocated_width(), 1, HILIGHT)) and False)
        box.pack_start(f, False, False, 0)
        a = app
        self.combo = Gtk.ComboBoxText.new_with_entry()
        self.combo.get_style_context().add_class("nm-name")
        self.entry = self.combo.get_child()
        self.entry.set_width_chars(1)
        self.entry.set_max_length(200)
        self.entry.set_tooltip_text(S(1612))
        self.entry.connect("activate", lambda *_: self.call())
        self.entry.connect("focus-in-event", lambda *_: self.combo_look(True))
        self.entry.connect("focus-out-event", lambda *_: self.combo_look(False))
        self.combo.connect("changed", lambda c: c.get_active() >= 0 and self.entry.grab_focus())
        self.b = {"call": Strip("conf-121", 44, 34, S(1600), self.call), "end": Strip("conf-122", 44, 34, S(1605), a.hang_up), "find": Strip("conf-119", 44, 34, S(1606).strip(), self.find),
                  "video": Strip("conf-139", 44, 34, S(1608), lambda: a.send_video(not a.video_on()), 2), "pip": Strip("conf-142", 44, 34, S(1609), self.pip),
                  "audio": Strip("conf-141", 44, 34, S(1610), self.swap, 2), "share": Strip("conf-123", 46, 46, S(1601), lambda: a.open_tool("share")),
                  "chat": Strip("conf-124", 46, 46, S(1602), lambda: a.open_tool("chat")), "wb": Strip("conf-120", 46, 46, S(1603), lambda: a.open_tool("wb")),
                  "ft": Strip("conf-183", 46, 46, S(1604), lambda: a.open_tool("ft"))}
        self.video = Gtk.DrawingArea()
        a11y.control(self.video, "image", "Remote Video")
        self.video.connect("draw", self.draw_video)
        self.video.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.video.connect("button-press-event", lambda _a, ev: self.video_menu(ev, False) if ev.button == 3 else False)
        self.pad = Fixed()
        self.pad.connect("draw", self.draw_pad)
        for i, k in enumerate("123456789*0#"):
            self.pad.at(Strip("conf-%d" % KEYS[k], 44, 34, S(1611).split("(")[0].strip() + " " + k, lambda k=k: self.touch(k)), 20 + 49 * (i % 3), 5 + 33 * (i // 3), 44, 34)
        self.chev = Gtk.DrawingArea()
        a11y.decor(self.chev)
        self.chev.connect("draw", self.draw_chev)
        self.chev.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.chev.connect("button-press-event", lambda *_: self.mb.items["Compact"].set_active(False) or True)
        self.chev.set_tooltip_text(S(1607))
        self.store = Gtk.ListStore(object, str, str)
        tv = self.names = Gtk.TreeView(model=self.store)
        tv.set_enable_search(False)
        c = Gtk.TreeViewColumn(S(1500))
        pr, tr = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        c.pack_start(pr, False)
        c.pack_start(tr, True)
        c.set_cell_data_func(pr, lambda _c, r, m, it, *_d: r.set_property("surface", m[it][0]))
        c.add_attribute(tr, "text", 1)
        tv.append_column(c)
        self.list = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.list.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.list.add(tv)
        tv.connect("button-press-event", self.person_menu)
        tv.connect("popup-menu", lambda t: self.person_menu(t, None))
        tv.connect("row-activated", lambda *_: self.person("props"))
        self.build_audio()
        self.status = Status()
        self.status_menu()
        for w in [self.combo, self.b["call"], self.video, self.pad, self.b["end"], self.b["find"], self.chev, self.b["video"], self.b["pip"], self.b["audio"], self.list, self.audio, self.b["share"],
                  self.b["chat"], self.b["wb"], self.b["ft"], self.status]:
            f.at(w, 0, 0, 10, 10)
        self.show_audio = False
        self.fill_history()
        ui.menu_help(self.mb, self.status, {"Call": 39000, "View": 39001, "Tools": 39002, "Help": 39003, "Video": 39100, "Microsoft on the Web": 39202})
        for l, n in (("Status Bar", 40028), ("Options...", 40016), ("Exit", 40052), ("Hang Up", 40064), ("New Call...", 40075)):
            ui.menu_help(self.mb, self.status, {l: n} if S(n) else {})
        box.show_all()
        self.arrange()
        if s["pos"]:
            self.move(*s["pos"])

    # ---------------------------------------------------------------- menus
    def spec(self):
        a, s = self.app, self.app.set
        web = "The page does not exist any more: Microsoft closed the NetMeeting site."
        zoom = lambda g: [("radio", g, "_%d00%%" % n, None, lambda n=n: self.zoom(n), s["zoom"] == n) for n in (1, 2, 3, 4)]

        def dead():
            tell(self, web, "info")
        return [("_Call", [("_New Call...", "<Control>n", lambda: dialogs.place_a_call(a, self.typed())), ("Host _Meeting...", None, lambda: dialogs.host_meeting(a)),
                           ("Meeting _Properties...", None, lambda: dialogs.meeting_properties(a)), "-",
                           (S(431, s["server"]).replace("_", "__").replace("&", "_"), None, lambda: tell(self, S(950))), ("_Directory", None, self.find), "-",
                           ("check", "D_o Not Disturb", None, self.dnd, False), ("check", "A_utomatically Accept Calls", None, self.auto, False),
                           ("Create _SpeedDial...", None, lambda: dialogs.create_speeddial(a, self.typed())), "-", ("_Hang Up", None, a.hang_up), ("Exit and _Activate Remote Desktop Sharing", None, a.quit), ("E_xit", None, a.close)]),
                ("_View", [("check", "_Status Bar", None, lambda on: self.opt("status", on), s["status"]), ("check", "_Dial Pad", "<Control>d", lambda on: self.opt("dialpad", on), s["dialpad"]), "-",
                           ("check", "_Picture-in-Picture", None, lambda on: self.opt("pip", on), s["pip"]), ("check", "_My Video (New Window)", None, self.my_video, False), "-",
                           ("check", "_Compact", None, lambda on: self.opt("compact", on), s["compact"]), ("check", "Data _Only", None, self.data_only, s["dataonly"]),
                           ("check", "_Always on Top", None, self.on_top, s["ontop"])]),
                ("_Tools", [("sub", "_Video", [("check", "_Send", None, lambda on: self.busy_ or a.send_video(on), False), ("check", "_Receive", None, self.receive, s["recv_video"]), "-",
                                               ("sub", "_Window Size", zoom("zoom"))]),
                            ("_Audio Tuning Wizard...", None, self.tuning), "-", ("_Sharing...", "<Control>s", lambda: a.open_tool("share")), ("Cha_t", "<Control>t", lambda: a.open_tool("chat")),
                            ("_Whiteboard", "<Control>w", lambda: a.open_tool("wb")), ("_File Transfer", "<Control>f", lambda: a.open_tool("ft")), "-",
                            ("_Remote Desktop Sharing...", None, self.rds), ("_Options...", None, lambda: Options(a))]),
                ("_Help", [("_Help Topics", None, lambda: help_topics(self, "conf")), ("_Readme", None, lambda: tell(self, S(260))),
                           ("sub", "Microsoft on the _Web", [("_Free Stuff", None, dead), ("_Check for NetMeeting Upgrade", None, dead), ("Frequently Asked _Questions", None, dead),
                                                            ("Send Fee_dback...", None, dead), "-", ("Microsoft _Home Page", None, lambda: subprocess.Popen(["xdg-open", "https://www.microsoft.com/"]))]),
                           ("Online _Support", None, dead), ("_Get a Camera...", None, dead), "-", ("_About Windows NetMeeting", None, lambda: dialogs.about(a))])]

    def item(self, label, active=None, on=None):
        it = self.mb.items[label]
        if on is not None:
            it.set_sensitive(on)
        if active is not None and it.get_active() != active:
            self.busy_ = True
            it.set_active(active)
            self.busy_ = False

    def typed(self):
        return self.entry.get_text().strip() if not self.app.phone.in_call() else ""

    def opt(self, k, on):
        s = self.app.set
        if self.busy_:
            return
        s[k] = on
        s.save()
        if k == "dialpad" and on and s["dataonly"]:
            self.item("Data Only", False)
            s["dataonly"] = False
        self.arrange()
        self.refresh()

    def data_only(self, on):
        if self.busy_:
            return
        s = self.app.set
        s["dataonly"] = on
        s.save()
        if on and self.app.phone.in_call():
            tell(self, S(282), "info")
        self.arrange()
        self.refresh()

    def on_top(self, on):
        if not self.busy_:
            self.app.set["ontop"] = on
            self.app.set.save()
            self.set_keep_above(on)

    def dnd(self, on):
        if self.busy_:
            return
        if on and not ask_once(self, self.app.set, "dnd", S(704), cancel=False):
            return self.item("Do Not Disturb", False)
        self.app.phone.dnd = on
        if on:
            self.item("Automatically Accept Calls", False)
            self.app.phone.auto = False
        self.refresh()

    def auto(self, on):
        """as long as NetMeeting runs; the microphone and the camera stay off in a call that nobody accepted"""
        if self.busy_:
            return
        if on and not ask_once(self, self.app.set, "auto", "NetMeeting will accept every call without asking, until you turn this off or close NetMeeting. "
                               "The microphone is muted and no video is sent until you turn them on."):
            return self.item("Automatically Accept Calls", False)
        self.app.phone.auto = on
        if on:
            self.item("Do Not Disturb", False)
            self.app.phone.dnd = False

    def my_video(self, on):
        if self.busy_:
            return
        a = self.app
        if on and not a.preview:
            if not a.media.has_camera():
                self.item("My Video (New Window)", False)
                return tell(self, "There is no camera connected to this computer.")
            a.preview = MyVideo(a)
        elif not on and a.preview:
            a.preview.win.destroy()
        self.refresh()

    def receive(self, on):
        if self.busy_:
            return
        if self.app.phone.av:
            self.app.media.receive_video(on)
        else:
            self.app.set["recv_video"] = on
            self.app.set.save()

    def zoom(self, n):
        if self.busy_ or n == self.app.set["zoom"]:
            return
        self.app.set["zoom"] = n
        self.app.set.save()
        self.item("%d00%%" % n, True)
        self.arrange()

    def tuning(self):
        from .wizard import audio_wizard
        audio_wizard(self, self.app.set)

    def rds(self):
        from .wizard import rds_settings
        rds_settings(self.app)

    def status_menu(self):
        self.status.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)

        def press(_w, ev):
            if ev.button == 3:
                m = self._sm = Gtk.Menu()
                i = Gtk.CheckMenuItem.new_with_mnemonic("_Status Bar")
                i.set_active(True)
                i.connect("activate", lambda *_: self.mb.items["Status Bar"].set_active(False))
                m.append(i)
                m.show_all()
                m.popup_at_pointer(ev)
            return True
        self.status.connect("button-press-event", press)

    def video_menu(self, ev, mine):
        a, m = self.app, Gtk.Menu()

        def add(t, cb, on=True, check=None):
            i = Gtk.MenuItem.new_with_mnemonic(t) if check is None else Gtk.CheckMenuItem.new_with_mnemonic(t)
            if check is not None:
                i.set_active(check)
            i.set_sensitive(on)
            i.connect("activate", lambda *_: cb())
            m.append(i)
            return i
        shown = a.mine if mine else a.theirs or a.mine
        add("_Copy", lambda: self.copy(shown), bool(shown))
        m.append(Gtk.SeparatorMenuItem())
        live = a.media.receiving and not mine
        add("_Pause", (lambda: a.media.receive_video(not live) and False) if not mine and a.phone.av else lambda: a.send_video(not a.video_on()), bool(a.phone.av or a.video_on()),
            bool(a.phone.av and a.phone.av.video and not a.media.receiving) if not mine else False)
        add("_My Video (New Window)", lambda: self.mb.items["My Video (New Window)"].set_active(not a.preview), True, bool(a.preview))
        z = Gtk.MenuItem.new_with_mnemonic("_Window Size")
        sub = Gtk.Menu()
        z.set_submenu(sub)
        for n in (1, 2, 3, 4):
            i = Gtk.CheckMenuItem.new_with_mnemonic("_%d00%%" % n)
            i.set_draw_as_radio(True)
            i.set_active(a.set["zoom"] == n)
            i.connect("activate", lambda _i, n=n: self.zoom(n))
            sub.append(i)
        m.append(z)
        m.append(Gtk.SeparatorMenuItem())
        add("P_roperties", lambda: Options(a, 3))
        m.show_all()
        self._vm = m
        m.popup_at_pointer(ev)
        return True

    def copy(self, s):
        __import__('paneless_clip').copy(image=Gdk.pixbuf_get_from_surface(s, 0, 0, s.get_width(), s.get_height()))

    # ---------------------------------------------------------------- the people
    def person(self, what):
        m, it = self.names.get_selection().get_selected()
        if not it:
            return
        a, i = self.app, m[it][2]
        info = a.phone.people.get(i) or dict(a.set.me(), ver="3.01", name=a.set.name)
        call = next((p.call for p in a.phone.parties.values() if p.id == i), None)
        if what == "props":
            dialogs.person_properties(a, i, info)
        elif what == "dial" and call:
            store.add_speed_dial(info["name"], call.address)
        elif what == "remove":
            a.phone.remove(i)
        elif what == "grant":
            a.tool("share").grant(i)

    def person_menu(self, tv, ev):
        if ev is not None:
            if ev.button != 3:
                return False
            at = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if not at:
                return True
            tv.set_cursor(at[0])
        m, it = tv.get_selection().get_selected()
        if not it:
            return True
        a, i, me = self.app, m[it][2], m[it][2] == "me"
        direct = next((p for p in a.phone.parties.values() if p.id == i), None)
        share = a.tools.get("share")
        mn = self._pm = Gtk.Menu()
        for x in ((S(4104), "dial", bool(direct)), (S(4105), "book", False), None, ("R&emove from Meeting", "remove", not me and bool(direct or a.phone.is_host())),
                  (S(233) if share and share.granting == i else S(232), "grant", bool(share and not me and share.can_grant(i))), None, ("P&roperties", "props", True)):
            if x is None:
                mn.append(Gtk.SeparatorMenuItem())
                continue
            w = Gtk.MenuItem.new_with_mnemonic(x[0].replace("&", "_"))
            w.set_sensitive(x[2])
            w.connect("activate", lambda _w, k=x[1]: self.person(k))
            mn.append(w)
        mn.show_all()
        mn.attach_to_widget(tv)
        mn.popup_at_pointer(ev) if ev else mn.popup_at_widget(tv, Gdk.Gravity.CENTER, Gdk.Gravity.NORTH_WEST, None)
        return True

    # ---------------------------------------------------------------- volume
    def build_audio(self):
        """what the button Adjust Audio Volume puts in the place of the names"""
        g = self.audio = Fixed()
        g.set_no_show_all(True)
        self.sliders, self.bars, self.checks = {}, {}, {}
        g.connect("draw", lambda w, cr: sunken(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), FACE) and False)
        for k, y, i, tips in (("mic", 14, 0, (1613, 1614)), ("spk", 66, 1, (1615, 1616))):
            c = Gtk.CheckButton()
            c.set_active(True)
            c.set_tooltip_text(S(tips[0]))
            c.get_accessible().set_name(S(tips[0]))
            c.connect("toggled", lambda w, k=k: None if self.busy_ else self.app.mute(**{k: not w.get_active()}))
            pict = Gtk.DrawingArea()

            def draw(_w, cr, i=i, k=k):
                on = not (self.app.media.mute_mic, self.app.media.mute_spk)[i]
                blit(cr, pic("st-%d" % ((149, 148) if on else (112, 111))[i]), 0, 0)
            pict.connect("draw", draw)
            t = w2kdlg().Trackbar(ticks=False)
            t.set_range(0, 100)
            t.set_increments(5, 10)
            t.set_tooltip_text(S(tips[1]))
            t.get_accessible().set_name(S(tips[1]))
            t.connect("value-changed", lambda w, k=k: self.volume(k, int(w.get_value())))
            b = Bar()
            g.at(c, 10, y + 6, 16, 16)
            g.at(pict, 34, y + 6, 16, 16)
            g.at(t, 66, y, 150, 24)
            g.at(b, 74, y + 28, 134, 6)
            self.sliders[k], self.bars[k], self.checks[k] = t, b, c

    def volume(self, k, v):
        if not self.busy_:
            s = self.app.set
            s[k + "vol"] = v
            self.app.media_mod.set_volume("sources" if k == "mic" else "sinks", v, s[k])

    def mutes(self):
        self.busy_ = True
        self.checks["mic"].set_active(not self.app.media.mute_mic)
        self.checks["spk"].set_active(not self.app.media.mute_spk)
        self.audio.queue_draw()
        self.busy_ = False

    def swap(self):
        """participants or volume"""
        self.show_audio = not self.show_audio
        if self.show_audio:
            self.busy_ = True
            for k, kind in (("mic", "sources"), ("spk", "sinks")):
                self.sliders[k].set_value(self.app.media_mod.volume(kind, self.app.set[k]))
            self.busy_ = False
        self.b["audio"].show_face(int(self.show_audio), S(1617 if self.show_audio else 1610))
        self.arrange()

    # ---------------------------------------------------------------- where everything lies
    def arrange(self):
        s, f = self.app.set, self.f
        z = s["zoom"] if not s["dialpad"] and not s["dataonly"] else 1
        ex, ey = 176 * (z - 1), 144 * (z - 1)
        W = 244 + ex

        def at(w, on, x=0, y=0, ww=10, h=10):
            w.set_no_show_all(not on)
            if on:
                w._rect = (x, y, ww, h)
                w.set_size_request(ww, h)
                f.move(w, x, y)
                w.show()
            else:
                w.hide()
        full, pad, data = not s["compact"], s["dialpad"], s["dataonly"]
        at(self.combo, not pad, 8, 12, 180 + ex, 24)
        at(self.video, not pad and not data, 8, 45, 180 + ex, 148 + ey)
        at(self.pad, pad, 8, 6, 178, 144)
        for k, y in (("call", 7), ("end", 45), ("find", 83)):
            at(self.b[k], True, 192 + ex, y, 44, 34)
        y = 156 if pad else 122 if data else 199 + ey                   # the end of the upper part
        at(self.chev, s["compact"], 203 + ex, y - 26, 22, 19)
        buttons = full and not data
        for k, x in (("video", 18), ("pip", 74), ("audio", 130)):
            at(self.b[k], buttons, x, y, 44, 34)
        y += 40 if buttons else 0
        if full:
            at(self.list, not self.show_audio or data, 8, y, 228 + ex, 118)
            self.audio.set_no_show_all(False)
            at(self.audio, self.show_audio and not data, 8, y, 228 + ex, 118)
            if self.show_audio and not data:
                self.audio.show_all()
            y += 122
        else:
            at(self.list, False), at(self.audio, False)
        for k, x in (("share", 13), ("chat", 70), ("wb", 127), ("ft", 184)):
            at(self.b[k], full, x, y, 46, 46)
        y += 51 if full else 0
        at(self.status, s["status"], 0, y, W, 20)
        f.set_size_request(W, y + (20 if s["status"] else 2))
        self.resize(1, 1)
        self.queue_draw()

    def draw_pad(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        from ..common import etched
        etched(cr, 0, 0, W, H)
        return False

    def draw_chev(self, _w, cr):
        blit(cr, pic("conf-155"), 0, 0, 0, 0, 22, 19)
        return True

    def draw_video(self, w, cr):
        a, W, H = self.app, w.get_allocated_width(), w.get_allocated_height()
        sunken(cr, 0, 0, W, H, (0, 0, 0))
        main = a.theirs or (a.mine if not (a.phone.av and a.phone.av.video) else None)
        if main:
            paint(cr, main, 2, 2, W - 4, H - 4, main is a.mine and a.set["mirror"])
        else:
            z = (W - 4) // 176
            blit(cr, pic("conf-202"), 2 + (W - 4 - 120 * z) // 2, 2 + (H - 4 - 72 * z) // 2, zoom=z)
        if a.set["pip"] and a.mine and main is not a.mine:              # a quarter of the size, at the lower right
            k = (W - 4) // 4, (H - 4) // 4
            x, y = W - 2 - k[0], H - 2 - k[1]
            fill(cr, x - 1, y - 1, k[0] + 1, k[1] + 1, HILIGHT)
            paint(cr, a.mine, x, y, k[0], k[1], a.set["mirror"])
        return True

    # ---------------------------------------------------------------- what is shown now
    def fill_history(self):
        t = self.entry.get_text()
        self.combo.remove_all()
        for h in self.app.set["history"]:
            self.combo.append_text(h)
        self.entry.set_text(t)

    def combo_look(self, typing):
        """in a call the field shows the other one's name in yellow on black, until somebody types"""
        c, a = self.combo.get_style_context(), self.app
        p = next(iter(a.phone.parties.values()), None)
        on = bool(p) and not typing
        (c.add_class if on else c.remove_class)("nm-call")
        if on:
            self.entry.set_text(a.name_of(p.id) if p.id in a.phone.people else p.call.name)
        elif self.shown_name:
            self.entry.set_text("")
        self.shown_name = on
        return False

    shown_name = False

    def refresh(self):
        a = self.app
        ph, s = a.phone, a.set
        n, call = len(ph.parties), ph.in_call()
        self.set_title(S(301) + (S(402) if not call else S(403) if n == 1 else S(401, n)))
        self.b["end"].set_sensitive(bool(call or ph.dialing))
        self.item("Hang Up", on=bool(call or ph.dialing))
        self.mb.items["Exit and Activate Remote Desktop Sharing"].set_visible(bool(store.rds().get("on")))
        self.item("Host Meeting...", on=not call)
        self.item("Meeting Properties...", on=bool(call))
        self.item("Do Not Disturb", ph.dnd)
        self.item("Automatically Accept Calls", ph.auto)
        self.item("Audio Tuning Wizard...", on=not call)
        secure, cam = ph.secure_now(), a.media.has_camera() if not s["dataonly"] else False
        may_send = cam and not (call and not (ph.av and ph.av.video))
        self.b["video"].set_sensitive(may_send)
        self.b["video"].show_face(int(a.video_on()), S(1619 if a.video_on() else 1608))
        self.b["pip"].set_sensitive(cam)
        self.item("Send", a.video_on(), may_send)
        self.item("Receive", a.media.receiving if ph.av else s["recv_video"], not (call and not (ph.av and ph.av.video)))
        self.item("Picture-in-Picture", s["pip"], cam)
        self.item("My Video (New Window)", bool(a.preview), cam or bool(a.preview))
        self.item("Dial Pad", s["dialpad"])
        self.item("Compact", s["compact"])
        self.item("Window Size", on=not s["dataonly"] and not s["dialpad"])
        rows = [("me", s.name, 0)] + [(i, p["name"], 1) for i, p in ph.people.items()] if call else []
        sel = self.names.get_selection().get_selected()
        keep = sel[0][sel[1]][2] if sel[1] else None
        self.store.clear()
        for i, name, k in rows:
            it = self.store.append([small("conf-175", k), name, i])
            if i == keep:
                self.names.get_selection().select_iter(it)
        if self.shown_name or not self.entry.has_focus() or not self.entry.get_text():
            self.combo_look(self.entry.has_focus() and not n)
        text, icon = a.note or ("", None)
        if not text:
            text, icon = (S(608), 608) if not call else (S(611), 611) if secure else (S(607), 607)
        self.status.say(text)
        pics = [("st-%s" % (icon or 608), 0), ("st-613" if ph.dnd else "st-185", 0)]
        if a.media.cam:
            pics.insert(0, ("conf-175", 24))                            # the camera is on
        self.status.set_pics(pics)
        if a.icon:
            a.icon.set_tooltip_text("NetMeeting" + (" - the camera is on" if a.media.cam else ""))

    def pip(self):
        self.mb.items["Picture-in-Picture"].set_active(not self.app.set["pip"])

    def find(self):
        got = dialogs.find_someone(self.app)
        if got:
            err = self.app.place(got[0], got[1])
            if err:
                tell(self, S(err, got[0]))

    def call(self):
        """the text of the field when that is an address, else the dialog"""
        a = self.app
        if a.phone.dialing:
            return tell(self, S(321, a.phone.dialing["text"]), "info")
        t = "" if self.shown_name else self.entry.get_text().strip()
        if not t or address(t)[3] and not re.fullmatch(r"[\d\s().+*#-]+", t):
            return dialogs.place_a_call(a, t)
        err = a.place(t)
        if err:
            tell(self, S(err, t))

    def touch(self, k):
        """a tone in a call, else a digit of the number"""
        a = self.app
        if a.phone.av:
            a.phone.touchtone(k)
        else:
            self.entry.set_text(clean((self.entry.get_text() if not self.shown_name else "") + k, 60))
            a.say(self.entry.get_text())

    def keys(self, _w, ev):
        """the shortcuts that have no menu entry"""
        c = ev.state & Gtk.accelerator_get_default_mod_mask()
        k = Gdk.keyval_name(ev.keyval) or ""
        if c == Gdk.ModifierType.CONTROL_MASK and k.lower() == "m":
            self.app.mute(mic=not self.app.media.mute_mic)
        elif c == Gdk.ModifierType.CONTROL_MASK and k.lower() == "k":
            self.app.mute(spk=not self.app.media.mute_spk)
        elif c == Gdk.ModifierType.CONTROL_MASK and (k.isdigit() or k.startswith("KP_") and k[3:].isdigit()):
            self.touch(k[-1])
        elif self.app.set["dialpad"] and not c and Gdk.keyval_to_unicode(ev.keyval) and chr(Gdk.keyval_to_unicode(ev.keyval)) in KEYS:
            self.touch(chr(Gdk.keyval_to_unicode(ev.keyval)))
        else:
            return False
        return True


# ---------------------------------------------------------------- the program
def owned(name):
    from gi.repository import Gio
    try:
        return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (name,)), None,
                                                              Gio.DBusCallFlags.NONE, 2000).unpack()[0]
    except GLib.Error:
        return False


def main(argv):
    from gi.repository import Gio
    GLib.set_prgname("conf")
    ui.install_css(ui.CSS)
    w2kdlg()
    if owned(RDS_BUSY):                                                 # somebody works on this computer from elsewhere
        d = ui.nm_dialog(None, 250, closers=(1181, 1182))
        d.show_all()
        r = d.run()
        d.destroy()
        if r != 1181:
            return 0
    g = Gtk.Application(application_id=NAME, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    st = {}

    def command(_g, cl):
        args = [x for x in cl.get_arguments()[1:]]
        back = any(x.lower() in ("/background", "-background") for x in args)
        what = next((x for x in args if not x.startswith(("/b", "-"))), "")
        if "app" not in st:
            s = store.Settings()
            if not s["ready"]:
                if back:
                    return 0
                from .wizard import first_run
                g.hold()
                try:
                    if not first_run(s):
                        return 0
                finally:
                    g.release()
            a = App(g, s)
            if not a.begin():
                return 1
            st["app"] = a
            g.hold()
        a = st["app"]
        if not (back and a.set["background"]):
            a.show()
        if what:
            GLib.idle_add(lambda: start_call(a, what, cl.get_cwd()) and False)
        return 0
    g.connect("command-line", command)
    r = g.run(argv)
    return r


def start_call(app, what, cwd):
    """a SpeedDial, or a callto: address of a Web page: the dialog opens with it, the call is the user's click"""
    if what.lower().startswith(("callto:", "sip:", "sips:")):
        from urllib.parse import unquote
        t = unquote(re.sub(r"^\w+:(//)?", "", what)).split("?")[0]
        t = re.split(r"\+(?:type|gateway|gatekeeper|securestatus|phone)=", t, flags=re.I)[0]          # "+type=directory" of old Web pages; +49... and a+b@c stay
        dialogs.place_a_call(app, clean(t, 200).rstrip("/"))
    else:
        p = os.path.join(cwd or "/", what)
        if p.lower().endswith(".nmw"):
            app.open_tool("wb")
            return app.tools["wb"].load(p) if "wb" in app.tools else None
        x = store.read_cnf(p)
        if x:
            dialogs.place_a_call(app, x["address"])
        else:
            tell(app.win, S(806))
