"""Disk quotas as the file system keeps them (Linux quota on ext4), for Explorer, the Command Prompt, the Quota page and the helper.

mine(path) needs no rights: what the user who runs this has used and may use.  Everybody's figures come from the service (ask())."""
import ctypes
import json
import os
import socket
import struct

DIR, SOCKET = '/var/lib/paneless/quota', '/run/paneless-quota/sock'
GET, SET, NEXT, GETFMT, GETINFO, SETINFO = 0x800007, 0x800008, 0x800009, 0x800004, 0x800005, 0x800006
_FMT = '<8QI4x'                                             # struct if_dqblk: limits in KB, use in bytes
_libc = ctypes.CDLL(None, use_errno=True)


def call(fd, cmd, uid, buf):
    if _libc.syscall(443, fd, ctypes.c_uint(ctypes.c_int32((cmd << 8) & 0xffffffff).value & 0xffffffff), ctypes.c_uint(uid), buf) != 0:      # quotactl_fd
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))


def get(fd, uid):
    """(bytes used, warning level or 0, limit or 0)"""
    b = ctypes.create_string_buffer(72)
    call(fd, GET, uid, b)
    v = struct.unpack(_FMT, b.raw)
    return v[2], v[1] * 1024, v[0] * 1024


def put(fd, uid, soft, hard):
    kb = lambda n: (n + 1023) // 1024  # noqa: E731
    call(fd, SET, uid, ctypes.create_string_buffer(struct.pack(_FMT, kb(hard), kb(soft), 0, 0, 0, 0, 0, 0, 5), 72))


def active(fd):
    try:
        call(fd, GETFMT, 0, ctypes.create_string_buffer(8))
        return True
    except OSError:
        return False


def everybody(fd):
    """{uid: (used, soft, hard)}"""
    out, uid = {}, 0
    while True:
        b = ctypes.create_string_buffer(80)
        try:
            call(fd, NEXT, uid, b)
        except OSError:
            return out
        v, n = struct.unpack(_FMT, b.raw[:72]), struct.unpack('<I', b.raw[68:72])[0]
        out[n] = (v[2], v[1] * 1024, v[0] * 1024)
        if n >= 0xfffffffe:
            return out
        uid = n + 1


def mine(path):
    """(limit, used) when the disk refuses this user more than a limit, else None; root and administrators have none"""
    try:
        with open('/run/paneless-quota/limit-%d' % os.getuid()) as f:
            limits = json.load(f)
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    except (OSError, ValueError):
        return None
    try:
        lim = limits.get(str(os.fstat(fd).st_dev))
        return (lim, get(fd, os.getuid())[0]) if lim else None
    except OSError:
        return None
    finally:
        os.close(fd)


def space(path, total, free):
    """what Windows shows as capacity and free space to a user with a quota limit"""
    q = mine(path)
    return (min(total, q[0]), max(0, min(free, q[0] - q[1]))) if q else (total, free)


def ask(what, **kw):
    """the service answers administrators about everybody"""
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(20)
    try:
        s.connect(SOCKET)
        s.sendall(json.dumps(dict(kw, get=what)).encode() + b'\n')
        d = b''
        while True:
            b = s.recv(65536)
            if not b:
                break
            d += b
    finally:
        s.close()
    return json.loads(d)


def administrator(uid):
    import grp
    import pwd
    if uid < 1000 or uid >= 60000:
        return True
    try:
        g = grp.getgrnam('sudo')
        p = pwd.getpwuid(uid)
        return p.pw_name in g.gr_mem or p.pw_gid == g.gr_gid
    except KeyError:
        return False
