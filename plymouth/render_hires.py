#!/usr/bin/env python3
"""Render the Windows 2000 startup splash and "Please wait..." shutdown dialog at the
display's NATIVE resolution (no pixel upscaling), for Plymouth.

Geometry and colours are measured from lossless 640x480 / 800x600 captures of
Windows 2000 Professional (see assets/reference/). Every element is placed at its
measured native position x scale, and drawn from vector sources:
  - flag:      Windows_Logo_(1992-2001).svg
  - wordmark:  Microsoft_Windows_2000_wordmark.svg
  - Microsoft: Microsoft_logo_(1987).svg
  - frame:     drawn here (orange open square + shadow, yellow/green/blue blocks, sheen)
  - text:      Libre Franklin (Professional / Built on NT Technology), Tahoma (UI text)
Layout rule: vertical scale s = H/480 (H/600 for the dialog screen); full-width parts
(band, panel) span the whole screen so 16:10 / 3:2 / 16:9 panels have no black bars.

Usage: render_hires.py <assets/reference dir> <LibreFranklin.ttf> <tahoma.ttf> <tahomabd.ttf> <outdir>
Writes: boot-WxH.png, block-WxH.png, band-WxH.png, shutdown-WxH.png, stripe-WxH-N.png
"""
import io, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REF, FRANKLIN, TAHOMA, TAHOMA_B, OUT = sys.argv[1:6]
# 3:2: 2400x1600 is the Pixelbook's panel, 1800x1200 its firmware's mode until the graphics driver is there
RESOLUTIONS = [(2400, 1600), (1800, 1200), (1200, 800), (1920, 1280), (2160, 1440), (1920, 1080), (1920, 1200), (2560, 1600), (2560, 1440), (1680, 1050),
               (1600, 900), (1440, 900), (1366, 768), (1280, 1024), (1280, 800), (1280, 720),
               (1024, 768), (800, 600), (640, 480)]
STRIPE_FRAMES = 16

BG = (255, 255, 255)       # real Win2K splash is 16-colour VGA: pure white
PANEL = (195, 195, 195)
BAND_L, BAND_D = (0, 113, 223), (0, 40, 158)   # band = dither of these two (gbg-splash.png)
SEG = (0, 40, 158)
DESKTOP = (58, 110, 165)
FACE = (212, 208, 200)


# Win2K boot-screen flag palette (the Commons SVG uses the softer Win98 print colours)
FLAG_COLOURS = {"#f3632e": "#f03208", "#66c557": "#008114", "#3d87cf": "#009cff", "#fac705": "#ffce00"}


def svg(path, w, h, recolor=None):
    data = open(path, encoding="utf-8").read()
    for a, b in (recolor or {}).items():
        data = data.replace(a, b)
    png = subprocess.run(["rsvg-convert", "-w", str(max(1, w)), "-h", str(max(1, h)), "--keep-aspect-ratio"],
                         input=data.encode(), check=True, capture_output=True).stdout
    return Image.open(io.BytesIO(png)).convert("RGBA")


def fit(img, w, h):
    return img.resize((max(1, round(w)), max(1, round(h))), Image.LANCZOS)


def text_img(fontpath, txt, px, fill=(0, 0, 0), variation=None):
    f = ImageFont.truetype(fontpath, max(4, int(px)))
    if variation:
        try:
            f.set_variation_by_axes([variation])
        except Exception:
            pass
    l, t, r, b = f.getbbox(txt)
    im = Image.new("RGBA", (r - l + 4, b - t + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - l, 2 - t), txt, font=f, fill=fill)
    return im.crop(im.getbbox())


def place(canvas, img, box):
    """Fit img exactly into box=(x0,y0,x1,y1) (inclusive native bbox already scaled)."""
    x0, y0, x1, y1 = box
    im = fit(img, x1 - x0 + 1, y1 - y0 + 1)
    canvas.alpha_composite(im, (round(x0), round(y0)))


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


# ---------------------------------------------------------------- the logo frame
def frame_logo(scale, blocks=True):
    """Flag + orange frame group; native box (265,43)-(476,239) => 212x197."""
    SS = 4  # supersample
    k = scale * SS
    W, H = round(212 * k), round(197 * k)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    R = lambda x0, y0, x1, y1: [round(x0 * k), round(y0 * k), round(x1 * k) - 1, round(y1 * k) - 1]
    if not blocks:
        bx0 = by0 = bx1 = by1 = 0
    # blue block (right + bottom), vertical gradient light -> navy
    bx0, by0, bx1, by1 = R(187, 49, 212, 197)
    for y in (range(by0, by1 + 1) if blocks else ()):
        t = (y - by0) / max(1, by1 - by0)
        c = lerp((0, 156, 255), (0, 113, 216), min(1, t * 2)) if t < .5 else lerp((0, 113, 216), (0, 37, 160), (t - .5) * 2)
        d.line([(bx0, y), (bx1, y)], fill=c + (255,))
    if blocks:
        d.rectangle(R(57, 186, 212, 197), fill=(0, 37, 160, 255))
        # fade the top of the blue block into the background
        fade = Image.new("L", (bx1 - bx0 + 1, round(30 * k)))
        for y in range(fade.height):
            ImageDraw.Draw(fade).line([(0, y), (fade.width, y)], fill=round(255 * (1 - y / fade.height)))
        im.paste(Image.new("RGBA", fade.size, BG + (255,)), (bx0, by0), fade)
        d.rectangle(R(1, 139, 50, 187), fill=(255, 206, 0, 255))        # yellow
        d.rectangle(R(44, 173, 146, 187), fill=(0, 123, 0, 255))        # green
    # orange frame: darker shadow on right/bottom, then main frame (open at top-left)
    sh = (214, 57, 8, 255)
    d.rectangle(R(171, 6, 185, 177), fill=sh)
    d.rectangle(R(11, 163, 185, 177), fill=sh)
    org = (222, 94, 4, 255)
    d.rectangle(R(166, 1, 181, 173), fill=org)       # right bar
    d.rectangle(R(7, 159, 181, 173), fill=org)       # bottom bar
    d.rectangle(R(110, 1, 181, 14), fill=org)        # top bar (partial)
    d.rectangle(R(7, 92, 21, 173), fill=org)         # left bar (partial)
    # dithered "glow" ends of the open bars -> smooth white fades
    def hfade(x0, y0, x1, y1):
        x0, y0, x1, y1 = R(x0, y0, x1, y1)
        m = Image.new("L", (x1 - x0 + 1, y1 - y0 + 1))
        md = ImageDraw.Draw(m)
        for x in range(m.width):
            md.line([(x, 0), (x, m.height)], fill=round(255 * (1 - x / m.width)))
        im.paste(Image.new("RGBA", m.size, (255, 247, 231, 255)), (x0, y0), m)
    def vfade(x0, y0, x1, y1):
        x0, y0, x1, y1 = R(x0, y0, x1, y1)
        m = Image.new("L", (x1 - x0 + 1, y1 - y0 + 1))
        md = ImageDraw.Draw(m)
        for y in range(m.height):
            md.line([(0, y), (m.width, y)], fill=round(255 * (1 - y / m.height)))
        im.paste(Image.new("RGBA", m.size, (255, 247, 231, 255)), (x0, y0), m)
    hfade(110, 1, 128, 14)
    vfade(7, 92, 21, 112)
    # sheen highlights on the right bar
    for (y0, y1) in ((24, 52), (88, 120)):
        x0b, y0b, x1b, y1b = R(166, y0, 181, y1)
        m = Image.new("L", (x1b - x0b + 1, y1b - y0b + 1), 0)
        ImageDraw.Draw(m).ellipse([m.width // 4, 0, m.width * 3 // 4, m.height], fill=110)
        m = m.filter(ImageFilter.GaussianBlur(m.width / 2.5))
        im.paste(Image.new("RGBA", m.size, (255, 247, 231, 255)), (x0b, y0b), m)
    # flag (with trail) inside the frame: native (308,71)-(441,186)
    flag = svg(f"{REF}/Windows_Logo_(1992-2001).svg", round(133 * k), round(115 * k), FLAG_COLOURS)
    im.alpha_composite(fit(flag, 133 * k, 115 * k), (round(43 * k), round(28 * k)))
    return im.resize((round(212 * scale), round(197 * scale)), Image.LANCZOS)


def wordmark_group(scale, with_built=True):
    """'Microsoft Windows 2000' + 'Professional' (+ 'Built on NT Technology'), native (118,236)-(509,357)."""
    W, H = round(392 * scale), round(122 * scale)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ox, oy = 118, 236
    S = lambda x0, y0, x1, y1: ((x0 - ox) * scale, (y0 - oy) * scale, (x1 - ox) * scale, (y1 - oy) * scale)
    wm = svg(f"{REF}/Microsoft_Windows_2000_wordmark.svg", round(392 * scale * 2), round(67 * scale * 2))
    place(im, wm, S(118, 236, 509, 302))
    place(im, text_img(FRANKLIN, "Professional", 120, variation=900), S(260, 305, 506, 338))
    if with_built:
        place(im, text_img(FRANKLIN, "Built on NT Technology", 80, variation=600), S(341, 345, 505, 357))
    return im


def ms_logo(w, h):
    return svg(f"{REF}/Microsoft_logo_(1987).svg", round(w * 2), round(h * 2))


# ---------------------------------------------------------------- boot splash
def boot(W, H):
    s = H / 480.0
    sx = W / 640.0
    ox = (W - 640 * s) / 2
    im = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(im)
    Y = lambda y: round(y * s)
    # band (rows 416-425) and grey panel (426+), copied from the real 16-colour capture:
    # each native pixel of the band row is stretched across the full width like the VGA original
    ref = Image.open(f"{REF}/gbg-splash.png").convert("RGB")
    row = [ref.getpixel((x, 416)) for x in range(640)]
    for x in range(W):
        c = row[min(639, int(x / sx))]
        d.line([(x, Y(416)), (x, Y(426) - 1)], fill=BAND_D if c == BAND_D else BAND_L)
    d.rectangle([0, Y(426), W, H], fill=PANEL)
    X = lambda x: ox + x * s
    B = lambda x0, y0, x1, y1: (X(x0), y0 * s, X(x1), y1 * s)
    # logo group, wordmark group
    im.alpha_composite(frame_logo(s), (round(X(265)), Y(43)))
    im.alpha_composite(wordmark_group(s), (round(X(118)), Y(236)))
    # Microsoft logo hugs the right edge like the stretched VGA original
    lw, lh = 107 * s, 18 * s
    lx = W - (640 - 618) * s * (sx / s) ** 0.5 - lw
    place(im, ms_logo(lw, lh), (lx, 15 * s, lx + lw - 1, 15 * s + lh - 1))
    # progress trough (sunken: grey top/left, white bottom/right) and the panel text,
    # both copied pixel for pixel from the real capture and scaled to this resolution
    for y in range(436, 470):
        for x in range(190, 450):
            c = ref.getpixel((x, y))
            if c in ((0, 0, 0), (130, 130, 130), (255, 255, 255)):
                d.rectangle([round(X(x)), Y(y), round(X(x + 1)) - 1, Y(y + 1) - 1], fill=c)
    return im.convert("RGB")


def band(W, H):
    """The moving blue line: the 640x10 strip of NTOSKRNL's own bitmap 1 (rows 416-425), each pixel stretched to this
    screen. The script moves it: 4 of the 640 columns to the right every 50 ms, round and round (InbvRotateGuiBootDisplay
    in ntoskrnl.exe 5.00.2195: x 0, y 416, 640x10, KeSetTimerEx period 50, step 4)."""
    src = Image.open(f"{REF}/win2k-boot-band.png").convert("RGB")
    y0, y1 = round(416 * H / 480), round(426 * H / 480)
    im = Image.new("RGB", (W, y1 - y0))
    a, b = src.load(), im.load()
    for y in range(y1 - y0):
        for x in range(W):
            b[x, y] = a[min(639, x * 640 // W), min(9, y * 10 // (y1 - y0))]
    return im


def block(W, H):
    s = H / 480.0
    n = max(1, round(8 * s))
    im = Image.new("RGB", (n, n), SEG)
    d = ImageDraw.Draw(im)
    e = max(1, round(s))
    return im


# ---------------------------------------------------------------- shutdown dialog
STRIPE = [(0, (158, 192, 218)), (40, (96, 168, 217)), (80, (2, 88, 137)), (140, (1, 55, 85)), (200, (2, 88, 137)),
          (240, (96, 168, 217)), (300, (158, 192, 218)), (410, (158, 192, 218))]


def stripe_img(w, h, shift):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for x in range(w):
        xn = ((x / w) * 410 - shift) % 410
        for (x0, c0), (x1, c1) in zip(STRIPE, STRIPE[1:]):
            if x0 <= xn <= x1:
                d.line([(x, 0), (x, h)], fill=lerp(c0, c1, (xn - x0) / max(1, x1 - x0)))
                break
    return im


def shutdown(W, H, msg="Windows is shutting down..."):
    """The real Win2K "Please wait..." dialog (417x144, copied pixel for pixel from the
    800x600 capture gbg-shuttingdown.png), scaled by a WHOLE number only (2x on the
    Pixelbook's 1600-line panel, 1x below 1200 lines) so it stays crisp; the animated
    stripe is drawn on top by the Plymouth script."""
    s = max(1, H // 600)
    im = Image.new("RGB", (W, H), DESKTOP)
    ref = Image.open(f"{REF}/gbg-shuttingdown.png").convert("RGB")
    dlg = ref.crop((191, 152, 191 + 417, 152 + 144)).resize((417 * s, 144 * s), Image.NEAREST)
    x0, y0 = (W - 417 * s) // 2, round(H * 152 / 600)   # same relative height as Win2K at 800x600
    im.paste(dlg, (x0, y0))
    sx0, sy0, sw, sh = x0 + 3 * s, y0 + 94 * s, 411 * s, 5 * s
    im.paste(stripe_img(sw, sh, 0), (sx0, sy0))
    return im, (sx0, sy0, sw, sh)


if __name__ == "__main__":
    lines = []
    for (W, H) in RESOLUTIONS:
        boot(W, H).save(f"{OUT}/boot-{W}x{H}.png", optimize=True)
        block(W, H).save(f"{OUT}/block-{W}x{H}.png")
        band(W, H).save(f"{OUT}/band-{W}x{H}.png", optimize=True)
        img, (gx, gy, gw, gh) = shutdown(W, H)
        img.save(f"{OUT}/shutdown-{W}x{H}.png", optimize=True)
        for i in range(STRIPE_FRAMES):
            stripe_img(gw, gh, i * 410 / STRIPE_FRAMES).save(f"{OUT}/stripe-{W}x{H}-{i}.png")
        lines.append(f"{W}x{H} stripe {gx} {gy}")
        print("rendered", W, H, flush=True)
    open(f"{OUT}/geometry.txt", "w").write("\n".join(lines) + "\n")
