#!/bin/bash
# Builds shell2/rootfs/usr/share/ment2k/shell2/*.png (1x + @2 nearest-neighbour, like Win2K at 200 %).
# Sources: authentic Win2K SP4 shell32.dll icons (extracted .ico, user-authorized assets) and the native 1x
# guidebookgallery Search screenshot (refs/gbg-search.png) for the Search Results banner art.
set -e
P=$(cd "$(dirname "$0")/.." && pwd); OUT=$P/rootfs/usr/share/ment2k/shell2; mkdir -p $OUT
ICO=${ICO:-/var/tmp/ment2k-installer-work/icozip/WINNT/system32}
PY=${PY:-/tmp/ment2k-scratch/venv/bin/python}
# name:shell32-id, or name:file:id
MAP="fo-desktop-web:180 fo-desktop-classic:181 fo-webview-on:182 fo-webview-off:183 fo-browse-same:184
fo-browse-new:185 fo-click-single:186 fo-click-double:187 fo-folderviews:37 search-files:134 search-computers:135
startmenu-customize:explorer.exe:107 startmenu-clear:explorer.exe:108 fo-filetypes:2 offline:19"
$PY -I - "$ICO" "$OUT" $MAP <<'PYEOF'
import sys, os
from PIL import Image
ico, out = sys.argv[1], sys.argv[2]
for m in sys.argv[3:]:
    name, *src, n = m.split(':')
    ico_name = '%s_14_%s.ico' % (src[0] if src else 'shell32.dll', n)
    im = Image.open(next(p for p in (os.path.join(ico, ico_name), os.path.join(ico, '..', ico_name)) if os.path.exists(p)))
    sizes = im.ico.sizes()
    for px, suffix in ((32, ''), (16, '-16')):
        best = (px, px) if (px, px) in sizes else max(sizes)
        im.size = best
        i = im.convert('RGBA')
        if i.size != (px, px):
            i = i.resize((px, px), Image.NEAREST)
        i.save(os.path.join(out, name + suffix + '.png'))
        i.resize((px * 2, px * 2), Image.NEAREST).save(os.path.join(out, name + suffix + '@2.png'))
PYEOF
magick "$P/refs/gbg-search.png" -crop 130x50+263+102 +repage "$OUT/search-banner.png"
magick "$OUT/search-banner.png" -filter point -resize 200% "$OUT/search-banner@2.png"
ls $OUT
