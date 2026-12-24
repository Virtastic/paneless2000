"""Registry Editor (regedit.exe) over real data, in the places Windows 2000 keeps it.

  HKEY_CLASSES_ROOT     the file types of ASSOC and FTYPE (read-only)
  HKEY_CURRENT_USER     Control Panel\\Desktop, Keyboard and Mouse: the settings Control Panel changes (xfconf, writable);
                        Software\\...\\Run: the session's own start-up programs (read-only)
  HKEY_LOCAL_MACHINE    HARDWARE (CPU and BIOS from /proc and /sys), SOFTWARE, SYSTEM\\CurrentControlSet\\Services (systemd units,
                        named by services.tsv), all read-only
  HKEY_USERS            .DEFAULT and the user's SID (= HKEY_CURRENT_USER)
Linux settings stores (GSettings, the xfconf channels) are not listed. Import and export use the REGEDIT4 text format.
"""
import importlib.machinery
import importlib.util
import json
import os
import pwd
import re
import subprocess

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

import w2kicons  # noqa: E402
import w2kui  # noqa: E402

NOT_SET = '(value not set)'


# ------------------------------------------------------------------ registry model
class Value:
    __slots__ = ('name', 'type', 'data', 'gtype')

    def __init__(self, name, rtype, data, gtype=None):
        self.name, self.type, self.data, self.gtype = name, rtype, data, gtype

    def display(self):
        if self.type in ('REG_DWORD', 'REG_QWORD'):
            if self.data is None:
                return ''
            return ('0x%08x (%d)' if self.type == 'REG_DWORD' else '0x%016x (%d)') % (
                self.data & (0xffffffff if self.type == 'REG_DWORD' else (1 << 64) - 1),
                self.data)
        if self.type == 'REG_MULTI_SZ':
            return ' '.join(self.data)
        if self.type == 'REG_BINARY':
            return ' '.join('%02x' % b for b in self.data)
        return self.data if self.data is not None else NOT_SET


class Key:
    writable = False

    def __init__(self, name, subkeys=None, values=None):
        self.name = name
        self.parent = None
        self._sub = subkeys
        self._vals = values

    def load_subkeys(self):
        return []

    def load_values(self):
        return []

    def subkeys(self):
        if self._sub is None:
            try:
                self._sub = list(self.load_subkeys())
            except Exception:  # a missing source simply shows no subkeys
                self._sub = []
            self._sub.sort(key=lambda k: k.name.lower())
        for k in self._sub:
            k.parent = self
        return self._sub

    def values(self):
        if self._vals is None:
            try:
                self._vals = list(self.load_values())
            except Exception:
                self._vals = []
        return self._vals

    def set_value(self, val, data):
        raise PermissionError

    def reset_value(self, val):
        raise PermissionError

    def invalidate(self):
        self._vals = None

    def path(self):
        n, out = self, []
        while n is not None:
            out.append(n.name)
            n = n.parent
        return '\\'.join(out[::-1])


def sz(name, data):
    return Value(name, 'REG_SZ', data, 's')


def dword(name, data):
    return Value(name, 'REG_DWORD', int(data), 'u')


def _read(path, default=''):
    try:
        with open(path, errors='replace') as f:
            return f.read().strip()
    except OSError:
        return default


# ---- HKCU: Windows 2000's places for the settings that Control Panel changes. They are the real ones, kept by xfconf.
def _xfconf(method, args, sig=None):
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    return bus.call_sync('org.xfce.Xfconf', '/org/xfce/Xfconf', 'org.xfce.Xfconf', method,
                         GLib.Variant(sig, args) if sig else None, None,
                         Gio.DBusCallFlags.NONE, 3000, None).unpack()


class Setting:
    """One REG_SZ of a SettingsKey: PROPS in CHANNEL (or a function that lists them), shown by show(raw), written by keep(text)."""

    def __init__(self, name, channel, props, default, show=str, keep=None):
        self.name, self.channel, self._props, self.default, self.show, self.keep = name, channel, props, default, show, keep

    def props(self):
        return self._props(self.channel) if callable(self._props) else [self._props]

    def get(self):
        v = self.default
        for p in self.props()[:1]:
            try:
                v = _xfconf('GetProperty', (self.channel, p), '(ss)')[0]
            except GLib.Error:
                pass
        return self.show(v)

    def set(self, text):
        if self.keep is None:
            raise PermissionError
        v = self.keep(text.strip())
        g = GLib.Variant('b', v) if isinstance(v, bool) else GLib.Variant('i', v)
        for p in self.props():
            _xfconf('SetProperty', (self.channel, p, g), '(ssv)')

    def reset(self):
        if self.keep is None:
            raise PermissionError
        for p in self.props():
            _xfconf('ResetProperty', (self.channel, p, False), '(ssb)')


class SettingsKey(Key):
    writable = True

    def __init__(self, name, settings, fixed=()):
        super().__init__(name)
        self.settings, self.fixed = {x.name: x for x in settings}, list(fixed)

    def load_values(self):
        return sorted([sz(n, x.get()) for n, x in self.settings.items()] + self.fixed, key=lambda v: v.name.lower())

    def _of(self, val):
        if val.name not in self.settings:
            raise PermissionError
        return self.settings[val.name]

    def set_value(self, val, data):
        self._of(val).set(data)

    def reset_value(self, val):
        self._of(val).reset()


def _number(low, high, scale=lambda n: n):
    def keep(text):
        n = int(text)
        if not low <= n <= high:
            raise ValueError(n)
        return scale(n)
    return keep


def _flag(text):
    if text not in ('0', '1'):
        raise ValueError(text)
    return text == '1'


def _onoff(v):
    return '1' if v else '0'


def _backdrops(end):
    def props(channel):
        try:
            return sorted(p for p in _xfconf('GetAllProperties', (channel, '/'), '(ss)')[0] if p.endswith('/workspace0/' + end))
        except GLib.Error:
            return []
    return props


def _wallpaper(path):
    if not path or 'ment2k' in path.lower():
        return ''
    return 'C:' + path.replace('/', '\\')


def _mice(channel):
    try:
        return sorted(p for p in _xfconf('GetAllProperties', (channel, '/'), '(ss)')[0] if p.endswith('/RightHanded'))
    except GLib.Error:
        return []


COLORS = (('ActiveBorder', '212 208 200'), ('ActiveTitle', '10 36 106'), ('AppWorkSpace', '128 128 128'), ('Background', '58 110 165'),
          ('ButtonAlternateFace', '181 181 181'), ('ButtonDkShadow', '64 64 64'), ('ButtonFace', '212 208 200'), ('ButtonHilight', '255 255 255'),
          ('ButtonLight', '212 208 200'), ('ButtonShadow', '128 128 128'), ('ButtonText', '0 0 0'), ('GradientActiveTitle', '166 202 240'),
          ('GradientInactiveTitle', '192 192 192'), ('GrayText', '128 128 128'), ('Hilight', '10 36 106'), ('HilightText', '255 255 255'),
          ('HotTrackingColor', '0 0 128'), ('InactiveBorder', '212 208 200'), ('InactiveTitle', '128 128 128'), ('InactiveTitleText', '212 208 200'),
          ('InfoText', '0 0 0'), ('InfoWindow', '255 255 225'), ('Menu', '212 208 200'), ('MenuText', '0 0 0'), ('Scrollbar', '212 208 200'),
          ('TitleText', '255 255 255'), ('Window', '255 255 255'), ('WindowFrame', '0 0 0'), ('WindowText', '0 0 0'))


def control_panel():
    saver = 'xfce4-screensaver'
    paper = Setting('Wallpaper', 'xfce4-desktop', _backdrops('last-image'), '', _wallpaper)
    return Key('Control Panel', [
        Key('Colors', values=[sz(k, v) for k, v in COLORS]),
        SettingsKey('Desktop', [
            Setting('CursorBlinkRate', 'xsettings', '/Net/CursorBlinkTime', 1060, lambda v: str(int(v) // 2), _number(100, 1300, lambda n: n * 2)),
            Setting('ScreenSaveActive', saver, '/saver/enabled', False, _onoff, _flag),
            Setting('ScreenSaverIsSecure', saver, '/lock/saver-activation/enabled', False, _onoff, _flag),
            Setting('ScreenSaveTimeOut', saver, '/saver/idle-activation/delay', 15, lambda v: str(int(v) * 60),
                    _number(60, 599940, lambda n: max(1, n // 60))),
            Setting('TileWallpaper', 'xfce4-desktop', _backdrops('image-style'), 0, lambda v: '1' if v == 2 and paper.get() else '0'),
            paper,
            Setting('WallpaperStyle', 'xfce4-desktop', _backdrops('image-style'), 0, lambda v: '2' if v == 3 else '0')],
            [sz('MenuShowDelay', '400')]),
        Key('International', values=_intl_values()),
        SettingsKey('Keyboard', [
            Setting('KeyboardDelay', 'keyboards', '/Default/KeyRepeat/Delay', 500, lambda v: str(min(3, max(0, round(int(v) / 250) - 1))),
                    _number(0, 3, lambda n: (n + 1) * 250)),
            Setting('KeyboardSpeed', 'keyboards', '/Default/KeyRepeat/Rate', 30, lambda v: str(min(31, max(0, int(v)))),
                    _number(0, 31, lambda n: max(2, n)))]),
        SettingsKey('Mouse', [
            Setting('DoubleClickSpeed', 'xsettings', '/Net/DoubleClickTime', 500, str, _number(200, 900)),
            Setting('SwapMouseButtons', 'pointers', _mice, True, lambda v: '0' if v else '1', lambda t: not _flag(t))])])


class RunKey(Key):
    """Programs that start with this user's session (~/.config/autostart), as the Run key lists them"""

    def load_values(self):
        import procnames
        out, d = [], os.path.join(GLib.get_user_config_dir(), 'autostart')
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            kf = GLib.KeyFile()
            try:
                kf.load_from_file(os.path.join(d, n), GLib.KeyFileFlags.NONE)
                name, line = kf.get_string('Desktop Entry', 'Name'), kf.get_string('Desktop Entry', 'Exec')
                hidden = kf.has_group('Desktop Entry') and 'Hidden' in kf.get_keys('Desktop Entry')[0] and kf.get_boolean('Desktop Entry', 'Hidden')
            except GLib.Error:
                continue
            if not hidden and 'ment2k' not in (n + line).lower():
                out.append(sz(name, procnames.program(line, False)))
        return out


def hkcu():
    temp = '%USERPROFILE%\\Local Settings\\Temp'
    return Key('HKEY_CURRENT_USER', [
        Key('AppEvents'), Key('Console'), control_panel(),
        Key('Environment', values=[Value('TEMP', 'REG_EXPAND_SZ', temp, 's'), Value('TMP', 'REG_EXPAND_SZ', temp, 's')]),
        Key('Identities'), Key('Keyboard Layout'), Key('Printers'),
        Key('Software', [Key('Classes'), Key('Microsoft', [Key('Windows', [Key('CurrentVersion', [
            Key('Explorer'), Key('Policies'), RunKey('Run')])])]), Key('Policies')]),
        Key('UNICODE Program Groups')])


def _intl_values():
    out = [sz('sShortDate', 'M/d/yyyy'), sz('sTimeFormat', 'h:mm:ss tt')]
    if os.environ.get('LANG', '').startswith('en_US'):
        out = [sz('Locale', '00000409'), sz('sCountry', 'United States'), sz('sLanguage', 'ENU')] + out
    return out


# ---- HKLM
class CPUKey(Key):
    def __init__(self):
        super().__init__('CentralProcessor')

    def load_subkeys(self):
        cpus, cur = [], {}
        for line in _read('/proc/cpuinfo').splitlines():
            if not line.strip():
                if cur:
                    cpus.append(cur)
                cur = {}
                continue
            k, _, v = line.partition(':')
            cur[k.strip()] = v.strip()
        if cur:
            cpus.append(cur)
        out = []
        for i, c in enumerate(cpus):
            mhz = int(float(c.get('cpu MHz', '0') or 0))
            ident = 'x86 Family %s Model %s Stepping %s' % (c.get('cpu family', '?'),
                                                           c.get('model', '?'),
                                                           c.get('stepping', '?'))
            out.append(Key(str(i), values=[dword('~MHz', mhz), sz('Identifier', ident),
                                           sz('ProcessorNameString',
                                              c.get('model name', '')),
                                           sz('VendorIdentifier', c.get('vendor_id', ''))]))
        return out


def hklm_hardware():
    dmi = '/sys/class/dmi/id/'
    system = Key('System', [CPUKey(), Key('FloatingPointProcessor'), Key('MultifunctionAdapter')],
                 values=[sz('Identifier', 'AT/AT COMPATIBLE'),
                         sz('SystemBiosDate', _read(dmi + 'bios_date')),
                         Value('SystemBiosVersion', 'REG_MULTI_SZ',
                               [_read(dmi + 'bios_vendor'), _read(dmi + 'bios_version')], 'as'),
                         sz('SystemManufacturer', _read(dmi + 'sys_vendor')),
                         sz('SystemProductName', _read(dmi + 'product_name'))])
    return Key('HARDWARE', [Key('ACPI'), Key('DESCRIPTION', [system]), Key('DEVICEMAP'),
                            Key('RESOURCEMAP')])


def hklm_software():
    try:
        owner = pwd.getpwuid(os.getuid()).pw_gecos.split(',')[0] or pwd.getpwuid(
            os.getuid()).pw_name
    except KeyError:
        owner = ''
    cv = Key('CurrentVersion', [Key('Winlogon', values=[sz('Shell', 'explorer.exe')])], values=[
        sz('CSDVersion', 'Service Pack 4'), sz('CurrentBuildNumber', '2195'),
        sz('CurrentType', 'Uniprocessor Free'), sz('CurrentVersion', '5.0'),
        sz('ProductName', 'Microsoft Windows 2000'), sz('RegisteredOrganization', ''),
        sz('RegisteredOwner', owner), sz('SystemRoot', 'C:\\WINNT')])
    return Key('SOFTWARE', [
        ClassesAlias(), ClientsKey(),
        Key('Microsoft', [Key('Windows', [Key('CurrentVersion')]),
                          Key('Windows NT', [cv])]),
        Key('ODBC', [IniKey('ODBC.INI', '/etc/odbc.ini'),
                     IniKey('ODBCINST.INI', '/etc/odbcinst.ini')]),
        Key('Policies', [Key('Microsoft', [Key('Windows')])]),
        Key('Program Groups'), Key('Secure')])


class ClassesAlias(Key):
    """HKLM\\SOFTWARE\\Classes is HKEY_CLASSES_ROOT, as on Windows."""

    def __init__(self):
        super().__init__('Classes')

    def load_subkeys(self):
        return HKCR().load_subkeys()


class ClientsKey(Key):
    """Default programs (Mail, Media, News, StartMenuInternet) from the XDG defaults."""
    KINDS = (('Contacts', '.vcf', 'Address Book'), ('Mail', '.eml', 'Outlook Express'), ('Media', '.mp3', 'Windows Media Player'),
             ('News', '.eml', 'Outlook Express'), ('StartMenuInternet', '.htm', 'IEXPLORE.EXE'))

    def __init__(self):
        super().__init__('Clients')

    def load_subkeys(self):
        out = []
        for name, ext, client in self.KINDS:
            cmd = filetypes().opener(ext)
            subs = [Key(client, [Key('shell', [Key('open', [Key('command', values=[sz('', cmd)])])])])] if cmd else []
            out.append(Key(name, subs, [sz('', client)] if cmd else []))
        return out


class IniKey(Key):
    """An ini file as a key: one subkey per [section], one REG_SZ per entry."""

    def __init__(self, name, path):
        super().__init__(name)
        self.ini = path

    def load_subkeys(self):
        out, cur = [], None
        for line in _read(self.ini).splitlines():
            line = line.strip()
            if line.startswith('[') and line.endswith(']'):
                cur = Key(line[1:-1], values=[])
                out.append(cur)
            elif cur is not None and '=' in line and not line.startswith((';', '#')):
                k, _, v = line.partition('=')
                cur._vals.append(sz(k.strip(), v.strip()))
        return out


class ServicesKey(Key):
    def __init__(self):
        super().__init__('Services')

    def load_subkeys(self):
        import procnames
        import systemd
        out = []
        start = {'Automatic': 2, 'Manual': 3, 'Disabled': 4}
        for s in systemd.list_services():
            vals = [sz('Description', s.description or ''),
                    sz('DisplayName', s.display), dword('ErrorControl', 1),
                    Value('ImagePath', 'REG_EXPAND_SZ', procnames.program(s.exec or s.path or ''), 's'),
                    sz('ObjectName', s.logon or 'LocalSystem'),
                    dword('Start', start.get(s.startup, 3)), dword('Type', 0x10)]
            out.append(Key(s.name, values=vals))
        return out


def hklm_system():
    cn = w2kui.computer_name()
    ccs = Key('CurrentControlSet', [
        Key('Control', [Key('ComputerName', [Key('ActiveComputerName', values=[
            sz('ComputerName', cn)]), Key('ComputerName', values=[sz('ComputerName', cn)])])]),
        Key('Enum'), Key('Hardware Profiles'), ServicesKey()])
    return Key('SYSTEM', [Key('ControlSet001'), ccs, Key('MountedDevices'),
                          Key('Select', values=[dword('Current', 1), dword('Default', 1),
                                                dword('LastKnownGood', 2)]), Key('Setup')])


def hklm():
    return Key('HKEY_LOCAL_MACHINE', [hklm_hardware(), Key('SAM', [Key('SAM')]), Key('SECURITY'),
                                      hklm_software(), hklm_system()])


# ---- HKCR
_types = []


def filetypes():
    """The file types of ASSOC and FTYPE (cmd/winnet): one table for the Command Prompt and for the registry"""
    if not _types:
        ld = importlib.machinery.SourceFileLoader('winnet', os.environ.get('MENT2K_WINNET', '/usr/local/lib/ment2k/cmd/winnet'))
        m = importlib.util.module_from_spec(importlib.util.spec_from_loader('winnet', ld))
        ld.exec_module(m)
        _types.append(m)
    return _types[0]


class HKCR(Key):
    def __init__(self):
        super().__init__('HKEY_CLASSES_ROOT')

    def load_subkeys(self):
        t = filetypes().TYPES
        first = {}
        for e in sorted(t):
            first.setdefault(t[e], e)
        return [Key('*', [Key('shellex')])] + [ExtKey(e, t[e]) for e in sorted(t)] + [TypeKey(n, e) for n, e in first.items()] \
            + [Key('CLSID'), Key('Interface'), Key('TypeLib')]


class ExtKey(Key):
    def __init__(self, ext, kind):
        super().__init__(ext)
        self.kind = kind

    def load_values(self):
        mime = Gio.content_type_guess('x' + self.name, None)[0]
        return [sz('', self.kind)] + ([sz('Content Type', mime)] if mime and '/x-' not in mime and mime != 'application/octet-stream' else [])


class TypeKey(Key):
    def __init__(self, name, ext):
        super().__init__(name)
        self.ext = ext

    def load_subkeys(self):
        cmd = filetypes().SELF.get(self.name) or filetypes().opener(self.ext)
        return [Key('shell', [Key('open', [Key('command', values=[sz('', cmd)])])])] if cmd else []


def hku(cu):
    sid = 'S-1-5-21-1004336348-1177238915-682003330-%d' % os.getuid()
    alias = Key(sid, cu.subkeys())
    alias._sub = cu._sub
    return Key('HKEY_USERS', [Key('.DEFAULT', [Key('Control Panel'), Key('Software')]), alias])


def build_root():
    cu = hkcu()
    root = Key('My Computer', [HKCR(), cu, hklm(), hku(cu),
                               Key('HKEY_CURRENT_CONFIG', [Key('Software'), Key('System')])])
    return root


# ------------------------------------------------------------------ REGEDIT4 files
def _esc(s):
    return s.replace('\\', '\\\\').replace('"', '\\"')


def export_lines(key, out, depth=0, limit=12):
    out.append('')
    out.append('[%s]' % key.path().split('\\', 1)[-1])
    for v in key.values():
        name = '@' if v.name == '' else '"%s"' % _esc(v.name)
        if v.type in ('REG_SZ', 'REG_EXPAND_SZ'):
            out.append('%s="%s"' % (name, _esc(v.data or '')))
        elif v.type == 'REG_DWORD':
            out.append('%s=dword:%08x' % (name, v.data & 0xffffffff))
        elif v.type == 'REG_QWORD':
            out.append('%s=hex(b):%s' % (name, ','.join('%02x' % b for b in
                                                        (v.data & (1 << 64) - 1).to_bytes(8, 'little'))))
        elif v.type == 'REG_MULTI_SZ':
            raw = ''.join(x + '\0' for x in v.data) + '\0'
            out.append('%s=hex(7):%s' % (name, ','.join('%02x' % b for b in raw.encode('latin-1', 'replace'))))
        elif v.type == 'REG_BINARY':
            out.append('%s=hex:%s' % (name, ','.join('%02x' % b for b in v.data)))
    if depth < limit:
        for k in key.subkeys():
            export_lines(k, out, depth + 1, limit)


def parse_reg(text):
    """-> [(key path, [(name, type, data)])]"""
    lines = text.replace('\r\n', '\n').split('\n')
    if not lines or not lines[0].strip().startswith(('REGEDIT4', 'Windows Registry Editor')):
        raise ValueError('not a registry script')
    joined, buf = [], ''
    for ln in lines[1:]:
        if ln.endswith('\\'):
            buf += ln[:-1].strip()
            continue
        joined.append(buf + ln.strip() if buf else ln)
        buf = ''
    res, cur = [], None
    for ln in joined:
        s = ln.strip()
        if not s or s.startswith(';'):
            continue
        if s.startswith('[') and s.endswith(']'):
            cur = (s[1:-1], [])
            res.append(cur)
            continue
        if cur is None:
            continue
        m = re.match(r'^(@|"((?:[^"\\]|\\.)*)")=(.*)$', s)
        if not m:
            continue
        name = '' if m.group(1) == '@' else re.sub(r'\\(.)', r'\1', m.group(2))
        data = m.group(3)
        if data.startswith('"'):
            cur[1].append((name, 'REG_SZ', re.sub(r'\\(.)', r'\1', data[1:-1])))
        elif data.startswith('dword:'):
            cur[1].append((name, 'REG_DWORD', int(data[6:], 16)))
        elif data.startswith('hex(7):'):
            b = bytes(int(x, 16) for x in data[7:].split(',') if x)
            cur[1].append((name, 'REG_MULTI_SZ', [x for x in b.decode('latin-1').split('\0') if x]))
        elif data.startswith('hex(b):'):
            b = bytes(int(x, 16) for x in data[7:].split(',') if x)
            cur[1].append((name, 'REG_QWORD', int.from_bytes(b, 'little', signed=True)))
        elif data.startswith('hex:'):
            cur[1].append((name, 'REG_BINARY', bytes(int(x, 16) for x in data[4:].split(',') if x)))
    return res


# ------------------------------------------------------------------ edit dialogs
class EditDialog(Gtk.Dialog):
    def __init__(self, parent, title, val):
        super().__init__(title=title, transient_for=parent, modal=True)
        self.set_resizable(False)
        self.val = val
        self.result = None
        box = self.get_content_area()
        for m in ('set_margin_start', 'set_margin_end', 'set_margin_top', 'set_margin_bottom'):
            getattr(box, m)(10)
        box.set_spacing(3)
        nl = Gtk.Label.new_with_mnemonic('Value _name:')
        nl.set_xalign(0)
        box.pack_start(nl, False, False, 0)
        name = w2kui.ro_entry(val.name or '(Default)')
        box.pack_start(name, False, False, 0)
        box.pack_start(Gtk.Box(), False, False, 4)
        self.body = box
        self.bb = Gtk.Box(spacing=6)
        self.bb.set_halign(Gtk.Align.END)
        self.bb.set_margin_top(8)
        self.get_action_area().hide()

    def finish_layout(self):
        ok = w2kui.button('OK', self._ok)
        self.bb.pack_start(ok, False, False, 0)
        self.bb.pack_start(w2kui.button('Cancel', lambda: self.response(Gtk.ResponseType.CANCEL)),
                           False, False, 0)
        self.body.pack_start(self.bb, False, False, 0)
        ok.set_can_default(True)                 # Enter = OK
        self.set_default(ok)
        self.show_all()

    def _ok(self):
        try:
            self.result = self.collect()
        except ValueError:
            return
        self.response(Gtk.ResponseType.OK)

    def run_edit(self):
        r = self.run()
        self.destroy()
        return self.result if r == Gtk.ResponseType.OK else None


class EditString(EditDialog):
    def __init__(self, parent, val):
        super().__init__(parent, 'Edit String', val)
        self.set_default_size(370, -1)
        l = Gtk.Label.new_with_mnemonic('_Value data:')
        l.set_xalign(0)
        self.body.pack_start(l, False, False, 0)
        self.e = Gtk.Entry()
        self.e.set_text(val.data or '')
        self.e.set_activates_default(True)
        l.set_mnemonic_widget(self.e)
        self.body.pack_start(self.e, False, False, 0)
        self.finish_layout()
        self.e.grab_focus()

    def collect(self):
        return self.e.get_text()


class EditDword(EditDialog):
    def __init__(self, parent, val):
        super().__init__(parent, 'Edit DWORD Value', val)
        row = Gtk.Box(spacing=10)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        l = Gtk.Label.new_with_mnemonic('_Value data:')
        l.set_xalign(0)
        left.pack_start(l, False, False, 0)
        self.e = Gtk.Entry()
        self.e.set_width_chars(16)
        self.e.set_activates_default(True)
        left.pack_start(self.e, False, False, 0)
        row.pack_start(left, True, True, 0)
        rb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.hex = Gtk.RadioButton.new_with_mnemonic(None, '_Hexadecimal')
        self.dec = Gtk.RadioButton.new_with_mnemonic_from_widget(self.hex, '_Decimal')
        rb.pack_start(self.hex, False, False, 0)
        rb.pack_start(self.dec, False, False, 0)
        row.pack_start(w2kui.groupbox('Base', rb), False, False, 0)
        self.body.pack_start(row, False, False, 0)
        self.e.set_text('%x' % (val.data or 0))
        self.hex.connect('toggled', self._base)
        self.finish_layout()
        self.e.grab_focus()

    def _base(self, *_):
        try:
            n = int(self.e.get_text() or '0', 10 if self.hex.get_active() else 16)
        except ValueError:
            n = 0
        self.e.set_text(('%x' if self.hex.get_active() else '%d') % n)

    def collect(self):
        return int(self.e.get_text() or '0', 16 if self.hex.get_active() else 10)


class EditMulti(EditDialog):
    def __init__(self, parent, val):
        super().__init__(parent, 'Edit Multi-String', val)
        self.set_default_size(370, -1)
        l = Gtk.Label.new_with_mnemonic('_Value data:')
        l.set_xalign(0)
        self.body.pack_start(l, False, False, 0)
        self.tv = Gtk.TextView()
        self.tv.get_buffer().set_text('\n'.join(val.data))
        self.body.pack_start(w2kui.white_scroller(self.tv, -1, 130), False, False, 0)
        self.finish_layout()

    def collect(self):
        b = self.tv.get_buffer()
        return [x for x in b.get_text(b.get_start_iter(), b.get_end_iter(), False).split('\n')
                if x]


# ------------------------------------------------------------------ main window
class RegEdit(Gtk.Window):
    def __init__(self):
        super().__init__(title='Registry Editor')
        w2kui.init_css()
        self.set_icon_list(w2kicons.window_icons('regedit'))
        self.icon_name = 'regedit'
        self.set_default_size(600, 440)
        self.warned = False
        self.root = build_root()
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(vb)
        self.accel = Gtk.AccelGroup()
        self.add_accel_group(self.accel)
        self.menubar = Gtk.MenuBar()
        vb.pack_start(self.menubar, False, False, 0)
        self._menus()

        self.tstore = Gtk.TreeStore(object, str, object)
        self.tree = Gtk.TreeView(model=self.tstore)
        self.tree.set_headers_visible(False)
        self.tree.set_enable_tree_lines(True)
        self.tree.set_level_indentation(3)
        col = Gtk.TreeViewColumn()
        pr = Gtk.CellRendererPixbuf()
        pr.set_padding(1, 0)
        col.pack_start(pr, False)
        w2kui.surface_attr(col, pr, 0)
        tr = Gtk.CellRendererText()
        tr.set_padding(2, 0)
        col.pack_start(tr, False)
        col.add_attribute(tr, 'text', 1)
        w2kui.tree_text_highlight(self.tree, col, tr)
        self.tree.append_column(col)
        self.tree.connect('test-expand-row', self._expand)
        self.tree.get_selection().connect('changed', self._tree_sel)
        self.tree.connect('button-press-event', self._tree_button)
        import treekeys
        treekeys.attach(self.tree)

        self.vstore = Gtk.ListStore(object, str, str, str, object)
        self.vlist = Gtk.TreeView(model=self.vstore)
        for i, (t, w) in enumerate((('Name', 140), ('Type', 110), ('Data', 240))):
            c = Gtk.TreeViewColumn(t)
            c.set_resizable(True)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            if i == 0:
                p = Gtk.CellRendererPixbuf()
                c.pack_start(p, False)
                w2kui.surface_attr(c, p, 0)
            r = Gtk.CellRendererText()
            r.set_property('ellipsize', Pango.EllipsizeMode.END)
            c.pack_start(r, True)
            c.add_attribute(r, 'text', i + 1)
            self.vlist.append_column(c)
        self.vlist.append_column(Gtk.TreeViewColumn(''))
        self.vlist.connect('row-activated', lambda *_: self.modify())
        self.vlist.connect('button-press-event', self._val_button)

        paned = Gtk.Paned()
        lsw = w2kui.white_scroller(self.tree)
        lsw.set_shadow_type(Gtk.ShadowType.IN)
        rsw = w2kui.white_scroller(self.vlist)
        rsw.set_shadow_type(Gtk.ShadowType.IN)
        paned.pack1(lsw, False, False)
        paned.pack2(rsw, True, False)
        paned.set_position(246)
        paned.set_margin_top(2)
        paned.get_style_context().add_class('w2k-console-body')
        vb.pack_start(paned, True, True, 0)
        self.status = w2kui.StatusBar((0,))
        vb.pack_start(self.status, False, False, 0)

        it = self._add(None, self.root)
        self.tree.expand_row(self.tstore.get_path(it), False)
        self.tree.get_selection().select_iter(it)
        self.connect('key-press-event', self._key)

    # tree
    def _add(self, parent, key):
        it = self.tstore.append(parent, [self._key_icon(key, False), key.name, key])
        if key is self.root or key.subkeys():
            self.tstore.append(it, [None, '', None])
        return it

    def _key_icon(self, key, open_):
        if key is self.root:
            return w2kicons.surface('reg-computer')
        return w2kicons.surface('reg-folder-open' if open_ else 'reg-folder')

    def _icon(self, it, open_):
        key = self.tstore[it][2]
        if key is not None and key is not self.root:
            self.tstore[it][0] = self._key_icon(key, open_ or self._is_sel(it))

    def _is_sel(self, it):
        return self.tree.get_selection().iter_is_selected(it)

    def _expand(self, tv, it, path):
        child = self.tstore.iter_children(it)
        if child is not None and self.tstore[child][2] is None:
            self.tstore.remove(child)
            for k in self.tstore[it][2].subkeys():
                self._add(it, k)
        return False

    def _tree_sel(self, sel):
        m, it = sel.get_selected()
        # Win2K: the selected key shows the open-folder icon
        for row in getattr(self, '_last_sel', []):
            if row.valid():
                i = m.get_iter(row.get_path())
                self._icon(i, False)
        if it is None:
            return
        self._last_sel = [Gtk.TreeRowReference.new(m, m.get_path(it))]
        self._icon(it, True)
        key = m[it][2]
        self.key = key
        self.show_values()
        self.status.set(0, key.path())

    def show_values(self):
        self.vstore.clear()
        key = self.key
        vals = key.values()
        if key is not self.root and not any(v.name == '' for v in vals):
            self.vstore.append([w2kicons.surface('reg-sz'), '(Default)', 'REG_SZ', NOT_SET, None])
        for v in sorted(vals, key=lambda v: (v.name != '', v.name.lower())):
            icon = 'reg-sz' if v.type in ('REG_SZ', 'REG_EXPAND_SZ', 'REG_MULTI_SZ') else 'reg-bin'
            self.vstore.append([w2kicons.surface(icon), v.name or '(Default)', v.type,
                                v.display(), v])

    def _tree_button(self, tv, ev):
        if ev.button == 3:
            pi = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if pi:
                tv.get_selection().select_path(pi[0])
            m = Gtk.Menu()
            for label_, cb, sens in (('E_xpand', self._expand_sel, True),
                                     ('_New', None, False), mmc_sep(),
                                     ('_Find...', self.find, True), mmc_sep(),
                                     ('_Delete', None, False), ('_Rename', None, False),
                                     mmc_sep(), ('_Export', self.export, True), mmc_sep(),
                                     ('_Copy Key Name', self.copy_name, True)):
                m.append(_item(label_, cb, sens))
            m.show_all()
            m.popup_at_pointer(ev)
            return True
        return False

    def _expand_sel(self):
        m, it = self.tree.get_selection().get_selected()
        if it:
            self.tree.expand_row(m.get_path(it), False)

    def _val_button(self, tv, ev):
        if ev.button == 3:
            pi = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if pi:
                tv.get_selection().select_path(pi[0])
            v = self._sel_val()
            w = self.key.writable and v is not None
            m = Gtk.Menu()
            for label_, cb, sens in (('_Modify', self.modify, w), mmc_sep(),
                                     ('_Delete', self.delete_value, w),
                                     ('_Rename', None, False)):
                m.append(_item(label_, cb, sens))
            m.show_all()
            m.popup_at_pointer(ev)
            return True
        return False

    def _sel_val(self):
        m, it = self.vlist.get_selection().get_selected()
        return m[it][4] if it else None

    # editing
    def modify(self):
        v = self._sel_val()
        if v is None:
            return
        if not self.key.writable:
            w2kui.msgbox(self, 'Cannot edit %s: Error writing the value\'s new contents.'
                         % (v.name or '(Default)'), 'Error Editing Value', 'error')
            return
        dlg = {'REG_DWORD': EditDword, 'REG_QWORD': EditDword,
               'REG_MULTI_SZ': EditMulti}.get(v.type, EditString)
        if v.type == 'REG_BINARY':
            w2kui.msgbox(self, 'Binary values cannot be edited here.', 'Registry Editor', 'info')
            return
        new = dlg(self, v).run_edit()
        if new is None:
            return
        try:
            self.key.set_value(v, new)
        except Exception:
            w2kui.msgbox(self, 'Cannot edit %s: Error writing the value\'s new contents.'
                         % v.name, 'Error Editing Value', 'error')
        self.key.invalidate()
        self.show_values()

    def delete_value(self):
        v = self._sel_val()
        if v is None or not self.key.writable:
            return
        if w2kui.msgbox(self, 'Are you sure you want to delete this value?', 'Confirm Value Delete', 'warning',
                        ('_Yes', '_No'), 1) != 0:
            return
        try:
            self.key.reset_value(v)
        except Exception:
            w2kui.msgbox(self, 'Unable to delete all specified values.',
                         'Error Deleting Values', 'error')
        self.key.invalidate()
        self.show_values()

    # menus
    def _menus(self):
        def menu(title, items):
            mi = Gtk.MenuItem.new_with_mnemonic(title)
            m = Gtk.Menu()
            for i in items:
                m.append(_item(*i) if i else Gtk.SeparatorMenuItem())
            mi.set_submenu(m)
            self.menubar.append(mi)
            return m

        menu('_Registry', [('_Import Registry File...', self.import_, True),
                           ('_Export Registry File...', self.export, True), None,
                           ('_Connect Network Registry...', None, False),
                           ('_Disconnect Network Registry...', None, False), None,
                           ('_Print...', None, False), None, ('E_xit', self.destroy, True)])
        em = menu('_Edit', [('_Modify', self.modify, True), None,
                       ('_New', None, False), None, ('_Delete', self.delete_value, True),
                       ('_Rename', None, False), None,
                       ('_Copy Key Name', self.copy_name, True), None,
                       ('_Find...', self.find, True, '<Control>f'),
                       ('Find Ne_xt', self.find_next, True, 'F3')])
        change = [em.get_children()[i] for i in (0, 4)]         # Modify and Delete need a value that can be changed

        def on_edit(*_):
            for mi in change:
                mi.set_sensitive(self._sel_val() is not None and self.key.writable)
        em.connect('show', on_edit)
        vm = menu('_View', [])
        sb = Gtk.CheckMenuItem.new_with_mnemonic('Status _Bar')
        sb.set_active(True)
        sb.connect('toggled', lambda w: self.status.set_visible(w.get_active()))
        vm.append(sb)
        vm.append(Gtk.SeparatorMenuItem())
        vm.append(_item('Sp_lit', None, False))
        vm.append(Gtk.SeparatorMenuItem())
        vm.append(_item('_Refresh', self.refresh, True, 'F5', self.accel))
        self.fav_menu = menu('F_avorites', [])
        self._fill_favorites()
        menu('_Help', [('_Help Topics', self.help, True), None,
                       ('_About Registry Editor', self.about, True)])

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_F5:
            self.refresh()
            return True
        if ev.keyval == Gdk.KEY_F3:
            self.find_next()
            return True
        if ev.keyval == Gdk.KEY_f and ev.state & Gdk.ModifierType.CONTROL_MASK:
            self.find()
            return True
        return False

    def refresh(self):
        self.key.invalidate()
        self.show_values()

    def copy_name(self):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(
            self.key.path().split('\\', 1)[-1], -1)

    def help(self):
        try:
            subprocess.Popen(['ment2k-help', 'regedit.htm'], start_new_session=True)
        except OSError:
            w2kui.msgbox(self, 'Help for this program is not installed.', 'Registry Editor', 'info')

    def about(self):
        try:
            subprocess.Popen(['winver', '--app', 'Registry Editor', '--icon', 'ment2k-admin-regedit'], start_new_session=True)
        except OSError:
            w2kui.msgbox(self, 'Registry Editor\nVersion 5.0 (Build 2195: Service Pack 4)', 'About Registry Editor', 'info')

    # favorites: name -> path of a key, for this user
    FAV = os.path.join(GLib.get_user_config_dir(), 'ment2k', 'regedit-favorites.json')

    def favorites(self):
        try:
            with open(self.FAV) as f:
                d = json.load(f)
            return {str(k): str(v) for k, v in d.items()}
        except (OSError, ValueError, AttributeError):
            return {}

    def _save_favorites(self, d):
        try:
            os.makedirs(os.path.dirname(self.FAV), exist_ok=True)
            with open(self.FAV + '.new', 'w') as f:
                json.dump(d, f, indent=1)
            os.replace(self.FAV + '.new', self.FAV)
        except OSError as e:
            w2kui.msgbox(self, e.strerror, 'Error Adding Favorite', 'error')
        self._fill_favorites()

    def _fill_favorites(self):
        m = self.fav_menu
        for c in m.get_children():
            m.remove(c)
        fav = self.favorites()
        m.append(_item('_Add to Favorites...', self.add_favorite))
        m.append(_item('_Remove Favorite...', self.remove_favorite, bool(fav)))
        if fav:
            m.append(Gtk.SeparatorMenuItem())
        for name, path in fav.items():
            mi = Gtk.MenuItem(label=name)
            mi.connect('activate', lambda _m, p=path: self.go(p))
            m.append(mi)
        m.show_all()

    def go(self, path):
        key = self.find_key(path) if path else self.root
        if key is None:
            w2kui.msgbox(self, 'Cannot open %s: The system cannot find the file specified.' % path.rsplit('\\', 1)[-1], 'Registry Editor', 'error')
        else:
            self.reveal(key)
            self.tree.grab_focus()

    def add_favorite(self):
        import tpl
        d = tpl.dlg(self, 'regedit', 112)
        d.page.text(1190, self.key.name)
        d.show_all()
        d.page.w[1190].grab_focus()
        while d.run() == tpl.OK:
            name, fav = d.page.text(1190).strip(), self.favorites()
            if not name:
                continue
            if name.lower() in (n.lower() for n in fav):
                w2kui.msgbox(d, 'There is already a favorite with that name.', 'Error Adding Favorite', 'error')
                continue
            fav[name] = '' if self.key is self.root else self.key.path().split('\\', 1)[-1]
            self._save_favorites(fav)
            break
        d.destroy()

    def remove_favorite(self):
        import tpl
        d = tpl.dlg(self, 'regedit', 113)
        fav = self.favorites()
        tv, m = tpl.listbox(d.page, 1191, list(fav))
        tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        d.show_all()
        if d.run() == tpl.OK:
            model, rows = tv.get_selection().get_selected_rows()
            for n in [model[p][1] for p in rows]:
                fav.pop(n, None)
            self._save_favorites(fav)
        d.destroy()

    # export / import
    def export(self):
        d = Gtk.FileChooserDialog(title='Export Registry File', transient_for=self,
                                  action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('_Save', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
        d.set_do_overwrite_confirmation(True)
        d.set_current_name('%s.reg' % (self.key.name if self.key is not self.root else 'registry'))
        f = Gtk.FileFilter()
        f.set_name('Registration Files (*.reg)')
        f.add_pattern('*.reg')
        d.add_filter(f)
        r = d.run()
        fn = d.get_filename()
        d.destroy()
        if r != Gtk.ResponseType.OK or not fn:
            return
        out = ['REGEDIT4']
        keys = self.root.subkeys() if self.key is self.root else [self.key]
        for k in keys:
            export_lines(k, out)
        with open(fn, 'w', newline='\r\n') as fh:
            fh.write('\n'.join(out) + '\n\n')

    def import_(self):
        d = Gtk.FileChooserDialog(title='Import Registry File', transient_for=self,
                                  action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('_Open', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
        r = d.run()
        fn = d.get_filename()
        d.destroy()
        if r != Gtk.ResponseType.OK or not fn:
            return
        try:
            with open(fn, encoding='utf-8', errors='replace') as fh:
                data = parse_reg(fh.read().lstrip('\ufeff'))
        except (OSError, ValueError):
            w2kui.msgbox(self, 'Cannot import %s: The specified file is not a registry script.'
                         ' You can only import binary registry files from within the registry '
                         'editor.' % fn, 'Registry Editor', 'error')
            return
        failed = 0
        for path, vals in data:
            key = self.find_key(path)
            if key is None or not key.writable:
                failed += len(vals) or 1
                continue
            cur = {v.name: v for v in key.values()}
            for name, _t, val in vals:
                try:
                    key.set_value(cur[name], val)
                except Exception:
                    failed += 1
            key.invalidate()
        self.show_values()
        if failed:
            w2kui.msgbox(self, 'Cannot import %s: Not all data was successfully written to '
                         'the registry. Some keys are open by the system or other processes, '
                         'or are read-only.' % fn, 'Registry Editor', 'error')
        else:
            w2kui.msgbox(self, 'Information in %s has been successfully entered into the '
                         'registry.' % fn, 'Registry Editor', 'info')

    def find_key(self, path):
        k = self.root
        for part in path.split('\\'):
            nxt = [s for s in k.subkeys() if s.name.lower() == part.lower()]
            if not nxt:
                return None
            k = nxt[0]
        return k

    # find
    def find(self):
        d = Gtk.Dialog(title='Find', transient_for=self, modal=True)
        d.set_resizable(False)
        box = d.get_content_area()
        for m in ('set_margin_start', 'set_margin_end', 'set_margin_top', 'set_margin_bottom'):
            getattr(box, m)(10)
        row = Gtk.Box(spacing=10)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        fw = Gtk.Box(spacing=6)
        fw.pack_start(Gtk.Label.new_with_mnemonic('Fi_nd what:'), False, False, 0)
        e = Gtk.Entry()
        e.set_width_chars(28)
        e.set_activates_default(True)
        fw.pack_start(e, True, True, 0)
        left.pack_start(fw, False, False, 0)
        look = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cks = []
        for t in ('_Keys', '_Values', '_Data'):
            c = Gtk.CheckButton.new_with_mnemonic(t)
            c.set_active(True)
            look.pack_start(c, False, False, 0)
            cks.append(c)
        left.pack_start(w2kui.groupbox('Look at', look), False, False, 0)
        whole = Gtk.CheckButton.new_with_mnemonic('Match _whole string only')
        left.pack_start(whole, False, False, 0)
        row.pack_start(left, True, True, 0)
        btns = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        res = []
        nxt = w2kui.button('_Find Next', lambda: (res.append(1), d.response(Gtk.ResponseType.OK)))
        btns.pack_start(nxt, False, False, 0)
        btns.pack_start(w2kui.button('Cancel', lambda: d.response(Gtk.ResponseType.CANCEL)),
                        False, False, 0)
        row.pack_start(btns, False, False, 0)
        box.pack_start(row, True, True, 0)
        nxt.set_can_default(True)                # Enter = Find Next
        d.set_default(nxt)
        d.get_action_area().hide()
        d.show_all()
        d.run()
        self.query = (e.get_text(), [c.get_active() for c in cks], whole.get_active())
        d.destroy()
        if res and self.query[0]:
            self.find_next()

    def find_next(self):
        q = getattr(self, 'query', None)
        if not q or not q[0]:
            return self.find()
        text, (keys, vals, data), whole = q
        t = text.lower()

        def hit(s):
            s = (s or '').lower()
            return s == t if whole else t in s

        start = self.key
        # depth-first walk after the current key
        order, seen_start = [], False
        stack = [self.root]
        budget = 20000
        win = self.get_window()
        if win:
            win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'wait'))
        try:
            while stack and budget:
                budget -= 1
                k = stack.pop()
                if seen_start:
                    if keys and hit(k.name):
                        return self.reveal(k)
                    if vals or data:
                        for v in k.values():
                            if (vals and hit(v.name)) or (data and hit(v.display())):
                                return self.reveal(k, v)
                if k is start:
                    seen_start = True
                stack.extend(reversed(k.subkeys()))
                while Gtk.events_pending():
                    Gtk.main_iteration()
        finally:
            if win:
                win.set_cursor(None)
        w2kui.msgbox(self, 'Finished searching through the registry.', 'Registry Editor', 'info')

    def reveal(self, key, val=None):
        chain = []
        k = key
        while k is not None:
            chain.append(k)
            k = k.parent
        chain.reverse()
        it = self.tstore.get_iter_first()
        for k in chain[1:]:
            self.tree.expand_row(self.tstore.get_path(it), False)
            c = self.tstore.iter_children(it)
            while c is not None and self.tstore[c][2] is not k:
                c = self.tstore.iter_next(c)
            if c is None:
                break
            it = c
        p = self.tstore.get_path(it)
        self.tree.get_selection().select_iter(it)
        self.tree.scroll_to_cell(p, None, False, 0, 0)
        if val is not None:
            for row in self.vstore:
                if row[4] is val:
                    self.vlist.get_selection().select_iter(row.iter)


def mmc_sep():
    return None, None, False


def _item(label_, cb=None, sens=True, accel=None, group=None):
    if label_ is None:
        return Gtk.SeparatorMenuItem()
    mi = Gtk.MenuItem.new_with_mnemonic(label_)
    mi.set_sensitive(bool(sens and cb))
    if cb:
        mi.connect('activate', lambda *_: cb())
    if accel:
        key, mod = Gtk.accelerator_parse(accel)
        lab = mi.get_child()
        if isinstance(lab, Gtk.AccelLabel):
            lab.set_accel(key, mod)
    return mi


def main():
    win = RegEdit()
    win.connect('destroy', Gtk.main_quit)
    win.show_all()
    Gtk.main()
