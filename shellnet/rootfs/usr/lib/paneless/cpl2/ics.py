"""Internet Connection Sharing (netshell.dll dialog 16005): NetworkManager's shared mode on the adapter of the local network.

Windows gives that adapter 192.168.0.1 and hands out addresses; NetworkManager does the same (its own DHCP and DNS server, address
translation) for a profile whose method is "shared". That profile is one of our own, so that turning the sharing off brings the
adapter's old settings back. Its name tells which connection is shared: paneless-ics-ADAPTER.

With more than one adapter that could be the local network the page shows the original's own second form: "For local network:" with a list.
A wireless adapter that can be an access point is one of them: the computer then makes a wireless network of its own (WPA2, a network key is
always needed). Its name and key are asked in "Wireless Network Properties", once more on a page of the Settings window.
Settings (icsset.py): the applications and services of the original."""
import sys

import gi
gi.require_version('NM', '1.0')
from gi.repository import NM, GLib

from cplbase import DRY, Gtk, log, message
from sharing import yes
from w2kdlg import DlgPage, WS_VISIBLE, load

ENABLE, LANTEXT, LANS, GROUP, SMALL, SETTINGS = 15022, 1515, 1516, 1518, 15026, 15030
MARK, ADDRESS = 'paneless-ics-', '192.168.0.1'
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


def access_point(d):
    return d.get_device_type() == NM.DeviceType.WIFI and bool(d.get_capabilities() & NM.DeviceWifiCapabilities.AP)


def cards(client, but):
    return [d for d in client.get_devices() if d.get_iface() != but and
            (d.get_device_type() in (NM.DeviceType.ETHERNET, NM.DeviceType.VETH) or access_point(d))]


def shares(client):
    return [c for c in client.get_connections() if (c.get_id() or '').startswith(MARK)]


def names(client):
    """{card: its name in Network and Dial-up Connections}"""
    sys.path.append('/usr/lib/paneless/network')
    from panelessnet import nm_backend as be
    every = [be.Adapter(key=d.get_iface(), kind='wifi' if d.get_device_type() == NM.DeviceType.WIFI else 'ethernet') for d in client.get_devices()
             if d.get_device_type() in (NM.DeviceType.ETHERNET, NM.DeviceType.VETH, NM.DeviceType.WIFI)]
    be.win2k_names(every)
    return {a.key: a.name for a in every}


def own_network(parent, ssid):
    """(network name, network key) of the computer's own wireless network, or None"""
    from panelessnet import common, wireless
    css = Gtk.CssProvider()                             # the styles of that window, without those that would change the sheet behind it
    css.load_from_data(b'\n'.join(r for r in common.CSS.split(b'\n') if b'.paneless-sheet' not in r))
    Gtk.StyleContext.add_provider_for_screen(parent.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    d = wireless.AddNetworkDialog(parent)
    d.ssid.set_text(ssid)
    d.ssid.set_max_length(32)
    d.sec.set_active_id('wpa-psk')
    d.sec.set_sensitive(False)
    for e in (d.ssid, d.key, d.key2):
        e.set_activates_default(True)
    got = None
    while d.run() == Gtk.ResponseType.OK:
        name, key = d.ssid.get_text().strip(), d.key.get_text()
        bad = 'Type a network name (SSID).' if not name else 'The network name is too long.' if len(name.encode()) > 32 else \
            wireless.key_fault('wpa-psk', key, d.key2.get_text())
        if not bad:
            got = name, key
            break
        message(d, bad, Gtk.MessageType.ERROR, wireless.TITLE)
    d.destroy()
    return got


def template(choice):
    """the page as it is, or with the list of local networks (hidden in the file, netshell shows it when there is more than one)"""
    head, ctrls = load('netshell', '16005')
    for c in ctrls:
        if choice and c.id in (GROUP, LANTEXT, LANS):
            c.style |= WS_VISIBLE
        elif choice and c.id == SMALL:
            c.style &= ~WS_VISIBLE
    return head, ctrls


class SharingPage(DlgPage):
    """the Sharing page of a connection, or None from page() when there is no second adapter to share with"""

    def __init__(self, client, device, name, changed):
        self.lans = cards(client, device)
        choice = len(self.lans) > 1 or access_point(self.lans[0])
        super().__init__('netshell', template(choice))
        self.dlg_id = '16005'                                        # What's This?
        self.client, self.device, self.name, self.changed = client, device, name, changed
        self.icon(-1, 'netshell-127-32')
        self.now = next((c for c in shares(client) if c.get_id() == MARK + device), None)
        self.check(ENABLE, self.now is not None)
        self.lan = self.was = self.now.get_interface_name() if self.now else self.lans[0].get_iface()
        self.net = None                                              # (network name, key) typed here
        if choice:
            called = names(client)
            self.combo(LANS, [(d.get_iface(), called.get(d.get_iface(), d.get_iface())) for d in self.lans], self.lan)
            self.on(LANS, 'changed', self.other)
        self.click(SETTINGS, self.lists)
        self.on(ENABLE, 'toggled', self.other)
        self.grey()

    def wireless(self):
        return any(d.get_iface() == self.lan and access_point(d) for d in self.lans)

    def grey(self):
        on = self.check(ENABLE)
        self.sensitive(LANTEXT, on)
        self.sensitive(LANS, on)
        self.sensitive(SETTINGS, on)

    def other(self, *_):
        if LANS in self.w:
            self.lan = self.w[LANS].get_active_id() or self.lan
        self.grey()
        self.changed()

    def ssid(self):
        w = self.now.get_setting_wireless() if self.now else None
        if self.net:
            return self.net[0]
        return bytes(w.get_ssid().get_data()).decode('utf-8', 'replace') if w and w.get_ssid() else GLib.get_host_name()[:32]

    def lists(self):
        import icsset
        icsset.Settings(self.get_toplevel(), *((self.ssid, self.settings) if self.wireless() else ()))

    def settings(self):
        got = own_network(self.get_toplevel(), self.ssid())
        if got:
            self.net = got
            self.changed()
        return bool(got)

    def apply(self):
        on = self.check(ENABLE)
        if on == (self.now is not None) and (not on or self.lan == self.was and not self.net):
            return True
        top = self.get_toplevel()
        try:
            if on:
                old = [c for c in shares(self.client)]
                other = [c for c in old if c is not self.now]
                if other and not yes(top, MOVE % (names(self.client).get(other[0].get_id()[len(MARK):], other[0].get_id()[len(MARK):]), self.name), self.name):
                    return False
                if (self.now is None or self.lan != self.was) and not yes(top, WARN, self.name):
                    return False
                if self.wireless() and not self.net and not self.settings():
                    return False
                self.stop(old)
                self.start()
                self.was, self.net = self.lan, None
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
        air = self.wireless()
        s.props.id, s.props.uuid = MARK + self.device, NM.utils_uuid_generate()
        s.props.type = '802-11-wireless' if air else '802-3-ethernet'
        s.props.interface_name, s.props.autoconnect, s.props.autoconnect_priority = self.lan, True, 100
        ip4, ip6 = NM.SettingIP4Config.new(), NM.SettingIP6Config.new()
        ip4.props.method = 'shared'
        ip4.add_address(NM.IPAddress.new(2, ADDRESS, 24))
        ip6.props.method = 'disabled'
        if air:
            w, k = NM.SettingWireless.new(), NM.SettingWirelessSecurity.new()
            w.props.ssid, w.props.mode, w.props.band = GLib.Bytes.new(self.net[0].encode()), 'ap', 'bg'
            w.props.ap_isolation = NM.Ternary.TRUE                   # the guests reach the Internet, not each other
            k.props.key_mgmt, k.props.psk = 'wpa-psk', self.net[1]
            for add, v in ((k.add_proto, 'rsn'), (k.add_pairwise, 'ccmp'), (k.add_group, 'ccmp')):
                add(v)
            card = [w, k]
        else:
            card = [NM.SettingWired.new()]
        for x in (s, *card, ip4, ip6):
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
