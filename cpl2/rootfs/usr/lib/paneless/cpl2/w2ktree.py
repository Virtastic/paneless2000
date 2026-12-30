"""The tree of comctl32 (SysTreeView32) as Windows 2000 draws it: rows of 16 px, 19 px for each level, dotted lines, the 9 x 9 boxes with
+ and -, and a selection that covers the name only.  Measured on the real "Browse for Folder" window (filedlg/refs/ms-browseforfolder.gif).

It is a GtkTreeView whose one cell draws the whole row, so the keyboard, type-ahead and the screen reader work as in every other list.
Used by Create Shortcut, its Browse window and Remove Shortcuts/Folders.
"""
from cplbase import Gtk, Gdk, GLib, GdkPixbuf, Pango, cpl, rgb, fill, sunken, FACE, WINDOW, SELBG, SHADOW, WINTEXT, SELTEXT, TEXT
from gi.repository import Gio, PangoCairo
import cairo

ROW, INDENT, TEXT_X = 16, 19, 19        # TEXT_X: from the picture to the name's box
ICON, NAME, DATA, UNREAD = range(4)     # columns of the store; UNREAD: the children are read when the row is opened

CSS = b"""
treeview.view.w2k-tree16 { -GtkTreeView-vertical-separator: 0; -GtkTreeView-horizontal-separator: 0; -GtkTreeView-expander-size: 4;
  outline-width: 0; outline-style: none; }
treeview.view.w2k-tree16:selected:selected, treeview.view.w2k-tree16:selected:selected:focus, treeview.view.w2k-tree16:selected:selected:backdrop {
  background-color: transparent; background-image: none; color: #000000; outline-width: 0; outline-style: none; }
entry.w2k-label-edit, entry.w2k-label-edit:focus { border: 1px solid #000000; border-image: none; border-radius: 0; box-shadow: none;
  background-image: none; background-color: #ffffff; padding: 0 1px; margin: 0; min-height: 13px; }
.paneless-dlgpage .paneless-button, .paneless-cpl2-sized { min-width: 0; min-height: 0; padding: 0 2px; }
.paneless-cpl2-sized { padding-bottom: 2px; }
.paneless-sheet > stack { padding: 0; }
"""
_ready = []


def styles():
    """The styles of the tree and of the template pages, for a program that has not loaded them"""
    if not _ready:
        for css in (cpl.CSS, CSS):
            prov = Gtk.CssProvider()
            prov.load_from_data(css)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        _ready.append(True)


_icons = {}


def icon_surface(gicon, scale):
    """A 16 px picture at the screen's own resolution, never blurred"""
    if gicon is None:
        return None
    try:
        key = (gicon.to_string(), scale)
    except (AttributeError, TypeError):
        key = (id(gicon), scale)
    if key not in _icons:
        pb = None
        try:
            if isinstance(gicon, Gio.FileIcon):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_size(gicon.get_file().get_path(), 16 * scale, 16 * scale)
            else:
                theme = Gtk.IconTheme.get_default()
                info = theme.lookup_by_gicon_for_scale(gicon, 16, scale, Gtk.IconLookupFlags.FORCE_SIZE) or \
                    theme.lookup_icon_for_scale('text-x-generic', 16, scale, Gtk.IconLookupFlags.FORCE_SIZE)
                pb = info.load_icon() if info else None
        except (GLib.Error, TypeError):
            pb = None
        if pb is not None and pb.get_width() != 16 * scale:
            pb = pb.scale_simple(16 * scale, 16 * scale, GdkPixbuf.InterpType.NEAREST if pb.get_width() * 2 == 16 * scale else GdkPixbuf.InterpType.BILINEAR)
        _icons[key] = Gdk.cairo_surface_create_from_pixbuf(pb, scale, None) if pb is not None else None
    return _icons[key]


class Row(Gtk.CellRendererText):
    """one row: lines, box, picture and name"""
    __gtype_name__ = 'W2KTreeRow'
    level, kids, open_, more, gicon = 0, False, False, (), None

    def do_render(self, cr, tv, bg, _cell, _flags):
        x0, y = bg.x, bg.y
        ix = x0 + tv.icon_x(self.level)
        cx, cy = ix - 11, y + 8
        rgb(cr, SHADOW)
        if tv.lines and (self.level or tv.at_root):
            for x in range(cx, ix, 2):
                cr.rectangle(x, cy, 1, 1)
            first = self.level == 0 and self.first          # the first row of all has nothing above it
            for yy in range(y + 8 if first else y, y + ROW if self.more[-1] else cy + 1, 2):
                cr.rectangle(cx, yy, 1, 1)
            for lv, more in enumerate(self.more[:-1]):
                if more and (lv or tv.at_root):
                    for yy in range(y, y + ROW, 2):
                        cr.rectangle(x0 + tv.icon_x(lv) - 11, yy, 1, 1)
            cr.fill()
        if tv.buttons and self.kids and (self.level or tv.at_root):
            fill(cr, cx - 4, cy - 4, 9, 9, SHADOW)
            fill(cr, cx - 3, cy - 3, 7, 7, WINDOW)
            fill(cr, cx - 2, cy, 5, 1, WINTEXT)
            if not self.open_:
                fill(cr, cx, cy - 2, 1, 5, WINTEXT)
        s = icon_surface(self.gicon, tv.get_scale_factor())
        if s is not None:
            cr.set_source_surface(s, ix, y)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
        if self.edited:
            return
        lay = tv.create_pango_layout(self.get_property('text') or '')
        w = lay.get_pixel_size()[0]
        lx, colour = ix + TEXT_X, WINTEXT
        focus = tv.has_focus()
        if self.chosen and (focus or tv.always):
            fill(cr, lx, y, w + 4, 15, SELBG if focus else FACE)
            colour = SELTEXT if focus else TEXT
        rgb(cr, colour)
        cr.move_to(lx + 2, y + 1)
        PangoCairo.show_layout(cr, lay)
        if self.chosen and tv.has_visible_focus():          # DrawFocusRect turns the colours round: light dots on the blue
            cr.set_source_rgb(0.96, 0.85, 0.5)
            for i in range(0, w + 4, 2):
                cr.rectangle(lx + i, y, 1, 1)
                cr.rectangle(lx + i, y + 14, 1, 1)
            for j in range(0, 15, 2):
                cr.rectangle(lx, y + j, 1, 1)
                cr.rectangle(lx + w + 3, y + j, 1, 1)
            cr.fill()


class Tree(Gtk.TreeView):
    """lines, buttons, at_root, always: TVS_HASLINES, TVS_HASBUTTONS, TVS_LINESATROOT, TVS_SHOWSELALWAYS.
    read(iter): fills a row that was added with unread=True when it is opened for the first time."""

    def __init__(self, lines=True, buttons=True, at_root=False, always=True, read=None):
        self.store = Gtk.TreeStore(object, str, object, bool)
        super().__init__(model=self.store, headers_visible=False, show_expanders=False, level_indentation=0,
                         enable_search=True, search_column=NAME)            # the keys module looks for what is typed
        self.lines, self.buttons, self.at_root, self.always, self.read = lines, buttons, at_root, always, read
        self.on_enter = self.on_open = None                 # Enter; double click on a row without children
        self._edit = None
        self.get_style_context().add_class('w2k-tree16')
        self.cell = Row(ypad=0, xpad=0)
        col = Gtk.TreeViewColumn()
        col.set_sizing(Gtk.TreeViewColumnSizing.AUTOSIZE)
        col.pack_start(self.cell, True)
        col.add_attribute(self.cell, 'text', NAME)
        col.set_cell_data_func(self.cell, self._data)
        self.append_column(col)
        self.connect('button-press-event', self._press)
        self.connect('key-press-event', self._key)
        self.connect('test-expand-row', self._opening)
        self._first = self.connect_after('map', self._first_look)
        for s in ('focus-in-event', 'focus-out-event'):
            self.connect(s, lambda *_a: self.queue_draw())

    # ---- drawing
    def icon_x(self, level):
        return INDENT * (level + (1 if self.at_root else 0))

    def _data(self, _col, cell, m, it, _d):
        path, more, up = m.get_path(it), [], it
        while up is not None:
            more.insert(0, m.iter_next(up) is not None)
            up = m.iter_parent(up)
        cell.set_property('text', m[it][NAME])
        cell.gicon, cell.level, cell.kids, cell.more = m[it][ICON], len(more) - 1, m.iter_has_child(it), more
        cell.open_, cell.first = self.row_expanded(path), path.get_indices() == [0]
        cell.chosen = self.get_selection().iter_is_selected(it)
        cell.edited = self._edit is not None and self._edit[1].valid() and self._edit[1].get_path() == path
        cell.set_fixed_size(self.icon_x(cell.level) + TEXT_X + self.create_pango_layout(m[it][NAME] or '').get_pixel_size()[0] + 5, ROW)

    # ---- content
    def new_node(self, parent, gicon, name, data=None, unread=False):
        it = self.store.append(parent, [gicon, name, data, unread])
        if unread:
            self.store.append(it, [None, '', None, False])  # makes the row show its +
        return it

    def _opening(self, _tv, it, _path):
        if self.store[it][UNREAD]:
            self.store[it][UNREAD] = False
            ghost = self.store.iter_children(it)
            if self.read:
                self.read(it)
            self.store.remove(ghost)
            if not self.store.iter_has_child(it):
                self.queue_draw()
                return True                                 # nothing in it: the + goes away
        return False

    def current(self):
        """the chosen row, as an iter"""
        return self.get_selection().get_selected()[1]

    def data(self):
        it = self.current()
        return self.store[it][DATA] if it is not None else None

    def go(self, it):
        """choose a row; what is above it is opened"""
        p = self.store.get_path(it)
        up = p.copy()
        if p.get_depth() > 1 and up.up():
            self.expand_to_path(up)
        self.set_cursor(p, None, False)
        if self.get_mapped():
            self.scroll_to_cell(p, None, False, 0, 0)

    def _first_look(self, *_a):
        """before it is on the screen GTK does not know the heights yet and would scroll too far"""
        self.disconnect(self._first)

        def later():
            it = self.current()
            if it is not None and self.get_mapped():
                self.get_vadjustment().set_value(0)
                self.scroll_to_cell(self.store.get_path(it), None, False, 0, 0)
            return False
        GLib.idle_add(later)

    def look_for(self, test):
        """the first row whose data passes test(data)"""
        found = []
        self.store.foreach(lambda m, _p, it: (test(m[it][DATA]) and found.append(it.copy())) or bool(found))
        return found[0] if found else None

    def switch(self, p):
        """open or close a row; a chosen row that disappears hands over to the one that was closed"""
        if not self.row_expanded(p):
            return self.expand_row(p, False)
        it = self.current()
        inside = it is not None and self.store.get_path(it).is_descendant(p)
        self.collapse_row(p)
        if inside:
            self.set_cursor(p, None, False)
        return True

    # ---- mouse and keyboard
    def _press(self, _w, ev):
        if ev.window != self.get_bin_window():
            return False
        self.end_edit(True)
        hit = self.get_path_at_pos(int(ev.x), int(ev.y))
        self.grab_focus()
        if hit is None:
            return True
        p = hit[0]
        it = self.store.get_iter(p)
        ix, kids = self.icon_x(p.get_depth() - 1), self.store.iter_has_child(it)
        right = ix + TEXT_X + self.create_pango_layout(self.store[it][NAME] or '').get_pixel_size()[0] + 4
        if ix - INDENT <= ev.x < ix:                        # the box counts over the whole height of the row
            if self.buttons and kids and ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS:
                self.switch(p)
            return True
        if not ix <= ev.x < right:                          # beside the name: nothing is chosen
            return True
        if ev.type == Gdk.EventType.BUTTON_PRESS:
            self.set_cursor(p, None, False)
        elif ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
            if kids:
                self.switch(p)
            elif self.on_open:
                self.on_open()
        return True

    def _key(self, _w, ev):
        it = self.current()
        if it is None or ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        p, k = self.store.get_path(it), ev.keyval
        if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if self.on_enter:
                self.on_enter()
            else:
                self.get_toplevel().activate_default()
        elif k in (Gdk.KEY_Right, Gdk.KEY_KP_Right):
            if not self.row_expanded(p):
                self.expand_row(p, False)
            elif self.store.iter_has_child(it):
                self.set_cursor(self.store.get_path(self.store.iter_children(it)), None, False)
        elif k in (Gdk.KEY_Left, Gdk.KEY_KP_Left, Gdk.KEY_BackSpace):
            if k != Gdk.KEY_BackSpace and self.row_expanded(p):
                self.collapse_row(p)
            elif p.get_depth() > 1 and p.up():
                self.set_cursor(p, None, False)
        elif k in (Gdk.KEY_plus, Gdk.KEY_KP_Add):
            self.expand_row(p, False)
        elif k in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self.collapse_row(p)
        elif k == Gdk.KEY_F2 and self.on_rename:
            self.on_rename()
        else:
            return False
        return True

    on_rename = None

    # ---- a name typed in the tree (TVS_EDITLABELS)
    def frame(self):
        """what goes into the window: the tree in its sunken frame, with room for the edit box above it"""
        self.over = Gtk.Overlay()
        self.sw = sunken(self)
        self.over.add(self.sw)
        return self.over

    def edit_name(self, it, done):
        """The name of the row becomes an edit box.  done(text): it was finished; Esc leaves the name as it is."""
        self.end_edit(True)
        self.go(it)
        path = self.store.get_path(it)
        e = Gtk.Entry(text=self.store[it][NAME], has_frame=False, width_chars=1, valign=Gtk.Align.START, halign=Gtk.Align.START)
        e.get_style_context().add_class('w2k-label-edit')
        self._edit = (e, Gtk.TreeRowReference.new(self.store, path), done)
        self.over.add_overlay(e)

        def place(*_a):
            r = self.get_cell_area(path, self.get_column(0))
            x, y = self.convert_bin_window_to_widget_coords(self.icon_x(path.get_depth() - 1) + TEXT_X, r.y)
            w = e.create_pango_layout(e.get_text() + 'x').get_pixel_size()[0] + 10
            e.set_margin_start(max(2, x + 2))
            e.set_margin_top(max(2, y + 2))
            e.set_size_request(min(max(w, 20), max(20, self.get_allocated_width() - x - 2)), 15)
            return False
        e.connect('changed', place)
        e.connect('key-press-event', self._edit_key)
        e.connect('focus-out-event', lambda *_a: GLib.idle_add(self.end_edit, True) and False)
        place()
        e.show()
        e.grab_focus()
        e.select_region(0, -1)
        self.queue_draw()

    def _edit_key(self, _e, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Escape):
            self.end_edit(ev.keyval != Gdk.KEY_Escape, True)
            return True
        return False

    def end_edit(self, keep, back=False):
        if self._edit is not None:
            (e, _row, done), self._edit = self._edit, None
            text = e.get_text().strip()
            e.destroy()
            if keep:
                done(text)
            if back:
                self.grab_focus()
            self.queue_draw()
        return False
