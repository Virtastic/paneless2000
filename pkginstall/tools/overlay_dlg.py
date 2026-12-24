#!/usr/bin/env python3
"""Overlay the control rectangles of an original Win2K DIALOG template on a screenshot of our dialog.
usage: overlay_dlg.py DIALOG.txt shot.png WIN_X WIN_Y OUT.png [client_dx client_dy]
Dialog units -> px as w2kdlg does for Tahoma 8 at 96 dpi: x=(x*6+2)//4, y=(y*13+4)//8."""
import re, sys
from PIL import Image, ImageDraw

tpl, shot, wx, wy, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
dx, dy = (int(sys.argv[6]), int(sys.argv[7])) if len(sys.argv) > 7 else (3, 22)   # frame + caption
X = lambda v: (v * 6 + 2) // 4
Y = lambda v: (v * 13 + 4) // 8
lines = open(tpl).read().splitlines()
m = re.match(r'DIALOG \S+ (\d+)x(\d+)', lines[0])
w, h = X(int(m.group(1))), Y(int(m.group(2)))
im = Image.open(shot).convert('RGB').crop((wx, wy, wx + w + dx + 3, wy + h + dy + 3))
ov = im.copy(); d = ImageDraw.Draw(ov)
for ln in lines[1:]:
    m = re.search(r'(-?\d+),\s*(-?\d+)\s+(\d+)x(\d+)', ln)
    if not m:
        continue
    x, y, cw, ch = map(int, m.groups())
    d.rectangle([dx + X(x), dy + Y(y), dx + X(x) + X(cw) - 1, dy + Y(y) + Y(ch) - 1], outline=(255, 0, 0))
d.rectangle([dx, dy, dx + w - 1, dy + h - 1], outline=(0, 160, 0))
both = Image.new('RGB', (im.width * 2 + 12, im.height), 'white')
both.paste(im, (0, 0)); both.paste(ov, (im.width + 12, 0))
both.save(out)
