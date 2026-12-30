"""System Information snap-in (msinfo32 / winmsd) from /sys/class/dmi, /proc and udev."""
import glob
import datetime
import os
import platform
import re
import sys
import xml.etree.ElementTree as ET
import zoneinfo

import gi

gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

import paneless_pagefile as pagefile  # noqa: E402
import paneless_release  # noqa: E402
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


ZONES = os.environ.get('PANELESS_TIMEZONES', '/usr/share/paneless/cpl2/timezones.tsv')        # the list of Date/Time Properties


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
    proc = 'x86 Family %s Model %s Stepping %s %s ~%d Mhz' % (
        cpu.get('cpu family', '?'), cpu.get('model', '?'), cpu.get('stepping', '?'),
        cpu.get('vendor_id', ''), mhz)
    rows = [
        ('OS Name', 'Microsoft Windows 2000 Professional'),
        ('Version', '5.0.2195 %s Build 2195' % paneless_release.service_pack()),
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
        ('Page File Space', _kb(pagefile.total())),
        ('Page File', 'C:\\pagefile.sys' if pagefile.files() else ''),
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


def loaded():
    """The program libraries that running programs have in memory: those this user may look at, as Windows lists them. Not the drivers"""
    import subprocess
    files = set()
    for m in glob.glob('/proc/[0-9]*/maps'):
        for line in _read(m).splitlines():
            w = line.split(None, 5)
            if len(w) == 6 and 'x' in w[1] and w[5].startswith('/') and re.search(r'\.so(\.|$)', w[5]) and not w[5].endswith(' (deleted)') and 'paneless' not in w[5]:
                files.add(w[5])
    files = sorted(files)
    owner, version = {}, {}
    try:                                              # /usr/lib/... may be registered as /lib/...
        ask = files + [f[4:] for f in files if f.startswith('/usr/lib')]
        env = dict(os.environ, LC_ALL='C')
        for line in subprocess.run(['dpkg-query', '-S', '--'] + ask, capture_output=True, text=True, env=env, timeout=20).stdout.splitlines():
            pack, _s, f = line.partition(': ')
            owner[f] = pack.split(',')[0]
        out = subprocess.run(['dpkg-query', '-W', '-f', '${binary:Package}\t${Package}\t${Version}\n'], capture_output=True, text=True, env=env, timeout=20).stdout
        for line in out.splitlines():
            a, b, v = line.split('\t')
            version[a] = version[b] = re.sub(r'^\d+:|(-[^-]*)?$', '', v)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        sys.path.append('/usr/lib/paneless-explorer')
        from shellns import to_win
    except Exception:
        def to_win(f):
            return f
    rows = []
    for f in files:
        try:
            st = os.stat(f)
        except OSError:
            continue
        rows.append((os.path.basename(f), version.get(owner.get(f) or owner.get(f[4:]), 'Not Available'), _kb(st.st_size // 1024),
                     w2kui.region.stamp(datetime.datetime.fromtimestamp(st.st_mtime)), to_win(f) or f))
    return sorted(rows, key=lambda r: r[0].lower())


def printing():
    sys.path.append('/usr/lib/paneless/cpl2')
    import cupsinfo
    import printadmin
    me = w2kui.computer_name().split('.')[0].upper()
    rows = []
    for p in cupsinfo.printers():
        host = re.match(r'[a-z]+://(?:[^@/]*@)?([^:/]+)', p.uri) if p.uri.split(':')[0] in ('smb', 'ipp', 'ipps', 'http', 'https') else None
        rows.append((p.name, p.model or 'Not Available', printadmin.port_name(p.uri)[0], '\\\\' + (host.group(1) if host else me)))
    return rows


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
            began = w2kui.region.stamp(began)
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
    home = 'C:\\home\\' + GLib.get_user_name()
    rows = [(k, v, '<SYSTEM>') for k, v in (('ComSpec', 'C:\\WINNT\\system32\\cmd.exe'), ('NUMBER_OF_PROCESSORS', str(os.cpu_count() or 1)), ('OS', 'Windows_NT'),
                                            ('PROCESSOR_ARCHITECTURE', 'x86'), ('windir', 'C:\\WINNT'))]
    rows += [(k, home + '\\Local Settings\\Temp', GLib.get_user_name()) for k in ('TEMP', 'TMP')]
    for f, who in (('/etc/environment', '<SYSTEM>'), (os.path.expanduser('~/.config/environment.d/50-paneless-user.conf'), GLib.get_user_name())):
        for line in _read(f).splitlines():
            m = re.match(r'\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)', line)
            if m and 'PANELESS' not in m.group(1).upper():
                rows.append((m.group(1), m.group(2).strip().strip('"\''), who))
    return sorted(rows, key=lambda r: r[0].lower())


def services():
    import procnames
    import systemd
    return [(s.display, s.name, 'Running' if s.active == 'active' else 'Stopped',
             s.startup, procnames.program(s.exec or s.path)) for s in systemd.list_services() if systemd.shown(s)]


def netconn():
    """The network drives, as Map Network Drive keeps them"""
    sys.path.append('/usr/lib/paneless-explorer')
    import netdrives
    there = {netdrives.norm(m.get_root().get_uri()) for m in Gio.VolumeMonitor.get().get_mounts()}
    return [(d['letter'] + ':', netdrives.unc(d['uri']), 'Disk', 'OK' if netdrives.norm(d['uri']) in there or any(
        netdrives.norm(d['uri']).startswith(t + '/') for t in there) else 'Unavailable', d['user']) for d in netdrives.load()['drives']]


def devs(classes=None, problem=False):
    import devices

    def f():
        out = []
        for d in devices.scan():
            if problem and d.status in ('ok', 'stopped'):
                continue
            if classes and d.cls not in classes:
                continue
            rows = [('Name', d.name), ('Manufacturer', d.manufacturer or ''),
                    ('Status', 'OK' if d.status == 'ok' else 'Error')]
            rows += [Advanced(r) for r in [('Driver', d.driver or d.module or 'Not Available'), ('Location', d.location or '')] + [(t, s) for t, s in d.resources]]
            out.append(rows)
        return out
    return f


class Advanced(tuple):
    """A line that only the Advanced view has"""


def shown(rows, advanced=True):
    """The lines of a page, with an empty one behind every device"""
    if rows and isinstance(rows[0], list):
        rows = [r for rec in rows for r in rec + [('', '')]]
    return [r for r in rows if advanced or not isinstance(r, Advanced)]


def read(n):
    """What a page says; one page that cannot be read must not lose the others"""
    try:
        return n.source() if getattr(n, 'source', None) else []
    except Exception as e:
        return [('Error', str(e))]


# ---------------------------------------------------------------- System Information files (.nfo)
def nfo(node):
    """The items from `node` down as an .nfo file, in the form of Microsoft's own later System Information"""
    top = ET.Element('MsInfo')
    m = ET.SubElement(top, 'Metadata')
    ET.SubElement(m, 'Version').text = '5.0'
    ET.SubElement(m, 'CreationUTC').text = datetime.datetime.now(datetime.timezone.utc).strftime('%m/%d/%y %H:%M:%S')

    def clean(s):
        return re.sub('[^\t\n\r -\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]', '', str(s))

    def add(up, n):
        c = ET.SubElement(up, 'Category', name=n.title)
        if getattr(n, 'source', None):
            for r in shown(read(n)):
                d = ET.SubElement(c, 'Data', {'view': 'advanced'} if isinstance(r, Advanced) else {})
                for (t, _w), v in zip(n.columns, r):
                    ET.SubElement(d, re.sub('[^A-Za-z0-9_]', '_', t) or 'Item', title=t).text = clean(v)
            if c.find('Data') is None:
                ET.SubElement(c, 'Columns').text = '\t'.join(t for t, _w in n.columns)
        for k in n.children():
            add(c, k)
    add(top, node)
    ET.indent(top, ' ')
    return b'<?xml version="1.0" encoding="utf-8"?>\r\n' + ET.tostring(top, encoding='utf-8')


def open_nfo(path):
    """The items of an .nfo file; ValueError when it is something else"""
    with open(path, 'rb') as f:
        raw = f.read(1 << 25)
    head = raw[:200].decode('utf-16', 'replace') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw[:200].decode('utf-8', 'replace')
    if '<!DOCTYPE' in raw.replace(b'\0', b'').decode('latin-1')[:4096]:       # no .nfo has one: entities could blow it up
        raise ValueError(path)
    try:
        top = ET.fromstring(raw)
    except (ET.ParseError, ValueError):
        raise ValueError('damaged' if '<MsInfo' in head else path) from None
    if top.tag != 'MsInfo':
        raise ValueError(path)

    def make(c):
        rows, cols = [], []
        for d in c.findall('Data'):
            cols = cols or [(x.get('title') or x.tag.replace('_', ' '), 260 if i else 200) for i, x in enumerate(d)]
            r = [x.text or '' for x in d]
            rows.append(Advanced(r) if d.get('view') == 'advanced' else tuple(r))
        if not cols and c.findtext('Columns'):
            cols = [(t, 160) for t in c.findtext('Columns').split('\t')]
        n = InfoNode(c.get('name') or '', (lambda: rows) if cols else None, cols or (('Item', 200), ('Value', 300)), [make(k) for k in c.findall('Category')])
        n.saved = True
        return n
    got = [make(c) for c in top.findall('Category')]
    if not got:
        raise ValueError('damaged')
    return got[0].children() if len(got) == 1 and got[0].title.startswith('System Information') and got[0].children() else got


def report(node, advanced=True, paper=False):
    """The text of "Save As Text File": this item and everything below it"""
    out = []

    def add(n):
        out.append('\n[%s]\n' % n.title)
        if getattr(n, 'source', None):
            rows = shown(read(n), advanced)
            if paper:
                import mmcprint
                out.append(mmcprint.table([c[0] for c in n.columns], rows))
            else:
                out.append('\t'.join(c[0] for c in n.columns))
                out.extend('\t'.join(str(x) for x in r) for r in rows)
        for c in n.children():
            add(c)
    add(node)
    now = datetime.datetime.now()
    return 'System Information report written at: %s\n%s\n' % (now.strftime('%m/%d/%Y %I:%M:%S %p'), '\n'.join(out))


class Info:
    """The Action and View menus of every page"""
    advanced = True             # of the whole snap-in: View > Basic, Advanced
    can_print = True

    def toolbar(self):
        return [('tb-nfo-save', 'Save System Information File', self.save_nfo, True), ('tb-nfo-open', 'Open System Information File', self.open_file, True),
                ('tb-nfo-report', 'Save Report', self.save_text, True), ('tb-nfo-find', 'Find', self.find, True)]

    def has_properties(self):
        return True

    can_properties = has_properties

    def properties(self):
        """Which computer the data come from (msinfo32.dll, dialog 970). Another one cannot be read from here."""
        import tpl
        s = w2kui.PropertySheet(self.win, 'System Information Properties', width=-1)
        p = tpl.page(s, 'msinfo32', 970, 'General')
        p.w[972].set_active(True)
        for c in (973, 974):
            p.w[c].set_sensitive(False)
        s.show_all()

    def top(self):
        n = self.node
        while n.parent is not None and not getattr(n, 'sysinfo', False):
            n = n.parent
        return n

    def actions(self):
        return super().actions() + [
            ('All Tas_ks', [('_Save As Text File...', self.save_text, True), ('_Open System Information File...', self.open_file, True)] +
             ([('_Close', self.close_file, True)] if getattr(self.top(), 'live', None) else []), True), mmc.SEP,
            ('Save As System _Information File...', self.save_nfo, True), ('_Find...', self.find, True), ('Print...', self.print_, True)]

    def view_menu(self):
        return super().view_menu() + [('_Advanced', lambda: self.set_view(True), True, 'radio-on' if Info.advanced else 'radio'),
                                      ('_Basic', lambda: self.set_view(False), True, 'radio' if Info.advanced else 'radio-on')]

    def set_view(self, on):
        if on != Info.advanced:
            Info.advanced = on
            if self.can_refresh:
                self.refresh()

    def ask(self, title, name, kind, pattern, action):
        d = Gtk.FileChooserDialog(title=title, transient_for=self.win, action=action)
        d.add_buttons('_Save' if action == Gtk.FileChooserAction.SAVE else '_Open', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
        d.set_default_response(Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        f = Gtk.FileFilter()
        f.set_name(kind)
        f.add_pattern(pattern)
        d.add_filter(f)
        if name:
            d.set_current_name(name)
        ok, fn = d.run() == Gtk.ResponseType.OK, d.get_filename()
        d.destroy()
        return fn if ok else None

    def write(self, fn, make):
        """In the background: some pages take a moment"""
        win, node = self.win, self.node

        def work():
            data = make(node)
            with open(fn, 'wb') as out:
                out.write(data)

        def done(res):
            if win.get_window() is not None:
                win.get_window().set_cursor(None)
            if isinstance(res, Exception):
                w2kui.msgbox(win, '%s\n\n%s' % (fn, getattr(res, 'strerror', None) or str(res)), 'System Information', 'error')
        win.get_window().set_cursor(Gdk.Cursor.new_from_name(win.get_display(), 'wait'))
        w2kui.bg(work, done)

    def save_text(self):
        fn = self.ask('Save As', 'System Info.txt', 'Text File (*.txt)', '*.txt', Gtk.FileChooserAction.SAVE)
        if fn:
            adv = Info.advanced
            self.write(fn, lambda n: report(n, adv).replace('\n', '\r\n').encode('utf-8'))

    def save_nfo(self):
        fn = self.ask('Save As', 'System Info.nfo', 'System Info File (*.nfo)', '*.nfo', Gtk.FileChooserAction.SAVE)
        if fn:
            top = self.top()
            self.write(fn if fn.lower().endswith('.nfo') else fn + '.nfo', lambda _n: nfo(top))

    def open_file(self):
        fn = self.ask('Open', None, 'System Info Files (*.nfo)', '*.nfo', Gtk.FileChooserAction.OPEN)
        if fn:
            show_file(self.win, self.top(), fn)

    def close_file(self):
        top, win = self.top(), self.win
        top._children, top.live = top.live, None
        win.refill_node(top)
        win.rename_node(top, 'System Information')

    def print_(self):
        import mmcprint
        node, top = self.node, self.top()
        mmcprint.print_text(self.win, 'System Information', lambda: report(top, Info.advanced, True), lambda: report(node, Info.advanced, True))

    def find(self):
        Find.show(self.win, self.top())


def show_file(win, top, fn):
    """All Tasks > Open System Information File"""
    try:
        kids = open_nfo(fn)
    except (OSError, ValueError) as e:
        import devpages
        w2kui.msgbox(win, '%s\n\n%s' % (devpages.shown(fn), e.strerror) if isinstance(e, OSError) else
                     'The System Information file is corrupted or unrecognized.  Select another System Information file.' if str(e) == 'damaged' else
                     'File %s is not a System Information file.  Select a System Information file.' % devpages.shown(fn), 'System Information', 'error')
        return False
    if not getattr(top, 'live', None):
        top.live = top.children()
    top._children = kids
    win.refill_node(top)
    win.rename_node(top, 'System Information (%s)' % os.path.basename(fn))
    return True


class Find:
    """Find in System Information (msinfo32.dll, dialog 101). It stays open while one works in the console."""
    now = None

    @classmethod
    def show(cls, win, top):
        if cls.now is None:
            cls.now = cls(win, top)
        cls.now.d.present()

    def __init__(self, win, top):
        import tpl
        self.win, self.top, self.gen, self.busy, self.at = win, top, 0, False, None
        d = self.d = tpl.dlg(win, 'msinfo32', 101)
        d.set_modal(False)
        p = self.p = d.page
        p.click(202, self.next)
        p.click(211, self.stop)
        p.click(204, self.new)
        p.w[202].set_can_default(True)
        d.set_default(p.w[202])
        p.w[206].connect('changed', lambda *_: self.again())
        for c in (207, 210):
            p.w[c].connect('toggled', lambda *_: self.again())
        d.connect('response', lambda *_: d.destroy())
        d.connect('destroy', self.gone)
        d.show_all()
        self.state()
        p.w[206].grab_focus()

    def gone(self, *_):
        self.gen += 1
        Find.now = None

    def state(self):
        self.p.sensitive(202, not self.busy and bool(self.p.text(206).strip()))
        self.p.sensitive(211, self.busy)

    def again(self):
        """Other words: the search begins from the top"""
        self.at = None
        self.state()

    def new(self):
        self.stop()
        self.p.text(206, '')
        self.p.check(207, False)
        self.p.check(210, False)
        self.p.w[206].grab_focus()

    def stop(self):
        self.gen += 1
        self.busy = False
        self.state()

    def nodes(self):
        out = []

        def add(n):
            out.append(n)
            for c in n.children():
                add(c)
        add(self.start)
        return out

    def next(self):
        words = self.p.text(206).strip().lower()
        if not words or self.busy:
            return
        only = self.p.check(207)
        if self.at is None:
            self.start = self.win.node if self.p.check(210) else self.top
            self.at = (-1, 0)
        self.gen += 1
        self.busy, gen, (i0, j0), adv = True, self.gen, self.at, Info.advanced
        self.state()
        nodes = self.nodes()

        def look():
            """(item, line or None for its name)"""
            for i in range(max(0, i0), len(nodes)):
                if gen != self.gen:
                    return None
                n = nodes[i]
                if i > i0 and words in n.title.lower():
                    return i, None, 0
                if not only and getattr(n, 'source', None):
                    rows = shown(read(n), adv)
                    for j in range(j0 if i == i0 else 0, len(rows)):
                        if any(words in str(x).lower() for x in rows[j]):
                            return i, j, j + 1
            return 'end'

        def done(res):
            if gen != self.gen:
                return
            self.busy = False
            self.state()
            if isinstance(res, Exception) or res == 'end' or res is None:
                found, self.at = self.at != (-1, 0), None
                w2kui.msgbox(self.d, 'Search for %s complete.' % self.p.text(206) if found else
                             'Data item %s not found.  Recheck your spelling or start your search from the beginning and retry.' % self.p.text(206),
                             'System Information', 'info')
                return
            i, j, nxt = res
            self.at = (i, nxt)
            n = nodes[i]
            if self.win.node is not n:
                self.win.select_node(n)
            if j is not None:
                self.mark(n, j)
        w2kui.bg(look, done)

    def mark(self, n, j, tries=0):
        """Select line j; the page may still be reading"""
        v = self.win.view
        if v is None or v.node is not n:
            return False
        if getattr(v, 'filled', False) and j < len(v.store):
            v.tv.set_cursor(Gtk.TreePath(j), None, False)
            v.tv.scroll_to_cell(Gtk.TreePath(j), None, True, 0.5, 0)
        elif tries < 100:
            GLib.timeout_add(100, lambda: self.mark(n, j, tries + 1))
        return False


class FolderView(Info, mmc.ChildrenView):
    pass


# ---------------------------------------------------------------- views
class DataView(Info, mmc.ListView):
    """A msinfo32 data page: columns and rows filled in the background."""
    can_refresh = can_print = True

    def __init__(self, win, node):
        super().__init__(win, node, node.columns, sortable=False)
        self.tv.set_headers_clickable(False)
        self.refresh()

    def refresh(self):
        self.filled = False
        self.set_rows([(None, ['Refreshing...'] + [''] * (len(self.columns) - 1), None)])
        w2kui.bg(self.node.source, self._done)

    def _done(self, rows):
        if isinstance(rows, Exception):
            rows = [('Error', str(rows))]
        self.set_rows([(None, list(r), None) for r in shown(rows, Info.advanced)])
        self.filled = True


class InfoNode(mmc.Node):
    def __init__(self, title, source, columns=(('Item', 150), ('Value', 286)), children=None):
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
            InfoNode('Printing', printing, (('Name', 160), ('Driver', 200), ('Port Name', 100), ('Server Name', 100))),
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
          InfoNode('Loaded Modules', loaded, (('Name', 160), ('Version', 120), ('Size', 80), ('File Date', 130), ('Path', 280))),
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
TOOLS = (('_Disk Cleanup', 'cleanmgr'), ('_Dr. Watson', 'drwtsn32'), ('Direct_X Diagnostic Tool', 'dxdiag'), ('_Hardware Wizard', 'hdwwiz'),
         ('_Network Connections', 'ncpa.cpl'), ('_Backup', 'ntbackup'), ('_File Signature Verification Utility', 'sigverif'),
         ('_Update Wizard Uninstall', None), ('Windows _Report Tool', None))


def launch(name):
    """Start a program by its name in the list Start > Run uses"""
    cmd = next((l.split('\t')[1].strip() for l in _read('/usr/share/paneless/startmenu/programs.txt').splitlines()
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
    n.tools, n.sysinfo = tools, True
    return n


def main(*args):
    """msinfo32 [FILE.nfo] [/report FILE] [/nfo FILE]"""
    low = [a.lower() for a in args]
    root = make_node(True)
    for sw, make in (('/report', lambda: report(root).replace('\n', '\r\n').encode('utf-8')), ('/nfo', lambda: nfo(root)), ('/s', lambda: nfo(root))):
        if sw in low[:-1]:                              # without a window, as in Windows
            with open(args[low.index(sw) + 1], 'wb') as f:
                f.write(make())
            return
    fn = next((a[13:] if a.lower().startswith('/msinfo_file=') else a for a in args if a.lower().startswith('/msinfo_file=') or os.path.isfile(a)), None)
    win = mmc.MMCWindow('System Information', 'msinfo32', [root], show_tree=True,
                        size=(640, 451), select=root.children()[0], help_text=HELP)
    if fn:
        GLib.idle_add(lambda: (show_file(win, root, fn), False)[1])
    mmc.run_console(win)
