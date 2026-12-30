#!/usr/bin/env python3
"""build_eudc.py EUDCEDIT.EXE: tool pictures, icons and pointers of Private Character Editor. Parsed as data; nothing is executed."""
import io
import json
import os
import struct
import sys
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '../../../../accessories2/tools'))
from pe import PE
from PIL import Image
OUT = H + '/../rootfs/usr/share/paneless-accessories/eudcedit/'
os.makedirs(OUT, exist_ok=True)
res = [(t, n, d) for t, n, _l, d in PE(sys.argv[1]).resources()]
ic, cu = ({n: d for t, n, d in res if t == k} for k in (3, 1))
hot = {}
for t, n, d in res:
    if t == 2:                                       # 2 = the ten tools, 138 and 139 = the close box of the Reference window
        c = struct.unpack_from('<I', d, 32)[0] or 1 << struct.unpack_from('<H', d, 14)[0]
        im = Image.open(io.BytesIO(b'BM' + struct.pack('<IHHI', 14 + len(d), 0, 0, 54 + 4 * c) + d)).convert('RGBA')
        im.putdata([(0, 0, 0, 0) if p[:3] in ((192, 192, 192),) else p for p in im.getdata()])
        im.save(OUT + 'bmp%d.png' % n)
    if t in (12, 14) and n not in (2, 137, 142):
        if t == 14:
            head, i = d[6:14], struct.unpack_from('<H', d, 18)[0]
            raw = ic[i]
        else:
            raw = cu[struct.unpack_from('<H', d, 18)[0]]
            hot[n], raw, head = struct.unpack_from('<HH', raw), raw[4:], struct.pack('<BBBBHH', 32, 32, 2, 0, 1, 1)
        im = Image.open(io.BytesIO(struct.pack('<HHH', 0, 1, 1) + head + struct.pack('<II', len(raw), 22) + raw)).convert('RGBA')
        im.save(OUT + ('icon%d.png' if t == 14 else 'cur%d.png') % n)
open(OUT + 'cursors.json', 'w').write(json.dumps(hot))
print(sorted(os.listdir(OUT)), hot)
