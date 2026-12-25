#!/usr/bin/python3
"""shell32-icons.py SHELL32.DLL WINE_SRC OUTDIR - Windows 2000 pictures for Wine's shell32

Takes every icon group of the tree's own shell32.dll whose number Wine's shell32.rc uses too and writes it as
OUTDIR/w2k_N.ico; prints the sed script for shell32.rc. Numbers that only later Windows versions have get the
nearest Windows 2000 picture, by the name of Wine's own picture (NEAR)."""
import re, struct, sys, os
dll, src, out = sys.argv[1:4]
d = open(dll, 'rb').read()
pe = struct.unpack_from('<I', d, 0x3c)[0]
so = pe + 24 + struct.unpack_from('<H', d, pe + 20)[0]
secs = [struct.unpack_from('<IIII', d, so + 40 * i + 8) for i in range(struct.unpack_from('<H', d, pe + 6)[0])]
off = lambda r: next(r - va + ro for vs, va, rs, ro in secs if va <= r < va + max(vs, rs))
base = off(struct.unpack_from('<I', d, pe + 24 + 96 + 16)[0])
def ents(o):
    a, b = struct.unpack_from('<HH', d, base + o + 12)
    return [struct.unpack_from('<II', d, base + o + 16 + 8 * i) for i in range(a + b)]
def kind(t):
    r = {}
    for t_, o in ents(0):
        if t_ == t:
            for i, o2 in ents(o & 0x7fffffff):
                p, s = struct.unpack_from('<II', d, base + ents(o2 & 0x7fffffff)[0][1])
                r[i] = d[off(p):off(p) + s]
    return r
icons, groups = kind(3), kind(14)
def ico(n):
    g = groups[n]; c = struct.unpack_from('<H', g, 4)[0]; head = struct.pack('<HHH', 0, 1, c); body = b''; at = 6 + 16 * c
    for i in range(c):
        w, h, cc, r, pl, bc, size, id_ = struct.unpack_from('<BBBBHHIH', g, 6 + 14 * i)
        head += struct.pack('<BBBBHHII', w, h, cc, r, pl, bc, len(icons[id_]), at + len(body)); body += icons[id_]
    return head + body
NEAR = dict(document=1, window=3, folder=4, folder_open=5, disk_drive=8, drive=9, netdrive=10, netdrive2=11, optical_drive=12, ramdisk=13, internet=14,
            network=18, mycomputer=16, printer=17, recent=21, control=22, search=23, help=24, sleep=26, eject=27, shut_down=28, shortcut=30,
            trash_full=33, trash_file=32, desktop=35, menu=40, optical_disc=41, favorites=44, log_off=45, update=47, security=48, delete=161, copy=133,
            users=45, mydocs=235, rename=160, video=224, audio=225, image=226)
ids = dict(re.findall(r'#define (IDI_SHELL_\w+)\s+(\d+)', open(src + '/dlls/shell32/shresdef.h').read()))
used = set(); os.makedirs(out, exist_ok=True)
for name, pic in re.findall(r'^(IDI_SHELL_\w+) ICON resources/(\w+)\.ico', open(src + '/dlls/shell32/shell32.rc').read(), re.M):
    n = int(ids.get(name, -1))
    if n not in groups: n = NEAR.get(pic, -1)
    if n not in groups: print('# stays', name, pic, file=sys.stderr); continue
    used.add(n); print(r's,^\(%s ICON resources/\)%s\.ico,\1w2k_%d.ico,' % (name, pic, n))
for n in sorted(used): open('%s/w2k_%d.ico' % (out, n), 'wb').write(ico(n))
print(len(used), 'pictures; in the DLL:', *sorted(groups), file=sys.stderr)
