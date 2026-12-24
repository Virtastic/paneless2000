#!/usr/bin/python3 -I
"""Scheduled Tasks on systemd timers: the tasks the user made (user units ment2k-task-*) and, on request, the
system's own timers (read only). No GTK here. A task's settings are kept as JSON in the timer's [X-Ment2k]
section, which systemd ignores; the history is in ~/.local/share/ment2k/tasks/.

  schedtasks.py exec UNIT    what the service runs: checks the date rules systemd cannot express, starts the
                             program, records when it ran and its result
"""
import datetime as dt
import json
import os
import re
import shlex
import subprocess
import sys

DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
NTH = ['first', 'second', 'third', 'fourth', 'last']
PREFIX = 'ment2k-task-'
HOME = os.path.expanduser('~')
UNITS = os.path.join(os.environ.get('XDG_CONFIG_HOME') or HOME + '/.config', 'systemd/user')
STATE = os.path.join(os.environ.get('XDG_DATA_HOME') or HOME + '/.local/share', 'ment2k/tasks')
DEFAULTS = {'name': '', 'run': '', 'dir': '', 'comments': '', 'enabled': True, 'kind': 'daily', 'time': '09:00', 'start': '',
            'every': 1, 'weekdays': False, 'days': [], 'day': 1, 'nth': '', 'months': list(range(1, 13)), 'end': '',
            'delete': False, 'limit': 72 * 60, 'ac_only': True, 'creator': ''}


# ------------------------------------------------------------------------------------------- dates
def hm(t):
    h, m = t['time'].split(':')
    return dt.time(int(h), int(m))


def ftime(t):
    return '%d:%02d %s' % ((t.hour + 11) % 12 + 1, t.minute, 'AM' if t.hour < 12 else 'PM')


def fdate(d):
    return '%d/%d/%d' % (d.month, d.day, d.year)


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


def next_run(t, now=None):
    """datetime or None"""
    now = now or dt.datetime.now()
    if not t['enabled'] or t['kind'] in ('startup', 'logon'):
        return None
    d = max(now.date(), day(t['start']) or now.date())
    for _ in range(366 * 9):                    # 29 February comes within eight years
        if runs_on(t, d) and dt.datetime.combine(d, hm(t)) > now:
            return dt.datetime.combine(d, hm(t))
        if t['kind'] == 'once' or (t['end'] and d > day(t['end'])):
            return None
        d += dt.timedelta(1)
    return None


def text(t):
    """the Schedule column, in Windows 2000's words"""
    k, start = t['kind'], day(t['start'])
    if k == 'startup':
        return 'Run at system startup'
    if k == 'logon':
        return 'Run at user logon'
    at = 'At ' + ftime(hm(t))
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
            m = re.search(r'^\[X-Ment2k\]\nTask=(.*)$', f.read(), re.M)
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
        run = state.get(n + '.service', {}).get('ActiveState') in ('active', 'activating')
        t.status = 'Running' if run else 'Could not start' if h.get('failed') else ''
        t.result = '0x%x' % (h.get('result', 0) & 0xffffffff)
        if s['kind'] in ('startup', 'logon') and s['enabled']:
            t.next_text = text(s)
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


def save(spec, unit=None):
    """create or change a task -> (unit, error text)"""
    s = dict(DEFAULTS, **spec)
    unit = unit or unit_for(s['name'])
    esc = lambda v: re.sub(r'[\x00-\x1f\x7f]', ' ', v).replace('%', '%%')
    # user units start with the user's session: "computer starts" and "log on" are the same moment here
    when = 'OnStartupSec=20s' if s['kind'] in ('startup', 'logon') else 'OnCalendar=%s\nAccuracySec=1s' % calendar(s)
    try:
        os.makedirs(UNITS, exist_ok=True)
        write(os.path.join(UNITS, unit + '.service'),
              '# written by Scheduled Tasks\n[Unit]\nDescription=%s\n%s\n[Service]\nType=exec\n'
              'ExecStart=/usr/bin/python3 -I /usr/lib/ment2k/schedtasks.py exec %s\n%s' % (
                  esc(s['name']), 'ConditionACPower=true\n' if s['ac_only'] else '', unit,
                  'RuntimeMaxSec=%dmin\n' % s['limit'] if s['limit'] else ''))
        write(os.path.join(UNITS, unit + '.timer'),
              '# written by Scheduled Tasks\n[Unit]\nDescription=%s\n\n[Timer]\n%s\n\n[Install]\nWantedBy=timers.target\n\n'
              '[X-Ment2k]\nTask=%s\n' % (esc(s['name']), when, json.dumps(s)))
    except OSError as e:
        return unit, e.strerror or str(e)
    rc, _, err = ctl(True, 'daemon-reload')
    if rc == 0:
        ctl(True, 'disable', '--now', unit + '.timer')
        if s['enabled']:
            # a logon task starts at the next logon, not at once: enable without --now
            rc, _, err = ctl(True, 'enable', *([] if s['kind'] in ('startup', 'logon') else ['--now']), unit + '.timer')
    return unit, err if rc else ''


def run_now(t):
    rc, _, err = ctl(t.user, 'start', '--no-block', (t.unit if t.own else t.unit[:-6]) + '.service')
    return err if rc else ''


def end(t):
    rc, _, err = ctl(t.user, 'stop', (t.unit if t.own else t.unit[:-6]) + '.service')
    return err if rc else ''


def delete(t):
    if not t.own:
        return 'Access is denied.'
    ctl(True, 'disable', '--now', t.unit + '.timer')
    err = ''
    for p in (os.path.join(UNITS, t.unit + '.timer'), os.path.join(UNITS, t.unit + '.service'),
              os.path.join(STATE, t.unit + '.json')):
        try:
            os.unlink(p)
        except FileNotFoundError:
            pass
        except OSError as e:
            err = e.strerror or str(e)
    ctl(True, 'daemon-reload')
    return err


# ------------------------------------------------------------------------------------------- the service
def execute(unit):
    path = os.path.join(UNITS, unit + '.timer')
    s = spec_of(path)
    if not s:
        return 1
    now = dt.datetime.now()
    # started by the timer (systemd says so since v254; else assume it) on a day the rules leave out?
    by_timer = 'TRIGGER_UNIT' in os.environ
    if by_timer and s['kind'] not in ('startup', 'logon') and not runs_on(s, now.date()):
        return 0
    h = {'last': int(now.timestamp()), 'result': 0, 'failed': False}
    os.makedirs(STATE, exist_ok=True)
    state = os.path.join(STATE, unit + '.json')
    write(state, json.dumps(h))
    try:
        d = s['dir'] if s['dir'] and os.path.isdir(s['dir']) else HOME
        h['result'] = subprocess.run(shlex.split(s['run']), cwd=d, stdin=subprocess.DEVNULL).returncode
    except (OSError, ValueError) as e:
        h.update(result=0x80070002 if isinstance(e, FileNotFoundError) else 0x80070005, failed=True)
    if os.path.exists(path):
        write(state, json.dumps(h))
        if s['delete'] and s['kind'] not in ('startup', 'logon') and next_run(s) is None:
            t = Task(); t.unit = unit
            delete(t)
    return 1 if h['failed'] else 0


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'exec' and re.fullmatch(PREFIX + r'[a-z0-9-]+', sys.argv[2]):
        sys.exit(execute(sys.argv[2]))
    sys.exit(__doc__)
