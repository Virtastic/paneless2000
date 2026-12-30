"""Microsoft Management Console (mmc.exe): own consoles. Several windows in one, Add/Remove Snap-in, Favorites, taskpads, Console
Options; a console is saved as a .msc file and opened again.

Menus, dialogs and texts are those of mmc.exe and mmcndmgr.dll. The snap-ins are the ones every other console here uses. The file
is a text of our own (JSON): the .msc files of a real Windows computer name parts of that computer and cannot be read.

usage: mmc [FILE.msc] [/a]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gi  # noqa: E402

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

import mdi  # noqa: E402
import paneless_release  # noqa: E402
import mmc  # noqa: E402
import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

TITLE = 'Microsoft Management Console'
HOME = os.path.expanduser('~')
TOOLS = os.path.join(HOME, 'Start Menu', 'Programs', 'Administrative Tools')
RECENT = os.path.expanduser('~/.config/paneless/mmc-recent.json')
MARK, VERSION = 'MMC_ConsoleFile', '1.2'
MODES = (('author', 'Author mode', 12789, 'Grants users full access to all MMC functionality, including the ability to add or remove snap-ins, create new windows, create '
          'taskpad views and tasks, and view all portions of the console tree.'),
         ('user', 'User mode - full access', 12790, 'Grants users full access to all window management commands and to the console tree provided. Prevents users from adding '
          'or removing snap-ins or changing console properties.'),
         ('multi', 'User mode - limited access, multiple window', 12791, 'Grants users access only to the areas of the console tree that were visible when the console was '
          'saved. Users can create new windows but cannot close existing windows.'),
         ('single', 'User mode - limited access, single window', 12792, 'Grants users access only to the areas of the console tree that were visible when the console was '
          'saved. Prevents users from opening new windows.'))
MS = 'Microsoft Corporation'


def of(module, call, *args):
    return lambda: getattr(__import__(module), call)(*args)


def group_policy():
    return __import__('snap_gpedit').make_node()


# id: (name in Add Standalone Snap-in, icon, vendor, description, node)
SNAPINS = {
    'certs': ('Certificates', 'certs', MS, 'The Certificates snap-in allows you to browse the contents of the certificate stores for yourself, a service, or a computer.', of('snap_certs', 'make_node')),
    'compmgmt': ('Computer Management', 'compmgmt', MS, 'Manages disks and provides access to other tools to manage local computers.', of('snap_compmgmt', 'make_tree')),
    'devmgr': ('Device Manager', 'devmgr', MS, 'Displays the hardware devices installed on your computer and lets you change their properties.', of('snap_devmgr', 'make_node', True)),
    'defrag': ('Disk Defragmenter', 'defrag', 'Executive Software International, Inc.', 'Analyzes and defragments the volumes of this computer.', of('snap_misc', 'defrag_node')),
    'disk': ('Disk Management', 'disk', MS, 'Shows the disks and volumes of this computer and lets you change them.', of('snap_disk', 'make_node', True)),
    'events': ('Event Viewer', 'eventvwr', MS, 'Displays event logs.', of('snap_events', 'make_node', True)),
    'folder': ('Folder', 'folder', MS, 'Adds a folder that groups snap-ins in the console tree.', None),
    'gpedit': ('Group Policy', 'gpedit', MS, 'This snap-in allows you to edit Group Policy Objects which can be linked to a Site, Domain, or Organizational Unit in the Active Directory or stored on '
               'a computer.', group_policy),
    'indexing': ('Indexing Service', 'indexing', MS, 'Shows whether the Indexing Service of this computer is running.', of('snap_misc', 'indexing_node')),
    'lusrmgr': ('Local Users and Groups', 'lusrmgr', MS, 'Manages the users and groups of this computer.', of('snap_misc', 'users_node')),
    'perflogs': ('Performance Logs and Alerts', 'perflogs', MS, 'Collects performance data in logs and sends alerts.', of('snap_misc', 'perflogs_node')),
    'sca': ('Security Configuration and Analysis', 'secpol', MS, 'Security Configuration and Analysis is an MMC snap-in that provides security configuration and analysis for '
            'Windows computers using security template files.', of('snap_sectmpl', 'make_analysis')),
    'secpol': ('Security Settings', 'secpol', MS, 'Shows the security settings of this computer.', of('snap_secpol', 'make_node')),
    'sectmpl': ('Security Templates', 'secpol', MS, 'Security Templates is an MMC snap-in that provides editing capabilities for security template files.',
                of('snap_sectmpl', 'make_templates')),
    'services': ('Services', 'services', MS, 'Starts, stops, and configures the services of this computer.', of('snap_services', 'make_node', True)),
    'shares': ('Shared Folders', 'shares', MS, 'Displays shared folders, current sessions, and open files.', of('snap_misc', 'shares_node')),
    'sysinfo': ('System Information', 'sysinfo', MS, 'Collects and displays system configuration information.', of('snap_sysinfo', 'make_node')),
}
# the consoles of the system, for mmc NAME.msc /a
SYSTEM = {'compmgmt': 'compmgmt', 'devmgmt': 'devmgr', 'diskmgmt': 'disk', 'services': 'services', 'eventvwr': 'events', 'lusrmgr': 'lusrmgr', 'fsmgmt': 'shares',
          'secpol': 'secpol', 'certmgr': 'certs', 'dfrg': 'defrag', 'gpedit': 'gpedit', 'ciadv': 'indexing'}


# snap-ins that ask which computer they are to manage: the module with the page
WHICH = {'compmgmt': 'mycomput', 'events': 'els'}


def which_computer(parent, kind):
    import selcomp
    import snap_compmgmt
    import snap_events
    return selcomp.page(parent, WHICH[kind], True, snap_compmgmt.refused if kind == 'compmgmt' else snap_events.not_reached)


def offered():
    """The snap-ins that are there"""
    here = os.path.dirname(os.path.abspath(__file__))
    return [k for k in SNAPINS if k != 'gpedit' or os.path.exists(os.path.join(here, 'snap_gpedit.py'))]


def new_node(kind, name=None, off=()):
    if kind == 'folder':
        n = mmc.Node(name or 'New Folder', 'folder', children=[])
    else:
        n = SNAPINS[kind][4]()
        for part, kid in extensions(n):
            if kid.title in off:
                part._children.remove(kid)
    n.kind, n.off = kind, list(off)
    return n


def extensions(n):
    """The snap-ins inside another one: [(item above, item)]. Only Computer Management is made of others."""
    return [(p, k) for p in n.children() for k in list(p.children())] if n.icon == 'compmgmt' else []


# ---------------------------------------------------------------------------------- favorites
def fav_model(items, folders_only=False):
    m = Gtk.TreeStore(str, str, object)

    def add(it, rows):
        for f in rows:
            if 'items' in f or not folders_only:
                i = m.append(it, ['folder' if 'items' in f else 'star', f['name'], f])
                add(i, f.get('items', ()))
    if folders_only:
        top = m.append(None, ['folder', 'Favorites', {'name': 'Favorites', 'items': items}])
        add(top, items)
    else:
        add(None, items)
    return m


def fav_view(items, folders_only=False, tv=None):
    tv = tv or Gtk.TreeView()
    for c in tv.get_columns():
        tv.remove_column(c)
    tv.set_model(fav_model(items, folders_only))
    tv.set_headers_visible(False)
    tv.set_enable_search(False)
    tv.set_enable_tree_lines(True)
    tv.set_level_indentation(0)
    col, pr, tr = Gtk.TreeViewColumn(), Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
    col.pack_start(pr, False)
    col.pack_start(tr, False)
    col.set_cell_data_func(pr, lambda _c, ce, mo, it, _d: ce.set_property('surface', w2kicons.surface('folder' if mo[it][0] == 'folder' else mo[it][2].get('icon', 'mmc'))), None)
    col.add_attribute(tr, 'text', 1)
    w2kui.tree_text_highlight(tv, col, tr)
    tv.append_column(col)
    tv.expand_all()
    return tv


def ask_name(parent, title, number, cid, text=''):
    d = tpl.dlg(parent, 'mmc', number, title=title)
    if title == 'Rename':                                # the same box, but its words are about a new folder
        for w in d.page.get_children():
            if isinstance(w, Gtk.Label):
                if 'reate' in w.get_text():
                    w.set_text('Type a new name for the selected item.')
                else:
                    w.set_text_with_mnemonic('_New name:')
    d.page.text(cid, text)
    d.page.w[cid].connect('changed', lambda e: d.page.sensitive(1, bool(e.get_text().strip())))
    d.page.sensitive(1, bool(text))
    d.show_all()
    name = d.page.text(cid).strip() if d.run() == tpl.OK else ''
    d.destroy()
    return name


# ---------------------------------------------------------------------------------- one window of the console
class Pane(mmc.Console):
    author = True
    plain = False               # True: commands() asks for the commands of the snap-in only

    def __init__(self, frame, root, select=None, tree=True, desc=False):
        self.frame, self.root, self.pick, self.holder, self.child = frame, root, {}, None, None
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.size = (460, 300)
        self.build(self.box, frame, frame.name, [root], show_tree=tree, size=self.size, select=select, help_text=frame.HELP, show_desc=desc)
        self.host = frame
        self.favs = fav_view(frame.favorites)
        self.favs.connect('row-activated', lambda _t, p, _c: self._fav(p))
        self.favs.connect('button-release-event', lambda tv, ev: self._fav((tv.get_path_at_pos(int(ev.x), int(ev.y)) or [None])[0]) if ev.button == 1 else None)
        sw = w2kui.white_scroller(self.favs)
        sw.show_all()
        self.treenb.append_page(sw, Gtk.Label(label='Favorites'))
        self.show_tabs = True

    # ---- the tree
    def rebuild(self):
        """The console tree changed: show it again, at the same item if it is still there"""
        node = self.node
        opened = []
        self.tree.map_expanded_rows(lambda _t, p, *_: opened.append(self.treestore[p][2]))
        up = node
        while up is not None and up is not self.root:
            if up.parent is None or up not in up.parent.children():
                node = up.parent
            up = up.parent
        self.history, self.hpos = [], -1
        self.treestore.clear()
        self._add_tree_node(None, self.root)
        self.tree.expand_row(Gtk.TreePath.new_first(), False)
        for n in opened:
            it = self._find_iter(n)
            if it is not None:
                self.tree.expand_row(self.treestore.get_path(it), False)
        self.node = None
        self.select_node(node or self.root)

    def update_ui(self):
        super().update_ui()
        if self.holder is not None and hasattr(self.holder, 'update'):
            self.holder.update()
        if self.child is not None:
            self.frame.retitle()

    def kind(self):
        """The type of the selected item, for a taskpad that all items of this type have"""
        return '%s:%s' % (type(self.view).__name__, self.node.icon)

    # ---- taskpads
    def pads(self):
        path = self.frame.path_of(self.node)
        return [p for p in self.frame.pads if (p['path'] == path if p.get('one') else p['type'] == self.kind())]

    def pad(self):
        """The taskpad that is shown now, or None"""
        ps, key = self.pads(), tuple(self.frame.path_of(self.node))
        if key in self.pick:
            return next((p for p in ps if p['id'] == self.pick[key]), None)
        return next((p for p in ps if p.get('default')), None)

    def place(self):
        import mmctaskpad
        pad, ps = self.pad(), self.pads()
        self.holder = mmctaskpad.Taskpad(self, pad, self.view) if pad else Gtk.Box()
        if not pad:
            self.holder.pack_start(self.view.widget, True, True, 0)
        self.right.pack_start(self.holder, True, True, 0)
        self.holder.show_all()
        self.tabs = None
        if ps:
            names = [None] + ps
            self.tabs = mmctaskpad.Tabs(['Normal'] + [p['name'] for p in ps], names.index(pad), lambda i: self.pick_pad(names[i]))
            self.right.pack_start(self.tabs, False, False, 0)
            self.tabs.set_visible(self.show_tabs)

    def unplace(self):
        w = self.view.widget
        if w is not None and w.get_parent() is not None:
            w.get_parent().remove(w)
        for x in (self.holder, self.tabs):
            if x is not None:
                self.right.remove(x)
                x.destroy()
        self.holder = self.tabs = None

    def replace(self):
        """Same item, other taskpad"""
        self.unplace()
        self.place()
        self.update_ui()

    def pick_pad(self, pad):
        self.pick[tuple(self.frame.path_of(self.node))] = pad['id'] if pad else None
        self.replace()

    def tabs_changed(self):
        if self.tabs is not None:
            self.tabs.set_visible(self.show_tabs)

    def new_pad(self):
        import mmctaskpad
        got = mmctaskpad.PadWizard(self).ask()
        if got:
            pad, more = got
            self.frame.pads.append(pad)
            self.pick_pad(pad)
            for p in self.frame.panes():
                if p is not self:
                    p.replace()
            if more:
                tasks = mmctaskpad.TaskWizard(self, pad).ask()
                if tasks:
                    pad['tasks'].extend(tasks)
                    self.frame.pads_changed()

    def edit_pad(self):
        import mmctaskpad
        if mmctaskpad.edit_pad(self, self.pad()):
            self.frame.pads_changed()

    def delete_pad(self):
        self.frame.pads.remove(self.pad())
        self.frame.pads_changed()

    def run_task(self, t):
        import mmctaskpad
        if t['kind'] == 'shell':
            mmctaskpad.run_shell(self.top, t, self)
        elif t['kind'] == 'favorite':
            self.go_favorite(t['favorite'])
        else:
            view, tree = None, t.get('source') == 'tree'
            if tree:
                node = self.frame.node_at(t['path'])
                if node is None:
                    return w2kui.msgbox(self.top, 'The item of this task is not in the console tree any more.', TITLE, 'warning')
                view = None if node is self.node else node.create_view(self.host)
            for name, call, on in mmctaskpad.commands(self, view, tree):
                if name == t['command'] and on:
                    call()
                    break

    # ---- Action menu
    def author_items(self, items, scope):
        if self.plain or not scope:
            return items
        f, n, more = self.frame, self.node, []
        if f.mode == 'author' and getattr(n, 'kind', '') == 'folder':
            more += [('_New', [('_Folder', lambda: f.new_folder(n), True)], True), mmc.SEP]
        if f.mode != 'single':
            more.append(('New _Window from Here', lambda: f.new_window(n), True))
        if f.mode == 'author':
            more += [mmc.SEP, ('New _Taskpad View...', self.new_pad, True)]
            if self.pad():
                more += [('Edit Taskpad View...', self.edit_pad, True), ('Delete Taskpad View', self.delete_pad, True)]
            if getattr(n, 'kind', '') and n is not f.root:
                more += [mmc.SEP, ('_Delete', lambda: f.delete_node(n), True)] + ([('Rena_me', lambda: f.rename(n), True)] if n.kind == 'folder' else [])
        at = next((i for i, x in enumerate(items) if x is not mmc.SEP and x[0] in ('Re_fresh', 'Export _List...')), len(items))
        return items[:at] + (more + [mmc.SEP] if more else []) + items[at:]

    def popup_action_menu(self, ev, scope=False):
        if scope or self.pad() is None or self.frame.flags['context']:
            super().popup_action_menu(ev, scope)

    def view_items(self):
        items = super().view_items()
        return items if self.frame.mode == 'author' or self.frame.flags['views'] else [i for i in items if i is mmc.SEP or i[1] != self.customize]

    # ---- Favorites
    def favorite_items(self):
        def rows(fs):
            return [(f['name'].replace('_', '__'), rows(f['items']) if f['items'] else [('(Empty)', None, False)], True) if 'items' in f else
                    (f['name'].replace('_', '__'), lambda f=f: self.go_favorite(f), True) for f in fs]
        f = self.frame
        own = [('_Add to Favorites...', self.add_favorite, True), ('_Organize Favorites...', self.organize, True)] if f.mode in ('author', 'user') else []
        got = rows(f.favorites)
        return own + ([mmc.SEP] if own and got else []) + got or [('(Empty)', None, False)]

    def _fav(self, path):
        f = self.favs.get_model()[path][2] if path is not None else None
        if f and 'path' in f:
            self.go_favorite(f)

    def go_favorite(self, f):
        n = self.frame.node_at(f['path'])
        if n is None or self._find_iter(n) is None:
            w2kui.msgbox(self.top, 'The item "%s" is not in the console tree any more.' % f['name'], TITLE, 'warning')
            return
        self.pick[tuple(f['path'])] = f.get('pad')
        if n is self.node:
            self.replace()
        else:
            self.select_node(n)

    def add_favorite(self):
        f = self.frame
        d = tpl.dlg(self.top, 'mmc', 170)
        p, pad = d.page, self.pad()
        p.text(171, pad['name'] if pad else self.node.title)
        fav_view(f.favorites, True, p.w[172])
        p.w[172].get_selection().select_path(0)

        def folder():
            name = ask_name(d, None, 174, 175)
            m, it = p.w[172].get_selection().get_selected()
            if name and it is not None:
                new = {'name': name, 'items': []}
                m[it][2]['items'].append(new)
                i = m.append(it, ['folder', name, new])
                p.w[172].expand_all()
                p.w[172].get_selection().select_iter(i)
        p.click(173, folder)
        d.show_all()
        if d.run() == tpl.OK and p.text(171).strip():
            m, it = p.w[172].get_selection().get_selected()
            (m[it][2]['items'] if it is not None else f.favorites).append(
                {'name': p.text(171).strip(), 'path': f.path_of(self.node), 'pad': pad['id'] if pad else None, 'icon': self.node.icon})
        d.destroy()
        f.favorites_changed()

    def organize(self):
        f = self.frame
        d = tpl.dlg(self.top, 'mmc', 176)
        p = d.page
        tv = p.w[172]

        def cur():
            m, it = tv.get_selection().get_selected()
            return (m[it][2], m[m.iter_parent(it)][2]['items']) if it is not None and m.iter_parent(it) is not None else (None, f.favorites)

        def fill(pick=None):
            m = fav_model(f.favorites)
            top = Gtk.TreeStore(str, str, object)

            def copy(it, rows):
                for r in rows:
                    copy(top.append(it, list(r)), r.iterchildren())
            copy(top.append(None, ['folder', 'Favorites', {'name': 'Favorites', 'items': f.favorites}]), m)
            tv.set_model(top)
            tv.expand_all()
            tv.get_selection().select_path(0)
            top.foreach(lambda mo, path, it: mo[it][2] is pick and (tv.get_selection().select_path(path), True)[1])
            said()

        def said(*_):
            x, _l = cur()
            for c in (177, 178, 179):
                p.sensitive(c, x is not None)
            m, it = tv.get_selection().get_selected()
            p.text(171, m[it][1] if it is not None else '')
            p.text(180, '' if x is None else 'Favorites Folder' if 'items' in x else 'Location: ' + '\\'.join(x['path']))

        def create():
            name = ask_name(d, None, 174, 175)
            if name:
                x, into = cur()
                new = {'name': name, 'items': []}
                (x['items'] if x and 'items' in x else into).append(new)
                fill(new)

        def rename():
            x, _l = cur()
            name = ask_name(d, 'Rename', 174, 175, x['name'])
            if name:
                x['name'] = name
                fill(x)

        def delete():
            x, into = cur()
            into.remove(x)
            fill()

        def move():
            x, into = cur()
            q = tpl.dlg(d, 'mmc', 183)
            fav_view(f.favorites, True, q.page.w[172])
            q.page.w[172].get_selection().select_path(0)
            q.show_all()
            if q.run() == tpl.OK:
                m, it = q.page.w[172].get_selection().get_selected()
                to = m[it][2] if it is not None else None
                up = it
                while up is not None and m[up][2] is not x:      # not into itself
                    up = m.iter_parent(up)
                if to is not None and up is None:
                    into.remove(x)
                    to['items'].append(x)
            q.destroy()
            fill(x)
        fav_view([], False, tv)
        for c, fn in ((173, create), (179, rename), (177, delete), (178, move)):
            p.click(c, fn)
        fill()
        tv.get_selection().connect('changed', said)
        d.show_all()
        d.run()
        d.destroy()
        f.favorites_changed()


# ---------------------------------------------------------------------------------- the frame
class Frame(Gtk.Window):
    HELP = 'Microsoft Management Console hosts administrative tools, called snap-ins. To add one, click Add/Remove Snap-in on the Console menu.'

    def __init__(self, path=None, author=False, system=None):
        self.live, self.name = False, 'Console1'
        self.askers = {}                                    # {item of a snap-in: its question before the console closes}
        super().__init__(title='Console1')
        w2kui.init_css()
        self.connect('delete-event', lambda *_: not self.may_close())
        self.connect('destroy', lambda *_: Gtk.main_quit())
        self.connect('key-press-event', self._key)
        self.set_default_size(640, 480)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(vb)
        self.rebar = Gtk.Box()
        self.rebar.get_style_context().add_class('w2k-rebar')
        self.rebar.pack_start(w2kui.Gripper(), False, False, 0)
        self.sysicon = Gtk.Image()
        self.sysicon.set_margin_start(3)
        self.sysicon.set_no_show_all(True)
        self.rebar.pack_start(self.sysicon, False, False, 0)
        self.menubar = Gtk.MenuBar()
        for t, fn in (('_Console', self.console_items), ('_Window', self.window_items), ('_Help', self.help_items)):
            mi = Gtk.MenuItem.new_with_mnemonic(t)
            mi.set_submenu(Gtk.Menu())
            mi.fill = fn
            self.menubar.append(mi)
        self.menubar.connect('button-press-event', self._fill_menus)
        self.rebar.pack_start(self.menubar, False, False, 6)
        self.toolband = Gtk.Box()
        self.toolband.pack_start(w2kui.BandSep(), False, False, 0)
        self.toolband.pack_start(w2kui.Gripper(), False, False, 0)
        tb = Gtk.Toolbar()
        tb.set_style(Gtk.ToolbarStyle.ICONS)
        tb.set_show_arrow(False)
        for it in (('tb-con-new', 'Create a new console', self.new), ('tb-con-open', 'Open an existing console', self.open), ('tb-con-save', 'Save the current console', self.save),
                   None, ('tb-con-window', 'New Window', lambda: self.new_window())):
            tb.insert(mmc.ToolBtn(*it) if it else Gtk.SeparatorToolItem(), -1)
        self.toolband.pack_start(tb, False, False, 0)
        self.rebar.pack_start(self.toolband, False, False, 0)
        self.desk = mdi.Desk(self)
        self.maxed = mdi.MaxButtons(self.desk)
        self.maxed.set_margin_end(2)
        self.rebar.pack_end(self.maxed, False, False, 0)
        vb.pack_start(self.rebar, False, False, 0)
        fr = Gtk.Frame()
        fr.set_shadow_type(Gtk.ShadowType.IN)
        fr.add(self.desk)
        vb.pack_start(fr, True, True, 0)
        vb.show_all()
        self.show()
        self.live = True
        if system:
            n = new_node(SYSTEM[system])
            self.load({'name': SNAPINS[SYSTEM[system]][0], 'icon': SNAPINS[SYSTEM[system]][1]}, None, n)
        elif not (path and self.open_file(path, author)):
            self.load({}, None)

    def __getattr__(self, name):
        """What a snap-in wants from its window is the active window's: view, node, add_node, popup_action_menu, ..."""
        if name.startswith('_') or not self.__dict__.get('live') or not self.desk.active:
            raise AttributeError(name)
        return getattr(self.desk.active.pane, name)

    def update_ui(self):
        for p in self.panes():
            if p.view is not None:
                p.update_ui()

    def panes(self):
        return [c.pane for c in self.desk.kids]

    # ---- the document
    def load(self, doc, path, root=None, author=True):
        for c in list(self.desk.kids):
            self.desk.kids.remove(c)
            self.desk.order.remove(c)
            self.desk.remove(c)
            c.destroy()
        self.desk.active = None
        self.askers.clear()
        self.path = path
        self.name = str(doc.get('name') or 'Console1')
        self.icon = str(doc.get('icon') or 'mmc')
        self.flags = {'context': True, 'nosave': False, 'views': True}
        self.flags.update({k: bool(v) for k, v in doc.get('flags', {}).items() if k in self.flags})
        self.saved_mode = doc.get('mode') if doc.get('mode') in [m[0] for m in MODES] else 'author'
        self.mode = 'author' if author else self.saved_mode
        if self.mode == 'author':
            sys.path.append('/usr/local/lib/paneless')
            import policy
            if policy.on('RestrictAuthorMode'):          # Group Policy
                policy.refuse('RestrictAuthorMode')
                sys.exit(1)
        self.favorites = doc.get('favorites', [])
        self.pads = doc.get('taskpads', [])
        failed = []

        def make(d):
            if d.get('kind') not in SNAPINS:
                raise ValueError(d.get('kind'))
            try:
                n = new_node(d['kind'], d.get('name'), d.get('off', ()))
            except Exception:
                failed.append(d['kind'])
                return None
            if d['kind'] == 'folder':
                n._children = [k for k in map(make, d.get('items', [])) if k is not None]
                for k in n._children:
                    k.parent = n
            return n
        self.root = root or make(doc.get('tree') or {'kind': 'folder', 'name': 'Console Root'})
        limited = self.mode in ('multi', 'single')
        self.rebar.set_visible(self.mode != 'single')
        self.toolband.set_visible(self.mode == 'author')
        self.set_icon()
        wh = doc.get('size')
        if isinstance(wh, list) and len(wh) == 2 and all(isinstance(v, int) and 200 <= v <= 4000 for v in wh):
            self.resize(*wh)
        wins = doc.get('windows') or [{}]
        for w in wins[:1] if self.mode == 'single' else wins:
            n = self.node_at(w.get('root') or self.path_of(self.root)) or self.root
            pane = self.new_window(n, self.node_at(w.get('selected') or []), w.get('tree', True), w)
            if limited:
                pane.fixed = True
        if self.mode == 'single':
            self.desk.kids[0].set('max')
        if failed:
            w2kui.msgbox(self, 'One or more of the snap-in components did not load.', TITLE, 'warning')
        self.clean = None
        GLib.timeout_add(400, self._settled)            # what the windows look like at first is not a change

    def _settled(self):
        self.clean = self.state()
        return False

    def document(self):
        def tree(n):
            d = {'kind': getattr(n, 'kind', 'folder')}
            if d['kind'] == 'folder':
                d.update(name=n.title, items=[tree(k) for k in n.children()])
            elif n.off:
                d['off'] = n.off
            return d
        wins = [{'root': self.path_of(p.root), 'selected': self.path_of(p.node), 'tree': p.tree_visible, 'state': p.child.state, 'rect': p.child.rect,
                 'hidden': [n for _i, n in p.PARTS if n not in ('tree', 'desc') and not p.part(n)], 'desc': p.part('desc'),
                 'pads': [[list(k), v] for k, v in p.pick.items()]} for p in self.panes() if p.node is not None]
        return {MARK: VERSION, 'name': self.name, 'size': list(self.get_size()), 'icon': self.icon, 'mode': self.saved_mode, 'flags': self.flags, 'tree': tree(self.root), 'windows': wins,
                'favorites': self.favorites, 'taskpads': self.pads}

    def state(self):
        """What counts as a change: everything but where the windows lie"""
        d = self.document()
        del d['size']
        for w in d['windows']:
            del w['rect'], w['state']
        return json.dumps(d, sort_keys=True)

    @staticmethod
    def path_of(n):
        return n.path_titles() if n is not None else []

    def node_at(self, path):
        if not path or path[0] != self.root.title:
            return None
        n = self.root
        for t in path[1:]:
            n = next((c for c in n.children() if c.title == t), None)
            if n is None:
                return None
        return n

    def set_icon(self):
        if w2kicons.surface(self.icon) is not None and os.path.exists(os.path.join(w2kicons.ICON_DIR, '32', self.icon + '.png')):
            self.set_icon_list(w2kicons.window_icons(self.icon))
        elif self.icon.startswith('/'):
            try:
                self.set_icon_from_file(self.icon)
            except GLib.Error:
                pass
        else:
            self.set_icon_name(self.icon)
        self.sysicon.set_from_surface(w2kicons.surface('mmc'))

    # ---- windows
    def new_window(self, root=None, select=None, tree=True, w=None):
        """A window with `root` at the top. `w`: how it was saved."""
        a = self.desk.active
        if root is None:
            root, select, tree = (a.pane.root, a.pane.node, a.pane.tree_visible) if a else (self.root, None, True)
        w = w or {}
        pane = Pane(self, root, select, tree, bool(w.get('desc')))
        pane.fixed = False
        for k, v in w.get('pads', ()):
            pane.pick[tuple(k)] = v
        for n in w.get('hidden', ()):
            if n in [x for _i, x in pane.PARTS]:
                pane.part(n, False)
        c = pane.child = mdi.Child(self.desk, root.title, 'mmc', pane.box)
        c.pane = pane
        g = Gtk.GestureMultiPress.new(c)
        g.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        g.set_button(0)
        g.connect('pressed', lambda *_: self.desk.activate(c))
        c.gesture = g
        r = w.get('rect')
        self.desk.add_child(c, r if isinstance(r, list) and len(r) == 4 and all(isinstance(v, int) for v in r) else None)
        if w.get('state') in ('max', 'min'):
            c.set(w['state'])
        return pane

    def retitle(self):
        ps = [p for p in self.panes() if p.node is not None]
        for i, p in enumerate(ps):
            chain, n = [], p.node
            while n is not None:
                chain.append(n.title)
                n = None if n is p.root else n.parent
            t = ('%d:' % (i + 1) if len(ps) > 1 else '') + '\\'.join(reversed(chain))
            if t != p.child.title:
                p.child.retitle(t)
        a = self.desk.active
        self.set_title('%s - [%s]' % (self.name, a.title) if a and a.state == 'max' and self.mode != 'single' else self.name)

    def activated(self, child):
        self.retitle()
        f = self.get_focus()
        if child.pane.node is not None and (f is None or not f.is_ancestor(child)):
            p = child.pane
            p.tree.grab_focus() if p.tree.get_mapped() else hasattr(p.view, 'focus') and p.view.focus()

    def arranged(self):
        big = bool(self.desk.active and self.desk.active.state == 'max') and self.mode != 'single'
        self.maxed.set_visible(big)
        self.sysicon.set_visible(big)
        self.maxed.queue_draw()
        self.retitle()

    def closable(self, child):
        return not getattr(child.pane, 'fixed', False)

    def close_child(self, child):
        if len(self.desk.kids) == 1:
            w2kui.msgbox(self, 'This is the last window that can be restored when the console file is opened again. It cannot be closed.', TITLE, 'warning')
        elif self.closable(child):
            if child.pane.view is not None:
                child.pane.unplace()
                child.pane.view.destroy()
            self.desk.drop(child)

    def sysmenu(self, c):
        s = c.state
        return mmc.build_menu([('_Restore', lambda: c.set('normal' if s == 'max' else c.before), s != 'normal'), ('Mi_nimize', lambda: c.set('min'), s != 'min'),
                               ('Ma_ximize', lambda: c.set('max'), s != 'max'), mmc.SEP, ('_Close\tCtrl+F4', lambda: self.close_child(c), self.closable(c)), mmc.SEP,
                               ('Nex_t\tCtrl+F6', self.desk.next, len(self.desk.kids) > 1)])

    # ---- menus
    def _fill_menus(self, *_):
        for mi in self.menubar.get_children():
            m = mi.get_submenu()
            if not m.get_visible():
                for c in m.get_children():
                    c.destroy()
                mmc.build_menu(mi.fill(), menu=m)
        return False

    def console_items(self):
        quit_ = ('E_xit', self.close, True)
        if self.mode != 'author':
            return [quit_]
        rec = [('_%d %s' % (i + 1, os.path.basename(p).replace('_', '__')), lambda p=p: self.may_close() and self.open_file(p, True), True) for i, p in enumerate(recent())]
        return [('_New\tCtrl+N', self.new, True), ('_Open...\tCtrl+O', self.open, True), ('_Save\tCtrl+S', self.save, True), ('Save _As...', self.save_as, True), mmc.SEP,
                ('Add/Re_move Snap-in...\tCtrl+M', self.snapins, True), ('O_ptions...', self.options, True), mmc.SEP] + (rec or [('Recent File', None, False)]) + [mmc.SEP, quit_]

    def window_items(self):
        d = self.desk
        items = [('_New Window\tCtrl+W', lambda: self.new_window(), True), ('_Cascade', d.cascade, True), ('_Tile Horizontally', d.tile, True), ('Arrange _Icons', d.arrange, True), mmc.SEP]
        return items + [('_%d %s' % (i + 1, c.title.replace('_', '__')), lambda _on, c=c: self._to(c), True, 'check-on' if c is d.active else 'check') for i, c in enumerate(d.kids)]

    def _to(self, c):
        self.desk.activate(c)
        if c.state == 'min':
            c.set(c.before)

    def help_items(self):
        return [('_Help Topics', lambda: self.desk.active.pane.do_help(), True), mmc.SEP, ('_About Microsoft Management Console...', self.about, True)]

    def about(self):
        w2kui.msgbox(self, 'Microsoft Management Console 1.2\nVersion 5.0 : ' + paneless_release.service_pack(), 'About Microsoft Management Console', 'info')

    def _key(self, _w, ev):
        ctrl, k = ev.state & Gdk.ModifierType.CONTROL_MASK, Gdk.keyval_to_lower(ev.keyval)
        if ev.keyval in (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_F10) or ev.state & Gdk.ModifierType.MOD1_MASK:
            self._fill_menus()
            if self.desk.active:
                self.desk.active.pane._fill_menus()
                for mi in self.desk.active.pane.menubar.get_children():      # every child window has these letters: the active one gets them
                    if ev.state & Gdk.ModifierType.MOD1_MASK and mi.get_mapped() and mi.get_label().lower().partition('_')[2][:1] == chr(Gdk.keyval_to_unicode(k)):
                        mi.mnemonic_activate(False)
                        return True
        if ctrl and k == Gdk.KEY_F4:
            self.close_child(self.desk.active)
        elif ctrl and k in (Gdk.KEY_F6, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            self.desk.next(-1 if ev.state & Gdk.ModifierType.SHIFT_MASK else 1)
        elif ctrl and k == Gdk.KEY_w and self.mode != 'single':
            self.new_window()
        elif ctrl and self.mode == 'author' and k in (Gdk.KEY_n, Gdk.KEY_o, Gdk.KEY_s, Gdk.KEY_m):
            {Gdk.KEY_n: self.new, Gdk.KEY_o: self.open, Gdk.KEY_s: self.save, Gdk.KEY_m: self.snapins}[k]()
        else:
            return self.desk.active.pane._key(self, ev) if self.desk.active else False
        return True

    # ---- files
    def may_close(self):
        """Save console settings? False: the user wants to stay"""
        if not all(ask() for ask in list(self.askers.values())):     # what a snap-in has not saved yet
            return False
        if self.clean is None or self.state() == self.clean:
            return True
        if self.mode != 'author':                       # a user's changes to the view are kept without a question, unless the author said no
            if self.path and not self.flags['nosave'] and os.access(self.path, os.W_OK):
                self.write(self.path)
            return True
        a = w2kui.msgbox(self, 'Save console settings to %s?' % (os.path.basename(self.path) if self.path else self.name), TITLE, 'warning', ('_Yes', '_No', 'Cancel'))
        return a == 1 or a == 0 and self.save()

    def new(self):
        if self.may_close():
            self.load({}, None)

    def chooser(self, title, action, ok):
        d = Gtk.FileChooserDialog(title=title, transient_for=self, action=action)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, ok, Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        for name, pat in (('Microsoft Management Console Files (*.msc)', '*.msc'), ('All Files (*.*)', '*')):
            f = Gtk.FileFilter()
            f.set_name(name)
            f.add_pattern(pat)
            d.add_filter(f)
        try:
            os.makedirs(TOOLS, exist_ok=True)
        except OSError:
            pass
        d.set_current_folder(os.path.dirname(self.path) if self.path else TOOLS)
        return d

    def open(self):
        if not self.may_close():
            return
        d = self.chooser('Open', Gtk.FileChooserAction.OPEN, '_Open')
        p = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if p:
            self.open_file(p, True)

    def open_file(self, path, author=False):
        why = 'MMC cannot open the selected file.'
        try:
            with open(path, 'rb') as f:
                raw = f.read(1 << 22)
            if raw[:4] != b'\xd0\xcf\x11\xe0':
                why = 'The selected file is not a Microsoft Management Console document.'
            doc = json.loads(raw.decode('utf-8'))
            if not isinstance(doc, dict) or MARK not in doc:
                raise ValueError(path)
            doc['name'] = doc.get('name') or os.path.splitext(os.path.basename(path))[0]
            self.load(doc, os.path.abspath(path), author=author or doc.get('mode', 'author') == 'author')
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            import devpages
            w2kui.msgbox(self, '%s\n\n%s' % (devpages.shown(path), why), TITLE, 'error')
            return False
        recent(self.path)
        return True

    def write(self, path):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + '.new', 'w', encoding='utf-8') as f:
                json.dump(self.document(), f, indent=1)
            os.replace(path + '.new', path)
        except OSError as e:
            w2kui.msgbox(self, 'MMC cannot save the console.\n\n%s' % e.strerror, TITLE, 'error')
            return False
        self.path, self.clean = path, self.state()
        recent(path)
        return True

    def save(self):
        return self.write(self.path) if self.path else self.save_as()

    def save_as(self):
        d = self.chooser('Save As', Gtk.FileChooserAction.SAVE, '_Save')
        d.set_do_overwrite_confirmation(True)
        d.set_current_name((os.path.splitext(os.path.basename(self.path))[0] if self.path else self.name.replace('/', '-')) + '.msc')
        p = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if not p:
            return False
        if not p.lower().endswith('.msc'):
            p += '.msc'
        if self.name == 'Console1' or self.path and self.name == os.path.splitext(os.path.basename(self.path))[0]:
            self.name = os.path.splitext(os.path.basename(p))[0]
        ok = self.write(p)
        self.retitle()
        return ok

    # ---- the tree
    def tree_changed(self):
        for p in self.panes():
            top = p.root
            while top.parent is not None and top in top.parent.children():
                top = top.parent
            if top is not self.root:                     # the window's own item is gone: it shows the whole console
                p.root, p.roots = self.root, [self.root]
            p.rebuild()

    def new_folder(self, n):
        names, i, t = [c.title for c in n.children()], 2, 'New Folder'
        while t in names:
            t, i = 'New Folder (%d)' % i, i + 1
        k = new_node('folder', t)
        k.parent = n
        n.children().append(k)
        self.tree_changed()

    def delete_node(self, n):
        if n.kind == 'folder' and n.children() and w2kui.msgbox(
                self, 'This operation will remove the selected snap-ins and all of their children.\n\nIs this what you want to do?', TITLE, 'question', ('_Yes', '_No')) != 0:
            return
        n.parent.children().remove(n)
        self.tree_changed()

    def rename(self, n):
        name = ask_name(self, 'Rename', 174, 175, n.title).replace('\\', '')
        if name and name not in [c.title for c in n.parent.children() if c is not n]:
            old = self.path_of(n)
            n.title = name
            new = self.path_of(n)

            def fix(o):
                """Favorites and taskpads know their items by the path"""
                for x in o if isinstance(o, list) else ():
                    if isinstance(x.get('path'), list) and x['path'][:len(old)] == old:
                        x['path'] = new + x['path'][len(old):]
                    fix(x.get('items') or x.get('tasks') or [])
            fix(self.favorites)
            fix(self.pads)
            for p in self.panes():
                p.pick = {tuple(new) + k[len(old):] if list(k[:len(old)]) == old else k: v for k, v in p.pick.items()}
            self.tree_changed()

    def pads_changed(self):
        for p in self.panes():
            p.replace()

    def favorite_tree(self):
        return fav_view(self.favorites)

    def favorites_changed(self):
        for p in self.panes():
            fav_view(self.favorites, False, p.favs)

    # ---- Console > Options
    def options(self):
        d = w2kui.PropertySheet(self, 'Options')
        d.set_modal(True)
        p, icon = tpl.page(d, 'mmc', 158), [self.icon]
        s = Gtk.Image.new_from_surface(w2kicons.surface(self.icon, 32)) if not self.icon.startswith('/') else Gtk.Image.new_from_file(self.icon)
        p.w[1028].set_from_surface(s.get_property('surface')) if s.get_storage_type() == Gtk.ImageType.SURFACE else p.w[1028].set_from_pixbuf(s.get_pixbuf())
        p.text(1027, self.name)
        p.combo(1022, [(m[0], m[1]) for m in MODES], self.saved_mode)

        def said(*_):
            m = p.w[1022].get_active_id()
            p.text(1023, next(x[3] for x in MODES if x[0] == m))
            for c in (1030, 1024, 1029):
                p.sensitive(c, m != 'author')
        p.w[1022].connect('changed', said)
        said()
        p.check(1030, self.flags['context'])
        p.check(1024, self.flags['nosave'])
        p.check(1029, self.flags['views'])

        def change():
            if '/usr/lib/paneless-explorer' not in sys.path:
                sys.path.append('/usr/lib/paneless-explorer')
            import launching
            c = launching.ChangeIcon(d, self.icon)
            if c.run() == Gtk.ResponseType.OK:
                sel = c.iv.get_selected_items()
                if sel:
                    icon[0] = c.store[sel[0]][1]
                    p.w[1028].set_from_pixbuf(c.store[sel[0]][0])
                    d.changed()
            c.destroy()
        p.click(1025, change)
        def apply():
            self.name = p.text(1027).strip() or self.name
            self.icon = icon[0]
            self.saved_mode = p.w[1022].get_active_id()
            self.flags = {'context': p.check(1030), 'nosave': p.check(1024), 'views': p.check(1029)}
            self.set_icon()
            self.retitle()
        d.on_apply = apply
        for cid, sig in ((1027, 'changed'), (1022, 'changed'), (1030, 'toggled'), (1024, 'toggled'), (1029, 'toggled')):
            p.w[cid].connect(sig, d.changed)
        d.show_all()

    # ---- Add/Remove Snap-in
    def snapins(self):
        SnapinSheet(self)


def columns(tv, model, titles, icon=True, check=None):
    for c in tv.get_columns():
        tv.remove_column(c)
    tv.set_model(model)
    tv.set_enable_search(True)                           # letters pick a line by its name; column 0 is the icon
    tv.set_search_column(1)
    tv.set_headers_visible(len(titles) > 1)
    for i, (t, w) in enumerate(titles):
        c, r = Gtk.TreeViewColumn(t), Gtk.CellRendererText()
        if i == 0 and check:
            k = Gtk.CellRendererToggle()
            k.connect('toggled', check)
            c.pack_start(k, False)
            c.add_attribute(k, 'active', len(titles) + 2)
        if i == 0 and icon:
            pb = Gtk.CellRendererPixbuf()
            c.pack_start(pb, False)
            c.set_cell_data_func(pb, lambda _c, ce, mo, it, _d: ce.set_property('surface', w2kicons.surface(mo[it][0])), None)
        r.set_property('ellipsize', Pango.EllipsizeMode.END if w else Pango.EllipsizeMode.NONE)
        c.pack_start(r, True)
        c.add_attribute(r, 'text', i + 1)
        if w:
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
        tv.append_column(c)
    return model


def icon_combo(_c):
    cb = Gtk.ComboBoxText.new_with_entry()
    cb.get_child().set_editable(False)
    cb.get_child().set_can_focus(False)
    cb.get_child().set_width_chars(1)
    cb._w2k_list = True
    cb._fixed_h = 21
    return cb


class SnapinSheet(w2kui.PropertySheet):
    """Add/Remove Snap-in: nothing changes before OK"""

    def __init__(self, frame):
        super().__init__(frame, 'Add/Remove Snap-in', apply_button=False)
        self.set_modal(True)
        self.frame, self.kids, self.off = frame, {}, {}

        def copy(n):
            self.kids[n] = list(n.children())
            for c in self.kids[n]:
                if getattr(c, 'kind', '') == 'folder':
                    copy(c)
        if getattr(frame.root, 'kind', '') == 'folder':
            copy(frame.root)
        self.p = p = tpl.page(self, 'mmcndmgr', 1055, custom={4018: icon_combo})
        self.q = q = tpl.page(self, 'mmcndmgr', 1056, custom={4018: icon_combo})
        self.list = columns(p.w[4011], Gtk.ListStore(str, str, object), (('Snap-in', 0),))
        p.w[4011].get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        p.w[4018].connect('changed', self.fill)
        p.w[4011].get_selection().connect('changed', self.said)
        p.click(4008, self.add)
        p.click(4009, self.remove)
        p.click(4014, lambda: self.about(self.rows()[0].kind))
        self.ext = columns(q.w[4020], Gtk.ListStore(str, str, object, bool), (('Extension', 0),), check=self.toggle)
        q.w[4018].connect('changed', self.fill_ext)
        q.w[4025].connect('toggled', self.all_ext)
        q.w[4020].get_selection().connect('changed', lambda s: q.text(4007, s.get_selected()[1] and 'Part of Computer Management: %s.' % self.ext[s.get_selected()[1]][1] or ''))
        q.click(4014, lambda: self.about(self.big().kind))
        self.nb.connect('switch-page', lambda _n, _p, i: i == 1 and self.fill_q())
        self.places()
        self.show_all()

    # ---- Standalone
    def places(self, pick=None):
        self.folders, names = [], []

        def walk(n, deep):
            self.folders.append(n)
            names.append(' ' * 3 * deep + n.title)
            for c in self.kids[n]:
                if c in self.kids:
                    walk(c, deep + 1)
        if self.frame.root in self.kids:
            walk(self.frame.root, 0)
        else:                                            # a console of the system: its one snap-in is the root
            self.p.sensitive(4008, False)
        cb = self.p.w[4018]
        cb.remove_all()
        for n in names:
            cb.append_text(n)
        cb.set_active(self.folders.index(pick) if pick in self.folders else 0 if names else -1)

    def here(self):
        i = self.p.w[4018].get_active()
        return self.folders[i] if 0 <= i < len(self.folders) else None

    def fill(self, *_):
        self.list.clear()
        for c in self.kids.get(self.here(), ()):
            self.list.append([c.icon, c.title, c])
        self.said()

    def rows(self):
        m, paths = self.p.w[4011].get_selection().get_selected_rows()
        return [m[x][2] for x in paths]

    def said(self, *_):
        r = self.rows()
        self.p.text(4007, SNAPINS[r[0].kind][3] if len(r) == 1 else '')
        self.p.sensitive(4009, bool(r))
        self.p.sensitive(4014, len(r) == 1)

    def add(self):
        d = tpl.dlg(self, 'mmcndmgr', 159, custom={})
        p = d.page
        m = columns(p.w[1049], Gtk.ListStore(str, str, str, object), (('Snap-in', 190), ('Vendor', 140)))
        p.w[1049].get_column(1)
        for k in offered():
            m.append([SNAPINS[k][1], SNAPINS[k][0], SNAPINS[k][2], k])
        sel = p.w[1049].get_selection()

        def cur():
            it = sel.get_selected()[1]
            return m[it][3] if it is not None else None
        sel.connect('changed', lambda *_: (p.text(4007, SNAPINS[cur()][3] if cur() else ''), p.sensitive(1, bool(cur()))))

        def put():
            k, at = cur(), self.here()
            if not k:
                return
            if k in WHICH and not which_computer(d, k):
                return
            try:
                n = new_node(k)
            except Exception:
                w2kui.msgbox(d, 'The selected snap-in did not initialize properly.', TITLE, 'error')
                return
            if k == 'folder':
                names, i = [c.title for c in self.kids[at]], 2
                while n.title in names:
                    n.title, i = 'New Folder (%d)' % i, i + 1
                self.kids[n] = []
            n.parent = at
            self.kids[at].append(n)
            self.places(at)
        for h in (1,):                                   # Add stays in the dialog
            b = Gtk.Button.new_with_mnemonic('_Add')
            b.get_style_context().add_class('paneless-button')
            old = p.outer[h]
            r = old._w2k_rect
            p.remove(old)
            b._w2k_rect = r
            b.set_size_request(r[2], r[3])
            p.put(b, r[0], r[1])
            p.w[h] = p.outer[h] = b
            b.connect('clicked', lambda *_: put())
            b.set_can_default(True)
            d.set_default(b)
        p.w[1049].connect('row-activated', lambda *_: put())
        p.w[1049].set_cursor(0)
        d.show_all()
        p.w[1049].grab_focus()
        while d.run() == tpl.OK:                         # Enter in the list
            put()
        d.destroy()

    def remove(self):
        at, rows = self.here(), self.rows()
        if any(self.kids.get(n) for n in rows) and w2kui.msgbox(
                self, 'This operation will remove the selected snap-ins and all of their children.\n\nIs this what you want to do?', TITLE, 'question', ('_Yes', '_No')) != 0:
            return
        for n in rows:
            self.kids[at].remove(n)
        self.places(at)

    def about(self, kind):
        s = SNAPINS[kind]
        w2kui.msgbox(self, '%s\n\n%s\nVersion 5.0\n\n%s' % (s[0], s[2], s[3]), 'About %s' % s[0], 'info')

    # ---- Extensions
    def fill_q(self):
        self.bigs = []

        def walk(n):
            for c in self.kids.get(n, ()):
                if c.icon == 'compmgmt':
                    self.bigs.append(c)
                walk(c)
        walk(self.frame.root)
        if self.frame.root.icon == 'compmgmt':
            self.bigs = [self.frame.root]
        cb = self.q.w[4018]
        cb.remove_all()
        for n in self.bigs:
            cb.append_text(n.title)
        cb.set_active(0 if self.bigs else -1)
        self.fill_ext()

    def big(self):
        i = self.q.w[4018].get_active()
        return self.bigs[i] if 0 <= i < len(self.bigs) else None

    def fill_ext(self, *_):
        self.ext.clear()
        n = self.big()
        for c in (4018, 4025, 4020, 4014):
            self.q.sensitive(c, n is not None)
        if n is not None:
            off = self.off.setdefault(n, list(n.off))
            whole = extensions(SNAPINS['compmgmt'][4]())
            for _p, k in whole:
                self.ext.append([k.icon, k.title, k, k.title not in off])
            self.busy = True
            self.q.check(4025, not off)
            self.busy = False
            self.q.sensitive(4020, bool(off))

    def toggle(self, _r, path):
        row, off = self.ext[path], self.off[self.big()]
        row[3] = not row[3]
        off.remove(row[1]) if row[3] else off.append(row[1])

    def all_ext(self, b):
        if not self.busy:
            self.q.sensitive(4020, not b.get_active())
            if b.get_active():
                self.off[self.big()].clear()
                for r in self.ext:
                    r[3] = True

    def _ok(self):
        f = self.frame
        for n, off in self.off.items():
            if off != n.off:
                new = new_node('compmgmt', off=off)
                if n is f.root:
                    n._children = new._children
                    for k in n._children:
                        k.parent = n
                    n.off = off
                    continue
                new.parent = n.parent
                rows = self.kids[n.parent]
                rows[rows.index(n)] = new
        for n, rows in self.kids.items():
            n._children = rows
        f.tree_changed()
        self.destroy()


def recent(path=None):
    """Console > the last four files. With a path: that one is the newest now."""
    try:
        with open(RECENT, encoding='utf-8') as f:
            rows = [p for p in json.load(f) if isinstance(p, str)]
    except (OSError, ValueError, TypeError):
        rows = []
    if path:
        rows = ([path] + [p for p in rows if p != path])[:4]
        try:
            os.makedirs(os.path.dirname(RECENT), exist_ok=True)
            with open(RECENT, 'w', encoding='utf-8') as f:
                json.dump(rows, f)
        except OSError:
            pass
    return [p for p in rows if os.path.exists(p)]


def main(args):
    author = any(a.lower() == '/a' for a in args)
    path = next((a for a in args if a[:1] != '/' or os.path.exists(a)), None)
    stem = os.path.basename((path or '').replace('\\', '/')).lower().removesuffix('.msc')
    if path and not os.path.exists(path) and stem in SYSTEM:
        if not author:                                   # its own window, as from Start > Run
            import mmctaskpad
            return mmctaskpad.run_shell(None, {'command': stem + '.msc'})
        path = None
    else:
        stem = None
    GLib.set_prgname('paneless-mmc')
    GLib.set_application_name(TITLE)
    f = Frame(path, author, stem)
    f.present()
    Gtk.main()


if __name__ == '__main__':
    main(sys.argv[1:])
