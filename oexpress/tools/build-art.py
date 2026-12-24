#!/usr/bin/env python3
"""Outlook Express 5 art as sprite strips (1x + @2 nearest doubles) from the msoeres.dll bitmaps of the Win2K CD.
usage: build-art.py <dir with BITMAP_n.bmp and GROUP_ICON_n.ico of msoeres.dll> <out: .../oe/skin/art> [<dir with B_n.bmp of inetres.dll>]"""
import os, sys
from PIL import Image
src, out = sys.argv[1:3]; ime = sys.argv[3] if len(sys.argv) > 3 else None; os.makedirs(out, exist_ok=True)
def bmp(n, key=(255, 0, 255)):
    im = Image.open(f"{src}/BITMAP_{n}.bmp").convert("RGBA"); p = im.load()
    for y in range(im.height):
        for x in range(im.width):
            if p[x, y][:3] == key: p[x, y] = (0, 0, 0, 0)
    return im
def save(im, name):
    im.save(f"{out}/{name}.png", optimize=True); im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(f"{out}/{name}@2.png", optimize=True)
def emboss(im):
    """comctl32's disabled look: every part that is not white in grey (checked against IE 5.01 by iefonts/), with a white copy one pixel down and right."""
    o = Image.new("RGBA", im.size, (0, 0, 0, 0)); a, b = im.load(), o.load()
    dark = lambda x, y: 0 <= x < im.width and 0 <= y < im.height and a[x, y][3] and a[x, y][:3] != (255, 255, 255)
    for y in range(im.height):
        for x in range(im.width):
            if dark(x, y): b[x, y] = (128, 128, 128, 255)
            elif dark(x - 1, y - 1): b[x, y] = (255, 255, 255, 255)
    return o
for n, name in ((38, "tb-cold"), (39, "tb-hot"), (40, "tbs-cold"), (41, "tbs-hot"), (2, "list"), (16, "folders"), (53, "status"), (36, "misc"),
                (12, "newsm"), (47, "contacts"), (4, "sync")):
    im = bmp(n); save(im, name)
    if name.endswith("cold"):
        w = 22 if n == 38 else 16; d = Image.new("RGBA", im.size)
        for i in range(im.width // w): d.paste(emboss(im.crop((i * w, 0, i * w + w, im.height))), (i * w, 0))
        save(d, name.replace("cold", "dis"))
save(bmp(62), "tasks"); save(bmp(42), "hdr-cold"); save(bmp(43), "hdr-hot"); save(bmp(20), "folders32"); save(bmp(63), "junk")
s = Image.open(f"{src}/BITMAP_21.bmp").convert("RGBA"); save(s, "flags12")
thr = Image.open(f"{src}/BITMAP_33.bmp").convert("RGBA"); save(thr.crop((0, 0, 22, 22)), "flag"); n = thr.height // 22
fr = [thr.crop((0, 22 * i, 22, 22 * i + 22)) for i in range(n)]
for k, nm in ((1, "flag-busy"), (2, "flag-busy@2")):
    f = [x.resize((22 * k, 22 * k), Image.NEAREST) for x in fr]; f[0].save(f"{out}/{nm}.png", save_all=True, append_images=f[1:], duration=60, loop=0)
for i in (2, 3, 6, 7, 8, 12, 14, 15, 16, 19, 20, 21, 23, 25, 41, 42, 46, 48, 50, 51, 52, 53, 54, 56, 57, 58, 59, 60):
    ico = Image.open(f"{src}/GROUP_ICON_{i}.ico")
    for sz in sorted(ico.ico.sizes()):
        if sz[0] in (16, 32): save(ico.ico.getimage(sz).convert("RGBA"), f"ico{i}-{sz[0]}")
if ime:                                                          # the formatting bar of the message editor
    for n, name in ((1, "fmt-cold"), (5, "fmt-hot")):
        im = Image.open(f"{ime}/B_{n}.bmp").convert("RGBA"); p = im.load()
        for y in range(im.height):
            for x in range(im.width):
                if p[x, y][:3] == (255, 0, 255): p[x, y] = (0, 0, 0, 0)
        save(im, name)
        if n == 1:
            d = Image.new("RGBA", im.size)
            for i in range(im.width // 16): d.paste(emboss(im.crop((i * 16, 0, i * 16 + 16, 16))), (i * 16, 0))
            save(d, "fmt-dis")
print(len(os.listdir(out)), "files", sum(os.path.getsize(f"{out}/{f}") for f in os.listdir(out)) // 1024, "KB")
