# MENT2K shell2 - Windows 2000 "Folder Options" (Control Panel > Folder Options, Explorer Tools menu).
#
# Tabs: General, View, File Types, Offline Files (Offline Files is shown greyed: no CSC on Linux).
# Settings live in ~/.config/ment2k/folder-options.ini (read by ment2k-explorer / ment2k-search;
# keys documented in shell2/INTEGRATION.md).  The ones Thunar/xfdesktop understand are mirrored
# to xfconf so the Thunar fallback and the desktop behave the same.
import os
import re
import shutil
import subprocess

from w2kui import (Gtk, Gdk, GLib, Gio, Pango, W2KSheet as Sheet, button, group, sunken, label, message, Bitmap,
                   FolderOptions, FO_DEFAULTS, CheckList, xfq_set, have, type_name, explorer_modules)
import openwith

DIALOG_W = 380

# Advanced settings tree (exact Win2K Pro order and wording).  (kind, text, key, group)
ADVANCED = [
    ('group', 'Files and Folders', None, None, [
        ('check', 'Display compressed files and folders with alternate color', 'show_compressed_color'),
        ('check', 'Display the full path in the address bar', 'full_path_address'),
        ('check', 'Display the full path in title bar', 'full_path_title'),
        ('group', 'Hidden files and folders', None, [
            ('radio', 'Do not show hidden files and folders', '!show_hidden'),
            ('radio', 'Show hidden files and folders', 'show_hidden'),
        ]),
        ('check', 'Hide file extensions for known file types', 'hide_extensions'),
        ('check', 'Hide protected operating system files (Recommended)', 'hide_protected'),
        ('check', 'Launch folder windows in a separate process', 'separate_process'),
        ('check', "Remember each folder's view settings", 'remember_views'),
        ('check', 'Show My Documents on the Desktop', 'show_mydocs_desktop'),
        ('check', 'Show pop-up description for folder and desktop items', 'show_infotips'),
    ]),
]


# nothing here can do these: Linux has no NTFS compression mark, no "protected" files and no Active Desktop, and every folder
# window already runs in the one Explorer process
NOT_HERE = ('show_compressed_color', 'hide_protected', 'separate_process')


def thunar_title_style(full):
    return ('THUNAR_WINDOW_TITLE_STYLE_FULL_PATH_WITHOUT_THUNAR_SUFFIX' if full else
            'THUNAR_WINDOW_TITLE_STYLE_FOLDER_NAME_WITHOUT_THUNAR_SUFFIX')


def mirror_to_xfconf(fo):
    """The Folder Options that Thunar / xfdesktop can follow."""
    if not have('xfconf-query'):
        return
    sc = fo.get('general', 'single_click')
    xfq_set('thunar', '/misc-single-click', 'bool', 'true' if sc else 'false')
    xfq_set('xfce4-desktop', '/desktop-icons/single-click', 'bool', 'true' if sc else 'false')
    sh = fo.get('view', 'show_hidden')
    xfq_set('thunar', '/last-show-hidden', 'bool', 'true' if sh else 'false')
    xfq_set('xfce4-desktop', '/desktop-icons/show-hidden-files', 'bool', 'true' if sh else 'false')
    xfq_set('thunar', '/misc-window-title-style', 'string', thunar_title_style(fo.get('view', 'full_path_title')))
    xfq_set('thunar', '/misc-directory-specific-settings', 'bool',
            'true' if fo.get('view', 'remember_views') else 'false')
    tips = 'true' if fo.get('view', 'show_infotips') else 'false'
    xfq_set('xfce4-desktop', '/desktop-icons/show-tooltips', 'bool', tips)


def apply_mydocs_desktop(show):
    """'Show My Documents on the Desktop': the shortcut is put away in ~/.local/share/ment2k/desktop and
    brought back. (A line in ~/Desktop/.hidden did nothing while hidden files are shown.)"""
    desk = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Desktop')
    name = 'My Documents.desktop'
    here, away = os.path.join(desk, name), os.path.join(GLib.get_user_data_dir(), 'ment2k', 'desktop', name)
    try:
        unhide(os.path.join(desk, '.hidden'), name)
        if not show and os.path.exists(here):
            os.makedirs(os.path.dirname(away), exist_ok=True)
            shutil.move(here, away)
        elif show and not os.path.exists(here):
            if os.path.exists(away):
                shutil.move(away, here)
            elif os.path.exists('/etc/skel/Desktop/' + name):
                shutil.copy('/etc/skel/Desktop/' + name, here)
                os.chmod(here, 0o755)
    except OSError:
        pass


def unhide(path, name):
    """Take the line of an earlier release out of ~/Desktop/.hidden; an empty list goes away."""
    if not os.path.exists(path):
        return
    with open(path, encoding='utf-8') as f:
        lines = f.read().splitlines()
    if name in lines:
        lines = [x for x in lines if x != name]
        if lines:
            with open(path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
        else:
            os.unlink(path)


def notify_explorer():
    """Tell running Explorer windows to re-read folder-options.ini (they also watch the file)."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync('org.ment2k.Explorer', '/org/ment2k/Explorer', 'org.gtk.Actions', 'Activate',
                      GLib.Variant('(sava{sv})', ('reload-options', [], {})), None,
                      Gio.DBusCallFlags.NO_AUTO_START, 500, None)
    except GLib.Error:
        pass


# ----------------------------------------------------------------------------- File Types data
def registered_extensions():
    """[(EXT, mime)] from shared-mime-info globs (simple '*.ext' globs, highest weight wins)."""
    best = {}
    dirs = [os.path.join(GLib.get_user_data_dir(), 'mime')] + \
        [os.path.join(d, 'mime') for d in GLib.get_system_data_dirs()]
    for d in reversed(dirs):
        p = os.path.join(d, 'globs2')
        try:
            lines = open(p, encoding='utf-8', errors='replace').read().splitlines()
        except OSError:
            continue
        for l in lines:
            if not l or l.startswith('#'):
                continue
            parts = l.split(':')
            if len(parts) < 3:
                continue
            w, mime, glob = parts[0], parts[1], parts[2]
            m = re.fullmatch(r'\*\.([A-Za-z0-9_+~-]+)', glob)
            if not m:
                continue
            ext = m.group(1).upper()
            try:
                wi = int(w)
            except ValueError:
                wi = 50
            if ext not in best or wi > best[ext][0]:
                best[ext] = (wi, mime)
    return sorted(((e, v[1]) for e, v in best.items()), key=lambda x: x[0])


USER_MIME_XML = os.path.join(GLib.get_user_data_dir(), 'mime', 'packages', 'ment2k-filetypes.xml')


MIME_NS = 'http://www.freedesktop.org/standards/shared-mime-info'


def _own_type(mime, change):
    """change the user's own entry of a type; update-mime-database makes it count"""
    import xml.etree.ElementTree as ET
    ET.register_namespace('', MIME_NS)
    try:
        root = ET.parse(USER_MIME_XML).getroot()
    except (OSError, ET.ParseError):
        root = ET.Element('{%s}mime-info' % MIME_NS)
    mt = next((e for e in root.findall('{%s}mime-type' % MIME_NS) if e.get('type') == mime), None)
    if mt is None:
        mt = ET.SubElement(root, '{%s}mime-type' % MIME_NS, type=mime)
    change(ET, mt)
    os.makedirs(os.path.dirname(USER_MIME_XML), exist_ok=True)
    ET.ElementTree(root).write(USER_MIME_XML, encoding='utf-8', xml_declaration=True)
    subprocess.run(['update-mime-database', os.path.join(GLib.get_user_data_dir(), 'mime')],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def add_user_extension(ext, mime, comment):
    """New extension: a user shared-mime-info package + update-mime-database.  comment: the name of a new type"""
    def change(ET, mt):
        if comment and mt.find('{%s}comment' % MIME_NS) is None:
            ET.SubElement(mt, '{%s}comment' % MIME_NS).text = comment
        ET.SubElement(mt, '{%s}glob' % MIME_NS, pattern='*.' + ext.lower())
    _own_type(mime, change)


def set_type_icon(mime, name):
    def change(ET, mt):
        for e in mt.findall('{%s}icon' % MIME_NS):
            mt.remove(e)
        ET.SubElement(mt, '{%s}icon' % MIME_NS, name=name)
    _own_type(mime, change)


def touch_options():
    p = os.path.join(GLib.get_user_config_dir(), 'ment2k', 'folder-options.ini')
    try:
        os.utime(p) if os.path.exists(p) else open(p, 'a').close()
    except OSError:
        pass


def remove_user_extension(ext):
    import xml.etree.ElementTree as ET
    ns = 'http://www.freedesktop.org/standards/shared-mime-info'
    ET.register_namespace('', ns)
    try:
        root = ET.parse(USER_MIME_XML).getroot()
    except (OSError, ET.ParseError):
        return False
    found = False
    for mt in list(root.findall('{%s}mime-type' % ns)):
        for g in list(mt.findall('{%s}glob' % ns)):
            if g.get('pattern', '').lower() == '*.' + ext.lower():
                mt.remove(g)
                found = True
        if found and not mt.findall('{%s}glob' % ns) and mt.find('{%s}icon' % ns) is None:
            root.remove(mt)
    if found:
        ET.ElementTree(root).write(USER_MIME_XML, encoding='utf-8', xml_declaration=True)
        subprocess.run(['update-mime-database', os.path.join(GLib.get_user_data_dir(), 'mime')],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return found


def user_extensions():
    try:
        txt = open(USER_MIME_XML).read()
    except OSError:
        return set()
    return {m.upper() for m in re.findall(r'pattern="\*\.([^"]+)"', txt)}


# ----------------------------------------------------------------------------- types of Windows programs, and the user's own choice
def _wine_types():
    """the bridge to the Windows programs' registry (wine/); None if it is not there"""
    global _WT
    if _WT is None:
        import importlib.machinery
        import importlib.util
        try:
            ld = importlib.machinery.SourceFileLoader('wine_types', '/usr/lib/ment2k/wine/wine-types.py')
            _WT = importlib.util.module_from_spec(importlib.util.spec_from_loader('wine_types', ld))
            ld.exec_module(_WT)
        except (OSError, ImportError):
            _WT = False
    return _WT or None


_WT = None


def program_extensions():
    """{EXTENSION: content type} that a Windows program registered"""
    wt = _wine_types()
    return {e.upper(): t['type'] for e, t in wt.load_state().get('types', {}).items()} if wt else {}


def customized(mime):
    """the user chose another program for a type that has one without his choice (shell32 10140)"""
    wt = _wine_types()
    if not wt:
        return False
    hosts = wt.Openers(wt.Ini(wt.DEFAULTS))
    mine = hosts.chosen(mime)
    usual = hosts.system(mime)
    return bool(mine and not mine.startswith(wt.MARK) and mine != usual and (usual or mime in program_extensions().values()))


def restore_type(mime):
    wt = _wine_types()
    ini = wt.Ini(wt.DEFAULTS)
    ini.put('Default Applications', mime, [x for x in ini.list('Default Applications', mime) if x.startswith(wt.MARK)])
    ini.save()
    subprocess.run(['/usr/lib/ment2k/wine/wine-types.py', 'sync', '--again'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ----------------------------------------------------------------------------- the sheet
def mlabel(text):
    lb = label('')
    lb.set_text_with_mnemonic(text)          # label() shows the underscore
    return lb


class FolderOptionsSheet(Sheet):
    def __init__(self, tab=0, folder_view=None, parent=None):
        super().__init__('Folder Options', 'ment2k-folder-options', DIALOG_W, apply_cb=self.save, parent=parent)
        self.get_style_context().add_class('w2k-mssans')
        self.fo = FolderOptions()
        self.folder_view = folder_view          # explorer passes its current view mode
        exm = explorer_modules()
        self.ns = exm[2] if exm else None
        self.build_general()
        self.build_view()
        self.build_filetypes()
        self.build_offline()
        self.notebook.set_size_request(DIALOG_W - 12, 400)     # 386x468 with frame, as Win2K
        self.show_all()
        self.notebook.set_current_page(tab)
        self.notebook.connect('switch-page', self.on_switch)
        if tab == 2:
            GLib.idle_add(self.load_types)

    # ---------------------------------------------------------------- General
    def radio_group(self, title, bmp_names, options, active, extra=None):
        """Group box: Win2K bitmap on the left (follows the selection) + radio buttons."""
        h = Gtk.Box(spacing=10)
        bmp = Bitmap(bmp_names[active], 32)
        bmp.set_valign(Gtk.Align.START)
        bmp.set_margin_top(2)
        h.pack_start(bmp, False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        rbs, rb = [], None
        for i, o in enumerate(options):
            rb = Gtk.RadioButton.new_with_mnemonic_from_widget(rb, o)
            rbs.append(rb)
            v.pack_start(rb, False, False, 0)
            if extra and i == extra[0]:
                v.pack_start(extra[1], False, False, 0)
        rbs[active].set_active(True)
        for i, r in enumerate(rbs):
            r.connect('toggled', lambda w, i=i: w.get_active() and (bmp.set_name_(bmp_names[i]), self.changed()))
        h.pack_start(v, True, True, 0)
        g = group(title, h)
        h.set_margin_end(2)
        h.set_margin_start(8)
        h.set_margin_top(3)
        h.set_margin_bottom(6)
        return g, rbs

    def build_general(self):
        p = self.page('General')
        p.set_spacing(5)
        fo = self.fo
        g, self.r_desktop = self.radio_group(
            'Active Desktop', ('fo-desktop-web', 'fo-desktop-classic'),
            ['_Enable Web content on my desktop', '_Use Windows classic desktop'],
            1)
        self.r_desktop[0].set_sensitive(False)
        p.pack_start(g, False, False, 0)
        g, self.r_web = self.radio_group(
            'Web View', ('fo-webview-on', 'fo-webview-off'),
            ['Enable Web content in _folders', 'Use Windows class_ic folders'],
            0 if fo.get('general', 'web_view') else 1)
        p.pack_start(g, False, False, 0)
        g, self.r_browse = self.radio_group(
            'Browse Folders', ('fo-browse-same', 'fo-browse-new'),
            ['Open each folder in the sa_me window', 'Open each folder in its own _window'],
            1 if fo.get('general', 'browse_new_window') else 0)
        p.pack_start(g, False, False, 0)
        ul = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        ul.set_margin_start(20)
        self.r_ul1 = Gtk.RadioButton.new_with_mnemonic(None, 'Underline icon titles consistent with my _browser')
        self.r_ul2 = Gtk.RadioButton.new_with_mnemonic_from_widget(self.r_ul1,
                                                                   'Underline icon titles only when I _point at them')
        (self.r_ul1 if fo.get('general', 'underline_always') else self.r_ul2).set_active(True)
        for r in (self.r_ul1, self.r_ul2):
            ul.pack_start(r, False, False, 0)
            r.connect('toggled', self.changed)
        g, self.r_click = self.radio_group(
            'Click items as follows', ('fo-click-single', 'fo-click-double'),
            ['_Single-click to open an item (point to select)',
             '_Double-click to open an item (single-click to select)'],
            0 if fo.get('general', 'single_click') else 1, extra=(0, ul))
        self.ul_box = ul
        self.r_click[0].connect('toggled', lambda w: ul.set_sensitive(w.get_active()))
        ul.set_sensitive(self.r_click[0].get_active())
        p.pack_start(g, False, False, 0)
        row = Gtk.Box()
        row.pack_end(button('_Restore Defaults', self.general_defaults), False, False, 0)
        row.set_margin_top(4)
        p.pack_start(row, False, False, 0)

    def general_defaults(self):
        d = FO_DEFAULTS['general']
        self.r_desktop[0 if d['active_desktop'] == 'true' else 1].set_active(True)
        self.r_web[0 if d['web_view'] == 'true' else 1].set_active(True)
        self.r_browse[1 if d['browse_new_window'] == 'true' else 0].set_active(True)
        self.r_click[0 if d['single_click'] == 'true' else 1].set_active(True)
        self.r_ul1.set_active(True)
        self.changed()

    # ---------------------------------------------------------------- View
    def build_view(self):
        # Controls placed as on the real page (386x468 with frame, shell2/refs/lwc-w2k-folderoptions-view.gif);
        # x, y below are screenshot pixels, (16, 56) is the page box's corner there
        p = self.page('View')
        p.set_border_width(0)
        fixed = Gtk.Fixed()
        p.pack_start(fixed, True, True, 0)

        def put(w, x, y, width=-1, height=-1):
            w.set_size_request(width, height)
            fixed.put(w, x - 16, y - 56)
        def etched(w, cr):
            """The group box of the original page, line for line (lwc-w2k-folderoptions-view.gif)"""
            a = w.get_allocation()
            W, H = a.width, a.height
            for c, x0, y0, x1, y1 in ((1, 0, 1, W, H), (0.5, 0, 0, W - 1, H - 1)):
                cr.set_source_rgb(*((1, 1, 1) if c == 1 else (128 / 255,) * 3))
                for r in ((x0, y0, x1 - x0, 1 if c != 1 else 0), (x0, y1 - 1, x1 - x0, 1), (x1 - 1, 0, 1, y1), (x0, 0, 1, y1) if c != 1 else (1, 1, 1, H - 3)):
                    cr.rectangle(*r)
                cr.fill()
            cr.set_source_rgb(1, 1, 1)
            cr.rectangle(1, 1, W - 3, 1)
            cr.fill()
        box = Gtk.DrawingArea()
        box.connect('draw', etched)
        put(box, 28, 65, 330, 83)
        cap = label('Folder views')
        cap.connect('draw', lambda w, cr: (cr.set_source_rgb(212 / 255, 208 / 255, 200 / 255), cr.paint()) and False)
        put(cap, 37, 59)
        put(Bitmap('fo-folderviews', 32), 43, 84)
        put(label('You can set all of your folders to the same view.'), 103, 84)
        self.b_like = button('_Like Current Folder', self.like_current, sensitive=self.folder_view is not None)
        put(self.b_like, 103, 108, 113, 25)
        b_reset = button('_Reset All Folders', self.reset_all)
        put(b_reset, 231, 108, 113, 25)
        for b in (self.b_like, b_reset):
            b.get_style_context().add_class('w2k-h24')
        lb = label('Advanced settings:')
        put(lb, 28, 165)
        self.adv = CheckList(on_change=self.changed)
        self._fill_adv(None, ADVANCED)
        self.adv.finish()
        self.adv_values_from(self.fo)
        sw = sunken(self.adv)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        put(sw, 28, 181, 330, 195)     # with its 2 px client edge
        put(button('Restore _Defaults', self.view_defaults), 253, 392, 105, 23)

    def _fill_adv(self, parent, items):
        for it in items:
            kind, text = it[0], it[1]
            if kind == 'group':
                children = it[-1]
                gi = self.adv.add(parent, 'group', text, icon_name='folder')
                self._fill_adv(gi, children)
            elif kind == 'radio':
                self.adv.add(parent, 'radio', text, key=it[2], grp=it[2].lstrip('!'))
            else:
                self.adv.add(parent, 'check', text, key=it[2], sensitive=it[2] not in NOT_HERE)

    def adv_values_from(self, src):
        vals = {}
        for k in FO_DEFAULTS['view']:
            if k == 'like_current_folder':
                continue
            b = src.get('view', k) if hasattr(src, 'get') else src[k] == 'true'
            vals[k] = b
            vals['!' + k] = not b
        self.adv.set_values(vals)

    def view_defaults(self):
        d = FO_DEFAULTS['view']
        vals = {}
        for k, v in d.items():
            if k != 'like_current_folder':
                vals[k] = v == 'true'
                vals['!' + k] = v != 'true'
        self.adv.set_values(vals)
        self.adv.queue_draw()
        self.changed()

    def like_current(self):
        if self.yesno('Folder Views', 'This will make all folders use the current folder\'s view settings. '
                                      'Do you want to continue?'):
            self.fo.set('view', 'like_current_folder', self.folder_view or '')
            self.fo.save()
            notify_explorer()

    def reset_all(self):
        if self.yesno('Folder Views', 'This will reset all folders (except toolbars) to their original view '
                                      'settings. Do you want to continue?'):
            self.fo.set('view', 'like_current_folder', '')
            self.fo.save()
            p = os.path.join(GLib.get_user_config_dir(), 'ment2k-explorer', 'views.json')
            try:
                os.remove(p)
            except OSError:
                pass
            notify_explorer()

    def yesno(self, title, text):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.YES_NO, text=text)
        d.set_title(title)
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.YES

    # ---------------------------------------------------------------- File Types
    def build_filetypes(self):
        p = self.page('File Types')
        p.set_spacing(4)
        p.pack_start(mlabel('Registered file _types:'), False, False, 0)
        p.get_children()[-1].set_use_underline(True)
        self.ft_store = Gtk.ListStore(object, str, str, str)     # gicon, EXT, type name, mime
        self.ft = Gtk.TreeView(model=self.ft_store)
        p.get_children()[0].set_mnemonic_widget(self.ft)
        c1 = Gtk.TreeViewColumn('Extensions')
        pr = Gtk.CellRendererPixbuf()
        pr.set_property('stock-size', Gtk.IconSize.MENU)
        tr = Gtk.CellRendererText()
        tr.set_padding(2, 0)
        c1.pack_start(pr, False)
        c1.pack_start(tr, True)
        c1.add_attribute(pr, 'gicon', 0)
        c1.add_attribute(tr, 'text', 1)
        c1.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c1.set_fixed_width(87)
        c1.set_resizable(True)
        c1.set_sort_column_id(1)
        c2 = Gtk.TreeViewColumn('File Types', Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END), text=2)
        c2.set_resizable(True)
        c2.set_sort_column_id(2)
        self.ft.append_column(c1)
        self.ft.append_column(c2)
        sw = sunken(self.ft)
        sw.set_size_request(-1, 150)
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.ALWAYS)
        p.pack_start(sw, True, True, 0)
        row = Gtk.Box(spacing=6)
        row.set_halign(Gtk.Align.END)
        self.b_new = button('_New', self.ft_new)
        self.b_del = button('_Delete', self.ft_delete)
        row.pack_start(self.b_new, False, False, 0)
        row.pack_start(self.b_del, False, False, 0)
        p.pack_start(row, False, False, 2)

        det = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        ow = Gtk.Box(spacing=6)
        ow.pack_start(label('Opens with:'), False, False, 0)
        self.ow_icon = Gtk.Image()
        self.ow_icon.set_pixel_size(16)
        ow.pack_start(self.ow_icon, False, False, 4)
        self.ow_name = label('')
        ow.pack_start(self.ow_name, True, True, 0)
        self.b_change = button('_Change...', self.ft_change)
        ow.pack_start(self.b_change, False, False, 0)
        det.pack_start(ow, False, False, 0)
        self.ft_text = label("", wrap=True, width=48)
        self.ft_text.set_size_request(292, 42)
        det.pack_start(self.ft_text, False, False, 0)
        r2 = Gtk.Box()
        self.b_adv = button('Ad_vanced', self.ft_adv_clicked)
        r2.pack_end(self.b_adv, False, False, 0)
        det.pack_start(r2, False, False, 0)
        self.ft_group = group("Details for '' extension", det)
        p.pack_start(self.ft_group, False, False, 0)
        self.ft.get_selection().connect('changed', self.ft_sel)
        self.ft.connect('row-activated', lambda *a: self.ft_advanced())
        self.ft_loaded = False
        for b in (self.b_change, self.b_adv, self.b_del):
            b.set_sensitive(False)

    def on_switch(self, nb, page, n):
        if n == 2 and not self.ft_loaded:
            GLib.idle_add(self.load_types)

    def load_types(self, select=None):
        self.ft_loaded = True
        self.get_window() and self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'wait'))
        self.ft_store.clear()
        rows = registered_extensions()
        self._ft_rows = rows
        self._ft_i = 0
        self._ft_select = select

        def chunk():
            n = 0
            while self._ft_i < len(rows) and n < 300:
                ext, mime = rows[self._ft_i]
                self.ft_store.append([Gio.content_type_get_icon(mime), ext,
                                      type_name(mime, 'x.' + ext.lower(), False, self.ns), mime])
                self._ft_i += 1
                n += 1
            if self._ft_i < len(rows):
                return True
            self.get_window() and self.get_window().set_cursor(None)
            want = self._ft_select or 'TXT'
            for r in self.ft_store:
                if r[1] == want:
                    self.ft.get_selection().select_iter(r.iter)
                    self.ft.scroll_to_cell(r.path, None, True, 0.3, 0)
                    break
            return False
        GLib.idle_add(chunk)
        return False

    def ft_current(self):
        m, it = self.ft.get_selection().get_selected()
        return (m[it][1], m[it][2], m[it][3]) if it else (None, None, None)

    def ft_sel(self, *_):
        ext, tname, mime = self.ft_current()
        if not ext:
            return
        self.ft_group.set_label("Details for '%s' extension" % ext)
        app = Gio.AppInfo.get_default_for_type(mime, False)
        if app:
            self.ow_icon.set_from_gicon(app.get_icon() or Gio.ThemedIcon.new('application-x-executable'),
                                        Gtk.IconSize.MENU)
            self.ow_name.set_text(openwith.win_name(app))
        else:
            self.ow_icon.clear()
            self.ow_name.set_text('Unknown application')
        self.ow_icon.set_pixel_size(16)
        self.ft_custom = customized(mime)
        if self.ft_custom:
            self.ft_text.set_text("You have customized files with extension '%s'.  To restore these files to their default "
                                  "type (%s), click Restore." % (ext, tname))
        else:
            self.ft_text.set_text("Files with extension '%s' are of type '%s'. To change settings that affect "
                                  "all '%s' files, click Advanced." % (ext, tname, tname))
        self.b_adv.set_label('_Restore' if self.ft_custom else 'Ad_vanced')
        for b in (self.b_change, self.b_adv):
            b.set_sensitive(True)
        self.b_del.set_sensitive(ext in user_extensions() or program_extensions().get(ext) == mime)

    def ft_change(self):
        ext, tname, mime = self.ft_current()
        if not mime:
            return
        d = openwith.OpenWithDialog(self, [], mime, association=True, name='.' + ext.lower())
        d.run()
        d.destroy()
        self.ft_sel()

    def ft_new(self):
        import filetypes
        seen, types = set(), []
        for ext, mime in (self._ft_rows if self.ft_loaded else []):
            if mime not in seen:
                seen.add(mime)
                types.append((mime, type_name(mime, 'x.' + ext.lower(), False, self.ns)))
        got = filetypes.new_extension(self, sorted(types, key=lambda x: x[1].casefold()),
                                      {e: type_name(m, 'x.' + e.lower(), False, self.ns) for e, m in (self._ft_rows if self.ft_loaded else [])})
        if got:
            ext, mime = got
            add_user_extension(ext, mime or 'application/x-ment2k-%s' % ext.lower(), None if mime else '%s File' % ext.upper())
            self.load_types(select=ext.upper())

    def ft_delete(self):
        ext, tname, mime = self.ft_current()
        if not ext:
            return
        if self.yesno('File Types', 'If you remove a registered file extension, you will not be able to open '
                                    'files with this extension by double-clicking their icons.\n\n'
                                    'Are you sure you want to remove this file extension?'):
            if program_extensions().get(ext) == mime and ext not in user_extensions():
                self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'wait'))
                proc = Gio.Subprocess.new(['/usr/lib/ment2k/wine/wine-types.py', 'forget', ext], Gio.SubprocessFlags.STDOUT_SILENCE)
                proc.wait_async(None, lambda p, r: p.wait_finish(r) and self.load_types())
                return
            remove_user_extension(ext)
            self.load_types()

    def ft_adv_clicked(self):
        ext, _tname, mime = self.ft_current()
        if mime and self.ft_custom:
            restore_type(mime)
            notify_explorer()
            touch_options()
            self.load_types(select=ext)
        else:
            self.ft_advanced()

    def ft_advanced(self):
        ext, tname, mime = self.ft_current()
        if not mime:
            return
        import filetypes
        if filetypes.EditFileType(self, ext, tname, mime, set_type_icon).run_and_destroy():
            notify_explorer()
            touch_options()                      # the desktop looks again when this file is written
            self.load_types(select=ext)

    # ---------------------------------------------------------------- Offline Files
    def build_offline(self):
        p = self.page('Offline Files')
        p.set_spacing(6)
        en = Gtk.CheckButton.new_with_mnemonic('_Enable Offline Files')
        p.pack_start(en, False, False, 0)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        inner.set_margin_start(18)
        for t in ('_Synchronize all offline files before logging off',
                  'Enable reminders'):
            inner.pack_start(Gtk.CheckButton.new_with_mnemonic(t), False, False, 0)
        r = Gtk.Box(spacing=6)
        r.set_margin_start(18)
        r.pack_start(label('Display reminder balloon every'), False, False, 0)
        sp = Gtk.SpinButton.new_with_range(1, 9999, 1)
        sp.set_value(60)
        sp.set_width_chars(4)
        r.pack_start(sp, False, False, 0)
        r.pack_start(label('minutes.'), False, False, 0)
        inner.pack_start(r, False, False, 0)
        inner.pack_start(Gtk.CheckButton.new_with_mnemonic('_Place shortcut to Offline Files folder on the desktop'),
                         False, False, 0)
        inner.pack_start(label('Amount of disk space to use for temporary offline files:'), False, False, 6)
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        sc.set_value(10)
        sc.set_draw_value(False)
        inner.pack_start(sc, False, False, 0)
        inner.pack_start(label('0 MB (10% of drive)', xalign=0.5), False, False, 0)
        bb = Gtk.Box(spacing=6)
        bb.set_halign(Gtk.Align.END)
        for t in ('_Delete Files...', 'Vie_w Files', 'Ad_vanced...'):
            bb.pack_start(button(t, None), False, False, 0)
        inner.pack_start(bb, False, False, 10)
        p.pack_start(inner, False, False, 0)
        # Offline Files (client-side caching) has no Linux backend: the page is shown greyed
        p.set_sensitive(False)

    # ---------------------------------------------------------------- save
    def save(self):
        fo = self.fo
        fo.set('general', 'active_desktop', self.r_desktop[0].get_active())
        fo.set('general', 'web_view', self.r_web[0].get_active())
        fo.set('general', 'browse_new_window', self.r_browse[1].get_active())
        fo.set('general', 'single_click', self.r_click[0].get_active())
        fo.set('general', 'underline_always', self.r_ul1.get_active())
        docs = fo.get('view', 'show_mydocs_desktop')
        vals = self.adv.values()
        for k in FO_DEFAULTS['view']:
            if k in vals:
                fo.set('view', k, bool(vals[k]))
        fo.save()
        mirror_to_xfconf(fo)
        now = fo.get('view', 'show_mydocs_desktop')
        if now != docs or not now:                      # an icon that the user deleted stays deleted
            apply_mydocs_desktop(now)
        notify_explorer()


TAB_NAMES = {'general': 0, 'view': 1, 'filetypes': 2, 'file types': 2, 'types': 2, 'offline': 3}


def main(argv):
    tab, view = 0, None
    args = list(argv)
    while args:
        a = args.pop(0)
        if a in ('--tab', '-t') and args:
            v = args.pop(0).lower()
            tab = int(v) if v.isdigit() else TAB_NAMES.get(v, 0)
        elif a == '--current-view' and args:
            view = args.pop(0)
        elif a.isdigit():
            tab = int(a)
    FolderOptionsSheet(tab, view)
    Gtk.main()
    return 0
