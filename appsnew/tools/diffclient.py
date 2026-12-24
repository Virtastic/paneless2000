"""diffclient.py OURS REAL x0 y0 x1 y1 OUT: compare our capture with a real one inside a box (coordinates of the real capture),
print the number of different pixels and write real | ours | difference, enlarged 3x."""
import sys
from PIL import Image
a = Image.open(sys.argv[1]).convert('RGB'); b = Image.open(sys.argv[2]).convert('RGB')
x0, y0, x1, y1 = map(int, sys.argv[3:7]); dx, dy = (int(v) for v in (sys.argv[8:10] or (0, 0)))
A = a.crop((x0 + dx, y0 + dy, x1 + dx, y1 + dy)); B = b.crop((x0, y0, x1, y1)); D = Image.new('RGB', B.size, 'white'); n = 0; rows = {}
for y in range(B.height):
    for x in range(B.width):
        if A.getpixel((x, y)) != B.getpixel((x, y)):
            n += 1; D.putpixel((x, y), (255, 0, 0)); rows.setdefault(y + y0, []).append(x + x0)
print('different pixels:', n, 'of', B.width * B.height)
for y in list(rows)[:60]: print(y, rows[y][:24])
o = Image.new('RGB', (B.width * 3 + 20, B.height), 'black')
for i, im in enumerate((B, A, D)): o.paste(im, (i * (B.width + 10), 0))
o.resize((o.width * 3, o.height * 3), 0).save(sys.argv[7])
