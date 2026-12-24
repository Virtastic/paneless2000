# Windows 2000 comdlg32 / comctl32 5.81 controls drawn with cairo so that every pixel matches
# (combo boxes with their drop-down lists, flat toolbar buttons, the Places bar, size grip,
# message boxes).  Geometry is in logical pixels; GDK_SCALE=2 doubles it crisply.
import os
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GObject, GLib, Gio, GdkPixbuf
import cairo

from . import RES
import w2kdraw as D   # explorer workstream

ROW_ICON_H = 16        # combo list row with a 16x16 icon (Look in)
ROW_TEXT_H = 13        # combo list row, text only (Files of type) = Tahoma 8 line height


def res_png(name):
    return os.path.join(RES, name + '.png')


_res_cache = {}


def res_surface(name, scale):
    """A 1x bitmap from res/, pixel-doubled with nearest at 2x (pixel art stays crisp)."""
    key = (name, scale)
    if key not in _res_cache:
        try:
            hi = os.path.join(RES, '%s@%d.png' % (name, scale))
            use_hi = scale > 1 and os.path.exists(hi)
            pb = GdkPixbuf.Pixbuf.new_from_file(hi if use_hi else res_png(name))
            if scale != 1 and not use_hi:
                pb = pb.scale_simple(pb.get_width() * scale, pb.get_height() * scale, GdkPixbuf.InterpType.NEAREST)
            _res_cache[key] = Gdk.cairo_surface_create_from_pixbuf(pb, scale, None)
        except GLib.Error:
            _res_cache[key] = None
    return _res_cache[key]


def paint(cr, surf, x, y):
    if surf is None:
        return
    cr.save()
    cr.set_source_surface(surf, x, y)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()


def focus_text_rect(cr, x, y, w, h):
    D.dotted_rect(cr, x, y, w, h, (1, 1, 1))


# ---------------------------------------------------------------------------------------------
class DropList(Gtk.Window):
    """The list that drops from a combo box: 1 px black frame, white, hot item highlighted."""
    __gsignals__ = {'chosen': (GObject.SignalFlags.RUN_FIRST, None, (int,))}

    MAX_ROWS = 30

    def __init__(self, owner, items, current, width, row_h):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.owner = owner
        self.items = items
        self.cur = current
        self.row_h = row_h
        self.set_transient_for(owner.get_toplevel())
        self.set_type_hint(Gdk.WindowTypeHint.COMBO)
        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK |
                             Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.SCROLL_MASK)
        self.area.connect('draw', self._draw)
        self.area.connect('motion-notify-event', self._motion)
        self.area.connect('button-release-event', self._release)
        n = len(items)
        h = n * row_h + 2
        if n > self.MAX_ROWS:
            sw = Gtk.ScrolledWindow()
            sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.area.set_size_request(width - 2 - 16, n * row_h)
            sw.add(self.area)
            box = Gtk.Box()
            box.set_border_width(1)
            box.pack_start(sw, True, True, 0)
            box.connect('draw', self._frame)
            self.add(box)
            h = self.MAX_ROWS * row_h + 2
        else:
            self.add(self.area)
        self.set_size_request(width, h)
        self.connect('button-press-event', self._outside)
        self.connect('key-press-event', self._key)
        self.connect('grab-broken-event', lambda *a: self.close_list())

    def _frame(self, w, cr):
        a = w.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, (0, 0, 0))
        return False

    def popup(self, x, y):
        self.move(x, y)
        self.show_all()
        win = self.get_window()
        seat = Gdk.Display.get_default().get_default_seat()
        seat.grab(win, Gdk.SeatCapabilities.ALL, True, None, None, None)
        self.grab_add()

    def close_list(self, chosen=-1):
        self.grab_remove()
        seat = Gdk.Display.get_default().get_default_seat()
        seat.ungrab()
        self.hide()
        if chosen >= 0:
            self.emit('chosen', chosen)         # before destroy(), which takes the handlers away
        self.destroy()
        self.owner._list_closed()

    def _outside(self, w, ev):
        a = self.get_allocation()
        if not (0 <= ev.x < a.width and 0 <= ev.y < a.height):
            self.close_list()
            return True
        return False

    def _key(self, w, ev):
        k = ev.keyval
        if k == Gdk.KEY_Escape:
            self.close_list()
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self.close_list(self.cur)
        elif k in (Gdk.KEY_Up, Gdk.KEY_Down):
            self.cur = max(0, min(len(self.items) - 1, self.cur + (1 if k == Gdk.KEY_Down else -1)))
            self.area.queue_draw()
        return True

    def _row(self, y):
        i = int(y // self.row_h)
        return i if 0 <= i < len(self.items) else -1

    def _motion(self, w, ev):
        i = self._row(ev.y - (0 if self.area.get_parent() is not self else 1))
        if i >= 0 and i != self.cur:
            self.cur = i
            self.area.queue_draw()
        return True

    def _release(self, w, ev):
        i = self._row(ev.y - (0 if self.area.get_parent() is not self else 1))
        if i >= 0:
            self.close_list(i)
        return True

    def _draw(self, w, cr):
        a = w.get_allocation()
        framed = w.get_parent() is self
        D.fill(cr, 0, 0, a.width, a.height, (0, 0, 0) if framed else D.WINDOW)
        o = 1 if framed else 0
        if framed:
            D.fill(cr, 1, 1, a.width - 2, a.height - 2, D.WINDOW)
        sc = w.get_scale_factor()
        for i, it in enumerate(self.items):
            text, icon, indent = it
            y = o + i * self.row_h
            x = o + indent * 10
            sel = i == self.cur
            lo = D.layout(w, text)
            tw, th = D.text_size(lo)
            if icon is not None:
                s = D.icon_surface(icon, 16, sc)
                D.paint_icon(cr, s, x + 2, y, selected=sel, size=16)
                tx = x + 2 + 16 + 3
                if sel:
                    D.fill(cr, tx - 1, y + 1, tw + 3, self.row_h - 2, D.SEL)
                D.draw_layout(cr, lo, tx, y + (self.row_h - th) // 2, D.SELTEXT if sel else D.TEXT)
            else:
                if sel:
                    D.fill(cr, o, y, a.width - 2 * o, self.row_h, D.SEL)
                D.draw_layout(cr, lo, o + 2, y + (self.row_h - th) // 2, D.SELTEXT if sel else D.TEXT)
        return True


# ---------------------------------------------------------------------------------------------
def draw_drop_button(cr, x, y, w, h, pressed):
    """Combo box drop button: a push button with the 7x4 black arrow (pressed = flat shadow)."""
    D.fill(cr, x, y, w, h, D.FACE)
    if pressed:
        D.edge(cr, x, y, w, h, D.SHADOW, D.SHADOW)
        o = 1
    else:
        D.raised_button(cr, x, y, w, h)
        o = 0
    D.arrow_down(cr, x + w // 2 - 1 + o, y + (h - 4) // 2 + o, D.TEXT, 4)


class DropCombo(Gtk.DrawingArea):
    """CBS_DROPDOWNLIST combo box (Look in / Files of type / Save as type), height 22 or 21."""
    __gsignals__ = {'changed': (GObject.SignalFlags.RUN_FIRST, None, (int,))}

    def __init__(self, height=22, row_h=ROW_TEXT_H, icons=False):
        super().__init__()
        self.items = []          # (text, icon, indent)
        self.active = -1
        self.icons = icons
        self.row_h = row_h
        self.pressed = False
        self.popup_w = None
        self.set_can_focus(True)
        self.set_size_request(-1, height)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        self.connect('key-press-event', self._key)
        self.connect('focus-in-event', lambda *a: self.queue_draw())
        self.connect('focus-out-event', lambda *a: self.queue_draw())

    def set_items(self, items, active=0):
        self.items = list(items)
        self.active = active if items else -1
        self.queue_draw()

    def set_active(self, i, emit=True):
        if 0 <= i < len(self.items):
            self.active = i
            self.queue_draw()
            if emit:
                self.emit('changed', i)

    def _press(self, w, ev):
        if ev.button != 1:
            return False
        self.grab_focus()
        self.open_list()
        return True

    def open_list(self):
        if not self.items:
            return
        self.pressed = True
        self.queue_draw()
        a = self.get_allocation()
        win = self.get_window()
        ox, oy = win.get_origin()[1:]
        x, y = self.translate_coordinates(self.get_toplevel(), 0, 0)
        top = self.get_toplevel().get_window().get_origin()[1:]
        lst = DropList(self, self.items, self.active, self.popup_w or a.width, self.row_h)
        lst.connect('chosen', lambda l, i: self.set_active(i))
        lst.popup(top[0] + x, top[1] + y + a.height)

    def _list_closed(self):
        self.pressed = False
        self.queue_draw()

    def _key(self, w, ev):
        k = ev.keyval
        alt = ev.state & Gdk.ModifierType.MOD1_MASK
        if k == Gdk.KEY_F4 or (alt and k in (Gdk.KEY_Down, Gdk.KEY_Up)):
            self.open_list()
        elif k in (Gdk.KEY_Down, Gdk.KEY_Right):
            self.set_active(min(len(self.items) - 1, self.active + 1))
        elif k in (Gdk.KEY_Up, Gdk.KEY_Left):
            self.set_active(max(0, self.active - 1))
        elif k == Gdk.KEY_Home:
            self.set_active(0)
        elif k == Gdk.KEY_End:
            self.set_active(len(self.items) - 1)
        else:
            return False
        return True

    def _draw(self, w, cr):
        a = w.get_allocation()
        W, H = a.width, a.height
        D.fill(cr, 0, 0, W, H, D.WINDOW)
        D.sunken_field(cr, 0, 0, W, H)
        bw = 16
        draw_drop_button(cr, W - 2 - bw, 2, bw, H - 4, self.pressed)
        if 0 <= self.active < len(self.items):
            text, icon, indent = self.items[self.active]
            lo = D.layout(w, D.win_ellipsize(w, text, None, W - 2 - bw - 26))
            tw, th = D.text_size(lo)
            focus = self.has_focus() and not self.pressed
            if self.icons:
                s = D.icon_surface(icon, 16, w.get_scale_factor()) if icon else None
                D.paint_icon(cr, s, 6, (H - 16) // 2, size=16)
                tx = 6 + 16 + 4
            else:
                tx = 4
            ty = (H - th) // 2
            if focus:
                D.fill(cr, tx - 1, 3, (W - 2 - bw - 1) - (tx - 1) if not self.icons else tw + 3, H - 6, D.SEL)
                focus_text_rect(cr, tx - 1, 3, (W - 2 - bw - 1) - (tx - 1) if not self.icons else tw + 3, H - 6)
            D.draw_layout(cr, lo, tx, ty, D.SELTEXT if focus else D.TEXT)
        return True


class EntryCombo(Gtk.Box):
    """CBS_DROPDOWN combo box (File name): an edit field in a sunken frame plus a drop button."""
    __gsignals__ = {'chosen': (GObject.SignalFlags.RUN_FIRST, None, (str,))}

    def __init__(self, height=22):
        super().__init__()
        self.mru = []
        self.pressed = False
        self.set_size_request(-1, height)
        self.entry = Gtk.Entry()
        self.entry.set_has_frame(False)
        self.entry.get_style_context().add_class('ment2k-filedlg-entry')
        self.entry.set_width_chars(1)
        self.entry.set_margin_start(3)
        self.entry.set_margin_top(2)
        self.entry.set_margin_bottom(2)
        self.entry.get_style_context().add_class('ment2k-filedlg-name')
        self.pack_start(self.entry, True, True, 0)
        self.drop = Gtk.DrawingArea()
        self.drop.set_size_request(16 + 2, -1)
        self.drop.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.drop.connect('draw', self._draw_drop)
        self.drop.connect('button-press-event', self._press)
        self.pack_start(self.drop, False, False, 0)
        self.connect('draw', self._draw)

    def _draw(self, w, cr):
        a = w.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, D.WINDOW)
        D.sunken_field(cr, 0, 0, a.width, a.height)
        return False

    def _draw_drop(self, w, cr):
        a = w.get_allocation()
        draw_drop_button(cr, 0, 2, a.width - 2, a.height - 4, self.pressed)
        return True

    def _press(self, w, ev):
        if not self.mru:
            return True
        self.pressed = True
        self.drop.queue_draw()
        a = self.get_allocation()
        x, y = self.translate_coordinates(self.get_toplevel(), 0, 0)
        top = self.get_toplevel().get_window().get_origin()[1:]
        lst = DropList(self, [(m, None, 0) for m in self.mru], -1, a.width, ROW_TEXT_H)
        lst.connect('chosen', lambda l, i: (self.entry.set_text(self.mru[i]), self.emit('chosen', self.mru[i])))
        lst.popup(top[0] + x, top[1] + y + a.height)
        return True

    def _list_closed(self):
        self.pressed = False
        self.drop.queue_draw()


# ---------------------------------------------------------------------------------------------
class TbBtn(Gtk.DrawingArea):
    """comctl32 flat toolbar button (TBSTYLE_FLAT), 23x22, 16x16 bitmap, optional drop arrow."""
    __gsignals__ = {'clicked': (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, icon, tip, arrow=False, disabled_icon=None):
        super().__init__()
        self.icon = icon
        self.dicon = disabled_icon
        self.arrow = arrow
        self.sens = True
        self.hot = False
        self.down = False
        self.set_size_request(30 if arrow else 23, 22)
        self.set_tooltip_text(tip)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect('draw', self._draw)
        self.connect('enter-notify-event', lambda w, e: self._hot(True))
        self.connect('leave-notify-event', lambda w, e: self._hot(False))
        self.connect('button-press-event', self._press)
        self.connect('button-release-event', self._release)

    def set_sens(self, s):
        self.sens = s
        if not s:
            self.hot = self.down = False
        self.queue_draw()

    def _hot(self, h):
        self.hot = h and self.sens
        self.queue_draw()

    def _press(self, w, ev):
        if ev.button == 1 and self.sens:
            self.down = True
            self.queue_draw()
            if self.arrow:
                self.emit('clicked')
        return True

    def _release(self, w, ev):
        was = self.down
        self.down = False
        self.queue_draw()
        if was and self.hot and not self.arrow:
            self.emit('clicked')
        return True

    def _draw(self, w, cr):
        a = w.get_allocation()
        sc = w.get_scale_factor()
        if self.down:
            D.sunken_thin(cr, 0, 0, a.width, a.height)
        elif self.hot:
            D.raised_thin(cr, 0, 0, a.width, a.height)
        o = 1 if self.down else 0
        name = self.icon if self.sens or not self.dicon else self.dicon
        s = res_surface(name, sc)
        if self.sens or self.dicon:
            paint(cr, s, 3 + o, 3 + o)
        else:
            # Win2K disabled bitmap: white embossed copy + grey shape
            cr.save()
            cr.push_group()
            paint(cr, s, 4, 4)
            cr.set_operator(cairo.OPERATOR_IN)
            cr.set_source_rgb(1, 1, 1)
            cr.paint()
            cr.pop_group_to_source()
            cr.paint()
            cr.push_group()
            paint(cr, s, 3, 3)
            cr.set_operator(cairo.OPERATOR_IN)
            cr.set_source_rgb(*D.SHADOW)
            cr.paint()
            cr.pop_group_to_source()
            cr.paint()
            cr.restore()
        if self.arrow:
            paint(cr, res_surface('droparrow', sc), 22 + o, 11 + o)
        return True


# ---------------------------------------------------------------------------------------------
class PlacesBar(Gtk.DrawingArea):
    """The Places bar: #808080 sunken panel, 83x52 buttons, 32x32 icons, white labels."""
    __gsignals__ = {'place': (GObject.SignalFlags.RUN_FIRST, None, (str,))}
    ITEM_H = 52

    def __init__(self, places):
        super().__init__()
        self.places = places     # [(uri, label, icon name or 'res:history32')]
        self.current = None
        self.hot = -1
        self.down = -1
        self.set_size_request(87, -1)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect('draw', self._draw)
        self.connect('motion-notify-event', self._motion)
        self.connect('leave-notify-event', lambda *a: self._set_hot(-1))
        self.connect('button-press-event', self._press)
        self.connect('button-release-event', self._release)

    def set_current(self, uri):
        self.current = uri
        self.queue_draw()

    def _at(self, y):
        i = int((y - 2) // self.ITEM_H)
        return i if 0 <= i < len(self.places) and y >= 2 else -1

    def _set_hot(self, i):
        if i != self.hot:
            self.hot = i
            self.queue_draw()

    def _motion(self, w, ev):
        self._set_hot(self._at(ev.y))
        return True

    def _press(self, w, ev):
        if ev.button == 1:
            self.down = self._at(ev.y)
            self.queue_draw()
        return True

    def _release(self, w, ev):
        i = self.down
        self.down = -1
        self.queue_draw()
        if i >= 0 and i == self._at(ev.y):
            self.emit('place', self.places[i][0])
        return True

    def _draw(self, w, cr):
        a = w.get_allocation()
        sc = w.get_scale_factor()
        D.fill(cr, 0, 0, a.width, a.height, D.SHADOW)
        D.sunken_field(cr, 0, 0, a.width, a.height)
        cr.save()
        cr.rectangle(2, 2, a.width - 4, a.height - 4)
        cr.clip()
        for i, (uri, label, icon) in enumerate(self.places):
            x, y, iw, ih = 2, 2 + i * self.ITEM_H, a.width - 4, self.ITEM_H
            sel = uri == self.current
            if sel or self.down == i:
                D.edge(cr, x, y, iw, ih, D.DKSHADOW, D.HILIGHT)
            elif self.hot == i:
                D.edge(cr, x, y, iw, ih, D.HILIGHT, D.DKSHADOW)
            if icon.startswith('res:'):
                s = res_surface(icon[4:], sc)
            else:
                s = D.icon_surface(icon, 32, sc)
            o = 1 if (sel or self.down == i) else 0
            paint(cr, s, x + (iw - 32) // 2 + o, y + 3 + o)
            text = D.win_ellipsize(w, label, None, iw - 6)
            lo = D.layout(w, text)
            tw, th = D.text_size(lo)
            D.draw_layout(cr, lo, x + (iw - tw) // 2 + o, y + 36 + o, D.HILIGHT)
        cr.restore()
        return True


class SizeGrip(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.set_size_request(13, 13)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        self.connect('realize', lambda w: w.get_window().set_cursor(
            Gdk.Cursor.new_from_name(w.get_display(), 'se-resize')))

    def _press(self, w, ev):
        if ev.button == 1:
            self.get_toplevel().begin_resize_drag(Gdk.WindowEdge.SOUTH_EAST, ev.button,
                                                  int(ev.x_root), int(ev.y_root), ev.time)
        return True

    def _draw(self, w, cr):
        a = w.get_allocation()
        W, H = a.width, a.height
        # DFCS_SCROLLSIZEGRIP: three diagonal white/grey line pairs
        for k in range(3):
            for j, c in enumerate((D.HILIGHT, D.SHADOW, D.SHADOW)):
                d = 12 - 4 * k - j
                for t in range(d):
                    D.fill(cr, W - 1 - t, H - 1 - (d - 1 - t), 1, 1, c)
        return True


# ---------------------------------------------------------------------------------------------
def push_button(label, w=75, h=23):
    b = Gtk.Button(label=label)
    b.set_use_underline(True)
    b.set_size_request(w, h)
    b.set_can_default(True)
    b.get_style_context().add_class('ment2k-filedlg-button')
    return b


def plain_label(text, xalign=0.0):
    l = Gtk.Label(label=text)
    l.set_use_underline(True)
    l.set_xalign(xalign)
    l.get_style_context().add_class('ment2k-filedlg-label')
    return l


CSS = b"""
.ment2k-filedlg-entry, .ment2k-filedlg-entry:focus { border: none; box-shadow: none; background: #ffffff;
  padding: 0; margin: 0; min-height: 0; outline: none; }
/* the text of an edit field stands 1 px below the middle (measured) */
.ment2k-filedlg-name, .ment2k-filedlg-name:focus { padding-top: 2px; }
.ment2k-filedlg-label { padding: 0; margin: 0; }
button.ment2k-filedlg-button { margin: 0; padding: 1px 6px 3px 6px; min-width: 61px; min-height: 17px; }
.ment2k-filedlg-face { background-color: #d4d0c8; }
/* comdlg32's templates say "MS Shell Dlg" without the shell font: Microsoft Sans Serif */
.ment2k-filedlg-face, .ment2k-filedlg-face * { font-family: "MENT2K MS Shell Dlg", Tahoma; font-size: 8pt; }
.ment2k-filedlg-face .ment2k-filedlg-icontitle { font-family: Tahoma; }     /* the list has the icon title font */
notebook.ment2k-filedlg-nb > stack { margin: 0; padding: 3px; border-style: solid; border-width: 1px;
  border-color: #ffffff #000000 #000000 #ffffff; box-shadow: inset -1px -1px #808080; background-color: #d4d0c8; }
"""
_css_done = False


def install_css():
    global _css_done
    if _css_done:
        return
    p = Gtk.CssProvider()
    p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _css_done = True


def set_transient_for_xid(win, parent):
    """parent: 'x11:<hex>' (portal handle) or an int XID."""
    if not parent:
        return
    try:
        if isinstance(parent, str):
            if not parent.startswith('x11:'):
                return
            xid = int(parent[4:], 16)
        else:
            xid = int(parent)
        if not xid:
            return
        gi.require_version('GdkX11', '3.0')
        from gi.repository import GdkX11
        disp = Gdk.Display.get_default()
        if not isinstance(disp, GdkX11.X11Display):
            return
        foreign = GdkX11.X11Window.foreign_new_for_display(disp, xid)
        if foreign is None:
            return

        def on_realize(w):
            w.get_window().set_transient_for(foreign)
        if win.get_realized():
            on_realize(win)
        else:
            win.connect('realize', on_realize)
        win._foreign_parent = foreign
        win.set_position(Gtk.WindowPosition.CENTER)
    except Exception:
        pass


# ---------------------------------------------------------------------------------------------
def message_box(parent, title, text, icon='warning', buttons=('OK',), default=0):
    """Win2K MessageBox: icon at (11,11), text right of it, push buttons centred; returns index
    of the button pressed (or len(buttons)-1 / -1 when closed)."""
    dlg = Gtk.Window(title=title)
    dlg.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    dlg.set_resizable(False)
    dlg.set_modal(True)
    dlg.set_skip_taskbar_hint(True)
    if parent is not None:
        dlg.set_transient_for(parent)
        dlg.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    else:
        dlg.set_position(Gtk.WindowPosition.CENTER)
    result = [-1]
    loop = GLib.MainLoop()
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    box.get_style_context().add_class('ment2k-filedlg-face')
    top = Gtk.Box(spacing=0)
    top.set_margin_start(11)
    top.set_margin_top(11)
    top.set_margin_end(11)
    names = {'warning': 'dialog-warning', 'error': 'dialog-error', 'info': 'dialog-information',
             'question': 'dialog-question'}
    img = Gtk.Image.new_from_icon_name(names.get(icon, icon), Gtk.IconSize.DIALOG)
    img.set_pixel_size(32)
    img.set_valign(Gtk.Align.START)
    top.pack_start(img, False, False, 0)
    lbl = Gtk.Label(label=text)
    lbl.set_xalign(0)
    lbl.set_yalign(0)
    lbl.set_line_wrap(True)
    lbl.set_max_width_chars(70)
    lbl.set_margin_start(19)                       # text at x 65 of the window; same measures as theme-fixes' message box module
    low = lbl.get_preferred_height()[1] < 32
    lbl.set_valign(Gtk.Align.CENTER if low else Gtk.Align.START)
    top.pack_start(lbl, True, True, 0)
    box.pack_start(top, False, False, 0)
    bb = Gtk.Box(spacing=6)
    bb.set_halign(Gtk.Align.CENTER)
    bb.set_margin_top(17)
    bb.set_margin_bottom(11 if low else 13)
    btns = []
    for i, label in enumerate(buttons):
        b = push_button(label)
        b.connect('clicked', lambda b, i=i: (result.__setitem__(0, i), dlg.destroy()))
        bb.pack_start(b, False, False, 0)
        btns.append(b)
    box.pack_start(bb, False, False, 0)
    dlg.add(box)
    dlg.connect('destroy', lambda *a: loop.quit())

    def key(_w, e):
        if e.keyval == Gdk.KEY_Escape:
            dlg.destroy()
            return True
        if not e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):      # Windows takes the letter alone, too
            c = chr(Gdk.keyval_to_unicode(e.keyval) or 0).lower()
            for b, label in zip(btns, buttons):
                i = label.find('_')
                if i >= 0 and label[i + 1:i + 2].lower() == c:
                    b.clicked()
                    return True
        return False
    dlg.connect('key-press-event', key)
    dlg.show_all()
    dlg.set_focus_visible(True)                    # Windows always shows the dotted rectangle
    btns[default].grab_focus()
    btns[default].grab_default()
    loop.run()
    if result[0] < 0 and len(buttons) > 1:
        result[0] = len(buttons) - 1
    return result[0]
