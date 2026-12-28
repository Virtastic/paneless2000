"""What IExpress makes, without a window: Self Extraction Directives (.sed), cabinet files and self-extracting programs.

The program at the front of a package is stub.exe, our own (source: cpl2/src/iexpress). It carries the same resources as Microsoft's
packages; the cabinet is MSZIP, which Windows, Wine and cabextract read."""
import array
import functools
import operator
import os
import re
import struct
import tempfile
import time
import zlib

STUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stub.exe')
INSTALL, EXTRACT, CAB = 'InstallApp', 'ExtractOnly', 'CreateCAB'
FIELDS = {'title': 'FriendlyName', 'prompt': 'InstallPrompt', 'license': 'DisplayLicense', 'finish': 'FinishMessage', 'target': 'TargetName', 'run': 'AppLaunched', 'post': 'PostInstallCmd'}
NONE = '<None>'
LIMIT = 0x7fff8000                                                 # what a folder of a cabinet can hold


class Bad(Exception):
    """a text for the user"""


def new():
    return {'purpose': INSTALL, 'title': '', 'prompt': '', 'license': '', 'finish': '', 'target': '', 'run': '', 'post': '', 'files': [], 'show': 0, 'hide': False, 'long': False,
            'reboot': 'I', 'silent': False, 'reserve': 0, 'inf': '', 'label': ''}


# ------------------------------------------------------------------------------------------ .sed
def read_sed(path, real):
    """real(shown path) -> path on this computer"""
    with open(path, 'rb') as f:
        raw = f.read(4 << 20)
    text = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8-sig') if _utf8(raw) else raw.decode('cp1252', 'replace')
    sec, now = {}, None
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith(';'):
            continue
        m = re.fullmatch(r'\[(.+)\]', ln)
        if m:
            now = sec.setdefault(m[1].strip().lower(), [])
        elif now is not None:
            k, _e, v = ln.partition('=')
            now.append((k.strip(), v.strip()))
    low = {s: {k.lower(): v for k, v in kv} for s, kv in sec.items()}
    if low.get('version', {}).get('class', '').upper() != 'IEXPRESS':
        raise Bad('The SED file class name is not valid.  Please verify it with the IExpress specification.')
    if 'sedversion' not in low['version']:
        raise Bad('Invalid SED File. Missing SEDVersion key.  Use the wizard to generate a valid SED file.')
    words = {k: v[1:-1] if len(v) > 1 and v[0] == v[-1] == '"' else v for k, v in low.get('strings', {}).items()}

    def full(v):
        v = re.sub(r'%([^%]+)%', lambda m: words.get(m[1].lower(), m[0]), v or '')
        return '' if v == NONE else v
    o, p = low.get('options', {}), new()
    p['purpose'] = {x.lower(): x for x in (INSTALL, EXTRACT, CAB)}.get(full(o.get('packagepurpose')).lower(), INSTALL)
    for k, n in FIELDS.items():
        p[k] = full(o.get(n.lower()))
    for k in ('target', 'license'):
        p[k] = real(p[k]) if p[k] else ''
    p['show'] = int(o.get('showinstallprogramwindow', '0')) if o.get('showinstallprogramwindow', '0') in '0123' else 0
    p['hide'], p['long'] = o.get('hideextractanimation') == '1', o.get('uselongfilename') == '1'
    r = o.get('rebootmode', 'I').upper()
    p['reboot'], p['silent'] = (r[:1] if r[:1] in ('N', 'A', 'I') else 'I'), 'S' in r[1:]
    p['reserve'] = int(o.get('cab_resvcodesigning', '0')) if o.get('cab_resvcodesigning', '0') in ('0', '2048', '4096', '6144') else 0
    p['inf'], p['label'] = real(full(o.get('layoutinf'))) if full(o.get('layoutinf')) else '', full(o.get('sourcemedia'))
    for k, folder in sec.get(o.get('sourcefiles', 'SourceFiles').lower(), []):
        for name, _v in sec.get(k.lower(), []):
            p['files'].append(real(full(folder).rstrip('\\') + '\\' + full(name)))
    if not p['files']:
        raise Bad('There is no SourceFiles specified in your SED.  Please check your SED and run again.')
    return p


def _utf8(b):
    try:
        b.decode('utf-8')
        return True
    except UnicodeDecodeError:
        return False


def write_sed(path, p, shown):
    words, folders = [], {}
    for k, n in FIELDS.items():
        v = p[k] or (NONE if k in ('run', 'post') else '')
        words.append((n, (shown(v) if k in ('target', 'license') and v else v).replace('\r', ' ').replace('\n', ' ')))
    out = ['[Version]', 'Class=IEXPRESS', 'SEDVersion=3', '[Options]', 'PackagePurpose=' + p['purpose'], 'ShowInstallProgramWindow=%d' % p['show'], 'HideExtractAnimation=%d' % p['hide'],
           'UseLongFileName=%d' % p['long'], 'InsideCompressed=0', 'CAB_FixedSize=0', 'CAB_ResvCodeSigning=%d' % p['reserve'], 'RebootMode=' + p['reboot'] + ('S' if p['silent'] else '')]
    out += ['%s=%%%s%%' % (n, n) for n, _v in words] + ['AdminQuietInstCmd=%AdminQuietInstCmd%', 'UserQuietInstCmd=%UserQuietInstCmd%']
    if p['purpose'] == CAB:
        out += ['LayoutINF=' + (shown(p['inf']) if p['inf'] else ''), 'SourceMedia=' + p['label']]
    out += ['SourceFiles=SourceFiles', '[Strings]'] + ['%s=%s' % w for w in words] + ['AdminQuietInstCmd=', 'UserQuietInstCmd=']
    for i, f in enumerate(p['files']):
        out.append('FILE%d="%s"' % (i, os.path.basename(f)))
        folders.setdefault(shown(os.path.dirname(f)).rstrip('\\') + '\\', []).append(i)
    out.append('[SourceFiles]')
    out += ['SourceFiles%d=%s' % (k, d) for k, d in enumerate(folders)]
    for k, ids in enumerate(folders.values()):
        out += ['[SourceFiles%d]' % k] + ['%%FILE%d%%=' % i for i in ids]
    _put(path, '\r\n'.join(out + ['']).encode('utf-8' if any(ord(c) > 255 for w in out for c in w) else 'cp1252', 'replace'))


def _put(path, data):
    """the whole file or nothing"""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), prefix='.iexpress-')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(tmp, 0o666 & ~mask)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


# ------------------------------------------------------------------------------------------ the cabinet
def short(name, used):
    """the 8.3 name of a file, as Windows makes it"""
    if re.fullmatch(r"[A-Za-z0-9_^$~!#%&{}()@'`-]{1,8}(\.[A-Za-z0-9_^$~!#%&{}()@'`-]{1,3})?", name) and name.lower() not in used:
        return name
    base, _d, ext = name.rpartition('.') if '.' in name.strip('.') else (name, '', '')
    base, ext = (re.sub(r"[^A-Za-z0-9_^$~!#%&{}()@'`-]", '', x).upper() for x in (base, ext))
    n = 1
    while True:
        s = (base or '_')[:7 - len(str(n))] + '~%d' % n + ('.' + ext[:3] if ext else '')
        if s.lower() not in used:
            return s
        n += 1


def stored_names(p):
    used, out = set(), []
    for f in p['files']:
        n = os.path.basename(f)
        n = n if p['long'] else short(n, used)
        used.add(n.lower())
        out.append(n)
    return out


def _sum(b, seed=0):
    k = len(b) & ~3
    a = array.array('I')
    a.frombytes(b[:k])
    s = functools.reduce(operator.xor, a, seed)
    t = b[k:]
    if t:
        s ^= functools.reduce(lambda v, c: v << 8 | c, t, 0)       # the last bytes stand the other way round
    return s


def cabinet(p, step=lambda name: None):
    names, folder = stored_names(p), []
    heads, at, total = [], 0, 0
    for f, n in zip(p['files'], names):
        try:
            total += os.path.getsize(f)
        except OSError:
            raise Bad('Unable to find %s.  Please check your packaged file list.' % f) from None
    if total > LIMIT:
        raise Bad('Error creating Cabinet.')
    blocks, rest, before = [], b'', b''

    def pack(b):
        nonlocal before
        z = zlib.compressobj(9, zlib.DEFLATED, -15, 9, zlib.Z_DEFAULT_STRATEGY, before) if before else zlib.compressobj(9, zlib.DEFLATED, -15, 9)
        d = b'CK' + z.compress(b) + z.flush()
        if len(d) > 32768 + 12:                                    # noise: one block as it is
            d = b'CK\x01' + struct.pack('<HH', len(b) & 0xffff, ~len(b) & 0xffff) + b
        size = struct.pack('<HH', len(d), len(b))
        blocks.append(struct.pack('<I', _sum(size, _sum(d))) + size + d)
        before = b
    for f, n in zip(p['files'], names):
        step(f)
        t = time.localtime(os.path.getmtime(f))
        utf = not n.isascii()
        got = 0
        try:
            with open(f, 'rb') as h:
                while True:
                    b = h.read(1 << 20)
                    if not b:
                        break
                    got += len(b)
                    rest += b
                    while len(rest) >= 32768:
                        pack(rest[:32768])
                        rest = rest[32768:]
        except OSError as e:
            raise Bad('Unable to read %s.  %s' % (f, e.strerror)) from None
        heads.append(struct.pack('<IIHHHH', got, at, 0, max(0, t.tm_year - 1980) << 9 | t.tm_mon << 5 | t.tm_mday, t.tm_hour << 11 | t.tm_min << 5 | t.tm_sec // 2, 0xA0 if utf else 0x20)
                     + n.encode('utf-8') + b'\0')
        at += got
    if rest or not blocks:
        pack(rest)
    if len(blocks) > 65535:
        raise Bad('Error creating Cabinet.')
    extra = struct.pack('<HBB', p['reserve'], 0, 0) + bytes(p['reserve']) if p['reserve'] else b''
    files, data = b''.join(heads), b''.join(blocks)
    first = 36 + len(extra) + 8
    head = struct.pack('<4sIIIIIBBHHHHH', b'MSCF', 0, first + len(files) + len(data), 0, first, 0, 3, 1, 1, len(names), 4 if extra else 0, 0, 0)
    return head + extra + struct.pack('<IHH', first + len(files), len(blocks), 1) + files + data


# ------------------------------------------------------------------------------------------ the program
def _tree(b, at, rva):
    names, ids = struct.unpack_from('<HH', b, at + 12)
    out = {}
    for i in range(names + ids):
        k, v = struct.unpack_from('<II', b, at + 16 + 8 * i)
        if k >> 31:
            k &= 0x7fffffff
            n = struct.unpack_from('<H', b, k)[0]
            k = b[k + 2:k + 2 + 2 * n].decode('utf-16-le')
        if v >> 31:
            out[k] = _tree(b, v & 0x7fffffff, rva)
        else:
            r, size = struct.unpack_from('<II', b, v)
            out[k] = b[r - rva:r - rva + size]
    return out


def _resources(tree, rva):
    dirs, todo = [], [tree]
    while todo:
        t = todo.pop(0)
        dirs.append(t)
        todo += [t[k] for k in _order(t) if isinstance(t[k], dict)]
    at, place = 0, {}
    for t in dirs:
        place[id(t)] = at
        at += 16 + 8 * len(t)
    entries, texts = at, {}
    leaves = [t[k] for t in dirs for k in _order(t) if not isinstance(t[k], dict)]
    at += 16 * len(leaves)
    for t in dirs:
        for k in t:
            if isinstance(k, str) and k not in texts:
                texts[k] = at
                at += 2 + 2 * len(k)
    at = (at + 15) & ~15
    out, data, n = bytearray(at), [], 0
    for t in dirs:
        o = place[id(t)]
        s = sum(isinstance(k, str) for k in t)
        struct.pack_into('<IIHHHH', out, o, 0, 0, 0, 0, s, len(t) - s)
        for i, k in enumerate(_order(t)):
            v = t[k]
            if isinstance(v, dict):
                to = place[id(v)] | 0x80000000
            else:
                to = entries + 16 * n
                struct.pack_into('<IIII', out, to, rva + at, len(v), 0, 0)
                pad = v + bytes(-len(v) % 8)
                data.append(pad)
                at += len(pad)
                n += 1
            struct.pack_into('<II', out, o + 16 + 8 * i, texts[k] | 0x80000000 if isinstance(k, str) else k, to)
    for k, o in texts.items():
        struct.pack_into('<H', out, o, len(k))
        out[o + 2:o + 2 + 2 * len(k)] = k.encode('utf-16-le')
    return bytes(out) + b''.join(data)


def _order(t):
    return sorted((k for k in t if isinstance(k, str)), key=str.upper) + sorted(k for k in t if isinstance(k, int))


def program(more):
    """stub.exe with these resources (name -> bytes) added"""
    with open(STUB, 'rb') as f:
        b = bytearray(f.read())
    pe = struct.unpack_from('<I', b, 60)[0]
    count, opt = struct.unpack_from('<H', b, pe + 6)[0], struct.unpack_from('<H', b, pe + 20)[0]
    last = pe + 24 + opt + 40 * (count - 1)
    _vs, rva, size, raw = struct.unpack_from('<4I', b, last + 8)
    if b[last:last + 5] != b'.rsrc':
        raise Bad('Unable to update resource.')
    tree = _tree(bytes(b[raw:raw + size]), 0, rva)
    tree.setdefault(10, {}).update({k: {1033: v} for k, v in more.items()})
    r = _resources(tree, rva)
    full = (len(r) + 511) & ~511
    struct.pack_into('<I', b, last + 8, len(r))
    struct.pack_into('<I', b, last + 16, full)
    struct.pack_into('<I', b, pe + 24 + 56, (rva + len(r) + 4095) & ~4095)          # SizeOfImage
    struct.pack_into('<II', b, pe + 24 + 96 + 16, rva, len(r))                       # the resources in the list of tables
    struct.pack_into('<I', b, pe + 24 + 64, 0)
    return bytes(b[:raw]) + r + bytes(full - len(r))


def ansi(s):
    return s.replace('\r\n', '\n').replace('\n', '\r\n').encode('cp1252', 'replace') + b'\0'


def command(p, cmd):
    """the command with the name its file has inside the package"""
    for f, n in zip(p['files'], stored_names(p)):
        b = os.path.basename(f)
        if cmd.lower() == b.lower():
            return n
        for lead in ('"%s"' % b, b + ' '):
            if cmd.lower().startswith(lead.lower()):
                return ('"%s"' % n if lead[0] == '"' else n + ' ') + cmd[len(lead):]
    return cmd


def make(p, step=lambda name: None, phase=lambda n: None):
    """phase(1): the cabinet, phase(2): the package"""
    phase(1)
    cab = cabinet(p, step)
    if p['purpose'] == CAB:
        phase(2)
        _put(p['target'], cab)
        if p['inf']:
            name = os.path.basename(p['target'])
            rows = ['[Version]', 'Signature="$CHICAGO$"', 'AdvancedINF=2.0', '', '[SourceDisksNames]', '1=%%Label%%,%s,0' % name, '', '[SourceDisksFiles]']
            _put(p['inf'], '\r\n'.join(rows + ['%s=1' % n for n in stored_names(p)] + ['', '[Strings]', 'Label="%s"' % p['label'].replace('"', ''), '']).encode('cp1252', 'replace'))
        return
    res = {'TITLE': ansi(p['title']), 'UPROMPT': ansi(p['prompt'] or NONE), 'FINISHMSG': ansi(p['finish'] or NONE), 'EXTRACTOPT': struct.pack('<I', int(p['hide'])), 'CABINET': cab,
           'RUNPROGRAM': ansi(NONE), 'POSTRUNPROGRAM': ansi(NONE), 'LICENSE': ansi(NONE), 'SHOWWINDOW': struct.pack('<I', p['show']), 'REBOOT': struct.pack('<I', 0)}
    if p['license']:
        try:
            with open(p['license'], 'rb') as f:
                t = f.read(60000)
        except OSError:
            raise Bad("Unable to open the License file '%s'." % p['license']) from None
        res['LICENSE'] = ansi((t.decode('utf-8-sig') if _utf8(t) else t.decode('cp1252', 'replace'))[:30000].replace('\r', ''))
    if p['purpose'] == INSTALL:
        res['RUNPROGRAM'] = ansi(command(p, p['run']))
        res['POSTRUNPROGRAM'] = ansi(command(p, p['post']) if p['post'] else NONE)
        res['REBOOT'] = struct.pack('<I', {'N': 0, 'A': 1, 'I': 2}[p['reboot']] | (4 if p['silent'] else 0))
    phase(2)
    try:
        _put(p['target'], program(res))
    except OSError as e:
        raise Bad("Could not create the target file '%s'.  %s" % (p['target'], e.strerror)) from None
