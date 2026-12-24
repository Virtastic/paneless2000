#!/usr/bin/env python3
"""Dialog art as PNG (1x; the CSS doubles it with image-rendering: pixelated, so 2x is exact).
usage: build_art.py <dir with extracted oe-*.ico acct-*.ico wab-*.ico oebmp-*.bmp wabbmp-*.bmp> <out dir>"""
import os, sys
from PIL import Image
src, out = sys.argv[1:3]
def key(im):
    im = im.convert("RGBA"); px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y][:3] == (255, 0, 255): px[x, y] = (0, 0, 0, 0)
    return im
def save(im, n): im.save(os.path.join(out, n + ".png"), optimize=True)
for f in sorted(os.listdir(src)):
    n, e = os.path.splitext(f)
    if e == ".ico":
        im = Image.open(os.path.join(src, f)); sizes = im.info["sizes"]
        for s in ((32, 32), (16, 16)):
            if s in sizes:
                im = Image.open(os.path.join(src, f)); im.size = s; im.load(); save(im.convert("RGBA"), "%s-%d" % (n, s[0]))
STRIPS = {"oebmp-62": "opt32", "oebmp-20": "fld32", "oebmp-16": "fld16", "oebmp-4": "misc16", "oebmp-36": "err16", "oebmp-12": "store16",
          "oebmp-2": "msg16", "wabbmp-4108": "wab16", "wabbmp-4109": "wab32", "wabbmp-4136": "wabtb", "wabbmp-4137": "wabtb-hot", "wabbmp-4138": "wabtb-dis",
          "oebmp-43": "sec30", "wabbmp-4132": "grp16"}   # about*.png: oexpress art with the magenta key made transparent, see INTEGRATION.md
for a, b in STRIPS.items(): save(key(Image.open(os.path.join(src, a + ".bmp"))), b)
save(Image.open(os.path.join(src, "acct102.bmp")).convert("RGB"), "icw-header")
