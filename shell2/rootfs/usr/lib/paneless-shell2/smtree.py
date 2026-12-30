# PANELESS shell2 - the folders and shortcuts of the Start menu as a tree, for Taskbar and Start Menu Properties > Advanced:
# "Select Program Folder" of the Create Shortcut wizard (appwiz.cpl dialog 201) and "Remove Shortcuts/Folders" (dialog 400), both laid
# out by the CD's own templates.
# The Start menu itself says what is in it (paneless-startmenu --tree) and removes an entry (its action "remove"): with Windows'
# question, into the Recycle Bin, for this user only.
import json
import os
import sys

from w2kui import Gtk, Gdk, Gio, GLib, run_quiet

sys.path.append('/usr/lib/paneless/cpl2')
import w2kdlg  # noqa: E402
import w2ktree  # noqa: E402

MENU = os.path.join(os.path.expanduser('~'), 'Start Menu')
FOLDER = Gio.ThemedIcon.new_from_names(['paneless-program-group', 'folder'])
DESKTOP = '\0desktop'                               # the data of a row: its names from the top of the Start menu, on the desktop after this


def read():
    try:
        return json.loads(run_quiet(['paneless-startmenu', '--tree'], 15))
    except ValueError:
        return []


def _icon(names):
    if len(names) == 1 and names[0].startswith('/'):
        return Gio.FileIcon.new(Gio.File.new_for_path(names[0]))
    try:
        return Gio.icon_new_for_string(names[0]) if len(names) == 1 else Gio.ThemedIcon.new_from_names(names)
    except (GLib.Error, IndexError):
        return Gio.ThemedIcon.new('application-x-executable')


class Tree(w2ktree.Tree):
    """page True: the folders only, all open, below the desktop, without lines; else everything, Programs open"""

    def __init__(self, page):
        super().__init__(lines=not page, buttons=not page)
        self.page = page
        self.fill()

    def fill(self, choose=('Programs',)):
        was = {('Programs',)}
        self.map_expanded_rows(lambda _t, p: was.add(tuple(self.store[p][w2ktree.DATA] or ())))
        self.store.clear()
        if self.page:
            self.new_node(None, Gio.ThemedIcon.new('user-desktop'), 'Desktop', [DESKTOP])
        top = self.new_node(None, FOLDER, 'Start Menu', [])
        self._add(top, read(), [])
        if self.page:
            self.expand_all()
        else:
            self.expand_row(Gtk.TreePath(0), False)
            self.store.foreach(lambda m, p, it: tuple(m[it][w2ktree.DATA]) in was and self.expand_row(p, False) and False)
        self.choose(choose)

    def _add(self, parent, entries, names):
        for e in sorted(entries, key=lambda e: ('children' not in e, GLib.utf8_casefold(e['name'], -1))):
            kids = e.get('children')
            if kids is None and self.page:
                continue
            it = self.new_node(parent, _icon(e['icon']) if kids is None else FOLDER, e['name'], names + [e['name']])
            self._add(it, kids or [], names + [e['name']])

    def choose(self, names):
        it = self.look_for(lambda d: d == list(names))
        if it is not None:
            self.go(it)

    def folder(self):
        """the chosen folder on the disk"""
        names = self.data()
        if names and names[0] == DESKTOP:
            return os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Desktop'), *names[1:])
        return os.path.join(MENU, *[n.replace('/', '-') for n in names or ['Programs']])


def letter_for(page, widget):
    """the text with an underlined letter that belongs to the tree"""
    for c in page.get_children():
        if isinstance(c, Gtk.Label) and '_' in c.get_label():
            c.set_mnemonic_widget(widget)
            return


class FolderPage:
    """the middle page of the wizard; picture(ctrl): the wizard's bitmap"""

    def __init__(self, picture):
        w2ktree.styles()
        self.tree = Tree(True)
        self.page = w2kdlg.DlgPage('appwiz', '201', custom={1019: picture, 1022: lambda c: self.tree.frame()})
        letter_for(self.page, self.tree)
        self.page.click(1027, self.new)
        self.tree.on_rename = self.rename
        self.made = []                              # rows made here; what exists already keeps its name

    def new(self):
        """a new folder under the chosen one; its name is typed in the tree, as in Windows"""
        self.tree.end_edit(True)
        at = self.tree.current()
        if at is None:
            return
        base = self.tree.folder()
        store = self.tree.store
        here = {store[i][w2ktree.NAME].casefold() for i in self.under(at)}
        name, n = 'New Folder', 1
        while os.path.lexists(os.path.join(base, name)) or name.casefold() in here:
            n += 1
            name = 'New Folder (%d)' % n
        names = store[at][w2ktree.DATA] + [name]
        it = self.tree.new_node(at, FOLDER, name, names)
        self.made.append(names)
        self.tree.go(it)
        GLib.idle_add(lambda: self.rename() and False)      # after the click on the button is over

    def under(self, it):
        kid = self.tree.store.iter_children(it)
        while kid is not None:
            yield kid
            kid = self.tree.store.iter_next(kid)

    def rename(self):
        store, it = self.tree.store, self.tree.current()
        if it is None or not any(store[it][w2ktree.DATA] is d for d in self.made):
            return
        path, base = store.get_path(it), os.path.dirname(self.tree.folder())

        def named(text):
            names = store[path][w2ktree.DATA]
            up = store.iter_parent(store.get_iter(path))
            taken = {store[i][w2ktree.NAME].casefold() for i in self.under(up) if store.get_path(i) != path}
            if text and text not in ('.', '..') and not any(c in '\\/:*?"<>|' for c in text) and text.casefold() not in taken \
                    and not os.path.lexists(os.path.join(base, text)):
                old, names[-1] = list(names), text
                store[path][w2ktree.NAME] = text
                for d in self.made:                 # folders made below it
                    if d is not names and d[:len(old)] == old:
                        d[len(old) - 1] = text
        self.tree.edit_name(it, named)

    def folder(self):
        self.tree.end_edit(True)
        d = self.tree.folder()
        os.makedirs(d, exist_ok=True)
        return d


class Remove:
    """The window Remove Shortcuts/Folders; ask(names): the Start menu removes the entry"""

    def __init__(self, parent, ask):
        w2ktree.styles()
        self.ask, self.tree = ask, Tree(False)
        self.dlg = w2kdlg.dialog(parent, 'appwiz', '400', custom={1022: lambda c: self.tree.frame()})
        p = self.dlg.page
        letter_for(p, self.tree)
        p.click(1030, self.take_out)
        self.tree.get_selection().connect('changed', self._chosen)
        self.tree.connect('key-press-event', lambda _w, ev: ev.keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete) and (self.take_out(), True)[1])
        self._chosen()
        self.dlg.show_all()
        self.tree.grab_focus()

    def run(self):
        self.dlg.run()

    def destroy(self):
        self.dlg.destroy()

    def _chosen(self, *_a):
        names = self.tree.data()
        self.dlg.page.sensitive(1030, bool(names) and names not in (['Programs'], ['Programs', 'Startup']))

    def take_out(self):
        names = self.tree.data()
        if not self.dlg.page.w[1030].get_sensitive():
            return
        self.ask(names)
        left = [60]                                 # the question may stay open for a while

        def look():
            left[0] -= 1
            if not self.dlg.get_visible():
                return False
            if not self.find(read(), names):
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
