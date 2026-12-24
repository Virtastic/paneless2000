#!/usr/bin/env python3
"""menumeasure.py IMG X Y [W H]: measures of a menu whose outer top-left corner is at X,Y: rows with ink (text), separators,
columns.  Works on the real half-transparent Paint menu too (contrast, not colour)."""
import sys
from PIL import Image
from collections import Counter
im = Image.open(sys.argv[1]).convert("RGB"); X, Y = int(sys.argv[2]), int(sys.argv[3]); W, H = (int(v) for v in sys.argv[4:6])
lum = lambda p: sum(p) / 3
def groups(v):
    out = []
    for i in v:
        if out and i == out[-1][1] + 1: out[-1][1] = i
        else: out.append([i, i])
    return [tuple(g) for g in out]
rows, seps = [], []
x1 = X + W - 60
for y in range(Y, Y + H):
    r = [im.getpixel((x, y)) for x in range(x1, X + W - 8)]; m = Counter(r).most_common(1)[0][0]
    if lum(m) < 185 and lum(im.getpixel((x1, y + 1))) > 240 and y < Y + H - 3: seps.append(y - Y)
    elif sum(1 for p in r if lum(m) - lum(p) > 70) : rows.append(y - Y)
print("frame bottom rows:", ["%02x%02x%02x" % im.getpixel((X + W // 2, Y + H - k)) for k in (4, 3, 2, 1)], "right cols:", ["%02x%02x%02x" % im.getpixel((X + W - k, Y + H - 60)) for k in (4, 3, 2, 1)])
g = groups(rows); print("text rows in the shortcut column:", g); print("separators (grey row):", seps)
a, b = [q for q in g if q[1] - q[0] >= 6][0]
cols = []
for x in range(X + 4, X + W - 3):
    c = [lum(im.getpixel((x, Y + y))) for y in range(a, b + 1)]
    if max(c) - min(c) > 70: cols.append(x - X)
gg = groups(cols); print("first row: ink columns", gg[0][0], "...", gg[-1][1], " largest gap", max(((q[0] - p[1] - 1), p[1], q[0]) for p, q in zip(gg, gg[1:])))
for y in seps[:1]:
    c = [x - X for x in range(X, X + W) if lum(im.getpixel((x, Y + y + 1))) > 248]; print("separator white line", c[0], c[-1])
