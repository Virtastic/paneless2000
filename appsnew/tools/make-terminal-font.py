#!/usr/bin/env python3
"""make-terminal-font.py EXPDIR ROOTFS: the "Terminal" 6x8 strike of dosapp.fon (what HyperTerminal of Windows 2000 uses by default:
checked against a real screenshot) as a pixel TrueType font, code page 437 -> Unicode. Needs fontTools."""
import importlib.util, os, sys
EXP, ROOT = sys.argv[1:3]
P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.argv = ['x']
sp = importlib.util.spec_from_file_location('m', os.path.join(P, 'cmd/tools/make-mssansserif.py'))
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
g = next(f[4] for f in map(m.parse_fnt, m.fnt_resources(open(os.path.join(EXP, 'dosapp.fon'), 'rb').read())) if f[3] == 8 and f[4][65][0] == 6)
U = 100
LOW = '\0☺☻♥♦♣♠•◘○◙♂♀♪♫☼►◄↕‼¶§▬↨↑↓→←∟↔▲▼'
order, cmap, out, met = ['.notdef'], {}, {'.notdef': TTGlyphPen(None).glyph()}, {'.notdef': (6 * U, 0)}
for code, (w, rows) in sorted(kv for kv in g.items() if kv[0] < 256):
    u = ord(LOW[code]) if code < 32 else 0x2302 if code == 127 else ord(bytes([code]).decode('cp437'))
    if not u: continue
    pen = TTGlyphPen(None); lo = 99
    for y, r in enumerate(rows):
        x = 0
        while x < w:
            s = x
            while x < w and r[x]: x += 1
            if x > s:
                t = (7 - y) * U; lo = min(lo, s)
                pen.moveTo((s * U, t)); pen.lineTo((x * U, t)); pen.lineTo((x * U, t - U)); pen.lineTo((s * U, t - U)); pen.closePath()
            x += 1
    n = 'u%04X' % u
    order.append(n); cmap[u] = n; out[n] = pen.glyph(); met[n] = (6 * U, (0 if lo == 99 else lo) * U)
fb = FontBuilder(8 * U, isTTF=True)
fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(out); fb.setupHorizontalMetrics(met)
fb.setupHorizontalHeader(ascent=7 * U, descent=-U)
N = 'Terminal'
fb.setupNameTable({'familyName': N, 'styleName': 'Regular', 'uniqueFontIdentifier': N, 'fullName': N, 'psName': 'Terminal', 'version': 'Version 1.0'})
fb.setupOS2(sTypoAscender=7 * U, sTypoDescender=-U, sTypoLineGap=0, usWinAscent=7 * U, usWinDescent=U, xAvgCharWidth=6 * U)
fb.setupPost(isFixedPitch=1)
fb.font['OS/2'].panose.bProportion = 9
fb.save(os.path.join(ROOT, 'usr/share/fonts/truetype/paneless/PANELESS-Terminal6x8.ttf'))
