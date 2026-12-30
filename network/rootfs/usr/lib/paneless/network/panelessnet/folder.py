"""'Network and Dial-up Connections' folder, drawn as a Win2K Explorer window
(menu bar, Standard Buttons, Address bar, Web-view info pane, Large Icons, status bar)."""
import os
import paneless_scheme
import shutil
import subprocess

from gi.repository import Gtk, Gdk, GLib, Pango

from . import common
from . import nm_backend
from .common import label, icon
from .status import open_properties, toggle_enabled


def new_connection():
    """shellfolders/: the Network Connection Wizard; paneless-cpl2 starts nm-connection-editor when it cannot be loaded"""
    if os.path.exists('/usr/lib/paneless/cpl2/netconwiz.py') and shutil.which('paneless-cpl2'):
        return ['paneless-cpl2', 'netwizard']
    return ['nm-connection-editor', '--create']

TITLE = 'Network and Dial-up Connections'
FOLDER_TEXT = ('This folder contains network connections for this computer, and a wizard '
               'to help you create a new connection.')
NEW_TEXT = 'To create a new connection, click Make New Connection.'
COL_ICON, COL_NAME, COL_KIND, COL_KEY = range(4)


def conn_icon(a):
    return {'connected': 'paneless-conn-lan', 'connecting': 'paneless-conn-lan-connecting',
            'disabled': 'paneless-conn-lan-disabled'}.get(a.state, 'paneless-conn-lan-unplugged')


class FolderWindow(Gtk.ApplicationWindow):
    def __init__(self, be, app=None, opener=None):
        super().__init__(application=app, title=TITLE)
        common.setup_css()
        self.be = be
        self.opener = opener      # callbacks: status(key), wireless(key)
        self.set_icon_name('paneless-ncpa-folder')
        self.set_default_size(640, 440)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(v)
        v.pack_start(self._menubar(), False, False, 0)
        v.pack_start(self._toolbar(), False, False, 0)
        v.pack_start(self._addressbar(), False, False, 0)

        body = Gtk.Box()
        frame = Gtk.Box()
        frame.get_style_context().add_class('paneless-sunken')
        frame.pack_start(body, True, True, 0)
        v.pack_start(frame, True, True, 0)

        # Web view pane (Win2K "Enable Web content in folders")
        self.web = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.web.get_style_context().add_class('paneless-webview')
        self.web.set_size_request(200, -1)
        self.web.set_border_width(10)
        webev = Gtk.EventBox()
        webev.get_style_context().add_class('paneless-webview')
        webev.add(self.web)
        body.pack_start(webev, False, False, 0)
        hdr = common.webview_banner('paneless-ncpa-folder')
        hdr.set_halign(Gtk.Align.START)
        self.web.pack_start(hdr, False, False, 0)
        self.web.set_border_width(0)
        self.web.set_margin_start(12)
        self.web.set_margin_end(8)
        self.web.set_spacing(10)
        # Win2K Web view: folder title with a 2 px #6699CC rule 3 px below it
        tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        t = common.big_title('Network and Dial-up Connections', 13, 17)
        tbox.pack_start(t, False, False, 0)
        rule = Gtk.Box()
        rule.get_style_context().add_class('paneless-wvline')
        tbox.pack_start(rule, False, False, 0)
        self.web.pack_start(tbox, False, False, 0)
        self.info = label('', wrap=True, width=26)
        self.info.set_selectable(False)
        self.web.pack_start(self.info, False, False, 0)

        # icon view
        self.store = Gtk.ListStore(str, str, str, str)
        iv = self.iv = Gtk.IconView(model=self.store)
        iv.get_style_context().add_class('paneless-white')
        pr = Gtk.CellRendererPixbuf()
        pr.set_property('stock-size', Gtk.IconSize.DND)
        iv.pack_start(pr, False)
        iv.add_attribute(pr, 'icon-name', COL_ICON)
        self.txt = Gtk.CellRendererText(alignment=Pango.Alignment.CENTER, xalign=0.5,
                                        wrap_mode=Pango.WrapMode.WORD, wrap_width=70)
        self.txt.connect('edited', self._renamed)
        iv.pack_start(self.txt, False)
        # Win2K selects only the caption (navy box, white text), not the whole icon cell
        iv.set_cell_data_func(self.txt, self._caption)
        iv.set_item_orientation(Gtk.Orientation.VERTICAL)
        iv.set_item_width(70)
        iv.set_column_spacing(4)
        iv.set_row_spacing(8)
        iv.set_margin(8)
        iv.set_selection_mode(Gtk.SelectionMode.SINGLE)
        iv.connect('selection-changed', lambda *_: self._update_info())
        iv.connect('item-activated', lambda w, p: self.activate_item(self.store[p][COL_KEY]))
        iv.connect('button-press-event', self._on_button)
        sw = Gtk.ScrolledWindow()
        sw.add(iv)
        sw.get_style_context().add_class('paneless-white')
        body.pack_start(sw, True, True, 0)

        # status bar
        sb = Gtk.Box(spacing=2)
        sb.set_border_width(2)
        self.sb_text = label('')
        cell = Gtk.Box()
        cell.get_style_context().add_class('paneless-statusbar')
        cell.pack_start(self.sb_text, True, True, 0)
        sb.pack_start(cell, True, True, 0)
        v.pack_start(sb, False, False, 0)

        be.subscribe(lambda: GLib.idle_add(self.populate))
        self.populate()
        self.connect('key-press-event', self._on_key)
        self.show_all()

    # ------------------------------------------------------------- chrome
    def _menubar(self):
        mb = Gtk.MenuBar()

        def menu(title, items):
            top = Gtk.MenuItem.new_with_mnemonic(title)
            top.set_submenu(common.popup_menu(items))
            mb.append(top)
        menu('_File', [('Disa_ble', lambda: self.cmd('toggle')),
                       ('S_tatus', lambda: self.cmd('status')), None,
                       ('Create _Shortcut', None), ('_Delete', None), ('Rena_me', lambda: self.cmd('rename')),
                       ('P_roperties', lambda: self.cmd('props')), None,
                       ('_Close', self.destroy)])
        menu('_Edit', [('_Undo', None), None, ('Select _All', lambda: self.iv.select_all())])
        menu('_View', [('Tool_bars', None), ('Status _Bar', None), None,
                       ('Lar_ge Icons', lambda: None), None, ('_Refresh', self.populate)])
        menu('F_avorites', [('_Add to Favorites...', None)])
        menu('_Tools', [('Map _Network Drive...', None), ('_Folder Options...', None)])
        menu('Adva_nced', [('_Operator-Assisted Dialing', None), None,
                           ('Ad_vanced Settings...', lambda: self._spawn_editor()),
                           ('Optional _Networking Components...', None)])
        menu('_Help', [('_Help Topics', None), None, ('_About Windows', self._about)])
        return mb

    def _toolbar(self):
        tb = Gtk.Toolbar()
        tb.set_style(Gtk.ToolbarStyle.BOTH_HORIZ)
        tb.set_icon_size(Gtk.IconSize.LARGE_TOOLBAR)

        def tbtn(text, icon_name, cb=None, important=False):
            b = Gtk.ToolButton(label=text, icon_name=icon_name)
            b.set_is_important(important)
            b.set_tooltip_text(text)
            b.set_sensitive(cb is not None)
            if cb:
                b.connect('clicked', lambda *_: cb())
            tb.insert(b, -1)
        tbtn('Back', 'go-previous', None, True)
        tbtn('Forward', 'go-next')
        tbtn('Up', 'go-up', self._up)
        tb.insert(Gtk.SeparatorToolItem(), -1)
        tbtn('Search', 'system-search', lambda: self._first(['paneless-search', 'catfish']), True)
        tbtn('Folders', 'folder', lambda: self._first(['thunar']), True)
        tbtn('History', 'document-open-recent', lambda: None, True)
        tb.insert(Gtk.SeparatorToolItem(), -1)
        tbtn('Move To', 'edit-cut')
        tbtn('Copy To', 'edit-copy')
        tbtn('Delete', 'edit-delete')
        tbtn('Undo', 'edit-undo')
        tb.insert(Gtk.SeparatorToolItem(), -1)
        tbtn('Views', 'view-list-icons', lambda: None)
        return tb

    def _addressbar(self):
        box = Gtk.Box(spacing=4)
        box.set_border_width(2)
        box.get_style_context().add_class('paneless-address')
        box.pack_start(label('Address'), False, False, 2)
        combo = Gtk.ComboBoxText.new_with_entry()
        combo.append_text(TITLE)
        combo.set_active(0)
        ent = combo.get_child()
        ent.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, 'paneless-ncpa-folder')
        ent.set_editable(False)
        box.pack_start(combo, True, True, 0)
        go = Gtk.Button()
        gb = Gtk.Box(spacing=3)
        gb.pack_start(icon('go-jump', 16), False, False, 0)
        gb.pack_start(label('Go'), False, False, 0)
        go.add(gb)
        go.set_relief(Gtk.ReliefStyle.NONE)
        box.pack_start(go, False, False, 0)
        return box

    def _draw_line(self, w, cr):
        # Win2K web view: thin rule under the folder title, fading blue -> white
        import cairo
        width = w.get_allocated_width()
        g = cairo.LinearGradient(0, 0, width, 0)
        g.add_color_stop_rgb(0, 0.04, 0.14, 0.42)
        g.add_color_stop_rgb(1, 1, 1, 1)
        cr.set_source(g)
        cr.rectangle(0, 0, width, 1)
        cr.fill()

    # ------------------------------------------------------------- data
    def populate(self):
        sel = self.selected_key()
        self.adapters = {a.key: a for a in self.be.adapters()}
        self.store.clear()
        self.store.append(['paneless-conn-new', 'Make New Connection', 'new', 'new'])
        for a in self.adapters.values():
            self.store.append([conn_icon(a), a.name, a.kind, a.key])
        for row in self.store:
            if row[COL_KEY] == sel:
                self.iv.select_path(row.path)
        self.sb_text.set_text('%d object(s)' % len(self.store))
        self._update_info()
        return False

    def selected_key(self):
        items = self.iv.get_selected_items() if hasattr(self, 'iv') else []
        return self.store[items[0]][COL_KEY] if items else None

    def _update_info(self):
        k = self.selected_key()
        esc = GLib.markup_escape_text
        if not k:
            self.info.set_markup('%s\n\nTo create a new connection, click <b>Make New Connection</b>.'
                                 '\n\nTo open a connection, click its icon.\n\nTo access settings '
                                 'and components of a connection, right-click its icon and then '
                                 'click Properties.' % esc(FOLDER_TEXT))
        elif k == 'new':
            self.info.set_markup('<b>Make New Connection</b>\n\nConnects to other computers, '
                                 'networks, and the Internet.')
        else:
            a = self.adapters.get(k)
            if a:
                extra = ''
                if a.state == 'connected' and a.kind == 'wifi' and a.ssid:
                    extra = '\nNetwork: %s' % esc(a.ssid)
                self.info.set_markup('<b>%s</b>\n\nType: %s\n\nStatus: %s%s\n\n%s' % (
                    esc(a.name), esc(a.type_text), esc(a.folder_status), extra, esc(a.product)))
                self.sb_text.set_text(a.product)
                return
        self.sb_text.set_text('%d object(s)' % len(self.store))

    # ------------------------------------------------------------- actions
    def activate_item(self, key):
        if key == 'new':
            if common.MOCK:
                return common.message(self, 'The Network Connection Wizard would open here.')
            return common.spawn(new_connection())
        a = self.adapters.get(key)
        if not a:
            return
        if a.state == 'disabled':          # Win2K: double-clicking a disabled connection enables it
            return toggle_enabled(self.be, a, self)
        if a.kind == 'wifi' and a.state != 'connected':
            return self.opener['wireless'](key)
        self.opener['status'](key)

    def cmd(self, what, key=None):
        key = key or self.selected_key()
        a = self.adapters.get(key)
        if what == 'status':
            return a and self.opener['status'](key)
        if what == 'toggle':
            return a and toggle_enabled(self.be, a, self)
        if what == 'props':
            if key == 'new':
                return
            return a and open_properties(a, self)
        if what == 'wireless':
            return self.opener['wireless'](key)
        if what == 'rename' and a:
            for row in self.store:
                if row[COL_KEY] == key:
                    self.txt.set_property('editable', True)
                    self.iv.set_cursor(row.path, self.txt, True)

    def _caption(self, layout, cell, model, it, data=None):
        sel = self.iv.path_is_selected(model.get_path(it))
        t, c = GLib.markup_escape_text(model[it][COL_NAME]), paneless_scheme.colors()
        if sel and not cell.get_property('editable'):
            cell.set_property('markup', '<span background="%s" foreground="%s">%s</span>' % (c['Hilight'], c['HilightText'], t))
        else:
            cell.set_property('markup', '<span foreground="%s">%s</span>' % (c['WindowText'], t))

    def _shortcut(self, key):
        """Create Shortcut: Win2K offers to put it on the desktop instead."""
        if not common.ask(self, 'Windows cannot create a shortcut here.\n\n'
                                'Do you want the shortcut to be placed on the desktop instead?',
                          'Shortcut'):
            return
        try:
            desk = subprocess.run(['xdg-user-dir', 'DESKTOP'], capture_output=True,
                                  text=True).stdout.strip()
        except OSError:
            desk = ''
        desk = desk or os.path.expanduser('~/Desktop')
        os.makedirs(desk, exist_ok=True)
        if key == 'new':
            name, exe, ico = 'Shortcut to Make New Connection', ' '.join(new_connection()), \
                'paneless-conn-new'
        else:
            a = self.adapters[key]
            name, exe, ico = 'Shortcut to %s' % a.name, 'paneless-netstatus %s' % key, \
                'paneless-conn-lan'
        path = os.path.join(desk, name.replace('/', '-') + '.desktop')
        with open(path, 'w') as f:
            f.write('[Desktop Entry]\nType=Application\nName=%s\nExec=%s\nIcon=%s\n'
                    'Terminal=false\n' % (name, exe, ico))
        os.chmod(path, 0o755)

    def _renamed(self, cell, path, text):
        cell.set_property('editable', False)
        key = self.store[path][COL_KEY]
        text = text.strip()
        if text and key != 'new':
            nm_backend.save_name(key, text)
            self.populate()

    def _on_button(self, w, ev):
        if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button == 3:
            p = w.get_path_at_pos(int(ev.x), int(ev.y))
            if not p:
                m = common.popup_menu([('_View', None), ('_Refresh', self.populate), None,
                                       ('P_roperties', None)])
            else:
                w.unselect_all()
                w.select_path(p)
                key = self.store[p][COL_KEY]
                if key == 'new':
                    m = common.popup_menu([('_Open', lambda: self.activate_item('new'), True, True),
                                           None, ('Create _Shortcut', lambda: self._shortcut('new'))])
                else:
                    a = self.adapters[key]
                    items = [('Disa_ble' if a.state != 'disabled' else 'Ena_ble',
                              lambda: self.cmd('toggle', key), True, a.state == 'disabled'),
                             ('S_tatus', lambda: self.cmd('status', key), a.state != 'disabled',
                              a.state != 'disabled')]
                    if a.kind == 'wifi':
                        items.append(('Connect to _Wireless Network...',
                                      lambda: self.cmd('wireless', key), a.state != 'disabled'))
                    items += [None, ('Create _Shortcut', lambda: self._shortcut(key)), ('_Delete', None),
                              ('Rena_me', lambda: self.cmd('rename', key)), None,
                              ('P_roperties', lambda: self.cmd('props', key))]
                    m = common.popup_menu(items)
            m.attach_to_widget(self)
            m.popup_at_pointer(ev)
            return True
        return False

    def _on_key(self, w, ev):
        if ev.keyval == Gdk.KEY_F2:
            self.cmd('rename')
        elif ev.keyval == Gdk.KEY_F5:
            self.populate()
        elif ev.keyval == Gdk.KEY_Return and (ev.state & Gdk.ModifierType.MOD1_MASK):
            self.cmd('props')
        else:
            return False
        return True

    def _first(self, cmds):
        for c in cmds:
            if shutil.which(c):
                return common.spawn([c])

    def _up(self):
        for c in ('paneless-control-panel', 'xfce4-settings-manager'):
            if shutil.which(c):
                return common.spawn([c])

    def _spawn_editor(self):
        if common.MOCK:
            return common.message(self, 'nm-connection-editor would open here.')
        common.spawn(['nm-connection-editor'])

    def _about(self):
        for c in ('winver', 'paneless-winver', 'xfce4-about'):
            if shutil.which(c):
                return common.spawn([c])
