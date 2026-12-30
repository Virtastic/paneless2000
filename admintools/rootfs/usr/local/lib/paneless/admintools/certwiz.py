"""Certificate Import Wizard and Certificate Export Wizard, laid out as in cryptui.dll (templates 198-202 and 210-215).

Import takes the user's own certificate with its key (.pfx, .p12) into the Personal store and nothing else: a file without a key, and the
authorities that come along in one, are not stored, because that would be a decision whom to trust."""
import os
import sys

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk  # noqa: E402

import owncerts  # noqa: E402
import w2kui  # noqa: E402

if '/usr/lib/paneless-systools' not in sys.path:
    sys.path.append('/usr/lib/paneless-systools')
import bkwizard  # noqa: E402

IN, OUT = 'Certificate Import Wizard', 'Certificate Export Wizard'
WHAT = ('A certificate, which is issued by a certification authority, is a confirmation of your identity and contains information used to protect '
        'data or to establish secure network connections. A certificate store is the system area where certificates are kept.')
radio, tick = Gtk.RadioButton.new_with_mnemonic_from_widget, Gtk.CheckButton.new_with_mnemonic


def entry(secret=False):
    e = Gtk.Entry()
    e.set_width_chars(1)
    e.set_visibility(not secret)
    if secret:
        e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    return e


def local(text):
    """C:\\... as typed -> the path here"""
    import st_common
    return os.path.expanduser(st_common.unix(text.strip().strip('"')))


def shown_path(path):
    import st_common
    return st_common.win(path)


def welcome(what):
    p = bkwizard.Whole()
    p.text('This wizard helps you copy certificates, certificate trust lists, and certificate revocation lists from %s.' % what, 115, 37, 186)
    p.text(WHAT, 115, 68, 186)
    p.text('To continue, click Next.', 115, 118, 180)
    return p


def summary(page, h):
    """the two-column list without headings"""
    store = Gtk.ListStore(str, str)
    tv = Gtk.TreeView(model=store)
    tv.set_headers_visible(False)
    for n in (0, 1):
        tv.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=n))
    tv.get_selection().set_mode(Gtk.SelectionMode.NONE)
    page.at(w2kui.white_scroller(tv), 115, 70, 189, h)
    return store


def choose(parent, title, action, kinds, name=''):
    d = Gtk.FileChooserDialog(title=title, transient_for=parent, action=action)
    save = action == Gtk.FileChooserAction.SAVE
    d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save' if save else '_Open', Gtk.ResponseType.OK)
    for label, pats in kinds + [('All Files (*.*)', ['*'])]:
        f = Gtk.FileFilter()
        f.set_name(label)
        for p in pats:
            f.add_pattern(p)
        d.add_filter(f)
    if name:
        d.set_current_name(name)
    path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    return path


def import_wizard(parent, done):
    got = {}
    file = bkwizard.Whole()
    fe = file.first = entry()
    file.text('_File name:', 21, 44, 183, for_=fe)
    file.at(fe, 21, 54, 219, 14)

    def browse():
        p = choose(d, 'Open', Gtk.FileChooserAction.OPEN, [('Personal Information Exchange (*.pfx;*.p12)', ['*.pfx', '*.p12', '*.PFX', '*.P12'])])
        if p:
            fe.set_text(shown_path(p))
    file.at(w2kui.button('B_rowse...', browse), 246, 54)
    file.text('Note:  Your certificate and its private key are stored together in a file of this format:', 21, 80, 290)
    file.text('Personal Information Exchange- PKCS #12 (.PFX,.P12)', 31, 95, 247)
    pw = bkwizard.Whole()
    pe = pw.first = entry(True)
    pw.text('Type the password for the private key.', 21, 44, 273)
    pw.text('_Password:', 31, 59, 205, for_=pe)
    pw.at(pe, 31, 69, 178, 14)
    strong = pw.at(tick('_Enable strong private key protection. You will be prompted every time the\nprivate key is used by an application if you enable '
                        'this option.'), 31, 102)
    strong.set_sensitive(False)
    mark = pw.at(tick('_Mark the private key as exportable'), 31, 140)
    mark.set_active(True)                       # the store keeps every key so; it cannot be locked in
    mark.set_sensitive(False)
    place = bkwizard.Whole()
    # the template gives this text one line of 275 units: Windows shows it cut off here
    place.text('Windows can automatically select a certificate store, or you can specify a location for', 21, 44, 300)
    auto = place.at(Gtk.RadioButton.new_with_mnemonic(None, 'A_utomatically select the certificate store based on the type of certificate'), 31, 59)
    this = place.at(radio(auto, '_Place all certificates in the following store'), 31, 74)
    this.set_active(True)
    auto.set_sensitive(False)
    place.first = this
    place.text('Certificate store:', 43, 89, 240)
    se = entry()
    se.set_text('Personal')
    se.set_editable(False)
    se.get_style_context().add_class('w2k-readonly-box')
    place.at(se, 43, 99, 198, 14)
    place.at(w2kui.button('B_rowse...'), 246, 99).set_sensitive(False)
    last = bkwizard.Whole()
    last.text('You have successfully completed the Certificate Import wizard.', 115, 37, 189)
    last.text('You have specified the following settings:', 115, 60, 189)
    store = summary(last, 91)

    def check(i):
        try:
            if i == 1:
                path = local(fe.get_text())
                if not fe.get_text().strip():
                    raise owncerts.Refused('Please select a file')
                got.clear()
                got['path'] = path
                try:
                    got['key'], got['cert'], got['more'] = owncerts.read_file(path)
                except PermissionError:
                    pass                        # it has a password: the next page asks
            elif i == 2 and 'cert' not in got:
                got['key'], got['cert'], got['more'] = owncerts.read_file(got['path'], pe.get_text())
        except PermissionError as e:
            w2kui.msgbox(d, str(e), IN, 'error')
            pe.grab_focus()
            return False
        except owncerts.Refused as e:
            w2kui.msgbox(d, str(e), IN, 'error')
            return False
        return True

    def shown(i):
        if i == 2:
            pe.set_text('')
        if i == 4:
            store.clear()
            for a, b in (('Certificate Store Selected by User', 'Personal'), ('Content', 'PFX'), ('File Name', shown_path(got['path']))):
                store.append([a, b])

    def finish():
        pe.set_text('')
        try:
            owncerts.store(got['key'], got['cert'])
            w2kui.msgbox(parent, 'The import was successful.', IN, 'info')
        except owncerts.Refused as e:
            w2kui.msgbox(parent, str(e), IN, 'error')
        got.clear()
        done()
    d = bkwizard.wizard(parent, IN, [
        ('Welcome to the Certificate Import Wizard', '', welcome('your disk to a certificate store')),
        ('File to Import', 'Specify the file you want to import.', file),
        ('Password', 'To maintain security, the private key was protected with a password.', pw),
        ('Certificate Store', 'Certificate stores are system areas where certificates are kept.', place),
        ('Completing the Certificate Import Wizard', '', last)], finish, check=check, shown=shown, skip=lambda i: i == 2 and 'cert' in got, look='cert')
    return d


def export_wizard(parent, cert, secret=None, saved=None):
    """secret: the key of a certificate that is in no store (a new recovery certificate): only the file with the key can be made, and it is read
    again before saved(path) is called"""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.serialization import pkcs7
    key = bkwizard.Whole()
    key.text('Private keys are password protected. If you want to export the private key with the certificate, you must type a password on a later page.',
             21, 44, 275)
    key.text('Do you want to export the private key with the certificate?', 21, 67, 275)
    yes = key.at(Gtk.RadioButton.new_with_mnemonic(None, '_Yes, export the private key'), 35, 82)
    no = key.first = key.at(radio(yes, 'N_o, do not export the private key'), 35, 97)
    no.set_active(True)
    if secret is not None:
        yes.set_active(True)
        no.set_sensitive(False)
        key.first = yes
    form = bkwizard.Whole()
    form.text('Select the format you want to use:', 21, 44, 200)
    der = form.at(Gtk.RadioButton.new_with_mnemonic(None, '_DER encoded binary X.509 (.CER)'), 33, 59)
    b64 = form.at(radio(der, 'Ba_se-64 encoded X.509 (.CER)'), 33, 74)
    p7b = form.at(radio(der, '_Cryptographic Message Syntax Standard - PKCS #7 Certificates (.P7B)'), 33, 88)
    form.at(tick('_Include all certificates in the certification path if possible'), 45, 101).set_sensitive(False)
    pfx = form.at(radio(der, '_Personal Information Exchange - PKCS #12 (.PFX)'), 33, 116)
    form.at(tick('Incl_ude all certificates in the certification path if possible'), 45, 129).set_sensitive(False)
    strong = form.at(tick('_Enable strong protection (requires IE 5.0, NT 4.0 SP4 or above)'), 45, 144)
    strong.set_active(True)
    strong.set_sensitive(False)
    form.at(tick('Delete the private _key if the export is successful'), 45, 159).set_sensitive(False)
    pw = bkwizard.Whole()
    p1, p2 = entry(True), entry(True)
    pw.first = p1
    pw.text('Type and confirm a password.', 21, 44, 275)
    pw.text('_Password:', 32, 59, 268, for_=p1)
    pw.at(p1, 32, 69, 161, 14)
    pw.text('_Confirm password:', 32, 88, 268, for_=p2)
    pw.at(p2, 32, 98, 161, 14)
    file = bkwizard.Whole()
    fe = file.first = entry()
    file.text('_File name:', 21, 44, 275, for_=fe)
    file.at(fe, 21, 54, 220, 14)

    def kind():
        return ('Personal Information Exchange (*.pfx)', '.pfx') if yes.get_active() else ('PKCS #7 Certificates (*.p7b)', '.p7b') if p7b.get_active() \
            else ('Base64 Encoded X.509 (*.cer)' if b64.get_active() else 'DER Encoded Binary X.509 (*.cer)', '.cer')

    def target():
        p = local(fe.get_text())
        p = p if p.startswith('/') else os.path.join(os.path.expanduser('~'), p)
        return p if os.path.splitext(p)[1] else p + kind()[1]

    def browse():
        label, ext = kind()
        p = choose(d, 'Save As', Gtk.FileChooserAction.SAVE, [(label, ['*' + ext])])
        if p:
            fe.set_text(shown_path(p if os.path.splitext(p)[1] else p + ext))
    file.at(w2kui.button('B_rowse...', browse), 246, 54)
    last = bkwizard.Whole()
    last.text('You have successfully completed the Certificate Export wizard.', 115, 37, 189)
    last.text('You have specified the following settings:', 115, 60, 189)
    store = summary(last, 87)

    def shown(i):
        if i == 2:
            for b in (der, b64, p7b):
                b.set_sensitive(no.get_active())
            pfx.set_sensitive(yes.get_active())
            if yes.get_active():
                pfx.set_active(True)
            elif pfx.get_active():
                der.set_active(True)
        if i == 5:
            store.clear()
            for a, b in (('File Name', shown_path(target())), ('Export Keys', 'Yes' if yes.get_active() else 'No'),
                         ('Include all certificates in the certification path', 'No'), ('File Format', kind()[0])):
                store.append([a, b])

    def check(i):
        if i == 3 and p1.get_text() != p2.get_text():
            w2kui.msgbox(d, 'The passwords do not match.  Make sure the passwords are the same.', OUT, 'error')
            return False
        if i == 3 and not p1.get_text():        # a key without any protection is never written to a file
            w2kui.msgbox(d, 'To maintain security, you must protect the private key by using a password.', OUT, 'error')
            return False
        if i == 4:
            if not fe.get_text().strip():
                w2kui.msgbox(d, 'Enter a file name.', OUT, 'error')
                return False
            if os.path.exists(target()):
                return w2kui.msgbox(d, '%s already exists. Do you want to replace it?' % shown_path(target()), OUT, 'warning', ('Yes', 'No'), 1) == 0
        return True

    def finish():
        try:
            path = target()
            if yes.get_active():
                owncerts.write_pfx(path, cert, p1.get_text(), secret)
                if secret is not None:
                    k, c, _n = owncerts.read_file(path, p1.get_text())
                    if c != cert or k.private_numbers() != secret.private_numbers():
                        raise owncerts.Refused('The export failed.')
            else:
                data = pkcs7.serialize_certificates([cert], serialization.Encoding.DER) if p7b.get_active() else cert.public_bytes(
                    serialization.Encoding.PEM if b64.get_active() else serialization.Encoding.DER)
                with open(path, 'wb') as f:
                    f.write(data)
            w2kui.msgbox(parent, 'The export was successful.', OUT, 'info')
            if saved is not None:
                saved(path)
        except owncerts.Refused as e:
            w2kui.msgbox(parent, str(e), OUT, 'error')
        except OSError as e:
            w2kui.msgbox(parent, 'The export failed.\n%s' % (e.strerror or e), OUT, 'error')
        finally:
            p1.set_text('')
            p2.set_text('')
    d = bkwizard.wizard(parent, OUT, [
        ('Welcome to the Certificate Export Wizard', '', welcome('a certificate store to your disk')),
        ('Export Private Key', 'You can choose to export the private key with the certificate.', key),
        ('Export File Format', 'Certificates can be exported in a variety of file formats.', form),
        ('Password', 'To maintain security, you must protect the private key by using a password.', pw),
        ('File to Export', 'Specify the name of the file you want to export', file),
        ('Completing the Certificate Export Wizard', '', last)], finish, check=check, shown=shown, skip=lambda i: i == 3 and no.get_active(), look='cert')
    return d
