#!/usr/bin/env python3
"""fontmatch.py img x0,y0,x1,y1 text [img box text ...]: which pixel font is this text?  Renders the text in Tahoma 8 and
Microsoft Sans Serif 8 (the tree's pixel fonts), slides each over the crop, prints the wrong pixels of the best fit."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
F = {'Tahoma': '/fonts/rootfs/usr/share/fonts/truetype/paneless/PANELESS-Tahoma11-Regular.ttf',
     'MS Sans Serif': '/cmd/rootfs/usr/share/fonts/truetype/paneless/PANELESS-MSSansSerif8.ttf'}
for img, box, text in zip(*[iter(sys.argv[1:])] * 3):
    im = Image.open(img).convert('RGB').crop(tuple(map(int, box.split(',')))); W, H = im.size
    dark = {(x, y) for x in range(W) for y in range(H) if sum(im.getpixel((x, y))) < 200}
    res = {}
    for n, f in F.items():
        g = Image.new('L', (400, 30)); ImageDraw.Draw(g).text((2, 2), text, 255, ImageFont.truetype(P + f, 11))
        ink = [(x, y) for x in range(400) for y in range(30) if g.getpixel((x, y)) > 127]
        x0, y0 = min(x for x, _ in ink), min(y for _, y in ink); ink = {(x - x0, y - y0) for x, y in ink}
        w, h = max(x for x, _ in ink) + 1, max(y for _, y in ink) + 1
        best = min(((len({(x + dx, y + dy) for x, y in ink} ^ {p for p in dark if dx <= p[0] < dx + w and dy <= p[1] < dy + h}), dx, dy)
                    for dx in range(max(1, W - w + 1)) for dy in range(max(1, H - h + 1))), default=None)
        res[n] = '%d of %d px wrong at %s' % (best[0], len(ink), best[1:]) if best else 'too wide'
    print('%-28s %-34r %s' % (os.path.basename(img)[4:32], text, res))
