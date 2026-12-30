"""'Certificate' (cryptui.dll dialogs 130, 131, 132): what a double-click on a .cer, .crt or .p7b file opens.

  paneless-cpl2 certificate FILE

It only shows. The checks are real ones, against the certificates this computer trusts (STORE): dates, signatures and the
way up to a trusted root; revocation is not looked up. "Install Certificate..." and "Edit Properties..." stay greyed:
trusting a certificate for the whole computer is an administrator's job and is not offered from a double-click.
A .pfx or .p12 file asks for its password and then shows the certificates in it; the keys are not shown or stored.
"""
import datetime
import urllib.parse
import warnings

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import dsa, ec, padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs7, pkcs12

import paneless_region as region
from cplbase import Gtk, Pango, cpl, edge, fill, log, message, paint, sunken, surface, SHADOW, WINDOW
from w2kdlg import DlgPage, S, add_page, fit_sheet, mx, my

STORE = '/etc/ssl/certs/ca-certificates.crt'
OK, EXPIRED, ALTERED, ROOT, NOTROOT, NOISSUER, NOTCA = 3299, 3301, 3302, 3331, 3298, 3353, 3343
NAMES = {'2.5.4.3': 'CN', '2.5.4.6': 'C', '2.5.4.7': 'L', '2.5.4.8': 'S', '2.5.4.10': 'O', '2.5.4.11': 'OU', '2.5.4.4': 'SN',
         '2.5.4.42': 'G', '2.5.4.5': 'SERIALNUMBER', '2.5.4.9': 'STREET', '2.5.4.12': 'T', '2.5.4.17': 'PostalCode',
         '1.2.840.113549.1.9.1': 'E', '0.9.2342.19200300.100.1.25': 'DC', '0.9.2342.19200300.100.1.1': 'UID'}
PURPOSES = {'1.3.6.1.5.5.7.3.1': [3372], '1.3.6.1.5.5.7.3.2': [3373], '1.3.6.1.5.5.7.3.3': [3386, 3369],
            '1.3.6.1.5.5.7.3.4': [3375], '1.3.6.1.5.5.7.3.8': [3378], '1.3.6.1.4.1.311.10.3.4': [3380],
            '1.3.6.1.5.5.7.3.5': [3381], '1.3.6.1.5.5.7.3.6': [3381], '1.3.6.1.5.5.7.3.7': [3381]}
ALL = [3372, 3373, 3386, 3369, 3375, 3378]
EKU = {'1.3.6.1.5.5.7.3.1': 'Server Authentication', '1.3.6.1.5.5.7.3.2': 'Client Authentication', '1.3.6.1.5.5.7.3.3': 'Code Signing',
       '1.3.6.1.5.5.7.3.4': 'Secure Email', '1.3.6.1.5.5.7.3.8': 'Time Stamping', '1.3.6.1.5.5.7.3.9': 'OCSP Signing',
       '1.3.6.1.4.1.311.10.3.4': 'Encrypting File System', '1.3.6.1.4.1.311.10.3.4.1': 'File Recovery',
       '2.5.29.37.0': 'Any Purpose'}
USAGE = (('digital_signature', 'Digital Signature'), ('content_commitment', 'Non-Repudiation'),
         ('key_encipherment', 'Key Encipherment'), ('data_encipherment', 'Data Encipherment'),
         ('key_agreement', 'Key Agreement'), ('key_cert_sign', 'Certificate Signing'), ('crl_sign', 'CRL Signing'))
EXTS = {'2.5.29.14': 'Subject Key Identifier', '2.5.29.15': 'Key Usage', '2.5.29.17': 'Subject Alternative Name',
        '2.5.29.18': 'Issuer Alternative Name', '2.5.29.19': 'Basic Constraints', '2.5.29.31': 'CRL Distribution Points',
        '2.5.29.32': 'Certificate Policies', '2.5.29.35': 'Authority Key Identifier', '2.5.29.37': 'Enhanced Key Usage',
        '1.3.6.1.5.5.7.1.1': 'Authority Information Access'}


def T(n):
    return S('cryptui', n)


# ----------------------------------------------------------------------------- reading and checking
def load(data):
    """The certificates in a file, the one it is about first"""
    for read in (x509.load_pem_x509_certificates, lambda d: [x509.load_der_x509_certificate(d)],
                 pkcs7.load_pem_pkcs7_certificates, pkcs7.load_der_pkcs7_certificates):
        try:
            certs = list(read(data))
        except Exception:                           # not this format (each reader has its own exceptions)
            continue
        if certs:
            issuers = {c.issuer for c in certs if c.issuer != c.subject}
            return sorted(certs, key=lambda c: c.subject in issuers)       # a chain: its end first
    raise ValueError('no certificate')


def store():
    """The trusted roots; one that cannot be read does not hide the others"""
    out = []
    warnings.simplefilter('ignore')                 # one old root has a serial number the library complains about
    try:
        with open(STORE, 'rb') as f:
            parts = f.read().split(b'-----BEGIN CERTIFICATE-----')[1:]
    except OSError:
        return out
    for p in parts:
        try:
            out.append(x509.load_pem_x509_certificate(b'-----BEGIN CERTIFICATE-----' + p))
        except ValueError:
            pass
    return out


def signed_by(cert, issuer):
    """True / False, None when this algorithm cannot be checked"""
    try:
        cert.verify_directly_issued_by(issuer)
        return True
    except InvalidSignature:
        return False
    except Exception:                               # SHA-1 and older: refused there, but the signature can still be checked
        pass
    try:
        k, h = issuer.public_key(), cert.signature_hash_algorithm
        if cert.issuer != issuer.subject or h is None:
            return None
        if isinstance(k, rsa.RSAPublicKey):
            k.verify(cert.signature, cert.tbs_certificate_bytes, padding.PKCS1v15(), h)
        elif isinstance(k, ec.EllipticCurvePublicKey):
            k.verify(cert.signature, cert.tbs_certificate_bytes, ec.ECDSA(h))
        else:
            return None
        return True
    except InvalidSignature:
        return False
    except Exception:
        return None


def chain(cert, others, roots):
    """[cert, issuer, ..., root as far as it is known]"""
    out = [cert]
    while out[-1].issuer != out[-1].subject and len(out) < 12:
        c = [i for i in roots + others if i.subject == out[-1].issuer and i not in out]
        if not c:
            break
        out.append(next((i for i in c if signed_by(out[-1], i)), c[0]))
    return out


def is_ca(c):
    try:
        return c.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    except x509.ExtensionNotFound:
        return c.version == x509.Version.v1        # old roots have no extensions
    except ValueError:
        return False


def status(path, i, roots):
    """String number of what is to be said about path[i]"""
    c = path[i]
    now = datetime.datetime.now(datetime.timezone.utc)
    if i + 1 < len(path) or c.issuer == c.subject:
        up = path[i + 1] if i + 1 < len(path) else c
        good = signed_by(c, up)
        if good is False:
            return ALTERED
        if good is None:
            return NOISSUER
        if up is not c and not is_ca(up):
            return NOTCA
    if not c.not_valid_before_utc <= now <= c.not_valid_after_utc:
        return EXPIRED
    if i + 1 < len(path):
        up = status(path, i + 1, roots)
        return NOTROOT if up == ROOT else up
    if c in roots:
        return OK
    return ROOT if c.issuer == c.subject else NOISSUER


# ----------------------------------------------------------------------------- texts
def attrs(name):
    return [(NAMES.get(a.oid.dotted_string, a.oid.dotted_string),
             a.value if isinstance(a.value, str) else a.value.hex(' ')) for a in reversed(list(name))]


def short(name):
    d = attrs(name)
    for k in ('CN', 'OU', 'O', 'E'):
        for n, v in d:
            if n == k:
                return v
    return d[0][1] if d else ''


def day(t):
    t = t.astimezone()
    return region.short_date(t)


def long_date(t):
    t = t.astimezone()
    return '%s %s' % (region.long_date(t), region.clock(t))


def hexes(b, n=4):
    s = b.hex()
    return ' '.join(s[i:i + n] for i in range(0, len(s), n))


def algorithm(c):
    h = c.signature_hash_algorithm
    n = c.signature_algorithm_oid._name
    return {'sha1WithRSAEncryption': 'sha1RSA', 'md5WithRSAEncryption': 'md5RSA', 'md2WithRSAEncryption': 'md2RSA'}.get(
        n, h.name + 'RSA' if h and 'RSA' in n else n if n != 'Unknown OID' else c.signature_algorithm_oid.dotted_string)


def public_key(c):
    der = serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    try:
        k = c.public_key()
    except Exception:
        return T(3259), ''
    if isinstance(k, rsa.RSAPublicKey):
        return 'RSA (%d Bits)' % k.key_size, hexes(k.public_bytes(der[0], serialization.PublicFormat.PKCS1))
    kind = 'DSA' if isinstance(k, dsa.DSAPublicKey) else 'ECC' if isinstance(k, ec.EllipticCurvePublicKey) else 'Other'
    return '%s (%s Bits)' % (kind, getattr(k, 'key_size', len(k.public_bytes(*der)) * 8)), hexes(k.public_bytes(*der))


def general_name(g):
    kind = {x509.DNSName: 'DNS Name=', x509.RFC822Name: 'RFC822 Name=', x509.UniformResourceIdentifier: 'URL=',
            x509.IPAddress: 'IP Address=', x509.RegisteredID: 'Registered ID='}.get(type(g), '')
    v = g.value
    if isinstance(v, x509.Name):
        return 'Directory Address: ' + ', '.join('%s=%s' % a for a in attrs(v))
    return kind + (v.dotted_string if hasattr(v, 'dotted_string') else str(v))


def extension(e):
    """(field name, value on several lines)"""
    v, name = e.value, EXTS.get(e.oid.dotted_string, e.oid.dotted_string)
    try:
        if isinstance(v, x509.KeyUsage):
            on = [n for k, n in USAGE if getattr(v, k)]
            return name, ', '.join(on)
        if isinstance(v, x509.ExtendedKeyUsage):
            return name, '\n'.join('%s (%s)' % (EKU.get(o.dotted_string, 'Unknown Key Usage'), o.dotted_string) for o in v)
        if isinstance(v, x509.BasicConstraints):
            return name, 'Subject Type=%s\nPath Length Constraint=%s' % (
                'CA' if v.ca else 'End Entity', 'None' if v.path_length is None else v.path_length)
        if isinstance(v, x509.SubjectKeyIdentifier):
            return name, hexes(v.digest)
        if isinstance(v, x509.AuthorityKeyIdentifier):
            return name, 'KeyID=' + hexes(v.key_identifier or b'')
        if isinstance(v, (x509.SubjectAlternativeName, x509.IssuerAlternativeName)):
            return name, '\n'.join(general_name(g) for g in v)
        if isinstance(v, x509.CRLDistributionPoints):
            return name, '\n'.join('[%d]CRL Distribution Point\n%s' % (i, '\n'.join('     ' + general_name(g) for g in p.full_name or []))
                                   for i, p in enumerate(v, 1))
        if isinstance(v, x509.AuthorityInformationAccess):
            return name, '\n'.join('[%d]Authority Info Access\n     %s' % (i, general_name(a.access_location)) for i, a in enumerate(v, 1))
        if isinstance(v, x509.CertificatePolicies):
            return name, '\n'.join('[%d]Certificate Policy:\n     PolicyIdentifier=%s' % (i, p.policy_identifier.dotted_string)
                                   for i, p in enumerate(v, 1))
    except (ValueError, AttributeError):
        pass
    try:
        return name, hexes(v.value if isinstance(v, x509.UnrecognizedExtension) else v.public_bytes())
    except (NotImplementedError, AttributeError):
        return name, ''


def fields(c):
    """(group, icon, field, value shown in the list, value shown below)"""
    pk, pkhex = public_key(c)
    row = lambda n, v, full=None: ('v1', 0, T(n), v, v if full is None else full)
    name = lambda n: (', '.join(v for _k, v in attrs(n)), '\n'.join('%s = %s' % a for a in attrs(n)))
    serial = '%x' % c.serial_number
    serial = hexes(bytes.fromhex(serial.rjust(len(serial) + len(serial) % 2, '0')))
    out = [row(3252, 'V%d' % (c.version.value + 1)), row(3253, serial), row(3254, algorithm(c)), row(3255, *name(c.issuer)),
           row(3256, long_date(c.not_valid_before_utc)), row(3257, long_date(c.not_valid_after_utc)),
           row(3258, *name(c.subject)), row(3259, pk, pkhex)]
    try:
        for e in c.extensions:
            n, v = extension(e)
            out.append(('critical' if e.critical else 'ext', 4 if e.critical else 2, n, v.replace('\n', ', '), v))
    except ValueError as e:
        log('extensions: %s' % e)
    h = hexes(c.fingerprint(hashes.SHA1()))
    return out + [('prop', 1, T(3225), 'sha1', 'sha1'), ('prop', 1, T(3226), h, h)]


def purposes(c):
    try:
        eku = [o.dotted_string for o in c.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value]
    except x509.ExtensionNotFound:
        eku = ['2.5.29.37.0']
    except ValueError:
        eku = []
    if '2.5.29.37.0' in eku:
        return [T(n) for n in ALL]
    out = []
    for o in eku:
        out += [T(n) for n in PURPOSES.get(o, [])] or [o]
    return list(dict.fromkeys(out))


# ----------------------------------------------------------------------------- the window
def text_label(bold=False, wrap=False):
    def build(_c):
        l = Gtk.Label(xalign=0, yalign=0)
        if bold:
            a = Pango.AttrList()
            a.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
            l.set_attributes(a)
        if wrap:
            l.set_line_wrap(True)
            l.set_max_width_chars(1)
        else:
            l.set_ellipsize(Pango.EllipsizeMode.END)
        return l
    return build


def text_box(_c):
    tv = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=2, right_margin=2, monospace=False)
    sw = sunken(tv)
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.view = tv
    return sw


class Certificate(cpl.Sheet):
    def __init__(self, cert, others=(), parent=None):
        super().__init__(T(3215), 'application-certificate', parent=parent)
        self.cert, others = cert, [c for c in others if c != cert]
        self.others, self.roots = others, store()
        self.path = chain(cert, others, self.roots)
        self.general()
        self.details()
        self.certpath()
        fit_sheet(self)
        for b in (self.cancel, self.apply):          # this sheet has only OK
            b.set_no_show_all(True)
            b.hide()
        self.show_all()

    def general(self):
        c = self.cert
        ids = {i: text_label(i in (110, 111, 113, 114)) for i in (105, 106, 110, 111, 113, 114, 115, 117, 118)}
        ids.update({103: text_label(wrap=True), 116: text_label(wrap=True)})
        p = DlgPage('cryptui', '130', custom=ids)
        add_page(self, p)
        p.connect('draw', self.panel)
        st = status(self.path, 0, self.roots)
        self.bad = st != OK
        for i in (108, 109, 117, 118):
            p.hide(i)
        p.text(110, T(3230))
        if self.bad:
            for i in (111, 103):
                p.hide(i)
            p.text(116, T(st))
        else:
            p.hide(116)
            p.text(111, T(3231))
            p.text(103, '\n'.join('\u2022 ' + s for s in purposes(c)))
        p.text(113, T(3234))
        p.text(114, T(3232))
        p.text(105, short(c.subject))
        p.text(106, short(c.issuer))
        v = '%s %s %s %s' % (T(3235), day(c.not_valid_before_utc), T(3236), day(c.not_valid_after_utc))
        p.text(115, v)
        self.icon_name = 'cryptui-302' if not self.bad else 'cryptui-304' if st == NOISSUER else 'cryptui-303'
        p.sensitive(101, False)
        p.sensitive(102, False)

    def panel(self, w, cr):
        """The white field behind the text of the General page, its picture and two rules"""
        x, y, r, b = mx(7), my(7), mx(248), my(209)
        fill(cr, x, y, r - x, b - y, WINDOW)
        edge(cr, x, y, r - x, b - y, 'sunken')
        paint(cr, self.icon_name, mx(13), my(12))
        for v in (36, 117):
            fill(cr, mx(13), my(v), mx(242) - mx(13), 1, SHADOW)
        return False

    def details(self):
        p = self.det = DlgPage('cryptui', '131', custom={101: self.field_list, 102: text_box})
        add_page(self, p)
        self.rows = fields(self.cert)
        groups = [lambda g: True, lambda g: g == 'v1', lambda g: g in ('ext', 'critical'), lambda g: g == 'critical',
                  lambda g: g == 'prop']

        def fill_list(*_):
            m = self.fv.get_model()
            m.clear()
            for r in self.rows:
                if groups[max(0, p.w[100].get_active())](r[0]):
                    m.append(['cryptui-305-0', r[2], r[3], r[4]])
            p.w[102].view.get_buffer().set_text('')
        p.combo(100, [T(n) for n in range(3220, 3225)], 0)
        p.on(100, 'changed', fill_list)
        fill_list()
        p.sensitive(105, False)
        p.click(103, self.copy)

    def field_list(self, _c):
        self.fv = tv = Gtk.TreeView(model=Gtk.ListStore(str, str, str, str), enable_search=False)
        for i, (t, w) in enumerate(((T(3218), 120), (T(3219), 220)), 1):
            r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
            c = Gtk.TreeViewColumn(t, r, text=i)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
            tv.append_column(c)

        def show_value(sel):
            m, it = sel.get_selected()
            self.det.w[102].view.get_buffer().set_text(m[it][3] if it else '')
        tv.get_selection().connect('changed', show_value)
        return sunken(tv)

    def certpath(self):
        p = self.cp = DlgPage('cryptui', '132', custom={101: self.tree, 102: text_box})
        add_page(self, p)
        m, it = self.tv.get_model(), None
        for i in reversed(range(len(self.path))):
            it = m.append(it, [short(self.path[i].subject), i])
        self.tv.expand_all()
        self.tv.get_selection().connect('changed', self.picked)
        p.click(100, lambda: Certificate(self.path[self.sel], self.path + self.others, parent=self))
        self.tv.connect('row-activated', lambda *_: self.sel and p.w[100].clicked())
        self.tv.get_selection().select_iter(it)

    def tree(self, _c):
        self.tv = tv = Gtk.TreeView(model=Gtk.TreeStore(str, int), headers_visible=False, enable_search=False)
        col = Gtk.TreeViewColumn()
        a, b = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        col.pack_start(a, False)
        col.pack_start(b, True)
        col.add_attribute(b, 'text', 0)

        def pic(_c, r, m, it, _d):
            st = status(self.path, m[it][1], self.roots)
            r.set_property('surface', surface('cryptui-305-%d' % (0 if st == OK else 4 if st == NOISSUER else 1)))
        col.set_cell_data_func(a, pic)
        tv.append_column(col)
        return sunken(tv)

    def picked(self, sel):
        m, it = sel.get_selected()
        self.sel = m[it][1] if it else 0
        self.cp.sensitive(100, self.sel > 0)        # Windows greys it for the certificate the window is about
        self.cp.w[102].view.get_buffer().set_text(T(status(self.path, self.sel, self.roots)) if it else '')

    def copy(self):
        """'Copy to File...': the certificate as a file, in either encoding"""
        d = Gtk.FileChooserNative.new('Save As', self, Gtk.FileChooserAction.SAVE, None, None)
        d.set_do_overwrite_confirmation(True)
        kinds = {}
        for n, enc in (('DER encoded binary X.509 (*.cer)', serialization.Encoding.DER),
                       ('Base64 encoded X.509 (*.cer)', serialization.Encoding.PEM)):
            f = Gtk.FileFilter()
            f.set_name(n)
            f.add_pattern('*.cer')
            d.add_filter(f)
            kinds[n] = enc
        d.set_current_name(''.join(x for x in short(self.cert.subject) if x not in '\\/:*?"<>|') + '.cer')
        if d.run() == Gtk.ResponseType.ACCEPT:
            f = d.get_filter()
            enc = kinds.get(f.get_name() if f else '', serialization.Encoding.DER)
            try:
                with open(d.get_filename(), 'wb') as out:
                    out.write(self.cert.public_bytes(enc))
            except OSError as e:
                message(self, e.strerror, Gtk.MessageType.ERROR, T(3215))
        d.destroy()


def ask_password(name):
    """The import wizard's question (cryptui dialog text) for a .pfx file; None = cancelled"""
    d = Gtk.Dialog(title='Password', resizable=False)
    d.set_position(Gtk.WindowPosition.CENTER)
    box = d.get_content_area()
    box.set_border_width(11)
    box.set_spacing(8)
    for t in ('To maintain security, the private key was protected with a password.', 'Type the password for the private key.', name):
        box.pack_start(Gtk.Label(label=t, xalign=0), False, False, 0)
    row = Gtk.Box(spacing=8)
    lab, e = Gtk.Label.new_with_mnemonic('_Password:'), Gtk.Entry(visibility=False, activates_default=True, width_chars=30)
    lab.set_mnemonic_widget(e)
    row.pack_start(lab, False, False, 0)
    row.pack_start(e, True, True, 0)
    box.pack_start(row, False, False, 0)
    d.add_buttons('OK', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
    d.set_default_response(Gtk.ResponseType.OK)
    d.show_all()
    e.grab_focus()
    v = e.get_text() if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    return v


def load_pfx(data, name):
    """The certificates in a PKCS #12 file; [] = cancelled, None = not such a file"""
    if data[:1] != b'\x30' or b'\x06\x09\x2a\x86\x48\x86\xf7\x0d\x01\x07' not in data[:64]:
        return None
    pw = [None, b'']
    while True:
        for p in pw:
            try:
                _k, cert, more = pkcs12.load_key_and_certificates(data, p)
                return [c for c in [cert, *more] if c is not None] or None
            except ValueError:                      # wrong password
                pass
        if pw[0] is not None:
            message(None, T(6188), Gtk.MessageType.ERROR, 'Certificate')
        v = ask_password(name)
        if v is None:
            return []
        pw = [v.encode()]


def show(path):
    if path.startswith('file://'):
        path = urllib.parse.unquote(urllib.parse.urlparse(path).path)
    with open(path, 'rb') as f:
        data = f.read(8 << 20)
    try:
        certs = load(data)
    except ValueError:
        certs = load_pfx(data, path.rsplit('/', 1)[-1])
    if certs is None:                               # a key alone, or no certificate at all
        message(None, T(6191).split('.')[0] + '.', Gtk.MessageType.ERROR, 'Certificate')
        return None
    return Certificate(certs[0], certs[1:]) if certs else None
