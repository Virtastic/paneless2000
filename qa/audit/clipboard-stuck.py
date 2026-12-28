#!/usr/bin/python3
"""Makes Xfce's clipboard keeper believe for ever that it holds something (popups/clipkeep.py says why): a copy handed over with a time older than the copy.
As the user, in a throw-away machine.  Afterwards text copied in Notepad must still be there when Notepad is closed (up to release 21 it is gone)."""
import gi
gi.require_version('Gtk', '3.0'); gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk
w = Gtk.Invisible(); w.realize()
c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
c.set_text('stuck', -1)
w.connect('selection-received', lambda _w, d, _t: (print('answer: %d bytes' % d.get_length()), Gtk.main_quit()))
GLib.timeout_add(300, lambda: Gtk.selection_convert(w, Gdk.Atom.intern('CLIPBOARD_MANAGER', False), Gdk.Atom.intern('SAVE_TARGETS', False), 1) and False)
GLib.timeout_add(4000, Gtk.main_quit)
Gtk.main()
