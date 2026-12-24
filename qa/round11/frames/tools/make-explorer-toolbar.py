#!/usr/bin/env python3
"""make-explorer-toolbar.py BROWSEUI.DLL TBDIR OUTDIR
The Standard Buttons of Explorer from the CD's own picture strips (browseui.dll: 267/268 = grey and coloured pictures of the browser,
278/279 = those of the file window, 290/291 = Go). Until round 10 the coloured pictures were the grey ones tinted by hand.
Finds every button by its grey picture in TBDIR (which came from real screenshots) and writes <name>-cold.png, -hot.png and -disabled.png."""
import glob, io, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../accessories2/tools'))
from pe import PE
from PIL import Image
import numpy as np
strips = {}
for t, n, _l, b in PE(sys.argv[1]).resources():
    if t == 2 and n in (267, 268, 278, 279, 290, 291):
        hs, w, h, _p, bpp = struct.unpack_from('<IiiHH', b)
        pal = (struct.unpack_from('<I', b, 32)[0] or 1 << bpp) * 4
        a = np.array(Image.open(io.BytesIO(b'BM' + struct.pack('<IHHI', 14 + len(b), 0, 0, 14 + hs + pal) + b)).convert('RGBA'))
        a[(a[:, :, :3] == (255, 0, 255)).all(2)] = 0
        strips[n] = a
# where the grey picture in TBDIR was drawn by hand: the place found on the embossed picture of the real screenshot (0 px different)
FIXED = {'back': (0, 0, 267, 268, 0, 0, 0), 'forward': (0, 0, 267, 268, 1, 0, 0), 'moveto': (0, 0, 278, 279, 44, 0, 0),
         'copyto': (0, 0, 278, 279, 45, 0, 0)}
os.makedirs(sys.argv[3], exist_ok=True)
for f in sorted(glob.glob(sys.argv[2] + '/*-cold.png')):
    name = os.path.basename(f)[:-9]
    c = np.array(Image.open(f).convert('RGBA')).astype(int)
    best = []
    for cold, hot in ((267, 268), (278, 279), (290, 291)):
        a = strips[cold]
        for i in range(a.shape[1] // 16):
            cell = np.zeros((16, 16, 4), int); q = a[:, i * 16:i * 16 + 16]; cell[:q.shape[0], :q.shape[1]] = q
            for dx in range(-3, 4):
                for dy in range(-2, 3):
                    m = np.roll(np.roll(cell, dx, 1), dy, 0)
                    e = (((m[:, :, 3] > 0) != (c[:, :, 3] > 0)) | ((m[:, :, 3] > 0) & (np.abs(m[:, :, :3] - c[:, :, :3]).max(2) > 12))).sum()
                    best.append((int(e), abs(dx) + abs(dy), cold, hot, i, dx, dy))
    e, _d, cold, hot, i, dx, dy = FIXED.get(name) or min(best)
    print('%-8s strip %d/%d picture %d moved %+d%+d, %d px differ' % (name, cold, hot, i, dx, dy, e), sorted(best)[1][:5])
    if e > 60:
        print('   not found, left alone'); continue
    for n, suf in ((cold, 'cold'), (hot, 'hot')):
        cell = np.zeros((16, 16, 4), np.uint8); q = strips[n][:, i * 16:i * 16 + 16]; cell[:q.shape[0], :q.shape[1]] = q
        Image.fromarray(np.roll(np.roll(cell, dx, 1), dy, 0)).save('%s/%s-%s.png' % (sys.argv[3], name, suf), optimize=True)
    if name in ('delete', 'go'):              # the real Delete is never embossed (My Computer, Control Panel, Recycle Bin, Search Results)
        if name == 'delete':
            Image.open('%s/delete-cold.png' % sys.argv[3]).save('%s/delete-disabled.png' % sys.argv[3])
        continue
    # comctl32's greyed picture: grey where the cold one is not white, white one pixel down and right of it
    cell = np.array(Image.open('%s/%s-cold.png' % (sys.argv[3], name)))
    d = (cell[:, :, 3] > 0) & (cell[:, :, :3].mean(2) < 250)
    out = np.zeros((17, 17, 4), np.uint8)
    out[1:, 1:][d] = (255, 255, 255, 255)
    out[:16, :16][d] = (128, 128, 128, 255)
    Image.fromarray(out).save('%s/%s-disabled.png' % (sys.argv[3], name), optimize=True)
