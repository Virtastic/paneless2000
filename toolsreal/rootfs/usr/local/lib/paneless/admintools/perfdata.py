"""Performance counters for System Monitor and Performance Logs and Alerts, read from /proc and /sys.

The object, counter and instance names are the Windows 2000 ones; every value is measured on this computer.
A Counter is one line in the chart: '\\\\COMPUTER\\Object(Instance)\\Counter'. take(sources) reads the raw numbers
once, Counter.value(before, now) turns two readings into the value shown. No GTK in here: the log service uses it too.
"""
import os
import re
import time

import paneless_pagefile as pagefile
import procnames

HZ = os.sysconf('SC_CLK_TCK')
PAGE = os.sysconf('SC_PAGE_SIZE')
MAXU = 1 << 20


def computer_name():
    try:
        with open('/etc/hostname') as f:
            n = f.read().strip()
    except OSError:
        n = ''
    return (n or os.uname().nodename).split('.')[0].upper()


# ------------------------------------------------------------------ raw readings
def _stat():
    out = {}
    with open('/proc/stat') as f:
        for line in f:
            p = line.split()
            if p[0].startswith('cpu'):
                out['_Total' if p[0] == 'cpu' else p[0][3:]] = [int(x) for x in p[1:9]]
            elif p[0] in ('intr', 'softirq', 'ctxt', 'processes', 'procs_running', 'procs_blocked', 'btime'):
                out['.' + p[0]] = int(p[1])
    return out


def _table(path):
    out = {}
    with open(path) as f:
        for line in f:
            p = line.replace(':', ' ').split()
            if len(p) > 1 and p[1].isdigit():
                out[p[0]] = int(p[1])
    return out


def _disks():
    out = {}
    with open('/proc/diskstats') as f:
        for line in f:
            p = line.split()
            n = p[2]
            if re.match(r'(loop|ram|zram|dm-|md|sr)', n) or not os.path.isdir('/sys/block/' + n):
                continue                     # whole disks only
            out[n] = [int(x) for x in p[3:14]]
    names = sorted(out)
    res = {'%d %s' % (i, n): out[n] for i, n in enumerate(names)}
    res['_Total'] = [sum(out[n][k] for n in names) for k in range(11)] if names else [0] * 11
    res['.count'] = max(1, len(names))
    return res


def _net():
    out = {}
    with open('/proc/net/dev') as f:
        for line in f.readlines()[2:]:
            n, _, rest = line.partition(':')
            n = n.strip()
            p = [int(x) for x in rest.split()]
            try:
                with open('/sys/class/net/%s/speed' % n) as s:
                    speed = max(0, int(s.read()))
            except (OSError, ValueError):
                speed = 0
            out['MS TCP Loopback interface' if n == 'lo' else n] = p + [speed]
    return out


def _volumes():
    out, seen, tot = {}, set(), [0, 0]
    with open('/proc/self/mounts') as f:
        mounts = [l.split() for l in f]
    for m in mounts:
        mp = m[1].encode().decode('unicode_escape')
        if mp != '/' and (not m[0].startswith('/dev/') or m[0].startswith('/dev/loop')):
            continue
        if mp.startswith(('/boot', '/snap')) or m[0] in seen:
            continue
        try:
            s = os.statvfs(mp)
        except OSError:
            continue
        if not s.f_blocks:
            continue
        seen.add(m[0])
        name = 'C:' if mp == '/' else os.path.basename(mp) or mp
        out[name] = [s.f_blocks * s.f_frsize, s.f_bavail * s.f_frsize]
        tot = [tot[0] + out[name][0], tot[1] + out[name][1]]
    out['_Total'] = tot
    return out


def _procs():
    """Processes by name like Windows ('svchost', 'svchost#1'), plus _Total."""
    out, tot, count = {}, [0, 0, 0, 0, 0, 0, 0], {}
    for pid in sorted((p for p in os.listdir('/proc') if p.isdigit()), key=int):
        try:
            with open('/proc/%s/stat' % pid) as f:
                line = f.read()
        except OSError:
            continue
        name = line[line.index('(') + 1:line.rindex(')')]
        p = line[line.rindex(')') + 2:].split()
        name = 'System' if int(p[6]) & 0x00200000 or pid == '2' else re.sub(r'\.exe$', '', procnames.image(pid, name), flags=re.I)
        v = [int(p[11]), int(p[12]), int(p[17]), int(p[20]), int(p[21]) * PAGE, int(p[7]) + int(p[9]), int(pid)]
        k = count.get(name, 0)
        count[name] = k + 1
        if name == 'System' and k:                   # the kernel's threads together are one process, as in Windows
            out[name] = [a + b for a, b in zip(out[name][:6], v)] + [2]
        else:
            out['%s#%d' % (name, k) if k else name] = v
        tot = [a + b for a, b in zip(tot, v)]
    tot[6] = 0
    out['_Total'] = tot
    out['.n'] = len(out) - 1
    return out


SOURCES = {'stat': _stat, 'mem': lambda: _table('/proc/meminfo'), 'vm': lambda: _table('/proc/vmstat'),
           'disk': _disks, 'net': _net, 'vol': _volumes, 'proc': _procs}


class Reading(dict):
    t = 0.0


def take(sources):
    r = Reading()
    r.t = time.monotonic()
    for s in sources:
        try:
            r[s] = SOURCES[s]()
        except (OSError, ValueError, IndexError):
            r[s] = {}
    return r


# ------------------------------------------------------------------ formulas: f(before, now, instance, seconds)
def _cpu(*idx):
    def f(a, b, i, dt):
        x, y = a['stat'][i], b['stat'][i]
        tot = sum(y) - sum(x)
        return 100.0 * sum(y[k] - x[k] for k in idx) / tot if tot > 0 else None
    return f


def _busy(a, b, i, dt):
    x, y = a['stat'][i], b['stat'][i]
    tot = sum(y) - sum(x)
    return 100.0 * (tot - (y[3] - x[3]) - (y[4] - x[4])) / tot if tot > 0 else None


def _rate(src, key, mul=1.0):
    return lambda a, b, i, dt: (b[src].get(key, 0) - a[src].get(key, 0)) * mul / dt


def _irate(src, *idx, mul=1.0):
    return lambda a, b, i, dt: sum(b[src][i][k] - a[src][i][k] for k in idx) * mul / dt


def _now(src, key, mul=1.0):
    return lambda a, b, i, dt: b[src][key] * mul


def _dtime(k, inverse=False):
    def f(a, b, i, dt):                      # field 9 = ms spent doing I/O, 3 = reading, 7 = writing
        n = b['disk']['.count'] if i == '_Total' else 1
        v = min(100.0, (b['disk'][i][k] - a['disk'][i][k]) / (10.0 * dt * n))
        return 100.0 - v if inverse else v
    return f


def _dsec(ms, n):
    def f(a, b, i, dt):
        c = sum(b['disk'][i][k] - a['disk'][i][k] for k in n)
        return sum(b['disk'][i][k] - a['disk'][i][k] for k in ms) / 1000.0 / c if c else 0.0
    return f


def _committed(a, b, i, dt):
    m = b['mem']                             # the numbers of Task Manager: memory and paging files in use, of all there is
    return (m['MemTotal'] - m['MemAvailable'] + m['SwapTotal'] - m['SwapFree']) * 1024.0


def _limit(a, b, i, dt):
    return (b['mem']['MemTotal'] + b['mem']['SwapTotal']) * 1024.0


def _page_file(a, b, i, dt):
    kb = pagefile.total()
    return 100.0 * pagefile.used() / kb if kb else 0.0


def _pcpu(*idx):
    def f(a, b, i, dt):
        if i not in b['proc']:
            return 0.0
        old = a['proc'].get(i)
        if not old or old[6] != b['proc'][i][6]:
            return 0.0
        return max(0.0, sum(b['proc'][i][k] - old[k] for k in idx) * 100.0 / HZ / dt)
    return f


def _pnow(k, mul=1.0):
    return lambda a, b, i, dt: b['proc'][i][k] * mul if i in b['proc'] else 0.0


def _faults(a, b, i, dt):
    if i not in b['proc'] or i not in a['proc']:
        return 0.0
    return max(0.0, (b['proc'][i][5] - a['proc'][i][5]) / dt)


KB = 1024.0
KBMB = 1 / 1024.0
# object: (source, has instances, {counter: (formula, usual scale, explanation, extra sources)})
OBJECTS = {
    'LogicalDisk': ('vol', True, {
        '% Free Space': (lambda a, b, i, dt: 100.0 * b['vol'][i][1] / b['vol'][i][0], 1,
                         'The part of the drive that is free, in percent.'),
        'Free Megabytes': (lambda a, b, i, dt: b['vol'][i][1] / 1048576.0, .001,
                           'The free space on the drive, in megabytes.'),
    }),
    'Memory': ('mem', False, {
        '% Committed Bytes In Use': (lambda a, b, i, dt: 100.0 * _committed(a, b, i, dt) / _limit(a, b, i, dt), 1,
                                     'Memory promised to programs, compared with the commit limit (physical memory '
                                     'plus paging file).'),
        'Available Bytes': (_now('mem', 'MemAvailable', KB), 1e-8, 'Physical memory that programs can still get, in bytes.'),
        'Available KBytes': (_now('mem', 'MemAvailable'), 1e-5, 'Physical memory that programs can still get, in kilobytes.'),
        'Available MBytes': (_now('mem', 'MemAvailable', KBMB), .01, 'Physical memory that programs can still get, in megabytes.'),
        'Cache Bytes': (_now('mem', 'Cached', KB), 1e-8, 'Memory that holds recently used file data, in bytes.'),
        'Commit Limit': (_limit, 1e-8, 'The most memory that can be committed, in bytes.'),
        'Committed Bytes': (_committed, 1e-8, 'Memory that programs have asked for and been promised, in bytes.'),
        'Page Faults/sec': (_rate('vm', 'pgfault'), .01, 'How often a program touched memory that was not mapped for it yet. '
                            'Most of these need no disk access.', 'vm'),
        'Page Reads/sec': (_rate('vm', 'pgmajfault'), 1, 'Page faults that had to read from the disk.', 'vm'),
        'Pages Input/sec': (_rate('vm', 'pswpin'), 1, 'Pages read back from the paging file.', 'vm'),
        'Pages Output/sec': (_rate('vm', 'pswpout'), 1, 'Pages written to the paging file to free memory.', 'vm'),
        'Pages/sec': (lambda a, b, i, dt: sum(b['vm'].get(k, 0) - a['vm'].get(k, 0) for k in ('pswpin', 'pswpout', 'pgmajfault')) / dt,
                      1, 'Pages read from or written to the disk to satisfy page faults. High values for a long time mean '
                      'that the computer is short of memory.', 'vm'),
        'Pool Nonpaged Bytes': (_now('mem', 'SUnreclaim', KB), 1e-7, 'System memory that must stay in physical memory, in bytes.'),
        'Pool Paged Bytes': (_now('mem', 'SReclaimable', KB), 1e-7, 'System memory that can be given back when it is needed, in bytes.'),
    }),
    'Network Interface': ('net', True, {
        'Bytes Received/sec': (_irate('net', 0), 1e-4, 'Data received by the network connection, in bytes per second.'),
        'Bytes Sent/sec': (_irate('net', 8), 1e-4, 'Data sent by the network connection, in bytes per second.'),
        'Bytes Total/sec': (_irate('net', 0, 8), 1e-4, 'Data sent and received by the network connection, in bytes per second.'),
        'Current Bandwidth': (lambda a, b, i, dt: b['net'][i][16] * 1e6, 1e-6, 'The speed of the network connection, in bits '
                              'per second (0 if the adapter does not say).'),
        'Packets Received Errors': (lambda a, b, i, dt: b['net'][i][2], 1, 'Packets that arrived damaged since the computer started.'),
        'Packets Received/sec': (_irate('net', 1), .1, 'Packets received per second.'),
        'Packets Sent/sec': (_irate('net', 9), .1, 'Packets sent per second.'),
        'Packets/sec': (_irate('net', 1, 9), .1, 'Packets sent and received per second.'),
    }),
    'Paging File': ('mem', False, {
        '% Usage': (_page_file, 1, 'The part of the paging file that is in use, in percent.'),
    }),
    'PhysicalDisk': ('disk', True, {
        '% Disk Read Time': (_dtime(3), 1, 'How much of the time the disk was busy with reading.'),
        '% Disk Time': (_dtime(9), 1, 'How much of the time the disk was busy with reading or writing.'),
        '% Disk Write Time': (_dtime(7), 1, 'How much of the time the disk was busy with writing.'),
        '% Idle Time': (_dtime(9, True), 1, 'How much of the time the disk had nothing to do.'),
        'Avg. Disk Queue Length': (_irate('disk', 10, mul=.001), 100, 'The average number of requests that waited for the disk '
                                   'or were being handled.'),
        'Avg. Disk sec/Read': (_dsec((3,), (0,)), 1000, 'How long one read took on average, in seconds.'),
        'Avg. Disk sec/Transfer': (_dsec((3, 7), (0, 4)), 1000, 'How long one read or write took on average, in seconds.'),
        'Avg. Disk sec/Write': (_dsec((7,), (4,)), 1000, 'How long one write took on average, in seconds.'),
        'Current Disk Queue Length': (lambda a, b, i, dt: b['disk'][i][8], 10, 'The number of requests the disk is handling right now.'),
        'Disk Bytes/sec': (_irate('disk', 2, 6, mul=512), 1e-4, 'Data read from and written to the disk, in bytes per second.'),
        'Disk Read Bytes/sec': (_irate('disk', 2, mul=512), 1e-4, 'Data read from the disk, in bytes per second.'),
        'Disk Reads/sec': (_irate('disk', 0), 1, 'Reads per second.'),
        'Disk Transfers/sec': (_irate('disk', 0, 4), 1, 'Reads and writes per second.'),
        'Disk Write Bytes/sec': (_irate('disk', 6, mul=512), 1e-4, 'Data written to the disk, in bytes per second.'),
        'Disk Writes/sec': (_irate('disk', 4), 1, 'Writes per second.'),
    }),
    'Process': ('proc', True, {
        '% Privileged Time': (_pcpu(1), 1, 'Processor time the process spent in the system. 100 is one processor fully used.'),
        '% Processor Time': (_pcpu(0, 1), 1, 'Processor time the process used. 100 is one processor fully used.'),
        '% User Time': (_pcpu(0), 1, 'Processor time the process spent in its own code. 100 is one processor fully used.'),
        'ID Process': (_pnow(6), 1, 'The number that identifies the process.'),
        'Page Faults/sec': (_faults, .01, 'How often the process touched memory that was not mapped for it yet.'),
        'Thread Count': (_pnow(2), 1, 'The number of threads in the process.'),
        'Virtual Bytes': (_pnow(3), 1e-8, 'The address space the process uses, in bytes.'),
        'Working Set': (_pnow(4), 1e-7, 'The physical memory the process uses, in bytes.'),
    }),
    'Processor': ('stat', True, {
        '% DPC Time': (_cpu(6), 1, 'Processor time spent on work that interrupts left for later.'),
        '% Interrupt Time': (_cpu(5), 1, 'Processor time spent answering interrupts from devices.'),
        '% Privileged Time': (_cpu(2, 5, 6), 1, 'Processor time spent in the system and its drivers.'),
        '% Processor Time': (_busy, 1, 'How much of the time the processor was busy. This is the same number as CPU Usage in '
                             'Task Manager.'),
        '% User Time': (_cpu(0, 1), 1, 'Processor time spent in programs.'),
        'Interrupts/sec': (lambda a, b, i, dt: (b['stat']['.intr'] - a['stat']['.intr']) / dt, .01,
                           'Interrupts from devices per second, for all processors together.'),
    }),
    'System': ('stat', False, {
        'Context Switches/sec': (_rate('stat', '.ctxt'), .01, 'How often the processors changed from one thread to another.'),
        'Processes': (lambda a, b, i, dt: b['proc']['.n'], .1, 'The number of processes.', 'proc'),
        'Processor Queue Length': (lambda a, b, i, dt: max(0, b['stat']['.procs_running'] - 1), 10,
                                   'The number of threads that are running or ready to run, without this program.'),
        'System Up Time': (lambda a, b, i, dt: time.time() - b['stat']['.btime'], 1e-5, 'Seconds since the computer started.'),
        'Threads': (lambda a, b, i, dt: b['proc']['_Total'][2], .1, 'The number of threads.', 'proc'),
    }),
}
DEFAULT_COUNTER = {'Processor': '% Processor Time', 'Memory': 'Pages/sec', 'PhysicalDisk': 'Avg. Disk Queue Length',
                   'Process': '% Processor Time', 'LogicalDisk': '% Free Space', 'Network Interface': 'Bytes Total/sec',
                   'System': 'Processor Queue Length', 'Paging File': '% Usage'}
SCALES = [10.0 ** k for k in range(-10, 8)]


def instances(obj, reading=None):
    """[] for an object without instances."""
    src, has, _c = OBJECTS[obj]
    if not has:
        return []
    r = reading or take([src])
    names = [n for n in r[src] if not n.startswith('.')]

    def key(n):
        return (n != '_Total', [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', n)])
    return sorted(names, key=key)


class Counter:
    def __init__(self, obj, counter, instance=''):
        src, has, table = OBJECTS[obj]
        entry = table[counter]
        self.obj, self.counter = obj, counter
        self.instance = instance or ('_Total' if has else '')
        self.formula, self.scale, self.explain = entry[0], float(entry[1]), entry[2]
        self.sources = {src} | set(entry[3:])

    def path(self, machine=True):
        return '%s\\%s%s\\%s' % ('\\\\' + computer_name() if machine else '', self.obj,
                                 '(%s)' % self.instance if self.instance else '', self.counter)

    def value(self, a, b):
        """The value between two readings; None when there is none (a drive that is gone, for example)."""
        dt = b.t - a.t
        if dt <= 0:
            return None
        try:
            v = self.formula(a, b, self.instance, dt)
        except (KeyError, IndexError, ZeroDivisionError, TypeError):
            return None
        return None if v is None else max(0.0, float(v))

    def __eq__(self, o):
        return isinstance(o, Counter) and self.path() == o.path()

    __hash__ = None


def parse(path):
    """Counter for '\\\\MACHINE\\Object(Instance)\\Counter'; ValueError if this computer has no such counter."""
    m = re.match(r'^(?:\\\\[^\\]+)?\\([^\\(]+)(?:\((.*)\))?\\([^\\]+)$', path)
    if not m or m.group(1) not in OBJECTS or m.group(3) not in OBJECTS[m.group(1)][2]:
        raise ValueError(path)
    return Counter(m.group(1), m.group(3), m.group(2) or '')


def sources_of(counters):
    s = set()
    for c in counters:
        s |= c.sources
    return s


if __name__ == '__main__':
    r1 = take(SOURCES)
    time.sleep(1)
    r2 = take(SOURCES)
    for o, (src, has, table) in OBJECTS.items():
        for c in table:
            for i in (instances(o, r2)[:2] if has else ['']):
                k = Counter(o, c, i)
                print('%-60s %s' % (k.path(False), k.value(r1, r2)))
