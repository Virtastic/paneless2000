#!/usr/bin/env python3
"""Make a metacity/marco theme's PNG titlebar buttons pixel-crisp at any window scale.

marco (1.28) draws theme <image> ops from a scale-1 cairo surface onto the HiDPI frame
surface, so at window-scaling-factor 2 the 17x16 Win2K caption buttons are bilinearly
upscaled (blurry); a 2x PNG does not help (marco shrinks it to the logical size first).
Vector ops are rendered at device resolution, so this replaces every
  <image filename="X.png" x="0" y="0" width=... height=.../>
whose PNG is drawn 1:1 with one filled <rectangle> per run of same-coloured pixels:
exact 2x2 device pixels per Win2K pixel at scale 2, unchanged at scale 1.
Idempotent (keeps metacity-theme-1.xml.orig).  usage: marco-vectorize-buttons.py THEME_DIR
"""
import os, re, shutil, sys
from PIL import Image

d = os.path.join(sys.argv[1], "metacity-1")
xml = os.path.join(d, "metacity-theme-1.xml")
orig = xml + ".orig"
if not os.path.exists(orig):
    shutil.copy2(xml, orig)
src = open(orig, encoding="utf-8").read()
cache = {}

def ops(fn, indent):
    if fn not in cache:
        im = Image.open(os.path.join(d, fn)).convert("RGBA")
        w, h = im.size; px = im.load(); out = []
        for y in range(h):
            x = 0
            while x < w:
                r, g, b, a = px[x, y]
                if a < 128:
                    x += 1; continue
                x0 = x
                while x < w and px[x, y][:3] == (r, g, b) and px[x, y][3] >= 128:
                    x += 1
                out.append('<rectangle color="#%02x%02x%02x" x="%d" y="%d" width="%d" height="1" filled="true"/>'
                           % (r, g, b, x0, y, x - x0))
        cache[fn] = (out, w, h)
    return cache[fn]

def repl(m):
    indent, fn = m.group(1), m.group(2)
    rects, w, h = ops(fn, indent)
    return indent + ("<!-- %s (%dx%d) as pixels -->\n" % (fn, w, h)) + "\n".join(indent + r for r in rects)

pat = re.compile(r'^([ \t]*)<image filename="([^"]+\.png)" x="0" y="0" width="[^"]*" height="[^"]*"\s*/>', re.M)
new, n = pat.subn(repl, src)
open(xml, "w", encoding="utf-8").write(new)
print("vectorized %d image ops (%d PNGs) in %s" % (n, len(cache), xml))
