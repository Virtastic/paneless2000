# The Favorites bar of Windows 2000's Explorer (View > Explorer Bar > Favorites): the Favorites folder as a list. One click opens.
import os
from gi.repository import Gtk, GLib, Gio

import shellns as ns
from history import HistoryTree, ViewButton


class FavoritesTree(HistoryTree):
    def __init__(self):
        self._watch = {}
        super().__init__()
        self._open = set()

    def _load(self, node):
        node.loaded = True
        if node is not self.root:
            return
        node.children = []
        self.tips = {}
        seen = set()
        self._folder(node, ns.FAVORITES, seen)
        for p in [p for p in self._watch if p not in seen]:
            self._watch.pop(p).cancel()
        for n in self._walk(node):
            n.expanded = bool(n.children) and self._path(n) in self._open

    def _folder(self, parent, path, seen):
        seen.add(path)
        if path not in self._watch:
            try:
                mon = Gio.File.new_for_path(path).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
                mon.connect('changed', lambda *_: self._changed())
                self._watch[path] = mon
            except GLib.Error:
                pass
        try:
            names = sorted((n for n in os.listdir(path) if not n.startswith('.')), key=str.casefold)
        except OSError:
            return
        full = [(n, os.path.join(path, n)) for n in names]
        for n, p in sorted(full, key=lambda x: not os.path.isdir(x[1])):          # folders first
            if os.path.isdir(p) and not os.path.islink(p):
                self._folder(self._add(parent, n, 'folder', tip=n), p, seen)
            else:
                de = ns.read_desktop(p) if n.endswith('.desktop') else {}
                name = n[:-8] if n.endswith('.desktop') else n
                self._add(parent, name, de.get('Icon') or ('text-html' if de.get('URL') else self._file_icon(Gio.File.new_for_path(p).get_uri())),
                          p, '%s\n%s' % (name, de['URL']) if de.get('URL') else name)

    def _rebuild(self):
        for n in self._walk(self.root):
            if n.icon in ('folder', 'folder-open'):
                n.icon = 'folder-open' if n.expanded else 'folder'
        super()._rebuild()

    _soon = 0

    def _changed(self):
        if not self._soon:
            self._soon = GLib.timeout_add(300, self._again)

    def _again(self):
        self._soon = 0
        self._refill()
        return False

    def reload(self):
        self._refill()


class FavoritesBar(Gtk.Box):
    """Add... and Organize... above the list. `frame` puts the sunken edge around it."""

    def __init__(self, frame, add, organize):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.tree = FavoritesTree()
        row = Gtk.Box()
        for text, fn in (('Add...', add), ('Organize...', organize)):
            b = WordButton('views', text)
            b.connect('clicked', lambda b, f=fn: f())
            row.pack_start(b, False, False, 0)
        self.pack_start(row, False, False, 1)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(self.tree)
        self.pack_start(frame(sw), True, True, 0)

    def opened(self):
        self.tree.reload()
        self.tree.grab_focus()


class WordButton(ViewButton):
    """a flat button with a word only"""

    def main_w(self):
        return 6 + self._text_w() + 6

    def _draw(self, w, cr):
        import w2kdraw as D
        a = self.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, D.FACE)
        off = 1 if self.pressed else 0
        if self.pressed:
            D.sunken_thin(cr, 0, 0, a.width, a.height)
        elif self.hot:
            D.raised_thin(cr, 0, 0, a.width, a.height)
        lo = self._lo or D.layout(self, self.label)
        D.draw_layout(cr, lo, 6 + off, (a.height - D.text_size(lo)[1]) // 2 + off, D.TEXT)
        return False
