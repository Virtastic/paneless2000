# PANELESS Explorer - window chrome: rebar bands, Standard Buttons, Address bar, throbber, status bar,
# web view pane. Geometry measured on real Windows 2000 screenshots (refs/, 1x pixels).
import math, re, sys
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GObject, GLib, Pango, Gio
from paneless_menu import popup_at
import cairo
import paneless_a11y as a11y
import w2kdraw as D
import shellns as ns
sys.path.append('/usr/lib/paneless')          # w2kthrobber, shared with Windows Update
import w2kthrobber


class Etched(Gtk.DrawingArea):
    """2 px etched line (grey over white) between rebar bands."""
    def __init__(self, vertical=False):
        super().__init__()
        self.vertical = vertical
        if vertical:
            self.set_size_request(2, -1)
        else:
            self.set_size_request(-1, 2)
        self.connect('draw', self._draw)

    def _draw(self, w, cr):
        a = self.get_allocation()
        if self.vertical:
            D.etched_v(cr, 0, 0, a.height)
        else:
            D.etched_h(cr, 0, 0, a.width)


class Grip(Gtk.DrawingArea):
    """Rebar band gripper: a 3x18 raised bar, 4 px in from the band edge."""
    def __init__(self):
        super().__init__()
        self.set_size_request(10, 22)
        self.connect('draw', self._draw)
        a11y.decor(self)

    def _draw(self, w, cr):
        D.fill(cr, 0, 0, 10, 22, D.FACE)
        D.etched_v(cr, 0, 0, 22)            # rebar left edge (grey/white)
        D.raised_thin(cr, 4, 2, 3, 18)


class Spacer(Gtk.DrawingArea):
    def __init__(self, w, h=-1):
        super().__init__()
        self.set_size_request(w, h)


class TbButton(Gtk.DrawingArea):
    """A Win2K flat toolbar button (cold/hot/disabled bitmaps, selective text on the right)."""
    __gsignals__ = {
        'clicked': (GObject.SignalFlags.RUN_FIRST, None, ()),
        'dropdown': (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        'status-text': (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }
    H = 22
    PAD_R = 9          # right padding after a label
    DROP_W = 13        # split-button arrow part

    def __init__(self, icon, label=None, tip=None, split=False, arrow=False, toggle=False, dx=0, dw=0, big=False, under=False):
        super().__init__()
        self.dx, self.dw = dx, dw      # the CD's pictures and spaces are not all the same: measured on refs/gbg-trashcan.png
        self.pic, self.under = 20 if big else 16, under and label      # Customize Toolbar: large icons; the text below the picture
        self.h = self.H + self.pic - 16 + (13 if under else 0)
        self.drop_w = self.DROP_W if label and not under else self.DROP_W - 1
        self.icon = icon
        self.label = label
        self.tip = tip
        self.split = split
        self.arrow = arrow
        self.toggle = toggle
        self.checked = False
        self.sensitive = True
        self.hot = False
        self.hot_part = 0      # 0 main, 1 dropdown
        self.pressed = 0       # 0 none, 1 main, 2 dropdown
        self.set_has_tooltip(bool(tip))
        if tip:
            self.set_tooltip_text(tip)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        self.connect('button-release-event', self._release)
        self.connect('enter-notify-event', self._enter)
        self.connect('leave-notify-event', self._leave)
        self.connect('motion-notify-event', self._motion)
        a11y.live(self, lambda: ('toggle button' if self.toggle else 'push button', self.label or self.tip or '',
                                 'p' + ('P' if self.checked or self.pressed == 1 else '') + ('' if self.sensitive else 'd')), self._read)
        self._lo = None
        self.connect('realize', lambda *a: self._size())
        self._size()

    def _read(self):
        """pressed by a screen reader"""
        if self.sensitive:
            self.emit('dropdown', None) if self.arrow and not self.split else self.emit('clicked')

    def _text_w(self):
        if not self.label:
            return 0
        if self._lo is None:
            self._lo = D.layout(self, self.label)
        return D.text_size(self._lo)[0]

    def main_w(self):
        if self.under:
            return max(self._text_w() + 8, self.pic + 8 + (9 if self.arrow else 0))
        if self.label:
            return 4 + self.pic + 2 + self._text_w() + (5 if self.split else self.PAD_R) + self.dw
        if self.arrow:
            return 4 + self.pic + 2 + 5 + 4
        return self.pic + 8 + self.dw

    def _size(self):
        w = self.main_w() + (self.drop_w if self.split else 0)
        self.set_size_request(w, self.h)

    def set_sensitive_(self, s):
        if s != self.sensitive:
            self.sensitive = s
            if not s:
                self.hot = False
                self.pressed = 0
            self.queue_draw()

    def set_checked(self, c):
        if c != self.checked:
            self.checked = c
            self.queue_draw()

    def _part(self, x):
        return 1 if self.split and x >= self.main_w() else 0

    def _enter(self, w, ev):
        if self.sensitive:
            self.hot = True
            self.hot_part = self._part(ev.x)
            self.queue_draw()
        if self.tip:
            self.emit('status-text', self.tip)

    def _leave(self, w, ev):
        self.hot = False
        if self.pressed == 1 and not self.toggle:
            pass
        self.queue_draw()
        self.emit('status-text', '')

    def _motion(self, w, ev):
        p = self._part(ev.x)
        if p != self.hot_part:
            self.hot_part = p
            self.queue_draw()

    def _press(self, w, ev):
        if ev.button == 3:
            return False                                        # the bars' own menu
        if not self.sensitive or ev.button != 1:
            return True
        part = self._part(ev.x)
        if part == 1 or (self.arrow and not self.split):
            self.pressed = 2 if part == 1 else 1
            self.queue_draw()
            self.emit('dropdown', ev)
            self.pressed = 0
            self.hot = False
            self.queue_draw()
            return True
        self.pressed = 1
        self.queue_draw()
        return True

    def _release(self, w, ev):
        if self.pressed == 1:
            self.pressed = 0
            a = self.get_allocation()
            inside = 0 <= ev.x < a.width and 0 <= ev.y < a.height
            self.queue_draw()
            if inside and self.sensitive:
                self.emit('clicked')
        return True

    def _draw(self, w, cr):
        a = self.get_allocation()
        W, H = a.width, a.height
        mw = self.main_w()
        D.fill(cr, 0, 0, W, H, D.FACE)
        down = self.pressed == 1 or (self.checked and not self.pressed)
        if self.checked:
            D.checker(cr, 2, 2, mw - 4, H - 4)
            D.sunken_thin(cr, 0, 0, mw, H)
        elif self.pressed == 1:
            D.sunken_thin(cr, 0, 0, mw, H)
        elif self.hot and self.sensitive:
            D.raised_thin(cr, 0, 0, mw, H)
        if self.split:
            if self.pressed == 2:
                D.sunken_thin(cr, mw, 0, self.drop_w, H)
            elif self.hot and self.sensitive:
                D.raised_thin(cr, mw, 0, self.drop_w, H)
        off = 1 if down else 0
        st = 'disabled' if not self.sensitive else ('hot' if (self.hot or self.checked or self.pressed) else 'cold')
        surf = D.res_surface('tb%s/%s-%s.png' % ('20' if self.pic == 20 else '', self.icon, st), self.get_scale_factor())
        px = (mw - self.pic - (9 if self.arrow else 0)) // 2 if self.under else 5 + self.dx
        D.paint_surface(cr, surf, px + off, 3 + off)       # (the button's frame begins one pixel before the comctl32 padding)
        if self.label:
            tx = 5 + self.pic + 2 + off
            lo = self._lo or D.layout(self, self.label)
            th = D.text_size(lo)[1]
            ty = (H - th) // 2 + off
            if self.under:
                tx, ty = (mw - self._text_w()) // 2 + off, H - th - 3 + off
            if self.sensitive:
                D.draw_layout(cr, lo, tx, ty, D.TEXT)
            else:
                D.draw_layout(cr, lo, tx + 1, ty + 1, D.HILIGHT)
                D.draw_layout(cr, lo, tx, ty, D.SHADOW)
        col = D.TEXT if self.sensitive else D.SHADOW
        if self.split:
            my = H // 2 - 1
            ax = mw + 7 + (1 if self.pressed == 2 else 0)
            if not self.sensitive:
                D.arrow_down(cr, ax + 1, my + 1, D.HILIGHT)
            D.arrow_down(cr, ax, my + (1 if self.pressed == 2 else 0), col)
        elif self.arrow:
            D.arrow_down(cr, px + self.pic + 4 + off, (self.pic // 2 + 2) + off, col)
        return False


class TbSeparator(Gtk.DrawingArea):
    def __init__(self, w=8, h=22):
        super().__init__()
        a11y.decor(self)
        self.set_size_request(w, h)
        self.connect('draw', lambda w, cr: (D.fill(cr, 0, 0, 8, h, D.FACE), D.etched_v(cr, 4, 2, h - 4)) and False)


class Throbber(Gtk.DrawingArea):
    """The Windows flag box at the right end of the menu band; waves while a folder loads."""
    def __init__(self):
        super().__init__()
        self.set_size_request(38, 22)
        self.connect('draw', self._draw)
        a11y.decor(self)
        self.moving = w2kthrobber.Throbber(self, D.RES)
        self._busy_since = self._end = 0

    def start(self):
        if self._end:                           # the last folder's flag still runs: go on
            GLib.source_remove(self._end)
            self._end = 0
        self._busy_since = GLib.get_monotonic_time()
        self.moving.start()

    def stop(self):
        # a folder on this disk is there at once: the flag moves for at least 0.6 s
        left = 600 - (GLib.get_monotonic_time() - self._busy_since) // 1000
        if self._end:
            return
        if self.moving.timer and left > 0:
            self._end = GLib.timeout_add(int(left), self._stop_now)
        else:
            self._stop_now()

    def _stop_now(self):
        self._end = 0
        self.moving.stop()
        return False

    def _draw(self, w, cr):
        a = self.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, (0, 0, 0))
        if not self.moving.draw(cr):
            surf = D.res_surface('throbber.png', self.get_scale_factor())
            if surf is not None:
                D.paint_surface(cr, surf, 0, 0)
        return False


class AddressBar(Gtk.Box):
    """'Address' label + combo (icon, path text, dropdown of the namespace) + Go button."""
    __gsignals__ = {
        'navigate': (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        'go-text': (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.uri = None
        lbl = Gtk.Label(label='Address')
        lbl.set_use_underline(False)
        lbl.set_margin_start(1)
        lbl.set_margin_end(4)
        lbl.get_style_context().add_class('paneless-plain')
        self.pack_start(lbl, False, False, 0)
        self.field = Gtk.EventBox()
        self.field.set_visible_window(False)
        fb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.field.add(fb)
        self.iconw = Gtk.DrawingArea()
        self.iconw.set_size_request(20, 18)
        self.iconw.connect('draw', self._draw_icon)
        fb.pack_start(self.iconw, False, False, 0)
        self.entry = Gtk.Entry()
        self.entry.set_has_frame(False)
        self.entry.get_style_context().add_class('paneless-address')
        self.entry.connect('activate', lambda e: self.emit('go-text', e.get_text()))
        fb.pack_start(self.entry, True, True, 0)
        self.drop = Gtk.DrawingArea()
        self.drop.set_size_request(16, 18)
        self.drop.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.drop.connect('draw', self._draw_drop)
        self.drop.connect('button-press-event', self._drop_press)
        self.drop.connect('button-release-event', lambda *a: self._set_drop_pressed(False))
        self._drop_pressed = False
        fb.pack_start(self.drop, False, False, 0)
        self.frame = Gtk.Box()
        self.frame.get_style_context().add_class('paneless-field')
        self.frame.pack_start(self.field, True, True, 0)
        fb.set_margin_start(2); fb.set_margin_end(2); fb.set_margin_top(2); fb.set_margin_bottom(2)
        self.entry.set_width_chars(4)
        self.frame.connect('draw', self._draw_frame)
        self.frame.set_size_request(-1, 22)
        self.frame.set_valign(Gtk.Align.CENTER)
        self.pack_start(self.frame, True, True, 0)
        a11y.name(self.entry, 'Address')
        a11y.decor(self.iconw)
        a11y.live(self.drop, lambda: ('push button', 'Open', ''))
        self.go = TbButton('go', 'Go', tip='Go to "%s"', dx=1)
        self.go.connect('clicked', lambda b: self.emit('go-text', self.entry.get_text()))
        self.pack_start(Spacer(2), False, False, 0)
        self.pack_start(self.go, False, False, 0)
        self.pack_start(Spacer(3), False, False, 0)

    def set_location(self, uri):
        self.uri = uri
        # Folder Options > View > "Display the full path in the address bar", off at first (shell32's own registry script): then
        # browseui asks a folder for its name inside the folder above (SHGDN_INFOLDER) and shows "WINNT", not "C:\\WINNT"
        full = getattr(self, 'full', False)
        t = ns.display_name(uri) if not full and uri.startswith(('file:', 'smb:')) else ns.win_path(uri, full=full)
        self.shown = t
        self.entry.set_text(t)
        self.go.tip = 'Go to "%s"' % t
        self.go.set_tooltip_text(self.go.tip)
        self.iconw.queue_draw()

    def _draw_frame(self, w, cr):
        a = w.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, D.WINDOW)
        D.sunken_field(cr, 0, 0, a.width, a.height)
        return False

    def _draw_icon(self, w, cr):
        if self.uri:
            s = D.icon_surface(ns.location_icon(self.uri), 16, w.get_scale_factor())
            D.paint_icon(cr, s, 1, 1, size=16)
        return False

    def _draw_drop(self, w, cr):
        a = w.get_allocation()
        # combo drop button: a raised push button (EDGE_RAISED) with a black arrow
        D.fill(cr, 0, 0, a.width, a.height, D.FACE)
        if self._drop_pressed:
            D.edge(cr, 0, 0, a.width, a.height, D.SHADOW, D.SHADOW)
            o = 1
        else:
            D.raised_button(cr, 0, 0, a.width, a.height)
            o = 0
        D.arrow_down(cr, a.width // 2 - 1 + o, a.height // 2 - 2 + o, D.TEXT, 4)
        return False

    def _set_drop_pressed(self, p):
        self._drop_pressed = p
        self.drop.queue_draw()
        return False

    def _drop_press(self, w, ev):
        self._set_drop_pressed(True)
        self._popup_tree(ev)
        GLib.timeout_add(150, self._set_drop_pressed, False)
        return True

    def _popup_tree(self, ev):
        """The Win2K address dropdown: Desktop / My Documents / My Computer (drives, current path) ..."""
        menu = Gtk.Menu()
        menu.get_style_context().add_class('paneless-address-list')
        entries = [(ns.DESKTOP, 0), (Gio.File.new_for_path(ns.DOCS).get_uri(), 1), (ns.MYCOMPUTER, 1)]
        chain = []
        u = self.uri
        while u and u not in (ns.DESKTOP, ns.MYCOMPUTER):
            chain.append(u)
            u = ns.parent_of(u)
        chain.reverse()
        for letter, name, root, icon, kind, obj in ns.DRIVES.shown():
            if root is None:
                continue
            ru = root.get_uri()
            entries.append((ru, 2))
            if chain and ns.norm_uri(chain[0]) == ns.norm_uri(ru):
                for d, cu in enumerate(chain[1:]):
                    entries.append((cu, 3 + d))
        if not ns.no_control_panel():
            entries.append((ns.CONTROLPANEL, 2))
        if chain and chain[0] == ns.CONTROLPANEL:
            entries += [(cu, 3 + d) for d, cu in enumerate(chain[1:])]
        entries.append((ns.NETWORK, 1))
        entries.append((ns.TRASH, 1))
        here = None
        for uri, depth in entries:
            mi = Gtk.MenuItem()
            box = Gtk.Box(spacing=2)
            box.set_margin_start(depth * 10)
            img = Gtk.Image.new_from_gicon(Gio.ThemedIcon.new(ns.location_icon(uri)), Gtk.IconSize.MENU)
            img.set_pixel_size(16)
            box.pack_start(img, False, False, 0)
            lbl = Gtk.Label(label=ns.display_name(uri), xalign=0)
            lbl.set_valign(Gtk.Align.CENTER)
            box.pack_start(lbl, False, False, 0)           # only the text is highlighted, as in Win2K's list
            mi.add(box)
            if self.uri and (uri == self.uri or ns.norm_uri(uri) == ns.norm_uri(self.uri)):
                here = mi
            mi.connect('activate', lambda m, u=uri: self.emit('navigate', u))
            menu.append(mi)
        menu.show_all()
        menu.set_size_request(self.frame.get_allocation().width, -1)
        popup_at(menu, self.frame, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, ev)
        if here is not None:
            menu.select_item(here)


class StatusBar(Gtk.DrawingArea):
    """Three sunken panes: text | size (76 px) | zone (153 px, icon + 'My Computer') + size grip. Without a zone (Search Results) one."""
    H = 20

    def __init__(self):
        super().__init__()
        self.set_size_request(-1, self.H)
        self.text = ''
        self.size = ''
        self.zone = 'My Computer'
        self.simple = None      # menu help text replaces all panes
        a11y.text(self, lambda: self.simple if self.simple is not None else ', '.join(t for t in (self.text, self.size, self.zone) if t))
        self.connect('draw', self._draw)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('button-press-event', self._press)

    def set(self, text, size, zone='My Computer'):
        self.text, self.size, self.zone = text, size, zone
        self.queue_draw()

    def set_simple(self, t):
        # menu help text; falls back to the folder's own simple text (Control Panel)
        self.simple = t or getattr(self, 'fixed_simple', None)
        self.queue_draw()

    def set_fixed_simple(self, t):
        self.fixed_simple = t or None
        self.set_simple(None)

    def _press(self, w, ev):
        a = self.get_allocation()
        if ev.button == 1 and ev.x > a.width - 14 and ev.y > a.height - 14:
            top = self.get_toplevel()
            top.begin_resize_drag(Gdk.WindowEdge.SOUTH_EAST, ev.button, int(ev.x_root), int(ev.y_root), ev.time)
        return False

    def _draw(self, w, cr):
        a = self.get_allocation()
        W = a.width
        D.fill(cr, 0, 0, W, self.H, D.FACE)
        y, h = 2, 18
        if self.simple is not None:
            D.sunken_thin(cr, 0, y, W, h)
            lo = D.layout(self, D.win_ellipsize(self, self.simple, None, W - 8))
            D.draw_layout(cr, lo, 2, y + 2)
        else:
            zw, sw = (153, 76) if self.zone is not None else (0, -4)
            x3 = W - zw
            x2 = x3 - 2 - sw
            p1w = x2 - 2
            D.sunken_thin(cr, 0, y, p1w, h)              # 2 px between the panes, as comctl32 draws them
            if zw:
                D.sunken_thin(cr, x2, y, sw, h)
                D.sunken_thin(cr, x3, y, zw, h)
            lo = D.layout(self, D.win_ellipsize(self, self.text, None, p1w - 6))
            D.draw_layout(cr, lo, 2, y + 2)
            if self.size:
                lo = D.layout(self, self.size)
                D.draw_layout(cr, lo, x2 + 2, y + 2)
            if self.zone:   # empty for the Recycle Bin (refs/gbg-trashcan.png)
                s = D.icon_surface('computer', 16, self.get_scale_factor())
                D.paint_icon(cr, s, x3 + 2, y + 1, size=16)
                lo = D.layout(self, self.zone)
                D.draw_layout(cr, lo, x3 + 22, y + 2)
        # size grip (three diagonal ridges)
        if not (self.get_toplevel().get_window() and
                self.get_toplevel().get_window().get_state() & Gdk.WindowState.MAXIMIZED):
            D.fill(cr, W - 13, self.H - 13, 13, 13, D.FACE)      # the grip covers the pane's corner
            _size_grip(cr, W - 14, self.H - 13)
        return False


def _size_grip(cr, x, y):
    # 12x12 DFCS_SCROLLSIZEGRIP: three diagonal white/grey/grey ridges
    for r in range(3):
        start = 2 + 4 * r
        for i, col in enumerate((D.HILIGHT, D.SHADOW, D.SHADOW)):
            d = start + i
            cr.set_source_rgb(*col)
            for k in range(14 - d):
                px, py = x + d + k - 1, y + 12 - k - 1
                if 0 <= px - x <= 12 and 0 <= py - y < 12:
                    cr.rectangle(px, py, 1, 1)
            cr.fill()


# =================================================================================================
class WebViewPane(Gtk.DrawingArea):
    """The Win2K 'web view' left pane (template default.htt / mycomp.htt rendered natively)."""
    __gsignals__ = {
        'link': (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    def __init__(self):
        super().__init__()
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK |
                        Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.title = ''
        self.gicon = None
        self.blocks = []
        self._links = []
        self._hover_link = None
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        self.connect('motion-notify-event', self._motion)
        self.connect('leave-notify-event', lambda *a: self._set_hover(None))
        self.connect('size-allocate', lambda *a: self.queue_draw())
        a11y.items(self, self._names, lambda k: k.startswith('l') and self.emit('link', self._links[int(k[1:])][4]), 'panel', 'Web view')

    def _names(self):
        plain = lambda t: re.sub(r'<[^>]*>', '', str(t))
        words = [plain(b[2] if b[0] == 'legend' else b[1]) for b in self.blocks if b[0] in ('text', 'bold', 'label', 'markup', 'info', 'legend')]
        W, H = self.get_allocated_width(), self.get_allocated_height()
        out = [a11y.item('text', 'label', ' '.join(' '.join([self.title or ''] + words).split()), 0, 0, W, H)]
        links = [b[1] for b in self.blocks if b[0] == 'link']
        for n, (x, y, w, h, target) in enumerate(self._links):
            out.append(a11y.item('l%d' % n, 'link', links[n] if len(links) == len(self._links) else target, x, y, w, h, 'p'))
        return out

    def set_content(self, title, gicon, blocks):
        self.title, self.gicon, self.blocks = title, gicon, blocks
        self.queue_resize()
        self.queue_draw()

    def _set_hover(self, l):
        if l != self._hover_link:
            self._hover_link = l
            win = self.get_window()
            if win:
                win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'pointer') if l else None)
            self.queue_draw()

    def _motion(self, w, ev):
        for (x, y, ww, hh, target) in self._links:
            if x <= ev.x < x + ww and y <= ev.y < y + hh:
                self._set_hover(target)
                return
        self._set_hover(None)

    def _press(self, w, ev):
        if ev.button == 1 and self._hover_link:
            self.emit('link', self._hover_link)
        return True

    def do_get_preferred_height(self):
        h = getattr(self, '_content_h', 1)
        return h, h

    def _draw(self, w, cr):
        a = self.get_allocation()
        W = a.width
        D.fill(cr, 0, 0, W, a.height, D.WINDOW)
        scale = self.get_scale_factor()
        D.paint_surface(cr, D.res_surface('webview-banner.png', scale), 0, 0)
        if self.gicon is not None:
            D.paint_icon(cr, D.icon_surface(self.gicon, 32, scale), 12, 11, size=32)
        # content right edge: the rule and the text column stop at 184 px even in a wider pane
        # (refs gbg-trashcan.png: pane 201, rule 0..183; gbg-filemanager.png: rule 0..183), and the same 184 beside a
        # scroll bar (Resource Kit, Network and Dial-up Connections)
        RE = max(40, min(W, 184))
        tw = max(40, RE - 13)
        lo, th = D.title_layout(self, self.title, tw)
        D.draw_title(cr, lo, 12, 48)
        ly = 51 + th
        D.fill(cr, 0, ly, RE, 2, D.WVLINE)
        y = ly + 2 + 15
        x = 12
        bw = max(40, RE - x)
        self._links = []
        for b in self.blocks:
            kind = b[0]
            if kind == 'gap':
                y += b[1]
            elif kind in ('text', 'bold', 'label'):
                fd = D.font_desc(self, bold=True) if kind == 'bold' else None
                lo = D.layout(self, b[1], fd, width=bw, wrap=True)
                D.draw_layout(cr, lo, x, y)
                y += D.text_size(lo)[1]
            elif kind == 'markup':
                # running text with <b>, <span foreground> and <a href="target"> links in it
                y += self._draw_markup(cr, b[1], x, y, bw)
            elif kind == 'info':
                # yellow note box with a 1 px light grey border (measured: #D3D3D3)
                lo = D.layout(self, b[1], width=bw - 3, wrap=True)
                h = D.text_size(lo)[1] + 2
                D.fill(cr, x, y, bw, h, (211 / 255, 211 / 255, 211 / 255))
                D.fill(cr, x + 1, y + 1, bw - 2, h - 2, D.INFOBK)
                D.draw_layout(cr, lo, x + 1, y + 1)
                y += h
            elif kind == 'link':
                lo = D.layout(self, b[1], width=bw, wrap=True)
                lw, lh = D.text_size(lo)
                D.draw_layout(cr, lo, x, y, D.LINK)
                # underline every line
                it = lo.get_iter()
                while True:
                    ext = it.get_line_extents()[1]
                    lx = x + ext.x // Pango.SCALE
                    lyy = y + it.get_baseline() // Pango.SCALE + 1     # one row below the letters, whatever the font's own descent is
                    D.fill(cr, lx, lyy, ext.width // Pango.SCALE, 1, D.LINK)
                    if not it.next_line():
                        break
                self._links.append((x, y, lw, lh, b[2]))
                y += lh + 4
            elif kind == 'pie':
                used, total = b[1], b[2]
                y += 24 - 12
                y = self._draw_pie(cr, x, y, used, total, bw)
            elif kind == 'legend':
                # colour square + text (Used / Free)
                col, text = b[1], b[2]
                D.fill(cr, x + 17, y + 1, 12, 12, (0, 0, 0))
                D.fill(cr, x + 18, y + 2, 10, 10, col)
                lo = D.layout(self, text)
                D.draw_layout(cr, lo, x + 34, y)
                y += 25
            elif kind == 'image':
                surf, iw, ih = b[1], b[2], b[3]
                D.fill(cr, x, y, iw + 2, ih + 2, D.SHADOW)
                D.paint_surface(cr, surf, x + 1, y + 1)
                y += ih + 2
        if y + 4 != getattr(self, '_content_h', None):
            self._content_h = y + 4
            GLib.idle_add(lambda: self.queue_resize() or False)
        return False

    def _draw_markup(self, cr, text, x, y, bw):
        targets = re.findall(r'<a href="([^"]*)">', text)
        text = re.sub(r'<a href="[^"]*">', '<u>', text).replace('</a>', '</u>')
        ok, attrs, plain, ch = Pango.parse_markup(text, -1, '\0')
        lo = D.layout(self, plain, width=bw, wrap=True)
        # links are the underlined runs: same colour and 1 px rule as the 'link' block
        runs, keep = [], Pango.AttrList()
        for at in attrs.get_attributes():
            if at.klass.type == Pango.AttrType.UNDERLINE:
                runs.append((at.start_index, at.end_index))
                at = Pango.attr_foreground_new(*[int(c * 65535) for c in D.LINK])
                at.start_index, at.end_index = runs[-1]
            keep.insert(at.copy())
        old = lo.get_attributes()
        for at in (old.get_attributes() if old else []):
            keep.insert(at.copy())
        lo.set_attributes(keep)
        D.draw_layout(cr, lo, x, y)
        data = plain.encode('utf-8')
        for (s, e), target in zip(sorted(runs), targets):
            it = lo.get_iter()
            while True:
                line = it.get_line_readonly()
                a, b = max(s, line.start_index), min(e, line.start_index + line.length)
                while a < b and data[b - 1:b] == b' ':
                    b -= 1
                if a < b:
                    ext = it.get_line_extents()[1]
                    x0 = line.index_to_x(a, False) // Pango.SCALE
                    x1 = line.index_to_x(b - 1, True) // Pango.SCALE
                    ty, hh = y + ext.y // Pango.SCALE, ext.height // Pango.SCALE
                    D.fill(cr, x + x0, y + it.get_baseline() // Pango.SCALE + 1, x1 - x0, 1, D.LINK)
                    self._links.append((x + x0, ty, x1 - x0, hh, target))
                if not it.next_line():
                    break
        return D.text_size(lo)[1]

    def _draw_pie(self, cr, x, y, used, total, bw):
        """Web view drive pie, as on refs/wh-win2000_03.png: 119x47 ellipse, 10 px deep, used = 3D face grey,
        free = window white, sides one shade darker, 1 px black outlines; the used wedge starts at
        9 o'clock and runs clockwise."""
        w = min(119, bw - 4)
        h = int(round(w * 47 / 119.0))
        depth = 10
        cx, cy = x + 1 + w / 2.0, y + h / 2.0
        frac = (used / float(total)) if total else 0
        USED, FREE = D.FACE, D.WINDOW
        USED_S, FREE_S = D.SHADOW, D.FACE
        a0, a1 = math.pi, math.pi + 2 * math.pi * frac

        def wedge(cr, oy, b0, b1):
            cr.save()
            cr.translate(cx, cy + oy)
            cr.scale(w / 2.0, h / 2.0)
            cr.move_to(0, 0)
            cr.arc(0, 0, 1, b0, b1)
            cr.close_path()
            cr.restore()

        def ell(cr, oy=0):
            cr.save()
            cr.translate(cx, cy + oy)
            cr.scale(w / 2.0, h / 2.0)
            cr.arc(0, 0, 1, 0, 2 * math.pi)
            cr.restore()
        cr.save()
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        # sides (only the front half shows)
        cr.save()
        cr.rectangle(x - 1, cy, w + 4, depth + h)
        cr.clip()
        for dy in range(depth, 0, -1):
            cr.set_source_rgb(*FREE_S)
            ell(cr, dy)
            cr.fill()
            if frac > 0:
                cr.set_source_rgb(*USED_S)
                wedge(cr, dy, a0, a1)
                cr.fill()
        cr.restore()
        # side outline: bottom arc + the two vertical edges
        cr.set_source_rgb(0, 0, 0)
        cr.set_line_width(1)
        cr.save()
        cr.translate(cx, cy + depth)
        cr.scale(w / 2.0, h / 2.0)
        cr.arc(0, 0, 1, 0, math.pi)
        cr.restore()
        cr.stroke()
        D.fill(cr, int(cx - w / 2.0), int(cy), 1, depth + 1, (0, 0, 0))
        D.fill(cr, int(cx + w / 2.0), int(cy), 1, depth + 1, (0, 0, 0))
        # top face
        cr.set_source_rgb(*FREE)
        ell(cr)
        cr.fill()
        if frac > 0:
            cr.set_source_rgb(*USED)
            wedge(cr, 0, a0, a1)
            cr.fill_preserve()
            cr.set_source_rgb(0, 0, 0)
            cr.stroke()
        cr.set_source_rgb(0, 0, 0)
        ell(cr)
        cr.stroke()
        cr.restore()
        return y + h + depth + 8
