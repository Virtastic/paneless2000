#!/usr/bin/env python3
# harness: explorer/props.py PropertiesDialog for a path (as paneless-explorer --properties does)
import sys
sys.path.insert(0, '/tmp/x/lib-explorer')
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gio
from model import item_from_info
from props import PropertiesDialog
gf = Gio.File.new_for_path(sys.argv[1])
it = item_from_info(gf.get_parent(), gf.query_info('standard::*,time::*,access::*', 0, None))
d = PropertiesDialog(None, [it], gf.get_parent().get_uri())
d.connect('response', lambda *a: Gtk.main_quit()); d.connect('destroy', lambda *a: Gtk.main_quit())
d.show_all(); Gtk.main()
