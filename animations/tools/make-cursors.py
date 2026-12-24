#!/usr/bin/env python3
"""make-cursors.py CD-DIR OUTDIR: the two moving Windows 2000 pointers as X cursor files, frames and times untouched
   appstart.ani -> left_ptr_watch (a program starts; 10 frames), hourglas.ani -> watch (busy; 15 frames)
   sizes 32 (1x), 64 and 96 (every pixel doubled / tripled)"""
import os, struct, sys

def ani(path):
    d = open(path, 'rb').read(); rate = seq = None; icons = []; head = None
    def walk(i, end):
        nonlocal rate, seq, head
        while i + 8 <= end:
            k, n = d[i:i + 4], struct.unpack('<I', d[i + 4:i + 8])[0]; b = d[i + 8:i + 8 + n]
            if k == b'LIST' and b[:4] == b'fram': walk(i + 12, i + 8 + n)
            elif k == b'icon': icons.append(b)
            elif k == b'anih': head = struct.unpack('<9I', b[:36])
            elif k == b'rate': rate = struct.unpack('<%dI' % (n // 4), b)
            elif k == b'seq ': seq = struct.unpack('<%dI' % (n // 4), b)
            i += 8 + n + (n & 1)
    walk(12, len(d))
    seq = seq or range(len(icons)); rate = rate or [head[7]] * len(seq)
    return [(cur(icons[s]), round(r * 1000 / 60)) for s, r in zip(seq, rate)]

def cur(b):
    hx, hy, size, off = struct.unpack('<HHII', b[10:22]); d = b[off:]
    n, w, h2, planes, bpp = struct.unpack('<IiiHH', d[:16]); h = h2 // 2; used = struct.unpack('<I', d[32:36])[0] or 1 << bpp
    pal = [struct.unpack('<BBBB', d[n + 4 * i:n + 4 * i + 4]) for i in range(used)]; xo = n + 4 * used
    st = (w * bpp + 31) // 32 * 4; ma = (w + 31) // 32 * 4; ao = xo + st * h; px = []
    for y in range(h):
        r = h - 1 - y
        for x in range(w):
            v = d[xo + r * st + x * bpp // 8]; v = (v >> (8 - bpp - (x * bpp) % 8)) & ((1 << bpp) - 1)
            t = d[ao + r * ma + x // 8] >> (7 - x % 8) & 1
            bl, g, rd, _ = pal[v]; px.append(0 if t else 0xff000000 | rd << 16 | g << 8 | bl)
    return w, h, hx, hy, px

def xcursor(frames, out):
    toc, body = [], b''; n = len(frames) * 3; pos = 16 + 12 * n
    for k in (1, 2, 3):
        for (w, h, hx, hy, px), ms in frames:
            rows = b''.join(b''.join(struct.pack('<I', px[y * w + x]) * k for x in range(w)) * k for y in range(h))
            toc.append(struct.pack('<III', 0xfffd0002, 32 * k, pos + len(body)))
            body += struct.pack('<9I', 36, 0xfffd0002, 32 * k, 1, w * k, h * k, hx * k, hy * k, ms) + rows
    open(out, 'wb').write(b'Xcur' + struct.pack('<III', 16, 0x10000, n) + b''.join(toc) + body)

cd, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
for src, name, alias in (('appstart.ani', 'left_ptr_watch', ('progress', 'half-busy', '00000000000000020006000e7e9ffc3f', '08e8e1c95fe2fc01f976f1e063a24ccd', '3ecb610c1bf2410f44200f48c40d3599')), ('hourglas.ani', 'watch', ('wait',))):
    xcursor(ani(os.path.join(cd, src)), os.path.join(out, name))
    for a in alias:
        p = os.path.join(out, a)
        if os.path.lexists(p): os.unlink(p)
        os.symlink(name, p)
