"""Whiteboard (nmwb.dll)."""
import io
import os

import cairo

from . import store
from .tool import Tool
from .ui import FACE, HILIGHT, OK, Gdk, GLib, Gtk, Pango, S, Status, blit, choose, fill, menu_help, message, nm_dialog, pic, sunken, tool_window, types
from .wbdoc import H, MAX_PAGES, MAX_POINTS, PART, W, Doc, check, ident, new_id, num, png_size, version
from ..common import MenuBuilder, about, help_topics, raised, pushed

B = {"m": "nmwb"}
COLORS = [0x000000, 0x808080, 0x800000, 0x808000, 0x008000, 0x008080, 0x000080, 0x800080, 0x808040, 0x004040, 0x0080FF, 0x004080, 0x4000FF, 0x804000,
          0xFFFFFF, 0xC0C0C0, 0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF, 0xFFFF80, 0x00FF80, 0x80FFFF, 0x8080FF, 0xFF0080, 0xFF8040]
TOOLS = ("select", "erase", "text", "hi", "pen", "line", "rect", "frect", "ell", "fell")
NAMES = ("_Selector", "Er_aser", "_Text", "_Highlighter", "_Pen", "_Line", "Unfilled _Rectangle", "_Filled Rectangle", "_Unfilled Ellipse", "Fille_d Ellipse")
WIDTHS = (2, 4, 8, 16)


def rgb(c):
    return (c >> 16) / 255, (c >> 8 & 255) / 255, (c & 255) / 255


# ---------------------------------------------------------------- objects: picture, outline, "is the mouse on it"
def text_layout(cr, o):
    from gi.repository import PangoCairo
    lay = PangoCairo.create_layout(cr)
    d = Pango.FontDescription(o["f"])
    size = min(200, max(6, d.get_size() / Pango.SCALE or 10))
    d.set_absolute_size(size * 96 / 72 * Pango.SCALE)
    lay.set_font_description(d)
    lay.set_text(o["t"], -1)
    return lay


_measure = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 1, 1))


def box(o):
    k, x, y = o["k"], o["x"], o["y"]
    if k == "pic":
        return x, y, o["w"], o["h"]
    if k == "text":
        w, h = text_layout(_measure, o).get_pixel_size()
        return x, y, max(w, 4), h
    m = o["w"] / 2
    if k in ("pen", "hi"):
        xs, ys = o["p"][::2], o["p"][1::2]
        return x + min(xs) - m, y + min(ys) - m, max(xs) - min(xs) + 2 * m, max(ys) - min(ys) + 2 * m
    return x + min(0, o["dx"]) - m, y + min(0, o["dy"]) - m, abs(o["dx"]) + 2 * m, abs(o["dy"]) + 2 * m


def near(px, py, ax, ay, bx, by, d):
    vx, vy = bx - ax, by - ay
    n = vx * vx + vy * vy
    t = min(1, max(0, ((px - ax) * vx + (py - ay) * vy) / n)) if n else 0
    return (px - ax - t * vx) ** 2 + (py - ay - t * vy) ** 2 <= d * d


def hit(o, px, py):
    k, (x, y, w, h) = o["k"], box(o)
    if not (x - 3 <= px <= x + w + 3 and y - 3 <= py <= y + h + 3):
        return False
    if k in ("text", "pic", "frect"):
        return True
    d = o["w"] / 2 + 3
    if k in ("pen", "hi"):
        p = o["p"]
        return any(near(px - o["x"], py - o["y"], *p[i:i + 4], d) for i in range(0, len(p) - 2, 2)) or len(p) == 2
    if k == "line":
        return near(px, py, o["x"], o["y"], o["x"] + o["dx"], o["y"] + o["dy"], d)
    if k == "rect":
        return not (x + 2 * d < px < x + w - 2 * d and y + 2 * d < py < y + h - 2 * d)
    a, b = max(1, w / 2), max(1, h / 2)
    e = ((px - x - a) / a) ** 2 + ((py - y - b) / b) ** 2
    if k == "fell":
        return e <= 1.1
    a, b = max(1, a - 2 * d), max(1, b - 2 * d)
    return ((px - x - w / 2) / a) ** 2 + ((py - y - h / 2) / b) ** 2 >= 1 and e <= 1.2


def draw(cr, o, pics):
    k = o["k"]
    cr.save()
    cr.translate(o["x"], o["y"])
    if k == "pic":
        s = pics(o["pic"])
        if s:
            cr.rectangle(0, 0, o["w"], o["h"])
            cr.clip()
            cr.scale(o["w"] / s.get_width(), o["h"] / s.get_height())
            cr.set_source_surface(s, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_NEAREST if o["w"] == s.get_width() else cairo.FILTER_GOOD)
            cr.paint()
        else:
            fill(cr, 0, 0, o["w"], o["h"], (.75, .75, .75))
        return cr.restore()
    cr.set_source_rgb(*rgb(o["c"]))
    if k == "text":
        from gi.repository import PangoCairo
        PangoCairo.show_layout(cr, text_layout(cr, o))
        return cr.restore()
    cr.set_line_width(o["w"])
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    if k in ("pen", "hi"):
        p = o["p"]
        cr.move_to(p[0], p[1])
        for i in range(2, len(p), 2):
            cr.line_to(p[i], p[i + 1])
        if len(p) == 2:
            cr.line_to(p[0], p[1])
        if k == "hi":
            cr.set_operator(cairo.OPERATOR_MULTIPLY)
        cr.stroke()
    elif k == "line":
        cr.move_to(0, 0)
        cr.line_to(o["dx"], o["dy"])
        cr.stroke()
    else:
        x, y, w, h = min(0, o["dx"]), min(0, o["dy"]), abs(o["dx"]), abs(o["dy"])
        if k in ("rect", "frect"):
            cr.set_line_join(cairo.LINE_JOIN_MITER)
            cr.rectangle(x, y, w, h)
        elif w and h:
            cr.save()
            cr.translate(x + w / 2, y + h / 2)
            cr.scale(w / 2, h / 2)
            cr.arc(0, 0, 1, 0, 6.2832)
            cr.restore()
        cr.fill() if k in ("frect", "fell") else cr.stroke()
    cr.restore()


# ---------------------------------------------------------------- the small parts of the window
class Cell(Gtk.DrawingArea):
    """a button of the tool box"""

    def __init__(self, i, tip, cb):
        super().__init__()
        self.i, self.cb, self.on, self.held = i, cb, False, False
        self.set_size_request(23, 22)
        self.set_tooltip_text(tip)
        self.get_accessible().set_name(tip)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect("draw", self.draw_)
        self.connect("button-press-event", lambda *_: self.hold(True))
        self.connect("button-release-event", self.up)

    def hold(self, on):
        self.held = on
        self.queue_draw()
        return True

    def up(self, _w, ev):
        self.hold(False)
        if self.is_sensitive() and 0 <= ev.x < 23 and 0 <= ev.y < 22:
            self.cb()
        return True

    def draw_(self, _w, cr):
        d = self.on or self.held
        (pushed if d else raised)(cr, 0, 0, 23, 22)
        if self.on and not self.held:                                   # the pattern of a button that stays down
            cr.save()
            cr.rectangle(2, 2, 19, 18)
            cr.clip()
            for y in range(18):
                for x in range(y % 2, 19, 2):
                    cr.rectangle(2 + x, 2 + y, 1, 1)
            cr.set_source_rgb(*HILIGHT)
            cr.fill()
            cr.restore()
        cr.push_group()
        blit(cr, pic("nmwb-118"), 3 + d, 3 + d, 16 * self.i, 0, 16, 15)
        cr.pop_group_to_source()
        cr.paint_with_alpha(1 if self.is_sensitive() else .35)
        return True

    def set_on(self, on, tip=None):
        self.on = on
        if tip:
            self.set_tooltip_text(tip)
            self.get_accessible().set_name(tip)
        self.queue_draw()


def picture_button(name, tip, cb, w, label=False):
    b = Gtk.Button()
    b.set_size_request(w, 23)
    b.set_can_focus(True)
    b.set_tooltip_text(tip)
    b.get_accessible().set_name(tip)
    b.get_style_context().add_class("w2k-pagebutton")
    da = Gtk.DrawingArea()
    s = pic(name)
    sw, sh = s.get_width(), s.get_height()
    da.set_size_request(sw, sh)
    b.number = ""

    def dr(_w, cr):
        from ..common import draw_text
        cr.push_group()
        blit(cr, s, 0, 0)
        cr.pop_group_to_source()
        cr.paint_with_alpha(1 if b.is_sensitive() else .4)
        if label:
            draw_text(cr, da, b.number, 13, -1, h=sh)
        return True
    da.connect("draw", dr)
    da.set_halign(Gtk.Align.CENTER)
    da.set_valign(Gtk.Align.CENTER)
    b.add(da)
    b.connect("clicked", lambda *_: cb())
    return b


def screen_picture():
    """what the screen shows, and its scale"""
    root = Gdk.Screen.get_default().get_root_window()
    return Gdk.pixbuf_get_from_window(root, 0, 0, root.get_width(), root.get_height()), root.get_scale_factor()


class Grab(Gtk.Window):
    """Select Area and Select Window: on a picture of the screen, so that nothing under the mouse is really clicked"""

    def __init__(self, whole_window, done):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.pb, self.f = screen_picture()
        self.done, self.whole, self.a, self.b = done, whole_window, None, None
        scr = Gdk.Screen.get_default()
        self.stack = [w.get_frame_extents() for w in scr.get_window_stack() or [] if w.is_visible() and w.get_type_hint() != Gdk.WindowTypeHint.DESKTOP] if whole_window else []
        self.set_default_size(scr.get_root_window().get_width(), scr.get_root_window().get_height())
        self.move(0, 0)
        self.set_app_paintable(True)
        self.surf = Gdk.cairo_surface_create_from_pixbuf(self.pb, self.f, None)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect("draw", self.draw_)
        self.connect("button-press-event", self.press)
        self.connect("motion-notify-event", self.motion)
        self.connect("button-release-event", self.release)
        self.connect("key-press-event", lambda _w, ev: self.end(None) if ev.keyval == Gdk.KEY_Escape else True)
        self.show_all()
        g = self.get_window()
        g.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "crosshair"))
        seat = self.get_display().get_default_seat()
        seat.grab(g, Gdk.SeatCapabilities.ALL, True, None, None, None)

    def end(self, r):
        self.get_display().get_default_seat().ungrab()
        self.destroy()
        if r:
            x, y, w, h = r
            X, Y = max(0, int(x * self.f)), max(0, int(y * self.f))
            w, h = min(self.pb.get_width() - X, int(w * self.f)), min(self.pb.get_height() - Y, int(h * self.f))
            r = self.pb.new_subpixbuf(X, Y, w, h) if w > 1 and h > 1 else None
        self.done(r, self.f)
        return True

    def press(self, _w, ev):
        if ev.button != 1:
            return self.end(None)
        if self.whole:
            for r in reversed(self.stack):
                if r.x <= ev.x < r.x + r.width and r.y <= ev.y < r.y + r.height:
                    return self.end((r.x, r.y, r.width, r.height))
            return self.end((0, 0, self.get_allocated_width(), self.get_allocated_height()))
        self.a = self.b = (ev.x, ev.y)
        return True

    def motion(self, _w, ev):
        if self.a:
            self.b = (ev.x, ev.y)
            self.queue_draw()
        return True

    def rect(self):
        (x0, y0), (x1, y1) = self.a, self.b
        return int(min(x0, x1)), int(min(y0, y1)), int(abs(x1 - x0)), int(abs(y1 - y0))

    def release(self, _w, ev):
        if self.a:
            self.b = (ev.x, ev.y)
            return self.end(self.rect())
        return True

    def draw_(self, _w, cr):
        cr.set_source_surface(self.surf, 0, 0)
        cr.paint()
        if self.a and self.b:
            x, y, w, h = self.rect()
            cr.set_operator(cairo.OPERATOR_DIFFERENCE)
            cr.set_source_rgb(1, 1, 1)
            cr.set_line_width(1)
            cr.rectangle(x + .5, y + .5, w, h)
            cr.stroke()
        return True


# ---------------------------------------------------------------- the window
class Board(Tool):
    def __init__(self, app):
        super().__init__(app)
        self.doc = Doc(app.phone.conf.id)
        self.page, self.sel, self.undo, self.path, self.dirty = self.doc.order()[0], [], [], None, False
        self.kind, self.wide, self.color, self.hicolor, self.colors, self.font, self.zoom = "pen", 0, 0x000000, 0xFFFF00, list(COLORS), "Tahoma 10", 1
        self.sync, self.lock, self.pointers, self.mine, self.surfs, self.clip = True, None, {}, None, {}, None
        self.drag, self.edit = None, None
        self.ours, self.keeping, self.held = False, False, []           # something here is of this person; its question is open; texts that wait for the end of a lock

    # -- what the others get
    def say(self, h, blob=b"", to=None):
        ph = self.app.phone
        if ph.in_call() and ph.conf.may("wb"):
            ph.say(dict({"t": "wb"}, **h), blob, to)

    def free(self, quiet=False):
        """may this person draw now?"""
        if self.lock and self.lock != self.app.phone.conf.id:
            if not quiet:
                message(self.win, S(701, **B), S(859, **B), "warning")
            return False
        return True

    def put(self, o, page=None):
        """a new or changed object of ours"""
        page = page or self.page
        o["v"] = self.doc.tick()
        o = check(o)
        if self.doc.put(page, o):
            self.dirty = self.ours = True
            if o["k"] == "pic" and self.app.phone.in_call():
                self.send_pic(o["pic"])
            self.say({"op": "o", "page": page, "o": o})
            self.redraw()
            return o
        if o["id"] not in self.doc.dead and page in self.doc.pages and self.win and not self.full:
            self.full = True
            message(self.win, S(701, **B), "There is no more room on the Whiteboard. Delete something, or save the contents and start with a new Whiteboard.", "warning")
            self.full = False
        return None

    full = False

    def send_pic(self, k, to=None):
        raw = self.doc.pics.get(k, b"")
        n = -(-len(raw) // PART)
        for i in range(n):
            self.say({"op": "part", "id": k, "n": i, "of": n}, raw[i * PART:(i + 1) * PART], to)

    def newcomer(self, i):
        """the host hands his Whiteboard over"""
        c = self.app.phone.conf
        if c.host != c.id or c.links and i not in c.people:
            return
        d = self.doc
        self.say({"op": "begin", "pages": [[p, *d.pages[p]] for p in d.order()], "at": self.page, "lock": self.lock, "clock": d.clock}, to=i)
        for k in list(d.pics):
            self.send_pic(k, i)
        for p, o in list(d.objs.values()):
            self.say({"op": "o", "page": p, "o": o}, to=i)

    def gone(self, i):
        self.pointers.pop(i, None)
        if self.lock == i:
            self.lock = None
            self.let_in()
        self.look()

    def let_in(self):
        """texts that were being typed when somebody locked the contents"""
        rows, self.held = self.held, []
        for page, o in rows:
            self.put_text(page, o)

    def meeting_changed(self):
        ph = self.app.phone
        self.doc.me = ph.conf.id
        if not ph.in_call():
            self.lock, self.pointers = None, {}
            self.ours = self.ours or self.dirty                         # what the meeting has left here is this person's now
            self.let_in()
        self.look()

    # -- what comes from them
    def on_message(self, who, name, h, blob):
        try:
            self._message(who, h, blob)
        except (KeyError, TypeError, ValueError, IndexError, OverflowError):
            pass                                                        # not something a Whiteboard says

    def _message(self, who, h, blob):
        op, d = h["op"], self.doc
        if op == "begin":
            if who != self.app.phone.conf.host or not isinstance(h["pages"], list):
                return
            n, old = h.get("clock", 0), self.mine_to_keep()
            pages = [(ident(p), num(z, -1e9, 1e9), version(v)) for p, z, v in h["pages"][:MAX_PAGES]]
            d.clear(pages[0][0])
            d.clock = max(d.clock, n if type(n) is int and 0 <= n < 1 << 61 else 0)
            for p in pages:
                d.put_page(*p)
            self.page = h["at"] if h["at"] in d.pages else d.order()[0]
            self.lock = h["lock"] if h.get("lock") in self.app.phone.people else None
            self.surfs, self.sel, self.undo, self.path, self.dirty = {}, [], [], None, False
            self.offer(old)
            return self.look()
        if self.lock and who != self.lock and op != "ptr":
            return
        if op == "o":
            o = check(h["o"])
            if d.put(h["page"], o):
                self.dirty = True
                self.appear()
                self.redraw()
        elif op == "part":
            if d.add_part(ident(h["id"]), h["n"], h["of"], blob):
                self.redraw()
        elif op == "x":
            if d.drop([ident(i) for i in h["ids"][:2000]]):
                self.redraw()
        elif op == "page":
            d.put_page(ident(h["id"]), num(h["z"], -1e9, 1e9), version(h["v"]))
            self.look()
        elif op == "px":
            if d.drop_page(h["id"]):
                self.goto(self.page if self.page in d.pages else d.order()[0], False)
        elif op == "new":
            page, old = ident(h["page"]), self.mine_to_keep()
            d.clear(page)
            self.sel, self.undo, self.surfs = [], [], {}
            self.offer(old)
            self.goto(d.order()[0], False)
        elif op == "at":
            if self.sync and h["page"] in d.pages:
                self.goto(h["page"], False)
        elif op == "lock":
            if h["on"] and self.lock in (None, who) or h["on"] and self.lock == self.app.phone.conf.id and who < self.lock:
                self.lock = who
                self.stop_edit()                                        # what was typed so far waits until the lock is gone
            elif not h["on"] and self.lock == who:
                self.lock = None
                self.let_in()
            self.look()
        elif op == "ptr":
            if h["on"] and h["page"] in d.pages:
                self.pointers[who] = (h["page"], num(h["x"], 0, W), num(h["y"], 0, H))
                self.appear()
            else:
                self.pointers.pop(who, None)
            self.redraw()

    def mine_to_keep(self):
        """what somebody is about to take away here, if any of it is this person's and not saved"""
        old = self.doc.save() if self.ours and self.dirty and not self.doc.empty() else None
        self.ours = False
        return old

    def offer(self, old):
        if old and not self.keeping:                                    # one question at a time, however often the others start anew
            self.keeping = True
            GLib.idle_add(lambda: self.keep_old(old) and False)

    def keep_old(self, raw):
        """dialog 135: the meeting's Whiteboard has taken the place of ours"""
        try:
            self.ask_keep(raw)
        finally:
            self.keeping = False

    def ask_keep(self, raw):
        d = nm_dialog(self.win or self.app.win, 135, m="nmwb", closers=(6, 7))
        d.show_all()
        r = d.run()
        d.destroy()
        if r == 6:
            p = self.ask_name()
            if p:
                self.write(p, raw)

    # ---------------------------------------------------------------- building
    def build(self):
        w = self.win = tool_window("", "paneless-nm-board")
        w.set_default_size(555, 376)
        w.set_size_request(420, 340)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        w.add(outer)
        mb = self.mb = MenuBuilder(w)
        tools = lambda g: [("radio", g, n, None, lambda k=k: self.set_tool(k), k == self.kind) for k, n in zip(TOOLS, NAMES)]
        self.tools_menu = tools
        outer.pack_start(mb.build([
            ("_File", [("_New...", "<Control>n", self.new), ("_Open...", "<Control>o", self.open_file), ("_Save", "<Control>s", self.save), ("Save _As...", None, lambda: self.save(True)), "-",
                       ("_Print...", "<Control>p", self.print_), "-", ("E_xit", "<Alt>F4", self.close_window)]),
            ("_Edit", [("_Delete", None, self.delete), ("_Undelete", "<Control>z", self.undelete), "-", ("Cu_t", None, self.cut), ("_Copy", None, self.copy), ("_Paste", None, self.paste),
                       ("Select A_ll", None, self.select_all), "-", ("B_ring to Front", None, lambda: self.stack(True)), ("S_end to Back", None, lambda: self.stack(False)), "-",
                       ("Cle_ar Page...", "<Control>Delete", self.clear_page), ("Delete Pa_ge...", "<Control>minus", self.delete_page), ("_Insert Page", "<Control>plus", self.insert_page)]),
            ("_View", [("check", "_Tool Bar", None, lambda on: self.bar.set_visible(on), True), ("check", "_Status Bar", None, lambda on: self.status.set_visible(on), True), "-",
                       ("check", "_Zoom", None, lambda on: self.set_zoom(on), False), ("check", "Re_mote Pointer", None, self.pointer, False), ("check", "L_ock Contents", None, self.set_lock, False),
                       ("check", "Sy_nchronize", None, self.set_sync, True)]),
            ("_Tools", tools("tool") + ["-", ("S_elect Area", None, lambda: self.grab(False)), ("Select _Window", None, lambda: self.grab(True)), "-", ("_Colors...", None, self.pick_color), ("F_ont...", None, self.pick_font),
                                        ("sub", "L_ine Width", [("radio", "width", "_%d" % (i + 1), None, lambda i=i: self.set_width(i), i == 0) for i in range(4)])]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(w, "nmwb")), "-", ("_About Whiteboard", None, lambda: about(w, "Whiteboard", "paneless-nm-board"))])]), False, False, 0)
        for t, k in (("Delete", "Delete"), ("Cut", "<Control>x"), ("Copy", "<Control>c"), ("Paste", "<Control>v"), ("Select All", "<Control>a")):
            mb.items[t].get_child().set_accel(*Gtk.accelerator_parse(k))
        mid = Gtk.Box()
        outer.pack_start(mid, True, True, 0)
        bar = self.bar = Gtk.Fixed()
        bar.set_size_request(55, 255)
        self.cells = {}
        for i, (k, y, n) in enumerate([(t, i // 2 * 22, 900 + i) for i, t in enumerate(TOOLS)] + [("zoom", 116, 910), ("ptr", 116, 912), ("lock", 138, 914), ("sync", 138, 917), ("win", 164, 919), ("area", 164, 918)]):
            c = self.cells[k] = Cell(i, S(n, **B), {"zoom": lambda: self.flip("Zoom"), "ptr": lambda: self.flip("Remote Pointer"), "lock": lambda: self.flip("Lock Contents"), "sync": lambda: self.flip("Synchronize"),
                                                    "win": lambda: self.grab(True), "area": lambda: self.grab(False)}.get(k, lambda k=k: self.mb.items[NAMES[TOOLS.index(k)].replace("_", "")].set_active(True)))
            bar.put(c, 3 + 23 * (i % 2), y)
        wd = self.wd = Gtk.DrawingArea()
        wd.set_size_request(46, 82)
        wd.set_has_tooltip(True)
        wd.connect("query-tooltip", lambda _w, _x, y, _k, t: t.set_text(S(930 + min(3, y // 20), **B)) or True)
        wd.connect("draw", self.draw_widths)
        wd.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        wd.connect("button-press-event", lambda _w, ev: self.mb.items[str(1 + min(3, int(ev.y) // 20))].set_active(True) or True)
        bar.put(wd, 3, 192)
        mid.pack_start(bar, False, False, 0)
        a = self.area = Gtk.DrawingArea()
        a.set_can_focus(True)
        a.set_halign(Gtk.Align.START)
        a.set_valign(Gtk.Align.START)
        a.set_size_request(W, H)
        a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        a.connect("draw", self.draw_page)
        a.connect("button-press-event", self.press)
        a.connect("motion-notify-event", self.motion)
        a.connect("button-release-event", self.release)
        a.connect("key-press-event", self.key)
        self.over = ov = Gtk.Overlay()
        ov.add(a)
        self.sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.sw.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.ALWAYS)
        self.sw.add(ov)
        mid.pack_start(self.sw, True, True, 0)
        low = Gtk.Box()
        low.set_border_width(3)
        pal = self.pal = Gtk.DrawingArea()
        pal.set_size_request(256, 31)
        pal.connect("draw", self.draw_colors)
        pal.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        pal.connect("button-press-event", self.color_press)
        pal.set_tooltip_text(S(40024, **B))
        low.pack_start(pal, False, False, 0)
        self.pg = {}
        ent = self.number = Gtk.Entry()
        ent.set_width_chars(3)
        ent.set_size_request(33, 23)
        ent.set_alignment(.5)
        ent.set_max_length(3)
        ent.set_tooltip_text(S(942, **B))
        ent.connect("activate", lambda *_: self.go_number())
        ent.connect("focus-out-event", lambda *_: self.look() or False)
        row = Gtk.Box(spacing=3)
        row.set_valign(Gtk.Align.CENTER)
        for k, n, tip, cb, wide, lab in (("first", 13568, 940, lambda: self.step(-999), 35, True), ("prev", 13569, 941, lambda: self.step(-1), 23, False), (None,) * 6, ("next", 13571, 943, lambda: self.step(1), 23, False),
                                         ("last", 13572, 944, lambda: self.step(999), 35, True), ("ins", 13852, 945, self.insert_page, 23, False)):
            x = picture_button("nmwb-%d" % n, S(tip, **B), cb, wide, lab) if k else ent
            if k:
                self.pg[k] = x
            row.pack_start(x, False, False, 0)
        low.pack_end(row, False, False, 0)
        outer.pack_start(low, False, False, 0)
        self.status = Status(grip=True)
        outer.pack_start(self.status, False, False, 0)
        ids = {"File": 703, "Edit": 704, "View": 705, "Tools": 706, "Help": 707, "Line Width": 708, "New...": 13839, "Open...": 13835, "Save": 13828, "Save As...": 13829, "Print...": 13843, "Exit": 13824,
               "Delete": 13847, "Undelete": 13848, "Cut": 13836, "Copy": 13837, "Paste": 13838, "Select All": 40025, "Bring to Front": 13844, "Send to Back": 13845, "Clear Page...": 13825, "Delete Page...": 13853,
               "Insert Page": 13852, "Tool Bar": 13830, "Status Bar": 13832, "Zoom": 13862, "Remote Pointer": 13854, "Lock Contents": 13856, "Synchronize": 13855, "Select Area": 13840, "Select Window": 13841,
               "Colors...": 40024, "Font...": 13826, "Help Topics": 12289, "About Whiteboard": 12288}
        ids.update({n.replace("_", ""): 12544 + i for i, n in enumerate(NAMES)}, **{str(i + 1): 13313 + i for i in range(4)})
        menu_help(mb, self.status, ids, "nmwb")
        outer.show_all()
        self.quiet = False
        self.set_tool(self.kind)
        self.look()

    quiet = False

    def flip(self, name):
        it = self.mb.items[name]
        if it.is_sensitive():
            it.set_active(not it.get_active())

    def check_item(self, name, on, active=None):
        it = self.mb.items[name]
        it.set_sensitive(on)
        if active is not None and it.get_active() != active:
            self.quiet = True
            it.set_active(active)
            self.quiet = False

    def redraw(self):
        if self.win:
            self.sel = [i for i in self.sel if i in self.doc.objs]
            for k in [k for k in self.surfs if k not in self.doc.pics]:
                del self.surfs[k]                                       # unpacked pictures that nobody can see any more
            self.area.queue_draw()
            self.look()

    def look(self):
        """title, greyed things, page numbers"""
        if not self.win:
            return
        ph, d = self.app.phone, self.doc
        n = len(ph.conf.people) if ph.in_call() else 0
        name = os.path.basename(self.path) if self.path else S(721, **B)
        self.win.set_title(S(2003, name, n, **B) if n else S(2002, name, **B))
        mine, me = self.free(True), ph.conf.id
        a = d.order()
        if self.page not in d.pages:
            self.page = a[0]
        i = a.index(self.page)
        self.number.set_text(str(i + 1))
        self.pg["first"].number, self.pg["last"].number = "1", str(len(a))
        for k, on in (("first", i > 0), ("prev", i > 0), ("next", i + 1 < len(a)), ("last", i + 1 < len(a)), ("ins", mine)):
            self.pg[k].set_sensitive(on)
            self.pg[k].queue_draw()
        for k, on in (("Delete", mine and self.sel), ("Undelete", mine and self.undo), ("Cut", mine and self.sel), ("Copy", self.sel), ("Paste", mine), ("Bring to Front", mine and self.sel),
                      ("Send to Back", mine and self.sel), ("Clear Page...", mine), ("Delete Page...", mine and len(a) > 1), ("Insert Page", mine), ("New...", mine), ("Open...", mine and self.sync),
                      ("Select Area", mine), ("Select Window", mine)):
            self.check_item(k, bool(on))
        self.check_item("Lock Contents", mine and self.sync, self.lock == me)
        self.check_item("Synchronize", not self.lock, self.sync)
        self.check_item("Remote Pointer", True, self.mine is not None)
        self.cells["lock"].set_sensitive(mine and self.sync)
        self.cells["lock"].set_on(self.lock == me, S(915 if self.lock == me else 914, **B))
        self.cells["sync"].set_sensitive(not self.lock)
        self.cells["sync"].set_on(self.sync, S(917 if self.sync else 916, **B))
        self.cells["ptr"].set_on(self.mine is not None, S(913 if self.mine else 912, **B))
        self.cells["zoom"].set_on(self.zoom > 1, S(911 if self.zoom > 1 else 910, **B))
        t = S(2001 if n else 2000, **B)
        if self.lock:
            t += S(884, **B) + (self.app.set.name if self.lock == me else self.app.name_of(self.lock))
        self.status.say(t)

    # ---------------------------------------------------------------- drawing the window
    def surface(self, k):
        if k not in self.surfs:
            raw = self.doc.pics.get(k)
            if raw is None:
                return None
            try:
                png_size(raw)
                self.surfs[k] = cairo.ImageSurface.create_from_png(io.BytesIO(raw))
            except (ValueError, OSError, cairo.Error, MemoryError):
                self.surfs[k] = None
        return self.surfs[k]

    def paint_page(self, cr, page):
        for o in self.doc.on(page):
            if not (self.edit and self.edit[1] == o["id"]):
                draw(cr, o, self.surface)

    def draw_page(self, _w, cr):
        z = self.zoom
        fill(cr, 0, 0, W * z, H * z, (1, 1, 1))
        cr.scale(z, z)
        self.paint_page(cr, self.page)
        if self.drag and self.drag[0] == "new":
            draw(cr, self.drag[1], self.surface)
        for i in self.sel:
            if i in self.doc.objs:
                x, y, w, h = box(self.doc.objs[i][1])
                dx, dy = self.drag[3] if self.drag and self.drag[0] == "move" else (0, 0)
                cr.save()
                cr.set_line_width(1)
                cr.set_dash([3, 3])
                cr.set_operator(cairo.OPERATOR_DIFFERENCE)
                cr.set_source_rgb(1, 1, 1)
                cr.rectangle(int(x + dx) - 1.5, int(y + dy) - 1.5, int(w) + 3, int(h) + 3)
                cr.stroke()
                cr.restore()
        if self.drag and self.drag[0] == "band":
            _k, (x0, y0), (x1, y1) = self.drag
            cr.set_line_width(1)
            cr.set_dash([2, 2])
            cr.set_source_rgb(0, 0, 0)
            cr.rectangle(int(min(x0, x1)) + .5, int(min(y0, y1)) + .5, int(abs(x1 - x0)), int(abs(y1 - y0)))
            cr.stroke()
        from ..common import draw_text
        for who, (page, x, y) in list(self.pointers.items()) + ([("me", self.mine)] if self.mine else []):
            if page == self.page:
                self.hand(cr, x, y)
                name = self.app.set.name if who == "me" else self.app.name_of(who)
                draw_text(cr, self.area, name, x + 2, y + 24, color=(0, 0, .5))
        return True

    _hand = None

    def hand(self, cr, x, y):
        """the cursor 143/144: white where it is not see-through, with a black edge"""
        if not self._hand:
            m, c = pic("nmwb-143"), pic("nmwb-144")
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 32, 32)
            q = cairo.Context(s)
            q.scale(.5, .5) if m.get_width() == 64 else None
            q.set_source_surface(c, 0, 0)
            q.paint()
            s.flush()
            ms = cairo.ImageSurface(cairo.FORMAT_ARGB32, 32, 32)
            q = cairo.Context(ms)
            q.scale(.5, .5) if m.get_width() == 64 else None
            q.set_source_surface(m, 0, 0)
            q.paint()
            ms.flush()
            a, b = s.get_data(), ms.get_data()
            for i in range(0, len(a), 4):
                if b[i] > 128:                                          # AND mask: outside of the hand
                    a[i:i + 4] = b"\0\0\0\0"
                else:
                    a[i + 3:i + 4] = b"\xff"
            s.mark_dirty()
            Board._hand = s
        blit(cr, self._hand, int(x) - 4, int(y) - 4)

    def draw_widths(self, _w, cr):
        sunken(cr, 0, 0, 46, 82, FACE)
        for i in range(4):
            y = 1 + 20 * i
            if i == self.wide:
                fill(cr, 1, y, 44, 20, (1, 1, 1))
            fill(cr, 3, y + 10 - WIDTHS[i] // 2, 40, WIDTHS[i], (0, 0, 0))
        return True

    def cur(self):
        return self.hicolor if self.kind == "hi" else self.color

    def draw_colors(self, _w, cr):
        sunken(cr, 0, 0, 31, 31, rgb(self.cur()))
        for i, c in enumerate(self.colors):
            sunken(cr, 32 + 16 * (i % 14), 16 * (i // 14), 15, 15, rgb(c))
        return True

    # ---------------------------------------------------------------- tools
    def set_tool(self, k):
        self.stop_edit()
        self.kind = k
        for t in TOOLS:
            self.cells[t].set_on(t == k)
        if k != "select":
            self.sel = []
        self.pal.queue_draw()
        self.redraw()
        self.cursor()

    def cursor(self):
        g = self.area.get_window()
        if g:
            g.set_cursor(Gdk.Cursor.new_from_name(g.get_display(), {"select": "default", "erase": "pointer", "text": "text"}.get(self.kind, "crosshair")))

    def set_width(self, i):
        self.wide = i
        self.wd.queue_draw()
        self.change(lambda o: "w" in o and o["k"] != "pic" and o.update(w=WIDTHS[i]))

    def change(self, f):
        """what is selected takes the new colour, width or font"""
        for i in list(self.sel):
            if i in self.doc.objs and self.free(True):
                p, o = self.doc.objs[i]
                o = dict(o)
                f(o)
                self.put(o, p)

    def color_press(self, _w, ev):
        i = int(ev.x - 32) // 16
        if ev.x < 32 or not 0 <= i < 14:
            return True
        n = i + 14 * min(1, max(0, int(ev.y) // 16))
        if ev.type == Gdk.EventType._2BUTTON_PRESS or ev.button == 3:
            self.pick_color(n)
        else:
            self.set_color(self.colors[n])
        return True

    def set_color(self, c):
        if self.kind == "hi":
            self.hicolor = c
        else:
            self.color = c
        self.pal.queue_draw()
        self.change(lambda o: "c" in o and o.update(c=c))
        if self.edit:
            self.edit[3].update(c=c)

    def pick_color(self, n=None):
        d = Gtk.ColorChooserDialog(title="Color", transient_for=self.win)
        c = Gdk.RGBA(*rgb(self.colors[n] if n is not None else self.cur()), 1)
        d.set_rgba(c)
        if d.run() == OK:
            c = d.get_rgba()
            v = round(c.red * 255) << 16 | round(c.green * 255) << 8 | round(c.blue * 255)
            if n is not None:
                self.colors[n] = v
            self.set_color(v)
        d.destroy()

    def pick_font(self):
        d = Gtk.FontChooserDialog(title="Font", transient_for=self.win)
        d.set_font(self.font)
        if d.run() == OK and d.get_font():
            self.font = d.get_font()
            self.change(lambda o: "f" in o and o.update(f=self.font))
        d.destroy()

    def set_zoom(self, on):
        self.stop_edit()
        h, v = self.sw.get_hadjustment(), self.sw.get_vadjustment()
        x, y = (h.get_value() + h.get_page_size() / 2) / self.zoom, (v.get_value() + v.get_page_size() / 2) / self.zoom
        self.zoom = 2 if on else 1
        self.area.set_size_request(W * self.zoom, H * self.zoom)
        self.look()
        GLib.idle_add(lambda: (h.set_value(x * self.zoom - h.get_page_size() / 2), v.set_value(y * self.zoom - v.get_page_size() / 2)) and False)

    def pointer(self, on):
        if self.quiet:
            return
        h, v = self.sw.get_hadjustment(), self.sw.get_vadjustment()
        self.mine = (self.page, (h.get_value() + h.get_page_size() / 2) / self.zoom, (v.get_value() + v.get_page_size() / 2) / self.zoom) if on else None
        self.say_pointer()
        self.redraw()

    def say_pointer(self):
        m = self.mine
        self.say({"op": "ptr", "on": bool(m), **({"page": m[0], "x": round(m[1]), "y": round(m[2])} if m else {})})

    def set_lock(self, on):
        if self.quiet:
            return
        if self.lock and self.lock != self.app.phone.conf.id:
            return message(self.win, S(733, **B), S(734, **B), "warning")
        self.lock = self.app.phone.conf.id if on else None
        self.say({"op": "lock", "on": on})
        self.look()

    def set_sync(self, on):
        if self.quiet:
            return
        self.sync = on
        self.look()

    # ---------------------------------------------------------------- the mouse
    def at(self, ev):
        return min(W, max(0, ev.x / self.zoom)), min(H, max(0, ev.y / self.zoom))

    def under(self, x, y):
        return next((o for o in reversed(self.doc.on(self.page)) if hit(o, x, y)), None)

    def press(self, _w, ev):
        x, y = self.at(ev)
        self.area.grab_focus()
        if ev.button == 3:
            return self.context(ev, x, y)
        if ev.button != 1:
            return False
        double = ev.type == Gdk.EventType._2BUTTON_PRESS
        was = bool(self.edit)
        self.stop_edit()
        if self.mine and self.mine[0] == self.page and 0 <= x - self.mine[1] + 4 <= 32 and 0 <= y - self.mine[2] + 4 <= 24:
            self.drag = ("ptr", x - self.mine[1], y - self.mine[2])
            return True
        k = self.kind
        if k == "select":
            o = self.under(x, y)
            if o and double and o["k"] == "text" and self.free():
                self.start_edit(o["x"], o["y"], o)
            elif o:
                if ev.state & Gdk.ModifierType.CONTROL_MASK:
                    (self.sel.remove if o["id"] in self.sel else self.sel.append)(o["id"])
                elif o["id"] not in self.sel:
                    self.sel = [o["id"]]
                self.drag = ("move", x, y, (0, 0)) if self.free(True) else None
            else:
                self.sel = []
                self.drag = ("band", (x, y), (x, y))
            self.redraw()
            return True
        if not self.free():
            return True
        if k == "erase":
            self.drag = ("erase",)
            self.erase(x, y)
        elif k == "text":
            o = self.under(x, y)
            if o and o["k"] == "text":
                self.start_edit(o["x"], o["y"], o)
            elif not was:
                self.start_edit(x, y)
        else:
            o = {"id": new_id(), "k": k, "x": round(x, 1), "y": round(y, 1), "c": self.cur(), "w": WIDTHS[self.wide] * (3 if k == "hi" else 1), "z": self.doc.top(self.page)}
            o.update({"p": [0, 0]} if k in ("pen", "hi") else {"dx": 0, "dy": 0})
            self.drag = ("new", o)
        self.area.queue_draw()
        return True

    def erase(self, x, y):
        o = self.under(x, y)
        if o:
            self.remove([o["id"]])

    def motion(self, _w, ev):
        d = self.drag
        if not d:
            return False
        x, y = self.at(ev)
        if d[0] == "ptr":
            self.mine = (self.page, min(W, max(0, x - d[1])), min(H, max(0, y - d[2])))
            if ev.time - getattr(self, "_pt", 0) > 60:
                self._pt = ev.time
                self.say_pointer()
        elif d[0] == "move":
            self.drag = ("move", d[1], d[2], (x - d[1], y - d[2]))
        elif d[0] == "band":
            self.drag = ("band", d[1], (x, y))
        elif d[0] == "erase":
            self.erase(x, y)
        else:
            o = d[1]
            if o["k"] in ("pen", "hi"):
                px, py = round(x - o["x"], 1), round(y - o["y"], 1)
                if o["p"][-2:] != [px, py]:
                    o["p"] += [px, py]
                if len(o["p"]) >= 2 * MAX_POINTS:                       # a very long line goes on as the next one
                    self.put(o)
                    n = dict(o, id=new_id(), p=o["p"][-2:])
                    self.drag = ("new", n)
            else:
                dx, dy = x - o["x"], y - o["y"]
                if ev.state & Gdk.ModifierType.SHIFT_MASK and o["k"] != "line":
                    m = max(abs(dx), abs(dy))
                    dx, dy = m if dx >= 0 else -m, m if dy >= 0 else -m
                o["dx"], o["dy"] = round(dx, 1), round(dy, 1)
        self.area.queue_draw()
        return True

    def release(self, _w, ev):
        d, self.drag = self.drag, None
        if not d or ev.button != 1:
            return False
        if d[0] == "ptr":
            self.say_pointer()
        elif d[0] == "move":
            dx, dy = d[3]
            if (abs(dx) > 1 or abs(dy) > 1) and self.free(True):
                for i in list(self.sel):
                    if i in self.doc.objs:
                        p, o = self.doc.objs[i]
                        self.put(dict(o, x=o["x"] + dx, y=o["y"] + dy), p)
        elif d[0] == "band":
            (x0, y0), (x1, y1) = d[1], d[2]
            x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            for o in self.doc.on(self.page):
                x, y, w, h = box(o)
                if x0 <= x and y0 <= y and x + w <= x1 and y + h <= y1:
                    self.sel.append(o["id"])
        elif d[0] == "new" and self.free():
            o = d[1]
            if o["k"] in ("pen", "hi") or abs(o["dx"]) > 1 or abs(o["dy"]) > 1:
                self.put(o)
        self.redraw()
        return True

    def key(self, _w, ev):
        k, c = ev.keyval, ev.state & Gdk.ModifierType.CONTROL_MASK
        f = {Gdk.KEY_x: self.cut, Gdk.KEY_c: self.copy, Gdk.KEY_v: self.paste, Gdk.KEY_a: self.select_all}.get(Gdk.keyval_to_lower(k)) if c else {Gdk.KEY_Delete: self.delete, Gdk.KEY_Escape: self.unselect}.get(k)
        if f:
            f()
            return True
        if k in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
            self.step(-1 if k == Gdk.KEY_Page_Up else 1)
            return True
        d = {Gdk.KEY_Left: (-1, 0), Gdk.KEY_Right: (1, 0), Gdk.KEY_Up: (0, -1), Gdk.KEY_Down: (0, 1)}.get(k)
        if d and self.sel and self.free(True):
            for i in [i for i in self.sel if i in self.doc.objs]:
                p, o = self.doc.objs[i]
                self.put(dict(o, x=o["x"] + d[0], y=o["y"] + d[1]), p)
            return True
        return False

    def context(self, ev, x, y):
        o = self.under(x, y)
        if o and o["id"] not in self.sel:
            self.sel = [o["id"]]
            self.redraw()
        self._cm = m = Gtk.Menu()
        rows = ([("Cu_t", "Cut"), ("_Copy", "Copy"), ("_Paste", "Paste"), ("_Delete", "Delete"), None, ("Select A_ll", "Select All"), None, ("B_ring to Front", "Bring to Front"), ("S_end to Back", "Send to Back"), None,
                 ("_Colors...", "Colors..."), ("_Font...", "Font..."), None] + [("_%d" % i, str(i)) for i in range(1, 5)]) if self.sel else (
                [(n, n.replace("_", "")) for n in NAMES] + [None, ("S_elect Area", "Select Area"), ("Select _Window", "Select Window"), None, ("_Zoom", "Zoom"), ("Re_mote Pointer", "Remote Pointer"),
                                                            ("L_ock Contents", "Lock Contents"), ("Sy_nchronize", "Synchronize")])
        for r in rows:
            if not r:
                m.append(Gtk.SeparatorMenuItem())
                continue
            real = self.mb.items[r[1]]
            check_ = isinstance(real, Gtk.CheckMenuItem)
            i = (Gtk.CheckMenuItem if check_ else Gtk.MenuItem).new_with_mnemonic(r[0])
            if check_:
                i.set_draw_as_radio(isinstance(real, Gtk.RadioMenuItem))
                i.set_active(real.get_active())
            i.set_sensitive(real.is_sensitive())
            i.connect("activate", lambda _i, real=real: real.activate())
            m.append(i)
        m.show_all()
        m.popup_at_pointer(ev)
        return True

    # ---------------------------------------------------------------- text
    def start_edit(self, x, y, o=None):
        self.stop_edit()
        o = dict(o) if o else {"id": new_id(), "k": "text", "x": round(x, 1), "y": round(y, 1), "c": self.color, "f": self.font, "t": "", "z": self.doc.top(self.page)}
        t = Gtk.TextView()
        t.get_buffer().set_text(o["t"])
        d = Pango.FontDescription(o["f"])
        d.set_absolute_size(min(200, max(6, d.get_size() / Pango.SCALE)) * 96 / 72 * self.zoom * Pango.SCALE)
        t.override_font(d)
        t.set_halign(Gtk.Align.START)
        t.set_valign(Gtk.Align.START)
        t.set_margin_start(int(o["x"] * self.zoom))
        t.set_margin_top(int(o["y"] * self.zoom))
        t.set_size_request(60, -1)
        t.connect("key-press-event", lambda _t, ev: ev.keyval == Gdk.KEY_Escape and (self.stop_edit() or True))
        self.over.add_overlay(t)
        t.show()
        t.grab_focus()
        self.edit = (t, o["id"], self.page, o)
        self.area.queue_draw()

    def put_text(self, page, o):
        """a text that was typed: it is not lost, even when somebody has deleted its page or the text it was meanwhile"""
        if page not in self.doc.pages:
            page = self.page if self.page in self.doc.pages else self.doc.order()[0]
        if o["id"] in self.doc.dead:
            o = dict(o, id=new_id())
        self.put(o, page)

    def stop_edit(self):
        if not self.edit:
            return
        t, i, page, o = self.edit
        self.edit = None
        b = t.get_buffer()
        text = store.clean(b.get_text(b.get_start_iter(), b.get_end_iter(), False), 4000, lines=True)
        t.destroy()
        if text.strip():
            if text != o["t"]:
                if self.free(True):
                    self.put_text(page, dict(o, t=text))
                else:
                    self.held.append((page, dict(o, t=text)))
        elif i in self.doc.objs and self.free(True):
            self.remove([i])
        self.redraw()

    # ---------------------------------------------------------------- Edit
    def remove(self, ids):
        rows = [self.doc.objs[i] for i in ids if i in self.doc.objs]
        if rows:
            self.undo.append([(p, dict(o)) for p, o in rows])
            del self.undo[:-20]
            self.doc.keep = {o["pic"] for r in self.undo for _p, o in r if o["k"] == "pic"}
            self.doc.drop(ids)
            self.say({"op": "x", "ids": list(ids)})
            self.dirty = True
            self.redraw()

    def delete(self):
        if self.sel and self.free():
            self.remove(list(self.sel))

    def undelete(self):
        if self.undo and self.free():
            for p, o in self.undo.pop():
                self.put(dict(o, id=new_id()), p if p in self.doc.pages else self.page)

    def unselect(self):
        self.sel = []
        self.redraw()

    def select_all(self):
        if self.edit:
            return self.edit[0].emit("select-all", True)
        self.mb.items["Selector"].set_active(True)
        self.sel = [o["id"] for o in self.doc.on(self.page)]
        self.redraw()

    def copy(self):
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        if self.edit:
            return self.edit[0].get_buffer().copy_clipboard(cb)
        rows = [dict(self.doc.objs[i][1]) for i in self.sel if i in self.doc.objs]
        rows.sort(key=lambda o: o["z"])
        if not rows:
            return
        if all(o["k"] == "text" for o in rows):
            cb.set_text("\n".join(o["t"] for o in rows), -1)
            cb.set_can_store(None)
        else:
            b = [box(o) for o in rows]
            x, y = min(r[0] for r in b), min(r[1] for r in b)
            w, h = int(max(r[0] + r[2] for r in b) - x) + 1, int(max(r[1] + r[3] for r in b) - y) + 1
            s = cairo.ImageSurface(cairo.FORMAT_RGB24, min(4096, w), min(4096, h))
            cr = cairo.Context(s)
            fill(cr, 0, 0, w, h, (1, 1, 1))
            cr.translate(-x, -y)
            for o in rows:
                draw(cr, o, self.surface)
            cb.set_image(Gdk.pixbuf_get_from_surface(s, 0, 0, s.get_width(), s.get_height()))
            cb.set_can_store(None)
        self.clip = (rows, {o["pic"]: self.doc.pics.get(o["pic"]) for o in rows if o["k"] == "pic"})
        if not getattr(self, "_oc", None):
            self._oc = cb.connect("owner-change", self.owner)
        self._own = GLib.get_monotonic_time()

    def owner(self, *_a):
        if GLib.get_monotonic_time() - self._own > 400000:
            self.clip = None                                            # another program has put something there

    def cut(self):
        if self.edit:
            return self.edit[0].get_buffer().cut_clipboard(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD), True)
        self.copy()
        self.delete()

    def paste(self):
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        if self.edit:
            return self.edit[0].get_buffer().paste_clipboard(cb, None, True)
        if not self.free():
            return
        x, y = self.sw.get_hadjustment().get_value() / self.zoom, self.sw.get_vadjustment().get_value() / self.zoom
        if self.clip:
            rows, pics = self.clip
            b = [box(o) for o in rows]
            dx, dy = x + 8 - min(r[0] for r in b), y + 8 - min(r[1] for r in b)
            z, new = self.doc.top(self.page), []
            for n, o in enumerate(rows):
                o = dict(o, id=new_id(), x=o["x"] + dx, y=o["y"] + dy, z=z + n)
                if o["k"] == "pic" and o["pic"] not in self.doc.pics and (not pics.get(o["pic"]) or not self.doc.add_pic(o["pic"], pics[o["pic"]])):
                    continue
                if self.put(o):
                    new.append(o["id"])
            self.mb.items["Selector"].set_active(True)
            self.sel = new
            return self.redraw()
        t = cb.wait_for_text()
        if t and t.strip():
            t = store.clean(t, 4000, lines=True)
            return self.put({"id": new_id(), "k": "text", "x": x + 8, "y": y + 8, "c": self.color, "f": self.font, "t": t, "z": self.doc.top(self.page)})
        pb = cb.wait_for_image()
        if pb:
            return self.put_picture(pb, 1, x + 8, y + 8)
        message(self.win, S(729, **B), S(730, **B), "warning")

    def put_picture(self, pb, f=1, x=None, y=None):
        try:
            ok, raw = pb.save_to_bufferv("png", [], [])
            k = new_id()
            if not ok or not self.doc.add_pic(k, bytes(raw)):
                raise ValueError
        except (ValueError, GLib.Error, MemoryError):
            return message(self.win, S(851, **B), S(876, **B), "warning")
        if x is None:
            x, y = self.sw.get_hadjustment().get_value() / self.zoom + 8, self.sw.get_vadjustment().get_value() / self.zoom + 8
        o = self.put({"id": new_id(), "k": "pic", "x": x, "y": y, "w": pb.get_width() / f, "h": pb.get_height() / f, "pic": k, "z": self.doc.top(self.page)})
        if o:
            self.mb.items["Selector"].set_active(True)
            self.sel = [o["id"]]
            self.redraw()

    def stack(self, front):
        rows = sorted((self.doc.objs[i] for i in self.sel if i in self.doc.objs), key=lambda r: r[1]["z"], reverse=not front)
        for p, o in rows:
            self.put(dict(o, z=self.doc.top(p) if front else self.doc.bottom(p)), p)

    def grab(self, whole):
        if not self.free():
            return
        key = "grabwin" if whole else "grabarea"
        if key not in self.app.set["dismissed"]:
            d = nm_dialog(self.win, 103 if whole else 104, m="nmwb")
            d.show_all()
            r, no = d.run(), d.page.check(1001 if whole else 1002)
            d.destroy()
            if r != OK:
                return
            if no:
                self.app.set["dismissed"] = self.app.set["dismissed"] + [key]
                self.app.set.save()
        at = self.win.get_position()
        self.win.hide()

        def done(pb, f):
            self.win.move(*at)
            self.win.show()
            if pb:
                self.put_picture(pb, f)
        GLib.timeout_add(350, lambda: Grab(whole, done) and False)

    # ---------------------------------------------------------------- pages
    def goto(self, page, tell=True):
        self.stop_edit()
        self.page, self.sel = page, []
        if self.mine:
            self.mine = (page,) + self.mine[1:]
            self.say_pointer()
        if tell and self.sync:
            self.say({"op": "at", "page": page})
        self.redraw()

    def step(self, n):
        a = self.doc.order()
        self.goto(a[min(len(a) - 1, max(0, a.index(self.page) + n))])

    def go_number(self):
        a = self.doc.order()
        try:
            self.goto(a[min(len(a), max(1, int(self.number.get_text()))) - 1])
        except ValueError:
            self.look()
        self.number.select_region(0, -1)

    def insert_page(self):
        if not self.free():
            return
        p, z = new_id(), self.doc.room_after(self.page)
        v = self.doc.tick()
        if not self.doc.put_page(p, z, v):
            return message(self.win, S(701, **B), S(850, **B), "warning")
        self.say({"op": "page", "id": p, "z": z, "v": v})
        self.dirty = True
        self.goto(p)

    def delete_page(self):
        if self.free() and message(self.win, S(735, **B), S(736, **B), "question", ("_Yes", "_No")) == "_Yes" and len(self.doc.pages) > 1:
            a, p = self.doc.order(), self.page
            i = a.index(p)
            self.doc.drop_page(p)
            self.say({"op": "px", "id": p})
            self.dirty = True
            self.goto(a[i + 1] if i + 1 < len(a) else a[i - 1])

    def clear_page(self):
        ids = [o["id"] for o in self.doc.on(self.page)]
        if ids and self.free() and message(self.win, S(713, **B).rstrip("."), S(714, **B), "question", ("_Yes", "_No")) == "_Yes":
            self.remove(ids)

    # ---------------------------------------------------------------- files
    def may_go(self):
        """dialog 136: contents that are not saved"""
        self.stop_edit()
        if not self.dirty or self.doc.empty():
            return True
        d = nm_dialog(self.win, 136, m="nmwb", closers=(6, 7))
        d.show_all()
        r = d.run()
        d.destroy()
        return r == 7 or r == 6 and self.save()

    def reset(self):
        self.doc.clear()
        self.page = self.doc.order()[0]
        self.sel, self.undo, self.surfs, self.path, self.dirty = [], [], {}, None, False
        self.say({"op": "new", "page": self.page})
        self.redraw()

    def others(self):
        return not self.app.phone.conf.people or message(self.win, S(701, **B), S(885, **B).replace("\\n", "\n"), "warning", ("_Yes", "_No"), "_No") == "_Yes"

    def new(self):
        if self.free() and self.may_go() and self.others():
            self.reset()

    def open_file(self):
        if not self.free(True) or not self.sync:
            return message(self.win, S(701, **B), S(862, **B), "warning")
        p = choose(self.win, "Open", types=types(S(805, **B)), start=GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS))
        if p:
            self.load(p)

    def load(self, p):
        try:
            if os.path.getsize(p) > 200 << 20:
                raise ValueError
            if not p.lower().endswith(".nmw"):
                from gi.repository import GdkPixbuf
                info = GdkPixbuf.Pixbuf.get_file_info(p)
                if not info[0] or info[1] > 4096 or info[2] > 4096:
                    raise ValueError
                return self.put_picture(GdkPixbuf.Pixbuf.new_from_file(p))
            with open(p, "rb") as f:
                pages, pics = self.doc.load(f.read())
        except (OSError, ValueError, GLib.Error):
            return message(self.win, S(851, **B), S(863, **B), "warning")
        if not self.may_go() or not self.others():
            return
        self.reset()
        self.doc.pics.update(pics)
        for n, rows in enumerate(pages):
            if n:
                k, v = new_id(), self.doc.tick()
                self.doc.put_page(k, float(n), v)
                self.say({"op": "page", "id": k, "z": float(n), "v": v})
            for o in rows:
                self.put(o, self.doc.order()[-1])
        self.path, self.dirty = p, False
        self.redraw()

    def ask_name(self):
        p = choose(self.win or self.app.win, "Save As", save=True, name=os.path.basename(self.path) if self.path else S(721, **B) + ".nmw", types=[("Whiteboard (*.nmw)", "*.nmw")],
                   start=os.path.dirname(self.path) if self.path else GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS))
        if p and not p.lower().endswith(".nmw"):
            p += ".nmw"
            if os.path.lexists(p) and message(self.win, "Save As", "%s already exists.\nDo you want to replace it?" % p, "warning", ("_Yes", "_No"), "_No") != "_Yes":
                return None
        return p

    def write(self, p, raw):
        try:
            store.write(p, raw)
            return True
        except OSError:
            message(self.win or self.app.win, S(731, **B), S(732, **B), "error")
            return False

    def save(self, ask=False):
        self.stop_edit()
        p = self.path if self.path and not ask else self.ask_name()
        if not p or not self.write(p, self.doc.save()):
            return False
        self.path, self.dirty = p, False
        self.look()
        return True

    def print_(self):
        self.stop_edit()
        op, a = Gtk.PrintOperation(), self.doc.order()
        op.set_n_pages(len(a))
        op.set_job_name(S(717, **B))
        st = Gtk.PageSetup()
        st.set_orientation(Gtk.PageOrientation.LANDSCAPE)
        op.set_default_page_setup(st)

        def page(_o, ctx, n):
            cr = ctx.get_cairo_context()
            k = min(ctx.get_width() / W, ctx.get_height() / H)
            cr.scale(k, k)
            cr.rectangle(0, 0, W, H)
            cr.clip()
            self.paint_page(cr, a[n])
        op.connect("draw-page", page)
        try:
            op.run(Gtk.PrintOperationAction.PRINT_DIALOG, self.win)
        except GLib.Error:
            message(self.win, S(701, **B), S(869, **B), "error")

    def close_window(self):
        if self.win and self.shown():
            if not self.may_go():
                return False
            if self.lock == self.app.phone.conf.id:
                self.lock = None
                self.say({"op": "lock", "on": False})
            if self.mine:
                self.mine = None
                self.say_pointer()
            self.dirty = False
            if not self.app.phone.in_call():
                self.reset()
            self.win.hide()
        return None

    def finish(self):
        return False if self.close_window() is False else super().finish()
