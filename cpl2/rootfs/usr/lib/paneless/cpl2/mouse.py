"""Mouse Properties: the apps/ sheet (cpl.MouseProperties) on main.cpl's original pages and artwork:
the Win2K mouse picture (left/right-handed variants) and the jack-in-the-box test area (AVI_100,
32 frames 48x64: first double-click opens the box and holds, second closes it)."""
import ctypes
import os
import re

import cairo
from cplbase import (Gtk, GLib, Gdk, cpl, paint, surface, logical_size, hide_page, pick_tab, edge, icon, list_view,
                     sunken, spawn, message, act)
import cues
import hwinfo
import pointers
import pointershadow
import w2kdlg
from w2kdlg import DlgPage, add_page, fit_sheet, S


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


class BareCell(Gtk.CellRendererPixbuf):
    """A cell that the blue bar leaves out, as in a real list view: the icon (only tinted) and the room behind the last column."""
    __gtype_name__ = 'PanelessBareCell'

    def do_render(self, cr, widget, bg, cell, flags):
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(bg.x, bg.y, bg.width, bg.height)
        cr.fill()
        if not self.get_property('icon-name'):
            return
        cr.push_group()
        Gtk.CellRendererPixbuf.do_render(self, cr, widget, bg, cell, flags & ~Gtk.CellRendererState.SELECTED)
        if flags & Gtk.CellRendererState.SELECTED:
            cr.set_operator(cairo.OPERATOR_ATOP)
            cr.set_source_rgba(10 / 255, 36 / 255, 106 / 255, .5)
            cr.paint()
        cr.pop_group_to_source()
        cr.paint()


def hardware_page(sheet, devices, kind, icon_name, maker, find=None, more=None, properties=None):
    """devmgr.dll's Hardware page (Mouse, Keyboard, Sounds). Device Manager's list says how the selected device is: find(list, row)
    gives its device, more(list) the names of further ones that have no row yet, properties(row, name) opens another window."""
    find = find or (lambda devs, i: hwinfo.by_input_name(devs, devices[i]) if i < len(devices) else None)
    known = []                                                      # one Device (or None) for each row, once the list is there

    def devlist(c):
        tv, st = list_view([('Name', 252), ('Type', 85)], icon_col=True)
        name = tv.get_column(0)
        text = name.get_cells()[1]
        name.clear()                                                 # the same two cells, the icon outside the blue bar
        bare = BareCell()
        name.pack_start(bare, False)
        name.add_attribute(bare, 'icon-name', 0)
        name.pack_start(text, True)
        name.add_attribute(text, 'text', 1)
        rest = Gtk.TreeViewColumn('')
        rest.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        rest.set_fixed_width(1)
        rest.set_expand(True)
        rest.pack_start(BareCell(), True)
        tv.append_column(rest)
        for d in devices:
            st.append([icon_name, d, kind, None])
        sheet.dev_view, sheet.dev_store = tv, st
        return sunken(tv)
    p = add_page(sheet, DlgPage('devmgr', '1410', custom={1412: devlist}))
    p.w[1411].set_mnemonic_widget(sheet.dev_view)

    def chosen():
        m, it = sheet.dev_view.get_selection().get_selected()
        return m.get_path(it).get_indices()[0] if it else -1

    def show(*_):
        i = chosen()
        d = known[i] if 0 <= i < len(known) else None
        for cid, t in ((1415, (d.manufacturer if d else '') or maker), (1416, hwinfo.revision(d) if d else 'Not available'),
                       (1417, d and d.location or 'Unknown'),
                       (1414, d.status_text if d else '' if not known else 'Not available')):      # empty until the list is there
            p.text(cid, p.ctrl[cid].text + ' ' + t)

    def arrived(devs):
        known[:] = [find(devs, i) for i in range(len(sheet.dev_store))]
        for d in more(devs) if more else ():
            sheet.dev_store.append([icon_name, d.name, kind, None])
            known.append(d)
        if chosen() < 0 and len(sheet.dev_store):
            sheet.dev_view.get_selection().select_path(Gtk.TreePath.new_first())
        show()

    def open_properties():
        i = chosen()
        if i >= 0 and not (properties and properties(i, sheet.dev_store[i][1])):
            hwinfo.properties(known[i] if i < len(known) else None)
    sheet.dev_view.get_selection().connect('changed', show)
    p.connect('map', lambda *_: hwinfo.ask(arrived) if not known else None)
    p.click(1418, lambda: spawn(['paneless-help', '--index', icon_name.split('-')[1]]))
    p.click(1419, open_properties)
    for cid, dy, dh in ((1413, -1, 1), (1414, 1, 0), (1415, 1, 0), (1416, 1, 0), (1417, 1, 0)):      # measured: frame from 1 px higher, texts 1 px lower
        if cid in p.outer:
            r = p.outer[cid]._w2k_rect
            p.move_ctrl(cid, y=r[1] + dy, h=r[3] + dh)
    sheet.dev_view.get_style_context().add_class('w2k-flathead')
    sheet.dev_view.get_selection().select_path(Gtk.TreePath.new_first())
    hide_page(sheet, p, 'NoHardwareTab')
    return p


# cursor themes on the image -> Win2K's scheme names ('' = not offered: duplicates and X11's own sets)
SCHEMES = {'Chicago95_Standard_Cursors': '(None)', 'DMZ-Black': '', 'DMZ-White': '3D-White',
           'Windows-Standard-large': 'Windows Standard (large)', 'Windows-Standard-extra-large': 'Windows Standard (extra large)',
           'Windows-Black': 'Windows Black', 'Windows-Black-large': 'Windows Black (large)',
           'Windows-Black-extra-large': 'Windows Black (extra large)',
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
    __gtype_name__ = 'PanelessCursorCell'
    cursor = None

    def do_get_preferred_width(self, w):
        return 48, 48

    def do_get_preferred_height(self, w):
        return 34, 34

    def do_render(self, cr, widget, bg, cell, flags):
        paint_cursor(cr, self.cursor, bg.x + bg.width - 27, bg.y + 11)


CURSORS = {'Normal Select': 'left_ptr', 'Help Select': 'question_arrow', 'Working In Background': 'left_ptr_watch',
           'Busy': 'watch', 'Precision Select': 'crosshair', 'Text Select': 'xterm', 'Handwriting': 'pencil',
           'Unavailable': 'circle', 'Vertical Resize': 'sb_v_double_arrow', 'Horizontal Resize': 'sb_h_double_arrow',
           'Diagonal Resize 1': 'bottom_right_corner', 'Diagonal Resize 2': 'bottom_left_corner', 'Move': 'fleur',
           'Alternate Select': 'center_ptr', 'Link Select': 'hand2'}


TOUCH = {101: 'Tapping Enabled', 102: 'Disable While Typing Enabled', 104: 'Natural Scrolling Enabled'}


def touchpads(devs):
    """{device: {what: 0 or 1}} of the touchpads, asked of the X server"""
    out = {}
    for d in devs:
        t = cpl.run(['xinput', 'list-props', d], 3)
        got = {k: int(m.group(1)) for k, m in ((k, re.search(r'libinput %s \(\d+\):\s*([01])' % n, t)) for k, n in TOUCH.items()) if m}
        if 101 in got:                                      # only a touchpad can be tapped (a touch screen has no such property)
            out[d] = got
    return out


class NoScheme:
    """In place of the list of schemes while the apps/ sheet saves: the pointers are set here, once."""

    @staticmethod
    def get_active_id():
        return None


class MouseProperties2(cpl.MouseProperties):
    """The apps/ sheet's settings code on main.cpl's own pages."""
    btn = None

    def __init__(self, tab=None):
        super().__init__()
        old_pages = [self.notebook.get_nth_page(i) for i in range(self.notebook.get_n_pages())]
        accel, dct = self.speed.get_value(), self.dcs.get_value()
        self.active, self.own = self.scheme.get_active_id() or 'default', {}
        scheme = pointershadow.plain(self.active)                # NAME-Shadow is the scheme NAME with its shadow
        mine = dict(pointers.saved())
        themes = [(r[1], mine.get(r[1]) or SCHEMES.get(r[1], r[1])) for r in self.scheme.get_model()
                  if r[1] not in pointers.OWN and not r[1].endswith(('-Console', pointershadow.END)) and (mine.get(r[1]) or SCHEMES.get(r[1], r[1]) or r[1] == scheme)]
        self.pick_scheme(scheme)
        clear_pages(self)

        p = self.btn = add_page(self, DlgPage('main', '100', custom={
            101: lambda c: radio(c, self.rh), 100: lambda c: radio(c, self.lh), 103: lambda c: MousePicture(self),
            113: lambda c: radio(c, self.sc1), 112: lambda c: radio(c, self.dc1),
            111: picture('paneless-mouse-click'), 106: lambda c: JackInTheBox()}))
        p.move_ctrl(111, w=32, h=32)
        for r in (self.rh, self.lh):                       # measured: 3 px between the circle and the text more than elsewhere
            r.get_child().set_margin_start(r.get_child().get_margin_start() + 3)
            r.get_child().set_margin_bottom(2)
        self.rh.connect('toggled', lambda *_: self.btn.w[103].queue_draw())
        self.dcs = Slider(p.w[105], 14, lambda v: (v - 200) / 50, lambda n: 200 + 50 * n, dct, self.changed, ticks=14)
        self.update_buttons()

        self.preview = CursorPreview()
        p = self.ptr = add_page(self, DlgPage('main', '101', custom={
            101: lambda c: self.pointer_list(old_pages[1]), 110: lambda c: self.preview}))
        self.scheme = p.combo(113, themes, scheme)
        if scheme in pointers.OWN:                       # changed pointers without a scheme's name
            self.no_name()
        self.scheme.connect('changed', self.changed)
        self.scheme.connect('changed', self.show_scheme)
        p.click(111, self.save_scheme)
        p.click(112, self.delete_scheme)
        p.click(103, self.use_default)
        p.click(102, self.browse)
        self.pointer_buttons()
        p.check(114, pointershadow.shadowed(self.active))
        p.watch(self.changed, ids=(114,))

        p = self.mot = add_page(self, DlgPage('main', '103', custom={
            i: (lambda c, r=r: radio(c, r)) for i, (r, _) in zip((112, 113, 114, 115), self.acc)}))
        for cid, name in ((106, 'speed'), (111, 'speed'), (110, 'snap')):
            p.w[cid].set_from_icon_name('paneless-mouse-' + name, Gtk.IconSize.DND)
            p.w[cid].set_pixel_size(32)
            p.move_ctrl(cid, w=32, h=32)
        p.check(109, cues.load()['snap'])
        p.watch(self.changed, ids=(109,))
        self.speed = Slider(p.w[101], 10, lambda v: v, lambda n: max(0.1, float(n)), accel, self.changed)

        self.touch = touchpads(self.devs)
        if self.touch:                                  # laptop makers added a page of their own to this window
            p = self.tch = add_page(self, DlgPage('main', 'TOUCHPAD'))
            for cid, name in ((106, 'paneless-mouse-click'), (111, 'input-keyboard'), (110, 'paneless-mouse-speed')):
                p.w[cid].set_from_icon_name(name, Gtk.IconSize.DND)
                p.w[cid].set_pixel_size(32)
                p.move_ctrl(cid, w=32, h=32)
            now = next(iter(self.touch.values()))
            for k in TOUCH:
                if k in now:
                    p.check(k, bool(now[k]))
                else:
                    p.sensitive(k, False)
            p.check(103, not now.get(104))
            p.sensitive(103, 104 in now)
            p.watch(self.changed, ids=(101, 102, 103, 104))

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
        names += [n for n in CURSORS if n not in names]
        size = Gtk.Settings.get_default().props.gtk_cursor_theme_size or 32      # in device pixels
        cursors = []

        def picture(n):
            src, scale = self.own.get(n), self.get_scale_factor()
            if isinstance(src, str):
                try:
                    return pointers.FileCursor(pointers.load(src), size, scale)
                except ValueError:
                    pass
            return ThemeCursor(src['from'] if isinstance(src, dict) else self.base, CURSORS[n], size, scale)

        def load():
            cursors[:] = [picture(n) for n in names]
        load()
        take(tv)
        store = Gtk.ListStore(str, int)
        for i, n in enumerate(names):
            store.append([n, i])
        tv = Gtk.TreeView(model=store)
        tv.set_headers_visible(False)
        tv.set_enable_search(False)
        col, text, pix = Gtk.TreeViewColumn(), Gtk.CellRendererText(xpad=4), CursorCell()
        col.pack_start(text, True); col.pack_end(pix, False)
        col.add_attribute(text, 'text', 0)
        col.set_cell_data_func(pix, lambda c, r, m, it, d: setattr(r, 'cursor', cursors[m[it][1]]))
        tv.append_column(col)
        sel = tv.get_selection()

        def picked(s):
            m, it = s.get_selected()
            self.pointer = m[it][0] if it else None
            self.preview.cursor = cursors[m[it][1]] if it else None
            self.preview.queue_draw()
            self.pointer_buttons()

        def scheme_changed(box=None):
            if box is not None and box.get_active_id():
                self.pick_scheme(box.get_active_id())
            load()
            picked(sel)
            tv.queue_draw()
        self.show_scheme = scheme_changed
        sel.connect('changed', picked)
        tv.connect('row-activated', lambda *_: self.browse())
        sel.select_path(Gtk.TreePath.new_first())
        picked(sel)
        sw = sunken(tv)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        return sw

    # ---- schemes of the user (pointers.py): self.base is the scheme they start from, self.own the changed pointers
    ptr = pointer = None

    def pick_scheme(self, theme):
        d = pointers.info(theme or '')
        self.base = d['base'] if d else theme or 'default'
        self.own = {k: {'from': theme, 'file': v} for k, v in d['roles'].items() if k in CURSORS} if d else {}

    def pointer_buttons(self):
        if self.ptr is not None:
            self.ptr.sensitive(103, self.pointer in self.own)
            self.ptr.sensitive(112, bool((pointers.info(self.scheme.get_active_id() or '') or {}).get('name')))

    def no_name(self):
        self.scheme.set_active(-1)
        if self.scheme.get_has_entry():
            self.scheme.get_child().set_text('')

    def edited(self):
        self.no_name()
        self.show_scheme()
        self.changed()

    def browse(self):
        d = Gtk.FileChooserDialog(title='Browse', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.ACCEPT)
        for name, pats in (('Cursors (*.ani, *.cur)', ('ani', 'cur')), ('Animated Cursors (*.ani)', ('ani',)),
                           ('Static Cursors (*.cur)', ('cur',)), ('All Files', ())):
            f = Gtk.FileFilter()
            f.set_name(name)
            for e in pats:
                f.add_pattern('*.' + ''.join('[%s%s]' % (c, c.upper()) for c in e))
            if not pats:
                f.add_pattern('*')
            d.add_filter(f)
        path = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if not path or not self.pointer:
            return
        try:
            pointers.load(path)
        except ValueError:
            message(self, "The %s file, which contains the '%s' cursor, is either missing or corrupt." % (os.path.basename(path), self.pointer),
                    Gtk.MessageType.WARNING)
            return
        self.own[self.pointer] = path
        self.edited()

    def use_default(self):
        self.own.pop(self.pointer, None)
        self.edited()

    def ask(self, title, text):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=text)
        d.set_title(title)
        yes = d.run() == Gtk.ResponseType.YES
        d.destroy()
        return yes

    def use(self, theme):
        theme = pointershadow.themed(theme, self.ptr.check(114))
        cpl.xfq_set('xsettings', '/Gtk/CursorThemeName', 'string', theme)
        self.active = theme
        act(['gsettings', 'set', 'org.mate.peripherals-mouse', 'cursor-theme', theme])      # the window frames' pointer
        self.show_now()
        pointershadow.tidy(theme)

    def show_now(self):
        """Most windows show the root window's pointer, which nobody else changes before the next log on."""
        size = Gtk.Settings.get_default().props.gtk_cursor_theme_size or 32
        act(['env', 'XCURSOR_THEME=' + self.active, 'XCURSOR_SIZE=%d' % size, 'xsetroot', '-cursor_name', 'left_ptr'])

    def save_scheme(self):
        d = w2kdlg.dialog(self, 'main', '99')
        e = d.page.w[300]
        e.set_text(self.scheme.get_active_text() or '')
        e.set_activates_default(True)
        d.show_all()
        name = e.get_text().strip()[:60] if d.run() == Gtk.ResponseType.OK else ''
        d.destroy()
        if not name:
            return
        have = [(r[1], r[0]) for r in self.scheme.get_model()]
        old = next((t for t, n in have if n.lower() == name.lower()), None)
        if old and (pointers.info(old) is None or not self.ask(
                'Replace Scheme?', 'The Cursor Scheme name you selected is already in use.  Do you want to replace the original scheme?')):
            return                                       # the schemes that came with Windows stay
        theme = pointers.folder(name)
        try:
            pointers.write(theme, name, self.base, self.own, CURSORS)
        except (OSError, ValueError) as err:
            return message(self, str(err), Gtk.MessageType.ERROR)
        if old:
            if pointershadow.plain(self.active) == old:
                self.use(theme)
            pointers.delete(old)
        self.ptr.combo(113, sorted([h for h in have if h[0] != old] + [(theme, name)], key=lambda h: (h[1] != '(None)', h[1].lower())))
        self.scheme.set_active_id(theme)

    def delete_scheme(self):
        theme, name = self.scheme.get_active_id(), self.scheme.get_active_text()
        if not self.ask('Confirm Scheme Removal', "Are you sure you want to completely remove the scheme '%s' from your system?" % name):
            return
        base = self.base
        if pointershadow.plain(self.active) == theme:
            self.use(base)
        self.scheme.remove(self.scheme.get_active())
        pointers.delete(theme)
        if not self.scheme.set_active_id(base):
            self.scheme.set_active(0)

    def save(self):
        schemes, self.scheme = self.scheme, NoScheme
        try:
            super().save()
        finally:
            self.scheme = schemes
        cues.put(snap=self.mot.check(109))
        for d, had in self.touch.items():               # xfsettingsd sets it now, at every logon and when the touchpad comes back
            for k in had:
                cpl.xfq_set('pointers', '/%s/Properties/libinput_%s' % (cpl.xfce_dev_key(d), TOUCH[k].replace(' ', '_')), 'int', int(self.tch.check(k)))
        now = self.scheme.get_active_id()
        if now:
            if pointershadow.themed(now, self.ptr.check(114)) != self.active:
                self.use(now)
            return
        theme = pointers.OWN[pointershadow.plain(self.active) == pointers.OWN[0]]          # another name, or running programs keep the old pictures
        try:
            pointers.write(theme, '', self.base, self.own, CURSORS)
        except (OSError, ValueError) as err:
            return message(self, str(err), Gtk.MessageType.ERROR)
        self.use(theme)
        self.pick_scheme(theme)

    def update_buttons(self, *_):
        if self.btn is None:
            return super().update_buttons()
        a, b = self.btn.ctrl[109].text, self.btn.ctrl[110].text
        r = self.rh.get_active()
        self.btn.text(109, a if r else b)
        self.btn.text(110, b if r else a)
