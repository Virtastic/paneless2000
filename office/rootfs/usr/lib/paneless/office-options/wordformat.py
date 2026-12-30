"""More boxes of Word 2000: Columns, Symbol, Borders and Shading (see boxes.py; the work is done by Office, pythonpath/paneless_wordformat.py).
Places and sizes were read from pictures of the original windows; where none was found (the pages Special Characters, Page Border and Shading) they
follow Microsoft's descriptions."""
from boxes import (Box, Inner, btn, group, fill_list, picked, message, say, width, w2kdlg, Gtk, Gdk, GLib, Pango, PangoCairo, cairo,
                   fill, edge, rgb, BLACK, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW)
from pages import head, text, check, radio, edit, combo, spin, lst, box, area
from wordboxes import Font, Paragraph, TabStops, Sheet, WordTabs, ColorBox, number, shown, words, COLORS, RGB, NAVY, WORD, GdkX11
from cplbase import SELBG, SELTEXT

GREY = (192, 192, 192)


def dark():
    """the colour scheme writes white on black.  The colours of cplbase always are those of the scheme in use: they are asked with tuple(), == would compare what they were at first"""
    return tuple(BLACK) != (0, 0, 0)


def frame_ink():
    """the frame of a chosen picture; in another colour scheme the scheme's own colour"""
    return (0, 0, 128) if tuple(SELBG) == NAVY else SELBG


def ink(v):
    return (v >> 16 & 255, v >> 8 & 255, v & 255)


class Choice(Gtk.EventBox):
    """pictures of which one is chosen: a click, the arrows, a double click for OK.  rects = [(x, y, w, h)], paint(cr, i, chosen) draws one"""
    def __init__(self, owner, rects, paint, at=-1, across=1, changed=None, twice=None):
        super().__init__()
        self.owner, self.rects, self.paint, self.at, self.across, self.changed, self.twice = owner, rects, paint, at, across, changed, twice
        self.off = set()
        self.set_visible_window(False)
        self.set_can_focus(True)
        self.get_style_context().add_class('w2k-tahoma')
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('key-press-event', self.keyed)
        for s in ('focus-in-event', 'focus-out-event'):
            self.connect(s, lambda *_: self.queue_draw())

    def draw(self, _w, cr):
        for i in range(len(self.rects)):
            self.paint(cr, i, i == self.at)
        return False

    def choose(self, i, tell=True):
        if i in self.off or not 0 <= i < len(self.rects):
            return
        self.at = i
        self.queue_draw()
        if tell and self.changed:
            self.changed(i)

    def press(self, _w, ev):
        for i, (x, y, w, h) in enumerate(self.rects):
            if ev.button == 1 and x <= ev.x < x + w and y <= ev.y < y + h and i not in self.off:
                self.grab_focus()
                if ev.type == Gdk.EventType.BUTTON_PRESS:
                    self.choose(i)
                elif ev.type == Gdk.EventType.DOUBLE_BUTTON_PRESS and self.twice:
                    self.twice()
                return True
        return False

    def keyed(self, _w, ev):
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        d = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -self.across, Gdk.KEY_Down: self.across}.get(ev.keyval)
        if d is None:
            return False
        i = max(self.at, 0) + d if self.at >= 0 else 0
        while 0 <= i < len(self.rects) and i in self.off:
            i += d
        self.choose(i)
        return True


class Tool(Gtk.EventBox):
    """a small button with a picture that stays down"""
    def __init__(self, paint, pressed, tip=''):
        super().__init__()
        self.paint, self.pressed, self.on, self.held = paint, pressed, False, False
        self.set_visible_window(False)
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.click)
        self.connect('key-press-event', lambda _w, ev: ev.keyval in (Gdk.KEY_space,) and (self.pressed() or True))
        for s in ('focus-in-event', 'focus-out-event', 'state-flags-changed'):
            self.connect(s, lambda *_: self.queue_draw())

    def click(self, _w, ev):
        if ev.button == 1:
            self.grab_focus()
            if ev.type == Gdk.EventType.BUTTON_PRESS:
                self.pressed()
        return True

    def draw(self, _w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        if self.on:
            fill(cr, 0, 0, W, H, DKSHADOW); fill(cr, 1, 1, W - 2, H - 2, SHADOW); fill(cr, 2, 2, W - 3, H - 3, FACE)
            fill(cr, 1, H - 2, W - 2, 1, HILIGHT); fill(cr, W - 2, 1, 1, H - 2, HILIGHT)
        else:
            edge(cr, 0, 0, W, H, 'raised')
        self.paint(cr, self.is_sensitive())
        if self.has_focus() and self.get_toplevel().get_focus_visible():
            rgb(cr, BLACK)
            cr.set_line_width(1); cr.set_dash([1, 1], 0.5)
            cr.rectangle(3.5, 3.5, W - 7, H - 7)
            cr.stroke()
            cr.set_dash([])
        return False


def caption(w, cr, t, cx, cy, grey=False):
    """a line of text around a middle, with its underlined letter"""
    lay = w.create_pango_layout(t.replace('&', ''))
    if '&' in t:
        i = len(t[:t.index('&')].encode())
        a = Pango.AttrList()
        u = Pango.attr_underline_new(Pango.Underline.SINGLE)
        u.start_index, u.end_index = i, i + 1
        a.insert(u)
        lay.set_attributes(a)
    tw, th = lay.get_pixel_size()
    for d, c in ((1, HILIGHT), (0, SHADOW)) if grey else ((0, BLACK),):
        rgb(cr, c)
        cr.move_to(round(cx - tw / 2) + d, round(cy - th / 2) + d)
        PangoCairo.show_layout(cr, lay)


class More(Sheet):
    """a Sheet whose pictures answer to letters as well, and with OK and Cancel in this order where the box has a row of buttons below its page"""
    def pictures(self):
        """{letter: action} of the page that is seen"""
        return {}

    def key(self, w, ev):
        if ev.state & Gdk.ModifierType.MOD1_MASK:
            do = self.pictures().get(chr(Gdk.keyval_to_unicode(ev.keyval) or 32).lower())
            if do:
                self.set_focus_visible(True)
                do()
                return True
        return super().key(w, ev)

    def buttons(self, gap):
        row = Gtk.Box()
        w = None
        for key, t, end, right in (((self.left + (False, 0)),) if self.left else ()) + (('cancel', 'Cancel', True, 0), ('ok', 'OK', True, 6)):
            w = Gtk.Button.new_with_mnemonic(w2kdlg.mnemonic(t))
            w.set_size_request(self.wide if end else max(self.wide, width(t) + 24), 22)
            for c in ('w2k-tahoma', 'paneless-cpl2-sized'):
                w.get_style_context().add_class(c)
            w.set_can_default(True)
            w.connect('clicked', lambda _b, k=key: getattr(self, 'press_' + k)())
            (row.pack_end if end else row.pack_start)(w, False, False, 0)
            w.set_margin_end(right)
            if key == 'ok':
                self.ok = w
            elif not end:
                self.w['!left'] = w
        return row


# ---- Columns

class Columns(More):
    title, W, H = 'Columns', 381, 286
    LEAST = 0.5

    def __init__(self, data, xid, keys):
        for i in range(3):
            setattr(self, 'turn_w%d' % i, lambda d, i=i: self.turn('w', i, d))
            setattr(self, 'turn_s%d' % i, lambda d, i=i: self.turn('s', i, d))
        v = data['values']
        self.cols, self.room, self.top, self.busy = [list(c) for c in v.pop('cols')], data['room'], 0, True
        v.update({k + str(i): '' for k in 'ws' for i in range(3)})
        super().__init__(data, xid, keys)

    def content(self):
        o = [box('', 5, 5, 238, 76, 'Presets'), area('#presets', 14, 20, 226, 58),
             text(14, 97, '&Number of columns:'), spin('count', 160, 97, 71, 1, 99),
             check('line', 262, 97, 'Line &between'),
             box('', 5, 119, 238, 135, 'Width and spacing'), text(32, 147, '&Col #:'), area('#cols', 14, 154, 61, 72),
             text(82, 147, 'W&idth:')] + [spin('w%d' % i, 82, 164 + 26 * i, 71, 0, 0, turn='turn_w%d' % i) for i in range(3)] + [
             text(160, 147, '&Spacing:')] + [spin('s%d' % i, 160, 164 + 26 * i, 71, 0, 0, turn='turn_s%d' % i) for i in range(3)] + [
             check('equal', 14, 240, '&Equal column width'),
             box('', 254, 119, 121, 135, 'Preview'), area('#page', 272, 136, 86, 110),
             text(14, 271, '&Apply to:'), combo('apply', 79, 271, 153, [tuple(x) for x in self.data['places']]),
             check('start', 254, 271, 'Start new col&umn'),
             btn('!ok', 266, 20, 98, 'OK'), btn('!cancel', 266, 46, 98, 'Cancel')]
        return o

    PRESETS = ('&One', 'T&wo', '&Three', '&Left', '&Right')

    def area(self, key, o):
        if key == '#presets':
            self.presets = Choice(self, [(1 + 45 * i, 1, 38, 39) for i in range(5)], self.draw_preset, -1, 1, self.preset, self.on_ok)
            return self.presets
        return super().area(key, o)

    def pictures(self):
        return {t[t.index('&') + 1].lower(): lambda i=i: (self.presets.grab_focus(), self.presets.choose(i)) for i, t in enumerate(self.PRESETS)}

    def draw_preset(self, cr, i, on):
        x, y, w, h = 1 + 45 * i, 1, 38, 39
        fill(cr, x, y, w, h, WINDOW)
        edge(cr, x, y, w, h, 'sunken')
        for a, b in (((9, 18),), ((9, 8), (19, 8)), ((9, 5), (15, 5), (21, 6)), ((9, 5), (16, 11)), ((9, 11), (22, 6)))[i]:
            for r in range(10):
                fill(cr, x + a, y + 9 + 2 * r, b, 1, BLACK)
        if on:
            for d in range(2):
                for q in ((3 + d, 3 + d, w - 6 - 2 * d, 1), (3 + d, h - 4 - d, w - 6 - 2 * d, 1), (3 + d, 3 + d, 1, h - 6 - 2 * d), (w - 4 - d, 3 + d, 1, h - 6 - 2 * d)):
                    fill(cr, x + q[0], y + q[1], q[2], q[3], frame_ink())
        caption(self, cr, self.PRESETS[i], x + w / 2 - 1, y + 49)

    def draw_cols(self, w, cr):
        for r in range(3):
            y, i = 1 + 26 * r, self.top + r
            fill(cr, 18, y, 42, 19, SHADOW); fill(cr, 19, y + 1, 41, 18, HILIGHT); fill(cr, 19, y + 1, 40, 17, FACE)
            if i < len(self.cols):
                caption(w, cr, '%d:' % (i + 1), 40, y + 9, i > 0 and self.value('equal'))

    def draw_page(self, _w, cr):
        fill(cr, 2, 2, 84, 108, BLACK); fill(cr, 0, 0, 84, 108, BLACK); fill(cr, 1, 1, 82, 106, WINDOW)
        if self.busy:
            return
        x, k = 12.0, 59 / max(0.1, self.room)
        for i, (w, s) in enumerate(self.cols):
            a, b = round(x), max(2, round(w * k))
            for r in range(44):
                fill(cr, a, 12 + 2 * r, b, 1, BLACK)
            if self.value('line') and i < len(self.cols) - 1:
                fill(cr, round(x + (w + s / 2) * k), 12, 1, 87, BLACK)
            x += (w + s) * k

    # -- the numbers
    def made(self):
        super().made()
        self.bar = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL)
        self.bar.get_adjustment().configure(0, 0, 0, 1, 3, 3)
        self.bar.set_size_request(16, 70)
        self.body.put(self.bar, 14, 155)
        self.bar.set_no_show_all(True)
        self.bar.get_adjustment().connect('value-changed', self.rolled)
        self.busy = False
        self.rows()
        self.w['count'].connect('changed', self.counted)
        self.w['equal'].connect('toggled', self.equalled)
        self.w['line'].connect('toggled', lambda *_: self.queue_draw())
        self.w['apply'].connect('changed', self.placed)
        for i in range(3):
            for k in 'ws':
                self.w[k + str(i)].connect('focus-out-event', lambda _w, _e, k=k, i=i: self.typed(k, i) and False)
        self.placed()
        self.start.update(cols=[list(c) for c in self.cols])

    def placed(self, *_):
        on = self.value('apply') == 'on'
        if not on:
            self.w['start'].set_active(False)
        self.w['start'].set_sensitive(on)

    def rows(self):
        """the rows and the pictures say what self.cols says"""
        self.busy = True
        n, eq = len(self.cols), self.w['equal'].get_active()
        self.bar.set_visible(n > 3)
        self.bar.get_adjustment().set_upper(max(3, n))
        self.top = max(0, min(self.top, n - 3))
        for r in range(3):
            i = self.top + r
            for k, on, t in (('w', i < n, i < n and self.cols[i][0]), ('s', i < n - 1, i < n - 1 and self.cols[i][1])):
                self.w[k + str(r)].set_text(shown(t, '"') if on else '')
                self.on(k + str(r), on and not (eq and i))
        if self.w['count'].get_text() != str(n):
            self.w['count'].set_text(str(n))
        self.w['equal'].set_sensitive(n > 1)
        self.presets.choose(self.kind_now(), False)
        self.presets.at = self.kind_now()
        self.busy = False
        self.queue_draw()

    def kind_now(self):
        c, eq = self.cols, self.w['equal'].get_active()
        if len(c) == 1:
            return 0
        if eq:
            return {2: 1, 3: 2}.get(len(c), -1)
        if len(c) == 2:
            third = (self.room - c[0][1]) / 3
            if abs(c[0][0] - third) < 0.02:
                return 3
            if abs(c[1][0] - third) < 0.02:
                return 4
        return -1

    def rolled(self, a):
        if int(a.get_value()) != self.top:
            self.top = int(a.get_value())
            self.rows()

    def evenly(self, n, s=None):
        s = (self.cols[0][1] or 0.5) if s is None else s
        if n > 1:
            s = max(0, min(s, (self.room - n * self.LEAST) / (n - 1)))
        w = (self.room - (n - 1) * s) / n
        self.cols = [[w, s] for _ in range(n)]

    def most(self):
        return max(1, int(self.room / self.LEAST + 0.01))

    def preset(self, i):
        self.w['equal'].set_active(i < 3)
        if i < 3:
            self.evenly(i + 1, 0.5 if len(self.cols) == 1 else None)
        else:
            s = self.cols[0][1] if len(self.cols) > 1 else 0.5
            a = (self.room - s) / 3
            self.cols = [[a, s], [2 * a, s]] if i == 3 else [[2 * a, s], [a, s]]
        self.rows()

    def counted(self, *_):
        t = self.w['count'].get_text()
        if self.busy or not t.isdigit() or not 1 <= int(t) <= self.most():
            return
        n = int(t)
        if n != len(self.cols):
            if n == 1 or len(self.cols) == 1:
                self.busy = True
                self.w['equal'].set_active(True)
                self.busy = False
            if self.w['equal'].get_active():
                self.evenly(n, 0.5 if len(self.cols) == 1 else None)
            else:
                self.evenly(n)
            self.rows()

    def equalled(self, *_):
        if not self.busy:
            if self.w['equal'].get_active():
                self.evenly(len(self.cols))
            self.rows()

    def typed(self, k, r):
        """a width or a gap was written: the others make room"""
        i = self.top + r
        n = number(self.value(k + str(r)), '"')
        if self.busy or i >= len(self.cols) or n is None or k == 's' and i >= len(self.cols) - 1:
            return
        c, old = self.cols, self.cols[i][k == 's']
        if shown(n, '') == shown(old, ''):
            return
        many = len(c)
        if self.w['equal'].get_active():
            if many == 1:
                n = self.room
            elif k == 's':
                self.evenly(many, max(0, n))
            else:
                n = max(self.LEAST, min(n, self.room / many))
                self.cols = [[n, (self.room - many * n) / (many - 1)] for _ in range(many)]
        else:
            other = i + 1 if i + 1 < many else i - 1
            room = c[other][0] - self.LEAST
            if k == 'w':
                n = max(self.LEAST, min(n, old + room))
                c[i][0] = n
            else:
                n = max(0, min(n, old + room))
                c[i][1] = n
            c[other][0] -= n - old
        self.rows()

    def turn(self, k, r, d):
        n = number(self.value(k + str(r)), '"')
        if n is not None:
            self.w[k + str(r)].set_text(shown(max(0, round(n + d * 0.1, 2)), '"'))
            self.typed(k, r)

    def number(self, key, v):
        if key != 'count':
            return True
        t = v[key].strip()
        if not t.isdigit() or not 1 <= int(t) <= self.most():
            return self.wrong(key, 'The number must be between 1 and %d.' % self.most())
        v[key] = int(t)
        return True

    def good(self, v):
        for r in range(3):
            for k in 'ws':
                if self.w[k + str(r)].get_sensitive() and number(self.value(k + str(r)), '"') is None:
                    return self.wrong(k + str(r), 'This is not a valid measurement.')
                self.typed(k, r)
        v['cols'] = self.cols
        near = lambda a: [[round(x, 2) for x in c] for c in a]
        v['changed'] = [k for k in ('line', 'equal', 'apply', 'start') if v[k] != self.start.get(k)] + (['cols'] if near(self.cols) != near(self.start['cols']) else [])
        return True


# ---- Symbol

SPECIALS = [('\u2014', '\u2014', 'Em Dash'), ('\u2013', '\u2013', 'En Dash'), ('\u2011', '-', 'Nonbreaking Hyphen'), ('\u00ad', '\u00ac', 'Optional Hyphen'), ('\u2003', '', 'Em Space'),
            ('\u2002', '', 'En Space'), ('\u2005', '', '1/4 Em Space'), ('\u00a0', '\u00b0', 'Nonbreaking Space'), ('\u00a9', '\u00a9', 'Copyright'), ('\u00ae', '\u00ae', 'Registered'),
            ('\u2122', '\u2122', 'Trademark'), ('\u00a7', '\u00a7', 'Section'), ('\u00b6', '\u00b6', 'Paragraph'), ('\u2026', '\u2026', 'Ellipsis'), ('\u2018', '\u2018', 'Single Opening Quote'),
            ('\u2019', '\u2019', 'Single Closing Quote'), ('\u201c', '\u201c', 'Double Opening Quote'), ('\u201d', '\u201d', 'Double Closing Quote')]
SUBSETS = [(0x20, 0x7E, 'Basic Latin'), (0xA0, 0xFF, 'Latin-1'), (0x100, 0x17F, 'Latin Extended-A'), (0x180, 0x24F, 'Latin Extended-B'), (0x250, 0x2AF, 'IPA Extensions'),
           (0x2B0, 0x2FF, 'Spacing Modifier Letters'), (0x300, 0x36F, 'Combining Diacritical Marks'), (0x370, 0x3FF, 'Basic Greek'), (0x400, 0x4FF, 'Cyrillic'), (0x530, 0x58F, 'Armenian'),
           (0x590, 0x5FF, 'Hebrew'), (0x600, 0x6FF, 'Arabic'), (0x1E00, 0x1EFF, 'Latin Extended Additional'), (0x1F00, 0x1FFF, 'Greek Extended'), (0x2000, 0x206F, 'General Punctuation'),
           (0x2070, 0x209F, 'Superscripts and Subscripts'), (0x20A0, 0x20CF, 'Currency Symbols'), (0x2100, 0x214F, 'Letterlike Symbols'), (0x2150, 0x218F, 'Number Forms'),
           (0x2190, 0x21FF, 'Arrows'), (0x2200, 0x22FF, 'Mathematical Operators'), (0x2300, 0x23FF, 'Miscellaneous Technical'), (0x2460, 0x24FF, 'Enclosed Alphanumerics'),
           (0x2500, 0x257F, 'Box Drawing'), (0x2580, 0x259F, 'Block Elements'), (0x25A0, 0x25FF, 'Geometric Shapes'), (0x2600, 0x26FF, 'Miscellaneous Symbols'), (0x2700, 0x27BF, 'Dingbats'),
           (0xE000, 0xF8FF, 'Private Use Area'), (0xFB00, 0xFB4F, 'Alphabetic Presentation Forms'), (0xFFF0, 0xFFFF, 'Specials')]
ACROSS, DOWN, CX, CY = 28, 8, 17, 22
FACES = {}


def face(name):
    """(the letters a font has, does it hold signs only?)"""
    if name not in FACES:
        out, signs = [], False
        fonts = PangoCairo.FontMap.get_default()
        ctx = fonts.create_context()
        d = Pango.FontDescription()
        d.set_family(name)
        d.set_absolute_size(14 * Pango.SCALE)
        f = ctx.load_font(d)
        cov = f.get_coverage(Pango.Language.from_string('en')) if f is not None else None
        if cov is not None:
            exact = Pango.CoverageLevel.EXACT
            signs = cov.get(0xF041) == exact and cov.get(0x41) != exact or name in ('Symbol', 'Wingdings', 'Webdings')
            for a, b, _n in SUBSETS:
                out += [c for c in range(a, b + 1) if cov.get(c) == exact]
        FACES[name] = (out, signs)
    return FACES[name]


class Signs(Gtk.EventBox):
    """the field of signs with the chosen one enlarged"""
    def __init__(self, owner):
        super().__init__()
        self.owner, self.chars, self.font, self.top, self.at, self.signs = owner, [], '', 0, 0, False
        self.set_visible_window(False)
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('motion-notify-event', lambda _w, ev: self.point(ev.x, ev.y))
        self.connect('scroll-event', lambda _w, ev: self.roll({Gdk.ScrollDirection.UP: -3, Gdk.ScrollDirection.DOWN: 3}.get(ev.direction, 0)))
        self.connect('key-press-event', self.keyed)
        for s in ('focus-in-event', 'focus-out-event'):
            self.connect(s, lambda *_: self.queue_draw())

    def letter(self, w, c, px):
        if self.font == 'Symbol' and 0xF080 <= c < 0xF100:      # this font keeps its signs at the places of the old Macintosh letters
            c = ord(bytes([c - 0xF000]).decode('mac_roman'))
        lay = w.create_pango_layout(chr(c))
        d = Pango.FontDescription()
        d.set_family(self.font)
        d.set_absolute_size(px * Pango.SCALE)
        lay.set_font_description(d)
        return lay

    def put(self, cr, i, x, y, w, h, px, color):
        if i >= len(self.chars) or self.chars[i] is None:
            return
        lay = self.letter(self, self.chars[i], px)
        tw, th = lay.get_pixel_size()
        rgb(cr, color)
        cr.move_to(x + (w - tw) / 2, round(y + (h - th) / 2))
        PangoCairo.show_layout(cr, lay)

    def draw(self, _w, cr):
        W, H = ACROSS * CX + 1, DOWN * CY + 1
        fill(cr, 0, 0, W + 1, H + 1, HILIGHT); fill(cr, 0, 0, W, H, WINDOW)
        for r in range(DOWN + 1):
            fill(cr, 0, r * CY, W, 1, BLACK)
        for c in range(ACROSS + 1):
            fill(cr, c * CX, 0, 1, H, BLACK)
        for r in range(DOWN):
            for c in range(ACROSS):
                i = (self.top + r) * ACROSS + c
                if i < len(self.chars) and self.chars[i] is None:
                    x, y = c * CX + 5, r * CY + 5
                    fill(cr, x, y, 8, 12, BLACK); fill(cr, x + 1, y + 1, 6, 10, WINDOW)
                self.put(cr, i, c * CX, r * CY, CX, CY, 14, BLACK)
        r, c = divmod(self.at, ACROSS)
        r -= self.top
        if 0 <= r < DOWN and self.at < len(self.chars):
            w, h = 36, 38
            x, y = max(0, min(c * CX + (CX - w) // 2, W - w)), max(0, min(r * CY + (CY - h) // 2, H - h))
            fill(cr, x, y, w, h, SELBG)
            self.put(cr, self.at, x, y, w, h, 26, SELTEXT)
        return False

    def choose(self, i, roll=True):
        self.at = max(0, min(i, len(self.chars) - 1))
        r = self.at // ACROSS
        if r < self.top or r >= self.top + DOWN:
            self.top = r if r < self.top else r - DOWN + 1
        self.owner.chosen()
        self.queue_draw()

    def roll(self, d):
        self.top = max(0, min(self.top + d, self.lines() - DOWN))
        self.owner.chosen()
        self.queue_draw()
        return True

    def lines(self):
        return max(DOWN, -(-len(self.chars) // ACROSS))

    def point(self, x, y):
        i = (self.top + int(y // CY)) * ACROSS + int(x // CX)
        if 0 <= x < ACROSS * CX and 0 <= y < DOWN * CY and i < len(self.chars):
            self.choose(i)
        return True

    def press(self, _w, ev):
        self.grab_focus()
        if ev.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self.owner.press_ok()
        elif ev.button == 1:
            self.point(ev.x, ev.y)
        return True

    def keyed(self, _w, ev):
        d = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -ACROSS, Gdk.KEY_Down: ACROSS, Gdk.KEY_Page_Up: -ACROSS * DOWN, Gdk.KEY_Page_Down: ACROSS * DOWN,
             Gdk.KEY_Home: -self.at, Gdk.KEY_End: len(self.chars)}.get(ev.keyval)
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        if d is not None:
            if 0 <= self.at + d < len(self.chars) or ev.keyval in (Gdk.KEY_Home, Gdk.KEY_End, Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
                self.choose(self.at + d)
            return True
        u = Gdk.keyval_to_unicode(ev.keyval)
        if u > 32:                                              # a letter jumps to its sign
            u = u + 0xF000 if self.signs and 0xF000 + u in self.chars else u
            if u in self.chars:
                self.choose(self.chars.index(u))
            return True
        return False


class SymbolTabs(WordTabs):
    LETTERS = {'Symbols': 'S', 'Special Characters': 'p'}


class Symbol(More):
    """stays open: every Insert puts one more sign into the document.  With one = True (from another box) OK gives the sign back"""
    title, W, H = 'Symbol', 519, 257
    letters, tabs_class, wide = SymbolTabs.LETTERS, SymbolTabs, 102
    one = False

    def __init__(self, data, xid, keys):
        data['values']['subset'] = 0
        super().__init__(data, xid, keys)

    def content(self):
        fonts = [('', '(normal text)')] + [(f, f) for f in self.data['fonts']]
        return {'Symbols': [text(9, 17, '&Font:'), combo('font', 50, 17, 180, fonts), text(270, 17, 'S&ubset:', key='#sub'), combo('subset', 312, 17, 185, [(0, '')]),
                            area('#signs', 10, 38, ACROSS * CX + 2, DOWN * CY + 2), btn('!auto', 10, 236, 103, '&AutoCorrect...'), btn('!key', 128, 236, 103, 'Shortcut &Key...'),
                            text(262, 236, 'Shortcut key:', key='#k1w'), text(330, 236, '', 180, key='#k1')],
                'Special Characters': [text(9, 13, '&Character:'), text(264, 13, 'Shortcut key:'), lst('#list', 10, 24, 497, 190),
                                       btn('!auto2', 10, 236, 103, 'AutoCo&rrect...'), btn('!key2', 128, 236, 103, 'Shortcut &Key...')]}

    def area(self, key, o):
        if key == '#signs':
            self.signs = Signs(self)
            return self.signs
        return super().area(key, o)

    def has(self, key):
        return key == 'subset' or super().has(key)

    def buttons(self, gap):
        row = super().buttons(gap)
        self.ok.set_label('_Insert') if not self.one else None
        self.cancel = next(b for b in row.get_children() if b is not self.ok)
        return row

    def page(self, name, content, W, H):
        p = super().page(name, content, W, H)
        if name == 'Symbols':
            self.bar = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL)
            self.bar.set_size_request(16, DOWN * CY + 2)
            self.bar.set_no_show_all(True)
            p.put(self.bar, 10 + ACROSS * CX + 3, 38)
        return p

    def named(self, keys):
        import customize                                        # the names of the keys, as in Tools > Customize > Keyboard
        minus = {(1288, 2): 'Ctrl+-', (1288, 3): 'Ctrl+_', (1288, 6): 'Alt+Ctrl+-'}       # LibreOffice does not tell the two keys apart
        self.data['keys'] = {k: minus.get(tuple(v)) or customize.key_name(v) for k, v in keys.items()}

    def made(self):
        self.named(self.data['keys'])
        if not self.one:
            self.set_modal(False)
            self.set_skip_taskbar_hint(True)
        super().made()
        self.busy = False
        self.bar.get_adjustment().connect('value-changed', lambda a: self.busy or self.signs.top == int(a.get_value()) or self.signs.roll(int(a.get_value()) - self.signs.top))
        tv = self.w['#list']
        m = Gtk.ListStore(str, str, str)
        for c in tv.get_columns():
            tv.remove_column(c)
        for i, w in enumerate((36, 217, -1)):
            r = Gtk.CellRendererText(ypad=0)
            r.set_fixed_size(-1, 14)
            c = Gtk.TreeViewColumn('', r, text=i)
            if w > 0:
                c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(w)
            tv.append_column(c)
        tv.get_style_context().add_class('w2k-office')
        tv.set_enable_search(False)
        tv.set_model(m)
        self.list_keys()
        tv.connect('row-activated', lambda *_: self.press_ok())
        self.w['font'].connect('changed', lambda *_: self.font())
        self.w['subset'].connect('changed', self.subset)
        self.font(self.data.get('char'))
        for k in ('!auto', '!auto2', '!key', '!key2'):
            if self.one:
                self.w[k].hide(); self.w[k].set_no_show_all(True)

    def list_keys(self):
        m = self.w['#list'].get_model()
        at = max(0, picked(self.w['#list']))
        m.clear()
        for c, sign, name in SPECIALS:
            m.append([sign, name, self.data['keys'].get(c, '')])
        self.w['#list'].set_cursor(Gtk.TreePath(at))

    def font(self, char=None):
        name = self.value('font') or self.data['normal']
        have, only = face(name)
        s = self.signs
        s.font, s.signs = name, only
        if only:
            low = {c & 0xFF: c for c in have if 0xF000 <= c < 0xF100 or 0x20 <= c < 0x100}
            if name == 'Symbol' and 0xF041 not in have:
                low = {c: 0xF000 + c for c in range(0x20, 0x100) if c < 0x7F or c > 0xA0 and c not in (0xF0, 0xFF)}
            s.chars = [low.get(c) for c in range(0x20, 0x100)]
        else:
            s.chars = have
        s.top = 0
        cb = self.w['subset']
        self.busy = True
        names = [] if only else [(i, n) for i, (a, b, n) in enumerate(SUBSETS) if any(a <= c <= b for c in have)]
        cb.remove_all()
        cb._values = [i for i, _n in names]
        for _i, n in names:
            cb.append_text(n)
        cb.set_visible(bool(names)); cb.set_no_show_all(True)
        self.w['#sub'].set_visible(bool(names)); self.w['#sub'].set_no_show_all(True)
        self.busy = False
        s.choose(s.chars.index(char) if char and char in s.chars else next((i for i, c in enumerate(s.chars) if c and c & 0xFF != 0x20), 0))

    def subset(self, *_):
        i = self.w['subset'].get_active()
        if self.busy or i < 0:
            return
        a, b, _n = SUBSETS[self.w['subset']._values[i]]
        s = self.signs
        first = next(n for n, c in enumerate(s.chars) if a <= c <= b)
        s.top = max(0, min(first // ACROSS, s.lines() - DOWN))
        s.choose(first)

    def chosen(self):
        s = self.signs
        a = self.bar.get_adjustment()
        self.busy = True
        a.configure(s.top, 0, s.lines(), 1, DOWN, DOWN)
        self.bar.set_visible(s.lines() > DOWN)
        c = s.chars[s.at] if s.chars else None
        if c is not None and self.w['subset'].get_visible():
            i = next((i for i, (a_, b, _n) in enumerate(SUBSETS) if a_ <= c <= b), None)
            if i in self.w['subset']._values:
                self.w['subset'].set_active(self.w['subset']._values.index(i))
        self.busy = False
        k = self.data['keys'].get(self.sign_key(), '')
        self.w['#k1'].set_text(k)

    def sign_key(self):
        """how Office knows the chosen sign: the sign, and its font if it has one of its own"""
        s = self.signs
        c = s.chars[s.at] if s.chars else None
        if c is None:
            return ''
        return chr(c) + ('|' + s.font if self.value('font') else '')

    def key(self, w, ev):
        done = super().key(w, ev)
        c = chr(Gdk.keyval_to_unicode(ev.keyval) or 32).lower()
        if done and ev.state & Gdk.ModifierType.MOD1_MASK and c == self.letters[self.tabs.at].lower():      # Alt+S, Alt+P: the signs themselves have the keys
            (self.signs if self.tabs.at == 'Symbols' else self.w['#list']).grab_focus()
        return done

    def now(self):
        if self.tabs.at == 'Symbols':
            c = self.signs.chars[self.signs.at] if self.signs.chars else None
            return None if c is None else {'char': chr(c), 'font': self.signs.font if self.value('font') else '', 'signs': self.signs.signs}
        i = picked(self.w['#list'])
        return {'char': SPECIALS[i][0], 'font': '', 'signs': False} if i >= 0 else None

    def press_ok(self):
        n = self.now()
        if n is None:
            return
        if self.one:
            self.result = n
            self.destroy()
            return
        say({'ask': dict(n, act='insert')})
        self.cancel.set_label('Close')

    on_ok = press_ok

    def press_auto(self):
        n = self.now()
        if n:
            say({'ask': dict(n, act='auto')})
            self.destroy()

    press_auto2 = press_auto

    def press_key(self):
        n = self.now()
        if n:
            name = next((t for s, _x, t in SPECIALS if s == n['char']), None) if not n['font'] else None
            ShortcutKey.open(self, {'values': {'new': ''}, 'sign': n, 'cat': 'Common Symbols', 'name': name or ('%s: %d' % (n['font'], ord(n['char'])) if n['font'] else n['char']),
                                    'about': 'Inserts the %s character' % (name or n['font'] or n['char'])})

    press_key2 = press_key

    def told(self, m):
        if 'keys' in m:
            self.named(m['keys'])
            self.list_keys()
            self.chosen()
        if self.inner is not None and hasattr(self.inner, 'told'):
            self.inner.told(m)
        if 'front' in m:
            self.present_with_time(GdkX11.x11_get_server_time(self.get_window()))
        if 'quit' in m:
            self.destroy()

    inner = None


class OneSymbol(Symbol, Inner):
    """the same field for another box that needs a sign"""
    one = True


class ShortcutKey(Inner):
    """Customize Keyboard for one sign or style"""
    title, W, H = 'Customize Keyboard', 376, 219

    def content(self):
        return [text(9, 15, '&Categories:'), lst('#cats', 9, 25, 102, 76), text(119, 15, 'C&ommands:'), lst('#cmds', 119, 25, 139, 76),
                text(9, 110, 'Press &new shortcut key:'), edit('new', 9, 126, 134), text(152, 110, 'C&urrent keys:'), lst('#keys', 152, 117, 106, 42),
                text(9, 145, 'Currently assigned to:', key='#a'), text(9, 158, '[unassigned]', 138, key='#who'), box('', 9, 166, 249, 47, 'Description'), text(17, 190, '', 234, key='#about'),
                btn('!cancel', 285, 32, 75, 'Close'), btn('!assign', 285, 74, 75, '&Assign'), btn('!remove', 285, 99, 75, '&Remove'),
                text(267, 172, 'Sa&ve changes in:'), combo('', 267, 189, 98, (), shown='Normal.dot')]

    def made(self):
        import customize                                        # the names of the keys, as in Tools > Customize > Keyboard
        self.cz = customize
        c = self.data['sign']
        fill_list(self.w['#cats'], [self.data['cat']])
        fill_list(self.w['#cmds'], [self.data['name']])
        self.w['#about'].set_text(self.data['about'])
        e = self.w['new']
        e.set_editable(False)
        e.connect('key-press-event', self.typed)
        e.grab_focus()
        self.code = None
        self.parent_box().inner = self
        self.connect('destroy', lambda *_: setattr(self.parent_box(), 'inner', None))
        say({'ask': dict(c, act='keys')})
        self.state([])

    def parent_box(self):
        return self._up

    @classmethod
    def open(cls, parent, data):
        cls._up = parent
        return super().open(parent, data)

    def state(self, keys):
        self.have = keys
        fill_list(self.w['#keys'], [self.cz.key_name(k) for k in keys])
        self.w['!remove'].set_sensitive(bool(keys))
        self.w['!assign'].set_sensitive(self.code is not None)
        for k in ('#a', '#who'):
            self.w[k].set_visible(self.code is not None); self.w[k].set_no_show_all(True)

    def typed(self, e, ev):
        cz, name = self.cz, Gdk.keyval_name(ev.keyval)
        mods = (cz.SHIFT if ev.state & Gdk.ModifierType.SHIFT_MASK else 0) | (cz.CTRL if ev.state & Gdk.ModifierType.CONTROL_MASK else 0) | (cz.ALT if ev.state & Gdk.ModifierType.MOD1_MASK else 0)
        if name in ('Tab', 'ISO_Left_Tab') and not mods & (cz.CTRL | cz.ALT) or name in ('Escape', 'Return') and not mods:
            return False
        if name == 'BackSpace' and not mods:
            self.code = None
            e.set_text('')
            self.state(self.have)
            return True
        if mods & cz.SHIFT:
            ok, plain, *_ = Gdk.Keymap.get_default().translate_keyboard_state(ev.hardware_keycode, Gdk.ModifierType(0), ev.group)
            name = Gdk.keyval_name(plain) if ok and Gdk.keyval_name(plain) in cz.KEYS else name
        if name not in cz.KEYS:
            return True
        code = cz.KEYS[name][0]
        if not mods & (cz.CTRL | cz.ALT) and not 768 <= code < 800 and code not in (1285, 1286):
            e.error_bell()
            return True
        self.code = [code, mods]
        e.set_text(cz.key_name(self.code))
        e.set_position(-1)
        say({'ask': {'act': 'who', 'key': self.code}})
        self.state(self.have)
        return True

    def told(self, m):
        if 'who' in m:
            self.w['#who'].set_text(m['who'] or '[unassigned]')
        if 'mine' in m:
            self.state(m['mine'])

    def press_assign(self):
        say({'ask': dict(self.data['sign'], act='assign', key=self.code)})
        self.code = None
        self.w['new'].set_text('')
        self.w['new'].grab_focus()

    def press_remove(self):
        i = max(0, picked(self.w['#keys']))
        say({'ask': dict(self.data['sign'], act='unassign', key=self.have[i])})

    def on_ok(self):
        if self.code:
            self.press_assign()


# ---- Borders and Shading

# LibreOffice's kind of line, (thickness of its parts in the list, pattern); None: Word has it, LibreOffice not
SOLID, DOTTED, DASHED, DOUBLE, THINTHICK_S, THINTHICK_M, THINTHICK_L, THICKTHIN_S, THICKTHIN_M, THICKTHIN_L, EMBOSSED, ENGRAVED, OUTSET, INSET, FINE, _DT, DASHDOT, DASHDOTDOT = range(18)
STROKES = [SOLID, DOTTED, FINE, DASHED, DASHDOT, DASHDOTDOT, DOUBLE, THINTHICK_S, THICKTHIN_S, THINTHICK_M, THICKTHIN_M, THINTHICK_L, THICKTHIN_L, EMBOSSED, ENGRAVED, OUTSET, INSET]
DASHES = {DOTTED: (1, 1), FINE: (3, 1), DASHED: (4, 4), DASHDOT: (7, 3, 3, 3), DASHDOTDOT: (7, 3, 2, 2, 2, 3)}
WIDTHS = [(0.25, '\u00bc pt'), (0.5, '\u00bd pt'), (0.75, '\u00be pt'), (1, '1 pt'), (1.5, '1 \u00bd pt'), (2.25, '2 \u00bc pt'), (3, '3 pt'), (4.5, '4 \u00bd pt'), (6, '6 pt')]


def parts(style, pt):
    """how thick the lines and gaps of a border are, in pixels, from the outer side"""
    t = max(1, round(pt * 4 / 3))
    if style == DOUBLE:
        return t, t, t
    if style in (THINTHICK_S, THINTHICK_M, THINTHICK_L):
        return (1, {THINTHICK_S: 1, THINTHICK_M: max(1, t // 2), THINTHICK_L: max(2, t)}[style], max(2, t))
    if style in (THICKTHIN_S, THICKTHIN_M, THICKTHIN_L):
        return parts({THICKTHIN_S: THINTHICK_S, THICKTHIN_M: THINTHICK_M, THICKTHIN_L: THINTHICK_L}[style], pt)[::-1]
    return (t,)


def stroke(cr, line, x, y, n, down=False, back=False):
    """a border from (x, y), n long; back: seen from the other side (right, bottom)"""
    style, pt, color = line
    c = BLACK if color in (-1, None, 0) and dark() else ink(0 if color in (-1, None) else color)      # automatic is white on black paper
    p = parts(style, pt)
    p = p[::-1] if back else p
    at = 0
    put = (lambda a, b, w, h, k: fill(cr, x + b, y + a, h, w, k)) if down else (lambda a, b, w, h, k: fill(cr, x + a, y + b, w, h, k))
    if style in (EMBOSSED, ENGRAVED, OUTSET, INSET):
        t = max(2, p[0])
        light = (style in (EMBOSSED, OUTSET)) != back
        put(0, 0, n, t - t // 2, GREY if light else SHADOW)
        put(0, t - t // 2, n, t // 2, SHADOW if light else GREY)
        return
    for i, t in enumerate(p):
        if i % 2 == 0:
            d = DASHES.get(style)
            if d is None:
                put(0, at, n, t, c)
            else:
                k = max(1, t) if style != DOTTED or t < 2 else t
                a, j = 0, 0
                while a < n:
                    if j % 2 == 0:
                        put(a, at, min(d[j % len(d)] * k, n - a), t, c)
                    a += d[j % len(d)] * k
                    j += 1
        at += t


SETTINGS = {'paragraph': ('&None', 'Bo&x', 'Sh&adow', '3-&D', 'C&ustom'), 'table': ('&None', 'Bo&x', '&All', 'Gri&d', 'C&ustom')}
SIDES = ('top', 'bottom', 'left', 'right')
CLEAR = [(0, 'Clear'), (100, 'Solid (100%)')] + [(p, '%g%%' % p) for p in (5, 10, 12.5, 15, 17.5, 20, 22.5, 25, 27.5, 30, 32.5, 35, 37.5, 40, 42.5, 45, 47.5, 50, 52.5, 55, 57.5, 60, 62.5, 65, 67.5, 70,
                                                                                72.5, 75, 77.5, 80, 82.5, 85, 87.5, 90, 92.5, 95, 97.5)]
GREYS = (5, 10, 12.5, 15, 17.5, 20, 22.5, 25, 27.5, 30, 35, 37.5, 40, 45, 50, 55, 60, 62.5, 65, 70, 75, 80, 85, 87.5)


def mixed(back, percent, dots):
    """the colour that a pattern of dots gives from afar"""
    if not percent:
        return back
    back = 0xFFFFFF if back in (-1, None) else back
    dots = 0 if dots in (-1, None) else dots
    k = percent / 100
    return sum(round((back >> s & 255) * (1 - k) + (dots >> s & 255) * k) << s for s in (16, 8, 0))


class BorderTabs(WordTabs):
    LETTERS = {'Borders': 'B', 'Page Border': 'P', 'Shading': 'S'}


class Lines:
    """one of the two pages with lines: Borders and Page Border"""
    def __init__(self, owner, k):
        self.o, self.k = owner, k
        d = owner.data
        self.mode = 'paragraph'
        self.lines, self.setting, self.shadow, self.dist = {}, 0, False, None
        self.pen = [SOLID, 0.5, -1]
        self.touched = False
        self.places = d['places'] if k == 'b' else d['pages']

    def load(self, where):
        """what the document has at this place"""
        d = self.o.data['at'][where]
        self.where, self.mode = where, 'table' if where in ('table', 'cell') else 'paragraph'
        self.lines = {s: tuple(l) if l else l for s, l in d['lines'].items()}
        self.shadow, self.dist, self.old_dist = d.get('shadow', False), d.get('dist'), d.get('dist')
        self.edge = self.old_edge = d.get('edge')
        self.touched = False
        first = next((l for l in self.lines.values() if l), None)
        if first:
            self.pen = list(first)
        self.setting = self.guess()

    def guess(self):
        out = [self.lines.get(s) for s in SIDES]
        more = [l for s, l in self.lines.items() if s in 'hv']
        if None not in out and '' not in out and len(set(out)) == 1:
            if not self.mode == 'table':
                return 2 if self.shadow else 1
            return 1 if not any(more) else 2 if all(l == out[0] for l in more) else 3 if '' not in more else 4
        return 0 if not any(out + more) and '' not in out + more else 4

    def set(self, i):
        """one of the five pictures"""
        pen = tuple(self.pen)
        self.setting, self.touched = i, True
        self.shadow = False
        if i == 0:
            self.lines = dict.fromkeys(self.lines)
        elif i < 4:
            thin = (SOLID, 0.5, pen[2])
            for s in self.lines:
                self.lines[s] = pen if s not in 'hv' else {1: None, 2: pen, 3: thin}[i]
            if self.mode == 'paragraph':
                self.shadow = i == 2
        self.show()

    def flip(self, side):
        """a click on the diagram or one of its buttons"""
        pen = tuple(self.pen)
        new = None if self.lines.get(side) == pen else pen
        for s in self.lines if self.where == 'text' else (side,):       # Word knows no single sides around letters
            self.lines[s] = new
        self.touched = True
        if self.mode == 'table' or self.setting != 2:
            self.setting = 4 if self.guess() not in (0,) else 0
        self.show()

    def drawn(self, i, v):
        """another line in the list, another colour, another width: Box, Shadow, 3-D, All and Grid take it at once"""
        self.pen[i] = v
        if self.setting in (1, 2, 3):
            self.set(self.setting)
        self.show()

    def show(self):
        for t, s in self.tools:
            t.on = bool(self.lines.get(s))
            t.set_sensitive(s in self.lines)
        self.o.queue_draw()

    # -- pictures
    def draw_setting(self, cr, i, on):
        y = 1 + 49 * i
        table = self.mode == 'table'
        fill(cr, 1, y, 36, 39, WINDOW)
        edge(cr, 1, y, 36, 39, 'sunken')
        a, b, c, d = 8, y + 7, 22, 25                               # the paragraph inside

        def rest(x0, y0, w, h):
            for r in range(0, h - 1, 4):
                short = r % 8 == 0
                fill(cr, x0 + (2 if short else 0), y0 + r, w // 2 - 2 - (2 if short else 0), 2, GREY)
                fill(cr, x0 + w // 2 + 1, y0 + r, w // 2 - 2, 2, GREY)
        rest(a + 1, b + 3, c - 2, d - 5)
        if i in (1, 2, 3) or i == 4:
            if i < 4:
                for q in ((a, b, c, 2), (a, b + d - 2, c, 2), (a, b, 2, d), (a + c - 2, b, 2, d)):
                    fill(cr, *q, BLACK)
                if table and i in (2, 3):
                    t = 2 if i == 2 else 1
                    fill(cr, a + c // 2 - 1, b, t, d, BLACK); fill(cr, a, b + d // 2 - 1, c, t, BLACK)
                elif i == 2:
                    fill(cr, a + 2, b + d, c, 2, BLACK); fill(cr, a + c, b + 2, 2, d, BLACK)
                elif i == 3:
                    for q in ((a - 1, b - 1, c + 2, 1), (a - 1, b - 1, 1, d + 2)):
                        fill(cr, *q, GREY)
                    for q in ((a + 2, b + d, c - 1, 1), (a + c, b + 2, 1, d - 1)):
                        fill(cr, *q, SHADOW)
            else:
                fill(cr, a, b, c, 2, BLACK)
                for r in range(d - 3):
                    fill(cr, a + (0, 1, 2, 1)[r // 2 % 4], b + 2 + r, 1, 1, BLACK)
                fill(cr, a + c - 4, b, 1, d - 3, BLACK); fill(cr, a + c - 2, b, 2, d - 3, BLACK)
                for r in (1, 8, 15, 20):
                    fill(cr, a + r, b + d - 3, 4 if r != 20 else 2, 3, BLACK)
        if on:
            for q in range(2):
                for z in ((3 + q, 3 + q, 30 - 2 * q, 1), (3 + q, 34 - q, 30 - 2 * q, 1), (3 + q, 3 + q, 1, 32 - 2 * q), (32 - q, 3 + q, 1, 32 - 2 * q)):
                    fill(cr, 1 + z[0], y + z[1], z[2], z[3], frame_ink())
        caption(self.o, cr, SETTINGS[self.mode][i], 66, y + 20)

    X, Y, X2, Y2 = 20, 19, 111, 100                                  # the frame in the diagram

    def draw_look(self, w, cr):
        fill(cr, 0, 0, 131, 120, WINDOW)
        X, Y, X2, Y2 = self.X, self.Y, self.X2, self.Y2
        if self.k == 'p':
            self.draw_sheet(cr)
            return
        back = self.o.back_now()
        inner = 'h' in self.lines or 'v' in self.lines
        if back is not None:
            fill(cr, X + 1, Y + 1, X2 - X - 1, Y2 - Y - 1, ink(back))
        cols = [(X + 2, 44), (X + 48, 44)] if 'v' in self.lines else [(X + 2, X2 - X - 3)]
        rows_ = [Y + 2, Y + 42] if 'h' in self.lines else [Y + 2]
        for y in rows_:
            for x, wide in cols:
                for r in range(6 if len(rows_) == 2 else 12):
                    a = 14 if r % 6 == 0 else 0
                    e = wide - 14 if r % 6 == 5 else wide
                    fill(cr, x + a, y + 6 * r, e - a, 3, GREY)
        mx, my = X + (X2 - X) // 2, Y + (Y2 - Y) // 2
        for x, y in ((X, Y), (X2, Y), (X, Y2), (X2, Y2)) + (((mx, Y), (mx, Y2)) if 'v' in self.lines else ()) + (((X, my), (X2, my)) if 'h' in self.lines else ()):
            for q in range(1, 10, 2):                               # the marks at the corners
                if y in (Y, Y2):
                    fill(cr, x, y - q if y == Y else y + q, 1, 1, BLACK)
                if x in (X, X2):
                    fill(cr, x - q if x == X else x + q, y, 1, 1, BLACK)
        self.frame(cr, X, Y, X2, Y2, mx, my)

    def frame(self, cr, X, Y, X2, Y2, mx=0, my=0):
        ls = self.lines
        t = lambda s: sum(parts(ls[s][0], ls[s][1]))
        if self.shadow and any(ls.get(s) for s in SIDES):
            fill(cr, X + 4, Y2 + 1, X2 - X, 3, BLACK); fill(cr, X2 + 1, Y + 4, 3, Y2 - Y, BLACK)
        for s in ls:
            if ls[s] == '':                                         # differs in the selection: grey
                line = (SOLID, 1.5, 0xC0C0C0)
            elif not ls[s]:
                continue
            else:
                line = ls[s]
            n = sum(parts(line[0], line[1]))
            if s == 'top':
                stroke(cr, line, X, Y - n // 2, X2 - X + 1)
            elif s == 'bottom':
                stroke(cr, line, X, Y2 - n // 2, X2 - X + 1, back=True)
            elif s == 'left':
                stroke(cr, line, X - n // 2, Y, Y2 - Y + 1, True)
            elif s == 'right':
                stroke(cr, line, X2 - n // 2, Y, Y2 - Y + 1, True, True)
            elif s == 'h':
                stroke(cr, line, X, my - n // 2, X2 - X + 1)
            elif s == 'v':
                stroke(cr, line, mx - n // 2, Y, Y2 - Y + 1, True)

    def draw_sheet(self, cr):
        """a whole page"""
        X, Y, X2, Y2 = 27, 8, 103, 110
        fill(cr, X + 2, Y + 2, X2 - X, Y2 - Y, SHADOW); fill(cr, X, Y, X2 - X, Y2 - Y, BLACK); fill(cr, X + 1, Y + 1, X2 - X - 2, Y2 - Y - 2, WINDOW)
        for r in range(12):
            a = 10 if r % 6 == 0 else 0
            e = 36 if r % 6 == 5 else 48
            fill(cr, X + 14 + a, Y + 14 + 6 * r + (4 if r > 5 else 0), e - a, 3, GREY)
        self.frame(cr, X + 7, Y + 7, X2 - 8, Y2 - 8)

    def hit(self, _w, ev):
        """a click on the diagram: the nearest side"""
        if ev.type != Gdk.EventType.BUTTON_PRESS or ev.button != 1:
            return True
        X, Y, X2, Y2 = (self.X, self.Y, self.X2, self.Y2) if self.k == 'b' else (34, 15, 95, 102)
        far = {'top': abs(ev.y - Y), 'bottom': abs(ev.y - Y2), 'left': abs(ev.x - X), 'right': abs(ev.x - X2)}
        if 'h' in self.lines:
            far['h'] = abs(ev.y - (Y + Y2) / 2)
        if 'v' in self.lines:
            far['v'] = abs(ev.x - (X + X2) / 2)
        s = min((s for s in far if s in self.lines), key=far.get)
        if far[s] < 14:
            self.flip(s)
        return True


TOOLS = (('top', 302, 83), ('h', 302, 114), ('bottom', 302, 145), ('d1', 302, 193), ('left', 359, 193), ('v', 388, 193), ('right', 416, 193), ('d2', 469, 193))


def draw_tool(side):
    def draw(cr, on):
        x, y, n = 5, 5, 13
        c = BLACK if on else SHADOW
        for i in range(0, n, 2):
            for a, b in ((x + i, y), (x + i, y + 6), (x + i, y + 12), (x, y + i), (x + 6, y + i), (x + 12, y + i)):
                fill(cr, a, b, 1, 1, SHADOW)
        if side[0] == 'd':
            for i in range(n):
                fill(cr, x + i, y + (n - 1 - i if side == 'd1' else i), 1, 1, c)
            return
        q = {'top': (x, y, n, 1), 'h': (x, y + 6, n, 1), 'bottom': (x, y + 12, n, 1), 'left': (x, y, 1, n), 'v': (x + 6, y, 1, n), 'right': (x + 12, y, 1, n)}[side]
        fill(cr, *q, c)
    return draw


FLAT = Gtk.CssProvider()
FLAT.load_from_data(b'treeview.view:selected, treeview.view:selected:focus { background-color: #FFFFFF; color: #000000; }')


class Borders(More):
    title, W, H = 'Borders and Shading', 502, 305
    left, letters, tabs_class, wide = ('left', 'Show &Toolbar'), BorderTabs.LETTERS, BorderTabs, 74

    def __init__(self, data, xid, keys):
        self.data, self.ready = data, False
        self.pages = {k: Lines(self, k) for k in 'bp'}
        self.back, self.picks = None, []
        super().__init__(data, xid, keys)

    def content(self):
        out = {}
        for k, name in (('b', 'Borders'), ('p', 'Page Border')):
            p = self.pages[k]
            w = [(p_, t) for p_, t in WIDTHS]
            out[name] = [text(3, 11, 'Setting:'), area('#set' + k, 12, 30, 104, 240), area('#rule' + k, 117, 3, 2, 296),
                         text(133, 11, 'St&yle:'), lst('#style' + k, 133, 22, 143, 132), text(133, 164, '&Color:'), area('#color' + k, 133, 174, 143, 21),
                         text(133, 208, '&Width:'), combo('width' + k, 133, 234, 143, [(q, '') for q, _t in w]),
                         area('#rule' + k, 291, 3, 2, 296), text(298, 11, 'Preview'), text(315, 30, 'Click on diagram below or use', 170), text(327, 43, 'buttons to apply borders', 150)] + [
                         area('#tool%s-%s' % (k, s), x, y, 23, 23) for s, x, y in TOOLS] + [area('#look' + k, 334, 65, 131, 120),
                         text(298, 234, 'App&ly to:'), combo('apply' + k, 299, 255, 198, [tuple(x) for x in p.places]), btn('!options' + k, 423, 283, 74, '&Options...')]
            if k == 'p':
                out[name] += [text(133, 262, 'A&rt:', off=True), combo('', 133, 281, 143, (), shown='(none)')]
        out['Shading'] = [box('', 3, 4, 274, 200, 'Fill'), area('#palette', 14, 22, 150, 174), area('#fillname', 178, 22, 90, 20), btn('!morefill', 178, 62, 90, '&More Colors...'),
                          box('', 3, 211, 274, 86, 'Patterns'), text(14, 236, 'St&yle:'), combo('pattern', 60, 236, 150, CLEAR), text(14, 266, '&Color:'), area('#colorf', 60, 256, 150, 21),
                          area('#rules', 291, 3, 2, 296), text(298, 11, 'Preview'), area('#lookf', 334, 65, 131, 120),
                          text(298, 234, 'App&ly to:'), combo('applyf', 299, 255, 198, [tuple(x) for x in self.data['shades']])]
        return out

    def area(self, key, o):
        k, what = key[-1], key[1:-1]
        if key.startswith('#tool'):
            k, s = key[5], key.partition('-')[2]
            t = Tool(draw_tool(s), lambda: self.pages[k].flip(s))
            self.pages[k].__dict__.setdefault('tools', []).append((t, s))
            return t
        if what == 'rule':
            return Rule()
        if what == 'set':
            p = self.pages[k]
            p.choice = Choice(self, [(1, 1 + 49 * i, 100, 39) for i in range(5)], lambda cr, i, on, p=p: p.draw_setting(cr, i, i == p.setting), 0, 1, p.set)
            return p.choice
        if key.startswith('#color'):
            if k == 'f':
                b = ColorBox(self, -1, lambda: self.queue_draw())
            else:
                b = ColorBox(self, -1, lambda k=k: self.pages[k].drawn(2, self.pages[k].color.v))
                self.pages[k].color = b
            if k == 'f':
                self.dots = b
            return b
        if what == 'look' and k in 'bp':
            a = Gtk.EventBox()
            a.set_visible_window(False)
            a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            a.connect('draw', lambda w, cr, k=k: self.pages[k].draw_look(w, cr) or False)
            a.connect('button-press-event', self.pages[k].hit)
            return a
        if key == '#palette':
            self.palette = Choice(self, [(0, 0, 148, 18)] + [(18 * c + 1, 24 + 18 * r + (0 if r < 3 else 4), 18, 18) for r in range(8) for c in range(8)], self.draw_color, -1, 8, self.filled)
            return self.palette
        return super().area(key, o)

    COLORED = [None] + [mixed(0xFFFFFF, p, 0) for p in GREYS] + [RGB[n] for row in COLORS for n in row]
    NAMED = ['No Fill'] + ['Gray-%g%%' % p for p in GREYS] + [n for row in COLORS for n in row]

    def draw_color(self, cr, i, on):
        if i == 0:
            fill(cr, 0, 0, 148, 18, FACE)
            edge(cr, 0, 0, 148, 18, 'sunken' if on else 'raised')
            caption(self, cr, 'No Fill', 74, 9)
            return
        x, y, _w, _h = self.palette.rects[i]
        if on:
            edge(cr, x, y, 18, 18, 'sunken')
        fill(cr, x + 3, y + 3, 12, 12, SHADOW); fill(cr, x + 4, y + 4, 10, 10, ink(self.COLORED[i]))

    def draw_fillname(self, w, cr):
        fill(cr, 0, 0, 90, 20, FACE)
        fill(cr, 0, 0, 90, 1, SHADOW); fill(cr, 0, 0, 1, 20, SHADOW); fill(cr, 0, 19, 90, 1, HILIGHT); fill(cr, 89, 0, 1, 20, HILIGHT)
        words(w, cr, self.fill_name(), 5, 10)

    def fill_name(self):
        if self.back is None:
            return ''
        if self.back == -1:
            return 'No Fill'
        return self.NAMED[self.COLORED.index(self.back)] if self.back in self.COLORED else 'Custom Color'

    def draw_lookf(self, w, cr):
        fill(cr, 0, 0, 131, 120, WINDOW)
        b = self.pages['b']
        old, b.lines = b.lines, b.lines
        b.draw_look(w, cr)
        b.lines = old

    def back_now(self):
        """the colour behind the text: None = none"""
        if not self.ready or self.back is None:
            return None
        c = mixed(self.back, self.value('pattern') or 0, self.dots.v)
        return None if c == -1 else c

    def filled(self, i):
        self.back = -1 if i == 0 else self.COLORED[i]
        self.shaded = True
        self.queue_draw()

    def press_morefill(self):
        d = Gtk.ColorChooserDialog(title='Colors', transient_for=self)
        d.set_property('show-editor', True)
        if d.run() == Gtk.ResponseType.OK:
            c = d.get_rgba()
            self.back, self.palette.at, self.shaded = round(c.red * 255) << 16 | round(c.green * 255) << 8 | round(c.blue * 255), -1, True
            self.queue_draw()
        d.destroy()

    def made(self):
        super().made()
        self.shaded = False
        for k, p in self.pages.items():
            tv = self.w['#style' + k]
            fill_list(tv, [''] * len(STROKES), 0, 26)
            r = next(c for col in tv.get_columns() for c in col.get_cells() if isinstance(c, Gtk.CellRendererPixbuf))
            col = next(col for col in tv.get_columns() if r in col.get_cells())
            r.set_visible(True)
            r.set_fixed_size(122, 26)
            r.set_property('ypad', 0)
            tv.get_style_context().add_provider(FLAT, 2000)
            col.set_cell_data_func(r, lambda _c, r, m, it, _d, tv=tv: r.set_property('pixbuf', stroke_picture(m.get_path(it).get_indices()[0], picked(tv))))
            tv.get_selection().connect('changed', lambda _s, tv=tv, p=p: self.ready and p.stop is False and picked(tv) >= 0 and p.drawn(0, STROKES[picked(tv)]))
            p.stop = False
            cb = self.w['width' + k]
            wide_combo(cb, lambda: self.pages)
            cb.connect('changed', lambda cb, p=p: p.stop or cb.get_active() < 0 or p.drawn(1, cb._values[cb.get_active()]))
            ap = self.w['apply' + k]
            ap.connect('changed', lambda _c, k=k: self.place(k))
            self.place(k)
        self.w['applyf'].connect('changed', self.shade_place)
        if self.data.get('tab') in self.letters and self.data['tab'] != 'Borders':
            self.tabs.choose(self.data['tab'])
        self.shade_place()
        self.w['pattern'].connect('changed', lambda *_: setattr(self, 'shaded', True) or self.queue_draw())

    def place(self, k):
        p = self.pages[k]
        p.load(self.value('apply' + k))
        p.stop = True
        if p.pen[0] in STROKES:
            self.w['#style' + k].set_cursor(Gtk.TreePath(STROKES.index(p.pen[0])))
        near = min(range(len(WIDTHS)), key=lambda i: abs(WIDTHS[i][0] - p.pen[1]))
        self.w['width' + k].set_active(near)
        p.pen[1] = WIDTHS[near][0]
        p.color.v = p.pen[2]
        p.stop = False
        self.w['!options' + k].set_sensitive(p.dist is not None)
        p.show()

    def shade_place(self, *_):
        d = self.data['at'][self.value('applyf')]
        self.back = d['back']
        self.w['pattern'].set_active(0)
        self.palette.at = 0 if self.back == -1 else self.COLORED.index(self.back) if self.back in self.COLORED else -1
        self.shaded = False
        self.queue_draw()

    def pictures(self):
        k = {'Borders': 'b', 'Page Border': 'p'}.get(self.tabs.at)
        if not k:
            return {}
        p = self.pages[k]
        return {t[t.index('&') + 1].lower(): lambda i=i: (p.choice.grab_focus(), p.set(i)) for i, t in enumerate(SETTINGS[p.mode])}

    def press_optionsb(self):
        self.options('b')

    def press_optionsp(self):
        self.options('p')

    def options(self, k):
        p = self.pages[k]
        v = {s: points_(x) for s, x in zip(SIDES, p.dist)}
        if k == 'p':
            v['from'] = 'edge' if p.edge else 'text'
        got = BorderOptions.open(self, {'values': v, 'page': k == 'p'})
        if got is not None:
            p.dist = [got[s] for s in SIDES]
            if k == 'p':
                p.edge = got['from'] == 'edge'
            p.touched = p.touched or p.dist != p.old_dist or p.edge != p.old_edge

    def press_left(self):
        say({'toolbar': True})
        self.on_ok()

    def good(self, v):
        out = {}
        for k, p in self.pages.items():
            if p.touched:
                out[{'b': 'border', 'p': 'page'}[k]] = {'where': p.where, 'lines': p.lines, 'shadow': p.shadow, 'dist': p.dist, 'edge': p.edge, 'three': p.setting == 3 and p.mode == 'paragraph'}
        if self.shaded:
            c = self.back_now()
            out['shade'] = {'where': self.value('applyf'), 'color': -1 if c is None else c}
        v.clear()
        v.update(out)
        return True


class Rule(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.set_has_window(False)
        self.connect('draw', lambda w, cr: fill(cr, 0, 0, 1, w.get_allocated_height(), SHADOW) or fill(cr, 1, 0, 1, w.get_allocated_height(), HILIGHT))


def points_(n):
    return shown(n, ' pt')


def stroke_picture(i, chosen):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 122, 26)
    cr = cairo.Context(s)
    fill(cr, 0, 0, 122, 26, WINDOW)
    line = (STROKES[i], 0.75 if STROKES[i] not in (THINTHICK_S, THINTHICK_M, THINTHICK_L, THICKTHIN_S, THICKTHIN_M, THICKTHIN_L, EMBOSSED, ENGRAVED, OUTSET, INSET) else 2.25, 0)
    stroke(cr, line, 13, 13 - sum(parts(line[0], line[1])) // 2, 100)
    if i == chosen:
        for q in ((0, 1, 122, 1), (0, 24, 122, 1), (0, 1, 1, 24), (121, 1, 1, 24)):
            fill(cr, *q, frame_ink())
    return Gdk.pixbuf_get_from_surface(s, 0, 0, 122, 26)


def width_picture(i):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 120, 16)
    cr = cairo.Context(s)
    lab = Gtk.Label()
    lab.get_style_context().add_class('w2k-tahoma')
    lay = lab.create_pango_layout(WIDTHS[i][1])
    tw, th = lay.get_pixel_size()
    rgb(cr, BLACK)
    cr.move_to(38 - tw, (16 - th) // 2)
    PangoCairo.show_layout(cr, lay)
    t = max(1, round(WIDTHS[i][0] * 4 / 3))
    fill(cr, 50, 8 - t // 2, 66, t, BLACK)
    return Gdk.pixbuf_get_from_surface(s, 0, 0, 120, 16)


def wide_combo(cb, _o):
    """the widths of a line as pictures"""
    cb.set_size_request(143, 30)
    r = Gtk.CellRendererPixbuf()
    r.set_fixed_size(122, 18)
    cb.pack_start(r, False)
    cb.reorder(r, 0)
    cb.set_cell_data_func(r, lambda _c, r, m, it, *_a: r.set_property('pixbuf', width_picture(m.get_path(it).get_indices()[0])))
    for q in cb.get_cells():
        if isinstance(q, Gtk.CellRendererText):
            q.set_visible(False)
    e = cb.get_child()

    def field(w, cr):
        if cb.get_active() >= 0:
            Gdk.cairo_set_source_pixbuf(cr, width_picture(cb.get_active()), 3, (w.get_allocated_height() - 16) // 2)
            cr.paint()
    e.connect_after('draw', field)
    cb.connect('changed', lambda *_: e.queue_draw())


class BorderOptions(Inner, More):
    title, W, H = 'Border and Shading Options', 330, 236

    def __init__(self, data, xid, keys):
        for s in SIDES:
            self.stepper(s, 1, 'pt', 0, 31)
        super().__init__(data, xid, keys)

    def content(self):
        page = self.data['page']
        o = [group(14, 'From text' if not page else 'Margin', 5, 320)]
        o += [text(14, 36, '&Top:'), spin('top', 60, 36, 60, 0, 0, turn='turn_top'), text(160, 36, '&Left:'), spin('left', 206, 36, 60, 0, 0, turn='turn_left'),
              text(14, 62, '&Bottom:'), spin('bottom', 60, 62, 60, 0, 0, turn='turn_bottom'), text(160, 62, '&Right:'), spin('right', 206, 62, 60, 0, 0, turn='turn_right')]
        o += [text(14, 90, '&Measure from:', off=not page), combo('from' if page else '', 14, 108, 140, [('edge', 'Edge of page'), ('text', 'Text')], **({} if page else {'shown': 'Text'})),
              group(132, 'Options', 5, 320), check('', 14, 151, 'Align &paragraph borders and table edges with page border'), check('', 14, 168, 'Always display in &front', on=page),
              check('', 14, 185, '&Surround header', on=page), check('', 170, 185, 'Surround &footer', on=page),
              btn('!ok', 168, 217, 75, 'OK'), btn('!cancel', 249, 217, 75, 'Cancel')]
        return o

    def good(self, v):
        for s in SIDES:
            if not self.measure(s, v, 'pt', 0, 31):
                return False
        return True


# ---- Style

class Values:
    """what the pictures of Font and Paragraph ask their box for"""
    def __init__(self, look):
        self.v, self.data = look['values'], {'text': ''}
        c = look.get('colors') or {}
        self.color, self.linecolor = type('C', (), {'v': c.get('color')}), type('C', (), {'v': c.get('linecolor')})

    def value(self, k):
        return self.v.get(k)


def frame(cr, w, h):
    for q in ((0, 0, w, 1), (0, h - 1, w, 1), (0, 0, 1, h), (w - 1, 0, 1, h)):
        fill(cr, *q, BLACK)


def see_paragraph(w, cr, look, W, H):
    cr.save()
    cr.rectangle(0, 0, W, H); cr.clip()
    fill(cr, 0, 0, W, H, WINDOW)
    if look:
        cr.scale(W / 336, 1)
        Paragraph.draw_look(Values(look), w, cr)
    cr.restore()
    frame(cr, W, H)


def see_font(w, cr, look, W, H):
    cr.save()
    cr.rectangle(0, 0, W, H); cr.clip()
    fill(cr, 0, 0, W, H, WINDOW)
    if look:
        cr.translate((W - 380) // 2, (H - 65) // 2 - 2)
        Font.draw_look(Values(look), w, cr)
    cr.restore()
    frame(cr, W, H)


SPACES = {'single': 'Line spacing single', 'half': 'Line spacing 1.5 lines', 'double': 'Line spacing double', 'multiple': 'Line spacing Multiple %s li', 'least': 'Line spacing At least %s', 'exact': 'Line spacing Exactly %s'}


def about(name, look, base, border=None, more=()):
    """Word's words for a style: its parent and what is different there"""
    f, p = look['font']['values'], (look.get('para') or {}).get('values') or {}
    fb, pb = (base or {}).get('font', {}).get('values') or {}, ((base or {}).get('para') or {}).get('values') or {}
    d = lambda v, b, *keys: any(v.get(k) != b.get(k) for k in keys)
    font, para = [], []
    if d(f, fb, 'font'):
        font.append(f['font'])
    if d(f, fb, 'size') and f['size']:
        font.append(f['size'] + ' pt')
    if d(f, fb, 'fstyle'):
        was = fb.get('fstyle') or 'Regular'
        for n in ('Bold', 'Italic'):
            if (n in (f['fstyle'] or '')) != (n in was):
                font.append(n if n in f['fstyle'] else 'Not ' + n)
    c, cb = (look['font'].get('colors') or {}).get('color'), ((base or {}).get('font', {}).get('colors') or {}).get('color', -1)
    if c != cb and c is not None:
        font.append('Font color: ' + ('Auto' if c == -1 else next((n for n, v in RGB.items() if v == c), 'Custom Color(RGB(%d,%d,%d))' % ink(c))))
    if d(f, fb, 'line') and f.get('line') is not None:
        font.append({0: 'No underline', 1: 'Underline', 'words': 'Word underline', 2: 'Double underline', 3: 'Dotted underline', 12: 'Thick underline'}.get(f['line'], 'Underline'))
    for k, t in (('strike', 'Strikethrough'), ('dstrike', 'Double strikethrough'), ('super', 'Superscript'), ('sub', 'Subscript'), ('shadow', 'Shadow'), ('outline', 'Outline'), ('emboss', 'Emboss'),
                 ('engrave', 'Engrave'), ('smallcaps', 'Small caps'), ('allcaps', 'All caps'), ('hidden', 'Hidden')):
        if bool(f.get(k)) != bool(fb.get(k)):
            font.append(t if f.get(k) else 'Not ' + t)
    if d(f, fb, 'spacing', 'spaceby') and f.get('spacing'):
        font.append('Character spacing ' + f['spacing'] + (' by %s' % f['spaceby'] if f['spacing'] != 'normal' else ''))
    if d(f, fb, 'position', 'posby') and f.get('position'):
        font.append(f['position'].capitalize() + (' by %s' % f['posby'] if f['position'] != 'normal' else ''))
    if d(f, fb, 'scale') and f.get('scale'):
        font.append('Character scale: %s%%' % f['scale'])
    if d(p, pb, 'left', 'right', 'special', 'by'):
        t = [n + ' ' + p[k] for k, n in (('left', 'Left'), ('right', 'Right')) if d(p, pb, k)]
        if d(p, pb, 'special', 'by') and p.get('special') != 'none':
            t.append({'first': 'First line', 'hanging': 'Hanging'}.get(p['special'], '') + ' ' + p['by'])
        if t:
            para.append('Indent: ' + ' '.join(t))
    if d(p, pb, 'align') and p.get('align') is not None:
        para.append({0: 'Flush left', 1: 'Flush right', 2: 'Justified', 3: 'Centered'}.get(p['align'], ''))
    if d(p, pb, 'spacing', 'at') and p.get('spacing'):
        t = SPACES[p['spacing']]
        para.append(t % p['at'] if '%s' in t else t)
    t = [n + ' ' + p[k] for k, n in (('before', 'before'), ('after', 'after')) if d(p, pb, k)]
    if t:
        para.append('Space ' + ' '.join(t))
    for k, t in (('widow', 'Widow/orphan control'), ('keep', 'Keep lines together'), ('next', 'Keep with next'), ('break', 'Page break before'), ('nonumber', 'Suppress line numbers'), ('nohyphen', "Don't hyphenate")):
        if bool(p.get(k)) != bool(pb.get(k)):
            para.append(t if p.get(k) else 'No ' + t[0].lower() + t[1:] if k != 'nohyphen' else 'Hyphenate')
    if d(p, pb, 'level') and p.get('level') is not None:
        para.append('Level %s' % p['level'] if p['level'] else 'Body text')
    if look.get('para') and base and look['para'].get('stops') != base['para'].get('stops') and look['para'].get('stops'):
        para.append('Tabs: ' + ', '.join(shown(s[0], '"') for s in look['para']['stops']))
    b, bb = look.get('border') or {}, (base or {}).get('border') or {}
    if b.get('lines') != bb.get('lines') and b.get('lines'):
        t = [k.capitalize() for k in ('top', 'bottom', 'left', 'right') if b['lines'].get(k)]
        para.append('Border: ' + ', '.join(t) if t else 'No border')
    if b.get('back') != bb.get('back') and b:
        para.append('No shading' if b['back'] == -1 else 'Pattern: Clear (%s)' % next((n for n, v in RGB.items() if v == b['back']), 'Custom Color'))
    if not name:                                                    # Normal: Word tells its letters and lines, not everything that is not there
        plain = ('No ', 'Not ', "Don't ", 'Character spacing normal', 'Character scale: 100%', 'Indent: Left 0" Right 0"', 'Space before 0 pt after 0 pt', 'Body text')
        font, para = [x for x in font if x != 'Normal' and not x.startswith(plain)], [x for x in para if x and not x.startswith(plain)]
    out = ([] if not font else ['Font: ' + ', '.join(font)]) + [x for x in para if x] + list(more)
    return (name + ' + ' if name else '') + ', '.join(out)


def style_picture(kind, on):
    """the sign before a style: a paragraph mark, or an underlined a"""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 14, 13)
    cr = cairo.Context(s)
    c = SELTEXT if on else BLACK
    if kind == 'p':
        for q in ((4, 2, 6, 1), (3, 3, 4, 3), (4, 6, 3, 1), (6, 2, 1, 9), (8, 2, 1, 9)):
            fill(cr, *q, c)
    else:
        for q in ((4, 4, 4, 1), (8, 5, 1, 4), (4, 6, 4, 1), (3, 7, 1, 2), (4, 9, 3, 1), (7, 8, 1, 1), (9, 9, 1, 1), (3, 11, 7, 1)):
            fill(cr, *q, c)
    return Gdk.pixbuf_get_from_surface(s, 0, 0, 14, 13)


def paint_text(w, cr, t, W, H, most=9):
    lay = w.create_pango_layout(t)
    lay.set_width(W * Pango.SCALE); lay.set_wrap(Pango.WrapMode.WORD_CHAR)
    lay.set_height(-(H // 13)); lay.set_ellipsize(Pango.EllipsizeMode.END)
    rgb(cr, BLACK)
    cr.move_to(0, 0)
    PangoCairo.show_layout(cr, lay)


def sample(w, cr, look, x, y, wide):
    """a paragraph of Sample Text with the letters and the lines of a style"""
    f, p = look['font']['values'], look['para']['values']
    inch = lambda k: (number(p.get(k) or '', '"') or 0) * 60
    t = 'Sample Text ' * 14
    lay = w.create_pango_layout(t.upper() if f.get('allcaps') else t)
    d = Pango.FontDescription()
    d.set_family(f.get('font') or 'Times New Roman')
    d.set_absolute_size((number(f.get('size') or '') or 12) * 96 / 72 * Pango.SCALE)
    d.set_weight(Pango.Weight.BOLD if 'Bold' in (f.get('fstyle') or '') else Pango.Weight.NORMAL)
    d.set_style(Pango.Style.ITALIC if 'Italic' in (f.get('fstyle') or '') else Pango.Style.NORMAL)
    lay.set_font_description(d)
    a = Pango.AttrList()
    if f.get('line'):
        a.insert(Pango.attr_underline_new(Pango.Underline.DOUBLE if f['line'] == 2 else Pango.Underline.SINGLE))
    if f.get('strike') or f.get('dstrike'):
        a.insert(Pango.attr_strikethrough_new(True))
    if f.get('smallcaps'):
        a.insert(Pango.attr_variant_new(Pango.Variant.SMALL_CAPS))
    lay.set_attributes(a)
    by, hang = inch('by') if p.get('special') in ('first', 'hanging') else 0, p.get('special') == 'hanging'
    left = inch('left') + (by if hang else 0)
    lay.set_width(int(max(40, wide - left - inch('right'))) * Pango.SCALE)
    lay.set_indent(int((-by if hang else by) * Pango.SCALE))
    lay.set_alignment({3: Pango.Alignment.CENTER, 1: Pango.Alignment.RIGHT}.get(p.get('align'), Pango.Alignment.LEFT))
    lay.set_justify(p.get('align') == 2)
    lay.set_line_spacing({'half': 1.5, 'double': 2}.get(p.get('spacing'), 0))
    c = (look['font'].get('colors') or {}).get('color')
    back = (look.get('border') or {}).get('back')
    if back not in (-1, None):
        fill(cr, x + round(left), y, round(wide - left - inch('right')), 44, ink(back))
    rgb(cr, ink(c) if c not in (None, -1) else BLACK)
    cr.move_to(x + left, y)
    PangoCairo.show_layout(cr, lay)


class StyleBox(Box):
    title, W, H = 'Style', 447, 318

    def content(self):
        return [text(7, 13, '&Styles:'), lst('#styles', 7, 22, 157, 205), text(7, 240, '&List:'), combo('list', 7, 258, 157, [('used', 'Styles in use'), ('all', 'All styles'), ('own', 'User-defined styles')]),
                text(176, 13, 'Paragraph preview'), area('#para', 176, 22, 264, 90), text(176, 124, 'Character preview'), area('#char', 176, 133, 264, 45),
                text(176, 190, 'Description'), area('#about', 176, 200, 264, 66),
                btn('!organizer', 7, 301, 82, '&Organizer...'), btn('!new', 176, 280, 82, '&New...'), btn('!modify', 267, 280, 82, '&Modify...'), btn('!delete', 358, 280, 82, '&Delete'),
                btn('!ok', 267, 306, 82, '&Apply'), btn('!cancel', 358, 306, 82, 'Cancel')]

    inner = None

    def made(self):
        self.looks, self.busy, self.asked, self.wait = {}, False, set(), []
        tv = self.w['#styles']
        fill_list(tv, [], 0)
        self.rows(self.data['now'])
        tv.get_selection().connect('changed', lambda *_: self.busy or self.chosen())
        tv.connect('row-activated', lambda *_: self.press_ok())
        self.changed(['list'], lambda: self.rows(self.now() and [self.now()['kind'], self.now()['id']]))
        self.w['!organizer'].set_sensitive(False)

    def rows(self, at):
        which = self.value('list')
        self.show_ = [s for s in self.data['styles'] if which == 'all' or which == 'used' and (s['used'] or [s['kind'], s['id']] == at or s['id'] == 'Standard') or which == 'own' and s['own']]
        i = next((n for n, s in enumerate(self.show_) if [s['kind'], s['id']] == at), 0)
        self.busy = True
        tv = self.w['#styles']
        fill_list(tv, [s['name'] for s in self.show_], i)
        col = tv.get_columns()[0]
        for col in tv.get_columns():
            for r in col.get_cells():
                if isinstance(r, Gtk.CellRendererPixbuf):
                    r.set_visible(True)
                    r.set_property('ypad', 0)
                    r.set_fixed_size(16, 13)
                    col.set_cell_data_func(r, lambda _c, r, m, it, *_a: r.set_property('pixbuf', style_picture(self.show_[m.get_path(it).get_indices()[0]]['kind'], m.get_path(it).get_indices()[0] == picked(tv))))
        self.busy = False
        if self.show_:
            tv.set_cursor(Gtk.TreePath(i))
            GLib.idle_add(lambda: tv.scroll_to_cell(Gtk.TreePath(i), None, True, 0.4, 0) and False)
        self.chosen()

    def now(self):
        i = picked(self.w['#styles'])
        return self.show_[i] if 0 <= i < len(self.show_) else None

    def find(self, kind, name):
        return next((s for s in self.data['styles'] if s['kind'] == kind and s['id'] == name), None)

    def look(self, kind, name):
        """what is known about a style; if nothing yet, Office is asked"""
        if not name:
            return None
        got = self.looks.get((kind, name))
        if got is None and (kind, name) not in self.asked:
            self.asked.add((kind, name))
            self.wait.append({'act': 'look', 'kind': kind, 'id': name})
            if len(self.wait) == 1:                             # one question at a time: of two answers that come together window.py would read only the first
                say({'ask': self.wait[0]})
        return got

    def chosen(self):
        s = self.now()
        for k in ('!modify', '!ok'):
            self.w[k].set_sensitive(s is not None and not (k == '!modify' and s['kind'] == 'c' and s['id'] == 'Standard'))
        self.w['!delete'].set_sensitive(bool(s and s['own']))
        if s:
            self.look(s['kind'], s['id'])
            self.look(s['kind'], s['parent'])
        self.queue_draw()

    def draw_para(self, w, cr):
        s = self.now() if self.ready else None
        look = s and self.look(s['kind'], s['id'])
        see_paragraph(w, cr, look.get('para') if look else None, 264, 90)

    def draw_char(self, w, cr):
        s = self.now() if self.ready else None
        look = s and self.look(s['kind'], s['id'])
        see_font(w, cr, look['font'] if look else None, 264, 45)

    def draw_about(self, w, cr):
        s = self.now() if self.ready else None
        look = s and self.look(s['kind'], s['id'])
        if look and (not s['parent'] or self.look(s['kind'], s['parent'])):
            up = self.find(s['kind'], s['parent'])
            paint_text(w, cr, about(up['name'] if up else 'Default Paragraph Font' if s['kind'] == 'c' else '', look, self.look(s['kind'], s['parent']) if s['parent'] else {},
                                    more=['Automatically update'] if s['auto'] else ()), 264, 66)

    def told(self, m):
        if 'look' in m:
            self.looks[tuple(m['of'])] = m['look']
            del self.wait[:1]
            if self.wait:
                say({'ask': self.wait[0]})
            self.queue_draw()
        if 'styles' in m:
            self.data['styles'] = m['styles']
            self.looks, self.asked, self.wait = {}, set(), []
            self.w['!cancel'].set_label('Close')
            s = self.now()
            self.rows(m.get('fresh') or [s['kind'], s['id']] if s else m['now'])
        if self.inner is not None:
            self.inner.told(m)
        if 'say' in m:
            message(self, m['say'], Gtk.MessageType.WARNING, WORD)

    def edit_(self, new):
        s = self.now()
        kind = s['kind'] if s else 'p'
        ModifyStyle.box = self
        n = 1
        names = {x['name'].lower() for x in self.data['styles']}
        while 'style%d' % n in names:
            n += 1
        v = {'name': 'Style%d' % n, 'type': kind, 'based': s['id'] if s else '', 'follow': '' if kind == 'p' else '', 'template': False, 'auto': False} if new else \
            {'name': s['name'], 'type': kind, 'based': s['parent'], 'follow': s['follow'] or s['id'], 'template': False, 'auto': s['auto']}
        got = (NewStyle if new else ModifyStyle).open(self, {'values': v, 'styles': self.data['styles'], 'id': '' if new else s['id'], 'fonts': self.data['fonts']})
        self.inner = None
        if got is not None:
            say({'ask': dict(got, act='put', new=new)})

    def press_new(self):
        self.edit_(True)

    def press_modify(self):
        self.edit_(False)

    def press_organizer(self):
        pass

    def press_delete(self):
        s = self.now()
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, text='Do you want to delete style %s?' % s['name'])
        d.set_title(WORD)
        d.add_button('_Yes', Gtk.ResponseType.YES); d.add_button('_No', Gtk.ResponseType.NO)
        d.set_default_response(Gtk.ResponseType.YES)
        yes = d.run() == Gtk.ResponseType.YES
        d.destroy()
        if yes:
            say({'ask': {'act': 'delete', 'kind': s['kind'], 'id': s['id']}})

    def on_ok(self):
        s = self.now()
        if s:
            say({'ok': {'kind': s['kind'], 'id': s['id']}})
        self.destroy()

    press_ok = on_ok


class StyleFont(Inner, Font):
    def made(self):
        super().made()
        self.w['!left'].set_sensitive(False)                    # Default...: not from here


class StyleParagraph(Inner, Paragraph):
    def press_tabs(self):
        v = self.collect()
        if not self.good(v):
            return
        self.hide()
        got = TabStops.open(self, {'values': {'at': '', 'default': self.data['default'], 'align': 'LEFT', 'leader': ''}, 'stops': self.data['stops']})
        if got is not None:
            v.update(got)
            v['changed'].append('stops')
            self.result = v
        self.destroy()


class StyleBorders(Inner, Borders):
    """without the page's borders"""
    def content(self):
        c = super().content()
        del c['Page Border'], self.pages['p']
        return c


UNITS = {'spaceby': ' pt', 'posby': ' pt', 'before': ' pt', 'after': ' pt', 'left': '"', 'right': '"', 'by': '"'}


class ModifyStyle(Inner, More):
    title, W, H = 'Modify Style', 392, 304
    box, new = None, False

    def content(self):
        v = self.old
        kinds = [('p', 'Paragraph'), ('c', 'Character')]
        same = lambda k: [('', '(no style)' if k == 'p' else 'Default Paragraph Font')] + [(s['id'], s['name']) for s in self.data['styles'] if s['kind'] == k and s['id'] != self.data['id'] and not (k == 'c' and s['id'] == 'Standard')]
        nexts = [(s['id'], s['name']) for s in self.data['styles'] if s['kind'] == 'p']
        if self.new:
            nexts.insert(0, ('', v['name']))
        self.lists = same
        return [text(7, 14, '&Name:'), edit('name', 7, 32, 184), text(200, 14, 'Style &type:'), combo('type', 200, 32, 185, kinds),
                text(7, 56, '&Based on:'), combo('based', 7, 74, 184, same(v['type'])), text(200, 56, '&Style for following paragraph:'), combo('follow', 200, 74, 185, nexts),
                text(7, 98, 'Preview'), area('#look', 7, 107, 378, 78), text(7, 199, 'Description'), area('#about', 7, 209, 378, 40),
                check('template', 7, 259, '&Add to template'), check('auto', 200, 259, 'A&utomatically update'),
                btn('!ok', 7, 287, 82, 'OK'), btn('!cancel', 98, 287, 82, 'Cancel'), btn('!format', 200, 287, 82, 'F&ormat   '), btn('!key', 291, 287, 94, 'Shortcut &Key...'), area('#arrow', 268, 285, 7, 4)]

    def draw_arrow(self, _w, cr):
        for i in range(4):
            fill(cr, i, i, 7 - 2 * i, 1, BLACK)

    def made(self):
        super().made()
        self.box.inner = self
        self.steps_ = {'font': [], 'para': [], 'border': []}
        self.own = None
        if not self.new:
            self.on('type', False)
            s = self.box.find(self.old['type'], self.data['id'])
            if not s['own']:
                self.w['name'].set_editable(False)
        self.changed(['type'], self.typed)
        self.changed(['based', 'auto', 'name'], self.queue_draw)
        self.w['name'].connect('changed', self.renamed)
        self.typed(False)
        if self.new:
            self.w['name'].grab_focus()

    def renamed(self, *_):
        cb = self.w['follow']
        i = cb._values.index('') if self.new else cb._values.index(self.data['id']) if self.data['id'] in cb._values else -1
        if i >= 0:
            at = cb.get_active()
            cb.remove(i); cb.insert_text(i, self.value('name') or ' ')
            cb.set_active(at)

    def typed(self, new=True):
        k = self.value('type')
        self.on('follow', k == 'p'); self.on('auto', k == 'p')
        if new:
            cb = self.w['based']
            cb.remove_all()
            items = self.lists(k)
            cb._values = [i for i, _t in items]
            for _i, t in items:
                cb.append_text(t)
            cb.set_active(cb._values.index('Standard') if 'Standard' in cb._values else 0)
        self.queue_draw()

    def base(self):
        """the look of the style this one is based on"""
        k, n = self.value('type'), self.value('based')
        return self.box.look(k, n or 'Standard')

    def now(self):
        """the look of this style as it is in the box"""
        base = self.base()
        if base is None:
            return None
        k = self.value('type')
        out = {}
        if not self.new:
            me, was = self.box.look(k, self.data['id']), self.box.look(k, self.old['based'] or 'Standard')
            if me is None or was is None:
                return None
        for part in ('font', 'para', 'border'):
            if part not in base or part != 'font' and k == 'c':
                continue
            b = base[part]
            v = dict(b.get('values') or {})
            c = dict(b.get('colors') or {})
            rest = {x: y for x, y in b.items() if x not in ('values', 'colors')}
            if not self.new:                                    # what the style says itself stays
                m, w = me[part], was[part]
                v.update({x: y for x, y in (m.get('values') or {}).items() if y != (w.get('values') or {}).get(x)})
                c.update({x: y for x, y in (m.get('colors') or {}).items() if y != (w.get('colors') or {}).get(x)})
                rest.update({x: y for x, y in m.items() if x not in ('values', 'colors') and y != w.get(x)})
            for s in self.steps_[part]:
                if part == 'border':
                    if 'border' in s:
                        rest.update({x: s['border'][x] for x in ('lines', 'shadow', 'dist')})
                    if 'shade' in s:
                        rest['back'] = s['shade']['color']
                    continue
                v.update({x: self.words(x, s[x], s) for x in v if x in s})
                c.update({x: s[x] for x in ('color', 'linecolor') if x in s and part == 'font'})
                rest.update({x: s[x] for x in ('stops', 'flash') if x in s})
            out[part] = dict(rest, values=v, colors=c)
        return out

    @staticmethod
    def words(k, v, s):
        if isinstance(v, float):
            if k == 'size':
                return '%g' % v
            if k == 'at':
                return shown(v, '' if s.get('spacing') == 'multiple' else ' pt')
            return shown(v, UNITS.get(k, ''))
        return v

    def draw_look(self, w, cr):
        W, H = 378, 78
        look = self.now() if self.ready else None
        if not look or self.value('type') == 'c':
            return see_font(w, cr, look and look['font'], W, H)
        cr.save()
        fill(cr, 0, 0, W, H, WINDOW)
        cr.rectangle(1, 1, W - 2, H - 2); cr.clip()
        cr.save()
        cr.scale(W / 336, 0.8)
        shim = Values(look['para'])
        shim.data = {'text': ' '}
        cr.rectangle(0, 0, 336, 20); cr.clip()
        Paragraph.draw_look(shim, w, cr)
        cr.restore()
        cr.save()                                               # the letters as they will be, between the two others
        cr.rectangle(1, 18, W - 2, 42); cr.clip()
        sample(w, cr, look, 28, 18, W - 56)
        cr.restore()
        fill(cr, 1, 60, W - 2, 17, WINDOW)
        cr.save()
        cr.rectangle(1, 60, W - 2, 17); cr.clip()
        cr.translate(0, 56); cr.scale(W / 336, 0.8)
        Paragraph.draw_look(shim, w, cr)
        cr.restore()
        cr.restore()
        frame(cr, W, H)

    def draw_about(self, w, cr):
        look = self.now() if self.ready else None
        if look:
            k, n = self.value('type'), self.value('based')
            up = self.box.find(k, n)
            paint_text(w, cr, about(up['name'] if up else 'Default Paragraph Font' if k == 'c' else '', look, self.base() if n or k == 'c' else {}, more=['Automatically update'] if self.value('auto') and k == 'p' else ()), 378, 40)

    def told(self, m):
        if self.inner is not None:
            self.inner.told(m)
        self.queue_draw()

    inner = None

    def press_format(self):
        k = self.value('type')
        m = Gtk.Menu()
        for t, do, on in (('_Font...', self.do_font, True), ('_Paragraph...', self.do_para, k == 'p'), ('_Tabs...', self.do_tabs, k == 'p'), ('_Border...', self.do_border, k == 'p'),
                          ('_Language...', None, False), ('Fra_me...', None, False), ('_Numbering...', None, False)):
            i = Gtk.MenuItem.new_with_mnemonic(t)
            i.set_sensitive(bool(do and on))
            if do:
                i.connect('activate', lambda _i, d=do: GLib.idle_add(lambda: d() and False))
            m.append(i)
        m.show_all()
        self.menu = m
        m.popup_at_widget(self.w['!format'], Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def step(self, part, got):
        if got is not None:
            self.steps_[part].append(got)
            self.queue_draw()

    def do_font(self):
        look = self.now()
        if look:
            f = look['font']
            self.step('font', StyleFont.open(self, {'values': f['values'], 'mixed': [], 'text': '', 'fonts': self.data['fonts'], 'colors': f['colors'], 'flash': f.get('flash')}))

    def do_para(self):
        look = self.now()
        if look:
            p = look['para']
            self.step('para', StyleParagraph.open(self, {'values': p['values'], 'mixed': [], 'text': '', 'stops': p.get('stops') or [], 'default': p['default']}))

    def do_tabs(self):
        look = self.now()
        if look:
            p = look['para']
            got = TabStops.open(self, {'values': {'at': '', 'default': p['default'], 'align': 'LEFT', 'leader': ''}, 'stops': p.get('stops') or []})
            if got is not None:
                self.step('para', dict(got, changed=['stops']))

    def do_border(self):
        look = self.now()
        if look:
            b = dict(look['border'])
            at = {k: b.get(k) for k in ('lines', 'shadow', 'dist', 'back')}
            got = StyleBorders.open(self, {'values': {'applyb': 'paragraph', 'applyf': 'paragraph', 'widthb': 0.5, 'pattern': 0}, 'places': [('paragraph', 'Paragraph')], 'pages': [],
                                           'shades': [('paragraph', 'Paragraph')], 'at': {'paragraph': at}})
            if got:
                self.step('border', got)

    def press_key(self):
        n = self.value('name').strip()
        if self.good_name(n):
            ShortcutKey.open(self, {'values': {'new': ''}, 'sign': {'style': self.data['id'] or n, 'family': 'ParagraphStyles' if self.value('type') == 'p' else 'CharacterStyles'}, 'cat': 'Styles', 'name': n,
                                    'about': 'Applies the style %s' % n})

    def good_name(self, n):
        if not n:
            return self.wrong('name', 'You must type a name for the style.')
        if any(s['name'].lower() == n.lower() and s['id'] != self.data['id'] for s in self.data['styles']):
            return self.wrong('name', 'This style name already exists or is reserved for a built-in style.')
        return True

    def good(self, v):
        n = v['name'].strip()
        if not self.good_name(n):
            return False
        k = v['type']
        s = None if self.new else self.box.find(k, self.data['id'])
        out = {'id': self.data['id'], 'kind': k, 'name': n if self.new or s['own'] else self.data['id'], 'based': v['based'] or '', 'follow': v['follow'] or n, 'auto': bool(v['auto']),
               'template': bool(v['template']), **self.steps_}
        v.clear()
        v.update(out)
        return True


class NewStyle(ModifyStyle):
    title, new = 'New Style', True
