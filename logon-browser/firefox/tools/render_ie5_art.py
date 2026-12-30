#!/usr/bin/env python3
"""Render Internet Explorer 5 (Windows 2000) chrome art for the PANELESS Firefox skin.

Output (1x and 2x, so the UI stays crisp at the Pixelbook's 2x scale):
  tb-<name>-hot-{1x,2x}.png / tb-<name>-cold-{1x,2x}.png   Standard Buttons, 20x20 (40x40)
      back forward stop refresh home search favorites history mail print
      "cold" = IE5's muted greyscale images, "hot" = colour (hover / pressed)
  go-{1x,2x}.png          green "Go" arrow, 16x16 (32x32)
  page-{1x,2x}.png        IE page icon, 16x16
  globe-{1x,2x}.png       Internet zone globe, 16x16
  links-{1x,2x}.png       Links-bar item icon (IE page), 16x16
  arrow-{1x,2x}.png       7x4 combo drop-down glyph
  winupd-{1x,2x}.png      Windows Update link icon, 16x16
  throbber-idle-{1x,2x}.png, throbber-busy-{1x,2x}.png (APNG)   brand box, 38x22 (76x44)

Authentic Win2K SP4 icons are used where they exist in icons/sources (IE page icon from
mshtml.dll, printer/search/favorites from shell32.dll, Outlook Express envelope from
msimn.exe, Windows Update flag+globe from shell32.dll 47); the rest (arrows, stop, refresh,
home, history, globe, Go) are drawn here as faithful recreations.

Usage: render_ie5_art.py <icons/sources/icons_win2k_sp4_en> <Windows_Logo_(1992-2001).svg> <outdir>
"""
import io
import math
import subprocess
import sys

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

SRC, FLAG_SVG, OUT = sys.argv[1:4]
SYS = f"{SRC}/WINNT/system32"
SS = 16                                  # supersampling factor for drawn icons


def ico(path, size):
    im = Image.open(path)
    sizes = im.info.get("sizes", set())
    if (size, size) in sizes:
        im.size = (size, size)
    else:
        im.size = max(sizes)
    return im.convert("RGBA").resize((size, size), Image.LANCZOS) if im.size != (size, size) else im.convert("RGBA")


def padded(img, box):
    out = Image.new("RGBA", (box, box), (0, 0, 0, 0))
    out.alpha_composite(img, ((box - img.width) // 2, (box - img.height) // 2))
    return out


def cold(img):
    """IE5 'cold' toolbar image: desaturated, slightly lighter (as in browseui.dll)."""
    rgb = img.convert("RGB")
    grey = ImageEnhance.Color(rgb).enhance(0.0)
    grey = ImageEnhance.Brightness(grey).enhance(1.05)
    out = Image.merge("RGBA", (*grey.split(), img.getchannel("A")))
    return out


class Pen:
    """Draw on a 20-unit grid, supersampled; downsample to any pixel size."""

    def __init__(self, units=20):
        self.u = units
        self.im = Image.new("RGBA", (units * SS, units * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def P(self, pts):
        return [(x * SS, y * SS) for x, y in pts]

    def poly(self, pts, fill, outline=None, w=1.0):
        self.d.polygon(self.P(pts), fill=fill)
        if outline:
            pp = self.P(pts)
            self.d.line(pp + [pp[0]], fill=outline, width=round(w * SS), joint="curve")

    def rect(self, x0, y0, x1, y1, fill, outline=None, w=1.0):
        self.d.rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], fill=fill,
                         outline=outline, width=round(w * SS) if outline else 0)

    def ellipse(self, x0, y0, x1, y1, fill, outline=None, w=1.0):
        self.d.ellipse([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=fill, outline=outline,
                       width=round(w * SS) if outline else 0)

    def line(self, pts, fill, w=1.0):
        self.d.line(self.P(pts), fill=fill, width=round(w * SS), joint="curve")

    def arc(self, box, a0, a1, fill, w=1.0):
        self.d.arc([v * SS for v in box], a0, a1, fill=fill, width=round(w * SS))

    def render(self, px):
        return self.im.resize((px, px), Image.LANCZOS)


GREEN, LGREEN, DGREEN = (0, 160, 0, 255), (120, 230, 120, 255), (0, 72, 0, 255)
K = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)


def arrow(left=True):
    p = Pen()
    pts = [(1, 10), (9, 2), (9, 6.5), (18.5, 6.5), (18.5, 13.5), (9, 13.5), (9, 18)]
    if not left:
        pts = [(20 - x, y) for x, y in pts]
    p.poly(pts, GREEN, DGREEN, 1.0)
    # highlight along the upper edges
    hl = [(2.6, 10), (9.6, 3.6), (9.6, 7.2), (18, 7.2)] if left else [(17.4, 10), (10.4, 3.6), (10.4, 7.2), (2, 7.2)]
    p.line(hl, LGREEN, 0.9)
    return p


def page(p, x0=3, y0=1, x1=15, y1=19):
    fold = 4
    p.poly([(x0, y0), (x1 - fold, y0), (x1, y0 + fold), (x1, y1), (x0, y1)], WHITE, (64, 64, 64, 255), 0.9)
    p.poly([(x1 - fold, y0), (x1 - fold, y0 + fold), (x1, y0 + fold)], (200, 200, 200, 255), (64, 64, 64, 255), 0.7)


def stop():
    p = Pen()
    page(p, 2, 1, 14, 18)
    p.ellipse(7, 7, 19, 19, (220, 0, 0, 255), (120, 0, 0, 255), 0.9)
    p.line([(10, 10), (16, 16)], WHITE, 1.8)
    p.line([(16, 10), (10, 16)], WHITE, 1.8)
    return p


def refresh():
    p = Pen()
    page(p, 2, 1, 14, 18)
    c = (0, 150, 0, 255)
    p.arc((7, 6, 19, 18), 200, 340, c, 1.8)
    p.arc((7, 6, 19, 18), 20, 160, c, 1.8)
    p.poly([(17.6, 7.4), (19.6, 11.4), (15.0, 10.8)], c)        # arrow heads
    p.poly([(8.4, 16.6), (6.4, 12.6), (11.0, 13.2)], c)
    return p


def home():
    p = Pen()
    p.rect(4, 9, 16, 18.5, (255, 255, 230, 255), (64, 64, 64, 255), 0.9)       # walls
    p.poly([(1, 10), (10, 2), (19, 10), (17, 10), (10, 4.4), (3, 10)], (200, 0, 0, 255), (96, 0, 0, 255), 0.8)
    p.poly([(3, 10), (10, 4.4), (17, 10)], (230, 60, 40, 255))                  # roof
    p.rect(13.5, 3, 15.5, 7, (150, 40, 20, 255), (64, 0, 0, 255), 0.6)            # chimney
    p.rect(8, 12.5, 12, 18.5, (140, 80, 20, 255), (64, 32, 0, 255), 0.7)          # door
    p.rect(13, 11, 15, 13, (120, 180, 255, 255), (64, 64, 64, 255), 0.5)          # window
    return p


def globe(p, x0, y0, x1, y1, w=0.8):
    p.ellipse(x0, y0, x1, y1, (40, 110, 230, 255), (0, 40, 120, 255), w)
    cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
    land = (40, 170, 40, 255)
    p.poly([(cx - r * .6, cy - r * .5), (cx - r * .1, cy - r * .8), (cx + r * .1, cy - r * .3),
            (cx - r * .2, cy + r * .1), (cx - r * .5, cy + r * .2)], land)
    p.poly([(cx + r * .2, cy + r * .05), (cx + r * .75, cy - r * .2), (cx + r * .7, cy + r * .5),
            (cx + r * .3, cy + r * .75)], land)
    p.arc((x0 + r * .5, y0, x1 - r * .5, y1), 0, 360, (200, 230, 255, 140), 0.4)
    p.line([(x0 + .5, cy), (x1 - .5, cy)], (200, 230, 255, 140), 0.4)


def history():
    p = Pen()
    p.ellipse(2, 2, 18, 18, (255, 255, 240, 255), (64, 64, 64, 255), 1.0)
    for i in range(12):
        a = i * math.pi / 6
        p.line([(10 + 6.4 * math.cos(a), 10 + 6.4 * math.sin(a)), (10 + 7.2 * math.cos(a), 10 + 7.2 * math.sin(a))], K, 0.6)
    p.line([(10, 10), (10, 5)], K, 1.1)
    p.line([(10, 10), (13.5, 11.5)], K, 1.1)
    c = (0, 150, 0, 255)
    p.arc((0, 0, 20, 20), 120, 230, c, 1.6)
    p.poly([(0.3, 6.0), (3.4, 4.4), (1.2, 9.0)], c)
    return p


def go():
    p = Pen(16)
    pts = [(1.5, 5.5), (8, 5.5), (8, 2), (14.5, 8), (8, 14), (8, 10.5), (1.5, 10.5)]
    p.poly(pts, (0, 176, 0, 255), (0, 64, 0, 255), 0.9)
    p.line([(2.2, 6.3), (8.8, 6.3), (8.8, 3.6)], (150, 240, 150, 255), 0.7)
    return p


def globe16():
    p = Pen(16)
    globe(p, 1, 1, 15, 15, 0.7)
    return p


def flag_frames(w, h, n):
    """IE5 brand box: Windows flag on white; busy = the flag waves."""
    k = 4
    svg = open(FLAG_SVG, encoding="utf-8").read()
    for a, b in {"#f3632e": "#f03208", "#66c557": "#008114", "#3d87cf": "#009cff", "#fac705": "#ffce00"}.items():
        svg = svg.replace(a, b)
    fh = round(h * 0.78) * k
    png = subprocess.run(["rsvg-convert", "-h", str(fh), "--keep-aspect-ratio"], input=svg.encode(),
                         check=True, capture_output=True).stdout
    flag = Image.open(io.BytesIO(png)).convert("RGBA")
    frames = []
    for i in range(n):
        im = Image.new("RGBA", (w * k, h * k), (255, 255, 255, 255))
        wav = Image.new("RGBA", (flag.width, flag.height + 8 * k), (0, 0, 0, 0))
        for x in range(flag.width):
            amp = 0 if n == 1 else 1.6 * k * (x / flag.width) * math.sin(2 * math.pi * (x / flag.width * 1.2 - i / n))
            col = flag.crop((x, 0, x + 1, flag.height))
            wav.paste(col, (x, round(4 * k + amp)))
        im.alpha_composite(wav, ((im.width - wav.width) // 2, (im.height - wav.height) // 2))
        frames.append(im.resize((w, h), Image.LANCZOS).convert("RGB"))
    return frames


def save2(name, f1, f2):
    f1.save(f"{OUT}/{name}-1x.png")
    f2.save(f"{OUT}/{name}-2x.png")


if __name__ == "__main__":
    drawn = {"back": arrow(True), "forward": arrow(False), "stop": stop(), "refresh": refresh(),
             "home": home(), "history": history()}
    authentic = {
        "search": f"{SYS}/shell32.dll_14_23.ico",
        "favorites": f"{SYS}/shell32.dll_14_173.ico",
        "mail": f"{SRC}/Program Files/Outlook Express/msimn.exe_14_2.ico",
        "print": f"{SYS}/shell32.dll_14_17.ico",
    }
    for name, pen in drawn.items():
        for k in (1, 2):
            hot = pen.render(20 * k)
            hot.save(f"{OUT}/tb-{name}-hot-{k}x.png")
            cold(hot).save(f"{OUT}/tb-{name}-cold-{k}x.png")
    for name, path in authentic.items():
        for k in (1, 2):
            hot = padded(ico(path, 16 * k), 20 * k)
            hot.save(f"{OUT}/tb-{name}-hot-{k}x.png")
            cold(hot).save(f"{OUT}/tb-{name}-cold-{k}x.png")
    g = go()
    save2("go", g.render(16), g.render(32))
    gl = globe16()
    save2("globe", gl.render(16), gl.render(32))
    save2("page", ico(f"{SYS}/mshtml.dll_14_2661.ico", 16), ico(f"{SYS}/mshtml.dll_14_2661.ico", 32))
    save2("links", ico(f"{SYS}/mshtml.dll_14_2661.ico", 16), ico(f"{SYS}/mshtml.dll_14_2661.ico", 32))
    save2("winupd", ico(f"{SYS}/shell32.dll_14_47.ico", 16), ico(f"{SYS}/shell32.dll_14_47.ico", 32))
    arrow7 = Image.new("RGBA", (7, 4), (0, 0, 0, 0))            # combo drop-down glyph
    for y, row in enumerate(["#######", ".#####.", "..###..", "...#..."]):
        for x, ch in enumerate(row):
            if ch == "#":
                arrow7.putpixel((x, y), (0, 0, 0, 255))
    save2("arrow", arrow7, arrow7.resize((14, 8), Image.NEAREST))
    for k in (1, 2):
        idle = flag_frames(38 * k, 22 * k, 1)[0]
        idle.save(f"{OUT}/throbber-idle-{k}x.png")
        fr = flag_frames(38 * k, 22 * k, 12)
        fr[0].save(f"{OUT}/throbber-busy-{k}x.png", save_all=True, append_images=fr[1:], duration=70, loop=0)
    # contact sheet for review
    names = ["back", "forward", "stop", "refresh", "home", "search", "favorites", "history", "mail", "print"]
    sheet = Image.new("RGBA", (len(names) * 44, 88), (212, 208, 200, 255))
    for i, n in enumerate(names):
        sheet.alpha_composite(Image.open(f"{OUT}/tb-{n}-hot-2x.png"), (i * 44 + 2, 2))
        sheet.alpha_composite(Image.open(f"{OUT}/tb-{n}-cold-2x.png"), (i * 44 + 2, 46))
    if len(sys.argv) > 4:
        sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(sys.argv[4])
    print("ok")
