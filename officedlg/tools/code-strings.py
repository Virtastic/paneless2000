#!/usr/bin/env python3
"""code-strings.py PROGRAM_FOLDER REGEX: translatable texts inside LibreOffice's libraries as (library, context, text).
A TranslateId is two pointers side by side; in the file they are two RELATIVE relocations 8 bytes apart."""
import re, struct, sys
def cstr(d, o):
    e = d.find(b"\0", o); return d[o:e]
def scan(f, rx):
    d = open(f, "rb").read(); shoff, = struct.unpack_from("<Q", d, 40); n, = struct.unpack_from("<H", d, 60)
    phoff, = struct.unpack_from("<Q", d, 32); pn, = struct.unpack_from("<H", d, 56); seg = []
    for i in range(pn):
        t, fl, off, va, pa, fs = struct.unpack_from("<IIQQQQ", d, phoff + 56 * i)
        if t == 1: seg.append((va, off, fs))
    def off(v):
        for va, o, fs in seg:
            if va <= v < va + fs: return v - va + o
    rel = {}
    for i in range(n):
        nm, ty, fl, ad, o, sz = struct.unpack_from("<IIQQQQ", d, shoff + 64 * i)
        if ty == 4:
            for r, info, add in struct.iter_unpack("<QQq", d[o:o + sz]):
                if info & 0xffffffff == 8: rel[r] = add
        elif ty == 19:      # RELR
            base = 0
            def one(r): 
                q = off(r)
                if q is not None: rel[r] = struct.unpack_from("<Q", d, q)[0]
            for (w,) in struct.iter_unpack("<Q", d[o:o + sz]):
                if not w & 1: one(w); base = w + 8
                else:
                    for b in range(63):
                        if w >> (b + 1) & 1: one(base + 8 * b)
                    base += 63 * 8
    out = set()
    for r, a in rel.items():
        b = rel.get(r + 8)
        if b is None: continue
        x, y = off(a), off(b)
        if x is None or y is None: continue
        s = cstr(d, y)
        if len(s) > 900 or not rx.search(s): continue
        c = cstr(d, x)
        if re.fullmatch(rb"[A-Za-z][A-Za-z0-9_|]{2,60}", c):
            try: out.add((c.decode(), s.decode()))
            except UnicodeDecodeError: pass
    return out
if __name__ == "__main__":
    import glob
    for f in sorted(glob.glob(sys.argv[1] + "/*.so")):
        for c, s in sorted(scan(f, re.compile(sys.argv[2].encode()))): print(f.rsplit("/", 1)[1], c, repr(s))
