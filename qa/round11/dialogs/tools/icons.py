#!/usr/bin/env python3
"""icons.py FILE PREFIX OUTDIR [ID...] : the 32 px icons (most colours) of a CD file as PREFIX-ID-32.png and doubled @2; with --bmp: its bitmaps as PREFIX-ID.png"""
import sys, os, struct, io
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../round10/look/tools'))
import dlgs
from PIL import Image
a = [x for x in sys.argv[1:] if x != '--bmp']; d = open(a[0], 'rb').read(); want = a[3:]
def save(im, n):
    im.save(os.path.join(a[2], n + '.png')); im.resize((im.width * 2, im.height * 2), 0).save(os.path.join(a[2], n + '@2.png')); print(n, im.size)
if '--bmp' in sys.argv:
    for i, m in dlgs.res(d, 2):
        if want and str(i) not in want: continue
        hs, w, h, pl, bpp, comp, sz, _, _, used, _ = struct.unpack_from('<IiiHHIIiiII', m)
        off = 14 + hs + (used or (1 << bpp if bpp <= 8 else 0)) * 4
        save(Image.open(io.BytesIO(struct.pack('<2sIHHI', b'BM', 14 + len(m), 0, 0, off) + m)).convert('RGB'), '%s-%s' % (a[1], i))
else:
    ic = {str(i): m for i, m in dlgs.res(d, 3)}
    for i, m in dlgs.res(d, 14):
        if want and str(i) not in want: continue
        best = None
        for k in range(struct.unpack_from('<H', m, 4)[0]):
            w, h, c, _, pl, bpp, n, rid = struct.unpack_from('<BBBBHHIH', m, 6 + 14 * k)
            if w == 32 and (best is None or bpp > best[0]): best = (bpp, w, h, c, pl, n, rid)
        if best:
            bpp, w, h, c, pl, n, rid = best; data = ic[str(rid)]
            save(Image.open(io.BytesIO(struct.pack('<HHH', 0, 1, 1) + struct.pack('<BBBBHHII', w, h, c, 0, pl, bpp, len(data), 22) + data)).convert('RGBA'), '%s-%s-32' % (a[1], i))
