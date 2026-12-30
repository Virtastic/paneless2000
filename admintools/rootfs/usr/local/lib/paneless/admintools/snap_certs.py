"""certmgr.msc: Certificates - Current User.

Two stores are real here: the user's own certificates with their keys (owncerts.py: the security database that Chromium-based programs
read; Internet Explorer and Outlook Express keep their own, with their own windows) and the certification authorities this computer
trusts (ca-certificates).  Trusting or removing an authority is not offered, and importing a file never adds one.
"""
import os

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk  # noqa: E402

import mmc  # noqa: E402
import tpl  # noqa: E402,F401  (its path leads to certview)
import w2kui  # noqa: E402

HELP = ('Certificates\n\nPersonal holds your own certificates with their private keys: Import and Export are in All Tasks on the Action menu. '
        'Trusted Root Certification Authorities lists the authorities this computer trusts. Double-click a certificate to see who issued '
        'it, how long it is valid and what it is used for.')


def rows(own=False):
    import certview as cv
    import owncerts
    out = []
    for c in owncerts.certs() if own else cv.store():
        try:
            out.append(('cert', [cv.short(c.subject), cv.short(c.issuer), cv.day(c.not_valid_after_utc), ', '.join(cv.purposes(c)) or '<None>'], c,
                        {3: c.not_valid_after_utc.timestamp()}))
        except ValueError:
            pass
    return sorted(out, key=lambda r: r[1][0].lower())


class CertView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Issued To', 200), ('Issued By', 200), ('Expiration Date', 95), ('Intended Purposes', 160)])
        self.count = 0
        self.refresh()

    def refresh(self):
        w2kui.bg(rows, self._loaded)

    def _loaded(self, got):
        if isinstance(got, Exception):
            got = []
        self.clear()
        for icon, values, cert, keys in got:
            self.add(icon, values, cert, keys)
        self.count = len(got)
        self.win.update_ui()

    def status(self):
        return 'Trusted Root Certification Authorities store contains %d certificates.' % self.count if self.count else ''

    def activate(self, _cert):
        self.open()

    def open(self):
        cert = self.selected()
        if cert is None:
            return
        import certview as cv
        cv.Certificate(cert, parent=self.win)

    def export(self):
        """The certificate itself; Windows asks a wizard, the one thing it can write here is the file"""
        from cryptography.hazmat.primitives import serialization
        import certview as cv
        cert = self.selected()
        d = Gtk.FileChooserDialog(title='Save As', transient_for=self.win, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        for label, enc in (('DER Encoded Binary X.509 (*.cer)', serialization.Encoding.DER), ('Base64 Encoded X.509 (*.cer)', serialization.Encoding.PEM)):
            f = Gtk.FileFilter()
            f.set_name(label)
            f.add_pattern('*.cer')
            f.enc = enc
            d.add_filter(f)
        d.set_current_name('%s.cer' % cv.short(cert.subject).replace('/', '-'))
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        enc = d.get_filter().enc if d.get_filter() else serialization.Encoding.DER
        d.destroy()
        if not path:
            return
        try:
            with open(path if os.path.splitext(path)[1] else path + '.cer', 'wb') as fh:
                fh.write(cert.public_bytes(enc))
        except OSError as e:
            w2kui.msgbox(self.win, 'The file could not be written.\n%s' % (e.strerror or e), 'Certificates', 'error')

    def actions(self):
        on = self.selected() is not None
        return [('_Open', self.open, on), ('_Export...', self.export, on)]


class PersonalView(CertView):
    """The user's own: import, export with the key, delete"""

    def refresh(self):
        w2kui.bg(rows, self._loaded, True)

    def _loaded(self, got):
        import owncerts
        if isinstance(got, owncerts.Refused):
            w2kui.msgbox(self.win, str(got), 'Certificates', 'error')
        super()._loaded(got)

    def status(self):
        return 'Personal store contains %d certificate%s.' % (self.count, '' if self.count == 1 else 's') if self.count else 'There are no items to show in this view.'

    def import_(self):
        import certwiz
        certwiz.import_wizard(self.win, self.refresh)

    def export(self):
        import certwiz
        certwiz.export_wizard(self.win, self.selected())

    def delete(self):
        import owncerts
        cert = self.selected()
        if cert is None or w2kui.msgbox(self.win, 'You cannot decrypt data encrypted using the certificates. Do you want to delete the certificates?',
                                        'Certificates', 'warning', ('Yes', 'No'), 1) != 0:
            return
        try:
            owncerts.delete(cert)
        except owncerts.Refused as e:
            w2kui.msgbox(self.win, str(e), 'Certificates', 'error')
        self.refresh()

    def actions(self):
        on = self.selected() is not None
        return [('_Open', self.open, on),
                ('All Tas_ks', [('_Import...', self.import_, True), ('_Export...', self.export, on)], True), mmc.SEP, ('_Delete', self.delete, on)]


def make_node():
    mine = mmc.Node('Personal', 'folder', children=[mmc.Node('Certificates', 'folder', children=[], view=PersonalView, help_text=HELP)], help_text=HELP)
    leaf = mmc.Node('Certificates', 'folder', children=[], view=CertView, help_text=HELP)
    root = mmc.Node('Trusted Root Certification Authorities', 'folder', children=[leaf], help_text=HELP)
    return mmc.Node('Certificates - Current User', 'certs', children=[mine, root], help_text=HELP)
