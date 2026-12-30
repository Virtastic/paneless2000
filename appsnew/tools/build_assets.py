#!/usr/bin/env python3
"""build_assets.py EXPDIR ROOTFS: dialog templates, strings, icons and bitmaps of the Windows 2000 programs rebuilt here, read
from the CD files extract.sh put into a scratch folder. Pictures and text only: PE files are parsed, never executed or copied.
Needs Pillow; run with python -I. The reading code is accessories2/tools/build_assets.py's."""
import io, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pe import PE
from PIL import Image

EXP, ROOT = sys.argv[1:3]
SHARE = os.path.join(ROOT, 'usr/share/paneless/cpl2')
DLG, ICO = os.path.join(SHARE, 'dlg'), os.path.join(SHARE, 'ico')


def dib(d):
    hs, = struct.unpack_from('<I', d, 0)
    if hs == 12:                                     # BITMAPCOREHEADER
        bpp, = struct.unpack_from('<H', d, 10); nc = 1 << bpp if bpp <= 8 else 0; ent = 3
    else:
        bpp, = struct.unpack_from('<H', d, 14); ent = 4
        nc = struct.unpack_from('<I', d, 32)[0] or (1 << bpp if bpp <= 8 else 0)
    return Image.open(io.BytesIO(b'BM' + struct.pack('<IHHI', 14 + len(d), 0, 0, 14 + hs + nc * ent) + d)).convert('RGB')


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


def save(im, *path):
    p = os.path.join(*path); os.makedirs(os.path.dirname(p), exist_ok=True)
    im.save(p, optimize=True)


CLS = {0x80: 'BUTTON', 0x81: 'EDIT', 0x82: 'STATIC', 0x83: 'LISTBOX', 0x84: 'SCROLLBAR', 0x85: 'COMBOBOX'}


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
        c = CLS.get(c, c) if isinstance(c, int) else c.replace(' ', '')     # 'Link Window'
        t = '#%d' % t if isinstance(t, int) else esc(t)
        out.append("  %-18s id=%-10d %4d,%4d %4dx%-4d style=%08x ex=%08x '%s'" % (c, cid, cx, cy, cw, ch, cst, cex, t))
    out = [l for l in out if not l.lstrip().startswith('NativeFontCtl')]    # an invisible helper window
    return '\n'.join(out) + '\n'


# file -> (module, dialogs or None for all, string id range or None for all, group icons or None for all)
MODULES = {
    'sndvol32.exe': ('sndvol32', (101, 102, 107, 108, 109, 110), None, (301, 302)),
    'hypertrm.dll': ('hypertrm', (100, 200, 400, 600, 1200, 1300, 1500, 2300, 2400, 2500, 2700, 2900, 3500), None, ()),
    'hticons.dll': ('hticons', (), (), None),
    'serialui.dll': ('serialui', None, None, ()),
    'narrator.exe': ('narrator', (101, 110, 122, 123), None, None),
    'cdplayer.exe': ('cdplayer', (102, 105, 118, 121), None, (101, 110, 111, 112, 116, 201)),
}


def icons(pe, module, ids):
    raw = {(t, n): d for t, n, l, d in pe.resources() if t in (3, 14)}
    for (t, n), d in raw.items():
        if t != 14 or (ids is not None and n not in ids):
            continue
        best = {}
        for i in range(struct.unpack_from('<H', d, 4)[0]):
            w, h, _, _, _, bpp, _, rid = struct.unpack_from('<BBBBHHIH', d, 6 + 14 * i)
            if (3, rid) in raw and bpp <= 8 and bpp >= best.get(w, (0,))[0]:
                best[w] = (bpp, rid)
        for w, (bpp, rid) in best.items():
            im = picture(raw[(3, rid)])[0]
            save(im, ICO, '%s-%s-%d.png' % (module, n, w))
            save(im.resize((im.width * 2, im.height * 2), Image.NEAREST), ICO, '%s-%s-%d@2.png' % (module, n, w))


for f, (m, dlgs, strs, icos) in MODULES.items():
    pe = PE(os.path.join(EXP, f))
    os.makedirs(os.path.join(DLG, m), exist_ok=True)
    for t, n, l, d in pe.resources():
        if t == 5 and (dlgs is None or n in dlgs):
            open(os.path.join(DLG, m, 'DIALOG_%s.txt' % n), 'w', encoding='utf-8').write(template(d))
    with open(os.path.join(DLG, m, 'strings.txt'), 'w', encoding='utf-8') as fo:
        for k, v in sorted(pe.strings().items()):
            if strs is None or k in strs:
                fo.write('%d %s\n' % (k, esc(v)))
    icons(pe, m, icos)
