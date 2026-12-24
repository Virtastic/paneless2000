"""System Information snap-in (msinfo32 / winmsd) from /sys/class/dmi, /proc and udev."""
import glob
import datetime
import os
import platform
import re
import sys
import zoneinfo

import gi

gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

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
    import procnames
    tick = os.sysconf('SC_CLK_TCK')
    boot = next((int(l.split()[1]) for l in _read('/proc/stat').splitlines() if l.startswith('btime')), 0)
    own = set(procnames.SYSTEM.values()) | set(procnames._programs().values()) | set(procnames.FOLDERS) | {'svchost.exe', 'smss.exe', 'mmc.exe', 'userinit.exe', 'rundll32.exe'}
    rows = []
    for d in glob.glob('/proc/[0-9]*'):
        pid = int(d.rsplit('/', 1)[1])
        st = _read(d + '/stat').rpartition(')')[2].split()
        if len(st) < 20 or st[1] == '2' or pid == 2:            # gone, or a thread of the kernel: "System" in Windows
            continue
        name = procnames.image(pid, _read(d + '/comm'))
        try:
            began = datetime.datetime.fromtimestamp(boot + int(st[19]) / tick)
            began = '%d/%d/%d %s' % (began.month, began.day, began.year, began.strftime('%I:%M %p').lstrip('0'))
        except (ValueError, OverflowError):
            began = ''
        rows.append((name, procnames.FOLDERS.get(name, 'C:\\WINNT\\System32\\') + name if name in own else 'Not Available', str(pid),
                     str(max(1, min(31, 8 - int(st[16]) // 3))), began))
    return sorted(rows, key=lambda r: (r[0].lower(), int(r[2])))


# programs that start with the desktop and say nothing to a user of Windows 2000 by their own name
CALLED = {'at-spi-dbus-bus': 'Accessibility', 'ayatana-indicator-application': 'Notification Area Programs', 'blueman': 'Bluetooth Status', 'im-launch': 'Input Methods',
          'nm-applet': 'Network Status', 'picom': 'Window Shadows and Transparency', 'print-applet': 'Print Queue Status', 'snap-userd-autostart': 'Installed Programs',
          'spice-vdagent': 'Virtual Machine Support', 'xfce4-power-manager': 'Power Meter', 'xfce4-screensaver': 'Screen Saver', 'xfsettingsd': 'Desktop Settings',
          'xiccd': 'Color Management', 'xdg-user-dirs': 'My Documents Folders', 'user-dirs-update-gtk': 'My Documents Folder Names'}


def startup():
    import procnames
    rows, seen = [], set()
    user = GLib.get_user_name()
    desktops = (os.environ.get('XDG_CURRENT_DESKTOP') or 'XFCE').split(':')
    for d, who, loc in ((os.path.expanduser('~/.config/autostart'), user, 'Startup'), ('/etc/xdg/autostart', 'All Users', 'Common Startup')):
        for f in sorted(glob.glob(d + '/*.desktop')):
            base = os.path.basename(f)
            if base in seen:                                    # the user's own copy counts
                continue
            seen.add(base)
            k = GLib.KeyFile()
            try:
                k.load_from_file(f, GLib.KeyFileFlags.NONE)
                here = k.get_keys('Desktop Entry')[0]
                get = lambda n: k.get_string('Desktop Entry', n) if n in here else ''       # noqa: E731
                only, never = (set(get(n).split(';')) - {''} for n in ('OnlyShowIn', 'NotShowIn'))
                if get('Hidden') == 'true' or get('X-GNOME-Autostart-enabled') == 'false' or only and not only & set(desktops) or never & set(desktops):
                    continue
                rows.append((CALLED.get(base[:-8]) or get('Name') or base[:-8], procnames.program(get('Exec'), service=False), who, loc))
            except GLib.Error:
                continue
    return rows


def environment():
    """What System Properties > Advanced > Environment Variables shows, and the names every program of Windows 2000 finds"""
    home = 'C:\\Documents and Settings\\' + GLib.get_user_name()
    rows = [(k, v, '<SYSTEM>') for k, v in (('ComSpec', 'C:\\WINNT\\system32\\cmd.exe'), ('NUMBER_OF_PROCESSORS', str(os.cpu_count() or 1)), ('OS', 'Windows_NT'),
                                            ('PROCESSOR_ARCHITECTURE', 'x86'), ('windir', 'C:\\WINNT'))]
    rows += [(k, home + '\\Local Settings\\Temp', GLib.get_user_name()) for k in ('TEMP', 'TMP')]
    for f, who in (('/etc/environment', '<SYSTEM>'), (os.path.expanduser('~/.config/environment.d/50-ment2k-user.conf'), GLib.get_user_name())):
        for line in _read(f).splitlines():
            m = re.match(r'\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)', line)
            if m and 'MENT2K' not in m.group(1).upper():
                rows.append((m.group(1), m.group(2).strip().strip('"\''), who))
    return sorted(rows, key=lambda r: r[0].lower())


def services():
    import procnames
    import systemd
    return [(s.display, s.name, 'Running' if s.active == 'active' else 'Stopped',
             s.startup, procnames.program(s.exec or s.path)) for s in systemd.list_services()]


def netconn():
    """The network drives, as Map Network Drive keeps them"""
    sys.path.append('/usr/lib/ment2k-explorer')
    import netdrives
    there = {netdrives.norm(m.get_root().get_uri()) for m in Gio.VolumeMonitor.get().get_mounts()}
    return [(d['letter'] + ':', netdrives.unc(d['uri']), 'Disk', 'OK' if netdrives.norm(d['uri']) in there or any(
        netdrives.norm(d['uri']).startswith(t + '/') for t in there) else 'Unavailable', d['user']) for d in netdrives.load()['drives']]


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


def report(node):
    """The text of "Save As Text File": this item and everything below it"""
    out = []

    def add(n):
        out.append('\n[%s]\n' % n.title)
        if getattr(n, 'source', None):
            try:
                rows = n.source()
            except Exception as e:                      # one page that cannot be read must not lose the others
                rows = [('Error', str(e))]
            if rows and isinstance(rows[0], list):
                rows = [r for rec in rows for r in rec + [('', '')]]
            out.append('\t'.join(c[0] for c in n.columns))
            out.extend('\t'.join(str(x) for x in r) for r in rows)
        for c in n.children():
            add(c)
    add(node)
    now = datetime.datetime.now()
    return 'System Information report written at: %s\n%s\n' % (now.strftime('%m/%d/%Y %I:%M:%S %p'), '\n'.join(out))


class Info:
    """Action > All Tasks > Save As Text File, on every page"""
    def actions(self):
        return super().actions() + [('All Tas_ks', [('Save As _Text File...', self.save_text, True)], True)]

    def save_text(self):
        d = Gtk.FileChooserDialog(title='Save As', transient_for=self.win, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('_Save', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
        d.set_do_overwrite_confirmation(True)
        f = Gtk.FileFilter()
        f.set_name('Text File (*.txt)')
        f.add_pattern('*.txt')
        d.add_filter(f)
        d.set_current_name('System Info.txt')
        ok, fn = d.run() == Gtk.ResponseType.OK, d.get_filename()
        d.destroy()
        if not ok or not fn:
            return

        def write():
            text = report(self.node)
            with open(fn, 'w', encoding='utf-8', newline='\r\n') as out:
                out.write(text)

        def done(res):
            if isinstance(res, Exception):
                w2kui.msgbox(self.win, getattr(res, 'strerror', None) or str(res), 'System Information', 'error')
        w2kui.bg(write, done)


class FolderView(Info, mmc.ChildrenView):
    pass


# ---------------------------------------------------------------- views
class DataView(Info, mmc.ListView):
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
                         view=DataView if source else FolderView, help_text=HELP)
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
          InfoNode('Environment Variables', environment,
                   (('Variable', 160), ('Value', 280), ('User Name', 100))),
          InfoNode('Network Connections', netconn, (('Local Name', 80), ('Remote Name', 200), ('Type', 60),
                                                    ('Status', 80), ('User Name', 100))),
          InfoNode('Running Tasks', tasks, (('Name', 120), ('Path', 240), ('Process ID', 70), ('Priority', 60),
                                            ('Start Time', 130))),
          InfoNode('Loaded Modules', modules, (('Name', 140), ('Size', 80), ('State', 70),
                                               ('Used By', 200))),
          InfoNode('Services', services, (('Display Name', 160), ('Name', 120),
                                          ('State', 60), ('Start Mode', 70), ('Path', 200))),
          InfoNode('Startup Programs', startup, (('Program', 160), ('Command', 240),
                                                 ('User Name', 80), ('Location', 100)))]
    return [InfoNode('System Summary', summary),
            InfoNode('Hardware Resources', None, children=hw),
            InfoNode('Components', None, children=comp),
            InfoNode('Software Environment', None, children=sw)]


# Tools > Windows, as Microsoft lists it for Windows 2000 (Resource Kit, "System Information"); Update Wizard Uninstall and
# Windows Report Tool have nothing behind them here
TOOLS = (('_Disk Cleanup', 'cleanmgr'), ('Dr. _Watson', 'drwtsn32'), ('Direct_X Diagnostic Tool', 'dxdiag'), ('_Hardware Wizard', 'hdwwiz'),
         ('_Network Connections', 'ncpa.cpl'), ('_Backup', 'ntbackup'), ('_File Signature Verification Utility', 'sigverif'),
         ('_Update Wizard Uninstall', None), ('Windows _Report Tool', None))


def launch(name):
    """Start a program by its name in the list Start > Run uses"""
    cmd = next((l.split('\t')[1].strip() for l in _read('/usr/share/ment2k/startmenu/programs.txt').splitlines()
                if l.split('\t')[0] == name and '\t' in l), '')
    ctx = Gdk.Display.get_default().get_app_launch_context()
    ctx.set_timestamp(Gtk.get_current_event_time())
    try:
        Gio.AppInfo.create_from_commandline(cmd, name, Gio.AppInfoCreateFlags.SUPPORTS_STARTUP_NOTIFICATION).launch([], ctx)
    except GLib.Error:
        w2kui.msgbox(None, "Cannot find the file '%s' (or one of its components). Make sure the path and filename are correct and that all "
                     'required libraries are available.' % name, 'System Information', 'error')


def tools():
    return [('_Windows', [(t, (lambda n=n: launch(n)) if n else None, bool(n)) for t, n in TOOLS], True)]


def make_node(standalone=False):
    n = mmc.Node('System Information', 'sysinfo', children=make_tree(),
                 view=lambda win, node: FolderView(win, node, [('Category', 220)]), help_text=HELP)
    n.tools = tools
    return n


def main():
    root = make_node(True)
    win = mmc.MMCWindow('System Information', 'msinfo32', [root], show_tree=True,
                        size=(640, 451), select=root.children()[0], help_text=HELP)
    mmc.run_console(win)
