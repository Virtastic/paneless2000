"""make_symbols.py GLYPH100.TTF MMCNDMGR.STR OUTDIR: the task symbols of mmc's taskpads as pictures (32 pixels and doubled resolution), and symbols.tsv with the CD's names.
GLYPH100.TTF is an HTML resource of mmc.exe, the names are strings 35008-35267 of mmcndmgr.dll (one `S number 'text'` a line)."""
import ast, os, re, sys
from PIL import Image, ImageDraw, ImageFont
font, strings, out = sys.argv[1:]
st = dict((int(m[1]), ast.literal_eval(m[2]).strip()) for m in re.finditer(r"^S (\d+) (.*)$", open(strings).read(), re.M))
SINGLE = {35186, 35240}                                   # names without a second meaning, like the product symbols
names, k = [], 35008
while k < 35268:
    if k not in st:
        k += 1; continue
    if 'product symbol' in st[k] or st[k] == 'MMC symbol' or k in SINGLE:
        names.append((k, st[k], '')); k += 1
    else:
        names.append((k, st[k], st.get(k + 1, ''))); k += 2
start = {35008: 0x21, 35132: 0x60, 35146: 0x67, 35166: 0x72, 35187: 0x7e, 35248: 0xa1}      # where the font has unused places
code, rows = 0, []
for k, a, b in names:
    code = start.get(k, code + 1); rows.append((code, a.replace('Stetup', 'Setup'), b))
os.makedirs(out + '/32', exist_ok=True); os.makedirs(out + '/32@2', exist_ok=True); tsv = []
for c, a, b in rows:
    if c in (0x61, 0x62, 0x63):                           # the font has only the "under construction" picture there
        continue
    ch = chr(c)
    if 0x80 <= c < 0xa0:
        try: ch = bytes([c]).decode('cp1252')
        except UnicodeDecodeError: pass
    for d, n in (('32', 32), ('32@2', 64)):
        f = ImageFont.truetype(font, n); im = Image.new('1', (n, n), 0); g = ImageDraw.Draw(im); g.fontmode = '1'
        x0, y0, x1, y1 = g.textbbox((0, 0), ch, font=f); g.text(((n - x1 + x0) // 2 - x0, (n - y1 + y0) // 2 - y0), ch, font=f, fill=1)
        rgba = Image.new('RGBA', (n, n), (0, 0, 0, 0)); rgba.paste((0, 0, 0, 255), mask=im); rgba.save('%s/%s/%02x.png' % (out, d, c), optimize=True)
    tsv.append('%02x\t%s\t%s' % (c, a, b))
open(out + '/symbols.tsv', 'w').write('\n'.join(tsv) + '\n'); print(len(tsv), 'symbols')
