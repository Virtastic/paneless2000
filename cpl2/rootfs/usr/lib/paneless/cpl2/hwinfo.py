"""The Hardware pages (Mouse, Keyboard, Sounds, drives) and the Add/Remove Hardware wizard ask here what Device Manager knows
about a device: its true state, maker, place and revision. The list itself is Device Manager's (admintools/devices.py)."""
import importlib.util
import os
import sys
import threading

from cplbase import GLib, read, spawn

LIST = '/usr/local/lib/paneless/admintools/devices.py'


def scan():
    """[Device]; [] if the list cannot be had"""
    try:
        if 'paneless_devices' not in sys.modules:
            spec = importlib.util.spec_from_file_location('paneless_devices', LIST)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            sys.modules['paneless_devices'] = mod
        return sys.modules['paneless_devices'].scan()
    except Exception as e:                                          # noqa: BLE001 - a page without this is still a page
        print('hwinfo: %r' % e, file=sys.stderr)
        return []


def ask(done):
    """done([Device]) later, in the window's own thread"""
    threading.Thread(target=lambda: GLib.idle_add(done, scan()), daemon=True).start()


def revision(d):
    """the hardware's own revision: PCI has one byte, USB a number like 1.10"""
    path = d.syspath or ''
    while path.startswith('/sys/devices/'):
        pci, usb = read(path + '/revision').strip(), read(path + '/bcdDevice').strip()
        if pci.startswith('0x'):
            return '%d' % int(pci, 16)
        if len(usb) == 4:
            return '%s.%s' % (usb[:2].lstrip('0') or '0', usb[2:])
        path = os.path.dirname(path)
    return 'Not available'


def by_input_name(devs, name):
    """the device behind a pointer or keyboard, by the name the kernel gave it"""
    return next((d for d in devs if d.extra.get('kname') == name), None)


def by_card(devs, number):
    """the device a sound card belongs to: itself or the nearest one above it"""
    path = os.path.realpath('/sys/class/sound/card%s/device' % number)
    mine = [d for d in devs if d.syspath and (path + '/').startswith(d.syspath + '/')]
    return max(mine, key=lambda d: len(d.syspath), default=None)


def properties(d):
    """Device Manager with the device's own Properties"""
    spawn(['devmgmt', '--device', d.syspath] if d is not None and d.syspath else ['paneless-cpl', 'devmgr'])
