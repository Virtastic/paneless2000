"""Group Policy (gpedit.dll, gptext.dll): the policies of this computer.

Administrative Templates, in both halves, holds the policies of Windows 2000's own templates (system.adm, wuau.adm) that programs here really
obey: /usr/share/paneless/policies.json, made by make_policies.py, read through paneless_policy.py. Windows Settings holds the scripts and, for the
computer, the security settings (snap_secpol). All of it holds for everybody who uses this computer, as the local policy of Windows 2000 does."""
import base64
import json
import os
import subprocess
import sys

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk  # noqa: E402

import certwiz  # noqa: E402
import paneless_policy  # noqa: E402
import mmc  # noqa: E402
import privileged  # noqa: E402
import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

TITLE = 'Group Policy'
HELP = 'Group Policy\n\nThe policies of this computer. They apply to everybody who uses it.\n\nPolicies that hide a command, a page or a drive are no ' \
       'protection: what a user may open, change or run is decided by the permissions of the files.'
EMPTY = 'You need to enter something for "%s"\n\nThis field cannot be left blank.'
NUMBER = 'You need to enter a number for "%s"\n\nThis field has invalid characters or the number is too large.'


def ids(p):
    return [n for n in [p['name']] + [a.get('name') for a in p['parts']] if n]


def setting(p):
    """None, True or False"""
    now = paneless_policy.load(paneless_policy.FILE)
    v = next((now[n] for n in ids(p) if n in now), None)
    if v is None or v is False:
        return v
    return bool(v) if p['name'] else (ids(p)[0], v) != ('DisableCMD', 0)


def words(p):
    return {None: 'Not configured', True: 'Enabled', False: 'Disabled'}[setting(p)]


class PolicyList(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Policy', 330), ('Setting', 100)])
        self.refresh()

    def refresh(self):
        keep = self.selected()
        rows = [('folder', [c.title, ''], c) for c in self.node.children()] + [('sec-item', [p['title'], words(p)], p) for p in self.node.policies]
        self.set_rows(rows)
        for r in self.store:
            if keep is not None and r[len(self.columns) + 1] is keep:
                self.select(r)
        if self.win.view is self:
            self.win.update_ui()

    def has_properties(self):
        return True

    def can_properties(self):
        return self.tv.get_selection() is not None and isinstance(self.selected(), dict)

    def activate(self, x):
        if isinstance(x, dict):
            self.properties()
        elif x is not None:
            self.win.select_node(x)

    def properties(self):
        p = self.selected()
        if isinstance(p, dict):
            PolicySheet(self, self.node.policies, self.node.policies.index(p))


class PolicySheet(w2kui.PropertySheet):
    def __init__(self, view, items, at):
        super().__init__(view.win, items[at]['title'] + ' Properties', width=404, height=420)
        self.view, self.items, self.at = view, items, at
        self.p = tpl.page(self, 'gptext', 200, custom={206: self._icon, 203: self._part})
        self.x = tpl.page(self, 'gptext', 225, custom={226: self._text})
        for page in (self.p, self.x):
            page.click(204, lambda: self.move(-1))
            page.click(205, lambda: self.move(1))
        self.on_apply = self.commit
        self.p.watch(self._edit, (207, 208, 209))
        self.load()
        self.show_all()
        self.load()

    @staticmethod
    def _icon(c):
        i = w2kicons.image('sec-item', 16)
        i.set_halign(Gtk.Align.START)
        i.set_valign(Gtk.Align.START)
        return i

    def _part(self, c):
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.box.set_border_width(8)
        f = Gtk.EventBox()
        f.get_style_context().add_class('paneless-sunken')
        f.add(self.box)
        return f

    def _text(self, c):
        self.explain = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD, left_margin=2, right_margin=2)
        return w2kui.white_scroller(self.explain)

    def item(self):
        return self.items[self.at]

    def load(self):
        self.quiet = True
        p, v = self.item(), setting(self.item())
        self.set_title(p['title'] + ' Properties')
        self.p.text(201, p['title'])
        self.x.text(202, 'Explanation for:  ' + p['title'])
        self.explain.get_buffer().set_text(p['explain'])
        self.p.check(207 if v is None else 208 if v else 209, True)
        for w in self.box.get_children():
            w.destroy()
        now = paneless_policy.load(paneless_policy.FILE)
        self.parts = [Part(self, a, now.get(a.get('name')) if v else None) for a in p['parts']]
        for a in self.parts:
            a.set_sensitive(bool(v))
            self.box.pack_start(a, False, False, 0)
        self.box.show_all()
        for page in (self.p, self.x):
            page.sensitive(204, self.at > 0)
            page.sensitive(205, self.at < len(self.items) - 1)
        self.apply.set_sensitive(False)
        self.quiet = False

    def _edit(self):
        if not self.quiet:
            for a in self.parts:
                a.set_sensitive(self.p.check(208))
            self.changed()

    def move(self, d):
        if not self.apply.get_sensitive() or self._apply():
            self.at += d
            self.load()

    def commit(self):
        p, on = self.item(), None if self.p.check(207) else self.p.check(208)
        new = {} if not p['name'] else {p['name']: None if on is None else int(on)}
        for a in self.parts:
            if a.id:
                try:
                    new[a.id] = a.value() if on else False if on is False and not p['name'] else None
                except ValueError as e:
                    w2kui.msgbox(self, str(e), TITLE, 'warning')
                    a.field.grab_focus()
                    return False
        now = paneless_policy.load(paneless_policy.FILE)
        if any(now.get(n) != v or type(now.get(n)) is not type(v) for n, v in new.items()):
            ok, err = privileged.run('policy-set', text=json.dumps({'who': 'all', 'values': new}))
            if not ok:
                if err:
                    w2kui.msgbox(self, err, TITLE, 'error')
                return False
        self.view.refresh()
        return True


class Part(Gtk.Box):
    """One line below Enabled and Disabled: a text, or a text with a field, a list of choices, a number or Show..."""
    ROOM = 350

    def __init__(self, sheet, a, value):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.sheet, self.a, self.id, self.kind, self.field = sheet, a, a.get('name'), a['kind'], None
        text = w2kui.label(a.get('label', '').rstrip(), wrap=False)
        self.pack_start(text, False, False, 0)
        if self.kind == 'TEXT' or not self.id:
            text.set_line_wrap(True)
            text.set_max_width_chars(1)
            self.set_child_packing(text, True, True, 0, Gtk.PackType.START)
            return
        value = a.get('default') if value is None or value is False else value
        if self.kind == 'DROPDOWNLIST':
            self.field = w = Gtk.ComboBoxText()
            for name, num in a['items']:
                w.append(json.dumps(num), name)
            if value is not None and value not in [num for _name, num in a['items']]:       # typed into Registry Editor
                w.append(json.dumps(value), str(value))
            w.set_active_id(json.dumps(value))
            if w.get_active() < 0:
                w.set_active(0)
            w.connect('changed', self._changed)
        elif self.kind == 'LISTBOX':
            self.items = list(value or [])
            self.field = w = w2kui.button('Show...', self.show_items)
        else:
            self.field = w = Gtk.Entry(text='' if value is None else str(value), activates_default=True)
            w.set_width_chars(8 if self.kind == 'NUMERIC' else 34)
            w.connect('changed', self._changed)
        text.set_mnemonic_widget(w)
        if text.get_preferred_width()[1] + w.get_preferred_width()[1] > self.ROOM:
            self.set_orientation(Gtk.Orientation.VERTICAL)
            self.set_spacing(3)
            w.set_halign(Gtk.Align.START)
        self.pack_start(w, False, False, 0)
        if self.kind == 'NUMERIC' and a.get('spin', 1):
            self.set_spacing(0)
            text.set_margin_end(6)
            self.pack_start(tpl.w2kdlg.UpDown(self.step), False, False, 0)

    def _changed(self, *_):
        if not self.sheet.quiet:
            self.sheet.changed()

    def step(self, d):
        try:
            v = int(self.field.get_text())
        except ValueError:
            v = self.a.get('default') or 0
        self.field.set_text(str(min(self.a.get('max', 9999), max(self.a.get('min', 0), v + d * self.a.get('spin', 1)))))

    def value(self):
        name = self.a.get('label', '').strip().rstrip(':')
        if self.kind == 'DROPDOWNLIST':
            return json.loads(self.field.get_active_id())
        if self.kind == 'LISTBOX':
            if not self.items:
                raise ValueError(EMPTY % name)
            return self.items
        v = self.field.get_text().strip()
        if not v:
            raise ValueError(EMPTY % name)
        if self.kind == 'NUMERIC':
            if not v.isascii() or not v.isdigit() or len(v) > 10:
                raise ValueError(NUMBER % name)
            v, low, high = int(v), self.a.get('min', 0), self.a.get('max', 9999)
            if v > high or v < low:
                to = high if v > high else low
                w2kui.msgbox(self.sheet, '%d is %s allowed value of %d.\n\n%d will be saved instead of %d.' % (
                    v, 'greater than the maximum' if v > high else 'less than the minimum', to, to, v), TITLE, 'info')
                self.field.set_text(str(to))
                v = to
        return v

    def show_items(self):
        """gptext.dll 500 and 400: Show Contents, Add Item"""
        d = tpl.dlg(self.sheet, 'gptext', 500)
        d.page.text(202, self.a.get('label', ''))
        tv, m = tpl.listbox(d.page, 501, self.items)

        def add():
            q = tpl.dlg(d, 'gptext', 400)
            q.page.hide(402)
            q.page.on(403, 'changed', lambda *_: None)
            q.show_all()
            while q.run() == tpl.OK:
                new = q.page.text(403).strip()
                if new and new.lower() not in [r[1].lower() for r in m]:
                    m.append(['', new, new])
                    break
                w2kui.msgbox(q, 'The value you entered has already been used.\n\nYou need to enter a unique value.' if new else
                             'You need to enter a value.', TITLE, 'warning')
                q.page.w[403].grab_focus()
            q.destroy()

        def remove():
            _m, it = tv.get_selection().get_selected()
            if it is not None:
                m.remove(it)
        d.page.click(502, add)
        d.page.click(503, remove)
        chosen = tv.get_selection()
        chosen.connect('changed', lambda s: d.page.sensitive(503, s.get_selected()[1] is not None))
        chosen.unselect_all()
        d.page.sensitive(503, False)
        d.show_all()
        if d.run() == tpl.OK and [r[1] for r in m] != self.items:
            self.items = [r[1] for r in m]
            self.sheet.changed()
        d.destroy()


# ------------------------------------------------------------------ Scripts
SCRIPTS = '/etc/paneless/GroupPolicy/'
KINDS = {'Startup': 'Machine', 'Shutdown': 'Machine', 'Logon': 'User', 'Logoff': 'User'}


def scripts(kind):
    """[[file name, parameters]] in the order in which they run"""
    try:
        with open(SCRIPTS + 'scripts.json', encoding='utf-8') as f:
            return [[str(a), str(b)] for a, b in json.load(f).get(kind, [])]
    except (OSError, ValueError, TypeError, AttributeError):
        return []


class ScriptsList(mmc.ListView):
    def __init__(self, win, node):
        super().__init__(win, node, [('Name', 200)])
        self.set_rows([('sysedit-file', [k], k) for k in node.kinds])

    def has_properties(self):
        return True

    def can_properties(self):
        return self.selected() is not None

    def properties(self):
        ScriptsSheet(self, self.selected())


class ScriptsSheet(w2kui.PropertySheet):
    """gptext.dll 100: the scripts of one occasion. A script that is added is copied into the folder of its occasion, which only an administrator can
    write to: what runs at the logon of everybody, or as the computer itself, nobody else can change afterwards"""

    def __init__(self, view, kind):
        super().__init__(view.win, kind + ' Properties', width=404, height=420)
        self.kind, self.rows, self.new = kind, scripts(kind), {}
        self.p = p = tpl.page(self, 'gptext', 100, custom={103: self._list})
        tpl.static_icons(p, w2kicons.surface('sysedit-file', 32))
        p.text(101, '%s Scripts for %s' % (kind, 'Local Computer'))
        for cid, cb in ((104, lambda: self.move(-1)), (105, lambda: self.move(1)), (106, self.add_one), (107, self.edit), (108, self.drop), (109, self.files)):
            p.click(cid, cb)
        self.on_apply = self.commit
        self.show_all()
        self.fill()

    def _list(self, _c):
        self.store = Gtk.ListStore(str, str)
        self.tv = Gtk.TreeView(model=self.store)
        for i, (t, w) in enumerate((('Name', 130), ('Parameters', 130))):
            col = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(w)
            col.set_resizable(True)
            self.tv.append_column(col)
        self.tv.get_selection().connect('changed', lambda *_: self.buttons())
        self.tv.connect('row-activated', lambda *_: self.edit())
        return w2kui.white_scroller(self.tv)

    def at(self):
        path = self.tv.get_cursor()[0] if self.tv.get_selection().get_selected()[1] else None
        return path[0] if path else None

    def fill(self, at=None):
        self.store.clear()
        for r in self.rows:
            self.store.append(r)
        if at is not None and self.rows:
            self.tv.set_cursor(Gtk.TreePath(min(at, len(self.rows) - 1)), None, False)
        self.buttons()

    def buttons(self):
        i = self.at()
        for cid, ok in ((104, bool(i)), (105, i is not None and i < len(self.rows) - 1), (107, i is not None), (108, i is not None)):
            self.p.sensitive(cid, ok)

    def move(self, d):
        i = self.at()
        self.rows[i], self.rows[i + d] = self.rows[i + d], self.rows[i]
        self.fill(i + d)
        self.changed()

    def drop(self):
        i = self.at()
        del self.rows[i]
        self.fill(i)
        self.changed()

    def ask(self, title, row):
        """gptext.dll 150 -> [name, parameters] or None"""
        d = tpl.dlg(self, 'gptext', 150, title=title)
        d.page.text(151, row[0])
        d.page.text(152, row[1])
        kinds = ['*.bat', '*.cmd'] + ([] if KINDS[self.kind] == 'Machine' else ['*.exe'])

        def browse():
            f = certwiz.choose(d, 'Browse', Gtk.FileChooserAction.OPEN, [('Script Files', kinds + [k.upper() for k in kinds])])
            if f:
                d.page.text(151, f)
        d.page.click(153, browse)
        ready = lambda *_: d.page.sensitive(1, bool(d.page.text(151).strip()))
        d.page.w[151].connect('changed', ready)
        d.show_all()
        ready()
        out = None
        while out is None and d.run() == tpl.OK:
            name, args = d.page.text(151).strip(), d.page.text(152).strip()
            out = [os.path.basename(name.replace('\\', '/')), args] if self.take(d, name, kinds) else None
        d.destroy()
        return out

    def take(self, d, name, kinds):
        """is it a script that can run, there already or to be copied?"""
        base = os.path.basename(name.replace('\\', '/'))
        if not base.lower().endswith(tuple(k[1:] for k in kinds)):
            w2kui.msgbox(d, '%s\n\nThis file cannot be run as a script here. Use a batch file (%s).' % (base, ', '.join(k[1:] for k in kinds)), TITLE, 'error')
            return False
        if base == name and (base in self.new or os.path.isfile(SCRIPTS + folder_of(self.kind) + base)):
            return True
        path = name
        if not name.startswith('/'):
            sys.path.append('/usr/lib/paneless-explorer')
            import shellns
            path = shellns.from_win(name) or name
        try:
            with open(path, 'rb') as f:
                data = f.read((4 << 20) + 1)
        except OSError:
            w2kui.msgbox(d, '%s\n\nThe file could not be found.' % name, TITLE, 'error')
            return False
        if len(data) > 4 << 20:
            w2kui.msgbox(d, '%s\n\nThe file is too large for a script.' % name, TITLE, 'error')
            return False
        self.new[base] = data
        return True

    def add_one(self):
        r = self.ask('Add a Script', ['', ''])
        if r:
            self.rows.append(r)
            self.fill(len(self.rows) - 1)
            self.changed()

    def edit(self):
        i = self.at()
        r = self.ask('Edit Script', self.rows[i]) if i is not None else None
        if r and r != self.rows[i]:
            self.rows[i] = r
            self.fill(i)
            self.changed()

    def files(self):
        f = SCRIPTS + folder_of(self.kind)
        subprocess.Popen(['paneless-explorer', f if os.path.isdir(f) else '/etc/paneless'], start_new_session=True)

    def commit(self):
        used = {r[0] for r in self.rows}
        ok, err = privileged.run('scripts-set', self.kind, text=json.dumps(
            {'scripts': self.rows, 'files': {n: base64.b64encode(d).decode() for n, d in self.new.items() if n in used}}))
        if not ok and err:
            w2kui.msgbox(self, err, 'Scripts', 'error')
        return ok


def folder_of(kind):
    return '%s/Scripts/%s/' % (KINDS[kind], kind)


def scripts_node(a, b):
    n = mmc.Node('Scripts (%s/%s)' % (a, b), 'folder', view=ScriptsList, help_text=HELP)
    n.kinds = (a, b)
    return n


def folder(title, path, tree):
    """one folder of the templates and those below it"""
    here = [p for p in tree if p['path'] == path]
    names = []
    for p in tree:
        if p['path'][:len(path)] == path and len(p['path']) > len(path) and p['path'][len(path)] not in names:
            names.append(p['path'][len(path)])
    n = mmc.Node(title, 'folder', children=[folder(x, path + [x], tree) for x in names], view=PolicyList, help_text=HELP)
    n.policies = here
    return n


def make_node():
    import snap_secpol
    tree = paneless_policy.known()
    half = lambda cls: folder('Administrative Templates', [], [p for p in tree if p['cls'] == cls])
    return mmc.Node('Local Computer Policy', 'gpedit', help_text=HELP, children=[
        mmc.Node('Computer Configuration', 'dev-computer', help_text=HELP, children=[
            mmc.Node('Windows Settings', 'folder', help_text=HELP, children=[scripts_node('Startup', 'Shutdown'), snap_secpol.make_node()]), half('MACHINE')]),
        mmc.Node('User Configuration', 'user', help_text=HELP, children=[
            mmc.Node('Windows Settings', 'folder', help_text=HELP, children=[scripts_node('Logon', 'Logoff')]), half('USER')])])
