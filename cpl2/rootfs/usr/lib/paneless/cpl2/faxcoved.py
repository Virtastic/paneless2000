"""Fax Cover Page Editor (faxcover.exe): its menus, toolbars, Tips and "Line, Fill and Color" over the cover pages of faxcov.py.

A page is drawn as large as Windows 2000 shows it: 100 units an inch on a screen of 96 dots an inch.  Undo keeps whole copies of the
list of objects.  Nothing is sent from here; Print prints the empty form with the names of its fields, as the original."""
import base64
import copy
import json
import os
import sys

import cairo

import faxcore
import faxcov
import paneless_a11y as a11y
from cplbase import Gtk, Gdk, GLib, SHARE
from gi.repository import GdkPixbuf
from w2kdlg import S, dialog

for _d in ('/usr/lib/paneless-accessories', '/usr/lib/paneless-wordpad'):
    if _d not in sys.path:
        sys.path.append(_d)
from w2k import filetools, fontdlg  # noqa: E402
from w2k.common import FACE, HILIGHT, SHADOW, MenuBuilder, about, app_window, draw_text, fill, hline, install_css, load_ini, message, save_ini, thin_sunken  # noqa: E402
from w2kwordpad.wordpad import SIZES, Band, StatusBar, TBButton, disabled_variant  # noqa: E402

M = 'faxcover'
APP, NAME, UNTITLED = S(M, 57344), 'Fax Cover Page Editor', 'Cover Page'
FILTERS = [('Fax Cover Page Files (*.cov)', ['*.cov'])]
Z, GRAY, HAND = .96, 40, 3                                        # pixels a unit; the gray desk around the page; half a handle
COLOURS = [(S(M, n), c) for n, c in ((3006, '#000000'), (3007, '#ffffff'), (3008, '#c0c0c0'), (3009, '#404040'), (3010, '#808080'))]
TOOLS = ((501, 'select'), (502, 'text'), (503, 'line'), (504, 'rect'), (505, 'roundrect'), (506, 'poly'), (507, 'ellipse'))
TARGET = 'application/x-fax-cover-objects'
CSS = """
button.w2k-tip { padding: 0 2px; }
.w2k-fmtcombo * { font-family: "PANELESS MS Shell Dlg", Tahoma; font-size: 8pt; }
combobox.w2k-fmtcombo > box > entry { border: 1px solid; border-right-width: 0; border-radius: 0; border-color: #808080 #ffffff #ffffff #808080;
    box-shadow: inset 1px 1px #404040, inset 0 -1px #d4d0c8; background-color: #ffffff; margin: 0; padding: 0 0 2px 2px; min-height: 17px; }
combobox.w2k-fmtcombo > box > entry + button, combobox.w2k-fmtcombo > box > entry + button:checked, combobox.w2k-fmtcombo > box > entry + button:active {
    border: 1px solid; border-left-width: 0; border-radius: 0; border-color: #808080 #ffffff #ffffff #808080;
    box-shadow: inset -1px -1px #d4d0c8, inset 0 1px #404040; background-color: #ffffff; padding: 1px 1px 1px 0; margin: 0; min-width: 16px; min-height: 17px; }
textview.w2k-cover, textview.w2k-cover text { background-color: #ffffff; color: #000000; padding: 0; }
"""


def tip(n):
    """'what it does\\nits short name' of the string table"""
    return S(M, n).replace('\\n', '\n').partition('\n')


def rect(o):
    """x0, y0, x1, y1 in the page's units, y downwards, the smaller first"""
    if o['kind'] == 'poly' and o['points']:
        xs, ys = [p[0] for p in o['points']], [-p[1] for p in o['points']]
        return min(xs), min(ys), max(xs), max(ys)
    x, y, w, h = o['x'], -o['y'], o['w'], o['h']
    return min(x, x + w), min(y, y + h), max(x, x + w), max(y, y + h)


def move(o, dx, dy):
    o['x'] += dx
    o['y'] -= dy
    for p in o.get('points', ()):
        p[0] += dx
        p[1] -= dy


def scale(o, was, now):
    """from one rectangle into another"""
    (a, b, c, d), (e, f, g, h) = was, now
    fx, fy = (g - e) / (c - a) if c != a else 1, (h - f) / (d - b) if d != b else 1
    tx, ty = lambda x: e + (x - a) * fx, lambda y: f + (y - b) * fy
    if o['kind'] == 'poly':
        o['points'] = [[round(tx(x)), round(-ty(-y))] for x, y in o['points']]
        x0, y0, x1, y1 = rect(o)
        o['x'], o['y'], o['w'], o['h'] = x0, -y0, x1 - x0, y1 - y0
    else:
        x0, y0, x1, y1 = tx(o['x']), ty(-o['y']), tx(o['x'] + o['w']), ty(-o['y'] + o['h'])
        o['x'], o['y'], o['w'], o['h'] = round(x0), round(-y0), round(x1 - x0), round(y1 - y0)


class Status(StatusBar):
    """help at the left; then where the pointer or the object is, its size, CAP, NUM and SCRL"""

    def __init__(self):
        self.where = self.big = ''
        super().__init__()
        self.keys = Gdk.Keymap.get_default()
        self.keys.connect('state-changed', lambda *_: self.queue_draw())

    def show_size(self, where, big):
        self.where, self.big = where, big
        self.queue_draw()

    def _draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        draw_text(cr, self, self.text, 2, 2, h=H - 2)
        x = W - 16
        for t, on, wide in (('SCRL', self.keys.get_scroll_lock_state(), 34), ('NUM', self.keys.get_num_lock_state(), 30), ('CAP', self.keys.get_caps_lock_state(), 30),
                            (self.big, True, 76), (self.where, True, 66)):
            x -= wide + 2
            thin_sunken(cr, x, 2, wide, H - 2)
            if on:
                draw_text(cr, self, t, x + 3, 2, h=H - 2)
        self._grip(cr, W - 1, H - 1)
        return True


class Editor:
    def __init__(self, path=None):
        install_css(CSS.encode())
        self.ini = load_ini('faxcover')
        self.sec = self.ini['faxcover']
        self.doc, self.path, self.dirty = faxcov.new(), None, False
        self.sel, self.tool, self.drag, self.undo_list, self.edit, self.poly, self.grid = [], 'select', None, [], None, None, False
        self.syncing, self.last_style = False, {'font': 'Arial', 'size': 14, 'bold': False, 'italic': False, 'underline': False, 'strike': False, 'align': 'left', 'ink': '#000000'}
        self.printing = self.page = None
        self.win = app_window('', 'paneless-faxcover', resizable=True)
        filetools.restore_place(self.win, self.sec, 760, 560)
        self.win.connect('delete-event', self.on_close)
        self.win.connect('destroy', lambda *_: Gtk.main_quit())
        vb = self.vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(vb)
        self.build_menus()
        self.build_bars()
        self.area = Gtk.DrawingArea(can_focus=True)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        a11y.control(self.area, 'image', 'Cover Page')
        for sig, cb in (('draw', self.draw), ('button-press-event', self.press), ('motion-notify-event', self.motion), ('button-release-event', self.release),
                        ('key-press-event', self.key)):
            self.area.connect(sig, cb)
        self.fixed = Gtk.Fixed()
        self.fixed.put(self.area, 0, 0)
        self.sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.sw.add(self.fixed)
        vb.pack_start(self.sw, True, True, 0)
        self.status = Status()
        self.status.text = S(M, 57345)
        vb.pack_start(self.status, False, False, 0)
        self.sw.connect('size-allocate', lambda *_: self.lay_out())
        filetools.accept_files(self.area, lambda p: self.may_leave() and self.open_path(p))
        self.win.show_all()
        for k, w in (('style', self.bar1), ('drawing', self.bar2), ('status', self.status)):
            w.set_visible(self.sec.get(k, '1') == '1')
        self.recent()
        self.titled()
        self.sync()
        if path:
            self.open_path(path)
        self.area.grab_focus()
        if self.sec.get('tips', '1') == '1' and not path:
            GLib.idle_add(lambda: self.tips() and False)

    # ------------------------------------------------------------------------------------------- menus and bars
    def build_menus(self):
        mb = self.mb = MenuBuilder(self.win)
        cmd = self.command
        field = lambda n: (lambda: self.insert_field(n))                                             # noqa: E731
        align, order = lambda n: (lambda: self.set_style(align=n)), lambda n: (lambda: self.arrange(n))         # noqa: E731
        self.numbers = {}

        def it(label, n, cb, accel=None):
            self.numbers[label.replace('_', '')] = n
            return (label, accel, cb)
        spec = [('_File', [it('_New', 57600, cmd(self.new), '<Control>n'), it('_Open...', 57601, cmd(self.open), '<Control>o'), it('_Save', 57603, cmd(self.save), '<Control>s'),
                           it('Save _As...', 57604, cmd(self.save_as)), '-', it('_Print...', 57607, cmd(self.print_), '<Control>p'),
                           it('Print Pre_view', 57609, cmd(self.preview)), it('Page Set_up...', 57605, cmd(self.page_setup)), '-', it('Recent File', 57616, None), '-',
                           it('E_xit', 57665, lambda: self.on_close() or self.win.destroy())]),
                ('_Edit', [it('_Undo', 57643, self.undo, '<Control>z'), '-', it('Cu_t', 57635, self.cut, '<Control>x'), it('_Copy', 57634, self.copy, '<Control>c'),
                           it('_Paste', 57637, self.paste, '<Control>v'), it('_Delete', 57632, self.delete, 'Delete'), it('Select _All', 57642, self.select_all, '<Control>a')]),
                ('_View', [('check', '_Style Toolbar', None, lambda on: self.show_bar('style', on), self.sec.get('style', '1') == '1'),
                           ('check', '_Drawing Toolbar', None, lambda on: self.show_bar('drawing', on), self.sec.get('drawing', '1') == '1'),
                           ('check', 'S_tatus Bar', None, lambda on: self.show_bar('status', on), self.sec.get('status', '1') == '1'),
                           ('check', '_Grid Lines', None, self.show_grid, False)]),
                ('_Insert', [('sub', '_Recipient', [it('_Name', 1001, field(1001)), it('_Fax Number', 1002, field(1002))]),
                             ('sub', '_Sender', [it('_Name', 1012, field(1012)), it('_Fax Number', 1013, field(1013)), it('_Company', 1014, field(1014)),
                                                 it('_Address', 1015, field(1015)), it('_Title', 1016, field(1016)), it('_Department', 1017, field(1017)),
                                                 it('Off_ice Location', 1018, field(1018)), it('_Home Telephone Number', 1019, field(1019)),
                                                 it('Offic_e Telephone Number', 1020, field(1020))]),
                             ('sub', '_Message', [it('_Note', 1032, field(1032)), it('_Subject', 1021, field(1021)), it('Date/_Time Sent', 1022, field(1022)),
                                                  it('Number of _Pages', 1023, field(1023))])]),
                ('F_ormat', [it('_Font...', 700, cmd(self.font)), ('sub', '_Align Text', [it('_Left', 603, align('left')), it('_Center', 604, align('center')),
                                                                                       it('_Right', 605, align('right'))]),
                             it('_Line, Fill and Color...', 400, cmd(self.colours))]),
                ('_Layout', [it('Bring to _Front', 203, order('front'), '<Control>f'), it('Send to _Back', 204, order('back'), '<Control>b'), '-',
                             ('sub', '_Align Objects', [it('_Left', 208, order('left')), it('_Right', 209, order('right')), it('_Top', 210, order('top')),
                                                        it('_Bottom', 211, order('bottom')), '-', it('_Horizontal Center', 212, order('hcenter')),
                                                        it('_Vertical Center', 213, order('vcenter'))]),
                             ('sub', '_Space Evenly', [it('_Across', 214, order('across')), it('_Down', 215, order('down'))]),
                             ('sub', '_Center On Page', [it('_Width', 216, order('width')), it('_Height', 217, order('height'))])]),
                ('_Help', [it('_Help Topics', 57666, self.help), '-', it('_Tips', 750, self.tips), '-',
                           it('_About Cover Page Editor', 57664, lambda: about(self.win, 'Fax Cover Page Editor', 'paneless-faxcover'))])]
        self.bar = mb.build(spec)
        self.vb.pack_start(self.bar, False, False, 0)
        self.items = {}
        self.walk(self.bar, [])
        for top in self.bar.get_children():
            top.get_submenu().connect('show', lambda *_: self.states())
            top.get_submenu().connect('deactivate', lambda *_: (self.tell(), self.states(True)))
        self.recent_item = self.items['File', 'Recent File']

    def walk(self, menu, way):
        """every item by its place, and its help in the status bar"""
        extra = {('View', 'Style Toolbar'): 20, ('View', 'Drawing Toolbar'): 21, ('View', 'Status Bar'): 59393, ('View', 'Grid Lines'): 22, ('Insert', 'Recipient'): 2110,
                 ('Insert', 'Sender'): 2111, ('Insert', 'Message'): 2112, ('Format', 'Align Text'): 2109, ('Layout', 'Align Objects'): 2113, ('Layout', 'Space Evenly'): 2107,
                 ('Layout', 'Center On Page'): 2108, ('File',): 2100, ('Edit',): 2101, ('View',): 2102, ('Insert',): 2103, ('Format',): 2104, ('Layout',): 2105, ('Help',): 2106}
        same = {('Align Text', 'Left'): 603, ('Align Text', 'Center'): 604, ('Align Text', 'Right'): 605, ('Align Objects', 'Left'): 208, ('Align Objects', 'Right'): 209,
                ('Recipient', 'Name'): 1001, ('Recipient', 'Fax Number'): 1002, ('Sender', 'Name'): 1012, ('Sender', 'Fax Number'): 1013}
        for m in menu.get_children():
            label = (m.get_label() or '').replace('_', '')
            if not label:
                continue
            here = way + [label]
            self.items[tuple(here)] = m
            n = extra.get(tuple(here)) or same.get(tuple(here[-2:])) or self.numbers.get(label)
            if n:
                m.connect('select', lambda _m, n=n: self.tell(tip(n)[0]))
                m.connect('deselect', lambda _m: self.tell())
            if m.get_submenu():
                self.walk(m.get_submenu(), here)

    def tell(self, text=''):
        self.status.set_text(text or S(M, 57345))

    def build_bars(self):
        def strips(n):
            pb = GdkPixbuf.Pixbuf.new_from_file('%s/img/faxcover-%d.png' % (SHARE, n))
            return pb, disabled_variant(pb)
        self.b = {}

        def fill_band(band, strip, items):
            for i, n, cb, toggle in items:
                if n is None:
                    band.gap(8)
                    continue
                self.b[n] = band.add_widget(TBButton(strip[0], strip[1], i, tip(n)[2], lambda _b, cb=cb: cb(), toggle))
                self.b[n].connect('enter-notify-event', lambda _w, _e, n=n: self.tell(tip(n)[0]))
                self.b[n].connect('leave-notify-event', lambda *_: self.tell())
        c = self.command
        gap = (0, None, None, False)
        one, two = strips(10), strips(11)
        self.bar1 = Band(31)
        fill_band(self.bar1, one, [(0, 57600, c(self.new), False), (1, 57601, c(self.open), False), (2, 57603, c(self.save), False), gap, (3, 57607, c(self.print_), False), gap,
                                   (4, 57635, self.cut, False), (5, 57634, self.copy, False), (6, 57637, self.paste, False), gap])
        names = sorted({f.get_name() for f in self.win.get_pango_context().list_families() if not f.get_name().startswith(('PANELESS ', '.'))}, key=str.lower)
        self.fonts, self.sizes = self.combo(names, 150, 650), self.combo(SIZES, 50, 651)
        self.bar1.add_widget(self.fonts)
        self.bar1.gap(8)
        self.bar1.add_widget(self.sizes)
        self.bar1.gap(8)
        fill_band(self.bar1, one, [(7, 600, lambda: self.flip('bold'), True), (8, 601, lambda: self.flip('italic'), True), (9, 602, lambda: self.flip('underline'), True), gap,
                                   (10, 603, lambda: self.set_style(align='left'), True), (11, 604, lambda: self.set_style(align='center'), True),
                                   (12, 605, lambda: self.set_style(align='right'), True)])
        self.bar2 = Band(31)
        fill_band(self.bar2, two, [(i, n, lambda k=k: self.take(k), True) for i, (n, k) in enumerate(TOOLS)] + [gap] +
                  [(7, 203, lambda: self.arrange('front'), False), (8, 204, lambda: self.arrange('back'), False), gap, (9, 214, lambda: self.arrange('across'), False),
                   (10, 215, lambda: self.arrange('down'), False), gap, (11, 208, lambda: self.arrange('left'), False), (12, 209, lambda: self.arrange('right'), False),
                   (13, 210, lambda: self.arrange('top'), False), (14, 211, lambda: self.arrange('bottom'), False)])
        self.vb.pack_start(self.bar1, False, False, 0)
        self.vb.pack_start(self.bar2, False, False, 0)
        end = Gtk.DrawingArea()
        a11y.decor(end)
        end.set_size_request(-1, 2)
        end.connect('draw', lambda w, cr: (hline(cr, 0, w.get_allocated_width(), 0, SHADOW), hline(cr, 0, w.get_allocated_width(), 1, HILIGHT)) and True)
        self.vb.pack_start(end, False, False, 0)

    def combo(self, items, width, n):
        c = Gtk.ComboBoxText.new_with_entry()
        for i in items:
            c.append_text(i)
        c.set_size_request(width, 21)
        c.set_valign(Gtk.Align.START)
        c.get_style_context().add_class('w2k-fmtcombo')
        c.w2k_field = c
        c.get_child().set_width_chars(1)
        c.set_focus_on_click(False)
        c.set_tooltip_text(tip(n)[2])
        a11y.name(c, tip(n)[2])
        a11y.name(c.get_child(), tip(n)[2])

        def chosen(*_):
            if not self.syncing:
                self.style_from_bar(c)
        c.connect('changed', lambda w: w.get_active() >= 0 and chosen())
        c.get_child().connect('activate', chosen)
        return c

    def style_from_bar(self, c):
        t = c.get_child().get_text().strip()
        if c is self.fonts:
            if t:
                self.set_style(font=t[:64])
        else:
            try:
                n = float(t)
            except ValueError:
                n = 0
            if not 3 <= n <= 280:
                message(self.win, APP, 'Please enter an integer between 3 and 280.', 'warning')
                return self.sync()
            self.set_style(size=max(4, round(n / .72)))
        self.area.grab_focus()

    def show_bar(self, k, on):
        w = {'style': self.bar1, 'drawing': self.bar2, 'status': self.status}[k] if hasattr(self, 'status') else None
        if w is not None:
            w.set_visible(on)
            self.sec[k] = '1' if on else '0'

    def show_grid(self, on):
        self.grid = on
        self.area.queue_draw()

    def command(self, cb):
        """what is being typed or drawn is finished first"""
        return lambda: (self.end_edit(), cb())[1]

    def states(self, all_on=False):
        """which menu items can do something; while no menu is open all are on, for a grey one's key would do nothing"""
        if all_on:
            for k in self.gray:
                self.items[k].set_sensitive(True)
            return
        s, many = bool(self.sel), len(self.sel)
        text = any(o['kind'] in ('text', 'prop') for o in self.sel)
        on = {('Edit', 'Undo'): bool(self.undo_list), ('Edit', 'Cut'): s, ('Edit', 'Copy'): s, ('Edit', 'Delete'): s, ('Format', 'Font...'): text, ('Format', 'Align Text'): text,
              ('Format', 'Line, Fill and Color...'): s, ('Layout', 'Bring to Front'): s, ('Layout', 'Send to Back'): s, ('Layout', 'Align Objects'): many > 1,
              ('Layout', 'Space Evenly'): many > 2, ('Layout', 'Center On Page'): s, ('Edit', 'Select All'): bool(self.doc['objects']),
              ('Edit', 'Paste'): self.can_paste(), ('Insert', 'Message', 'Note'): not any(o.get('field') == 'note' and o['kind'] == 'prop' for o in self.doc['objects'])}
        self.gray = list(on)
        for k, v in on.items():
            self.items[k].set_sensitive(v)

    def sync(self):
        """the bars show the selected object"""
        s, many = bool(self.sel), len(self.sel)
        texts = [o for o in self.sel if o['kind'] in ('text', 'prop')]
        look = texts[0] if texts else self.last_style
        self.syncing = True
        self.fonts.get_child().set_text(look['font'])
        self.sizes.get_child().set_text(str(round(look['size'] * .72)))
        self.syncing = False
        for n, on in ((600, look['bold']), (601, look['italic']), (602, look['underline']), (603, look['align'] == 'left'), (604, look['align'] == 'center'), (605, look['align'] == 'right')):
            self.b[n].set_checked(on)
        for n, k in TOOLS:
            self.b[n].set_checked(self.tool == k)
        for n, on in ((57635, s), (57634, s), (203, s), (204, s), (214, many > 2), (215, many > 2), (208, many > 1), (209, many > 1), (210, many > 1), (211, many > 1)):
            self.b[n].set_enabled(on)
        if s:
            r = self.around(self.sel)
            self.numbers_shown(r[0], r[1], r[2] - r[0], r[3] - r[1])
        self.area.queue_draw()

    def numbers_shown(self, x, y, w=None, h=None):
        pw, ph = faxcov.size(self.doc)
        self.status.show_size('%d, %d' % (x + pw / 2, y + ph / 2), '' if w is None else '%d x %d' % (w, h))

    # ------------------------------------------------------------------------------------------- the page
    def lay_out(self):
        pw, ph = (round(v * Z) for v in faxcov.size(self.doc))
        a = self.sw.get_allocation()
        w, h = max(pw + 2 * GRAY, a.width - 4), max(ph + 2 * GRAY, a.height - 4)
        self.left = max(GRAY, (w - pw) // 2)
        if self.area.get_size_request() != (w, h):
            GLib.idle_add(lambda: self.area.set_size_request(w, h))
        self.area.queue_draw()

    left, gray = GRAY, ()

    def centre(self):
        pw, ph = faxcov.size(self.doc)
        return self.left + pw * Z / 2, GRAY + ph * Z / 2

    def units(self, ev):
        cx, cy = self.centre()
        return (ev.x - cx) / Z, (ev.y - cy) / Z

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, (.5, .5, .5))
        pw, ph = faxcov.size(self.doc)
        x, y = self.left, GRAY
        fill(cr, x + 3, y + 3, round(pw * Z), round(ph * Z), (0, 0, 0))
        fill(cr, x - 1, y - 1, round(pw * Z) + 2, round(ph * Z) + 2, (0, 0, 0))
        fill(cr, x, y, round(pw * Z), round(ph * Z), (1, 1, 1))
        cx, cy = self.centre()
        cr.save()
        cr.translate(cx, cy)
        if self.grid:
            cr.set_source_rgb(0, 0, .5)
            cr.set_line_width(1)
            for dots, steps in (([1, 2], range(-700, 701, 25)), ([], (0,))):
                cr.set_dash(dots)
                for v in steps:
                    p = round(v * Z) + .5
                    if abs(v) < pw / 2:
                        cr.move_to(p, -ph * Z / 2)
                        cr.line_to(p, ph * Z / 2)
                    if abs(v) < ph / 2:
                        cr.move_to(-pw * Z / 2, p)
                        cr.line_to(pw * Z / 2, p)
                cr.stroke()
            cr.set_dash([])
        cr.restore()
        import cairo
        k = w.get_scale_factor()                                   # drawn as the fax is drawn, then shown: straight on the screen, cairo loses a word now and then
        im = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, round(pw * Z)) * k, max(1, round(ph * Z)) * k)
        im.set_device_scale(k, k)
        c = cairo.Context(im)
        c.translate(cx - x, cy - y)
        c.scale(Z, Z)
        for o in self.doc['objects']:
            if self.edit and o is self.edit[0]:
                continue
            faxcov.draw_object(c, o)
        cr.set_source_surface(im, x, y)
        cr.paint()
        cr.set_line_width(1)
        for o in self.doc['objects']:
            if o['kind'] in ('text', 'prop') and not o['pen']:                 # a frame without a border: shown while the page is edited
                self.dash(cr, rect(o), (.6, .6, .6))
        for o in self.sel:
            if self.edit and o is self.edit[0]:
                continue
            for hx, hy in self.handles(o).values():
                fill(cr, hx - HAND, hy - HAND, 2 * HAND, 2 * HAND, (0, 0, 0))
        if self.drag and self.drag['how'] == 'band':
            (x0, y0), (x1, y1) = self.drag['from'], self.drag['to']
            self.dash(cr, (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), (0, 0, 0))
        return True

    def dash(self, cr, r, c):
        cx, cy = self.centre()
        x0, y0, x1, y1 = (round(v * Z + d) + .5 for v, d in zip(r, (cx, cy, cx, cy)))
        cr.set_source_rgb(*c)
        cr.set_dash([1, 1])
        cr.rectangle(x0, y0, x1 - x0, y1 - y0)
        cr.stroke()
        cr.set_dash([])

    def handles(self, o):
        cx, cy = self.centre()
        if o['kind'] == 'line':
            x, y = o['x'], -o['y']
            return {'a': (round(cx + x * Z), round(cy + y * Z)), 'b': (round(cx + (x + o['w']) * Z), round(cy + (y + o['h']) * Z))}
        x0, y0, x1, y1 = rect(o)
        out = {}
        for ky, y in (('n', y0), ('', (y0 + y1) / 2), ('s', y1)):
            for kx, x in (('w', x0), ('', (x0 + x1) / 2), ('e', x1)):
                if ky + kx:
                    out[ky + kx] = (round(cx + x * Z), round(cy + y * Z))
        return out

    def at(self, ux, uy):
        """the uppermost object there"""
        for o in reversed(self.doc['objects']):
            x0, y0, x1, y1 = rect(o)
            if not (x0 - 4 <= ux <= x1 + 4 and y0 - 4 <= uy <= y1 + 4):
                continue
            if o['kind'] == 'line':
                n = max(1e-6, (o['w'] ** 2 + o['h'] ** 2) ** .5)
                if abs(o['w'] * (uy + o['y']) - o['h'] * (ux - o['x'])) / n > 5:
                    continue
            return o
        return None

    @staticmethod
    def around(objects):
        rs = [rect(o) for o in objects]
        return min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)

    # ------------------------------------------------------------------------------------------- mouse and keyboard
    def press(self, _w, ev):
        self.area.grab_focus()
        ux, uy = self.units(ev)
        ctrl, shift = ev.state & Gdk.ModifierType.CONTROL_MASK, ev.state & Gdk.ModifierType.SHIFT_MASK
        if self.edit:
            self.end_edit()
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            if self.poly:
                return self.end_poly()
            o = self.at(ux, uy)
            if ev.button == 1 and o is not None and o['kind'] == 'text':
                self.begin_edit(o)
            return True
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        if ev.button == 3 and not (ctrl and shift):
            o = self.at(ux, uy)
            if o is None:
                self.sel = []
            elif not any(x is o for x in self.sel):
                self.sel = [o]
            self.sync()
            self.context(ev, o is not None)
            return True
        if ev.button not in (1, 3):
            return False
        if self.poly:
            self.poly['points'].append([round(ux), round(-uy)])
            self.area.queue_draw()
            return True
        if self.tool != 'select' and ev.button == 1:
            self.keep()
            o = faxcov.thing(self.tool, round(ux), round(-uy), 0, 0)
            if self.tool == 'text':
                o.update(self.last_style)
            if self.tool == 'poly':
                o['points'] = [[round(ux), round(-uy)], [round(ux), round(-uy)]]
                self.poly = o
                self.tell(S(M, 3013))
            self.doc['objects'].append(o)
            self.sel = [o]
            if self.tool != 'poly':
                self.drag = {'how': 'new', 'o': o, 'from': (ux, uy), 'to': (ux, uy)}
            self.sync()
            return True
        for o in self.sel if len(self.sel) == 1 else ():
            for k, (hx, hy) in self.handles(o).items():
                if abs(ev.x - hx) <= HAND + 1 and abs(ev.y - hy) <= HAND + 1 and ev.button == 1:
                    self.drag = {'how': 'size', 'k': k, 'o': o, 'was': copy.deepcopy(o), 'from': (ux, uy), 'moved': False}
                    return True
        o = self.at(ux, uy)
        if o is None:
            if not ctrl:
                self.sel = []
            self.drag = {'how': 'band', 'from': (ux, uy), 'to': (ux, uy)}
        else:
            mine = any(x is o for x in self.sel)
            if ctrl and shift:
                if not mine:
                    self.sel = [o]
                self.keep()
                new = [copy.deepcopy(x) for x in self.sel if x.get('field') != 'note' or x['kind'] != 'prop']
                self.doc['objects'] += new
                self.sel = new
                self.drag = {'how': 'move', 'last': (ux, uy), 'kept': True}
            elif ctrl:
                self.sel = [x for x in self.sel if x is not o] if mine else self.sel + [o]
            else:
                if not mine:
                    self.sel = [o]
                self.drag = {'how': 'move', 'last': (ux, uy), 'kept': False}
        self.sync()
        return True

    def motion(self, _w, ev):
        ux, uy = self.units(ev)
        shift = ev.state & Gdk.ModifierType.SHIFT_MASK
        d = self.drag
        if self.poly:
            self.poly['points'][-1] = [round(ux), round(-uy)]
            self.area.queue_draw()
        if d is None:
            if not self.sel:
                self.numbers_shown(ux, uy)
            self.pointer(ev)
            return True
        if d['how'] == 'band':
            d['to'] = (ux, uy)
            self.area.queue_draw()
        elif d['how'] == 'new':
            o, (x0, y0) = d['o'], d['from']
            w, h = ux - x0, uy - y0
            if shift:
                if o['kind'] == 'line':
                    w, h = (w, 0) if abs(w) > 2.4 * abs(h) else (0, h) if abs(h) > 2.4 * abs(w) else (w, abs(w) * (1 if h > 0 else -1))
                else:
                    m = max(abs(w), abs(h))
                    w, h = m * (1 if w >= 0 else -1), m * (1 if h >= 0 else -1)
            if o['kind'] == 'line':
                o['w'], o['h'] = round(w), round(h)
            else:
                o['x'], o['y'], o['w'], o['h'] = round(min(x0, x0 + w)), round(-min(y0, y0 + h)), round(abs(w)), round(abs(h))
            self.sync()
        elif d['how'] == 'move':
            dx, dy = round(ux - d['last'][0]), round(uy - d['last'][1])
            if dx or dy:
                if not d['kept']:
                    if abs(dx) < 3 and abs(dy) < 3:
                        return True
                    self.keep()
                    d['kept'] = True
                for o in self.sel:
                    move(o, dx, dy)
                d['last'] = (d['last'][0] + dx, d['last'][1] + dy)
                self.sync()
        elif d['how'] == 'size':
            o = d['o']
            if not d['moved']:
                self.keep()
                d['moved'] = True
            x, y = round(ux), round(uy)
            if o['kind'] == 'line':
                w = d['was']
                a, b = [w['x'], -w['y']], [w['x'] + w['w'], -w['y'] + w['h']]
                if d['k'] == 'a':
                    a = [x, y]
                else:
                    b = [x, y]
                o['x'], o['y'], o['w'], o['h'] = a[0], -a[1], b[0] - a[0], b[1] - a[1]
            else:
                r = list(rect(d['was']))
                if 'w' in d['k']:
                    r[0] = min(x, r[2] - 4)
                if 'e' in d['k']:
                    r[2] = max(x, r[0] + 4)
                if 'n' in d['k']:
                    r[1] = min(y, r[3] - 4)
                if 's' in d['k']:
                    r[3] = max(y, r[1] + 4)
                o.update(copy.deepcopy(d['was']))
                scale(o, rect(d['was']), r)
            self.sync()
        return True

    def pointer(self, ev):
        k = None
        if self.tool == 'text':
            k = 'text'
        elif self.tool != 'select':
            k = 'crosshair'
        else:
            for o in self.sel if len(self.sel) == 1 else ():
                for h, (hx, hy) in self.handles(o).items():
                    if abs(ev.x - hx) <= HAND + 1 and abs(ev.y - hy) <= HAND + 1:
                        k = {'n': 'ns-resize', 's': 'ns-resize', 'e': 'ew-resize', 'w': 'ew-resize', 'nw': 'nwse-resize', 'se': 'nwse-resize', 'ne': 'nesw-resize', 'sw': 'nesw-resize'}.get(h, 'move')
            if k is None and any(x is self.at(*self.units(ev)) for x in self.sel):
                k = 'move'
        self.area.get_window().set_cursor(Gdk.Cursor.new_from_name(self.area.get_display(), k or 'default'))

    def release(self, _w, _ev):
        d, self.drag = self.drag, None
        if d is None:
            return True
        if d['how'] == 'band':
            (x0, y0), (x1, y1) = d['from'], d['to']
            x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            for o in self.doc['objects']:
                a, b, c, e = rect(o)
                if x0 <= a and c <= x1 and y0 <= b and e <= y1 and not any(o is s for s in self.sel):
                    self.sel.append(o)
        elif d['how'] == 'new':
            o = d['o']
            if o['kind'] == 'text' and (o['w'] < 10 or o['h'] < 10):
                o['w'], o['h'] = max(o['w'], 200), max(o['h'], round(o['size'] * 1.6))
            self.take('select')
            if o['kind'] != 'text' and abs(o['w']) < 3 and abs(o['h']) < 3:
                self.forget()
            elif o['kind'] == 'text':
                self.begin_edit(o)
        self.sync()
        return True

    def end_poly(self):
        o, self.poly = self.poly, None
        pts = [p for n, p in enumerate(o['points']) if n == 0 or abs(p[0] - o['points'][n - 1][0]) + abs(p[1] - o['points'][n - 1][1]) > 2]
        o['points'] = pts
        self.take('select')
        self.tell()
        if len(pts) < 3:
            self.forget()
        else:
            x0, y0, x1, y1 = rect(o)
            o['x'], o['y'], o['w'], o['h'] = x0, -y0, x1 - x0, y1 - y0
        self.sync()
        return True

    def key(self, _w, ev):
        k, ctrl = ev.keyval, ev.state & Gdk.ModifierType.CONTROL_MASK
        step = {Gdk.KEY_Left: (-1, 0), Gdk.KEY_Right: (1, 0), Gdk.KEY_Up: (0, -1), Gdk.KEY_Down: (0, 1)}.get(k)
        if step and self.sel:
            if self.doing != 'arrows':
                self.keep()
                self.doing = 'arrows'
            for o in self.sel:
                move(o, step[0] * (1 if ctrl else 5), step[1] * (1 if ctrl else 5))
            self.sync()
            return True
        if k in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) and self.doc['objects']:
            obs, back = self.doc['objects'], k == Gdk.KEY_ISO_Left_Tab
            n = next((i for i, o in enumerate(obs) if self.sel and o is self.sel[-1]), -1 if not back else 0)
            self.sel = [obs[(n + (-1 if back else 1)) % len(obs)]]
            self.sync()
            return True
        if k == Gdk.KEY_Escape:
            if self.poly:
                self.poly = None
                self.forget()
            self.sel = []
            self.take('select')
            return True
        if k == Gdk.KEY_Return and len(self.sel) == 1 and self.sel[0]['kind'] == 'text':
            self.begin_edit(self.sel[0])
            return True
        return False

    def context(self, ev, on_object):
        m = Gtk.Menu()

        def add(n, cb, sub=None):
            i = Gtk.MenuItem.new_with_mnemonic(S(M, n).replace('&', '_'))
            if sub:
                i.set_submenu(sub)
            elif cb:
                i.connect('activate', lambda *_: cb())
            m.append(i)
            return i
        if on_object:
            text = any(o['kind'] in ('text', 'prop') for o in self.sel)
            add(2400, self.cut)
            add(2401, self.copy)
            add(2402, self.paste).set_sensitive(self.can_paste())
            m.append(Gtk.SeparatorMenuItem())
            add(2403, self.font).set_sensitive(text)
            sub = Gtk.Menu()
            for n, a in ((2405, 'left'), (2406, 'center'), (2407, 'right')):
                i = Gtk.MenuItem.new_with_mnemonic(S(M, n).replace('&', '_'))
                i.connect('activate', lambda *_, a=a: self.set_style(align=a))
                sub.append(i)
            add(2404, None, sub).set_sensitive(text)
            add(2408, self.colours)
            m.append(Gtk.SeparatorMenuItem())
            add(2409, lambda: self.arrange('front'))
            add(2410, lambda: self.arrange('back'))
        else:
            for n, k in ((2411, 'Style Toolbar'), (2412, 'Drawing Toolbar'), (2413, 'Status Bar'), (2414, 'Grid Lines')):
                it = self.items['View', k]
                i = Gtk.CheckMenuItem.new_with_mnemonic(S(M, n).replace('&', '_'))
                i.set_active(it.get_active())
                i.connect('toggled', lambda _i, it=it: it.set_active(not it.get_active()))
                m.append(i)
            m.append(Gtk.SeparatorMenuItem())
            add(2402, self.paste).set_sensitive(self.can_paste())
        m.show_all()
        m.attach_to_widget(self.area)
        m.popup_at_pointer(ev)

    # ------------------------------------------------------------------------------------------- changes
    doing = None

    def keep(self):
        """before a change"""
        self.undo_list.append((copy.deepcopy(self.doc['objects']), [i for i, o in enumerate(self.doc['objects']) if any(o is s for s in self.sel)]))
        del self.undo_list[:-60]
        self.dirty, self.doing = True, None

    def forget(self):
        """the change that was just begun did not happen"""
        self.undo()

    def undo(self):
        self.end_edit()
        if not self.undo_list:
            return message(self.win, APP, S(M, 3012), 'info')
        obs, sel = self.undo_list.pop()
        self.doc['objects'] = obs
        self.sel = [obs[i] for i in sel]
        self.doing = None
        self.dirty = True
        self.sync()

    def take(self, tool):
        self.end_edit()
        self.tool = tool
        self.sync()

    def set_style(self, **k):
        texts = [o for o in self.sel if o['kind'] in ('text', 'prop')]
        if self.edit:
            texts = [self.edit[0]]
        if texts:
            self.keep()
            for o in texts:
                o.update(k)
            if self.edit:
                self.dress()
        else:
            self.last_style.update(k)
        self.sync()

    def flip(self, k):
        texts = [o for o in self.sel if o['kind'] in ('text', 'prop')]
        self.set_style(**{k: not (texts[0] if texts else self.last_style)[k]})

    def arrange(self, how):
        obs, sel = self.doc['objects'], self.sel
        if not sel:
            return
        self.keep()
        mine = [o for o in obs if any(o is s for s in sel)]
        rest = [o for o in obs if not any(o is s for s in sel)]
        x0, y0, x1, y1 = self.around(sel)
        first = rect(sel[0])
        if how == 'front':
            self.doc['objects'] = rest + mine
        elif how == 'back':
            self.doc['objects'] = mine + rest
        elif how in ('width', 'height'):
            for o in sel:
                move(o, *((-(x0 + x1) / 2, 0) if how == 'width' else (0, -(y0 + y1) / 2)))
        elif how in ('across', 'down'):
            i = 0 if how == 'across' else 1
            s = sorted(sel, key=lambda o: rect(o)[i])
            room = (rect(s[-1])[i] - rect(s[0])[i + 2] - sum(rect(o)[i + 2] - rect(o)[i] for o in s[1:-1])) / max(1, len(s) - 1)
            at = rect(s[0])[i + 2] + room
            for o in s[1:-1]:
                r = rect(o)
                move(o, *((at - r[0], 0) if i == 0 else (0, at - r[1])))
                at += r[i + 2] - r[i] + room
        else:
            for o in sel:
                r = rect(o)
                move(o, *{'left': (first[0] - r[0], 0), 'right': (first[2] - r[2], 0), 'top': (0, first[1] - r[1]), 'bottom': (0, first[3] - r[3]),
                          'hcenter': (0, (first[1] + first[3] - r[1] - r[3]) / 2), 'vcenter': ((first[0] + first[2] - r[0] - r[2]) / 2, 0)}[how])
        self.sync()

    def insert_field(self, n):
        """the caption and, right of it, the frame that the fax program fills"""
        self.end_edit()
        word, shown = faxcov.FIELDS[n]
        if word == 'note' and any(o['kind'] == 'prop' and o['field'] == 'note' for o in self.doc['objects']):
            return
        self.keep()
        a = self.sw.get_vadjustment().get_value() + self.sw.get_vadjustment().get_page_size() / 2
        y = -(a - self.centre()[1]) / Z
        s = dict(self.last_style, align='left')
        h = round(s['size'] * 1.7)
        cap = faxcov.thing('text', -200, round(y), 110, h, **dict(s, text=S(M, 2002 + 2 * (n - 1001)), bold=True))
        val = faxcov.thing('prop', -90, round(y), 260, h * 6 if word == 'note' else h, **dict(s, text=shown, field=word))
        while any(o['kind'] == 'text' and abs(o['x'] - cap['x']) < 4 and abs(o['y'] - cap['y']) < 4 for o in self.doc['objects']):
            move(cap, 0, h)
            move(val, 0, h)
        self.doc['objects'] += [cap, val]
        self.sel = [cap, val]
        self.sync()
        self.area.grab_focus()

    def delete(self):
        if self.edit:
            return self.edit[1].emit('delete-from-cursor', Gtk.DeleteType.CHARS, 1)
        if self.sel:
            self.keep()
            self.doc['objects'] = [o for o in self.doc['objects'] if not any(o is s for s in self.sel)]
            self.sel = []
            self.sync()

    def select_all(self):
        if self.edit:
            return self.edit[1].emit('select-all', True)
        self.sel = list(self.doc['objects'])
        self.sync()

    # ---- text typed into its frame
    def begin_edit(self, o):
        self.end_edit()
        tv = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        tv.get_style_context().add_class('w2k-cover')
        a11y.name(tv, 'Text')
        self.edit = (o, tv, o['text'])
        tv.get_buffer().set_text(o['text'])
        cx, cy = self.centre()
        x0, y0, x1, y1 = rect(o)
        tv.set_size_request(max(20, round((x1 - x0) * Z)), max(16, round((y1 - y0) * Z)))
        self.fixed.put(tv, round(cx + x0 * Z), round(cy + y0 * Z))
        self.dress()
        tv.connect('key-press-event', lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (self.end_edit(), self.area.grab_focus()) and True)
        tv.show()
        tv.grab_focus()
        self.area.queue_draw()

    def dress(self):
        """the frame's letters in the field where they are typed"""
        o, tv, _t = self.edit
        name = json.dumps(o['font'])                               # checked letters only (faxcov), quoted for the style sheet
        p = Gtk.CssProvider()
        p.load_from_data(('textview { font-family: %s; font-size: %.2fpx; font-weight: %s; font-style: %s; }' % (
            name, o['size'] * Z, 'bold' if o['bold'] else 'normal', 'italic' if o['italic'] else 'normal')).encode())
        c = tv.get_style_context()
        if getattr(tv, 'look', None):
            c.remove_provider(tv.look)
        c.add_provider(p, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        tv.look = p
        tv.set_justification({'left': Gtk.Justification.LEFT, 'center': Gtk.Justification.CENTER, 'right': Gtk.Justification.RIGHT}[o['align']])

    def end_edit(self):
        if not self.edit:
            return
        o, tv, was = self.edit
        b = tv.get_buffer()
        text = b.get_text(b.get_start_iter(), b.get_end_iter(), False)[:20000]
        self.edit = None
        self.fixed.remove(tv)
        if text != was:
            self.keep()
            o['text'] = text
        if not text.strip():                                        # an empty frame is not kept
            self.doc['objects'] = [x for x in self.doc['objects'] if x is not o]
            self.sel = []
        self.sync()

    # ---- Clipboard
    def clip(self):
        return Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)

    def can_paste(self):
        c = self.clip()
        ok, targets = c.wait_for_targets()
        return ok and any(t.name() == TARGET for t in targets) or c.wait_is_image_available() or c.wait_is_text_available()

    def copy(self):
        if self.edit:
            return self.edit[1].emit('copy-clipboard')
        if not self.sel:
            return
        obs = [o for o in self.doc['objects'] if any(o is s for s in self.sel)]
        data = json.dumps(dict(faxcov.new(), objects=obs)).encode()
        text = '\r\n'.join(faxcov.words(o) for o in obs if o['kind'] in ('text', 'prop'))
        self.clip().clear()
        self.owner = Gtk.Invisible()
        sel = Gdk.SELECTION_CLIPBOARD
        Gtk.selection_clear_targets(self.owner, sel)
        Gtk.selection_add_target(self.owner, sel, Gdk.Atom.intern(TARGET, False), 1)
        if text:
            for t in ('UTF8_STRING', 'text/plain;charset=utf-8', 'STRING'):
                Gtk.selection_add_target(self.owner, sel, Gdk.Atom.intern(t, False), 2)

        def give(_w, d, info, _t):
            if info == 1:
                d.set(Gdk.Atom.intern(TARGET, False), 8, data)
            else:
                d.set_text(text, -1)
        self.owner.connect('selection-get', give)
        Gtk.selection_owner_set(self.owner, sel, Gtk.get_current_event_time())

    def cut(self):
        if self.edit:
            return self.edit[1].emit('cut-clipboard')
        self.copy()
        self.delete()

    def paste(self):
        if self.edit:
            return self.edit[1].emit('paste-clipboard')
        c = self.clip()
        d = c.wait_for_contents(Gdk.Atom.intern(TARGET, False))
        new = []
        if d is not None and d.get_length() > 0:
            try:
                new = faxcov.checked(json.loads(bytes(d.get_data()).decode()))['objects']
            except (ValueError, TypeError, faxcov.BadCover):
                return
            if any(o['kind'] == 'prop' and o['field'] == 'note' for o in self.doc['objects']):
                new = [o for o in new if o['kind'] != 'prop' or o['field'] != 'note']
            for o in new:
                move(o, 10, 10)
        elif c.wait_is_image_available():
            pb = c.wait_for_image()
            if pb is None:
                return
            f = min(1, 1600 / max(pb.get_width(), pb.get_height()))
            if f < 1:
                pb = pb.scale_simple(max(1, int(pb.get_width() * f)), max(1, int(pb.get_height() * f)), 2)
            png = pb.save_to_bufferv('png', [], [])[1]
            w, h = pb.get_width() / Z, pb.get_height() / Z
            f = min(1, faxcov.size(self.doc)[0] * .8 / w, faxcov.size(self.doc)[1] * .8 / h)
            new = [faxcov.thing('image', round(-w * f / 2), round(h * f / 2), round(w * f), round(h * f), pen=False, png=base64.b64encode(bytes(png)).decode())]
        else:
            t = c.wait_for_text()
            if t:
                new = [faxcov.thing('text', -200, 0, 400, round(self.last_style['size'] * 1.7) * min(20, t.count('\n') + 1), **dict(self.last_style, text=t.replace('\r', '')[:20000]))]
        if new:
            self.keep()
            self.doc['objects'] += new
            self.sel = new
            self.sync()

    # ------------------------------------------------------------------------------------------- dialogs
    def font(self):
        texts = [o for o in self.sel if o['kind'] in ('text', 'prop')]
        o = texts[0] if texts else self.last_style
        f = fontdlg.choose(self.win, {'Font': o['font'], 'Size': round(o['size'] * .72), 'Bold': o['bold'], 'Italic': o['italic'], 'Underline': o['underline'],
                                      'Strikeout': o['strike'], 'TextColor': tuple(int(o['ink'][i:i + 2], 16) for i in (1, 3, 5))})
        if f:
            self.set_style(font=f['Font'], size=max(4, min(400, round(f['Size'] / .72))), bold=bool(f['Bold']), italic=bool(f['Italic']), underline=bool(f['Underline']),
                           strike=bool(f['Strikeout']), ink='#%02x%02x%02x' % tuple(int(v) for v in f['TextColor'][:3]))

    def colours(self):
        if not self.sel:
            return
        o = self.sel[0]
        texts = [x for x in self.sel if x['kind'] in ('text', 'prop')]
        d = dialog(self.win, M, '101')
        p = d.page
        p.hide(4006)                                              # a letter one unit wide, only there for its underlined f
        p.check(4000, o['pen'])
        p.combo(4001, [str(n) for n in range(1, 13)])
        p.w[4001].get_child().set_text(str(round(o['width'])))
        for cid, c in ((4002, o['colour']), (4007, o['fill'] or '#ffffff'), (4008, texts[0]['ink'] if texts else '#000000')):
            p.combo(cid, [(v, n) for n, v in COLOURS] + ([] if c in [v for _n, v in COLOURS] else [(c, c)]), c)
            self.swatch(p.w[cid])
        p.check(4005 if o['fill'] else 4004, True)
        p.sensitive(4008, bool(texts))
        p.sensitive(118, bool(texts))
        only_line = all(x['kind'] in ('line', 'image') for x in self.sel)

        def greys(*_):
            for cid in (131, 4001, 132, 4002):
                p.sensitive(cid, p.check(4000))
            p.sensitive(4007, p.check(4005))
        for cid in (4000, 4004, 4005):
            p.w[cid].connect('toggled', greys)
        d.show_all()
        greys()
        if only_line:
            for cid in (119, 4004, 4005, 4007):
                p.sensitive(cid, False)
        while d.run() == Gtk.ResponseType.OK:
            t = p.w[4001].get_child().get_text().strip()
            if p.check(4000) and not (t.isdigit() and int(t) <= 72):
                message(d, APP, S(M, 2115), 'warning')
                continue
            self.keep()
            for x in self.sel:
                x['pen'] = p.check(4000) and x['kind'] != 'image'
                if x['pen']:
                    x['width'], x['colour'] = int(t), p.w[4002].get_active_id()
                if x['kind'] not in ('line', 'image'):
                    x['fill'] = p.w[4007].get_active_id() if p.check(4005) else None
                if x['kind'] in ('text', 'prop'):
                    x['ink'] = p.w[4008].get_active_id()
            break
        d.destroy()
        self.sync()

    @staticmethod
    def swatch(cb):
        """a box of the colour before its name, in the list and in the closed field"""
        pic = Gtk.CellRendererPixbuf(xpad=0, ypad=0)
        pic.set_fixed_size(24, 13)
        pic.set_alignment(0, 0)
        made = {}

        def box(c, w=24, h=13):
            if c not in made:
                s = made[c] = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
                cr = cairo.Context(s)
                fill(cr, 0, 0, 21, 13, (0, 0, 0))
                fill(cr, 1, 1, 19, 11, tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))
            return made[c]
        cb.pack_start(pic, False)
        cb.reorder(pic, 0)
        cb.set_cell_data_func(pic, lambda _l, r, m, it, *_: r.set_property('surface', box(m[it][1])))
        ent = cb.get_child()
        if isinstance(ent, Gtk.Entry):
            fontdlg.simple_combo_css()
            ent.get_style_context().add_class('w2k-swatch')
            ent.connect_after('draw', lambda _w, cr: (cr.set_source_surface(box(cb.get_active_id() or '#000000'), 4, 4), cr.paint()) and False)

    def tips(self):
        d = dialog(self.win, M, '99')
        p = d.page
        self.tip_no = int(self.sec.get('tip', '0')) % 11 if self.sec.get('tip', '0').isdigit() else 0
        p.check(124, self.sec.get('tips', '1') == '1')
        a11y.name(p.w[131], 'Tip')
        p.text(129, S(M, 2999))

        def show(step=0):
            self.tip_no = (self.tip_no + step) % 11
            p.text(123, S(M, 2501 + self.tip_no).replace('\\n', '\n'))
        p.click(80, lambda *_: show(-1))
        p.click(81, lambda *_: show(1))
        d.show_all()
        show()
        d.run()
        self.sec['tip'] = str((self.tip_no + 1) % 11)
        self.sec['tips'] = '1' if p.check(124) else '0'
        d.destroy()
        self.store_ini()

    def help(self):
        import subprocess
        subprocess.Popen(['paneless-help', 'fcpe_cover_page_overview.htm'], start_new_session=True)

    # ------------------------------------------------------------------------------------------- files
    def titled(self):
        self.win.set_title('%s - %s' % (os.path.basename(self.path) if self.path else UNTITLED, NAME))

    def may_leave(self):
        self.end_edit()
        if not self.dirty:
            return True
        r = message(self.win, APP, 'Save changes to %s?' % (os.path.basename(self.path) if self.path else UNTITLED), 'warning', ('Yes', 'No', 'Cancel'))
        return self.save() if r == 'Yes' else r == 'No'

    def start(self, doc, path):
        self.doc, self.path, self.dirty, self.sel, self.undo_list, self.poly = doc, path, False, [], [], None
        self.lay_out()
        self.titled()
        self.take('select')

    def new(self):
        if self.may_leave():
            self.start(faxcov.new(), None)

    def open(self):
        if self.may_leave():
            a = filetools.file_dialog(self.win, False, FILTERS, folder=os.path.dirname(self.path) if self.path else faxcore.COMMON)
            if a:
                self.open_path(a.path)

    def open_path(self, path):
        name = filetools.shown_path(path)
        try:
            doc = faxcov.load(path)
        except FileNotFoundError:
            message(self.win, APP, S(M, 2520).replace('\\n', '\n').replace('%s', name).strip(), 'warning')
            return False
        except OSError as e:
            message(self.win, APP, '%s\n%s' % (name, e.strerror or e), 'warning')
            return False
        except faxcov.BadCover:
            message(self.win, APP, S(M, 2213).replace('\\n', '').replace('%s', name), 'warning')
            return False
        self.start(doc, path)
        self.remember(path)
        return True

    def save(self):
        return self.store(self.path) if self.path else self.save_as()

    def save_as(self):
        folder = os.path.dirname(self.path) if self.path and os.access(os.path.dirname(self.path), os.W_OK) else faxcore.personal()
        if not self.path or folder == faxcore.personal():
            os.makedirs(faxcore.personal(), exist_ok=True)
        a = filetools.file_dialog(self.win, True, FILTERS, folder=folder, name=os.path.basename(self.path) if self.path else 'Cover Page.cov')
        if not a:
            return False
        return self.store(a.path if a.path.lower().endswith('.cov') else a.path + '.cov')

    def store(self, path):
        self.end_edit()
        if not any(o['kind'] == 'prop' for o in self.doc['objects']) and message(self.win, APP, S(M, 3000), 'warning', ('Yes', 'No')) != 'Yes':
            return False
        try:
            faxcov.save(self.doc, path)
        except OSError as e:
            message(self.win, APP, '%s\n%s' % (filetools.shown_path(path), 'Access is denied.' if isinstance(e, PermissionError) else e.strerror or e), 'error')
            return False
        self.path, self.dirty = path, False
        self.titled()
        self.remember(path)
        return True

    def names(self):
        return [v for v in (self.sec.get('file%d' % n) for n in range(1, 5)) if v]

    def remember(self, path):
        for n, v in enumerate(([path] + [v for v in self.names() if v != path])[:4]):
            self.sec['file%d' % (n + 1)] = v
        self.store_ini()
        self.recent()

    def recent(self):
        """the last four files, in the place of "Recent File\""""
        menu, first = self.recent_item.get_parent(), self.recent_item
        for i in getattr(self, 'recents', []):
            i.destroy()
        self.recents, names = [], self.names()
        first.set_visible(not names)
        first.set_sensitive(False)
        at = menu.get_children().index(first)
        for n, v in enumerate(names):
            i = Gtk.MenuItem.new_with_mnemonic('_%d %s' % (n + 1, os.path.basename(v).replace('_', '__')))
            i.connect('activate', lambda _i, v=v: self.may_leave() and self.open_path(v))
            i.connect('select', lambda _i: self.tell(S(M, 57616)))
            i.connect('deselect', lambda _i: self.tell())
            menu.insert(i, at + 1 + n)
            i.show()
            self.recents.append(i)

    def store_ini(self):
        try:
            save_ini('faxcover', self.ini)
        except OSError:
            pass

    def on_close(self, *_):
        if not self.may_leave():
            return True
        filetools.remember_place(self.win, self.sec)
        self.store_ini()
        return False

    # ------------------------------------------------------------------------------------------- printing
    def setup(self):
        s = self.page or Gtk.PageSetup()
        s.set_paper_size(Gtk.PaperSize.new({'letter': 'na_letter', 'legal': 'na_legal', 'a4': 'iso_a4'}[self.doc['paper']]))
        s.set_orientation(Gtk.PageOrientation.LANDSCAPE if self.doc['landscape'] else Gtk.PageOrientation.PORTRAIT)
        return s

    def page_setup(self):
        s = self.page = Gtk.print_run_page_setup_dialog(self.win, self.setup(), Gtk.PrintSettings())
        u = Gtk.Unit.INCH
        w, h = sorted((s.get_paper_size().get_width(u), s.get_paper_size().get_height(u)))
        paper = 'legal' if h > 12.5 else 'a4' if w < 8.4 and h > 11.2 else 'letter'
        land = s.get_orientation() in (Gtk.PageOrientation.LANDSCAPE, Gtk.PageOrientation.REVERSE_LANDSCAPE)
        if (paper, land) != (self.doc['paper'], self.doc['landscape']):
            self.doc['paper'], self.doc['landscape'], self.dirty = paper, land, True
            self.lay_out()

    def sheet(self, cr):
        """cr: points from the sheet's upper left corner"""
        cr.scale(.72, .72)
        faxcov.draw(cr, self.doc)

    def print_(self):
        op = Gtk.PrintOperation()
        op.set_job_name(os.path.basename(self.path) if self.path else UNTITLED)
        op.set_n_pages(1)
        op.set_default_page_setup(self.setup())
        op.set_use_full_page(True)

        def page(_op, ctx, _n):
            cr = ctx.get_cairo_context()
            cr.scale(ctx.get_dpi_x() / 72, ctx.get_dpi_y() / 72)
            self.sheet(cr)
        op.connect('draw-page', page)
        try:
            op.run(Gtk.PrintOperationAction.PRINT_DIALOG, self.win)
        except GLib.Error as e:
            message(self.win, APP, e.message, 'error')

    def preview(self):
        from w2k.preview import Preview
        if self.printing:
            return

        def closed():
            self.printing = None
            for k, w in (('style', self.bar1), ('drawing', self.bar2)):
                w.set_visible(self.sec.get(k, '1') == '1')

        def go():
            self.printing.close()
            self.print_()
        self.sel = []
        self.printing = Preview(self.win, self.vb, [self.sheet], self.setup(), go, keep=(self.status,), show=self.tell, closed=closed)


def show(path=None, *_):
    if path and not os.path.isabs(path):
        path = os.path.abspath(path)
    return Editor(path).win
