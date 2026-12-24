"""compare.py NAME REF[,X,Y,W,H] SHOT X,Y,W,H [REF SHOT BOX...]   writes toolsreal/compare-NAME.png: real Windows 2000 left, ours right"""
import sys, os
from PIL import Image, ImageDraw
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T = os.path.dirname(B)
rows, a = [], sys.argv[2:]
while a:
    r, s, b, a = a[0].split(','), a[1], [int(v) for v in a[2].split(',')], a[3:]
    x = Image.open(os.path.join(T, r[0])).convert('RGB')
    if len(r) > 1: x = x.crop((int(r[1]), int(r[2]), int(r[1]) + int(r[3]), int(r[2]) + int(r[4])))
    y = Image.open('%s/work/shots/%s.png' % (B, s)).convert('RGB').crop((b[0], b[1], b[0] + b[2], b[1] + b[3])); rows.append((x, y))
w = max(x.width for x, _ in rows); W = w + 12 + max(y.width for _, y in rows); H = sum(max(x.height, y.height) + 24 for x, y in rows)
o = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(o); t = 0
for x, y in rows:
    d.text((2, t + 5), 'real Windows 2000', 'black'); d.text((w + 14, t + 5), 'ours', 'black')
    o.paste(x, (0, t + 22)); o.paste(y, (w + 12, t + 22)); t += max(x.height, y.height) + 24
o.save('%s/compare-%s.png' % (B, sys.argv[1])); print(o.size)
