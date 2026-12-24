#!/usr/bin/python3
"""Median/min CPU ms (user+sys, incl. reaped children) and wall ms of a command run N times. usage: cpu.py N CMD..."""
import os, statistics as st, subprocess, sys, time
n = int(sys.argv[1]); cmd = sys.argv[2:]; c = []; w = []
for _ in range(n):
    t = time.monotonic(); p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, _, ru = os.wait4(p.pid, 0); w.append((time.monotonic() - t) * 1e3); c.append((ru.ru_utime + ru.ru_stime) * 1e3)
print("cpu med %6.1f min %6.1f | wall med %6.1f min %6.1f | %s" % (st.median(c), min(c), st.median(w), min(w), " ".join(cmd)[:90]))
