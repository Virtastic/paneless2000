#!/usr/bin/env python3
"""xcur.py FILE: sizes, frames and delays of an X cursor file"""
import struct, sys, collections
d = open(sys.argv[1], 'rb').read(); m, h, v, n = struct.unpack('<4I', d[:16]); r = collections.OrderedDict()
for i in range(n):
    t, st, p = struct.unpack('<3I', d[h + 12 * i:h + 12 * i + 12])
    if t == 0xfffd0002:
        _, _, _, _, w, hh, xh, yh, dl = struct.unpack('<9I', d[p:p + 36]); r.setdefault(st, []).append((w, hh, xh, yh, dl))
for k, f in r.items(): print(k, len(f), 'frames', f[0][:4], 'ms', [x[4] for x in f])
