"""make-regional.py LOCALE.NLS OUT.json: the regional formats of all 126 locales of the Windows 2000 CD (I386/LOCALE.NL_, unpacked with cabextract)."""
import json, struct, sys
d = open(sys.argv[1], 'rb').read(); W = struct.unpack('<%dH' % (len(d) // 2), d)
off = {W[6 + 4 * i]: W[8 + 4 * i] | W[9 + 4 * i] << 16 for i in range(W[0])}
def text(o):
    r = []
    while W[o]: r.append(W[o]); o += 1
    return struct.pack('<%dH' % len(r), *r).decode('utf-16-le')
def many(a, b):                                                    # strings one after the other between two offsets
    r = []
    while a < b:
        s = text(a); a += len(s.encode('utf-16-le')) // 2 + 1
        if s: r.append(s)
    return r
def num(o):                                                        # the numbers in front stand at fixed places
    r = ''
    while W[o] and len(r) < 2: r += chr(W[o]); o += 1
    return r
out = {}
for lcid, o in off.items():
    h = [o + x for x in W[o:o + 73]]
    s = lambda i: text(h[i])
    n = lambda i: num(o + i)
    out['%04x' % lcid] = e = dict(lang=s(2), ctry=s(6), name=s(0), country=s(4), list=s(8), dec=s(9), tho=s(10), grp=s(11), cur=s(13), mdec=s(17), mtho=s(18), mgrp=s(19),
        neg=s(21), times=many(h[22], h[23]), tsep=s(23), am=s(24), pm=s(25), sdates=many(h[26], h[27]), dsep=s(27), ldates=many(h[29], h[30]),
        days=[s(i) for i in range(31, 38)], sdays=[s(i) for i in range(38, 45)], months=[s(i) for i in range(45, 57)], smonths=[s(i) for i in range(58, 70)],
        measure=n(119), digits=n(123), lzero=n(126), negnum=n(128), cdig=n(132), icur=n(138), ineg=n(140))
json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
for k in ('0409', '0413', '0407', '0408', '0809', '041d', '0439'):
    e = out[k]; print(k, {a: b for a, b in e.items() if a not in ('days', 'months', 'smonths')}, e['months'][:2], e['smonths'][:3])
print(len(out))
