#!/usr/bin/env python3
# dump the CSS node tree + allocations of every toplevel after popping up combo N
import sys, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
sys.argv = [sys.argv[0]] + sys.argv[1:]
exec(open("/tmp/cb/combo3.py").read().replace("Gtk.main()", ""))
def walk(wd, d=0):
    a = wd.get_allocation()
    print("  " * d + wd.get_style_context().to_string(Gtk.StyleContextPrintFlags.RECURSE).splitlines()[0] if False else "  " * d + "%s %s %dx%d+%d+%d" % (type(wd).__name__, wd.get_style_context().get_path().to_string().split(' ')[-1], a.width, a.height, a.x, a.y))
    if isinstance(wd, Gtk.Container):
        for c in wd.get_children(): walk(c, d + 1)
def dump():
    for t in Gtk.Window.list_toplevels():
        if t.get_visible():
            o = t.get_window().get_origin() if t.get_window() else None
            print("== toplevel", t.get_title(), o)
            print(t.get_style_context().to_string(Gtk.StyleContextPrintFlags.RECURSE | Gtk.StyleContextPrintFlags.SHOW_STYLE)[:0])
            walk(t)
    sys.stdout.flush(); Gtk.main_quit()
GLib.timeout_add(2000, lambda: (dump(), False)[1])
Gtk.main()
