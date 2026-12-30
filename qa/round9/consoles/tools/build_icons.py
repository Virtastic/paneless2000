"""build_icons.py ICODIR ICONSDIR: the icons of the consoles of round 9, from the CD's icons and picture strips
(tools/ico.py OUT wsecedit.dll certmgr.dll sigverif.exe dxdiag.exe drwtsn32.exe mmcndmgr.dll makes ICODIR). Needs Pillow."""
import os
import sys

from PIL import Image

IN, OUT = sys.argv[1:3]


def save(name, size, im):
    for d, k in ((str(size), 1), ('%d@2' % size, 2)):
        os.makedirs(os.path.join(OUT, d), exist_ok=True)
        im.resize((size * k, size * k), Image.NEAREST).save(os.path.join(OUT, d, name + '.png'), optimize=True)


def ico(name, f):
    im = Image.open(os.path.join(IN, f))
    sizes = im.info['sizes']
    for s in (16, 32):
        x = Image.open(os.path.join(IN, f))
        x.size = (s, s) if (s, s) in sizes else (32, 32)
        x = x.convert('RGBA')
        save(name, s, x if x.size == (s, s) else x.resize((s, s), Image.LANCZOS))


def strip(name, n, f16, f32):
    for f, s in ((f16, 16), (f32, 32)):
        im = Image.open(os.path.join(IN, f)).convert('RGBA').crop((n * s, 0, n * s + s, s))
        px = im.load()
        for y in range(s):
            for x in range(s):
                if px[x, y][:3] == (255, 0, 255):
                    px[x, y] = (0, 0, 0, 0)
        save(name, s, im)


ico('secpol', 'wsecedit.dll_199.ico')
ico('sec-local', 'wsecedit.dll_245.ico')
for name, n in (('sec-policy', 50), ('sec-folder', 51), ('sec-item', 35)):
    strip(name, n, 'wsecedit.dll_bmp205.bmp', 'wsecedit.dll_bmp211.bmp')
ico('cert', 'certmgr.dll_218.ico')
ico('certs', 'certmgr.dll_379.ico')
ico('sigverif', 'sigverif.exe_102.ico')
ico('dxdiag', 'dxdiag.exe_104.ico')
ico('dxinfo', 'dxdiag.exe_105.ico')
ico('drwatson', 'drwtsn32.exe_509.ico')
Image.open(os.path.join(IN, 'sigverif.exe_bmp102.bmp')).convert('RGB').save(os.path.join(OUT, 'sigverif-side.png'), optimize=True)

# the icon of Local Security Policy in Administrative Tools and the Start menu, in the icon theme:  build_icons.py ICODIR ICONSDIR THEMEDIR
if len(sys.argv) > 3:
    x = Image.open(os.path.join(IN, 'wsecedit.dll_199.ico'))
    sizes = x.info['sizes']
    for want, use in ((16, 16), (22, 16), (24, 16), (32, 32), (48, 48)):
        x = Image.open(os.path.join(IN, 'wsecedit.dll_199.ico'))
        use = use if (use, use) in sizes else 32
        x.size = (use, use)
        im = Image.new('RGBA', (want, want))
        im.paste(x.convert('RGBA'), ((want - use) // 2, (want - use) // 2))
        for d, k in (('%dx%d' % (want, want), 1), ('%dx%d@2' % (want, want), 2)):
            os.makedirs(os.path.join(sys.argv[3], d, 'apps'), exist_ok=True)
            im.resize((want * k, want * k), Image.NEAREST).save(os.path.join(sys.argv[3], d, 'apps', 'paneless-admin-secpol.png'), optimize=True)
