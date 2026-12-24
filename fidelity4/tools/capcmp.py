import sys
from PIL import Image
a = Image.open(sys.argv[1]).convert('RGB'); b = Image.open(sys.argv[2]).convert('RGB')
y0, y1 = int(sys.argv[3]), int(sys.argv[4])
W = min(a.size[0], b.size[0])
for y in range(y0, y1 + 1):
    diffs = [x for x in range(W) if max(abs(p - q) for p, q in zip(a.getpixel((x, y)), b.getpixel((x, y)))) > 3]
    print(y, len(diffs), diffs[:6], diffs[-6:])
