"""edges.py <img> x|y pos from to: run-length colours along one line"""
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB'); ax = sys.argv[2]; p, a, b = map(int, sys.argv[3:6])
N = {(255,255,255): 'W', (0,0,0): 'K', (128,128,128): 'g', (64,64,64): 'd', (212,208,200): 'f'}
out = []; last = None
for i in range(a, b):
    c = im.getpixel((i, p) if ax == 'x' else (p, i))
    if c != last: out.append('%d:%s' % (i, N.get(c, '%02x%02x%02x' % c))); last = c
print(' '.join(out))
