#!/usr/bin/env python3
# helpbtn demo: "Dlg Help" (DIALOG, MOVE|CLOSE, helpbtn) / "Dlg Plain" (same, no helpbtn) /
# "Normal Help" (NORMAL window that asks for help: must keep _ [] X and get no ?)
import sys, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk
import paneless_helpbtn
which = sys.argv[1] if len(sys.argv) > 1 else 'dlg'
w = Gtk.Window(title={'dlg': 'Dlg Help', 'plain': 'Dlg Plain', 'normal': 'Normal Help'}[which])
w.set_default_size(300, 160)
if which != 'normal':
    w.set_type_hint(Gdk.WindowTypeHint.DIALOG); w.set_resizable(False)
    w.connect('realize', lambda x: x.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
c = Gtk.CheckButton(label='Show window contents while dragging')
c.set_tooltip_text('Shows the contents of a window while you drag it.')
paneless_helpbtn.set_help(c, 'Specifies whether the contents of a window are displayed while you move the window.')
b.pack_start(c, False, False, 0)
e = Gtk.Entry(); e.set_tooltip_text('Type the name of a program, folder, document, or Internet resource, and Windows will open it for you.')
b.pack_start(e, False, False, 0)
b.pack_start(Gtk.Label(label='Label without help'), False, False, 0)
w.add(b)
if which != 'plain':
    paneless_helpbtn.enable(w)
w.connect('destroy', Gtk.main_quit)
w.show_all(); Gtk.main()
