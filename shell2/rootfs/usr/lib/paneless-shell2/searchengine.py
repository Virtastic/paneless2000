# PANELESS shell2 - the file search engine behind paneless-search (no GTK in here).
#
# One worker thread per search, at nice +10 and idle I/O priority, so a search never makes the
# Pixelbook hot or the UI sluggish.  Candidates come from a directory walk (os.scandir, no
# symlink following, pseudo file systems skipped) or, for whole-disk name searches, from the
# plocate index (verified with lstat, so stale entries never show); the disk itself is read after
# it, for what is newer than the index.  "Containing text": searchtext.py.
# Results are handed to the UI in batches through a queue; cancel() stops within ~1 file.
import ctypes
import fnmatch
import os
import queue
import re
import stat
import subprocess
import threading
import time

import searchtext

PSEUDO_FS = {'proc', 'sysfs', 'devtmpfs', 'devpts', 'tmpfs', 'cgroup', 'cgroup2', 'securityfs', 'pstore',
             'debugfs', 'tracefs', 'configfs', 'fusectl', 'mqueue', 'hugetlbfs', 'bpf', 'autofs', 'binfmt_misc',
             'efivarfs', 'rpc_pipefs', 'nsfs', 'ramfs', 'squashfs', 'overlay', 'fuse.gvfsd-fuse', 'fuse.offlinefs', 'fuse.portal',
             'fuse.snapfuse', 'nfsd'}
SKIP_ROOT = ('/proc', '/sys', '/dev', '/run', '/snap', '/tmp/.X11-unix', '/var/lib/snapd', '/lost+found')
# "Search slow files": the folders of other computers that are met on the way
SLOW_FS = {'cifs', 'smb3', 'nfs', 'nfs4', 'ncpfs', '9p', 'fuse.sshfs', 'davfs', 'fuse.davfs2', 'fuse.gvfsd-fuse', 'fuse.offlinefs', 'fuse.rclone'}


def lower_priority():
    """nice +10 and the idle I/O class for the calling thread (Linux: per-thread)."""
    tid = threading.get_native_id()
    try:
        os.setpriority(os.PRIO_PROCESS, tid, 10)
    except OSError:
        pass
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        IOPRIO_WHO_PROCESS, IOPRIO_CLASS_IDLE = 1, 3
        libc.syscall(251, IOPRIO_WHO_PROCESS, tid, IOPRIO_CLASS_IDLE << 13)   # SYS_ioprio_set (x86_64)
    except (OSError, AttributeError):
        pass


def pseudo_mounts(slow=False):
    skip = PSEUDO_FS - SLOW_FS if slow else PSEUDO_FS | SLOW_FS
    out = set()
    try:
        with open('/proc/self/mounts') as f:
            for l in f:
                p = l.split()
                if len(p) >= 3 and p[2] in skip:
                    out.add(p[1].replace('\\040', ' '))
    except OSError:
        pass
    out.discard('/')
    return out


def name_regex(text, case=False):
    """Win2K rules: several names separated by ';' or ','; a name without wildcards matches
    anywhere in the file name ('budget' finds 'Budget 2000.xls')."""
    pats = [p.strip() for p in re.split(r'[;,]', text or '') if p.strip()]
    if not pats:
        return None
    parts = []
    for p in pats:
        if not any(c in p for c in '*?'):
            p = '*' + p + '*'
        elif '.' not in p and not p.endswith('*'):
            pass
        parts.append(fnmatch.translate(p))
    return re.compile('|'.join('(?:%s)' % x for x in parts), 0 if case else re.IGNORECASE)


class Query:
    def __init__(self, roots, named='', containing='', case=False, subfolders=True, show_hidden=False,
                 date=None, size=None, ctype=None, use_index=True, slow=False):
        self.roots = [os.path.realpath(r) for r in roots]
        self.named = named
        self.containing = containing
        self.case = case
        self.subfolders = subfolders
        self.show_hidden = show_hidden
        self.date = date            # (field 'mtime'|'ctime'|'atime', start_ts, end_ts) or None
        self.size = size            # ('min'|'max', bytes) or None
        self.ctype = ctype          # callable(path, is_dir) -> bool, or None
        self.use_index = use_index
        self.slow = slow


class Searcher(threading.Thread):
    """Results arrive in .results (queue of lists of (path, lstat)); .current = folder being scanned."""

    def __init__(self, q):
        super().__init__(daemon=True)
        self.q = q
        self.results = queue.Queue()
        self.cancelled = threading.Event()
        self.done = False
        self.current = ''
        self.found = 0
        self.used_index = False
        self._batch = []
        self._last = time.monotonic()
        self.rx = name_regex(q.named, q.case)
        self.needles = searchtext.Finder(q.containing, q.case, self.cancelled.is_set) if q.containing else None
        self.skip = pseudo_mounts(q.slow)
        self.seen = set()                # what the first of two passes looked at

    def cancel(self):
        self.cancelled.set()

    # ------------------------------------------------------------------ filters
    def _match(self, path, name, st):
        if self.rx is not None and not self.rx.match(name):
            return False
        isdir = stat.S_ISDIR(st.st_mode)
        if self.needles is not None:
            if isdir or not stat.S_ISREG(st.st_mode) or not st.st_size:
                return False
        if self.q.date:
            field, a, b = self.q.date
            t = getattr(st, 'st_' + field)
            if t < a or t > b:
                return False
        if self.q.size:
            if isdir:
                return False
            op, n = self.q.size
            if op == 'min' and st.st_size < n or op == 'max' and st.st_size > n:
                return False
        if self.q.ctype is not None and not self.q.ctype(path, isdir):
            return False
        return self.needles is None or self._contains(path)             # last: it takes the longest

    def _contains(self, path):
        try:
            return self.needles.inside(path)
        except OSError:
            return False

    def _emit(self, path, st):
        self._batch.append((path, st))
        self.found += 1
        now = time.monotonic()
        if len(self._batch) >= 200 or now - self._last > 0.15:
            self._flush()

    def _flush(self):
        if self._batch:
            self.results.put(self._batch)
            self._batch = []
        self._last = time.monotonic()

    # ------------------------------------------------------------------ candidate sources
    def _hidden(self, name):
        return name.startswith('.') and not self.q.show_hidden

    def walk(self, root, note=False):
        stack = [root]
        first = True
        while stack:
            if self.cancelled.is_set():
                return
            d = stack.pop()
            self.current = d
            try:
                it = os.scandir(d)
            except OSError:
                continue
            subdirs = []
            with it:
                for e in it:
                    if self.cancelled.is_set():
                        return
                    if self._batch and time.monotonic() - self._last > 0.15:
                        self._flush()
                    name = e.name
                    if self._hidden(name):
                        continue
                    p = e.path
                    try:
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISDIR(st.st_mode):
                        if p in self.skip or (root == '/' and p.startswith(SKIP_ROOT)):
                            continue
                        subdirs.append(p)
                    if p in self.seen:
                        continue
                    if note:
                        self.seen.add(p)
                    if self._match(p, name, st):
                        self._emit(p, st)
            if self.q.subfolders or first:
                if self.q.subfolders:
                    stack.extend(sorted(subdirs, reverse=True))
            first = False

    def index_candidates(self):
        """plocate (or mlocate) as the 'Indexing Service'.  Only for name searches."""
        if not self.q.named or not self.q.use_index:
            return None
        prog = next((p for p in ('plocate', 'locate') if _which(p)), None)
        if not prog:
            return None
        # locate semantics equal Win2K's: a name without wildcards matches anywhere in the name,
        # a glob matches the whole (base)name; several patterns are OR-ed
        pats = [x.strip() for x in re.split(r'[;,]', self.q.named) if x.strip()]
        argv = [prog, '-0', '-b'] + ([] if self.q.case else ['-i']) + ['--'] + pats
        try:
            self.proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         preexec_fn=lambda: os.nice(10))
        except OSError:
            return None
        return self.proc

    def run(self):
        lower_priority()
        try:
            whole_disk = self.q.subfolders and any(r == '/' for r in self.q.roots)
            proc = self.index_candidates() if whole_disk else None
            if proc is not None:
                self.used_index = True
                buf = b''
                roots = tuple(r.rstrip('/') + '/' for r in self.q.roots)
                while not self.cancelled.is_set():
                    chunk = proc.stdout.read(65536)
                    if not chunk:
                        break
                    buf += chunk
                    *paths, buf = buf.split(b'\0')
                    for bp in paths:
                        p = os.fsdecode(bp)
                        if not p.startswith(roots) and p not in self.q.roots:
                            continue
                        if p.startswith(SKIP_ROOT) or any(self._hidden(x) for x in p.split('/')):
                            continue
                        try:
                            st = os.lstat(p)
                        except OSError:
                            continue                  # stale index entry
                        self.current = os.path.dirname(p)
                        self.seen.add(p)
                        if self._match(p, os.path.basename(p), st):
                            self._emit(p, st)
                try:
                    proc.kill()
                except OSError:
                    pass
                rc = proc.wait()
                self.used_index = rc in (0, 1, -9)
            # the index is made once a day: the disk itself is read as well, for what is new since then; the user's own
            # files come first (what was seen before is left out)
            home = os.path.expanduser('~')
            if whole_disk:
                self.walk(home, True)
            for r in self.q.roots:
                if self.cancelled.is_set():
                    break
                self.walk(r, len(self.q.roots) > 1)
        finally:
            self._flush()
            self.done = True


def _which(p):
    for d in os.environ.get('PATH', '/usr/bin:/bin').split(':'):
        f = os.path.join(d, p)
        if os.access(f, os.X_OK):
            return f
    return None
