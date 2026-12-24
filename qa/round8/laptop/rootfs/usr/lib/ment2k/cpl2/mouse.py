"""Mouse Properties: the apps/ sheet (cpl.MouseProperties) on main.cpl's original pages and artwork:
the Win2K mouse picture (left/right-handed variants) and the jack-in-the-box test area (AVI_100,
32 frames 48x64: first double-click opens the box and holds, second closes it)."""
import ctypes

import cairo
from cplbase import (Gtk, GLib, Gdk, cpl, paint, surface, logical_size, pick_tab, edge, icon, list_view,
                     sunken, spawn)
import w2kdlg
from w2kdlg import DlgPage, add_page, fit_sheet


class MousePicture(Gtk.DrawingArea):
    def __init__(self, sheet):
        super().__init__()
        self.sheet = sheet
        w, h = logical_size('mouse-right')
        self.set_size_request(w, h)
        self.connect('draw', self.draw)

    def draw(self, w, cr):
        name = 'mouse-right' if self.sheet.rh.get_active() else 'mouse-left'
        mw, mh = logical_size(name)
        paint(cr, name, (w.get_allocated_width() - mw) // 2, (w.get_allocated_height() - mh) // 2)
        return True


class JackInTheBox(Gtk.DrawingArea):
    FW, FH, N = 48, 64, 32

    def __init__(self):
        super().__init__()
        self.frame, self.target, self.timer = 0, 0, None
        self.set_size_request(self.FW + 8, self.FH + 8)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)

    def draw(self, w, cr):
        s = surface('jack-strip')
        x = (w.get_allocated_width() - self.FW) // 2
        y = (w.get_allocated_height() - self.FH) // 2
        if s is not None:
            cr.rectangle(x, y, self.FW, self.FH); cr.clip()
            cr.set_source_surface(s, x - self.frame * self.FW, y); cr.paint()
            cr.reset_clip()
        edge(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height())
        return True

    def press(self, w, ev):
        if ev.type == Gdk.EventType._2BUTTON_PRESS and self.timer is None:
            if self.frame == 0:
                self.target = 15                          # open: frames 0..15, hold
            else:
                self.target = self.N - 1                  # close: 16..31, then back to 0
            self.timer = GLib.timeout_add(1000 // 15, self.step)
        return True

    def step(self):
        if self.frame < self.target:
            self.frame += 1
            self.queue_draw()
            return True
        if self.target == self.N - 1:
            self.frame = 0
            self.queue_draw()
        self.timer = None
        return False


class Slider:
    """A template trackbar standing in for the apps/ sheet's scale: get_value() is the setting it
    was given until the thumb moves, then value(position)."""

    def __init__(self, bar, steps, position, value, current, changed, ticks=1):
        self.bar, self.value, self.current = bar, value, current
        bar.set_range(0, steps)
        bar.tick_freq = ticks
        bar.set_increments(1, max(1, steps // 5))
        bar.set_value(position(current))
        self.connect('value-changed', self.moved)
        self.connect('value-changed', changed)

    def moved(self, *_):
        self.current = self.value(self.bar.get_value())

    def get_value(self):
        return self.current

    def connect(self, sig, cb):
        return self.bar.connect(sig, cb)


def take(w):
    """An apps/ widget out of its old page, for a template position."""
    if w.get_parent() is not None:
        w.get_parent().remove(w)
    return w


def radio(c, w):
    """Keep the apps/ radio button (its state and handlers), with the template's text."""
    w.set_label(w2kdlg.mnemonic(c.text.strip()))
    return take(w)


def picture(name):
    return lambda c: icon(name, 32)


def clear_pages(sheet):
    while sheet.notebook.get_n_pages():
        sheet.notebook.remove_page(-1)


def hardware_page(sheet, devices, kind, icon_name, maker):
    """devmgr.dll's Hardware page (Mouse, Keyboard)."""
    def devlist(c):
        tv, st = list_view([('Name', 252), ('Type', 84)], icon_col=True)
        for d in devices:
            st.append([icon_name, d, kind, None])
        sheet.dev_view = tv
        return sunken(tv)
    p = add_page(sheet, DlgPage('devmgr', '1410', custom={1412: devlist}))
    p.w[1411].set_mnemonic_widget(sheet.dev_view)
    for cid, t in ((1415, maker), (1416, 'Not available'), (1417, 'Unknown'), (1414, 'This device is working properly.')):
        p.text(cid, p.ctrl[cid].text + ' ' + t)
    p.click(1418, lambda: spawn(['ment2k-help', '--index', icon_name.split('-')[1]]))
    p.click(1419, lambda: spawn(['ment2k-cpl', 'devmgr']))
    sheet.dev_view.get_selection().select_path(Gtk.TreePath.new_first())
    return p


# cursor themes on the image -> Win2K's scheme names ('' = not offered: duplicates and X11's own sets)
SCHEMES = {'Chicago95_Standard_Cursors': '(None)', 'DMZ-Black': 'Windows Black', 'DMZ-White': '3D-White',
           'default': '', 'Adwaita': '', 'handhelds': '', 'redglass': '', 'whiteglass': ''}


class CursorPreview(Gtk.DrawingArea):
    """The Pointers page's picture of the selected pointer: its hot spot at a fixed point."""

    def __init__(self):
        super().__init__()
        self.cursor = None
        self.connect('draw', self.draw)

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        edge(cr, 0, 0, W, H, 'thin')
        paint_cursor(cr, self.cursor, 34, 33)
        return True


def paint_cursor(cr, cursor, x, y):
    """Paint a Gdk.Cursor with its hot spot at x, y (device-resolution picture at 2x)."""
    try:
        surf, xh, yh = cursor.get_surface()
    except (AttributeError, TypeError):
        return
    if surf is not None:
        cr.set_source_surface(surf, x - xh, y - yh)
        cr.paint()


class _XcursorImage(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint32) for n in ('version', 'size', 'width', 'height', 'xhot', 'yhot', 'delay')] + \
               [('pixels', ctypes.POINTER(ctypes.c_uint32))]


class _XcursorImages(ctypes.Structure):
    _fields_ = [('nimage', ctypes.c_int), ('images', ctypes.POINTER(ctypes.POINTER(_XcursorImage))), ('name', ctypes.c_char_p)]


class ThemeCursor:
    """A pointer of a scheme that is not (yet) the one in use; Gdk only knows the current one. Same get_surface()."""

    def __init__(self, theme, name, size, scale):
        self.surface = None
        try:
            lib = ctypes.CDLL('libXcursor.so.1')
            lib.XcursorLibraryLoadImages.restype = ctypes.POINTER(_XcursorImages)
            lib.XcursorLibraryLoadImages.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
            lib.XcursorImagesDestroy.argtypes = [ctypes.POINTER(_XcursorImages)]
            load = lambda n: lib.XcursorLibraryLoadImages(n.encode(), theme.encode(), size)
            got = load(name) or load('left_ptr')             # not in this scheme: programs then keep the arrow
        except (OSError, AttributeError):
            return
        if not got:
            return
        i = got.contents.images[0].contents
        buf = bytearray(ctypes.string_at(i.pixels, i.width * i.height * 4))
        surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, i.width, i.height)
        surf.set_device_scale(scale, scale)
        self.surface = (surf, i.xhot / scale, i.yhot / scale)
        lib.XcursorImagesDestroy(got)

    def get_surface(self):
        return self.surface or (None, 0, 0)


class CursorCell(Gtk.CellRenderer):
    """The picture part of the owner-drawn pointer list: hot spot 28 px from the right, 11 px down."""
    __gtype_name__ = 'Ment2kCursorCell'
    cursor = None

    def do_get_preferred_width(self, w):
        return 48, 48

    def do_get_preferred_height(self, w):
        return 34, 34

    def do_render(self, cr, widget, bg, cell, flags):
        paint_cursor(cr, self.cursor, bg.x + bg.width - 28, bg.y + 11)


CURSORS = {'Normal Select': 'left_ptr', 'Help Select': 'question_arrow', 'Working In Background': 'left_ptr_watch',
           'Busy': 'watch', 'Precision Select': 'crosshair', 'Text Select': 'xterm', 'Handwriting': 'pencil',
           'Unavailable': 'circle', 'Vertical Resize': 'sb_v_double_arrow', 'Horizontal Resize': 'sb_h_double_arrow',
           'Diagonal Resize 1': 'bottom_right_corner', 'Diagonal Resize 2': 'bottom_left_corner', 'Move': 'fleur',
           'Alternate Select': 'center_ptr'}


class MouseProperties2(cpl.MouseProperties):
    """The apps/ sheet's settings code on main.cpl's own pages."""
    btn = None

    def __init__(self, tab=None):
        super().__init__()
        old_pages = [self.notebook.get_nth_page(i) for i in range(self.notebook.get_n_pages())]
        accel, dct = self.speed.get_value(), self.dcs.get_value()
        scheme = self.scheme.get_active_id()
        themes = [(r[1], SCHEMES.get(r[1], r[1])) for r in self.scheme.get_model()
                  if SCHEMES.get(r[1], r[1]) or r[1] == scheme]
        clear_pages(self)

        p = self.btn = add_page(self, DlgPage('main', '100', custom={
            101: lambda c: radio(c, self.rh), 100: lambda c: radio(c, self.lh), 103: lambda c: MousePicture(self),
            113: lambda c: radio(c, self.sc1), 112: lambda c: radio(c, self.dc1),
            111: picture('ment2k-mouse-click'), 106: lambda c: JackInTheBox()}))
        p.move_ctrl(111, w=32, h=32)
        self.rh.connect('toggled', lambda *_: self.btn.w[103].queue_draw())
        self.dcs = Slider(p.w[105], 14, lambda v: (v - 200) / 50, lambda n: 200 + 50 * n, dct, self.changed, ticks=14)
        self.update_buttons()

        self.preview = CursorPreview()
        p = self.ptr = add_page(self, DlgPage('main', '101', custom={
            101: lambda c: self.pointer_list(old_pages[1]), 110: lambda c: self.preview}))
        self.scheme = p.combo(113, themes, scheme)
        self.scheme.connect('changed', self.changed)
        self.scheme.connect('changed', self.show_scheme)
        p.sensitive(114, False)                          # the cursor themes have their shadow drawn in

        p = self.mot = add_page(self, DlgPage('main', '103', custom={
            i: (lambda c, r=r: radio(c, r)) for i, (r, _) in zip((112, 113, 114, 115), self.acc)}))
        for cid, name in ((106, 'speed'), (111, 'speed'), (110, 'snap')):
            p.w[cid].set_from_icon_name('ment2k-mouse-' + name, Gtk.IconSize.DND)
            p.w[cid].set_pixel_size(32)
            p.move_ctrl(cid, w=32, h=32)
        p.sensitive(109, False)
        self.speed = Slider(p.w[101], 10, lambda v: v, lambda n: max(0.1, float(n)), accel, self.changed)

        hardware_page(self, self.devs or ['PS/2 Compatible Mouse'], 'Mice and other pointing devices', 'input-mouse',
                      '(Standard mouse types)')
        fit_sheet(self)
        self.apply.set_sensitive(False)
        self.show_all()
        pick_tab(self, tab)

    def pointer_list(self, page):
        """The apps/ list of pointers as the owner-drawn list box: 34 px rows, picture at the right."""
        tv = next(c for sw in page.get_children() if isinstance(sw, Gtk.ScrolledWindow)
                  for c in [sw.get_child()] if isinstance(c, Gtk.TreeView))
        names = [r[0] for r in tv.get_model()]
        size = Gtk.Settings.get_default().props.gtk_cursor_theme_size or 32      # in device pixels
        cursors = []

        def load(theme):
            cursors[:] = [ThemeCursor(theme, CURSORS[n], size, self.get_scale_factor()) for n in names]
        load(self.scheme.get_active_id() or 'default')
        take(tv)
        store = Gtk.ListStore(str, int)
        for i, n in enumerate(names):
            store.append([n, i])
        tv = Gtk.TreeView(model=store)
        tv.set_headers_visible(False)
        tv.set_enable_search(False)
        col, text, pix = Gtk.TreeViewColumn(), Gtk.CellRendererText(xpad=5), CursorCell()
        col.pack_start(text, True); col.pack_end(pix, False)
        col.add_attribute(text, 'text', 0)
        col.set_cell_data_func(pix, lambda c, r, m, it, d: setattr(r, 'cursor', cursors[m[it][1]]))
        tv.append_column(col)
        sel = tv.get_selection()

        def picked(s):
            m, it = s.get_selected()
            self.preview.cursor = cursors[m[it][1]] if it else None
            self.preview.queue_draw()
        def scheme_changed(box):
            load(box.get_active_id() or 'default')
            picked(sel)
            tv.queue_draw()
        self.show_scheme = scheme_changed
        sel.connect('changed', picked)
        sel.select_path(Gtk.TreePath.new_first())
        picked(sel)
        sw = sunken(tv)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        return sw

    def update_buttons(self, *_):
        if self.btn is None:
            return super().update_buttons()
        a, b = self.btn.ctrl[109].text, self.btn.ctrl[110].text
        r = self.rh.get_active()
        self.btn.text(109, a if r else b)
        self.btn.text(110, b if r else a)
