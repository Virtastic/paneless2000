import sys, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk
kind = sys.argv[1]
w = Gtk.Window(title=sys.argv[2] if len(sys.argv) > 2 else 'Untitled - Notepad')
if kind == 'normal':
    w.set_default_size(472, 300)
elif kind == 'fixed':
    w.set_default_size(300, 150); w.set_resizable(False)
elif kind == 'max':
    w.set_default_size(300, 200); w.maximize()
elif kind == 'dialog':
    w.set_type_hint(Gdk.WindowTypeHint.DIALOG); w.set_default_size(411, 247); w.set_resizable(False)
w.add(Gtk.Label(label=''))
w.connect('destroy', Gtk.main_quit)
w.show_all()
Gtk.main()
