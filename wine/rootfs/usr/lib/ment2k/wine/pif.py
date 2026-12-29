#!/usr/bin/python3 -I
"""pif.py - program information files (.pif): what Properties of an MS-DOS program saves and dosrun.py starts it with.

  pif.load(FILE) -> dict (every key of DEFAULTS) or None        pif.save(FILE, dict)
  pif.beside(PROGRAM) -> the .pif that belongs to a program: same folder, same name, as Windows 2000 makes it

The file is Microsoft's: 369 bytes that every Windows knows, then blocks with a name. What Windows' published blocks have no place
for (idle sensitivity, font, "Warn if still active", ...) stands in a block of its own; other blocks are kept as they are.
"""
import os
import struct
import tempfile

DEFAULTS = {
    'title': '', 'program': '', 'params': '', 'folder': '', 'batch': '', 'run': 'normal', 'close': True, 'icon': '',
    'conventional': 'auto', 'ems': 'none', 'xms': 'auto', 'hma': True,                       # memory: auto, none or KB
    'full': False, 'lines': 0,                                                               # 0: as the program has it, 25, 43, 50
    'font': 'auto',                                                                          # auto or 8x12
    'suspend': False, 'idle': 50, 'exclusive': False, 'warn': True, 'paste': True, 'altenter': True}
BASIC, HEAD, W286, W386, WNT = b'MICROSOFT PIFEX', 0x171, b'WINDOWS 286 3.0', b'WINDOWS 386 3.0', b'WINDOWS NT  3.1'
OURS = b'MS-DOS SETTINGS'
KEYS = ('batch', 'run', 'icon', 'conventional', 'ems', 'xms', 'lines', 'font', 'idle', 'warn')
TITLE, PROGRAM, FOLDER, PARAMS = (2, 30), (0x24, 63), (0x65, 64), (0xa5, 64)
CLOSE, BACKGROUND, EXCLUSIVE, FULL, ALTENTER, NOHMA, POLL, PASTE = 0x10, 2, 4, 8, 0x100, 0x2000, 0x1000, 0x20000


def text(b):
    return b.split(b'\0')[0].decode('cp850').strip()


def blocks(d):
    """[(name, data)] behind the first 369 bytes"""
    res, at, seen = [], HEAD, set()
    while at + 22 <= len(d) and at not in seen:
        seen.add(at)
        name, (after, start, length) = d[at:at + 16].split(b'\0')[0], struct.unpack_from('<HHH', d, at + 16)
        if name != BASIC:
            res.append((name, d[start:start + length]))
        if after == 0xffff:
            break
        at = after
    return res


def number(v, other):
    return v if v in other else int(v) if str(v).isdigit() and int(v) <= 65535 else other[0]


def load(path):
    try:
        with open(path, 'rb') as f:
            d = f.read(65536)
    except OSError:
        return None
    if len(d) < HEAD:
        return None
    p = dict(DEFAULTS)
    for k, (at, n) in (('title', TITLE), ('program', PROGRAM), ('folder', FOLDER), ('params', PARAMS)):
        p[k] = text(d[at:at + n])
    if not p['program']:
        return None
    p['close'] = bool(d[0x63] & CLOSE)
    own = {}
    for name, b in blocks(d):
        if name == W386 and len(b) >= 104:
            conv, _least, _f, _b, ems, _e, xms, _x, flags, _t = struct.unpack_from('<8HIH', b)
            p['conventional'] = 'auto' if conv in (640, 0xffff) else str(conv)
            p['ems'] = 'none' if not ems else 'auto' if ems == 0xffff else str(ems)
            p['xms'] = 'none' if not xms else 'auto' if xms in (1024, 0xffff) else str(xms)
            p.update(suspend=not flags & BACKGROUND, exclusive=bool(flags & EXCLUSIVE), full=bool(flags & FULL), hma=not flags & NOHMA,
                     altenter=not flags & ALTENTER, paste=bool(flags & PASTE))
            if not flags & POLL:
                p['idle'] = 0
            p['params'] = text(b[40:104]) or p['params']
        elif name == OURS:
            own = dict(x.split('=', 1) for x in b.decode('utf-8', 'replace').split('\0')[0].split('\n') if '=' in x)
    for k, place in (('title', TITLE), ('program', PROGRAM), ('folder', FOLDER), ('params', PARAMS)):
        long, b = own.get('long_' + k), bytearray(HEAD)                                       # longer than the place in the first part
        if long and not put(b, place, long) and text(b[place[0]:sum(place)]) == text(d[place[0]:sum(place)]):
            p[k] = long
    for k in KEYS:
        if k in own:
            v = own[k]
            p[k] = v == '1' if isinstance(DEFAULTS[k], bool) else int(v) if isinstance(DEFAULTS[k], int) and v.isdigit() else v
    p['conventional'] = str(number(p['conventional'], ('auto',)))
    p['ems'], p['xms'] = str(number(p['ems'], ('none', 'auto'))), str(number(p['xms'], ('auto', 'none')))
    p['idle'] = min(max(int(p['idle']), 0), 100) if str(p['idle']).isdigit() else 50
    p['lines'] = p['lines'] if p['lines'] in (0, 25, 43, 50) else 0
    p['run'] = p['run'] if p['run'] in ('normal', 'min', 'max') else 'normal'
    return p


def put(b, place, value):
    at, n = place
    v = value.encode('cp850', 'replace')[:n - (0 if place == TITLE else 1)]
    b[at:at + n] = v.ljust(n, b' ' if place == TITLE else b'\0')
    return text(b[at:at + n]) == value.strip()


def save(path, p):
    p = {**DEFAULTS, **p}
    try:
        with open(path, 'rb') as f:
            old = f.read(65536)
    except OSError:
        old = b''
    kept = blocks(old) if len(old) >= HEAD else []
    b, long = bytearray(old[:HEAD] if len(old) >= HEAD else HEAD), {}
    if len(old) < HEAD:
        struct.pack_into('<HH', b, 0x20, 128, 128)
        b[0x64:0x65] = b'\0'
        b[0xe5:0xf5] = bytes((0, 0x7f, 1, 0, 0xff, 0x19, 0x50, 0, 0, 7, 0, 0, 0, 0, 0, 0))
        b[0x16f:0x171] = b'\0\0'
    for k, place in (('title', TITLE), ('program', PROGRAM), ('folder', FOLDER), ('params', PARAMS)):
        if not put(b, place, p[k]):
            long['long_' + k] = p[k]
    b[0x63] = b[0x63] & ~CLOSE | (CLOSE if p['close'] else 0)
    b[1] = -(sum(b[2:HEAD])) & 255
    e = dict(kept).get(W386)
    e = bytearray(e if e and len(e) >= 104 else struct.pack('<8HIH', 640, 128, 100, 50, 0, 0, 1024, 0, 0x21002, 0x1f).ljust(104, b'\0'))
    flags = struct.unpack_from('<I', e, 16)[0]
    for on, bit in ((not p['suspend'], BACKGROUND), (p['exclusive'], EXCLUSIVE), (p['full'], FULL), (not p['altenter'], ALTENTER),
                    (not p['hma'], NOHMA), (p['idle'] > 0, POLL), (p['paste'], PASTE)):
        flags = flags | bit if on else flags & ~bit
    kb = lambda v, auto: 0 if v == 'none' else auto if v == 'auto' else min(int(v), 0xfffe)
    struct.pack_into('<H', e, 0, kb(p['conventional'], 640))
    struct.pack_into('<H', e, 8, kb(p['ems'], 0xffff))
    struct.pack_into('<H', e, 12, kb(p['xms'], 1024))
    struct.pack_into('<I', e, 16, flags)
    e[40:104] = p['params'].encode('cp850', 'replace')[:63].ljust(64, b'\0')
    line = lambda k, v: '%s=%s' % (k, int(v) if isinstance(v, bool) else str(v).replace('\n', ' ').replace('\0', ' '))
    own = '\n'.join([line(k, p[k]) for k in KEYS] + [line(k, v) for k, v in long.items()]).encode() + b'\0'
    rows = [(n, x) for n, x in kept if n not in (W386, OURS)]
    if not any(n == W286 for n, _x in rows):
        rows.append((W286, struct.pack('<3H', 0, 0, 0)))
    if not any(n == WNT for n, _x in rows):
        side = lambda n: ('%SystemRoot%\\SYSTEM32\\' + n).encode().ljust(64, b'\0')
        rows.append((WNT, bytes(12) + side('CONFIG.NT') + side('AUTOEXEC.NT')))
    rows = [(BASIC, None), (W386, bytes(e))] + rows + [(OURS, own)]
    out, at = bytes(b), HEAD
    for i, (n, x) in enumerate(rows):
        start, size = (0, HEAD) if x is None else (at + 22, len(x))
        end = at + 22 + (0 if x is None else size)
        out += n[:15].ljust(16, b'\0') + struct.pack('<HHH', 0xffff if i == len(rows) - 1 else end, start, size) + (x or b'')
        at = end
    folder = os.path.dirname(os.path.abspath(path))
    fd, new = tempfile.mkstemp('.tmp', '~', folder)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(out)
        um = os.umask(0)
        os.umask(um)
        os.chmod(new, os.stat(path).st_mode & 0o777 if os.path.exists(path) else 0o666 & ~um)
        os.replace(new, path)
    except OSError:
        os.unlink(new)
        raise


def beside(program):
    base = os.path.splitext(program)[0]
    folder, name = os.path.split(base + '.pif')
    try:
        return next((os.path.join(folder, n) for n in sorted(os.listdir(folder or '.')) if n.lower() == name.lower()), base + '.pif')
    except OSError:
        return base + '.pif'
