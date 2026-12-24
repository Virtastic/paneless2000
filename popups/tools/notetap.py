#!/usr/bin/python3
"""Log every Notify call that reaches org.freedesktop.Notifications (app, icon, summary, body, actions, hints, timeout)."""
import dbus, sys
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
DBusGMainLoop(set_as_default=True); b = dbus.SessionBus()
b.call_blocking('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus.Monitoring', 'BecomeMonitor', 'asu', (["interface='org.freedesktop.Notifications',member='Notify'"], 0)) if 0 else None
b.add_match_string("eavesdrop=true,interface='org.freedesktop.Notifications',member='Notify'")
def f(c, m):
    if m.get_member() == 'Notify':
        a = m.get_args_list(); print([str(a[0]), str(a[2]), str(a[3]), str(a[4]), [str(x) for x in a[5]], {str(k): str(v)[:60] for k, v in a[6].items()}, int(a[7])], flush=True)
b.add_message_filter(f); GLib.MainLoop().run()
