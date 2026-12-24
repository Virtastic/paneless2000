"""Internet Connection Sharing (netshell.dll dialog 16005): NetworkManager's shared mode on the adapter of the local network.

Windows gives that adapter 192.168.0.1 and hands out addresses; NetworkManager does the same (its own DHCP and DNS server, address
translation) for a profile whose method is "shared". That profile is one of our own, so that turning the sharing off brings the
adapter's old settings back. Its name tells which connection is shared: ment2k-ics-ADAPTER."""
import gi
gi.require_version('NM', '1.0')
from gi.repository import NM, GLib

from cplbase import DRY, Gtk, log, message
from sharing import yes
from w2kdlg import DlgPage, S

MARK, ADDRESS = 'ment2k-ics-', '192.168.0.1'
WARN = ('When Internet Connection Sharing is enabled, your LAN adapter will be set to use IP address 192.168.0.1. Your computer may lose '
        'connectivity with other computers on your network. If these other computers have static IP addresses, you should set them to obtain '
        'their IP addresses automatically.  Are you sure you want to enable Internet Connection Sharing?')
MOVE = 'Internet Connection Sharing is currently enabled for connection \'%s\'.\n\nIt will now be enabled for connection \'%s\' instead.'


def finish(start, end):
    """one asynchronous NetworkManager call, the window stays alive"""
    loop, got = GLib.MainLoop(), []

    def done(o, r):
        try:
            got.append(getattr(o, end)(r))
        except GLib.Error as e:
            got.append(e)
        loop.quit()
    start(done)
    loop.run()
    if isinstance(got[0], Exception):
        raise got[0]
    return got[0]


def cards(client, but):
    return [d for d in client.get_devices() if d.get_device_type() in (NM.DeviceType.ETHERNET, NM.DeviceType.VETH) and d.get_iface() != but]


def shares(client):
    return [c for c in client.get_connections() if (c.get_id() or '').startswith(MARK)]


class SharingPage(DlgPage):
    """the Sharing page of a connection, or None from page() when there is no second adapter to share with"""

    def __init__(self, client, device, name, changed):
        super().__init__('netshell', '16005')
        self.client, self.device, self.name = client, device, name
        self.icon(-1, 'netshell-127-32')
        self.lans = cards(client, device)
        self.now = next((c for c in shares(client) if c.get_id() == MARK + device), None)
        self.check(15022, self.now is not None)
        self.lan = self.now.get_interface_name() if self.now else self.lans[0].get_iface()
        self.on(15022, 'toggled', lambda *_: changed())

    def apply(self):
        on = self.check(15022)
        if on == (self.now is not None):
            return True
        top = self.get_toplevel()
        try:
            if on:
                old = [c for c in shares(self.client)]
                if old and not yes(top, MOVE % (old[0].get_id()[len(MARK):], self.name), self.name) or not yes(top, WARN, self.name):
                    return False
                self.stop(old)
                self.start()
            else:
                self.stop([self.now])
                self.now = None
        except GLib.Error as e:
            message(top, 'An error occurred while Internet Connection Sharing was being %s.\n\n%s' % ('enabled' if on else 'disabled', e.message),
                    Gtk.MessageType.ERROR, self.name)
            return False
        return True

    def start(self):
        c = NM.SimpleConnection.new()
        s = NM.SettingConnection.new()
        s.props.id, s.props.uuid, s.props.type = MARK + self.device, NM.utils_uuid_generate(), '802-3-ethernet'
        s.props.interface_name, s.props.autoconnect, s.props.autoconnect_priority = self.lan, True, 100
        ip4, ip6 = NM.SettingIP4Config.new(), NM.SettingIP6Config.new()
        ip4.props.method = 'shared'
        ip4.add_address(NM.IPAddress.new(2, ADDRESS, 24))
        ip6.props.method = 'disabled'
        for x in (s, NM.SettingWired.new(), ip4, ip6):
            c.add_setting(x)
        if DRY:
            log('would share %s to %s' % (self.device, self.lan))
            return
        d = next(x for x in self.lans if x.get_iface() == self.lan)
        self.now = finish(lambda done: self.client.add_connection_async(c, True, None, done), 'add_connection_finish')
        try:
            finish(lambda done: self.client.activate_connection_async(self.now, d, None, None, done), 'activate_connection_finish')
        except GLib.Error:
            self.stop([self.now])
            self.now = None
            raise

    def stop(self, old):
        for c in old:
            if DRY:
                log('would delete', c.get_id())
            else:
                finish(lambda done, c=c: c.delete_async(None, done), 'delete_finish')      # the adapter's own profile comes back by itself


def page(device, name, changed):
    client = NM.Client.new(None)
    d = client.get_device_by_iface(device) if device else None
    if d is None or not cards(client, device) or any(c.get_interface_name() == device for c in shares(client)):
        return None                                                  # one adapter only, or this one is the local side
    return SharingPage(client, device, name, changed)
