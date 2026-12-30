# usage: cmp.py out.png ours.png [x0,y0,x1,y1|-] ref.png [x0,y0,x1,y1|-] [scale]
import sys
from PIL import Image, ImageDraw
out, a, ab, b, bb = sys.argv[1:6]; s = int(sys.argv[6]) if len(sys.argv) > 6 else 1
def ld(p, box):
    im = Image.open(p).convert('RGB')
    if box != '-': im = im.crop(tuple(int(v) for v in box.split(',')))
    return im.resize((im.width*s, im.height*s), Image.NEAREST)
A, B = ld(a, ab), ld(b, bb)
W = Image.new('RGB', (A.width + B.width + 30, max(A.height, B.height) + 20), (255, 0, 255))
W.paste(A, (10, 15)); W.paste(B, (A.width + 20, 15))
d = ImageDraw.Draw(W); d.text((10, 2), 'PANELESS (ours)', fill='black'); d.text((A.width + 20, 2), 'Windows 2000 (ref)', fill='black')
W.save(out); print(out, W.size)
