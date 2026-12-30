"""Backup engine of PANELESS Backup (ntbackup): tar archives compressed with zstd (.tar.zst).

No GUI code here, so it is also used headless by scheduled jobs (`paneless-ntbackup --run-job FILE`).
  plan(roots, excludes)          -> (files, bytes) estimate
  backup(dest, roots, excludes, label, progress, cancel) -> report dict (writes dest, appends catalog)
  list_members(archive)          -> [(name, size, isdir, mtime)]
  restore(archive, members, target, progress, cancel) -> report dict (never overwrites existing files)
Paths are stored relative to '/', so "Original location" restores to the same place.
Other mount points under a selected folder are not crossed (like Win2K, a drive is its own selection), unless the option
"Back up the contents of mounted drives" is on.

The five types of backup need Windows' archive attribute ("changed since it was last backed up"). Nothing on this system keeps
one, so a normal or incremental backup writes down what each file looked like (size, time of change, inode) in archive.db; a file
that is not in there or looks different now has the attribute.

The System State also has files that only an administrator may read (passwords of the accounts, keys of this computer). read_secrets() gets them
from the root helper after the administrator's password; a backup that holds them is a file only its owner may read, from its first byte on.
"""
import fnmatch
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import tarfile
import time

import ntbackup_efs

STATE = '::systemstate'          # "System State": the settings and start files of this computer, as far as this user may read them
STATE_PATHS = ('/etc', '/boot/grub', '/var/lib/dpkg/status', '/var/lib/dpkg/diversions', '/var/lib/apt/extended_states')
TYPES = ('Normal', 'Copy', 'Differential', 'Incremental', 'Daily')
OPTIONS = {'estimate': True, 'verify': False, 'mounted': False, 'restore': 'never', 'type': 'Normal', 'log': 'summary', 'exclude': []}
DEFAULT_EXCLUDES = ['~/.cache', '~/.local/share/Trash', '/swapfile', '/swap.img', '/hiberfil.sys']


def expand(p):
    return os.path.abspath(os.path.expanduser(p))


def data_dir():
    d = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'),
                     'paneless', 'ntbackup')
    os.makedirs(d, exist_ok=True)
    return d


def load_options():
    try:
        with open(os.path.join(data_dir(), 'options.json')) as f:
            got = json.load(f)
        out = {k: got[k] if type(got.get(k)) is type(v) else v for k, v in OPTIONS.items()}
    except (OSError, ValueError, AttributeError):
        out = dict(OPTIONS, exclude=[])
    out['type'] = out['type'] if out['type'] in TYPES else 'Normal'
    out['exclude'] = [e for e in out['exclude'] if isinstance(e, dict) and e.get('mask')]
    return out


def save_options(o):
    p = os.path.join(data_dir(), 'options.json')
    with open(p + '.new', 'w') as f:
        json.dump(o, f, indent=1)
    os.replace(p + '.new', p)


class Archive:
    """The archive attribute of the files of this user, see above"""

    def __init__(self):
        self.db = sqlite3.connect(os.path.join(data_dir(), 'archive.db'), timeout=30)
        self.db.execute('CREATE TABLE IF NOT EXISTS saved (path TEXT PRIMARY KEY, size INTEGER, mtime INTEGER, ino INTEGER)')

    @staticmethod
    def key(path):
        return os.fsencode(path).decode('utf-8', 'backslashreplace')        # names need not be valid text

    def is_set(self, path, ls):
        row = self.db.execute('SELECT size, mtime, ino FROM saved WHERE path = ?', (self.key(path),)).fetchone()
        return row != (ls.st_size, ls.st_mtime_ns, ls.st_ino)

    def clear(self, seen):
        with self.db:
            self.db.executemany('INSERT OR REPLACE INTO saved VALUES (?, ?, ?, ?)',
                                ((self.key(p), ls.st_size, ls.st_mtime_ns, ls.st_ino) for p, ls in seen))

    def close(self):
        self.db.close()


def chooser(kind, archive):
    """wanted(path, lstat) of a type of backup, for files"""
    if kind in ('Incremental', 'Differential'):
        return archive.is_set
    if kind == 'Daily':
        t = time.localtime()
        start = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
        return lambda p, ls: ls.st_mtime >= start
    return lambda p, ls: True


def catalog_path():
    return os.path.join(data_dir(), 'catalog.json')


def load_catalog():
    try:
        with open(catalog_path()) as f:
            cat = json.load(f)
    except (OSError, ValueError):
        cat = []
    return [c for c in cat if os.path.exists(c.get('file', ''))]


def add_catalog(entry):
    cat = [c for c in load_catalog() if c['file'] != entry['file']]
    cat.append(entry)
    with open(catalog_path(), 'w') as f:
        json.dump(cat, f, indent=1)


def _excluded(path, excludes):
    return any(path == e or path.startswith(e.rstrip('/') + '/') for e in excludes)


def masked(path, masks):
    """Options > Exclude Files: {'mask': '*.tmp', 'path': '/' or a folder, 'sub': also its subfolders}"""
    d, n = os.path.split(path)
    for m in masks:
        top = m.get('path') or '/'
        if fnmatch.fnmatchcase(n.lower(), m['mask'].lower()) and (d == top or m.get('sub', True) and (d + '/').startswith(top.rstrip('/') + '/')):
            return True
    return False


def mounted_drives():
    """Mount points of real drives and network drives (never /proc and the like)"""
    out = set()
    try:
        with open('/proc/self/mountinfo') as f:
            for ln in f:
                a, b = ln.split(' - ', 1)
                kind, src = b.split()[:2]
                if src.startswith('/dev/') and kind != 'squashfs' or kind in ('cifs', 'nfs', 'nfs4', 'fuse.sshfs', 'davfs'):
                    out.add(re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), a.split()[4]))
    except (OSError, ValueError):
        pass
    return out


def walk(roots, excludes, masks=(), mounted=False, missed=None):
    """Yield (abs path, lstat) for everything to back up (dirs first); other mounts only with `mounted`.
    missed(path, reason): a file or folder that cannot be read, so that no backup leaves something out without saying so"""
    def gone(e):
        if missed is not None and not isinstance(e, FileNotFoundError):       # one that was deleted meanwhile is no loss
            missed(e.filename, e.strerror)
    excludes = [expand(e) for e in excludes]
    drives = mounted_drives() if mounted else set()
    seen = set()
    for root in [p for r in roots for p in (STATE_PATHS if r == STATE else (r,))]:
        root = expand(root)
        if root in seen or _excluded(root, excludes):
            continue
        seen.add(root)
        try:
            rst = os.lstat(root)
        except OSError as e:
            if root not in STATE_PATHS:
                (missed or (lambda *_: None))(root, e.strerror)              # it was chosen by its name
            continue
        yield root, rst
        if not stat.S_ISDIR(rst.st_mode):
            continue
        dev = rst.st_dev
        for dp, dns, fns in os.walk(root, followlinks=False, onerror=gone):
            keep = []
            for d in sorted(dns):
                p = os.path.join(dp, d)
                try:
                    ls = os.lstat(p)
                except OSError as e:
                    gone(e)
                    continue
                if ls.st_dev != dev and p not in drives and not (mounted and ls.st_dev == os.lstat(dp).st_dev) or _excluded(p, excludes):
                    continue
                keep.append(d)
                yield p, ls
            dns[:] = keep
            for fn in sorted(fns):
                p = os.path.join(dp, fn)
                if _excluded(p, excludes) or masked(p, masks) or fn == '.aquota.user':        # the drive's own count of the disk quotas
                    continue
                try:
                    ls = os.lstat(p)
                except OSError as e:
                    gone(e)
                    continue
                if stat.S_ISREG(ls.st_mode) or stat.S_ISLNK(ls.st_mode):
                    yield p, ls


def plan(roots, excludes, cancel=None, kind='Normal', masks=(), mounted=False):
    files = size = 0
    ar = Archive()
    try:
        wanted = chooser(kind, ar)
        for p, ls in walk(roots, excludes, masks, mounted):
            if cancel is not None and cancel.is_set():
                break
            if not stat.S_ISDIR(ls.st_mode) and not wanted(p, ls):
                continue
            files += not stat.S_ISDIR(ls.st_mode)
            if stat.S_ISREG(ls.st_mode):
                size += ls.st_size
    finally:
        ar.close()
    return files, size


HELPER = '/usr/libexec/paneless-backup-helper'


class Secrets:
    """The closed part of the System State, in memory only: a tar file and what the helper itself could not read"""

    def __init__(self, data, notes=''):
        self.data = data
        self.failed = [tuple(x.split('\t', 1)) for x in notes.splitlines() if x.startswith('/') and '\t' in x]
        with self.open() as tf:
            self.sums = {'/' + m.name: hashlib.sha256(tf.extractfile(m).read()).digest() if m.isreg() else b'' for m in tf}

    def open(self):
        return tarfile.open(fileobj=io.BytesIO(self.data), mode='r:')


def read_secrets():
    """Asks for the administrator's password -> Secrets, or None when the question was closed or answered wrongly"""
    p = subprocess.run(['pkexec', HELPER, 'system-state'], capture_output=True, stdin=subprocess.DEVNULL)
    if p.returncode in (126, 127):
        return None
    if p.returncode:
        raise OSError(0, p.stderr.decode('utf-8', 'replace').strip()[-300:] or 'The System State could not be read.')
    return Secrets(p.stdout, p.stderr.decode('utf-8', 'surrogateescape'))


def private(folder):
    """Can this drive keep a file to its owner?  FAT and most network drives cannot"""
    path = os.path.join(folder, '.~backup%d' % os.getpid())
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except OSError:
        return True                       # the backup itself will say what is wrong
    try:
        os.fchmod(fd, 0o600)
        return stat.S_IMODE(os.fstat(fd).st_mode) == 0o600
    except OSError:
        return False
    finally:
        os.close(fd)
        os.unlink(path)


def _open_write(dest, mode=0o666):
    if os.path.lexists(dest):             # left by a power failure; its rights must not live on
        os.unlink(dest)
    out = os.fdopen(os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode), 'wb')
    if 'zst' in getattr(tarfile.TarFile, 'OPEN_METH', {}):
        try:
            tf = tarfile.open(fileobj=out, mode='w:zst')
        except BaseException:
            out.close()
            raise
        tf.paneless_file = out
        return tf, None
    # older Python: stream through the zstd program
    if not shutil.which('zstd'):
        raise RuntimeError('zstd is not installed')
    p = subprocess.Popen(['zstd', '-q', '-T0', '-c'], stdin=subprocess.PIPE, stdout=out)
    out.close()
    return tarfile.open(fileobj=p.stdin, mode='w|'), p


class _Exact:
    """Reads exactly `size` bytes of f. A file that shrinks (or cannot be read to its end) while it is
    backed up is filled up with zeros: left short, it would make the rest of the archive unreadable."""

    def __init__(self, f, size):
        self.f, self.left, self.error = f, size, None

    def read(self, n):
        n = min(n, self.left)
        data = b''
        if not self.error:
            try:
                data = self.f.read(n)
            except OSError as e:
                self.error = e.strerror
        if len(data) < n:
            self.error = self.error or 'it changed while it was being read'
            data += bytes(n - len(data))
        self.left -= n
        return data


def backup(dest, roots, excludes, label, progress=None, cancel=None, kind='Normal', masks=(), mounted=False, names=False, secrets=None):
    """progress(files_done, bytes_done, current_path); names: the report lists every file (a detailed log); secrets: what read_secrets() brought."""
    dest = expand(dest)
    excludes = list(excludes) + [dest]
    t0 = time.time()
    rep = {'label': label, 'file': dest, 'roots': roots, 'started': t0, 'files': 0, 'bytes': 0,
           'skipped': [], 'cancelled': False, 'type': kind, 'names': [], 'detailed': names, 'secrets': []}
    closed = secrets.sums if secrets and STATE in roots else {}

    def missed(path, why):
        if path not in closed:
            rep['skipped'].append('%s (%s)' % (path, why))
    ar = Archive()
    wanted, stored = chooser(kind, ar), []
    tmp = dest + '.part'
    tf, proc = _open_write(tmp, 0o600 if closed else 0o666)
    done = False
    try:
        for p, ls in walk(roots, excludes, masks, mounted, missed):
            if cancel is not None and cancel.is_set():
                rep['cancelled'] = True
                break
            isdir = stat.S_ISDIR(ls.st_mode)
            if p in closed or not isdir and not wanted(p, ls):
                continue
            f = None
            try:
                ti = tf.gettarinfo(p, p.lstrip('/') or '.')
                if ti is None:
                    continue
                if ti.isreg():
                    f = open(p, 'rb')
                    src = _Exact(f, ti.size)
                    data = ntbackup_efs.seal(ti, p, src)       # an encrypted file stays encrypted in the backup
                elif isdir:
                    ntbackup_efs.folder(ti, p)
            except (OSError, tarfile.TarError) as e:
                missed(p, getattr(e, 'strerror', None) or e)
                if f is not None:
                    f.close()
                continue
            # an error from here on is the backup file's (disk full): it ends the backup
            if f is None:
                tf.addfile(ti)
            else:
                with f:
                    tf.addfile(ti, data)
                if src.error:
                    rep['skipped'].append('%s (%s)' % (p, src.error))
                elif kind in ('Normal', 'Incremental'):
                    stored.append((p, ls))
            if names:
                rep['names'].append((p, isdir))
            rep['files'] += not stat.S_ISDIR(ls.st_mode)       # as in Windows 2000: folders are no files
            if stat.S_ISREG(ls.st_mode):
                rep['bytes'] += ls.st_size
            if progress:
                progress(rep['files'], rep['bytes'], p)
        if closed and not rep['cancelled']:
            with secrets.open() as src:              # all of them, whatever the type of the backup: they are a few small files
                for m in src:
                    p = '/' + m.name
                    if _excluded(p, [expand(e) for e in excludes]) or m.isreg() and masked(p, masks):
                        continue
                    tf.addfile(m, src.extractfile(m) if m.isreg() else None)
                    if m.isreg():
                        rep['secrets'].append(p)
                    if names:
                        rep['names'].append((p, m.isdir()))
                    rep['files'] += not m.isdir()
                    rep['bytes'] += m.size
            rep['skipped'] += ['%s (%s)' % x for x in secrets.failed]
        done = True
    finally:
        try:
            tf.close()
            if hasattr(tf, 'paneless_file'):
                tf.paneless_file.flush()
                os.fsync(tf.paneless_file.fileno())
                tf.paneless_file.close()
            if proc is not None:
                proc.stdin.close()
                if proc.wait() != 0:
                    raise OSError('zstd could not write %s' % tmp)
        except OSError:
            done = False
            raise
        finally:
            if not done:                # the previous backup in dest stays as it was
                os.unlink(tmp)
                ar.close()
    if rep['cancelled']:
        os.unlink(tmp)
        ar.close()
    else:
        os.replace(tmp, dest)
        ar.clear(stored)                # only now: the files are really in the backup
        ar.close()
        add_catalog({'type': kind, 'file': dest, 'label': label, 'created': t0, 'roots': roots,
                     'files': rep['files'], 'bytes': rep['bytes']})
    rep['ended'] = time.time()
    return rep


def verify(archive, progress=None, cancel=None, secrets=None):
    """Compares every file of a backup with the one on disk; those only an administrator may read with what the helper read"""
    closed = secrets.sums if secrets else {}
    rep = {'files': 0, 'bytes': 0, 'different': [], 'started': time.time(), 'cancelled': False}
    mode = 'r:zst' if 'zst' in getattr(tarfile.TarFile, 'OPEN_METH', {}) else 'r:*'
    with tarfile.open(archive, mode) as tf:
        for m in tf:
            if cancel is not None and cancel.is_set():
                rep['cancelled'] = True
                break
            p = '/' + m.name
            rep['files'] += not m.isdir()
            try:
                if p in closed:
                    if m.isreg() and hashlib.sha256(tf.extractfile(m).read()).digest() != closed[p]:
                        rep['different'].append(p)
                    rep['bytes'] += m.size
                elif m.isreg():
                    a = ntbackup_efs.contents(tf, m)
                    with open(p, 'rb') as b:
                        while True:
                            x, y = a.read(1 << 20), b.read(1 << 20)
                            if x != y:
                                rep['different'].append(p)
                                break
                            if not x:
                                break
                    rep['bytes'] += m.size
                elif m.issym() and os.readlink(p) != m.linkname:
                    rep['different'].append(p)
            except OSError:
                rep['different'].append(p)
            if progress:
                progress(rep['files'], rep['bytes'], p)
    rep['ended'] = time.time()
    return rep


def list_members(archive):
    out = []
    mode = 'r:zst' if 'zst' in getattr(tarfile.TarFile, 'OPEN_METH', {}) else 'r:*'
    with tarfile.open(archive, mode) as tf:
        for m in tf:
            out.append((m.name, m.size, m.isdir(), m.mtime))
    return out


def link(to, dst, target, swap):
    """A shortcut inside the file system comes back as it was, wherever it points. tarfile refuses the ones that lead out of the target, which left
    them out of every restore; nothing is written through one, because tarfile checks the real place of each file."""
    up, top = os.path.realpath(os.path.dirname(dst)), os.path.realpath(target)
    if os.path.commonpath([up, top]) != top:
        raise OSError(0, 'the folder is outside of the target')
    os.makedirs(up, exist_ok=True)
    os.symlink(to, swap or dst)
    if swap:
        os.replace(swap, dst)


def restore(archive, names, target, progress=None, cancel=None, replace='never', flat=False):
    """Extract the selected member names (a name selects its whole subtree) under target ('/' = the original location).
    replace: 'never' (Win2K's default), 'older' (only when the file on disk is older) or 'always'. A file that is replaced
    is swapped in one step, so it is never lost half way. flat: all files straight into the target (Single folder)."""
    target = expand(target)
    sel = [n.rstrip('/') for n in names]
    rep = {'file': archive, 'target': target, 'files': 0, 'bytes': 0, 'existing': [], 'skipped': [],
           'cancelled': False, 'started': time.time()}

    def chosen(n):
        return any(n == s or n.startswith(s + '/') for s in sel) if sel else True
    mode = 'r:zst' if 'zst' in getattr(tarfile.TarFile, 'OPEN_METH', {}) else 'r:*'
    with tarfile.open(archive, mode) as tf:
        for m in tf:
            if cancel is not None and cancel.is_set():
                rep['cancelled'] = True
                break
            if not chosen(m.name) or flat and m.isdir():
                continue
            name = os.path.basename(m.name) if flat else m.name
            dst = os.path.join(target, name)
            swap = None
            if os.path.lexists(dst) and not m.isdir():
                ls = os.lstat(dst)
                if stat.S_ISDIR(ls.st_mode) or replace == 'never' or replace == 'older' and int(ls.st_mtime) >= int(m.mtime):
                    rep['existing'].append(dst)
                    continue
                swap = '%s.~restore%d' % (name, os.getpid())
            try:
                if ntbackup_efs.is_sealed(m):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    ntbackup_efs.write(tf, m, dst)
                elif m.issym():
                    link(m.linkname, dst, target, swap and os.path.join(target, swap))
                elif swap:
                    tf.extract(m.replace(name=swap, deep=False), target, filter='data')
                    os.replace(os.path.join(target, swap), dst)
                else:
                    new = m.isdir() and not os.path.isdir(dst)
                    tf.extract(m.replace(name=name, deep=False) if flat else m, target, filter='data')
                    if new:
                        ntbackup_efs.make_folder(m, dst)
            except (OSError, tarfile.TarError, KeyError) as e:
                rep['skipped'].append('%s (%s)' % (dst, e))
                if swap and os.path.lexists(os.path.join(target, swap)):
                    os.unlink(os.path.join(target, swap))
                continue
            if not m.isdir():
                rep['files'] += 1
                rep['bytes'] += m.size
            if progress:
                progress(rep['files'], rep['bytes'], dst)
    rep['ended'] = time.time()
    return rep


def shown(path):
    """C:\\... as everywhere else (a scheduled job has no windows, but the same names)"""
    try:
        import st_common
        return st_common.win(path)
    except Exception:
        return path


def write_log(rep, kind='Backup'):
    """Win2K backup01.log style report; returns its path (Backup keeps the last 10 logs)."""
    d = data_dir()
    logs = [f for f in os.listdir(d) if f.startswith('backup') and f.endswith('.log') and f[6:8].isdigit()]
    newest = max(logs, key=lambda f: os.path.getmtime(os.path.join(d, f))) if logs else None
    n = (int(newest[6:8]) % 10 + 1) if newest else 1
    path = os.path.join(d, 'backup%02d.log' % n)
    t = time.localtime(rep['started'])
    ts = '%d/%d/%d at %d:%02d %s' % (t.tm_mon, t.tm_mday, t.tm_year, t.tm_hour % 12 or 12, t.tm_min,
                                    'AM' if t.tm_hour < 12 else 'PM')
    el = int(rep.get('ended', time.time()) - rep['started'])
    lines = []
    if kind == 'Backup':
        lines += ['Backup Status', 'Operation: Backup', 'Active backup destination: File',
                  'Media name: "%s"' % os.path.basename(rep['file']), '',
                  'Backup of "%s"' % ', '.join('System State' if r == STATE else shown(r) for r in rep['roots']),
                  'Backup set #1 on media #1', 'Backup description: "%s"' % rep['label'],
                  'Backup Type: %s' % rep.get('type', 'Normal'), '', 'Backup started on %s.' % ts]
    else:
        lines += ['Restore Status', 'Operation: Restore', 'Backup Identification Label: "%s"' %
                  os.path.basename(rep['file']), 'Restored to "%s"' % ('Original location' if rep['target'] == '/' else shown(rep['target'])), '',
                  'Restore started on %s.' % ts]
    if rep['cancelled']:
        lines.append('The operation was ended by the user.')
    else:
        lines.append('%s completed on %s.' % (kind, ts if el < 60 else time.strftime('%m/%d/%Y')))
    lines += ['Directories/Files: {:,}'.format(rep['files']), 'Bytes: {:,}'.format(rep['bytes']),
              'Time:  %d minutes and %d seconds' % (el // 60, el % 60)]
    for p, isdir in rep.get('names') or ():
        lines.append('Folder %s' % shown(p) if isdir else '    ' + os.path.basename(p))
    if rep.get('secrets'):
        lines += ['', 'This backup contains passwords and keys of this computer. Only you can open the file: keep it in a safe place.',
                  'Files that were read with the rights of an administrator:']
        lines += ['    ' + shown(p) for p in rep['secrets']] + ['']
    n = len(rep.get('skipped', []))
    if n:
        lines.append('%d file%s skipped.' % (n, ' was' if n == 1 else 's were'))
    for s in rep.get('skipped', []):
        name, _sep, why = s.partition(' (')        # never "path": that is where this report is written
        lines.append('Warning: %s was skipped.' % (shown(name) + _sep + why))
    for s in rep.get('existing', [])[:200]:
        lines.append('File "%s" already exists and was not replaced.' % shown(s))
    v = rep.get('verify')
    if v:
        lines += ['', '----------------------', '', 'Verify Status', 'Operation: Verify After Backup', '', 'Verified %d files.' % v['files']]
        lines += ['The file %s is different.' % shown(p) for p in v['different']]
        if v['different']:
            lines.append('%d file%s different.' % (len(v['different']), ' was' if len(v['different']) == 1 else 's were'))
    lines.append('----------------------')
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    return path
