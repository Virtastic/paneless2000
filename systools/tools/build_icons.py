#!/usr/bin/env python3
"""Build the Windows 2000 icons used by the PANELESS System Tools.

usage: <venv>/bin/python -I build_icons.py <systools dir>          (needs Pillow)

Input:  <systools>/icon-sources/**.ico  original Win2K SP4 resources (from the same archive.org dump as
        ../icons: https://archive.org/details/icons_win2k_sp4_en), copied in with their resource names.
Output: rootfs/usr/lib/paneless-systools/icons/{16,32,16@2,32@2}/<name>.png   (private, loaded by name)
        rootfs/usr/share/icons/Win2K/{16,22,24,32,48}x*{,@2}/apps/paneless-<app>.png (launchers)
Frames: per size the deepest frame <= 8 bpp (what Win2K at 256 colours / classic shows), falling back to
the best frame available; a missing 16 px frame is the 32 px one reduced; @2 = nearest-neighbour x2.
"""
import os
import sys

from PIL import Image

A = os.path.abspath(sys.argv[1])
SRC = os.path.join(A, 'icon-sources')
PRIV = os.path.join(A, 'rootfs/usr/lib/paneless-systools/icons')
THEME = os.path.join(A, 'rootfs/usr/share/icons/Win2K')

ICONS = [
    # private name     source .ico                         used for
    ('cleanmgr',       'cleanmgr.exe_14_104.ico'),        # Disk Cleanup app
    ('cm-file',        'cleanmgr.exe_14_111.ico'),        # Temporary files / Compress old files
    ('cm-components',  'cleanmgr.exe_14_113.ico'),        # More Options: Windows components
    ('cm-programs',    'cleanmgr.exe_14_114.ico'),        # More Options: Installed programs
    ('cm-dlprog',      'occache.dll_14_100.ico'),         # Downloaded Program Files
    ('cm-tif',         'shdocvw.dll_14_12768.ico'),       # Temporary Internet Files (padlock)
    ('cm-catalog',     'ciadmin.dll_14_403.ico'),         # Catalog files for the Content Indexer
    ('recycle-empty',  'shell32.dll_14_32.ico'),
    ('recycle-full',   'shell32.dll_14_33.ico'),
    ('ntbackup',       'ntbackup.exe_14_101.ico'),        # Backup app
    ('nb-bwizard',     'ntbackup.exe_14_608.ico'),        # Welcome: Backup Wizard
    ('nb-rwizard',     'ntbackup.exe_14_609.ico'),        # Welcome: Restore Wizard
    ('nb-erd',         'ntbackup.exe_14_5165.ico'),       # Welcome: Emergency Repair Disk
    ('nb-select',      'ntbackup.exe_14_616.ico'),        # Backup tab "Click to select the check box"
    ('nb-dest',        'ntbackup.exe_14_602.ico'),        # Backup destination
    ('nb-media',       'ntbackup.exe_14_613.ico'),        # tape/file media
    ('nb-file',        'ntbackup.exe_14_606.ico'),        # file (.bkf)
    ('nb-job',         'ntbackup.exe_14_617.ico'),        # scheduled job
    ('nb-warn',        'ntbackup.exe_14_5153.ico'),
    ('magnify',        'magnify.exe_14_128.ico'),
    ('dfrg',           'dfrgres.dll_14_106.ico'),         # Disk Defragmenter
    ('dfrg-stop',      'dfrgres.dll_14_127.ico'),
    ('dfrg-volume',    'dfrgui.dll_14_203.ico'),          # volume in the list
    ('dfrg-volume2',   'dfrgui.dll_14_214.ico'),
    ('desktop',        'shell32.dll_14_35.ico'),
    ('mycomputer',     'shell32.dll_14_16.ico'),
    ('mydocs',         'mydocs.dll_14_101.ico'),
    ('netplaces',      'shell32.dll_14_18.ico'),
    ('drive-hd',       'shell32.dll_14_9.ico'),
    ('drive-removable', 'shell32.dll_14_7.ico'),
    ('drive-cd',       'shell32.dll_14_12.ico'),
    ('folder',         'shell32.dll_14_4.ico'),
    ('folder-open',    'shell32.dll_14_5.ico'),
    ('file',           'shell32.dll_14_1.ico'),
]
LAUNCHERS = {'cleanmgr': 'paneless-cleanmgr', 'ntbackup': 'paneless-ntbackup', 'magnify': 'paneless-magnify',
             'dfrg': 'paneless-dfrg'}


def frames(path):
    im = Image.open(path)
    out = {}
    for e in im.ico.entry:
        try:
            img = im.ico.frame(im.ico.entry.index(e))
        except Exception:
            continue
        out.setdefault(e.width, []).append((e.bpp or 32, img.convert('RGBA')))
    return out


def pick(fr, size):
    if size not in fr:
        return None
    cands = sorted(fr[size], key=lambda t: t[0])
    le8 = [c for c in cands if c[0] <= 8]
    return (le8[-1] if le8 else cands[-1])[1]


def get(fr, size):
    img = pick(fr, size)
    if img is None:
        for s in sorted(fr, reverse=True):
            if s > size:
                img = pick(fr, s).resize((size, size), Image.LANCZOS)
                break
            if s < size:
                img = pick(fr, s).resize((size, size), Image.NEAREST)
                break
    return img


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)


def main():
    for name, ico in ICONS:
        fr = frames(os.path.join(SRC, ico))
        for size in (16, 32):
            img = get(fr, size)
            save(img, os.path.join(PRIV, str(size), name + '.png'))
            save(img.resize((size * 2, size * 2), Image.NEAREST), os.path.join(PRIV, '%d@2' % size, name + '.png'))
        if name in LAUNCHERS:
            tn = LAUNCHERS[name]
            for size in (16, 22, 24, 32, 48):
                if size in (22, 24):
                    base = get(fr, 16)
                    img = Image.new('RGBA', (size, size))
                    img.paste(base, ((size - 16) // 2, (size - 16) // 2))
                else:
                    img = get(fr, size)
                for sc in (1, 2):
                    d = '%dx%d%s' % (size, size, '@2' if sc == 2 else '')
                    save(img.resize((size * sc, size * sc), Image.NEAREST),
                         os.path.join(THEME, d, 'apps', tn + '.png'))
    print('icons built')


if __name__ == '__main__':
    main()
