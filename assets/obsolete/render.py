#!/usr/bin/env python3
"""Render the MENT2K Plymouth artwork (Windows 2000-style boot + shutdown screens).

Layout follows the Win2K startup splash: a 640x480 white card with the product
wordmark, a blue gradient band, a segmented progress bar labelled "Starting Up...",
and a footer line. Shutdown/restart use the Win2K "is shutting down" dialog: the
same banner on top of a grey 3D dialog, centred on the desktop teal.

The logo and wording are original (no Microsoft marks). Edit TEXT below, or
replace the PNGs, to change them. Every asset is rendered at 1x/2x/3x with
nearest-neighbour scaling so it stays pixel-crisp on HiDPI screens (the
Pixelbook's 2400x1600 panel uses 3x).

Usage: render.py <font-regular.ttf> <font-bold.ttf> <outdir>
"""
import sys
from PIL import Image, ImageDraw, ImageFont

TEXT = {
    "product": "Xubuntu",
    "version": "2000",
    "edition": "Professional",
    "tagline": "Built on Linux Technology",
    "starting": "Starting Up ...",
    "footer": "Free software. MENT2K theme by the Chicago95/MENT2K contributors (GPL-3.0).",
    "shutdown": "Xubuntu is shutting down...",
    "reboot": "Xubuntu is restarting...",
}

NAVY = (10, 36, 106)       # Win2K active title / selection
BLUE = (58, 110, 165)      # Win2K desktop
LIGHT = (166, 202, 240)    # Win2K gradient end
FACE = (212, 208, 200)     # Win2K 3D face
WHITE, BLACK, GREY = (255, 255, 255), (0, 0, 0), (128, 128, 128)
DARKGREY = (64, 64, 64)

reg_path, bold_path, out = sys.argv[1:4]


def font(path, px):
    return ImageFont.truetype(path, px)


def hgrad(d, box, c1, c2):
    x0, y0, x1, y1 = box
    w = max(1, x1 - x0 - 1)
    for x in range(x0, x1):
        t = (x - x0) / w
        d.line([(x, y0), (x, y1 - 1)], fill=tuple(int(a + (b - a) * t) for a, b in zip(c1, c2)))


def logo(d, x, y, size):
    """Original mark: a tilted 2x2 'window' in shades of blue."""
    s = size // 2 - 2
    shades = [NAVY, BLUE, (90, 140, 200), LIGHT]
    for i, c in enumerate(shades):
        cx, cy = x + (i % 2) * (s + 4), y + (i // 2) * (s + 4)
        skew = 3
        d.polygon([(cx + skew, cy), (cx + s + skew, cy + 2), (cx + s, cy + s + 2), (cx, cy + s)], fill=c)


def banner(w, h):
    """White area with logo + wordmark and the blue gradient band (shared by all screens)."""
    img = Image.new("RGB", (w, h), WHITE)
    d = ImageDraw.Draw(img)
    logo(d, 70, 38, 64)
    d.text((150, 34), TEXT["product"], font=font(bold_path, 34), fill=BLACK)
    pw = d.textlength(TEXT["product"], font=font(bold_path, 34))
    d.text((150 + pw + 10, 34), TEXT["version"], font=font(bold_path, 34), fill=NAVY)
    d.text((152, 76), TEXT["edition"], font=font(reg_path, 20), fill=BLACK)
    d.text((152, 102), TEXT["tagline"], font=font(reg_path, 12), fill=DARKGREY)
    hgrad(d, (0, h - 14, w, h - 4), NAVY, LIGHT)
    hgrad(d, (0, h - 4, w, h), LIGHT, NAVY)
    return img


def bevel(d, box, raised=True):
    x0, y0, x1, y1 = box
    tl, br = (WHITE, GREY) if raised else (GREY, WHITE)
    d.line([(x0, y1), (x0, y0), (x1, y0)], fill=tl)
    d.line([(x0, y1), (x1, y1), (x1, y0)], fill=br)


def boot():
    img = Image.new("RGB", (640, 480), WHITE)
    img.paste(banner(640, 150), (0, 60))
    d = ImageDraw.Draw(img)
    d.text((170, 300), TEXT["starting"], font=font(reg_path, 12), fill=BLACK)
    # progress trough (blocks are drawn by the script on top of this)
    d.rectangle([170, 318, 470, 334], fill=WHITE)
    bevel(d, (169, 317, 471, 335), raised=False)
    d.text((20, 452), TEXT["footer"], font=font(reg_path, 10), fill=GREY)
    return img


def block():
    img = Image.new("RGB", (8, 13), NAVY)
    return img


def dialog(msg):
    w, h = 400, 236
    img = Image.new("RGB", (w, h), FACE)
    d = ImageDraw.Draw(img)
    # same banner as the boot card, cropped to the dialog width
    b = banner(640, 150).crop((40, 0, 40 + w - 4, 150))
    img.paste(b, (2, 2))
    d.text((40, 176), msg, font=font(reg_path, 12), fill=BLACK)
    bevel(d, (0, 0, w - 1, h - 1), raised=True)
    d.line([(1, h - 2), (w - 2, h - 2), (w - 2, 1)], fill=GREY)
    d.line([(0, h - 1), (w - 1, h - 1), (w - 1, 0)], fill=DARKGREY)
    return img


def pwbox():
    w, h = 300, 60
    img = Image.new("RGB", (w, h), FACE)
    d = ImageDraw.Draw(img)
    d.text((10, 8), "Enter the disk password:", font=font(reg_path, 12), fill=BLACK)
    d.rectangle([10, 30, w - 11, 50], fill=WHITE)
    bevel(d, (9, 29, w - 10, 51), raised=False)
    bevel(d, (0, 0, w - 1, h - 1), raised=True)
    return img


def bullet():
    img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([1, 1, 6, 6], fill=BLACK)
    return img


assets = {
    "boot": boot(),
    "block": block(),
    "shutdown": dialog(TEXT["shutdown"]),
    "reboot": dialog(TEXT["reboot"]),
    "pwbox": pwbox(),
    "bullet": bullet(),
}
for name, im in assets.items():
    for s in (1, 2, 3):
        im.resize((im.width * s, im.height * s), Image.NEAREST).save(f"{out}/{name}_{s}x.png", optimize=True)
print("rendered", len(assets) * 3, "images into", out)
