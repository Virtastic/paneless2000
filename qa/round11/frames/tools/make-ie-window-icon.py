#!/usr/bin/env python3
"""make-ie-window-icon.py MSHTML.DLL ICONTHEMEDIR : Internet Explorer's title bar and taskbar picture.
A page in Internet Explorer 5 shows the HTML document's own icon, mshtml.dll's (icon 23 at 16x16, 256 colours): every pixel of it is
in the real screenshot qa/refs/gbg_applications_internet_browser_win2000pro.png. iexplore.exe's (used until round 10) is one
column narrower and one row shorter. Writes {16x16,32x32,48x48}{,@2}/apps/main-window.png."""
import io, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../accessories2/tools'))
from pe import PE
from PIL import Image

icons, groups = {}, []
for t, n, _l, d in PE(sys.argv[1]).resources():
    if t == 3: icons[n] = d
    if t == 14: groups.append([struct.unpack_from('<BBBBHHIH', d, 6 + 14 * i) for i in range(struct.unpack_from('<H', d, 4)[0])])
g = next(g for g in groups if any(e[-1] == 23 for e in g))
print('group', [(e[0], e[5], e[-1]) for e in g])
best = {}
for w, _h, _c, _r, _p, bpp, _s, n in g:
    if w not in best or bpp > best[w][0]: best[w] = (bpp, n)
for sz, (bpp, n) in best.items():
    if sz not in (16, 32, 48): continue
    d = icons[n]
    im = Image.open(io.BytesIO(struct.pack('<HHHBBBBHHII', 0, 1, 1, sz, sz, 0, 0, 1, bpp, len(d), 22) + d)).convert('RGBA')
    for suf, k in (('', 1), ('@2', 2)):
        o = '%s/%dx%d%s/apps' % (sys.argv[2], sz, sz, suf); os.makedirs(o, exist_ok=True)
        im.resize((sz * k, sz * k), Image.NEAREST).save(o + '/main-window.png', optimize=True)
        print(o.split('/')[-2], bpp, 'bit, icon', n)
