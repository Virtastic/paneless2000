#!/usr/bin/env python3
"""icons16.py CD-FILES ROOTFS: small icons as pictures of the program, and the icons of the windows (16 and 32 px, doubled for 2x)"""
import io, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../round10/look/tools'))
import dlgs
from PIL import Image
X, R = sys.argv[1:3]
def icon(f, gid, size):
    d = open(os.path.join(X, f), 'rb').read(); ic = {str(i): m for i, m in dlgs.res(d, 3)}; m = {str(i): m for i, m in dlgs.res(d, 14)}[str(gid)]; best = None
    for k in range(struct.unpack_from('<H', m, 4)[0]):
        w, h, c, _, pl, bpp, n, rid = struct.unpack_from('<BBBBHHIH', m, 6 + 14 * k)
        if w == size and (best is None or bpp > best[0]): best = (bpp, w, h, c, pl, rid)
    if not best: return None
    bpp, w, h, c, pl, rid = best; data = ic[str(rid)]
    return Image.open(io.BytesIO(struct.pack('<HHH', 0, 1, 1) + struct.pack('<BBBBHHII', w, h, c, 0, pl, bpp, len(data), 22) + data)).convert('RGBA')
B = R + '/usr/share/paneless/netmeeting/'
for i in (111, 112, 148, 149, 135, 185, 603, 604, 606, 607, 608, 609, 610, 611, 613): icon('conf.exe', i, 16).save(B + 'st-%d.png' % i)
for i in (101, 102): icon('nmft.dll', i, 16).save(B + 'ft-%d.png' % i)
for name, f, i in (('netmeeting', 'conf.exe', 2), ('nm-chat', 'nmchat.dll', 105), ('nm-files', 'nmft.dll', 100), ('nm-board', 'nmwb.dll', 1), ('nm-share', 'nmas.dll', 101), ('nm-shared', 'nmas.dll', 102), ('mnmsrvc', 'mnmsrvc.exe', 100), ('nm-camera', 'conf.exe', 193)):
    for s in (16, 32):
        im = icon(f, i, s)
        for suf, k in (('', 1), ('@2', 2)):
            d = '%s/usr/share/icons/Win2K/%dx%d%s/apps' % (R, s, s, suf); os.makedirs(d, exist_ok=True); im.resize((s * k, s * k), 0).save('%s/paneless-%s.png' % (d, name))
