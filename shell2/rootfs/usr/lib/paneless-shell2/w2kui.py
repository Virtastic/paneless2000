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

import paneless_region as region
import cairo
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
treeview.view.paneless-checklist { padding: 0; }
treeview.view.paneless-checklist:selected { background-color: transparent; color: #000000; }
treeview.view.paneless-checklist:selected:focus { background-color: transparent; color: #ffffff; }
.paneless-link { color: #0000ff; }
.paneless-link-disabled { color: #808080; }
.paneless-pad0 { padding: 0; }
/* windows whose CD template says "MS Shell Dlg" without the shell font: Microsoft Sans Serif */
.paneless-button.w2k-h24 { padding-top: 2px; padding-bottom: 2px; }
.w2k-mssans, .w2k-mssans * { font-family: "PANELESS MS Shell Dlg", "Tahoma"; font-size: 8pt; }
"""


class W2KSheet(cpl.Sheet):
    """apps/' Sheet with Win2K page insets: content ~13 px inside the tab page, as measured on Win2K Folder Options."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.notebook.set_margin_top(1)       # Win2K: 6 px left and right of the tabs, 7 px above them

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
    return region.number(kb) + ' KB'


def fmt_date(ts):
    return region.stamp(ts)


def win_path(path, ns=None):
    if ns is not None:
        try:
            return ns.win_path(Gio.File.new_for_path(path).get_uri(), full=True)
        except Exception:  # noqa: BLE001
            pass
    home = os.path.expanduser('~')
    if path == home or path.startswith(home + '/'):
        user = os.environ.get('USER', 'User')
        user = os.path.basename(home) if '\\' in user else user             # C:\home\ann.KESTREL
        return 'C:\\home\\%s%s' % (user, path[len(home):].replace('/', '\\'))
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
# The shell draws this list with its own 16x16 bitmaps, not with the 3-D controls: heavy black
# boxes and circles and a grey folder.  Copied pixel by pixel from a real Folder Options > View
# (shell2/refs/lwc-w2k-folderoptions-view.gif; the Sams book's screenshot shows the same ones).
_E, _W = '................', '..#############.'
_BOX = [_E] * 2 + [_W] * 2 + ['..##.........##.'] * 9 + [_W] * 2 + [_E]
_TICK = ['..##.........##.', '..##.......#.##.', '..##......##.##.', '..##.#...###.##.', '..##.##.###..##.',
         '..##.#####...##.', '..##..###....##.', '..##...#.....##.', '..##.........##.']
_RING = [_E] * 2 + ['......####......', '....########....', '...###....###...', '...##......##...',
                    '..##........##..', '..##........##..', '..##........##..', '..##........##..',
                    '...##......##...', '...###....###...', '....########....', '......####......', _E, _E]
_DOT = {6: '..##...##...##..', 7: '..##..####..##..', 8: '..##..####..##..', 9: '..##...##...##..'}
LIST_ART = {
    ('check', False): _BOX,
    ('check', True): _BOX[:4] + _TICK + _BOX[13:],
    ('radio', False): _RING,
    ('radio', True): [_DOT.get(y, row) for y, row in enumerate(_RING)],
    ('group', False): [_E, '..yyyyy#........', '.y...ggy#.......', 'ygggggggyyyyyy..', 'y...........gg#.'] +
                      ['y.gggggggggggg#.'] * 7 + ['yggggggggggggg#.', '.##############.', _E, _E],
}
LIST_INK = {'#': (0, 0, 0), 'g': (0.753, 0.753, 0.753), 'y': (0.502, 0.502, 0)}


def list_image(kind, active, sensitive, scale):
    """cairo surface (16x16 logical, every pixel doubled at 2x) of one of the bitmaps above."""
    key = (kind, active, sensitive, scale)
    if key not in list_image.cache:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 16 * scale, 16 * scale)
        cr = cairo.Context(surf)
        cr.scale(scale, scale)
        for y, row in enumerate(LIST_ART[(kind, active and kind != 'group')]):
            for x, c in enumerate(row):
                if c == '.' and kind != 'group':
                    continue
                if c == '.':                       # the folder's white parts; outside it the list is white too
                    cr.set_source_rgb(1, 1, 1)
                else:
                    cr.set_source_rgb(*(LIST_INK[c] if sensitive else (0.502, 0.502, 0.502)))
                cr.rectangle(x, y, 1, 1)
                cr.fill()
        surf.set_device_scale(scale, scale)
        list_image.cache[key] = surf
    return list_image.cache[key]


list_image.cache = {}


class LabelRenderer(Gtk.CellRendererText):
    """Win2K tree-view label: the selection colours only the label, not the whole row."""

    def do_render(self, cr, tv, bg, area, flags):
        if flags & Gtk.CellRendererState.SELECTED:
            lay = tv.create_pango_layout(self.get_property('text') or '')
            x = area.x + self.get_padding()[0]
            cr.set_source_rgb(*((0.039, 0.141, 0.416) if tv.has_focus() else (0.831, 0.816, 0.784)))
            cr.rectangle(x - 3, bg.y, lay.get_pixel_size()[0] + 5, bg.height)
            cr.fill()
        Gtk.CellRendererText.do_render(self, cr, tv, bg, area, flags)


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
        self.set_level_indentation(19)             # Win2K tree view: image width + 3
        self.get_style_context().add_class('paneless-checklist')
        col = Gtk.TreeViewColumn()
        self.image = Gtk.CellRendererPixbuf()
        self.image.set_fixed_size(16, 16)
        txt = LabelRenderer()
        txt.set_padding(5, 0)
        txt.set_fixed_size(16, 16)                # as narrow as the box; it gets the rest of the row
        col.pack_start(self.image, False)
        col.pack_start(txt, True)
        col.set_cell_data_func(self.image, self._image_data)
        col.add_attribute(txt, 'text', self.COL_TEXT)
        col.add_attribute(txt, 'sensitive', self.COL_SENS)
        self.append_column(col)
        self.connect('button-press-event', self._click)
        self.connect('key-press-event', self._key)

    def _image_data(self, col, cell, model, it, _):
        r = model[it]
        cell.set_property('surface', list_image(r[self.COL_KIND], r[self.COL_ACTIVE], r[self.COL_SENS],
                                                self.get_scale_factor()))

    def _click(self, w, ev):
        """A click on the image or the label changes the item (a double click: twice)."""
        if ev.button != 1 or ev.window != self.get_bin_window() or ev.type == Gdk.EventType._3BUTTON_PRESS:
            return False
        hit = self.get_path_at_pos(int(ev.x), int(ev.y))
        if not hit or not hit[0]:
            return False
        path = hit[0]
        left = self.level_x(path)
        right = left + 22 + self.create_pango_layout(self.store[path][self.COL_TEXT]).get_pixel_size()[0]
        if left <= ev.x < right and ev.type == Gdk.EventType.BUTTON_PRESS:
            self._toggled(None, path.to_string())
        elif left <= ev.x < right and ev.type == Gdk.EventType._2BUTTON_PRESS:
            return True                            # its two presses were handled one by one
        return False

    def level_x(self, path):
        return self.get_level_indentation() * (path.get_depth() - 1)

    def add(self, parent, kind, text, key=None, active=False, grp=None, icon_name=None, sensitive=True):
        it = self.store.append(parent, [kind, text, active, key or '', grp or '', icon_name or '', sensitive])
        return it

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_space:
            m, it = self.get_selection().get_selected()
            if it:
                self._toggled(None, m.get_path(it).to_string())
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):       # Enter is OK, whatever is selected here
            return self.get_toplevel().activate_default()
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
