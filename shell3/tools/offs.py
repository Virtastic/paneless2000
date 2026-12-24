"""offs.py <ours> <real> x0,y0,x1,y1 ...: best (dx,dy) that maps each region of ours onto the real shot, and px left over"""
import sys
from PIL import Image
a = Image.open(sys.argv[1]).convert('RGB'); b = Image.open(sys.argv[2]).convert('RGB')
for r in sys.argv[3:]:
    x0, y0, x1, y1 = map(int, r.split(',')); best = []
    for dx in range(-4, 5):
        for dy in range(-4, 5):
            n = 0
            for y in range(y0, y1):
                for x in range(x0, x1):
                    if not (0 <= x + dx < b.width and 0 <= y + dy < b.height): n += 1; continue
                    p, q = a.getpixel((x, y)), b.getpixel((x + dx, y + dy))
                    n += max(abs(p[k] - q[k]) for k in range(3)) > 16
            best.append((n, abs(dx) + abs(dy), dx, dy))
    n, _, dx, dy = min(best); same = next(t[0] for t in best if t[2] == t[3] == 0)
    print(r, 'best offset', (dx, dy), 'leaves', n, 'px; at 0,0:', same)
