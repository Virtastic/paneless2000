#!/usr/bin/env python3
"""Convert the original WordPad toolbar/ruler bitmaps to PNG strips with alpha.

usage: python -I build_wordpad_art.py <peres.py output dir of wordpad.exe> <apps2/rootfs>

wordpad.exe comes from WORDPAD.EX_ on the Win2K SP4 ISO (see refs/SOURCES.md); resources were
dumped with ../everyday/tools/peres.py. In the toolbar strips the button face colour
(192,192,192) is the transparent key (TBSTYLE / CreateMappedBitmap behaviour).
Outputs (usr/share/paneless-wordpad/):
  tb-standard.png   BITMAP 140, 17 glyphs 16x16 (New Open Save Print Preview Find Cut Copy Paste Undo
                    DateTime Pen Period Space Backspace NewLine Font)
  tb-format.png     BITMAP 139, 8 glyphs 16x16 (Bold Italic Underline Color Left Center Right Bullets)
  ruler-*.png       BITMAP 131..138 ruler indent / tab markers (white kept, grey keyed)
"""
import os, sys
from PIL import Image

src, root = sys.argv[1], sys.argv[2]
out = os.path.join(root, "usr/share/paneless-wordpad")
os.makedirs(out, exist_ok=True)


def keyed(name, key=(192, 192, 192)):
    im = Image.open(os.path.join(src, name)).convert("RGBA")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y][:3] == key:
                px[x, y] = (0, 0, 0, 0)
    return im


keyed("BITMAP_140.bmp").save(os.path.join(out, "tb-standard.png"), optimize=True)
keyed("BITMAP_139.bmp").save(os.path.join(out, "tb-format.png"), optimize=True)

def masked(img, mask, name):
    # image + AND-mask pairs: mask white = transparent
    im = Image.open(os.path.join(src, img)).convert("RGBA")
    mk = Image.open(os.path.join(src, mask)).convert("RGB")
    px, mp = im.load(), mk.load()
    for y in range(im.height):
        for x in range(im.width):
            if mp[x, y] == (255, 255, 255):
                px[x, y] = (0, 0, 0, 0)
    im.save(os.path.join(out, name), optimize=True)


masked("BITMAP_131.bmp", "BITMAP_132.bmp", "ruler-box.png")         # left-indent box (moves both)
masked("BITMAP_133.bmp", "BITMAP_134.bmp", "ruler-first.png")       # first-line indent (top, points down)
masked("BITMAP_137.bmp", "BITMAP_138.bmp", "ruler-left.png")        # hanging/left indent (points up)
masked("BITMAP_135.bmp", "BITMAP_136.bmp", "ruler-tab.png")         # left tab stop "L"
print("ok", out)

# client-edge.png / client-edge@2.png: 5x5 EDGE_SUNKEN border image (sliced 2px) for the text area
def edge_img(scale):
    S, H, D, F, W = (128, 128, 128, 255), (255, 255, 255, 255), (64, 64, 64, 255), (212, 208, 200, 255), (255, 255, 255, 0)
    im = Image.new("RGBA", (5, 5), W)
    px = im.load()
    for i in range(5):
        px[i, 0] = S; px[0, i] = S
        px[i, 4] = H; px[4, i] = H
    for i in range(1, 4):
        px[i, 1] = D; px[1, i] = D
        px[i, 3] = F; px[3, i] = F
    px[4, 0] = H; px[0, 4] = H
    px[3, 1] = F; px[1, 3] = F
    if scale > 1:
        im = im.resize((5 * scale, 5 * scale), Image.NEAREST)
    return im


edge_img(1).save(os.path.join(out, "client-edge.png"))
edge_img(2).save(os.path.join(out, "client-edge@2.png"))
