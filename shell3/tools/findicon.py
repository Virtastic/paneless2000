"""find the 32x32 icon that matches a screenshot region: findicon.py <shot> x y <dir>..."""
import glob, os, sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB'); x0, y0 = int(sys.argv[2]), int(sys.argv[3]); face = (212, 208, 200)
res = []
for d in sys.argv[4:]:
    for f in glob.glob(d + '/**/*', recursive=True):
        if not f.lower().endswith(('.ico', '.png')): continue
        try:
            ic = Image.open(f)
            if f.lower().endswith('.ico'):
                if (32, 32) not in ic.info.get('sizes', ()): continue
                ic.size = (32, 32); ic.load()
            if ic.size != (32, 32): continue
            a = Image.new('RGBA', (32, 32), face + (255,)); a.alpha_composite(ic.convert('RGBA')); a = a.convert('RGB')
        except Exception: continue
        pa = list(a.getdata())
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                pb = list(im.crop((x0 + dx, y0 + dy, x0 + dx + 32, y0 + dy + 32)).getdata())
                n = sum(1 for p, q in zip(pa, pb) if max(abs(p[i] - q[i]) for i in range(3)) > 8)
                res.append((n, dx, dy, f))
res.sort(); [print(*r) for r in res[:6]]
