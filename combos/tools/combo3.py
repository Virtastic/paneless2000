#!/usr/bin/env python3
# GTK3 combo test window (Win2K Shut Down dialog layout + Display Properties style combos).
# usage: combo3.py [popup-index]   popup-index: 0 shutdown, 1 entry combo, 2 long list, -1 none
import sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

which = int(sys.argv[1]) if len(sys.argv) > 1 else -1
w = Gtk.Window(title="Combos3")
w.set_default_size(420, 260)
g = Gtk.Grid(row_spacing=6, column_spacing=8, margin=12)
w.add(g)

g.attach(Gtk.Label(label="What do you want the computer to do?", xalign=0), 0, 0, 2, 1)
c0 = Gtk.ComboBoxText(hexpand=True)
for t in ["Log off User", "Shut down", "Restart", "Stand by", "Hibernate"]:
    c0.append_text(t)
c0.set_active(4)
g.attach(c0, 0, 1, 2, 1)

g.attach(Gtk.Label(label="Item:", xalign=0), 0, 2, 1, 1)
c1 = Gtk.ComboBoxText.new_with_entry()
for t in ["Desktop", "Active Title Bar", "Menu", "Window", "Icon"]:
    c1.append_text(t)
c1.set_active(0)
g.attach(c1, 1, 2, 1, 1)

g.attach(Gtk.Label(label="Time zone:", xalign=0), 0, 3, 1, 1)
c2 = Gtk.ComboBoxText()
for i in range(20):
    c2.append_text("(GMT+%02d:00) Zone number %d" % (i % 13, i))
c2.set_active(2)
g.attach(c2, 1, 3, 1, 1)

g.attach(Gtk.Label(label="Disabled:", xalign=0), 0, 4, 1, 1)
c3 = Gtk.ComboBoxText(sensitive=False)
c3.append_text("Center")
c3.set_active(0)
g.attach(c3, 1, 4, 1, 1)

w.connect("destroy", Gtk.main_quit)
w.show_all()
if which >= 0:
    GLib.timeout_add(800, lambda: ([c0, c1, c2][which].popup(), False)[1])
Gtk.main()
