#!/usr/bin/env python3
"""Add nearest-neighbour 2x (and 3x) images to every Xcursor file of a cursor theme.

Chicago95 Standard Cursors ships only nominal size 32 (Win2K's 32x32 cursors). At GTK
scale 2 the cursor must be 64 device px to look like Win2K; libXcursor never scales,
it just picks the nearest nominal size, so without this the pointer is half size (or
blurry if some toolkit scales it).  Pure Python (no xcursorgen), idempotent: sizes
that already exist are left alone.  usage: xcursor-add-2x.py THEME_DIR [factors...]
"""
import os, struct, sys

IMG = 0xFFFD0002

def read(path):
    b = open(path, "rb").read()
    if b[:4] != b"Xcur":
        return None
    hsize, ver, n = struct.unpack("<III", b[4:16])
    imgs, other = [], []
    for i in range(n):
        typ, sub, pos = struct.unpack("<III", b[hsize + 12*i: hsize + 12*i + 12])
        if typ == IMG:
            chsz, t, nom, cver, w, h, xh, yh, delay = struct.unpack("<IIIIIIIII", b[pos:pos+36])
            px = b[pos+36: pos+36 + 4*w*h]
            imgs.append(dict(nom=nom, ver=cver, w=w, h=h, xh=xh, yh=yh, delay=delay, px=px))
        else:                                   # comments: keep verbatim
            chsz = struct.unpack("<I", b[pos:pos+4])[0]
            ln = struct.unpack("<I", b[pos+16:pos+20])[0]
            other.append((typ, sub, b[pos:pos+20+ln]))
    return imgs, other

def scale(im, k):
    w, h, px = im["w"], im["h"], im["px"]
    rows = []
    for y in range(h):
        row = b"".join(px[4*(y*w+x):4*(y*w+x)+4] * k for x in range(w))
        rows.append(row * k)
    return dict(nom=im["nom"]*k, ver=im["ver"], w=w*k, h=h*k, xh=im["xh"]*k,
                yh=im["yh"]*k, delay=im["delay"], px=b"".join(rows))

def write(path, imgs, other):
    chunks = []
    for im in imgs:
        data = struct.pack("<IIIIIIIII", 36, IMG, im["nom"], im["ver"], im["w"], im["h"],
                           im["xh"], im["yh"], im["delay"]) + im["px"]
        chunks.append((IMG, im["nom"], data))
    chunks += other
    n = len(chunks); pos = 16 + 12*n; toc = b""; body = b""
    for typ, sub, data in chunks:
        toc += struct.pack("<III", typ, sub, pos + len(body)); body += data
    tmp = path + ".tmp"
    open(tmp, "wb").write(b"Xcur" + struct.pack("<III", 16, 0x10000, n) + toc + body)
    os.replace(tmp, path)

def main():
    d = os.path.join(sys.argv[1], "cursors")
    factors = [int(x) for x in sys.argv[2:]] or [2]
    done = 0
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        if os.path.islink(p) or not os.path.isfile(p):
            continue
        r = read(p)
        if not r:
            continue
        imgs, other = r
        have = {im["nom"] for im in imgs}
        base = min(have)
        add = [scale(im, k) for k in factors for im in imgs
               if im["nom"] == base and base * k not in have]
        if add:
            write(p, imgs + add, other); done += 1
    print("added %s sizes to %d cursor files in %s" % ([32 * k for k in factors], done, d))

main()
