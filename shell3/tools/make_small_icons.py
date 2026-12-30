#!/usr/bin/env python3
"""16x16 Start menu bitmaps from the original Windows 2000 SP4 shell32 icons already in icons/sources
(and the 32x32 Log Off / Favorites ones the tree did not have).  usage: make_small_icons.py <project> <out dir>"""
import os, sys
from PIL import Image
src = os.path.join(sys.argv[1], 'icons/sources/icons_win2k_sp4_en/WINNT/system32/shell32.dll_14_%d.ico')
out = sys.argv[2]
NAMES = {'windows-update': 47, 'programs': 20, 'documents': 21, 'settings': 22, 'search': 23, 'help': 24, 'run': 25,
         'shutdown': 28, 'logoff': 45}
def one(n, size, name):
    ic = Image.open(src % n); ic.size = (size, size); ic.load()
    im = ic.convert('RGBA'); assert im.size == (size, size)
    im.save(os.path.join(out, name + '.png'))
    im.resize((size * 2, size * 2), Image.NEAREST).save(os.path.join(out, name + '@2.png'))
for name, n in NAMES.items():
    one(n, 16, name + '-16')
one(45, 32, 'logoff')
# Add Printer (printui.dll 425) has no 16x16 image: Windows drops every other pixel, so does this
im = Image.open(os.path.join(sys.argv[1], 'cpl2/rootfs/usr/share/paneless/cpl2/ico/printui-425-32.png')).convert('RGBA')
im = im.resize((16, 16), Image.NEAREST)
im.save(os.path.join(out, 'add-printer-16.png'))
im.resize((32, 32), Image.NEAREST).save(os.path.join(out, 'add-printer-16@2.png'))
