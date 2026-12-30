"""msctls_trackbar32 as Windows 2000 (comctl32 5.81) draws it, measured on a real Volume Control window: vertical with ticks on
both sides (box thumb 21 x 11) or horizontal with ticks below (pointed thumb 11 x 21). Values run from 0 to 1; up/right is more."""
import math

from .common import Gtk, Gdk, GLib, FACE, HILIGHT, SHADOW, DKSHADOW, BLACK, fill, focus_rect
from gi.repository import GObject
import paneless_a11y as a11y


class Trackbar(Gtk.DrawingArea):
    __gsignals__ = {"moved": (GObject.SignalFlags.RUN_FIRST, None, ())}      # by the user, not by set_value()

    def __init__(self, vertical, intervals, page=0.2, line=0.02):
        super().__init__()
        self.vertical, self.intervals, self.page, self.line = vertical, intervals, page, line
        self.value, self.drag, self.channel = 0.0, None, 0
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK |
                        Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        for sig, cb in (("draw", self._draw), ("button-press-event", self._press), ("button-release-event", self._release),
                        ("motion-notify-event", self._motion), ("key-press-event", self._key), ("scroll-event", self._scroll)):
            self.connect(sig, cb)
        for sig in ("focus-in-event", "focus-out-event", "state-flags-changed"):
            self.connect(sig, lambda *_: self.queue_draw() and False)
        self._acc = 0.0
        a11y.slider(self, None, lambda: (self.value, 0, 1))

    # geometry: the channel starts 8 px from each end, the thumb's middle runs from 13 px to 13 px before the end
    def _span(self):
        n = self.get_allocated_height() if self.vertical else self.get_allocated_width()
        return 13, max(1, n - 27)

    def _pos(self, v):
        a, s = self._span()
        return int(math.floor(a + s * ((1 - v) if self.vertical else v) + 0.5))

    def set_value(self, v):
        v = max(0.0, min(1.0, v))
        if abs(v - self.value) > 1e-6:
            self.value = v
            self.queue_draw()

    def _user(self, v):
        v = max(0.0, min(1.0, v))
        if abs(v - self.value) > 1e-6:
            self.value = v
            self.queue_draw()
            self.emit("moved")

    def _draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        on = self.is_sensitive()
        a, s = self._span()
        n, tick = self.intervals, BLACK if on else SHADOW
        p = self._pos(self.value)
        if self.vertical:
            self._sunk(cr, 18, 8, 4, H - 16)
            for k in range(n + 1):
                y = int(math.ceil(a + s * k / n - 1e-6))
                e = 1 if k in (0, n) else 0
                fill(cr, 6 - e, y, 3 + e, 1, tick)
                fill(cr, 32, y, 3 + e, 1, tick)
            x, y = 10, p - 5
            self._face(cr, on, [(x, y, 21, 11)])
            fill(cr, x, y, 20, 1, HILIGHT); fill(cr, x, y, 1, 10, HILIGHT)
            fill(cr, x + 1, y + 9, 19, 1, SHADOW); fill(cr, x + 19, y + 1, 1, 9, SHADOW)
            fill(cr, x, y + 10, 21, 1, DKSHADOW); fill(cr, x + 20, y, 1, 11, DKSHADOW)
        else:
            self._sunk(cr, 8, 9, W - 16, 4)
            for k in range(n + 1):
                x = int(math.ceil(a + s * k / n - 1e-6))
                fill(cr, x, 24, 1, 4 if k in (0, n) else 3, tick)
            x, y = p - 5, 2
            self._face(cr, on, [(x, y, 11, 16)] + [(x + 1 + i, y + 16 + i, 9 - 2 * i, 1) for i in range(5)])
            fill(cr, x, y, 10, 1, HILIGHT); fill(cr, x, y, 1, 16, HILIGHT)
            fill(cr, x + 10, y, 1, 16, DKSHADOW); fill(cr, x + 9, y + 1, 1, 15, SHADOW)
            for i in range(5):
                fill(cr, x + 1 + i, y + 16 + i - (1 if i == 5 else 0), 1, 1, HILIGHT)
                fill(cr, x + 9 - i, y + 16 + i, 1, 1, DKSHADOW)
                if i < 4:
                    fill(cr, x + 8 - i, y + 16 + i, 1, 1, SHADOW)
            fill(cr, x + 5, y + 20, 1, 1, DKSHADOW)
        top = self.get_toplevel()
        if self.has_focus() and isinstance(top, Gtk.Window) and top.get_focus_visible():
            focus_rect(cr, 0, 0, W, H)
        return True

    @staticmethod
    def _sunk(cr, x, y, w, h):
        """The channel: EDGE_SUNKEN around one empty pixel line."""
        fill(cr, x, y, w - 1, 1, SHADOW); fill(cr, x, y, 1, h - 1, SHADOW)
        fill(cr, x, y + h - 1, w, 1, HILIGHT); fill(cr, x + w - 1, y, 1, h, HILIGHT)
        fill(cr, x + 1, y + 1, w - 3, 1, DKSHADOW); fill(cr, x + 1, y + 1, 1, h - 3, DKSHADOW)

    def _face(self, cr, on, rects):
        for x, y, w, h in rects:
            fill(cr, x, y, w, h, FACE)
            if not on or self.drag is not None:             # 50 % pattern while it is held, and when greyed
                cr.set_source_rgb(*HILIGHT)
                for j in range(y, y + h):
                    for i in range(x + (x + y + j) % 2, x + w, 2):
                        cr.rectangle(i, j, 1, 1)
                cr.fill()

    def _along(self, ev):
        return ev.y if self.vertical else ev.x

    def _press(self, w, ev):
        if ev.button != 1 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        self.grab_focus()
        d = self._along(ev) - self._pos(self.value)
        if abs(d) <= 5.5:
            self.drag = d
            self.queue_draw()
        else:
            up = d < 0 if self.vertical else d > 0
            self._user(self.value + (self.page if up else -self.page))
            self._auto(ev, 400)
        return True

    def _auto(self, ev, ms):
        """Holding the button in the channel pages until the thumb is under the pointer."""
        at = self._along(ev)

        def go():
            self.channel = 0
            d = at - self._pos(self.value)
            if abs(d) > 5.5:
                up = d < 0 if self.vertical else d > 0
                self._user(self.value + (self.page if up else -self.page))
                self.channel = GLib.timeout_add(80, go)
            return False
        self.channel = GLib.timeout_add(ms, go)

    def _release(self, *_):
        if self.channel:
            GLib.source_remove(self.channel)
            self.channel = 0
        if self.drag is not None:
            self.drag = None
            self.queue_draw()
        return True

    def _motion(self, w, ev):
        if self.drag is not None:
            a, s = self._span()
            v = (self._along(ev) - self.drag - a) / s
            self._user(1 - v if self.vertical else v)
        return True

    def _scroll(self, w, ev):
        ok, dx, dy = ev.get_scroll_deltas()
        d = {Gdk.ScrollDirection.UP: 1, Gdk.ScrollDirection.DOWN: -1, Gdk.ScrollDirection.RIGHT: 1,
             Gdk.ScrollDirection.LEFT: -1}.get(ev.direction, (dx - dy) if ok else 0)
        self._user(self.value + d * self.line)
        return True

    def _key(self, w, ev):
        K, v = Gdk, self.value
        step = {K.KEY_Up: self.line, K.KEY_KP_Up: self.line, K.KEY_Down: -self.line, K.KEY_KP_Down: -self.line,
                K.KEY_Right: self.line, K.KEY_KP_Right: self.line, K.KEY_Left: -self.line, K.KEY_KP_Left: -self.line,
                K.KEY_Page_Up: self.page, K.KEY_Page_Down: -self.page, K.KEY_Home: 1.0 if self.vertical else -1.0,
                K.KEY_End: -1.0 if self.vertical else 1.0}.get(ev.keyval)
        if step is None or ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        self._user(v + step)
        return True
