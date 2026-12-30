#!/usr/bin/python3 -I
"""rename-binaries.py TREE [--dry]: ment2k -> paneless inside fonts (.ttf: the name table only) and GRUB fonts (.pf2: NAME and FAMI only).
Every other table, glyph and offset stays what it was; the program checks that itself before it writes. Can be run again (does nothing then).
Runs after repo/rename/rename.py. Not touched: qa/ (old test pictures and leftovers)."""
import os, re, struct, sys
S = lambda s: re.sub('ment2k', lambda m: 'PANELESS' if m[0].isupper() else 'Paneless' if m[0][0].isupper() else 'paneless', s, flags=re.I)

def tables(b):
    n = struct.unpack('>H', b[4:6])[0]; r = []
    for i in range(n):
        t, c, o, l = struct.unpack('>4sLLL', b[12 + 16 * i:28 + 16 * i]); r.append((t, o, b[o:o + l]))
    return r
def checksum(d):
    d += b'\0' * (-len(d) % 4); return sum(struct.unpack('>%dL' % (len(d) // 4), d)) & 0xffffffff
def names(d):
    f, n, so = struct.unpack('>HHH', d[:6]); assert f == 0, 'name table format'
    return [(r[:4], d[so + r[5]:so + r[5] + r[4]]) for r in (struct.unpack('>6H', d[6 + 12 * i:18 + 12 * i]) for i in range(n))]
def codec(r): return 'mac_roman' if r[0] == 1 else 'utf-16-be'
def ttf(b):
    old = tables(b); out = {}
    for t, o, d in old:
        if t == b'name':
            rec, pool = [], b''
            for r, s in names(d):
                u = S(s.decode(codec(r))).encode(codec(r)); at = pool.find(u)
                if at < 0 or (codec(r) != 'mac_roman' and at % 2): at = len(pool); pool += u
                rec.append(struct.pack('>6H', *r, len(u), at))
            d = struct.pack('>HHH', 0, len(rec), 6 + 12 * len(rec)) + b''.join(rec) + pool
        elif t == b'head': d = d[:8] + b'\0\0\0\0' + d[12:]
        out[t] = d
    head, body, pos, at = b[:12], b'', 12 + 16 * len(old), {}
    for t, o, d in sorted(old, key=lambda x: x[1]):          # same order in the file as before
        at[t] = pos + len(body); body += out[t] + b'\0' * (-len(out[t]) % 4)
    dirs = b''.join(struct.pack('>4sLLL', t, checksum(out[t]), at[t], len(out[t])) for t, o, d in old)
    n = head + dirs + body; adj = (0xB1B0AFBA - checksum(n)) & 0xffffffff
    n = n[:at[b'head'] + 8] + struct.pack('>L', adj) + n[at[b'head'] + 12:]
    a, c = {t: d for t, o, d in old}, {t: d for t, o, d in tables(n)}
    assert list(a) == list(c) and all(a[t] == c[t] for t in a if t not in (b'name', b'head')) and a[b'head'][12:] == c[b'head'][12:] and a[b'head'][:8] == c[b'head'][:8]
    assert [(r, S(s.decode(codec(r)))) for r, s in names(a[b'name'])] == [(r, s.decode(codec(r))) for r, s in names(c[b'name'])]
    return n

def sections(b):
    r, i = [], 0
    while i < len(b):
        t, l = b[i:i + 4], struct.unpack('>L', b[i + 4:i + 8])[0]
        if t == b'DATA': r.append((t, b[i + 8:])); break
        r.append((t, b[i + 8:i + 8 + l])); i += 8 + l
    return r
def pf2(b):
    sec = [(t, S(d.decode('latin1')).encode('latin1') if t in (b'NAME', b'FAMI') else d) for t, d in sections(b)]
    move = sum(len(d) for t, d in sec) - sum(len(d) for t, d in sections(b)); out = b''
    for t, d in sec:
        if t == b'CHIX':                                     # character index: code, flags, absolute place of the glyph in the file
            d = b''.join(struct.pack('>LBL', c, f, o + move) for c, f, o in struct.iter_unpack('>LBL', d))
        out += t + (b'\xff\xff\xff\xff' if t == b'DATA' else struct.pack('>L', len(d))) + d
    def glyphs(x):
        ix = dict(sections(x))[b'CHIX']; g = {}
        for c, f, o in struct.iter_unpack('>LBL', ix):
            w, h = struct.unpack('>HH', x[o:o + 4]); g[c] = (f, x[o:o + 10 + (w * h + 7) // 8])
        return g
    assert glyphs(b) == glyphs(out) and [d for t, d in sections(b) if t not in (b'NAME', b'FAMI', b'CHIX')] == [d for t, d in sections(out) if t not in (b'NAME', b'FAMI', b'CHIX')]
    return out

def main():
    top, dry, n = os.path.abspath(sys.argv[1]), '--dry' in sys.argv, 0
    for d, ds, fs in os.walk(top):
        ds[:] = [x for x in ds if x != '.git' and not (d == top and x == 'qa')]
        for f in fs:
            p = d + '/' + f; k = ttf if f.endswith('.ttf') else pf2 if f.endswith('.pf2') else None
            if not k or os.path.islink(p): continue
            b = open(p, 'rb').read()
            if not re.search(b'm\0?e\0?n\0?t\0?2\0?k', b, re.I): continue
            c = k(b); assert not re.search(b'm\0?e\0?n\0?t\0?2\0?k', c, re.I), p
            n += 1; print('  ', os.path.relpath(p, top))
            if not dry: open(p, 'wb').write(c)
    print(n, 'fonts')
main()
