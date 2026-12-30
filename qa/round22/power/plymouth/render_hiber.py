#!/usr/bin/env python3
"""The screens of hibernation.

  resuming-WxH.png            "Resuming Windows...": NTLDR's 80x25 text screen (osloader.exe 5.00.2195: text centred in line 22, the bar in
                              line 23, "For troubleshooting ..." in line 25), with the glyphs and cells of the boot menu (grub/tools/ntldr_gen.py)
  resume-REASON-WxH.png       "The system could not be restarted from its previous location ..." (compatible, corrupt, error)
  box-Nx.rgb                  "Hibernating...": bitmaps 2 and 5 of ntoskrnl.exe, for paneless-hibernate, 1, 2 and 3 times (width, height, RGB)

usage: render_hiber.py OUT_PNG OUT_BOX BITMAPS   (BITMAPS: folder with 2.bmp and 5.bmp out of the original's ntoskrnl.exe)"""
import os
import struct
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
for up in ("..", "../../../.."):
    if os.path.exists(os.path.join(HERE, up, "grub/tools/ntldr_gen.py")):
        sys.path.insert(0, os.path.join(HERE, up, "grub/tools"))
        sys.path.insert(1, os.path.join(HERE, up, "plymouth"))
import ntldr_gen as N
from PIL import Image

RESOLUTIONS = sorted(tuple(map(int, f[5:-4].split("x"))) for f in os.listdir(os.path.join(sys.path[1], "rendered")) if f.startswith("boot-"))
GREY = (0xaa, 0xaa, 0xaa)
F8 = "For troubleshooting and advanced startup options for Windows 2000, press F8."
FAILED = "The system could not be restarted from its previous location"
WHY = {"corrupt": ["because the restoration image is corrupt."],
       "compatible": ["because the restoration image is not compatible with the current", "configuration."],
       "error": ["due to an internal error."]}
GLYPHS, CMAP = N.load_psf("/usr/share/kbd/consolefonts/default8x16.psfu.gz")


def geometry(W, H):
    r = N.RES.get("%dx%d" % (W, H))
    if not r:
        base = 9 if W >= 720 else 8
        sx = max(1, W // (80 * base))
        r = dict(base=base, sx=sx, sy=max(1, min(H // 400, round(sx * 1.35))))
    cw, ch, pitch = r["base"] * r["sx"], 16 * r["sy"], H // 25
    return r["sx"], r["sy"], cw, ch, pitch, (W - 80 * cw) // 2, (H - 25 * pitch) // 2


def screen(W, H, lines, inverse=()):
    im = Image.new("RGB", (W, H))
    px = im.load()
    sx, sy, cw, ch, pitch, x0, y0 = geometry(W, H)
    for row, col, text in lines:
        y = y0 + row * pitch + (pitch - ch) // 2
        for i, c in enumerate(text):
            g, x = GLYPHS[CMAP[ord(c)]], x0 + (col + i) * cw
            on, off = ((0, 0, 0), GREY) if row in inverse else (GREY, (0, 0, 0))
            for yy in range(ch):
                bits = g[yy // sy]
                for xx in range(cw):
                    n = xx // sx
                    v = on if n < 8 and bits & (0x80 >> n) else off
                    if v != (0, 0, 0):
                        px[x + xx, y + yy] = v
    return im


def save(im, path):
    im.save(path, optimize=True)                # RGB: Plymouth reads fewer than 8 bits a pixel wrongly


def main():
    out, box, bmp = sys.argv[1:]
    for W, H in RESOLUTIONS:
        save(screen(W, H, [(21, 29, "Resuming Windows..."), (24, 0, F8)]), "%s/resuming-%dx%d.png" % (out, W, H))
        for name, why in WHY.items():
            lines = [(2, 0, FAILED)] + [(3 + i, 0, t) for i, t in enumerate(why)]
            lines += [(6, 6, "Delete restoration data and proceed to system boot menu")]
            save(screen(W, H, lines, inverse=(6,)), "%s/resume-%s-%dx%d.png" % (out, name, W, H))
    im = Image.open(bmp + "/2.bmp").convert("RGB")
    im.paste(Image.open(bmp + "/5.bmp").convert("RGB"), (156 - 153, 186 - 166))
    for n in (1, 2, 3):
        b = im.resize((im.width * n, im.height * n), Image.NEAREST)
        with open("%s/box-%dx.rgb" % (box, n), "wb") as f:
            f.write(struct.pack("<HH", *b.size) + b.tobytes())


main()
