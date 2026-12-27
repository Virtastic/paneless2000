# MENT2K shell2 - the file search engine behind ment2k-search (no GTK in here).
#
# One worker thread per search, at nice +10 and idle I/O priority, so a search never makes the
# Pixelbook hot or the UI sluggish.  Candidates come from a directory walk (os.scandir, no
# symlink following, pseudo file systems skipped) or, for whole-disk name searches, from the
# plocate index (verified with lstat, so stale entries never show).  "Containing text" is a
# bounded content scan (per-file byte cap, UTF-8 + UTF-16LE needles, case folding as asked).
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

PSEUDO_FS = {'proc', 'sysfs', 'devtmpfs', 'devpts', 'tmpfs', 'cgroup', 'cgroup2', 'securityfs', 'pstore',
             'debugfs', 'tracefs', 'configfs', 'fusectl', 'mqueue', 'hugetlbfs', 'bpf', 'autofs', 'binfmt_misc',
             'efivarfs', 'rpc_pipefs', 'nsfs', 'ramfs', 'squashfs', 'overlay', 'fuse.gvfsd-fuse', 'fuse.offlinefs', 'fuse.portal',
             'fuse.snapfuse', 'nfsd'}
SKIP_ROOT = ('/proc', '/sys', '/dev', '/run', '/snap', '/tmp/.X11-unix', '/var/lib/snapd', '/lost+found')
CONTENT_CAP = int(os.environ.get('MENT2K_SEARCH_CONTENT_CAP', str(64 * 1024 * 1024)))   # bytes per file
CHUNK = 1024 * 1024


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


def pseudo_mounts():
    out = set()
    try:
        with open('/proc/self/mounts') as f:
            for l in f:
                p = l.split()
                if len(p) >= 3 and p[2] in PSEUDO_FS:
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
                 date=None, size=None, ctype=None, use_index=True):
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
        self.needles = self._needles(q.containing, q.case)
        self.skip = pseudo_mounts()
        self.seen = None
        self._emitted = []

    @staticmethod
    def _needles(text, case):
        if not text:
            return None
        out = []
        for enc in ('utf-8', 'utf-16-le'):
            try:
                b = text.encode(enc)
            except UnicodeError:
                continue
            out.append(re.compile(re.escape(b), 0 if case else re.IGNORECASE))
        return out

    def cancel(self):
        self.cancelled.set()

    # ------------------------------------------------------------------ filters
    def _match(self, path, name, st):
        if self.rx is not None and not self.rx.match(name):
            return False
        isdir = stat.S_ISDIR(st.st_mode)
        if self.needles is not None:
            if isdir or not stat.S_ISREG(st.st_mode) or not self._contains(path, st.st_size):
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
        return True

    def _contains(self, path, size):
        try:
            with open(path, 'rb', buffering=0) as f:
                tail = b''
                read = 0
                while read < min(size, CONTENT_CAP):
                    if self.cancelled.is_set():
                        return False
                    buf = f.read(CHUNK)
                    if not buf:
                        break
                    read += len(buf)
                    data = tail + buf
                    for n in self.needles:
                        if n.search(data):
                            return True
                    tail = data[-256:]
        except OSError:
            return False
        return False

    def _emit(self, path, st):
        if self.seen is not None:
            if path in self.seen:
                return
        elif self.used_index:
            self._emitted.append(path)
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

    def walk(self, root):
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
            whole_disk = any(r == '/' for r in self.q.roots)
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
                        if self._match(p, os.path.basename(p), st):
                            self._emit(p, st)
                try:
                    proc.kill()
                except OSError:
                    pass
                rc = proc.wait()
                if rc not in (0, 1, -9) and self.found == 0 and not self.cancelled.is_set():
                    self.used_index = False          # index unreadable: fall back to walking
                    for r in self.q.roots:
                        self.walk(r)
                elif not self.cancelled.is_set():
                    # the index is refreshed daily: walk the home folder live, so files made
                    # today are found too (duplicates dropped)
                    self.seen = set(self._emitted)
                    self.walk(os.path.expanduser('~'))
            else:
                for r in self.q.roots:
                    if self.cancelled.is_set():
                        break
                    self.walk(r)
        finally:
            self._flush()
            self.done = True


def _which(p):
    for d in os.environ.get('PATH', '/usr/bin:/bin').split(':'):
        f = os.path.join(d, p)
        if os.access(f, os.X_OK):
            return f
    return None
