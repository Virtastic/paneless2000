#!/usr/bin/env python3
"""The three copies of the list of file endings are the same: explorer/ exts.py, and paneless-exts.h in deskmenu/ and taskbar3/."""
import os, re, sys
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../..')
sys.path.insert(0, os.path.join(P, 'explorer/rootfs/usr/lib/paneless-explorer'))
sys.dont_write_bytecode = True
import exts
bad = 0
for f in ('deskmenu/rootfs/usr/local/lib/paneless/deskmenu/paneless-exts.h', 'taskbar3/rootfs/usr/local/lib/paneless/taskbar/paneless-exts.h'):
    s = open(os.path.join(P, f)).read()
    for name, want in (('WINDOWS', exts.EXT_NAMES), ('ALWAYS', exts.ALWAYS), ('LIBRARY', exts.LIBRARY), ('NOOPEN', exts.NOOPEN)):
        if set(re.search('EXTS_%s "(.*)"' % name, s)[1].split()) != set(want):
            bad += 1
            print('different:', f, name)
print('FAIL' if bad else 'PASS')
sys.exit(bad)
