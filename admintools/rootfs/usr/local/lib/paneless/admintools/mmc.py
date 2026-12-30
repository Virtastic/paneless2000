"""A Microsoft Management Console 1.2 (Windows 2000) frame for GTK3.

MMCWindow reproduces a Win2K console opened in user mode (SDI), e.g. compmgmt.msc:
  rebar:   [|Action  View] [|<- -> | Up  Show/Hide Tree | Properties Refresh Export | Help | snap-in buttons]
  body:    "Tree" tab with the console tree  ||  result pane (list view or snap-in view)
  bottom:  status bar
Snap-ins are trees of Node objects; a selected node creates a ResultView for the right pane.
"""
import csv
import json
import os
import subprocess

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402
from paneless_menu import popup_at

import w2kicons  # noqa: E402
import w2klist  # noqa: E402
import w2kui  # noqa: E402

SEP = None   # menu separator marker
COLUMNS = os.path.expanduser('~/.config/paneless/mmc-columns.json')     # what Choose Columns was left at, per list


# icon of a snap-in's item: its topic in Windows Help; the items below it have the same
TOPICS = {'compmgmt': 'compmgmt', 'systools': 'compmgmt', 'storage': 'compmgmt', 'svcapps': 'compmgmt', 'eventvwr': 'eventvwr', 'eventlog-log': 'eventvwr',
          'services': 'services', 'devmgr': 'devmgr', 'disk': 'diskmgmt', 'logdrives': 'diskmgmt', 'defrag': 'defrag', 'removable': 'removable',
          'indexing': 'indexing', 'lusrmgr': 'lusrmgr', 'shares': 'shares', 'perflogs': 'perfmon', 'sysmon': 'perfmon', 'sec-folder': 'secpol',
          'gpedit': 'gpedit', 'certs': 'certmgr', 'sysinfo': 'sysinfo', 'faxserv': 'fax_mgmt_welcome'}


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
    can_print = False           # Print is a button too, not only a command of the menu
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
        self.mode, self.icons, self.names = 'detail', None, {}
        self.cols = []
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
            tr = w2klist.Cell(first=i == 0)
            c.pack_start(tr, True)
            if i == 0:
                c.set_cell_data_func(tr, self._first, None)
            else:
                c.add_attribute(tr, 'text', i + 1)
            if sortable:
                c.set_sort_column_id(i + 1)
                self.store.set_sort_func(i + 1, self._cmp, i + 1)
            self.tv.append_column(c)
            self.cols.append(c)
            if i == 0:
                self.name_cell = tr
                self.renamed = None
                tr.connect('edited', self._edited)
                tr.connect('editing-canceled', lambda r: r.set_property('editable', False))
        filler = Gtk.TreeViewColumn('')
        self.tv.append_column(filler)
        w2klist.dress(self.tv)
        self.tv.connect('row-activated', self._activated)
        self.tv.connect('button-press-event', self._button)
        self.tv.get_selection().connect('changed', lambda *_: self.selection_changed())
        self.widget = w2kui.white_scroller(self.tv)
        self.widget.set_shadow_type(Gtk.ShadowType.IN)
        w2klist.full_height(self.widget)

    @staticmethod
    def _first(_c, cell, model, it, _d):
        cell.picture = model[it][0]
        cell.set_property('text', model[it][1] or '')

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
            if isinstance(icon, str):
                self.names[id(surf)] = (surf, icon, overlay)       # Large Icons asks for the big one
        return self.store.append([surf] + [str(v) if v is not None else '' for v in values]
                                 + [payload, sortkeys])

    def set_rows(self, rows):
        """rows: iterable of (icon, values, payload)."""
        sid, order = self.store.get_sort_column_id()
        self.store.set_sort_column_id(-2, Gtk.SortType.ASCENDING)   # unsorted while filling
        self.tv.set_model(None)
        if self.icons:
            self.icons.set_model(None)
        self.store.clear()
        for r in rows:
            self.add(*r)
        self.tv.set_model(self.store)
        if self.icons:
            self.icons.set_model(self.store)
        if sid is not None and sid >= 0:
            self.store.set_sort_column_id(sid, order)

    def selected(self):
        m, it = self.tv.get_selection().get_selected()
        if it is None:
            return None
        return m[it][len(self.columns) + 1]

    def select(self, row):
        """Select this row of the store and put the keyboard there: Enter and the arrows go on from it"""
        path = self.store.get_path(row.iter)
        self.tv.set_cursor(path, None, False)
        self.tv.scroll_to_cell(path, None, False, 0, 0)

    def begin_rename(self, done):
        """The name of the selected line in a box, as F2 or Rename does; done(new name) after Enter"""
        it = self.selected_iter()
        if it is not None and self.mode == 'detail':
            self.renamed = done
            self.name_cell.set_property('editable', True)
            self.tv.grab_focus()
            self.tv.set_cursor_on_cell(self.store.get_path(it), self.cols[0], self.name_cell, True)

    def _edited(self, cell, _path, new):
        cell.set_property('editable', False)
        done, self.renamed = self.renamed, None
        if done:
            done(new.strip())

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
                tv.set_cursor(pi[0])
            else:
                tv.get_selection().unselect_all()
            tv.grab_focus()                      # as in Windows: the list has the keyboard now
            self.win.popup_action_menu(ev)
            return True
        return False

    def export_rows(self):
        shown = [self.cols.index(c) for c in self.tv.get_columns() if c in self.cols and c.get_visible()]
        head = [self.columns[i][0] for i in shown]
        rows = [[r[i + 1] for i in shown] for r in self.store]
        return head, rows

    def status(self):
        return ''

    def focus(self):
        """The keyboard in the list, with its first line ready"""
        w = self.icons if self.mode != 'detail' else self.tv
        w.grab_focus()
        if self.mode == 'detail' and len(self.store) and self.tv.get_cursor()[0] is None:
            self.tv.set_cursor(Gtk.TreePath.new_first(), None, False)
            self.tv.get_selection().unselect_all()

    # ---- Large Icons, Small Icons, List, Detail ------------------------------------------------
    def set_mode(self, mode):
        """The list as icons: the same rows and the same selection, another widget in the frame"""
        if mode == self.mode:
            return
        self.mode = mode
        old = self.widget.get_child()
        if old is not None:
            self.widget.remove(old)
        if self.icons is not None:
            self.icons.destroy()
            self.icons = None
        if mode == 'detail':
            self.widget.add(self.tv)
            self.tv.show()
            self.focus()
            m, it = self.tv.get_selection().get_selected()
            if it is not None:
                GLib.idle_add(lambda p=m.get_path(it): self.tv.scroll_to_cell(p, None, False, 0, 0) and None)
            return
        big = mode == 'large'
        iv = self.icons = Gtk.IconView(model=self.store)
        iv.set_selection_mode(Gtk.SelectionMode.BROWSE)
        iv.set_item_orientation(Gtk.Orientation.VERTICAL if big else Gtk.Orientation.HORIZONTAL)
        iv.set_item_width(75 if big else 160)
        iv.set_row_spacing(6 if big else 0)
        iv.set_column_spacing(0)
        iv.set_item_padding(1)
        iv.set_margin(2)
        if mode == 'list':
            iv.set_columns(1)
        pr, tr = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        if big:
            pr.set_alignment(0.5, 0.5)
            tr.set_property('alignment', Pango.Alignment.CENTER)
            tr.set_property('wrap-mode', Pango.WrapMode.WORD_CHAR)
            tr.set_property('wrap-width', 73)
            tr.set_alignment(0.5, 0)
        else:
            tr.set_property('ellipsize', Pango.EllipsizeMode.END)
        iv.pack_start(pr, False)
        iv.pack_start(tr, True)
        iv.add_attribute(tr, 'text', 1)

        def picture(_l, cell, model, it, _d):
            surf = model[it][0]
            known = self.names.get(id(surf))
            cell.set_property('surface', w2kicons.surface(known[1], 32, known[2]) if big and known else surf)
        iv.set_cell_data_func(pr, picture, None)

        def moved(_iv):
            sel = self.tv.get_selection()
            paths = iv.get_selected_items()
            sel.select_path(paths[0]) if paths else sel.unselect_all()

        def pressed(_iv, ev):
            if ev.button == 3 and ev.type == Gdk.EventType.BUTTON_PRESS:
                path = iv.get_path_at_pos(int(ev.x), int(ev.y))
                iv.select_path(path) if path else iv.unselect_all()
                iv.grab_focus()
                self.win.popup_action_menu(ev)
                return True
            return False
        typed = ['', 0]

        def key(_iv, ev):
            """Typing goes to the next name that begins so (the list does it by itself in Detail)"""
            c = chr(Gdk.keyval_to_unicode(ev.keyval) or 0)
            if not c.isprintable() or c == '\0' or ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK) or c == ' ' and not typed[0]:
                return False
            typed[0] = (typed[0] if ev.time - typed[1] < 1000 else '') + c.lower()
            typed[1] = ev.time
            hit = next((r.path for r in self.store if (r[1] or '').lower().startswith(typed[0])), None)
            if hit is not None:
                iv.select_path(hit)
                iv.set_cursor(hit, None, False)
                iv.scroll_to_path(hit, False, 0, 0)
            return True
        iv.connect('key-press-event', key)
        m, it = self.tv.get_selection().get_selected()
        iv.connect('item-activated', lambda _iv, path: self._activated(self.tv, path, None))
        iv.connect('button-press-event', pressed)
        self.widget.add(iv)
        iv.show()
        if it is not None:
            iv.select_path(m.get_path(it))
            iv.set_cursor(m.get_path(it), None, False)
        iv.connect('selection-changed', moved)
        iv.grab_focus()

    # ---- Choose Columns ------------------------------------------------------------------------
    def _columns_key(self):
        return '%s|%s' % (self.win.app_title, type(self).__name__ if self.node is None else type(self).__name__ + '|' + self.node.title)

    def shown_columns(self):
        return [self.columns[self.cols.index(c)][0] for c in self.tv.get_columns() if c in self.cols and c.get_visible()]

    def set_columns(self, titles, save=True):
        """Show these columns in this order; the first one always stays (it carries the icon)"""
        names = [c[0] for c in self.columns]
        want = [t for t in titles if t in names]
        if not want or want[0] != names[0]:
            want = [names[0]] + [t for t in want if t != names[0]]
        prev = None
        for t in want + [n for n in names if n not in want]:
            c = self.cols[names.index(t)]
            c.set_visible(t in want)
            self.tv.move_column_after(c, prev)
            prev = c
        if save:
            known = read_columns()
            if want == names:
                known.pop(self._columns_key(), None)
            else:
                known[self._columns_key()] = want
            try:
                os.makedirs(os.path.dirname(COLUMNS), exist_ok=True)
                with open(COLUMNS + '.new', 'w', encoding='utf-8') as f:
                    json.dump(known, f, indent=1)
                os.replace(COLUMNS + '.new', COLUMNS)
            except OSError:
                pass

    def restore_columns(self):
        want = read_columns().get(self._columns_key())
        if isinstance(want, list):
            self.set_columns([t for t in want if isinstance(t, str)], save=False)

    def choose_columns(self):
        """Modify Columns (mmcndmgr.dll, dialog 1070)"""
        import tpl
        d = tpl.dlg(self.win, 'mmcndmgr', 1070)
        p = d.page
        names = [c[0] for c in self.columns]
        hidden, shown = 4084, 4088

        def fill(on, sel_hidden=None, sel_shown=None):
            tpl.listbox(p, hidden, [n for n in names if n not in on])
            tpl.listbox(p, shown, on)
            for cid, s in ((hidden, sel_hidden), (shown, sel_shown)):
                for i, r in enumerate(p.w[cid].get_model()):
                    if r[1] == s:
                        p.w[cid].get_selection().select_path(i)
            state()

        def on():
            return [r[1] for r in p.w[shown].get_model()]

        def cur(cid):
            m, it = p.w[cid].get_selection().get_selected()
            return m[it][1] if it else None

        def state(*_):
            s, lst = cur(shown), on()
            p.sensitive(4085, cur(hidden) is not None)
            p.sensitive(4086, s is not None and s != names[0])
            p.sensitive(4089, s in lst and lst.index(s) > 1)
            p.sensitive(4090, s in lst and 0 < lst.index(s) < len(lst) - 1)

        def move(step):
            lst, s = on(), cur(shown)
            i = lst.index(s)
            lst[i], lst[i + step] = lst[i + step], lst[i]
            fill(lst, sel_shown=s)

        def put():
            s = cur(hidden)
            if s:
                fill(on() + [s], sel_shown=s)

        def take():
            s = cur(shown)
            if s and s != names[0]:
                fill([n for n in on() if n != s], sel_hidden=s)
        p.click(4085, put)
        p.click(4086, take)
        p.click(4087, lambda: fill(names))
        p.click(4089, lambda: move(-1))
        p.click(4090, lambda: move(1))
        for cid, fn in ((hidden, put), (shown, take)):
            p.w[cid].get_selection().connect('changed', state)
            p.w[cid].connect('row-activated', lambda *_a, fn=fn: fn())
        d.show_all()
        fill(self.shown_columns())
        if d.run() == tpl.OK:
            self.set_columns(on())
        d.destroy()


def read_columns():
    try:
        with open(COLUMNS, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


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

    def actions(self):
        c = self.selected()
        if self.win.on_line() and isinstance(c, Node):
            return [('_Open', lambda: self.win.select_node(c), True)]
        return super().actions()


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


def tree_keys(tv):
    """Right opens a branch or goes to its first item, Left closes it or goes to the item above (a tree of Windows)"""
    def key(_w, ev):
        path = tv.get_cursor()[0]
        right = ev.keyval in (Gdk.KEY_Right, Gdk.KEY_KP_Right)
        if path is None or not right and ev.keyval not in (Gdk.KEY_Left, Gdk.KEY_KP_Left) or ev.state & (
                Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK):
            return False
        to = path.copy()
        if right:
            if tv.expand_row(path, False) or not tv.row_expanded(path):
                return True
            to.down()
        elif tv.row_expanded(path):
            tv.collapse_row(path)
            return True
        elif path.get_depth() < 2 or not to.up():
            return True
        tv.set_cursor(to, None, False)
        return True
    tv.connect('key-press-event', key)


def build_menu(items, accel=None, menu=None):
    menu = menu or Gtk.Menu()
    group = None
    for it in items:
        if it is SEP:
            menu.append(Gtk.SeparatorMenuItem())
            group = None                                    # behind a line another choice begins
            continue
        (label, _t, keys), cb, sens = it[0].partition('\t'), it[1], it[2]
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
        if keys and isinstance(mi.get_child(), Gtk.AccelLabel):            # 'Open...\tCtrl+O': the keys stand at the right edge
            mi.get_child().set_accel(*Gtk.accelerator_parse(keys.replace('Ctrl+', '<Control>').replace('Shift+', '<Shift>')))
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
        self.get_child().connect('draw', self._draw)

    @staticmethod
    def _draw(b, cr):
        """A button that is down has a hatched face, and its picture lies one pixel lower"""
        if not b.get_active():
            return False
        w, h = b.get_allocated_width(), b.get_allocated_height()
        w2klist.edge(cr, 0, 0, w, h, w2klist.SHADOW, w2klist.WHITE)
        cr.set_source_rgb(1, 1, 1)
        for y in range(2, h - 2):
            for x in range(2 + y % 2, w - 2, 2):
                cr.rectangle(x, y, 1, 1)
        cr.fill()
        img = b.get_child()
        while isinstance(img, Gtk.Container):
            img = img.get_children()[0]
        a = img.get_allocation()
        o = b.get_allocation()
        cr.translate(a.x - o.x + 1, a.y - o.y + 1)
        img.draw(cr)
        return True


class Console:
    """One console window without its frame: rebar, tree, result pane, status bar. MMCWindow is a console with a window of its
    own; an own console of mmc (mmcauthor.py) has several of them in one window. `top` is the window for dialogs, `host` what
    the snap-ins get as their window."""
    author = False              # Favorites menu and tab, New Window from Here, taskpads

    def build(self, vb, top, title, roots, show_tree=True, size=(640, 480), select=None, help_text='', show_desc=False):
        w2kui.init_css()
        self.top = top
        self.host = top
        self.app_title = title
        self.help_text = help_text
        self.roots = roots
        self.view = None
        self.node = None
        self.history = []
        self.hpos = -1
        self._navigating = False
        self.show_status = True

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
        self.mi_tools = Gtk.MenuItem.new_with_mnemonic('_Tools')            # only System Information has one
        self.mi_tools.set_submenu(Gtk.Menu())
        self.mi_tools.fill = lambda: self.node_tools() or []
        self.mi_tools.set_no_show_all(True)
        self.menubar.append(self.mi_tools)
        if self.author:
            self.mi_fav = Gtk.MenuItem.new_with_mnemonic('_Favorites')
            self.mi_fav.set_submenu(Gtk.Menu())
            self.mi_fav.fill = self.favorite_items
            self.menubar.append(self.mi_fav)
        self.menubar.connect('button-press-event', self._fill_menus)
        self.menubar.set_margin_end(1)
        self.menuband.pack_start(self.menubar, False, False, 2)
        self.rebar.pack_start(self.menuband, False, False, 0)
        self.rebar.pack_start(w2kui.BandSep(), False, False, 0)
        self.rebar.pack_start(w2kui.Gripper(), False, False, 0)
        self.toolbar = Gtk.Toolbar()
        self.toolbar.set_style(Gtk.ToolbarStyle.ICONS)
        self.toolbar.set_icon_size(Gtk.IconSize.SMALL_TOOLBAR)
        self.toolbar.set_show_arrow(False)
        self.toolbar.set_margin_end(1)
        self.rebar.pack_start(self.toolbar, False, False, 0)
        # the buttons of the snap-in are a band of their own
        self.snapband = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.snapband.pack_start(w2kui.BandSep(), False, False, 0)
        self.snapband.pack_start(w2kui.Gripper(), False, False, 0)
        self.snapbar = Gtk.Toolbar()
        self.snapbar.set_style(Gtk.ToolbarStyle.ICONS)
        self.snapbar.set_icon_size(Gtk.IconSize.SMALL_TOOLBAR)
        self.snapbar.set_show_arrow(False)
        self.snapband.pack_start(self.snapbar, False, False, 0)
        self.snapband.set_no_show_all(True)
        self.rebar.pack_start(self.snapband, False, False, 0)
        vb.pack_start(self.rebar, False, False, 0)

        self.b_back = ToolBtn('tb-back', 'Back', self.go_back)
        self.b_fwd = ToolBtn('tb-forward', 'Forward', self.go_forward)
        self.b_up = ToolBtn('tb-up', 'Up one level', self.go_up)
        self.b_tree = ToggleBtn('tb-showtree', 'Show/Hide Console Tree/Favorites',
                                self.set_tree_visible)
        self.b_props = ToolBtn('tb-properties', 'Properties', self.do_properties)
        self.b_print = ToolBtn('tb-print', 'Print', lambda: self.view.print_())
        self.b_refresh = ToolBtn('tb-refresh', 'Refresh', self.do_refresh)
        self.b_export = ToolBtn('tb-export', 'Export List', self.do_export)
        self.b_help = ToolBtn('tb-help', 'Help', self.do_help)
        self.std_items = [self.b_back, self.b_fwd, Gtk.SeparatorToolItem(), self.b_up,
                          self.b_tree, Gtk.SeparatorToolItem()]
        for it in self.std_items:
            self.toolbar.insert(it, -1)
        self.verb_sep = Gtk.SeparatorToolItem()
        for it in (self.b_props, self.b_print, self.b_refresh, self.b_export, self.verb_sep, self.b_help):
            self.toolbar.insert(it, -1)
        self.snap_items = []

        # ---- body ----
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.set_wide_handle(False)
        self.paned.get_style_context().add_class('w2k-console-body')
        self.treestore = Gtk.TreeStore(object, str, object)
        self.tree = Gtk.TreeView(model=self.treestore)
        self.tree.set_search_column(1)
        # the first item of a console has no [+]; an open folder shows the open picture
        w2klist.tree(self.tree, root_lines=False,
                     opened=lambda r: w2kicons.surface('folder-open') if r[2] is not None and r[2].icon == 'folder' else None)
        self.tree.connect('test-expand-row', self._expand)
        self.tree.get_selection().connect('changed', self._tree_sel)
        self.tree.connect('button-press-event', self._tree_button)
        tree_keys(self.tree)
        import treekeys
        treekeys.attach(self.tree)
        self.treesw = w2kui.white_scroller(self.tree)
        self.treenb = Gtk.Notebook()
        self.treenb.get_style_context().add_class('w2k-tab-tree')
        self.treenb.append_page(self.treesw, Gtk.Label(label='Tree'))
        self.treenb.set_size_request(60, -1)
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
        self.paned.set_position(178)              # as wide as mmc makes it at first
        vb.pack_start(self.paned, True, True, 0)

        self.statusbar = w2kui.StatusBar((0, 133, 85))
        vb.pack_start(self.statusbar, False, False, 0)

        for r in roots:
            self._add_tree_node(None, r)
        self.tree_visible = show_tree
        self.b_tree.set_active(show_tree)
        vb.show_all()
        self.set_tree_visible(show_tree)
        first = select or roots[0]

        def start():
            self.select_node(first)
            if len(roots) == 1:                  # Windows 2000 opens a console with its first level showing
                self.tree.expand_row(Gtk.TreePath.new_first(), False)
            if self.tree.get_mapped():
                self.tree.grab_focus()           # the arrow keys work at once
            elif hasattr(self.view, 'focus'):
                self.view.focus()                # services.msc has no tree: the list has the keyboard
            self.started()
            return False
        GLib.idle_add(start)

    def started(self):
        """The first item is shown"""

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

    def add_node(self, parent, node):
        """A new item at the end of `parent`, and go there"""
        parent.children().append(node)
        node.parent = parent
        it = self._find_iter(parent)
        if it is not None:
            child = self.treestore.iter_children(it)
            if child is None or self.treestore[child][2] is not None:       # else: not opened yet, it fills itself
                self._add_tree_node(it, node)
        self.select_node(node)

    def remove_node(self, node):
        parent, it = node.parent, self._find_iter(node)
        self.history = [n for n in self.history if n is not node]
        self.hpos = len(self.history) - 1
        parent.children().remove(node)
        self.select_node(parent)
        if it is not None:
            self.treestore.remove(it)
        self.update_ui()

    def refill_node(self, node):
        """The items below `node` are others now"""
        for c in node.children():
            c.parent = node
        self.history = [n for n in self.history if n is node]
        self.hpos = len(self.history) - 1
        it = self._find_iter(node)
        self.tree.get_selection().unselect_all()
        while it is not None:
            child = self.treestore.iter_children(it)
            if child is None:
                break
            self.treestore.remove(child)
        for c in node.children() if it is not None else ():
            self._add_tree_node(it, c)
        self.node = None
        self.select_node(node)
        if it is not None:
            self.tree.expand_row(self.treestore.get_path(it), False)

    def rename_node(self, node, title):
        node.title = title
        it = self._find_iter(node)
        if it is not None:
            self.treestore[it][1] = title
        self.update_ui()

    def _find_iter(self, node):
        chain = []
        n = node
        while n is not None:
            chain.append(n)
            n = None if n in self.roots else n.parent       # a window can begin further down (New Window from Here)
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
            self.unplace()
            self.view.destroy()
        self.node = node
        if not self._navigating:
            self.history = self.history[:self.hpos + 1] + [node]
            self.hpos = len(self.history) - 1
        try:
            self.view = node.create_view(self.host)
        except Exception as e:   # keep the console alive if a snap-in fails
            self.view = MessageView(self.host, node, 'This snap-in could not be loaded:\n%s' % e)
        if isinstance(self.view, ListView):
            self.view.restore_columns()
        self.place()
        self._rebuild_snap_toolbar()
        self.update_ui()

    def unplace(self):
        self.right.remove(self.view.widget)

    def place(self):
        """The result pane of the selected item goes into the window"""
        self.right.pack_start(self.view.widget, True, True, 0)
        self.view.widget.show_all()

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
        if self.node is not None and self.node.parent is not None and self.node not in self.roots:
            self.select_node(self.node.parent)

    def set_tree_visible(self, on):
        self.tree_visible = on
        self.treenb.set_visible(on)
        if on and self.node is not None:
            it = self._find_iter(self.node)
            if it is not None:
                self.tree.get_selection().select_iter(it)

    # ---- verbs ------------------------------------------------------------------------
    for_tree = False                                # the menu being filled was opened on the item in the tree

    def on_line(self):
        """The command is about the marked line of the list: then the menu leaves out what belongs to the item in the tree"""
        return not self.for_tree and isinstance(self.view, ListView) and self.view.selected() is not None and not (self.tree_visible and self.tree.has_focus())

    def scoped(self):
        """The command is about the item in the tree, not about a line of the list"""
        return self.tree_visible and self.tree.has_focus() and hasattr(self.view, 'scope_properties')

    def do_properties(self):
        if self.scoped():
            self.view.scope_properties()
        elif self.view and self.view.can_properties():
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
        d = Gtk.FileChooserDialog(title='Export List', transient_for=self.top,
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
                w2kui.msgbox(self.top, str(e), self.app_title, 'error')
        d.destroy()
        return saved

    def do_help(self):
        """Windows Help at the topic of the snap-in that the item belongs to, as each snap-in of Windows 2000 opens its own book"""
        n, name = self.node, None
        while n is not None and name is None:
            n, name = n.parent, TOPICS.get(n.icon)
        name = '%s.htm' % (name or 'mmc')
        if os.path.exists('/usr/share/paneless/help/topics/' + name):
            try:
                subprocess.Popen(['paneless-help', name], start_new_session=True)
                return
            except OSError:
                pass
        text = (self.node.help_text if self.node and self.node.help_text else self.help_text)
        w2kui.msgbox(self.top, text or self.app_title, self.app_title, 'info')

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
        self.for_tree = scope
        items = []
        if v is not None:
            items += [i for i in v.actions()]
        if items and items[-1] is not SEP:
            items.append(SEP)
        own = self.popped and getattr(v, 'own_popup', False)     # the menu of one volume holds only its own commands
        if v is not None and v.can_refresh and not own:
            items.append(('Re_fresh', self.do_refresh, True))
        if v is not None and v.can_export and not own and not self.on_line():
            items.append(('Export _List...', self.do_export, True))
        if items and items[-1] is not SEP:
            items.append(SEP)
        if v is not None and v.has_properties():
            own = scope and hasattr(v, 'scope_properties')
            items.append(('P_roperties', v.scope_properties if own else self.do_properties, own or self.scoped() or v.can_properties()))
            items.append(SEP)
        items = self.author_items(items, scope or self.tree_visible and self.tree.has_focus())
        items.append(('_Help', self.do_help, True))
        return items

    def author_items(self, items, scope):
        """What an own console adds to the Action menu (mmcauthor.py)"""
        return items

    def view_items(self):
        v = self.view
        items = list(v.view_menu()) if v else []
        if v is not None and v.view_types:
            if items:
                items.append(SEP)
            icons = isinstance(v, ListView)
            items += [('Choose C_olumns...', v.choose_columns if icons else None,
                       icons and v.mode == 'detail' and len(v.columns) > 1), SEP]
            items += [(t, (lambda m=m: v.set_mode(m)) if icons else None, icons or m == 'detail',
                       'radio-on' if m == (v.mode if icons else 'detail') else 'radio')
                      for t, m in (('Lar_ge Icons', 'large'), ('S_mall Icons', 'small'), ('_List', 'list'), ('_Detail', 'detail'))]
        if items:
            items.append(SEP)
        items.append(('C_ustomize...', self.customize, True))
        return items

    popped = False                                  # the menu being filled is the one of the right mouse button in the list

    def popup_action_menu(self, ev, scope=False):
        self.popped = not scope
        m = build_menu(self.action_items(scope))
        self.popped = False
        m.attach_to_widget(self.top, None)
        m.popup_at_pointer(ev)

    PARTS = ((4143, 'tree'), (4144, 'menus'), (4139, 'toolbar'), (4141, 'status'), (4142, 'desc'), (4145, 'tabs'), (4138, 'snapmenus'), (4140, 'snaptools'))
    snap_menus = snap_tools = True
    show_tabs = True

    def part(self, name, on=None):
        """Is this part of the window shown? With `on`: show or hide it."""
        w = {'menus': self.menubar, 'toolbar': self.toolbar, 'status': self.statusbar, 'desc': self.descbar}.get(name)
        if on is None:
            return self.tree_visible if name == 'tree' else w.get_visible() if w is not None else getattr(self, {'tabs': 'show_tabs', 'snapmenus': 'snap_menus', 'snaptools': 'snap_tools'}[name])
        if name == 'tree':
            self.b_tree.set_active(on)
        elif name in ('menus', 'toolbar'):
            w.set_visible(on)
            self.menuband.set_visible(self.menubar.get_visible())
            self.rebar.set_visible(self.menubar.get_visible() or self.toolbar.get_visible())
        elif w is not None:
            w.set_visible(on)
        elif name == 'snaptools':
            self.snap_tools = on
            self._rebuild_snap_toolbar()
            self.update_ui()
        elif name == 'snapmenus':
            self.snap_menus = on
            self.update_ui()
        else:
            self.show_tabs = on
            self.tabs_changed()

    def tabs_changed(self):
        """The taskpad tabs below the result pane (mmcauthor.py has them)"""

    def customize(self):
        """Customize View (mmcndmgr.dll, dialog 1086): every box works at once"""
        import tpl
        d = tpl.dlg(self.top, 'mmcndmgr', 1086)
        for cid, name in self.PARTS:
            d.page.check(cid, self.part(name))
            d.page.w[cid].connect('toggled', lambda c, n=name: self.part(n, c.get_active()))
        d.show_all()
        d.run()
        d.destroy()

    # ---- UI state ---------------------------------------------------------------------
    def _rebuild_snap_toolbar(self):
        for it in self.snap_items:
            self.snapbar.remove(it)
        self.snap_items = []
        tb = self.view.toolbar() if self.view and self.snap_tools else []
        if tb:
            for icon, tip, cb, sens in tb:
                b = ToolBtn(icon, tip, cb)
                b.sens_fn = sens
                self.snapbar.insert(b, -1)
                self.snap_items.append(b)
            for w in self.snapband.get_children():
                w.show_all()
        self.snapband.set_visible(bool(tb))
        self.toolbar.show_all()

    def node_tools(self):
        """The Tools menu of the snap-in the selected item belongs to"""
        n = self.node
        while n is not None:
            if getattr(n, 'tools', None):
                return n.tools()
            n = n.parent
        return None

    def update_ui(self):
        v = self.view
        self.mi_tools.set_visible(self.snap_menus and self.node_tools() is not None)
        self.b_back.set_sensitive(self.hpos > 0)
        self.b_fwd.set_sensitive(self.hpos < len(self.history) - 1)
        self.b_up.set_sensitive(bool(self.node and self.node.parent and self.node not in self.roots))
        self.b_props.set_visible(bool(v and v.has_properties()))
        self.b_props.set_sensitive(bool(v and v.can_properties()))
        self.b_refresh.set_visible(bool(v and v.can_refresh))
        self.b_print.set_visible(bool(v and v.can_print))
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
        word = {Gdk.KEY_Delete: 'Delete', Gdk.KEY_F2: 'Rename'}.get(ev.keyval)
        if word and not isinstance(self.top.get_focus(), Gtk.Entry) and self.view:
            for a in self.view.actions() or []:  # the entry of the Action menu, if there is one
                if a is not SEP and len(a) > 2 and a[0].replace('_', '').startswith(word) and a[2] and callable(a[1]):
                    a[1]()
                    return True
        if (ev.keyval == Gdk.KEY_Menu or ev.keyval == Gdk.KEY_F10 and ev.state & Gdk.ModifierType.SHIFT_MASK) and not isinstance(self.top.get_focus(), Gtk.Entry):
            w = self.top.get_focus() or self.tree      # the menu of what is selected, by the keyboard
            m = build_menu(self.action_items(w is self.tree))
            m.attach_to_widget(self.top, None)
            popup_at(m, w, Gdk.Gravity.CENTER, Gdk.Gravity.NORTH_WEST, ev)
            m.select_first(True)
            return True
        if ev.keyval == Gdk.KEY_F1:
            self.do_help()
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


class MMCWindow(Gtk.Window, Console):
    def __init__(self, title, icon, roots, show_tree=True, size=(640, 480), select=None,
                 help_text='', show_desc=False):
        super().__init__(title=title)
        self.icon_name = icon
        self.set_icon_list(w2kicons.window_icons(icon))
        self.set_default_size(*size)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(vb)
        self.build(vb, self, title, roots, show_tree, size, select, help_text, show_desc)
        self.connect('key-press-event', self._key)
        self.show()


def run_console(win):
    win.connect('destroy', Gtk.main_quit)
    Gtk.main()
