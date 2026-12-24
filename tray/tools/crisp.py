"""crisp.py shot.png: at 2x, is every icon in the tray an exact doubling of its 16 px art?"""
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB'); W, H = im.size
x0 = int(sys.argv[2]) if len(sys.argv) > 2 else W - 2 * 204 + 8
n = int(sys.argv[3]) if len(sys.argv) > 3 else 7
for i in range(n):
    c = im.crop((x0 + 36 * i, H - 42, x0 + 36 * i + 32, H - 10))
    d = c.resize((16, 16), Image.NEAREST).resize((32, 32), Image.NEAREST)
    bad = sum(a != b for a, b in zip(c.getdata(), d.getdata()))
    print('icon %d: %s' % (i + 1, 'exact' if not bad else '%d pixels differ' % bad), 'colours', len(set(c.getdata())))
