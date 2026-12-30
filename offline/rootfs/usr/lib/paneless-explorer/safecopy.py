"""One way to write a file that somebody already has a copy of (Briefcase): new file next to the old one, written to the disk, read back and compared,
and only then put in the old one's place. A stick pulled out, a full disk or a power cut leaves the old file whole; at worst a file .~bcs....tmp is left,
which the next update removes."""
import ctypes
import errno
import hashlib
import os
import re
import stat
import time

import paneless_oldname as oldname

BLOCK = 1 << 20
TEMP = re.compile(r'\.~bcs[0-9a-f]{12}\.tmp$')
STRONG = {'ext2', 'ext3', 'ext4', 'btrfs', 'xfs', 'f2fs', 'tmpfs', 'overlay', 'zfs'}      # their change time cannot be set by a program
libc = ctypes.CDLL(None, use_errno=True)


class Changed(OSError):
    """the file is not what it was when the user was asked"""


class Stop(Exception):
    """Cancel"""


def mounts():
    """[(mount point, file system, device)], the longest first"""
    out = []
    try:
        with open('/proc/self/mounts', encoding='utf-8', errors='surrogateescape') as f:
            for line in f:
                dev, at, fs = [re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), x) for x in line.split(' ')[:3]]
                out.append((at, fs, dev))
    except OSError:
        pass
    return sorted(out, key=lambda m: -len(m[0]))


def mount_of(path, table=None):
    p = os.path.realpath(path)
    for at, fs, dev in table or mounts():
        if p == at or p.startswith(at.rstrip('/') + '/'):
            return at, fs, dev
    return '/', '', ''


def stamp(st):
    """what tells quickly that a file was not touched. The last number says that it was touched just before we looked (its times cannot be trusted yet)"""
    return [st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino, 1 if time.time_ns() - st.st_ctime_ns < 100_000_000 else 0]


def same_stamp(old, st, strong):
    """True: surely the same file as then. None: nobody knows, compare the contents. False: the size is another one"""
    if not old:
        return None
    if old[0] != st.st_size:
        return False
    if strong and not old[4] and old[1:4] == [st.st_mtime_ns, st.st_ctime_ns, st.st_ino]:
        return True
    return None


def plain(st):
    return stat.S_ISREG(st.st_mode)


def digest(path, tick=None):
    """(sha256, stat) of a file. A file that is written to meanwhile is read again."""
    for _ in range(3):
        h = hashlib.sha256()
        with open(path, 'rb', buffering=0) as f:
            a = os.fstat(f.fileno())
            if not plain(a):
                raise OSError(errno.EINVAL, 'not a file', path)
            while True:
                b = f.read(BLOCK)
                if not b:
                    break
                h.update(b)
                if tick:
                    tick(len(b))
            z = os.fstat(f.fileno())
        if (a.st_size, a.st_mtime_ns) == (z.st_size, z.st_mtime_ns):
            return h.hexdigest(), z
    raise OSError(errno.EBUSY, os.strerror(errno.EBUSY), path)


def sync_dir(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError as e:
        if e.errno in (errno.EIO, errno.ENODEV, errno.ENXIO, errno.ENOSPC):
            raise                                                    # others: this file system cannot (network)


def rename_new(a, b):
    """rename that never replaces anything"""
    if libc.renameat2(-100, os.fsencode(a), -100, os.fsencode(b), 1) == 0:
        return
    e = ctypes.get_errno()
    if e not in (errno.EINVAL, errno.ENOSYS, errno.ENOTSUP):
        raise OSError(e, os.strerror(e), b)
    if os.path.lexists(b):                                           # a file system without that call
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), b)
    os.rename(a, b)


class Copy:
    """a file on its way: ready() writes the new file beside the old one, settle() puts it in its place"""
    __slots__ = ('src', 'dst', 'expect', 'tmp', 'sha', 'a', 'mode', 'size', 'done', 'error', 'token')


def ready(src, dst, expect=None, tick=None, want=None):
    """expect: the stat dst had when it was compared, None: dst must not exist. want: the sha256 src had when it was compared."""
    folder = os.path.dirname(dst)
    c = Copy()
    c.src, c.dst, c.expect, c.done, c.error, c.token = src, dst, expect, None, None, None
    c.tmp = os.path.join(folder, '.~bcs%s.tmp' % os.urandom(6).hex())
    fin = os.open(src, os.O_RDONLY | os.O_CLOEXEC)
    fd = -1
    ok = False
    try:
        a = c.a = os.fstat(fin)
        if not plain(a):
            raise OSError(errno.EINVAL, 'not a file', src)
        if expect is None and os.path.lexists(dst):
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), dst)
        fd = os.open(c.tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
        h = hashlib.sha256()
        while True:
            b = os.read(fin, BLOCK)
            if not b:
                break
            h.update(b)
            view = memoryview(b)
            while view:
                view = view[os.write(fd, view):]
            if tick:
                tick(len(b))
        z = os.fstat(fin)
        if (a.st_size, a.st_mtime_ns) != (z.st_size, z.st_mtime_ns) or want and h.hexdigest() != want:
            raise Changed(errno.EBUSY, 'changed while it was copied', src)
        c.a, c.sha, c.size = z, h.hexdigest(), z.st_size
        keep = z if expect is None else expect
        c.mode = stat.S_IMODE(keep.st_mode) & 0o777
        try:                                                         # a file system without modes (FAT) says no: it does not matter there
            os.fchmod(fd, c.mode | 0o200)
            if expect is not None and expect.st_gid != os.getegid():
                os.fchown(fd, -1, expect.st_gid)
        except OSError:
            pass
        try:
            for n in os.listxattr(src):
                if n.startswith('user.') and not oldname.ours(n):
                    os.setxattr(fd, n, os.getxattr(src, n))
        except OSError:
            pass
        os.close(fd)                                                 # a network folder says only now that the disk is full
        fd = -1
        ok = True
        return c
    finally:
        os.close(fin)
        if fd >= 0:
            os.close(fd)
        if not ok:
            _remove(c.tmp)


def _remove(p):
    try:
        os.unlink(p)
    except OSError:
        pass


def _flush(paths, whole=False):
    """everything written to the disks of these files is on them"""
    seen = set()
    for p in paths:
        fd = os.open(p, os.O_RDONLY | os.O_CLOEXEC)
        try:
            dev = os.fstat(fd).st_dev
            if len(paths) == 1 and not whole:
                os.fsync(fd)
            elif dev not in seen and libc.syncfs(fd):
                e = ctypes.get_errno()
                raise OSError(e, os.strerror(e), p)
            seen.add(dev)
        finally:
            os.close(fd)


def settle(copies, tick=None):
    """Read the new files back from the disk and put them in their places. c.done = (sha256, stat of src, stat of dst), or c.error"""
    try:
        if copies:
            _flush([c.tmp for c in copies])
    except OSError as e:
        for c in copies:
            c.error = e
    folders = set()
    for c in copies:
        try:
            if c.error:
                raise c.error
            h = hashlib.sha256()
            with open(c.tmp, 'rb', buffering=0) as f:
                try:
                    os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)       # read it from the disk, not from the memory
                except OSError:
                    pass
                while True:
                    b = f.read(BLOCK)
                    if not b:
                        break
                    h.update(b)
                    if tick:
                        tick(0)
            if h.hexdigest() != c.sha:
                raise OSError(errno.EIO, 'the copy is not the same as the file', c.dst)
            os.utime(c.tmp, ns=(c.a.st_atime_ns, c.a.st_mtime_ns))
            if not c.mode & 0o200:                                   # read-only, as it was
                os.chmod(c.tmp, c.mode)
            if c.expect is None:
                rename_new(c.tmp, c.dst)
            else:
                now = os.lstat(c.dst)
                if (now.st_size, now.st_mtime_ns) != (c.expect.st_size, c.expect.st_mtime_ns):
                    raise Changed(errno.EBUSY, 'changed while it was copied', c.dst)
                os.replace(c.tmp, c.dst)
            folders.add(os.path.dirname(c.dst))
            c.done = (c.sha, c.a, os.lstat(c.dst))
        except OSError as e:
            c.error = e
            _remove(c.tmp)
    try:
        if len(copies) == 1:
            for d in folders:
                sync_dir(d)
        elif folders:
            _flush(folders, True)
    except OSError as e:                                             # the disk is gone or full: nobody knows what is on it, the next look compares again
        for c in copies:
            c.done, c.error = None, c.error or e


def put(src, dst, expect=None, tick=None, want=None):
    """one file, at once; returns (sha256, stat of src, stat of dst)"""
    c = ready(src, dst, expect, tick, want)
    settle([c], tick)
    if c.error:
        raise c.error
    return c.done


def write(path, data):
    """a small file of our own (the database), whole or not at all"""
    folder = os.path.dirname(path)
    tmp = os.path.join(folder, '.~bcs%s.tmp' % os.urandom(6).hex())
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o666)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    sync_dir(folder)


def sweep(folder, names):
    """remove what an update that was cut off left behind (never a young one: another update may be writing it)"""
    for n in names:
        if TEMP.match(n):
            p = os.path.join(folder, n)
            try:
                if time.time() - os.lstat(p).st_ctime > 600:
                    os.unlink(p)
            except OSError:
                pass
