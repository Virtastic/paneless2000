#!/usr/bin/env python3
"""Side-by-side comparisons: ours (left) | real Windows 2000 (right) [| differing pixels].

usage: <venv>/bin/python -I make_compares.py <startmenu dir>
Run tools/test_xvfb.py at 1x and 2x first.  Reads screenshots/*-1x.png / *-2x.png and
refs/*.png (real Win2K screenshots, sources in refs/SOURCES.md); writes
screenshots/compare-*.png and prints the differing-pixel counts."""
import os
import sys

from PIL import Image, ImageChops, ImageDraw

S = os.path.abspath(sys.argv[1])
SH = os.path.join(S, "screenshots")
DESK = (58, 110, 165)


def img(name):
    return Image.open(os.path.join(S, name)).convert("RGB")


def diff(a, b):
    d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v else 0)
    return d.convert("RGB"), sum(1 for p in d.get_flattened_data() if p)


def side(name, panels, zoom=1):
    """panels: [(label, image)] -> one labelled strip."""
    panels = [(l, im.resize((im.width * zoom, im.height * zoom), Image.NEAREST))
              for l, im in panels]
    W = sum(im.width for _, im in panels) + 12 * (len(panels) - 1)
    H = max(im.height for _, im in panels) + 18
    out = Image.new("RGB", (W, H), (255, 0, 255))
    dr = ImageDraw.Draw(out)
    x = 0
    for label, im in panels:
        dr.rectangle((x, 0, x + im.width - 1, 15), fill=(255, 255, 255))
        dr.text((x + 3, 2), label, fill=(0, 0, 0))
        out.paste(im, (x, 18))
        x += im.width + 12
    out.save(os.path.join(SH, name))
    print("wrote", name)


def menu_top(shot):
    return next(y for y in range(shot.height) if shot.getpixel((100, y)) != DESK)


def main():
    # 1. main Start menu, 1x, pixel diff
    shot = img("screenshots/startmenu-1x.png")
    t = menu_top(shot)
    ours = shot.crop((2, t, 178, t + 279))
    real = img("refs/gbg-startmenu.png").crop((0, 0, 176, 279))
    d, n = diff(ours, real)
    print("start menu: %d differing pixels of %d" % (n, 176 * 279))
    side("compare-startmenu.png", [("ours", ours), ("real Win2K", real),
                                   ("diff (%d px)" % n, d)], zoom=2)
    # 2. same at 2x (ours native 2x, Win2K 200% = nearest-neighbour)
    shot2 = img("screenshots/startmenu-2x.png")
    t2 = menu_top(shot2)
    side("compare-startmenu-2x.png",
         [("ours, 2x", shot2.crop((4, t2, 356, t2 + 558))),
          ("real Win2K at 200%", real.resize((352, 558), Image.NEAREST))])
    # 3. pressed Start button (overlay) vs the native desktop screenshot
    H = shot.height
    ours_b = shot.crop((0, H - 28, 60, H))
    real_b = img("refs/gbg-startmenu-logoff-highlight.png").crop((0, 572, 60, 600))
    d, n = diff(ours_b, real_b)
    print("pressed Start button: %d differing pixels" % n)
    side("compare-start-button-pressed.png",
         [("ours", ours_b), ("real Win2K", real_b), ("diff (%d px)" % n, d)], zoom=4)
    # 4. Programs > Accessories > Accessibility cascade
    acc = img("screenshots/programs-accessories-accessibility-1x.png")
    tb = next(y for y in range(acc.height) if acc.getpixel((300, y)) != DESK)
    side("compare-programs-accessories.png",
         [("ours (1024x768)", acc.crop((0, max(0, tb - 30), 700, acc.height))),
          ("real Win2K (toastytech, 640x480)", img("refs/toasty-startmenu-cascade.png"))])
    # 5. Accessibility submenu close-up
    row = [y for y in range(acc.height) if acc.getpixel((430, y)) == (10, 36, 106)]
    # ours: Accessories submenu (Accessibility highlighted) + the Accessibility submenu
    # Accessories submenu: its left white frame line (white for 20 rows)
    x0 = next(x for x in range(300, acc.width)
              if all(acc.getpixel((x, y)) == (255, 255, 255)
                     for y in range(row[0] + 12, row[0] + 32)))
    xs = [x0 + 3]
    right = next(x for x in range(acc.width - 1, 0, -1)
                 if acc.getpixel((x, row[0] + 5)) != DESK)
    ours_a = acc.crop((xs[0] - 4, row[0] - 4, right + 1, row[0] + 46))
    # real (Win2K opened it to the left for lack of room at 640x480)
    real_a = img("refs/toasty-accessibility-tooltip.png").crop((12, 94, 306, 182))
    side("compare-accessibility.png", [("ours", ours_a), ("real Win2K", real_a)], zoom=2)
    # 6. Run dialog client area 339x154, pixel diff
    run = img("screenshots/run-1x.png")
    W2, H2 = run.size
    y0 = next(y for y in range(H2) if run.getpixel((20, y)) == (212, 208, 200))
    x0 = next(x for x in range(W2) if run.getpixel((x, y0 + 5)) == (212, 208, 200))
    ours_r = run.crop((x0, y0, x0 + 339, y0 + 154))
    real_r = img("refs/gbg-run.png").crop((4, 21, 343, 175))
    d, n = diff(ours_r, real_r)
    print("Run dialog: %d differing pixels of %d" % (n, 339 * 154))
    side("compare-run.png", [("ours", ours_r), ("real Win2K", real_r),
                             ("diff (%d px)" % n, d)], zoom=2)


if __name__ == "__main__":
    main()
