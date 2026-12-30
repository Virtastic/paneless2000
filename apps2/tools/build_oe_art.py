#!/usr/bin/env python3
"""Outlook Express art for the Thunderbird restyle, from the Win2K SP4 msoeres.dll resources.

usage: build_oe_art.py <peres-out-of-msoeres.dll> <win2k-icon-theme-dir> <apps2/rootfs>
  toolbar:  BITMAP_27 (cold, grey) + BITMAP_28 (hot) 22x20 strips, key colour magenta
            -> share/paneless/oe/chrome/oe/tb-<name>[-hot].png and @2 (nearest)
  throbber: BITMAP_33 frame 0 (22x22, the static Windows flag of the menu bar)
  start page: the original front page GIF/JPEG images -> share/paneless/oe/start/
"""
import os, shutil, sys
from PIL import Image

src, theme, root = sys.argv[1:4]
chrome = os.path.join(root, "usr/share/paneless/oe/chrome/oe")
start = os.path.join(root, "usr/share/paneless/oe/start")
os.makedirs(chrome, exist_ok=True)
os.makedirs(start, exist_ok=True)

TB = {  # name: index in the 61-image toolbar strip
    "newmail": 22, "reply": 32, "replyall": 33, "forward": 47, "print": 29,
    "delete": 5, "sendrecv": 36, "addresses": 0, "find": 7,
    "stop": 37, "send": 54, "save": 35, "attach": 49, "next": 50, "prev": 51,
}


def keyed(im, key=(255, 0, 255)):
    im = im.convert("RGBA")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y][:3] == key:
                px[x, y] = (0, 0, 0, 0)
    return im


def save2(im, path):
    im.save(path + ".png", optimize=True)
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(path + "@2.png", optimize=True)


cold = Image.open(os.path.join(src, "BITMAP_27.bmp")).convert("RGB")
hot = Image.open(os.path.join(src, "BITMAP_28.bmp")).convert("RGB")
for name, i in TB.items():
    box = (i * 22, 0, i * 22 + 22, 20)
    save2(keyed(cold.crop(box)), os.path.join(chrome, "tb-" + name))
    save2(keyed(hot.crop(box)), os.path.join(chrome, "tb-" + name + "-hot"))

thr = Image.open(os.path.join(src, "BITMAP_33.bmp")).convert("RGB")
save2(thr.crop((0, 0, 22, 22)), os.path.join(chrome, "throbber"))

# 16x16 icons for the "Outlook Express" folder bar and the folder tree, from the Win2K icon theme overlay
for name, rel in (("msimn16", "16x16/apps/msimn.png"), ("msimn32", "32x32/apps/msimn.png")):
    p = os.path.join(theme, rel)
    if os.path.exists(p):
        save2(Image.open(p).convert("RGBA"), os.path.join(chrome, name))

# small folder icons (BITMAP_16: 34 x 16x16, magenta key) for the folder tree
fold = Image.open(os.path.join(src, "BITMAP_16.bmp")).convert("RGB")
for k in range(fold.width // 16):
    save2(keyed(fold.crop((k * 16, 0, k * 16 + 16, 16))), os.path.join(chrome, "fld-%02d" % k))

for f in os.listdir(src):
    if f.startswith("2110_") and f.endswith((".GIF.bin", ".JPG.bin")):
        shutil.copyfile(os.path.join(src, f), os.path.join(start, f[5:-4].lower()))
print("ok")

# tree expander boxes (Win2K TreeView: 9x9 grey box, black sign)
for name, plus in (("tw-plus", True), ("tw-minus", False)):
    im = Image.new("RGBA", (9, 9), (255, 255, 255, 255))
    px = im.load()
    for i in range(9):
        for (x, y) in ((i, 0), (i, 8), (0, i), (8, i)):
            px[x, y] = (128, 128, 128, 255)
    for i in range(2, 7):
        px[i, 4] = (0, 0, 0, 255)
        if plus:
            px[4, i] = (0, 0, 0, 255)
    save2(im, os.path.join(chrome, name))
print("ok tree")
