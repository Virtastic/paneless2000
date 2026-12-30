"""Incoming Connections: what the root helper, the service and the password check share. Nothing here is started by itself.

/etc/paneless/incoming.json            what the owner chose; everybody may read it, there is no secret in it
/etc/paneless/ras/passwords.json       root only: the MD4 hash (the form Windows itself keeps) of the password of each allowed user, because
                                     MS-CHAP v2 can only be checked with it.  Every entry also remembers which line of /etc/shadow it was made
                                     for: after a password change that did not come past `paneless-rasd password` it is worth nothing.
/etc/paneless/ras/tries.json           root only: the wrong passwords callers have typed.  A caller can lock himself out here, and only here: nobody
                                     who sits at this computer is kept out by it
/etc/swanctl/paneless/                 root only: the preshared key or the certificate and its private key, for strongSwan
/run/paneless-ras/                     what the service writes: its xl2tpd and pppd settings, state.json and callers/*.json (who is connected)
"""
import contextlib
import fcntl
import glob
import hashlib
import hmac
import ipaddress
import json
import os
import pwd
import re
import struct
import sys
import time

import paneless_oldname as oldname      # a stamp of release 23 counts until the password is typed the next time

CONF = '/etc/paneless/incoming.json'
SECRET = '/etc/paneless/ras'
HASHES = SECRET + '/passwords.json'
TRIES = SECRET + '/tries.json'
PUBLIC = '/usr/share/ca-certificates/mozilla'
ACCOUNTS = '/usr/local/lib/paneless/security'                          # acctpolicy.py: Local Security Policy, Account Policies
LEAST = 20                                                           # characters of the preshared key callers need
SWAN = '/etc/swanctl/paneless'
RUN = '/run/paneless-ras'
CALLERS = RUN + '/callers'
IFACE = 'ras0'
REQID = 2000170                                                      # marks the IPSec connections of our callers for the firewall's rules
ENV = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C.UTF-8'}
USER = re.compile(r'[a-z_][a-z0-9_-]{0,31}')


def write(path, text, mode=0o644):
    tmp = path + '.new'
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, 'w') as f:
        os.fchmod(f.fileno(), mode)
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def config():
    d = read_json(CONF, None)
    return d if isinstance(d, dict) and isinstance(d.get('users'), list) else None


# ---------------------------------------------------------------- the hashes (OpenSSL no longer offers MD4 and DES by themselves)
def md4(data):
    def rol(v, n):
        v &= 0xffffffff
        return (v << n | v >> 32 - n) & 0xffffffff
    a, b, c, d = 0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476
    msg = data + b'\x80' + b'\0' * ((55 - len(data)) % 64) + struct.pack('<Q', 8 * len(data))
    for at in range(0, len(msg), 64):
        x = struct.unpack('<16I', msg[at:at + 64])
        s = [a, b, c, d]
        for rnd, add, order, shifts in ((0, 0, range(16), (3, 7, 11, 19)),
                                        (1, 0x5a827999, [i * 4 % 16 + i // 4 for i in range(16)], (3, 5, 9, 13)),
                                        (2, 0x6ed9eba1, (0, 8, 4, 12, 2, 10, 6, 14, 1, 9, 5, 13, 3, 11, 7, 15), (3, 9, 11, 15))):
            for i, k in enumerate(order):
                p, q, r, t = (s[(j - i) % 4] for j in range(4))
                f = (q & r | ~q & t) if rnd == 0 else (q & r | q & t | r & t) if rnd == 1 else q ^ r ^ t
                s[-i % 4] = rol(p + (f & 0xffffffff) + x[k] + add, shifts[i % 4])
        a, b, c, d = ((u + v) & 0xffffffff for u, v in zip((a, b, c, d), s))
    return struct.pack('<4I', a, b, c, d)


def nt_hash(password):
    return md4(password.encode('utf-16-le'))


def des(key7, block):
    """one DES block: three-key DES with the same key three times is plain DES"""
    try:
        from cryptography.hazmat.decrepit.ciphers.algorithms import TripleDES
    except ImportError:
        from cryptography.hazmat.primitives.ciphers.algorithms import TripleDES
    from cryptography.hazmat.primitives.ciphers import Cipher, modes
    bits = int.from_bytes(key7, 'big')
    key = bytes((bits >> 49 - 7 * i & 0x7f) << 1 for i in range(8))
    enc = Cipher(TripleDES(key * 3), modes.ECB()).encryptor()
    return enc.update(block) + enc.finalize()


def challenge_response(challenge, nt):
    """RFC 2759, 8.5: the 24 bytes a caller must send for this 8-byte challenge"""
    z = nt + b'\0' * 5
    return b''.join(des(z[i:i + 7], challenge) for i in (0, 7, 14))


# ---------------------------------------------------------------- accounts
def shadow(user):
    """the password field of /etc/shadow, None for an account that is switched off or has no password"""
    try:
        with open('/etc/shadow') as f:
            for line in f:
                v = line.rstrip('\n').split(':')
                if v[0] == user:
                    if len(v) > 7 and v[7].isdigit() and int(v[7]) <= time.time() // 86400:
                        return None                                 # the account has expired
                    return v[1] if v[1] and v[1][0] not in '!*' else None
    except OSError:
        pass
    return None


def person(user):
    """a user of this computer, never a system account"""
    if not isinstance(user, str) or not USER.fullmatch(user):
        return False
    try:
        return 1000 <= pwd.getpwnam(user).pw_uid < 60000
    except KeyError:
        return False


def stamp(field, old=False):
    return hashlib.sha256(oldname.both(b'paneless-ras ')[old] + field.encode()).hexdigest()


def remember(user, password):
    """keeps the MD4 hash of a password that has been found right"""
    field = shadow(user)
    if field is None:
        return False
    d = read_json(HASHES, {})
    d[user] = {'nt': nt_hash(password).hex(), 'of': stamp(field)}
    write(HASHES, json.dumps(d), 0o600)
    return True


def known(user):
    """the hash of the user's present password, or None"""
    e, field = read_json(HASHES, {}).get(user), shadow(user)
    if not isinstance(e, dict) or field is None or not any(hmac.compare_digest(str(e.get('of')), stamp(field, old)) for old in (False, True)):
        return None
    try:
        return bytes.fromhex(e['nt'])
    except (KeyError, ValueError):
        return None


def standing(user):
    """may this account be used at all now? '' or why not.  What a logon at the computer would be told, before any password is looked at"""
    try:
        with open('/etc/shadow') as f:
            v = next((v for v in (line.rstrip('\n').split(':') for line in f) if v[0] == user), None)
    except OSError:
        v = None
    if v is None or len(v) < 8 or shadow(user) is None:
        return 'account disabled or expired'
    today, (last, most, idle) = time.time() // 86400, (int(v[i]) if v[i].isdigit() else None for i in (2, 4, 6))
    if last == 0:
        return 'the password must be changed at the next logon'
    if last is not None and most is not None and most < 99999 and today > last + most:
        return 'the password has expired and the account is inactive' if idle is not None and today > last + most + idle else 'the password has expired'
    if os.path.exists(ACCOUNTS + '/acctpolicy.py'):
        sys.path.append(ACCOUNTS)
        try:
            import acctpolicy
            if acctpolicy.locked_out(user) is not False:            # None: it cannot be told
                return 'account locked out'
        except Exception as e:                                      # noqa: BLE001: whatever is wrong with it, nobody comes in
            return 'the account policies cannot be read: %s' % type(e).__name__
        finally:
            sys.path.remove(ACCOUNTS)
    return ''


# ---------------------------------------------------------------- wrong passwords of callers
FREE, PAUSE, LONGEST, FORGET = 3, 15, 1800, 86400                      # three tries, then 15, 30, 60... seconds, at most half an hour


@contextlib.contextmanager
def tries():
    """the counters, for one caller at a time: {user: [wrong passwords in a row, when the last one was, refused until]}"""
    fd = os.open(TRIES + '.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        d = read_json(TRIES, {})
        yield d if isinstance(d, dict) else {}
    finally:
        os.close(fd)


def attempt(user, check):
    """check() -> True or False, if this user may try now -> (is it right, seconds he has to wait or 0).  The try is written down as a wrong one
    before anything is compared: hanging up in the middle or a second call at the same moment gives nobody a free one"""
    with tries() as d:
        now, e = time.time(), d.get(user)
        try:
            n, last, until = int(e[0]), float(e[1]), float(e[2])
        except (TypeError, ValueError, LookupError):
            n, last, until = 0, now, 0.0
        until = min(until, now + LONGEST)                            # the clock was put back
        if until > now:
            return False, int(until - now) + 1
        if now - last > FORGET:
            n = 0
        n += 1
        d[user] = [n, now, now + min(LONGEST, PAUSE * 2 ** min(n - FREE - 1, 20)) if n > FREE else 0]
        write(TRIES, json.dumps(d), 0o600)
        if not check():
            return False, 0
        del d[user]
        write(TRIES, json.dumps(d), 0o600)
        return True, 0


def forgive(user):
    """the owner has typed the user's right password in the window: he may try again at once"""
    if os.path.isdir(SECRET):
        with tries() as d:
            if d.pop(user, None) is not None:
                write(TRIES, json.dumps(d), 0o600)


# ---------------------------------------------------------------- PAM
def pam_check(user, password, service='paneless-ras'):
    """asks PAM; '' = right, else what PAM says.  password None: only the rules for the account (is it expired, must the password be changed).
    /etc/pam.d/paneless-ras compares the password without the counter of Account Lockout Policy: a caller must not be able to lock out the
    people who sit at the computer"""
    import ctypes as C
    import ctypes.util

    class Message(C.Structure):
        _fields_ = [('style', C.c_int), ('msg', C.c_char_p)]

    class Response(C.Structure):
        _fields_ = [('resp', C.c_void_p), ('retcode', C.c_int)]
    talk = C.CFUNCTYPE(C.c_int, C.c_int, C.POINTER(C.POINTER(Message)), C.POINTER(C.POINTER(Response)), C.c_void_p)

    class Conv(C.Structure):
        _fields_ = [('conv', talk), ('data', C.c_void_p)]
    pam, libc = C.CDLL(ctypes.util.find_library('pam') or 'libpam.so.0'), C.CDLL(None)
    libc.calloc.restype, libc.calloc.argtypes = C.c_void_p, [C.c_size_t, C.c_size_t]
    libc.strdup.restype, libc.strdup.argtypes = C.c_void_p, [C.c_char_p]
    pam.pam_strerror.restype, pam.pam_strerror.argtypes = C.c_char_p, [C.c_void_p, C.c_int]
    pam.pam_authenticate.argtypes = pam.pam_acct_mgmt.argtypes = pam.pam_end.argtypes = [C.c_void_p, C.c_int]

    def answer(n, msg, resp, _data):
        mem = libc.calloc(n, C.sizeof(Response))
        if not mem:
            return 5
        resp[0] = C.cast(mem, C.POINTER(Response))
        for i in range(n):
            if msg[i].contents.style in (1, 2):
                resp[0][i].resp = libc.strdup((password or '').encode())
        return 0
    keep, h = talk(answer), C.c_void_p()
    conv = Conv(keep, None)
    if pam.pam_start(service.encode(), user.encode(), C.byref(conv), C.byref(h)):
        return 'PAM cannot be asked'
    rc = (pam.pam_authenticate(h, 0) if password is not None else 0) or pam.pam_acct_mgmt(h, 0)
    text = (pam.pam_strerror(h, rc) or b'').decode(errors='replace') if rc else ''
    pam.pam_end(h, rc)
    return text


# ---------------------------------------------------------------- certificates
def bad_authority(ca):
    """Why this certificate (cryptography's object) cannot decide who may call, or ''.  Everybody can get a certificate of a public authority"""
    import warnings
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization as s
    warnings.simplefilter('ignore')                                  # old authorities have odd serial numbers
    der = lambda c: c.public_key().public_bytes(s.Encoding.DER, s.PublicFormat.SubjectPublicKeyInfo)
    known = 0
    for p in glob.glob(PUBLIC + '/*.crt'):
        try:
            with open(p, 'rb') as f:
                c = x509.load_pem_x509_certificate(f.read())
            known += 1
            if der(c) == der(ca) or c.subject == ca.subject:
                return 'public'
        except (OSError, ValueError):
            pass
    try:
        ca.verify_directly_issued_by(ca)
        if not ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca:
            raise ValueError
    except Exception:                                                # noqa: BLE001: InvalidSignature, unknown key types, no such extension
        return 'root'                                                # a branch: whose it is cannot be told, it may be a public authority's
    return '' if known else 'unknown'


AUTHORITY = {
    'public': 'This certificate was issued by a public certification authority. Everyone can get a certificate from it,\n'
              'so it cannot decide who may connect to this computer.\n\n'
              'Select a certificate of a certification authority of your own, or use a preshared key.',
    'root': 'This certificate was not issued by a root certification authority, so Windows cannot tell\n'
            'whether everyone can get one like it.\n\n'
            'Select a certificate of a root certification authority of your own, or use a preshared key.',
    'unknown': 'The list of the public certification authorities cannot be read, so the certificate cannot be checked.\n\nUse a preshared key.'}


# ---------------------------------------------------------------- addresses
def own_networks():
    """[(interface, IPv4 network)] of this computer, without the callers' line"""
    import subprocess
    try:
        out = json.loads(subprocess.run(['ip', '-j', '-4', 'addr'], capture_output=True, text=True, env=ENV, timeout=10).stdout or '[]')
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    return [(i.get('ifname', ''), ipaddress.ip_interface('%s/%s' % (a['local'], a['prefixlen'])).network)
            for i in out if i.get('ifname') not in ('lo', IFACE) for a in i.get('addr_info', []) if a.get('family') == 'inet']


def pool(cfg):
    """(this computer's address on the line, the caller's) and the network interface whose own network they are part of, or ''"""
    tcp, nets = cfg.get('tcpip', {}), own_networks()
    if not tcp.get('auto', True):
        a, b = ipaddress.ip_address(tcp['from']), ipaddress.ip_address(tcp['to'])
        if b > a:
            return str(a), str(b), next((i for i, n in nets if a in n and b in n), '')
    for n in list(range(120, 255)) + list(range(1, 120)):       # nobody here uses it
        net = ipaddress.ip_network('192.168.%d.0/24' % n)
        if not any(net.overlaps(o) for _i, o in nets):
            break
    return str(net[1]), str(net[2]), ''


def callers():
    """[{user, since, from, address, iface, pid}] of the callers who are connected now"""
    out = []
    try:
        names = sorted(n for n in os.listdir(CALLERS) if n.endswith('.json'))
    except OSError:
        return out
    for n in names:
        d = read_json(os.path.join(CALLERS, n), None)
        if isinstance(d, dict) and is_pppd(d.get('pid')) and os.path.isdir('/sys/class/net/' + os.path.basename(str(d.get('iface')))):
            out.append(d)
    return out


def is_pppd(pid):
    try:
        with open('/proc/%d/comm' % int(pid)) as f:
            return f.read().strip() == 'pppd'
    except (OSError, TypeError, ValueError):
        return False
