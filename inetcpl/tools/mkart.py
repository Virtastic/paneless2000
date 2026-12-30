#!/usr/bin/python3
"""Icons of the Internet Options dialog. Drawn here, or put together from icons the image already ships
(theme Win2K, cpl2); nothing is taken from the Internet Explorer binaries.
usage: mkart.py <usr/share with icons/Win2K and paneless/cpl2>      -> rootfs/usr/share/paneless/inetcpl/ico/<name>-<size>[@2].png"""
import glob, os, sys
from PIL import Image, ImageDraw
SHARE = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'rootfs/usr/share/paneless/inetcpl/ico')
os.makedirs(OUT, exist_ok=True)
K, G, D, L, W = (0, 0, 0, 255), (128, 128, 128, 255), (64, 64, 64, 255), (192, 192, 192, 255), (255, 255, 255, 255)
RED, NAVY, YEL, GRN = (255, 0, 0, 255), (0, 0, 128, 255), (255, 255, 0, 255), (0, 128, 0, 255)

def theme(name, size=32):
    return Image.open(sorted(glob.glob('%s/icons/Win2K/%dx%d/*/%s.png' % (SHARE, size, size, name)))[0]).convert('RGBA')

def new(n=32):
    im = Image.new('RGBA', (n, n), (0, 0, 0, 0)); return im, ImageDraw.Draw(im)

def save(name, im):
    im.save('%s/%s-%d.png' % (OUT, name, im.width))
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save('%s/%s-%d@2.png' % (OUT, name, im.width))

def page(d, x, y, w, h, lines=False):
    """a sheet of paper with a folded corner"""
    c = 6
    d.polygon([(x + 1, y + 1), (x + w - c, y + 1), (x + w, y + 1 + c), (x + w, y + h), (x + 1, y + h)], fill=K)
    d.polygon([(x, y), (x + w - c - 1, y), (x + w - 1, y + c), (x + w - 1, y + h - 1), (x, y + h - 1)], fill=W, outline=G)
    d.polygon([(x + w - c - 1, y), (x + w - c - 1, y + c), (x + w - 1, y + c)], fill=L, outline=G)
    if lines:
        for i in range(y + 5, y + h - 3, 3):
            d.line([(x + 3, i), (x + (w - c - 4 if i < y + c + 2 else w - 4), i)], fill=NAVY)

def over(im, top, x, y):
    im.alpha_composite(top, (x, y)); return im

def crop(im):
    return im.crop(im.getbbox())

# home page: paper with a house
im, d = new(); page(d, 3, 1, 21, 28)
d.rectangle([13, 19, 27, 29], fill=(255, 239, 156, 255), outline=K)
d.polygon([(10, 20), (20, 10), (30, 20)], fill=(192, 0, 0, 255), outline=K)
d.rectangle([24, 10, 26, 14], fill=(192, 0, 0, 255), outline=K)
d.rectangle([18, 22, 21, 29], fill=(128, 64, 0, 255), outline=K)
d.rectangle([15, 21, 16, 24], fill=(0, 128, 255, 255)); d.rectangle([24, 21, 25, 24], fill=(0, 128, 255, 255))
save('home', im)

# Temporary Internet files: a folder with a Web page in front
im = theme('folder'); over(im, theme('text-html', 16), 13, 14); save('cache', im)

# History: paper with a clock
im, d = new(); page(d, 3, 1, 21, 28)
d.ellipse([12, 12, 30, 30], fill=K); d.ellipse([11, 11, 29, 29], fill=(255, 239, 156, 255), outline=K)
for p in ((20, 13), (20, 27), (13, 20), (27, 20)):
    d.point(p, fill=K); 
d.line([(20, 20), (20, 14)], fill=K, width=2); d.line([(20, 20), (25, 22)], fill=K, width=2)
save('history', im)

# zones
save('internet', Image.open(SHARE + '/paneless/cpl2/ico/intl-200-32.png').convert('RGBA'))
save('intranet', theme('network-server'))
for n, r in ((32, 28), (16, 14)):
    for name, col in (('trusted', GRN), ('restricted', (224, 0, 0, 255))):
        im, d = new(n); o = n // 16
        d.ellipse([o, o, o + r - 1 + (n > 16), o + r - 1 + (n > 16)], fill=(96, 96, 96, 255))          # shadow
        d.ellipse([0, 0, r - 1, r - 1], fill=col, outline=tuple(c * 5 // 8 for c in col[:3]) + (255,))
        if name == 'trusted':
            pts = [(8, 14), (12, 19), (20, 8)] if n == 32 else [(3, 7), (6, 10), (10, 4)]
            d.line(pts, fill=W, width=4 if n == 32 else 2)
        else:
            d.rectangle([5, 11, 22, 16] if n == 32 else [2, 5, 11, 8], fill=W)
        save(name, im)
save('internet', Image.open(SHARE + '/paneless/cpl2/ico/intl-200-16.png').convert('RGBA'))
save('intranet', theme('network-server', 16))

# Content: ratings (Web page and keys), certificate, personal information (paper and a head)
im = theme('text-html'); over(im, theme('dialog-password', 16), 15, 15); save('advisor', im)
im, d = new()
d.rectangle([1, 4, 30, 25], fill=K); d.rectangle([0, 3, 29, 24], fill=(0, 128, 96, 255), outline=K)
d.rectangle([3, 6, 26, 21], fill=W, outline=(192, 220, 192, 255))
d.line([(9, 9), (20, 9)], fill=NAVY); d.line([(6, 12), (23, 12)], fill=G); d.line([(6, 14), (23, 14)], fill=G); d.line([(6, 18), (13, 18)], fill=G)
d.polygon([(19, 22), (17, 30), (20, 28), (22, 31), (24, 28), (27, 30), (25, 22)], fill=(160, 0, 0, 255), outline=K)
d.ellipse([17, 15, 26, 24], fill=RED, outline=K); d.point((20, 18), fill=W); d.point((21, 18), fill=W)
save('certificate', im)
im, d = new(); page(d, 1, 1, 21, 28, True)
head = crop(theme('avatar-default')); over(im, crop(head.crop((head.width // 2 - 2, 0, head.width, head.height * 2 // 3))), 14, 11); save('person', im)

# Connections: globe, telephone; proxy
im, d = new(); over(im, Image.open(SHARE + '/paneless/cpl2/ico/intl-200-16.png').convert('RGBA'), 0, 0)
for x in range(17, 27, 2): d.point((x, 6), fill=RED)
for y in range(6, 11, 2): d.point((27, y), fill=RED)
over(im, theme('modem', 22), 10, 10); save('dialup', im)
im = theme('network-server'); over(im, Image.open(SHARE + '/paneless/cpl2/ico/intl-200-16.png').convert('RGBA'), 16, 16); save('proxy', im)

# Programs: paper with a program window
def window(d, x, y, w, h):
    d.rectangle([x + 1, y + 1, x + w, y + h], fill=K); d.rectangle([x, y, x + w - 1, y + h - 1], fill=W, outline=G)
    d.rectangle([x + 1, y + 1, x + w - 2, y + 4], fill=NAVY); d.point((x + w - 3, y + 2), fill=W); d.point((x + w - 5, y + 2), fill=W)
im, d = new(); page(d, 2, 1, 20, 27, True); window(d, 10, 12, 20, 17)
for i, c in enumerate(((255, 0, 0, 255), (0, 0, 255, 255), (0, 128, 0, 255), (128, 0, 128, 255), (0, 128, 128, 255), (255, 128, 0, 255))):
    x, y = 13 + (i % 3) * 5, 19 + (i // 3) * 5
    d.rectangle([x, y, x + 2, y + 2], fill=c)
save('programs', im)

# Colors: text and links
im, d = new(); window(d, 1, 3, 27, 24)
for y in range(10, 24, 3): d.line([(4, y), (16, y)], fill=K)
for i, c in enumerate(((255, 0, 0, 255), (0, 160, 0, 255), (0, 0, 255, 255))): d.rectangle([19, 10 + i * 5, 24, 13 + i * 5], fill=c, outline=K)
save('colors', im)
im, d = new(); window(d, 1, 3, 27, 24)
for y, c in ((10, (0, 0, 255, 255)), (15, (128, 0, 128, 255)), (20, (0, 0, 255, 255))):
    d.line([(4, y), (20, y)], fill=c); d.line([(4, y + 2), (20, y + 2)], fill=c)
d.polygon([(17, 14), (17, 27), (20, 24), (22, 29), (24, 28), (22, 23), (26, 23)], fill=W, outline=K)
save('links', im)

# Advanced tree, 16 px
save('g-access', theme('preferences-desktop-accessibility', 16))
save('g-browse', theme('text-html', 16))
im, d = new(16); page(d, 2, 0, 11, 15)
for y in (6, 8, 10, 12): d.line([(4, y), (10, y)], fill=NAVY)
save('g-http', im)
im, d = new(16); d.rectangle([0, 2, 15, 13], fill=K); d.rectangle([3, 3, 12, 12], fill=(0, 128, 128, 255))
for x in (1, 14):
    for y in range(3, 13, 2): d.point((x, y), fill=W)
d.ellipse([8, 4, 11, 7], fill=YEL); d.polygon([(3, 12), (6, 8), (9, 12)], fill=W)
save('g-media', im)
save('g-print', theme('printer', 16))
save('g-search', theme('edit-find', 16))
im, d = new(16); d.rectangle([3, 7, 12, 14], fill=(224, 192, 0, 255), outline=K); d.arc([4, 1, 11, 11], 180, 360, fill=K); d.arc([5, 2, 10, 11], 180, 360, fill=(224, 192, 0, 255)); d.line([(4, 5), (4, 7)], fill=K); d.line([(11, 5), (11, 7)], fill=K)
for y in (9, 11, 13): d.line([(5, y), (10, y)], fill=(160, 128, 0, 255))
save('g-security', im)
im, d = new(16); d.rectangle([3, 7, 10, 13], fill=W, outline=K); d.rectangle([10, 8, 13, 11], outline=K); d.line([(1, 15), (12, 15)], fill=K)
for x in (4, 7): d.line([(x, 1), (x + 1, 3), (x, 5)], fill=RED)
save('g-vm', im)
