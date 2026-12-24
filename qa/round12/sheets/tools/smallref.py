#!/usr/bin/env python3
"""smallref.py REF OURS... : a reference that only exists reduced. Ours is reduced the same way (box filter to the size of the reference) and both are
compared as grey pictures: correlation of the whole window below the title bar, and per region x0,y0,x1,y1 (window pixels) given with --box"""
import sys
import numpy as np
from PIL import Image
a = sys.argv[1:]; boxes = []
while "--box" in a:
    i = a.index("--box"); boxes.append(tuple(int(v) for v in a[i + 1].split(","))); del a[i:i + 2]
r = Image.open(a[0]).convert("L")
def crop(im):                                   # the frame of a thumbnail: white border round it
    p = np.asarray(im).astype(int); ys, xs = np.nonzero(p < 250); return im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
r = crop(r); R = np.asarray(r).astype(float)
for f in a[1:]:
    o = Image.open(f).convert("L"); best = None
    O = np.asarray(o.resize(r.size, Image.LANCZOS)).astype(float); k = r.width / o.width
    def cc(x, y): x = x - x.mean(); y = y - y.mean(); return float((x * y).sum() / ((x * x).sum() * (y * y).sum()) ** .5)
    t = int(24 * k) + 1
    print("%-28s size %s ref %s  corr %.4f" % (f.split("/")[-1], o.size, r.size, cc(R[t:], O[t:])), *["%.4f" % cc(R[int(y0*k):int(y1*k), int(x0*k):int(x1*k)], O[int(y0*k):int(y1*k), int(x0*k):int(x1*k)]) for x0, y0, x1, y1 in boxes])
