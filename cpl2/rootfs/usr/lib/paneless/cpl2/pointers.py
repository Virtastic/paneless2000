"""Pointer schemes of the user: Windows' .cur and .ani files (main.cpl, Pointers: Browse, Use Default, Save As, Delete) as a pointer
theme in ~/.icons. A theme holds the changed pointers only and takes the others from the scheme it was made from."""
import json
import os
import re
import shutil
import struct

import cairo

HOME = os.path.expanduser('~/.icons')                                               # where Ubuntu's libXcursor looks
MARK, OWN = 'paneless-pointers.json', ('PANELESS-Pointers-1', 'PANELESS-Pointers-2')      # OWN: changed, but not saved under a name
SIZES = (1, 2, 3)                                                                   # 32, 64, 96: as the schemes of the image


class Picture:
    """One frame: BGRA premultiplied, hot spot, milliseconds."""

    def __init__(self, w, h, xhot, yhot, data, delay=0):
        self.w, self.h, self.xhot, self.yhot, self.data, self.delay = w, h, xhot, yhot, data, delay


def dib(b, w):
    """The picture of an icon entry: colour rows and mask rows, bottom up."""
    size, bw, bh, _planes, bpp, comp = struct.unpack_from('<IiiHHI', b)
    used = struct.unpack_from('<I', b, 32)[0]
    if size < 40 or comp or bpp not in (1, 4, 8, 24, 32) or not 0 < bw <= 256 or not 0 < bh // 2 <= 256:
        raise ValueError('not a pointer')
    w, h = bw, bh // 2
    pal = [b[size + 4 * i:size + 4 * i + 3] for i in range((used or 1 << bpp) if bpp <= 8 else 0)]
    at = size + 4 * (len(pal) if bpp <= 8 else used)
    row, mrow = (w * bpp + 31) // 32 * 4, (w + 31) // 32 * 4
    mask = at + row * h
    if len(b) < mask + (mrow * h if bpp < 32 else 0):
        raise ValueError('too short')
    alpha = bpp == 32 and any(b[at + 3:mask:4])
    out = bytearray(4 * w * h)
    for y in range(h):
        src = at + row * (h - 1 - y)
        ms = mask + mrow * (h - 1 - y)
        for x in range(w):
            if bpp == 32:
                c, a = b[src + 4 * x:src + 4 * x + 3], b[src + 4 * x + 3]
            elif bpp == 24:
                c, a = b[src + 3 * x:src + 3 * x + 3], 255
            else:
                v = b[src + x * bpp // 8] >> (8 - bpp - x * bpp % 8) & (1 << bpp) - 1
                c, a = pal[v] if v < len(pal) else b'\0\0\0', 255
            if not alpha:
                clear = len(b) >= mask + mrow * h and b[ms + x // 8] >> (7 - x % 8) & 1
                if clear and any(c):                                # "invert what is below": X cannot, black can be seen
                    c, a = b'\0\0\0', 255
                else:
                    a = 0 if clear else 255
            i = 4 * (y * w + x)
            out[i:i + 4] = bytes(v * a // 255 for v in c) + bytes((a,))
    return w, h, bytes(out)


def png(b):
    import io
    s = cairo.ImageSurface.create_from_png(io.BytesIO(b))
    w, h = s.get_width(), s.get_height()
    t = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(t)
    cr.set_source_surface(s, 0, 0)
    cr.paint()
    t.flush()
    return w, h, bytes(t.get_data())


def cur(b, delay=0):
    """The entry nearest to 32 x 32 with the most colours."""
    zero, kind, n = struct.unpack_from('<HHH', b)
    if zero or kind not in (1, 2) or not 0 < n < 100:
        raise ValueError('not a pointer')
    best = None
    for i in range(n):
        w, h, _c, _r, xh, yh, size, at = struct.unpack_from('<BBBBHHII', b, 6 + 16 * i)
        d = b[at:at + size]
        depth = 32 if d[:4] == b'\x89PNG' else struct.unpack_from('<H', d, 14)[0]
        key = (abs((w or 256) - 32), -depth)
        if best is None or key < best[0]:
            best = (key, d, xh, yh, w)
    _k, d, xh, yh, w = best
    w, h, data = png(d) if d[:4] == b'\x89PNG' else dib(d, w)
    if kind == 1:                                                   # an icon has no hot spot
        xh, yh = w // 2, h // 2
    return Picture(w, h, min(xh, w - 1), min(yh, h - 1), data, delay)


def chunks(b, at, end):
    while at + 8 <= end:
        k, n = struct.unpack_from('<4sI', b, at)
        yield k, at + 8, min(at + 8 + n, end)
        at += 8 + n + (n & 1)


def ani(b):
    steps, jiffies, rate, seq, frames = 0, 6, None, None, []
    for k, s, e in chunks(b, 12, len(b)):
        if k == b'anih' and e - s >= 36:
            steps, jiffies = struct.unpack_from('<I', b, s + 8)[0], struct.unpack_from('<I', b, s + 28)[0]
        elif k in (b'rate', b'seq '):
            v = struct.unpack_from('<%dI' % ((e - s) // 4), b, s)
            rate, seq = (v, seq) if k == b'rate' else (rate, v)
        elif k == b'LIST' and b[s:s + 4] == b'fram':
            frames += [cur(b[s2:e2]) for k2, s2, e2 in chunks(b, s + 4, e) if k2 == b'icon']
    order = [i for i in seq or range(len(frames)) if i < len(frames)][:min(steps, 256) or 256]
    if not order:
        raise ValueError('no pictures')
    out = []
    for n, i in enumerate(order):
        f = frames[i]
        t = rate[n] if rate and n < len(rate) else jiffies
        out.append(Picture(f.w, f.h, f.xhot, f.yhot, f.data, max(1, t) * 1000 // 60))
    return out


def load(path):
    """The frames of a .cur or .ani file. ValueError: it is not one."""
    try:
        if os.path.getsize(path) > 4 << 20:
            raise ValueError('too big')
        with open(path, 'rb') as f:
            b = f.read()
        return ani(b) if b[:4] == b'RIFF' and b[8:12] == b'ACON' else [cur(b)]
    except (OSError, struct.error, IndexError, cairo.Error, MemoryError) as e:
        raise ValueError(str(e))


def bigger(p, k):
    if k == 1:
        return p.data
    row = 4 * p.w
    out = []
    for y in range(p.h):
        r = p.data[y * row:(y + 1) * row]
        out.append(b''.join(r[4 * x:4 * x + 4] * k for x in range(p.w)) * k)
    return b''.join(out)


def xcursor(frames):
    body, toc, at = [], [], 16 + 12 * len(frames) * len(SIZES)
    for k in SIZES:
        for p in frames:
            d = struct.pack('<9I', 36, 0xfffd0002, 32 * k, 1, p.w * k, p.h * k, p.xhot * k, p.yhot * k, p.delay) + bigger(p, k)
            toc.append(struct.pack('<III', 0xfffd0002, 32 * k, at))
            body.append(d)
            at += len(d)
    return b'Xcur' + struct.pack('<III', 16, 0x10000, len(toc)) + b''.join(toc + body)


class FileCursor:
    """For the pictures on the page: same get_surface() as mouse.ThemeCursor."""

    def __init__(self, frames, size, scale):
        p, k = frames[0], max(1, round(size / 32))
        self.keep = bytearray(bigger(p, k))
        s = cairo.ImageSurface.create_for_data(self.keep, cairo.FORMAT_ARGB32, p.w * k, p.h * k)
        s.set_device_scale(scale, scale)
        self.surface = (s, p.xhot * k / scale, p.yhot * k / scale)

    def get_surface(self):
        return self.surface


# ----------------------------------------------------------------------------- the schemes
def info(theme):
    """{'name', 'base', 'roles'} of a scheme of the user, or None"""
    try:
        with open(os.path.join(HOME, os.path.basename(theme), MARK), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) and 'base' in d and isinstance(d.get('roles'), dict) else None
    except (OSError, ValueError):
        return None


def saved():
    """[(theme, name)] of the schemes the user saved"""
    try:
        got = [(t, (info(t) or {}).get('name')) for t in sorted(os.listdir(HOME))]
    except OSError:
        return []
    return [(t, n) for t, n in got if n]


def same_names(base, name):
    """All names under which the scheme BASE has the pointer NAME (programs ask for many different ones)."""
    out = {name}
    for d in (HOME, '/usr/share/icons'):
        c = os.path.join(d, base, 'cursors')
        try:
            with open(os.path.join(c, name), 'rb') as f:
                want = f.read()
            for n in os.listdir(c):
                p = os.path.join(c, n)
                if os.path.getsize(p) == len(want):
                    with open(p, 'rb') as f:
                        if f.read() == want:
                            out.add(n)
            return out
        except OSError:
            continue
    return out


def folder(name):
    """A new folder for the scheme NAME (never the old one: running programs only look when the name changes)"""
    t = stem = 'pointers-' + (re.sub(r'[^A-Za-z0-9]+', '-', name).strip('-') or 'scheme')
    i = 1
    while os.path.lexists(os.path.join(HOME, t)):
        i += 1
        t = '%s-%d' % (stem, i)
    return t


def write(theme, name, base, roles, names):
    """ROLES: {pointer: file or {'from': theme}}; NAMES: {pointer: X name}. A pointer that is not in it is BASE's own."""
    out, tmp = os.path.join(HOME, theme), os.path.join(HOME, '.' + theme + '.new')
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, 'cursors'))
    keep = {}
    for role, src in roles.items():
        if isinstance(src, dict):                                   # taken along from another scheme of the user
            with open(os.path.join(HOME, os.path.basename(src['from']), 'cursors', names[role]), 'rb') as f:
                data = f.read()
            keep[role] = src.get('file', '')
        else:
            data = xcursor(load(src))
            keep[role] = src
        for n in same_names(base, names[role]):
            with open(os.path.join(tmp, 'cursors', n), 'wb') as f:
                f.write(data)
    with open(os.path.join(tmp, 'index.theme'), 'w', encoding='utf-8') as f:
        f.write('[Icon Theme]\nName=%s\nInherits=%s\n' % (name or 'Pointers', base))
    with open(os.path.join(tmp, MARK), 'w', encoding='utf-8') as f:
        json.dump({'name': name, 'base': base, 'roles': keep}, f, indent=1)
    shutil.rmtree(out, ignore_errors=True)
    os.rename(tmp, out)


def delete(theme):
    if info(theme) is not None:
        shutil.rmtree(os.path.join(HOME, os.path.basename(theme)), ignore_errors=True)
