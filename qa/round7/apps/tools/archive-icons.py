#!/usr/bin/env python3
"""archive-icons.py WIN2K_ICON_DIR OUTDIR [sheet.png]: our own pictures for the archive program (a carton), in place of the
clamp, which looked like another company's program. The small page and folder are the desktop's own 16 px icons.
@2 files are the 1x art with every pixel doubled, the rule for the rest of the desktop."""
import os, sys
from PIL import Image, ImageDraw
SRC, OUT = sys.argv[1], sys.argv[2]
K, D, M, L, H = (0, 0, 0, 255), (128, 96, 48, 255), (192, 152, 88, 255), (224, 192, 128, 255), (248, 228, 184, 255)
def carton32(top=13):
    im = Image.new("RGBA", (32, 32)); d = ImageDraw.Draw(im)
    b = 30
    d.polygon([(5, top + 3), (20, top + 3), (20, b), (5, b)], fill=L, outline=K)            # front
    d.polygon([(20, top + 3), (27, top - 1), (27, b - 5), (20, b)], fill=M, outline=K)       # side
    d.polygon([(5, top + 3), (12, top - 1), (27, top - 1), (20, top + 3)], fill=D, outline=K)   # opening
    d.polygon([(5, top + 3), (1, top + 7), (16, top + 7), (20, top + 3)], fill=H, outline=K)  # front flap
    d.polygon([(27, top - 1), (31, top + 2), (24, top + 6), (20, top + 3)], fill=L, outline=K)  # side flap
    d.line([(6, b - 1), (19, b - 1)], fill=M); d.rectangle([8, b - 6, 13, b - 3], fill=H, outline=D)
    return im
def carton16():
    im = Image.new("RGBA", (16, 16)); d = ImageDraw.Draw(im)
    d.rectangle([2, 7, 10, 15], fill=L, outline=K); d.polygon([(10, 7), (14, 4), (14, 12), (10, 15)], fill=M, outline=K)
    d.polygon([(2, 7), (6, 4), (14, 4), (10, 7)], fill=D, outline=K); d.line([(0, 9), (2, 7)], fill=K); d.line([(1, 9), (9, 9)], fill=H)
    return im
def arrow(im, x, y, up, s=1):
    d = ImageDraw.Draw(im); g, k = (0, 160, 0, 255), K
    if s == 1:
        p = [(x + 4, y), (x + 8, y + 4), (x + 6, y + 4), (x + 6, y + 9), (x + 2, y + 9), (x + 2, y + 4), (x, y + 4)]
        if not up: p = [(a, 2 * y + 9 - b) for a, b in p]
        d.polygon(p, fill=g, outline=k)
    else:
        for i in range(3): d.line([(x + 2 - i, y + (i if up else 5 - i)), (x + 2 + i, y + (i if up else 5 - i))], fill=(0, 112, 0, 255))
        d.line([(x + 2, y + (3 if up else 0)), (x + 2, y + (5 if up else 2))], fill=(0, 112, 0, 255))
def small(n): return Image.open(f"{SRC}/16x16/{n}.png").convert("RGBA")
def big(item, up):
    im = carton32(16)
    if item: im2 = Image.new("RGBA", (32, 32)); im2.alpha_composite(item, (2 if up is not None else 8, 0)); im2.alpha_composite(im); im = im2
    if up is not None: arrow(im, 20, 3, up)
    return im
def little(up, item=None):
    im = carton16()
    if item: im.alpha_composite(item.resize((9, 9), Image.NEAREST), (0, 0))
    arrow(im, 9 if item else 6, 0, up, 0); return im
page = next(small(n) for n in ("mimetypes/text-plain", "mimetypes/text-x-generic") if os.path.exists(f"{SRC}/16x16/{n}.png"))
fold = small("places/folder")
A = {"actions/add-files-to-archive": (big(page, False), little(False)), "actions/add-folder-to-archive": (big(fold, False), little(False, fold)),
     "actions/extract-archive": (big(page, True), little(True)), "mimetypes/engrampa": (carton32(9), carton16())}
sheet = Image.new("RGB", (4 * 200, 200), (212, 208, 200))
for i, (n, (b, s)) in enumerate(A.items()):
    c, base = n.split("/")
    for px, im in ((16, s), (24, None), (32, b), (48, None)):
        if im is None: im = Image.new("RGBA", (px, px)); im.alpha_composite(s if px == 24 else b, (4, 4) if px == 24 else (8, 8))
        for dd, k in ((f"{px}x{px}", 1), (f"{px}x{px}@2", 2)):
            os.makedirs(f"{OUT}/{dd}/{c}", exist_ok=True); im.resize((px * k, px * k), Image.NEAREST).save(f"{OUT}/{dd}/{c}/{base}.png")
    x = b.resize((160, 160), 0); sheet.paste(x, (i * 200, 0), x); x = s.resize((48, 48), 0); sheet.paste(x, (i * 200 + 140, 140), x)
if len(sys.argv) > 3: sheet.save(sys.argv[3])
