"""Encrypted files in a backup.  Windows 2000 backs them up without decrypting them; so nobody can read them in the .tar.zst either.

A member whose file was encrypted has the header PANELESS.efs = {"key": name of the key, "salt", "size", "for": recovery key for the agents (CMS)}.
Its contents are pieces of 1 MB, each AES-256-GCM with a key made (HKDF) from the user's recovery key and the salt; the number of the piece and
whether it is the last one are sealed in.  Whoever can open the user's key reads them, and so does a recovery agent: the owner of the certificate
imports it into his Personal store on any computer.  A folder that was encrypted has PANELESS.efsdir = 1."""
import base64
import json
import os
import struct
import sys

import paneless_oldname as oldname             # backups of release 23 have the old name in the header and in the key

if '/usr/lib/paneless' not in sys.path:
    sys.path.append('/usr/lib/paneless')
import efs  # noqa: E402

FILE, FOLDER, PIECE, TAG = 'PANELESS.efs', 'PANELESS.efsdir', 1 << 20, 16
_keys = {}


class Closed(OSError):
    def __init__(self, text=efs.WORDS[6002]):
        super().__init__(13, text)


def _cipher(raw, salt, old=False):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return AESGCM(HKDF(hashes.SHA256(), 32, salt, oldname.both(b'paneless backup')[old]).derive(raw))


def _own(name):
    """the recovery key of this user's key, while that is open"""
    if name not in _keys:
        try:
            with open(os.path.join(efs.anchor(name), 'recovery.key'), 'rb') as f:
                _keys[name] = f.read()
        except OSError:
            return None
    return _keys[name]


def pieces(size):
    return max(1, (size + PIECE - 1) // PIECE)


class Sealed:
    """reads f and gives out the encrypted contents; as many bytes as announced, whatever happens to f meanwhile"""

    def __init__(self, f, size, cipher):
        self.f, self.size, self.cipher, self.n, self.buf = f, size, cipher, 0, b''

    def read(self, n):
        while len(self.buf) < n and self.n < pieces(self.size):
            want = min(PIECE, self.size - self.n * PIECE)
            last = self.n == pieces(self.size) - 1
            self.buf += self.cipher.encrypt(struct.pack('>IQ', 0, self.n), self.f.read(want), b'last' if last else b'')
            self.n += 1
        out, self.buf = self.buf[:n], self.buf[n:]
        return out


def seal(ti, path, source):
    """for a file that is encrypted: changes its header and gives the source of its contents; for any other the source as it is"""
    if not efs.encrypted(path):
        return source
    pol = efs.policy(path)
    name = pol[8:].hex() if pol else ''
    raw = _own(name)
    try:
        with open(os.path.join(efs.BASE, 'recovery', name + '.p7m'), 'rb') as f:
            blob = f.read()
    except OSError:
        blob = b''
    if raw is None or not blob:
        raise Closed()
    salt = os.urandom(16)
    ti.pax_headers = dict(ti.pax_headers, **{FILE: json.dumps({'key': name, 'salt': salt.hex(), 'size': ti.size, 'for': base64.b64encode(blob).decode()})})
    src = Sealed(source, ti.size, _cipher(raw, salt))
    ti.size += TAG * pieces(ti.size)
    return src


def folder(ti, path):
    if efs.encrypted(path):
        ti.pax_headers = dict(ti.pax_headers, **{FOLDER: '1'})


def _agent(name, blob):
    """the recovery key with a certificate of the Personal store"""
    if name in _keys:
        return _keys[name]
    from cryptography.hazmat.primitives import serialization
    import subprocess
    if '/usr/local/lib/paneless/admintools' not in sys.path:
        sys.path.append('/usr/local/lib/paneless/admintools')
    import owncerts
    try:
        certs = owncerts.certs()
    except owncerts.Refused:
        certs = []
    for c in certs:
        try:
            key = owncerts.private_key(c)
        except owncerts.Refused:
            continue
        fd = os.memfd_create('key')
        os.write(fd, key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
                 + c.public_bytes(serialization.Encoding.PEM))
        me = '/proc/self/fd/%d' % fd
        p = subprocess.run(['openssl', 'cms', '-decrypt', '-binary', '-inform', 'DER', '-inkey', me, '-recip', me], input=blob, capture_output=True, pass_fds=(fd,))
        os.close(fd)
        if p.returncode == 0 and len(p.stdout) == 32:
            _keys[name] = p.stdout
            return p.stdout
    return None


class Plain:
    """the readable contents of a member that was sealed"""

    def __init__(self, tf, m):
        text, old = oldname.header(m.pax_headers, FILE)
        d = json.loads(text)
        raw = _own(d['key']) or _agent(d['key'], base64.b64decode(d['for']))
        if raw is None:
            raise Closed()
        self.f, self.size, self.n, self.buf = tf.extractfile(m), int(d['size']), 0, b''
        self.cipher = _cipher(raw, bytes.fromhex(d['salt']), old)

    def read(self, n):
        from cryptography.exceptions import InvalidTag
        while len(self.buf) < n and self.n < pieces(self.size):
            want = min(PIECE, self.size - self.n * PIECE) + TAG
            last = self.n == pieces(self.size) - 1
            try:
                self.buf += self.cipher.decrypt(struct.pack('>IQ', 0, self.n), self.f.read(want), b'last' if last else b'')
            except InvalidTag:
                raise OSError(5, 'The backup file is damaged.') from None
            self.n += 1
        out, self.buf = self.buf[:n], self.buf[n:]
        return out


def is_sealed(m):
    return oldname.header(m.pax_headers, FILE)[0] is not None


def contents(tf, m):
    return Plain(tf, m) if is_sealed(m) else tf.extractfile(m)


def write(tf, m, dst):
    """a sealed member becomes an encrypted file at dst; no readable copy is ever on the disk"""
    src = Plain(tf, m)
    try:
        to = efs.current()
    except efs.EfsError as e:
        raise Closed(e.strerror) from None
    if not efs.disk_ok(os.path.dirname(dst)):
        raise Closed('The file is encrypted, and the disk does not support encryption.')
    tok = '%x-%s' % (os.getpid(), os.urandom(4).hex())
    made = os.path.join(efs.anchor(to), tok)
    try:
        with open(made, 'xb') as f:
            while True:
                b = src.read(PIECE)
                if not b:
                    break
                f.write(b)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(made, m.mode & 0o700)
        oldname.setxattr(made, efs.MODE, b'%o' % (m.mode & 0o777))
        os.utime(made, (m.mtime, m.mtime))
        os.rename(made, dst)
    finally:
        if os.path.lexists(made):
            os.unlink(made)


def make_folder(m, path):
    """a folder of the backup that was encrypted and has just been made new"""
    if oldname.header(m.pax_headers, FOLDER)[0] and not efs.encrypted(path):
        try:
            efs.set_policy(path, efs.policy(efs.anchor(efs.current())))
            os.chmod(path, m.mode & 0o700)
        except OSError:
            pass                                                         # its files are encrypted all the same
