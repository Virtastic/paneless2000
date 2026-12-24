#!/usr/bin/env python3
"""make-default-pointers.py PICTURE THEMEDIR OUTDIR: Windows 2000's default pointers, read from a real screenshot
   PICTURE  = gbg_settings_mouse... page Pointers, scheme "(None)" (guidebookgallery.org): what user32.dll itself holds
   THEMEDIR = the present cursors folder (its "help" gives the white line round the question mark, which a white page does not show)
   The arrow is 12 x 21 there; the Windows 95 set and the CD's appstart.ani have 12 x 19. The two moving pointers are not touched.
   sizes 32 (1x), 64 and 96 (every pixel doubled / tripled)"""
import os, struct, sys
from PIL import Image
pic, theme, out = sys.argv[1:4]; im = Image.open(pic).convert('RGB'); os.makedirs(out, exist_ok=True)
B, W = 0xff000000, 0xffffffff

def cut(x0, y0, w, h):
    """black and white of a place on the white list; white that touches the outside is see-through"""
    g = [[B if sum(im.getpixel((x0 + x, y0 + y))) < 200 else W for x in range(w)] for y in range(h)]
    todo = [(x, y) for y in range(h) for x in range(w) if x in (0, w - 1) or y in (0, h - 1)]
    while todo:
        x, y = todo.pop()
        if 0 <= x < w and 0 <= y < h and g[y][x] == W:
            g[y][x] = 0; todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return g

def put(canvas, g, x0, y0):
    for y, row in enumerate(g):
        for x, v in enumerate(row):
            if v: canvas[(y0 + y) * 32 + x0 + x] = v

def write(name, canvas, hx, hy, alias=()):
    toc, body, pos = [], b'', 16 + 36
    for k in (1, 2, 3):
        rows = b''.join(b''.join(struct.pack('<I', canvas[y * 32 + x]) * k for x in range(32)) * k for y in range(32))
        toc.append(struct.pack('<III', 0xfffd0002, 32 * k, pos + len(body)))
        body += struct.pack('<9I', 36, 0xfffd0002, 32 * k, 1, 32 * k, 32 * k, hx * k, hy * k, 50) + rows
    with open(os.path.join(out, name), 'wb') as f: f.write(b'Xcur' + struct.pack('<III', 16, 0x10000, 3) + b''.join(toc) + body)
    for a in alias:
        p = os.path.join(out, a)
        if os.path.lexists(p): os.unlink(p)
        os.symlink(name, p)

def old(name):
    d = open(os.path.join(theme, name), 'rb').read(); p = struct.unpack('<I', d[24:28])[0]; w, h, hx, hy = struct.unpack('<4I', d[p + 16:p + 32])
    return [list(struct.unpack('<%dI' % w, d[p + 36 + 4 * w * y:p + 36 + 4 * w * (y + 1)])) for y in range(h)], hx, hy

arrow = cut(334, 256, 13, 23)                              # with a free pixel all round
c = [0] * 1024; put(c, [r[1:] for r in arrow[1:]], 0, 0)
write('left_ptr', c, 0, 0, ('arrow', 'default', 'draft_large', 'draft_small', 'top-left-arrow', 'top_left_arrow'))
h, hx, hy = old('help'); q = [0] * 1024
for y in range(32):
    for x in range(32):
        if h[y][x] and (x > hx + 10 or x == hx + 9 and y < hy + 9 or x == hx + 10 and y != hy + 10): q[y * 32 + x] = h[y][x]      # the question mark
put(q, [r[1:] for r in arrow[1:]], hx, hy)
write('help', q, hx, hy, ('question_arrow', 'whats_this', 'context-menu', 'ask', '5c6cd98b3f3ebcb1f9c7f1c204630408', 'd9ce0ab605698f320427677b458ad60b'))
