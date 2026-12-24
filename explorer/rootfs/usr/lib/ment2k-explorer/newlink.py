# MENT2K Explorer - New > Shortcut: the Create Shortcut wizard (appwiz.cpl NewLinkHere, dialogs 200 and 202), for Explorer and the desktop
import os, re
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib
import shellns as ns
import shortcuts

PICTURE = '/usr/share/ment2k/explorer/newlink.png'          # bitmap 5001
X, Y = 1.5, 1.625                                           # dialog units


class Browse(Gtk.Dialog):
    """SHBrowseForFolder with the files in the tree"""

    def __init__(self, parent):
        super().__init__(title='Browse for Folder', transient_for=parent, modal=True)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin=11, spacing=8)
        self.get_content_area().add(box)
        box.pack_start(Gtk.Label(label='Select the target of the shortcut below:', xalign=0), False, False, 0)        # 2072
        self.store = Gtk.TreeStore(Gio.Icon, str, str, bool)        # icon, name, address, already read
        tv = self.tv = Gtk.TreeView(model=self.store, headers_visible=False, enable_tree_lines=True)
        col = Gtk.TreeViewColumn()
        r = Gtk.CellRendererPixbuf()
        col.pack_start(r, False)
        col.add_attribute(r, 'gicon', 0)
        r = Gtk.CellRendererText(xpad=3)
        col.pack_start(r, True)
        col.add_attribute(r, 'text', 1)
        tv.append_column(col)
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.set_size_request(295, 200)
        sw.add(tv)
        box.pack_start(sw, True, True, 0)
        for text, resp in (('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL)):
            self.add_button(text, resp).set_size_request(75, 23)
        aa = self.get_action_area()
        aa.set_layout(Gtk.ButtonBoxStyle.END)
        aa.set_spacing(6)
        aa.set_margin_end(11); aa.set_margin_bottom(11)
        self.set_default_response(Gtk.ResponseType.OK)
        themed = Gio.ThemedIcon.new
        top = self._add(None, themed('user-desktop'), 'Desktop', ns.DESKTOP, False)
        self._add(top, themed('folder-documents'), 'My Documents', Gio.File.new_for_path(ns.DOCS).get_uri(), True)
        comp = self._add(top, themed('computer'), 'My Computer', ns.MYCOMPUTER, False)
        for letter, name, root, icon, kind, _o in ns.DRIVES.list():
            if root is not None:
                self._add(comp, icon if isinstance(icon, Gio.Icon) else themed(icon or 'drive-harddisk'), name, root.get_uri(), True)
        self._fill(top, Gio.File.new_for_path(ns.DESKDIR), skip_system=True)
        tv.connect('row-expanded', self._expanded)
        tv.connect('row-activated', lambda t, p, c: t.collapse_row(p) if t.row_expanded(p) else t.expand_row(p, False)
                   if self.store.iter_has_child(self.store.get_iter(p)) else self.response(Gtk.ResponseType.OK))
        tv.get_selection().connect('changed', lambda s: self.set_response_sensitive(
            Gtk.ResponseType.OK, bool(s.get_selected()[1]) and self.store[s.get_selected()[1]][2] not in (ns.DESKTOP, ns.MYCOMPUTER)))
        tv.connect('key-press-event', self._key)
        self.show_all()
        tv.expand_row(Gtk.TreePath(0), False)
        tv.get_selection().select_path(Gtk.TreePath(0))
        tv.grab_focus()

    def _key(self, tv, ev):
        _m, it = tv.get_selection().get_selected()
        if it is None:
            return False
        p = self.store.get_path(it)
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.activate_default()
        elif ev.keyval == Gdk.KEY_Right:
            if not tv.expand_row(p, False) and self.store.iter_has_child(it):
                tv.set_cursor(self.store.get_path(self.store.iter_children(it)), None, False)
        elif ev.keyval == Gdk.KEY_Left:
            if not tv.collapse_row(p) and p.up() and p.get_depth():
                tv.set_cursor(p, None, False)
        else:
            return False
        return True

    def _add(self, parent, icon, name, uri, more):
        it = self.store.append(parent, [icon, name, uri, not more])
        if more:
            self.store.append(it, [None, '', '', True])
        return it

    def _fill(self, node, folder, skip_system=False):
        from model import item_from_info
        items = []
        try:
            for info in folder.enumerate_children('standard::*,time::*,access::*', 0, None):
                i = item_from_info(folder, info)
                if not i.hidden and not (skip_system and i.kind == 'launcher'):
                    items.append(i)
        except GLib.Error:
            pass
        for i in sorted(items, key=lambda i: (not i.is_dir, i.sortname)):
            self._add(node, i.gicon, i.name, i.gfile.get_uri(), i.is_dir)

    def _expanded(self, _tv, it, path):
        if not self.store[it][3]:
            self.store[it][3] = True
            ghost = self.store.iter_children(it)
            self._fill(it, Gio.File.new_for_uri(self.store[it][2]))
            self.store.remove(ghost)
            self.tv.expand_row(path, False)

    def pick(self):
        r = self.run()
        _m, it = self.tv.get_selection().get_selected()
        uri = self.store[it][2] if it is not None and r == Gtk.ResponseType.OK else None
        self.destroy()
        return uri


class NewLink(Gtk.Dialog):
    def __init__(self, parent, folder, middle=None):
        """middle(put): the page Select Program Folder, when Taskbar and Start Menu Properties asks for the shortcut"""
        super().__init__(title='Create Shortcut', transient_for=parent, modal=True)
        self.folder, self.what, self.done = folder, None, None
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        if parent is None:
            self.set_position(Gtk.WindowPosition.CENTER)
        area = self.get_content_area()
        area.set_border_width(0)
        self.stack = Gtk.Stack(margin=11)
        area.pack_start(self.stack, True, True, 0)
        one, two = self._page('one'), self._page('two')
        self._put(one, Gtk.Label(label='This wizard helps you to create shortcuts to local or network programs, files, folders, '
                                 'computers, or Internet addresses.', wrap=True, xalign=0, yalign=0, max_width_chars=1), 100, 7, 187, 28)
        self.where, self.name = Gtk.Entry(), Gtk.Entry()
        self._put(one, Gtk.Label(label='_Type the location of the item:', use_underline=True, xalign=0, mnemonic_widget=self.where), 100, 37, 187, 8)
        self._put(one, self.where, 100, 47, 133, 14)
        b = Gtk.Button(label='B_rowse...', use_underline=True)
        b.connect('clicked', self._browse)
        self._put(one, b, 237, 47, 50, 14)
        self._put(one, Gtk.Label(label='Click Next to continue.', xalign=0), 100, 77, 133, 8)
        self._put(two, Gtk.Label(label='_Type a name for this shortcut:', use_underline=True, xalign=0, mnemonic_widget=self.name), 100, 7, 187, 10)
        self._put(two, self.name, 100, 17, 187, 14)
        self._put(two, Gtk.Label(label='Click Finish to create the shortcut.', xalign=0), 100, 48, 187, 8)
        self.middle = None
        if middle is not None:
            page = self._page('folder')
            self.middle = middle(lambda *a: self._put(page, *a))
        area.pack_start(Gtk.Separator(), False, False, 0)
        bar = Gtk.Box(margin=11)
        self.back = Gtk.Button(label='< _Back', use_underline=True)
        self.next = Gtk.Button(label='_Next >', use_underline=True)
        cancel = Gtk.Button(label='Cancel')
        cancel.connect('clicked', lambda *a: self.response(Gtk.ResponseType.CANCEL))
        self.back.connect('clicked', lambda *a: self._show(
            'folder' if self.middle is not None and self.stack.get_visible_child_name() == 'two' else 'one'))
        self.next.connect('clicked', lambda *a: self._next())
        cancel.set_margin_start(10)
        for w in (cancel, self.next, self.back):
            w.set_size_request(75, 23)
            w.get_style_context().add_class('ment2k-wizard-button')
            bar.pack_end(w, False, False, 0)
        area.pack_start(bar, False, False, 0)
        self.next.set_can_default(True)
        for e in (self.where, self.name):
            e.set_activates_default(True)
            e.connect('changed', lambda *a: self._buttons())
        area.show_all()
        self._show('one')

    def _page(self, name):
        f = Gtk.Fixed()
        f.set_size_request(int(287 * X), 252)
        try:
            s = self.get_scale_factor()
            pb = GdkPixbuf.Pixbuf.new_from_file(PICTURE)
            pb = pb.scale_simple(pb.get_width() * s, pb.get_height() * s, GdkPixbuf.InterpType.NEAREST)
            f.put(Gtk.Image.new_from_surface(Gdk.cairo_surface_create_from_pixbuf(pb, s, None)), 0, 0)
        except GLib.Error:
            pass
        self.stack.add_named(f, name)
        return f

    @staticmethod
    def _put(f, w, x, y, cx, cy):
        w.set_size_request(int(cx * X), int(cy * Y))
        f.put(w, int(x * X), int(y * Y))

    def _show(self, page):
        self.stack.set_visible_child_name(page)
        self.set_title({'one': 'Create Shortcut', 'folder': 'Select Program Folder'}.get(page, 'Select a Title for the Program'))
        self.next.set_label('Finish' if page == 'two' else '_Next >')
        self.back.set_sensitive(page != 'one')
        self._buttons()
        self.next.grab_default()
        (self.middle.tree if page == 'folder' else self.where if page == 'one' else self.name).grab_focus()

    def _buttons(self):
        if self.stack.get_visible_child_name() == 'folder':
            self.next.set_sensitive(True)
            return
        e = self.where if self.stack.get_visible_child_name() == 'one' else self.name
        self.next.set_sensitive(bool(e.get_text().strip()))

    def _browse(self, _b):
        u = Browse(self).pick()
        if u:
            self.where.set_text(ns.win_path(u, full=True))
            self.where.set_position(-1)

    def _say(self, text, kind='dialog-error', buttons=None):
        from fileops import msgbox, OK
        return msgbox(self, 'Create Shortcut', text, kind, buttons or (OK,))

    def _look(self, text):
        """what was typed -> (suggested name, make(folder, name)) or None"""
        import props
        if re.match(r'(?i)(www|ftp)\.\S+$', text):
            text = ('http://' if text[0] in 'wW' else 'ftp://') + text
        if re.match(r'(?i)(https?|ftp|mailto):', text):
            return 'New Internet Shortcut', lambda d, n: shortcuts.write(d, n, {'Type': 'Link', 'URL': text, 'Icon': 'text-html'})
        u = ns.parse_address(text)
        g = ns.gfile_for(u) if u else None
        if u and (g is None or not u.startswith('file:') or g.query_exists(None)):
            p = ns.path_of(u) if u.startswith('file:') else None
            title = ns.display_name(u)
            if p and os.path.isfile(p):
                title = os.path.basename(p)

            def make(d, n):
                if p and p.endswith('.desktop') and os.path.isfile(p):          # the shortcut of a shortcut is a copy of it
                    return shortcuts.write(d, n, {k: v for k, v in ns.read_desktop(p).items() if not re.match(r'(Name|Version)\b', k)})
                if p is None or p == ns.DRIVES.for_path(p)[1]:
                    return shortcuts.write(d, n, {'Type': 'Link', 'URL': u, 'Icon': ns.location_icon(u)})
                return shortcuts.make(d, u).set_display_name(n, None)
            return re.sub('[%s]' % re.escape(shortcuts.BAD), '', title), make
        real = props.real_command(props._words(text))
        if real:
            cmd = ' '.join(props._exec_word(w) for w in real)
            icon = 'application-x-executable'
            for a in Gio.AppInfo.get_all():
                if a.get_commandline() and re.sub(r' %\w', '', a.get_commandline()) == cmd and a.get_icon():
                    icon = a.get_icon().to_string()
                    break
            word = re.split(r'[\\/]', props._words(text)[0])[-1]
            return word, lambda d, n: shortcuts.write(d, n, {'Type': 'Application', 'Exec': cmd, 'Icon': icon})
        return None

    def _next(self):
        if self.stack.get_visible_child_name() == 'one':
            text = self.where.get_text().strip()
            got = self._look(text)
            if got is None:
                self._say('The file %s cannot be found.' % text)                              # 2003
                self.where.grab_focus()
                return
            if got[0] != (self.what or ('',))[0]:
                self.name.set_text(got[0])
            self.what = got
            self._show('folder' if self.middle is not None else 'two')
            return
        if self.stack.get_visible_child_name() == 'folder':
            try:
                self.folder = self.middle.folder()
            except OSError:
                self._say('Unable to create shortcut.')
                return
            self._show('two')
            return
        name = self.name.get_text().strip()
        if re.search('[%s]' % re.escape(shortcuts.BAD), name) or len(name) > 200:
            self._say('The shortcut name you entered either contained characters that are invalid for file names or was too long.')     # 2060
            return
        old = [p for p in (os.path.join(self.folder, name), os.path.join(self.folder, name + '.desktop')) if os.path.lexists(p)]
        ours = [p for p in old if p.endswith('.desktop') or os.path.islink(p)]
        if ours:
            from fileops import YES, NO
            if self._say('A shortcut named %s already exists in this folder. Do you want to replace it?' % name, 'dialog-question',   # 2012
                         (YES, NO)) != YES:
                return
        try:
            for p in ours:
                os.remove(p)
            if len(old) > len(ours):                  # a real file has this name: the shortcut's own name ends in .lnk on Windows
                name = shortcuts.free_name(self.folder, name)
            self.done = self.what[1](self.folder, name)
        except (OSError, GLib.Error):
            self._say('Unable to create shortcut.')                                          # 2027
            return
        self.response(Gtk.ResponseType.OK)


def run(parent, folder, middle=None):
    """the new shortcut (Gio.File), or None"""
    d = NewLink(parent, folder, middle)
    d.run()
    f = d.done
    d.destroy()
    return f
