"""Local Users and Groups (localsec.dll): the accounts and groups of this computer, really changed.

Reading needs no rights (/etc/passwd, /etc/group, accounts service). Every change goes through
paneless-lusrmgr-helper with the password prompt; the request, and so a password, travels on standard input."""
import grp
import json
import pwd
import re
import subprocess
import sys

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

sys.path.append('/usr/local/lib/paneless/security')
import acctpolicy  # noqa: E402
import logonhours  # noqa: E402
sys.path.remove('/usr/local/lib/paneless/security')       # its w2k.py would hide the accessories' package w2k (Import Template, Export Registry File)
import mmc  # noqa: E402
import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

HELPER = '/usr/local/libexec/paneless-lusrmgr-helper'
TITLE = 'Local Users and Groups'
HELP = (TITLE + '\n\nUsers and groups that can use this computer. New User, New Group, Set Password, Delete and the Properties '
        'change the real accounts of the system; it asks for an administrator password each time. A deleted user\'s folder is kept.')


def _table():
    d = {}
    try:
        with open('/usr/share/paneless/groups.tsv', encoding='utf-8') as f:
            for l in f:
                p = l.rstrip('\n').split('\t')
                if len(p) == 3:
                    d[p[0]] = (p[1], p[2])
    except OSError:
        pass
    return d


NAMES = _table()                        # the system's own groups as Windows 2000 calls them; groups made here keep their name
REAL = {v[0]: k for k, v in NAMES.items()}
GROUPS = {k: v[1] for k, v in NAMES.items() if k != 'backup'}


def shown(name):
    return NAMES[name][0] if name in NAMES else name


OWNED = ('installer', 'hardinfo2')      # made by Setup and by a system tool for themselves


def ask_helper(req):
    """(ok, error text); '' as text: the user cancelled the password prompt."""
    try:
        p = subprocess.run(['pkexec', HELPER], input=json.dumps(req), capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    if p.returncode == 0:
        return True, ''
    return False, '' if p.returncode in (126, 127) else (p.stderr or p.stdout).strip() or 'The operation failed.'


def users():
    return sorted((p for p in pwd.getpwall() if p.pw_uid == 0 or 1000 <= p.pw_uid < 60000
                   and not p.pw_shell.endswith('/subiquity-shell')), key=lambda p: p.pw_name)


def groups():
    names = {p.pw_name for p in users()}         # a user's own group of the same name is no group of Windows 2000
    return sorted((g for g in grp.getgrall() if g.gr_name not in names and (1000 <= g.gr_gid < 60000 and g.gr_name not in OWNED or g.gr_name in GROUPS or names & set(g.gr_mem))),
                  key=lambda g: shown(g.gr_name).lower())


def called(p):
    return p.pw_name if p.pw_uid else 'Administrator'


def description(p):
    if p.pw_uid == 0:
        return 'Built-in account for administering the computer'
    f = p.pw_gecos.split(',')
    return f[4] if len(f) > 4 else ''


def disabled(p):
    """The accounts service tells everybody if an account is locked."""
    return bool(account(p, 'Locked'))


def account(p, what):
    """A property of the account from the accounts service (Locked; PasswordMode: 1 = a new password is due at the next logon)"""
    try:
        bus, name = Gio.bus_get_sync(Gio.BusType.SYSTEM, None), 'org.freedesktop.Accounts'
        path = bus.call_sync(name, '/org/freedesktop/Accounts', name, 'FindUserById', GLib.Variant('(x)', (p.pw_uid,)), None, 0, 3000, None).unpack()[0]
        return bus.call_sync(name, path, 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', (name + '.User', what)),
                             None, 0, 3000, None).unpack()[0]
    except GLib.Error:
        return None


def one_or_other(g, own=True):
    """A password that has to be changed at the next logon can neither be fixed nor never expire: the boxes grey each other, as in localsec.dll"""
    def look(*_):
        must, other = g.check(257), any(g.check(c) and not g.w[c].get_inconsistent() for c in (258, 1078))
        g.sensitive(257, own and not other)
        for c in (258, 1078):
            g.sensitive(c, own and not must)
    for c in (257, 258, 1078):
        g.w[c].connect('toggled', look)
    look()


def fail(parent, text):
    if text:
        w2kui.msgbox(parent, text, TITLE, 'error')


class _View(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node, cols):
        super().__init__(win, node, cols)
        self.busy = False
        self.refresh()

    def job(self, req, done=None, parent=None, what=''):
        """Send a request; the window stays alive while the password prompt is open. what: the sentence before the error"""
        if self.busy:
            if done:                                     # else a box that waits for its answer would stay grey
                done(False)
            return
        self.busy = True

        def fin(r):
            self.busy = False
            ok, err = r if isinstance(r, tuple) else (False, str(r))
            if not ok:
                fail(parent or self.win, err and what + err)
            self.refresh()
            if done:
                done(ok)
        w2kui.bg(ask_helper, fin, req)

    def has_properties(self):
        return True

    def can_properties(self):
        return self.selected() is not None


class UsersView(_View):
    def __init__(self, win, node):
        super().__init__(win, node, [('Name', 110), ('Full Name', 150), ('Description', 300)])

    def refresh(self):
        self.set_rows([('user', [called(p), p.pw_gecos.split(',')[0] if p.pw_uid else '', description(p)], p) for p in users()])
        if self.win.view is self:                        # not while the page is being made
            self.win.update_ui()

    def actions(self):
        p = self.selected()
        own = p is not None and p.pw_uid != 0
        return [('_New User...', lambda: NewUser(self), True), mmc.SEP, ('_Set Password...', self.set_password, own), mmc.SEP,
                ('_Delete', self.delete, own), ('Rena_me', self.rename, own)]

    def rename(self):
        p = self.selected()
        if p is not None and p.pw_uid:
            self.begin_rename(lambda new: new and new != p.pw_name and self.job({'do': 'user-rename', 'name': p.pw_name, 'new': new}))

    def properties(self):
        p = self.selected()
        if p is not None:
            UserProperties(self, p)

    def set_password(self):
        SetPassword(self, self.selected())

    def delete(self):
        p = self.selected()
        if w2kui.msgbox(self.win, 'Each user is represented by a unique identifier which is independent of the user name. Once a user is '
                        'deleted, even creating an identically named user in the future will not restore access to the files of this '
                        'user.\n\nAre you sure you want to delete the user %s?' % p.pw_name, TITLE, 'warning', ('_Yes', '_No'), 1) == 0:
            self.job({'do': 'user-delete', 'name': p.pw_name})


class GroupsView(_View):
    def __init__(self, win, node):
        super().__init__(win, node, [('Name', 150), ('Description', 400)])

    def refresh(self):
        self.set_rows([('group', [shown(g.gr_name), GROUPS.get(g.gr_name, '')], g) for g in groups()])
        if self.win.view is self:                        # not while the page is being made
            self.win.update_ui()

    def actions(self):
        g = self.selected()
        return [('_New Group...', lambda: NewGroup(self), True), mmc.SEP, ('_Add to Group...', self.properties, g is not None), mmc.SEP,
                ('_Delete', self.delete, g is not None and 1000 <= g.gr_gid < 60000)]

    def properties(self):
        g = self.selected()
        if g is not None:
            GroupProperties(self, g)

    def delete(self):
        g = self.selected()
        if w2kui.msgbox(self.win, 'Each group is represented by a unique identifier which is independent of the group name. Once this group '
                        'is deleted, even creating an identically named group in the future will not restore access to resources.\n\nAre you '
                        'sure you want to delete the group %s?' % shown(g.gr_name), TITLE, 'warning', ('_Yes', '_No'), 1) == 0:
            self.job({'do': 'group-delete', 'name': g.gr_name})


# ---------------------------------------------------------------- dialogs
def names_list(icon):
    tv = Gtk.TreeView(model=Gtk.ListStore(object, str), headers_visible=False)
    tv.set_search_column(1)
    col, pr, tr = Gtk.TreeViewColumn(), Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
    col.pack_start(pr, False)
    w2kui.surface_attr(col, pr, 0)
    col.pack_start(tr, True)
    col.add_attribute(tr, 'text', 1)
    tv.append_column(col)
    tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
    tv.fill = lambda names: (tv.get_model().clear(), [tv.get_model().append([w2kicons.surface(icon), n]) for n in names])
    tv.chosen = lambda: [tv.get_model()[p][1] for p in tv.get_selection().get_selected_rows()[1]]
    return tv


def members_list(icon):
    """(list, custom) for the list of names in one of localsec.dll's templates"""
    tv = names_list(icon)
    return tv, lambda _c: w2kui.white_scroller(tv)


def far_members(group):
    """accounts of the domain that were made members of this group (their groups through the domain are not listed one by one)"""
    import sys
    try:
        if '/usr/local/lib/paneless/domain' not in sys.path:
            sys.path.append('/usr/local/lib/paneless/domain')
        import w2kdomain
        return {n for n, x in w2kdomain.access().items() if group in x.get('groups', [])} if w2kdomain.state() else set()
    except ImportError:
        return set()


def pick(parent, title, kind, names):
    """The chosen names; the window is the one of the Sharing and Security pages (objsel.dll 101)"""
    import aclui
    return [w.partition(':')[2] for w in aclui.pick(parent, title, items=[(kind + ':' + n, n) for n in sorted(names, key=str.lower)],
                                                                domain=kind == 'user')]


def busy(d, _ev):
    """The box cannot be closed while the system changes the account"""
    return not d.get_sensitive()


def same(d, a, b):
    """The two fields of a new password agree; if not it is said, and both are empty again, as localsec.dll does it"""
    if a.get_text() == b.get_text():
        return True
    w2kui.msgbox(d, 'The password was not correctly confirmed.  Please ensure that the password and confirmation match exactly.', TITLE, 'error')
    again(a, b)
    return False


def again(a, b):
    a.set_text('')
    b.set_text('')
    a.grab_focus()


def given(d, a):
    """A password is needed here"""
    if a.get_text():
        return True
    w2kui.msgbox(d, 'Type a password. An account without a password cannot log on here.', TITLE, 'error')
    a.grab_focus()
    return False


class SetPassword:
    """localsec.dll 5109. The box stays until the system has taken the password."""

    def __init__(self, view, p):
        self.view, self.p = view, p
        d = self.d = tpl.dlg(view.win, 'localsec', 5109)
        self.a, self.b = d.page.w[1172], d.page.w[1173]
        for e in (self.a, self.b):
            e.set_max_length(256)
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        d.connect('response', self.answer)
        d.connect('delete-event', busy)
        d.show_all()

    def answer(self, d, r):
        if r != tpl.OK:
            d.destroy()
            return
        if not same(d, self.a, self.b) or not given(d, self.a):
            return
        import sys
        if '/usr/lib/paneless' not in sys.path:
            sys.path.append('/usr/lib/paneless')
        import efs
        lost = efs.locked_out(self.p.pw_name)
        if lost and w2kui.msgbox(d, lost, TITLE, 'warning', ('Yes', 'No'), 1) != 0:
            return
        d.set_sensitive(False)

        def done(ok):
            d.set_sensitive(True)
            if not ok:
                again(self.a, self.b)
                return
            d.destroy()
            w2kui.msgbox(self.view.win, 'The password has been changed.\n\nPasswords that the user %s saved in the keyring stay locked with the old '
                         'password until the user changes the keyring, too.' % self.p.pw_name, TITLE, 'info')
        self.view.job({'do': 'user-password', 'name': self.p.pw_name, 'password': self.a.get_text()}, done, d,
                      'The following error occurred while attempting to set the password for user %s:\n\n' % self.p.pw_name)


class NewUser:
    """localsec.dll 1113. It stays open, empty, for the next user."""

    def __init__(self, view):
        self.view = view
        d = self.d = tpl.dlg(view.win, 'localsec', 1113)
        d.set_modal(False)
        g = self.g = d.page
        self.e = [g.w[c] for c in (1031, 1030, 1171, 1172, 1173)]
        self.e[0].set_max_length(32)
        for e in self.e[3:]:
            e.set_max_length(256)
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        g.check(257, True)
        one_or_other(g)
        g.click(1170, self.create)
        g.w[1170].grab_default()
        d.connect('response', lambda *_: d.destroy())
        d.connect('delete-event', busy)
        self.e[0].connect('changed', self.changed)
        self.changed()
        d.show_all()

    def changed(self, *_):
        self.g.sensitive(1170, bool(self.e[0].get_text().strip()))

    def create(self):
        d, g = self.d, self.g
        name, full, desc = [e.get_text().strip() for e in self.e[:3]]
        if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}', name):
            w2kui.msgbox(d, 'The user name must begin with a small letter and may contain small letters, digits, "-" and "_".', TITLE, 'error')
            self.e[0].grab_focus()
            return
        if not same(d, *self.e[3:]) or not given(d, self.e[3]):
            return
        d.set_sensitive(False)

        def done(ok):
            d.set_sensitive(True)
            if not ok:
                again(*self.e[3:])
                return
            for e in self.e:
                e.set_text('')
            for c in (258, 1078, 260):
                g.check(c, False)
            g.check(257, True)
            self.e[0].grab_focus()
        self.view.job({'do': 'user-add', 'name': name, 'full': full, 'desc': desc, 'password': self.e[3].get_text(),
                       'fixed': g.check(258), 'disabled': g.check(260), 'must': g.check(257), 'never': g.check(1078)}, done, d,
                      'The following error occurred while attempting to create the user %s on computer %s:\n\n' % (name, w2kui.computer_name()))


class UserProperties(w2kui.PropertySheet):
    def __init__(self, view, p):
        super().__init__(view.win, called(p) + ' Properties', width=398, height=423)
        self.view, self.p = view, p
        own = p.pw_uid != 0
        self.off = own and disabled(p)
        g = tpl.page(self, 'localsec', 115)
        tpl.icon(g, 1177, w2kicons.surface('user', 32))
        g.text(1174, called(p))
        self.full, self.desc, self.c_fix, self.c_off = (g.w[c] for c in (1030, 1171, 258, 260))
        self.full.set_text(p.pw_gecos.split(',')[0] if p.pw_uid else '')
        self.desc.set_text(description(p))
        self.c_off.set_active(self.off)
        self.c_must, self.c_never, self.c_lock = (g.w[c] for c in (257, 1078, 1165))
        for c in (self.c_fix, self.c_never):         # only administrators can read these two: grey until somebody sets them
            c.set_inconsistent(own)
        self.c_must.set_active(account(p, 'PasswordMode') == 1)
        self.locked = own and bool(acctpolicy.locked_out(p.pw_name))
        self.c_lock.set_active(self.locked)
        self.c_lock.set_sensitive(self.locked)       # only the system locks an account out; here the lockout ends
        for w in (self.full, self.desc, self.c_off):
            w.set_sensitive(own)
        for w in (self.full, self.desc):
            w.connect('changed', self.changed)
        for w in (self.c_fix, self.c_never):
            w.connect('toggled', lambda c: c.set_inconsistent(False))
        for w in (self.c_fix, self.c_off, self.c_must, self.c_never, self.c_lock):
            w.connect('toggled', self.changed)
        one_or_other(g, own)
        self.ages = self.asked()
        try:
            self.primary = grp.getgrgid(p.pw_gid).gr_name
        except KeyError:
            self.primary = None
        self.was = {x.gr_name for x in grp.getgrall() if p.pw_name in x.gr_mem}
        self.now = set(self.was)
        q = self.prof = tpl.page(self, 'localsec', 116)
        q.check(1013, True)
        q.text(1032, 'C:' + p.pw_dir.replace('/', '\\'))
        for c in (1031, 1012, 1001, 1034):               # profiles on a server: nothing of this system reads them
            q.sensitive(c, False)
        self.script = logonhours.script(p.pw_name)
        q.text(1033, self.script)
        for c in (1013, 1032, 1033):
            q.sensitive(c, own)
        q.watch(self.changed)
        self.tv, lst = members_list('group')
        m = tpl.page(self, 'localsec', 120, custom={1189: lst})
        m.click(1168, self.add_names)
        m.click(1169, self.take_out)
        m.sensitive(1168, own)
        self.b_rem = m.w[1169]
        self.tv.get_selection().connect('changed', lambda *_: self.b_rem.set_sensitive(own and bool({REAL.get(n, n) for n in self.tv.chosen()} & self.now)))
        self.nb.reorder_child(m, 1)                  # General, Member Of, Profile
        self.fill()
        self.on_apply = self.commit
        self.show_all()
        self.apply.set_sensitive(False)

    def fill(self):
        self.tv.fill(sorted({shown(n) for n in self.now} | ({'Users' if self.primary == self.p.pw_name and self.p.pw_uid else shown(self.primary)} if self.primary and self.p.pw_uid else {'Administrators'}), key=str.lower))
        self.b_rem.set_sensitive(False)

    def add_names(self):
        new = pick(self, 'Select Groups', 'group', [shown(g.gr_name) for g in groups() if g.gr_name not in self.now | {self.primary}])
        if new:
            self.now |= {REAL.get(n, n) for n in new}
            self.fill()
            self.changed()

    def take_out(self):
        self.now -= {REAL.get(n, n) for n in self.tv.chosen()}
        self.fill()
        self.changed()

    def asked(self):
        """User cannot change password, must change it, never expires; None = nobody has touched the box"""
        return tuple(None if c.get_inconsistent() else c.get_active() for c in (self.c_fix, self.c_must, self.c_never))

    def commit(self):
        """OK and Apply: the sheet closes only after the system has taken the change."""
        n = self.p.pw_name
        jobs = []
        old = (self.p.pw_gecos.split(',')[0], description(self.p), self.ages, self.off)
        new = (self.full.get_text().strip(), self.desc.get_text().strip(), self.asked(), self.c_off.get_active())
        if self.p.pw_uid and new != old:
            fixed, must, never = new[2]
            jobs.append({'do': 'user-set', 'name': n, 'full': new[0], 'desc': new[1], 'fixed': fixed, 'disabled': new[3], 'must': must, 'never': never})
        if self.locked and not self.c_lock.get_active():
            jobs.append({'do': 'user-unlock', 'name': n})
        path = self.prof.text(1032).strip().rstrip('\\/')
        home = re.sub(r'^[Cc]:', '', path).replace('\\', '/')
        if self.p.pw_uid and home != self.p.pw_dir:
            jobs.append({'do': 'user-home', 'name': n, 'home': home})
        script = self.prof.text(1033).strip()
        if self.p.pw_uid and script != self.script:
            jobs.append({'do': 'user-script', 'name': n, 'script': script})
        if self.now != self.was:
            jobs.append({'do': 'members', 'add': [[n, g] for g in sorted(self.now - self.was)], 'remove': [[n, g] for g in sorted(self.was - self.now)]})
        if jobs:                                     # one request: the password is asked once
            ok, err = wait(ask_helper, {'do': 'several', 'jobs': jobs})
            if not ok:
                fail(self, err)
                self.view.refresh()
                return False
        self.was, self.script = set(self.now), script
        self.p, self.off, self.ages = pwd.getpwnam(n), new[3], new[2]
        self.locked = self.locked and self.c_lock.get_active()
        self.c_lock.set_sensitive(self.locked)
        self.view.refresh()
        return True


def wait(fn, *args):
    """Run fn in a thread and keep the windows drawing until it is done."""
    out, loop = [], GLib.MainLoop()
    w2kui.bg(fn, lambda r: (out.append(r if isinstance(r, tuple) else (False, str(r))), loop.quit()), *args)
    loop.run()
    return out[0]


class GroupBase:
    """The list of members with Add and Remove, for both windows below"""

    def members(self, page):
        self.b_rem = page.w[1169]
        page.click(1168, self.add_names)
        page.click(1169, self.take_out)
        self.tv.get_selection().connect('changed', lambda *_: self.b_rem.set_sensitive(bool(self.tv.chosen())))

    def fill(self):
        self.tv.fill(sorted(self.now))
        self.b_rem.set_sensitive(False)

    def add_names(self):
        new = pick(self.box(), 'Select Users or Groups', 'user', [p.pw_name for p in users() if p.pw_uid and p.pw_name not in self.now])
        if new:
            self.now |= set(new)
            self.fill()
            self.edited()

    def take_out(self):
        self.now -= set(self.tv.chosen())
        self.fill()
        self.edited()


class GroupProperties(w2kui.PropertySheet, GroupBase):
    """localsec.dll 121"""

    def __init__(self, view, g):
        self.view, self.g = view, g
        super().__init__(view.win, shown(g.gr_name) + ' Properties', width=398, height=423)
        self.tv, lst = members_list('user')
        p = tpl.page(self, 'localsec', 121, custom={1022: lst})
        tpl.icon(p, 1178, w2kicons.surface('group', 32))
        p.text(1174, shown(g.gr_name))
        p.text(1171, GROUPS.get(g.gr_name, ''))
        p.w[1171].set_editable(False)                # the system keeps no text for a group
        p.w[1171].get_style_context().add_class('w2k-readonly-box')
        self.was = {n for n in g.gr_mem if '\\' not in n} | far_members(g.gr_name)
        self.now = set(self.was)
        self.members(p)
        self.fill()
        self.on_apply = self.commit
        self.show_all()
        self.apply.set_sensitive(False)

    def box(self):
        return self

    def edited(self):
        self.changed()

    def commit(self):
        n = self.g.gr_name
        if self.now != self.was:
            ok, err = wait(ask_helper, {'do': 'members', 'add': [[u, n] for u in sorted(self.now - self.was)],
                                        'remove': [[u, n] for u in sorted(self.was - self.now)]})
            if not ok:
                fail(self, err)
                return False
            self.was = set(self.now)
        self.view.refresh()
        return True


class NewGroup(GroupBase):
    """localsec.dll 1114. It stays open, empty, for the next group."""

    def __init__(self, view):
        self.view = view
        self.tv, lst = members_list('user')
        d = self.d = tpl.dlg(view.win, 'localsec', 1114, custom={1022: lst})
        d.set_modal(False)
        p = d.page
        self.name = p.w[1174]
        self.name.set_max_length(32)
        p.sensitive(1171, False)                     # the system keeps no text for a group
        self.was, self.now = set(), set()
        self.members(p)
        p.click(1170, self.create)
        p.w[1170].grab_default()
        self.name.connect('changed', lambda *_: p.sensitive(1170, bool(self.name.get_text().strip())))
        p.sensitive(1170, False)
        d.connect('response', lambda *_: d.destroy())
        d.connect('delete-event', busy)
        self.fill()
        d.show_all()

    def box(self):
        return self.d

    def edited(self):
        pass

    def create(self):
        d, n = self.d, self.name.get_text().strip()
        if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}', n):
            w2kui.msgbox(d, 'The group name must begin with a small letter and may contain small letters, digits, "-" and "_".', TITLE, 'error')
            self.name.grab_focus()
            return
        d.set_sensitive(False)
        ok, err = wait(ask_helper, {'do': 'group-add', 'name': n, 'members': sorted(self.now)})      # one step: the password is asked once
        d.set_sensitive(True)
        if not ok:
            fail(d, err)
            return
        self.view.refresh()
        self.name.set_text('')
        self.was, self.now = set(), set()
        self.fill()
        self.name.grab_focus()


def make_node():
    return mmc.Node(TITLE, 'lusrmgr', help_text=HELP, children=[
        mmc.Node('Users', 'folder', view=UsersView, children=[], help_text=HELP), mmc.Node('Groups', 'folder', view=GroupsView, children=[], help_text=HELP)])
