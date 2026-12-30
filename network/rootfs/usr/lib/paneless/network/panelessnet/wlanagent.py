"""Wireless networks whose key or password is missing or was refused: NetworkManager asks here (secret agent).

Windows 2000 opens no box by itself: a balloon at the network icon says so (texts of wzcdlg.dll) and a click on it opens the window. The
question itself is answered with 'cancelled' at once, so nothing waits; the window writes the new password into the profile and connects.
Everything else (VPN started by itself, keys kept in somebody's keyring) is passed on to the next agent, nm-applet: NetworkManager asks the
agent that came last first, hence `again()`. A network that worked before is not
asked for at all (the password was changed on the other side): NetworkManager gives up with the reason 'no secrets', so that is listened to as
well.  While our own window is connecting it has an agent of its own that refuses, because
the window shows the message itself.
"""
import sys

from gi.repository import Gio, GLib

NMI, PATH = 'org.freedesktop.NetworkManager', '/org/freedesktop/NetworkManager'
NOTE, NOTEPATH = 'org.freedesktop.Notifications', '/org/freedesktop/Notifications'
WINDOW = 'org.paneless.WirelessNetworks'                    # paneless-wireless, as in app.py
XML = '''<node><interface name="org.freedesktop.NetworkManager.SecretAgent">
<method name="GetSecrets"><arg type="a{sa{sv}}" direction="in"/><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/>
<arg type="u" direction="in"/><arg type="a{sa{sv}}" direction="out"/></method>
<method name="CancelGetSecrets"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
<method name="SaveSecrets"><arg type="a{sa{sv}}" direction="in"/><arg type="o" direction="in"/></method>
<method name="DeleteSecrets"><arg type="a{sa{sv}}" direction="in"/><arg type="o" direction="in"/></method></interface></node>'''
KEY, LOGON = '802-11-wireless-security', '802-1x'
FLAG = {KEY: ('psk-flags', 'wep-key-flags'), LOGON: ('password-flags', 'private-key-password-flags')}
INTERACTIVE, AGAIN, IN_KEYRING = 1, 2, 1
CONFIG, FAILED, NO_SECRETS = 50, 120, 7                               # NMDeviceState, NMDeviceStateReason


class Agent:
    """cb(connection, setting): what to do about it, or None to keep silent"""

    def __init__(self, name, cb=None):
        self.name, self.cb, self.asked, self.trying = name, cb, False, {}
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        self.reg = self.bus.register_object(PATH + '/SecretAgent', Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self.call, None, None)
        self.sub = self.bus.signal_subscribe(NMI, NMI + '.Device', 'StateChanged', None, None, 0, self.state)
        self.register()

    def get(self, path, iface, method, args=None):
        return self.bus.call_sync(NMI, path, iface, method, args, None, 0, 2000, None).unpack()[0]

    def state(self, _c, _s, path, _i, _sig, args):
        new, _old, reason = args.unpack()

        def prop(p, iface, name):
            return self.get(p, 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', (NMI + iface, name)))
        try:
            if new == CONFIG and self.cb:                    # by the time it has failed, NetworkManager has forgotten which one it was
                self.trying[path] = prop(prop(path, '.Device', 'ActiveConnection'), '.Connection.Active', 'Connection')
            elif new == FAILED and reason == NO_SECRETS:
                self.asked = True
                if self.cb and path in self.trying:
                    con = self.get(self.trying[path], NMI + '.Settings.Connection', 'GetSettings')
                    if '802-11-wireless' in con:
                        self.cb(con, LOGON if LOGON in con else KEY)
        except GLib.Error as e:                              # the profile was deleted meanwhile
            print('network balloon:', e.message, file=sys.stderr)

    def manager(self, method, args=None):
        try:
            self.bus.call_sync(NMI, PATH + '/AgentManager', NMI + '.AgentManager', method, args, None, 0, 2000, None)
        except GLib.Error as e:
            print('network password agent:', e.message, file=sys.stderr)

    def register(self):
        self.manager('Register', GLib.Variant('(s)', (self.name,)))

    def again(self):
        self.manager('Unregister')
        self.register()
        return False

    def close(self):
        self.bus.signal_unsubscribe(self.sub)
        self.bus.unregister_object(self.reg)
        self.manager('Unregister')

    def from_nm(self, sender):
        try:
            return self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetNameOwner',
                                      GLib.Variant('(s)', (NMI,)), None, 0, 2000, None).unpack()[0] == sender
        except GLib.Error:
            return False

    def call(self, _bus, sender, _path, _iface, method, args, inv):
        def no(what, text):
            inv.return_dbus_error(NMI + '.SecretAgent.' + what, text)
        if not self.from_nm(sender):
            return no('PermissionDenied', 'Only NetworkManager may ask.')
        if method != 'GetSecrets':
            return inv.return_value(None)
        con, _p, setting, _hints, flags = args.unpack()
        kept = any(con.get(setting, {}).get(f, 0) & IN_KEYRING for f in FLAG.get(setting, ()))
        if setting not in FLAG or '802-11-wireless' not in con or not flags & INTERACTIVE or kept and not flags & AGAIN:
            return no('NoSecrets', 'Not a question for this program.')
        self.asked = True
        no('UserCanceled', 'The user is told with a balloon.')
        if self.cb:
            self.cb(con, setting)


class Balloons:
    """The agent of the network icon"""

    def __init__(self, spawn, net):
        self.spawn, self.net, self.shown = spawn, net, {}                   # connection uuid -> (balloon number, command)
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        for sig, cb in (('ActionInvoked', self.clicked), ('NotificationClosed', self.closed)):
            self.bus.signal_subscribe(None, NOTE, sig, NOTEPATH, None, 0, cb)
        self.agent = Agent('paneless.nettray', self.tell)
        GLib.timeout_add_seconds(20, self.agent.again)       # nm-applet starts at the same time
        Gio.bus_watch_name_on_connection(self.agent.bus, NMI, 0, lambda *_: GLib.timeout_add_seconds(5, self.agent.again), None)

    def tell(self, con, setting):
        if self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'NameHasOwner', GLib.Variant('(s)', (WINDOW,)),
                              None, 0, 2000, None).unpack()[0]:
            return                                           # the window with the networks is open and says it itself
        uuid, raw = con['connection']['uuid'], bytes(con['802-11-wireless'].get('ssid', b''))
        ssid = raw.decode('utf-8', 'replace')
        if setting == KEY:
            text = 'Windows was unable to log you on to the network %s\n\nTo see a list of available networks, click here.' % ssid
            cmd = ['paneless-wireless', '--ssid=' + raw.hex()]
        elif 'tls' in con.get(LOGON, {}).get('eap', ()):
            text = 'Windows was unable to find a certificate to log you on to the network %s' % ssid
            a = next((a for a in self.net.adapters() if a.kind == 'wifi'), None)
            if a is None:
                return
            cmd = ['paneless-cpl2', 'connection', a.key, a.name, a.product, a.kind, 'auth:' + uuid]
        else:
            text = 'Click here to enter your user name and password for the network %s' % ssid
            cmd = ['paneless-cpl2', 'wlanlogon', uuid]
        try:
            n = self.bus.call_sync(NOTE, NOTEPATH, NOTE, 'Notify', GLib.Variant('(susssasa{sv}i)', (
                'Wireless Network Connection', self.shown.get(uuid, (0,))[0], 'dialog-information', 'Wireless Network Connection', text,
                ['default', 'Open'], {}, 20000)), None, 0, 3000, None).unpack()[0]
        except GLib.Error as e:
            print('network balloon:', e.message, file=sys.stderr)
            return
        self.shown[uuid] = (n, cmd)

    def clicked(self, _c, _s, _p, _i, _sig, args):
        for n, cmd in list(self.shown.values()):
            if n == args.unpack()[0]:
                self.spawn(cmd)

    def closed(self, _c, _s, _p, _i, _sig, args):
        self.shown = {u: v for u, v in self.shown.items() if v[0] != args.unpack()[0]}
