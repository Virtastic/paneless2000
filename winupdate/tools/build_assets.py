#!/usr/bin/env python3
"""Draws the artwork of the Windows Update page at 1x and 2x (nothing is copied from the web site).
  banner      Microsoft Windows Update (globe-and-flag icon from the Win2K SP4 CD's wuaucpl.cpl + Libre Franklin)
  ms          white Microsoft wordmark (vector, assets/reference)
  arrow, complete, failed, info, warning, plus, minus   pixel art, drawn here
The page's fonts are made by winupdate-text/tools/make-page-font.py.
usage: build_assets.py <tree root> <wuaucpl icon-102.ico>"""
import io, os, struct, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
P, ICO = sys.argv[1:3]
OUT = P + '/winupdate/rootfs/usr/share/paneless/winupdate'
os.makedirs(OUT, exist_ok=True)
BLUE = (100, 135, 220)


def ico_image(path, size):
    d = open(path, 'rb').read()
    for i in range(struct.unpack_from('<H', d, 4)[0]):
        w, h, c, r, pl, bpp, n, off = struct.unpack_from('<BBBBHHII', d, 6 + 16 * i)
        if (w or 256) == size and bpp == 32:
            hs, bw, bh = struct.unpack_from('<Iii', d, off)
            px = d[off + hs:off + hs + bw * (bh // 2) * 4]
            im = Image.frombytes('RGBA', (bw, bh // 2), px, 'raw', 'BGRA', 0, -1)
            return im
    raise SystemExit('no %d px icon' % size)


def text(im, xy, s, px, k, wght, width):
    """white antialiased text, baseline-left at xy, squeezed to exactly `width` (all logical px)"""
    f = ImageFont.truetype(P + '/assets/fonts/LibreFranklin.ttf', 400); f.set_variation_by_axes([wght])
    l, t, r, b = f.getbbox(s, anchor='ls')
    m = Image.new('L', (r - l, b - t)); ImageDraw.Draw(m).text((-l, -t), s, font=f, fill=255, anchor='ls')
    q = px * k * 8 / 400        # placed on a grid of 1/8 pixel
    layer = Image.new('L', (im.width * 8, im.height * 8))
    layer.paste(m.resize((round(width * k * 8), max(1, round((b - t) * q))), Image.BILINEAR), (round(xy[0] * k * 8), round(xy[1] * k * 8 + t * q)))
    im.paste((255, 255, 255), (0, 0), layer.reduce(8))


def banner(k):
    w, h = 337, 60
    im = Image.new('RGB', (w * k, h * k), BLUE)
    px = im.load()
    # soft light behind the globe, brightest in the top left corner
    for y in range(h * k):
        for x in range(150 * k):
            X, Y = x / k, y / k
            a = max(0.0, 1 - ((X - 14) ** 2 / 95.0 ** 2 + (Y - 6) ** 2 / 62.0 ** 2) ** 0.5) ** 1.25 * 0.78
            px[x, y] = tuple(round(c + (255 - c) * a) for c in BLUE)
    g = ico_image(ICO, 48)
    s = 42 * k
    if k > 1:       # enlarge in premultiplied colour, then restore the edges
        g = g.convert('RGBa').resize((48 * 4, 48 * 4), Image.BICUBIC).convert('RGBA').resize((s, s), Image.LANCZOS)
        r = g.convert('RGB').filter(ImageFilter.UnsharpMask(1.6, 130, 0)); r.putalpha(g.getchannel('A')); g = r
    else:
        g = g.convert('RGBa').resize((s, s), Image.LANCZOS).convert('RGBA')
    im.paste(g, (8 * k, 10 * k), g)
    # sizes, places and weights below: smallest difference from the site's own mstoolbar_icp.gif
    text(im, (54.1, 20.93), 'Microsoft', 10.85, k, 370, 44.2)
    text(im, (99, 16.5), '\u00ae', 5, k, 400, 2.6)
    for c, x, w in (('W', 53.24, 32.07), ('i', 84.43, 6.57), ('n', 90.5, 17.35), ('d', 107.82, 18.04), ('o', 124.59, 18.01), ('w', 141.01, 24.2), ('s', 163.21, 16.16),
                    ('U', 185.63, 19.86), ('p', 204.91, 17.86), ('d', 221.63, 17.86), ('a', 239.06, 18.1), ('t', 255.61, 11.53), ('e', 265.05, 17.93)):
        text(im, (x, 46.6), c, 32.3, k, 610, w)
    text(im, (176.4, 29.4), '\u00ae', 5.5, k, 400, 3)
    return im


def wordmark(k):
    d = open(P + '/assets/reference/Microsoft_logo_(1987).svg', encoding='utf-8').read()
    png = subprocess.run(['rsvg-convert', '-w', '1400', '--keep-aspect-ratio'], input=d.encode(), check=True, capture_output=True).stdout
    a = Image.open(io.BytesIO(png)).convert('RGBA').getchannel('A'); a = a.crop(a.getbbox())
    w, h = 85 * k, 14 * k
    im = Image.new('RGBA', (87 * k, 15 * k), (255, 255, 255, 0))
    im.putalpha(ImageChops.offset(Image.new('L', im.size), 0)); m = Image.new('L', im.size); m.paste(a.resize((w, h), Image.LANCZOS), (0, k // 2))
    im.putalpha(m)
    return im


def pixels(rows, pal):
    im = Image.new('RGBA', (max(map(len, rows)), len(rows)))
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c in pal:
                im.putpixel((x, y), pal[c] + (255,))
    return im


def disc(size, fill, edge, hi=None, shadow=(128, 128, 128)):
    """round badge: hard-edged circle with a black lower rim and a grey drop shadow"""
    im = Image.new('RGBA', (32, 32)); r = size / 2
    for y in range(32):
        for x in range(32):
            dx, dy = x + .5 - r, y + .5 - r; d = (dx * dx + dy * dy) ** .5
            sx, sy = dx - 2.2, dy - 2.2; ds = (sx * sx + sy * sy) ** .5
            if d <= r - 1: im.putpixel((x, y), fill + (255,))
            elif d <= r: im.putpixel((x, y), (edge if dx + dy > -r * .3 else (hi or edge)) + (255,))
            elif ds <= r - .4: im.putpixel((x, y), shadow + (255,))
    return im


def stroke(im, pts, w, col):
    m = Image.new('L', (32 * 8, 32 * 8)); ImageDraw.Draw(m).line([(x * 8, y * 8) for x, y in pts], fill=255, width=round(w * 8), joint='curve')
    m = m.resize((32, 32), Image.BOX).point(lambda v: 255 if v > 127 else 0)
    im.paste(col + (255,), (0, 0), m)


def icons():
    out = {}
    c = disc(30, (255, 255, 255), (0, 0, 0), (150, 150, 150)); stroke(c, [(9, 14.5), (13, 19.5), (22, 9.5)], 3.6, (0, 128, 0)); out['complete'] = c
    f = disc(30, (232, 0, 0), (0, 0, 0), (128, 0, 0)); stroke(f, [(9, 9), (21, 21)], 3.4, (255, 255, 255)); stroke(f, [(21, 9), (9, 21)], 3.4, (255, 255, 255)); out['failed'] = f
    a = Image.new('RGBA', (30, 25)); d = ImageDraw.Draw(a)
    d.rectangle((6, 6, 21, 21), fill=(0, 0, 0)); d.rectangle((4, 4, 19, 19), fill=(240, 240, 236))
    for x, y in ((4, 4), (19, 4), (4, 19), (21, 6), (6, 21), (21, 21)): a.putpixel((x, y), (0, 0, 0, 0))
    a.putpixel((20, 20), (0, 0, 0, 255))
    for y in range(5, 19):
        for x in range(5, 19):
            t = ((x - 5) + (y - 5)) / 26.0
            a.putpixel((x, y), (round(86 - 78 * t), round(176 - 66 * t), round(84 - 76 * t), 255))
    for i in range(5, 19): a.putpixel((i, 5), (124, 198, 120, 255)); a.putpixel((5, i), (112, 190, 108, 255)); a.putpixel((i, 18), (4, 84, 8, 255)); a.putpixel((18, i), (4, 84, 8, 255))
    for x in range(7, 17): a.putpixel((x, 11), (255,) * 4); a.putpixel((x, 12), (255,) * 4)
    for i in range(4):
        for t in (0, 1): a.putpixel((12 + i + t, 8 + i), (255,) * 4); a.putpixel((12 + i + t, 15 - i), (255,) * 4)
    out['arrow'] = a
    w = Image.new('RGBA', (16, 16))
    for y in range(15):
        half = (y + 2) // 2
        for x in range(7 - half + (0 if y else 0), 8 + half):
            e = x in (7 - half, 7 + half) or y == 14
            if 0 <= x < 16: w.putpixel((x, y), ((120, 100, 0) if e else (255, 226, 20)) + (255,))
    for y in range(4, 10): w.putpixel((7, y), (0, 0, 0, 255)); w.putpixel((6, y), (0, 0, 0, 255)) if y < 8 else None
    for x in (6, 7): w.putpixel((x, 11), (0, 0, 0, 255)); w.putpixel((x, 12), (0, 0, 0, 255))
    out['warning'] = w
    for n in ('plus', 'minus'):
        b = Image.new('RGBA', (11, 11))
        for y in range(11):
            for x in range(11):
                if ((x - 5) ** 2 + (y - 5) ** 2) ** .5 <= 5.4:
                    t = y / 10.0; b.putpixel((x, y), (round(132 - 30 * t), round(172 - 24 * t), round(214 - 14 * t), 255))
        pts = [(2, 4), (3, 5), (4, 6), (5, 7), (6, 6), (7, 5), (8, 4), (3, 4), (4, 5), (5, 6), (6, 5), (7, 4)]
        for x, y in pts: b.putpixel((x, y if n == 'plus' else 10 - y), (255,) * 4)
        out[n] = b
    # status bar zone icon: a small globe
    out['ie/zone'] = pixels(['................', '.....kkkkk......', '...kkgGGgbkk....', '..kwGGGGGgbbk...', '..kGGGgGgbbbk...', '.kbGGgbbbbGGbk..', '.kbbGgbbbGGGGk..',
        '.kbbbGbbbGGGgk..', '.kbbbbGbbbGGbk..', '.kbbbGGGbbGgbk..', '..kbbGGGbbbbk...', '..kbbbGgbbbbk...', '...kkbGbbbkk....', '.....kkkkk......', '................', '................'],
        {'k': (0, 0, 64), 'b': (0, 0, 220), 'g': (0, 110, 0), 'G': (20, 190, 30), 'w': (150, 190, 255)})
    return out


os.makedirs(OUT + '/ie', exist_ok=True)
for k in (1, 2):
    banner(k).save('%s/banner-%dx.png' % (OUT, k)); wordmark(k).save('%s/ms-%dx.png' % (OUT, k))
for n, im in icons().items():
    im.save('%s/%s-1x.png' % (OUT, n)); im.resize((im.width * 2, im.height * 2), 0).save('%s/%s-2x.png' % (OUT, n))
os.makedirs(OUT + '/ie', exist_ok=True)
