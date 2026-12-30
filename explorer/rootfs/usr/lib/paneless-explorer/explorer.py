#!/usr/bin/python3
# PANELESS Explorer - a 1:1 Windows 2000 "Windows Explorer" for the PANELESS Xubuntu image.
# Single process (GtkApplication org.paneless.Explorer): every new window opens instantly.
# Also serves org.freedesktop.FileManager1 and Thunar's org.xfce.FileManager / org.xfce.Trash
# interfaces, so xfdesktop and every app's "Show in folder" open Explorer windows.
import os, re, sys, json, subprocess, shlex, configparser
os.environ.setdefault('GTK_OVERLAY_SCROLLING', '0')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append('/usr/lib/paneless')
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, Gio, GLib, GObject, Pango
import paneless_policy as P
from paneless_menu import popup_at

import shellns as ns
import w2kdraw as D
import paneless_a11y as a11y
from model import FolderModel, Item
from views import ShellView, DetailsHeader, FolderTree, LARGE, SMALL, LIST, DETAILS, THUMBS, default_columns
from chrome import (Etched, Grip, Spacer, TbButton, TbSeparator, Throbber, AddressBar, StatusBar,
                    WebViewPane)
import diskquota
import discs
import dropping
import efs
import scraps
import columns
import docprops
import fileops
import folderlook
import shortcuts
import launching
import sendto
import model as M
import openlist
import exts
import views as V
import winshell
from fileops import msgbox, YES, NO, OK
import pages
import places
import searchbar
import tbcust
from props import PropertiesDialog

APP_ID = 'org.paneless.Explorer'
# Windows programs and installers run through wine/'s launcher (silent prefix, Win2K paths)
import re as _re
WINE_RUN = '/usr/lib/paneless/wine/paneless-wine'
WINE_EXT = _re.compile(r'\.(exe|com|pif|scr|msi|bat|cmd|lnk)$', _re.I)
CONF = os.path.join(GLib.get_user_config_dir(), 'paneless-explorer')

CSS = b"""
.paneless-explorer menubar { padding: 0 0 0 1px; margin: 0; border: none; background: #d4d0c8; min-height: 22px; box-shadow: none; }
.paneless-explorer menubar > menuitem { padding: 3px 8px; margin: 0; min-height: 14px; }
.paneless-explorer .paneless-band { background-color: #d4d0c8; }
.paneless-address, .paneless-address:focus { border: none; box-shadow: none; background: #ffffff; padding: 2px 0 0 1px;
    margin: 0; min-height: 16px; outline: none; }
menu.paneless-address-list { background-color: #ffffff; background-image: none; border-image: none; border-style: solid; border-width: 1px; border-color: #000000; padding: 1px; margin: 0; box-shadow: none; }
menu.paneless-address-list menuitem { background-color: #ffffff; background-image: none; border: none; padding: 0 2px; margin: 0; min-height: 17px; }
menu.paneless-address-list menuitem image { opacity: 1; margin: 0; min-width: 16px; min-height: 16px; }
menu.paneless-address-list menuitem label { color: #000000; padding: 0 2px; min-height: 13px; }
menu.paneless-address-list menuitem:hover label { color: #ffffff; background-color: #0a246a; }
entry.paneless-rename { border: 1px solid #000000; border-radius: 0; padding: 0 1px; margin: 0; min-height: 13px;
    background: #ffffff; box-shadow: none; }
textview.paneless-rename, textview.paneless-rename text { background-color: #ffffff; color: #000000; }
textview.paneless-rename border { background-color: #000000; }
textview.paneless-rename text selection { background-color: #0a246a; color: #ffffff; }
.paneless-explorer label.paneless-plain { padding: 0; }
.paneless-paneheader { background: #d4d0c8; }
paned.paneless-split { padding: 0; margin: 0; }
paned.paneless-split > separator { min-width: 4px; background-image: none; -gtk-icon-source: none; background-color: #d4d0c8; }
"""


FOLDER_OPTIONS = ('/etc/paneless/folder-options.ini',
                  os.path.join(GLib.get_user_config_dir(), 'paneless', 'folder-options.ini'))


def load_folder_options():
    """shell2/ Folder Options (paneless-folderoptions). Returns {} when none was ever saved."""
    cp = configparser.ConfigParser()
    try:
        if not cp.read(FOLDER_OPTIONS):
            return {}
    except configparser.Error:
        return {}
    o = {}
    for sec in cp.sections():
        for k, v in cp.items(sec):
            o[k] = v.strip()
    return o


def load_conf():
    try:
        with open(os.path.join(CONF, 'views.json')) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_conf(c):
    try:
        os.makedirs(CONF, exist_ok=True)
        p = os.path.join(CONF, 'views.json')
        with open(p + '.new', 'w') as f:
            json.dump(c, f)
        os.replace(p + '.new', p)
    except OSError:
        pass


class Sunken(Gtk.Box):
    """A box with the Win2K client edge (2 px sunken) around its child."""
    def __init__(self, child, bg=D.WINDOW):
        super().__init__()
        self.bg = bg
        child.set_margin_start(2); child.set_margin_end(2); child.set_margin_top(2); child.set_margin_bottom(2)
        self.pack_start(child, True, True, 0)
        self.connect('draw', self._draw)

    def _draw(self, w, cr):
        a = self.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, self.bg)
        D.sunken_field(cr, 0, 0, a.width, a.height)
        return False


class FaceBox(Gtk.Box):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.connect('draw', lambda w, cr: D.fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), D.FACE) and False)


class PaneHeader(Gtk.DrawingArea):
    """'Folders' / 'Search' / 'History' explorer bar caption with the X button."""
    def __init__(self, title, on_close):
        super().__init__()
        self.title = title
        self.on_close = on_close
        self.set_size_request(-1, 22)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.hot = False
        self.down = False
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        self.connect('button-release-event', self._release)
        self.connect('motion-notify-event', self._motion)
        self.connect('leave-notify-event', lambda *a: self._sethot(False))
        a11y.items(self, lambda: [a11y.item('text', 'label', self.title, 0, 0, max(1, self.get_allocated_width() - 22), 22),
                                  a11y.item('close', 'push button', 'Close', *self._xrect(), 'p')], lambda k: k == 'close' and self.on_close(), 'panel', self.title)

    def _xrect(self):
        w = self.get_allocated_width()
        return (w - 20, 3, 16, 14)

    def _sethot(self, h):
        if h != self.hot:
            self.hot = h
            self.queue_draw()

    def _motion(self, w, ev):
        x, y, ww, hh = self._xrect()
        self._sethot(x <= ev.x < x + ww and y <= ev.y < y + hh)

    def _press(self, w, ev):
        if self.hot:
            self.down = True
            self.queue_draw()
        return True

    def _release(self, w, ev):
        if self.down:
            self.down = False
            self.queue_draw()
            if self.hot:
                self.on_close()
        return True

    def _draw(self, w, cr):
        a = self.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, D.FACE)
        lo = D.layout(self, self.title)
        D.draw_layout(cr, lo, 5, 5)
        x, y, ww, hh = self._xrect()
        if self.down:
            D.sunken_thin(cr, x, y, ww, hh)
        elif self.hot:
            D.raised_thin(cr, x, y, ww, hh)
        o = 1 if self.down else 0
        cr.set_source_rgb(0, 0, 0)
        for i in range(7):   # the 7x7 'x' glyph, 2 px wide
            for dx in (0, 1):
                cr.rectangle(x + 4 + i + dx + o, y + 3 + i + o, 1, 1)
                cr.rectangle(x + 10 - i + dx + o, y + 3 + i + o, 1, 1)
        cr.fill()
        return False


# =================================================================================================
# what a policy of gpedit.msc takes out of the menus
BY_POLICY = {'_Map Network Drive...': 'NoNetConnectDisconnect', '_Disconnect Network Drive...': 'NoNetConnectDisconnect',
             'Disconnect _Network Drive...': 'NoNetConnectDisconnect', 'Dis_connect': 'NoNetConnectDisconnect',
             'Folder _Options...': 'NoFolderOptions', 'S_earch...': 'NoFind', '_Manage': 'NoManageMyComputerVerb'}


class ExplorerWindow(searchbar.SearchSide, Gtk.ApplicationWindow):
    def __init__(self, app, uri, explore=False, select=None):
        winshell.warm()
        super().__init__(application=app)
        self.app = app
        self.ops = app.ops
        self.conf = app.conf
        self.get_style_context().add_class('paneless-explorer')
        self.set_icon_name('system-file-manager')
        self.set_default_size(*app.default_size())
        if app.maximized:
            self.maximize()
        self.uri = None
        self.back = []
        self.fwd = []
        self.loading = False
        self.model = FolderModel()
        self.model.connect('loading', self._on_loading)
        self.model.connect('items-added', self._on_items)
        self.model.connect('changed', lambda m: self.refresh(keep=True))
        self.model.connect('error', self._on_error)
        self.model.connect('virtual-failed', self._on_virtual_failed)
        self._pending_select = select
        self.accel = Gtk.AccelGroup()
        self.add_accel_group(self.accel)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)
        # ---------------- rebar
        rebar = FaceBox(orientation=Gtk.Orientation.VERTICAL)
        rebar.pack_start(Etched(), False, False, 0)
        mb = FaceBox()
        mb.pack_start(Grip(), False, False, 0)
        self.menubar = self._build_menubar()
        mb.pack_start(self.menubar, True, True, 0)
        mb.pack_start(Etched(vertical=True), False, False, 0)
        self.throbber = Throbber()
        mb.pack_start(self.throbber, False, False, 0)
        self.band_menu = mb
        rebar.pack_start(mb, False, False, 0)
        rebar.pack_start(Etched(), False, False, 0)
        self.band_tb = FaceBox()
        self.band_tb.pack_start(Grip(), False, False, 0)
        self.band_tb.pack_start(Spacer(1), False, False, 0)
        self._build_toolbar(self.band_tb)
        self.sep_tb = Etched()
        rebar.pack_start(self.band_tb, False, False, 0)
        rebar.pack_start(self.sep_tb, False, False, 0)
        self.band_addr = FaceBox()
        self.band_addr.pack_start(Grip(), False, False, 0)
        self.address = AddressBar()
        self.address.connect('navigate', lambda a, u: self.navigate(u))
        self.address.connect('go-text', self._on_go_text)
        self.band_addr.pack_start(self.address, True, True, 0)
        self.sep_addr = Etched()
        rebar.pack_start(self.band_addr, False, False, 0)
        rebar.pack_start(self.sep_addr, False, False, 0)
        self.rebar = rebar
        self.connect('button-press-event', self._bars_menu)
        for band in (mb, self.band_tb, self.band_addr):
            band.set_margin_end(2)
        rebar.connect_after('draw', self._draw_rebar_edge)
        root.pack_start(rebar, False, False, 0)
        gap = FaceBox()
        gap.set_size_request(-1, 3)
        root.pack_start(gap, False, False, 0)

        # ---------------- main area
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.set_wide_handle(False)
        self.paned.get_style_context().add_class('paneless-split')
        root.pack_start(self.paned, True, True, 0)
        # explorer bar (Folders tree)
        self.bar = FaceBox(orientation=Gtk.Orientation.VERTICAL)
        self.bar_header = PaneHeader('Folders', lambda: self.set_folders(False))
        self.bar.pack_start(self.bar_header, False, False, 0)
        self.tree = FolderTree()
        self.tree.connect('node-selected', lambda t, u: self.navigate(u, from_tree=True))
        self.tree.connect('context-menu', lambda t, ev, u: self._tree_menu(ev, u))
        self.tree.connect('drop-files', lambda t, uris, dest, act: self._drop(uris, dest, act))
        self.tree.connect('rename-node', lambda t, u, new: self._tree_rename(u, new))
        self.tree.connect('focus-in-event', lambda *a: self.menus_dirty() or False)      # File and Edit then mean its folder
        self.tree.connect('focus-out-event', lambda *a: self.menus_dirty() or False)
        tsw = Gtk.ScrolledWindow()
        tsw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        tsw.add(self.tree)
        self.bar.pack_start(Sunken(tsw), True, True, 0)
        self.bar.set_size_request(150, -1)
        self.hist_bar = None                 # the History bar, made when it is first opened
        self.hist_on = False
        # right side: web view pane + list
        right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.webview = WebViewPane()
        self.webview.connect('link', lambda w, t: self._on_link(t))
        self.wv_sw = Gtk.ScrolledWindow()
        self.wv_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.wv_sw.add(self.webview)
        right.pack_start(self.wv_sw, False, False, 0)
        lbox = self.lbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.view = ShellView()
        self.header = DetailsHeader(self.view)
        self.view.connect('columns-changed', lambda *a: self._save_view_state())
        lbox.pack_start(self.header, False, False, 0)
        self.view_sw = Gtk.ScrolledWindow()
        self.view_sw.add(self.view)
        self.view_over = Gtk.Overlay()
        self.view_over.add(self.view_sw)
        lbox.pack_start(self.view_over, True, True, 0)
        right.pack_start(lbox, True, True, 0)
        self.right = Sunken(right)
        self.right.connect('size-allocate', self._on_right_alloc)
        self.paned.pack2(self.right, True, False)
        self.view.connect('item-activated', lambda v, its: self.activate_items(its))
        self.view.connect('selection-changed', lambda v: self._on_selection())
        self.view.connect('context-menu', lambda v, ev, it: self._item_menu(ev, it))
        self.view.connect('rename-item', lambda v, it, new: self._rename(it, new))
        self.view.connect('drop-files', lambda v, uris, dest, act: self._drop(uris, dest, act))
        self.view.connect('back-forward', lambda v, d: self.go_back() if d < 0 else self.go_forward())
        self.view.connect('key-press-event', self._view_key)
        self._undo_sig = self.ops.connect('undo-changed', lambda o: self._ops_done())
        self.connect('destroy', lambda *a: self.ops.disconnect(self._undo_sig))

        self.status = StatusBar()
        root.pack_start(self.status, False, False, 0)

        self.connect('key-press-event', self._win_key)
        self.connect('size-allocate', self._on_win_alloc)
        self.paned.connect('button-press-event', lambda *a: setattr(self, '_tree_auto', False) or False)
        self.connect('delete-event', self._on_close)
        self.show_all()
        self.header.set_visible(False)
        self.folders_on = False
        self.set_folders(explore)
        self._apply_bars()
        self.navigate(uri)
        self.view.grab_focus()

    def _draw_rebar_edge(self, w, cr):
        # the rebar sits in an etched rectangle: grey/white columns on the right (the grips draw the left)
        a = w.get_allocation()
        D.etched_v(cr, a.width - 2, 0, a.height - 1)
        # each band's own etched frame laps over the lines above and below it by one pixel
        for band in (self.band_menu, self.band_tb, self.band_addr):
            if not band.get_visible():
                continue
            b = band.get_allocation()
            y = b.y - a.y
            D.fill(cr, 0, y - 1, 1, 1, D.SHADOW)
            if y + b.height + 2 < a.height:
                D.fill(cr, 1, y + b.height, 1, 1, D.HILIGHT)
                if band is self.band_menu:
                    D.fill(cr, self.throbber.get_allocation().x - a.x - 1, y + b.height, 1, 1, D.HILIGHT)
        return False

    # ------------------------------------------------------------------------------ menus
    def _mi(self, menu, label, cb=None, accel=None, help='', check=None, radio_group=None, sensitive=True,
            bold=False, icon=None):
        off = BY_POLICY.get(label)
        if off and P.on(off):                    # gpedit.msc: not in the menu
            return Gtk.MenuItem()
        if check is not None:
            mi = Gtk.CheckMenuItem.new_with_mnemonic(label)
            mi.set_active(check)
        elif radio_group is not None:
            mi = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(radio_group[0] if radio_group else None, label)
            radio_group.append(mi)
        elif icon is not None:
            mi = sendto.with_icon(label, icon)
        else:
            mi = Gtk.MenuItem.new_with_mnemonic(label)
        if bold:
            mi.get_child().set_markup_with_mnemonic('<b>%s</b>' % GLib.markup_escape_text(label))
        if cb:
            mi.connect('activate', lambda m: cb())
        if accel:
            key, mods = Gtk.accelerator_parse(accel)
            mi.add_accelerator('activate', self.accel, key, mods, Gtk.AccelFlags.VISIBLE)
        if help:
            mi.connect('select', lambda m: self.status.set_simple(help))
            mi.connect('deselect', lambda m: self.status.set_simple(None))
        mi.set_sensitive(sensitive)
        menu.append(mi)
        return mi

    def _sep(self, menu):
        if menu.get_children() and isinstance(menu.get_children()[-1], Gtk.SeparatorMenuItem):
            return                               # what stood between them is off
        menu.append(Gtk.SeparatorMenuItem())

    def _sub(self, menu, label, help=''):
        mi = Gtk.MenuItem.new_with_mnemonic(label)
        sub = Gtk.Menu()
        mi.set_submenu(sub)
        if help:
            mi.connect('select', lambda m: self.status.set_simple(help))
        menu.append(mi)
        return sub

    def _build_menubar(self):
        self._menus = []
        self._menus_pending = 0
        mb = Gtk.MenuBar()
        mb.set_pack_direction(Gtk.PackDirection.LTR)
        tops = []
        for title, builder in (('_File', self._fill_file), ('_Edit', self._fill_edit), ('_View', self._fill_view),
                               ('F_avorites', self._fill_favorites), ('_Tools', self._fill_tools),
                               ('Adva_nced', self._fill_advanced), ('_Briefcase', self._fill_briefcase), ('_Help', self._fill_help)):
            mi = Gtk.MenuItem.new_with_mnemonic(title)
            if builder == self._fill_advanced:      # only in folders that have one (navigate)
                self._adv_top = mi
                mi.set_no_show_all(True)
            if builder == self._fill_briefcase:     # only in a Briefcase
                self._brief_top = mi
                mi.set_no_show_all(True)
            if builder == self._fill_file and P.on('NoFileMenu'):
                mi.set_no_show_all(True)
            m = Gtk.Menu()
            m.set_accel_group(self.accel)
            mi.set_submenu(m)
            # menus are rebuilt each time they open (selection-dependent, like Explorer)
            mb.append(mi)
            m.append(Gtk.MenuItem(label=' '))   # placeholder; filled by _rebuild_menus()
            m.show_all()
            tops.append(mi)
            self._menus.append((m, builder))
        mb.connect('deactivate', lambda *a: self.status.set_simple(None))
        return mb

    def _refill(self, m, builder):
        for c in m.get_children():
            m.remove(c)
        builder(m)
        for i in (0, -1):                       # a line has nothing left to divide there when a policy took the rest
            c = m.get_children()
            if c and isinstance(c[i], Gtk.SeparatorMenuItem):
                m.remove(c[i])
        m.show_all()

    def menus_dirty(self):
        # menu contents depend on the selection/location (like Explorer's): rebuilt while closed,
        # coalesced in an idle (a GtkMenu shown before it is refilled keeps its old size)
        if not self._menus_pending:
            self._menus_pending = GLib.timeout_add(120, self._rebuild_menus)

    def _rebuild_menus(self):
        if any(m.get_mapped() for m, b in self._menus):
            return True     # a menu is open: try again later
        self._menus_pending = 0
        for m, b in self._menus:
            self._refill(m, b)
        return False

    @property
    def vf(self):
        """provider of the virtual shell folder shown (shellfolders.py), or None"""
        if self.uri not in ns.VFOLDERS:
            return None
        import shellfolders
        return shellfolders.get(self.uri)

    def _fill_advanced(self, m):
        if self.vf is not None:
            self.vf.fill_advanced(self, m)

    # ---- a window that shows a Briefcase, or a folder in one (briefcase.py, briefui.py)
    def _brief_rels(self, sel=None):
        import briefcase
        b = briefcase.Briefcase(self.brief)
        return [b.rel(it.path) for it in (self._acting() if sel is None else sel) if it.path]

    def _brief_update(self, rels=None, folder=None):
        import briefui
        briefui.update(self, folder or self.brief, rels)

    def _brief_split(self):
        import briefui
        briefui.split(self, self.brief, self._brief_rels())

    def _fill_briefcase(self, m):                       # shell32 menu 250, strings 4785-4787
        sel = [it for it in self._acting() if it.path] if self.brief else []
        self._mi(m, 'Update _All...', self._brief_update, help='Updates the entire Briefcase.')
        self._mi(m, '_Update Selection', lambda: self._brief_update(self._brief_rels()), help='Updates the selected items.', sensitive=bool(sel))
        self._sep(m)
        self._mi(m, '_Split from Original', self._brief_split, help='Splits the selected items.', sensitive=bool(sel))

    def _brief_look(self, folder=None):
        """the columns Status and Sync Copy In"""
        if self.brief and folder in (None, self.brief):
            self.brief_col.look(self.view.items)

    def _brief_show(self, found):
        for it in self.view.items:
            st, where = found.get(it.path, (None, None))
            if st is not None:
                it.extra['bstatus'], it.extra['bwhere'] = st, where
        if self.view.sort[0] in ('x:bstatus', 'x:bwhere'):
            self.view.resort(*self.view.sort)
        self.view.queue_draw()

    def _brief_enter(self, uri):
        import briefcase
        p = ns.path_of(uri) if uri.startswith('file:') else None
        self.brief = briefcase.home_of(p) if p else None
        self._brief_top.set_visible(bool(self.brief))
        if self.brief:
            import briefui
            self.brief_col = briefui.Column(p, self._brief_show)
            if self._brief_look not in briefui.watchers:
                briefui.watchers.append(self._brief_look)
                self.connect('destroy', lambda *_: self._brief_look in briefui.watchers and briefui.watchers.remove(self._brief_look))
                self.connect('notify::is-active', lambda *_: self.props.is_active and self._brief_look())      # something was changed meanwhile
            if briefcase.true_path(p) == self.brief:
                GLib.timeout_add(300, lambda h=self.brief: self.brief == h and self.get_mapped() and briefui.welcome(self, h) and False)

    def new_briefcase(self):
        if not self._is_fs():
            return
        import briefcase
        dest = ns.path_of(self.uri) if self.uri != ns.DESKTOP else ns.DESKDIR
        try:
            p = briefcase.create(dest)
        except briefcase.BriefError as e:
            import briefui
            briefui.say(self, e.number, *e.values, title=10262, icon='dialog-error')
            return
        ns.touched()
        self._expect([os.path.basename(p)])
        self._select_then_rename(Gio.File.new_for_path(p).get_uri())

    def _fill_file(self, m):
        sel = self._acting()
        if self.vf is not None:
            self.vf.fill_file(self, m, sel)
            self._sep(m)
            self._fill_file_tail(m)
            return
        if sel:
            self._mi(m, '_Open', lambda: self.activate_items(sel) if sel != [getattr(self, '_tree_it', None)] else
                     self.app.open_window(sel[0].location), help='Opens the selected items.', bold=True)
            if any(it.is_dir for it in sel):
                self._mi(m, 'E_xplore', lambda: self.app.open_window(sel[0].location, explore=True),
                         help='Explores the selected items.')
            it = sel[0]
            ct = it.info.get_content_type() if len(sel) == 1 and it.info and not it.is_dir and it.kind != 'launcher' and it.gfile is not None else None
            if ct and self._has_files():                                    # the same as in the item's own menu
                if ct.startswith(('text/', 'image/')) and not openlist.has_print(ct):
                    self._mi(m, '_Print', lambda: self.app.print_file(it))
                if ct.startswith('image/'):
                    self._mi(m, 'Set as _Wallpaper', lambda: self.app.set_wallpaper(it))
                self._windows_entries(m, sel)
                if not (it.path and dropping.PROGRAM.search(os.path.realpath(it.path))):
                    self._open_with_menu(m, it, ct, sel)
            if it.kind in ('file', 'launcher'):
                self._offline_entries(m, [x.uri for x in sel])
            if self.uri == ns.FOUND:
                self._mi(m, 'Open Containing _Folder', lambda: self._open_container(sel), help='Opens the folder that contains the item.')
            self._sep(m)
            self._fill_sendto(self._sub(m, 'Se_nd To', 'Sends the selected items to the specified place.'), sel)
            self._sep(m)
        elif self.uri != ns.FOUND:
            nm = self._sub(m, 'Ne_w', 'Contains commands for creating new items.')
            self._fill_new(nm)
            self._sep(m)
        can = self._can_modify(sel)
        self._mi(m, 'Create _Shortcut', self.create_shortcut, help='Creates shortcuts to the selected items.',
                 sensitive=bool(sel) and not self.uri.startswith('trash:') and sel[0].kind != 'virtual')
        self._mi(m, '_Delete', self.delete_selected, help='Deletes the selected items.', sensitive=can)
        self._mi(m, 'Rena_me', self.rename_selected, help='Renames the selected item.',
                 sensitive=len(sel) == 1 and (can or sel[0].kind == 'drive' and self._can_label(sel[0])))
        self._mi(m, 'P_roperties', self.properties, help='Displays the properties of the selected items.',
                 sensitive=bool(sel) or self.uri != ns.FOUND)
        self._sep(m)
        if self.uri == ns.FOUND and self.find is not None:
            self._mi(m, '_Save Search', self._save_search, sensitive=self.find.mode == 'files')
            self._sep(m)
        if self.uri and self.uri.startswith('trash:'):
            self._mi(m, 'Empty Recycle _Bin', lambda: self.ops.empty_trash(self),
                     help='Empties the Recycle Bin', sensitive=ns.trash_count() > 0)
            if sel:
                self._mi(m, 'R_estore', lambda: self.ops.restore(sel), help='Restores the selected items.')
            self._sep(m)
        self._fill_file_tail(m)

    def _fill_file_tail(self, m):
        # recent places (Win2K lists the parent folders of the current one)
        u = ns.parent_of(self.uri) if self.uri else None
        k = 0
        while u and k < 4:
            self._mi(m, ns.display_name(u), lambda u=u: self.navigate(u))
            u = ns.parent_of(u)
            k += 1
        if k:
            self._sep(m)
        self._mi(m, '_Work Offline', None, check=False, sensitive=False, help='Allows you to view Web pages without connecting to the Internet.')
        self._mi(m, '_Close', self.close, help='Closes the window.')

    def _fill_new(self, m, at=lambda cmd: cmd):
        ic = lambda n: Gio.ThemedIcon.new(n)
        self._mi(m, '_Folder', at(self.new_folder), help='Creates a new, empty folder.', icon=ic('folder'))
        self._mi(m, '_Shortcut', at(self.new_shortcut), help='Creates a new, empty shortcut.', icon='shortcut')
        self._sep(m)
        self._mi(m, 'Briefcase', at(self.new_briefcase), help='Creates a new, empty Briefcase.', icon=ic('paneless-briefcase'))
        self._mi(m, 'Bitmap Image', at(lambda: self._new_file('New Bitmap Image', '.bmp', _empty_bmp())),
                 help='Creates a new, empty Bitmap Image.', icon=ic('image-bmp'))
        self._mi(m, 'WordPad Document', at(lambda: self._new_file('New WordPad Document', '.rtf',
                                                                  b'{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Times New Roman;}}\\f0\\fs20 \\par}')),
                 help='Creates a new, empty WordPad Document.', icon=ic('application-rtf'))
        self._mi(m, 'Text Document', at(lambda: self._new_file('New Text Document', '.txt', b'')),
                 help='Creates a new, empty Text Document.', icon=ic('text-x-generic'))
        self._mi(m, 'Wave Sound', at(lambda: self._new_file('New Wave Sound', '.wav', _empty_wav())),
                 help='Creates a new, empty Wave Sound.', icon=ic('audio-x-wav'))
        for name, ext, path in openlist.new_items():
            self._mi(m, name.replace('_', '__'), at(lambda name=name, ext=ext, path=path: self._new_from(name, ext, path)),
                     help='Creates a new, empty %s.' % name, icon=Gio.content_type_get_icon(Gio.content_type_guess('x' + ext, None)[0]))

    def _new_from(self, name, ext, path):
        try:
            with open(path, 'rb') as f:
                data = f.read()
        except OSError:
            data = b''
        self._new_file('New ' + name, ext, data)

    def _fill_edit(self, m):
        sel = self._acting()
        undo = self.ops.undo
        self._mi(m, '_' + undo[0] if undo else '_Undo', lambda: self.ops.do_undo(self), '<Control>z',
                 help=undo[2] if undo else 'Undoes the previous file operation.', sensitive=bool(undo))
        self._sep(m)
        can = self._can_modify(sel)
        self._mi(m, 'Cu_t', self.cut, '<Control>x', help='Removes the selected items and copies them onto the Clipboard.',
                 sensitive=can)
        self._mi(m, '_Copy', self.copy, '<Control>c', help='Copies the selected items to the Clipboard. To put them in the new location, use the Paste command.',
                 sensitive=bool(sel) and self._has_files())
        self._mi(m, '_Paste', self.paste, '<Control>v', help='Inserts the items you have copied or cut into the selected location.',
                 sensitive=self._is_fs() and self.app.clip.has())
        self._mi(m, 'Paste _Shortcut', self.paste_shortcut, help='Creates shortcuts to the items you have copied or cut.',
                 sensitive=self._is_fs() and self.app.clip.has(True))
        self._sep(m)
        self._mi(m, 'Copy To _Folder...', self.copy_to, help='Copies the selected items to another location.',
                 sensitive=bool(sel) and self._has_files())
        self._mi(m, 'Mo_ve To Folder...', self.move_to, help='Moves the selected items to another location.',
                 sensitive=can)
        self._sep(m)
        self._mi(m, 'Select _All', self.select_all, '<Control>a', help='Selects all items in the window.')
        self._mi(m, '_Invert Selection', self.view.invert_selection,
                 help='Reverses which items are selected and which are not.')

    def _fill_bars(self, tb):
        self._mi(tb, '_Standard Buttons', lambda: self._toggle_bar('tb'), check=self.app.bars['tb'],
                 help='Shows or hides the Standard Buttons toolbar.')
        self._mi(tb, '_Address Bar', lambda: self._toggle_bar('addr'), check=self.app.bars['addr'],
                 help='Shows or hides the Address bar.')
        self._mi(tb, '_Links', None, check=False, help='Shows or hides the Links bar.', sensitive=False)
        self._mi(tb, '_Radio', None, check=False, help='Shows or hides the Radio toolbar.', sensitive=False)
        self._sep(tb)
        self._mi(tb, '_Customize...', lambda: tbcust.customize(self), help='Customizes the toolbar.')

    def _fill_view(self, m):
        self._fill_bars(self._sub(m, '_Toolbars', 'Shows or hides toolbars.'))
        self._mi(m, 'Status _Bar', lambda: self._toggle_bar('status'), check=self.app.bars['status'],
                 help='Shows or hides the status bar.')
        eb = self._sub(m, '_Explorer Bar', 'Shows or hides an Explorer bar.')
        self._mi(eb, '_Search', lambda: self.set_search(not self.find_on), '<Control>e', check=self.find_on,
                 help='Shows the Search bar.')
        self._mi(eb, '_Favorites', lambda: self.set_favorites(not self.fav_on), '<Control>i', check=self.fav_on,
                 help='Shows the Favorites bar.')
        self._mi(eb, '_History', self._history_bar, '<Control>h', check=self.hist_on, help='Shows the History bar.')
        self._mi(eb, 'F_olders', lambda: self.set_folders(not self.folders_on), check=self.folders_on,
                 help='Shows the Folders bar.')
        self._sep(eb)
        self._mi(eb, '_Tip of the Day', None, check=False, sensitive=False)
        self._sep(m)
        grp = []
        for label, mode, hlp in (('Lar_ge Icons', LARGE, 'Displays items by using large icons.'),
                                 ('S_mall Icons', SMALL, 'Displays items by using small icons.'),
                                 ('_List', LIST, 'Displays items in a list.'),
                                 ('_Details', DETAILS, 'Displays information about each item in the window.'),
                                 ('T_humbnails', THUMBS, 'Displays items by using thumbnail view.')):
            mi = self._mi(m, label, None, radio_group=grp, help=hlp)
            mi.set_active(self.view.mode == mode)
            mi.connect('toggled', lambda w, md=mode: w.get_active() and self.set_mode(md))
        self._sep(m)
        ar = self._sub(m, 'Arrange _Icons', 'Contains commands for arranging items in the window.')
        self._fill_arrange(ar)
        self._mi(m, 'Line _Up Icons', self._line_up, sensitive=self.view.mode in places.ROWS, help='Arranges icons in a grid.')
        self._sep(m)
        if self.vf is not None and self.vf.has_view:
            self.vf.fill_view(self, m)
            self._sep(m)
        self._mi(m, 'Choose Colum_ns...', lambda: columns.ColumnSettings(self.view), sensitive=self.view.mode == DETAILS,
                 help='Configures the columns displayed in the list.')
        self._mi(m, '_Customize This Folder...', self._customize, sensitive=self._can_customize(), help='Customizes the selected folder.')
        gt = self._sub(m, 'G_o To', 'Contains commands for going to different pages and folders.')
        self._mi(gt, '_Back', self.go_back, '<Alt>Left', help='Goes to the previous page.', sensitive=bool(self.back))
        self._mi(gt, '_Forward', self.go_forward, '<Alt>Right', help='Goes to the next page.', sensitive=bool(self.fwd))
        self._mi(gt, '_Up One Level', self.go_up, help='Goes up one level.', sensitive=bool(ns.parent_of(self.uri or ns.DESKTOP)))
        self._sep(gt)
        self._mi(gt, '_Home Page', lambda: self.app.run_cmd(['exo-open', '--launch', 'WebBrowser']), '<Alt>Home', help='Goes to your home page.')
        self._mi(gt, '_My Computer', lambda: self.navigate(ns.MYCOMPUTER), help='Goes to My Computer.')
        self._sep(m)
        self._mi(m, '_Refresh', lambda: self.refresh(keep=True), 'F5', help='Refreshes the contents of the current page.')

    def _arrange(self, key):
        self.view.rows_again()
        self.view.resort(key, True)
        self._save_view_state()

    def _auto_arrange(self):
        self.view.set_auto(not self.view.auto)
        self._save_view_state()
        self.menus_dirty()

    def _line_up(self):
        self.view.line_up()
        self._save_view_state()

    def _fill_arrange(self, m):
        for label, key in self.vf.arrange if self.vf is not None else (
                ('by _Name', 'name'), ('by _Type', 'type'), ('by Si_ze', 'size'), ('by _Date', 'mtime')):
            self._mi(m, label, lambda k=key: self._arrange(k), help={                      # shell32 4656-4659
                'name': 'Sorts items alphabetically by name.', 'type': 'Sorts items by type.', 'size': 'Sorts items by size, from smallest to largest.',
                'mtime': 'Sorts items by date, from oldest to most recent.'}.get(key, 'Sorts items %s.' % label.replace('_', '')))
        self._sep(m)
        self._mi(m, '_Auto Arrange', self._auto_arrange, check=self.view.auto, sensitive=self.view.mode in places.ROWS,
                 help='Arranges the icons automatically.')

    def _fill_favorites(self, m):
        self._mi(m, '_Add to Favorites...', self._add_favorite, help='Adds the current page to your Favorites list.')
        self._mi(m, '_Organize Favorites...', lambda: self._ensure_favorites() and
                 self.app.run_cmd(['paneless-cpl2', 'organizefavorites']), help='Opens the Favorites folder.')
        self._sep(m)
        if os.path.isdir(ns.FAVORITES):
            try:
                ents = sorted(os.listdir(ns.FAVORITES), key=str.casefold)
            except OSError:
                ents = []
            for e in ents:
                p = os.path.join(ns.FAVORITES, e)
                if e.startswith('.'):
                    continue
                if os.path.isdir(p):
                    self._mi(m, e, lambda p=p: self.navigate(Gio.File.new_for_path(p).get_uri()))
                else:
                    name = e[:-8] if e.endswith('.desktop') else e
                    self._mi(m, name, lambda p=p: self._open_favorite(p))
        else:
            self._mi(m, '(Empty)', None, sensitive=False)

    def _fill_tools(self, m):
        self._mi(m, '_Map Network Drive...', self._map_drive, help='Connects to a network drive.')
        self._mi(m, '_Disconnect Network Drive...', lambda: self.app.run_cmd(['paneless-cpl2', 'disconnectdrive']),
                 help='Disconnects from a network drive.')
        self._mi(m, '_Synchronize...', lambda: self.app.run_cmd(['paneless-cpl2', 'sync']), help='Updates all offline content.')
        self._sep(m)
        self._mi(m, 'Folder _Options...', self._folder_options, help='Enables you to change settings.')

    def _fill_help(self, m):
        self._mi(m, '_Help Topics', lambda: self.app.run_cmd(['paneless-help']) if GLib.find_program_in_path('paneless-help')
                 else None, help='Opens Help.')
        self._sep(m)
        self._mi(m, 'Is this copy of Windows _legal?', None, help='Provides information about this copy of Windows.',
                 sensitive=False)
        self._sep(m)
        self._mi(m, '_About Windows', lambda: self.app.run_cmd(['winver']), help='Displays program information, version number and copyright.')

    # ------------------------------------------------------------------------------ toolbar
    def _build_toolbar(self, box):
        """the buttons that were chosen in Customize Toolbar (tbcust.py)"""
        self.tb = tbcust.build(self, box)
        for k, f in (('back', lambda b, ev: self._history_menu(b, ev, self.back, -1)), ('fwd', lambda b, ev: self._history_menu(b, ev, self.fwd, 1)),
                     ('views', self._views_menu)):
            if k in self.tb:
                self.tb[k].connect('dropdown', f)

    def rebuild_toolbar(self):
        for w in self.band_tb.get_children()[2:]:               # the grip and its space stay
            w.destroy()
        self._build_toolbar(self.band_tb)
        self._update_tb()

    def _home(self):
        import paneless_webdesk
        self.app.run_cmd(['xdg-open', paneless_webdesk.home_page()])

    def _full_screen(self):
        self._fs = not getattr(self, '_fs', False)
        (self.fullscreen if self._fs else self.unfullscreen)()

    def _bars_menu(self, _w, ev):
        """the right button on the bars: the same menu as View > Toolbars"""
        x, y = self.rebar.translate_coordinates(self, 0, 0)
        ox, oy = self.get_window().get_origin()[1:]
        if ev.button != 3 or not oy + y + self.band_menu.get_allocated_height() < ev.y_root < oy + y + self.rebar.get_allocated_height():
            return False
        m = Gtk.Menu()
        self._fill_bars(m)
        m.show_all()
        m.attach_to_widget(self, None)
        m.popup_at_pointer(ev)
        return True

    def _views_menu(self, b, ev):
        m = Gtk.Menu()
        grp = []
        for label, mode in (('Lar_ge Icons', LARGE), ('S_mall Icons', SMALL), ('_List', LIST), ('_Details', DETAILS),
                            ('T_humbnails', THUMBS)):
            mi = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(grp[0] if grp else None, label)
            grp.append(mi)
            mi.set_active(self.view.mode == mode)
            mi.connect('toggled', lambda w, md=mode: w.get_active() and self.set_mode(md))
            m.append(mi)
        m.show_all()
        m.attach_to_widget(b, None)
        popup_at(m, b, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, ev)

    def _history_menu(self, b, ev, stack, direction):
        m = Gtk.Menu()
        for k, u in enumerate(reversed(stack[-9:])):
            mi = Gtk.MenuItem(label=ns.display_name(u))
            mi.connect('activate', lambda w, n=k + 1: self._jump(direction, n))
            m.append(mi)
        if not stack:
            return
        m.show_all()
        m.attach_to_widget(b, None)
        popup_at(m, b, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, ev)

    def _jump(self, direction, n):
        for _ in range(n):
            if direction < 0:
                if not self.back:
                    break
                self.fwd.append(self.uri)
                self.uri_target = self.back.pop()
            else:
                if not self.fwd:
                    break
                self.back.append(self.uri)
                self.uri_target = self.fwd.pop()
            self.uri = self.uri_target
        self.navigate(self.uri, record=False)

    def _update_tb(self):
        if not hasattr(self, 'tb'):
            return
        self.menus_dirty()
        sel = self.view.selected()
        can = self._can_modify(sel)
        for k, on in (('back', self.back), ('fwd', self.fwd), ('up', self.uri and ns.parent_of(self.uri)), ('moveto', can), ('copyto', sel and self._has_files()),
                      ('delete', self.vf.can_delete(sel) if self.vf is not None else can), ('undo', True), ('stop', False), ('cut', can),
                      ('copy', sel and self._has_files()), ('paste', self._is_fs() and self.app.clip.has()), ('props', True)):
            if k in self.tb:
                self.tb[k].set_sensitive_(bool(on))
        for k, on in (('folders', self.folders_on), ('history', self.hist_on), ('search', self.find_on), ('favorites', self.fav_on)):
            if k in self.tb:
                self.tb[k].set_checked(on)

    # ------------------------------------------------------------------------------ bars / panes
    def _apply_bars(self):
        b = self.app.bars
        self.band_tb.set_visible(b['tb'])
        self.sep_tb.set_visible(b['tb'])
        self.band_addr.set_visible(b['addr'])
        self.sep_addr.set_visible(b['addr'])
        self.status.set_visible(b['status'])

    def _toggle_bar(self, k):
        self.app.bars[k] = not self.app.bars[k]
        self.app.save_bars()
        for w in self.app.get_windows():
            if isinstance(w, ExplorerWindow):
                w._apply_bars()

    def set_folders(self, on):
        if on == getattr(self, 'folders_on', None) and self.paned.get_child1() is not None:
            return
        if on:
            self.set_history(False)          # one Explorer bar at a time
            self.set_favorites(False)
            self.set_search(False)
        self.folders_on = on
        if on:
            if self.paned.get_child1() is None:
                self._pack_bar(self.bar)
            self.bar.show_all()
            if self.uri:
                self.tree.select_uri(self.uri)
        else:
            if self.paned.get_child1() is not None:
                self.paned.remove(self.bar)
        self._update_tb()
        self._update_webview_visibility()

    def _pack_bar(self, bar, width=0):
        self.paned.pack1(bar, False, False)
        # measured on wh-win2000_03.png: Folders bar 196 of a 672 px client (0.29)
        ww = self.get_allocated_width() if self.get_allocated_width() > 100 else self.get_default_size()[0]
        self.paned.set_position(width or max(150, int(ww * 0.29)))      # the Search bar has a width of its own
        self._tree_auto = not width

    def set_history(self, on):
        if on == self.hist_on:
            return
        if on:
            self.set_folders(False)
            self.set_favorites(False)
            self.set_search(False)
            if self.hist_bar is None:
                from history import HistoryBar
                self.hist_bar = FaceBox(orientation=Gtk.Orientation.VERTICAL)
                self.hist_bar.pack_start(PaneHeader('History', lambda: self.set_history(False)), False, False, 0)
                self.hist = HistoryBar(Sunken)
                self.hist.tree.connect('open-item', lambda t, u: self._open_visited(u))
                self.hist_bar.pack_start(self.hist, True, True, 0)
                self.hist_bar.set_size_request(150, -1)
                self.hist_bar.show_all()
            self.hist_on = True
            self._pack_bar(self.hist_bar)
            self.hist.opened()
        else:
            self.hist_on = False
            self.paned.remove(self.hist_bar)
        self._update_tb()
        self._update_webview_visibility()
        self.menus_dirty()

    fav_on, fav_bar = False, None

    def set_favorites(self, on):
        if on == self.fav_on or on and not self._ensure_favorites():
            return
        if on:
            self.set_folders(False)
            self.set_history(False)
            self.set_search(False)
            if self.fav_bar is None:
                from favbar import FavoritesBar
                self.fav_bar = FaceBox(orientation=Gtk.Orientation.VERTICAL)
                self.fav_bar.pack_start(PaneHeader('Favorites', lambda: self.set_favorites(False)), False, False, 0)
                self.fav = FavoritesBar(Sunken, self._add_favorite, lambda: self.app.run_cmd(['paneless-cpl2', 'organizefavorites']))
                self.fav.tree.connect('open-item', lambda t, p: self._open_favorite(p))
                self.fav_bar.pack_start(self.fav, True, True, 0)
                self.fav_bar.set_size_request(150, -1)
                self.fav_bar.show_all()
            self.fav_on = True
            self._pack_bar(self.fav_bar)
            self.fav.opened()
        else:
            self.fav_on = False
            self.paned.remove(self.fav_bar)
        self._update_tb()
        self._update_webview_visibility()
        self.menus_dirty()

    def _open_visited(self, uri):
        if not uri.startswith('file:'):
            self.app.open_uri_external(uri)
            return
        gf = Gio.File.new_for_uri(uri)
        if gf.query_file_type(Gio.FileQueryInfoFlags.NONE, None) == Gio.FileType.DIRECTORY:
            self.navigate(uri)
        else:
            self.app.launch_file(gf, self)

    def _on_win_alloc(self, w, alloc):
        # keep the Folders bar at its default proportion until the user drags the splitter
        if getattr(self, '_tree_auto', False) and (self.folders_on or self.hist_on or self.fav_on or self.find_on) and alloc.width > 100:
            pos = max(150, int(alloc.width * 0.29))
            if self.paned.get_position() != pos:
                GLib.idle_add(lambda: self.paned.set_position(pos) or False)

    def _on_right_alloc(self, w, alloc):
        # resizing inside size-allocate is ignored by GTK: defer
        if getattr(self, '_wv_w', None) != alloc.width:
            self._wv_w = alloc.width
            GLib.idle_add(lambda: self._update_webview_visibility(alloc.width) or False)

    def _update_webview_visibility(self, width=None):
        if width is None:
            width = self.right.get_allocated_width()
        if width <= 1:
            return
        avail = width - 4
        found = self.uri == ns.FOUND
        if found or getattr(self, 'banner', None) is not None:
            self._find_banner().set_visible(found and self.app.webview_on)
        show = avail >= 400 and self.app.webview_on and not found
        # measured: My Computer 191 of 540 (refs/gbg-filemanager.png), a folder 168 of 464 (wh-win2000_03.png),
        # Control Panel 200 of 595 and Recycle Bin 200 of 725 (gbg-trashcan.png): 30 % + 29, never more than 200
        pw = max(120, min(200, int(avail * 0.3) + 29))
        if self.uri in ns.VFOLDERS:
            pw = 200        # refs/reskit-ncpa-folder.gif and wh_win2000_fax.png: 200 at 500 and 466 px
        if show:
            if not self.wv_sw.get_visible() or self.wv_sw.get_size_request()[0] != pw:
                self.wv_sw.set_size_request(pw, -1)
                self.wv_sw.show_all()
        elif self.wv_sw.get_visible():
            self.wv_sw.hide()

    # ------------------------------------------------------------------------------ navigation
    def navigate(self, uri, record=True, from_tree=False, keep=False):
        uri = ns.norm_uri(uri)
        if uri.startswith('drive:'):
            for letter, name, root, icon, kind, obj in ns.DRIVES.list():
                if 'drive:' + letter == uri:
                    if root is not None:
                        uri = root.get_uri()
                    else:
                        from model import Item as _It
                        from model import gicon_named
                        self._mount_and_open(_It(uri, name, None, is_dir=True, kind='drive', extra={'obj': obj},
                                                 gicon=gicon_named(icon)))
                        return
            if uri.startswith('drive:'):
                msgbox(self, ns.display_name(self.uri), "Cannot find '%s:\\'. Make sure the path or Internet address is "
                       "correct." % uri[6:], 'dialog-error')
                return
        if uri == 'shell:search':
            return self._search()
        uri = ns.vfolder_at(uri)
        if uri != self.uri and ns.closed(uri):
            P.refuse('', self)
            return
        if self.uri == uri and not keep:
            return
        if uri in ns.VFOLDERS and not self.app.virtual_ready(uri):
            return
        if record and self.uri and self.uri != uri:
            self.back.append(self.uri)
            self.fwd = []
            del self.back[:-50]
        self._save_view_state()
        self.uri = uri
        self.view.folder_uri = uri
        title = ns.display_name(uri)
        if self.app.opt_full_path_title and ns.path_of(uri):
            title = ns.win_path(uri, full=True)
        self.set_title(title)
        self.set_icon_name(ns.location_icon(uri))    # Win2K: the caption icon is the folder's icon
        self.address.full = self.app.opt_full_path_address
        self.view.single_click = self.app.opt_single_click
        self.view.show_infotips = self.app.opt_infotips
        self.view.underline_always = self.app.opt_underline_always
        self.address.set_location(uri)
        mode = self.app.mode_for(uri)
        kind = 'trash' if uri.startswith('trash:') else (
            uri if uri in (ns.MYCOMPUTER, ns.CONTROLPANEL, ns.FOUND) or uri in ns.VFOLDERS else None)
        self._adv_top.set_visible(self.vf is not None and bool(self.vf.advanced))
        self._brief_enter(uri)
        kind = 'briefcase' if self.brief else kind
        self.view.set_columns(default_columns(kind))
        st = self.conf.get(uri) if self.app.opt_remember_views else None
        st = st if isinstance(st, dict) else {}
        if uri == ns.FOUND:
            self._find_columns()
        if len(self.view.columns) > 2:                       # not the two of Search for Computers
            columns.restore(self.view, st.get('cols'))
        sort = st.get('sort')
        ok = isinstance(sort, list) and len(sort) == 2 and sort[0] in self.view.column_order
        self.view.sort = (sort[0], bool(sort[1])) if ok else ('name', True)
        self.view.places_restore(st)
        self.view.mode = mode
        self.header.set_visible(mode == DETAILS)
        self.view.set_cut(self.app.clip.cut_uris)
        self.tree.cut = self.app.clip.cut_uris
        self._load_look()
        self.view.set_items([])
        self._replace = False
        self._refresh_keep = None
        self.model.show_hidden, self.model.hide_protected = self.app.show_hidden, self.app.opt_hide_protected
        self.model.load(uri)
        if self.folders_on and not from_tree:
            self.tree.select_uri(uri)
        self._update_tb()
        self._update_pane()
        self._update_status()
        self._update_webview_visibility()

    def apply_options(self):
        """Folder Options changed (reload-options): re-apply everything that depends on them."""
        if not self.uri:
            return
        title = ns.display_name(self.uri)
        if self.app.opt_full_path_title and ns.path_of(self.uri):
            title = ns.win_path(self.uri, full=True)
        self.set_title(title)
        self.address.full = self.app.opt_full_path_address
        self.address.set_location(self.uri)
        self.view.single_click = self.app.opt_single_click
        self.view.show_infotips = self.app.opt_infotips
        self.view.underline_always = self.app.opt_underline_always
        mode = self.app.mode_for(self.uri)
        if mode != self.view.mode:
            self.view.set_mode(mode)
            self.header.set_visible(mode == DETAILS)
        self.model.show_hidden, self.model.hide_protected = self.app.show_hidden, self.app.opt_hide_protected
        self.refresh(keep=True)
        self._update_webview_visibility()
        self._update_pane()
        self._update_tb()
        self._update_status()

    def _load_look(self):
        """View > Customize This Folder: what the folder's own desktop.ini says"""
        p = ns.path_of(self.uri) if self.uri and self.vf is None else None
        look = folderlook.read(p) if p and self.uri != ns.CONTROLPANEL else {}
        self.view.look = {'surface': folderlook.surface(look['image']) if look.get('image') else None, 'comment': look.get('comment', ''),
                          **{k: tuple(v / 255 for v in look[k]) if look.get(k) else None for k in ('text', 'back')}}

    def _can_customize(self):
        p = ns.path_of(self.uri) if self.uri and self.vf is None and self.uri not in (ns.CONTROLPANEL, ns.DESKTOP) else None
        return bool(p and os.access(p, os.W_OK) and os.path.exists('/usr/lib/paneless/cpl2/foldercust.py'))

    def _customize(self):
        self.app.run_cmd(['paneless-cpl2', 'customize', ns.path_of(self.uri)])

    def refresh(self, keep=True):
        self._load_look()
        sel = [it.uri for it in self.view.selected()]
        self._refresh_keep = sel
        v = self.view
        self._refresh_focus = (v.items[v.focus].uri, v.focus) if 0 <= v.focus < len(v.items) else (None, 0)
        self._replace = True        # first batch of the reload replaces the current items
        self.view_state = (self.view.get_vadjustment().get_value(),)
        self.model.load(self.uri)
        if self.folders_on and self.vf is None:
            self.tree.refresh()

    def go_back(self):
        if self.back:
            self.fwd.append(self.uri)
            u = self.back.pop()
            self.navigate(u, record=False)

    def go_forward(self):
        if self.fwd:
            self.back.append(self.uri)
            u = self.fwd.pop()
            self.navigate(u, record=False)

    def go_up(self):
        p = ns.parent_of(self.uri)
        if p:
            child = self.uri
            self.navigate(p)
            self._pending_select = child

    def _on_go_text(self, ab, text):
        if self.uri and text == self.address.shown:          # Enter on the address as it stands
            self.refresh()
            return
        u = ns.vfolder_named(text) or ns.parse_address(text)
        if u is None:
            m = _re.match(r'^\s*([A-Za-z]):\\?\s*$', text)      # a stick that has not been opened yet
            if m and any(d[0] == m.group(1).upper() for d in ns.DRIVES.list()):
                self.navigate('drive:' + m.group(1).upper())
                return
            # maybe a web address or a program, like Win2K's Address bar
            if '.' in text and ' ' not in text.strip():
                self.app.open_uri_external(text if '://' in text else 'http://' + text.strip())
                return
            msgbox(self, ns.display_name(self.uri), "Cannot find '%s'. Make sure the path or Internet address is "
                   "correct." % text, 'dialog-error')
            return
        gf = ns.gfile_for(u)
        if gf is not None and u.startswith('file:'):
            try:
                info = gf.query_info('standard::type', 0, None)
                if info.get_file_type() != Gio.FileType.DIRECTORY:
                    self.app.launch_file(gf, self)
                    return
            except GLib.Error:
                msgbox(self, ns.display_name(self.uri), "Cannot find '%s'. Make sure the path or Internet address "
                       "is correct." % text, 'dialog-error')
                return
        self.navigate(u)
        self.view.grab_focus()

    # ------------------------------------------------------------------------------ model events
    def _on_loading(self, m, busy):
        self.loading = busy
        if busy:
            self.throbber.start()
            self.get_window() and self.get_window().set_cursor(
                Gdk.Cursor.new_from_name(self.get_display(), 'progress'))
        else:
            self.throbber.stop()
            self.get_window() and self.get_window().set_cursor(None)
            keep = getattr(self, '_refresh_keep', None)
            if keep is not None:
                self._refresh_keep = None
                if {it.uri for it in self.view.selected()} == getattr(self, '_reselected', None):        # nobody chose anything else meanwhile
                    self._reselect(keep, True)
            loaded = not getattr(self, '_replace', False)
            if getattr(self, '_replace', False):     # reload found nothing
                self._replace = False
                self.view.set_items([])
            if loaded:
                self.view.places_loaded()
            self._brief_look()
            if self._pending_select:
                if self.view.select_uri(ns.norm_uri(self._pending_select)):
                    pass
                self._pending_select = None
            if getattr(self, '_pending_rename', None):        # a new folder or file: its name is asked for at once
                u, self._pending_rename = ns.netpath.back(self._pending_rename), None
                it = next((x for x in self.view.items if x.uri == u), None)
                if it is not None:
                    self.view.select_uri(u)
                    self.view.begin_edit(it)
            self._update_status()
            self._update_pane()
            if (self.uri or '').startswith('smb:'):
                ns.netpath.policy(self.uri)              # asked for in the background: the menus need it
                GLib.idle_add(self._ask_share)

    def _reselect(self, keep, end=False):
        """after a reload the same items are selected and the keyboard stands where it stood; was that item deleted, on the one that took its place"""
        v = self.view
        v.sel = {i for i, it in enumerate(v.items) if it.uri in keep}
        u, at = getattr(self, '_refresh_focus', None) or (None, 0)
        i = next((i for i, it in enumerate(v.items) if it.uri == u), None)
        if i is None and v.items and (end or v.sel):
            i = min(v.sel) if v.sel else min(at, len(v.items) - 1)
        if i is not None:
            v.focus = v.anchor = i
        self._reselected = {it.uri for it in v.selected()}
        v.queue_draw()

    def _on_items(self, m, batch):
        keep = getattr(self, '_refresh_keep', None)
        replace = getattr(self, '_replace', False)
        self._replace = False
        if keep is not None and (replace or not self.view.items):
            self.view.set_items(batch, keep=False)
            self._reselect(keep)
            vs = getattr(self, 'view_state', None)
            if vs:
                GLib.idle_add(lambda: self.view.get_vadjustment().set_value(vs[0]) or False)
        elif not self.view.items:
            self.view.set_items(batch)
        else:
            self.view.add_items(batch)
        if keep is not None and len(m.items) == len(self.view.items) and m.items is not None:
            pass
        self._update_status()

    def _gone(self):
        """the open folder was deleted or moved: show the nearest one that is left"""
        p = ns.path_of(self.uri) if self.uri else None
        if not p or os.path.exists(ns.wine_redirect(p)):
            return False
        self._replace = False
        while not os.path.isdir(p):
            p = os.path.dirname(p)
        self.navigate(Gio.File.new_for_path(p).get_uri(), record=False)
        return True

    def _connect(self, uri):
        """\\\\server\\share or a web folder that is not connected yet: connect, asking for a name and password when the server wants
        them. None = connected, False = nothing to connect, else what went wrong ('' = Cancel)."""
        if uri.split(':')[0] not in ('smb', 'sftp', 'ftp', 'ftps', 'dav', 'davs', 'nfs', 'afp'):
            return False
        if ns.netpath.path_of(uri):              # offline files stand in for the server
            return False
        try:
            Gio.File.new_for_uri(uri).find_enclosing_mount(None)
            return False
        except GLib.Error:
            pass
        try:
            pages.load()
            import netdrive
        except Exception as e:
            print('paneless-explorer: connect: %s' % e, file=sys.stderr, flush=True)
            return False
        real = netdrive.by_name(uri)
        no = netdrive.mount(self, real, title=ns.win_path(uri))
        if no is None and real != uri:
            self.uri = real
        return no

    # ---- Offline Files (netpath.py, usr/lib/paneless/offline)
    def _offline_entries(self, m, uris, helps=False):
        """Make Available Offline (with its check mark) and Synchronize: only for what lies in a network folder (cscui 38-41)"""
        np = ns.netpath
        uris = [np.back(u) for u in uris if u]
        if not uris or not np.enabled() or any(not (np.split(u) or ('', ''))[1] for u in uris) or \
                np.policy(uris[0]) == 3 and not any(np.cached(u) for u in uris):
            return
        on = [np.pinned(u) for u in uris]
        self._sep(m)
        if not P.on('NoMakeAvailableOffline'):
            self._mi(m, 'Make A_vailable Offline', lambda: np.call('Toggle', uris), check=all(on), help='Guarantee that this item will be available offline.')
        if any(on) or any(os.path.lexists((np.cached(u) or ('', '', '/nonexistent'))[2]) for u in uris):
            self._mi(m, 'S_ynchronize', lambda: np.call('Synchronize', uris), help='Synchronize the selected items now.')

    def _ask_share(self):
        """the folder is shown from the offline files although its server is there: it wants a password. Asked once, as the folder is opened"""
        s, _rel = ns.netpath.share_of(self.uri) if (self.uri or '').startswith('smb:') else (None, None)
        if s is None or s['online'] or not s.get('reach') or s['id'] in self.app.asked_shares:
            return False
        self.app.asked_shares.add(s['id'])
        pages.load()
        import netdrive
        no = netdrive.mount(self, 'smb://%s/%s' % (s['server'], GLib.uri_escape_string(s['share'], None, True)), title=ns.win_path(self.uri))
        if no:
            msgbox(self, ns.win_path(self.uri), '%s is not accessible.\n\n%s' % (ns.win_path(self.uri), no), 'dialog-error')
        return False

    def _on_error(self, m, msg):
        self.throbber.stop()
        if getattr(self, '_replace', False) and self._gone():
            return
        loc = ns.win_path(self.uri)
        no = self._connect(self.uri)
        if no is None:                               # connected now
            self.refresh(keep=False)
            return
        if no is not False:
            if no:
                msgbox(self, loc, '%s is not accessible.\n\n%s' % (loc, no), 'dialog-error')
            if self.back:                            # '' = Cancel in the password question
                self.navigate(self.back.pop(), record=False)
            return
        if 'ermission' in msg or 'denied' in msg:
            msg = 'Access is denied.'
        elif not self.uri.startswith('file:') and _re.search(r'not mounted|such file|cannot find|ailed to mount', msg):
            msg = 'The network path was not found.'
        else:                                        # "Error opening directory '/mnt/x': reason": only the reason
            msg = _re.sub(r"^[^'“‘]*['“‘].*?['”’]: ", '', msg)
            if _re.search(r'such file|cannot find', msg):
                p = ns.path_of(self.uri) or ''
                root = ns.DRIVES.for_path(p)[1] if p.startswith(('/run/media/', '/media/')) else '/'
                msg = 'The system cannot find the path specified.' if root == '/' or os.path.ismount(root) else 'The device is not ready.'
        msgbox(self, loc, '%s is not accessible.\n\n%s' % (loc, msg),
               'dialog-error')
        if self.back:
            u = self.back.pop()
            self.navigate(u, record=False)

    def _on_virtual_failed(self, m, uri, err):
        """a virtual folder could not be read: use its stand-alone window instead"""
        print('paneless-explorer: %s: %s' % (uri, err), file=sys.stderr, flush=True)
        self.throbber.stop()
        self.get_window() and self.get_window().set_cursor(None)
        if self.view.items:
            self._replace = False       # only a refresh failed: keep what is shown
            return
        self.app.virtual_fallback(uri)
        if self.back:
            self.navigate(self.back.pop(), record=False)
        else:
            GLib.idle_add(lambda: self.destroy() or False)

    def trash_changed(self):
        """the Recycle Bin became empty or full: caption, Address bar, tree and items follow"""
        self.tree.refresh_trash()
        if self.uri == ns.TRASH:
            self.set_icon_name(ns.location_icon(ns.TRASH))
            self.address.iconw.queue_draw()
            self._update_pane()
        elif self.uri == ns.DESKTOP:
            self.model._schedule_refresh()

    # ------------------------------------------------------------------------------ status bar + pane
    def _is_fs(self):
        return bool(self.uri) and (self.uri.startswith('file:') or self.uri == ns.DESKTOP or self.uri.split(':', 1)[0] in ns.SERVERS) and \
            self.uri not in (ns.CONTROLPANEL,)

    def _has_files(self):
        """what is shown can be copied: the files of a folder, or those that were found"""
        return self._is_fs() or self.uri == ns.FOUND

    def _can_modify(self, sel):
        return bool(sel) and not (self.uri == ns.FOUND and any(it.path is None for it in sel)) and all(it.kind in ('file', 'launcher', 'trashitem') for it in sel) and \
            self.uri != ns.CONTROLPANEL and not any(it.is_dir and ns.fixed_place(it.gfile) for it in sel)      # a share: grey, as in Windows

    def _update_status(self):
        sel = self.view.selected()
        items = self.view.items
        uri = self.uri or ''
        if self.vf is not None:
            self.status.set('', '', '')     # one-part status bar, like Control Panel (refs/wh_win2000_fax.png)
            self.status.set_fixed_simple(self.vf.status(self, sel, items))
            return
        if sel:
            if len(sel) == 1 and (sel[0].kind == 'launcher' or sel[0].link) and V.info_tip(sel[0]):       # the pop-up description, as defview does it
                text = V.info_tip(sel[0])
            elif len(sel) == 1 and not sel[0].is_dir and sel[0].size >= 0 and uri != ns.NETWORK:
                text = 'Type: %s Size: %s' % (sel[0].tname, ns.fmt_bytes(sel[0].size))
            elif len(sel) == 1 and sel[0].kind == 'drive':
                it = sel[0]
                text = ('Free Space: %s, Capacity: %s' % (ns.fmt_bytes(it.extra['free']), ns.fmt_bytes(it.extra['total']))
                        if it.extra.get('total') else '1 object(s) selected')
            else:
                text = '%d object(s) selected' % len(sel)
            size = sum(it.size for it in sel if not it.is_dir and it.size > 0)
            stext = ns.fmt_bytes(size) if any(not it.is_dir for it in sel) and uri not in (ns.NETWORK, ns.CONTROLPANEL) else ''
        else:
            text = '%d object(s)' % len(items) if uri != ns.FOUND else self._find_status()
            if self.model.hidden_count and uri != ns.ADMIN_URI:
                text += ' (plus %d hidden)' % self.model.hidden_count
            p = ns.path_of(uri) if uri.startswith('file:') else None
            if p and uri not in (ns.CONTROLPANEL, ns.ADMIN_URI):
                try:
                    st = os.statvfs(p)
                    text += ' (Disk free space: %s)' % ns.fmt_bytes(diskquota.space(p, st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize)[1])
                except OSError:
                    pass
            fsize = sum(it.size for it in items if not it.is_dir and it.size > 0)
            if uri in (ns.MYCOMPUTER, ns.CONTROLPANEL, ns.NETWORK, ns.DESKTOP) or uri == ns.FOUND and not items:
                stext = ''
            else:
                stext = ns.fmt_bytes(fsize)
        if uri == ns.CONTROLPANEL and not sel:
            # Control Panel uses a simple (one-part) status bar: refs apps/refs/gbg-controlpanel.png
            self.status.set('', '', '')
            self.status.set_fixed_simple('%d object(s)' % len(items))
            return
        self.status.set_fixed_simple(None)
        # Search Results: one part until something is found, then three (shell2/refs/sams-search-results.jpg)
        self.status.set(text, stext, None if uri == ns.FOUND and not items else '' if uri.startswith('trash:') else 'My Computer')

    def _on_selection(self):
        self._update_status()
        self._update_tb()
        self._update_pane()

    def _update_pane(self):
        uri = self.uri
        if not uri:
            return
        sel = self.view.selected()
        if uri == ns.FOUND or getattr(self, 'banner', None) is not None:
            self._find_pane(sel)
            if uri == ns.FOUND:
                return
        title = ns.display_name(uri)
        gicon = Gio.ThemedIcon.new(ns.location_icon(uri))
        if self.vf is not None:
            self.webview.set_content(title, gicon, self.vf.pane(self, sel))
            return
        B = []
        p = ns.path_of(uri)
        if len(sel) == 1:
            it = sel[0]
            B.append(('bold', it.name))
            if it.kind == 'drive':
                B.append(('text', it.tname))
                B += self._capacity_blocks(it.extra.get('total'), it.extra.get('free'))
            elif it.kind == 'launcher' and uri in (ns.CONTROLPANEL, ns.NETWORK):
                B.append(('gap', 2))
                B.append(('text', it.extra.get('comment', '')))
            elif it.kind == 'special':
                B.append(('text', 'System Folder'))
                info = V.special_info(it)
                if info:
                    B += [('gap', 12), ('text', info)]
            elif it.kind == 'trashitem':
                B.append(('text', it.tname))
                B += [('gap', 12), ('text', 'Original Location: ' + (ns.win_path(Gio.File.new_for_path(
                    os.path.dirname(it.extra.get('orig') or '/')).get_uri(), full=True))), ('gap', 12),
                      ('text', 'Date Deleted: ' + _deleted(it))]
            else:
                B.append(('text', it.tname))
                if it.is_dir:
                    B += [('gap', 12), ('text', 'Modified: ' + ns.fmt_date(it.mtime))]
                else:
                    # folder.htt: HandleDate, HandleSize (bytes below 1000, then what the Size column says), details
                    B += [('gap', 12), ('text', 'Modified: ' + ns.fmt_date(it.mtime))]
                    if it.size > 0:
                        B += [('gap', 12), ('text', 'Size: ' + ('%d bytes' % it.size if it.size < 1000 else ns.fmt_kb(it.size)))]
                    B += [('gap', 12), ('text', 'Attributes: ' + _attrs(it))]
                    doc = docprops.get(it.path)
                    B += [b for k in ('comment', 'author') if doc.get(k)
                          for b in (('gap', 12), ('text', '%s: %s' % (k.capitalize(), doc[k])))]
                    ct = it.info.get_content_type() if it.info else ''
                    if ct and ct.startswith('image/'):
                        th = self._preview(it)
                        if th:
                            B += [('gap', 12), ('image',) + th]
        elif len(sel) > 1:
            B.append(('text', '%d items selected.' % len(sel)))
            total = sum(i.size for i in sel if not i.is_dir and i.size > 0)
            if total and len(sel) <= 100:                            # folder.htt: ManySelected
                B += [('gap', 12), ('text', 'Total File Size: ' + ns.fmt_bytes_exact(total))]
            if len(sel) <= 16:
                B.append(('gap', 12))
                B += [('text', i.name) for i in sel]
        else:
            if uri == ns.MYCOMPUTER:
                B += [('text', 'Select an item to view its description.'), ('gap', 12),
                      ('info', 'Displays the files and folders on your computer'), ('gap', 13), ('text', 'See also:'),
                      ('gap', 4), ('link', 'My Documents', 'mydocs'), ('link', 'My Network Places', 'network'),
                      ('link', 'Network and Dial-up Connections', 'ncpa')]
            elif uri == ns.CONTROLPANEL:
                wv = ns.folder_json(ns.CPL_DIR).get('webview') or {}
                links = wv.get('links') or [{'text': 'Windows Update', 'exec': 'paneless-windowsupdate'},
                                            {'text': 'Windows 2000 Support', 'exec': 'paneless-help'}]
                B += [('text', wv.get('description') or 'Use the settings in Control Panel to personalize your computer.'),
                      ('gap', 13), ('text', wv.get('hint') or 'Select an item to view its description.'), ('gap', 12)]
                for l in links:
                    B.append(('link', l.get('text', ''), 'exec:' + json.dumps([l.get('exec'), l.get('fallback_exec')])))
            elif uri.startswith('trash:'):
                B += [('text', 'This folder contains files and folders that you have deleted from your computer.'),
                      ('gap', 12)]
                if not self.view.items:
                    B.append(('text', 'There are no items in the Recycle Bin.'))
                else:
                    B += [('text', 'To permanently remove all items and reclaim disk space, click:'), ('gap', 2),
                          ('link', 'Empty Recycle Bin', 'empty'), ('gap', 8),
                          ('text', 'To restore all items to their original locations, click:'), ('gap', 2),
                          ('link', 'Restore All', 'restoreall')]
            elif uri == ns.NETWORK:
                B += [('text', 'Select an item to view its description.'), ('gap', 12),
                      ('text', 'Use My Network Places to access files and folders on other computers.'), ('gap', 16),
                      ('text', 'See also:'), ('gap', 4), ('link', 'My Documents', 'mydocs'),
                      ('link', 'My Computer', 'mycomputer'), ('link', 'Network and Dial-up Connections', 'ncpa')]
            elif uri == ns.DESKTOP:
                B += [('text', 'Select an item to view its description.')]
            elif p == ns.DOCS:
                B += [('text', 'Select an item to view its description.'), ('gap', 12),
                      ('text', 'Stores and manages documents'), ('gap', 15), ('text', 'See also:'), ('gap', 4),
                      ('link', 'My Network Places', 'network'), ('link', 'My Computer', 'mycomputer')]
            else:
                if self.view.look.get('comment'):
                    B += [('text', self.view.look['comment']), ('gap', 12)]
                B.append(('text', 'Select an item to view its description.'))
                if p:
                    letter, root, dname = ns.DRIVES.for_path(p)
                    if p == root:
                        try:
                            st = os.statvfs(p)
                            tot, free = diskquota.space(p, st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize)
                            B += self._capacity_blocks(tot, free)
                        except OSError:
                            pass
        self.webview.set_content(title, gicon, B)

    def _capacity_blocks(self, total, free):
        if not total:
            return []
        used = total - free
        return [('gap', 22), ('text', 'Capacity: ' + ns.fmt_bytes(total)), ('gap', 15),
                ('legend', D.FACE, 'Used: ' + ns.fmt_bytes(used)),
                ('legend', D.WINDOW, 'Free: ' + ns.fmt_bytes(free)), ('pie', used, total)]

    def _preview(self, it):
        from views import THUMBS_SVC
        if THUMBS_SVC is None:
            return None
        r = THUMBS_SVC.get(it, self.get_scale_factor())
        if not r:
            return None
        s, w, h = r
        maxw = max(40, self.wv_sw.get_allocated_width() - 24)
        if w > maxw:
            return None
        return (s, w, h)

    def _on_link(self, target):
        if self.vf is not None and self.vf.link(self, target):
            return
        if target == 'mydocs':
            self.navigate(Gio.File.new_for_path(ns.DOCS).get_uri())
        elif target == 'network':
            self.navigate(ns.NETWORK)
        elif target == 'mycomputer':
            self.navigate(ns.MYCOMPUTER)
        elif target == 'ncpa':
            self.navigate('shell:ncpa') if 'shell:ncpa' in ns.VFOLDERS else self.app.launch_ncpa()
        elif target == 'wupdate':
            self.app.run_cmd(['paneless-windowsupdate']) if GLib.find_program_in_path('paneless-windowsupdate') else \
                self.app.open_uri_external('https://windowsupdate.microsoft.com/')
        elif target == 'support':
            self.app.open_uri_external('https://support.microsoft.com/')
        elif target.startswith('exec:'):
            for cmd in json.loads(target[5:]):
                if cmd:
                    argv = shlex.split(cmd)
                    if GLib.find_program_in_path(argv[0]):
                        self.app.run_cmd(argv)
                        break
        elif target == 'empty':
            self.ops.empty_trash(self)
        elif target == 'restoreall':
            self.ops.restore([it for it in self.view.items if it.kind == 'trashitem'])

    # ------------------------------------------------------------------------------ views
    def set_mode(self, mode):
        if mode == self.view.mode:
            return
        self.view.set_mode(mode)
        self._save_view_state()
        self.menus_dirty()                   # what is grey depends on the view

    def _save_view_state(self):
        if self.uri and self.app.opt_remember_views:
            st = self.conf.setdefault(self.uri, {})
            kind = 'trash' if self.uri.startswith('trash:') else (
                self.uri if self.uri in (ns.MYCOMPUTER, ns.CONTROLPANEL, ns.FOUND) or self.uri in ns.VFOLDERS else None)
            kind = 'briefcase' if self.brief else kind
            cols, sort = columns.state(self.view), list(self.view.sort)
            new = {'mode': self.view.mode,
                   'cols': st.get('cols') if self.uri == ns.FOUND and self.find is not None and self.find.mode == 'computers' else
                   cols if cols != [[c[0], c[2]] for c in default_columns(kind)] else None,
                   'sort': sort if sort != ['name', True] else None, **self.view.places_state()}
            for k, v in new.items():
                if st.get(k) != v:
                    if v is None:
                        del st[k]
                    else:
                        st[k] = v
                    self.app.conf_dirty()

    # ------------------------------------------------------------------------------ activation
    def activate_items(self, items):
        for it in items[:16]:
            self._activate(it, len(items) == 1)

    def _play(self, what):
        """AutoPlay of a disc"""
        path, args = what
        if WINE_EXT.search(path):
            if os.path.exists(WINE_RUN):
                self.app.run_cmd([WINE_RUN, 'open', path] + args)
        else:
            self.app.launch_file(Gio.File.new_for_path(path), self)

    def _activate(self, it, single, play=True):
        if it.kind == 'trashitem':
            PropertiesDialog(self, [it], self.uri)
            return
        if it.kind == 'virtual':
            if self.vf is not None:
                self.vf.activate(self, it)
            return
        if it.kind == 'launcher':
            loc = ns.cpl_location(it.path) if self.uri == ns.CONTROLPANEL else None
            if loc is None:
                self.app.launch_desktop(it.path, self)
            elif single and not (self.app.opt_browse_new_window and not self.folders_on):
                self.navigate(loc)
            else:
                self.app.open_window(loc)
            return
        if it.is_dir or it.kind in ('special', 'drive'):
            loc = it.location
            if it.kind == 'drive' and it.gfile is None:
                self._mount_and_open(it, play)
                return
            if it.kind == 'drive' and play and single and discs.play(it):
                self._play(discs.play(it))
                return
            if it.tname == 'Network Drive' and it.extra.get('obj') is None:      # mapped, but not connected now
                self.app.run_cmd(['paneless-cpl2', 'netdrives', it.extra['letter']])
                return
            if single and not (self.app.opt_browse_new_window and not self.folders_on):
                self.navigate(loc)
            else:
                self.app.open_window(loc)
            return
        self.app.launch_file(it.gfile, self)

    def _mount_and_open(self, it, play=True):
        def then(uri):
            what = discs.at(ns.path_of(uri)) if play and it.tname == 'Compact Disc' and ns.path_of(uri) else None
            self._play(what) if what else self.navigate(uri)
        fileops.ready_drive(self, it.uri, it.name, it.gicon.get_names()[0], it.extra.get('obj'), then)

    # ------------------------------------------------------------------------------ commands
    def _item_at(self, uri):
        """the Item of a folder of the tree, as the file list would have it"""
        p = ns.path_of(uri)
        gf = Gio.File.new_for_path(p) if p else None
        if gf is None or uri == ns.DESKTOP or p in (ns.DOCS, ns.DESKDIR) or dropping.is_root(uri):
            return Item(uri, ns.display_name(uri), gf, is_dir=True, tname='System Folder', kind='special')
        try:
            return M.item_from_info(gf.get_parent() or gf, gf.query_info(M.ATTRS, 0, None))
        except GLib.Error:
            return None

    def _acting(self):
        """what the File and Edit commands and their keys are for: the selected files, or the folder of the tree when that has
        the keyboard"""
        self._tree_it = None
        if self.folders_on and self.get_focus() is self.tree and self.tree.selected is not None:
            self._tree_it = self._item_at(ns.norm_uri(self.tree.selected.uri))
            return [self._tree_it] if self._tree_it else []
        return self.view.selected()

    def _targets(self):
        return [it for it in self._acting() if it.gfile is not None]

    def _ops_done(self):
        self._gone()
        self._update_tb()
        self.menus_dirty()
        if self.folders_on and self.vf is None:           # a folder may have come or gone somewhere in the tree
            self.tree.refresh()

    def select_all(self):
        n = self.model.hidden_count
        if n and self._is_fs():         # shell32 4170
            msgbox(self, 'Select All', 'This folder contains %d hidden file(s).\nIf you want to select these files as well,\nenable viewing of '
                   'hidden files in the Folder Options control panel.' % n, 'dialog-information')
        self.view.select_all()

    def _tree_rename(self, uri, new):
        it = self._item_at(uri)
        if it is None:
            return
        nf = self.ops.rename(self, it, new)
        if nf and nf is not True:
            old, now = it.gfile.get_uri(), nf.get_uri()
            for w in self.app.windows():
                if w.uri == old or (w.uri or '').startswith(old + '/'):
                    w.navigate(now + w.uri[len(old):], record=False)
        self.tree.refresh()

    def cut(self):
        sel = self._targets()
        if sel and self._can_modify(sel):
            uris = [it.gfile.get_uri() for it in sel]
            self.app.clip.set(uris, True)

    def copy(self):
        sel = self._targets()
        if sel:
            self.app.clip.set([it.gfile.get_uri() for it in sel], False)

    def paste(self, dest=None):
        if not self.app.clip.has(True) and scraps.paste(self.app.clip.cb, self, dest or self.uri):
            return
        uris, cut = self.app.clip.get()
        if not uris:
            return
        dest = dest or self.uri
        self._expect([Gio.File.new_for_uri(u).get_basename() for u in uris])
        if dest == ns.DESKTOP:
            dest = Gio.File.new_for_path(ns.DESKDIR).get_uri()
        self.ops.transfer(self, uris, dest, 'move' if cut else 'copy', paste=True)
        if cut:
            self.app.clip.set([], False)

    def paste_shortcut(self):
        uris, cut = self.app.clip.get()
        if uris:
            self._expect([Gio.File.new_for_uri(u).get_basename() for u in uris])
            self.ops.transfer(self, uris, self.uri, 'link')

    def create_shortcut(self, sel=None):
        sel = sel or self._acting()
        uris = [it.gfile.get_uri() if it.gfile is not None and it.kind != 'special' else it.uri for it in sel
                if not it.uri.startswith('drive:')]
        if not uris:
            return
        dest = self.uri
        if self._tree_it is not None:
            dest = ns.parent_of(self._tree_it.uri) or ns.DESKTOP
        p = ns.path_of(dest) if dest != ns.CONTROLPANEL else None
        if p is None or not os.access(p, os.W_OK):         # shell32 8725, 8726
            if msgbox(self, 'Shortcut', 'Windows cannot create a shortcut here.\nDo you want the shortcut to be placed on the desktop '
                      'instead?', 'dialog-question', (YES, NO)) != YES:
                return
            dest = ns.DESKTOP
        self.ops.transfer(self, uris, dest, 'link')

    def delete_selected(self, permanent=False):
        if self.vf is not None:
            sel = self.view.selected()
            if self.vf.can_delete(sel):
                self.vf.delete(self, sel)
            return
        sel = self._targets()
        if sel and self._can_modify(sel):
            self._delete_items(sel, permanent)

    def _delete_items(self, sel, permanent=False):
        if self.uri.startswith('trash:') and sel[0].kind == 'trashitem' or fileops.no_bin([it.gfile for it in sel]):
            permanent = True
        if self._brief_open(sel, 6473):
            return
        sel = self.ops.confirm_delete(self, sel, permanent)
        if not sel:
            return
        files = [it.gfile for it in sel]
        if permanent:
            self.ops.delete(self, files)
        else:
            self.ops.trash(self, files)

    def rename_selected(self):
        sel = self._acting()
        if self._tree_it is not None:
            if self._can_modify(sel):
                self.tree.begin_edit(self.tree.selected)
            return
        if len(sel) == 1 and sel[0].kind == 'drive':         # its name is the label of the disk
            if self._can_label(sel[0]):
                self.view.begin_edit(sel[0], re.sub(r' \(\w:\)$', '', sel[0].name))
            return
        if len(sel) == 1 and (self.vf.can_rename(sel[0]) if self.vf is not None else self._can_modify(sel)):
            self.view.begin_edit()

    @staticmethod
    def _can_label(it):
        return bool(it.gfile and it.gfile.get_path()) and it.tname not in ('Network Drive', 'Compact Disc')

    def _brief_open(self, sel, number):
        """a Briefcase in use is neither renamed nor deleted (shell32 6472, 6473)"""
        for it in sel:
            if it.tname == 'Briefcase' and it.path and any(getattr(w, 'brief', None) == it.path for w in self.app.windows()):
                import w2kdlg
                msgbox(self, 'Error %s File or Folder' % ('Renaming' if number == 6472 else 'Deleting'), w2kdlg.S('shell32', number), 'dialog-error')
                return True
        return False

    def _rename(self, it, new):
        if it.kind == 'drive':
            if new.strip() != re.sub(r' \(\w:\)$', '', it.name):
                self.app.run_cmd(['paneless-cpl2', 'drivelabel', it.gfile.get_path(), new.strip()])
            return
        if self.vf is not None:
            self.vf.rename(self, it, new)
            return
        if it.tname == 'Briefcase' and self._brief_open([it], 6472):
            return
        ext = it.extra.get('ext')        # extension hidden by Folder Options: keep it
        typed = new
        if ext and new.strip(' .') and not new.lower().endswith(ext.lower()):
            new += ext
        nf = self.ops.rename(self, it, new)
        if nf and nf is not True:
            self._pending_select = nf.get_uri()
            self.view.places_renamed(it.uri, nf.get_uri())
        elif nf is False and it in self.view.items:           # as in Windows: correct it, or leave with Esc
            self.view.begin_edit(it, typed if typed.strip() else None)

    def properties(self, items=None):
        items = items if items is not None else self._acting()
        if items and items[0] is getattr(self, '_tree_it', None):
            self._folder_properties(items[0].uri)
            return
        if not items:
            self._folder_properties(self.uri)
            return
        if self.vf is not None:
            self.vf.properties(self, items)
            return
        it = items[0]
        if P.on('NoPropertiesMyComputer') and it.uri == ns.MYCOMPUTER or P.on('NoPropertiesMyDocuments') and it.path == ns.DOCS:
            return
        if it.kind == 'drive' and it.gfile is not None and GLib.find_program_in_path('paneless-drive-properties'):
            self.app.run_cmd(['paneless-drive-properties', it.gfile.get_path() or '/'])
            return
        if it.kind == 'special':
            if it.uri == ns.MYCOMPUTER:
                self.app.launch_cpl('sysdm')
                return
            if it.uri == ns.NETWORK:
                self.app.launch_ncpa()
                return
            if it.uri.startswith('trash:'):
                self.app.run_cmd(['/usr/local/lib/paneless/deskmenu/deskmenu-helper', 'recycleprops'])
                return
        if it.kind == 'launcher' and self.uri == ns.CONTROLPANEL:
            self.app.launch_desktop(it.path, self)
            return
        PropertiesDialog(self, items, self.uri)

    def _folder_properties(self, uri, tab=None):
        if P.on('NoPropertiesMyComputer') and uri == ns.MYCOMPUTER or P.on('NoPropertiesMyDocuments') and ns.path_of(uri) == ns.DOCS:
            return
        if uri in ns.VFOLDERS:
            if self.app.virtual_ready(uri):
                import shellfolders
                shellfolders.get(uri).folder_properties(self)
            return
        if uri == ns.MYCOMPUTER:
            self.app.launch_cpl('sysdm')
            return
        if uri == ns.DESKTOP:
            self.app.launch_cpl('desk')
            return
        p = ns.path_of(uri)
        if p:
            letter, root, dname = ns.DRIVES.for_path(p)
            if p == root and GLib.find_program_in_path('paneless-drive-properties'):
                self.app.run_cmd(['paneless-drive-properties', p] + [tab] * bool(tab))
                return
            gf = Gio.File.new_for_path(p)
            try:
                info = gf.query_info(','.join(['standard::*', 'time::*']), 0, None)
            except GLib.Error:
                return
            from model import item_from_info
            it = item_from_info(gf.get_parent() or gf, info)
            it.name = ns.display_name(uri)
            PropertiesDialog(self, [it], ns.parent_of(uri), tab)

    def new_folder(self):
        if not self._is_fs():
            return
        dest = self.uri if self.uri != ns.DESKTOP else Gio.File.new_for_path(ns.DESKDIR).get_uri()
        t = self.ops.new_folder(dest)
        if t:
            self._expect([t.get_basename()])
            self._select_then_rename(t.get_uri())

    def _new_file(self, base, ext, content):
        if not self._is_fs():
            return
        dest = self.uri if self.uri != ns.DESKTOP else Gio.File.new_for_path(ns.DESKDIR).get_uri()
        t = self.ops.new_file(dest, base, ext, content)
        if t:
            self._expect([t.get_basename()])
            self._select_then_rename(t.get_uri())

    def new_shortcut(self):
        import newlink
        f = newlink.run(self, ns.path_of(self.uri) or ns.DESKDIR)
        if f:
            self._expect([f.get_basename()])
            self._pending_select = f.get_uri()
            self.refresh(keep=True)

    def _select_then_rename(self, uri):
        self._pending_rename = uri
        self.refresh(keep=True)

    def copy_to(self):
        self._pick_folder('Select the place where you want to copy these items:', 'copy')

    def move_to(self):
        if not self._can_modify(self.view.selected()):
            return
        self._pick_folder('Select the place where you want to move these items:', 'move')

    def _pick_folder(self, text, action):
        sel = self._targets()
        if not sel:
            return
        import sys
        lib = '/usr/local/lib/paneless/filedlg'            # filedlg/: the Browse for Folder box all programs use
        if lib not in sys.path:
            sys.path.append(lib)
        from paneless_filedlg.browse import BrowseDialog
        from paneless_filedlg.request import Request
        req = Request()
        req.mode, req.title = 'folder', text
        dlg = BrowseDialog(req)
        dlg.set_transient_for(self)
        res = dlg.run()
        if res.ok and res.uris:
            self.ops.transfer(self, [it.gfile.get_uri() for it in sel], res.uris[0], action)

    def _drop(self, uris, dest, act):
        A = Gdk.DragAction
        if dest in ns.VFOLDERS:
            import shellfolders
            shellfolders.get(dest).drop(self, uris)
            return
        if dest.startswith('open:'):
            self.app.open_files_with(dest[5:], uris, self)
            return
        if dest.startswith('drive:') and act != int(A.ASK):         # a stick or disc nobody has opened yet
            fileops.at_drive(self, dest, lambda u: self._drop(uris, u, act))
            return
        if act == int(A.ASK):
            m = Gtk.Menu()
            usual = dropping.default_action(dest, uris)             # in bold: what the left button would have done
            if dropping.into_briefcase(dest, uris):                 # shell32 menu 207; the original always stays where it is
                import briefui
                self._mi(m, 'Make Sync _Copy', lambda: self._drop(uris, dest, int(A.COPY)), bold=True)
                if any(os.path.isdir(ns.path_of(u) or '') for u in uris):
                    self._mi(m, 'Make Sync Copy of _Type...', lambda: briefui.add(self, uris, ns.path_of(dest), True))
                self._mi(m, 'Create _Shortcut(s) Here', lambda: self._drop(uris, dest, int(A.LINK)))
            else:
                for label, a in (('_Move Here', A.MOVE), ('_Copy Here', A.COPY), ('Create _Shortcut(s) Here', A.LINK)):
                    self._mi(m, label, lambda a=a: self._drop(uris, dest, int(a)), bold=a == usual)
            self._sep(m)
            self._mi(m, 'Cancel', None)
            m.show_all()
            m.attach_to_widget(self, None)
            m.connect('deactivate', lambda *a: self.tree.set_hot(None))
            m.popup_at_pointer(None)
            return
        action = 'copy' if act == int(A.COPY) else ('link' if act == int(A.LINK) else 'move')
        if action == 'move' and self.view.move_here(uris, dest):
            return
        if dest == ns.DESKTOP:
            dest = Gio.File.new_for_path(ns.DESKDIR).get_uri()
        self.ops.transfer(self, uris, dest, action)

    # ------------------------------------------------------------------------------ context menus
    def _item_menu(self, ev, item):
        if P.on('NoViewContextMenu'):
            return
        m = Gtk.Menu()
        sel = self.view.selected()
        if item is None:
            self._background_menu(m, (ev.x, ev.y) if ev is not None else None)
        elif self.vf is not None:
            self.vf.item_menu(self, m, sel or [item])
        elif item.kind == 'trashitem':
            self._mi(m, 'R_estore', lambda: self.ops.restore(sel), bold=False)
            self._sep(m)
            self._mi(m, 'Cu_t', self.cut)
            self._sep(m)
            self._mi(m, '_Delete', lambda: self.delete_selected(True))
            self._sep(m)
            self._mi(m, 'P_roperties', self.properties, bold=False)
        elif item.kind == 'drive':
            what = discs.play(item)
            if what:
                self._mi(m, 'Auto_Play', lambda: self._play(what), bold=True)
            self._mi(m, '_Open', lambda: self._activate(item, True, False), bold=not what)
            self._mi(m, 'E_xplore', lambda: self.app.open_window(item.location, explore=True) if item.location else None)
            self._mi(m, 'S_earch...', lambda: self._search(item.location))
            self._sep(m)
            where = item.gfile.get_path() if item.gfile is not None else None
            self._mi(m, 'S_haring...', lambda: self.app.run_cmd(['paneless-drive-properties', where, 'Sharing']),
                     sensitive=bool(where) and item.tname != 'Network Drive' and pages.sharing_here())
            obj = item.extra.get('obj')
            if item.tname == 'Network Drive' and item.gfile is not None and obj is not None:
                self._offline_entries(m, [item.gfile.get_uri()])
                self._sep(m)
            if item.tname == 'Network Drive':
                self._mi(m, 'Dis_connect', lambda: self.app.run_cmd(['paneless-cpl2', 'disconnectdrive', item.extra['letter']]))
            elif obj is not None and hasattr(obj, 'can_eject') and obj.can_eject():
                self._sep(m)
                self._mi(m, 'E_ject', lambda: self._eject(obj))
            if item.tname not in ('Network Drive', 'Compact Disc'):
                self._sep(m)
                self._mi(m, 'Form_at...', lambda: self.app.run_cmd(['paneless-cpl2', 'format', item.extra['letter']] +
                                                                   (['/dev/' + ns._dev(obj)] if obj is not None and ns._dev(obj) else [])))
            self._sep(m)
            self._mi(m, 'Create _Shortcut', self.create_shortcut, sensitive=item.gfile is not None)
            self._mi(m, 'Rena_me', self.rename_selected, sensitive=self._can_label(item))
            self._sep(m)
            self._mi(m, 'P_roperties', lambda: self.properties([item]))
        elif item.kind == 'special':
            self._mi(m, '_Open', lambda: self.activate_items([item]), bold=True)
            self._mi(m, 'E_xplore', lambda: self.app.open_window(item.location, explore=True))
            if item.uri == ns.MYCOMPUTER:
                self._mi(m, 'S_earch...', lambda: self._search())
                self._sep(m)
                self._mi(m, '_Manage', lambda: self.app.run_cmd(['paneless-compmgmt'])
                         if GLib.find_program_in_path('paneless-compmgmt') else None)
                self._sep(m)
                self._mi(m, '_Map Network Drive...', self._map_drive)
                self._mi(m, 'Disconnect _Network Drive...', lambda: self.app.run_cmd(['paneless-cpl2', 'disconnectdrive']))
            elif item.uri.startswith('trash:'):
                self._sep(m)
                self._mi(m, 'Empty Recycle _Bin', lambda: self.ops.empty_trash(self), sensitive=ns.trash_count() > 0)
            self._sep(m)
            self._mi(m, 'Create _Shortcut', self.create_shortcut)
            if not (item.uri == ns.MYCOMPUTER and P.on('NoPropertiesMyComputer')):
                self._sep(m)
                self._mi(m, 'P_roperties', lambda: self.properties([item]))
        elif item.kind == 'launcher' and self.uri == ns.CONTROLPANEL:
            self._mi(m, '_Open', lambda: self.activate_items([item]), bold=True)
            loc = ns.cpl_location(item.path)
            if loc:
                self._mi(m, 'E_xplore', lambda: self.app.open_window(loc, explore=True))
            self._sep(m)
            self._mi(m, 'Create _Shortcut', self.create_shortcut)
        else:
            # files and folders
            ct = item.info.get_content_type() if item.info and not item.is_dir and item.kind != 'launcher' else None
            self._fill_verbs(m, ct, sel)
            shift = ev is not None and bool(ev.state & Gdk.ModifierType.SHIFT_MASK)
            prog = item.kind == 'launcher' and item.extra.get('type') != 'Link' or \
                bool(item.path and dropping.PROGRAM.search(os.path.realpath(item.path) if item.link else item.path))
            if prog and shift and len(sel) == 1 and os.path.exists('/usr/lib/paneless/cpl2/runas.py'):        # shell32: runas is an "Extended" verb
                self._mi(m, 'Run _as...', lambda: self.app.run_cmd(['paneless-cpl2', 'runas', item.path]))
            if item.is_dir:
                self._mi(m, 'E_xplore', lambda: self.app.open_window(item.location, explore=True))
                self._mi(m, 'S_earch...', lambda: self._search(item.location))
                self._sep(m)
                if item.tname == 'Briefcase' and len(sel) == 1:                   # syncui 10245
                    self._mi(m, '_Update All', lambda: self._brief_update(folder=item.path))
                    self._sep(m)
                self._mi(m, 'S_haring...', lambda: PropertiesDialog(self, [item], self.uri, 'Sharing'), sensitive=pages.can_share(item))
                self._windows_entries(m, sel, shift)
            else:
                if ct and (ct.startswith('text/') or ct.startswith('image/')) and not openlist.has_print(ct):
                    self._mi(m, '_Print', lambda: self.app.print_file(item))
                if ct and ct.startswith('image/'):
                    self._mi(m, 'Set as _Wallpaper', lambda: self.app.set_wallpaper(item))
                self._windows_entries(m, sel, shift)
                if item.kind != 'launcher' and (not prog or shift):
                    self._open_with_menu(m, item, ct, sel)
            self._offline_entries(m, [x.uri for x in sel])
            if self.uri == ns.FOUND:
                self._mi(m, 'Open Containing _Folder', lambda: self._open_container(sel))
            if self.brief:                                                       # syncui 10244
                self._sep(m)
                self._mi(m, '_Update', lambda: self._brief_update(self._brief_rels(sel)))
            self._sep(m)
            self._fill_sendto(self._sub(m, 'Se_nd To'), sel)
            self._sep(m)
            can = self._can_modify(sel)                                          # not the shares of a computer
            self._mi(m, 'Cu_t', self.cut, sensitive=can)
            self._mi(m, '_Copy', self.copy)
            if item.is_dir and len(sel) == 1:
                self._mi(m, '_Paste', lambda: self.paste(item.location), sensitive=self.app.clip.has())
            self._sep(m)
            self._mi(m, 'Create _Shortcut', self.create_shortcut)
            self._mi(m, '_Delete', self.delete_selected, sensitive=can)
            self._mi(m, 'Rena_me', self.rename_selected, sensitive=can and len(sel) == 1)
            self._sep(m)
            self._mi(m, 'P_roperties', self.properties)
        m.show_all()
        m.attach_to_widget(self.view, None)
        if ev is not None:
            m.popup_at_pointer(ev)
        else:
            m.popup_at_rect(self.view.get_bin_window(), self.view.menu_rect(item), Gdk.Gravity.NORTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def _fill_verbs(self, m, ct, sel, **kw):
        """Open and the actions made in Folder Options > File Types; bold is what a double click does"""
        own = openlist.actions(ct) if ct else []
        dflt, app = openlist.usual(ct) if own else (None, None)
        special = any(a.get_id() == dflt for _n, a in own)
        self._mi(m, openlist.open_name(ct).replace('&', '_'), (lambda: self._open_by(app, None, sel)) if special and app else lambda: self.activate_items(sel), bold=not special, **kw)
        for name, a in own:
            self._mi(m, name[:1].upper() + name[1:].replace('&', '_'), lambda a=a: self._open_by(a, None, sel), bold=a.get_id() == dflt)

    def _windows_folder(self):
        return Gio.File.new_for_uri(self.uri).get_path() if self.uri else None

    def _windows_entries(self, m, sel, shift=False):
        """what installed Windows programs add for these files (shell extensions)"""
        paths = [it.path for it in sel if it.path and it.kind != 'launcher']
        if paths and len(paths) == len(sel):
            winshell.fill(m, paths, shift=shift)

    def _open_with_menu(self, m, item, ct, sel):
        known = openlist.programs(ct)
        if not known:                                               # shell32 5377
            self._mi(m, 'Open Wit_h...', lambda: self.app.open_with(item, self))
            return
        sub = self._sub(m, 'Open Wit_h')
        for name, app in known:
            self._mi(sub, name.replace('_', '__'), lambda a=app: self._open_by(a, ct, sel), icon=app.get_icon() or Gio.ThemedIcon.new('application-x-executable'))
        self._sep(sub)
        self._mi(sub, 'Choose Program...', lambda: self.app.open_with(item, self))

    def _open_by(self, app, ct, sel):
        if not P.may_launch(app, self):
            return
        if ct:
            openlist.remember(ct, app)
        try:
            app.launch([it.gfile for it in sel if it.gfile is not None], self.app.launch_context())
            openlist.opened([it.gfile for it in sel])
        except GLib.Error as e:
            msgbox(self, app.get_display_name(), e.message, 'dialog-error')

    def _at(self, spot, cmd):
        """what the menu of the background makes goes where the menu was opened (not with Auto Arrange)"""
        self._menu_at = spot
        try:
            cmd()
        finally:
            self._menu_at = None

    def _expect(self, names):
        at = getattr(self, '_menu_at', None)
        if at:
            self.view.expect(names, *at)

    def _background_menu(self, m, spot=None):
        vm = self._sub(m, '_View')
        grp = []
        for label, mode in (('Lar_ge Icons', LARGE), ('S_mall Icons', SMALL), ('_List', LIST), ('_Details', DETAILS),
                            ('T_humbnails', THUMBS)):
            mi = self._mi(vm, label, None, radio_group=grp)
            mi.set_active(self.view.mode == mode)
            mi.connect('toggled', lambda w, md=mode: w.get_active() and self.set_mode(md))
        self._sep(m)
        self._fill_arrange(self._sub(m, 'Arrange _Icons'))
        self._mi(m, '_Line Up Icons', self._line_up, sensitive=self.view.mode in places.ROWS)
        self._sep(m)
        self._mi(m, 'R_efresh', lambda: self.refresh(keep=True))
        if self.vf is not None:
            self._sep(m)
            self.vf.background_extra(self, m)
            self._sep(m)
            self._mi(m, 'P_roperties', lambda: self.properties([]), sensitive=self.vf.has_props)
            return
        if self.uri == ns.FOUND:
            return
        if self.uri and self.uri.startswith('trash:'):
            self._sep(m)
            self._mi(m, 'Empty Recycle _Bin', lambda: self.ops.empty_trash(self), sensitive=ns.trash_count() > 0)
            return
        self._sep(m)
        self._mi(m, '_Customize This Folder...', self._customize, sensitive=self._can_customize())
        if self._is_fs():
            self._sep(m)
            has = self.app.clip.has()
            if winshell.fill(m, folder=self._windows_folder()):
                self._sep(m)
            self._mi(m, '_Paste', lambda: self._at(spot, self.paste), sensitive=has)
            self._mi(m, 'Paste _Shortcut', lambda: self._at(spot, self.paste_shortcut), sensitive=has)
            undo = self.ops.undo
            if undo:
                self._mi(m, '_' + undo[0], lambda: self.ops.do_undo(self))
            self._sep(m)
            self._fill_new(self._sub(m, 'Ne_w'), lambda cmd: lambda: self._at(spot, cmd))
        self._sep(m)
        self._mi(m, 'P_roperties', lambda: self.properties([]))
        for mi in m.get_children():                      # text on the Clipboard: a scrap, but no shortcut
            if mi.get_label() == 'Paste _Shortcut' and not self.app.clip.has(True):
                mi.set_sensitive(False)

    def _tree_menu(self, ev, uri):
        if P.on('NoViewContextMenu'):
            return
        m = Gtk.Menu()
        it = self._item_at(uri)
        can = it is not None and self._can_modify([it]) and uri != ns.CONTROLPANEL
        real = uri.startswith('file:') and it is not None
        self._mi(m, 'E_xplore', lambda: self.navigate(uri), bold=True)
        self._mi(m, '_Open', lambda: self.app.open_window(uri))
        if uri not in ns.VFOLDERS:
            self._mi(m, 'S_earch...', lambda: self._search(uri))
        self._sep(m)
        if uri.startswith('smb:') and it is not None:
            self._offline_entries(m, [uri])
            self._sep(m)
        if real:
            self._mi(m, 'S_haring...', lambda: self._folder_properties(uri, 'Sharing'), sensitive=pages.sharing_here())
            self._sep(m)
            if can:
                self._fill_sendto(self._sub(m, 'Se_nd To'), [it])
                self._sep(m)
                self._mi(m, 'Cu_t', lambda: self.app.clip.set([it.gfile.get_uri()], True))
            self._mi(m, '_Copy', lambda: self.app.clip.set([it.gfile.get_uri()], False))
            self._mi(m, '_Paste', lambda: self.paste(uri), sensitive=self.app.clip.has())
            self._sep(m)
        if uri.startswith('trash:'):
            self._mi(m, 'Empty Recycle _Bin', lambda: self.ops.empty_trash(self), sensitive=ns.trash_count() > 0)
            self._sep(m)
        if can:
            node = self.tree.hot or self.tree.selected
            self._mi(m, '_Delete', lambda: self._delete_items([it]))
            self._mi(m, 'Rena_me', lambda: GLib.idle_add(self.tree.begin_edit, node) and None)
            self._sep(m)
        self._mi(m, 'P_roperties', lambda: self._folder_properties(uri))
        m.show_all()
        m.connect('deactivate', lambda *a: self.tree.set_hot(None))
        m.attach_to_widget(self.tree, None)
        if ev is not None:
            m.popup_at_pointer(ev)
        else:                                            # Menu key, Shift+F10: under the selected folder
            r = Gdk.Rectangle()
            r.x, r.y, r.width, r.height = self.tree.selected_rect()
            m.popup_at_rect(self.tree.get_bin_window(), r, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def _fill_sendto(self, m, sel):
        uris = [it.gfile.get_uri() for it in sel if it.gfile is not None and it.kind in ('file', 'launcher')]
        for name, icon, entry in sendto.entries():
            self._mi(m, name.replace('_', '__'), lambda e=entry: sendto.send(self.app, self, e, uris), sensitive=bool(uris), icon=icon)

    def _eject(self, obj):
        op = Gtk.MountOperation.new(self)

        def done(o, res):
            try:
                o.eject_with_operation_finish(res)
            except GLib.Error as e:
                if not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.FAILED_HANDLED):
                    msgbox(self, 'Cannot Eject Volume', "An error was encountered trying to eject '%s'."
                           % (o.get_name() or 'Removable Disk'), 'dialog-error')
        obj.eject_with_operation(Gio.MountUnmountFlags.NONE, op, None, done)

    # ------------------------------------------------------------------------------ misc tools
    def _search(self, where=None):
        """F3: the Search bar of this window. Search... of a folder's menu: a window of its own that looks in that folder"""
        if where is None:
            self.set_search(True)
        else:
            self.app.open_search(folder=ns.path_of(where))

    def _history_bar(self):
        self.set_history(not self.hist_on)

    def _map_drive(self):
        p = ns.path_of(self.uri) if self.uri else None
        self.app.run_cmd(['paneless-cpl2', 'mapdrive'] + ([self.uri] if p is None and (self.uri or '').startswith('smb://') else []))

    def _folder_options(self):
        # shell2/: the full Win2K Folder Options (General/View/File Types/Offline Files)
        import shutil, subprocess
        if shutil.which('paneless-folderoptions'):
            cmd = ['paneless-folderoptions']
            if getattr(self, 'view', None) is not None and self.uri and not self.uri.startswith('trash:'):
                cmd += ['--current-view', self.view.mode]     # enables "Like Current Folder"
            subprocess.Popen(cmd, start_new_session=True)
            return
        dlg = Gtk.Dialog(title='Folder Options', transient_for=self, modal=True)
        dlg.set_resizable(False)
        nb = Gtk.Notebook()
        nb.set_margin_start(6); nb.set_margin_end(6); nb.set_margin_top(6)
        dlg.get_content_area().pack_start(nb, True, True, 0)
        g = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        g.set_margin_start(12); g.set_margin_end(12); g.set_margin_top(12); g.set_margin_bottom(12)

        def group(title, opts, active):
            fr = Gtk.Frame(label=title)
            b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            b.set_margin_start(10); b.set_margin_top(6); b.set_margin_bottom(8)
            rb = None
            out = []
            for i, o in enumerate(opts):
                rb = Gtk.RadioButton.new_with_mnemonic_from_widget(rb, o)
                rb.set_active(i == active)
                b.pack_start(rb, False, False, 0)
                out.append(rb)
            fr.add(b)
            g.pack_start(fr, False, False, 0)
            return out
        wv = group('Web View', ['Enable Web content in _folders', 'Use Windows class_ic folders'],
                   0 if self.app.webview_on else 1)
        group('Browse Folders', ['Open each folder in the sa_me window', 'Open each folder in its own _window'], 0)
        group('Click items as follows', ['_Single-click to open an item (point to select)',
                                         '_Double-click to open an item (single-click to select)'], 1)
        nb.append_page(g, Gtk.Label(label='General'))
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        v.set_margin_start(12); v.set_margin_end(12); v.set_margin_top(12); v.set_margin_bottom(12)
        v.pack_start(Gtk.Label(label='Advanced settings:', xalign=0), False, False, 0)
        sh_hide = Gtk.RadioButton.new_with_mnemonic(None, "Do not show hidden files and folders")
        sh_show = Gtk.RadioButton.new_with_mnemonic_from_widget(sh_hide, "Show hidden files and folders")
        (sh_show if self.app.show_hidden else sh_hide).set_active(True)
        v.pack_start(sh_hide, False, False, 0)
        v.pack_start(sh_show, False, False, 0)
        nb.append_page(v, Gtk.Label(label='View'))
        for lbl, r in (('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL),
                       ('_Apply', Gtk.ResponseType.APPLY)):
            dlg.add_button(lbl, r).set_size_request(75, 23)
        dlg.show_all()
        while True:
            r = dlg.run()
            if r in (Gtk.ResponseType.OK, Gtk.ResponseType.APPLY):
                self.app.webview_on = wv[0].get_active()
                self.app.show_hidden = sh_show.get_active()
                self.app.save_bars()
                for w in self.app.windows():
                    w._update_webview_visibility()
                    w.refresh(keep=True)
            if r != Gtk.ResponseType.APPLY:
                break
        dlg.destroy()

    def _ensure_favorites(self):
        try:
            os.makedirs(ns.FAVORITES, exist_ok=True)
            return True
        except OSError:
            return False

    def _add_favorite(self):
        if not self._ensure_favorites():
            return
        self.app.run_cmd(['paneless-cpl2', 'addfavorite', self.uri, ns.display_name(self.uri)])

    def _open_favorite(self, p):
        if p.endswith('.desktop'):
            de = ns.read_desktop(p)
            u = de.get('URL')
            if u:
                if u.startswith(('file:', 'shell:', 'trash:')):
                    self.navigate(u)
                else:
                    self.app.open_uri_external(u)
                return
            self.app.launch_desktop(p, self)
        else:
            self.app.launch_file(Gio.File.new_for_path(p), self)

    # ------------------------------------------------------------------------------ keys
    def _view_key(self, w, ev):
        return False

    def _win_key(self, w, ev):
        k = ev.keyval
        st = ev.state & Gtk.accelerator_get_default_mod_mask()
        ctrl = st == Gdk.ModifierType.CONTROL_MASK
        alt = st == Gdk.ModifierType.MOD1_MASK
        shift = st == Gdk.ModifierType.SHIFT_MASK
        focus = self.get_focus()
        in_entry = isinstance(focus, (Gtk.Entry, Gtk.TextView))
        if alt and k == Gdk.KEY_Left:
            self.go_back(); return True
        if alt and k == Gdk.KEY_Right:
            self.go_forward(); return True
        if alt and k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.properties(); return True
        if alt and k == Gdk.KEY_d:
            self.address.entry.grab_focus(); self.address.entry.select_region(0, -1); return True
        if self.find_on and focus is not None and focus.is_ancestor(self.find_bar):
            if k == Gdk.KEY_Escape and not st and self.find.searcher is not None:
                self.find.stop()
                return True
            if not in_entry and (not st or shift) and k not in (Gdk.KEY_F3, Gdk.KEY_F5, Gdk.KEY_F6, Gdk.KEY_F11):
                return self.propagate_key_event(ev)       # its boxes and buttons: nothing here is for the files
        if (k in (Gdk.KEY_F6, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) and (not st or shift) and
                (not in_entry or focus is self.address.entry)):
            # Tab / F6: Address bar -> Folders -> files (Shift: backwards)
            ring = [x for x in (self.address.entry, self.tree, self.view) if x.get_mapped()]
            if ring:
                j = ring.index(focus) if focus in ring else len(ring) - 1
                n = ring[(j + (-1 if shift else 1)) % len(ring)]
                n.grab_focus()
                if n is self.address.entry:
                    n.select_region(0, -1)
                elif n is self.view and not self.view.sel and self.view.items and self.view.focus < 0:
                    self.view.focus = 0
                    self.view.queue_draw()
                return True
        if in_entry:
            if k == Gdk.KEY_Escape and focus is self.address.entry:
                self.address.set_location(self.uri)
                self.view.grab_focus()
                return True
            # Address bar and rename box: the editing keys belong to the text. Without this the menu's shortcuts
            # (Edit > Cut, Copy, Paste, Select All, Undo) win and act on the files behind the box.
            if self.propagate_key_event(ev):
                return True
            return ((ctrl and k in (Gdk.KEY_x, Gdk.KEY_X, Gdk.KEY_c, Gdk.KEY_C, Gdk.KEY_v, Gdk.KEY_V, Gdk.KEY_a, Gdk.KEY_A,
                                    Gdk.KEY_z, Gdk.KEY_Z, Gdk.KEY_Insert)) or
                    (k in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete, Gdk.KEY_Insert) and (not st or shift)))
        if k == Gdk.KEY_Escape and not st and self.app.clip.cut_uris:
            self.app.clip.set([], False); return True             # what was cut is not cut any more
        if k == Gdk.KEY_BackSpace and not st:
            self.go_up(); return True
        if k == Gdk.KEY_F2 and not st:
            self.rename_selected(); return True
        if k == Gdk.KEY_F5 and not st:
            self.refresh(keep=True); return True
        if k == Gdk.KEY_F4 and not st:
            self.address._popup_tree(None); return True
        if k == Gdk.KEY_F3 and not st:
            P.on('NoFind') or self._search(); return True
        if k == Gdk.KEY_F11 and not st:     # View > Full Screen
            self._full_screen(); return True
        if k == Gdk.KEY_F1 and not st:
            self.app.run_cmd(['paneless-help']); return True
        if (k in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete) and not st) or (ctrl and k in (Gdk.KEY_d, Gdk.KEY_D)):
            self.delete_selected(False); return True
        if k == Gdk.KEY_Delete and shift:
            self.delete_selected(True); return True
        if ctrl and k in (Gdk.KEY_w, Gdk.KEY_W):
            self.close(); return True
        if ctrl and k in (Gdk.KEY_c, Gdk.KEY_C, Gdk.KEY_Insert):
            self.copy(); return True
        if ctrl and k in (Gdk.KEY_x, Gdk.KEY_X):
            self.cut(); return True
        if ctrl and k in (Gdk.KEY_v, Gdk.KEY_V):
            self.paste(); return True
        if shift and k == Gdk.KEY_Insert:
            self.paste(); return True
        if ctrl and k in (Gdk.KEY_z, Gdk.KEY_Z):
            self.ops.do_undo(self); return True
        if ctrl and k in (Gdk.KEY_a, Gdk.KEY_A):
            self.select_all(); return True
        if ctrl and k in (Gdk.KEY_e, Gdk.KEY_E, Gdk.KEY_f, Gdk.KEY_F):
            P.on('NoFind') or self._search(); return True
        return False

    def _on_close(self, *a):
        self._save_view_state()
        self.model.cancel()
        w, h = self.get_size()
        self.app.remember_size(w, h, self.is_maximized())
        return False


def _attrs(it):
    p = it.path
    if not p:
        return '(normal)'
    out = []
    try:
        if not os.access(p, os.W_OK):
            out.append('Read-only')
    except OSError:
        pass
    if it.hidden:
        out.append('Hidden')
    if efs.encrypted(p):
        out.append('Encrypted')
    return ', '.join(out) if out else '(normal)'


def _deleted(it):
    from views import cell_text
    return cell_text(it, 'deleted')


def _empty_bmp():
    import struct
    # 1x1 white 24-bit BMP, like the Win2K "New Bitmap Image" (0 bytes there; Paint needs a valid one here)
    px = b'\xff\xff\xff\x00'
    hdr = struct.pack('<2sIHHI', b'BM', 14 + 40 + len(px), 0, 0, 54)
    dib = struct.pack('<IiiHHIIiiII', 40, 1, 1, 1, 24, 0, len(px), 2835, 2835, 0, 0)
    return hdr + dib + px


def _empty_wav():
    import struct
    return struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36, b'WAVE', b'fmt ', 16, 1, 1, 22050, 22050, 1, 8, b'data', 0)


# =================================================================================================
DBUS_XML = """
<node>
  <interface name="org.freedesktop.FileManager1">
    <method name="ShowFolders"><arg type="as" name="URIs" direction="in"/><arg type="s" name="StartupId" direction="in"/></method>
    <method name="ShowItems"><arg type="as" name="URIs" direction="in"/><arg type="s" name="StartupId" direction="in"/></method>
    <method name="ShowItemProperties"><arg type="as" name="URIs" direction="in"/><arg type="s" name="StartupId" direction="in"/></method>
  </interface>
</node>
"""
XFCE_XML = """
<node>
  <interface name="org.xfce.FileManager">
    <method name="DisplayFolder"><arg type="s" name="uri" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="DisplayFolderAndSelect"><arg type="s" name="uri" direction="in"/><arg type="s" name="filename" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="DisplayFileProperties"><arg type="s" name="uri" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="Launch"><arg type="s" name="uri" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="LaunchFiles"><arg type="s" name="working_directory" direction="in"/><arg type="as" name="filenames" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="Execute"><arg type="s" name="working_directory" direction="in"/><arg type="s" name="uri" direction="in"/><arg type="as" name="files" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="DisplayPreferencesDialog"><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="CopyTo"><arg type="s" name="working_directory" direction="in"/><arg type="as" name="source_filenames" direction="in"/><arg type="as" name="target_filenames" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="CopyInto"><arg type="s" name="working_directory" direction="in"/><arg type="as" name="source_filenames" direction="in"/><arg type="s" name="target_filename" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="MoveInto"><arg type="s" name="working_directory" direction="in"/><arg type="as" name="source_filenames" direction="in"/><arg type="s" name="target_filename" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="LinkInto"><arg type="s" name="working_directory" direction="in"/><arg type="as" name="source_filenames" direction="in"/><arg type="s" name="target_filename" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="UnlinkFiles"><arg type="s" name="working_directory" direction="in"/><arg type="as" name="filenames" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="RenameFile"><arg type="s" name="uri" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="CreateFile"><arg type="s" name="parent_directory" direction="in"/><arg type="s" name="content_type" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="CreateFileFromTemplate"><arg type="s" name="parent_directory" direction="in"/><arg type="s" name="template_uri" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="DisplayChooserDialog"><arg type="s" name="uri" direction="in"/><arg type="b" name="open" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="BulkRename"><arg type="s" name="working_directory" direction="in"/><arg type="as" name="filenames" direction="in"/><arg type="b" name="standalone" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
  </interface>
  <interface name="org.xfce.Trash">
    <method name="DisplayTrash"><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="EmptyTrash"><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="MoveToTrash"><arg type="as" name="filenames" direction="in"/><arg type="s" name="display" direction="in"/><arg type="s" name="startup_id" direction="in"/></method>
    <method name="QueryTrash"><arg type="b" name="full" direction="out"/></method>
    <signal name="TrashChanged"><arg type="b" name="full"/></signal>
  </interface>
</node>
"""


def _to_uri(s, wd=None):
    if '://' in s or s.startswith(('trash:', 'shell:', 'computer:', 'network:')):
        return s
    if wd and not s.startswith('/'):
        s = os.path.join(Gio.File.new_for_commandline_arg(wd).get_path() or wd, s)
    return Gio.File.new_for_path(s).get_uri()


class ExplorerApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.add_main_option('select', ord('s'), GLib.OptionFlags.NONE, GLib.OptionArg.STRING, 'Select FILE', 'FILE')
        self.add_main_option('start', 0, GLib.OptionFlags.HIDDEN, GLib.OptionArg.STRING, 'Run a command minimized or maximized', 'HOW')
        self.add_main_option('send', 0, GLib.OptionFlags.HIDDEN, GLib.OptionArg.STRING, 'Send files', 'WHERE')
        self.add_main_option('shortcut', 0, GLib.OptionFlags.HIDDEN, GLib.OptionArg.STRING, 'Start a shortcut', 'FILE')
        self.add_main_option('properties', ord('p'), GLib.OptionFlags.NONE, GLib.OptionArg.STRING, 'Properties of FILE', 'FILE')
        self.add_main_option('explore', ord('e'), GLib.OptionFlags.NONE, GLib.OptionArg.NONE, 'Show the Folders tree', None)
        self.add_main_option('search', 0, GLib.OptionFlags.HIDDEN, GLib.OptionArg.NONE, 'Search Results', None)
        self.add_main_option('now', 0, GLib.OptionFlags.HIDDEN, GLib.OptionArg.NONE, 'Search at once', None)
        self.add_main_option('computers', 0, GLib.OptionFlags.HIDDEN, GLib.OptionArg.NONE, 'Search for computers', None)
        for o in ('named', 'containing'):
            self.add_main_option(o, 0, GLib.OptionFlags.HIDDEN, GLib.OptionArg.STRING, 'Search', 'TEXT')
        self.add_main_option('daemon', 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE, 'Run in the background', None)
        self.add_main_option('folder-options', 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             'Show Tools > Folder Options (Control Panel applet)', None)
        # D-Bus activated (--gapplication-service): stay up long enough to receive the call
        self.set_inactivity_timeout(10000)
        self.conf = load_conf()
        self._conf_timer = 0
        self.bars = {'tb': True, 'addr': True, 'status': True}
        self.webview_on = True
        self.show_hidden = False
        self._size, self.maximized = [600, 440], False
        g = self.conf.get('__global__', {})
        self.bars.update(g.get('bars', {}))
        self.webview_on = g.get('webview', True)
        self.show_hidden = g.get('hidden', False)
        self._size = g.get('size', self._size)
        self.maximized = bool(g.get('maximized', False))
        self.load_options()
        act = Gio.SimpleAction.new('reload-options', None)
        act.connect('activate', lambda *a: self.reload_options())
        self.add_action(act)
        # the desktop (deskmenu): Ctrl+Z there undoes the last file operation; its in-place renames are reported here
        act = Gio.SimpleAction.new('undo', None)
        act.connect('activate', lambda *a: self.ops.do_undo(None))
        self.add_action(act)
        self._undo_hold = False                  # Undo outlives the window it was done in: stay while there is something to undo
        act = Gio.SimpleAction.new('renamed', GLib.VariantType.new('(ss)'))
        act.connect('activate', lambda _a, v: self._desktop_renamed(*v.unpack()))
        self.add_action(act)
        self._reg_ids = []
        self._names = []

    def _keep_undo(self):
        want = bool(self.ops.undo or self.clip._uris)        # nor what was cut or copied
        if want != self._undo_hold:
            self._undo_hold = want
            self.hold() if want else self.release()

    # ---- Folder Options (shell2/ paneless-folderoptions, ~/.config/paneless/folder-options.ini)
    def load_options(self):
        o = load_folder_options()
        b = lambda k, d: (o.get(k, '').lower() in ('true', '1', 'yes')) if k in o else d
        self.have_options = bool(o)
        if o:
            self.webview_on = b('web_view', self.webview_on)
            self.show_hidden = b('show_hidden', self.show_hidden)
        self.opt_hide_ext = b('hide_extensions', True)
        self.opt_hide_protected = b('hide_protected', True)
        self.opt_full_path_address = b('full_path_address', False)
        self.opt_full_path_title = b('full_path_title', False)
        self.opt_single_click = b('single_click', False)
        self.opt_underline_always = b('underline_always', True)
        self.opt_browse_new_window = b('browse_new_window', False)
        self.opt_infotips = b('show_infotips', True)
        self.opt_remember_views = b('remember_views', True)
        self.opt_like_view = o.get('like_current_folder', '') or ''
        if self.opt_like_view not in (LARGE, SMALL, LIST, DETAILS, THUMBS):
            self.opt_like_view = ''
        M.HIDE_EXT = self.opt_hide_ext

    def mode_for(self, uri):
        trash = uri.startswith('trash:')
        st = (self.conf.get(uri) or {}) if self.opt_remember_views else {}
        if st.get('mode'):
            return st['mode']
        if trash or uri == ns.FOUND:
            return DETAILS
        if uri.startswith('file:') and ns.path_of(uri):
            import briefcase
            if briefcase.home_of(ns.path_of(uri)):
                return DETAILS
        return self.opt_like_view or ns.VFOLDERS.get(uri, {}).get('view') or LARGE

    def reload_options(self):
        old_like = self.opt_like_view
        self.load_options()
        # "Reset All Folders" deletes views.json: re-read it, keeping the window geometry/bars
        g = self.conf.get('__global__')
        fresh = load_conf()
        self.conf.clear()
        self.conf.update(fresh)
        if g is not None:
            self.conf['__global__'] = g
        if self.opt_like_view and self.opt_like_view != old_like:
            # "Like Current Folder": every folder takes that view (Recycle Bin keeps Details)
            for k in [k for k in self.conf if k != '__global__']:
                self.conf[k].pop('mode', None)
        self.save_bars()
        for w in self.get_windows():
            if hasattr(w, 'apply_options'):
                w.apply_options()

    # ---- config
    def default_size(self):
        return tuple(self._size)

    def remember_size(self, w, h, maximized=False):
        self.maximized = maximized
        if not maximized:                # the size to go back to stays
            self._size = [w, h]
        self.save_bars()

    def save_bars(self):
        self.conf['__global__'] = {'bars': self.bars, 'webview': self.webview_on, 'hidden': self.show_hidden,
                                   'size': self._size, 'maximized': self.maximized}
        self.conf_dirty()

    def conf_dirty(self):
        if not self._conf_timer:
            self._conf_timer = GLib.timeout_add(300, self._flush_conf)

    def _flush_conf(self):
        self._conf_timer = 0
        save_conf(self.conf)
        return False

    def _ending(self):
        if self._conf_timer:
            save_conf(self.conf)
        self.quit()
        return False

    def windows(self):
        return [w for w in self.get_windows() if isinstance(w, ExplorerWindow)]

    # ---- lifecycle
    def do_dbus_register(self, conn, path):
        sendto.register(self, conn)             # before the name is taken: the desktop's call may be what starts this process
        return Gtk.Application.do_dbus_register(self, conn, path)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self.asked_shares = set()
        try:                                             # Offline Files: a server went away or came back, something was synchronized
            Gio.bus_get_sync(Gio.BusType.SESSION, None).signal_subscribe(None, 'org.paneless.OfflineFiles', 'Changed', '/org/paneless/OfflineFiles', None, 0,
                                                                         lambda *_: ns.touched())
        except GLib.Error:
            pass
        self.ops = fileops.Ops()
        self.ops.connect('undo-changed', lambda o: self._keep_undo())
        self.clip = fileops.Clip()
        self.clip.changed = self._clip_changed
        Gtk.IconTheme.get_default().connect('changed', lambda *a: D.clear_icon_cache())
        self._own_names()
        # Recycle Bin empty <-> full: an event, no polling
        self._trash_timer = 0
        self._trash_mon = Gio.File.new_for_uri(ns.TRASH).monitor_directory(0, None)
        self._trash_mon.connect('changed', self._trash_event)
        # discs and sticks: the Folders tree follows (the file list has its own handler)
        self._drives_timer = 0
        for sig in ns.DRIVES.SIGNALS:
            ns.DRIVES.monitor.connect(sig, self._drives_event)
        ns.DRIVES.monitor.connect('mount-removed', self._drive_gone)
        self._drives_event()
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, 15, self._ending)              # log off right after a change: it is still kept

    def _clip_changed(self):
        for w in self.windows():                # what is cut is pale in every window
            w.view.set_cut(self.clip.cut_uris)
            w.tree.cut = self.clip.cut_uris
            w.tree.queue_draw()
            w.menus_dirty()
        self._keep_undo()

    def _trash_event(self, *a):
        if not self._trash_timer:       # deleting many files gives many events
            self._trash_timer = GLib.timeout_add(200, self._trash_changed)

    def _drive_gone(self, _monitor, mount):
        """a stick was stopped or pulled out: its windows close, as in Windows; they went on showing files that are not there any more"""
        root = mount.get_root().get_path()
        if not root or root == '/' or os.path.ismount(root):
            return
        for w in self.windows():
            p = ns.path_of(w.uri) if isinstance(w, ExplorerWindow) and w.uri else None
            if p and (p == root or p.startswith(root + '/')):
                if w.folders_on:                # with the Folders bar the window stays, at My Computer
                    w.back = [u for u in w.back if not (ns.path_of(u) or '').startswith(root)]
                    w.navigate(ns.MYCOMPUTER, record=False)
                else:
                    w.close()

    def _drives_event(self, *a):
        if not self._drives_timer:
            self._drives_timer = GLib.timeout_add(300, self._drives_changed)

    def _drives_changed(self):
        self._drives_timer = 0
        discs.look()
        for w in self.windows():
            w.tree.refresh_drives()
        return False

    def _trash_changed(self):
        self._trash_timer = 0
        full = ns.trash_count() > 0
        for w in self.windows():
            w.trash_changed()
        try:            # the desktop icon: paneless-tray does this for the home drive, here also for removable ones
            if '/usr/lib/paneless' not in sys.path:
                sys.path.append('/usr/lib/paneless')
            import recyclebin
            recyclebin.update(full)
        except ImportError:
            pass
        conn = self.get_dbus_connection()
        if conn is not None:
            conn.emit_signal(None, '/org/xfce/FileManager', 'org.xfce.Trash', 'TrashChanged',
                             GLib.Variant('(b)', (full,)))
        return False

    def do_shutdown(self):
        save_conf(self.conf)
        Gtk.Application.do_shutdown(self)

    def do_activate(self):
        self.open_window(ns.MYCOMPUTER)

    def do_command_line(self, cmdline):
        opts = cmdline.get_options_dict().end().unpack()
        args = cmdline.get_arguments()[1:]
        cwd = cmdline.get_cwd()
        if opts.get('daemon'):
            self.hold()
            return 0
        if opts.get('folder-options'):
            self.folder_options()
            return 0
        if opts.get('start'):                           # --start=min|max -- command: a shortcut with Run: Minimized or Maximized
            try:
                launching.start(self, [a for a in args if a != '--'], opts['start'], cwd)
            except (GLib.Error, IndexError) as e:
                msgbox(None, (args or [''])[-1], "Cannot find the file '%s' (or one of its components). Make sure the path and filename are "
                       "correct and that all required libraries are available." % (args or [''])[-1], 'dialog-error')
            return 0
        if opts.get('send'):                            # files dropped on one of our entries in the SendTo folder
            sendto.special(self, None, opts['send'], [_to_uri(a, cwd) for a in args])
            return 0
        if opts.get('shortcut'):                        # the shortcut key of a shortcut was pressed
            p = launching.find_shortcut(opts['shortcut'])
            if p:
                self.launch_desktop(p, None)
            return 0
        if opts.get('search'):
            a = args[0] if args else None
            if opts.get('computers'):
                self.open_search(computers=a or '')
            else:
                f = cmdline.create_file_for_arg(a).get_path() if a else None
                self.open_search(folder=f, named=opts.get('named', ''), containing=opts.get('containing', ''), now=bool(opts.get('now')))
            return 0
        if opts.get('properties'):
            f = cmdline.create_file_for_arg(opts['properties'])
            self.show_properties([f.get_uri()])
            return 0
        explore = bool(opts.get('explore'))
        select = opts.get('select')
        # explorer.exe syntax: /e,C:\path  /select,C:\file  /n
        loc = None
        for a in args:
            low = a.lower()
            if low.startswith('/e,') or low == '/e':
                explore = True
                a = a[3:] if ',' in a else ''
                if not a:
                    continue
            elif low.startswith('/select,'):
                select = a[8:]
                continue
            elif low in ('/n', '/root', '/separate'):
                continue
            loc = a
        if select:
            su = ns.parse_address(select) if re_win(select) else cmdline.create_file_for_arg(select).get_uri()
            par = Gio.File.new_for_uri(su).get_parent()
            self.open_window(par.get_uri() if par else ns.MYCOMPUTER, explore=explore, select=su)
            return 0
        if loc is None:
            self.open_window(ns.MYCOMPUTER if not explore else Gio.File.new_for_path(ns.DOCS).get_uri(),
                             explore=explore)
            return 0
        self.open_window(self.resolve_arg(loc, cwd), explore=explore)
        return 0

    def folder_options(self):
        w = self.windows()[0] if self.windows() else None
        if w is None:
            # a hidden owner window keeps the dialog modal-free and the app alive while it is open
            w = ExplorerWindow(self, ns.CONTROLPANEL)
            w.hide()
            w._folder_options()
            w.destroy()
        else:
            w._folder_options()

    def resolve_arg(self, a, cwd=None):
        u = ns.alias_uri(a.lower())          # printers, ncpa.cpl, ::{class id}
        if u and not os.path.exists(os.path.join(cwd or os.getcwd(), a)):
            return u
        alias = {'mycomputer': ns.MYCOMPUTER, 'computer': ns.MYCOMPUTER, 'mydocs': Gio.File.new_for_path(ns.DOCS).get_uri(),
                 'documents': Gio.File.new_for_path(ns.DOCS).get_uri(), 'recycle': ns.TRASH, 'trash': ns.TRASH,
                 'controlpanel': ns.CONTROLPANEL, 'control': ns.CONTROLPANEL, 'network': ns.NETWORK,
                 'desktop': ns.DESKTOP, 'c': 'file:///', 'c:': 'file:///', 'mypictures': Gio.File.new_for_path(ns.PICS).get_uri(),
                 'favorites': Gio.File.new_for_path(ns.FAVORITES).get_uri(),
                 '::{20d04fe0-3aea-1069-a2d8-08002b30309d}': ns.MYCOMPUTER,
                 '::{645ff040-5081-101b-9f08-00aa002f954e}': ns.TRASH}
        k = a.lower()
        if k in alias:
            return alias[k]
        if re_win(a) or a.startswith('%'):
            u = ns.parse_address(a)
            if u:
                return u
            if re_win(a):                    # a drive that is not open yet (E:), or none at all: never a file "E:" in this folder
                return 'drive:' + a[0].upper()
        if '://' in a or a.startswith(('trash:', 'shell:', 'computer:', 'network:')):
            return ns.norm_uri(a)
        p = a if a.startswith('/') else os.path.join(cwd or os.getcwd(), a)
        return Gio.File.new_for_path(os.path.normpath(p)).get_uri()

    def open_window(self, uri, explore=False, select=None):
        if uri.startswith('drive:'):         # opens it in the My Computer window: asks for a disc or a password if need be
            w = self.open_window(ns.MYCOMPUTER, explore=explore)
            GLib.idle_add(lambda: w.navigate(uri) and False)
            return w
        uri = ns.norm_uri(uri)
        # a file (not a folder): open its folder with the file selected, like explorer.exe
        if uri.startswith('file:'):
            gf = Gio.File.new_for_uri(uri)
            try:
                if gf.query_file_type(0, None) not in (Gio.FileType.DIRECTORY, Gio.FileType.UNKNOWN):
                    select = uri
                    par = gf.get_parent()
                    uri = par.get_uri() if par else uri
            except Exception:
                pass
        if select is None:
            uri = ns.vfolder_at(uri)
        if ns.closed(uri):
            P.refuse()
            return None
        if uri in ns.VFOLDERS and not self.virtual_ready(uri):
            return None
        w = ExplorerWindow(self, uri, explore=explore, select=select)
        w.present()
        return w

    def open_search(self, **how):
        w = ExplorerWindow(self, ns.FOUND)
        w.present()
        w.set_search(True, **{'folder': None, **how})
        return w

    def virtual_ready(self, uri):
        """Can this virtual folder be shown? If not, its stand-alone window is started instead."""
        try:
            import shellfolders
            shellfolders.get(uri)
            return True
        except Exception as e:
            print('paneless-explorer: %s: %s: %s' % (uri, type(e).__name__, e), file=sys.stderr, flush=True)
        self.virtual_fallback(uri)
        return False

    def virtual_fallback(self, uri):
        argv = shlex.split(ns.VFOLDERS[uri].get('fallback_exec') or '')
        if argv:
            self.run_cmd(argv)

    # ---- launching
    _stamp = 0          # X time of the click on the desktop that a D-Bus call stands for

    def launch_context(self):
        """Start-up notification with the time of the click. Without one it says TIME0, which marco takes as "do not
        activate": the new program's window stays behind, unfocused."""
        ctx = Gdk.Display.get_default().get_app_launch_context()
        t = Gtk.get_current_event_time() or self._stamp
        if not t:
            try:
                from gi.repository import GdkX11
                w = Gtk.Window(type=Gtk.WindowType.POPUP)
                w.add_events(Gdk.EventMask.PROPERTY_CHANGE_MASK)
                w.realize()
                t = GdkX11.x11_get_server_time(w.get_window())
                w.destroy()
            except (ImportError, TypeError):
                pass
        ctx.set_timestamp(t)
        return ctx

    def run_cmd(self, argv):
        if argv[0] == WINE_RUN and not P.may_run(argv):
            return P.refuse()
        try:
            GLib.spawn_async(argv, flags=GLib.SpawnFlags.SEARCH_PATH)
        except GLib.Error:
            pass

    def open_uri_external(self, uri):
        try:
            Gio.AppInfo.launch_default_for_uri(uri, None)
        except GLib.Error:
            self.run_cmd(['exo-open', uri])

    def launch_ncpa(self):
        if 'shell:ncpa' in ns.VFOLDERS:
            self.open_window('shell:ncpa')
            return
        # network/ ships the standalone "Network and Dial-up Connections" folder window
        if GLib.find_program_in_path('paneless-ncpa'):
            self.run_cmd(['paneless-ncpa'])
        else:
            self.launch_cpl('ncpa')

    def launch_cpl(self, name):
        p = os.path.join(ns.CPL_DIR, name + '.desktop')
        if os.path.exists(p):
            self.launch_desktop(p, None)

    def drop_on_desktop_icon(self, path, uris, win):
        """Files dropped on an icon of the desktop (xfdesktop hands them over with the icon): the Recycle Bin and My Documents
        take them, a program opens them. False: not for us, only start the icon."""
        cmd = ns.read_desktop(path).get('Exec', '')
        if _re.search(r'paneless-explorer (recycle|trash)\b|trash:///', cmd):
            files = [Gio.File.new_for_uri(u) for u in uris]
            items = [Item(f.get_uri(), ns.shortcut_name(f), f, is_dir=f.query_file_type(0, None) == Gio.FileType.DIRECTORY)
                     for f in files]
            gone = fileops.no_bin(files)
            files = [it.gfile for it in self.ops.confirm_delete(win, items, gone)]
            if files:
                (self.ops.delete if gone else self.ops.trash)(win, files)
            return True
        if _re.search(r'paneless-explorer (mydocs|documents)\b|xdg-user-dir DOCUMENTS', cmd):
            docs = Gio.File.new_for_path(ns.DOCS)

            def disk(f):
                try:
                    return f.query_info('id::filesystem', 0, None).get_attribute_string('id::filesystem')
                except GLib.Error:
                    return None
            here = disk(docs)
            near = [u for u in uris if disk(Gio.File.new_for_uri(u).get_parent() or docs) == here]
            # as everywhere: moved on the same drive, copied from another
            for act, some in (('move', near), ('copy', [u for u in uris if u not in near])):
                if some:
                    self.ops.transfer(win, some, docs.get_uri(), act)
            return True
        if _re.search(r'paneless-explorer \S|computer:///|network:///', cmd):      # My Computer, My Network Places: nothing to drop on
            return True
        try:
            app = shortcuts.app(path)
            if app is None or not (app.supports_files() or app.supports_uris()):
                return False
            app.launch_uris(uris, self.launch_context())
            return True
        except (TypeError, GLib.Error):
            return False

    def open_files_with(self, uri, uris, parent):
        """files dropped on a program or on a shortcut to one"""
        p = ns.path_of(uri)
        try:
            if p.endswith('.desktop'):
                if not self.may_start(p, parent) or not P.may_launch(shortcuts.app(p), parent):
                    return
                shortcuts.app(p).launch_uris(uris, self.launch_context())
            elif os.path.exists(WINE_RUN):
                self.run_cmd([WINE_RUN, 'open', os.path.realpath(p)] + [ns.path_of(u) or u for u in uris])
        except (TypeError, GLib.Error) as e:
            msgbox(parent, ns.shortcut_name(Gio.File.new_for_uri(uri)), getattr(e, 'message', str(e)), 'dialog-error')

    def may_start(self, path, parent):
        """A shortcut can call itself "Invoice.pdf", have any picture and start any command.  One that came from outside (a download, a
        stick, an archive) is asked about once; those of the system, of installed programs and the user's own start at once."""
        if shortcuts.known(path):
            return True
        de = ns.read_desktop(path)
        cmd = shortcuts.command(path)                                    # read the way it is started: a file may hold the line twice
        r = msgbox(parent, 'Open File', "The shortcut '%s' is not known to this computer. It starts this command:\n\n%s\n\n"
                   'Some files can harm your computer. If you do not trust the source of this shortcut, do not open it.\n\nDo you want to open it?'
                   % (' '.join((de.get('Name') or os.path.basename(path)).split())[:80], cmd if len(cmd) < 300 else cmd[:300] + ' ...'),
                   'dialog-warning', (fileops.YES, fileops.NO), fileops.NO, asks=True)
        if r != fileops.YES:
            return False
        shortcuts.trust(path)
        return True

    def launch_desktop(self, path, parent):
        de = ns.read_desktop(path)
        if de.get('Type') == 'Link' and de.get('URL'):
            u = de['URL']
            if u.startswith(('file:', 'shell:', 'trash:')):
                g = ns.gfile_for(ns.norm_uri(u))
                try:
                    if g is None or g.query_file_type(0, None) == Gio.FileType.DIRECTORY:
                        parent.navigate(u) if parent is not None else self.open_window(u)
                        return
                except Exception:
                    pass
            if u.startswith(('smb:', 'dav:', 'davs:', 'ftp:', 'ftps:', 'sftp:', 'nfs:')):      # a network place: connect, then open
                self.run_cmd(['paneless-cpl2', 'openplace', u])
                return
            self.open_uri_external(u)
            return
        try:
            app = shortcuts.app(path)
        except TypeError:
            app = None
        if app is None:                         # the program is gone (removed, or its drive is not there)
            what = (de.get('TryExec') or de.get('Exec') or '').split()
            what = os.path.basename(what[0].strip('"')) if what else de.get('Name', '')
            msgbox(parent, 'Problem with Shortcut', "The item '%s' that this shortcut refers to has been changed or moved, "
                   "so this shortcut will no longer work properly." % what, 'dialog-warning')
            return
        if not P.may_launch(app, parent) or not self.may_start(path, parent):
            return
        ctx = self.launch_context()
        try:
            app.launch([], ctx)
        except GLib.Error as e:
            msgbox(parent, ns.read_desktop(path).get('Name', ''), str(e.message), 'dialog-error')

    def launch_file(self, gf, parent):
        try:
            info = gf.query_info('standard::content-type,access::can-execute,standard::name', 0, None)
        except GLib.Error as e:
            msgbox(parent, gf.get_basename(), 'Cannot find \'%s\'.' % gf.get_basename(), 'dialog-error')
            return
        name = info.get_name()
        ct = ns.file_type(info.get_content_type(), name)
        if name.endswith('.desktop'):
            self.launch_desktop(gf.get_path(), parent)
            return
        app = Gio.AppInfo.get_default_for_type(ct, False) if ct else None
        if app is None or exts.caution(name, app):
            self.open_with_file(gf, ct, parent, exts.caution(name, app))
            return
        if not P.may_launch(app, parent):
            return
        ctx = self.launch_context()
        try:
            app.launch([gf], ctx)
            openlist.opened([gf])
        except GLib.Error as e:
            msgbox(parent, gf.get_basename(), e.message, 'dialog-error')

    def open_with(self, item, parent):
        ct = item.info.get_content_type() if item.info else None
        self.open_with_file(item.gfile, ct, parent)

    def open_with_file(self, gf, ct, parent, caution=False):
        """Win2K 'Open With' dialog (Choose the program you want to use to open this file)."""
        import shutil, subprocess
        if gf.get_path() and shutil.which('paneless-openwith'):    # shell2/
            subprocess.Popen(['paneless-openwith'] + ['--caution'] * caution + [gf.get_path()], start_new_session=True)
            return
        d = Gtk.AppChooserDialog.new(parent, Gtk.DialogFlags.MODAL, gf)
        d.set_title('Open With')
        d.set_heading('Click the program you want to use to open the file \'%s\'.' % gf.get_basename())
        if d.run() == Gtk.ResponseType.OK:
            app = d.get_app_info()
            if app:
                try:
                    app.launch([gf], self.launch_context())
                except GLib.Error:
                    pass
        d.destroy()

    def print_file(self, item):
        self.print_paths([item.path] if item.path else [])

    def print_paths(self, paths):
        """prints on the default printer; without one lp fails silently, Windows says so (texts: comdlg32)"""
        def ready(p, res):
            try:
                out = p.communicate_utf8_finish(res)[1] or ''
            except GLib.Error:
                out = ''
            if 'device for ' in out:
                for f in paths:
                    self.run_cmd(['lp', '--', f])
            else:
                win = self.windows()[0] if self.windows() else None
                msgbox(win, 'Printing Error', 'Before you can print, you need to install a printer.\n'
                       'To do this, click Start, point to Settings, click Printers, and then double-click Add Printer.')
            self.release()
        if not paths:
            return
        self.hold()
        la = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        la.setenv('LC_ALL', 'C', True)
        try:
            la.spawnv(['lpstat', '-v']).communicate_utf8_async(None, None, ready)
        except GLib.Error:
            self.release()

    def set_wallpaper(self, item):
        if item.path and GLib.find_program_in_path('xfconf-query'):
            self.run_cmd(['sh', '-c', 'for p in $(xfconf-query -c xfce4-desktop -l | grep last-image); do '
                          'xfconf-query -c xfce4-desktop -p "$p" -s "$0"; done', item.path])

    def mail_files(self, uris):
        if GLib.find_program_in_path('xdg-email'):
            argv = ['xdg-email']
            for u in uris:
                argv += ['--attach', Gio.File.new_for_uri(u).get_path() or u]
            self.run_cmd(argv)

    def show_properties(self, uris, tab=None):
        from model import item_from_info
        items = []
        for u in uris:
            gf = Gio.File.new_for_uri(u)
            try:
                info = gf.query_info('standard::*,time::*,access::*', 0, None)
                items.append(item_from_info(gf.get_parent() or gf, info))
            except GLib.Error:
                pass
        if items:
            win = self.windows()[0] if self.windows() else None
            d = PropertiesDialog(win, items, ns.norm_uri(Gio.File.new_for_uri(uris[0]).get_parent().get_uri())
                                 if Gio.File.new_for_uri(uris[0]).get_parent() else None, tab)
            self.add_window(d)
            d.present()

    # ---- D-Bus services
    def _own_names(self):
        conn = self.get_dbus_connection()
        if conn is None:
            return
        n1 = Gio.DBusNodeInfo.new_for_xml(DBUS_XML)
        n2 = Gio.DBusNodeInfo.new_for_xml(XFCE_XML)
        try:
            self._reg_ids.append(conn.register_object('/org/freedesktop/FileManager1', n1.interfaces[0],
                                                      self._on_fm1, None, None))
            for iface in n2.interfaces:
                self._reg_ids.append(conn.register_object('/org/xfce/FileManager', iface, self._on_xfce, None, None))
        except GLib.Error:
            return
        for name in ('org.freedesktop.FileManager1', 'org.xfce.FileManager'):
            self._names.append(Gio.bus_own_name_on_connection(
                conn, name, Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT | Gio.BusNameOwnerFlags.REPLACE, None, None))

    def _on_fm1(self, conn, sender, path, iface, method, params, inv):
        args = params.unpack()
        uris = args[0]
        self._focus_new_windows()               # xfdesktop opens folders with ShowFolders, Firefox with ShowItems
        if method == 'ShowFolders':
            for u in uris:
                self.open_window(u)
        elif method == 'ShowItems':
            for u in uris:
                gf = Gio.File.new_for_uri(u)
                par = gf.get_parent()
                self.open_window(par.get_uri() if par else u, select=u)
        elif method == 'ShowItemProperties':
            self.show_properties(uris)
        inv.return_value(None)

    def _desktop_renamed(self, old, new):
        o, n = Gio.File.new_for_uri(old), Gio.File.new_for_uri(new)
        self.ops._set_undo('Undo Rename', lambda: n.move(o, Gio.FileCopyFlags.NO_FALLBACK_FOR_MOVE, None, None, None),
                           "Rename of '%s' to '%s'" % (o.get_basename(), n.get_basename()))

    def _focus_new_windows(self):
        """The desktop's commands run in this process. A window opened for one carries this process's last input time, older
        than the key or click on the desktop, so marco would leave it unfocused: activate it with the current time."""
        old = set(Gtk.Window.list_toplevels())
        left = [25]                             # marco ignores the call until it manages the window: repeat for up to 2 s

        def go():
            left[0] -= 1
            for w in Gtk.Window.list_toplevels():
                if w not in old and w.get_mapped() and w.get_window_type() == Gtk.WindowType.TOPLEVEL:
                    if w.is_active():
                        left[0] = 0
                        break
                    try:
                        from gi.repository import GdkX11
                        w.present_with_time(GdkX11.x11_get_server_time(w.get_window()))
                    except (ImportError, TypeError):
                        w.present()
            return left[0] > 0
        GLib.timeout_add(80, go)

    def _on_xfce(self, conn, sender, path, iface, method, params, inv):
        a = params.unpack()
        if method not in ('QueryTrash', 'CopyTo', 'CopyInto', 'MoveInto', 'LinkInto'):
            self._focus_new_windows()
        # started over D-Bus with no window of its own, this process would quit after 10 s: keep it (and its Undo) for a while
        self.hold()
        GLib.timeout_add_seconds(600, lambda: self.release() or False)
        win = self.windows()[0] if self.windows() else None
        # xfdesktop's startup_id is "_TIME<time of the click>"
        self._stamp = next((int(m.group(1)) for x in reversed(a) if isinstance(x, str)
                            for m in [_re.search(r'_TIME(\d+)$', x)] if m), 0)
        # these may ask the user something. The desktop waits 25 s for the answer and then shows "Timeout was reached": answer first
        answered = method in ('Launch', 'LaunchFiles', 'Execute', 'UnlinkFiles', 'MoveToTrash', 'EmptyTrash', 'DisplayChooserDialog',
                              'CopyTo', 'CopyInto', 'MoveInto', 'LinkInto')
        # the Start menu waits as long as it takes: it gave the item a file of its own and takes that back when "No" was the answer
        if method == 'MoveToTrash' and a[-1].startswith('startmenu'):
            answered = False
        if answered:
            inv.return_value(None)
        try:
            if method in ('DisplayFolder',):
                self.open_window(_to_uri(a[0]))
            elif method == 'DisplayFolderAndSelect':
                d = _to_uri(a[0])
                self.open_window(d, select=Gio.File.new_for_uri(d).get_child(a[1]).get_uri())
            elif method == 'DisplayFileProperties':
                u, _, page = a[0].partition('#') if a[0].startswith('file:') else (a[0], '', '')
                self.show_properties([_to_uri(u)], page or None)      # desktop menu, Sharing...: file:///folder#Sharing
            elif method == 'Launch':
                u = _to_uri(a[0])
                gf = Gio.File.new_for_uri(u)
                if gf.query_file_type(0, None) == Gio.FileType.DIRECTORY or not u.startswith('file:'):
                    self.open_window(u)
                else:
                    self.launch_file(gf, win)
            elif method == 'LaunchFiles':
                for f in a[1]:
                    u = _to_uri(f, a[0])
                    gf = Gio.File.new_for_uri(u)
                    if gf.query_file_type(0, None) == Gio.FileType.DIRECTORY:
                        self.open_window(u)
                    else:
                        self.launch_file(gf, win)
            elif method == 'Execute':
                gf = Gio.File.new_for_uri(_to_uri(a[1], a[0]))
                if gf.get_path() and gf.get_path().endswith('.desktop'):
                    # xfdesktop asks the file manager to "execute" desktop launchers (My Computer,
                    # Internet Explorer, ...): start them as launchers, not as shell scripts
                    if not a[2] or not self.drop_on_desktop_icon(gf.get_path(), [_to_uri(x, a[0]) for x in a[2]], win):
                        self.launch_desktop(gf.get_path(), win)
                elif gf.get_path() and WINE_EXT.search(gf.get_path()) and os.path.exists(WINE_RUN):
                    # an executable-bit .exe/.bat/.msi double-clicked on the desktop: a Windows
                    # program (wine/), never exec()ed as a Linux binary or shell script
                    self.run_cmd([WINE_RUN, 'open', gf.get_path()] +
                                 [Gio.File.new_for_uri(_to_uri(x, a[0])).get_path() or x for x in a[2]])
                elif gf.get_path():
                    self.run_cmd([gf.get_path()] + [Gio.File.new_for_uri(_to_uri(x, a[0])).get_path() or x for x in a[2]])
            elif method == 'DisplayPreferencesDialog':
                w = win or self.open_window(ns.MYCOMPUTER)
                w._folder_options()
            elif method == 'CopyTo':
                jobs = {}                           # one job for all of them: one progress box, one Undo
                for s, t in zip(a[1], a[2]):
                    su, tu = V.real_uri(_to_uri(s, a[0])), _to_uri(t, a[0])
                    par = Gio.File.new_for_uri(tu).get_parent()
                    if par:
                        jobs.setdefault((par.get_uri(), V.dropped_how(su, par.get_uri()) or 'copy'), []).append(su)
                for (to, how), some in jobs.items():
                    self.ops.transfer(None, some, to, how)
            elif method in ('CopyInto', 'MoveInto', 'LinkInto'):
                act = {'CopyInto': 'copy', 'MoveInto': 'move', 'LinkInto': 'link'}[method]
                uris, to = [V.real_uri(_to_uri(s, a[0])) for s in a[1]], _to_uri(a[2], a[0])
                # dropped on or pasted to the desktop: no folder window owns the questions, _ask brings them to the front
                self.ops.transfer(None, uris, to, uris and V.dropped_how(uris[0], to) or act)
            elif method == 'UnlinkFiles':
                files = [Gio.File.new_for_uri(_to_uri(s, a[0])) for s in a[1]]
                items = [Item(f.get_uri(), ns.shortcut_name(f), f, is_dir=f.query_file_type(0, None) == Gio.FileType.DIRECTORY)
                         for f in files]
                files = [it.gfile for it in self.ops.confirm_delete(win, items, True)]
                if files:
                    self.ops.delete(win, files)
            elif method == 'MoveToTrash':
                files = [Gio.File.new_for_uri(_to_uri(s)) for s in a[0]]
                items = [Item(f.get_uri(), ns.shortcut_name(f), f, is_dir=f.query_file_type(0, None) == Gio.FileType.DIRECTORY)
                         for f in files]
                for it, f in zip(items, files):
                    it.link = ns.own_link(f.get_path())
                    it.kind = 'launcher' if (f.get_path() or '').endswith('.desktop') else it.kind
                gone = fileops.no_bin(files)
                over = _re.search(r'_OVER(\d+)_', a[-1])         # Start menu > Remove Shortcuts/Folders
                fileops.OVER = int(over.group(1)) if over else 0
                try:
                    files = [it.gfile for it in self.ops.confirm_delete(win, items, gone)]
                finally:
                    fileops.OVER = 0
                if files:
                    (self.ops.delete if gone else self.ops.trash)(win, files)
            elif method == 'EmptyTrash':
                self.ops.empty_trash(win)
            elif method == 'DisplayTrash':
                self.open_window(ns.TRASH)
            elif method == 'QueryTrash':
                inv.return_value(GLib.Variant('(b)', (ns.trash_count() > 0,)))
                return
            elif method == 'RenameFile':
                u = _to_uri(a[0])
                par = Gio.File.new_for_uri(u).get_parent()
                w = self.open_window(par.get_uri() if par else ns.MYCOMPUTER, select=u)
                GLib.timeout_add(500, lambda: w.rename_selected() or False)
            elif method == 'CreateFile':
                d = _to_uri(a[0])
                if a[1] == 'inode/directory':
                    t = self.ops.new_folder(d)
                else:
                    t = self.ops.new_file(d, 'New Text Document', '.txt')
            elif method == 'CreateFileFromTemplate':
                tmpl = Gio.File.new_for_uri(_to_uri(a[1]))
                self.ops.transfer(win, [tmpl.get_uri()], _to_uri(a[0]), 'copy')
            elif method == 'DisplayChooserDialog':
                gf = Gio.File.new_for_uri(_to_uri(a[0]))
                self.open_with_file(gf, None, win, bool(a[1]) and exts.caution(gf.get_basename() or '', None))      # a[1]: a double-click on the desktop
            elif method == 'BulkRename':
                self.run_cmd(['thunar', '--bulk-rename'] + [Gio.File.new_for_uri(_to_uri(f, a[0])).get_path() for f in a[1]])
        except GLib.Error as e:
            if answered:
                msgbox(win, 'Windows Explorer', e.message, 'dialog-error', (OK,))
            else:
                inv.return_gerror(e)
            return
        finally:
            self._stamp = 0
        if not answered:
            inv.return_value(None)


def re_win(s):
    import re
    return bool(re.match(r'^[a-zA-Z]:(\\|$)', s))


def wait_for_other():
    """At logon the desktop asks for two of our bus names at once and D-Bus starts one process for each. The second one cannot
    register; leaving with an error would tell the desktop that there is no file manager. Stay until the first one has them."""
    import time
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        for _i in range(100):
            if all(bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'NameHasOwner',
                                 GLib.Variant('(s)', (n,)), None, 0, 2000, None).unpack()[0]
                   for n in ('org.xfce.FileManager', 'org.freedesktop.FileManager1')):
                return 0
            time.sleep(.1)
    except GLib.Error:
        pass
    return 1


def main():
    app = ExplorerApp()
    r = app.run(sys.argv)
    return wait_for_other() if r and '--gapplication-service' in sys.argv else r


if __name__ == '__main__':
    sys.exit(main())
