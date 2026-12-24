"""A Microsoft Management Console 1.2 (Windows 2000) frame for GTK3.

MMCWindow reproduces a Win2K console opened in user mode (SDI), e.g. compmgmt.msc:
  rebar:   [|Action  View] [|<- -> | Up  Show/Hide Tree | Properties Refresh Export | Help | snap-in buttons]
  body:    "Tree" tab with the console tree  ||  result pane (list view or snap-in view)
  bottom:  status bar
Snap-ins are trees of Node objects; a selected node creates a ResultView for the right pane.
"""
import csv
import os

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

import w2kicons  # noqa: E402
import w2kui  # noqa: E402

SEP = None   # menu separator marker


class Node:
    """A console-tree item."""

    def __init__(self, title, icon, children=None, view=None, desc='', help_text=''):
        self.title = title
        self.icon = icon
        self._children = children
        self.view_factory = view
        self.parent = None
        self.desc = desc
        self.help_text = help_text
        if children is not None:
            for c in children:
                c.parent = self

    def load_children(self):
        return []

    def children(self):
        if self._children is None:
            self._children = list(self.load_children() or [])
            for c in self._children:
                c.parent = self
        return self._children

    def has_children(self):
        return bool(self.children())

    def create_view(self, win):
        if self.view_factory:
            return self.view_factory(win, self)
        return ChildrenView(win, self)

    def path_titles(self):
        n, out = self, []
        while n:
            out.append(n.title)
            n = n.parent
        return out[::-1]


class ResultView:
    """Right-pane content of a node. Subclasses set self.widget."""
    can_refresh = False
    can_export = False
    view_types = False          # offer Large Icons / Small Icons / List / Detail

    def __init__(self, win, node):
        self.win = win
        self.node = node
        self.widget = None

    # hooks ---------------------------------------------------------------------------
    def actions(self):
        """Items for the Action menu: [(label, callback, sensitive)] or SEP."""
        return []

    def view_menu(self):
        return []

    def toolbar(self):
        """[(icon, tooltip, callback, sensitive)] snap-in toolbar buttons."""
        return []

    def can_properties(self):
        return False

    def has_properties(self):
        return False

    def properties(self):
        pass

    def refresh(self):
        pass

    def export_rows(self):
        return None

    def status(self):
        return ''

    def description(self):
        return self.node.title if self.node else ''

    def selection_changed(self):
        self.win.update_ui()

    def destroy(self):
        if self.widget:
            self.widget.destroy()


def _sort_key(text):
    t = (text or '').replace(',', '')
    for suf, mul in ((' GB', 1 << 30), (' MB', 1 << 20), (' KB', 1 << 10), (' %', 1)):
        if t.endswith(suf):
            try:
                return (0, float(t[:-len(suf)]) * mul, '')
            except ValueError:
                break
    try:
        return (0, float(t), '')
    except ValueError:
        return (1, 0, (text or '').lower())


class ListView(ResultView):
    """Report-mode list view (Win2K ListView, LVS_REPORT)."""
    can_export = True
    view_types = True

    def __init__(self, win, node, columns, sortable=True):
        super().__init__(win, node)
        self.columns = columns                 # [(title, width)] or (title, width, 'num')
        n = len(columns)
        self.store = Gtk.ListStore(object, *([str] * n), object, object)
        self.tv = Gtk.TreeView(model=self.store)
        self.tv.set_enable_search(True)
        self.tv.set_search_column(1)
        self.tv.set_fixed_height_mode(False)
        self.tv.set_headers_clickable(True)
        for i, col in enumerate(columns):
            title, width = col[0], col[1]
            c = Gtk.TreeViewColumn(title)
            c.set_resizable(True)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(width)
            if i == 0:
                pr = Gtk.CellRendererPixbuf()
                pr.set_padding(1, 0)
                pr.set_fixed_size(18, -1)      # rows without an icon keep the indent
                c.pack_start(pr, False)
                w2kui.surface_attr(c, pr, 0)
            tr = Gtk.CellRendererText()
            tr.set_property('ellipsize', Pango.EllipsizeMode.END)
            tr.set_padding(2, 0)
            c.pack_start(tr, True)
            c.add_attribute(tr, 'text', i + 1)
            if sortable:
                c.set_sort_column_id(i + 1)
                self.store.set_sort_func(i + 1, self._cmp, i + 1)
            self.tv.append_column(c)
        filler = Gtk.TreeViewColumn('')
        self.tv.append_column(filler)
        self.tv.connect('row-activated', self._activated)
        self.tv.connect('button-press-event', self._button)
        self.tv.get_selection().connect('changed', lambda *_: self.selection_changed())
        self.widget = w2kui.white_scroller(self.tv)
        self.widget.set_shadow_type(Gtk.ShadowType.IN)

    def _cmp(self, model, a, b, col):
        ka = model[a][-1]
        kb = model[b][-1]
        if isinstance(ka, dict) and col in ka:
            x, y = ka[col], kb[col]
        else:
            x, y = _sort_key(model[a][col]), _sort_key(model[b][col])
        return (x > y) - (x < y)

    def clear(self):
        self.store.clear()

    def add(self, icon, values, payload=None, sortkeys=None, overlay=None):
        surf = None
        if icon:
            surf = icon if not isinstance(icon, str) else w2kicons.surface(icon, 16, overlay)
        return self.store.append([surf] + [str(v) if v is not None else '' for v in values]
                                 + [payload, sortkeys])

    def set_rows(self, rows):
        """rows: iterable of (icon, values, payload)."""
        sid, order = self.store.get_sort_column_id()
        self.store.set_sort_column_id(-2, Gtk.SortType.ASCENDING)   # unsorted while filling
        self.tv.set_model(None)
        self.store.clear()
        for r in rows:
            self.add(*r)
        self.tv.set_model(self.store)
        if sid is not None and sid >= 0:
            self.store.set_sort_column_id(sid, order)

    def selected(self):
        m, it = self.tv.get_selection().get_selected()
        if it is None:
            return None
        return m[it][len(self.columns) + 1]

    def selected_iter(self):
        return self.tv.get_selection().get_selected()[1]

    def activate(self, payload):
        if self.has_properties() and self.can_properties():
            self.properties()

    def _activated(self, tv, path, col):
        it = self.store.get_iter(path)
        self.activate(self.store[it][len(self.columns) + 1])

    def _button(self, tv, ev):
        if ev.button == 3 and ev.type == Gdk.EventType.BUTTON_PRESS:
            pi = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if pi:
                tv.get_selection().select_path(pi[0])
            else:
                tv.get_selection().unselect_all()
            self.win.popup_action_menu(ev)
            return True
        return False

    def export_rows(self):
        head = [c[0] for c in self.columns]
        rows = [[r[i + 1] for i in range(len(self.columns))] for r in self.store]
        return head, rows

    def status(self):
        return ''


class ChildrenView(ListView):
    """Default view of a container node: its children in a one-column "Name" list."""
    can_export = True

    def __init__(self, win, node, columns=None):
        super().__init__(win, node, columns or [('Name', 220)])
        for c in node.children():
            self.add(c.icon, self.row_values(c), c)

    def row_values(self, c):
        return [c.title]

    def activate(self, payload):
        if isinstance(payload, Node):
            self.win.select_node(payload)


class MessageView(ResultView):
    """A white result pane with a message (used by stub snap-ins)."""

    def __init__(self, win, node, text):
        super().__init__(win, node)
        lab = Gtk.Label(label=text)
        lab.set_line_wrap(True)
        lab.set_justify(Gtk.Justification.CENTER)
        lab.set_max_width_chars(60)
        ev = Gtk.EventBox()
        ev.get_style_context().add_class('w2k-white')
        ev.add(lab)
        fr = Gtk.Frame()
        fr.set_shadow_type(Gtk.ShadowType.IN)
        fr.add(ev)
        self.widget = fr


def build_menu(items, accel=None, menu=None):
    menu = menu or Gtk.Menu()
    group = None
    for it in items:
        if it is SEP:
            menu.append(Gtk.SeparatorMenuItem())
            continue
        label, cb, sens = it[0], it[1], it[2]
        kind = it[3] if len(it) > 3 else None
        if kind == 'radio' or kind == 'radio-on':
            mi = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(group, label)
            group = mi
            mi.set_active(kind == 'radio-on')
            mi.set_draw_as_radio(True)
        elif kind in ('check', 'check-on'):
            mi = Gtk.CheckMenuItem.new_with_mnemonic(label)
            mi.set_active(kind == 'check-on')
        elif isinstance(cb, list):
            mi = Gtk.MenuItem.new_with_mnemonic(label)
            mi.set_submenu(build_menu(cb))
            cb = None
        else:
            mi = Gtk.MenuItem.new_with_mnemonic(label)
        mi.set_sensitive(bool(sens))
        if cb:
            if kind in ('radio', 'radio-on'):
                mi.connect('toggled', lambda m, cb=cb: cb() if m.get_active() else None)
            elif kind in ('check', 'check-on'):
                mi.connect('toggled', lambda m, cb=cb: cb(m.get_active()))
            else:
                mi.connect('activate', lambda m, cb=cb: GLib.idle_add(lambda: (cb(), False)[1]))
        menu.append(mi)
    menu.show_all()
    return menu


class ToolBtn(Gtk.ToolButton):
    """Toolbar button whose disabled image is drawn the Win2K way (embossed grey)."""

    def __init__(self, icon, tip, cb, toggle=False):
        super().__init__()
        self.icon = icon
        self._img_on = w2kicons.image(icon)
        self._img_off = w2kicons.image(icon, disabled=True)
        self.set_icon_widget(self._img_on)
        self.set_tooltip_text(tip)
        self.cb = cb
        self.connect('clicked', lambda *_: cb() if self.cb else None)
        self.connect('notify::sensitive', self._sens)

    def _sens(self, *_):
        img = self._img_on if self.get_sensitive() else self._img_off
        if self.get_icon_widget() is not img:
            self.set_icon_widget(img)
            img.show()


class ToggleBtn(Gtk.ToggleToolButton):
    def __init__(self, icon, tip, cb):
        super().__init__()
        self.set_icon_widget(w2kicons.image(icon))
        self.set_tooltip_text(tip)
        self.connect('toggled', lambda *_: cb(self.get_active()))


class MMCWindow(Gtk.Window):
    def __init__(self, title, icon, roots, show_tree=True, size=(640, 480), select=None,
                 help_text='', show_desc=False):
        super().__init__(title=title)
        w2kui.init_css()
        self.app_title = title
        self.icon_name = icon
        self.help_text = help_text
        self.set_icon_list(w2kicons.window_icons(icon))
        self.set_default_size(*size)
        self.roots = roots
        self.view = None
        self.node = None
        self.history = []
        self.hpos = -1
        self._navigating = False
        self.show_status = True

        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(vb)

        # ---- rebar: menu band + toolbar band ----
        self.rebar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.rebar.get_style_context().add_class('w2k-rebar')
        self.menuband = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.menuband.pack_start(w2kui.Gripper(), False, False, 0)
        self.menubar = Gtk.MenuBar()
        self.mi_action = Gtk.MenuItem.new_with_mnemonic('_Action')
        self.mi_view = Gtk.MenuItem.new_with_mnemonic('_View')
        for mi, fn in ((self.mi_action, self.action_items), (self.mi_view, self.view_items)):
            mi.set_submenu(Gtk.Menu())
            mi.fill = fn
            self.menubar.append(mi)
        self.menubar.connect('button-press-event', self._fill_menus)
        self.menuband.pack_start(self.menubar, False, False, 6)
        self.rebar.pack_start(self.menuband, False, False, 0)
        self.rebar.pack_start(w2kui.BandSep(), False, False, 0)
        self.rebar.pack_start(w2kui.Gripper(), False, False, 0)
        self.toolbar = Gtk.Toolbar()
        self.toolbar.set_style(Gtk.ToolbarStyle.ICONS)
        self.toolbar.set_icon_size(Gtk.IconSize.SMALL_TOOLBAR)
        self.toolbar.set_show_arrow(False)
        self.rebar.pack_start(self.toolbar, True, True, 0)
        vb.pack_start(self.rebar, False, False, 0)

        self.b_back = ToolBtn('tb-back', 'Back', self.go_back)
        self.b_fwd = ToolBtn('tb-forward', 'Forward', self.go_forward)
        self.b_up = ToolBtn('tb-up', 'Up one level', self.go_up)
        self.b_tree = ToggleBtn('tb-showtree', 'Show/Hide Console Tree/Favorites',
                                self.set_tree_visible)
        self.b_props = ToolBtn('tb-properties', 'Properties', self.do_properties)
        self.b_refresh = ToolBtn('tb-refresh', 'Refresh', self.do_refresh)
        self.b_export = ToolBtn('tb-export', 'Export List', self.do_export)
        self.b_help = ToolBtn('tb-help', 'Help', self.do_help)
        self.std_items = [self.b_back, self.b_fwd, Gtk.SeparatorToolItem(), self.b_up,
                          self.b_tree, Gtk.SeparatorToolItem()]
        for it in self.std_items:
            self.toolbar.insert(it, -1)
        self.verb_sep = Gtk.SeparatorToolItem()
        for it in (self.b_props, self.b_refresh, self.b_export, self.verb_sep, self.b_help):
            self.toolbar.insert(it, -1)
        self.snap_items = []

        # ---- body ----
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.set_wide_handle(False)
        self.paned.set_margin_top(2)
        self.treestore = Gtk.TreeStore(object, str, object)
        self.tree = Gtk.TreeView(model=self.treestore)
        self.tree.set_headers_visible(False)
        self.tree.set_enable_tree_lines(True)
        self.tree.set_show_expanders(True)
        self.tree.set_level_indentation(0)
        col = Gtk.TreeViewColumn()
        pr = Gtk.CellRendererPixbuf()
        pr.set_padding(1, 0)
        tr = Gtk.CellRendererText()
        tr.set_padding(2, 0)
        col.pack_start(pr, False)
        col.pack_start(tr, False)
        w2kui.surface_attr(col, pr, 0)
        col.add_attribute(tr, 'text', 1)
        w2kui.tree_text_highlight(self.tree, col, tr)
        self.tree.append_column(col)
        self.tree.connect('test-expand-row', self._expand)
        self.tree.get_selection().connect('changed', self._tree_sel)
        self.tree.connect('button-press-event', self._tree_button)
        import treekeys
        treekeys.attach(self.tree)
        self.treesw = w2kui.white_scroller(self.tree)
        self.treenb = Gtk.Notebook()
        self.treenb.get_style_context().add_class('w2k-tab-tree')
        self.treenb.append_page(self.treesw, Gtk.Label(label='Tree'))
        self.treenb.set_size_request(150, -1)
        self.paned.pack1(self.treenb, False, False)
        self.right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        # MMC description bar: sunken strip above the result pane (off unless asked for)
        self.descbar = Gtk.Frame()
        self.descbar.set_shadow_type(Gtk.ShadowType.IN)
        self.desclabel = Gtk.Label(xalign=0)
        self.desclabel.set_margin_start(3)
        self.desclabel.set_margin_top(1)
        self.desclabel.set_margin_bottom(1)
        self.descbar.add(self.desclabel)
        self.descbar.set_no_show_all(True)
        self.desclabel.show()
        self.descbar.set_visible(show_desc)
        self.right.pack_start(self.descbar, False, False, 0)
        self.paned.pack2(self.right, True, False)
        self.paned.set_position(int(size[0] * 0.36))
        vb.pack_start(self.paned, True, True, 0)

        self.statusbar = w2kui.StatusBar((0, 160, 120))
        vb.pack_start(self.statusbar, False, False, 0)

        for r in roots:
            self._add_tree_node(None, r)
        self.tree_visible = show_tree
        self.b_tree.set_active(show_tree)
        self.connect('key-press-event', self._key)
        self.show_all()
        self.set_tree_visible(show_tree)
        first = select or roots[0]

        def start():
            self.select_node(first)
            if len(roots) == 1:                  # Windows 2000 opens a console with its first level showing
                self.tree.expand_row(Gtk.TreePath.new_first(), False)
            if self.tree.get_mapped():
                self.tree.grab_focus()           # the arrow keys work at once
            return False
        GLib.idle_add(start)

    # ---- tree -------------------------------------------------------------------------
    def _add_tree_node(self, parent_iter, node):
        it = self.treestore.append(parent_iter, [w2kicons.surface(node.icon), node.title, node])
        if node.has_children():
            self.treestore.append(it, [None, '', None])     # placeholder
        return it

    def _fill(self, it):
        child = self.treestore.iter_children(it)
        if child is not None and self.treestore[child][2] is None:
            self.treestore.remove(child)
            node = self.treestore[it][2]
            for c in node.children():
                self._add_tree_node(it, c)

    def _expand(self, tv, it, path):
        self._fill(it)
        return False

    def _find_iter(self, node):
        chain = []
        n = node
        while n is not None:
            chain.append(n)
            n = n.parent
        chain.reverse()
        it = None
        for i, n in enumerate(chain):
            child = self.treestore.iter_children(it) if it is not None else self.treestore.get_iter_first()
            found = None
            while child is not None:
                if self.treestore[child][2] is n:
                    found = child
                    break
                child = self.treestore.iter_next(child)
            if found is None:
                return None
            it = found
            if i < len(chain) - 1:
                self._fill(it)
                self.tree.expand_row(self.treestore.get_path(it), False)
        return it

    def _tree_sel(self, sel):
        m, it = sel.get_selected()
        if it is None:
            return
        node = m[it][2]
        if node is not None and node is not self.node:
            self._show(node)

    def _tree_button(self, tv, ev):
        if ev.button == 3 and ev.type == Gdk.EventType.BUTTON_PRESS:
            pi = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if pi:
                tv.get_selection().select_path(pi[0])
                self.popup_action_menu(ev, scope=True)
            return True
        return False

    def select_node(self, node):
        it = self._find_iter(node)
        if it is not None and self.tree_visible:
            self.tree.get_selection().select_iter(it)
            self.tree.scroll_to_cell(self.treestore.get_path(it), None, False, 0, 0)
        if node is not self.node:
            self._show(node)

    def _show(self, node):
        if self.view:
            self.right.remove(self.view.widget)
            self.view.destroy()
        self.node = node
        if not self._navigating:
            self.history = self.history[:self.hpos + 1] + [node]
            self.hpos = len(self.history) - 1
        try:
            self.view = node.create_view(self)
        except Exception as e:   # keep the console alive if a snap-in fails
            self.view = MessageView(self, node, 'This snap-in could not be loaded:\n%s' % e)
        self.right.pack_start(self.view.widget, True, True, 0)
        self.view.widget.show_all()
        self._rebuild_snap_toolbar()
        self.update_ui()

    # ---- navigation -------------------------------------------------------------------
    def go_back(self):
        if self.hpos > 0:
            self.hpos -= 1
            self._nav()

    def go_forward(self):
        if self.hpos < len(self.history) - 1:
            self.hpos += 1
            self._nav()

    def _nav(self):
        self._navigating = True
        try:
            self.select_node(self.history[self.hpos])
        finally:
            self._navigating = False
        self.update_ui()

    def go_up(self):
        if self.node is not None and self.node.parent is not None:
            self.select_node(self.node.parent)

    def set_tree_visible(self, on):
        self.tree_visible = on
        self.treenb.set_visible(on)
        if on and self.node is not None:
            it = self._find_iter(self.node)
            if it is not None:
                self.tree.get_selection().select_iter(it)

    # ---- verbs ------------------------------------------------------------------------
    def do_properties(self):
        if self.view and self.view.can_properties():
            self.view.properties()

    def do_refresh(self):
        if self.view and self.view.can_refresh:
            self.view.refresh()

    def do_export(self):
        """True when the list was written to a file."""
        saved = False
        rows = self.view.export_rows() if self.view else None
        if not rows:
            return saved
        head, data = rows
        d = Gtk.FileChooserDialog(title='Export List', transient_for=self,
                                  action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        d.set_current_name('%s.txt' % self.node.title.replace('/', '-'))
        f1 = Gtk.FileFilter()
        f1.set_name('Text (Tab Delimited) (*.txt)')
        f1.add_pattern('*.txt')
        f2 = Gtk.FileFilter()
        f2.set_name('Text (Comma Delimited) (*.csv)')
        f2.add_pattern('*.csv')
        d.add_filter(f1)
        d.add_filter(f2)
        if d.run() == Gtk.ResponseType.OK:
            fn = d.get_filename()
            delim = ',' if fn.endswith('.csv') or d.get_filter() is f2 else '\t'
            try:
                with open(fn, 'w', newline='', encoding='utf-8') as fh:
                    w = csv.writer(fh, delimiter=delim, lineterminator='\r\n')
                    w.writerow(head)
                    w.writerows(data)
                saved = True
            except OSError as e:
                w2kui.msgbox(self, str(e), self.app_title, 'error')
        d.destroy()
        return saved

    def do_help(self):
        text = (self.node.help_text if self.node and self.node.help_text else self.help_text)
        w2kui.msgbox(self, text or self.app_title, self.app_title, 'info')

    # ---- menus ------------------------------------------------------------------------
    def _fill_menus(self, *_):
        """Fill Action and View just before one of them opens. A menu is never replaced: the open one holds the mouse and
        the keyboard, and a window whose open menu goes away reacts to nothing any more."""
        for mi in self.menubar.get_children():
            m = mi.get_submenu()
            if not m.get_visible():
                for c in m.get_children():
                    c.destroy()
                build_menu(mi.fill(), menu=m)
        return False

    def action_items(self, scope=False):
        v = self.view
        items = []
        if v is not None:
            items += [i for i in v.actions()]
        if items and items[-1] is not SEP:
            items.append(SEP)
        if v is not None and v.can_refresh:
            items.append(('Re_fresh', self.do_refresh, True))
        if v is not None and v.can_export:
            items.append(('E_xport List...', self.do_export, True))
        if items and items[-1] is not SEP:
            items.append(SEP)
        if v is not None and v.has_properties():
            items.append(('P_roperties', self.do_properties, v.can_properties()))
            items.append(SEP)
        items.append(('_Help', self.do_help, True))
        return items

    def view_items(self):
        v = self.view
        items = list(v.view_menu()) if v else []
        if v is not None and v.view_types:
            if items:
                items.append(SEP)
            items += [('Choose _Columns...', None, False), SEP,
                      ('Lar_ge Icons', None, False, 'radio'),
                      ('S_mall Icons', None, False, 'radio'),
                      ('_List', None, False, 'radio'),
                      ('_Detail', None, True, 'radio-on')]
        if items:
            items.append(SEP)
        items.append(('C_ustomize...', self.customize, True))
        return items

    def popup_action_menu(self, ev, scope=False):
        m = build_menu(self.action_items(scope))
        m.attach_to_widget(self, None)
        m.popup_at_pointer(ev)

    def customize(self):
        d = w2kui.PropertySheet(self, 'Customize View', width=330, apply_button=False,
                                buttons=[('OK', lambda: d.destroy())])
        d.nb.set_show_tabs(False)
        d.nb.set_show_border(False)
        box = d.page('x', border=4)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        opts = [('Console tree', self.tree_visible, self.b_tree.set_active),
                ('Standard menus (Action and View)', self.menuband.get_visible(),
                 self.menuband.set_visible),
                ('Standard toolbar', self.toolbar.get_visible(), self.toolbar.set_visible),
                ('Status bar', self.statusbar.get_visible(), self.statusbar.set_visible),
                ('Description bar', self.descbar.get_visible(), self.descbar.set_visible),
                ('Taskpad navigation tabs', False, None)]
        for t, on, fn in opts:
            cb = Gtk.CheckButton.new_with_label(t)
            cb.set_active(on)
            cb.set_sensitive(fn is not None)
            if fn:
                cb.connect('toggled', lambda c, fn=fn: fn(c.get_active()))
            inner.pack_start(cb, False, False, 0)
        box.pack_start(w2kui.groupbox('MMC', inner), False, False, 0)
        inner2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for t in ('Menus', 'Toolbars'):
            cb = Gtk.CheckButton.new_with_label(t)
            cb.set_active(True)
            cb.set_sensitive(False)
            inner2.pack_start(cb, False, False, 0)
        box.pack_start(w2kui.groupbox('Snap-in', inner2), False, False, 0)
        d.show_all()

    # ---- UI state ---------------------------------------------------------------------
    def _rebuild_snap_toolbar(self):
        for it in self.snap_items:
            self.toolbar.remove(it)
        self.snap_items = []
        tb = self.view.toolbar() if self.view else []
        if tb:
            sep = Gtk.SeparatorToolItem()
            self.toolbar.insert(sep, -1)
            self.snap_items.append(sep)
            for icon, tip, cb, sens in tb:
                b = ToolBtn(icon, tip, cb)
                b.sens_fn = sens
                self.toolbar.insert(b, -1)
                self.snap_items.append(b)
        self.toolbar.show_all()

    def update_ui(self):
        v = self.view
        self.b_back.set_sensitive(self.hpos > 0)
        self.b_fwd.set_sensitive(self.hpos < len(self.history) - 1)
        self.b_up.set_sensitive(bool(self.node and self.node.parent))
        self.b_props.set_visible(bool(v and v.has_properties()))
        self.b_props.set_sensitive(bool(v and v.can_properties()))
        self.b_refresh.set_visible(bool(v and v.can_refresh))
        self.b_export.set_visible(bool(v and v.can_export))
        self.verb_sep.set_visible(bool(v and (v.has_properties() or v.can_refresh or v.can_export)))
        for b in self.snap_items:
            fn = getattr(b, 'sens_fn', None)
            if fn is not None:
                b.set_sensitive(bool(fn() if callable(fn) else fn))
        self.statusbar.set(0, v.status() if v else '')
        self.desclabel.set_text((v.description() if v else '') or '')

    def _key(self, w, ev):
        if ev.keyval in (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_F10) or ev.state & Gdk.ModifierType.MOD1_MASK:
            self._fill_menus()
        if ev.keyval == Gdk.KEY_Delete and not isinstance(self.get_focus(), Gtk.Entry) and self.view:
            for a in self.view.actions() or []:  # the Delete entry of the Action menu, if there is one
                if a is not SEP and len(a) > 2 and a[0].replace('_', '').startswith('Delete') and a[2] and callable(a[1]):
                    a[1]()
                    return True
        if ev.keyval == Gdk.KEY_F5:
            self.do_refresh()
            return True
        if ev.keyval == Gdk.KEY_Return and ev.state & Gdk.ModifierType.MOD1_MASK:
            self.do_properties()
            return True
        if ev.keyval == Gdk.KEY_Left and ev.state & Gdk.ModifierType.MOD1_MASK:
            self.go_back()
            return True
        if ev.keyval == Gdk.KEY_Right and ev.state & Gdk.ModifierType.MOD1_MASK:
            self.go_forward()
            return True
        return False


def run_console(win):
    win.connect('destroy', Gtk.main_quit)
    Gtk.main()
