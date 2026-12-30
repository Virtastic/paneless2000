"""Excel 2000's Format Cells, Page Setup, Style, AutoFormat, Row Height, Column Width and Standard Width (see boxes.py; the work is done by Office,
share/extensions/paneless-office, pythonpath/paneless_excelcells.py).  Written by us: places and sizes were read from pictures of the original windows,
every picture inside them is drawn here."""
import math
import re

from boxes import (Box, Inner, btn, group, fill_list, picked, Tabs, message, say, w2kdlg, Gtk, Gdk, GLib, Pango, PangoCairo, cairo,
                   fill, edge, rgb, BLACK, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW)
from pages import text, check, radio, edit, combo, spin, lst, box, area, PALETTE, CHECK, LIST, COMBO
from wordboxes import Sheet, ColorBox, PageSetup as WordPage, Font as WordFont, SQUARE, WIDE, STYLES, SIZES, NAVY, number, shown, words, TIGHT
import paneless_menu

EXCEL = 'Microsoft Excel'


def split(c):
    return c >> 16, c >> 8 & 255, c & 255


def in_view(tv):
    """the list from its top, only as far down as the chosen line needs; when the list has its size"""
    def go():
        i = picked(tv)
        if tv.get_mapped() and i is not None and i >= 0:
            tv.get_vadjustment().set_value(0)
            tv.scroll_to_cell(Gtk.TreePath(i), None, False, 0, 0)
        return False
    GLib.timeout_add(30, go)


def pen(c):
    """black and Automatic are the text colour of the scheme: white in High Contrast Black"""
    return split(c) if c not in (None, -1, 0) else BLACK


def ask(parent, t, kind=Gtk.MessageType.WARNING, buttons=('OK', 'Cancel')):
    """a question with two answers: True for the first"""
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=kind, text=t)
    d.set_title(EXCEL)
    d.add_button(buttons[1], 0); d.add_button(buttons[0], 1)
    d.set_default_response(1)
    yes = d.run() == 1
    d.destroy()
    return yes


def grey_items(cb, bad):
    """lines of a list that are there and cannot be chosen"""
    q = next(c for c in cb.get_cells() if isinstance(c, Gtk.CellRendererText))
    cb.set_cell_data_func(q, lambda _c, q, m, it, *_a: q.set_property('sensitive', m.get_path(it).get_indices()[0] not in bad))


class Book(Tabs):
    """Excel's own tabs: a little higher than the others, and none narrower than 53"""
    H = 19
    DROP = 1

    def places(self):
        x = 2
        for n in self.names:
            w = max(53, self.create_pango_layout(n).get_pixel_size()[0] + 16)
            yield n, x, 2, w
            x += w


class Pad(Gtk.EventBox):
    """a part of a page that is drawn and takes clicks and keys: owner.draw_NAME, owner.click_NAME(x, y, moved), owner.keys_NAME(event)"""
    def __init__(self, owner, name):
        super().__init__()
        self.owner, self.name = owner, name
        self.get_style_context().add_class('w2k-tahoma')
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.connect('draw', getattr(owner, 'draw_' + name))
        self.connect('button-press-event', self.press)
        self.connect('motion-notify-event', lambda _w, ev: self.act(ev.x, ev.y, True))
        self.connect('key-press-event', self.keys)
        self.connect('mnemonic-activate', lambda *_: self.grab_focus() or self.act(-1, -1, False))
        for s in ('focus-in-event', 'focus-out-event', 'state-flags-changed'):
            self.connect(s, lambda *_: self.queue_draw())

    def press(self, _w, ev):
        if ev.button == 1:
            self.grab_focus()
            if ev.type == Gdk.EventType.BUTTON_PRESS:
                self.act(ev.x, ev.y, False)
        return True

    def act(self, x, y, moved):
        getattr(self.owner, 'click_' + self.name)(x, y, moved)
        return True

    def keys(self, _w, ev):
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        f = getattr(self.owner, 'keys_' + self.name, None)
        if f is not None:
            return bool(f(ev))
        if ev.keyval == Gdk.KEY_space:
            return self.act(-1, -1, False)
        return False

    def marked(self):
        return self.has_focus() and self.owner.get_focus_visible()


def dots(cr, x, y, w, h, color=BLACK):
    """the dotted rectangle of the focus"""
    for i in range(0, w, 2):
        fill(cr, x + i, y, 1, 1, color); fill(cr, x + i, y + h - 1, 1, 1, color)
    for i in range(0, h, 2):
        fill(cr, x, y + i, 1, 1, color); fill(cr, x + w - 1, y + i, 1, 1, color)


def centred(w, cr, t, x, y, wide, color=BLACK):
    lay = w.create_pango_layout(t)
    tw, th = lay.get_pixel_size()
    rgb(cr, color)
    cr.move_to(x + (wide - tw) // 2, y - th // 2)
    PangoCairo.show_layout(cr, lay)


class Colors(ColorBox):
    """Excel's palette: the 56 colours of a workbook"""
    def drop(self):
        m = Gtk.Menu()
        auto = Gtk.MenuItem(label='Automatic')
        auto.connect('activate', lambda _i: self.pick(-1))
        auto.get_style_context().add_provider(WIDE, 2000)
        auto.get_child().set_halign(Gtk.Align.CENTER); auto.get_child().set_hexpand(True)
        m.attach(auto, 0, 8, 0, 1)
        squares(m, 1, self.pick)
        m.show_all()
        m.attach_to_widget(self, None)
        paneless_menu.popup_at(m, self, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST)


def squares(m, top, pick, on=True):
    """the palette as lines of a menu"""
    for y, row in enumerate(PALETTE):
        if y == 5:
            m.attach(Gtk.SeparatorMenuItem(), 0, 8, top + 5, top + 6)
        for x, c in enumerate(row):
            i = Gtk.MenuItem()
            a = Gtk.DrawingArea()
            a.set_size_request(12, 12)

            def square(w, cr, c=c):
                ox = (w.get_allocated_width() - 12) // 2
                fill(cr, ox, 0, 12, 12, SHADOW)
                fill(cr, ox + 1, 1, 10, 10, split(c))
            a.connect('draw', square)
            i.add(a)
            i.set_sensitive(on)
            i.get_style_context().add_provider(SQUARE, 2000)
            i.connect('activate', lambda _i, c=c: pick(c))
            at = top + y + (y > 4)
            m.attach(i, x, x + 1, at, at + 1)


class Pages(Sheet):
    """a property sheet of Excel: narrow margins, OK and Cancel at the right"""
    tabs_class, wide, GAP, FAR = Book, 74, 7, 7
    pads = ()

    def buttons(self, _gap):
        row = Gtk.Box(spacing=7)
        row.set_halign(Gtk.Align.END)
        for key, t in (('ok', 'OK'), ('cancel', 'Cancel')):
            w = Gtk.Button.new_with_mnemonic(t)
            w.set_size_request(self.wide, 23)
            for c in ('w2k-tahoma', 'paneless-cpl2-sized'):
                w.get_style_context().add_class(c)
            w.set_can_default(True)
            w.connect('clicked', lambda _b, k=key: getattr(self, 'press_' + k)())
            row.pack_start(w, False, False, 0)
            if key == 'ok':
                self.ok = w
        return row

    def area(self, key, o):
        return Pad(self, key[1:]) if key in self.pads else super().area(key, o)

    def join(self, p, name, i, kind, key, o):
        self.outs = getattr(self, 'outs', {})
        if key:
            self.outs.setdefault(key, []).append(p.outer.get(i, p.w[i]))
        super().join(p, name, i, kind, key, o)
        w = self.w.get(key)
        if kind == COMBO and w is not None and getattr(w, '_values', [0])[-1] is None:
            w.remove(len(w._values) - 1); w._values.pop()   # cells that differ: an empty field, not a line "None"
        if kind == LIST and not o.get('edit') and isinstance(p.outer.get(i), Gtk.ScrolledWindow):
            p.outer[i].set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)          # Excel's lists keep their scroll bar, grey if there is nothing to scroll

    def there(self, key, on):
        for w in self.outs[key] + ([self.w[key + '.arrows']] if key + '.arrows' in self.w else []):
            w.set_no_show_all(not on)
            if on:
                w.set_no_show_all(False); w.show_all()
            w.set_visible(on)

    def made(self):
        super().made()
        outer = self.get_child()
        outer.set_spacing(self.GAP)
        outer.set_margin_start(6); outer.set_margin_end(6); outer.set_margin_top(8); outer.set_margin_bottom(self.FAR)
        tab = self.data.get('tab')
        self.tabs.show_all()                                # a page that is not shown yet can not be chosen
        if tab in self.tabs.names:
            self.tabs.choose(tab)
        if self.xid:
            self.connect('destroy', lambda *_: say({'tab': self.tabs.at}))

    def whole(self, key, v, lo, hi, t=None):
        """a typed whole number between two others"""
        try:
            n = int(v[key].strip())
        except ValueError:
            n = None
        if n is None or not lo <= n <= hi:
            return self.wrong(key, t or ('Number must be between %d and %d. Try again by entering a number in this range.' % (lo, hi)))
        v[key] = n
        return True


# ---- Format Cells: the codes of the number formats

CATEGORIES = ('General', 'Number', 'Currency', 'Accounting', 'Date', 'Time', 'Percentage', 'Fraction', 'Scientific', 'Text', 'Special', 'Custom')
SAYS = {'Number': ('Number is used for general display of numbers.  Currency and Accounting', 'offer specialized formatting for monetary value.'),
        'Currency': ('Currency formats are used for general monetary values.  Use Accounting', 'formats to align decimal points in a column.'),
        'Accounting': ('Accounting formats line up the currency symbols and decimal points in a', 'column.'),
        'Date': ('Date formats display date and time serial numbers as date values.  Use Time', 'formats to display just the time portion.'),
        'Time': ('Time formats display date and time serial numbers as time values.  Use Date', 'formats to display just the date portion.'),
        'Percentage': ('Percentage formats multiply the cell value by 100 and displays the result', 'with a percent symbol.'),
        'Special': ('Special formats are useful for tracking list and database values.', ''),
        'Custom': ('Type the number format code, using one of the existing codes as a starting', 'point.')}
DATES = (('m/d', '3/14'), ('m/d/yy', '3/14/98'), ('mm/dd/yy', '03/14/98'), ('d-mmm', '14-Mar'), ('d-mmm-yy', '14-Mar-98'), ('dd-mmm-yy', '14-Mar-98'), ('mmm-yy', 'Mar-98'),
         ('mmmm-yy', 'March-98'), ('mmmm d, yyyy', 'March 14, 1998'), ('m/d/yy h:mm AM/PM', '3/14/98 1:30 PM'), ('m/d/yy h:mm', '3/14/98 13:30'), ('mmmmm', 'M'),
         ('mmmmm-yy', 'M-98'), ('m/d/yyyy', '3/14/1998'), ('d-mmm-yyyy', '14-Mar-1998'))
TIMES = (('h:mm', '13:30'), ('h:mm AM/PM', '1:30 PM'), ('h:mm:ss', '13:30:55'), ('h:mm:ss AM/PM', '1:30:55 PM'), ('mm:ss.0', '30:55.7'), ('[h]:mm:ss', '37:30:55'),
         ('m/d/yy h:mm AM/PM', '3/14/98 1:30 PM'), ('m/d/yy h:mm', '3/14/98 13:30'))
FRACTIONS = (('# ?/?', 'Up to one digit (1/4)'), ('# ??/??', 'Up to two digits (21/25)'), ('# ???/???', 'Up to three digits (312/943)'), ('# ?/2', 'As halves (1/2)'),
             ('# ?/4', 'As quarters (2/4)'), ('# ?/8', 'As eighths (4/8)'), ('# ??/16', 'As sixteenths (8/16)'), ('# ?/10', 'As tenths (3/10)'), ('# ??/100', 'As hundredths (30/100)'))
SPECIALS = (('00000', 'Zip Code'), ('00000-0000', 'Zip Code + 4'), ('[<=9999999]###-####;(###) ###-####', 'Phone Number'), ('000-00-0000', 'Social Security Number'))
TYPES = {'Date': DATES, 'Time': TIMES, 'Fraction': FRACTIONS, 'Special': SPECIALS}
SYMBOLS = (('None', '', ''), ('$', '$', ''), ('$ English (Australia)', '[$$-C09]', ''), ('$ English (Canada)', '[$$-1009]', ''), ('\u00a3 English (United Kingdom)', '[$\u00a3-809]', ''),
           ('\u00a5 Japanese', '[$\u00a5-411]', ''), ('\u20ac Euro (\u20ac 123)', '[$\u20ac-2] ', ''), ('\u20ac Euro (123 \u20ac)', '', ' [$\u20ac-1]'), ('DM German (Germany)', '', ' [$DM-407]'),
           ('F French (France)', '', ' [$F-40C]'), ('L. Italian (Italy)', '[$L.-410] ', ''), ('kr Swedish', '', ' [$kr-41D]'), ('SFr. German (Switzerland)', '[$SFr.-807] ', ''))
CUSTOM = ('General', '0', '0.00', '#,##0', '#,##0.00', '#,##0_);(#,##0)', '#,##0_);[Red](#,##0)', '#,##0.00_);(#,##0.00)', '#,##0.00_);[Red](#,##0.00)', '$#,##0_);($#,##0)',
          '$#,##0_);[Red]($#,##0)', '$#,##0.00_);($#,##0.00)', '$#,##0.00_);[Red]($#,##0.00)', '0%', '0.00%', '0.00E+00', '##0.0E+0', '# ?/?', '# ??/??', 'm/d/yy', 'd-mmm-yy', 'd-mmm',
          'mmm-yy', 'h:mm AM/PM', 'h:mm:ss AM/PM', 'h:mm', 'h:mm:ss', 'm/d/yy h:mm', 'mm:ss', 'mm:ss.0', '@', '[h]:mm:ss', '_($* #,##0_);_($* (#,##0);_($* "-"_);_(@_)',
          '_(* #,##0_);_(* (#,##0);_(* "-"_);_(@_)', '_($* #,##0.00_);_($* (#,##0.00);_($* "-"??_);_(@_)', '_(* #,##0.00_);_(* (#,##0.00);_(* "-"??_);_(@_)')


def digits_of(n):
    return '.' + '0' * n if n else ''


def plain_code(n, sep, neg, pre='', post=''):
    b = pre + ('#,##0' if sep else '0') + digits_of(n) + post
    return (b, b + ';[Red]' + b, '%s_);(%s)' % (b, b), '%s_);[Red](%s)' % (b, b))[neg]


def account_code(n, pre='', post=''):
    b = '#,##0' + digits_of(n)
    dash = '"-"' + '?' * n
    return '_(%s* %s%s_);_(%s* (%s)%s;_(%s* %s%s_);_(@_)' % (pre, b, post, pre, b, post, pre, dash, post)


KNOWN = {}


def understood(code):
    """(category, what the controls of its page say)"""
    if not KNOWN:
        for n in range(30, -1, -1):
            for i, (_t, pre, post) in enumerate(SYMBOLS):
                for neg in range(4):
                    if i:
                        KNOWN[plain_code(n, True, neg, pre, post)] = ('Currency', {'decimals': n, 'symbol': i, 'neg': neg})
                KNOWN[account_code(n, pre, post)] = ('Accounting', {'decimals': n, 'symbol': i})
            for sep in (False, True):
                for neg in range(4):
                    KNOWN[plain_code(n, sep, neg)] = ('Number', {'decimals': n, 'sep': sep, 'neg': neg})
            KNOWN['0' + digits_of(n) + '%'] = ('Percentage', {'decimals': n})
            KNOWN['0' + digits_of(n) + 'E+00'] = ('Scientific', {'decimals': n})
        for cat, rows in list(TYPES.items())[::-1]:
            for i, (c, _t) in enumerate(rows):
                KNOWN[c] = (cat, {'at': i})
        KNOWN.update({'General': ('General', {}), '@': ('Text', {})})
    return KNOWN.get(code, ('Custom', {}))


# ---- Format Cells: borders.  The kinds of lines of Excel 2000 in the order of its list, left column first
LINES = ('none', 'hair', 'dotted', 'dashdotdot', 'dashdot', 'dashed', 'thin', 'm-dashdotdot', 'slant', 'm-dashdot', 'm-dashed', 'medium', 'thick', 'double')
DASH = {'hair': (1, 1), 'dotted': (2, 2), 'dashdotdot': (9, 3, 3, 3, 3, 3), 'dashdot': (9, 3, 3, 3), 'dashed': (3, 1), 'm-dashdotdot': (9, 3, 3, 3, 3, 3), 'slant': (11, 1, 5, 1), 'm-dashdot': (9, 3, 3, 3),
        'm-dashed': (9, 3)}
THICK = {'m-dashdotdot': 2, 'slant': 2, 'm-dashdot': 2, 'm-dashed': 2, 'medium': 2, 'thick': 3, 'double': 3}


def rule(cr, kind, x, y, n, color, down=False):
    """a line of one of these kinds, n long, x/y = its middle at the start"""
    def put(at, long, side, thick):
        fill(cr, *((x + side, y + at, thick, long) if down else (x + at, y + side, long, thick)), color)
    if kind == 'double':
        put(0, n, -1, 1); put(0, n, 1, 1)
        return
    t = THICK.get(kind, 1)
    side = -1 if t > 1 else 0
    if kind not in DASH:
        put(0, n, side, t)
        return
    at, i, d = 0, 0, DASH[kind]
    while at < n:
        if i % 2 == 0:
            put(at, min(d[i % len(d)], n - at), side, t)
        at += d[i % len(d)]
        i += 1


def slope(cr, kind, x, y, w, h, up, color):
    """a line from corner to corner"""
    cr.save()
    cr.rectangle(x, y, w, h); cr.clip()
    rgb(cr, color)
    cr.set_line_width(THICK.get(kind, 1))
    if kind in DASH:
        cr.set_dash(DASH[kind])
    for d in ((-1.5, 1.5) if kind == 'double' else (0,)):
        cr.set_line_width(1 if kind == 'double' else THICK.get(kind, 1))
        cr.move_to(x, y + (h if up else 0) + d); cr.line_to(x + w, y + (0 if up else h) + d)
        cr.stroke()
    cr.restore()


HORIZONTAL = (('STANDARD', 'General'), ('LEFT', 'Left (Indent)'), ('CENTER', 'Center'), ('RIGHT', 'Right'), ('REPEAT', 'Fill'), ('BLOCK', 'Justify'), ('ACROSS', 'Center Across Selection'))
VERTICAL = ((1, 'Top'), (2, 'Center'), (3, 'Bottom'), (4, 'Justify'))
UNDERLINE = ((0, 'None'), (1, 'Single'), (2, 'Double'), (-2, 'Single Accounting'), (-3, 'Double Accounting'))
PATTERNS = (None, (2, 0.75), (2, 0.5), (2, 0.25), (4, 0.125), (4, 0.0625), 'h2', 'v2', 'd2', 'u2', 'x2', 'c2', 'h1', 'v1', 'd1', 'u1', 'x1', 'c1')
SIDES = {'#bt': 't', '#bh': 'h', '#bb': 'b', '#bu': 'u', '#bl': 'l', '#bv': 'v', '#br': 'r', '#bd': 'd'}


def pattern(cr, k, x, y, w, h, color=BLACK):
    """one of the 18 patterns of the list"""
    for j in range(h):
        for i in range(w):
            if k is None:
                on = False
            elif isinstance(k, tuple):
                on = ((i * 5 + j * 3) % 16) / 16 < k[1] if k[0] == 4 else ((i % 2) * 2 + (j % 2) * 3) % 4 / 4 < k[1]
            else:
                t, a = int(k[1]), k[0]
                on = {'h': j % 4 < t, 'v': i % 4 < t, 'd': (i - j) % 4 < t, 'u': (i + j) % 4 < t, 'x': (i - j) % 4 < t or (i + j) % 4 < t, 'c': j % 4 < t or i % 4 < t}[a]
            if on:
                fill(cr, x + i, y + j, 1, 1, color)


class FormatCells(Pages):
    title, W, H = 'Format Cells', 373, 275
    GAP, FAR = 14, 8
    pads = ('#upright', '#dial', '#pnone', '#poutline', '#pinside', '#view', '#lines', '#nocolor', '#palette', '#pattern') + tuple(SIDES)
    ON_PAGE = {'General': ('#gen1', '#gen2'), 'Number': ('#decimalsl', 'decimals', 'sep', '#negl', '#neg'), 'Currency': ('#decimalsl', 'decimals', '#symboll', 'symbol', '#negl', '#neg'),
               'Accounting': ('#decimalsl', 'decimals', '#symboll', 'symbol'), 'Percentage': ('#decimalsl', 'decimals'), 'Scientific': ('#decimalsl', 'decimals'), 'Text': ('#text1', '#text2', '#text3'),
               'Custom': ('#typel', 'type', '#customs', '!delete')}
    ON_PAGE.update(dict.fromkeys(TYPES, ('#typel', '#types')))

    def __init__(self, data, xid, keys):
        v = data['values']
        self.code = data['code']
        self.angle, self.stacked = data['angle'], data['stacked']
        self.back, self.sides = data['back'], {k: tuple(s) if s else s for k, s in data['sides'].items()}
        self.start_look = (self.angle, self.stacked, self.back)
        self.touched, self.line, self.gone = set(), 'thin', []
        v['degrees'] = '' if self.angle is None else str(self.angle)
        v['size'] = '' if v['size'] in (None, '') else '%g' % float(v['size'])
        v['indent'] = '' if v['indent'] is None else str(v['indent'])
        self.stepper('decimals', 1, '', 0, 30); self.stepper('indent', 1, '', 0, 15); self.stepper('degrees', 1, '', -90, 90)
        v.update(decimals='2', sep=False, symbol=1, type='', normal=False)
        super().__init__(data, xid, keys)

    def content(self):
        T = lambda y, a, b: [text(2, y, a), text(2, y + 13, b)]
        return {
            'Number': [
                text(5, 10, '&Category:'), lst('#cat', 4, 18, 117, 160), box('', 142, 2, 217, 37, 'Sample'), area('#sample', 149, 18, 204, 16),
                text(159, 69, 'General format cells have no', key='#gen1'), text(159, 82, 'specific number format.', key='#gen2'),
                text(159, 69, 'Text format cells are treated as text', key='#text1'), text(159, 82, 'even when a number is in the cell.  The', key='#text2'),
                text(159, 95, 'cell is displayed exactly as entered.', key='#text3'),
                text(142, 55, '&Decimal places:', key='#decimalsl'), spin('decimals', 224, 55, 84, 0, 30, turn='turn_decimals'), check('sep', 142, 77, '&Use 1000 Separator (,)'),
                text(142, 76, '&Symbol:', key='#symboll'), combo('symbol', 142, 93, 167, [(i, s[0]) for i, s in enumerate(SYMBOLS)]),
                text(142, 112, '&Negative numbers:', key='#negl'), lst('#neg', 142, 121, 167, 56),
                text(142, 53, '&Type:', key='#typel'), lst('#types', 143, 62, 185, 107), edit('type', 143, 72, 185), lst('#customs', 143, 82, 185, 95), btn('!delete', 254, 190, 74, '&Delete'),
                text(2, 217, '', 368, key='#says1'), text(2, 230, '', 368, key='#says2')],
            'Alignment': [
                group(13, 'Text alignment', 1, 242), text(19, 36, '&Horizontal:'), combo('horizontal', 19, 56, 150, HORIZONTAL), text(184, 36, '&Indent:', key='#indentl'),
                spin('indent', 184, 55, 45, 0, 15, turn='turn_indent'), text(19, 84, '&Vertical:'), combo('vertical', 19, 105, 150, VERTICAL), group(169, 'Text control', 1, 242),
                check('wrap', 19, 191, '&Wrap text'), check('shrink', 19, 209, 'Shrin&k to fit'), check('merge', 19, 227, '&Merge cells'), box('', 251, 6, 116, 186, 'Orientation'),
                area('#upright', 260, 28, 24, 117), area('#dial', 290, 28, 70, 117), spin('degrees', 260, 171, 45, -90, 90, turn='turn_degrees'), text(310, 171, '&Degrees', key='#degreesl')],
            'Font': [
                text(2, 11, '&Font:'), edit('font', 2, 29, 155), lst('#fonts', 7, 39, 150, 55), text(167, 11, 'F&ont style:'), edit('fstyle', 167, 29, 96), lst('#styles', 172, 39, 91, 55),
                text(274, 11, '&Size:'), edit('size', 274, 29, 60), lst('#sizes', 278, 39, 56, 55), text(2, 106, '&Underline:'), combo('line', 2, 126, 155, UNDERLINE),
                text(167, 106, '&Color:', key='#colorl'), area('#color', 167, 115, 96, 21), check('normal', 274, 122, '&Normal font'),
                box('', 2, 143, 154, 73, 'Effects'), check('strike', 10, 166, 'Stri&kethrough'), check('super', 10, 185, 'Sup&erscript'), check('sub', 10, 204, 'Su&bscript'),
                box('', 167, 143, 200, 73, 'Preview'), area('#look', 175, 158, 184, 50)] + T(
                    245, 'This is a TrueType font.  The same font will be used on both your printer', 'and your screen.'),
            'Border': [
                group(14, 'Presets', 1, 242), area('#pnone', 63, 25, 37, 37), area('#poutline', 119, 25, 37, 37), area('#pinside', 174, 25, 37, 37), text(68, 71, '&None', key='#lnone'),
                text(118, 71, '&Outline', key='#loutline'), text(177, 71, '&Inside', key='#linside'), group(83, 'Border', 1, 242),
                area('#bt', 30, 95, 22, 25), area('#bh', 30, 131, 22, 25), area('#bb', 30, 167, 22, 25), area('#view', 61, 95, 150, 98),
                area('#bu', 30, 202, 22, 25), area('#bl', 62, 202, 22, 25), area('#bv', 125, 202, 22, 25), area('#br', 188, 202, 22, 25), area('#bd', 219, 202, 22, 25),
                box('', 251, 7, 116, 227, 'Line'), text(262, 32, '&Style:', key='#stylel'), area('#lines', 263, 40, 93, 124), text(262, 181, '&Color:', key='#linecolorl'),
                area('#linecolor', 263, 189, 90, 22)] + T(245, 'The selected border style can be applied by clicking the presets, preview', 'diagram or the buttons above.'),
            'Patterns': [
                group(14, 'Cell shading', 1, 368), text(10, 28, '&Color:', key='#shadel'), area('#nocolor', 14, 41, 138, 17), area('#palette', 11, 65, 146, 137),
                text(10, 219, '&Pattern:', key='#patternl'), area('#pattern', 61, 209, 90, 22), box('', 170, 154, 197, 76, 'Sample'), area('#shade', 177, 172, 184, 51)],
            'Protection': [
                check('locked', 10, 16, '&Locked'), check('hidden', 10, 35, 'Hi&dden'), text(10, 62, 'Locking cells or hiding formulas has no effect unless the worksheet is'),
                text(10, 75, 'protected.  To protect the worksheet, choose Protection from the Tools'), text(10, 88, 'menu, and then choose Protect Sheet.  A password is optional.')]}

    def area(self, key, o):
        if key in ('#color', '#linecolor'):
            b = Colors(self, self.data['color'] if key == '#color' else -1, self.look if key == '#color' else self.redraw)
            setattr(self, key[1:], b)
            return b
        return super().area(key, o)

    def redraw(self):
        self.queue_draw()

    def made(self):
        w, d = self.w, self.data
        super().made()
        self.first_color = self.color.v
        for l, p in (('#lnone', '#pnone'), ('#loutline', '#poutline'), ('#linside', '#pinside'), ('#stylel', '#lines'), ('#shadel', '#palette'), ('#patternl', '#pattern')):
            w[l].set_mnemonic_widget(w[p])
        w['#colorl'].set_mnemonic_widget(self.color); w['#linecolorl'].set_mnemonic_widget(self.linecolor); w['#degreesl'].set_mnemonic_widget(w['degrees'])
        # Number
        self.lists_busy = True
        self.all_custom = list(CUSTOM) + [c for c in d['custom'] if c not in CUSTOM]
        fill_list(w['#cat'], CATEGORIES)
        fill_list(w['#customs'], self.all_custom)
        self.colour_rows(w['#neg'], (1, 3))
        cat, o = understood(self.code) if self.code is not None else (None, {})
        for k in ('decimals', 'symbol', 'sep'):
            if k in o:
                self.show_value(k, o[k])
        self.neg, self.at = o.get('neg', 0), o.get('at', 0)
        w['#cat'].get_selection().connect('changed', lambda *_: self.category())
        for k, cb in (('#neg', self.neg_chosen), ('#types', self.type_chosen), ('#customs', self.custom_chosen)):
            w[k].get_selection().connect('changed', lambda _s, cb=cb: None if self.lists_busy else cb())
            w[k].connect('row-activated', lambda *_: self.press_ok())
        self.changed(['decimals', 'sep', 'symbol'], self.recode)
        w['type'].connect('changed', lambda *_: None if self.lists_busy else self.typed())
        if cat is None:                                     # cells with different formats: nothing is chosen
            w['#cat'].get_selection().unselect_all()
        else:
            w['#cat'].set_cursor(Gtk.TreePath(CATEGORIES.index(cat)))
        self.first_code = self.code
        self.lists_busy = False
        self.category(True)
        # Alignment
        grey_items(w['horizontal'], {6})
        self.changed(['horizontal', 'wrap'], self.follow)
        w['degrees'].connect('changed', lambda *_: self.degrees())
        w['indent'].connect('changed', lambda e: self.show_value('horizontal', 'LEFT') if e.get_text() not in ('', '0') and self.value('horizontal') != 'LEFT' else None)
        # Font
        for lk, ek, items in (('#fonts', 'font', d['fonts']), ('#styles', 'fstyle', STYLES), ('#sizes', 'size', SIZES)):
            fill_list(w[lk], items, -1)
            WordFont.pair(self, w[lk], w[ek], items)
            w[lk].connect('map', in_view)
        grey_items(w['line'], {3, 4})
        if 'super' in self.old:
            self.one_of('super', 'sub')
        self.setting = False
        self.changed([k for k in ('font', 'fstyle', 'size', 'line', 'strike', 'super', 'sub') if k in self.old], self.look)
        w['normal'].connect('toggled', self.to_normal)
        self.look()
        self.follow()
        self.start = self.collect()

    def follow(self):
        left = self.value('horizontal') == 'LEFT'
        self.w['#indentl'].set_sensitive(left)                # Excel greys the word, not the field
        self.on('shrink', not self.value('wrap') and self.value('horizontal') not in ('REPEAT', 'BLOCK'))

    # -- Number
    @staticmethod
    def colour_rows(tv, red):
        for c in tv.get_columns():
            for q in c.get_cells():
                if isinstance(q, Gtk.CellRendererText):
                    c.set_cell_data_func(q, lambda _c, q, m, it, *_a: q.set_property('foreground', '#FF0000' if m.get_path(it).get_indices()[0] in red else None))

    @property
    def cat(self):
        i = picked(self.w['#cat']) if self.w['#cat'].get_selection().count_selected_rows() else -1
        return CATEGORIES[i] if i >= 0 else None

    def category(self, first=False):
        cat, w = self.cat, self.w
        mine = self.ON_PAGE.get(cat, ())
        for k in {k for ks in self.ON_PAGE.values() for k in ks}:
            self.there(k, k in mine)
        a, b = SAYS.get(cat, ('', ''))
        w['#says1'].set_text(a); w['#says2'].set_text(b)
        if cat is None:
            self.sample()
            return
        was = self.lists_busy
        self.lists_busy = True
        if cat in TYPES:
            now = understood(self.code) if self.code else (None, {})
            self.at = next((i for i, (c, _t) in enumerate(TYPES[cat]) if c == self.code), 0) if first or now[0] == cat else {'Date': 4, 'Time': 1}.get(cat, 0)
            fill_list(w['#types'], [t for _c, t in TYPES[cat]], self.at)
            in_view(w['#types'])
        w['#typel'].set_mnemonic_widget(w['type'] if cat == 'Custom' else w['#types'])
        if cat == 'Custom':
            code = self.code or 'General'
            w['type'].set_text(code)
            i = self.all_custom.index(code) if code in self.all_custom else -1
            if i >= 0:
                w['#customs'].set_cursor(Gtk.TreePath(i))
                in_view(w['#customs'])
            else:
                w['#customs'].get_selection().unselect_all()
            self.deletable()
        self.lists_busy = was
        if first:
            self.negatives()
            self.sample()
        else:
            self.recode()

    def negatives(self):
        if self.cat not in ('Number', 'Currency'):
            return
        n = self.decimals()
        if self.cat == 'Currency':
            _t, pre, post = SYMBOLS[self.value('symbol') or 0]
            pre, post = (re.sub(r'\[\$(.*?)-.*?\]', r'\1', x) for x in (pre, post))
            sep = True
        else:
            pre, post, sep = '', '', self.value('sep')
        b = pre + ('1,234' if sep else '1234') + ('.' + ('10' + '0' * 28)[:n] if n else '') + post
        was, self.lists_busy = self.lists_busy, True
        fill_list(self.w['#neg'], ['-' + b, b, '(%s)' % b, '(%s)' % b], self.neg)
        self.lists_busy = was

    def decimals(self):
        try:
            return max(0, min(30, int(self.value('decimals'))))
        except ValueError:
            return 0

    def recode(self):
        """the code that the controls stand for"""
        cat, n = self.cat, self.decimals()
        if self.lists_busy or cat is None:
            return
        i = self.value('symbol') or 0
        if cat == 'General':
            self.code = 'General'
        elif cat == 'Number':
            self.code = plain_code(n, self.value('sep'), self.neg)
        elif cat == 'Currency':
            self.code = plain_code(n, True, self.neg, *SYMBOLS[i][1:])
        elif cat == 'Accounting':
            self.code = account_code(n, *SYMBOLS[i][1:])
        elif cat in ('Percentage', 'Scientific'):
            self.code = '0' + digits_of(n) + ('%' if cat == 'Percentage' else 'E+00')
        elif cat == 'Text':
            self.code = '@'
        elif cat in TYPES:
            self.code = TYPES[cat][self.at][0]
        self.negatives()
        self.sample()

    def neg_chosen(self):
        self.neg = max(0, picked(self.w['#neg']))
        cat, n = self.cat, self.decimals()
        self.code = plain_code(n, self.value('sep'), self.neg) if cat == 'Number' else plain_code(n, True, self.neg, *SYMBOLS[self.value('symbol') or 0][1:])
        self.sample()

    def type_chosen(self):
        self.at = max(0, picked(self.w['#types']))
        self.recode()

    def custom_chosen(self):
        if self.w['#customs'].get_selection().count_selected_rows():
            self.w['type'].set_text(self.all_custom[picked(self.w['#customs'])])

    def typed(self):
        self.code = self.value('type')
        self.deletable()
        self.sample()

    def deletable(self):
        self.w['!delete'].set_sensitive(self.value('type') in self.all_custom[len(CUSTOM):])

    def press_delete(self):
        c = self.value('type')
        self.gone.append(c)
        self.all_custom.remove(c)
        fill_list(self.w['#customs'], self.all_custom)
        self.w['type'].set_text('General')

    def sample(self):
        self.said = None
        if self.code is not None:
            say({'ask': {'sample': self.code}})
        self.w['#sample'].queue_draw()

    def told(self, m):
        if m.get('code') == self.code and 'sample' in m:
            self.said = (m['sample'], m.get('color'))
            self.w['#sample'].queue_draw()

    def draw_sample(self, w, cr):
        if getattr(self, 'said', None):
            t, c = self.said
            cr.rectangle(0, 0, 204, 16); cr.clip()
            words(w, cr, t, 0, 8, color=split(c) if c not in (None, -1) else BLACK)

    # -- Alignment
    def degrees(self):
        try:
            n = int(self.value('degrees'))
        except ValueError:
            return
        if -90 <= n <= 90 and n != self.angle:
            self.angle, self.stacked = n, False
            self.queue_draw()

    def turn_to(self, n):
        self.angle, self.stacked = n, False
        self.w['degrees'].set_text(str(n))
        self.queue_draw()

    def click_upright(self, _x, _y, moved):
        if not moved:
            self.stacked = not self.stacked
            if self.stacked:
                self.angle = 0
                self.w['degrees'].set_text('0')
            self.queue_draw()

    def draw_upright(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, BLACK)
        if not self.stacked:
            fill(cr, 1, 1, W - 2, H - 2, WINDOW)
        for i, c in enumerate('Text'):
            centred(w, cr, c, 0, 40 + i * 13, W, WINDOW if self.stacked else BLACK)
        if w.marked():
            dots(cr, 2, 2, W - 4, H - 4, WINDOW if self.stacked else BLACK)

    CX, CY, R = 7, 58, 51

    def click_dial(self, x, y, moved):
        if x < 0 and not moved:
            return
        a = math.degrees(math.atan2(self.CY - y, max(0, x - self.CX)))
        a = round(a) if moved else round(a / 15) * 15
        self.turn_to(max(-90, min(90, a)))

    def keys_dial(self, ev):
        d = {Gdk.KEY_Up: 1, Gdk.KEY_Left: 1, Gdk.KEY_Down: -1, Gdk.KEY_Right: -1}.get(ev.keyval)
        if d:
            self.turn_to(max(-90, min(90, (self.angle or 0) + d)))
        return d

    def draw_dial(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        edge(cr, 0, 0, W, H, 'sunken')

        def mark(a, big, c):
            x, y = round(self.CX + self.R * math.cos(math.radians(a))), round(self.CY - self.R * math.sin(math.radians(a)))
            if big:
                for i in range(-3, 4):
                    fill(cr, x - (3 - abs(i)), y + i, 7 - 2 * abs(i), 1, c)
            else:
                fill(cr, x, y, 2, 2, c)
        for a in range(-90, 91, 15):
            mark(a, a % 45 == 0, BLACK)
        if self.angle is None or self.stacked:
            return
        mark(self.angle, True, (255, 0, 0))
        cr.save()
        cr.translate(self.CX, self.CY + 0.5)
        cr.rotate(-math.radians(self.angle))
        lay = w.create_pango_layout('Text')
        tw, th = lay.get_pixel_size()
        rgb(cr, BLACK)
        cr.move_to(0, -th / 2)
        PangoCairo.show_layout(cr, lay)
        cr.set_line_width(1)
        cr.move_to(tw + 4, 0); cr.line_to(self.R - 5, 0)
        cr.stroke()
        cr.restore()
        if w.marked():
            dots(cr, 2, 2, W - 4, H - 4)

    # -- Font
    def now_font(self):
        return {k: self.value(k) if k in self.old else False for k in ('font', 'fstyle', 'size', 'line', 'strike', 'super', 'sub')}

    def look(self):
        if self.setting:
            return
        n, v = self.data['normal'], self.now_font()
        same = all(v[k] == ('%g' % n[k] if k == 'size' else n[k]) for k in ('font', 'fstyle', 'size', 'line')) and not v['strike'] and not v['super'] and not v['sub'] and self.color.v == n['color']
        self.setting = True
        self.w['normal'].set_active(same)
        self.setting = False
        self.w['#look'].queue_draw()

    def to_normal(self, b):
        if self.setting or not b.get_active():
            return
        self.setting, n = True, self.data['normal']
        for k in ('font', 'fstyle', 'line'):
            self.show_value(k, n[k])
        self.w['size'].set_text('%g' % n['size'])
        for k in ('strike', 'super', 'sub'):
            if k in self.old:
                self.w[k].set_active(False)
        self.color.v = n['color']
        self.setting = False
        self.queue_draw()

    def draw_look(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, BLACK); fill(cr, 1, 1, W - 2, H - 2, WINDOW)
        if not hasattr(self, 'setting'):
            return
        v = self.now_font()
        lay, f = w.create_pango_layout('AaBbCcYyZz'), Pango.FontDescription()
        f.set_family(v['font'] or 'Arial')
        size = number(v['size'] or '') or 10
        px = size * 96 / 72 * (0.6 if v['super'] or v['sub'] else 1)
        f.set_absolute_size(px * Pango.SCALE)
        f.set_weight(Pango.Weight.BOLD if 'Bold' in v['fstyle'] else Pango.Weight.NORMAL)
        f.set_style(Pango.Style.ITALIC if 'Italic' in v['fstyle'] else Pango.Style.NORMAL)
        lay.set_font_description(f)
        tw, _th = lay.get_pixel_size()
        base, low = lay.get_baseline() / Pango.SCALE, 33
        ink = pen(self.color.v)
        x, up = max(4, (W - tw) // 2), size * 0.5 if v['super'] else -size * 0.2 if v['sub'] else 0
        fill(cr, 2, low, max(0, x - 6), 1, BLACK); fill(cr, x + tw + 4, low, max(0, W - x - tw - 6), 1, BLACK)
        cr.rectangle(1, 1, W - 2, H - 2); cr.clip()
        rgb(cr, ink)
        cr.move_to(x, round(low - up - base))
        PangoCairo.show_layout(cr, lay)
        for i in range({1: 1, 2: 2}.get(v['line'], 0)):
            fill(cr, x, round(low - up) + 2 + 2 * i, tw, 1, ink)
        if v['strike']:
            fill(cr, x, round(low - up - px * 0.28), tw, 1, ink)

    # -- Border
    def rows(self):
        return self.data['rows'] > 1

    def cols(self):
        return self.data['cols'] > 1

    def possible(self, side):
        return {'h': self.rows(), 'v': self.cols()}.get(side, True)

    def set_side(self, side, v):
        if self.possible(side):
            self.sides[side] = v
            self.touched.add(side)
            self.queue_draw()

    def chosen_line(self):
        return () if self.line == 'none' else (self.line, self.linecolor.v if self.linecolor.v != -1 else 0)

    def toggle(self, side):
        """a side that has this line already loses it"""
        now = self.chosen_line()
        self.set_side(side, () if self.sides.get(side) == now else now)

    def click_pnone(self, _x, _y, moved):
        if not moved:
            for s in 'ltrbhvud':
                self.set_side(s, ())

    def click_poutline(self, _x, _y, moved):
        if not moved:
            for s in 'ltrb':
                self.set_side(s, self.chosen_line())

    def click_pinside(self, _x, _y, moved):
        if not moved:
            for s in 'hv':
                self.set_side(s, self.chosen_line())

    def preset(self, w, cr, kind):
        W, on = w.get_allocated_width(), w.is_sensitive()
        fill(cr, 0, 0, W, W, FACE)
        edge(cr, 0, 0, W, W, 'raised')
        ink = BLACK if on else SHADOW
        for i in range(0, 25, 2):
            for a in (6, 18, 30):
                fill(cr, 6 + i, a, 1, 1, SHADOW); fill(cr, a, 6 + i, 1, 1, SHADOW)
        if kind == 'outline':
            for q in ((6, 6, 25, 2), (6, 29, 25, 2), (6, 6, 2, 25), (29, 6, 2, 25)):
                fill(cr, *q, ink)
        elif kind == 'inside':
            fill(cr, 6, 17, 25, 2, ink); fill(cr, 17, 6, 2, 25, ink)
        if w.marked():
            dots(cr, 3, 3, W - 6, W - 6)

    def draw_pnone(self, w, cr):
        self.preset(w, cr, 'none')

    def draw_poutline(self, w, cr):
        self.preset(w, cr, 'outline')

    def draw_pinside(self, w, cr):
        w.set_sensitive(self.rows() or self.cols())
        self.preset(w, cr, 'inside')

    def side_button(self, w, cr, side):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        on, down = self.possible(side), bool(self.sides.get(side))
        w.set_sensitive(on)
        fill(cr, 0, 0, W, H, HILIGHT if down else FACE)
        edge(cr, 0, 0, W, H, 'sunken' if down else 'raised')
        d = 1 if down else 0
        x, y, ink = 5 + d, 6 + d, BLACK if on else SHADOW
        for i in range(0, 13, 2):
            for a in (0, 6, 12):
                fill(cr, x + i, y + a, 1, 1, SHADOW); fill(cr, x + a, y + i, 1, 1, SHADOW)
        if side in 'thb':
            fill(cr, x, y + {'t': 0, 'h': 6, 'b': 12}[side], 13, 1, ink)
        elif side in 'lvr':
            fill(cr, x + {'l': 0, 'v': 6, 'r': 12}[side], y, 1, 13, ink)
        else:
            for i in range(13):
                fill(cr, x + i, y + (12 - i if side == 'u' else i), 1, 1, ink)
        if w.marked():
            dots(cr, 3, 3, W - 6, H - 6)

    def draw_view(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        edge(cr, 0, 0, W, H, 'sunken')
        l, t, r, b = 9, 9, W - 10, H - 10
        mx, my = (l + r) // 2, (t + b) // 2
        xs, ys = [l] + ([mx] if self.cols() else []) + [r], [t] + ([my] if self.rows() else []) + [b]
        for x in xs:                                        # the small angles where the lines meet
            for y in ys:
                for d in range(1, 5):
                    for dx, dy in ((-d, 0), (d, 0), (0, -d), (0, d)):
                        px, py = x + dx, y + dy
                        if px < l or px > r or py < t or py > b:
                            fill(cr, px, py, 1, 1, SHADOW)
        cells = [(a, c, b2 - a, d2 - c) for a, b2 in zip(xs, xs[1:]) for c, d2 in zip(ys, ys[1:])]
        for x, y, cw, ch in cells:
            for s in 'ud':
                v = self.sides.get(s)
                if v is None:
                    slope(cr, 'thin', x, y, cw, ch, s == 'u', (192, 192, 192))
                elif v:
                    slope(cr, v[0], x, y, cw, ch, s == 'u', pen(v[1]))
            centred(w, cr, 'Text', x, y + ch // 2, cw)
        for s, x, y, n, down in (('t', l, t, r - l + 1, False), ('b', l, b, r - l + 1, False), ('l', l, t, b - t + 1, True), ('r', r, t, b - t + 1, True), ('h', l, my, r - l + 1, False),
                                 ('v', mx, t, b - t + 1, True)):
            v = self.sides.get(s)
            if not self.possible(s):
                continue
            if v is None:                                   # not the same in all cells
                fill(cr, *((x - 1, y, 3, n) if down else (x, y - 1, n, 3)), (192, 192, 192))
            elif v:
                rule(cr, v[0], x, y, n, pen(v[1]), down)

    def click_view(self, x, y, moved):
        if moved or x < 0:
            return
        W, H = 150, 98
        near = {'t': abs(y - 9), 'b': abs(y - H + 10), 'l': abs(x - 9), 'r': abs(x - W + 10)}
        if self.rows():
            near['h'] = abs(y - H // 2)
        if self.cols():
            near['v'] = abs(x - W // 2)
        s = min(near, key=near.get)
        if near[s] <= 10:
            self.toggle(s)

    def draw_lines(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        edge(cr, 0, 0, W, H, 'sunken')
        c = pen(self.linecolor.v)
        for i, k in enumerate(LINES):
            x, y = 7 + (i // 7) * 42, 11 + (i % 7) * 17
            if k == 'none':
                centred(w, cr, 'None', x, y, 36)
            else:
                rule(cr, k, x + 1, y, 34, c if k != 'slant' else SHADOW)
            if k == self.line:
                dots(cr, x - 2, y - 6, 40, 13)

    def click_lines(self, x, y, moved):
        if not moved and x >= 0:
            k = LINES[(7 if x >= 47 else 0) + max(0, min(6, int((y - 3) // 17)))]
            if k != 'slant':                                # LibreOffice has no such line
                self.line = k
                self.queue_draw()

    def keys_lines(self, ev):
        d = {Gdk.KEY_Up: -1, Gdk.KEY_Down: 1, Gdk.KEY_Left: -7, Gdk.KEY_Right: 7}.get(ev.keyval)
        if d:
            i = LINES.index(self.line) + d
            if 0 <= i < 14 and LINES[i] == 'slant':
                i += d
            if 0 <= i < 14:
                self.line = LINES[i]
                self.queue_draw()
        return d

    # -- Patterns
    def fill_with(self, c):
        self.back = c
        self.queue_draw()

    def draw_nocolor(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        edge(cr, 0, 0, W, H, 'sunken' if self.back == -1 else 'raised')
        centred(w, cr, 'No Color', 0, H // 2, W)
        if w.marked():
            dots(cr, 3, 3, W - 6, H - 6)

    def click_nocolor(self, _x, _y, moved):
        if not moved:
            self.fill_with(-1)

    @staticmethod
    def square_at(r, c):
        return 3 + c * 18, 3 + r * 18 + (10 if r > 4 else 0)

    def draw_palette(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        fill(cr, 3, 95, 138, 1, SHADOW); fill(cr, 3, 96, 138, 1, HILIGHT)
        found = False
        for r, row in enumerate(PALETTE):
            for c, v in enumerate(row):
                x, y = self.square_at(r, c)
                if v == self.back and not found:            # the lower rows repeat colours of the upper ones
                    found = True
                    edge(cr, x - 3, y - 3, 18, 18, 'sunken')
                    fill(cr, x - 2, y - 2, 16, 16, HILIGHT)
                    if w.marked():
                        dots(cr, x - 2, y - 2, 16, 16)
                fill(cr, x, y, 12, 12, SHADOW)
                fill(cr, x + 1, y + 1, 10, 10, split(v))
        if w.marked() and not found:
            dots(cr, 0, 0, W, H)

    def click_palette(self, x, y, moved):
        if moved or x < 0:
            return
        for r, row in enumerate(PALETTE):
            for c, v in enumerate(row):
                a, b = self.square_at(r, c)
                if a - 3 <= x < a + 15 and b - 3 <= y < b + 15:
                    self.fill_with(v)

    def keys_palette(self, ev):
        d = {Gdk.KEY_Up: -8, Gdk.KEY_Down: 8, Gdk.KEY_Left: -1, Gdk.KEY_Right: 1}.get(ev.keyval)
        if d:
            flat = [v for row in PALETTE for v in row]
            i = flat.index(self.back) + d if self.back in flat else 0
            if 0 <= i < len(flat):
                self.fill_with(flat[i])
        return d

    def draw_pattern(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        edge(cr, 0, 0, W, H, 'sunken')
        fill(cr, W - 18, 2, 16, H - 4, FACE)
        edge(cr, W - 18, 2, 16, H - 4, 'raised')
        for i in range(4):
            fill(cr, W - 13 + i, H // 2 - 1 + i, 7 - 2 * i, 1, BLACK)
        if self.back not in (None, -1):
            fill(cr, 4, 4, W - 25, H - 8, split(self.back))
        if w.marked():
            dots(cr, 3, 3, W - 22, H - 6)

    def keys_pattern(self, ev):
        if ev.keyval in (Gdk.KEY_space, Gdk.KEY_F4, Gdk.KEY_Down, Gdk.KEY_Up):
            self.click_pattern(0, 0, False)
            return True
        return False

    def click_pattern(self, _x, _y, moved):
        """LibreOffice fills a cell with one colour or not at all: the first pattern, solid, is the only one it has"""
        if moved:
            return
        m = Gtk.Menu()
        for n, k in enumerate(PATTERNS):
            i = Gtk.MenuItem()
            a = Gtk.DrawingArea()
            a.set_size_request(18, 18)

            def one(_w, cr, k=k):
                fill(cr, 0, 0, 18, 18, WINDOW)
                pattern(cr, k, 0, 0, 18, 18, BLACK if k is None else SHADOW)
                if k is None:
                    fill(cr, 0, 0, 18, 18, SHADOW); fill(cr, 1, 1, 16, 16, split(self.back) if self.back not in (None, -1) else WINDOW)
            a.connect('draw', one)
            i.add(a)
            i.set_sensitive(k is None)
            i.get_style_context().add_provider(SQUARE, 2000)
            m.attach(i, n % 6, n % 6 + 1, n // 6, n // 6 + 1)
        m.show_all()
        m.attach_to_widget(self.w['#pattern'], None)
        paneless_menu.popup_at(m, self.w['#pattern'], Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST)

    def draw_shade(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        if self.back is not None:
            fill(cr, 0, 0, W, H, split(self.back) if self.back != -1 else FACE)

    # -- the answer
    def right(self, v):
        c = v['changed']
        for k in ('decimals', 'sep', 'symbol', 'type', 'degrees', 'normal'):
            v.pop(k)
            if k in c:
                c.remove(k)
        v.update(code=self.code, angle=self.angle, stacked=self.stacked, back=self.back, color=self.color.v, sides={k: self.sides[k] for k in self.touched}, gone=self.gone)
        if self.cat in ('Number', 'Currency', 'Accounting', 'Percentage', 'Scientific') and self.code != self.first_code:
            if not self.whole('decimals', {'decimals': self.value('decimals')}, 0, 30):
                return False
        if self.code != self.first_code:
            if self.data.get('bad') and self.code in self.data['bad'] or self.said is None or self.said[0] is None:
                return self.wrong('type', 'Microsoft Excel cannot use the number format you typed.\n\nTry using one of the built-in number formats.')
            c.append('code')
        if not self.stacked and (self.angle is not None or self.value('degrees')):
            if not self.whole('degrees', {'degrees': self.value('degrees')}, -90, 90):
                return False
        if (self.angle, self.stacked) != self.start_look[:2]:
            c.append('angle')
        if 'indent' in c:
            if not self.whole('indent', v, 0, 15, 'The indent must be between 0 and 15.'):
                return False
        if 'fstyle' in c:
            s = next((x for x in STYLES if x.lower() == v['fstyle'].strip().lower()), None)
            if s is None:
                return self.wrong('fstyle', 'This is not a valid font style.')
            v['fstyle'] = s
        if 'size' in c:
            try:
                n = float(v['size'])
            except ValueError:
                n = 0
            if not 1 <= n <= 409:
                return self.wrong('size', 'Font size must be between 1 and 409 points.')
            v['size'] = round(n * 2) / 2
        if 'font' in c and not v['font'].strip():
            c.remove('font')
        for k, now, was in (('color', self.color.v, self.first_color), ('back', self.back, self.start_look[2])):
            if now != was:
                c.append(k)
        if self.touched:
            c.append('sides')
        if 'merge' in c and v['merge'] and self.data['many'] and not ask(
                self, 'The selection contains multiple data values.  Merging into one cell will keep the upper-left most data only.'):
            return False
        return True


for _key, _side in SIDES.items():
    setattr(FormatCells, 'draw_' + _key[1:], lambda self, w, cr, s=_side: self.side_button(w, cr, s))
    setattr(FormatCells, 'click_' + _key[1:], lambda self, _x, _y, moved, s=_side: None if moved else self.toggle(s))


class StyleCells(FormatCells):
    """Format Cells over the box Style"""
    result, open, on_ok = None, classmethod(Inner.open.__func__), Inner.on_ok
    press_ok = on_ok


# ---- Style

PARTS = (('number', '&Number'), ('align', 'A&lignment'), ('font', '&Font'), ('border', '&Border'), ('pattern', '&Patterns'), ('protect', 'P&rotection'))
OF = {'code': 'number', 'horizontal': 'align', 'indent': 'align', 'vertical': 'align', 'wrap': 'align', 'shrink': 'align', 'angle': 'align', 'font': 'font', 'fstyle': 'font',
      'size': 'font', 'line': 'font', 'strike': 'font', 'color': 'font', 'sides': 'border', 'back': 'pattern', 'locked': 'protect', 'hidden': 'protect'}


def described(s):
    """what stands behind the six ticks"""
    v, out = s['values'], {}
    out['number'] = s['code'] or ''
    a = [{'STANDARD': 'General', 'LEFT': 'Left', 'CENTER': 'Horizontal Center', 'RIGHT': 'Right', 'REPEAT': 'Fill', 'BLOCK': 'Justify'}.get(v['horizontal'], ''),
         {1: 'Top', 2: 'Vertical Center', 3: 'Bottom', 4: 'Vertical Justify'}.get(v['vertical'], 'Bottom') + ' Aligned' * (v['vertical'] in (1, 3, None))]
    a += ['Wrap Text'] * bool(v['wrap']) + ['Shrink to Fit'] * bool(v['shrink']) + (['%d Degrees' % s['angle']] if s['angle'] else []) + ['Vertical Text'] * bool(s['stacked'])
    out['align'] = ', '.join(x for x in a if x)
    out['font'] = '%s %s' % (v['font'], '%g' % float(v['size']) if v['size'] else '') + ('' if v['fstyle'] == 'Regular' else ', ' + v['fstyle']) + {1: ', Underline', 2: ', Double Underline'}.get(v['line'], '') + \
        ', Strikeout' * bool(v['strike'])
    on = [n for k, n in (('l', 'Left'), ('r', 'Right'), ('t', 'Top'), ('b', 'Bottom'), ('d', 'Diagonal'), ('u', 'Diagonal')) if s['sides'].get(k)]
    out['border'] = ', '.join(dict.fromkeys(on)) + ' Borders' if on else 'No Borders'
    out['pattern'] = 'Shaded' if s['back'] not in (None, -1) else 'No Shading'
    out['protect'] = ('Locked' if v['locked'] else 'Unlocked') + ', Hidden' * bool(v['hidden'])
    return out


def lines_of(t, wide, w):
    """a text in lines of that width"""
    out, now = [], ''
    for word in t.split(' '):
        more = (now + ' ' + word).strip()
        if now and w.create_pango_layout(more).get_pixel_size()[0] > wide:
            out.append(now)
            more = word
        now = more
    return out + [now]


class CellStyles(Box):
    title, W, H = 'Style', 381, 223

    def __init__(self, data, xid, keys):
        self.styles, self.inner, self.ops = data['styles'], False, []
        data['values'] = {'name': data['now'], **{k: False for k, _ in PARTS}}
        super().__init__(data, xid, keys)

    def content(self):
        o = [text(7, 17, '&Style name:'), combo('name', 81, 18, 212, (), edit=True), group(41, 'Style includes', 7, 285)]
        for i, (k, t) in enumerate(PARTS):
            y = 59 + 29 * i
            o += [check(k, 16, y, t), area('#d%d' % i, 102, y - 13, 190, 26)]
        return o + [btn('!ok', 301, 19, 74, 'OK'), btn('!cancel', 301, 48, 74, 'Cancel'), btn('!modify', 301, 78, 74, '&Modify...'), btn('!add', 301, 120, 74, '&Add'),
                    btn('!delete', 301, 149, 74, '&Delete'), btn('!merge', 301, 178, 74, 'M&erge...')]

    def made(self):
        self.names()
        self.quiet = False
        self.w['name'].get_child().connect('changed', lambda *_: self.chosen())
        for k, _t in PARTS:
            self.w[k].connect('toggled', self.ticked, k)
        self.chosen()

    def names(self):
        w = self.w['name']
        e = w.get_child()
        now = e.get_text()
        w._values = []
        w.remove_all()
        for n in sorted(self.styles, key=str.lower):
            w.append_text(n)
        e.set_text(now)

    def chosen(self):
        n = self.value('name')
        real = next((x for x in self.styles if x.lower() == n.strip().lower()), None)
        if real:
            self.draft = dict(self.styles[real], includes=list(self.styles[real]['includes']))
        self.quiet = True
        for k, _t in PARTS:
            self.w[k].set_active(k in self.draft['includes'])
        self.quiet = False
        self.w['!add'].set_sensitive(real is None and bool(n.strip()))
        self.w['!delete'].set_sensitive(real is not None and real != 'Normal')
        self.w['!merge'].set_sensitive(bool(self.data['books']))
        self.real = real
        self.queue_draw()

    def ticked(self, b, k):
        if not self.quiet:
            inc = [x for x in self.draft['includes'] if x != k] + ([k] if b.get_active() else [])
            self.draft = dict(self.draft, includes=inc)
            self.queue_draw()

    def text_of(self, i):
        return described(self.draft)[PARTS[i][0]]

    def draw_part(self, w, cr, i):
        if hasattr(self, 'draft'):
            rows = lines_of(self.text_of(i), 188, w)[:2]
            for n, t in enumerate(rows):
                words(w, cr, t, 0, 13 if len(rows) == 1 else 7 + 13 * n, color=BLACK if PARTS[i][0] in self.draft['includes'] else SHADOW)

    def write(self, name):
        """the draft becomes the style"""
        old = self.styles.get(name)
        if old != self.draft:
            self.styles[name] = self.draft
            self.ops.append({'do': 'write', 'name': name, 'style': self.draft})
            self.w['!cancel'].set_label('Close')

    def press_modify(self):
        d, self.inner = self.draft, True
        got = StyleCells.open(self, dict(self.data['more'], values=dict(d['values']), code=d['code'], angle=d['angle'], stacked=d['stacked'], back=d['back'], color=d['color'], sides=dict(d['sides']),
                                         rows=1, cols=1, many=False, mixed=[], tab=None))
        self.inner = False
        if got is None:
            return
        v, c = got, got['changed']
        new = dict(d, values=dict(d['values']), sides=dict(d['sides']), includes=list(d['includes']))
        for k in c:
            if k in new['values']:
                new['values'][k] = v[k]
            elif k == 'sides':
                new['sides'].update({a: list(b) for a, b in v['sides'].items()})
            elif k == 'angle':
                new['angle'], new['stacked'] = v['angle'], v['stacked']
            elif k in ('code', 'back', 'color'):
                new[k] = v[k]
            if OF.get(k) and OF[k] not in new['includes']:
                new['includes'].append(OF[k])
        self.draft = new
        if self.real:
            self.write(self.real)
        self.chosen() if self.real else self.queue_draw()

    def told(self, m):
        if 'styles' in m:
            self.merged(m['styles'])
        elif self.inner:
            for w in Gtk.Window.list_toplevels():
                if isinstance(w, StyleCells):
                    w.told(m)

    def press_add(self):
        n = self.value('name').strip()
        if n and not self.real:
            self.write(n)
            self.names()
            self.chosen()

    def press_delete(self):
        self.ops.append({'do': 'delete', 'name': self.real})
        del self.styles[self.real]
        self.w['!cancel'].set_label('Close')
        self.w['name'].get_child().set_text('Normal')
        self.names()
        self.chosen()

    def press_merge(self):
        got = MergeStyles.open(self, {'values': {}, 'books': self.data['books']})
        if got is not None:
            say({'ask': {'styles': got['book']}})

    def merged(self, new):
        same = [n for n in new if n in self.styles and new[n] != self.styles[n]]
        over = bool(same) and ask(self, 'Merge styles that have the same names?', Gtk.MessageType.QUESTION, ('_Yes', '_No')) if same else False
        keep = self.draft, self.real
        for n, s in new.items():
            if n not in self.styles or over and n in same:
                self.draft = s
                self.write(n)
        self.draft, self.real = keep
        self.names()
        self.chosen()

    def on_ok(self):
        n = self.value('name').strip()
        if not n:
            message(self, 'Style name is not valid.', Gtk.MessageType.WARNING, EXCEL)
            self.w['name'].grab_focus()
            return
        self.write(self.real or n)
        say({'ok': {'ops': self.ops, 'apply': self.real or n}})
        self.ops = []
        self.destroy()

    press_ok = on_ok

    def press_cancel(self):
        self.destroy()

    def destroy(self):
        if self.ops:                                        # Add and Delete are done at once in Excel; Close leaves them done
            say({'ok': {'ops': self.ops, 'apply': None}})
            self.ops = []
        super().destroy()


for _i in range(6):
    setattr(CellStyles, 'draw_d%d' % _i, lambda self, w, cr, i=_i: self.draw_part(w, cr, i))


class MergeStyles(Inner):
    title, W, H = 'Merge Styles', 262, 138

    def content(self):
        return [text(7, 14, '&Merge styles from:'), lst('#books', 7, 25, 160, 106), btn('!ok', 180, 36, 75, 'OK'), btn('!cancel', 180, 65, 75, 'Cancel')]

    def made(self):
        fill_list(self.w['#books'], self.data['books'])
        self.w['#books'].connect('row-activated', lambda *_: self.on_ok())

    def good(self, v):
        v['book'] = picked(self.w['#books'])
        return v['book'] >= 0


# ---- AutoFormat

SAMPLE = (('', 'Jan', 'Feb', 'Mar', 'Total'), ('East', 7, 7, 5, 19), ('West', 6, 4, 7, 17), ('South', 8, 7, 9, 24), ('Total', 21, 18, 21, 60))
WHAT = (('number', '&Number', 13, 0), ('font', '&Font', 154, 0), ('align', '&Alignment', 272, 0), ('border', '&Border', 13, 19), ('pattern', '&Patterns', 154, 19), ('width', '&Width/Height', 272, 19))


def ring(cr, x, y, w, h, a, b):
    """a frame one point wide, dark at the top and left"""
    fill(cr, x, y, w - 1, 1, a); fill(cr, x, y, 1, h - 1, a); fill(cr, x, y + h - 1, w, 1, b); fill(cr, x + w - 1, y, 1, h, b)


class SheetFormat(Box):
    title, W, H = 'AutoFormat', 479, 352
    MORE = 58
    BW, BH, STEP, TOP = 167, 87, 109, 5

    def __init__(self, data, xid, keys):
        self.at = 0
        super().__init__(dict(data, values={k: True for k, *_ in WHAT}), xid, keys)

    def content(self):
        return [area('#list', 6, 14, 375, 331), btn('!ok', 399, 28, 74, 'OK'), btn('!cancel', 399, 58, 74, 'Cancel'), btn('!options', 399, 87, 74, '&Options...'),
                box('', 6, 347, 384, 55, 'Formats to apply')] + [check(k, x, 366 + y, t) for k, t, x, y in WHAT]

    def page(self, name, content, W, H):
        p = super().page(name, content, W, H)
        self.leaf, self.low = p, [p.outer[i] for i, c in p.ctrl.items() if c.y > 344 and i in p.outer]
        return p

    def area(self, key, o):
        """the pictures of the tables, two in a row, behind a scroll bar"""
        out, frame, sw = Gtk.Fixed(), Gtk.DrawingArea(), Gtk.ScrolledWindow()
        frame.set_size_request(358, 331)
        frame.connect('draw', lambda _w, cr: (ring(cr, 0, 0, 358, 331, SHADOW, HILIGHT), ring(cr, 1, 1, 356, 329, HILIGHT, SHADOW)) and False)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.EXTERNAL)
        sw.set_size_request(354, 327)
        self.view = Pad(self, 'list')
        self.view.set_size_request(354, self.TOP + self.STEP * ((len(self.data['formats']) + 1) // 2))
        self.scroll = sw
        sw.add(self.view)
        sw.get_child().set_shadow_type(Gtk.ShadowType.NONE)
        self.view.connect('button-press-event', lambda _w, ev: self.on_ok() if ev.type == Gdk.EventType._2BUTTON_PRESS else False)
        bar = Gtk.Scrollbar.new(Gtk.Orientation.VERTICAL, sw.get_vadjustment())
        bar.set_size_request(17, 331)
        out.put(frame, 0, 0); out.put(sw, 2, 2); out.put(bar, 366, 0)
        return out

    def made(self):
        self.more(False)
        self.changed([k for k, *_ in WHAT], self.queue_draw)

    def first(self):
        self.view.grab_focus()
        return False

    def more(self, on):
        self.leaf.size = (self.W, self.H + (self.MORE if on else 0))
        self.leaf.set_size_request(*self.leaf.size)
        for x in self.low:
            x.set_no_show_all(not on)
            if on:
                x.show_all()
            x.set_visible(on)
        self.resize(1, 1)

    def press_options(self):
        self.more(True)
        self.w['!options'].set_sensitive(False)

    def place(self, i):
        return 6 + (i % 2) * 174, self.TOP + (i // 2) * self.STEP

    def click_list(self, x, y, moved):
        if moved or x < 0:
            return
        for i in range(len(self.data['formats'])):
            a, b = self.place(i)
            if a <= x < a + self.BW and b <= y < b + self.STEP - 4:
                self.choose(i)

    def choose(self, i):
        self.at = i
        y = self.place(i)[1]
        a = self.scroll.get_vadjustment()
        a.clamp_page(y - self.TOP, y + self.STEP - self.TOP + 4)
        self.view.queue_draw()

    def keys_list(self, ev):
        d = {Gdk.KEY_Up: -2, Gdk.KEY_Down: 2, Gdk.KEY_Left: -1, Gdk.KEY_Right: 1}.get(ev.keyval)
        if d and 0 <= self.at + d < len(self.data['formats']):
            self.choose(self.at + d)
        return d

    def draw_list(self, w, cr):
        fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), FACE)
        for i, (name, look, wide) in enumerate(self.data['formats']):
            x, y = self.place(i)
            if i == self.at:
                fill(cr, x, y, self.BW + 1, self.BH + 1, BLACK); fill(cr, x + 3, y + 3, self.BW - 5, self.BH - 5, WINDOW)
            else:
                ring(cr, x, y, self.BW, self.BH, SHADOW, HILIGHT); ring(cr, x + 1, y + 1, self.BW - 2, self.BH - 2, DKSHADOW, FACE)
                fill(cr, x + 2, y + 2, self.BW - 4, self.BH - 4, WINDOW)
            self.table(w, cr, look, wide, x + 1, y + 1)
            centred(w, cr, name, x, y + self.BH + 10, self.BW)

    def table(self, w, cr, look, wide, x0, y0):
        on = {k: self.value(k) if k in self.w else True for k, *_ in WHAT}
        cols = wide if on['width'] else [31, 31, 31, 31, 31]
        tops, high = [], 15
        x0 += (self.BW - 2 - sum(cols)) // 2
        y0 += (self.BH - 2 - 5 * high) // 2
        xs = [x0 + sum(cols[:c]) for c in range(6)]
        tops = [y0 + r * high for r in range(6)]
        cr.save()
        for r in range(5):
            for c in range(5):
                q = look[r][c]
                if on['pattern'] and q.get('back') is not None:
                    fill(cr, xs[c], tops[r], cols[c], high, split(q['back']))
        for r in range(5):
            for c in range(5):
                q, t = look[r][c], SAMPLE[r][c]
                money = on['number'] and q.get('money') and isinstance(t, int)
                lay = w.create_pango_layout(str(t))
                f = Pango.FontDescription('Arial')
                f.set_absolute_size((q.get('size', 10) if on['font'] else 10) * 1.12 * Pango.SCALE)
                if on['font']:
                    f.set_weight(Pango.Weight.BOLD if q.get('bold') else Pango.Weight.NORMAL)
                    f.set_style(Pango.Style.ITALIC if q.get('italic') else Pango.Style.NORMAL)
                lay.set_font_description(f)
                tw, th = lay.get_pixel_size()
                ink = split(q['color']) if on['font'] and q.get('color') else (0, 0, 0) if on['pattern'] and q.get('back') is not None else BLACK
                rgb(cr, ink)
                al = q.get('align') if on['align'] else None
                num = isinstance(t, int)
                x = xs[c] + (cols[c] - tw) // 2 if al == 'CENTER' else xs[c + 1] - tw - 2 if num or al == 'RIGHT' else xs[c] + 2
                y = tops[r] + (high - th) // 2
                cr.move_to(x, y)
                PangoCairo.show_layout(cr, lay)
                if money:
                    lay.set_text('$', -1)
                    cr.move_to(xs[c] + 2, y)
                    PangoCairo.show_layout(cr, lay)
        if on['border']:
            for r in range(5):
                for c in range(5):
                    for s, v in (look[r][c].get('lines') or {}).items():
                        x, y = (xs[c] if s in 'ltb' else xs[c + 1]), (tops[r] if s in 'tlr' else tops[r + 1])
                        n = (high if s in 'lr' else cols[c]) + 1
                        rule(cr, v[0], x, y, n, pen(v[1]), s in 'lr')
        cr.restore()

    def good(self, v):
        v['format'] = self.at
        return True


# ---- Row Height, Column Width, Standard Width

class OneNumber(Box):
    label, lo, hi, says = '', 0, 409, ''

    def content(self):
        x = self.AT
        return [text(8, 21, self.label), edit('n', x, 21, self.W - x - 8), btn('!ok', self.W // 2 - 77, 54, 74, 'OK'), btn('!cancel', self.W // 2 + 3, 54, 74, 'Cancel')]

    def good(self, v):
        t = v['n'].strip()
        if t == self.shown['n']:
            v['n'] = None                                   # nothing was typed: nothing changes
            return True
        try:
            v['n'] = float(t)
        except ValueError:
            v['n'] = -1
        return self.lo <= v['n'] <= self.hi or self.wrong('n', self.says)


class RowHeight(OneNumber):
    title, W, H, AT, label, says = 'Row Height', 172, 72, 79, '&Row height:', 'Row height must be between 0 and 409.'


class ColumnWidth(OneNumber):
    title, W, H, AT, label, hi, says = 'Column Width', 172, 72, 89, '&Column width:', 255, 'Column width must be between 0 and 255 characters.'


class StandardWidth(OneNumber):
    title, W, H, AT, label, hi, says = 'Standard Width', 214, 72, 137, '&Standard column width:', 255, 'Column width must be between 0 and 255 characters.'
