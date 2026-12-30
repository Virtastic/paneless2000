#!/tmp/paneless-scratch/venv/bin/python
"""compare-pictures.py SHOTDIR OUT: real update.exe (left, refs/) beside ours (right, whole-screen pictures cut to the window)."""
import os, sys
from PIL import Image, ImageDraw
H = os.path.dirname(os.path.abspath(__file__)) + '/..'; d, out = sys.argv[1:3]
PAIRS = [('updateexe-5', 'extract'), ('updateexe-6', 'welcome'), ('updateexe-8', 'options'), ('updateexe-13', 'progress'), ('updateexe-18', 'done')]
def window(im):
    """the window: the biggest box that differs from the plain desktop colour"""
    im = im.convert('RGB'); bg = im.getpixel((im.width - 5, 5)); px = im.load(); w, h = im.size; dif = lambda x, y: px[x, y] != bg
    cols = [x for x in range(150, w) if sum(dif(x, y) for y in range(60, h - 70, 7)) > 10]; rows = [y for y in range(60, h - 70) if sum(dif(x, y) for x in range(cols[0], cols[-1], 7)) > 20]
    return im.crop((cols[0], rows[0], cols[-1] + 1, rows[-1] + 1))
for r, o in PAIRS:
    a = Image.open('%s/refs/%s.png' % (H, r)).convert('RGB'); b = window(Image.open('%s/%s.png' % (d, o))); print(o, a.size, b.size)
    c = Image.new('RGB', (a.width + b.width + 30, max(a.height, b.height) + 20), (58, 110, 165)); c.paste(a, (10, 10)); c.paste(b, (a.width + 20, 10)); c.save('%s/compare-%s.png' % (out, o))
