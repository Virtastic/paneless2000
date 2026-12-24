import sys, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
exec(open("/tmp/cb/combo3.py").read().replace("Gtk.main()", ""))
def dump():
    for c in c0.get_cells():
        print("cell", type(c).__name__, "xpad", c.props.xpad, "ypad", c.props.ypad, "h", c.get_preferred_height(c0))
    for t in Gtk.Window.list_toplevels():
        if t.get_name() == "gtk-combobox-popup-window" and t.get_visible():
            sw = t.get_child(); tv = sw.get_child()
            print("popup", t.get_allocation().width, t.get_allocation().height, "tree pref", tv.get_preferred_height())
            p = Gtk.TreePath.new_from_string("0"); col = tv.get_column(0)
            print("cell area", tv.get_cell_area(p, col).height, tv.get_background_area(p, col).height, "cols", len(tv.get_columns()))
            print("vsep", tv.style_get_property("vertical-separator"), "hsep", tv.style_get_property("horizontal-separator"))
            for c in col.get_cells(): print(" colcell", type(c).__name__, c.props.xpad, c.props.ypad, c.get_preferred_height(tv))
    sys.stdout.flush(); Gtk.main_quit()
GLib.timeout_add(2500, lambda: (dump(), False)[1])
Gtk.main()
