"""Hardware inventory for Device Manager / System Information (no GTK here).

Sources: /sys (PCI, USB, block, input, ACPI, DRM, tty), `udevadm info --export-db`,
`lspci -vmmDk` (pci.ids names), /proc/cpuinfo, /proc/interrupts, /proc/asound/cards,
`modinfo` (driver tab).  Everything is read-only and works as a normal user.
Device classes, generic device names and status texts are the Windows 2000 ones.
"""
import glob
import json
import os
import re
import subprocess
import sys
import time

import paneless_region as region

SYS = os.environ.get('PANELESS_SYSFS', '/sys')
STATE_DIR = '/run/paneless-admintools/disabled'
DISABLED = '/etc/paneless/devices-disabled.json'

# Win2K device setup classes -> icon
CLASS_ICONS = {
    'Batteries': 'dev-battery',
    'Bluetooth Radios': 'dev-wireless',
    'Computer': 'dev-computer',
    'Disk drives': 'dev-disk',
    'Display adapters': 'dev-display',
    'DVD/CD-ROM drives': 'dev-cdrom',
    'Floppy disk controllers': 'dev-hdc',
    'Floppy disk drives': 'dev-floppy',
    'Human Interface Devices': 'dev-hid',
    'IDE ATA/ATAPI controllers': 'dev-hdc',
    'IEEE 1394 Bus host controllers': 'dev-1394',
    'Imaging devices': 'dev-imaging',
    'Infrared devices': 'dev-infrared',
    'Keyboards': 'dev-keyboard',
    'Mice and other pointing devices': 'dev-mouse',
    'Modems': 'dev-modem',
    'Monitors': 'dev-monitor',
    'Network adapters': 'dev-net',
    'Non-Plug and Play Drivers': 'dev-legacy',
    'Other devices': 'dev-unknown',
    'PCMCIA adapters': 'dev-pcmcia',
    'Ports (COM & LPT)': 'dev-ports',
    'Processors': 'dev-processor',
    'SCSI and RAID controllers': 'dev-scsi',
    'Smart card readers': 'dev-smartcard',
    'Sound, video and game controllers': 'dev-sound',
    'Storage volumes': 'dev-disk',
    'System devices': 'dev-system',
    'Universal Serial Bus controllers': 'dev-usb',
}
HIDDEN_CLASSES = {'Non-Plug and Play Drivers', 'Storage volumes'}

# What the kernel says about a device, in devmgr.dll's words: (sentence, what to do about it)
TROUBLE = 'Click Troubleshooter to start the troubleshooter for this device.'
STATUS = {
    'ok': ('This device is working properly.',
           'If you are having problems with this device, click Troubleshooter to start the troubleshooter.'),
    # no driver of this Windows fits the device
    'nodriver': ('The drivers for this device are not installed. (Code 28)',
                 'To reinstall the drivers for this device, click Reinstall Driver.'),
    # switched off here, or its USB port refuses it
    'disabled': ('This device is disabled. (Code 22)', 'Click Enable Device to enable this device.'),
    # there is a driver, it is loaded, but it did not take the device or the device does nothing
    'nostart': ('This device cannot start. (Code 10)', TROUBLE),
    # there is a driver, but it is not loaded
    'notloaded': ('This device is not working properly because Windows cannot load the drivers required for this device. (Code 31)',
                  TROUBLE),
    # the drive no longer answers
    'gone': ('This device is not present, is not working properly, or does not have all its drivers installed. (Code 24)', TROUBLE),
    # drivers without a device: stopped by hand; startup type Disabled
    'stopped': ('This device is not started.', ''),
    'unwanted': ('A driver for this device was not required, and has been disabled. (Code 32)', TROUBLE),
}

ACPI_NAMES = {
    'PNP0000': 'Programmable interrupt controller',
    'PNP0100': 'System timer',
    'PNP0103': 'High precision event timer',
    'PNP0200': 'Direct memory access controller',
    'PNP0800': 'System speaker',
    'PNP0B00': 'System CMOS/real time clock',
    'PNP0C01': 'System board',
    'PNP0C02': 'Motherboard resources',
    'PNP0A03': 'PCI bus',
    'PNP0A08': 'PCI bus',
    'PNP0C04': 'Numeric data processor',
    'PNP0C09': 'Microsoft ACPI-Compliant Embedded Controller',
    'PNP0C0B': 'ACPI Fan',
    'PNP0C0C': 'ACPI Power Button',
    'PNP0C0D': 'ACPI Lid',
    'PNP0C0E': 'ACPI Sleep Button',
    'PNP0C14': 'Microsoft Windows Management Interface for ACPI',
    'LNXPWRBN': 'ACPI Fixed Feature Button',
    'LNXSYSTM': 'Microsoft ACPI-Compliant System',
    'LNXTHERM': 'ACPI Thermal Zone',
    'ACPI000E': 'ACPI Wake Alarm',
    'PNP0700': 'Standard floppy disk controller',
}
ACPI_BATTERY = {'PNP0C0A': 'Microsoft ACPI-Compliant Control Method Battery',
                'ACPI0003': 'Microsoft AC Adapter'}
# ACPI device -> /proc/interrupts action name, for the Resources tab
ACPI_IRQ_NAMES = {'PNP0B00': ('rtc0',), 'PNP0100': ('timer',), 'PNP0000': ('cascade',),
                  'PNP0C09': ('acpi',), 'LNXSYSTM': ('acpi',)}

PCI_GENERIC = {
    0x0600: 'PCI standard host CPU bridge', 0x0601: 'PCI standard ISA bridge',
    0x0604: 'PCI standard PCI-to-PCI bridge', 0x0680: 'PCI System Peripheral',
    0x0c03: 'Standard Universal PCI to USB Host Controller', 0x0c05: 'SM Bus Controller',
    0x0300: 'Video Controller (VGA Compatible)', 0x0302: '3D Video Controller',
    0x0403: 'PCI Multimedia Audio device', 0x0401: 'PCI Multimedia Audio device',
    0x0200: 'Ethernet Controller', 0x0280: 'Network Controller',
    0x0106: 'Standard Dual Channel PCI IDE Controller', 0x0101: 'Standard Dual Channel PCI IDE Controller',
    0x0108: 'PCI Mass Storage Controller', 0x0500: 'PCI standard RAM Controller',
    0x0780: 'PCI Simple Communications Controller', 0x0880: 'Base System Device',
    0x1180: 'PCI Data Acquisition and Signal Processing Controller',
}


class Device:
    def __init__(self, cls, name, **kw):
        self.cls = cls
        self.name = name
        self.syspath = kw.get('syspath')          # /sys/devices/...
        self.manufacturer = kw.get('manufacturer', '')
        self.location = kw.get('location', '')
        self.driver = kw.get('driver', '')        # bound kernel driver
        self.module = kw.get('module', '')        # kernel module
        self.status = kw.get('status', 'ok')      # a key of STATUS
        self.resources = kw.get('resources', [])  # [(type, setting)]
        self.hidden = kw.get('hidden', False)
        self.bus = kw.get('bus', '')
        self.extra = kw.get('extra', {})          # more facts for Properties/msinfo
        self.can_disable = kw.get('can_disable', False)

    @property
    def display_class(self):
        if self.status == 'nodriver':
            return 'Other devices'
        return self.cls

    @property
    def icon(self):
        return CLASS_ICONS.get(self.cls, 'dev-unknown') if self.status != 'nodriver' \
            else 'dev-unknown'

    @property
    def overlay(self):
        return {'ok': None, 'stopped': None, 'disabled': 'ovl-disabled'}.get(self.status, 'ovl-problem')

    @property
    def status_text(self):
        return STATUS[self.status][0]

    @property
    def advice(self):
        return STATUS[self.status][1]


def _read(path, default=''):
    try:
        with open(path, errors='replace') as f:
            return f.read().strip()
    except OSError:
        return default


def _run(cmd, timeout=10):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              errors='replace').stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def udev_db():
    """devpath (/devices/...) -> {KEY: VALUE} from `udevadm info --export-db`."""
    db = {}
    cur = None
    for line in _run(['udevadm', 'info', '--export-db'], 20).splitlines():
        if line.startswith('P: '):
            cur = {}
            db[line[3:]] = cur
        elif line.startswith('E: ') and cur is not None:
            k, _, v = line[3:].partition('=')
            cur[k] = v
    return db


def lspci_names():
    res = {}
    cur = {}
    for line in _run(['lspci', '-vmmDk']).splitlines() + ['']:
        if not line.strip():
            if 'Slot' in cur:
                res[cur['Slot']] = cur
            cur = {}
            continue
        k, _, v = line.partition(':')
        k, v = k.strip(), v.strip()
        cur[k] = cur['Module'] + ' ' + v if k == 'Module' and k in cur else v        # several drivers can fit
    return res


def interrupts():
    """irq number -> list of action names, from /proc/interrupts."""
    res = {}
    try:
        lines = open('/proc/interrupts').read().splitlines()
    except OSError:
        return res
    ncpu = len(lines[0].split()) if lines else 0
    for line in lines[1:]:
        parts = line.split()
        if not parts or not parts[0].rstrip(':').isdigit():
            continue
        irq = int(parts[0].rstrip(':'))
        rest = parts[1 + ncpu:]
        # chip, hwirq-type, then the action list (comma separated)
        names = ' '.join(rest[2:]) if len(rest) > 2 else ' '.join(rest)
        res[irq] = [n.strip() for n in names.split(',') if n.strip()]
    return res


def _short_vendor(v):
    v = re.sub(r'\s*\[[^\]]*\]$', '', v or '').strip()
    if v.startswith('Intel'):
        return 'Intel(R)'
    for suf in (' Corporation', ' Corp.', ' Co., Ltd.', ' Co., Ltd', ' Inc.', ', Inc.', ' Ltd.',
                ' Semiconductor', ' Technology', ' Technologies'):
        if v.endswith(suf):
            v = v[:-len(suf)]
    return v.strip(' ,')


def _strip_ids(s):
    return re.sub(r'\s*\[[0-9a-f]{4}\]$', '', s or '').strip()


def _ids(p):
    """As ids() in paneless-admintools-helper"""
    for names in (('vendor', 'device', 'subsystem_vendor', 'subsystem_device'), ('idVendor', 'idProduct'), ('../idVendor', '../idProduct'), ('modalias',)):
        if all(os.path.isfile(os.path.join(p, n)) for n in names):
            return ':'.join(_read(os.path.join(p, n)) for n in names)
    return ''


def _disabled_state():
    """Devices disabled with the helper: its list, and one file per device, '<sysfs path> <driver>', of a release before 23"""
    res = {}
    try:
        with open(DISABLED, encoding='utf-8') as f:
            all_ = {p: True for p, d in json.load(f).items() if _ids(p) == d['ids']}
        # one with a driver works: it became the only keyboard, say. In Safe Mode all work; there the list itself is shown, to be corrected.
        safe = any(w == 'recovery' or w.startswith('systemd.unit=') for w in _read('/proc/cmdline').split())
        res = {p: True for p in all_ if safe or not os.path.exists(p + '/driver')}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    try:
        for name in os.listdir(STATE_DIR):
            p = os.path.join(STATE_DIR, name)
            if os.path.isfile(p):
                line = _read(p)
                if line:
                    res[line.split()[0]] = True
    except OSError:
        pass
    return res


def _drv(path):
    d = os.path.join(path, 'driver')
    drv = os.path.basename(os.path.realpath(d)) if os.path.exists(d) else ''
    mod = ''
    m = os.path.join(d, 'module')
    if os.path.exists(m):
        mod = os.path.basename(os.path.realpath(m))
    return drv, mod


def _pci_resources(path, irqmap):
    res = []
    irq = _read(os.path.join(path, 'irq'), '0')
    irqs = []
    if irq.isdigit() and int(irq) > 0:
        irqs.append(int(irq))
    msi = os.path.join(path, 'msi_irqs')
    if not irqs and os.path.isdir(msi):
        try:
            irqs = sorted(int(x) for x in os.listdir(msi) if x.isdigit())[:1]
        except OSError:
            pass
    for i in irqs:
        res.append(('IRQ', '%d' % i))
    for line in _read(os.path.join(path, 'resource')).splitlines()[:7]:
        try:
            s, e, fl = (int(x, 16) for x in line.split())
        except ValueError:
            continue
        if not s and not e:
            continue
        if fl & 0x100:
            res.append(('I/O Range', '%04X-%04X' % (s, e)))
        elif fl & 0x200:
            w = 16 if e > 0xffffffff else 8
            res.append(('Memory Range', '%0*X-%0*X' % (w, s, w, e)))
    return res


def _loaded(module):
    """in the kernel now, as a module or built in"""
    return os.path.isdir(os.path.join(SYS, 'module', module.replace('-', '_')))


def _without_driver(modules):
    """The state of a device that no driver has taken; modules = the drivers that fit it"""
    if not modules:
        return 'nodriver'
    return 'nostart' if any(_loaded(m) for m in modules) else 'notloaded'


def _usb_modules(path):
    """the drivers that fit one of the device's functions"""
    ids = {_read(p) for p in glob.glob(os.path.join(path, os.path.basename(path) + ':*', 'modalias'))}
    out = []
    for i in sorted(i for i in ids if i):
        out += _run(['modprobe', '-R', i]).split()
    return out


def _health(devs):
    """Devices with a driver that do not work all the same: what the kernel reports, and what a working one always has."""
    cards = [os.path.realpath(os.path.join(c, 'device')) for c in glob.glob(os.path.join(SYS, 'class/sound/card*'))]
    on_bus = [c for c in cards if re.search(r'/(0000:[0-9a-f:.]+|usb\d+/.*)$', c)]
    for d in devs:
        if d.status != 'ok' or not d.syspath:
            continue
        code = int(d.extra.get('class', '0') or '0', 16)
        if _read(os.path.join(d.syspath, 'power/runtime_status')) == 'error':
            d.status = 'nostart'
        elif d.cls in ('Disk drives', 'DVD/CD-ROM drives'):
            if _read(os.path.join(d.syspath, 'device/state')) in ('offline', 'transport-offline', 'dead', 'deleting', 'deleting (no IO)'):
                d.status = 'gone'
        elif d.bus == 'PCI' and code in (0x0200, 0x0280):
            if not any(glob.glob(os.path.join(d.syspath, *deep, kind, '*'))
                       for kind in ('net', 'ieee80211', 'wwan') for deep in ((), ('*',), ('*', '*'))):
                d.status = 'nostart'
        elif d.bus == 'PCI' and code >> 8 == 0x03 and d.driver in ('i915', 'xe', 'amdgpu', 'radeon', 'nouveau'):
            if not glob.glob(os.path.join(d.syspath, 'drm/card*')):
                d.status = 'nostart'
        elif d.bus == 'PCI' and code in (0x0401, 0x0403):
            # a card on the platform bus (Pixelbook) can belong to this controller without lying below it
            if len(cards) == len(on_bus) and not any(c == d.syspath or c.startswith(d.syspath + '/') for c in cards):
                d.status = 'nostart'


def scan(show_all=True):
    """Return the list of Device objects for this machine."""
    db = udev_db()
    names = lspci_names()
    irqmap = interrupts()
    disabled = _disabled_state()
    devs = []

    # Computer ---------------------------------------------------------------------------
    ncpu = 0
    cpus = []
    for block in _read('/proc/cpuinfo').split('\n\n'):
        info = {}
        for line in block.splitlines():
            k, _, v = line.partition(':')
            info[k.strip()] = v.strip()
        if 'processor' in info:
            ncpu += 1
            cpus.append(info)
    acpi = os.path.isdir(os.path.join(SYS, 'firmware/acpi'))
    if acpi:
        cname = 'ACPI Multiprocessor PC' if ncpu > 1 else \
            'Advanced Configuration and Power Interface (ACPI) PC'
    else:
        cname = 'Standard PC'
    devs.append(Device('Computer', cname, manufacturer='(Standard computers)',
                       location='', driver='', extra={'kernel': os.uname().release}))

    # Processors ------------------------------------------------------------------------
    for i, info in enumerate(cpus):
        name = info.get('model name') or info.get('Processor') or info.get('cpu model') or 'Processor'
        name = re.sub(r'\s+', ' ', name)
        vend = info.get('vendor_id', '')
        man = {'GenuineIntel': 'Intel', 'AuthenticAMD': 'AMD'}.get(vend, vend)
        cpath = os.path.join(SYS, 'devices/system/cpu/cpu%d' % i)
        drv = os.path.basename(os.path.realpath(os.path.join(cpath, 'cpufreq'))) \
            if os.path.exists(os.path.join(cpath, 'cpufreq')) else ''
        gov = _read(os.path.join(cpath, 'cpufreq/scaling_driver'))
        devs.append(Device('Processors', name, manufacturer=man, location='',
                           syspath=os.path.realpath(cpath), driver=gov or 'processor',
                           module=gov if gov and not gov.startswith('intel_pstate') else '',
                           extra={'mhz': info.get('cpu MHz', ''), 'cpu': i}))

    # PCI -------------------------------------------------------------------------------
    for path in sorted(glob.glob(os.path.join(SYS, 'bus/pci/devices/*'))):
        slot = os.path.basename(path)
        real = os.path.realpath(path)
        try:
            ccode = int(_read(os.path.join(path, 'class'), '0'), 16)
        except ValueError:
            ccode = 0
        base, sub = ccode >> 16, (ccode >> 8) & 0xff
        cs = (base << 8) | sub
        info = names.get(slot, {})
        vendor = _strip_ids(info.get('Vendor', ''))
        dname = _strip_ids(info.get('Device', ''))
        udev = db.get(real[len(SYS):], {})
        vendor = vendor or udev.get('ID_VENDOR_FROM_DATABASE', '')
        if not dname or dname.lower().startswith('device'):
            dname = udev.get('ID_MODEL_FROM_DATABASE', '') or ''
        if not dname or dname.lower().startswith('device'):
            name = PCI_GENERIC.get(cs, 'PCI Device')
        else:
            sv = _short_vendor(vendor)
            name = dname if dname.startswith(sv) else ('%s %s' % (sv, dname)).strip()
        if base == 0x01:
            cls = {0x01: 'IDE ATA/ATAPI controllers', 0x06: 'IDE ATA/ATAPI controllers',
                   0x02: 'Floppy disk controllers'}.get(sub, 'SCSI and RAID controllers')
        elif base == 0x02:
            cls = 'Network adapters'
        elif base == 0x03:
            cls = 'Display adapters'
        elif base == 0x04:
            cls = 'Sound, video and game controllers'
        elif base == 0x07:
            cls = {0x00: 'Ports (COM & LPT)', 0x01: 'Ports (COM & LPT)',
                   0x03: 'Modems'}.get(sub, 'System devices')
        elif base == 0x09:
            cls = 'Human Interface Devices'
        elif base == 0x0c:
            cls = {0x03: 'Universal Serial Bus controllers',
                   0x00: 'IEEE 1394 Bus host controllers'}.get(sub, 'System devices')
        elif base == 0x0d:
            cls = 'Bluetooth Radios' if sub == 0x11 else 'Network adapters'
        elif base == 0x06 and sub == 0x07:
            cls = 'PCMCIA adapters'
        else:
            cls = 'System devices'
        drv, mod = _drv(path)
        if not mod:
            mod = info.get('Module', '').split()[0] if info.get('Module') else ''
        status = 'ok'
        # Linux needs no driver for bridges, RAM controllers and base system peripherals;
        # Windows 2000 shows those as working "System devices" too.
        if not drv and base not in (0x05, 0x06, 0x08, 0x11, 0x0b):
            status = _without_driver(info.get('Module', '').split())
        if real in disabled:
            status = 'disabled'
        bus, dev, fn = slot.split(':')[1], slot.split(':')[2].split('.')[0], slot.split('.')[-1]
        devs.append(Device(cls, name, syspath=real, manufacturer=_short_vendor(vendor) or vendor,
                           location='PCI bus %d, device %d, function %d' % (
                               int(bus, 16), int(dev, 16), int(fn, 16)),
                           driver=drv, module=mod, status=status, bus='PCI',
                           resources=_pci_resources(path, irqmap),
                           can_disable=bool(drv) or status == 'disabled',
                           extra={'slot': slot, 'class': '%04X' % cs,
                                  'ids': '%s:%s' % (_read(path + '/vendor')[2:],
                                                    _read(path + '/device')[2:])}))

    # USB -------------------------------------------------------------------------------
    for path in sorted(glob.glob(os.path.join(SYS, 'bus/usb/devices/*'))):
        if not os.path.exists(os.path.join(path, 'idVendor')):
            continue
        real = os.path.realpath(path)
        base = os.path.basename(path)
        udev = db.get(real[len(SYS):], {})
        dclass = _read(os.path.join(path, 'bDeviceClass'), '00')
        product = _read(os.path.join(path, 'product')) or \
            udev.get('ID_MODEL_FROM_DATABASE', '') or udev.get('ID_MODEL', '').replace('_', ' ')
        manu = _read(os.path.join(path, 'manufacturer')) or udev.get('ID_VENDOR_FROM_DATABASE', '')
        ifaces = []
        for ip in sorted(glob.glob(os.path.join(path, base + ':*'))):
            icls = _read(os.path.join(ip, 'bInterfaceClass'), '00')
            idrv, imod = _drv(ip)
            ifaces.append((icls, idrv, imod, os.path.realpath(ip)))
        port = base.split('-')[-1].split('.')[-1] if '-' in base else '0'
        hub = _read(os.path.join(os.path.dirname(real), 'devnum'), '0')
        loc = 'Port_#%04d.Hub_#%04d' % (int(port) if port.isdigit() else 0,
                                         int(hub) if hub.isdigit() else 0)
        drv, mod = _drv(path)
        common = dict(manufacturer=manu or '(Standard USB Host Controller)', bus='USB')
        if base.startswith('usb'):
            devs.append(Device('Universal Serial Bus controllers', 'USB Root Hub', syspath=real,
                               location='', driver=drv or 'hub', module='usbcore',
                               manufacturer='(Standard USB Host Controller)', bus='USB'))
            continue
        if dclass == '09':
            devs.append(Device('Universal Serial Bus controllers', 'Generic USB Hub',
                               syspath=real, location=loc, driver='hub', module='usbcore',
                               manufacturer='(Generic USB Hub)', bus='USB'))
            continue
        classes = [i[0] for i in ifaces]
        anydrv = [i for i in ifaces if i[1] or i[3] in disabled]      # a function switched off here keeps its place in the tree
        status = 'ok' if anydrv else _without_driver(_usb_modules(path))
        if not ifaces:                                      # without a configuration: refused by its port, or it cannot start
            status = 'nostart'
        if real in disabled or _read(os.path.join(path, 'authorized')) == '0':
            status = 'disabled'
        if not anydrv:
            devs.append(Device('Other devices' if status == 'nodriver' else 'Universal Serial Bus controllers',
                               product or 'Unknown Device', syspath=real, location=loc, status=status,
                               can_disable=real in disabled, **common))
            continue
        kinds = set(classes)
        if len(kinds) > 1:
            devs.append(Device('Universal Serial Bus controllers', 'USB Composite Device',
                               syspath=real, location=loc, driver='usb', module='usbcore',
                               manufacturer='(Standard USB Host Controller)', bus='USB'))
        done_cls = set()
        for icls, idrv, imod, ipath in ifaces:
            if not idrv and ipath not in disabled or icls in done_cls:
                continue
            done_cls.add(icls)
            if icls == '03':
                d = Device('Human Interface Devices', 'USB Human Interface Device',
                           syspath=ipath, location=loc, driver=idrv, module=imod,
                           manufacturer='(Standard system devices)', bus='USB')
            elif icls == '08':
                d = Device('Universal Serial Bus controllers', 'USB Mass Storage Device',
                           syspath=ipath, location=loc, driver=idrv, module=imod,
                           manufacturer='Compatible USB storage device', bus='USB')
            elif icls == '0e':
                d = Device('Imaging devices', product or 'USB Video Device', syspath=ipath,
                           location=loc, driver=idrv, module=imod, **common)
            elif icls == '01':
                d = Device('Sound, video and game controllers', product or 'USB Audio Device',
                           syspath=ipath, location=loc, driver=idrv, module=imod, **common)
            elif icls == 'e0':
                d = Device('Bluetooth Radios', product or 'USB Bluetooth Device',
                           syspath=ipath, location=loc, driver=idrv, module=imod, **common)
            elif icls in ('02', '0a'):
                if any(c == '0a' for c in classes) and icls == '02':
                    continue
                d = Device('Network adapters', product or 'USB Network Adapter', syspath=ipath,
                           location=loc, driver=idrv, module=imod, **common)
            elif icls == '0b':
                d = Device('Smart card readers', product or 'USB Smart Card Reader',
                           syspath=ipath, location=loc, driver=idrv, module=imod, **common)
            else:
                d = Device('Universal Serial Bus controllers', product or 'USB Device',
                           syspath=ipath, location=loc, driver=idrv, module=imod, **common)
            if status == 'disabled' or ipath in disabled:
                d.status = 'disabled'
            d.can_disable = True
            devs.append(d)

    # Input devices (keyboards / mice) ------------------------------------------------
    skip_words = ('button', 'video bus', 'jack', 'hdmi', 'headphone', 'mic', 'lid switch',
                  'pc speaker', 'speaker', 'accelerometer', 'consumer control',
                  'system control', 'wmi hotkeys', 'hid events', 'extra buttons', 'switch')
    for path in sorted(glob.glob(os.path.join(SYS, 'class/input/input*'))):
        real = os.path.realpath(path)
        udev = db.get(real[len(SYS):], {})
        kname = _read(os.path.join(path, 'name'))
        low = kname.lower()
        bus = udev.get('ID_BUS', '')
        phys = _read(os.path.join(path, 'phys'))
        parent = os.path.realpath(os.path.join(path, 'device'))
        pdrv, pmod = _drv(parent)
        if not pdrv:
            pdrv, pmod = _drv(os.path.dirname(parent))
        serio = 'serio' in real or phys.startswith('isa0060')
        if udev.get('ID_INPUT_KEYBOARD') == '1':
            if any(w in low for w in skip_words):
                continue
            name = 'Standard 101/102-Key or Microsoft Natural PS/2 Keyboard' if serio \
                else 'HID Keyboard Device'
            devs.append(Device('Keyboards', name, syspath=real,
                               manufacturer='(Standard keyboards)',
                               location='plugged into keyboard port' if serio else 'on ' + kname,
                               driver=pdrv or 'atkbd', module=pmod, extra={'kname': kname}))
        elif udev.get('ID_INPUT_TOUCHPAD') == '1':
            devs.append(Device('Mice and other pointing devices', kname or 'HID-compliant mouse',
                               syspath=real, manufacturer='(Standard mouse types)',
                               location='on ' + (bus.upper() or 'PS/2') + ' bus',
                               driver=pdrv, module=pmod, extra={'kname': kname}))
        elif udev.get('ID_INPUT_MOUSE') == '1' or udev.get('ID_INPUT_POINTINGSTICK') == '1':
            name = 'PS/2 Compatible Mouse' if serio else 'HID-compliant mouse'
            devs.append(Device('Mice and other pointing devices', name, syspath=real,
                               manufacturer='(Standard mouse types)',
                               location='plugged into PS/2 mouse port' if serio else 'on ' + kname,
                               driver=pdrv or 'psmouse', module=pmod, extra={'kname': kname}))
        elif udev.get('ID_INPUT_TABLET') == '1' or udev.get('ID_INPUT_TOUCHSCREEN') == '1':
            devs.append(Device('Human Interface Devices', kname or 'HID-compliant device',
                               syspath=real, manufacturer='(Standard system devices)',
                               location='on ' + (bus.upper() or 'HID') + ' bus',
                               driver=pdrv, module=pmod, extra={'kname': kname}))

    # Disks, CD-ROMs, floppies, volumes ------------------------------------------------
    for path in sorted(glob.glob(os.path.join(SYS, 'block/*'))):
        n = os.path.basename(path)
        if re.match(r'(loop|ram|zram|dm-|md|nbd|mtdblock)', n):
            continue
        real = os.path.realpath(path)
        dev = os.path.realpath(os.path.join(path, 'device'))
        if not os.path.exists(os.path.join(path, 'device')):
            continue
        udev = db.get(real[len(SYS):], {})
        model = (_read(os.path.join(path, 'device/model')) or
                 udev.get('ID_MODEL', '').replace('_', ' ')).strip()
        vendor = _read(os.path.join(path, 'device/vendor')).strip()
        usb = udev.get('ID_BUS') == 'usb'
        drv, mod = _drv(dev)
        if not drv:
            drv, mod = _drv(os.path.dirname(dev))
        addr = os.path.basename(dev)
        m = re.match(r'(\d+):(\d+):(\d+):(\d+)$', addr)
        loc = ('Bus Number %s, Target ID %s, LUN %s' % (m.group(2), m.group(3), m.group(4))
               if m else 'Bus Number 0, Target ID 0, LUN 0')
        size = int(_read(os.path.join(path, 'size'), '0') or 0) * 512
        if n.startswith('sr'):
            nm = ' '.join(x for x in (vendor, model) if x) or 'CD-ROM Drive'
            devs.append(Device('DVD/CD-ROM drives', nm + (' USB Device' if usb else ''),
                               syspath=real, manufacturer='(Standard CD-ROM drives)',
                               location=loc, driver=drv or 'sr', module='sr_mod', bus='SCSI'))
            continue
        if n.startswith('fd'):
            devs.append(Device('Floppy disk drives', 'Floppy disk drive', syspath=real,
                               manufacturer='(Standard floppy disk drives)', location='',
                               driver='floppy', module='floppy'))
            continue
        if size == 0 and _read(os.path.join(path, 'removable')) == '1':
            pass
        nm = model or ('%s Disk' % (vendor or 'Generic'))
        if usb:
            nm += ' USB Device'
        devs.append(Device('Disk drives', nm, syspath=real,
                           manufacturer='(Standard disk drives)', location=loc,
                           driver=drv or 'sd', module=mod, bus='USB' if usb else '',
                           extra={'size': size, 'block': n,
                                  'serial': udev.get('ID_SERIAL_SHORT', '')}))
        for part in sorted(glob.glob(os.path.join(path, n + '*'))):
            if os.path.exists(os.path.join(part, 'partition')):
                devs.append(Device('Storage volumes', 'Generic volume',
                                   syspath=os.path.realpath(part),
                                   manufacturer='(Standard volumes)', hidden=True,
                                   location='', driver='', extra={'block': os.path.basename(part)}))

    # Sound cards that are not PCI/USB functions (ASoC platform cards, e.g. Pixelbook AVS) --
    pci_paths = {d.syspath for d in devs if d.bus in ('PCI', 'USB') and d.syspath}
    for card in sorted(glob.glob(os.path.join(SYS, 'class/sound/card*'))):
        dev = os.path.realpath(os.path.join(card, 'device'))
        if any(dev == p or dev.startswith(p + '/') and p.count('/') > dev.count('/') - 2
               for p in pci_paths) or dev in pci_paths:
            continue
        if '/usb' in dev or re.search(r'/0000:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$', dev):
            continue
        nm = _read(os.path.join(card, 'id')) or os.path.basename(card)
        long = _read(os.path.join(card, 'device/../name')) or nm
        drv, mod = _drv(dev)
        devs.append(Device('Sound, video and game controllers', nm, syspath=dev,
                           manufacturer='(Generic audio)', location='on platform bus',
                           driver=drv, module=mod, extra={'card': long}))

    # Monitors ----------------------------------------------------------------------------
    for con in sorted(glob.glob(os.path.join(SYS, 'class/drm/card*-*'))):
        if _read(os.path.join(con, 'status')) != 'connected':
            continue
        edid_name = ''
        try:
            edid = open(os.path.join(con, 'edid'), 'rb').read()
            for i in range(54, 126, 18):
                blk = edid[i:i + 18]
                if len(blk) == 18 and blk[:3] == b'\0\0\0' and blk[3] == 0xfc:
                    edid_name = blk[5:].split(b'\n')[0].decode('ascii', 'replace').strip()
            if not edid_name and len(edid) >= 10:
                v = (edid[8] << 8) | edid[9]
                edid_name = '%c%c%c %04X' % (((v >> 10) & 31) + 64, ((v >> 5) & 31) + 64,
                                             (v & 31) + 64, edid[10] | (edid[11] << 8))
        except (OSError, IndexError):
            pass
        conn = os.path.basename(con).split('-', 1)[1]
        devs.append(Device('Monitors', 'Plug and Play Monitor', syspath=os.path.realpath(con),
                           manufacturer='(Standard monitor types)',
                           location='on %s%s' % (conn, ' (%s)' % edid_name if edid_name else ''),
                           driver='monitor', module='', extra={'edid': edid_name,
                                                               'connector': conn}))

    # Ports (COM & LPT) -------------------------------------------------------------------
    for tty in sorted(glob.glob(os.path.join(SYS, 'class/tty/ttyS*')),
                      key=lambda p: int(re.sub(r'\D', '', os.path.basename(p)) or 0)):
        if _read(os.path.join(tty, 'type'), '0') in ('0', ''):
            continue
        idx = int(re.sub(r'\D', '', os.path.basename(tty)) or 0)
        res = []
        port = _read(os.path.join(tty, 'port'))
        irq = _read(os.path.join(tty, 'irq'))
        if port and port not in ('0x0', '0'):
            p = int(port, 16)
            res.append(('I/O Range', '%04X-%04X' % (p, p + 7)))
        if irq and irq != '0':
            res.append(('IRQ', irq))
        devs.append(Device('Ports (COM & LPT)', 'Communications Port (COM%d)' % (idx + 1),
                           syspath=os.path.realpath(tty), manufacturer='(Standard port types)',
                           location='', driver='serial8250', module='', resources=res))
    for i, lp in enumerate(sorted(glob.glob(os.path.join(SYS, 'class/printer/lp*')))):
        devs.append(Device('Ports (COM & LPT)', 'Printer Port (LPT%d)' % (i + 1),
                           syspath=os.path.realpath(lp), manufacturer='(Standard port types)',
                           driver='parport_pc', module='parport_pc'))

    # ACPI system devices and batteries -------------------------------------------------
    seen_names = {}
    for path in sorted(glob.glob(os.path.join(SYS, 'bus/acpi/devices/*'))):
        hid = os.path.basename(path).split(':')[0]
        st = _read(os.path.join(path, 'status'))
        if st and st.isdigit() and not int(st) & 1:
            continue
        real = os.path.realpath(path)
        if hid in ACPI_BATTERY:
            devs.append(Device('Batteries', ACPI_BATTERY[hid], syspath=real,
                               manufacturer='Microsoft', location='',
                               driver='battery' if hid == 'PNP0C0A' else 'ac', module='',
                               extra={'acpi': _read(os.path.join(path, 'path'))}))
            continue
        if hid not in ACPI_NAMES:
            continue
        name = ACPI_NAMES[hid]
        seen_names[name] = seen_names.get(name, 0) + 1
        phys = os.path.join(path, 'physical_node')
        drv, mod = _drv(os.path.realpath(phys)) if os.path.exists(phys) else ('', '')
        res = []
        for irq, acts in irqmap.items():
            if any(a in ACPI_IRQ_NAMES.get(hid, ()) for a in acts):
                res.append(('IRQ', str(irq)))
        devs.append(Device('System devices', name, syspath=real,
                           manufacturer='(Standard system devices)',
                           location=_read(os.path.join(path, 'path')),
                           driver=drv or 'acpi', module=mod, resources=res,
                           extra={'hid': hid}))
    # i8042 controller resources for the PS/2 keyboard and mouse
    for d in devs:
        if d.cls == 'Keyboards' and 'PS/2' in d.name or d.name == 'PS/2 Compatible Mouse':
            want = 'i8042'
            for irq, acts in irqmap.items():
                if want in acts and ((irq == 1) == (d.cls == 'Keyboards')):
                    d.resources.append(('IRQ', str(irq)))

    _health(devs)

    # Non-Plug and Play drivers (hidden): loaded modules not bound to any listed device -----
    used = {d.module for d in devs if d.module} | {d.driver for d in devs if d.driver}
    for line in _read('/proc/modules').splitlines():
        mod = line.split()[0]
        if mod in used or mod.replace('_', '-') in used:
            continue
        devs.append(Device('Non-Plug and Play Drivers', mod, manufacturer='', hidden=True,
                           driver=mod, module=mod, location=''))
    rules = driver_rules()                                  # and those of them that are stopped now
    if rules:
        loaded = rules.loaded_drivers()
        off = rules.disabled_drivers()
        for mod in sorted(set(rules.lines(rules.STOPPED)) | set(off) | rules.system_drivers()):
            if mod not in loaded and rules.DRIVER_KINDS.match(rules.driver_place(mod)):
                devs.append(Device('Non-Plug and Play Drivers', mod, hidden=True, driver=mod, module=mod,
                                   status='unwanted' if mod in off else 'stopped'))
    return devs


def driver_rules():
    """The helper's own rules about drivers (which may be stopped, which are stopped), read from the helper: one place for both"""
    global _rules
    if _rules is None:
        import importlib.machinery
        import importlib.util
        try:
            load = importlib.machinery.SourceFileLoader('paneless_admintools_helper', '/usr/local/libexec/paneless-admintools-helper')
            _rules = importlib.util.module_from_spec(importlib.util.spec_from_loader(load.name, load))
            keep, sys.dont_write_bytecode = sys.dont_write_bytecode, True
            load.exec_module(_rules)
            sys.dont_write_bytecode = keep
        except (OSError, ImportError, SyntaxError, AttributeError):
            _rules = False
    return _rules


_rules = None


_modinfo_cache = {}


def modinfo(mod):
    """Driver tab facts for a kernel module: provider, date, version, signer, files."""
    if not mod:
        mod = ''
    if mod in _modinfo_cache:
        return _modinfo_cache[mod]
    rel = os.uname().release
    info = {'files': [], 'author': '', 'version': '', 'signer': '', 'license': '',
            'description': ''}
    out = _run(['modinfo', mod]) if mod else ''
    for line in out.splitlines():
        k, _, v = line.partition(':')
        k, v = k.strip(), v.strip()
        if k == 'filename':
            info['files'].append(v)
        elif k in ('author', 'version', 'signer', 'license', 'description', 'srcversion'):
            if k == 'author' and info['author']:
                continue
            info[k] = v
        elif k == 'firmware':
            info.setdefault('firmware', []).append('/lib/firmware/' + v)
    fn = info['files'][0] if info['files'] else ''
    builtin = not fn or fn == '(builtin)'
    ref = fn if not builtin else '/lib/modules/%s/modules.builtin' % rel
    if not os.path.exists(ref):
        ref = '/boot/vmlinuz-%s' % rel
    try:
        t = time.localtime(os.stat(ref).st_mtime)
        info['date'] = region.short_date(t)
    except OSError:
        info['date'] = 'Not available'
    if builtin:
        info['files'] = ['/boot/vmlinuz-%s' % rel]
    info['provider'] = 'Not available' if not info['author'] or builtin else \
        re.sub(r'\s*<[^>]*>', '', info['author']).split(',')[0]
    if 'srcversion' in info and not info['version']:
        info['version'] = rel
    if not info['version']:
        info['version'] = rel
    info['signer'] = info['signer'] or ('Not applicable (built in)' if builtin
                                        else 'Not digitally signed')
    _modinfo_cache[mod] = info
    return info
