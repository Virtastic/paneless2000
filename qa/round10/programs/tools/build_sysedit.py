#!/usr/bin/env python3
"""build_sysedit.py SYSEDIT.EXE: dialogs, texts and icons of the System Configuration Editor. It is a 16-bit program (NE), which the other
tools of the project do not read. Parsed as data; nothing is executed."""
import io
import os
import struct
import sys
from PIL import Image

H = os.path.dirname(os.path.abspath(__file__))
OUT = H + '/../rootfs/usr/share/paneless/cpl2/dlg/sysedit/'
d = open(sys.argv[1], 'rb').read()
ne = struct.unpack_from('<I', d, 0x3c)[0]
rt = ne + struct.unpack_from('<H', d, ne + 0x24)[0]
shift, o, res = struct.unpack_from('<H', d, rt)[0], rt + 2, {}
while True:
    t, n = struct.unpack_from('<HH', d, o)
    if not t:
        break
    o += 8
    for _ in range(n):
        off, size, _f, i = struct.unpack_from('<HHHH', d, o)
        o += 12
        res[t & 0x7fff, i & 0x7fff] = d[off << shift:(off + size) << shift]


def z(b, p):
    e = b.index(0, p)
    return b[p:e].decode('cp1252'), e + 1


os.makedirs(OUT, exist_ok=True)
KIND = {0x80: 'BUTTON', 0x81: 'EDIT', 0x82: 'STATIC', 0x83: 'LISTBOX'}
for dlg in (300, 400):
    b = res[5, dlg]
    style, n, x, y, w, h = struct.unpack_from('<IBhhhh', b)
    p = 13
    _m, p = z(b, p)
    _c, p = z(b, p)
    title, p = z(b, p)
    p += 2
    _face, p = z(b, p)
    out = ["DIALOG %d,%d %dx%d style=%08x title=%r font=MS Shell Dlg 8" % (x, y, w, h, style, title)]
    for _ in range(n):
        x, y, w, h, i, st = struct.unpack_from('<hhhhHI', b, p)
        kind = KIND[b[p + 14]]
        p += 15
        if b[p] == 0xff:
            s, p, i, w, h = '', p + 3, 9001, 22, 20     # the program's icon: gets a number of its own and its real size
        else:
            s, p = z(b, p)
        p += 1 + b[p]
        out.append("  %-18s id=%-5d %3d,%3d  %-8s style=%08x ex=00000000 %r" % (kind, i, x, y, '%dx%d' % (w, h), st, s))
    open(OUT + 'DIALOG_%d.txt' % dlg, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
lines = []
for (t, i), b in sorted(res.items()):
    if t == 6:
        p = 0
        for k in range(16):
            s = b[p + 1:p + 1 + b[p]].decode('cp1252')
            p += 1 + b[p]
            if s:
                lines.append('%d %s' % ((i - 1) * 16 + k, s.replace('\\', '\\\\').replace('\n', '\\n').replace('\r', '')))
open(OUT + 'strings.txt', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
print('\n'.join(lines))


def icon(group):
    g, best = res[14, group], None
    for k in range(struct.unpack_from('<H', g, 4)[0]):
        w, h, c, _r, pl, bits, size, i = struct.unpack_from('<BBBBHHIH', g, 6 + 14 * k)
        print('group', group, w, h, c, size, i)
        ico = struct.pack('<HHH', 0, 1, 1) + struct.pack('<BBBBHHII', w, h, c, 0, pl, bits, size, 22) + res[3, i][:size]
        im = Image.open(io.BytesIO(ico)).convert('RGBA')
        best = best if best is not None and best.width == 32 else im
    return best


for group in (1, 2):
    im = icon(group)
    if im is not None:
        if im.width == 64:
            im = im.resize((32, 32), Image.Resampling.LANCZOS)
        for s in (16, 32, 48):
            a = im.resize((s, s), Image.Resampling.LANCZOS if s < 32 else Image.Resampling.NEAREST if s == 32 else Image.Resampling.BICUBIC)
            for f, k in ((str(s), 1), (str(s) + '@2', 2)):
                n = s * k
                b = im if n == 32 else im.resize((n, n), Image.Resampling.NEAREST) if n == 64 else a.resize((n, n), Image.Resampling.NEAREST)
                if group == 1:
                    q = H + '/../rootfs/usr/share/icons/Win2K/%dx%d%s/apps/paneless-sysedit.png' % (s, s, '@2' if k == 2 else '')
                    os.makedirs(os.path.dirname(q), exist_ok=True)
                    b.save(q, optimize=True)
                if s < 48:
                    q = H + '/../rootfs/usr/local/share/paneless/admintools/icons/%s/sysedit%s.png' % (f, '' if group == 1 else '-file')
                    os.makedirs(os.path.dirname(q), exist_ok=True)
                    b.save(q, optimize=True)
