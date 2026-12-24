#!/usr/bin/python3
# GTK3 tooltip test window: a button at a known place with the Win2K ref's tooltip text.
import sys, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
txt = sys.argv[1] if len(sys.argv) > 1 else 'Displays a keyboard that is controlled by a mouse or switch input device.'
w = Gtk.Window(title='tip3'); w.set_default_size(420, 120); w.move(20, 20)
b = Gtk.Button(label='On-Screen Keyboard'); b.set_tooltip_text(txt)
f = Gtk.Fixed(); f.put(b, 10, 10); w.add(f); w.connect('destroy', Gtk.main_quit); w.show_all(); Gtk.main()
