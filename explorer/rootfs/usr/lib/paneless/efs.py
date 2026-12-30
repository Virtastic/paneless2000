"""Encrypting File System: what stands behind "Encrypt contents to secure data" and CIPHER.  No window code here.

The kernel's own file encryption on ext4 (fscrypt, AES-256).  Every user has a key of his own ("policy"); it is opened by his logon password
(pam_fscrypt) and, if that is lost, by a recovery agent's certificate (paneless-efs-helper makes and keeps both).  With the key open everything
reads and writes the files as if nothing were there; without it the kernel refuses them, whoever asks.

An encrypted folder can only hold what has the same key, and only an empty folder can be given one.  So what is there already is changed like this:
  a file      an encrypted copy is written in the user's work folder, brought to the disk, read back and compared, given date, rights and
              attributes, and then takes the place of the file in one step (RENAME_EXCHANGE).  Only then the old one goes.
  a folder    first its files, each where it is.  Then a new encrypted folder tree gets the same files as second names (hard links: no data is
              copied) and takes the place of the old tree in one step.  What a program put into the old tree meanwhile is brought over.
At every moment there is one complete file at its place; what a power cut leaves in the work folder is looked through at the next logon (tidy).
A file another program has open is never touched (a lease tells).

  python3 -I efs.py job        one job as JSON on standard input, progress and questions as JSON lines (Explorer)
  python3 -I efs.py logon      at logon: tidy up, exit code 3 = the key of this user is closed
"""
import ctypes
import errno
import fcntl
import json
import os
import re
import signal
import stat
import struct
import sys
import time

import paneless_oldname as oldname                 # files of release 23 have these two attributes under the old name

BASE = os.environ.get('PANELESS_EFS_BASE', '/var/lib/paneless/efs')
SET_POLICY, GET_POLICY, KEY_STATUS, GETFLAGS = 0x800C6613, 0xC0096616, 0xC080661A, 0x80086601
ENCRYPT_FL, STATX_ENCRYPTED = 0x800, 0x800
EXCHANGE, NOREPLACE = 2, 1
MODE = 'user.paneless.efs-mode'               # the rights of a file before it was encrypted, for the way back
BORN = 'user.paneless.created'                # the date it was created: the encrypted copy is a new file
MARGIN = 64 << 20                           # room that stays free on the disk
AT = -100
# Windows' own sentences (kernel32)
WORDS = {2: 'The system cannot find the file specified.', 5: 'Access is denied.', 19: 'The media is write protected.',
         32: 'The process cannot access the file because it is being used by another process.', 112: 'There is not enough space on the disk.',
         6000: 'The specified file could not be encrypted.', 6001: 'The specified file could not be decrypted.',
         6002: 'The specified file is encrypted and the user does not have the ability to decrypt it.',
         6003: 'There is no valid encryption recovery policy configured for this system.',
         6004: 'The required encryption driver is not loaded for this system.', 6006: 'There are no EFS keys defined for the user.',
         6009: 'The specified file is read only.', 6010: 'The directory has been disabled for encryption.'}
libc = ctypes.CDLL(None, use_errno=True)


class EfsError(OSError):
    """code: Windows' number of the error"""

    def __init__(self, code, path='', more=''):
        super().__init__(errno.EIO, WORDS[code] + (' ' + more if more else ''))
        self.code, self.path = code, path


def windows(e, path='', encrypting=True):
    """an OSError as Windows would report it"""
    if isinstance(e, EfsError):
        return e
    code = {errno.ENOENT: 2, errno.EACCES: 5, errno.EPERM: 5, errno.EROFS: 19, errno.EBUSY: 32, errno.ETXTBSY: 32, errno.EAGAIN: 32,
            errno.ENOSPC: 112, errno.EDQUOT: 112, errno.ENOKEY: 6002}.get(e.errno, 6000 if encrypting else 6001)
    return EfsError(code, path)


# ---- what the kernel says
def encrypted(path):
    """True if this file or folder is encrypted; asks without opening it, so it also knows of files it cannot read"""
    b = ctypes.create_string_buffer(256)
    if libc.statx(AT, os.fsencode(path), 0x100, 0, b):
        return False
    return bool(struct.unpack_from('=Q', b, 8)[0] & STATX_ENCRYPTED)


def policy(path):
    """the 24 bytes of its policy, None if it is not encrypted"""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        b = bytearray(struct.pack('=Q', 24) + bytes(24))
        try:
            fcntl.ioctl(fd, GET_POLICY, b)
        except OSError as e:
            if e.errno in (errno.ENODATA, errno.ENOTTY, errno.EOPNOTSUPP):
                return None
            raise
        return bytes(b[8:32])
    finally:
        os.close(fd)


def set_policy(path, pol):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fcntl.ioctl(fd, SET_POLICY, bytearray(pol))
        os.fsync(fd)
    finally:
        os.close(fd)


def key_open(ident, at='/'):
    """is the key with this name (32 hex digits) open on this disk?"""
    fd = os.open(at, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        b = bytearray(struct.pack('=II', 2, 0) + bytes.fromhex(ident) + bytes(16 + 24 + 64))
        try:
            fcntl.ioctl(fd, KEY_STATUS, b)
        except OSError:
            return False
        return struct.unpack_from('=I', b, 64)[0] == 2
    finally:
        os.close(fd)


def rename2(a, b, flags):
    if libc.renameat2(AT, os.fsencode(a), AT, os.fsencode(b), flags):
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), b)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


# ---- the state of this computer and of the user
def _json(name):
    try:
        with open(os.path.join(BASE, name), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def config():
    """{'agents': [certificate as PEM, ...]}; {} = nobody has encrypted anything on this computer yet"""
    return _json('config.json')


def account(uid=None):
    """{'policies': [name, ...]} of a user, the last one is the current key; {} = none yet"""
    return _json('users/%d.json' % (os.getuid() if uid is None else uid))


def locked_out(name):
    """what an administrator has to know before he sets a password: '' or a sentence"""
    import pwd
    try:
        uid = pwd.getpwnam(name).pw_uid
    except KeyError:
        return ''
    if not account(uid).get('policies'):
        return ''
    return ('%s has encrypted files. With a new password they cannot be opened until %s types the old password or uses the recovery certificate of this '
            'computer.\n\nIf the old password is not known and there is no recovery certificate, the encrypted files are lost.\n\nDo you want to set the '
            'new password?' % (name, name))


def work(uid=None):
    return os.path.join(BASE, 'work', str(os.getuid() if uid is None else uid))


def anchor(ident, uid=None):
    """an encrypted folder of the user with this key"""
    return os.path.join(work(uid), 'key-' + ident)


def current():
    """the name of the user's key, or EfsError"""
    a = account()
    if not a.get('policies'):
        raise EfsError(6006)
    if not key_open(a['policies'][-1]):
        raise EfsError(6002)
    return a['policies'][-1]


def disk_ok(path):
    """can this file system encrypt at all (ext4 on the system drive)?"""
    try:
        with open('/proc/self/mountinfo') as f:
            kinds = {ln.split()[2]: ln.split(' - ')[1].split()[0] for ln in f}
        st = os.stat(path)
        return kinds.get('%d:%d' % (os.major(st.st_dev), os.minor(st.st_dev))) == 'ext4' and st.st_dev == os.stat('/var/lib').st_dev \
            and os.path.exists('/usr/bin/fscrypt')
    except (OSError, IndexError):
        return False


def home():
    import pwd
    return os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)


def refuse(path):
    """what must never be encrypted: the user folder itself, the settings and programs in it that are read before or while he logs on,
    and everything that does not belong to him"""
    p = os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))
    st = os.lstat(p)
    if st.st_uid != os.getuid() or os.getuid() == 0:
        raise EfsError(5, path)
    h = home()
    if h == p or h.startswith(p + '/') or p.startswith(h + '/.') or p.startswith(BASE + '/'):
        raise EfsError(6010, path)
    if not disk_ok(p):
        raise EfsError(6004, path)
    if stat.S_ISDIR(st.st_mode) and os.path.ismount(p):
        raise EfsError(6010, path)


# ---- one file
class Lease:
    """nobody else has this file open, and whoever wants to open it waits until we are done"""

    def __init__(self, fd, path):
        self.fd, self.path = fd, path

    def __enter__(self):
        try:
            fcntl.fcntl(self.fd, 10, signal.SIGURG)                      # F_SETSIG: SIGURG does nothing, SIGIO would end the program
            fcntl.fcntl(self.fd, fcntl.F_SETLEASE, fcntl.F_WRLCK)
        except OSError as e:
            if e.errno == errno.EAGAIN:
                raise EfsError(32, self.path) from None
            raise
        return self

    def kept(self):
        return fcntl.fcntl(self.fd, fcntl.F_GETLEASE) == fcntl.F_WRLCK

    def __exit__(self, *_a):
        try:
            fcntl.fcntl(self.fd, fcntl.F_SETLEASE, fcntl.F_UNLCK)
        except OSError:
            pass


def _token():
    return '%x-%s' % (time.time_ns(), os.urandom(4).hex())


def _attributes(src, dst, st, mode):
    """rights, dates and extended attributes"""
    for n in os.listxattr(src, follow_symlinks=False):
        try:
            os.setxattr(dst, n, os.getxattr(src, n, follow_symlinks=False), follow_symlinks=False)
        except OSError as e:
            if n.startswith(('user.', 'system.posix_acl')):
                raise EfsError(6000, src) from e
    os.chmod(dst, mode)
    os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns))


def _kept_mode(path):
    """the rights from before it was encrypted; OSError or ValueError without them. Both names there (an older release had it in between): what both allow"""
    found = oldname.allxattr(path, MODE)
    if not found:
        raise OSError(errno.ENODATA, os.strerror(errno.ENODATA), path)
    mode = 0o7777
    for v in found:
        mode &= int(v, 8)
    return mode


def _birth(path):
    b = ctypes.create_string_buffer(256)
    if libc.statx(AT, os.fsencode(path), 0x100, 0x800, b) or not struct.unpack_from('=I', b, 0)[0] & 0x800:
        return 0
    return struct.unpack_from('=q', b, 0x50)[0]


def room(size, at):
    v = os.statvfs(at)
    if v.f_bavail * v.f_frsize < size + MARGIN:
        raise EfsError(112)


def _copy(fin, path, size, tick):
    """the data, with its holes, on the disk and read back -> nothing, or an error with the copy removed"""
    import hashlib
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        a, pos = hashlib.blake2b(), 0
        while pos < size:
            try:
                start = os.lseek(fin, pos, os.SEEK_DATA)
            except OSError as e:
                if e.errno != errno.ENXIO:
                    raise
                break
            stop = os.lseek(fin, start, os.SEEK_HOLE)
            while start < stop:
                b = os.pread(fin, min(1 << 20, stop - start), start)
                if not b:
                    raise OSError(errno.EIO, 'short')
                a.update(struct.pack('=Q', start) + b)
                done = 0
                while done < len(b):
                    done += os.pwrite(fd, b[done:], start + done)
                start += len(b)
                tick(len(b))
            pos = stop
        os.ftruncate(fd, size)
        os.fsync(fd)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)               # what is compared comes from the disk, not from memory
        b, pos = hashlib.blake2b(), 0
        os.lseek(fin, 0, os.SEEK_SET)
        while pos < size:                                                # the same pieces as the original has
            try:
                start = os.lseek(fin, pos, os.SEEK_DATA)
            except OSError as e:
                if e.errno != errno.ENXIO:
                    raise
                break
            stop = os.lseek(fin, start, os.SEEK_HOLE)
            while start < stop:
                d = os.pread(fd, min(1 << 20, stop - start), start)
                if not d:
                    raise OSError(errno.EIO, 'short')
                b.update(struct.pack('=Q', start) + d)
                start += len(d)
            pos = stop
        if a.digest() != b.digest() or os.fstat(fd).st_size != size:
            raise OSError(errno.EIO, 'the copy is not the same')
    except BaseException:
        os.unlink(path)
        raise
    finally:
        os.close(fd)


def note(tok, what):
    """for the time after a power cut: what the entry in the work folder is"""
    p = os.path.join(work(), 'plain', tok + '.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(what, f)
        f.flush()
        os.fsync(f.fileno())
    return p


def convert(path, to, tick=lambda n: None, inside=False):
    """a file gets the key `to`, or none (None).  inside: it is in a folder that is being changed, where a read-only file cannot stay behind.  Nothing else has it open; the old one goes when the new one is complete at its place"""
    st = os.lstat(path)
    if st.st_nlink > 1:                                                  # its other name would keep the old contents
        raise EfsError(6000 if to else 6001, path, 'It has more than one name.')
    if not inside and not st.st_mode & stat.S_IWUSR:
        raise EfsError(6009, path)
    if st.st_uid != os.getuid():
        raise EfsError(5, path)
    folder = os.path.dirname(path)
    if not os.access(folder, os.W_OK):
        raise EfsError(5, path)
    here = policy(folder)
    if here is not None:                                                 # an encrypted folder takes nothing but its own key
        raise EfsError(6000 if to else 6001, path, 'The folder that contains it is encrypted.')
    room(st.st_blocks * 512, folder)
    dates = os.stat(folder)
    tok = _token()
    plain = os.path.join(work(), 'plain', tok)
    made = os.path.join(anchor(to), tok) if to else plain
    # O_RDWR would count as an own writer; the lease only allows this one descriptor
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    jot = None
    try:
        with Lease(fd, path) as lease:
            st = os.fstat(fd)
            _copy(fd, made, st.st_size, tick)
            try:
                mode = stat.S_IMODE(st.st_mode)
                if to:
                    new = mode & 0o700
                else:
                    try:
                        new = _kept_mode(path) & 0o777
                    except (OSError, ValueError):
                        new = mode
                _attributes(path, made, st, 0o600)
                if to and not encrypted(path):
                    oldname.setxattr(made, MODE, b'%o' % mode)
                elif not to:
                    try:
                        oldname.removexattr(made, MODE)
                    except OSError:
                        pass
                if not oldname.hasxattr(made, BORN):
                    os.setxattr(made, BORN, b'%d' % _birth(path))
                os.chmod(made, new)
                os.utime(made, ns=(st.st_atime_ns, st.st_mtime_ns))
                f = os.open(made, os.O_RDONLY | os.O_CLOEXEC)
                try:
                    os.fsync(f)
                finally:
                    os.close(f)
                jot = note(tok, {'is': 'file', 'path': path})
                if made != plain:                                        # out of the encrypted folder: from here the two can change places
                    os.rename(made, plain)
                    made = plain
                sync_dir(os.path.join(work(), 'plain'))
                now = os.fstat(fd)
                if not lease.kept() or (now.st_mtime_ns, now.st_size) != (st.st_mtime_ns, st.st_size) or not os.path.samestat(now, os.lstat(path)):
                    raise EfsError(32, path)
                rename2(plain, path, EXCHANGE)
                if not lease.kept():                                     # somebody is just opening the old one: he shall have it, at its place
                    rename2(plain, path, EXCHANGE)
                    raise EfsError(32, path)
                os.utime(folder, ns=(dates.st_atime_ns, dates.st_mtime_ns))
                sync_dir(folder)
            finally:
                if os.path.lexists(made):
                    os.unlink(made)                                      # the old file, or a copy that was not needed
    finally:
        os.close(fd)
        if jot:
            os.unlink(jot)


# ---- a folder
def _mirror(top, tree, pol, to):
    """`tree` becomes the same folders with (or without) the key, the files as second names of the same files"""
    def folder(src, dst):
        st = os.lstat(src)
        for e in sorted(os.scandir(src), key=lambda e: e.name):
            d = os.path.join(dst, e.name)
            if e.is_dir(follow_symlinks=False):
                os.mkdir(d, 0o700)
                folder(e.path, d)
            elif e.is_symlink():
                s = os.lstat(e.path)
                os.symlink(os.readlink(e.path), d)
                os.utime(d, ns=(s.st_atime_ns, s.st_mtime_ns), follow_symlinks=False)
            else:
                try:
                    os.link(e.path, d, follow_symlinks=False)
                except OSError as err:
                    if err.errno not in (errno.EXDEV, errno.EPERM) or not to or not stat.S_ISREG(os.lstat(e.path).st_mode):
                        raise
                    convert(e.path, to, inside=True)                     # it came into the folder a moment ago
                    os.link(e.path, d, follow_symlinks=False)
        mode = stat.S_IMODE(st.st_mode)
        _attributes(src, dst, st, 0o700)
        if pol is not None:
            oldname.setxattr(dst, MODE, b'%o' % mode)
            new = mode & 0o700
        else:
            try:
                new = _kept_mode(src)
                oldname.removexattr(dst, MODE)
            except (OSError, ValueError):
                new = mode
        if not oldname.hasxattr(dst, BORN):
            os.setxattr(dst, BORN, b'%d' % _birth(src))
        os.chmod(dst, new)
        os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns))
        sync_dir(dst)
    folder(top, tree)


def _inodes(top):
    out = set()
    for d, _dirs, files in os.walk(top):
        for n in files:
            try:
                out.add(os.lstat(os.path.join(d, n)).st_ino)
            except OSError:
                pass
    return out


def _late(old, new, to, have=None):
    """what is in the old tree and not in the new one was put there meanwhile (or while the power went): it moves over.  Everything else in
    the old tree is a second name.  True: the old tree is gone"""
    gone = True
    if not os.access(old, os.W_OK):                                      # a folder with "Read-only" rights; it is only our old copy
        os.chmod(old, 0o700)
    have = _inodes(new) if have is None else have
    for e in list(os.scandir(old)):
        there = os.path.join(new, e.name)
        if e.is_dir(follow_symlinks=False):
            if not os.path.isdir(there) or os.path.islink(there):
                if os.path.lexists(there):
                    there = _free(there)
                try:
                    os.rename(e.path, there)
                    continue
                except OSError:                                          # a plain folder does not go into an encrypted one: only its contents
                    os.mkdir(there, 0o700)
            gone = _late(e.path, there, to, have) and gone
            continue
        a = os.lstat(e.path)
        b = os.lstat(there) if os.path.lexists(there) else None
        if b is not None and os.path.samestat(a, b):
            os.unlink(e.path)
            continue
        if e.is_symlink():
            if b is not None and stat.S_ISLNK(b.st_mode) and os.readlink(there) == os.readlink(e.path):
                os.unlink(e.path)
                continue
            target = there if b is None else _free(there)
            os.symlink(os.readlink(e.path), target)
            os.unlink(e.path)
            continue
        if a.st_nlink > 1 and a.st_ino in have:                          # it is in the new tree under another name (renamed meanwhile)
            os.unlink(e.path)
            continue
        try:
            if b is not None:
                there = _free(there)
            if to and stat.S_ISREG(a.st_mode) and not encrypted(e.path):
                convert(e.path, to, inside=True)                         # the old tree is a plain folder: possible where it is
            os.rename(e.path, there)
        except OSError:
            gone = False                                                 # in use: it stays, tidy() comes again
    if gone:
        try:
            os.rmdir(old)
        except OSError:
            return False
    return gone


def _free(path):
    a, b = os.path.splitext(path)
    n = 2
    while os.path.lexists('%s (%d)%s' % (a, n, b)):
        n += 1
    return '%s (%d)%s' % (a, n, b)


def swap(top, to):
    """the folder and all folders in it get the key (or lose it); every file in them has it already"""
    if os.path.ismount(top) or not os.access(os.path.dirname(top), os.W_OK):
        raise EfsError(5, top)
    if policy(os.path.dirname(top)) is not None:
        raise EfsError(6001, top, 'The folder that contains it is encrypted.')
    tok = _token()
    tree = os.path.join(work(), 'plain', tok)
    jot = note(tok, {'is': 'folder', 'path': top, 'to': to})
    os.mkdir(tree, 0o700)
    pol = policy(anchor(to)) if to else None
    try:
        if pol is not None:
            set_policy(tree, pol)
        _mirror(top, tree, pol, to)
        rename2(tree, top, EXCHANGE)
        sync_dir(os.path.dirname(top))
        sync_dir(os.path.join(work(), 'plain'))
    finally:
        done = _late(tree, top, to)
        if done:
            os.unlink(jot)


def agents():
    """the recovery agents were changed while this user's key was closed: his recovery key is encrypted for the new ones (the start of the
    computer takes it over from the work folder)"""
    import subprocess
    import tempfile
    pems = config().get('agents') or []
    for ident in account().get('policies', []):
        new = os.path.join(work(), 'recovery-%s.p7m' % ident)
        have = [os.stat(f).st_mtime for f in (new, os.path.join(BASE, 'recovery', ident + '.p7m')) if os.path.exists(f)]
        if not pems or have and max(have) >= os.stat(os.path.join(BASE, 'config.json')).st_mtime or not key_open(ident):
            continue
        with open(os.path.join(anchor(ident), 'recovery.key'), 'rb') as f:
            raw = f.read()
        with tempfile.TemporaryDirectory() as d:                         # certificates only
            files = []
            for i, pem in enumerate(pems):
                files.append(os.path.join(d, '%d.pem' % i))
                with open(files[-1], 'w', encoding='ascii') as f:
                    f.write(pem)
            r = subprocess.run(['openssl', 'cms', '-encrypt', '-binary', '-aes-256-cbc', '-outform', 'DER', *files], input=raw, capture_output=True)
        if r.returncode == 0 and len(r.stdout) > 200:
            with open(new + '.new', 'wb') as f:
                f.write(r.stdout)
                f.flush()
                os.fsync(f.fileno())
            os.replace(new + '.new', new)


def tidy():
    """at logon: what a power cut left in the work folder.  Every file there is a copy, or an old one whose new copy is complete at its place;
    a file that is nowhere else goes back to where it belongs"""
    w = os.path.join(work(), 'plain')
    try:
        names = os.listdir(w)
    except OSError:
        return
    for n in sorted(names):
        if not n.endswith('.json'):
            if n + '.json' not in names:                                 # a copy that never was used
                p = os.path.join(w, n)
                if os.path.isdir(p) and not os.path.islink(p):
                    try:
                        os.rmdir(p)
                    except OSError:
                        pass
                else:
                    os.unlink(p)
            continue
        p = os.path.join(w, n[:-5])
        try:
            with open(os.path.join(w, n), encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}                                                       # cut while it was written: nothing had been exchanged yet
        try:
            if os.path.lexists(p):
                top = d.get('path')
                if d.get('is') == 'folder':
                    if not os.path.isdir(top):
                        if os.path.lexists(top) or not os.path.isdir(os.path.dirname(top)):
                            continue
                        os.mkdir(top, 0o700)
                    if not _late(p, top, d.get('to')):
                        continue
                elif d and not os.path.lexists(top) and os.path.isdir(os.path.dirname(top)):
                    os.rename(p, top)
                else:
                    os.unlink(p)
            os.unlink(os.path.join(w, n))
        except OSError:
            continue
    for ident in account().get('policies', []):                          # unfinished copies, themselves encrypted
        fd = -1
        try:
            fd = os.open(anchor(ident), os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)               # a copy that is being made (put) holds it
            for n in os.listdir(anchor(ident)):
                if re.fullmatch(r'[0-9a-f]+-[0-9a-f]{8}', n) and key_open(ident):
                    os.unlink(os.path.join(anchor(ident), n))
        except OSError:
            pass
        finally:
            if fd >= 0:
                os.close(fd)


# ---- a job: items with everything inside
class Cancelled(Exception):
    pass


def standing_in(top):
    """A folder is made new to change its key. A program that has it (or a folder in it) as its current directory would go on in the old, empty one:
    a Command Prompt after cd, for example. On Windows such a folder is in use, too"""
    top = os.path.realpath(top)
    for p in os.listdir('/proc'):
        if p.isdigit():
            try:
                d = os.readlink('/proc/%s/cwd' % p)
            except OSError:
                continue
            if d == top or d.startswith(top + '/'):
                raise EfsError(32, top)


class Job:
    """ask(path, EfsError) -> 'ignore' | 'retry' | 'cancel';  tell(path) before each item;  tick(bytes)"""

    def __init__(self, on, ask, tell=lambda p: None, tick=lambda n: None, force=False):
        self.on, self.ask, self.tell, self.tick, self.force = on, ask, tell, tick, force
        self.to = current() if on else None
        self.done = self.failed = 0

    def attempt(self, path, fn, count=1):
        while True:
            try:
                fn()
                self.done += count
                return True
            except OSError as e:
                a = self.ask(path, windows(e, path, self.on))
            if a == 'cancel':
                raise Cancelled
            if a == 'ignore':
                self.failed += 1
                return False

    def right(self, path):
        """has it the wanted state already?"""
        if not self.on:
            return not encrypted(path)
        if not encrypted(path):
            return False
        p = policy(path)
        return p is not None and p[8:].hex() == self.to

    def file(self, path, inside=False):
        if self.right(path) and not (self.force and self.on):
            return True
        self.tell(path)
        return self.attempt(path, lambda: (refuse(path), convert(path, self.to, self.tick, inside)))

    def loose(self, top):
        """an encrypted folder whose contents get another key (or none) first becomes a plain folder with the same encrypted files"""
        swap(top, None)

    def folder(self, top, deep=True):
        self.tell(top)
        if (self.on or encrypted(top)) and not self.attempt(top, lambda: refuse(top), 0):
            return False                                                 # a plain folder stays as it is: only what lies in it is decrypted
        if not deep:
            return self.attempt(top, lambda: self.only(top))
        if self.right(top) and self.on and not self.force:               # everything in it has this key, or it would not be there
            return True
        if (self.on or encrypted(top)) and not self.attempt(top, lambda: standing_in(top), 0):
            return False
        if encrypted(top) and not self.right(top) or self.on and self.force and encrypted(top):
            if not self.attempt(top, lambda: self.loose(top), 0):
                return False
        good = self.inside(top)
        if self.on:
            if good:
                return self.attempt(top, lambda: swap(top, self.to))
            self.attempt(top, lambda: self.fail(EfsError(6000, top, 'It contains files that are not encrypted.')))
            return False
        return good

    @staticmethod
    def fail(e):
        raise e

    def inside(self, top):
        """the files of a plain folder, and its folders -> True if all of them may lie in an encrypted folder now"""
        mode = stat.S_IMODE(os.lstat(top).st_mode)
        if not mode & stat.S_IWUSR and os.lstat(top).st_uid == os.getuid():
            try:                                                         # its files change places in it: writable for that long
                os.chmod(top, mode | stat.S_IWUSR)
                return self.inside(top)
            finally:
                os.chmod(top, mode)
        good = True
        try:
            entries = sorted(os.scandir(top), key=lambda e: (e.is_dir(follow_symlinks=False), e.name))
        except OSError as e:
            if self.ask(top, windows(e, top, self.on)) == 'cancel':
                raise Cancelled from None
            return False
        for e in entries:
            if e.is_symlink():
                continue
            if e.is_dir(follow_symlinks=False):
                if os.path.ismount(e.path):
                    good = False
                elif encrypted(e.path) and not self.right(e.path):
                    good = self.attempt(e.path, lambda p=e.path: self.loose(p), 0) and self.inside(e.path) and good
                elif self.on and self.right(e.path):
                    # a folder that is encrypted already: its files are as they shall be; it is rebuilt with the rest
                    continue
                else:
                    good = self.inside(e.path) and good
            elif e.is_file(follow_symlinks=False):
                good = self.file(e.path, True) and good
        return good

    def only(self, top):
        """this folder only"""
        if self.right(top):
            return
        if self.on:
            with os.scandir(top) as it:
                if next(it, None) is not None:
                    raise EfsError(6000, top, 'It is not empty.')
            if encrypted(top):
                swap(top, None)
            mode = stat.S_IMODE(os.lstat(top).st_mode)
            set_policy(top, policy(anchor(self.to)))
            oldname.setxattr(top, MODE, b'%o' % mode)
            os.chmod(top, mode & 0o700)
        else:
            self.top_only(top)

    @staticmethod
    def top_only(top):
        """the folder itself becomes a plain one, what lies in it stays encrypted: its folders are moved, its files too (an encrypted item may
        lie in a plain folder)"""
        swap_one(top)


def swap_one(top):
    """like swap(top, None), but the folders inside keep their key: only the uppermost level is made new"""
    if policy(os.path.dirname(top)) is not None:
        raise EfsError(6001, top, 'The folder that contains it is encrypted.')
    # a new plain folder takes the place of the old one, then every entry moves over; both are complete names of the same files at any moment
    tok = _token()
    tree = os.path.join(work(), 'plain', tok)
    jot = note(tok, {'is': 'folder', 'path': top, 'to': None})
    os.mkdir(tree, 0o700)
    st = os.lstat(top)
    subs = []
    for e in os.scandir(top):
        d = os.path.join(tree, e.name)
        if e.is_dir(follow_symlinks=False):
            subs.append(e.name)
        elif e.is_symlink():
            os.symlink(os.readlink(e.path), d)
        else:
            os.link(e.path, d, follow_symlinks=False)
    _attributes(top, tree, st, 0o700)
    try:
        mode = _kept_mode(top)
        oldname.removexattr(tree, MODE)
    except (OSError, ValueError):
        mode = stat.S_IMODE(st.st_mode)
    os.chmod(tree, mode)
    os.utime(tree, ns=(st.st_atime_ns, st.st_mtime_ns))
    sync_dir(tree)
    rename2(tree, top, EXCHANGE)
    for n in subs:                                                       # after a power cut here tidy() moves the rest
        os.rename(os.path.join(tree, n), os.path.join(top, n))
    sync_dir(top)
    sync_dir(os.path.dirname(top))
    if _late(tree, top, None):
        os.unlink(jot)


class Alone:
    """one job at a time for a user; the next one waits, and tick() can end the waiting"""

    def __init__(self, tick=lambda n: None):
        self.tick = tick

    def __enter__(self):
        self.fd = os.open(os.path.join(work(), 'plain'), os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            while True:
                try:
                    fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return self
                except BlockingIOError:
                    self.tick(0)
                    time.sleep(.1)
        except BaseException:
            os.close(self.fd)
            raise

    def __exit__(self, *_a):
        os.close(self.fd)


def run(paths, on, deep, ask, tell=lambda p: None, tick=lambda n: None, force=False):
    """the whole of a window's Apply -> Job (done, failed); raises Cancelled, or EfsError if the user has no key"""
    if not account().get('policies'):
        raise EfsError(6006 if config().get('agents') else 6003)
    j = Job(on, ask, tell, tick, force)
    with Alone(tick):
        tidy()
        for p in paths:
            p = os.path.abspath(p)
            if os.path.isdir(p) and not os.path.islink(p):
                j.folder(p, deep)
            else:
                j.file(p)
    return j


# ---- copies
def put(src, dst, cancel=lambda: False, tick=lambda n: None):
    """an encrypted copy of a file at a new name in a plain folder (Explorer and COPY: the copy of an encrypted file is encrypted, too);
    no readable copy is ever on the disk"""
    to = current()
    tok = _token()
    made = os.path.join(anchor(to), tok)
    st = os.stat(src)
    room(st.st_blocks * 512, os.path.dirname(dst))

    def step(n):
        if cancel():
            raise Cancelled
        tick(n)
    busy = os.open(anchor(to), os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        fcntl.flock(busy, fcntl.LOCK_SH)
        fd = os.open(src, os.O_RDONLY | os.O_CLOEXEC)
        try:
            _copy(fd, made, st.st_size, step)
        finally:
            os.close(fd)
        try:
            _attributes(src, made, st, stat.S_IMODE(st.st_mode) & 0o700 | 0o600)
            rename2(made, dst, NOREPLACE)
        finally:
            if os.path.lexists(made):
                os.unlink(made)
    finally:
        os.close(busy)


def keeps(src, folder):
    """would a copy of src in this folder have to be encrypted by put()?"""
    try:
        return encrypted(src) and not encrypted(folder) and disk_ok(folder) and bool(account().get('policies'))
    except OSError:
        return False


# ---- as a program of its own
def _job():
    """{"paths", "on", "deep"} -> lines {"total": files and folders}, {"at": path}, {"ask": path, "why": text}; the answer is one word on a line; at the end {"done", "failed"}"""
    say = lambda **k: print(json.dumps(k), flush=True)  # noqa: E731
    r = json.loads(sys.stdin.readline())
    stop, asking = [], []

    def end(*_a):                                                        # Cancel: between two pieces of a file, never in the middle of a change
        stop.append(1)
        if asking:                                                       # nothing is being changed while it waits for an answer
            raise Cancelled
    signal.signal(signal.SIGTERM, end)

    def go_on(n=0):
        if stop:
            raise Cancelled

    def at(p):
        go_on()
        say(at=p)

    def ask(p, e):
        go_on()
        say(ask=p, why=e.strerror, code=e.code)
        try:
            asking.append(1)
            go_on()
            a = sys.stdin.readline().strip()
        finally:
            asking.clear()
        return a if a in ('ignore', 'retry') else 'cancel'

    def count(p):
        n = 1
        for _d, _s, f in os.walk(p) if r['deep'] else ():
            go_on()
            n += len(f)
        return n
    try:
        say(total=sum(map(count, r['paths'])))
        j = run(r['paths'], bool(r['on']), bool(r['deep']), ask, at, go_on)
        say(done=j.done, failed=j.failed)
    except Cancelled:
        say(cancelled=True)
    except OSError as e:
        e = windows(e, encrypting=bool(r['on']))
        say(error=e.strerror, code=e.code)


if __name__ == '__main__':
    signal.signal(signal.SIGURG, signal.SIG_IGN)
    if sys.argv[1:] == ['job']:
        _job()
    elif sys.argv[1:] == ['logon']:
        ids = account().get('policies', [])
        if not ids:
            sys.exit(0)
        if not all(key_open(i) for i in ids):
            sys.exit(3)
        with Alone():
            tidy()
        agents()
