#!/usr/bin/env python3
"""PANELESS-Office combo-box drop-down button: 13x17 Win2K raised button with a 5x3 black arrow
(pressed: 1 px shadow frame, arrow 1 px down-right), plus exact pixel-doubled @2 versions.
Writes rootfs/usr/share/themes/PANELESS-Office/gtk-3.0/assets/office-combo-button{,-pressed}{,@2}.png"""
import os
from PIL import Image
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rootfs/usr/share/themes/PANELESS-Office/gtk-3.0/assets")
FACE, LIGHT, HILITE, SHADOW, DKSHADOW, BLACK = (212, 208, 200), (212, 208, 200), (255, 255, 255), (128, 128, 128), (64, 64, 64), (0, 0, 0)
W, H = 13, 17

def button(pressed):
    im = Image.new("RGB", (W, H), FACE); p = im.load()
    if pressed:
        for x in range(W): p[x, 0] = p[x, H - 1] = SHADOW
        for y in range(H): p[0, y] = p[W - 1, y] = SHADOW
    else:
        for x in range(W): p[x, 0] = LIGHT              # outer: light top/left,
        for y in range(H): p[0, y] = LIGHT
        for x in range(W): p[x, H - 1] = DKSHADOW       # dark shadow bottom/right (owns corners)
        for y in range(H): p[W - 1, y] = DKSHADOW
        for x in range(1, W - 1): p[x, 1] = HILITE      # inner: white top/left, grey bottom/right
        for y in range(1, H - 1): p[1, y] = HILITE
        for x in range(1, W - 1): p[x, H - 2] = SHADOW
        for y in range(1, H - 1): p[W - 2, y] = SHADOW
    d = 1 if pressed else 0
    x0, y0 = (W - 5) // 2 + d, (H - 3) // 2 + d
    for row, (a, b) in enumerate(((0, 5), (1, 4), (2, 3))):
        for x in range(a, b): p[x0 + x, y0 + row] = BLACK
    return im

os.makedirs(OUT, exist_ok=True)
for name, pressed in (("office-combo-button", False), ("office-combo-button-pressed", True)):
    im = button(pressed)
    im.save(os.path.join(OUT, name + ".png"))
    im.resize((W * 2, H * 2), Image.NEAREST).save(os.path.join(OUT, name + "@2.png"))
    print(name, "\n" + "\n".join("".join({FACE: ".", HILITE: "W", SHADOW: "g", DKSHADOW: "d", BLACK: "#"}[im.getpixel((x, y))] for x in range(W)) for y in range(H)))
