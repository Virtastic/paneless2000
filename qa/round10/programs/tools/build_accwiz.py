#!/usr/bin/env python3
"""build_accwiz.py CDDIR MD5LIST: the Accessibility Wizard's pictures and the large and black pointer schemes, from files of the Windows 2000 CD.
CDDIR: accwiz.exe and cur/*.cur (unpacked). MD5LIST: md5sum of the files of our standard pointer theme (which X name stands for which pointer).
Resources are parsed as data; nothing is executed. Run with python3 -I -B."""
import io, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '../../../..'))
for p in ('whatsthis/tools', 'cpl2/rootfs/usr/lib/paneless/cpl2'):
    sys.path.append(os.path.join(ROOT, p))
from pe import PE
from PIL import Image
import types
sys.modules['cairo'] = types.SimpleNamespace(Error=OSError)              # pointers.py needs it for pictures only
import pointers
CD, OUT = sys.argv[1], os.path.join(HERE, '../rootfs')
IMG = os.path.join(OUT, 'usr/share/paneless/cpl2/img'); os.makedirs(IMG, exist_ok=True)


def save(im, name):
    im.save(os.path.join(IMG, name + '.png'), optimize=True)
    im.resize((im.width * 2, im.height * 2), Image.Resampling.NEAREST).save(os.path.join(IMG, name + '@2.png'), optimize=True)


for t, n, _l, d in PE(os.path.join(CD, 'accwiz.exe')).resources():
    if t != 2:
        continue
    hs, bpp, used = struct.unpack_from('<I', d)[0], struct.unpack_from('<H', d, 14)[0], struct.unpack_from('<I', d, 32)[0]
    pal = (used or 1 << bpp) if bpp <= 8 else 0
    im = Image.open(io.BytesIO(b'BM' + struct.pack('<IHHI', 14 + len(d), 0, 0, 14 + hs + 4 * pal) + d)).convert('RGBA')
    name = {100: 'mouse-right', 2570: 'mouse-left', 128: 'watermark', 129: 'header', 'IDB_ICON_SAMPLE_NORMAL2': 'icon-normal',
            'IDB_ICON_SAMPLE_LARGE2': 'icon-large', 'IDB_ICON_SAMPLE_EXLARGE2': 'icon-exlarge'}[n]
    if name.startswith(('mouse', 'icon')):                            # the grey of 1995 becomes see-through, from the edges inwards
        px, todo, seen = im.load(), [(x, y) for x in range(im.width) for y in (0, im.height - 1)] + \
            [(x, y) for y in range(im.height) for x in (0, im.width - 1)], set()
        while todo:
            x, y = todo.pop()
            if (x, y) in seen or not (0 <= x < im.width and 0 <= y < im.height) or px[x, y][:3] != (192, 192, 192):
                continue
            seen.add((x, y)); px[x, y] = (0, 0, 0, 0)
            todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    if name == 'watermark':
        im = im.crop((0, 0, 164, 313))
    save(im.convert('RGBA'), 'accwiz-' + name)


def view(cur):
    p = pointers.load(cur)[0]
    return Image.frombuffer('RGBA', (p.w, p.h), p.data, 'raw', 'BGRA', 0, 1)


for k, f in enumerate(('arrow_i', 'arrow_im', 'arrow_il')):
    save(view(os.path.join(CD, 'cur', f + '.cur')), 'accwiz-inv-%d' % k)

# ---- pointer schemes: names and files as main.cpl's "Windows Black (large)" and so on
ROLES = {'arrow': 'left_ptr', 'help': 'question_arrow', 'wait': 'left_ptr_watch', 'busy': 'watch', 'cross': 'crosshair', 'beam': 'xterm',
         'pen': 'pencil', 'no': 'circle', 'size4': 'sb_v_double_arrow', 'size3': 'sb_h_double_arrow', 'size2': 'bottom_right_corner',
         'size1': 'bottom_left_corner', 'move': 'fleur', 'up': 'center_ptr'}
SUM = dict(reversed(l.rstrip('\n').split('  ', 1)) for l in open(sys.argv[2], encoding='utf-8') if len(l) > 34 and l[32:34] == '  ')
for theme, end in (('Windows-Standard-large', 'm'), ('Windows-Standard-extra-large', 'l'), ('Windows-Black', 'r'),
                   ('Windows-Black-large', 'rm'), ('Windows-Black-extra-large', 'rl')):
    out = os.path.join(OUT, 'usr/share/icons', theme); c = os.path.join(out, 'cursors'); os.makedirs(c, exist_ok=True)
    for f in os.listdir(c):
        os.unlink(os.path.join(c, f))
    for f, role in ROLES.items():
        with open(os.path.join(c, role), 'wb') as o:
            o.write(pointers.xcursor(pointers.load(os.path.join(CD, 'cur', '%s_%s.cur' % (f, end)))))
        for n in SUM:
            if SUM[n] == SUM[role] and n not in ROLES.values():
                os.path.lexists(os.path.join(c, n)) or os.symlink(role, os.path.join(c, n))
    with open(os.path.join(out, 'index.theme'), 'w') as o:
        o.write('[Icon Theme]\nName=%s\nInherits=Chicago95_Standard_Cursors\nHidden=true\n' % theme.replace('-', ' '))
