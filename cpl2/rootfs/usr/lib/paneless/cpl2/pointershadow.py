#!/usr/bin/python3 -I
"""Mouse Properties > Pointers: "Enable pointer shadow".

X has no shadow of its own under the pointer, but its pictures may be half transparent. So the scheme in use is copied to
~/.icons/NAME-Shadow with a soft shadow drawn under every picture, and that copy is used; the switch is on while such a copy is in use.
As in Windows, the text cursor and the cross have none. Everything else about a scheme (its name, its own pointers) stays with NAME.

  pointershadow.py on|off|state|refresh     for the scheme in use; refresh: make the copy again if the scheme it was made from has changed"""
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys

import cairo

END = '-Shadow'
HOME = os.path.expanduser('~/.icons')                               # where Ubuntu's libXcursor looks first
SYSTEM = '/usr/share/icons'
MARK = 'paneless-shadow.json'
VERSION = 1
FLAT = ('xterm', 'text', 'ibeam', 'vertical-text', 'crosshair', 'cross', 'tcross')
RIGHT, DOWN, BLUR, DARK = 2, 2, 1.5, .5                             # in pixels of a 32-pixel pointer
IMAGE = 0xfffd0002


def plain(theme):
    """The scheme's own name."""
    return theme[:-len(END)] if theme.endswith(END) else theme


def shadowed(theme):
    return theme.endswith(END)


def folder(theme):
    for d in (HOME, SYSTEM):
        if os.path.isdir(os.path.join(d, theme)):
            return os.path.join(d, theme)
    return None


def files(theme, seen=()):
    """{pointer: file}, with what the scheme takes from others"""
    d = folder(theme)
    if d is None or theme in seen or len(seen) > 5:
        return {}
    out = {}
    try:
        with open(os.path.join(d, 'index.theme'), encoding='utf-8', errors='replace') as f:
            m = re.search(r'^Inherits\s*=\s*(.+)$', f.read(), re.M)
        for t in reversed(re.split(r'[,;]\s*', m.group(1).strip()) if m else ()):
            out.update(files(t.strip(), seen + (theme,)))
    except OSError:
        pass
    c = os.path.join(d, 'cursors')
    if os.path.isdir(c):
        out.update({n: os.path.join(c, n) for n in os.listdir(c) if os.path.isfile(os.path.join(c, n))})
    return out


def frame(w, h, xhot, yhot, px, k):
    """One picture (ARGB, premultiplied) with its shadow; it grows only where the shadow would be cut off."""
    r = max(1, round(BLUR * k))
    more_x, more_y = RIGHT * k + r, DOWN * k + r
    stride = 4 * w
    pic = cairo.ImageSurface.create_for_data(bytearray(px), cairo.FORMAT_ARGB32, w, h, stride)
    W, H = w + more_x, h + more_y
    soft = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(soft)
    cr.set_source_rgba(0, 0, 0, 1)
    cr.mask_surface(pic, RIGHT * k, DOWN * k)
    for dx, dy in ((1, 0), (0, 1)):                                 # a blur is every picture beside every other, added up
        new = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        cr = cairo.Context(new)
        cr.set_operator(cairo.OPERATOR_ADD)
        weights = [r + 1 - abs(i) for i in range(-r, r + 1)]
        for i, n in zip(range(-r, r + 1), weights):
            cr.set_source_surface(soft, i * dx, i * dy)
            cr.paint_with_alpha(n / sum(weights))
        soft = new
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(out)
    cr.set_source_surface(soft, 0, 0)
    cr.paint_with_alpha(DARK)
    cr.set_source_surface(pic, 0, 0)
    cr.paint()
    out.flush()
    data, row = bytes(out.get_data()), out.get_stride()
    rows = [data[y * row:y * row + 4 * W] for y in range(H)]
    while H > h and not any(rows[H - 1]):
        H -= 1
    while W > w and not any(any(rows[y][4 * W - 4:4 * W]) for y in range(H)):
        W -= 1
    return W, H, xhot, yhot, b''.join(rows[y][:4 * W] for y in range(H))


def shade(b):
    """A pointer file with shadows. ValueError: it is not one."""
    magic, head, _version, n = struct.unpack_from('<4sIII', b)
    if magic != b'Xcur' or n > 4096:
        raise ValueError('not a pointer')
    out, done = [], {}
    for i in range(n):
        kind, size, at = struct.unpack_from('<III', b, head + 12 * i)
        if kind != IMAGE:
            continue
        hd, _t, _s, _v, w, h, xh, yh, delay = struct.unpack_from('<9I', b, at)
        if not (0 < w <= 512 and 0 < h <= 512):
            raise ValueError('not a pointer')
        px = b[at + hd:at + hd + 4 * w * h]
        key = (w, h, px)
        if key not in done:
            done[key] = frame(w, h, xh, yh, px, max(1, round(size / 32)))
        W, H, _x, _y, data = done[key]
        out.append((size, struct.pack('<9I', 36, IMAGE, size, 1, W, H, xh, yh, delay) + data))
    toc, body, at = [], [], 16 + 12 * len(out)
    for size, d in out:
        toc.append(struct.pack('<III', IMAGE, size, at))
        body.append(d)
        at += len(d)
    return b'Xcur' + struct.pack('<III', 16, 0x10000, len(toc)) + b''.join(toc + body)


def stamp(theme):
    h = hashlib.sha1(b'%d' % VERSION)
    for t in (theme, theme + '-Console'):
        for n, p in sorted(files(t).items()):
            st = os.stat(p)
            h.update(('%s %d %d\n' % (n, st.st_size, int(st.st_mtime))).encode())
    return h.hexdigest()


def write(theme, name, inherits, have, mark):
    out, tmp = os.path.join(HOME, name), os.path.join(HOME, '.' + name + '.new')
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, 'cursors'))
    data = {}
    for n, p in have.items():
        with open(p, 'rb') as f:
            data[n] = f.read()
    flat = {data[n] for n in FLAT if n in data and not theme.endswith('-Console')}
    first = {}
    for n in sorted(data):
        q = os.path.join(tmp, 'cursors', n)
        if data[n] in first:                                        # many names, few pointers
            os.symlink(first[data[n]], q)
            continue
        first[data[n]] = n
        try:
            new = data[n] if data[n] in flat else shade(data[n])
        except (ValueError, struct.error, cairo.Error):
            new = data[n]
        with open(q, 'wb') as f:
            f.write(new)
    with open(os.path.join(tmp, 'index.theme'), 'w', encoding='utf-8') as f:
        f.write('[Icon Theme]\nName=%s\nInherits=%s\n' % (name, inherits))
    with open(os.path.join(tmp, MARK), 'w', encoding='utf-8') as f:
        json.dump({'from': theme, 'stamp': mark}, f)
    shutil.rmtree(out, ignore_errors=True)
    os.rename(tmp, out)


def mark(name):
    try:
        with open(os.path.join(HOME, name, MARK), encoding='utf-8') as f:
            return json.load(f).get('stamp')
    except (OSError, ValueError, AttributeError):
        return None


def make(theme):
    """The name of the copy with shadows; what was there already is used again. A folder that is not ours is left alone."""
    theme = plain(theme)
    name, now = theme + END, stamp(theme)
    have = files(theme)
    if not have or os.path.lexists(os.path.join(HOME, name)) and mark(name) is None or os.path.islink(HOME):
        return theme
    if mark(name) != now:
        write(theme, name, theme, have, now)
        con = os.path.join(SYSTEM, theme + '-Console', 'cursors')       # the Command Prompt's set: its "text" is the arrow
        if os.path.isdir(con):
            write(theme + '-Console', name + '-Console', name, {n: os.path.join(con, n) for n in os.listdir(con)}, now)
    return name


def themed(theme, on):
    """The scheme's name to be set: THEME or its copy with shadows."""
    try:
        return make(theme) if on else plain(theme)
    except (OSError, MemoryError):
        return plain(theme)


def tidy(theme):
    """Copies nobody uses any more, after the change to THEME."""
    try:
        there = os.listdir(HOME)
    except OSError:
        return
    for n in there:
        if n not in (theme, theme + '-Console') and n.endswith((END, END + '-Console')) and mark(n) is not None:
            shutil.rmtree(os.path.join(HOME, n), ignore_errors=True)


def run(*a, **env):
    try:
        return subprocess.run(a, capture_output=True, text=True, timeout=15, env=dict(os.environ, **env)).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def main(a):
    prop = ('xfconf-query', '-c', 'xsettings', '-p', '/Gtk/CursorThemeName')
    now = run(*prop) or 'default'
    if a == ['state']:
        print('on' if shadowed(now) else 'off')
    elif a in (['on'], ['off']):
        new = themed(now, a == ['on'])
        run(*prop, '--create', '-t', 'string', '-s', new)
        size = run('xfconf-query', '-c', 'xsettings', '-p', '/Gtk/CursorThemeSize')
        run('gsettings', 'set', 'org.mate.peripherals-mouse', 'cursor-theme', new)         # the window frames' pointer
        run('xsetroot', '-cursor_name', 'left_ptr', XCURSOR_THEME=new, XCURSOR_SIZE=size if size.isdigit() else '32')
        tidy(new)
    elif a == ['refresh']:
        if shadowed(now) and mark(now) is not None:
            make(now)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
