"""Shared Windows 2000 look-and-feel widgets for the MENT2K admin tools (GTK3).

The MENT2K GTK theme supplies the classic bevels and colours; this module adds the pieces
GTK has no direct equivalent for: rebar grippers, sunken status-bar panes, property sheets
with OK/Cancel/Apply, Win2K message boxes, 75x23 push buttons and a background-task helper.
"""
import os
import socket
import threading

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk, Gdk, Pango  # noqa: E402

import ment2k_region as region  # noqa: E402
import w2kicons  # noqa: E402

CSS = b"""
.w2k-rebar { border: 1px solid #808080; box-shadow: inset 1px 1px #ffffff, 0 1px #ffffff, 1px 0 #ffffff, 1px 1px #ffffff;
             margin: 0 1px 3px 0; padding: 1px 0 0 1px; }
.w2k-rebar menubar { background: transparent; border: none; box-shadow: none; padding: 0; }
.w2k-rebar menubar > menuitem { padding: 3px 8px; }
.w2k-rebar toolbar { background: transparent; border: none; box-shadow: none; padding: 0 2px; }
.w2k-rebar toolbar button { min-width: 21px; min-height: 20px; padding: 0; margin: 0; }
.w2k-rebar toolbar separator { margin: 2px 3px 2px 3px; }
.w2k-rebar image, .w2k-rebar image:disabled { -gtk-icon-shadow: none; -gtk-icon-effect: none; }
.w2k-console-body { padding: 0; }
.w2k-console-body > separator { background-image: none; min-width: 3px; }
.w2k-console-body.w2k-split4 > separator { min-width: 4px; }
.w2k-console-body treeview header button label { margin: -1px 0 -1px 0; }
.w2k-console-body treeview header button image { color: #808080; }
.w2k-statusbar { padding: 2px 0 0 0; }
.w2k-statusbar frame { margin-right: 2px; padding: 0; }
.w2k-statusbar frame#w2k-grip { margin-right: 0; }
.w2k-statusbar frame > border { border: 1px solid; border-color: #808080 #ffffff #ffffff #808080; border-image: none; box-shadow: none; }
.w2k-statusbar frame label { margin: 0; padding: 1px 0 2px 1px; }
.w2k-white { background-color: @theme_base_color; }
.w2k-white > junction { background-color: @theme_bg_color; }
.w2k-msgtext { padding: 0; }
.w2k-readonly-box { background-color: #d4d0c8; }
.w2k-header { font-weight: bold; }
.w2k-tab-tree > header.top > tabs > tab, .w2k-tab-tree > header.top > tabs > tab:checked { min-width: 0; padding-left: 2px; padding-right: 2px; }
.w2k-tab-tree > header.top > tabs > tab:checked { padding-top: 0; padding-bottom: 4px; }
.w2k-tab-tree > stack:not(:only-child) { border-image: none; border-style: solid; border-width: 1px 0 0 0; border-color: #ffffff; padding: 3px 0 0 0; box-shadow: none; }
.w2k-sheet notebook > stack, .w2k-sheet notebook > stack:not(:only-child) { border: none; border-image: none; padding: 0;
             box-shadow: inset -2px -2px #808080, inset 1px 1px #ffffff, inset -1px -1px #404040; }          /* the picture of the theme is not drawn at a few sizes, 392 px among them */
.w2k-sheet, .w2k-sheet * { font-family: "MENT2K MS Shell Dlg", Tahoma; font-size: 8pt; }
.w2k-sheet button { padding: 0 2px 2px 2px; }
.w2k-sheet entry.w2k-tall { padding-left: 1px; }
.w2k-sheet combobox entry.combo + button.combo { padding: 2px 2px 2px 0; }
.w2k-sheet entry.w2k-static { border: 1px solid; border-color: #808080 #ffffff #ffffff #808080; border-image: none; box-shadow: none; min-height: 13px; padding: 0 0 5px 0; margin: 0; background-color: @theme_bg_color; }
.w2k-sheet entry.w2k-tall { padding-bottom: 3px; }          /* the text of a tall edit field stays at its top */
treeview.w2k-tree:selected, treeview.w2k-tree:selected:focus, treeview.w2k-tree:selected:backdrop, treeview.w2k-tree.view:selected, treeview.w2k-tree.view:selected:backdrop { background-color: #ffffff; color: #000000; }
treeview { -GtkTreeView-tree-line-pattern: "\\001\\001"; -GtkTreeView-tree-line-width: 1; }
.w2k-value-box { border: 1px solid; border-color: #808080 #ffffff #ffffff #808080; padding: 1px 3px; }
"""

_css_done = False


def init_css():
    global _css_done
    if _css_done:
        return
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    s = Gtk.Settings.get_default()
    s.set_property('gtk-enable-animations', False)              # a list jumps by whole lines (w2klist.whole_rows), it does not glide
    s.set_property('gtk-alternative-sort-arrows', True)         # a list sorted from A to Z has its arrow pointing up
    # the tools are meant to look like Win2K even when launched outside the MENT2K session
    if os.environ.get('MENT2K_ADMIN_FORCE_THEME'):
        s.set_property('gtk-theme-name', 'MENT2K')
        s.set_property('gtk-icon-theme-name', 'Win2K')
        s.set_property('gtk-font-name', 'Tahoma 8')
    _css_done = True


def computer_name():
    """Win2K shows the NetBIOS computer name: upper case, at most 15 characters."""
    try:
        with open('/etc/hostname') as f:
            n = f.read().strip()
    except OSError:
        n = ''
    n = n or socket.gethostname()
    return n.split('.')[0].upper()


def bg(func, done, *args):
    """Run func(*args) in a thread, then done(result) in the GTK main loop."""
    def run():
        try:
            res = func(*args)
        except Exception as e:  # pass errors to the UI as the result
            res = e
        GLib.idle_add(lambda: (done(res), False)[1])
    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t


class Gripper(Gtk.DrawingArea):
    """Rebar band gripper: one raised vertical bar (3 px), as in Win2K IE/MMC rebars."""

    def __init__(self):
        super().__init__()
        self.set_size_request(7, 21)
        self.connect('draw', self._draw)

    def _draw(self, w, cr):
        h = w.get_allocated_height()
        h = min(h, 22)
        cr.set_line_width(1)
        cr.set_source_rgb(1, 1, 1)
        cr.move_to(2.5, 2)
        cr.line_to(2.5, h - 2)
        cr.move_to(2, 2.5)
        cr.line_to(4, 2.5)
        cr.stroke()
        cr.set_source_rgb(0.5, 0.5, 0.5)
        cr.move_to(4.5, 2)
        cr.line_to(4.5, h - 2)
        cr.move_to(2, h - 2.5)
        cr.line_to(5, h - 2.5)
        cr.stroke()
        return False


class BandSep(Gtk.DrawingArea):
    """Etched vertical line between rebar bands."""

    def __init__(self):
        super().__init__()
        self.set_size_request(3, 22)
        self.connect('draw', self._draw)

    def _draw(self, w, cr):
        h = w.get_allocated_height()
        cr.set_line_width(1)
        cr.set_source_rgb(0.5, 0.5, 0.5)
        cr.move_to(1.5, 0)
        cr.line_to(1.5, h)
        cr.stroke()
        cr.set_source_rgb(1, 1, 1)
        cr.move_to(2.5, 0)
        cr.line_to(2.5, h)
        cr.stroke()
        return False


w2klist_FACE = (212 / 255, 208 / 255, 200 / 255)


class StatusBar(Gtk.Box):
    """Win2K status bar: a row of sunken panes, the first one expands."""

    def __init__(self, widths=(0, 120, 120), grip=False):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.get_style_context().add_class('w2k-statusbar')
        self.labels = []
        for i, w in enumerate(widths):
            fr = Gtk.Frame()
            fr.set_shadow_type(Gtk.ShadowType.IN)
            lab = Gtk.Label(xalign=0)
            lab.set_ellipsize(Pango.EllipsizeMode.END)
            lab.set_single_line_mode(True)
            fr.add(lab)
            if w:
                fr.set_size_request(w, -1)
            fr.connect_after('draw', self._corners)
            self.pack_start(fr, i == 0, True, 0)
            self.labels.append(lab)
        if grip:
            fr.set_name('w2k-grip')
            self.connect_after('draw', self._grip)

    @staticmethod
    def _corners(fr, cr):
        """The light edge of a pane goes all the way into its corners"""
        w, h = fr.get_allocated_width() - (0 if fr.get_name() == 'w2k-grip' else 2), fr.get_allocated_height()
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(w - 1, 0, 1, 1)
        cr.rectangle(0, h - 1, 1, 1)
        cr.fill()
        return False

    def _grip(self, w, cr):
        """The size grip in the corner (SBARS_SIZEGRIP)"""
        x1, y1 = w.get_allocated_width() - 1, w.get_allocated_height() - 1
        cr.set_source_rgb(*w2klist_FACE)
        cr.rectangle(x1 - 13, y1 - 11, 14, 12)
        cr.fill()
        for k in range(12):
            for i in range(k + 1):
                if i % 4 < 3:
                    cr.set_source_rgb(*((1, 1, 1) if i % 4 == 0 else (.5, .5, .5)))
                    cr.rectangle(x1 - 1 - k + i, y1 - 12 + k, 1, 1)
                    cr.fill()
        return False

    def set(self, i, text):
        self.labels[i].set_text(text or '')


def tree_text_highlight(tv, col, text_renderer):
    """Win2K tree views highlight only the item's label, not the whole row."""
    tv.get_style_context().add_class('w2k-tree')

    def func(c, cell, model, it, data):
        sel = tv.get_selection().iter_is_selected(it)
        text = model[it][1] or ''
        if not sel:
            cell.set_property('text', text)
            return
        # paint only behind the label (Pango background), as the Win2K TreeView does
        focused = tv.has_focus()
        cell.set_property('markup', '<span background="%s" foreground="%s"> %s </span>' % (
            '#000080' if focused else '#d4d0c8', '#ffffff' if focused else '#000000',
            GLib.markup_escape_text(text)))
    col.set_cell_data_func(text_renderer, func)
    tv.connect('focus-in-event', lambda *_: tv.queue_draw())
    tv.connect('focus-out-event', lambda *_: tv.queue_draw())


def _rgba(s):
    c = Gdk.RGBA()
    c.parse(s)
    return c


_NAVY, _WHITE, _BLACK, _FACE = _rgba('#000080'), _rgba('#ffffff'), _rgba('#000000'), _rgba('#d4d0c8')


def surface_attr(col, renderer, idx):
    """Bind a cairo-surface model column (stored as a Python object) to a pixbuf renderer."""
    def func(c, cell, model, it, data):
        cell.set_property('surface', model[it][idx])
    col.set_cell_data_func(renderer, func)


class Combo(Gtk.ComboBoxText):
    """Win2K drop-down list (CBS_DROPDOWNLIST): white field + arrow button."""

    def __init__(self):
        Gtk.ComboBoxText.__init__(self, has_entry=True)
        e = self.get_child()
        e.set_editable(False)
        e.set_can_focus(False)
        e.connect('button-press-event', lambda *_: (self.popup(), True)[1])

    def get_active_text(self):
        return self.get_child().get_text()


def combo():
    return Combo()


def button(label, cb=None, width=75):
    b = Gtk.Button.new_with_mnemonic(label)
    b.set_size_request(width, 24)                # draws 23 rows, like Win2K's
    if cb:
        b.connect('clicked', lambda *_: cb())
    return b


def label(text, xalign=0.0, wrap=False, selectable=False):
    lab = Gtk.Label(label=text, xalign=xalign)
    lab.set_line_wrap(wrap)
    if wrap:
        lab.set_max_width_chars(60)
    lab.set_selectable(selectable)
    return lab


def ro_entry(text, width=-1):
    """Read-only, grey edit box (a disabled Win2K edit control showing a value)."""
    e = Gtk.Entry()
    e.set_text(text or '')
    e.set_editable(False)
    e.set_can_focus(True)
    e.get_style_context().add_class('w2k-readonly-box')
    if width > 0:
        e.set_size_request(width, -1)
    return e


def groupbox(title, child, border=8):
    fr = Gtk.Frame(label=title)
    fr.set_shadow_type(Gtk.ShadowType.ETCHED_IN)
    child.set_margin_start(border)
    child.set_margin_end(border)
    child.set_margin_top(4)
    child.set_margin_bottom(border)
    fr.add(child)
    return fr


def hsep():
    s = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
    s.set_margin_top(6)
    s.set_margin_bottom(6)
    return s


def white_scroller(child, w=-1, h=-1):
    sw = Gtk.ScrolledWindow()
    sw.set_shadow_type(Gtk.ShadowType.IN)
    sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    sw.add(child)
    if w > 0 or h > 0:
        sw.set_size_request(w, h)
    return sw


def msgbox(parent, text, title='', kind='info', buttons=('OK',), default=0):
    """Win2K MessageBox. Returns the index of the pressed button (-1 if closed)."""
    from ment2k_words import plain
    text = plain(text)
    d = Gtk.Dialog(title=title or '', transient_for=parent, modal=True)
    d.set_resizable(False)
    d.set_skip_taskbar_hint(True)
    box = d.get_content_area()
    box.set_spacing(0)
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    row.set_margin_start(12)
    row.set_margin_end(14)
    row.set_margin_top(12)
    row.set_margin_bottom(14)
    icon = {'info': 'ev-info', 'warning': 'ev-warning', 'error': 'ev-error',
            'question': 'ev-warning'}.get(kind)
    if icon:
        img = w2kicons.image(icon, 32)
        img.set_valign(Gtk.Align.START)
        row.pack_start(img, False, False, 0)
    lab = Gtk.Label(label=text, xalign=0)
    lab.set_line_wrap(True)
    lab.set_max_width_chars(70)
    lab.set_valign(Gtk.Align.CENTER)
    row.pack_start(lab, True, True, 0)
    box.pack_start(row, True, True, 0)
    bb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    bb.set_halign(Gtk.Align.CENTER)
    bb.set_margin_bottom(10)
    res = [-1]
    for i, t in enumerate(buttons):
        b = button({'Yes': '_Yes', 'No': '_No', 'Retry': '_Retry'}.get(t, t))

        def clicked(_b, i=i):
            res[0] = i
            d.response(Gtk.ResponseType.OK)
        b.connect('clicked', clicked)
        bb.pack_start(b, False, False, 0)
        if i == default:
            b.set_can_default(True)
            d.set_default(b)
            GLib.idle_add(b.grab_focus)
    box.pack_start(bb, False, False, 0)
    d.get_action_area().hide()
    d.get_action_area().set_no_show_all(True)      # show_all() would bring its empty margins back
    d.show_all()
    d.run()
    d.destroy()
    return res[0]


def enter_is_ok(win):
    """Enter presses OK from a check box or a field too, as in every dialog of Windows (GTK would tick the box)"""
    f = win.get_focus()
    if isinstance(f, Gtk.ToggleButton):
        return f.get_ancestor(Gtk.ComboBox) is None         # the arrow of a list opens it
    return f is None or isinstance(f, (Gtk.Entry, Gtk.Notebook))


class PropertySheet(Gtk.Dialog):
    """Win2K property sheet: tabs, then OK / Cancel / Apply aligned right."""

    def __init__(self, parent, title, width=403, height=-1, apply_button=True,
                 buttons=None):
        super().__init__(title=title, transient_for=parent, modal=False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(False)
        self.get_style_context().add_class('w2k-sheet')
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.set_default_size(width, height)
        area = self.get_content_area()
        area.set_spacing(0)
        area.set_border_width(0)
        self.set_border_width(0)
        self.nb = Gtk.Notebook()
        self.nb.set_margin_start(6)
        self.nb.set_margin_end(6)
        self.nb.set_margin_top(7)
        area.pack_start(self.nb, True, True, 0)
        bb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        bb.set_halign(Gtk.Align.END)
        bb.set_margin_top(6)
        bb.set_margin_bottom(6)
        bb.set_margin_end(6)
        self.on_apply = None
        if buttons is None:
            self.ok = button('OK', self._ok)
            self.cancel = button('Cancel', self.destroy)
            bb.pack_start(self.ok, False, False, 0)
            self.ok.set_can_default(True)
            self.connect('map', lambda *_: self.ok.grab_default())
            bb.pack_start(self.cancel, False, False, 0)
            if apply_button:
                self.apply = button('_Apply', self._apply)
                self.apply.set_sensitive(False)
                bb.pack_start(self.apply, False, False, 0)
            else:
                self.apply = None
        else:
            for t, cb in buttons:
                bb.pack_start(button(t, cb), False, False, 0)
        area.pack_start(bb, False, False, 0)
        self.get_action_area().set_no_show_all(True)       # show_all() brought it back: 13 empty rows below the buttons
        self.get_action_area().hide()
        self.connect('key-press-event', self._key)
        self.connect('map', lambda *_: GLib.idle_add(self._first_control))

    def _first_control(self):
        """A sheet opens with the focus on the first control of its page, not on the tab"""
        page = self.nb.get_nth_page(self.nb.get_current_page())
        if page is not None and self.get_mapped():
            old = self.get_focus()
            if (old is None or not old.is_ancestor(page)) and page.child_focus(Gtk.DirectionType.TAB_FORWARD):
                w = self.get_focus()
                if not (isinstance(w, Gtk.Entry) and w.get_has_frame() or isinstance(w, Gtk.TreeView) or w is not None and w.get_ancestor(Gtk.ComboBox)):
                    self.set_focus(old)
                    if isinstance(w, Gtk.Label):
                        w.select_region(0, 0)
                elif isinstance(w, Gtk.Entry):
                    w.select_region(0, -1)
        return False

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and (enter_is_ok(self) or isinstance(self.get_focus(), Gtk.TreeView)) and getattr(self, 'ok', None):
            self._ok()
            return True
        return False

    def changed(self, *_):
        if self.apply:
            self.apply.set_sensitive(True)

    def _apply(self):
        ok = True
        if self.on_apply:
            ok = self.on_apply() is not False
        if ok and self.apply:
            self.apply.set_sensitive(False)
        return ok

    def _ok(self):
        if self.apply is None or not self.apply.get_sensitive() or self._apply():
            self.destroy()

    def page(self, title, border=10):
        border += 6 if border else 0            # a page laid out like the original's template has its own margins
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_margin_start(border)
        box.set_margin_end(border)
        box.set_margin_top(border)
        box.set_margin_bottom(border)
        self.nb.append_page(box, Gtk.Label.new_with_mnemonic(title))
        return box


def header_row(icon, size, text):
    """Icon + big name at the top of a property page (General tabs)."""
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    if isinstance(icon, Gtk.Widget):
        row.pack_start(icon, False, False, 0)
    else:
        row.pack_start(w2kicons.image(icon, size), False, False, 0)
    lab = Gtk.Label(label=text, xalign=0)
    lab.set_ellipsize(Pango.EllipsizeMode.END)
    row.pack_start(lab, True, True, 0)
    return row


def grid_rows(rows, col0=110, spacing=6):
    """Label: value rows in a Gtk.Grid. rows = [(label, widget-or-text)]."""
    g = Gtk.Grid()
    g.set_row_spacing(spacing)
    g.set_column_spacing(8)
    for i, (k, v) in enumerate(rows):
        lk = Gtk.Label.new_with_mnemonic(k)
        lk.set_xalign(0)
        lk.set_valign(Gtk.Align.START)
        lk.set_size_request(col0, -1)
        g.attach(lk, 0, i, 1, 1)
        if not isinstance(v, Gtk.Widget):
            v = Gtk.Label(label=str(v), xalign=0)
            v.set_selectable(True)
            v.set_line_wrap(True)
            v.set_max_width_chars(42)
        v.set_hexpand(True)
        g.attach(v, 1, i, 1, 1)
    return g


def fmt_size(n):
    """Win2K style capacity: 476.94 GB / 980 MB / 512 KB."""
    if n is None:
        return ''
    n = float(n)
    for unit, div in (('GB', 1 << 30), ('MB', 1 << 20), ('KB', 1 << 10)):
        if n >= div:
            v = n / div
            if unit == 'KB':
                return '%d KB' % round(v)
            return '%.2f %s' % (v, unit) if v < 1000 or unit == 'GB' else '%d %s' % (v, unit)
    return '%d bytes' % n


def fmt_int(n):
    return region.number(int(n))


def win_date(t):
    """The short date of Regional Options, M/d/yyyy in the United States."""
    return region.short_date(t)


def win_time(t):
    return region.clock(t)
