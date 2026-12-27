"""NetworkManager connections that are not a network adapter: VPN, broadband (PPPoE) and a direct cable to another computer.
Plain D-Bus, no GTK: used by the Network Connection wizard, the Connect dialog and Explorer's Network and Dial-up Connections folder.

NetworkManager does its own polkit checks. A password goes into a D-Bus call to NetworkManager (which keeps it in a file only
root can read) or is handed out once by the secret agent below. It is never an argument of a program, never logged, and never
written by this program.
"""
import os
import re

from gi.repository import Gio, GLib

NMI = 'org.freedesktop.NetworkManager'
PATH = '/org/freedesktop/NetworkManager'
PROPS = 'org.freedesktop.DBus.Properties'
PPTP, OPENVPN = NMI + '.pptp', NMI + '.openvpn'
VPN_DIRS = ('/usr/lib/NetworkManager/VPN', '/etc/NetworkManager/VPN')
# marks a direct cable connection. Not user.data: Ubuntu's NetworkManager keeps profiles as netplan files, which lose it.
DIRECT = 'ment2k-direct-'
DIALUP = 'org.ment2k.Dialup'                 # a modem calls: dialup.py
SYSTEM, NOT_SAVED = 0, 2                    # NMSettingSecretFlags
V = GLib.Variant


def plugins():
    """{service name: program} of the VPN plugins whose program is installed"""
    res = {}
    for d in VPN_DIRS:
        try:
            names = sorted(f for f in os.listdir(d) if f.endswith('.name'))
        except OSError:
            continue
        for n in names:
            k = GLib.KeyFile()
            try:
                k.load_from_file(os.path.join(d, n), GLib.KeyFileFlags.NONE)
                s, p = k.get_string('VPN Connection', 'service'), k.get_string('VPN Connection', 'program')
            except GLib.Error:
                continue
            if os.access(p, os.X_OK):
                res[s] = p
    return res


def has_ppp():
    import glob
    return any(os.access(p, os.X_OK) for p in ('/usr/sbin/pppd', '/sbin/pppd')) and \
        bool(glob.glob('/usr/lib/*/NetworkManager/*/libnm-ppp-plugin.so') + glob.glob('/usr/lib/NetworkManager/*/libnm-ppp-plugin.so'))


def to_dict(v):
    """a{sa{sv}} -> {setting: {key: GLib.Variant}}, types kept"""
    res = {}
    for i in range(v.n_children()):
        e = v.get_child_value(i)
        s = e.get_child_value(1)
        res[e.get_child_value(0).get_string()] = {
            s.get_child_value(k).get_child_value(0).get_string(): s.get_child_value(k).get_child_value(1).get_variant()
            for k in range(s.n_children())}
    return res


def to_variant(d):
    return V('a{sa{sv}}', d)


def error_text(e):
    """what NetworkManager says, without the D-Bus error name"""
    name = Gio.dbus_error_get_remote_error(e) or ''
    if 'PermissionDenied' in name or 'AccessDenied' in name or 'NotAuthorized' in name:
        return 'Access is denied.'
    if 'ServiceUnknown' in name or 'NameHasNoOwner' in name:
        return 'The Network Connections service is not running.'
    t = re.sub(r'^GDBus\.Error:\S+: ', '', e.message or '')
    return t or 'The operation could not be completed.'


class Conn:
    def __init__(self, path, settings):
        c = settings.get('connection', {})
        g = lambda s, k, d='': settings[s][k].unpack() if k in settings.get(s, {}) else d
        self.path, self.settings = path, settings
        self.uuid, self.name, self.type = g('connection', 'uuid'), g('connection', 'id'), g('connection', 'type')
        self.kind = ''                               # vpn | pppoe | direct
        self.user = self.host = self.service = ''
        self.flags = NOT_SAVED
        self.data = g('vpn', 'data', {})
        if self.type == 'vpn':
            self.kind, self.service = 'vpn', g('vpn', 'service-type')
            self.user = self.data.get('username' if self.service == OPENVPN else 'user', '')
            self.host = self.data.get('remote' if self.service == OPENVPN else 'gateway', '')
            self.flags = int(self.data.get('password-flags', '0') or 0)
            if self.service == DIALUP:
                self.kind = 'dialup'
        elif self.type == 'pppoe':
            self.kind, self.user, self.host = 'pppoe', g('pppoe', 'username'), g('pppoe', 'service')
            self.flags = g('pppoe', 'password-flags', 0)
        elif self.type == '802-3-ethernet' and (g('connection', 'stable-id').startswith(DIRECT) or
                                                g('user', 'data', {}).get('ment2k.kind') == 'direct'):
            self.kind = 'direct'
        self.owner = 'System' if not g('connection', 'permissions', []) else GLib.get_user_name()
        self.active, self.state = '', 'disconnected'          # connecting | connected | disconnected

    @property
    def type_text(self):
        return {'dialup': 'Dial-up', 'vpn': 'VPN', 'pppoe': 'Broadband', 'direct': 'Direct'}[self.kind]

    @property
    def status_text(self):
        return {'connected': 'Connected', 'connecting': 'Connecting', 'disconnected': 'Disconnected'}[self.state]

    @property
    def device_text(self):
        if self.kind == 'dialup':
            return self.data.get('modem-name', 'Modem')
        if self.kind == 'vpn':
            return {PPTP: 'WAN Miniport (PPTP)', OPENVPN: 'OpenVPN'}.get(self.service, self.service.rsplit('.', 1)[-1])
        return 'WAN Miniport (PPPoE)' if self.kind == 'pppoe' else 'Network cable'

    @property
    def needs_login(self):
        """does this connection take a user name and a password?"""
        if self.kind == 'vpn' and self.service == OPENVPN:
            return self.data.get('connection-type') in ('password', 'password-tls')
        return self.kind in ('vpn', 'pppoe', 'dialup')


class Connections:
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        self._subs = []

    # ---- D-Bus
    def get(self, path, iface, method, args=None, reply=None):
        return self.bus.call_sync(NMI, path, iface, method, args, reply and GLib.VariantType(reply), Gio.DBusCallFlags.NONE, 3000, None)

    def prop(self, path, iface, name):
        return self.get(path, PROPS, 'Get', V('(ss)', (iface, name)), '(v)').unpack()[0]

    def call(self, path, iface, method, args, done, timeout=300000):
        """done(result, error text); polkit may ask the user for a password first"""
        def fin(bus, res):
            try:
                r, err = bus.call_finish(res), ''
            except GLib.Error as e:
                r, err = None, error_text(e)
            done(r, err)
        self.bus.call(NMI, path, iface, method, args, None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, timeout, None, fin)

    # ---- reading
    def list(self):
        acts = {}
        try:
            for a in self.prop(PATH, NMI, 'ActiveConnections'):
                try:
                    acts[self.prop(a, NMI + '.Connection.Active', 'Uuid')] = (a, self.prop(a, NMI + '.Connection.Active', 'State'))
                except GLib.Error:                      # gone meanwhile
                    pass
            paths = self.get(PATH + '/Settings', NMI + '.Settings', 'ListConnections', None, '(ao)').unpack()[0]
        except GLib.Error:
            return []
        res = []
        for p in paths:
            try:
                c = Conn(p, to_dict(self.get(p, NMI + '.Settings.Connection', 'GetSettings', None, '(a{sa{sv}})').get_child_value(0)))
            except GLib.Error:                          # removed meanwhile, or another user's
                continue
            if not c.kind:
                continue
            if c.uuid in acts:
                c.active, st = acts[c.uuid]
                c.state = {1: 'connecting', 2: 'connected'}.get(st, 'disconnected')
            res.append(c)
        return sorted(res, key=lambda c: c.name.casefold())

    def find(self, uuid):
        return next((c for c in self.list() if c.uuid == uuid), None)

    def names(self):
        """the names of all connections"""
        res = []
        try:
            for p in self.get(PATH + '/Settings', NMI + '.Settings', 'ListConnections', None, '(ao)').unpack()[0]:
                d = to_dict(self.get(p, NMI + '.Settings.Connection', 'GetSettings', None, '(a{sa{sv}})').get_child_value(0))
                res.append(d['connection']['id'].unpack())
        except (GLib.Error, KeyError):
            pass
        return res

    def ethernet(self):
        """[(interface, product)] of the wired network adapters"""
        res = []
        try:
            for d in self.get(PATH, NMI, 'GetDevices', None, '(ao)').unpack()[0]:
                if self.prop(d, NMI + '.Device', 'DeviceType') == 1 and self.prop(d, NMI + '.Device', 'Managed'):
                    n = self.prop(d, NMI + '.Device', 'Interface')
                    res.append((n, self._product(n)))
        except GLib.Error:
            pass
        return sorted(res)

    @staticmethod
    def _product(iface):
        try:
            with open('/sys/class/net/%s/device/interface' % iface) as f:      # USB adapters
                return f.read().strip() or iface
        except OSError:
            return 'Network adapter (%s)' % iface

    # ---- changing; done(error text)
    def add(self, settings, done):
        """done(object path, error)"""
        self.call(PATH + '/Settings', NMI + '.Settings', 'AddConnection', GLib.Variant.new_tuple(to_variant(settings)),
                  lambda r, err: done(r.unpack()[0] if r else '', err))

    def update(self, c, settings, done):
        self.call(c.path, NMI + '.Settings.Connection', 'Update', GLib.Variant.new_tuple(to_variant(settings)), lambda r, err: done(err))

    def delete(self, c, done):
        self.call(c.path, NMI + '.Settings.Connection', 'Delete', None, lambda r, err: done(err))

    def rename(self, c, name, done):
        s = c.settings
        s['connection']['id'] = V('s', name)
        self.update(c, s, done)

    def activate(self, c, done):
        """done(active connection, error); the state comes with the signals"""
        base = '/'
        if c.kind == 'dialup':                       # needs no other connection: it stands on this computer's own (lo), which is always there
            try:
                base = next(a for a in self.prop(PATH, NMI, 'ActiveConnections') if self.prop(a, NMI + '.Connection.Active', 'Type') == 'loopback')
            except (GLib.Error, StopIteration):
                pass
        self.call(PATH, NMI, 'ActivateConnection', V('(ooo)', (c.path, '/', base)), lambda r, err: done(r.unpack()[0] if r else '', err))

    def deactivate(self, active, done):
        self.call(PATH, NMI, 'DeactivateConnection', V('(o)', (active,)), lambda r, err: done(err))

    # ---- signals
    def watch(self, cb):
        """cb() after any change of the list or of a connection's state"""
        def on(*_):
            if not self._idle:
                self._idle = GLib.timeout_add(150, fire)

        def fire():
            self._idle = 0
            cb()
            return False
        self._idle = 0
        for iface, sig, path in ((NMI + '.Settings', None, PATH + '/Settings'), (NMI + '.Settings.Connection', None, None),
                                 (NMI + '.Connection.Active', 'StateChanged', None), (NMI, 'StateChanged', PATH)):
            self._subs.append(self.bus.signal_subscribe(NMI, iface, sig, path, None, Gio.DBusSignalFlags.NONE, on))

    def unwatch(self):
        for s in self._subs:
            self.bus.signal_unsubscribe(s)
        self._subs = []

    def on_state(self, active, cb):
        """cb(state, reason) of one active connection -> function that stops it"""
        n = self.bus.signal_subscribe(NMI, NMI + '.Connection.Active', 'StateChanged', active, None, Gio.DBusSignalFlags.NONE,
                                      lambda b, s, p, i, sig, args: cb(*args.unpack()))
        return lambda: self.bus.signal_unsubscribe(n)


# ------------------------------------------------------------------------------------------ profiles
def _base(name, uuid, typ, everyone):
    c = {'id': V('s', name), 'uuid': V('s', uuid), 'type': V('s', typ), 'autoconnect': V('b', False)}
    if not everyone:
        c['permissions'] = V('as', ['user:%s:' % GLib.get_user_name()])
    return c


def new_uuid():
    return GLib.uuid_string_random()


def pptp_profile(name, uuid, gateway, everyone):
    """what a Windows 2000 server accepts at its safest: MS-CHAP v2 with 128-bit MPPE, 40-bit only if the server has no better
    (both keys are needed for that: require-mppe alone offers 40 bits only)"""
    data = {'gateway': gateway, 'password-flags': str(NOT_SAVED), 'require-mppe': 'yes', 'require-mppe-128': 'yes', 'refuse-eap': 'yes', 'refuse-pap': 'yes',
            'refuse-chap': 'yes', 'refuse-mschap': 'yes'}
    return {'connection': _base(name, uuid, 'vpn', everyone), 'vpn': {'service-type': V('s', PPTP), 'data': V('a{ss}', data)},
            'ipv4': {'method': V('s', 'auto')}, 'ipv6': {'method': V('s', 'disabled')}}


def import_openvpn(path):
    """settings of an OpenVPN configuration file, made by the plugin itself -> (settings, error)"""
    import gi
    try:
        gi.require_version('NM', '1.0')
        from gi.repository import NM
        info = NM.VpnPluginInfo.new_search_file('openvpn', None)
        con = info.load_editor_plugin().import_(path)
        return to_dict(con.to_dbus(NM.ConnectionSerializationFlags.ALL)), ''
    except GLib.Error as e:
        return None, e.message
    except (ValueError, ImportError, AttributeError):
        return None, 'The OpenVPN support is not installed.'


def openvpn_profile(name, uuid, settings, everyone):
    s = dict(settings)
    s['connection'] = _base(name, uuid, 'vpn', everyone)
    vpn = dict(s['vpn'])
    data = vpn['data'].unpack()
    data.setdefault('password-flags', str(NOT_SAVED))
    vpn['data'] = V('a{ss}', data)
    s['vpn'] = vpn
    return s


def pppoe_profile(name, uuid, iface, user, service, everyone):
    p = {'username': V('s', user), 'password-flags': V('u', NOT_SAVED)}
    if service:
        p['service'] = V('s', service)
    c = _base(name, uuid, 'pppoe', everyone)
    c['interface-name'] = V('s', iface)
    return {'connection': c, 'pppoe': p, '802-3-ethernet': {}, 'ipv4': {'method': V('s', 'auto')}, 'ipv6': {'method': V('s', 'auto')}}


def direct_profile(name, uuid, iface, host, everyone):
    """host: gives the other computer its address (NetworkManager's shared mode); guest: asks for one"""
    c = _base(name, uuid, '802-3-ethernet', everyone)
    c['interface-name'], c['stable-id'] = V('s', iface), V('s', DIRECT + uuid)
    return {'connection': c, '802-3-ethernet': {},
            'ipv4': {'method': V('s', 'shared' if host else 'auto')}, 'ipv6': {'method': V('s', 'ignore' if host else 'auto')}}


def weak(c):
    """a PPTP connection made by release 15 or before: it offers 40-bit encryption only"""
    d = c.data
    return c.kind == 'vpn' and c.service == PPTP and d.get('require-mppe') == 'yes' and 'require-mppe-40' not in d and 'require-mppe-128' not in d


def with_login(c, user, password, save):
    """the connection's settings with another user name; the password only when NetworkManager is to keep it"""
    s = {k: dict(v) for k, v in c.settings.items()}
    if c.kind == 'pppoe':
        s['pppoe'].update({'username': V('s', user), 'password-flags': V('u', SYSTEM if save else NOT_SAVED)})
        if save:
            s['pppoe']['password'] = V('s', password)
    else:
        data = dict(c.data)
        data.update({'username' if c.service == OPENVPN else 'user': user, 'password-flags': str(SYSTEM if save else NOT_SAVED)})
        if weak(c):
            data['require-mppe-128'] = 'yes'
        s['vpn']['data'] = V('a{ss}', data)
        s['vpn'].pop('secrets', None)
        if save:
            s['vpn']['secrets'] = V('a{ss}', {'password': password})
    return s


# ------------------------------------------------------------------------------------------ secret agent
AGENT = '''<node><interface name="org.freedesktop.NetworkManager.SecretAgent">
<method name="GetSecrets"><arg type="a{sa{sv}}" name="connection" direction="in"/><arg type="o" name="connection_path" direction="in"/>
<arg type="s" name="setting_name" direction="in"/><arg type="as" name="hints" direction="in"/><arg type="u" name="flags" direction="in"/>
<arg type="a{sa{sv}}" name="secrets" direction="out"/></method>
<method name="CancelGetSecrets"><arg type="o" name="connection_path" direction="in"/><arg type="s" name="setting_name" direction="in"/></method>
<method name="SaveSecrets"><arg type="a{sa{sv}}" name="connection" direction="in"/><arg type="o" name="connection_path" direction="in"/></method>
<method name="DeleteSecrets"><arg type="a{sa{sv}}" name="connection" direction="in"/><arg type="o" name="connection_path" direction="in"/></method>
</interface></node>'''
AGENT_PATH = PATH + '/SecretAgent'


class PasswordAgent:
    """Gives NetworkManager the typed password of one connection while it is being made. NetworkManager asks the agent of the program that started
    the connection first. Any other question is passed on to the session's own agent (nm-applet)."""

    more = {}                                        # other secrets of this one call

    def __init__(self, conns, uuid, password, refused):
        """refused(): NetworkManager asks again, so the password was wrong"""
        self.bus, self.uuid, self.password, self.refused, self.given = conns.bus, uuid, password, refused, 0
        self.conns = conns
        self.reg = self.bus.register_object(AGENT_PATH, Gio.DBusNodeInfo.new_for_xml(AGENT).interfaces[0], self._call, None, None)

    def register(self, done):
        self.conns.call(PATH + '/AgentManager', NMI + '.AgentManager', 'Register', V('(s)', ('ment2k.netconnect',)),
                        lambda r, err: done(err), 10000)

    def close(self):
        self.password = None
        if self.reg:
            self.bus.unregister_object(self.reg)
            self.reg = 0
            self.conns.call(PATH + '/AgentManager', NMI + '.AgentManager', 'Unregister', None, lambda *_: None, 3000)

    def _nm(self, sender):
        try:
            return self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetNameOwner', V('(s)', (NMI,)),
                                      None, Gio.DBusCallFlags.NONE, 2000, None).unpack()[0] == sender
        except GLib.Error:
            return False

    def _call(self, bus, sender, path, iface, method, args, inv):
        no = lambda what, text: inv.return_dbus_error(NMI + '.SecretAgent.' + what, text)
        if not self._nm(sender):
            no('PermissionDenied', 'Only NetworkManager may ask.')
            return
        if method != 'GetSecrets':
            inv.return_value(None)
            return
        con = to_dict(args.get_child_value(0))
        setting, flags = args.get_child_value(2).get_string(), args.get_child_value(4).get_uint32()
        uuid = con.get('connection', {}).get('uuid')
        if uuid is None or uuid.get_string() != self.uuid or setting not in ('vpn', 'pppoe'):
            no('NoSecrets', 'Not this connection.')
        elif flags & 2 or self.password is None or self.given > 3:           # REQUEST_NEW: the password was wrong
            no('UserCanceled', 'The password was refused.')
            self.refused()
        else:
            self.given += 1
            s = {'secrets': V('a{ss}', dict(self.more, **({'password': self.password} if self.password or not self.more else {})))} if setting == 'vpn' else {'password': V('s', self.password)}
            inv.return_value(GLib.Variant.new_tuple(to_variant({setting: s})))
