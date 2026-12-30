#!/usr/bin/env python3
"""double-1x-art.py <logon-browser ie5 dir> <out dir>: for the 16x16 status/address icons that
logon-browser ships with a separately resampled 2x (page, globe, links, winupd), write a 2x that is
the exact nearest-neighbour double of its 1x, as everywhere else in PANELESS."""
import sys
from PIL import Image
src, out = sys.argv[1], sys.argv[2]
for n in ("page", "globe", "links", "winupd"):
    im = Image.open(f"{src}/{n}-1x.png").convert("RGBA")
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(f"{out}/{n}-2x.png", optimize=True)
    print(n)
