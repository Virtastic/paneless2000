#!/usr/bin/env python3
"""compare.py OUT REF OURS [--ref-scale F] [--crop X,Y,W,H] [--refcrop X,Y,W,H] [--titles A B] [--stack] [--zoom N]
Puts the real picture and ours side by side at the same scale (ours is reduced by F to match a reduced reference)."""
import argparse
from PIL import Image, ImageDraw, ImageFont
a = argparse.ArgumentParser(); a.add_argument('out'); a.add_argument('ref'); a.add_argument('ours')
a.add_argument('--ref-scale', type=float, default=1); a.add_argument('--our-scale', type=float, default=1); a.add_argument('--crop'); a.add_argument('--refcrop'); a.add_argument('--stack', action='store_true')
a.add_argument('--zoom', type=int, default=1); a.add_argument('--titles', nargs=2, default=['Real Windows Update (reference)', 'PANELESS Windows Update'])
o = a.parse_args(); box = lambda s: (lambda x, y, w, h: (x, y, x + w, y + h))(*map(int, s.split(',')))
r, u = Image.open(o.ref).convert('RGB'), Image.open(o.ours).convert('RGB')
if o.refcrop: r = r.crop(box(o.refcrop))
if o.crop: u = u.crop(box(o.crop))
f = o.ref_scale / o.our_scale
if f != 1: u = u.resize((round(u.width * f), round(u.height * f)), Image.LANCZOS)
if o.zoom > 1: r, u = (i.resize((i.width * o.zoom, i.height * o.zoom), 0) for i in (r, u))
try: ft = ImageFont.truetype('/usr/share/fonts/TTF/DejaVuSans-Bold.ttf', 13)
except OSError: ft = ImageFont.load_default()
g, t = 12, 24
if o.stack: W, H, p2 = max(r.width, u.width), r.height + u.height + 2 * t + g, (0, r.height + t + g)
else: W, H, p2 = r.width + u.width + g, max(r.height, u.height) + t, (r.width + g, 0)
c = Image.new('RGB', (W, H), (70, 70, 70)); d = ImageDraw.Draw(c)
for im, (x, y), s in ((r, (0, 0), o.titles[0]), (u, p2, o.titles[1])):
    d.text((x + 6, y + 4), s, font=ft, fill=(255, 255, 255)); c.paste(im, (x, y + t))
c.save(o.out)
