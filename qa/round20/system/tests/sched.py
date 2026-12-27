"""Does kernel.sched_autogroup_enabled change who gets the processor? One program against eight of another session, all on one
processor, for 6 seconds each; places: the desktop's own cgroup, a service, and a program against a service."""
import glob, os, signal, subprocess, time
def burn(cg, n):
    out = []
    for _ in range(n):
        out.append(subprocess.Popen(['taskset', '-c', '1', 'python3', '-c', 'while 1: pass'],
                   preexec_fn=lambda: (os.setsid() if not out else None, open(cg + '/cgroup.procs', 'w').write(str(os.getpid())))))
    return out
def group(cg, n):
    r, w = os.pipe()
    code = 'import os,time\nfor i in range(%d-1):\n  if not os.fork(): break\nwhile 1: pass' % n
    return subprocess.Popen(['taskset', '-c', '1', 'python3', '-c', code], preexec_fn=lambda: (open(cg + '/cgroup.procs', 'w').write(str(os.getpid())), os.setsid()))
def ticks(sid):
    t = 0
    for p in glob.glob('/proc/[0-9]*/stat'):
        try: f = open(p).read().rsplit(')', 1)[1].split()
        except OSError: continue
        if int(f[3]) == sid: t += int(f[11]) + int(f[12])
    return t
def kill(sid):
    for p in glob.glob('/proc/[0-9]*/stat'):
        try: f = open(p).read()
        except OSError: continue
        if int(f.rsplit(')', 1)[1].split()[3]) == sid:
            try: os.kill(int(f.split()[0]), signal.SIGKILL)
            except OSError: pass
C = '/sys/fs/cgroup'
session = glob.glob(C + '/user.slice/user-1000.slice/session-*.scope')
session = [s for s in session if open(s + '/cgroup.procs').read().strip()][0]
cron = C + '/system.slice/cron.service'
def run(name, a, b):
    x, y = group(a, 1), group(b, 8); time.sleep(1)
    p, q = ticks(x.pid), ticks(y.pid); time.sleep(6); p, q = ticks(x.pid) - p, ticks(y.pid) - q
    kill(x.pid); kill(y.pid); x.wait(); y.wait(); time.sleep(.5)
    print('%-62s the one gets %4.1f %%' % (name, 100 * p / (p + q)), flush=True)
def knob(v): open('/proc/sys/kernel/sched_autogroup_enabled', 'w').write(v)
for v in ('1', '0', '1', '0'):
    knob(v); print('sched_autogroup_enabled =', v)
    run('  desktop program : 8 of another desktop program', session, session)
    run('  desktop program : 8 of a service', session, cron)
    run('  service : 8 of another service', cron, cron)
    run('  in the root group (no session, no service)', C, C)
knob('1')
for uw, sw in (('100', '100'), ('300', '100'), ('100', '300')):
    open(C + '/user.slice/cpu.weight', 'w').write(uw); open(C + '/system.slice/cpu.weight', 'w').write(sw)
    print('cpu.weight user.slice %s, system.slice %s' % (uw, sw)); run('  desktop program : 8 of a service', session, cron)
for s in ('user', 'system'): open(C + '/%s.slice/cpu.weight' % s, 'w').write('100')
