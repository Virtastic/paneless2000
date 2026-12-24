#!/usr/bin/env python3
"""diffacts.py A.facts B.facts : what differs between two installed systems, per section of facts.sh"""
import re, sys
def load(f):
    d, k = {}, None
    for l in open(f, errors="replace"):
        l = l.rstrip()
        if l.startswith("== "): k = l[3:]; d[k] = []
        elif k and l: d[k].append(l)
    return d
a, b = load(sys.argv[1]), load(sys.argv[2])
for k in a:
    x, y = [l for l in a[k] if l not in b.get(k, [])], [l for l in b.get(k, []) if l not in a[k]]
    print("%-11s %5d lines  %s" % (k, len(a[k]), "same" if not x and not y else "DIFFERS"))
    for s, w in (("<", x), (">", y)):
        for l in w[:40]: print("   ", s, l)
        if len(w) > 40: print("   ", s, "... %d more" % (len(w) - 40))
