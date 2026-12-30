#!/usr/bin/env python3
"""Regenerate theme/gtk-4.0/assets/ from the PANELESS gtk-3.0 PNGs, recoloured to the exact
Windows 2000 system palette.

The PANELESS gtk-3.0 PNGs are inherited from Chicago95 and still carry Win95 greys:
#c0c0c0 (Win95 buttonface / 3DLight), #868686 and #000000 bevel shadows. Win2K uses
#d4d0c8 for buttonface AND 3DLight, #808080 for buttonshadow and #404040 for
buttondkshadow. Glyph pixels (check marks, radio dots, arrows) stay #000000, as in Win2K.

usage: make_assets.py SRC_GTK3_DIR DEST_ASSETS_DIR
"""
import math
import os
import shutil
import sys

from PIL import Image

src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)

FACE = (0xd4, 0xd0, 0xc8, 255)
SHADOW = (0x80, 0x80, 0x80, 255)
DK = (0x40, 0x40, 0x40, 255)
BLACK = (0, 0, 0, 255)
C0 = (0xc0, 0xc0, 0xc0, 255)
DF = (0xdf, 0xdf, 0xdf, 255)
S86 = (0x86, 0x86, 0x86, 255)


def recolour(name, ring_test):
    im = Image.open(os.path.join(src, "assets", name)).convert("RGBA")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            p = px[x, y]
            if p in (C0, DF):
                px[x, y] = FACE
            elif p == S86:
                px[x, y] = SHADOW
            elif p == BLACK and ring_test(x, y):
                px[x, y] = DK
    im.save(os.path.join(dst, name))


def check_ring(x, y):
    # 13x13 box at (2,2): the inner top/left dark-shadow ring is column 3 / row 3.
    return x == 3 or y == 3


def radio_ring(x, y):
    # 12x12 circle centred on (7.5, 7.5); the dot has radius ~2, the ring is >= 3.5 out.
    return math.hypot(x - 7.5, y - 7.5) > 3.0


for state in ("checked", "unchecked", "mixed"):
    for suf in ("", "-insensitive"):
        recolour(f"checkbox-{state}{suf}.png", check_ring)
for state in ("selected", "unselected", "mixed"):
    for suf in ("", "-insensitive"):
        recolour(f"radio-{state}{suf}.png", radio_ring)
for n in ("notebook_top.png", "notebook_top_checked.png"):
    recolour(n, lambda x, y: True)
for i in range(16):
    shutil.copy(os.path.join(src, "assets", f"hglass_f{i}.png"), dst)

# Win2K caption-button glyphs (Marlett at 8pt, as drawn in a 16x14 caption button).
# 9x9 canvases, black on transparent; '-' variants are the greyed (disabled) glyphs with
# the white emboss Win2K uses for an unavailable caption button.
GLYPHS = {
    "caption-close": [
        ".........",
        "XX....XX.",
        ".XX..XX..",
        "..XXXX...",
        "...XX....",
        "..XXXX...",
        ".XX..XX..",
        "XX....XX.",
        ".........",
    ],
    "caption-minimize": [
        ".........",
        ".........",
        ".........",
        ".........",
        ".........",
        ".........",
        ".........",
        "XXXXXX...",
        "XXXXXX...",
    ],
    "caption-maximize": [
        "XXXXXXXXX",
        "XXXXXXXXX",
        "X.......X",
        "X.......X",
        "X.......X",
        "X.......X",
        "X.......X",
        "X.......X",
        "XXXXXXXXX",
    ],
    "caption-restore": [
        "..XXXXXX.",
        "..XXXXXX.",
        "..X....X.",
        "XXXXXX.X.",
        "XXXXXX.X.",
        "X....XXX.",
        "X....X...",
        "X....X...",
        "XXXXXX...",
    ],
}
for name, rows in GLYPHS.items():
    im = Image.new("RGBA", (9, 9), (0, 0, 0, 0))
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch == "X":
                im.putpixel((x, y), BLACK)
    im.save(os.path.join(dst, name + ".png"))
    # disabled: grey glyph with a white emboss 1px down-right
    dis = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch == "X":
                dis.putpixel((x + 1, y + 1), (255, 255, 255, 255))
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch == "X":
                dis.putpixel((x, y), SHADOW)
    dis.save(os.path.join(dst, name + "-disabled.png"))


# Complete 16x14 Win2K caption buttons (bevel + glyph baked in). Drawn as a centred
# background on the GTK4 window-control button, because GtkImage ignores
# -gtk-icon-source and the button is stretched to the headerbar height.
GLYPH_POS = {"caption-close": (4, 2), "caption-minimize": (4, 2), "caption-maximize": (3, 2),
             "caption-restore": (3, 2)}


def caption_button(name, pressed=False, disabled=False):
    W, H = 16, 14
    im = Image.new("RGBA", (W, H), FACE)
    px = im.load()
    WHITE = (255, 255, 255, 255)
    if pressed:  # EDGE_SUNKEN
        o_tl, i_tl, i_br, o_br = DK, SHADOW, FACE, WHITE
    else:        # EDGE_RAISED
        o_tl, i_tl, i_br, o_br = FACE, WHITE, SHADOW, DK
    for i in range(W):
        px[i, H - 1] = o_br
    for j in range(H):
        px[W - 1, j] = o_br
    for i in range(W - 1):
        px[i, 0] = o_tl
    for j in range(H - 1):
        px[0, j] = o_tl
    for i in range(1, W - 1):
        px[i, H - 2] = i_br
    for j in range(1, H - 1):
        px[W - 2, j] = i_br
    for i in range(1, W - 2):
        px[i, 1] = i_tl
    for j in range(1, H - 2):
        px[1, j] = i_tl
    ox, oy = GLYPH_POS[name]
    if pressed:
        ox, oy = ox + 1, oy + 1
    pts = [(x + ox, y + oy) for y, r in enumerate(GLYPHS[name]) for x, ch in enumerate(r) if ch == "X"]
    if disabled:
        for x, y in pts:
            px[x + 1, y + 1] = WHITE
    for x, y in pts:
        px[x, y] = SHADOW if disabled else BLACK
    return im


for name in GLYPHS:
    caption_button(name).save(os.path.join(dst, name + "-button.png"))
    caption_button(name, pressed=True).save(os.path.join(dst, name + "-button-pressed.png"))
    caption_button(name, disabled=True).save(os.path.join(dst, name + "-button-disabled.png"))

# Solid Win2K arrow glyphs (7x4 / 4x7 triangles) on 8x8 canvases, plus greyed variants.
DOWN = ["XXXXXXX", ".XXXXX.", "..XXX..", "...X..."]


def arrow_pixels(direction):
    pts = [(x, y) for y, r in enumerate(DOWN) for x, ch in enumerate(r) if ch == "X"]
    if direction == "down":
        return [(x, y + 2) for x, y in pts]
    if direction == "up":
        return [(x, 5 - y) for x, y in pts]
    if direction == "right":
        return [(y + 2, x) for x, y in pts]
    if direction == "left":
        return [(5 - y, x) for x, y in pts]


def stepper(direction, pressed=False, disabled=False):
    """16x16 Win2K scrollbar arrow button: EDGE_RAISED (outer TL 3DLight, inner TL white,
    inner BR shadow, outer BR dark shadow); pressed = flat 1px shadow frame, glyph +1px."""
    W = H = 16
    im = Image.new("RGBA", (W, H), FACE)
    px = im.load()
    WHITE = (255, 255, 255, 255)
    if pressed:
        for i in range(W):
            px[i, 0] = px[0, i] = px[i, H - 1] = px[W - 1, i] = SHADOW
    else:
        for i in range(W):
            px[i, H - 1] = DK; px[W - 1, i] = DK
        for i in range(1, W - 1):
            px[i, H - 2] = SHADOW; px[W - 2, i] = SHADOW
        for i in range(1, W - 2):
            px[i, 1] = WHITE; px[1, i] = WHITE
    shift = 1 if pressed else 0
    pts = [(x + 4 + shift, y + 4 + shift) for x, y in arrow_pixels(direction)]
    if disabled:
        for x, y in pts:
            px[x + 1, y + 1] = WHITE
    for x, y in pts:
        px[x, y] = SHADOW if disabled else BLACK
    return im


for d in ("up", "down", "left", "right"):
    im = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    for p in arrow_pixels(d):
        im.putpixel(p, BLACK)
    im.save(os.path.join(dst, f"arrow-{d}.png"))
    w = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    for p in arrow_pixels(d):
        w.putpixel(p, (255, 255, 255, 255))
    w.save(os.path.join(dst, f"arrow-{d}-selected.png"))
    dis = Image.new("RGBA", (9, 9), (0, 0, 0, 0))
    for x, y in arrow_pixels(d):
        dis.putpixel((x + 1, y + 1), (255, 255, 255, 255))
    for p in arrow_pixels(d):
        dis.putpixel(p, SHADOW)
    dis.save(os.path.join(dst, f"arrow-{d}-disabled.png"))
    stepper(d).save(os.path.join(dst, f"stepper-{d}.png"))
    stepper(d, pressed=True).save(os.path.join(dst, f"stepper-{d}-pressed.png"))
    stepper(d, disabled=True).save(os.path.join(dst, f"stepper-{d}-disabled.png"))

# tree expanders (Win2K +/- boxes) straight from PANELESS
for n in ("expander_plus.png", "expander_minus.png"):
    shutil.copy(os.path.join(src, "assets", n), dst)

print("assets written to", dst)

# HiDPI: the Pixelbook runs at 2x. Every asset gets an @2 twin that is an exact
# nearest-neighbour pixel double (a Win2K bevel at 2x is literally doubled pixels), and the
# CSS references both through -gtk-scaled(url(1x), url(2x)), so nothing is ever smoothed.
for f in sorted(os.listdir(dst)):
    if f.endswith(".png") and "@2" not in f:
        im = Image.open(os.path.join(dst, f))
        im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(os.path.join(dst, f[:-4] + "@2.png"))
print("2x assets written")
