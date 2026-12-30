"""Phone Dialer (dialer.exe with avtapi.dll): directories, speed dial, the Dial box, the call windows, the call log and Options.

A phone call goes through a modem of Phone and Modem Options, with the dialling rules of the location: the modem dials for a telephone at the
same line (ATD...;), then "Lift the receiver and click Talk".  An Internet call is NetMeeting's: its Place A Call box opens with the address.
Nothing is ever dialled without a click on Place Call, on an entry of Speed Dial or on one of Redial; the window shows what is dialled.
Names and numbers come from the user, a tel: address or the other side of a line: they are only text here, a modem gets nothing but digits."""
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import threading
import time

import tapi
import tapirules
from cplbase import Gtk, Gdk, GLib, SHARE, message, pixbuf, spawn, surface
from gi.repository import GdkPixbuf, Gio
import paneless_a11y as a11y  # noqa: E402
from w2kdlg import DlgPage, S, dialog, fit_sheet, mnemonic, add_page

for _d in ('/usr/lib/paneless-accessories', '/usr/lib/paneless-wordpad'):
    if _d not in sys.path:
        sys.path.append(_d)
from w2k import filetools  # noqa: E402
from w2k.common import FACE, HILIGHT, SHADOW, MenuBuilder, about, app_window, draw_text, edge, fill, hline, install_css, thin_sunken  # noqa: E402
from w2kwordpad.wordpad import StatusBar, disabled_variant  # noqa: E402

NAME = S('avtapi', 100)
BUS, PATH = 'org.paneless.PhoneDialer', '/org/paneless/PhoneDialer'
STORE = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless', 'phonedial.json')
LOG = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'paneless', 'Dialer', 'call_log.txt')
DEFAULTS = {'speed': [], 'redial': [], 'servers': [], 'users': [], 'prefer': 'phone', 'line': '', 'text': True, 'tools': True, 'status': True, 'hide': False,
            'top': False, 'close': False, 'right': False, 'confirm': True, 'place': [640, 440], 'split': 200, 'add': False}
TYPES = {'phone': 1157, 'internet': 1158, 'conference': 1159}
KIND = {'phone': 0, 'internet': 1, 'conference': 2}
DAYS = 30


def D(n):
    return S('dialer', n).replace('\\r\\n', '\n').replace('\\n', '\n').replace('\\\\', '\\')


def A(n):
    return S('avtapi', n).replace('\\r\\n', '\n').replace('\\n', '\n').replace('\\\\', '\\')


def tip(n):
    """help for the status bar, the tool's tip, the words below its picture"""
    p = D(n).split('\n')
    return p[0], (p[1] if len(p) > 1 else p[0]).replace('&', ''), p[2] if len(p) > 2 else (p[1] if len(p) > 1 else '')


def clean(t, n=120):
    return re.sub(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', ' ', str(t or '')).strip()[:n]


# ------------------------------------------------------------------------------------------------ what is kept
class Store(dict):
    def __init__(self):
        super().__init__(json.loads(json.dumps(DEFAULTS)))
        try:
            with open(STORE, encoding='utf-8') as f:
                d = json.load(f)
            for k, v in d.items():
                if k in DEFAULTS and isinstance(v, type(DEFAULTS[k])):
                    self[k] = v
        except (OSError, ValueError, AttributeError):
            pass
        ok = lambda e: isinstance(e, dict) and e.get('type') in TYPES and clean(e.get('address'))               # noqa: E731
        for k in ('speed', 'redial'):
            self[k] = [{'name': clean(e.get('name')) or clean(e['address']), 'address': clean(e['address']), 'type': e['type']} for e in self[k] if ok(e)][:100]
        for k in ('servers', 'users'):
            self[k] = [clean(v) for v in self[k] if isinstance(v, str) and clean(v)][:100]
        if len(self['place']) != 2 or not all(isinstance(v, int) and 100 < v < 9999 for v in self['place']):
            self['place'] = DEFAULTS['place'][:]

    def save(self):
        os.makedirs(os.path.dirname(STORE), exist_ok=True)
        tmp = STORE + '.new'
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600), 'w', encoding='utf-8') as f:
            json.dump(dict(self), f, indent=1)
        os.replace(tmp, STORE)

    def called(self, e):
        self['redial'] = ([e] + [x for x in self['redial'] if (x['address'], x['type']) != (e['address'], e['type'])])[:10]
        self.save()


def write_log(kind, name, address, began, seconds):
    """kind: 31100 Outgoing, 31101 Incoming, 31102 Conference; what is older than 30 days goes"""
    os.makedirs(os.path.dirname(LOG), 0o700, exist_ok=True)
    q = lambda t: '"%s"' % clean(t).replace('"', "'")                              # noqa: E731
    line = ','.join((q(time.strftime('%m/%d/%Y', time.localtime(began))), q(time.strftime('%I:%M:%S %p', time.localtime(began)).lstrip('0')), q(D(kind)),
                     q('%d:%02d:%02d' % (seconds // 3600, seconds // 60 % 60, seconds % 60)), q(name), q(address)))
    old = []
    try:
        with open(LOG, encoding='utf-8') as f:
            old = [x.rstrip('\r\n') for x in f][-5000:]
    except OSError:
        pass

    def young(x):
        try:
            return time.time() - time.mktime(time.strptime(x[1:11], '%m/%d/%Y')) < DAYS * 86400
        except (ValueError, OverflowError):
            return False
    with open(os.open(LOG + '.new', os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600), 'w', encoding='utf-8', newline='') as f:
        f.writelines(x + '\r\n' for x in [x for x in old if young(x)] + [line])
    os.replace(LOG + '.new', LOG)


def can_internet():
    return any(os.access(os.path.join(d, 'conf'), os.X_OK) for d in ('/usr/local/bin', '/usr/bin'))


# ------------------------------------------------------------------------------------------------ a directory server on the Internet (ILS)
def _ber(tag, *parts):
    d = b''.join(parts)
    n = len(d)
    return bytes((tag,)) + (bytes((n,)) if n < 128 else bytes((0x82, n >> 8, n & 255))) + d


def _items(d):
    """[(tag, contents)] of a BER sequence"""
    i, out = 0, []
    while i + 2 <= len(d):
        tag, n = d[i], d[i + 1]
        i += 2
        if n & 0x80:
            k = n & 0x7F
            if not 0 < k <= 4 or i + k > len(d):
                raise ValueError('length')
            n = int.from_bytes(d[i:i + k], 'big')
            i += k
        if i + n > len(d):
            raise ValueError('length')
        out.append((tag, d[i:i + n]))
        i += n
    return out


def ask_server(host):
    """the people a directory server lists: [(name, address, e-mail)].  LDAP as NetMeeting and Phone Dialer spoke it with such servers: a
    nameless logon, then every RTPerson.  At most 1 MB is read and 500 people."""
    host, _, port = host.partition(':')
    out = []
    s = lambda t: _ber(4, t.encode())                                              # noqa: E731
    with socket.create_connection((host, int(port) if port.isdigit() else 389), 8) as c:
        c.sendall(_ber(0x30, _ber(2, b'\x01'), _ber(0x60, _ber(2, b'\x02'), s(''), _ber(0x80))))
        c.sendall(_ber(0x30, _ber(2, b'\x02'), _ber(0x63, s('objectClass=RTPerson'), _ber(10, b'\x02'), _ber(10, b'\x00'), _ber(2, b'\x01\xf4'), _ber(2, b'\x14'), _ber(1, b'\x00'),
                                                   _ber(0x87, b'cn'), _ber(0x30, s('cn'), s('givenname'), s('surname'), s('rfc822mailbox'), s('sipaddress')))))
        buf, end, took = b'', time.time() + 20, 0
        while time.time() < end and len(out) < 500:
            c.settimeout(max(.5, end - time.time()))
            d = c.recv(65536)
            took += len(d)
            if not d or took > 1 << 20:
                break
            buf += d
            while len(buf) > 2:
                n, k = buf[1], 0
                if n & 0x80:
                    k = n & 0x7F
                    if not 0 < k <= 4:
                        raise ValueError('length')
                    n = int.from_bytes(buf[2:2 + k], 'big')
                if len(buf) < 2 + k + n:
                    break
                parts, buf = _items(buf[2 + k:2 + k + n]), buf[2 + k + n:]
                tag, body = parts[1]
                if tag == 0x65:
                    if _items(body)[0][1] != b'\x00':
                        raise ValueError('refused')
                    return out
                if tag == 0x64:
                    a = {}
                    for _t, x in _items(_items(body)[1][1]):
                        (_a, key), (_b, vals) = _items(x)[:2]
                        v = _items(vals)
                        a[key.decode('latin-1').lower()] = clean(v[0][1].decode('utf-8', 'replace')) if v else ''
                    ip = a.get('sipaddress', '')
                    ip = '.'.join(str(b) for b in struct.pack('<I', int(ip) & 0xFFFFFFFF)) if ip.isdigit() else ''
                    who = ' '.join(x for x in (a.get('givenname'), a.get('surname')) if x) or a.get('cn', '')
                    out.append((who, ip, a.get('rfc822mailbox') or a.get('cn', '')))
    raise ValueError('ended')


# ------------------------------------------------------------------------------------------------ a phone call through a modem
WHY = {'busy': 2503, 'noanswer': 2507, 'nocarrier': 2508, 'nodialtone': 2508, 'error': 2508, 'delayed': 2508, 'blacklisted': 2509, 'gone': 2518, 'used': 2502, '': 2518}


class PhoneCall:
    """in a thread: opens the modem, dials, keeps the line until it is told what to do.  post(state, ...) runs in the window's thread"""

    def __init__(self, m, number, post, line=None):
        self.m, self.number, self.post_, self.line, self.jobs, self.wake = m, number, post, line, [], threading.Event()
        threading.Thread(target=self.run, daemon=True).start()

    def post(self, *a):
        GLib.idle_add(lambda: self.post_(*a) and False)

    def do(self, what):
        self.jobs.append(what)
        if what == 'drop' and self.line:
            self.line.stop()
        self.wake.set()

    def run(self):
        try:
            if self.line is None:
                self.line = tapi.open_line(self.m)
                if not self.line.setup(self.m):
                    return self.post('failed', '')
                if 'drop' in self.jobs:
                    return self.post('ended')
                self.post('dialling')
                r = self.line.dial(self.number, 90, voice=True)
                if r == 'stopped' or 'drop' in self.jobs:
                    return self.post('ended')
                if r != 'ok':
                    return self.post('failed', r)
            else:
                self.line.command('ATH1')                         # an incoming call: the line is taken, the talking is done with the telephone
            self.post('lift')
            self.keep()
        except tapi.NoModem as e:
            self.post('failed', 'used' if 'busy' in str(e).lower() else 'gone')
        finally:
            line, self.line = self.line, None
            if line:
                try:
                    line.stopped.clear()
                    line.hangup()
                except tapi.NoModem:
                    pass
                line.close()

    def keep(self):
        while True:
            self.wake.wait(3600)
            self.wake.clear()
            while self.jobs:
                j = self.jobs.pop(0)
                if j == 'drop':
                    return self.post('ended')
                if j == 'talk':                                   # the telephone holds the line now: the modem goes off it
                    self.line.command('ATH')
                    line, self.line = self.line, None
                    line.close()
                    return self.post('talk')
                if re.fullmatch(r'[0-9A-D*#]', j):
                    self.line.command('ATDT%s;' % j, 5)


class Waiting:
    """the modem's port, open while Phone Dialer runs, to hear a call; it is let go of as soon as another program asks (SIGUSR1 from
    tapi.release, 'want:' from the Fax Service) and taken again when nobody uses it"""

    def __init__(self, app):
        self.app, self.line, self.pause, self.quit, self.caller = app, None, 0, False, ''
        self.mark, self.answer = None, None
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGUSR1, lambda: self.release(20) or True)
        threading.Thread(target=self.run, daemon=True).start()

    def release(self, seconds=0):
        self.pause = time.time() + seconds
        if self.line:
            self.line.stop()

    def run(self):
        while not self.quit:
            time.sleep(1.5)
            m = self.app.modem(quiet=True)
            if m is None or self.app.calls or time.time() < self.pause or os.path.exists('/run/paneless-fax/' + os.path.basename(m['dev'])):
                continue
            mark = tapi.waiting(m['dev'])
            try:
                self.line = tapi.Line(m['dev'], m['speed'], None, m.get('flow', 'hard'), own=True)
                with open(mark, 'w') as f:
                    f.write(str(os.getpid()))
                if self.line.setup(m):
                    self.line.command('ATS0=0')
                    self.line.command('AT+VCID=1')
                    self.listen(m)
                else:
                    self.pause = time.time() + 60
            except (tapi.NoModem, OSError):
                self.pause = time.time() + 15
            finally:
                line, self.line = self.line, None
                if line:
                    line.close()
                try:
                    os.unlink(mark)
                except OSError:
                    pass

    def listen(self, m):
        last, self.caller, self.answer, ringing = 0, '', None, False
        while not self.quit and time.time() >= self.pause and not self.line.stopped.is_set():
            for t in self.line.lines(1):
                n = re.match(r'(?:NMBR|CALLER NUMBER|NAME)\s*=\s*(.+)', t)
                if n:
                    self.caller = clean(n.group(1), 60)
                if t.startswith('RING'):
                    last = time.time()
                    if not ringing:
                        ringing = True
                    GLib.idle_add(lambda c=self.caller: self.app.ringing(c) and False)
                if self.answer:
                    break
            if self.answer == 'take':
                line, self.line = self.line, None
                return GLib.idle_add(lambda: self.app.taken(m, line) and False)
            if self.answer == 'reject':
                self.answer, ringing = None, False
                self.line.command('ATH1')
                time.sleep(.5)
                self.line.command('ATH')
                last = 0
            if ringing and time.time() - last > 9:
                ringing, self.caller = False, ''
                GLib.idle_add(lambda: self.app.gave_up() and False)


# ------------------------------------------------------------------------------------------------ pictures and tools
CSS = b"""
.dialer-left treeview, .dialer-right treeview { -GtkTreeView-vertical-separator: 1; }
.dialer-call { background-color: #d4d0c8; }
.dialer-pad button, button.dialer-small { min-width: 0; min-height: 0; padding: 0; }
"""


def strip(module, n):
    return GdkPixbuf.Pixbuf.new_from_file('%s/img/%s-%d.png' % (SHARE, module, n))


_cells = {}


def cell(module, n, i, w=16, h=None, key=(255, 0, 255)):
    """picture i of an image list as a surface of the screen's resolution"""
    k = (module, n, i)
    if k not in _cells:
        f = '%s/img/%s-%d%%s.png' % (SHARE, module, n)
        two = Gdk.Display.get_default().get_monitor(0).get_scale_factor() > 1
        pb = GdkPixbuf.Pixbuf.new_from_file(f % ('@2' if two else ''))
        z = 2 if two else 1
        hh = h * z if h else pb.get_height()
        pb = pb.new_subpixbuf(i * w * z, 0, w * z, hh).add_alpha(True, *key)
        s = Gdk.cairo_surface_create_from_pixbuf(pb, z, None)
        _cells[k] = s
    return _cells[k]


class Tool(Gtk.DrawingArea):
    """a button of the flat toolbar: its picture, the words below it, sometimes an arrow for a menu"""

    def __init__(self, bar, n, i, cb, menu=None):
        super().__init__()
        a11y.live(self, lambda: ('push button', self.words or self.get_tooltip_text() or '', 'p' + ('' if self.on else 'd')), lambda: self.on and self.cb and self.cb())
        self.bar, self.n, self.i, self.cb, self.menu, self.on, self.over, self.down = bar, n, i, cb, menu, True, False, False
        self.set_tooltip_text(tip(n)[1])
        self.words = tip(n)[2]
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect('draw', self.paint)
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', self.release)
        self.connect('enter-notify-event', lambda *_: self.look(True))
        self.connect('leave-notify-event', lambda *_: self.look(False))
        self.fit()

    def fit(self):
        text = self.bar.app.set['text']
        w = max(40, self.create_pango_layout(self.words).get_pixel_size()[0] + 8) if text else 24
        self.wide = w
        self.set_size_request(w + (12 if self.menu else 0), 38 if text else 22)
        self.queue_draw()

    def look(self, over):
        self.over = over
        self.bar.app.tell(tip(self.n)[0] if over else '')
        self.queue_draw()

    def turn(self, on):
        if on != self.on:
            self.on = on
            self.queue_draw()

    def paint(self, _w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        d = 1 if self.down and self.over else 0
        if self.on and self.over:
            edge(cr, 0, 0, self.wide, H, SHADOW if d else HILIGHT, HILIGHT if d else SHADOW)
            if self.menu:
                edge(cr, self.wide, 0, W - self.wide, H, HILIGHT, SHADOW)
        x, y = (self.wide - 16) // 2 + d, 4 + d
        if self.on:
            cr.set_source_surface(cell('dialer', self.bar.strip, self.i, key=(192, 192, 192)), x, y)
            cr.paint()
        else:
            Gdk.cairo_set_source_pixbuf(cr, self.bar.gray, x - 16 * self.i, y)
            cr.rectangle(x, y, 16, 15)
            cr.fill()
        if self.bar.app.set['text']:
            draw_text(cr, self, self.words, d, 21 + d, align='center', w=self.wide, disabled=not self.on)
        if self.menu:
            cr.set_source_rgb(*((0, 0, 0) if self.on else SHADOW))
            for k in range(3):
                cr.rectangle(self.wide + 3 + k, H // 2 - 1 + k, 5 - 2 * k, 1)
            cr.fill()
        return True

    def press(self, _w, ev):
        if ev.button == 1 and self.on:
            if self.menu and ev.x >= self.wide:
                self.drop()
            else:
                self.down = True
            self.queue_draw()
        return True

    def drop(self):
        from paneless_menu import popup_at
        m = self.menu()
        m.show_all()
        m.attach_to_widget(self)
        popup_at(m, self, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        self.kept = m

    def release(self, _w, ev):
        was, self.down = self.down, False
        self.queue_draw()
        if was and self.over and self.on and ev.button == 1:
            self.cb()
        return True


class Tools(Gtk.EventBox):
    strip = 102

    def __init__(self, app):
        super().__init__()
        self.app = app
        pb = strip('dialer', 102)
        self.gray = disabled_variant(pb)
        self.box = Gtk.Box()
        self.box.set_margin_start(3)
        self.box.set_margin_top(3)
        self.box.set_margin_bottom(2)
        self.add(self.box)
        self.b = {}
        for i, n, cb, menu in self.items(app):
            if n is None:
                g = Gtk.DrawingArea()
                a11y.decor(g)
                g.set_size_request(8, -1)
                g.connect('draw', lambda a, cr: (fill(cr, 3, 2, 1, a.get_allocated_height() - 4, SHADOW), fill(cr, 4, 2, 1, a.get_allocated_height() - 4, HILIGHT)) and True)
                self.box.pack_start(g, False, False, 0)
            else:
                self.b[n] = Tool(self, n, i, cb, menu)
                self.box.pack_start(self.b[n], False, False, 0)
        self.connect('draw', self.paint)

    @staticmethod
    def items(w):
        gap = (0, None, None, None)
        return ((0, 20100, w.dial, None), (1, 20130, w.redial, w.redial_menu), (2, 20170, w.more, w.speed_menu), gap, (3, 20050, w.new_conference, None),
                (4, 20053, w.join, None), (5, 20150, lambda: None, None), gap, (6, 31335, w.refresh, None), (7, 20191, w.toggle_calls, None), (8, 20152, w.preview, None))

    def paint(self, _w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        hline(cr, 0, W, 0, SHADOW)
        hline(cr, 0, W, 1, HILIGHT)
        self.propagate_draw(self.box, cr)
        return True

    def fit(self):
        for b in self.b.values():
            b.fit()


# ------------------------------------------------------------------------------------------------ the window of a call
class CallWindow(Gtk.Window):
    """dialog 180: who, the state with its animation, the buttons; it stands at the left or right edge of the screen"""

    def __init__(self, app, entry, incoming=False):
        super().__init__(title=D(132))
        self.app, self.e, self.incoming, self.state, self.call, self.began, self.up, self.pad = app, entry, incoming, '', None, 0, 0, None
        self.lift_box = None
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_icon_name('paneless-dialer')
        self.get_style_context().add_class('dialer-call')
        p = self.p = DlgPage('dialer', '180', custom={c: (lambda _c: Gtk.Fixed()) for c in (1050, 1053, 1054, 1055)})
        f = Gtk.EventBox()
        f.connect('draw', self.frame)
        f.add(p)
        p.set_margin_start(1)
        p.set_margin_end(1)
        p.set_margin_top(1)
        p.set_margin_bottom(1)
        self.add(f)
        self.anim = Gtk.DrawingArea()
        a11y.decor(self.anim)
        self.anim.set_size_request(24, 24)
        self.anim.connect('draw', self.draw_anim)
        p.w[1050].put(self.anim, 0, 0)
        self.film, self.frame_no = 'connecting', 0
        for cid in (1051, 1052):
            p.w[cid].set_line_wrap(True)
        self.buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        p.w[1054].put(self.buttons, 0, 0)
        self.small = Gtk.Box()
        p.w[1055].put(self.small, 0, 0)
        for i, n, cb in ((0, 20193, self.keypad), (5, 20213, self.speed)):
            self.small.pack_start(self.tool(i, n, cb), False, False, 0)
        p.text(1056, D(31202 if incoming else 31203))
        self.who()
        self.timer = GLib.timeout_add(100, self.tick)
        self.connect('destroy', lambda *_: self.timer and GLib.source_remove(self.timer))
        self.connect('delete-event', lambda *_: self.drop() or True)
        self.show_all()
        for cid in (1053, 1057):
            p.hide(cid)

    def frame(self, w, cr):
        a, b = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, a, b, FACE)
        edge(cr, 0, 0, a, b, HILIGHT, (.25, .25, .25))
        return False

    def tool(self, i, n, cb):
        b = Gtk.Button()
        b.set_relief(Gtk.ReliefStyle.NONE)
        b.get_style_context().add_class('dialer-small')
        b.set_focus_on_click(False)
        b.add(Gtk.Image.new_from_surface(cell('dialer', 203, i, 12, key=(192, 192, 192))))
        b.set_tooltip_text(D(n).split('\n')[1].replace('&', ''))
        b.set_size_request(20, 18)
        b.connect('clicked', lambda *_: cb())
        if n == 20193:
            self.pad_button = b
        return b

    def who(self):
        e = self.e
        shown = getattr(self, 'dialled', '') or e['address']
        self.p.text(1051, '\n'.join(x for x in dict.fromkeys((e['name'], shown)) if x) or A(2009))

    def draw_anim(self, _w, cr):
        if self.film:
            cr.set_source_surface(self.picture(), 0, 0)
            cr.paint()
        return True

    def picture(self):
        k = (self.film, self.frame_no)
        if k not in _cells:
            two = self.get_scale_factor() > 1
            z = 2 if two else 1
            pb = GdkPixbuf.Pixbuf.new_from_file('%s/img/dialer-anim-%s%s.png' % (SHARE, self.film, '@2' if two else ''))
            _cells[k] = Gdk.cairo_surface_create_from_pixbuf(pb.new_subpixbuf(self.frame_no * 24 * z, 0, 24 * z, 24 * z), z, None)
        return _cells[k]

    def tick(self):
        self.frame_no = (self.frame_no + 1) % 10
        self.anim.queue_draw()
        return True

    def show_state(self, state, text, film, acts):
        self.state, self.film = state, film
        self.p.text(1052, text)
        for c in self.buttons.get_children():
            c.destroy()
        for n, cb in acts:
            b = Gtk.Button.new_with_mnemonic(D(n).replace('&', '_'))
            b.set_size_request(138, 22)
            b.connect('clicked', lambda _b, cb=cb: cb())
            self.buttons.pack_start(b, False, False, 1)
        self.buttons.show_all()
        self.pad_button.set_sensitive(state in ('lift',))
        self.app.states()

    # ---- the call
    def ring(self, caller):
        self.e['address'], self.e['name'] = caller, caller
        self.who()
        if self.state != 'offering':
            self.show_state('offering', A(2511), 'ring', [(30028, self.take), (30033, self.reject)])
        self.app.sound('phone-incoming-call')

    def take(self):
        self.show_state('taking', A(2512), 'connecting', [(30022, self.drop)])
        self.app.waiting.answer = 'take'

    def reject(self):
        self.app.waiting.answer = 'reject'
        self.log()
        self.finish(D(30100))

    def start(self, m, number, shown):
        self.dialled, self.began = shown, time.time()
        self.who()
        self.show_state('calling', D(30049), 'connecting', [(30022, self.drop)])
        self.app.sound('phone-outgoing-calling')
        self.call = PhoneCall(m, number, self.happened)

    def happened(self, what, why=''):
        if self.state == 'gone':
            return
        if what == 'dialling':
            self.p.text(1052, A(1000))
        elif what == 'lift':
            self.up = time.time()
            self.show_state('lift', A(2505) if self.incoming else A(2506), 'connecting', [(30022, self.drop)])      # nobody but the user hears who answers
            self.lift()
        elif what == 'talk':
            self.show_state('talk', A(2505), 'connected', [(30022, self.drop)])
        elif what == 'failed':
            self.close_lift()
            self.log()
            self.finish(A(WHY.get(why, 2508)) + (' (%s)' % {'nodialtone': 'no dial tone', 'nocarrier': 'no carrier', 'delayed': 'delayed'}[why] if why in ('nodialtone', 'nocarrier', 'delayed') else ''))
        elif what == 'ended':
            self.close_lift()
            self.log()
            self.finish(D(30100))

    def lift(self):
        """the modem driver's "Lift the receiver and click Talk." """
        d = self.lift_box = dialog(self.app.win, 'unimdm', '1300', buttons=())
        d.set_modal(False)
        d.set_keep_above(True)
        d.page.click(1300, lambda *_: (self.close_lift(), self.call and self.call.do('talk')))
        d.page.click(1301, lambda *_: self.drop())
        d.connect('response', lambda *_: self.drop())
        d.show_all()
        d.present()

    def close_lift(self):
        d, self.lift_box = self.lift_box, None
        if d:
            d.destroy()

    def drop(self):
        if self.state in ('gone', 'over'):
            return self.vanish()
        if self.state == 'offering':
            return self.reject()
        self.close_lift()
        if self.call and self.state != 'talk':
            self.p.text(1052, A(2514))
            self.call.do('drop')
        else:                                                     # the telephone holds the line: putting the receiver down ends the call
            self.log()
            self.finish(D(30100))

    def log(self):
        if not getattr(self, 'logged', False):
            self.logged = True
            write_log(31101 if self.incoming else 31100, self.e['name'], getattr(self, 'dialled', '') or self.e['address'], self.began or time.time(),
                      int(time.time() - self.up) if self.up else 0)

    def finish(self, text):
        self.call = None
        acts = [(30021, self.vanish)]
        if tapi.digits(self.e['address']):
            acts.insert(0, (30020, self.again))
        self.show_state('over', text, '', acts)
        if self.pad:
            self.pad.destroy()
        if self.app.set['close']:
            GLib.timeout_add(3000, lambda: self.state == 'over' and self.vanish() and False)

    def again(self):
        e = dict(self.e, type='phone')
        self.vanish()
        self.app.place(e)

    def vanish(self):
        self.state = 'gone'
        self.close_lift()
        self.app.gone(self)
        self.destroy()

    def speed(self):
        self.app.edit_entry(self, dict(self.e, type='phone'))

    def keypad(self):
        """dialog 208: twelve buttons; each sends its tone while the modem holds the line"""
        if self.pad:
            return self.pad.present()
        d = self.pad = Gtk.Window(title=D(20193).split('\n')[1].replace('&', ''), transient_for=self, resizable=False)
        d.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        d.set_keep_above(True)
        d.connect('destroy', lambda *_: setattr(self, 'pad', None))
        f = Gtk.Fixed()
        f.get_style_context().add_class('dialer-pad')
        for i, ch in enumerate('123456789*0#'):
            b = Gtk.Button()
            b.set_size_request(35, 30)
            b.set_focus_on_click(False)
            b.add(Gtk.Image.new_from_surface(cell('dialer', 205, i, key=(192, 192, 192))))
            b.set_tooltip_text(D(20199 + '1234567890*#'.index(ch)).split('\n')[1])
            b.connect('clicked', lambda _b, ch=ch: self.call and self.call.do(ch))
            f.put(b, 3 + 36 * (i % 3), 3 + 31 * (i // 3))
        f.set_size_request(113, 129)
        d.add(f)
        x, y = self.get_position()
        d.move(x + 300, y + self.get_size()[1])
        d.connect('key-press-event', lambda _w, ev: (chr(Gdk.keyval_to_unicode(ev.keyval) or 32) in '0123456789*#') and (self.call and self.call.do(chr(Gdk.keyval_to_unicode(ev.keyval))), True)[1])
        d.show_all()


# ------------------------------------------------------------------------------------------------ the program
class Dialer:
    def __init__(self):
        install_css(CSS)
        self.set, self.calls, self.hidden, self.icon, self.asked = Store(), [], False, None, {}
        s = self.set
        self.win = app_window(NAME, 'paneless-dialer', resizable=True)
        self.win.set_default_size(*s['place'])
        self.win.connect('delete-event', lambda *_: self.leave() or True)
        self.win.connect('window-state-event', self.minimized)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(vb)
        self.build_menus(vb)
        self.tools = Tools(self)
        vb.pack_start(self.tools, False, False, 0)
        pan = self.pan = Gtk.Paned()
        pan.set_position(s['split'])
        vb.pack_start(pan, True, True, 0)
        self.tree = Gtk.TreeView(headers_visible=False, enable_search=False)
        self.nodes = Gtk.TreeStore(object, str, object)                      # picture, words, what it is
        self.tree.set_model(self.nodes)
        col, pic, text = Gtk.TreeViewColumn(''), Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        col.pack_start(pic, False)
        col.pack_start(text, True)
        col.set_cell_data_func(pic, lambda _c, r, m, it, *_: r.set_property('surface', m[it][0]))
        col.add_attribute(text, 'text', 1)
        self.tree.append_column(col)
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.get_style_context().add_class('dialer-left')
        sw.add(self.tree)
        pan.pack1(sw, False, False)
        self.stack = Gtk.Stack()
        self.stack.get_style_context().add_class('dialer-right')
        self.list = Gtk.TreeView(enable_search=False)
        self.rows = Gtk.ListStore(object, object, str, str, str)            # entry, picture, columns
        self.list.set_model(self.rows)
        self.right = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.right.add(self.list)
        self.stack.add_named(self.right, 'list')
        self.page = Gtk.DrawingArea()
        a11y.name(self.page, 'Phone Dialer')
        self.page.connect('draw', self.draw_page)
        f = Gtk.Frame(shadow_type=Gtk.ShadowType.IN)
        f.add(self.page)
        self.stack.add_named(f, 'text')
        pan.pack2(self.stack, True, False)
        self.status = StatusBar()
        vb.pack_start(self.status, False, False, 0)
        self.fill_tree()
        self.tree.get_selection().connect('changed', lambda *_: self.show_node())
        self.list.connect('row-activated', lambda *_: self.dial_selected())
        self.list.get_selection().connect('changed', lambda *_: self.states())
        for w, inside in ((self.tree, False), (self.list, True)):
            w.connect('button-press-event', self.right_click, inside)
        self.tree.get_selection().select_path((2,) if s['speed'] else (0,))
        vb.show_all()
        self.show_node()                                          # a stack turns only to a page that is shown
        self.tools.set_visible(s['tools'])
        self.status.set_visible(s['status'])
        self.states()
        self.waiting = Waiting(self)
        import faxcore
        faxcore.on_change(lambda w: w.startswith('want:') and self.waiting.release(20))
        self.tray()
        self.win.show()

    # ---- menus
    def build_menus(self, vb):
        mb = self.mb = MenuBuilder(self.win)
        s, self.gray = self.set, {}

        def it(label, n, cb, key=None):
            help_of[label.replace('_', '')] = n
            return (label, key, cb)
        help_of = {'Toolbars': 20250, 'Text Labels': 20215, 'Status Bar': 20249, 'Hide When Minimized': 31339, 'Always On Top': 20190, 'Automatically Close': 31354,
                   'Slide From Left': 20211, 'Slide From Right': 20212}
        spec = [('_File', [it('_Properties...', 31321, self.nothing), '-', it('_Hide Phone Dialer Window', 20040, self.hide), it('E_xit Phone Dialer', 20080, self.leave)]),
                ('_Edit', [it('_Add to Speed Dial List...', 20171, lambda: self.add_speed()), it('_Speed Dial List...', 20172, self.edit_list), '-', it('Add _User...', 31317, self.add_user),
                           it('Add Direc_tory...', 20067, self.add_server), it('_Delete', 31345, self.delete, 'Delete'), '-', it('_Options...', 20120, self.options)]),
                ('_View', [it('Call _Log...', 20239, self.show_log), '-', ('check', '_Toolbars', None, lambda on: self.view('tools', on), s['tools']),
                           ('check', 'Te_xt Labels', None, lambda on: self.view('text', on), s['text']), ('check', 'St_atus Bar', None, lambda on: self.view('status', on), s['status']),
                           ('check', '_Hide When Minimized', None, lambda on: self.view('hide', on), s['hide']), '-',
                           it('Show _Names With Conference Video', 30212, None), it('Full Size Conference _Video', 30210, None),
                           ('sub', 'Selected Conference Video _Scale', [it('_100%', 31351, None), it('_200%', 31352, None), it('_400%', 31353, None)]), '-',
                           it('Re_fresh', 31335, self.refresh, 'F5')]),
                ('_Phone', [it('D_ial...', 20100, self.dial), ('sub', '_Redial', [('x', None, None)]), ('sub', '_Speed Dial', [('x', None, None)]), '-',
                            it('_New Conference...', 20050, None), it('_Join Conference...', 20053, self.join), it('_Leave Conference', 20150, None)]),
                ('_Windows', [it('_Hide Call Windows', 20191, self.toggle_calls),
                              ('sub', '_Call Windows', [('check', '_Always On Top', None, lambda on: self.view('top', on), True), ('check', 'Aut_omatically Close', None, lambda on: self.view('close', on), s['close']),
                                                        '-', ('radio', 'slide', 'Slide From _Left', None, lambda: self.view('right', False), not s['right']),
                                                        ('radio', 'slide', 'Slide From _Right', None, lambda: self.view('right', True), s['right'])])]),
                ('_Help', [it('_Content and Index', 57666, lambda: spawn(['paneless-help', 'dialer_whatis_intro.htm'])), '-',
                           it('_About Phone Dialer...', 57664, lambda: about(self.win, NAME, 'paneless-dialer'))])]
        bar = mb.build(spec)
        vb.pack_start(bar, False, False, 0)
        self.item = {}

        def walk(menu):
            for m in menu.get_children():
                t = (m.get_label() or '').replace('_', '')
                if not t:
                    continue
                self.item[t] = m
                if t in help_of:
                    m.connect('select', lambda _m, n=help_of[t]: self.tell(tip(n)[0]))
                    m.connect('deselect', lambda _m: self.tell(''))
                if m.get_submenu():
                    walk(m.get_submenu())
        walk(bar)
        self.item['Redial'].get_submenu().connect('show', lambda m: self.fill_menu(m, self.redial_menu()))
        self.item['Speed Dial'].get_submenu().connect('show', lambda m: self.fill_menu(m, self.speed_menu()))
        for top in bar.get_children():
            top.get_submenu().connect('deactivate', lambda *_: self.tell(''))

    @staticmethod
    def fill_menu(menu, new):
        for c in menu.get_children():
            menu.remove(c)
        for c in new.get_children():
            new.remove(c)
            menu.append(c)
        menu.show_all()

    def entries_menu(self, entries, more=()):
        m = Gtk.Menu()
        for n, e in enumerate(entries):
            i = Gtk.MenuItem.new_with_mnemonic('_%d %s' % ((n + 1) % 10, self.words(e).replace('_', '__')))
            i.connect('activate', lambda _i, e=e: self.place(e))
            m.append(i)
        if not entries:
            i = Gtk.MenuItem(label=D(30162))
            i.set_sensitive(False)
            m.append(i)
        for n, cb in more:
            if cb is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            i = Gtk.MenuItem.new_with_mnemonic(mnemonic(D(n)))
            i.connect('activate', lambda _i, cb=cb: cb())
            m.append(i)
        return m

    @staticmethod
    def words(e):
        return e['name'] if e['name'] == e['address'] else '%s  %s' % (e['name'], e['address'])

    def redial_menu(self):
        return self.entries_menu(self.set['redial'])

    def speed_menu(self):
        s = self.set['speed']
        return self.entries_menu(s[:10], [(0, None), (30160, self.edit_list)] + ([(30161, self.more)] if len(s) > 10 else []))

    def nothing(self):
        pass

    def tell(self, text=''):
        if hasattr(self, 'status'):
            self.status.set_text(text or D(57345))

    def view(self, k, on):
        if not hasattr(self, 'status'):
            return
        self.set[k] = on
        self.set.save()
        if k == 'tools':
            self.tools.set_visible(on)
        elif k == 'status':
            self.status.set_visible(on)
        elif k == 'text':
            self.tools.fit()
        elif k in ('top', 'right'):
            self.arrange()

    def states(self):
        if not hasattr(self, 'waiting') and not hasattr(self, 'page'):
            return
        kind, _x = self.node()
        e = self.selected()
        for t, on in (('Properties...', False), ('Delete', bool(e) and kind in ('speed', 'users') or kind == 'server'), ('New Conference...', False), ('Leave Conference', False),
                      ('Hide Call Windows', bool(self.calls)), ('Add to Speed Dial List...', True)):
            self.item[t].set_sensitive(on)
        self.item['Hide Call Windows'].set_label('_Show Call Windows' if self.hidden else '_Hide Call Windows')
        b = self.tools.b
        for n, on in ((20130, bool(self.set['redial'])), (20050, False), (20150, False), (20191, bool(self.calls)), (20152, can_internet())):
            b[n].turn(on)
        b[20191].words = tip(31337)[2] if self.hidden else 'Hide'
        b[20191].queue_draw()
        self.tray()

    # ---- the tree and what it shows
    def fill_tree(self):
        st = self.nodes
        st.clear()
        p = lambda i: cell('dialer', 103, i)                      # noqa: E731
        net = st.append(None, [p(3), D(30723), ('internet', None)])
        for name in self.set['servers']:
            srv = st.append(net, [p(5), name, ('server', name)])
            st.append(srv, [p(6), D(30727), ('people', name)])
            st.append(srv, [p(9), D(30728), ('conferences', name)])
        st.append(None, [p(1), D(30721), ('users', None)])
        st.append(None, [p(8), D(30163), ('speed', None)])
        room = st.append(None, [p(15), D(30166), ('room', None)])
        st.append(room, [p(16), A(2006), ('me', None)])
        self.tree.expand_all()

    def node(self):
        m, it = self.tree.get_selection().get_selected()
        return m[it][2] if it else ('', None)

    def selected(self):
        m, it = self.list.get_selection().get_selected()
        return m[it][0] if it and self.stack.get_visible_child_name() == 'list' else None

    def show_node(self):
        kind, name = self.node()
        cols, rows, text = [], [], ''
        if kind == 'speed':
            cols = [(D(30165), 200), (D(30164), 200)]
            rows = [(e, cell('dialer', 124, KIND[e['type']]), e['name'], e['address'], '') for e in self.set['speed']]
            text = D(20416)
        elif kind == 'users':
            text = D(30619)
        elif kind == 'internet':
            text = D(30513) if self.set['servers'] else D(30218)
        elif kind == 'server':
            text = D(30513)
        elif kind in ('people', 'conferences'):
            state, got = self.asked.get(name, (None, []))
            text = {None: D(30216), 'asking': D(30215), 'failed': D(30214), 'there': D(30213)}[state]
            if kind == 'people':
                cols = [(D(30501), 160), (D(30507), 120), (D(30502), 160)]
                rows = [({'name': who, 'address': ip or mail, 'type': 'internet'}, cell('dialer', 124, 1), who, ip, mail) for who, ip, mail in got]
            if state is None:
                self.ask(name)
        elif kind in ('room', 'me'):
            text = A(2002)
        self.text = text
        self.rows.clear()
        for c in self.list.get_columns():
            self.list.remove_column(c)
        for i, (head, wide) in enumerate(cols):
            col, t = Gtk.TreeViewColumn(head), Gtk.CellRendererText()
            if i == 0:
                pic = Gtk.CellRendererPixbuf()
                col.pack_start(pic, False)
                col.set_cell_data_func(pic, lambda _c, r, m, it, *_: r.set_property('surface', m[it][1]))
            col.pack_start(t, True)
            col.add_attribute(t, 'text', 2 + i)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(wide)
            col.set_resizable(True)
            col.set_sort_column_id(2 + i)
            self.list.append_column(col)
        for r in rows:
            self.rows.append(list(r))
        self.stack.set_visible_child_name('list' if rows else 'text')
        self.page.queue_draw()
        self.states()

    def draw_page(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, (1, 1, 1))
        lay = w.create_pango_layout(self.text)
        lay.set_width(max(80, W - 40) * 1024)
        cr.set_source_rgb(0, 0, 0)
        cr.move_to(20, 16)
        from gi.repository import PangoCairo
        PangoCairo.show_layout(cr, lay)
        h = lay.get_pixel_size()[1]
        if self.node()[0] in ('internet', 'users', 'speed') and H - h > 230 and W > 200:
            cr.set_source_surface(cell('dialer', 325, 0, 180), W - 196, H - 192)
            cr.paint()
        return True

    def ask(self, name):
        self.asked[name] = ('asking', [])

        def run():
            try:
                got = ('there', ask_server(name))
            except (OSError, ValueError, IndexError, UnicodeError):
                got = ('failed', [])

            def done():
                self.asked[name] = got
                if self.node()[1] == name:
                    self.show_node()
                return False
            GLib.idle_add(done)
        threading.Thread(target=run, daemon=True).start()

    def refresh(self):
        kind, name = self.node()
        if name:
            self.ask(name)
        self.show_node()

    def right_click(self, w, ev, inside):
        if ev.button != 3 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        at = w.get_path_at_pos(int(ev.x), int(ev.y))
        if at:
            w.get_selection().select_path(at[0])
        elif inside:
            w.get_selection().unselect_all()
        kind, _n = self.node()
        e = self.selected() if inside else None
        acts = {'speed': [('_New Speed Dial...', self.add_speed), None, ('Edit _Speed Dial List...', self.edit_list)], 'internet': [('Add Direc_tory...', self.add_server)],
                'server': [('Add Direc_tory...', self.add_server), ('_Delete', self.delete), None, ('_Refresh', self.refresh)], 'users': [('Add _User...', self.add_user), None, ('_Refresh', self.refresh)],
                'people': [('_Refresh', self.refresh)], 'conferences': [('_Refresh', self.refresh)], 'room': [('_Join...', self.join)]}.get(kind, [])
        if e:
            acts = [('D_ial', self.dial_selected), None] + (acts + [('_Delete', self.delete)] if kind == 'speed' else [('_Add To Speed Dial List...', self.add_speed), ('_Refresh', self.refresh)])
        if not acts:
            return True
        m = self.menu_open = Gtk.Menu()
        for a in acts:
            i = Gtk.MenuItem.new_with_mnemonic(a[0]) if a else Gtk.SeparatorMenuItem()
            if a:
                i.connect('activate', lambda _i, cb=a[1]: cb())
            m.append(i)
        m.show_all()
        m.attach_to_widget(w)
        m.popup_at_pointer(ev)
        return True

    def delete(self):
        kind, name = self.node()
        e = self.selected()
        if kind == 'speed' and e:
            self.set['speed'] = [x for x in self.set['speed'] if x is not e]
        elif kind == 'server':
            if not self.sure(A(2003) % name):
                return
            self.set['servers'] = [x for x in self.set['servers'] if x != name]
            self.fill_tree()
            self.tree.get_selection().select_path((0,))
        self.set.save()
        self.show_node()

    def sure(self, text):
        d = Gtk.MessageDialog(transient_for=self.win, modal=True, message_type=Gtk.MessageType.QUESTION, text=text)
        d.set_title(NAME)
        d.add_button('_No', Gtk.ResponseType.NO)
        d.add_button('_Yes', Gtk.ResponseType.YES)
        d.set_default_response(Gtk.ResponseType.YES)
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.YES

    # ---- boxes
    def dial(self, address='', kind=None):
        """avtapi 102: the number is shown and changed here, Place Call dials"""
        d = dialog(self.box_parent(), 'avtapi', '102')
        p, s = d.page, self.set
        e = p.w[204].get_child() if isinstance(p.w[204], Gtk.ComboBox) else p.w[204]
        e.set_max_length(120)
        kind = kind or s['prefer']
        net = can_internet()

        def turned(*_):
            phone = p.check(228)
            p.text(206, A(3026 if phone else 3027))
            now = e.get_text()
            p.combo(204, list(dict.fromkeys(x['address'] for x in s['redial'] if x['type'] == ('phone' if phone else 'internet'))))
            e.set_text(now)

        def typed(*_):
            p.sensitive(257, bool(tapi.digits(e.get_text()) if p.check(228) else clean(e.get_text())))
        p.sensitive(229, net)
        p.check(228 if kind == 'phone' or not net else 229, True)
        p.w[228].connect('toggled', lambda *_: (turned(), typed()))
        p.w[206].set_line_wrap(True)
        turned()
        e.set_text(clean(address))
        e.connect('changed', typed)
        e.set_activates_default(True)
        p.check(270, s['add'])
        p.click(257, lambda *_: d.response(Gtk.ResponseType.OK))
        typed()                                                   # after click(), which switches its button on
        p.w[257].set_can_default(True)
        p.w[257].grab_default()
        d.show_all()
        e.grab_focus()
        r = d.run()
        entry = {'name': clean(e.get_text()), 'address': clean(e.get_text()), 'type': 'phone' if p.check(228) else 'internet'}
        add = p.check(270)
        d.destroy()
        if r == Gtk.ResponseType.OK:
            if add and not any((x['address'], x['type']) == (entry['address'], entry['type']) for x in s['speed']):
                s['speed'].append(entry)
                s.save()
                self.show_node()
            self.place(entry)

    def box_parent(self):
        return self.win if self.win.get_visible() else None

    def redial(self):
        if self.set['redial']:
            self.tools.b[20130].drop()

    def dial_selected(self):
        e = self.selected()
        if e:
            self.place(e)

    def add_speed(self):
        e = self.selected() if self.node()[0] == 'people' else None
        got = self.edit_entry(self.win, e or {'name': '', 'address': '', 'type': 'phone'})
        return got

    def edit_entry(self, parent, e, store=True):
        """dialog 202 -> the entry or None"""
        d = dialog(parent, 'dialer', '202')
        p = d.page
        p.text(3201, e['name'])
        p.text(3203, e['address'])
        p.w[3201].set_max_length(80)
        p.w[3203].set_max_length(120)
        p.check(TYPES.get(e['type'], 1157), True)
        p.sensitive(1159, e['type'] == 'conference')
        typed = lambda *_: p.sensitive(1, bool(clean(p.text(3203))))                  # noqa: E731
        p.w[3203].connect('changed', typed)
        for c in (3201, 3203):
            p.w[c].set_activates_default(True)
        d.show_all()
        typed()
        p.w[3201].grab_focus()
        r = d.run()
        a = clean(p.text(3203))
        new = {'name': clean(p.text(3201), 80) or a, 'address': a, 'type': next((k for k, c in TYPES.items() if p.check(c)), 'phone')}
        d.destroy()
        if r != Gtk.ResponseType.OK or not a:
            return None
        if store:
            self.set['speed'].append(new)
            self.set.save()
            self.show_node()
        return new

    @staticmethod
    def rows_of(entries):
        return [(e, e['name'], e['address']) for e in entries]

    def more(self):
        """dialog 200: dial one of the whole list"""
        d = dialog(self.win, 'dialer', '200')
        p = d.page
        tapirules.table(p.w[3125], [(D(30165), 110), (D(30164), 110)], self.rows_of(self.set['speed']))
        sel = p.w[3125].get_selection()
        chosen = lambda: (lambda m, it: m[it][0] if it else None)(*sel.get_selected())           # noqa: E731
        state = lambda *_: [p.sensitive(c, chosen() is not None) for c in (3126,)]                # noqa: E731
        sel.connect('changed', state)
        p.click(3126, lambda *_: d.response(Gtk.ResponseType.OK))
        p.click(3127, lambda *_: (self.edit_list(d), tapirules.table(p.w[3125], [(D(30165), 110), (D(30164), 110)], self.rows_of(self.set['speed']))))
        p.w[3125].connect('row-activated', lambda *_: d.response(Gtk.ResponseType.OK))
        d.show_all()
        if self.set['speed']:
            sel.select_path(0)
        state()
        r, e = d.run(), chosen()
        d.destroy()
        if r == Gtk.ResponseType.OK and e:
            self.place(e)

    def edit_list(self, parent=None):
        """dialog 201"""
        d = dialog(parent or self.win, 'dialer', '201')
        p, mine = d.page, [dict(e) for e in self.set['speed']]
        tv = p.w[3143]
        sel = tv.get_selection()

        def fill_(at=0):
            tapirules.table(tv, [(D(30165), 110), (D(30164), 110)], self.rows_of(mine))
            if mine:
                sel.select_path(max(0, min(at, len(mine) - 1)))
            state()

        def at():
            m, it = sel.get_selected()
            return m.get_path(it)[0] if it else -1

        def state(*_):
            n = at()
            for c, on in ((3140, n > 0), (3141, 0 <= n < len(mine) - 1), (3144, n >= 0), (3142, n >= 0)):
                p.sensitive(c, on)

        def shift(k):
            n = at()
            mine[n], mine[n + k] = mine[n + k], mine[n]
            fill_(n + k)

        def add(*_):
            e = self.edit_entry(d, {'name': '', 'address': '', 'type': 'phone'}, False)
            if e:
                mine.append(e)
                fill_(len(mine) - 1)

        def edit(*_):
            n = at()
            e = self.edit_entry(d, mine[n], False) if n >= 0 else None
            if e:
                mine[n] = e
                fill_(n)

        def drop(*_):
            n = at()
            mine.pop(n)
            fill_(n)
        sel.connect('changed', state)
        for c, cb in ((3140, lambda *_: shift(-1)), (3141, lambda *_: shift(1)), (3145, add), (3144, edit), (3142, drop)):
            p.click(c, cb)
        tv.connect('row-activated', edit)
        d.show_all()
        fill_()
        if d.run() == Gtk.ResponseType.OK:
            self.set['speed'] = mine
            self.set.save()
            self.show_node()
        d.destroy()

    def add_server(self):
        d = dialog(self.win, 'avtapi', '151')
        p = d.page
        e = p.w[208].get_child()
        e.set_activates_default(True)
        e.set_max_length(120)
        typed = lambda *_: p.sensitive(261, bool(re.fullmatch(r'[\w.-]+(:\d{1,5})?', e.get_text().strip())))        # noqa: E731
        e.connect('changed', typed)
        p.click(261, lambda *_: d.response(Gtk.ResponseType.OK))
        p.w[261].set_can_default(True)
        p.w[261].grab_default()
        d.show_all()
        typed()
        r, name = d.run(), e.get_text().strip()
        d.destroy()
        if r != Gtk.ResponseType.OK or not name:
            return
        if name in self.set['servers']:
            return message(self.win, A(2019) % name, Gtk.MessageType.WARNING, NAME)
        self.set['servers'].append(name)
        self.set.save()
        self.fill_tree()
        n = len(self.set['servers']) - 1
        self.tree.expand_all()
        self.tree.get_selection().select_path((0, n, 0))

    def add_user(self):
        """dialog 326: people of the network's own directory, which only a computer in a domain has"""
        d = dialog(self.win, 'dialer', '326')
        p = d.page
        for c in (1, 2001):
            p.sensitive(c, False)
        p.w[2000].connect('changed', lambda *_: p.sensitive(2001, bool(p.text(2000).strip())))
        p.hide(2020)

        def search(*_):
            message(d, D(31242), Gtk.MessageType.INFO, NAME)
        p.click(2001, search)
        d.show_all()
        p.w[2000].grab_focus()
        d.run()
        d.destroy()

    def join(self):
        message(self.win, A(3002), Gtk.MessageType.INFO, NAME)

    def new_conference(self):
        pass

    def preview(self):
        """sound and picture of an Internet call are NetMeeting's"""
        spawn(['conf'])

    def show_log(self):
        if not os.path.exists(LOG):
            os.makedirs(os.path.dirname(LOG), 0o700, exist_ok=True)
            os.close(os.open(LOG, os.O_WRONLY | os.O_CREAT, 0o600))
        spawn(['notepad', LOG])

    def options(self):
        if getattr(self, 'opt', None):
            return self.opt.present()
        self.opt = Options(self)
        self.opt.connect('destroy', lambda *_: setattr(self, 'opt', None))

    # ---- calls
    def modem(self, quiet=False):
        """the modem for phone calls: the one of Options or the first that is there"""
        ms = [m for m in tapi.modems() if m['dev']]
        return next((m for m in ms if m['id'] == self.set['line']), ms[0] if ms and (quiet or not self.set['line']) else None)

    def place(self, e):
        """after a click: dial"""
        e = dict(e)
        if e['type'] != 'phone':
            if not can_internet():
                return message(self.win, A(1005), Gtk.MessageType.ERROR, NAME)
            self.set.called(e)
            write_log(31100 if e['type'] == 'internet' else 31102, e['name'], e['address'], time.time(), 0)
            subprocess.Popen(['conf', 'callto:' + re.sub(r'\s', '', e['address'])], start_new_session=True)
            return self.states()
        if any(c.state not in ('over', 'gone') for c in self.calls):
            return message(self.win, 'The telephone line is in use.  Disconnect the current call first.', Gtk.MessageType.INFO, NAME)
        ms = [m for m in tapi.modems() if m['dev']]
        m = self.modem()
        if m is None and ms and self.sure(A(3015)):
            m = ms[0]
        if m is None:
            if not ms:
                message(self.win, A(1005), Gtk.MessageType.ERROR, NAME)
            return
        if tapi.current() is None and not tapirules.ensure_location(self.win):
            return
        d = tapi.translate(e['address'], tapi.current())
        if not tapi.digits(d.dial):
            return message(self.win, A(2508), Gtk.MessageType.ERROR, NAME)
        self.set.called(e)
        for c in [c for c in self.calls if c.state == 'over']:
            c.vanish()
        w = CallWindow(self, e)
        self.calls.append(w)
        self.hidden = False
        self.waiting.release(0)
        self.arrange()
        end = time.time() + 3

        def go():                                                 # the port that waited for calls is let go of first
            if self.waiting.line is not None and time.time() < end:
                return True
            if w.state != 'gone':
                w.start(m, d.dial, d.shown)
            return False
        if go():
            GLib.timeout_add(80, go)

    def ringing(self, caller):
        w = next((c for c in self.calls if c.state == 'offering'), None)
        if w is None:
            w = CallWindow(self, {'name': '', 'address': '', 'type': 'phone'}, incoming=True)
            w.began = time.time()
            self.calls.append(w)
            self.hidden = False
            self.arrange()
        w.ring(caller)

    def taken(self, m, line):
        w = next((c for c in self.calls if c.state == 'taking'), None)
        if w is None:
            return line.close()
        w.call = PhoneCall(m, '', w.happened, line)

    def gave_up(self):
        for w in [c for c in self.calls if c.state == 'offering']:
            w.log()
            w.finish(D(30100))

    def gone(self, w):
        self.calls = [c for c in self.calls if c is not w]
        self.states()

    def arrange(self):
        """the call windows stand below each other at the edge of the screen; hidden ones are only put away"""
        g = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        g, y = g.get_workarea(), 0
        for w in self.calls:
            if self.hidden:
                w.hide()
                continue
            w.show()
            a, b = w.get_size()
            w.move(g.x + (g.width - a if self.set['right'] else 0), g.y + y)
            w.set_keep_above(self.item['Always On Top'].get_active())
            y += b
        self.states()

    def toggle_calls(self):
        self.hidden = not self.hidden
        self.arrange()

    @staticmethod
    def sound(name):
        spawn(['canberra-gtk-play', '-i', name])

    # ---- icon, hiding, leaving
    def tray(self):
        if '/usr/local/lib/paneless/tray' not in sys.path:
            sys.path.append('/usr/local/lib/paneless/tray')
        busy = any(c.state not in ('over', 'gone') for c in self.calls)
        if self.icon is None:
            from trayconf import status_icon
            self.icon = status_icon(NAME)
            self.icon.connect('activate', lambda *_: self.present())
            self.icon.connect('popup-menu', self.tray_menu)
            self.busy = None
        if busy != self.busy:
            self.busy = busy
            self.icon.set_from_pixbuf(pixbuf('dialer-%d-16' % (116 if busy else 133), 'ico'))
            self.icon.set_tooltip_text(D(116 if busy else 133))

    def tray_menu(self, icon, button, when):
        m = self.menu_open = Gtk.Menu()

        def add(label, cb, sub=None):
            i = Gtk.MenuItem.new_with_mnemonic(label)
            if sub:
                i.set_submenu(sub)
            else:
                i.connect('activate', lambda *_: cb())
            m.append(i)
            return i
        if self.calls:
            add(D(30151 if self.hidden else 30150).replace('&', '_'), self.toggle_calls)
        bold = add('_Open...', self.present).get_child()
        from gi.repository import Pango
        a = Pango.AttrList()
        a.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
        bold.set_attributes(a)
        m.append(Gtk.SeparatorMenuItem())
        add('D_ial...', self.dial)
        add('_Redial', None, self.redial_menu())
        add('_Speed Dial', None, self.speed_menu())
        m.append(Gtk.SeparatorMenuItem())
        add('_About...', lambda: about(None, NAME, 'paneless-dialer'))
        add('E_xit Phone Dialer', self.leave)
        m.show_all()
        m.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, when)

    def present(self):
        self.win.show()
        self.win.deiconify()
        self.win.present_with_time(Gtk.get_current_event_time() or int(GLib.get_monotonic_time() / 1000))

    def hide(self):
        self.keep_place()
        self.win.hide()

    def minimized(self, _w, ev):
        if ev.changed_mask & Gdk.WindowState.ICONIFIED and ev.new_window_state & Gdk.WindowState.ICONIFIED and self.set['hide']:
            GLib.idle_add(lambda: self.hide() and False)
        return False

    def keep_place(self):
        if not self.win.is_maximized():
            self.set['place'] = list(self.win.get_size())
        self.set['split'] = self.pan.get_position()
        self.set.save()

    def leave(self):
        """dialog 145, and a call in progress is not cut off without a question"""
        if any(c.state not in ('over', 'gone') for c in self.calls):
            if not self.sure(D(31002)):
                return
        elif self.set['confirm'] and not getattr(self, 'leaving', False):
            self.leaving = True
            d = dialog(self.box_parent(), 'dialer', '145', custom={c: (lambda _c: self.bullet()) for c in (1154, 1155)})
            d.set_icon_name('paneless-dialer')
            d.show_all()
            for c in (1154, 1155):
                d.page.outer[c].set_no_show_all(False)
                d.page.outer[c].show_all()
            r = d.run()
            again = not d.page.check(2003)
            d.destroy()
            self.leaving = False
            if r != Gtk.ResponseType.OK:
                return
            if not again:
                self.set['confirm'] = False
        self.keep_place()
        self.waiting.quit = True
        self.waiting.release()
        for c in list(self.calls):
            if c.call:
                c.log()
                c.call.do('drop')
        GLib.timeout_add(400 if not self.calls else 2500, Gtk.main_quit)
        self.win.hide()
        self.icon.set_visible(False)

    @staticmethod
    def bullet():
        a = Gtk.DrawingArea()
        a.connect('draw', lambda _w, cr: (cr.arc(4, 4, 2.5, 0, 6.3), cr.set_source_rgb(0, 0, 0), cr.fill()) and False)
        return a


class Options(tapirules.cpl.Sheet if hasattr(tapirules, 'cpl') else object):
    def __init__(self, app):
        super().__init__(A(165), 'paneless-dialer', apply_cb=self.store, parent=app.win)
        self.app = app
        s = app.set
        self.ms = [m for m in tapi.modems() if m['dev']]
        p = self.p = add_page(self, DlgPage('avtapi', '161'), A(157).replace('&', ''))
        p.click(248, lambda *_: spawn(['paneless-cpl2', 'telephon']))
        net = can_internet()
        p.check(262 if s['prefer'] == 'phone' or not net else 263, True)
        p.sensitive(263, net)
        p.combo(225, ([('', A(3004))] + [(m['id'], m['name']) for m in self.ms]) if self.ms else [('', A(3005))], s['line'])
        p.combo(226, [('', 'NetMeeting' if net else A(3005))], '')
        p.combo(227, [('', A(3005))], '')
        for c, on in ((240, self.ms), (225, self.ms), (241, net), (226, False), (242, False), (227, False)):
            p.sensitive(c, bool(on))
        q = self.q = add_page(self, DlgPage('avtapi', '166'), A(162).replace('&', ''))
        q.click(254, lambda *_: spawn(['paneless-cpl', 'sounds']))
        q.combo(232, [('phone', A(3007)), ('internet', A(3008)), ('conference', A(3009))], 'phone')

        def line(*_):
            k = q.w[232].get_active_id()
            for c in (234, 235, 236):                             # the telephone at the line; NetMeeting chooses its own devices in its Options
                q.combo(c, [('', {'phone': A(3019), 'internet': A(3011)}.get(k, A(3006)))], '')
            q.check(249, k == 'internet' and net)
        q.w[232].connect('changed', line)
        line()
        for c in (237, 234, 238, 235, 239, 236, 249, 250, 5240):
            q.sensitive(c, False)
        q.text(5240, '9')
        fit_sheet(self)
        p.watch(lambda *_: self.apply.set_sensitive(True))
        self.show_all()
        self.apply.set_sensitive(False)

    def store(self, *_):
        s = self.app.set
        s['prefer'] = 'phone' if self.p.check(262) else 'internet'
        s['line'] = self.p.w[225].get_active_id() or ''
        s.save()
        self.app.waiting.release()
        self.apply.set_sensitive(False)
        return True


# ------------------------------------------------------------------------------------------------ start
XML = '<node><interface name="%s"><method name="Open"><arg type="s" direction="in"/></method></interface></node>' % BUS


def number_of(arg):
    """tel:+1-425-555-1212 of a page or a program, or a number"""
    from urllib.parse import unquote
    return clean(re.sub(r'(?i)^tel:(//)?', '', unquote(str(arg or ''))).split(';')[0])


def show(arg='', *_):
    """one Phone Dialer for each session; a number given to it stands in the Dial box and is not dialled"""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    r = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'RequestName', GLib.Variant('(su)', (BUS, 4)), None, 0, 3000, None).unpack()[0]
    if r not in (1, 4):
        bus.call_sync(BUS, PATH, BUS, 'Open', GLib.Variant('(s)', (arg or '',)), None, 0, 5000, None)
        return None
    app = Dialer()

    def called(_c, _s, _p, _i, _m, args, inv):
        inv.return_value(None)
        GLib.idle_add(lambda: (app.present(), args.unpack()[0] and app.dial(number_of(args.unpack()[0]), 'phone')) and False)
    bus.register_object_with_closures2(PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], called, None, None)
    if arg:
        GLib.idle_add(lambda: app.dial(number_of(arg), 'phone') and False)
    return app.win
