#!/usr/bin/env python3
"""make-search-icon.py SHELL32.DLL ICONDIR : the picture of the Search Results folder, shell32's icon group 134 (every pixel is in the real
screenshot qa/refs/gbg_system_features_search_win2000pro.png). Group 23, used until round 10, is the Start menu's Search. No 48 px size exists."""
import io, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../accessories2/tools'))
from pe import PE
from PIL import Image
icons = {n: d for t, n, _l, d in PE(sys.argv[1]).resources() if t == 3}
for sz, n in ((32, 256), (16, 257)):
    d = icons[n]; bpp = struct.unpack_from('<H', d, 14)[0]
    im = Image.open(io.BytesIO(struct.pack('<HHHBBBBHHII', 0, 1, 1, sz, sz, 0, 0, 1, bpp, len(d), 22) + d)).convert('RGBA')
    for suf, k in (('', 1), ('@2', 2)):
        o = '%s/%dx%d%s/places' % (sys.argv[2], sz, sz, suf); os.makedirs(o, exist_ok=True)
        im.resize((sz * k, sz * k), Image.NEAREST).save(o + '/paneless-search-results.png', optimize=True)
