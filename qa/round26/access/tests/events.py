"""events.py [SECONDS]: prints what the accessibility service reports (run as the logged-on user)"""
import sys, gi
gi.require_version('Atspi', '2.0')
from gi.repository import Atspi, GLib
Atspi.init()
def show(e):
    try: print(e.type, e.detail1, e.detail2, '|', e.source.get_role_name(), '|', e.source.get_name(), flush=True)
    except GLib.Error as x: print(e.type, x.message)
l = Atspi.EventListener.new(show)
for n in ('object', 'window'): l.register(n)
GLib.timeout_add_seconds(int(sys.argv[1]) if len(sys.argv) > 1 else 20, lambda: sys.exit(0))
GLib.MainLoop().run()
