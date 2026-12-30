#!/usr/bin/env python3
"""make-cdplayer-art.py EXPDIR ROOTFS REF.png: CD Player's window (the "Deluxe CD" look) from the bitmaps in cdplayer.exe. The program
draws its frame from two strips at run time; here the same is done once: base.png (window without buttons), and each button in its
three states. The places come from comparing the strips with a real screenshot. Run with python -I; needs Pillow, ffmpeg not needed."""
import io, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pe import PE
from PIL import Image
EXP, ROOT = sys.argv[1:3]
OUT = os.path.join(ROOT, 'usr/share/paneless/cdplayer'); os.makedirs(OUT, exist_ok=True)
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_assets.py')).read()
ns = {}
exec('import io, struct\nfrom PIL import Image\ndef dib(d):' + src.split('def dib(d):')[1].split('def save(')[0], ns)
dib, picture = ns['dib'], ns['picture']
res = {}
for t, n, l, d in PE(os.path.join(EXP, 'cdplayer.exe')).resources():
    res[t, n] = d
bmp = lambda n: dib(res[2, n])
F, B = bmp(112), bmp(154)                       # frame pieces 243x10, button pieces 402x19 (3 states of 134)
W, H = 480, 150
im = Image.new('RGB', (W, H), (0x7f, 0x7f, 0x7f))


def put(sx, w, x, y, sy=0, h=10, strip=F):
    im.paste(strip.crop((sx, sy, sx + w, sy + h)), (x, y))


def tile(sx, w, x, y, tw, th, sy=0, h=10, strip=F):
    p = strip.crop((sx, sy, sx + w, sy + h))
    for yy in range(0, th, h):
        for xx in range(0, tw, w):
            im.paste(p.crop((0, 0, min(w, tw - xx), min(h, th - yy))), (x + xx, y + yy))


tile(12, 1, 13, 0, 454, 10); put(0, 13, 0, 0); put(14, 13, 467, 0)                      # outer frame
tile(27, 5, 0, 10, 5, 130); tile(46, 8, 472, 10, 8, 130)
tile(66, 1, 13, 140, 454, 10); put(54, 13, 0, 140); put(68, 13, 467, 140)
im.paste((0x33, 0x33, 0x33), (13, 32, 464, 98))                                          # panel
tile(92, 1, 19, 25, 445, 7, 0, 7); put(81, 9, 10, 25); put(99, 9, 463, 25)
tile(108, 3, 10, 35, 3, 53); tile(118, 8, 464, 35, 8, 53)
tile(143, 1, 28, 88, 361, 10); put(126, 18, 10, 88)
im.paste((0, 0, 0), (24, 32, 455, 88)); tile(157, 5, 19, 32, 5, 56); tile(163, 5, 455, 32, 5, 56)
im.paste(bmp(158), (389, 86))
for x in (93, 302):
    tile(36, 3, x, 98, 3, 42)
put(52, 12, 7, 7, 0, 14, B)
im.paste(bmp(215), (28, 62))
im.paste(bmp(155), (403, 93))
im.save(os.path.join(OUT, 'base.png'), optimize=True)


def button(w, split=None, arrow=False, state=0):
    o = Image.new('RGB', (w, 19)); s = 134 * state
    c = lambda a, b: B.crop((s + a, 0, s + b, 19))
    for x in range(9, w):
        o.paste(c(44, 45), (x, 0))
    o.paste(c(0, 9), (0, 0))
    if arrow:
        o.paste(c(20, 42), (w - 22, 0))
    else:
        o.paste(c(10, 20), (w - 10, 0))
        if split:
            o.paste(c(43, 44), (split - 1, 0)); o.paste(c(9, 10), (split, 0))
    return o


for st, name in enumerate(('n', 'p', 'h')):
    button(76, arrow=True, state=st).save(os.path.join(OUT, 'menu-%s.png' % name))
    button(64, state=st).save(os.path.join(OUT, 'wide-%s.png' % name))
    button(51, state=st).save(os.path.join(OUT, 'eject-%s.png' % name))
    button(64, split=33, state=st).save(os.path.join(OUT, 'pair-%s.png' % name))
    button(51, arrow=True, state=st).save(os.path.join(OUT, 'mode-%s.png' % name))
    for a, b, n in ((64, 78, 'min'), (78, 92, 'tiny'), (92, 106, 'normal'), (106, 120, 'close'), (121, 134, 'ball')):
        B.crop((134 * st + a, 0, 134 * st + b, 13 if n == 'ball' else 14)).save(os.path.join(OUT, '%s-%s.png' % (n, name)))
bmp(155).save(os.path.join(OUT, 'knob-n.png')); bmp(160).save(os.path.join(OUT, 'knob-h.png'))
for n, f in ((156, 'dot-on'), (159, 'dot')):                                             # 157 is the mask of both
    m = bmp(157).convert('L').point(lambda v: 0 if v else 255); d = bmp(n).convert('RGBA'); d.putalpha(m); d.save(os.path.join(OUT, f + '.png'))
for t, n in list(res):
    if t == 14 and n in (*range(202, 218), *range(500, 505)):
        d = res[t, n]
        for i in range(struct.unpack_from('<H', d, 4)[0]):
            w, h, _, _, _, bpp, _, rid = struct.unpack_from('<BBBBHHIH', d, 6 + 14 * i)
            if bpp <= 4:
                picture(res[3, rid])[0].save(os.path.join(OUT, 'icon-%d-%d.png' % (n, w)))


for n, f in ((505, 'tray-505'), (506, 'tray-506'), (507, 'tray-507'), (201, None)):         # notification area; the program's own icon
    d = res[14, n]
    for i in range(struct.unpack_from('<H', d, 4)[0]):
        w, _h, _, _, _, bpp, _, rid = struct.unpack_from('<BBBBHHIH', d, 6 + 14 * i)
        if bpp > 4: continue
        p = picture(res[3, rid])[0]
        if f:
            if w == 16: p.save(os.path.join(OUT, f + '.png'))
        else:
            for z, suf in ((1, ''), (2, '@2')):
                q = os.path.join(ROOT, 'usr/share/icons/Win2K/%dx%d%s/apps' % (w, w, suf)); os.makedirs(q, exist_ok=True)
                p.resize((w * z, w * z), Image.NEAREST).save(os.path.join(q, 'paneless-cdplayer.png'))


def frames(n):
    """uncompressed AVI -> frames, top down"""
    d = res['AVI', n]; o = d.index(b'strf') + 8; hs, w, h, _, bpp = struct.unpack_from('<IiiHH', d, o)
    comp, = struct.unpack_from('<I', d, o + 16); out = []; p = d.index(b'movi') + 4
    pal = d[o + hs:o + hs + 1024]
    while p + 8 <= len(d):
        c, n_ = d[p:p + 4], struct.unpack_from('<I', d, p + 4)[0]
        if c == b'LIST':
            p += 12
            continue
        if c in (b'00db', b'00dc') and n_:
            out.append(dib(d[o:o + hs] + (pal if bpp == 8 else b'') + d[p + 8:p + 8 + n_]))
        elif c == b'idx1':
            break
        p += 8 + (n_ + 1 & ~1)
    print('AVI', n, w, h, bpp, 'comp', comp, len(out), 'frames')
    return out


for n, f in ((4000, 'disc'), (4001, 'mode'), (4002, 'net')):
    fr = frames(n)
    o = Image.new('RGB', (sum(i.width for i in fr), fr[0].height))
    for i, k in enumerate(fr):
        o.paste(k, (i * k.width, 0))
    o.save(os.path.join(OUT, f + '.png'), optimize=True)
if len(sys.argv) > 3:                                                                    # check against the real window
    r = Image.open(sys.argv[3]).convert('RGB'); bad = {}
    for y in range(H):
        for x in range(W):
            a, b = im.getpixel((x, y)), r.getpixel((x, y))
            if max(abs(i - j) for i, j in zip(a, b)) > 10:
                bad.setdefault(y, []).append(x)
    print('differing', sum(map(len, bad.values())))
    d = Image.new('RGB', (W, H), 'white')
    for y, xs in bad.items():
        for x in xs: d.putpixel((x, y), (255, 0, 0))
    s = Image.new('RGB', (W * 2, H * 6)); [s.paste(k.resize((W * 2, H * 2), 0), (0, i * H * 2)) for i, k in enumerate((im, r, d))]; s.save(sys.argv[4])
