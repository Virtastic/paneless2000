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
# PDF files: a page of our own (a red heading, a small picture, lines of text) on Windows 2000's own page; Idk2k's icon carries Adobe's logo
W, K, G, R, B, S, V = "#ffffff", "#000000", "#808080", "#800000", "#0000ff", "#00ffff", "#008000"
PDF = {  # size: (left, top, right, bottom of what the page's own picture covers), then rectangles (x, y, width, height, colour)
    48: ((9, 12, 40, 41), [(11, 12, 18, 3, R), (11, 19, 12, 10, K), (12, 20, 10, 8, S), (12, 25, 10, 3, V), (18, 21, 2, 2, "#ffff00"), (13, 24, 4, 1, V)] +
         [(26, y, w, 1, K) for y, w in ((19, 11), (22, 12), (25, 10), (28, 12))] + [(11, y, w, 1, K) for y, w in ((32, 27), (35, 25), (38, 27), (41, 14))]),
    32: ((6, 7, 27, 27), [(8, 8, 11, 2, R), (8, 12, 8, 7, K), (9, 13, 6, 5, S), (9, 16, 6, 2, V), (12, 14, 1, 1, "#ffff00")] +
         [(18, y, w, 1, K) for y, w in ((12, 7), (14, 8), (16, 6), (18, 8))] + [(8, y, w, 1, K) for y, w in ((21, 18), (23, 16), (25, 18))]),
    16: ((3, 4, 13, 13), [(4, 3, 5, 1, R), (4, 5, 4, 4, K), (5, 6, 2, 1, S), (5, 7, 2, 1, V)] + [(9, y, 4, 1, K) for y in (6, 8)] + [(4, y, w, 1, K) for y, w in ((10, 9), (12, 7))])}
rgb = lambda c: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
def pdf(px):
    im = Image.open(f"{T}/{px}x{px}/mimetypes/unknown.png").convert("RGBA"); (a, b, c, d), what = PDF[px]
    for x, y, w, h, col in [(a, b, c - a, d - b, W)] + what: im.paste(rgb(col), (x, y, x + w, y + h))
    return im
# everything the Document Viewer opens that had Adobe's or Word's sign
NAMES = ("application-pdf", "pdf", "gnome-mime-application-pdf", "application-postscript", "gnome-mime-application-postscript", "gnome-mime-application-x-gzpostscript",
         "gnome-mime-application-x-dvi", "image-x-eps")
for px in (16, 22, 24, 32, 48):
    if px in PDF: im = pdf(px)
    else: im = Image.new("RGBA", (px, px)); im.alpha_composite(pdf(16), ((px - 16) // 2, (px - 16) // 2))          # as the other icons of these sizes
    for n in NAMES: save(im, px, "mimetypes", n)
    save(im, px, "apps", "x-pdf")
