"""ODBC: the data sources and drivers of unixODBC, as Data Sources (ODBC) shows them.  No windows here.

~/.odbc.ini and /etc/odbc.ini are the user and the system data sources, ~/.odbcinst.ini and /etc/odbcinst.ini the drivers; every program that uses ODBC reads
them, Windows programs through Wine as well.  The user's files are written here, the system's by paneless-odbc-helper with an administrator's password.
A password is never stored."""
import os
import re
import subprocess
import time

HOME = os.path.expanduser('~')
USER, SYSTEM = os.path.join(HOME, '.odbc.ini'), '/etc/odbc.ini'
USER_INST, INST = os.path.join(HOME, '.odbcinst.ini'), '/etc/odbcinst.ini'
LIBS = ('/usr/lib/x86_64-linux-gnu/odbc', '/usr/lib/x86_64-linux-gnu', '/usr/lib/odbc', '/usr/lib')
SQLSERVER, ACCESS, SQLITE = 'SQL Server', 'Microsoft Access Driver (*.mdb)', 'SQLite3 ODBC Driver'
ALIAS = {'FreeTDS': SQLSERVER, 'MDBTools': ACCESS, 'SQLite3': SQLITE, 'SQLite': None}       # the names Ubuntu's packages give the same files; None: its library is for files of 2004
COMPANY = {'libtdsodbc.so': 'FreeTDS', 'libmdbodbc.so': 'MDB Tools', 'libsqlite3odbc.so': 'Christian Werner'}
SECRET = ('pwd', 'password')
NOT_A_SOURCE = ('odbc', 'odbc data sources', 'default')
BAD = '[]{}(),;?*=!@\\'                                    # odbccp32's own list for the name of a data source


def valid(name):
    return 0 < len(name) <= 32 and name.isprintable() and not any(c in BAD for c in name) and name.strip() == name and name.lower() not in NOT_A_SOURCE


def parse(text):
    """[(section, [(key, value)])]"""
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s[0] in '#;':
            continue
        if s[0] == '[' and ']' in s:
            out.append((s[1:s.rindex(']')].strip(), []))
        elif '=' in s and out:
            k, v = s.split('=', 1)
            out[-1][1].append((k.strip(), v.strip()))
    return out


def read(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


def section(path, name):
    for s, kv in parse(read(path)):
        if s.lower() == name.lower():
            return dict(kv)
    return {}


def get(keys, name, default=''):
    return next((v for k, v in keys.items() if k.lower() == name.lower()), default)


def changed(text, name, keys, new=None):
    """The file with this section written anew (keys None: taken out; new: its new name); every other line stays as it is"""
    lines, out, skip, done = text.splitlines(), [], False, False
    block = [] if keys is None else ['[%s]' % (new or name)] + ['%s=%s' % kv for kv in keys.items()] + ['']
    for ln in lines:
        s = ln.strip()
        if s.startswith('[') and ']' in s:
            skip = s[1:s.rindex(']')].strip().lower() == name.lower()
            if skip and not done:
                out += block
                done = True
        if not skip:
            out.append(ln)
    if not done:
        out += ([''] if out and out[-1].strip() else []) + block
    return '\n'.join(out).strip('\n') + '\n'


def write(path, text, mode=0o600):
    """A whole file at once; through a link the user made to where it points"""
    path = os.path.realpath(path)
    tmp = '%s.%d.new' % (path, os.getpid())
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode), 'w', encoding='utf-8') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def without_secrets(keys):
    return {k: v for k, v in keys.items() if k.lower() not in SECRET}


# ------------------------------------------------------------------------------- drivers
def library(name):
    if name.startswith('/'):
        return name if os.path.exists(name) else ''
    return next((os.path.join(d, name) for d in LIBS if name and os.path.exists(os.path.join(d, name))), '')


class Driver:
    def __init__(self, name, keys, user):
        self.name, self.keys, self.user = name, keys, user
        self.file = library(get(keys, 'Driver64') or get(keys, 'Driver'))
        self.timeout = get(keys, 'CPTimeout')
        self._version = None

    @property
    def base(self):
        return os.path.basename(self.file)

    @property
    def company(self):
        return COMPANY.get(self.base, 'Not marked')

    @property
    def version(self):
        if self._version is None:
            self._version = package_version(self.file)
        return self._version or 'Not marked'

    @property
    def date(self):
        try:
            t = time.localtime(os.stat(self.file).st_mtime)
            return '%d/%d/%d' % (t.tm_mon, t.tm_mday, t.tm_year)
        except OSError:
            return ''

    @property
    def kind(self):
        return {'libtdsodbc.so': 'sqlserver', 'libmdbodbc.so': 'access', 'libsqlite3odbc.so': 'sqlite'}.get(self.base, 'other')


def package_version(path):
    """1.5.5 of the package a file came with"""
    if not path:
        return ''
    env = dict(os.environ, LC_ALL='C')
    for p in (os.path.realpath(path), path, path.replace('/usr/lib/', '/lib/', 1)):
        r = subprocess.run(['dpkg-query', '-S', p], capture_output=True, text=True, env=env)
        if r.returncode == 0:
            pk = r.stdout.split(': ')[0].split(',')[0]
            v = subprocess.run(['dpkg-query', '-W', '-f', '${Version}', pk], capture_output=True, text=True, env=env).stdout
            m = re.match(r'(?:\d+:)?(\d[\d.]*)', v)
            return m.group(1).rstrip('.') if m else ''
    return ''


def drivers():
    """The installed drivers, each file once under the name a Windows program knows it by"""
    out = {}
    for path, user in ((INST, False), (USER_INST, True)):
        for s, kv in parse(read(path)):
            keys = dict(kv)
            if s.lower() in NOT_A_SOURCE or s.lower() == 'odbc drivers' or not (get(keys, 'Driver') or get(keys, 'Driver64')):
                continue
            d = Driver(s, keys, user)
            if d.file:
                out[s] = d
    for alias, name in ALIAS.items():
        if alias in out and (name is None or name in out):
            del out[alias]
    return sorted(out.values(), key=lambda d: d.name.lower())


def driver_named(name, known=None):
    """The driver of a data source: a name of odbcinst.ini, or a file"""
    known = drivers() if known is None else known
    real = ALIAS.get(name, name) or name
    return next((d for d in known if d.name.lower() == real.lower()), None) or next(
        (d for d in known if name.startswith('/') and os.path.basename(name) == d.base), None)


# ------------------------------------------------------------------------------- data sources
def sources(system):
    """[(name, driver as written, keys)] of the user or the system"""
    out, seen = [], set()
    for s, kv in parse(read(SYSTEM if system else USER)):
        if s.lower() in NOT_A_SOURCE or s.lower() in seen:
            continue
        seen.add(s.lower())
        keys = dict(kv)
        out.append((s, get(keys, 'Driver'), keys))
    return sorted(out, key=lambda x: x[0].lower())


def save_user(name, keys, old=None):
    text = read(USER)
    if old and old.lower() != name.lower():
        text = changed(text, old, None)
    write(USER, changed(text, old if old and old.lower() == name.lower() else name, without_secrets(keys), name))


def remove_user(name):
    write(USER, changed(read(USER), name, None))


# ------------------------------------------------------------------------------- tracing (per user, as HKEY_CURRENT_USER in the original)
def tracing():
    """(is it on, file)"""
    k = section(USER_INST, 'ODBC')
    return get(k, 'Trace').lower() in ('yes', 'y', '1', 'on'), get(k, 'TraceFile')


def set_tracing(on, path):
    """The log holds every call with its data, so it is made for the user alone before anything is written into it"""
    if on:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        os.fchmod(fd, 0o600)
        os.close(fd)
    k = section(USER_INST, 'ODBC')
    k = {a: b for a, b in k.items() if a.lower() not in ('trace', 'tracefile')}
    k.update({'Trace': 'Yes' if on else 'No', 'TraceFile': path})
    write(USER_INST, changed(read(USER_INST), 'ODBC', k))


def pooling(d):
    """Seconds an unused connection of this driver is kept, 0 = not pooled"""
    on = get(section(INST, 'ODBC'), 'Pooling').lower() in ('yes', 'y', '1', 'on')
    return int(d.timeout) if on and d.timeout.isdigit() else 0


# ------------------------------------------------------------------------------- file data sources
def default_folder():
    import json
    try:
        with open(os.path.join(HOME, '.config/paneless/odbc.json'), encoding='utf-8') as f:
            d = json.load(f)['folder']
        if os.path.isdir(d):
            return d
    except (OSError, ValueError, KeyError, TypeError):
        pass
    d = os.path.join(HOME, '.wine/drive_c/Program Files/Common Files/ODBC/Data Sources')
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        return HOME
    return d


def set_default_folder(d):
    import json
    p = os.path.join(HOME, '.config/paneless/odbc.json')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    write(p, json.dumps({'folder': d}), 0o644)


def read_file(path):
    """The keywords of a .dsn file, or None"""
    kv = next((kv for s, kv in parse(read(path)) if s.lower() == 'odbc'), None)
    return dict(kv) if kv is not None else None


def save_file(path, keys):
    write(path, '[ODBC]\n' + ''.join('%s=%s\n' % kv for kv in without_secrets(keys).items()), 0o644)


# ------------------------------------------------------------------------------- a connection, tried in a process of its own
def quoted(v):
    return '{%s}' % v.replace('}', '}}') if any(c in v for c in ';{}=[]()@!?*,') or v != v.strip() else v


def connection_string(keys):
    """FreeTDS takes everything from the string, so a data source can be tried before it is stored"""
    return ';'.join('%s=%s' % (k, quoted(v)) for k, v in keys.items() if v != '' and k.lower() != 'description')


def attempt(keys, query=None, seconds=30):
    """{'ok': connected, 'errors': [[state, number, text]], 'rows': [...]}: odbcrun.py does it, so that a driver cannot harm this window"""
    import json
    import sys
    job = json.dumps({'connect': connection_string(keys), 'query': query, 'timeout': max(5, seconds - 10)})
    try:
        p = subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'odbcrun.py')], input=job, capture_output=True,
                           text=True, timeout=seconds)
        return json.loads(p.stdout)
    except subprocess.TimeoutExpired:
        return {'ok': False, 'errors': [['HYT00', 0, 'Timeout expired']], 'rows': []}
    except (OSError, ValueError):
        return {'ok': False, 'errors': [['HY000', 0, 'General error']], 'rows': []}


# ------------------------------------------------------------------------------- Windows programs
def wine_file(names):
    """What Wine's driver manager wants besides the .ini files: it copies those into the registry itself, but only once for each name, and finds the driver of
    a source under "ODBC Data Sources", which it never fills"""
    def q(s):
        return '"%s"' % s.replace('\\', '\\\\').replace('"', '\\"')
    out = ['Windows Registry Editor Version 5.00', '']
    for hive, system in (('HKEY_CURRENT_USER', False), ('HKEY_LOCAL_MACHINE', True)):
        key = hive + '\\Software\\ODBC\\ODBC.INI'
        out += ['[-%s]' % key, '', '[%s\\ODBC Data Sources]' % key] + ['%s=%s' % (q(n), q(d)) for n, d in names[system]] + ['']
    return '\r\n'.join(out)


def tell_wine():
    """In the background, and only when the user has Windows programs at all"""
    if not os.path.exists(os.path.join(HOME, '.wine/system.reg')):
        return
    names = [[(n, d) for n, d, _k in sources(s)] for s in (False, True)]
    text, f = wine_file(names), os.path.join(HOME, '.cache/paneless/odbc.reg')
    try:
        if open(f, encoding='utf-16', newline='').read() == text:
            return
    except (OSError, UnicodeError):
        pass
    try:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, 'w', encoding='utf-16', newline='') as h:
            h.write(text)
        subprocess.Popen(['wine', 'reg', 'import', f], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
                         env=dict(os.environ, WINEDEBUG='-all'))
    except OSError:
        pass
