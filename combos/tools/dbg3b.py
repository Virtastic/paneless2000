import sys, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
exec(open("/tmp/cb/combo3.py").read().replace("Gtk.main()", ""))
def dump():
    for t in Gtk.Window.list_toplevels():
        if t.get_name() == "gtk-combobox-popup-window" and t.get_visible():
            sw = t.get_child(); tv = sw.get_child()
            a = t.get_allocation(); g = t.get_window().get_geometry()
            print("popup alloc", a.width, a.height, "gdk", g, "req", t.get_size_request())
            print("sw alloc", sw.get_allocation().width, sw.get_allocation().height, "pol", sw.get_policy(), "min/nat h", sw.get_preferred_height(), "w", sw.get_preferred_width())
            print("tree", tv.get_preferred_width(), tv.get_preferred_height())
    sys.stdout.flush(); Gtk.main_quit()
GLib.timeout_add(2500, lambda: (dump(), False)[1])
Gtk.main()
