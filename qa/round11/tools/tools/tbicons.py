#!/usr/bin/env python3
"""tbicons.py CD-BITMAP-FOLDER OUT : toolbar pictures of System Information and the Print button, from the CD's bitmap strips
(msinfo32.dll bitmap 216, mmcndmgr.dll bitmap 202), as icons/16 and 16@2 of admintools."""
import os, sys
from PIL import Image
src, out = sys.argv[1:3]
for f, n, names in (('msi-216.bmp', 4, ('tb-nfo-save', 'tb-nfo-open', 'tb-nfo-report', 'tb-nfo-find')), ('mmcn-202.bmp', 17, {12: 'tb-print'})):
    im = Image.open(os.path.join(src, f)).convert('RGBA')
    print(f, im.size, im.getpixel((0, 0)))
    for i in range(n):
        name = names.get(i) if isinstance(names, dict) else names[i]
        if not name:
            continue
        g = im.crop((16 * i, 0, 16 * i + 16, 16))
        g.putdata([(0, 0, 0, 0) if p[:3] == (255, 0, 255) else p for p in list(g.get_flattened_data() if hasattr(g, 'get_flattened_data') else g.getdata())])
        for d, k in (('16', 1), ('16@2', 2)):
            os.makedirs(os.path.join(out, d), exist_ok=True)
            g.resize((16 * k, 16 * k), 0).save(os.path.join(out, d, name + '.png'), optimize=True)
