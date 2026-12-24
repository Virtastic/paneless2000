#!/usr/bin/env python3
"""reslist.py FILE : what pictures and icons a CD file has"""
import sys, os, struct
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../round10/look/tools"))
import dlgs
d = open(sys.argv[1], "rb").read()
for t, n in ((2, "bitmap"), (12, "group cursor"), (14, "group icon")):
    try: L = list(dlgs.res(d, t))
    except StopIteration: L = []
    for i, m in L:
        if t == 2:
            hs, w, h, pl, bpp = struct.unpack_from("<IiiHH", m); print(n, i, "%dx%d %d bit" % (w, h, bpp))
        else:
            c = struct.unpack_from("<H", m, 4)[0]; print(n, i, " ".join("%dx%dx%d" % (struct.unpack_from("<BB", m, 6 + 14 * k) + (struct.unpack_from("<H", m, 12 + 14 * k)[0],)) for k in range(c)))
