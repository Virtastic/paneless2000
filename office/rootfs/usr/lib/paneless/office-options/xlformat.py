"""The format boxes of Excel 2000 for the parts of a chart: Format Axis, Format Data Series, Format Chart Area ... (see boxes.py and
xlboxes.py; the work is done by Office, share/extensions/paneless-office, pythonpath/paneless_xlformat.py).  Written by us, no file of Office
is used; the pages were laid out after pictures of Excel's Format Error Bars and Format Data Series and after Microsoft's descriptions."""
import math

from boxes import btn, fill_list, message, say, Gtk, Gdk, Pango, cairo, fill, edge, rgb, BLACK, FACE, SHADOW, HILIGHT, WINDOW
from pages import text, check, radio, edit, combo, spin, lst, box, area
from xlboxes import EXCEL, Colours, ColourList, XBox, colour, lines, picked, rule, sample_text

LINES = ('solid', 'dashes', 'dots', 'dashdot', 'dashdotdot')
MARKERS = (1, 0, 3, 10, 7, 8, 6, 5)                             # LibreOffice's numbers: diamond, square, triangle, x, star, circle, plus, bar
STYLES = (('Regular', False, False), ('Italic', False, True), ('Bold', True, False), ('Bold Italic', True, True))
SIZES = (8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 26, 28, 36, 48, 72)
TICKS = ((0, '&None'), (1, '&Inside'), (2, '&Outside'), (3, '&Cross'))
CATEGORIES = ('General', 'Number', 'Currency', 'Accounting', 'Date', 'Time', 'Percentage', 'Fraction', 'Scientific', 'Text', 'Special', 'Custom')
CODES = {
    'General': ['General'],
    'Date': ['M/D/YY', 'M/D', 'MM/DD/YY', 'D-MMM', 'D-MMM-YY', 'DD-MMM-YY', 'MMM-YY', 'MMMM-YY', 'MMMM D, YYYY', 'M/D/YY H:MM AM/PM', 'M/D/YY H:MM', 'M/D/YYYY', 'D-MMM-YYYY'],
    'Time': ['H:MM', 'H:MM AM/PM', 'H:MM:SS', 'H:MM:SS AM/PM', 'MM:SS.0', '[HH]:MM:SS', 'M/D/YY H:MM AM/PM', 'M/D/YY H:MM'],
    'Fraction': ['# ?/?', '# ??/??', '# ???/???', '# ?/2', '# ?/4', '# ?/8', '# ??/16', '# ?/10', '# ??/100'],
    'Text': ['@'],
    'Special': ['00000', '00000-0000', '[<=9999999]###-####;(###) ###-####', '000-00-0000'],
}
SHOWN = {'Date': 35868.5625, 'Time': .5625, 'Fraction': 1.25, 'Special': 0}
ALL = ['General', '0', '0.00', '#,##0', '#,##0.00', '#,##0_);(#,##0)', '#,##0_);[Red](#,##0)', '$#,##0_);($#,##0)', '$#,##0.00_);($#,##0.00)', '0%', '0.00%', '0.00E+00', '# ?/?', '# ??/??', 'M/D/YY', 'D-MMM-YY',
       'D-MMM', 'MMM-YY', 'H:MM AM/PM', 'H:MM:SS AM/PM', 'H:MM', 'H:MM:SS', 'M/D/YY H:MM', '@']


def thick(cr, x, y, n, style, c, w):
    for i in range(max(1, w)):
        rule(cr, x, y + i - w // 2, n, (style, c))


class Pick(ColourList):
    """a field that shows a line, a weight or a mark; its list shows them one below the other"""
    def __init__(self, items, now, paint, cb):
        super().__init__(cb)
        self.items, self.v, self.paint = items, now, paint

    def show_it(self, w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        o, q = w.get_allocation(), self.get_allocation()
        cr.reset_clip()
        cr.translate(q.x - o.x, q.y - o.y)
        W, H = q.width, q.height
        on = self.is_sensitive()
        fill(cr, 0, 0, W, H, WINDOW if on else FACE)
        edge(cr, 0, 0, W, H, 'sunken')
        self.paint(cr, self.v, 5, H // 2, W - 27, BLACK if on else SHADOW)
        x = W - 18
        fill(cr, x, 2, 16, H - 4, FACE); edge(cr, x, 2, 16, H - 4, 'raised')
        for i in range(4):
            fill(cr, x + 5 + i, H // 2 - 1 + i, 7 - 2 * i, 1, BLACK if on else SHADOW)
        return False

    def choose(self, v):
        self.v = v
        self.queue_draw()
        self.cb(v)

    def open(self, _b):
        W, high = self.get_allocated_width(), 16
        H = high * len(self.items) + 2
        pop = Gtk.Window(type=Gtk.WindowType.POPUP)
        pop.set_transient_for(self.get_toplevel())
        pop.set_attached_to(self)
        a = Gtk.DrawingArea()
        a.set_size_request(W, H)
        at = [self.items.index(self.v) if self.v in self.items else 0]

        def draw(_w, cr):
            cr.set_antialias(cairo.ANTIALIAS_NONE)
            fill(cr, 0, 0, W, H, BLACK); fill(cr, 1, 1, W - 2, H - 2, WINDOW)
            for i, v in enumerate(self.items):
                if i == at[0]:
                    fill(cr, 1, 1 + i * high, W - 2, high, (10, 36, 106))
                self.paint(cr, v, 6, 1 + i * high + high // 2, W - 12, WINDOW if i == at[0] else BLACK)
        a.connect('draw', draw)
        pop.add(a)
        _, x, y = self.get_window().get_origin()
        q = self.get_allocation()
        pop.move(x + q.x, y + q.y + q.height)

        def close(v=None):
            pop.grab_remove()
            Gdk.Display.get_default().get_default_seat().ungrab()
            pop.destroy()
            if v is not None:
                self.choose(v)

        def row(ev):
            px, py = pop.get_position()
            dx, dy = ev.x_root - px, ev.y_root - py - 1
            return int(dy) // high if 0 <= dx < W and 0 <= dy < high * len(self.items) else None

        def moved(_w, ev):
            i = row(ev)
            if i is not None and i != at[0]:
                at[0] = i
                a.queue_draw()
            return True

        def key(_w, ev):
            d = {Gdk.KEY_Up: -1, Gdk.KEY_Down: 1}.get(ev.keyval)
            if d:
                at[0] = max(0, min(len(self.items) - 1, at[0] + d))
                a.queue_draw()
            elif ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                close(self.items[at[0]])
            elif ev.keyval == Gdk.KEY_Escape:
                close()
            return True
        pop.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
        pop.connect('button-press-event', lambda _w, ev: close(self.items[row(ev)] if row(ev) is not None else None) or True)
        pop.connect('motion-notify-event', moved)
        pop.connect('key-press-event', key)
        pop.show_all()
        pop.grab_add()
        Gdk.Display.get_default().get_default_seat().grab(pop.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None)


def mark(cr, k, x, y, s, front, back):
    """a mark with its middle at x, y"""
    r = max(2, s // 2)
    cr.save()
    cr.set_antialias(cairo.ANTIALIAS_DEFAULT)
    cr.set_line_width(1)
    x, y = x + .5, y + .5
    if k in (0, 1, 3, 8):
        if k == 8:
            cr.arc(x, y, r, 0, 2 * math.pi)
        else:
            for px, py in {0: ((-r, -r), (r, -r), (r, r), (-r, r)), 1: ((0, -r), (r, 0), (0, r), (-r, 0)), 3: ((0, -r), (r, r), (-r, r))}[k]:
                cr.line_to(x + px, y + py)
            cr.close_path()
        rgb(cr, back)
        cr.fill_preserve()
        rgb(cr, front)
        cr.stroke()
    else:
        rgb(cr, front)
        for a, b, c, d in {10: ((-r, -r, r, r), (-r, r, r, -r)), 7: ((-r, -r, r, r), (-r, r, r, -r), (0, -r, 0, r)), 6: ((-r, 0, r, 0), (0, -r, 0, r)), 5: ((-r, 0, r, 0),)}[k]:
            cr.move_to(x + a, y + b); cr.line_to(x + c, y + d)
            cr.stroke()
    cr.restore()


class ChartFormat(XBox):
    W, H = 386, 300

    def __init__(self, data, xid, keys):
        self.title = data['title']
        self.quiet = True
        super().__init__(data, xid, keys)

    def before(self):
        self.v = v = self.data['v']
        self.auto = self.data['auto']
        flat = {}
        for k in ('line', 'fill', 'marker'):
            if k in v:
                flat[k + 'mode'] = v[k]['mode']
        if 'marker' in v:
            flat['msize'] = v['marker']['size']
        if 'font' in v:
            f = v['font']
            flat.update(fname=f['name'] or '', fsize='' if f['size'] is None else ('%g' % f['size']), under=f['line'], strike=bool(f['strike']))
        for k in ('turn', 'marks', 'small', 'words', 'place', 'move', 'print', 'labels', 'key', 'second', 'overlap', 'gap', 'vary', 'smooth'):
            if k in v:
                flat[k] = v[k]
        if 'number' in v:
            flat.update(code=v['number']['code'], linked=v['number']['linked'], digits=2, thousands=False)
        if 'scale' in v:
            s = v['scale']
            for k in ('min', 'max', 'major', 'minor', 'crossat'):
                if k in s:
                    flat[k] = '%.10g' % s[k]
            flat.update({k: s[k] for k in ('automin', 'automax', 'automajor', 'autominor', 'log', 'reverse', 'between') if k in s})
            flat.update(crossauto=s['cross'] in ('auto', 'start'), crossend=s['cross'] == 'end')
        for a in ('', 'x'):
            if a + 'errors' in v:
                e = v[a + 'errors']
                flat.update({a + 'how': e['how'], a + 'fixed': '%g' % e['fixed'], a + 'percent': '%g' % e['percent'], a + 'deviation': '%g' % e['deviation']})
        if 'order' in v:
            self.order = list(v['order'])
        self.old = self.data['values'] = flat

    # -- the pages
    def content(self):
        v, what, pages = self.v, self.data['what'], {}
        pages['Patterns'] = self.patterns(v, what)
        if 'second' in v:
            pages['Axis'] = [box('', 8, 8, 180, 62, 'Plot series on'), radio('second', 18, 30, '&Primary axis', False), radio('second', 18, 50, '&Secondary axis', True, same=True)]
        if 'scale' in v:
            pages['Scale'] = self.scale(v['scale'])
        if 'font' in v:
            pages['Font'] = self.font()
        if 'number' in v:
            pages['Number'] = [text(8, 14, '&Category:'), lst('#cats', 8, 24, 120, 196), box('', 140, 8, 234, 42, 'Sample'), area('#number', 150, 24, 214, 20), text(140, 66, '&Decimal places:', key='#t1'),
                               spin('digits', 230, 66, 50, 0, 30), check('thousands', 140, 90, '&Use 1000 Separator (,)'), text(140, 110, '&Type:', key='#t2'), edit('code', 140, 127, 234), lst('#codes', 140, 140, 234, 104),
                               check('linked', 8, 262, 'Linked to s&ource')]
        if 'turn' in v:
            grey = [] if what == 'axis' else [box('', 200, 8, 174, 76, 'Text alignment'), text(210, 34, '&Horizontal:', off=True), combo('', 276, 34, 88, ()), text(210, 62, '&Vertical:', off=True), combo('', 276, 62, 88, ())]
            pages['Alignment'] = [box('', 8, 8, 180, 148, 'Orientation'), area('#dial', 20, 26, 156, 92), spin('turn', 20, 138, 46, -90, 90), text(72, 138, '&Degrees', key='#deg')] + grey
        if 'place' in v:
            pages['Placement'] = [box('', 8, 8, 180, 118, 'Placement')] + [radio('place', 18, 30 + 20 * i, t, k, same=i > 0) for i, (k, t) in enumerate(
                (('BOTTOM', '&Bottom'), ('CORNER', '&Corner'), ('TOP', '&Top'), ('RIGHT', '&Right'), ('LEFT', '&Left')))]
        if 'move' in v:
            pages['Properties'] = [box('', 8, 8, 364, 78, 'Object positioning')] + [radio('move', 18, 30 + 20 * i, t, k, same=i > 0) for i, (k, t) in enumerate(
                (('both', 'Move and &size with cells'), ('move', '&Move but don\'t size with cells'), ('none', '&Don\'t move or size with cells')))] + [check('print', 8, 104, '&Print object'), check('', 8, 124, '&Locked')]
        for a, name in (('x', 'X Error Bars'), ('', 'Y Error Bars')):
            if a + 'errors' in v:
                pages[name] = [box('', 8, 8, 230, 84, 'Display'), area('#%sshow' % a, 18, 24, 210, 62), box('', 8, 100, 230, 128, 'Error amount'), radio(a + 'how', 18, 120, '&Fixed value:', 'fixed'), edit(a + 'fixed', 148, 120, 56),
                               radio(a + 'how', 18, 142, 'P&ercentage:', 'percent', same=True), edit(a + 'percent', 148, 142, 56), text(208, 142, '%'), radio(a + 'how', 18, 164, '&Standard deviation(s):', 'deviation', same=True),
                               edit(a + 'deviation', 148, 164, 56), radio(a + 'how', 18, 186, 'S&tandard error', 'error', same=True), radio(a + 'how', 18, 208, '&Custom', 'custom', same=True)]
        if 'labels' in v:
            pages['Data Labels'] = [box('', 8, 8, 180, 118, 'Data labels')] + [radio('labels', 18, 30 + 20 * i, t, k, same=i > 0) for i, (k, t) in enumerate(
                (('none', 'N&one'), ('value', 'Show &value'), ('percent', 'Show &percent'), ('label', 'Show &label'), ('both', 'Show label &and percent')))] + [check('key', 8, 144, 'Legend &key next to label')]
        if 'order' in v:
            pages['Series Order'] = [text(8, 14, 'S&eries order:'), lst('#order', 8, 24, 270, 180), btn('!up', 292, 36, 82, 'Move &Up'), btn('!down', 292, 64, 82, 'Move &Down')]
        if 'overlap' in v or 'vary' in v and self.data['what'] == 'series':
            o = [text(8, 18, '&Overlap:'), spin('overlap', 80, 18, 50, -100, 100), text(8, 44, 'Gap &width:'), spin('gap', 80, 44, 50, 0, 500)] if 'overlap' in v else []
            pages['Options'] = o + [check('vary', 150 if o else 8, 18, '&Vary colors by point')]
        self.page_names = list(pages)
        return pages

    def tab_rows(self, names):
        n = (len(names) + 1) // 2
        return [names] if len(names) < 6 else [names[:n], names[n:]]

    def patterns(self, v, what):
        name = 'Border' if 'fill' in v else 'Lines' if what == 'axis' else 'Line'
        o = [box('', 8, 6, 158, 146, name)] + [radio('linemode', 18, 26 + 18 * i, t, k, same=i > 0) for i, (k, t) in enumerate((('auto', '&Automatic'), ('none', '&None'), ('custom', '&Custom')))]
        o += [text(28, 84, '&Style:'), area('#style', 76, 73, 80, 22), text(28, 108, 'C&olor:'), area('#color', 76, 97, 80, 22), text(28, 132, '&Weight:'), area('#weight', 76, 121, 80, 22)]
        if 'smooth' in v:
            o += [check('smooth', 8, 166, 'S&moothed line')]
        if 'fill' in v:
            o += [box('', 176, 6, 198, 230, 'Area'), radio('fillmode', 186, 26, 'A&utomatic', 'auto'), radio('fillmode', 186, 44, 'Non&e', 'none', same=True), area('#ground', 202, 60, 144, 134), btn('', 202, 214, 90, 'F&ill Effects...', off=True)]
            if what == 'series':
                o += [check('', 176, 250, 'In&vert if negative')]
        if 'marker' in v:
            o += [box('', 176, 6, 198, 176, 'Marker')] + [radio('markermode', 186, 26 + 18 * i, t, k, same=i > 0) for i, (k, t) in enumerate((('auto', 'A&utomatic'), ('none', 'Non&e'), ('custom', 'Cus&tom')))]
            o += [text(196, 84, 'St&yle:'), area('#mstyle', 270, 73, 94, 22), text(196, 108, '&Foreground:'), area('#mfront', 270, 97, 94, 22), text(196, 132, '&Background:'), area('#mback', 270, 121, 94, 22),
                  text(196, 160, 'Si&ze:'), spin('msize', 270, 160, 46, 2, 72), text(322, 160, 'pts')]
        if what == 'axis':
            for i, (key, t) in enumerate((('marks', 'Major tick mark type'), ('small', 'Minor tick mark type'))):
                o += [box('', 176, 6 + 66 * i, 198, 60, t)] + [radio(key, 186 + 92 * (j // 2), 26 + 66 * i + 18 * (j % 2), n if not i else n.replace('&', ''), k, same=j > 0) for j, (k, n) in enumerate(TICKS)]
            o += [box('', 176, 138, 198, 60, 'Tick-mark labels')] + [radio('words', 186 + 82 * (j // 2), 158 + 18 * (j % 2), t, k, same=j > 0) for j, (k, t) in enumerate(
                (('none', 'None'), ('high', '&High'), ('low', '&Low'), ('next', 'Nex&t to axis')))]
        return o + [box('', 8, 182, 158, 54, 'Sample'), area('#sample', 18, 198, 138, 32)]

    def font(self):
        return [text(8, 14, '&Font:'), edit('fname', 8, 31, 160), lst('#fonts', 8, 42, 160, 84), text(178, 14, 'F&ont style:'), edit('#style2', 178, 31, 96), lst('#styles', 178, 42, 96, 84),
                text(284, 14, '&Size:'), edit('fsize', 284, 31, 88), lst('#sizes', 284, 42, 88, 84), text(8, 142, '&Underline:'), combo('under', 8, 160, 120, [(0, 'None'), (1, 'Single'), (2, 'Double')]),
                text(138, 142, '&Color:'), area('#fcolor', 138, 150, 110, 22), text(258, 142, 'B&ackground:', off=True), combo('', 258, 160, 114, ()),
                box('', 8, 180, 160, 84, 'Effects'), check('strike', 18, 202, 'Stri&kethrough'), check('', 18, 221, 'Sup&erscript'), check('', 18, 240, 'Su&bscript'),
                box('', 178, 180, 194, 60, 'Preview'), area('#preview', 188, 196, 174, 36), check('', 8, 280, 'Au&to scale')]

    def scale(self, s):
        d = self.data['axis'][0]
        me, other = ('Category (X)', 'Value (Y)') if d == 0 else ('Value (Y)', 'Category (X)') if d == 1 else ('Series (Y)', '')
        if s['words']:
            o = [text(8, 14, '%s axis scale' % me)]
            if other:
                o += [text(8, 40, '%s axis &crosses at category number:' % other), edit('crossat', 300, 40, 66)]
            o += [text(8, 66, 'Number of categories between &tick-mark labels:', off=True), edit('', 300, 66, 66), text(8, 92, 'Number of categories between tick mar&ks:', off=True), edit('', 300, 92, 66)]
            if d == 0:
                o += [check('between' if not s['fixed'] else '', 8, 124, 'Value (Y) axis crosses &between categories', on=True)]
            o += [check('reverse', 8, 144, '%s in &reverse order' % ('Categories' if d == 0 else 'Series'))]
            return o + ([check('crossend', 8, 164, 'Value (Y) axis crosses at &maximum category')] if other else [])
        o = [text(8, 14, '%s axis scale' % ('Value (X)' if d == 0 else me)), text(8, 34, 'Auto')]
        for i, (k, t) in enumerate((('min', 'Mi&nimum:'), ('max', 'Ma&ximum:'), ('major', 'M&ajor unit:'), ('minor', 'M&inor unit:'))):
            o += [check('auto' + k, 14, 54 + 24 * i, t), edit(k, 130, 54 + 24 * i, 90)]
        other = 'Value (Y)' if d == 0 else other if self.data['v']['scale'].get('cross') is not None else ''
        if other:
            o += [check('crossauto', 14, 150, ''), text(32, 150, other + ' axis'), text(32, 172, '&Crosses at:'), edit('crossat', 130, 172, 90)]
        o += [text(8, 200, 'Display &units:', off=True), combo('', 130, 200, 90, ()), check('log', 8, 226, '&Logarithmic scale'), check('reverse', 8, 246, 'Values in &reverse order')]
        return o + ([check('crossend', 8, 266, '%s axis crosses at &maximum value' % other)] if other else [])

    # -- controls of our own
    def area(self, key, o):
        v = self.v
        if key == '#style':
            return Pick(LINES, v['line']['style'], lambda cr, k, x, y, w, c: thick(cr, x, y, w, k, c, 1), lambda k: self.custom('line', 'style', k))
        if key == '#weight':
            return Pick((0, 1, 2, 3), v['line']['weight'], lambda cr, k, x, y, w, c: thick(cr, x, y, w, 'dots' if not k else 'solid', c, max(1, k)), lambda k: self.custom('line', 'weight', k))
        if key == '#mstyle':
            return Pick(MARKERS, v['marker']['style'], lambda cr, k, x, y, w, c: mark(cr, k, x + w // 2, y, 8, c, c), lambda k: self.custom('marker', 'style', k))
        if key in ('#color', '#mfront', '#mback'):
            part, name = {'#color': ('line', 'color'), '#mfront': ('marker', 'front'), '#mback': ('marker', 'back')}[key]
            w = ColourList(lambda c: self.custom(part, name, c))
            w.v = v[part][name] if v[part]['mode'] == 'custom' else None
            return w
        if key == '#fcolor':
            w = ColourList(lambda c: self.font_now('color', 0 if c is None else c))
            w.v = v['font']['color'] or None
            return w
        if key == '#ground':
            w = Colours(lambda c: self.custom('fill', 'color', c))
            w.v = v['fill']['color'] if v['fill']['mode'] != 'none' else None
            return w
        a = super().area(key, o)
        if key in ('#show', '#xshow', '#dial'):
            e = Gtk.EventBox()
            e.set_visible_window(False)
            e.add(a)
            e.connect('button-press-event', lambda _w, ev: getattr(self, 'hit_' + key[1:])(ev.x, ev.y) or True)
            if key == '#dial':
                e.add_events(Gdk.EventMask.BUTTON1_MOTION_MASK)
                e.connect('motion-notify-event', lambda _w, ev: self.hit_dial(ev.x, ev.y) or True)
            return e
        return a

    def custom(self, part, name, x):
        """a style, a colour ... was chosen: the part is Custom now"""
        self.v[part][name], self.v[part]['mode'] = x, 'custom'
        self.w['#ground'].queue_draw() if part == 'fill' else None
        mode = self.w[part + 'mode']
        self.quiet = True
        if part == 'fill':
            for _k, b in mode:                                  # neither Automatic nor None
                self.no_radio(b)
        else:
            next(b for k, b in mode if k == 'custom').set_active(True)
        self.quiet = False
        self.queue_draw()

    def no_radio(self, b):
        if not hasattr(self, 'hidden'):
            self.hidden = Gtk.RadioButton.new_from_widget(b)
        self.hidden.set_active(True)

    def font_now(self, k, x):
        self.v['font'][k] = x
        self.queue_draw()

    # -- life
    def made(self):
        v = self.v
        self.quiet = False
        for part in ('line', 'fill', 'marker'):
            if part in v:
                if part == 'fill' and v['fill']['mode'] == 'custom':
                    self.no_radio(self.w['fillmode'][0][1])
                self.changed([part + 'mode'], lambda p=part: self.mode(p))
        if 'marker' in v:
            self.changed(['msize'], lambda: self.quiet or self.sized())
        if 'font' in v:
            self.make_font(v['font'])
        if 'number' in v:
            self.make_number(v['number'])
        if 'scale' in v:
            for k in ('min', 'max', 'major', 'minor'):
                if k in self.old:
                    self.w[k].connect('changed', lambda *_, k=k: self.typed('auto' + k))
            if 'crossat' in self.w and 'crossauto' in self.w:
                self.w['crossat'].connect('changed', lambda *_: self.typed('crossauto'))
        if 'turn' in v:
            self.w['turn'].connect('changed', lambda *_: self.queue_draw())
            self.w['#deg'].set_mnemonic_widget(self.w['turn'])
        if 'second' in v and v['alone']:
            self.on('second', False)                            # the last series must stay on the first axis
        for a in ('', 'x'):
            if a + 'errors' in v:
                if v[a + 'errors']['how'] != 'custom':
                    next(b for k, b in self.w[a + 'how'] if k == 'custom').set_sensitive(False)
                for k in ('fixed', 'percent', 'deviation'):
                    self.w[a + k].connect('changed', lambda *_, a=a, k=k: self.amount(a, k))
                self.changed([a + 'how'], lambda a=a: self.amount(a))
        if self.data.get('page') in (self.page_names if self.tabs else ()):
            self.get_child().show_all()
            self.tabs.choose(self.data['page'])
        if 'order' in v:
            self.put_order(v['mine'])
            self.w['#order'].get_selection().connect('changed', lambda *_: self.arrows())
        if 'labels' in v:
            self.changed(['labels'], lambda: self.on('key', self.value('labels') != 'none'))
            self.on('key', self.value('labels') != 'none')
        for k in ('strike', 'linked', 'thousands'):
            if k in self.old:
                self.changed([k], self.queue_draw)

    def mode(self, part):
        if self.quiet:
            return
        m = self.value(part + 'mode')
        if m:
            self.v[part]['mode'] = m
            if part == 'fill':
                self.w['#ground'].v = self.auto['fill'] if m == 'auto' else None
            for k in {'line': ('#color',), 'marker': ('#mfront', '#mback')}.get(part, ()):
                if m == 'auto':
                    self.w[k].v = None
        self.queue_draw()

    def sized(self):
        t = self.w['msize'].get_text()
        if t.isdigit():
            self.custom('marker', 'size', int(t))

    def typed(self, auto):
        if self.ready and self.w[auto].get_active():
            self.w[auto].set_active(False)

    # -- Patterns: the sample
    def line_now(self, part='line'):
        l = self.v['line']
        return ('solid', self.auto['line'], 1 if self.data['pen'] else 0) if l['mode'] == 'auto' else (l['style'], self.auto['line'] if l['color'] is None else l['color'], l['weight'])

    def draw_sample(self, w, cr):
        W, H = 138, 32
        l = self.v['line']
        style, c, weight = self.line_now()
        ink = lambda x: colour(x) if x else BLACK               # black is the colour of text: white in High Contrast Black
        if 'fill' in self.v:
            f = self.v['fill']
            if f['mode'] != 'none':
                fill(cr, 4, 4, W - 8, H - 8, colour(self.auto['fill'] if f['mode'] == 'auto' else f['color']))
            if l['mode'] != 'none':
                n = max(1, weight)
                for i in range(n):
                    rule(cr, 4, 4 + i, W - 8, (style, colour(c))); rule(cr, 4, H - 5 - i, W - 8, (style, colour(c)))
                    rule(cr, 4 + i, 4, H - 8, (style, colour(c)), True); rule(cr, W - 5 - i, 4, H - 8, (style, colour(c)), True)
            return
        if l['mode'] != 'none':
            thick(cr, 6, H // 2, W - 12, style, ink(c), max(1, weight))
        if 'marker' in self.v and self.v['marker']['mode'] != 'none':
            m = self.v['marker']
            auto = m['mode'] == 'auto'
            pick = lambda k: ink(self.auto['line'] if auto or m[k] is None else m[k])
            mark(cr, m['style'], W // 2, H // 2, round((5 if auto else m['size']) * 4 / 3), pick('front'), pick('back'))

    # -- Font
    def make_font(self, f):
        names = sorted({x.get_name() for x in self.create_pango_context().list_families()}, key=str.lower)
        fill_list(self.w['#fonts'], names)
        fill_list(self.w['#styles'], [x[0] for x in STYLES])
        fill_list(self.w['#sizes'], [str(x) for x in SIZES])
        self.names = names
        e = self.w['#style2']
        e.set_editable(False)
        e.set_activates_default(True)
        at = {'#fonts': next((i for i, n in enumerate(names) if n == f['name']), None), '#sizes': SIZES.index(f['size']) if f['size'] in SIZES else None,
              '#styles': next((i for i, x in enumerate(STYLES) if f['bold'] is not None and f['italic'] is not None and x[1:] == (bool(f['bold']), bool(f['italic']))), None)}
        for k, i in at.items():
            tv = self.w[k]
            if i is None:
                tv.get_selection().unselect_all()
            else:
                tv.set_cursor(Gtk.TreePath(i))
                tv.scroll_to_cell(Gtk.TreePath(i), None, True, .3, 0)
        e.set_text(STYLES[at['#styles']][0] if at['#styles'] is not None else '')

        def chosen(key, field, give):
            def cb(sel):
                i = picked(self.w[key])
                if i >= 0 and not self.quiet:
                    give(i)
                    self.queue_draw()
            self.w[key].get_selection().connect('changed', cb)
        chosen('#fonts', 'fname', lambda i: (self.w['fname'].set_text(names[i])))
        chosen('#sizes', 'fsize', lambda i: self.w['fsize'].set_text(str(SIZES[i])))

        def style(i):
            e.set_text(STYLES[i][0])
            f['bold'], f['italic'] = STYLES[i][1:]
        chosen('#styles', '#style2', style)
        self.changed(['fname', 'fsize', 'under'], self.queue_draw)
        for field, key in (('fname', '#fonts'), ('#style2', '#styles'), ('fsize', '#sizes')):
            self.w[key].set_can_focus(False)                    # field and list are one control
            self.w[key].get_parent().set_can_focus(False)
            self.w[field].connect('key-press-event', self.along, key)

    def along(self, e, ev, key):
        """Up and Down in the field: the line before and the next one; a letter in the field of the styles: the next that begins with it"""
        tv = self.w[key]
        n, now = len(tv.get_model()), picked(tv)
        i = now - 1 if ev.keyval == Gdk.KEY_Up else now + 1 if ev.keyval == Gdk.KEY_Down else None
        c = chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower()
        if i is None and key == '#styles' and c.isalpha() and not ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            i = next((j % 4 for j in range(now + 1, now + 5) if STYLES[j % 4][0].lower().startswith(c)), None)
        if i is None:
            return False
        path = Gtk.TreePath(max(0, min(n - 1, i)))
        tv.get_selection().select_path(path)
        tv.scroll_to_cell(path, None, False, 0, 0)
        e.select_region(0, -1)
        return True

    def font_values(self):
        f = dict(self.v['font'])
        t = self.w['fname'].get_text().strip()
        f['name'] = next((n for n in self.names if n.lower() == t.lower()), t) or None
        try:
            f['size'] = float(self.w['fsize'].get_text()) if self.w['fsize'].get_text().strip() else None
        except ValueError:
            f['size'] = -1
        f['line'] = self.value('under')
        s = bool(self.value('strike'))
        f['strike'] = f['strike'] if s == bool(f['strike']) else s
        return f

    def draw_preview(self, w, cr):
        f = self.font_values()
        cr.save()
        fill(cr, 0, 0, 174, 36, WINDOW)
        cr.rectangle(2, 2, 170, 32)
        cr.clip()
        d = Pango.FontDescription()
        d.set_family(f['name'] or 'Arial')
        d.set_absolute_size(max(4, min(60, (f['size'] or 10) * 4 / 3)) * Pango.SCALE)
        was = w.create_pango_layout
        lay_ = lambda t: (lambda l: (l.set_font_description(d), l)[1])(was(t))
        fake = type('W', (), {'create_pango_layout': staticmethod(lay_)})
        sample_text(fake, cr, dict(f, ground=None, color=f['color'] or None), 174, 36)
        cr.restore()
        edge(cr, 0, 0, 174, 36, 'sunken')

    # -- Number
    def category_of(self, code):
        for k, codes in CODES.items():
            if code.upper() in [x.upper() for x in codes]:
                return k
        import re
        if re.fullmatch(r'(#,##)?0(\.0+)?', code):
            return 'Number'
        if re.fullmatch(r'\$#,##0(\.0+)?', code):
            return 'Currency'
        if re.fullmatch(r'0(\.0+)?%', code):
            return 'Percentage'
        if re.fullmatch(r'0(\.0+)?E\+00', code):
            return 'Scientific'
        return 'Accounting' if code.startswith('_(') else 'Custom'

    def make_number(self, n):
        c = self.category_of(n['code'])
        fill_list(self.w['#cats'], CATEGORIES, CATEGORIES.index(c))
        if '.' in n['code'] and c in ('Number', 'Currency', 'Percentage', 'Scientific', 'Accounting'):
            t = n['code'].partition(';')[0].partition('.')[2]
            self.w['digits'].set_text(str(len(t) - len(t.lstrip('0'))))
        elif c not in ('General', 'Custom'):
            self.w['digits'].set_text('0')
        self.w['thousands'].set_active('#,##0' in n['code'])
        self.code, self.sample = n['code'], ''
        self.w['#cats'].connect('key-press-event', self.letter)
        self.w['#cats'].get_selection().connect('changed', lambda *_: self.category(True))
        self.w['#codes'].get_selection().connect('changed', lambda *_: self.coded())
        self.changed(['digits', 'thousands'], lambda: self.quiet or self.built())
        self.w['code'].connect('changed', lambda *_: self.quiet or self.number_now(self.w['code'].get_text()))
        for k in ('digits', 'digits.arrows', 'thousands', 'code', '#t1', '#t2'):
            if k in self.w:
                self.w[k].set_no_show_all(True)
        self.w['#codes'].get_parent().set_no_show_all(True)
        self.category(False)

    def letter(self, tv, ev):
        """a letter in the list of categories: the next one that begins with it"""
        c = chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower()
        if not c.isalpha() or ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        n, now = len(CATEGORIES), picked(tv)
        i = next((j % n for j in range(now + 1, now + 1 + n) if CATEGORIES[j % n].lower().startswith(c)), None)
        if i is not None:
            tv.set_cursor(Gtk.TreePath(i))
        return True

    def category(self, new):
        c = CATEGORIES[max(0, picked(self.w['#cats']))]
        places, codes = c in ('Number', 'Currency', 'Accounting', 'Percentage', 'Scientific'), c in ('Date', 'Time', 'Fraction', 'Special', 'Custom')
        for k, on in (('digits', places), ('digits.arrows', places), ('#t1', places), ('thousands', c == 'Number'), ('code', c == 'Custom'), ('#t2', codes)):
            if k in self.w:
                self.w[k].show() if on else self.w[k].hide()
        p = self.w['#codes'].get_parent()
        self.w['#codes'].show()
        p.show() if codes else p.hide()
        self.quiet = True
        if codes:
            self.list = ALL if c == 'Custom' else CODES[c]
            now = next((i for i, x in enumerate(self.list) if x.upper() == self.code.upper()), None)
            fill_list(self.w['#codes'], self.list, now or 0)
            if c == 'Custom':
                self.w['code'].set_text(self.code)
                if now is None:
                    self.w['#codes'].get_selection().unselect_all()
        self.quiet = False
        if new:
            if codes and c != 'Custom':
                self.coded()
            elif not codes:
                self.built()
        else:
            self.number_now(self.code, False)

    def coded(self):
        i = picked(self.w['#codes'])
        if self.quiet or i < 0:
            return
        if CATEGORIES[max(0, picked(self.w['#cats']))] == 'Custom':
            self.w['code'].set_text(self.list[i])
        else:
            self.number_now(self.list[i])

    def built(self):
        c, t = CATEGORIES[max(0, picked(self.w['#cats']))], self.w['digits'].get_text()
        tail = '.' + '0' * min(30, int(t)) if t.isdigit() and int(t) else ''
        self.number_now({'General': 'General', 'Text': '@', 'Number': ('#,##0' if self.w['thousands'].get_active() else '0') + tail, 'Currency': '$#,##0' + tail, 'Percentage': '0' + tail + '%', 'Scientific': '0' + tail + 'E+00',
                         'Accounting': '_($* #,##0' + tail + '_);_($* (#,##0' + tail + ');_($* "-"_);_(@_)'}.get(c, self.code))

    def number_now(self, code, mine=True):
        self.code = code
        if mine and self.w['linked'].get_active():
            self.w['linked'].set_active(False)
        v = self.v.get('scale') or {}
        say({'ask': {'format': code, 'value': v.get('max', 1234.5) if not v.get('words') else 1}})

    def answer(self, m):
        self.sample = m.get('sample', '')
        self.queue_draw()

    def draw_number(self, w, cr):
        lines(w, cr, self.sample, 2, 3)

    # -- Alignment
    def turn(self):
        try:
            return max(-90, min(90, int(self.w['turn'].get_text())))
        except ValueError:
            return 0

    def draw_dial(self, w, cr):
        fill(cr, 0, 0, 156, 92, WINDOW); edge(cr, 0, 0, 156, 92, 'sunken')
        cr.set_antialias(cairo.ANTIALIAS_DEFAULT)
        now, x, y, r = self.turn(), 30, 46, 38
        for a in range(-90, 91, 15):
            px, py = x + r * math.cos(math.radians(a)), y - r * math.sin(math.radians(a))
            big = a % 45 == 0
            fill(cr, round(px) - (1 if big else 0), round(py) - (1 if big else 0), 3 if big else 1, 3 if big else 1, (255, 0, 0) if a == now else BLACK)
        cr.save()
        cr.translate(x, y)
        cr.rotate(-math.radians(now))
        lay = w.create_pango_layout('Text')
        tw, th = lay.get_pixel_size()
        rgb(cr, BLACK)
        cr.move_to(0, -th // 2)
        from boxes import PangoCairo
        PangoCairo.show_layout(cr, lay)
        cr.set_line_width(1)
        cr.move_to(tw + 3, 0); cr.line_to(r - 4, 0)
        cr.stroke()
        cr.restore()

    def hit_dial(self, x, y):
        a = math.degrees(math.atan2(46 - y, max(0, x - 30)))
        self.w['turn'].set_text(str(int(round(a / 15) * 15)))

    # -- Y Error Bars
    SHOWS = ('both', 'plus', 'minus', 'none')

    def draw_xshow(self, w, cr):
        self.draw_show(w, cr, 'x')

    def draw_show(self, w, cr, a=''):
        for i, k in enumerate(self.SHOWS):
            x, on = 6 + 52 * i, self.v[a + 'errors']['show'] == k
            fill(cr, x, 0, 38, 40, BLACK if on else WINDOW); edge(cr, x, 0, 38, 40, 'sunken')
            c = WINDOW if on else BLACK
            fill(cr, x + 17, 18, 4, 4, c)
            if k in ('both', 'plus'):
                fill(cr, *((x + 21, 19, 11, 1) if a else (x + 18, 7, 1, 12)), c); fill(cr, *((x + 31, 15, 1, 10) if a else (x + 14, 7, 10, 1)), c)
            if k in ('both', 'minus'):
                fill(cr, *((x + 6, 19, 11, 1) if a else (x + 18, 21, 1, 12)), c); fill(cr, *((x + 6, 15, 1, 10) if a else (x + 14, 32, 10, 1)), c)
            t = k.capitalize()
            lines(w, cr, t, x + 19 - w.create_pango_layout(t).get_pixel_size()[0] // 2, 44)

    def hit_xshow(self, x, y):
        self.hit_show(x, y, 'x')

    def hit_show(self, x, _y, a=''):
        self.v[a + 'errors']['show'] = self.SHOWS[max(0, min(3, int(x - 1) // 52))]
        self.queue_draw()

    def amount(self, a, key=None):
        """an amount: its kind is chosen, and bars are shown"""
        if key:
            next(b for k, b in self.w[a + 'how'] if k == key).set_active(True)
        if self.v[a + 'errors']['show'] == 'none':
            self.v[a + 'errors']['show'] = 'both'
        self.queue_draw()

    # -- Series Order
    def put_order(self, mine):
        fill_list(self.w['#order'], [self.v['names'][i] for i in self.order], self.order.index(mine))
        self.arrows()

    def arrows(self):
        i = picked(self.w['#order'])
        self.w['!up'].set_sensitive(i > 0)
        self.w['!down'].set_sensitive(0 <= i < len(self.order) - 1)

    def step(self, d):
        i = picked(self.w['#order'])
        o = self.order
        o[i], o[i + d] = o[i + d], o[i]
        self.put_order(o[i + d])

    def press_up(self):
        self.step(-1)

    def press_down(self):
        self.step(1)

    # -- OK
    def on_ok(self):
        v = dict(self.v)
        flat = self.collect()
        for key in ('msize', 'turn', 'overlap', 'gap'):
            if key in flat and not self.number(key, flat):
                return
        if 'font' in v:
            v['font'] = f = self.font_values()
            if f['size'] is not None and not 1 <= f['size'] <= 409:
                self.wrong('fsize', 'Font size must be between 1 and 409 points.')
                return
        for k in ('marks', 'small', 'words', 'place', 'move', 'print', 'labels', 'key', 'second', 'vary', 'smooth'):
            if k in v and flat.get(k) is not None:
                v[k] = flat[k]
        for k in ('turn', 'overlap', 'gap'):
            if k in v:
                v[k] = int(flat[k])
        if 'number' in v:
            v['number'] = {'code': self.code, 'linked': bool(flat['linked'])}
        if 'order' in v:
            v['order'] = self.order
        if 'scale' in v:
            v['scale'] = s = dict(v['scale'])
            if not self.read_scale(s, flat):
                return
        for a in ('', 'x'):
            if a + 'errors' in v:
                e = v[a + 'errors'] = dict(v[a + 'errors'], how=flat[a + 'how'])
                for k in ('fixed', 'percent', 'deviation'):
                    x = number_of(flat[a + k])
                    if x is None or x < 0:
                        self.wrong(a + k, 'The number is not valid.')
                        return
                    e[k] = x
        say({'try': v})

    press_ok = on_ok

    def read_scale(self, s, flat):
        for k in ('min', 'max', 'major', 'minor', 'crossat'):
            if k in s and k in flat:
                x = number_of(flat[k])
                if x is None:
                    self.wrong(k, 'The number is not valid.')
                    return False
                if flat[k] != self.old[k]:                      # what was not touched keeps all its digits
                    s[k] = x
        for k in ('automin', 'automax', 'automajor', 'autominor', 'log', 'reverse', 'between'):
            if k in s and k in flat:
                s[k] = bool(flat[k])
        if not s['words']:
            if not s['automin'] and not s['automax'] and s['min'] >= s['max']:
                self.wrong('max', 'The maximum must be greater than the minimum.')
                return False
            if not s['automajor'] and s['major'] <= 0 or not s['autominor'] and s['minor'] <= 0:
                self.wrong('major' if s['major'] <= 0 else 'minor', 'The unit must be greater than zero.')
                return False
            if s['log'] and not s['automin'] and s['min'] <= 0:
                self.wrong('min', 'Negative or zero values cannot be plotted correctly on log charts.')
                return False
        if s['cross'] is not None:
            was = s['cross']
            if s['words']:
                s['cross'] = 'end' if flat['crossend'] else 'value' if s['crossat'] != 1 else 'auto' if was != 'start' else 'start'
            else:
                s['cross'] = 'end' if flat['crossend'] else ('start' if was == 'start' else 'auto') if flat['crossauto'] else 'value'
        return True


def number_of(t):
    try:
        x = float(t.replace(',', ''))
        return x if math.isfinite(x) else None
    except ValueError:
        return None


BOXES = {'Excel.ChartFormat': ChartFormat}
