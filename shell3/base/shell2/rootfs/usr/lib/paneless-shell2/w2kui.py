# PANELESS shell2 - shared helpers for the Win2K shell dialogs (Search, Taskbar and Start Menu
# Properties, Folder Options, Open With).
#
# The property-sheet framework (Sheet, button, group, sunken, list_view, label, icon, CSS, xfq...)
# is the one of apps/ (`/usr/local/bin/paneless-cpl`), loaded as a module so every PANELESS dialog
# looks the same.  Explorer chrome (toolbar buttons, Address bar, status bar) comes from
# explorer/ (`/usr/lib/paneless-explorer`) when it is installed.
import os
import sys
import configparser
import importlib.machinery
import importlib.util
import subprocess

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Gio, Pango  # noqa: E402

CPL_PATH = os.environ.get('PANELESS_CPL', '/usr/local/bin/paneless-cpl')
EXPLORER_DIR = os.environ.get('PANELESS_EXPLORER_DIR', '/usr/lib/paneless-explorer')
CONF_DIR = os.path.join(GLib.get_user_config_dir(), 'paneless')


def _load_cpl():
    argv = list(sys.argv)
    loader = importlib.machinery.SourceFileLoader('paneless_cpl', CPL_PATH)
    spec = importlib.util.spec_from_loader('paneless_cpl', loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    sys.argv[:] = argv
    return mod


cpl = _load_cpl()
Sheet, button, group, sunken, label, icon, spawn, message = (
    cpl.Sheet, cpl.button, cpl.group, cpl.sunken, cpl.label, cpl.icon, cpl.spawn, cpl.message)
xfq, xfq_set = cpl.xfq, cpl.xfq_set

EXTRA_CSS = b"""
/* Win2K check list (Folder Options > Advanced settings, Start Menu Settings) */
treeview.paneless-checklist { padding: 0; }
treeview.paneless-checklist:selected, treeview.paneless-checklist:selected:focus { background-color: #0a246a; color: #ffffff; }
.paneless-link { color: #0000ff; }
.paneless-link-disabled { color: #808080; }
.paneless-pad0 { padding: 0; }
"""


class W2KSheet(cpl.Sheet):
    """apps/' Sheet with Win2K page insets: content ~13 px inside the tab page, as measured on Win2K Folder Options."""
    def page(self, title, child=None):
        box = super().page(title, child)
        box.set_border_width(int(os.environ.get('PANELESS_PAGE_INSET', '7')))
        return box


def setup_css():
    for data in (cpl.CSS, EXTRA_CSS):
        prov = Gtk.CssProvider()
        prov.load_from_data(data)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def explorer_modules():
    """(chrome, w2kdraw, shellns) of explorer/, or None when Explorer is not installed."""
    if not os.path.isfile(os.path.join(EXPLORER_DIR, 'chrome.py')):
        return None
    if EXPLORER_DIR not in sys.path:
        sys.path.insert(0, EXPLORER_DIR)
    try:
        import chrome
        import w2kdraw
        import shellns
        return chrome, w2kdraw, shellns
    except Exception as e:  # noqa: BLE001 - a broken sibling must not break us
        print('paneless-shell2: explorer chrome unavailable: %s' % e, file=sys.stderr)
        return None


def have(prog):
    return GLib.find_program_in_path(prog) is not None


# ----------------------------------------------------------------------------- Folder Options store
FOLDER_OPTIONS = os.path.join(CONF_DIR, 'folder-options.ini')

# key: (section, default) -- documented in INTEGRATION.md (shared with explorer/)
FO_DEFAULTS = {
    'general': {
        'active_desktop': 'false',      # Enable Web content on my desktop
        'web_view': 'true',             # Enable Web content in folders
        'browse_new_window': 'false',   # Open each folder in its own window
        'single_click': 'false',        # Single-click to open an item (point to select)
        'underline_always': 'true',     # Underline icon titles consistent with my browser
    },
    'view': {
        'show_compressed_color': 'false',
        'full_path_address': 'false',
        'full_path_title': 'false',
        'show_hidden': 'false',
        'hide_extensions': 'true',
        'hide_protected': 'true',
        'separate_process': 'false',
        'remember_views': 'true',
        'show_mydocs_desktop': 'true',
        'show_infotips': 'true',
        'like_current_folder': '',      # Explorer view mode applied to all folders ("Like Current Folder")
    },
}


class FolderOptions:
    def __init__(self):
        self.cp = configparser.ConfigParser(interpolation=None)
        self.cp.read_dict(FO_DEFAULTS)
        self.cp.read(['/etc/paneless/folder-options.ini', FOLDER_OPTIONS])

    def get(self, sec, key):
        return self.cp.getboolean(sec, key, fallback=FO_DEFAULTS[sec].get(key) == 'true')

    def get_str(self, sec, key):
        return self.cp.get(sec, key, fallback='')

    def set(self, sec, key, value):
        if isinstance(value, bool):
            value = 'true' if value else 'false'
        self.cp.set(sec, key, value)

    def save(self):
        os.makedirs(CONF_DIR, exist_ok=True)
        tmp = FOLDER_OPTIONS + '.tmp'
        with open(tmp, 'w') as f:
            f.write('# PANELESS Folder Options (Control Panel > Folder Options). Read by paneless-explorer and\n'
                    '# paneless-search; the Thunar-relevant keys are mirrored to xfconf (channel thunar).\n')
            self.cp.write(f)
        os.replace(tmp, FOLDER_OPTIONS)


# ----------------------------------------------------------------------------- Win2K formats
def fmt_kb(size):
    """Explorer 'Size' column: rounded up to KB, thousands separators ('0 KB' only for empty files)."""
    if size <= 0:
        return '0 KB'
    kb = (size + 1023) // 1024
    return '{:,} KB'.format(kb)


def fmt_date(ts):
    import time
    t = time.localtime(ts)
    h = t.tm_hour % 12 or 12
    return '%d/%d/%d %d:%02d %s' % (t.tm_mon, t.tm_mday, t.tm_year, h, t.tm_min, 'AM' if t.tm_hour < 12 else 'PM')


def win_path(path, ns=None):
    if ns is not None:
        try:
            return ns.win_path(Gio.File.new_for_path(path).get_uri(), full=True)
        except Exception:  # noqa: BLE001
            pass
    home = os.path.expanduser('~')
    if path == home or path.startswith(home + '/'):
        user = os.environ.get('USER', 'User')
        return 'C:\\Documents and Settings\\%s%s' % (user, path[len(home):].replace('/', '\\'))
    return 'C:' + (path.replace('/', '\\') or '\\')


def type_name(ct, name, is_dir, ns=None):
    if ns is not None:
        try:
            return ns.type_name(ct, name, is_dir)
        except Exception:  # noqa: BLE001
            pass
    if is_dir:
        return 'File Folder'
    d = Gio.content_type_get_description(ct) if ct else ''
    if not d or Gio.content_type_is_unknown(ct):
        ext = os.path.splitext(name)[1][1:].upper()
        return '%s File' % ext if ext else 'File'
    return d[:1].upper() + d[1:]


# ----------------------------------------------------------------------------- check list
class CheckList(Gtk.TreeView):
    """The Win2K 'Advanced settings' list: folder-icon groups, check boxes and radio buttons, on white.

    add(parent_iter, kind, text, key=None, active=False, group=None, icon=None)
      kind: 'group' (icon + text), 'check', 'radio' (radios with the same group are exclusive)
    """
    COL_KIND, COL_TEXT, COL_ACTIVE, COL_KEY, COL_GROUP, COL_ICON, COL_SENS = range(7)

    def __init__(self, on_change=None):
        self.store = Gtk.TreeStore(str, str, bool, str, str, str, bool)
        super().__init__(model=self.store)
        self.on_change = on_change
        self.set_headers_visible(False)
        self.set_enable_tree_lines(False)
        self.set_show_expanders(False)
        self.set_level_indentation(16)
        self.get_style_context().add_class('paneless-checklist')
        col = Gtk.TreeViewColumn()
        pix = Gtk.CellRendererPixbuf()
        pix.set_property('stock-size', Gtk.IconSize.MENU)
        tog = Gtk.CellRendererToggle()
        tog.set_property('indicator-size', 13)
        tog.set_padding(1, 0)
        txt = Gtk.CellRendererText()
        txt.set_padding(2, 0)
        col.pack_start(pix, False)
        col.pack_start(tog, False)
        col.pack_start(txt, True)
        col.set_cell_data_func(pix, self._pix_data)
        col.set_cell_data_func(tog, self._tog_data)
        col.add_attribute(txt, 'text', self.COL_TEXT)
        col.add_attribute(txt, 'sensitive', self.COL_SENS)
        self.append_column(col)
        tog.connect('toggled', self._toggled)
        self.connect('row-activated', lambda tv, path, c: self._toggled(None, path.to_string()))
        self.connect('key-press-event', self._key)

    def _pix_data(self, col, cell, model, it, _):
        k = model[it][self.COL_KIND]
        cell.set_visible(k == 'group')
        if k == 'group':
            cell.set_property('icon-name', model[it][self.COL_ICON] or 'folder')

    def _tog_data(self, col, cell, model, it, _):
        k = model[it][self.COL_KIND]
        cell.set_visible(k != 'group')
        cell.set_property('radio', k == 'radio')
        cell.set_property('active', model[it][self.COL_ACTIVE])
        cell.set_property('sensitive', model[it][self.COL_SENS])
        cell.set_property('activatable', model[it][self.COL_SENS])

    def add(self, parent, kind, text, key=None, active=False, grp=None, icon_name=None, sensitive=True):
        it = self.store.append(parent, [kind, text, active, key or '', grp or '', icon_name or '', sensitive])
        return it

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_space:
            m, it = self.get_selection().get_selected()
            if it:
                self._toggled(None, m.get_path(it).to_string())
            return True
        return False

    def _toggled(self, cell, path):
        it = self.store.get_iter_from_string(path)
        row = self.store[it]
        if row[self.COL_KIND] == 'check' and row[self.COL_SENS]:
            row[self.COL_ACTIVE] = not row[self.COL_ACTIVE]
        elif row[self.COL_KIND] == 'radio' and row[self.COL_SENS]:
            g = row[self.COL_GROUP]
            self._foreach(lambda r: r[self.COL_KIND] == 'radio' and r[self.COL_GROUP] == g and
                          r.__setitem__(self.COL_ACTIVE, False))
            row[self.COL_ACTIVE] = True
        else:
            return
        if self.on_change:
            self.on_change()

    def _foreach(self, fn):
        def walk(it):
            while it:
                fn(self.store[it])
                walk(self.store.iter_children(it))
                it = self.store.iter_next(it)
        walk(self.store.get_iter_first())

    def values(self):
        out = {}
        self._foreach(lambda r: r[self.COL_KEY] and out.__setitem__(r[self.COL_KEY], r[self.COL_ACTIVE]))
        return out

    def set_values(self, vals):
        self._foreach(lambda r: r[self.COL_KEY] in vals and r.__setitem__(self.COL_ACTIVE, bool(vals[r[self.COL_KEY]])))

    def finish(self):
        self.expand_all()


# ----------------------------------------------------------------------------- misc widgets
def link_label(text, cb=None, enabled=True):
    """Blue underlined hyperlink (web view / Search pane); grey when disabled."""
    ev = Gtk.EventBox()
    ev.set_visible_window(False)
    lb = Gtk.Label(xalign=0)
    lb.set_markup('<u>%s</u>' % GLib.markup_escape_text(text))
    lb.get_style_context().add_class('paneless-link' if enabled else 'paneless-link-disabled')
    ev.add(lb)
    if enabled and cb:
        ev.connect('button-release-event', lambda *a: cb() or True)
        ev.connect('realize', lambda w: w.get_window().set_cursor(
            Gdk.Cursor.new_from_name(w.get_display(), 'pointer')))
    ev.label = lb
    return ev


def no_min_max(win):
    """Dialogs: only Close (and ?) in the caption, like Win2K property sheets."""
    win.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))


def run_quiet(argv, timeout=5):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


# ----------------------------------------------------------------------------- authentic bitmaps
SHARE = os.environ.get('PANELESS_SHELL2_SHARE', '/usr/share/paneless/shell2')


def bitmap_surface(name, scale):
    """cairo surface of SHARE/<name>.png (or <name>@2.png at 2x), device-scaled; None if missing."""
    from gi.repository import GdkPixbuf
    for f, s in (((name + '@2.png', 2), (name + '.png', 1)) if scale >= 2 else ((name + '.png', 1),)):
        p = os.path.join(SHARE, f)
        if os.path.exists(p):
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file(p)
            except GLib.Error:
                continue
            return Gdk.cairo_surface_create_from_pixbuf(pb, s, None)
    return None


class Bitmap(Gtk.Image):
    """A Win2K bitmap that follows the monitor scale (1x / @2 nearest-neighbour)."""
    def __init__(self, name, size=32, fallback_icon=None):
        super().__init__()
        self.size = size
        self.fallback = fallback_icon
        self.set_size_request(size, size)
        self.connect('notify::scale-factor', lambda *a: self.set_name_(self.bname))
        self.set_name_(name)

    def set_name_(self, name):
        self.bname = name
        surf = bitmap_surface(name, self.get_scale_factor())
        if surf is not None:
            self.set_from_surface(surf)
        elif self.fallback:
            self.set_from_icon_name(self.fallback, Gtk.IconSize.DIALOG)
            self.set_pixel_size(self.size)
