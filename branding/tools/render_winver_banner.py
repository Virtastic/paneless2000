#!/usr/bin/env python3
"""Render the Windows 2000 "About Windows" (ShellAbout) banner natively at 1x and 2x.

Measured from the real dialog (refs/gbg_interface_dialogs_aboutgui_win2000pro.png,
guidebookgallery.org): client width 413, white banner 72 px high, then a 5 px blue
band. Banner art = the boxed Windows 2000 logo (flag on a white square, blue frame
behind/right, orange frame front/left with yellow glow) at x 55-134, the
"Microsoft Windows 2000" wordmark at (126,23)-(355,59) and the Microsoft logo at
(347,8)-(399,16). Vector parts (flag, wordmark, Microsoft logo) are read-only reuse
of ../plymouth/render_hires.py's SVG loader + sources; the boxes are drawn here.
The band colours are sampled from the reference row by row, then interpolated.
Usage: render_winver_banner.py <outdir>  -> winver-banner.png (413x77), winver-banner@2x.png
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
REFIMG = os.path.join(HERE, "..", "refs", "gbg_interface_dialogs_aboutgui_win2000pro.png")
out = sys.argv[1]
sys.argv = ["render_hires.py", f"{ROOT}/assets/reference", f"{ROOT}/assets/fonts/LibreFranklin.ttf",
            "/usr/share/wine/fonts/tahoma.ttf", "/usr/share/wine/fonts/tahomabd.ttf", out]
sys.path.insert(0, f"{ROOT}/plymouth")
import render_hires as rh  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

W, BH, SH = 413, 72, 5


def band_colours():
    ref = Image.open(REFIMG).convert("RGB")
    return [ref.getpixel((3 + x, 96)) for x in range(W)]


def grad_rect(d, k, box, c0, c1, vertical=True):
    x0, y0, x1, y1 = [round(v * k) for v in box]
    n = (y1 - y0) if vertical else (x1 - x0)
    for i in range(max(1, n)):
        c = rh.lerp(c0, c1, i / max(1, n - 1))
        if vertical:
            d.line([(x0, y0 + i), (x1 - 1, y0 + i)], fill=c)
        else:
            d.line([(x0 + i, y0), (x0 + i, y1 - 1)], fill=c)


def glow(im, k, box, colour, blur):
    x0, y0, x1, y1 = [round(v * k) for v in box]
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).ellipse([x0, y0, x1, y1], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(blur * k))
    im.paste(Image.new("RGB", im.size, colour), (0, 0), m)


def banner(k):
    SS = 4
    kk = k * SS
    im = Image.new("RGB", (W * kk, BH * kk), (255, 255, 255))
    d = ImageDraw.Draw(im)
    R = lambda x0, y0, x1, y1, c: d.rectangle([round(x0 * kk), round(y0 * kk), round(x1 * kk) - 1, round(y1 * kk) - 1], fill=c)
    # light-blue haze right of the blue frame, fading into the wordmark
    grad_rect(d, kk, (119, 12, 134, 37), (176, 210, 240), (255, 255, 255), vertical=False)
    # rear blue square (lower right)
    grad_rect(d, kk, (97, 37, 126, 67), (52, 104, 190), (30, 70, 160))
    R(124, 37, 126, 67, (24, 30, 96))
    # blue frame: top bar, right bar, navy shadow edges
    grad_rect(d, kk, (70, 8, 119, 16), (150, 190, 235), (52, 104, 190))
    R(70, 8, 118, 9, (30, 36, 100))
    R(111, 12, 117, 62, (44, 98, 180))
    R(117, 10, 119, 62, (30, 32, 92))
    R(70, 9, 72, 55, (150, 196, 240))
    # white square
    R(72, 16, 111, 55, (255, 255, 255))
    # orange frame (front, open at top/right) with yellow glows
    glow(im, kk, (54, 18, 70, 36), (255, 214, 70), 3)
    glow(im, kk, (80, 58, 100, 70), (255, 214, 70), 2.5)
    R(64, 17, 70, 34, (222, 104, 18))
    R(55, 33, 70, 67, (214, 90, 10))
    R(70, 55, 111, 62, (226, 106, 20))
    R(70, 62, 86, 67, (210, 72, 10))
    R(111, 55, 113, 62, (226, 106, 20))
    # flag with its trail, inside the white square
    flag = rh.svg(f"{rh.REF}/Windows_Logo_(1992-2001).svg", round(35 * kk), round(30 * kk), rh.FLAG_COLOURS)
    im.paste(rh.fit(flag, 35 * kk, 30 * kk), (round(75 * kk), round(21 * kk)), rh.fit(flag, 35 * kk, 30 * kk))
    im = im.resize((W * k, BH * k), Image.LANCZOS).convert("RGBA")
    wm = rh.svg(f"{rh.REF}/Microsoft_Windows_2000_wordmark.svg", round(230 * k * 2), round(37 * k * 2))
    rh.place(im, wm, (126 * k, 23 * k, 356 * k - 1, 60 * k - 1))
    rh.place(im, rh.ms_logo(53 * k, 9 * k), (347 * k, 8 * k, 400 * k - 1, 17 * k - 1))
    # 5 px band measured from the reference
    cols = band_colours()
    full = Image.new("RGB", (W * k, (BH + SH) * k), (255, 255, 255))
    full.paste(im.convert("RGB"), (0, 0))
    bd = ImageDraw.Draw(full)
    for x in range(W * k):
        t = x / k
        i = min(W - 2, int(t))
        c = rh.lerp(cols[i], cols[i + 1], t - i)
        bd.line([(x, BH * k), (x, (BH + SH) * k - 1)], fill=c)
    return full


for k, name in ((1, "winver-banner.png"), (2, "winver-banner@2x.png")):
    img = banner(k)
    img.save(os.path.join(out, name), optimize=True)
    print(name, img.size)
