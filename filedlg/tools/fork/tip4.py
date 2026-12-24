#!/usr/bin/python3
import sys, gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib
txt = sys.argv[1] if len(sys.argv) > 1 else 'Displays a keyboard that is controlled by a mouse or switch input device.'
app = Gtk.Application(application_id='x.tip4')
def act(a):
    w = Gtk.ApplicationWindow(application=a, title='tip4'); w.set_default_size(420, 120)
    b = Gtk.Button(label='On-Screen Keyboard'); b.set_tooltip_text(txt); b.set_halign(1); b.set_valign(1)
    b.set_margin_start(10); b.set_margin_top(10); w.set_child(b); w.present()
import os
if os.environ.get('TIPCSS'):
    from gi.repository import Gdk
    def _css(a):
        pr=Gtk.CssProvider(); pr.load_from_string(os.environ['TIPCSS'])
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), pr, 800)
    app.connect('startup', _css)
app.connect('activate', act); app.run([])
