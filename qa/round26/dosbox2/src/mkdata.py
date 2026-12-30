#!/usr/bin/python3 -I
"""mkdata.py EN.LNG FOLDER: makes keys.map, words.lng, and the icon files (msdos.1, msdos.2 for the window, PNG for the icon theme)

EN.LNG: written by dosbox-x itself (config -wl en.lng). Needs python3-gi with GdkPixbuf for the PNG files."""
import os
import re
import struct
import sys
src, out = sys.argv[1:3]
# ---- the keyboard: every key is that key, and nothing else (the emulator's own key combinations are left out)
N = {**{'f%d' % i: 57 + i for i in range(1, 13)}, **{str(i): 29 + i for i in range(1, 10)}, '0': 39, **{chr(97 + i): 4 + i for i in range(26)},
     'space': 44, 'esc': 41, 'equals': 46, 'grave': 53, 'tab': 43, 'enter': 40, 'bspace': 42, 'lbracket': 47, 'rbracket': 48, 'minus': 45, 'capslock': 57,
     'semicolon': 51, 'quote': 52, 'backslash': 49, 'lshift': 225, 'rshift': 229, 'lalt': 226, 'ralt': 230, 'lctrl': 224, 'rctrl': 228, 'comma': 54, 'period': 55,
     'slash': 56, 'printscreen': 70, 'scrolllock': 71, 'pause': 72, 'pagedown': 78, 'pageup': 75, 'insert': 73, 'home': 74, 'delete': 76, 'end': 77, 'up': 82,
     'left': 80, 'down': 81, 'right': 79, **{'kp_%d' % i: 88 + i for i in range(1, 10)}, 'kp_0': 98, 'numlock': 83, 'kp_divide': 84, 'kp_multiply': 85,
     'kp_minus': 86, 'kp_plus': 87, 'kp_period': 99, 'kp_enter': 88, 'lessthan': 100}
with open(os.path.join(out, 'keys.map'), 'w') as f:
    f.writelines('key_%s "key %d"\n' % x for x in N.items())
# ---- the emulator's texts, where they say its name
t = open(src, encoding='utf-8', errors='replace').read()
with open(os.path.join(out, 'words.lng'), 'w', encoding='utf-8') as f:
    for k, v in re.findall(r'^:(\w+)\n(.*?)\n?^\.$', t, re.M | re.S):
        if re.search('dosbox', v, re.I) or k == 'SHELL_CMD_VER_VER':
            v = 'Windows 2000\n' if k == 'SHELL_CMD_VER_VER' else re.sub(r'dosbox(-x)?(\.\w+)?', 'MS-DOS', v, flags=re.I)
            f.write(':%s\n%s\n.\n' % (k, v))
# ---- the icon, drawn here
G = {'M': ('#...#', '##.##', '#.#.#', '#.#.#', '#...#', '#...#'), 'S': ('.###', '#...', '.##.', '...#', '...#', '###.'),
     'D': ('###.', '#..#', '#..#', '#..#', '#..#', '###.'), 'O': ('.##.', '#..#', '#..#', '#..#', '#..#', '.##.')}


def icon(n):
    k = n // 16
    px = [[0] * 16 for _ in range(16)]
    for word, y, x, cols in (('MS', 1, 3, (0xffc0c0c0, 0xffc0c0c0)), ('DOS', 9, 1, (0xffff0000, 0xffffff00, 0xffffffff))):
        for ch, c in zip(word, cols):
            for r, row in enumerate(G[ch]):
                for i, p in enumerate(row):
                    if p == '#':
                        px[y + r][x + i] = c
            x += len(G[ch][0]) + 1
    e = [row[:] for row in px]
    for y in range(16):
        for x in range(16):
            if not px[y][x] and any(0 <= y + a < 16 and 0 <= x + b < 16 and px[y + a][x + b] for a in (-1, 0, 1) for b in (-1, 0, 1)):
                e[y][x] = 0xff000000
    return [e[y // k][x // k] for y in range(n) for x in range(n)]


for s in (1, 2):
    with open(os.path.join(out, 'msdos.%d' % s), 'wb') as f:
        for n in (16 * s, 32 * s):
            f.write(struct.pack('<%dq' % (n * n + 2), n, n, *icon(n)))
import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, GLib
for n in (16, 32, 48, 64):
    b = b''.join(struct.pack('>I', (v << 8 | v >> 24) & 0xffffffff) for v in icon(n))
    p = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(b), GdkPixbuf.Colorspace.RGB, True, 8, n, n, n * 4)
    d = os.path.join(out, '../../../share/icons/hicolor/%dx%d/apps' % (n, n))
    os.makedirs(d, exist_ok=True)
    p.savev(os.path.join(d, 'paneless-msdos.png'), 'png', [], [])
# the icon of .pif files in Explorer
import shutil
for d, n in (('16x16', 16), ('16x16@2', 32), ('32x32', 32), ('32x32@2', 64)):
    t = os.path.join(out, '../../../share/icons/Win2K/%s/mimetypes' % d)
    os.makedirs(t, exist_ok=True)
    shutil.copyfile(os.path.join(out, '../../../share/icons/hicolor/%dx%d/apps/paneless-msdos.png' % (n, n)), os.path.join(t, 'application-x-ms-pif.png'))
