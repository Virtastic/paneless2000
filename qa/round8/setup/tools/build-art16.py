#!/usr/bin/env python3
"""Host tool (Pillow): writes the 16-colour pictures of Setup into ../rootfs/usr/share/paneless/installer.
  wizard16/*           the 4-bit drawing in the same .ico of the CD whose 8-bit drawing the wizard has shown so far
  watermark16-1x.png   the wizard picture as GUI-mode Setup shows it, cut out of the real screen (installer/refs/)"""
import os, sys
from PIL import Image
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.normpath(HERE + "/../../../.."); O = HERE + "/../rootfs/usr/share/paneless/installer"
sys.path.insert(0, HERE)
from ico4 import frames
D = P + "/icons/sources/icons_win2k_sp4_en/WINNT/"
ICO = {"clock": "system32/timedate.cpl_14_200", "net": "system32/shell32.dll_14_175",
       "apps/preferences-system-power": "system32/powercfg.cpl_14_202", "places/computer": "explorer.exe_14_100",
       "places/folder-documents": "system32/mydocs.dll_14_100", "apps/preferences-system": "system32/shell32.dll_14_137",
       "devices/input-mouse": "system32/main.cpl_14_100", "devices/input-keyboard": "system32/main.cpl_14_200",
       "apps/system-users": "system32/netplwiz.dll_14_102", "apps/update-manager": "system32/shell32.dll_14_47"}
V = {(r, g, b) for r in (0, 128) for g in (0, 128) for b in (0, 128)} | {(r, g, b) for r in (0, 255) for g in (0, 255) for b in (0, 255)} | {(192,) * 3}


def check(im, name):
    bad = {p[:3] for _n, p in im.convert("RGBA").getcolors(1 << 16) if p[3]} - V
    assert not bad, (name, bad)


for name, ico in ICO.items():
    im = next(i for w, b, i in frames(D + ico + ".ico") if w == 32 and b == 4)
    check(im, name)
    f = "%s/wizard16/%s.png" % (O, name); os.makedirs(os.path.dirname(f), exist_ok=True); im.save(f)
im = Image.open(P + "/installer/refs/gbg-installation-complete-win2000pro.png").convert("RGB").crop((71, 69, 71 + 164, 69 + 313))
check(im, "watermark"); im.save(O + "/watermark16-1x.png")
