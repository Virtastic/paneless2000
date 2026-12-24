"""compare-template.py OUT PICTURE DIALOG_xxx.txt [FONT] : the dialog template from the Windows 2000 CD, drawn to scale
(1 unit = 1.5 x 1.625 pixels, MS Shell Dlg 8), next to our screenshot. A layout check, not a photo of Windows."""
import re, sys
from PIL import Image, ImageDraw, ImageFont
out, pic, tpl = sys.argv[1:4]
font = ImageFont.truetype(sys.argv[4], 11) if len(sys.argv) > 4 else ImageFont.load_default()
L = open(tpl, encoding='utf-8', errors='replace').read().split('\n')
m = re.search(r'(-?\d+),(-?\d+) (\d+)x(\d+).*?title=\'(.*?)\' font', L[0])
W, H = round(int(m[3]) * 1.5), round(int(m[4]) * 1.625)
ours = Image.open(pic).convert('RGB')
im = Image.new('RGB', (W + 6 + 20 + ours.width + 20, max(H + 25, ours.height) + 40), (255, 255, 255))
d = ImageDraw.Draw(im)
d.text((10, 6), 'Windows 2000 CD: template, to scale (%d x %d)' % (W, H), fill=(0, 0, 0), font=font)
d.text((W + 36, 6), 'ours', fill=(0, 0, 0), font=font)
x0, y0 = 13, 24 + 22
d.rectangle((10, 24, 10 + W + 5, 24 + H + 24), fill=(212, 208, 200), outline=(0, 0, 0))
d.rectangle((13, 27, 13 + W - 1, 44), fill=(10, 36, 106))
d.text((17, 29), m[5], fill=(255, 255, 255), font=font)
for l in L[1:]:
    m = re.match(r"\s+(\S+)\s+id=\S+\s+(-?\d+),\s*(-?\d+)\s+(\d+)x(\d+)\s+style=(\w+)\s+ex=\w+ '(.*)'", l)
    if not m:
        continue
    x, y, w, h = round(int(m[2]) * 1.5), round(int(m[3]) * 1.625), max(1, round(int(m[4]) * 1.5)), max(1, round(int(m[5]) * 1.625))
    if m[1] != 'STATIC' or not m[7]:
        d.rectangle((x0 + x, y0 + y, x0 + x + w - 1, y0 + y + h - 1), outline=(96, 96, 96), fill=(255, 255, 255) if m[1] in ('EDIT', 'LISTBOX') else None)
    t, line, k = m[7].replace('&', '').replace('\\n', ' '), '', 0
    for word in t.split(' '):
        if d.textlength(line + word, font=font) > max(w, 20) and line:
            d.text((x0 + x + 2, y0 + y + 13 * k), line, fill=(0, 0, 0), font=font); line = ''; k += 1
        line += word + ' '
    d.text((x0 + x + 2, y0 + y + 13 * k + (4 if m[1] == 'BUTTON' and h > 18 else 0)), line, fill=(0, 0, 0), font=font)
im.paste(ours, (W + 36, 24))
im.save(out)
