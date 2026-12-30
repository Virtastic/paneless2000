#!/usr/bin/env python3
"""PANELESS HiDPI: give every bitmap a GTK3 theme uses a pixel-exact @2 copy.

GTK3 at window scale 2 draws a plain url("x.png") with cairo's bilinear filter, so the
Chicago95-derived check boxes, radio buttons, handles, notebook tabs, scrollbar arrows...
come out blurry on the Pixelbook. This writes x@2.png (nearest-neighbour double, i.e. each
Win2K pixel = 2x2) next to each referenced PNG that has none, and rewrites the CSS to
-gtk-scaled(url("x.png"), url("x@2.png")) so GTK picks the doubled bitmap at scale 2.
Idempotent; urls already inside -gtk-scaled() are left alone. 1x rendering is unchanged.

usage: gtk-theme-add-2x.py THEME_DIR [THEME_DIR...]   (e.g. /usr/share/themes/PANELESS)
"""
import os, re, sys
from PIL import Image

URL = re.compile(r'(-gtk-scaled\s*\([^;{}]*?\))|url\(\s*(["\']?)([^"\')]+?\.png)\2\s*\)')


def double(src, dst):
    if os.path.exists(dst):
        return True
    try:
        im = Image.open(src)
        im.load()
    except (OSError, ValueError):
        return False
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(dst)
    return True


def fix_css(path):
    base = os.path.dirname(path)
    s = open(path, encoding="utf-8").read()

    def sub(m):
        if m.group(1):                       # already scaled
            return m.group(0)
        rel = m.group(3)
        if "@2" in rel or rel.startswith(("/", "file:", "resource:")):
            return m.group(0)
        src = os.path.normpath(os.path.join(base, rel))
        if not os.path.isfile(src):
            return m.group(0)
        rel2 = rel[:-4] + "@2.png"
        if not double(src, os.path.join(base, rel2)):
            return m.group(0)
        return '-gtk-scaled(url("%s"), url("%s"))' % (rel, rel2)

    s2 = URL.sub(sub, s)
    if s2 != s:
        open(path, "w", encoding="utf-8").write(s2)
        return 1
    return 0


n = 0
for theme in sys.argv[1:]:
    for d in ("gtk-3.0", "gtk-4.0"):
        for root, _, files in os.walk(os.path.join(theme, d)):
            for f in files:
                if f.endswith(".css"):
                    n += fix_css(os.path.join(root, f))
print("gtk-theme-add-2x: rewrote %d css files" % n)
