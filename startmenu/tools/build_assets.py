#!/usr/bin/env python3
"""Build the PANELESS Start menu bitmaps (1x and 2x) from the reference screenshot.

usage: python -I build_assets.py <startmenu dir>

Outputs into <startmenu>/rootfs/usr/share/paneless/startmenu/:
  banner.png / banner@2.png   authentic Win2K "Windows 2000 Professional" side banner,
                              cut pixel-exact out of refs/gbg-startmenu.png
                              (a native 1:1 Windows 2000 Professional screenshot from
                              guidebookgallery.org) and scaled 2x nearest-neighbour.
                              Layout: [2 frame cols][1px face pad][21px banner] x
                              [273 banner rows][1 face pad row][2 frame rows], placed at the
                              bottom-left of the GTK menu node (frame drawn over it).
  arrow.png / arrow@2.png     4x7 black submenu arrow (white variant: arrow-white*)
  arrow-disabled*.png         grey arrow with white emboss (disabled items)
  start-flag*.png             16x16 Start button flag (panel button and pressed overlay)
  icons/<name>.png, @2        the eight authentic 32x32 Start menu icons (Windows Update,
                              Programs, Documents, Settings, Search, Help, Run, Shut Down)
                              and the Run dialog's 32x32 icon, cut from the same native
                              screenshots (button-face background made transparent).
"""
import os
import sys

from PIL import Image

FACE = (212, 208, 200, 255)


def main():
    root = os.path.abspath(sys.argv[1])
    out = os.path.join(root, "rootfs/usr/share/paneless/startmenu")
    os.makedirs(out, exist_ok=True)
    ref = Image.open(os.path.join(root, "refs/gbg-startmenu.png")).convert("RGBA")

    # --- banner: x 3..23, y 3..275 of the 176x279 native Start menu ---------------
    band = ref.crop((3, 3, 24, 276))            # 21 x 273
    assert band.size == (21, 273)
    # sanity: banner top is solid black, bottom row solid blue
    assert band.getpixel((10, 0))[:3] == (0, 0, 0)
    assert band.getpixel((10, 272))[:3] == (0, 0, 255)
    img = Image.new("RGBA", (24, 276), FACE)
    img.paste(band, (3, 0))
    img.save(os.path.join(out, "banner.png"))
    img.resize((48, 552), Image.NEAREST).save(os.path.join(out, "banner@2.png"))

    # --- submenu arrows (4 wide, 7 tall, pointing right) ------------------------------
    def arrow(color, emboss=None, scale=1):
        w, h = (5, 8) if emboss else (4, 7)
        a = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        pts = [(x, y) for y in range(7) for x in range(4) if x <= min(y, 6 - y)]
        if emboss:
            for x, y in pts:
                a.putpixel((x + 1, y + 1), emboss)
        for x, y in pts:
            a.putpixel((x, y), color)
        if scale != 1:
            a = a.resize((w * scale, h * scale), Image.NEAREST)
        return a

    for name, col, emb in (("arrow", (0, 0, 0, 255), None),
                           ("arrow-white", (255, 255, 255, 255), None),
                           ("arrow-disabled", (128, 128, 128, 255), (255, 255, 255, 255))):
        arrow(col, emb).save(os.path.join(out, name + ".png"))
        arrow(col, emb, 2).save(os.path.join(out, name + "@2.png"))
    # --- authentic 32x32 icons ----------------------------------------------------------
    icons = os.path.join(out, "icons")
    os.makedirs(icons, exist_ok=True)

    def cut(img, x, y, name):
        ic = img.crop((x, y, x + 32, y + 32)).convert("RGBA")
        px = ic.load()
        for yy in range(32):
            for xx in range(32):
                if px[xx, yy][:3] == FACE[:3]:
                    px[xx, yy] = (0, 0, 0, 0)
        ic.save(os.path.join(icons, name + ".png"))
        ic.resize((64, 64), Image.NEAREST).save(os.path.join(icons, name + "@2.png"))

    for name, top in (("windows-update", 3), ("programs", 45), ("documents", 77),
                      ("settings", 109), ("search", 141), ("help", 173), ("run", 205),
                      ("shutdown", 244)):
        cut(ref, 26, top, name)
    run = Image.open(os.path.join(root, "refs/gbg-run.png")).convert("RGBA")
    cut(run, 4 + 10, 21 + 19, "run-dialog")
    # 16x16 Start button flag, from the pressed Start button in the 800x600 desktop shot
    desk = Image.open(os.path.join(root, "refs/gbg-startmenu-logoff-highlight.png"))
    flag = desk.convert("RGBA").crop((7, 579, 23, 595))
    px = flag.load()
    for yy in range(16):
        for xx in range(16):
            if px[xx, yy][:3] == FACE[:3]:
                px[xx, yy] = (0, 0, 0, 0)
    flag.save(os.path.join(out, "start-flag.png"))
    flag.resize((32, 32), Image.NEAREST).save(os.path.join(out, "start-flag@2.png"))
    print("assets written to", out)


if __name__ == "__main__":
    main()
