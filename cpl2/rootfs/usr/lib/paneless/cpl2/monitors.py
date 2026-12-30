"""Display Properties > Settings with more than one monitor connected (desk.cpl dialog 156): the monitor icons to click and drag,
Use this device as the primary monitor, Extend my Windows desktop onto this monitor, Identify. The X server does it (xrandr);
the settings service keeps it for the next logons."""
import re

from cplbase import Gtk, Gdk, GLib, Pango, run, act, xset, xfq, xfq_list, log, DRY, fill, edge, rgb, cpl, color, SHADOW, TEXT, WINDOW
from w2kdlg import S
from gi.repository import PangoCairo

DESK, FRONT, WORK = color('Background', 255), color('TitleText', 255), color('AppWorkspace', 255)
TURN = {'left': 90, 'inverted': 180, 'right': 270}


class Out:
    """One connected output. size is what it covers on the desktop (turned, when the picture is turned)."""

    def __init__(self, name, primary, geo, turn):
        self.name, self.primary, self.on, self.turn = name, primary, geo is not None, turn
        self.x, self.y = (geo[2], geo[3]) if geo else (0, 0)
        self.mode, self.modes, self.best = (0, 0), [], None

    @property
    def size(self):
        return self.mode[::-1] if self.turn in ('left', 'right') else self.mode

    def state(self):
        return self.on, self.mode, self.x, self.y, self.primary


def query():
    outs, cur = [], None
    for line in run(['xrandr', '--query'], 5).splitlines():
        m = re.match(r'(\S+) connected (primary )?(?:(\d+)x(\d+)\+(\d+)\+(\d+) )?(?:(left|right|inverted) )?\(', line)
        if m:
            geo = [int(v) for v in m.groups()[2:6]] if m.group(3) else None
            cur = Out(m.group(1), bool(m.group(2)), geo, m.group(7) or 'normal')
            outs.append(cur)
        elif re.match(r'\S', line):
            cur = None
        elif cur is not None:
            m = re.match(r'\s+(\d+)x(\d+)\s+(.*)', line)
            if m:
                wh = (int(m.group(1)), int(m.group(2)))
                if wh not in cur.modes:
                    cur.modes.append(wh)
                if '*' in m.group(3):
                    cur.mode = wh
                if '+' in m.group(3):
                    cur.best = wh
    outs = [o for o in outs if o.modes]
    for o in outs:
        o.best = o.best or o.modes[0]
        o.modes.sort()
        if o.mode not in o.modes:
            o.mode = o.best
    on = [o for o in outs if o.on]
    if on and not any(o.primary for o in on):
        min(on, key=lambda o: (o.x, o.y)).primary = True
    x = max([o.x + o.size[0] for o in on] or [0])
    for o in outs:                                                  # those that are off wait at the right
        if not o.on:
            o.x, o.primary = x, False
            x += o.size[0]
    return outs


def tidy(outs, moved=None):
    """No gaps and no overlaps, as the X server and Windows want it: each monitor touches the ones placed before it. The primary
    monitor stays where it is and MOVED goes to the nearest side; then all is shifted to start at 0,0."""
    todo = sorted((o for o in outs if o.on), key=lambda o: (o is moved, not o.primary, o.x, o.y))
    done = []
    for o in todo:
        w, h = o.size
        if done:
            spots = []
            for d in done:
                dw, dh = d.size
                y = max(d.y - h + 1, min(o.y, d.y + dh - 1))
                x = max(d.x - w + 1, min(o.x, d.x + dw - 1))
                y = d.y if abs(y - d.y) < dh // 8 else y            # nearly level is level
                x = d.x if abs(x - d.x) < dw // 8 else x
                spots += [(d.x + dw, y), (d.x - w, y), (x, d.y + dh), (x, d.y - h)]
            free = [(sx, sy) for sx, sy in spots
                    if not any(sx < d.x + d.size[0] and d.x < sx + w and sy < d.y + d.size[1] and d.y < sy + h for d in done)]
            o.x, o.y = min(free or spots, key=lambda s: (s[0] - o.x) ** 2 + (s[1] - o.y) ** 2)
        done.append(o)
    if done:
        x0, y0 = min(o.x for o in done), min(o.y for o in done)
        for o in done:
            o.x, o.y = o.x - x0, o.y - y0


def same_picture(outs):
    """Do all monitors show the same?"""
    on = [o for o in outs if o.on]
    return len(on) > 1 and len({(o.x, o.y) for o in on}) == 1


def common(outs):
    """The largest mode that every monitor has, or None"""
    both = set(outs[0].modes).intersection(*(o.modes for o in outs[1:])) if outs else None
    return max(both, key=lambda m: m[0] * m[1]) if both else None


def command(outs):
    argv = ['xrandr']
    for o in outs:
        argv += ['--output', o.name]
        if o.on:
            argv += ['--mode', '%dx%d' % o.mode, '--rotate', o.turn, '--pos', '%dx%d' % (o.x, o.y)] + (['--primary'] if o.primary else [])
        else:
            argv.append('--off')
    return argv


def keep(outs):
    """For the next logons. xfsettingsd takes the profile Default when the session starts."""
    import adapter
    for o in outs:
        p = '/Default/' + o.name
        xset('displays', p, 'string', o.name)
        xset('displays', p + '/Active', 'bool', o.on)
        if o.on:
            cur = adapter.modes(o.name)[1]
            for prop, typ, v in (('/Resolution', 'string', '%dx%d' % o.mode), ('/RefreshRate', 'double', '%.6f' % (cur[2] if cur else 60)),
                                 ('/Rotation', 'int', TURN.get(o.turn, 0)), ('/Reflection', 'string', '0'),
                                 ('/Primary', 'bool', o.primary), ('/Scale', 'double', '1.0'),
                                 ('/Position/X', 'int', o.x), ('/Position/Y', 'int', o.y)):
                xset('displays', p + prop, typ, v)
    xset('displays', '/ActiveProfile', 'string', 'Default')


def same_wallpaper(outs):
    """A monitor used for the first time gets the background of the others."""
    keys = [k for k in xfq_list('xfce4-desktop') if re.match(r'/backdrop/screen0/monitor[^/]+/workspace0/', k)]
    have = {k.split('/')[3] for k in keys}
    first = next((k.split('/')[3] for k in keys if k.endswith('/last-image')), None)
    for o in outs:
        if o.on and first and 'monitor' + o.name not in have:
            for prop, typ in (('last-image', 'string'), ('image-style', 'int'), ('color-style', 'int')):
                v = xfq('xfce4-desktop', '/backdrop/screen0/%s/workspace0/%s' % (first, prop), '')
                if v:
                    xset('xfce4-desktop', '/backdrop/screen0/monitor%s/workspace0/%s' % (o.name, prop), typ, v)
            v = re.findall(r'\d*\.\d+', xfq('xfce4-desktop', '/backdrop/screen0/%s/workspace0/rgba1' % first, ''))
            if len(v) == 4:
                xset('xfce4-desktop', '/backdrop/screen0/monitor%s/workspace0/rgba1' % o.name, 'double', v)


def number(cr, w, text, x, y, ww, hh, col, px=None):
    lay = w.create_pango_layout(text)
    fd = Pango.FontDescription('Tahoma Bold')
    fd.set_absolute_size((px or max(9, hh * 0.55)) * Pango.SCALE)
    lay.set_font_description(fd)
    tw, th = lay.get_pixel_size()
    rgb(cr, col)
    cr.move_to(x + (ww - tw) / 2, y + (hh - th) / 2)
    PangoCairo.show_layout(cr, lay)


class Icons(Gtk.DrawingArea):
    """The field with the numbered monitors."""

    def __init__(self, page):
        super().__init__()
        self.page, self.grip, self.drag = page, None, False
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK |
                        Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('motion-notify-event', self.motion)
        self.connect('button-release-event', self.release)
        self.connect('key-press-event', self.key)

    def view(self):
        """(factor, left, top): all monitors in the middle, with room to drag. It stays the same while one is dragged."""
        if self.grip:
            return self.grip[3]
        outs = self.page.outs
        W, H = self.get_allocated_width() - 16, self.get_allocated_height() - 12
        x0, y0 = min(o.x for o in outs), min(o.y for o in outs)
        w, h = max(o.x + o.size[0] for o in outs) - x0, max(o.y + o.size[1] for o in outs) - y0
        f = min(W / (w * 1.25), H / (h * 1.25))
        return f, 8 + (W - w * f) / 2 - x0 * f, 6 + (H - h * f) / 2 - y0 * f

    def box(self, o):
        f, l, t = self.view()
        w, h = o.size
        return int(l + o.x * f), int(t + o.y * f), int(w * f) - 1, int(h * f) - 1

    def draw(self, _w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, WORK)
        edge(cr, 0, 0, W, H, 'sunken')
        cr.rectangle(2, 2, W - 4, H - 4)
        cr.clip()
        for o in sorted(self.page.outs, key=lambda o: o is self.page.sel):
            x, y, w, h = self.box(o)
            if o is self.page.sel:
                fill(cr, x - 2, y - 2, w + 4, h + 4, WINDOW)
            fill(cr, x, y, w, h, DESK if o.on else SHADOW)
            edge(cr, x, y, w, h, 'raised')
            number(cr, self, str(self.page.outs.index(o) + 1), x, y, w, h, FRONT)
        return True

    def at(self, e):
        for o in sorted(self.page.outs, key=lambda o: o is not self.page.sel):
            x, y, w, h = self.box(o)
            if x <= e.x < x + w and y <= e.y < y + h:
                return o
        return None

    def press(self, _w, e):
        self.grab_focus()
        o = self.at(e)
        if o and e.button == 1:
            self.page.select(o)
            self.grip, self.drag = (o, e.x, e.y, self.view(), o.x, o.y), False
        return True

    def motion(self, _w, e):
        if self.grip:
            o, x, y, (f, _l, _t), ox, oy = self.grip
            if self.drag or abs(e.x - x) + abs(e.y - y) > 4:
                self.drag = True
                o.x, o.y = int(ox + (e.x - x) / f), int(oy + (e.y - y) / f)
                self.queue_draw()
        return True

    def release(self, _w, _e):
        o, drag = self.grip and self.grip[0], self.drag
        self.grip, self.drag = None, False
        if o and drag:
            self.page.moved(o)
        return True

    def key(self, _w, e):
        step = {'Left': (-1, 0), 'Right': (1, 0), 'Up': (0, -1), 'Down': (0, 1)}.get(Gdk.keyval_name(e.keyval))
        o = self.page.sel
        if not step or not o.on or len([x for x in self.page.outs if x.on]) < 2:
            return False
        w, h = max(x.x + x.size[0] for x in self.page.outs), max(x.y + x.size[1] for x in self.page.outs)
        o.x, o.y = o.x + step[0] * w, o.y + step[1] * h             # the arrow keys take it to that side
        self.page.moved(o)
        return True


class Page:
    """Runs dialog 156 (PAGE); CHANGED is the sheet's."""

    def __init__(self, page, outs, changed):
        self.p, self.outs, self.changed = page, outs, changed
        self.old = [o.state() for o in outs]
        self.sel = next((o for o in outs if o.primary), outs[0])
        self.filling = False
        page.w[1801].page = self
        page.combo(1800, [(str(i), '%d. %s' % (i + 1, self.label(o))) for i, o in enumerate(outs)], str(outs.index(self.sel)))
        page.w[1800].connect('changed', lambda c: self.select(outs[int(c.get_active_id())]) if c.get_active_id() else None)
        page.w[1808].connect('value-changed', lambda *_: self.resized())
        page.w[1806].connect('toggled', lambda b: self.make_primary(b.get_active()))
        page.w[1805].connect('toggled', lambda b: self.extend(b.get_active()))
        page.click(1822, self.identify)
        self.show()

    @staticmethod
    def label(o):
        return '%s on %s' % (cpl.edid_name_for(o.name) or S('desk', 105, '(Default Monitor)'),
                             cpl.gpu_name() or 'Standard VGA Graphics Adapter')

    def select(self, o):
        if o is not self.sel:
            self.sel = o
            self.p.w[1800].set_active_id(str(self.outs.index(o)))
            self.show()

    def show(self):
        o, self.filling = self.sel, True
        n = len(o.modes)
        self.p.w[1808].set_range(0, max(1, n - 1))
        self.p.w[1808].get_adjustment().configure(o.modes.index(o.mode), 0, max(1, n - 1), 1, 1, 0)
        self.p.text(1814, S('desk', 3054, '%d by %d pixels') % o.mode)
        self.p.check(1806, o.primary)
        self.p.check(1805, o.on)
        self.p.sensitive(1806, o.on and not o.primary)              # another one is made primary instead
        self.p.sensitive(1805, not o.primary)
        self.p.w[1801].queue_draw()
        self.filling = False

    def edit(self, moved=None):
        tidy(self.outs, moved)
        off = max([o.x + o.size[0] for o in self.outs if o.on] or [0])
        for o in self.outs:
            if not o.on:
                o.x, o.y, off = off, 0, off + o.size[0]
        self.show()
        self.changed()

    def moved(self, o):
        if o.on:
            self.edit(o)
        else:
            self.edit()                                             # it is no part of the desktop: back to its place

    def resized(self):
        if not self.filling:
            m = self.sel.modes[min(int(round(self.p.w[1808].get_value())), len(self.sel.modes) - 1)]
            if m != self.sel.mode:
                self.sel.mode = m
                self.edit()

    def make_primary(self, on):
        if not self.filling and on:
            for o in self.outs:
                o.primary = o is self.sel
            self.edit()

    def extend(self, on):
        if not self.filling:
            self.sel.on = on
            self.edit(self.sel if on else None)

    def told(self, _wh):
        """The Advanced pages have changed the mode already."""
        now = {o.name: o for o in query()}
        for i, o in enumerate(self.outs):
            n = now.get(o.name)
            if n:
                o.on, o.mode, o.x, o.y, o.primary, o.turn = n.on, n.mode, n.x, n.y, n.primary, n.turn
            self.old[i] = o.state()
        self.show()

    def dirty(self):
        return [o.state() for o in self.outs] != self.old

    def apply(self, confirm):
        """CONFIRM asks "Do you want to keep these settings?". No, or no answer: all as before."""
        if not self.dirty():
            return
        if DRY:
            return log('would run', ' '.join(command(self.outs)))
        same_wallpaper(self.outs)
        ok = act(command(self.outs))[0] == 0
        if ok and confirm():
            keep(self.outs)
            self.old = [o.state() for o in self.outs]
            return
        for o, old in zip(self.outs, self.old):
            o.on, o.mode, o.x, o.y, o.primary = old
        act(command(self.outs))
        self.show()

    def identify(self):
        """A large number on each monitor in use"""
        shown = []
        for o in query():
            if not o.on:
                continue
            i = next((k for k, x in enumerate(self.outs) if x.name == o.name), 0)
            k = self.p.w[1801].get_scale_factor()
            w = Gtk.Window(type=Gtk.WindowType.POPUP)
            da = Gtk.DrawingArea()
            da.set_size_request(200, 240)

            def draw(d, cr, text=str(i + 1)):
                fill(cr, 0, 0, 200, 240, (0, 0, 0))
                number(cr, d, text, 0, 0, 200, 240, (255, 255, 255), 200)
                return True
            da.connect('draw', draw)
            w.add(da)
            w.show_all()
            w.move(o.x // k + (o.size[0] // k - 200) // 2, o.y // k + (o.size[1] // k - 240) // 2)
            shown.append(w)
        GLib.timeout_add(3000, lambda: [w.destroy() for w in shown] and False)
