#!/usr/bin/env python3

"""measure.py NAME OURS REF [--mask x0,y0,x1,y1[:why]]... [--tol N] [--out DIR] [--json]
Pixel comparison of two screenshots laid corner on corner. No scaling, no shifting: a part that lies one pixel off counts.
Prints: sizes, pixels that differ in all, pixels that differ outside the masked places (= contents: names, dates, values), and each
connected patch of difference with, where it is found again within 12 px, how far it moved. Picture: ours | real | difference (red = real only
differs, grey = masked)."""
import sys, os, json, warnings; warnings.simplefilter("ignore")
from PIL import Image, ImageDraw, ImageChops
def load(p): return Image.open(p).convert('RGB')
def diffmask(a, b, tol):
    d = ImageChops.difference(a, b); r, g, bl = d.split()
    return ImageChops.lighter(ImageChops.lighter(r, g), bl).point(lambda v: 255 if v > tol else 0)
def patches(m, gap=5):
    """boxes of difference, joined when closer than gap px"""
    from PIL import ImageFilter
    big = m.filter(ImageFilter.MaxFilter(2 * gap + 1)); px = big.load(); w, h = big.size; out = []
    for y in range(h):
        for x in range(w):
            if px[x, y] == 255:
                ImageDraw.floodfill(big, (x, y), 128)
                one = big.point(lambda v: 255 if v == 128 else 0); bx = one.getbbox()
                part = Image.new('L', m.size, 0); part.paste(m, (0, 0), one)
                tight = part.getbbox(); n = sum(1 for v in part.crop(tight).getdata() if v) if tight else 0
                if tight: out.append((n, tight))
                ImageDraw.floodfill(big, (x, y), 64); px = big.load()
    return sorted(out, reverse=True)
def moved(a, b, box, tol, reach=12):
    """does the real picture's patch exist in ours at another place? (dx, dy, share equal)"""
    x0, y0, x1, y1 = box; x0 = max(0, x0 - 2); y0 = max(0, y0 - 2); x1 = min(b.width, x1 + 2); y1 = min(b.height, y1 + 2)
    want = b.crop((x0, y0, x1, y1)); n = want.width * want.height
    if n > 90000: return None
    base = sum(1 for v in diffmask(a.crop((x0, y0, x1, y1)), want, tol).getdata() if v); best = (base, 0, 0)
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            if x0 + dx < 0 or y0 + dy < 0 or x1 + dx > a.width or y1 + dy > a.height: continue
            c = sum(diffmask(a.crop((x0 + dx, y0 + dy, x1 + dx, y1 + dy)), want, tol).histogram()[255:])
            if c < best[0]: best = (c, dx, dy)
    return best if best[0] < base * 0.35 and (best[1] or best[2]) else None
def measure(name, ours, ref, masks=(), tol=8, out=None, deep=True):
    a, b = load(ours), load(ref); sa, sb = a.size, b.size
    w, h = max(sa[0], sb[0]), max(sa[1], sb[1])
    A = Image.new('RGB', (w, h), (255, 0, 255)); A.paste(a); B = Image.new('RGB', (w, h), (0, 255, 255)); B.paste(b)
    m = diffmask(A, B, tol); total = sum(m.histogram()[255:]); mm = m.copy()
    for x0, y0, x1, y1 in [k[0] for k in masks]: mm.paste(0, (x0, y0, x1, y1))
    left = sum(mm.histogram()[255:]); ps = patches(mm) if left else []
    r = {'name': name, 'ours': sa, 'real': sb, 'differ': total, 'left': left, 'share': round(100 * left / (w * h), 2),
         'patches': [{'px': n, 'box': bx, 'moved': (moved(A, B, bx, tol) if deep and not os.environ.get('MEAS_FAST') and n > 3 else None)} for n, bx in ps[:40]], 'npatches': len(ps)}
    if out:
        D = Image.blend(B.convert('L').convert('RGB'), Image.new('RGB', (w, h), 'white'), 0.75)
        D.paste((220, 0, 0), (0, 0), mm); dm = ImageChops.subtract(m, mm); D.paste((150, 150, 170), (0, 0), dm)
        W = Image.new('RGB', (3 * w + 40, h + 24), (60, 60, 60)); d = ImageDraw.Draw(W)
        for i, (im, t) in enumerate(((A, os.environ.get('MEAS_LABEL', 'ours')), (B, 'real Windows 2000'), (D, '%d px differ, %d px of them contents' % (total, total - left)))):
            W.paste(im, (10 + i * (w + 10), 18)); d.text((10 + i * (w + 10), 4), t, fill='white')
        W.save(os.path.join(out, name + '.png'))
    return r
def show(r):
    print('%s: ours %dx%d real %dx%d | differ %d px, without contents %d px (%.2f %%), %d patches' % (r['name'], *r['ours'], *r['real'], r['differ'], r['left'], r['share'], r['npatches']))
    for p in r['patches'][:25]:
        mv = p['moved']; print('   %6d px at %s%s' % (p['px'], p['box'], ' = ours lies %+d,%+d (%d px left)' % (mv[1], mv[2], mv[0]) if mv else ''))
if __name__ == '__main__':
    av = sys.argv[1:]; masks = []; tol = 8; out = None; pos = []; js = False
    while av:
        x = av.pop(0)
        if x == '--mask': v, _, why = av.pop(0).partition(':'); masks.append((tuple(int(i) for i in v.split(',')), why))
        elif x == '--tol': tol = int(av.pop(0))
        elif x == '--out': out = av.pop(0)
        elif x == '--json': js = True
        else: pos.append(x)
    r = measure(pos[0], pos[1], pos[2], masks, tol, out); print(json.dumps(r)) if js else show(r)
