#!/usr/bin/python3
"""Stub UPower + UDisks2 + login1 on the private system bus. State: /w/hw.json, reloaded when it changes:
{"battery": {"percent": 87, "state": "charging"|"discharging"|"full"} or null, "ac": true, "usb": 0|1|2,
 "sleep": false, "busy": false}"""
import json
import os
import sys

from gi.repository import Gio, GLib

F = '/w/hw.json'
STATE = {'unknown': 0, 'charging': 1, 'discharging': 2, 'empty': 3, 'full': 4}
V = GLib.Variant
UP, UPD, UD = 'org.freedesktop.UPower', 'org.freedesktop.UPower.Device', 'org.freedesktop.UDisks2'
PROPS, OM = 'org.freedesktop.DBus.Properties', 'org.freedesktop.DBus.ObjectManager'
DISP, BAT, LINE = ['/org/freedesktop/UPower/devices/' + n for n in ('DisplayDevice', 'battery_BAT0', 'line_power_AC')]
hw = {}
bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)


def load():
    d = {'battery': {'percent': 87, 'state': 'full'}, 'ac': True, 'usb': 0, 'sleep': False, 'busy': False}
    try:
        d.update(json.load(open(F)))
    except (OSError, ValueError):
        pass
    return d


def upower():
    return {'DaemonVersion': V('s', '1.90.9'), 'OnBattery': V('b', not hw['ac']), 'LidIsClosed': V('b', False),
            'LidIsPresent': V('b', True)}


def dev(path):
    b = hw['battery'] or {'percent': 0, 'state': 'unknown'}
    st = b['state']
    p = {'NativePath': V('s', 'BAT0'), 'Vendor': V('s', 'Google'), 'Model': V('s', 'Pixelbook battery'),
         'Serial': V('s', '00001'), 'UpdateTime': V('t', 0), 'Type': V('u', 2), 'PowerSupply': V('b', True),
         'HasHistory': V('b', False), 'HasStatistics': V('b', False), 'Online': V('b', hw['ac']),
         'Energy': V('d', 41 * b['percent'] / 100), 'EnergyEmpty': V('d', 0.), 'EnergyFull': V('d', 41.),
         'EnergyFullDesign': V('d', 41.), 'EnergyRate': V('d', 8.), 'Voltage': V('d', 7.7), 'ChargeCycles': V('i', 10),
         'Luminosity': V('d', 0.), 'TimeToEmpty': V('x', 3600 * 5 if st == 'discharging' else 0),
         'TimeToFull': V('x', 3000 if st == 'charging' else 0), 'Percentage': V('d', float(b['percent'])),
         'Temperature': V('d', 30.), 'IsPresent': V('b', bool(hw['battery'])), 'State': V('u', STATE[st]),
         'IsRechargeable': V('b', True), 'Capacity': V('d', 100.), 'Technology': V('u', 1), 'WarningLevel': V('u', 1),
         'BatteryLevel': V('u', 1), 'IconName': V('s', 'battery')}
    if path == LINE:
        p.update({'NativePath': V('s', 'AC'), 'Type': V('u', 1), 'IsPresent': V('b', False)})
    return p


def drive(i, usb=True):
    ven, mod = [('SanDisk', 'Cruzer Glide'), ('Kingston', 'DataTraveler 3.0')][i] if usb else ('', 'eMMC')
    return {'Vendor': V('s', ven), 'Model': V('s', mod), 'Serial': V('s', '4C530001'), 'Removable': V('b', usb),
            'Ejectable': V('b', usb), 'MediaRemovable': V('b', usb), 'ConnectionBus': V('s', 'usb' if usb else ''),
            'CanPowerOff': V('b', usb), 'Size': V('t', 16 << 30), 'Optical': V('b', False), 'MediaAvailable': V('b', True),
            'Media': V('s', 'thumb' if usb else ''), 'Revision': V('s', '1.00'), 'Id': V('s', 'x%d' % i),
            'WWN': V('s', ''), 'SiblingId': V('s', '')}


DRV = ['/org/freedesktop/UDisks2/drives/d%d' % i for i in range(2)]
BLK = ['/org/freedesktop/UDisks2/block_devices/sd%c1' % (98 + i) for i in range(2)]
WHERE = ['/media/xubuntu/USB DISK', '/media/xubuntu/BACKUP']
mounted = [True, True]


def block(i):
    d = b'/dev/sd%c1\0' % (98 + i)
    return {'Device': V('ay', d), 'PreferredDevice': V('ay', d), 'Drive': V('o', DRV[i]),
            'IdLabel': V('s', ['USB DISK', 'BACKUP'][i]), 'IdType': V('s', 'vfat'), 'IdUsage': V('s', 'filesystem'),
            'Size': V('t', 16 << 30), 'HintSystem': V('b', False), 'HintIgnore': V('b', False),
            'ReadOnly': V('b', False), 'IdUUID': V('s', 'AB')}


def fs(i):
    return {'MountPoints': V('aay', [WHERE[i].encode() + b'\0'] if mounted[i] else [])}


def managed(n=None):
    out = {'/org/freedesktop/UDisks2/drives/internal': {UD + '.Drive': drive(0, usb=False)}}   # must never be offered
    for i in range(hw['usb'] if n is None else n):
        out[DRV[i]] = {UD + '.Drive': drive(i)}
        out[BLK[i]] = {UD + '.Block': block(i), UD + '.Filesystem': fs(i)}
    return out


def props_of(path, iface):
    if iface == UP:
        return upower()
    if iface == UPD:
        return dev(path)
    i = DRV.index(path) if path in DRV else BLK.index(path)
    return drive(i) if iface.endswith('Drive') else fs(i) if iface.endswith('Filesystem') else block(i)


def pxml(d):
    return ''.join("<property name='%s' type='%s' access='read'/>" % (k, v.get_type_string()) for k, v in d.items())


def call(c, sender, path, iface, meth, args, inv):
    print('call', path, meth, args.unpack() if args else '', flush=True)
    if meth == 'EnumerateDevices':
        inv.return_value(V('(ao)', (([BAT] if hw['battery'] else []) + [LINE],)))
    elif meth == 'GetDisplayDevice':
        inv.return_value(V('(o)', (DISP,)))
    elif meth == 'GetCriticalAction':
        inv.return_value(V('(s)', ('HybridSleep',)))
    elif meth == 'GetManagedObjects':
        inv.return_value(V('(a{oa{sa{sv}}})', (managed(),)))
    elif meth == 'Unmount':
        if hw['busy']:
            return inv.return_dbus_error(UD + '.Error.DeviceBusy', 'Error unmounting: target is busy')
        i = BLK.index(path)
        mounted[i] = False
        emit(path, PROPS, 'PropertiesChanged', V('(sa{sv}as)', (UD + '.Filesystem', fs(i), [])))
        inv.return_value(None)
    elif meth in ('PowerOff', 'Eject'):
        inv.return_value(None)
        set_hw(dict(hw, usb=max(0, hw['usb'] - 1)))
    else:
        inv.return_value(None)


def get(c, sender, path, iface, prop):
    return props_of(path, iface).get(prop)


def export(path, xml):
    for i in Gio.DBusNodeInfo.new_for_xml('<node>%s</node>' % xml).interfaces:
        bus.register_object(path, i, call, get, None)


def emit(path, iface, sig, v):
    bus.emit_signal(None, path, iface, sig, v)


def set_hw(new):
    global hw
    old, hw = hw, new
    if not old:
        return
    print('state', new, flush=True)
    emit('/org/freedesktop/UPower', PROPS, 'PropertiesChanged', V('(sa{sv}as)', (UP, upower(), [])))
    if bool(old['battery']) != bool(new['battery']):
        emit('/org/freedesktop/UPower', UP, 'DeviceAdded' if new['battery'] else 'DeviceRemoved', V('(o)', (BAT,)))
    for p in (DISP, BAT):
        emit(p, PROPS, 'PropertiesChanged', V('(sa{sv}as)', (UPD, dev(p), [])))
    for i in range(2):
        a, b = i < old['usb'], i < new['usb']
        if b and not a:
            mounted[i] = True
            m = managed(2)
            for p in (DRV[i], BLK[i]):
                emit('/org/freedesktop/UDisks2', OM, 'InterfacesAdded', V('(oa{sa{sv}})', (p, m[p])))
        elif a and not b:
            for p, ifs in ((DRV[i], ['.Drive']), (BLK[i], ['.Block', '.Filesystem'])):
                emit('/org/freedesktop/UDisks2', OM, 'InterfacesRemoved', V('(oas)', (p, [UD + x for x in ifs])))
    if old['sleep'] != new['sleep']:
        emit('/org/freedesktop/login1', 'org.freedesktop.login1.Manager', 'PrepareForSleep', V('(b)', (new['sleep'],)))


hw = load()
only = sys.argv[1:] or ['upower', 'udisks', 'login1']
if 'upower' in only:
    export('/org/freedesktop/UPower', "<interface name='%s'><method name='EnumerateDevices'><arg type='ao' direction='out'/></method>"
           "<method name='GetDisplayDevice'><arg type='o' direction='out'/></method><method name='GetCriticalAction'>"
           "<arg type='s' direction='out'/></method><signal name='DeviceAdded'><arg type='o'/></signal>"
           "<signal name='DeviceRemoved'><arg type='o'/></signal>%s</interface>" % (UP, pxml(upower())))
    for p in (DISP, BAT, LINE):
        export(p, "<interface name='%s'><method name='Refresh'/>%s</interface>" % (UPD, pxml(dev(p))))
    Gio.bus_own_name_on_connection(bus, UP, 0, None, None)
if 'udisks' in only:
    export('/org/freedesktop/UDisks2', "<interface name='%s'><method name='GetManagedObjects'><arg type='a{oa{sa{sv}}}' direction='out'/></method>"
           "<signal name='InterfacesAdded'><arg type='o'/><arg type='a{sa{sv}}'/></signal>"
           "<signal name='InterfacesRemoved'><arg type='o'/><arg type='as'/></signal></interface>" % OM)
    opt = "<arg type='a{sv}' direction='in'/>"
    for i in range(2):
        export(DRV[i], "<interface name='%s.Drive'><method name='Eject'>%s</method><method name='PowerOff'>%s</method>%s</interface>"
               % (UD, opt, opt, pxml(drive(i))))
        export(BLK[i], "<interface name='%s.Filesystem'><method name='Unmount'>%s</method>%s</interface><interface name='%s.Block'>%s</interface>"
               % (UD, opt, pxml(fs(i)), UD, pxml(block(i))))
    Gio.bus_own_name_on_connection(bus, UD, 0, None, None)
if 'login1' in only:
    export('/org/freedesktop/login1', "<interface name='org.freedesktop.login1.Manager'><signal name='PrepareForSleep'><arg type='b'/></signal></interface>")
    Gio.bus_own_name_on_connection(bus, 'org.freedesktop.login1', 0, None, None)
last = [os.stat(F).st_mtime_ns if os.path.exists(F) else 0]


def poll():
    m = os.stat(F).st_mtime_ns if os.path.exists(F) else 0
    if m != last[0]:
        last[0] = m
        set_hw(load())
    return True


GLib.timeout_add(200, poll)
GLib.MainLoop().run()
