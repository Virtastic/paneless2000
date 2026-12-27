"""The user's own certificates (Personal store): the security database ~/.pki/nssdb that Chromium-based programs and other NSS programs of
this user share.  Only certificates WITH a private key are taken in; authorities that come along in a file are never stored, and
nothing here can change whom the computer trusts.  Passwords stay in memory, never on a command line.
"""
import ctypes as C
import os

DIR = os.path.expanduser('~/.pki/nssdb')
USER_CERTS, UTF8 = 1, 12


class Refused(Exception):
    """str() is a sentence for the user"""


class Item(C.Structure):
    _fields_ = [('type', C.c_int), ('data', C.POINTER(C.c_ubyte)), ('len', C.c_uint)]

    def raw(self):
        return C.string_at(self.data, self.len) if self.len else b''


def item(b, kind=0):
    buf = (C.c_ubyte * max(1, len(b))).from_buffer_copy(b or b'\0')
    it = Item(kind, C.cast(buf, C.POINTER(C.c_ubyte)), len(b))
    it.keep = buf
    return it


class Algorithm(C.Structure):
    _fields_ = [('oid', Item), ('params', Item)]


class Cert(C.Structure):
    _fields_ = [('arena', C.c_void_p), ('subject', C.c_char_p), ('issuer', C.c_char_p), ('signed', Item), ('alg', Algorithm), ('sig', Item), ('der', Item)]


class Link(C.Structure):
    pass


Link._fields_ = [('next', C.POINTER(Link)), ('prev', C.POINTER(Link)), ('cert', C.POINTER(Cert))]


class EncryptedKey(C.Structure):
    _fields_ = [('arena', C.c_void_p), ('alg', Algorithm), ('data', Item)]


def _der(tag, body):
    n = len(body)
    head = bytes([n]) if n < 128 else bytes([0x80 | (n.bit_length() + 7) // 8]) + n.to_bytes((n.bit_length() + 7) // 8, 'big')
    return bytes([tag]) + head + body


_open = {}


def _nss(write=False):
    if 'nss' in _open:
        return _open['nss'], _open['smime'], _open['slot']
    if not os.path.exists(DIR + '/cert9.db'):
        if not write:
            return None, None, None
        os.makedirs(DIR, mode=0o700, exist_ok=True)
    nss, smime = C.CDLL('libnss3.so'), C.CDLL('libsmime3.so')
    P, I = C.c_void_p, C.c_int
    for lib, name, res, args in (
            (nss, 'NSS_InitReadWrite', I, [C.c_char_p]), (nss, 'PK11_GetInternalKeySlot', P, []), (nss, 'PK11_NeedUserInit', I, [P]),
            (nss, 'PK11_InitPin', I, [P, C.c_char_p, C.c_char_p]), (nss, 'PK11_NeedLogin', I, [P]), (nss, 'PK11_CheckUserPassword', I, [P, C.c_char_p]),
            (nss, 'PK11_ListCerts', C.POINTER(Link), [I, P]), (nss, 'CERT_DestroyCertList', None, [P]), (nss, 'PK11_FindKeyByAnyCert', P, [P, P]),
            (nss, 'PK11_DeleteTokenCertAndKey', I, [P, P]), (nss, 'SECKEY_DestroyPrivateKey', None, [P]), (nss, 'SECOID_FindOIDTag', I, [P]),
            (nss, 'CERT_DupCertificate', C.POINTER(Cert), [P]), (nss, 'CERT_DestroyCertificate', None, [P]),
            (nss, 'PK11_ExportEncryptedPrivKeyInfo', C.POINTER(EncryptedKey), [P, I, P, P, I, P]),
            (smime, 'SEC_PKCS12DecoderStart', P, [P] * 8), (smime, 'SEC_PKCS12DecoderUpdate', I, [P, C.c_char_p, C.c_ulong]),
            (smime, 'SEC_PKCS12DecoderVerify', I, [P]), (smime, 'SEC_PKCS12DecoderValidateBags', I, [P, P]),
            (smime, 'SEC_PKCS12DecoderImportBags', I, [P]), (smime, 'SEC_PKCS12DecoderFinish', None, [P]),
            (smime, 'SEC_PKCS12EnableCipher', I, [C.c_long, I]), (smime, 'SEC_PKCS12SetPreferredCipher', I, [C.c_long, I])):
        f = getattr(lib, name)
        f.restype, f.argtypes = res, args
    if nss.NSS_InitReadWrite(('sql:' + DIR).encode()):
        raise Refused('The Personal store could not be opened.')
    slot = nss.PK11_GetInternalKeySlot()
    if nss.PK11_NeedUserInit(slot):
        nss.PK11_InitPin(slot, None, b'')
    if nss.PK11_NeedLogin(slot) and nss.PK11_CheckUserPassword(slot, b''):
        raise Refused('The Personal store is protected by a password of its own and cannot be opened here.')
    os.chmod(DIR, 0o700)
    _open.update(nss=nss, smime=smime, slot=slot)
    return nss, smime, slot


def _each():
    """(certificate as the library holds it, its DER bytes)"""
    nss, _s, _slot = _nss()
    if nss is None:
        return []
    head = nss.PK11_ListCerts(USER_CERTS, None)
    out = []
    if head:
        n = head.contents.next
        while C.addressof(n.contents) != C.addressof(head.contents):
            c = n.contents.cert
            out.append((nss.CERT_DupCertificate(c), c.contents.der.raw()))
            n = n.contents.next
        nss.CERT_DestroyCertList(head)
    return out


def certs():
    from cryptography import x509
    out = []
    for c, der in _each():
        _open['nss'].CERT_DestroyCertificate(c)
        try:
            out.append(x509.load_der_x509_certificate(der))
        except ValueError:
            pass
    return out


def read_file(path, password=None):
    """(key, certificate, number of other certificates in the file); Refused with Windows' words"""
    from cryptography.hazmat.primitives.serialization import pkcs12
    try:
        with open(path, 'rb') as f:
            data = f.read(8 << 20)
    except OSError as e:
        raise Refused(e.strerror + '.') from e
    try:
        key, cert, more = pkcs12.load_key_and_certificates(data, password.encode() if password else None)
    except ValueError as e:
        if 'password' in str(e).lower() or 'mac' in str(e).lower():
            raise PermissionError('The password you entered is incorrect.') from e
        raise Refused('The file type is not recognizable. Select another file.') from e
    if key is None or cert is None:
        raise Refused('The certificate does not contain valid private key information.')
    return key, cert, len(more)


def store(key, cert):
    """Put one certificate with its key into the Personal store"""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.serialization import pkcs12
    nss, smime, slot = _nss(True)
    pw = os.urandom(16).hex()                    # only for the way from here to the library, in memory
    enc = serialization.PrivateFormat.PKCS12.encryption_builder().kdf_rounds(2048).key_cert_algorithm(
        pkcs12.PBES.PBESv1SHA1And3KeyTripleDESCBC).hmac_hash(hashes.SHA1()).build(pw.encode())
    from cryptography.x509.oid import NameOID
    cn = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    name = '%s %s' % (cn[0].value if cn else 'Certificate', cert.fingerprint(hashes.SHA1()).hex()[:8])
    data = pkcs12.serialize_key_and_certificates(name.encode(), key, cert, None, enc)
    pwi = item(pw.encode('utf-16-be') + b'\0\0')
    ctx = smime.SEC_PKCS12DecoderStart(C.byref(pwi), slot, None, None, None, None, None, None)
    clash = C.CFUNCTYPE(C.c_void_p, C.c_void_p, C.POINTER(C.c_int), C.c_void_p)(lambda old, cancel, _c: cancel.__setitem__(0, 1))
    try:
        if not ctx or smime.SEC_PKCS12DecoderUpdate(ctx, data, len(data)) or smime.SEC_PKCS12DecoderVerify(ctx) \
                or smime.SEC_PKCS12DecoderValidateBags(ctx, C.cast(clash, C.c_void_p)) or smime.SEC_PKCS12DecoderImportBags(ctx):
            raise Refused('An error occurred during the addition of a certificate to the Personal store.')
    finally:
        if ctx:
            smime.SEC_PKCS12DecoderFinish(ctx)
    der = cert.public_bytes(serialization.Encoding.DER)
    if der not in [d for _c, d in _each()]:
        raise Refused('An error occurred during the addition of a certificate to the Personal store.')


def _find(cert):
    from cryptography.hazmat.primitives import serialization
    der = cert.public_bytes(serialization.Encoding.DER)
    hit = next((c for c, d in _each() if d == der), None)
    if hit is None:
        raise Refused('The certificate is no longer in the Personal store.')
    return hit


def private_key(cert):
    """The key that belongs to it, or Refused"""
    from cryptography.hazmat.primitives import serialization
    c = _find(cert)
    nss, _s, slot = _nss()
    k = nss.PK11_FindKeyByAnyCert(c, None)
    if not k:
        raise Refused('Note: The associated private key cannot be found. Only the certificate can be exported.')
    pw = os.urandom(16).hex().encode()
    oid = item(bytes.fromhex('60864801650304012a'))           # AES-256-CBC
    pwi = item(pw)
    e = nss.PK11_ExportEncryptedPrivKeyInfo(slot, nss.SECOID_FindOIDTag(C.byref(oid)), C.byref(pwi), k, 2048, None)
    nss.SECKEY_DestroyPrivateKey(k)
    if not e:
        raise Refused('An error occurred during the exporting of the private key. The private key may not be exportable.')
    a = e.contents.alg
    der = _der(0x30, _der(0x30, _der(6, a.oid.raw()) + a.params.raw()) + _der(4, e.contents.data.raw()))
    return serialization.load_der_private_key(der, pw)


def write_pfx(path, cert, password, key=None):
    """New files belong to the user alone (0600), are on the disk when this returns, and replace an old one only when they are complete"""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.serialization import pkcs12
    data = pkcs12.serialize_key_and_certificates(None, key or private_key(cert), cert, None, serialization.BestAvailableEncryption(password.encode()))
    fd = os.open(path + '.new', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + '.new', path)


def delete(cert):
    if _nss()[0].PK11_DeleteTokenCertAndKey(_find(cert), None):
        raise Refused('The certificate could not be deleted.')
