#!/usr/bin/python3
"""compare.py MEASURED.txt: compare-*.png from refs/ and screenshots/s1-*.png. Pages without a picture get an outline of the original's
control positions (left), drawn at the same scale as ours (right)."""
import os, re, sys, ast
from PIL import Image, ImageDraw, ImageFont
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = lambda n, b=False: ImageFont.truetype('/usr/share/fonts/TTF/DejaVuSans%s.ttf' % ('-Bold' if b else ''), n)
def panel(pairs, out, note=''):
    w = sum(i.width for _, i in pairs) + 20 * (len(pairs) + 1); h = max(i.height for _, i in pairs) + (62 if note else 44)
    c = Image.new('RGB', (w, h), 'white'); d = ImageDraw.Draw(c); x = 20
    for t, i in pairs:
        d.text((x, 10), t, 'black', F(12, True)); c.paste(i, (x, 32)); x += i.width + 20
    if note: d.text((20, h - 20), note, '#444', F(11))
    c.save(os.path.join(H, out)); print(out, c.size)
def shot(n): return Image.open(H + '/screenshots/s1-%s.png' % n).convert('RGB')
def ref(n, w):
    i = Image.open(H + '/refs/' + n).convert('RGB'); return i.resize((w, round(i.height * w / i.width)), Image.LANCZOS)
def outline(name):
    s = open(sys.argv[1]).read(); m = re.search(r"=== DIALOG \d+ \((\d+), (\d+)\) '%s'.*?\n(.*?)(?==== )" % name, s, re.S)
    k = lambda x, y: (12 + round(x * 1.5), 52 + round(y * 1.625))
    im = Image.new('RGB', (404, 448), '#f4f4f4'); d = ImageDraw.Draw(im); f = F(9)
    d.text((12, 8), 'Outline of the original page "%s"' % name, '#000', F(10, True)); d.text((12, 24), '(control positions, not a screenshot)', '#666', F(9))
    d.rectangle(k(0, 0) + k(int(m[1]), int(m[2])), outline='#999')
    for l in m[3].splitlines():
        g = re.match(r'\s+(\S+)\s+(-?\d+)\s+(-?\d+),\s*(-?\d+)\s+(\d+)x(\d+)\s+([0-9a-f]+) (.*)', l)
        if not g or g[1] == 'NativeFontCtl': continue
        x, y, w, h, st = int(g[3]), int(g[4]), int(g[5]), int(g[6]), int(g[7], 16); t = ast.literal_eval(g[8]).replace('&', '')
        if g[1] == 'COMBOBOX': h = 12
        grp = g[1] == 'BUTTON' and st & 15 == 7
        d.rectangle(k(x, y) + k(x + w, y + h), outline='#c00' if grp else '#06c' if g[1] != 'STATIC' else '#9b9')
        lines, cur = [], ''
        for word in t.split():
            if d.textlength(cur + word, f) > w * 1.5 - 4 and cur: lines.append(cur); cur = ''
            cur += word + ' '
        a, b = k(x, y)
        d.multiline_text((a + (6 if grp else 3), b - (6 if grp else -1)), '\n'.join(lines + [cur]), '#000', f, spacing=1)
    return im
L, R = 'Original', 'Ours (scale 1)'
B = 'Reference: Internet Explorer 5 Resource Kit (IE 5.0, black and white, enlarged). '
panel([(L, ref('security.gif', 404)), (R, shot('security'))], 'compare-security.png', B + 'The level texts differ on purpose: the levels have no effect here.')
panel([(L, ref('connections.gif', 404)), (R, shot('connections'))], 'compare-connections.png', B + 'Windows 2000 words some labels differently.')
panel([(L, ref('advanced-top.gif', 404)), (R, shot('advanced'))], 'compare-advanced.png', B + 'The list is that of 5.01.')
for n in ('General', 'Content', 'Programs'):
    panel([(L + ': layout', outline(n)), (R, shot(n.lower()))], 'compare-%s.png' % n.lower(), 'No picture of this tab was found. Left: measured control positions of the original.')
panel([(L, ref('autocomplete.gif', 320)), (R, shot('autocomplete'))], 'compare-autocomplete.png', B)
panel([(L, ref('colors.gif', 392)), (R, shot('colors'))], 'compare-colors.png', B)
panel([(L, ref('accessibility.gif', 345)), (R, shot('accessibility'))], 'compare-accessibility.png', B)
