#!/usr/bin/env python3
# GTK4 combo test window: GtkDropDown (modern) + GtkComboBoxText (deprecated, still used).
# usage: combo4.py [popup-index]  0 dropdown, 1 combo text, 2 long dropdown, -1 none
import sys
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib

which = int(sys.argv[1]) if len(sys.argv) > 1 else -1
app = Gtk.Application(application_id="org.paneless.Combos4")

def activate(app):
    w = Gtk.ApplicationWindow(application=app, title="Combos4")
    w.set_default_size(420, 260)
    g = Gtk.Grid(row_spacing=6, column_spacing=8, margin_start=12, margin_end=12, margin_top=12, margin_bottom=12)
    w.set_child(g)
    g.attach(Gtk.Label(label="What do you want the computer to do?", xalign=0), 0, 0, 2, 1)
    d0 = Gtk.DropDown.new_from_strings(["Log off User", "Shut down", "Restart", "Stand by", "Hibernate"])
    d0.set_selected(4); d0.set_hexpand(True)
    g.attach(d0, 0, 1, 2, 1)
    g.attach(Gtk.Label(label="Item:", xalign=0), 0, 2, 1, 1)
    c1 = Gtk.ComboBoxText()
    for t in ["Desktop", "Active Title Bar", "Menu", "Window", "Icon"]:
        c1.append_text(t)
    c1.set_active(0)
    g.attach(c1, 1, 2, 1, 1)
    g.attach(Gtk.Label(label="Time zone:", xalign=0), 0, 3, 1, 1)
    d2 = Gtk.DropDown.new_from_strings(["(GMT+%02d:00) Zone number %d" % (i % 13, i) for i in range(20)])
    d2.set_selected(2)
    g.attach(d2, 1, 3, 1, 1)
    w.present()
    if which >= 0:
        def pop():
            [lambda: d0.activate(), lambda: c1.popup(), lambda: d2.activate()][which]()
            return False
        GLib.timeout_add(800, pop)

app.connect("activate", activate)
app.run([])
