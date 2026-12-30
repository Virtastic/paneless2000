#!/usr/bin/env python3
"""svcglyphs.py OUT [BUILD_ICONS.PY] : Start, Pause and Restart Service as on the Resource Kit's picture of Services (measured pixel by pixel);
with the second argument the table in admintools/tools/build_icons.py is brought in line too."""
import os, re, sys
from PIL import Image
def rows(*a, top=3):
    return ['.' * 16] * top + [r.ljust(16, '.') for r in a] + ['.' * 16] * (16 - top - len(a))
G = {'tb-start': rows(*['......' + 'k' * n for n in (1, 2, 3, 4, 5, 4, 3, 2, 1)]), 'tb-pause': rows(*['.....kk..kk'] * 9),
     'tb-restart': rows(*['..kkkkkkk..' + 'k' * n for n in (1, 2, 3, 4, 3, 2, 1)], top=4)}
for name, r in G.items():
    im = Image.new('RGBA', (16, 16))
    for y in range(16):
        for x in range(16):
            if r[y][x] == 'k':
                im.putpixel((x, y), (0, 0, 0, 255))
    for d, k in (('16', 1), ('16@2', 2)):
        os.makedirs(os.path.join(sys.argv[1], d), exist_ok=True)
        im.resize((16 * k, 16 * k), 0).save(os.path.join(sys.argv[1], d, name + '.png'), optimize=True)
if len(sys.argv) > 2:
    s = open(sys.argv[2]).read()
    for name, r in G.items():
        body = ',\n'.join('        ' + ', '.join(repr(v) for v in r[i:i + 4]) for i in range(0, 16, 4))
        s, n = re.subn(r"    '%s': \[\n.*?\]," % name, lambda m: "    '%s': [\n%s]," % (name, body), s, count=1, flags=re.S); assert n == 1
    open(sys.argv[2], 'w').write(s)
# the greyed "Up one level" was cut out of its picture one pixel too far to the left
old = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../admintools/rootfs/usr/local/share/paneless/admintools/icons')
for d, k in (('16', 1), ('16@2', 2)):
    a = Image.open(os.path.join(old, d, 'tb-up-dis.png')).convert('RGBA'); b = Image.new('RGBA', a.size); b.paste(a, (k, 0))
    b.save(os.path.join(sys.argv[1], d, 'tb-up-dis.png'), optimize=True)
