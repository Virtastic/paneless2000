#!/usr/bin/python3
"""Test harness: rebuilds marco's Alt+Tab widget tree (src/ui/tabpopup.c) so the
CoolSwitch CSS (usr/share/paneless/alttab/marco-alttab.css) can be checked under Xvfb.
  alttab_mock.py <css> [icon-name ...]"""
import sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk

css, icons = sys.argv[1], sys.argv[2:] or ["computer", "folder", "text-x-generic",
                                           "utilities-terminal", "help-browser", "internet-web-browser"]
prov = Gtk.CssProvider()
prov.load_from_path(css)
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
win = Gtk.Window(type=Gtk.WindowType.POPUP, title="alttab")
win.get_style_context().add_class("popup")
frame = Gtk.Frame()
frame.set_shadow_type(Gtk.ShadowType.OUT)
win.add(frame)
vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
frame.add(vbox)
grid = Gtk.Grid()
grid.set_border_width(16)       # marco: gtk_container_set_border_width (grid, 16)
vbox.pack_start(grid, True, True, 0)
for i, name in enumerate(icons):
    img = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.DND)
    img.set_pixel_size(32)
    img.set_size_request(32 + 32, 32 + 32)   # INSIDE_SELECT_RECT 8 + OUTSIDE_SELECT_RECT 8 per side
    if i == 1:
        img.set_state_flags(Gtk.StateFlags.SELECTED, False)
    grid.attach(img, i % 7, i // 7, 1, 1)
lab = Gtk.Label(label="My Documents")
lab.set_margin_top(0)
vbox.pack_start(lab, False, False, 0)
win.set_position(Gtk.WindowPosition.CENTER)
win.connect("key-press-event", lambda *_: Gtk.main_quit())
win.show_all()
Gtk.main()
