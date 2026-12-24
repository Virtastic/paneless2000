#!/usr/bin/python3
"""measure.py shot.png [scale]: column/row map of the notification area at the right end of the taskbar, in Win2K pixels"""
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB')
S = int(sys.argv[2]) if len(sys.argv) > 2 else 1
if S > 1:
    im = im.resize((im.width // S, im.height // S), Image.NEAREST)
W, H = im.size
G, WH, BG = (128, 128, 128), (255, 255, 255), im.getpixel((W - 1, H - 2))
px = im.load()
top = H - 28
# left edge of the box: the column of ButtonShadow grey that runs down most of the box
left = next(x for x in range(W - 60, 0, -1) if sum(px[x, y] == G for y in range(top + 5, H - 4)) >= 17)
right = next(x for x in range(W - 1, 0, -1) if sum(px[x, y] == WH for y in range(top + 5, H - 4)) >= 17)
btop = next(y for y in range(top, H) if px[(left + right) // 2 + 20, y] == G)
bbot = next(y for y in range(H - 1, 0, -1) if px[right - 3, y] == WH)
runs, cur = [], None
for x in range(left + 1, right):
    on = any(px[x, y] != BG for y in range(btop + 1, bbot))
    if on and cur is None:
        cur = x
    if not on and cur is not None:
        runs.append((cur, x - 1)); cur = None
if cur is not None:
    runs.append((cur, right - 1))
# text = pure black runs near the end: join runs with gaps <= 5
txt = [r for r in runs if all(px[x, y] in (BG, (0, 0, 0)) for x in range(r[0], r[1] + 1) for y in range(btop + 1, bbot))]
rows = lambda a, b: [y for y in range(btop + 1, bbot) if any(px[x, y] != BG for x in range(a, b + 1))]
t0 = txt[-1][0]
for r in reversed(txt):
    if t0 - r[1] <= 6:
        t0 = r[0]
t1 = txt[-1][1]
ic = [r for r in runs if r[1] < t0]
print('%s: box x %d..%d (width %d, %d px from screen edge) y %d..%d' % (sys.argv[1].split('/')[-1], left - W, right - W, right - left + 1, W - 1 - right, btop - H, bbot - H))
print('   ink from box left: %s' % ' '.join('%d-%d' % (a - left, b - left) for a, b in ic))
if ic:
    r = rows(ic[0][0], ic[-1][1]); print('   icon rows from box top: %d..%d; last icon ink -> text %d px' % (r[0] - btop, r[-1] - btop, t0 - ic[-1][1] - 1))
r = rows(t0, t1); print('   text x %d..%d (width %d), text -> box edge %d px, rows from box top %d..%d' % (t0 - left, t1 - left, t1 - t0 + 1, right - t1 - 1, r[0] - btop, r[-1] - btop))
