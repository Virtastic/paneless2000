import sys
from PIL import Image, ImageDraw, ImageFont
from refs import *
# sheet2.py out.png title dir:label ...   (dirs ending _2x are 2x renders)
out, title = sys.argv[1], sys.argv[2]; dirs = sys.argv[3:]
refs = ref_masks(); idx = [0, 1, 4, 6, 7, 9]
Z = 3; CW, RH = 80, 16          # tile in 1x px
def bw(s, w, h, k=1):
    im = Image.new('L', (w*k, h*k), 255); px = im.load()
    for x, y in s:
        if 0 <= x < w*k and 0 <= y < h*k: px[x, y] = 0
    return im
two_any = any(d.split(':')[0].endswith('_2x') for d in dirs)
cols = 1 + len(dirs)
W = cols*CW*2*Z//(1 if True else 1)
cellw, cellh = CW*2*Z//2*2//2, RH*2*Z//2*2//2
cellw, cellh = CW*Z, RH*Z
sheet = Image.new('RGB', (cols*cellw + (cols+1)*6, 34 + len(idx)*(cellh+6)), (212, 208, 200))
dr = ImageDraw.Draw(sheet)
dr.text((6, 4), title, fill=(0, 0, 0))
labels = ['Win2K reference' + (' (doubled)' if two_any else '')] + [d.split(':')[1] for d in dirs]
for c, l in enumerate(labels): dr.text((6 + c*(cellw+6), 18), l, fill=(0, 0, 128))
for r, i in enumerate(idx):
    t, crop, rm = refs[i]; a = norm(rm)
    y0 = 34 + r*(cellh+6)
    if two_any:
        a2 = {(2*x+u, 2*y+v) for x, y in a for u in (0, 1) for v in (0, 1)}
        tile = bw(a2, CW, RH, 2).resize((cellw, cellh), Image.NEAREST)
    else:
        tile = bw(a, CW, RH).resize((cellw, cellh), Image.NEAREST)
    sheet.paste(tile, (6, y0))
    for c, d in enumerate(dirs):
        p = d.split(':')[0]; im = Image.open(f'{p}/{i}.png').convert('L'); m = mask(im)
        k = 2 if p.endswith('_2x') else 1
        ref = {(k*x+u, k*y+v) for x, y in a for u in range(k) for v in range(k)}
        dd, dx, dy = best_xor(ref, m, 3*k)
        mx = min(x for x, y in m); my = min(y for x, y in m)
        cr = im.crop((mx - dx, my - dy, mx - dx + CW*k, my - dy + RH*k))
        sheet.paste(cr.resize((cellw, cellh), Image.NEAREST).convert('RGB'), (6 + (c+1)*(cellw+6), y0))
        dr.text((6 + (c+1)*(cellw+6) + cellw - 60, y0 + cellh - 12), f'{dd} px off', fill=(200, 0, 0) if dd else (0, 128, 0))
sheet.save(out)
