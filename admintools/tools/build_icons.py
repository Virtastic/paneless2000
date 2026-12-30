#!/usr/bin/env python3
"""Build the Windows 2000 icons used by the PANELESS Administrative Tools.

usage: python -I build_icons.py <admintools dir>        (needs Pillow)

Inputs (all in <admintools>/icon-sources):
  WINNT/..., Program Files/...  original Win2K SP4 .ico resources (same dump as ../icons,
                                https://archive.org/details/icons_win2k_sp4_en)
  toolbar/*.png                 16x16 MMC toolbar glyphs cropped pixel-exact from Win2K
                                screenshots (MMC toolbar images are bitmap strips, not icon
                                resources, so they are not in the dump); colours snapped to
                                the 16-colour VGA palette, button face made transparent.
Outputs:
  rootfs/usr/local/share/paneless/admintools/icons/{16,32,16@2,32@2}/<name>.png
      private tree/list/toolbar icons, loaded by file name by the tools
  rootfs/usr/share/icons/Win2K/{16,22,24,32,48}x*{,@2}/apps/paneless-admin-*.png
      launcher icons for the .desktop files (Win2K icon theme overlay)
Frame choice = icons/tools/build_theme.py: per size the deepest frame <= 8 bpp; a missing
32 px frame is the 16 px one doubled nearest-neighbour; @2 = nearest-neighbour x2.
"""
import io
import os
import struct
import sys

from PIL import Image

A = os.path.abspath(sys.argv[1])
SRC = os.path.join(A, 'icon-sources')
PRIV = os.path.join(A, 'rootfs/usr/local/share/paneless/admintools/icons')
THEME = os.path.join(A, 'rootfs/usr/share/icons/Win2K')
S32 = 'WINNT/system32/'
MSI = 'Program Files/Common Files/Microsoft Shared/MSInfo/'

# private name           source .ico                           Windows 2000 item
ICONS = [
    ('compmgmt',         S32 + 'mycomput.dll_14_204.ico'),   # Computer Management (Local)
    ('systools',         S32 + 'mycomput.dll_14_201.ico'),   # System Tools
    ('svcapps',          S32 + 'mycomput.dll_14_203.ico'),   # Services and Applications
    ('storage',          S32 + 'mycomput.dll_14_222.ico'),   # Storage
    ('devmgr',           S32 + 'devmgr.dll_14_201.ico'),     # Device Manager / computer root
    ('diskmgmt-app',     S32 + 'dmdskres.dll_14_344.ico'),   # Disk Management console
    ('disk',             S32 + 'dmdskres.dll_14_364.ico'),   # Disk Management node / basic disk
    ('disk-cd',          S32 + 'dmdskres.dll_14_370.ico'),   # CD-ROM in Disk Management
    ('volume',           S32 + 'dmdskres.dll_14_362.ico'),   # volume list entry
    ('services',         S32 + 'filemgmt.dll_14_236.ico'),   # Services (gears)
    ('shares',           S32 + 'filemgmt.dll_14_237.ico'),   # Shared Folders
    ('eventvwr',         S32 + 'eventvwr.exe_14_101.ico'),   # Event Viewer
    ('eventlog',         S32 + 'els.dll_14_308.ico'),
    ('eventlog-log',     S32 + 'els.dll_14_100.ico'),        # log node (notebook)        # Application/Security/System Log
    ('ev-up',            S32 + 'els.dll_14_101.ico'),        # Event Properties: previous
    ('ev-down',          S32 + 'els.dll_14_102.ico'),        # Event Properties: next
    ('ev-copy',          S32 + 'els.dll_14_103.ico'),        # Event Properties: copy
    ('ev-up-dis',        S32 + 'els.dll_14_104.ico'),
    ('ev-down-dis',      S32 + 'els.dll_14_105.ico'),
    ('ev-info',          S32 + 'user32.dll_14_104.ico'),     # Information
    ('ev-warning',       S32 + 'user32.dll_14_101.ico'),     # Warning
    ('ev-error',         S32 + 'user32.dll_14_103.ico'),     # Error
    ('ev-success',       S32 + 'shell32.dll_14_45.ico'),     # Success Audit (key)
    ('ev-failure',       S32 + 'shell32.dll_14_48.ico'),     # Failure Audit (padlock)
    ('perflogs',         S32 + 'smlogcfg.dll_14_220.ico'),   # Performance Logs and Alerts
    ('lusrmgr',          S32 + 'localsec.dll_14_5106.ico'),  # Local Users and Groups
    ('user',             S32 + 'localsec.dll_14_5104.ico'),
    ('group',            S32 + 'localsec.dll_14_5111.ico'),
    ('folder',           S32 + 'localsec.dll_14_5034.ico'),
    ('folder-open',      S32 + 'localsec.dll_14_5035.ico'),
    ('removable',        S32 + 'ntmsmgr.dll_14_208.ico'),    # Removable Storage
    ('defrag',           S32 + 'dfrgres.dll_14_106.ico'),    # Disk Defragmenter
    ('logdrives',        S32 + 'logdrive.dll_14_1014.ico'),  # Logical Drives
    ('drive-hd',         S32 + 'shell32.dll_14_9.ico'),
    ('drive-cd',         S32 + 'shell32.dll_14_12.ico'),
    ('drive-removable',  S32 + 'shell32.dll_14_8.ico'),
    ('drive-net',        S32 + 'logdrive.dll_14_1016.ico'),
    ('indexing',         S32 + 'ciadmin.dll_14_403.ico'),    # Indexing Service
    ('sysinfo',          MSI + 'msinfo32.dll_14_212.ico'),   # System Information node
    ('msinfo32',         MSI + 'msinfo32.exe_14_128.ico'),   # System Information app
    ('mmc',              S32 + 'mmc.exe_14_128.ico'),
    ('appwindow',        S32 + 'shell32.dll_14_3.ico'),
    ('regedit',          'WINNT/regedit.exe_14_100.ico'),    # Registry Editor
    ('reg-computer',     'WINNT/regedit.exe_14_201.ico'),
    ('reg-folder',       S32 + 'shell32.dll_14_4.ico'),     # closed key: shell folder (8 bpp, yellow)
    ('reg-folder-open',  'WINNT/regedit.exe_14_204.ico'),
    ('reg-sz',           'WINNT/regedit.exe_14_205.ico'),    # "ab"
    ('reg-bin',          'WINNT/regedit.exe_14_206.ico'),    # "011"
    # Device Manager class icons (setupapi.dll unless noted)
    ('dev-monitor',      S32 + 'setupapi.dll_14_1.ico'),
    ('dev-mouse',        S32 + 'setupapi.dll_14_2.ico'),
    ('dev-keyboard',     S32 + 'setupapi.dll_14_3.ico'),
    ('dev-printer',      S32 + 'setupapi.dll_14_4.ico'),
    ('dev-net',          S32 + 'setupapi.dll_14_5.ico'),
    ('dev-display',      S32 + 'setupapi.dll_14_7.ico'),
    ('dev-hdc',          S32 + 'setupapi.dll_14_9.ico'),
    ('dev-scsi',         S32 + 'setupapi.dll_14_10.ico'),
    ('dev-pcmcia',       S32 + 'setupapi.dll_14_11.ico'),
    ('dev-unknown',      S32 + 'setupapi.dll_14_18.ico'),
    ('dev-usb',          S32 + 'setupapi.dll_14_20.ico'),
    ('dev-wireless',     S32 + 'setupapi.dll_14_22.ico'),
    ('dev-ports',        S32 + 'setupapi.dll_14_23.ico'),
    ('dev-hid',          S32 + 'setupapi.dll_14_24.ico'),
    ('dev-smartcard',    S32 + 'setupapi.dll_14_25.ico'),
    ('dev-1394',         S32 + 'setupapi.dll_14_26.ico'),
    ('dev-computer',     S32 + 'setupapi.dll_14_27.ico'),
    ('dev-floppy',       S32 + 'setupapi.dll_14_50.ico'),
    ('dev-cdrom',        S32 + 'setupapi.dll_14_51.ico'),
    ('dev-disk',         S32 + 'setupapi.dll_14_53.ico'),
    ('dev-system',       S32 + 'setupapi.dll_14_54.ico'),
    ('dev-processor',    S32 + 'setupapi.dll_14_159.ico'),
    ('ovl-problem',      S32 + 'setupapi.dll_14_500.ico'),   # yellow "!"
    ('ovl-disabled',     S32 + 'setupapi.dll_14_501.ico'),   # red "X"
    ('ovl-info',         S32 + 'setupapi.dll_14_502.ico'),   # blue "i"
    ('dev-sound',        S32 + 'mmsys.cpl_14_3004.ico'),
    ('dev-modem',        S32 + 'mdminst.dll_14_5100.ico'),
    ('dev-battery',      S32 + 'batt.dll_14_2.ico'),
    ('dev-imaging',      S32 + 'sti_ci.dll_14_IMAGEICON.ico'),
    ('dev-infrared',     S32 + 'irclass.dll_14_103.ico'),
]

# launcher icons in the Win2K theme: theme name -> private name
LAUNCHERS = {
    'paneless-admin-compmgmt': 'compmgmt',
    'paneless-admin-devmgmt': 'devmgr',
    'paneless-admin-diskmgmt': 'diskmgmt-app',
    'paneless-admin-services': 'services',
    'paneless-admin-eventvwr': 'eventvwr',
    'paneless-admin-regedit': 'regedit',
    'paneless-admin-msinfo32': 'msinfo32',
}

# Hand-drawn 16x16 toolbar glyphs (MMC / Services snap-in bitmaps; not in the dump).
# k = black, g = dark green (0,128,0), G = green (0,255,0), . = transparent
DRAWN = {
    'tb-start': [
        '................', '................', '................', '......k.........',
        '......kk........', '......kkk.......', '......kkkk......', '......kkkkk.....',
        '......kkkk......', '......kkk.......', '......kk........', '......k.........',
        '................', '................', '................', '................'],
    'tb-stop': [
        '................', '................', '................', '................',
        '....kkkkkkkk....', '....kkkkkkkk....', '....kkkkkkkk....', '....kkkkkkkk....',
        '....kkkkkkkk....', '....kkkkkkkk....', '....kkkkkkkk....', '....kkkkkkkk....',
        '................', '................', '................', '................'],
    'tb-pause': [
        '................', '................', '................', '.....kk..kk.....',
        '.....kk..kk.....', '.....kk..kk.....', '.....kk..kk.....', '.....kk..kk.....',
        '.....kk..kk.....', '.....kk..kk.....', '.....kk..kk.....', '.....kk..kk.....',
        '................', '................', '................', '................'],
    'tb-restart': [
        '................', '................', '................', '................',
        '..kkkkkkk..k....', '..kkkkkkk..kk...', '..kkkkkkk..kkk..', '..kkkkkkk..kkkk.',
        '..kkkkkkk..kkk..', '..kkkkkkk..kk...', '..kkkkkkk..k....', '................',
        '................', '................', '................', '................'],
    'tb-uparrow': [  # arrow drawn on top of the folder for "Up one level"
        '................', '................', '................', '................',
        '................', '.......k........', '......kkk.......', '.....kkkkk......',
        '.......k........', '.......k........', '.......kkkk.....', '................',
        '................', '................', '................', '................'],
}
PAL = {'k': (0, 0, 0, 255), 'g': (0, 128, 0, 255), 'G': (0, 255, 0, 255)}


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
            one = struct.pack('<HHH', 0, 1, 1) + struct.pack(
                '<BBBBHHII', *struct.unpack('<BBBBHHI', ent[:12]), 22) + data
            best[w] = (score, one, real)
    res = {}
    for w, (score, one, real) in best.items():
        im = Image.open(io.BytesIO(one))
        im.load()
        res[w] = (im.convert('RGBA'), real)
    return res


def nn(im, f):
    return im.resize((im.width * f, im.height * f), Image.NEAREST)


def pad(im, size):
    c = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    c.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    return c


def save_priv(name, i16, i32):
    for d, im in (('16', i16), ('32', i32), ('16@2', nn(i16, 2)), ('32@2', nn(i32, 2))):
        p = os.path.join(PRIV, d)
        os.makedirs(p, exist_ok=True)
        im.save(os.path.join(p, name + '.png'), optimize=True)


def drawn(rows):
    im = Image.new('RGBA', (16, 16), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in PAL:
                im.putpixel((x, y), PAL[ch])
    return im


def enable_arrow(im):
    """Disabled MMC glyph (grey + white emboss) -> enabled glyph (black)."""
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = im.getpixel((x, y))
            if a and (r, g, b) == (128, 128, 128):
                out.putpixel((x, y), (0, 0, 0, 255))
    return out


log = []
store = {}
for name, rel in ICONS:
    fr_raw = frames(os.path.join(SRC, rel))
    fr = {w: v[0] for w, v in fr_raw.items()}
    i16 = fr[16] if 16 in fr else fr[32].resize((16, 16), Image.LANCZOS)
    i32 = fr[32] if 32 in fr else nn(i16, 2)
    i48 = fr[48] if 48 in fr else (nn(fr[16], 3) if 16 in fr else pad(i32, 48))
    store[name] = (i16, i32, i48)
    save_priv(name, i16, i32)
    log.append('%s\t%s\t%s' % (name, rel, ','.join('%dpx/%dbpp' % (w, fr_raw[w][1])
                                                    for w in sorted(fr_raw))))

# toolbar glyphs
tb = os.path.join(SRC, 'toolbar')
glyphs = {
    # enabled Back / Up: cyan arrow, yellow folder (Win2K MMC, cropped from a Win2K capture)
    'tb-back': Image.open(os.path.join(tb, 'back.png')).convert('RGBA'),
    'tb-forward': Image.open(os.path.join(tb, 'back.png')).convert('RGBA').transpose(
        Image.FLIP_LEFT_RIGHT),
    'tb-up': Image.open(os.path.join(tb, 'up.png')).convert('RGBA'),
    # disabled states as Win2K draws them (grey + white emboss), cropped too
    'tb-back-dis': Image.open(os.path.join(tb, 'back_dis.png')).convert('RGBA'),
    'tb-forward-dis': Image.open(os.path.join(tb, 'fwd_dis.png')).convert('RGBA'),
    'tb-up-dis': Image.open(os.path.join(tb, 'up_dis.png')).convert('RGBA'),
    'tb-properties': Image.open(os.path.join(tb, 'properties.png')).convert('RGBA'),
    'tb-export': Image.open(os.path.join(tb, 'export.png')).convert('RGBA'),
    'tb-help': Image.open(os.path.join(tb, 'help.png')).convert('RGBA'),
    'tb-scan': Image.open(os.path.join(tb, 'scan.png')).convert('RGBA'),
    'tb-showtree': Image.open(os.path.join(tb, 'showtree_dm.png')).convert('RGBA'),
    'tb-refresh': Image.open(os.path.join(tb, 'refresh.png')).convert('RGBA'),
}
for k, rows in DRAWN.items():
    glyphs[k] = drawn(rows)
glyphs.pop('tb-uparrow')
for k, im in glyphs.items():
    save_priv(k, im, nn(im, 2))
    log.append('%s\ttoolbar\t16px' % k)

# launcher icons into the Win2K theme overlay
for tname, pname in LAUNCHERS.items():
    i16, i32, i48 = store[pname]
    r = {16: i16, 22: pad(i16, 22), 24: pad(i16, 24), 32: i32, 48: i48}
    for s, im in r.items():
        for scale, img in ((1, im), (2, nn(im, 2))):
            d = os.path.join(THEME, '%dx%d%s' % (s, s, '' if scale == 1 else '@2'), 'apps')
            os.makedirs(d, exist_ok=True)
            img.save(os.path.join(d, tname + '.png'), optimize=True)

with open(os.path.join(A, 'icon-sources', 'BUILD-LOG.tsv'), 'w') as f:
    f.write('name\tsource\tnative frames\n' + '\n'.join(log) + '\n')
print('%d icons, %d toolbar glyphs, %d launchers' % (len(ICONS), len(glyphs), len(LAUNCHERS)))
