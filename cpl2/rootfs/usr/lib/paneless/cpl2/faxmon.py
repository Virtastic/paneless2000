"""The fax part of the notification area (stobject.dll): the Fax Monitor (box 1101), its icon while a fax is sent or received, the sounds
"Incoming Fax" and "Outgoing Fax", the question before a call is answered (box 1102), and the Send Fax Wizard for what was printed to the Fax
printer.  One for each session (paneless-faxwatch).  It only listens to the Fax Service and never starts it."""
import json
import os
import subprocess
import sys
import time

import faxcore
import tapirules
from cplbase import Gtk, Gdk, GLib, paint, pixbuf, spawn, sunken, surface
import w2kdlg
from w2kdlg import DlgPage, S, mnemonic
from gi.repository import Gio

sys.path.append('/usr/local/lib/paneless/tray')

ENDS = {'ok': 1404, 'got': 1404, 'broken': 1411, 'busy': 1405, 'noanswer': 1406, 'nodialtone': 1408, 'nocarrier': 1409, 'nofax': 1412, 'delayed': 1413, 'blacklisted': 1414, 'stopped': 1416, 'modem': 1417, 'error': 1410}
IN, OUT = 1301, 1302


def T(n, *a):
    s = S('stobject', n)
    for v in a:
        i = min((s.find(k) for k in ('%s', '%d', '%02d') if k in s), default=-1)
        if i < 0:
            break
        k = next(k for k in ('%02d', '%s', '%d') if s.startswith(k, i))
        s = s[:i] + (k % v) + s[i + len(k):]
    return s


class Film(Gtk.DrawingArea):
    """the CD's three little films: at rest, sending, receiving"""
    KIND = {'idle': (5, 200), 'send': (12, 250), 'recv': (20, 200)}

    def __init__(self, c):
        super().__init__()
        self.set_size_request(*c.px()[2:])
        self.kind, self.n, self.timer = 'idle', 0, 0
        self.connect('draw', self.draw)
        self.connect('unmap', lambda *_: self.stop())
        self.connect('map', lambda *_: self.play(self.kind))

    def stop(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def play(self, kind):
        if kind != self.kind or not self.timer:
            self.stop()
            self.kind, self.n = kind, 0
            if self.get_mapped() and kind != 'idle':
                self.timer = GLib.timeout_add(self.KIND[kind][1], self.step)
            self.queue_draw()

    def step(self):
        self.n = (self.n + 1) % self.KIND[self.kind][0]
        self.queue_draw()
        return True

    def draw(self, _w, cr):
        x, y = (self.get_allocated_width() - 271) // 2, (self.get_allocated_height() - 48) // 2
        cr.rectangle(x, y, 271, 48)
        cr.clip()
        paint(cr, 'faxmon-' + self.kind, x, y - 48 * self.n)
        return True


class Monitor(Gtk.Window):
    def __init__(self, watch):
        super().__init__()
        self.watch = watch
        self.set_icon_name('paneless-faxmon')
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER)
        p = self.p = DlgPage('stobject', '1101', custom={1001: Film})
        self.set_title(p.title)
        self.get_style_context().add_class(p.font_class)
        self.box = Gtk.Layout()                                   # as large as it is told: the list below stays hidden until Details >>
        self.box.put(p, 0, 0)
        self.add(self.box)
        p.w[1005].set_label(mnemonic(T(1430)))
        self.film = p.w[1001]
        tv = p.w[1008]
        tapirules.table(tv, [(T(1424), 80), (T(1425), 190)])
        self.log = tv.get_model()
        p.click(1005, lambda: self.details(not self.open))
        p.click(1007, watch.hangup)
        p.w[1006].connect('toggled', self.answer)
        self.connect('delete-event', lambda *_: self.hide() or True)
        self.connect('key-press-event', lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (self.hide() or True))
        self.box.show_all()
        self.full = self.p.get_size_request()
        self.open, self.setting = True, False
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        if w2kdlg.paneless_helpbtn:
            w2kdlg.paneless_helpbtn.enable(self)
        self.details(False)

    def details(self, on):
        """the list of events below the buttons"""
        self.open = on
        w, h = self.full
        self.p.w[1008].get_ancestor(Gtk.ScrolledWindow).set_visible(on) if self.p.w[1008].get_ancestor(Gtk.ScrolledWindow) else self.p.w[1008].set_visible(on)
        self.p.w[1005].set_label(mnemonic(T(1431 if on else 1430)))
        self.box.set_size_request(w, h if on else self.p.ctrl[1008].px()[1])
        self.resize(1, 1)

    def answer(self, b):
        if not self.setting:
            self.watch.answer_next(b.get_active())

    def show_state(self, w):
        p = self.p
        p.text(1002, w.line1)
        p.text(1003, w.line2)
        p.text(1004, w.clock())
        p.sensitive(1007, w.kind in ('sending', 'receiving'))
        self.setting = True
        p.sensitive(1006, w.kind in ('idle', 'ringing') and w.answers)
        p.check(1006, w.next)
        self.setting = False
        self.film.play({'sending': 'send', 'receiving': 'recv'}.get(w.kind, 'idle'))

    def log_event(self, text):
        import paneless_region as region
        self.log.append((None, region.clock(time.time()), text))
        if len(self.log) > 200:
            self.log.remove(self.log.get_iter_first())


class Question(Gtk.Window):
    """Incoming Call: Answer this call?"""

    def __init__(self, yes, gone):
        super().__init__()
        p = DlgPage('stobject', '1102')
        self.set_title(p.title)
        self.set_icon_name('paneless-faxmon')
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_keep_above(True)
        self.get_style_context().add_class(p.font_class)
        self.add(p)
        p.click(6, lambda: (yes(), self.destroy()))
        p.click(7, lambda: (gone(), self.destroy()))
        p.w[7].grab_focus()                                       # a key pressed by chance answers nothing
        self.connect('delete-event', lambda *_: gone() and False)
        self.connect('key-press-event', lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (gone(), self.destroy(), True)[2])
        self.show_all()


class FaxWatch:
    def __init__(self, *_):
        import socket
        self.lock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self.lock.bind('\0paneless-faxwatch-%d-%s' % (os.getuid(), os.environ.get('DISPLAY', '').split('.')[0]))
        except OSError:                                           # it runs: tell it that the settings are new
            try:
                Gio.bus_get_sync(Gio.BusType.SESSION, None).emit_signal(None, '/org/paneless/FaxWatch', 'org.paneless.FaxWatch', 'Reload', None)
                Gio.bus_get_sync(Gio.BusType.SESSION, None).flush_sync(None)
            except GLib.Error:
                pass
            sys.exit(0)
        self.icon = self.win = self.ask = self.timer = None
        self.kind, self.line1, self.line2, self.since, self.stopped, self.dev = 'idle', T(1418), '', 0, 0, ''
        self.answers, self.next = False, False
        self.busy = self.again = False
        self.last, self.no = '', 0
        self.wizard = None
        faxcore.on_change(self.changed)
        Gio.bus_get_sync(Gio.BusType.SESSION, None).signal_subscribe(None, 'org.paneless.FaxWatch', 'Reload', None, None, 0, lambda *_a: self.settings())
        Gio.bus_get_sync(Gio.BusType.SYSTEM, None).signal_subscribe('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', '/org/freedesktop/DBus', faxcore.NAME, 0,
                                                                   lambda _c, _s, _p, _i, _n, a: self.owner(a.unpack()[2]))
        self.settings()
        if faxcore.running():
            self.look()
            if faxcore.printers():
                self.printed()

    def settings(self):
        self.set = faxcore.load()['monitor']
        if self.win is not None:
            self.win.set_keep_above(self.set['top'])
        if self.set['manual']:                                    # chosen by the user: this one starts the service, it has to listen
            self.manual(True)
        elif getattr(self, 'by_hand', False):
            self.manual(False)

    def manual(self, on):
        self.by_hand = on
        try:
            faxcore.call('Manual', GLib.Variant('(b)', (on,)))
        except faxcore.FaxError:
            self.by_hand = False

    def owner(self, new):
        if not new:
            self.state('idle', T(1418), '')
        elif getattr(self, 'by_hand', False):
            GLib.timeout_add(1500, lambda: self.manual(True) and False)

    # ---- what the service says
    def changed(self, what):
        me = ':%d' % os.getuid()
        if what == 'printed' + me:
            self.printed()
        elif what == 'received':
            self.sound('in')
            self.tip = T(1429)
            if self.win:
                self.win.log_event(self.tip)
        elif what.endswith(me):
            if what.startswith('sent:'):
                self.sound('out')
        self.look()

    def look(self):
        if self.busy:
            self.again = True
            return

        def got(con, res):
            self.busy = False
            try:
                self.take(json.loads(con.call_finish(res).unpack()[0]))
            except GLib.Error:
                pass
            if self.again:
                self.again = False
                self.look()
        self.busy = True
        faxcore.bus().call(faxcore.NAME, faxcore.PATH, faxcore.NAME, 'Look', None, None, Gio.DBusCallFlags.NO_AUTO_START, 10000, None, got)

    def take(self, s):
        d = next((d for d in s['devices'] if d['state'] in ('sending', 'receiving', 'ringing')), None)
        self.answers, self.next = bool(s['admin'] and s['devices']), bool(s.get('next'))
        self.question(next((d for d in s['devices'] if d['state'] == 'ringing'), None))
        if d is None:
            if self.kind != 'idle':
                dev = next((x for x in s['devices'] if x['id'] == self.dev), None)
                self.state('idle', '', '', dev)
            self.show()
            return
        self.dev = d['id']
        if d['state'] == 'sending':
            mine = d.get('to')
            words = T(1401, d.get('shown', '')) if d['doing'] in ('initializing', 'dialing') else T(1402, min(d['page'] + 1, d.get('pages') or 1), d.get('pages') or 1)
            if mine is None:                                      # another user's fax: that there is one, not to whom
                words = T(1401, '').strip() if d['doing'] in ('initializing', 'dialing') else 'Sending'
            self.state('sending', words, T(1423, mine) if mine else '', d)
        elif d['state'] == 'receiving':
            self.state('receiving', T(1403, d['page'] + 1) if d['doing'] in ('connected', 'received') else T(1420), T(1422, d['caller']) if d.get('caller') else '', d)
        else:
            self.state('ringing', T(1415), T(1422, d['caller']) if d.get('caller') else '', d)
        self.show()

    def question(self, d):
        """answer this call?  Also while another modem sends a fax"""
        self.rings = d['id'] if d else ''
        if d is None:
            if self.ask is not None:
                self.ask.destroy()
                self.ask = None
            self.no = 0
        elif self.set['manual'] and self.answers and self.ask is None and not self.no:
            self.ask = Question(self.answer, self.refuse)
            self.ask.present_with_time(Gdk.CURRENT_TIME)

    def refuse(self):
        self.ask, self.no = None, 1

    def answer(self):
        self.ask = None
        try:
            faxcore.call('Answer', GLib.Variant('(s)', (getattr(self, 'rings', ''),)))
        except faxcore.FaxError as e:
            from cplbase import message
            message(self.win, str(e), Gtk.MessageType.ERROR, 'Fax Monitor')

    def answer_next(self, on):
        """the check box: a call that rings is answered now, otherwise the next one"""
        if on and getattr(self, 'rings', ''):
            self.answer()
            return
        try:
            faxcore.call('Next', GLib.Variant('(b)', (on,)))
        except faxcore.FaxError as e:
            from cplbase import message
            message(self.win, str(e), Gtk.MessageType.ERROR, 'Fax Monitor')
        self.look()

    def hangup(self):
        try:
            faxcore.call('Hangup', GLib.Variant('(s)', (self.dev,)), start=False)
        except faxcore.FaxError as e:
            from cplbase import message
            message(self.win, str(e), Gtk.MessageType.ERROR, 'Fax Monitor')

    def state(self, kind, a, b, d=None):
        if kind == 'idle' and self.kind != 'idle':
            self.stopped = time.time()
            a = T(ENDS.get((d or {}).get('ended'), 1418))
            b = self.line2
        if kind != 'idle' and self.kind == 'idle':
            self.since, self.stopped, self.tip = time.time(), 0, None
            if self.set['monitor']:
                self.open()
        text = a
        self.kind, self.line1, self.line2 = kind, a, b
        if text and text != self.last and (kind != 'idle' or self.win):
            self.last = text
            if self.win:
                self.win.log_event(text + (' ' + b if b and kind != 'idle' else ''))
        if self.win:
            self.win.show_state(self)
        if kind != 'idle' and not self.timer:
            self.timer = GLib.timeout_add(1000, self.tick)

    def clock(self):
        if not self.since:
            return ''
        n = int((self.stopped or time.time()) - self.since)
        return T(1421, n // 60, ':', n % 60)

    def tick(self):
        if self.win and self.win.get_visible():
            self.win.show_state(self)
        if self.kind == 'idle':
            self.timer = None
            return False
        return True

    # ---- icon and window
    def show(self):
        want = self.set['icon'] and (self.kind in ('sending', 'receiving', 'ringing') or getattr(self, 'tip', None))
        if not want:
            if self.icon is not None:
                self.icon.set_visible(False)
                self.icon = None
            return
        if self.icon is None:
            from trayconf import status_icon
            self.icon = status_icon('Fax Monitor')
            self.icon.connect('activate', lambda *_: self.open(True))
            self.icon.connect('popup-menu', self.menu)
        pb = pixbuf('stobject-%d-16' % (OUT if self.kind == 'sending' else IN), 'ico')
        self.icon.set_from_pixbuf(pb)
        self.icon.set_tooltip_text(self.line1 if self.kind != 'idle' else getattr(self, 'tip', '') or '')

    def menu(self, icon, button, when):
        m = Gtk.Menu()
        for n, cmd in ((1426, ['paneless-cpl2', 'fax', 'Status Monitor']), (1427, ['paneless-cpl2', 'faxqueue']), (1428, ['paneless-explorer', faxcore.FAXES])):
            i = Gtk.MenuItem.new_with_mnemonic(mnemonic(T(n)))
            i.connect('activate', lambda _i, c=cmd: spawn(c))
            m.append(i)
        m.show_all()
        m.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, when)
        self.m = m

    def open(self, clicked=False):
        if self.win is None:
            self.win = Monitor(self)
        self.win.set_keep_above(self.set['top'])
        self.win.set_focus_on_map(clicked)                        # comes up by itself: what is typed elsewhere stays there
        self.win.show_state(self)
        self.win.show()
        if clicked:
            self.win.present_with_time(Gtk.get_current_event_time())
            self.tip = None
            self.show()

    def sound(self, what):
        if self.set['sound']:
            spawn(['canberra-gtk-play', '-i', {'in': 'phone-incoming-call-fax', 'out': 'phone-outgoing-calling-fax'}[what]])

    # ---- the printer
    def printed(self):
        """one wizard after the other: the next document waits until the first wizard is closed"""
        if self.wizard is not None and self.wizard.poll() is None:
            return
        try:
            self.wizard = subprocess.Popen(['paneless-cpl2', 'faxsend', '--printed'], start_new_session=True)
        except OSError:
            return

        def wait():
            if self.wizard.poll() is None:
                return True
            if self.wizard.returncode == 0:
                self.printed()
            return False
        GLib.timeout_add(500, wait)
