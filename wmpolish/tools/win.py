#!/usr/bin/env python3
# wmpolish test windows: normal | fixed (Calculator-like: minimize, no maximize, fixed size) |
# dlg (DIALOG, MOVE|CLOSE, non-resizable) | rdlg (resizable dialog, no min/max)
import sys, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk
which = sys.argv[1] if len(sys.argv) > 1 else 'normal'
w = Gtk.Window(title={'normal': 'Untitled - Notepad', 'fixed': 'Calculator', 'dlg': 'Display Properties', 'rdlg': 'Resizable Dialog'}[which])
w.set_default_size(320, 200)
if which == 'fixed':
    w.set_resizable(False)
    w.connect('realize', lambda x: x.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.MINIMIZE | Gdk.WMFunction.CLOSE))
elif which == 'dlg':
    w.set_type_hint(Gdk.WindowTypeHint.DIALOG); w.set_resizable(False)
    w.connect('realize', lambda x: x.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
elif which == 'rdlg':
    w.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    w.connect('realize', lambda x: x.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.RESIZE | Gdk.WMFunction.CLOSE))
b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
b.pack_start(Gtk.Label(label='wmpolish test window'), False, False, 0)
w.add(b)
w.connect('destroy', Gtk.main_quit)
w.show_all(); Gtk.main()
