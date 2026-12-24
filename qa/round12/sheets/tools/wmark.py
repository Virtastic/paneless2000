#!/usr/bin/env python3
"""wmark.py OURS REF x0,y0,x1,y1:why... : a real picture with a see-through grey stamp across it (visualwin.com). A pixel counts as different unless the stamp
explains it (the real one is a mix of our colour and the stamp grey) ; the given boxes are contents, counted apart"""
import sys
from PIL import Image
a, b = [Image.open(f).convert("RGB") for f in sys.argv[1:3]]; assert a.size == b.size, (a.size, b.size)
box = [([int(v) for v in s.split(":")[0].split(",")], s.split(":")[1]) for s in sys.argv[3:]]
n = {}; rest = []; stamp = 0
for y in range(a.height):
    for x in range(a.width):
        p, q = a.getpixel((x, y)), b.getpixel((x, y))
        if max(abs(i - j) for i, j in zip(p, q)) <= 8: continue
        why = next((w for (x0, y0, x1, y1), w in box if x0 <= x < x1 and y0 <= y < y1), None)
        if why: n[why] = n.get(why, 0) + 1; continue
        # q = p + t (grey - p), 0 < t < 1, grey between 100 and 190
        t = [(q[i] - p[i]) for i in range(3)]
        if q not in ((0, 0, 0), (128, 128, 128), (64, 64, 64), (254, 254, 254), (255, 255, 255), (212, 208, 200)): stamp += 1; continue
        rest.append((x, y, p, q))
print("stamp", stamp, "contents", n, "really different", len(rest), rest[:12])
