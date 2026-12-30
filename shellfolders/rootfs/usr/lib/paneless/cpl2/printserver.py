"""Print Server Properties (printui.dll dialogs 516, 518, 519, 517, 501).

  paneless-cpl2 printserver [TAB]        TAB: Forms, Ports, Drivers, Advanced or 0-3

Everything shown comes from CUPS: the paper sizes its printers offer, the device addresses, the drivers its printers use, the
folder and the log level in its own configuration. CUPS has no paper sizes, ports or drivers apart from a printer, so what
would add or remove one alone is grey. Real: Metric/English, Configure Port, driver Properties, the three log settings.
"""
import os
import re
import socket
import threading

from cplbase import Gtk, GLib, Pango, icon, message, sunken
import cupsinfo
import cupsipp
import printadmin as pa
from printerprops import PW, QSheet, SIZES, TcpConfig, wait
from w2kdlg import DlgPage, Etched, S, add_page

T = lambda n, d: S('printui', n, d)
SERVER = socket.gethostname().split('.')[0].upper()
CUPSD, FILES = '/etc/cups/cupsd.conf', '/etc/cups/cups-files.conf'
LEVELS = ('none', 'emerg', 'alert', 'crit', 'error', 'warn', 'notice', 'info', 'debug', 'debug2')

# PWG paper names -> the form names of Windows 2000
FORMS = {'na_letter': 'Letter', 'na_legal': 'Legal', 'na_ledger': 'Tabloid', 'na_invoice': 'Statement', 'na_executive': 'Executive',
         'na_foolscap': 'Folio', 'na_quarto': 'Quarto', 'na_number-9': 'Envelope #9', 'na_number-10': 'Envelope #10', 'na_number-11': 'Envelope #11',
         'na_number-12': 'Envelope #12', 'na_number-14': 'Envelope #14', 'na_c': 'C size sheet', 'na_d': 'D size sheet', 'na_e': 'E size sheet',
         'na_monarch': 'Envelope Monarch', 'na_personal': '6 3/4 Envelope', 'na_index-4x6': 'Index Card 4x6', 'na_10x14': '10x14', 'na_11x17': '11x17',
         'na_fanfold-eur': 'German Std Fanfold', 'na_fanfold-us': 'US Std Fanfold', 'jis_b4': 'B4 (JIS)', 'jis_b5': 'B5 (JIS)', 'jis_b6': 'B6 (JIS)',
         'iso_dl': 'Envelope DL', 'om_italian': 'Envelope Italy', 'om_invite': 'Envelope Invite', 'jpn_hagaki': 'Japanese Postcard',
         'jpn_oufuku': 'Japanese Double Postcard', 'jpn_chou3': 'Japanese Envelope Chou #3', 'jpn_chou4': 'Japanese Envelope Chou #4',
         'jpn_kaku2': 'Japanese Envelope Kaku #2', 'jpn_kaku3': 'Japanese Envelope Kaku #3'}
FORMS.update(('iso_c%d' % n, 'Envelope C%d' % n) for n in range(3, 7))
FORMS.update(('iso_a%d' % n, 'A%d' % n) for n in range(11))
FORMS.update(('iso_b%d' % n, 'B%d (ISO)' % n) for n in range(11))


def form_name(pwg):
    m = re.match(r'^([a-z]+_[a-z0-9-]+)_([\d.]+)x([\d.]+)(in|mm)$', pwg)
    if not m:
        return pwg
    if m.group(1) in FORMS:
        return FORMS[m.group(1)]
    cls, _, name = m.group(1).partition('_')
    if cls == 'custom':
        x, y = float(m.group(2)), float(m.group(3))
        k = 25.4 if m.group(4) == 'mm' else 1
        return 'Custom %g x %g in' % (round(x / k, 2), round(y / k, 2))
    return '%s %sx%s %s' % (name.replace('-', ' ').title(), m.group(2), m.group(3), m.group(4))


def forms(queues):
    """{name: (width, height, left, right, top, bottom)} in 1/100 mm; margins are the smallest a printer has for that size"""
    res = {}
    for q in queues:
        try:
            a = cupsipp.printer(q, ('media-supported', 'media-col-database'))
        except (cupsipp.IppError, cupsipp.Unreachable):
            continue
        dims = {}
        for c in a.get('media-col-database', []):
            s = (c.get('media-size') or [{}])[0]
            x, y = (s.get('x-dimension') or [0])[0], (s.get('y-dimension') or [0])[0]
            if isinstance(x, int) and isinstance(y, int):         # a range is the limits of custom sizes
                m = tuple((c.get('media-%s-margin' % k) or [0])[0] for k in ('left', 'right', 'top', 'bottom'))
                old = dims.get((x, y))
                dims[(x, y)] = m if old is None else tuple(map(min, m, old))
        for n in a.get('media-supported', []):
            m = re.match(r'^[a-z]+_[^_]+_([\d.]+)x([\d.]+)(in|mm)$', n or '')
            if not m or n.startswith(('custom_min', 'custom_max')):
                continue
            k = 2540 if m.group(3) == 'in' else 100
            x, y = round(float(m.group(1)) * k), round(float(m.group(2)) * k)
            hit = next((d for d in dims if abs(d[0] - x) <= 35 and abs(d[1] - y) <= 35), None)
            mg, name = dims[hit] if hit else (0, 0, 0, 0), form_name(n)
            res[name] = (x, y) + (mg if name not in res else tuple(map(min, mg, res[name][2:])))
    return res


def setting(text, name, default):
    """the value of a directive outside of all <sections>"""
    text = re.sub(r'(?ms)^\s*<(\w+).*?^\s*</\1>', '', text)
    m = re.findall(r'(?mi)^\s*%s\s+(\S.*?)\s*$' % re.escape(name), text)
    return m[-1] if m else default


def content(path):
    try:
        with open(path, errors='replace') as f:
            return f.read()
    except OSError:
        return None


def log_level():
    """index in LEVELS; None when this user may not know it (once CUPS has saved its settings only administrators may)"""
    text = content(CUPSD)
    if text is None:
        text = cupsipp.config()
    if text is None:
        return None
    v = setting(text, 'LogLevel', 'warn').lower()
    return LEVELS.index(v) if v in LEVELS else LEVELS.index('warn')


def spool_folder():
    """CUPS's folder for waiting documents. Its standard place carries the name Windows has for it."""
    d = setting(content(FILES) or '', 'RequestRoot', '/var/spool/cups').rstrip('/')
    return 'C:\\WINNT\\System32\\spool\\PRINTERS' if d == '/var/spool/cups' else 'C:' + d.replace('/', '\\')


class Driver:
    def __init__(self, model, queue):
        self.name, self.queues = model, [queue]


def columns(tv, cols):
    """turn a template's list into a report with these columns; the model is (str * n, object)"""
    st = Gtk.ListStore(*([str] * len(cols) + [object]))
    for c in tv.get_columns():
        tv.remove_column(c)
    tv.set_model(st)
    tv.set_headers_visible(True)
    for k, (t, w) in enumerate(cols):
        r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, ypad=0)
        c = Gtk.TreeViewColumn(t, r, text=k)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c.set_fixed_width(w)
        c.set_resizable(True)
        c.set_sort_column_id(k)
        tv.append_column(c)
    return st


def picked(tv):
    m, it = tv.get_selection().get_selected()
    return m[it][-1] if it else None


def rule(_c=None):
    e = Etched('horz')
    e._fixed_h = 2
    return e


class PrintServerProperties(QSheet):
    def __init__(self, tab=None):
        super().__init__(T(14964, 'Print Server Properties'), 'paneless-printer')
        self.alive = True
        self.connect('destroy', lambda *_: setattr(self, 'alive', False))
        self.queues = cupsinfo.printers()
        for f in (self.forms, self.ports, self.drivers, self.advanced):
            f()
        self.open(tab)
        for p, ids in ((self.f, (4622, 4603, 4617, 4616)), (self.p, (3105,)), (self.a, (1008, 1011, 1013, 4320))):
            for i in ids:
                p.sensitive(i, False)
        threading.Thread(target=self.load, daemon=True).start()

    def dlg_page(self, dlg, title, **k):
        p = DlgPage('printui', dlg, **k)
        add_page(self, p, title)
        p.text(1166, SERVER)
        return p

    def load(self):
        """the slow questions, after the window is there; never opens the password box"""
        users = pa.port_users()
        GLib.idle_add(self.fill_ports, pa.all_ports([], users), users)
        fs = forms([p.queue for p in self.queues])
        GLib.idle_add(self.fill_forms, fs)
        found = pa.devices(4, ask=False)[0]
        if found:
            GLib.idle_add(self.fill_ports, pa.all_ports([f for f in found if f.cls != 'network'], users), users)

    # ---- Forms
    def forms(self):
        p = self.f = self.dlg_page('516', 'Forms')
        e = p.outer[4603]                                    # the name sits in the frame's caption: draw it after the frame
        p.remove(e); p.put(e, *e._w2k_rect[:2])
        p.w[4602].get_selection().connect('changed', self.form)
        import locale
        p.check(4621 if (locale.getlocale(locale.LC_TIME)[0] or 'en_US').endswith('_US') else 4620, True)
        p.w[4620].connect('toggled', self.form)
        for i in (4605, 4607, 4609, 4611, 4613, 4615):       # shown, not changed: the driver says what a printer takes
            p.w[i].set_editable(False)
            p.sensitive(i, False)

    def fill_forms(self, fs):
        if not self.alive:
            return False
        st = self.f.w[4602].get_model()
        for n in sorted(fs, key=str.casefold):
            st.append([None, n, fs[n]])
        if fs:
            self.f.w[4602].set_cursor(Gtk.TreePath(0))
        elif not self.queues:                                # Windows says the same when no printer is there
            self.f.text(4623, T(14971, 'At least one printer must be defined to use forms.'))
        return False

    def form(self, *_):
        p, m = self.f, self.f.w[4602].get_selection().get_selected()
        if not m[1]:
            return
        name, d = m[0][m[1]][1], m[0][m[1]][2]
        p.text(4603, name)
        metric = p.check(4620)
        w, h, l, r, t, b = [('%.2fcm' % (v / 1000.0) if metric else '%.2fin' % (v / 2540.0)) for v in d]
        for i, v in ((4605, w), (4607, h), (4609, l), (4611, r), (4613, t), (4615, b)):
            p.text(i, v)

    # ---- Ports
    def ports(self):
        p = self.p = self.dlg_page('518', 'Ports', custom={3572: rule})
        tv = p.w[3100]
        self.pst = columns(tv, ((T(14944, 'Port'), 100), (T(14945, 'Description'), 120), (T(14946, 'Printer'), 128)))
        self.users = {}
        p.click(3103, self.configure)
        tv.connect('row-activated', lambda *_: self.p.w[3103].get_sensitive() and self.configure())
        tv.get_selection().connect('changed', self.port_buttons)
        self.port_buttons()

    def port_buttons(self, *_):
        x = picked(self.p.w[3100])
        self.p.sensitive(3103, x is not None and x.uri.split(':')[0] in ('socket', 'lpd') and bool(self.users.get(x.uri)))

    def fill_ports(self, ports, users):
        if not self.alive:
            return False
        cur, self.users = picked(self.p.w[3100]), users
        self.pst.clear()
        for x in ports:
            it = self.pst.append([x.name, x.desc or x.info, ', '.join(q.replace('_', ' ') for q in users.get(x.uri, [])), x])
            if cur is not None and x.uri == cur.uri:
                self.p.w[3100].set_cursor(self.pst.get_path(it))
        self.port_buttons()
        return False

    def configure(self):
        x = picked(self.p.w[3100])
        d = TcpConfig(self, x)
        if not d.ask():
            return
        uri = d.uri
        d.destroy()
        if uri == x.uri:
            return
        for q in self.users[x.uri]:                          # every printer on this port follows it, as in Windows
            err = wait(self, lambda: pa.set_printer(q, ['-v', uri]))
            if err:
                message(self, 'Error occurred while configuring port. %s' % err, Gtk.MessageType.ERROR)
                break
        users = pa.port_users()
        self.fill_ports(pa.all_ports([r[-1] for r in self.pst if r[-1].uri != x.uri and r[-1].cls], users), users)

    # ---- Drivers
    def drivers(self):
        p = self.d = self.dlg_page('519', 'Drivers')
        dr = {}
        for q in self.queues:
            m = q.model or 'Local Raw Printer'
            if m in dr:
                dr[m].queues.append(q.queue)
            else:
                dr[m] = Driver(m, q.queue)
        tv = p.w[1092]
        st = columns(tv, ((T(14980, 'Name'), 190), (T(14981, 'Environment'), 72), (T(14982, 'Version'), 88)))
        for m in sorted(dr, key=str.casefold):
            st.append([m, T(16040, 'Intel'), T(16056, 'Windows 2000'), dr[m]])
        p.click(1091, self.driver)
        tv.connect('row-activated', lambda *_: self.driver())
        sel = lambda *_: p.sensitive(1091, picked(tv) is not None)
        tv.get_selection().connect('changed', sel)
        sel()

    def driver(self):
        x = picked(self.d.w[1092])
        if x is not None:
            DriverProperties(self, x)

    # ---- Advanced
    def advanced(self):
        p = self.a = self.dlg_page('517', 'Advanced', custom={4315: rule})
        p.text(1008, spool_folder())
        p.w[1008].set_editable(False)
        self.level = self.was = log_level()
        self.boxes = ((1015, 'error'), (1016, 'warn'), (1017, 'info'))
        for i, n in self.boxes:
            if self.level is None:
                p.w[i].set_inconsistent(True)
                p.sensitive(i, False)
                continue
            p.check(i, self.level >= LEVELS.index(n))
            p.w[i].connect('toggled', self.logs, n)

    def logs(self, w, name):
        """CUPS has one level that includes the graver ones, so the boxes follow each other"""
        if self.loading:
            return
        order = ['crit', 'error', 'warn', 'info']
        new = name if w.get_active() else order[order.index(name) - 1]
        self.level = LEVELS.index(new)
        self.loading = True
        for i, n in self.boxes:
            self.a.check(i, self.level >= LEVELS.index(n))
        self.loading = False
        self.changed()

    def save(self):
        if self.level == self.was:
            return ''
        err = wait(self, lambda: pa.change(['cupsctl', 'LogLevel=' + LEVELS[self.level]]))
        if err:
            message(self, '%s %s' % (T(15152, 'Unable to save server settings.'), err), Gtk.MessageType.ERROR)
            return err
        self.was = self.level
        return ''

    def on_apply(self):
        if self.save():
            return False
        self.apply.set_sensitive(False)
        return True


class DriverProperties(Gtk.Dialog):
    """dialog 501: what the driver's own description says, and the programs it uses"""

    def __init__(self, parent, x):
        super().__init__(title=T(15252, 'Driver Properties'), transient_for=parent, modal=True)
        from gi.repository import Gdk
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        p = DlgPage('printui', '501')
        a = self.get_content_area(); a.set_border_width(0); a.set_spacing(0); a.pack_start(p, False, False, 0)
        self.get_action_area().hide(); self.get_action_area().set_no_show_all(True)
        ppd = cupsipp.ppd(x.queues[0])
        val = lambda k: (re.findall(r'(?m)^\*%s:\s*"([^"]*)"' % k, ppd) or [''])[0]
        files = [(T(15306, 'Dependent File'), f) for f in dict.fromkeys(
            re.findall(r'(?m)^\*cupsFilter2?:\s*"[^"]*?(\S+)"', ppd)) if f != '-']
        if ppd:
            files.insert(0, (T(15304, 'Data File'), val('PCFileName') or x.queues[0] + '.ppd'))
        none = T(14346, 'Not Available')
        for i, v in ((1054, x.name), (1127, T(16056, 'Windows 2000')), (1128, T(16040, 'Intel')), (1136, none),
                     (1137, 'RAW' if not ppd else 'PDF'), (1129, files[0][1] if files else none)):
            p.text(i, v)
            p.w[i].get_style_context().add_class('paneless-cpl2-readonly')
        st = columns(p.w[1133], ((T(15300, 'Description'), 110), (T(15301, 'File'), 224)))
        for d, f in files:
            st.append([d, f, None])
        p.on(1, 'clicked', lambda *_: self.destroy())
        self.connect('response', lambda *_: self.destroy())
        self.show_all()
        p.w[1].grab_focus()
