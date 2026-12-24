#!/usr/bin/python3
"""Per-process memory and idle wakeups of everything inside one perf harness (run on the host).
usage: measure.py RUNDIR [seconds]   PSS/USS in MiB; wakeups = voluntary context switches per second, all threads;
cpu = ms of CPU per minute."""
import os, sys, time
T = sys.argv[1]; SECS = float(sys.argv[2]) if len(sys.argv) > 2 else 30
root = int(open(T + "/bw.pid").read())
def kids():
    par = {}
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                s = open("/proc/%s/stat" % p).read(); par[int(p)] = int(s[s.rindex(")")+2:].split()[1])
            except OSError: pass
    out = []; todo = [root]
    while todo:
        x = todo.pop(); ch = [p for p, q in par.items() if q == x]; out += ch; todo += ch
    return out
def snap(pids):
    d = {}
    for p in pids:
        n = c = 0; th = {}
        try:
            for t in os.listdir("/proc/%d/task" % p):
                b = "/proc/%d/task/%s/" % (p, t)
                n += int([l for l in open(b + "status") if l.startswith("voluntary")][0].split()[1])
                th[t] = int(open(b + "schedstat").read().split()[0])
            d[p] = (n, c, th)
        except OSError: pass
    return d
pids = kids(); a = snap(pids); t0 = time.monotonic(); time.sleep(SECS); b = snap(pids); dt = time.monotonic() - t0
rows = []
for p in pids:
    if p not in a or p not in b: continue
    m = {}
    try:
        for l in open("/proc/%d/smaps_rollup" % p):
            k = l.split()
            if k[0] in ("Pss:", "Private_Clean:", "Private_Dirty:", "SwapPss:"): m[k[0]] = int(k[1])
    except OSError as e: continue
    cmd = open("/proc/%d/cmdline" % p).read().replace("\0", " ").strip()
    if cmd.startswith(("bwrap", "dbus-run-session")) or "cmdfifo" in cmd: continue
    rows.append(((m["Pss:"] + m.get("SwapPss:", 0)) / 1024, (m["Private_Clean:"] + m["Private_Dirty:"]) / 1024,
                 max(0, b[p][0] - a[p][0]) / dt, sum(max(0, v - a[p][2].get(t, 0)) for t, v in b[p][2].items()) / 1e6 / dt * 60, cmd[:90]))
rows.sort(reverse=True)
print("%7s %7s %8s %9s  %s" % ("PSS MiB", "USS MiB", "wakes/s", "cpu ms/min", "command"))
for r in rows: print("%7.1f %7.1f %8.2f %9.1f  %s" % r)
print("%7.1f %7.1f %8.2f %9.1f  TOTAL" % tuple(sum(r[i] for r in rows) for i in range(4)))
