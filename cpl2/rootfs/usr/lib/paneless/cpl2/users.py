"""Users and Passwords (netplwiz / control userpasswords): Users and Advanced tabs, Add User wizard,
Properties (General + Group Membership), Set Password, Automatically Log On.
Backend: /etc/passwd + groups (read); every change goes through the helper of Local Users and Groups
(pkexec asks for the password each time; new passwords go in on stdin and are never stored)."""
import configparser
import glob
import grp
import json
import os
import pwd
import re
import sys

from cplbase import pixbuf, GdkPixbuf, Gtk, GLib, Sheet, DRY, act, log, read, message, dry_spawn, pick_tab, image
import w2kdlg
from w2kdlg import DlgPage, add_page, fit_sheet, S

HELPER = '/usr/local/libexec/paneless-lusrmgr-helper'          # also keeps the password of File and Printer Sharing in step

AUTOLOGIN_CONF = '/etc/lightdm/lightdm.conf.d/60-paneless-autologin.conf'
LIGHTDM_CONF = '/etc/lightdm/lightdm.conf'
ADMIN_GROUPS = ('sudo', 'admin', 'wheel')
LOGON_HELPER, LOGON_CONF = '/usr/local/libexec/paneless-admintools-helper', '/etc/lightdm/paneless-greeter.conf'      # the logon screen's settings
sys.path.append('/usr/local/lib/paneless/security')


def refused(why):
    """True if the password policy (Local Security Policy) did not take the password"""
    import acctpolicy
    return why == acctpolicy.REFUSED


def needs_ctrl_alt_del():
    c = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        c.read(LOGON_CONF)
        return c.getboolean('greeter', 'require-ctrl-alt-del', fallback=False)
    except (configparser.Error, ValueError):
        return False


def ask(what, **more):
    """One change through the helper, which asks for the password. None: done; '': the question was closed; else what went wrong."""
    rc, out = act([HELPER], root=True, input=json.dumps(dict(more, do=what)))
    return None if rc == 0 else '' if rc in (126, 127) else out.strip()[-300:] or 'Access is denied.'


def description(u):
    return (pwd.getpwnam(u).pw_gecos.split(',') + [''] * 5)[4]


def _group_names():
    """the system's groups as Local Users and Groups calls them; the others are the system's own business"""
    try:
        with open('/usr/share/paneless/groups.tsv', encoding='utf-8') as f:
            return dict(l.split('\t')[:2] for l in f if l.count('\t') == 2 and not l.startswith('#'))
    except (OSError, ValueError):
        return {'users': 'Users'}


GROUP_NAMES = _group_names()
STANDARD_GROUPS = 'adm cdrom dip plugdev lpadmin netdev'        # Power Users ~ desktop groups, no sudo
RESTRICTED_GROUPS = 'cdrom plugdev'


def users():
    """[(login, full name, group label)]; PANELESS_USERS_MOCK='login:Group:Full Name,...' for tests."""
    mock = os.environ.get('PANELESS_USERS_MOCK')
    if mock:
        out = []
        for item in mock.split(','):
            p = (item.split(':') + ['', ''])[:3]
            out.append((p[0], p[2], p[1]))
        return out
    out = []
    for p in pwd.getpwall():
        if 1000 <= p.pw_uid < 60000 and not p.pw_shell.endswith(('nologin', 'false', '/subiquity-shell')):   # the last one: Setup's own account on the CD
            out.append((p.pw_name, p.pw_gecos.split(',')[0], group_label(p.pw_name)))
    return sorted(out)


def member(user, group):
    try:
        g = grp.getgrnam(group)
    except KeyError:
        return False
    try:
        primary = pwd.getpwnam(user).pw_gid == g.gr_gid
    except KeyError:
        primary = False
    return primary or user in g.gr_mem


def group_label(user):
    if any(member(user, g) for g in ADMIN_GROUPS):
        return S('netplwiz', 12179, 'Administrators')
    if member(user, 'lpadmin') or member(user, 'adm'):
        return 'Power Users'
    return 'Users'


def autologin_user():
    mock = os.environ.get('PANELESS_AUTOLOGIN_MOCK')
    if mock is not None:
        return mock
    user = ''
    # the order LightDM reads them in: the last one counts
    for f in (sorted(glob.glob('/usr/share/lightdm/lightdm.conf.d/*.conf'))
              + sorted(glob.glob('/etc/lightdm/lightdm.conf.d/*.conf')) + [LIGHTDM_CONF]):
        for line in read(f).splitlines():
            m = re.match(r'\s*autologin-user\s*=\s*(\S*)', line)
            if m:
                user = m.group(1)
    return user


def last_admin(user):
    """The only account that can administer the computer: it must stay one, or nobody can ever change it back."""
    admins = {u for u, _f, _g in users() if any(member(u, g) for g in ADMIN_GROUPS)}
    return admins == {user}


def far():
    """domainusers.py on a computer that belongs to a domain, else None"""
    try:
        import domainusers
        return domainusers if domainusers.w2kdomain.member() else None
    except ImportError:
        return None


def current_user():
    return os.environ.get('PANELESS_USERS_ME') or pwd.getpwuid(os.getuid()).pw_name


LAST_ADMIN = 'This operation is not allowed on this last administrative account.'


class UsersAndPasswords(Sheet):
    def __init__(self, tab=None):
        super().__init__(S('netplwiz', 12182, 'Users and Passwords'), 'system-users', apply_cb=self.save)
        self.auto = autologin_user()
        self.auto_new = self.auto
        self.build_users()
        self.build_advanced()
        fit_sheet(self)
        self.show_all()
        pick_tab(self, tab)

    # ------------------------------------------------------------------ Users tab (DIALOG 105)
    def build_users(self):
        p = self.pu = DlgPage('netplwiz', '105')
        add_page(self, p)
        p.icon(1032, 'netplwiz-102-32')
        tv = p.w[1001]
        store = Gtk.ListStore(GdkPixbuf.Pixbuf, str, str, str, str)       # icon, user name, group, full name, domain
        self.far = far()
        tv.set_model(store)
        for c in tv.get_columns():
            tv.remove_column(c)
        col = Gtk.TreeViewColumn(S('netplwiz', 12169, 'User Name'))
        pr = Gtk.CellRendererPixbuf(); tr = Gtk.CellRendererText()
        col.pack_start(pr, False); col.pack_start(tr, True)
        try:                                   # hidpi2: 16 px icon pixel-doubled at 2x
            import paneless_crisp
            paneless_crisp.pixbuf_cells(col, pr, 0)
        except ImportError:
            col.add_attribute(pr, 'pixbuf', 0)
        col.add_attribute(tr, 'text', 1)
        col.set_min_width(180); col.set_resizable(True)
        tv.append_column(col)
        if self.far:
            tv.append_column(Gtk.TreeViewColumn(S('netplwiz', 12170, 'Domain'), Gtk.CellRendererText(), text=4))
            col.set_min_width(110)
        col2 = Gtk.TreeViewColumn(S('netplwiz', 12171, 'Group'), Gtk.CellRendererText(), text=2)
        tv.append_column(col2)
        tv.set_headers_visible(True)
        self.store = store
        self.reload()
        p.check(1022, not self.auto)
        p.w[1022].connect('toggled', self.on_must_logon)
        tv.get_selection().connect('changed', lambda *_: self.on_sel())
        p.click(1014, self.add_user)
        p.click(1003, self.remove_user)
        p.click(1017, self.properties)
        p.click(1021, self.set_password)
        p.icon(1034, 'netplwiz-125-32')
        tv.connect('row-activated', lambda *_: self.properties())
        self.on_sel()

    def reload(self):
        self.store.clear()
        for login, full, group in users():
            self.store.append([pixbuf('netplwiz-108-16', 'ico'), login, group, full, self.far.w2kdomain.computer() if self.far else ''])
        for name, group in self.far.rows() if self.far else ():
            dom, login = self.far.w2kdomain.split(name)
            self.store.append([pixbuf('netplwiz-108-16', 'ico'), login, group, '', dom])
        tv = self.pu.w[1001]
        if len(self.store):
            tv.get_selection().select_path(Gtk.TreePath.new_first())

    def sel(self):
        m, it = self.pu.w[1001].get_selection().get_selected()
        if it and self.far and m[it][4] != self.far.w2kdomain.computer():
            return m[it][4] + '\\' + m[it][1], m[it][3], m[it][2]
        return (m[it][1], m[it][3], m[it][2]) if it else (None, None, None)

    def on_sel(self):
        u, full, g = self.sel()
        p = self.pu
        for cid in (1003, 1017, 1021):
            p.sensitive(cid, u is not None)
        name = u or '<user>'
        p.text(1015, S('netplwiz', 12185, 'Password for %1').replace('%1', name))
        if u and u == current_user():
            p.text(1019, S('netplwiz', 12195, 'To change your password, press Ctrl-Alt-Del and select Change Password.'))
            p.hide(1021)
            p.sensitive(1003, False)
        else:
            p.text(1019, S('netplwiz', 12186, 'To change the password for %1, click Set Password.').replace('%1', name))
            p.outer[1021].set_no_show_all(False); p.outer[1021].show()
            if '\\' in name:                        # its password is kept by the domain
                p.text(1019, S('netplwiz', 12196, 'You cannot change the password for %1.').replace('%1', name))
                p.sensitive(1021, False)

    def on_must_logon(self, b):
        if b.get_active():
            self.auto_new = ''
            self.changed()
            return
        # unchecked: Win2K asks which user logs on automatically
        d = w2kdlg.dialog(self, 'netplwiz', '113')
        d.page.text(1010, self.sel()[0] or current_user())
        for cid in (1013, 1009):                 # LightDM autologin needs no password: never asked, never stored
            d.page.sensitive(cid, False)
        d.show_all()
        r = d.run()
        name = d.page.text(1010).strip()
        d.destroy()
        if r == Gtk.ResponseType.OK and name:
            try:
                pwd.getpwnam(name)
                ok = True
            except KeyError:
                ok = bool(os.environ.get('PANELESS_USERS_MOCK'))
            if ok:
                self.auto_new = name
                self.changed()
                return
            message(self, S('netplwiz', 12184, 'The specified user could not be found.'), title=S('netplwiz', 12182, 'Users and Passwords'))
        b.handler_block_by_func(self.on_must_logon)
        b.set_active(True)
        b.handler_unblock_by_func(self.on_must_logon)

    # ------------------------------------------------------------------ add / remove / properties
    def ask_password(self, title, user):
        d = w2kdlg.dialog(self, 'netplwiz', '116', title=title)
        for cid in (1013, 1009):                 # the template has no default button: Windows takes Enter for OK then
            d.page.w[cid].connect('activate', lambda *_: d.response(Gtk.ResponseType.OK))
        d.show_all()
        while True:
            r = d.run()
            if r != Gtk.ResponseType.OK:
                d.destroy(); return None
            a, b = d.page.text(1013), d.page.text(1009)
            if a == b:
                d.destroy(); return a
            message(d, S('netplwiz', 12177, 'The password and the confirmation you typed do not match.'), title=title)
            d.page.text(1013, ''); d.page.text(1009, '')

    def group_page(self, current='Power Users'):
        p = DlgPage('netplwiz', '114')
        grp_names = sorted({g.gr_name for g in grp.getgrall() if g.gr_gid < 1000 or g.gr_name in ADMIN_GROUPS}) \
            if not os.environ.get('PANELESS_USERS_MOCK') else ['sudo', 'users']
        p.combo(1024, [('sudo', S('netplwiz', 12179, 'Administrators'))] + [(g, GROUP_NAMES[g]) for g in grp_names if g in GROUP_NAMES and g not in ADMIN_GROUPS], 'sudo')
        p.text(1025, 'Administrators have complete and unrestricted access to the computer.')
        if current == 'Users':
            p.check(1026, True)
        elif current == S('netplwiz', 12179, 'Administrators'):
            p.check(1053, True)
        else:
            p.check(1050, True)
        def upd(*_):
            other = p.check(1053)
            p.sensitive(1024, other); p.sensitive(1025, other)
        p.w[1053].connect('toggled', upd); upd()
        return p

    def groups_from(self, p):
        if p.check(1050):
            return STANDARD_GROUPS
        if p.check(1026):
            return RESTRICTED_GROUPS
        g = p.w[1024].get_active_id() or 'sudo'
        return STANDARD_GROUPS + ' ' + g if g == 'sudo' else g

    def add_user(self):
        """Add User Wizard: General -> password -> Group Membership."""
        if self.far:                                # a member of a domain gets its users from there, as in Windows 2000; Advanced makes new ones
            d = self.far.AddNewUser(self, self.far.browse)
            d.run()
            d.destroy()
            return self.reload()
        d = Gtk.Dialog(title=S('netplwiz', 12166, 'Add User Wizard'), transient_for=self, modal=True)
        d.set_resizable(False)
        area = d.get_content_area(); area.set_border_width(0)
        hb = Gtk.Box()
        hb.pack_start(image('wizard-users'), False, False, 0)
        st = Gtk.Stack()
        p1 = DlgPage('netplwiz', '115')
        p2 = DlgPage('netplwiz', '116'); p2.hide(1); p2.hide(2)
        p3 = self.group_page()
        for i, pg in enumerate((p1, p2, p3)):
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            hdr = Gtk.Label(xalign=0); hdr.set_margin_start(10); hdr.set_margin_top(10); hdr.set_margin_bottom(6)
            hdr.set_markup('<b>%s</b>' % GLib.markup_escape_text(
                ('Enter the basic information for the new user.', 'Type and confirm a password for the user.',
                 S('netplwiz', 4457, 'You can decide the user\'s level of access to this computer.'))[i]))
            v.pack_start(hdr, False, False, 0); v.pack_start(pg, False, False, 0)
            st.add_named(v, str(i))
        hb.pack_start(st, True, True, 0)
        area.pack_start(hb, False, False, 0)
        sep = w2kdlg.Etched('horz'); sep.set_size_request(-1, 2); area.pack_start(sep, False, False, 0)
        bb = Gtk.Box(); bb.set_border_width(11)
        back = Gtk.Button.new_with_mnemonic('< _Back'); nxt = Gtk.Button.new_with_mnemonic('_Next >'); cancel = Gtk.Button(label='Cancel')
        for b in (back, nxt, cancel):
            b.get_style_context().add_class('paneless-button'); b.get_style_context().add_class('paneless-cpl2-sized'); b.set_size_request(75, 23)
        bb.pack_end(cancel, False, False, 0); bb.pack_end(Gtk.Box(), False, False, 4)
        bb.pack_end(nxt, False, False, 0); bb.pack_end(back, False, False, 0)
        nxt.set_can_default(True)                       # Enter presses Next, as in every Windows 2000 wizard
        for pg, ids in ((p1, (1010, 1012, 1023)), (p2, (1013, 1009))):
            for i in ids:
                if i in pg.w:
                    pg.w[i].set_activates_default(True)
        area.pack_start(bb, False, False, 0)
        state = {'i': 0}

        def show(i):
            state['i'] = i; st.set_visible_child_name(str(i))
            back.set_sensitive(i > 0); nxt.set_label('Finish' if i == 2 else '_Next >')
            nxt.grab_default()
            (p1.w[1010] if i == 0 else p2.w[1013] if i == 1 else nxt).grab_focus()

        def go(*_):
            i = state['i']
            if i == 0 and not re.match(r'^[a-z_][a-z0-9_-]{0,31}$', p1.text(1010).strip()):
                message(d, S('netplwiz', 12178, 'You must enter a user name to continue.'), title=d.get_title()); return
            if i == 1 and p2.text(1013) != p2.text(1009):
                message(d, S('netplwiz', 12177, 'The password and the confirmation you typed do not match.'), title=d.get_title()); return
            if i == 1 and not p2.text(1013):            # Linux takes no empty password here
                message(d, 'You must type a password for this user.', title=d.get_title()); return
            if i < 2:
                show(i + 1); return
            why = ask('user-add', name=p1.text(1010).strip(), full=p1.text(1012).strip(), desc=p1.text(1023).strip(), password=p2.text(1013),
                      fixed=False, disabled=False, groups=self.groups_from(p3).split())
            if why is not None:                         # the password stays typed: Finish can be pressed again
                if why:
                    message(d, S('netplwiz', 12205, '').replace('%1', p1.text(1010).strip()) if refused(why) else
                            S('netplwiz', 12187, 'An unexpected error has occurred while trying to add the user.') + '\n\n' + why,
                            Gtk.MessageType.ERROR, title=d.get_title())
                return
            p2.text(1013, ''); p2.text(1009, '')
            d.response(Gtk.ResponseType.OK)
        nxt.connect('clicked', go); back.connect('clicked', lambda *_: show(state['i'] - 1))
        cancel.connect('clicked', lambda *_: d.response(Gtk.ResponseType.CANCEL))
        d.show_all()
        show(0)
        d.run(); d.destroy()
        self.reload()

    def remove_user(self):
        u = self.sel()[0]
        if not u:
            return
        q = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING,
                              buttons=Gtk.ButtonsType.YES_NO, title=S('netplwiz', 12182, 'Users and Passwords'),
                              text=S('netplwiz', 12181, 'Are you sure you want to remove %1?').replace('%1', u).replace('\\n', '\n'))
        r = q.run(); q.destroy()
        if r != Gtk.ResponseType.YES:
            return
        if '\\' in u:
            why = self.far.ask(do='access-remove', account=u)
            if why:
                message(self, S('netplwiz', 12183, 'The user %1 could not be removed.').replace('%1', u).replace('\\n', '\n') + '\n' + why,
                        Gtk.MessageType.ERROR, title=S('netplwiz', 12182, 'Users and Passwords'))
            return self.reload()
        if last_admin(u):
            message(self, LAST_ADMIN, title=S('netplwiz', 12182, 'Users and Passwords'))
            return
        why = ask('user-delete', name=u)                                # home folder is kept, like Win2K keeps the profile
        if why:
            message(self, S('netplwiz', 12183, 'The user %1 could not be removed.').replace('%1', u).replace('\\n', '\n') + '\n' + why,
                    Gtk.MessageType.ERROR, title=S('netplwiz', 12182, 'Users and Passwords'))
        self.reload()

    def properties(self):
        u, full, g = self.sel()
        if not u:
            return
        if '\\' in u:
            self.far.properties(self, u, g)
            return self.reload()
        d = Gtk.Dialog(title='%s Properties' % u, transient_for=self, modal=True)
        d.set_resizable(False)
        nb = Gtk.Notebook()
        p1 = DlgPage('netplwiz', '115'); p1.text(1010, u); p1.text(1012, full or ''); p1.text(1023, description(u) if not os.environ.get('PANELESS_USERS_MOCK') else '')
        p1.w[1010].set_editable(False)
        p2 = self.group_page(g)
        for pg in (p1, p2):
            pg.set_margin_start(2); pg.set_margin_end(2); pg.set_margin_top(1); pg.set_margin_bottom(3)
            nb.append_page(pg, Gtk.Label(label=pg.title.strip()))
        area = d.get_content_area(); area.set_border_width(5); area.pack_start(nb, False, False, 0)
        d.add_buttons('OK', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL, '_Apply', Gtk.ResponseType.APPLY)
        d.set_default_response(Gtk.ResponseType.OK)
        changed = []

        def change(*_):
            changed[:] = [True]; d.set_response_sensitive(Gtk.ResponseType.APPLY, True)
        for i in (1010, 1012, 1023):
            p1.w[i].set_activates_default(True)
            p1.w[i].connect('changed', change)
        for i in (1050, 1026, 1053):
            p2.w[i].connect('toggled', change)
        p2.w[1024].connect('changed', change)
        d.set_response_sensitive(Gtk.ResponseType.APPLY, False)
        d.show_all()
        while True:
            r = d.run()
            if r not in (Gtk.ResponseType.OK, Gtk.ResponseType.APPLY):
                break
            if changed:
                groups = self.groups_from(p2).split()
                if last_admin(u) and 'sudo' not in groups:
                    message(d, LAST_ADMIN, Gtk.MessageType.ERROR, title=d.get_title())
                    continue
                why = ask('user-level', name=u, full=p1.text(1012).strip(), desc=p1.text(1023).strip(), groups=groups)
                if why is not None:                     # not done: the window stays, as long as nobody cancels it
                    if why:
                        message(d, S('netplwiz', 12201, 'The group membership for %1 could not be updated.').replace('%1', u) + '\n\n' + why,
                                Gtk.MessageType.ERROR, title=d.get_title())
                    continue
                changed.clear()
                d.set_response_sensitive(Gtk.ResponseType.APPLY, False)
            if r == Gtk.ResponseType.OK:
                break
        d.destroy()
        self.reload()

    def set_password(self):
        u = self.sel()[0]
        if not u:
            return
        pw = self.ask_password(S('netplwiz', 116, 'Set Password'), u) if False else self.ask_password('Set Password', u)
        if pw is None:
            return
        import sys
        if '/usr/lib/paneless' not in sys.path:
            sys.path.append('/usr/lib/paneless')
        import efs
        lost = efs.locked_out(u)
        if lost:
            from paneless_words import plain
            d = Gtk.MessageDialog(transient_for=self, modal=True, text=plain(lost), message_type=Gtk.MessageType.WARNING)
            d.set_title('Set Password')
            d.add_button('_No', Gtk.ResponseType.NO)
            d.add_button('_Yes', Gtk.ResponseType.YES)
            d.set_default_response(Gtk.ResponseType.NO)
            r = d.run()
            d.destroy()
            if r != Gtk.ResponseType.YES:
                return
        why = ask('user-password', name=u, password=pw)
        pw = None
        if why:
            message(self, S('netplwiz', 12199, '') if refused(why) else
                    S('netplwiz', 12202, 'The password for %1 could not be set.').replace('%1', u) + '\n\n' + why, Gtk.MessageType.ERROR, title='Set Password')

    # ------------------------------------------------------------------ Advanced tab (DIALOG 118)
    def build_advanced(self):
        p = DlgPage('netplwiz', '118')
        add_page(self, p)
        p.icon(1061, 'netplwiz-111-32'); p.icon(1063, 'netplwiz-125-32')
        for c in p.ctrls:                                   # the unnamed '#102' icon static
            if c.text == '#102' and c.id == -1:
                pass
        p.sensitive(1049, False)                            # New Certificate asks a certification authority of the domain: greyed without one, as in Windows
        p.click(1031, self.certificates)
        p.click(1005, lambda: dry_spawn(['/usr/local/lib/paneless/admintools/console.py', 'lusrmgr']))
        self.keys = needs_ctrl_alt_del()
        p.check(1048, self.keys)
        p.w[1048].connect('toggled', lambda *_: self.changed())
        self.pv = p

    def certificates(self):
        import certstores
        certstores.Certificates(self)

    # ------------------------------------------------------------------ apply
    def on_apply(self):
        self.save()                                         # a password question that was closed: the window stays as it is
        self.apply.set_sensitive(self.auto_new != self.auto or self.pv.check(1048) != self.keys)

    def on_ok(self):
        if self.apply.get_sensitive():
            self.on_apply()
        if not self.apply.get_sensitive():
            self.destroy()

    def save(self):
        keys = self.pv.check(1048)
        if keys != self.keys:
            rc, out = act([LOGON_HELPER, 'logon-setting', 'require-ctrl-alt-del', 'true' if keys else 'false'], root=True)
            if rc == 0:
                self.keys = keys
            elif rc not in (126, 127):
                message(self, out.strip()[-300:] or 'Access is denied.', Gtk.MessageType.ERROR, title=S('netplwiz', 12182, 'Users and Passwords'))
        if self.auto_new == self.auto:
            return
        why = ask('autologin', name=self.auto_new or None)
        if why is None:
            self.auto = self.auto_new
        elif why:
            message(self, why, Gtk.MessageType.ERROR, title=S('netplwiz', 12182, 'Users and Passwords'))
