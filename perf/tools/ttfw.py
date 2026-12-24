#!/usr/bin/python3
"""Time to first window, inside the perf harness. usage: ttfw.py RUNS [-e K=V]... -- CMD ARGS...
With AB=1 in the environment every run is done twice, alternating the "before" and "after" layers (layerrun).
Spawns CMD, waits for marco to manage a new window (_NET_CLIENT_LIST), lets it draw for 250 ms, kills it.
Prints median and min of: wall ms until the window, CPU ms (user+sys of the whole process tree, 250 ms after the window)."""
import os, signal, statistics, subprocess, sys, time
import ctypes as C
i = sys.argv.index("--"); runs = int(sys.argv[1]); cmd = sys.argv[i+1:]
env = dict(os.environ)
opts = sys.argv[2:i]
for k in range(0, len(opts), 2): a, b = opts[k+1].split("=", 1); env[a] = b
env["GTK3_MODULES"] = env.get("PF_MODS", env.get("GTK3_MODULES", ""))
X = C.CDLL("libX11.so.6"); X.XOpenDisplay.restype = C.c_void_p; X.XDefaultRootWindow.argtypes = [C.c_void_p]
X.XDefaultRootWindow.restype = C.c_ulong; X.XInternAtom.argtypes = [C.c_void_p, C.c_char_p, C.c_int]; X.XInternAtom.restype = C.c_ulong
X.XGetWindowProperty.argtypes = [C.c_void_p, C.c_ulong, C.c_ulong, C.c_long, C.c_long, C.c_int, C.c_ulong] + [C.c_void_p] * 5
X.XFree.argtypes = [C.c_void_p]
dpy = X.XOpenDisplay(None); root = X.XDefaultRootWindow(dpy); at = X.XInternAtom(dpy, b"_NET_CLIENT_LIST", 0)
def clients():
    t, n, l = C.c_ulong(), C.c_ulong(), C.c_ulong(); f = C.c_int(); d = C.POINTER(C.c_ulong)()
    X.XGetWindowProperty(dpy, root, at, 0, 4096, 0, 0, C.byref(t), C.byref(f), C.byref(n), C.byref(l), C.byref(d))
    r = set(d[k] for k in range(n.value)) if d else set()
    if d: X.XFree(d)
    return r
def tree(top):
    """CPU ms (with exited threads and reaped children) and largest RSS of a process tree, image helpers included"""
    par, cpu, rss = {}, {}, {}
    for q in os.listdir("/proc"):
        if q.isdigit():
            try: f = open("/proc/%s/stat" % q).read()
            except OSError: continue
            f = f[f.rindex(")") + 2:].split(); q = int(q)
            par[q] = int(f[1]); cpu[q] = sum(map(int, f[11:15])) * 1000 / os.sysconf("SC_CLK_TCK"); rss[q] = int(f[21]) * 4 / 1024
    todo = [top]; tot = 0; big = 0
    while todo:
        q = todo.pop(); tot += cpu.get(q, 0); big = max(big, rss.get(q, 0)); todo += [c for c, b in par.items() if b == q]
    return tot, big
def one(pre=()):
    base = clients(); t0 = time.monotonic()
    p = subprocess.Popen(list(pre) + cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    wall = None
    while time.monotonic() - t0 < 20:
        if clients() - base: wall = (time.monotonic() - t0) * 1000; break
        time.sleep(0.002)
    time.sleep(0.25)
    cpu, rss = tree(p.pid)
    try: os.killpg(p.pid, signal.SIGTERM)
    except OSError: pass
    _, st, ru = os.wait4(p.pid, 0)
    for _ in range(100):
        if not (clients() - base): break
        time.sleep(0.01)
    time.sleep(0.1)
    return wall, cpu, rss
def report(res, tag):
    ok = [r for r in res if r[0]]
    name = " ".join(cmd)[:40]
    if not ok: print("%-40s %s NO WINDOW" % (name, tag), flush=True); return
    w = [r[0] for r in ok]; c = [r[1] for r in ok]
    print("%-40s %-6s n=%d wall med %6.0f min %6.0f | cpu med %6.0f min %6.0f | rss %4.0f" % (
        name, tag, len(ok), statistics.median(w), min(w), statistics.median(c), min(c), statistics.median([r[2] for r in ok])), flush=True)
if os.environ.get("AB"):
    r = {"before": [], "after": []}
    for k in range(runs):
        for v in (("before", "after"), ("after", "before"))[k % 2]: r[v].append(one(["/tmp/pf/layerrun", v]))
    for v in r: report(r[v], v)
else: report([one() for _ in range(runs)], "")
