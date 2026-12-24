#!/usr/bin/env python3
"""dlgdump.py FILE.dll OUTDIR [ID ...]: dialog templates and strings of a Windows 2000 CD file in the text form that
cpl2's w2kdlg.py reads (DIALOG_n.txt, strings.txt). Without IDs: all dialogs. `-` as OUTDIR prints to the screen."""
import importlib.util, os, struct, sys
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../whatsthis/tools/pe.py')
sp = importlib.util.spec_from_file_location('pe', P); pe = importlib.util.module_from_spec(sp); sp.loader.exec_module(pe)


def q(s):
    return s.replace('\r\n', '\\r\\n').replace('\n', '\\n').replace('\t', '\\t').replace("'", "\\'") if isinstance(s, str) else '#%d' % s


def dump(d):
    ex = struct.unpack_from('<HH', d, 0) == (1, 0xffff)
    if ex:
        _, _, _h, exstyle, style, n, x, y, cx, cy = struct.unpack_from('<HHIIIHhhhh', d, 0); o = 26
    else:
        style, exstyle, n, x, y, cx, cy = struct.unpack_from('<IIHhhhh', d, 0); o = 18
    _m, o = pe._sz(d, o); _c, o = pe._sz(d, o); title, o = pe._sz(d, o)
    font = ''
    if style & 0x40:
        size = struct.unpack_from('<H', d, o)[0]
        o += 2 + (4 if ex else 0)
        name, o = pe._sz(d, o); font = '%s %d' % (name, size)
    out = ["DIALOG %d,%d %dx%d style=%08x title='%s' font=%s" % (x, y, cx, cy, style, q(title), font)]
    for _ in range(n):
        o = pe._al(o)
        if ex:
            _h, cex, cst, x, y, cx, cy, cid = struct.unpack_from('<IIIhhhhI', d, o); o += 24
        else:
            cst, cex, x, y, cx, cy, cid = struct.unpack_from('<IIhhhhH', d, o); o += 18
        c, o = pe._sz(d, o)
        c = pe.CLS.get(c, c)
        t, o = pe._sz(d, o)
        extra, = struct.unpack_from('<H', d, o); o += 2 + extra
        if cid in (0xffffffff, 0xffff):
            cid = 65535
        out.append("  %-18s id=%-5d %3d,%4d %4dx%-4d style=%08x ex=%08x '%s'" % (c, cid, x, y, cx, cy, cst, cex, q(t)))
    return '\n'.join(out) + '\n'


def main():
    f, out, ids = pe.PE(sys.argv[1]), sys.argv[2], sys.argv[3:]
    for t, n, l, data in f.resources():
        if t == 5 and (not ids or str(n) in ids):
            s = dump(data)
            if out == '-':
                print('#', n); print(s)
            else:
                os.makedirs(out, exist_ok=True)
                open(os.path.join(out, 'DIALOG_%s.txt' % n), 'w', encoding='utf-8').write(s)
    st = f.strings()
    body = ''.join('%d %s\n' % (k, q(st[k])) for k in sorted(st))
    if out == '-':
        if not ids:
            print(body)
    else:
        open(os.path.join(out, 'strings.txt'), 'w', encoding='utf-8').write(body)


main()
