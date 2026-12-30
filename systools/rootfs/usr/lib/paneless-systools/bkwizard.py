"""The frame of the Backup and Restore wizards, as ntbackup.exe draws them: pictures 5156 and 5159 of the program, titles in Verdana 12,
and pages laid out in the dialog units of its templates (5018-5028, 5084, 5099, 5100, 5122, 5154, 5155)."""
import importlib.util
import os
import sys

import cairo
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

import paneless_a11y as a11y
import st_common as st
import w2kui


def _shared(name):
    """a module of the consoles, by its file: both folders have a w2kui.py of their own, so the folder itself must not get into sys.path"""
    if name in sys.modules:                         # inside a console
        return sys.modules[name]
    f = importlib.util.spec_from_file_location(name, '/usr/local/lib/paneless/admintools/%s.py' % name)
    m = importlib.util.module_from_spec(f)
    f.loader.exec_module(m)
    return m


w2klist = _shared('w2klist')                       # lists and trees drawn as measured
W, H = 497, 313                                    # the part above the line; the window is 497 x 360 inside its frame
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pictures')
_pics = {}


def surface(name):
    if name not in _pics:
        _pics[name] = cairo.ImageSurface.create_from_png(os.path.join(HERE, name + '.png'))
    return _pics[name]


def picture(name):
    """a picture of the program, one screen pixel per pixel (doubled at 2x)"""
    s = surface(name)
    a = Gtk.DrawingArea()
    a.set_size_request(s.get_width(), s.get_height())

    def draw(_w, cr):
        cr.set_source_surface(s, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        return True
    a.connect('draw', draw)
    return a


def _white(w, h):
    a = Gtk.DrawingArea()
    a.set_size_request(w, h)
    a.connect('draw', lambda _w, cr: (cr.set_source_rgb(1, 1, 1), cr.paint()) and True)
    return a


def bold(s):
    """bold MS Shell Dlg: Windows has no bold strike of it and draws every letter twice, one pixel apart"""
    a = Gtk.DrawingArea()
    a11y.control(a, 'label', s)
    lo = a.create_pango_layout('')
    lo.set_font_description(Pango.FontDescription('PANELESS MS Shell Dlg 8'))
    lo.set_markup('<span letter_spacing="1024">%s</span>' % GLib.markup_escape_text(s), -1)
    a.set_size_request(lo.get_pixel_size()[0] + 2, lo.get_pixel_size()[1])

    def draw(_w, cr):
        cr.set_source_rgb(0, 0, 0)
        for x in (0, 1):
            cr.move_to(x, 0)
            PangoCairo.show_layout(cr, lo)
        return True
    a.connect('draw', draw)
    return a


def line(w):
    a = Gtk.DrawingArea()
    a.set_size_request(w, 2)

    def draw(_w, cr):
        for y, c in ((0, 128 / 255), (1, 1)):
            cr.set_source_rgb(c, c, c)
            cr.rectangle(0, y, w, 1)
            cr.fill()
        return True
    a.connect('draw', draw)
    return a


def group(title, w, h):
    """a group box of the template: its caption stands on the line, 9 px in"""
    f = Gtk.Fixed()

    def draw(a, cr):
        for c, x, y in ((1, 1, 1), (128 / 255, 0, 0)):
            cr.set_source_rgb(c, c, c)
            cr.set_line_width(1)
            cr.rectangle(x + .5, y + 6.5, w - 2, h - 8)
            cr.stroke()
        return True
    a = Gtk.DrawingArea()
    a.set_size_request(w, h)
    a.connect('draw', draw)
    f.put(a, 0, 0)
    t = Gtk.Label(label=title)
    t.connect('draw', lambda _w, cr: (cr.set_source_rgb(212 / 255, 208 / 255, 200 / 255), cr.paint()) and False)
    f.put(t, 9, 0)
    return f


class Page(Gtk.Fixed):
    """x, y, w, h in the dialog units of the template (MS Shell Dlg 8: 6/4 and 13/8 pixels)"""
    OX, OY = 11, 70

    def do_get_preferred_width(self):               # exactly the page: a text that wraps asks for far more than it needs
        return W, W

    def do_get_preferred_height(self):
        return H, H

    def at(self, w, x, y, cx=None, cy=None, dx=0, dy=0):
        X, Y = int(x * 1.5 + 0.5) + self.OX, int(y * 1.625) + self.OY
        self.put(w, X + dx, Y + dy)
        if cx:
            w.set_size_request(int(cx * 1.5 + 0.5), int(cy * 1.625 + 0.5) if cy else -1)
        return w

    def text(self, s, x, y, cx, cy=None, for_=None):
        t = Gtk.Label(label=s, xalign=0, yalign=0, use_underline=for_ is not None)
        t.set_line_wrap(True)
        t.set_max_width_chars(1)
        if for_ is not None:
            t.set_mnemonic_widget(for_)
        return self.at(t, x, y, cx, cy)


class Whole(Page):
    """a page whose template holds its own head (cryptui.dll)"""
    OX, OY = 11, 11


class Outside(Page):
    """first and last page"""
    OX, OY = 0, 0


def wizard(parent, title, pages, finish, skip=lambda i: False, check=lambda i: True, shown=lambda i: None, look='backup'):
    """pages: [(heading, subheading, Page)] -- first = welcome, last = completing.
    skip(i): leave page i out; check(i): False keeps the user on page i; shown(i): page i appears"""
    cert = look == 'cert'                   # cryptui.dll's wizards: no picture in the head, a picture as high as the page (145 x 290) at its corner
    d = st.dialog(parent, title, None if cert else 'ntbackup')
    d.get_style_context().add_class('w2k-dlgface')
    root = Gtk.Fixed()
    stack = Gtk.Stack()
    stack.set_size_request(W, H)
    for i, (h, sub, page) in enumerate(pages):
        f = Gtk.Fixed()
        if i in (0, len(pages) - 1):
            if cert:
                f.put(picture('certwiz-side'), 11, 11)
            else:
                f.put(_white(W, H), 0, 0)
                f.put(picture('bkwiz-side'), 0, 0)
            t = Gtk.Label(xalign=0, yalign=0)
            t.set_markup('<span font_family="Verdana" weight="bold" size="12288" line_height="18432">%s</span>' % GLib.markup_escape_text(h))
            t.set_line_wrap(True)
            t.set_max_width_chars(1)
            t.set_size_request(300, -1)
            f.put(t, *((184, 12) if cert else (173, 13)))
        else:
            f.put(_white(W, 58), 0, 0)
            f.put(bold(h), 22, 10)
            f.put(Gtk.Label(label=sub, xalign=0), 44, 25)
            if not cert:
                f.put(picture('bkwiz-head'), W - 54, 5)
            f.put(line(W), 0, 58)
        f.put(page, 0, 0)
        stack.add_named(f, str(i))
    root.put(stack, 0, 0)
    root.put(line(W), 0, H)
    pos = [0]
    b_back = w2kui.button('< _Back')
    b_next = w2kui.button('_Next >')
    b_cancel = w2kui.button('Cancel', d.destroy)
    for b, x in ((b_back, 252), (b_next, 327), (b_cancel, 412)):
        b.set_size_request(75, 24)
        root.put(b, x, H + 14)
    pad = Gtk.Box()
    pad.set_size_request(W, 1)
    root.put(pad, 0, H + 46)
    b_next.set_can_default(True)

    def key(_w, ev):                        # Enter is Next from every page, Esc is Cancel
        f = d.get_focus()
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not (isinstance(f, Gtk.Button) and not isinstance(f, Gtk.ToggleButton)):
            b_next.clicked()
            return True
        if ev.keyval == Gdk.KEY_Escape:
            d.destroy()
            return True
        return False
    d.connect('key-press-event', key)

    def show():
        stack.set_visible_child_name(str(pos[0]))
        b_back.set_sensitive(pos[0] > 0)
        b_next.set_label('Finish' if pos[0] == len(pages) - 1 else '_Next >')
        b_next.set_use_underline(True)
        b_next.grab_default()
        shown(pos[0])
        if pos[0] in (0, len(pages) - 1):
            b_next.grab_focus()
        else:
            first = getattr(pages[pos[0]][2], 'first', None)
            if isinstance(first, Gtk.RadioButton):               # the focus goes to the choice made, also on coming back
                first = next((r for r in first.get_group() if r.get_active()), first)
            (first or b_next).grab_focus()

    def nxt(*_):
        if not check(pos[0]):
            return
        if pos[0] == len(pages) - 1:
            d.hide()
            finish()                        # a closed window's fields are empty: read them first
            d.destroy()
            return
        pos[0] += 1
        while skip(pos[0]):
            pos[0] += 1
        show()

    def back(*_):
        pos[0] -= 1
        while skip(pos[0]):
            pos[0] -= 1
        show()
    b_back.connect('clicked', back)
    b_next.connect('clicked', nxt)
    d.add(root)
    d.show_all()
    show()
    d.wizard_goto = lambda i: (pos.__setitem__(0, i), show())
    return d
