"""Three boxes of Excel 2000's Chart menu: Add Data, Add Trendline, 3-D View (see boxes.py and xlboxes.py; the work is done by Office,
share/extensions/paneless-office, pythonpath/paneless_xladd.py).  Written by us after Microsoft's descriptions, no file of Office is used."""
import math

from boxes import btn, fill_list, say, Gtk, Gdk, cairo, fill, edge, rgb, BLACK, SHADOW, HILIGHT, WINDOW
from pages import text, check, radio, edit, spin, lst, box, area
from xlboxes import XBox, picked, ref
from xlformat import number_of


class AddData(XBox):
    title, W, H, start = 'Add Data', 330, 126, 'range'

    def content(self):
        return [text(8, 14, 'Select the new data you wish to add to the chart.'), text(8, 36, 'Include the cells containing row or column labels if you'), text(8, 50, 'want those labels to appear on the chart.'),
                text(8, 82, '&Range:')] + ref('range', 60, 82, 262, how='full') + [btn('!ok', 166, 112, 75, 'OK'), btn('!cancel', 247, 112, 75, 'Cancel')]


# ---- Add Trendline

KINDS = (('linear', '&Linear'), ('log', 'Lo&garithmic'), ('poly', '&Polynomial'), ('power', 'Po&wer'), ('exp', 'E&xponential'), ('average', '&Moving Average'))
DOTS = {'linear': (30, 24, 26, 17, 19, 10, 8), 'log': (34, 22, 19, 13, 14, 9, 11), 'poly': (26, 12, 14, 24, 30, 20, 8), 'power': (33, 32, 25, 24, 15, 13, 5), 'exp': (34, 31, 32, 26, 25, 15, 5), 'average': (30, 14, 28, 10, 24, 8, 18)}


def curve(k, x):
    """0..1 to 0..1"""
    return {'linear': x, 'log': math.log(1 + 12 * x) / math.log(13), 'poly': .5 + .45 * math.sin(6 * x - .6) * (.4 + .6 * x), 'power': x ** 1.7, 'exp': (math.exp(2.6 * x) - 1) / (math.exp(2.6) - 1)}[k]


class Kind(Gtk.DrawingArea):
    """one picture of a trend; the chosen one is dark"""
    def __init__(self, win, k):
        super().__init__()
        self.win, self.k = win, k
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', lambda *_: self.win.choose(self.k) or True)
        self.connect('mnemonic-activate', lambda *_: self.win.choose(self.k) or True)
        self.connect('key-press-event', self.key)
        for s in ('focus-in-event', 'focus-out-event'):
            self.connect(s, lambda *_: self.queue_draw())

    def key(self, _w, ev):
        d = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -3, Gdk.KEY_Down: 3}.get(ev.keyval)
        if d is None:
            return False
        names = [k for k, _t in KINDS]
        i = names.index(self.k) + d
        while 0 <= i < 6 and names[i] in self.win.data['grey']:
            i += d
        if 0 <= i < 6:
            self.win.choose(names[i])
        return True

    def draw(self, _w, cr):
        on, grey = self.win.v['kind'] == self.k, self.k in self.win.data['grey']
        ground, ink = (BLACK, WINDOW) if on else (WINDOW, BLACK)
        cr.push_group()
        fill(cr, 0, 0, 62, 46, ground); edge(cr, 0, 0, 62, 46, 'sunken')
        for i, y in enumerate(DOTS[self.k]):
            fill(cr, 8 + 7 * i, y + 4, 2, 2, ink)
        cr.set_antialias(cairo.ANTIALIAS_NONE); rgb(cr, ink); cr.set_line_width(1)
        if self.k == 'average':
            d = DOTS['average']
            for i in range(1, 7):
                (cr.line_to if i > 1 else cr.move_to)(9.5 + 7 * i, (d[i] + d[i - 1]) / 2 + 5.5)
        else:
            for x in range(47):
                (cr.line_to if x else cr.move_to)(8.5 + x, 38.5 - 30 * curve(self.k, x / 46))
        cr.stroke()
        if on and self.has_focus() and self.win.get_focus_visible():
            rgb(cr, HILIGHT); cr.set_dash([1, 1]); cr.rectangle(4.5, 4.5, 53, 37); cr.stroke(); cr.set_dash([])
        cr.pop_group_to_source()
        cr.paint_with_alpha(.35 if grey else 1)


class AddTrendline(XBox):
    title, W, H = 'Add Trendline', 340, 256

    def before(self):
        self.v = {'kind': 'linear', 'series': self.data['at']}

    def content(self):
        o = [box('', 8, 6, 324, 156, 'Trend/Regression type')]
        for i, (k, t) in enumerate(KINDS):
            x, y = 20 + 104 * (i % 3), 24 + 68 * (i // 3)
            o += [area('#k_' + k, x, y, 62, 46), text(x, y + 54, t, key='#t_' + k)]
        o += [text(292, 36, 'O&rder:', key='#order'), spin('order', 292, 54, 34, 2, 6), text(292, 104, 'P&eriod:', key='#period'), spin('period', 292, 122, 34, 2, max(2, self.data['points'] - 1)),
              text(8, 176, 'Based on &series:'), lst('#series', 8, 186, 324, 66)]
        b = [box('', 8, 6, 324, 74, 'Trendline name'), radio('own', 18, 28, '&Automatic:', False), text(120, 28, '', 200, key='#auto'), radio('own', 18, 54, '&Custom:', True, same=True), edit('name', 120, 54, 200),
             box('', 8, 90, 200, 74, 'Forecast'), text(18, 112, '&Forward:'), edit('forward', 88, 112, 46), text(142, 112, 'Periods'), text(18, 140, '&Backward:'), edit('backward', 88, 140, 46), text(142, 140, 'Periods'),
             check('force', 8, 182, 'Set &intercept ='), edit('intercept', 120, 182, 60), check('equation', 8, 206, 'Display &equation on chart'), check('square', 8, 228, 'Display &R-squared value on chart')]
        return {'Type': o, 'Options': b}

    def area(self, key, o):
        return Kind(self, key[3:]) if key.startswith('#k_') else super().area(key, o)

    def made(self):
        fill_list(self.w['#series'], self.data['series'], self.v['series'])
        self.w['#series'].get_selection().connect('changed', lambda *_: self.names())
        for k, _t in KINDS:
            self.w['#t_' + k].set_mnemonic_widget(self.w['#k_' + k])
            if k in self.data['grey']:
                self.w['#t_' + k].set_sensitive(False)
        self.w['name'].connect('changed', lambda *_: self.ready and self.tick('own'))
        self.w['intercept'].connect('changed', lambda *_: self.ready and self.w['force'].set_active(True))
        self.choose('linear', False)

    def tick(self, key):
        next(b for v, b in self.w[key] if v).set_active(True)

    def choose(self, k, focus=True):
        if k in self.data['grey']:
            return
        self.v['kind'] = k
        for x, _t in KINDS:
            self.w['#k_' + x].set_can_focus(x == k)
            self.w['#k_' + x].queue_draw()
        if focus:
            self.w['#k_' + k].grab_focus()
        for key, on in (('order', k == 'poly'), ('#order', k == 'poly'), ('period', k == 'average'), ('#period', k == 'average'), ('forward', k != 'average'), ('backward', k != 'average'),
                        ('force', k in ('linear', 'poly', 'exp')), ('intercept', k in ('linear', 'poly', 'exp')), ('equation', k != 'average'), ('square', k != 'average')):
            self.on(key, on) if not key.startswith('#') else self.w[key].set_sensitive(on)
        self.names()

    def names(self):
        i, k = max(0, picked(self.w['#series'])), self.v['kind']
        t = {'linear': 'Linear', 'log': 'Log.', 'poly': 'Poly.', 'power': 'Power', 'exp': 'Expon.', 'average': '%s per. Mov. Avg.' % (self.w['period'].get_text() or 2)}[k]
        self.w['#auto'].set_text('%s (%s)' % (t, self.data['series'][i]))

    def good(self, v):
        v.update(kind=self.v['kind'], auto=self.w['#auto'].get_text(), series=max(0, picked(self.w['#series'])))
        for k in ('order', 'period'):
            x, lo, hi = number_of(str(v[k])), self.info[k]['lo'], self.info[k]['hi']
            if self.w[k].get_sensitive() and (x is None or not lo <= x <= hi):
                self.tabs.choose('Type')
                self.wrong(k, 'Number must be between %d and %d.' % (lo, hi))
                return False
            v[k] = int(x or lo)
        for k in ('forward', 'backward', 'intercept'):
            x = number_of(v[k] or '0')
            if x is None or x < 0 and k != 'intercept':
                self.tabs.choose('Options')
                self.wrong(k, 'The number is not valid.')
                return False
            v[k] = x
        return True


# ---- 3-D View

class Turner(Gtk.Button):
    """an arrow that turns the chart"""
    def __init__(self, how, press):
        super().__init__()
        self.how = how
        self.get_style_context().add_class('paneless-cpl2-sized')
        self.connect('clicked', lambda *_: press())
        self.connect_after('draw', self.sign)

    def sign(self, w, cr):
        x, y, s = w.get_allocated_width() // 2, w.get_allocated_height() // 2, self.how
        for d, c in ((0, BLACK),) if w.get_sensitive() else ((1, HILIGHT), (0, SHADOW)):
            for i in range(6):
                n = 2 * i + 1
                if s in ('up', 'down'):
                    fill(cr, d + x - i, d + y - 3 + (i if s == 'up' else 5 - i), n, 1, c)
                else:
                    fill(cr, d + x - 3 + (i if s == 'left' else 5 - i), d + y - i, 1, n, c)


class View3D(XBox):
    title, W, H = '3-D View', 368, 252

    def content(self):
        o = [text(8, 14, '&Elevation:'), edit('elevation', 8, 32, 50), area('#up', 18, 52, 30, 26), area('#down', 18, 84, 30, 26), area('#see', 76, 8, 176, 150), check('', 262, 100, 'Auto &scaling', on=True),
             check('right', 262, 124, 'Right angle a&xes'), text(76, 178, '&Rotation:'), edit('rotation', 130, 178, 44), area('#left', 182, 164, 30, 26), area('#rightturn', 218, 164, 30, 26),
             text(262, 14, '&Perspective:', key='#p'), edit('perspective', 262, 32, 44), area('#more', 262, 48, 30, 26), area('#less', 298, 48, 30, 26), text(76, 208, 'Heigh&t:', off=True), edit('', 130, 208, 44), text(182, 208, '% of base', off=True)]
        return o + [btn('!default', 8, 238, 75, '&Default'), btn('!ok', 124, 238, 75, 'OK'), btn('!cancel', 205, 238, 75, 'Close'), btn('!apply', 286, 238, 75, '&Apply')]

    def area(self, key, o):
        for k, how, field, d in (('#up', 'up', 'elevation', 5), ('#down', 'down', 'elevation', -5), ('#left', 'left', 'rotation', 10), ('#rightturn', 'right', 'rotation', -10), ('#more', 'up', 'perspective', 5), ('#less', 'down', 'perspective', -5)):
            if k == key:
                return Turner(how, lambda f=field, d=d: self.turn(f, d))
        return super().area(key, o)

    LIMITS = {'elevation': (-90, 90, 'Elevation'), 'rotation': (0, 360, 'Rotation'), 'perspective': (0, 100, 'Perspective')}

    def made(self):
        for k in self.LIMITS:
            self.w[k].connect('changed', lambda *_: self.queue_draw())
        self.changed(['right'], self.links)
        self.links()

    def links(self):
        on = not self.value('right')
        for k in ('#p', 'perspective', '#more', '#less'):
            self.w[k].set_sensitive(on)
        self.queue_draw()

    def turn(self, k, d):
        lo, hi, _n = self.LIMITS[k]
        x = int(number_of(self.w[k].get_text()) or 0) + d
        self.w[k].set_text(str(x % 360 if k == 'rotation' else max(lo, min(hi, x))))

    def draw_see(self, _w, cr):
        """the box of the chart as it will stand"""
        fill(cr, 0, 0, 176, 150, WINDOW); edge(cr, 0, 0, 176, 150, 'sunken')
        e, r, p = (math.radians(number_of(self.w['elevation'].get_text()) or 0), math.radians(number_of(self.w['rotation'].get_text()) or 0), (number_of(self.w['perspective'].get_text()) or 0) / 100)
        if self.value('right'):
            def at(x, y, z):
                return 88 + 44 * x + 34 * z * math.sin(r), 75 - 34 * y - 34 * z * math.sin(e)
        else:
            def at(x, y, z):
                x, z = x * math.cos(r) + z * math.sin(r), z * math.cos(r) - x * math.sin(r)
                y, z = y * math.cos(e) + z * math.sin(e), z * math.cos(e) - y * math.sin(e)
                s = 40 / (1 + .35 * p * z)
                return 88 + s * x, 75 - s * y
        cr.set_antialias(cairo.ANTIALIAS_NONE); rgb(cr, BLACK); cr.set_line_width(1)

        def line(a, b):
            cr.move_to(*(int(v) + .5 for v in at(*a))); cr.line_to(*(int(v) + .5 for v in at(*b))); cr.stroke()
        for a, b in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            line((a[0], -1, a[1]), (b[0], -1, b[1])); line((a[0], 1, a[1]), (b[0], 1, b[1])); line((a[0], -1, a[1]), (a[0], 1, a[1]))
        for i in (-.5, 0, .5):                                  # the walls behind
            line((-1, i, 1), (1, i, 1)); line((-1, i, -1), (-1, i, 1))

    def good(self, v):
        for k, (lo, hi, name) in self.LIMITS.items():
            x = number_of(v[k])
            if x is None or not lo <= x <= hi:
                self.wrong(k, '%s must be between %d and %d.' % (name, lo, hi))
                return False
            v[k] = x
        return True

    def press_default(self):
        for k, x in (('elevation', '15'), ('rotation', '20'), ('perspective', '30')):
            self.w[k].set_text(x)
        self.w['right'].set_active(self.data['right'])

    def press_apply(self):
        v = self.collect()
        if self.good(v):
            say({'ask': v})


BOXES = {'Excel.' + c.__name__: c for c in (AddData, AddTrendline, View3D)}
