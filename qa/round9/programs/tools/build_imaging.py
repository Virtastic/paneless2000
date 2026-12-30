#!/usr/bin/env python3
"""build_imaging.py EXPDIR: Imaging's and ClipBook Viewer's toolbar pictures, dialog layouts and strings as data files.
EXPDIR holds kodakimg.exe, clipbrd.exe and imgcmn.dll, imgedit.ocx, imgthumb.ocx, imgscan.ocx, oiui400.dll unpacked from the
Windows 2000 CD. Resources are parsed, nothing is executed or copied. Run with python3 -I -B."""
import os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '../../../..'))
sys.path.insert(0, os.path.join(ROOT, 'accessories2/tools'))
from pe import PE
src = open(os.path.join(ROOT, 'accessories2/tools/build_assets.py'), encoding='utf-8').read()
a = src.index('CLS = {0x80'); b = src.index('MODULES = {')
exec(src[a:b].replace("DLG = os.path.join(ROOT, 'usr/share/paneless/cpl2/dlg')", ''))
c = src.index('def dib(d)'); d_ = src.index('def bmp(')
import io
from PIL import Image
exec(src[c:d_])
OUT = os.path.join(HERE, '../rootfs')
DLG = os.path.join(OUT, 'usr/share/paneless/cpl2/dlg')


def layout(d):
    head, *rows = template(d).rstrip('\n').split('\n')
    rows = [re.sub(r'^(\s+)(Custom Colors|Custom_Colors)', r'\1CustomColors', r) for r in rows]
    rows = [re.sub(r'(x1 +style=)50001007', r'\g<1>50000010', r) for r in rows]           # sunken and 1 dialog unit high: a groove
    group = [r for r in rows if r.split()[0] == 'BUTTON' and int(re.search(r'style=([0-9a-f]+)', r).group(1), 16) & 15 == 7]
    return '\n'.join([head] + group + [r for r in rows if r not in group]) + '\n'


WANT = {'kodakimg.exe': (133, 134, 136, 152, 175), 'imgcmn.dll': (3102, 3103, 3105, 3107, 3108), 'imgthumb.ocx': (201,),
        'imgscan.ocx': (211, 213, 226), 'imgedit.ocx': (), 'imgadmin.ocx': (219, 2000), 'clipbrd.exe': (300,),
        'oiui400.dll': ('IMAGESTAMPEDITDLG', 'LINEDIA', 'LINEDIATR', 'NOTEDIA', 'RECTDIA', 'RECTDIATR', 'RUBBERSTAMPATTRIBDLG',
                        'RUBBERSTAMPEDITDLG', 102)}
for f, ids in WANT.items():
    p = PE(os.path.join(sys.argv[1], f)); m = f.split('.')[0]; os.makedirs(os.path.join(DLG, m), exist_ok=True)
    for t, n, l, d in p.resources():
        if t == 5 and n in ids:
            open(os.path.join(DLG, m, 'DIALOG_%s.txt' % n), 'w', encoding='utf-8').write(layout(d))
    with open(os.path.join(DLG, m, 'strings.txt'), 'w', encoding='utf-8') as fo:
        for k, v in sorted(p.strings().items()):
            fo.write('%d %s\n' % (k, esc(v)))


def strip(f, rid, name):
    """A toolbar strip: C0C0C0 is the button's own colour; <name>-off.png is what DrawState makes of a greyed button."""
    for t, n, l, d in PE(os.path.join(sys.argv[1], f)).resources():
        if t == 2 and n == rid:
            im = dib(d).convert('RGB'); break
    w, h = im.size
    on = Image.new('RGBA', im.size); off = Image.new('RGBA', (w, h))
    q, g, o = im.load(), on.load(), off.load()
    dark = lambda c: c not in ((0xc0,) * 3, (0xff,) * 3)
    for y in range(h):
        for x in range(w):
            if q[x, y] != (0xc0,) * 3:
                g[x, y] = q[x, y] + (255,)
    for y in range(h):
        for x in range(w):
            if dark(q[x, y]):
                if x + 1 < w and y + 1 < h:
                    o[x + 1, y + 1] = (255, 255, 255, 255)
    for y in range(h):
        for x in range(w):
            if dark(q[x, y]):
                o[x, y] = (128, 128, 128, 255)
    out = os.path.join(OUT, 'usr/share/paneless-accessories', name)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    on.save(out + '.png', optimize=True); off.save(out + '-off.png', optimize=True)


for rid, n in ((128, 'std'), (143, 'std-g'), (137, 'std-l'), (155, 'std-lg'), (190, 'img'), (189, 'img-g'), (188, 'img-l'),
               (187, 'img-lg'), (185, 'ann'), (184, 'ann-g'), (183, 'ann-l'), (182, 'ann-lg'), (186, 'scan'), (179, 'scan-g'),
               (180, 'scan-l'), (181, 'scan-lg')):
    strip('kodakimg.exe', rid, 'imaging/' + n)
strip('clipbrd.exe', 6, 'clipbrd/tools')
