"""sidebyside.py OUT LABEL=PICTURE[@WIDTH]... : pictures next to each other with a line above each; @WIDTH scales a reduced figure back"""
import sys
from PIL import Image, ImageDraw
P = []
for a in sys.argv[2:]:
    lab, f = a.split('=', 1); f, _, w = f.partition('@'); i = Image.open(f).convert('RGB')
    if w: i = i.resize((int(w), round(i.height * int(w) / i.width)), Image.LANCZOS)
    P.append((lab, i))
o = Image.new('RGB', (sum(i.width + 16 for _, i in P) + 8, max(i.height for _, i in P) + 30), 'white'); d = ImageDraw.Draw(o); x = 8
for lab, i in P:
    d.text((x, 6), '%s  %dx%d' % (lab, i.width, i.height), fill='black'); o.paste(i, (x, 22)); x += i.width + 16
o.save(sys.argv[1])
