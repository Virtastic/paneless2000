#!/usr/bin/python3
"""ctl.py batt PCT STATE LEVEL | ac 0|1 | lid 0|1 | add usb|cd [0|1] | rm usb|cd | smart 0|1 | veto 0|1 | sleep 0|1   (drives mock_system.py)
STATE 1 charging 2 discharging 4 full; LEVEL (WarningLevel) 1 none 2 discharging 3 low 4 critical 5 action"""
import sys, dbus
b = dbus.SystemBus(); m = dbus.Interface(b.get_object('org.paneless.Mock', '/org/paneless/Mock'), 'org.paneless.Mock')
U = 'org.freedesktop.UPower'; D = '/org/freedesktop/UPower/devices/'; a = sys.argv[1:]
if a[0] == 'batt':
    for d in ('battery_BAT0', 'DisplayDevice'):
        m.Set(D + d, U + '.Device', 'Percentage', float(a[1])); m.Set(D + d, U + '.Device', 'State', dbus.UInt32(int(a[2])))
        m.Set(D + d, U + '.Device', 'TimeToEmpty', dbus.Int64(int(float(a[1]) * 180))); m.Set(D + d, U + '.Device', 'WarningLevel', dbus.UInt32(int(a[3])))
elif a[0] == 'ac': m.Set(D + 'line_power_AC', U + '.Device', 'Online', bool(int(a[1]))); m.Set('/org/freedesktop/UPower', U, 'OnBattery', not int(a[1]))
elif a[0] == 'lid': m.Set('/org/freedesktop/UPower', U, 'LidIsClosed', bool(int(a[1])))
elif a[0] == 'add': m.Add(a[1], bool(int(a[2])) if len(a) > 2 else True)
elif a[0] == 'rm': m.Remove(a[1])
elif a[0] == 'smart': m.Set('/org/freedesktop/UDisks2/drives/ssd', 'org.freedesktop.UDisks2.Drive.Ata', 'SmartFailing', bool(int(a[1])))
elif a[0] == 'veto': m.Veto(bool(int(a[1])))
elif a[0] == 'sleep': m.Sleep(bool(int(a[1])))
