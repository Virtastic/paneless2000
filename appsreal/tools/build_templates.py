#!/usr/bin/env python3
"""build_templates.py EXPDIR: Notepad's, WordPad's, Magnifier's and comdlg32's dialog layouts and strings as text files in cpl2's
format (rootfs/usr/share/paneless/cpl2/dlg). Parses resources only; the programs stay in scratch. Run with python3 -I."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '../../accessories2/tools'))
import struct
from pe import PE
src = open(os.path.join(HERE, '../../accessories2/tools/build_assets.py'), encoding='utf-8').read()
a = src.index('CLS = {0x80'); b = src.index('MODULES = {')
code = src[a:b].replace("DLG = os.path.join(ROOT, 'usr/share/paneless/cpl2/dlg')", '')
exec(code)
DLG = os.path.join(HERE, '../rootfs/usr/share/paneless/cpl2/dlg')


def layout(d):
    """The template, with two changes for cpl2's renderer: group boxes first (there they would cover the check boxes they
    surround and take their clicks), and no space in a class name."""
    head, *rows = template(d).replace('  Link Window ', '  LinkWindow  ').rstrip('\n').split('\n')
    group = [r for r in rows if r.split()[0] == 'BUTTON' and int(re.search(r'style=([0-9a-f]+)', r).group(1), 16) & 15 == 7]
    return '\n'.join([head] + group + [r for r in rows if r not in group]) + '\n'


WANT = {'notepad.exe': ('notepad', (12, 14), True), 'wordpad.exe': ('wordpad', (143, 145, 151, 158, 159, 160), True),
        'magnify.exe': ('magnify', (100, 102, 107), True), 'comdlg32.dll': ('comdlg32', (1540, 1541), False),
        'oledlg.dll': ('oledlg', (1000, 1003), False)}
for f, (m, ids, strs) in WANT.items():
    p = PE(os.path.join(sys.argv[1], f)); os.makedirs(os.path.join(DLG, m), exist_ok=True)
    for t, n, l, d in p.resources():
        if t == 5 and n in ids:
            open(os.path.join(DLG, m, 'DIALOG_%s.txt' % n), 'w', encoding='utf-8').write(layout(d))
    if strs:
        with open(os.path.join(DLG, m, 'strings.txt'), 'w', encoding='utf-8') as fo:
            for k, v in sorted(p.strings().items()):
                fo.write('%d %s\n' % (k, esc(v)))
