# Windows 2000 "Open" / "Save As" common dialog (comdlg32 5.0 Explorer-style with the Places bar).
# Geometry measured on refs/gbg-openfile-win2000pro.png (client 555x321 at 96 dpi).
import os
import re
import json
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Gio, GObject
from paneless_menu import popup_at

from . import w2k
from .request import Filter, Result
from .files import FileCommands
import shellns as ns            # explorer workstream: Win2K namespace + display names
import model as emodel
import views as eviews
try:
    import paneless_helpbtn       # Win2K "?" caption button + What's This? (helpbtn/)
except ImportError:
    paneless_helpbtn = None

HISTORY = 'shell:history'
W0, H0 = 555, 320
BRANCH_H = 97                   # regedit.exe 100: what stands below the common dialog
MRU_FILE = os.path.join(GLib.get_user_config_dir(), 'paneless', 'filedlg-mru.json')


def _load_mru():
    try:
        with open(MRU_FILE) as f:
            return json.load(f)
    except Exception:
        return []


def _save_mru(paths):
    try:
        mru = [p for p in _load_mru() if p not in paths]
        mru = (list(paths) + mru)[:25]
        os.makedirs(os.path.dirname(MRU_FILE), exist_ok=True)
        with open(MRU_FILE, 'w') as f:
            json.dump(mru, f)
    except Exception:
        pass


def history_items():
    """'History' place: the recently used documents (GtkRecentManager), newest first."""
    out = []
    try:
        infos = Gtk.RecentManager.get_default().get_items()
    except Exception:
        infos = []
    infos.sort(key=lambda i: i.get_modified(), reverse=True)
    seen = set()
    for inf in infos[:60]:
        uri = inf.get_uri()
        if not uri.startswith('file://') or uri in seen:
            continue
        gf = Gio.File.new_for_uri(uri)
        p = gf.get_path()
        if not p or not os.path.exists(p):
            continue
        seen.add(uri)
        try:
            info = gf.query_info(emodel.ATTRS, 0, None)
            it = emodel.item_from_info(gf.get_parent(), info)
            out.append(it)
        except GLib.Error:
            pass
    return out


class ComdlgView(eviews.ShellView):
    """Explorer's list view with comdlg32's List/Small Icons origin: the first icon sits on the
    client edge (x=0) and the label starts 18 px later (refs/gbg-openfile-win2000pro.png)."""

    def _relayout(self):
        super()._relayout()
        if self.mode in (eviews.LIST, eviews.SMALL):
            self.rects = [(x - 4, y - 1, w, h) for x, y, w, h in self.rects]

    def _label_rect(self, i, lo=None):
        r = super()._label_rect(i, lo)
        if self.mode in (eviews.LIST, eviews.SMALL):
            return (r[0] - 1,) + tuple(r[1:])
        return r


class FileDialog(FileCommands, Gtk.Window):
    def __init__(self, req):
        super().__init__(title=req.window_title())
        w2k.install_css()
        self.req = req
        self.save = req.mode == 'save'
        self.result = Result(False)
        self.loop = None
        self.uri = None
        self.back = []
        self.filters = list(req.filters) or [Filter('All Files (*.*)', [(0, '*')])]
        self.fidx = req.current_filter if 0 <= req.current_filter < len(self.filters) else 0
        self.temp_filter = None
        self.choice_widgets = []
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_skip_taskbar_hint(False)
        self.set_modal(req.modal)
        self.set_icon_name('document-open')
        # Win2K: "? X" (sizable, but no Minimize/Maximize, with or without an owner window);
        # helpbtn's marco shows "?" only on windows without Minimize and Maximize
        self.connect('realize', lambda w: w.get_window().set_functions(
            Gdk.WMFunction.MOVE | Gdk.WMFunction.RESIZE | Gdk.WMFunction.CLOSE))
        if paneless_helpbtn:
            paneless_helpbtn.enable(self)
        nchoice = len(req.choices)
        self.H0 = H0 + 26 * nchoice + (BRANCH_H if req.branch is not None else 0)
        self.set_default_size(W0, self.H0)
        self.set_size_request(W0, self.H0)
        w2k.set_transient_for_xid(self, req.parent)
        if not req.parent:
            self.set_position(Gtk.WindowPosition.CENTER)

        fx = self.fx = Gtk.Fixed()
        fx.get_style_context().add_class('paneless-filedlg-face')
        self.add(fx)
        self.look_lbl = w2k.plain_label('Save _in:' if self.save else 'Look _in:', 1.0)
        self.look = w2k.DropCombo(22, w2k.ROW_ICON_H, icons=True)
        self.look.popup_w = 260
        self.look_lbl.set_mnemonic_widget(self.look)
        self.look.connect('changed', self._look_changed)
        self.b_back = w2k.TbBtn('back', 'Back', disabled_icon='back-disabled')
        self.b_up = w2k.TbBtn('up', 'Up One Level')
        self.b_new = w2k.TbBtn('newfolder', 'Create New Folder')
        self.b_view = w2k.TbBtn('viewmenu', 'View Menu', arrow=True)
        self.b_back.connect('clicked', lambda b: self.go_back())
        self.b_up.connect('clicked', lambda b: self.go_up())
        self.b_new.connect('clicked', lambda b: self.new_folder())
        self.b_view.connect('clicked', self._view_menu)
        docs = Gio.File.new_for_path(ns.DOCS).get_uri()
        self.places = w2k.PlacesBar([(HISTORY, 'History', 'res:history32'), (ns.DESKTOP, 'Desktop', 'user-desktop'),
                                     (docs, 'My Documents', 'folder-documents'),
                                     (ns.MYCOMPUTER, 'My Computer', 'computer'),
                                     (ns.NETWORK, 'My Network Places', 'network-workgroup')])
        self.places.connect('place', lambda p, u: self.navigate(u))
        # the list view (explorer's comctl32-exact view) in a sunken client edge
        self.view = ComdlgView()
        self.view.mode = eviews.LIST
        self.header = eviews.DetailsHeader(self.view)
        self.view_sw = Gtk.ScrolledWindow()
        self.view_sw.add(self.view)
        lb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        lb.pack_start(self.header, False, False, 0)
        lb.pack_start(self.view_sw, True, True, 0)
        lb.set_margin_start(2)
        lb.set_margin_end(2)
        lb.set_margin_top(2)
        lb.set_margin_bottom(2)
        self.listframe = Gtk.Box()
        self.listframe.pack_start(lb, True, True, 0)
        self.listframe.connect('draw', self._draw_listframe)
        self.view.connect('item-activated', lambda v, its: self._activate(its))
        self.view.connect('selection-changed', lambda v: self._sel_changed())
        self.files_init()
        self.view.connect('key-press-event', self._view_key)
        self.view.connect('back-forward', lambda v, d: self.go_back() if d < 0 else None)

        self.name_lbl = w2k.plain_label('File _name:')
        self.name = w2k.EntryCombo(22)
        self.name_lbl.set_mnemonic_widget(self.name.entry)
        self.name.entry.connect('activate', lambda e: self.on_ok())
        self.name.entry.connect('changed', lambda e: self._update_ok())
        self.type_lbl = w2k.plain_label('Save as _type:' if self.save else 'Files of _type:')
        self.types = w2k.DropCombo(21, w2k.ROW_TEXT_H)
        self.type_lbl.set_mnemonic_widget(self.types)
        self.types.set_items([(f.label(), None, 0) for f in self.filters], self.fidx)
        self.types.connect('changed', self._type_changed)
        acc = req.accept_label or ('_Save' if self.save else '_Open')
        self.ok = w2k.push_button(acc)
        self.cancel = w2k.push_button('Cancel')
        self.ok.connect('clicked', lambda b: self.on_ok())
        self.cancel.connect('clicked', lambda b: self.finish(False))
        self.grip = w2k.SizeGrip()
        for wdg in (self.look_lbl, self.look, self.b_back, self.b_up, self.b_new, self.b_view, self.places,
                    self.listframe, self.name_lbl, self.name, self.type_lbl, self.types, self.ok, self.cancel,
                    self.grip):
            fx.put(wdg, 0, 0)
        if hasattr(paneless_helpbtn, 'set_topics'):
            paneless_helpbtn.set_topics(self, {
                'IDH_OPEN_LOCATION': [self.look_lbl, self.look], 'IDH_OPEN_BACK_BUTTON': self.b_back,
                'IDH_OPEN_SHORTCUT_BAR': self.places, 'IDH_OPEN_FILES32': self.listframe,
                'IDH_OPEN_FILENAME': [self.name_lbl, self.name],
                'IDH_SAVE_FILETYPE' if self.save else 'IDH_OPEN_FILETYPE': [self.type_lbl, self.types],
                'IDH_SAVE_BUTTON' if self.save else 'IDH_OPEN_BUTTON': self.ok, 'IDH_CANCEL': self.cancel})
        for cid, label, options, default in req.choices:
            if options:
                lbl = w2k.plain_label(label + ':' if not label.endswith(':') else label)
                cb = w2k.DropCombo(21, w2k.ROW_TEXT_H)
                keys = [k for k, v in options]
                cb.set_items([(v, None, 0) for k, v in options], keys.index(default) if default in keys else 0)
                cb._keys = keys
                fx.put(lbl, 0, 0)
                fx.put(cb, 0, 0)
                self.choice_widgets.append((cid, lbl, cb))
            else:
                ck = Gtk.CheckButton(label=label)
                ck.set_active(default == 'true')
                fx.put(ck, 0, 0)
                self.choice_widgets.append((cid, None, ck))
        self.range = None
        if req.branch is not None:
            from .printdlg import GroupBox
            every = Gtk.RadioButton.new_with_mnemonic(None, '_All')
            one = Gtk.RadioButton.new_with_mnemonic_from_widget(every, 'S_elected branch')
            key = Gtk.Entry()
            key.set_text(req.branch)
            key.set_activates_default(True)
            key.get_accessible().set_name('Selected branch')
            (one if req.branch else every).set_active(True)
            key.connect('changed', lambda *_: one.set_active(True))
            self.range = (GroupBox('Export range'), every, one, key)
            for wdg in self.range:
                fx.put(wdg, 0, 0)
        for wdg in (self.view, self.header):
            wdg.get_style_context().add_class('paneless-filedlg-icontitle')
        self._laid = None
        fx.connect('size-allocate', self._on_alloc)
        self.connect('key-press-event', self._key)
        self.connect('delete-event', lambda *a: self.finish(False) or True)
        self.ok.grab_default()

        self.model = emodel.FolderModel()
        self.model.connect('items-added', self._on_items)
        self.model.connect('loading', self._on_loading)
        self.model.connect('changed', lambda m: self.refresh())
        self.model.connect('error', lambda m, msg: None)
        self.mru_all = _load_mru()

        start = None
        if req.current_file:
            start = os.path.dirname(req.current_file)
            if not req.current_name:
                req.current_name = os.path.basename(req.current_file)
        if not start and req.current_folder and os.path.isdir(req.current_folder):
            start = req.current_folder
        if not start:
            # Win2K: the folder last used by this application, else My Documents
            start = ns.DOCS if os.path.isdir(ns.DOCS) else ns.HOME
        if req.current_name:
            self.name.entry.set_text(req.current_name)
        self.navigate(Gio.File.new_for_path(start).get_uri() if start.startswith('/') else start)
        self._update_mru()
        self.show_all()
        self.header.set_visible(False)
        self.set_default(self.ok)
        self.name.entry.grab_focus()
        if req.current_name:
            self.name.entry.select_region(0, -1)            # the whole name, with its extension

    # ------------------------------------------------------------------ layout
    def _on_alloc(self, fx, alloc):
        W, H = alloc.width, alloc.height
        if self._laid == (W, H):
            return
        self._laid = (W, H)
        GLib.idle_add(self._layout, W, H)

    def _place(self, w, x, y, ww, hh):
        self.fx.move(w, x, y - 1 if w is not self.grip else y)       # the numbers count from the line above the client area
        w.set_size_request(ww, hh)

    def _layout(self, W, H):
        ex = H - self.H0             # extra height from resizing goes to the list
        dx = W - W0
        nch = len(self.choice_widgets)
        c = 26 * nch
        low = BRANCH_H if self.range else 0
        lh = self.look_lbl.get_preferred_height()[1]
        self._place(self.look_lbl, 6, 8 + (22 - lh) // 2, 86, lh)
        self._place(self.look, 99, 8, 261, 22)
        self._place(self.b_back, 372, 7, 23, 22)
        self._place(self.b_up, 394, 7, 23, 22)
        self._place(self.b_new, 417, 7, 23, 22)
        self._place(self.b_view, 440, 7, 30, 22)
        self._place(self.places, 6, 37, 87, 273 + c + ex)
        self._place(self.listframe, 99, 37, 450 + dx, 218 + ex)
        y1, y2 = 264 + ex, 292 + ex
        for lbl, y, off in ((self.name_lbl, y1, 5), (self.type_lbl, y2, 3)):
            h = lbl.get_preferred_height()[1]
            self._place(lbl, 101, y + off - (h - 13) // 2, 90, h)
        self._place(self.name, 195, y1, 246 + dx, 22)
        self._place(self.types, 195, y2, 246 + dx, 21)
        self._place(self.ok, 474 + dx, y1, 75, 23)
        self._place(self.cancel, 474 + dx, 290 + ex, 75, 23)
        for k, (cid, lbl, wdg) in enumerate(self.choice_widgets):
            y = 318 + ex + 26 * k
            if lbl is not None:
                h = lbl.get_preferred_height()[1]
                self._place(lbl, 102, y + (21 - h) // 2, 90, h)
                self._place(wdg, 195, y, 246 + dx, 21)
            else:
                self._place(wdg, 195, y, 246 + dx, 21)
        if self.range:
            y = H - low + 2
            for wdg, box in zip(self.range, ((6, 0, 294, 88), (18, 19, 114, 20), (18, 41, 114, 20), (45, 62, 243, 20))):
                self._place(wdg, box[0], y + box[1], *box[2:])
        self._place(self.grip, W - 13, H - 13, 13, 13)
        return False

    def _draw_listframe(self, w, cr):
        a = w.get_allocation()
        w2k.D.fill(cr, 0, 0, a.width, a.height, w2k.D.WINDOW)
        w2k.D.sunken_field(cr, 0, 0, a.width, a.height)
        return False

    # ------------------------------------------------------------------ navigation
    def navigate(self, uri, record=True):
        uri = ns.norm_uri(uri) if uri != HISTORY else uri
        if uri == ns.TRASH or uri == ns.CONTROLPANEL:
            return
        if record and self.uri and uri != self.uri:
            self.back.append(self.uri)
        self.uri = uri
        self.view.folder_uri = uri
        self.view.set_items([])
        self.view.set_columns(eviews.default_columns(uri if uri == ns.MYCOMPUTER else None))
        self.places.set_current(uri)
        self._fill_look()
        self.b_back.set_sens(bool(self.back))
        self.b_up.set_sens(uri not in (ns.DESKTOP, HISTORY))
        p = ns.path_of(uri) if uri != HISTORY else None
        self.b_new.set_sens(bool(p) and os.access(p, os.W_OK))
        if uri == HISTORY:
            self.model.cancel()
            self.model.uri = HISTORY
            self.view.set_items(self._filtered(history_items()))
        else:
            self.model.load(uri)

    def refresh(self, keep=True):
        if self.uri == HISTORY:
            self.view.set_items(self._filtered(history_items()), keep=True)
            return
        self._refresh_keep = [it.uri for it in self.view.selected()]
        self.view.set_items([], keep=False)
        self.model.load(self.uri)

    def go_back(self):
        if self.back:
            self.navigate(self.back.pop(), record=False)

    def go_up(self):
        if self.uri == HISTORY:
            return
        par = ns.parent_of(self.uri)
        if par:
            old = self.uri
            self.navigate(par)
            self._pending_select = old

    def _on_loading(self, m, busy):
        w = self.get_window()
        if w:
            w.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'progress') if busy else None)
        if not busy:
            ps = getattr(self, '_pending_select', None)
            if ps:
                self._pending_select = None
                self.view.select_uri(ns.norm_uri(ps))
            pe = getattr(self, '_pending_edit', None)
            if pe:
                self._pending_edit = None
                for it in self.view.items:
                    if it.uri == pe:
                        self.view.select_uri(pe)
                        self.view.begin_edit(it)
                        break

    def _filtered(self, items):
        f = self.temp_filter or self.filters[self.fidx]
        out = []
        for it in items:
            if it.uri in (ns.TRASH, ns.CONTROLPANEL) or it.kind == 'trashitem':
                continue       # comdlg only shows file-system folders
            if it.hidden:
                continue
            if it.is_dir or it.kind in ('special', 'drive'):
                out.append(it)
                continue
            if self.req.mode == 'folder':
                continue
            ct = ''
            if it.info is not None:
                ct = it.info.get_content_type() or it.info.get_attribute_string('standard::fast-content-type') or ''
            fname = it.gfile.get_basename() if it.gfile else it.name
            if f.match(fname, ct):
                out.append(it)
        return out

    def _on_items(self, m, batch):
        batch = self._filtered(batch)
        keep = getattr(self, '_refresh_keep', None)
        if not self.view.items:
            self.view.set_items(batch)
            if keep:
                self.view.sel = {i for i, it in enumerate(self.view.items) if it.uri in keep}
                self.view.queue_draw()
        else:
            self.view.add_items(batch)
        self._refresh_keep = None

    def _fill_look(self):
        """Look in: Desktop / My Documents / My Computer / drives (+ the path) / My Network Places."""
        if self.uri == HISTORY:
            entries = [(HISTORY, 0)]
        else:
            entries = []
        entries += [(ns.DESKTOP, 0)]
        docs = Gio.File.new_for_path(ns.DOCS).get_uri()
        chain = []
        u = self.uri if self.uri != HISTORY else None
        while u and u not in (ns.DESKTOP, ns.MYCOMPUTER):
            chain.append(u)
            u = ns.parent_of(u)
        chain.reverse()
        in_docs = chain and ns.norm_uri(chain[0]) == ns.norm_uri(docs)
        entries.append((docs, 1))
        if in_docs:
            for d, cu in enumerate(chain[1:]):
                entries.append((cu, 2 + d))
        entries.append((ns.MYCOMPUTER, 1))
        for letter, name, root, icon, kind, obj in ns.DRIVES.shown():
            if root is None:
                continue
            ru = root.get_uri()
            entries.append((ru, 2))
            if chain and not in_docs and ns.norm_uri(chain[0]) == ns.norm_uri(ru):
                for d, cu in enumerate(chain[1:]):
                    entries.append((cu, 3 + d))
        if chain and not in_docs and not any(ns.norm_uri(chain[0]) == ns.norm_uri(e[0]) for e in entries):
            # a Desktop sub-folder or a location outside the drives (sftp://, ...)
            for d, cu in enumerate(chain):
                entries.insert(1 + d, (cu, 1 + d))
        entries.append((ns.NETWORK, 1))
        self.look_uris = [u for u, d in entries]
        items = []
        for u, d in entries:
            if u == HISTORY:
                items.append(('History', 'document-open-recent', d))
            else:
                items.append((ns.display_name(u), ns.location_icon(u), d))
        cur = next((i for i, u in enumerate(self.look_uris) if ns.norm_uri(u) == self.uri or u == self.uri), 0)
        self.look.set_items(items, cur)

    def _look_changed(self, combo, i):
        u = self.look_uris[i]
        if u != self.uri:
            self.navigate(u)

    # ------------------------------------------------------------------ view
    def _view_menu(self, b):
        menu = Gtk.Menu()
        group = None
        for mode, label in ((eviews.LARGE, 'Large Icons'), (eviews.SMALL, 'Small Icons'), (eviews.LIST, 'List'),
                            (eviews.DETAILS, 'Details'), (eviews.THUMBS, 'Thumbnails')):
            mi = Gtk.RadioMenuItem.new_with_label_from_widget(group, label)
            group = mi
            mi.set_active(self.view.mode == mode)
            mi.connect('toggled', lambda w, md=mode: w.get_active() and self.set_mode(md))
            menu.append(mi)
        menu.show_all()
        menu.connect('deactivate', lambda m: GLib.idle_add(self._unpress_view))
        popup_at(menu, b, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        self._menu = menu

    def _unpress_view(self):
        self.b_view.down = False
        self.b_view.queue_draw()
        return False

    def set_mode(self, mode):
        self.view.set_mode(mode)
        self.header.set_visible(mode == eviews.DETAILS)

    def _view_key(self, w, ev):
        if ev.keyval == Gdk.KEY_BackSpace and not self.view._editing:
            self.go_up()
            return True
        if ev.keyval == Gdk.KEY_F5:
            self.refresh()
            return True
        return False

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_F4 and not ev.state & Gtk.accelerator_get_default_mod_mask():     # the Look in list
            self.look.open_list()
            return True
        if ev.keyval == Gdk.KEY_Escape:
            if getattr(self.view, '_editing', None):
                return False
            self.finish(False)
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self.get_focus() in (self.look, self.types):
            self.on_ok()
            return True
        return False

    def _sel_changed(self):
        sel = self.view.selected()
        files = [it for it in sel if not it.is_dir and it.kind not in ('special', 'drive')]
        if not files:
            return
        names = [it.gfile.get_basename() if it.gfile and self.uri != HISTORY else
                 (it.path if it.path else it.name) for it in files]
        if self.req.multiple and len(names) > 1:
            self.name.entry.set_text(' '.join('"%s"' % n for n in names))
        else:
            self.name.entry.set_text(names[-1] if self.view.focus < 0 else
                                     (names[0] if len(names) == 1 else names[-1]))

    def _activate(self, items):
        if not items:
            return
        it = items[0]
        if it.is_dir or it.kind in ('special', 'drive'):
            loc = it.location
            if loc:
                self.navigate(loc)
            return
        self.on_ok()

    def _type_changed(self, combo, i):
        self.fidx = i
        self.temp_filter = None
        self._update_mru()
        if self.save or '*' in self.name.entry.get_text():
            self._fix_extension()
        self.refresh()

    def _fix_extension(self):
        """Save as type changed: swap the extension of the typed name (comdlg does this)."""
        f = self.filters[self.fidx]
        globs = [v for k, v in f.rules if k == 0]
        if '*' in self.name.entry.get_text() and globs:                 # a pattern in the field follows the type
            self.name.entry.set_text(';'.join('*.*' if g == '*' else g for g in globs))
            return
        if len(globs) != 1 or not re.match(r'^\*\.[^*?.]+$', globs[0]):
            return
        t = self.name.entry.get_text()
        if not t or t.startswith('"') or '*' in t:
            return
        stem, ext = os.path.splitext(t)
        if ext:
            self.name.entry.set_text(stem + globs[0][1:])

    def _update_mru(self):
        f = self.filters[self.fidx]
        out = []
        for p in self.mru_all:
            if f.match(os.path.basename(p), '') and p not in out:
                out.append(p)
        # Win2K's File name history holds full Windows paths (C:\home\...)
        self.name.mru = [ns.win_path(Gio.File.new_for_path(p).get_uri(), full=True) for p in out[:10]]

    def _update_ok(self):
        pass

    # ------------------------------------------------------------------ accept
    def _resolve(self, name):
        """typed name -> (uri, path or None)"""
        t = name.strip()
        if re.match(r'^[A-Za-z]:(\\|$)', t) or t.startswith('/') or t.startswith('~') or t.startswith('\\\\') or \
                '%' in t or re.match(r'^[a-z][a-z0-9+.-]*://', t) or \
                ('\\' in t and t.split('\\', 1)[0].lower() in ('my documents', 'desktop', 'my pictures')):
            u = ns.parse_address(t)
            if u:
                return u, ns.path_of(u) if u.startswith('file:') else None
        for it in self.view.items:
            if it.name.lower() == t.lower() or (it.gfile and (it.gfile.get_basename() or '').lower() == t.lower()):
                if it.is_dir or it.kind in ('special', 'drive'):
                    return it.location, ns.path_of(it.location) if it.location else None
                return it.uri, it.path
        base = ns.path_of(self.uri) if self.uri not in (HISTORY, ns.MYCOMPUTER, ns.NETWORK) else None
        if self.uri == ns.DESKTOP:
            base = ns.DESKDIR
        if base is None:
            return None, None
        p = os.path.normpath(os.path.join(base, t.replace('\\', '/')))   # "sub\file.txt": \ is a separator
        return Gio.File.new_for_path(p).get_uri(), p

    def on_ok(self):
        text = self.name.entry.get_text().strip()
        if not text:
            sel = self.view.selected()
            if sel and (sel[0].is_dir or sel[0].kind in ('special', 'drive')):
                self._activate(sel[:1])
            return
        if text.startswith('"') and '"' in text[1:]:
            names = re.findall(r'"([^"]+)"', text)
        else:
            names = [text]
        if len(names) == 1 and ('*' in names[0] or '?' in names[0]):
            pats = [p.strip() for p in names[0].split(';') if p.strip()]
            self.temp_filter = Filter(names[0], [(0, p) for p in pats])
            self.refresh()
            return
        if len(names) > 1 and not self.req.multiple:
            names = names[:1]
        resolved = []
        for n in names:
            uri, path = self._resolve(n)
            if uri is None:
                w2k.message_box(self, self.get_title(), '%s\nPath does not exist.\nPlease verify the correct path '
                                'was given.' % n, 'warning')
                return
            resolved.append((n, uri, path))
        if len(resolved) == 1:
            n, uri, path = resolved[0]
            isdir = path and os.path.isdir(path)
            if not path and uri in (ns.DESKTOP, ns.MYCOMPUTER, ns.NETWORK):
                isdir = True
            if isdir:
                self.name.entry.set_text('')
                self.navigate(uri)
                return
        if not self.save:
            for n, uri, path in resolved:
                if path is not None and not os.path.exists(path):
                    w2k.message_box(self, self.get_title(), '%s\nFile not found.\nPlease verify the correct file '
                                    'name was given.' % n, 'warning')
                    self.name.entry.grab_focus()
                    return
        else:
            n, uri, path = resolved[0]
            # names that Windows (and a FAT stick) cannot hold; an existing file of that name can still be saved
            if path is not None and re.search(r'[:*?"<>|]', os.path.basename(path)) and not os.path.exists(path):
                w2k.message_box(self, self.get_title(), '%s\nThe above file name is invalid.' % n, 'warning')
                self.name.entry.grab_focus()
                return
            if path is not None:
                d = os.path.dirname(path)
                if not os.path.isdir(d):
                    w2k.message_box(self, self.get_title(), '%s\nPath does not exist.\nPlease verify the correct '
                                    'path was given.' % n, 'warning')
                    return
                if os.path.exists(path) and self.req.overwrite_confirm:
                    r = w2k.message_box(self, self.get_title(), '%s already exists.\nDo you want to replace it?'
                                        % ns.win_path(uri, full=True), 'warning', ('_Yes', '_No'), 1)   # No: Enter twice must not replace a file
                    if r != 0:
                        return
        res = Result(True)
        res.set_paths([p if p else u for n, u, p in resolved])
        res.uris = [u for n, u, p in resolved]
        res.filter_index = self.fidx
        res.choices = self.choice_values()
        _save_mru([p for n, u, p in resolved if p])
        self.result = res
        self.finish(True)

    def choice_values(self):
        out = [('branch', self.range[3].get_text().strip() if self.range[2].get_active() else '')] if self.range else []
        for cid, lbl, wdg in self.choice_widgets:
            if lbl is None:
                out.append((cid, 'true' if wdg.get_active() else 'false'))
            else:
                out.append((cid, wdg._keys[wdg.active] if wdg.active >= 0 else ''))
        return out

    def finish(self, ok):
        if not ok:
            self.result = Result(False)
        self.model.cancel()
        self.hide()
        self.files_leave()
        if self.loop:
            self.loop.quit()
        if getattr(self, 'on_done', None):
            cb, self.on_done = self.on_done, None
            cb(self.result)

    def run(self):
        self.loop = GLib.MainLoop()
        self.loop.run()
        self.destroy()
        return self.result
