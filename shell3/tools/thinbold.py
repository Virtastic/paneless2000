#!/usr/bin/env python3
"""thinbold.py: bold faces of the shipped CD fonts that FreeType draws (hinted, black and white) no heavier than the regular
face.  Prints ink(bold)/ink(regular) for 10-16 px; about 1.6 is normal, below 1.3 the stems have collapsed to 1 px."""
import os
from PIL import Image, ImageDraw, ImageFont
P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = {f.lower(): os.path.join(d, f) for d in (P + '/iefonts/rootfs/usr/share/fonts/truetype/paneless-win2k',
     P + '/office/rootfs/usr/share/fonts/truetype/paneless-win2k') if os.path.isdir(d) for f in os.listdir(d)}
def ink(f, px):
    g = Image.new('L', (900, 60)); d = ImageDraw.Draw(g); d.fontmode = '1'
    d.text((2, 5), 'Search Results Control Panel abcdefghijklm', 255, ImageFont.truetype(f, px)); return sum(g.histogram()[128:])
for b, r in (('verdanab', 'verdana'), ('verdanaz', 'verdanai'), ('georgiab', 'georgia'), ('georgiaz', 'georgiai'), ('trebucbd', 'trebuc'),
             ('trebucbi', 'trebucit'), ('arialbd', 'arial'), ('arialbi', 'ariali'), ('timesbd', 'times'), ('timesbi', 'timesi'),
             ('courbd', 'cour'), ('courbi', 'couri'), ('comicbd', 'comic'), ('palab', 'pala'), ('palabi', 'palai')):
    if b + '.ttf' in D and r + '.ttf' in D:
        print('%-9s' % b, '  '.join('%d:%.2f' % (p, ink(D[b + '.ttf'], p) / ink(D[r + '.ttf'], p)) for p in range(10, 17)))
