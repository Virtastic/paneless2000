#!/usr/bin/env python3
"""px.py PICTURE X Y W H : the pixels as letters, one per colour (magick reads the picture)"""
import subprocess, sys
f, x, y, w, h = sys.argv[1], *map(int, sys.argv[2:6])
d = subprocess.run(['magick', f, '-crop', '%dx%d+%d+%d' % (w, h, x, y), '+repage', '-depth', '8', 'rgb:-'], capture_output=True).stdout
known = {(255, 255, 255): '.', (0, 0, 0): '#', (212, 208, 200): '-', (192, 192, 192): '-', (128, 128, 128): '+', (10, 36, 106): 'N', (64, 64, 64): '='}
names = {}
for j in range(h):
    row = ''
    for i in range(w):
        c = tuple(d[3 * (j * w + i):3 * (j * w + i) + 3]); row += known.get(c) or names.setdefault(c, chr(97 + len(names) % 26))
    print('%4d %s' % (y + j, row))
print(' ' * 5 + 'x from', x, {v: '%02x%02x%02x' % k for k, v in names.items()} if len(names) < 12 else '')
