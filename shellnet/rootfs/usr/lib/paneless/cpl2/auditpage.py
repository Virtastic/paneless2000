"""The Auditing page of Access Control Settings (aclui.dll, dialogs 105, 107, 110): what the Security Log says about a file or folder.

Only administrators see it, as in Windows (the right "Manage auditing and security log").  The entries are kept and used by paneless-audit-helper
(auditing.py says how); nothing is recorded before there is an entry and "Audit object access" of the Local Security Policy allows it."""
import grp
import os
import subprocess
import sys

if '/usr/lib/paneless' not in sys.path:
    sys.path.append('/usr/lib/paneless')
import auditing as A
import w2kdlg
import w2kwait
from aclui import names_view, pick, picture, shown
from cplbase import Gtk, cpl, message
from sharing import yes
from w2kdlg import DlgPage, S, add_page, fit_sheet, mx

TITLE = 'Security'
TYPES = {1: S('aclui', 54), 2: S('aclui', 55), 3: S('aclui', 56)}


def allowed():
    try:
        return grp.getgrnam('sudo').gr_gid in os.getgroups() and os.path.exists(A.HELPER)
    except KeyError:
        return False


def running():
    return subprocess.run(['systemctl', 'is-active', '-q', 'paneless-audit.service']).returncode == 0


def scope(e, folder):
    return A.SCOPES[e['scope']] if folder else S('aclui', 60)


class AuditPage(DlgPage):
    def __init__(self, page, changed):
        self.path, self.folder = os.path.realpath(page.path), page.folder
        self.store = Gtk.ListStore(object, object, str, str, str, str)
        super().__init__('aclui', '105', custom={2001: self._list, 2007: lambda _c: Gtk.Label(xalign=0, yalign=0, wrap=True, selectable=True, can_focus=False)})
        self.changed = changed
        self.hide(2005)
        if not self.folder:
            self.hide(2008)
        self.free = A.possible(self.path)
        self.read()
        self.click(2002, self.add_entry)
        self.click(2003, self.drop_entry)
        self.click(2004, self.edit_entry)
        self.on(2006, 'toggled', self.inherit)
        if self.folder:
            self.on(2008, 'toggled', lambda *_: changed())
        for i in (2002, 2006, 2008):
            self.sensitive(i, self.free)
        self.tv.get_selection().connect('changed', self.look)
        self.tv.connect('row-activated', lambda *_: self.edit_entry())
        self.fill()

    def _list(self, _c):
        self.tv = names_view(self.store, [('Type', 60), ('Name', 160), ('Access', 110), ('Apply to', 110)])
        return cpl.sunken(self.tv)

    def read(self):
        self.paths = A.load()
        mine = self.paths.get(self.path, {'protected': False, 'entries': []})
        self.own, self.protected = [dict(e) for e in mine['entries']], mine['protected']
        self.setting = True
        self.check(2006, not self.protected)
        if self.folder:
            self.check(2008, False)
        self.setting = False
        self.was = self.state()

    def state(self):
        return self.protected, [sorted(e.items()) for e in self.own], bool(self.folder and self.check(2008))

    def rows(self):
        """[(entry, True if it comes from a folder above)]"""
        return [(e, False) for e in self.own] + [(e, True) for e, _from in ([] if self.protected else self.above())]

    def above(self):
        return A.inherited({p: d for p, d in self.paths.items() if p != self.path}, self.path, self.folder)

    def fill(self, at=0):
        self.store.clear()
        for e, up in self.rows():
            self.store.append([(e, up), picture(e['who']), TYPES[e['type']], shown(e['who']), A.said(e['mask'], self.folder), scope(e, self.folder)])
        if len(self.store):
            self.tv.get_selection().select_path(min(at, len(self.store) - 1))
        self.look()

    def current(self):
        m, it = self.tv.get_selection().get_selected()
        return m[it][0] if it else (None, False)

    def look(self, *_):
        e, up = self.current()
        self.sensitive(2003, self.free and e is not None and not up)
        self.sensitive(2004, e is not None)
        text = '' if e is None else S('aclui', 69 if up else 67)
        if e is not None and self.folder and not up:
            text += ' ' + S('aclui', 75 if A.REACH[e['scope']] != A.SELF else 73)
        self.w[2007].set_text(text)

    def add_entry(self):
        who = pick(self.get_toplevel(), many=False)
        if who:
            new = EntrySheet(self, {'who': who[0], 'type': 3, 'mask': 0, 'scope': 49 if self.folder else 48, 'only': False}).ask()
            if new:
                self.own += new
                self.fill(len(self.own) - 1)
                self.changed()

    def edit_entry(self):
        e, up = self.current()
        if e is None:
            return
        new = EntrySheet(self, e, up or not self.free).ask()
        if new is not None and not up:
            n = self.own.index(e)
            self.own[n:n + 1] = new
            self.fill(n)
            self.changed()

    def drop_entry(self):
        e, up = self.current()
        if e is not None and not up:
            n = self.own.index(e)
            del self.own[n]
            self.fill(n)
            self.changed()

    def inherit(self, *_):
        if self.setting:
            return
        if self.check(2006):
            self.protected = False
        else:
            up = [dict(e) for e, _from in self.above()]
            what = self.keep() if up else 'drop'
            if what is None:
                self.setting = True
                self.check(2006, True)
                self.setting = False
                return
            self.protected = True
            if what == 'copy':
                self.own += [e for e in up if e not in self.own]
        self.fill()
        self.changed()

    def keep(self):
        """what becomes of the entries from above: 'copy', 'drop' or None"""
        d = w2kdlg.dialog(self.get_toplevel(), 'aclui', '110', title=TITLE)
        d.get_style_context().add_class('paneless-no-letter-keys')
        d.page.icon(6001, 'dialog-warning')
        d.page.click(6003, lambda: d.response(1))
        d.page.click(6004, lambda: d.response(2))
        d.show_all()
        r = d.run()
        d.destroy()
        return {1: 'copy', 2: 'drop'}.get(r)

    def apply(self):
        """False: the window stays open"""
        if self.state() == self.was:
            return True
        top, reset = self.get_toplevel(), self.state()[2]
        if reset and not yes(top, S('aclui', 11).replace('defined permissions', 'defined auditing entries').replace('inheritable permissions', 'inheritable auditing entries')
                             .replace('Inheritable permissions', 'Inheritable auditing entries').replace('%1', os.path.basename(self.path)).replace('\\n', '\n'), TITLE):
            return False
        before = running()
        rc, text = w2kwait.ask(top, A.HELPER, {'do': 'set', 'path': self.path, 'protected': self.protected, 'entries': self.own, 'reset': reset})
        if rc in (126, 127):
            return False
        if rc:
            message(top, S('aclui', 26).replace('%n%n%1', '\n\n' + text).replace('%2', os.path.basename(self.path)), Gtk.MessageType.ERROR, TITLE)
            return False
        self.read()
        self.fill()
        if self.own and not A.wanted({self.path: {'protected': False, 'entries': self.own}}, A.policy()):
            message(top, S('aclui', 27).replace('Local Computer Policy Editor', 'Local Security Policy'), Gtk.MessageType.WARNING, TITLE)
        elif not before and running():
            message(top, 'Auditing has been turned on. Programs that are running now are audited only after you restart the computer.', Gtk.MessageType.INFO, TITLE)
        return True


def grey(entry):
    """A read-only field has the window's colour, as in Windows"""
    css = Gtk.CssProvider()
    css.load_from_data(b'entry, entry:focus { background-color: @theme_bg_color; }')
    entry.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    entry.set_editable(False)


class EntrySheet(cpl.Sheet):
    """Auditing Entry for NAME"""

    def __init__(self, owner, e, fixed=False):
        super().__init__(S('aclui', 35).replace('%1', os.path.basename(owner.path)), 'paneless-share', parent=owner.get_toplevel())
        self.folder, self.fixed, self.who, self.out = owner.folder, fixed, e['who'], None
        self.masks = [e['mask'] if e['type'] & A.SUCCESS else 0, e['mask'] if e['type'] & A.FAILURE else 0]
        p = self.p = DlgPage('aclui', '107', custom={4004: self._rights})
        p.text(4001, shown(self.who))
        grey(p.w[4001])
        self.scopes = list(range(48, 55)) if self.folder else [48]
        if self.folder:                                                       # the order of the original's list
            self.scopes = [48, 49, 50, 51, 52, 53, 54]
        p.combo(4002, [scope({'scope': s}, self.folder) for s in self.scopes])
        p.w[4002].set_active(self.scopes.index(e['scope']) if e['scope'] in self.scopes else 0)
        p.check(4003, e['only'])
        p.on(4002, 'changed', self.look)
        p.click(4000, self.other)
        p.click(4009, self.clear_all)
        if not fixed:
            p.hide(4012)
        for i in (4000, 4009):
            p.sensitive(i, not fixed)
        add_page(self, p)
        fit_sheet(self)
        self.fill()
        self.look()
        self.show_all()
        self.apply.hide()

    def _rights(self, _c):
        self.rstore = Gtk.ListStore(str, bool, bool)
        self.rv = tv = Gtk.TreeView(model=self.rstore, headers_visible=False, enable_search=False)
        css = Gtk.CssProvider()
        css.load_from_data(b'treeview { -GtkTreeView-vertical-separator: 0; }')
        tv.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        name = Gtk.CellRendererText(ypad=0)
        name.set_fixed_size(-1, 16)
        col = Gtk.TreeViewColumn('', name, text=0)
        col.set_expand(True)
        tv.append_column(col)
        for n in (1, 2):
            r = Gtk.CellRendererToggle(activatable=not self.fixed, sensitive=not self.fixed, ypad=0)
            r.connect('toggled', self.toggled, n - 1)
            col = Gtk.TreeViewColumn('', r, active=n)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(mx(40))
            tv.append_column(col)
        sw = cpl.sunken(tv)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        return sw

    def fill(self):
        if not len(self.rstore):
            for t, _b in A.RIGHTS:
                self.rstore.append([t, False, False])
        for row, (_t, b) in zip(self.rstore, A.RIGHTS):
            row[1], row[2] = bool(self.masks[0] & b), bool(self.masks[1] & b)

    def toggled(self, _r, path, n):
        self.masks[n] ^= A.RIGHTS[int(path)][1]
        self.fill()

    def clear_all(self):
        self.masks = [0, 0]
        self.fill()

    def look(self, *_):
        s = self.scopes[max(0, self.p.w[4002].get_active())]
        self.p.sensitive(4002, self.folder and not self.fixed)
        self.p.sensitive(4003, self.folder and not self.fixed and s != 48)

    def other(self):
        who = pick(self, many=False)
        if who:
            self.who = who[0]
            self.p.text(4001, shown(self.who))

    def on_ok(self):
        good, bad = self.masks
        base = {'who': self.who, 'scope': self.scopes[self.p.w[4002].get_active()], 'only': bool(self.p.check(4003) and self.p.w[4003].get_sensitive())}
        self.out = [{**base, 'type': 3, 'mask': good}] if good and good == bad else [{**base, 'type': t, 'mask': m} for t, m in ((1, good), (2, bad)) if m]
        self.destroy()

    def ask(self):
        """the entries that stand for what was ticked, None after Cancel"""
        from cplbase import GLib
        loop = GLib.MainLoop()
        self.connect('destroy', lambda *_: loop.quit())
        self.set_modal(True)
        loop.run()
        return None if self.fixed else self.out
