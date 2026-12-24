#!/usr/bin/env python3
"""build_icons.py FILE NAME [GROUP]: the icon of a Windows 2000 program as Win2K theme icons in all sizes the theme has.
Parsed as data; nothing is executed. Sizes the file lacks are scaled from the nearest one (2x: every pixel doubled)."""
import io
import os
import struct
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '../../../../accessories2/tools'))
from pe import PE
from PIL import Image

f, name, *grp = sys.argv[1:]
res = list(PE(f).resources())
groups = [(n, d) for t, n, _l, d in res if t == 14]
n, g = next(x for x in groups if not grp or str(x[0]) == grp[0])
icons = {i: d for t, i, _l, d in res if t == 3}
best = {}
for k in range(struct.unpack_from('<H', g, 4)[0]):
    w, h, c, _r, pl, bits, size, i = struct.unpack_from('<BBBBHHIH', g, 6 + 14 * k)
    ico = struct.pack('<HHH', 0, 1, 1) + struct.pack('<BBBBHHII', w, h, c, 0, pl, bits, len(icons[i]), 22) + icons[i]
    bits = bits or (4 if c == 16 else 8)
    if w not in best or best[w][0] < bits <= 8 or bits == 32:
        best[w] = (bits, Image.open(io.BytesIO(ico)).convert('RGBA'))
best.setdefault(16, (0, best[min(best)][1].resize((16, 16), Image.Resampling.LANCZOS)))
print(name, 'group', n, {w: b for w, (b, _i) in best.items()})
for s in (16, 22, 24, 32, 48):
    src = best[max((w for w in best if w <= s), default=min(best))][1] if s not in (22, 24) or 24 in best else best[16][1]
    im = Image.new('RGBA', (s, s))
    if src.width > s:
        src = src.resize((s, s), Image.Resampling.LANCZOS)
    elif s == 48 and src.width < 48:
        src = src.resize((48, 48), Image.Resampling.BICUBIC)
    im.paste(src, ((s - src.width) // 2,) * 2)
    for d, k in (('%dx%d' % (s, s), 1), ('%dx%d@2' % (s, s), 2)):
        out = os.path.join(HERE, '../rootfs/usr/share/icons/Win2K', d, 'apps')
        os.makedirs(out, exist_ok=True)
        im.resize((s * k, s * k), Image.Resampling.NEAREST).save(os.path.join(out, name + '.png'), optimize=True)
