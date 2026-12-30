"""Windows inside a window (MDI), as mmc.exe has them: captions, sizing, minimized bars, Cascade and Tile."""
import cairo
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo  # noqa: E402
import paneless_a11y as a11y  # noqa: E402

import w2kicons  # noqa: E402

FACE, WHITE, SHADOW, DARK, BLACK = (0xD4, 0xD0, 0xC8), (255, 255, 255), (128, 128, 128), (64, 64, 64), (0, 0, 0)
CAP, B = 18, 4
BUTTONS = {'close': ('Close', 18), 'max': ('Maximize', 36), 'min': ('Minimize', 52)}


def fill(cr, x, y, w, h, c):
    cr.set_source_rgb(*(v / 255 for v in c))
    cr.rectangle(x, y, w, h)
    cr.fill()


def edge(cr, x, y, w, h, a, b):
    fill(cr, x, y, w - 1, 1, a)
    fill(cr, x, y, 1, h - 1, a)
    fill(cr, x, y + h - 1, w, 1, b)
    fill(cr, x + w - 1, y, 1, h, b)


def capbutton(cr, x, y, kind, down=False, on=True):
    """One caption button, 16 x 14"""
    fill(cr, x, y, 16, 14, FACE)
    edge(cr, x, y, 16, 14, *((DARK, WHITE) if down else (WHITE, DARK)))
    edge(cr, x + 1, y + 1, 14, 12, *((SHADOW, FACE) if down else (FACE, SHADOW)))

    def glyph(ox, oy, c):
        if kind == 'min':
            fill(cr, ox + 4, oy + 9, 6, 2, c)
        elif kind == 'max':
            fill(cr, ox + 3, oy + 2, 9, 2, c)
            edge(cr, ox + 3, oy + 2, 9, 9, c, c)
        elif kind == 'restore':
            for a, b in ((5, 2), (3, 5)):
                fill(cr, ox + a, oy + b, 6, 2, c)
                edge(cr, ox + a, oy + b, 6, 6, c, c)
            fill(cr, ox + 4, oy + 7, 4, 3, FACE)
        else:
            for i in range(7):
                fill(cr, ox + 4 + i, oy + 3 + i, 2, 1, c)
                fill(cr, ox + 10 - i, oy + 3 + i, 2, 1, c)
    if not on:
        glyph(x + 1, y + 1, WHITE)
    glyph(x + down, y + down, BLACK if on else SHADOW)


class Child(Gtk.EventBox):
    """A window of the desk. `body` is what it shows; the desk's owner answers closing(child) -> may it go? and sysmenu(child)."""

    def __init__(self, desk, title, icon, body):
        super().__init__()
        self.desk, self.title, self.icon, self.body = desk, title, icon, body
        self.state, self.before, self.drag, self.down = 'normal', 'normal', None, None
        self.rect, self.wh = [0, 0, 300, 200], (300, 200)
        self.fix = Gtk.Fixed()
        self.frame = Gtk.DrawingArea()
        self.frame.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        for sig, fn in (('draw', self._draw), ('button-press-event', self._press), ('button-release-event', self._release), ('motion-notify-event', self._motion)):
            self.frame.connect(sig, fn)
        self.fix.put(self.frame, 0, 0)
        a11y.items(self.frame, lambda: [a11y.item('caption', 'label', self.title, B, B, max(1, self.wh[0] - 60), CAP)] + [
            a11y.item(n, 'push button', {'min': 'Minimize', 'max': 'Maximize', 'close': 'Close'}.get(n, n), x, B + 2, 16, 14) for n, x in self._boxes()], None, 'title bar', title)
        # the console wants more room than a small child window has: the scrolled window cuts it off instead of growing
        self.port = Gtk.Layout()
        self.port.add(body)
        self.port.connect('size-allocate', self._fit)
        self.fix.put(self.port, B, B + CAP + 1)
        self.add(self.fix)

    def _fit(self, _w, a):
        """The body fills the port, but is never made smaller than it can be"""
        if (a.width, a.height) != getattr(self, '_was', None):
            self._was = a.width, a.height
            GLib.idle_add(self._fill)

    def _fill(self):
        if self.port.get_realized():
            self.body.set_size_request(-1, -1)
            w, h = max(self._was[0], self.body.get_preferred_width()[0]), max(self._was[1], self.body.get_preferred_height()[0])
            self.body.set_size_request(w, h)
            self.port.set_size(w, h)
        return False

    def place(self):
        W, H = self.desk.size()
        if self.state == 'max':
            x, y, w, h = -B, -B - CAP - 1, W + 2 * B, H + 2 * B + CAP + 1
        elif self.state == 'min':
            k = [c for c in self.desk.kids if c.state == 'min'].index(self)
            w, h = 160, CAP + 2 * B
            row = max(1, W // w)
            x, y = k % row * w, H - h * (1 + k // row)
        else:
            x, y, w, h = self.rect
        self.wh = w, h
        self.desk.move(self, x, y)
        self.set_size_request(w, h)
        self.frame.set_size_request(w, h)
        self.port.set_visible(self.state != 'min')
        self.port.set_size_request(max(1, w - 2 * B), max(1, h - 2 * B - CAP - 1))
        self.queue_draw()

    def retitle(self, title):
        self.title = title
        self.frame.queue_draw()

    def _boxes(self):
        return [(n, self.wh[0] - B - x) for n, (_t, x) in BUTTONS.items()]

    def _draw(self, w, cr):
        W, H = self.wh
        fill(cr, 0, 0, W, H, FACE)
        edge(cr, 0, 0, W, H, FACE, DARK)
        edge(cr, 1, 1, W - 2, H - 2, WHITE, SHADOW)
        act = self.desk.active is self
        g = cairo.LinearGradient(B, 0, W - B - 54, 0)
        for p, c in ((0, (10, 36, 106) if act else (128, 128, 128)), (1, (166, 202, 240) if act else (192, 192, 192))):
            g.add_color_stop_rgb(p, *(v / 255 for v in c))
        cr.rectangle(B, B, W - 2 * B, CAP)
        cr.set_source(g)
        cr.fill()
        s = w2kicons.surface(self.icon, 16)
        if s is not None:
            cr.set_source_surface(s, B + 2, B + 1)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
        la = w.create_pango_layout(self.title)
        f = la.get_context().get_font_description().copy()
        f.set_weight(Pango.Weight.BOLD)
        la.set_font_description(f)
        la.set_ellipsize(Pango.EllipsizeMode.END)
        la.set_width(max(1, W - 2 * B - 21 - 56) * Pango.SCALE)
        cr.set_source_rgb(*(v / 255 for v in (WHITE if act else FACE)))
        cr.move_to(B + 21, B + (CAP - la.get_pixel_extents()[1].height) // 2)
        PangoCairo.show_layout(cr, la)
        for n, x in self._boxes():
            capbutton(cr, x, B + 2, 'restore' if n == 'min' == self.state else n, self.down == n, n != 'close' or self.desk.owner.closable(self))
        return False

    def _zone(self, x, y):
        W, H = self.wh
        if self.state == 'normal':
            c = 16                                     # the corners reach along the edges
            z = ('n' if y < B else 's' if y >= H - B else '') + ('w' if x < B else 'e' if x >= W - B else '')
            if len(z) == 1:
                z = (z + ('w' if x < c else 'e' if x >= W - c else '')) if z in 'ns' else ('n' if y < c else 's' if y >= H - c else '') + z
            if z:
                return z
        for n, bx in self._boxes():
            if bx <= x < bx + 16 and B + 2 <= y < B + 16:
                return '#' + n
        return '#icon' if x < B + 19 else 'move'

    def _press(self, _w, ev):
        self.desk.activate(self)
        z = self._zone(ev.x, ev.y)
        double = ev.type == Gdk.EventType._2BUTTON_PRESS
        if ev.type == Gdk.EventType._3BUTTON_PRESS:
            return True
        if ev.button == 3 or z == '#icon' and ev.button == 1 and not double:
            m = self.desk.owner.sysmenu(self)
            m.attach_to_widget(self, None)
            m.popup_at_pointer(ev) if ev.button == 3 else m.popup_at_rect(self.frame.get_window(), self._corner(), Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, ev)
        elif ev.button != 1:
            pass
        elif double and z == '#icon':
            self.desk.owner.close_child(self)
        elif double and z == 'move':
            self.set('normal' if self.state == 'min' else 'max')
        elif z[0] == '#':
            if z != '#close' or self.desk.owner.closable(self):
                self.down = z[1:]
                self.frame.queue_draw()
        elif self.state == 'normal':
            self.drag = (z, ev.x_root, ev.y_root, list(self.rect))
        return True

    @staticmethod
    def _corner():
        r = Gdk.Rectangle()
        r.x, r.y, r.width, r.height = B, B, 16, CAP
        return r

    def _motion(self, w, ev):
        if not self.drag:
            z = self._zone(ev.x, ev.y)
            w.get_window().set_cursor(Gdk.Cursor.new_from_name(w.get_display(), z + '-resize' if z[0] in 'nsew' else 'default'))
            return True
        z, x0, y0, (x, y, cw, ch) = self.drag
        dx, dy = int(ev.x_root - x0), int(ev.y_root - y0)
        W, H = self.desk.size()
        if z == 'move':
            x, y = min(max(x + dx, 40 - cw), W - 40), min(max(y + dy, 0), max(0, H - 20))
        else:
            if 'e' in z:
                cw = max(140, cw + dx)
            if 's' in z:
                ch = max(60, ch + dy)
            if 'w' in z:
                dx = min(dx, cw - 140)
                x, cw = x + dx, cw - dx
            if 'n' in z:
                dy = min(max(dy, -y), ch - 60)
                y, ch = y + dy, ch - dy
        self.rect = [x, y, cw, ch]
        self.place()
        return True

    def _release(self, _w, ev):
        self.drag = None
        if self.down:
            n, self.down = self.down, None
            self.frame.queue_draw()
            if self._zone(ev.x, ev.y) == '#' + n:
                if n == 'close':
                    self.desk.owner.close_child(self)
                else:
                    self.set('max' if n == 'max' else self.before if self.state == 'min' else 'min')
        return True

    def set(self, state):
        if state == self.state:
            return
        if state == 'min':
            self.before = self.state
        self.state = state
        if state == 'max':                             # one maximized: all of them, as in Windows
            for c in self.desk.kids:
                if c.state == 'normal':
                    c.state = 'max'
        elif state == 'normal':
            for c in self.desk.kids:
                if c.state == 'max':
                    c.state = 'normal'
        if state == 'min':
            nxt = next((c for c in reversed(self.desk.order) if c is not self and c.state != 'min'), None)
            if nxt is not None:
                self.desk.activate(nxt)
        self.desk.arrange()


class Desk(Gtk.Layout):
    """The dark area the windows lie on. owner: closable(child), close_child(child), sysmenu(child), activated(child)."""

    def __init__(self, owner):
        super().__init__()
        self.owner, self.kids, self.order, self.active, self._wh = owner, [], [], None, None
        self.connect('draw', self._draw)
        self.connect('size-allocate', self._sized)

    def _draw(self, w, cr):
        if Gtk.cairo_should_draw_window(cr, self.get_bin_window()):
            fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), SHADOW)
        return False

    def size(self):
        a = self.get_allocation()
        return max(a.width, 200), max(a.height, 120)

    def _sized(self, *_):
        wh = self.size()
        if wh != self._wh:
            self._wh = wh
            GLib.idle_add(lambda: (self.arrange(), False)[1])

    def add_child(self, child, rect=None):
        W, H = self.size()
        n = len(self.kids) % 5
        child.rect = list(rect) if rect else [22 * n, 22 * n, max(300, W * 3 // 4), max(180, H * 3 // 4)]
        if any(c.state == 'max' for c in self.kids):
            child.state = 'max'
        self.kids.append(child)
        self.put(child, 0, 0)
        child.show_all()
        child.place()
        self.activate(child)

    def drop(self, child):
        self.kids.remove(child)
        self.order.remove(child)
        self.remove(child)
        child.destroy()
        self.active = None
        if self.order:
            self.activate(self.order[-1])
        self.arrange()

    def activate(self, child):
        if self.active is child:
            return
        self.active = child
        if child in self.order:
            self.order.remove(child)
        self.order.append(child)
        w = child.get_window()
        if w is not None:
            w.raise_()
        for c in self.kids:
            c.frame.queue_draw()
        self.owner.activated(child)

    def arrange(self):
        for c in self.kids:
            c.place()
        for c in self.order:                           # the X windows lie as they were used
            if c.get_window() is not None:
                c.get_window().raise_()
        self.owner.arranged()

    def cascade(self):
        W, H = self.size()
        open_ = [c for c in self.kids if c.state != 'min']
        for i, c in enumerate(open_):
            c.state, c.rect = 'normal', [22 * (i % 8), 22 * (i % 8), max(300, W * 3 // 4), max(180, H * 3 // 4)]
        for c in open_:
            self.activate(c)
        self.arrange()

    def tile(self):
        """Tile Horizontally: one above the other, over the whole width"""
        W, H = self.size()
        open_ = [c for c in reversed(self.order) if c.state != 'min']
        if any(c.state == 'min' for c in self.kids):
            H -= CAP + 2 * B
        for i, c in enumerate(open_):
            c.state, c.rect = 'normal', [0, H * i // len(open_), W, H * (i + 1) // len(open_) - H * i // len(open_)]
        self.arrange()

    def next(self, step=1):
        if len(self.kids) > 1:
            self.activate(self.kids[(self.kids.index(self.active) + step) % len(self.kids)])


class MaxButtons(Gtk.DrawingArea):
    """The three buttons of a maximized window, at the right of the frame's menu bar"""

    def __init__(self, desk):
        super().__init__()
        a11y.items(self, lambda: [a11y.item(n, 'push button', {'min': 'Minimize', 'restore': 'Restore', 'close': 'Close'}[n], x, 2, 16, 14) for n, x in self.KINDS], None, 'tool bar', 'Window')
        self.desk, self.down = desk, None
        self.set_size_request(54, 18)
        self.set_valign(Gtk.Align.CENTER)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        self.connect('button-release-event', self._release)
        self.set_no_show_all(True)

    KINDS = (('min', 0), ('restore', 16), ('close', 34))

    def _draw(self, _w, cr):
        for n, x in self.KINDS:
            capbutton(cr, x, 2, n, self.down == n, n != 'close' or self.desk.active is None or self.desk.owner.closable(self.desk.active))
        return False

    def _at(self, ev):
        return next((n for n, x in self.KINDS if x <= ev.x < x + 16 and 2 <= ev.y < 16), None)

    def _press(self, _w, ev):
        self.down = self._at(ev) if ev.button == 1 else None
        self.queue_draw()
        return True

    def _release(self, _w, ev):
        n, self.down = self.down, None
        self.queue_draw()
        c = self.desk.active
        if n and n == self._at(ev) and c is not None:
            if n == 'close':
                self.desk.owner.closable(c) and self.desk.owner.close_child(c)
            else:
                c.set('min' if n == 'min' else 'normal')
        return True
