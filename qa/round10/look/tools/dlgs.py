#!/usr/bin/env python3
"""dlgs.py FILE...            : every dialog template of the CD files: number, title, size in px, and the font Windows 2000 draws it with
dlgs.py --dump ID FILE       : one template with all its controls in px (x, y, w, h = MulDiv of each number, as the dialog manager does)
Font: "MS Shell Dlg" is Microsoft Sans Serif, but templates with DS_SHELLFONT (style bits 0x48) get MS Shell Dlg 2 = Tahoma."""
import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def res(d, want):
    pe = struct.unpack_from('<I', d, 60)[0]; n = struct.unpack_from('<H', d, pe + 6)[0]; opt = struct.unpack_from('<H', d, pe + 20)[0]
    rva = struct.unpack_from('<I', d, pe + 24 + 96 + 16)[0]; secs = [struct.unpack_from('<IIII', d, pe + 24 + opt + 40 * i + 8) for i in range(n)]
    off = lambda r: next(r - va + ro for vs, va, rs, ro in secs if va <= r < va + max(vs, rs)); b = off(rva)
    def ent(o):
        a, c = struct.unpack_from('<HH', d, o + 12)
        return [struct.unpack_from('<II', d, o + 16 + 8 * i) for i in range(a + c)]
    for t, o in ent(b):
        if t != want: continue
        for i, o2 in ent(b + (o & 0x7fffffff)):
            for l, o3 in ent(b + (o2 & 0x7fffffff)):
                r, s = struct.unpack_from('<II', d, b + o3)
                if i >> 31:
                    p = b + (i & 0x7fffffff); k = struct.unpack_from('<H', d, p)[0]; i = d[p + 2:p + 2 + 2 * k].decode('utf-16le')
                yield i, d[off(r):off(r) + s]; break
def sz(d, p):
    if d[p:p + 2] == b'\xff\xff': return '#%d' % struct.unpack_from('<H', d, p + 2)[0], p + 4
    e = p
    while d[e:e + 2] != b'\0\0': e += 2
    return d[p:e].decode('utf-16le', 'replace'), e + 2
CLS = {'#128': 'BUTTON', '#129': 'EDIT', '#130': 'STATIC', '#131': 'LISTBOX', '#132': 'SCROLLBAR', '#133': 'COMBOBOX'}
def parse(m):
    ex = struct.unpack_from('<HH', m, 0) == (1, 0xffff)
    if ex: _, _, hid, exs, st, n, x, y, w, h = struct.unpack_from('<HHIIIHhhhh', m, 0); p = 26
    else: st, exs, n, x, y, w, h = struct.unpack_from('<IIHhhhh', m, 0); p = 18
    _, p = sz(m, p); _, p = sz(m, p); title, p = sz(m, p); font, pt = 'System', 0
    if st & 0x40:
        pt = struct.unpack_from('<H', m, p)[0]; p += 6 if ex else 2; font, p = sz(m, p)
    c = []
    for _ in range(n):
        p = (p + 3) & ~3
        if ex: _, e, s, cx, cy, cw, ch, i = struct.unpack_from('<IIIhhhhI', m, p); p += 24
        else: s, e, cx, cy, cw, ch, i = struct.unpack_from('<IIhhhhH', m, p); p += 18
        k, p = sz(m, p); t, p = sz(m, p); q = struct.unpack_from('<H', m, p)[0]; p += 2 + (q if ex else q)
        c.append((CLS.get(k, k), i & 0xffff, cx, cy, cw, ch, s, e, t))
    return dict(style=st, ex=exs, w=w, h=h, title=title, font=font, pt=pt, ctrls=c)
def face(t):
    if t['font'].lower() in ('ms shell dlg', 'ms shell dlg 2'): return 'Tahoma' if t['font'][-1] == '2' or t['style'] & 0x48 == 0x48 else 'Microsoft Sans Serif'
    return t['font']
def md(v, n, d): return (abs(v) * n + d // 2) // d * (1 if v >= 0 else -1)
X = lambda v: md(v, 6, 4)
Y = lambda v: md(v, 13, 8)
if __name__ == '__main__':
    a = sys.argv[1:]; dump = None
    if a[0] == '--dump': dump = a[1]; a = a[2:]
    for f in a:
        try: rs = list(res(open(f, 'rb').read(), 5))
        except Exception: continue
        for i, m in rs:
            try: t = parse(m)
            except Exception as e: print('%s\t%s\t!! %s' % (os.path.basename(f), i, e)); continue
            if dump is None: print('%s\t%s\t%s %d\t%dx%d\t%s' % (os.path.basename(f), i, face(t), t['pt'], X(t['w']), Y(t['h']), t['title']))
            elif str(i) == dump:
                print(i, repr(t['title']), face(t), t['pt'], 'client %dx%d' % (X(t['w']), Y(t['h'])), 'style %08x ex %08x' % (t['style'], t['ex']))
                for k, n, x, y, w, h, s, e, tx in t['ctrls']: print('  %-18s %5d  x %3d y %3d  %3dx%-3d  %08x %s' % (k, n, X(x), Y(y), X(w), Y(h), s, repr(tx)))
