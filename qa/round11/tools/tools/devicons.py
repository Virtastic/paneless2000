#!/usr/bin/env python3
"""devicons.py PICTURE OUT : the small icons of Device Manager. Windows does not shrink the big class icons for them, it has a strip of its own
(setupapi.dll). They are cut pixel for pixel out of a real picture (admintools/refs/web/w2kdevicemgr.png, a Windows 2000 machine called BOB),
as the toolbar pictures of the consoles were."""
import os, sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGBA')
ROWS = (('dev-computer', 'dev-system'), ('dev-disk',), ('dev-display',), ('dev-cdrom',), ('dev-hdc',), ('dev-floppy',), (), ('dev-keyboard',), ('dev-mouse',),
        ('dev-modem',), ('dev-monitor',), ('dev-net',))
for i, names in enumerate(ROWS):
    x, y = 303, 235 + 16 * i
    g = im.crop((x, y, x + 16, y + 16)); p = g.load()
    todo = [(a, b) for a in range(16) for b in range(16) if a in (0, 15) or b in (0, 15)]
    while todo:                                 # the white around the picture is the list, not the icon
        a, b = todo.pop()
        if 0 <= a < 16 and 0 <= b < 16 and p[a, b] == (255, 255, 255, 255):
            p[a, b] = (0, 0, 0, 0); todo += [(a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)]
    if names == ('dev-net',):                   # the edge of the list runs through its last line, which is empty
        for a in range(16): p[a, 15] = (0, 0, 0, 0)
    for n in names:
        for d, k in (('16', 1), ('16@2', 2)):
            os.makedirs(os.path.join(sys.argv[2], d), exist_ok=True)
            g.resize((16 * k, 16 * k), 0).save(os.path.join(sys.argv[2], d, n + '.png'), optimize=True)
