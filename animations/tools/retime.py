#!/usr/bin/env python3
"""retime.py IN OUT FACTOR: the same animated PNG with every frame time multiplied by FACTOR (pictures untouched)"""
import struct, sys, zlib
d = open(sys.argv[1], 'rb').read(); f = float(sys.argv[3]); out = d[:8]; i = 8; t = []
while i < len(d):
    n = struct.unpack('>I', d[i:i+4])[0]; k = d[i+4:i+8]; b = d[i+8:i+8+n]; i += 12 + n
    if k == b'fcTL':
        num, den = struct.unpack('>HH', b[20:24]); ms = round(1000 * num / (den or 100) * f)
        b = b[:20] + struct.pack('>HH', ms, 1000) + b[24:]; t.append(ms)
    out += struct.pack('>I', len(b)) + k + b + struct.pack('>I', zlib.crc32(k + b))
open(sys.argv[2], 'wb').write(out); print(sys.argv[2].rsplit('/', 1)[1], len(t), 'frames,', sum(t), 'ms:', *t)
