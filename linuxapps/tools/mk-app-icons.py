#!/usr/bin/env python3
"""mk-app-icons.py: icons of the Document Viewer (a page under a magnifying glass, the Windows 2000 art of icons/) and of Archive Manager's
commands (its own box with a page, a folder or an arrow), written to rootfs/usr/share/icons/Win2K. @2 = every pixel doubled. Run after mk-icons.py."""
import os
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); T = H + "/../../icons/theme/Win2K"; OUT = H + "/../rootfs/usr/share/icons/Win2K"
PAL = {".": None, "k": "#000000", "w": "#ffffff", "g": "#808080", "l": "#c0c0c0", "y": "#ffff99", "d": "#808000", "G": "#00c000", "D": "#006000"}
PAGE = """
kkkkkk..
kwwwwkk.
kwwwwkkk
kwgggwwk
kwwwwwwk
kwggggwk
kwwwwwwk
kwggggwk
kwwwwwwk
kkkkkkkk"""
FOLDER = """
.ddd.....
dyyyd....
dyyyyddd.
dyyyyyyyk
dyyyyyyyk
dyyyyyyyk
dyyyyyyyk
.kkkkkkkk"""
ARROW = """
....D....
....DD...
DDDDDGD..
DGGGGGGD.
DGGGGGGGD
DGGGGGGD.
DDDDDGD..
....DD...
....D...."""
def glyph(s):
    r = s.strip("\n").split("\n"); im = Image.new("RGBA", (len(r[0]), len(r)))
    for y, l in enumerate(r):
        for x, c in enumerate(l):
            if PAL[c]: im.putpixel((x, y), tuple(int(PAL[c][i:i + 2], 16) for i in (1, 3, 5)) + (255,))
    return im
def save(im, px, kind, name):
    for d, k in ((f"{px}x{px}", 1), (f"{px}x{px}@2", 2)):
        os.makedirs(f"{OUT}/{d}/{kind}", exist_ok=True)
        im.resize((px * k, px * k), Image.NEAREST).save(f"{OUT}/{d}/{kind}/{name}.png", optimize=True)
for px in (16, 24, 32, 48):
    box = Image.open(f"{T}/{px}x{px}/mimetypes/engrampa.png").convert("RGBA"); box = box.crop(box.getbbox())
    k = 1 if px < 32 else 2 if px == 32 else 3
    for name, g in (("add-files-to-archive", PAGE), ("add-folder-to-archive", FOLDER), ("extract-archive", ARROW)):
        im = Image.new("RGBA", (px, px)); im.alpha_composite(box, (0, px - box.height))
        s = glyph(g); s = s.resize((s.width * k, s.height * k), Image.NEAREST); im.alpha_composite(s, (px - s.width, 0)); save(im, px, "actions", name)
    save(Image.open(f"{T}/{px}x{px}/actions/edit-find.png").convert("RGBA"), px, "apps", "atril")
save(Image.open(f"{T}/22x22/actions/edit-find.png").convert("RGBA"), 22, "apps", "atril")
# Document Viewer's Previous Page: the arrow of Next Page turned round ("go-up" is the folder of Up One Level)
for px in (16, 24, 32, 48):
    f = f"{OUT}/{px}x{px}/actions/go-down.png"
    save(Image.open(f if os.path.exists(f) else f"{T}/{px}x{px}/actions/go-down.png").convert("RGBA").transpose(Image.FLIP_TOP_BOTTOM), px, "actions", "page-previous")
