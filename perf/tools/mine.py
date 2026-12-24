#!/usr/bin/python3
"""List (or with -k, stop) every process that lives in one perf harness, found by its bind mount of RUNDIR."""
import os, signal, sys
run = os.path.realpath(sys.argv[1]).split("/scratchpad/")[1]; kill = "-k" in sys.argv
for p in os.listdir("/proc"):
    if not p.isdigit() or int(p) == os.getpid(): continue
    try:
        if run + " /tmp/t " not in open("/proc/%s/mountinfo" % p).read(): continue
        c = open("/proc/%s/cmdline" % p).read().replace("\0", " ")[:120]
    except OSError: continue
    print(p, c)
    if kill:
        try: os.kill(int(p), signal.SIGTERM)
        except OSError: pass
