"""Properties of a telephone line modem on the pages of modemui.dll (117 General, 122 Diagnostics, 102 Advanced; 128 and 129 behind Change
Default Preferences), and the Install New Modem wizard of mdminst.dll."""
import os
import re
import threading
import time

import tapi
from cplbase import Gtk, GLib, Sheet, cpl, image, paint, pixbuf
from tapirules import table, row_of
from telhelp import ask
from w2kdlg import DlgPage, S, Trackbar, add_page, fit_sheet
from wizard97 import Wizard, Interior

SPEEDS = (300, 1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600)


def MS(n, *a):
    s = S('mdminst', n)
    for i, v in enumerate(a, 1):
        s = s.replace('%%%d!d!' % i, str(v)).replace('%%%d' % i, str(v))
    for v in a:
        s = s.replace('%s', str(v), 1) if '%s' in s else s
    return s.replace('&&', '&')


def log_file(m):
    d = os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'), 'paneless')
    return os.path.join(d, 'ModemLog_%s.txt' % re.sub(r'[^\w .-]', '_', m['name'])[:60])


class Preferences(Sheet):
    """Default preferences: what the programs that dial take when they are not told otherwise"""

    def __init__(self, parent, m, done):
        super().__init__('%s Default Preferences' % m['name'], 'phone', apply_cb=self.store, parent=parent)
        self.m, self.done = m, done
        g = self.g = add_page(self, DlgPage('modemui', 128))
        g.check(1002, bool(m.get('manual')))
        g.check(1042, bool(m.get('idle')))
        g.text(1043, str(m.get('idle') or 30))
        g.text(1040, str(m.get('timeout') or 60))
        g.combo(1036, [(str(s), str(s)) for s in SPEEDS], str(m['speed']))
        g.combo(1037, [('0', S('modemui', 465))], '0')
        g.combo(1099, [('0', S('modemui', 469))], '0')
        g.combo(1031, [('hard', S('modemui', 261)), ('soft', S('modemui', 260)), ('none', S('modemui', 262))], m.get('flow', 'hard'))
        for c in (1037, 1099):                                    # every maker has its own command for these: the modem's own setting is used
            g.sensitive(c, False)
        look = lambda *_: g.sensitive(1043, g.check(1042))        # noqa: E731
        g.w[1042].connect('toggled', look)
        look()
        g.watch(self.changed)
        a = self.a = add_page(self, DlgPage('modemui', 129))
        a.check(1000, bool(m.get('term_before')))
        a.check(1001, bool(m.get('term_after')))
        a.combo(1025, [('8', '8')], '8')
        a.combo(1028, [('n', S('modemui', 252))], 'n')
        a.combo(1030, [('1', '1')], '1')
        a.combo(1038, [('std', S('modemui', 266))], 'std')
        for c in (1025, 1028, 1030, 1038):                        # HyperTerminal has its own; everything else needs 8 bits
            a.sensitive(c, False)
        a.watch(self.changed)
        fit_sheet(self)
        self.show_all()

    def store(self):
        g, a = self.g, self.a
        n = lambda t, d, hi: max(1, min(hi, int(tapi.digits(t) or d)))      # noqa: E731
        self.done({'manual': g.check(1002), 'idle': n(g.text(1043), 30, 999) if g.check(1042) else 0, 'timeout': n(g.text(1040), 60, 255),
                   'speed': int(g.w[1036].get_active_id()), 'flow': g.w[1031].get_active_id(), 'term_before': a.check(1000), 'term_after': a.check(1001)})


class ModemProperties(Sheet):
    def __init__(self, parent, m, done=None):
        super().__init__('%s Properties' % m['name'], 'phone', apply_cb=self.store, parent=parent, main=parent is None)
        self.m, self.done, self.more, self.saved = dict(m), done, {}, True
        self.general()
        self.diagnostics()
        self.advanced()
        fit_sheet(self)
        self.show_all()
        self.p.w[1032].set_value(self.m['volume'])
        self.apply.set_sensitive(False)

    def general(self):
        m = self.m
        p = self.p = add_page(self, DlgPage('modemui', 117, custom={1032: lambda c: Trackbar()}))
        p.text(1095, m['com'] or S('mdminst', 2007))
        t = p.w[1032]
        t.set_range(0, 3)
        t.set_increments(1, 1)
        t.get_adjustment().connect('value-changed', self.changed)
        p.combo(1036, [(str(s), str(s)) for s in SPEEDS], str(m['speed']))
        p.check(1003, m['dialtone'])
        p.watch(self.changed)

    def diagnostics(self):
        p = self.d = add_page(self, DlgPage('modemui', 122))
        usb = tapi.usb_of(self.m['dev'])[0] if self.m['dev'] else ''
        rows = []
        if usb:
            rows = [(None, 'Hardware ID', 'USB\\VID_%s&PID_%s' % (tapi._read(usb + '/idVendor').upper(), tapi._read(usb + '/idProduct').upper()))]
        elif self.m['dev']:
            rows = [(None, 'Port', self.m['com'])]
        table(p.w[1042], [('Field', 100), ('Value', 180)], rows)
        table(p.w[1041], [(S('modemui', 3212), 80), (S('modemui', 3213), 180)])
        p.click(1096, self.query)
        p.sensitive(1096, bool(self.m['dev']))
        d = tapi.load()
        p.check(1020, self.m['id'] in d.get('logs', []))
        p.click(1094, lambda: cpl.spawn(['paneless-notepad', log_file(self.m)]))
        p.sensitive(1094, os.path.exists(log_file(self.m)))
        p.watch(self.changed, [1020])

    def query(self):
        self.d.sensitive(1096, False)
        self.d.w[1041].get_model().clear()
        dev, speed = self.m['dev'], self.m['speed']

        def job():
            try:
                r = tapi.probe(dev, speed)
            except tapi.NoModem:
                r = 0
            GLib.idle_add(show, r)

        def show(r):
            if self.get_visible():
                st = self.d.w[1041].get_model()
                for c, res, out in r['answers'] if r else []:
                    st.append((None, c, out or res or S('modemui', 3207)))
                self.d.sensitive(1096, True)
                if not r:
                    cpl.message(self, 'The modem is being used by another program, or it is not there.' if r == 0 else 'The modem failed to respond. Make sure that '
                                'the modem is properly connected and turned on.', Gtk.MessageType.ERROR, self.get_title())
                elif r['classes'] != self.m['classes']:
                    self.more['classes'], self.more['voice'] = r['classes'], r['voice']
        threading.Thread(target=job, daemon=True).start()

    def advanced(self):
        p = self.a = add_page(self, DlgPage('modemui', 102))
        p.text(1016, self.m['init'])
        p.combo(1013, [('0', tapi.country(tapi.home_country()).name)], '0')
        p.sensitive(1013, False)                                  # set in the modem at the factory; there is no common command for it
        com = self.m['com']
        p.sensitive(1100, False)                                  # FIFO buffers of a built-in port: Device Manager shows them, this one is on USB
        if com and '/ttyS' in self.m['dev']:
            p.click(1100, lambda: cpl.spawn(['paneless-cpl2', 'telephon', 'port', self.m['dev']]))
            p.sensitive(1100, False)
        p.click(3, lambda: Preferences(self, dict(self.m, **self.more), self.prefer))
        p.watch(self.changed, [1016])

    def prefer(self, what):
        self.more.update(what)
        self.p.w[1036].set_active_id(str(what['speed']))
        self.changed()

    def store(self):
        self.saved = True
        init = self.a.text(1016).strip()
        if tapi.clean_init(init) != re.sub(r'^AT', '', init.replace(' ', '').upper()):
            self.saved = False
            self.notebook.set_current_page(2)
            cpl.message(self, 'The extra initialization commands may only set something in the modem. Commands that dial or answer are not accepted here.',
                        Gtk.MessageType.WARNING, self.get_title())
            return
        d = tapi.load()                                           # a log is this user's own choice
        logs = [x for x in d.get('logs', []) if x != self.m['id']] + ([self.m['id']] if self.d.check(1020) else [])
        if logs != d.get('logs', []):
            d['logs'] = logs
            tapi.save(d)
        new = dict(self.more, volume=int(self.p.w[1032].get_value()), dialtone=self.p.check(1003), init=init, speed=int(self.p.w[1036].get_active_id()))
        change = {k: v for k, v in new.items() if self.m.get(k) != v}
        if change:
            self.saved = ask([dict(change, do='modem', id=self.m['id'], name=self.m['name'], com=self.m['com'])], self, self.get_title())
            if self.saved:
                self.m.update(change)
                self.more = {}
                if self.done:
                    self.done()

    def on_apply(self):
        self.store()
        self.apply.set_sensitive(not self.saved)

    def on_ok(self):
        if self.apply.get_sensitive():
            self.store()
        if self.saved:
            self.destroy()


# ------------------------------------------------------------------------------------------------ Install New Modem
class Step(Interior):
    """a page of mdminst.dll: the head of the wizard and the template under it, with its picture at the left"""

    def __init__(self, sub, dlg):
        super().__init__(MS(3001), sub, art_modem)
        self.t = DlgPage('mdminst', dlg)
        self.put(image('mdminst-101'), 21, 60)
        self.put(self.t, 21, 60)


def art_modem(cr, c):
    """the picture of modemui.dll in the head"""
    s = pixbuf('modemui-5100-32', 'ico')
    if s:
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        paint(cr, 'modemui-5100-32', 8, 8, 'ico')


class ModemWizard(Wizard):
    title, art, icon_name = '', art_modem, 'phone'

    def __init__(self, parent, done):
        self.title = MS(3001)
        self.done, self.found, self.stop = done, [], threading.Event()
        super().__init__(parent)
        self.connect('destroy', lambda *_: self.stop.set())

    def step(self, name, head, dlg):
        p = Step(MS(head), dlg)
        self.stack.add_named(p, name)
        return p.t

    def pages(self):
        self.t = {n: self.step(n, h, d) for n, h, d in (('welcome', 3002, 10000), ('port', 3003, 20001), ('detect', 3004, 20005), ('none', 3005, 20006),
                                                        ('found', 3001, 20007), ('finish', 3008, 20009))}
        t = self.t['port']
        lb = self.ports = t.w[1006]
        st = Gtk.ListStore(str, str)
        used = [m['dev'] for m in tapi.modems([])]
        for com, dev in tapi.ports():
            if dev not in used:
                st.append((com, dev))
        lb.set_model(st)
        for c in lb.get_columns():
            lb.remove_column(c)
        lb.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0))
        t.text(1005, MS(3067, len(st)))
        lb.get_selection().connect('changed', self.update)
        f = self.t['found']
        self.list = f.w[1101]
        f.sensitive(1004, False)

    def ready(self, name):
        if name == 'port':
            return self.ports.get_selection().get_selected()[1] is not None
        if name == 'none':
            return False                                          # there is no list of makers' drivers: a modem that takes AT commands needs none
        if name == 'detect':
            return False
        if name == 'found':
            return any(r[1] for r in self.list.get_model() or [])
        return True

    def entered(self, name):
        if name == 'welcome':
            self.t['welcome'].sensitive(1001, False)
        if name == 'port':
            st = self.ports.get_model()
            if not len(st):
                cpl.message(self, MS(3106).split(': ')[-1], Gtk.MessageType.WARNING, self.title)
            elif self.ports.get_selection().get_selected()[1] is None:
                self.ports.get_selection().select_path(0)
            return self.ports
        if name == 'finish':
            self.cancel.set_sensitive(False)

    def next_page(self, name):
        if name == 'welcome':
            return 'port'
        if name == 'port':
            m, it = self.ports.get_selection().get_selected()
            GLib.idle_add(self.detect, m[it][0], m[it][1])
            return 'detect'
        if name == 'found':
            jobs = [{'do': 'modem', 'id': i, 'name': r['name'], 'com': com, 'classes': r['classes'], 'voice': r['voice']} for (com, i, r) in self.found]
            if ask(jobs, self, self.title):
                self.done()
                return 'finish'
            return None
        if name == 'finish':
            self.destroy()
        return None

    def detect(self, com, dev):
        t = self.t['detect']
        t.text(1001, com)
        t.text(1000, MS(3021))

        def job():
            time.sleep(.6)
            for speed in (115200, 9600):
                try:
                    r = tapi.probe(dev, speed)
                except tapi.NoModem:
                    return 'busy'
                if r:
                    return r
            return None

        def done(r):
            if self.page != 'detect':
                return
            if r == 'busy' or not r:
                if r == 'busy':
                    cpl.message(self, MS(3039, com).strip(), Gtk.MessageType.WARNING, self.title)
                self.goto('none', False)
                return
            self.found = [(com, tapi.identity(dev), r)]
            st = Gtk.ListStore(object, bool, str)
            st.append((None, True, r['name']))
            for c in self.list.get_columns():
                self.list.remove_column(c)
            self.list.set_model(st)
            tick = Gtk.CellRendererToggle()
            col = Gtk.TreeViewColumn('')
            col.pack_start(tick, False)
            col.add_attribute(tick, 'active', 1)
            text = Gtk.CellRendererText(xalign=0)
            col.pack_start(text, True)
            col.add_attribute(text, 'text', 2)
            self.list.append_column(col)
            self.list.set_headers_visible(False)
            tick.connect('toggled', lambda _c, path: (st.set_value(st.get_iter(path), 1, not st[path][1]), self.update()))
            self.goto('found', False)
        self.work(job, done)
        return False
