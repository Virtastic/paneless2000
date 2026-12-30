# PANELESS Explorer - compact discs with an autorun.inf: "AutoPlay" is then the first, bold entry of the drive's menu and what a
# double click does; "Open" shows the files (shell32 8504).  Nothing is started because a disc was put in, only when asked for.
# Only programs on the disc itself count, and they go the way of any double-clicked Windows program (wine/), never run directly.
import os, re, shlex, threading
import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib
import shellns as ns

PROGRAM = re.compile(r'\.(exe|com|pif|scr|msi|bat|cmd)$', re.I)
PAGE = re.compile(r'\.(html?|txt|pdf|rtf|doc)$', re.I)
_seen = {}                      # folder of a disc -> (what to open, arguments) or None
_asked = set()                  # discs made ready once: one that was taken out of use stays so


def _find(root, name):
    """a file of the disc by its Windows name: \\ and /, any case; None for what lies outside"""
    at = root
    for part in re.split(r'[\\/]+', re.sub(r'^\.?[\\/]+', '', name)):
        if part in ('', '.'):
            continue
        if part == '..' or ':' in part:
            return None
        try:
            at = next(os.path.join(at, n) for n in sorted(os.listdir(at)) if n.lower() == part.lower())
        except (StopIteration, OSError):
            return None
    r = os.path.realpath(at)
    return r if os.path.isfile(r) and r.startswith(os.path.realpath(root) + '/') else None


def _read(root):
    inf = _find(root, 'autorun.inf')
    if inf is None:
        return None
    try:
        with open(inf, 'rb') as f:
            raw = f.read(65536)
    except OSError:
        return None
    text = raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'cp1252', 'replace')
    here, keys = False, {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('['):
            here = line.lower() == '[autorun]'
        elif here and '=' in line and not line.startswith(';'):
            k, v = line.split('=', 1)
            keys.setdefault(k.strip().lower(), v.strip())
    for key, kinds in (('open', (PROGRAM,)), ('shellexecute', (PROGRAM, PAGE))):
        try:
            words = [w.strip('"') for w in shlex.split(keys.get(key, ''), posix=False)]
        except ValueError:
            words = []
        if not words:
            continue
        p = _find(root, words[0]) or _find(root, words[0] + '.exe')
        if p and any(k.search(p) for k in kinds):
            return p, words[1:]
    return None


def play(item):
    """what AutoPlay of a drive in My Computer opens: (file, arguments), or None"""
    root = item.gfile.get_path() if item.gfile is not None else None
    return at(root) if root and item.tname == 'Compact Disc' else None


def at(root):
    if root not in _seen:
        _seen[root] = _read(root)
    return _seen[root]


def _optical(o):
    return '/sr' in (o.get_identifier('unix-device') or '')


def look():
    """discs in a drive are made ready and their autorun.inf is read, so that the menu need not wait for the disc"""
    mon = ns.DRIVES.monitor
    vols = [v for v in mon.get_volumes() if _optical(v)]
    now = {v.get_mount().get_root().get_path() for v in vols if v.get_mount()}
    for r in set(_seen) - now:
        del _seen[r]
    for r in now - set(_seen):
        if r:
            threading.Thread(target=at, args=(r,), daemon=True).start()
    ids = {(v.get_identifier('unix-device'), v.get_identifier('uuid') or v.get_name()): v for v in vols}
    _asked.intersection_update(ids)
    for k, v in ids.items():
        if k not in _asked and v.get_mount() is None and v.can_mount() and v.should_automount():
            _asked.add(k)
            v.mount(Gio.MountMountFlags.NONE, None, None, _ready)


def _ready(v, res):
    try:
        v.mount_finish(res)
    except GLib.Error:
        pass                    # opening the drive says what is wrong
