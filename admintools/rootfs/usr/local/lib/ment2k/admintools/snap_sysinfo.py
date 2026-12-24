"""System Information snap-in (msinfo32 / winmsd) from /sys/class/dmi, /proc and udev."""
import glob
import datetime
import os
import platform
import re
import zoneinfo

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk  # noqa: E402

import mmc  # noqa: E402
import w2kui  # noqa: E402

HELP = ('System Information\n\nCollects and displays configuration information about this '
        'computer: the BIOS and hardware, the devices and the software environment.')
DMI = '/sys/class/dmi/id/'


def _read(p, d=''):
    try:
        with open(p, errors='replace') as f:
            return f.read().strip()
    except OSError:
        return d


ZONES = os.environ.get('MENT2K_TIMEZONES', '/usr/share/ment2k/cpl2/timezones.tsv')        # the list of Date/Time Properties


def _offsets(zone):
    try:
        z = zoneinfo.ZoneInfo(zone)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
        return ()
    y = datetime.date.today().year
    return tuple(datetime.datetime(y, m, 1, tzinfo=z).utcoffset() for m in range(1, 13))


def time_zone():
    """Windows 2000's name of the zone that is set: the same city, else one with the same clock all year"""
    here = os.path.realpath('/etc/localtime').partition('/zoneinfo/')[2] or 'Etc/UTC'
    rows = [l.split('\t') for l in _read(ZONES).splitlines() if l.strip() and not l.startswith('#')]
    rows = [c for c in rows if len(c) > 5]
    mine = _offsets(here)
    hit = [c for c in rows if c[5] == here] or [c for c in rows if mine and _offsets(c[5]) == mine]
    if not hit:
        return datetime.datetime.now().astimezone().strftime('GMT%z')
    summer = datetime.datetime.now(zoneinfo.ZoneInfo(hit[0][5])).dst()
    return hit[0][1].replace('Standard', 'Daylight') if summer else hit[0][1]


def locale_name():
    """en_US -> United States: the country of the language that is set, from glibc's own table"""
    lang = re.split('[.@]', os.environ.get('LANG') or 'en_US')[0]
    lang = 'en_US' if lang in ('C', 'POSIX') else lang
    m = re.search(r'^territory\s+"([^"]+)"', _read('/usr/share/i18n/locales/' + lang), re.M)
    name = m.group(1) if m else 'United States' if lang == 'en_US' else lang
    return 'United States' if name in ('USA', 'United States of America') else name


def _kb(n):
    return '%s KB' % w2kui.fmt_int(int(n))


def _meminfo():
    out = {}
    for line in _read('/proc/meminfo').splitlines():
        k, _, v = line.partition(':')
        try:
            out[k] = int(v.split()[0])
        except (ValueError, IndexError):
            pass
    return out


def _os_release():
    out = {}
    for line in _read('/etc/os-release').splitlines():
        k, _, v = line.partition('=')
        out[k] = v.strip().strip('"')
    return out


def summary():
    cpu = {}
    for line in _read('/proc/cpuinfo').splitlines():
        k, _, v = line.partition(':')
        k = k.strip()
        if k and k not in cpu:
            cpu[k] = v.strip()
        if not line.strip() and cpu:
            break
    ncpu = os.cpu_count() or 1
    mhz = int(float(cpu.get('cpu MHz', '0') or 0))
    m = _meminfo()
    swaps = [l.split()[0] for l in _read('/proc/swaps').splitlines()[1:] if l.split()]
    proc = 'x86 Family %s Model %s Stepping %s %s ~%d Mhz' % (
        cpu.get('cpu family', '?'), cpu.get('model', '?'), cpu.get('stepping', '?'),
        cpu.get('vendor_id', ''), mhz)
    rows = [
        ('OS Name', 'Microsoft Windows 2000 Professional'),
        ('Version', '5.0.2195 Service Pack 4 Build 2195'),
        ('OS Manufacturer', 'Microsoft Corporation'),
        ('System Name', w2kui.computer_name()),
        ('System Manufacturer', _read(DMI + 'sys_vendor')),
        ('System Model', _read(DMI + 'product_name')),
        ('System Type', 'X86-based PC' if platform.machine() in ('x86_64', 'i686') else
         platform.machine()),
    ]
    rows += [('Processor', proc)] * 1
    if ncpu > 1:
        rows.append(('Logical Processors', str(ncpu)))
    rows += [
        ('BIOS Version', ' '.join(x for x in (_read(DMI + 'bios_vendor'),
                                              _read(DMI + 'bios_version'),
                                              _read(DMI + 'bios_date')) if x)),
        ('Windows Directory', 'C:\\WINNT'),
        ('Locale', locale_name()),
        ('Time Zone', time_zone()),
        ('Total Physical Memory', _kb(m.get('MemTotal', 0))),
        ('Available Physical Memory', _kb(m.get('MemAvailable', 0))),
        ('Total Virtual Memory', _kb(m.get('MemTotal', 0) + m.get('SwapTotal', 0))),
        ('Available Virtual Memory', _kb(m.get('MemAvailable', 0) + m.get('SwapFree', 0))),
        ('Page File Space', _kb(m.get('SwapTotal', 0))),
        ('Page File', 'C:\\pagefile.sys' if swaps else ''),
    ]
    return rows


def irqs():
    rows = []
    for line in _read('/proc/interrupts').splitlines()[1:]:
        parts = line.split()
        if not parts or not parts[0].rstrip(':').isdigit():
            continue
        n = parts[0].rstrip(':')
        rest = [p for p in parts[1:] if not p.isdigit()]
        dev = ' '.join(rest[2:]) if len(rest) > 2 else ' '.join(rest)
        for d in (dev.split(', ') if dev else ['']):
            rows.append(('IRQ %s' % n, d, 'OK'))
    return rows


def _ranges(kind):
    """I/O ports or memory of every device. /proc/ioports and /proc/iomem show only zeros to a normal user; sysfs has the numbers."""
    import devices
    rows = set()
    for d in devices.scan():
        rows |= {(s, d.name) for t, s in d.resources if t == kind + ' Range'}
    if kind == 'I/O':                            # the old ports: keyboard, clock, timer...
        import glob
        for f in glob.glob('/sys/bus/pnp/devices/*/resources'):
            name = _read(os.path.join(os.path.dirname(f), 'firmware_node/path')).rpartition('.')[2]
            ident = _read(os.path.join(os.path.dirname(f), 'id')).split()
            for line in _read(f).splitlines():
                if line.startswith('io 0x'):
                    a, _, b = line[3:].partition('-')
                    rows.add(('%04X-%04X' % (int(a, 16), int(b, 16)), PNP.get(ident[0].upper() if ident else '', name.rstrip('_') or 'System board')))
    return [('0x%s-0x%s' % tuple(r.split('-')), n, 'OK') for r, n in sorted(rows, key=lambda x: (int(x[0].split('-')[0], 16), x))]


PNP = {'PNP0303': 'Standard 101/102-Key or Microsoft Natural PS/2 Keyboard', 'PNP0B00': 'System CMOS/real time clock',
       'PNP0501': 'Communications Port', 'PNP0400': 'Printer Port', 'PNP0C02': 'Motherboard resources', 'PNP0C01': 'System board',
       'PNP0F13': 'PS/2 Compatible Mouse', 'PNP0C04': 'Numeric data processor', 'PNP0100': 'System timer', 'PNP0800': 'System speaker'}


def dma():
    return [('Channel %s' % l.split(':')[0].strip(), l.split(':', 1)[1].strip(), 'OK')
            for l in _read('/proc/dma').splitlines() if ':' in l]


def conflicts():
    rows = []
    for line in _read('/proc/interrupts').splitlines()[1:]:
        parts = line.split()
        if parts and parts[0].rstrip(':').isdigit():
            rest = [p for p in parts[1:] if not p.isdigit()]
            devs = ' '.join(rest[2:]).split(', ')
            if len(devs) > 1:
                rows += [('IRQ %s' % parts[0].rstrip(':'), d) for d in devs]
    return rows


def modules():
    rows = []
    for line in _read('/proc/modules').splitlines():
        p = line.split()
        if len(p) >= 3:
            rows.append((p[0], _kb(int(p[1]) // 1024), p[4] if len(p) > 4 else '',
                         p[3].strip(',-') or ''))
    return sorted(rows)


def tasks():
    rows = []
    for d in glob.glob('/proc/[0-9]*'):
        pid = d.rsplit('/', 1)[1]
        comm = _read(d + '/comm')
        try:
            exe = os.readlink(d + '/exe')
        except OSError:
            exe = 'Not Available'
        if comm:
            rows.append((comm, exe, pid))
    return sorted(rows, key=lambda r: r[0].lower())


def startup():
    rows = []
    for d, loc in ((os.path.expanduser('~/.config/autostart'), 'Startup (user)'),
                   ('/etc/xdg/autostart', 'Common Startup')):
        for f in sorted(glob.glob(d + '/*.desktop')):
            name = cmd = ''
            for line in _read(f).splitlines():
                if line.startswith('Name=') and not name:
                    name = line[5:]
                elif line.startswith('Exec=') and not cmd:
                    cmd = line[5:]
            rows.append((name or os.path.basename(f), cmd, loc))
    return rows


def services():
    import procnames
    import systemd
    return [(s.display, s.name, 'Running' if s.active == 'active' else 'Stopped',
             s.startup, procnames.program(s.exec or s.path)) for s in systemd.list_services()]


def netconn():
    rows = []
    for line in _read('/proc/net/route').splitlines()[1:]:
        p = line.split()
        if p:
            rows.append((p[0], 'default' if p[1] == '00000000' else p[1], 'OK'))
    return rows


def devs(classes=None, problem=False):
    import devices

    def f():
        out = []
        for d in devices.scan():
            if problem and d.status == 'ok':
                continue
            if classes and d.cls not in classes:
                continue
            rows = [('Name', d.name), ('Manufacturer', d.manufacturer or ''),
                    ('Status', 'OK' if d.status == 'ok' else 'Error'),
                    ('Driver', d.driver or d.module or 'Not Available'),
                    ('Location', d.location or '')]
            rows += [(t, s) for t, s in d.resources]
            out.append(rows)
        return out
    return f


# ---------------------------------------------------------------- views
class DataView(mmc.ListView):
    """A msinfo32 data page: columns and rows filled in the background."""
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, node.columns, sortable=False)
        self.tv.set_headers_clickable(False)
        self.refresh()

    def refresh(self):
        self.set_rows([(None, ['Refreshing...'] + [''] * (len(self.columns) - 1), None)])
        w2kui.bg(self.node.source, self._done)

    def _done(self, rows):
        if isinstance(rows, Exception):
            rows = [('Error', str(rows))]
        out = []
        if rows and isinstance(rows[0], list):        # device records: blank line between
            for rec in rows:
                for r in rec:
                    out.append((None, list(r), None))
                out.append((None, [''] * len(self.columns), None))
        else:
            out = [(None, list(r), None) for r in rows]
        self.set_rows(out)


class InfoNode(mmc.Node):
    def __init__(self, title, source, columns=(('Item', 200), ('Value', 300)), children=None):
        super().__init__(title, 'folder', children=children,
                         view=DataView if source else None, help_text=HELP)
        self.source = source
        self.columns = list(columns)


def RES(*a):
    return (('Resource', 160), ('Device', 260), ('Status', 60)) if not a else a


def make_tree():
    hw = [InfoNode('Conflicts/Sharing', conflicts, (('Resource', 120), ('Device', 340))),
          InfoNode('DMA', dma, RES()), InfoNode('Forced Hardware', lambda: [],
                                                (('Device', 260), ('PNP Device ID', 200))),
          InfoNode('I/O', lambda: _ranges('I/O'), RES()),
          InfoNode('IRQs', irqs, RES()),
          InfoNode('Memory', lambda: _ranges('Memory'), RES())]
    comp = [InfoNode('Multimedia', None, children=[
                InfoNode('Sound Device', devs({'Sound, video and game controllers'}))]),
            InfoNode('Display', devs({'Display adapters', 'Monitors'})),
            InfoNode('Infrared', devs({'Infrared devices'})),
            InfoNode('Input', None, children=[
                InfoNode('Keyboard', devs({'Keyboards'})),
                InfoNode('Pointing Device', devs({'Mice and other pointing devices'}))]),
            InfoNode('Modem', devs({'Modems'})),
            InfoNode('Network', None, children=[
                InfoNode('Adapter', devs({'Network adapters'}))]),
            InfoNode('Ports', None, children=[
                InfoNode('Serial', devs({'Ports (COM & LPT)'}))]),
            InfoNode('Storage', None, children=[
                InfoNode('Drives', devs({'DVD/CD-ROM drives'})),
                InfoNode('Disks', devs({'Disk drives'})),
                InfoNode('SCSI', devs({'SCSI and RAID controllers'})),
                InfoNode('IDE', devs({'IDE ATA/ATAPI controllers'}))]),
            InfoNode('Printing', lambda: []),
            InfoNode('Problem Devices', devs(problem=True)),
            InfoNode('USB', devs({'Universal Serial Bus controllers'}))]
    sw = [InfoNode('Drivers', modules, (('Name', 140), ('Size', 80), ('State', 70),
                                        ('Used By', 200))),
          InfoNode('Environment Variables', lambda: sorted(os.environ.items()),
                   (('Variable', 180), ('Value', 320))),
          InfoNode('Network Connections', netconn, (('Interface', 120), ('Destination', 140),
                                                    ('Status', 60))),
          InfoNode('Running Tasks', tasks, (('Name', 140), ('Path', 260), ('Process ID', 70))),
          InfoNode('Loaded Modules', modules, (('Name', 140), ('Size', 80), ('State', 70),
                                               ('Used By', 200))),
          InfoNode('Services', services, (('Display Name', 160), ('Name', 120),
                                          ('State', 60), ('Start Mode', 70), ('Path', 200))),
          InfoNode('Startup Programs', startup, (('Program', 160), ('Command', 240),
                                                 ('Location', 100)))]
    return [InfoNode('System Summary', summary),
            InfoNode('Hardware Resources', None, children=hw),
            InfoNode('Components', None, children=comp),
            InfoNode('Software Environment', None, children=sw)]


def make_node(standalone=False):
    return mmc.Node('System Information', 'sysinfo', children=make_tree(),
                    view=lambda win, node: mmc.ChildrenView(win, node, [('Category', 220)]),
                    help_text=HELP)


def main():
    root = make_node(True)
    win = mmc.MMCWindow('System Information', 'msinfo32', [root], show_tree=True,
                        size=(640, 451), select=root.children()[0], help_text=HELP)
    mmc.run_console(win)
