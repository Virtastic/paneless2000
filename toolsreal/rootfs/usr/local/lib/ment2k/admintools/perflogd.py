#!/usr/bin/python3
"""Performance Logs and Alerts: the settings store and the program that records.

  perflogd.py run NAME          record the counter log / watch the alert NAME until it is stopped (runs as the user's
                                systemd service ment2k-perflog-NAME.service, started and stopped by the console)
  perflogd.py message TEXT      the message box of an alert
"""
import csv
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfdata  # noqa: E402

STORE = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'ment2k', 'perflogs')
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


def save(d):
    os.makedirs(STORE, exist_ok=True)
    p = path_of(d['name'])
    with open(p + '.new', 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1)
    os.replace(p + '.new', p)


def delete(d):
    os.unlink(path_of(d['name']))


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
    return 'ment2k-perflog-%s.service' % slug(d['name'])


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
    return {d['name'] for d, s in zip(logs, r) if s in ('active', 'activating')}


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
    env = ['--setenv=%s=%s' % (k, os.environ[k]) for k in ('DISPLAY', 'XAUTHORITY', 'GTK_THEME', 'GTK3_MODULES', 'GTK_MODULES') if os.environ.get(k)]
    try:
        r = subprocess.run(['systemd-run', '--user', '--quiet', '--collect', '--unit=' + unit(d), '--description=Performance log: ' + d['name'],
                            '--property=Nice=5'] + env + [sys.executable or '/usr/bin/python3', os.path.abspath(__file__), 'run', slug(d['name'])],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    return '' if r.returncode == 0 else r.stderr.strip() or 'The log could not be started.'


def stop(d):
    r = _sys('stop', unit(d))
    return '' if r.returncode == 0 else r.stderr.strip()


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


def record(d):
    cs = [c for c, _l in counters_of(d)]
    if not cs:
        return 1
    fn = logfile(d)
    if d['suffix'] == 'nnnnnn':
        while os.path.exists(fn):
            d['serial'] += 1
            fn = logfile(d)
        save(dict(d, serial=d['serial'] + 1))
    end = time.monotonic() + d['stop_after'] * UNITS.get(d['stop_unit'], 86400) if d['stop_after'] else None
    src, gap = perfdata.sources_of(cs), seconds(d)
    with open(fn, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, delimiter='\t' if d['type'] == 'tsv' else ',', quoting=csv.QUOTE_ALL, lineterminator='\r\n')
        w.writerow(['(PDH-%s 4.0) (%s)(%d)' % (d['type'].upper(), time.tzname[0], time.timezone // 60)] + [c.path() for c in cs])
        a, nxt = perfdata.take(src), time.monotonic() + min(gap, 1)
        while end is None or time.monotonic() < end:
            time.sleep(max(0.0, nxt - time.monotonic()))
            b = perfdata.take(src)
            v = [c.value(a, b) for c in cs]
            w.writerow([stamp()] + [' ' if x is None else '%.17g' % x for x in v])
            f.flush()
            a, nxt = b, nxt + gap
            if d['limit_kb'] and f.tell() >= d['limit_kb'] * 1024:
                break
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


def trip(d, c, v, over, limit):
    text = ('Counter: %s has tripped its alert threshold.  The counter value of %.3f is %s the limit value of %.3f.'
            % (c.path(), v, 'over' if over else 'under', limit))
    quiet = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
    if d['log_event']:
        subprocess.run(['logger', '-t', 'SysmonLog', '-p', 'user.notice', '--', text], **quiet)
    if d['message']:
        old = getattr(trip, 'box', None)
        if old is None or old.poll() is not None:      # one box at a time, however often the alert comes
            trip.box = subprocess.Popen([sys.executable, os.path.abspath(__file__), 'message', '%s\n\n%s' % (d['name'], text)], **quiet)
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
                trip.prog = subprocess.Popen(argv, start_new_session=True, **quiet)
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
    if len(sys.argv) != 3 or sys.argv[1] != 'run':
        sys.exit(__doc__)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    d = load(sys.argv[2])
    if d is None:
        sys.exit('There is no log or alert with this name.')
    return record(d) if d['kind'] == 'counter' else watch(d)


if __name__ == '__main__':
    sys.exit(main())
