# PANELESS Explorer - the columns of the Details view: which there are, which are shown, how wide and in which order
import os, pwd, sys
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib
import docprops
import shellns as ns
sys.path.append('/usr/lib/paneless')
import efs

# shell32 8978-8999; the first four are shown in a new folder
MORE = [('attr', 'Attributes', 60, 0), ('doc:comment', 'Comment', 120, 0), ('created', 'Created', 108, 0),
        ('accessed', 'Accessed', 108, 0), ('owner', 'Owner', 120, 0), ('doc:author', 'Author', 120, 0), ('doc:title', 'Title', 120, 0),
        ('doc:subject', 'Subject', 120, 0), ('doc:pages', 'Pages', 60, 1)]


def spare(cols):
    """columns that can be added to these"""
    return list(MORE) if [c[0] for c in cols] in (['name', 'size', 'type', 'mtime'], ['name', 'x:bstatus', 'x:bwhere', 'size', 'type', 'mtime']) else []


def attributes(it):
    p = it.path
    out = ''
    try:
        if p and ns.read_only(p):
            out += 'R'
    except OSError:
        pass
    if it.hidden:
        out += 'H'
    if p and not it.link and efs.encrypted(p):
        out += 'E'
    return out


def _stat(it):
    try:
        return os.stat(it.path) if it.path else None
    except OSError:
        return None


def _born(it):
    if 'born' not in it.extra:
        t = 0
        try:
            t = it.gfile.query_info('time::created', 0, None).get_attribute_uint64('time::created')
        except (GLib.Error, AttributeError):
            pass
        it.extra['born'] = t
    return it.extra['born']


def _owner(it):
    st = _stat(it)
    if st is None:
        return ''
    try:
        name = pwd.getpwuid(st.st_uid).pw_name
    except KeyError:
        return ''
    return 'BUILTIN\\Administrators' if name == 'root' else name if '\\' in name else '%s\\%s' % (ns._hostname(), name)


def raw(it, key):
    """the value to sort by"""
    if key == 'attr':
        return attributes(it)
    if key == 'created':
        return _born(it)
    if key == 'accessed':
        st = _stat(it)
        return int(st.st_atime) if st else 0
    if key == 'owner':
        return _owner(it)
    v = docprops.get(it.path).get(key[4:], '')
    return int(v) if key == 'doc:pages' and v.isdigit() else 0 if key == 'doc:pages' else v.casefold()


def text(it, key):
    if key in ('created', 'accessed'):
        t = raw(it, key)
        return ns.fmt_date(t) if t else ''
    if key.startswith('doc:'):
        return it.extra.get('comment', '') if key == 'doc:comment' and it.kind == 'launcher' else docprops.get(it.path).get(key[4:], '')
    return raw(it, key)


def knows(key):
    return key in ('attr', 'created', 'accessed', 'owner') or key.startswith('doc:')


# ---- what a view shows, as it is kept for the folder: [[key, width], ...]
def state(view):
    return [[c[0], c[2]] for c in view.columns]


def restore(view, kept):
    have = {c[0]: c for c in view.columns + view.spare}
    if not isinstance(kept, list) or not all(isinstance(k, list) and len(k) == 2 for k in kept) or 'name' not in [k[0] for k in kept]:
        return
    cols = [(k, have[k][1], max(8, int(w)), have[k][3]) for k, w in kept if k in have]
    shown = {c[0] for c in cols}
    view.columns, view.spare = cols, [c for c in view.columns + view.spare if c[0] not in shown]


def show(view, key, on):
    if on:
        c = next((c for c in view.spare if c[0] == key), None)
        if c:
            order = view.column_order
            view.spare.remove(c)
            at = [i for i, o in enumerate(view.columns) if order.index(o[0]) < order.index(key)]
            view.columns.insert(at[-1] + 1 if at else len(view.columns), c)          # after its neighbour of the full list
    elif key != 'name':
        c = next((c for c in view.columns if c[0] == key), None)
        if c:
            view.columns.remove(c)
            view.spare.insert(0, c)
    view._relayout()
    view.emit('columns-changed')


def menu(view, ev):
    """right click on the headings"""
    m = Gtk.Menu()
    order = {k: i for i, k in enumerate(view.column_order)}
    for key, title, w, right in sorted(view.columns + view.spare, key=lambda c: order.get(c[0], 99)):
        on = any(c[0] == key for c in view.columns)
        mi = Gtk.CheckMenuItem(label=title)
        mi.set_active(on)
        mi.set_sensitive(key != 'name')
        mi.connect('toggled', lambda _m, k=key, o=on: show(view, k, not o))
        m.append(mi)
    m.append(Gtk.SeparatorMenuItem())
    mi = Gtk.MenuItem(label='More...')
    mi.connect('activate', lambda *a: ColumnSettings(view))
    m.append(mi)
    m.show_all()
    m.attach_to_widget(view, None)
    m.popup_at_pointer(ev)


class ColumnSettings:
    """shell32 dialog 1096"""

    def __init__(self, view):
        import pages
        pages.load()
        import w2kdlg
        self.view = view
        self.store = Gtk.ListStore(bool, str, str, int, int)            # shown, key, title, width, right
        for c in view.columns:
            self.store.append([True, c[0], c[1], c[2], c[3]])
        for c in view.spare:
            self.store.append([False, c[0], c[1], c[2], c[3]])
        d = self.dlg = w2kdlg.dialog(view.get_toplevel(), 'shell32', '1096', custom={1001: self._list})
        p = d.page
        d.set_skip_taskbar_hint(True)
        self.b = {'Move _Up': p.w[1003], 'Move _Down': p.w[1004], '_Show': p.w[1006], '_Hide': p.w[1007]}
        p.click(1003, lambda: self._move(-1))
        p.click(1004, lambda: self._move(1))
        p.click(1006, lambda: self._show(None, True))
        p.click(1007, lambda: self._show(None, False))
        self.w = p.w[1005]
        self.w.set_alignment(1)
        self.w.set_max_length(4)
        self.w.set_activates_default(True)
        p.click(1, self._ok)
        p.click(2, d.destroy)
        d.connect('response', lambda _d, r: r == Gtk.ResponseType.DELETE_EVENT and _d.destroy())
        tv = self.tv
        tv.get_selection().connect('changed', lambda *a: self._sel())
        self.w.connect('changed', lambda *a: self._width())
        tv.connect('key-press-event', lambda _w, e: e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and (self._ok() or True))
        tv.connect('row-activated', lambda _t, path, _c: self._show(path, None))
        tv.get_selection().select_path(0)
        p.w[1].set_can_default(True)
        d.set_default(p.w[1])
        d.show_all()
        tv.grab_focus()

    def _list(self, _ctrl):
        self.tv = tv = Gtk.TreeView(model=self.store, headers_visible=False)
        tg = Gtk.CellRendererToggle(ypad=0)
        tg.connect('toggled', lambda _r, p: self._show(Gtk.TreePath.new_from_string(p), None))
        tv.append_column(Gtk.TreeViewColumn('', tg, active=0))
        tv.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(ypad=1), text=2))
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.add(tv)
        return sw

    def _row(self):
        m, it = self.tv.get_selection().get_selected()
        return self.store[it] if it else None

    def _sel(self):
        r = self._row()
        if r is None:
            return
        i, n = r.path.get_indices()[0], len(self.store)
        self.b['Move _Up'].set_sensitive(i > 0)
        self.b['Move _Down'].set_sensitive(i < n - 1)
        self.b['_Show'].set_sensitive(not r[0])
        self.b['_Hide'].set_sensitive(r[0] and r[1] != 'name')
        self.w.set_text(str(r[3]))

    def _width(self):
        r, t = self._row(), self.w.get_text()
        if r is not None and t.isdigit():
            r[3] = int(t)

    def _show(self, path, on):
        r = self.store[path] if path is not None else self._row()
        if r is not None and r[1] != 'name':
            r[0] = not r[0] if on is None else on
            self._sel()

    def _move(self, d):
        r = self._row()
        i = r.path.get_indices()[0]
        self.store.swap(r.iter, self.store[i + d].iter)
        self.tv.scroll_to_cell(Gtk.TreePath(i + d))
        self._sel()

    def _ok(self):
        rows = [(r[1], r[2], max(8, r[3]), r[4], r[0]) for r in self.store]
        self.view.columns = [r[:4] for r in rows if r[4]]
        self.view.spare = [r[:4] for r in rows if not r[4]]
        self.view._relayout()
        self.view.emit('columns-changed')
        self.dlg.destroy()
