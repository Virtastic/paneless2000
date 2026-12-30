"""exeicons - Windows programs (.exe, .scr) and .ico files show their own icon in Explorer.

Explorer calls gicon(item, px, redraw) while painting. It never waits: a cached icon comes back as a
Gio.FileIcon of the exact pixel size; a missing one is queued for exe-icon (a background process,
one at a time, many files per run) and redraw() is called when it is done. The cache is keyed by
path, size and modification time (~/.cache/paneless/exe-icons), so a changed file gets a new icon.
Files bigger than MAX_FILE and files without an icon keep the generic icon.
"""
import hashlib
import os

SIZES = (16, 32, 48, 64)
MAX_FILE = 1 << 30          # 1 GiB: only headers and icon resources are read, but stay sane
MAX_ICO = 4 << 20
EXTS = ('.exe', '.scr', '.ico')
HELPER = '/usr/lib/paneless/wine/exe-icon'
CACHE = os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'), 'paneless', 'exe-icons')


def key(path, size, mtime):
    return hashlib.sha1(('%s\0%d\0%d' % (path, size, int(mtime))).encode('utf-8', 'surrogateescape')).hexdigest()


_known = {}          # key -> True (icons on disk) / False (no icon)
_queue = []          # paths waiting for the helper
_queued = set()
_running = False
_redraws = []


def _flush():
    global _running
    from gi.repository import Gio
    if _running or not _queue:
        return False
    batch = _queue[:64]
    del _queue[:64]
    try:
        proc = Gio.Subprocess.new([HELPER, CACHE] + batch, Gio.SubprocessFlags.STDOUT_SILENCE |
                                  Gio.SubprocessFlags.STDERR_SILENCE)
    except Exception:
        return False
    _running = True

    def done(p, res):
        global _running
        _running = False
        try:
            p.wait_finish(res)
        except Exception:
            pass
        _known.clear()                # re-check the cache for what was asked
        _queued.difference_update(batch)
        cbs = list(_redraws)
        del _redraws[:]
        for cb in cbs:
            try:
                cb()
            except Exception:
                pass
        if _queue:
            _flush()
    proc.wait_async(None, done)
    return False


def gicon(it, px, redraw=None):
    """Gio.Icon of item `it` (Explorer's model.Item) at px x px, or None (use the generic icon)."""
    if it.is_dir or getattr(it, 'kind', 'file') != 'file':
        return None
    name = it.gfile.get_basename() or ''
    if not name.lower().endswith(EXTS):
        return None
    path = it.gfile.get_path()
    if not path or it.size is None or it.size <= 0 or it.size > MAX_FILE:
        return None
    k = key(path, it.size, it.mtime or 0)
    have = _known.get(k)
    if have is None:
        if os.path.exists(os.path.join(CACHE, '%s-%d.png' % (k, SIZES[-1]))):
            have = True
        elif os.path.exists(os.path.join(CACHE, k + '.none')):
            have = False
        if have is not None:
            _known[k] = have
    if have:
        from gi.repository import Gio
        best = min((s for s in SIZES if s >= px), default=SIZES[-1])
        return Gio.FileIcon.new(Gio.File.new_for_path(os.path.join(CACHE, '%s-%d.png' % (k, best))))
    if have is None and os.path.exists(HELPER):
        if redraw is not None and redraw not in _redraws:
            _redraws.append(redraw)
        if path not in _queued:
            _queued.add(path)
            _queue.append(path)
            from gi.repository import GLib
            GLib.idle_add(_flush)
    return None
