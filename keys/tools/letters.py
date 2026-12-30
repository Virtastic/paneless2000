#!/usr/bin/python3
"""Test dialogs for the plain-letter rule: letters.py KIND [wait-ms]. Prints which button answered."""
import sys, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib
kind = sys.argv[1]
if kind == 'polkit':
    GLib.set_prgname('polkit-test-agent')
T = {'plain': ('Notepad', 'Do you want to save the changes?'), 'delete': ('Explorer', 'Are you sure you want to send "a" to the Recycle Bin?'),
     'format': ('Format A:', 'Continue?'), 'allow': ('Claude', 'Do you want to allow this?'), 'class': ('Notepad', 'Save?'),
     'btnclass': ('Notepad', 'Save?'), 'polkit': ('Notepad', 'Continue?'), 'info': ('Notepad', 'Information about this'), }
d = Gtk.Dialog(title=T[kind][0])
d.get_content_area().add(Gtk.Label(label=T[kind][1]))
for t, r in (('_Yes', 1), ('_No', 2)):
    b = d.add_button(t, r)
d.set_default_response(2)
if kind == 'class':
    d.get_style_context().add_class('paneless-no-letter-keys')
if kind == 'btnclass':
    b.get_style_context().add_class('paneless-no-letter-keys')
GLib.timeout_add(int(sys.argv[2]) if len(sys.argv) > 2 else 4000, lambda: d.response(99))
d.show_all()
print(kind, {1: 'YES pressed', 2: 'NO pressed', 99: 'not answered'}.get(d.run(), 'closed'), flush=True)
