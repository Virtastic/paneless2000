#!/usr/bin/env python3
"""Decode a Windows RLE8 AVI (e.g. main.cpl AVI 100, the Mouse "jack-in-the-box") into frames.

usage: avi_rle8.py in.avi out_prefix   -> out_prefix-NN.png (+ out_prefix-strip.png), needs Pillow
Each 00dc chunk is a BI_RLE8 delta frame applied over the previous one.
"""
import struct, sys
from PIL import Image

d = open(sys.argv[1], 'rb').read()
pre = sys.argv[2]
chunks, strf = [], None


def walk(o, end):
    global strf
    while o < end - 8:
        cid = d[o:o + 4]; sz = struct.unpack_from('<I', d, o + 4)[0]
        if cid in (b'RIFF', b'LIST'):
            walk(o + 12, o + 8 + sz)
        elif cid == b'strf':
            strf = d[o + 8:o + 8 + sz]
        elif cid[2:] in (b'dc', b'db'):
            chunks.append(d[o + 8:o + 8 + sz])
        o += 8 + sz + (sz & 1)


walk(0, len(d))
w, h = struct.unpack_from('<ii', strf, 4)
ncol = struct.unpack_from('<I', strf, 32)[0] or 256
pal = []
for i in range(ncol):
    b, g, r, _ = strf[40 + 4 * i:44 + 4 * i]
    pal += [r, g, b]
pal += [0] * (768 - len(pal))
buf = bytearray(w * h)
frames = []
for c in chunks:
    x = y = 0; i = 0
    while i + 1 < len(c):
        n, v = c[i], c[i + 1]; i += 2
        if n:
            for _ in range(n):
                if x < w and y < h:
                    buf[y * w + x] = v
                x += 1
        elif v == 0:
            x = 0; y += 1
        elif v == 1:
            break
        elif v == 2:
            x += c[i]; y += c[i + 1]; i += 2
        else:
            for k in range(v):
                if x < w and y < h:
                    buf[y * w + x] = c[i + k]
                x += 1
            i += v + (v & 1)
    im = Image.frombytes('P', (w, h), bytes(buf)).transpose(Image.FLIP_TOP_BOTTOM)  # bottom-up DIB
    im.putpalette(pal)
    frames.append(im.convert('RGB'))
for k, f in enumerate(frames):
    f.save('%s-%02d.png' % (pre, k))
strip = Image.new('RGB', (w * len(frames), h))
for k, f in enumerate(frames):
    strip.paste(f, (k * w, 0))
strip.save(pre + '-strip.png')
print(len(frames), 'frames', w, 'x', h, 'bg', frames[0].getpixel((0, 0)))
