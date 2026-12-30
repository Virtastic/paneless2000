# PANELESS Windows Update - the Internet Explorer 5 window drawn around the page (GTK3, no web engine).
# Geometry measured on refs/gbg-ie5-win2000pro.png (1x pixels, client area starts at 0,0).
import os, shutil, subprocess, sys
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib
sys.path.append('/usr/lib/paneless')          # w2kthrobber, shared with Explorer
import w2kthrobber
import paneless_a11y as a11y
from page import SHARE, FACE, WHITE, BLACK, fill, rgb, image, paint, themed, Text

GREY = rgb('808080'); DARK = rgb('404040')
CSS = b'''
.wu-ie menubar { padding: 0; margin: 0; border: none; background: #d4d0c8; min-height: 22px; box-shadow: none; }
.wu-ie menubar > menuitem { padding: 3px 6px 3px 7px; margin: 0; min-height: 14px; }
.wu-ie entry.wu-addr, .wu-ie entry.wu-addr:focus { border: none; box-shadow: none; background: #ffffff; padding: 0 2px; margin: 0; min-height: 16px; outline: none; }
'''


def spawn(*argv):
    try:
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except OSError:
        return False


def etched_h(cr, x, y, w): fill(cr, x, y, w, 1, GREY); fill(cr, x, y + 1, w, 1, WHITE)
def etched_v(cr, x, y, h): fill(cr, x, y, 1, h, GREY); fill(cr, x + 1, y, 1, h, WHITE)


def edge(cr, x, y, w, h, tl, br):
    fill(cr, x, y, w - 1, 1, tl); fill(cr, x, y, 1, h - 1, tl); fill(cr, x, y + h - 1, w, 1, br); fill(cr, x + w - 1, y, 1, h, br)


def grip(cr, x, y, h): edge(cr, x + 4, y + 2, 3, h - 4, WHITE, GREY)


def arrow(cr, x, y, c=BLACK, n=3):
    for i in range(n):
        fill(cr, x + i, y + i, (n - i) * 2 - 1, 1, c)


class Area(Gtk.DrawingArea):
    def __init__(self, draw, w=-1, h=-1):
        super().__init__(); self.set_size_request(w, h); self.connect('draw', lambda s, cr: draw(s, cr) and False)


class Toolbar(Gtk.DrawingArea):
    """Standard Buttons band: 'selective text on right', small icons, exactly as IE 5.01 starts on Windows 2000."""
    H = 24
    #        id          icon        label        x    w   split
    ITEMS = (('back', 'back', 'Back', 11, 62, 12), ('fwd', 'forward', None, 73, 39, 12), ('stop', 'stop', None, 111, 24, 0),
             ('refresh', 'refresh', None, 135, 24, 0), ('home', 'home', None, 159, 24, 0), (None, None, None, 184, 6, 0),
             ('search', 'search', 'Search', 190, 63, 0), ('favorites', 'favorites', 'Favorites', 254, 76, 0), ('history', 'history', 'History', 330, 65, 0),
             (None, None, None, 395, 6, 0), ('mail', 'mail', None, 400, 33, 0), ('print', 'print', None, 431, 24, 0))
    TIPS = {'back': 'Back', 'fwd': 'Forward', 'stop': 'Stop', 'refresh': 'Refresh', 'home': 'Home', 'search': 'Search', 'favorites': 'Favorites',
            'history': 'History', 'mail': 'Mail', 'print': 'Print'}

    def __init__(self, on, status):
        super().__init__()
        self.on, self.status = on, status; self.off = {'back', 'fwd', 'stop'}; self.hot = self.down = None
        self.set_size_request(-1, self.H); self.set_has_tooltip(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect('draw', self._draw); self.connect('motion-notify-event', self._motion); self.connect('leave-notify-event', self._leave)
        self.connect('button-press-event', self._press); self.connect('button-release-event', self._release); self.connect('query-tooltip', self._tip)
        self.t = {}
        a11y.items(self, self.a11y_items, lambda key: self.on(key, 'click', None), 'tool bar', 'Standard Buttons')

    def a11y_items(self):
        return [a11y.item(i, 'push button', self.TIPS[i], bx, 1, bw, 22, 'd' if i in self.off else 'p') for i, ic, lb, bx, bw, sp in self.ITEMS if i]

    def enable(self, name, on):
        (self.off.discard if on else self.off.add)(name); self.queue_draw()

    def at(self, x):
        for i, ic, lb, bx, bw, sp in self.ITEMS:
            if i and bx <= x < bx + bw and i not in self.off:
                return i, bool(sp and x >= bx + bw - sp)
        return None

    def _motion(self, w, ev):
        h = self.at(ev.x)
        if h != self.hot:
            self.hot = h; self.queue_draw()
        return False

    def _leave(self, *a):
        self.hot = None; self.queue_draw()

    def _tip(self, w, x, y, kb, tip):
        h = self.at(x)
        if h:
            tip.set_text(self.TIPS[h[0]])
        return bool(h)

    def _press(self, w, ev):
        if ev.button != 1:
            return False
        self.down = self.at(ev.x); self.queue_draw()
        if self.down and (self.down[1] or self.down[0] == 'mail'):
            i = self.down[0]; self.on(i, 'menu', ev); self.down = self.hot = None; self.queue_draw()
        return True

    def _release(self, w, ev):
        d, self.down = self.down, None; self.queue_draw()
        if d and self.at(ev.x) == d:
            self.on(d[0], 'click', ev)
        return True

    def rect(self, name):
        for i, ic, lb, bx, bw, sp in self.ITEMS:
            if i == name:
                r = Gdk.Rectangle(); r.x, r.y, r.width, r.height = bx, 1, bw, 22
                return r

    def _draw(self, w, cr):
        a = self.get_allocation(); fill(cr, 0, 0, a.width, a.height, FACE); etched_v(cr, 0, 0, self.H); grip(cr, 0, 1, 22); y = 1
        k = self.get_scale_factor()
        for i, ic, lb, x, bw, sp in self.ITEMS:
            if not i:
                etched_v(cr, x + 1, y + 2, 18)
                continue
            off = i in self.off; hot = self.hot and self.hot[0] == i; down = self.down and self.down[0] == i and hot; m = bw - sp
            if hot and not off:
                part = self.down[1] if down else None
                edge(cr, x, y, m, 22, *((GREY, WHITE) if down and not part else (WHITE, GREY)))
                if sp:
                    edge(cr, x + m, y, sp, 22, *((GREY, WHITE) if down and part else (WHITE, GREY)))
            o = 1 if down and not self.down[1] else 0
            paint(cr, image('ie/sm-%s-%s' % (ic, 'disabled' if off else 'hot' if hot else 'cold'), k)[0], x + 4 + o, y + 3 + o)
            if lb:
                t = self.t.get(lb)
                if t is None:
                    t = self.t[lb] = Text(lb, nowrap=True); t.layout(self, 100)
                tx, ty = x + 22 + o, y + (22 - t.h) // 2 + o
                if off:
                    t.colour = '#ffffff'; t.draw(NoFocus, cr, tx + 1, ty + 1); t.colour = '#808080'
                else:
                    t.colour = '#000000'
                t.draw(NoFocus, cr, tx, ty)
            if sp:
                if off:
                    arrow(cr, x + m + 4, y + 10, WHITE)
                arrow(cr, x + m + 3, y + 9, GREY if off else BLACK)
            elif i == 'mail':
                arrow(cr, x + 22, y + 9)
        fill(cr, a.width - 1, 0, 1, a.height, WHITE); fill(cr, a.width - 2, 0, 1, a.height, GREY)


class NoFocus:
    focused = None; show_focus = False


class StatusBar(Gtk.DrawingArea):
    def __init__(self):
        super().__init__(); self.set_size_request(-1, 20); self.text = 'Done'; self.value = None; self.connect('draw', self._draw)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); self.connect('button-press-event', self._press)
        a11y.text(self, lambda: self.text)
        self.t = Text('', nowrap=True, ellipsis=True); self.z = Text('Internet', nowrap=True)

    def set(self, text, value=None):
        if (text, value) != (self.text, self.value):
            self.text, self.value = text, value; self.queue_draw()

    def _press(self, w, ev):
        a = self.get_allocation()
        if ev.button == 1 and ev.x > a.width - 14:
            self.get_toplevel().begin_resize_drag(Gdk.WindowEdge.SOUTH_EAST, ev.button, int(ev.x_root), int(ev.y_root), ev.time)
        return False

    def _draw(self, w, cr):
        a = self.get_allocation(); W = a.width; k = self.get_scale_factor(); fill(cr, 0, 0, W, 20, FACE); y, h = 1, 18
        z = W - 151; edge(cr, z, y, W - z, h, GREY, WHITE); edge(cr, z - 24, y, 22, h, GREY, WHITE); edge(cr, z - 48, y, 22, h, GREY, WHITE)
        p1 = z - 50
        if self.value is not None:          # the loading bar pane appears only while a page loads
            pw = 100; edge(cr, p1 - pw, y, pw, h, GREY, WHITE); n = round((pw - 4) / 8 * min(1, max(0, self.value)))
            for i in range(n):
                fill(cr, p1 - pw + 2 + i * 8, y + 2, 8, h - 4, rgb('0a246a'))
            p1 -= pw + 2
        edge(cr, 0, y, p1, h, GREY, WHITE)
        paint(cr, image('ie/page', k)[0], 2, y + 1)
        self.t.runs = (self.text,); self.t.layout(self, max(20, p1 - 26)); self.t.draw(NoFocus, cr, 21, y + (h - self.t.h) // 2)
        paint(cr, image('ie/zone', k)[0], z + 3, y + 1); self.z.layout(self, 100); self.z.draw(NoFocus, cr, z + 21, y + (h - self.z.h) // 2)
        win = self.get_toplevel().get_window()
        if not (win and win.get_state() & Gdk.WindowState.MAXIMIZED):
            for i in range(3):              # size grip
                for d in range(3 + i * 4 + 1):
                    pass
            for off, n in ((1, 11), (5, 7), (9, 3)):
                for j in range(n + 1):
                    x0, y0 = W - 1 - off - j, 18 - (n - j) - 0
                    fill(cr, W - 13 + off + j, 18 - j, 1, 1, WHITE); fill(cr, W - 12 + off + j, 18 - j, 1, 1, GREY) if W - 12 + off + j < W else None


class Window(Gtk.ApplicationWindow):
    """on(name, how, event): toolbar and menu commands. The page goes into .client (a box inside the sunken edge)."""
    def __init__(self, app, on):
        super().__init__(application=app)
        p = Gtk.CssProvider(); p.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 5)
        self.get_style_context().add_class('wu-ie'); self.on = on
        self.set_role('windowsupdate')
        try:
            self.set_icon_list([GdkPixbuf.Pixbuf.new_from_file('%s/ie/page-%dx.png' % (SHARE, k)) for k in (1, 2)])
        except GLib.Error:
            self.set_icon_name('system-software-update')
        self.accel = Gtk.AccelGroup(); self.add_accel_group(self.accel)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.add(root)
        pk = lambda box, w, ex=False: box.pack_start(w, ex, ex, 0)
        pk(root, Area(lambda s, cr: etched_h(cr, 0, 0, s.get_allocation().width), h=2))
        row = Gtk.Box(); self.menubar = Gtk.MenuBar(); self.items = {}
        pk(row, Area(lambda s, cr: (fill(cr, 0, 0, 10, 22, FACE), etched_v(cr, 0, 0, 22), grip(cr, 0, 0, 22)), 10, 22)); pk(row, self.menubar, True)
        pk(row, Area(lambda s, cr: etched_v(cr, 0, 0, 22), 2, 22)); self.throb = Area(self._throb, 38, 22); pk(row, self.throb)
        pk(row, Area(lambda s, cr: etched_v(cr, 0, 0, 22), 2, 22)); pk(root, row)
        self.sep1 = Area(lambda s, cr: etched_h(cr, 0, 0, s.get_allocation().width), h=2); pk(root, self.sep1)
        self.tb = Toolbar(on, None); pk(root, self.tb)
        self.sep2 = Area(lambda s, cr: etched_h(cr, 0, 0, s.get_allocation().width), h=2); pk(root, self.sep2)
        self.addr = self._address(); pk(root, self.addr)
        self.sep3 = Area(lambda s, cr: (fill(cr, 0, 0, s.get_allocation().width, 5, FACE), etched_h(cr, 0, 0, s.get_allocation().width)), h=5); pk(root, self.sep3)
        hold = Gtk.Box(); hold.connect('draw', self._client_edge)
        self.client = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for m in ('start', 'end', 'top', 'bottom'):
            getattr(self.client, 'set_margin_' + m)(2)
        pk(hold, self.client, True); pk(root, hold, True)
        pk(root, Area(lambda s, cr: fill(cr, 0, 0, s.get_allocation().width, 1, FACE), h=1))
        self.status = StatusBar(); pk(root, self.status)
        self.flag = w2kthrobber.Throbber(self.throb, SHARE + '/ie'); self._menus()

    def _client_edge(self, w, cr):
        a = w.get_allocation(); edge(cr, 0, 0, a.width, a.height, GREY, WHITE); edge(cr, 1, 1, a.width - 2, a.height - 2, DARK, FACE)
        return False

    # ---- throbber
    def _throb(self, s, cr):
        fill(cr, 0, 0, 38, 22, BLACK)
        if not self.flag.draw(cr):
            paint(cr, image('ie/throbber-idle', s.get_scale_factor())[0], 0, 0)

    def busy(self, on):
        (self.flag.start if on else self.flag.stop)()
        self.tb.enable('stop', on)

    # ---- Address bar
    def _address(self):
        row = Gtk.Box(); lb = Gtk.Label(label='Address'); lb.set_margin_end(4)
        row.pack_start(Area(lambda s, cr: (fill(cr, 0, 0, 10, 24, FACE), etched_v(cr, 0, 0, 24), grip(cr, 0, 1, 22)), 10, 24), False, False, 0)
        row.pack_start(lb, False, False, 0)
        f = Gtk.Box(); f.set_size_request(-1, 22); f.set_valign(Gtk.Align.CENTER)

        def fdraw(w, cr):
            a = w.get_allocation(); fill(cr, 0, 0, a.width, a.height, WHITE); edge(cr, 0, 0, a.width, a.height, GREY, WHITE); edge(cr, 1, 1, a.width - 2, a.height - 2, DARK, FACE)
            return False
        f.connect('draw', fdraw)
        ic = Area(lambda s, cr: paint(cr, image('ie/page', s.get_scale_factor())[0], 1, 1), 18, 18)
        e = self.entry = Gtk.Entry(); e.set_has_frame(False); e.get_style_context().add_class('wu-addr'); e.connect('activate', lambda e: self.on('go', e.get_text(), None))
        d = Area(self._drop, 16, 18); d.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); d.connect('button-press-event', lambda w, ev: self.on('addrlist', 'menu', ev) or True); self.dropw = f
        a11y.name(e, 'Address'); a11y.control(d, 'push button', 'Address list', 'p')
        for w, ex, m in ((ic, False, 'start'), (e, True, None), (d, False, 'end')):
            w.set_margin_top(2); w.set_margin_bottom(2)
            if m:
                getattr(w, 'set_margin_' + m)(2)
            f.pack_start(w, ex, ex, 0)
        row.pack_start(f, True, True, 0)
        self.go = Area(self._go, 49, 24); self.go.hot = self.go.down = False
        a11y.control(self.go, 'push button', 'Go', 'p', press=lambda: self.on('go', self.entry.get_text(), None))
        self.go.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        def st(k, v):
            def f(w, ev):
                was = w.down; setattr(w, k, v); w.queue_draw()
                if k == 'down' and not v and was:
                    self.on('go', self.entry.get_text(), None)
            return f
        for s, k, v in (('enter-notify-event', 'hot', True), ('leave-notify-event', 'hot', False), ('button-press-event', 'down', True), ('button-release-event', 'down', False)):
            self.go.connect(s, st(k, v))
        row.pack_start(self.go, False, False, 0); self.gt = Text('Go', nowrap=True); self.lt = Text('Links', nowrap=True)
        lk = Area(self._links, 50, 24); a11y.control(lk, 'push button', 'Links', 'p'); lk.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); lk.connect('button-press-event', lambda w, ev: self.on('links', 'menu', ev) or True)
        row.pack_start(lk, False, False, 0)
        return row

    def _drop(self, s, cr):
        fill(cr, 0, 0, 16, 18, FACE); edge(cr, 0, 0, 16, 18, FACE, DARK); edge(cr, 1, 1, 14, 16, WHITE, GREY); arrow(cr, 4, 7, BLACK, 4)

    def _go(self, s, cr):
        fill(cr, 0, 0, 49, 24, FACE)
        if s.hot or s.down:
            edge(cr, 3, 1, 43, 22, *((GREY, WHITE) if s.down else (WHITE, GREY)))
        o = int(s.down); paint(cr, image('ie/go-hot' if s.hot else 'ie/go', s.get_scale_factor())[0], 8 + o, 4 + o); self.gt.layout(self, 40); self.gt.draw(NoFocus, cr, 26 + o, 6 + o)

    def _links(self, s, cr):
        fill(cr, 0, 0, 50, 24, FACE); etched_v(cr, 0, 0, 24); grip(cr, 0, 1, 22); self.lt.layout(self, 40); self.lt.draw(NoFocus, cr, 10, 6)
        for x in (39, 43):
            for i, dx in enumerate((0, 1, 2, 1, 0)):
                fill(cr, x + dx, 5 + i, 2, 1, BLACK)
        etched_v(cr, 48, 0, 24)

    # ---- menus: (label, command, accelerator or None, enabled) ; None = separator ; a list = submenu ; '*' prefix = check mark
    MENUS = (
        ('_File', (('_New Window', 'new', '<Control>n'), ('_Open...', 'open', '<Control>o'), ('_Save As...', 'save', None), None, ('Page Set_up...', None, None),
                   ('_Print...', 'print', '<Control>p'), None, ('P_roperties', 'props', None), ('_Close', 'close', '<Control>w'))),
        ('_Edit', (('Cu_t', None, '<Control>x'), ('_Copy', None, '<Control>c'), ('_Paste', None, '<Control>v'), None, ('Select _All', None, '<Control>a'), None,
                   ('_Find (on This Page)...', 'find', '<Control>f'))),
        ('_View', (('*_Toolbars', 'v-tb', None), ('*A_ddress Bar', 'v-addr', None), ('*Status _Bar', 'v-status', None), None, ('_Back', 'back', '<Alt>Left'),
                   ('_Forward', 'fwd', '<Alt>Right'), ('_Home Page', 'home', '<Alt>Home'), None, ('Sto_p', 'stop', 'Escape'), ('_Refresh', 'refresh', 'F5'), None,
                   ('Sour_ce', None, None), ('F_ull Screen', 'full', 'F11'))),
        ('F_avorites', (('_Add to Favorites...', None, None), ('_Organize Favorites...', None, None), None, ('Windows _Update', 'home', None))),
        ('_Tools', (('_Mail and News', 'readmail', None), ('_Synchronize...', None, None), ('Windows _Update', 'home', None), None, ('Automatic Up_dates...', 'auto', None),
                    ('Internet _Options...', 'inetopt', None))),
        ('_Help', (('_Contents and Index', 'help', 'F1'), ('Online _Support', 'support', None), None, ('_About Internet Explorer', 'about', None))))

    def _menus(self):
        for label, entries in self.MENUS:
            top = Gtk.MenuItem.new_with_mnemonic(label); m = Gtk.Menu(); m.set_accel_group(self.accel); top.set_submenu(m); self.menubar.append(top)
            for e in entries:
                if e is None:
                    m.append(Gtk.SeparatorMenuItem())
                    continue
                lb, cmd, acc = e
                if lb[0] == '*':
                    it = Gtk.CheckMenuItem.new_with_mnemonic(lb[1:]); it.set_active(True)
                else:
                    it = Gtk.MenuItem.new_with_mnemonic(lb)
                if cmd is None:
                    it.set_sensitive(False)
                else:
                    it.connect('activate', lambda i, c=cmd: self.on(c, 'click', i)); self.items.setdefault(cmd, it)
                if acc and cmd:
                    k, mod = Gtk.accelerator_parse(acc); it.add_accelerator('activate', self.accel, k, mod, Gtk.AccelFlags.VISIBLE)
                m.append(it)

    def enable(self, name, on):
        self.tb.enable(name, on)
        if name in self.items:
            self.items[name].set_sensitive(on)
