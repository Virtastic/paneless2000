#!/usr/bin/python3
"""Test only: a window for Narrator to read (its own process, accessibility on)."""
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
w = Gtk.Window(title="Target window")
w.set_default_size(300, 200)
b = Gtk.VBox(spacing=6)
bar = Gtk.MenuBar(); top = Gtk.MenuItem.new_with_mnemonic("_Fruit"); m = Gtk.Menu(); top.set_submenu(m)
for t in ("Apple", "Pear"): m.append(Gtk.MenuItem(label=t))
bar.append(top); b.pack_start(bar, False, False, 0)
b.pack_start(Gtk.Label(label="Please choose."), False, False, 0)
b.pack_start(Gtk.CheckButton(label="Loud"), False, False, 0)
l = Gtk.Label.new_with_mnemonic("_Name:"); e = Gtk.Entry(text="Ada"); l.set_mnemonic_widget(e); b.pack_start(l, False, False, 0); b.pack_start(e, False, False, 0)
l = Gtk.Label.new_with_mnemonic("_Secret:"); p = Gtk.Entry(visibility=False); l.set_mnemonic_widget(p); b.pack_start(l, False, False, 0); b.pack_start(p, False, False, 0)
b.pack_start(Gtk.Button(label="Go"), False, False, 0)
w.add(b); w.connect("destroy", Gtk.main_quit); w.show_all(); Gtk.main()
