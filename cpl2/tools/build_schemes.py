#!/usr/bin/env python3
"""Windows 2000 appearance schemes (HKCU\\Control Panel\\Appearance\\Schemes in HIVEDEF.INF from the
Win2K SP4 CD) -> schemes.json for the Display > Appearance tab.
usage: python3 -I build_schemes.py HIVEDEF.INF out.json"""
import json, re, struct, sys

t = open(sys.argv[1], encoding='latin-1').read()
strs = dict(re.findall(r'^(\w+)\s*=\s*"(.*)"', t, re.M))
COLORS = ['Scrollbar', 'Background', 'ActiveTitle', 'InactiveTitle', 'Menu', 'Window', 'WindowFrame', 'MenuText',
          'WindowText', 'TitleText', 'ActiveBorder', 'InactiveBorder', 'AppWorkspace', 'Hilight', 'HilightText',
          'ButtonFace', 'ButtonShadow', 'GrayText', 'ButtonText', 'InactiveTitleText', 'ButtonHilight',
          'ButtonDkShadow', 'ButtonLight', 'InfoText', 'InfoWindow', 'ButtonAlternateFace', 'HotTrackingColor',
          'GradientActiveTitle', 'GradientInactiveTitle']


def logfont(b, o):
    h, w, e, ori, weight = struct.unpack_from('<5i', b, o)
    italic = b[o + 20]
    face = b[o + 28:o + 92].decode('utf-16-le').split('\x00')[0]
    return {'face': face, 'height': h, 'weight': weight, 'italic': bool(italic)}


out = []
for m in re.finditer(r'HKCU,"Control Panel\\Appearance\\Schemes","%(\w+)%",0x00030001,((?:[^\n]*\\\n)*[^\n]*)', t):
    name = strs.get(m.group(1), m.group(1))
    hexes = re.findall(r'([0-9a-fA-F]{2})', m.group(2).replace('\\\n', ''))
    b = bytes(int(x, 16) for x in hexes)
    o = 4                                     # SHORT version + WORD pad
    ncm = struct.unpack_from('<6i', b, o)      # cbSize, border, scrollW, scrollH, captionW, captionH
    p = o + 24
    cap = logfont(b, p); p += 92
    smw, smh = struct.unpack_from('<2i', b, p); p += 8
    smcap = logfont(b, p); p += 92
    mw, mh = struct.unpack_from('<2i', b, p); p += 8
    menu = logfont(b, p); p += 92
    status = logfont(b, p); p += 92
    msg = logfont(b, p); p += 92
    icon = logfont(b, p); p += 92
    cols = []
    for i in range(len(COLORS)):
        if p + 4 > len(b):
            break
        r, g, bl, _ = b[p:p + 4]; p += 4
        cols.append('#%02x%02x%02x' % (r, g, bl))
    out.append({'name': name, 'border': ncm[1], 'scroll': ncm[2], 'caption_w': ncm[4], 'caption_h': ncm[5],
                'caption_font': cap, 'smcaption_h': smh, 'smcaption_font': smcap, 'menu_h': mh, 'menu_font': menu,
                'status_font': status, 'message_font': msg, 'icon_font': icon,
                'colors': dict(zip(COLORS, cols))})
out.sort(key=lambda s: s['name'].lower())
json.dump(out, open(sys.argv[2], 'w'), indent=1)
print(len(out), [s['name'] for s in out])
