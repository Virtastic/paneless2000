# MENT2K shell2 - the folders and shortcuts of the Start menu as a tree, for Taskbar and Start Menu Properties > Advanced:
# "Select Program Folder" of the Create Shortcut wizard (appwiz.cpl dialog 201) and "Remove Shortcuts/Folders" (dialog 400).
# The Start menu itself says what is in it (ment2k-startmenu --tree) and removes an entry (its action "remove"): with Windows'
# question, into the Recycle Bin, for this user only.
import json
import os

from w2kui import Gtk, Gdk, Gio, GLib, button, sunken, run_quiet

MENU = os.path.join(os.path.expanduser('~'), 'Start Menu')
FOLDER = Gio.ThemedIcon.new_from_names(['ment2k-program-group', 'folder'])


def label(text, widget, wrap=False):
    return Gtk.Label(label=text, use_underline=True, mnemonic_widget=widget, wrap=wrap, xalign=0, yalign=0, max_width_chars=1 if wrap else -1)


def read():
    try:
        return json.loads(run_quiet(['ment2k-startmenu', '--tree'], 15))
    except ValueError:
        return []


def _icon(names):
    if len(names) == 1 and names[0].startswith('/'):
        return Gio.FileIcon.new(Gio.File.new_for_path(names[0]))
    try:
        return Gio.icon_new_for_string(names[0]) if len(names) == 1 else Gio.ThemedIcon.new_from_names(names)
    except (GLib.Error, IndexError):
        return Gio.ThemedIcon.new('application-x-executable')


class Tree(Gtk.TreeView):
    def __init__(self, folders_only):
        self.store = Gtk.TreeStore(Gio.Icon, str, object, bool)       # icon, name, names from the top, is a folder
        super().__init__(model=self.store, headers_visible=False, enable_tree_lines=True)
        self.folders_only = folders_only
        col = Gtk.TreeViewColumn()
        r = Gtk.CellRendererPixbuf()
        col.pack_start(r, False)
        col.add_attribute(r, 'gicon', 0)
        r = Gtk.CellRendererText(xpad=3)
        col.pack_start(r, True)
        col.add_attribute(r, 'text', 1)
        self.append_column(col)
        self.fill()

    def fill(self, choose=('Programs',)):
        was = set()
        self.map_expanded_rows(lambda _t, p: was.add(tuple(self.store[p][2])))
        self.store.clear()
        top = self.store.append(None, [FOLDER, 'Start Menu', [], True])
        self._add(top, read(), [])
        self.expand_row(Gtk.TreePath(0), False)
        self.store.foreach(lambda _m, p, it: tuple(self.store[it][2]) in was and self.expand_row(p, False) and False)
        self.choose(choose)

    def _add(self, parent, entries, names):
        for e in sorted(entries, key=lambda e: ('children' not in e, GLib.utf8_casefold(e['name'], -1))):
            kids = e.get('children')
            if kids is None and self.folders_only:
                continue
            it = self.store.append(parent, [_icon(e['icon']) if kids is None else FOLDER, e['name'], names + [e['name']], kids is not None])
            self._add(it, kids or [], names + [e['name']])

    def choose(self, names):
        def look(_m, path, it):
            if list(names) != self.store[it][2]:
                return False
            self.expand_to_path(path)
            self.set_cursor(path, None, False)
            return True
        self.store.foreach(look)

    def chosen(self):
        m, it = self.get_selection().get_selected()
        return (m[it][2], m[it][3]) if it is not None else (None, False)

    def folder(self):
        """the chosen folder on the disk"""
        names, _f = self.chosen()
        return os.path.join(MENU, *[n.replace('/', '-') for n in names or ['Programs']])


class FolderPage:
    """the middle page of the wizard"""
    title = 'Select Program Folder'

    def __init__(self, put):
        self.tree = Tree(True)
        put(label('_Select a folder to place this shortcut in:', self.tree), 100, 7, 187, 10)
        put(sunken(self.tree), 100, 17, 187, 70)
        put(button('New _Folder...', self.new), 232, 93, 55, 14)

    def new(self):
        """a new folder under the chosen one; its name is typed in the tree, as in Windows"""
        base = self.tree.folder()
        name, n = 'New Folder', 1
        while os.path.lexists(os.path.join(base, name)):
            n += 1
            name = 'New Folder (%d)' % n
        m, at = self.tree.get_selection().get_selected()
        if at is None:
            return
        it = self.tree.store.append(at, [FOLDER, name, self.tree.store[at][2] + [name], True])
        path = self.tree.store.get_path(it)
        self.tree.expand_to_path(path)
        col = self.tree.get_column(0)
        cell = col.get_cells()[1]
        cell.set_property('editable', True)

        def named(_c, _p, text):
            text = text.strip()
            if text and not any(c in '\\/:*?"<>|' for c in text) and not os.path.lexists(os.path.join(base, text)):
                self.tree.store[it][1] = text
                self.tree.store[it][2] = self.tree.store[it][2][:-1] + [text]
        ids = [cell.connect('edited', named)]

        def over(*_a):
            for i in ids:
                cell.disconnect(i)
            ids.clear()
            cell.set_property('editable', False)
        ids.append(cell.connect_after('edited', over))
        ids.append(cell.connect('editing-canceled', over))

        def start():                                # after the click on the button is over
            self.tree.grab_focus()
            self.tree.set_cursor_on_cell(path, col, cell, True)
        GLib.idle_add(start)

    def folder(self):
        d = self.tree.folder()
        os.makedirs(d, exist_ok=True)
        return d


class Remove(Gtk.Dialog):
    def __init__(self, parent, ask):
        super().__init__(title='Remove Shortcuts/Folders', transient_for=parent, modal=True)
        self.ask = ask                              # ask(names): the Start menu removes the entry
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        f = Gtk.Fixed()
        f.set_size_request(int(212 * 1.5), int(198 * 1.625))
        self.tree = Tree(False)

        def put(w, x, y, cx, cy):
            w.set_size_request(int(cx * 1.5), int(cy * 1.625))
            f.put(w, int(x * 1.5), int(y * 1.625))
        put(label('_To remove an item from the Start menu, select the item and click Remove.', self.tree, True), 10, 10, 192, 16)
        put(sunken(self.tree), 10, 32, 192, 138)
        self.go = button('_Remove', self.remove)
        put(self.go, 98, 176, 50, 14)
        close = button('Close', lambda: self.response(Gtk.ResponseType.CLOSE))
        put(close, 152, 176, 50, 14)
        self.get_content_area().add(f)
        self.tree.get_selection().connect('changed', self.changed)
        self.tree.connect('key-press-event', lambda _w, ev: ev.keyval == Gdk.KEY_Delete and (self.remove(), True)[1])
        self.changed()
        self.show_all()
        close.set_can_default(True)
        close.grab_default()
        self.tree.grab_focus()

    def changed(self, *_a):
        names = self.tree.chosen()[0]
        self.go.set_sensitive(bool(names) and names not in (['Programs'], ['Programs', 'Startup']))

    def remove(self):
        names = self.tree.chosen()[0]
        if not self.go.get_sensitive():
            return
        self.ask(names)
        left = [60]                                 # the question may stay open for a while

        def look():
            left[0] -= 1
            if not self.get_visible():
                return False
            here = self.find(read(), names)
            if not here:
                self.tree.fill(names[:-1] or ['Programs'])
                return False
            return left[0] > 0
        GLib.timeout_add(1000, look)

    @staticmethod
    def find(entries, names):
        for n in names:
            e = next((e for e in entries if e['name'] == n), None)
            if e is None:
                return False
            entries = e.get('children') or []
        return True
