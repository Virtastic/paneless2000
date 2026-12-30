"""IPSec Settings: the 'Authentication Method' page of Windows 2000's own IP Security Policies (ipsecsnp.dll dialog 222), where the original
sets the preshared key of a computer that has no certificate.  Used by a VPN connection's Security page and by Incoming Connections.

Kerberos V5 is greyed: it needs a domain.  For Incoming Connections a certificate comes from the user's Personal store (owncerts.py); the other computer
must have one of the same certification authority.  For a connection this computer dials it is greyed: Ubuntu's L2TP plugin (1.52) hands certificates to
strongSwan as copies in /run/NetworkManager/cert, and strongSwan's AppArmor profile forbids it to read there.
A public authority is refused, here and in the helper: everybody can get a certificate from it, and then everybody could call.
Callers need a key of at least 20 characters: whoever listens to a call can try keys at home as fast as his computer can.  For a connection this
computer dials the other side has chosen the key, so any length is taken.
Nothing is saved here: the windows that use it hand the key to NetworkManager's own storage, or key and certificate to the root helper, always
through standard input."""
import glob
import os
import sys

from cplbase import Gtk, GLib, Sheet, message
from w2kdlg import DlgPage, add_page, fit_sheet

KERBEROS, CERT, KEY, CANAME, BROWSE, STRING = 310, 333, 334, 258, 312, 311
KEPT = '*' * 12
TITLE = 'Edit Authentication Method Properties'
PLACES = ('/usr/local/share/ca-certificates/*.crt', '/usr/local/share/ca-certificates/*/*.crt')


def core():
    sys.path.append('/usr/local/lib/paneless/ras')
    import rascore
    return rascore


class Choice:
    """mode: 'psk', 'cert' or '' (nothing yet); new: it was changed here"""

    def __init__(self, mode='', name=''):
        self.mode, self.name, self.new, self.key = mode, name, False, None
        self.cert = self.ca = self.private = None

    def pem(self):
        """for the helper"""
        from cryptography.hazmat.primitives import serialization as s
        enc = lambda c: c.public_bytes(s.Encoding.PEM).decode()
        return {'cert': enc(self.cert), 'chain': [enc(self.ca)],
                'private': self.private.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()).decode()}


def issuer_of(cert):
    """the certificate of the authority that signed it, if this computer has it"""
    from cryptography import x509
    import warnings
    warnings.simplefilter('ignore')
    for pat in PLACES:
        for p in glob.glob(pat):
            try:
                with open(p, 'rb') as f:
                    ca = x509.load_pem_x509_certificate(f.read())
                if ca.subject == cert.issuer and signed(cert, ca):
                    return ca
            except (OSError, ValueError):
                pass
    return None


def signed(cert, ca):
    from cryptography.exceptions import InvalidSignature
    try:
        cert.verify_directly_issued_by(ca)
        return True
    except (ValueError, TypeError, InvalidSignature):
        return False


class Settings(Sheet):
    def __init__(self, parent, choice, dials):
        super().__init__(TITLE, 'paneless-conn-dial', parent=parent)
        self.get_style_context().add_class('paneless-no-letter-keys')
        self.set_modal(True)
        self.old, self.done = choice, None
        self.certs = not dials or choice.mode == 'cert'
        self.least = 1 if dials else core().LEAST
        self.cert, self.ca, self.private = choice.cert, choice.ca, choice.private
        p = self.p = DlgPage('ipsecsnp', '222')
        p.icon(210, 'ipsecsnp-209-32')
        p.sensitive(KERBEROS, False)
        p.sensitive(CERT, self.certs)
        p.check(CERT if choice.mode == 'cert' else KEY, True)
        p.text(CANAME, choice.name)
        self.edit = p.w[STRING]
        self.edit.set_wrap_mode(Gtk.WrapMode.CHAR)
        self.edit.set_accepts_tab(False)
        self.buf = self.edit.get_buffer()
        self.kept = choice.mode == 'psk'
        self.buf.set_text((choice.key or KEPT) if self.kept else '')
        self.edit.connect('focus-in-event', self.entered)
        for i in (CERT, KEY):
            p.on(i, 'toggled', self.grey)
        p.click(BROWSE, self.browse)
        self.grey()
        add_page(self, p)
        fit_sheet(self)
        self.apply.set_no_show_all(True)
        self.apply.hide()

    def entered(self, *_):
        if self.text() == KEPT:
            GLib.idle_add(lambda: self.buf.select_range(*self.buf.get_bounds()) and False)
        return False

    def text(self):
        return self.buf.get_text(*self.buf.get_bounds(), True).strip('\r\n')

    def grey(self, *_):
        p, key = self.p, self.p.check(KEY)
        p.sensitive(STRING, key)
        p.sensitive(BROWSE, not key and self.certs)
        p.sensitive(CANAME, not key)

    def browse(self):
        import eap
        a = eap.Auth()
        if not eap.select_certificate(self, a, False):
            return
        import owncerts
        try:
            private = owncerts.private_key(a.cert)
        except owncerts.Refused as e:
            message(self, str(e), Gtk.MessageType.ERROR)
            return
        ca = issuer_of(a.cert) or self.ask_ca(a.cert)
        if ca is None:
            return
        bad = core().bad_authority(ca)
        if bad:
            message(self, core().AUTHORITY[bad], Gtk.MessageType.WARNING)
            return
        self.cert, self.ca, self.private = a.cert, ca, private
        self.p.text(CANAME, eap.common_name(ca.subject))

    def ask_ca(self, cert):
        """the authority's certificate from a file: it counts for this connection only and is not added to what the computer trusts"""
        import certview
        import eap
        d = Gtk.FileChooserDialog(title='Browse for the certificate of %s' % eap.common_name(cert.issuer), transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('_Open', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
        d.set_default_response(Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name('Security Certificate (*.cer; *.crt; *.pem; *.der)')
        for e in ('cer', 'crt', 'pem', 'der'):
            f.add_pattern('*.' + e)
            f.add_pattern('*.' + e.upper())
        d.add_filter(f)
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else ''
        d.destroy()
        if not path:
            return None
        try:
            with open(path, 'rb') as f:
                ca = next((c for c in certview.load(f.read(1 << 20)) if certview.is_ca(c) and signed(cert, c)), None)
        except (OSError, ValueError):
            ca = None
        if ca is None:
            message(self, 'This file does not contain the certificate of the certification authority that issued your certificate.', Gtk.MessageType.ERROR)
        return ca

    def on_ok(self):
        c = Choice()
        if self.p.check(KEY):
            t = self.text()
            if self.kept and t == KEPT:
                c = self.old
            else:
                if len(t) < self.least or not t.isprintable():
                    message(self, 'The preshared key must be at least %d characters long. Type a longer key.\n\n'
                            'Every computer that connects to this one must use the same key.' % self.least if self.least > 1 else 'Type the preshared key. Both computers must use the same one.',
                            Gtk.MessageType.WARNING)
                    self.edit.grab_focus()
                    return
                c.mode, c.key, c.new = 'psk', t, True
        elif self.cert is not None:
            c.mode, c.cert, c.ca, c.private, c.new, c.name = 'cert', self.cert, self.ca, self.private, True, self.p.text(CANAME)
        elif self.old.mode == 'cert':
            c = self.old
        else:
            message(self, 'Click Browse to select the certificate of this computer.', Gtk.MessageType.WARNING)
            return
        self.done = c
        self.destroy()

    def ask(self):
        """-> Choice, or None for Cancel"""
        loop = GLib.MainLoop()
        self.connect('destroy', lambda *_: loop.quit())
        self.show_all()
        (self.edit if self.p.check(KEY) else self.p.w[CERT]).grab_focus()
        loop.run()
        return self.done


def ask(parent, choice, dials=False):
    """dials: for a connection that this computer makes itself"""
    return Settings(parent, choice, dials).ask()
