#!/usr/bin/python3
"""Mock system services for the popups harness, on the sandbox's private system bus: UPower, login1, UDisks2, hostname.
Controlled over D-Bus: org.paneless.Mock /org/paneless/Mock  Set(path, iface, name, variant) / Add(kind) / Remove(kind)
usage: mock_system.py [upower] [login1] [udisks]   (ctl.py talks to it)"""
import sys, dbus, dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
DBusGMainLoop(set_as_default=True)
bus = dbus.SystemBus()
P = 'org.freedesktop.DBus.Properties'; OM = 'org.freedesktop.DBus.ObjectManager'
objs = {}

def log(*a): print(*a, flush=True)

class Obj(dbus.service.Object):
    def __init__(self, path, ifaces, methods=None):
        super().__init__(bus, path); self.path, self.ifaces = path, ifaces; objs[path] = self
    @dbus.service.method(P, in_signature='ss', out_signature='v')
    def Get(self, i, n): return self.ifaces[i][n]
    @dbus.service.method(P, in_signature='s', out_signature='a{sv}')
    def GetAll(self, i): return dbus.Dictionary(self.ifaces.get(i, {}), signature='sv')
    @dbus.service.method(P, in_signature='ssv')
    def Set(self, i, n, v): self.put(i, n, v)
    @dbus.service.signal(P, signature='sa{sv}as')
    def PropertiesChanged(self, i, c, inv): pass
    def put(self, i, n, v):
        self.ifaces[i][n] = v; self.PropertiesChanged(i, {n: v}, dbus.Array([], signature='s'))

U = 'org.freedesktop.UPower'; UD = U + '.Device'
def dev(typ, **kw):
    d = dict(NativePath='', Vendor='SIMPLO', Model='PABAS0241231', Serial='4B20', UpdateTime=dbus.UInt64(0), Type=dbus.UInt32(typ), PowerSupply=True,
             HasHistory=False, HasStatistics=False, Online=False, Energy=20.0, EnergyEmpty=0.0, EnergyFull=41.0, EnergyFullDesign=41.0,
             EnergyRate=8.0, Voltage=7.7, Luminosity=0.0, TimeToEmpty=dbus.Int64(9000), TimeToFull=dbus.Int64(0), Percentage=48.0, Temperature=0.0,
             IsPresent=True, State=dbus.UInt32(2), IsRechargeable=True, Capacity=95.0, Technology=dbus.UInt32(1), WarningLevel=dbus.UInt32(1),
             BatteryLevel=dbus.UInt32(1), IconName='battery-good-symbolic', ChargeCycles=dbus.Int32(-1),
             ChargeStartThreshold=dbus.UInt32(0), ChargeEndThreshold=dbus.UInt32(100), ChargeThresholdEnabled=False, ChargeThresholdSupported=False,
             VoltageMinDesign=0.0, VoltageMaxDesign=0.0, CapacityLevel='')
    d.update(kw); return {UD: d}
class UPower(Obj):
    @dbus.service.method(U, out_signature='ao')
    def EnumerateDevices(self): return [dbus.ObjectPath('/org/freedesktop/UPower/devices/' + n) for n in ('line_power_AC', 'battery_BAT0')]
    @dbus.service.method(U, out_signature='o')
    def GetDisplayDevice(self): return dbus.ObjectPath('/org/freedesktop/UPower/devices/DisplayDevice')
    @dbus.service.method(U, out_signature='s')
    def GetCriticalAction(self): return 'PowerOff'
    @dbus.service.signal(U, signature='o')
    def DeviceAdded(self, o): pass
    @dbus.service.signal(U, signature='o')
    def DeviceRemoved(self, o): pass
class UDev(Obj):
    @dbus.service.method(UD, out_signature='')
    def Refresh(self): pass

L = 'org.freedesktop.login1'; LM = L + '.Manager'
class Login(Obj):
    def __init__(self, *a): super().__init__(*a); self.cant = {}
    @dbus.service.method(LM, in_signature='ssss', out_signature='h')
    def Inhibit(self, what, who, why, mode):
        import os; log('Inhibit', what, who, why, mode); r, w = os.pipe(); self.k = getattr(self, 'k', []) + [r]; return dbus.types.UnixFd(w)
    @dbus.service.method(LM, out_signature='a(ssssuu)')
    def ListInhibitors(self): return dbus.Array([], signature='(ssssuu)')
    @dbus.service.method(LM, in_signature='u', out_signature='o')
    def GetSessionByPID(self, p): return dbus.ObjectPath('/org/freedesktop/login1/session/_31')
    @dbus.service.method(LM, in_signature='s', out_signature='o')
    def GetSession(self, p): return dbus.ObjectPath('/org/freedesktop/login1/session/_31')
    @dbus.service.signal(LM, signature='b')
    def PrepareForSleep(self, b): pass
def _mk(name, act):
    if act:
        def f(self, inter):
            log('login1', name, inter)
            raise dbus.DBusException('Failed to suspend: device or resource busy', name='org.freedesktop.DBus.Error.Failed')
        f.__name__ = name; return dbus.service.method(LM, in_signature='b')(f)
    def g(self): return 'yes'
    g.__name__ = name; return dbus.service.method(LM, out_signature='s')(g)
for n in ('PowerOff', 'Reboot', 'Suspend', 'Hibernate', 'HybridSleep'):
    setattr(Login, 'Can' + n, _mk('Can' + n, False)); setattr(Login, n, _mk(n, True))
Login = type('Login', (Login,), {k: v for k, v in Login.__dict__.items() if k not in ('__dict__', '__weakref__')})

D = 'org.freedesktop.UDisks2'; ROOT = '/org/freedesktop/UDisks2'
def ay(s): return dbus.Array([dbus.Byte(b) for b in s.encode() + b'\0'], signature='y')
def oldrive(kind):
    smart = kind == 'ssd'
    base = dict(Vendor='SanDisk' if kind == 'usb' else 'HL-DT-ST' if kind == 'cd' else 'SAMSUNG', Model={'usb': 'Cruzer Blade', 'cd': 'DVDRAM GP60', 'ssd': 'MZVLW256HEHP'}[kind],
      Revision='1.0', Serial='4C530001', WWN='', Id=kind, Configuration=dbus.Dictionary({}, signature='sv'), Media='thumb' if kind == 'usb' else 'optical_cd_r' if kind == 'cd' else '',
      MediaCompatibility=dbus.Array([], signature='s'), MediaRemovable=kind != 'ssd', MediaAvailable=True, MediaChangeDetected=True, Size=dbus.UInt64(16 << 30),
      TimeDetected=dbus.UInt64(1), TimeMediaDetected=dbus.UInt64(1), Optical=kind == 'cd', OpticalBlank=kind == 'cd', OpticalNumTracks=dbus.UInt32(0),
      OpticalNumAudioTracks=dbus.UInt32(0), OpticalNumDataTracks=dbus.UInt32(0), OpticalNumSessions=dbus.UInt32(0), RotationRate=dbus.Int32(0), ConnectionBus='usb' if kind != 'ssd' else '',
      Seat='seat0', Removable=kind != 'ssd', Ejectable=kind != 'ssd', SortKey=kind, CanPowerOff=kind != 'ssd', SiblingId='')
    ifs = {D + '.Drive': base}
    if smart: ifs[D + '.Drive.Ata'] = dict(SmartSupported=True, SmartEnabled=True, SmartUpdated=dbus.UInt64(1), SmartFailing=False, SmartPowerOnSeconds=dbus.UInt64(0), SmartTemperature=310.0,
      SmartNumAttributesFailing=dbus.Int32(0), SmartNumAttributesFailedInThePast=dbus.Int32(0), SmartNumBadSectors=dbus.Int64(0), SmartSelftestStatus='', SmartSelftestPercentRemaining=dbus.Int32(0),
      PmSupported=False, PmEnabled=False, ApmSupported=False, ApmEnabled=False, AamSupported=False, AamEnabled=False, AamVendorRecommendedValue=dbus.Int32(0), WriteCacheSupported=False, WriteCacheEnabled=False,
      ReadLookaheadSupported=False, ReadLookaheadEnabled=False, SecurityEraseUnitMinutes=dbus.Int32(0), SecurityEnhancedEraseUnitMinutes=dbus.Int32(0), SecurityFrozen=False)
    return ifs
def block(kind, devn, mounted):
    fs = '' if kind == 'cd' else 'vfat' if kind == 'usb' else 'ext4'
    b = dict(Device=ay(devn), PreferredDevice=ay(devn), Symlinks=dbus.Array([], signature='ay'), DeviceNumber=dbus.UInt64(2049), Id='', Size=dbus.UInt64(16 << 30), ReadOnly=False,
      Drive=dbus.ObjectPath(ROOT + '/drives/' + kind), MDRaid=dbus.ObjectPath('/'), MDRaidMember=dbus.ObjectPath('/'), IdUsage='filesystem' if fs else '', IdType=fs, IdVersion='', IdLabel='KINGSTON' if kind == 'usb' else '',
      IdUUID='1234-ABCD', Configuration=dbus.Array([], signature='(sa{sv})'), CryptoBackingDevice=dbus.ObjectPath('/'), HintPartitionable=True, HintSystem=kind == 'ssd', HintIgnore=False, HintAuto=kind != 'ssd',
      HintName='KINGSTON (E:)' if kind == 'usb' else '', HintIconName='', HintSymbolicIconName='', UserspaceMountOptions=dbus.Array([], signature='s'))
    ifs = {D + '.Block': b}
    if fs: ifs[D + '.Filesystem'] = dict(MountPoints=dbus.Array([ay(m) for m in mounted], signature='ay'), Size=dbus.UInt64(0))
    return ifs
class Disk(Obj):
    @dbus.service.method(D + '.Filesystem', in_signature='a{sv}')
    def Unmount(self, o):
        log('Unmount', self.path)
        if veto: raise dbus.DBusException('Error unmounting /dev/sdb1: target is busy', name='org.freedesktop.UDisks2.Error.DeviceBusy')
        self.put(D + '.Filesystem', 'MountPoints', dbus.Array([], signature='ay'))
    @dbus.service.method(D + '.Filesystem', in_signature='a{sv}', out_signature='s')
    def Mount(self, o): m = '/media/User/KINGSTON'; self.put(D + '.Filesystem', 'MountPoints', dbus.Array([ay(m)], signature='ay')); return m
    @dbus.service.method(D + '.Drive', in_signature='a{sv}')
    def PowerOff(self, o): log('PowerOff', self.path); GLib.idle_add(remove, self.path.rsplit('/', 1)[1])
    @dbus.service.method(D + '.Drive', in_signature='a{sv}')
    def Eject(self, o): log('Eject', self.path)
veto = False
class Mgr(dbus.service.Object):
    @dbus.service.method(OM, out_signature='a{oa{sa{sv}}}')
    def GetManagedObjects(self):
        return dbus.Dictionary({dbus.ObjectPath(p): {i: dbus.Dictionary(v, signature='sv') for i, v in o.ifaces.items()} for p, o in objs.items() if p.startswith(ROOT + '/')}, signature='oa{sa{sv}}')
    @dbus.service.signal(OM, signature='oa{sa{sv}}')
    def InterfacesAdded(self, o, i): pass
    @dbus.service.signal(OM, signature='oas')
    def InterfacesRemoved(self, o, i): pass
mgr = None
DEVS = {'usb': ('sdb1', '/dev/sdb1', ['/media/User/KINGSTON']), 'ssd': ('nvme0n1p2', '/dev/nvme0n1p2', ['/']), 'cd': ('sr0', '/dev/sr0', [])}
def add(kind, mounted=True):
    n, d, m = DEVS[kind]
    for p, i in ((ROOT + '/drives/' + kind, oldrive(kind)), (ROOT + '/block_devices/' + n, block(kind, d, m if mounted else []))):
        o = Disk(p, i); mgr.InterfacesAdded(dbus.ObjectPath(p), {k: dbus.Dictionary(v, signature='sv') for k, v in i.items()})
def remove(kind):
    for p in (ROOT + '/block_devices/' + DEVS[kind][0], ROOT + '/drives/' + kind):
        o = objs.pop(p, None)
        if o: o.remove_from_connection(); mgr.InterfacesRemoved(dbus.ObjectPath(p), list(o.ifaces))

class Mock(dbus.service.Object):
    @dbus.service.method('org.paneless.Mock', in_signature='sssv')
    def Set(self, path, i, n, v): objs[path].put(i, n, v)
    @dbus.service.method('org.paneless.Mock', in_signature='sb')
    def Add(self, kind, mounted): add(kind, mounted)
    @dbus.service.method('org.paneless.Mock', in_signature='s')
    def Remove(self, kind): remove(kind)
    @dbus.service.method('org.paneless.Mock', in_signature='b')
    def Veto(self, v): global veto; veto = bool(v)
    @dbus.service.method('org.paneless.Mock', in_signature='b')
    def Sleep(self, v): objs['/org/freedesktop/login1'].PrepareForSleep(v)

want = sys.argv[1:] or ['upower', 'login1', 'udisks']
names = [dbus.service.BusName('org.paneless.Mock', bus)]
Mock(bus, '/org/paneless/Mock')
if 'upower' in want:
    names.append(dbus.service.BusName(U, bus))
    UPower('/org/freedesktop/UPower', {U: dict(DaemonVersion='1.91.1', OnBattery=False, LidIsClosed=False, LidIsPresent=True)})
    b = '/org/freedesktop/UPower/devices/'
    UDev(b + 'line_power_AC', dev(1, Online=True, NativePath='AC')); UDev(b + 'battery_BAT0', dev(2, NativePath='BAT0', State=dbus.UInt32(1)))
    UDev(b + 'DisplayDevice', dev(2, State=dbus.UInt32(1)))
if 'login1' in want:
    names.append(dbus.service.BusName(L, bus))
    Login('/org/freedesktop/login1', {LM: dict(OnExternalPower=True, Docked=False, LidClosed=False, HandleLidSwitch='suspend', IdleHint=False)})
    Obj('/org/freedesktop/login1/session/_31', {L + '.Session': dict(Id='1', Active=True, State='active', LockedHint=False, IdleHint=False, Name='User', Type='x11', Class='user')})
    names.append(dbus.service.BusName('org.freedesktop.systemd1', bus))        # a standby that failed
    Obj('/org/freedesktop/systemd1/unit/systemd_2dsuspend_2eservice', {'org.freedesktop.systemd1.Service': dict(Result='exit-code')})
if 'udisks' in want:
    mgr = Mgr(bus, ROOT); names.append(dbus.service.BusName(D, bus))
    Obj(ROOT + '/Manager', {D + '.Manager': dict(Version='2.10.91', SupportedFilesystems=dbus.Array(['ext4', 'vfat'], signature='s'))})
    add('ssd')
log('ready', want); GLib.MainLoop().run()
