"""The registry of the Windows programs, for the Registry Editor: the keys that Windows programs read and write themselves.

Reading: from the two files Wine keeps (3 MB are there in a blink), or, while a Windows program runs, from the running registry.
Writing: a registration file, which Wine's own reg.exe adds. What was written is kept here too, so nothing is read twice.
"""
import os
import re
import subprocess
import sys
import tempfile

sys.path.append(os.environ.get('PANELESS_WINELIB', '/usr/lib/paneless/wine'))
import winreg_file as W  # noqa: E402

PFX = os.environ.get('WINEPREFIX') or os.path.join(os.path.expanduser('~'), '.wine')
RUN = '/usr/lib/paneless/wine/paneless-wine'
HIVES = {'HKEY_LOCAL_MACHINE': 'system.reg', 'HKEY_CURRENT_USER': 'user.reg'}
KINDS = {0: 'REG_NONE', 1: 'REG_SZ', 2: 'REG_EXPAND_SZ', 3: 'REG_BINARY', 4: 'REG_DWORD', 5: 'REG_DWORD_BIG_ENDIAN', 6: 'REG_LINK', 7: 'REG_MULTI_SZ',
         8: 'REG_RESOURCE_LIST', 9: 'REG_FULL_RESOURCE_DESCRIPTOR', 10: 'REG_RESOURCE_REQUIREMENTS_LIST', 11: 'REG_QWORD'}
NUMBER = {v: k for k, v in KINDS.items()}
HEAD = re.compile(r'^\[(-?)(HKEY_[^\r\n]*)\][ \t]*\r?$', re.M)
VALUE = re.compile(r'^[ \t]*(?:@|"((?:[^"\\]|\\.)*)")[ \t]*=[ \t]*(?:(-)[ \t]*\r?$|(?:str\((\d+)\):)?"((?:[^"\\]|\\.)*)"|dword:([0-9a-fA-F]{1,8})|'
                   r'hex(?:\(([0-9a-fA-F]+)\))?:((?:[^\\\r\n]|\\[ \t]*\r?\n)*))', re.M | re.S)
EITHER = re.compile('(?P<head>%s)|(?P<value>%s)' % (HEAD.pattern, VALUE.pattern), re.M | re.S)


def _plain(s):
    return re.sub(r'\\(.)', r'\1', s, flags=re.S)


def of_bytes(kind, raw):
    """(type, data) of a value given as bytes"""
    name = KINDS.get(kind, 'REG_BINARY')
    if kind in (1, 2, 7):
        s = raw[:len(raw) & ~1].decode('utf-16-le', 'replace')
        return name, [x for x in s.rstrip('\0').split('\0')] if kind == 7 and s.strip('\0') else [] if kind == 7 else s.split('\0')[0]
    if kind == 4:
        return name, int.from_bytes(raw, 'little') if len(raw) == 4 else None
    if kind == 11 and len(raw) == 8:
        return name, int.from_bytes(raw, 'little')
    return name if kind != 11 else 'REG_BINARY', raw


def to_bytes(kind, data):
    if kind in ('REG_SZ', 'REG_EXPAND_SZ'):
        return ((data or '') + '\0').encode('utf-16-le', 'surrogatepass')
    if kind == 'REG_MULTI_SZ':
        return (''.join(x + '\0' for x in data) + '\0').encode('utf-16-le', 'surrogatepass')
    if kind in ('REG_DWORD', 'REG_QWORD'):
        n = 4 if kind == 'REG_DWORD' else 8
        return ((data or 0) & (1 << 8 * n) - 1).to_bytes(n, 'little')
    return bytes(data or b'')


def _data(m, base, plain, narrow=False):
    """(type, data) of a match of VALUE whose groups begin at `base`"""
    kind, text, number, hexkind, hexes = (m.group(base + n) for n in (2, 3, 4, 5, 6))
    if text is not None:
        kind = int(kind or 1)
        s = plain(text)
        return of_bytes(kind, s.encode('utf-16-le', 'surrogatepass')) if kind not in (1, 2) else (KINDS[kind], s)
    if number is not None:
        return 'REG_DWORD', int(number, 16)
    raw = bytes(int(x, 16) for x in re.findall(r'[0-9a-fA-F]{1,2}', re.sub(r'\\[ \t]*\r?\n', '', hexes)))
    k = int(hexkind or '3', 16)
    if narrow and k in (1, 2, 7):                       # REGEDIT4 has these in the language's own letters
        raw = raw.decode('cp1252', 'replace').encode('utf-16-le')
    return of_bytes(k, raw)


def parse(raw):
    """A registration file -> [(key path, wanted (False: delete it), [(name, type, data)])]; type None: delete the value"""
    if raw[:2] == b'\xff\xfe':
        text = raw.decode('utf-16', 'replace')
    else:
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('cp1252', 'replace')
    first = text.lstrip().split('\n', 1)[0].strip()
    if first not in ('REGEDIT4', 'Windows Registry Editor Version 5.00'):
        raise ValueError('not a registry script')
    out = []
    for m in EITHER.finditer(text):
        if m.group('head'):
            out.append((m.group(3), not m.group(2), []))
        elif out and out[-1][1]:
            name = _plain(m.group(5) or '')
            out[-1][2].append((name, None, None) if m.group(6) else (name,) + _data(m, 5, _plain, first == 'REGEDIT4'))
    return out


def esc(s):
    return s.replace('\\', '\\\\').replace('"', '\\"')


def line(name, kind, data, narrow=False):
    """One value of a registration file"""
    head = '@=' if name == '' else '"%s"=' % esc(name)
    if kind is None:
        return head + '-'
    if kind == 'REG_SZ' and not re.search('[\0-\x1f]', data or ''):
        return head + '"%s"' % esc(data or '')
    if kind == 'REG_DWORD' and data is not None:
        return head + 'dword:%08x' % (data & 0xffffffff)
    raw, k = to_bytes(kind, data) if not (kind == 'REG_DWORD' and data is None) else b'', NUMBER.get(kind, 3)
    if narrow and k in (1, 2, 7):
        raw = raw.decode('utf-16-le', 'replace').encode('cp1252', 'replace')
    head += 'hex:' if k == 3 else 'hex(%x):' % k
    out, row = [], head
    for i, b in enumerate(raw):                         # lines of 80 letters, as regedit.exe writes them
        row += '%02x' % b + (',' if i < len(raw) - 1 else '')
        if len(row) > 76 and i < len(raw) - 1:
            out.append(row + '\\')
            row = '  '
    return '\r\n'.join(out + [row])


class Node:
    __slots__ = ('name', 'kids', '_vals', '_body', 'time')

    def __init__(self, name):
        self.name, self.kids, self._vals, self._body, self.time = name, {}, None, None, None

    @property
    def vals(self):
        """{lower case name: (name, type, data)}"""
        if self._vals is None:
            self._vals = {}
            if self._body:
                plain = W.unescape if self._body[0] else _plain
                for m in VALUE.finditer(self._body[1]):
                    n = plain(m.group(1) or '')
                    self._vals[n.lower()] = (n,) + _data(m, 1, plain)
                self._body = None
        return self._vals


_roots = {}


def server_runs():
    for p in os.listdir('/proc'):
        if p.isdigit():
            try:
                if os.stat('/proc/' + p).st_uid == os.getuid():
                    with open('/proc/%s/comm' % p) as f:
                        if f.read().startswith('wineserver'):
                            return True
            except OSError:
                pass
    return False


def _walk(root, path, make):
    n = root
    for part in path.split('\\') if path else ():
        k = n.kids.get(part.lower())
        if k is None:
            if not make:
                return None
            k = n.kids[part.lower()] = Node(part)
        n = k
    return n


def _from_file(name):
    root = Node('')
    try:
        with open(os.path.join(PFX, name), 'rb') as f:
            text = f.read().decode('utf-8', 'replace')
    except OSError:
        return root
    heads = list(re.finditer(r'^\[(.*)\] (\d+)[ \t]*\r?$', text, re.M))
    for i, m in enumerate(heads):
        n = _walk(root, W.unescape(m.group(1)), True)
        n.time = int(m.group(2)) or None                 # last write time
        n._body = True, text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
    return root


def _from_server(hive):
    root, folder = Node(''), tempfile.mkdtemp(prefix='reg-', dir=os.path.join(PFX, 'drive_c'))
    try:
        r = subprocess.run([RUN, 'run', 'reg', 'export', hive, 'C:\\%s\\x.reg' % os.path.basename(folder), '/y'], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        with open(os.path.join(folder, 'x.reg'), 'rb') as f:
            text = f.read().decode('utf-16', 'replace')
        if r.returncode:
            return None
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        import shutil
        shutil.rmtree(folder, ignore_errors=True)
    heads = list(HEAD.finditer(text))
    for i, m in enumerate(heads):
        n = _walk(root, m.group(2)[len(hive) + 1:], True)
        n._body = False, text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
    return root


def forget():
    _roots.clear()


def _read(hive):
    there = os.path.isfile(os.path.join(PFX, HIVES[hive])) and not os.path.exists(os.path.join(PFX, '.paneless-creating'))
    return (server_runs() and _from_server(hive) or _from_file(HIVES[hive])) if there else Node('')


def read_all():
    """Both hives as they are now, for take(); may run beside the window"""
    return {h: _read(h) for h in HIVES}


def take(roots):
    _roots.update(roots)


def find(path):
    """The Node of a full path, or None"""
    hive, _, rest = path.partition('\\')
    hive = hive.upper()
    if hive not in HIVES:
        return None
    if hive not in _roots:
        _roots[hive] = _read(hive)
    return _walk(_roots[hive], _linked(rest), False)


def _linked(rest):
    """SYSTEM\\CurrentControlSet is a link to the first control set"""
    return re.sub(r'(?i)^(system)\\currentcontrolset(?=\\|$)', r'\1\\ControlSet001', rest)


def script(ops, narrow=False):
    """The text of a registration file for (key path, wanted, [(name, type, data)])"""
    out = ['REGEDIT4' if narrow else 'Windows Registry Editor Version 5.00', '']
    for path, wanted, vals in ops:
        out += ['[%s%s]' % ('' if wanted else '-', path)] + [line(*v, narrow=narrow) for v in vals] + ['']
    return '\r\n'.join(out) + '\r\n'


def write(ops):
    """Put them into the registry; OSError if that did not work"""
    if any(re.search(r'[\r\n\0]', p) for p, _w, _v in ops):
        raise OSError('a key name with a line end')
    if subprocess.run([RUN, 'prefix'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        raise OSError('no registry')
    for hive in HIVES:
        find(hive)                                      # what is there now, before the change
    fd, fn = tempfile.mkstemp('.reg', 'reg-', os.path.join(PFX, 'drive_c'))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(b'\xff\xfe' + script(ops).encode('utf-16-le', 'surrogatepass'))
        r = subprocess.run([RUN, 'run', 'reg', 'import', 'C:\\' + os.path.basename(fn)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=300)
    except subprocess.SubprocessError as e:
        raise OSError(str(e))
    finally:
        os.unlink(fn)
    if r.returncode:
        raise OSError('reg.exe: %d' % r.returncode)
    for path, wanted, vals in ops:
        hive, _, rest = path.partition('\\')
        root, rest = _roots.get(hive.upper()), _linked(rest)
        if root is None:
            continue
        if not wanted:
            up, _, last = rest.rpartition('\\')
            n = _walk(root, up, False)
            if n is not None:
                n.kids.pop(last.lower(), None)
            continue
        n = _walk(root, rest, True)
        for name, kind, data in vals:
            if kind is None:
                n.vals.pop(name.lower(), None)
            else:
                n.vals[name.lower()] = name, kind, data


def copy(node, path):
    """What makes the same key again at another place"""
    out = [(path, True, list(node.vals.values()))]
    for k in node.kids.values():
        out += copy(k, path + '\\' + k.name)
    return out


def windows_program(text):
    """Is the program of this command line one that somebody installed for Windows?"""
    try:
        got = W.command(W.Paths(PFX), text)
    except (OSError, ValueError):
        return False
    return bool(got) and not W.is_builtin(got[0])
