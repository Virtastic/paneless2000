#!/usr/bin/env python3
"""make-drag-cursors.py OLE32.DLL OUTDIR: Windows 2000's own drag pointers (cursors 1-4 of ole32.dll) as X cursor files,
   every pixel doubled / tripled at 2x / 3x. Names: what GTK, Qt and Firefox ask for while dragging."""
import os, struct, sys
def res(path):
    d = open(path, 'rb').read(); pe = struct.unpack_from('<I', d, 0x3c)[0]; n, oh = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]
    sec = [struct.unpack_from('<8sIIII', d, pe + 24 + oh + 40 * i) for i in range(n)]
    off = lambda r: next(r - v + p for _, vs, v, rs, p in sec if v <= r < v + max(vs, rs))
    b = off(struct.unpack_from('<I', d, pe + 24 + 96 + 16)[0]); out = {}
    def walk(o, path):
        a, c = struct.unpack_from('<HH', d, b + o + 12)
        for i in range(a + c):
            nm, t = struct.unpack_from('<II', d, b + o + 16 + 8 * i)
            if t >> 31: walk(t & 0x7fffffff, path + (nm,))
            else: r, s = struct.unpack_from('<II', d, b + t); out[path] = d[off(r):off(r) + s]
    walk(0, ()); return out
def cur(x):
    hx, hy = struct.unpack_from('<HH', x); w, h = struct.unpack_from('<ii', x, 8); h //= 2; st = (w + 31) // 32 * 4; xo = 4 + 40 + 8; ao = xo + st * h
    bit = lambda o, r, c: x[o + (h - 1 - r) * st + c // 8] >> (7 - c % 8) & 1
    return w, h, hx, hy, [0 if bit(ao, r, c) else (0xffffffff if bit(xo, r, c) else 0xff000000) for r in range(h) for c in range(w)]
def xcursor(c, out):
    w, h, hx, hy, px = c; toc = body = b''
    for k in (1, 2, 3):
        toc += struct.pack('<III', 0xfffd0002, 32 * k, 16 + 36 + len(body))
        body += struct.pack('<9I', 36, 0xfffd0002, 32 * k, 1, w * k, h * k, hx * k, hy * k, 0) + b''.join(b''.join(struct.pack('<I', px[r * w + q]) * k for q in range(w)) * k for r in range(h))
    if os.path.lexists(out): os.unlink(out)
    open(out, 'wb').write(b'Xcur' + struct.pack('<III', 16, 0x10000, 3) + toc + body)
raw = {k[1]: v for k, v in res(sys.argv[1]).items() if k[0] == 1}; out = sys.argv[2]; os.makedirs(out, exist_ok=True)
NAMES = {1: ('dnd-none', 'dnd-no-drop', 'no-drop', 'circle', 'crossed_circle', '03b6e0fcb3499374a867c041f52298f0'),
         2: ('dnd-move', 'dnd-ask'),
         3: ('dnd-copy', 'copy', '1081e37283d90000800003c07f3ef6bf', '6407b0e94181790501fd1e167b474872', 'b66166c04f8c3109214a4fbd64a50fc8'),
         4: ('dnd-link', 'alias', 'link', '3085a0e285430894940527032f8b26df', '640fb0e74195791501fd1ed57b41487f', 'a2a266d0498c3104214a47bd64ab0fc8')}
for i, names in NAMES.items():
    for n in names: xcursor(cur(raw[i]), os.path.join(out, n))
