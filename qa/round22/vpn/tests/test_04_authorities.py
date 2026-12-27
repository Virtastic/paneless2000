"""Findings 4 and 10: no public authority and no short key decides who may call"""
from lib import *
import datetime, glob
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as s
from cryptography.hazmat.primitives.asymmetric import ec


def pem(c):
    return c.public_bytes(s.Encoding.PEM).decode()


def issue(name, by=None, ca=True):
    """-> (certificate, key)"""
    k, now, n = ec.generate_private_key(ec.SECP256R1()), datetime.datetime.now(datetime.timezone.utc), lambda t: x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, t)])
    c = x509.CertificateBuilder().subject_name(n(name)).issuer_name(by[0].subject if by else n(name)).public_key(k.public_key()).serial_number(x509.random_serial_number()) \
        .not_valid_before(now - datetime.timedelta(1)).not_valid_after(now + datetime.timedelta(30)).add_extension(x509.BasicConstraints(ca, None), True)
    return c.sign(by[1] if by else k, hashes.SHA256()), k


class T(Case):
    def refused(self, r):
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                self.helper.credentials(r)
        except SystemExit:
            return err.getvalue()
        return ''

    def request(self, leaf, *chain):
        return {'cert': pem(leaf[0]), 'chain': [pem(c) for c in chain], 'private': leaf[1].private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()).decode()}

    def test_own_authority(self):
        ca = issue('Home CA')
        self.assertEqual(self.refused(self.request(issue('server', ca, False), ca[0])), '')

    def test_public_authority_in_the_chain(self):
        ca, public = issue('Home CA'), x509.load_pem_x509_certificate(open(sorted(glob.glob('/usr/share/ca-certificates/mozilla/*.crt'))[0], 'rb').read())
        leaf = issue('server', ca, False)
        self.assertIn('public certification authority', self.refused(self.request(leaf, ca[0], public)))
        self.assertTrue(self.refused(self.request(leaf, public)))

    def test_public_authority_by_name(self):
        """the same authority with another certificate (cross-signed, renewed)"""
        folder = self.tmp + '/mozilla'
        os.makedirs(folder)
        ca = issue('Public CA')
        self.ras.PUBLIC = folder
        with open(folder + '/x.crt', 'w') as f:
            f.write(pem(ca[0]))
        self.assertIn('public', self.refused(self.request(issue('server', ca, False), ca[0])))

    def test_branch_of_an_unknown_root(self):
        ca = issue('Root')
        branch = issue('Branch', ca)
        self.assertIn('not issued by a root', self.refused(self.request(issue('server', branch, False), branch[0])))

    def test_list_missing(self):
        self.ras.PUBLIC = self.tmp + '/nothing'
        ca = issue('Home CA')
        self.assertTrue(self.refused(self.request(issue('server', ca, False), ca[0])))

    def test_window_does_not_look_among_the_public_ones(self):
        with open(path(CPL + 'ipsecset.py')) as f:
            self.assertFalse("/usr/share/ca-certificates/mozilla" in f.read())

    def test_key_of_the_server(self):
        self.assertIn('at least 20 characters', self.refused({'key': 'a' * 19}))
        self.assertEqual(self.refused({'key': 'a key of 20 letters.'}), '')

    def test_window(self):
        class Any0:
            pass
        said = []
        Any = fakes(cplbase={'message': lambda win, t, *a, **k: said.append(t), 'Sheet': object}, w2kdlg={'DlgPage': object})
        self.addCleanup(lambda: [sys.modules.pop(n, None) for n in ('cplbase', 'w2kdlg', 'ipsecset')])
        m = load('ipsecset', CPL + 'ipsecset.py')
        def ok(key, dials):
            w = m.Settings.__new__(m.Settings)
            w.p, w.edit, w.kept, w.done, w.text, w.destroy = Any(), Any(), False, None, lambda: key, lambda: None
            w.least = 1 if dials else 20 if hasattr(m, 'core') else m.LEAST
            said.clear()
            w.on_ok()
            return w.done is not None
        self.assertFalse(ok('a' * 19, False))
        self.assertIn('at least 20 characters', said[0])
        self.assertTrue(ok('a' * 20, False))
        self.assertTrue(ok('abc', True), 'the other side has chosen this key')


if __name__ == '__main__':
    unittest.main()
