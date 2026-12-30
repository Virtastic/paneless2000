"""Internet Connection Sharing Settings (rasdlg.dll 556-559): applications of the local network that need calls from outside, and services of a
computer of the local network that the Internet may reach. paneless-ics-helper checks, keeps and applies the lists; it asks for the password when
OK is clicked and something was changed. For a wireless local network a third page has its name and key."""
import json
import re

from cplbase import DRY, Gdk, GLib, Gtk, Sheet, log, message
from gi.repository import Gio
import w2kdlg
from w2kdlg import DlgPage, add_page

W, HELPER, LIST = 'rasdlg', '/usr/local/libexec/paneless-ics-helper', '/etc/paneless/ics.json'
TITLE = 'Internet Connection Sharing Settings'
# sharedaccess.ini of Windows 2000: nothing is ticked, the computer that has the service is not known
SERVICES = [('FTP Server', 21), ('Internet Mail Access Protocol Version 3 (IMAP3)', 220), ('Internet Mail Access Protocol Version 4 (IMAP4)', 143),
            ('Internet Mail Server (SMTP)', 25), ('Post-Office Protocol Version 3 (POP3)', 110), ('Telnet Server', 23)]
BADPORT = 'Please type a port number between 1 and 65535.'
TWICE = 'The port number is already used by another entry.\nPlease enter a unique port number.'
NORESPONSE = 'Please enter one or more ports for incoming responses.'
NOHOST = 'Please type the IP address of the server computer on the private network.'


def load():
    try:
        with open(LIST) as f:
            d = json.load(f)
        return {k: list(d[k]) for k in ('services', 'applications')}
    except (OSError, ValueError, KeyError, TypeError):
        return {'services': [{'on': False, 'name': n, 'port': p, 'proto': 'tcp', 'host': ''} for n, p in SERVICES], 'applications': []}


def ports(text):
    """'1024-1209, 1300-1310, 1450' -> [[1024, 1209], ...]; None: not understood"""
    out = []
    for part in filter(None, (x.strip() for x in text.replace(';', ',').split(','))):
        m = re.fullmatch(r'(\d{1,5})(?:\s*-\s*(\d{1,5}))?', part)
        if not m:
            return None
        a, b = int(m[1]), int(m[2] or m[1])
        if not 1 <= a <= b <= 65535:
            return None
        out.append([a, b])
    return out


def words(v):
    return ', '.join('%d-%d' % (a, b) if a != b else str(a) for a, b in v)


def host_ok(h):
    if re.fullmatch(r'[0-9.]+', h):
        m = re.fullmatch(r'192\.168\.0\.(\d{1,3})', h)
        return bool(m) and 2 <= int(m[1]) <= 254                     # .1 is this computer
    return bool(re.fullmatch(r'[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?', h))


def edit(parent, kind, rows, old=None):
    """the small window behind Add and Edit -> an entry, or None"""
    app = kind == 'applications'
    d = w2kdlg.dialog(parent, W, '556' if app else '557')
    p = d.page
    name, num, tcp, udp = (1565, 1566, 1548, 1567) if app else (1552, 1553, 1554, 1555)
    p.check(udp if old and old['proto'] == 'udp' else tcp, True)
    p.w[num].set_max_length(5)
    p.w[name].set_max_length(64)
    if old:
        p.text(name, old['name'])
        p.text(num, str(old['port']))
        if app:
            p.text(1569, words(old['tcp']))
            p.text(1551, words(old['udp']))
        else:
            p.text(1556, old['host'])
    for c in p.ctrls:
        if isinstance(p.w.get(c.id), Gtk.Entry):
            p.w[c.id].set_activates_default(True)
    given = not app and old is not None and old['name'] in [n for n, _p in SERVICES]
    if given:                                                        # a service of Windows: only the computer can be given
        for i in (name, num, tcp, udp):
            p.sensitive(i, False)
    d.show_all()
    p.w[1556 if given else name].grab_focus()
    got = None
    while d.run() == Gtk.ResponseType.OK:
        e = {'on': old['on'] if old else True, 'name': re.sub(r'[\x00-\x1f"\\]', ' ', p.text(name)).strip(), 'proto': 'udp' if p.check(udp) else 'tcp'}
        t = p.text(num).strip()
        bad = None
        if not e['name']:
            bad = 'Please type a name for the entry.', name
        elif not t.isdigit() or not 1 <= int(t) <= 65535:
            bad = BADPORT, num
        elif any(r is not old and (r['port'], r['proto']) == (int(t), e['proto']) for r in rows):
            bad = TWICE, num
        elif app:
            e['tcp'], e['udp'] = ports(p.text(1569)), ports(p.text(1551))
            if e['tcp'] is None or e['udp'] is None:
                bad = BADPORT, 1569 if e['tcp'] is None else 1551
            elif not e['tcp'] and not e['udp']:
                bad = NORESPONSE, 1569
        else:
            e['host'] = p.text(1556).strip()
            if not host_ok(e['host']):
                bad = NOHOST, 1556
        if bad:
            message(d, bad[0], Gtk.MessageType.WARNING, TITLE)
            p.w[bad[1]].grab_focus()
            continue
        e['port'] = int(t)
        got = e
        break
    d.destroy()
    return got


class List:
    """one of the two pages"""

    def __init__(self, sheet, kind, dlg_id, view, add, change, drop, rows):
        self.sheet, self.kind, self.rows = sheet, kind, rows
        p = self.page = DlgPage(W, dlg_id)
        add_page(sheet, p)
        self.ids = change, drop
        tv = self.tv = p.w[view]
        self.store = Gtk.ListStore(bool, str)
        for c in tv.get_columns():
            tv.remove_column(c)
        tv.set_model(self.store)
        tv.set_headers_visible(False)
        tick, text = Gtk.CellRendererToggle(), Gtk.CellRendererText()
        tick.connect('toggled', lambda _r, path: self.tick(int(path)))
        col = Gtk.TreeViewColumn()
        col.pack_start(tick, False); col.add_attribute(tick, 'active', 0)
        col.pack_start(text, True); col.add_attribute(text, 'text', 1)
        tv.append_column(col)
        tv.get_selection().connect('changed', self.look)
        tv.connect('row-activated', lambda *_: self.change())
        tv.connect('key-press-event', self.key)
        p.click(add, self.add)
        p.click(change, self.change)
        p.click(drop, self.drop)
        self.fill(0)

    def fill(self, at):
        self.store.clear()
        for r in self.rows:
            self.store.append([r['on'], r['name']])
        if self.rows:
            self.tv.set_cursor(min(at, len(self.rows) - 1))
        self.look()

    def at(self):
        m, it = self.tv.get_selection().get_selected()
        return m.get_path(it)[0] if it else -1

    def look(self, *_):
        i = self.at()
        self.page.sensitive(self.ids[0], i >= 0)
        self.page.sensitive(self.ids[1], i >= 0 and not (self.kind == 'services' and self.rows[i]['name'] in [n for n, _p in SERVICES]))

    def tick(self, i):
        r = self.rows[i]
        self.tv.set_cursor(i)
        if not r['on'] and self.kind == 'services' and not r['host']:      # first the computer that has the service
            e = edit(self.sheet, self.kind, self.rows, r)
            if not e:
                return
            r.update(e)
        r['on'] = not r['on']
        self.store[i][0] = r['on']
        self.sheet.changed()

    def key(self, _w, ev):
        i = self.at()
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):          # OK, as in every Windows dialog; a double click is Edit
            self.sheet.on_ok()
            return True
        if i >= 0 and ev.keyval == Gdk.KEY_space:
            self.tick(i)
            return True
        if i >= 0 and ev.keyval == Gdk.KEY_Delete and self.page.w[self.ids[1]].get_sensitive():
            self.drop()
            return True
        return False

    def add(self):
        e = edit(self.sheet, self.kind, self.rows)
        if e:
            self.rows.append(e)
            self.fill(len(self.rows) - 1)
            self.sheet.changed()

    def change(self):
        i = self.at()
        e = edit(self.sheet, self.kind, self.rows, self.rows[i]) if i >= 0 else None
        if e:
            self.rows[i] = e
            self.fill(i)
            self.sheet.changed()

    def drop(self):
        i = self.at()
        if i >= 0:
            self.rows.pop(i)
            self.fill(i)
            self.sheet.changed()


class Settings(Sheet):
    """ssid: a function that gives the name of this computer's wireless network, or None; ask: asks for name and key"""

    def __init__(self, parent, ssid=None, ask=None):
        super().__init__(TITLE, 'network-workgroup', width=w2kdlg.mx(227) + 16, parent=parent, main=False)
        self.set_modal(True)
        self.d = load()
        self.was = json.dumps(self.d)
        List(self, 'applications', '558', 1558, 1538, 1559, 1568, self.d['applications'])
        List(self, 'services', '559', 1560, 1561, 1563, 1562, self.d['services'])
        if ssid:
            p = DlgPage(W, 'icsair')
            add_page(self, p)
            p.text(101, ssid())
            p.click(102, lambda: ask() and p.text(101, ssid()))
        w2kdlg.fit_sheet(self)
        self.apply.set_no_show_all(True)                             # OK and Cancel only
        self.show_all()

    def on_ok(self):
        if self.save():
            self.destroy()

    def save(self):
        """False: the window stays open"""
        text = json.dumps(self.d)
        if text == self.was:
            return True
        if DRY:
            log('would run', HELPER, text)
            return True
        loop, got = GLib.MainLoop(), []

        def done(q, r):
            try:
                _ok, _out, err = q.communicate_utf8_finish(r)
            except GLib.Error as e:
                err = e.message
            got.append((q.get_exit_status() if q.get_if_exited() else 1, err))
            loop.quit()
        try:
            q = Gio.Subprocess.new(['pkexec', HELPER], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE)
            q.communicate_utf8_async(text, None, done)
        except GLib.Error as e:
            message(self, e.message, Gtk.MessageType.ERROR, TITLE)
            return False
        self.get_child().set_sensitive(False)
        loop.run()
        self.get_child().set_sensitive(True)
        rc, err = got[0]
        if rc and rc not in (126, 127):                              # those two: the question was closed
            message(self, err.strip() or 'The settings could not be put into effect.', Gtk.MessageType.ERROR, TITLE)
        return rc == 0
