#!/usr/bin/python3
"""Menu animations of Word, Excel and PowerPoint, seen on the screen: opens the Tools menu for each choice in ~/.config/paneless/office.ini and measures how
much of it is drawn, picture by picture.  In a throw-away machine, as the user, Word open at the upper left corner (1x):  animation.py X Y
(X Y: the middle of "Tools" in the menu bar)"""
import configparser
import ctypes
import os
import sys
import time

import gi
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib

INI = os.path.expanduser('~/.config/paneless/office.ini')
X, T = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXtst.so.6')
X.XOpenDisplay.restype = ctypes.c_void_p
D = ctypes.c_void_p(X.XOpenDisplay(None))
Gdk.init([])
root = Gdk.get_default_root_window()
x, y = int(sys.argv[1]), int(sys.argv[2])
box = (x - 20, y + 9, 190, 300)


def click(px, py):
    T.XTestFakeMotionEvent(D, -1, px, py, ctypes.c_ulong(0))
    for d in (1, 0):
        T.XTestFakeButtonEvent(D, 1, d, ctypes.c_ulong(0))
    X.XFlush(D)


def shot():
    p = Gdk.pixbuf_get_from_window(root, *box)
    return p.get_pixels(), p.get_rowstride(), p.get_n_channels()


def seen(a, b):
    """width and height of what changed"""
    (pa, row, n), pb = a, b[0]
    if pa == pb:
        return 0, 0
    rows = [i for i in range(box[3]) if pa[i * row:(i + 1) * row] != pb[i * row:(i + 1) * row]]
    cols = [c for c in range(0, box[2], 4) if any(pa[i * row + c * n:i * row + c * n + 3] != pb[i * row + c * n:i * row + c * n + 3] for i in rows[::3])]
    return (max(cols) - min(cols) + 4 if cols else 0), rows[-1] - rows[0] + 1


bad = 0
for mode in ('none', 'slide', 'unfold'):
    c = configparser.ConfigParser(interpolation=None)
    c.read(INI)
    if not c.has_section('menus'):
        c.add_section('menus')
    c.set('menus', 'animation', mode)
    with open(INI, 'w') as f:
        c.write(f)
    time.sleep(0.5)
    before, frames, t0 = shot(), [], None
    click(x, y)
    end = time.time() + 0.9
    while time.time() < end:
        frames.append((time.time(), shot()))
    sizes = []
    for t, f in frames:
        s = seen(before, f)
        if s != (0, 0) and (not sizes or sizes[-1] != s):
            sizes.append(s)
    full = sizes[-1] if sizes else (0, 0)
    part = [s for s in sizes if s[1] < full[1] * 0.95 and s[1] > 12]
    ok = full[1] > 200 and {'none': not part, 'slide': len(part) > 1 and all(w > full[0] * 0.9 for w, _ in part),
                            'unfold': len(part) > 1 and any(w < full[0] * 0.8 for w, _ in part)}[mode]
    print('%-4s %s: %d pictures, %s' % ('ok' if ok else 'FAIL', mode, len(frames), sizes), flush=True)
    bad += not ok
    click(x + 400, y - 20)
    time.sleep(0.6)
sys.exit(bool(bad))
