#!/usr/bin/env python3
"""resdump.py FILE OUTDIR: dump a PE's resources as data: menus, dialogs, strings, accelerators to <name>.txt,
bitmaps/custom types to files. Parses only; run with python3 -I."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pe import PE, parse_dialog

f, out = sys.argv[1:3]
nm = os.path.basename(f).lower()
os.makedirs(out, exist_ok=True)
pe = PE(f)
T = open(os.path.join(out, nm + '.txt'), 'w')


def menu(d):
    ver, off = struct.unpack_from('<HH', d, 0)
    o = 4 + off
    if ver == 1:
        o = 4 + off
        def ex(o, ind):
            while True:
                o = (o + 3) & ~3
                ty, st, i, fl = struct.unpack_from('<IIIH', d, o); o += 14
                s = o
                while struct.unpack_from('<H', d, o)[0]: o += 2
                t = d[s:o].decode('utf-16le'); o += 2
                print('  ' * ind + repr(t), 'id=%d type=%x state=%x' % (i, ty, st), file=T)
                if fl & 1:
                    o = (o + 3) & ~3; o += 4
                    o = ex(o, ind + 1)
                if fl & 0x80: return o
        ex(o, 1); return
    def rec(o, ind):
        while True:
            fl, = struct.unpack_from('<H', d, o); o += 2
            i = None
            if not fl & 0x10:
                i, = struct.unpack_from('<H', d, o); o += 2
            s = o
            while struct.unpack_from('<H', d, o)[0]: o += 2
            t = d[s:o].decode('utf-16le'); o += 2
            print('  ' * ind + (repr(t) if t or fl & 0x10 else '---'), '' if i is None else 'id=%d' % i,
                  'GRAYED' if fl & 3 else '', 'CHECKED' if fl & 8 else '', file=T)
            if fl & 0x10: o = rec(o, ind + 1)
            if fl & 0x80: return o
    rec(o, 1)


NAMES = {1: 'CURSOR', 2: 'BITMAP', 3: 'ICON', 4: 'MENU', 5: 'DIALOG', 6: 'STRING', 9: 'ACCEL', 12: 'GCUR', 14: 'GICON', 16: 'VERSION'}
seen = {}
for t, n, l, d in pe.resources():
    seen.setdefault(t, []).append((n, l, len(d)))
    if t == 4:
        print('\nMENU', n, 'lang', l, file=T)
        try: menu(d)
        except Exception as e: print('  ERR', e, file=T)
    elif t == 5:
        try: g = parse_dialog(d)
        except Exception as e: print('\nDIALOG', n, 'ERR', e, file=T); continue
        ex = struct.unpack_from('<HH', d, 0) == (1, 0xffff)
        r = struct.unpack_from('<hhhh', d, 18 if ex else 10)
        print('\nDIALOG', n, repr(g['title']), 'style=%08x' % g['style'], 'rect', r, file=T)
        for c in g['ctrls']:
            print('  %-6s %-10s %-20s %08x %r' % (c['id'], c['cls'], c['rect'], c['style'], c['text']), file=T)
    elif t == 9:
        print('\nACCEL', n, file=T)
        for i in range(len(d) // 8):
            fl, k, c = struct.unpack_from('<HHH', d, 8 * i)
            print('   %s%s%s %s -> %d' % ('Ctrl+' if fl & 8 else '', 'Shift+' if fl & 4 else '', 'Alt+' if fl & 16 else '',
                  repr(chr(k)) if not fl & 1 else 'VK_%02x(%s)' % (k, chr(k) if 48 <= k < 91 else ''), c), file=T)
    elif t == 2 or isinstance(t, str):
        fn = os.path.join(out, '%s-%s-%s-%s' % (nm, NAMES.get(t, t), n, l))
        if t == 2:
            hs, = struct.unpack_from('<I', d, 0)
            if hs == 12:                      # BITMAPCOREHEADER (cards.dll): 16-bit fields, RGB triples
                w, h, pl, bpp = struct.unpack_from('<hhHH', d, 4); nc = 1 << bpp if bpp <= 8 else 0; ent = 3
            else:
                w, h, pl, bpp = struct.unpack_from('<iiHH', d, 4); ent = 4
                nc = struct.unpack_from('<I', d, 32)[0] or (1 << bpp if bpp <= 8 else 0)
            d = b'BM' + struct.pack('<IHHI', 14 + len(d), 0, 0, 14 + hs + nc * ent) + d
            fn += '-%dx%dx%d.bmp' % (w, abs(h), bpp)
        open(fn, 'wb').write(d)
print('\nSTRINGS', file=T)
for k, v in sorted(pe.strings().items()):
    print('  ', k, repr(v), file=T)
print('\nTYPES', file=T)
for t, v in seen.items():
    print('  ', NAMES.get(t, t), v, file=T)
