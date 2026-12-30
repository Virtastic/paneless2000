"""winreg_file - reads the registry of the Windows programs from Wine's own text files, without starting Wine.

system.reg is HKEY_LOCAL_MACHINE, user.reg HKEY_CURRENT_USER.  wineserver writes them when the last Windows program ends and,
while programs run, at most every 30 seconds.  Only the sections asked for are read (system.reg has 3 MB, most of it CLSIDs).
Used by wine-types.py (file types) and wine-startup.py (Run keys).
"""
import hashlib
import os
import re
import struct

HEAD = re.compile(rb'^\[(.*)\] \d+[ \t]*\r?$', re.M)
ESC = re.compile(r'\\(x[0-9a-fA-F]{1,4}|[0-7]{1,3}|.)', re.S)
SIMPLE = {'n': '\n', 'r': '\r', 't': '\t', '0': '\0', 'a': '\a', 'e': '\x1b', 'b': '\b', 'f': '\f', 'v': '\v'}


def unescape(s):
    def one(m):
        w = m.group(1)
        if w[0] == 'x' and len(w) > 1:
            return chr(int(w[1:], 16))
        if w.isdigit():
            return chr(int(w, 8))
        return SIMPLE.get(w, w)
    s = ESC.sub(one, s)
    if any('\ud800' <= c <= '\udfff' for c in s):            # UTF-16 pairs
        s = s.encode('utf-16-le', 'surrogatepass').decode('utf-16-le', 'replace')
    return s


class Key:
    __slots__ = ('name', 'values')

    def __init__(self, name):
        self.name, self.values = name, {}                       # values: {lower case name: (name, type, data)}


def _value(text):
    """the part after "name"= -> (type, data) ; types: sz, expand, dword, multi, binary"""
    if text.startswith('"'):
        return 'sz', unescape(text[1:text.rfind('"')])
    m = re.match(r'str\((\d+)\):"(.*)"\s*$', text, re.S)
    if m:
        s = unescape(m.group(2))
        return ('multi', [x for x in s.split('\0') if x]) if m.group(1) == '7' else ('expand' if m.group(1) == '2' else 'sz', s)
    m = re.match(r'dword:([0-9a-fA-F]+)', text)
    if m:
        return 'dword', int(m.group(1), 16)
    m = re.match(r'hex(?:\(([0-9a-fA-F]+)\))?:(.*)$', text, re.S)
    if m:
        raw = bytes(int(x, 16) for x in re.findall(r'[0-9a-fA-F]{2}', m.group(2)))
        kind = int(m.group(1) or '3', 16)
        if kind in (1, 2, 7):
            s = raw.decode('utf-16-le', 'replace')
            return ('multi', [x for x in s.split('\0') if x]) if kind == 7 else ('sz' if kind == 1 else 'expand', s.split('\0')[0])
        if kind == 4 and len(raw) >= 4:
            return 'dword', struct.unpack('<I', raw[:4])[0]
        return 'binary', raw
    return 'binary', b''


VALUE = re.compile(r'(?:@|"((?:[^"\\]|\\.)*)")=(.*)$', re.S)


def _fill(key, body):
    joined = re.sub(r'\\\r?\n[ \t]*', '', body) if ',\\\n' in body or ',\\\r\n' in body else body
    for line in joined.splitlines():
        m = VALUE.match(line)
        if m:
            n = unescape(m.group(1)) if m.group(1) is not None else ''
            key.values[n.lower()] = (n,) + _value(m.group(2))


def read(path, wanted, skip=None):
    """{lower case key path: Key} of the sections whose lower case path starts with one of `wanted`, without those `skip` names"""
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError:
        return {}
    out, heads = {}, list(HEAD.finditer(data))
    want = tuple(w.lower() for w in wanted)
    raw = tuple(w.replace('\\', '\\\\').encode() for w in want)
    for i, m in enumerate(heads):
        low = m.group(1).lower()
        if not low.startswith(raw) or skip and skip.match(low):  # cheap test on the escaped text
            continue
        name = unescape(m.group(1).decode('utf-8', 'replace'))
        low = name.lower()
        if low.startswith(want):
            k = out[low] = Key(name)
            _fill(k, data[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(data)].decode('utf-8', 'replace'))
    return out


BORING = re.compile(rb'software\\\\classes\\\\(clsid|interface|typelib|wow6432node|installer|appid|mime|record|protocols)(\\|$)')


class Classes:
    """HKEY_CLASSES_ROOT: the user's classes before those of the machine"""

    def __init__(self, prefix):
        self.keys, self.kids = {}, {}
        for fn in ('user.reg', 'system.reg'):
            for low, k in read(os.path.join(prefix, fn), ['software\\classes\\'], BORING).items():
                short, name = low[len('software\\classes\\'):], k.name[len('software\\classes\\'):]
                k.name = name
                self.keys.setdefault(short, []).append(k)
                parts, whole = short.split('\\'), name.split('\\')
                for n in range(len(parts)):                       # parents need no section of their own
                    self.kids.setdefault('\\'.join(parts[:n]), {}).setdefault(parts[n], whole[n])

    def has(self, path):
        return path.lower() in self.keys or path.lower() in self.kids

    def get(self, path, value=''):
        """the data of a value, None if it is not there"""
        for k in self.keys.get(path.lower(), ()):
            v = k.values.get(value.lower())
            if v:
                return v[2]
        return None

    def text(self, path, value=''):
        v = self.get(path, value)
        return v if isinstance(v, str) else ''

    def names(self, path):
        """names of the values of a key"""
        return [v[0] for k in self.keys.get(path.lower(), ()) for n, v in k.values.items() if n]

    def sub(self, path=''):
        return list(self.kids.get(path.lower(), {}).values())


# ------------------------------------------------------------------------------------------------ paths and command lines
class Paths:
    def __init__(self, prefix):
        self.prefix = os.path.realpath(prefix)
        user = (os.environ.get('USER') or os.path.basename(os.path.expanduser('~'))).rpartition('\\')[2]       # KESTREL\ann is ann for Wine
        env = {'systemroot': 'C:\\windows', 'windir': 'C:\\windows', 'systemdrive': 'C:', 'programfiles': 'C:\\Program Files',
               'programfiles(x86)': 'C:\\Program Files', 'programw6432': 'C:\\Program Files', 'commonprogramfiles': 'C:\\Program Files\\Common Files',
               'commonprogramfiles(x86)': 'C:\\Program Files\\Common Files', 'programdata': 'C:\\ProgramData', 'allusersprofile': 'C:\\ProgramData',
               'public': 'C:\\users\\Public', 'comspec': 'C:\\windows\\system32\\cmd.exe', 'username': user,
               'userprofile': 'C:\\users\\' + user, 'appdata': 'C:\\users\\%s\\AppData\\Roaming' % user,
               'localappdata': 'C:\\users\\%s\\AppData\\Local' % user, 'temp': 'C:\\users\\%s\\AppData\\Local\\Temp' % user}
        env['tmp'] = env['temp']
        self.env = env
        for fn, sec in (('system.reg', 'system\\currentcontrolset\\control\\session manager\\environment'), ('user.reg', 'environment')):
            k = read(os.path.join(prefix, fn), [sec]).get(sec)
            for low, v in (k.values.items() if k else ()):
                if isinstance(v[2], str) and low not in env and low != 'path':
                    env[low] = self.expand(v[2])

    def expand(self, s):
        for _ in range(3):
            t = re.sub(r'%([^%\\/:]+)%', lambda m: self.env.get(m.group(1).lower(), m.group(0)), s)
            if t == s:
                break
            s = t
        return s

    def unix(self, w):
        """C:\\Program Files\\X\\x.exe -> the file on the disk, or None"""
        if w.startswith('/') and not w.startswith('//'):
            return w if os.path.exists(w) else None
        m = re.match(r'^(?:\\\\\?\\)?([A-Za-z]):[\\/]*(.*)$', w)
        if not m:
            return None
        cur = os.path.realpath(os.path.join(self.prefix, 'dosdevices', m.group(1).lower() + ':'))
        for part in [p for p in re.split(r'[\\/]+', m.group(2)) if p]:
            nxt = os.path.join(cur, part)
            if not os.path.lexists(nxt):
                try:
                    nxt = next(os.path.join(cur, n) for n in os.listdir(cur) if n.lower() == part.lower() or short(n) == part.lower())
                except (OSError, StopIteration):
                    return None
            cur = nxt
        return cur if os.path.exists(cur) else None

    def program(self, name):
        """a program as Windows looks for it: whole path, with .exe added, or in the Windows folders"""
        for n in ([name] if re.search(r'\.\w{2,3}$', name) else [name + '.exe', name]):
            if re.match(r'^[A-Za-z]:|^\\\\', n):
                u = self.unix(n)
                if u and os.path.isfile(u):
                    return u
            elif '\\' not in n and '/' not in n:
                for d in ('C:\\windows\\system32\\', 'C:\\windows\\', 'C:\\windows\\syswow64\\'):
                    u = self.unix(d + n)
                    if u and os.path.isfile(u):
                        return u
        return None


def short(n):
    """a guess at the 8.3 name (PROGRA~1): only the common ~1 form"""
    base, dot, ext = n.rpartition('.') if '.' in n else (n, '', '')
    clean = re.sub(r'[ .]', '', base)
    return (clean[:6] + '~1' + dot + ext[:3]).lower()


def split(line):
    """a Windows command line -> words (the rules of the C library: \\" is a quote, "" inside quotes too)"""
    out, i, n = [], 0, len(line)
    while i < n:
        while i < n and line[i] in ' \t':
            i += 1
        if i >= n:
            break
        word, quoted = '', False
        while i < n and (quoted or line[i] not in ' \t'):
            c = line[i]
            if c == '\\':
                j = i
                while j < n and line[j] == '\\':
                    j += 1
                if j < n and line[j] == '"' and out:              # the program's own name knows no \"
                    word += '\\' * ((j - i) // 2)
                    if (j - i) % 2:
                        word += '"'
                        j += 1
                else:
                    word += '\\' * (j - i)
                i = j
                continue
            if c == '"':
                if quoted and out and line[i + 1:i + 2] == '"':
                    word += '"'
                    i += 1
                else:
                    quoted = not quoted
            else:
                word += c
            i += 1
        out.append(word)
    return out


def command(paths, line):
    """a command of the registry -> (program on the disk, its Windows name, the other words) or None.
    C:\\Program Files\\X Y\\x.exe /a without quotes is tried word by word, as Windows does."""
    line = paths.expand(line).strip()
    if not line:
        return None
    if not line.startswith('"'):
        parts = line.split(' ')
        for n in range(1, len(parts) + 1):
            head = ' '.join(parts[:n])
            if '"' in head:
                break
            u = paths.program(head)
            if u:
                return u, head, split('x ' + ' '.join(parts[n:]))[1:]
        return None
    words = split(line)
    u = paths.program(words[0]) if words and words[0] else None
    return (u, words[0], words[1:]) if u else None


_builtin = {}


def is_builtin(path):
    """one of Wine's own programs (they are marked in the DOS header), not a program somebody installed"""
    if path not in _builtin:
        try:
            with open(path, 'rb') as f:
                h = f.read(0x60)
            _builtin[path] = h[0x40:0x60].startswith((b'Wine builtin DLL', b'Wine placeholder DLL'))
        except OSError:
            _builtin[path] = True
    return _builtin[path]


def digest(*parts):
    return hashlib.sha1('\0'.join(parts).encode('utf-8', 'surrogatepass')).hexdigest()[:10]
