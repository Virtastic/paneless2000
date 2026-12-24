#!/usr/bin/env python3
"""Build the Win2K overlay icon theme from original Windows 2000 SP4 .ico files.

usage: python -I build_theme.py <icons_win2k_sp4_en extracted dir> <output theme dir>
needs Pillow. Reads mapping.tsv next to this script.

Per source icon, the frame with the highest colour depth <= 8 bpp is used for each
size (Windows 2000 icons are 16/32/48 px, max 256 colours; the few 32-bpp frames in
the pack come from SP3+ Automatic Updates / XP-era resources and are skipped when an
8-bpp frame exists).
Sizes produced:
  16, 32, 48 : native frame (16 falls back to a downscale of 32; 32 to 2x nearest of 16)
  22, 24     : native 16 centred on a transparent 22/24 canvas (crisp, like the Win2K tray)
  @2 (HiDPI) : nearest-neighbour 2x of the 1x image (48@2 from native 48, else 32 x3)
"""
import io, os, struct, sys, glob, collections
from PIL import Image

here = os.path.dirname(os.path.abspath(__file__))
src_root, out = sys.argv[1], sys.argv[2]
CTX = {'places': 'Places', 'devices': 'Devices', 'apps': 'Applications', 'actions': 'Actions',
       'status': 'Status', 'mimetypes': 'MimeTypes', 'categories': 'Categories'}

index = {}
for p in glob.glob(os.path.join(src_root, '**', '*.ico'), recursive=True):
    index[os.path.basename(p)] = p

def frames(path):
    b = open(path, 'rb').read()
    n = struct.unpack('<H', b[4:6])[0]
    best = {}
    for i in range(n):
        ent = b[6 + 16 * i: 22 + 16 * i]
        w, h, cc, r, pl, bpp, sz, off = struct.unpack('<BBBBHHII', ent)
        w = w or 256
        data = b[off:off + sz]
        real = 32 if data[:4] == b'\x89PNG' else struct.unpack('<H', data[14:16])[0]
        score = (real <= 8, real)            # prefer <=8bpp, then the deepest of those
        if w not in best or score > best[w][0]:
            one = struct.pack('<HHH', 0, 1, 1) + struct.pack('<BBBBHHII', *struct.unpack('<BBBBHHI', ent[:12]), 22) + data
            best[w] = (score, one, real)
    res = {}
    for w, (score, one, real) in best.items():
        im = Image.open(io.BytesIO(one)); im.load()
        res[w] = (im.convert('RGBA'), real)
    return res

def pad(im, size):
    c = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    c.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    return c

def nn(im, f):
    return im.resize((im.width * f, im.height * f), Image.NEAREST)

def render(fr):
    r = {}
    if 16 in fr: r[16] = fr[16]
    elif 32 in fr: r[16] = fr[32].resize((16, 16), Image.LANCZOS)
    elif 48 in fr: r[16] = fr[48].resize((16, 16), Image.LANCZOS)
    if 32 in fr: r[32] = fr[32]
    elif 48 in fr: r[32] = fr[48].resize((32, 32), Image.LANCZOS)
    else: r[32] = nn(r[16], 2)
    if 48 in fr: r[48] = fr[48]
    for s in (22, 24):
        r[s] = fr[s] if s in fr else pad(r[16], s)
    hi = {s: nn(r[s], 2) for s in (16, 22, 24, 32)}
    hi[48] = nn(r[48], 2) if 48 in r else nn(r[32], 3)
    return r, hi

used = collections.OrderedDict(); dirs = set(); log = []
seen = {}
for line in open(os.path.join(here, 'mapping.tsv')):
    if line.startswith('#') or not line.strip(): continue
    src, ctx, label, names = line.rstrip('\n').split('\t')
    f, rid = src.split(':', 1)
    path = index[f'{f}_14_{rid}.ico']
    fr_raw = frames(path)
    fr = {w: v[0] for w, v in fr_raw.items()}
    r, hi = render(fr)
    names = names.split()
    for n in names:
        if n in seen: print(f'warning: {n} mapped twice ({seen[n]} and {src}); keeping first', file=sys.stderr)
    names = [n for n in names if n not in seen]
    for n in names: seen[n] = src
    if not names: continue
    first = names[0]
    for scale, imgs in ((1, r), (2, hi)):
        for s, im in imgs.items():
            d = f'{s}x{s}' + ('' if scale == 1 else '@2') + '/' + ctx
            dirs.add((d, s, scale, ctx))
            os.makedirs(os.path.join(out, d), exist_ok=True)
            im.save(os.path.join(out, d, first + '.png'), optimize=True)
            for n in names[1:]:
                l = os.path.join(out, d, n + '.png')
                if os.path.lexists(l): os.remove(l)
                os.symlink(first + '.png', l)
    log.append((src, label, ctx, ','.join(f'{w}px/{fr_raw[w][1]}bpp' for w in sorted(fr_raw)), names))

order = sorted(dirs, key=lambda d: (d[2], d[1], d[3]))
with open(os.path.join(out, 'index.theme'), 'w') as fh:
    fh.write('[Icon Theme]\nName=Win2K\nComment=Windows 2000 Professional icons (overlay on Idk2k)\n'
             'Inherits=Idk2k,hicolor\nExample=computer\nHidden=false\n'
             'DesktopDefault=48\nDesktopSizes=16,22,24,32,48\nToolbarDefault=16\nToolbarSizes=16,22,24,32\n'
             'MainToolbarDefault=16\nMainToolbarSizes=16,22,24,32\nSmallDefault=16\nSmallSizes=16\n'
             'PanelDefault=16\nPanelSizes=16,22,24,32,48\nDialogDefault=32\nDialogSizes=16,32,48\n\n')
    fh.write('Directories=' + ','.join(d[0] for d in order) + '\n\n')
    for d, s, scale, ctx in order:
        fh.write(f'[{d}]\nSize={s}\nScale={scale}\nContext={CTX[ctx]}\nType=Fixed\n\n')
with open(os.path.join(out, 'BUILD-LOG.tsv'), 'w') as fh:
    fh.write('source\tWindows 2000 name\tcontext\tnative frames used\ticon names\n')
    for src, label, ctx, frs, names in log:
        fh.write(f'{src}\t{label}\t{ctx}\t{frs}\t{" ".join(names)}\n')
print(f'{len(seen)} icon names from {len(log)} Windows 2000 icons, {len(dirs)} directories')
