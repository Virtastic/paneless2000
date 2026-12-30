#!/usr/bin/env python3
"""Build cpl2's Win2K assets from the original Windows 2000 SP4 binaries.

usage: <python with Pillow> -I build_assets.py <res_dir> <rootfs>
<res_dir> holds one folder per binary dumped by ../../everyday/tools/peres.py
(main/, desk/, timedate/, powercfg/, access/, appwiz/, intl/, netplwiz/, fontext/,
fontview/, plustab/, shell32/, sticpl/, mmsys/, ss*/ ...), see ../refs/SOURCES.md.
Writes <rootfs>/usr/share/paneless/cpl2/{img,ico,dlg}: PNGs at 1x and nearest-neighbour @2,
dialog templates (DLU geometry) and string tables used by paneless-cpl2 at run time.
"""
import os, shutil, subprocess, sys
from PIL import Image

res, root = sys.argv[1], sys.argv[2]
OUT = os.path.join(root, 'usr/share/paneless/cpl2')
IMG, ICO, DLG = (os.path.join(OUT, d) for d in ('img', 'ico', 'dlg'))
for d in (IMG, ICO, DLG):
    os.makedirs(d, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))


def save(im, name, folder=IMG):
    im.save(os.path.join(folder, name + '.png'), optimize=True)
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(os.path.join(folder, name + '@2.png'), optimize=True)


def keyed(path, key, remap=None):
    im = Image.open(path).convert('RGBA')
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if (r, g, b) == key:
                px[x, y] = (0, 0, 0, 0)
            elif remap and (r, g, b) in remap:
                px[x, y] = remap[(r, g, b)] + (255,)
    return im


R = lambda *p: os.path.join(res, *p)

# Display: monitor (yellow = transparent; screen 152x104 at 16,17), Energy Star logo
save(keyed(R('desk/BITMAP_1250.bmp'), (255, 255, 0)), 'monitor')
save(Image.open(R('desk/BITMAP_122.bmp')).convert('RGBA'), 'energystar')
save(Image.open(R('desk/BITMAP_120.bmp')).convert('RGBA'), 'colorbar-4')
save(Image.open(R('desk/BITMAP_124.bmp')).convert('RGBA'), 'colorbar-32')

# Mouse > Buttons: main.cpl BITMAP 100. main.cpl paints the primary button with COLOR_HIGHLIGHT
HL, HLD, W, G = (10, 36, 106), (5, 18, 53), (255, 255, 255), (127, 127, 127)
save(keyed(R('main/BITMAP_100.bmp'), (0, 255, 255),
           {(255, 0, 255): HL, (128, 0, 128): HLD, (255, 255, 0): W, (128, 128, 0): G}), 'mouse-right')
save(keyed(R('main/BITMAP_100.bmp'), (0, 255, 255),
           {(255, 255, 0): HL, (128, 128, 0): HLD, (255, 0, 255): W, (128, 0, 128): G}), 'mouse-left')
# jack-in-the-box (main.cpl AVI 100, RLE8): cyan = transparent
tmp = os.path.join(OUT, '.jack')
os.makedirs(tmp, exist_ok=True)
subprocess.check_call([sys.executable, '-I', os.path.join(HERE, 'avi_rle8.py'), R('main/AVI_100.bin'), tmp + '/j'])
save(keyed(tmp + '/j-strip.png', (0, 255, 255)), 'jack-strip')
shutil.rmtree(tmp)

# Date/Time: world map. Palette entries are zones (MapID "sea,land" pairs in hivesft.inf):
# below 64 odd = land, from 64 up land-only entries except the sea halves 65, 78, 88
# (verified pixel by pixel against the real Time Zone tab). Win2K draws sea (0,0,127), land (0,127,0)
m = Image.open(R('timedate/BITMAP_50.bmp'))
pal = []
for i in range(256):
    land = (i % 2 == 1) if i < 64 else i not in (65, 78, 88)
    pal += [0, 127, 0] if land else [0, 0, 127]
m.putpalette(pal)
save(m.convert('RGBA'), 'worldmap')

# wizard side bitmaps / misc
for src, name in (('netplwiz/BITMAP_4410.bmp', 'users-keys'), ('sticpl/BITMAP_300.bmp', 'scanner-cam'),
                  ('sticpl/BITMAP_301.bmp', 'wizard-scanner'), ('netplwiz/BITMAP_101.bmp', 'wizard-users'), ('sti_ci/BITMAP_1001.bmp', 'wizard-sti'),
                  ('appwiz/BITMAP_5000.bmp', 'wizard-appwiz'), ('fontext/BITMAP_15.bmp', 'fontext-toolbar')):
    if os.path.exists(R(src)):
        save(Image.open(R(src)).convert('RGBA'), name)

# icons: every icon group of the applets we draw, 16 and 32 px
for mod in ('main', 'desk', 'timedate', 'powercfg', 'access', 'appwiz', 'intl', 'netplwiz', 'fontext',
            'fontview', 'sticpl', 'plustab', 'mmsys', 'printui'):
    d = R(mod)
    if not os.path.isdir(d):
        continue
    for f in sorted(os.listdir(d)):
        if not f.startswith('GROUP_ICON_'):
            continue
        try:
            ico = Image.open(os.path.join(d, f))
            sizes = ico.info.get('sizes') or {ico.size}
        except OSError:
            continue
        base = '%s-%s' % (mod, f[len('GROUP_ICON_'):-4])
        for s in (16, 32, 48):
            if (s, s) in sizes:
                ico.size = (s, s)
                save(ico.convert('RGBA'), '%s-%d' % (base, s), ICO)

# shell32 icons used by folders (fonts, printers): 16/32
for n in ('42', '133', '138', '137', '17', '147', '151', '152'):
    p = R('shell32', 'GROUP_ICON_%s.ico' % n)
    if os.path.exists(p):
        ico = Image.open(p)
        for s in (16, 32):
            if (s, s) in ico.info.get('sizes', set()):
                ico.size = (s, s)
                save(ico.convert('RGBA'), 'shell32-%s-%d' % (n, s), ICO)

# dialog templates + string tables (geometry in DLUs, original English text)
for g in ('ADD', 'ADD_LG', 'CONFIG_LG', 'INSTALL_LG', 'WINUPD', 'WINUPD_LG'):   # appwiz.cpl HTA artwork
    save(Image.open(R('appwiz/HTML_%s.GIF.bin' % g)).convert('RGBA'), 'appwiz-' + g.lower().replace('_', '-'))

DLGS = {
    'desk': ['150', '152', '157', '158', '159'], 'plustab': ['2'], 'shell32': ['29952', '29953', '29955'],
    'main': ['100'], 'timedate': ['1', '2'],
    'powercfg': ['100', '101', '102', '103', '104', '105', '106', '109', '110', '111', '112'],
    'access': ['201', '202', '203', '204', '205', '206', '207', '208', '210', '211', '212'],
    'intl': ['102', '103', '104', '105', '106', '107', '110'],
    'netplwiz': ['105', '115', '116', '118', '113', '114'],
    'fontext': ['70', '130'], 'appwiz': ['300', '301'], 'sticpl': ['107'], 'sti_ci': ['10000'],
}
for mod, ids in DLGS.items():
    os.makedirs(os.path.join(DLG, mod), exist_ok=True)
    for i in ids:
        p = R(mod, 'DIALOG_%s.txt' % i)
        if os.path.exists(p):
            shutil.copy(p, os.path.join(DLG, mod, 'DIALOG_%s.txt' % i))
    if os.path.exists(R(mod, 'strings.txt')):
        shutil.copy(R(mod, 'strings.txt'), os.path.join(DLG, mod, 'strings.txt'))
print('ok', OUT)
