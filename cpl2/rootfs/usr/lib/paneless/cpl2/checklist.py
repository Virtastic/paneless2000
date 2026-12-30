"""The Windows 2000 list with a check box in front of each line (SysListView32 with LVS_EX_CHECKBOXES): lines of 17 px, the box in the
16 px of the state picture, small picture, and a selection that covers the words only, dotted round while the list has the keyboard.

  cl = CheckList([(on, text, picture or None), ...], tick=lambda row, on: ..., flat=True)     # cl.view is the Gtk.TreeView

flat: the plain box with the black frame of 2 px (comctl32 draws it by itself), else the grey one of a program's own state pictures.
Both measured on real pictures: qa/round4/refs gbg_settings_international_win2000pro-1-1 and qa/round10/look/refs/lanprops.png.
"""
from gi.repository import GLib, PangoCairo

from cplbase import Gtk, Gdk, GdkPixbuf, GRAY, SHADOW, SELBG, SELTEXT, TEXT, FACE, WINDOW, fill, pixbuf, rgb, scale_factor

ROW = 17
TICK = ((6, 0), (5, 1), (6, 1), (0, 2), (4, 2), (5, 2), (6, 2), (0, 3), (1, 3), (3, 3), (4, 3), (5, 3), (0, 4), (1, 4), (2, 4), (3, 4),
        (4, 4), (1, 5), (2, 5), (3, 5), (2, 6))


def _css():
    p = Gtk.CssProvider()
    p.load_from_data(b'''treeview.w2k-checklist { -GtkTreeView-vertical-separator: 0; -GtkTreeView-horizontal-separator: 0; -GtkTreeView-expander-size: 8; }
treeview.w2k-checklist.view:selected, treeview.w2k-checklist.view:selected:focus { background: none; outline: none; }''')
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER + 5)


class Box(Gtk.CellRendererToggle):
    def __init__(self, flat):
        super().__init__(xpad=0, ypad=0)
        self.flat = flat
        self.set_fixed_size(16, ROW)                            # GTK keeps 1 px before every cell

    def do_render(self, cr, widget, _bg, area, _flags):
        x, y, on = area.x + 3, area.y + 2, widget.is_sensitive() and self.get_sensitive()
        ink = TEXT if on else SHADOW
        if self.flat:
            fill(cr, x, y, 13, 13, ink)
            fill(cr, x + 2, y + 2, 9, 9, WINDOW)
            tx, ty = 3, 3
        else:
            fill(cr, x, y, 11, 11, SHADOW)
            fill(cr, x + 1, y + 1, 9, 9, WINDOW)
            tx, ty = 2, 2
        if self.get_active():
            for dx, dy in TICK:
                fill(cr, x + tx + dx, y + ty + dy, 1, 1, ink)


class Words(Gtk.CellRendererText):
    """row: height of the line (14 in a list without pictures); bar: False for the further columns, which never show the
    selection and start 2 px further right; both measured on the Environment Variables window (qa/round13/network/compare)
    whole: the bar goes on to the right edge (LVS_EX_FULLROWSELECT)"""
    def __init__(self, always, pic, row=ROW, bar=True, whole=False):
        super().__init__(xpad=0, ypad=0)
        self.row, self.bar, self.pad = row, bar, 0 if row == ROW else 1 if bar else 3
        self.pic = pic                                          # behind a picture: starts 1 px earlier, 4 px wider (measured)
        self.whole = whole
        self.always = always                                    # LVS_SHOWSELALWAYS: the bar stays, grey, without the keyboard
        self.set_fixed_size(-1, row)

    def do_render(self, cr, widget, _bg, area, flags):
        lay = widget.create_pango_layout(self.get_property('text') or '')
        w = lay.get_pixel_size()[0] + (8 if self.pic else 4)
        left = area.x - bool(self.pic) + self.pad
        if self.whole:
            w = area.x + area.width - left
        focus, on = widget.has_focus(), widget.is_sensitive()
        chosen = self.bar and flags & Gtk.CellRendererState.SELECTED and (focus or self.always)
        if chosen:
            fill(cr, left, area.y, w, self.row, SELBG if focus else FACE)
        rgb(cr, SELTEXT if chosen and focus else TEXT if on else GRAY)
        cr.move_to(left + 2, area.y + (self.row - 13) // 2)
        PangoCairo.show_layout(cr, lay)
        if self.bar and focus and flags & Gtk.CellRendererState.FOCUSED:     # DrawFocusRect turns the colours round
            rgb(cr, [255 - v for v in SELBG] if chosen else TEXT)
            for px, py in [(i, j) for i in range(w) for j in (0, self.row - 1)] + [(i, j) for j in range(1, self.row - 1) for i in (0, w - 1)]:
                if (px + py) % 2:
                    cr.rectangle(left + px, area.y + py, 1, 1)
            cr.fill()


class Picture(Gtk.CellRendererPixbuf):
    def __init__(self, always):
        super().__init__(xpad=0, ypad=0)
        self.always, self.name = always, ''
        self.set_fixed_size(16, ROW)

    def do_render(self, cr, widget, _bg, area, flags):
        if not self.name:
            return
        sf, chosen = scale_factor(), flags & Gtk.CellRendererState.SELECTED and widget.has_focus()
        pb = pixbuf(self.name, 'ico', 1)
        if pb is None:
            return
        if chosen:                                              # ILD_SELECTED: every second pixel in the colour of the bar
            pb = pb.copy()
            data, n, row = bytearray(pb.get_pixels()), pb.get_n_channels(), pb.get_rowstride()
            for y in range(pb.get_height()):
                for x in range(y % 2, pb.get_width(), 2):
                    o = y * row + x * n
                    if n < 4 or data[o + 3]:
                        data[o:o + 3] = bytes(int(v) for v in SELBG)
            pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(data)), GdkPixbuf.Colorspace.RGB, n == 4, 8, pb.get_width(), pb.get_height(), row)
        if sf > 1:
            pb = pb.scale_simple(pb.get_width() * sf, pb.get_height() * sf, GdkPixbuf.InterpType.NEAREST)
        cr.set_source_surface(Gdk.cairo_surface_create_from_pixbuf(pb, sf, None), area.x, area.y)
        cr.paint()


def plain_list(tv):
    """a report list of an own making gets the same selection: its cells are Words(..., row=14), Words(..., row=14, bar=False)"""
    if not getattr(CheckList, 'css', False):
        CheckList.css = True
        _css()
    tv.get_style_context().add_class('w2k-checklist')


class CheckList:
    def __init__(self, rows, tick=None, flat=False, always=False, view=None, top=0):
        if not getattr(CheckList, 'css', False):
            CheckList.css = True
            _css()
        self.store = Gtk.ListStore(bool, str, str)
        for on, text, pic in rows:
            self.store.append([on, text, pic or ''])
        tv = self.view = view or Gtk.TreeView()
        tv.set_model(self.store)
        for c in tv.get_columns():
            tv.remove_column(c)
        tv.set_headers_visible(False)
        tv.set_enable_search(False)
        tv.get_style_context().add_class('w2k-checklist')
        tv.set_margin_top(top)
        col = Gtk.TreeViewColumn()
        self.box, self.words = Box(flat), Words(always, any(r[2] for r in rows))
        self.box.set_activatable(tick is not None)
        if tick:
            self.box.connect('toggled', lambda _r, path: tick(int(path), not self.store[path][0]))
        col.pack_start(self.box, False)
        col.add_attribute(self.box, 'active', 0)
        if any(r[2] for r in rows):
            pic = Picture(always)
            col.pack_start(pic, False)
            col.set_cell_data_func(pic, lambda _c, r, m, it, _d: setattr(r, 'name', m[it][2]))
        col.pack_start(self.words, True)
        col.add_attribute(self.words, 'text', 1)
        tv.append_column(col)
        if tick:
            tv.connect('key-press-event', self.key, tick)

    def key(self, tv, ev, tick):
        """The space bar ticks the line, as in Windows"""
        path = tv.get_cursor()[0]
        if ev.keyval != Gdk.KEY_space or path is None:
            return False
        tick(path[0], not self.store[path][0])
        return True
