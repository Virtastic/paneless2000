"""The lists and trees of the consoles, drawn as comctl32 draws them (measured on real pictures of Services, System Information,
Device Manager and Registry Editor, qa/round11/tools). GTK keeps the rows, the keyboard, scrolling and the names for Narrator;
only the painting is ours: heading 17 px, rows from 2 px below it, icon 2 px and text 6 px behind the left edge of a column,
selection from the name on with a dotted focus line, sort arrow behind the title, scroll bar beside the heading."""
import cairo
import paneless_scheme
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo  # noqa: E402

WHITE, BLACK, PAPER = (paneless_scheme.color(n) for n in ('ButtonHilight', 'WindowText', 'Window'))
FACE, SHADOW, DARK, HEADING = (paneless_scheme.color(n) for n in ('ButtonFace', 'ButtonShadow', 'ButtonDkShadow', 'ButtonText'))
HEAD, GAP, INDENT = 17, 2, 19
CSS = b"""
.w2k-list header button, .w2k-list header button:hover, .w2k-list header button:active { padding: 0; margin: 0; border: none; border-image: none;
    box-shadow: none; background: none; min-height: 19px; min-width: 0; }
.w2k-list header button.w2k-nogap { min-height: 17px; }
.w2k-list, .w2k-list:selected, .w2k-list:selected:focus, .w2k-list:hover { background-image: none; outline: none; -GtkTreeView-horizontal-separator: 0;
    -GtkTreeView-vertical-separator: 0; -GtkWidget-focus-line-width: 0; -GtkTreeView-grid-line-width: 0; }
.w2k-list:selected, .w2k-list:selected:focus, .w2k-list:selected:backdrop { background-color: @theme_base_color; }
"""


def colours(w):
    """(background, text) of the selection, from the colour scheme that is set"""
    out = []
    for name, spare in (('theme_selected_bg_color', (10 / 255, 36 / 255, 106 / 255)), ('theme_selected_fg_color', (1, 1, 1))):
        ok, c = w.get_style_context().lookup_color(name)
        out.append((c.red, c.green, c.blue) if ok else spare)
    return out


def focused(w):
    """Has the list the keyboard? GTK says no while a menu is open; in Windows the list keeps it, so the marked line stays navy."""
    return w.has_focus() or w.is_focus() and isinstance(Gtk.grab_get_current(), Gtk.MenuShell)


def fill(cr, x, y, w, h, c):
    cr.set_source_rgb(*c)
    cr.rectangle(x, y, w, h)
    cr.fill()


def edge(cr, x, y, w, h, light, dark):
    fill(cr, x, y, w, 1, light)
    fill(cr, x, y, 1, h, light)
    fill(cr, x, y + h - 1, w, 1, dark)
    fill(cr, x + w - 1, y, 1, h, dark)


def layout(w, text, width=None):
    """The text as Windows cuts it: whole letters, then three dots"""
    lo = w.create_pango_layout(text)
    lo.set_single_paragraph_mode(True)
    if width is not None and lo.get_pixel_size()[0] > width:
        a, b = 0, len(text)
        while a < b:                            # the longest beginning that fits together with the dots
            m = (a + b + 1) // 2
            lo.set_text(text[:m] + '...', -1)
            a, b = (m, b) if lo.get_pixel_size()[0] <= width else (a, m - 1)
        lo.set_text(text[:a] + '...', -1)
    return lo


def put(cr, lo, x, y, c):
    cr.set_source_rgb(*c)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lo)


def focus_line(cr, x, y, w, h, colour, between=None):
    """DrawFocusRect: every second point turned to the opposite colour"""
    x, y, w, h = int(x), int(y), int(w), int(h)
    pts = [(i, j) for j in (y, y + h - 1) for i in range(x, x + w)] + [(i, j) for i in (x, x + w - 1) for j in range(y + 1, y + h - 1)]
    for odd, c in ((0, tuple(1 - v for v in colour)), (1, between)):
        if c:
            cr.set_source_rgb(*c)
            for i, j in pts:
                if (i + j) % 2 == odd:
                    cr.rectangle(i, j, 1, 1)
            cr.fill()


def icon(cr, surf, x, y, over=None):
    if surf is None:
        return
    cr.set_source_surface(surf, x, y)
    cr.paint()
    if over:                                    # a selected icon is half in the colour of the selection
        cr.set_source_rgba(*over, .5)
        cr.mask_surface(surf, x, y)


def sort_arrow(cr, x, y, up):
    """the 8x7 triangle beside the title of the column that sorts (S shadow, H light), as in Explorer"""
    rows = ('...SH...', '..SSHH..', '..S..H..', '.SS..HH.', '.S....H.', 'SS....HH', 'HHHHHHHH')
    if not up:
        rows = ('SSSSSSSS',) + rows[-2::-1]
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c != '.':
                fill(cr, x + i, y + j, 1, 1, SHADOW if c == 'S' else WHITE)


def _heading(b, cr, col, tv, last, flat):
    w, h = b.get_allocated_width(), HEAD
    fill(cr, 0, 0, w, h + GAP, PAPER)
    fill(cr, 0, 0, w, h, FACE)
    title = col.get_title() or ''
    down = bool(b.get_state_flags() & Gtk.StateFlags.ACTIVE) and col.get_clickable()
    if flat:                                    # a list that does not sort (Registry Editor): two lines only, 16 px
        fill(cr, 0, h - 1, w, 1, WHITE)
        fill(cr, 0, h - 2, w, 1, SHADOW)
        if not last:
            fill(cr, w - 1, 0, 1, h - 1, SHADOW)
        if tv.get_column(0) is not col:
            fill(cr, 0, 0, 1, h - 1, WHITE)
    elif down:
        edge(cr, 0, 0, w, h, SHADOW, SHADOW)
    else:
        wide = w + 2 if last else w             # the rest of the heading has no right edge
        edge(cr, 0, 0, wide, h, WHITE, DARK)
        edge(cr, 1, 1, wide - 2, h - 2, FACE, SHADOW)
    if last or not title:
        return True
    d = 1 if down else 0
    arrow = col.get_sort_indicator() and w >= 34
    lo = layout(b, title, w - (28 if arrow else 12))
    tw = lo.get_pixel_size()[0]
    right = col.get_alignment() == 1.0
    x = w - 6 - tw - (16 if arrow else 0) if right else (w - tw - (20 if arrow else 0)) // 2 if col.get_alignment() == .5 else 7 if flat and tv.get_column(0) is not col else 6
    put(cr, lo, x + d, 2 + d, HEADING)
    if arrow:
        sort_arrow(cr, x + tw + 12 + d, 5 + d, col.get_sort_order() == Gtk.SortType.ASCENDING)
    return True


def hug(entry, x):
    """The field in which a name is changed: it covers the name only, and grows with it, as in Windows"""
    old = layout(entry, entry.get_text()).get_pixel_size()[0]          # the old name is below it and must not show

    def fit(*_):
        entry.set_size_request(max(old, layout(entry, entry.get_text()).get_pixel_size()[0]) + 18, -1)
    entry.set_width_chars(1)
    entry.set_margin_start(x)
    entry.set_halign(Gtk.Align.START)
    entry.connect('changed', fit)
    fit()
    return entry


class Cell(Gtk.CellRendererText):
    """One field of a list. `picture` is set for the first column (None = room for one, False = no room)"""
    __gtype_name__ = 'PanelessListCell'

    def __init__(self, first=False, right=False, centre=False):
        super().__init__()
        self.first, self.right, self.picture, self.last = first, right, None if first else False, False
        self.centre = centre                    # its column has the alignment .5
        self.state = None                       # a check box before the picture (16 px)
        self.set_fixed_size(-1, HEAD)

    def do_get_preferred_width(self, w):
        t = self.get_property('text') or ''
        n = layout(w, t).get_pixel_size()[0] + (18 + 4 + self.box() if self.first else 12)
        return n, n

    def do_get_preferred_height(self, w):
        return HEAD, HEAD

    def do_render(self, cr, w, bg, _area, flags):
        text = self.get_property('text') or ''
        sel = bool(flags & Gtk.CellRendererState.SELECTED)
        focus = focused(w)
        back, fore = colours(w)
        if not focus:
            back, fore = FACE, HEADING
        x, y, wd, h = bg.x, bg.y, bg.width, bg.height
        x0 = x + (18 + self.box() if self.first else 0)
        if self.first and self.state:
            icon(cr, self.state, x + 2, y)
        full = getattr(w, 'w2k_full', True)
        if sel and not full and not self.first:
            sel = False
        if sel:
            fill(cr, x0, y, wd - (x0 - x) if full else min(wd - (x0 - x), layout(w, text).get_pixel_size()[0] + 8), h, back)
        if self.first and self.picture:
            icon(cr, self.picture, x + 2 + self.box(), y, back if sel and focus else None)
        pad = 2 if self.first else 7 if getattr(w, 'w2k_flat', False) else 6
        lo = layout(w, text, wd - (x0 - x) - 2 * pad)
        tx = x + wd - 6 - lo.get_pixel_size()[0] if self.right else x + (wd - lo.get_pixel_size()[0]) // 2 if self.centre else x0 + pad
        put(cr, lo, tx, y + 2, fore if sel else BLACK)

    def do_start_editing(self, ev, w, path, bg, area, flags):
        e = Gtk.CellRendererText.do_start_editing(self, ev, w, path, bg, area, flags)
        return hug(e, 18 + self.box()) if self.first else e

    def box(self):
        return 16 if self.state else 0


def full_height(sw):
    """The scroll bar of a list begins beside its heading, not below it; a list moves by whole lines, as in Windows"""
    whole_rows(sw)

    def placed(_sw, a):
        bar, tv = sw.get_vscrollbar(), sw.get_child()
        if not (bar and bar.get_visible() and bar.get_child_visible() and isinstance(tv, Gtk.TreeView) and tv.get_headers_visible()):
            return
        r, top = bar.get_allocation(), tv.get_allocation().y
        if r.y > top:
            r.height += r.y - top
            r.y = top
            bar.size_allocate(r)
    sw.connect_after('size-allocate', placed)


def whole_rows(sw, row=HEAD):
    sw.get_style_context().add_class('w2k-white')
    _whole_rows(sw, row)


def _whole_rows(sw, row):
    """The first line is never cut off: the list stops at whole lines, and what is left over stays white below the last one"""
    adj, tv = sw.get_vadjustment(), sw.get_child()
    s = {'want': 0.0, 'busy': False}

    def moved(a):
        if s['busy'] or not tv.get_headers_visible():
            return
        v = a.get_value()
        s['want'] = v + s['want'] - s.get('at', 0)              # small steps of a touch pad add up
        s['at'] = min(round(s['want'] / row) * row, max(0, a.get_upper() - a.get_page_size()))
        if abs(s['want'] - s['at']) > row:
            s['want'] = s['at']
        if s['at'] != v:
            s['busy'] = True
            a.set_value(s['at'])
            s['busy'] = False
    adj.connect('value-changed', moved)

    def rest(_sw, a):
        head = HEAD + getattr(tv, 'w2k_gap', GAP) if tv.get_headers_visible() else 0
        bar = sw.get_hscrollbar()
        h = a.height - (bar.get_allocated_height() if bar and bar.get_visible() and bar.get_child_visible() else 0) - 4
        n = max(0, h - head) % row
        if tv.get_margin_bottom() != n:
            GLib.idle_add(lambda: (tv.set_margin_bottom(n), False)[1])
    sw.connect_after('size-allocate', rest)


def _overlay(tv, cr):
    """The dotted line around the line that has the keyboard: over all columns, so it is drawn at the end"""
    path = tv.get_cursor()[0]
    if path is None or not focused(tv) or getattr(tv, 'w2k_tree', False):
        return False
    win = tv.get_bin_window()
    if not Gtk.cairo_should_draw_window(cr, win):
        return False
    cols = [c for c in tv.get_columns() if c.get_visible() and c.get_title()]
    if not cols:
        return False
    a, b = tv.get_background_area(path, cols[0]), tv.get_background_area(path, cols[-1])
    sel = tv.get_selection().path_is_selected(path)
    cr.save()
    Gtk.cairo_transform_to_window(cr, tv, win)
    first = 18 if getattr(tv, 'w2k_icons', True) else 0
    wide = b.x + b.width - a.x - first
    if not getattr(tv, 'w2k_full', True):
        r = cols[0].get_cells()[0]
        cols[0].cell_set_cell_data(tv.get_model(), tv.get_model().get_iter(path), False, False)
        first += r.box()
        wide = min(a.width - first, layout(tv, r.get_property('text') or '').get_pixel_size()[0] + 8)
    focus_line(cr, a.x + first, a.y, wide, a.height, colours(tv)[0] if sel else PAPER)
    cr.restore()
    return False


def dress(tv, flat=False, gap=True, full=True):
    """full: the whole line is selected, else only the name (LVS_EX_FULLROWSELECT). Call after the columns are in place. The last column without a title is the empty rest."""
    tv.w2k_full = full
    tv.w2k_flat, tv.w2k_gap = flat, GAP if gap else 0       # a list with check boxes starts right below its headings
    rest = tv.get_columns()[-1]
    if not rest.get_title():
        rest.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        rest.set_fixed_width(1)
        rest.set_expand(True)
    tv.get_style_context().add_class('w2k-list')
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    tv.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    for c in tv.get_columns():
        b = c.get_button()
        b.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        if flat:
            b.get_style_context().add_class('w2k-flat')
        if not gap:
            b.get_style_context().add_class('w2k-nogap')
        b.connect('draw', _heading, c, tv, not c.get_title(), flat)
    tv.connect_after('draw', _overlay)
    for s in ('focus-in-event', 'focus-out-event'):
        tv.connect(s, lambda *_: tv.queue_draw())


# ---- trees -----------------------------------------------------------------------------------------------
class Branch(Gtk.CellRendererText):
    """A whole line of a tree: dotted lines, [+], picture and name. Rows are 16 px high, a level is 19 px wide."""
    __gtype_name__ = 'PanelessTreeCell'

    def __init__(self, root_lines):
        super().__init__()
        self.root_lines = root_lines            # TVS_LINESATROOT: the first level has a [+] too; the tree of a console has none
        self.picture = self.state = None        # state: a check box between [+] and picture (16 px)
        self.row = None                         # (path, iter) of the line that is being drawn
        self.set_fixed_size(-1, 16)

    def left(self, depth):
        return INDENT * (depth if self.root_lines else depth - 1)

    def do_get_preferred_width(self, w):
        n = layout(w, self.get_property('text') or '').get_pixel_size()[0]
        d = self.row[0].get_depth() if self.row else 1
        n += self.left(d) + 16 + 3 + 3 + (16 if self.state else 0)
        return n, n

    def do_get_preferred_height(self, w):
        return 16, 16

    def do_render(self, cr, w, bg, _area, flags):
        path, it = self.row
        m, x, y = w.get_model(), bg.x, bg.y
        depth, node, level = path.get_depth(), it, path.get_depth()
        cr.set_source_rgb(*SHADOW)
        while level >= (1 if self.root_lines else 2):
            cx = x + self.left(level) - INDENT + 8
            more = m.iter_next(node) is not None
            if node is it:
                for i in range(cx, x + self.left(level), 2):
                    cr.rectangle(i, y + 8, 1, 1)
                top = 0 if level > 1 or path.get_indices()[0] > 0 else 8
                for j in range(top, 16 if more else 9, 2):
                    cr.rectangle(cx, y + j, 1, 1)
            elif more:
                for j in range(0, 16, 2):
                    cr.rectangle(cx, y + j, 1, 1)
            node, level = m.iter_parent(node), level - 1
            if node is None:
                break
        cr.fill()
        ix = x + self.left(depth)
        if m.iter_has_child(it) and (self.root_lines or depth > 1):
            bx, by = ix - INDENT + 4, y + 4
            fill(cr, bx, by, 9, 9, SHADOW)
            fill(cr, bx + 1, by + 1, 7, 7, PAPER)
            fill(cr, bx + 2, by + 4, 5, 1, BLACK)
            if not w.row_expanded(path):
                fill(cr, bx + 4, by + 2, 1, 5, BLACK)
        sel = w.get_selection().path_is_selected(path)
        if self.state:
            icon(cr, self.state, ix, y)
            ix += 16
        icon(cr, self.picture, ix, y)
        lo = layout(w, self.get_property('text') or '')
        tw = lo.get_pixel_size()[0]
        lx = ix + 19
        focus, fore = focused(w), BLACK
        if sel:
            back, white = colours(w)
            fill(cr, lx, y, tw + 4, 16, back if focus else FACE)
            fore = white if focus else HEADING
            if focus:
                focus_line(cr, lx, y, tw + 4, 16, back, BLACK)
        put(cr, lo, lx + 2, y + 1, fore)

    def do_start_editing(self, ev, w, path, bg, area, flags):
        e = Gtk.CellRendererText.do_start_editing(self, ev, w, path, bg, area, flags)
        return hug(e, self.left(Gtk.TreePath(path).get_depth()) + 17 + (16 if self.state else 0))


def tree(tv, icon_column=0, text_column=1, root_lines=True, opened=None, state=None):
    """Gives a tree its one column. opened(row): the picture of a selected line, or None. state(row): its check box (the caller
    answers clicks on it, see box_at). Returns the renderer (for renaming)."""
    tv.w2k_tree = True
    tv.set_headers_visible(False)
    tv.set_show_expanders(False)                # ours are drawn with the line and answer the click below
    tv.set_enable_tree_lines(False)
    tv.set_level_indentation(0)
    cell = Branch(root_lines)
    col = Gtk.TreeViewColumn('', cell, text=text_column)
    tv.append_column(col)
    tv.get_style_context().add_class('w2k-tree')
    tv.get_style_context().add_class('w2k-list')
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    tv.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

    def data(_c, r, m, it, _d):
        r.row = (m.get_path(it), it)
        r.picture = m[it][icon_column]
        r.state = state(m[it]) if state else None
        if opened and tv.get_selection().iter_is_selected(it):
            r.picture = opened(m[it]) or r.picture
        r.set_property('text', m[it][text_column] or '')
    col.set_cell_data_func(cell, data, None)

    def click(_w, ev):
        """[+] and [-]; a click left of the name does not select"""
        if ev.button != 1 or ev.window != tv.get_bin_window():
            return False
        hit = tv.get_path_at_pos(int(ev.x), int(ev.y))
        if hit is None:
            return False
        path = hit[0]
        ix = tv.get_background_area(path, col).x + cell.left(path.get_depth())
        if ev.type == Gdk.EventType.BUTTON_PRESS and ix - INDENT <= ev.x < ix and tv.get_model().iter_has_child(tv.get_model().get_iter(path)) \
                and (root_lines or path.get_depth() > 1):
            tv.collapse_row(path) if tv.row_expanded(path) else tv.expand_row(path, False)
            return True
        name = ix + 19 + (16 if state else 0) + layout(tv, tv.get_model()[path][text_column] or '').get_pixel_size()[0] + 5
        if ev.x < ix or ev.x > name:
            tv.grab_focus()
            return True
        if ev.type == Gdk.EventType._2BUTTON_PRESS and tv.get_model().iter_has_child(tv.get_model().get_iter(path)):
            tv.collapse_row(path) if tv.row_expanded(path) else tv.expand_row(path, False)
        return False
    tv.connect('button-press-event', click)
    for s in ('focus-in-event', 'focus-out-event'):
        tv.connect(s, lambda *_: tv.queue_draw())
    return cell


def box_at(tv, ev, cell=None):
    """the path of the line whose check box was hit; cell: the renderer of a tree, None for a list"""
    hit = tv.get_path_at_pos(int(ev.x), int(ev.y)) if ev.window == tv.get_bin_window() else None
    if hit is None:
        return None
    x = tv.get_background_area(hit[0], tv.get_column(0)).x + (cell.left(hit[0].get_depth()) if cell else 2)
    return hit[0] if x <= ev.x < x + 16 else None
