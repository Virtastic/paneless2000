#!/usr/bin/python3
"""Inside the harness: run CMD for SECS, print CPU ms per thread name. usage: threads.py SECS CMD..."""
import os, subprocess, sys, time, collections
p = subprocess.Popen(sys.argv[2:], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, GTK3_MODULES=os.environ.get("PF_MODS","")))
best = {}; t0 = time.monotonic()
while time.monotonic() - t0 < float(sys.argv[1]):
    try:
        for t in os.listdir("/proc/%d/task" % p.pid):
            b = "/proc/%d/task/%s/" % (p.pid, t)
            best[t] = (open(b + "comm").read().strip(), int(open(b + "schedstat").read().split()[0]) / 1e6)
    except OSError: pass
    time.sleep(0.01)
p.terminate()
d = collections.defaultdict(lambda: [0, 0])
for n, c in best.values(): d[n][0] += 1; d[n][1] += c
for n, (k, c) in sorted(d.items(), key=lambda x: -x[1][1]): print("%-18s x%-3d %7.1f ms" % (n, k, c))
