"""Incoming Connections: the pages of the Network Connection wizard ("Accept incoming connections") and the Properties of the icon it makes
(rasdlg.dll dialogs 7050, 7052, 7049, 7051 and 7010, 7042, 7035, 7016, 7000, 7005).

  paneless-cpl2 netprops incoming

What is set here goes through paneless-ras-helper, which asks for the password every time; the service behind it runs only while the icon exists.
Callers come in by L2TP inside IPSec.  PPTP is not offered: Ubuntu has no server for it, and its encryption can be broken by anybody who listens.
Greyed because nothing here does it: telephone lines and direct cables (devices, multilink, callback: pppd cannot call back), "directly connected
devices", IPX.  "IPSec Settings..." is new: Windows 2000 took the computer certificate, or a key from its IP Security Policies.

The password of a user who may connect is asked for once: MS-CHAP v2 is checked with a hash of it that the system does not have (rascore.py)."""
import ipaddress
import os
import pwd

from checklist import CheckList
from connprops import CLIENT, SERVER, TCPIP
from cplbase import Gtk, GLib, Sheet, message, sunken
from printerprops import QSheet, wait
from w2kdlg import DlgPage, S, add_page, dialog, fit_sheet, mx, my
import ipsecset
import rasconf
import users

T = lambda n, d='': S('rasdlg', n, d)
DEVICES, MULTILINK, DEVPROPS, VPN, TRAY = 7011, 7012, 7013, 7014, 7015
USERS, NEW, DELETE, USERPROPS, SECURE, DIRECT = 7043, 7044, 7045, 7046, 7048, 7049
COMPS, INSTALL, UNINSTALL, COMPPROPS, WHAT = 7036, 7037, 7038, 7039, 7040
ALLOW, REFUSE = 7053, 7054
FROM, TO, TOTAL, ACCESS, AUTO, RANGE, OWN = 7018, 7021, 7024, 7017, 7019, 7020, 7022
NO_CALLBACK, CALLBACK = 7009, (7006, 7007, 7008, 7009)
PICTURE = 'netplwiz-108-16'
KEYBUTTON = '_IPSec Settings...'


def warn(parent, text, title=7308, kind=Gtk.MessageType.WARNING):
    message(parent, text, kind, title=T(title, 'Incoming Connections') if isinstance(title, int) else title)
    return False


class Model:
    """what the windows change, before anything is saved"""

    def __init__(self):
        c = rasconf.config()
        self.new = c is None
        c = c or {}
        self.name, self.vpn, self.protect, self.tray = c.get('name', rasconf.NAME), c.get('vpn', True), c.get('protect', True), c.get('tray', True)
        self.users = set(c.get('users', []))
        self.known = set(self.users)
        self.tcpip = dict({'access': True, 'auto': True, 'own': False}, **c.get('tcpip', {}))
        self.trust = ipsecset.Choice(c.get('auth', ''), c.get('subject', ''))
        self.passwords = {}

    def request(self):
        r = {'do': 'set', 'name': self.name, 'vpn': self.vpn, 'users': sorted(self.users), 'protect': self.protect, 'tray': self.tray,
             'tcpip': self.tcpip, 'passwords': {u: p for u, p in self.passwords.items() if u in self.users}}
        if self.trust.new:
            r.update({'key': self.trust.key} if self.trust.mode == 'psk' else self.trust.pem())
        return r

    def commit(self, win):
        """True: done. Otherwise the window stays with everything typed; a closed password question says nothing"""
        there = {p.pw_name for p in pwd.getpwall()}
        self.users &= there
        if self.vpn and not self.trust.mode:
            t = ipsecset.ask(win, self.trust)
            if t is None:
                return False
            self.trust = t
        ask = sorted(u for u in self.users - self.known if u not in self.passwords)
        while True:
            for u in ask:
                if not ask_password(win, self, u):
                    return False
            got = wait(win, lambda: rasconf.helper(self.request()))
            rc, out = got if isinstance(got, tuple) else (1, got)
            if rc in (126, 127):
                return False
            if rc == 3 and str(out).startswith('WRONG '):
                u = out.split()[1]
                self.passwords.pop(u, None)
                warn(win, "The password you typed for '%s' is not the logon password of this user." % u)
                ask = [u]
                continue
            if rc:
                return warn(win, out or T(7348), 7306, Gtk.MessageType.ERROR)
            ask = out.get('missing', [])
            if not ask:
                break
        self.known, self.new, self.trust.new, self.passwords = set(self.users), False, False, {}
        return True


def framed(view):
    """a list in its sunken frame; the letter of the label in front of it goes to the list"""
    sw = sunken(view)
    sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    sw._w2k_letter = True
    sw.connect('mnemonic-activate', lambda *_: (view.grab_focus(), True)[1])
    return sw


# ------------------------------------------------------------------------------------------ users
def user_fields(g, model, name):
    """General page of a user: his names are changed in Users and Passwords; the password is the one he logs on with"""
    p = pwd.getpwnam(name)
    g.text(7001, name)
    g.text(7002, p.pw_gecos.split(',')[0])
    for i in (7001, 7002):
        g.sensitive(i, False)
    for i in (7003, 7004):
        g.w[i].set_input_purpose(Gtk.InputPurpose.PASSWORD)
        g.w[i].set_activates_default(True)
        g.text(i, model.passwords.get(name, ''))


def take(win, g, model, name, needed):
    """the password typed there: True when it can be used (or none is needed)"""
    a, b = g.w[7003].get_text(), g.w[7004].get_text()
    if a != b:
        warn(win, T(7323, 'The passwords entered are not the same.  Please re-enter them.'))
    elif not a and needed:
        warn(win, 'Type the logon password of this user.')
    else:
        if a:
            model.passwords[name] = a
        return True
    g.w[7003].grab_focus()
    return False


def ask_password(parent, model, name):
    """The password of a user who has just been allowed, as dialog 7000. True for OK"""
    d = dialog(parent, 'rasdlg', '7000', title='%s Properties' % name)
    d.get_style_context().add_class('paneless-no-letter-keys')
    g = d.page
    user_fields(g, model, name)
    say = Gtk.Label(label='Type the logon password of this user. Windows needs it once, to be able to check it when the user connects.', xalign=0, yalign=0)
    say.set_line_wrap(True)
    say.set_max_width_chars(1)
    row = my(28)
    say.set_size_request(mx(198), row)
    say._w2k_rect = (mx(7), my(80), mx(198), row)
    g.put(say, mx(7), my(80))
    for i in (1, 2):
        g.move_ctrl(i, y=g.outer[i]._w2k_rect[1] + row)
    g.make_lower(-row)
    g.w[1].set_can_default(True)
    d.set_default(g.w[1])
    d.show_all()
    g.w[7003].grab_focus()
    ok = False
    while not ok and d.run() == Gtk.ResponseType.OK:
        ok = take(d, g, model, name, True)
    d.destroy()
    return ok


class UserProperties(Sheet):
    """General and Callback of one user. Nobody is called back: that is for telephone lines, and pppd cannot do it"""

    def __init__(self, parent, model, name):
        super().__init__('%s Properties' % name, 'paneless-conn-incoming', parent=parent)
        self.get_style_context().add_class('paneless-no-letter-keys')
        self.set_modal(True)
        self.m, self.name, self.done = model, name, False
        g = self.g = DlgPage('rasdlg', '7000', skip=(1, 2))
        user_fields(g, model, name)
        add_page(self, g, 'General')
        c = DlgPage('rasdlg', '7005')
        c.check(NO_CALLBACK, True)
        for i in CALLBACK:
            c.sensitive(i, False)
        add_page(self, c, 'Callback')
        fit_sheet(self)
        self.apply.set_no_show_all(True)

    def on_ok(self):
        if take(self, self.g, self.m, self.name, False):
            self.done = True
            self.destroy()

    def ask(self):
        loop = GLib.MainLoop()
        self.connect('destroy', lambda *_: loop.quit())
        self.show_all()
        self.g.w[7003].grab_focus()
        loop.run()
        return self.done


def new_user(parent, model):
    d = dialog(parent, 'rasdlg', '7000', title=T(7375, 'New User'))
    d.get_style_context().add_class('paneless-no-letter-keys')
    g = d.page
    for i in (7003, 7004):
        g.w[i].set_input_purpose(Gtk.InputPurpose.PASSWORD)
    for i in (7001, 7002, 7003, 7004):
        g.w[i].set_activates_default(True)
    g.w[1].set_can_default(True)
    d.set_default(g.w[1])
    d.show_all()
    g.w[7001].grab_focus()
    made = ''
    while d.run() == Gtk.ResponseType.OK:
        name, full, a, b = g.text(7001).strip(), g.text(7002).strip(), g.w[7003].get_text(), g.w[7004].get_text()
        if not name:
            warn(d, T(7321, 'You must enter a logon name for the new user or press cancel.'))
        elif not users.re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}', name):
            warn(d, 'A user name must begin with a small letter and may contain small letters, digits, "-" and "_".')
        elif a != b:
            warn(d, T(7323, 'The passwords entered are not the same.  Please re-enter them.'))
        elif not a:
            warn(d, T(7322, 'The password you entered was too short.'))
        elif any(p.pw_name == name for p in pwd.getpwall()):
            warn(d, T(7328, 'The user you are trying create already exists in the local user database.'))
        else:
            why = wait(d, lambda: (users.ask('user-add', name=name, full=full, desc='', password=a, fixed=False, disabled=False, groups=[]),))
            why = why[0] if isinstance(why, tuple) else why
            if why is None:
                model.passwords[name] = a
                made = name
                break
            if why:
                warn(d, '%s\n\n%s' % (T(7350).strip(), why), kind=Gtk.MessageType.ERROR)
    d.destroy()
    return made


class Users:
    """the list and its three buttons, on the wizard's page and on the Users page"""

    def __init__(self, page, model, changed):
        self.p, self.m, self.changed = page, model, changed
        page.click(NEW, self.add)
        page.click(DELETE, self.delete)
        page.click(USERPROPS, self.properties)
        self.view.get_selection().connect('changed', self.selected)
        self.view.connect('row-activated', lambda *_: self.properties())
        self.fill()

    @staticmethod
    def make(holder):
        def build(_c):
            holder['list'] = CheckList([(False, '', PICTURE)], tick=lambda row, on: holder['me'].tick(row, on), always=True)
            holder['view'] = holder['list'].view
            return framed(holder['view'])
        return build

    @classmethod
    def on(cls, dlg, model, changed, **kw):
        """-> (page, Users)"""
        h = {}
        page = DlgPage('rasdlg', dlg, custom=dict({USERS: cls.make(h)}, **kw.pop('custom', {})), **kw)
        me = cls.__new__(cls)
        h['me'], me.view = me, h['view']
        me.box = h['list']
        me.__init__(page, model, changed)
        return page, me

    def fill(self, pick=None):
        self.names = [u for u, _f, _g in users.users()]
        full = {u: f for u, f, _g in users.users()}
        self.box.store.clear()
        for u in self.names:
            self.box.store.append([u in self.m.users, '%s (%s)' % (u, full[u]) if full[u] and full[u] != u else u, PICTURE])
        at = self.names.index(pick) if pick in self.names else 0
        if self.names:
            self.view.set_cursor(at)                                 # the space bar ticks the line of the cursor
        self.selected()

    def current(self):
        m, it = self.view.get_selection().get_selected()
        return self.names[m.get_path(it)[0]] if it is not None else None

    def selected(self, *_):
        u = self.current()
        self.p.sensitive(USERPROPS, u is not None)
        self.p.sensitive(DELETE, u is not None and u != users.current_user())

    def tick(self, row, on):
        self.box.store[row][0] = on
        (self.m.users.add if on else self.m.users.discard)(self.names[row])
        self.changed()

    def add(self):
        u = new_user(self.p.get_toplevel(), self.m)
        if u:
            self.m.users.add(u)
            self.fill(u)
            self.changed()

    def delete(self):
        u, win = self.current(), self.p.get_toplevel()
        if u is None or not ask_yes(win, T(7354).replace('%s', u).strip(), T(7353, 'Incoming Connections Warning')):
            return
        if users.last_admin(u):
            warn(win, users.LAST_ADMIN)
            return
        why = wait(win, lambda: (users.ask('user-delete', name=u),))
        why = why[0] if isinstance(why, tuple) else why
        if why:
            warn(win, '%s\n\n%s' % (T(7351).strip(), why), kind=Gtk.MessageType.ERROR)
        if why is None:
            self.m.users.discard(u)
            self.m.known.discard(u)
            self.fill()
            self.changed()

    def properties(self):
        u = self.current()
        if u and UserProperties(self.p.get_toplevel(), self.m, u).ask():
            if u in self.m.passwords:
                self.changed()


def ask_yes(parent, text, title):
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.YES_NO, text=text)
    d.set_title(title)
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.YES


# ------------------------------------------------------------------------------------------ devices, components, TCP/IP
def device_list(_c):
    """No telephone line or cable of this computer can take a call: the list says so, as in the original"""
    tv = Gtk.TreeView(model=Gtk.ListStore(str), enable_search=False, headers_visible=False)
    col = Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0)
    tv.append_column(col)
    tv.get_model().append([T(7371, 'No hardware capable of accepting calls is installed.')])
    tv.get_selection().set_mode(Gtk.SelectionMode.NONE)
    return framed(tv)


class Components:
    LIST = [(TCPIP, True), (SERVER, True), (CLIENT, True)]

    @classmethod
    def on(cls, dlg, model, changed, **kw):
        me, h = cls(), {}

        def build(_c):
            h['l'] = CheckList([(on, c[0], c[1]) for c, on in cls.LIST], always=True)
            return framed(h['l'].view)
        me.p, me.m, me.changed = DlgPage('rasdlg', dlg, custom=dict({COMPS: build}, **kw.pop('custom', {})), **kw), model, changed
        me.view = h['l'].view
        me.p.click(COMPPROPS, me.properties)
        me.view.get_selection().connect('changed', me.selected)
        me.view.connect('row-activated', lambda *_: me.properties())
        me.view.set_cursor(0)
        me.selected()
        return me.p, me

    def current(self):
        m, it = self.view.get_selection().get_selected()
        return self.LIST[m.get_path(it)[0]][0] if it is not None else None

    def selected(self, *_):
        c = self.current()
        self.p.text(WHAT, c[2] if c else '')
        self.p.sensitive(COMPPROPS, c is TCPIP)

    def properties(self):
        if self.current() is TCPIP and tcpip_window(self.p.get_toplevel(), self.m):
            self.changed()


def tcpip_window(parent, model):
    import tcpip
    css = Gtk.CssProvider()
    css.load_from_data(tcpip.CSS)
    Gtk.StyleContext.add_provider_for_screen(parent.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    d = dialog(parent, 'rasdlg', '7016', custom={FROM: tcpip.ip_box(1, 223), TO: tcpip.ip_box(1, 223)})
    p, old = d.page, model.tcpip
    p.check(ACCESS, old['access'])
    p.check(AUTO if old['auto'] else RANGE, True)
    p.check(OWN, old['own'])
    a, b, total = p.w[FROM], p.w[TO], p.w[TOTAL]
    a.set(old.get('from', ''))
    b.set(old.get('to', ''))

    def count(*_):
        on = p.check(RANGE)
        for i in (FROM, TO):
            p.sensitive(i, on)
        x, y = a.get(), b.get()
        n = int(ipaddress.IPv4Address(y)) - int(ipaddress.IPv4Address(x)) + 1 if x and y else 0
        total.set_text(str(n) if n > 0 else '')
    for i in (AUTO, RANGE):
        p.on(i, 'toggled', count)
    for box in (a, b):
        for e in box.f:
            e.connect('changed', count)
    count()
    d.show_all()
    ok = False
    while d.run() == Gtk.ResponseType.OK:
        new = {'access': p.check(ACCESS), 'auto': p.check(AUTO), 'own': p.check(OWN)}
        if not new['auto']:
            x, y = a.get(), b.get()
            if not x or not y:
                warn(d, T(7394, "The IP address pool you've entered is invalid."), 7313)
                continue
            i, j = ipaddress.IPv4Address(x), ipaddress.IPv4Address(y)
            if i.is_loopback or not ipaddress.IPv4Address('1.0.0.0') <= i < ipaddress.IPv4Address('224.0.0.0'):
                warn(d, T(7396), 7313)
                continue
            if i >= j:
                warn(d, T(7398, 'The start address must be less than the end address.'), 7313)
                continue
            if j.is_loopback or int(j) >= int(ipaddress.IPv4Address('224.0.0.0')):
                warn(d, T(7394), 7313)
                continue
            new.update({'from': x, 'to': y})
        ok = new != old
        model.tcpip = new
        break
    d.destroy()
    return ok


def key_button(page, model, x, y, changed):
    b = Gtk.Button.new_with_mnemonic(KEYBUTTON)
    b.get_style_context().add_class('paneless-button')

    def go(*_):
        t = ipsecset.ask(page.get_toplevel(), model.trust)
        if t is not None and t is not model.trust:
            model.trust = t
            changed()
    b.connect('clicked', go)
    b._w2k_rect = (mx(x), my(y), mx(76), my(14))
    b.set_size_request(mx(76), my(14))
    page.put(b, mx(x), my(y))
    return b


# ------------------------------------------------------------------------------------------ the Properties sheet
class Properties(QSheet):
    def __init__(self):
        self.m = Model()
        super().__init__('%s Properties' % self.m.name, 'paneless-conn-incoming')
        p = self.g = DlgPage('rasdlg', '7010', custom={DEVICES: device_list})
        for i in (MULTILINK, DEVPROPS):
            p.sensitive(i, False)
        p.check(VPN, self.m.vpn)
        p.check(TRAY, self.m.tray)
        self.key = key_button(p, self.m, 144, 190, self.changed)
        p.on(VPN, 'toggled', lambda b: self.key.set_sensitive(b.get_active()))
        self.key.set_sensitive(self.m.vpn)
        p.watch(self.changed, ids=(VPN, TRAY))
        add_page(self, p, 'General')
        p, self.users = Users.on('7042', self.m, self.changed)
        self.u = p
        p.check(SECURE, self.m.protect)
        p.watch(self.changed, ids=(SECURE,))
        p.sensitive(DIRECT, False)
        add_page(self, p, 'Users')
        p, self.comps = Components.on('7035', self.m, self.changed)
        add_page(self, p, 'Networking')
        self.open()

    def on_apply(self):
        self.m.vpn, self.m.tray, self.m.protect = self.g.check(VPN), self.g.check(TRAY), self.u.check(SECURE)
        if not self.m.commit(self):
            return False
        self.apply.set_sensitive(False)
        return True


def show(*_):
    if rasconf.config() is None:
        warn(None, 'The connection no longer exists.', kind=Gtk.MessageType.ERROR)
        return None
    return Properties()


# ------------------------------------------------------------------------------------------ the wizard's pages
class Pages:
    """added to the Network Connection wizard; it asks next_page() and create()"""
    ORDER = ('in-devices', 'in-vpn', 'in-users', 'in-comps', 'finish')

    def __init__(self, wizard):
        self.w, self.m = wizard, Model()
        nothing = lambda *_: None
        p = DlgPage('rasdlg', '7050', custom={DEVICES: device_list})
        p.sensitive(DEVPROPS, False)
        self.put('in-devices', 7359, 7360, p)
        p = self.vpn = DlgPage('rasdlg', '7052')
        p.check(ALLOW if self.m.vpn else REFUSE, True)
        self.key = key_button(p, self.m, 220, 73, nothing)
        p.on(ALLOW, 'toggled', lambda b: self.key.set_sensitive(b.get_active()))
        self.put('in-vpn', 7361, 7362, p)
        p, self.users = Users.on('7049', self.m, nothing)
        self.put('in-users', 7357, 7358, p)
        p, self.comps = Components.on('7051', self.m, nothing)
        self.put('in-comps', 7363, 7364, p)

    def put(self, name, title, sub, page):
        page.set_margin_top(0)
        self.w.interior(name, T(title), T(sub)).put(page, 11, 69)

    def next_page(self, now):
        if now == 'in-vpn':
            self.m.vpn = self.vpn.check(ALLOW)
        return self.ORDER[self.ORDER.index(now) + 1]

    def focus(self, now):
        return {'in-vpn': self.vpn.w[ALLOW if self.vpn.check(ALLOW) else REFUSE], 'in-users': self.users.view, 'in-comps': self.comps.view}.get(now)

    def create(self):
        return self.m.commit(self.w)
