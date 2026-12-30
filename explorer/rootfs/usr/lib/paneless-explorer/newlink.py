# PANELESS Explorer - New > Shortcut: the Create Shortcut wizard (appwiz.cpl NewLinkHere, dialogs 200, 201 and 202) and its Browse window
# (shell32 1079), laid out by the CD's own templates, for Explorer, the desktop and Taskbar and Start Menu Properties
import os, re
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib
import shellns as ns
import shortcuts
import pages
pages.load()                                                # the dialog kit's folder and styles
import w2kdlg                                               # noqa: E402
import w2ktree                                              # noqa: E402
w2ktree.styles()

PICTURE = '/usr/share/paneless/explorer/newlink.png'          # bitmap 5001
# the window that comctl32 puts round the pages of a wizard without a header (its template 1020), for pages of 294 x 154 units
W, H, PAGE = 462, 320, (11, 11)
LINE = (11, 273, 441, 2)
BACK, NEXT, CANCEL = (217, 287), (292, 287), (377, 287)


def picture(ctrl):
    """the wizard's bitmap; the page shows 250 of its 252 rows"""
    img = Gtk.Image()
    try:
        s = max(1, Gdk.Screen.get_default().get_monitor_scale_factor(0))
        pb = GdkPixbuf.Pixbuf.new_from_file(PICTURE)
        w, h = pb.get_width(), min(pb.get_height(), w2kdlg.my(154))
        pb = pb.new_subpixbuf(0, 0, w, h).scale_simple(w * s, h * s, GdkPixbuf.InterpType.NEAREST)
        img.set_from_surface(Gdk.cairo_surface_create_from_pixbuf(pb, s, None))
        img._fixed_w, img._fixed_h = w, h
    except GLib.Error:
        pass
    return img


def letter_for(page, widget):
    """the text with an underlined letter that belongs to a control of ours"""
    for c in page.get_children():
        if isinstance(c, Gtk.Label) and '_' in c.get_label():
            c.set_mnemonic_widget(widget)
            return


class Browse:
    """SHBrowseForFolder with the files in the tree"""

    def __init__(self, parent):
        themed = Gio.ThemedIcon.new
        self.tree = t = w2ktree.Tree(at_root=True, always=False, read=self._fill)
        d = self.dlg = w2kdlg.dialog(parent, 'shell32', '1079', custom={14145: lambda c: t.frame()})
        p = d.page
        p.text(14146, 'Select the target of the shortcut below:')                                                 # 2072
        letter_for(p, t)
        for cid in (14147, 14148):                          # the line of status and the edit box: only when a program asks for them
            p.hide(cid)
        top = w2kdlg.my(27)
        r = p.outer[14145]._w2k_rect
        p.move_ctrl(14145, y=top, h=r[1] + r[3] - top)      # the tree takes their place
        desk = t.new_node(None, themed('user-desktop'), 'Desktop', ns.DESKTOP)
        t.new_node(desk, themed('folder-documents'), 'My Documents', Gio.File.new_for_path(ns.DOCS).get_uri(), True)
        comp = t.new_node(desk, themed('computer'), 'My Computer', ns.MYCOMPUTER)
        for letter, name, root, icon, kind, _o in ns.DRIVES.list():
            if root is not None:
                t.new_node(comp, icon if isinstance(icon, Gio.Icon) else themed(icon or 'drive-harddisk'), name, root.get_uri(), True)
        self._fill(desk, Gio.File.new_for_path(ns.DESKDIR), skip_system=True)
        t.get_selection().connect('changed', lambda _s: p.sensitive(1, t.data() not in (None, ns.DESKTOP, ns.MYCOMPUTER)))
        t.on_open = lambda: d.response(Gtk.ResponseType.OK)
        d.show_all()
        t.expand_row(Gtk.TreePath(0), False)
        t.go(desk)
        t.grab_focus()

    def _fill(self, node, folder=None, skip_system=False):
        folder = folder or Gio.File.new_for_uri(self.tree.store[node][w2ktree.DATA])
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
            self.tree.new_node(node, i.gicon, i.name, i.gfile.get_uri(), i.is_dir)

    def pick(self):
        r = self.dlg.run()
        uri = self.tree.data() if r == Gtk.ResponseType.OK else None
        self.dlg.destroy()
        return uri


class NewLink(Gtk.Dialog):
    def __init__(self, parent, folder, middle=None):
        """middle(picture): the page Select Program Folder, when Taskbar and Start Menu Properties asks for the shortcut; its .page is
        the page, .tree gets the focus and folder() is the place that was chosen"""
        super().__init__(title='Create Shortcut', transient_for=parent, modal=True)
        self.folder, self.what, self.done = folder, None, None
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        if parent is None:
            self.set_position(Gtk.WindowPosition.CENTER)
        area = self.get_content_area()
        area.set_border_width(0)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        frame = Gtk.Fixed()
        frame.set_size_request(W, H)
        for c in ('paneless-dlgpage', 'w2k-tahoma'):
            frame.get_style_context().add_class(c)
        area.pack_start(frame, False, False, 0)
        self.stack = Gtk.Stack()
        frame.put(self.stack, *PAGE)
        one, two = (w2kdlg.DlgPage('appwiz', n, custom={1019: picture}) for n in ('200', '202'))
        self.middle = middle(picture) if middle is not None else None
        for name, page in (('one', one), ('folder', self.middle and self.middle.page), ('two', two)):
            if page:
                self.stack.add_named(page, name)
        self.titles = {'one': one.title, 'folder': self.middle.page.title if self.middle else '', 'two': two.title}
        self.where, self.name = one.w[1003], two.w[1020]
        one.on(1004, 'clicked', self._browse)
        rule = w2kdlg.Etched('horz')
        rule.set_size_request(*LINE[2:])
        frame.put(rule, *LINE[:2])
        self.back = Gtk.Button(label='< _Back', use_underline=True)
        self.next = Gtk.Button(label='_Next >', use_underline=True)
        cancel = Gtk.Button(label='Cancel')
        cancel.connect('clicked', lambda *a: self.response(Gtk.ResponseType.CANCEL))
        self.back.connect('clicked', lambda *a: self._show(
            'folder' if self.middle is not None and self.stack.get_visible_child_name() == 'two' else 'one'))
        self.next.connect('clicked', lambda *a: self._next())
        for w, at in ((self.back, BACK), (self.next, NEXT), (cancel, CANCEL)):
            w.set_size_request(75, 23)
            for c in ('paneless-button', 'paneless-wizard-button'):
                w.get_style_context().add_class(c)
            w.set_can_default(True)
            frame.put(w, *at)
        for e in (self.where, self.name):
            e.set_activates_default(True)
            e.connect('changed', lambda *a: self._buttons())
        bar = self.get_action_area()
        bar.set_no_show_all(True)
        bar.hide()
        area.show_all()
        self._show('one')

    def _show(self, page):
        self.stack.set_visible_child_name(page)
        self.set_title(self.titles[page])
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
