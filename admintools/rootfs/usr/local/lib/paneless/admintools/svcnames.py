"""What Windows 2000 calls the services of this computer: one table (/usr/share/paneless/services.tsv) for the Services window, the Event
Viewer, the Registry Editor, NET START and the password prompts. Only names and descriptions: the units keep their own."""
import os
import pwd
import re

TABLE = os.environ.get('PANELESS_SERVICES', '/usr/share/paneless/services.tsv')
_t = {}
_show = {}


def table():
    if not _t:
        try:
            with open(TABLE, encoding='utf-8') as f:
                for l in f:
                    p = l.rstrip('\n').split('\t')
                    if len(p) in (4, 5) and not l.startswith('#'):
                        _t[p[0].lower()] = tuple(p[1:4])
                        if len(p) == 5:
                            _show[p[0].lower()] = p[4]
        except OSError:
            pass
        _t.setdefault('', None)
    return _t


def lookup(unit):
    """(name, service name, what it does) of a unit, with or without .service; None when it is a program's own"""
    u = re.sub(r'\.service$', '', unit)
    t = table()
    r = t.get(u.lower())
    if r or '@' not in u:
        return r
    base, inst = u.split('@', 1)
    r = t.get(base.lower() + '@')
    if not r or not inst:
        return r
    if base in ('user', 'user-runtime-dir') and inst.isdigit():
        try:
            inst = pwd.getpwuid(int(inst)).pw_name
        except KeyError:
            pass
    inst = inst.replace('\\x2d', '-')
    return ('%s (%s)' % (r[0], inst), r[1] + '_' + inst, r[2])


# These three run in the session of the person who is logged on: the window shows them beside the computer's own services
SESSION = ('gnome-keyring-daemon', 'gvfs-daemon', 'gvfs-udisks2-volume-monitor')


def in_session(unit):
    return unit.rpartition('.')[0] in SESSION


def eve():
    try:
        with open('/sys/class/dmi/id/product_name') as f:
            return f.read().strip().lower().endswith('eve')
    except OSError:
        return False


def listed(unit, kind='', state=''):
    """Is it a service for the Services window and NET START, or a part of the system that Windows 2000 would not have listed? `kind` and
    `state`: Type= and the unit file's state, asked only for a unit without a row: what a program brought is a service, except steps that
    run once and that nobody can turn on (its timers' jobs) and what its package itself has shut off."""
    u = re.sub(r'\.service$', '', unit).lower()
    t = table()
    key = u if u in t else u.split('@', 1)[0] + '@' if '@' in u else u
    if key in t:
        how = _show.get(key)
        return how == 'list' or how == 'eve' and eve()
    if u.startswith('systemd-'):
        return False
    return kind != 'oneshot' or state in ('enabled', 'enabled-runtime', 'disabled', 'linked', 'masked')


COMPONENTS = {'basic.target': 'Basic Services', 'sysinit.target': 'System Startup', 'multi-user.target': 'Windows 2000 Services', 'graphical.target': 'Desktop',
              'network.target': 'Network', 'network-online.target': 'Network Connection', 'network-pre.target': 'Network Setup', 'local-fs.target': 'Local Disks',
              'remote-fs.target': 'Network Drives', 'swap.target': 'Virtual Memory', 'time-sync.target': 'Clock', 'sound.target': 'Sound Devices',
              'bluetooth.target': 'Bluetooth Devices', 'printer.target': 'Printers', 'sleep.target': 'Standby', 'shutdown.target': 'Shut Down',
              'timers.target': 'Schedules', 'sockets.target': 'Connections', 'paths.target': 'Watched Folders', 'nss-lookup.target': 'Name Resolution',
              'nss-user-lookup.target': 'User Names', 'rpcbind.target': 'Remote Procedure Call (RPC)', 'getty.target': 'Text Logons', '-.mount': 'Local Disk (C:)',
              'system.slice': 'System Services', 'user.slice': 'User Programs', 'session.slice': 'User Programs', 'app.slice': 'User Programs',
              'graphical-session.target': 'Desktop', 'graphical-session-pre.target': 'Desktop', '-.slice': 'All Programs', 'local-fs-pre.target': 'Local Disk Setup',
              'cryptsetup.target': 'Encrypted Disks', 'suspend.target': 'Standby', 'hibernate.target': 'Hibernation', 'default.target': 'Desktop',
              'initrd.target': 'Startup Disk', 'time-set.target': 'Clock', 'veritysetup.target': 'Checked Disks', 'integritysetup.target': 'Checked Disks'}


def component(unit):
    """A line of the Dependencies page"""
    if unit in COMPONENTS:
        return COMPONENTS[unit]
    base, _, kind = unit.rpartition('.')
    r = lookup(base)
    name = r[0] if r else re.sub(r'\\x([0-9a-f]{2})', lambda m: chr(int(m.group(1), 16)), base)
    if kind == 'service':
        return name
    if kind == 'mount':
        return 'Folder \\' + name.replace('-', '\\')
    what = {'socket': 'connection', 'timer': 'schedule', 'path': 'watched folder', 'slice': 'group', 'device': 'device', 'swap': 'paging file',
            'target': 'group', 'automount': 'folder', 'scope': 'programs'}.get(kind)
    return '%s (%s)' % (name, what) if what else name


# Event Viewer: who wrote an event (its syslog identifier) as Windows 2000 names the source
SOURCES = {'ntfs-quota': 'Ntfs', 'systemd': 'Service Control Manager', 'kernel': 'Kernel', 'systemd-journald': 'EventLog', 'cupsd': 'Print', 'dbus-daemon': 'EventSystem',
           'dbus-broker': 'EventSystem', 'dbus-broker-launch': 'EventSystem', 'chronyd': 'W32Time', 'polkitd': 'seclogon', 'pkexec': 'seclogon',
           'sudo': 'seclogon', 'su': 'seclogon', 'udisksd': 'dmserver', 'cron': 'Schedule', 'bluetoothd': 'Bluetooth', 'upowerd': 'Power', 'ups': 'UPS', 'genericups': 'UPS', 'apcsmart': 'UPS', 'usbhid-ups': 'UPS', 'nutdrv_qx': 'UPS', 'paneless-hibernate': 'Power', 'lightdm': 'Winlogon',
           'lightdm-gtk-greeter': 'Winlogon', 'login': 'Winlogon', 'unix_chkpwd': 'SamSs', 'useradd': 'SAM', 'usermod': 'SAM', 'userdel': 'SAM',
           'groupadd': 'SAM', 'groupdel': 'SAM', 'gpasswd': 'SAM', 'passwd': 'SAM', 'chpasswd': 'SAM', 'chage': 'SAM', 'chfn': 'SAM',
           'firefox': 'Internet Explorer', 'thunderbird': 'Outlook Express', 'pipewire': 'Sound', 'pipewire-pulse': 'Sound',
           'wireplumber': 'Sound', 'pulseaudio': 'Sound', 'xfce4-panel': 'Explorer', 'xfdesktop': 'Explorer', 'xfwm4': 'Explorer',
           'xfsettingsd': 'Explorer', 'xfce4-session': 'Explorer', 'thunar': 'Explorer', 'gvfsd': 'Explorer', 'gnome-keyring-daemon': 'Protected Storage',
           'packagekitd': 'AppMgmt', 'xorg': 'Display', '/usr/lib/xorg/xorg': 'Display', 'unattended-upgrade': 'wuauserv', 'fwupd': 'FwUpdate',
           'audit': 'Security', 'systemd-coredump': 'DrWatson', 'dhclient': 'Dhcp', 'iio-sensor-proxy': 'Sensors', '(systemd)': 'Service Control Manager',
           'systemd-xdg-autostart-generator': 'Service Control Manager', 'casper-md5check': 'Setup', '-m': 'Setup', 'im-config': 'Input',
           'offlined.py': 'Offline Files', 'offlinefs': 'Offline Files', 'obexd': 'BthFile', 'spice-vdagent': 'VMAgent'}


def source(ident, unit=''):
    k = ident.lower()
    if k in SOURCES:
        return SOURCES[k]
    r = table().get(k)
    if r:
        return r[1]
    if k.startswith('paneless-') or k.startswith('w2k'):
        return 'Windows 2000'
    if k.startswith(('subiquity', 'cloud-init', 'curtin', 'casper')):
        return 'Setup'
    if k.startswith('snapd'):
        return 'MSIServer'
    if k.startswith(('gvfsd-', 'org.xfce.', 'org.freedesktop.', 'org.gtk.', 'org.gnome.', 'thunar-', 'tumbler', 'xfce4-', 'xdg-', 'at-spi', 'gtk-')):
        return 'Explorer'
    if unit.endswith('.service') and not unit.startswith(('user@', 'session-')):
        r = lookup(unit)
        if r:
            return r[1]
    return ident


# the service manager's and the log's own messages: the same facts in Windows 2000's words (netevent.dll)
_M = {'7d4958e842da4a758f6c1cdc7b36dcc5': (7035, 'The %s service was successfully sent a start control.'),
      'de5b426a63be47a7b6ac3eaac82e2f6f': (7035, 'The %s service was successfully sent a stop control.'),
      '39f53479d3a045ac8e11786248231fbf': (7036, 'The %s service entered the running state.'),
      '7ad2d189f7e94e70a38c781354912448': (7036, 'The %s service entered the stopped state.'),
      '9d1aaa27d60140bd96365438aad20286': (7036, 'The %s service entered the stopped state.'),
      'be02cf6855d2428ba40df7e9d022f03d': (7000, 'The %s service failed to start.'),
      'd9b373ed55a64feb8242e02dbe79a49c': (7031, 'The %s service terminated unexpectedly.')}
_LOG = {'f77379a8490b408bbe5f6940505a777b': (6005, 'The Event log service was started.'),
        'd93fb3c9c24d451a97cea615ce59c00b': (6006, 'The Event log service was stopped.')}
_UPS = 'b5a1f4c0d2e34a7b9c6d00000000'               # paneless-ups: the last four digits are netmsg.dll's number of the event


def event(mid, unit, msg):
    """(event ID or None, text) of a journal message"""
    if mid in _LOG:
        return _LOG[mid]
    if mid.startswith('6d656e74326b4e7466735175'):                 # paneless-quota-helper: ntfs.sys 36-39
        return int(mid[24:], 16), msg
    if mid in _M and unit.endswith('.service'):
        r = lookup(unit)
        n, t = _M[mid]
        if msg.startswith('Finished '):
            t = _M['9d1aaa27d60140bd96365438aad20286'][1]
        return n, t % (r[0] if r else unit[:-8])
    if mid.startswith(_UPS):
        return int(mid[len(_UPS):]), msg
    msg = re.sub(r'\bpaneless[-.:]?\s?', '', msg)         # our own helpers' names
    return None, re.sub(r'(?<![\w/.-])[\w@:.\\-]+\.(?:service|socket|timer|target|mount|slice)\b(?!/)', lambda m: component(m.group(0)), msg)
