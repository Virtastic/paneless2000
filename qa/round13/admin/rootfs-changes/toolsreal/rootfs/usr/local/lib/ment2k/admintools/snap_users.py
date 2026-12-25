"""Local Users and Groups (localsec.dll): the accounts and groups of this computer, really changed.

Reading needs no rights (/etc/passwd, /etc/group, accounts service). Every change goes through
ment2k-lusrmgr-helper with the password prompt; the request, and so a password, travels on standard input."""
import grp
import json
import pwd
import re
import subprocess

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

import mmc  # noqa: E402
import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

HELPER = '/usr/local/libexec/ment2k-lusrmgr-helper'
TITLE = 'Local Users and Groups'
HELP = (TITLE + '\n\nUsers and groups that can use this computer. New User, New Group, Set Password, Delete and the Properties '
        'change the real accounts of the system; it asks for an administrator password each time. A deleted user\'s folder is kept.')


def _table():
    d = {}
    try:
        with open('/usr/share/ment2k/groups.tsv', encoding='utf-8') as f:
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
MUST = 'This computer\'s logon screen cannot ask for a new password'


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
    try:
        bus, name = Gio.bus_get_sync(Gio.BusType.SYSTEM, None), 'org.freedesktop.Accounts'
        path = bus.call_sync(name, '/org/freedesktop/Accounts', name, 'FindUserById', GLib.Variant('(x)', (p.pw_uid,)), None, 0, 3000, None).unpack()[0]
        return bool(bus.call_sync(name, path, 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', (name + '.User', 'Locked')),
                                  None, 0, 3000, None).unpack()[0])
    except GLib.Error:
        return False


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
        return [('_New Group...', lambda: GroupDialog(self), True), mmc.SEP, ('_Add to Group...', self.properties, g is not None), mmc.SEP,
                ('_Delete', self.delete, g is not None and 1000 <= g.gr_gid < 60000)]

    def properties(self):
        g = self.selected()
        if g is not None:
            GroupDialog(self, g)

    def delete(self):
        g = self.selected()
        if w2kui.msgbox(self.win, 'Each group is represented by a unique identifier which is independent of the group name. Once this group '
                        'is deleted, even creating an identically named group in the future will not restore access to resources.\n\nAre you '
                        'sure you want to delete the group %s?' % shown(g.gr_name), TITLE, 'warning', ('_Yes', '_No'), 1) == 0:
            self.job({'do': 'group-delete', 'name': g.gr_name})


# ---------------------------------------------------------------- dialogs
def buttons(d, names):
    row = Gtk.Box(spacing=6, halign=Gtk.Align.END, margin_top=6)
    for i, n in enumerate(names):
        b = w2kui.button(n, lambda i=i: d.response(i))
        row.pack_start(b, False, False, 0)
        if i == 0:
            b.set_can_default(True)
            d.set_default(b)
            d.first = b
    return row


def body(box, *widgets):
    d = box.get_toplevel()
    d.get_action_area().set_no_show_all(True)        # our own row of buttons is part of the body
    d.get_action_area().hide()
    d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
    box.set_spacing(8)
    for m in ('start', 'end', 'top', 'bottom'):
        getattr(box, 'set_margin_' + m)(10)
    for w in widgets:
        box.pack_start(w, isinstance(w, Gtk.ScrolledWindow), True, 0)


def check(text, on=False, sensitive=True, tip=None):
    c = Gtk.CheckButton.new_with_mnemonic(text)
    c.set_active(on)
    c.set_sensitive(sensitive)
    if tip:
        c.set_tooltip_text(tip)
    return c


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


def pick(parent, title, icon, names):
    """Select Users or Groups: the chosen names."""
    d = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    d.set_default_size(360, 300)
    tv = names_list(icon)
    tv.fill(names)
    tv.connect('row-activated', lambda *_: d.response(0))
    body(d.get_content_area(), w2kui.grid_rows([('_Look in:', w2kui.ro_entry(w2kui.computer_name()))], col0=60), w2kui.white_scroller(tv, 340, 200),
         buttons(d, ('OK', 'Cancel')))
    d.show_all()
    out = tv.chosen() if d.run() == 0 else []
    d.destroy()
    return out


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
        g.check(1078, True)
        for cid in (257, 1078):                          # nothing behind these two here
            g.sensitive(cid, False)
        g.w[257].set_tooltip_text(MUST)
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
            g.check(258, False)
            g.check(260, False)
            self.e[0].grab_focus()
        self.view.job({'do': 'user-add', 'name': name, 'full': full, 'desc': desc, 'password': self.e[3].get_text(),
                       'fixed': g.check(258), 'disabled': g.check(260)}, done, d,
                      'The following error occurred while attempting to create the user %s on computer %s:\n\n' % (name, w2kui.computer_name()))


class UserProperties(w2kui.PropertySheet):
    def __init__(self, view, p):
        super().__init__(view.win, called(p) + ' Properties', width=370, height=420)
        self.view, self.p = view, p
        own = p.pw_uid != 0
        self.off = own and disabled(p)
        g = self.page('General')
        g.pack_start(w2kui.header_row('user', 32, called(p)), False, False, 0)
        g.pack_start(w2kui.hsep(), False, False, 0)
        self.full, self.desc = Gtk.Entry(), Gtk.Entry()
        self.full.set_text(p.pw_gecos.split(',')[0] if p.pw_uid else '')
        self.desc.set_text(description(p))
        self.c_fix, self.c_off = check('_User cannot change password'), check('Account is disa_bled', self.off)
        self.c_fix.set_inconsistent(own)             # only administrators can read it: grey until somebody sets it
        for w in (self.full, self.desc):
            w.connect('changed', self.changed)
            w.set_sensitive(own)
        g.pack_start(w2kui.grid_rows([('_Full name:', self.full), ('_Description:', self.desc)], col0=80), False, False, 0)
        for w in (check('User _must change password at next logon', False, False, MUST), self.c_fix, check('_Password never expires', True, False),
                  self.c_off, check('Account is _locked out', False, False)):
            g.pack_start(w, False, False, 0)
        for w in (self.c_fix, self.c_off):
            w.set_sensitive(own)
            w.connect('toggled', self.changed)
        self.c_fix.connect('toggled', lambda c: c.set_inconsistent(False))
        m = self.page('Member Of')
        m.pack_start(w2kui.label('Member of:'), False, False, 0)
        try:
            self.primary = grp.getgrgid(p.pw_gid).gr_name
        except KeyError:
            self.primary = None
        self.was = {x.gr_name for x in grp.getgrall() if p.pw_name in x.gr_mem}
        self.now = set(self.was)
        self.tv = names_list('group')
        m.pack_start(w2kui.white_scroller(self.tv, -1, 220), True, True, 0)
        row = Gtk.Box(spacing=6)
        self.b_rem = w2kui.button('_Remove', self.remove)
        b = w2kui.button('A_dd...', self.add)
        b.set_sensitive(own)
        row.pack_start(b, False, False, 0)
        row.pack_start(self.b_rem, False, False, 0)
        m.pack_start(row, False, False, 0)
        self.tv.get_selection().connect('changed', lambda *_: self.b_rem.set_sensitive(own and bool({REAL.get(n, n) for n in self.tv.chosen()} & self.now)))
        q = self.prof = tpl.page(self, 'localsec', 116)
        q.check(1013, True)
        q.text(1032, 'C:' + p.pw_dir.replace('/', '\\'))
        for c in (1031, 1033, 1012, 1001, 1034):         # profiles on a server, logon scripts: nothing of this system reads them
            q.sensitive(c, False)
        for c in (1013, 1032):
            q.sensitive(c, own)
        q.watch(self.changed)
        self.fill()
        self.on_apply = self.commit
        self.show_all()
        self.apply.set_sensitive(False)

    def fill(self):
        self.tv.fill(sorted({shown(n) for n in self.now} | ({'Users' if self.primary == self.p.pw_name and self.p.pw_uid else shown(self.primary)} if self.primary and self.p.pw_uid else {'Administrators'}), key=str.lower))
        self.b_rem.set_sensitive(False)

    def add(self):
        new = pick(self, 'Select Groups', 'group', [shown(g.gr_name) for g in groups() if g.gr_name not in self.now | {self.primary}])
        if new:
            self.now |= {REAL.get(n, n) for n in new}
            self.fill()
            self.changed()

    def remove(self):
        self.now -= {REAL.get(n, n) for n in self.tv.chosen()}
        self.fill()
        self.changed()

    def commit(self):
        """OK and Apply: the sheet closes only after the system has taken the change."""
        n = self.p.pw_name
        jobs = []
        old = (self.p.pw_gecos.split(',')[0], description(self.p), None, self.off)
        new = (self.full.get_text().strip(), self.desc.get_text().strip(), None if self.c_fix.get_inconsistent() else self.c_fix.get_active(),
               self.c_off.get_active())
        if self.p.pw_uid and new != old:
            jobs.append({'do': 'user-set', 'name': n, 'full': new[0], 'desc': new[1], 'fixed': new[2], 'disabled': new[3]})
        path = self.prof.text(1032).strip().rstrip('\\/')
        home = re.sub(r'^[Cc]:', '', path).replace('\\', '/')
        if self.p.pw_uid and home != self.p.pw_dir:
            jobs.append({'do': 'user-home', 'name': n, 'home': home})
        if self.now != self.was:
            jobs.append({'do': 'members', 'add': [[n, g] for g in sorted(self.now - self.was)], 'remove': [[n, g] for g in sorted(self.was - self.now)]})
        for j in jobs:
            ok, err = wait(ask_helper, j)
            if not ok:
                fail(self, err)
                self.view.refresh()
                return False
        self.was = set(self.now)
        self.p, self.off = pwd.getpwnam(n), new[3]
        self.view.refresh()
        return True


def wait(fn, *args):
    """Run fn in a thread and keep the windows drawing until it is done."""
    out, loop = [], GLib.MainLoop()
    w2kui.bg(fn, lambda r: (out.append(r if isinstance(r, tuple) else (False, str(r))), loop.quit()), *args)
    loop.run()
    return out[0]


class GroupDialog(w2kui.PropertySheet):
    """New Group (g is None) and the General page of a group's properties."""

    def __init__(self, view, g=None):
        self.view, self.g = view, g
        super().__init__(view.win, (shown(g.gr_name) + ' Properties') if g else 'New Group', width=370, height=380,
                         buttons=None if g else [('Cr_eate', self.create), ('Cl_ose', self.destroy)])
        p = self.page('General')
        if g:
            p.pack_start(w2kui.header_row('group', 32, shown(g.gr_name)), False, False, 0)
            p.pack_start(w2kui.hsep(), False, False, 0)
            rows = []
        else:
            self.nb.set_show_tabs(False)
            self.nb.set_show_border(False)
            self.name = Gtk.Entry(max_length=32)
            rows = [('_Group name:', self.name)]
        rows.append(('D_escription:', w2kui.ro_entry(GROUPS.get(g.gr_name, '') if g else '')))
        p.pack_start(w2kui.grid_rows(rows, col0=80), False, False, 0)
        p.pack_start(w2kui.label('Members:'), False, False, 0)
        self.tv = names_list('user')
        p.pack_start(w2kui.white_scroller(self.tv, -1, 180), True, True, 0)
        row = Gtk.Box(spacing=6)
        self.b_rem = w2kui.button('_Remove', self.remove)
        row.pack_start(w2kui.button('A_dd...', self.add), False, False, 0)
        row.pack_start(self.b_rem, False, False, 0)
        p.pack_start(row, False, False, 0)
        self.was = set(g.gr_mem) if g else set()
        self.now = set(self.was)
        self.tv.get_selection().connect('changed', lambda *_: self.b_rem.set_sensitive(bool(self.tv.chosen())))
        self.fill()
        self.on_apply = self.commit
        self.show_all()
        if g:
            self.apply.set_sensitive(False)

    def fill(self):
        self.tv.fill(sorted(self.now))
        self.b_rem.set_sensitive(False)

    def add(self):
        new = pick(self, 'Select Users', 'user', [p.pw_name for p in users() if p.pw_uid and p.pw_name not in self.now])
        if new:
            self.now |= set(new)
            self.fill()
            if self.g:
                self.changed()

    def remove(self):
        self.now -= set(self.tv.chosen())
        self.fill()
        if self.g:
            self.changed()

    def commit(self, name=None):
        n = name or self.g.gr_name
        if self.now != self.was:
            ok, err = wait(ask_helper, {'do': 'members', 'add': [[u, n] for u in sorted(self.now - self.was)],
                                        'remove': [[u, n] for u in sorted(self.was - self.now)]})
            if not ok:
                fail(self, err)
                return False
            self.was = set(self.now)
        self.view.refresh()
        return True

    def create(self):
        n = self.name.get_text().strip()
        if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}', n):
            w2kui.msgbox(self, 'The group name must begin with a small letter and may contain small letters, digits, "-" and "_".', TITLE, 'error')
            return
        ok, err = wait(ask_helper, {'do': 'group-add', 'name': n})
        if not ok:
            fail(self, err)
            return
        self.commit(n)
        self.name.set_text('')
        self.was, self.now = set(), set()
        self.fill()


def make_node():
    return mmc.Node(TITLE, 'lusrmgr', help_text=HELP, children=[
        mmc.Node('Users', 'folder', view=UsersView, children=[], help_text=HELP), mmc.Node('Groups', 'folder', view=GroupsView, children=[], help_text=HELP)])
