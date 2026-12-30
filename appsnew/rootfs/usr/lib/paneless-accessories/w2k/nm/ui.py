"""What NetMeeting's windows have in common: its texts, its bitmap buttons, its wizards, message boxes from its own templates."""
import os
import re

import cairo

from ..common import (FACE, HILIGHT, SHADOW, WINDOW, Gdk, GLib, Gtk, Pango, edge, fill, focus_rect, install_css, message, sunken)  # noqa: F401
from ..res import blit, dialog, w2kdlg
import paneless_a11y as a11y  # noqa: E402

SHARE = os.environ.get("PANELESS_NM_SHARE", "/usr/share/paneless/netmeeting")
ICON = "paneless-netmeeting"
OK, CANCEL = Gtk.ResponseType.OK, Gtk.ResponseType.CANCEL
CSS = b""".nm-name entry, .nm-name entry:focus { font-family: Arial; font-weight: bold; font-size: 9pt; }
.nm-call entry, .nm-call entry:focus { background-color: #000000; color: #ffff99; box-shadow: inset 1px 1px #808080, inset 2px 2px #404040; }
.nm-list { border: none; box-shadow: none; }
button.w2k-pagebutton { min-width: 0; min-height: 0; padding: 0; }"""
_pics = {}


def S(n, *a, m="conf"):
    """text n of a module; what comes from other people goes in as it is, never as a format"""
    t, a = w2kdlg().S(m, n), list(a)
    return re.sub(r"%(?:\d|[sd])", lambda _m: str(a.pop(0)) if a else "", t).replace("\r", "")


def pic(name):
    if name not in _pics:
        try:
            _pics[name] = cairo.ImageSurface.create_from_png(os.path.join(SHARE, name + ".png"))
        except (OSError, cairo.Error):
            _pics[name] = None
    return _pics[name]


def small(strip, i, w=16, h=16):
    """one picture of a strip as an image for lists and labels, sharp at 2x"""
    k = (strip, i, w)
    if k not in _pics:
        f = Gdk.Screen.get_default().get_monitor_scale_factor(0) if Gdk.Screen.get_default() else 1
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * f, h * f)
        cr = cairo.Context(s)
        blit(cr, pic(strip), 0, 0, w * i, 0, w, h, f)
        s.set_device_scale(f, f)
        _pics[k] = s
    return _pics[k]


def ask(parent, title, text, yes="_Yes", no="_No", kind="warning"):
    return message(parent, title, text, kind, (yes, no)) == yes


def tell(parent, text, kind="warning", title=None):
    message(parent, title or S(301), text, kind)


def nm_dialog(parent, dlg, title=None, closers=(), m="conf", custom=None):
    """a dialog from one of the templates; mouse and keyboard as in the others of this system"""
    d = dialog(parent, m, dlg, title=title, custom=custom, closers=closers)
    for i, w in d.page.w.items():                                     # ES_MULTILINE read-only boxes are for reading
        if isinstance(w, Gtk.TextView):
            w.set_accepts_tab(False)
    stock(d.page)
    return d


def stock(page):
    """#32514 to #32517, the system's own signs in templates"""
    from cplbase import icon
    for c in page.ctrls:
        if c.cls == "STATIC" and c.text in ("#32513", "#32514", "#32515", "#32516"):
            for w in page.get_children():
                if isinstance(w, Gtk.Image) and getattr(w, "_w2k_rect", (None,))[:2] == c.px()[:2]:
                    page.remove(w)
            img = icon({"#32513": "dialog-error", "#32514": "dialog-question", "#32515": "dialog-warning", "#32516": "dialog-information"}[c.text], 32)
            img._w2k_rect = c.px()[:2] + (32, 32)
            page.put(img, *c.px()[:2])


def ask_once(parent, settings, key, text, title=None, cancel=True):
    """dialog 154: "Don't show me this message again". False: Cancel"""
    if key in settings["dismissed"]:
        return True
    d = nm_dialog(parent, 154, title)
    p = d.page
    lay = d.create_pango_layout(text)
    lay.set_width(339 * Pango.SCALE)
    h = max(13, lay.get_pixel_size()[1])
    p.w[1055].set_line_wrap(True)
    p.w[1055].set_max_width_chars(1)
    p.text(1055, text)
    p.move_ctrl(1055, w=339, h=h)
    more = max(0, h - 26)
    for i in (1, 2, 1054):
        p.move_ctrl(i, y=p.outer[i]._w2k_rect[1] + more)
    p.make_lower(-more)
    from cplbase import icon
    img = icon("dialog-information", 32)
    img._w2k_rect = p.ctrl[1056].px()[:2] + (32, 32)
    p.put(img, *img._w2k_rect[:2])
    if not cancel:
        p.hide(2)
        p.move_ctrl(1, x=(p.get_size_request()[0] - 75) // 2)
    d.show_all()
    r = d.run()
    if p.check(1054) and r == OK:
        settings["dismissed"] = settings["dismissed"] + [key]
        settings.save()
    d.destroy()
    return r == OK


class Strip(Gtk.DrawingArea):
    """a button that is a bitmap: rows normal, pressed, under the mouse, greyed; a column for each face it can show"""

    def __init__(self, name, w, h, tip, cb, cols=1, face=0):
        super().__init__()
        a11y.live(self, lambda: ('push button', self.get_accessible().get_name() or self.get_tooltip_text() or '', 'pf' + ('F' if self.has_focus() else '')), lambda: self.cb and self.cb())
        self.name, self.bw, self.bh, self.cb, self.col, self.cols, self.face = name, w, h, cb, 0, cols, face
        self.down = self.over = False
        self.set_size_request(w, h)
        self.set_tooltip_text(tip)
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("draw", self._draw)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", self._release)
        self.connect("enter-notify-event", lambda *_: self._over(True))
        self.connect("leave-notify-event", lambda *_: self._over(False))
        self.connect("key-press-event", self._key)
        for s in ("notify::sensitive", "focus-in-event", "focus-out-event", "state-flags-changed"):
            self.connect(s, lambda *_: self.queue_draw() or False)
        self.get_accessible().set_name(tip)

    def show_face(self, col, tip=None):
        self.col = col
        if tip:
            self.set_tooltip_text(tip)
            self.get_accessible().set_name(tip)
        self.queue_draw()

    def _draw(self, _w, cr):
        s = pic(self.name)
        rows = s.get_height() // self.bh if s else 1
        on = self.is_sensitive()
        row = 3 if not on and rows > 3 else 1 if self.down and self.over else 2 if self.over and on else 0
        blit(cr, s, 0, 0, self.col * self.bw, row * self.bh, self.bw, self.bh)
        if self.has_visible_focus():
            focus_rect(cr, 8, 8, self.bw - 17, self.bh - 17)
        return True

    def _over(self, on):
        self.over = on
        self.queue_draw()
        return False

    def _press(self, _w, ev):
        if ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS:
            self.down = self.over = True
            self.queue_draw()
        return True

    def _release(self, _w, ev):
        hit, self.down = self.down and self.over and ev.button == 1, False
        self.queue_draw()
        if hit:
            self.cb()
        return True

    def _key(self, _w, ev):
        if ev.keyval in (Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.cb()
            return True
        return False


class Fixed(Gtk.Fixed):
    """places given in pixels, whatever size GTK would like"""

    def at(self, w, x, y, ww=None, h=None):
        if ww is not None:
            w.set_size_request(ww, h)
            w._rect = (x, y, ww, h)
        self.put(w, x, y)
        return w

    def do_size_allocate(self, a):
        Gtk.Fixed.do_size_allocate(self, a)
        for w in self.get_children():
            r = getattr(w, "_rect", None)
            if r and w.get_visible():
                b = Gdk.Rectangle()
                b.x, b.y, b.width, b.height = a.x + r[0], a.y + r[1], r[2], r[3]
                w.size_allocate(b)


class Status(Gtk.DrawingArea):
    """a status bar: a text, further panes, small pictures at the right"""

    def __init__(self, panes=(), grip=False):
        super().__init__()
        a11y.text(self, lambda: self.over or ', '.join(t for t in [self.text] + self.more if t))
        self.text, self.panes, self.pics, self.more, self.grip = "", list(panes), [], [""] * len(panes), grip
        self.over = None
        self.set_size_request(-1, 20)
        self.connect("draw", self._draw)

    def say(self, text, i=None):
        if i is None:
            self.text = text
        else:
            self.more[i] = text
        self.queue_draw()

    def show_help(self, text):
        """a menu's line while the mouse is on it"""
        self.over = text
        self.queue_draw()

    def set_pics(self, pics):
        self.pics = pics
        self.queue_draw()

    def _draw(self, _w, cr):
        from ..common import draw_text, thin_sunken
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        if self.over is not None:
            draw_text(cr, self, self.over, 4, 3, h=H - 4)
            return True
        right = len(self.pics) * 20 + (6 if self.pics else 0) + (13 if self.grip and self.pics else 0)
        x = 0
        w0 = W - sum(self.panes) - right - (2 if self.pics else 0)
        parts = [(w0, self.text)] + list(zip(self.panes, self.more))
        for w, t in parts:
            thin_sunken(cr, x, 2, w - 2 if x + w < W else w, H - 2)
            cr.save()
            cr.rectangle(x + 2, 3, w - 6, H - 4)
            cr.clip()
            draw_text(cr, self, t, x + 3, 2, h=H - 2)
            cr.restore()
            x += w
        if self.pics:
            thin_sunken(cr, x, 2, W - x, H - 2)
            for i, (strip, n) in enumerate(self.pics):
                blit(cr, pic(strip), x + 4 + 20 * i, 3, 16 * n, 0, 16, 16)
        if self.grip:
            for k in range(3):
                for d, c in ((0, HILIGHT), (1, SHADOW), (2, SHADOW)):
                    cr.set_source_rgb(*c)
                    for j in range(12 - 4 * k - d):
                        cr.rectangle(W - 12 + 4 * k + d + j, H - 1 - j, 1, 1)
                    cr.fill()
        return True


def menu_help(builder, status, ids, m="conf"):
    """the status bar explains what the mouse or the arrow keys stand on. ids: {label: string number}"""
    for label, n in ids.items():
        it = builder.items.get(label)
        if it:
            it.connect("select", lambda _i, n=n: status.show_help(S(n, m=m)))
            it.connect("deselect", lambda _i: status.show_help(None))


def tool_window(title, icon, resizable=True):
    w = Gtk.Window(title=title)
    w.set_icon_name(icon)
    w.set_resizable(resizable)
    return w


def choose(parent, title, save=False, folder=False, name="", types=(), start=None, many=False):
    """Open, Save As and Browse, as everywhere on this system. types: [("text", "*.a;*.b")]"""
    d = Gtk.FileChooserDialog(title=title, transient_for=parent, action=Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
    d.add_button("Cancel", CANCEL)
    d.add_button("OK" if folder else "Save" if save else "Open", OK)
    d.set_default_response(OK)
    d.set_select_multiple(many)
    for t, pats in types:
        f = Gtk.FileFilter()
        f.set_name(t)
        for p in pats.split(";"):
            for q in {p, p.lower()}:
                f.add_pattern("*" if q == "*.*" else q)
        d.add_filter(f)
    if start and os.path.isdir(start):
        d.set_current_folder(start)
    if save:
        d.set_do_overwrite_confirmation(True)
        d.set_current_name(name)
    r, got = d.run(), d.get_filenames()
    d.destroy()
    return (got if many else got[0]) if r == OK and got else [] if many else None


def types(text):
    """"A|*.a|B|*.b||" of a resource"""
    a = text.rstrip("|").split("|")
    return list(zip(a[::2], a[1::2]))


# ---------------------------------------------------------------- wizards
class Page:
    """one page: build(wizard) -> DlgPage; next(wizard) -> False to stay; skip(wizard) -> True: not now"""

    def __init__(self, dlg, build=None, leave=None, skip=None, shown=None, m="conf"):
        self.dlg, self.build, self.leave, self.skip, self.shown, self.m = dlg, build, leave, skip, shown, m


class Wizard(Gtk.Dialog):
    def __init__(self, parent, title, pages, last="Finish"):
        super().__init__(title=title, transient_for=parent, modal=True)
        self.set_icon_name(ICON)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("realize", lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.pages, self.i, self.back_to, self.page, self.done = pages, -1, [], None, False
        self.f = f = Fixed()
        f.set_size_request(439, 302)
        f.get_style_context().add_class("w2k-mssans")
        a = self.get_content_area()
        a.set_border_width(0)
        a.pack_start(f, False, False, 0)
        self.connect("show", lambda w: w.get_action_area().hide())
        f.connect("draw", lambda _w, cr: (fill(cr, 10, 254, 419, 1, SHADOW), fill(cr, 10, 255, 419, 1, HILIGHT)) and False)
        self.b_back, self.b_next, self.b_cancel = (Gtk.Button.new_with_mnemonic(t) for t in ("< _Back", "_Next >", "Cancel"))
        for b, x, cb in ((self.b_back, 196, self.back), (self.b_next, 271, self.next), (self.b_cancel, 356, lambda: self.response(CANCEL))):
            b.get_style_context().add_class("paneless-button")
            b.connect("clicked", lambda _b, cb=cb: cb())
            b.set_can_default(True)
            f.at(b, x, 267, 75, 24)
        w2kdlg()
        self.title0 = title
        self.connect("key-press-event", self._key)
        self.connect("destroy", lambda *_: self._left())
        self.next()

    def _key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.response(CANCEL)
            return True
        return False

    def _left(self):
        if self.page is not None and getattr(self.page, "on_leave", None):
            self.page.on_leave()
            self.page.on_leave = None

    def _go(self, i):
        self._left()
        if self.page is not None:
            self.f.remove(self.page)
        self.i, d = i, self.pages[i]
        self.page = p = w2kdlg().DlgPage(d.m, d.dlg)
        for c in p.ctrls:                                               # the picture at the left is SS_BITMAP #10
            if c.cls == "STATIC" and c.style & 0x1F == 0xE and c.text == "#10":
                old = p.outer.get(c.id)
                da = Gtk.DrawingArea()
                da._w2k_rect = (0, 0, 121, 227)
                da.connect("draw", lambda _w, cr: (blit(cr, pic("conf-10"), 0, 0), edge(cr, 0, 0, 121, 227, SHADOW, HILIGHT)) and False)
                if old:
                    p.remove(old)
                p.put(da, 0, 0)
        if d.build:
            d.build(self, p)
        if p.title.strip().endswith("Wizard"):                          # the audio pages of the first start have their own name
            self.set_title(p.title.strip())
        else:
            self.set_title(self.title0)
        self.f.at(p, 10, 10)
        for _i, w in p.w.items():
            if isinstance(w, Gtk.Entry):
                w.set_activates_default(True)
        p.show_all()
        self.b_back.set_sensitive(bool(self.back_to))
        self.b_back.set_label("< _Back")                                # GTK forgets the underlined letter of a greyed button
        self.b_next.set_label("Finish" if self._after(i) is None else "_Next >")
        self.b_next.set_use_underline(True)
        self.b_next.set_sensitive(True)
        self.b_next.grab_default()
        if not p.child_focus(Gtk.DirectionType.TAB_FORWARD):
            self.b_next.grab_focus()
        if d.shown:
            d.shown(self, p)

    def _after(self, i):
        i += 1
        while i < len(self.pages) and self.pages[i].skip and self.pages[i].skip(self):
            i += 1
        return i if i < len(self.pages) else None

    def next(self):
        d = self.pages[self.i] if self.i >= 0 else None
        if d and d.leave and d.leave(self, self.page) is False:
            return
        n = self._after(self.i)
        if n is None:
            self.done = True
            return self.response(OK)
        if self.i >= 0:
            self.back_to.append(self.i)
        self._go(n)

    def back(self):
        if self.back_to:
            self._go(self.back_to.pop())

    def go(self):
        """True: finished"""
        self.show_all()
        self.b_back.set_sensitive(bool(self.back_to))
        self.run()
        self.destroy()
        return self.done


class Bar(Gtk.DrawingArea):
    """the thin level bar of the Audio Tuning Wizard and of the volume controls"""

    def __init__(self, black=False):
        super().__init__()
        a11y.live(self, lambda: ('progress bar', 'Level', ''))
        self.v, self.rim = 0, ((0, 0, 0),) * 2 if black else (SHADOW, HILIGHT)
        self.connect("draw", self._draw)

    def level(self, v):
        self.v = max(v, self.v - 12)
        self.queue_draw()

    def _draw(self, _w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        edge(cr, 0, 0, W, H, *self.rim)
        n = int((W - 2) * self.v / 100)
        for a, b, c in ((0, .6, (0, 1, 0)), (.6, .85, (1, 1, 0)), (.85, 1, (1, 0, 0))):
            x0, x1 = int((W - 2) * a), min(n, int((W - 2) * b))
            if x1 > x0:
                fill(cr, 1 + x0, 1, x1 - x0, H - 2, c)
        return True
