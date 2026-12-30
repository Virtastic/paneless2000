"""Boxes of PowerPoint 2000's Format menu over a presentation, and Insert > Symbol (see boxes.py; the work is done by Office, share/extensions/paneless-office,
pythonpath/paneless_pptformat.py).  Places and sizes were read from pictures of the original windows where one was found; qa/round24/ppt-format/TABLE.tsv says which."""
import colorsys
import importlib.machinery
import importlib.util

from boxes import (Box, Inner, GdkPixbuf, btn, fill_list, picked, message, say, width, Gtk, Gdk, GLib, Pango, PangoCairo, cairo,
                   fill, edge, rgb, BLACK, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW)
from pages import text, check, radio, edit, combo, spin, lst, box, area
from window import Tabs
from wordboxes import Sheet, Font as WordFont, ColorBox, TIGHT, etched, number, shown, words, WIDE, SQUARE
import paneless_menu
from paneless_scheme import color, load

NAVY, LIT = color('Hilight', 255), color('HilightText', 255)                    # what is chosen, and the text on it
PPT = 'Microsoft PowerPoint'
STYLES = ['Regular', 'Bold', 'Italic', 'Bold Italic']
SIZES = ['8', '10', '12', '14', '16', '18', '20', '24', '28', '32', '36', '40', '44', '48', '54', '60', '66', '72', '80', '88', '96']
SCHEME = ('Background', 'Text and lines', 'Shadows', 'Title text', 'Fills', 'Accent', 'Accent and hyperlink', 'Accent and followed hyperlink')


def parts(c):
    return c >> 16 & 255, c >> 8 & 255, c & 255


def frame(cr, x, y, w, h, c=BLACK):
    fill(cr, x, y, w, 1, c); fill(cr, x, y + h - 1, w, 1, c); fill(cr, x, y, 1, h, c); fill(cr, x + w - 1, y, 1, h, c)


def dots(cr, x, y, w, h):
    rgb(cr, BLACK)
    cr.set_line_width(1); cr.set_dash([1, 1], 0.5)
    cr.rectangle(x + .5, y + .5, w - 1, h - 1); cr.stroke()
    cr.set_dash([])


def tie_letters(box):
    """a letter before a field of our own goes to what takes the keyboard in it"""
    def all_(w):
        yield w
        if isinstance(w, Gtk.Container):
            for c in w.get_children():
                yield from all_(c)
    for lab in [w for w in all_(box) if isinstance(w, Gtk.Label) and '_' in (w.get_label() or '') and isinstance(w.get_parent(), Gtk.Fixed)]:
        to = lab.get_mnemonic_widget()
        if isinstance(to, Gtk.ScrolledWindow):            # the list inside, not the frame around it
            lab.set_mnemonic_widget(next((w for w in all_(to) if w is not to and w.get_can_focus()), to))
            continue
        if to is not None and to.get_can_focus():
            continue
        page = lab.get_parent()
        X, Y = (page.child_get_property(lab, n) for n in ('x', 'y'))
        near = [(abs(page.child_get_property(c, 'y') - Y) + abs(page.child_get_property(c, 'x') - X), i, c) for i, c in enumerate(page.get_children())
                if c is not lab and page.child_get_property(c, 'y') >= Y - 14 and page.child_get_property(c, 'x') >= X - 2]
        to = next((w for _d, _i, c in sorted(near) for w in all_(c) if w.get_can_focus() and not isinstance(w, (Gtk.Label, Gtk.ScrolledWindow))), None)
        if to is not None:
            lab.set_mnemonic_widget(to)


class Pick(Gtk.EventBox):
    """fields to choose from, moved through with the arrow keys: draw(cr, i, x, y, w, h, chosen) paints one of them"""
    steps = None                                            # how far Right and Down go, when the fields do not lie row by row

    def __init__(self, owner, cells, draw, changed, across, at=-1, twice=None):
        super().__init__()
        self.owner, self.cells, self.paint, self.changed, self.across, self.at, self.twice = owner, cells, draw, changed, across, at, twice
        self.set_can_focus(True)
        self.get_style_context().add_class('w2k-tahoma')
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('key-press-event', self.key)
        for s in ('focus-in-event', 'focus-out-event', 'state-flags-changed'):
            self.connect(s, lambda *_: self.queue_draw())

    def draw(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        for i, (x, y, w, h) in enumerate(self.cells):
            self.paint(cr, i, x, y, w, h, i == self.at)
        return False

    def go(self, i):
        if 0 <= i < len(self.cells) and i != self.at:
            self.at = i
            self.queue_draw()
            self.show_chosen()
            self.owner.touch()
            self.changed()

    def show_chosen(self):
        """a list that scrolls follows the choice"""
        sw = self.get_ancestor(Gtk.ScrolledWindow)
        if sw is not None and 0 <= self.at < len(self.cells):
            _x, y, _w, h = self.cells[self.at]
            sw.get_vadjustment().clamp_page(y, y + h)

    def press(self, _w, ev):
        self.grab_focus()
        for i, (x, y, w, h) in enumerate(self.cells):
            if x <= ev.x < x + w and y <= ev.y < y + h:
                if ev.type == Gdk.EventType.BUTTON_PRESS:
                    self.go(i)
                elif ev.type == Gdk.EventType._2BUTTON_PRESS and self.twice:
                    self.twice()
                break
        return True

    def key(self, _w, ev):
        x, y = self.steps or (1, self.across)
        if ev.keyval in (Gdk.KEY_Home, Gdk.KEY_End) and self.cells:
            self.go(0 if ev.keyval == Gdk.KEY_Home else len(self.cells) - 1)
            return True
        d = {Gdk.KEY_Left: -x, Gdk.KEY_Right: x, Gdk.KEY_Up: -y, Gdk.KEY_Down: y}.get(ev.keyval)
        if d is None:
            return False
        self.go(max(0, self.at) + d)
        return True


# ---- colours

ROWS = ('003366 336699 3366CC 003399 000099 0000CC 000066', '006666 006699 0099CC 0066CC 0033CC 0000FF 3333FF 333399',
        '669999 009999 33CCCC 00CCFF 0099FF 0066FF 3366FF 3333CC 666699', '339966 00CC99 00FFCC 00FFFF 33CCFF 3399FF 6699FF 6666FF 6600FF 6600CC',
        '339933 00CC66 00FF99 66FFCC 66FFFF 66CCFF 99CCFF 9999FF 9966FF 9933FF 9900FF', '006600 00CC00 00FF00 66FF99 99FFCC CCFFFF CCCCFF CC99FF CC66FF CC33FF CC00FF 9900CC',
        '003300 009933 33CC33 66FF66 99FF99 CCFFCC FFFFFF FFCCFF FF99FF FF66FF FF00FF CC00CC 660066', '336600 009900 66FF33 99FF66 CCFF99 FFFFCC FFCCCC FF99CC FF66CC FF33CC CC0099 993399',
        '333300 669900 99FF33 CCFF66 FFFF99 FFCC99 FF9999 FF6699 FF3399 CC3399 990099', '666633 99CC00 CCFF33 FFFF66 FFCC66 FF9966 FF6666 FF0066 CC6699 993366',
        '999966 CCCC00 FFFF00 FFCC00 FF9933 FF6600 FF5050 CC0066 660033', '996633 CC9900 FF9900 CC6600 FF3300 FF0000 CC0000 990033', '663300 996600 CC3300 993300 990000 800000 993333')
GRAYS = ('F8F8F8 DDDDDD B2B2B2 808080 5F5F5F 333333 1C1C1C 080808', 'EAEAEA C0C0C0 969696 777777 4D4D4D 292929 111111')


def hexagon(cr, x, y, w, h):
    """the outline of a six-sided field whose square begins at x, y"""
    cr.move_to(x + w / 2, y); cr.line_to(x + w, y + h / 4); cr.line_to(x + w, y + h * 3 / 4); cr.line_to(x + w / 2, y + h)
    cr.line_to(x, y + h * 3 / 4); cr.line_to(x, y + h / 4); cr.close_path()


class Pages(Tabs):
    """tabs as wide as in PowerPoint: a little more than their names, at least LEAST; those in the box's list off are grey"""
    MORE, LEAST = 18, 52

    def __init__(self, rows, book, changed):
        super().__init__(rows, book, changed)
        book.set_margin_top(self.top); book.set_margin_bottom(0); book.set_margin_start(0); book.set_margin_end(0)

    def places(self):
        x = 2
        for n in self.names:
            w = max(self.LEAST, self.create_pango_layout(n).get_pixel_size()[0] + self.MORE)
            yield n, x, 2, w
            x += w

    def off(self):
        return self.get_toplevel().data.get('off', ()) if hasattr(self.get_toplevel(), 'data') else ()

    def tab(self, cr, name, x, y, w, on):
        super().tab(cr, name, x, y, w, on)
        if name not in self.off():
            if load().get('colors'):                        # another colour scheme: the text again in its colour
                lay = self.create_pango_layout(name)
                rgb(cr, BLACK); cr.move_to(x + (w - lay.get_pixel_size()[0]) // 2, y + (2 if on else 3) + self.DROP); PangoCairo.show_layout(cr, lay)
        else:
            lay = self.create_pango_layout(name)
            tx, ty = x + (w - lay.get_pixel_size()[0]) // 2, y + 3 + self.DROP
            fill(cr, x + 3, ty, w - 6, 14, FACE)
            for d, c in ((1, HILIGHT), (0, SHADOW)):
                rgb(cr, c); cr.move_to(tx + d, ty + d); PangoCairo.show_layout(cr, lay)

    def choose(self, name, focus=False):
        if name not in self.off():
            super().choose(name, focus)

    def step(self, d, focus=False):
        i = self.names.index(self.at)
        for _ in self.names:
            i = (i + d) % len(self.names)
            if self.names[i] not in self.off():
                return self.choose(self.names[i], focus)


class Narrow(Pages):
    MORE, LEAST = 11, 10


def push(key, x, y, t, w=60, **o):
    """a button as high as PowerPoint's: 23 with its black line; y is its middle"""
    return (6, key, x, y, w, 23, t, o)


def column(names, x, w=60, y=21):
    """the buttons at the right: OK, Cancel, and a little lower Preview"""
    out = []
    for k, t in names:
        if k == 'preview':
            y += 8
        out.append(push('!' + k, x, y, t, w))
        y += 28
    return out


THREE = (('ok', 'OK'), ('cancel', 'Cancel'), ('preview', '&Preview'))


class Beside(Inner):
    """a box with tabs whose buttons stand at the right of the page; aside() puts them there"""
    tabs_class, around = Pages, (6, 9, 0, 6, 0)
    room = 91                                               # how wide the place at the right is
    row = (('ok', 'OK', 74, 0), ('cancel', 'Cancel', 74, 0))

    def buttons(self, _gap):
        side = self.side = Gtk.Fixed()
        side.set_size_request(self.room, -1)
        for i, (k, t, wide, _right) in enumerate(self.row):
            b = Gtk.Button.new_with_mnemonic(t.replace('&', '_'))
            b.set_size_request(wide, 23)
            for c in ('w2k-tahoma', 'paneless-cpl2-sized'):
                b.get_style_context().add_class(c)
            b.set_can_default(True)
            b.connect('clicked', lambda _b, k=k: getattr(self, 'press_' + k)())
            side.put(b, 8, 29 + 29 * i)
            self.w['!' + k] = b
        self.ok = self.w['!ok']
        self.aside()
        return Gtk.Box()

    def aside(self):
        """more at the right than the buttons"""

    def add(self, w):
        for side, n in zip(('start', 'top', 'end', 'bottom'), self.around):
            getattr(w, 'set_margin_' + side)(n)
        w.set_spacing(0)
        row = Gtk.Box()
        row.pack_start(w, True, True, 0)
        row.pack_start(self.side, False, False, 0)
        super().add(row)

    def touch(self):
        pass

    def made(self):
        super().made()
        tie_letters(self)


class PptColors(Beside):
    """Colors: the six-sided field of the page Standard, and Custom"""
    title, W, H = 'Colors', 227, 259
    around = (6, 9, 0, 28, 0)

    def content(self):
        c = self.data['color']
        self.now = self.first_ = 0 if c in (None, -1, -2) else c
        r, g, b = parts(self.now)
        self.old.update(r=str(r), g=str(g), b=str(b), hue='0', sat='0', lum='0')
        f = lambda k, x, y: spin(k, x, y, 43, 0, 255, turn='turn_' + k)
        for k in ('r', 'g', 'b', 'hue', 'sat', 'lum'):
            setattr(self, 'turn_' + k, lambda d, k=k: self.w[k].set_text(str(max(0, min(255, int(number(self.w[k].get_text()) or 0) + d)))))
        return {'Standard': [text(7, 17, '&Colors:'), area('#six', 18, 34, 190, 208)],
                'Custom': [text(7, 17, '&Colors:'), area('#field', 7, 29, 180, 140), area('#bar', 193, 29, 24, 140),
                           text(7, 192, 'H&ue:'), f('hue', 44, 192), text(105, 192, '&Red:'), f('r', 145, 192),
                           text(7, 218, '&Sat:'), f('sat', 44, 218), text(105, 218, '&Green:'), f('g', 145, 218),
                           text(7, 244, '&Lum:'), f('lum', 44, 244), text(105, 244, '&Blue:'), f('b', 145, 244)]}

    def aside(self):
        a = Gtk.DrawingArea()
        a.set_size_request(75, 104)
        a.get_style_context().add_class('w2k-tahoma')
        a.connect('draw', self.draw_both)
        self.side.put(a, 8, 201)
        self.both = a

    def draw_both(self, w, cr):
        words(w, cr, 'New', 26, 7); words(w, cr, 'Current', 18, 95)
        fill(cr, 3, 17, 68, 66, BLACK); fill(cr, 4, 18, 66, 32, parts(self.now)); fill(cr, 4, 50, 66, 32, parts(self.first_))

    def area(self, key, o):
        if key == '#six':
            self.values, cells = [], []
            for y, row in enumerate(ROWS):
                row = row.split()
                for x, c in enumerate(row):
                    self.values.append(int(c, 16)); cells.append((91 - 7 * len(row) + 14 * x, 12 * y, 14, 16))
            for y, row in enumerate(GRAYS):
                for x, c in enumerate(row.split()):
                    self.values.append(int(c, 16)); cells.append((35 + 7 * y + 14 * x, 173 + 12 * y, 14, 16))
            self.values += [0xFFFFFF, 0]; cells += [(0, 170, 28, 32), (154, 170, 28, 32)]
            self.six = Pick(self, cells, self.draw_six, lambda: self.take(self.values[self.six.at], 'six'), 13,
                            self.values.index(self.now) if self.now in self.values else -1, self.on_ok)
            self.six.connect_after('draw', self.draw_ring)
            return self.six
        a = Gtk.EventBox()
        a.set_can_focus(False)
        a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_MOTION_MASK)
        a.connect('draw', getattr(self, 'draw_' + key[1:]))
        for s in ('button-press-event', 'motion-notify-event'):
            a.connect(s, getattr(self, 'at_' + key[1:]))
        return a

    def draw_six(self, cr, i, x, y, w, h, _on):
        cr.set_antialias(cairo.ANTIALIAS_DEFAULT)
        hexagon(cr, x, y, w, h)
        rgb(cr, parts(self.values[i])); cr.fill_preserve(); cr.set_line_width(1); cr.stroke()

    def draw_ring(self, p, cr):
        if p.at >= 0:
            x, y, w, h = p.cells[p.at]
            cr.set_antialias(cairo.ANTIALIAS_DEFAULT)
            for c, lw in ((BLACK, 5), (WINDOW, 3)):
                hexagon(cr, x, y, w, h); rgb(cr, c); cr.set_line_width(lw); cr.stroke()
        return False

    def draw_field(self, _w, cr):
        for x in range(0, 180, 2):
            g = cairo.LinearGradient(0, 0, 0, 140)
            for at in (0, 1):
                g.add_color_stop_rgb(at, *colorsys.hls_to_rgb(x / 180, .5, 1 - at))
            cr.set_source(g); cr.rectangle(x, 0, 2, 140); cr.fill()
        h, _l, s = colorsys.rgb_to_hls(*(v / 255 for v in parts(self.now)))
        x, y = round(h * 179), round((1 - s) * 139)
        for a, b in ((-6, 0), (3, 0), (0, -6), (0, 3)):
            fill(cr, x + a, y + b, 4 if a else 2, 4 if b else 2, WINDOW)

    def draw_bar(self, _w, cr):
        h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in parts(self.now)))
        for y in range(140):
            fill(cr, 0, y, 14, 1, tuple(round(v * 255) for v in colorsys.hls_to_rgb(h, 1 - y / 139, s)))
        y = round((1 - l) * 139)
        for i in range(5):
            fill(cr, 16 + i, y - i, 1, 2 * i + 1, BLACK)

    def at_field(self, _w, ev):
        h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in parts(self.now)))
        self.from_hls(max(0, min(179, ev.x)) / 180, l if 0.02 < l < .98 else .5, 1 - max(0, min(139, ev.y)) / 139)
        return True

    def at_bar(self, _w, ev):
        self.from_hls(self.hls[0], 1 - max(0, min(139, ev.y)) / 139, self.hls[2])
        return True

    def from_hls(self, h, l, s):
        r, g, b = (round(v * 255) for v in colorsys.hls_to_rgb(h, l, s))
        self.take(r << 16 | g << 8 | b, 'hls', (h, l, s))

    hls = (0, 0, 0)
    busy = False

    def take(self, c, who='', hls=None):
        if self.busy:
            return
        self.busy = True
        self.now, self.hls = c, hls or colorsys.rgb_to_hls(*(v / 255 for v in parts(c)))
        if who != 'rgb':
            for k, v in zip('rgb', parts(c)):
                self.w[k].set_text(str(v))
        if who != 'typed':
            for k, v in zip(('hue', 'lum', 'sat'), self.hls):
                self.w[k].set_text(str(round(v * 255)))
        if who != 'six':
            self.six.at = self.values.index(c) if c in self.values else -1
        self.busy = False
        self.queue_draw()

    def made(self):
        super().made()
        self.take(self.now)
        n = lambda k: max(0, min(255, int(number(self.w[k].get_text()) or 0)))
        for k in 'rgb':
            self.w[k].connect('changed', lambda *_: self.busy or self.take(n('r') << 16 | n('g') << 8 | n('b'), 'rgb'))

        def typed(*_):
            if not self.busy:
                h, l, s = (n(k) / 255 for k in ('hue', 'lum', 'sat'))
                r, g, b = (round(v * 255) for v in colorsys.hls_to_rgb(h, l, s))
                self.take(r << 16 | g << 8 | b, 'typed', (h, l, s))
        for k in ('hue', 'sat', 'lum'):
            self.w[k].connect('changed', typed)

    def good(self, v):
        v['color'] = self.now
        return True


def ask_color(parent, now):
    v = PptColors.open(parent, {'values': {}, 'color': now})
    return None if v is None else v['color']


class PptColor(ColorBox):
    """PowerPoint's list of colours: Automatic, the eight colours of the slide's scheme, More Colors.  extra = more lines: (text, what is chosen or a function)"""
    def __init__(self, owner, value, changed, first=(('Automatic', -1),), more='_More Colors...', extra=()):
        super().__init__(owner, value, changed)
        self.first, self.more_, self.extra, self.say_ = first, more, extra, {-1: 'Automatic', -2: 'No Fill', -3: ''}
        self.scheme, self.used, self.picture = owner.data.get('scheme') or [0] * 8, [], None

    def draw(self, w, cr):
        v = self.v
        if v not in (-2, -3, -4):
            return super().draw(w, cr)
        self.v = None
        super().draw(w, cr)
        self.v = v
        W, H = self.get_allocated_width(), self.get_allocated_height()
        if v == -2:
            on = self.has_focus() and self.owner.get_focus_visible()
            t = self.say_[-2]
            words(self, cr, t, (W - 18 - self.create_pango_layout(t).get_pixel_size()[0]) // 2, H // 2, color=LIT if on else BLACK if self.is_sensitive() else SHADOW)
        elif self.picture:                                  # a pattern of colours: painted by the owner
            cr.save(); cr.rectangle(5, 5, W - 27, H - 10); cr.clip()
            self.picture(cr, 5, 5, W - 27, H - 10); cr.restore()

    def line(self, m, y, t, what, left=False):
        i = Gtk.MenuItem.new_with_mnemonic(t)
        i.set_sensitive(what is not None)
        i.connect('activate', lambda _i: what() if callable(what) else self.pick(what))
        i.get_style_context().add_provider(WIDE, 2000)
        if left:
            i.get_child().set_xalign(0); i.get_child().set_margin_start(18)
        else:
            i.get_child().set_halign(Gtk.Align.CENTER)
        i.get_child().set_hexpand(True)
        m.attach(i, 0, 8, y, y + 1)

    def pick(self, v):
        super().pick(v)
        self.owner.touch()

    def squares(self, m, y, colors, names=None):
        for x, c in enumerate(colors):
            i = Gtk.MenuItem()
            a = Gtk.DrawingArea()
            a.set_size_request(12, 12)

            def square(w, cr, c=c):
                ox = (w.get_allocated_width() - 12) // 2
                fill(cr, ox, 0, 12, 12, SHADOW); fill(cr, ox + 1, 1, 10, 10, parts(c))
            a.connect('draw', square)
            i.add(a)
            i.get_style_context().add_provider(SQUARE, 2000)
            if names:
                i.set_tooltip_text('Follow %s Scheme Color' % names[x])
            i.connect('activate', lambda _i, c=c: self.pick(c))
            m.attach(i, x, x + 1, y, y + 1)

    def drop(self):
        m, y = Gtk.Menu(), 0
        for t, what in self.first:
            self.line(m, y, t, what); y += 1
        self.squares(m, y, self.scheme, SCHEME); y += 1
        if self.used:
            self.squares(m, y, self.used[:8]); y += 1
        m.attach(Gtk.SeparatorMenuItem(), 0, 8, y, y + 1); y += 1
        self.line(m, y, self.more_, self.more, True); y += 1
        for t, what in self.extra:
            self.line(m, y, t, what, True); y += 1
        m.show_all()
        m.attach_to_widget(self, None)
        paneless_menu.popup_at(m, self, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST)

    def more(self):
        c = ask_color(self.owner, self.v if self.v is not None and self.v >= 0 else 0)
        if c is not None:
            if c not in self.used and c not in self.scheme:
                self.used.insert(0, c)
            self.pick(c)


class P(Sheet):
    """a box of PowerPoint: ticks that are neither on nor off, and Preview, which shows the result on the slide until the box is closed; it can be pressed once something was changed"""
    row = None                                              # the buttons below the pages of a box with tabs: (key, text, width, distance to the next)

    def stepper(self, key, step, unit, lo, hi, empty=0):
        if unit not in ('%', DEG):
            return super().stepper(key, step, unit, lo, hi, empty)
        setattr(self, 'turn_' + key, lambda d: self.w[key].set_text(shown(max(lo, min(hi, round(degrees(self.value(key)) or 0) + d * step)), unit)))

    def press_preview(self):
        v = self.collect()
        if self.good(v):
            say({'preview': v})

    def buttons(self, gap):
        row = Gtk.Box()
        self.ok = None
        for key, t, wide, right in self.row[::-1]:
            b = Gtk.Button.new_with_mnemonic(t.replace('&', '_'))
            b.set_size_request(wide, 23)
            b.get_style_context().add_provider(TIGHT, 2000)
            for c in ('w2k-tahoma', 'paneless-cpl2-sized'):
                b.get_style_context().add_class(c)
            b.set_can_default(True)
            b.connect('clicked', lambda _b, k=key: getattr(self, 'press_' + k)())
            row.pack_end(b, False, False, 0)
            b.set_margin_end(right)
            self.w['!' + key] = b
        self.ok = self.w['!' + self.row[0][0]]
        return row

    def made(self):
        super().made()
        tie_letters(self)
        if '!preview' in self.w:
            self.w['!preview'].set_sensitive(False)
        for w in list(self.w.values()):
            if isinstance(w, (Gtk.CheckButton, Gtk.Entry, Gtk.ComboBox)):
                w.connect('toggled' if isinstance(w, Gtk.CheckButton) else 'changed', lambda *_: self.touch())

    around = (6, 8, 4, 6, 10)                               # room left, above, right and below the pages, and between them and the buttons

    def add(self, w):
        if self.tabs is not None:
            for side, n in zip(('start', 'top', 'end', 'bottom'), self.around):
                getattr(w, 'set_margin_' + side)(n)
            w.set_spacing(self.around[4])
        super().add(w)

    def touch(self):
        """something was changed"""
        if self.ready and '!preview' in self.w:
            self.w['!preview'].set_sensitive(True)


# ---- Font

class PptFont(P):
    title, W, H = 'Font', 451, 238
    pair = WordFont.pair

    def __init__(self, data, xid, keys):
        data['values']['offset'] = str(data['values']['offset'] or 0) if data['values']['offset'] is not None else ''
        super().__init__(data, xid, keys)

    def turn_offset(self, d):
        self.w['offset'].set_text(str(max(-100, min(100, int(number(self.value('offset')) or 0) + d))))

    def content(self):
        C = check
        return [text(5, 13, '&Font:'), edit('font', 6, 32, 217), lst('#fonts', 6, 42, 217, 74), text(231, 13, 'F&ont style:'), edit('fstyle', 232, 32, 77),
                lst('#styles', 232, 42, 77, 68), text(317, 13, '&Size:'), edit('size', 318, 32, 43), lst('#sizes', 318, 42, 43, 68)] + \
            [btn('!ok', 370, 15, 75, 'OK'), btn('!cancel', 370, 45, 75, 'Cancel'), btn('!preview', 370, 75, 75, '&Preview')] + [
                box('', 6, 121, 298, 80, 'Effects'), C('under', 15, 146, '&Underline'), C('shadow', 15, 165, 'Sh&adow'), C('emboss', 15, 184, '&Emboss'),
                C('super', 159, 146, 'Supe&rscript'), text(177, 165, 'O&ffset:'), spin('offset', 215, 165, 50, -100, 100, turn='turn_offset'), text(269, 165, '%'), C('sub', 159, 184, 'Su&bscript'),
                text(312, 125, '&Color:'), area('#color', 312, 134, 87, 21), C('default', 312, 189, '&Default for new objects'), area('#says', 0, 203, 451, 28)]

    def draw_says(self, w, cr):
        for i, t in enumerate(('This is a TrueType font.', 'This same font will be used on both your printer and your screen.')):
            words(w, cr, t, (451 - w.create_pango_layout(t).get_pixel_size()[0]) // 2, 7 + 13 * i)

    def area(self, key, o):
        if key != '#color':
            return super().area(key, o)
        self.color = PptColor(self, self.data['color'], lambda: None, (('Automatic', -1),))
        return self.color

    def made(self):
        w = self.w
        super().made()
        self.first_color = self.color.v
        for lk, ek, items in (('#fonts', 'font', self.data['fonts']), ('#styles', 'fstyle', STYLES), ('#sizes', 'size', SIZES)):
            fill_list(w[lk], items, -1, 14 if lk == '#fonts' else 13)
            self.pair(w[lk], w[ek], items)
        self.pictures(w['#fonts'])
        for a, b, n in (('super', 'sub', 30), ('sub', 'super', -25)):
            def tick(c, b=b, n=n):
                if c.get_active():
                    w[b].set_active(False)
                    if (number(w['offset'].get_text()) or 0) * n <= 0:
                        w['offset'].set_text(str(n))
                elif not w[b].get_active():
                    w['offset'].set_text('0')
            w[a].connect('toggled', tick)

        def typed(*_):
            n = number(w['offset'].get_text()) or 0
            if n > 0 and not w['super'].get_active():
                w['super'].set_active(True)
            elif n < 0 and not w['sub'].get_active():
                w['sub'].set_active(True)
        w['offset'].connect('changed', typed)

    @staticmethod
    def pictures(tv):
        """the two letters T in front of every TrueType font"""
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 16, 12)
        cr = cairo.Context(s)
        for x, y, c in ((1, 0, (128, 128, 128)), (5, 3, BLACK)):
            fill(cr, x, y, 8, 1, c); fill(cr, x, y, 1, 3, c); fill(cr, x + 7, y, 1, 3, c); fill(cr, x + 3, y, 2, 8, c); fill(cr, x + 2, y + 8, 4, 1, c)
        pic = Gdk.pixbuf_get_from_surface(s, 0, 0, 16, 12)
        for c in tv.get_columns():
            for r in c.get_cells():
                if isinstance(r, Gtk.CellRendererPixbuf):
                    r.set_visible(True)
                    c.set_cell_data_func(r, lambda _c, r, *_a: r.set_property('pixbuf', pic))

    def right(self, v):
        c = v['changed']
        v['color'] = self.color.v
        if self.color.v != self.first_color:
            c.append('color')
        if 'fstyle' in c:
            s = next((x for x in STYLES if x.lower() == v['fstyle'].strip().lower()), None)
            if s is None:
                return self.wrong('fstyle', 'This is not a valid font style.')
            v['fstyle'] = s
        if 'size' in c or v['default']:
            n = number(v['size'])
            if n is None and not ('size' in c):
                pass
            elif n is None or not 1 <= n <= 4000:
                return self.wrong('size', 'This is not a valid number.' if n is None else 'The number must be between 1 and 4000.')
            v['size'] = n
        if 'font' in c and not v['font'].strip():
            c.remove('font')
        if {'offset', 'super', 'sub'} & set(c):
            n = number(v['offset'])
            if n is None or not -100 <= n <= 100:
                return self.wrong('offset', 'The number must be between -100 and 100.')
            v['offset'] = round(n)
            c.append('offset')
        return True


# ---- Line Spacing

class PptLineSpacing(P):
    title, W, H = 'Line Spacing', 222, 188
    KEYS = (('line', '&Line spacing'), ('before', '&Before paragraph'), ('after', '&After paragraph'))

    def content(self):
        out = []
        for i, (k, t) in enumerate(self.KEYS):
            setattr(self, 'turn_' + k, lambda d, k=k: self.turn(k, d))
            y = 61 * i
            out += [box('', 6, 9 + y, 142, 51), text(13, 16 + y, t), spin(k, 15, 40 + y, 53, 0, 0, turn='turn_' + k), combo(k + 'by', 78, 40 + y, 60, [('lines', 'Lines'), ('points', 'Points')])]
        return out + column(THREE, 157)

    def turn(self, k, d):
        by = self.value(k + 'by') or 'lines'
        step, lo = (.05, .05 if k == 'line' else 0) if by == 'lines' else (1, 1 if k == 'line' else 0)
        n = number(self.value(k)) or 0
        self.w[k].set_text(shown(max(lo, round(round(n / step + d) * step, 2)), ''))

    def made(self):
        super().made()
        for k, _t in self.KEYS:
            def other(k=k):                                 # Lines and Points: the same distance in the other unit
                n, high = number(self.value(k)), self.data['high']
                if n is not None:
                    self.w[k].set_text(shown(n * high if self.value(k + 'by') == 'points' else n / high, ''))
            self.changed([k + 'by'], other)

    def right(self, v):
        for k, _t in self.KEYS:
            if not {k, k + 'by'} & set(v['changed']):
                continue
            n, lines = number(v[k]), v[k + 'by'] != 'points'
            lo, hi = (.05 if k == 'line' else 0, 13.2) if lines else (1 if k == 'line' else 0, 1584)
            if n is None:
                return self.wrong(k, 'This is not a valid number.')
            if not lo - .001 <= n <= hi + .001:
                return self.wrong(k, 'The number must be between %s and %s.' % (shown(lo, ''), shown(hi, '')))
            v[k] = n
            v[k + 'by'] = 'lines' if lines else 'points'
            v['changed'].append(k)
        return True


# ---- Change Case

class PptCase(P):
    title, W, H = 'Change Case', 176, 117

    def content(self):
        return [radio('case', 7, 18 + 21 * i, t, k) for i, (k, t) in enumerate((('sentence', '&Sentence case.'), ('lower', '&lowercase'), ('upper', '&UPPERCASE'), ('title', '&Title Case'),
                                                                                ('toggle', 'tO&GGLE cASE')))] + column(THREE[:2], 110)


# ---- Replace Fonts

class PptReplaceFont(P):
    title, W, H = 'Replace Font', 304, 100

    def content(self):
        self.old.update(what=self.data['now'], by='')
        return [text(5, 17, 'Re&place:'), combo('what', 6, 37, 223, [(f, f) for f in self.data['used']]), text(5, 64, '&With:'), combo('by', 6, 83, 223, [(f, f) for f in self.data['fonts']])] + \
            column((('go', '&Replace'), ('cancel', 'Close')), 238)

    def made(self):
        super().made()
        self.w['by'].set_active(self.data['fonts'].index('Arial') if 'Arial' in self.data['fonts'] else 0)
        self.w['!go'].grab_default()

    def press_go(self):
        say({'replace': [self.value('what'), self.value('by')]})

    on_ok = press_go

    def told(self, m):
        if 'used' in m:
            cb = self.w['what']
            cb.remove_all()
            cb._values = m['used']
            for f in m['used']:
                cb.append_text(f)
            cb.set_active(m['used'].index(m['now']) if m['now'] in m['used'] else 0)


# ---- Slide Layout

LAYOUTS = [('Title Slide', 0), ('Bulleted List', 1), ('2 Column Text', 3), ('Table', 8), ('Text & Chart', 4), ('Chart & Text', 7), ('Organization Chart', 5), ('Chart', 2),
           ('Text & Clip Art', 6), ('Clip Art & Text', 9), ('Title Only', 19), ('Blank', 20), ('Text & Object', 10), ('Object & Text', 13), ('Large Object', 32), ('Object', 11),
           ('Text & Media Clip', 'tm'), ('Media Clip & Text', 'mt'), ('Object over Text', 14), ('Text over Object', 17), ('Text & 2 Objects', 12), ('2 Objects & Text', 15),
           ('2 Objects over Text', 16), ('4 Objects', 18)]


def startup():
    """the pictures of the window New Slide"""
    p = '/usr/local/bin/paneless-powerpoint-startup'
    ld = importlib.machinery.SourceFileLoader('paneless_ppt_startup', p)
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader('paneless_ppt_startup', ld))
    import sys
    keep, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        ld.exec_module(m)
    finally:
        sys.dont_write_bytecode = keep
    return m


class PptLayout(P):
    title, W, H = 'Slide Layout', 464, 247

    def content(self):
        self.paint = startup().draw_layout
        return [text(6, 13, '&Reapply the current master styles:', key='#head'), area('#grid', 6, 25, 311, 202), push('!ok', 362, 21, '&Apply'), push('!cancel', 362, 49, 'Cancel'), area('#name', 326, 150, 132, 53)]

    def area(self, key, o):
        if key != '#grid':
            return super().area(key, o)
        cells = [(4 + 73 * (i % 4), 3 + 66 * (i // 4), 68, 62) for i in range(len(LAYOUTS))]
        at = next((i for i, (_n, k) in enumerate(LAYOUTS) if k == self.data['now']), -1)
        self.grid = Pick(self, cells, self.one, self.look, 4, at, self.on_ok)
        self.grid.set_size_request(290, 4 + 66 * 6)
        self.box_ = Gtk.ScrolledWindow()
        self.box_.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        self.box_.set_shadow_type(Gtk.ShadowType.IN)
        self.box_.get_style_context().add_class('paneless-cpl2-list')
        self.box_.set_overlay_scrolling(False)
        self.box_.add(self.grid)
        return self.box_

    def one(self, cr, i, x, y, w, h, on):
        if i == 0:
            fill(cr, 0, 0, 600, 600, WINDOW)
        if on:
            for d in range(3):
                frame(cr, x + d, y + d, w - 2 * d, h - 2 * d, NAVY)
            dots(cr, x + 3, y + 3, w - 6, h - 6)
        cr.save()
        cr.translate(x + 6, y + 6)
        k = LAYOUTS[i][1]
        if k in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 19, 20):
            self.paint(cr, 54, 48, k)
        else:
            self.more(cr, 54, 48, k)
        cr.restore()

    def more(self, cr, w, h, k):
        """the layouts with an object: a box with four corners marked"""
        self.paint(cr, w, h, 20 if k == 32 else 19)
        top, L, R, bot, mid = 14, 6, w - 6, h - 5, w // 2

        def lines(x, y, ww, hh):
            frame(cr, x, y, ww, hh, SHADOW)
            for i in range(max(1, (hh - 4) // 4)):
                fill(cr, x + 2, y + 3 + 4 * i, 2, 2, BLACK); fill(cr, x + 6, y + 3 + 4 * i, ww - 9, 1, BLACK)

        def thing(x, y, ww, hh, media=False):
            frame(cr, x, y, ww, hh, SHADOW)
            cx, cy = x + ww // 2, y + hh // 2
            if media:                                       # a piece of film
                fill(cr, cx - 6, cy - 5, 12, 11, BLACK); fill(cr, cx - 3, cy - 4, 6, 4, WINDOW); fill(cr, cx - 3, cy + 1, 6, 4, WINDOW)
                for i in range(3):
                    fill(cr, cx - 5, cy - 4 + 4 * i, 1, 2, WINDOW); fill(cr, cx + 4, cy - 4 + 4 * i, 1, 2, WINDOW)
            else:                                           # a cube
                for a, b in ((0, 0), (3, -3)):
                    frame(cr, cx - 5 + a, cy - 2 + b, 8, 7, BLACK)
                for a, b in ((0, 0), (7, 0), (7, 6), (0, 6)):
                    fill(cr, cx - 4 + a, cy - 3 + b, 1, 1, BLACK); fill(cr, cx - 3 + a, cy - 4 + b, 1, 1, BLACK)
        W2, H2, wide, high = mid - L - 1, (bot - top) // 2 - 1, R - L, bot - top
        xm, ym = mid + 1, top + (bot - top) // 2 + 1
        put = {10: ((lines, L, top, W2, high), (thing, xm, top, W2, high)), 13: ((thing, L, top, W2, high), (lines, xm, top, W2, high)),
               32: ((thing, L, 6, wide, h - 12),), 11: ((thing, L + 4, top, wide - 8, high),),
               14: ((thing, L, top, wide, H2), (lines, L, ym, wide, H2)), 17: ((lines, L, top, wide, H2), (thing, L, ym, wide, H2)),
               12: ((lines, L, top, W2, high), (thing, xm, top, W2, H2), (thing, xm, ym, W2, H2)), 15: ((thing, L, top, W2, H2), (thing, L, ym, W2, H2), (lines, xm, top, W2, high)),
               16: ((thing, L, top, W2, H2), (thing, xm, top, W2, H2), (lines, L, ym, wide, H2)),
               18: tuple((thing, a, b, W2, H2) for a in (L, xm) for b in (top, ym)),
               'tm': ((lines, L, top, W2, high), (thing, xm, top, W2, high, True)), 'mt': ((thing, L, top, W2, high, True), (lines, xm, top, W2, high))}
        for f, *a in put[k]:
            f(*a)

    def draw_name(self, w, cr):
        W, H = 132, 53
        fill(cr, 0, 0, W, 1, SHADOW); fill(cr, 0, 0, 1, H, SHADOW); fill(cr, 0, H - 1, W, 1, HILIGHT); fill(cr, W - 1, 0, 1, H, HILIGHT)
        if self.grid.at >= 0:
            t = LAYOUTS[self.grid.at][0]
            words(w, cr, t, (W - w.create_pango_layout(t).get_pixel_size()[0]) // 2, H // 2, color=color('ButtonText', 255))

    def made(self):
        super().made()
        self.look()

    def look(self):
        if self.grid.at < 0:
            self.w['!ok'].set_sensitive(False)
            return
        self.w['!ok'].set_sensitive(True)
        same = LAYOUTS[self.grid.at][1] == self.data['now']
        self.w['!ok'].set_label('_Reapply' if same else '_Apply')
        self.w['#name'].queue_draw()
        a = self.box_.get_vadjustment()
        _x, y, _w, h = self.grid.cells[self.grid.at]
        a.clamp_page(y - 4, y + h + 2)

    def right(self, v):
        v['layout'] = LAYOUTS[self.grid.at][1]
        v['changed'].append('layout')
        return True


# ---- Bullets and Numbering

BULLETS = [None, ('\u2022', 'Times New Roman', '\u2022'), ('o', 'Courier New', '\u25CB'), ('\uf0a7', 'Wingdings', '\u25AA'), ('\uf071', 'Wingdings', '\u2751'), ('\uf076', 'Wingdings', '\u2756'),
           ('\uf0d8', 'Wingdings', '\u27A2'), ('\uf0fc', 'Wingdings', '\u2713')]
# LibreOffice's NumberingType, what stands behind the number, the first three
NUMBERS = [None, (4, '.', '1.', '2.', '3.'), (4, ')', '1)', '2)', '3)'), (2, '.', 'I.', 'II.', 'III.'), (0, '.', 'A.', 'B.', 'C.'), (1, ')', 'a)', 'b)', 'c)'), (1, '.', 'a.', 'b.', 'c.'),
           (3, '.', 'i.', 'ii.', 'iii.')]


class PptBullets(P):
    title, W, H = 'Bullets and Numbering', 424, 253
    tabs_class, around = Narrow, (6, 10, 5, 7, 10)

    row = (('ok', 'OK', 60, 9), ('cancel', 'Cancel', 60, 0))

    def content(self):
        d = self.data
        self.old.update(size=self.data['size'], size2=self.data['size'], start=self.data['start'])
        self.custom = None                                  # a sign or a picture of the user's own: {'char':, 'font':} or {'picture':}
        spins = lambda k, y: [text(8, y, '&Size:'), spin(k, 35, y, 47, 25, 400), text(86, y, '% of text')]
        return {'Bulleted': [area('#bullets', 0, 0, 424, 222)] + spins('size', 236) + [text(147, 236, '&Color:'), area('#color', 180, 226, 70, 21),
                                                                                       push('!picture', 262, 237, '&Picture...', 73), push('!char', 343, 237, 'C&haracter...', 73)],
                'Numbered': [area('#numbers', 0, 0, 424, 222)] + spins('size2', 236) + [text(170, 236, '&Color:'), area('#color2', 204, 226, 70, 21), text(310, 236, 'S&tart at:'),
                                                                                        spin('start', 355, 236, 60, 1, 32767)]}

    def area(self, key, o):
        d = self.data
        if key.startswith('#color'):
            b = PptColor(self, d['color'], lambda: self.same_color(b))
            setattr(self, key[1:], b)
            return b
        cells = [(16 + 99 * (i % 4), 15 + 99 * (i // 4), 93, 93) for i in range(8)]
        num = key == '#numbers'
        at = -1
        if d['kind'] == 'none':
            at = 0
        elif num and d['kind'] == 'number':
            at = next((i for i, n in enumerate(NUMBERS) if n and n[0] == d['ntype'] and n[1] == d['suffix']), -1)
        elif not num and d['kind'] == 'bullet':
            at = next((i for i, b in enumerate(BULLETS) if b and d['char'] in (b[0], b[2])), -1)
            if at < 0 and d['char']:
                self.custom, at = {'char': d['char'], 'font': d['font']}, 7
        elif not num and d['kind'] == 'picture':
            self.custom, at = {'picture': None}, 7
        p = Pick(self, cells, self.numbered if num else self.bullet, lambda: self.look(num), 4, at, self.on_ok)
        setattr(self, 'numbers' if num else 'bullets', p)
        return p

    def same_color(self, b):
        self.touch()
        for o in (self.color, self.color2):
            if o is not b:
                o.v = b.v
                o.queue_draw()

    def field(self, cr, x, y, w, h, on):
        fill(cr, x, y, w, h, WINDOW)
        edge(cr, x, y, w, h, 'sunken')
        if on:
            dots(cr, x + 2, y + 2, w - 4, h - 4)
            for d in (3, 4):
                frame(cr, x + d, y + d, w - 2 * d, h - 2 * d, NAVY)

    def bullet(self, cr, i, x, y, w, h, on):
        self.field(cr, x, y, w, h, on)
        if i == 0:
            self.none(cr, x, y, w, h)
            return
        char, fam = BULLETS[i][2], 'OpenSymbol'
        if self.custom and i == 7:
            if 'picture' in self.custom:
                char = '\u25A3'
            else:
                char, fam = self.custom['char'], self.custom['font'] or fam
        self.lines(cr, x, y, [char] * 3, fam, 17 if 4 <= i < 8 and not (self.custom and i == 7) else 14, 22)

    def numbered(self, cr, i, x, y, w, h, on):
        self.field(cr, x, y, w, h, on)
        if i == 0:
            self.none(cr, x, y, w, h)
        else:
            self.lines(cr, x, y, NUMBERS[i][2:], 'Times New Roman', 14, 27)

    def none(self, cr, x, y, w, h):
        lay = self.create_pango_layout('None')
        lay.set_font_description(Pango.FontDescription.from_string('Times New Roman 12'))
        tw, th = lay.get_pixel_size()
        rgb(cr, BLACK); cr.move_to(x + (w - tw) // 2, y + (h - th) // 2); PangoCairo.show_layout(cr, lay)

    def lines(self, cr, x, y, signs, fam, px, right):
        for n, t in enumerate(signs):
            lay = self.create_pango_layout(t)
            f = Pango.FontDescription(); f.set_family(fam); f.set_absolute_size(px * Pango.SCALE)
            lay.set_font_description(f)
            tw, th = lay.get_pixel_size()
            rgb(cr, BLACK); cr.move_to(x + right - (tw if right > 22 else tw // 2), y + 17 + 26 * n - th // 2); PangoCairo.show_layout(cr, lay)
        for n in range(6):
            fill(cr, x + 33, y + 16 + 13 * n, 48, 2, (160, 160, 164))

    def look(self, num):
        """one choice for both pages"""
        a, b = (self.numbers, self.bullets) if num else (self.bullets, self.numbers)
        if a.at > 0:
            b.at = -1
        elif a.at == 0:
            b.at = 0
        b.queue_draw()
        self.last = 'number' if num else 'bullet'
        self.links()

    def links(self):
        for k, p in (('size', self.bullets), ('size2', self.numbers), ('start', self.numbers)):
            self.on(k, p.at > 0 or p.at < 0 and self.data['kind'] is None)
        self.color.set_sensitive(self.bullets.at != 0); self.color2.set_sensitive(self.numbers.at != 0)

    def made(self):
        super().made()
        self.last = None
        self.first_ = (self.bullets.at, self.numbers.at, self.color.v)
        for a, b in (('size', 'size2'), ('size2', 'size')):
            self.w[a].connect('changed', lambda e, b=b: self.w[b].get_text() == e.get_text() or self.w[b].set_text(e.get_text()))
        self.links()
        if self.data['kind'] == 'number':
            GLib.idle_add(lambda: self.tabs.choose('Numbered') and False)

    def press_char(self):
        c = self.custom or {}
        at = self.bullets.at
        b = BULLETS[at] if 0 < at < 7 or at == 7 and not c else None
        v = PptBullet.open(self, {'values': {'size': self.value('size') or '100'}, 'fonts': self.data['fonts'], 'color': self.color.v, 'scheme': self.data.get('scheme'),
                                  'char': c.get('char') or (b[0] if b else '\u2022'), 'font': c.get('font') or (b[1] if b else 'Times New Roman')})
        if v:
            self.own({'char': v['char'], 'font': v['font']})
            self.color.v = v['color']; self.same_color(self.color); self.color.queue_draw()
            self.w['size'].set_text(str(v['size']))

    def own(self, c):
        self.custom, self.chosen = c, True
        self.bullets.at = 7
        self.look(False)
        self.bullets.queue_draw()

    chosen = False

    def press_picture(self):
        path = ask_picture(self, 'Picture Bullet')
        if path:
            self.own({'picture': path})

    def right(self, v):
        v['changed'] = []
        b, n = self.bullets.at, self.numbers.at
        if (b, n) != self.first_[:2] or self.chosen:
            v['changed'].append('kind')
        if n > 0:
            v['kind'], v['ntype'], v['suffix'] = 'number', NUMBERS[n][0], NUMBERS[n][1]
        elif b > 0:
            c = self.custom if self.custom and b == 7 else {'char': BULLETS[b][0], 'font': BULLETS[b][1]}
            v['kind'] = 'picture' if 'picture' in c else 'bullet'
            v.update(c)
        else:
            v['kind'] = 'none'
        if v['size'] != self.data['size']:
            v['changed'].append('size')
        if v['start'] != self.data['start'] and n > 0:
            v['changed'].append('start')
        v['color'] = self.color.v
        if self.color.v != self.first_[2]:
            v['changed'].append('color')
        return True


def ask_picture(parent, title):
    d = Gtk.FileChooserDialog(title=title, transient_for=parent, modal=True, action=Gtk.FileChooserAction.OPEN)
    d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'In_sert', Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    f = Gtk.FileFilter()
    f.set_name('All Pictures (*.emf;*.wmf;*.jpg;*.jpeg;*.png;*.bmp;*.gif;*.tif)')
    for x in ('emf', 'wmf', 'jpg', 'jpeg', 'png', 'bmp', 'gif', 'tif', 'tiff', 'svg'):
        f.add_pattern('*.' + x); f.add_pattern('*.' + x.upper())
    d.add_filter(f)
    path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    return path


# ---- the characters of a font

BLOCKS = [(0x20, 0x7F, 'Basic Latin'), (0xA0, 0xFF, 'Latin-1'), (0x100, 0x17F, 'Latin Extended-A'), (0x180, 0x24F, 'Latin Extended-B'), (0x250, 0x2AF, 'IPA Extensions'),
          (0x2B0, 0x2FF, 'Spacing Modifier Letters'), (0x300, 0x36F, 'Combining Diacritical Marks'), (0x370, 0x3CF, 'Basic Greek'), (0x3D0, 0x3FF, 'Greek Symbols and Coptic'), (0x400, 0x4FF, 'Cyrillic'),
          (0x530, 0x58F, 'Armenian'), (0x590, 0x5FF, 'Basic Hebrew'), (0x600, 0x6FF, 'Basic Arabic'), (0xE00, 0xE7F, 'Thai'), (0x1E00, 0x1EFF, 'Latin Extended Additional'), (0x1F00, 0x1FFF, 'Greek Extended'),
          (0x2000, 0x206F, 'General Punctuation'), (0x2070, 0x209F, 'Superscripts and Subscripts'), (0x20A0, 0x20CF, 'Currency Symbols'), (0x20D0, 0x20FF, 'Combining Marks for Symbols'),
          (0x2100, 0x214F, 'Letterlike Symbols'), (0x2150, 0x218F, 'Number Forms'), (0x2190, 0x21FF, 'Arrows'), (0x2200, 0x22FF, 'Mathematical Operators'), (0x2300, 0x23FF, 'Miscellaneous Technical'),
          (0x2400, 0x243F, 'Control Pictures'), (0x2460, 0x24FF, 'Enclosed Alphanumerics'), (0x2500, 0x257F, 'Box Drawing'), (0x2580, 0x259F, 'Block Elements'), (0x25A0, 0x25FF, 'Geometric Shapes'),
          (0x2600, 0x26FF, 'Miscellaneous Dingbats'), (0x2700, 0x27BF, 'Dingbats'), (0x3000, 0x303F, 'CJK Symbols and Punctuation'), (0x3040, 0x309F, 'Hiragana'), (0x30A0, 0x30FF, 'Katakana'),
          (0x4E00, 0x9FFF, 'CJK Unified Ideographs'), (0xE000, 0xF8FF, 'Private Use Area'), (0xFB00, 0xFB4F, 'Alphabetic Presentation Forms'), (0xFB50, 0xFDFF, 'Arabic Presentation Forms-A'),
          (0xFE70, 0xFEFF, 'Arabic Presentation Forms-B'), (0xFFF0, 0xFFFF, 'Specials')]


class Bar(Gtk.Scrollbar):
    """the scroll bar with which Office sets a strength; the arrow keys move it too"""
    def __init__(self, top, step):
        self.top, self.step = top, step
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, adjustment=Gtk.Adjustment(value=0, lower=0, upper=top + top / 5, step_increment=step, page_increment=top / 10, page_size=top / 5))
        self.set_can_focus(True)
        self.set_valign(Gtk.Align.CENTER)
        self.connect('key-press-event', self.keys)

    def keys(self, _w, e):
        d = {Gdk.KEY_Left: -self.step, Gdk.KEY_Right: self.step, Gdk.KEY_Page_Up: -self.top / 10, Gdk.KEY_Page_Down: self.top / 10, Gdk.KEY_Home: -self.top, Gdk.KEY_End: self.top}.get(e.keyval)
        if d is None:
            return False
        self.set_value(max(0, min(self.top, self.get_value() + d)))
        return True


def letters_of(widget, family):
    """[(code, block)] of a font, asked from the font itself"""
    ctx = widget.get_pango_context()
    d = Pango.FontDescription(); d.set_family(family); d.set_size(10 * Pango.SCALE)
    f = ctx.load_font(d)
    if f is None:
        return []
    cov = f.get_coverage(ctx.get_language() or Pango.Language.get_default())
    out = []
    for lo, hi, name in BLOCKS:
        out += [(c, name) for c in range(lo, hi + 1) if cov.get(c) == Pango.CoverageLevel.EXACT and chr(c).isprintable() | (0xE000 <= c <= 0xF8FF)]
    if sum(0xF020 <= c <= 0xF0FF for c, _n in out) > 200 and not any(name == 'Latin Extended-A' for _c, name in out):
        out = [(c, '') for c in range(0xF020, 0xF100)]                    # a font of signs: 28 by 8 fields, the first is the space
    return out


class Chars(P):
    """a box with the signs of a font: a table of 28 by 8, the chosen one in large while the mouse is held"""
    ACROSS, HIGH, CW, CH = 28, 8, 15, 20

    def area(self, key, o):
        if key != '#grid':
            return super().area(key, o)
        self.g = Gtk.EventBox()
        self.g.set_can_focus(True)
        self.g.get_style_context().add_class('w2k-tahoma')
        E_ = Gdk.EventMask
        self.g.add_events(E_.BUTTON_PRESS_MASK | E_.BUTTON_RELEASE_MASK | E_.BUTTON1_MOTION_MASK | E_.KEY_PRESS_MASK | E_.SCROLL_MASK | E_.FOCUS_CHANGE_MASK)
        self.adj = Gtk.Adjustment(value=0, lower=0, upper=1, step_increment=1, page_increment=self.HIGH - 1, page_size=self.HIGH)
        bar = self.bar = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.adj)
        self.adj.connect('value-changed', lambda *_: self.g.queue_draw())
        for s, f in (('draw', self.draw_grid), ('button-press-event', self.down), ('motion-notify-event', self.down), ('button-release-event', self.up), ('key-press-event', self.move_to),
                     ('scroll-event', self.wheel), ('focus-in-event', lambda *_: self.g.queue_draw()), ('focus-out-event', lambda *_: self.g.queue_draw())):
            self.g.connect(s, f)
        b = Gtk.Box()
        b.pack_start(self.g, True, True, 0); b.pack_start(bar, False, False, 0)
        self.big = None
        return b

    def load(self, family, char=None):
        self.family = family
        self.all = letters_of(self, family)
        self.adj.set_upper(max(self.HIGH, -(-len(self.all) // self.ACROSS)))
        self.bar.set_opacity(0 if len(self.all) <= self.ACROSS * self.HIGH else 1)
        codes = [c for c, _n in self.all]
        c = ord(char) if char and len(char) == 1 else 0
        for alt in (c, c | 0xF000, c & 0xFF):
            if alt in codes:
                self.sel = codes.index(alt)
                break
        else:
            self.sel = 0
        self.show_sel()

    def show_sel(self):
        r = self.sel // self.ACROSS
        v = int(self.adj.get_value())
        self.adj.set_value(r if r < v else r - self.HIGH + 1 if r >= v + self.HIGH else v)
        self.g.queue_draw()
        self.moved()

    def moved(self):
        """another sign is chosen"""

    def sign(self, cr, t, x, y, w, h, px, color):
        lay = self.g.create_pango_layout(t)
        f = Pango.FontDescription(); f.set_family(self.family); f.set_absolute_size(px * Pango.SCALE)
        lay.set_font_description(f)
        tw, th = lay.get_pixel_size()
        rgb(cr, color); cr.move_to(x + (w - tw) // 2, y + (h - th) // 2); PangoCairo.show_layout(cr, lay)

    def draw_grid(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        A, H, w, h = self.ACROSS, self.HIGH, self.CW, self.CH
        fill(cr, 0, 0, A * w + 1, H * h + 1, WINDOW)
        first = int(self.adj.get_value()) * A
        for i in range(A * H):
            x, y = i % A * w, i // A * h
            frame(cr, x, y, w + 1, h + 1)
            if first + i < len(self.all):
                on = first + i == self.sel
                if on:
                    fill(cr, x + 1, y + 1, w - 1, h - 1, NAVY)
                self.sign(cr, chr(self.all[first + i][0]), x, y, w, h, 12, LIT if on else BLACK)
                if on and self.g.has_focus() and self.get_focus_visible():
                    dots(cr, x + 1, y + 1, w - 1, h - 1)
        if self.big is not None and self.all:
            i = self.sel - first
            x, y = max(0, min(A * w - 30, i % A * w - 8)), max(0, min(H * h - 40, i // A * h - 10))
            fill(cr, x + 2, y + 2, 31, 41, BLACK); fill(cr, x, y, 31, 41, NAVY); frame(cr, x, y, 31, 41)
            self.sign(cr, chr(self.all[self.sel][0]), x, y, 31, 41, 24, LIT)
        return False

    def down(self, _w, ev):
        self.g.grab_focus()
        i = (int(self.adj.get_value()) + max(0, min(self.HIGH - 1, int(ev.y // self.CH)))) * self.ACROSS + max(0, min(self.ACROSS - 1, int(ev.x // self.CW)))
        if i < len(self.all):
            self.sel, self.big = i, True
            self.show_sel()
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            self.big = None
            self.on_ok()
        return True

    def up(self, *_):
        self.big = None
        self.g.queue_draw()
        return True

    def wheel(self, _w, ev):
        d = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(ev.direction, 0)
        self.adj.set_value(self.adj.get_value() + d)
        return True

    def move_to(self, _w, ev):
        d = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -self.ACROSS, Gdk.KEY_Down: self.ACROSS, Gdk.KEY_Page_Up: -self.ACROSS * self.HIGH, Gdk.KEY_Page_Down: self.ACROSS * self.HIGH}.get(ev.keyval)
        if d is None:
            return False
        if 0 <= self.sel + d < len(self.all):
            self.sel += d
            self.show_sel()
        return True


class PptBullet(Inner, Chars):
    """Bullet: the sign in front of a paragraph"""
    title, W, H = 'Bullet', 460, 260

    def content(self):
        fonts = self.data['fonts']
        self.old['font'] = self.data['font'] if self.data['font'] in fonts else fonts[0]
        return [text(5, 17, '&Bullets from:'), combo('font', 6, 36, 175, [(f, f) for f in fonts]), text(190, 17, '&Color:'), area('#color', 190, 26, 71, 21), text(268, 17, '&Size:'),
                spin('size', 269, 36, 47, 25, 400), text(320, 36, '% of text'), area('#grid', 5, 57, 438, 162), push('!ok', 325, 241, 'OK'), push('!cancel', 394, 241, 'Cancel')]

    def area(self, key, o):
        if key == '#color':
            self.color = PptColor(self, self.data['color'], lambda: None)
            return self.color
        return Chars.area(self, key, o)

    def made(self):
        super().made()
        self.load(self.old['font'], self.data['char'])
        self.changed(['font'], lambda: self.load(self.value('font')))

    def right(self, v):
        if not self.all:
            return False
        v.update(char=chr(self.all[self.sel][0]), font=self.family, color=self.color.v)
        return True

    on_ok = press_ok = Inner.on_ok


class PptSymbol(Chars):
    title, W, H = 'Symbol', 460, 252

    def content(self):
        fonts = ['(normal text)'] + self.data['fonts']
        self.old.update(font=fonts[0], subset='')
        return [text(5, 17, '&Font:'), combo('font', 38, 17, 160, [(f, f) for f in fonts]), text(216, 17, 'S&ubset:', key='#sub'), combo('subset', 256, 17, 187, [('', '')]), area('#grid', 5, 38, 438, 162),
                push('!ok', 317, 228, '&Insert'), push('!cancel', 386, 228, 'Cancel')]

    def made(self):
        super().made()
        self.busy = False
        self.other()
        self.changed(['font'], self.other)
        self.changed(['subset'], self.jump)

    def other(self):
        f = self.value('font')
        self.load(self.data['now'] if f == '(normal text)' else f)
        names = []
        for _c, n in self.all:
            if n and n not in names:
                names.append(n)
        cb = self.w['subset']
        self.busy = True
        cb.remove_all()
        cb._values = names
        for n in names:
            cb.append_text(n)
        self.busy = False
        on = bool(names)
        cb.set_sensitive(on); self.w['#sub'].set_sensitive(on)
        self.moved()

    def jump(self):
        n = self.value('subset')
        if not self.busy and n and self.all[self.sel][1] != n:
            self.sel = next(i for i, (_c, x) in enumerate(self.all) if x == n)
            self.adj.set_value(self.sel // self.ACROSS)
            self.g.queue_draw()

    def moved(self):
        cb = self.w.get('subset')
        if cb is not None and getattr(cb, '_values', None) and self.all and self.all[self.sel][1] in cb._values:
            self.busy = True
            cb.set_active(cb._values.index(self.all[self.sel][1]))
            self.busy = False

    def on_ok(self):                                        # Insert: the box stays open
        if self.all:
            f = self.value('font')
            say({'insert': chr(self.all[self.sel][0]), 'font': None if f == '(normal text)' else f})
            self.w['!cancel'].set_label('Close')

    press_ok = on_ok


# ---- fills: what an object or the background is filled with
# a fill is a dict: t = none, solid, gradient, texture, pattern, picture, auto or slide, and what belongs to it

PATTERNS = [(n, bytes.fromhex(h)) for n, h in (x.split('=') for x in (
    '5%=0000800000000800;10%=8000080080000800;20%=2200880022008800;25%=8822882288228822;30%=aa11aa44aa11aa44;40%=aa55aa51aa55aa15;50%=55aa55aa55aa55aa;60%=ddaa77aaddaa77aa;'
    '70%=eebbeebbeebbeebb;75%=eeffbbffeeffbbff;80%=fdffdffffdffdfff;90%=ffffffeffffffffe;Light downward diagonal=8844221188442211;Light upward diagonal=4488112244881122;'
    'Dark downward diagonal=cc663399cc663399;Dark upward diagonal=cc993366cc993366;Wide downward diagonal=1c0e0783c1e07038;Wide upward diagonal=0e1c3870e0c18307;Light vertical=4444444444444444;'
    'Light horizontal=ff000000ff000000;Narrow vertical=aaaaaaaaaaaaaaaa;Narrow horizontal=ff00ff00ff00ff00;Dark vertical=6666666666666666;Dark horizontal=ffff0000ffff0000;'
    'Dashed downward diagonal=0000000088442211;Dashed upward diagonal=0000112244880000;Dashed horizontal=0000f00000000f00;Dashed vertical=8080808008080808;Small confetti=0240088004200110;'
    'Large confetti=1b0330b18d0cc0d8;Zig zag=8403304884033048;Wave=0003a4180003a418;Diagonal brick=8001038448302040;Horizontal brick=ff010101ff101010;Weave=442a118a44a81182;'
    'Plaid=55aa55aa1e1e1e1e;Divot=4020000402040020;Dotted grid=aa00200020002000;Dotted diamond=8800020088002000;Shingle=03804040c021120c;Trellis=ff66ff99ff66ff99;Sphere=dd62e3e3dd263e3e;'
    'Small grid=4444ff444444ff44;Large grid=ff40404040404040;Small checker board=33cccc3333cccc33;Large checker board=8787878778787878;Outlined diamond=4180412214081422;'
    'Solid diamond=081c3e7f3e1c0800').split(';'))]
PRESETS = {n: [(int(c, 16), float(p) / 100) for c, p in (y.split(' ') for y in v.split(','))] for n, v in (x.split('=') for x in (
    'Early Sunset=000082 0,66008F 30,BA0066 65,FF0000 90,FF8200 100;Late Sunset=000000 0,000040 20,400040 50,8F0040 75,F27300 90,FFBF00 100;Nightfall=000000 0,0A128C 40,181CC7 70,7005D4 88,8C3D91 100;'
    'Daybreak=5E9EFF 0,85C2FF 40,C4D6EB 70,FFEBFA 100;Horizon=DCEBF5 0,83A7C3 8,768FB9 13,83A7C3 21,FFFFFF 52,9C6563 56,80302D 58,C0524E 71,EBDAD4 94,55261C 100;'
    'Desert=FC9FCB 0,F8B049 13,F8B049 21,FEE7F2 63,F952A0 67,C50849 69,B43E85 82,F8B049 100;Ocean=03D4A8 0,21D6E0 25,0087E6 75,005CBF 100;'
    'Calm Water=CCCCFF 0,99CCFF 18,9966FF 36,CC99FF 61,99CCFF 82,CCCCFF 100;Fire=FFF200 0,FF7A00 45,FF0300 70,4D0808 100;Fog=8488C4 0,D4DEFF 53,D4DEFF 83,96AB94 100;Moss=DDEBCF 0,9CB86E 50,156B13 100;'
    'Peacock=3399FF 0,00CCCC 16,9999FF 47,2E6792 60,3333CC 71,1170FF 81,006699 100;Wheat=FBEAC7 0,FEE7F2 18,FAC77D 36,FBA97D 61,FBD49C 82,FEE7F2 100;Parchment=FFEFD1 0,F0EBD5 65,D1C39F 100;'
    'Mahogany=D6B19C 0,D49E6C 30,A65528 70,663012 100;Rainbow=A603AB 0,0819FB 21,1A8D48 35,FFFF00 52,EE3F17 73,E81766 88,A603AB 100;Rainbow II=FF3399 0,FF6633 25,FFFF00 50,01A78F 75,3366FF 100;'
    'Gold=E6DCAC 0,E6D78A 12,C7AC4C 30,E6D78A 45,C7AC4C 77,E6DCAC 100;Gold II=FBE4AE 0,BD922A 13,BD922A 21,FBE4AE 63,BD922A 67,835E17 69,A28949 82,FAE3B7 100;'
    'Brass=825600 0,FFA800 13,825600 28,FFA800 43,825600 58,FFA800 72,825600 87,FFA800 100;Chrome=FFFFFF 0,1F1F1F 16,FFFFFF 18,636363 42,CFCFCF 53,CFCFCF 66,1F1F1F 76,FFFFFF 79,7F7F7F 100;'
    'Chrome II=CBCBCB 0,5F5F5F 13,5F5F5F 21,FFFFFF 63,B2B2B2 67,292929 69,777777 82,EAEAEA 100;Silver=FFFFFF 0,E6E6E6 7,7D8496 32,E6E6E6 47,7D8496 85,E6E6E6 100;'
    'Sapphire=000082 0,0047FF 13,000082 28,0047FF 43,000082 58,0047FF 72,000082 87,0047FF 100').split(';'))}
SHADES = (('horizontal', 'Hori&zontal'), ('vertical', '&Vertical'), ('up', 'Diagonal &up'), ('down', 'Diagonal &down'), ('corner', '&From corner'), ('title', 'Fro&m title'))
BOB = '/usr/lib/libreoffice/share/palette/standard.sob'      # LibreOffice's own textures, with their names


def stops_of(v):
    return PRESETS[v['preset']] if v.get('preset') else [(v['c1'], 0.0), (v['c2'], 1.0)]


def tile(cr, surface, x, y, w, h, near=True):
    p = cairo.SurfacePattern(surface)
    p.set_extend(cairo.EXTEND_REPEAT)
    p.set_filter(cairo.FILTER_NEAREST if near else cairo.FILTER_BILINEAR)
    m = cairo.Matrix(); m.translate(-x, -y); p.set_matrix(m)
    cr.set_source(p); cr.rectangle(x, y, w, h); cr.fill()


def pattern_surface(i, fg, bg):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, 8, 8)
    cr = cairo.Context(s)
    fill(cr, 0, 0, 8, 8, parts(bg))
    for y, b in enumerate(PATTERNS[i][1]):
        for x in range(8):
            if b >> (7 - x) & 1:
                fill(cr, x, y, 1, 1, parts(fg))
    return s


def image(path, w=0, h=0):
    try:
        return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, w, h, False) if w else GdkPixbuf.Pixbuf.new_from_file(path)
    except GLib.Error:
        return None


def paint(cr, v, x, y, w, h):
    """a fill in a rectangle, as it will look on the slide"""
    t = v and v['t']
    if t == 'solid':
        fill(cr, x, y, w, h, parts(v['color']))
    elif t == 'pattern':
        tile(cr, pattern_surface(v['pattern'], v['fg'], v['bg']), x, y, w, h)
    elif t in ('texture', 'picture'):
        pb = v.get('pb') or image(v.get('path') or '')
        if pb is None:
            return
        cr.save()
        cr.rectangle(x, y, w, h); cr.clip()
        if t == 'texture':
            tile(cr, Gdk.cairo_surface_create_from_pixbuf(pb, 1, None), x, y, w, h)
        else:
            Gdk.cairo_set_source_pixbuf(cr, pb.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR), x, y); cr.paint()
        cr.restore()
    elif t == 'gradient':
        stops, style, n = stops_of(v), v['style'], v['variant']
        cr.save()
        cr.rectangle(x, y, w, h); cr.clip()
        if style in ('corner', 'title'):                    # rectangles round a point: n = 0..3 the corners
            cx, cy = ((x, y), (x + w, y), (x, y + h), (x + w, y + h))[n] if style == 'corner' else (x + w / 2, y + h / 2)
            far = 1 if style == 'corner' else .5
            if style == 'title' and n == 1:
                stops = [(c, 1 - p) for c, p in stops[::-1]]
            for i in range(48):                             # from the outside to the inside
                p = 1 - i / 47
                fill_f(cr, cx - w * far * p, cy - h * far * p, 2 * w * far * p, 2 * h * far * p, at_stop(stops, p))
        else:
            a, b = {'horizontal': ((0, 0), (0, 1)), 'vertical': ((0, 0), (1, 0)), 'up': ((0, 0), (1, 1)), 'down': ((1, 0), (0, 1))}[style]
            g = cairo.LinearGradient(x + a[0] * w, y + a[1] * h, x + b[0] * w, y + b[1] * h)
            if n in (1, 3):
                stops = [(c, 1 - p) for c, p in stops[::-1]]
            if n > 1:
                stops = [(c, p / 2) for c, p in stops] + [(c, 1 - p / 2) for c, p in stops[::-1]]
            for c, p in stops:
                g.add_color_stop_rgb(p, *(k / 255 for k in parts(c)))
            cr.set_source(g); cr.paint()
        cr.restore()


def fill_f(cr, x, y, w, h, c):
    cr.set_source_rgb(*(k / 255 for k in c)); cr.rectangle(x, y, w, h); cr.fill()


def at_stop(stops, p):
    for (c0, p0), (c1, p1) in zip(stops, stops[1:]):
        if p <= p1:
            k = (p - p0) / (p1 - p0) if p1 > p0 else 1
            return tuple(a + (b - a) * k for a, b in zip(parts(c0), parts(c1)))
    return parts(stops[-1][0])


class FillBox(PptColor):
    """the list Color of a fill"""
    def __init__(self, owner, value, changed, first, slide=False):
        super().__init__(owner, -3, changed, first, extra=[('_Fill Effects...', self.effects)] + ([('_Background', lambda: self.put({'t': 'slide'}))] if slide else []))
        self.picture = lambda cr, x, y, w, h: paint(cr, self.fill, x, y, w, h)
        self.put(value, False)

    def put(self, f, tell=True):
        self.fill = f
        self.v = {None: -3, 'none': -2, 'auto': -1, 'slide': -5}.get(f and f['t'], -4)
        if self.v == -4 and f['t'] == 'solid':
            self.v = f['color']
        self.queue_draw()
        if tell:
            self.cb()
            self.owner.touch()

    def draw(self, w, cr):
        if self.v == -5:
            self.say_[-2], self.v = 'Background', -2
            super().draw(w, cr)
            self.say_[-2], self.v = 'No Fill', -5
            return False
        return super().draw(w, cr)

    def pick(self, v):
        self.put({'t': 'none'} if v == -2 else {'t': 'auto'} if v == -1 else {'t': 'solid', 'color': v})

    def effects(self):
        f = PptFillEffects.open(self.owner, {'values': {}, 'fill': self.fill or {'t': 'none'}, 'scheme': self.scheme, 'base': self.v if self.v >= 0 else self.scheme[4], 'slide': self.owner.data.get('slidefill', False)})
        if f:
            self.put(f['fill'])


class PptFillEffects(Beside):
    title, W, H = 'Fill Effects', 286, 302

    def content(self):
        f = self.f = self.data['fill']
        g = f if f['t'] == 'gradient' else {}
        c1 = g.get('c1', self.data['base'])
        self.old.update(kind='preset' if g.get('preset') else 'two' if g else '', preset=g.get('preset') or 'Early Sunset', shade=g.get('style', 'horizontal'))
        self.start_c = c1, g.get('c2', 0xFFFFFF)
        shades = list(SHADES) if self.data['slide'] else SHADES[:5] + (('title', 'Fro&m center'),)
        B = lambda key, y, t: [text(7, y, t)]
        return {'Gradient': [box('', 8, 11, 271, 112, 'Colors'), radio('kind', 17, 50, '&One color', 'one'), radio('kind', 17, 69, '&Two colors', 'two'), radio('kind', 17, 89, 'P&reset', 'preset'),
                             text(152, 35, 'Color &1:', key='#t1'), area('#c1', 152, 45, 113, 21), text(152, 80, 'Color &2:', key='#t2'), area('#c2', 152, 90, 113, 21),
                             text(152, 35, 'Pr&eset colors:', key='#t3'), combo('preset', 152, 55, 113, [(n, n) for n in PRESETS]), area('#dark', 150, 78, 120, 34),
                             box('', 8, 133, 128, 145, 'Shading styles')] + [radio('shade', 17, 160 + round(19.4 * i), t, k) for i, (k, t) in enumerate(shades)] + [
                                 box('', 143, 133, 136, 145), text(150, 140, 'Variant&s'), area('#variants', 154, 155, 116, 110)],
                'Texture': [text(7, 19, '&Texture:'), area('#textures', 8, 30, 270, 156), area('#tname', 8, 192, 270, 28), push('!other', 158, 238, '&Other Texture...', 119)],
                'Pattern': [text(7, 19, 'Pa&ttern:'), area('#patterns', 8, 30, 264, 156), area('#pname', 8, 192, 270, 28), text(7, 240, '&Foreground:'), area('#fg', 8, 249, 129, 21),
                            text(148, 240, '&Background:'), area('#bg', 148, 249, 129, 21)],
                'Picture': [text(7, 19, 'Picture:'), area('#picture', 8, 30, 270, 108), area('#fname', 8, 146, 270, 28), push('!select', 158, 192, 'Se&lect Picture...', 119)]}

    def area(self, key, o):
        n, f = key[1:], self.f
        if n in ('c1', 'c2', 'fg', 'bg'):
            v = {'c1': self.start_c[0], 'c2': self.start_c[1], 'fg': f.get('fg', self.data['base']), 'bg': f.get('bg', 0xFFFFFF)}[n]
            b = PptColor(self, v, lambda: self.again('gradient' if n[0] == 'c' else 'pattern'), (('Automatic', -1),))
            b.pick = lambda c, b=b, v=v: PptColor.pick(b, v if c == -1 else c)
            setattr(self, n, b)
            return b
        if n == 'dark':
            box_ = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            self.slider = Bar(255, 5)
            self.slider.set_value(128)
            self.slider.connect('value-changed', lambda *_: self.again('gradient'))
            row = Gtk.Box()
            for t, end in (('Dar_k', False), ('Ligh_t', True)):
                b = Gtk.Label.new_with_mnemonic(t); b.get_style_context().add_class('w2k-tahoma'); b.set_mnemonic_widget(self.slider)
                (row.pack_end if end else row.pack_start)(b, False, False, 2)
            box_.pack_start(self.slider, False, False, 0); box_.pack_start(row, False, False, 0)
            self.dark = box_
            return box_
        if n == 'variants':
            self.variants = Pick(self, [(58 * (i % 2), 55 * (i // 2), 57, 54) for i in range(4)], self.one, lambda: self.again('gradient'), 2, f.get('variant', 0) if f['t'] == 'gradient' else -1, self.on_ok)
            return self.variants
        if n == 'patterns':
            self.patterns = Pick(self, [(33 * (i // 6), 26 * (i % 6), 32, 25) for i in range(48)], self.one_pattern, lambda: self.again('pattern'), 1, f['pattern'] if f['t'] == 'pattern' else -1, self.on_ok)
            self.patterns.steps = (6, 1)
            return self.patterns
        if n == 'textures':
            self.names, self.files = self.table()
            if f['t'] == 'texture' and f.get('name') not in self.names and f.get('path'):
                self.names.append(f.get('name') or ''); self.files.append(f['path'])
            self.pbs = {}
            self.textures = Pick(self, [(63 * (i % 4), 52 * (i // 4), 62, 51) for i in range(len(self.names))], self.one_texture, lambda: self.again('texture'), 4,
                                 self.names.index(f['name']) if f['t'] == 'texture' and f.get('name') in self.names else -1, self.on_ok)
            self.textures.set_size_request(252, 52 * -(-len(self.names) // 4))
            sw = Gtk.ScrolledWindow()
            sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS); sw.set_overlay_scrolling(False); sw.set_shadow_type(Gtk.ShadowType.NONE)
            sw.add(self.textures)
            return sw
        return super().area(key, o)

    def table(self):
        """LibreOffice's textures: their names and files, unpacked into a folder that goes away with the box"""
        import atexit
        import os
        import re
        import shutil
        import tempfile
        import zipfile
        names, files = [], []
        self.folder = tempfile.mkdtemp(prefix='textures-')
        atexit.register(shutil.rmtree, self.folder, True)
        try:
            z = zipfile.ZipFile(BOB)
            for m in re.finditer(r'draw:name="([^"]*)" xlink:href="([^"]*)"', z.read('Content.xml').decode()):
                p = os.path.join(self.folder, os.path.basename(m[2]))
                with open(p, 'wb') as o:
                    o.write(z.read(m[2]))
                names.append(m[1].replace('&amp;', '&')); files.append(p)
        except (OSError, KeyError, zipfile.BadZipFile) as e:
            print('textures:', e, file=__import__('sys').stderr)
        return names, files

    def one(self, cr, i, x, y, w, h, on):
        style = self.value('shade')
        if style == 'title' and i > 1:
            fill(cr, x, y, w, h, FACE)
            return
        if on:
            frame(cr, x, y, w, h)
        else:
            edge(cr, x, y, w, h, 'sunken')
        if self.value('kind'):
            paint(cr, dict(self.gradient(), variant=i), x + 2, y + 2, w - 4, h - 4)

    def one_pattern(self, cr, i, x, y, w, h, on):
        edge(cr, x, y, w, h, 'sunken')
        tile(cr, pattern_surface(i, self.fg.v, self.bg.v), x + 2, y + 2, w - 4, h - 4)
        if on:
            frame(cr, x, y, w, h); frame(cr, x + 1, y + 1, w - 2, h - 2, WINDOW); frame(cr, x + 2, y + 2, w - 4, h - 4)

    def one_texture(self, cr, i, x, y, w, h, on):
        edge(cr, x, y, w, h, 'sunken')
        if i not in self.pbs:
            self.pbs[i] = image(self.files[i])
        if self.pbs[i]:
            paint(cr, {'t': 'texture', 'pb': self.pbs[i]}, x + 2, y + 2, w - 4, h - 4)
        if on:
            frame(cr, x, y, w, h); frame(cr, x + 1, y + 1, w - 2, h - 2, WINDOW); frame(cr, x + 2, y + 2, w - 4, h - 4)

    def gradient(self):
        k = self.value('kind')
        v = {'t': 'gradient', 'style': self.value('shade'), 'variant': max(0, self.variants.at), 'c1': self.c1.v, 'c2': self.c2.v, 'preset': self.value('preset') if k == 'preset' else None}
        if k == 'one':
            n = self.slider.get_value() / 255               # darker or lighter than the colour
            v['c2'] = sum(round(c * 2 * n if n < .5 else c + (255 - c) * (2 * n - 1)) << s for c, s in zip(parts(self.c1.v), (16, 8, 0)))
        return v

    def label(self, cr, w, t):
        W, H = 270, 28
        fill(cr, 0, 0, W, 1, SHADOW); fill(cr, 0, 0, 1, H, SHADOW); fill(cr, 0, H - 1, W, 1, HILIGHT); fill(cr, W - 1, 0, 1, H, HILIGHT)
        words(w, cr, t, (W - w.create_pango_layout(t).get_pixel_size()[0]) // 2, H // 2)

    def draw_tname(self, w, cr):
        self.label(cr, w, self.names[self.textures.at] if self.textures.at >= 0 else '')

    def draw_pname(self, w, cr):
        self.label(cr, w, PATTERNS[self.patterns.at][0] if self.patterns.at >= 0 else '')

    def draw_fname(self, w, cr):
        p = self.now.get('path') if self.now and self.now['t'] == 'picture' else ''
        self.label(cr, w, p.rpartition('/')[2].rpartition('.')[0] if p else '')

    def draw_picture(self, _w, cr):
        edge(cr, 0, 0, 270, 108, 'sunken')
        pb = image(self.now['path']) if self.now and self.now['t'] == 'picture' else None
        if pb:
            k = min(266 / pb.get_width(), 104 / pb.get_height())
            w, h = max(1, round(pb.get_width() * k)), max(1, round(pb.get_height() * k))
            Gdk.cairo_set_source_pixbuf(cr, pb.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR), (270 - w) // 2, (108 - h) // 2); cr.paint()

    def aside(self):
        a = self.sample = Gtk.DrawingArea()
        a.set_size_request(74, 82)
        a.get_style_context().add_class('w2k-tahoma')
        a.connect('draw', self.draw_sample)
        self.side.put(a, 6, 245)

    def draw_sample(self, w, cr):
        words(w, cr, 'Sample:', 0, 7)
        frame(cr, 4, 17, 68, 65)
        paint(cr, self.now, 5, 18, 66, 63)

    now = None

    def made(self):
        super().made()
        self.now = self.f if self.f['t'] in ('gradient', 'texture', 'pattern', 'picture') else None
        self.w['!ok'].set_sensitive(self.now is not None)
        self.changed(['kind', 'shade', 'preset'], lambda: self.again('gradient'))
        self.parts_()
        start = {'gradient': 'Gradient', 'texture': 'Texture', 'pattern': 'Pattern', 'picture': 'Picture'}.get(self.f['t'], 'Gradient')
        self.connect('map', lambda *_: self.parts_() or GLib.idle_add(lambda: self.tabs.choose(start) and False))

    def parts_(self):
        k = self.value('kind')
        for w, on in ((self.w['#t1'], k != 'preset'), (self.c1, k != 'preset'), (self.w['#t2'], k in ('two', '')), (self.c2, k in ('two', '')), (self.dark, k == 'one'),
                      (self.w['#t3'], k == 'preset'), (self.w['preset'], k == 'preset')):
            (w.get_parent() if isinstance(w.get_parent(), Gtk.EventBox) and w.get_parent() is not self else w).set_visible(on)

    def again(self, what):
        """something of this page was chosen"""
        if not self.ready:
            return
        if what == 'gradient':
            if not self.value('kind'):
                for v, b in self.w['kind']:
                    if v == 'one':
                        b.set_active(True)
                return
            if self.value('shade') == 'title' and self.variants.at > 1:
                self.variants.at = 0
            self.parts_()
            self.now = self.gradient()
            if self.variants.at < 0:
                self.variants.at = 0
        elif what == 'pattern' and self.patterns.at >= 0:
            self.now = {'t': 'pattern', 'pattern': self.patterns.at, 'fg': self.fg.v, 'bg': self.bg.v}
        elif what == 'texture':
            self.now = {'t': 'texture', 'name': self.names[self.textures.at], 'path': self.files[self.textures.at]}
        self.w['!ok'].set_sensitive(self.now is not None)
        self.queue_draw()

    def press_other(self):
        p = ask_picture(self, 'Select Texture')
        if p and image(p):
            self.names.append(p.rpartition('/')[2].rpartition('.')[0]); self.files.append(p)
            i = len(self.names) - 1
            self.textures.cells.append((63 * (i % 4), 52 * (i // 4), 62, 51))
            self.textures.set_size_request(252, 52 * -(-len(self.names) // 4))
            self.textures.at = i
            self.again('texture')

    def press_select(self):
        p = ask_picture(self, 'Select Picture')
        if p and image(p):
            self.now = {'t': 'picture', 'path': p}
            self.again('picture')

    def good(self, v):
        n = self.now
        if n is None:
            return False
        if n['t'] == 'pattern':
            n = dict(n, bits=PATTERNS[n['pattern']][1].hex(), name=PATTERNS[n['pattern']][0])
        elif n['t'] == 'gradient':
            n = dict(n, stops=[list(x) for x in stops_of(n)])
        elif n['t'] == 'texture' and n['path'].startswith(getattr(self, 'folder', '//')):          # Office reads it after this window has gone
            n = dict(n, inside=n['path'].rpartition('/')[2])
        v['fill'] = {k: x for k, x in n.items() if k != 'pb'}
        return True


# ---- Background

def mini(w, cr, x, y, W, H, c, back=None, diamond=False, small=False):
    """a slide in small: c = the eight colours of a scheme; back = its background when that is no plain colour"""
    if back:
        paint(cr, back, x, y, W, H)
    else:
        fill(cr, x, y, W, H, parts(c[0]))

    def poly(pts, col, line):
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        cr.close_path(); rgb(cr, parts(col)); cr.fill()
        if line is not None:
            for a, b in zip(pts, pts[1:] + pts[:1]):
                cr.move_to(a[0] + .5, a[1] + .5); cr.line_to(b[0] + .5, b[1] + .5)
            rgb(cr, parts(line)); cr.set_line_width(1); cr.stroke()
    if small:
        t = 'Title'
        words(w, cr, t, x + (W - w.create_pango_layout(t).get_pixel_size()[0]) // 2 + 1, y + 9, color=parts(c[3]))
        words(w, cr, 'Bullet', x + 17, y + 20, color=parts(c[1])); fill(cr, x + 10, y + 20, 3, 2, parts(c[1]))
        px, py, pw, ph, tip, base, chart = 7, 28, 21, 13, 7, 46, ((33, 9, 4), (39, 13, 5), (46, 18, 6), (53, 15, 7))
        bar, top = 7, 28
    else:
        t = 'Title of Slide'
        words(w, cr, t, x + 25, y + 13, color=parts(c[3])); words(w, cr, 'Bullet text', x + 19, y + 31, color=parts(c[1])); fill(cr, x + 10, y + 31, 2, 2, parts(c[1]))
        px, py, pw, ph, tip, base, chart = 10, 45, 35, 19, 10, 74, ((53, 15, 4), (64, 20, 5), (76, 30, 6), (88, 24, 7))
        bar, top = 12, 43
    shape = lambda d: [(x + px + d, y + py + d), (x + px + pw - tip + d, y + py + d), (x + px + pw + d, y + py + ph // 2 + d), (x + px + pw - tip + d, y + py + ph + d), (x + px + d, y + py + ph + d)]
    poly(shape(2), c[2], None); poly(shape(0), c[4], c[1])
    if diamond:
        poly([(x + 9, y + 3), (x + 15, y + 8), (x + 9, y + 13), (x + 3, y + 8)], c[4], c[1])
    for bx, bh, i in chart:
        fill(cr, x + bx, y + base - bh, bar + 1, bh + 1, parts(c[1])); fill(cr, x + bx + 1, y + base - bh + 1, bar - 1, bh - 1, parts(c[i]))
    fill(cr, x + chart[0][0], y + top, 1, base - top, parts(c[1]))


APPLY = (('all', 'Apply &to All'), ('apply', '&Apply'), ('cancel', 'Cancel'), ('preview', '&Preview'))


class Slides(P):
    """what goes to this slide or to all of them"""
    def press_all(self):
        self.end(True)

    def press_apply(self):
        self.end(False)

    def end(self, all_):
        v = self.collect()
        if self.good(v):
            v['all'] = all_
            say({'ok': v})
            self.destroy()

    def on_ok(self):
        self.end(self.data.get('master', False))

    press_ok = on_ok


class PptBackground(Slides):
    title, W, H = 'Background', 218, 181

    def content(self):
        return [box('', 6, 11, 130, 143), text(13, 17, '&Background fill'), area('#mini', 17, 32, 107, 78), area('#fill', 15, 124, 110, 21), check('omit', 6, 168, 'Omit background &graphics from master')] + column(APPLY, 146, 65)

    def area(self, key, o):
        if key == '#fill':
            self.fill = FillBox(self, self.data['fill'], self.queue_draw, (('Automatic', -1),))
            return self.fill
        return super().area(key, o)

    def draw_mini(self, w, cr):
        edge(cr, 0, 0, 107, 78, 'sunken')
        f = self.fill.fill
        if not f or f['t'] == 'auto':
            f = self.data['auto']
        mini(w, cr, 2, 2, 103, 74, self.data['scheme'], f, diamond=not self.w['omit'].get_active())

    def made(self):
        super().made()
        self.first_fill = self.fill.fill
        self.changed(['omit'], self.queue_draw)
        self.w['!all' if self.data.get('master') else '!apply'].grab_default()
        if self.data.get('master'):
            self.w['!apply'].set_sensitive(True)

    def right(self, v):
        v['fill'] = self.fill.fill
        if self.fill.fill != self.first_fill:
            v['changed'].append('fill')
        return True


# ---- Color Scheme

DEFAULTS = [[int(c, 16) for c in x.split()] for x in (
    'FFFFFF 000000 808080 000000 00CC99 3333CC CCCCFF B2B2B2', '0000FF FFFFFF 000000 FFFF00 FF9900 00FFFF FF0000 969696', 'FFFFCC 000000 808000 666633 339933 800000 0033CC FFCC66',
    'FFFFFF 000000 333333 000000 DDDDDD 808080 4D4D4D EAEAEA', 'FFFFFF 000000 808080 000000 FFCC66 0000FF CC00CC C0C0C0', 'FFFFFF 000000 808080 000000 C0C0C0 0066FF FF0000 009900',
    'FFFFFF 000000 808080 000000 3399FF 99FFCC CC00CC B2B2B2')]


class PptScheme(Slides):
    title, W, H = 'Color Scheme', 434, 277
    tabs_class, around = Narrow, (6, 10, 5, 7, 0)
    row = ()

    def buttons(self, _gap):
        self.ok = self.w['!all']
        return Gtk.Box()

    def content(self):
        d = self.data
        self.list = [list(x) for x in d['schemes']]
        if d['scheme'] not in self.list:
            self.list.insert(0, list(d['scheme']))
        self.c = list(d['scheme'])
        two = lambda n: [push('!' + k + n, 315, y, t, 66) for (k, t), y in zip(APPLY, (19, 47, 75, 111))]
        return {'Standard': [box('', 9, 9, 246, 200), text(16, 15, '&Color schemes'), area('#list', 21, 29, 216, 167), push('!delete', 90, 230, 'De&lete Scheme', 83), area('#tip', 264, 133, 162, 134)] + two(''),
                'Custom': [box('', 9, 9, 187, 220), text(16, 15, '&Scheme colors'), area('#colors', 21, 29, 170, 148), push('!change', 58, 208, 'Change C&olor...', 89), push('!add', 36, 251, 'A&dd As Standard Scheme', 133),
                           area('#mini', 291, 160, 107, 79)] + two('2')}

    press_all2, press_apply2, press_preview2 = Slides.press_all, Slides.press_apply, P.press_preview

    def press_cancel2(self):
        self.destroy()

    def area(self, key, o):
        if key == '#list':
            self.pick = Pick(self, self.places(), self.one, self.chosen, 3, self.list.index(self.c), lambda: self.on_ok())
            return self.pick
        if key == '#colors':
            self.eight = Pick(self, [(0, 18 * i, 170, 18) for i in range(8)], self.field, lambda: None, 1, 0, self.press_change)
            return self.eight
        return super().area(key, o)

    def places(self):
        return [(71 * (i % 3), 55 * (i // 3), 72, 56) for i in range(len(self.list))]

    def one(self, cr, i, x, y, w, h, on):
        edge(cr, x + 2, y + 2, 68, 52, 'sunken')
        mini(self.pick, cr, x + 4, y + 4, 64, 48, self.list[i], small=True)
        if on:
            dots(cr, x, y, w, h); frame(cr, x + 1, y + 1, w - 2, h - 2); frame(cr, x + 2, y + 2, w - 4, h - 4)

    def field(self, cr, i, x, y, w, h, on):
        edge(cr, x + 1, y + 1, 16, 17, 'sunken'); fill(cr, x + 2, y + 2, 14, 15, parts(self.c[i]))
        if on:
            frame(cr, x, y, 18, 18); frame(cr, x + 1, y + 1, 16, 16)
        words(self.eight, cr, SCHEME[i], x + 23, y + 10)

    def draw_mini(self, w, cr):
        edge(cr, 0, 0, 107, 79, 'sunken')
        mini(w, cr, 2, 2, 103, 75, self.c)

    def draw_tip(self, w, cr):
        etched(cr, 0, 0, 161, 133)
        for i, t in enumerate(('Tip for new', 'users')):
            words(w, cr, t, 8, 24 + 13 * i)
        for i, t in enumerate(('Use a light background for', 'overheads and a dark', 'background for on-screen', 'presentations and 35mm', 'slides.')):
            words(w, cr, t, 8, 67 + 13 * i)
        x, y, Y_, G_, C_, K_ = 119, 12, (255, 255, 0), (128, 128, 128), (0, 255, 255), (0, 0, 0)    # a shining lamp over a dotted sheet
        for up, color in ((4, G_), (0, K_)):
            for i in range(-11, 12):
                h = 11 - abs(i)
                fill(cr, x + i, y + 21 - h + up, 1, 2 * h + 1, color)
        for i in range(-10, 11):
            h = 10 - abs(i)
            for n in range(-h, h + 1):
                fill(cr, x + i, y + 21 + n, 1, 1, C_ if i % 2 and n % 2 else (255, 255, 255))
        for i, h in enumerate((5, 9, 11, 13, 13, 15, 15, 15, 15, 13, 13, 11, 9, 7, 5)):
            fill(cr, x - h // 2, y + 6 + i, h, 1, K_)
            if i:
                fill(cr, x - h // 2 + 1, y + 6 + i, h - 2, 1, Y_)
        for i in range(5):
            fill(cr, x - 2, y + 21 + i, 5, 1, K_)
            fill(cr, x - 1, y + 21 + i, 3, 1, (192, 192, 192) if i % 2 else G_)
        fill(cr, x, y + 9, 2, 7, K_); fill(cr, x, y + 17, 2, 2, K_)
        for dx, dy in ((0, 0), (0, 2), (-9, 3), (-7, 5), (9, 3), (7, 5), (-13, 11), (-11, 11), (-13, 13), (13, 11), (11, 11), (13, 13)):
            fill(cr, x + dx, y + dy, 1, 1, Y_); fill(cr, x + dx + 1, y + dy, 1, 1, G_)

    def made(self):
        super().made()
        for k in ('!preview', '!preview2', '!add'):
            self.w[k].set_sensitive(False)
        self.connect('map', lambda *_: self.w['!all'].grab_default())
        self.w['!delete'].set_sensitive(len(self.list) > 1)

    def touch(self):
        if self.ready:
            for k in ('!preview', '!preview2'):
                self.w[k].set_sensitive(True)

    def chosen(self):
        self.c = list(self.list[self.pick.at])
        self.w['!add'].set_sensitive(False)
        self.queue_draw()

    def press_change(self):
        i = self.eight.at
        c = ask_color(self, self.c[i])
        if c is not None and c != self.c[i]:
            self.c[i] = c
            self.w['!add'].set_sensitive(self.c not in self.list)
            self.touch()
            self.queue_draw()

    def lists(self):
        self.pick.cells = self.places()
        self.w['!delete'].set_sensitive(len(self.list) > 1)
        self.queue_draw()
        say({'schemes': self.list})

    def press_add(self):
        self.list.append(list(self.c))
        self.pick.at = len(self.list) - 1
        self.w['!add'].set_sensitive(False)
        self.lists()

    def press_delete(self):
        del self.list[self.pick.at]
        self.pick.at = min(self.pick.at, len(self.list) - 1)
        self.chosen(); self.touch()
        self.lists()

    def right(self, v):
        v['scheme'] = self.c
        if self.c != self.data['scheme']:
            v['changed'].append('scheme')
        return True


# ---- Format AutoShape, Picture, Text Box, Placeholder, Object

class Choice(ColorBox):
    """a list whose lines are small drawings.  items = [(value, painter(cr, x, y, w, h, colour), can be chosen)]"""
    def __init__(self, owner, value, items, across=1, wide=90, high=16):
        super().__init__(owner, value, lambda: None)
        self.items, self.across, self.wide, self.high = items, across, wide, high

    def draw(self, w, cr):
        v, self.v = self.v, None
        super().draw(w, cr)
        self.v = v
        W, H = self.get_allocated_width(), self.get_allocated_height()
        on = self.has_focus() and self.owner.get_focus_visible()
        p = next((p for x, p, _on in self.items if x == v), None)
        if p and self.is_sensitive():
            p(cr, 4, 3, W - 25, H - 6, LIT if on else BLACK)
        return False

    def pick(self, v):
        super().pick(v)
        self.owner.touch()

    def drop(self):
        m = Gtk.Menu()
        for n, (v, p, can) in enumerate(self.items):
            i = Gtk.MenuItem()
            a = Gtk.DrawingArea()
            a.set_size_request(self.wide, self.high)
            a.connect('draw', lambda w, cr, p=p, i=i, can=can: p(cr, 2, 0, w.get_allocated_width() - 4, self.high, SHADOW if not can else LIT if i.get_state_flags() & Gtk.StateFlags.PRELIGHT else BLACK) and False)
            i.add(a)
            i.set_sensitive(can)
            i.connect('activate', lambda _i, v=v: self.pick(v))
            m.attach(i, n % self.across, n % self.across + 1, n // self.across, n // self.across + 1)
        m.show_all()
        m.attach_to_widget(self, None)
        paneless_menu.popup_at(m, self, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST)


def rule_(px):
    return lambda cr, x, y, w, h, c: fill(cr, x, y + (h - px) // 2, w, px, c)


def rules(*bars):
    """lines side by side: (from the top, height)"""
    def p(cr, x, y, w, h, c):
        high = max(a + b for a, b in bars)
        for a, b in bars:
            fill(cr, x, y + (h - high) // 2 + a, w, b, c)
    return p


def dashes(*lengths):
    def p(cr, x, y, w, h, c):
        at, on, i = 0, True, 0
        while at < w:
            n = min(lengths[i % len(lengths)], w - at)
            if on:
                fill(cr, x + at, y + h // 2 - 1, n, 3, c)
            at += lengths[i % len(lengths)]; on = not on; i += 1
    return p


STYLE = [(.25, rule_(1), True), (.5, rule_(1), True), (.75, rule_(1), True), (1, rule_(1), True), (1.5, rule_(2), True), (2.25, rule_(3), True), (3, rule_(4), True), (4.5, rule_(6), True), (6, rule_(8), True),
         ('d3', rules((0, 1), (3, 1)), False), ('d45', rules((0, 1), (2, 4)), False), ('d45b', rules((0, 4), (5, 1)), False), ('d6', rules((0, 1), (2, 4), (7, 1)), False)]
DASHED = [('solid', rule_(3), True), ('sysdot', dashes(3, 3), True), ('rounddot', dashes(3, 5), True), ('dash', dashes(12, 6), True), ('dashdot', dashes(12, 6, 3, 6), True), ('longdash', dashes(24, 6), True),
          ('longdashdot', dashes(24, 6, 3, 6), True), ('longdashdotdot', dashes(24, 6, 3, 6, 3, 6), True)]


def head_(kind, size=5, end=False):
    """a line with an arrow head at its left (or right) end"""
    a, b = (3, 5, 7)[size // 3 if kind else 1], (4, 6, 9)[size % 3 if kind else 1]

    def p(cr, x, y, w, h, c):
        m = y + h // 2
        X = (lambda v: x + w - 1 - v) if end else (lambda v: x + v)
        rgb(cr, c)
        L, W = 0 if kind in ('', 'open') else b - 1, w - 4
        for v in range(L, W):
            cr.rectangle(X(v), m, 1, 1)
        for v in range(b + 1):
            t = {'triangle': a * v / b, 'stealth': a * v / b, 'diamond': a * (1 - abs(2 * v / b - 1)), 'oval': a * max(0, 1 - (2 * v / b - 1) ** 2) ** .5, 'open': a * v / b}.get(kind)
            if t is None:
                break
            t = round(t)
            if kind == 'open':
                cr.rectangle(X(v), m - t, 1, 2); cr.rectangle(X(v), m + t, 1, 1)
            elif kind == 'stealth' and v > b * .6:
                k = round(a * (v - b * .6) / (b * .4))
                cr.rectangle(X(v), m - t, 1, max(1, t - k + 1)); cr.rectangle(X(v), m + k, 1, max(1, t - k + 1))
            else:
                cr.rectangle(X(v), m - t, 1, 2 * t + 1)
        cr.fill()
    return p


ARROWS = ('', 'triangle', 'open', 'stealth', 'diamond', 'oval')
OKP = (('ok', 'OK', 74, 7), ('cancel', 'Cancel', 74, 9), ('preview', '&Preview', 74, 0))
ANCHORS = [('top', 'Top'), ('middle', 'Middle'), ('bottom', 'Bottom'), ('topc', 'Top Centered'), ('middlec', 'Middle Centered'), ('bottomc', 'Bottom Centered')]


class PptObject(P):
    title, W, H = 'Format AutoShape', 398, 282
    tabs_class, row = Pages, OKP

    def __init__(self, data, xid, keys):
        self.title = data['title']
        super().__init__(data, xid, keys)

    def content(self):
        what = {'Format Text Box': 'text box', 'Format Placeholder': 'placeholder'}.get(self.title, 'AutoShape')
        H_ = lambda y, t: group7(y, t)
        inch = lambda k, x, y, lo=0, hi=56: self.stepper(k, .1, '"', lo, hi) or spin(k, x, y, 71, 0, 0, turn='turn_' + k)
        pct = lambda k, x, y, lo, hi: self.stepper(k, 1, '%', lo, hi) or spin(k, x, y, 71, 0, 0, turn='turn_' + k)
        self.stepper('weight', .25, 'pt', 0, 1584); self.stepper('rotation', 1, DEG, -3600, 3600)
        return {'Colors and Lines': [H_(14, 'Fill'), text(19, 41, '&Color:'), area('#fill', 87, 31, 97, 21), check('semi', 213, 41, 'Semi&transparent'),
                                     H_(71, 'Line'), text(19, 98, 'C&olor:', key='#lo'), area('#line', 87, 88, 97, 21), text(206, 98, '&Style:', key='#ls'), area('#style', 279, 88, 97, 21),
                                     text(19, 127, '&Dashed:', key='#ld'), area('#dashed', 87, 117, 97, 21), text(206, 127, '&Weight:', key='#lw'), spin('weight', 279, 127, 97, 0, 0, turn='turn_weight'),
                                     text(19, 156, 'Co&nnector:', key='#lc'), combo('connector', 87, 157, 97, [('straight', 'Straight'), ('elbow', 'Elbow'), ('curved', 'Curved')] if self.data['values'].get('connector') else [('', '')]),
                                     H_(186, 'Arrows'), text(19, 211, '&Begin style:', key='#a1'), area('#begin', 87, 202, 97, 21), text(206, 211, '&End style:', key='#a2'), area('#end', 279, 202, 97, 21),
                                     text(19, 241, 'Beg&in size:', key='#a3'), area('#beginsize', 87, 231, 97, 21), text(206, 241, 'End si&ze:', key='#a4'), area('#endsize', 279, 231, 97, 21),
                                     check('default', 20, 268, 'De&fault for new objects')],
                'Size': [H_(14, 'Size and rotate'), text(14, 40, 'H&eight:'), inch('height', 87, 40), text(206, 40, 'Wi&dth:'), inch('width', 279, 40), text(14, 68, 'Ro&tation:'), spin('rotation', 87, 68, 71, 0, 0, turn='turn_rotation'),
                         H_(96, 'Scale'), text(14, 122, '&Height:'), pct('sheight', 87, 122, 1, 10000), text(206, 122, '&Width:'), pct('swidth', 279, 122, 1, 10000), check('lock', 15, 146, 'Lock &aspect ratio'),
                         check('relative', 15, 166, '&Relative to original picture size'), check('best', 15, 186, '&Best scale for slide show'), text(206, 186, 'Res&olution:', key='#res'),
                         combo('resolution', 279, 186, 97, [(640, '640 x 480'), (800, '800 x 600'), (1024, '1024 x 768'), (1152, '1152 x 882'), (1280, '1280 x 1024'), (1600, '1600 x 1200')]),
                         H_(214, 'Original size'), text(14, 236, 'Height:', key='#oh'), text(87, 236, '', 80, key='#ohn'), text(206, 236, 'Width:', key='#ow'), text(279, 236, '', 80, key='#own'), push('!resize', 302, 262, 'Re&set', 74)],
                'Position': [H_(14, 'Position on slide'), text(14, 40, '&Horizontal:'), inch('left', 87, 40, -56), text(182, 40, '&From:'), combo('hfrom', 222, 40, 120, [('corner', 'Top Left Corner'), ('center', 'Center')]),
                             text(14, 68, '&Vertical:'), inch('top', 87, 68, -56), text(182, 68, 'F&rom:'), combo('vfrom', 222, 68, 120, [('corner', 'Top Left Corner'), ('center', 'Center')])],
                'Picture': [H_(14, 'Crop from'), text(14, 40, '&Left:', key='#p1'), inch('cleft', 87, 40, -56), text(206, 40, '&Top:', key='#p2'), inch('ctop', 279, 40, -56), text(14, 68, '&Right:', key='#p3'), inch('cright', 87, 68, -56),
                            text(206, 68, '&Bottom:', key='#p4'), inch('cbottom', 279, 68, -56), H_(96, 'Image control'), text(14, 122, '&Color:', key='#p5'),
                            combo('mode', 87, 122, 120, [('STANDARD', 'Automatic'), ('GREYS', 'Grayscale'), ('MONO', 'Black & White'), ('WATERMARK', 'Watermark')]), text(14, 152, 'Bright&ness:', key='#p6'), area('#bright', 87, 141, 160, 24),
                            pct('light', 279, 152, 0, 100), text(14, 182, 'Co&ntrast:', key='#p7'), area('#contr', 87, 171, 160, 24), pct('contrast', 279, 182, 0, 100), push('!recolor', 222, 262, 'R&ecolor...', 74),
                            push('!repic', 302, 262, 'Re&set', 74)],
                'Text Box': [text(7, 22, 'Text &anchor point:'), combo('anchor', 159, 23, 143, ANCHORS), H_(50, 'Internal margin'), text(14, 75, '&Left:'), inch('mleft', 87, 75), text(182, 75, '&Top:'), inch('mtop', 255, 75),
                             text(14, 103, '&Right:'), inch('mright', 87, 103), text(182, 103, '&Bottom:'), inch('mbottom', 255, 103), check('wrap', 15, 135, '&Word wrap text in AutoShape'),
                             check('grow', 15, 158, 'Resize AutoShape to &fit text'), check('turned', 15, 181, 'Rotat&e text within AutoShape by 90\u00B0')],
                'Web': [text(7, 17, 'Alternative &text:'), area('#web', 8, 28, 382, 150), text(7, 192, 'Web browsers display alternative text while pictures are loading or if'), text(7, 205, 'they are missing.'),
                        text(7, 225, 'Web search engines use alternative text to help find Web pages.'), text(7, 238, 'Alternative text is also used to assist users with disabilities.')]}

    def area(self, key, o):
        d, n = self.data, key[1:]
        if n == 'fill':
            w = FillBox(self, d['fill'], self.queue_draw, (('No Fill', -2), ('Automatic', -1)), slide=True)
        elif n == 'line':
            w = PptColor(self, d['line'], self.lines, (('No Line', -2), ('Automatic', -1)), extra=[('_Patterned Lines...', None)])
            w.say_[-2] = 'No Line'
        elif n == 'style':
            w = Choice(self, None, STYLE)
            w.cb = lambda: self.w['weight'].set_text(shown(w.v, ' pt'))
        elif n == 'dashed':
            w = Choice(self, d['dash'], DASHED)
        elif n in ('begin', 'end'):
            w = Choice(self, d[n], [(k, head_(k, 4, n == 'end'), True) for k in ARROWS], 3, 32)
            w.cb = self.lines
        elif n in ('beginsize', 'endsize'):
            w = Choice(self, d[n], [(i, head_('triangle', i, n[0] == 'e'), True) for i in range(9)], 3, 32)
        elif n in ('bright', 'contr'):
            k = 'light' if n == 'bright' else 'contrast'
            w = Bar(100, 1)
            w.set_value(degrees(d['values'].get(k) or '') or 50)
            w.connect('value-changed', lambda s, k=k: self.moved(k, s))
            setattr(self, 'x_' + n, w)
            w = Gtk.Box()
            w.pack_start(getattr(self, 'x_' + n), True, True, 0)
            return w
        elif n == 'web':
            sw = Gtk.ScrolledWindow()
            sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.set_shadow_type(Gtk.ShadowType.IN); sw.set_overlay_scrolling(False)
            t = Gtk.TextView()
            t.set_wrap_mode(Gtk.WrapMode.WORD_CHAR); t.set_accepts_tab(False)
            t.get_buffer().set_text(d['alt'] or '')
            t.get_buffer().connect('changed', lambda *_: self.touch())
            sw.add(t)
            self.web = t
            return sw
        else:
            return super().area(key, o)
        setattr(self, 'x_' + n, w)
        return w

    def moved(self, k, s):
        if self.ready and round(degrees(self.value(k)) or 0) != round(s.get_value()):
            self.w[k].set_text('%d%%' % s.get_value())

    def lines(self):
        """what can be chosen depends on whether there is a line"""
        d = self.data
        on = self.x_line.v not in (-2,)
        for w in (self.x_style, self.x_dashed):
            w.set_sensitive(on)
        for k in ('weight', '#ls', '#ld', '#lw'):
            self.on(k, on)
        arrows = on and d['open']
        for n, l in (('begin', '#a1'), ('end', '#a2')):
            getattr(self, 'x_' + n).set_sensitive(arrows); self.on(l, arrows)
            size = arrows and bool(getattr(self, 'x_' + n).v)
            getattr(self, 'x_' + n + 'size').set_sensitive(size); self.on({'begin': '#a3', 'end': '#a4'}[n], size)

    def made(self):
        super().made()
        d, w = self.data, self.w
        self.first_ = {n: getattr(self, 'x_' + n).v for n in ('line', 'dashed', 'begin', 'end', 'beginsize', 'endsize')}
        self.first_fill, self.first_alt = self.x_fill.fill, d['alt']
        self.x_style.v = number(self.value('weight'), 'pt')
        self.changed(['weight'], lambda: setattr(self.x_style, 'v', number(self.value('weight'), 'pt')) or self.x_style.queue_draw())
        self.lines()
        if not d['fillable']:
            self.x_fill.set_sensitive(False); self.on('semi', False)
        self.on('connector', bool(d['values'].get('connector'))); self.on('#lc', bool(d['values'].get('connector')))
        pic = d['picture']
        for k in ('relative', 'best', '#oh', '#ow', '!resize'):
            self.on(k, pic)
        if pic:
            w['#ohn'].set_text(shown(d['original'][1], '"')); w['#own'].set_text(shown(d['original'][0], '"'))
        self.on('!recolor', False)                          # LibreOffice has no list of a picture's colours
        self.scale_links()
        self.w['#p6'].set_mnemonic_widget(self.x_bright); self.w['#p7'].set_mnemonic_widget(self.x_contr)
        self.changed(['light'], lambda: self.x_bright.set_value(degrees(self.value('light')) or 0))
        self.changed(['contrast'], lambda: self.x_contr.set_value(degrees(self.value('contrast')) or 0))
        self.x_start = d.get('page')
        if self.x_start and self.x_start != 'Colors and Lines':          # the first page is there already, with its keyboard focus
            self.connect('map', lambda *_: GLib.idle_add(lambda: self.tabs.choose(self.x_start) and False))

    busy = False

    def scale_links(self):
        """height, width and their scales follow each other"""
        d = self.data
        base = d['original'] if d['picture'] else d['size']

        def follow(key):
            if self.busy or not self.ready:
                return
            self.busy = True
            rel = d['original'] if d['picture'] and self.w['relative'].get_active() else d['size']
            n = degrees(self.value(key)) if key[0] == 's' else number(self.value(key), '"')
            if n is not None and rel and d['size']:
                i = 0 if key in ('width', 'swidth') else 1
                size = [number(self.value('width'), '"') or 0, number(self.value('height'), '"') or 0]
                size[i] = n * rel[i] / 100 if key[0] == 's' else n
                if self.w['lock'].get_active() and d['size'][i]:
                    size[1 - i] = size[i] * self.ratio[1 - i] / self.ratio[i]
                for k, j in (('width', 0), ('height', 1)):
                    if k != key and (j == i or self.w['lock'].get_active()):
                        self.w[k].set_text(shown(size[j], '"'))
                    if 's' + k != key and rel[j]:
                        self.w['s' + k].set_text('%d%%' % round(size[j] * 100 / rel[j]))
            self.busy = False
        self.ratio = d['size'] if d['size'] and all(d['size']) else [1, 1]
        for k in ('width', 'height', 'swidth', 'sheight'):
            self.changed([k], lambda k=k: follow(k))
        self.changed(['relative'], lambda: follow('height') or follow('width'))

        def best():
            on = self.w['best'].get_active() and d['picture']
            self.on('resolution', on); self.on('#res', on)
            for k in ('width', 'height', 'swidth', 'sheight', 'lock'):
                self.on(k, not on)
            if on and d['pixels']:                          # one dot of the picture on one dot of the screen
                n = d['page_width'] / (int(self.value('resolution') or 640))
                self.busy = True
                for k, j in (('width', 0), ('height', 1)):
                    self.w[k].set_text(shown(d['pixels'][j] * n, '"')); self.w['s' + k].set_text('%d%%' % round(d['pixels'][j] * n * 100 / d['original'][j]))
                self.busy = False
        self.changed(['best', 'resolution'], best)
        self.on('resolution', False); self.on('#res', False)
        if not d['size']:
            for k in ('width', 'height', 'swidth', 'sheight', 'lock', 'left', 'top'):
                self.on(k, False)
        return base

    def press_resize(self):
        o = self.data['original']
        self.w['lock'].set_active(False); self.w['best'].set_active(False)
        self.w['width'].set_text(shown(o[0], '"')); self.w['height'].set_text(shown(o[1], '"')); self.w['lock'].set_active(True)

    def press_repic(self):
        for k in ('cleft', 'cright', 'ctop', 'cbottom'):
            self.w[k].set_text('0"')
        self.show_value('mode', 'STANDARD')
        self.w['light'].set_text('50%'); self.w['contrast'].set_text('50%')

    def right(self, v):
        c, d = v['changed'], self.data
        for keys, unit, lo, hi in ((('height', 'width'), '"', 0, 56), (('left', 'top', 'cleft', 'cright', 'ctop', 'cbottom'), '"', -56, 56), (('mleft', 'mright', 'mtop', 'mbottom'), '"', 0, 22),
                                   (('weight',), 'pt', 0, 1584), (('light', 'contrast'), '%', 0, 100), (('rotation',), DEG, -3600, 3600)):
            for k in keys:
                if k in c:
                    n = degrees(v[k]) if unit in (DEG, '%') else number(v[k], unit)
                    if n is None:
                        return self.wrong(k, 'This is not a valid number.' if unit in ('%', DEG) else 'This is not a valid measurement.')
                    if not lo <= n <= hi:
                        return self.wrong(k, 'The measurement must be between %s and %s.' % (shown(lo, unit if unit in ('"', DEG, '%') else ' pt'), shown(hi, unit if unit in ('"', DEG, '%') else ' pt')))
                    v[k] = n
        for n in ('line', 'dashed', 'begin', 'end', 'beginsize', 'endsize'):
            w = getattr(self, 'x_' + n)
            v[n] = w.v
            if w.v != self.first_[n]:
                c.append(n)
        v['fill'] = self.x_fill.fill
        if v['fill'] != self.first_fill:
            c.append('fill')
        b = self.web.get_buffer()
        v['alt'] = b.get_text(*b.get_bounds(), True)
        if v['alt'] != (self.first_alt or ''):
            c.append('alt')
        v['changed'] = [k for k in c if k not in ('sheight', 'swidth', 'relative', 'best', 'resolution', 'hfrom', 'vfrom')] + (['left', 'top'] if {'hfrom', 'vfrom'} & set(c) else [])
        if {'left', 'top'} & set(v['changed']):
            for k in ('left', 'top'):
                if isinstance(v[k], str):
                    v[k] = number(v[k], '"')
        return True


DEG = '\u00B0'


def degrees(t):
    try:
        return float(t.strip().rstrip('%' + DEG).strip())
    except ValueError:
        return None


def group7(y, t):
    """a heading with a line up to the right edge of the page"""
    return (0, '', 7, y, 384, 13, t, {})


# ---- Format Table

SIDES = ('top', 'inner_h', 'bottom', 'left', 'inner_v', 'right')


class PptTable(P):
    title, W, H = 'Format Table', 398, 282
    tabs_class, row = Pages, OKP

    def content(self):
        inch = lambda k, x, y: self.stepper(k, .1, '"', 0, 22) or spin(k, x, y, 71, 0, 0, turn='turn_' + k)
        return {'Borders': [text(7, 17, '&Style:'), area('#styles', 8, 28, 130, 100), text(7, 144, '&Color:'), area('#color', 8, 154, 130, 21), text(7, 192, '&Width:'), area('#wide', 8, 202, 130, 21),
                            text(170, 17, 'Click on diagram below or use buttons to'), text(170, 30, 'apply borders'), area('#diagram', 170, 48, 215, 190)],
                'Fill': [check('filled', 8, 21, '&Fill color:'), area('#fill', 96, 11, 130, 21), check('semi', 24, 48, 'Semi&transparent')],
                'Text Box': [text(7, 22, 'Text &alignment:'), combo('anchor', 159, 23, 143, ANCHORS[:3]), group7(50, 'Internal margin'), text(14, 75, '&Left:'), inch('mleft', 87, 75), text(182, 75, '&Top:'), inch('mtop', 255, 75),
                             text(14, 103, '&Right:'), inch('mright', 87, 103), text(182, 103, '&Bottom:'), inch('mbottom', 255, 103), check('turned', 15, 135, 'Rotat&e text within cell by 90 degrees')]}

    def area(self, key, o):
        d, n = self.data, key[1:]
        if n == 'fill':
            self.fill = FillBox(self, d['fill'], lambda: self.w['filled'].set_active(self.fill.fill and self.fill.fill['t'] != 'none'), (('Automatic', -1),))
            return self.fill
        if n == 'color':
            self.color = PptColor(self, d['line'], lambda: None, (('Automatic', -1),))
            return self.color
        if n == 'wide':
            self.wide_ = Choice(self, d['weight'], [x for x in STYLE if x[2]])
            return self.wide_
        if n == 'styles':
            self.styles = Pick(self, [(2, 2 + 16 * i, 126, 16) for i in range(6)], self.one, lambda: None, 1, 1)
            return self.styles
        if n == 'diagram':
            self.sides = dict(d['sides'])
            self.diagram = Pick(self, [(0, 30, 23, 22), (0, 75, 23, 22), (0, 120, 23, 22), (50, 165, 23, 22), (105, 165, 23, 22), (160, 165, 23, 22)], self.button, lambda: None, 1)
            self.diagram.press = self.hit
            self.diagram.connect_after('draw', self.draw_table)
            self.diagram.connect('button-press-event', self.hit)
            self.diagram.at = 0
            self.diagram.go = self.walk
            self.diagram.connect('key-press-event', lambda _w, ev: ev.keyval == Gdk.KEY_space and (self.put(SIDES[self.diagram.at]) or True))
            return self.diagram
        return super().area(key, o)

    def one(self, cr, i, x, y, w, h, on):
        if i == 0:
            fill(cr, 0, 0, 130, 100, WINDOW); edge(cr, 0, 0, 130, 100, 'sunken')
        if on:
            fill(cr, x, y, w, h, NAVY)
        c = LIT if on else BLACK
        if i == 0:
            words(self.styles, cr, 'No Border', x + 38, y + 8, color=c)
        else:
            DASHED[(0, 1, 3, 4, 7)[i - 1]][1](cr, x + 4, y, w - 8, h, c)

    def walk(self, i):
        """the arrow keys go from button to button, the space bar presses one"""
        if 0 <= i < len(SIDES):
            self.diagram.at = i
            self.diagram.queue_draw()

    def button(self, cr, i, x, y, w, h, on):
        k = SIDES[i]
        if on and self.diagram.has_focus() and self.get_focus_visible():
            dots(cr, x - 2, y - 2, w + 4, h + 4)
        fill(cr, x, y, w, h, FACE)
        edge(cr, x, y, w, h, 'sunken' if self.sides.get(k) else 'raised')
        bx, by = x + 5, y + 5
        for a in range(0, 13, 2):
            for p in ((a, 0), (a, 6), (a, 12), (0, a), (6, a), (12, a)):
                fill(cr, bx + p[0], by + p[1], 1, 1, SHADOW)
        fill(cr, *((bx, by + 6 * i, 13, 1) if i < 3 else (bx + 6 * (i - 3), by, 1, 13)), BLACK)

    def draw_table(self, _w, cr):
        x, y, w, h = 36, 22, 165, 130
        fill(cr, x, y, w, h, WINDOW)
        for i, k in enumerate(SIDES):
            b = self.sides.get(k)
            if not b:
                continue
            c = parts(b[0]) if b[0] > 0 else BLACK
            px = max(1, round(b[1]))
            if i < 3:
                fill(cr, x + 8, y + 8 + (h - 16) * i // 2 - px // 2, w - 16, px, c)
            else:
                fill(cr, x + 8 + (w - 16) * (i - 3) // 2 - px // 2, y + 8, px, h - 16, c)
        return False

    def hit(self, _w, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        i = next((i for i, (x, y, w, h) in enumerate(self.diagram.cells) if x <= ev.x < x + w and y <= ev.y < y + h), None)
        if i is None and 36 <= ev.x < 201 and 22 <= ev.y < 152:
            far = [(abs(ev.y - 30 - 57 * j), j) for j in range(3)] + [(abs(ev.x - 44 - 74.5 * j), j + 3) for j in range(3)]
            i = min(far)[1]
        if i is not None:
            self.put(SIDES[i])
        return True

    def put(self, k):
        style = self.styles.at
        new = None if style == 0 else [self.color.v if self.color.v is not None and self.color.v >= 0 else 0, self.wide_.v or 1, (0, 'solid', 'sysdot', 'dash', 'dashdot', 'longdashdotdot')[style]]
        self.sides[k] = None if self.sides.get(k) == new else new
        self.touch()
        self.diagram.queue_draw()

    def made(self):
        super().made()
        self.first_ = dict(self.data['sides'])
        self.first_fill = self.fill.fill
        self.on('turned', self.data['values'].get('turned') is not None)

    def right(self, v):
        c = v['changed']
        for k in ('mleft', 'mright', 'mtop', 'mbottom'):
            if k in c:
                n = number(v[k], '"')
                if n is None or not 0 <= n <= 22:
                    return self.wrong(k, 'This is not a valid measurement.')
                v[k] = n
        v['sides'] = {k: x for k, x in self.sides.items() if x != self.first_.get(k)}
        if v['sides']:
            c.append('sides')
        v['fill'] = self.fill.fill if self.w['filled'].get_active() else {'t': 'none'}
        if v['fill'] != self.first_fill:
            c.append('fill')
        return True
