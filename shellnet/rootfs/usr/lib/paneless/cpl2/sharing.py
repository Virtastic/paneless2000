"""The Sharing page of a folder or drive (ntshrui.dll, dialog 1000), its Permissions, Caching Settings and New Share.

Samba shares the folders. /etc/samba/shares.json is the list; only paneless-share-helper writes it, through pkexec, which asks
for an administrator's password for every change. Nothing here ever keeps a password."""
import copy
import json
import os
import re

from gi.repository import Gio
from cplbase import DRY, Gtk, GLib, cpl, log, message
import w2kdlg
from aclui import AclPage, Entry, EVERYONE
from w2kdlg import DlgPage, S, add_page, fit_sheet

HELPER = '/usr/local/libexec/paneless-share-helper'
LIST = os.environ.get('PANELESS_SHARES', '/etc/samba/shares.json')
READ, CHANGE, FULL = 1, 3, 7
RIGHTS = [('Full Control', FULL), ('Change', CHANGE), ('Read', READ)]
WORD = {FULL: 'full', CHANGE: 'change', READ: 'read'}
E, W, Q = Gtk.MessageType.ERROR, Gtk.MessageType.WARNING, Gtk.MessageType.QUESTION
CACHE = (('manual', 'Manual Caching for Documents', 'Recommended for folders containing user documents.\n\nUsers must manually specify any files they '
          'want available when working offline.  To ensure proper file sharing, the server version of the file is always opened.'),
         ('documents', 'Automatic Caching for Documents', 'Recommended for folders containing user documents.\n\nOpened files are automatically '
          'downloaded and made available when working offline.  Older copies are automatically deleted to make way for newer and more recently accessed '
          'files.  To ensure proper file sharing, the server version of the file is always opened.'),
         ('programs', 'Automatic Caching for Programs', 'Recommended for folders with read-only data or run-from-the-network applications.\n\nFile '
          'sharing is not ensured.  Opened files are automatically downloaded and made available when working offline.  Older copies are automatically '
          'deleted to make way for newer and more recently accessed files.'))


def installed():
    return os.path.exists('/usr/sbin/smbd') and os.path.exists(HELPER)


def load():
    try:
        with open(LIST) as f:
            d = json.load(f)
        return {'on': bool(d.get('on', True)), 'shares': list(d.get('shares', [])), 'accounts': list(d.get('accounts', [])),
                'off': list(d.get('off', [])), 'remote': list(d.get('remote', []))}
    except (OSError, ValueError):
        return {'on': True, 'shares': [], 'accounts': [], 'off': [], 'remote': []}


def on_card(card):
    """Is File and Printer Sharing ticked for this network card?"""
    d = load()
    return d['on'] and card not in d['off']


def is_shared(path):
    return any(s['path'] == path for s in load()['shares'])


def shown_path(path):
    """C:\\home\\... as Explorer shows it"""
    import sys
    try:
        sys.path.append('/usr/lib/paneless-explorer')
        import shellns
        return shellns.to_win(path)
    except Exception as e:                               # Explorer is not there
        log('path: %s' % e)
        return path
    finally:
        sys.path.remove('/usr/lib/paneless-explorer')


def helper(jobs, parent=None):
    """Runs the jobs with one password question. (0 or the error number, text); the window stays alive meanwhile."""
    if DRY:
        log('would run', HELPER, [{k: v for k, v in j.items() if k != 'password'} for j in jobs])
        return 0, ''
    try:
        p = Gio.Subprocess.new(['pkexec', HELPER], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE)
    except GLib.Error as e:
        return 127, e.message
    loop, got = GLib.MainLoop(), []

    def done(q, res):
        try:
            _ok, out, err = q.communicate_utf8_finish(res)
        except GLib.Error as e:
            out, err = '', e.message
        got.append((q.get_exit_status() if q.get_if_exited() else 1, out, err))
        loop.quit()
    p.communicate_utf8_async(json.dumps({'do': 'many', 'jobs': jobs}), None, done)
    if parent is not None:
        parent.get_child().set_sensitive(False)          # not the window itself: a modal one would lose its hold on the keyboard and the mouse
    loop.run()
    if parent is not None:
        parent.get_child().set_sensitive(True)
    rc, out, err = got[0]
    return rc, out if rc == 0 else err.strip()


def failed(parent, rc, text, title='Sharing'):
    """Says what went wrong; nothing after Cancel in the password question."""
    if rc in (126, 127):
        if rc == 127:
            message(parent, 'Access is denied. Only an administrator can share folders on this computer.', E, title)
        return
    message(parent, text or 'An error occurred while trying to share the folder.', E, title)


def me():
    return GLib.get_user_name()


def ask_password(parent, why=None):
    """The logon password, once: Samba keeps a form of its own. '' = not now, None = Cancel."""
    d = Gtk.Dialog(title='Enter Network Password' if why else 'Sharing', transient_for=parent, modal=True)
    d.set_resizable(False)
    d.get_style_context().add_class('paneless-no-letter-keys')
    d.connect('realize', lambda w: w.get_window().set_functions(4 | 32))
    e = Gtk.Entry(visibility=False, activates_default=True, input_purpose=Gtk.InputPurpose.PASSWORD)
    box = d.get_content_area()
    box.set_border_width(11)
    box.set_spacing(10)
    text = cpl.label(why or 'Other computers open this folder with the name and password of a user of this computer. To allow this for "%s", '
                     'type your Windows password.\n\nIf you leave the box empty, the folder is shared, but nobody can connect as "%s" yet.'
                     % (me(), me()), wrap=True, width=54)
    lab = Gtk.Label.new_with_mnemonic('_Password:')
    lab.set_mnemonic_widget(e)
    row = Gtk.Box(spacing=8)
    row.pack_start(lab, False, False, 0)
    row.pack_start(e, True, True, 0)
    box.pack_start(text, False, False, 0)
    box.pack_start(row, False, False, 0)
    for t, r in (('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL)):
        d.add_button(t, r).set_size_request(75, 23)
    d.set_default_response(Gtk.ResponseType.OK)
    d.show_all()
    e.grab_focus()
    out = e.get_text() if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    return out


def entries(access):
    out = {}
    for who, kind, right in access:
        x = out.setdefault(who, Entry(who))
        bits = {v: k for k, v in WORD.items()}[right]
        setattr(x, kind, getattr(x, kind) | bits)
    return list(out.values())


def access(rows):
    return [[x.who, kind, WORD[bits]] for x in rows for kind in ('allow', 'deny') for bits in (getattr(x, kind),) if bits in WORD]


class Permissions(cpl.Sheet):
    """Permissions for NAME > Share Permissions"""

    def __init__(self, parent, share, changed):
        super().__init__('Permissions for %s' % share['name'], 'paneless-share', apply_cb=self.save, parent=parent)
        self.share, self.tell = share, changed
        self.p = AclPage(RIGHTS, entries(share['access']), READ, self.changed, title='Share Permissions')
        add_page(self, self.p)
        fit_sheet(self)
        self.show_all()

    def on_ok(self):
        if not self.apply.get_sensitive() or self.save() is not False:
            self.destroy()

    def save(self):
        rows = self.p.entries
        if not any(x.allow for x in rows) or any(x.who == EVERYONE and x.deny == FULL for x in rows):
            if not yes(self, 'You have denied everyone access to %s.  No one will be able to access %s and only the owner will be able to change the '
                       'permissions.\n\nDo you wish to continue?' % (self.share['name'], self.share['name']), 'Share Permissions'):
                return False
        elif any(x.deny for x in rows) and not yes(self, S('aclui', 31), 'Share Permissions'):
            return False
        self.share['access'] = access(rows)
        self.tell()


def yes(parent, text, title):
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=W, buttons=Gtk.ButtonsType.YES_NO, text=text)
    d.set_title(title)
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.YES


def caching(parent, share):
    d = w2kdlg.dialog(parent, 'filemgmt', '239')
    p = d.page
    p.hide(328)                                                       # Help: no topic of its own here
    p.combo(330, [(k, t) for k, t, _d in CACHE], share['cache'] if share['cache'] != 'disable' else 'manual')
    p.check(329, share['cache'] != 'disable')

    def show(*_):
        on = p.check(329)
        p.text(331, dict((k, x) for k, _t, x in CACHE)[p.w[330].get_active_id()] if on else '')
        p.sensitive(330, on)
        p.sensitive(332, on)
    p.w[329].connect('toggled', show)
    p.w[330].connect('changed', show)
    d.show_all()
    show()
    ok = d.run() == Gtk.ResponseType.OK
    new = p.w[330].get_active_id() if p.check(329) else 'disable'
    d.destroy()
    if ok and new != share['cache']:
        share['cache'] = new
        return True
    return False


def bad_name(parent, n, others):
    if not n:
        message(parent, 'You must enter a share name.', E, 'Sharing')
    elif len(n) > 80 or re.search(r'[\x00-\x1f\x7f"/\\\[\]:|<>+=;,*?%#]', n) or n.lower() in ('global', 'homes', 'printers', 'ipc$', 'admin$', 'print$'):
        message(parent, 'The share name contains invalid characters.', E, 'Sharing')
    elif n.lower() in others:
        message(parent, 'The share name %s is already in use. Type another name.' % n, E, 'Sharing')
    else:
        return False
    return True


class Limit:
    """Maximum allowed / Allow n Users: 1006, 1007, 1011, 1010 of both templates"""

    def __init__(self, page, tell):
        self.p, self.busy = page, False
        page.updown(1010, 1011, 1, 100000)
        page.w[1011].set_max_length(6)
        for i in (1006, 1007):
            page.w[i].connect('toggled', self.flip)
        page.w[1011].connect('changed', lambda *_: self.busy or tell())
        page.w[1007].connect('toggled', lambda *_: self.busy or tell())

    def flip(self, *_):
        n = self.p.check(1007)
        for i in (1011, 1010, 1009):
            self.p.sensitive(i, n and self.p.w[1007].get_sensitive())
        if n and not self.p.text(1011) and not self.busy:
            self.p.text(1011, '10')

    def put(self, v):
        self.busy = True
        self.p.check(1007 if v else 1006, True)
        self.p.text(1011, str(v) if v else '')
        self.flip()
        self.busy = False

    def get(self):
        t = self.p.text(1011).strip()
        return min(100000, max(1, int(t))) if self.p.check(1007) and t.isdigit() else 0


class SharingPage(DlgPage):
    def __init__(self, path, name, changed):
        super().__init__('ntshrui', '1000', custom={1015: self._combo})
        self.path, self.changed, self.busy = os.path.realpath(path), changed, True
        self.default = re.sub(r'["/\\\[\]:|<>+=;,*?%#\x00-\x1f\x7f]', '', name).strip()[:80] or 'Share'
        for i in (1, 2):
            self.hide(i)
        self.icon(1021, 'ntshrui-116-32')
        self.limit = Limit(self, self.edited)
        self.w[1001].set_max_length(80)
        self.w[1002].set_max_length(256)
        for i in (1001, 1002):
            self.w[i].connect('changed', self.edited)
        self.w[1014].connect('toggled', self.switch)
        self.click(1008, self.permissions)
        self.click(1019, self.caching)
        self.click(1012, self.remove_share)
        self.click(1017, self.new)
        self.names.connect('changed', self.choose)
        self.reload()

    def _combo(self, _c):
        self.names = cb = Gtk.ComboBoxText.new_with_entry()
        cb.get_child().set_width_chars(1)
        w2kdlg.list_only(cb)
        cb._fixed_h = w2kdlg.COMBO_H               # the template's height includes the open list
        return cb

    # ---- state: self.now = shares of this folder as they shall be, each with 'old' = its stored name
    def reload(self):
        self.all = load()
        self.now = [dict(copy.deepcopy(s), old=s['name']) for s in self.all['shares'] if s['path'] == self.path]
        self.was = copy.deepcopy(self.now)
        self.at = 0
        self.busy = True
        self.check(1014 if self.now else 1013, True)
        self.busy = False
        self.show_share()

    def fresh(self, name=None):
        return {'old': None, 'name': name or self.default, 'path': self.path, 'comment': '', 'limit': 0, 'cache': 'manual',
                'access': [[EVERYONE, 'allow', 'full']]}

    def current(self):
        return self.now[self.at] if self.now else None

    def show_share(self):
        s, self.busy = self.current(), True
        on, many = s is not None, len(self.now) > 1
        self.outer[1001].set_visible(not many)
        self.outer[1001].set_no_show_all(many)
        self.names.set_no_show_all(not many)
        self.names.set_visible(many)
        self.names.remove_all()
        for x in self.now:
            self.names.append_text(x['name'])
        if many:
            self.names.set_active(self.at)
            self.names.show_all()
        for i in (1003, 1001, 1015, 1004, 1002, 1005, 1006, 1007, 1008, 1019, 1020):
            self.sensitive(i, on)
        self.text(1001, s['name'] if s else '')
        self.w[1001].set_editable(on and s['old'] is None)            # as in Windows: a share keeps its name
        self.text(1002, s['comment'] if s else '')
        self.limit.put(s['limit'] if s else 0)
        for i in (1012, 1017):                                        # shown for a folder that is shared already
            self.outer[i].set_no_show_all(True)
            self.outer[i].set_visible(on and (i == 1017 and s['old'] is not None or i == 1012 and many))
        self.busy = False

    def switch(self, *_):
        if self.busy:
            return
        self.now = (copy.deepcopy(self.was) or [self.fresh()]) if self.check(1014) else []
        self.at = 0
        self.show_share()
        self.changed()
        if self.now and self.now[0]['old'] is None:
            self.w[1001].grab_focus()

    def edited(self, *_):
        s = self.current()
        if self.busy or s is None:
            return
        if s['old'] is None:
            s['name'] = self.text(1001).strip()
        s['comment'] = self.text(1002).strip()
        s['limit'] = self.limit.get()
        self.changed()

    def choose(self, cb):
        if not self.busy and cb.get_active() >= 0:
            self.at = cb.get_active()
            self.show_share()

    def permissions(self):
        Permissions(self.get_toplevel(), self.current(), self.changed)

    def caching(self):
        if caching(self.get_toplevel(), self.current()):
            self.changed()

    def remove_share(self):
        self.now.pop(self.at)
        self.at = 0
        self.show_share()
        self.changed()

    def taken(self, but=None):
        gone = {s['old'].lower() for s in self.was}
        return {s['name'].lower() for s in self.all['shares'] if s['name'].lower() not in gone} | {s['name'].lower() for s in self.now if s is not but}

    def new(self):
        s = self.fresh('')
        d = w2kdlg.dialog(self.get_toplevel(), 'ntshrui', '1018', custom={1011: lambda c: Gtk.Entry(width_chars=1)})    # the file says: several lines
        p = d.page
        lim = Limit(p, lambda: None)
        lim.put(0)
        p.click(1008, lambda: Permissions(d, dict_name(s, p.text(1001)), lambda: None))
        d.get_style_context().add_class('paneless-no-letter-keys')
        d.show_all()
        for i in (1001, 1002, 1011):
            p.w[i].set_activates_default(True)
        p.set_focus_chain([p.outer[i] for i in (1001, 1002, 1006, 1007, 1011, 1, 2, 1008)])      # the file's order, not the place on the page
        p.w[1001].grab_focus()
        while d.run() == Gtk.ResponseType.OK:
            s.update(name=p.text(1001).strip(), comment=p.text(1002).strip()[:256], limit=lim.get())
            if not bad_name(d, s['name'], self.taken()):
                self.now.append(s)
                self.at = len(self.now) - 1
                self.show_share()
                self.changed()
                break
        d.destroy()

    # ---- OK / Apply
    def apply(self):
        """False: the window stays open"""
        jobs, top = [], self.get_toplevel()
        kept = {s['old'] for s in self.now}
        gone = [s for s in self.was if s['old'] not in kept]
        put = [s for s in self.now if s not in self.was]
        if not gone and not put:
            return True
        for s in put:
            if s['old'] is None and bad_name(top, s['name'], self.taken(s)):
                return False
        jobs += [{'do': 'share-delete', 'name': s['old']} for s in gone] + [dict(s, do='share-set') for s in put]
        if any(s['old'] is None for s in put) and me() not in self.all['accounts']:
            pw = ask_password(top)
            if pw is None:
                return False
            if pw:
                jobs.insert(0, {'do': 'account', 'password': pw})
        if not self.all['on'] and put:
            jobs.append({'do': 'server', 'on': True})
        rc, text = helper(jobs, top)
        jobs.clear()
        if rc:
            failed(top, rc, text)
            return False
        self.reload()
        return True


def dict_name(s, name):
    s['name'] = name.strip() or 'New Share'
    return s


class FolderSharing(cpl.Sheet):
    """paneless-cpl2 sharing FOLDER [NAME]: the Sharing page alone, for programs without a Properties window of their own"""

    def __init__(self, path='', name='', *_):
        path = os.path.realpath(path)
        super().__init__('%s Properties' % (name or os.path.basename(path)), 'paneless-share', apply_cb=lambda: self.p.apply())
        self.p = SharingPage(path, name or os.path.basename(path), self.changed)
        add_page(self, self.p)
        self.p.set_size_request(self.p.get_size_request()[0], round(212 * 13 / 8))    # the template counts on the taller General page
        fit_sheet(self)
        self.show_all()
        self.p.show_share()

    def on_apply(self):
        if self.p.apply():
            self.apply.set_sensitive(False)
            return True

    def on_ok(self):
        if not self.apply.get_sensitive() or self.on_apply():
            self.destroy()
