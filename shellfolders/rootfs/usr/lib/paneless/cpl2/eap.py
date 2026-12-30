"""The 'Authentication' page of a connection's Properties (wzcdlg.dll dialog 16007 of Service Pack 4) and the windows behind its Properties
button: 'Smart Card or other Certificate Properties' and 'Select Certificate' (rastls.dll 1000, 1002) and 'Connect ...' with user name,
password and domain (wzcdlg.dll 117).  rastls/DIALOG_9000 is not on the CD: Protected EAP has no window there, so it is 1000 without the
two card lines, plus the choice of the inner method.

It writes the 802-1x setting of the NetworkManager profile.  A certificate comes from the user's own Personal store (owncerts.py); this
connection gets a copy of its own, ~/.config/paneless/netauth/UUID.p12, for the user alone and locked with a random password that only the
profile knows.  An authority chosen with Browse counts for this connection only: nothing here changes whom the computer trusts.
Greyed because nothing here does it: smart cards, 'Authenticate as computer', 'Authenticate as guest'.
"""
import glob
import os
import re
import sys
import warnings

import gi

import paneless_region as region
from cplbase import Gtk, GLib, DRY, fill, log, message, surface, SHADOW, WINDOW
from patterns import ask
from w2kdlg import DlgPage, dialog

gi.require_version('NM', '1.0')
from gi.repository import NM  # noqa: E402

sys.path.append('/usr/local/lib/paneless/admintools')

ENABLE, TYPE, PROPS, COMPUTER, GUEST = 15036, 15037, 15038, 15034, 15035
SMARTCARD, ONDISK, VALIDATE, BYNAME, NAME, ROOTTEXT, ROOT, OTHERUSER, METHOD, CONFIGURE = 1300, 1301, 1302, 1303, 1304, 1305, 1306, 1307, 1311, 1312
TYPES = (('md5', 'MD5-Challenge'), ('peap', 'Protected EAP (PEAP)'), ('tls', 'Smart Card or other Certificate'), ('ttls', 'Tunneled TLS (TTLS)'))
INNER = {'peap': (('mschapv2', 'Secured password (EAP-MSCHAP v2)'), ('gtc', 'Token card (EAP-GTC)')),
         'ttls': (('mschapv2', 'Secured password (MS-CHAP v2)'), ('eap:mschapv2', 'Secured password (EAP-MSCHAP v2)'),
                  ('mschap', 'Secured password (MS-CHAP)'), ('pap', 'Unencrypted password (PAP)'))}
ROOTS = '/usr/share/ca-certificates/mozilla'
KEPT = '*' * 12
TITLE = 'Authentication'


def bad(parent, text, kind=Gtk.MessageType.ERROR):
    message(parent, text, kind, TITLE)
    return False


def common_name(n):
    from cryptography.x509.oid import NameOID as O
    for o in (O.COMMON_NAME, O.ORGANIZATIONAL_UNIT_NAME, O.ORGANIZATION_NAME):
        a = n.get_attributes_for_oid(o)
        if a:
            return a[0].value
    return n.rfc4514_string()


def user_name(cert):
    """'User name on certificate': the principal name, the mail address, the name"""
    from cryptography import x509
    try:
        alt = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        for g in alt:
            if isinstance(g, x509.OtherName) and g.type_id.dotted_string == '1.3.6.1.4.1.311.20.2.3':
                return g.value[2:].decode('utf-8', 'replace')
        mail = alt.get_values_for_type(x509.RFC822Name)
        if mail:
            return mail[0]
    except (x509.ExtensionNotFound, ValueError):
        pass
    return common_name(cert.subject)


def authority(path):
    """The name of the certificate authority in a file, or None"""
    import certview
    try:
        with open(path, 'rb') as f:
            certs = certview.load(f.read(1 << 20))
    except (OSError, ValueError):
        return None
    return common_name(certs[0].subject) if certview.is_ca(certs[0]) else None


def roots():
    """[(file, name)] of the authorities this computer trusts"""
    from cryptography import x509
    out = []
    warnings.simplefilter('ignore')
    for p in glob.glob(ROOTS + '/*.crt'):
        try:
            with open(p, 'rb') as f:
                out.append((p, common_name(x509.load_pem_x509_certificate(f.read()).subject)))
        except (OSError, ValueError):
            pass
    return sorted(out, key=lambda r: r[1].lower())


def folder():
    d = os.path.join(GLib.get_user_config_dir(), 'paneless', 'netauth')
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(d, 0o700)
    return d


class Auth:
    """What the 802-1x setting says, in the words of these windows"""

    def __init__(self, s=None):
        self.on = s is not None
        self.eap, self.inner, self.identity, self.password = 'tls', 'mschapv2', '', None       # password None: as it is stored
        self.validate, self.server, self.ca, self.key, self.cert = True, '', '', '', None      # cert: newly chosen, not yet written
        self.stored = False
        if s is None:
            return
        self.eap = s.get_eap_method(0) if s.get_num_eap_methods() else 'peap'
        self.identity = s.get_identity() or ''
        self.stored = self.eap != 'tls' and bool(self.identity)
        a = s.props.phase2_autheap
        self.inner = 'eap:' + a if a and self.eap == 'ttls' else a or s.props.phase2_auth or 'mschapv2'
        self.server = s.props.domain_suffix_match or ''
        if s.get_ca_cert_scheme() == NM.Setting8021xCKScheme.PATH:
            self.ca = s.get_ca_cert_path() or ''
        self.validate = bool(self.ca or s.props.system_ca_certs or s.get_ca_cert_scheme() == NM.Setting8021xCKScheme.BLOB)
        if s.get_private_key_scheme() == NM.Setting8021xCKScheme.PATH:
            self.key = s.get_private_key_path() or ''

    def missing(self):
        """What is still needed, as a sentence, or None"""
        if self.eap == 'tls' and not (self.key or self.cert):
            return 'Select the certificate that you want to use for this connection. Click Properties, and then click OK.'
        if self.eap != 'tls' and not (self.identity and (self.password or self.stored)):
            return 'Type the user name and password for this connection. Click Properties%s.' % ('' if self.eap == 'md5' else ', and then click Configure')
        return None

    def write(self, old, uuid):
        """A new 802-1x setting; settings these windows do not show stay as they are"""
        same = old is not None and old.get_num_eap_methods() and old.get_eap_method(0) == self.eap
        s = old.duplicate() if same else NM.Setting8021x.new()
        P, F = NM.Setting8021xCKScheme.PATH, NM.Setting8021xCKFormat.UNKNOWN
        if not same:
            s.add_eap_method(self.eap)
        s.props.identity = self.identity or None
        if self.eap in INNER:
            eap = self.inner.startswith('eap:')
            s.props.phase2_autheap = self.inner[4:] if eap else None
            s.props.phase2_auth = None if eap else self.inner
        if self.eap != 'tls' and self.password is not None:
            s.props.password = self.password
            s.props.password_flags = NM.SettingSecretFlags.NONE
        if self.eap != 'md5':
            s.props.system_ca_certs = self.validate and not self.ca
            if not self.validate or not self.ca:
                s.props.ca_cert = None
            elif s.get_ca_cert_scheme() != P or s.get_ca_cert_path() != self.ca:
                if not self.ca.startswith(ROOTS):                # a file of the user's own may be moved or deleted
                    copy = os.path.join(folder(), uuid + '.cer')
                    if self.ca != copy:                          # saved before: it would be emptied while it is read
                        with open(self.ca, 'rb') as f, open(copy + '.new', 'wb') as out:
                            out.write(f.read())
                        os.replace(copy + '.new', copy)
                    self.ca = copy
                s.set_ca_cert(self.ca, P, F)
            s.props.domain_suffix_match = self.server if self.validate and self.server else None
        if self.cert is not None:
            import owncerts
            path, pw = os.path.join(folder(), uuid + '.p12'), os.urandom(24).hex()
            owncerts.write_pfx(path, self.cert, pw)
            s.set_private_key(path, pw, P, F)
            s.set_client_cert(path, P, F)
            s.props.private_key_password_flags = NM.SettingSecretFlags.NONE
        return s


# ----------------------------------------------------------------------------- windows
def logon(parent, name, a):
    """'Connect ...': user name, password, domain; True = OK"""
    def picture(_c):
        w, art = Gtk.DrawingArea(), surface('rasdlg-100')            # wzcdlg.dll has the same picture

        def draw(_w, cr):
            fill(cr, 0, 0, 321, 138, WINDOW)
            fill(cr, 0, 0, 320, 137, SHADOW)
            cr.set_source_surface(art, 1, 1)
            cr.rectangle(1, 1, 319, 136)
            cr.fill()
        w.connect('draw', draw)
        return w
    d = dialog(parent, 'wzcdlg', '117', custom={1100: picture})
    d.set_title(d.page.title.replace('%1', name))
    if parent is None:
        d.set_position(Gtk.WindowPosition.CENTER)
        d.set_icon_name('paneless-conn-lan')
    p = d.page
    p.move_ctrl(1100, w=321, h=138)
    dom, _s, user = a.identity.rpartition('\\')
    p.text(1104, user)
    p.text(1102, dom)
    if a.password is not None:
        p.text(1103, a.password)
    elif a.stored:
        p.text(1103, KEPT)
    p.w[1103].set_input_purpose(Gtk.InputPurpose.PASSWORD)
    for i in (1104, 1103, 1102):
        p.w[i].set_activates_default(True)
    p.click(1590, lambda: d.response(Gtk.ResponseType.OK))
    p.click(1591, lambda: d.response(Gtk.ResponseType.CANCEL))
    p.w[1590].set_can_default(True)
    d.set_default(p.w[1590])
    d.show_all()
    p.w[1103 if user else 1104].grab_focus()
    ok = False
    while d.run() == Gtk.ResponseType.OK:
        user, dom, pw = p.text(1104).strip(), p.text(1102).strip(), p.w[1103].get_text()
        if not user or not pw:
            message(d, 'Type your user name and password.', Gtk.MessageType.ERROR, d.get_title())
            continue
        a.identity = dom + '\\' + user if dom else user
        if not (a.stored and pw == KEPT):
            a.password = pw
        ok = True
        break
    d.destroy()
    return ok


class Server:
    """The part both EAP windows share: which server to believe"""

    def __init__(self, d, a):
        self.d, self.p, self.a, self.own = d, d.page, a, ''
        self.list = roots()
        p = self.p
        self.fill(a.ca)
        p.check(VALIDATE, a.validate)
        p.check(BYNAME, bool(a.server) or not a.ca)
        p.text(NAME, a.server)
        for i in (VALIDATE, BYNAME):
            p.on(i, 'toggled', lambda *_: self.grey())
        p.on(ROOT, 'changed', self.browse)
        self.grey()

    def fill(self, ca):
        rows = [('any', 'Any trusted root certification authority')] + self.list
        if ca and ca not in dict(self.list):
            self.own = ca
        if self.own:
            rows.insert(1, (self.own, authority(self.own) or os.path.basename(self.own)))
        self.last = ca or 'any'
        self.busy = True
        self.p.combo(ROOT, rows + [('browse', 'Browse...')], self.last)
        self.busy = False

    def grey(self):
        p, on = self.p, self.p.check(VALIDATE)
        for i in (BYNAME, ROOTTEXT, ROOT):
            p.sensitive(i, on)
        p.sensitive(NAME, on and p.check(BYNAME))

    def browse(self, cb):
        if self.busy:
            return
        if cb.get_active_id() != 'browse':
            self.last = cb.get_active_id()
            return
        GLib.idle_add(self.choose)

    def choose(self):
        d = Gtk.FileChooserDialog(title='Browse', transient_for=self.d, action=Gtk.FileChooserAction.OPEN)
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
        if path and authority(path) is None:
            bad(self.d, 'This file does not contain the certificate of a certification authority.')
            path = ''
        self.fill(path or ('' if self.last == 'any' else self.last))
        return False

    def take(self):
        """Into the settings; False: something is missing and the window stays"""
        p, a = self.p, self.a
        name = p.text(NAME).strip() if p.check(BYNAME) else ''
        ca = '' if self.last == 'any' else self.last
        if p.check(VALIDATE):
            if p.check(BYNAME) and not re.fullmatch(r'[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+', name):
                p.w[NAME].grab_focus()
                return bad(self.d, 'Type the name of the authentication server, for example radius.example.com. The people who run the network can tell you.')
            if not name and (not ca or ca != self.own):           # a public authority vouches for everybody: without a name anybody would do
                return bad(self.d, 'Type the end of the server name, or select the certification authority of your own organization. Without it, Windows '
                                   'cannot know that it is talking to the right server.')
        elif a.eap != 'tls' and not ask(self.d, 'Without a check of the server certificate, somebody else can pretend to be this network and read your '
                                        'password.\n\nDo you want to continue?', TITLE, no=True):
            return False
        a.validate, a.server, a.ca = p.check(VALIDATE), name, ca
        return True


def tunnel(parent, name, a):
    """Protected EAP (and Tunneled TLS)"""
    d = dialog(parent, 'rastls', '9000')
    p = d.page
    if a.eap == 'ttls':
        d.set_title('Tunneled TLS Properties')
    s = Server(d, a)
    p.combo(METHOD, list(INNER[a.eap]), a.inner)
    p.click(CONFIGURE, lambda: logon(d, name, a))
    d.show_all()
    ok = False
    while not ok and d.run() == Gtk.ResponseType.OK:
        a.inner = p.w[METHOD].get_active_id() or 'mschapv2'
        if not s.take():
            continue
        ok = not a.missing() or logon(d, name, a)
    d.destroy()
    return ok


def first_logon(parent, name):
    """Connect for a network that was never used: who, then which server to believe -> Auth or None"""
    a = Auth()
    a.on, a.eap = True, 'peap'
    return a if logon(parent, name, a) and tunnel(parent, name, a) else None


def relogon(uuid):
    """paneless-cpl2 wlanlogon UUID: a click on the balloon 'Click here to enter your user name and password ...'"""
    client = NM.Client.new(None)
    con = client.get_connection_by_uuid(uuid)
    s = con.get_setting_802_1x() if con is not None else None
    if s is None:
        return
    a = Auth(s)
    a.stored = False                                             # it was refused: type it again
    if not logon(None, con.get_id(), a):
        return
    new = a.write(s, uuid)
    con.remove_setting(NM.Setting8021x)
    con.add_setting(new)
    err = wait(lambda cb: con.commit_changes_async(True, None, cb), 'commit_changes_finish') \
        or wait(lambda cb: client.activate_connection_async(con, None, None, None, cb), 'activate_connection_finish')
    if err:
        bad(None, err)


def wait(start, finish):
    """'' or the error; windows stay alive meanwhile"""
    out, loop = [], GLib.MainLoop()

    def done(o, res, *_):
        try:
            getattr(o, finish)(res)
            out.append('')
        except GLib.Error as e:
            out.append(e.message)
        loop.quit()
    start(done)
    loop.run()
    return out[0]


def select_certificate(parent, a, ask_name):
    """True = one was chosen"""
    import owncerts
    try:
        own = owncerts.certs()
    except owncerts.Refused as e:
        return bad(parent, str(e))
    if not own:
        return bad(parent, 'Windows was unable to find a certificate to log you on to the network.\n\nTo add one, double-click Certificates in '
                           'Administrative Tools, right-click Personal, and import the file that you were given.')
    d = dialog(parent, 'rastls', '1002')
    p = d.page
    p.combo(1401, [(str(i), user_name(c)) for i, c in enumerate(own)])
    if not ask_name:
        p.hide(1408)
        p.hide(1409)

    def shown(*_):
        c = own[max(0, p.w[1401].get_active())]
        p.text(1403, '<None>')
        p.text(1405, common_name(c.issuer))
        t = c.not_valid_after_utc.astimezone()
        p.text(1407, region.stamp(t, True))
        p.text(1409, user_name(c))
    p.on(1401, 'changed', shown)
    p.w[1401].set_active(0)
    for i in (1403, 1405, 1407):
        p.w[i].set_can_focus(False)
    d.show_all()
    ok = d.run() == Gtk.ResponseType.OK
    if ok:
        a.cert = own[p.w[1401].get_active()]
        a.identity = p.text(1409).strip() or user_name(a.cert)
    d.destroy()
    return ok


def certificate(parent, _name, a):
    d = dialog(parent, 'rastls', '1000')
    p = d.page
    p.sensitive(SMARTCARD, False)
    p.check(ONDISK, True)
    s = Server(d, a)
    d.show_all()
    ok = False
    while not ok and d.run() == Gtk.ResponseType.OK:
        if not s.take():
            continue
        other = p.check(OTHERUSER)
        ok = bool(a.key or a.cert) and not other or select_certificate(d, a, other)
    d.destroy()
    return ok


# ----------------------------------------------------------------------------- the page
class Page(DlgPage):
    def __init__(self, name, wifi, changed, uuid='', ssid=None):
        super().__init__('wzcdlg', '16007')
        self.name, self.wifi, self.changed, self.touched = name, wifi, changed, False
        self.client = NM.Client.new(None)
        self.con = self.client.get_connection_by_uuid(uuid) if uuid else None
        self.new = None
        if self.con is None and ssid:                            # a network that was never used: the profile is made when OK is clicked
            self.new = new_profile(ssid)
        self.a = Auth(self.con.get_setting_802_1x() if self.con is not None else None)
        if self.new is not None:
            self.a.on, self.a.eap = True, 'peap'
        self.fixed = wifi                                        # a wireless network says itself whether it wants this
        self.check(ENABLE, self.a.on)
        types = [t for t in TYPES if not (wifi and t[0] == 'md5') and (t[0] != 'ttls' or wifi or self.a.eap == 'ttls')]
        if self.a.eap not in dict(types):
            types.append((self.a.eap, self.a.eap.upper()))
        self.combo(TYPE, types, self.a.eap)
        self.on(ENABLE, 'toggled', self.edit)
        self.on(TYPE, 'changed', self.edit)
        self.click(PROPS, self.properties)
        self.grey()

    def grey(self):
        on = self.a.on
        self.sensitive(ENABLE, not self.fixed and self.con is not None)
        for i in (15033, TYPE):
            self.sensitive(i, on)
        self.sensitive(PROPS, on and self.a.eap in dict(TYPES))
        for i in (COMPUTER, GUEST):
            self.sensitive(i, False)

    def edit(self, *_):
        a = self.a
        a.on = self.check(ENABLE)
        t = self.w[TYPE].get_active_id()
        if t and t != a.eap:
            a.eap, a.inner = t, 'mschapv2'
        self.touched = True
        self.grey()
        self.changed()

    def properties(self):
        import copy
        a = copy.copy(self.a)
        if {'tls': certificate, 'md5': logon}.get(a.eap, tunnel)(self.get_toplevel(), self.name, a):
            self.a, self.touched = a, True
            self.changed()

    def apply(self):
        """False: the window stays open"""
        if not self.touched and self.new is None:
            return True
        a, top = self.a, self.get_toplevel()
        if a.on and a.missing():
            return bad(top, a.missing())
        if DRY:
            log('would write 802-1x %s for %s' % (a.eap, self.name))
            return True
        target = self.new or self.con
        try:
            old = target.get_setting_802_1x()
            s = a.write(old, target.get_uuid()) if a.on else None
        except OSError as e:
            return bad(top, e.strerror)
        except GLib.Error as e:                                  # NetworkManager's word on the certificate
            log(e.message)
            return bad(top, 'The certificate file for this connection is missing or cannot be read. Click Properties, and then select the certificate again.')
        except Exception as e:
            if type(e).__name__ != 'Refused':                    # owncerts: a sentence for the user
                raise
            return bad(top, str(e))
        if old is not None:
            target.remove_setting(NM.Setting8021x)
        if s is not None:
            target.add_setting(s)
        err = self.wait(lambda cb: self.client.add_connection_async(target, True, None, cb), 'add_connection_finish') if self.new is not None \
            else self.wait(lambda cb: target.commit_changes_async(True, None, cb), 'commit_changes_finish')
        if err:
            return bad(top, err)
        if self.new is None:
            for c in self.client.get_active_connections():       # in use now: log on again with the new settings
                if c.get_uuid() == target.get_uuid():
                    self.wait(lambda cb: self.client.activate_connection_async(target, None, None, None, cb), 'activate_connection_finish')
        self.new, self.touched = None, False
        a.password, a.cert, a.stored = None, None, a.eap != 'tls'
        return True

    def wait(self, start, finish):
        top = self.get_toplevel()
        top.set_sensitive(False)
        err = wait(start, finish)
        top.set_sensitive(True)
        return err


def new_profile(ssid):
    con = NM.SimpleConnection.new()
    c = NM.SettingConnection.new()
    c.props.id, c.props.uuid, c.props.type = NM.utils_ssid_to_utf8(ssid), NM.utils_uuid_generate(), '802-11-wireless'
    w = NM.SettingWireless.new()
    w.props.ssid, w.props.mode = GLib.Bytes.new(ssid), 'infrastructure'
    k = NM.SettingWirelessSecurity.new()
    k.props.key_mgmt = 'wpa-eap'
    for s in (c, w, k):
        con.add_setting(s)
    return con


def page(kind, name, changed, uuid='', ssid=None):
    """The page, or None. Service Pack 4 shows it while the Wireless Configuration service runs: here that is a computer with a wireless
    adapter. A cable connection that uses it already has it everywhere."""
    p = Page(name, kind == 'wifi', changed, uuid, ssid)
    if p.con is None and p.new is None:
        return None
    if kind != 'wifi' and not p.a.on and not any(d.get_device_type() == NM.DeviceType.WIFI for d in p.client.get_devices()):
        return None
    return p
