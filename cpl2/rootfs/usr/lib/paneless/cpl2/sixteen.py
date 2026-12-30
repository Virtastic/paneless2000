#!/usr/bin/python3 -I
"""Display Properties > Effects > "Show icons using all possible colors", cleared: every picture of the icon theme in the 16 colours that
Windows 2000 then uses.  The reduced copies lie in the user's own ~/.local/share/icons/Win2K, which every program looks through before
the system's folder; `off` takes them away again.  The pictures chosen for the desktop icons (themes.py) live there too and stay.

  sixteen.py on|off|refresh          refresh: made again if an update has brought other icons"""
import json
import os
import subprocess
import sys

SYSTEM = '/usr/share/icons/Win2K'
ROOT = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'icons', 'Win2K')
MARK = os.path.join(ROOT, 'sixteen.json')
COLOURS = ((0, 0, 0), (128, 0, 0), (0, 128, 0), (128, 128, 0), (0, 0, 128), (128, 0, 128), (0, 128, 128), (128, 128, 128), (192, 192, 192),
           (255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 0, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255))
_mix, _pairs = [], {}


def on():
    return os.path.exists(MARK)


def _pair(c):
    """One of the 16, or two of them in turn, as the drawers of such icons did it: a pale yellow is white and yellow"""
    if not _mix:
        for i, a in enumerate(COLOURS):
            for b in COLOURS[i:]:
                apart = sum((x - y) ** 2 for x, y in zip(a, b))
                _mix.append((tuple((x + y) / 2 for x, y in zip(a, b)), apart * 0.06 + (300 if apart else 0), a, b))
    best = min(_mix, key=lambda m: 3 * (m[0][0] - c[0]) ** 2 + 4 * (m[0][1] - c[1]) ** 2 + 2 * (m[0][2] - c[2]) ** 2 + 3 * m[1])
    return best[2] + (255,), best[3] + (255,)


def reduce(im, dot=1):
    """Every dot in the 16 colours, and a dot is there or not: such icons know no half-transparent ones.  dot: 2 = drawn for the double size"""
    from PIL import Image
    im = im.convert('RGBA')
    w, none = im.width, (0, 0, 0, 0)
    out = []
    for i, p in enumerate(im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata()):
        if p[3] < 128:
            out.append(none)
            continue
        two = _pairs.get(p[:3])
        if two is None:
            two = _pairs[p[:3]] = _pair(p[:3])
        out.append(two[(i % w // dot + i // w // dot) & 1])
    new = Image.new('RGBA', im.size)
    new.putdata(out)
    return new


def stamp():
    try:
        s = os.stat(os.path.join(SYSTEM, 'icon-theme.cache'))
        return [int(s.st_mtime), s.st_size]
    except OSError:
        return []


def copy(rel):
    """One picture of the system in 16 colours, or the same link"""
    from PIL import Image
    src, dst = os.path.join(SYSTEM, rel), os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.islink(src):
        if os.path.lexists(dst):
            os.unlink(dst)
        os.symlink(os.readlink(src), dst)
        return
    with Image.open(src) as im:
        reduce(im, 2 if '@2/' in rel else 1).save(dst + '.new', 'PNG')
    os.replace(dst + '.new', dst)


def chosen():
    """names of the desktop icons that have a picture of the user's choice"""
    try:
        with open(os.path.expanduser('~/.config/paneless/themes/state.json'), encoding='utf-8') as f:
            return set(json.load(f).get('icons', {}))
    except (OSError, ValueError, AttributeError):
        return set()


def clear(keep):
    try:
        with open(MARK) as f:
            old = json.load(f)['files']
    except (OSError, ValueError, KeyError):
        old = []
    for rel in old:
        f = os.path.normpath(os.path.join(ROOT, rel))
        if f.startswith(ROOT + '/') and os.path.lexists(f) and os.path.basename(f)[:-4] not in keep:
            os.unlink(f)


def switch(want):
    keep = chosen()
    if want:
        clear(keep)
        files = []
        for top, _dirs, names in os.walk(SYSTEM):
            for n in names:
                rel = os.path.relpath(os.path.join(top, n), SYSTEM)
                if n.endswith('.png') and '/' in rel and n[:-4] not in keep:
                    try:
                        copy(rel)
                        files.append(rel)
                    except (OSError, ValueError) as e:              # a picture that cannot be read keeps its colours
                        print('sixteen: %s: %s' % (rel, e), file=sys.stderr)
        with open(MARK + '.new', 'w') as f:
            json.dump({'stamp': stamp(), 'files': files}, f)
        os.replace(MARK + '.new', MARK)
    elif on():
        clear(keep)
        os.unlink(MARK)
    if os.path.isdir(ROOT):
        cache = os.path.join(ROOT, 'icon-theme.cache')
        if on():                                                    # thousands of files: no program should have to list them
            subprocess.run(['gtk-update-icon-cache', '-f', '-t', '-q', ROOT], stderr=subprocess.DEVNULL)
        elif os.path.exists(cache):
            os.unlink(cache)


def tell():
    """The pictures the user chose once more in the right number of colours, and every running program looks again"""
    sys.path[:0] = ['/usr/lib/paneless/cpl2', '/usr/lib/python3/dist-packages']
    import themes
    themes.set_icons(themes.current_icons())


def main():
    what = sys.argv[1:]
    if what == ['refresh']:
        try:
            with open(MARK) as f:
                if json.load(f).get('stamp') == stamp():
                    return
        except OSError:
            return
        except ValueError:
            pass
        what = ['on']
    if what not in (['on'], ['off']):
        sys.exit(__doc__)
    switch(what == ['on'])
    tell()


if __name__ == '__main__':
    main()
