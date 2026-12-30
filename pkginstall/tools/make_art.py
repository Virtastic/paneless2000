"""Build pkginstall art (run on the build host with Pillow):
  watermark.png / watermark@2.png  164x314 Setup Wizard watermark, drawn natively at 1x and 2x in the
      style of Win2K's own wizard watermarks (dark navy, big lighter-navy CD + floppy silhouettes,
      subject emblem in a white frame at the upper right). Emblem = appwiz.cpl icon 1502 (original).
  shell32-194-32.png (in cpl2 ico dir) / @2            shell32.dll icon 194 (Run As Other User), @2 nearest-neighbour.
usage: python3 make_art.py <project-root> <shell32 GROUP_ICON_194.ico or ''>"""
import os, sys
from PIL import Image, ImageDraw
root, ico = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else '')
OUT = os.path.join(root, 'pkginstall/rootfs/usr/share/paneless/pkginstall')
CPL2 = os.path.join(root, 'cpl2/rootfs/usr/share/paneless/cpl2')
os.makedirs(OUT, exist_ok=True)
BG, FG = (3, 2, 64, 255), (2, 1, 128, 255)

def watermark(k):
    w, h = 164 * k, 314 * k
    im = Image.new('RGBA', (w, h), BG)
    d = ImageDraw.Draw(im)
    # CD: thick ring + hub ring, lower left, partly off-canvas
    cx, cy, R = 60 * k, 236 * k, 92 * k
    d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=FG, width=16 * k)
    r2 = 30 * k
    d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=FG, width=10 * k)
    # floppy disk outline, upper middle, tilted look via offset shutter
    fx, fy, fs = 22 * k, 92 * k, 74 * k
    d.rectangle((fx, fy, fx + fs, fy + fs), outline=FG, width=8 * k)
    d.rectangle((fx + 18 * k, fy, fx + fs - 14 * k, fy + 24 * k), outline=FG, width=6 * k)
    d.rectangle((fx + 14 * k, fy + 40 * k, fx + fs - 14 * k, fy + fs), outline=FG, width=6 * k)
    # emblem: white frame, original appwiz icon
    ex, ey, es = 92 * k, 22 * k, 52 * k
    d.rectangle((ex, ey, ex + es - 1, ey + es - 1), fill=(255, 255, 255, 255))
    d.rectangle((ex + 2 * k, ey + 2 * k, ex + es - 1 - 2 * k, ey + es - 1 - 2 * k), outline=(0, 0, 128, 255), width=k)
    icon = Image.open(os.path.join(CPL2, 'ico', 'appwiz-1502-32%s.png' % ('@2' if k == 2 else ''))).convert('RGBA')
    im.alpha_composite(icon, (ex + (es - icon.width) // 2, ey + (es - icon.height) // 2))
    return im

watermark(1).save(os.path.join(OUT, 'watermark.png'))
watermark(2).save(os.path.join(OUT, 'watermark@2.png'))
if ico and os.path.exists(ico):
    im = Image.open(ico); im.size = (32, 32); im = im.convert('RGBA')
    ICO = os.path.join(root, 'pkginstall/rootfs/usr/share/paneless/cpl2/ico'); os.makedirs(ICO, exist_ok=True)
    im.save(os.path.join(ICO, 'shell32-194-32.png'))
    im.resize((64, 64), Image.NEAREST).save(os.path.join(ICO, 'shell32-194-32@2.png'))
print('ok', OUT)
