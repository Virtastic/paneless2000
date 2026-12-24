#!/usr/bin/env python3
"""rk.py NAME OURS REF OUT [x0,y0,x1,y1]... : like round 10's measure.py, for the Resource Kit's pictures. They were taken with the Windows Classic
colours: there the darkest edge of a control is black, in Windows Standard it is #404040, and the caption is one colour. Prints three numbers:
all pixels that differ / without the colour scheme (caption rows 4-21, #404040 where the real one is black) / also without the boxes named (contents)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../round10/look/tools'))
from measure import measure, load, show
name, ours, ref, out = sys.argv[1:5]; boxes = [(tuple(int(v) for v in b.split(',')), 'contents') for b in sys.argv[5:]]
a, b = load(ours), load(ref); pa, pb = a.load(), b.load()
raw = measure(name, ours, ref, deep=False)['differ']
for y in range(min(a.height, b.height)):
    for x in range(min(a.width, b.width)):
        if pa[x, y] == (64, 64, 64) and pb[x, y] == (0, 0, 0): pb[x, y] = (64, 64, 64)
        if pa[x, y] == (192, 192, 192) and pb[x, y] == (212, 208, 200): pb[x, y] = (192, 192, 192)     # and the light grey of the icons into the face colour
        if pa[x, y] == (0, 0, 128) and pb[x, y] == (10, 36, 106): pb[x, y] = (0, 0, 128)        # regrey.py turned the navy of the icons into the caption colour
import tempfile; t = tempfile.NamedTemporaryFile(suffix='.png'); b.save(t.name)
cap = [((4, 4, a.width - 4, 22), 'scheme')]
s = measure(name, ours, t.name, cap, deep=False)['left']
r = measure(name, ours, t.name, cap + boxes, out=out); print('%s: raw %d, without scheme %d, without contents %d' % (name, raw, s, r['left'])); show(r)
