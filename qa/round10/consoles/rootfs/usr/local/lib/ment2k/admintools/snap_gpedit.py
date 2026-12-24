"""Group Policy (gpedit.dll, gptext.dll): the policies of this computer.

Computer Configuration holds the security settings (snap_secpol); User Configuration > Administrative Templates holds the policies of
Windows 2000's system.adm that programs here really obey (/usr/share/ment2k/policies.json, read through /usr/local/lib/ment2k/policy.py).
They hold for everybody who uses this computer, as the local policy of Windows 2000 does."""
import json
import sys

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk  # noqa: E402

import mmc  # noqa: E402
import privileged  # noqa: E402
import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

sys.path.append('/usr/local/lib/ment2k')
import policy  # noqa: E402

TITLE = 'Group Policy'
HELP = 'Group Policy\n\nThe policies of this computer. They apply to everybody who uses it.'


def policies():
    try:
        with open('/usr/share/ment2k/policies.json', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def setting(p):
    v = policy.value(p['name'])
    return 'Not configured' if v is None else 'Enabled' if v else 'Disabled'


class PolicyList(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Policy', 330), ('Setting', 100)])
        self.refresh()

    def refresh(self):
        keep = self.selected()
        rows = [('folder', [c.title, ''], c) for c in self.node.children()] + [('sec-item', [p['title'], setting(p)], p) for p in self.node.policies]
        self.set_rows(rows)
        for r in self.store:
            if keep is not None and r[len(self.columns) + 1] is keep:
                self.select(r)
        if self.win.view is self:
            self.win.update_ui()

    def has_properties(self):
        return True

    def can_properties(self):
        return isinstance(self.selected(), dict)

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
        f.get_style_context().add_class('ment2k-sunken')
        f.add(self.box)
        return f

    def _text(self, c):
        self.explain = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD, left_margin=2, right_margin=2)
        return w2kui.white_scroller(self.explain)

    def item(self):
        return self.items[self.at]

    def load(self):
        self.quiet = True
        p, v = self.item(), policy.value(self.item()['name'])
        self.set_title(p['title'] + ' Properties')
        self.p.text(201, p['title'])
        self.x.text(202, 'Explanation for:  ' + p['title'])
        self.explain.get_buffer().set_text(p['explain'])
        self.p.check(207 if v is None else 208 if v else 209, True)
        for w in self.box.get_children():
            w.destroy()
        self.choice = None
        if 'choice' in p:
            self.choice = Gtk.ComboBoxText()
            for num, name in p['choice'][1]:
                self.choice.append(str(num), name)
            self.choice.set_active_id(str(v or p['choice'][1][0][0]))
            self.choice.connect('changed', lambda *_: self._edit())
            self.choice.set_halign(Gtk.Align.START)
            self.box.pack_start(w2kui.label(p['choice'][0], wrap=True), False, False, 0)
            self.box.pack_start(self.choice, False, False, 0)
            self.choice.set_sensitive(bool(v))
        self.box.show_all()
        for page in (self.p, self.x):
            page.sensitive(204, self.at > 0)
            page.sensitive(205, self.at < len(self.items) - 1)
        self.apply.set_sensitive(False)
        self.quiet = False

    def _edit(self):
        if not self.quiet:
            if self.choice is not None:
                self.choice.set_sensitive(self.p.check(208))
            self.changed()

    def move(self, d):
        if not self.apply.get_sensitive() or self.commit():
            self.at += d
            self.load()

    def wanted(self):
        if self.p.check(207):
            return 'none'
        return '0' if self.p.check(209) else self.choice.get_active_id() if self.choice is not None else '1'

    def commit(self):
        p, new = self.item(), self.wanted()
        old = policy.value(p['name'])
        if new != ('none' if old is None else str(old)):
            ok, err = privileged.run('policy', p['name'], new)
            if not ok:
                if err:
                    w2kui.msgbox(self, err, TITLE, 'error')
                return False
        self.view.refresh()
        return True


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
    tree = policies()
    return mmc.Node('Local Computer Policy', 'gpedit', help_text=HELP, children=[
        mmc.Node('Computer Configuration', 'dev-computer', help_text=HELP, children=[
            mmc.Node('Windows Settings', 'folder', help_text=HELP, children=[snap_secpol.make_node()])]),
        mmc.Node('User Configuration', 'user', help_text=HELP, children=[folder('Administrative Templates', [], tree)])])
