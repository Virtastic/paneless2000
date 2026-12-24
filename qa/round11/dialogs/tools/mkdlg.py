#!/usr/bin/env python3
"""mkdlg.py FILE ID [ID...] > text : dialog templates of a CD file in the text form that w2kdlg.py loads (one file per ID with --out FOLDER)"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../round10/look/tools'))
import dlgs
def esc(s): return s.replace("\\", "\\\\").replace("'", "\\'").replace("\r\n", "\\r\\n").replace("\n", "\\n").replace("\t", "\\t")
def text(t):
    o = ["DIALOG 0,0 %dx%d style=%08x title='%s' font=%s %d" % (t['w'], t['h'], t['style'], esc(t['title']), t['font'], t['pt'])]
    for k, n, x, y, w, h, s, e, tx in t['ctrls']:
        o.append("  %-18s id=%-5d %4d,%4d %4dx%-3d  style=%08x ex=%08x '%s'" % (k, n, x, y, w, h, s, e, esc(tx)))
    return '\n'.join(o) + '\n'
a = sys.argv[1:]; out = None
if a[0] == '--out': out = a[1]; a = a[2:]
for i, m in dlgs.res(open(a[0], 'rb').read(), 5):
    if str(i) in a[1:]:
        t = text(dlgs.parse(m))
        if out: open(os.path.join(out, 'DIALOG_%s.txt' % i), 'w', encoding='utf-8').write(t)
        else: sys.stdout.write(t)
