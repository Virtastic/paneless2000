#!/usr/bin/python3
"""Runs in the harness: clicks every check box and radio button of the pages whose group box comes last in the template."""
import sys, time
sys.path.insert(0, '/usr/lib/paneless-accessories')
from w2k.common import Gtk, Gdk
from w2k.res import w2kdlg
from gi.repository import Gdk as G
m = w2kdlg()
def spin(t):
    e = time.time() + t
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.01)
for mod, n in (('msdxm', 125), ('msdxm', 126), ('msdxm', 135), ('msdxm', 1102), ('sigtab', 102), ('calc', 101), ('magnify', 102), ('wordpad', 158)):
    try: p = m.DlgPage(mod, n)
    except Exception as e: print(mod, n, e); continue
    w = Gtk.Window(); w.add(p); w.show_all(); spin(.4); dead = []; seen = 0
    for cid, b in p.w.items():
        if isinstance(b, Gtk.ToggleButton) and b.get_mapped() and b.get_sensitive():
            seen += 1; a = b.get_allocation(); hit = []
            b.connect('button-press-event', lambda *_: hit.append(1))
            _, ox, oy = w.get_window().get_origin(); x, y = ox + a.x + 6, oy + a.y + a.height // 2
            win = Gdk.Display.get_default().get_default_seat().get_pointer(); win.warp(Gdk.Screen.get_default(), x, y); spin(.05)
            at = win.get_window_at_position()[0]; u = at and at.get_user_data() if hasattr(at, 'get_user_data') else None
            import subprocess
            ev = Gtk.get_event_widget
            q = at and [c for c in p.get_children() if isinstance(c, m.GroupBox) and c.get_has_window() and c.get_window() == at]
            if q: dead.append(b.get_label())
    print(mod, n, 'check boxes', seen, 'covered', len(dead), dead[:3]); w.destroy(); spin(.05)
