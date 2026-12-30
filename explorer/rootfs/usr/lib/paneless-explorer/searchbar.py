# PANELESS Explorer - the Search bar (shell2's SearchPane) and "Search Results", the folder that shows what was found
import os, sys
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gio, GLib
import shellns as ns
from model import Item, ATTRS, item_from_info, gicon_named
from fileops import msgbox

COLUMNS = [('name', 'Name', 120, 0), ('x:infolder', 'In Folder', 120, 0), ('x:relevance', 'Relevance', 60, 0), ('size', 'Size', 60, 1),
           ('type', 'Type', 120, 0), ('mtime', 'Modified', 180, 0)]
COMPUTERS = [('name', 'Name', 200, 0), ('x:infolder', 'In Folder', 118, 0)]
FND = '.fnd'                                    # shell32 9245


def _shell2():
    if '/usr/lib/paneless-shell2' not in sys.path:
        sys.path.append('/usr/lib/paneless-shell2')
    import search
    return search


def file_item(path):
    f = Gio.File.new_for_path(path)
    par = f.get_parent()
    if par is None:
        return None
    try:
        it = item_from_info(par, f.query_info(ATTRS, Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS if os.path.islink(path) and
                                              not os.path.exists(path) else 0, None), ns.FOUND)
    except GLib.Error:
        return None                             # gone meanwhile
    it.extra['infolder'] = ns.win_path(par.get_uri(), full=True)
    return it


class Found:
    """What a window found. The model (model.py) asks for items() whenever the folder is shown or something in it changed."""
    def __init__(self, changed):
        self.changed, self.list, self.monitors = changed, [], {}

    def clear(self):
        for m in self.monitors.values():
            m.cancel()
        self.list, self.monitors = [], {}

    def add(self, some):
        out = []
        for a, b in some:
            if isinstance(b, str):              # a computer
                it = Item(b, a, Gio.File.new_for_uri(b), is_dir=True, tname='', gicon=gicon_named('network-server'),
                          extra={'infolder': 'Entire Network'})
            else:
                it = file_item(a)
            if it is None:
                continue
            out.append(it)
            self.list.append(it.uri)
            d = os.path.dirname(a) if not isinstance(b, str) else None
            if d and d not in self.monitors and len(self.monitors) < 200:
                try:
                    m = self.monitors[d] = Gio.File.new_for_path(d).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
                    m.connect('changed', self._event)
                except GLib.Error:
                    pass
        return out

    def _event(self, m, f, other, ev):
        u = f.get_uri()
        if u not in self.list:
            return
        if ev == Gio.FileMonitorEvent.RENAMED and other is not None:
            self.list[self.list.index(u)] = other.get_uri()
        if ev != Gio.FileMonitorEvent.CHANGED:
            self.changed()

    def items(self, old):
        """the list as it is now; computers stay as they are"""
        kept = {it.uri: it for it in old}
        out = []
        for u in self.list:
            p = Gio.File.new_for_uri(u).get_path() if u.startswith('file:') else None
            it = file_item(p) if p else kept.get(u)
            if it is not None:
                out.append(it)
        return out                              # what is gone keeps its place: Undo brings it back


class SearchSide:
    """the part of an Explorer window that searches"""
    find_on, find_bar, find, find_text, find_done = False, None, None, None, False

    def set_search(self, on, **how):
        if on and not self.find_on:
            try:
                S = _shell2()
            except Exception as e:  # noqa: BLE001 - Explorer must open without it
                print('paneless-explorer: search: %s: %s' % (type(e).__name__, e), file=sys.stderr, flush=True)
                return
            self.set_folders(False)
            self.set_history(False)
            self.set_favorites(False)
            if self.find is None:
                self.found = self.model.found = Found(lambda: self.uri == ns.FOUND and self.model._schedule_refresh())
                self.find = self.find_bar = S.SearchPane(lambda: self.set_search(False))
                self.find.connect('begin', self._find_begin)
                self.find.connect('found', self._find_more)
                self.find.connect('progress', self._find_says)
                self.find.connect('done', self._find_end)
                self.find.connect('mode', self._find_mode)
                self.connect('destroy', lambda *a: (self.find.stop(), self.found.clear()))
            self.find_on = True
            self._pack_bar(self.find_bar, 251)
            if 'folder' not in how and self.uri != ns.FOUND:
                how['folder'] = ns.path_of(self.uri) if self.uri else None
        elif not on and self.find_on:
            self.find.stop()
            self.find_on = False
            self.paned.remove(self.find_bar)
        if on:
            self.find.set_up(**how)
        self._update_tb()
        self._update_webview_visibility()
        self.menus_dirty()

    def _find_begin(self, _p):
        self.found.clear()
        self.find_text, self.find_done = 'Searching...', False
        if self.uri == ns.FOUND:
            self._replace, self._refresh_keep = False, None
            self.model.items = []
            self.view.set_items([])
            self._find_columns()
            self._update_status()
            self._update_pane()
        else:
            self.navigate(ns.FOUND)
        self.throbber.start()
        self._find_message()

    def _find_more(self, _p, some):
        out = self.found.add(some)
        if self.uri == ns.FOUND and out:
            self.model.items.extend(out)
            self._on_items(self.model, out)

    def _find_says(self, _p, text):
        self.find_text = text
        if self.uri == ns.FOUND:
            self._update_status()

    def _find_end(self, _p):
        self.find_text, self.find_done = None, True
        self.throbber.stop()
        if self.uri == ns.FOUND:
            self._update_status()
            self._update_pane()
        self._find_message()

    def _find_mode(self, _p):
        """New, or the other kind of search"""
        self.found.clear()
        self.find_done = False
        if self.uri == ns.FOUND:
            self.model.items = []
            self.view.set_items([])
            self._find_columns()
            self._update_status()
            self._update_pane()
        self._find_message()

    def _find_columns(self):
        want = COMPUTERS if self.find is not None and self.find.mode == 'computers' else COLUMNS
        if [c[0] for c in self.view.columns] != [c[0] for c in want]:
            self.view.set_columns(list(want))
            self.header.queue_draw()

    # ---- the right side: the picture on top, and what stands in the empty list
    def _find_banner(self):
        """made when Search Results is first shown"""
        if getattr(self, 'banner', None) is None:
            S = _shell2()
            self.banner = S.Banner()
            self.find_msg = Gtk.Label(xalign=0, yalign=0, halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=4, margin_top=4)
            self.lbox.pack_start(self.banner, False, False, 0)
            self.lbox.reorder_child(self.banner, 0)
            self.view_over.add_overlay(self.find_msg)
            self.view_over.set_overlay_pass_through(self.find_msg, True)
        return self.banner

    def _find_message(self):
        if getattr(self, 'banner', None) is None:
            return
        n = len(self.view.items)
        here = self.uri == ns.FOUND
        self.find_msg.set_text('' if n or self.find_text else 'Search is complete. There are no results to display.' if self.find_done else
                               'Enter your search criteria to begin.')
        self.find_msg.set_visible(here and bool(self.find_msg.get_text()))

    def _find_pane(self, sel):
        b = self._find_banner()
        if len(sel) == 1:
            it = sel[0]
            b.set_item(it.name, [('In Folder: ' + it.extra.get('infolder', '')) if it.extra.get('infolder') else '',
                                 '  '.join(x for x in (('Size: ' + ns.fmt_bytes(it.size)) if not it.is_dir and it.size >= 0 else '',
                                                       ('Type: ' + it.tname) if it.tname else '') if x),
                                 ('Modified: ' + ns.fmt_date(it.mtime)) if it.mtime else ''])
        else:
            b.set_item(None, ['Select an item to view its description.'] if self.view.items and not sel else
                       ['%d items selected.' % len(sel)] if sel else [])
        self._find_message()

    def _find_status(self):
        n = len(self.view.items)
        if self.find_text:
            return self.find_text
        if not self.find_done:
            return '%d object(s)' % n
        return '%d %s(s) found' % (n, 'computer' if self.find is not None and self.find.mode == 'computers' else 'file')

    # ---- File menu and item menu
    def _open_container(self, sel):
        par = sel[0].gfile.get_parent() if sel and sel[0].gfile is not None else None
        if par is not None:
            self.app.open_window(par.get_uri(), select=sel[0].uri)

    def _save_search(self):
        d = Gtk.FileChooserDialog(title='Save Search', transient_for=self, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('_Save', Gtk.ResponseType.ACCEPT, 'Cancel', Gtk.ResponseType.CANCEL)
        d.set_do_overwrite_confirmation(True)
        for name, pat in (('Saved search files', '*' + FND), ('All Files', '*')):        # shell32 9251
            f = Gtk.FileFilter()
            f.set_name(name)
            f.add_pattern(pat)
            d.add_filter(f)
        d.set_current_folder(ns.DOCS)
        d.set_current_name(self._find_name() + FND)
        p = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if not p:
            return
        if not p.lower().endswith(FND):
            p += FND
        try:
            self.find.save(p)
        except GLib.Error as e:
            msgbox(self, 'Save Search', e.message, 'dialog-error')

    def _find_name(self):
        """shell32 9236-9243"""
        named, text = self.find.e_named.get_text().strip(), self.find.e_text.get_text().strip()
        kind = self.find.type_combo.get_active_text() if self.find.opt['type'].get_active() else ''
        if not (named or text or kind):
            s = 'All Files'
        else:
            s = 'Files' + (' of type %s' % kind if kind else '') + (' named %s' % named if named else '') + \
                (' containing text %s' % text if text else '')
        return ''.join('_' if c in '\\/:*?"<>|' else c for c in s)[:120]
