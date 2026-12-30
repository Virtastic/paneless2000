#!/usr/bin/env python3
"""Build the Explorer bitmap resources from the real Windows 2000 reference screenshots in refs/.

usage: python3 -I tools/make_resources.py refs/ rootfs/usr/lib/paneless-explorer/res/

The Standard Buttons bitmaps of Windows 2000 Explorer (browseui.dll/shell32.dll toolbar strips) are not
icons, so they are not in the SP4 icon dump used by icons/. They are cut here, pixel for pixel, out of the
1x reference screenshots (guidebookgallery.org "My Computer" window, winhistory.de "Lokaler Datenträger"
window, guidebookgallery.org desktop). Win2K shows the toolbar in grayscale ("cold") and switches a button
to its colour ("hot") image on hover / when checked; the hot Folders image is the real one from the
winhistory.de screenshot (button checked), the other hot images are colourised from the cold artwork.
Disabled images are made the way comctl32 does it (grey shape + white copy offset by 1,1).
Needs Pillow.
"""
import os, sys
from PIL import Image

R, O = sys.argv[1], sys.argv[2]
os.makedirs(os.path.join(O, 'tb'), exist_ok=True)
BG = (212, 208, 200)


def load(f):
    return Image.open(os.path.join(R, f)).convert('RGB')


def crop(a, bx, by, w=16, h=16, bg=BG):
    im = a.crop((bx, by, bx + w, by + h)).convert('RGBA')
    px = im.load()
    for y in range(h):
        for x in range(w):
            if px[x, y][:3] == bg:
                px[x, y] = (0, 0, 0, 0)
    return im


def lum(p):
    return (p[0] * 30 + p[1] * 59 + p[2] * 11) // 100


def disabled_from(im):
    """comctl32-style disabled image: dark pixels -> grey, white copy at +1,+1."""
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    src = im.load(); dst = out.load(); w, h = im.size
    mask = [[src[x, y][3] > 0 and lum(src[x, y]) < 192 for y in range(h)] for x in range(w)]
    for x in range(w):
        for y in range(h):
            if mask[x][y] and x + 1 < w and y + 1 < h:
                dst[x + 1, y + 1] = (255, 255, 255, 255)
    for x in range(w):
        for y in range(h):
            if mask[x][y]:
                dst[x, y] = (128, 128, 128, 255)
    return out


def enabled_from_disabled(im, solid=False):
    """Recover a cold (grayscale) image from an embossed disabled one: grey pixels are the shape."""
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    src = im.load(); dst = out.load(); w, h = im.size
    shape = {(x, y) for x in range(w) for y in range(h) if src[x, y][3] and lum(src[x, y]) < 200}
    for (x, y) in shape:
        if solid:
            dst[x, y] = (0, 0, 0, 255)
            continue
        edge = (x + 1, y) not in shape or (x, y + 1) not in shape or (x - 1, y) not in shape or (x, y - 1) not in shape
        dst[x, y] = (0, 0, 0, 255) if edge else (128, 128, 128, 255)
    # white paper inside closed outlines (pixels that were white highlight inside the shape bbox)
    for (x, y), p in [((x, y), src[x, y]) for x in range(w) for y in range(h)]:
        if p[3] and p[:3] == (255, 255, 255) and (x - 1, y - 1) not in shape and not solid:
            if (x - 1, y) in shape and (x + 1, y) in shape:
                dst[x, y] = (255, 255, 255, 255)
    return out


def colourise(im, base, light=None):
    """Hot image: map the grayscale cold artwork onto a hue (black/white kept)."""
    light = light or tuple(min(255, c + (255 - c) * 2 // 3) for c in base)
    out = im.copy(); px = out.load(); w, h = im.size
    for x in range(w):
        for y in range(h):
            r, g, b, a = px[x, y]
            if not a:
                continue
            L = lum((r, g, b))
            if L < 48 or L > 240 or abs(r - g) > 24 or abs(g - b) > 24:
                continue
            if L < 150:   # mid grey -> base colour (darker for darker greys)
                t = L / 150.0
                px[x, y] = tuple(int(c * (0.45 + 0.55 * t)) for c in base) + (a,)
            else:         # light grey -> light tint
                t = (L - 150) / 90.0
                px[x, y] = tuple(int(lc + (255 - lc) * t * 0.5) for lc in light) + (a,)
    return out


fm = load('gbg-filemanager.png')   # My Computer, nothing selected
full = load('gbg-full.png')        # Administrative Tools: Back enabled
wh = load('wh-win2000_03.png')     # C:\ with Folders checked (hot Folders image)

cold = {}
for name, bx in [('up', 118), ('search', 150), ('folders', 213), ('history', 280), ('undo', 421), ('views', 452)]:
    cold[name] = crop(fm, bx, 52)
dis = {}
for name, bx in [('moveto', 350), ('copyto', 374), ('delete', 397), ('back', 20), ('forward', 82)]:
    dis[name] = crop(fm, bx, 52)

# Back, enabled cold, from the Administrative Tools window (its toolbar row is 5 px lower)
cold['back'] = crop(full, 202, 57)
cold['forward'] = cold['back'].transpose(Image.FLIP_LEFT_RIGHT)
cold['moveto'] = enabled_from_disabled(dis['moveto'])
cold['copyto'] = enabled_from_disabled(dis['copyto'])
cold['delete'] = enabled_from_disabled(dis['delete'], solid=True)
cold['go'] = crop(fm, 505, 76)

for n in cold:
    if n not in dis:
        dis[n] = disabled_from(cold[n])

hot = {}
# real hot Folders image: the button is checked in the winhistory.de screenshot (dithered background),
# so take the pixels under the cold image's shape.
hf = Image.new('RGBA', (16, 16), (0, 0, 0, 0))
cpx = cold['folders'].load(); hpx = hf.load()
for x in range(16):
    for y in range(16):
        if cpx[x, y][3]:
            hpx[x, y] = wh.getpixel((217 + x, 53 + y)) + (255,)
hot['folders'] = hf
HUES = {'back': (0, 128, 0), 'forward': (0, 128, 0), 'up': (128, 128, 0), 'search': (0, 96, 160),
        'history': (0, 128, 64), 'moveto': (192, 160, 0), 'copyto': (192, 160, 0), 'delete': (192, 0, 0),
        'undo': (0, 0, 192), 'views': (0, 0, 128), 'go': (0, 160, 0)}
for n, c in HUES.items():
    hot[n] = colourise(cold[n], c)
# the X and the undo arrow are plain black lines in the cold image: colour the black
for n, c in (('delete', (192, 0, 0)), ('undo', (0, 0, 160))):
    im = cold[n].copy(); px = im.load()
    for x in range(16):
        for y in range(16):
            if px[x, y][3] and lum(px[x, y]) < 48:
                px[x, y] = c + (255,)
    hot[n] = im

for n in cold:
    cold[n].save(os.path.join(O, 'tb', n + '-cold.png'))
    dis[n].save(os.path.join(O, 'tb', n + '-disabled.png'))
    hot[n].save(os.path.join(O, 'tb', n + '-hot.png'))

# throbber: the static Windows flag on black, top right of the menu band (fm x=508..546, y=25..46)
fm.crop((508, 25, 546, 47)).save(os.path.join(O, 'throbber.png'))

if len(sys.argv) > 3:   # preview sheet
    names = list(cold)
    sh = Image.new('RGBA', (len(names) * 20, 60), BG + (255,))
    for i, n in enumerate(names):
        sh.alpha_composite(cold[n], (i * 20 + 2, 2))
        sh.alpha_composite(hot[n], (i * 20 + 2, 22))
        sh.alpha_composite(dis[n], (i * 20 + 2, 42))
    sh.resize((sh.width * 5, sh.height * 5), Image.NEAREST).save(sys.argv[3])
print('ok', len(cold), 'buttons')
