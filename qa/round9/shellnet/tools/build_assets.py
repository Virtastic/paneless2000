#!/usr/bin/env python3
"""build_assets.py DLLDIR: dialog templates, strings and icons of this area from the Windows 2000 CD files into rootfs/.
Needs Pillow. DLLDIR holds the unpacked files (ntshrui.dll, aclui.dll, ...)."""
import io, os, struct, subprocess, sys
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../everyday/tools'))
sys.dont_write_bytecode = True
import peres
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '../rootfs/usr/share/paneless/cpl2')
DIALOGS = {'ntshrui': '1000 1018', 'filemgmt': '239 224', 'aclui': '103 104 106 108', 'objsel': '101 102 104',
           'shell32': '1080 1081 1054 1055 28800', 'netid': '103', 'netshell': '16005', 'netcfgx': '2332 2333'}
STRINGS = ('ntshrui', 'aclui')                    # the others: the few texts used are in the programs
ICONS = {'netshell': (127,), 'shell32': (165, 166, 167, 174), 'ntshrui': (116,), 'filemgmt': (237,), 'objsel': (100, 102, 103, 104, 105, 106, 200, 201)}


def ico(res, gid):
    g = next(d for p, d in res if p[0] == 14 and p[1] == gid)
    n = struct.unpack_from('<H', g, 4)[0]
    head, body, off = struct.pack('<HHH', 0, 1, n), b'', 6 + 16 * n
    for i in range(n):
        e = struct.unpack_from('<BBBBHHIH', g, 6 + 14 * i)
        d = next(d for p, d in res if p[0] == 3 and p[1] == e[7])
        head += struct.pack('<BBBBHHII', *e[:6], len(d), off + len(body))
        body += d
    return Image.open(io.BytesIO(head + body))


def bitmap(res, gid, to):
    d = next(d for p, d in res if p[0] == 2 and p[1] == gid)
    bits, used = struct.unpack_from('<H', d, 14)[0], struct.unpack_from('<I', d, 32)[0]
    off = 14 + 40 + 4 * (used or 1 << bits if bits <= 8 else 0)
    Image.open(io.BytesIO(struct.pack('<2sIHHI', b'BM', 14 + len(d), 0, 0, off) + d)).convert('RGB').save(to)


def main():
    out = os.path.join(OUT, 'dlg', 'ieshwiz')                        # Customize This Folder Wizard
    exe = os.path.join(sys.argv[1], 'ieshwiz.exe')
    subprocess.run([sys.executable, '-B', os.path.join(HERE, 'dlgdump.py'), exe, out, '302', '304', '307', '310'], check=True)
    os.remove(os.path.join(out, 'strings.txt'))
    os.makedirs(os.path.join(OUT, 'bmp'), exist_ok=True)
    res = peres.walk(open(exe, 'rb').read())
    for i in 312, 313:
        bitmap(res, i, os.path.join(OUT, 'bmp', 'ieshwiz-%d.png' % i))
    for m, ids in DIALOGS.items():
        out = os.path.join(OUT, 'dlg', m)
        subprocess.run([sys.executable, '-B', os.path.join(HERE, 'dlgdump.py'), os.path.join(sys.argv[1], m + '.dll'), out] + ids.split(), check=True)
        if m not in STRINGS:
            os.remove(os.path.join(out, 'strings.txt'))
    os.makedirs(os.path.join(OUT, 'ico'), exist_ok=True)
    for m, ids in ICONS.items():
        res = peres.walk(open(os.path.join(sys.argv[1], m + '.dll'), 'rb').read())
        for i in ids:
            im = ico(res, i)
            print(m, i, sorted(im.ico.sizes()))
            for s in (16, 32):
                if (s, s) in im.ico.sizes():
                    one = im.ico.getimage((s, s)).convert('RGBA')
                    one.save(os.path.join(OUT, 'ico', '%s-%s-%d.png' % (m, i, s)))
                    one.resize((s * 2, s * 2), Image.NEAREST).save(os.path.join(OUT, 'ico', '%s-%s-%d@2.png' % (m, i, s)))

    shell = peres.walk(open(os.path.join(sys.argv[1], 'shell32.dll'), 'rb').read())
    im = ico(shell, 19)                                              # Computers Near Me
    for s in (16, 32, 48):
        one = im.ico.getimage((s, s) if (s, s) in im.ico.sizes() else (32, 32)).convert('RGBA')
        for n, d in (1, ''), (2, '@2'):
            d = os.path.join(HERE, '../rootfs/usr/share/icons/Win2K/%dx%d%s/places' % (s, s, d))
            os.makedirs(d, exist_ok=True)
            one.resize((s * n, s * n), Image.NEAREST).save(os.path.join(d, 'paneless-computers-near-me.png'))

    over = os.path.join(OUT, '../overlays')                          # the hand under a shared folder
    os.makedirs(over, exist_ok=True)
    im = ico(shell, 29)
    for s in (16, 32):
        im.ico.getimage((s, s)).convert('RGBA').save(os.path.join(over, 'share-%d.png' % s))


if __name__ == "__main__":
    main()
