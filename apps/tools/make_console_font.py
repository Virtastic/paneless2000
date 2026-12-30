#!/usr/bin/env python3
"""Build "PANELESS Console": DejaVu Sans Mono with Lucida Console's vertical metrics
(ascent 0.789 em, descent 0.211 em, no line gap), so Notepad shows 13 px lines at 10 pt / 96 dpi
like Windows 2000 instead of DejaVu's 17 px. Glyphs are unchanged; the font is renamed as the
Bitstream Vera / DejaVu licence requires for modified versions.

usage: python -I make_console_font.py <dir with DejaVuSansMono*.ttf> <out dir>   (needs fontTools)
"""
import os, sys
from fontTools.ttLib import TTFont

SRC, OUT = sys.argv[1:3]
os.makedirs(OUT, exist_ok=True)
for style, fn in (('Regular', 'DejaVuSansMono.ttf'), ('Bold', 'DejaVuSansMono-Bold.ttf')):
    f = TTFont(os.path.join(SRC, fn))
    upm = f['head'].unitsPerEm
    asc, desc = round(upm * 0.789), round(upm * 0.211)
    f['hhea'].ascent, f['hhea'].descent, f['hhea'].lineGap = asc, -desc, 0
    os2 = f['OS/2']
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = asc, -desc, 0
    os2.usWinAscent, os2.usWinDescent = asc, desc
    family, full = 'PANELESS Console', 'PANELESS Console' + ('' if style == 'Regular' else ' Bold')
    ps = 'PANELESSConsole-' + style
    name = f['name']
    for rec in list(name.names):
        if rec.nameID in (1, 3, 4, 6, 16, 17, 21, 22):
            name.removeNames(nameID=rec.nameID)
    for nid, val in ((1, family), (2, style), (3, ps + ';paneless'), (4, full), (6, ps)):
        name.setName(val, nid, 3, 1, 0x409)
        name.setName(val, nid, 1, 0, 0)
    name.setName('Based on DejaVu Sans Mono (Bitstream Vera licence); vertical metrics changed for PANELESS.',
                 10, 3, 1, 0x409)
    out = os.path.join(OUT, 'PANELESSConsole-%s.ttf' % style)
    f.save(out)
    print(out)
