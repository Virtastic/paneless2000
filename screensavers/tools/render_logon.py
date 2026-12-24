#!/usr/bin/env python3
"""Render the Logon Screen Saver panel (Win2K logon.scr bitmap, native 413x88) at 1x/2x/3x from the
project's vector Win2K logo pipeline (plymouth/render_hires.py, used read-only).
Geometry measured from refs/real-logon.jpg (panel 519x110 in a 1280x720 capture of 800x600 = 1.255x):
  flag+frame (40,10)-(98,66); wordmark "Microsoft Windows 2000" + "Professional" (103,10)-(331,~69);
  "Microsoft" logo (347,10)-(400,20); cyan/green glow behind the flag; white background.
Usage: render_logon.py <project root> <outdir>"""
import os, sys, importlib.util
from PIL import Image, ImageDraw, ImageFilter

P, OUT = sys.argv[1], sys.argv[2]
REF = f"{P}/assets/reference"
sys.argv = ["render_hires", REF, f"{P}/assets/fonts/LibreFranklin.ttf", "x", "x", "/nonexistent"]
spec = importlib.util.spec_from_file_location("rh", f"{P}/plymouth/render_hires.py")
rh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rh)          # module-level code only parses argv; main is __name__-guarded

NW, NH = 413, 88


def panel(s):
    W, H = round(NW * s), round(NH * s)
    im = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    P_ = lambda x, y: (round(x * s), round(y * s))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([*P_(88, 16), *P_(146, 66)], fill=(165, 215, 240, 200))
    gd.ellipse([*P_(52, 62), *P_(130, 77)], fill=(175, 220, 160, 190))
    glow = glow.filter(ImageFilter.GaussianBlur(7 * s))
    im.alpha_composite(glow)
    rh.place(im, rh.frame_logo(s * 2, blocks=False), (*P_(40, 10), *P_(98, 66)))
    grp = rh.wordmark_group(s * 2, with_built=False)
    grp = grp.crop((0, 0, grp.width, round(103 * s * 2)))
    rh.place(im, grp, (*P_(103, 10), *P_(331, 69)))
    rh.place(im, rh.ms_logo(53 * s, 10 * s), (*P_(347, 10), *P_(400, 20)))
    return im.convert("RGB")


os.makedirs(OUT, exist_ok=True)
for s in (1, 2, 3):
    panel(s).save(f"{OUT}/logon-panel-{s}x.png", optimize=True)
    print("logon panel", s)
