"""Registry Editor (regedit.exe) over real data, in the places Windows 2000 keeps it.

  HKEY_CLASSES_ROOT     the file types of ASSOC and FTYPE
  HKEY_CURRENT_USER     Control Panel\\Desktop, Keyboard and Mouse: the settings Control Panel changes (xfconf);
                        Control Panel\\International: Regional Options; Environment: the user's variables;
                        Software\\...\\Run: the session's own start-up programs; the two Policies keys: Group Policy's values, for this user
  HKEY_LOCAL_MACHINE    HARDWARE (CPU and BIOS from /proc and /sys), SOFTWARE, SYSTEM\\CurrentControlSet\\Services (systemd units,
                        named by services.tsv)
  HKEY_USERS            .DEFAULT and the user's SID (= HKEY_CURRENT_USER)
and, together with these, the registry of the Windows programs (hives.py): what they keep, and everything that is added here. Class Both
puts the two into one tree: the system's own part comes first and only its own settings can be changed there, the rest is free, as in Windows.
Linux settings stores (GSettings, the xfconf channels) are not listed. Import and export use the formats of Windows 2000 and REGEDIT4.
"""
import hashlib
import paneless_scheme
import importlib.machinery
import importlib.util
import json
import os
import pwd
import re
import subprocess
import sys
import threading
import time

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402

import hives  # noqa: E402
import paneless_policy  # noqa: E402
import paneless_release  # noqa: E402
import privileged  # noqa: E402
import w2kicons  # noqa: E402
import w2klist  # noqa: E402
import w2kui  # noqa: E402

NOT_SET = '(value not set)'
HEXA = 1002                 # regedit.exe 111: Hexadecimal
PLAIN = ('REG_SZ', 'REG_EXPAND_SZ', 'REG_MULTI_SZ')


# ------------------------------------------------------------------ registry model
class Value:
    __slots__ = ('name', 'type', 'data', 'gtype')

    def __init__(self, name, rtype, data, gtype=None):
        self.name, self.type, self.data, self.gtype = name, rtype, data, gtype

    def display(self):
        if self.type in ('REG_DWORD', 'REG_QWORD'):
            if self.data is None:
                return '(invalid DWORD value)'
            return ('0x%08x (%d)' if self.type == 'REG_DWORD' else '0x%016x (%d)') % (
                self.data & (0xffffffff if self.type == 'REG_DWORD' else (1 << 64) - 1),
                self.data)
        if self.type == 'REG_MULTI_SZ':
            return ' '.join(self.data)
        if isinstance(self.data, (bytes, bytearray)):
            return ' '.join('%02x' % b for b in self.data) or '(zero-length binary value)'
        return self.data if self.data is not None else NOT_SET


class Key:
    writable = False
    sealed = False          # True: nothing of the Windows programs belongs in here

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

    def add_value(self, val):
        raise PermissionError

    def rename_value(self, val, name):
        raise PermissionError

    def add_key(self, name):
        raise PermissionError

    def remove(self):
        raise PermissionError

    def rename(self, name):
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
    if not path or 'paneless' in path.lower():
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
        IntlKey('International'),
        SettingsKey('Keyboard', [
            Setting('KeyboardDelay', 'keyboards', '/Default/KeyRepeat/Delay', 500, lambda v: str(min(3, max(0, round(int(v) / 250) - 1))),
                    _number(0, 3, lambda n: (n + 1) * 250)),
            Setting('KeyboardSpeed', 'keyboards', '/Default/KeyRepeat/Rate', 30, lambda v: str(min(31, max(0, int(v)))),
                    _number(0, 31, lambda n: max(2, n)))]),
        SettingsKey('Mouse', [
            Setting('DoubleClickSpeed', 'xsettings', '/Net/DoubleClickTime', 500, str, _number(200, 900)),
            Setting('SwapMouseButtons', 'pointers', _mice, True, lambda v: '0' if v else '1', lambda t: not _flag(t))])])


class EnvKey(Key):
    """The user's variables: the same file as System Properties > Environment Variables"""
    FILE = os.path.join(GLib.get_user_config_dir(), 'environment.d', '50-paneless-user.conf')
    OWN_PATH = '${PATH}:'                  # the user's PATH is added to the system's

    def read(self):
        out = {}
        for ln in _read(self.FILE).splitlines():
            m = re.match(r'\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)', ln)
            if m:
                v = m.group(2).strip()
                v = v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in '"\'' else v
                out[m.group(1)] = v[len(self.OWN_PATH):] if m.group(1) == 'PATH' and v.startswith(self.OWN_PATH) else v
        return out

    def write(self, d):
        os.makedirs(os.path.dirname(self.FILE), exist_ok=True)
        with open(self.FILE + '.new', 'w', encoding='utf-8') as f:
            f.write('# Written by System Properties > Environment Variables\n' + ''.join(
                '%s=%s\n' % (k, (self.OWN_PATH if k == 'PATH' else '') + v) for k, v in sorted(d.items())))
        os.replace(self.FILE + '.new', self.FILE)

    def load_values(self):
        temp = '%USERPROFILE%\\Local Settings\\Temp'
        return [Value('TEMP', 'REG_EXPAND_SZ', temp, 's'), Value('TMP', 'REG_EXPAND_SZ', temp, 's')] + [
            sz(k, v) for k, v in self.read().items() if k not in ('TEMP', 'TMP')]

    @staticmethod
    def takes(name, data):
        if name.upper() in ('TEMP', 'TMP'):
            return False
        sys.path.append('/usr/lib/paneless/cpl2')
        import envrules
        return isinstance(data, str) and envrules.problem(name, data, False) is None

    def set_value(self, val, data):
        if not self.takes(val.name, data):
            raise PermissionError
        self.write(dict(self.read(), **{val.name: data}))

    def reset_value(self, val):
        d = self.read()
        if val.name not in d or val.name in ('TEMP', 'TMP'):
            raise PermissionError
        del d[val.name]
        self.write(d)

    def rename_value(self, val, name):
        if not self.takes(name, val.data):
            raise PermissionError
        d = self.read()
        d[name] = d.pop(val.name)
        self.write(d)


class Closed(PermissionError):
    """the question for the password was closed: nothing to say"""


class PolicyKey(Key):
    """A key below ...\\Policies: the values that programs here obey (paneless_policy.py), the same ones as in Group Policy. In HKEY_CURRENT_USER
    they hold for this user, in HKEY_LOCAL_MACHINE for everybody; as in Windows only an administrator may change them, here with the password.
    Every other value and key stays with the Windows programs' registry."""

    def __init__(self, name, path, machine):
        super().__init__(name)
        self.where, self.machine = path.lower(), machine
        self.all = paneless_policy.places(machine)
        self.takes = self.all.get(self.where, {})

    def raw(self, n):
        """(value, may it be changed here)"""
        alls = paneless_policy.load(paneless_policy.FILE)
        if self.machine:
            return alls.get(n), True
        return (alls[n], False) if n in alls else (paneless_policy.load(paneless_policy.own_file()).get(n), True)

    def at(self, name):
        """the key below this one, if a policy has its place there or further down"""
        w = self.where + '\\' + name.lower()
        return PolicyKey(name, w, self.machine) if any(k == w or k.startswith(w + '\\') for k in self.all) else None

    def load_subkeys(self):
        out = {}
        for k, vals in self.all.items():
            if k.startswith(self.where + '\\') and any(self.raw(n)[0] is not None for n, _a in vals.values()):
                spelt = next(iter(vals.values()))[1]['key'].split('\\')[self.where.count('\\') + 1]
                out.setdefault(spelt.lower(), self.at(spelt))
        return out.values()

    def load_values(self):
        out = []
        for low, (n, a) in self.takes.items():
            v = self.raw(n)[0]
            if v is None or v is False:
                continue
            if low is None:
                out += [sz(str(i), x) for i, x in enumerate(v, 1)] if isinstance(v, list) else []
                continue
            if a['kind'] == 'SWITCH':
                off = a.get('off')
                v = a['on'] if v else off if off is not None else '0' if isinstance(a['on'], str) else 0
            out.append(sz(a['reg'], str(v)) if isinstance(v, str) or a.get('txtconvert') else dword(a['reg'], v))
        return out

    def given(self, name, data):
        """{id: what Group Policy would keep for this value}; data None: the value goes"""
        n, a = self.takes.get(name.lower()) or self.takes.get(None) or (None, None)
        if n is None:
            raise PermissionError
        old, mine = self.raw(n)
        if not mine:
            raise PermissionError                               # Group Policy has it, for everybody
        if a['kind'] == 'LISTBOX':
            lst = list(old) if isinstance(old, list) else []
            i = int(name) - 1 if name.isdigit() else len(lst)
            if data is not None and not isinstance(data, str):
                raise ValueError(data)
            lst[i:i + 1] = [data] if data else []
            return {n: lst or None}
        if data is None:
            return {n: None}
        if a['kind'] == 'SWITCH':
            same = lambda x: x is not None and str(x) == str(data).strip()
            if not isinstance(data, (int, str)) or isinstance(data, str) and not data.strip().isdigit():
                raise ValueError(data)
            return {n: 1 if same(a['on']) else 0 if same(a.get('off')) or int(data) == 0 else int(a['on'] == 1)}
        if a['kind'] == 'NUMERIC' or a['kind'] == 'DROPDOWNLIST' and isinstance(a['items'][0][1], int):
            return {n: int(data)}
        return {n: str(data) or None}

    def keep(self, values):
        ok, err = privileged.run('policy-set', text=json.dumps({'who': 'all' if self.machine else 'me', 'values': values}))
        self.invalidate()
        if not ok:
            raise PermissionError(err) if err else Closed

    def set_value(self, val, data):
        self.keep(self.given(val.name, data))

    def reset_value(self, val):
        self.keep(self.given(val.name, None))

    def clear(self):
        """the whole key goes"""
        out = {}
        for k, vals in self.all.items():
            if k == self.where or k.startswith(self.where + '\\'):
                for n, _a in vals.values():
                    v, mine = self.raw(n)
                    if v is not None and not mine:
                        raise PermissionError
                    out.update({n: None} if v is not None else {})
        if out:
            self.keep(out)


POLICIES = ('Software\\Microsoft\\Windows\\CurrentVersion\\Policies', 'Software\\Policies')


def policy_key(name, i, machine):
    return PolicyKey(name, POLICIES[i], machine)


def policy_at(path):
    """the PolicyKey of a path in a registration file, or None"""
    hive, _, rest = shown_path(path).partition('\\')
    if hive in ('HKEY_CURRENT_USER', 'HKEY_LOCAL_MACHINE') and any((rest + '\\').lower().startswith(p.lower() + '\\') for p in POLICIES):
        k = PolicyKey(rest.rsplit('\\', 1)[-1], rest, hive == 'HKEY_LOCAL_MACHINE')
        return k if any(x == k.where or x.startswith(k.where + '\\') for x in k.all) else None
    return None


class RunKey(Key):
    """Programs that start with this user's session (~/.config/autostart), as the Run key lists them"""
    DIR = os.path.join(GLib.get_user_config_dir(), 'autostart')
    LINE = 'X-Windows-Command'

    @classmethod
    def file_of(cls, name):
        """The file of the entry that is shown under this name"""
        for n in sorted(os.listdir(cls.DIR)) if os.path.isdir(cls.DIR) else []:
            if n.endswith('.desktop') and re.search(r'(?m)^Name=%s$' % re.escape(name), _read(os.path.join(cls.DIR, n))):
                return os.path.join(cls.DIR, n)
        return None

    def set_value(self, val, data):
        """A command as it is typed in Run"""
        fn = self.file_of(val.name) or os.path.join(self.DIR, 'run-%s.desktop' % hashlib.sha1(val.name.lower().encode()).hexdigest()[:10])
        if not isinstance(data, str) or not data.strip() or re.search('[\0-\x1f]', val.name + data) or not val.name:
            raise PermissionError
        word = re.sub(r'(["`$\\])', r'\\\1', 'start "" ' + data).replace('\\', '\\\\').replace('%', '%%')
        os.makedirs(self.DIR, exist_ok=True)
        with open(fn + '.new', 'w', encoding='utf-8') as f:
            f.write('[Desktop Entry]\nType=Application\nName=%s\nExec=/usr/local/lib/paneless/cmd/cmdlang /d /c "%s"\n%s=%s\n' % (
                val.name, word, self.LINE, data.replace('\\', '\\\\')))
        os.replace(fn + '.new', fn)

    def reset_value(self, val):
        fn = self.file_of(val.name)
        if fn is None:
            raise PermissionError
        if os.path.exists(os.path.join('/etc/xdg/autostart', os.path.basename(fn))):        # else the computer's own entry would run again
            with open(fn, 'w') as f:
                f.write('[Desktop Entry]\nType=Application\nHidden=true\n')
        else:
            os.unlink(fn)

    def rename_value(self, val, name):
        fn = self.file_of(val.name)
        if fn is None or re.search('[\0-\x1f]', name) or not name:
            raise PermissionError
        with open(fn, encoding='utf-8') as f:
            text = f.read()
        with open(fn + '.new', 'w', encoding='utf-8') as f:
            f.write(re.sub(r'(?m)^Name(\[.*\])?=.*\n', lambda m: '' if m.group(1) else 'Name=%s\n' % name, text))
        os.replace(fn + '.new', fn)

    def load_values(self):
        import procnames
        out, d = [], self.DIR
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            kf = GLib.KeyFile()
            try:
                kf.load_from_file(os.path.join(d, n), GLib.KeyFileFlags.NONE)
                name, line = kf.get_string('Desktop Entry', 'Name'), kf.get_string('Desktop Entry', 'Exec')
                if self.LINE in kf.get_keys('Desktop Entry')[0]:
                    out.append(sz(name, kf.get_string('Desktop Entry', self.LINE)))
                    continue
                hidden = kf.has_group('Desktop Entry') and 'Hidden' in kf.get_keys('Desktop Entry')[0] and kf.get_boolean('Desktop Entry', 'Hidden')
            except GLib.Error:
                continue
            if not hidden and 'paneless' not in (n + line).lower():
                out.append(sz(name, procnames.program(line, False)))
        return out


def hkcu():
    return Key('HKEY_CURRENT_USER', [
        Key('AppEvents'), Key('Console'), control_panel(),
        EnvKey('Environment'),
        Key('Identities'), Key('Keyboard Layout'), Key('Printers'),
        Key('Software', [Key('Classes'), Key('Microsoft', [Key('Windows', [Key('CurrentVersion', [
            Key('Explorer'), policy_key('Policies', 0, False), RunKey('Run')])])]), policy_key('Policies', 1, False)]),
        Key('UNICODE Program Groups')])


class IntlKey(Key):
    """Regional Options: what is chosen there"""

    def load_values(self):
        import paneless_region
        r = paneless_region.get()
        out = [sz(n, r[k]) for n, k in (('iCountry', 'icountry'), ('iCurrDigits', 'cdig'), ('iDigits', 'digits'), ('iLZero', 'lzero'), ('iMeasure', 'measure'),
                                        ('iNegNumber', 'negnum'), ('s1159', 'am'), ('s2359', 'pm'), ('sCurrency', 'cur'), ('sDate', 'dsep'),
                                        ('sDecimal', 'dec'), ('sGrouping', 'grp'), ('sList', 'list'), ('sLongDate', 'ldate'), ('sShortDate', 'sdate'),
                                        ('sThousand', 'tho'), ('sTime', 'tsep'), ('sTimeFormat', 'time')) if isinstance(r.get(k), str)]
        if paneless_region.name() == 'en_US':
            out += [sz('Locale', '00000409'), sz('sCountry', 'United States'), sz('sLanguage', 'ENU')]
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


def sealed(*args):
    k = Key(*args)
    k.sealed = True
    return k


def hklm_hardware():
    dmi = '/sys/class/dmi/id/'
    system = Key('System', [CPUKey(), Key('FloatingPointProcessor'), Key('MultifunctionAdapter')],
                 values=[sz('Identifier', 'AT/AT COMPATIBLE'),
                         sz('SystemBiosDate', _read(dmi + 'bios_date')),
                         Value('SystemBiosVersion', 'REG_MULTI_SZ',
                               [_read(dmi + 'bios_vendor'), _read(dmi + 'bios_version')], 'as'),
                         sz('SystemManufacturer', _read(dmi + 'sys_vendor')),
                         sz('SystemProductName', _read(dmi + 'product_name'))])
    return sealed('HARDWARE', [Key('ACPI'), Key('DESCRIPTION', [system]), Key('DEVICEMAP'),
                            Key('RESOURCEMAP')])


def hklm_software():
    try:
        owner = pwd.getpwuid(os.getuid()).pw_gecos.split(',')[0] or pwd.getpwuid(
            os.getuid()).pw_name
    except KeyError:
        owner = ''
    cv = Key('CurrentVersion', [Key('Winlogon', values=[sz('Shell', 'explorer.exe')])], values=[
        sz('CSDVersion', paneless_release.service_pack()), sz('CurrentBuildNumber', '2195'),
        sz('CurrentType', 'Uniprocessor Free'), sz('CurrentVersion', '5.0'),
        sz('ProductName', 'Microsoft Windows 2000'), sz('RegisteredOrganization', ''),
        sz('RegisteredOwner', owner), sz('SystemRoot', 'C:\\WINNT')])
    return Key('SOFTWARE', [
        ClassesAlias(), ClientsKey(),
        Key('Microsoft', [Key('Windows', [Key('CurrentVersion', [policy_key('Policies', 0, True)])]),
                          Key('Windows NT', [cv])]),
        Key('ODBC', [IniKey('ODBC.INI', '/etc/odbc.ini'),
                     IniKey('ODBCINST.INI', '/etc/odbcinst.ini')]),
        policy_key('Policies', 1, True),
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
    sealed = True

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
    return Key('HKEY_LOCAL_MACHINE', [hklm_hardware(), sealed('SAM', [Key('SAM')]), sealed('SECURITY'),
                                      hklm_software(), hklm_system()])


# ---- HKCR
_types = []


def filetypes():
    """The file types of ASSOC and FTYPE (cmd/winnet): one table for the Command Prompt and for the registry"""
    if not _types:
        ld = importlib.machinery.SourceFileLoader('winnet', os.environ.get('PANELESS_WINNET', '/usr/local/lib/paneless/cmd/winnet'))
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


def user_sid():
    return 'S-1-5-21-1004336348-1177238915-682003330-%d' % os.getuid()


class Both(Key):
    """A key of the system's part (`own`, or None) and the same key of the Windows programs' registry (`places`, the first one counts)"""
    HIDDEN = ('software\\wine',)

    def __init__(self, name, own, places):
        super().__init__(name)
        self.own, self.places = own, places

    @property
    def writable(self):
        return True

    def nodes(self):
        return [(p, n) for p, n in ((p, hives.find(p)) for p in self.places) if n is not None]

    def load_subkeys(self):
        own = {k.name.lower(): k for k in (self.own.subkeys() if self.own else [])}
        names = {low: k.name for low, k in own.items()}
        for p, n in self.nodes():
            for low, k in n.kids.items():
                if (p.partition('\\')[2] + '\\' + low).lower().lstrip('\\') not in self.HIDDEN:
                    names.setdefault(low, k.name)
        return [own[low] if low in own and own[low].sealed else self.child(name, own.get(low)) for low, name in names.items()]

    def child(self, name, own=None):
        own = own or (self.own.at(name) if isinstance(self.own, PolicyKey) else None)
        k = (BothRun if isinstance(own, RunKey) else Both)(name, own, [p + '\\' + name for p in self.places])
        k.parent = self
        return k

    def load_values(self):
        out = {v.name.lower(): v for v in (self.own.values() if self.own else [])}
        self.system = set(out)                                  # these belong to the system
        for _p, n in self.nodes():
            for low, (name, kind, data) in n.vals.items():
                out.setdefault(low, Value(name, kind, data))
        return list(out.values())

    def ours(self, val):
        self.values()
        return val.name.lower() in self.system

    def invalidate(self):
        self._vals = None
        if self.own:
            self.own.invalidate()

    def place(self, name=None):
        """Where a value is, or where a new one goes"""
        there = self.nodes()
        for p, n in there:
            if name is not None and name.lower() in n.vals:
                return p
        return there[0][0] if there else self.places[-1]

    def put(self, *vals):
        write([(self.place(vals[0][0]), True, list(vals))])
        self.invalidate()

    def set_value(self, val, data):
        if self.ours(val):
            self.own.set_value(val, data)
        elif isinstance(self.own, EnvKey) and self.own.takes(val.name, data):
            self.own.set_value(val, data)                       # a new variable, now that it has a value
            self.put((val.name, None, None))
        elif self.policy(val.name):
            self.own.set_value(val, data)                       # a policy, now that it has a value
            self.put((val.name, None, None))
        else:
            self.put((val.name, val.type, data))
        self.invalidate()

    def policy(self, name):
        """does a value of this name belong to Group Policy?"""
        return isinstance(self.own, PolicyKey) and (None in self.own.takes or name.lower() in self.own.takes)

    def reset_value(self, val):
        if self.ours(val):
            self.own.reset_value(val)
        else:
            self.put((val.name, None, None))
        self.invalidate()

    def add_value(self, val):
        self.put((val.name, val.type, val.data))

    def rename_value(self, val, name):
        if self.ours(val):
            self.own.rename_value(val, name)
        elif val.data and self.policy(name):                    # still 0 or empty: it becomes a policy when it is given a value
            self.own.set_value(sz(name, ''), val.data)
            self.put((val.name, None, None))
        else:
            self.put((val.name, None, None), (name, val.type, val.data))
        self.invalidate()

    def add_key(self, name):
        write([(self.place() + '\\' + name, True, [])])
        k = self.child(name)
        self.subkeys().append(k)
        return k

    def remove(self):
        if self.own and not (isinstance(self.own, PolicyKey) and self.own.takes) or self.parent is None:
            raise PermissionError
        if self.own:
            self.own.clear()
        write([(p, False, []) for p, _n in self.nodes()])
        self.parent.subkeys().remove(self)

    def rename(self, name):
        if self.own or self.parent is None:
            raise PermissionError
        ops = []
        for p, n in self.nodes():
            new = p.rsplit('\\', 1)[0] + '\\' + name
            ops += ([] if new.lower() == p.lower() else hives.copy(n, new)) + [(p, False, [])]
            if new.lower() == p.lower():                        # only the size of the letters changes
                ops += hives.copy(n, new)
        write(ops)
        self.name, self.places = name, [p.rsplit('\\', 1)[0] + '\\' + name for p in self.places]
        self._sub = None


class BothRun(Both):
    """HKEY_CURRENT_USER's Run: programs for Windows in the Windows programs' own list, all others in the session's"""

    def set_value(self, val, data):
        ours, theirs = self.ours(val), isinstance(data, str) and (not data.strip() or hives.windows_program(data))
        if ours and theirs:
            self.own.reset_value(val)
        if theirs or not isinstance(data, str):
            self.put((val.name, val.type, data))
        else:
            self.own.set_value(val, data)
            if not ours:
                self.put((val.name, None, None))
        self.invalidate()


def write(ops):
    """hives.write() beside the window, which shows the hourglass and takes no clicks meanwhile"""
    if not Gtk.main_level():
        return hives.write(ops)
    loop, wrong = GLib.MainLoop(), []

    def work():
        try:
            hives.write(ops)
        except Exception as e:                                  # noqa: BLE001: given on below
            wrong.append(e)
        GLib.idle_add(loop.quit)
    shut, tops = Gtk.Invisible(), [w.get_window() for w in Gtk.Window.list_toplevels() if w.get_window() and w.get_visible()]
    shut.show()
    shut.grab_add()
    for w in tops:
        w.set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), 'wait'))
    threading.Thread(target=work, daemon=True).start()
    loop.run()
    for w in tops:
        w.set_cursor(None)
    shut.grab_remove()
    shut.destroy()
    if wrong:
        raise OSError(str(wrong[0]))


def shown_path(path):
    """The place of a key in the Windows programs' registry, for the names that are only another way to it"""
    hive, _, rest = path.partition('\\')
    hive, rest = hive.upper(), '\\' + rest if rest else ''
    if hive == 'HKEY_CLASSES_ROOT':
        return 'HKEY_LOCAL_MACHINE\\Software\\Classes' + rest
    if hive == 'HKEY_USERS' and rest[1:].lower().split('\\')[0] == user_sid().lower():
        return 'HKEY_CURRENT_USER' + rest[1 + len(user_sid()):]
    if hive == 'HKEY_CURRENT_CONFIG':
        return 'HKEY_LOCAL_MACHINE\\System\\CurrentControlSet\\Hardware Profiles\\Current' + rest
    return hive + rest


def build_root():
    cu, lm = 'HKEY_CURRENT_USER', 'HKEY_LOCAL_MACHINE'
    user = Both(user_sid(), hkcu(), [cu])
    return Key('My Computer', [
        Both('HKEY_CLASSES_ROOT', HKCR(), [cu + '\\Software\\Classes', lm + '\\Software\\Classes']), Both(cu, hkcu(), [cu]), Both(lm, hklm(), [lm]),
        Key('HKEY_USERS', [sealed('.DEFAULT', [Key('Control Panel'), Key('Software')]), user]),
        Both('HKEY_CURRENT_CONFIG', Key('HKEY_CURRENT_CONFIG', [Key('Software'), Key('System')]), [shown_path('HKEY_CURRENT_CONFIG')])])


# ------------------------------------------------------------------ registration files
def export_ops(key, out, depth=0, limit=60):
    out.append((key.path().split('\\', 1)[-1], True, [(v.name, v.type, v.data) for v in key.values() if v.data is not None or v.type == 'REG_DWORD']))
    if depth < limit:
        for k in key.subkeys():
            export_ops(k, out, depth + 1, limit)
    return out


def export_text(keys, narrow=False):
    ops = []
    for k in keys:
        export_ops(k, ops)
    return hives.script(ops, narrow)


def save_file(fn, keys, narrow=False):
    text = export_text(keys, narrow)
    with open(fn, 'wb') as f:
        f.write(text.encode('cp1252', 'replace') if narrow else b'\xff\xfe' + text.encode('utf-16-le', 'surrogatepass'))


def enter(ops, root):
    """The information of a registration file into the registry -> how much of it could not be written"""
    failed, left, given = 0, [], {}
    for path, wanted, vals in ops:
        pol = policy_at(path)
        if pol is not None and wanted:
            free = []
            for name, kind, data in vals:
                try:
                    if name.lower() not in pol.takes and None not in pol.takes:
                        free.append((name, kind, data))
                    elif None in pol.takes:                     # the values of a list, one after the other
                        n = pol.takes[None][0]
                        given.setdefault(pol.machine, (pol, {}))[1].setdefault(n, []).extend([data] if data else [])
                    else:
                        given.setdefault(pol.machine, (pol, {}))[1].update(pol.given(name, data if kind is not None else None))
                except (PermissionError, ValueError):
                    failed += 1
            vals = free
        k = root
        for part in path.split('\\'):
            k = next((s for s in k.subkeys() if s.name.lower() == part.lower()), None) if k else None
        own = k.own if isinstance(k, Both) else k
        if not wanted:
            if isinstance(own, PolicyKey) and own.takes:
                try:
                    own.clear()
                    own = None
                except PermissionError:
                    pass
            failed += own is not None
            if own is None:
                left.append((shown_path(path), False, []))
            continue
        rest = []
        for name, kind, data in vals:
            mine = {v.name.lower(): v for v in own.values()}.get(name.lower()) if own else None
            try:
                if mine is not None and kind is None:
                    own.reset_value(mine)
                elif mine is not None:
                    own.set_value(mine, data)
                elif isinstance(k, BothRun) and kind in ('REG_SZ', 'REG_EXPAND_SZ') and data.strip() and not hives.windows_program(data):
                    own.set_value(sz(name, data), data)
                elif isinstance(own, EnvKey) and kind in ('REG_SZ', 'REG_EXPAND_SZ') and own.takes(name, data):
                    own.set_value(sz(name, data), data)
                else:
                    rest.append((name, kind, data))
            except Exception:                                   # noqa: BLE001: the system's own; the Windows programs still get it
                failed += 1
                if kind is not None:
                    rest.append((name, kind, data))
        if own is not None:
            own.invalidate()
        if rest or own is None:
            left.append((shown_path(path), True, rest))
    for pol, values in given.values():                          # one question for the password, however many there are
        try:
            pol.keep({n: v if v != [] else None for n, v in values.items()})
        except PermissionError:
            failed += len(values)
    if left:
        try:
            write(left)
        except OSError:
            failed += len(left)
    return failed


# ------------------------------------------------------------------ edit dialogs: regedit.exe 102, 111 and 103
class Hex(Gtk.DrawingArea):
    """The field for bytes of "Edit Binary Value": place, eight bytes, the same as letters. Typing puts new bytes in, as in Windows."""
    ROW = 8

    def __init__(self, data):
        super().__init__(can_focus=True, hexpand=True, vexpand=True)
        self.data, self.at, self.low, self.text, self.mark = bytearray(data), 0, False, False, None      # low: the second digit is next
        self.adj = Gtk.Adjustment(value=0, lower=0, step_increment=1)
        self.adj.connect('value-changed', lambda *_: self.queue_draw())
        self.set_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.lo = self.create_pango_layout('0')
        self.lo.set_font_description(Pango.FontDescription('Courier New 9'))
        self.cw, self.ch = self.lo.get_pixel_size()
        self.connect('draw', self._draw)
        self.connect('key-press-event', self._key)
        self.connect('button-press-event', self._press)
        self.connect('motion-notify-event', self._move)
        self.connect('scroll-event', self._wheel)
        self.connect('size-allocate', lambda *_: self._range())
        self.connect('focus-in-event', lambda *_: self.queue_draw())
        self.connect('focus-out-event', lambda *_: self.queue_draw())
        self.get_accessible().set_name('Value data')

    def rows(self):
        return max(1, self.get_allocated_height() // self.ch)

    def _range(self):
        n = len(self.data) // self.ROW + 1
        self.adj.configure(min(self.adj.get_value(), max(0, n - self.rows())), 0, max(n, self.rows()), 1, self.rows(), self.rows())

    def show(self):
        self._range()
        r, v = self.at // self.ROW, int(self.adj.get_value())
        self.adj.set_value(r if r < v else r - self.rows() + 1 if r >= v + self.rows() else v)
        self.queue_draw()

    def x_of(self, col, text):
        return 4 + self.cw * (32 + col if text else 7 + 3 * col)

    def sel(self):
        return (self.at, self.at) if self.mark is None else (min(self.at, self.mark), max(self.at, self.mark))

    def _draw(self, _w, cr):
        paneless_scheme.paint(cr, "Window")
        cr.paint()
        a, b = self.sel()
        focus = self.has_focus()

        def put(x, y, s, on=False):
            if on:
                paneless_scheme.paint(cr, 'Hilight' if focus else 'ButtonFace')
                cr.rectangle(x, y, self.cw * len(s), self.ch)
                cr.fill()
            paneless_scheme.paint(cr, 'HilightText' if on and focus else 'ButtonText' if on else 'WindowText')
            cr.move_to(x, y)
            self.lo.set_text(s, -1)
            PangoCairo.show_layout(cr, self.lo)
        first = int(self.adj.get_value())
        for i in range(self.rows() + 1):
            o = (first + i) * self.ROW
            if o > len(self.data):
                break
            y = 2 + i * self.ch
            put(4, y, '%04X' % o)
            for c, v in enumerate(self.data[o:o + self.ROW]):
                on = a <= o + c < b
                put(self.x_of(c, False), y, '%02X' % v, on)
                put(self.x_of(c, True), y, chr(v) if 32 <= v < 127 or v > 160 else '.', on)
            if focus and a == b and o <= self.at < o + self.ROW:
                paneless_scheme.paint(cr, "WindowText")
                cr.rectangle(self.x_of(self.at - o, self.text) + (self.cw if self.low and not self.text else 0), y, 1, self.ch)
                cr.fill()

    def _hit(self, x, y):
        row = int(self.adj.get_value()) + max(0, int((y - 2) // self.ch))
        text = x >= self.x_of(0, True) - self.cw // 2
        col = (x - self.x_of(0, text)) / (self.cw if text else 3 * self.cw)
        return min(len(self.data), row * self.ROW + max(0, min(self.ROW - (1 if text else 0), int(col + (.5 if text else .3))))), text

    def _press(self, _w, ev):
        self.grab_focus()
        if ev.button == 1:
            self.at, self.text = self._hit(ev.x, ev.y)
            self.mark, self.low = None, False
            self.start = self.at
            self.show()
        return True

    def _move(self, _w, ev):
        self.at, _t = self._hit(ev.x, ev.y)
        self.mark = self.start if self.at != self.start else None
        self.show()

    def _wheel(self, _w, ev):
        self.adj.set_value(self.adj.get_value() + (-3 if ev.direction == Gdk.ScrollDirection.UP else 3))
        return True

    def _drop(self):
        """Take the marked bytes away"""
        a, b = self.sel()
        del self.data[a:b]
        self.at, self.mark = a, None
        return b > a

    def _key(self, _w, ev):
        k, shift, ctrl = ev.keyval, ev.state & Gdk.ModifierType.SHIFT_MASK, ev.state & Gdk.ModifierType.CONTROL_MASK
        step = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -self.ROW, Gdk.KEY_Down: self.ROW, Gdk.KEY_Page_Up: -self.ROW * self.rows(),
                Gdk.KEY_Page_Down: self.ROW * self.rows(), Gdk.KEY_Home: -(self.at % self.ROW), Gdk.KEY_End: self.ROW - 1 - self.at % self.ROW}.get(k)
        if step is not None:
            if ctrl and k in (Gdk.KEY_Home, Gdk.KEY_End):
                step = -self.at if k == Gdk.KEY_Home else len(self.data)
            if shift and self.mark is None:
                self.mark = self.at
            if not shift:
                self.mark = None
            n = self.at + step
            self.at, self.low = n if 0 <= n <= len(self.data) else (self.at if abs(step) > 1 and k in (Gdk.KEY_Up, Gdk.KEY_Down) else max(0, min(len(self.data), n))), False
        elif ctrl and k in (Gdk.KEY_a, Gdk.KEY_A):
            self.mark, self.at, self.low = 0, len(self.data), False
        elif ctrl and k in (Gdk.KEY_c, Gdk.KEY_C, Gdk.KEY_x, Gdk.KEY_X):
            a, b = self.sel()
            if b > a:
                __import__('paneless_clip').copy(' '.join('%02X' % v for v in self.data[a:b]))
                if k in (Gdk.KEY_x, Gdk.KEY_X):
                    self._drop()
        elif ctrl and k in (Gdk.KEY_v, Gdk.KEY_V):
            t = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() or ''
            if re.fullmatch(r'(?:[0-9A-Fa-f]{2}\s*)+', t):
                self._drop()
                new = bytes.fromhex(''.join(t.split()))
                self.data[self.at:self.at] = new
                self.at += len(new)
        elif k in (Gdk.KEY_BackSpace, Gdk.KEY_Delete):
            if not self._drop():
                if k == Gdk.KEY_BackSpace and self.at and not self.low:
                    self.at -= 1
                del self.data[self.at:self.at + 1]
            self.low = False
        else:
            u = Gdk.keyval_to_unicode(k)
            if ctrl or ev.state & Gdk.ModifierType.MOD1_MASK or not 32 <= u < 256:
                return False
            if self.text:
                self._drop()
                self.data.insert(self.at, u)
                self.at += 1
            else:
                if chr(u) not in '0123456789abcdefABCDEF':
                    self.error_bell()
                    return True
                self._drop()
                if self.low:
                    self.data[self.at] = self.data[self.at] & 0xf0 | int(chr(u), 16)
                    self.at += 1
                else:
                    self.data.insert(self.at, int(chr(u), 16) << 4)
                self.low = not self.low
        self.show()
        return True


def edit_value(parent, val):
    """The original's window for this kind of value -> the new data, or None"""
    import tpl
    if val.type in ('REG_SZ', 'REG_EXPAND_SZ'):
        d = tpl.dlg(parent, 'regedit', 102)
        d.page.text(1000, val.name or '(Default)')
        e = d.page.w[1001]
        e.set_text(val.data or '')
        d.show_all()
        e.grab_focus()
        out = e.get_text() if d.run() == tpl.OK else None
        d.destroy()
        return out
    if val.type in ('REG_DWORD', 'REG_QWORD'):
        d = tpl.dlg(parent, 'regedit', 111)
        g = d.page
        g.text(1000, val.name or '(Default)')
        e, top = g.w[1001], 0xffffffff if val.type == 'REG_DWORD' else (1 << 64) - 1
        e.set_text('%x' % ((val.data or 0) & top))
        g.check(HEXA, True)

        def number(base):
            try:
                return min(int(e.get_text() or '0', base), top)
            except ValueError:
                return 0

        def typed(ed, new, _n, _p):
            if not re.fullmatch('[0-9a-fA-F]*' if g.check(HEXA) else '[0-9]*', new) or \
                    len(ed.get_text()) - (len(ed.get_chars(*ed.get_selection_bounds())) if ed.get_selection_bounds() else 0) + len(new) > (len('%x' % top) if g.check(HEXA) else len(str(top))):
                ed.stop_emission_by_name('insert-text')
                ed.error_bell()
        e.connect('insert-text', typed)
        g.w[HEXA].connect('toggled', lambda w: e.set_text(('%x' if w.get_active() else '%d') % number(10 if w.get_active() else 16)))
        d.show_all()
        e.grab_focus()
        out = number(16 if g.check(HEXA) else 10) if d.run() == tpl.OK else None
        d.destroy()
        return out
    raw = val.data if isinstance(val.data, (bytes, bytearray)) else hives.to_bytes(val.type, val.data)

    def field(_c):
        f = Gtk.Frame(shadow_type=Gtk.ShadowType.IN)
        box = Gtk.Box()
        box.pack_start(hexes, True, True, 0)
        box.pack_start(Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=hexes.adj), False, False, 0)
        f.add(box)
        return f
    hexes = Hex(raw)
    d = tpl.dlg(parent, 'regedit', 103, custom={1001: field})
    d.page.text(1000, val.name or '(Default)')
    d.show_all()
    hexes.grab_focus()
    out = bytes(hexes.data) if d.run() == tpl.OK else None
    d.destroy()
    return out if out is None or val.type != 'REG_MULTI_SZ' else hives.of_bytes(7, out)[1]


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
        self.key_cell = w2klist.tree(self.tree)
        self.tree.connect('test-expand-row', self._expand)
        self.tree.get_selection().connect('changed', self._tree_sel)
        self.tree.connect('button-press-event', self._tree_button)
        import treekeys
        treekeys.attach(self.tree)
        self.key_col = self.tree.get_column(0)
        self.key_cell.connect('edited', self._key_named)
        self.key_cell.connect('editing-canceled', self._named_done)

        self.vstore = Gtk.ListStore(object, str, str, str, object)
        self.vlist = Gtk.TreeView(model=self.vstore)
        for i, (t, w) in enumerate((('Name', 100), ('Type', 98), ('Data', 300))):
            c = Gtk.TreeViewColumn(t)
            c.set_resizable(True)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            r = w2klist.Cell(first=i == 0)
            c.pack_start(r, True)
            if i == 0:
                c.set_cell_data_func(r, self._first, None)
                r.connect('edited', self._value_named)
                r.connect('editing-canceled', self._named_done)
                self.name_col, self.name_cell = c, r
            else:
                c.add_attribute(r, 'text', i + 1)
            self.vlist.append_column(c)
        self.vlist.append_column(Gtk.TreeViewColumn(''))
        w2klist.dress(self.vlist, flat=True)
        self.vlist.w2k_full = False                             # only the name is marked, as in the original
        self.vlist.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.vlist.connect('row-activated', lambda *_: self.modify())
        self.vlist.connect('button-press-event', self._val_button)

        paned = Gtk.Paned()
        lsw = w2kui.white_scroller(self.tree)
        lsw.set_shadow_type(Gtk.ShadowType.IN)
        rsw = w2kui.white_scroller(self.vlist)
        rsw.set_shadow_type(Gtk.ShadowType.IN)
        w2klist.full_height(rsw)
        paned.pack1(lsw, False, False)
        paned.pack2(rsw, True, False)
        paned.set_position(246)
        paned.set_margin_top(2)
        paned.get_style_context().add_class('w2k-console-body')
        paned.get_style_context().add_class('w2k-split4')
        vb.pack_start(paned, True, True, 0)
        self.status = w2kui.StatusBar((0,), grip=True)
        vb.pack_start(self.status, False, False, 0)

        it = self._add(None, self.root)
        self.tree.expand_row(self.tstore.get_path(it), False)
        self.tree.get_selection().select_iter(it)
        self.connect('key-press-event', self._key)

    @staticmethod
    def _first(_c, cell, model, it, _d):
        cell.picture = model[it][0]
        cell.set_property('text', model[it][1] or '')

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

    def show_values(self, select=None, last=False):
        """last: the value `select` is new and stands at the end, as in Windows"""
        self.vstore.clear()
        key = self.key
        vals = key.values()
        if key is not self.root and not any(v.name == '' for v in vals):
            self.vstore.append([w2kicons.surface('reg-sz'), '(Default)', 'REG_SZ', NOT_SET, Value('', 'REG_SZ', None)])
        order = self._in_order(vals)
        if last:
            order.sort(key=lambda v: v.name == select)
        for v in order:
            icon = 'reg-sz' if v.type in PLAIN else 'reg-bin'
            self.vstore.append([w2kicons.surface(icon), v.name or '(Default)', v.type,
                                v.display(), v])
        for row in self.vstore if select is not None else ():
            if row[4].name == select:
                self.vlist.set_cursor(row.path)

    def _tree_button(self, tv, ev):
        if ev.button == 3:
            tv.grab_focus()
            pi = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if pi:
                tv.set_cursor(pi[0])
            m, it = self.tree.get_selection().get_selected()
            path = m.get_path(it)
            opened = self.tree.row_expanded(path)
            menu, free = Gtk.Menu(), self._free_key()
            for label_, cb, sens in ((('Collapse', lambda: self.tree.collapse_row(path), True) if opened else ('Expand', self._expand_sel, m.iter_has_child(it))),
                                     ('_New', self._new_menu(), self.key is not self.root),
                                     ('_Find...', self.find, True), mmc_sep(),
                                     ('_Delete', self.delete_key, free), ('_Rename', self.rename_key, free),
                                     mmc_sep(), ('_Copy Key Name', self.copy_name, True)):
                menu.append(_item(label_, cb, sens))
            m = menu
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
            tv.grab_focus()
            pi = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if pi and not tv.get_selection().path_is_selected(pi[0]):
                tv.set_cursor(pi[0])
            vals = self._sel_vals() if pi else []
            m = Gtk.Menu()
            if not pi:
                tv.get_selection().unselect_all()
                m.append(_item('_New', self._new_menu(), self.key is not self.root))
            else:
                for label_, cb, sens in (('_Modify', self.modify, len(vals) == 1), mmc_sep(),
                                         ('_Delete', self.delete_value, True),
                                         ('_Rename', self.rename_value, len(vals) == 1 and bool(vals[0].name))):
                    m.append(_item(label_, cb, sens))
            m.show_all()
            m.popup_at_pointer(ev)
            return True
        return False

    def _sel_vals(self):
        m, rows = self.vlist.get_selection().get_selected_rows()
        return [m[p][4] for p in rows]

    def _sel_val(self):
        vals = self._sel_vals()
        return vals[0] if len(vals) == 1 else None

    def _free_key(self):
        """not My Computer and not one of the five below it"""
        return self.key is not self.root and self.key.parent is not self.root

    def _new_menu(self):
        m = Gtk.Menu()
        for label_, cb in (('_Key', self.new_key), (None, None), ('_String Value', lambda: self.new_value('REG_SZ', '')),
                           ('_Binary Value', lambda: self.new_value('REG_BINARY', b'')), ('_DWORD Value', lambda: self.new_value('REG_DWORD', 0))):
            m.append(_item(label_, cb))
        return m

    # editing
    def modify(self):
        v = self._sel_val()
        if v is None:
            return
        name, was = v.name or '(Default)', v.data
        new = edit_value(self, v)
        if new is None or new == was:
            return
        try:
            self.key.set_value(v, new)
        except Closed:
            pass
        except Exception:                                       # noqa: BLE001: whatever it was, it is not written
            w2kui.msgbox(self, "Cannot edit %s:  Error writing the value's new contents." % name, 'Error Editing Value', 'error')
        self.key.invalidate()
        self.show_values(v.name)

    def delete_value(self):
        vals = self._sel_vals()
        if not vals:
            return
        if w2kui.msgbox(self, 'Are you sure you want to delete %s?' % ('this value' if len(vals) == 1 else 'these values'), 'Confirm Value Delete',
                        'warning', ('_Yes', '_No')) != 0:
            return
        bad = False
        for v in vals:
            try:
                if v.data is None and not v.name:               # (value not set)
                    raise PermissionError
                self.key.reset_value(v)
            except Closed:
                break
            except Exception:                                   # noqa: BLE001
                bad = True
        self.key.invalidate()
        self.show_values()
        if bad:
            w2kui.msgbox(self, 'Unable to delete all specified values.', 'Error Deleting Values', 'error')

    def _free_name(self, start, names):
        low = {n.lower() for n in names}
        return next(start % n for n in range(1, 10000) if (start % n).lower() not in low)

    def new_value(self, kind, data):
        v = Value(self._free_name('New Value #%d', [x.name for x in self.key.values()]), kind, data)
        try:
            self.key.add_value(v)
        except Exception:                                       # noqa: BLE001
            w2kui.msgbox(self, 'Cannot create value: Error writing to the registry.', 'Error Creating Value', 'error')
            return
        self.show_values(v.name, last=True)
        self.rename_value()

    def rename_value(self):
        m, rows = self.vlist.get_selection().get_selected_rows()
        if len(rows) == 1 and m[rows[0]][4].name:
            self.vlist.grab_focus()
            self.name_cell.set_property('editable', True)
            GLib.idle_add(self.vlist.set_cursor_on_cell, rows[0], self.name_col, self.name_cell, True)

    def _named_done(self, cell):
        """The keyboard goes back to the tree or the list"""
        cell.set_property('editable', False)
        GLib.idle_add(lambda: (self.tree if cell is self.key_cell else self.vlist).grab_focus())

    def _value_named(self, cell, path, new):
        self._named_done(cell)
        v = self.vstore[path][4]
        if new == v.name:
            return
        err = None
        if not new:
            err = 'The specified value name is empty. Type another name and try again.'
        elif new.lower() != v.name.lower() and new.lower() in (x.name.lower() for x in self.key.values()):
            err = 'The specified value name already exists. Type another name and try again.'
        else:
            try:
                self.key.rename_value(v, new)
            except Closed:
                new = v.name
            except Exception:                                   # noqa: BLE001
                err = 'Error while renaming value.'
        if err:
            w2kui.msgbox(self, 'Cannot rename %s:  %s' % (v.name, err), 'Error Renaming Value', 'error')
        self.show_values(v.name if err else new)

    def _row_of(self, key):
        """The line of a key in the tree (its parent is open)"""
        def look(it):
            while it is not None:
                k = self.tstore[it][2]
                if k is key:
                    return it
                if k is not None and self.tstore.iter_has_child(it):
                    r = look(self.tstore.iter_children(it))
                    if r is not None:
                        return r
                it = self.tstore.iter_next(it)
            return None
        return look(self.tstore.get_iter_first())

    def new_key(self):
        up = self.key
        try:
            k = up.add_key(self._free_name('New Key #%d', [x.name for x in up.subkeys()]))
        except Exception:                                       # noqa: BLE001
            w2kui.msgbox(self, 'Cannot create key: Error while opening the key %s.' % up.name, 'Error Creating Key', 'error')
            return
        it = self._row_of(up)
        path = self.tstore.get_path(it)
        first = self.tstore.iter_children(it)
        if first is None or self.tstore[first][2] is not None:  # already read: the new one goes to the end, as in Windows
            self._add(it, k)
        self.tree.expand_row(path, False)
        self.tree.set_cursor(self.tstore.get_path(self._row_of(k)), None, False)
        self.rename_key()

    def rename_key(self):
        if self._free_key():
            m, it = self.tree.get_selection().get_selected()
            self.tree.grab_focus()
            self.key_cell.set_property('editable', True)
            GLib.idle_add(self.tree.set_cursor_on_cell, m.get_path(it), self.key_col, self.key_cell, True)

    def _key_named(self, cell, path, new):
        self._named_done(cell)
        k, old = self.tstore[path][2], self.tstore[path][1]
        if new == old:
            return
        if not new:
            err = 'The specified key name is empty. Type another name and try again.'
        elif '\\' in new:
            err = 'The specified key name contains illegal characters.'
        elif len(new) > 255:
            err = 'The specified key name is too long. Type a shorter name and try again.'
        elif any(s is not k and s.name.lower() == new.lower() for s in k.parent.subkeys()):
            err = 'The specified key name already exists. Type another name and try again.'
        else:
            try:
                k.rename(new)
                self.tstore[path][1] = new
                it = self.tstore.get_iter(path)                 # what is below it is read again
                self.tree.collapse_row(self.tstore.get_path(it))
                while self.tstore.iter_children(it) is not None:
                    self.tstore.remove(self.tstore.iter_children(it))
                if k.subkeys():
                    self.tstore.append(it, [None, '', None])
                self.status.set(0, k.path())
                return
            except Exception:                                   # noqa: BLE001
                err = 'Error while renaming key.'
        w2kui.msgbox(self, 'Cannot rename %s:  %s' % (old, err), 'Error Renaming Key', 'error')

    def delete_key(self):
        if not self._free_key():
            return
        k = self.key
        if w2kui.msgbox(self, 'Are you sure you want to delete this key?', 'Confirm Key Delete', 'warning', ('_Yes', '_No')) != 0:
            return
        try:
            k.remove()
        except Closed:
            return
        except Exception:                                       # noqa: BLE001
            w2kui.msgbox(self, 'Cannot delete %s:  Error while deleting key.' % k.name, 'Error Deleting Key', 'error')
            return
        it = self._row_of(k)
        self.tree.set_cursor(self.tstore.get_path(self.tstore.iter_parent(it)), None, False)
        self.tstore.remove(it)

    def _in_list(self):
        return self.get_focus() is self.vlist

    def delete(self):
        self.delete_value() if self._in_list() else self.delete_key()

    def rename(self):
        self.rename_value() if self._in_list() else self.rename_key()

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
        em = menu('_Edit', [('_Modify', self.modify, True),
                       None, ('_New', self._new_menu(), True), None, ('_Delete', self.delete, True, 'Delete'),
                       ('_Rename', self.rename, True), None,
                       ('_Copy Key Name', self.copy_name, True), None,
                       ('_Find...', self.find, True, '<Control>f'),
                       ('Find Ne_xt', self.find_next, True, 'F3')])
        entries = em.get_children()

        def on_edit(*_):
            inside, vals = self._in_list(), self._sel_vals()
            for mi in entries[:2]:                              # only over the list of values, as in Windows
                mi.set_visible(inside)
            entries[0].set_sensitive(len(vals) == 1)
            entries[2].set_sensitive(self.key is not self.root)
            entries[4].set_sensitive(bool(vals) if inside else self._free_key())
            entries[5].set_sensitive(len(vals) == 1 and bool(vals[0].name) if inside else self._free_key())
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
        self.fav_menu = menu('_Favorites', [])
        self._fill_favorites()
        menu('_Help', [('_Help Topics', self.help, True), None,
                       ('_About Registry Editor', self.about, True)])

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_F1:
            self.help()
            return True
        if ev.keyval == Gdk.KEY_F5:
            self.refresh()
            return True
        if isinstance(self.get_focus(), Gtk.Entry):             # a name is being typed
            return False
        if ev.keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
            self.delete()
            return True
        if ev.keyval == Gdk.KEY_F2:
            self.rename()
            return True
        if ev.keyval in (Gdk.KEY_Tab, Gdk.KEY_F6, Gdk.KEY_ISO_Left_Tab):
            (self.tree if self._in_list() else self.vlist).grab_focus()
            return True
        if ev.keyval == Gdk.KEY_F3:
            self.find_next()
            return True
        if ev.keyval == Gdk.KEY_f and ev.state & Gdk.ModifierType.CONTROL_MASK:
            self.find()
            return True
        return False

    def refresh(self):
        """Everything is read again; what is open stays open"""
        opened, here = [], self.key.path().split('\\')[1:]
        self.tree.map_expanded_rows(lambda _t, p: opened.append(self.tstore[p][2].path().split('\\')[1:]))
        hives.forget()
        self.root = build_root()
        self.tstore.clear()
        it = self._add(None, self.root)
        self.tree.expand_row(self.tstore.get_path(it), False)

        def row(path):
            it = self.tstore.get_iter_first()
            for part in path:
                self.tree.expand_row(self.tstore.get_path(it), False)
                c = self.tstore.iter_children(it)
                while c is not None and (self.tstore[c][2] is None or self.tstore[c][1].lower() != part.lower()):
                    c = self.tstore.iter_next(c)
                if c is None:
                    return it
                it = c
            return it
        for path in sorted(opened, key=len):
            self.tree.expand_row(self.tstore.get_path(row(path)), False)
        p = self.tstore.get_path(row(here))
        self.tree.set_cursor(p, None, False)
        self.tree.scroll_to_cell(p, None, False, 0, 0)

    def copy_name(self):
        __import__('paneless_clip').copy(self.key.path().split('\\', 1)[-1])

    def help(self):
        try:
            subprocess.Popen(['paneless-help', 'regedit.htm'], start_new_session=True)
        except OSError:
            w2kui.msgbox(self, 'Help for this program is not installed.', 'Registry Editor', 'info')

    def about(self):
        try:
            subprocess.Popen(['winver', '--app', 'Registry Editor', '--icon', 'paneless-admin-regedit'], start_new_session=True)
        except OSError:
            w2kui.msgbox(self, 'Registry Editor\nVersion 5.0 (Build 2195: %s)' % paneless_release.service_pack(), 'About Registry Editor', 'info')

    # favorites: name -> path of a key, for this user
    FAV = os.path.join(GLib.get_user_config_dir(), 'paneless', 'regedit-favorites.json')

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
    def _files(self, *args):
        """The common dialog with this program's own fields -> (file, number of the kind, branch), or None"""
        sys.path.append('/usr/lib/paneless-accessories')
        from w2k import filetools
        xid = self.get_window().get_xid()
        out = filetools.run_modal([filetools.HELPER, '--parent', 'x11:%x' % xid, *args,
                                   '--filter-variant', "('Registration Files', [(0, '*.reg')])"] + (
            ['--filter-variant', "('Win9x/NT4 Registration Files (REGEDIT4)', [(0, '*.reg')])"] if '--branch' in args else []) + [
                '--filter-variant', "('All Files (*.*)', [(0, '*')])"])
        if not out or out[0] != 'OK':
            return None
        got = dict(ln.split(' ', 1) for ln in out[1:] if ' ' in ln)
        return got.get('PATH'), int(got.get('FILTER', 0)), got.get('CHOICE', '\t').partition('\t')[2]

    def export(self):
        """regedit.exe 37 and 100: which format, and all or one branch"""
        branch = '' if self.key is self.root else self.key.path().split('\\', 1)[-1]
        while True:
            r = self._files('--mode', 'save', '--title', 'Export Registry File', '--branch', branch)
            if r is None or not r[0]:
                return
            fn, kind, branch = r
            keys = [self.find_key(branch)] if branch else self.root.subkeys()
            if keys != [None]:
                break
            w2kui.msgbox(self, 'The selected branch does not exist. Make sure that the correct path is given.', 'Export Registry File', 'error')
        fn += '' if '.' in os.path.basename(fn) else '.reg'
        try:
            save_file(fn, keys, kind == 1)
        except OSError:
            w2kui.msgbox(self, 'Cannot export %s: Error writing the file. There may be a disk or file system error.' % shown_file(fn), 'Registry Editor', 'error')

    def import_(self):
        r = self._files('--mode', 'open', '--title', 'Import Registry File')
        if r and r[0]:
            import_file(self, r[0], self.root)
            self.refresh()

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
        """regedit.exe 106. As there, Find Next needs a text and something to look at, and the box keeps what was looked for last."""
        import tpl
        text, look, whole = getattr(self, 'query', None) or ('', (True, True, True), False)
        d = tpl.dlg(self, 'regedit', 106)
        g, what, parts = d.page, d.page.w[1150], (1152, 1153, 1154)
        what.set_max_length(255)
        what.set_text(text)
        for cid, on in zip(parts, look):
            g.check(cid, on)
        g.check(1151, whole)

        def ready(*_):
            g.sensitive(1, bool(what.get_text()) and any(g.check(c) for c in parts))
        what.connect('changed', ready)
        for cid in parts:
            g.w[cid].connect('toggled', ready)
        ready()
        d.show_all()
        ok = d.run() == tpl.OK and g.w[1].get_sensitive()
        if ok:
            self.query = what.get_text(), tuple(g.check(c) for c in parts), g.check(1151)
        d.destroy()
        if ok:
            self.find_next()

    @staticmethod
    def _in_order(vals):
        """The values of a key as the list shows them"""
        return sorted(vals, key=lambda v: (v.name != '', v.name.lower()))

    def find_next(self):
        """Goes on behind the selected value, or behind the selected key. regedit.exe 109 is on the screen meanwhile."""
        if not getattr(self, 'query', None):
            return self.find()
        if getattr(self, 'searching', False):
            return
        import tpl
        text, (keys, vals, data), whole = self.query
        t = text.lower()

        def hit(s):
            s = (s or '').lower()
            return s == t if whole else t in s

        def value(k, after=None):
            """The first value of a key that fits; after: behind this one"""
            order = self._in_order(k.values()) if vals or data else []
            if after in order:
                order = order[order.index(after) + 1:]
            return next((v for v in order if vals and hit(v.name) or data and hit(v.display())), None)

        stop = []
        d = tpl.dlg(self, 'regedit', 109)
        d.connect('response', lambda *_: stop.append(True))
        d.connect('delete-event', lambda *_: True)      # the search takes the box away
        d.page.connect_after('draw', lambda *_: seen.append(True) and False)
        d.show_all()
        self.searching, found, seen, late = True, None, [], time.monotonic() + .5
        try:
            while not seen and time.monotonic() < late:         # a short search takes the box away before it was ever painted
                Gtk.main_iteration_do(False)
            v = value(self.key, self._sel_val())
            if v is not None:
                found = self.key, v
            stack, on = [self.root], False
            while stack and not found and not stop:
                k = stack.pop()
                if on:
                    v = None if keys and hit(k.name) else value(k)
                    if v is not None or keys and hit(k.name):
                        found = k, v
                on = on or k is self.key
                stack.extend(reversed(k.subkeys()))
                while Gtk.events_pending():
                    Gtk.main_iteration()
        finally:
            self.searching = False
            d.destroy()
        if found:
            self.reveal(*found)
        elif not stop:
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
        self.tree.set_cursor(p, None, False)            # the arrow keys go on from here
        self.tree.scroll_to_cell(p, None, False, 0, 0)
        if val is None:
            self.tree.grab_focus()
        else:
            for row in self.vstore:
                if row[4] is val:
                    self.vlist.set_cursor(row.path)
                    self.vlist.grab_focus()


def mmc_sep():
    return None, None, False


def _item(label_, cb=None, sens=True, accel=None, group=None):
    if label_ is None:
        return Gtk.SeparatorMenuItem()
    mi = Gtk.MenuItem.new_with_mnemonic(label_)
    mi.set_sensitive(bool(sens and cb))
    if isinstance(cb, Gtk.Menu):
        mi.set_submenu(cb)
    elif cb:
        mi.connect('activate', lambda *_: cb())
    if accel:
        key, mod = Gtk.accelerator_parse(accel)
        lab = mi.get_child()
        if isinstance(lab, Gtk.AccelLabel):
            lab.set_accel(key, mod)
    return mi


def shown_file(fn):
    """C:\\home\\user\\x.reg"""
    try:
        sys.path.append('/usr/lib/paneless-explorer')
        import shellns
        return shellns.to_win(fn) or fn
    except Exception:                                            # noqa: BLE001: the name as it is
        return fn


def import_file(win, fn, root=None):
    """The information of a file into the registry, with the messages of regedit.exe. True if all of it is there now."""
    name, bad = shown_file(fn), None
    try:
        with open(fn, 'rb') as f:
            raw = f.read()
    except OSError:
        raw, bad = b'', 'Error opening the file. There may be a disk or file system error.'
    if not bad:
        try:
            if enter(hives.parse(raw), root or build_root()):
                bad = 'Not all data was successfully written to the registry.  Some keys are open by the system or other processes.'
        except ValueError:
            bad = 'The specified file is not a registry script. You can import only registry files.'
    if win is not False:
        if bad:
            w2kui.msgbox(win, 'Cannot import %s: %s' % (name, bad), 'Registry Editor', 'error')
        else:
            w2kui.msgbox(win, 'Information in %s has been successfully entered into the registry.' % name, 'Registry Editor', 'info')
    return not bad


def main(*args):
    """regedit [/s] FILE: add a file to the registry (/s: ask and say nothing); regedit /e FILE [KEY]: export"""
    quiet = export = False
    files = []
    for a in args:
        if a.lower() in ('/s', '-s'):
            quiet = True
        elif a.lower() in ('/e', '-e', '/ea'):
            export = True
        elif a.lower() not in ('/i', '/v', '/m'):               # /m: one more window, which is what always comes
            files.append(a)
    if not files and not export:
        win = RegEdit()
        win.connect('destroy', Gtk.main_quit)
        win.show_all()
        Gtk.main()
        return
    w2kui.init_css()
    if not files:
        w2kui.msgbox(None, 'Command line argument requires a filename and none was specified.', 'Registry Editor', 'error')
        sys.exit(1)
    if export:
        root = build_root()
        k = root
        for part in files[1].split('\\') if files[1:] else ():
            k = next((s for s in k.subkeys() if s.name.lower() == part.lower()), None) if k else None
        if k is None:
            quiet or w2kui.msgbox(None, 'The selected branch does not exist. Make sure that the correct path is given.', 'Registry Editor', 'error')
            sys.exit(1)
        try:
            save_file(files[0], root.subkeys() if k is root else [k])
        except OSError:
            quiet or w2kui.msgbox(None, 'Cannot export %s: Error writing the file. There may be a disk or file system error.' % shown_file(files[0]),
                                  'Registry Editor', 'error')
            sys.exit(1)
        return
    ok = True
    for fn in files:
        if not quiet and w2kui.msgbox(None, 'Are you sure you want to add the information in %s to the registry?' % shown_file(fn), 'Registry Editor',
                                      'question', ('_Yes', '_No')) != 0:
            continue
        ok = import_file(False if quiet else None, fn) and ok
    sys.exit(0 if ok else 1)
