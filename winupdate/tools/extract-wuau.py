#!/usr/bin/python3 -I
"""Dump the dialog templates, strings, icons and bitmaps of Win2K SP4's wuaucpl.cpl / wuauclt.exe (from the CD image
already in whatsthis/src/iso) in the text format cpl2's w2kdlg.py reads. Data only; nothing is executed.
usage: extract-wuau.py PE.py-DIR FILE.cpl OUTDIR"""
import os, struct, sys
sys.path.insert(0, sys.argv[1])
import pe
f, out = sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
p = pe.PE(f)
esc = lambda s: s.replace('\\', '\\\\').replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')
def dlg(d):
    ex = struct.unpack_from('<HH', d, 0) == (1, 0xffff)
    if ex:
        _, _, _, exs, st, n, x, y, cx, cy = struct.unpack_from('<HHIIIHhhhh', d, 0); o = 26
    else:
        st, exs, n, x, y, cx, cy = struct.unpack_from('<IIHhhhh', d, 0); o = 18
    _, o = pe._sz(d, o); _, o = pe._sz(d, o); title, o = pe._sz(d, o)
    font = ''
    if st & 0x40:
        pt = struct.unpack_from('<H', d, o)[0]; o += 2 + (4 if ex else 0); font, o = pe._sz(d, o); font = '%s %d' % (font, pt)
    L = ["DIALOG %d,%d %dx%d style=%08x title='%s' font=%s" % (x, y, cx, cy, st, esc(str(title)), font)]
    for i in range(n):
        o = pe._al(o)
        if ex:
            _, cex, cst, x, y, cx, cy, cid = struct.unpack_from('<IIIhhhhI', d, o); o += 24
        else:
            cst, cex, x, y, cx, cy, cid = struct.unpack_from('<IIhhhhH', d, o); o += 18
        c, o = pe._sz(d, o)
        c = pe.CLS.get(c, str(c)) if isinstance(c, int) else c
        t, o = pe._sz(d, o)
        extra, = struct.unpack_from('<H', d, o); o += 2 + extra
        L.append("  %-18s id=%-6d %4d,%4d %4dx%-4d style=%08x ex=%08x '%s'" % (c, cid, x, y, cx, cy, cst, cex, esc(t) if isinstance(t, str) else '#%d' % t))
    return '\n'.join(L) + '\n'
icons, groups = {}, {}
for t, n, l, data in p.resources():
    if t == 5:
        open('%s/DIALOG_%s.txt' % (out, n), 'w').write(dlg(data))
    elif t == 3: icons[n] = data
    elif t == 14: groups[n] = data
    elif t == 2:
        hs, = struct.unpack_from('<I', data, 0); bc, = struct.unpack_from('<H', data, 14); cu, = struct.unpack_from('<I', data, 32)
        off = 14 + hs + 4 * (cu or (1 << bc if bc <= 8 else 0))
        open('%s/bitmap-%s.bmp' % (out, n), 'wb').write(b'BM' + struct.pack('<IHHI', 14 + len(data), 0, 0, off) + data)
    elif t not in (6, 16, 24): open('%s/res-%s-%s.bin' % (out, t, n), 'wb').write(data)
for g, d in groups.items():
    n, = struct.unpack_from('<H', d, 4); ents = [struct.unpack_from('<BBBBHHIH', d, 6 + 14 * i) for i in range(n)]
    o = 6 + 16 * n; h = struct.pack('<HHH', 0, 1, n); body = b''
    for e in ents:
        im = icons[e[7]]; h += struct.pack('<BBBBHHII', *e[:6], len(im), o + len(body)); body += im
    open('%s/icon-%s.ico' % (out, g), 'wb').write(h + body)
with open(out + '/strings.txt', 'w') as fo:
    for k, v in sorted(p.strings().items()): fo.write('%5d %s\n' % (k, esc(v)))
