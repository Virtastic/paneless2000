#!/usr/bin/env python3
"""Dialog templates of a Win2K module in cpl2's text format (one control a line, dialog units).
usage: python3 -I dlgdump.py <project> <module file> <id> [<out dir>]"""
import os, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1] + '/whatsthis/tools')
import pe
want = int(sys.argv[3])
f = pe.PE(sys.argv[2])
d = f.dialogs()[want]
key = d['title'].encode('utf-16le') + b'\0\0'
for r in f.resources():                                  # the raw template, for its size and ex-styles
    pass
i = f.b.find(key)
while i >= 0:
    st, ex, n, x, y, cx, cy = struct.unpack_from('<IIHhhhh', f.b, i - 22)
    if d['style'] in (st, ex) and n == len(d['ctrls']): break      # DIALOG: style, ex; DIALOGEX: ex, style
    i = f.b.find(key, i + 2)
assert i >= 0, 'header not found'
esc = lambda s: s.replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')
out = ["DIALOG %d,%d %dx%d style=%08x title='%s' font=MS Shell Dlg 8" % (x, y, cx, cy, d['style'], d['title'])]
for c in d['ctrls']:
    a = c['rect']
    out.append("  %-18s id=%-5d %3d,%4d  %3dx%-3d  style=%08x ex=00000000 '%s'" % (
        c['cls'], c['id'] & 0xffff, a[0], a[1], a[2], a[3], c['style'], esc(c['text'])))
t = '\n'.join(out) + '\n'
print(t)
if len(sys.argv) > 4:
    os.makedirs(sys.argv[4], exist_ok=True)
    open(os.path.join(sys.argv[4], 'DIALOG_%d.txt' % want), 'w').write(t)
