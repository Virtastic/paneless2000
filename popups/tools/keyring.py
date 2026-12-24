#!/usr/bin/python3
"""Real gnome-keyring prompts. keyring.py new | unlock   (starts gnome-keyring-daemon through D-Bus; password 'x')"""
import sys, dbus
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
DBusGMainLoop(set_as_default=True)
b = dbus.SessionBus(); S = 'org.freedesktop.secrets'
svc = dbus.Interface(b.get_object(S, '/org/freedesktop/secrets'), 'org.freedesktop.Secret.Service')
loop = GLib.MainLoop()
def prompt(p):
    if p == '/': print('no prompt'); return
    o = b.get_object(S, p); o.connect_to_signal('Completed', lambda d, r: (print('completed dismissed=%s' % bool(d), r), loop.quit()), dbus_interface='org.freedesktop.Secret.Prompt')
    dbus.Interface(o, 'org.freedesktop.Secret.Prompt').Prompt(''); loop.run()
if sys.argv[1] == 'new':
    c, p = svc.CreateCollection({'org.freedesktop.Secret.Collection.Label': dbus.String('login', variant_level=1)}, ''); print(c, p); prompt(p)
else:
    cs = b.get_object(S, '/org/freedesktop/secrets').Get('org.freedesktop.Secret.Service', 'Collections', dbus_interface='org.freedesktop.DBus.Properties')
    cs = [c for c in cs if not c.endswith('session')]; print(cs); svc.Lock(cs); u, p = svc.Unlock(cs); print(u, p); prompt(p)
