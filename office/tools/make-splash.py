#!/usr/bin/env python3
"""Redrawn Office 2000-style per-application splash screens (1x 400x250 + native 2x 800x500).
Usage: make-splash.py <rootfs>. Fonts: Liberation Sans (Arial metrics)."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
R = sys.argv[1]
FD = "/usr/share/fonts/liberation/"
APPS = {"word": "Word", "excel": "Excel", "powerpoint": "PowerPoint"}
ACC = {"word": (0, 0, 160), "excel": (0, 112, 0), "powerpoint": (208, 64, 0)}

def logo(dr, x, y, s):
    """Office 2000 jigsaw logo, redrawn: four pieces (orange, blue, yellow, green) with tabs,
    black outlines, inside a black-framed square."""
    o = max(2, s // 22)              # outline width
    h = s // 2
    r = s // 9                       # tab radius
    OR, BL, YE, GR = (255, 96, 16), (32, 96, 224), (255, 208, 0), (64, 176, 48)
    dr.rectangle([x, y, x + s, y + s], fill=(0, 0, 0))
    q = [(x + o, y + o, x + h - o // 2, y + h - o // 2, OR), (x + h + o // 2, y + o, x + s - o, y + h - o // 2, BL),
         (x + o, y + h + o // 2, x + h - o // 2, y + s - o, YE), (x + h + o // 2, y + h + o // 2, x + s - o, y + s - o, GR)]
    for x0, y0, x1, y1, c in q:
        dr.rectangle([x0, y0, x1, y1], fill=c)
    # tabs: orange into blue (right), blue into green (down), green into yellow (left), yellow into orange (up)
    tabs = [(x + h, y + h // 2, OR), (x + h + h // 2, y + h, BL), (x + h, y + h + h // 2, GR), (x + h // 2, y + h, YE)]
    for cx, cy, c in tabs:
        dr.ellipse([cx - r - o, cy - r - o, cx + r + o, cy + r + o], fill=(0, 0, 0))
    for cx, cy, c in tabs:
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c)

def render(app, sc):
    W, H = 400 * sc, 250 * sc
    im = Image.new("RGB", (W, H), (255, 255, 255))
    dr = ImageDraw.Draw(im)
    f = lambda n, b=False: ImageFont.truetype(FD + ("LiberationSans-Bold.ttf" if b else "LiberationSans-Regular.ttf"), n * sc)
    dr.rectangle([0, 0, W - 1, H - 1], outline=(0, 0, 0))
    logo(dr, 22 * sc, 30 * sc, 64 * sc)
    dr.text((100 * sc, 30 * sc), "Microsoft", font=f(16), fill=(0, 0, 0))
    dr.text((243 * sc, 30 * sc), "®", font=f(9), fill=(0, 0, 0)) if False else None
    name = APPS[app]
    big = f(40 if len(name) < 8 else 30, True)
    dr.text((98 * sc, 48 * sc), name, font=big, fill=(0, 0, 0))
    tw = dr.textlength(name, font=big)
    dr.text((98 * sc + tw + 6 * sc, 48 * sc + (9 if len(name) < 8 else 5) * sc), "2000", font=f(30 if len(name) < 8 else 24), fill=(0, 0, 0))
    dr.rectangle([22 * sc, 112 * sc, W - 22 * sc, 112 * sc + sc - 1], fill=(0, 0, 0))
    small = f(9)
    y = 124 * sc
    for line in ("This product is licensed to:", "", "", "", ""  # name and computer: drawn live by office-splash
                 ,
                 "Copyright \u00a9 1983-1999 Microsoft Corporation.", "All rights reserved."):
        dr.text((22 * sc, y), line, font=small, fill=(0, 0, 0)); y += 13 * sc
    return im

d = f"{R}/usr/share/paneless/office"; os.makedirs(d, exist_ok=True)
for app in APPS:
    render(app, 1).save(f"{d}/splash-{app}.png", optimize=True)
    render(app, 2).save(f"{d}/splash-{app}@2.png", optimize=True)
print("ok")
