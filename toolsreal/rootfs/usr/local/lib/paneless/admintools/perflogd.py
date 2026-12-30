#!/usr/bin/python3
"""Performance Logs and Alerts: the settings store and the program that records.

  perflogd.py run NAME          record the counter log / watch the alert NAME until it is stopped (runs as the user's
                                systemd service paneless-perflog-NAME.service, started and stopped by the console)
  perflogd.py resume NAME       the same from cron: a log that was not stopped goes on after a logoff, a restart or a power failure
  perflogd.py message TEXT      the message box of an alert

A started log leaves NAME.on ({"file", "until"}) beside its settings until it is stopped or ends by itself, and a line in the user's crontab.
cron asks every minute whether NAME.lock is free (flock, no Python) and then goes on with it; so there is never a second one.
"""
import csv
import fcntl
import io
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfdata  # noqa: E402

STORE = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless', 'perflogs')
FOLDER = os.path.expanduser('~/PerfLogs')
SUFFIXES = {'nnnnnn': None, 'mmddhh': '%m%d%H', 'mmddhhmm': '%m%d%H%M', 'yyyyddd': '%Y%j', 'yyyymm': '%Y%m', 'yyyymmdd': '%Y%m%d',
            'yyyymmddhh': '%Y%m%d%H'}
UNITS = {'seconds': 1, 'minutes': 60, 'hours': 3600, 'days': 86400}
SAMPLE = {'kind': 'counter', 'name': 'System Overview', 'comment': 'This sample log provides an overview of system performance.',
          'counters': ['\\Processor(_Total)\\% Processor Time', '\\Memory\\Pages/sec', '\\PhysicalDisk(_Total)\\Avg. Disk Queue Length'],
          'file': 'System_Overview', 'suffix': '', 'sample': True}
DEFAULTS = {'kind': 'counter', 'name': '', 'comment': '', 'counters': [], 'interval': 15, 'unit': 'seconds', 'folder': FOLDER, 'file': '',
            'suffix': 'nnnnnn', 'serial': 1, 'type': 'csv', 'limit_kb': 0, 'stop_after': 0, 'stop_unit': 'days', 'log_event': True,
            'message': False, 'message_to': '', 'start_log': '', 'run': '', 'run_args': True, 'sample': False}


def slug(name):
    return re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_')[:60] or 'log'


def path_of(name):
    return os.path.join(STORE, slug(name) + '.json')


def clean(d):
    """Only known keys of the right type: the file belongs to the user and may have been edited."""
    out = dict(DEFAULTS)
    for k, v in d.items():
        if k in out and isinstance(v, (int, float) if type(out[k]) in (int, bool) else type(out[k])):
            out[k] = v
    out['interval'] = min(3888000, max(1, int(out['interval'])))
    if out['unit'] not in UNITS:
        out['unit'] = 'seconds'
    if out['type'] not in ('csv', 'tsv'):
        out['type'] = 'csv'
    return out


def load_all():
    if not os.path.isdir(STORE):
        os.makedirs(STORE, exist_ok=True)
        save(clean(SAMPLE))
    out = []
    for f in sorted(os.listdir(STORE)):
        if f.endswith('.json'):
            try:
                with open(os.path.join(STORE, f), encoding='utf-8') as fh:
                    d = clean(json.load(fh))
            except (OSError, ValueError, AttributeError):
                continue
            if d['name']:
                out.append(d)
    return out


def load(name):
    return next((d for d in load_all() if slug(d['name']) == slug(name)), None)


def save(d, path=None):
    os.makedirs(STORE, exist_ok=True)
    p = path or path_of(d['name'])
    with open(p + '.new', 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(p + '.new', p)


def delete(d):
    os.unlink(path_of(d['name']))
    for end in ('.on', '.lock'):
        try:
            os.unlink(mark(d['name'], end))
        except FileNotFoundError:
            pass


def mark(name, end):
    return os.path.join(STORE, slug(name) + end)


def state(name):
    """what a log that has been started has to go on with, None when it is stopped"""
    try:
        with open(mark(name, '.on'), encoding='utf-8') as f:
            s = json.load(f)
        return {'file': str(s['file']), 'until': float(s['until'])}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def owner(name):
    """the process that records now, 0 for none"""
    try:
        with open(mark(name, '.lock'), encoding='utf-8') as f:
            try:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
                return 0
            except OSError:
                return int(f.read() or 1)
    except (OSError, ValueError):
        return 0


def cron(d, on):
    sys.path.append('/usr/lib/paneless')
    try:
        import schedtasks
    finally:
        sys.path.pop()
    end = ' resume %s >/dev/null 2>&1' % slug(d['name'])
    return schedtasks.cron(end, ['* * * * * /usr/bin/flock -n %s /usr/bin/python3 -I %s%s' % (
        shlex.quote(mark(d['name'], '.lock')).replace('%', '\\%'), os.path.abspath(__file__), end)] if on else [])


def over(d):
    """not to go on any more: stopped by the user, or it came to its end"""
    try:
        os.unlink(mark(d['name'], '.on'))
    except FileNotFoundError:
        pass
    cron(d, False)


def seconds(d):
    return d['interval'] * UNITS[d['unit']]


def logfile(d):
    n = d['file'] or slug(d['name'])
    s = d['suffix']
    if s == 'nnnnnn':
        n += '_%06d' % d['serial']
    elif s in SUFFIXES:
        n += '_' + time.strftime(SUFFIXES[s])
    return os.path.join(os.path.expanduser(d['folder']), n + '.' + d['type'])


# ------------------------------------------------------------------ the service
def unit(d):
    return 'paneless-perflog-%s.service' % slug(d['name'])


def _sys(*a):
    try:
        return subprocess.run(['systemctl', '--user'] + list(a), capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as e:
        return subprocess.CompletedProcess(a, 1, '', str(e))


def running(logs):
    """Names of the logs that are recording now."""
    if not logs:
        return set()
    r = _sys('is-active', *[unit(d) for d in logs]).stdout.split()
    return {d['name'] for d, s in zip(logs, r) if s in ('active', 'activating')} | {d['name'] for d in logs if owner(d['name'])}


def start(d):
    """'' or an error text."""
    if not d['counters']:
        return 'You must add at least one counter to monitor.'
    if d['kind'] == 'counter':
        try:
            os.makedirs(os.path.dirname(logfile(d)), exist_ok=True)
        except OSError:
            return "Folder '%s' cannot be created. Use the Log Files tab to select or create another log file folder." % d['folder']
    _sys('reset-failed', unit(d))
    try:
        save({'file': '', 'until': time.time() + d['stop_after'] * UNITS.get(d['stop_unit'], 86400) if d['kind'] == 'counter' and d['stop_after'] else 0},
             mark(d['name'], '.on'))
    except OSError as e:
        return e.strerror
    env = ['--setenv=%s=%s' % (k, os.environ[k]) for k in ('DISPLAY', 'XAUTHORITY', 'GTK_THEME', 'GTK3_MODULES', 'GTK_MODULES') if os.environ.get(k)]
    try:
        r = subprocess.run(['systemd-run', '--user', '--quiet', '--collect', '--unit=' + unit(d), '--description=Performance log: ' + d['name'],
                            '--property=Nice=5'] + env + ['/usr/bin/flock', '-n', mark(d['name'], '.lock'), sys.executable or '/usr/bin/python3', os.path.abspath(__file__), 'run', slug(d['name'])],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as e:
        over(d)
        return str(e)
    if r.returncode:
        over(d)
        return r.stderr.strip() or 'The log could not be started.'
    return cron(d, True)


def stop(d):
    over(d)                                  # first: cron must not start it again
    if _sys('is-active', unit(d)).stdout.strip() in ('active', 'activating'):
        _sys('stop', unit(d))
    for _ in range(30):
        pid = owner(d['name'])
        if not pid:
            return ''
        try:
            with open('/proc/%d/cmdline' % pid, 'rb') as f:
                ours = b'perflogd.py' in f.read()
            if ours:
                os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
        time.sleep(.1)
    return 'The log could not be stopped.'


# ------------------------------------------------------------------ recording
def counters_of(d):
    out = []
    for c in d['counters']:
        p, limit = (c.get('path', ''), c) if isinstance(c, dict) else (c, None)
        try:
            out.append((perfdata.parse(re.sub(r'^\\\\[^\\]+', '', p)), limit))
        except ValueError:
            print('This computer has no counter %s' % p, file=sys.stderr)
    return out


def stamp():
    t = time.time()
    return time.strftime('%m/%d/%Y %H:%M:%S', time.localtime(t)) + '.%03d' % (t % 1 * 1000)


def go_on(fn, header, d):
    """the file of a log that was interrupted, open at its end; None when it cannot go on in that file"""
    try:
        f = open(fn, 'r+', newline='', encoding='utf-8')
    except OSError:
        return None
    if f.readline() != header:
        f.close()
        return None
    f.seek(0, os.SEEK_END)
    end = f.tell()
    with open(fn, 'rb') as g:                # a power failure may have cut the last line
        g.seek(max(0, end - 65536))
        tail = g.read()
    cut = tail.rfind(b'\r\n')
    f.seek(end - len(tail) + cut + 2 if cut >= 0 else end)
    f.truncate()
    return f


def record(d, resume=False):
    cs = [c for c, _l in counters_of(d)]
    if not cs:
        return 1
    head = io.StringIO()
    csv.writer(head, delimiter='\t' if d['type'] == 'tsv' else ',', quoting=csv.QUOTE_ALL, lineterminator='\r\n').writerow(
        ['(PDH-%s 4.0) (%s)(%d)' % (d['type'].upper(), time.tzname[0], time.timezone // 60)] + [c.path() for c in cs])
    st = state(d['name']) or {'file': '', 'until': 0}
    f = go_on(st['file'], head.getvalue(), d) if resume and st['file'] else None
    fn = st['file'] if f else logfile(d)
    if resume and not f and d['suffix'] != 'nnnnnn' and os.path.exists(fn):      # never over what is there
        fn = '%s_%d%s' % (os.path.splitext(fn)[0], time.time(), os.path.splitext(fn)[1])
    if not f and d['suffix'] == 'nnnnnn':
        while os.path.exists(fn):
            d['serial'] += 1
            fn = logfile(d)
        save(dict(d, serial=d['serial'] + 1))
    end = st['until']
    src, gap = perfdata.sources_of(cs), seconds(d)
    if not f:
        f = open(fn, 'w', newline='', encoding='utf-8')
        f.write(head.getvalue())
        f.flush()
        save(dict(st, file=fn), mark(d['name'], '.on'))
    with f:
        w = csv.writer(f, delimiter='\t' if d['type'] == 'tsv' else ',', quoting=csv.QUOTE_ALL, lineterminator='\r\n')
        a, nxt = perfdata.take(src), time.monotonic() + min(gap, 1)
        while not (d['limit_kb'] and f.tell() >= d['limit_kb'] * 1024):
            time.sleep(max(0.0, min(nxt - time.monotonic(), end - time.time()) if end else nxt - time.monotonic()))
            if end and time.time() >= end:
                break
            b = perfdata.take(src)
            v = [c.value(a, b) for c in cs]
            w.writerow([stamp()] + [' ' if x is None else '%.17g' % x for x in v])
            f.flush()
            a, nxt = b, nxt + gap
            if shutil.disk_usage(os.path.dirname(fn)).free < 200 << 20:            # it may run for months: Windows needs the rest of the drive
                subprocess.run(['logger', '-t', 'SysmonLog', '-p', 'user.warning', '--', 'The log %s was stopped: there is not enough space on the disk.'
                                % d['name']], stdin=subprocess.DEVNULL)
                break
    over(d)
    return 0


def watch(d):
    cs = counters_of(d)
    if not cs:
        return 1
    src, gap = perfdata.sources_of([c for c, _l in cs]), seconds(d)
    a, nxt = perfdata.take(src), time.monotonic() + min(gap, 1)
    while True:
        time.sleep(max(0.0, nxt - time.monotonic()))
        b = perfdata.take(src)
        for c, l in cs:
            v = c.value(a, b)
            if v is None or not isinstance(l, dict):
                continue
            over = l.get('over', True)
            limit = float(l.get('limit', 0))
            if v > limit if over else v < limit:
                trip(d, c, v, over, limit)
        a, nxt = b, max(nxt + gap, time.monotonic())


def screen():
    """the environment of the user's desktop: a log that cron went on with has none of its own; None when the user is not logged on"""
    if os.environ.get('DISPLAY'):
        return dict(os.environ)
    os.environ.setdefault('XDG_RUNTIME_DIR', '/run/user/%d' % os.getuid())
    if _sys('is-active', 'graphical-session.target').stdout.strip() != 'active':
        return None
    r = _sys('show-environment', '--output=json').stdout
    try:
        e = json.loads(r)
    except ValueError:
        return None
    return dict(os.environ, **{k: v for k, v in e.items() if isinstance(v, str)}) if e.get('DISPLAY') else None


def trip(d, c, v, over, limit):
    text = ('Counter: %s has tripped its alert threshold.  The counter value of %.3f is %s the limit value of %.3f.'
            % (c.path(), v, 'over' if over else 'under', limit))
    quiet = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
    if d['log_event']:
        subprocess.run(['logger', '-t', 'SysmonLog', '-p', 'user.notice', '--', text], **quiet)
    if d['message']:
        old = getattr(trip, 'box', None)
        env = screen() if old is None or old.poll() is not None else None      # one box at a time, however often the alert comes
        if env:
            trip.box = subprocess.Popen([sys.executable, os.path.abspath(__file__), 'message', '%s\n\n%s' % (d['name'], text)], env=env, **quiet)
    if d['start_log']:
        o = load(d['start_log'])
        if o and o['kind'] == 'counter' and not running([o]):
            start(o)
    if d['run']:
        try:
            argv = shlex.split(d['run'])
            if d['run_args']:
                argv.append('%s,%s,%.3f' % (d['name'], c.path(), v))
            old = getattr(trip, 'prog', None)
            if argv and (old is None or old.poll() is not None):
                trip.prog = subprocess.Popen(argv, start_new_session=True, env=screen(), **quiet)
        except (OSError, ValueError) as e:
            subprocess.run(['logger', '-t', 'SysmonLog', '-p', 'user.warning', '--', 'The program %s could not be started: %s' % (d['run'], e)], **quiet)


def message(text):
    import w2kui
    t = time.localtime()
    me = perfdata.computer_name()
    w2kui.init_css()
    w2kui.msgbox(None, 'Message from %s to %s on %s %s\n\n%s' % (me, me, w2kui.win_date(t), w2kui.win_time(t), text), 'Messenger Service ', None)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == 'message':
        message(sys.argv[2])
        return 0
    if len(sys.argv) != 3 or sys.argv[1] not in ('run', 'resume'):
        sys.exit(__doc__)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    d, resume = load(sys.argv[2]), sys.argv[1] == 'resume'
    if d is None:
        sys.exit('There is no log or alert with this name.')
    if resume and state(d['name']) is None:
        return 0
    with open(mark(d['name'], '.lock'), 'w', encoding='utf-8') as f:         # flock holds it
        f.write(str(os.getpid()))
    return record(d, resume) if d['kind'] == 'counter' else watch(d)


if __name__ == '__main__':
    sys.exit(main())
