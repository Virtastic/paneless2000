"""Sharing (nmas.dll): the window with what can be shared, the sign that something is shared, and the windows with what others share."""
import io
import os
import time

import cairo

from .sharer import Sharer
from .store import clean
from .tool import Tool
from .ui import Gdk, GLib, Gtk, S, Status, menu_help, nm_dialog, tool_window, w2kdlg
from .wbdoc import png_size
from ..common import MenuBuilder, about, help_topics

A = {"m": "nmas"}
LARGEST, ALL = 34 << 20, 48 << 20                                       # points of one shared screen, of all together


def notice(parent, title, text):
    d = nm_dialog(parent, 101, S(title, **A), m="nmas")
    d.page.text(50, text)
    d.show_all()
    d.run()
    d.destroy()


class Question:
    """dialog 102: Accept or Reject. Does not take the keyboard away, and goes with the call"""

    def __init__(self, parent, title, text, answer):
        self.answer = answer
        p = w2kdlg().DlgPage("nmas", 102)
        w = self.win = Gtk.Window(title=title)
        w.set_icon_name("paneless-nm-share")
        w.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        w.set_resizable(False)
        w.set_keep_above(True)
        w.set_focus_on_map(False)
        w.set_position(Gtk.WindowPosition.CENTER)
        w.get_style_context().add_class("paneless-no-letter-keys")
        w.add(p)
        from .ui import stock
        stock(p)
        p.text(50, text)
        p.w[50].set_line_wrap(True)
        p.click(1, lambda: self.end(True))
        p.click(2, lambda: self.end(False))
        w.connect("delete-event", lambda *_: self.end(False) or True)
        w.connect("key-press-event", lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (self.end(False) or True))
        w.show_all()
        p.w[2].grab_focus()

    def end(self, yes=None):
        if self.win:
            self.win.destroy()
            self.win = None
            if yes is not None:
                self.answer(yes)


class Sign:
    """always there, always on top while something is shared: what, who controls it, and a button that ends it"""

    def __init__(self, stop, label="Unshare All"):
        w = self.win = Gtk.Window(type=Gtk.WindowType.POPUP)
        w.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
        f = Gtk.Frame(shadow_type=Gtk.ShadowType.OUT)
        b = Gtk.Box(spacing=5)
        b.set_border_width(3)
        i = Gtk.Image.new_from_icon_name("paneless-nm-shared", Gtk.IconSize.MENU)
        i.set_pixel_size(16)
        self.label = Gtk.Label()
        self.button = Gtk.Button.new_with_label(label)
        self.button.connect("clicked", lambda *_: stop())
        for x in (i, self.label, self.button):
            b.pack_start(x, False, False, 0)
        f.add(b)
        w.add(f)
        t = self.tag = Gtk.Window(type=Gtk.WindowType.POPUP)            # the box with the initials beside the pointer
        t.set_type_hint(Gdk.WindowTypeHint.TOOLTIP)
        self.initials = Gtk.Label()
        g = Gtk.Frame(shadow_type=Gtk.ShadowType.OUT)
        g.add(self.initials)
        t.add(g)
        t.connect("realize", lambda x: x.input_shape_combine_region(cairo.Region()))
        self.timer = GLib.timeout_add(1500, self.up)

    def up(self):
        if self.win.get_visible() and self.win.get_window():
            self.win.get_window().raise_()
        return True

    def show(self, text, who):
        self.label.set_text(text)
        self.win.show_all()
        self.win.resize(1, 1)
        g = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        r = g.get_geometry()
        self.win.move(r.x + (r.width - self.win.get_preferred_width()[1]) // 2, r.y)
        if who:
            self.initials.set_text("".join(x[0] for x in who.split()[:3]).upper())
            self.tag.show_all()
        else:
            self.tag.hide()

    def pointer(self, x, y):
        if self.tag.get_visible() and x >= 0:
            f = self.win.get_scale_factor()
            self.tag.move(x // f + 14, y // f + 18)

    def end(self):
        GLib.source_remove(self.timer)
        self.win.destroy()
        self.tag.destroy()


# ---------------------------------------------------------------- what somebody else shares
class View:
    def __init__(self, tool, who, name):
        self.tool, self.app, self.who, self.name = tool, tool.app, who, name
        self.w = self.h = 0
        self.surf, self.wins, self.desktop, self.allow, self.master, self.asking = None, [], False, False, None, False
        self.ptr, self.shape, self.hot, self.keys, self.full, self.next, self.timer = (-1, -1), None, (0, 0), {}, False, None, 0
        w = self.win = tool_window("", "paneless-nm-share")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        w.add(box)
        mb = self.mb = MenuBuilder(w)
        self.bar = mb.build([
            ("_Control", [("_Request Control", None, self.request), ("sub", "_Forward Control", []), ("Send _Ctrl+Alt+Del", None, self.cad)]),
            ("_View", [("check", "_Status Bar", None, lambda on: self.status.set_visible(on), True), ("check", "_Window Bar", None, lambda on: self.tabs.set_visible(on), True), "-",
                       ("_Full Screen", None, self.fullscreen)]),
            ("_Window", []), ("_Help", [("_Help Topics", None, lambda: help_topics(w, "nmas")), "-", ("_About Sharing", None, lambda: about(w, "Sharing", "paneless-nm-share"))])])
        mb.items["Full Screen"].get_child().set_accel(*Gtk.accelerator_parse("<Alt>Return"))
        box.pack_start(self.bar, False, False, 0)
        a = self.area = Gtk.DrawingArea()
        a.set_can_focus(True)
        a.set_halign(Gtk.Align.START)
        a.set_valign(Gtk.Align.START)
        E = Gdk.EventMask
        a.add_events(E.BUTTON_PRESS_MASK | E.BUTTON_RELEASE_MASK | E.POINTER_MOTION_MASK | E.SCROLL_MASK | E.SMOOTH_SCROLL_MASK)
        a.connect("draw", self.draw)
        a.connect("button-press-event", self.button)
        a.connect("button-release-event", self.button)
        a.connect("motion-notify-event", self.motion)
        a.connect("scroll-event", self.scroll)
        self.sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.sw.add(a)
        box.pack_start(self.sw, True, True, 0)
        self.tabs = Gtk.Box()
        box.pack_start(self.tabs, False, False, 0)
        self.status = Status(grip=True)
        box.pack_start(self.status, False, False, 0)
        w.connect("key-press-event", self.key)
        w.connect("key-release-event", self.key)
        w.connect("focus-out-event", lambda *_: self.keys_up() or False)
        w.connect("delete-event", lambda *_: self.leave() or True)
        menu_help(mb, self.status, {"Control": 400, "View": 401, "Window": 402, "Help": 403, "Request Control": 601, "Forward Control": 404, "Send Ctrl+Alt+Del": 604, "Status Bar": 605, "Window Bar": 606,
                                    "Full Screen": 607, "Help Topics": 608, "About Sharing": 609}, "nmas")
        self.restore, self.took = None, -99                             # took: when we clicked Accept to an offered control
        self.closed_by_user = False

    def leave(self):
        """closing it is only not looking: it comes back from the Window list of Sharing, or when something is shared anew"""
        self.release()
        self.closed_by_user = True
        self.win.hide()

    def say(self, k, **more):
        self.app.phone.say(dict({"t": "share", "k": k}, **more), to=self.who)

    def mine(self):
        return self.master == self.app.phone.conf.id

    def release(self):
        """our mouse and keyboard are our own again, at once and not only when the other side agrees"""
        if self.mine():
            self.keys_up()
            self.say("rel")
            self.master, self.took = None, -99
            self.cursor()
            self.look()

    def given(self):
        """the other side says that we control it. True when that is what we wanted: we have it already, have asked for it, have just accepted it, or have
        called its Remote Desktop Sharing with the password (then once, at the beginning)"""
        if self.app.phone.desk(self.who):
            self.took = time.monotonic()
        return self.mine() or self.asking or time.monotonic() - self.took < 15

    # -- pictures
    def message(self, h, blob):
        k = h["k"]
        if k == "wins":
            w, h_, rows = h["w"], h["h"], h["wins"]
            if type(w) is not int or type(h_) is not int or not (0 < w <= 16384 and 0 < h_ <= 16384 and w * h_ <= LARGEST):
                return
            new = (w, h_) != (self.w, self.h)
            if new and w * h_ + sum(v.w * v.h for v in self.tool.views.values() if v is not self) > ALL:
                return
            if new:
                self.w, self.h = w, h_
                self.surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h_)
            self.wins = [(int(r[0]), int(r[1]), int(r[2]), int(r[3]), clean(r[4], 200), int(r[5])) for r in rows[:60]]
            self.desktop = bool(h["desktop"])
            if new:
                self.size()
            if not self.win.get_visible() and not self.closed_by_user:
                self.win.set_focus_on_map(False)                        # the keyboard stays where it is: it could belong to the others here
                self.win.show_all()
                self.area.grab_focus()
            self.look()
            self.area.queue_draw()
        elif k == "tile" and self.surf:
            x, y = h["x"], h["y"]
            tw, th = png_size(blob)
            if type(x) is not int or type(y) is not int or x < 0 or y < 0 or x + tw > self.w or y + th > self.h or th > 256:
                return
            t = cairo.ImageSurface.create_from_png(io.BytesIO(blob))
            cr = cairo.Context(self.surf)
            cr.set_source_surface(t, x, y)
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.rectangle(x, y, tw, th)
            cr.fill()
            z = self.zoom()
            self.area.queue_draw_area(int(x * z), int(y * z), int(tw * z) + 2, int(th * z) + 2)
        elif k == "end":
            self.say("ack")
        elif k == "shape":
            if len(blob) < 100000 and max(png_size(blob)) <= 128:
                self.shape, self.hot = cairo.ImageSurface.create_from_png(io.BytesIO(blob)), (min(127, max(0, int(h["hx"]))), min(127, max(0, int(h["hy"]))))
                self.cursor()
                self.area.queue_draw()
        elif k == "ptr":
            self.ptr = (int(h["x"]), int(h["y"]))
            if not self.mine():
                self.area.queue_draw()
        elif k == "state":
            was = self.mine()
            f = 2 if h.get("scale") == 2 else 1
            if f != self.f:
                self.f = f
                if self.w:
                    self.size()
            to = h["who"] if isinstance(h["who"], str) else None
            if to == self.app.phone.conf.id and not self.given():
                self.say("rel")                                         # nobody hands us a control that we have not asked for: our keys would go there
                to = None
            self.desktop, self.allow, self.master = bool(h["desktop"]), bool(h["allow"]), to
            if self.master:
                self.asking = False
            if was and not self.mine():
                self.keys = {}
            if self.mine() and not was and self.w:
                if time.monotonic() - self.took < 5:                    # the click on Accept was just now. Else whoever types somewhere goes on there
                    self.win.show()
                    self.win.present()
                self.area.grab_focus()
            if self.mine():
                self.took = -99
            self.cursor()
            self.look()
            self.area.queue_draw()
        elif k in ("no", "busy", "off"):
            if self.asking:
                self.asking = False
                self.look()
                notice(self.win, 200, S({"no": 203, "busy": 202, "off": 204}[k], self.name, **A))
        elif k in ("grant", "fwded"):
            what = S(118 if self.desktop else 120, **A)
            if k == "grant":
                q = Question(self.win, S(252, **A), S(253, self.name, what, **A), self.take)
            else:
                q = Question(self.win, S(256, **A), S(257, clean(h.get("name", "")), self.name, what, **A), self.take)
            self.tool.ask(("grant", self.who), q)

    f = 1

    def take(self, yes):
        """the answer to an offered control"""
        if yes:
            self.took = time.monotonic()
        self.say("take" if yes else "notake")

    def zoom(self):
        """what is one point large there is one point large here, whatever the two screens are made of"""
        return 1 / self.f

    def size(self):
        W, H = int(self.w * self.zoom()), int(self.h * self.zoom())
        self.area.set_size_request(W, H)
        g = Gdk.Display.get_default().get_monitor(0).get_workarea()
        self.win.set_default_size(min(W + 24, g.width * 3 // 4), min(H + 90, g.height * 3 // 4))

    def draw(self, w, cr):
        z = self.zoom()
        cr.set_source_rgb(.5, .5, .5)
        cr.paint()
        if not self.surf:
            return True
        cr.save()
        for x, y, ww, h, *_ in self.wins:
            cr.rectangle(x * z, y * z, ww * z, h * z)
        cr.clip()
        cr.scale(z, z)
        cr.set_source_surface(self.surf, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST if w.get_scale_factor() >= self.f else cairo.FILTER_GOOD)
        cr.paint()
        cr.restore()
        if self.shape and not self.mine() and self.ptr[0] >= 0:
            cr.scale(z, z)
            cr.set_source_surface(self.shape, self.ptr[0] - self.hot[0], self.ptr[1] - self.hot[1])
            cr.paint()
        return True

    def cursor(self):
        g = self.area.get_window()
        if g:
            g.set_cursor(Gdk.Cursor.new_from_surface(g.get_display(), self.shape, *self.hot) if self.mine() and self.shape and self.hot[0] < self.shape.get_width() and self.hot[1] < self.shape.get_height() else None)

    # -- title, menus, window bar
    def look(self):
        more = ""
        if self.master:
            more = S(104, self.app.set.name if self.mine() else self.app.name_of(self.master), **A)
        elif self.allow:
            more = S(103, **A)
        self.win.set_title(S(102 if self.desktop else 101, self.name, more, **A))
        it = self.mb.items
        r = it["Request Control"]
        r.set_label(S(113 if self.mine() else 112 if self.asking else 111, **A).replace("&", "_"))
        r.set_use_underline(True)
        r.set_sensitive(self.mine() or self.asking or self.allow)
        others = [(i, p["name"]) for i, p in self.app.phone.conf.people.items() if i != self.who]
        self.fill(it["Forward Control"], [(n, lambda i=i: self.say("fwd", who=i)) for i, n in others])
        it["Forward Control"].set_sensitive(self.mine() and bool(others))
        it["Send Ctrl+Alt+Del"].set_visible(self.desktop)
        it["Send Ctrl+Alt+Del"].set_sensitive(self.mine())
        g = Gdk.Display.get_default().get_monitor(0)
        f = g.get_geometry()
        it["Full Screen"].set_sensitive(self.w * self.zoom() <= f.width and self.h * self.zoom() <= f.height)
        rows = [] if self.desktop else [r for r in reversed(self.wins) if r[4]]
        self.fill(it["Window"], [(r[4], lambda w=r[5]: self.bring(w)) for r in rows] or [(S(116, **A), None)])
        for c in self.tabs.get_children():
            c.destroy()
        for r in rows:
            b = Gtk.Button()
            lab = Gtk.Label(label=r[4], xalign=0)
            lab.set_ellipsize(3)
            lab.set_width_chars(18)
            lab.set_max_width_chars(18)
            b.add(lab)
            b.set_tooltip_text(r[4])
            b.set_can_focus(False)
            b.connect("clicked", lambda _b, w=r[5]: self.bring(w))
            self.tabs.pack_start(b, False, False, 0)
            b.show_all()
        self.status.say(S(150, **A) if self.asking else "")

    def fill(self, top, rows):
        m = Gtk.Menu()
        for t, cb in rows:
            i = Gtk.MenuItem.new_with_label(t)
            i.set_sensitive(bool(cb))
            if cb:
                i.connect("activate", lambda _i, cb=cb: cb())
            m.append(i)
        m.show_all()
        top.set_submenu(m)

    def bring(self, w):
        """to a window: there when we control it, else only our view goes there"""
        if self.mine():
            return self.say("raise", w=w)
        for x, y, _w, _h, _t, i in self.wins:
            if i == w:
                self.sw.get_hadjustment().set_value(x * self.zoom() - 8)
                self.sw.get_vadjustment().set_value(y * self.zoom() - 8)

    def fullscreen(self):
        if self.full:
            self.full = False
            self.win.unfullscreen()
            for w, on in ((self.bar, True), (self.status, self.mb.items["Status Bar"].get_active()), (self.tabs, self.mb.items["Window Bar"].get_active())):
                w.set_visible(on)
            if self.restore:
                self.restore.destroy()
                self.restore = None
            return
        if not self.mb.items["Full Screen"].is_sensitive():
            return
        self.full = True
        for w in (self.bar, self.status, self.tabs):
            w.hide()
        self.win.fullscreen()
        r = self.restore = Gtk.Window(type=Gtk.WindowType.POPUP, transient_for=self.win)
        b = Gtk.Button.new_with_label(S(2, **A))
        b.connect("clicked", lambda *_: self.fullscreen())
        r.add(b)
        r.show_all()
        g = Gdk.Display.get_default().get_monitor(0).get_geometry()
        r.move(g.x + g.width - 90, g.y + 4)

    # -- control
    def request(self):
        if self.mine():
            return self.release()
        self.asking = not self.asking
        self.say("req" if self.asking else "unreq")
        self.look()
        if self.asking:
            n = self.next = object()
            GLib.timeout_add_seconds(60, lambda: self.late(n) and False)

    def late(self, n):
        if self.asking and self.next is n and self.win:
            self.asking = False
            self.say("unreq")
            self.look()
            notice(self.win, 200, S(205, self.name, **A))

    def point(self, ev):
        z = self.zoom()
        return min(self.w - 1, max(0, int(ev.x / z))), min(self.h - 1, max(0, int(ev.y / z)))

    def button(self, _a, ev):
        self.area.grab_focus()
        if self.mine() and ev.type in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.BUTTON_RELEASE) and 1 <= ev.button <= 3:
            x, y = self.point(ev)
            self.flush()
            self.say("mouse", e="down" if ev.type == Gdk.EventType.BUTTON_PRESS else "up", x=x, y=y, b=ev.button)
        return True

    def motion(self, _a, ev):
        if self.mine():
            self.move = self.point(ev)
            if not self.timer:
                self.timer = GLib.timeout_add(30, self.flush)
        return True

    move = None

    def flush(self):
        """not every point of the way: the latest one, thirty times a second"""
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.move and self.mine():
            self.say("mouse", e="move", x=self.move[0], y=self.move[1])
        self.move = None
        return False

    def scroll(self, _a, ev):
        if not self.mine():
            return False
        d = ev.direction
        _ok, dx, dy = ev.get_scroll_deltas()
        b = {Gdk.ScrollDirection.UP: 4, Gdk.ScrollDirection.DOWN: 5, Gdk.ScrollDirection.LEFT: 6, Gdk.ScrollDirection.RIGHT: 7}.get(d)
        self.sum = getattr(self, "sum", 0) + dy if d == Gdk.ScrollDirection.SMOOTH else 0
        if d == Gdk.ScrollDirection.SMOOTH and abs(self.sum) >= 1:
            b, self.sum = 5 if self.sum > 0 else 4, 0
        if b:
            x, y = self.point(ev)
            self.say("mouse", e="down", x=x, y=y, b=b)
        return True

    def key(self, _w, ev):
        down = ev.type == Gdk.EventType.KEY_PRESS
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and ev.state & Gdk.ModifierType.MOD1_MASK:
            if down:
                self.fullscreen()
            return True
        if not self.mine():
            if ev.keyval == Gdk.KEY_Escape and self.full and down:
                self.fullscreen()
                return True
            return False
        s = ev.keyval if down else self.keys.pop(ev.hardware_keycode, 0)
        if down:
            if self.keys.get(ev.hardware_keycode, s) != s:
                self.say("key", s=self.keys[ev.hardware_keycode], d=False)
            self.keys[ev.hardware_keycode] = s
        if s:
            self.say("key", s=s, d=down)
        return True

    def keys_up(self):
        for s in self.keys.values():
            self.say("key", s=s, d=False)
        self.keys = {}

    def cad(self):
        for d in (True, False):
            for s in (Gdk.KEY_Control_L, Gdk.KEY_Alt_L, Gdk.KEY_Delete)[::1 if d else -1]:
                self.say("key", s=s, d=d)

    def end(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.restore:
            self.restore.destroy()
        w, self.win = self.win, None
        self.surf = None
        w.destroy()


# ---------------------------------------------------------------- the window Sharing
class Share(Tool):
    def __init__(self, app):
        super().__init__(app)
        self.sharer = Sharer(app.phone, self.changed, self.listed, self.local, lambda x, y: self.sign and self.sign.pointer(x, y))
        self.views, self.questions, self.sign, self.rows, self.granting, self.request = {}, {}, None, [], None, None
        self.sharer.withdraw = self.withdraw
        self.sharer.f = Gdk.Display.get_default().get_monitor(0).get_scale_factor()
        self.forward = None                                             # who has been offered the control by the one who has it
        self.auto = self.quiet = False
        self.raw = []

    def build(self):
        page = self.page = w2kdlg().DlgPage("nmas", 100)
        w = self.win = tool_window("", "paneless-nm-share", False)
        w.set_type_hint(Gdk.WindowTypeHint.NORMAL)
        w.add(page)
        old = page.outer[50]
        r = old._w2k_rect
        page.remove(old)
        self.store = Gtk.ListStore(object, str, object)
        tv = self.list = Gtk.TreeView(model=self.store, headers_visible=False)
        tv.set_enable_search(False)
        c = Gtk.TreeViewColumn()
        p, t = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        c.pack_start(p, False)
        c.pack_start(t, True)
        c.set_cell_data_func(p, lambda _c, q, m, it, *_d: q.set_property("surface", m[it][0]))
        c.add_attribute(t, "text", 1)
        tv.append_column(c)
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.add(tv)
        sw._w2k_rect = r
        sw.set_size_request(r[2], r[3])
        page.put(sw, *r[:2])
        tv.get_selection().connect("changed", lambda *_: self.look())
        tv.connect("row-activated", lambda *_: self.share(True))
        for i, cb in ((51, lambda: self.share(True)), (52, lambda: self.share(False)), (53, self.sharer.stop), (56, self.toggle_control), (2, self.close_window)):
            page.click(i, cb)
        page.w[54].connect("toggled", lambda b: self.sharer.sharing() and self.sharer.share(self.sharer.clients, self.sharer.desktop, b.get_active()))
        page.w[58].connect("toggled", lambda b: self.option("auto", b.get_active()))
        page.w[59].connect("toggled", lambda b: self.option("quiet", b.get_active()))
        w.connect("key-press-event", lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (self.close_window() or True))
        page.show_all()

    def option(self, k, on):
        setattr(self, k, on)
        self.look()

    def open(self):
        super().open()
        self.sharer.begin()
        self.sharer.tell({"c": "list", "pid": os.getpid()})
        self.look()

    def listed(self, rows):
        if not self.win:
            return
        sel, self.raw = self.chosen(), rows
        th, f = Gtk.IconTheme.get_default(), self.win.get_scale_factor()

        def pic(name):
            return th.load_surface(name if th.has_icon(name) else "application-x-executable", 16, f, None, Gtk.IconLookupFlags.FORCE_SIZE)
        self.rows = [(None, S(117, **A), None)] + [(int(k), clean(t, 200) or "?", int(w)) for k, t, w in rows]
        self.store.clear()
        for r in self.rows:
            s = pic("paneless-nm-shared") if (self.sharer.desktop if r[0] is None else r[0] in self.sharer.clients) else pic("user-desktop") if r[0] is None else self.icon_of(r[2]) or pic("application-x-executable")
            it = self.store.append([s, r[1], r])
            if sel and (r[0], r[2]) == (sel[0], sel[2]):
                self.list.get_selection().select_iter(it)
        self.look()

    def icon_of(self, w):
        """_NET_WM_ICON of a window, 16 points large"""
        try:
            import gi
            gi.require_version("Wnck", "3.0")
            from gi.repository import Wnck
            Wnck.Screen.get_default().force_update()
            x = Wnck.Window.get(w)
            pb = x.get_mini_icon() if x else None
            return Gdk.cairo_surface_create_from_pixbuf(pb, 1, None) if pb else None
        except (ImportError, ValueError):
            return None

    def chosen(self):
        m, it = self.list.get_selection().get_selected()
        return m[it][2] if it else None

    def share(self, on):
        r, s = self.chosen(), self.sharer
        if not r or not self.app.phone.conf.people:
            return
        true = self.page.w[54].get_active()
        if r[0] is None:
            s.share([], on, true)
        elif on and r[0] not in s.clients:
            s.share(s.clients + [r[0]], False, true)
        elif not on:
            s.share([k for k in s.clients if k != r[0]], False, true)
        self.sharer.begin()
        self.sharer.tell({"c": "list", "pid": os.getpid()})

    def toggle_control(self):
        self.sharer.set_allow(not self.sharer.allow)

    def look(self):
        if not self.win:
            return
        s, p, call = self.sharer, self.page, bool(self.app.phone.conf.people)
        r = self.chosen()
        is_ = bool(r) and (s.desktop if r[0] is None else r[0] in s.clients)
        p.sensitive(51, bool(r) and call and not is_ and self.app.phone.conf.may("share") and not (s.desktop and r[0] is not None) and not (s.clients and r[0] is None))
        p.sensitive(52, is_)
        p.sensitive(53, s.sharing())
        p.sensitive(56, s.sharing())
        p.text(55, S(126 if s.allow else 127, **A))
        p.w[56].set_label(S(125 if s.allow else 124, **A).replace("&", "_"))
        p.w[56].set_use_underline(True)
        p.sensitive(58, s.allow and not self.quiet)
        p.sensitive(59, s.allow)
        self.win.set_title(S(122, S(121 if not call else 117 if s.desktop else 119 if s.clients else 116, **A), **A))

    def withdraw(self):
        """offers of control that nobody has answered yet are not good for what is shared from now on"""
        self.granting = self.forward = None

    def changed(self):
        """what is shared or who controls is different now"""
        s = self.sharer
        if s.sharing():
            if not self.sign:
                self.sign = Sign(s.stop)
            who = self.app.name_of(s.who) if s.who else ""
            self.sign.show(S(122, S(117 if s.desktop else 119, **A), **A) + (S(104, who, **A) + " (any key or click here ends it)" if who else ""), who)
        elif self.sign:
            self.sign.end()
            self.sign = None
            for k in ("req", "fwd"):
                self.drop(k)
            self.granting = self.request = self.forward = None
        self.listed(self.raw)

    def local(self):
        self.app.say("", None)

    def ask(self, key, q):
        self.drop(key)
        self.questions[key] = q

    def drop(self, key):
        q = self.questions.pop(key, None)
        if q:
            q.end()

    # ---------------------------------------------------------------- what the others say
    def on_message(self, who, name, h, blob):
        try:
            k = h["k"]
            if k in ("mouse", "key", "raise"):
                return self.sharer.act(who, h)
            if k == "ack":
                return self.sharer.acked(who)
            if k in ("req", "unreq", "rel", "fwd", "take", "notake"):
                return self.wants(who, name, k, h)
            v = self.views.get(who)
            if k == "close":
                if v:
                    self.views.pop(who).end()
                    self.drop(("grant", who))
                return
            if not v:
                if k not in ("wins", "state"):
                    return self.app.phone.say({"t": "share", "k": "ack"}, to=who) if k == "end" else None
                v = self.views[who] = View(self, who, name)
            v.message(h, blob)
        except (KeyError, TypeError, ValueError, IndexError, OverflowError, cairo.Error, OSError):
            pass

    def wants(self, who, name, k, h):
        s = self.sharer
        what = S(118 if s.desktop else 120, **A)

        def no(why):
            self.app.phone.say({"t": "share", "k": why}, to=who)
        if k == "rel":
            if s.who == who:
                s.control(None)
        elif k == "unreq":
            if self.request == who:
                self.drop("req")
                self.request = None
        elif k == "req":
            if not s.sharing() or not s.allow:
                return no("off")
            if self.quiet or s.who or self.request:
                return no("busy")
            if self.auto:
                return s.control(who)
            self.request = who

            def answer(yes):
                self.request = None
                self.questions.pop("req", None)
                if yes and s.sharing() and s.allow and not s.who:
                    s.control(who)
                else:
                    no("no")
            self.ask("req", Question(self.win, S(250, **A), S(251, name, what, **A), answer))
        elif k == "fwd":
            to = h.get("who")
            if s.who != who or to not in self.app.phone.conf.people or to == who:
                return

            def forward(yes):
                self.questions.pop("fwd", None)
                if yes and s.who == who and to in self.app.phone.conf.people:
                    self.forward = to
                    self.app.phone.say({"t": "share", "k": "fwded", "name": name}, to=to)
            if self.auto:
                return forward(True)
            self.ask("fwd", Question(self.win, S(254, **A), S(255, name, what, self.app.name_of(to), **A), forward))
        elif k in ("take", "notake"):
            if who in (self.granting, self.forward) and k == "take" and s.sharing() and s.allow:
                s.control(who)
            if self.granting == who:
                self.granting = None
            if self.forward == who:
                self.forward = None

    # ---------------------------------------------------------------- for the list of names
    def can_grant(self, i):
        return self.sharer.sharing() and self.sharer.allow and self.sharer.who != i

    def grant(self, i):
        if self.granting == i:
            self.granting = None
            return
        self.granting = i
        self.app.phone.say({"t": "share", "k": "grant"}, to=i)

    def state_of(self, i):
        """for the Properties of a person"""
        v, s = self.views.get(i), self.sharer
        if i == "me":
            if not s.sharing():
                return S(126)
            return S(128 if s.desktop else 127) + ", " + (S(129, self.app.name_of(s.who)) if s.who else S(131 if s.allow else 132))
        if s.who == i:
            return S(130, self.app.set.name)
        if not v:
            return S(126)
        return S(128 if v.desktop else 127) + ", " + (S(129, self.app.name_of(v.master)) if v.master and v.master in self.app.phone.people else S(131 if v.allow else 132))

    def newcomer(self, i):
        self.sharer.full()

    def gone(self, i):
        v = self.views.pop(i, None)
        if v:
            v.end()
        self.drop(("grant", i))
        if self.request == i:
            self.request = None
            self.drop("req")
        self.sharer.acked(i)
        if self.sharer.who == i:
            self.sharer.control(None)
        if self.granting == i:
            self.granting = None
        for v in self.views.values():
            v.look()

    def meeting_changed(self):
        if not self.app.phone.in_call() or not self.app.phone.conf.people:
            if self.sharer.sharing():
                self.sharer.stop()
            for i in list(self.views):
                self.views.pop(i).end()
            for k in list(self.questions):
                self.drop(k)
        self.look()

    def close_window(self):
        super().close_window()
        if not self.sharer.sharing():
            self.sharer.quit()

    def finish(self):
        self.sharer.stop()
        for i in list(self.views):
            self.views.pop(i).end()
        return super().finish()
