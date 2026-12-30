#!/usr/bin/env python3
"""Render the Windows 2000 msgina banner ("Log On to Windows" dialog header) at native
resolution for the PANELESS greeter.

The banner is 411x88 logical px + a 411x5 stripe, placed at (3,22) inside the 417 px wide
Win2K logon dialog. Geometry is measured from a lossless 800x600 capture of Windows 2000
Professional (assets/reference/gbg-login.png). Drawing re-uses the vector approach of
plymouth/render_hires.py (frame_logo copied from there, read-only source):
  flag      Windows_Logo_(1992-2001).svg
  wordmark  Microsoft_Windows_2000_wordmark.svg   ("Microsoft Windows 2000")
  Microsoft Microsoft_logo_(1987).svg
  text      Libre Franklin (Professional / Built on NT Technology)

Usage: render_banner.py <assets/reference> <LibreFranklin.ttf> <outdir>
Writes:
  banner-1x.png            authentic 1x banner cropped from gbg-login.png (pixel exact)
  banner-render-1x.png     vector render at 1x (used if the authentic file is removed)
  banner-2x.png            vector render at 2x (Pixelbook 2400x1600 @ 2x)
  stripe-1x.png/-2x.png    the blue band under the banner (tiles horizontally, animated)
  banner-small-*.png       411x72 status banner (Shut Down Windows / Please wait)
  check/arrow/close-*.png  pixel glyphs for check box, combo arrow, caption close button
"""
import io, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REF, FRANKLIN, OUT = sys.argv[1:4]
BW, BH, SH = 411, 88, 5
WHITE = (252, 252, 250)
FLAG_COLOURS = {"#f3632e": "#f03208", "#66c557": "#008114", "#3d87cf": "#009cff", "#fac705": "#ffce00"}


def svg(path, w, h, recolor=None):
    data = open(path, encoding="utf-8").read()
    for a, b in (recolor or {}).items():
        data = data.replace(a, b)
    png = subprocess.run(["rsvg-convert", "-w", str(max(1, w)), "-h", str(max(1, h)), "--keep-aspect-ratio"],
                         input=data.encode(), check=True, capture_output=True).stdout
    return Image.open(io.BytesIO(png)).convert("RGBA")


def trim(im):
    return im.crop(im.getchannel("A").getbbox())


def fit_into(canvas, img, box, k):
    """Fit img's ink exactly into the 1x inclusive box (x0,y0,x1,y1), scaled by k."""
    x0, y0, x1, y1 = box
    w, h = round((x1 - x0 + 1) * k), round((y1 - y0 + 1) * k)
    canvas.alpha_composite(trim(img).resize((w, h), Image.LANCZOS), (round(x0 * k), round(y0 * k)))


def franklin(txt, px, weight):
    f = ImageFont.truetype(FRANKLIN, px)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    l, t, r, b = f.getbbox(txt)
    im = Image.new("RGBA", (r - l + 8, b - t + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - l, 4 - t), txt, font=f, fill=(0, 0, 0, 255))
    return im, f


def built_on():
    """'Built on NT Technology' with a bold NT, laid out on one baseline."""
    px = 160
    parts = [("Built on ", 400), ("NT", 700), (" Technology", 400)]
    fonts = []
    for _, wgt in parts:
        f = ImageFont.truetype(FRANKLIN, px)
        try:
            f.set_variation_by_axes([wgt])
        except Exception:
            pass
        fonts.append(f)
    width = sum(f.getlength(t) for (t, _), f in zip(parts, fonts)) + 20
    im = Image.new("RGBA", (int(width), px * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 10
    for (t, _), f in zip(parts, fonts):
        d.text((x, px * 1.4), t, font=f, fill=(0, 0, 0, 255), anchor="ls")
        x += f.getlength(t)
    return im


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def frame_logo(scale):
    """Orange open frame + flag (copied from plymouth/render_hires.py, blocks=False).
    Native group box 212x197; orange spans (7,1)-(185,177)."""
    SS = 4
    k = scale * SS
    W, H = round(212 * k), round(197 * k)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    R = lambda x0, y0, x1, y1: [round(x0 * k), round(y0 * k), round(x1 * k) - 1, round(y1 * k) - 1]
    sh = (214, 57, 8, 255)
    d.rectangle(R(171, 6, 185, 177), fill=sh)
    d.rectangle(R(11, 163, 185, 177), fill=sh)
    org = (222, 94, 4, 255)
    d.rectangle(R(166, 1, 181, 173), fill=org)
    d.rectangle(R(7, 159, 181, 173), fill=org)
    d.rectangle(R(110, 1, 181, 14), fill=org)
    d.rectangle(R(7, 92, 21, 173), fill=org)

    def fade(x0, y0, x1, y1, horizontal):
        x0, y0, x1, y1 = R(x0, y0, x1, y1)
        m = Image.new("L", (x1 - x0 + 1, y1 - y0 + 1))
        md = ImageDraw.Draw(m)
        n = m.width if horizontal else m.height
        for i in range(n):
            v = round(255 * (1 - i / n))
            md.line([(i, 0), (i, m.height)] if horizontal else [(0, i), (m.width, i)], fill=v)
        # fade the bar end to transparent (so the banner glow shows through)
        alpha = im.getchannel("A")
        region = alpha.crop((x0, y0, x1 + 1, y1 + 1))
        region = Image.composite(Image.new("L", region.size, 0), region, m)
        alpha.paste(region, (x0, y0))
        im.putalpha(alpha)
    fade(110, 1, 128, 14, True)
    fade(7, 92, 21, 112, False)
    for (y0, y1) in ((24, 52), (88, 120)):
        x0b, y0b, x1b, y1b = R(166, y0, 181, y1)
        m = Image.new("L", (x1b - x0b + 1, y1b - y0b + 1), 0)
        ImageDraw.Draw(m).ellipse([m.width // 4, 0, m.width * 3 // 4, m.height], fill=110)
        m = m.filter(ImageFilter.GaussianBlur(m.width / 2.5))
        im.paste(Image.new("RGBA", m.size, (255, 247, 231, 255)), (x0b, y0b), m)
    flag = svg(f"{REF}/Windows_Logo_(1992-2001).svg", round(133 * k), round(115 * k), FLAG_COLOURS)
    im.alpha_composite(flag.resize((round(133 * k), round(115 * k)), Image.LANCZOS), (round(43 * k), round(28 * k)))
    return im.resize((round(212 * scale), round(197 * scale)), Image.LANCZOS)


def banner(k, small=False):
    """small=True: the 72 px status/shutdown banner (no 'Built on NT Technology', art ~3 px higher)."""
    h = 72 if small else BH
    dy = -3 if small else 0
    im = Image.new("RGBA", (BW * k, h * k), WHITE + (255,))
    # soft cyan / green glow behind flag and wordmark (measured extents 49..140 x 18..60, 60..120 x 61..72)
    # (blurred alpha masks composited with a solid colour: no dark fringes)
    for (x0, y0, x1, y1), col, a in (((92, 12, 150, 60), (176, 222, 242), 210),
                                     ((100, 26, 140, 54), (190, 230, 248), 200),
                                     ((62, 60, 140, 74), (196, 232, 176), 210)):
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).ellipse([x0 * k, (y0 + dy) * k, x1 * k, (y1 + dy) * k], fill=a)
        m = m.filter(ImageFilter.GaussianBlur(4.5 * k))
        im.paste(Image.new("RGBA", im.size, col + (255,)), (0, 0), m)
    # logo: orange ink (41,10)-(97,66) => frame scale 57/179
    s = 57 / 179
    lg = frame_logo(s * k)
    im.alpha_composite(lg, (round((41 - 7 * s) * k), round((10 + (-1 if small else 0) + dy - 1 * s) * k)))
    wm = svg(f"{REF}/Microsoft_Windows_2000_wordmark.svg", 392 * 4 * k, 67 * 4 * k)
    fit_into(im, wm, (103, 10 + dy, 331, 46 + dy), k)
    prof, _ = franklin("Professional", 200, 900)
    fit_into(im, prof, (186, 48 + dy, 329, 66 + dy), k)
    if not small:
        fit_into(im, built_on(), (186, 71, 314, 83), k)
    ms = svg(f"{REF}/Microsoft_logo_(1987).svg", 52 * 8 * k, 9 * 8 * k)
    fit_into(im, ms, (346, 10 + (-2 if small else 0), 397, 18 + (-2 if small else 0)), k)
    return im.convert("RGB")


if __name__ == "__main__":
    ref = Image.open(f"{REF}/gbg-login.png").convert("RGB")
    ox, oy = 191 + 3, 114 + 22            # dialog origin + banner offset in the 800x600 capture
    ref.crop((ox, oy, ox + BW, oy + BH)).save(f"{OUT}/banner-1x.png")
    stripe = ref.crop((ox, oy + BH, ox + BW, oy + BH + SH))
    stripe.save(f"{OUT}/stripe-1x.png")
    stripe.resize((BW * 2, SH * 2), Image.NEAREST).save(f"{OUT}/stripe-2x.png")
    banner(1).save(f"{OUT}/banner-render-1x.png")
    banner(2).save(f"{OUT}/banner-2x.png")
    # 72 px status banner (Shut Down Windows / Please wait dialogs), from the real dialog capture
    sd = Image.open(f"{REF}/gbg-shutdownwindow.png").convert("RGB")
    sd.crop((3, 22, 3 + BW, 22 + 72)).save(f"{OUT}/banner-small-1x.png")
    banner(1, True).save(f"{OUT}/banner-small-render-1x.png")
    banner(2, True).save(f"{OUT}/banner-small-2x.png")
    # pixel glyphs (Win2K draws these from Marlett; nearest-neighbour doubled at 2x)
    glyphs = {
        "check": ["......#", ".....##", "#...###", "##.###.", "#####..", ".###...", "..#...."],
        "arrow": ["#######", ".#####.", "..###..", "...#..."],
        "close": ["##....##", ".##..##.", "..####..", "...##...", "..####..", ".##..##.", "##....##"],
    }
    for name, rows in glyphs.items():
        g = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch == "#":
                    g.putpixel((x, y), (0, 0, 0, 255))
        g.save(f"{OUT}/{name}-1x.png")
        g.resize((g.width * 2, g.height * 2), Image.NEAREST).save(f"{OUT}/{name}-2x.png")
    print("ok")
