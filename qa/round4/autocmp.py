# autocmp.py OUT ours.png ref.png [ref2.png...] : crop the window(s) off the desktop and put refs beside
import sys
from PIL import Image, ImageChops, ImageDraw
out, ours, refs = sys.argv[1], sys.argv[2], sys.argv[3:]
im = Image.open(ours).convert('RGB')
W, H = im.size
bg = Image.new('RGB', im.size, im.getpixel((W - 5, 5)))
diff = ImageChops.difference(im, bg).convert('L').point(lambda v: 255 if v > 8 else 0)
diff.paste(0, (0, 0, 100, H)); diff.paste(0, (0, H - 30, W, H))
box = diff.getbbox() or (0, 0, W, H)
A = im.crop(box)
R = [Image.open(r).convert('RGB') for r in refs]
w = A.width + sum(r.width + 10 for r in R) + 20
h = max([A.height] + [r.height for r in R]) + 20
C = Image.new('RGB', (w, h), (255, 0, 255)); C.paste(A, (10, 15)); x = A.width + 20
d = ImageDraw.Draw(C); d.text((10, 2), 'PANELESS (ours)', fill='black')
for r, n in zip(R, refs):
    C.paste(r, (x, 15)); d.text((x, 2), 'Windows 2000 (ref) ' + n.split('/')[-1], fill='black'); x += r.width + 10
C.save(out); print(out, C.size, box)
