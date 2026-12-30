# PANELESS Explorer - Windows 2000 list view (Large Icons / Small Icons / List / Details / Thumbnails)
# and the Folders tree. Both are drawn by hand so that spacing, selection and focus look exactly like
# comctl32 5.81 on Windows 2000.  Only the visible items are laid out text-wise and painted.
import math, os, hashlib, re
import time as time_mod
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GObject, GLib, Pango, Gio, GdkPixbuf
import cairo
import w2kdraw as D
import paneless_a11y as a11y
import shellns as ns
import dropping
import columns
import docprops
import folderlook
import places

LARGE, SMALL, LIST, DETAILS, THUMBS = 'icons', 'smallicons', 'list', 'details', 'thumbnails'

LABEL_MAX = {SMALL: 230, LIST: 260}      # the widest name a column of these views makes room for
CELL_W, CELL_H = 75, 75          # IconSpacing / IconVerticalSpacing (75 px)
ROW_H = 17                        # small icon / list / details row
TH_BOX = 96                       # thumbnail size
TH_CELL_W, TH_CELL_H = 112, 128


def default_columns(kind):
    if kind == ns.FOUND:
        import searchbar
        return list(searchbar.COLUMNS)
    if kind in ns.VFOLDERS:
        import shellfolders
        return list(shellfolders.get(kind).columns)
    if kind == ns.MYCOMPUTER:
        return [('name', 'Name', 140, 0), ('type', 'Type', 110, 0), ('total', 'Total Size', 80, 1),
                ('free', 'Free Space', 80, 1)]
    if kind == 'trash':
        return [('name', 'Name', 120, 0), ('orig', 'Original Location', 120, 0), ('deleted', 'Date Deleted', 108, 0),
                ('type', 'Type', 120, 0), ('size', 'Size', 48, 1)]
    if kind == 'briefcase':                 # shell32 8982
        return [('name', 'Name', 120, 0), ('x:bstatus', 'Status', 108, 0), ('x:bwhere', 'Sync Copy In', 144, 0), ('size', 'Size', 72, 1), ('type', 'Type', 108, 0),
                ('mtime', 'Modified', 108, 0)]
    if kind == ns.CONTROLPANEL:
        return [('name', 'Name', 140, 0), ('comment', 'Comment', 300, 0)]
    # widths measured on refs/wh-win2000_03.png (Name 120, Size 96) and gbg-trashcan.png (Type 120, dates 108)
    return [('name', 'Name', 120, 0), ('size', 'Size', 96, 1), ('type', 'Type', 120, 0),
            ('mtime', 'Modified', 108, 0)]


def cell_text(it, key):
    if key == 'name':
        return it.name
    if key == 'size':
        return '' if it.is_dir or it.size < 0 else ns.fmt_kb(it.size)
    if key == 'type':
        return it.tname
    if key == 'mtime':
        return ns.fmt_date(it.mtime)
    if key == 'total':
        return ns.fmt_bytes(it.extra['total']) if it.extra.get('total') else ''
    if key == 'free':
        return ns.fmt_bytes(it.extra['free']) if it.extra.get('total') else ''
    if key == 'orig':
        o = it.extra.get('orig') or ''
        return ns.win_path(Gio.File.new_for_path(os.path.dirname(o)).get_uri(), full=True) if o else ''
    if key == 'deleted':
        d = it.extra.get('deleted', '')
        try:
            dt = GLib.DateTime.new_from_iso8601(d, GLib.TimeZone.new_local())
            return ns.fmt_date(dt.to_unix()) if dt else d
        except Exception:
            return d
    if key == 'comment':
        return it.extra.get('comment', '')
    if columns.knows(key):
        return columns.text(it, key)
    if key.startswith('x:'):        # column of a virtual folder
        return it.extra.get(key[2:]) or ''
    return ''


def special_info(it):
    """what the system folders say about themselves: InfoTip of their CLSID (shell32, mydocs; strings 9730 and 10114)"""
    if it.uri.startswith('trash:'):
        return 'Stores deleted items until you permanently remove them from your computer'
    if ns.path_of(it.uri) == ns.DOCS:
        return 'Stores and manages documents'
    return {ns.MYCOMPUTER: 'Displays the files and folders on your computer',
            ns.NETWORK: 'Displays the computers on your network',
            ns.NEARME: 'Displays computers in your workgroup',
            ns.ENTIRENET: 'Displays all computers, printers, files and folders, and people on your network',
            ns.CONTROLPANEL: 'Customizes the appearance of your desktop and configures your computer'}.get(it.uri)


def info_tip(it):
    """The pop-up description.  shell32: HKCR\\*\\InfoTip = prop:Type;Author;Title;Subject;Comment;Size, folders only Comment"""
    if it.kind in ('special', 'drive', 'virtual') or it.uri.startswith('trash:') and it.kind != 'trashitem':
        return special_info(it) or it.extra.get('comment') or ''
    if it.kind == 'launcher' or it.link or (it.path or '').lower().endswith('.lnk'):     # shell32's CShellLink: the comment, else string 4098
        import props
        if it.extra.get('comment') == 'Browses the Internet':        # users made before release 17
            return 'Finds and displays information and Web sites on the Internet'
        return it.extra.get('comment') or ''.join('Location: ' + p for p in [props.shortcut_location(it)] if p)
    if it.is_dir:
        return folderlook.read(it.path)['comment'] if it.path and it.path.startswith('/') else ''
    doc = docprops.get(it.path) if it.kind == 'file' else {}
    lines = ['Type: ' + it.tname] if it.tname else []
    lines += ['%s: %s' % (k.capitalize(), doc[k]) for k in ('author', 'title', 'subject', 'comment') if doc.get(k)]
    if it.size > 0:
        lines.append('Size: ' + ns.fmt_bytes(it.size))
    return '\n'.join(lines)


def sort_key(key):
    if key == 'size':
        return lambda it: (it.link or not it.is_dir, it.size, it.sortname)
    if key == 'type':
        return lambda it: (it.link or not it.is_dir, it.tname.casefold(), it.sortname)
    if key == 'mtime':
        return lambda it: (it.link or not it.is_dir, it.mtime, it.sortname)
    if columns.knows(key):
        return lambda it: (it.link or not it.is_dir, columns.raw(it, key), it.sortname)
    if key in ('orig', 'deleted', 'total', 'free'):
        return lambda it: (it.extra.get(key) or ('' if key in ('orig', 'deleted') else 0), it.sortname)
    if key.startswith('x:'):
        # 'sort' holds the raw value of columns that do not sort as text; the wizard item stays first
        def k(it):
            v = (it.extra.get('sort') or {}).get(key, it.extra.get(key[2:]) or '')
            return (it.extra.get('order', 0), v.casefold() if isinstance(v, str) else v, it.sortname)
        return k
    return lambda it: ((0, (it.extra or {}).get('order', 0)) if it.kind in ('special', 'drive', 'virtual') or
                       'order' in (it.extra or {}) else (1, 0),
                       it.link or not it.is_dir, it.sortname)


class Thumbnailer:
    """freedesktop thumbnail cache + Tumbler (org.freedesktop.thumbnails.Thumbnailer1) for misses."""
    def __init__(self):
        self.cache = {}
        self.pending = set()
        self.proxy = None
        self.listeners = []
        try:
            self.proxy = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SESSION, Gio.DBusProxyFlags.DO_NOT_AUTO_START_AT_CONSTRUCTION, None,
                'org.freedesktop.thumbnails.Thumbnailer1', '/org/freedesktop/thumbnails/Thumbnailer1',
                'org.freedesktop.thumbnails.Thumbnailer1', None)
            self.proxy.connect('g-signal', self._on_signal)
        except GLib.Error:
            self.proxy = None

    def path_for(self, uri, large=False):
        md5 = hashlib.md5(uri.encode()).hexdigest()
        base = os.path.join(GLib.get_user_cache_dir(), 'thumbnails')
        for d in (('large', 'normal') if large else ('normal', 'large')):
            p = os.path.join(base, d, md5 + '.png')
            if os.path.exists(p):
                return p
        return None

    def get(self, it, scale):
        key = (it.uri, scale)
        if key in self.cache:
            return self.cache[key]
        p = self.path_for(it.uri, scale > 1)
        if p:
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(p, TH_BOX * scale - 2 * scale, TH_BOX * scale - 2 * scale, True)
                s = Gdk.cairo_surface_create_from_pixbuf(pb, scale, None)
                self.cache[key] = (s, pb.get_width() // scale, pb.get_height() // scale)
                return self.cache[key]
            except GLib.Error:
                pass
        self.request(it)
        return None

    def request(self, it):
        if not self.proxy or it.uri in self.pending or it.is_dir:
            return
        ct = it.info.get_content_type() if it.info else None
        if not ct or not (ct.startswith('image/') or ct.startswith('video/') or ct == 'application/pdf'):
            return
        self.pending.add(it.uri)
        try:
            self.proxy.call('Queue', GLib.Variant('(asasssu)', ([it.uri], [ct], 'normal', 'default', 0)),
                            Gio.DBusCallFlags.NONE, -1, None, None, None)
        except Exception:
            pass

    def _on_signal(self, proxy, sender, signal, params):
        if signal == 'Ready':
            uris = params.unpack()[1]
            for u in uris:
                self.pending.discard(u)
                for s in (1, 2):
                    self.cache.pop((u, s), None)
            for cb in self.listeners:
                cb()


THUMBS_SVC = None

try:    # wine/: Windows programs (.exe, .scr) and .ico files show their own icon (cached, never waits)
    import sys as _sys
    _sys.path.append('/usr/lib/paneless/wine')
    import exeicons as _EXEICONS
except Exception:
    _EXEICONS = None


def item_icon(it, size, scale, redraw=None):
    g = _EXEICONS.gicon(it, size * scale, redraw) if _EXEICONS else None
    return g or it.gicon or 'text-x-generic'


def _again(typed):
    """the same letter several times goes on to the next name with it"""
    return typed[0] if typed == typed[0] * len(typed) else typed


class ShellView(places.Places, dropping.DropSide, Gtk.Layout):
    look = {}                 # folderlook: background picture and colours of the names

    __gsignals__ = {
        'item-activated': (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        'selection-changed': (GObject.SignalFlags.RUN_FIRST, None, ()),
        'context-menu': (GObject.SignalFlags.RUN_FIRST, None, (object, object)),
        'hover-changed': (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        'rename-item': (GObject.SignalFlags.RUN_FIRST, None, (object, str)),
        'drop-files': (GObject.SignalFlags.RUN_FIRST, None, (object, object, int)),
        'back-forward': (GObject.SignalFlags.RUN_FIRST, None, (int,)),
        'columns-changed': (GObject.SignalFlags.RUN_FIRST, None, ()),        # or the order of the items: worth remembering
    }

    def __init__(self):
        super().__init__()
        global THUMBS_SVC
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK |
                        Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.items = []
        self.mode = LARGE
        self.sel = set()
        self.focus = -1
        self.anchor = -1
        self.hover = -1
        self.set_columns(default_columns(None))
        self.sort = ('name', True)
        self.rects = []          # per item: (x, y, w, h) cell
        self.content_w = self.content_h = 0
        self._layout_w = -1
        self._band = None
        self._press = None
        self._grab = (0, 0)
        self._drop_target = -1
        self._typeahead = ''
        self._ta_time = 0
        self._editing = None
        self._cut = set()
        self.header = None
        self.list_col_w = 120
        self.places_init()
        self.connect('draw', self._draw)
        self.connect('size-allocate', self._on_alloc)
        self.single_click = False      # Folder Options: single-click to open an item
        self.underline_always = True
        self._hover = -1
        self.connect('button-press-event', self._press_ev)
        self.connect('button-release-event', self._release_ev)
        self.connect('motion-notify-event', self._motion_ev)
        self.connect('leave-notify-event', self._leave_ev)
        self.show_infotips = True      # Folder Options: pop-up description for folder and desktop items
        self.set_has_tooltip(True)
        self.connect('query-tooltip', self._tip)
        self.connect('key-press-event', self._key_ev)
        self.connect('focus-in-event', lambda *a: self.queue_draw())
        self.connect('focus-out-event', lambda *a: self.queue_draw())
        # drag and drop
        self.drop_side_init(choose_action)
        self.connect('drag-data-get', self._drag_get)
        self.connect('drag-begin', self._drag_begin)
        self.folder_uri = None
        self.drop_folder_uri = None
        if THUMBS_SVC is None:
            THUMBS_SVC = Thumbnailer()
        THUMBS_SVC.listeners.append(self.queue_draw)
        a11y.items(self, self._names, self._read, 'list', 'Contents')
        self.get_vadjustment().connect('value-changed', lambda *_: a11y.changed(self))

    def _names(self):
        """For screen readers: what can be seen, and the item with the focus"""
        ox, oy = int(self.get_hadjustment().get_value()), int(self.get_vadjustment().get_value())
        clip = Gdk.Rectangle()
        clip.x, clip.y, clip.width, clip.height = ox, oy, self.get_allocated_width(), self.get_allocated_height()
        out, on = [], self.has_focus()
        for i in sorted(set(self._visible_range(clip)) | ({self.focus} if self.focus >= 0 else set())):
            if i >= min(len(self.rects), len(self.items)):
                continue
            it, (x, y, w, h) = self.items[i], self.rects[i]
            if i != self.focus and (y + h < oy or y > oy + clip.height or x + w < ox or x > ox + clip.width):
                continue
            more = ', '.join(t for t in (str(cell_text(it, c[0]) or '') for c in self.columns if c[0] != 'name') if t) if self.mode == DETAILS else ''
            out.append(a11y.item(it.uri, 'list item', it.name, x - ox, y - oy, w, h, 'spf' + ('S' if i in self.sel else '') + ('F' if on and i == self.focus else ''),
                                 description=more))
        return out

    def _read(self, uri):
        it = next((i for i in self.items if i.uri == uri), None)
        if it is not None:
            self.emit('item-activated', it)

    # ------------------------------------------------------------------ columns
    def set_columns(self, cols):
        self.columns, self.spare = cols, columns.spare(cols)            # shown; can be added
        self.column_order = [c[0] for c in self.columns + self.spare]

    def _name_col(self):
        """left edge and width of the Name column"""
        x = 0
        for c in self.columns:
            if c[0] == 'name':
                return x, c[2]
            x += c[2]
        return 0, self.columns[0][2]

    def fit_column(self, idx):
        """as wide as its longest text (double click on the edge of the heading, Ctrl+Num +)"""
        key, title, w, right = self.columns[idx]
        lo, w = D.layout(self, ''), 0
        for it in self.items:
            lo.set_text(cell_text(it, key) or '', -1)
            w = max(w, D.text_size(lo)[0] + (28 if key == 'name' else 13))
        self.columns[idx] = (key, title, max(w, 20), right)
        self._relayout()

    # ------------------------------------------------------------------ data
    def set_items(self, items, keep=None):
        self.end_edit(False)
        old_sel = {self.items[i].uri for i in self.sel} if keep else set()
        old_focus = self.items[self.focus].uri if keep and 0 <= self.focus < len(self.items) else None
        self.items = sorted(items, key=sort_key(self.sort[0]), reverse=not self.sort[1])
        if not self.sort[1] and self.sort[0] == 'name':
            self.items = sorted(items, key=lambda it: (it.link or not it.is_dir, it.sortname), reverse=False)[::-1]
        self.sel = {i for i, it in enumerate(self.items) if it.uri in old_sel}
        self.focus = next((i for i, it in enumerate(self.items) if it.uri == old_focus), 0 if self.items else -1)
        self.anchor = self.focus
        self.hover = -1
        self._relayout()
        if not keep:
            self.get_vadjustment().set_value(0)
            self.get_hadjustment().set_value(0)
        self.emit('selection-changed')

    def add_items(self, batch):
        # keep sorted with folders first: merge
        key = sort_key(self.sort[0])
        sel_uris = {self.items[i].uri for i in self.sel}
        fu = self.items[self.focus].uri if (self.sel or self.focus > 0) and 0 <= self.focus < len(self.items) else None
        if fu is None and self.items or not self.items and batch:
            self.focus = 0
        self.items.extend(batch)
        self.items.sort(key=key, reverse=not self.sort[1])
        if sel_uris or fu:
            self.sel = {i for i, it in enumerate(self.items) if it.uri in sel_uris}
            self.focus = next((i for i, it in enumerate(self.items) if it.uri == fu), 0 if self.items else -1)
        self._relayout()

    def resort(self, key=None, asc=None):
        if key is not None:
            if asc is None:
                asc = not self.sort[1] if self.sort[0] == key else True
            self.sort = (key, asc)
        self.set_items(list(self.items), keep=True)
        if self.header:
            self.header.queue_draw()

    def set_mode(self, mode):
        self.end_edit(True)
        self.mode = mode
        if self.header:
            self.header.set_visible(mode == DETAILS)
        self._relayout()
        self.get_vadjustment().set_value(0)
        self.get_hadjustment().set_value(0)
        self._scroll_to(self.focus)

    def menu_rect(self, it):
        """where the menu opens that the keyboard asked for: at the item, as in Windows, or in the upper left corner"""
        r = Gdk.Rectangle()
        r.width = r.height = 1
        if it in self.items:
            i = self.items.index(it)
            self._scroll_to(i)
            x, y, w, h = self.rects[i]
            r.x, r.y = int(x + min(w, 32) // 2), int(y + min(h, 32) // 2)
        else:
            r.x, r.y = int(self.get_hadjustment().get_value()), int(self.get_vadjustment().get_value())
        return r

    def selected(self):
        return [self.items[i] for i in sorted(self.sel) if i < len(self.items)]

    def select_uri(self, uri, focus=True):
        for i, it in enumerate(self.items):
            if it.uri == uri or ns.norm_uri(it.uri) == uri:
                self.sel = {i}
                self.focus = self.anchor = i
                self._scroll_to(i)
                GLib.timeout_add(150, lambda: self.sel == {i} and self._scroll_to(i) and False)   # a new window's scroll bar has no length yet
                self.queue_draw()
                self.emit('selection-changed')
                return True
        return False

    def select_all(self):
        self.sel = set(range(len(self.items)))
        self.queue_draw()
        self.emit('selection-changed')

    def invert_selection(self):
        self.sel = set(range(len(self.items))) - self.sel
        self.queue_draw()
        self.emit('selection-changed')

    def set_cut(self, uris):
        self._cut = set(uris)
        self.queue_draw()

    # ------------------------------------------------------------------ layout
    def _fd(self):
        return self.get_pango_context().get_font_description()

    def _label_w(self, it):
        lo = it._lo
        if lo is None or lo[0] != 'w':
            w = D.text_size(D.layout(self, it.name))[0]
            it._lo = ('w', w)
            return w
        return lo[1]

    def _on_alloc(self, w, alloc):
        if alloc.width != self._layout_w or self.mode == LIST:
            self._relayout()

    def _relayout(self):
        alloc = self.get_allocation()
        W = max(1, alloc.width)
        H = max(1, alloc.height)
        self._layout_w = alloc.width
        n = len(self.items)
        rects = []
        if self.mode in (LARGE, THUMBS):
            cw, ch = (CELL_W, CELL_H) if self.mode == LARGE else (TH_CELL_W, TH_CELL_H)
            o = 0 if self.mode == LARGE else 2           # large icons start in the corner (refs/gbg-controlpanel)
            cols = max(1, (W - o) // cw)
            # like the list view control: if the icons fit without a vertical scrollbar at the full
            # width, lay out for the full width (GTK would otherwise keep a scrollbar-wide layout)
            par = self.get_parent()
            if isinstance(par, Gtk.ScrolledWindow):
                pa = par.get_allocation()
                fcols = max(1, (pa.width - o) // cw)
                # the list view only needs room for the last row's icon + two label lines, not a full cell
                last = 2 + 32 + 4 + 28 if self.mode == LARGE else ch
                if fcols > cols and o + (max(1, (n + fcols - 1) // fcols) - 1) * ch + last <= pa.height:
                    cols = fcols
            for i in range(n):
                r, c = divmod(i, cols)
                rects.append((o + c * cw, o + r * ch, cw, ch))
            rows = (n + cols - 1) // cols
            last = 2 + 32 + 4 + 28 if self.mode == LARGE else ch
            self.content_w, self.content_h = W, o + max(0, rows - 1) * ch + last + 2
            rects = self.place(rects, cw, ch, cols)
            if rects and self.loose() and not self.auto:
                self.content_w, self.content_h = max(r[0] + cw for r in rects), max(r[1] for r in rects) + last + 2
        elif self.mode == SMALL:
            maxw = max([self._label_w(it) for it in self.items] + [40])
            cw = min(max(maxw, 30), LABEL_MAX[SMALL]) + 16 + 3 + 4 + 18
            cols = max(1, (W - 2) // cw)
            for i in range(n):
                r, c = divmod(i, cols)
                rects.append((2 + c * cw, 1 + r * ROW_H, cw, ROW_H))
            rows = (n + cols - 1) // cols
            self.content_w, self.content_h = W, 2 + rows * ROW_H + 2
            rects = self.place(rects, cw, ROW_H, cols)
            if rects and self.loose() and not self.auto:
                self.content_w, self.content_h = max(r[0] + cw for r in rects), max(r[1] for r in rects) + ROW_H + 3
        elif self.mode == LIST:
            maxw = max([self._label_w(it) for it in self.items] + [40])
            cw = min(maxw, LABEL_MAX[LIST]) + 16 + 3 + 4 + 18
            per_col = max(1, (H - 4) // ROW_H)
            for i in range(n):
                c, r = divmod(i, per_col)
                rects.append((2 + c * cw, 1 + r * ROW_H, cw, ROW_H))
            ncols = (n + per_col - 1) // per_col
            self.content_w, self.content_h = 2 + ncols * cw + 2, H
        else:  # DETAILS
            tw, nx = sum(c[2] for c in self.columns), self._name_col()[0]
            for i in range(n):
                rects.append((nx, i * ROW_H, tw, ROW_H))
            self.content_w, self.content_h = max(W, tw), n * ROW_H + 2
        self.rects = rects
        self.set_size(max(1, self.content_w if self.mode in (LIST, DETAILS) or self.loose() else W), max(1, self.content_h))
        self.queue_draw()
        if self.header:
            self.header.queue_draw()

    def _visible_range(self, clip):
        """Indices whose cells intersect the clip (cheap for grids)."""
        n = len(self.rects)
        if not n:
            return range(0)
        if self.mode == DETAILS:
            a = max(0, int(clip.y // ROW_H) - 1)
            b = min(n, int((clip.y + clip.height) // ROW_H) + 2)
            return range(a, b)
        if self.loose():
            return range(n)
        if self.mode in (LARGE, THUMBS, SMALL):
            ch = CELL_H if self.mode == LARGE else (TH_CELL_H if self.mode == THUMBS else ROW_H)
            cols = 1
            if n > 1:
                cols = sum(1 for r in self.rects[:200] if r[1] == self.rects[0][1])
            a = max(0, (int(clip.y) // ch - 1) * cols)
            b = min(n, (int(clip.y + clip.height) // ch + 2) * cols)
            return range(a, b)
        return range(n)

    # geometry of the parts of an item
    def _icon_rect(self, i):
        x, y, w, h = self.rects[i]
        if self.mode == LARGE:
            return (x + (w - 32) // 2, y + 2, 32, 32)
        if self.mode == THUMBS:
            return (x + (w - TH_BOX) // 2, y + 2, TH_BOX, TH_BOX)
        if self.mode == DETAILS:
            return (x + 2, y, 16, 16)
        return (x + 2, y, 16, 16)

    def _label_layout(self, i, full=False):
        it = self.items[i]
        if self.mode in (LARGE, THUMBS):
            lw = (CELL_W - 2) if self.mode == LARGE else TH_CELL_W - 4
            lo = D.layout(self, it.name, width=lw, wrap=True, align=Pango.Alignment.CENTER)
            if not full:
                lo.set_ellipsize(Pango.EllipsizeMode.END)
                lo.set_height(-2)
                if self.mode == LARGE and lo.is_ellipsized():   # comctl32 cuts it at the width of the longest line of the whole name:
                    whole = D.layout(self, it.name, width=lw, wrap=True)                # "Dial-up Co..." but "Modem ..."
                    cut = max(whole.get_line_readonly(k).get_pixel_extents()[1].width for k in range(whole.get_line_count()))
                    a = lo.get_line_readonly(0).length
                    raw = it.name.encode()
                    one, two = raw[:a].decode('utf-8', 'ignore').rstrip(), raw[a:].decode('utf-8', 'ignore').lstrip()
                    lo = D.layout(self, one + '\n' + D.win_ellipsize(self, two, None, cut), width=lw, wrap=True,
                                  align=Pango.Alignment.CENTER)
            return lo
        if self.mode == DETAILS:
            colw = self._name_col()[1] - 22
            return D.layout(self, D.win_ellipsize(self, it.name, None, colw - 4))
        if self._label_w(it) > LABEL_MAX[self.mode]:             # a longer name ends in "..." instead of running into the next column
            return D.layout(self, D.win_ellipsize(self, it.name, None, LABEL_MAX[self.mode]))
        return D.layout(self, it.name)

    def _label_rect(self, i, lo=None):
        x, y, w, h = self.rects[i]
        lo = lo or self._label_layout(i, full=self._is_full(i))
        tw, th = D.text_size(lo)
        if self.mode in (LARGE, THUMBS):
            ink, log = lo.get_pixel_extents()
            lw = log.width
            iy = y + 2 + (32 + 4 if self.mode == LARGE else TH_BOX + 2)
            return (x + (w - lw) // 2 - 2 + (log.x if log.x < 0 else 0), iy, lw + 4, th + 2)
        if self.mode == DETAILS:
            return (x + 19, y + 1, tw + 4, ROW_H - 2)
        return (x + 19, y + 1, tw + 4, ROW_H - 2)

    def _is_full(self, i):
        return self.mode in (LARGE, THUMBS) and i == self.focus and i in self.sel and self.has_focus()

    def hit(self, x, y, labels_too=True):
        near = self._visible_range(_R(x, y, 1, 1))
        for i in reversed(near) if self.loose() else near:             # icons can lie on one another: the last one painted is on top
            if i >= len(self.rects):
                break
            if self.loose():
                rx, ry, rw, rh = self.rects[i]
                if not (rx <= x < rx + rw and ry <= y < ry + rh + (200 if i == self.focus else 0)):
                    continue
            if self.mode == DETAILS:
                rx, ry, rw, rh = self.rects[i]
                if ry <= y < ry + rh and rx <= x < rx + 23 + self._label_rect(i)[2]:
                    return i
                continue
            ix, iy, iw, ih = self._icon_rect(i)
            if ix <= x < ix + iw and iy <= y < iy + ih:
                return i
            lx, ly, lw, lh = self._label_rect(i)
            if (ix if self.mode in (SMALL, LIST) else lx) <= x < lx + lw and ly <= y < ly + lh:       # no gap between picture and name
                return i
        return -1

    def _scroll_to(self, i):
        if not (0 <= i < len(self.rects)):
            return
        x, y, w, h = self.rects[i]
        va = self.get_vadjustment()
        ha = self.get_hadjustment()
        if y < va.get_value():
            va.set_value(y)
        elif y + h > va.get_value() + va.get_page_size():
            va.set_value(y + h - va.get_page_size())
        if self.mode == LIST or self.loose():
            if x < ha.get_value():
                ha.set_value(x)
            elif x + w > ha.get_value() + ha.get_page_size():
                ha.set_value(x + w - ha.get_page_size())

    # ------------------------------------------------------------------ painting
    def _draw(self, w, cr):
        cr.save()
        try:
            return self._paint(w, cr)
        finally:
            cr.restore()                # or GTK draws the edit box of a name once more scrolled away from its place

    def _paint(self, w, cr):
        bw = self.get_bin_window()
        if not Gtk.cairo_should_draw_window(cr, bw):
            return False
        Gtk.cairo_transform_to_window(cr, w, bw)       # GTK hands over widget coordinates: without this nothing scrolls
        ok, clip = Gdk.cairo_get_clip_rectangle(cr)
        alloc = self.get_allocation()
        D.fill(cr, clip.x, clip.y, clip.width, clip.height, D.WINDOW)
        if self.look.get('surface') is not None:                         # Customize This Folder: background picture
            cr.save()
            cr.rectangle(clip.x, clip.y, clip.width, clip.height)
            cr.clip()
            cr.set_source_surface(self.look['surface'], 0, 0)
            cr.get_source().set_extend(cairo.EXTEND_REPEAT)
            cr.paint()
            cr.restore()
        scale = self.get_scale_factor()
        focused = self.has_focus()
        for i in self._visible_range(clip):
            if i >= len(self.rects):
                break
            x, y, cw, ch = self.rects[i]
            if x > clip.x + clip.width or x + cw < clip.x or y > clip.y + clip.height or y + ch < clip.y and i != self.focus:
                continue
            self._paint_item(cr, i, scale, focused)
        if self._band:
            x0, y0, x1, y1 = self._band
            D.dotted_rect(cr, int(min(x0, x1)), int(min(y0, y1)), int(abs(x1 - x0)) + 1, int(abs(y1 - y0)) + 1)
        return False

    def _paint_item(self, cr, i, scale, focused, drag=False):
        """drag: for the drag picture, as Windows makes it: not selected, name in black, only the first column"""
        it = self.items[i]
        sel = not drag and (i in self.sel or i == self._drop_target)
        ghost = it.uri in self._cut or it.hidden
        ix, iy, iw, ih = self._icon_rect(i)
        isel = sel and (focused or i == self._drop_target)
        if self.mode == THUMBS:
            if not drag:
                D.fill(cr, ix, iy, iw, ih, D.WINDOW)
            th = THUMBS_SVC.get(it, scale) if not it.is_dir else None
            if th:
                s, tw, thh = th
                D.paint_surface(cr, s, ix + (iw - tw) // 2, iy + (ih - thh) // 2)
            else:
                surf = D.icon_surface(item_icon(it, 32, scale, self.queue_draw), 32, scale)
                D.paint_icon(cr, surf, ix + (iw - 32) // 2, iy + (ih - 32) // 2, False, ghost)
                if it.link or it.kind == 'launcher' and self.folder_uri not in (ns.CONTROLPANEL, ns.NETWORK):
                    D.overlay_link(cr, ix + (iw - 32) // 2, iy + (ih - 32) // 2, 32, scale)
                elif it.shared or it.offline:
                    D.overlay_link(cr, ix + (iw - 32) // 2, iy + (ih - 32) // 2, 32, scale, 'offline' if it.offline else 'share')
            if sel:
                bc = D.SEL if focused else D.FACE
                for k in range(2):
                    cr.set_source_rgb(*bc)
                    cr.rectangle(ix + k + 0.5, iy + k + 0.5, iw - 1 - 2 * k, ih - 1 - 2 * k)
                    cr.set_line_width(1)
                    cr.stroke()
            else:
                cr.set_source_rgb(*D.FACE)
                cr.set_line_width(1)
                cr.rectangle(ix + 0.5, iy + 0.5, iw - 1, ih - 1)
                cr.stroke()
        else:
            size = 32 if self.mode == LARGE else 16
            surf = D.icon_surface(item_icon(it, size, scale, self.queue_draw), size, scale)
            D.paint_icon(cr, surf, ix, iy, isel, ghost, size)
            if it.link or it.kind == 'launcher' and self.folder_uri not in (ns.CONTROLPANEL, ns.NETWORK):
                D.overlay_link(cr, ix, iy, size, scale)
            elif it.shared or it.offline:
                D.overlay_link(cr, ix, iy, size, scale, 'offline' if it.offline else 'share')
        if self._editing is not None and self._editing[0] == i:
            return
        lo = self._label_layout(i, full=self._is_full(i))
        lx, ly, lw, lh = self._label_rect(i, lo)
        if sel:
            D.fill(cr, lx, ly, lw, lh, D.SEL if (focused or i == self._drop_target) else D.FACE)
        elif self.look.get('back') and not drag:
            D.fill(cr, lx, ly, lw, lh, self.look['back'])
        own = self.look.get('text') or D.TEXT
        tc = D.SELTEXT if sel and (focused or i == self._drop_target) else D.TEXT if drag or sel else own
        if self.single_click and (self.underline_always or i == self._hover):
            # web-style ("single-click") icon titles: underlined, hot-track blue when not selected
            al = Pango.AttrList()
            al.insert(Pango.attr_underline_new(Pango.Underline.SINGLE))
            lo.set_attributes(al)
            if not sel:
                tc = D.LINK
        elif lo.get_attributes() is not None:
            lo.set_attributes(None)
        if self.mode in (LARGE, THUMBS):
            D.draw_centered(cr, lo, lx + 2, lw - 4, ly + (0 if self.mode == LARGE else 1), tc)
        else:
            D.draw_layout(cr, lo, lx + 2, ly + 1, tc)
        if drag:
            return
        if i == self.focus and focused:
            D.dotted_rect(cr, lx, ly, lw, lh, (1, 1, 1) if sel else (0, 0, 0)) if False else \
                _focus_rect(cr, lx, ly, lw, lh, sel)
        if self.mode == DETAILS:
            x = 0
            for key, title, cw, right in self.columns:
                txt = cell_text(it, key) if key != 'name' else ''
                if txt:
                    txt = D.win_ellipsize(self, txt, None, cw - 12)
                    lo2 = D.layout(self, txt)
                    tw2 = D.text_size(lo2)[0]
                    tx = x + cw - 6 - tw2 if right else x + 6
                    D.draw_layout(cr, lo2, tx, self.rects[i][1] + 2, own)
                x += cw

    # ------------------------------------------------------------------ mouse
    def _slow_cancel(self):
        t, self._slow_timer = getattr(self, '_slow_timer', 0), 0
        if t:
            GLib.source_remove(t)

    def _slow_fire(self, item):
        self._slow_timer = 0
        win = self.get_toplevel()
        if self.has_focus() and self.selected() == [item] and hasattr(win, 'rename_selected'):
            win.rename_selected()
        return False

    def _press_ev(self, w, ev):
        # Win2K: a second, slower click on the name of the one selected item starts Rename
        self._slow = -1
        if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button == 1 and self.has_focus() and not self.single_click and \
                not ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.MOD1_MASK):
            j = self.hit(ev.x, ev.y)
            if j >= 0 and self.sel == {j}:
                lx, ly, lw, lh = self._label_rect(j)
                if lx <= ev.x < lx + lw and ly <= ev.y < ly + lh:
                    self._slow = j
        self.grab_focus()
        if ev.button in (8, 9):
            self.emit('back-forward', -1 if ev.button == 8 else 1)
            return True
        i = self.hit(ev.x, ev.y)
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        shift = ev.state & Gdk.ModifierType.SHIFT_MASK
        self._slow_cancel()
        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
            self._press = None                  # a box that opens now gets the release: the next move would start a drag
            if i >= 0:
                win = self.get_toplevel()
                if ev.state & Gdk.ModifierType.MOD1_MASK and hasattr(win, 'properties'):
                    win.properties()                        # Alt+double-click = Properties
                elif shift and self.items[i].is_dir and hasattr(win, 'app'):
                    win.app.open_window(self.items[i].location, explore=True)   # Shift+double-click = Explore
                else:
                    self.emit('item-activated', self.selected() or [self.items[i]])
            return True
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        if ev.button == 3:
            if i >= 0 and i not in self.sel:
                self.sel = {i}
                self.focus = self.anchor = i
                self.emit('selection-changed')
            elif i < 0 and not ctrl:
                if self.sel:
                    self.sel = set()
                    self.emit('selection-changed')
            self.queue_draw()
            self._press = (ev.x, ev.y, i, 3, ev.time)
            return True
        if ev.button != 1:
            return False
        if i >= 0 and i in self.sel and (ctrl or shift):
            # already selected: it may be the start of a drag with Ctrl or Shift, so the click counts when the button comes up
            self._press, self._late = (ev.x, ev.y, i, 1, ev.time), ev.time
            return True
        if i >= 0:
            if shift and self.anchor >= 0:
                rng = self.span(self.anchor, i)
                self.sel = (self.sel | rng) if ctrl else rng
            elif ctrl:
                self.sel ^= {i}
                self.anchor = i
            else:
                if i not in self.sel:
                    self.sel = {i}
                self.anchor = i
            self.focus = i
            self._press = (ev.x, ev.y, i, 1, ev.time)
        else:
            if not ctrl:
                self.sel = set()
            self._band = [ev.x, ev.y, ev.x, ev.y]
            self._band_base = set(self.sel)
            self._press = None
        self.queue_draw()
        self.emit('selection-changed')
        return True

    def _release_ev(self, w, ev):
        if self._band:
            self._band = None
            self.queue_draw()
            return True
        p = self._press
        self._press = None
        if p and ev.button == 3:
            i = self.hit(ev.x, ev.y)
            self.emit('context-menu', ev, self.items[i] if i >= 0 else None)
            return True
        if p and ev.button == 1 and ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK) and \
                p[2] in self.sel and getattr(self, '_late', None) == p[4]:
            i = p[2]
            if ev.state & Gdk.ModifierType.SHIFT_MASK and self.anchor >= 0:
                rng = self.span(self.anchor, i)
                self.sel = (self.sel | rng) if ev.state & Gdk.ModifierType.CONTROL_MASK else rng
            else:
                self.sel ^= {i}
                self.anchor = i
            self.focus = i
            self.queue_draw()
            self.emit('selection-changed')
        elif p and ev.button == 1 and not (ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK)):
            i = self.hit(ev.x, ev.y)
            if i >= 0 and i == p[2] and len(self.sel) > 1:
                self.sel = {i}
                self.queue_draw()
                self.emit('selection-changed')
            if self.single_click and i >= 0 and i == p[2]:
                self.emit('item-activated', [self.items[i]])
            elif i >= 0 and i == getattr(self, '_slow', -1) == p[2]:
                self._slow_cancel()
                ms = Gtk.Settings.get_default().get_property('gtk-double-click-time')
                self._slow_timer = GLib.timeout_add(ms, self._slow_fire, self.items[i])
        return True

    def _motion_ev(self, w, ev):
        if self.single_click and not self.underline_always:
            h = self.hit(ev.x, ev.y)
            if h != self._hover:
                self._hover = h
                self.queue_draw()
        if self._band:
            self._band[2], self._band[3] = ev.x, ev.y
            x0, y0, x1, y1 = self._band
            bx0, bx1 = sorted((x0, x1)); by0, by1 = sorted((y0, y1))
            new = set()
            for i in range(len(self.rects)):
                if self.mode == DETAILS:
                    lx, ly, lw, lh = self.rects[i][0], self.rects[i][1], 19 + self._label_rect(i)[2], ROW_H
                else:
                    ix, iy, iw, ih = self._icon_rect(i)
                    lx2, ly2, lw2, lh2 = self._label_rect(i)
                    lx, ly = min(ix, lx2), iy
                    lw, lh = max(ix + iw, lx2 + lw2) - lx, ly2 + lh2 - iy
                if lx < bx1 and lx + lw > bx0 and ly < by1 and ly + lh > by0:
                    new.add(i)
            if ev.state & Gdk.ModifierType.CONTROL_MASK:
                new = self._band_base ^ new
            if new != self.sel:
                self.sel = new
                self.emit('selection-changed')
            self._autoscroll(ev.y)
            self.queue_draw()
            return True
        p = self._press
        if p and p[2] >= 0 and (abs(ev.x - p[0]) > 4 or abs(ev.y - p[1]) > 4):
            self._press, self._grab, self.asks = None, (int(p[0]), int(p[1])), p[3] == 3
            tl = Gtk.TargetList.new([Gtk.TargetEntry.new('text/uri-list', 0, 0)])
            acts = Gdk.DragAction.COPY | Gdk.DragAction.MOVE | Gdk.DragAction.LINK
            if p[3] == 3:
                acts |= Gdk.DragAction.ASK
            self.drag_begin_with_coordinates(tl, acts, p[3], ev, int(ev.x), int(ev.y))
            return True
        i = self.hit(ev.x, ev.y)
        if i != self.hover:
            self.hover = i
            self.emit('hover-changed', self.items[i] if i >= 0 else None)
        return False

    def _tip(self, w, x, y, keyboard, tip):
        """the description of the item under the pointer; for a name that is cut off its full text, also without descriptions"""
        if keyboard or self._band or self._editing:
            return False
        i = self.hit(x + self.get_hadjustment().get_value(), y + self.get_vadjustment().get_value())
        if i < 0:
            return False
        it, lo = self.items[i], self._label_layout(i, full=self._is_full(i))
        cut = lo.is_ellipsized() or self.mode in (DETAILS, LIST, SMALL) and lo.get_text() != it.name
        text = '\n'.join(t for t in (it.name if cut else '', info_tip(it) if self.show_infotips else '') if t)
        if not text:
            return False
        r, x0, y0 = self.rects[i], int(self.get_hadjustment().get_value()), int(self.get_vadjustment().get_value())
        tip.set_text(text)
        area = Gdk.Rectangle()
        area.x, area.y, area.width, area.height = int(r[0]) - x0, int(r[1]) - y0, int(r[2]), int(r[3])
        tip.set_tip_area(area)
        return True

    def _leave_ev(self, w, ev):
        if self.hover != -1:
            self.hover = -1
            self.emit('hover-changed', None)

    def _autoscroll(self, y):
        va = self.get_vadjustment()
        top = va.get_value()
        if y < top + 4:
            va.set_value(max(0, y - 8))
        elif y > top + va.get_page_size() - 4:
            va.set_value(min(va.get_upper() - va.get_page_size(), y - va.get_page_size() + 8))

    # ------------------------------------------------------------------ keyboard
    def _neighbour(self, i, dx, dy):
        n = len(self.items)
        if n == 0:
            return -1
        if i < 0:
            return 0
        if self.mode == DETAILS:
            return max(0, min(n - 1, i + dy))
        x, y, w, h = self.rects[i]
        if self.mode == LIST:
            per_col = max(1, (self.get_allocation().height - 4) // ROW_H)
            j = i + dy + dx * per_col
            return max(0, min(n - 1, j))
        if self.loose():
            return self._near(i, dx, dy)
        cols = sum(1 for r in self.rects if r[1] == self.rects[0][1])
        j = i + dx + dy * cols
        if j < 0 or j >= n:
            return i
        return j

    def _key_ev(self, w, ev):
        self._slow_cancel()
        k = ev.keyval
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        shift = ev.state & Gdk.ModifierType.SHIFT_MASK
        alt = ev.state & Gdk.ModifierType.MOD1_MASK
        if alt:
            return False
        moves = {Gdk.KEY_Left: (-1, 0), Gdk.KEY_Right: (1, 0), Gdk.KEY_Up: (0, -1), Gdk.KEY_Down: (0, 1)}
        n = len(self.items)
        target = None
        if k in moves:
            target = self._neighbour(self.focus, *moves[k])
        elif k == Gdk.KEY_Home:
            target = 0
        elif k == Gdk.KEY_End:
            target = n - 1
        elif k in (Gdk.KEY_Page_Down, Gdk.KEY_Page_Up):
            page = max(1, int(self.get_vadjustment().get_page_size() // (ROW_H if self.mode in (DETAILS, SMALL) else CELL_H)))
            if self.mode == DETAILS:
                target = max(0, min(n - 1, self.focus + (page if k == Gdk.KEY_Page_Down else -page)))
            else:
                target = self._neighbour(self.focus, 0, page if k == Gdk.KEY_Page_Down else -page)
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if self.sel:
                self.emit('item-activated', self.selected())
            return True
        elif k == Gdk.KEY_KP_Add and ctrl:
            if self.mode == DETAILS:
                for idx in range(len(self.columns)):
                    self.fit_column(idx)
                self.emit('columns-changed')
            return True
        elif k == Gdk.KEY_space and ctrl and self.focus >= 0:
            self.sel ^= {self.focus}
            self.queue_draw()
            self.emit('selection-changed')
            return True
        elif k == Gdk.KEY_Menu or (k == Gdk.KEY_F10 and shift):
            it = self.items[self.focus] if self.focus in self.sel else next(iter(self.selected()), None)
            self.emit('context-menu', None, it)
            return True
        elif ev.string and ev.string.isprintable() and not ctrl and \
                (ev.string != ' ' or (self._typeahead and ev.time - self._ta_time <= 1000)):     # a space inside a name
            shift = False                 # a capital letter goes to one item; it never selects a row of items
            now = ev.time
            if now - self._ta_time > 1000:
                self._typeahead = ''
            self._ta_time = now
            self._typeahead += ev.string.casefold()
            what = _again(self._typeahead)
            start = self.focus + (1 if len(what) == 1 else 0)
            order = list(range(max(0, start), n)) + list(range(0, max(0, start)))
            for j in order:
                if self.items[j].sortname.startswith(what):
                    target = j
                    break
            if target is None:
                return True
        else:
            return False
        if target is None or target < 0 or n == 0:
            return True
        if shift and self.anchor >= 0:
            self.sel = self.span(self.anchor, target)
        elif ctrl:
            pass
        else:
            self.sel = {target}
            self.anchor = target
        self.focus = target
        self._scroll_to(target)
        self.queue_draw()
        self.emit('selection-changed')
        return True

    # ------------------------------------------------------------------ rename (F2)
    def begin_edit(self, it=None, text=None):
        if it is None:
            if self.focus < 0 or self.focus not in self.sel:
                return
            i = self.focus
        else:
            i = self.items.index(it)
        self._scroll_to(i)
        if self.mode in (LARGE, THUMBS):
            return self._edit_wrapped(i, text or self.items[i].name)
        e = Gtk.Entry()
        e.get_style_context().add_class('paneless-rename')
        e.set_has_frame(False)
        e.set_width_chars(1)                             # or GTK makes the box 20 characters wide
        e.set_text(text or self.items[i].name)
        lx, ly, lw, lh = self._label_rect(i)
        self.put(e, lx, ly - 1)
        e.set_size_request(max(lw + 40, 120), lh + 2)
        self._editing = (i, e)
        e.show()
        e.grab_focus()
        name = self.items[i].name
        dot = name.rfind('.')
        e.select_region(0, -1)
        e.connect('activate', lambda *_: self.end_edit(True))
        e.connect('key-press-event', self._edit_key)
        e.connect('focus-out-event', lambda *_: GLib.idle_add(self.end_edit, True) and False)
        self.queue_draw()

    def _edit_wrapped(self, i, name):
        """Under an icon Windows 2000 edits in a box of several lines: centred, wrapped at the icon's width, growing downwards
        with the text (the desktop's box in deskmenu/ is the same)"""
        x, y, w, h = self.rects[i]
        ly = self._label_rect(i)[1]
        e = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, justification=Gtk.Justification.CENTER, accepts_tab=False,
                         left_margin=1, right_margin=1)
        e.get_style_context().add_class('paneless-rename')
        for side in (Gtk.TextWindowType.LEFT, Gtk.TextWindowType.RIGHT, Gtk.TextWindowType.TOP, Gtk.TextWindowType.BOTTOM):
            e.set_border_window_size(side, 1)            # the black frame
        buf = e.get_buffer()
        buf.set_text(name)
        # a text view asks for the width it would like; in this holder it gets ours and wraps
        box = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.EXTERNAL, vscrollbar_policy=Gtk.PolicyType.EXTERNAL)
        box.add(e)
        # typed into a new line, the view scrolls before the box has grown; the whole name always fits, so it stays at the top
        box.get_vadjustment().connect('value-changed', lambda v: v.get_value() and v.set_value(0))
        self.put(box, x, ly)

        def fit(*_):
            t = buf.get_property('text')
            tw = D.text_size(D.layout(self, t or ' '))[0]
            ew = min(max(tw + 10, 32), w)
            box.set_size_request(ew, D.text_size(D.layout(self, t or ' ', width=ew - 4, wrap=True))[1] + 2)
            self.move(box, x + (w - ew) // 2, ly)
        fit()
        buf.connect('changed', fit)
        self._editing = (i, e)
        e.connect('key-press-event', self._edit_key)
        e.connect('focus-out-event', lambda *_: GLib.idle_add(self.end_edit, True) and False)
        box.show_all()
        e.grab_focus()
        buf.select_range(buf.get_start_iter(), buf.get_end_iter())
        self.queue_draw()

    def _edit_key(self, e, ev):
        if isinstance(e, Gtk.TextView) and ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.end_edit(True)
            return True
        if ev.keyval == Gdk.KEY_Escape:
            self.end_edit(False)
            return True
        if isinstance(e, Gtk.Entry) and ev.keyval in (Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
            if ev.keyval in (Gdk.KEY_Up, Gdk.KEY_Down):  # as in every one-line box of Windows; the list behind it must not get them
                e.emit('move-cursor', Gtk.MovementStep.VISUAL_POSITIONS, 1 if ev.keyval == Gdk.KEY_Down else -1, False)
            return True
        return False

    def end_edit(self, commit):
        if not self._editing:
            return False
        i, e = self._editing
        self._editing = None
        if isinstance(e, Gtk.TextView):                  # a pasted line break is not part of a file name
            text = re.sub(r'[\r\n\t]', ' ', e.get_buffer().get_property('text'))
        else:
            text = e.get_text()
        box = e.get_parent() if isinstance(e, Gtk.TextView) else e
        self.remove(box)
        box.destroy()
        self.grab_focus()
        self.queue_draw()
        if commit and i < len(self.items) and text != self.items[i].name:
            self.emit('rename-item', self.items[i], text)
        return False

    # ------------------------------------------------------------------ drag and drop
    def _drag_begin(self, w, ctx):
        """Windows 2000's picture: every selected item with its name, as they lie in the window, held where the pointer took them.
        dragicons/ (GTK module) makes it see-through."""
        gx, gy = self._grab
        adj = self.get_vadjustment()
        top, bottom = (adj.get_value() - 200, adj.get_value() + adj.get_page_size() + 200) if adj else (-1e9, 1e9)
        boxes = []
        for i in sorted(self.sel):
            if i < len(self.rects) and self.rects[i][1] < bottom and self.rects[i][1] + self.rects[i][3] > top:
                boxes += [self._icon_rect(i), self._label_rect(i)]
        if not boxes:
            return
        x0, y0 = int(min(b[0] for b in boxes)), int(min(b[1] for b in boxes))
        x1, y1 = int(max(b[0] + b[2] for b in boxes)), int(max(b[1] + b[3] for b in boxes))
        k = self.get_scale_factor()
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, (x1 - x0) * k, (y1 - y0) * k)
        s.set_device_scale(k, k)
        cr = cairo.Context(s)
        cr.translate(-x0, -y0)
        for i in sorted(self.sel):
            if i < len(self.rects) and self.rects[i][1] < bottom and self.rects[i][1] + self.rects[i][3] > top:
                self._paint_item(cr, i, k, False, drag=True)
        s.flush()
        s.set_device_offset(-(gx - x0) * k, -(gy - y0) * k)
        Gtk.drag_set_icon_surface(ctx, s)
        # the desktop (dragicons/xfdesktop) puts the files down as they lie here: distance of every icon from the pointer
        try:
            at = self.rects[self.focus] if self.focus in self.sel and self.focus < len(self.rects) else None
            with open(os.path.join(GLib.get_user_runtime_dir(), 'paneless-drag-offsets'), 'w') as f:
                for i in sorted(self.sel):
                    if i >= len(self.rects) or self.items[i].gfile is None:
                        continue
                    ix, iy, iw, ih = self._icon_rect(i)
                    if self.mode == LARGE:
                        dx, dy = ix + iw // 2 - gx, iy + ih // 2 - gy
                    else:                       # other spacing here: one icon below the other, a column for each column
                        at = at or self.rects[i]
                        dx = round((self.rects[i][0] - at[0]) / max(1, self.rects[i][2])) * CELL_W
                        dy = round((self.rects[i][1] - at[1]) / max(1, self.rects[i][3])) * CELL_H
                    f.write('%d %d %s\n' % (dx, dy, self.items[i].gfile.get_uri()))
        except OSError:
            pass

    def drag_uris(self):
        return [it.gfile.get_uri() for it in self.selected() if it.gfile is not None]

    def _drag_get(self, w, ctx, data, info, time):
        give(self, ctx, data)

    def _dnd_at(self, x, y, ctx):
        i = self.hit(x, y)
        if i >= 0 and not (i in self.sel and Gtk.drag_get_source_widget(ctx) is self):
            target, dest = dropping.item_dest(self.items[i])
            if target:
                return i, dest
        return -1, self.folder_uri if dropping.accepts(self.folder_uri) or self._dnd_own(ctx) else None

    def _dnd_mark(self, i):
        i = -1 if i is None else i
        if i != self._drop_target:
            self._drop_target = i
            self.queue_draw()

    def _dnd_allowed(self, ctx, mark, dest, act):
        # onto its own folder: nothing to move, but Ctrl makes a copy, Ctrl+Shift a shortcut, right-drag asks
        return act != Gdk.DragAction.MOVE or mark >= 0 or Gtk.drag_get_source_widget(ctx) is not self or self._dnd_own(ctx)

    def _dnd_own(self, ctx):
        """icons moved about in their own window"""
        return self.mode in places.ROWS and Gtk.drag_get_source_widget(ctx) is self


_given = (set(), 0, 0)


def give(widget, ctx, data):
    """hand the dragged files over"""
    uris = widget.drag_uris()
    try:
        if ctx.get_dest_window().get_window_type() == Gdk.WindowType.FOREIGN:
            uris = [stand_in(u) for u in uris]
    except AttributeError:
        pass
    data.set_uris(uris)
    try:                                    # for a drop on the desktop, see dropped_how()
        state = widget.get_window().get_device_position(ctx.get_device())[3]
    except (AttributeError, TypeError):
        state = Gdk.ModifierType.CONTROL_MASK
    global _given
    _given = (set() if widget.asks else set(uris), time_mod.monotonic(), state)      # right button: the desktop's menu asks


_drives = {}


def stand_in(uri):
    """The desktop (xfdesktop) refuses a whole drive, because the desktop itself is on it. It gets a link with the drive's name
    instead; real_uri() turns it back when the desktop asks this program to do the work."""
    if not dropping.is_root(uri):
        return uri
    d = os.path.join(GLib.get_user_cache_dir(), 'paneless', 'drives')
    p = os.path.join(d, ns.display_name(uri).replace('/', '-').replace(':', ''))
    try:
        os.makedirs(d, exist_ok=True)
        if os.path.islink(p):
            os.unlink(p)
        os.symlink(ns.path_of(uri), p)
    except OSError:
        return uri
    link = Gio.File.new_for_path(p).get_uri()
    _drives[link] = uri
    return link


def real_uri(uri):
    return _drives.get(uri, uri)


def dropped_how(uri, dest_dir):
    """The desktop (xfdesktop) does not know Alt, and asks for a copy for the rest.  'move', 'copy' or 'link' when this file was dragged there from one of our
    windows just now, by the same rules as between two folders; None: it came from somewhere else."""
    uris, when, state = _given
    if uri in _drives.values():                 # a drive is never copied onto the desktop by dragging
        return 'link'
    if uri not in uris or time_mod.monotonic() - when > 3:
        return None
    ctrl, shift = state & Gdk.ModifierType.CONTROL_MASK, state & Gdk.ModifierType.SHIFT_MASK
    if ctrl and shift or state & Gdk.ModifierType.MOD1_MASK and not ctrl and not shift:
        return 'link'
    if ctrl or shift:
        return 'copy' if ctrl else 'move'
    act = dropping.default_action(dest_dir, [uri])
    return 'link' if act == Gdk.DragAction.LINK else 'move' if act == Gdk.DragAction.MOVE else 'copy'


def choose_action(ctx, dest_uri, uris=None):
    """Win2K rules: same drive = move, other drive = copy; Ctrl copy, Shift move, Ctrl+Shift or Alt shortcut."""
    if dest_uri == ns.FOUND:
        return Gdk.DragAction(0)
    if dest_uri in ns.VFOLDERS:             # only a folder that says so takes files (Fonts: installs them)
        return ctx.get_actions() & Gdk.DragAction.COPY if ns.VFOLDERS[dest_uri].get('drop') else Gdk.DragAction(0)
    acts = ctx.get_actions()
    if acts & Gdk.DragAction.ASK and ctx.get_suggested_action() == Gdk.DragAction.ASK:
        return Gdk.DragAction.ASK
    dev = ctx.get_device()
    state = 0
    try:
        win = ctx.get_dest_window()
        _, x, y, state = win.get_device_position(dev)
    except Exception:
        pass
    # GTK3 suggests COPY, never ASK, for a right-button drag; Win2K asks Move Here / Copy Here /
    # Create Shortcut(s) Here when the right button is let go, so ask whenever button 3 is held
    if acts & Gdk.DragAction.ASK and state & Gdk.ModifierType.BUTTON3_MASK:
        return Gdk.DragAction.ASK
    ctrl = state & Gdk.ModifierType.CONTROL_MASK
    shift = state & Gdk.ModifierType.SHIFT_MASK
    if ctrl and shift or state & Gdk.ModifierType.MOD1_MASK and not ctrl and not shift:
        return Gdk.DragAction.LINK
    if ctrl:
        return Gdk.DragAction.COPY
    if shift:
        return Gdk.DragAction.MOVE
    return dropping.default_action(dest_uri, uris)


class _R:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.width, self.height = x, y, w, h


def _focus_rect(cr, x, y, w, h, sel):
    # DrawFocusRect is an XOR: on the blue label it shows as a light dotted line
    cr.save()
    cr.set_source_rgb(*((0.96, 0.85, 0.5) if sel else (0, 0, 0)))
    # a chequered pattern that starts at the frame's first corner (real My Computer and Control Panel)
    for i in range(0, w, 2):
        cr.rectangle(x + i, y, 1, 1)
    for i in range((h + 1) % 2, w, 2):
        cr.rectangle(x + i, y + h - 1, 1, 1)
    for j in range(0, h, 2):
        cr.rectangle(x, y + j, 1, 1)
    for j in range((w + 1) % 2, h, 2):
        cr.rectangle(x + w - 1, y + j, 1, 1)
    cr.fill()
    cr.restore()


class DetailsHeader(Gtk.DrawingArea):
    """comctl32 header control: click sorts, edges change the width (double click: fits), headings can be dragged to another
    place, the right button chooses the columns."""
    H = 17

    def __init__(self, view):
        super().__init__()
        self.view = view
        view.header = self
        self.set_size_request(-1, self.H)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        self.connect('button-release-event', self._release)
        self.connect('motion-notify-event', self._motion)
        self._drag = None               # an edge is being dragged
        self._clicked = False           # the Recycle Bin shows no arrow until a heading was clicked (refs/gbg-trashcan.png)
        self._pressed = -1
        self._x0 = self._x = 0          # where the button went down, where the pointer is
        self._moving = False            # a whole heading is being dragged
        view.get_hadjustment().connect('value-changed', lambda *a: self.queue_draw())
        a11y.items(self, self._names, None, 'panel', 'Headings')

    def _names(self):
        out, x = [], -self._off()
        for key, title, cw, _r in self.view.columns:
            out.append(a11y.item(key, 'table column header', title, x, 0, cw, self.H))
            x += cw
        return out

    def _off(self):
        return int(self.view.get_hadjustment().get_value())

    def _heading(self, cr, x, idx, down=False):
        key, title, cw, right = self.view.columns[idx]
        if down:
            D.edge(cr, x, 0, cw, self.H, D.SHADOW, D.SHADOW)
        else:
            D.edge(cr, x, 0, cw, self.H, D.HILIGHT, D.DKSHADOW); D.edge(cr, x + 1, 1, cw - 2, self.H - 2, D.FACE, D.SHADOW)
        dx = 1 if down else 0
        arrow = self.view.sort[0] == key and cw >= 34 and (self._clicked or self.view.folder_uri not in (ns.TRASH, ns.FOUND))
        lo = D.layout(self, D.win_ellipsize(self, title, None, cw - (28 if arrow else 12)))
        tw = D.text_size(lo)[0]
        tx = x + cw - 6 - tw - (16 if arrow else 0) if right else x + 6
        D.draw_layout(cr, lo, tx + dx, 2 + dx)
        if arrow:
            _sort_arrow(cr, tx + tw + 8 + dx, 5 + dx, self.view.sort[1])

    def _slot(self):
        """the gap between two headings (0 = before the first) that the dragged heading goes to"""
        x = -self._off()
        for i, c in enumerate(self.view.columns):
            if self._x < x + c[2] // 2:
                return i
            x += c[2]
        return len(self.view.columns)

    def _draw(self, w, cr):
        alloc = self.get_allocation()
        D.fill(cr, 0, 0, alloc.width, self.H, D.FACE)
        x = -self._off()
        left = {}
        for idx, c in enumerate(self.view.columns):
            left[idx] = x
            self._heading(cr, x, idx, self._pressed == idx and not self._moving)
            x += c[2]
        left[len(self.view.columns)] = x
        if x < alloc.width:
            D.edge(cr, x, 0, alloc.width - x + 2, self.H, D.HILIGHT, D.DKSHADOW)
            D.edge(cr, x + 1, 1, alloc.width - x, self.H - 2, D.FACE, D.SHADOW)
        if self._moving:
            cr.push_group()
            self._heading(cr, left[self._pressed] + self._x - self._x0, self._pressed)
            cr.pop_group_to_source()
            cr.paint_with_alpha(.5)
            D.fill(cr, max(0, left[self._slot()] - 1), 0, 2, self.H, (0, 0, .5))
        return False

    def _col_at(self, ex):
        x = -self._off()
        for idx, c in enumerate(self.view.columns):
            if abs(ex - (x + c[2])) <= 3:
                return idx, True
            if x <= ex < x + c[2]:
                return idx, False
            x += c[2]
        return -1, False

    def _press(self, w, ev):
        idx, edge = self._col_at(ev.x)
        if ev.button == 3 and ev.type == Gdk.EventType.BUTTON_PRESS:
            if self.view.spare or len(self.view.columns) > 1:
                columns.menu(self.view, ev)
            return True
        if idx < 0 or ev.button != 1:
            return True
        if edge and ev.type == Gdk.EventType._2BUTTON_PRESS:
            self._drag = None
            self.view.fit_column(idx)
            self.view.emit('columns-changed')
        elif ev.type != Gdk.EventType.BUTTON_PRESS and edge:
            pass
        elif edge:
            self._drag = (idx, ev.x, self.view.columns[idx][2])
        else:
            self._pressed, self._x0, self._x = idx, ev.x, ev.x
            self.queue_draw()
        return True

    def _release(self, w, ev):
        if ev.button != 1:
            return True
        if self._drag:
            self._drag = None
            self.view.emit('columns-changed')
        elif self._moving:
            old, new = self._pressed, self._slot()
            self._pressed, self._moving = -1, False
            if new not in (old, old + 1):
                c = self.view.columns.pop(old)
                self.view.columns.insert(new - (new > old), c)
                self.view._relayout()
                self.view.emit('columns-changed')
            self.queue_draw()
        elif self._pressed >= 0:
            idx, self._pressed = self._pressed, -1
            self.queue_draw()
            if self._col_at(ev.x)[0] == idx and 0 <= ev.y < self.H:     # let go elsewhere: nothing happens
                self._clicked = True
                self.view.resort(self.view.columns[idx][0])
                self.view.emit('columns-changed')
        return True

    def _motion(self, w, ev):
        win = self.get_window()
        if self._drag:
            idx, x0, w0 = self._drag
            c = list(self.view.columns[idx])
            c[2] = max(8, int(w0 + ev.x - x0))
            self.view.columns[idx] = tuple(c)
            self.view._relayout()
            self.queue_draw()
            return True
        if self._pressed >= 0:
            self._x = ev.x
            if self._moving or abs(ev.x - self._x0) > 4 and len(self.view.columns) > 1:
                self._moving = True
                self.queue_draw()
            return True
        idx, edge = self._col_at(ev.x)
        if win:
            win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'col-resize') if edge else None)
        return True


def _sort_arrow(cr, x, y, up):
    """the 8x7 triangle beside the title of the column that sorts (S shadow, H light)"""
    rows = ('...SH...', '..SSHH..', '..S..H..', '.SS..HH.', '.S....H.', 'SS....HH', 'HHHHHHHH')
    if not up:
        rows = ('SSSSSSSS',) + rows[-2::-1]
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c != '.':
                D.fill(cr, int(x) + i, int(y) + j, 1, 1, D.SHADOW if c == 'S' else D.HILIGHT)


# =================================================================================================
# Folders tree (Explorer bar)

class TreeNode:
    __slots__ = ('uri', 'name', 'icon', 'children', 'expanded', 'depth', 'parent', 'loaded', 'has_children')

    def __init__(self, uri, name, icon, depth, parent=None, has_children=True):
        self.uri = uri; self.name = name; self.icon = icon; self.depth = depth; self.parent = parent
        self.children = []; self.expanded = False; self.loaded = False; self.has_children = has_children


class FolderTree(dropping.DropSide, Gtk.Layout):
    __gsignals__ = {
        'node-selected': (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        'context-menu': (GObject.SignalFlags.RUN_FIRST, None, (object, str)),
        'drop-files': (GObject.SignalFlags.RUN_FIRST, None, (object, object, int)),
        'rename-node': (GObject.SignalFlags.RUN_FIRST, None, (str, str)),
    }
    INDENT = 19

    def __init__(self):
        super().__init__()
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.KEY_PRESS_MASK |
                        Gdk.EventMask.BUTTON_MOTION_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.cut = set()           # folders that were cut: pale
        self.hot = None            # drawn as selected for a moment: pressed, right-clicked, or files are held over it
        self._down = None          # (folder, x, y, button) while a mouse button is held
        self._dragged = None
        self._editing = None
        self._top = None           # where the tree is scrolled to while it is being read again
        self.root = TreeNode(ns.DESKTOP, 'Desktop', 'user-desktop', 0)
        self.rows = []
        self.selected = None
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)
        self.connect('button-release-event', self._release)
        self.connect('motion-notify-event', self._motion)
        self.connect('key-press-event', self._key)
        self.connect('focus-in-event', lambda *a: self.queue_draw())
        self.connect('focus-out-event', lambda *a: self.queue_draw())
        self.drop_side_init(choose_action)
        self.connect('drag-begin', self._drag_begin)
        self.connect('drag-data-get', lambda w, ctx, data, info, time: give(self, ctx, data))
        self.connect('drag-end', lambda *a: self.set_hot(None))
        self._load(self.root)
        self.root.expanded = True
        self._rebuild()
        a11y.items(self, self._names, lambda u: self._toggle(next(n for n in self.rows if n.uri == u)) if any(n.uri == u for n in self.rows) else None, 'tree', 'Folders')

    def _names(self):
        """For screen readers: the folders that can be seen, and the selected one"""
        ox, oy, on = int(self.get_hadjustment().get_value()), int(self.get_vadjustment().get_value()), self.has_focus()
        H, W, out = self.get_allocated_height(), self.get_allocated_width(), []
        for i, n in enumerate(self.rows):
            y, x = 2 + i * ROW_H - oy, 6 + n.depth * self.INDENT - ox
            sel = n is self.selected
            if sel or -ROW_H < y < H:
                out.append(a11y.item(n.uri, 'tree item', n.name, x, y, max(20, W - x), ROW_H, 'sf' + ('S' if sel else '') + ('F' if sel and on else '') +
                                     ('ep' if n.has_children else '') + ('E' if n.expanded else '')))
        return out

    # children of a node
    def _load(self, node):
        node.loaded = True
        node.children = []
        u = node.uri
        d = node.depth + 1
        if u == ns.DESKTOP:
            node.children = [
                TreeNode(Gio.File.new_for_path(ns.DOCS).get_uri(), 'My Documents', 'folder-documents', d, node),
                TreeNode(ns.MYCOMPUTER, 'My Computer', 'computer', d, node),
                TreeNode(ns.NETWORK, 'My Network Places', 'network-workgroup', d, node),
                TreeNode(ns.TRASH, 'Recycle Bin', 'user-trash-full' if ns.trash_count() else 'user-trash', d, node, False),
            ]
            return
        if u == ns.MYCOMPUTER:
            for letter, name, root, icon, kind, obj in ns.DRIVES.shown():
                # unmounted volumes show too (as in Win2K); selecting one mounts it
                node.children.append(TreeNode(root.get_uri() if root is not None else 'drive:' + letter,
                                              name, icon, d, node))
            if not ns.no_control_panel():
                node.children.append(TreeNode(ns.CONTROLPANEL, 'Control Panel', 'preferences-system', d, node,
                                              bool(ns.cpl_folders())))
            return
        if u == ns.CONTROLPANEL:
            node.children = [TreeNode(c, ns.display_name(c), ns.location_icon(c), d, node, False) for c in ns.cpl_folders()]
            return
        if u in (ns.TRASH, ns.ENTIRENET, ns.NEARME, ns.FOUND) or u in ns.VFOLDERS or u.startswith(('trash:', 'drive:')):
            return
        if u == ns.NETWORK:
            if not ns.paneless_policy.on('NoEntireNetwork'):
                node.children.append(TreeNode(ns.ENTIRENET, 'Entire Network', 'paneless-entire-network', d, node))
            if not ns.paneless_policy.on('NoComputersNearMe'):
                node.children.append(TreeNode(ns.NEARME, 'Computers Near Me', 'paneless-computers-near-me', d, node))
            return
        if ns.closed(u):
            return
        gf = Gio.File.new_for_uri(u)
        try:
            # C:\Program Files: the folder the right side shows (wine_redirect); the addresses keep their short form
            real = ns.gfile_for(ns.norm_uri(u)) or gf
            en = real.enumerate_children('standard::name,standard::type,standard::is-hidden,standard::display-name,standard::is-symlink',
                                       Gio.FileQueryInfoFlags.NONE, None)
            kids = []
            for info in en:
                if info.get_file_type() != Gio.FileType.DIRECTORY or info.get_is_hidden() or \
                        info.get_name().startswith('.'):
                    continue
                cf = gf.get_child(info.get_name())
                p = cf.get_path()
                if ns.root_noise(p) or info.get_is_symlink() and ns.own_link(p):       # a shortcut is not a folder
                    continue
                nm = info.get_display_name()
                icon = 'folder'
                if p in ns.SPECIAL:
                    nm, icon = ns.SPECIAL[p][0], ns.SPECIAL[p][1]
                elif p in ns.OE_DIRS:
                    nm = 'Outlook Express'
                kids.append(TreeNode(cf.get_uri(), nm, icon, d, node))
            if gf.get_path() == ns.DOCS:
                for p in ns.MYDOCS_CHILDREN:
                    if os.path.isdir(p):
                        kids.append(TreeNode(Gio.File.new_for_path(p).get_uri(), ns.SPECIAL[p][0], ns.SPECIAL[p][1], d, node))
            if os.path.realpath(gf.get_path() or '') == '/home' and os.path.isdir(ns.ALL_USERS):
                kids.append(TreeNode(Gio.File.new_for_path(ns.ALL_USERS).get_uri(), 'All Users', 'folder', d, node))
            kids.sort(key=lambda n: n.name.casefold())
            node.children = kids
        except GLib.Error:
            node.children = []
        node.has_children = bool(node.children)

    def _rebuild(self):
        rows = []

        def walk(n):
            rows.append(n)
            if n.expanded:
                for c in n.children:
                    walk(c)
        walk(self.root)
        self.rows = rows
        fd = self.get_pango_context().get_font_description()
        maxw = 0
        for n in rows[:2000]:
            maxw = max(maxw, 6 + n.depth * self.INDENT + 19 + D.text_size(D.layout(self, n.name))[0] + 8)
        self.set_size(max(1, maxw), len(rows) * ROW_H + 4)
        self.queue_draw()

    def _has_kids(self, n):
        if n.loaded:
            return bool(n.children)
        if not n.has_children:
            return False
        if n.uri in (ns.DESKTOP, ns.MYCOMPUTER, ns.NETWORK, ns.CONTROLPANEL):
            return True
        p = ns.path_of(n.uri)
        if p:
            try:
                with os.scandir(ns.wine_redirect(p)) as it:
                    for e in it:
                        if not e.name.startswith('.') and e.is_dir():
                            return True
                if p == ns.DOCS and ns.MYDOCS_CHILDREN:
                    return True
            except OSError:
                return False
            n.has_children = False
            return False
        return True

    def select_uri(self, uri):
        """Expand the tree down to uri (Win2K follows the current folder)."""
        chain = []
        u = uri
        while u and u != ns.DESKTOP:
            chain.append(u)
            u = ns.parent_of(u)
        chain.reverse()
        node = self.root
        for u in chain:
            if not node.loaded:
                self._load(node)
            node.expanded = True
            nxt = next((c for c in node.children if ns.norm_uri(c.uri) == u), None)
            if nxt is None:                                  # made or renamed a moment ago: look again
                old = {c.uri: c for c in node.children}
                self._load(node)
                node.children = [old.get(c.uri, c) for c in node.children]
                nxt = next((c for c in node.children if ns.norm_uri(c.uri) == u), None)
            if nxt is None:
                break
            node = nxt
        self.selected = node
        if node is not self.root and node.uri not in (ns.TRASH, ns.CONTROLPANEL):
            if not node.loaded:
                self._load(node)
            node.expanded = bool(node.children)
        self._rebuild()
        try:
            i = self.rows.index(node)
            va = self.get_vadjustment()
            y = 2 + i * ROW_H
            if y < va.get_value() or y + ROW_H > va.get_value() + va.get_page_size():
                va.set_value(max(0, y - va.get_page_size() / 2))
        except ValueError:
            pass

    def refresh_trash(self):
        """empty / full Recycle Bin, without rebuilding the tree"""
        for n in self.root.children:
            if n.uri == ns.TRASH:
                n.icon = ns.location_icon(ns.TRASH)
                self.queue_draw()

    def refresh_drives(self):
        """a disc or stick came or went: only My Computer's own children are read again"""
        for n in self.root.children:
            if n.uri == ns.MYCOMPUTER and n.loaded:
                old = {c.uri: c for c in n.children}
                n.loaded = False
                self._load(n)
                n.children = [old[c.uri] if c.uri in old and old[c.uri].name == c.name else c for c in n.children]
                if self.selected is not None and self.selected.uri in old and self.selected not in n.children:
                    self.selected = n
                self._rebuild()

    def refresh(self):
        """read the folders again; what is open stays open and the tree stays where it is scrolled"""
        if self._editing or self._down or self.hot:           # not while a name is typed or a folder is held
            GLib.timeout_add(700, lambda: self.refresh() and False)
            return
        sel = self.selected.uri if self.selected else None
        known = {n.uri for n in self.rows}
        opened = {n.uri for n in self.rows if n.expanded}
        va = self.get_vadjustment()
        top = self._top if self._top is not None else va.get_value()
        self.root.loaded = False
        self._load(self.root)

        def reopen(n):
            n.expanded = True
            for c in n.children:
                if c.uri in opened:
                    if not c.loaded:
                        self._load(c)
                    if c.children:
                        reopen(c)
        reopen(self.root)
        if sel:
            self.select_uri(ns.norm_uri(sel))
            n = self.selected
            if n is not None and n.uri in known and n.uri not in opened and n.expanded:      # had been closed by hand
                n.expanded = False
                self._rebuild()
        else:
            self._rebuild()

        def back(last=True):
            va.set_value(min(top, max(0, va.get_upper() - va.get_page_size())))
            if last:
                self._top = None
            return False
        back(False)
        if self._top is None:
            self._top = top
            GLib.timeout_add(150, back)     # GTK takes the bottom scroll bar away and puts it back, which moves the rows

    def _draw(self, w, cr):
        cr.save()
        try:
            return self._paint(w, cr)
        finally:
            cr.restore()                # or GTK draws the edit box of a name once more scrolled away from its place

    def _paint(self, w, cr):
        bw = self.get_bin_window()
        if not Gtk.cairo_should_draw_window(cr, bw):
            return False
        Gtk.cairo_transform_to_window(cr, w, bw)       # GTK hands over widget coordinates: without this nothing scrolls
        ok, clip = Gdk.cairo_get_clip_rectangle(cr)
        D.fill(cr, clip.x, clip.y, clip.width, clip.height, D.WINDOW)
        scale = self.get_scale_factor()
        focused = self.has_focus()
        a = max(0, (clip.y - 2) // ROW_H - 1)
        b = min(len(self.rows), (clip.y + clip.height) // ROW_H + 2)
        grey = (0.5, 0.5, 0.5)
        for i in range(a, b):
            n = self.rows[i]
            y = 2 + i * ROW_H
            ix = 6 + n.depth * self.INDENT
            cy = y + 8
            # dotted tree lines (every other pixel, like comctl32 TVS_HASLINES)
            cr.set_source_rgb(*grey)
            if n.depth > 0:
                px = ix - 11
                for xx in range(px + 1, ix - 1, 2):
                    cr.rectangle(xx, cy, 1, 1)
                # vertical line down through this row if there are later siblings
                sib = n.parent.children
                last = sib[-1] is n
                for yy in range(y + ((y + 1) % 2), cy + 1 if last else y + ROW_H, 2):
                    cr.rectangle(px, yy, 1, 1)
                # ancestors' continuation lines
                anc = n.parent
                while anc is not None and anc.depth > 0:
                    if anc.parent.children[-1] is not anc:
                        ax = 6 + anc.depth * self.INDENT - 11
                        for yy in range(y + ((y + 1) % 2), y + ROW_H, 2):
                            cr.rectangle(ax, yy, 1, 1)
                    anc = anc.parent
                cr.fill()
                if self._has_kids(n):
                    bx, by = px - 4, cy - 4
                    D.fill(cr, bx, by, 9, 9, D.WINDOW)
                    cr.set_source_rgb(*grey)
                    cr.set_line_width(1)
                    cr.rectangle(bx + 0.5, by + 0.5, 8, 8)
                    cr.stroke()
                    D.fill(cr, bx + 2, by + 4, 5, 1, D.TEXT)
                    if not n.expanded:
                        D.fill(cr, bx + 4, by + 2, 1, 5, D.TEXT)
            sel = n is (self.hot or self.selected)
            focused = self.has_focus() or n is self.hot
            surf = D.icon_surface(n.icon, 16, scale)
            D.paint_icon(cr, surf, ix, y, False, n.uri in self.cut, 16)
            if self._editing and self._editing[0] is n:
                continue
            lo = D.layout(self, n.name)
            tw, th = D.text_size(lo)
            lx = ix + 19
            if sel:
                D.fill(cr, lx, y + 1, tw + 4, ROW_H - 2, D.SEL if focused else D.FACE)
            D.draw_layout(cr, lo, lx + 2, y + 2, D.SELTEXT if sel and focused else D.TEXT)
            if sel and focused:
                _focus_rect(cr, lx, y + 1, tw + 4, ROW_H - 2, True)
        return False

    def _row_at(self, y):
        i = int((y - 2) // ROW_H)
        return self.rows[i] if 0 <= i < len(self.rows) else None

    def _toggle(self, n):
        if not n.loaded:
            self._load(n)
        n.expanded = not n.expanded
        if not n.expanded and self.selected is not None:
            p = self.selected
            while p is not None and p is not n:
                p = p.parent
            if p is n and self.selected is not n:
                self.selected = n
                self.emit('node-selected', ns.norm_uri(n.uri))
        self._rebuild()

    def _expand_all(self, n, limit=2000):
        """Keypad *: expand every folder below n (breadth first; symbolic links are not followed, and it stops after
        `limit` folders, since a Linux root can be far deeper than C:\\ ever was)."""
        todo = [n]
        while todo and limit > 0:
            m = todo.pop(0)
            if not self._has_kids(m):
                continue
            if not m.loaded:
                self._load(m)
            m.expanded = True
            limit -= 1
            for c in m.children:
                p = ns.path_of(c.uri) if c.uri else None
                if not (p and os.path.islink(p)):
                    todo.append(c)
        self._rebuild()

    def _press(self, w, ev):
        self.grab_focus()
        n = self._row_at(ev.y)
        if n is None:
            return True
        ix = 6 + n.depth * self.INDENT
        if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button == 1 and n.depth > 0 and ix - 16 <= ev.x < ix - 5:
            self._toggle(n)
            return True
        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
            self._toggle(n)
            return True
        if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button in (1, 3) and ev.x >= ix:
            # the folder is chosen when the button comes up: until then it can still be dragged
            self._down = (n, ev.x, ev.y, ev.button)
            self.set_hot(n)
        return True

    def set_hot(self, n):
        if n is not self.hot:
            self.hot = n
            self.queue_draw()

    def _motion(self, w, ev):
        d = self._down
        if d is None or abs(ev.x - d[1]) <= 4 and abs(ev.y - d[2]) <= 4:
            return False
        self._down = None
        self.set_hot(None)
        if ns.path_of(d[0].uri) is None or d[0].uri.startswith(('shell:', 'trash:', 'drive:')):
            return True                                  # nothing that could be moved or copied
        self._dragged, self.asks = d[0], d[3] == 3
        acts = Gdk.DragAction.COPY | Gdk.DragAction.MOVE | Gdk.DragAction.LINK
        if d[3] == 3:
            acts |= Gdk.DragAction.ASK
        self.drag_begin_with_coordinates(Gtk.TargetList.new([Gtk.TargetEntry.new(dropping.URI_LIST, 0, 0)]), acts, d[3], ev,
                                         int(ev.x), int(ev.y))
        return True

    def _release(self, w, ev):
        d, self._down = self._down, None
        if d is None or ev.button != d[3]:
            return True
        n = d[0]
        if n not in self.rows:
            self.set_hot(None)
        elif d[3] == 3:
            self.emit('context-menu', ev, ns.norm_uri(n.uri))
        else:
            self.hot = None
            self.selected = n
            self.queue_draw()
            self.emit('node-selected', ns.norm_uri(n.uri))
        return True

    # ---- dragging: a folder out of the tree, files into it
    def drag_uris(self):
        return [Gio.File.new_for_path(ns.path_of(self._dragged.uri)).get_uri()] if self._dragged else []

    def _drag_begin(self, w, ctx):
        n, k = self._dragged, self.get_scale_factor()
        lo = D.layout(self, n.name)
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, (19 + D.text_size(lo)[0] + 4) * k, ROW_H * k)
        s.set_device_scale(k, k)
        cr = cairo.Context(s)
        D.paint_icon(cr, D.icon_surface(n.icon, 16, k), 0, 0, False, False, 16)
        D.draw_layout(cr, lo, 21, 2, D.TEXT)
        s.flush()
        s.set_device_offset(-8 * k, -8 * k)
        Gtk.drag_set_icon_surface(ctx, s)

    def _dnd_at(self, x, y, ctx):
        n = self._row_at(y)
        if n is None:
            return None, None
        u = ns.norm_uri(n.uri) if not n.uri.startswith('drive:') else n.uri
        return n, u if dropping.accepts(u) else None

    def _dnd_mark(self, n):
        self.set_hot(n)

    def _dnd_hover(self, n):
        if n in self.rows and not n.expanded and self._has_kids(n):
            self._toggle(n)

    # ---- rename in place
    def begin_edit(self, n):
        self.end_edit(False)
        if n not in self.rows:
            return
        x, y = 6 + n.depth * self.INDENT + 19, 2 + self.rows.index(n) * ROW_H
        e = Gtk.Entry()
        e.get_style_context().add_class('paneless-rename')
        e.set_has_frame(False)
        e.set_width_chars(1)
        e.set_text(n.name)
        self.put(e, x, y)
        e.set_size_request(D.text_size(D.layout(self, n.name))[0] + 24, ROW_H)
        self._editing = (n, e)
        e.show()
        e.grab_focus()
        e.select_region(0, -1)
        e.connect('activate', lambda *_: self.end_edit(True))
        e.connect('key-press-event', lambda _e, ev: ev.keyval == Gdk.KEY_Escape and (self.end_edit(False), True)[1])
        e.connect('focus-out-event', lambda *_: GLib.idle_add(self.end_edit, True) and False)
        self.queue_draw()

    def end_edit(self, commit):
        if self._editing:
            (n, e), self._editing = self._editing, None
            text = e.get_text()
            self.remove(e)
            e.destroy()
            self.grab_focus()
            self.queue_draw()
            if commit and text != n.name:
                self.emit('rename-node', ns.norm_uri(n.uri), text)
        return False

    def selected_rect(self):
        i = self.rows.index(self.selected) if self.selected in self.rows else 0
        return 24, 2 + i * ROW_H, 1, ROW_H

    def _key(self, w, ev):
        if not self.rows:
            return False
        k = ev.keyval
        if (k == Gdk.KEY_Menu or (k == Gdk.KEY_F10 and ev.state & Gdk.ModifierType.SHIFT_MASK)) and self.selected is not None:
            self.emit('context-menu', None, ns.norm_uri(self.selected.uri))
            return True
        n = self.selected or self.rows[0]
        try:
            i = self.rows.index(n)
        except ValueError:
            i = 0
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        page = max(1, int(self.get_vadjustment().get_page_size() // ROW_H) - 1)
        if k == Gdk.KEY_Down:
            i = min(len(self.rows) - 1, i + 1)
        elif k == Gdk.KEY_Up:
            i = max(0, i - 1)
        elif k == Gdk.KEY_Home:
            i = 0
        elif k == Gdk.KEY_End:
            i = len(self.rows) - 1
        elif k == Gdk.KEY_Page_Down:
            i = min(len(self.rows) - 1, i + page)
        elif k == Gdk.KEY_Page_Up:
            i = max(0, i - page)
        # keypad (or plain) + - *: expand, collapse, expand everything below; the selection stays
        elif k in (Gdk.KEY_plus, Gdk.KEY_KP_Add):
            if not n.expanded and self._has_kids(n):
                self._toggle(n)
            return True
        elif k in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            if n.expanded and n.depth > 0:
                self._toggle(n)
            return True
        elif k in (Gdk.KEY_asterisk, Gdk.KEY_KP_Multiply):
            self._expand_all(n)
            return True
        elif k == Gdk.KEY_Right:
            if not n.expanded and self._has_kids(n):
                self._toggle(n)
                return True
            elif n.children:
                i += 1
        elif k == Gdk.KEY_Left:
            if n.expanded and n.depth > 0:
                self._toggle(n)
                return True
            elif n.parent:
                i = self.rows.index(n.parent)
        elif ev.string and ev.string.isprintable() and \
                (ev.string != ' ' or (getattr(self, '_ta', '') and ev.time - self._ta_time <= 1000)):
            # type-ahead over the visible folders
            if ev.time - getattr(self, '_ta_time', 0) > 1000:
                self._ta = ''
            self._ta_time, self._ta = ev.time, self._ta + ev.string.casefold()
            what = _again(self._ta)
            first = i + (1 if len(what) == 1 else 0)
            hit = [j for j in list(range(first, len(self.rows))) + list(range(first))
                   if self.rows[j].name.casefold().startswith(what)]
            if not hit:
                return True
            i = hit[0]
        else:
            return False
        self.selected = self.rows[i]
        va, y = self.get_vadjustment(), 2 + i * ROW_H          # the selection stays in sight
        if y < va.get_value():
            va.set_value(max(0, y - 2))
        elif y + ROW_H > va.get_value() + va.get_page_size():
            va.set_value(y + ROW_H - va.get_page_size())
        self.queue_draw()
        self.emit('node-selected', ns.norm_uri(self.selected.uri))
        return True
