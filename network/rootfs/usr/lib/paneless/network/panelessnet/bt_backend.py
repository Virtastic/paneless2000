"""BlueZ backend over the system D-Bus (Gio, no extra Python modules) + a mock.

org.bluez Adapter1 / Device1 / AgentManager1; an org.bluez.Agent1 object is exported so
pairing (PIN, passkey display/entry, numeric comparison, service authorization) is
answered by the Win2K dialogs.  BlueZ itself enforces polkit/permissions; audio
profiles are picked up by PipeWire/WirePlumber as soon as Device1.Connect() succeeds.
"""
import subprocess

from gi.repository import Gio, GLib

from . import common

BUS = 'org.bluez'
AGENT_PATH = '/org/paneless/bluetooth/agent'
AGENT_XML = """<node><interface name="org.bluez.Agent1">
<method name="Release"/>
<method name="RequestPinCode"><arg type="o" direction="in"/><arg type="s" direction="out"/></method>
<method name="DisplayPinCode"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
<method name="RequestPasskey"><arg type="o" direction="in"/><arg type="u" direction="out"/></method>
<method name="DisplayPasskey"><arg type="o" direction="in"/><arg type="u" direction="in"/><arg type="q" direction="in"/></method>
<method name="RequestConfirmation"><arg type="o" direction="in"/><arg type="u" direction="in"/></method>
<method name="RequestAuthorization"><arg type="o" direction="in"/></method>
<method name="AuthorizeService"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
<method name="Cancel"/>
</interface></node>"""

SERVICES = {
    '0000110b': 'Audio Sink', '0000110a': 'Audio Source', '0000110e': 'Remote Control',
    '0000110c': 'Remote Control Target', '00001108': 'Headset', '0000111e': 'Handsfree',
    '0000111f': 'Handsfree Audio Gateway', '00001112': 'Headset Audio Gateway',
    '00001124': 'Human Interface Device', '00001812': 'Human Interface Device (Low Energy)',
    '00001105': 'Object Push', '00001106': 'File Transfer', '00001116': 'Network Access Point',
    '00001115': 'Personal Area Network', '00001101': 'Serial Port', '0000112f': 'Phonebook Access',
    '00001132': 'Message Access', '0000180f': 'Battery Service', '0000180a': 'Device Information',
    '00001200': 'PnP Information', '0000184e': 'Audio Stream Control (LE Audio)',
}

# BlueZ Icon -> Win2K themed icon + Win2K-style type text
TYPES = {
    'audio-headset': ('audio-speakers', 'Headset'), 'audio-headphones': ('audio-speakers', 'Headphones'),
    'audio-card': ('audio-speakers', 'Audio device'), 'input-keyboard': ('input-keyboard', 'Keyboard'),
    'input-mouse': ('input-mouse', 'Mouse'), 'input-tablet': ('input-mouse', 'Pen tablet'),
    'input-gaming': ('input-gaming', 'Game controller'), 'phone': ('phone', 'Phone'),
    'computer': ('computer', 'Computer'), 'printer': ('printer', 'Printer'),
    'camera-photo': ('camera-photo', 'Camera'), 'camera-video': ('camera-photo', 'Camera'),
    'modem': ('modem', 'Modem'), 'network-wireless': ('network-workgroup', 'Network access point'),
}


def type_of(icon_name):
    return TYPES.get(icon_name or '', ('paneless-bluetooth', 'Bluetooth device'))


def service_names(uuids):
    out = []
    for u in uuids or []:
        n = SERVICES.get(u[:8].lower())
        if n and n not in out:
            out.append(n)
    return out


class BTDevice:
    def __init__(self, **kw):
        self.path = ''
        self.address = ''
        self.name = ''
        self.icon = ''
        self.paired = False
        self.connected = False
        self.trusted = False
        self.blocked = False
        self.uuids = []
        self.rssi = None
        self.__dict__.update(kw)

    @property
    def type_text(self):
        return type_of(self.icon)[1]

    @property
    def win_icon(self):
        return type_of(self.icon)[0]

    @property
    def status_text(self):
        if self.connected:
            return 'Connected'
        if self.paired:
            return 'Paired'
        return 'Not paired'


class Agent:
    """Exports org.bluez.Agent1; `ui` gets callbacks with a `reply(value|None)` function."""

    def __init__(self, conn, ui, name_of):
        self.conn, self.ui, self.name_of = conn, ui, name_of
        info = Gio.DBusNodeInfo.new_for_xml(AGENT_XML).interfaces[0]
        self.reg = conn.register_object(AGENT_PATH, info, self._call, None, None)

    def unregister(self):
        if self.reg:
            self.conn.unregister_object(self.reg)
            self.reg = None

    def _call(self, conn, sender, path, iface, method, params, inv):
        a = params.unpack()
        dev = self.name_of(a[0]) if a else ''

        def reject(msg='Rejected'):
            inv.return_dbus_error('org.bluez.Error.Rejected', msg)

        def reply_typed(fmt):
            def r(v):
                if v is None:
                    reject()
                elif fmt:
                    inv.return_value(GLib.Variant(fmt, (v,)))
                else:
                    inv.return_value(None)
            return r
        if method == 'Release':
            inv.return_value(None)
        elif method == 'Cancel':
            self.ui.cancel()
            inv.return_value(None)
        elif method == 'RequestPinCode':
            self.ui.request_pin(dev, reply_typed('(s)'))
        elif method == 'DisplayPinCode':
            self.ui.display_code(dev, a[1])
            inv.return_value(None)
        elif method == 'RequestPasskey':
            self.ui.request_passkey(dev, reply_typed('(u)'))
        elif method == 'DisplayPasskey':
            self.ui.display_code(dev, '%06d' % a[1])
            inv.return_value(None)
        elif method == 'RequestConfirmation':
            self.ui.confirm(dev, '%06d' % a[1], lambda ok: inv.return_value(None) if ok else reject())
        elif method == 'RequestAuthorization':
            self.ui.authorize(dev, None, lambda ok: inv.return_value(None) if ok else reject())
        elif method == 'AuthorizeService':
            svc = SERVICES.get(a[1][:8].lower(), a[1])
            self.ui.authorize(dev, svc, lambda ok: inv.return_value(None) if ok else reject())
        else:
            reject('Unknown method')


# ============================================================================ BlueZ
class BlueZBackend:
    def __init__(self):
        self.listeners = []
        self.agent = None
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        try:                    # never start the service: without a Bluetooth radio it does not run, and the wait of 25 s held up the network icon
            self.om = Gio.DBusObjectManagerClient.new_for_bus_sync(
                Gio.BusType.SYSTEM, Gio.DBusObjectManagerClientFlags.DO_NOT_AUTO_START, BUS, '/', None, None, None)
            for s in ('object-added', 'object-removed', 'interface-added', 'interface-removed',
                      'interface-proxy-properties-changed'):
                self.om.connect(s, self._changed)
            self.om.connect('notify::name-owner', self._changed)
        except GLib.Error:
            self.om = None

    def _changed(self, *a):
        for cb in list(self.listeners):
            cb()

    def subscribe(self, cb):
        self.listeners.append(cb)

    def _ifaces(self, name):
        if not self.om or not self.om.get_name_owner():
            return []
        out = []
        for o in self.om.get_objects():
            i = o.get_interface(name)
            if i:
                out.append(i)
        return out

    @staticmethod
    def _p(proxy, key, default=None):
        v = proxy.get_cached_property(key)
        return v.unpack() if v is not None else default

    def adapter(self):
        ads = sorted(self._ifaces('org.bluez.Adapter1'), key=lambda p: p.get_object_path())
        if not ads:
            return None
        p = ads[0]
        g = lambda k, d=None: self._p(p, k, d)  # noqa: E731
        return {'path': p.get_object_path(), 'name': g('Alias') or g('Name') or 'Bluetooth',
                'address': g('Address', ''), 'powered': g('Powered', False),
                'discoverable': g('Discoverable', False), 'pairable': g('Pairable', False),
                'discoverable_timeout': g('DiscoverableTimeout', 180),
                'discovering': g('Discovering', False), 'power_state': g('PowerState', ''),
                'modalias': g('Modalias', ''), 'class': g('Class', 0)}

    def devices(self, adapter_path=None):
        out = []
        for p in self._ifaces('org.bluez.Device1'):
            g = lambda k, d=None: self._p(p, k, d)  # noqa: E731
            if adapter_path and g('Adapter') != adapter_path:
                continue
            out.append(BTDevice(path=p.get_object_path(), address=g('Address', ''),
                                name=g('Alias') or g('Name') or g('Address', ''), icon=g('Icon', ''),
                                paired=g('Paired', False) or g('Bonded', False),
                                connected=g('Connected', False), trusted=g('Trusted', False),
                                blocked=g('Blocked', False), uuids=g('UUIDs', []), rssi=g('RSSI'),
                                has_name=g('Name') is not None))
        return sorted(out, key=lambda d: d.name.lower())

    def device(self, path):
        for d in self.devices():
            if d.path == path:
                return d
        return None

    def name_of(self, path):
        d = self.device(path)
        return d.name if d else path.rsplit('/', 1)[-1].replace('dev_', '').replace('_', ':')

    # ---------------------------------------------------------------- calls
    def _call(self, path, iface, method, args=None, done=None, timeout=30000):
        def fin(bus, res, *_):
            try:
                bus.call_finish(res)
                done and done(True, '')
            except GLib.Error as e:
                msg = Gio.DBusError.get_remote_error(e) or ''
                done and done(False, '%s %s' % (msg, e.message))
        self.bus.call(BUS, path, iface, method, args, None, Gio.DBusCallFlags.NONE, timeout, None,
                      fin, None)

    def _set(self, path, iface, prop, value, done=None):
        self._call(path, 'org.freedesktop.DBus.Properties', 'Set',
                   GLib.Variant('(ssv)', (iface, prop, value)), done)

    def set_adapter(self, prop, value, done=None):
        ad = self.adapter()
        if ad:
            self._set(ad['path'], 'org.bluez.Adapter1', prop, value, done)

    def set_powered(self, on, done=None):
        ad = self.adapter()
        if not ad:
            return

        def fin(ok, msg):
            if not ok and on and ('Blocked' in msg or ad.get('power_state') == 'off-blocked'):
                # soft rfkill (TLP/radio switch): unblock as the desktop user (uaccess), retry
                subprocess.run(['rfkill', 'unblock', 'bluetooth'], capture_output=True)
                return self._set(ad['path'], 'org.bluez.Adapter1', 'Powered',
                                 GLib.Variant('b', True), done)
            done and done(ok, msg)
        self._set(ad['path'], 'org.bluez.Adapter1', 'Powered', GLib.Variant('b', on), fin)

    def start_discovery(self, done=None):
        ad = self.adapter()
        if ad and not ad['discovering']:
            self._call(ad['path'], 'org.bluez.Adapter1', 'StartDiscovery', None, done)

    def stop_discovery(self):
        ad = self.adapter()
        if ad and ad['discovering']:
            self._call(ad['path'], 'org.bluez.Adapter1', 'StopDiscovery', None, None)

    def pair(self, path, done):
        self._call(path, 'org.bluez.Device1', 'Pair', None, done, timeout=90000)

    def cancel_pairing(self, path):
        self._call(path, 'org.bluez.Device1', 'CancelPairing', None, None)

    def connect_device(self, path, done=None):
        self._call(path, 'org.bluez.Device1', 'Connect', None, done, timeout=45000)

    def disconnect_device(self, path, done=None):
        self._call(path, 'org.bluez.Device1', 'Disconnect', None, done)

    def set_trusted(self, path, on, done=None):
        self._set(path, 'org.bluez.Device1', 'Trusted', GLib.Variant('b', on), done)

    def set_alias(self, path, name, done=None):
        self._set(path, 'org.bluez.Device1', 'Alias', GLib.Variant('s', name), done)

    def remove(self, path, done=None):
        ad = self.adapter()
        if ad:
            self._call(ad['path'], 'org.bluez.Adapter1', 'RemoveDevice',
                       GLib.Variant('(o)', (path,)), done)

    def register_agent(self, ui, default=True):
        if self.agent or common.READONLY or not self.om:
            return
        try:
            self.agent = Agent(self.bus, ui, self.name_of)
        except GLib.Error:
            return

        def registered(ok, msg):
            if ok and default:
                self._call('/org/bluez', 'org.bluez.AgentManager1', 'RequestDefaultAgent',
                           GLib.Variant('(o)', (AGENT_PATH,)), None)
        # whenever the service appears: a radio may be plugged in later, and a restarted service knows no agents
        Gio.bus_watch_name_on_connection(self.bus, BUS, Gio.BusNameWatcherFlags.NONE, lambda *_: self._call(
            '/org/bluez', 'org.bluez.AgentManager1', 'RegisterAgent', GLib.Variant('(os)', (AGENT_PATH, 'KeyboardDisplay')), registered), None)


# ============================================================================ mock
class MockBT:
    def __init__(self):
        self.listeners = []
        self.ad = {'path': '/org/bluez/hci0', 'name': 'PANELESS-PIXELBOOK', 'address': '3C:F8:62:1A:2B:3C',
                   'powered': True, 'discoverable': False, 'pairable': True,
                   'discoverable_timeout': 180, 'discovering': False, 'power_state': 'on',
                   'modalias': 'usb:v8087p0A2Bd0010', 'class': 0x1c010c}
        self.devs = [
            BTDevice(path='/org/bluez/hci0/dev_1', address='4C:87:5D:22:10:9F', name='Bose QC35 II',
                     icon='audio-headset', paired=True, connected=True, trusted=True,
                     uuids=['0000110b-0000-1000-8000-00805f9b34fb', '0000111e-0000-1000-8000-00805f9b34fb',
                            '0000110e-0000-1000-8000-00805f9b34fb']),
            BTDevice(path='/org/bluez/hci0/dev_2', address='F9:D2:93:3C:44:D4', name='MX Master 3',
                     icon='input-mouse', paired=True, connected=False, trusted=True,
                     uuids=['00001812-0000-1000-8000-00805f9b34fb', '0000180f-0000-1000-8000-00805f9b34fb']),
        ]
        self.found = [
            BTDevice(path='/org/bluez/hci0/dev_3', address='A8:9C:ED:01:77:12', name='Pixel 7',
                     icon='phone', rssi=-58),
            BTDevice(path='/org/bluez/hci0/dev_4', address='00:1F:20:AA:31:02', name='Logitech K380',
                     icon='input-keyboard', rssi=-71),
        ]
        self.agent_ui = None

    def subscribe(self, cb):
        self.listeners.append(cb)

    def _changed(self):
        for cb in list(self.listeners):
            cb()

    def adapter(self):
        return dict(self.ad)

    def devices(self, adapter_path=None):
        return sorted(self.devs, key=lambda d: d.name.lower())

    def device(self, path):
        return next((d for d in self.devs if d.path == path), None)

    def name_of(self, path):
        d = self.device(path)
        return d.name if d else path

    def _later(self, f, ms=400):
        GLib.timeout_add(ms, lambda: (f(), self._changed(), False)[2])

    def set_adapter(self, prop, value, done=None):
        key = {'Discoverable': 'discoverable', 'Pairable': 'pairable', 'Alias': 'name',
               'DiscoverableTimeout': 'discoverable_timeout', 'Powered': 'powered'}[prop]
        self.ad[key] = value.unpack()
        self._later(lambda: done and done(True, ''))

    def set_powered(self, on, done=None):
        self.set_adapter('Powered', GLib.Variant('b', on), done)

    def start_discovery(self, done=None):
        self.ad['discovering'] = True

        def add():
            for d in self.found:
                if d not in self.devs:
                    self.devs.append(d)
        self._later(add, 1500)

    def stop_discovery(self):
        self.ad['discovering'] = False

    def pair(self, path, done):
        d = self.device(path)
        ui = self.agent_ui

        def answer(ok):
            if ok:
                d.paired = True
                self._later(lambda: done(True, ''), 800)
            else:
                done(False, 'org.bluez.Error.AuthenticationRejected')
        if ui and d.icon == 'input-keyboard':
            ui.display_code(d.name, '480152')
            self._later(lambda: answer(True), 2500)
        elif ui:
            GLib.timeout_add(700, lambda: (ui.confirm(d.name, '284913', answer), False)[1])
        else:
            answer(True)

    def cancel_pairing(self, path):
        pass

    def connect_device(self, path, done=None):
        d = self.device(path)
        d.connected = True
        self._later(lambda: done and done(True, ''), 900)

    def disconnect_device(self, path, done=None):
        d = self.device(path)
        d.connected = False
        self._later(lambda: done and done(True, ''))

    def set_trusted(self, path, on, done=None):
        self.device(path).trusted = on
        self._later(lambda: done and done(True, ''))

    def set_alias(self, path, name, done=None):
        self.device(path).name = name
        self._later(lambda: done and done(True, ''))

    def remove(self, path, done=None):
        self.devs = [d for d in self.devs if d.path != path]
        self._later(lambda: done and done(True, ''))

    def register_agent(self, ui, default=True):
        self.agent_ui = ui


def backend():
    return MockBT() if common.MOCK else BlueZBackend()
