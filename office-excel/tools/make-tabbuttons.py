#!/usr/bin/env python3
"""Excel 2000's four buttons beside the sheet tabs: the arrows (measured on refs/excel2000-empty-sheet-versionmuseum.gif)
and svt/ui/tabbuttons.ui made from the stock file:  make-tabbuttons.py STOCK_TABBUTTONS.UI"""
import re, sys, os
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "rootfs/usr/")
ART = os.path.join(HERE, "../../theme-fixes/rootfs/usr/share/themes/PANELESS/gtk-3.0/assets/")
left = {(3 + x, 4 + y) for x in range(5) for y in range(-x, x + 1)}          # the point at x 3, the back at x 7
right = {(10 - x, y) for x, y in left}
bar = lambda x: {(x, y) for y in range(9)}
for name, dots in (("first", left | bar(1)), ("prev", left), ("next", right), ("last", right | bar(9))):
    im = Image.new("RGBA", (13, 9), (0, 0, 0, 0))
    for p in dots: im.putpixel(p, (0, 0, 0, 255))
    im.save(ART + "paneless-sheet-%s.png" % name); im.resize((26, 18), 0).save(ART + "paneless-sheet-%s@2.png" % name)
s = open(sys.argv[1]).read()
s = re.sub(r'(?s)  <object class="GtkImage".*?</object>\n', "", s)
s = re.sub(r' *<property name="(image|always-show-image)">.*?</property>\n', "", s)
s = re.sub(r'<property name="margin-(start|end)">6</property>', r'<property name="margin-\1">0</property>', s)
for b in ("first", "prev", "next", "last"):
    s = re.sub(r'(?s)(id="%s".*?)<class name="small-button"/>' % b, r'\1<class name="paneless-sheet"/>\n          <class name="paneless-sheet-%s"/>' % b, s, count=1)
# Excel 2000 has no button for a new sheet (Insert > Worksheet): it sits in a box that is never shown
m = re.search(r'(?s)    <child>\n      <object class="GtkButton" id="add">.*?    </child>\n', s)
inner = m.group(0).replace('    <child>\n', '        <child>\n', 1)
s = s.replace(m.group(0), '    <child>\n      <object class="GtkBox" id="paneless-hidden">\n        <property name="visible">False</property>\n        <property name="no-show-all">True</property>\n' + inner + '      </object>\n    </child>\n')
out = ROOT + "lib/libreoffice/share/config/soffice.cfg/svt/ui/"; os.makedirs(out, exist_ok=True); open(out + "tabbuttons.ui", "w").write(s)
