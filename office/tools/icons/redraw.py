#!/usr/bin/env python3
"""redraw.py images_office2000.zip NAME...: put pictures of art.py into the finished zip (build.py's MAP says which commands they belong to), without
the CD's bitmaps that build.py needs. Then run png2svgzip.py. NAME = a picture of art.py."""
import ast, io, os, sys, zipfile
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
from art import ART, PAL
tree = ast.parse(open(os.path.join(here, "build.py")).read())
MAP = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "MAP")
zpath, names = sys.argv[1], sys.argv[2:]
def png(im):
    b = io.BytesIO(); im.save(b, "PNG", optimize=True); return b.getvalue()
new = {}
for n in names:
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0)); big = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    for y, r in enumerate(ART[n]):
        for x, ch in enumerate(r):
            if PAL[ch]: im.putpixel((x, y), PAL[ch] + (255,))
    big.paste(im, (4, 4))
    for c in MAP[n].split():
        c = c.rstrip("?!"); new[f"cmd/sc_{c}.png"], new[f"cmd/lc_{c}.png"] = png(im), png(big)
with zipfile.ZipFile(zpath) as zi, zipfile.ZipFile(zpath + ".new", "w", zipfile.ZIP_DEFLATED) as zo:
    for i in zi.infolist(): zo.writestr(i, new.pop(i.filename, None) or zi.read(i))
os.replace(zpath + ".new", zpath); print("not in the zip, left out:", sorted(new) or "none")
