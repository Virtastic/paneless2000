"""Local Security Settings (secpol.msc): what this computer's security really is, in the words of Windows 2000.

Names from wsecedit.dll and sceregvl.inf, dialogs by their templates (wsecedit 226-235).  Where the values come from:
  Password Policy, Account Lockout Policy    acctpolicy.py: what PAM and /etc/login.defs really do
  Audit Policy            auditing.py: what the Security Log takes from the journal, files and started programs from the kernel
  User Rights Assignment  secrights.py (logon, clock, shutdown), sharing.py (network); the others: polkit, the capabilities only root has
  Security Options        the logon screen's settings, the kernel, swap, polkit, Samba (testparm)
A policy nothing here stands behind is "Not defined".  The account policies, the settings of the logon screen (LOGON, MESSAGE), those of
file sharing (SHARING), Audit Policy, the rights with a real counterpart (RIGHTS) and the clearing of the paging file can be changed, with an administrator's password (paneless-lusrmgr-helper, paneless-admintools-helper,
paneless-share-helper).  The others are read-only on purpose: a protection that is on stays on.
"""
import configparser
import grp
import json
import os
import re
import subprocess
import sys

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

sys.path.append('/usr/local/lib/paneless/security')
import acctpolicy  # noqa: E402
import secrights  # noqa: E402
sys.path.remove('/usr/local/lib/paneless/security')       # its w2k.py would hide the accessories' package w2k (Import Template, Export Registry File)
import mmc  # noqa: E402
import privileged  # noqa: E402
import snap_certs  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

if '/usr/lib/paneless' not in sys.path:
    sys.path.append('/usr/lib/paneless')
import auditing  # noqa: E402
import efs  # noqa: E402
import sharing  # noqa: E402

GREETER = '/etc/lightdm/paneless-greeter.conf'
CLEAR_PAGEFILE = '/etc/paneless/clear-pagefile'
NOTDEF = 'Not defined'
ONOFF = ('Disabled', 'Enabled')
HELP = ('Local Security Settings\n\nShows the security settings of this computer. The Local Setting is what is set here, the '
        'Effective Setting is what applies. Double-click a policy to see it.')
# policy: (setting of the logon screen, its value when the policy is Enabled, what it is when the file says nothing)
LOGON = {'Disable CTRL+ALT+DEL requirement for logon': ('require-ctrl-alt-del', False, False),
         'Do not display last user name in logon screen': ('remember-last-user', False, True),
         'Allow system to be shut down without having to log on': ('show-shutdown', True, True)}
# policy: (part of the logon message, its limit)
MESSAGE = {'Message text for users attempting to log on': ('text', 2048), 'Message title for users attempting to log on': ('title', 127)}
# policy: its category in the Security Log; '' has its own switch, None: there is no directory here
AUDIT = (('Audit account logon events', 'Account Logon'), ('Audit account management', 'Account Management'), ('Audit directory service access', None),
         ('Audit logon events', 'Logon/Logoff'), ('Audit object access', ''), ('Audit policy change', 'Policy Change'), ('Audit privilege use', 'Privilege Use'),
         ('Audit process tracking', 'Detailed Tracking'), ('Audit system events', 'System Event'))
AUDIT_TEXT = ('No auditing', 'Success', 'Failure', 'Success, Failure')


def read(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


def number(d, key, default):
    v = (d or {}).get(key, '')
    return int(v) if v.isdigit() else default


def greeter(key, default):
    c = configparser.ConfigParser(interpolation=None)
    try:
        c.read(GREETER, encoding='utf-8')
        return c.getboolean('greeter', key, fallback=default)
    except (configparser.Error, ValueError):
        return default


def polkit(action):
    """Who may do it without an administrator's password, in the session at the computer"""
    try:
        out = subprocess.run(['pkaction', '--verbose', '--action-id', action], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        out = ''
    m = re.search(r'implicit active:\s*(\S+)', out)
    return ['Administrators', 'Users'] if m and m.group(1) == 'yes' else ['Administrators']


class Policy:
    """One line: kind is number, choice (yes or no), list, audit, rights or text; `change(value)` where it can be changed.
    heading of a number: the sentence above it, or two: for 0 and for any other"""

    def __init__(self, name, value, kind='choice', unit='', heading='', data=None, change=None, top=999, low=0, key=None):
        self.name, self.value, self.kind, self.unit, self.heading, self.data, self.change = name, value, kind, unit, heading, data, change
        self.top, self.low, self.key = top, low, key

    def head(self, value):
        return self.heading if isinstance(self.heading, str) else self.heading[bool(value)]

    def text(self):
        if self.value is None:
            return NOTDEF
        if self.kind == 'number':
            return '%d %s' % (self.value, self.unit)
        if self.kind == 'audit':
            return AUDIT_TEXT[self.value]
        if self.kind == 'rights':
            return ','.join(self.value)
        if self.kind == 'choice':
            return ONOFF[bool(self.value)]
        if self.kind == 'list':
            return self.data[self.value]
        return self.value


# Account Policies: key of acctpolicy.py, name, unit, the two sentences above the number (wsecedit.dll 345 to 357)
PASSWORDS = (('history', 'Enforce password history', 'passwords remembered', 'Do not keep password history:', 'Keep password history:'),
             ('max_age', 'Maximum password age', 'days', 'Password will not expire:', 'Passwords expire in:'),
             ('min_age', 'Minimum password age', 'days', 'Password can be changed immediately:', 'Password can be changed after:'),
             ('min_len', 'Minimum password length', 'characters', 'No password required:', 'Password must be at least:'))
LOCKOUTS = (('duration', 'Account lockout duration', 'minutes', 'Account is locked out until administrator unlocks it:', 'Account is locked out for:'),
            ('threshold', 'Account lockout threshold', 'invalid logon attempts', 'Account will not lock out:', 'Account will lock out after:'),
            ('reset', 'Reset account lockout counter after', 'minutes', 'Reset account lockout counter after:', 'Reset account lockout counter after:'))
COMPLEX = 'Passwords must meet complexity requirements'


def account_policy(line):
    key, name, unit, zero, many = line
    return Policy(name, acctpolicy.read()[key], 'number', unit, (zero, many), change=lambda v: set_account({key: v}), key=key,
                  low=acctpolicy.RANGE[key][0], top=acctpolicy.RANGE[key][1])


def password_policies():
    return [account_policy(p) for p in PASSWORDS] + [
        Policy(COMPLEX, bool(acctpolicy.read()['complex']), change=lambda v: set_account({'complex': int(v)})),
        Policy('Store password using reversible encryption for all users in the domain', False)]


def lockout_policies():
    return [account_policy(p) for p in LOCKOUTS]


def set_account(values):
    """Account policies, through the helper of Users and Groups (asks for an administrator's password)"""
    import snap_users
    return snap_users.ask_helper({'do': 'policy', 'values': values})


def set_auditing(value, category=''):
    """Audit object access: what is recorded about files that have auditing entries (Security > Advanced > Auditing) and about what AppArmor refused"""
    try:
        p = subprocess.run(['pkexec', auditing.HELPER], capture_output=True, text=True, timeout=300, input=json.dumps(
            {'do': 'category', 'values': {category: value}} if category else {'do': 'policy', 'value': value}))
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return p.returncode == 0, '' if p.returncode in (0, 126, 127) else p.stderr.strip()


def audit_policies():
    return [Policy(n, 0, 'audit') if c is None else Policy(n, auditing.category(c) if c else auditing.policy(), 'audit', change=lambda v, c=c: set_auditing(v, c))
            for n, c in AUDIT]


def network(part):
    """'allow' or 'deny': the two rights about connecting from another computer, kept by the helper of Sharing (Samba's valid users, invalid users)"""
    try:
        with open('/etc/samba/shares.json', encoding='utf-8') as f:
            v = json.load(f)['rights'][part]
    except (OSError, ValueError, KeyError, TypeError):
        v = None
    return ['Everyone'] if v is None and part == 'allow' else [w for w in v or [] if isinstance(w, str)]


# policy: its name in secrights.py
RIGHTS = {'Log on locally': 'logon', 'Deny logon locally': 'deny-logon', 'Change the system time': 'time', 'Shut down the system': 'shutdown'}
NETWORK = {'Access this computer from the network': 'allow', 'Deny access to this computer from the network': 'deny'}
CALLED = {'group:sudo': 'Administrators', 'group:users': 'Users'}


def called(who):
    return CALLED.get(who) or who.partition(':')[2] or who


def principal(name):
    """the other way round"""
    if name == 'Everyone':
        return name
    kind = next((k for k, v in CALLED.items() if v == name), None)
    if kind:
        return kind
    try:
        grp.getgrnam(name)
        import pwd
        pwd.getpwnam(name)
    except KeyError as e:
        return ('user:' if 'getgrnam' in str(e) or not e.args else 'group:') + name
    return 'user:' + name


def set_right(name, who):
    """the names of the list"""
    if name in RIGHTS:
        return privileged.run('rights-set', text=json.dumps({RIGHTS[name]: who}))
    now = {p: network(p) for p in ('allow', 'deny')}
    now[NETWORK[name]] = who
    if any(w in ('Everyone', 'group:users') for w in now['allow']):
        now['allow'] = None
    if any(w in ('Everyone', 'group:users') for w in now['deny']):
        now['allow'], now['deny'] = [], [w for w in now['deny'] if w not in ('Everyone', 'group:users')]
    rc, text = sharing.helper([{'do': 'network-rights', **now}])
    return rc == 0, '' if rc in (0, 126, 127) else text


FORCE = 'Force shutdown from a remote system'


def set_remote(names, password=None):
    """Who may shut this computer down from another one (farpc.py there, paneless-remote-shutdown here): kept by the helper of Sharing"""
    job = {'do': 'remote-shutdown', 'accounts': names}
    if password:
        job['password'] = password
    rc, text = sharing.helper([job])
    return rc == 0, '' if rc in (0, 126, 127) else text


def rights():
    admin, none = ['Administrators'], []
    both = ['Administrators', 'Users']
    held = secrights.read()

    def line(n, v):
        if n in RIGHTS:
            v = [called(w) for w in held[RIGHTS[n]]]
        elif n in NETWORK:
            v = [called(w) for w in network(NETWORK[n])]
        real = n in RIGHTS or sharing.installed() and (n == FORCE or n in NETWORK)
        return Policy(n, v, 'rights', change=(set_remote if n == FORCE else lambda who, n=n: set_right(n, [principal(w) for w in who])) if real else None)
    return [line(n, v) for n, v in (
        ('Access this computer from the network', none),
        ('Act as part of the operating system', none),
        ('Add workstations to domain', none),
        ('Back up files and directories', admin),
        ('Bypass traverse checking', admin),
        ('Change the system time', none),
        ('Create a pagefile', admin),
        ('Create a token object', none),
        ('Create global objects', both if os.access('/dev/shm', os.W_OK) else admin),
        ('Create permanent shared objects', none),
        ('Debug programs', admin if read('/proc/sys/kernel/yama/ptrace_scope').strip() != '0' else both),
        ('Deny access to this computer from the network', none),
        ('Deny logon as a batch job', none),
        ('Deny logon as a service', none),
        ('Deny logon locally', none),
        ('Enable computer and user accounts to be trusted for delegation', none),
        (FORCE, sharing.load()['remote']),
        ('Generate security audits', admin),
        ('Impersonate a client after authentication', admin),
        ('Increase quotas', admin),
        ('Increase scheduling priority', admin),
        ('Load and unload device drivers', admin),
        ('Lock pages in memory', none),
        ('Log on as a batch job', both),
        ('Log on as a service', none),
        ('Log on locally', none),
        ('Manage auditing and security log', admin),
        ('Modify firmware environment values', admin),
        ('Profile single process', admin if int(read('/proc/sys/kernel/perf_event_paranoid').strip() or 2) > 2 else both),
        ('Profile system performance', admin),
        ('Remove computer from docking station', both),
        ('Replace a process level token', none),
        ('Restore files and directories', admin),
        ('Shut down the system', none),
        ('Synchronize directory service data', none),
        ('Take ownership of files or other objects', admin))]


def pagefile_cleared():
    """True if what was paged out is gone when the computer is off: paneless-clear-pagefile does it, or every paging file is in the memory itself"""
    if os.path.exists(CLEAR_PAGEFILE):
        return True
    swaps = [line.split()[0] for line in read('/proc/swaps').splitlines()[1:] if line.strip()]
    return all(os.path.basename(s).startswith('zram') for s in swaps)


def smb_settings():
    """Every setting of the file sharing service and its client, as Samba itself understands its file"""
    try:
        out = subprocess.run(['testparm', '-sv'], capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    return {k.strip().lower(): v.strip() for k, v in (line.split('=', 1) for line in out.splitlines() if '=' in line)}


def lm_level(smb):
    """0 to 5: what the client sends and what the server takes"""
    if not smb:
        return None
    if smb.get('client ntlmv2 auth', 'Yes') != 'Yes':
        return 0 if smb.get('client lanman auth') == 'Yes' else 2
    if smb.get('ntlm auth') in ('ntlmv1-permitted', 'Yes'):
        return 3 if smb.get('lanman auth') == 'Yes' else 4
    return 5


def unsigned_driver():
    """0 taken silently, 1 with a warning (the kernel notes it as tainted), 2 refused"""
    lock = re.search(r'\[(\w+)\]', read('/sys/kernel/security/lockdown'))
    return 2 if read('/sys/module/module/parameters/sig_enforce').strip() == 'Y' or lock and lock.group(1) != 'none' else 1


def group_empty(name):
    try:
        return not grp.getgrnam(name).gr_mem
    except KeyError:
        return True


def rescue_shell():
    """Safe Mode with Command Prompt starts a command prompt with all rights and asks nobody's password"""
    return 'SYSTEMD_SULOGIN_FORCE=1' in read('/etc/grub.d/42_paneless_f8')


WARN = 'Prompt user to change password before expiration'
DRIVER = ('Silently succeed', 'Warn but allow installation', 'Do not allow installation')
# the lines of sceregvl.inf: name, kind (0 yes/no, 1 number, 2 text, 3 list) and its unit or choices
OPTIONS = (
    ('Additional restrictions for anonymous connections', 3, ('None. Rely on default permissions', 'Do not allow enumeration of SAM accounts and shares',
                                                              'No access without explicit anonymous permissions')),
    ('Allow server operators to schedule tasks (domain controllers only)', 0, None),
    ('Allow system to be shut down without having to log on', 0, None),
    ('Allowed to eject removable NTFS media', 3, ('Administrators', 'Administrators and Power Users', 'Administrators and Interactive Users')),
    ('Amount of idle time required before disconnecting session', 1, ('minutes', 'Do not disconnect clients:', 'Disconnect when idle time exceeds:')),
    ('Audit the access of global system objects', 0, None),
    ('Audit use of Backup and Restore privilege', 0, None),
    ('Automatically log off users when logon time expires (local)', 0, None),
    ('Clear virtual memory pagefile when system shuts down', 0, None),
    ('Digitally sign client communication (always)', 0, None),
    ('Digitally sign client communication (when possible)', 0, None),
    ('Digitally sign server communication (always)', 0, None),
    ('Digitally sign server communication (when possible)', 0, None),
    ('Disable CTRL+ALT+DEL requirement for logon', 0, None),
    ('Do not display last user name in logon screen', 0, None),
    ('LAN Manager Authentication Level', 3, (
        'Send LM & NTLM responses', 'Send LM & NTLM - use NTLMv2 session security if negotiated', 'Send NTLM response only', 'Send NTLMv2 response only',
        'Send NTLMv2 response only\\refuse LM', 'Send NTLMv2 response only\\refuse LM & NTLM')),
    ('Message text for users attempting to log on', 2, None),
    ('Message title for users attempting to log on', 2, None),
    ('Number of previous logons to cache (in case domain controller is not available)', 1, ('logons', 'Do not cache logons:', 'Cache:')),
    ('Prevent system maintenance of computer account password', 0, None),
    ('Prevent users from installing printer drivers', 0, None),
    ('Prompt user to change password before expiration', 1, ('days', 'Begin prompting this many days before password expires:',
                                                            'Begin prompting this many days before password expires:')),
    ('Recovery Console: Allow automatic administrative logon', 0, None),
    ('Recovery Console: Allow floppy copy and access to all drives and all folders', 0, None),
    ('Rename administrator account', 2, None),
    ('Rename guest account', 2, None),
    ('Restrict CD-ROM access to locally logged-on user only', 0, None),
    ('Restrict floppy access to locally logged-on user only', 0, None),
    ('Secure channel: Digitally encrypt or sign secure channel data (always)', 0, None),
    ('Secure channel: Digitally encrypt secure channel data (when possible)', 0, None),
    ('Secure channel: Digitally sign secure channel data (when possible)', 0, None),
    ('Secure channel: Require strong (Windows 2000 or later) session key', 0, None),
    ('Send unencrypted password to connect to third-party SMB servers', 0, None),
    ('Shut down system immediately if unable to log security audits', 0, None),
    ('Smart card removal behavior', 3, ('No Action', 'Lock Workstation', 'Force Logoff')),
    ('Strengthen default permissions of global system objects (e.g. Symbolic Links)', 0, None),
    ('Unsigned driver installation behavior', 3, DRIVER),
    ('Unsigned non-driver installation behavior', 3, DRIVER))
EJECT = 'Allowed to eject removable NTFS media'
# what the Samba settings of our own helper are called (paneless-share-helper, "security")
SHARING = {'Digitally sign client communication (always)': 'sign-client', 'Digitally sign server communication (always)': 'sign-server',
           'Amount of idle time required before disconnecting session': 'idle', 'Additional restrictions for anonymous connections': 'anonymous',
           'Prevent system maintenance of computer account password': 'keep-machine-password'}


def logon_message(part):
    """The box that Winlogon shows before the logon; the logon screen reads the same file"""
    try:
        return str(json.loads(read('/etc/paneless/logon-message.json')).get(part, ''))
    except (ValueError, AttributeError):
        return ''


def options():
    smb = smb_settings()
    known = {
        EJECT: secrights.read()['eject'],
        'Audit the access of global system objects': False,
        'Audit use of Backup and Restore privilege': False,
        'Clear virtual memory pagefile when system shuts down': pagefile_cleared(),
        'Prevent users from installing printer drivers': polkit('org.opensuse.cupspkhelper.mechanism.printeraddremove') == ['Administrators'],
        WARN: acctpolicy.read()['warn'],
        'Recovery Console: Allow automatic administrative logon': rescue_shell(),
        'Recovery Console: Allow floppy copy and access to all drives and all folders': rescue_shell(),
        'Restrict CD-ROM access to locally logged-on user only': group_empty('cdrom'),
        'Restrict floppy access to locally logged-on user only': group_empty('floppy'),
        'Shut down system immediately if unable to log security audits': False,
        'Strengthen default permissions of global system objects (e.g. Symbolic Links)':
            all(read('/proc/sys/fs/protected_' + k).strip() == '1' for k in ('symlinks', 'hardlinks')),
        'Unsigned driver installation behavior': unsigned_driver()}
    if smb:
        client, server = smb.get('client signing', 'default'), smb.get('server signing', 'default')
        known.update({
            'Additional restrictions for anonymous connections': number(smb, 'restrict anonymous', 0),
            'Amount of idle time required before disconnecting session': number(smb, 'deadtime', 10080),
            'Digitally sign client communication (always)': client in ('mandatory', 'required'),
            'Digitally sign client communication (when possible)': True,        # SMB 2 and 3 always can
            'Digitally sign server communication (always)': server in ('mandatory', 'required'),
            'Digitally sign server communication (when possible)': True,
            'LAN Manager Authentication Level': lm_level(smb),
            'Prevent system maintenance of computer account password': number(smb, 'machine password timeout', 604800) == 0,
            'Secure channel: Digitally encrypt or sign secure channel data (always)': smb.get('client schannel') == 'Yes',
            'Secure channel: Digitally encrypt secure channel data (when possible)': smb.get('winbind sealed pipes') == 'Yes',
            'Secure channel: Digitally sign secure channel data (when possible)': smb.get('client schannel') in ('Yes', 'auto'),
            'Secure channel: Require strong (Windows 2000 or later) session key': smb.get('require strong key') == 'Yes',
            'Send unencrypted password to connect to third-party SMB servers': smb.get('client plaintext auth') == 'Yes'})
    out = []
    for n, kind, more in OPTIONS:
        v = known.get(n)
        change = None
        if n in LOGON and os.path.exists(GREETER):
            key, when, default = LOGON[n]
            v = greeter(key, default) == when
            change = lambda on, key=key, when=when: set_logon(key, on == when)  # noqa: E731
        elif n in MESSAGE:
            key, top = MESSAGE[n]
            out.append(Policy(n, logon_message(key) or None, 'text', top=top, change=lambda v, key=key: privileged.run('logon-message', key, v or '')))
            continue
        elif n.startswith('Clear virtual memory pagefile') and os.path.exists('/swap.img'):
            change = lambda on: privileged.run('clear-pagefile', 'on' if on else 'off')  # noqa: E731
        elif n == EJECT:
            change = lambda v: privileged.run('rights-set', text=json.dumps({'eject': v}))  # noqa: E731
        elif n in SHARING and smb:
            change = lambda v, key=SHARING[n]: set_sharing(key, v)  # noqa: E731
        if n == WARN:
            out.append(Policy(n, v, 'number', more[0], more[1:], change=lambda v: set_account({'warn': v})))
        elif kind == 1:
            out.append(Policy(n, v, 'number', more[0], more[1:], change=change, top=99999))
        else:
            out.append(Policy(n, v, ('choice', '', 'text', 'list')[kind], data=more, change=change))
    return out


def set_sharing(key, value):
    """A setting of file sharing, through the helper of the Sharing pages (asks for an administrator's password)"""
    try:
        p = subprocess.run(['pkexec', '/usr/local/libexec/paneless-share-helper'], capture_output=True, text=True, timeout=300,
                           input=json.dumps({'do': 'security', 'key': key, 'value': value}))
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return p.returncode == 0, '' if p.returncode in (0, 126, 127) else p.stderr.strip()


def set_logon(key, value):
    return privileged.run('logon-setting', key, 'true' if value else 'false')


class Rights(Gtk.DrawingArea):
    """The list of a user right (window class CHECKLIST_SCE): a name and two boxes; the first can be changed where `live`"""

    def __init__(self, names, live=False):
        super().__init__()
        self.names, self.live, self.on, self.now = names, live, {n: True for n in names}, set(names)
        self.at = 0
        self.set_size_request(10, 18 * max(1, len(names)))
        self.connect('draw', self.draw)
        if live:
            self.set_can_focus(True)
            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
            self.connect('button-press-event', self.press)
            self.connect('key-press-event', self.key)
            for s in ('focus-in-event', 'focus-out-event'):
                self.connect(s, lambda *_: self.queue_draw())

    def ticked(self):
        return [n for n in self.names if self.on[n]]

    def include(self, name):
        if name not in self.on:
            self.names.append(name)
        self.on[name] = True
        self.set_size_request(10, 18 * len(self.names))
        self.queue_draw()

    def flip(self, i):
        if 0 <= i < len(self.names):
            self.at = i
            self.on[self.names[i]] = not self.on[self.names[i]]
            self.queue_draw()

    def press(self, _w, ev):
        self.grab_focus()
        x = int(self.get_allocated_width() * 0.576)
        if x - 3 <= ev.x <= x + 16:
            self.flip(int(ev.y // 18))
        elif ev.y < 18 * len(self.names):
            self.at = int(ev.y // 18)
            self.queue_draw()
        return True

    def key(self, _w, ev):
        step = {Gdk.KEY_Up: -1, Gdk.KEY_Down: 1}.get(ev.keyval)
        if step and 0 <= self.at + step < len(self.names):
            self.at += step
            self.queue_draw()
        elif ev.keyval == Gdk.KEY_space:
            self.flip(self.at)
        else:
            return False
        return True

    def draw(self, _w, cr):
        width = self.get_allocated_width()
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        for i, n in enumerate(self.names):
            lay = self.create_pango_layout(n)
            cr.set_source_rgb(0, 0, 0)
            cr.move_to(4, 18 * i + 3)
            from gi.repository import PangoCairo
            PangoCairo.show_layout(cr, lay)
            if self.live and self.has_focus() and i == self.at:
                Gtk.render_focus(self.get_style_context(), cr, 1, 18 * i + 1, int(width * 0.576) - 8, 16)
            for x in (int(width * 0.576), int(width * 0.831)):
                y = 18 * i + 3
                mine = self.live and x < width * 0.7
                if not mine:
                    tick = n in self.now
                else:
                    tick = self.on[n]
                for a, b, w, h, c in ((x, y, 13, 13, 0xffffff), (x, y, 12, 12, 0x808080), (x + 1, y + 1, 11, 11, 0xd4d0c8),
                                      (x + 1, y + 1, 10, 10, 0x404040), (x + 2, y + 2, 9, 9, 0xd4d0c8)):
                    cr.set_source_rgb((c >> 16) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
                    cr.rectangle(a, b, w, h)
                    cr.fill()
                if not tick:
                    continue
                cr.set_source_rgb(*(0, 0, 0) if mine else (.5, .5, .5))         # grey: it cannot be changed here
                for k, yy in enumerate((5, 6, 7, 6, 5, 4, 3)):
                    cr.rectangle(x + 3 + k, y + yy, 1, 3)
                cr.fill()
        return True


def said(key, value):
    """A value as the list shows it"""
    return Policy('', value, 'number', next(p[2] for p in PASSWORDS + LOCKOUTS if p[0] == key)).text()


def suggested(parent, p, value):
    """wsecedit.dll 238: other policies change together with this one.  Their new values, None after Cancel"""
    import tpl
    now = acctpolicy.read()
    more = acctpolicy.suggest(now, p.key, value)
    if not more:
        return {}
    d = tpl.dlg(parent, 'wsecedit', 238)
    d.get_style_context().add_class('paneless-no-letter-keys')
    g = d.page
    g.text(345, 'Because the value of %s is now %s, the settings for the following items will be changed to the suggested values.' % (
        p.name, said(p.key, value)))
    view, store = g.w[344], Gtk.ListStore(str, str, str)
    for c in view.get_columns():
        view.remove_column(c)
    view.set_model(store)
    width = tpl.mx(310) - 4
    for i, (t, share) in enumerate((('Policy', .45), ('Database Setting', .275), ('Suggested Setting', .275))):       # 45 % as in the original
        c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c.set_fixed_width(int(width * share))
        view.append_column(c)
    for line in PASSWORDS + LOCKOUTS:
        if line[0] in more:
            store.append([line[1], said(line[0], now[line[0]]), said(line[0], more[line[0]])])
    for cid in (1, 2):
        g.sensitive(cid, True)
    d.show_all()
    g.w[1].grab_focus()
    GLib.idle_add(lambda: view.get_selection().unselect_all())
    ok = d.run() == tpl.OK
    d.destroy()
    return more if ok else None


ACCOUNT = {**{p[1]: p[0] for p in PASSWORDS + LOCKOUTS}, COMPLEX: 'complex', WARN: 'warn'}


def takes(p, value):
    """True if this policy can be set here, and to this value"""
    if p.change is None:
        return False
    if p.kind == 'number':
        return p.low <= value <= p.top
    if p.kind == 'list':
        return p.name in SHARING and type(value) is int and 0 <= value < len(p.data)
    return p.kind == 'choice' or p.kind == 'text' and len(value) <= p.top and value.isprintable()


def change_all(values):
    """{policy: value}, all of them with one question for the password, everything or nothing -> (done, error text, '' = closed)"""
    r = {}
    for n, v in values.items():
        if n in ACCOUNT:
            r.setdefault('policy', {})[ACCOUNT[n]] = None if v is None else int(v)
        elif n in LOGON:
            r.setdefault('logon', {})[LOGON[n][0]] = v == LOGON[n][1]
        elif n in MESSAGE:
            r.setdefault('message', {})[MESSAGE[n][0]] = v
        elif n in SHARING:
            r.setdefault('sharing', {})[SHARING[n]] = v
        elif n.startswith('Clear virtual memory pagefile'):
            r['clear-pagefile'] = v
        else:
            return False, 'The parameter is incorrect.'
    try:                                                    # said before anybody has typed a password for nothing
        acctpolicy.checked(r.get('policy', {}))
    except acctpolicy.Refused:
        return False, 'The settings for passwords and account lockout contradict each other. No setting was changed.'
    return privileged.run('security-set', text=json.dumps(r)) if r else (True, '')


def do(change, *args):
    """Run a change while its window keeps drawing -> (done, error text; '' = the password question was closed)"""
    out, loop = [], GLib.MainLoop()
    w2kui.bg(change, lambda r: (out.append(r if isinstance(r, tuple) else (False, str(r))), loop.quit()), *args)
    loop.run()
    return out[0]


def open_policy(win, p, done):
    """The dialog of a policy.  OK changes it where Policy.change is there; else its fields are grey.  It stays open, with what was typed,
    until the system has taken the change"""
    import tpl
    number_ = {'number': 228, 'choice': 227, 'audit': 226, 'rights': 231, 'text': 230, 'list': 235}[p.kind]
    custom = {}
    if p.kind == 'rights':
        box = Rights(list(p.value), bool(p.change))
        custom[305] = lambda _c: w2kui.white_scroller(box)
    d = tpl.dlg(win, 'wsecedit', number_, title='Local Security Policy Setting', custom=custom)
    d.get_style_context().add_class('paneless-no-letter-keys')
    g = d.page
    tpl.static_icons(g, w2kicons.surface('sec-local', 32))
    g.text(228, p.name)
    text = p.text()
    if p.kind == 'number':
        field = g.w[234]

        def typed(*_):
            g.text(332, p.head(int(field.get_text() or 0)))
        g.text(331, p.head(p.value))
        g.text(229, text)
        field.set_text('' if p.value is None else str(p.value))
        field.connect('insert-text', lambda w, s, _n, _p: None if s.isascii() and s.isdigit() else w.stop_emission_by_name('insert-text'))
        field.connect('changed', typed)
        typed()
        g.text(235, p.unit)
        g.updown(233, 234, p.low, p.top)
        field.set_max_length(len(str(p.top)))
        lock = (234, 233, 332, 235)
    elif p.kind == 'audit':
        g.text(301, text)
        g.w[301].get_buffer().set_text(text)
        g.check(243, p.value & 1)
        g.check(244, p.value & 2)
        lock = (243, 244)
    elif p.kind == 'choice':
        g.text(229, text)
        if p.value is None:
            g.w[237].set_inconsistent(True)
            g.w[238].set_inconsistent(True)
        else:
            g.check(237 if p.value else 238, True)
        lock = (237, 238)
    elif p.kind == 'text':
        g.text(229, text)
        g.text(234, '' if p.value is None else text)
        g.w[234].set_max_length(p.top)
        lock = (234,)
    elif p.kind == 'list':
        g.text(229, text)
        g.combo(343, list(p.data))
        if p.value is not None:
            g.w[343].set_active(p.value)
        lock = (343,)
    else:
        def more(*_):
            import aclui
            for w in aclui.pick(d, 'Select Users or Groups', only=lambda w: p.name != FORCE or w.startswith('user:'), domain=p.name == FORCE):
                box.include(called(w))
        if p.change:
            g.click(246, more)
        lock = (246,)
    if not p.change:
        for cid in lock:
            g.sensitive(cid, False)

    def answer():
        if p.kind == 'number':
            if not g.text(234):
                return p.value
            v = max(p.low, min(int(g.text(234)), p.top))
            g.text(234, str(v))
            return v
        if p.kind == 'rights':
            return box.ticked()
        if p.kind == 'audit':
            return bool(g.check(243)) + 2 * bool(g.check(244))
        if p.kind == 'text':
            return g.text(234).strip() or None
        if p.kind == 'list':
            return g.w[343].get_active()
        return p.value if p.value is None and not g.check(237) and not g.check(238) else g.check(237)
    d.connect('delete-event', lambda *_: not d.get_sensitive())
    d.show_all()
    while d.run() == tpl.OK and p.change:
        new = answer()
        if new == p.value:
            break
        more = suggested(d, p, new) if p.key else {}
        if more is None:
            continue
        extra = ()
        if p.name == FORCE:
            me, known = GLib.get_user_name(), sharing.load()
            if me in new and me not in known['accounts']:
                pw = sharing.ask_password(d, 'To let "%s" shut this computer down from another computer, type your Windows password.' % me)
                if not pw:
                    continue
                extra = (pw,)
        d.set_sensitive(False)
        ok, err = do(set_account, {**more, p.key: new}) if p.key else do(p.change, new, *extra)
        d.set_sensitive(True)
        if ok:
            break
        if err:
            w2kui.msgbox(d, err, 'Local Security Settings', 'error')
    d.destroy()
    done()


class PolicyView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Policy', 230), ('Local Setting', 110), ('Effective Setting', 110)])
        self.policies = []
        self.refresh()

    def refresh(self):
        keep = self.selected().name if self.selected() else None
        self.policies = self.node.read()
        self.set_rows([('sec-item', [p.name, p.text(), p.text()], p) for p in self.policies])
        for r in self.store:
            if r[1] == keep:
                self.select(r)
        self.win.update_ui()

    def has_properties(self):
        return False

    def actions(self):
        return [('_Security...', self.security, self.selected() is not None)]

    def security(self):
        if self.selected() is not None:
            open_policy(self.win, self.selected(), lambda: self.widget.get_window() and self.refresh())

    def activate(self, payload):
        open_policy(self.win, payload, lambda: self.widget.get_window() and self.refresh())


class PolicyNode(mmc.Node):
    def __init__(self, title, reader):
        super().__init__(title, 'sec-policy', children=[], view=PolicyView, help_text=HELP)
        self.read = reader


class EmptyView(mmc.ListView):
    """A list Windows keeps here and this computer has nothing for"""

    def __init__(self, win, node):
        super().__init__(win, node, node.columns)


class AgentsView(snap_certs.CertView):
    """Encrypted Data Recovery Agents: whose certificate opens every encrypted file of this computer (efs.py, paneless-efs-helper).  Texts and
    commands from certmgr.dll (strings 303-397, the Add Recovery Agent Wizard from its templates 102-104)"""

    def refresh(self):
        w2kui.bg(self.read, self._loaded)

    @staticmethod
    def certs():
        from cryptography import x509
        return [x509.load_pem_x509_certificate(a.encode()) for a in efs.config().get('agents') or []]

    def read(self):
        import certview as cv
        return [('cert', [cv.short(c.subject), cv.short(c.issuer), cv.day(c.not_valid_after_utc), 'File Recovery'], c,
                 {3: c.not_valid_after_utc.timestamp()}) for c in self.certs()]

    def status(self):
        return ''

    def change(self, *requests):
        """as administrator; a closed password question changes nothing"""
        for r in requests:
            p = subprocess.run(['pkexec', '--disable-internal-agent', '/usr/local/libexec/paneless-efs-helper'], input=json.dumps(r),
                               capture_output=True, text=True)
            if p.returncode in (126, 127):
                break
            if p.returncode:
                w2kui.msgbox(self.win, p.stderr.strip()[-300:], 'Encrypted Data Recovery Agents', 'error')
                break
        self.refresh()

    @staticmethod
    def pem(cert):
        from cryptography.hazmat.primitives import serialization
        return cert.public_bytes(serialization.Encoding.PEM).decode()

    def add_agent(self):
        from cryptography import x509
        import certview as cv
        import certwiz
        first, last = certwiz.bkwizard.Whole(), certwiz.bkwizard.Whole()
        first.text('This wizard helps you designate selected users as recovery agents for files that have been encrypted by other users. Recovery agents '
                   'can decrypt files using their certificates and public keys.', 115, 40, 189)
        first.text('In Group Policy Editor, you can specify the scope (domain or organizational unit) of a recovery agent.', 115, 79, 189)
        first.text('To continue, click Next.', 115, 102, 189)
        page = certwiz.bkwizard.Whole()
        page.text('Select the users you want to designate as recovery agents. You may select the users directly from Active Directory if the certificates '
                  'are published in the directory. Otherwise, you need certificate (.cer) files for the users you want to designate.', 21, 44, 275)
        got, stores = [], []

        def users(where, x, y, w, h):
            s = Gtk.ListStore(str, str)
            tv = Gtk.TreeView(model=s)
            for n, (t, width) in enumerate((('Users', 130), ('Certificates', 160))):
                c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=n)
                c.set_fixed_width(width)
                c.set_resizable(True)
                tv.append_column(c)
            where.at(w2kui.white_scroller(tv), x, y, w, h)
            stores.append(s)
            return tv
        page.text('_Recovery agents:', 21, 78, 200, for_=users(page, 21, 88, 195, 88))

        def browse():
            f = certwiz.choose(d, 'Open', Gtk.FileChooserAction.OPEN, [('Certificate Files (*.cer;*.crt)', ['*.cer', '*.crt', '*.CER', '*.CRT'])])
            if not f:
                return
            try:
                with open(f, 'rb') as fh:
                    b = fh.read(1 << 20)
                c = x509.load_pem_x509_certificate(b) if b.lstrip().startswith(b'-----') else x509.load_der_x509_certificate(b)
                uses = {u.dotted_string for u in c.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value}
            except (OSError, ValueError, x509.ExtensionNotFound):
                uses = set()
            if '1.3.6.1.4.1.311.10.3.4.1' not in uses:
                w2kui.msgbox(d, 'The file contains no certificates suitable for Encrypted File System Recovery.  Please select another file or user.',
                             'Add Recovery Agent', 'error')
            elif c not in got:
                got.append(c)
                for s in stores:                                         # "Adding a recovery agent from a file identifies the user as USER_UNKNOWN"
                    s.append(['USER_UNKNOWN', cv.short(c.subject)])
        page.at(w2kui.button('Browse _Directory...', width=105), 226, 88).set_sensitive(False)     # needs a domain
        page.first = page.at(w2kui.button('Browse _Folders...', browse, width=105), 226, 106)
        last.text('You have successfully completed the Add Recovery Agent wizard.', 115, 40, 190)
        last.text('The following users have been designated as recovery agents:', 115, 59, 190)
        users(last, 115, 80, 190, 85)
        last.text('To close this wizard, click Finish.', 115, 173, 190)

        def check(i):
            return i != 1 or bool(got)
        d = certwiz.bkwizard.wizard(self.win, 'Add Recovery Agent Wizard', [
            ('Welcome to the Add Recovery Agent Wizard', '', first),
            ('Select Recovery Agents', 'Only users who have recovery agent certificates can be designated as recovery agents.', page),
            ('Completing the Add Recovery Agent Wizard', '', last)],
            lambda: self.change(*[{'do': 'agent-add', 'agent': self.pem(c)} for c in got]), check=check, look='cert')

    def create(self):
        """a new certificate for file recovery; no authority is asked, the computer signs it itself, as it does for its first one"""
        import certwiz
        import efssetup
        key, cert = efssetup.recovery_certificate()
        certwiz.export_wizard(self.win, cert, key, lambda _path: self.change({'do': 'agent-add', 'agent': self.pem(cert)}))

    def delete(self):
        cert = self.selected()
        if cert is not None and w2kui.msgbox(self.win, 'You will not be able to decrypt data encrypted using this certificate.\nDo you wish to delete this '
                                             'certificate?', 'Encrypted Data Recovery Agents', 'warning', ('Yes', 'No'), 1) == 0:
            self.change(self.gone(cert))

    @staticmethod
    def gone(cert):
        from cryptography.hazmat.primitives import hashes
        return {'do': 'agent-remove', 'print': cert.fingerprint(hashes.SHA1()).hex()}

    def delete_policy(self):
        if w2kui.msgbox(self.win, 'Are you sure you want to delete the encrypted data recovery policy from this group policy object?',
                        'Encrypted Data Recovery Agents', 'warning', ('Yes', 'No'), 1) == 0:
            self.change(*[self.gone(c) for c in self.certs()])

    def actions(self):
        if self.selected() is not None:
            return [('_Open', self.open, True), ('All Tas_ks', [('_Export...', self.export, True)], True), mmc.SEP, ('_Delete', self.delete, True)]
        return [('_Add...', self.add_agent, True), ('_Create...', self.create, True), mmc.SEP, ('_Delete Policy', self.delete_policy, bool(self.count))]


class FolderView(mmc.ChildrenView):
    def __init__(self, win, node):
        super().__init__(win, node, [('Name', 200), ('Description', 260)])

    def row_values(self, c):
        return [c.title, c.desc]


class SettingsView(FolderView):
    """Security Settings itself: templates in and out"""

    def actions(self):
        if self.win.on_line() and self.selected() is not None:
            return super().actions()
        import snap_sectmpl as tm
        return [('Reload', lambda: self.win.select_node(self.node), True), ('_Import Policy...', lambda: tm.import_policy(self.win), True),
                ('E_xport policy', [('Local Policy ...', lambda: tm.export_policy(self.win), True),
                                    ('Effective Policy ...', lambda: tm.export_policy(self.win), True)], True)]


def make_node():
    agents = mmc.Node('Encrypted Data Recovery Agents', 'folder', children=[], view=AgentsView, help_text=HELP)
    ipsec = mmc.Node('IP Security Policies on Local Machine', 'sec-policy', children=[], view=EmptyView,
                     desc='Internet Protocol Security (IPSec) Administration. Manage IPSec policies for secure communication with other computers.',
                     help_text=HELP)
    ipsec.columns = [('Name', 150), ('Description', 250), ('Policy Assigned', 90)]
    return mmc.Node('Security Settings', 'sec-folder', view=SettingsView, help_text=HELP, children=[
        mmc.Node('Account Policies', 'sec-policy', view=FolderView, desc='Password and account lockout policies', help_text=HELP,
                 children=[PolicyNode('Password Policy', password_policies), PolicyNode('Account Lockout Policy', lockout_policies)]),
        mmc.Node('Local Policies', 'sec-policy', view=FolderView, desc='Auditing, user rights and security options policies', help_text=HELP,
                 children=[PolicyNode('Audit Policy', audit_policies), PolicyNode('User Rights Assignment', rights),
                           PolicyNode('Security Options', options)]),
        mmc.Node('Public Key Policies', 'folder', view=FolderView, help_text=HELP, children=[agents]), ipsec])


if __name__ == '__main__':          # a look at the values without a window
    for name, fn in (('Password Policy', password_policies), ('Account Lockout Policy', lockout_policies), ('Audit Policy', audit_policies),
                     ('User Rights Assignment', rights), ('Security Options', options)):
        print('[%s]' % name)
        for q in fn():
            print('  %-80s %s' % (q.name, q.text()))
