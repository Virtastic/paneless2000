"""Security Templates and Security Configuration and Analysis (wsecedit.dll).

A template is a file of the form Windows writes (.inf: [System Access], [Event Audit], [Registry Values], [Privilege Rights]); those that
come with the system are our own, in C:\\WINNT\\security\\templates, and hold only settings this system has. They can be looked at, changed and
kept. Analyze Computer Now compares a template with the values Local Security Policy reads (snap_secpol). Configure Computer Now, and Import
Policy of Local Security Policy, set what Local Security Policy can change, with one question for the password, everything or nothing
(snap_secpol.change_all); what this system has nothing for stays as it is and the log says so. A database (.sdb) is our own file: the template taken in, and what the last analysis found."""
import configparser
import json
import os
import re
import sys
import time

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

import devpages  # noqa: E402
import mmc  # noqa: E402
import snap_secpol as secpol  # noqa: E402
import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402
import paneless_region as region  # noqa: E402

SYSTEM = '/usr/share/paneless/drive-c/WINNT/security/templates'
CONF = os.path.expanduser('~/.config/paneless/sectmpl.ini')
TEMPLATES, ANALYSIS = 'Security Templates', 'Security Configuration and Analysis'
NOTDEF, NOTDONE = 'Not defined', 'Not Analyzed'
HELP = {TEMPLATES: 'Security Templates\n\nShows the security templates of this computer and lets you change them. A template by itself changes nothing.',
        ANALYSIS: 'Security Configuration and Analysis\n\nCompares the security settings of this computer with a security template. Open a database, '
                  'import a template and click Analyze Computer Now. Configure Computer Now changes the settings to those of the template.'}
CV, LM = 'MACHINE\\System\\CurrentControlSet\\', 'MACHINE\\Software\\Microsoft\\'
WINLOGON, POLICIES = LM + 'Windows NT\\CurrentVersion\\Winlogon\\', LM + 'Windows\\CurrentVersion\\Policies\\System\\'
SERVER, CLIENT, NETLOGON = (CV + 'Services\\%s\\Parameters\\' % s for s in ('LanManServer', 'LanmanWorkstation', 'Netlogon'))
# name of the option: its place in the registry and its type there (1 text, 3 binary, 4 number), as sceregvl.inf has them
REGISTRY = {
    'Additional restrictions for anonymous connections': (CV + 'Control\\Lsa\\RestrictAnonymous', 4),
    'Allow server operators to schedule tasks (domain controllers only)': (CV + 'Control\\Lsa\\SubmitControl', 4),
    'Allow system to be shut down without having to log on': (POLICIES + 'ShutdownWithoutLogon', 4),
    'Allowed to eject removable NTFS media': (WINLOGON + 'AllocateDASD', 1),
    'Amount of idle time required before disconnecting session': (SERVER + 'AutoDisconnect', 4),
    'Audit the access of global system objects': (CV + 'Control\\Lsa\\AuditBaseObjects', 4),
    'Audit use of Backup and Restore privilege': (CV + 'Control\\Lsa\\FullPrivilegeAuditing', 3),
    'Automatically log off users when logon time expires (local)': (SERVER + 'EnableForcedLogOff', 4),
    'Clear virtual memory pagefile when system shuts down': (CV + 'Control\\Session Manager\\Memory Management\\ClearPageFileAtShutdown', 4),
    'Digitally sign client communication (always)': (CLIENT + 'RequireSecuritySignature', 4),
    'Digitally sign client communication (when possible)': (CLIENT + 'EnableSecuritySignature', 4),
    'Digitally sign server communication (always)': (SERVER + 'RequireSecuritySignature', 4),
    'Digitally sign server communication (when possible)': (SERVER + 'EnableSecuritySignature', 4),
    'Disable CTRL+ALT+DEL requirement for logon': (POLICIES + 'DisableCAD', 4),
    'Do not display last user name in logon screen': (POLICIES + 'DontDisplayLastUserName', 4),
    'LAN Manager Authentication Level': (CV + 'Control\\Lsa\\LmCompatibilityLevel', 4),
    'Message text for users attempting to log on': (POLICIES + 'LegalNoticeText', 1),
    'Message title for users attempting to log on': (POLICIES + 'LegalNoticeCaption', 1),
    'Number of previous logons to cache (in case domain controller is not available)': (WINLOGON + 'CachedLogonsCount', 1),
    'Prevent system maintenance of computer account password': (NETLOGON + 'DisablePasswordChange', 4),
    'Prevent users from installing printer drivers': (CV + 'Control\\Print\\Providers\\LanMan Print Services\\Servers\\AddPrinterDrivers', 4),
    'Prompt user to change password before expiration': (WINLOGON + 'PasswordExpiryWarning', 4),
    'Recovery Console: Allow automatic administrative logon': (LM + 'Windows NT\\CurrentVersion\\Setup\\RecoveryConsole\\SecurityLevel', 4),
    'Recovery Console: Allow floppy copy and access to all drives and all folders': (LM + 'Windows NT\\CurrentVersion\\Setup\\RecoveryConsole\\SetCommand', 4),
    'Restrict CD-ROM access to locally logged-on user only': (WINLOGON + 'AllocateCDRoms', 1),
    'Restrict floppy access to locally logged-on user only': (WINLOGON + 'AllocateFloppies', 1),
    'Secure channel: Digitally encrypt or sign secure channel data (always)': (NETLOGON + 'RequireSignOrSeal', 4),
    'Secure channel: Digitally encrypt secure channel data (when possible)': (NETLOGON + 'SealSecureChannel', 4),
    'Secure channel: Digitally sign secure channel data (when possible)': (NETLOGON + 'SignSecureChannel', 4),
    'Secure channel: Require strong (Windows 2000 or later) session key': (NETLOGON + 'RequireStrongKey', 4),
    'Send unencrypted password to connect to third-party SMB servers': (CLIENT + 'EnablePlainTextPassword', 4),
    'Shut down system immediately if unable to log security audits': (CV + 'Control\\Lsa\\CrashOnAuditFail', 4),
    'Smart card removal behavior': (WINLOGON + 'ScRemoveOption', 1),
    'Strengthen default permissions of global system objects (e.g. Symbolic Links)': (CV + 'Control\\Session Manager\\ProtectionMode', 4),
    'Unsigned driver installation behavior': (LM + 'Driver Signing\\Policy', 3),
    'Unsigned non-driver installation behavior': (LM + 'Non-Driver Signing\\Policy', 3)}
SECEDIT = {'Rename administrator account': 'NewAdministratorName', 'Rename guest account': 'NewGuestName'}      # these two are in [System Access]
PRIVILEGES = {
    'Access this computer from the network': 'SeNetworkLogonRight', 'Act as part of the operating system': 'SeTcbPrivilege',
    'Add workstations to domain': 'SeMachineAccountPrivilege', 'Back up files and directories': 'SeBackupPrivilege',
    'Bypass traverse checking': 'SeChangeNotifyPrivilege', 'Change the system time': 'SeSystemtimePrivilege', 'Create a pagefile': 'SeCreatePagefilePrivilege',
    'Create a token object': 'SeCreateTokenPrivilege', 'Create global objects': 'SeCreateGlobalPrivilege',
    'Create permanent shared objects': 'SeCreatePermanentPrivilege', 'Debug programs': 'SeDebugPrivilege',
    'Deny access to this computer from the network': 'SeDenyNetworkLogonRight', 'Deny logon as a batch job': 'SeDenyBatchLogonRight',
    'Deny logon as a service': 'SeDenyServiceLogonRight', 'Deny logon locally': 'SeDenyInteractiveLogonRight',
    'Enable computer and user accounts to be trusted for delegation': 'SeEnableDelegationPrivilege',
    'Force shutdown from a remote system': 'SeRemoteShutdownPrivilege', 'Generate security audits': 'SeAuditPrivilege',
    'Impersonate a client after authentication': 'SeImpersonatePrivilege', 'Increase quotas': 'SeIncreaseQuotaPrivilege',
    'Increase scheduling priority': 'SeIncreaseBasePriorityPrivilege', 'Load and unload device drivers': 'SeLoadDriverPrivilege',
    'Lock pages in memory': 'SeLockMemoryPrivilege', 'Log on as a batch job': 'SeBatchLogonRight', 'Log on as a service': 'SeServiceLogonRight',
    'Log on locally': 'SeInteractiveLogonRight', 'Manage auditing and security log': 'SeSecurityPrivilege',
    'Modify firmware environment values': 'SeSystemEnvironmentPrivilege', 'Profile single process': 'SeProfileSingleProcessPrivilege',
    'Profile system performance': 'SeSystemProfilePrivilege', 'Remove computer from docking station': 'SeUndockPrivilege',
    'Replace a process level token': 'SeAssignPrimaryTokenPrivilege', 'Restore files and directories': 'SeRestorePrivilege',
    'Shut down the system': 'SeShutdownPrivilege', 'Synchronize directory service data': 'SeSyncAgentPrivilege',
    'Take ownership of files or other objects': 'SeTakeOwnershipPrivilege'}
SIDS = {'S-1-5-32-544': 'Administrators', 'S-1-5-32-545': 'Users', 'S-1-5-32-546': 'Guests', 'S-1-5-32-547': 'Power Users',
        'S-1-5-32-551': 'Backup Operators', 'S-1-5-32-552': 'Replicator', 'S-1-1-0': 'Everyone', 'S-1-5-11': 'Authenticated Users',
        'S-1-5-4': 'INTERACTIVE', 'S-1-5-2': 'NETWORK', 'S-1-5-18': 'SYSTEM'}


class Item:
    """One policy: where it stands in a template, and how it is written there"""

    def __init__(self, name, section, key, kind, unit='', data=None, top=99999, regtype=0):
        self.name, self.section, self.key, self.kind, self.unit, self.data, self.top, self.regtype = name, section, key, kind, unit, data, top, regtype

    def read(self, inf):
        """The value in a template, None when it is not defined there"""
        v = inf.get(self.section, self.key)
        if v is None:
            return None
        if self.regtype:
            v = v.partition(',')[2]
        v = v.strip().strip('"')
        if self.kind == 'text':
            return v
        if self.kind == 'rights':
            return [SIDS.get(w.lstrip('*'), w.lstrip('*')) for w in (x.strip() for x in v.split(',')) if w]
        if not re.fullmatch(r'-?\d{1,9}', v):
            return None
        n = max(0, int(v))                                  # -1: never, for ever
        if self.kind == 'choice':
            return n != 0
        if self.kind == 'audit':
            return n & 3
        return n if self.kind == 'number' or n < len(self.data) else None

    def write(self, inf, value):
        if value is None:
            return inf.set(self.section, self.key, None)
        v = ','.join(value) if self.kind == 'rights' else str(value) if self.kind == 'text' else str(int(value))
        if self.kind == 'text' and (self.section == 'System Access' or self.regtype):
            v = '"%s"' % v.replace('"', '')
        inf.set(self.section, self.key, ('%d,%s' % (self.regtype, v)) if self.regtype else v)

    def text(self, value):
        return secpol.Policy(self.name, value, self.kind, self.unit, data=self.data).text()


def system_access(*rows):
    return [Item(n, 'System Access', k, kind, unit, top=top) for n, k, kind, unit, top in rows]


def _options():
    out = []
    for n, kind, more in secpol.OPTIONS:
        kind = ('choice', 'number', 'text', 'list')[kind]
        unit, data = more[0] if kind == 'number' else '', more if kind == 'list' else None
        if n in SECEDIT:
            out.append(Item(n, 'System Access', SECEDIT[n], kind))
        else:
            out.append(Item(n, 'Registry Values', REGISTRY[n][0], kind, unit, data, regtype=REGISTRY[n][1]))
    return out


# the lists, with the function of Local Security Policy that reads what the computer has
LISTS = {
    'Password Policy': (system_access(
        ('Enforce password history', 'PasswordHistorySize', 'number', 'passwords remembered', 24), ('Maximum password age', 'MaximumPasswordAge', 'number', 'days', 999),
        ('Minimum password age', 'MinimumPasswordAge', 'number', 'days', 998), ('Minimum password length', 'MinimumPasswordLength', 'number', 'characters', 14),
        ('Passwords must meet complexity requirements', 'PasswordComplexity', 'choice', '', 0),
        ('Store password using reversible encryption for all users in the domain', 'ClearTextPassword', 'choice', '', 0)), secpol.password_policies),
    'Account Lockout Policy': (system_access(
        ('Account lockout duration', 'LockoutDuration', 'number', 'minutes', 99999), ('Account lockout threshold', 'LockoutBadCount', 'number', 'invalid logon attempts', 999),
        ('Reset account lockout counter after', 'ResetLockoutCount', 'number', 'minutes', 99999)), secpol.lockout_policies),
    'Audit Policy': ([Item(n, 'Event Audit', k, 'audit') for n, k in (
        ('Audit account logon events', 'AuditAccountLogon'), ('Audit account management', 'AuditAccountManage'), ('Audit directory service access', 'AuditDSAccess'),
        ('Audit logon events', 'AuditLogonEvents'), ('Audit object access', 'AuditObjectAccess'), ('Audit policy change', 'AuditPolicyChange'),
        ('Audit privilege use', 'AuditPrivilegeUse'), ('Audit process tracking', 'AuditProcessTracking'), ('Audit system events', 'AuditSystemEvents'))],
        secpol.audit_policies),
    'User Rights Assignment': ([Item(n, 'Privilege Rights', k, 'rights') for n, k in sorted(PRIVILEGES.items())], secpol.rights),
    'Security Options': (_options(), secpol.options)}


# ---- files

class Inf:
    """A template file.  What this program does not know stays in it as it is."""

    def __init__(self, text=''):
        self.sections = []                                  # [name, lines]
        for line in text.splitlines():
            m = re.fullmatch(r'\s*\[([^\]]+)\]\s*', line)
            if m:
                self.sections.append([m.group(1).strip(), []])
            elif self.sections:
                self.sections[-1][1].append(line.rstrip())

    def lines(self, section):
        return next((s[1] for s in self.sections if s[0].lower() == section.lower()), [])

    @staticmethod
    def _key(line):
        k, eq, v = line.partition('=')
        return (k.strip().strip('"').lower(), v.strip()) if eq and not line.lstrip().startswith(';') else (None, '')

    def get(self, section, key):
        return next((v for k, v in map(self._key, self.lines(section)) if k == key.lower()), None)

    def set(self, section, key, value):
        got = next((s for s in self.sections if s[0].lower() == section.lower()), None)
        if got is None:
            if value is None:
                return
            got = [section, []]
            self.sections.append(got)
        at = next((i for i, x in enumerate(got[1]) if self._key(x)[0] == key.lower()), None)
        if value is None:
            if at is not None:
                del got[1][at]
        elif at is not None:
            got[1][at] = '%s = %s' % (key, value)
        else:
            got[1].append('%s = %s' % (key, value))

    def description(self):
        d = next((x.strip() for x in self.lines('Profile Description') if x.strip() and not x.lstrip().startswith(';')), '')
        d = re.sub(r'^Description\s*=\s*', '', d, flags=re.I).strip('"')
        return (self.get('Strings', d.strip('%')) or '').strip('"') if re.fullmatch('%[^%]+%', d) else d

    def describe(self, text):
        text = ' '.join(text.split())
        got = next((s for s in self.sections if s[0].lower() == 'profile description'), None)
        if got is None:
            got = ['Profile Description', []]
            self.sections.insert(0, got)
        got[1][:] = [text]

    def text(self):
        if not self.lines('Version'):
            self.sections.append(['Version', ['signature="$CHICAGO$"', 'Revision=1']])
        out = []
        for name, lines in self.sections:
            while lines and not lines[-1]:
                lines = lines[:-1]
            out += ['[%s]' % name] + lines + ['']
        return '\r\n'.join(out)


def read_inf(path):
    with open(path, 'rb') as f:
        raw = f.read(4 << 20)
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        text = raw.decode('utf-16', 'replace')
    else:
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('cp1252', 'replace')
    inf = Inf(text)
    if not inf.sections:
        raise ValueError('empty')
    return inf


def write_file(path, text):
    tmp = path + '.tmp%d' % os.getpid()
    try:
        with open(tmp, 'wb') as f:
            f.write(text.encode('ascii') if text.isascii() else b'\xff\xfe' + text.encode('utf-16-le'))
        os.replace(tmp, path)
    except OSError:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def own_folder(name):
    """My Documents\\Security\\NAME, where Windows puts the databases and logs of a user"""
    return os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser('~'), 'Security', name)


def paths(new=None):
    c = configparser.ConfigParser(interpolation=None)
    try:
        c.read(CONF, encoding='utf-8')
    except configparser.Error:
        pass
    if new is None:
        got = [p for _k, p in sorted(c.items('paths'))] if c.has_section('paths') else []
        return ([] if c.getboolean('view', 'nosystem', fallback=False) else [SYSTEM]) + [p for p in got if p != SYSTEM]
    if not c.has_section('view'):
        c.add_section('view')
    c.set('view', 'nosystem', str(SYSTEM not in new))
    c.remove_section('paths')
    c.add_section('paths')
    for i, p in enumerate(p for p in new if p != SYSTEM):
        c.set('paths', '%03d' % i, p)
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, 'w', encoding='utf-8') as f:
        c.write(f)


def choose(win, title, action, ok, kind=None, folder=None, name=None, ask=True):
    """The common dialog; the path or None"""
    d = Gtk.FileChooserDialog(title=title, transient_for=win.top, action=action)
    d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, ok, Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    for label, pattern in ([kind] if kind else []) + ([('All Files (*.*)', '*')] if kind and kind[1] == '*.sdb' else []):
        f = Gtk.FileFilter()
        f.set_name(label)
        f.add_pattern(pattern)
        d.add_filter(f)
    if folder and os.path.isdir(folder):
        d.set_current_folder(folder)
    if action == Gtk.FileChooserAction.SAVE:
        d.set_do_overwrite_confirmation(kind is not None and ask)
        d.set_current_name(name or '')
    p = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    if p and kind and action == Gtk.FileChooserAction.SAVE and not os.path.splitext(p)[1]:
        p += kind[1][1:]
    return p


def choose_import(win):
    """Import Template, with its own box below the file name -> (path or None, clear the database first)"""
    sys.path.append('/usr/lib/paneless-accessories')
    from w2k import filetools
    out = filetools.run_modal([filetools.HELPER, '--mode', 'open', '--parent', 'x11:%x' % win.top.get_window().get_xid(), '--title', 'Import Template',
                               '--folder', SYSTEM, '--filter-variant', repr((INF[0], [(0, INF[1])])),
                               '--choice', 'clear\tClear this database before importing\tfalse'])
    got = dict(x.split(' ', 1) for x in out[1:] if ' ' in x) if out and out[0] == 'OK' else {}
    return got.get('PATH'), got.get('CHOICE', '').endswith('\ttrue')


INF, SDB = ('Security Template (.inf)', '*.inf'), ('Security Database Files (*.sdb)', '*.sdb')


# ---- the lists

class Store:
    """What a list shows: a template, or the template of a database with the values an analysis found"""

    def __init__(self, inf, analysis=False):
        self.inf, self.analysis, self.dirty = inf, analysis, False
        self.found = {}                                     # {name: value of the computer}


class PolicyList(mmc.ListView):
    def __init__(self, win, node):
        self.store_ = node.store
        super().__init__(win, node, [('Policy', 230)] + ([('Database Setting', 130)] if node.store.analysis else []) + [('Computer Setting', 130)])
        self.fill()

    def fill(self):
        keep = self.selected().name if self.selected() else None
        s, rows = self.store_, []
        for i in LISTS[self.node.title][0]:
            v = i.read(s.inf)
            if not s.analysis:
                rows.append(('sec-item', [i.name, i.text(v)], i))
                continue
            has = s.found.get(i.name)
            rows.append(('sec-item' if v is None else 'sec-item-ok' if same(i, v, has) else 'sec-item-x', [i.name, i.text(v), i.text(has)], i))
        self.set_rows(rows)
        for r in self.store:
            if r[1] == keep:
                self.select(r)
        self.win.update_ui()

    def actions(self):
        return [('_Security...', lambda: self.activate(self.selected()), self.selected() is not None)]

    def activate(self, payload):
        if payload is not None and edit(self.win.top, self.store_, payload):
            self.store_.dirty = True
            watch(self.win, self.node)
            self.fill()


def same(item, a, b):
    if item.kind == 'text':
        return (a or '') == (b or '')
    if b is None:
        return False
    return sorted(x.lower() for x in a) == sorted(x.lower() for x in b) if item.kind == 'rights' else a == b


class FileList(mmc.ListView):
    """A part of a template this system has no settings for: what the file says, only to look at"""

    def __init__(self, win, node):
        super().__init__(win, node, node.columns)
        self.set_rows([(node.mark, row, None) for row in node.rows()])


def fields(line):
    """A line of [Service General Setting], [Registry Keys] or [File Security]"""
    return [x.strip().strip('"') for x in re.findall(r'"[^"]*"|[^,]+', line)]


def part(store, title, desc, icon, columns, rows):
    n = mmc.Node(title, icon, children=[], view=FileList, desc=desc, help_text=title)
    n.columns, n.mark, n.rows = columns, icon if icon != 'sec-policy' else 'sec-item', rows
    return n


def areas(store):
    def policy(title):
        n = mmc.Node(title, 'sec-policy', children=[], view=PolicyList, help_text=title)
        n.store = store
        return n

    def content(section):
        return [x for x in store.inf.lines(section) if x.strip() and not x.lstrip().startswith(';')]
    done = [NOTDONE] if store.analysis else []
    more = [('Database Setting', 110), ('Computer Setting', 110)] if store.analysis else [('Computer Setting', 110)]

    def events():
        out = []
        for name, sec in (('application', 'Application Log'), ('security', 'Security Log'), ('system', 'System Log')):
            how = {'0': 'As needed', '1': 'By days', '2': 'Manually'}.get(store.inf.get(sec, 'AuditLogRetentionPeriod'), NOTDEF)
            size, days = store.inf.get(sec, 'MaximumLogSize'), store.inf.get(sec, 'RetentionDays')
            out += [['Maximum %s log size' % name, size + ' kilobytes' if size else NOTDEF] + done,
                    ['Retain %s log' % name, days + ' days' if days else NOTDEF] + done, ['Retention method for %s log' % name, how] + done]
        return sorted(out)

    def groups():
        got = {}
        for x in content('Group Membership'):
            k, _eq, v = x.partition('=')
            g, _u, what = k.strip().rpartition('__')
            got.setdefault(SIDS.get(g.lstrip('*'), g), {})[what.lower()] = ','.join(SIDS.get(w.strip().lstrip('*'), w.strip()) for w in v.split(',') if w.strip())
        return [[g, m.get('members', ''), m.get('memberof', '')] for g, m in sorted(got.items())]
    return [
        mmc.Node('Account Policies', 'sec-policy', view=secpol.FolderView, desc='Password and account lockout policies', help_text='Account Policies',
                 children=[policy('Password Policy'), policy('Account Lockout Policy')]),
        mmc.Node('Local Policies', 'sec-policy', view=secpol.FolderView, desc='Auditing, user rights and security options policies', help_text='Local Policies',
                 children=[policy('Audit Policy'), policy('User Rights Assignment'), policy('Security Options')]),
        mmc.Node('Event Log', 'sec-policy', view=secpol.FolderView, desc='Event Log settings and Event Viewer', help_text='Event Log',
                 children=[part(store, 'Settings for Event Logs', '', 'sec-policy', [('Policy', 230)] + more, events)]),
        part(store, 'Restricted Groups', 'Restricted Groups', 'sec-groups', [('Group Name', 180), ('Members', 150), ('Member Of', 150)], groups),
        part(store, 'System Services', 'System service settings', 'sec-services', [('Service Name', 180), ('Startup', 110)],
             lambda: [[f[0], {'2': 'Automatic', '3': 'Manual', '4': 'Disabled'}.get((f + [''])[1], NOTDEF)] for f in map(fields, content('Service General Setting'))]),
        part(store, 'Registry', 'Registry security settings', 'sec-registry', [('Object Name', 400)], lambda: [[fields(x)[0]] for x in content('Registry Keys')]),
        part(store, 'File System', 'File security settings', 'sec-files', [('Object Name', 400)], lambda: [[fields(x)[0]] for x in content('File Security')])]


# ---- the dialog of a policy

class Accounts(Gtk.ScrolledWindow):
    """The names of a right with two boxes: in the database (can be changed), on the computer (only shows)"""

    def __init__(self):
        super().__init__(shadow_type=Gtk.ShadowType.IN)
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.rows = Gtk.ListStore(str, bool, bool)
        tv = self.tv = Gtk.TreeView(model=self.rows, headers_visible=False, enable_search=False)
        name = Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0)
        name.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        name.set_fixed_width(170)
        tv.append_column(name)
        for i in (1, 2):
            r = Gtk.CellRendererToggle(activatable=i == 1, sensitive=i == 1)
            c = Gtk.TreeViewColumn('', r, active=i)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(94)
            tv.append_column(c)
            if i == 1:
                r.connect('toggled', lambda _r, path: self.flip(path))
        tv.connect('key-press-event', lambda _t, ev: ev.string == ' ' and self.flip(tv.get_cursor()[0]))
        self.add(tv)

    def flip(self, path):
        if path is not None:
            self.rows[path][1] = not self.rows[path][1]
        return True


def add_names(parent, have):
    sys.path.append('/usr/lib/paneless/cpl2')
    import aclui
    return [n for n in (aclui.shown(w).split(' (')[0] for w in aclui.pick(parent, 'Select Users or Groups') or []) if n not in have]


def edit(parent, store, item):
    """The dialog of a policy: True when the template (or the database) was changed.  It never changes the computer."""
    an, kind, value = store.analysis, item.kind, item.read(store.inf)
    number = {'number': (181, 168), 'choice': (182, 169), 'audit': (180, 170), 'rights': (106, 191), 'text': (183, 167), 'list': (236, 237)}[kind][an]
    d = tpl.dlg(parent, 'wsecedit', number, custom={305: lambda _c: Accounts()} if kind == 'rights' and an else None)
    d.get_style_context().add_class('paneless-no-letter-keys')
    g = d.page
    tpl.static_icons(g, w2kicons.surface('sec-analysis' if an else 'sec-template', 32))
    g.text(228, item.name)
    if an:
        g.text(229, item.text(store.found.get(item.name)))
        if kind == 'audit':
            g.w[301].get_buffer().set_text(item.text(store.found.get(item.name))) if isinstance(g.w[301], Gtk.TextView) else g.text(301, item.text(store.found.get(item.name)))
    names, fields_ = [], []
    if kind == 'number':
        edit_id = 234 if an else 275
        fields_ = [edit_id, 233, 235, 332 if an else 316]
        g.text(fields_[3], item.name + ':')
        if an:
            g.text(331, item.name + ':')
        g.text(235, item.unit)
        g.updown(233, edit_id, 0, item.top)
        g.w[edit_id].set_max_length(len(str(item.top)))
        g.text(edit_id, '' if value is None else str(value))
        read = lambda: min(int(g.text(edit_id)), item.top) if g.text(edit_id).isdigit() else 0  # noqa: E731
    elif kind == 'choice':
        fields_ = [237, 238]
        g.check(238 if value is False else 237, True)
        read = lambda: g.check(237)  # noqa: E731
    elif kind == 'audit':
        fields_ = [243, 244] if an else [271, 272]
        g.check(fields_[0], (value or 0) & 1)
        g.check(fields_[1], (value or 0) & 2)
        read = lambda: g.check(fields_[0]) + 2 * g.check(fields_[1])  # noqa: E731
    elif kind == 'text':
        fields_ = [234 if an else 283]
        g.text(fields_[0], value or '')
        read = lambda: g.text(fields_[0])  # noqa: E731
    elif kind == 'list':
        fields_ = [343]
        g.combo(343, list(item.data))
        g.w[343].set_active(value or 0)
        read = lambda: g.w[343].get_active()  # noqa: E731
    elif an:
        fields_ = [246, 305]
        box, has = g.w[305], store.found.get(item.name) or []
        for n in sorted(set(value or []) | set(has), key=str.lower):
            box.rows.append([n, n in (value or []), n in has])

        def more():
            for n in add_names(d, [r[0] for r in box.rows]):
                box.rows.append([n, True, False])
        g.click(246, more)
        read = lambda: [r[0] for r in box.rows if r[1]]  # noqa: E731
    else:
        fields_ = [287, 246, 247]
        names[:] = value or []
        view = tpl.listbox(g, 287, names)[0]
        view.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)

        def state(*_):
            g.sensitive(247, g.check(304) and view.get_selection().count_selected_rows() > 0)

        def more():
            names.extend(add_names(d, names))
            tpl.listbox(g, 287, names)

        def less():
            _m, rows = view.get_selection().get_selected_rows()
            gone = {r.get_indices()[0] for r in rows}
            names[:] = [n for i, n in enumerate(names) if i not in gone]
            tpl.listbox(g, 287, names)
            state()
        view.get_selection().connect('changed', state)
        g.click(246, more)
        g.click(247, less)
        read = lambda: list(names)  # noqa: E731

    def define(*_):
        for c in fields_:
            g.sensitive(c, g.check(304))
        if kind == 'rights' and not an:
            state()
    g.check(304, value is not None)
    g.w[304].connect('toggled', define)
    define()
    d.show_all()
    ok = d.run() == tpl.OK
    new = read() if g.check(304) else None
    changes = [(item, new)]
    if ok and new != value and item.key == 'LockoutBadCount':
        changes = suggest(d, store, item, new)
    d.destroy()
    if not ok or new == value or not changes:
        return False
    for i, v in changes:
        i.write(store.inf, v)
    return True


def suggest(parent, store, item, new):
    """The threshold brings the two times with it (wsecedit.dll 238 Suggested Value Changes)"""
    others = [i for i in LISTS['Account Lockout Policy'][0] if i is not item]
    want = [(i, 30 if new else None) for i in others if (i.read(store.inf) is None) == bool(new)]
    if not want:
        return [(item, new)]
    d = tpl.dlg(parent, 'wsecedit', 238)
    g = d.page
    g.text(345, g.text(345).replace('%s', item.name, 1).replace('%s', item.text(new), 1))
    lst = Gtk.ListStore(str, str, str)
    for i, v in want:
        lst.append([i.name, i.text(i.read(store.inf)), i.text(v)])
    tv = g.w[344]
    for c in tv.get_columns():
        tv.remove_column(c)
    tv.set_model(lst)
    tv.set_headers_visible(True)
    for k, (title, width) in enumerate((('Policy', 200), ('Current Setting', 120), ('Suggested Setting', 120))):
        c = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=k)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c.set_fixed_width(width)
        tv.append_column(c)
    d.show_all()
    ok = d.run() == tpl.OK
    d.destroy()
    return [(item, new)] + want if ok else []


# ---- Security Templates

class Template(mmc.Node):
    def __init__(self, path, inf):
        self.path, self.store = path, Store(inf)
        super().__init__(os.path.splitext(os.path.basename(path))[0], 'sec-policy', children=areas(self.store), view=TemplateView, desc=inf.description(),
                         help_text=HELP[TEMPLATES])

    def save(self, win, path=None):
        try:
            write_file(path or self.path, self.store.inf.text())
        except OSError:
            w2kui.msgbox(win.top, 'Windows cannot save changed templates.', TEMPLATES, 'error')
            return False
        if path is None or path == self.path:
            self.store.dirty = False
        return True


def template_actions(win, t):
    def save_as():
        p = choose(win, 'Save Template As', Gtk.FileChooserAction.SAVE, '_Save', INF, os.path.dirname(t.path) if os.access(os.path.dirname(t.path), os.W_OK) else own(
            'Templates'), t.title + '.inf')
        if p and t.save(win, p):
            root = t.parent.parent
            here = next((c for c in root.children() if c.path == os.path.dirname(p)), None)
            if here is None:
                return root.add(win, os.path.dirname(p))
            here.reread(win)

    def describe():
        d = tpl.dlg(win.top, 'wsecedit', 218)
        one_line(d, 215)
        d.page.text(215, t.store.inf.description()) if not isinstance(d.page.w[215], Gtk.TextView) else d.page.w[215].get_buffer().set_text(t.store.inf.description())
        d.show_all()
        text = words(d.page, 215) if d.run() == tpl.OK else None
        d.destroy()
        if text is not None and text != t.store.inf.description():
            t.store.inf.describe(text)
            t.store.dirty, t.desc = True, text
            watch(win, t)
            win.view.refresh()

    def delete():
        if w2kui.msgbox(win.top, 'Are you sure you want to delete %s?' % devpages.shown(t.path), TEMPLATES, 'warning', ('_Yes', '_No')) == 0:
            try:
                os.unlink(t.path)
            except OSError as e:
                return w2kui.msgbox(win.top, 'Error 5: Access is denied.' if isinstance(e, PermissionError) else e.strerror, TEMPLATES, 'error')
            win.remove_node(t)
            win.view.refresh()                              # the list may have been here already
    return [('_Save', lambda: (t.save(win), win.update_ui()), t.store.dirty), ('Save _As...', save_as, True), ('Set Descri_ption...', describe, True), mmc.SEP,
            ('_Delete', delete, True)]


def one_line(d, cid):
    """Enter in this field presses OK and Tab goes on (the template has no ES_WANTRETURN)"""
    w = d.page.w[cid]
    if isinstance(w, Gtk.TextView):
        w.set_accepts_tab(False)
        w.connect('key-press-event', lambda _w, ev: ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and (d.response(tpl.OK), True)[1])


def words(page, cid):
    w = page.w[cid]
    if isinstance(w, Gtk.TextView):
        b = w.get_buffer()
        return ' '.join(b.get_text(b.get_start_iter(), b.get_end_iter(), False).split())
    return page.text(cid)


def own(name):
    f = own_folder(name)
    try:
        os.makedirs(f, exist_ok=True)
    except OSError:
        pass
    return f


class TemplateView(secpol.FolderView):
    def refresh(self):
        pass

    def actions(self):
        return super().actions() or template_actions(self.win, self.node)


class PathNode(mmc.Node):
    def __init__(self, path):
        self.path = path
        super().__init__(devpages.shown(path), 'folder', view=PathView, help_text=HELP[TEMPLATES])

    def load_children(self, old=()):
        """The templates of the folder; one that was changed and not saved stays as it is"""
        out = []
        try:
            names = sorted((n for n in os.listdir(self.path) if n.lower().endswith('.inf')), key=str.lower)
        except OSError:
            names = []
        for n in names:
            p = os.path.join(self.path, n)
            keep = next((t for t in old if t.path == p and t.store.dirty), None)
            try:
                out.append(keep or Template(p, read_inf(p)))
            except (OSError, ValueError):
                continue
        return out

    def reread(self, win):
        self._children = self.load_children(self._children or ())
        win.refill_node(self)


class PathView(secpol.FolderView):
    def refresh(self):
        self.set_rows([(c.icon, self.row_values(c), c) for c in self.node.children()])

    def actions(self):
        n, win = self.node, self.win
        if win.on_line() and self.selected() is not None:
            return super().actions() + template_actions(win, self.selected())
        return [('_New Template...', self.new, True), ('_Remove Path', lambda: n.parent.drop(win, n), True), ('Re_fresh', lambda: (n.reread(win), win.select_node(n)), True)]

    def new(self):
        d = tpl.dlg(self.win.top, 'wsecedit', 225)
        one_line(d, 215)
        d.show_all()
        while d.run() == tpl.OK:
            name, inf = d.page.text(341).strip(), Inf()
            if not name:
                w2kui.msgbox(d, 'Enter a new template name.', TEMPLATES, 'error')
                continue
            if re.search(r'[\\/:*?"<>|]', name) or name.startswith('.'):
                w2kui.msgbox(d, 'The template name is not valid.', TEMPLATES, 'error')
                continue
            path = os.path.join(self.node.path, re.sub(r'\.inf$', '', name, flags=re.I) + '.inf')
            if os.path.exists(path) and w2kui.msgbox(d, '%s already exists.\nDo you want to replace it?' % devpages.shown(path), TEMPLATES, 'warning', ('_Yes', '_No'), 1) != 0:
                continue
            inf.describe(words(d.page, 215))
            try:
                write_file(path, inf.text())
            except OSError as e:
                w2kui.msgbox(d, 'Error 5: Access is denied.' if isinstance(e, PermissionError) else e.strerror, TEMPLATES, 'error')
                continue
            self.node.reread(self.win)
            self.win.select_node(self.node)
            break
        d.destroy()


class Root(mmc.Node):
    def __init__(self):
        super().__init__(TEMPLATES, 'secpol', view=RootView, help_text=HELP[TEMPLATES], desc='Security templates defined to configure or analyze a computer.')

    def may_leave(self, win):
        return ask_save(win, [t for p in self.children() if p._children for t in p._children if t.store.dirty])

    def load_children(self):
        return [PathNode(p) for p in paths()]

    def keep(self):
        try:
            paths([c.path for c in self.children()])
        except OSError:
            pass

    def add(self, win, path):
        if all(c.path != path for c in self.children()):
            win.add_node(self, PathNode(path))
            self.keep()

    def drop(self, win, node):
        if ask_save(win, [t for t in node.children() if t.store.dirty]):
            win.remove_node(node)
            self.keep()


class RootView(secpol.FolderView):
    def actions(self):
        return super().actions() or [('_New Template Search Path...', self.new, True)]

    def new(self):
        p = choose(self.win, 'Browse for Folder', Gtk.FileChooserAction.SELECT_FOLDER, '_OK')
        if p:
            self.node.add(self.win, p)


def watch(win, node):
    """Ask about unsaved changes when the window closes; `node` is any item below the snap-in's own"""
    while node.parent is not None and not hasattr(node, 'may_leave'):
        node = node.parent
    may = lambda node=node: node.may_leave(win)  # noqa: E731
    if hasattr(win.top, 'askers'):
        win.top.askers[node] = may
    elif not hasattr(node, 'watched'):
        node.watched = win.top.connect('delete-event', lambda *_: not may())


def ask_save(win, changed):
    """Save Security Templates (186).  False: stay"""
    if not changed:
        return True
    d = tpl.dlg(win.top, 'wsecedit', 186)
    view = tpl.listbox(d.page, 295, [devpages.shown(t.path) for t in changed])[0]
    view.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
    view.get_selection().select_all()
    d.show_all()
    r = d.run()
    rows = {p.get_indices()[0] for p in view.get_selection().get_selected_rows()[1]}
    d.destroy()
    if r == tpl.OK:
        return all([t.save(win) for i, t in enumerate(changed) if i in rows])
    return r != Gtk.ResponseType.DELETE_EVENT


def make_templates():
    return Root()


# ---- Security Configuration and Analysis

START = ('<b><big>Security Configuration and Analysis</big></b>\n\n<b>To Open an Existing Database</b>\n\n'
         '    1.  Right-click the <i>Security Configuration and Analysis</i> scope item\n    2.  Click <b>Open Database</b>\n'
         '    3.  Select a database, and then click <b>Open</b>\n\n<b>To Create a New Database</b>\n\n'
         '    1.  Right-click the <i>Security Configuration and Analysis</i> scope item\n    2.  Click <b>Open Database</b>\n'
         '    3.  Type a new database name, and then click <b>Open</b>\n    4.  Select a security template to import, and then click <b>Open</b>')
CONFIGURED = '\n\nThe computer was configured by the following template.\nAnalysis was not performed.\n'
READY = ('<b><big>%s</big></b>\n\nYou can now configure or analyze your computer by using the security settings in this database.\n\n'
         '<b>To Configure Your Computer</b>\n\n    1.  Right-click the <i>Security Configuration and Analysis</i> scope item\n'
         '    2.  Select <b>Configure Computer Now</b>\n    3.  In the dialog, type the name of the log file you wish to view, and then click <b>OK</b>\n\n'
         '<b>NOTE:</b> After configuration is complete, you must perform an analysis to view the information in your database\n\n'
         '<b>To Analyze Your Computer Security Settings</b>\n\n    1.  Right-click the <i>Security Configuration and Analysis</i> scope item\n'
         '    2.  Select <b>Analyze Computer Now</b>\n    3.  In the dialog, type the log file path, and then click <b>OK</b>\n\n'
         '<b>NOTE:</b> To view the log file created during a configuration or analysis, select <b>View Log File</b> on the <i>Security Configuration and Analysis</i> '
         'context menu.')


class Analysis(mmc.Node):
    def __init__(self):
        super().__init__(ANALYSIS, 'secpol', children=[], view=AnalysisView, help_text=HELP[ANALYSIS],
                         desc='Compares the security settings of this computer with a security template.')
        self.path, self.store, self.done, self.log, self.show_log = None, None, 0, '', False
        self.configured = 0                                 # when the computer was configured from this database, 0 after an analysis

    def load(self, path):
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        inf = Inf(d['template'])
        found = {str(k): v for k, v in dict(d.get('found') or {}).items()}
        self.path, self.store = path, Store(inf, True)
        self.store.found = {i.name: found[i.name] for items, _f in LISTS.values() for i in items if fits(i, found.get(i.name))}
        self.done, self.log = float(d.get('done') or 0), str(d.get('log') or '')
        self.configured = float(d.get('configured') or 0)
        self.arrange()

    def save(self, win):
        try:
            write_file(self.path, json.dumps({'template': self.store.inf.text(), 'found': self.store.found, 'done': self.done,
                                             'configured': self.configured, 'log': self.log}, indent=1))
        except OSError as e:
            w2kui.msgbox(win.top, 'Access to the database is denied.' if isinstance(e, PermissionError) else e.strerror, ANALYSIS, 'error')
            return False
        self.store.dirty = False
        return True

    def arrange(self):
        self._children = areas(self.store) if self.done else []

    def may_leave(self, win):
        if self.store is None or not self.store.dirty:
            return True
        a = w2kui.msgbox(win.top, 'Do you want to save changes to %s?' % devpages.shown(self.path), ANALYSIS, 'warning', ('_Yes', '_No', 'Cancel'))
        return a == 1 or a == 0 and self.save(win)


def fits(item, v):
    if item.kind == 'rights':
        return isinstance(v, list) and all(isinstance(x, str) for x in v)
    return isinstance(v, {'choice': bool, 'text': str}.get(item.kind, int)) and (item.kind != 'list' or 0 <= v < len(item.data)) and (item.kind != 'audit' or 0 <= v <= 3)


def progress(top, configuring=False):
    w = tpl.dlg(top, 'wsecedit', 199, title='Configuring Computer Security' if configuring else None)
    for c in list(range(322, 337)):
        if c not in (330, 331):
            w.page.hide(c)                                   # the areas this system has nothing for are not passed off as done
    if configuring:
        w.page.text(340, 'Configuring:')
    bar = w.page.w.get(321)
    w.step = lambda part: isinstance(bar, Gtk.ProgressBar) and w.get_visible() and bar.set_fraction(part) or False
    w.set_deletable(False)
    w.show_all()
    return w


class AnalysisView(mmc.ResultView):
    def __init__(self, win, node):
        super().__init__(win, node)
        tv = self.tv = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=8, right_margin=8, top_margin=8)
        self.widget = w2kui.white_scroller(tv)
        self.fill()

    def fill(self):
        n, b = self.node, self.tv.get_buffer()
        b.set_text('')
        if n.store and n.show_log:
            return b.set_text(n.log or 'No information is available about the last analysis')
        text = START if n.store is None else READY % GLib.markup_escape_text(devpages.shown(n.path))
        if n.done:
            text += '\n\nLast analysis was performed on\n' + GLib.markup_escape_text(region.stamp(n.done))
        elif n.configured:
            text += CONFIGURED + GLib.markup_escape_text(n.store.inf.description())
        b.insert_markup(b.get_end_iter(), '<span face="Arial" size="10pt">%s</span>' % text, -1)

    def again(self):
        """The tree below the item is another one now"""
        self.win.refill_node(self.node)
        self.win.select_node(self.node)

    def actions(self):
        n = self.node
        have = n.store is not None
        return [('O_pen database...', self.open, True), ('_Analyze Computer Now...', self.analyze, have), ('Con_figure Computer Now...', self.configure, have),
                mmc.SEP, ('_Save', lambda: (n.save(self.win), self.win.update_ui()), have and n.store.dirty),
                ('_Import Template...', self.import_, have), ('_Export Template...', self.export, have), mmc.SEP,
                ('View Log File', self.log, have and bool(n.log), 'check-on' if n.show_log else 'check')]

    def log(self, on):
        if on != self.node.show_log:
            self.node.show_log = on
            self.fill()

    def open(self):
        n = self.node
        if not n.may_leave(self.win):
            return
        p = choose(self.win, 'Open database', Gtk.FileChooserAction.SAVE, '_Open', SDB, own('Database'), '', False)
        if not p:
            return
        if os.path.exists(p):
            try:
                n.load(p)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                return w2kui.msgbox(self.win.top, 'Access to the database is denied.' if isinstance(e, PermissionError) else
                                    'The database is corrupt.', ANALYSIS, 'error')
            return self.again()
        self.take(p)

    def take(self, path):
        """Import Template: into the database, over or instead of what it holds"""
        n, new = self.node, path != self.node.path
        p, clear = choose_import(self.win)
        if not p:
            return
        try:
            inf = read_inf(p)
        except (OSError, ValueError):
            return w2kui.msgbox(self.win.top, 'Windows cannot import the template from %s' % devpages.shown(p), ANALYSIS, 'error')
        if new or n.store is None or clear:
            old = (n.path, n.store, n.done, n.configured, n.log)
            n.path, n.store, n.done, n.configured, n.log = path, Store(inf, True), 0, 0, ''
            if not n.save(self.win):
                n.path, n.store, n.done, n.configured, n.log = old
                return
        else:
            for items, _f in LISTS.values():
                for i in items:
                    if i.read(inf) is not None:
                        i.write(n.store.inf, i.read(inf))
            n.done, n.configured, n.store.found = 0, 0, {}
            n.save(self.win)
        n.show_log = False
        n.arrange()
        self.again()

    def import_(self):
        self.take(self.node.path)

    def export(self):
        p = choose(self.win, 'Export Template To', Gtk.FileChooserAction.SAVE, '_Save', INF, own('Templates'), '')
        if p:
            try:
                write_file(p, self.node.store.inf.text())
            except OSError:
                w2kui.msgbox(self.win.top, 'An error occurred while exporting the stored template.', ANALYSIS, 'error')

    def ask_log(self, dialog):
        """Perform Analysis (215) or Configure System (212): where the log goes, or None"""
        n, top = self.node, self.win.top
        default = os.path.join(own('Logs'), os.path.splitext(os.path.basename(n.path))[0] + '.log')
        d = tpl.dlg(top, 'wsecedit', dialog)
        d.page.text(335, devpages.shown(default))

        def browse():
            p = choose(self.win, 'Locate error log file', Gtk.FileChooserAction.SAVE, '_Open', None, os.path.dirname(default), os.path.basename(default))
            if p:
                d.page.text(335, devpages.shown(p))
        d.page.click(336, browse)
        d.show_all()
        log = None
        while d.run() == tpl.OK:
            log = real(d.page.text(335))
            try:
                with open(log, 'a', encoding='utf-8'):
                    break
            except (OSError, TypeError):
                w2kui.msgbox(d, 'Open Error Log File\n\n%s' % d.page.text(335), ANALYSIS, 'error')
                log = None
        d.destroy()
        return log

    def configure(self):
        n, top = self.node, self.win.top
        log = self.ask_log(212)
        if not log:
            return
        w = progress(top, True)

        def over(res):
            w.destroy()
            if isinstance(res, Exception):
                return w2kui.msgbox(top, 'Windows cannot update the policies.\n\n%s' % res, ANALYSIS, 'error')
            done, err, text, _left = res
            if not done and not err:                         # the question for the password was closed: nothing has happened
                return
            try:
                with open(log, 'a', encoding='utf-8') as f:
                    f.write(text)
            except OSError as e:
                w2kui.msgbox(top, e.strerror, ANALYSIS, 'error')
            n.log = text
            if done:
                n.done, n.configured, n.store.found = 0, time.time(), {}
            n.save(self.win)
            n.arrange()
            self.again()
            if err:
                w2kui.msgbox(top, 'Windows cannot update the policies.\n\n%s' % err, ANALYSIS, 'error')
        w2kui.bg(set_computer, over, n.store.inf, w.step)

    def analyze(self):
        n, top = self.node, self.win.top
        log = self.ask_log(215)
        if not log:
            return
        w = progress(top)
        found, left, lines = {}, list(LISTS), ['-' * 43, region.full(), '----Analysis engine is initialized successfully.----', '',
                                               '----Reading Configuration info...', '', '----Analyze Security Policy...']

        def step(res):
            if isinstance(res, Exception):
                w.destroy()
                return w2kui.msgbox(top, 'Error Analyzing\n\n%s' % res, ANALYSIS, 'error')
            if res:
                title, got = res
                found.update(got)
                lines.append('\tAnalyze %s.' % title.lower())
                for i in LISTS[title][0]:
                    v = i.read(n.store.inf)
                    if v is not None and not same(i, v, found.get(i.name)):
                        lines.append('\t\tMismatch       - %s.' % i.name)
                lines.append('')
            bar = w.page.w.get(321)
            if isinstance(bar, Gtk.ProgressBar):
                bar.set_fraction(1 - len(left) / len(LISTS))
            if left:
                title = left.pop(0)
                return w2kui.bg(lambda: (title, {p.name: p.value for p in LISTS[title][1]() if p.value is not None}), step)
            lines.extend(['----Event Log, Restricted Groups, System Services, Registry and File System are not analyzed.', '', '----Un-initialize analysis engine...'])
            n.store.found, n.done, n.configured, n.log = found, time.time(), 0, '\n'.join(lines) + '\n'
            try:
                with open(log, 'a', encoding='utf-8') as f:
                    f.write(n.log)
            except OSError as e:
                w2kui.msgbox(w, e.strerror, ANALYSIS, 'error')
            n.save(self.win)
            n.arrange()
            w.destroy()
            self.again()
        step(None)


# ---- a template onto the computer

HEADS = {'Password Policy': 'password information', 'Account Lockout Policy': 'account lockout information', 'Audit Policy': 'event audit settings',
         'User Rights Assignment': 'user rights', 'Security Options': 'other policy settings'}


def plan(inf, step=None):
    """What a template means for this computer -> ({policy: new value}, {list: [(policy, 'set', 'same' or 'left')]})"""
    want, said = {}, {}
    times = ('Account lockout duration', 'Reset account lockout counter after')
    for title, (items, now) in LISTS.items():
        have, rows = {p.name: p for p in now()}, said.setdefault(title, [])
        if step:
            GLib.idle_add(step, len(said) / (len(LISTS) + 2))
        for i in items:
            v, p = i.read(inf), have.get(i.name)
            if v is None:
                continue
            if p is not None and same(i, v, p.value):
                rows.append((i.name, 'same'))
            elif p is not None and secpol.takes(p, v):
                want[i.name] = v
                rows.append((i.name, 'set'))
            else:
                rows.append((i.name, 'left'))
        if title == 'Account Lockout Policy' and have:
            limit = 'Account lockout threshold'
            if not want.get(limit, have[limit].value):               # nobody is locked out: the two times mean nothing
                for n in times:
                    want.pop(n, None)
                said[title] = [(n, 'left' if n in times and how == 'set' else how) for n, how in rows]
            elif not have[limit].value:                              # the times that belong to it, as Suggested Value Changes would set them
                more = max(30, want.get(times[1], 30)), min(30, want.get(times[0]) or 30)
                for n, minutes in zip(times, more):
                    if n not in want:
                        want[n] = minutes
                        rows.append((n, 'set'))
    return want, said


def set_computer(inf, step=None):
    """A template onto this computer, everything it can take or nothing -> (done, error text, the log, [policies left as they are])"""
    want, said = plan(inf, step)
    lines = ['-' * 43, region.full(), '----Configuration engine is initialized successfully.----', '', '----Reading Configuration template info...', '',
             '----Configure Security Policy...']
    done, err = secpol.change_all(want) if want else (True, '')
    word = {'set': '\tConfigure %s.', 'same': '\tMatch          - %s.', 'left': '\tNot Configured - %s.'}
    if not done:
        word['set'] = '\tError configuring %s.'
    for title, rows in said.items():
        if not rows:
            continue
        if title == 'User Rights Assignment':
            lines.append('----Configure User Rights...')
        else:
            lines.append('\tConfigure %s.' % HEADS[title] if any(how == 'set' for _n, how in rows) else '\t%s:' % title)
        lines += ['\t' + word[how] % n for n, how in rows] + ['']
    if want and done:
        lines += ['\tSystem Access configuration completed successfully.', '']
    if not done:
        lines += ['\tSystem Access configuration completed with error.', '\t' + ' '.join(err.split()), '']
    lines += ['----Event Log, Restricted Groups, System Services, Registry and File System are not configured.', '', '----Un-initialize configuration engine...']
    return done, err, '\n'.join(lines) + '\n', [n for rows in said.values() for n, how in rows if how == 'left']


LOCAL = 'Local Security Settings'


def import_policy(win):
    """Local Security Policy, Import Policy"""
    p = choose(win, 'Import Policy From', Gtk.FileChooserAction.OPEN, '_Open', INF, SYSTEM)
    if not p:
        return
    try:
        inf = read_inf(p)
    except (OSError, ValueError):
        return w2kui.msgbox(win.top, 'Windows cannot import the template from %s' % devpages.shown(p), LOCAL, 'error')
    if w2kui.msgbox(win.top, 'You are about to import new template information into the local computer policy for this computer.  Doing so will change your '
                    'computer security settings.  Do you want to continue?', LOCAL, 'warning', ('_Yes', '_No'), 1) != 0:
        return
    w = progress(win.top, True)

    def over(res):
        w.destroy()
        if isinstance(res, Exception):
            return w2kui.msgbox(win.top, 'Import Failed\n\n%s' % res, LOCAL, 'error')
        done, err, _text, left = res
        if err:
            w2kui.msgbox(win.top, 'Import Failed\n\n%s' % err, LOCAL, 'error')
        elif done and left:
            w2kui.msgbox(win.top, 'The settings were imported. These settings of the template cannot be changed on this computer:\n\n%s' % '\n'.join(
                left[:12] + ['...'] * (len(left) > 12)), LOCAL, 'info')
    w2kui.bg(set_computer, over, inf, w.step)


def export_policy(win):
    """Local Security Policy, Export Policy: what applies on this computer is what is set on it, so both rows write the same"""
    p = choose(win, 'Export Policy To', Gtk.FileChooserAction.SAVE, '_Save', INF, own('Templates'), '')
    if not p:
        return

    def over(res):
        try:
            if isinstance(res, Exception):
                raise OSError(str(res))
            write_file(p, res.text())
        except OSError:
            w2kui.msgbox(win.top, 'An error occurred while exporting the stored template.', LOCAL, 'error')
    w2kui.bg(fresh, over)


def real(text):
    sys.path.append('/usr/lib/paneless-explorer')
    try:
        import shellns
        return shellns.from_win(text.strip()) if text.strip() else None
    except Exception:                                        # noqa: BLE001
        return None


def make_analysis():
    return Analysis()


def fresh(rights=True, description=''):
    """A template with what this computer has now (how "setup security.inf" was made)"""
    inf = Inf()
    inf.describe(description)
    for title, (items, now) in LISTS.items():
        have = {p.name: p.value for p in now()}
        for i in items:
            if have.get(i.name) is not None and (rights or i.kind != 'rights'):
                i.write(inf, have[i.name])
    return inf


if __name__ == '__main__':
    print(fresh(description=' '.join(sys.argv[1:])).text().replace('\r', ''))
