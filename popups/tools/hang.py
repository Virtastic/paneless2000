#!/usr/bin/python3
"""A window that can stop responding: SIGSTOP this process and marco's ping times out. usage: hang.py [title] [icon]"""
import gi, sys, os; gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
w = Gtk.Window(title=sys.argv[1] if len(sys.argv) > 1 else 'Untitled - Notepad'); w.set_default_size(420, 260); w.set_icon_name(sys.argv[2] if len(sys.argv) > 2 else 'accessories-text-editor')
w.set_wmclass('notepad', 'Notepad')
t = Gtk.TextView(); w.add(t); w.connect('destroy', Gtk.main_quit); w.show_all(); open('/tmp/t/hang.pid', 'w').write(str(os.getpid())); Gtk.main()
