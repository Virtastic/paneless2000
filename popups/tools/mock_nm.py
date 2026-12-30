#!/usr/bin/python3
"""NetworkManager stand-in: one Wi-Fi card, not connected."""
import dbus, dbus.service, dbus.mainloop.glib
from gi.repository import GLib
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus = dbus.SystemBus(); name = dbus.service.BusName('org.freedesktop.NetworkManager', bus)
N = 'org.freedesktop.NetworkManager'; R = '/org/freedesktop/NetworkManager'; DEV = R + '/Devices/1'; CON = R + '/Settings/1'
P, U, AO, AS = dbus.ObjectPath, dbus.UInt32, lambda *a: dbus.Array([P(x) for x in a], signature='o'), lambda *a: dbus.Array(a, signature='s')
objs = {
    R: {N: {'Devices': AO(DEV), 'AllDevices': AO(DEV), 'ActiveConnections': AO(), 'Checkpoints': AO(), 'NetworkingEnabled': True, 'WirelessEnabled': True,
            'WirelessHardwareEnabled': True, 'WwanEnabled': True, 'WwanHardwareEnabled': True, 'WimaxEnabled': False, 'WimaxHardwareEnabled': False,
            'PrimaryConnection': P('/'), 'PrimaryConnectionType': '', 'ActivatingConnection': P('/'), 'Startup': False, 'Version': '1.54.0', 'Metered': U(0),
            'State': U(20), 'Connectivity': U(1), 'ConnectivityCheckAvailable': False, 'ConnectivityCheckEnabled': False, 'ConnectivityCheckUri': '',
            'Capabilities': dbus.Array([], signature='u'), 'GlobalDnsConfiguration': dbus.Dictionary({}, signature='sv')}},
    R + '/Settings': {N + '.Settings': {'Connections': AO(), 'Hostname': 'paneless', 'CanModify': True}},
    DEV: {N + '.Device': {'Udi': '/sys/wlan0', 'Path': 'pci', 'Interface': 'wlan0', 'IpInterface': 'wlan0', 'Driver': 'iwlwifi', 'DriverVersion': '1', 'FirmwareVersion': '1',
            'Capabilities': U(1), 'State': U(60), 'StateReason': dbus.Struct((U(60), U(0)), signature='uu'), 'ActiveConnection': P('/'), 'Ip4Config': P('/'),
            'Ip6Config': P('/'), 'Dhcp4Config': P('/'), 'Dhcp6Config': P('/'), 'Managed': True, 'Autoconnect': True, 'FirmwareMissing': False,
            'NmPluginMissing': False, 'DeviceType': U(2), 'AvailableConnections': AO(), 'PhysicalPortId': '', 'Mtu': U(1500), 'Metered': U(0),
            'Real': True, 'Ip4Connectivity': U(1), 'Ip6Connectivity': U(1), 'InterfaceFlags': U(3), 'HwAddress': '00:11:22:33:44:55', 'Ports': AO()},
          N + '.Device.Wireless': {'HwAddress': '00:11:22:33:44:55', 'PermHwAddress': '00:11:22:33:44:55', 'Mode': U(2), 'Bitrate': U(54000), 'AccessPoints': AO(),
            'ActiveAccessPoint': P('/'), 'WirelessCapabilities': U(0x7ff), 'LastScan': dbus.Int64(1)}}}


class O(dbus.service.Object):
    def __init__(self, path): super().__init__(bus, path); self.p = path
    @dbus.service.method('org.freedesktop.DBus.Properties', in_signature='ss', out_signature='v')
    def Get(self, i, n): return objs[self.p][i][n]
    @dbus.service.method('org.freedesktop.DBus.Properties', in_signature='s', out_signature='a{sv}')
    def GetAll(self, i): return dbus.Dictionary(objs[self.p].get(i, {}), signature='sv')


class Root(dbus.service.Object):
    @dbus.service.method('org.freedesktop.DBus.ObjectManager', out_signature='a{oa{sa{sv}}}')
    def GetManagedObjects(self):
        return dbus.Dictionary({P(p): dbus.Dictionary({i: dbus.Dictionary(v, signature='sv') for i, v in d.items()}, signature='sa{sv}')
                                for p, d in objs.items()}, signature='oa{sa{sv}}')


class NMgr(O):
    @dbus.service.method(N, out_signature='a{ss}')
    def GetPermissions(self): return dbus.Dictionary({N + '.network-control': 'yes'}, signature='ss')


r = Root(bus, '/org/freedesktop'); n = NMgr(R); s = O(R + '/Settings'); d = O(DEV)
GLib.MainLoop().run()
