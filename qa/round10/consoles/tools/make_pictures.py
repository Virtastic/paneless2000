#!/usr/bin/env python3
"""make_pictures.py RES OUT: the bitmaps of mmc.exe (145) and mmcndmgr.dll (230, 1073, 216-229) as PNG. RES holds them as <file>-<id>.bmp."""
import os
import sys

from PIL import Image, ImageDraw

res, out = sys.argv[1:3]
im = Image.open(os.path.join(res, 'mmc-145.bmp')).convert('RGBA')
for i, name in enumerate(('tb-con-new', 'tb-con-open', 'tb-con-save', 'tb-con-window')):
    c = Image.new('RGBA', (18, 18), (192, 192, 192, 255))       # a border, so that the fill goes all around
    c.paste(im.crop((16 * i, 0, 16 * i + 16, 16)), (1, 1))
    ImageDraw.floodfill(c, (0, 0), (0, 0, 0, 0))
    c = c.crop((1, 1, 17, 17))
    c.save(os.path.join(out, 'icons/16', name + '.png'))
    c.resize((32, 32), Image.NEAREST).save(os.path.join(out, 'icons/16@2', name + '.png'))
for n in [230, 1073] + list(range(216, 230)):
    p = Image.open(os.path.join(res, 'mmcn-%d.bmp' % n)).convert('RGBA')
    p.putdata([(0, 0, 0, 0) if q[:3] == (255, 0, 255) else q for q in p.getdata()])
    p.save(os.path.join(out, 'mmc', '%d.png' % n))
