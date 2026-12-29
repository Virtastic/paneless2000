"""Event Viewer snap-in (eventvwr.msc) backed by the systemd journal.

Logs:  System      = kernel + system services (uid < 1000)
       Security    = authentication / authorization (auth & authpriv facilities, sudo, su,
                     sshd, polkit, login, PAM users) -> Success Audit / Failure Audit
                     and what the kernel's access control refused (AppArmor)
       Application = the user's own programs and user units (everything else)
Type:  priority 0-3 Error, 4 Warning, 5-7 Information.  Source = SYSLOG_IDENTIFIER as Windows 2000 names it (svcnames.py).
Event: a stable number (MESSAGE_ID, else a hash of source + message with digits removed).
Read with `journalctl -o json --reverse`.  A user sees the whole system journal only as a
member of the adm or systemd-journal group (the first Ubuntu user is in adm).
"""
import csv
import json
import os
import pwd
import re
import struct
import subprocess
import sys
import time
import zlib

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

import evtfile  # noqa: E402
import mmc  # noqa: E402
import privileged  # noqa: E402
import procnames  # noqa: E402
import svcnames  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

if '/usr/lib/ment2k' not in sys.path:
    sys.path.append('/usr/lib/ment2k')
import auditing  # noqa: E402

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
FILES = {'app': 'AppEvent.Evt', 'sec': 'SecEvent.Evt', 'sys': 'SysEvent.Evt'}
NUMBERS = {'System Event': 1, 'Logon/Logoff': 2, 'Object Access': 3, 'Privilege Use': 4, 'Detailed Tracking': 5, 'Policy Change': 6,
           'Account Management': 7}                 # the categories of the Security Log in an .evt file
UNKNOWN = ('The description for Event ID ( %s ) in Source ( %s ) cannot be found. The local computer may not have the necessary '
           'registry information or message DLL files to display messages from a remote computer. The following information is part '
           'of the event: %s.')
HELP = ('Event Viewer\n\nShows the Application, Security and System logs of this computer. '
        'Administrators see every event; other users see only their own.')


def _text(v):
    if isinstance(v, list):
        try:
            return bytes(v).decode('utf-8', 'replace')
        except (TypeError, ValueError):
            return ''
    return v if isinstance(v, str) else ('' if v is None else str(v))


# what the kernel's access control refused (AppArmor) is a Failure Audit; texts of msaudite.dll 560 and 577, names of the rights from msobjs.dll
REFUSED = 'apparmor="DENIED"'
ACCESS = {'r': 'ReadData (or ListDirectory)', 'w': 'WriteData (or AddFile)', 'c': 'WriteData (or AddFile)',
          'a': 'AppendData (or AddSubdirectory or CreatePipeInstance)', 'x': 'Execute/Traverse', 'm': 'Execute/Traverse', 'd': 'DELETE'}


def refused(msg):
    """(event ID, category, user, text) of such a record"""
    f = {k: v.strip('"') for k, v in re.findall(r'(\w+)=("[^"]*"|\S+)', msg)}
    user = _user(f['fsuid']) if f.get('fsuid', '').isdigit() else ''
    pc = w2kui.computer_name().split('.')[0].upper()
    who = [('Primary User Name', user or '-'), ('Primary Domain', pc), ('Primary Logon ID', '-'), ('Client User Name', '-'), ('Client Domain', '-'),
           ('Client Logon ID', '-')]
    tabs = lambda rows: '\n'.join('\t%s:\t%s' % r for r in rows)  # noqa: E731
    if f.get('class') != 'file' and 'name' not in f:
        return 577, 'Privilege Use', user, 'Privileged Service Called:\n' + tabs(
            [('Server', 'Security'), ('Service', f.get('comm', '-'))] + who + [('Privileges', f.get('capname', f.get('class', '-')))])
    name = f.get('name', '')
    rights = list(dict.fromkeys(ACCESS[c] for c in f.get('denied_mask', '') if c in ACCESS))
    if re.fullmatch(r'(?:[0-9A-F]{2})+', name):                     # a name with a space in it comes in hexadecimal
        name = bytes.fromhex(name).decode('utf-8', 'replace')
    return 560, 'Object Access', user, object_open(name, f.get('pid', '-'), user, rights)


def object_open(name, pid, user, rights):
    """the text of event 560"""
    pc = w2kui.computer_name().split('.')[0].upper()
    who = [('Primary User Name', user or '-'), ('Primary Domain', pc), ('Primary Logon ID', '-'), ('Client User Name', '-'), ('Client Domain', '-'),
           ('Client Logon ID', '-')]
    try:
        sys.path.append('/usr/lib/ment2k-explorer')
        import shellns
        name = shellns.to_win(name)
    except Exception:                                                # noqa: BLE001: the name as it is
        pass
    return 'Object Open:\n' + '\n'.join('\t%s:\t%s' % r for r in [
        ('Object Server', 'Security'), ('Object Type', 'File'), ('Object Name', name), ('New Handle ID', '-'), ('Operation ID', '-'),
        ('Process ID', pid)] + who + [('Accesses', '\n\t\t\t'.join(rights) or '-'), ('Privileges', '-')])


# What PAM writes about logons and passwords, as the events of msaudite.dll
LOGONS = {'lightdm': (2, 'User32'), 'login': (2, 'Advapi'), 'sshd': (3, 'Advapi'), 'sudo': (2, 'Advapi'), 'su': (2, 'Advapi'), 'su-l': (2, 'Advapi'), 'polkit-1': (2, 'Advapi')}
NOT_AN_EVENT = 'pam_pwhistory: unknown option: conf='     # said at every change of a password although the module reads the file (Local Security Policy)


def audited(msg):
    """(event ID, failure, category, user, text) of a logon or a change of a password, None for any other line"""
    m = re.match(r'pam_(unix|faillock)\(([\w-]+):\w+\): (.*)', msg)
    if not m:
        return None
    pc, service, said = w2kui.computer_name().split('.')[0].upper(), m[2], m[3]
    kind, process = LOGONS.get(service, (None, None))
    tabs = lambda rows: '\n'.join('\t%s:\t%s' % r for r in rows)  # noqa: E731
    how = [('Logon Type', kind), ('Logon Process', process), ('Authentication Package', '-'), ('Workstation Name', pc)]
    bad = re.match(r'authentication failure;.*\buser=(\S+)', said) or re.match(r'(?:account (\S+) has expired|expired password for user (\S+))', said)
    if bad and kind:
        number, why = (529, 'Unknown user name or bad password') if said.startswith('auth') else (532, 'The specified user account has expired') if bad[1] else \
            (535, "The specified account's password has expired")
        return number, True, 'Logon/Logoff', 'SYSTEM', 'Logon Failure:\n' + tabs([('Reason', '\t' + why), ('User Name', bad[1] or bad[2]), ('Domain', '\t' + pc)] + how)
    seen = re.match(r'session (opened|closed) for user ([^\s(]+)', said)
    if seen and service in ('lightdm', 'login', 'sshd'):
        who = [('User Name', seen[2]), ('Domain', '\t' + pc), ('Logon ID', '\t-')]
        return (528, False, 'Logon/Logoff', seen[2], 'Successful Logon:\n' + tabs(who + how)) if seen[1] == 'opened' else \
            (538, False, 'Logon/Logoff', seen[2], 'User Logoff:\n' + tabs(who + how[:1]))
    caller = [('Caller User Name', '-'), ('Caller Domain', '-'), ('Caller Logon ID', '-')]
    out = re.match(r'Consecutive login failures for user (\S+) account temporarily locked', said)
    if out:
        return 644, False, 'Account Management', 'SYSTEM', 'User Account Locked Out:\n' + tabs(
            [('Target Account Name', out[1]), ('Target Account ID', '-'), ('Caller Machine Name', pc)] + caller)
    new = re.match(r'password changed for (\S+)', said)
    if new:
        who = [('Target Account Name', new[1]), ('Target Domain', pc), ('Target Account ID', '-')]
        return (628, False, 'Account Management', 'SYSTEM', 'User Account password set:\n' + tabs(who + caller)) if service == 'chpasswd' else \
            (627, False, 'Account Management', new[1], 'Change Password Attempt:\n' + tabs(who + caller + [('Privileges', '-')]))
    return None


def classify(e):
    comm = _text(e.get('_COMM'))
    ident = _text(e.get('SYSLOG_IDENTIFIER'))
    fac = _text(e.get('SYSLOG_FACILITY'))
    if w2k_event(e) and _text(e.get('W2K_LOG')) == 'sec':
        return 'sec'
    if fac in ('4', '10') or comm in SEC_COMMS or ident in SEC_COMMS:
        return 'sec'
    if e.get('_TRANSPORT') == 'kernel':
        return 'sec' if REFUSED in _text(e.get('MESSAGE')) and auditing.policy() & auditing.FAILURE else 'sys'     # Audit object access
    uid = _text(e.get('_UID'))
    if w2k_event(e):
        return 'app' if _text(e.get('W2K_LOG')) == 'app' else 'sys'
    if e.get('_SYSTEMD_USER_UNIT') or (uid.isdigit() and int(uid) >= 1000):
        return 'app'
    return 'sys'


def w2k_event(e):
    """an event a service of ours wrote with its Windows 2000 number and category (the fax service); a user's program cannot pass for one"""
    uid = _text(e.get('_UID'))
    return bool(e.get('W2K_EVENT')) and uid.isdigit() and int(uid) < 1000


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
    if ident == 'ntfs-quota' and e.get('_UID') == '0' and e.get('OBJECT_UID'):
        ev.user = _user(_text(e.get('OBJECT_UID')))                     # whose limit it was
    if log == 'sec' and e.get('_TRANSPORT') == 'kernel':
        number, ev.category, user, ev.message = refused(msg)
        ev.event, ev.source, ev.user = str(number), 'Security', user or 'SYSTEM'
    # any program can write such a line; it counts as an event only if a program with the system's rights wrote it
    ours = _text(e.get('_UID')) == '0' or _text(e.get('_EXE')) in ('/usr/bin/su', '/usr/bin/sudo', '/usr/bin/passwd', '/usr/lib/cargo/bin/sudo', '/usr/lib/cargo/bin/su')
    known = audited(msg) if log == 'sec' and ours else None
    if known:
        number, fail, ev.category, ev.user, ev.message = known
        ev.event, ev.source = str(number), 'Security'
        ev.type, ev.icon = ('Failure Audit', 'ev-failure') if fail else ('Success Audit', 'ev-success')
    if w2k_event(e):
        ev.event, ev.category, ev.user = _text(e.get('W2K_EVENT')), _text(e.get('W2K_CATEGORY')) or 'None', 'N/A'
        if log == 'sec':
            ev.type, ev.icon = ('Failure Audit', 'ev-failure') if e.get('W2K_TYPE') == 'failure' else ('Success Audit', 'ev-success')
            ev.source, ev.user = 'Security', _user(_text(e.get('W2K_USER')))
            if ev.event == '560':
                mask = int(_text(e.get('W2K_ACCESS')) or 0)
                ev.message = object_open(_text(e.get('W2K_OBJECT')), _text(e.get('W2K_PID')), ev.user, [n for b, n in auditing.NAMES if mask & b])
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
        args += ['+', 'W2K_LOG=sec']
        raw = _journal(args, n)
        more = _journal(['_TRANSPORT=kernel', '--grep=apparmor=.DENIED'], n)
        if more:
            raw = sorted(raw + more, key=lambda e: int(_text(e.get('__REALTIME_TIMESTAMP')) or 0), reverse=True)
    elif log == 'sys':
        raw = _journal(['--system'], n * 2)
    else:
        raw = _journal(['_UID=%d' % os.getuid(), '+', '--user'], n * 2) if False else \
            _journal(['_UID=%d' % os.getuid(), '+', 'W2K_LOG=app'], n * 2)
    evs = [to_event(e, log) for e in raw if classify(e) == log and NOT_AN_EVENT not in _text(e.get('MESSAGE'))]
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


def to_record(e):
    """An event as a record of an .evt file"""
    uid = _text(e.raw.get('_UID')) if e.user != 'N/A' else ''
    sid = b''
    if uid == '0':
        sid = bytes((1, 1, 0, 0, 0, 0, 0, 5)) + struct.pack('<I', 18)
    elif uid.isdigit():
        sid = bytes((1, 5, 0, 0, 0, 0, 0, 5)) + struct.pack('<5I', 21, 0, 0, 0, int(uid) & 0xffffffff)
    return {'time': e.ts, 'type': e.type, 'event': int(e.event), 'category': NUMBERS.get(e.category, 0), 'source': e.source,
            'computer': e.computer, 'strings': [e.message], 'sid': e.raw.get('_sid', b'') or sid}


def from_record(r):
    ev = Event()
    sid = r['sid']
    ev.raw = {'_sid': sid}
    ev.type = r['type']
    ev.icon = {'Error': 'ev-error', 'Warning': 'ev-warning', 'Success Audit': 'ev-success', 'Failure Audit': 'ev-failure'}.get(ev.type, 'ev-info')
    ev.ts = r['time']
    lt = time.localtime(ev.ts)
    ev.date, ev.time = w2kui.win_date(lt), w2kui.win_time(lt)
    ev.source, ev.computer, ev.event = r['source'], r['computer'], str(r['event'])
    audit = ev.type.endswith('Audit')
    ev.category = next((k for k, v in NUMBERS.items() if v == r['category']), 'None') if audit else '(%d)' % r['category'] if r['category'] else 'None'
    ev.message = r['strings'][0] if r['own'] and r['strings'] else UNKNOWN % (ev.event, ev.source, '; '.join(r['strings']))
    ev.user = 'N/A'
    if len(sid) >= 12 and len(sid) == 8 + 4 * sid[1]:
        sub = struct.unpack('<%dI' % sid[1], sid[8:])
        if sub == (18,):
            ev.user = 'SYSTEM'
        elif r['own'] and sub[:4] == (21, 0, 0, 0) and len(sub) == 5:
            ev.user = _user(str(sub[4]))
        else:
            ev.user = 'S-1-%d-%s' % (int.from_bytes(sid[2:8], 'big'), '-'.join(map(str, sub)))
    return ev


def read_file(path):
    return [from_record(r) for r in reversed(evtfile.read(path))]


def journal_config():
    """(KB, days) the event log is limited to now; the size is journald's own rule when nothing is set"""
    try:
        out = subprocess.run(['systemd-analyze', 'cat-config', 'systemd/journald.conf'], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        out = ''
    size = days = 0
    for k, v in re.findall(r'^(SystemMaxUse|MaxRetentionSec)=(.*)$', out, re.M):
        m = re.fullmatch(r'\s*(\d+)\s*([A-Za-z]*)\s*', v)
        n, unit = (int(m.group(1)), m.group(2).lower()) if m else (0, '')
        if k == 'SystemMaxUse':
            size = n * {'k': 1, 'm': 1 << 10, 'g': 1 << 20, 't': 1 << 30}.get(unit[:1], 1 / 1024)
        else:
            days = n * {'d': 1, 'w': 7, 'mo': 30, 'y': 365}.get(unit[:2] if unit[:2] == 'mo' else unit[:1], 1 / 86400)
    if not size:
        try:
            st = os.statvfs('/var/log/journal' if os.path.isdir('/var/log/journal') else '/var/log')
            size = min(st.f_blocks * st.f_frsize // 10, 4 << 30) // 1024
        except OSError:
            size = 4 << 20
    return int(size), int(round(days)) if days >= 1 or not days else 1


def long_time(ts):
    lt = time.localtime(ts)
    return '%s, %s %d, %d %s' % (time.strftime('%A', lt), time.strftime('%B', lt), lt.tm_mday, lt.tm_year, w2kui.win_time(lt))


def not_reached(win, name):
    """els.dll 298: the logs of another computer cannot be read from here"""
    import selcomp
    w2kui.msgbox(win, 'Unable to connect to the computer "%s".  The error was:\n\n%s' % (name.upper(), selcomp.why(name, win)), 'Event Viewer', 'error')


class LogsRootView(mmc.ChildrenView):
    def __init__(self, win, node):
        super().__init__(win, node, [('Name', 120), ('Type', 50), ('Description', 170),
                                     ('Size', 70)])

    def actions(self):
        items = super().actions()
        if self.win.on_line() or not self.node.standalone:      # in Computer Management the computer is chosen at the top
            return items
        return [('_Connect to another computer...', self.connect_to, True)] + items

    def connect_to(self):
        import selcomp
        selcomp.page(self.win, 'els', False, not_reached)

    def row_values(self, c):
        desc = LOGS[c.log][2]
        if c.path:
            try:
                return [c.title, 'Log', 'Saved %s Log' % LOGS[c.log][1], w2kui.fmt_size(os.path.getsize(c.path))]
            except OSError:
                return [c.title, 'Log', 'Saved %s Log' % LOGS[c.log][1], '']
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
        self.filter = self.filter_state = None
        self.refresh()

    def refresh(self):
        w = self.win.get_window()
        if w:
            w.set_cursor(Gdk.Cursor.new_from_name(self.win.get_display(), 'wait'))
        if self.node.path:
            w2kui.bg(read_file, self._loaded, self.node.path)
        else:
            w2kui.bg(read_log, self._loaded, self.log)

    def _loaded(self, evs):
        w = self.win.get_window()
        if w:
            w.set_cursor(None)
        if isinstance(evs, Exception):
            if self.node.path:
                w2kui.msgbox(self.win, 'Unable to open archived event log file %s\n%s' % (
                    self.node.path, 'The event log file is corrupt.' if isinstance(evs, ValueError) else getattr(evs, 'strerror', '') or str(evs)), 'Event Viewer', 'error')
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
        return True

    def properties(self):
        if self.selected() is not None:
            EventProperties(self.win, self)
        else:
            self.scope_properties()

    def scope_properties(self):
        FilterDialog(self.win, self).nb.set_current_page(0)

    def actions(self):
        if self.win.on_line():       # one event: only Refresh, Properties and Help
            return []
        items = [('_Open Log File...', self.do_open, True),
                 ('Save Log File _As...', self.do_save, True),
                 ('_New Log View', self.new_view, True),
                 ('_Clear all Events', self.clear_all, not self.node.path)]
        if self.node.added:
            items += [mmc.SEP, ('_Delete', lambda: self.win.remove_node(self.node), True)]
        return items

    def new_view(self):
        titles = {c.title for c in self.node.parent.children()}
        n = 2
        while '%s (%d)' % (self.node.title, n) in titles:
            n += 1
        new = LogNode(self.log, path=self.node.path, title='%s (%d)' % (self.node.title, n))
        self.win.add_node(self.node.parent, new)

    def do_open(self):
        """Open a saved log.  Windows asks in the same box for its type and name: the type is read from the file, the name can be changed in Properties"""
        d = Gtk.FileChooserDialog(title='Open', transient_for=self.win, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        for name, pats in (('Event Log (*.evt)', ('*.evt', '*.Evt', '*.EVT')), ('All Files (*.*)', ('*',))):
            f = Gtk.FileFilter()
            f.set_name(name)
            for pat in pats:
                f.add_pattern(pat)
            d.add_filter(f)
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if path:
            self.show_saved(path)

    def show_saved(self, path):
        audit = is_audit(self.win, path)
        if audit is None:
            return
        log = 'sec' if audit else 'app' if self.log == 'sec' else self.log
        self.win.add_node(self.node.parent, LogNode(log, path=path, title='Saved %s' % LOGS[log][0]))

    def view_menu(self):
        return [('_All Records', self._all, True, 'radio-on' if not self.filter else 'radio'),
                ('_Filter...', self.do_filter, True, 'radio-on' if self.filter else 'radio'),
                mmc.SEP,
                ('_Newest First', lambda: self._order(True), True,
                 'radio-on' if self.newest_first else 'radio'),
                ('Ol_dest First', lambda: self._order(False), True,
                 'radio' if self.newest_first else 'radio-on'),
                mmc.SEP,
                ('_Find...', self.do_find, True)]

    def _order(self, newest):
        if newest != self.newest_first:
            self.newest_first = newest
            self.populate()

    def _all(self):
        self.filter = self.filter_state = None
        self.populate()

    def do_save(self):
        """Save Log File As: the log itself (.evt), or its list as text.  True when it was written."""
        d = Gtk.FileChooserDialog(title='Save "%s" As' % self.node.title, transient_for=self.win, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        kinds = {}
        for label_, ext in (('Event Log (*.evt)', '.evt'), ('Text (Tab delimited) (*.txt)', '.txt'), ('CSV (Comma delimited) (*.csv)', '.csv')):
            f = Gtk.FileFilter()
            f.set_name(label_)
            f.add_pattern('*' + ext)
            kinds[f] = ext
            d.add_filter(f)
        d.set_current_name('%s.evt' % self.node.title)

        def kind(*_):
            stem = d.get_current_name() or ''
            base, ext = os.path.splitext(stem)
            if ext.lower() in ('.evt', '.txt', '.csv') and d.get_filter() in kinds:
                d.set_current_name(base + kinds[d.get_filter()])
        d.connect('notify::filter', kind)
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        ext = kinds.get(d.get_filter(), '.evt')
        d.destroy()
        if not path:
            return False
        if os.path.splitext(path)[1].lower() in ('.evt', '.txt', '.csv'):
            ext = os.path.splitext(path)[1].lower()
        try:
            if ext == '.evt':
                with open(path, 'w+b') as fh:
                    evtfile.write(fh, [to_record(e) for e in reversed(self.events)])
            else:
                with open(path, 'w', newline='', encoding='utf-8') as fh:
                    w = csv.writer(fh, delimiter=',' if ext == '.csv' else '\t', lineterminator='\r\n')
                    for e in self.events:
                        w.writerow([e.date, e.time, e.source, e.type, e.category, e.event, e.user, e.computer, e.message.replace('\n', ' ')])
        except OSError as e:
            w2kui.msgbox(self.win, 'Unable to save event log to file "%s".\n%s' % (path, e.strerror or e), 'Event Viewer', 'error')
            return False
        return True

    def clear_all(self):
        name = LOGS[self.log][0]
        r = w2kui.msgbox(self.win, 'Do you want to save "%s" before clearing it?\n\nThe Application, Security and System logs are '
                         'kept in one file: all three are cleared.' % name,
                         'Event Viewer', 'question', ('_Yes', '_No', 'Cancel'), 0)
        if r not in (0, 1) or r == 0 and not self.do_save():
            return                               # not saved: nothing is cleared
        ok, err = privileged.run('journal-clear')
        if not ok and err:
            w2kui.msgbox(self.win, err, 'Event Viewer', 'error')
        self.refresh()

    def do_filter(self):
        FilterDialog(self.win, self).nb.set_current_page(1)

    def do_find(self):
        d = getattr(self, 'finding', None)
        if d is not None:                                # one box for each log
            d.present()
        else:
            self.finding = FindDialog(self.win, self)


class FilterDialog(w2kui.PropertySheet):
    def __init__(self, win, view):
        super().__init__(win, '%s Properties' % (view.node.title if view.node.title.endswith(('Log', ')')) else LOGS[view.log][0]), width=380)
        self.view = view
        self.general()
        import tpl
        g = self.fil = tpl.page(self, 'els', 102, custom={c: (lambda _c: Gtk.Entry(width_chars=1)) for c in (112, 113, 116, 117)})
        for cid in (119, 120, 121, 122, 123):
            g.check(cid, True)
        g.combo(125, ['(All)'] + sorted({e.source for e in view.events}, key=str.lower), '(All)')
        g.combo(127, ['(All)'] + sorted({e.category for e in view.events}), '(All)')
        g.combo(111, ['First Event', 'Events On'], 'First Event')
        g.combo(115, ['Last Event', 'Events On'], 'Last Event')
        self.when()
        for cid, v in (view.filter_state or {}).items():
            if isinstance(v, bool):
                g.check(cid, v)
            elif isinstance(g.w[cid], Gtk.ComboBox):
                g.w[cid].set_active_id(v)
            else:
                g.text(cid, v)

        def state(*_):
            for box, cids in ((111, (112, 113)), (115, (116, 117))):
                for cid in cids:
                    g.sensitive(cid, g.w[box].get_active() == 1)
            if _:
                self.changed()
        state()
        for cid, w in g.w.items():
            if isinstance(w, Gtk.CheckButton):
                w.connect('toggled', self.changed)
            elif isinstance(w, (Gtk.ComboBox, Gtk.Entry)):
                w.connect('changed', state)
        g.click(134, self._defaults)
        self.on_apply = self.commit
        self.show_all()

    def when(self):
        """The first and the last event of the log, as the dates of "Events On" """
        evs = self.view.events
        for e, day, clock in ((evs[-1], 112, 113), (evs[0], 116, 117)) if evs else ():
            self.fil.text(day, e.date)
            self.fil.text(clock, e.time)

    def moment(self, day, clock):
        """Seconds of a date and time field; None = not a date"""
        d, c = w2kui.region.parse_date(self.fil.text(day)), self.fil.text(clock).strip()
        c = w2kui.region.parse_time(c) if c else (0, 0, 0)
        try:
            return time.mktime(d + c + (0, 0, -1)) if d and c else None
        except (ValueError, OverflowError):
            return None

    def general(self):
        """General (dialog 103 of els.dll): where the log is and how large it may get"""
        import tpl
        g = self.gen = tpl.page(self, 'els', 103)
        node, saved = self.view.node, bool(self.view.node.path)
        g.text(116, node.title)
        g.w[116].set_editable(node.added)
        g.text(119, procnames.program(node.path) if saved else 'C:\\WINNT\\System32\\config\\' + FILES[node.log])
        files = [node.path] if saved else [os.path.join(r, f) for d in ('/var/log/journal', '/run/log/journal') for r, _d, fs in os.walk(d) for f in fs]
        stats = []
        for f in files:
            try:
                stats.append(os.stat(f))
            except OSError:
                pass
        if stats:
            n = stats[0].st_size if saved else log_size(node.log)
            g.text(133, '%s (%s bytes)' % (w2kui.fmt_size(n), w2kui.fmt_int(n)))
            g.text(114, long_time(min(s.st_mtime for s in stats)))
            g.text(129, long_time(max(s.st_mtime for s in stats)))
            g.text(111, long_time(max(s.st_atime for s in stats)))
        if self.view.events and not saved:
            w2kui.bg(self.oldest, lambda t: g.text(114, long_time(t)) if isinstance(t, float) and g.get_parent() else None)
        kb, days = journal_config()
        g.text(125, str(kb // 64 * 64))
        g.updown(127, 125, 8192, 4194240)
        step = g.w[127].cb
        g.w[127].cb = lambda d: [step(d) for _ in range(64)] and None       # 64 KB at a time
        g.updown(131, 130, 1, 365)
        g.text(130, str(days or 7))
        g.check(123 if days else 122, True)
        g.sensitive(124, False)             # a log that must be cleared by hand would stop recording
        g.sensitive(121, False)

        def state(*_):
            for cid in (130, 131):
                g.sensitive(cid, not saved and g.check(123))
            if _:
                self.changed()
        for cid in (125, 130, 116):
            g.w[cid].connect('changed', self.changed)
        for cid in (122, 123):
            g.w[cid].connect('toggled', state)
        g.click(135, self.default_size)
        g.click(112, self.view.clear_all)
        state()
        for cid in (134, 126, 125, 127, 118, 122, 123, 130, 131, 115, 135, 112):
            if saved:
                g.sensitive(cid, False)
        self.gen_was = self.gen_now()
        self.gen_default = False

    @staticmethod
    def oldest():
        rows = subprocess.run(['journalctl', '-o', 'json', '--no-pager', '--output-fields=PRIORITY', '-n', '+1'], capture_output=True, text=True, timeout=20).stdout
        return int(json.loads(rows.splitlines()[0])['__REALTIME_TIMESTAMP']) / 1e6

    def gen_now(self):
        g = self.gen
        return g.text(125).strip(), g.text(130).strip() if g.check(123) else '0'

    def default_size(self):
        if w2kui.msgbox(self, 'Are you sure you want to reset all settings for this log to the default values?', 'Event Viewer', 'question',
                        ('_Yes', '_No'), 0) == 0:
            self.gen.check(122, True)
            st = os.statvfs('/var/log')
            self.gen.text(125, str(min(st.f_blocks * st.f_frsize // 10, 4 << 30) // 1024 // 64 * 64))
            self.gen_default = True
            self.changed()

    def apply_general(self):
        g, node = self.gen, self.view.node
        title = g.text(116).strip()
        if node.added and title and title != node.title:
            self.view.win.rename_node(node, title)
        now = self.gen_now()
        if node.path or now == self.gen_was and not self.gen_default:
            return True
        try:
            kb, days = int(now[0] or 0), int(now[1] or 0)
        except ValueError:
            kb, days = 0, 0
        for wrong, text, value in ((kb < 8192, 'The minimum log size is 8192K.  The size of the log will be set to 8192K.', 8192),
                                   (kb > 4194240, 'The maximum log size is 4,194,240K.  The size of the log will be set to 4,194,240K.', 4194240),
                                   (8192 <= kb <= 4194240 and kb % 64 and not self.gen_default,
                                    'The log size must be a 64K increment.  The log size will be set to the nearest multiple of 64K.', (kb + 32) // 64 * 64)):
            if wrong:
                w2kui.msgbox(self, text, 'Event Viewer', 'warning')
                g.text(125, str(value))
                return False
        if g.check(123) and not 1 <= days <= 365:
            low = days < 1
            w2kui.msgbox(self, 'The minimum record age is 1 day.  The record age will be set to 1 day.' if low else
                         'The maximum record age is 365 days.  The record age will be set to 365 days.', 'Event Viewer', 'warning')
            g.text(130, '1' if low else '365')
            return False
        ok, err = privileged.run('journal-limit', 'default') if self.gen_default else privileged.run('journal-limit', kb, days)
        if not ok:
            if err:
                w2kui.msgbox(self, err, 'Event Viewer', 'error')
            return False
        self.gen_was, self.gen_default = now, False
        return True

    def _defaults(self):
        g = self.fil
        for cid in (119, 120, 121, 122, 123):
            g.check(cid, True)
        for cid in (125, 127, 111, 115):
            g.w[cid].set_active(0)
        for cid in (133, 129, 131):
            g.text(cid, '')
        self.when()

    def commit(self):
        if not self.apply_general():
            return False
        g = self.fil
        kinds = {119: 'Information', 120: 'Warning', 121: 'Error', 122: 'Success Audit', 123: 'Failure Audit'}
        want = {n for cid, n in kinds.items() if g.check(cid)}
        src, cat = g.w[125].get_active_text(), g.w[127].get_active_text()
        eid, user, comp = (g.text(c).strip().lower() for c in (133, 129, 131))
        lo, hi = 0, float('inf')
        for box, day, clock in ((111, 112, 113), (115, 116, 117)):
            if g.w[box].get_active() == 1:
                t = self.moment(day, clock)
                if t is None:
                    w2kui.msgbox(self, 'Type the date and the time as in 12/31/2000 and 11:59:00 PM.', 'Event Viewer', 'warning')
                    self.nb.set_current_page(1)
                    g.w[day].grab_focus()
                    return False
                if box == 111:
                    lo = t
                else:
                    hi = t + 1
        if lo > hi:
            w2kui.msgbox(self, 'The date in From must be before the date in To.', 'Event Viewer', 'warning')
            return False

        def f(e):
            return (e.type in want and lo <= e.ts < hi and (src in ('(All)', '') or e.source == src) and
                    (cat in ('(All)', '') or e.category == cat) and
                    (not eid or e.event == eid) and (not user or e.user.lower() == user) and
                    (not comp or e.computer.lower() == comp))
        default = len(want) == 5 and src == '(All)' and cat == '(All)' and not (eid or user or comp) and not lo and hi == float('inf')
        state = None if default else {cid: g.w[cid].get_active() if isinstance(w, Gtk.CheckButton) else w.get_active_id() if isinstance(w, Gtk.ComboBox) else g.text(cid)
                                      for cid, w in g.w.items() if isinstance(w, (Gtk.CheckButton, Gtk.ComboBox, Gtk.Entry))}
        if state != self.view.filter_state:
            self.view.filter, self.view.filter_state = None if default else f, state
            self.view.populate()
        return True


class FindDialog(Gtk.Dialog):
    """"Find in local <log>" (els.dll 106): stays open beside the console and keeps what was looked for until Event Viewer is closed"""
    TEXTS, CHECKS = (133, 129, 131, 207), (119, 120, 121, 122, 123, 210)

    def __init__(self, win, view):
        super().__init__(title='Find in local %s' % view.node.title, transient_for=win)
        import tpl
        self.view = view
        self.set_resizable(False)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        g = self.g = self.page = tpl.DlgPage('els', 106)
        self.get_content_area().set_border_width(0)
        self.get_content_area().pack_start(g, False, False, 0)
        self.checks = {'Information': g.w[119], 'Warning': g.w[120], 'Error': g.w[121], 'Success Audit': g.w[122], 'Failure Audit': g.w[123]}
        g.combo(125, ['(All)'] + sorted({e.source for e in view.events}, key=str.lower), '(All)')
        g.combo(127, ['(All)'] + sorted({e.category for e in view.events}), '(All)')
        self.src, self.cat, self.eid, self.user, self.comp, self.desc = (g.w[c] for c in (125, 127, 133, 129, 131, 207))
        self.up, self.down = g.w[209], g.w[210]
        g.click(212, self._defaults)
        g.click(8, self.destroy)
        g.click(211, self.find_next)
        g.w[211].set_sensitive(True)
        g.w[211].set_can_default(True)
        g.w[211].grab_default()
        for e in (self.eid, self.user, self.comp, self.desc):
            e.set_activates_default(True)
        self._defaults()
        for cid, v in getattr(view.node, 'find_state', {}).items():
            if isinstance(v, bool):
                (self.up if cid == 210 and not v else g.w[cid]).set_active(v or cid == 210)
            elif isinstance(g.w[cid], Gtk.ComboBox):
                g.w[cid].set_active_id(v)
            else:
                g.text(cid, v)
        self.get_action_area().set_no_show_all(True)
        self.get_action_area().hide()
        self.connect('key-press-event', self._key)
        self.connect('destroy', lambda *_: setattr(view, 'finding', None))
        view.widget.connect('parent-set', lambda w, _old: w.get_parent() is None and self.destroy())      # another log is shown
        self.show_all()

    def _key(self, _w, ev):
        """Enter is Find Next from a check box, too"""
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and isinstance(self.get_focus(), Gtk.ToggleButton) and w2kui.enter_is_ok(self):
            self.find_next()
            return True
        return False

    def _defaults(self, *_):
        for c in self.checks.values():
            c.set_active(True)
        self.src.set_active(0)
        self.cat.set_active(0)
        for e in (self.eid, self.user, self.comp, self.desc):
            e.set_text('')
        self.down.set_active(True)

    def _keep(self):
        g = self.g
        st = {c: g.check(c) for c in self.CHECKS}
        st.update({c: g.w[c].get_active_text() for c in (125, 127)})
        st.update({c: g.text(c) for c in self.TEXTS})
        self.view.node.find_state = st

    def find_next(self, *_):
        """From the selected event on; at the end of the log it asks whether to go on at the other end, as els.dll does"""
        v = self.view
        d, eid = self.desc.get_text().lower(), self.eid.get_text().strip()
        if eid and not (eid.isascii() and eid.isdigit()):
            w2kui.msgbox(self, 'Enter a valid number for the event ID', 'Event Viewer', 'error')
            self.eid.grab_focus()
            return
        self._keep()
        rows = list(v.store)
        if not rows:
            return
        it, n = v.selected_iter(), len(rows)
        down = self.down.get_active()
        step, first, last = (1, 0, n - 1) if down else (-1, n - 1, 0)
        start = at = v.store.get_path(it).get_indices()[0] if it else first - step
        src, cat = self.src.get_active_text(), self.cat.get_active_text()
        user, comp = self.user.get_text().strip().lower(), self.comp.get_text().strip().lower()
        types = {k for k, c in self.checks.items() if c.get_active()}
        while True:
            if at == last:
                if start in (first, first - step):
                    break
                if w2kui.msgbox(self, 'You have reached the end of the event log. Do you want to continue from the beginning?' if down else
                                'You have reached the beginning of the event log. Do you want to continue from the end?', 'Event Viewer', 'question',
                                ('_Yes', '_No')) != 0:
                    return
                at = first
            else:
                at += step
            if at == start:
                break
            r = rows[at]
            e = r[-2]
            if e.type in types and (not d or d in e.message.lower()) and \
                    src in ('(All)', e.source) and cat in ('(All)', e.category) and \
                    (not eid or eid == e.event) and (not user or user == e.user.lower()) and \
                    (not comp or comp == e.computer.lower()):
                v.select(r)
                return
        w2kui.msgbox(self, 'Search failed, %s of log reached' % ('end' if down else 'beginning'), 'Event Viewer', 'info')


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
                         'Event Viewer', 'question', ('_Yes', '_No')) == 0 and \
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
        __import__('ment2k_clip').copy(txt)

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
    def __init__(self, log, standalone=False, path=None, title=None):
        # standalone Event Viewer names its logs "Application Log", ...; Computer
        # Management uses the short names
        super().__init__(title or (LOGS[log][0] if standalone else LOGS[log][1]), 'eventlog-log', children=[], view=LogView, help_text=HELP)
        self.log = log
        self.path = path                    # a saved log (.evt)
        self.added = title is not None      # opened or made here: it can be renamed and taken away


def make_node(standalone=False):
    logs = [LogNode(k, standalone) for k in ('app', 'sec', 'sys')]
    n = mmc.Node('Event Viewer (Local)' if standalone else 'Event Viewer', 'eventvwr',
                 children=logs, view=LogsRootView, help_text=HELP)
    n.standalone = standalone
    return n


def is_audit(win, path):
    """Does the saved log hold audits (the Security log)?  None, with a message, when it cannot be read"""
    try:
        return any(r['type'].endswith('Audit') for r in evtfile.read(path))
    except (OSError, ValueError) as e:
        w2kui.msgbox(win, 'Unable to open archived event log file %s\n%s' % (path, e if isinstance(e, ValueError) else e.strerror), 'Event Viewer', 'error')
        return None


def main(*args):
    """eventvwr [/L:FILE.evt | FILE.evt]"""
    path = next((os.path.abspath(a[3:] if a.lower().startswith('/l:') else a) for a in args if a.lower().startswith('/l:') or os.path.isfile(a)), None)
    root = make_node(True)
    win = mmc.MMCWindow('Event Viewer', 'eventvwr', [root], show_tree=True, size=(640, 480),
                        help_text=HELP, show_desc=True)

    def saved():
        audit = is_audit(win, path)
        if audit is not None:
            win.add_node(root, LogNode('sec' if audit else 'app', path=path, title=os.path.splitext(os.path.basename(path))[0]))
    if path:
        GLib.idle_add(lambda: (saved(), False)[1])
    mmc.run_console(win)
