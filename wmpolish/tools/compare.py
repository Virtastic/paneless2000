#!/usr/bin/env python3
"""compare.py OUT.png TITLE ZOOM PANEL... ; PANEL = "label=path[@x0,y0,x1,y1]"
Side-by-side panels (each optionally cropped) on a #3a6ea5 sheet; ZOOM = "w,h" (e.g. 60,26): adds a 4x
nearest-neighbour strip of each panel's top-left and top-right w x h corner (frame/caption metrics), or
"crop:x0,y0,x1,y1" to zoom one region (same coordinates in every panel), or "none"."""
import sys
from PIL import Image, ImageDraw, ImageFont
out, title, zoom = sys.argv[1:4]
panels = []
for spec in sys.argv[4:]:
    lab, p = spec.split('=', 1)
    crop = None
    if '@' in p:
        p, c = p.rsplit('@', 1); crop = tuple(int(v) for v in c.split(','))
    im = Image.open(p).convert('RGB')
    panels.append((lab, im.crop(crop) if crop else im))
try:
    f = ImageFont.truetype('DejaVuSans.ttf', 13)
except OSError:
    f = ImageFont.load_default()
pad, top = 12, 44
def zooms(im):
    if zoom == 'none':
        return []
    if zoom.startswith('crop:'):
        x0, y0, x1, y1 = (int(v) for v in zoom[5:].split(','))
        z = im.crop((x0, y0, x1, y1)); return [z.resize((z.width * 4, z.height * 4), Image.NEAREST)]
    w, h = (int(v) for v in zoom.split(','))
    a = im.crop((0, 0, w, h)); b = im.crop((im.width - w, 0, im.width, h))
    return [a.resize((w * 4, h * 4), Image.NEAREST), b.resize((w * 4, h * 4), Image.NEAREST)]
cols = []
for lab, im in panels:
    zs = zooms(im)
    cw = max([im.width] + [z.width for z in zs])
    ch = im.height + sum(z.height + 18 for z in zs)
    cols.append((lab, im, zs, cw, ch))
Wd = sum(c[3] for c in cols) + pad * (len(cols) + 1)
Ht = max(c[4] for c in cols) + top + pad * 2
c = Image.new('RGB', (Wd, Ht), (58, 110, 165)); d = ImageDraw.Draw(c)
d.text((pad, 4), title, fill='white', font=f)
x = pad
for lab, im, zs, cw, ch in cols:
    d.text((x, 24), lab, fill='white', font=f)
    c.paste(im, (x, top)); y = top + im.height + 6
    for i, z in enumerate(zs):
        d.text((x, y), 'x4 ' + (['top-left', 'top-right'][i] if len(zs) == 2 else 'zoom'), fill='white', font=f)
        c.paste(z, (x, y + 16)); y += z.height + 18
    x += cw + pad
c.save(out, optimize=True)
