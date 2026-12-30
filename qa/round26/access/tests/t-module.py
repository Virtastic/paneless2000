#!/usr/bin/python3
"""t-module.py: a window with drawn controls for the module test (names.py --now --tree t-module.py)"""
import sys, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib
import paneless_a11y as a
w = Gtk.Window(title='module test'); b = Gtk.Box(); w.add(b)
d = Gtk.DrawingArea(); d.set_size_request(80, 80); a.control(d, 'push button', 'Whole', 'p', press=lambda: print('pressed whole', flush=True)); b.add(d)
class Mine(Gtk.DrawingArea):
    pass
m = Mine(); m.set_size_request(160, 80); m.set_can_focus(True); st = {'c': '', 'v': 3}
a.items(m, lambda: [a.item('one', 'check box', 'One', 0, 0, 20, 20, 'cpfF' + st['c']), a.item('two', 'slider', 'Two', 20, 0, 60, 20, 'f', st['v'], 0, 10)],
        lambda k: (print('pressed', k, flush=True), st.update(c='C', v=7), a.changed(m)), 'panel', 'Mine')
b.add(m); w.show_all(); m.grab_focus()
GLib.timeout_add_seconds(int(sys.argv[1]) if len(sys.argv) > 1 else 20, Gtk.main_quit); Gtk.main()
