import sys
from PIL import Image, ImageDraw
out, ours, ref = sys.argv[1:4]
crop = tuple(map(int, sys.argv[4].split(','))) if len(sys.argv) > 4 and sys.argv[4] else None
scale = int(sys.argv[5]) if len(sys.argv) > 5 else 1
a = Image.open(ours).convert('RGB'); b = Image.open(ref).convert('RGB')
if crop: b = b.crop(crop)
H = max(a.height, b.height) + 16; W = a.width + b.width + 30
im = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(im)
d.text((4, 2), 'OURS (PANELESS)', fill='black'); d.text((a.width + 26, 2), 'REAL Windows 2000 / reference', fill='black')
im.paste(a, (0, 16)); im.paste(b, (a.width + 30, 16))
if scale > 1: im = im.resize((W * scale, H * scale), Image.NEAREST)
im.save(out); print(out, im.size)
