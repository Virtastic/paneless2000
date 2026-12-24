"""Event Viewer snap-in (eventvwr.msc) backed by the systemd journal.

Logs:  System      = kernel + system services (uid < 1000)
       Security    = authentication / authorization (auth & authpriv facilities, sudo, su,
                     sshd, polkit, login, PAM users) -> Success Audit / Failure Audit
       Application = the user's own programs and user units (everything else)
Type:  priority 0-3 Error, 4 Warning, 5-7 Information.  Source = SYSLOG_IDENTIFIER as Windows 2000 names it (svcnames.py).
Event: a stable number (MESSAGE_ID, else a hash of source + message with digits removed).
Read with `journalctl -o json --reverse`.  A user sees the whole system journal only as a
member of the adm or systemd-journal group (the first Ubuntu user is in adm).
"""
import json
import os
import pwd
import re
import subprocess
import time
import zlib

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, Gtk  # noqa: E402

import mmc  # noqa: E402
import privileged  # noqa: E402
import procnames  # noqa: E402
import svcnames  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

MAX_EVENTS = int(os.environ.get('MENT2K_EVENTVWR_MAX', '1500'))
SEC_COMMS = {'sudo', 'su', 'sshd', 'sshd-session', 'polkitd', 'pkexec', 'login', 'lightdm',
             'gdm-password', 'passwd', 'chpasswd', 'useradd', 'userdel', 'usermod', 'groupadd',
             'groupdel', 'gpasswd', 'chage', 'chfn', 'chsh', 'unix_chkpwd', 'systemd-logind',
             'newgrp', 'runuser', 'doas', 'xfce4-screensaver', 'light-locker', 'cron', 'CRON'}
CATEGORIES = {
    'sshd': 'Logon/Logoff', 'sshd-session': 'Logon/Logoff', 'login': 'Logon/Logoff',
    'lightdm': 'Logon/Logoff', 'gdm-password': 'Logon/Logoff', 'systemd-logind': 'Logon/Logoff',
    'xfce4-screensaver': 'Logon/Logoff', 'light-locker': 'Logon/Logoff',
    'sudo': 'Privilege Use', 'su': 'Privilege Use', 'pkexec': 'Privilege Use',
    'polkitd': 'Privilege Use', 'runuser': 'Privilege Use', 'doas': 'Privilege Use',
    'passwd': 'Account Management', 'chpasswd': 'Account Management',
    'useradd': 'Account Management', 'userdel': 'Account Management',
    'usermod': 'Account Management', 'groupadd': 'Account Management',
    'groupdel': 'Account Management', 'gpasswd': 'Account Management',
    'chage': 'Account Management', 'chfn': 'Account Management', 'chsh': 'Account Management',
    'CRON': 'Detailed Tracking', 'cron': 'Detailed Tracking',
}
LOGS = {
    'app': ('Application Log', 'Application', 'Application Error Records'),
    'sec': ('Security Log', 'Security', 'Security Audit Records'),
    'sys': ('System Log', 'System', 'System Error Records'),
}
FAIL_RE = re.compile(r'fail|denied|invalid|incorrect|not authorized|error|refused|'
                     r'authentication failure|bad password', re.I)
HELP = ('Event Viewer\n\nShows the Application, Security and System logs of this computer. '
        'Administrators see every event; other users see only their own.')


def _text(v):
    if isinstance(v, list):
        try:
            return bytes(v).decode('utf-8', 'replace')
        except (TypeError, ValueError):
            return ''
    return v if isinstance(v, str) else ('' if v is None else str(v))


def classify(e):
    comm = _text(e.get('_COMM'))
    ident = _text(e.get('SYSLOG_IDENTIFIER'))
    fac = _text(e.get('SYSLOG_FACILITY'))
    if fac in ('4', '10') or comm in SEC_COMMS or ident in SEC_COMMS:
        return 'sec'
    if e.get('_TRANSPORT') == 'kernel':
        return 'sys'
    uid = _text(e.get('_UID'))
    if e.get('_SYSTEMD_USER_UNIT') or (uid.isdigit() and int(uid) >= 1000):
        return 'app'
    return 'sys'


class Event:
    __slots__ = ('type', 'icon', 't', 'date', 'time', 'source', 'category', 'event', 'user',
                 'computer', 'message', 'raw', 'ts')


_users = {}


def _user(uid):
    if not uid or not uid.isdigit():
        return 'N/A'
    u = int(uid)
    if u == 0:
        return 'SYSTEM'
    if u not in _users:
        try:
            _users[u] = pwd.getpwuid(u).pw_name
        except KeyError:
            _users[u] = uid
    return _users[u]


def to_event(e, log):
    ev = Event()
    ev.raw = e
    msg = _text(e.get('MESSAGE'))
    ev.message = msg
    try:
        pri = int(_text(e.get('PRIORITY')) or 6)
    except ValueError:
        pri = 6
    ident = _text(e.get('SYSLOG_IDENTIFIER')) or _text(e.get('_COMM')) or \
        ('kernel' if e.get('_TRANSPORT') == 'kernel' else 'journal')
    if log == 'sec':
        fail = pri <= 4 or bool(FAIL_RE.search(msg))
        ev.type, ev.icon = ('Failure Audit', 'ev-failure') if fail else \
            ('Success Audit', 'ev-success')
        ev.category = CATEGORIES.get(ident, CATEGORIES.get(_text(e.get('_COMM')),
                                                           'System Event'))
    else:
        ev.type, ev.icon = (('Error', 'ev-error') if pri <= 3 else
                            ('Warning', 'ev-warning') if pri == 4 else
                            ('Information', 'ev-info'))
        ev.category = 'None'
    ts = int(_text(e.get('__REALTIME_TIMESTAMP')) or 0) / 1e6
    ev.ts = ts
    lt = time.localtime(ts)
    ev.date = w2kui.win_date(lt)
    ev.time = w2kui.win_time(lt)
    ev.source = svcnames.source(ident, _text(e.get('_SYSTEMD_UNIT')))
    mid = _text(e.get('MESSAGE_ID'))
    number, ev.message = svcnames.event(mid, _text(e.get('UNIT')) or _text(e.get('USER_UNIT')), msg)
    key = mid or (ident + ':' + re.sub(r'0x[0-9a-f]+|\d+', '#', msg)[:80])
    ev.event = str(number or zlib.crc32(key.encode('utf-8', 'replace')) % 9999 + 1)
    ev.user = _user(_text(e.get('_UID'))) if e.get('_TRANSPORT') != 'kernel' else 'N/A'
    ev.computer = (_text(e.get('_HOSTNAME')) or w2kui.computer_name()).split('.')[0].upper()
    return ev


def _journal(args, n):
    cmd = ['journalctl', '-o', 'json', '--reverse', '--no-pager', '-n', str(n)] + args
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                             errors='replace').stdout
    except (OSError, subprocess.SubprocessError):
        return []
    res = []
    for line in out.splitlines():
        try:
            res.append(json.loads(line))
        except ValueError:
            pass
    return res


def read_log(log, n=MAX_EVENTS):
    if log == 'sec':
        args = ['SYSLOG_FACILITY=4', 'SYSLOG_FACILITY=10']
        for c in sorted(SEC_COMMS):
            args += ['+', '_COMM=%s' % c]
        raw = _journal(args, n)
    elif log == 'sys':
        raw = _journal(['--system'], n * 2)
    else:
        raw = _journal(['_UID=%d' % os.getuid(), '+', '--user'], n * 2) if False else \
            _journal(['_UID=%d' % os.getuid()], n * 2)
    evs = [to_event(e, log) for e in raw if classify(e) == log]
    return evs[:n]


def log_size(log):
    """Disk usage of the journal files behind a log (system vs. user journal files)."""
    total = 0
    for d in ('/var/log/journal', '/run/log/journal'):
        for root, _dirs, files in os.walk(d):
            for f in files:
                user = f.startswith('user-')
                if (log == 'app') == user:
                    try:
                        total += os.stat(os.path.join(root, f)).st_size
                    except OSError:
                        pass
    return total


class LogsRootView(mmc.ChildrenView):
    def __init__(self, win, node):
        super().__init__(win, node, [('Name', 120), ('Type', 50), ('Description', 170),
                                     ('Size', 70)])

    def row_values(self, c):
        name, short, desc = LOGS[c.log]
        return [c.title, 'Log', desc, w2kui.fmt_size(log_size(c.log))]


class LogView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Type', 92), ('Date', 70), ('Time', 72), ('Source', 100),
                                     ('Category', 82), ('Event', 44), ('User', 70),
                                     ('Computer', 110)])
        self.log = node.log
        self.events = []
        self.newest_first = True
        self.filter = None
        self.refresh()

    def refresh(self):
        w = self.win.get_window()
        if w:
            w.set_cursor(Gdk.Cursor.new_from_name(self.win.get_display(), 'wait'))
        w2kui.bg(read_log, self._loaded, self.log)

    def _loaded(self, evs):
        w = self.win.get_window()
        if w:
            w.set_cursor(None)
        if isinstance(evs, Exception):
            evs = []
        self.events = evs
        self.populate()

    def populate(self):
        evs = self.events if self.newest_first else list(reversed(self.events))
        if self.filter:
            evs = [e for e in evs if self.filter(e)]
        rows = []
        for e in evs:
            rows.append((e.icon, [e.type, e.date, e.time, e.source, e.category, e.event,
                                  e.user, e.computer], e))
        self.set_rows(rows)
        self.win.update_ui()

    def set_rows(self, rows):
        # keep the journal order (newest first) unless the user clicks a column header
        self.tv.set_model(None)
        self.store.set_sort_column_id(-2, Gtk.SortType.ASCENDING)
        self.store.clear()
        for r in rows:
            e = r[2]
            self.add(r[0], r[1], e, {2: e.ts, 3: e.ts})
        self.tv.set_model(self.store)


    def description(self):
        n = len(self.store) if self.store is not None else 0
        return '%s   %s event(s)' % (self.node.title if self.node.title.endswith('Log') else
                                     LOGS[self.log][0], w2kui.fmt_int(n))

    def has_properties(self):
        return True

    def can_properties(self):
        return self.selected() is not None

    def properties(self):
        if self.selected() is not None:
            EventProperties(self.win, self)

    def actions(self):
        return [('_Open Log File...', None, False),
                ('Sa_ve Log File As...', self.do_save, True),
                ('Ne_w Log View', None, False),
                ('Clear all Even_ts', self.clear_all, True)]

    def view_menu(self):
        return [('_All Records', self._all, True, 'radio-on' if not self.filter else 'radio'),
                ('_Filter...', self.do_filter, True, 'radio-on' if self.filter else 'radio'),
                mmc.SEP,
                ('_Newest First', lambda: self._order(True), True,
                 'radio-on' if self.newest_first else 'radio'),
                ('Ol_dest First', lambda: self._order(False), True,
                 'radio' if self.newest_first else 'radio-on'),
                mmc.SEP,
                ('F_ind...', self.do_find, True)]

    def _order(self, newest):
        if newest != self.newest_first:
            self.newest_first = newest
            self.populate()

    def _all(self):
        self.filter = None
        self.populate()

    def do_save(self):
        self.win.do_export()

    def clear_all(self):
        name = LOGS[self.log][0]
        r = w2kui.msgbox(self.win, 'Do you want to save "%s" before clearing it?\n\nThe Application, Security and System logs are '
                         'kept in one file: all three are cleared.' % name,
                         'Event Viewer', 'question', ('_Yes', '_No', 'Cancel'), 0)
        if r not in (0, 1) or r == 0 and not self.win.do_export():
            return                               # not saved: nothing is cleared
        ok, err = privileged.run('journal-clear')
        if not ok and err:
            w2kui.msgbox(self.win, err, 'Event Viewer', 'error')
        self.refresh()

    def do_filter(self):
        FilterDialog(self.win, self)

    def do_find(self):
        FindDialog(self.win, self)


class FilterDialog(w2kui.PropertySheet):
    def __init__(self, win, view):
        super().__init__(win, '%s Properties' % LOGS[view.log][0], width=380)
        self.view = view
        p = self.page('Filter')
        types = Gtk.Grid()
        types.set_column_spacing(30)
        self.checks = {}
        names = ['Information', 'Warning', 'Error', 'Success audit', 'Failure audit']
        for i, n in enumerate(names):
            c = Gtk.CheckButton.new_with_mnemonic(n)
            c.set_active(True)
            self.checks[n] = c
            types.attach(c, i // 3, i % 3, 1, 1)
        p.pack_start(w2kui.groupbox('Event types', types), False, False, 0)
        srcs = sorted({e.source for e in view.events}, key=str.lower)
        self.src = w2kui.combo()
        self.src.append_text('(All)')
        for s in srcs:
            self.src.append_text(s)
        self.src.set_active(0)
        self.cat = w2kui.combo()
        self.cat.append_text('(All)')
        for c in sorted({e.category for e in view.events}):
            self.cat.append_text(c)
        self.cat.set_active(0)
        self.eid = Gtk.Entry()
        self.user = Gtk.Entry()
        self.comp = Gtk.Entry()
        p.pack_start(w2kui.grid_rows([('E_vent source:', self.src), ('Cate_gory:', self.cat),
                                      ('Event I_D:', self.eid), ('Us_er:', self.user),
                                      ('Co_mputer:', self.comp)], col0=90), False, False, 6)
        self.on_apply = self._apply
        for w in list(self.checks.values()):
            w.connect('toggled', self.changed)
        for w in (self.src, self.cat):
            w.connect('changed', self.changed)
        for w in (self.eid, self.user, self.comp):
            w.connect('changed', self.changed)
        b = w2kui.button('_Restore Defaults', self._defaults, width=100)
        b.set_halign(Gtk.Align.END)
        p.pack_start(b, False, False, 0)
        self.show_all()

    def _defaults(self):
        for c in self.checks.values():
            c.set_active(True)
        self.src.set_active(0)
        self.cat.set_active(0)
        for e in (self.eid, self.user, self.comp):
            e.set_text('')

    def _apply(self):
        want = {n for n, c in self.checks.items() if c.get_active()}
        tmap = {'Information': 'Information', 'Warning': 'Warning', 'Error': 'Error',
                'Success Audit': 'Success audit', 'Failure Audit': 'Failure audit'}
        src = self.src.get_active_text()
        cat = self.cat.get_active_text()
        eid = self.eid.get_text().strip()
        user = self.user.get_text().strip().lower()
        comp = self.comp.get_text().strip().lower()

        def f(e):
            return (tmap.get(e.type) in want and (src in ('(All)', '') or e.source == src) and
                    (cat in ('(All)', '') or e.category == cat) and
                    (not eid or e.event == eid) and (not user or e.user.lower() == user) and
                    (not comp or e.computer.lower() == comp))
        default = len(want) == 5 and src == '(All)' and cat == '(All)' and not (eid or user or comp)
        self.view.filter = None if default else f
        self.view.populate()
        return True


class FindDialog(Gtk.Dialog):
    """Layout of the Win2K "Find in local <log>" dialog."""

    TYPES = (('_Information', 'Information'), ('_Warning', 'Warning'), ('_Error', 'Error'),
             ('_Success audit', 'Success Audit'), ('F_ailure audit', 'Failure Audit'))

    def __init__(self, win, view):
        super().__init__(title='Find in local %s' % LOGS[view.log][0], transient_for=win)
        self.view = view
        self.set_resizable(False)
        box = self.get_content_area()
        for m in ('set_margin_start', 'set_margin_end', 'set_margin_top', 'set_margin_bottom'):
            getattr(box, m)(10)
        box.set_spacing(8)
        types = Gtk.Grid()
        types.set_column_spacing(60)
        types.set_row_spacing(2)
        self.checks = {}
        for i, (lab, key) in enumerate(self.TYPES):
            c = Gtk.CheckButton.new_with_mnemonic(lab)
            c.set_active(True)
            self.checks[key] = c
            types.attach(c, i // 3, i % 3, 1, 1)
        box.pack_start(w2kui.groupbox('Event types', types), False, False, 0)
        self.src = w2kui.combo()
        self.cat = w2kui.combo()
        for cb, vals in ((self.src, sorted({e.source for e in view.events}, key=str.lower)),
                         (self.cat, sorted({e.category for e in view.events}))):
            cb.append_text('(All)')
            for v in vals:
                cb.append_text(v)
            cb.set_active(0)
        self.eid, self.user, self.comp, self.desc = (Gtk.Entry() for _ in range(4))
        box.pack_start(w2kui.grid_rows([('Event so_urce:', self.src), ('Cate_gory:', self.cat),
                                        ('Event I_D:', self.eid), ('Us_er:', self.user),
                                        ('Co_mputer:', self.comp),
                                        ('_Description:', self.desc)], col0=90, spacing=5),
                       False, False, 0)
        dirs = Gtk.Box(spacing=30)
        self.up = Gtk.RadioButton.new_with_mnemonic(None, '_Up')
        self.down = Gtk.RadioButton.new_with_mnemonic_from_widget(self.up, '_Down')
        self.down.set_active(True)
        dirs.pack_start(self.up, False, False, 0)
        dirs.pack_start(self.down, False, False, 0)
        b = w2kui.button('_Find Next', self.find_next)
        b.set_valign(Gtk.Align.CENTER)
        dirs.pack_end(b, False, False, 0)
        box.pack_start(w2kui.groupbox('Search direction', dirs), False, False, 0)
        bb = Gtk.Box(spacing=6)
        bb.set_halign(Gtk.Align.END)
        bb.pack_start(w2kui.button('_Restore Defaults', self._defaults, width=100), False,
                      False, 0)
        bb.pack_start(w2kui.button('Close', self.destroy), False, False, 0)
        box.pack_start(bb, False, False, 0)
        self.get_action_area().hide()
        self.show_all()

    def _defaults(self):
        for c in self.checks.values():
            c.set_active(True)
        self.src.set_active(0)
        self.cat.set_active(0)
        for e in (self.eid, self.user, self.comp, self.desc):
            e.set_text('')
        self.down.set_active(True)

    def find_next(self):
        v = self.view
        it = v.selected_iter()
        rows = list(v.store)
        if not rows:
            return
        start = v.store.get_path(it).get_indices()[0] if it else -1
        step = 1 if self.down.get_active() else -1
        n = len(rows)
        d, eid = self.desc.get_text().lower(), self.eid.get_text().strip()
        src, cat = self.src.get_active_text(), self.cat.get_active_text()
        user, comp = self.user.get_text().strip().lower(), self.comp.get_text().strip().lower()
        types = {k for k, c in self.checks.items() if c.get_active()}
        for k in range(1, n + 1):
            r = rows[(start + step * k) % n]
            e = r[-2]
            if e.type in types and (not d or d in e.message.lower()) and \
                    src in ('(All)', e.source) and cat in ('(All)', e.category) and \
                    (not eid or eid == e.event) and (not user or user == e.user.lower()) and \
                    (not comp or comp == e.computer.lower()):
                v.tv.get_selection().select_iter(r.iter)
                v.tv.scroll_to_cell(r.path, None, False, 0, 0)
                return
        w2kui.msgbox(self, 'Event Viewer could not find any more matching events.',
                     'Event Viewer', 'info')


class EventProperties(w2kui.PropertySheet):
    def __init__(self, win, view):
        super().__init__(win, 'Event Properties', width=406, height=452)
        self.view = view
        p = self.page('Event', border=8)
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        g = Gtk.Grid()
        g.set_column_spacing(6)
        g.set_row_spacing(3)
        self.vals = {}
        cells = [('Date:', 'date', 0, 0), ('Source:', 'source', 2, 0),
                 ('Time:', 'time', 0, 1), ('Category:', 'category', 2, 1),
                 ('Type:', 'type', 0, 2), ('Event ID:', 'event', 2, 2),
                 ('User:', 'user', 0, 3), ('Computer:', 'computer', 0, 4)]
        for label_, key, col, row in cells:
            l = Gtk.Label(label=label_, xalign=0)
            l.set_size_request(58, -1)
            g.attach(l, col, row, 1, 1)
            v = Gtk.Label(xalign=0)
            v.set_selectable(True)
            v.set_size_request(92, -1)
            v.set_ellipsize(3)
            self.vals[key] = v
            g.attach(v, col + 1, row, 1 if row < 3 else 3, 1)
        top.pack_start(g, True, True, 0)
        arrows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.b_up = self._iconbtn('ev-up', lambda: self.step_event(-1))
        self.b_down = self._iconbtn('ev-down', lambda: self.step_event(1))
        self.b_copy = self._iconbtn('ev-copy', self.copy)
        for b in (self.b_up, self.b_down):
            arrows.pack_start(b, False, False, 0)
        arrows.pack_start(Gtk.Box(), False, False, 4)
        arrows.pack_start(self.b_copy, False, False, 0)
        top.pack_start(arrows, False, False, 0)
        p.pack_start(top, False, False, 0)
        p.pack_start(Gtk.Label(label='Description:', xalign=0), False, False, 2)
        self.desc = Gtk.TextView()
        self.desc.set_editable(False)
        self.desc.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.desc.set_left_margin(2)
        p.pack_start(w2kui.white_scroller(self.desc, -1, 150), True, True, 0)
        row = Gtk.Box(spacing=12)
        row.pack_start(Gtk.Label(label='Data:'), False, False, 0)
        self.r_bytes = Gtk.RadioButton.new_with_mnemonic(None, '_Bytes')
        self.r_words = Gtk.RadioButton.new_with_mnemonic_from_widget(self.r_bytes, '_Words')
        self.r_bytes.connect('toggled', lambda *_: self.show_event())
        row.pack_start(self.r_bytes, False, False, 0)
        row.pack_start(self.r_words, False, False, 0)
        p.pack_start(row, False, False, 2)
        self.data = Gtk.TextView()
        self.data.set_editable(False)
        self.data.set_monospace(True)
        p.pack_start(w2kui.white_scroller(self.data, -1, 70), False, False, 0)
        self.cancel.set_label('Cancel')
        self.show_event()
        self.show_all()

    def _iconbtn(self, icon, cb):
        b = Gtk.Button()
        b.set_image(w2kicons.image(icon))
        b.set_size_request(26, 24)
        b.connect('clicked', lambda *_: cb())
        return b

    def step_event(self, d):
        tv = self.view.tv
        m, it = tv.get_selection().get_selected()
        if it is None:
            return
        nxt = m.iter_next(it) if d > 0 else m.iter_previous(it)
        if nxt is not None:
            tv.get_selection().select_iter(nxt)
            tv.scroll_to_cell(m.get_path(nxt), None, False, 0, 0)
            self.show_event()
        else:
            w2kui.msgbox(self, 'You have reached the %s of the event log. Do you want to '
                         'continue from the %s?' % (('end', 'beginning') if d > 0 else
                                                    ('beginning', 'end')),
                         'Event Viewer', 'question', ('_Yes', '_No'), 1) == 0 and \
                self._wrap(d)

    def _wrap(self, d):
        tv = self.view.tv
        m = tv.get_model()
        n = len(m)
        if n:
            it = m.get_iter_first() if d > 0 else m.iter_nth_child(None, n - 1)
            tv.get_selection().select_iter(it)
            self.show_event()

    def copy(self):
        e = self.view.selected()
        if e is None:
            return
        txt = ('Event Type:\t%s\r\nEvent Source:\t%s\r\nEvent Category:\t%s\r\nEvent ID:\t%s\r\n'
               'Date:\t\t%s\r\nTime:\t\t%s\r\nUser:\t\t%s\r\nComputer:\t%s\r\nDescription:\r\n%s'
               % (e.type, e.source, e.category, e.event, e.date, e.time, e.user, e.computer,
                  self._description(e)))
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(txt, -1)

    def _description(self, e):
        r = e.raw
        lines = [e.message]
        extra = []
        for k, label_ in (('_SYSTEMD_UNIT', 'Service'), ('_SYSTEMD_USER_UNIT', 'User service'),
                          ('_EXE', 'Program'), ('_PID', 'Process ID')):
            v = _text(r.get(k))
            if v and not (e.source == 'Service Control Manager' and k != '_PID'):       # its text names the service it is about
                v = svcnames.component(v) if 'UNIT' in k else procnames.program(_text(r.get('_CMDLINE')) or v, False) if k == '_EXE' else v
                extra.append('%s: %s' % (label_, v))
        if extra:
            lines += [''] + extra
        return '\n'.join(lines)

    def show_event(self):
        e = self.view.selected()
        if e is None:
            return
        for k, v in self.vals.items():
            v.set_text(getattr(e, k))
        self.desc.get_buffer().set_text(self._description(e))
        data = e.message.encode('utf-8', 'replace')[:256]
        out = []
        words = self.r_words.get_active()
        for off in range(0, len(data), 8):
            chunk = data[off:off + 8]
            if words:
                ws = [int.from_bytes(chunk[i:i + 4].ljust(4, b'\0'), 'little')
                      for i in range(0, len(chunk), 4)]
                out.append('%04x: %s' % (off, ' '.join('%08x' % w for w in ws)))
            else:
                hx = ' '.join('%02x' % b for b in chunk).ljust(23)
                asc = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
                out.append('%04x: %s   %s' % (off, hx, asc))
        self.data.get_buffer().set_text('\n'.join(out))


class LogNode(mmc.Node):
    def __init__(self, log, standalone=False):
        # standalone Event Viewer names its logs "Application Log", ...; Computer
        # Management uses the short names
        super().__init__(LOGS[log][0] if standalone else LOGS[log][1], 'eventlog-log', children=[], view=LogView, help_text=HELP)
        self.log = log


def make_node(standalone=False):
    logs = [LogNode(k, standalone) for k in ('app', 'sec', 'sys')]
    return mmc.Node('Event Viewer (Local)' if standalone else 'Event Viewer', 'eventvwr',
                    children=logs, view=LogsRootView, help_text=HELP)


def main():
    root = make_node(True)
    win = mmc.MMCWindow('Event Viewer', 'eventvwr', [root], show_tree=True, size=(640, 480),
                        help_text=HELP, show_desc=True)
    mmc.run_console(win)
