"""Encrypting File System: the windows around the keys.

  setup     before the first file is encrypted: explains what is lost with a forgotten password, saves the recovery certificate (Certificate Export
            Wizard) and only then makes the user's key.  Exit code 0 = there is a key now
  unlock    the key is closed: the logon password, or after a change by an administrator the old one or a recovery certificate
  logon     at logon: tidies up; is the key closed, then unlock
  new-key   CIPHER /K
  recover   a recovery agent opens the encrypted files of the other users with a certificate that has its key

Passwords and keys go to paneless-efs-helper and fscrypt through a pipe; the key of a new recovery certificate is never written unprotected."""
import datetime
import json
import os
import pwd
import subprocess
import sys

import gi

gi.require_version('PangoCairo', '1.0')
gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

sys.path[:0] = ['/usr/local/lib/paneless/admintools']
sys.path += ['/usr/lib/paneless', '/usr/lib/paneless/cpl2', '/usr/lib/paneless-explorer']
import certwiz  # noqa: E402
import efs  # noqa: E402
import owncerts  # noqa: E402
import w2kui  # noqa: E402

TITLE = 'Encrypting File System'
HELPER = '/usr/local/libexec/paneless-efs-helper'
FIRST = ('Files that you encrypt can be opened only with your logon password.\n\nIf you forget your password, or if an administrator sets a new one, '
         'only a recovery certificate can open the files again. Without the certificate and its password the files are lost, and nobody can restore '
         'them.\n\nThe recovery certificate of this computer must be saved before the first file is encrypted. Save it on a floppy disk or on another '
         'removable disk, and keep the disk in a safe place.\n\nTo save the certificate now, click OK.')
NEXT = ('Files that you encrypt can be opened only with your logon password.\n\nIf you forget your password, or if an administrator sets a new one, '
        'only the recovery agent of this computer can open the files again:\n\n%s\n\nTo go on, click OK.')
SAME = ('The certificate has been saved on the hard disk of this computer. If the disk fails, or if the computer is lost, the certificate '
        'is lost, too.\n\nCopy the file to a removable disk, and keep the disk in a safe place.')
NO_PASSWORD = 'Your account has no password. To encrypt files, first set a password in Users and Passwords in Control Panel.'
parent = None


def say(text, kind='error', buttons=('OK',), default=0):
    return w2kui.msgbox(parent, text, TITLE, kind, buttons, default)


def helper(what):
    """-> exit code; 126 and 127: the password question was closed"""
    p = subprocess.run(['pkexec', '--disable-internal-agent', HELPER], input=json.dumps(what), capture_output=True, text=True)
    if p.returncode not in (0, 4, 126, 127):
        GLib.idle_add(lambda: say(p.stderr.strip()[-300:] or 'The encryption could not be set up.') and False)
    return p.returncode


def me():
    return pwd.getpwuid(os.getuid())


def agent_names():
    from cryptography import x509
    out = []
    for pem in efs.config().get('agents', []):
        c = x509.load_pem_x509_certificate(pem.encode())
        out.append('%s (%s)' % (name_of(c), c.not_valid_after_utc.astimezone().strftime('%-m/%-d/%Y')))
    return out


def name_of(cert):
    from cryptography.x509.oid import NameOID
    n = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    return n[0].value if n else 'Certificate'


def recovery_certificate():
    """as Windows 2000 makes one for the first administrator who logs on: self-signed, for file recovery, 100 years"""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID as N
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    who = x509.Name([x509.NameAttribute(N.COMMON_NAME, 'Administrator'), x509.NameAttribute(N.LOCALITY_NAME, 'EFS'),
                     x509.NameAttribute(N.ORGANIZATIONAL_UNIT_NAME, 'EFS File Encryption Certificate')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = x509.CertificateBuilder().subject_name(who).issuer_name(who).public_key(key.public_key()).serial_number(x509.random_serial_number()) \
        .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=36500)) \
        .add_extension(x509.ExtendedKeyUsage([x509.ObjectIdentifier('1.3.6.1.4.1.311.10.3.4.1')]), False) \
        .add_extension(x509.BasicConstraints(False, None), False).sign(key, hashes.SHA256())
    return key, cert


def save_certificate():
    """-> the certificate as PEM once its file is safely written, or None"""
    from cryptography.hazmat.primitives import serialization
    key, cert = recovery_certificate()
    done = []
    d = certwiz.export_wizard(parent, cert, key, done.append)
    if parent is None:
        d.set_position(Gtk.WindowPosition.CENTER)
    d.connect('destroy', lambda *_: Gtk.main_quit())
    Gtk.main()
    if not done:
        return None
    try:
        if os.stat(done[0]).st_dev == os.stat('/').st_dev:
            say(SAME, 'warning')
    except OSError:
        return None
    return cert.public_bytes(serialization.Encoding.PEM).decode()


def box(number):
    import cplbase
    import w2kdlg
    prov = Gtk.CssProvider()
    prov.load_from_data(cplbase.cpl.CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    d = w2kdlg.dialog(parent, 'efs', str(number))
    d.get_style_context().add_class('paneless-no-letter-keys')
    d.page.icon(13057, 'shell32-174-32')
    if parent is None:
        d.set_position(Gtk.WindowPosition.CENTER)
    return d


def busy(d, work, *a):
    """work(*a) in a thread: making a key out of a password takes seconds, on purpose; the window waits with the hourglass"""
    import threading
    got, loop = [], GLib.MainLoop()

    def go():
        try:
            got.append(work(*a))
        except Exception as e:                                           # noqa: BLE001: goes on in the caller
            got.append(e)
        GLib.idle_add(loop.quit)
    d.set_sensitive(False)
    w = d.get_window()
    w and w.set_cursor(Gdk.Cursor.new_from_name(d.get_display(), 'wait'))
    threading.Thread(target=go, daemon=True).start()
    loop.run()
    d.set_sensitive(True)
    w and w.set_cursor(None)
    if isinstance(got[0], Exception):
        raise got[0]
    return got[0]


def password(then, text=None):
    """asks for the logon password until then(password) says True or the user gives up"""
    d = box(100)
    p = d.page
    if text:
        p.text(101, text)
    p.text(102, me().pw_name)
    e = p.w[103]
    e.set_activates_default(True)
    d.show_all()
    e.grab_focus()
    good = False
    while not good and d.run() == Gtk.ResponseType.OK:
        r = busy(d, then, e.get_text())
        if r is None:
            break
        if r == 'again':                                                 # the administrator's question was closed: this one stays
            e.grab_focus()                                               # the text is selected: typing replaces it
            continue
        good = r
        if not good:
            w2kui.msgbox(d, 'The password you typed is not correct. Type it again. Letters in passwords must be typed using the correct case.', TITLE, 'error')
            e.set_text('')
            e.grab_focus()
    e.set_text('')
    d.destroy()
    return good


def has_password():
    p = subprocess.run(['passwd', '--status'], capture_output=True, text=True, env=dict(os.environ, LC_ALL='C'))
    return p.stdout.split()[1:2] != ['NP']


def setup():
    if efs.account().get('policies'):
        return unlock()
    if not efs.disk_ok('/'):
        say(efs.WORDS[6004])
        return False
    if not has_password():
        say(NO_PASSWORD)
        return False
    r = {'do': 'enroll'}
    if efs.config().get('agents'):
        if say(NEXT % '\n'.join(agent_names()), 'warning', ('OK', 'Cancel')) != 0:
            return False
    elif efs.config():                                                   # the list was emptied in Local Security Policy: as in Windows 2000 nobody encrypts then
        say(efs.WORDS[6003])
        return False
    else:
        if say(FIRST, 'warning', ('OK', 'Cancel')) != 0:
            return False
        r['agent'] = save_certificate()
        if not r['agent']:
            return False

    def then(pw):
        if not pw or not logon_password(pw):
            return False
        c = helper(dict(r, password=pw))
        return False if c == 4 else True if c == 0 else 'again' if c in (126, 127) else None
    good = bool(password(then, 'Your encrypted files are opened with your logon password. Type it to make your encryption key.'))
    if not good and r.get('agent'):
        say('The encryption was not set up, and no files were encrypted.\n\nThe certificate file that you have just saved is not in use. Delete it: the '
            'next time a new certificate is made and must be saved.', 'info')
    return good


def new_key():
    if not efs.account().get('policies'):
        return setup()

    def then(pw):
        if not pw or not logon_password(pw):
            return False
        c = helper({'do': 'new-key', 'password': pw})
        return False if c == 4 else True if c == 0 else 'again' if c in (126, 127) else None
    return bool(password(then, 'A new encryption key is made for you. It is opened with your logon password. Type the password to go on.'))


# ---- the key is closed
def closed():
    return [i for i in efs.account().get('policies', []) if not efs.key_open(i)]


def try_password(pw):
    """opens the keys with this password; True or False"""
    a = efs.account()
    for i in closed():
        subprocess.run(['fscrypt', 'unlock', efs.anchor(i), '--unlock-with=/:' + a['login'], '--quiet'], input=pw + '\n', capture_output=True, text=True)
    return not closed()


def logon_password(pw):
    """is it the password of this account now?  unix_chkpwd, the way screen savers ask"""
    p = subprocess.run(['/usr/sbin/unix_chkpwd', me().pw_name, 'nullok'], input=pw.encode() + b'\0', capture_output=True)
    return p.returncode == 0


def rewrap(old, new):
    """the key's own password: the old one goes, the new one comes.  fscrypt itself writes the new file complete or not at all"""
    p = subprocess.run(['fscrypt', 'metadata', 'change-passphrase', '--protector=/:' + efs.account()['login'], '--quiet'],
                       input=old + '\n' + new + '\n', capture_output=True, text=True)
    return p.returncode == 0


def recovery_keys(path, pw):
    """{policy: key as hex} with the recovery certificate in this file, or owncerts.Refused / PermissionError"""
    from cryptography.hazmat.primitives import serialization
    key, cert, _n = owncerts.read_file(path, pw)
    return opened([(key, cert)], efs.account().get('policies', []), serialization)


def opened(pairs, policies, serialization):
    out = {}
    for pol in policies:
        for f in (os.path.join(efs.work(), 'recovery-%s.p7m' % pol), os.path.join(efs.BASE, 'recovery', pol + '.p7m')):
            for key, cert in pairs:
                if pol in out or not os.path.exists(f):
                    continue
                pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
                fd = os.memfd_create('key')                              # openssl reads it from memory, not from a disk
                os.write(fd, pem + cert.public_bytes(serialization.Encoding.PEM))
                p = subprocess.run(['openssl', 'cms', '-decrypt', '-binary', '-inform', 'DER', '-in', f, '-inkey', '/proc/self/fd/%d' % fd,
                                    '-recip', '/proc/self/fd/%d' % fd], capture_output=True, pass_fds=(fd,))
                os.close(fd)
                if p.returncode == 0 and len(p.stdout) == 32:
                    out[pol] = p.stdout.hex()
    return out


def unlock():
    if not closed():
        return True
    if not os.path.exists('/usr/bin/fscrypt'):
        return False
    if not password(lambda pw: None if not pw else 1 if try_password(pw) else 2 if logon_password(pw) else False):
        return False
    if not closed():
        return True
    return stale()


def stale():
    """the logon password is right and does not open the key: an administrator has set it"""
    d = box(101)
    p = d.page
    p.w[111].join_group(p.w[110])
    p.check(110, True)

    def look(*_):
        old = p.check(110)
        p.sensitive(104, old)
        for n in (105, 106, 107):
            p.sensitive(n, not old)
    p.w[110].connect('toggled', look)
    look()

    def browse():
        f = certwiz.choose(d, 'Open', Gtk.FileChooserAction.OPEN, [('Personal Information Exchange (*.pfx;*.p12)', ['*.pfx', '*.p12', '*.PFX', '*.P12'])])
        if f:
            p.text(105, certwiz.shown_path(f))
    p.click(106, browse)
    d.show_all()
    p.w[103].grab_focus()
    good = False
    while not good and d.run() == Gtk.ResponseType.OK:
        new = p.text(103)
        why = 'The password you typed is not correct. Type it again. Letters in passwords must be typed using the correct case.'
        if not new or not logon_password(new):
            p.w[103].grab_focus()
        elif p.check(110):
            old = p.text(104)
            good = bool(old) and busy(d, lambda: try_password(old) and rewrap(old, new))
            p.w[104].grab_focus()
        else:
            try:
                keys = recovery_keys(certwiz.local(p.text(105)), p.text(107))
                if set(keys) != set(efs.account()['policies']):
                    why = 'The certificate in this file is not a recovery certificate for your files.'
                else:
                    c = busy(d, helper, {'do': 'relink', 'policies': keys, 'password': new})
                    if c in (126, 127):
                        continue
                    good, why = c == 0, ''
            except (owncerts.Refused, PermissionError) as e:
                why = str(e)
        if not good and why:
            w2kui.msgbox(d, why, TITLE, 'error')
    for n in (103, 104, 107):
        p.w[n].set_text('')
    d.destroy()
    return good


def recover():
    """the certificates with a key in the Personal store of who asks open what they can"""
    from cryptography.hazmat.primitives import serialization
    pairs = []
    for c in owncerts.certs():
        try:
            pairs.append((owncerts.private_key(c), c))
        except owncerts.Refused:
            pass
    pols = [n[:-4] for n in os.listdir(os.path.join(efs.BASE, 'recovery')) if n.endswith('.p7m') and not efs.key_open(n[:-4])]
    keys = opened(pairs, pols, serialization)
    if not keys:
        return False
    return all([helper({'do': 'recover', 'policy': p, 'key': k}) == 0 for p, k in keys.items()])


def main(a):
    global parent
    if '--parent' in a:
        i = a.index('--parent')
        xid = int(a[i + 1])
        del a[i:i + 2]
        gi.require_version('GdkX11', '3.0')
        from gi.repository import GdkX11
        w2kui.init_css()
        owner = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), xid)
        if owner is not None:                                            # every window of ours belongs to the one that called
            def over(w, _p):
                if isinstance(w, Gtk.Window) and w.get_transient_for() is None and w.get_window():
                    w.get_window().set_transient_for(owner)
            from gi.repository import GObject
            GObject.add_emission_hook(Gtk.Widget, 'realize', lambda w, *_a: over(w, None) or True)
    else:
        w2kui.init_css()
    do = a[0] if a else ''
    if do == 'logon':
        subprocess.run(['/usr/bin/python3', '-I', efs.__file__, 'logon'])
        return 0 if not closed() or unlock() else 3
    f = {'setup': setup, 'unlock': unlock, 'new-key': new_key, 'recover': recover}.get(do)
    return 2 if f is None else 0 if f() else 3                            # 3: given up by the user, or he has read why


if __name__ == '__main__':
    GLib.set_prgname('paneless-efs')
    sys.exit(main(sys.argv[1:]))
