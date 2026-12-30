#!/usr/bin/env python3
"""Extra Win2K icons for the Control Panel / Administrative Tools / System Properties.

usage: python -I build_icons.py <icon-sources dir> <rootfs dir>       (needs Pillow)

Same frame selection as icons/tools/build_theme.py: per size the deepest frame <= 8 bpp.
Writes usr/share/icons/Win2K/{16,22,24,32,48}x*/apps and the @2 dirs:
  16/32/48 native (16 <- 32 downscale, 32 <- 16 x2 nearest, 48 <- native 16 x3 nearest,
  or the native 32 centred on 48 when there is no native 16)
  22/24 = native 16 centred (like the rest of the theme), @2 = nearest-neighbour x2.
"""
import io, os, struct, sys
from PIL import Image

SRC, ROOT = sys.argv[1], sys.argv[2]
OUT = os.path.join(ROOT, 'usr/share/icons/Win2K')

# icon name                 source .ico (WINNT/system32)     Windows 2000 item
ICONS = [
    ('paneless-sysdm',          'sysdm.cpl_14_1.ico'),         # Control Panel: System
    ('paneless-userprofiles',   'sysdm.cpl_14_2.ico'),         # System Properties: User Profiles tab
    ('paneless-hwprofiles',     'sysdm.cpl_14_8.ico'),         # System Properties: Hardware Profiles
    ('paneless-netid',          'sysdm.cpl_14_9.ico'),         # System Properties: Network Identification
    ('paneless-hdwwiz',         'hdwwiz.cpl_14_100.ico'),      # Control Panel: Add/Remove Hardware
    ('paneless-folder-options', 'appwiz.cpl_14_1504.ico'),     # Control Panel: Folder Options (folder + big tools)
    ('paneless-printers',       'shell32.dll_14_138.ico'),     # Control Panel: Printers (folder)
    ('paneless-inetcpl',        'inetcpl.cpl_14_4487.ico'),    # Control Panel: Internet Options (globe + tools)
    ('paneless-mouse-speed',    'main.cpl_14_104.ico'),        # Mouse Properties > Motion
    ('paneless-kbd-delay',      'main.cpl_14_105.ico'),        # Keyboard Properties > Repeat delay
    ('paneless-kbd-rate',       'main.cpl_14_106.ico'),        # Keyboard Properties > Repeat rate
    ('paneless-mouse-snap',     'main.cpl_14_108.ico'),        # Mouse Properties > Snap to default
    ('paneless-mouse-click',    'main.cpl_14_110.ico'),        # Mouse Properties > Files and Folders
    ('paneless-scanners',       'sticpl.cpl_14_111.ico'),      # Control Panel: Scanners and Cameras
    ('paneless-schedtasks',     'mstask.dll_14_100.ico'),      # Control Panel: Scheduled Tasks
    ('paneless-sounds',         'mmsys.cpl_14_3004.ico'),      # Control Panel: Sounds and Multimedia
    ('paneless-eventvwr',       'eventvwr.exe_14_101.ico'),    # Administrative Tools: Event Viewer
    ('paneless-services',       'filemgmt.dll_14_236.ico'),    # Administrative Tools: Services
    ('paneless-devmgr',         'devmgr.dll_14_201.ico'),      # Device Manager
    ('paneless-perfmon',        'perfmon.exe_14_10.ico'),      # Administrative Tools: Performance
]


def frames(path):
    b = open(path, 'rb').read()
    n = struct.unpack('<H', b[4:6])[0]
    best = {}
    for i in range(n):
        ent = b[6 + 16 * i: 22 + 16 * i]
        w, h, cc, r, pl, bpp, sz, off = struct.unpack('<BBBBHHII', ent)
        w = w or 256
        data = b[off:off + sz]
        real = 32 if data[:4] == b'\x89PNG' else struct.unpack('<H', data[14:16])[0]
        score = (real <= 8, real)
        if w not in best or score > best[w][0]:
            one = struct.pack('<HHH', 0, 1, 1) + struct.pack('<BBBBHHII', *struct.unpack('<BBBBHHI', ent[:12]), 22) + data
            best[w] = (score, one, real)
    res = {}
    for w, (score, one, real) in best.items():
        im = Image.open(io.BytesIO(one)); im.load()
        res[w] = (im.convert('RGBA'), real)
    return res


def nn(im, f):
    return im.resize((im.width * f, im.height * f), Image.NEAREST)


def pad(im, size):
    c = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    c.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    return c


for name, ico in ICONS:
    fr_raw = frames(os.path.join(SRC, 'WINNT/system32', ico))
    fr = {w: v[0] for w, v in fr_raw.items()}
    r = {}
    r[16] = fr[16] if 16 in fr else fr[32].resize((16, 16), Image.LANCZOS)
    r[32] = fr[32] if 32 in fr else nn(r[16], 2)
    # no native 48: x3 of a native 16, else the native 32 centred (never a blurry 1.5x)
    r[48] = fr[48] if 48 in fr else (nn(fr[16], 3) if 16 in fr else pad(r[32], 48))
    for s in (22, 24):
        r[s] = pad(r[16], s)
    hi = {s: nn(im, 2) for s, im in r.items()}
    for scale, imgs in ((1, r), (2, hi)):
        for s, im in imgs.items():
            d = os.path.join(OUT, f'{s}x{s}' + ('' if scale == 1 else '@2'), 'apps')
            os.makedirs(d, exist_ok=True)
            im.save(os.path.join(d, name + '.png'), optimize=True)
    print(name, ico, ','.join(f'{w}px/{fr_raw[w][1]}bpp' for w in sorted(fr_raw)))
