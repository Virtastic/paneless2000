"""The computers that announce shared folders (avahi), kept live for Computers Near Me and Entire Network.

GVfs' own list has two faults (1.60): a computer seen through two network cards is struck off when one of them goes, and one whose
link-local IPv6 address answers first is never listed. So avahi is asked here, for the IPv4 address, and the answers are added to GVfs' list."""
import re

from gi.repository import Gio, GLib

AVAHI, SERVER = 'org.freedesktop.Avahi', 'org.freedesktop.Avahi.Server'
BROWSER = 'org.freedesktop.Avahi.ServiceBrowser'
HOST = re.compile(r'[A-Za-z0-9.-]{1,253}')
ANY, IPV4 = -1, 0


class Nearby:
    def __init__(self):
        self.seen, self.hosts, self.listeners, self.bus, self.path, self.early = {}, {}, [], None, None, []
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        except GLib.Error:
            return
        self.bus.signal_subscribe(AVAHI, BROWSER, None, None, None, Gio.DBusSignalFlags.NONE, self._signal)
        Gio.bus_watch_name_on_connection(self.bus, AVAHI, Gio.BusNameWatcherFlags.NONE, self._up, self._down)

    def _call(self, method, args, reply, done):
        def end(bus, res):
            try:
                done(bus.call_finish(res).unpack())
            except GLib.Error:                              # no answer: the computer is not listed
                done(None)
        self.bus.call(AVAHI, '/', SERVER, method, args, GLib.VariantType(reply), Gio.DBusCallFlags.NO_AUTO_START, 8000, None, end)

    def _up(self, *_a):
        def done(r):
            self.path = r and r[0]
            for a in self.early:                            # avahi speaks before it has told us the browser's name
                self._signal(*a)
            self.early = []
        self._call('ServiceBrowserNew', GLib.Variant('(iissu)', (ANY, ANY, '_smb._tcp', 'local', 0)), '(o)', done)

    def _down(self, *_a):
        self.path, self.seen, self.hosts = None, {}, {}
        self._tell()

    def _signal(self, *a):
        _bus, _sender, path, _iface, member, args = a[:6]
        if self.path is None:
            self.early.append(a)
            return
        if path != self.path or member not in ('ItemNew', 'ItemRemove'):
            return
        card, proto, name, stype, domain, _flags = args.unpack()
        ways = self.seen.setdefault(name, set())
        if member == 'ItemRemove':
            ways.discard((card, proto))
            if not ways:                                    # gone from the last card
                del self.seen[name]
                if self.hosts.pop(name, None):
                    self._tell()
            return
        ways.add((card, proto))

        def done(r):
            if r and name in self.seen and HOST.fullmatch(r[5]) and r[8] == 445 and self.hosts.get(name) != r[5]:
                self.hosts[name] = r[5]
                self._tell()
        self._call('ResolveService', GLib.Variant('(iisssiu)', (card, proto, name, stype, domain, IPV4, 0)), '(iissssisqaayu)', done)

    def _tell(self):
        for f in list(self.listeners):
            f()

    def computers(self):
        """[(name, address for Explorer)]"""
        return [(n, 'smb://%s/' % h) for n, h in sorted(self.hosts.items())]


_one = None


def get():
    global _one
    if _one is None:
        _one = Nearby()
    return _one
