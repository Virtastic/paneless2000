#!/usr/bin/env python3
"""Second part of the Outlook Express art: the send/receive animations, the splash and the window icons.
usage: build-art2.py <dir with BITMAP_n.bmp and GROUP_ICON_n.ico of msoeres.dll> <dir with f<avi>-NN.png frames> <.../oe>"""
import glob, os, sys
from PIL import Image
src, fr, oe = sys.argv[1:4]; art = f"{oe}/skin/art"; ic = f"{oe}/install/chrome/icons/default"; os.makedirs(ic, exist_ok=True)
def two(im, name): im.save(f"{art}/{name}.png", optimize=True); im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(f"{art}/{name}@2.png", optimize=True)
def clear(im):
    im = im.convert("RGBA"); p = im.load()
    for y in range(im.height):
        for x in range(im.width):
            if p[x, y][:3] == (255, 0, 255): p[x, y] = (0, 0, 0, 0)
    return im
# AVI 1 = receiving mail, 2 = sending mail, 8 = news, 9 = copying messages; each one as a strip of its frames
for n, name in ((1, "avi-recv"), (2, "avi-send"), (8, "avi-news"), (9, "avi-copy")):
    f = sorted(glob.glob(f"{fr}/f{n}-*.png")); im = [clear(Image.open(x)) for x in f]; w, h = im[0].size
    s = Image.new("RGBA", (w * len(im), h))
    for i, x in enumerate(im): s.paste(x, (i * w, 0))
    two(s, name); print(name, len(im), "frames", w, h)
two(Image.open(f"{src}/BITMAP_5.bmp").convert("RGB"), "splash"); two(Image.open(f"{src}/BITMAP_64.bmp").convert("RGB"), "about"); two(Image.open(f"{src}/BITMAP_65.bmp").convert("RGB"), "about-win")
# window icons (Thunderbird reads chrome/icons/default/<name><size>.png of its install dir): 57/15 new message, 56/14 a message, 2 the program
def ico(n, s):
    i = Image.open(f"{src}/GROUP_ICON_{n}.ico"); return i.ico.getimage((s, s)).convert("RGBA") if (s, s) in i.ico.sizes() else None
for name, small, big in (("oecompose", 57, 15), ("oemessage", 56, 14), ("oemain", 2, 2)):
    a, b = ico(small, 16), ico(big, 32)
    c = Image.new("RGBA", (24, 24)); c.paste(a, (4, 4)); g = ico(big, 48)
    if g is None: g = Image.new("RGBA", (48, 48)); g.paste(b, (8, 8))
    for s, x in ((16, a), (24, c), (32, b), (48, g)): x.save(f"{ic}/{name}{s}.png", optimize=True)
