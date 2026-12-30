#!/usr/bin/env python3
"""build_assets.py EXPDIR ROOTFS: turn the bitmap/dialog resources of the Windows 2000 accessories (extracted by
extract.sh to a scratch folder) into the PNGs and layout text the replicas use. Needs Pillow. Run with python -I.
Data only: PE files are parsed, never executed; no binary is copied to ROOTFS."""
import io, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pe import PE
from PIL import Image

EXP, ROOT = sys.argv[1:3]
ACC = os.path.join(ROOT, 'usr/share/paneless-accessories')
CARDS = os.path.join(ROOT, 'usr/share/paneless/cards')
_pe = {}


def pe(name):
    if name not in _pe:
        _pe[name] = PE(os.path.join(EXP, name))
    return _pe[name]


def res(name, typ, rid):
    for t, n, l, d in pe(name).resources():
        if t == typ and n == rid:
            return d
    raise KeyError((name, typ, rid))


def dib(d):
    hs, = struct.unpack_from('<I', d, 0)
    if hs == 12:                                     # BITMAPCOREHEADER
        bpp, = struct.unpack_from('<H', d, 10); nc = 1 << bpp if bpp <= 8 else 0; ent = 3
    else:
        bpp, = struct.unpack_from('<H', d, 14); ent = 4
        nc = struct.unpack_from('<I', d, 32)[0] or (1 << bpp if bpp <= 8 else 0)
    return Image.open(io.BytesIO(b'BM' + struct.pack('<IHHI', 14 + len(d), 0, 0, 14 + hs + nc * ent) + d)).convert('RGB')


def bmp(name, rid):
    return dib(res(name, 2, rid))


def key(im, *colours):
    """RGB -> RGBA with the given colours transparent."""
    im = im.convert('RGBA'); px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y][:3] in colours:
                px[x, y] = (0, 0, 0, 0)
    return im


def save(im, *path):
    p = os.path.join(*path); os.makedirs(os.path.dirname(p), exist_ok=True)
    im.save(p, optimize=True)


# ---------------------------------------------------------------- cards.dll
W, H = 71, 96
CORNER = [(0, 0), (1, 0), (0, 1), (W - 1, 0), (W - 2, 0), (W - 1, 1), (0, H - 1), (1, H - 1), (0, H - 2),
          (W - 1, H - 1), (W - 2, H - 1), (W - 1, H - 2)]             # the 12 pixels cdtDraw saves and restores
for t, n, l, d in pe('cards.dll').resources():
    if t != 2:
        continue
    im = dib(d).convert('RGBA'); px = im.load()
    if im.size == (W, H):
        if 14 <= n <= 23 or 27 <= n <= 36:                            # red 1-bpp faces: cdtDraw blackens the outline
            for x in range(W):
                for y in (0, H - 1):
                    if px[x, y][:3] == (255, 0, 0): px[x, y] = (0, 0, 0, 255)
            for y in range(H):
                for x in (0, W - 1):
                    if px[x, y][:3] == (255, 0, 0): px[x, y] = (0, 0, 0, 255)
            for x, y in ((1, 1), (W - 2, 1), (1, H - 2), (W - 2, H - 2)):
                if px[x, y][:3] == (255, 0, 0): px[x, y] = (0, 0, 0, 255)
        for x, y in CORNER:
            px[x, y] = (0, 0, 0, 0)
    save(im, CARDS, '%d.png' % n)

# ---------------------------------------------------------------- System font (vgasys.fon) as a glyph strip
raw = open(os.path.join(EXP, 'vgasys.fon'), 'rb').read()
ne = struct.unpack_from('<I', raw, 0x3c)[0]
rt = ne + struct.unpack_from('<H', raw, ne + 0x24)[0]
shift, = struct.unpack_from('<H', raw, rt); o = rt + 2; fnt = None
while True:
    ty, cnt = struct.unpack_from('<HH', raw, o)
    if not ty:
        break
    o += 8
    for i in range(cnt):
        off, ln = struct.unpack_from('<HH', raw, o)
        if ty == 0x8008 and fnt is None:
            fnt = raw[off << shift:(off + ln) << shift]
        o += 12
height, = struct.unpack_from('<H', fnt, 0x58); first, last = fnt[0x5f], fnt[0x60]
ver, = struct.unpack_from('<H', fnt, 0); tab = 0x94 if ver == 0x300 else 0x76
glyphs, x = {}, 0
strip = Image.new('RGBA', (16 * (last - first + 1), height), (0, 0, 0, 0)); sp = strip.load()
for c in range(first, last + 1):
    if ver == 0x300:
        gw, go = struct.unpack_from('<HI', fnt, tab + 6 * (c - first))
    else:
        gw, go = struct.unpack_from('<HH', fnt, tab + 4 * (c - first))
    for col in range((gw + 7) // 8):
        for y in range(height):
            b = fnt[go + col * height + y]
            for k in range(8):
                if b & (0x80 >> k) and col * 8 + k < gw:
                    sp[x + col * 8 + k, y] = (0, 0, 0, 255)
    if 32 <= c < 127 or c in (0xa3, 0xa9, 0xae):
        glyphs[chr(c)] = [x, gw]
    x += gw
save(strip.crop((0, 0, x, height)), ACC, 'sysfont.png')
json.dump({'height': height, 'glyphs': glyphs}, open(os.path.join(ACC, 'sysfont.json'), 'w'), separators=(',', ':'))

# ---------------------------------------------------------------- FreeCell: the king between the cells
for n, f in (('KINGBITMAP', 'king-right'), ('KINGLEFT', 'king-left'), ('KINGSMILE', 'king-smile')):
    save(bmp('freecell.exe', n), ACC, 'freecell', f + '.png')

print('cards', len(os.listdir(CARDS)), 'sysfont', strip.size, height)

# ---------------------------------------------------------------- dialog templates, in cpl2's text format (w2kdlg.py)
CLS = {0x80: 'BUTTON', 0x81: 'EDIT', 0x82: 'STATIC', 0x83: 'LISTBOX', 0x84: 'SCROLLBAR', 0x85: 'COMBOBOX'}
DLG = os.path.join(ROOT, 'usr/share/paneless/cpl2/dlg')


def sz(d, o):
    w, = struct.unpack_from('<H', d, o)
    if w == 0xffff:
        return struct.unpack_from('<H', d, o + 2)[0], o + 4
    s = o
    while struct.unpack_from('<H', d, o)[0]:
        o += 2
    return d[s:o].decode('utf-16le'), o + 2


def esc(t):
    return t.replace('\r\n', '\\r\\n').replace('\r', '\\n').replace('\n', '\\n').replace('\t', '\\t').replace("'", "\\'")


def template(d):
    ext = struct.unpack_from('<HH', d, 0) == (1, 0xffff)
    if ext:
        ex, style, n, x, y, w, h = struct.unpack_from('<IIHhhhh', d, 8); o = 26
    else:
        style, ex, n, x, y, w, h = struct.unpack_from('<IIHhhhh', d, 0); o = 18
    _, o = sz(d, o); _, o = sz(d, o); title, o = sz(d, o)
    font = 'MS Shell Dlg 8'
    if style & 0x40:
        pt, = struct.unpack_from('<H', d, o); o += 6 if ext else 2
        f, o = sz(d, o); font = '%s %d' % (f, pt)
    out = ["DIALOG %d,%d %dx%d style=%08x title='%s' font=%s" % (x, y, w, h, style, esc(title), font)]
    for _ in range(n):
        o = (o + 3) & ~3
        if ext:
            _, cex, cst, cx, cy, cw, ch, cid = struct.unpack_from('<IIIhhhhI', d, o); o += 24
        else:
            cst, cex, cx, cy, cw, ch, cid = struct.unpack_from('<IIhhhhH', d, o); o += 18
        c, o = sz(d, o); t, o = sz(d, o)
        e, = struct.unpack_from('<H', d, o); o += 2 + e
        c = CLS.get(c, c) if isinstance(c, int) else c
        t = '#%d' % t if isinstance(t, int) else esc(t)
        out.append("  %-18s id=%-10d %4d,%4d %4dx%-4d style=%08x ex=%08x '%s'" % (c, cid, cx, cy, cw, ch, cst, cex, t))
    out = [l for l in out if not l.lstrip().startswith('NativeFontCtl')]    # an invisible helper window
    return '\n'.join(out) + '\n'


MODULES = {'sol.exe': 'sol', 'freecell.exe': 'freecell', 'winmine.exe': 'winmine', 'calc.exe': 'calc',
           'CharMap.exe': 'charmap', 'mspaint.exe': 'mspaint', 'msdxm.ocx': 'msdxm', 'sndrec32.exe': 'sndrec32',
           'comdlg32.dll': 'comdlg32', 'msacm32.dll': 'msacm32'}
MODULES.update({f: f[:-4] for f in ('ss3dfo.scr', 'ssbezier.scr', 'ssflwbox.scr', 'ssmarque.scr', 'ssmaze.scr', 'ssmyst.scr',
                                    'sspipes.scr', 'ssstars.scr', 'sstext3d.scr')})
SKIP = {('sol', 999), ('sol', 102), ('msacm32', 71)}                                 # debug assertion box, debug "set game number"
for f, m in MODULES.items():
    for t, n, l, d in pe(f).resources():
        if t == 5 and (m, n) not in SKIP and len(d) > 40 and (m != 'comdlg32' or n in ('CHOOSECOLOR', 1543)):
            os.makedirs(os.path.join(DLG, m), exist_ok=True)
            open(os.path.join(DLG, m, 'DIALOG_%s.txt' % n), 'w', encoding='utf-8').write(template(d))
    if m in ('comdlg32', 'msacm32'):
        continue
    with open(os.path.join(DLG, m, 'strings.txt'), 'w', encoding='utf-8') as fo:
        for k, v in sorted(pe(f).strings().items()):
            fo.write('%d %s\n' % (k, esc(v)))
print('dialog templates', sum(len(f) for _, _, f in os.walk(DLG)))

# ---------------------------------------------------------------- Minesweeper: squares, LED digits, faces (colour, black and white)
for n, f in ((410, 'tiles'), (411, 'tiles-bw'), (420, 'led'), (421, 'led-bw'), (430, 'faces'), (431, 'faces-bw')):
    save(bmp('winmine.exe', n), ACC, 'winmine', f + '.png')

# ---------------------------------------------------------------- Media Player (msdxm.ocx)
MAG = (255, 0, 255)


def undither(im):
    """Magenta (and the white pixels of a magenta/white checkerboard) -> transparent."""
    src = im.convert('RGB').load(); out = im.convert('RGBA'); px = out.load()
    for y in range(im.height):
        for x in range(im.width):
            nb = [src[i, j] for i, j in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                  if 0 <= i < im.width and 0 <= j < im.height]
            if src[x, y] == MAG or (src[x, y] == (255, 255, 255) and sum(n == MAG for n in nb) >= len(nb) - 1):
                px[x, y] = (0, 0, 0, 0)
    return out


save(bmp('msdxm.ocx', 140), ACC, 'mplayer2', 'logo.png')
save(key(bmp('msdxm.ocx', 116), (192, 192, 192)), ACC, 'mplayer2', 'nav.png')          # rows: grey, normal, hot, pressed
save(undither(bmp('msdxm.ocx', 5208)), ACC, 'mplayer2', 'buttons.png')
save(undither(bmp('msdxm.ocx', 5209)), ACC, 'mplayer2', 'buttons-grey.png')
save(undither(bmp('msdxm.ocx', 5212).crop((0, 0, 60, 20))), ACC, 'mplayer2', 'speaker.png')

# ---------------------------------------------------------------- Paint (mspaint.exe)
def picture(d, cursor=False):
    """RT_ICON / RT_CURSOR image -> RGBA (screen-inverting cursor pixels become black), hot spot."""
    hot = struct.unpack_from('<HH', d) if cursor else (0, 0)
    d = d[4:] if cursor else d
    hs, w, h, _, bpp = struct.unpack_from('<IiiHH', d)
    h //= 2
    o = hs + 4 * (1 << bpp)
    st, ms = (w * bpp + 31) // 32 * 4, (w + 31) // 32 * 4
    im = Image.new('RGBA', (w, h))
    for y in range(h):
        for x in range(w):
            r = h - 1 - y
            v = (d[o + r * st + x * bpp // 8] >> (8 - bpp - x * bpp % 8)) & ((1 << bpp) - 1)
            b, g, rr = d[hs + 4 * v:hs + 4 * v + 3]
            masked = (d[o + st * h + r * ms + x // 8] >> (7 - x % 8)) & 1
            im.putpixel((x, y), (0, 0, 0, 0) if masked and not (rr or g or b) else
                        (0, 0, 0, 255) if masked else (rr, g, b, 255))
    return im, hot


def group(name, typ, rid):
    d = res(name, typ + 11, rid)
    return picture(res(name, typ, struct.unpack_from('<H', d, 6 + 12)[0]), typ == 1)


def ink(im, colour):
    """1-bit glyph: black pixels in colour, the rest transparent."""
    im = im.convert('RGB'); out = Image.new('RGBA', im.size)
    for y in range(im.height):
        for x in range(im.width):
            if im.getpixel((x, y)) == (0, 0, 0):
                out.putpixel((x, y), colour + (255,))
    return out


save(key(bmp('mspaint.exe', 859).crop((0, 0, 256, 16)), (255, 0, 0)), ACC, 'mspaint', 'tools.png')
save(bmp('mspaint.exe', 863), ACC, 'mspaint', 'opaque.png')
for rid, n in ((862, 'zoom'), (864, 'air')):
    save(ink(bmp('mspaint.exe', rid), (0, 0, 0)), ACC, 'mspaint', n + '.png')
    save(ink(bmp('mspaint.exe', rid), (255, 255, 255)), ACC, 'mspaint', n + '-sel.png')
hots = {}
for rid, n in ((1203, 'cross'), (1204, 'pick'), (1205, 'fill'), (1206, 'pencil'), (1207, 'zoom'), (8012, 'move'),
               (8025, 'nwse'), (8026, 'nesw'), (8027, 'we'), (8028, 'ns'), (8029, 'airbrush')):
    im, hots[n] = group('mspaint.exe', 1, rid)
    save(im, ACC, 'mspaint', 'cur-%s.png' % n)
json.dump(hots, open(os.path.join(ACC, 'mspaint', 'cursors.json'), 'w'))
for rid in (114, 115, 116, 117):
    save(group('mspaint.exe', 3, rid)[0], ACC, 'mspaint', 'ico-%d.png' % rid)
letters = bmp('mspaint.exe', 102)                                       # Fonts bar: bold, italic, underline
for i, n in enumerate(('bold', 'italic', 'underline')):
    save(key(letters.crop((16 * i, 0, 16 * i + 16, 15)), (192, 192, 192)), ACC, 'mspaint', 'font-%s.png' % n)

# ---------------------------------------------------------------- charmap.exe: font type icons (bitmap 110, normal row)
save(key(bmp('CharMap.exe', 110).crop((0, 0, 100, 12)), (0, 0, 255), (0, 0, 252), (0, 0, 248)), ACC, 'charmap', 'fonts.png')

# ---------------------------------------------------------------- textures of the OpenGL screen savers
TEX = os.path.join(ROOT, 'usr/share/paneless/screensavers/textures')


def ss_tex(d):
    """Their own format (magic a3a2a1a0): width, height, 8 bpp, RLE flag, size, 256 BGRA colours, rows bottom up."""
    magic, w, h, bpp, rle, size = struct.unpack_from('<IIIIII', d)
    assert magic == 0xa0a1a2a3 or magic == 0xa3a2a1a0, hex(magic)
    pal, o, out = d[24:24 + 1024], 24 + 1024, bytearray()
    if rle:
        while True:                                 # as in RLE8 bitmaps, but a literal block's length counts its two bytes
            n, k = d[o], d[o + 1]
            if n:                                   # n equal pixels
                out += bytes((k,)) * n; o += 2
            elif k == 1:                            # the end
                break
            elif k == 2:                            # skip right and up
                out += bytes(d[o + 2] + w * d[o + 3]); o += 4
            else:
                out += d[o + 2:o + k]; o += k
    else:
        out = bytearray(d[o:o + w * h])
    assert len(out) == w * h, (len(out), w * h)
    im = Image.frombytes('RGBA', (w, h), b''.join(bytes((pal[4 * v + 2], pal[4 * v + 1], pal[4 * v], pal[4 * v + 3])) for v in out))
    return im.transpose(Image.FLIP_TOP_BOTTOM)


if __name__ == '__main__':
    os.makedirs(TEX, exist_ok=True)
    for f in ('ssmaze.scr', 'ss3dfo.scr', 'sspipes.scr', 'sstext3d.scr'):
        for t, n, l, d in pe(f).resources():
            if t in (100, 101):
                try:
                    if t == 101:
                        im = ss_tex(d)
                    else:
                        im = Image.open(io.BytesIO(d))
                except Exception as e:
                    print('texture', f, t, n, 'failed', repr(e), d[:32].hex()); continue
                print('texture', f, t, n, im.size, im.mode, im.getextrema())
                im.save(os.path.join(TEX, '%s-%s.png' % (f[:-4], n)))
