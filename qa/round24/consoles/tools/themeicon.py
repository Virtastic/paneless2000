#!/usr/bin/env python3
"""themeicon.py FILE GROUP NAME THEMEDIR [ADMINDIR]: an icon of a CD file for the Win2K icon theme (16 22 24 32 48 and @2), and for the consoles' own folder (16, 32 and @2).
The drawing with the most colours of each size; a size that is not there comes from the next one, 22 and 24 px have the 16 px drawing in their middle."""
import io, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../round10/look/tools'))
import dlgs
from PIL import Image
d = open(sys.argv[1], 'rb').read(); ic = {str(i): m for i, m in dlgs.res(d, 3)}; best = {}
for i, m in dlgs.res(d, 14):
    if str(i) != sys.argv[2]: continue
    for k in range(struct.unpack_from('<H', m, 4)[0]):
        w, h, c, _, pl, bpp, n, rid = struct.unpack_from('<BBBBHHIH', m, 6 + 14 * k)
        if w not in best or bpp > best[w][0]:
            data = ic[str(rid)]
            best[w] = (bpp, Image.open(io.BytesIO(struct.pack('<HHH', 0, 1, 1) + struct.pack('<BBBBHHII', w, h, c, 0, pl, bpp, len(data), 22) + data)).convert('RGBA'))
def drawing(s):
    if s in best: return best[s][1]
    if s in (22, 24):
        im = Image.new('RGBA', (s, s)); im.paste(drawing(16), ((s - 16) // 2,) * 2); return im
    if s == 48:
        im = Image.new('RGBA', (48, 48)); im.paste(drawing(32), (8, 8)); return im
    return best[32][1].resize((16, 16), Image.LANCZOS)
name, theme = sys.argv[3], sys.argv[4]
def save(im, path):
    os.makedirs(os.path.dirname(path), exist_ok=True); im.save(path)
for s in (16, 22, 24, 32, 48):
    im = drawing(s)
    if theme != '-':
        save(im, '%s/%dx%d/apps/%s.png' % (theme, s, s, name)); save(im.resize((2 * s, 2 * s), 0), '%s/%dx%d@2/apps/%s.png' % (theme, s, s, name))
    if len(sys.argv) > 5 and s in (16, 32):
        save(im, '%s/%d/%s.png' % (sys.argv[5], s, name)); save(im.resize((2 * s, 2 * s), 0), '%s/%d@2/%s.png' % (sys.argv[5], s, name))
print(name, sorted((w, b) for w, (b, _) in best.items()))
