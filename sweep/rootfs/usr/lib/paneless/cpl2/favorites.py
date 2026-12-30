"""Add Favorite and Organize Favorites (shdoclc.dll: dialog 21400 and orgfav.dlg) for Explorer's Favorites menu.
The favorites are the files in ~/Favorites, the same ones the menus show."""
import os
import re
import shutil
import time

from cplbase import Gtk, Gdk, GLib, message, win_icon
from gi.repository import Gio
import w2kdlg

FAV = os.path.join(os.path.realpath(os.path.expanduser('~')), 'Favorites')
BAD = re.compile(r'[\\/:*?"<>|]')


def show(name):
    return name[:-8] if name.endswith('.desktop') else name


def link(path):
    kf = GLib.KeyFile()
    try:
        kf.load_from_file(path, GLib.KeyFileFlags.NONE)
        return kf.get_string('Desktop Entry', 'URL')
    except GLib.Error:
        return ''


def bad_name(parent, title):
    message(parent, 'A file name cannot contain any of the following characters:\n\n        \\ / : * ? " < > |', Gtk.MessageType.ERROR, title)


class Tree(Gtk.TreeView):
    """the Favorites folders (and with files=True the favorites in them)"""

    def __init__(self, files):
        self.files = files
        self.store = Gtk.TreeStore(str, str, str)                    # icon, name, path
        super().__init__(model=self.store)
        self.set_headers_visible(False)
        self.set_enable_search(False)
        self.get_style_context().add_class('w2k-tree')
        col = Gtk.TreeViewColumn()
        pr, self.cell = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        col.pack_start(pr, False); col.pack_start(self.cell, True)
        col.add_attribute(pr, 'icon-name', 0); col.add_attribute(self.cell, 'text', 1)
        self.append_column(col)
        self.fill()

    def fill(self, select=None):
        opened = set()
        self.map_expanded_rows(lambda t, p: opened.add(self.store[p][2]))
        self.store.clear()
        top = None
        if not self.files:
            top = self.store.append(None, ['user-bookmarks', 'Favorites', FAV])
        self.read(top, FAV)
        if top is not None:
            self.expand_row(self.store.get_path(top), False)

        def again(m, p, it):
            if m[it][2] in opened:
                self.expand_row(p, False)
            if m[it][2] == select:
                self.expand_to_path(p)
                self.get_selection().select_path(p)
                self.scroll_to_cell(p, None, False, 0, 0)
        self.store.foreach(again)

    def read(self, parent, folder):
        try:
            names = sorted((n for n in os.listdir(folder) if not n.startswith('.')), key=str.casefold)
        except OSError:
            names = []
        for n in names:
            p = os.path.join(folder, n)
            if os.path.isdir(p):
                self.read(self.store.append(parent, ['folder', n, p]), p)
        for n in names if self.files else ():
            p = os.path.join(folder, n)
            if not os.path.isdir(p):
                self.store.append(parent, [self.icon_of(p), show(n), p])

    @staticmethod
    def icon_of(p):
        u = link(p)
        if u == 'shell:mycomputer':
            return 'computer'
        return 'folder' if u.startswith(('file:', 'shell:', 'smb:')) else 'text-html'

    def path(self):
        m, it = self.get_selection().get_selected()
        return m[it][2] if it else None


def new_folder(parent, base):
    """Create New Folder (Win2K: Folder name, OK, Cancel)"""
    d = Gtk.Dialog(title='Create New Folder', transient_for=parent, modal=True)
    d.set_resizable(False)
    d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
    f = Gtk.Fixed()
    f.set_size_request(300, 74)
    lab = Gtk.Label(label='Folder name:', xalign=0)
    e = Gtk.Entry()
    e.set_text('New Folder'); e.set_activates_default(True); e.set_size_request(200, 21)
    f.put(lab, 11, 14); f.put(e, 86, 11)
    for i, (t, r) in enumerate((('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL))):
        b = Gtk.Button(label=t)
        b.get_style_context().add_class('paneless-button'); b.set_size_request(75, 23)
        b.connect('clicked', lambda w, r=r: d.response(r))
        f.put(b, 130 + 81 * i, 42)
        if not i:
            b.set_can_default(True); b.grab_default()
    d.get_content_area().set_border_width(0)
    d.get_content_area().pack_start(f, False, False, 0)
    d.show_all()
    e.grab_focus()
    while True:
        r = d.run()
        n = e.get_text().strip()
        if r != Gtk.ResponseType.OK or not n:
            out = None
            break
        if BAD.search(n) or n.startswith('.'):
            bad_name(d, d.get_title())
            continue
        out = os.path.join(base, n)
        try:
            os.mkdir(out)
            break
        except OSError as x:
            message(d, x.strerror, Gtk.MessageType.ERROR, d.get_title())
    d.destroy()
    return out


# ------------------------------------------------------------------------------ Add Favorite
def add(uri='', name='', *_):
    os.makedirs(FAV, exist_ok=True)
    tree = Tree(False)
    d = w2kdlg.dialog(None, 'shdoclc', '21400', custom={14145: lambda c: wrapped(tree)})
    p = d.page
    p.w[1008].set_from_icon_name('user-bookmarks', Gtk.IconSize.DIALOG)
    p.w[1008].set_pixel_size(32)
    p.sensitive(1020, False)                                          # no offline copies of pages or folders here
    p.sensitive(1004, False)
    p.text(1005, name)
    p.w[1005].set_activates_default(True)
    p.w[1005].connect('changed', lambda e: p.w[1].set_sensitive(bool(e.get_text().strip())))
    full, small = 185, 68                                             # with and without the folder tree (dialog units)
    more = p.w[1006]

    def fold(open_):
        for i in (1011, 14145, 1007):
            p.outer[i].set_visible(open_)
        more.set_label('Create in <<' if open_ else 'Create in >>')
        p.dh = full if open_ else small
        p.set_size_request(w2kdlg.mx(p.dw), w2kdlg.my(p.dh))
        p.queue_resize()
        d.resize(1, 1)
    p.on(1006, 'clicked', lambda *_: fold(p.dh != full))
    p.on(1007, 'clicked', lambda *_: made(new_folder(d, tree.path() or FAV)))

    def made(path):
        if path:
            tree.fill(path)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.show_all()
    tree.get_selection().select_path(Gtk.TreePath.new_first())
    fold(False)
    p.w[1005].grab_focus()
    while d.run() == Gtk.ResponseType.OK:
        n = p.text(1005).strip()
        if BAD.search(n) or n.startswith('.'):
            bad_name(d, 'Add Favorite')
            continue
        where = (tree.path() if p.dh == full else None) or FAV
        path = os.path.join(where, n + '.desktop')
        if os.path.exists(path):
            q = Gtk.MessageDialog(transient_for=d, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                                  text='The name you typed for the shortcut already exists on the Favorites menu. Would you like to overwrite it?')
            q.set_title('Add Favorite')
            r = q.run()
            q.destroy()
            if r != Gtk.ResponseType.YES:
                continue
        kf = GLib.KeyFile()
        for k, v in (('Type', 'Link'), ('Name', n), ('URL', uri), ('Icon', 'folder')):
            kf.set_string('Desktop Entry', k, v)
        kf.save_to_file(path)
        break
    d.destroy()


def wrapped(tree):
    from cplbase import sunken
    sw = sunken(tree)
    sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    return sw


# ------------------------------------------------------------------------------ Organize Favorites
class Organize(Gtk.Window):
    """orgfav.dlg: 41.2 x 31 em at 8 pt = 453 x 341 px"""
    W, H = 453, 317

    def __init__(self, *_):
        super().__init__(title='Organize Favorites')
        os.makedirs(FAV, exist_ok=True)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER)
        f = Gtk.Fixed()
        f.set_size_request(self.W, self.H)

        def text(x, y, w, h, t='', markup=None):
            l = Gtk.Label(label=t, xalign=0, yalign=0)
            if markup:
                l.set_markup(markup)
            l.set_line_wrap(True); l.set_max_width_chars(1); l.set_size_request(w, h)
            f.put(l, x, y)
            return l
        text(12, 12, 200, 66, 'To create a new folder, click on the Create Folder button. To rename or delete an item, select the item and '
             'click Rename or Delete.')
        self.b = {}
        for k, t, x, y, cb in (('new', '_Create Folder', 12, 86, self.new), ('ren', '_Rename', 114, 86, self.rename),
                               ('move', '_Move to Folder...', 12, 113, self.move_to), ('del', '_Delete', 114, 113, self.delete),
                               ('close', 'C_lose', self.W - 111, self.H - 34, self.destroy)):
            b = Gtk.Button.new_with_mnemonic(t)
            b.get_style_context().add_class('paneless-button')
            b.set_size_request(98, 23)
            b.connect('clicked', lambda w, cb=cb: cb())
            f.put(b, x, y)
            self.b[k] = b
        frame = w2kdlg.Etched('frame')
        frame.set_size_request(200, 129)
        f.put(frame, 12, 144)
        self.info = text(18, 150, 188, 117)
        self.tree = Tree(True)
        sw = wrapped(self.tree)
        sw.set_size_request(self.W - 12 - 222, 262)
        f.put(sw, 222, 11)
        self.add(f)
        self.tree.get_selection().connect('changed', self.changed)
        self.tree.cell.connect('edited', self.renamed)
        self.tree.cell.connect('editing-canceled', lambda c: c.set_property('editable', False))
        self.tree.connect('key-press-event', self.key)
        self.connect('key-press-event', lambda w, e: (self.destroy(), True)[1] if e.keyval == Gdk.KEY_Escape and not self.tree.cell.get_property('editing') else False)
        self.connect('destroy', lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.changed()
        self.show_all()

    def changed(self, *_):
        p = self.tree.path()
        for k in ('ren', 'move', 'del'):
            self.b[k].set_sensitive(bool(p))
        esc = GLib.markup_escape_text
        if not p:
            self.info.set_markup('<b>Favorites</b>\nFavorites Folder')
            return
        try:
            when = time.strftime('%m/%d/%Y %I:%M %p', time.localtime(os.path.getmtime(p))).lstrip('0')
        except OSError:
            when = ''
        n = esc(show(os.path.basename(p)))
        if os.path.isdir(p):
            self.info.set_markup('<b>%s</b>\nFavorites Folder\n\n<b>Modified:</b>\n%s' % (n, when))
        else:
            self.info.set_markup('<b>%s</b>\n%s\n\n<b>Modified:</b>\n%s' % (n, esc(self.address(link(p))), when))

    @staticmethod
    def address(u):
        if u.startswith(('file:', 'shell:')):
            try:
                import sys
                sys.path.append('/usr/lib/paneless-explorer')
                import shellns
                return shellns.win_path(u)
            except Exception:
                pass
        return u

    def key(self, w, e):
        if e.keyval == Gdk.KEY_Delete and self.tree.path():
            self.delete()
        elif e.keyval == Gdk.KEY_F2 and self.tree.path():
            self.rename()
        else:
            return False
        return True

    def new(self):
        p = self.tree.path()
        base = p if p and os.path.isdir(p) else os.path.dirname(p) if p else FAV
        n, i = 'New Folder', 1
        while os.path.exists(os.path.join(base, n)):
            i += 1
            n = 'New Folder (%d)' % i
        try:
            os.mkdir(os.path.join(base, n))
        except OSError as x:
            message(self, x.strerror, Gtk.MessageType.ERROR)
            return
        self.tree.fill(os.path.join(base, n))
        GLib.timeout_add(50, lambda: self.rename() and False)      # after the click: the button takes the focus last

    def rename(self):
        m, it = self.tree.get_selection().get_selected()
        if it:
            self.tree.cell.set_property('editable', True)
            self.tree.grab_focus()
            self.tree.set_cursor_on_cell(m.get_path(it), self.tree.get_column(0), self.tree.cell, True)

    def renamed(self, cell, path, new):
        cell.set_property('editable', False)
        old = self.tree.store[path][2]
        new = new.strip()
        if not new or new == show(os.path.basename(old)):
            return
        if BAD.search(new) or new.startswith('.'):
            bad_name(self, 'Rename')
            return
        to = os.path.join(os.path.dirname(old), new + ('.desktop' if old.endswith('.desktop') else ''))
        if os.path.exists(to):
            message(self, 'Cannot rename %s: A file with the name you specified already exists. Specify a different file name.'
                    % show(os.path.basename(old)), Gtk.MessageType.ERROR, 'Error Renaming File or Folder')
            return
        try:
            os.rename(old, to)
        except OSError as x:
            message(self, x.strerror, Gtk.MessageType.ERROR)
            return
        if to.endswith('.desktop'):
            kf = GLib.KeyFile()
            try:
                kf.load_from_file(to, GLib.KeyFileFlags.KEEP_COMMENTS)
                kf.set_string('Desktop Entry', 'Name', new)
                kf.save_to_file(to)
            except GLib.Error:
                pass
        GLib.idle_add(self.tree.fill, to)

    def move_to(self):
        p = self.tree.path()
        d = Gtk.Dialog(title='Browse For Folder', transient_for=self, modal=True)
        d.set_resizable(False)
        d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        f = Gtk.Fixed()
        f.set_size_request(312, 292)
        f.put(Gtk.Label(label='Click the destination folder and then click OK.', xalign=0), 11, 13)
        t = Tree(False)
        sw = wrapped(t)
        sw.set_size_request(290, 202)
        f.put(sw, 11, 44)
        for i, (x, r) in enumerate((('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL))):
            b = Gtk.Button(label=x)
            b.get_style_context().add_class('paneless-button'); b.set_size_request(75, 23)
            b.connect('clicked', lambda w, r=r: d.response(r))
            f.put(b, 145 + 81 * i, 258)
            if not i:
                b.set_can_default(True); b.grab_default()
        d.get_content_area().set_border_width(0)
        d.get_content_area().pack_start(f, False, False, 0)
        d.show_all()
        t.get_selection().select_path(Gtk.TreePath.new_first())
        to = t.path() if d.run() == Gtk.ResponseType.OK else None
        to = to and t.path()
        d.destroy()
        if not to or to == os.path.dirname(p):
            return
        target = os.path.join(to, os.path.basename(p))
        if (to + '/').startswith(p + '/') or os.path.exists(target):
            message(self, 'Cannot move %s: %s' % (show(os.path.basename(p)), 'The destination folder is the same as the source folder.' if
                    (to + '/').startswith(p + '/') else 'A file with the name you specified already exists. Specify a different file name.'),
                    Gtk.MessageType.ERROR, 'Error Moving File or Folder')
            return
        try:
            shutil.move(p, target)
        except OSError as x:
            message(self, x.strerror, Gtk.MessageType.ERROR)
        self.tree.fill(target)

    def delete(self):
        p = self.tree.path()
        n = show(os.path.basename(p))
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                              text=("Are you sure you want to remove the folder '%s' and move all its contents to the Recycle Bin?"
                                    if os.path.isdir(p) else "Are you sure you want to send '%s' to the Recycle Bin?") % n)
        d.set_title('Confirm Folder Delete' if os.path.isdir(p) else 'Confirm File Delete')
        r = d.run()
        d.destroy()
        if r != Gtk.ResponseType.YES:
            return
        try:
            Gio.File.new_for_path(p).trash(None)
        except GLib.Error as x:
            message(self, x.message, Gtk.MessageType.ERROR)
        self.tree.fill()
        self.changed()
