#!/usr/bin/env python3
# harness: a cpl2 Win2K-template sub-dialog (w2kdlg.dialog) on its own: subdlg.py MODULE DLG_ID
import os, sys
sys.path.insert(0, os.environ.get('PANELESS_CPL2_LIB', '/usr/lib/paneless/cpl2'))
from cplbase import Gtk
import w2kdlg
d = w2kdlg.dialog(None, sys.argv[1], sys.argv[2])
d.connect('response', lambda *a: Gtk.main_quit()); d.connect('destroy', lambda *a: Gtk.main_quit())
d.show_all(); Gtk.main()
