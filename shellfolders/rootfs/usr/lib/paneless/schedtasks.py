#!/usr/bin/python3 -I
"""Scheduled Tasks on systemd timers: the tasks the user made (user units paneless-task-*) and, on request, the
system's own timers (read only). No GTK here. A task's settings are kept as JSON in the timer's [X-Paneless]
section, which systemd ignores; the history is in ~/.local/share/paneless/tasks/.

  schedtasks.py exec UNIT    what the service runs: checks the date rules systemd cannot express, starts the
                             program, records when it ran and its result
  schedtasks.py idle UNIT    runs from logon on for a task with a schedule "When idle": starts it when nobody has used the
                             keyboard or mouse for that long
  schedtasks.py away UNIT    cron, at the times of a task that has an account ('away'): runs it when its user is not logged on
  schedtasks.py boot UNIT    cron, when the computer starts: "When my computer starts" of a task that has an account
  schedtasks.py missed       from logon on, while "Notify Me of Missed Tasks" is on

A user's timers only run while the user is logged on. A task whose password was given and found right (it is not kept) also gets lines in
the user's own crontab: cron runs a user's jobs with nobody logged on, as that user, without any further right.

A task can have several schedules: the first one in the settings themselves, the others in 'more'. The log that Advanced > View Log
shows is SchedLgU.Txt beside the history, 32 KB at most, as in Windows 2000.
"""
import datetime as dt
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time

import paneless_region as region

DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
NTH = ['first', 'second', 'third', 'fourth', 'last']
PREFIX = 'paneless-task-'                                                        # Synchronization Manager's schedules are paneless-sync-N: run here, listed there
HOME = os.path.expanduser('~')
UNITS = os.path.join(os.environ.get('XDG_CONFIG_HOME') or HOME + '/.config', 'systemd/user')
STATE = os.path.join(os.environ.get('XDG_DATA_HOME') or HOME + '/.local/share', 'paneless/tasks')
DEFAULTS = {'name': '', 'run': '', 'dir': '', 'comments': '', 'enabled': True, 'kind': 'daily', 'time': '09:00', 'start': '',
            'every': 1, 'weekdays': False, 'days': [], 'day': 1, 'nth': '', 'months': list(range(1, 13)), 'end': '',
            'delete': False, 'limit': 72 * 60, 'ac_only': True, 'creator': '',
            'idle': 10, 'repeat': 0, 'span': 0, 'cut': False,       # When idle: minutes; every so many minutes, for how long, end it then
            'more': [], 'idle_only': False, 'idle_for': 10, 'idle_retry': 60, 'idle_stop': False, 'ac_stop': False, 'made': 0,
            'away': False, 'wake': False}                       # run whether or not the user is logged on; wake the computer
TRIGGER = ('kind', 'time', 'start', 'every', 'weekdays', 'days', 'day', 'nth', 'months', 'end', 'idle', 'repeat', 'span', 'cut')
EVENTS = ('startup', 'logon', 'idle')
IDLE = 'paneless-taskidle-'
LOG = os.path.join(STATE, 'SchedLgU.Txt')


def triggers(s):
    """all schedules of a task"""
    return [{k: s[k] for k in TRIGGER}] + [dict({k: DEFAULTS[k] for k in TRIGGER}, **t) for t in s.get('more') or ()]


def offsets(t):
    """the minutes after its start at which a trigger fires ("Repeat task")"""
    return range(0, max(1, t['span'] or 1), t['repeat']) if t['repeat'] else (0,)


# ------------------------------------------------------------------------------------------- dates
def hm(t):
    h, m = t['time'].split(':')
    return dt.time(int(h), int(m))


def ftime(t):
    return region.clock(dt.datetime.combine(dt.date.today(), t.time() if isinstance(t, dt.datetime) else t), False)


def fdate(d):
    return region.short_date(d)


def day(s):
    return dt.date.fromisoformat(s) if s else None


def month_day(t, y, m):
    """the date a monthly task runs in that month, or None"""
    last = (dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(1)).day
    if not t['nth']:
        return dt.date(y, m, t['day']) if t['day'] <= last else None
    wd = t['days'][0] if t['days'] else 0
    hits = [d for d in range(1, last + 1) if dt.date(y, m, d).weekday() == wd]
    return dt.date(y, m, hits[-1] if t['nth'] == 'last' else hits[NTH.index(t['nth'])])


def runs_on(t, d):
    """does the task run on date d?"""
    start, end = day(t['start']), day(t['end'])
    if (start and d < start) or (end and d > end):
        return False
    k, start = t['kind'], start or d
    if k == 'daily':
        return d.weekday() < 5 if t['weekdays'] else (d - start).days % t['every'] == 0
    if k == 'weekly':
        monday = lambda x: x - dt.timedelta(x.weekday())
        return d.weekday() in t['days'] and (monday(d) - monday(start)).days // 7 % t['every'] == 0
    if k == 'monthly':
        return d.month in t['months'] and month_day(t, d.year, d.month) == d
    if k == 'once':
        return d == start
    return False


def next_of(t, now):
    """when a trigger fires next: datetime or None"""
    if t['kind'] in EVENTS:
        return None
    off = offsets(t)
    d = max(now.date() - dt.timedelta(off[-1] // 1440 + 1), day(t['start']) or dt.date.min)
    for _ in range(366 * 9):                    # 29 February comes within eight years
        if runs_on(t, d):
            first = dt.datetime.combine(d, hm(t))
            if first + dt.timedelta(minutes=off[-1]) > now:
                return next(x for x in (first + dt.timedelta(minutes=o) for o in off) if x > now)
        if t['kind'] == 'once' and d >= (day(t['start']) or d) or (t['end'] and d > day(t['end'])):
            return None
        d += dt.timedelta(1)
    return None


def next_run(s, now=None):
    """datetime or None"""
    if not s['enabled']:
        return None
    now = now or dt.datetime.now()
    return min((x for x in (next_of(t, now) for t in triggers(s)) if x), default=None)


def text(t):
    """the Schedule column, in Windows 2000's words"""
    if t.get('more'):
        return 'Multiple schedule times'
    k, start = t['kind'], day(t['start'])
    if k == 'idle':
        return 'Run when idle'
    if k == 'startup':
        return 'Run at system startup'
    if k == 'logon':
        return 'Run at user logon'
    at = 'At ' + ftime(hm(t))
    if t.get('repeat'):
        n, u = (t['repeat'] // 60, 'hour(s)') if t['repeat'] % 60 == 0 else (t['repeat'], 'minute(s)')
        last = dt.datetime.combine(start or dt.date.today(), hm(t)) + dt.timedelta(minutes=t['span'])
        at = 'Every %d %s from %s ' % (n, u, ftime(hm(t))) + ('to %s' % ftime(last.time()) if t['span'] < 1440 else 'for %d hour(s)' % (t['span'] // 60))
    if k == 'once':
        return '%s on %s' % (at, fdate(start)) if start else at
    if k == 'daily':
        w = 'every %s of every week' % ', '.join(d[:3] for d in DAYS[:5]) if t['weekdays'] else \
            'every day' if t['every'] == 1 else 'every %d days' % t['every']
    elif k == 'weekly':
        names = ', '.join(DAYS[i][:3] for i in sorted(t['days']))
        w = 'every %s of every week' % names if t['every'] == 1 else 'every %s of every %d weeks' % (names, t['every'])
    else:
        ms = 'every month' if len(t['months']) == 12 else ', '.join(MONTHS[m - 1] for m in sorted(t['months']))
        w = 'on the %s %s of %s' % (t['nth'], DAYS[t['days'][0] if t['days'] else 0][:3], ms) if t['nth'] else \
            'on day %d of %s' % (t['day'], ms)
    return '%s %s' % (at, w) + (', starting %s' % fdate(start) if start else '') + \
        (' and ending %s' % fdate(day(t['end'])) if t['end'] else '')


def calendars(t):
    """OnCalendar= lines of a trigger; a repeated one gets a line for each time of day"""
    if not t['repeat']:
        return [calendar(t)]
    h = hm(t)
    mins = sorted({(h.hour * 60 + h.minute + o) % 1440 for o in offsets(t)})
    if h.hour * 60 + h.minute + offsets(t)[-1] < 1440:             # all on the day it starts
        return [calendar(dict(t, time='%02d:%02d' % divmod(m, 60))) for m in mins]
    return ['*-*-* %02d:%02d:00' % divmod(m, 60) for m in mins]


def calendar(t):
    """OnCalendar=, as narrow as systemd allows; runs_on() decides the rest when the task fires"""
    h, k = t['time'] + ':00', t['kind']
    if k == 'once':
        return '%s %s' % (t['start'], h)
    if k == 'weekly' or (k == 'daily' and t['weekdays']):
        return '%s *-*-* %s' % (','.join(DAYS[i][:3] for i in (sorted(t['days']) if k == 'weekly' else range(5))), h)
    if k == 'monthly':
        ms = '*' if len(t['months']) == 12 else ','.join('%02d' % m for m in sorted(t['months']))
        return '*-%s-%02d %s' % (ms, t['day'], h) if not t['nth'] else \
            '%s *-%s-* %s' % (DAYS[t['days'][0] if t['days'] else 0][:3], ms, h)
    return '*-*-* ' + h


# ------------------------------------------------------------------------------------------- systemd
def ctl(user, *a, timeout=15):
    try:
        p = subprocess.run(['systemctl'] + (['--user'] if user else []) + list(a), capture_output=True, text=True,
                           timeout=timeout, stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout, p.stderr.strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 127, '', str(e)


def show(user, units, props):
    if not units:
        return {}
    out = ctl(user, 'show', '--timestamp=unix', '-p', 'Id,' + props, *units)[1]
    rows = [dict(l.split('=', 1) for l in b.splitlines() if '=' in l) for b in out.split('\n\n') if b.strip()]
    return {r.get('Id'): r for r in rows}


def epoch(v):
    m = re.match(r'@(\d+)', v or '')
    return int(m.group(1)) if m else 0


class Task:
    """one row; spec is the settings dict of an own task, None for a system timer"""
    user = own = True
    spec = None
    unit = name = schedule = status = result = creator = next_text = last_text = path = ''
    next = last = 0

    def when(self, n, l, disabled=False):
        f = lambda e: '%s  %s' % (ftime(dt.datetime.fromtimestamp(e)), fdate(dt.datetime.fromtimestamp(e)))
        self.next, self.last = n, l
        self.next_text = 'Disabled' if disabled else f(n) if n else 'Never'
        self.last_text = f(l) if l else 'Never'


def spec_of(path):
    try:
        with open(path, encoding='utf-8') as f:
            m = re.search(r'^\[X-Paneless\]\nTask=(.*)$', f.read(), re.M)
        d = dict(DEFAULTS, **json.loads(m.group(1)))
        d['every'] = max(1, int(d['every']))
        d['time'] = '%02d:%02d' % tuple(int(x) for x in d['time'].split(':'))
        return d
    except (OSError, ValueError, AttributeError, TypeError):
        return None


def history(unit):
    try:
        with open(os.path.join(STATE, unit + '.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def alone(unit, h):
    """the process of a run that cron started, 0 when it has ended"""
    pid = h.get('pid', 0)
    try:
        with open('/proc/%d/environ' % pid, 'rb') as f:
            return pid if b'PANELESS_TASK=' + unit.encode() in f.read().split(b'\0') else 0
    except (OSError, TypeError):
        return 0


def missed(s, h, now=None):
    """when a run was due that did not take place (the computer was off, or the user was not logged on); None if there is none"""
    now = now or dt.datetime.now()
    since = max(s['made'], h.get('last', 0), h.get('checked', 0))
    n = next_run(s, dt.datetime.fromtimestamp(since)) if since else None
    return n if n and n < now - dt.timedelta(minutes=3) else None


def own_tasks():
    try:
        names = sorted(n[:-6] for n in os.listdir(UNITS) if n.startswith(PREFIX) and n.endswith('.timer'))
    except OSError:
        names = []
    specs = [(n, spec_of(os.path.join(UNITS, n + '.timer'))) for n in names]
    specs = [(n, s) for n, s in specs if s]
    state = show(True, [n + '.service' for n, _ in specs], 'ActiveState')
    out = []
    for n, s in specs:
        t, h = Task(), history(n)
        nx = next_run(s)
        t.unit, t.name, t.spec, t.schedule, t.creator = n, s['name'], s, text(s), s['creator']
        t.path = os.path.join(UNITS, n + '.timer')
        t.when(int(nx.timestamp()) if nx else 0, h.get('last', 0), not s['enabled'])
        run = state.get(n + '.service', {}).get('ActiveState') in ('active', 'activating') or bool(alone(n, h))
        t.status = 'Running' if run else 'Could not start' if h.get('failed') else ''
        t.result = '0x%x' % (h.get('result', 0) & 0xffffffff)
        if (h.get('missed') or missed(s, h)) and not run and s['enabled']:
            t.status = 'Missed'
        events = [k for k in triggers(s) if k['kind'] in EVENTS]
        if events and not nx and s['enabled']:
            t.next_text = text(events[0])
        out.append(t)
    return out


def sys_schedule(p):
    cal = [m.strip() for m in re.findall(r'OnCalendar=([^;]*)', p.get('TimersCalendar', ''))]
    if len(cal) > 1:
        return 'Multiple schedule times'
    if cal:
        m = re.match(r'(?:([A-Z][a-z]{2}) )?\*-\*-(\*|\d\d) (\d\d):(\d\d):\d\d$', cal[0])
        if m:
            at = 'At ' + ftime(dt.time(int(m.group(3)), int(m.group(4))))
            return at + (' every %s of every week' % m.group(1) if m.group(1) else ' every day' if m.group(2) == '*' else
                         ' on day %d of every month' % int(m.group(2)))
        return 'Multiple schedule times'
    mono = re.findall(r'(On\w+?)U?Sec=([^;]*)', p.get('TimersMonotonic', ''))
    rep = [v.strip() for k, v in mono if k in ('OnUnitActive', 'OnUnitInactive')]
    if rep:
        m = re.match(r'(\d+)(d|h|min)$', rep[0])
        return 'Every %s %s' % (m.group(1), {'d': 'day(s)', 'h': 'hour(s)', 'min': 'minute(s)'}[m.group(2)]) if m else 'Every ' + rep[0]
    return 'Run at system startup' if mono else 'Task not scheduled'


def system_tasks():
    out = []
    for user in (False, True):
        try:
            rows = json.loads(ctl(user, 'list-timers', '--all', '--no-pager', '-o', 'json')[1] or '[]')
        except ValueError:
            continue
        rows = {r['unit']: r for r in rows if r.get('unit') and not r['unit'].startswith(PREFIX)}
        tim = show(user, list(rows), 'Description,TimersCalendar,TimersMonotonic,FragmentPath')
        srv = show(user, [r['activates'] for r in rows.values() if r.get('activates')], 'ActiveState,ExecMainStatus')
        for u, r in rows.items():
            p, s, t = tim.get(u, {}), srv.get(r.get('activates'), {}), Task()
            t.unit, t.user, t.own, t.path, t.creator = u, user, False, p.get('FragmentPath', ''), 'SYSTEM'
            t.name, t.schedule = p.get('Description') or u, sys_schedule(p)
            t.when(int(r.get('next') or 0) // 10 ** 6, int(r.get('last') or 0) // 10 ** 6)
            t.status = 'Running' if s.get('ActiveState') in ('active', 'activating') else ''
            t.result = '0x%x' % (int(s.get('ExecMainStatus') or 0))
            out.append(t)
    return out


def tasks(everything=False):
    return own_tasks() + (system_tasks() if everything else [])


def find(user, unit):
    return next((t for t in tasks(not unit.startswith(PREFIX)) if t.unit == unit and t.user == user), None)


# ------------------------------------------------------------------------------------------- changes
BAD_NAME = '<>:/\\|'


def unit_for(name):
    base = PREFIX + (re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:40] or 'task')
    n, k = base, 1
    while os.path.exists(os.path.join(UNITS, n + '.timer')):
        k += 1
        n = '%s-%d' % (base, k)
    return n


def write(path, data):
    tmp = path + '.new'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(data)
    os.replace(tmp, path)


def at_logon(s, t):
    """does this trigger fire at the logon?  "When my computer starts" does, too, for a task without an account"""
    return t['kind'] == 'logon' or t['kind'] == 'startup' and not s['away']


def cron_end(unit):
    return ' %s >/dev/null 2>&1' % unit


def cron_lines(unit, s):
    """the lines of a task in the user's crontab: the times of day; due() decides about the day"""
    if not (s['away'] and s['enabled']):
        return []
    hours = {}
    for t in triggers(s):
        if t['kind'] not in EVENTS:
            h = hm(t)
            for o in offsets(t):
                m = (h.hour * 60 + h.minute + o) % 1440
                hours.setdefault(m // 60, set()).add(m % 60)
    same = {}
    for h, ms in hours.items():
        same.setdefault(tuple(sorted(ms)), []).append(h)
    end = ' /usr/bin/python3 -I /usr/lib/paneless/schedtasks.py %s' + cron_end(unit)
    words = lambda xs, n: '*' if len(xs) == n else ','.join(map(str, sorted(xs)))
    return ['%s %s * * *' % (words(ms, 60), words(hs, 24)) + end % 'away' for ms, hs in sorted(same.items())] + \
        (['@reboot' + end % 'boot'] if any(t['kind'] == 'startup' for t in triggers(s)) else [])


def cron(end, new):
    """these lines into the user's crontab, for the ones that end so; every other line stays as it is -> error text. Also for perflogd.py"""
    env = dict(os.environ, LC_ALL='C')
    try:
        p = subprocess.run(['crontab', '-l'], capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env, timeout=15)
        if p.returncode and 'no crontab for' not in p.stderr:
            return p.stderr.strip() if new else ''
        old = p.stdout.splitlines() if not p.returncode else []
        keep = [l for l in old if not l.endswith(end)]
        if keep + new == old:
            return ''
        p = subprocess.run(['crontab', '-'] if keep + new else ['crontab', '-r'], input=''.join(l + '\n' for l in keep + new), capture_output=True, text=True,
                           env=env, timeout=15)
        return p.stderr.strip() or 'Access is denied.' if p.returncode else ''
    except (OSError, subprocess.SubprocessError) as e:
        return str(e) if new else ''


def password_ok(pw):
    """is it the logon password of this user?  Asked the way a screen saver does; it is not kept"""
    import pwd
    try:
        return subprocess.run(['/usr/sbin/unix_chkpwd', pwd.getpwuid(os.getuid()).pw_name, 'nullok'], input=pw.encode() + b'\0', capture_output=True,
                              timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def save(spec, unit=None):
    """create or change a task -> (unit, error text)"""
    s = dict(DEFAULTS, **spec)
    s['made'] = int(time.time())
    unit = unit or unit_for(s['name'])
    esc = lambda v: re.sub(r'[\x00-\x1f\x7f]', ' ', v).replace('%', '%%')
    ts = triggers(s)
    idle = [t['idle'] for t in ts if t['kind'] == 'idle']
    when = ['OnCalendar=' + c for t in ts if t['kind'] not in EVENTS for c in calendars(t)]
    if any(at_logon(s, t) for t in ts):       # user units start with the user's session
        when.insert(0, 'OnStartupSec=20s')
    if s['wake'] and len(when) > sum(w.startswith('OnStartup') for w in when):
        when.append('WakeSystem=true')
    watcher = os.path.join(UNITS, IDLE + unit[len(PREFIX):] + '.service')
    try:
        os.makedirs(UNITS, exist_ok=True)
        write(os.path.join(UNITS, unit + '.service'),
              '# written by Scheduled Tasks\n[Unit]\nDescription=%s\n\n[Service]\nType=exec\n'
              'ExecStart=/usr/bin/python3 -I /usr/lib/paneless/schedtasks.py exec %s\n' % (esc(s['name']), unit))
        write(os.path.join(UNITS, unit + '.timer'),
              '# written by Scheduled Tasks\n[Unit]\nDescription=%s\n\n[Timer]\n%s\n\n[Install]\nWantedBy=timers.target\n\n'
              '[X-Paneless]\nTask=%s\n' % (esc(s['name']), '\n'.join(when + ['AccuracySec=1s'] if when else ['OnCalendar=1970-01-01']), json.dumps(s)))
        if idle:
            write(watcher, '# written by Scheduled Tasks\n[Unit]\nDescription=%s (when idle)\nPartOf=graphical-session.target\n\n[Service]\nType=exec\n'
                  'ExecStart=/usr/bin/python3 -I /usr/lib/paneless/schedtasks.py idle %s\nRestart=on-failure\nRestartSec=30\n\n'
                  '[Install]\nWantedBy=default.target\n' % (esc(s['name']), unit))
    except OSError as e:
        return unit, e.strerror or str(e)
    if os.path.exists(watcher) and not (idle and s['enabled']):
        ctl(True, 'disable', '--now', os.path.basename(watcher))
        if not idle:
            os.unlink(watcher)
    rc, _, err = ctl(True, 'daemon-reload')
    if rc == 0:
        ctl(True, 'disable', '--now', unit + '.timer')
        if s['enabled']:                    # a logon task starts at the next logon, not at once: execute() sees that it is newer than the logon
            rc, _, err = ctl(True, 'enable', '--now', unit + '.timer')
            if idle and rc == 0:
                ctl(True, 'enable', os.path.basename(watcher))
                rc, _, err = ctl(True, 'restart', os.path.basename(watcher))
    bad = cron(cron_end(unit), cron_lines(unit, s))
    return unit, err if rc else bad


def run_now(t):
    rc, _, err = ctl(t.user, 'start', '--no-block', (t.unit if t.own else t.unit[:-6]) + '.service')
    return err if rc else ''


def end(t):
    pid = alone(t.unit, history(t.unit)) if t.own else 0
    if pid:                                   # execute() is waiting for it and writes down how it ended
        try:
            os.killpg(pid, signal.SIGTERM)
            return ''
        except OSError as e:
            return e.strerror or str(e)
    rc, _, err = ctl(t.user, 'stop', (t.unit if t.own else t.unit[:-6]) + '.service')
    return err if rc else ''


def delete(t):
    if not t.own:
        return 'Access is denied.'
    ctl(True, 'disable', '--now', t.unit + '.timer')
    watcher = os.path.join(UNITS, IDLE + t.unit[len(PREFIX):] + '.service')
    if os.path.exists(watcher):
        ctl(True, 'disable', '--now', os.path.basename(watcher))
    err = cron(cron_end(t.unit), [])
    for p in (os.path.join(UNITS, 'timers.target.wants', t.unit + '.timer'), os.path.join(UNITS, t.unit + '.timer'), os.path.join(UNITS, t.unit + '.service'), watcher,
              os.path.join(STATE, t.unit + '.json')):
        try:
            os.unlink(p)
        except FileNotFoundError:
            pass
        except OSError as e:
            err = e.strerror or str(e)
    ctl(True, 'daemon-reload')
    return err


def rename(t, name):
    """a new name for an own task -> error text"""
    name = name.strip()
    if not t.own:
        return 'Access is denied.'
    if not name or any(c in BAD_NAME for c in name):
        return 'The task name may not contain the characters <, >, :, /, \\, or |.'
    if any(o.name.casefold() == name.casefold() and o.unit != t.unit for o in own_tasks()):
        return 'A task with the name %s already exists.' % name
    return save(dict(t.spec, name=name), t.unit)[1]


# ------------------------------------------------------------------------------------------- the scheduler as a whole
SERVICE = os.path.join(STATE, 'service')         # 'stopped' (until it is started again) or 'paused N' (N = this logon)


def session_start():
    """when this user's services started, seconds since 1970"""
    return epoch(ctl(True, 'show', '--timestamp=unix', '-p', 'UserspaceTimestamp')[1].partition('=')[2].strip())


def service():
    """'running', 'stopped' or 'paused'"""
    try:
        with open(SERVICE, encoding='utf-8') as f:
            w = f.read().split()
    except OSError:
        return 'running'
    if w[:1] == ['paused']:
        return 'paused' if w[1:] == [str(session_start())] else 'running'
    return 'stopped' if w == ['stopped'] else 'running'


def set_service(state):
    old = service()
    try:
        os.makedirs(STATE, exist_ok=True)
        write(SERVICE, 'paused %d' % session_start() if state == 'paused' else state)
    except OSError as e:
        return e.strerror or str(e)
    now = dt.datetime.now()
    word = {'stopped': 'Exited', 'paused': 'Paused'}.get(state, 'Continued' if old == 'paused' else 'Started')
    note('"Task Scheduler Service"\n\t%s at %s %s\n' % (word, fdate(now), stamp(now)))
    return ''


MARK = '[ ***** Most recent entry is above this line ***** ]\n\n'


def stamp(t):
    return '%d:%02d:%02d %s' % ((t.hour + 11) % 12 + 1, t.minute, t.second, 'AM' if t.hour < 12 else 'PM')


def note(entry):
    """add to SchedLgU.Txt; when it is full, the oldest lines go"""
    try:
        with open(LOG, encoding='utf-8', newline='') as f:
            old = f.read().replace('\r\n', '\n').replace(MARK, '')
    except OSError:
        old = ''
    new = old + entry
    while len(new) + new.count('\n') > 32000:
        new = new[new.index('\n"', 1) + 1:] if '\n"' in new[1:] else new[-32000:]
    try:
        os.makedirs(STATE, exist_ok=True)
        write(LOG, (new + MARK).replace('\n', '\r\n'))
    except OSError:
        pass


# ------------------------------------------------------------------------------------------- the service
def idle_seconds():
    """how long nobody has used keyboard or mouse; None = cannot be known"""
    import ctypes
    import ctypes.util

    class Info(ctypes.Structure):
        _fields_ = [('window', ctypes.c_ulong), ('state', ctypes.c_int), ('kind', ctypes.c_int), ('since', ctypes.c_ulong),
                    ('idle', ctypes.c_ulong), ('mask', ctypes.c_ulong)]
    if not hasattr(idle_seconds, 'd'):
        try:
            x, xss = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXss.so.1')
        except OSError:
            return None
        x.XOpenDisplay.restype = xss.XScreenSaverAllocInfo.restype = ctypes.c_void_p
        x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x.XDefaultRootWindow.restype = ctypes.c_ulong
        xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p]
        d = x.XOpenDisplay(None)
        if not d:
            return None
        idle_seconds.d, idle_seconds.root, idle_seconds.xss, idle_seconds.info = d, x.XDefaultRootWindow(d), xss, Info()
    if not idle_seconds.xss.XScreenSaverQueryInfo(idle_seconds.d, idle_seconds.root, ctypes.byref(idle_seconds.info)):
        return None
    return idle_seconds.info.idle / 1000


def on_battery():
    """True only when there is a power supply and it is out"""
    base, seen = '/sys/class/power_supply', []
    try:
        for n in os.listdir(base):
            with open(os.path.join(base, n, 'type')) as f:
                kind = f.read().strip()
            if kind in ('Mains', 'USB') and os.path.exists(os.path.join(base, n, 'online')):
                with open(os.path.join(base, n, 'online')) as f:
                    seen.append(f.read().strip() != '0')
    except OSError:
        pass
    return bool(seen) and not any(seen)


def wait_idle(need, wait):
    """True once the computer has been idle for `need` seconds, False when that does not happen within `wait` seconds"""
    end = time.monotonic() + wait
    while True:
        idle = idle_seconds()
        if idle is None or idle >= need:
            return idle is not None
        if time.monotonic() >= end:
            return False
        time.sleep(max(1, min(need - idle, end - time.monotonic()) + .2))


def watch_idle(unit):
    """the watcher of a task with a schedule "When idle": sleeps nearly all the time"""
    s = spec_of(os.path.join(UNITS, unit + '.timer'))
    needs = [max(1, t['idle']) * 60 for t in triggers(s) if t['kind'] == 'idle'] if s else []
    if not needs:
        return 0
    need = min(needs)
    while True:
        idle = idle_seconds()
        if idle is None:
            return 1                          # no screen yet: systemd tries again
        if idle < need:
            time.sleep(need - idle + .2)
            continue
        if service() == 'running':
            ctl(True, 'start', '--no-block', unit + '.service')
        while (idle_seconds() or 0) >= need:      # once for each time the computer is idle
            time.sleep(20)


def due(s, now):
    """did one of the schedules bring the task here? (None, or the minutes after which "stop it at this time" ends it)"""
    mixed = any(at_logon(s, t) for t in triggers(s))
    for t in triggers(s):
        if at_logon(s, t):
            began = session_start()
            if began > s['made'] and now.timestamp() - began < 180:
                return 0
        elif t['kind'] not in EVENTS:
            for o in offsets(t):
                at = now - dt.timedelta(minutes=o)
                late = (at - dt.datetime.combine(at.date(), hm(t))).total_seconds()     # after a sleep a task may come late
                if runs_on(t, at.date()) and 0 <= late < (55 if t['repeat'] else 600 if mixed else 86400):
                    return max(1, t['span'] - o) if t['repeat'] and t['cut'] else 0
    return None


def from_cron(unit, boot):
    """a task that has an account, started by cron"""
    s = spec_of(os.path.join(UNITS, unit + '.timer'))
    if not s or not s['away'] or not s['enabled']:
        return 0
    os.environ.setdefault('XDG_RUNTIME_DIR', '/run/user/%d' % os.getuid())
    if not boot:
        p = show(True, [unit + '.timer'], 'ActiveState,ActiveEnterTimestamp').get(unit + '.timer', {})
        if p.get('ActiveState') == 'active' and epoch(p.get('ActiveEnterTimestamp')) < time.time() // 60 * 60:
            return 0                          # the user is logged on: the timer runs it, in the user's session
    elif not any(t['kind'] == 'startup' for t in triggers(s)):
        return 0
    return execute(unit, 'boot' if boot else 'away')


NOTIFY = 'paneless-taskmissed.service'


def notify(on=None):
    """Notify Me of Missed Tasks: is it on / switch it -> error text"""
    path = os.path.join(UNITS, NOTIFY)
    if on is None:
        return os.path.exists(path)
    try:
        if on:
            os.makedirs(UNITS, exist_ok=True)
            write(path, '# written by Scheduled Tasks\n[Unit]\nDescription=Notify of missed tasks\n\n[Service]\nType=exec\n'
                  'ExecStart=/usr/bin/python3 -I /usr/lib/paneless/schedtasks.py missed\nRestart=on-failure\nRestartSec=15\n\n[Install]\nWantedBy=default.target\n')
            ctl(True, 'daemon-reload')
            rc, _, err = ctl(True, 'enable', NOTIFY)
            return err if rc else ''
        ctl(True, 'disable', NOTIFY)
        os.unlink(path)
        ctl(True, 'daemon-reload')
    except OSError as e:
        return e.strerror or str(e)
    return ''


def tell_missed():
    """once after each logon, about the runs missed since it was last told"""
    if idle_seconds() is None:
        return 1                              # no screen yet: systemd tries again
    told = os.path.join(STATE, 'told')
    try:
        with open(told, encoding='utf-8') as f:
            before = int(f.read())
    except (OSError, ValueError):
        before = 0
    now = int(time.time()) - 30                   # a run due within the last seconds may just be starting: that one is for the next time
    until = dt.datetime.fromtimestamp(now) + dt.timedelta(minutes=3)      # without the three minutes that missed() waits
    runs = [missed(t.spec, history(t.unit), until) for t in own_tasks() if t.spec['enabled']]
    os.makedirs(STATE, exist_ok=True)
    write(told, str(now))
    if any(r and r.timestamp() > before for r in runs):
        subprocess.run(['paneless-cpl2', 'taskmissed'], stdin=subprocess.DEVNULL)
    return 0


def execute(unit, how=''):
    path = os.path.join(UNITS, unit + '.timer')
    s = spec_of(path)
    if not s:
        return 1
    now = dt.datetime.now()
    # started by the timer (systemd says so since v254; else assume it) on a day the rules leave out?
    by_timer, cut = bool(how) or 'TRIGGER_UNIT' in os.environ, 0
    try:
        prog = os.path.basename(shlex.split(s['run'])[0])
    except (ValueError, IndexError):
        prog = s['run']
    head = '"%s.job" (%s)' % (s['name'], prog)
    state = os.path.join(STATE, unit + '.json')
    os.makedirs(STATE, exist_ok=True)

    def skip(why):
        note('%s %s %s ** WARNING **\n\t%s.\n' % (head, fdate(now), stamp(now), why))
        write(state, json.dumps(dict(history(unit), missed=True, checked=int(now.timestamp()))))
        return 0
    if by_timer:
        cut = 0 if how == 'boot' else due(s, now)
        if cut is None or service() != 'running':
            return 0
        if s['ac_only'] and on_battery():
            return skip('The scheduled run was not started because the system was running on batteries')
        if s['idle_only'] and not how and not wait_idle(max(1, s['idle_for']) * 60, s['idle_retry'] * 60):
            return skip('The run was not started because the system was not idle')
        now = dt.datetime.now()
    h = {'last': int(now.timestamp()), 'result': 0, 'failed': False}
    write(state, json.dumps(h))
    note('%s\n\tStarted %s %s\n' % (head, fdate(now), stamp(now)))
    why = ''
    try:
        d = s['dir'] if s['dir'] and os.path.isdir(s['dir']) else HOME
        p = subprocess.Popen(shlex.split(s['run']), cwd=d, stdin=subprocess.DEVNULL, start_new_session=True, env=dict(os.environ, PANELESS_TASK=unit))
        if how:
            write(state, json.dumps(dict(h, pid=p.pid)))
        ends = [(time.monotonic() + m * 60, w) for m, w in ((s['limit'], 'The task was forced to close since its execution time exceeded the configured maximum'),
                                                          (cut, 'The task was terminated')) if m]
        idle = 0
        while not why:
            step = min([e - time.monotonic() for e, _w in ends] + ([5] if s['idle_stop'] or s['ac_stop'] else []), default=None)
            try:
                h['result'] = p.wait(None if step is None else max(.1, step))
                break
            except subprocess.TimeoutExpired:
                pass
            why = next((w for e, w in ends if time.monotonic() >= e), '')
            new = idle_seconds() if s['idle_stop'] else None
            if new is not None and new < idle or s['ac_stop'] and on_battery():
                why = 'The task was terminated. This action was initiated either by an administrator or by the Task Scheduler service ' \
                      '(because, for example, the computer is now non idle)'
            idle = new or 0
        if why:
            for sig, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
                try:
                    os.killpg(p.pid, sig)
                    p.wait(wait)
                    break
                except ProcessLookupError:
                    break
                except subprocess.TimeoutExpired:
                    pass
            h['result'] = 0x80041306
    except (OSError, ValueError) as e:
        h.update(result=0x80070002 if isinstance(e, FileNotFoundError) else 0x80070005, failed=True)
    now = dt.datetime.now()
    if h['failed']:
        note('%s %s %s ** ERROR **\n\tUnable to start task.\n\tThe specific error is:\n\t0x%08x: %s\n\tTry using the Task page Browse button to '
             'locate the application.\n' % (head, fdate(now), stamp(now), h['result'],
                                             'The system cannot find the file specified.' if h['result'] == 0x80070002 else 'Access is denied.'))
    else:
        note('%s\n\tFinished %s %s\n\tResult: %s.\n' % (head, fdate(now), stamp(now),
                                                       why or 'The task completed with an exit code of (%x)' % (h['result'] & 0xffffffff)))
    if os.path.exists(path):
        write(state, json.dumps(h))
        if s['delete'] and not any(t['kind'] in EVENTS for t in triggers(s)) and next_run(s) is None:
            t = Task(); t.unit = unit
            delete(t)
    return 1 if h['failed'] else 0


if __name__ == '__main__':
    WORDS = {'exec': execute, 'idle': watch_idle, 'away': lambda u: from_cron(u, False), 'boot': lambda u: from_cron(u, True)}
    if sys.argv[1:] == ['missed']:
        sys.exit(tell_missed())
    if len(sys.argv) == 3 and sys.argv[1] in WORDS and re.fullmatch(r'paneless-(task|sync)-[a-z0-9-]+', sys.argv[2]):
        sys.exit(WORDS[sys.argv[1]](sys.argv[2]))
    sys.exit(__doc__)
