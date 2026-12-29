"""systemd service inventory and control over D-Bus (Gio; no python3-dbus needed).

Mapping to Windows 2000 Services:
  Name, Service name and Description = svcnames.py (services.tsv); a program's own service: unit Description and unit id
  Status        = Started / Starting / Stopping / Paused (frozen cgroup) / blank
  Startup Type  = Automatic (enabled) / Manual (disabled, static, indirect) / Disabled (masked)
  Log On As     = LocalSystem, or .\\<User=> for units that run as another account
Control calls carry ALLOW_INTERACTIVE_AUTHORIZATION, so systemd's own polkit rules apply
(org.freedesktop.systemd1.manage-units / manage-unit-files) and the session's polkit
agent asks for the password.
"""
import os
import pwd
import re
import subprocess

from gi.repository import Gio, GLib

import svcnames

DEST = 'org.freedesktop.systemd1'
OPATH = '/org/freedesktop/systemd1'
MGR = 'org.freedesktop.systemd1.Manager'
UNIT = 'org.freedesktop.systemd1.Unit'
SVC = 'org.freedesktop.systemd1.Service'
PROPS = 'org.freedesktop.DBus.Properties'

_bus = None


def bus():
    global _bus
    if _bus is None:
        _bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    return _bus


def call(method, sig=None, args=None, path=OPATH, iface=MGR, interactive=False, timeout=-1):
    flags = Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION if interactive \
        else Gio.DBusCallFlags.NONE
    v = bus().call_sync(DEST, path, iface, method,
                        GLib.Variant(sig, args) if sig else None, None, flags, timeout, None)
    return v.unpack() if v is not None else None


def call_async(method, sig, args, done, path=OPATH, iface=MGR):
    """Interactive (polkit) async call; done(result_or_GLib.Error)."""
    def cb(src, res):
        try:
            v = src.call_finish(res)
            done(v.unpack() if v is not None else None)
        except GLib.Error as e:
            done(e)
    bus().call(DEST, path, iface, method, GLib.Variant(sig, args) if sig else None, None,
               Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 600000, None, cb)


STARTUP = {'enabled': 'Automatic', 'enabled-runtime': 'Automatic', 'linked': 'Automatic',
           'linked-runtime': 'Automatic', 'alias': 'Automatic',
           'masked': 'Disabled', 'masked-runtime': 'Disabled'}
STATUS = {'active': 'Started', 'reloading': 'Started', 'activating': 'Starting',
          'deactivating': 'Stopping', 'refreshing': 'Started'}


def parse_unit_file(path):
    """A few keys from a unit file (first ExecStart, Description, User, DynamicUser)."""
    res = {}
    try:
        with open(path, errors='replace') as f:
            for line in f:
                line = line.strip()
                if not line or line[0] in '#;[':
                    continue
                k, _, v = line.partition('=')
                k = k.strip()
                if k in ('Description', 'User', 'DynamicUser', 'Documentation') and k not in res:
                    res[k] = v.strip()
                elif k == 'ExecStart' and v.strip() and 'ExecStart' not in res:
                    res['ExecStart'] = v.strip().lstrip('-@:+!')
    except OSError:
        pass
    return res


# Steps of the start-up itself, which nobody can use from the Services window: left out while they do not run
BOOT_STEPS = ('breakpoint-', 'initrd-', 'dracut-', 'systemd-', 'rc-local', 'emergency', 'rescue', 'debug-shell', 'casper-md5check')
# The units of the package whose drivers "Uninterruptible Power Supply" (ment2k-ups) uses: blocked for good, so left out
UPS_PACKAGE = ('nut-', 'ups-monitor.', 'upsd.', 'upsmon.')
# The program a unit starts says nothing about the service itself when it is one of these
NO_WHATIS = {'bash', 'sh', 'dash', 'true', 'false', 'env', 'systemctl', 'python3', 'perl', 'test', 'echo'}


class Service:
    __slots__ = ('unit', 'name', 'display', 'description', 'status', 'startup', 'logon',
                 'path', 'file_state', 'active', 'sub', 'exec', 'load')

    def __init__(self, unit):
        self.unit = unit
        self.name = unit[:-len('.service')]
        self.display = self.name
        self.description = ''
        self.status = ''
        self.startup = 'Manual'
        self.logon = 'LocalSystem'
        self.path = ''
        self.file_state = ''
        self.active = 'inactive'
        self.sub = ''
        self.exec = ''
        self.load = ''


def _system_account(name):
    try:
        return pwd.getpwnam(name).pw_uid < 1000
    except KeyError:
        return True


def list_services(with_whatis=True):
    svcs = {}
    for (name, desc, load, active, sub, _f, _p, _j, _t, _jp) in call(
            'ListUnitsByPatterns', '(asas)', ([], ['*.service']))[0]:
        if load in ('not-found', 'bad-setting', 'error'):
            continue
        s = svcs.setdefault(name, Service(name))
        s.display = desc or s.name
        s.active, s.sub, s.load = active, sub, load
        s.status = STATUS.get(active, '')
    for path, state in call('ListUnitFilesByPatterns', '(asas)', ([], ['*.service']))[0]:
        name = os.path.basename(path)
        if state == 'alias' or name.endswith('@.service') and name not in svcs:
            continue
        s = svcs.setdefault(name, Service(name))
        s.path = path
        s.file_state = state
    for n in [n for n, s in svcs.items() if n.startswith(BOOT_STEPS) and s.active == 'inactive'
              and s.file_state not in ('enabled', 'masked')]:
        del svcs[n]
    for n in [n for n, s in svcs.items() if n.startswith(UPS_PACKAGE) and s.file_state == 'masked' and s.active == 'inactive']:
        del svcs[n]
    for s in svcs.values():
        if not s.file_state and '@' in s.unit:
            tmpl = re.sub(r'@[^.]*\.service$', '@.service', s.unit)
            for p in ('/etc/systemd/system/', '/usr/lib/systemd/system/', '/lib/systemd/system/'):
                if os.path.exists(p + tmpl):
                    s.path = p + tmpl
                    break
        info = parse_unit_file(s.path) if s.path else {}
        if s.display == s.name and info.get('Description'):
            s.display = info['Description']
        s.exec = info.get('ExecStart', '')
        user = info.get('User', '')
        if info.get('DynamicUser', '').lower() not in ('yes', 'true', '1') and user and user not in ('root', '0') and not _system_account(user):      # Windows 2000 has one account for the system's own services
            s.logon = '.\\%s' % user
        s.startup = STARTUP.get(s.file_state, 'Manual')
        if s.file_state == 'masked' or s.load == 'masked':
            s.startup = 'Disabled'
        known = svcnames.lookup(s.unit)
        if known:
            s.display, s.name, s.description = known
    if with_whatis:
        bins = {}
        for s in svcs.values():
            if s.exec:
                b = os.path.basename(s.exec.split()[0])
                if re.match(r'^[\w.+-]+$', b) and b not in NO_WHATIS:
                    bins.setdefault(b, []).append(s)
        if bins:
            try:
                out = subprocess.run(['whatis', '-l'] + sorted(bins), capture_output=True,
                                     text=True, timeout=10).stdout
            except (OSError, subprocess.SubprocessError):
                out = ''
            for line in out.splitlines():
                m = re.match(r'^(\S+) \((\d)\w*\)\s+- (.*)$', line)
                if m and m.group(1) in bins and m.group(2) in ('1', '8'):
                    d = m.group(3).strip()
                    d = d[:1].upper() + d[1:]
                    if not d.endswith('.'):
                        d += '.'
                    for s in bins[m.group(1)]:
                        if not s.description and not svcnames.lookup(s.unit):
                            s.description = d
    return sorted(svcs.values(), key=lambda s: s.display.lower())


def unit_props(unit):
    """LoadUnit + GetAll on the Unit and Service interfaces (what `systemctl show` does)."""
    path = call('LoadUnit', '(s)', (unit,))[0]
    props = call('GetAll', '(s)', (UNIT,), path=path, iface=PROPS)[0]
    try:
        props.update(call('GetAll', '(s)', (SVC,), path=path, iface=PROPS)[0])
    except GLib.Error:
        pass
    props['_path'] = path
    return props


def exec_line(props):
    for ex in props.get('ExecStart', []) or []:
        try:
            path, argv = ex[0], ex[1]
            return ' '.join([path] + list(argv[1:]))
        except (IndexError, TypeError):
            continue
    return ''


def status_of(props):
    if props.get('FreezerState') == 'frozen':
        return 'Paused'
    return STATUS.get(props.get('ActiveState', ''), 'Stopped')
