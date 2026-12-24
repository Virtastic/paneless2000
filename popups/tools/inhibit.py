import time, sys
from gi.repository import Gio, GLib
b = Gio.bus_get_sync(Gio.BusType.SESSION)
print(b.call_sync('org.freedesktop.PowerManagement', '/org/freedesktop/PowerManagement/Inhibit', 'org.freedesktop.PowerManagement.Inhibit', 'Inhibit', GLib.Variant('(ss)', ('Media Player', 'Playing')), None, 0, 3000, None))
time.sleep(int(sys.argv[1]))
