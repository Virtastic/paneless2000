"""sidebyside.py mine.png ref.png out.png [x0 y0 x1 y1 crop of mine] [scale]"""
import sys
from PIL import Image
m = Image.open(sys.argv[1]).convert("RGB")
r = Image.open(sys.argv[2]).convert("RGB")
if len(sys.argv) > 7:
    m = m.crop(tuple(int(v) for v in sys.argv[4:8]))
k = int(sys.argv[8]) if len(sys.argv) > 8 else 2
out = Image.new("RGB", (r.width + m.width + 8, max(r.height, m.height)), (255, 0, 255))
out.paste(r, (0, 0)); out.paste(m, (r.width + 8, 0))
out.resize((out.width * k, out.height * k), Image.NEAREST).save(sys.argv[3])
