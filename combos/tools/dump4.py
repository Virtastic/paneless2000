import sys, gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib
src = open("/tmp/cb/combo4.py").read().replace("app.run([])", "")
src = src.replace("    w.present()", "    w.present(); globals()['D0'] = d0")
exec(src)
def walk(wd, d=0):
    if d > 14: return
    print("  " * d + "%s.%s %dx%d m=%d/%d" % (wd.get_css_name(), ".".join(wd.get_css_classes()), wd.get_width(), wd.get_height(), wd.get_margin_start(), wd.get_margin_top()))
    c = wd.get_first_child()
    n = 0
    while c and n < 3:
        walk(c, d + 1); c = c.get_next_sibling(); n += 1
def dump():
    walk(D0); sys.stdout.flush(); app.quit(); return False
app.connect("activate", lambda a: GLib.timeout_add(2500, dump))
app.run([])
