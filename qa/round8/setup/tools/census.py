#!/usr/bin/env python3
"""census.py SCALE FILE... : colours outside Windows' 16 in the Setup window (and boxes) of screen pictures, with where they are."""
import sys
from PIL import Image
V = {(r, g, b) for r in (0, 128) for g in (0, 128) for b in (0, 128)} | {(r, g, b) for r in (0, 255) for g in (0, 255) for b in (0, 255)} | {(192,) * 3}
k = int(sys.argv[1])
for f in sys.argv[2:]:
    i = Image.open(f).convert("RGB")
    px, bad = i.load(), {}
    for y in range(i.height):
        for x in range(i.width):
            if px[x, y] not in V:
                n, b = bad.get(px[x, y], (0, (x, y, x, y)))
                bad[px[x, y]] = (n + 1, (min(b[0], x), min(b[1], y), max(b[2], x), max(b[3], y)))
    print(f.split("/")[-1], sum(n for n, _b in bad.values()), [("%02x%02x%02x" % c, *v) for c, v in sorted(bad.items(), key=lambda t: -t[1][0])[:5]])
