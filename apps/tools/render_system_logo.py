#!/usr/bin/env python3
"""Render the Windows 2000 System Properties > General logo: a beige CRT monitor with a
teal screen showing the waving Windows flag (reference: refs/winhistory-system.jpg).

Drawn natively at 1x (74x72) and 2x (148x144) - no upscaling. The flag is the
Windows_Logo_(1992-2001).svg the plymouth workstream already uses, rasterised with
plymouth/render_hires.py's svg() helper.

usage: python -I render_system_logo.py <paneless-pixelbook dir> <out dir>   (needs Pillow, rsvg-convert)
"""
import os, sys
P, OUT = sys.argv[1], sys.argv[2]
sys.dont_write_bytecode = True                 # never drop a __pycache__ into plymouth/
sys.path.insert(0, os.path.join(P, 'plymouth'))
sys.argv = ['render_hires.py', os.path.join(P, 'assets/reference'), '', '', '', '']
import render_hires as rh                     # noqa: E402  (module only defines functions)
from PIL import Image, ImageDraw              # noqa: E402

FACE = (212, 208, 200)
WHITE, LIGHT, BEZEL, MID, DARK, BLACK = (255, 255, 255), (232, 232, 228), (212, 208, 200), (128, 128, 128), (64, 64, 64), (0, 0, 0)
# the 16-colour flag the real dialog shows (pure VGA red/green/blue/yellow)
VGA_FLAG = {'#f3632e': '#ff0000', '#66c557': '#00ff00', '#3d87cf': '#0000ff', '#fac705': '#ffff00'}
TEAL, TEAL_D = (0, 128, 128), (0, 88, 88)


def draw(k):
    W, H = 74 * k, 72 * k
    im = Image.new('RGB', (W, H), FACE)
    d = ImageDraw.Draw(im)

    def R(x0, y0, x1, y1, c):              # inclusive 1x pixel box, scaled
        d.rectangle([x0 * k, y0 * k, (x1 + 1) * k - 1, (y1 + 1) * k - 1], fill=c)

    # base and neck
    R(14, 62, 61, 69, MID); R(15, 62, 60, 68, BEZEL); R(15, 62, 60, 62, WHITE); R(14, 69, 61, 69, DARK)
    R(22, 57, 53, 61, MID); R(23, 57, 52, 60, LIGHT); R(23, 57, 23, 60, WHITE)
    # cabinet: dark outline, white top/left highlight, grey bottom/right shadow
    R(1, 1, 72, 57, DARK)
    R(1, 1, 71, 56, WHITE)
    R(2, 2, 71, 56, MID)
    R(2, 2, 70, 55, LIGHT)
    R(3, 3, 70, 55, BEZEL)
    # screen recess (sunken) and teal tube
    R(7, 6, 66, 49, MID); R(8, 7, 66, 49, WHITE); R(8, 7, 65, 48, DARK)
    R(9, 8, 65, 48, TEAL)
    R(9, 8, 65, 8, TEAL_D); R(9, 8, 9, 48, TEAL_D)
    # power LED
    R(62, 51, 64, 52, (0, 255, 0)); R(62, 53, 64, 53, MID)
    # flag (with trail) centred on the screen
    fw, fh = 42 * k, 30 * k
    flag = rh.svg(f'{rh.REF}/Windows_Logo_(1992-2001).svg', fw, fh, VGA_FLAG)
    flag = rh.fit(flag, fw, fh)
    im.paste(flag, (round(16 * k), round(13 * k)), flag)
    return im


os.makedirs(OUT, exist_ok=True)
for k, name in ((1, 'system-logo.png'), (2, 'system-logo@2.png')):
    im = draw(k)
    im.save(os.path.join(OUT, name), optimize=True)
    print(name, im.size)
