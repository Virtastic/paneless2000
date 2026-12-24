#!/usr/bin/env python3
"""The 16 px pictures of a connection's component list (Windows' own come from setupapi's class strip, a file we do not have):
taken from the real picture qa/round10/look/refs/lanprops.png. Internet Protocol is selected there, so every second pixel is navy:
the rest follows network/refs/beatty-2000scr10-networking-tab.gif, where the same picture stands on a plain bar."""
import os
import sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '../../../..')
real = Image.open(os.path.join(ROOT, 'qa/round10/look/refs/lanprops.png')).convert('RGB')
out = sys.argv[1]
W, G, K, S, O, Y = (255, 255, 255), (212, 208, 200), (0, 0, 0), (128, 128, 128), (128, 128, 0), (255, 255, 0)


def cut(name, x, y, ground):
    im = real.crop((x, y, x + 16, y + 16)).convert('RGBA')
    px, todo = im.load(), [(a, b) for a in range(16) for b in range(16) if a in (0, 15) or b in (0, 15)]
    seen = set()
    while todo:                                     # only the ground around the picture is empty
        p = todo.pop()
        if p in seen or not (0 <= p[0] < 16 and 0 <= p[1] < 16) or px[p][:3] != ground or not px[p][3]:
            continue
        seen.add(p)
        px[p] = (0, 0, 0, 0)
        todo += [(p[0] + 1, p[1]), (p[0] - 1, p[1]), (p[0], p[1] + 1), (p[0], p[1] - 1)]
    im.save(os.path.join(out, name + '-16.png'))


cut('netcomp-client', 44, 160, W)
cut('netcomp-service', 44, 177, W)
cut('netcomp-adapter', 30, 84, G)
rows = ['', '', 'ssss...sssssssss', 'gggWk.sWgggggggg', 'kkkgWkWskkkkkkkk', '...kgWsk', '....sgk', '....sgk', '...ooook', '...oWYok', '...oYYok',
        '...kkkkk', '....sgk', '....sgk', '', '']
im = Image.new('RGBA', (16, 16))
for y, r in enumerate(rows):
    for x, c in enumerate(r):
        if c != '.':
            im.putpixel((x, y), {'W': W, 'g': G, 'k': K, 's': S, 'o': O, 'Y': Y}[c] + (255,))
im.save(os.path.join(out, 'netcomp-protocol-16.png'))
bad = 0
for y in range(16):                                 # every pixel the real bar leaves visible must be the same
    for x in range(16):
        p, q = im.getpixel((x, y)), real.getpixel((44 + x, 194 + y))
        if q != (10, 36, 106) and q != (p[:3] if p[3] else W):
            bad += 1
            print('protocol', x, y, p, q)
print('protocol: %d of the visible pixels differ' % bad)
