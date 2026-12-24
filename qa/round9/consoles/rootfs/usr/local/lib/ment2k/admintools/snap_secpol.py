"""Local Security Settings (secpol.msc): what this computer's security really is, in the words of Windows 2000.

Names from wsecedit.dll and sceregvl.inf, dialogs by their templates (wsecedit 226-235).  Where the values come from:
  Password Policy         /etc/login.defs, /etc/pam.d/common-password
  Account Lockout Policy  pam_faillock in /etc/pam.d/common-auth
  Audit Policy            what the event log records of its own accord (AUDIT)
  User Rights Assignment  polkit's rules for the session's user, the capabilities only root has
  Security Options        the logon screen's settings, the kernel, swap, polkit, Samba's client settings
A policy nothing here stands behind is "Not defined".  Only the three settings of the logon screen can be changed (LOGON),
with an administrator's password (ment2k-admintools-helper).  The others are read-only on purpose: a wrong password or
lockout rule keeps the owner out of the computer.
"""
import configparser
import os
import re
import subprocess

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk  # noqa: E402

import mmc  # noqa: E402
import privileged  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

GREETER = '/etc/lightdm/ment2k-greeter.conf'
NOTDEF = 'Not defined'
ONOFF = ('Disabled', 'Enabled')
HELP = ('Local Security Settings\n\nShows the security settings of this computer. The Local Setting is what is set here, the '
        'Effective Setting is what applies. Double-click a policy to see it.')
# policy: (setting of the logon screen, its value when the policy is Enabled, what it is when the file says nothing)
LOGON = {'Disable CTRL+ALT+DEL requirement for logon': ('require-ctrl-alt-del', False, False),
         'Do not display last user name in logon screen': ('remember-last-user', False, True),
         'Allow system to be shut down without having to log on': ('show-shutdown', True, True)}
AUDIT = (('Audit account logon events', 3), ('Audit account management', 3), ('Audit directory service access', 0),
         ('Audit logon events', 3), ('Audit object access', 2), ('Audit policy change', 0), ('Audit privilege use', 3),
         ('Audit process tracking', 0), ('Audit system events', 1))
AUDIT_TEXT = ('No auditing', 'Success', 'Failure', 'Success, Failure')


def read(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


def login_defs(key, default):
    m = re.findall(r'^%s\s+(-?\d+)' % key, read('/etc/login.defs'), re.M)
    return int(m[-1]) if m else default


def pam(service, module):
    """The options of a PAM module in a service, None when it is not used"""
    for line in read('/etc/pam.d/' + service).splitlines():
        line = line.split('#')[0].split()
        for i, w in enumerate(line):
            if w == module:
                return dict((o.split('=', 1) + ['1'])[:2] for o in line[i + 1:])
    return None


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


def samba(option, default):
    m = re.findall(r'^\s*%s\s*=\s*(.+?)\s*$' % option.replace(' ', r'\s+'), read('/etc/samba/smb.conf'), re.M | re.I)
    return m[-1].lower() if m else default


def polkit(action):
    """Who may do it without an administrator's password, in the session at the computer"""
    try:
        out = subprocess.run(['pkaction', '--verbose', '--action-id', action], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        out = ''
    m = re.search(r'implicit active:\s*(\S+)', out)
    return ['Administrators', 'Users'] if m and m.group(1) == 'yes' else ['Administrators']


class Policy:
    """One line: kind is number, choice, audit, rights or text; `change(value)` where it can be changed"""

    def __init__(self, name, value, kind='choice', unit='', heading='', data=None, change=None):
        self.name, self.value, self.kind, self.unit, self.heading, self.data, self.change = name, value, kind, unit, heading, data, change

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
        return self.value


def number_policy(name, unit, value, zero, many):
    return Policy(name, value, 'number', unit, zero if not value else many)


def password_policies():
    unix = pam('common-password', 'pam_unix.so') or {}
    qual = pam('common-password', 'pam_pwquality.so')
    hist = pam('common-password', 'pam_pwhistory.so')
    top = login_defs('PASS_MAX_DAYS', 99999)
    return [
        number_policy('Enforce password history', 'passwords remembered', number(hist, 'remember', 10) if hist is not None else 0,
                      'Do not keep password history:', 'Keep password history:'),
        number_policy('Maximum password age', 'days', 0 if top < 0 or top >= 99999 else top, 'Password will not expire:', 'Passwords expire in:'),
        number_policy('Minimum password age', 'days', max(0, login_defs('PASS_MIN_DAYS', 0)), 'Password can be changed immediately:',
                      'Password can be changed after:'),
        number_policy('Minimum password length', 'characters', number(qual, 'minlen', 8) if qual is not None else number(unix, 'minlen', 6),
                      'No password required:', 'Password must be at least:'),
        Policy('Passwords must meet complexity requirements', qual is not None and number(qual, 'minclass', 0) >= 3),
        Policy('Store password using reversible encryption for all users in the domain', False)]


def lockout_policies():
    lock = pam('common-auth', 'pam_faillock.so')
    conf = dict(re.findall(r'^\s*(\w+)\s*=\s*(\d+)', read('/etc/security/faillock.conf'), re.M))
    n = number(lock, 'deny', int(conf.get('deny', 3))) if lock is not None else 0

    def minutes(key):
        return number(lock, key, int(conf.get(key, 900 if key == 'fail_interval' else 600))) // 60 if lock is not None else None
    return [Policy('Account lockout duration', minutes('unlock_time'), 'number', 'minutes', 'Account is locked out for:'),
            number_policy('Account lockout threshold', 'invalid logon attempts', n, 'Account will not lock out:', 'Account will lock out after:'),
            Policy('Reset account lockout counter after', minutes('fail_interval'), 'number', 'minutes', 'Reset account lockout counter after:')]


def audit_policies():
    return [Policy(n, v, 'audit') for n, v in AUDIT]


def rights():
    admin, none = ['Administrators'], []
    both = ['Administrators', 'Users']
    return [Policy(n, v, 'rights') for n, v in (
        ('Access this computer from the network', none),
        ('Act as part of the operating system', none),
        ('Add workstations to domain', none),
        ('Back up files and directories', admin),
        ('Bypass traverse checking', admin),
        ('Change the system time', polkit('org.freedesktop.timedate1.set-time')),
        ('Create a pagefile', admin),
        ('Create a token object', none),
        ('Create permanent shared objects', none),
        ('Debug programs', admin if read('/proc/sys/kernel/yama/ptrace_scope').strip() != '0' else both),
        ('Deny access to this computer from the network', none),
        ('Deny logon as a batch job', none),
        ('Deny logon as a service', none),
        ('Deny logon locally', none),
        ('Enable computer and user accounts to be trusted for delegation', none),
        ('Force shutdown from a remote system', none),
        ('Generate security audits', admin),
        ('Increase quotas', admin),
        ('Increase scheduling priority', admin),
        ('Load and unload device drivers', admin),
        ('Lock pages in memory', none),
        ('Log on as a batch job', both),
        ('Log on as a service', none),
        ('Log on locally', both),
        ('Manage auditing and security log', admin),
        ('Modify firmware environment values', admin),
        ('Profile single process', admin if int(read('/proc/sys/kernel/perf_event_paranoid').strip() or 2) > 2 else both),
        ('Profile system performance', admin),
        ('Remove computer from docking station', both),
        ('Replace a process level token', none),
        ('Restore files and directories', admin),
        ('Shut down the system', polkit('org.freedesktop.login1.power-off')),
        ('Synchronize directory service data', none),
        ('Take ownership of files or other objects', admin))]


def swap_is_memory():
    """True if what was paged out is gone when the computer is off: the paging file is in the memory itself"""
    swaps = [line.split()[0] for line in read('/proc/swaps').splitlines()[1:] if line.strip()]
    return all(os.path.basename(s).startswith('zram') for s in swaps)


def options():
    signed = read('/sys/module/module/parameters/sig_enforce').strip() == 'Y'
    ntlm = {'yes': 'Send NTLMv2 response only', 'no': 'Send NTLM response only'}[samba('client ntlmv2 auth', 'yes') if samba('client ntlmv2 auth', 'yes') in ('yes', 'no') else 'yes']
    eject = 'Administrators and Interactive Users' if len(polkit('org.freedesktop.udisks2.eject-media')) == 2 else 'Administrators'
    known = {
        'LAN Manager Authentication Level': ('text', ntlm),
        'Allowed to eject removable NTFS media': ('text', eject),
        'Unsigned driver installation behavior': ('text', 'Do not allow installation' if signed else 'Warn but allow installation'),
        'Prompt user to change password before expiration': ('number', login_defs('PASS_WARN_AGE', 7)),
        'Clear virtual memory pagefile when system shuts down': ('choice', swap_is_memory()),
        'Send unencrypted password to connect to third-party SMB servers': ('choice', samba('client plaintext auth', 'no') in ('yes', 'true', '1')),
        'Digitally sign client communication (when possible)': ('choice', samba('client signing', 'default') not in ('disabled', 'off', 'no', 'false', '0')),
        'Digitally sign client communication (always)': ('choice', samba('client signing', 'default') in ('mandatory', 'force', 'required')),
        'Shut down system immediately if unable to log security audits': ('choice', False),
        'Audit the access of global system objects': ('choice', False),
        'Audit use of Backup and Restore privilege': ('choice', False)}
    out = []
    for n in ('Additional restrictions for anonymous connections', 'Allow server operators to schedule tasks (domain controllers only)',
              'Allow system to be shut down without having to log on', 'Allowed to eject removable NTFS media',
              'Amount of idle time required before disconnecting session', 'Audit the access of global system objects',
              'Audit use of Backup and Restore privilege', 'Automatically log off users when logon time expires (local)',
              'Clear virtual memory pagefile when system shuts down', 'Digitally sign client communication (always)',
              'Digitally sign client communication (when possible)', 'Digitally sign server communication (always)',
              'Digitally sign server communication (when possible)', 'Disable CTRL+ALT+DEL requirement for logon',
              'Do not display last user name in logon screen', 'LAN Manager Authentication Level',
              'Message text for users attempting to log on', 'Message title for users attempting to log on',
              'Number of previous logons to cache (in case domain controller is not available)',
              'Prevent system maintenance of computer account password', 'Prevent users from installing printer drivers',
              'Prompt user to change password before expiration', 'Recovery Console: Allow automatic administrative logon',
              'Recovery Console: Allow floppy copy and access to all drives and all folders', 'Rename administrator account',
              'Rename guest account', 'Restrict CD-ROM access to locally logged-on user only',
              'Restrict floppy access to locally logged-on user only',
              'Secure channel: Digitally encrypt or sign secure channel data (always)',
              'Secure channel: Digitally encrypt secure channel data (when possible)',
              'Secure channel: Digitally sign secure channel data (when possible)',
              'Secure channel: Require strong (Windows 2000 or later) session key',
              'Send unencrypted password to connect to third-party SMB servers',
              'Shut down system immediately if unable to log security audits', 'Smart card removal behavior',
              'Strengthen default permissions of global system objects (e.g. Symbolic Links)',
              'Unsigned driver installation behavior', 'Unsigned non-driver installation behavior'):
        if n in LOGON and os.path.exists(GREETER):
            key, when, default = LOGON[n]
            out.append(Policy(n, greeter(key, default) == when, change=lambda on, key=key, when=when: set_logon(key, on == when)))
        elif n in known:
            kind, v = known[n]
            out.append(Policy(n, v, kind, 'days' if kind == 'number' else '', 'Begin prompting this many days before password expires:'))
        else:
            out.append(Policy(n, None))
    return out


def set_logon(key, value):
    return privileged.run('logon-setting', key, 'true' if value else 'false')


class Rights(Gtk.DrawingArea):
    """The list of a user right (window class CHECKLIST_SCE): a name and two boxes that only show"""

    def __init__(self, names):
        super().__init__()
        self.names = names
        self.set_size_request(10, 18 * max(1, len(names)))
        self.connect('draw', self.draw)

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
            for x in (int(width * 0.576), int(width * 0.831)):
                y = 18 * i + 3
                for a, b, w, h, c in ((x, y, 13, 13, 0xffffff), (x, y, 12, 12, 0x808080), (x + 1, y + 1, 11, 11, 0xd4d0c8),
                                      (x + 1, y + 1, 10, 10, 0x404040), (x + 2, y + 2, 9, 9, 0xd4d0c8)):
                    cr.set_source_rgb((c >> 16) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
                    cr.rectangle(a, b, w, h)
                    cr.fill()
                cr.set_source_rgb(.5, .5, .5)               # grey: it cannot be changed here
                for k, yy in enumerate((5, 6, 7, 6, 5, 4, 3)):
                    cr.rectangle(x + 3 + k, y + yy, 1, 3)
                cr.fill()
        return True


def open_policy(win, p, done):
    """The dialog of a policy.  OK changes it where Policy.change is there; else its fields are grey."""
    import tpl
    number_ = {'number': 228, 'choice': 227, 'audit': 226, 'rights': 231, 'text': 230}[p.kind]
    custom = {}
    if p.kind == 'rights':
        custom[305] = lambda _c: w2kui.white_scroller(Rights(p.value))
    d = tpl.dlg(win, 'wsecedit', number_, title='Local Security Policy Setting', custom=custom)
    d.get_style_context().add_class('ment2k-no-letter-keys')
    g = d.page
    tpl.static_icons(g, w2kicons.surface('sec-local', 32))
    g.text(228, p.name)
    text = p.text()
    if p.kind == 'number':
        g.text(331, p.heading)
        g.text(332, p.heading)
        g.text(229, text)
        g.text(234, '' if p.value is None else str(p.value))
        g.text(235, p.unit)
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
        g.text(234, text)
        lock = (234,)
    else:
        lock = (246,)
    if not p.change:
        for cid in lock:
            g.sensitive(cid, False)
    d.show_all()
    if d.run() == tpl.OK and p.change and g.check(237) != p.value:
        on = g.check(237)
        d.destroy()

        def after(res):
            ok, err = res if isinstance(res, tuple) else (False, str(res))
            if not ok and err:
                w2kui.msgbox(win, err, 'Local Security Settings', 'error')
            done()
        w2kui.bg(p.change, after, on)
        return
    d.destroy()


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


class FolderView(mmc.ChildrenView):
    def __init__(self, win, node):
        super().__init__(win, node, [('Name', 200), ('Description', 260)])

    def row_values(self, c):
        return [c.title, c.desc]


def make_node():
    agents = mmc.Node('Encrypted Data Recovery Agents', 'folder', children=[], view=EmptyView, help_text=HELP)
    agents.columns = [('Issued To', 120), ('Issued By', 120), ('Expiration Date', 100), ('Intended Purposes', 120)]
    ipsec = mmc.Node('IP Security Policies on Local Machine', 'sec-policy', children=[], view=EmptyView,
                     desc='Internet Protocol Security (IPSec) Administration. Manage IPSec policies for secure communication with other computers.',
                     help_text=HELP)
    ipsec.columns = [('Name', 150), ('Description', 250), ('Policy Assigned', 90)]
    return mmc.Node('Security Settings', 'sec-folder', view=FolderView, help_text=HELP, children=[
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
