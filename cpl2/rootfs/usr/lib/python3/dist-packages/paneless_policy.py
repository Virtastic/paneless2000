"""paneless_policy.py: the policies of Group Policy (gpedit.msc) and of the registry's ...\\Policies keys, for every program of ours.

Three layers, the first that says something wins, as in Windows 2000:
  "M:Name" in /etc/paneless/policies.json    Computer Configuration, HKEY_LOCAL_MACHINE
  "Name"   in /etc/paneless/policies.json    User Configuration: everybody who uses this computer
  "Name"   in /etc/paneless/policies.d/UID   HKEY_CURRENT_USER, typed into Registry Editor: this user only
Only paneless-admintools-helper writes these files, with an administrator's password: what is kept from a user, the user cannot take away.
Values: 1 enabled, 0 disabled, another number, a text or a list of texts; false = disabled, for a policy that has only parts.  A file that is
missing or damaged, or a value of the wrong kind, counts as "Not configured".  Names and limits: /usr/share/paneless/policies.json.

Hiding is no protection: like Windows 2000, most of these only keep a command, a page or a drive out of sight or make Windows' own programs refuse.
What a user may read, write or run is decided by the rights of the files."""
import json
import os
import pwd
import re
import shlex

FILE, OWN = '/etc/paneless/policies.json', '/etc/paneless/policies.d/'
KNOWN = '/usr/share/paneless/policies.json'
PROGRAMS = '/usr/share/paneless/startmenu/programs.txt'
MOST = 1 << 20                                      # a larger file is damaged
TEXT = {'DisableTaskMgr': ('Task Manager', 'Task Manager has been disabled by your administrator.'),
        'DisableRegistryTools': ('Registry Editor', 'Registry editing has been disabled by your administrator.'),
        'DisableCMD': ('Command Prompt', 'The command prompt has been disabled by your administrator.'),
        'RestrictAuthorMode': ('Microsoft Management Console', 'Current policies prevent the Microsoft Management Console from opening in '
                               'author mode. Contact your administrator for details.')}
GENERAL = ('Restrictions', 'This operation has been cancelled due to restrictions in effect on this computer. Please contact your '
           'system administrator.')
_read, _names = {}, {}


# ---------------------------------------------------------------- reading
def load(path):
    """{id: value} of one file; read again only when it has changed"""
    try:
        s = os.stat(path)
        mark = (s.st_mtime_ns, s.st_size, s.st_ino)
        if _read.get(path, (None,))[0] != mark:
            d = {}
            if s.st_size <= MOST:
                with open(path, encoding='utf-8') as f:
                    d = json.load(f)
            _read[path] = mark, {k: v for k, v in d.items() if sound(v)} if isinstance(d, dict) else {}
        return _read[path][1]
    except (OSError, ValueError, RecursionError):
        _read.pop(path, None)
        return {}


def sound(v):
    return isinstance(v, (int, str)) or isinstance(v, list) and all(isinstance(x, str) for x in v)


def own_file(uid=None):
    return OWN + str(os.getuid() if uid is None else uid)


def raw(name, uid=None):
    """the value as it is kept, or None"""
    alls = load(FILE)
    for d, n in ((alls, 'M:' + name), (alls, name), (load(own_file(uid)), name)):
        if n in d:
            return d[n]
    return None


def value(name):
    """1 or another number = enabled, 0 = disabled, None = not configured"""
    v = raw(name)
    return int(v) if isinstance(v, int) else None


def on(name):
    return bool(value(name))


def set_(name):
    """a policy says something here (enabled or, with 0, disabled)"""
    return raw(name) is not None


def number(name, low, high):
    """a number between the two, or None"""
    v = raw(name)
    return v if type(v) is int and low <= v <= high else None


def text(name):
    v = raw(name)
    return v if isinstance(v, str) and v else None


def items(name):
    """the texts of a list ("RestrictRun.list"); of several layers the first"""
    v = raw(name)
    return [x for x in v if x] if isinstance(v, list) else []


def stamp():
    """changes when any policy of this user changes"""
    out = 0
    for p in (FILE, own_file()):
        try:
            out += os.stat(p).st_mtime_ns
        except OSError:
            pass
    return out


def known():
    """the table of all policies"""
    try:
        with open(KNOWN, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def places(machine=False):
    """{key in small letters: {value name in small letters: (id, the policy or its part)}}: where a policy is in the registry, below
    HKEY_LOCAL_MACHINE (machine) or HKEY_CURRENT_USER.  A list has the value name None: every value of its key belongs to it"""
    out = {}
    for p in known():
        if p['cls'] == 'USER' or machine:
            for a in ([dict(p, kind='SWITCH')] if p['name'] else []) + [a for a in p['parts'] if a.get('name')]:
                n = a['name'] if a['name'].startswith('M:') or not machine else 'M:' + a['name']
                out.setdefault(a['key'].lower(), {}).setdefault(None if a['kind'] == 'LISTBOX' else a['reg'].lower(), (n, a))
    return out


# ---------------------------------------------------------------- refusing
def refuse(name='', parent=None, wait=True):
    """the message; needs GTK"""
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk
    title, words = TEXT.get(name, GENERAL)
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK, text=words, title=title)
    if wait:
        d.run()
        d.destroy()
    else:
        d.connect('response', lambda *_: d.destroy())
        d.show_all()


def refused(name, parent=None):
    """True, and the message, if this policy is on"""
    if on(name):
        refuse(name, parent)
        return True
    return False


# ---------------------------------------------------------------- drives
def _drives(name):
    v = value(name)
    return {chr(65 + i) for i in range(26) if v >> i & 1} if v and v > 0 else set()


def hidden_drives():
    """letters that My Computer, Explorer and the Open and Save windows leave out"""
    return _drives('NoDrives')


def closed_drives():
    """letters whose contents Explorer does not show"""
    return _drives('NoViewOnDrive')


def autoplay(kind):
    """does a disc or a stick start by itself?  kind: 'cdrom' or 'removable' (which never does in Windows 2000)"""
    v = value('NoDriveTypeAutoRun')
    return not (0x95 if v is None else v) & {'removable': 4, 'cdrom': 32}[kind]


# ---------------------------------------------------------------- Control Panel
def cpl_shown(name, *titles):
    """does Control Panel show this item ("desk", "desk.cpl", "desk.desktop", or by the title it has there)?  Only a question of the list: it
    can still be started, as in Windows"""
    name = name.removesuffix('.desktop')
    if on('NoAddRemovePrograms') and name == 'appwiz' or on('NoSetFolders') and name in ('printers', 'ncpa'):
        return False

    def there(lst):
        want = {name.lower(), name.lower().removesuffix('.cpl')} | {t.lower() for t in titles} | ({'main'} if name in ('mouse', 'keyboard') else set())
        return any(x.strip().lower() in want or x.strip().lower().removesuffix('.cpl') in want for x in lst)
    if on('RestrictCpl') and not there(items('RestrictCpl.list')):
        return False
    return not (on('DisallowCpl') and there(items('DisallowCpl.list')))


# ---------------------------------------------------------------- programs
# started through a program of another name; a tuple: by its first argument
OTHER = {'firefox': ('iexplore.exe',), 'firefox.real': ('iexplore.exe',), 'thunderbird': ('msimn.exe',), 'paneless-outlook-express': ('msimn.exe',),
         'soffice': ('winword.exe', 'excel.exe', 'powerpnt.exe'), 'libreoffice': ('winword.exe', 'excel.exe', 'powerpnt.exe'),
         'paneless-console': ('cmd.exe',), 'xfce4-terminal': ('cmd.exe',), 'cmdlang': ('cmd.exe',), 'cmd': ('cmd.exe', 'command.com')}
OFFICE = {'word': 'winword.exe', '--writer': 'winword.exe', 'excel': 'excel.exe', '--calc': 'excel.exe', 'powerpoint': 'powerpnt.exe', '--impress': 'powerpnt.exe'}
# never kept back: the shell itself, and the way back.  Only an administrator can change anything there
ALWAYS = {'paneless-explorer', 'paneless-control-panel', 'paneless-run', 'paneless-shutdown', 'paneless-security', 'paneless-lock', 'paneless-startmenu'}
SHELLS = ('python', 'bash', 'sh', 'dash', 'env', 'setsid', 'exo-open', 'pyrun')


def _table():
    if not _names:
        try:
            with open(PROGRAMS, encoding='utf-8') as f:
                for line in f:
                    c = line.rstrip('\n').split('\t')
                    if len(c) > 1 and not line.startswith('#'):
                        w = shlex.split(c[1])
                        _names.setdefault((os.path.basename(w[0]),) + tuple(w[1:]), set()).add(c[0].lower())
        except (OSError, ValueError):
            pass
        _names.setdefault(('',), set())
    return _names


def program_names(argv):
    """what Windows calls this program: {"notepad.exe"}"""
    argv = [str(a) for a in argv]
    if argv and os.path.basename(argv[0]) == 'paneless-explorer' and argv[1:2] and argv[1].startswith('--start='):
        argv = argv[3:]                             # a shortcut that starts minimized or maximized
    while len(argv) > 1 and os.path.basename(argv[0]).rstrip('.0123456789') in SHELLS:
        argv = argv[1:]
        while len(argv) > 1 and (argv[0].startswith('-') or re.match(r'\w+=', argv[0])):
            argv = argv[1:]
    if not argv:
        return set()
    base = os.path.basename(argv[0].replace('\\', '/')).lower()
    out = {base}
    if base in ('paneless-wine', 'wine', 'wine64') or '/paneless/wine/' in argv[0]:
        for a in argv[1:]:                          # the Windows program is what counts
            n = a.replace('\\', '/').rsplit('/', 1)[-1].lower()
            if re.search(r'\.(exe|com|bat|cmd|msi|scr|lnk)$', n):
                return {n, 'msiexec.exe'} if n.endswith('.msi') else {n}
    if base == 'paneless-office' or base in ('soffice', 'libreoffice'):
        kind = next((OFFICE[a.lower()] for a in argv[1:] if a.lower() in OFFICE), None)
        if kind:
            return {kind}
    out |= set(OTHER.get(base, ()))
    table = _table()
    for n in range(len(argv), 0, -1):               # the longest command that is in the table
        got = table.get((os.path.basename(argv[0]),) + tuple(argv[1:n]))
        if got:
            out |= got
            break
    if base.startswith('paneless-'):
        out.add(base[7:])
    return out | {n + '.exe' for n in out if not re.search(r'\.\w{3}$', n)}


def may_run(argv):
    """RestrictRun, DisallowRun: may the shell (Start menu, Explorer, desktop, Run) start this?  A program that is started some other way, from a
    command prompt or by another program, is not asked about, as in Windows 2000"""
    if isinstance(argv, str):
        try:
            argv = shlex.split(argv)
        except ValueError:
            argv = argv.split()
    argv = [a for a in argv if not re.fullmatch(r'%[a-zA-Z]', a)]
    if not argv or not (on('RestrictRun') or on('DisallowRun')):
        return True
    names = program_names(argv)
    if os.path.basename(argv[0]) in ALWAYS and not any(a.startswith('--start=') for a in argv[1:2]) or names & {'gpedit.msc'}:
        return True
    listed = lambda n: {x.strip().lower().replace('\\', '/').rsplit('/', 1)[-1] for x in items(n)}
    if on('RestrictRun') and not names & listed('RestrictRun.list'):
        return False
    return not (on('DisallowRun') and names & listed('DisallowRun.list'))


def may_launch(app, parent=None):
    """the same for a Gio.AppInfo, with the message"""
    if may_run(app.get_commandline() or app.get_executable() or ''):
        return True
    refuse('', parent)
    return False


# ---------------------------------------------------------------- what applies, in words (gpresult)
def applied(uid=None):
    """[(policy, layer 'M' | 'A' | 'U', {id: value})] of everything that is configured"""
    out, alls, mine = [], load(FILE), load(own_file(uid))
    for p in known():
        ids = [n for n in [p['name']] + [a.get('name') for a in p['parts']] if n]
        for layer, d, pre in (('M', alls, '' if p['cls'] == 'MACHINE' else 'M:'),) + ((('A', alls, ''), ('U', mine, '')) if p['cls'] == 'USER' else ()):
            got = {n: d[pre + n] for n in ids if pre + n in d}
            if got:
                out.append((p, layer, got))
                break
    return out


def user_name(uid):
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return str(uid)
