"""The Security page of a file or folder (rshx32.dll on aclui.dll, dialogs 103, 104, 108): the real rights of the file system.

ext4 and btrfs know three rights (read, write, execute) for the owner, a group, everybody and, through access control lists,
any other user or group. They have no refusals, so the Deny column is grey. "Full Control" has the right to change the rights,
which only the owner has. Only the owner's own files can be changed here; other people's are shown until he takes them on the
Owner page: ment2k-owner-helper does that, and asks for an administrator's password every time."""
import json
import os
import pwd
import grp
import re
import stat
import subprocess

from gi.repository import Gio
from cplbase import DRY, GLib, Gtk, cpl, log, message
from aclui import AclPage, Entry, EVERYONE, names_view, picture, shown
from sharing import shown_path, yes
from w2kdlg import DlgPage, S, add_page, fit_sheet

R, W_, X, P = 4, 2, 1, 8                                    # P: may change the rights (the owner)
FILE = [('Full Control', 15), ('Modify', 7), ('Read & Execute', 5), ('Read', 4), ('Write', 2)]
FOLDER = [('Full Control', 15), ('Modify', 7), ('Read & Execute', 5), ('List Folder Contents', 5), ('Read', 4), ('Write', 2)]
WITH_RIGHTS = ('ext2', 'ext3', 'ext4', 'btrfs', 'xfs', 'f2fs', 'overlay', 'tmpfs', 'zfs')
TITLE = 'Security'
OWNER = '/usr/local/libexec/ment2k-owner-helper'


def possible(path):
    """FAT, NTFS and network drives keep no rights here: Windows has no Security page on FAT either."""
    p = subprocess.run(['findmnt', '-no', 'FSTYPE', '--target', path], capture_output=True, text=True)
    return p.stdout.strip().split('\n')[-1] in WITH_RIGHTS and not os.path.islink(path)


def bits(t):
    return R * (t[0] == 'r') | W_ * (t[1] == 'w') | X * (t[2] in 'xst')


def word(v):
    return ('r' if v & R else '-') + ('w' if v & W_ else '-') + ('x' if v & X else '-')


def read(path):
    """({who: bits}, stat); private groups (only their own user) are left out"""
    st = os.stat(path)
    out = subprocess.run(['getfacl', '-pE', '--', path], capture_output=True, text=True)
    rows, mask = {}, 7
    lines = [l.split(':') for l in out.stdout.splitlines() if l and l[0] not in '#d']
    if out.returncode or len(lines) < 3:
        m = st.st_mode
        lines = [['user', '', stat.filemode(m)[1:4]], ['group', '', stat.filemode(m)[4:7]], ['other', '', stat.filemode(m)[7:10]]]
    for k, _n, v in lines:
        if k == 'mask':
            mask = bits(v)
    for k, n, v in lines:
        n = re.sub(r'\\(\\|[0-7]{3})', lambda m: '\\' if m.group(1) == '\\' else chr(int(m.group(1), 8)), n)      # as getfacl writes KESTREL\ann
        b = bits(v)
        if k == 'user':
            who = 'user:' + (n or name_of(st.st_uid))
            rows[who] = b & mask if n else b | P
        elif k == 'group':
            n = n or group_of(st.st_gid)
            if not private(n):
                rows['group:' + n] = b & mask
        elif k == 'other' and b:
            rows[EVERYONE] = b
    return rows, st


def name_of(uid):
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return str(uid)


def group_of(gid):
    try:
        return grp.getgrgid(gid).gr_name
    except KeyError:
        return str(gid)


def private(g):
    try:
        x, u = grp.getgrnam(g), pwd.getpwnam(g)
        return x.gr_gid == u.pw_gid and not set(x.gr_mem) - {g}
    except KeyError:
        return False


def spec(change, st, folder, deep=False):
    """arguments of setfacl for {who: bits or None}; the owner and the owning group are not named entries"""
    put, gone = [], []
    for who, v in change.items():
        kind, _, n = who.partition(':')
        me = kind == 'user' and n == name_of(st.st_uid) or kind == 'group' and n == group_of(st.st_gid)
        t = word((v or 0) & 7)
        if deep and v and v & X:                              # programs and folders only, not every document
            t = t[:2] + 'X'
        n = n.replace('\\', '\\134')
        if who == EVERYONE:
            put.append('o::' + t)
        elif me:
            put.append('%s::%s' % (kind[0], t))
        elif v is None:
            gone.append('%s:%s' % (kind[0], n))
        else:
            put.append('%s:%s:%s' % (kind[0], n, t))
    if folder:                                                # what is made in here later gets the same
        put += ['d:' + x for x in put if x[1:3] != '::'] if any(x[1:3] != '::' for x in put) else []
        gone += ['d:' + x for x in gone]
    return (['-m', ','.join(put)] if put else []) + (['-x', ','.join(gone)] if gone else [])


def setfacl(args, path):
    if DRY:
        log('would run setfacl', args, path)
        return ''
    p = subprocess.run(['setfacl'] + args + ['--', path], capture_output=True, text=True)
    return p.stderr.strip() if p.returncode else ''


class SecurityPage(AclPage):
    def __init__(self, path, folder, changed):
        self.path, self.folder = path, folder
        self.was, self.st = read(path)
        self.own = 'user:' + name_of(self.st.st_uid)
        super().__init__(FOLDER if folder else FILE, [Entry(w, v) for w, v in self.was.items()], R | X, changed, can_deny=False,
                         editable=self.st.st_uid == os.getuid(), title=TITLE, keep=lambda e: e.who == self.own, limit=lambda e: P)
        o = self.outer[1005]
        o.set_no_show_all(False)
        self.click(1005, lambda: Advanced(self))

    def rows(self):
        every = next((e.allow for e in self.entries if e.who == EVERYONE), 0) & 7
        return {e.who: e.allow | every for e in self.entries}        # as in Windows: what everybody may, everyone listed may too

    def apply(self):
        """False: the window stays open"""
        now, top = self.rows(), self.get_toplevel()
        change = {w: v for w, v in now.items() if v != self.was.get(w)}
        change.update({w: None for w in self.was if w not in now})
        if not change:
            return True
        if not now[self.own] & R and not yes(top, 'You have denied everyone access to %s.  No one will be able to access %s and only the owner will be able '
                                             'to change the permissions.\n\nDo you wish to continue?' % ((os.path.basename(self.path),) * 2), TITLE):
            return False
        deep = False
        if self.folder:
            deep = self.ask_deep()
            if deep is None:
                return False
        bad = setfacl(spec(change, self.st, self.folder), self.path)
        if not bad and deep:
            bad = self.inside(change)
        if bad:
            message(top, S('aclui', 17).replace('%n%n%1', '\n\n' + bad).replace('%2', self.path), Gtk.MessageType.ERROR, TITLE)
            return False
        self.way_in([w for w, v in change.items() if v and w not in (EVERYONE, self.own)])
        self.was, self.st = read(self.path)
        self.entries[:] = [Entry(w, v) for w, v in self.was.items()]
        self.fill()
        return True

    def new_owner(self):
        """the owner has changed: read everything again; what was changed here and not stored yet stays"""
        now = self.rows()
        mine = {w: now.get(w) for w in set(now) | set(self.was) if now.get(w) != self.was.get(w) and w != self.own}
        self.was, self.st = read(self.path)
        self.own, self.editable = 'user:' + name_of(self.st.st_uid), self.st.st_uid == os.getuid()
        rows = dict(self.was)
        if self.editable:
            for w, v in mine.items():
                if v is None and w != self.own:
                    rows.pop(w, None)
                elif v is not None:
                    rows[w] = v
        self.entries[:] = [Entry(w, v) for w, v in rows.items()]
        self.fill()

    def inside(self, change):
        """everything below that belongs to this user; files and folders with a leading dot (settings, keys) are left alone"""
        bad = ''
        for d, dirs, files in os.walk(self.path):
            dirs[:] = [n for n in dirs if not n.startswith('.') and not os.path.islink(os.path.join(d, n))]
            for n in dirs + [n for n in files if not n.startswith('.')]:
                p = os.path.join(d, n)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if st.st_uid == os.getuid() and not stat.S_ISLNK(st.st_mode):
                    bad = setfacl(spec(change, st, stat.S_ISDIR(st.st_mode), True), p) or bad
        return bad

    def ask_deep(self):
        d = Gtk.Dialog(title='Security', transient_for=self.get_toplevel(), modal=True)
        d.set_resizable(False)
        box = d.get_content_area()
        box.set_border_width(11)
        box.set_spacing(8)
        a = Gtk.RadioButton.new_with_label(None, 'Apply changes to this folder only')
        b = Gtk.RadioButton.new_with_label_from_widget(a, 'Apply changes to this folder, subfolders and files')
        for w in (cpl.label('Do you want to apply this change to this folder only, or do you want to apply it to all subfolders and files as well?',
                            wrap=True, width=54), a, b):
            box.pack_start(w, False, False, 0)
        for t, r in (('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL)):
            d.add_button(t, r).set_size_request(75, 23)
        d.set_default_response(Gtk.ResponseType.OK)
        d.show_all()
        ok, deep = d.run() == Gtk.ResponseType.OK, b.get_active()
        d.destroy()
        return deep if ok else None

    def way_in(self, who):
        """Windows lets everybody pass through folders they may not open ("Bypass traverse checking"); here each folder above
        must allow it. Asks before it changes one of them, and only the right to pass is given, not to look inside."""
        shut, d = [], os.path.dirname(self.path)
        while who and d != '/':
            rows, st = read(d)
            for w in who:
                if not (rows.get(w, 0) | rows.get(EVERYONE, 0)) & X:
                    shut.append((d, w, st))
            d = os.path.dirname(d)
        if not shut:
            return
        names = ', '.join(sorted({shown(w) for _d, w, _s in shut}))
        if any(st.st_uid != os.getuid() for _d, _w, st in shut):
            message(self.get_toplevel(), '%s cannot reach this folder yet, because a folder above it does not let them through.' % names,
                    Gtk.MessageType.WARNING, TITLE)
        elif yes(self.get_toplevel(), '%s cannot reach this item yet, because these folders do not let them through:\n\n%s\n\nLet them pass through? They '
                 'still cannot see what else is in there.' % (names, '\n'.join(sorted({os.path.basename(d) for d, _w, _s in shut}))), TITLE):
            for d, w, _s in shut:
                kind, _, n = w.partition(':')
                bad = setfacl(['-m', '%s:%s:--x' % (kind[0], n.replace('\\', '\\134'))], d)
                if bad:
                    message(self.get_toplevel(), bad, Gtk.MessageType.ERROR, TITLE)


class Advanced(cpl.Sheet):
    """Access Control Settings for NAME: every entry in words, and the owner"""

    def __init__(self, page):
        super().__init__(S('aclui', 33).replace('%1', os.path.basename(page.path)), 'ment2k-share', parent=page.get_toplevel(), apply_cb=self.on_apply)
        rights = {b: t for t, b in reversed(page.rights)}
        store = Gtk.ListStore(str, object, str, str, str, str)
        try:                                            # rights that new files in the folder get as well
            deep = subprocess.run(['getfacl', '-pdc', '--', page.path], capture_output=True, text=True).stdout.strip()
        except OSError:
            deep = ''
        for e in page.entries:
            v = e.allow
            text = rights.get(v if v & 7 == 7 else v & 7) or ' + '.join(t for t, b in (('Read', R), ('Write', W_), ('Execute', X)) if v & b) or 'None'
            store.append([e.who, picture(e.who), 'Allow', e.name, text, ('This folder, subfolders and files' if deep else 'This folder only') if page.folder else 'This object only'])
        a = DlgPage('aclui', '104', custom={2001: lambda _c: cpl.sunken(names_view(store, [('Type', 60), ('Name', 160), ('Permission', 110), ('Apply to', 110)]))})
        for i in (2002, 2003, 2004, 2005, 2006, 2008):       # changed on the Security page itself
            a.hide(i)
        a.w[2007].get_buffer().set_text(S('aclui', 66))
        add_page(self, a)
        self.owner = OwnerPage(page, self.changed)
        add_page(self, self.owner)
        fit_sheet(self)
        self.show_all()

    def on_apply(self):
        """False: the window stays open"""
        if not self.owner.apply():
            return False
        self.apply.set_sensitive(False)
        return True

    def on_ok(self):
        if not self.apply.get_sensitive() or self.on_apply():
            self.destroy()


ADMINS = 'group:sudo'                                       # Explorer's word for the system's own account, as in its Owner column


def give(parent, path, to, deep):
    """(exit code, text) of the root part"""
    ask = json.dumps({'path': os.path.realpath(path), 'to': to, 'deep': deep})
    if DRY:
        log('would run', OWNER, ask)
        return 0, ''
    try:
        p = Gio.Subprocess.new(['pkexec', OWNER], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDERR_PIPE)
    except GLib.Error as e:
        return 1, e.message
    loop, got = GLib.MainLoop(), []

    def done(q, res):
        try:
            err = q.communicate_utf8_finish(res)[2]
        except GLib.Error as e:
            err = e.message
        got.append((q.get_exit_status() if q.get_if_exited() else 1, (err or '').strip()))
        loop.quit()
    p.communicate_utf8_async(ask, None, done)
    parent.set_sensitive(False)
    loop.run()
    parent.set_sensitive(True)
    return got[0]


class OwnerPage(DlgPage):
    """As in Windows 2000 a file can be taken by the user who is logged on or given to Administrators, to nobody else."""

    def __init__(self, page, changed):
        self.sec = page
        self.store = Gtk.ListStore(str, object, str)
        for to, who in (('administrators', ADMINS), ('me', 'user:' + GLib.get_user_name())):
            self.store.append([to, picture(who), shown(who)])
        super().__init__('aclui', '108', custom={5002: self._list})
        self.changed = changed
        self.hide(5003)
        label = next((w for w in self.get_children() if isinstance(w, Gtk.Label) and 'owner to' in w.get_text()), None)
        if label is not None:
            label.set_mnemonic_widget(self.tv)
        css = Gtk.CssProvider()                                 # a field that can only be read is grey (Microsoft's own picture of this page)
        css.load_from_data(b'entry { background-color: #d4d0c8; background-image: none; }')
        self.w[5001].get_style_context().add_provider(css, 900)
        if not page.folder:
            self.hide(5004)
        self.free = os.path.exists(OWNER) and subprocess.run([OWNER, 'check', os.path.realpath(page.path)], capture_output=True).returncode == 0
        for i in (5002, 5004, 5006):
            self.sensitive(i, self.free)
        self.tv.get_selection().connect('changed', lambda *_: GLib.idle_add(self.look))      # after came()
        if page.folder:
            self.on(5004, 'toggled', lambda *_: self.look())
        self.show_owner()

    def _list(self, _c):
        """nothing is chosen at first; the letter of "Change owner to:" and Tab go to the list itself"""
        self.tv = tv = names_view(self.store, [('Name', 0)])
        tv.get_selection().set_mode(Gtk.SelectionMode.SINGLE)

        def came(*_):
            if tv.get_selection().count_selected_rows() == 0:
                GLib.idle_add(lambda: tv.get_selection() and tv.get_selection().unselect_all())
            return False
        tv.connect('focus-in-event', came)
        return cpl.sunken(tv)

    def show_owner(self):
        uid = self.sec.st.st_uid
        self.text(5001, shown(ADMINS if uid == 0 else 'user:' + name_of(uid)))

    def wish(self):
        """'me', 'administrators' or None; without a line chosen the tick alone hands on the owner the folder has"""
        m, it = self.tv.get_selection().get_selected()
        if it:
            return m[it][0]
        if self.deep():
            return {0: 'administrators', os.getuid(): 'me'}.get(self.sec.st.st_uid)

    def deep(self):
        return bool(self.sec.folder and self.w[5004].get_active())

    def look(self):
        if self.tv.get_selection() and self.wish():             # None: called late, OK has closed the window
            self.changed()

    def apply(self):
        to, top = self.wish(), self.get_toplevel()
        if not to:
            return True
        if not self.deep() and self.sec.st.st_uid == (0 if to == 'administrators' else os.getuid()):
            return True                                         # it is his already
        rc, text = give(top, self.sec.path, to, self.deep())
        if rc in (126, 127):                                    # the question was closed
            return False
        self.sec.new_owner()
        self.show_owner()
        if rc:
            if rc == 3:
                d = json.loads(text)
                text = '%s\n%s' % (shown_path(d['first'][0]), d['first'][1])
            message(top, S('aclui', 29).replace('%n%n%1', '\n\n' + text).replace('%2', os.path.basename(self.sec.path)), Gtk.MessageType.ERROR, TITLE)
            return False
        self.tv.get_selection().unselect_all()
        if self.sec.folder:
            self.w[5004].set_active(False)
        return True
