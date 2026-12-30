"""Excel 2000's Page Setup with its own boxes for a header and a footer (see boxes.py and excelcells.py; the work is done by Office,
pythonpath/paneless_excelcells.py).  A header is three sections, left, center and right; a section is a list of [text, form], where text may hold
&[Page], &[Pages], &[Date], &[Time], &[File] and &[Tab], and form is {} or {"font", "size", "bold", "italic", "line", "strike"}."""
import re

from gi.repository import GdkX11

from boxes import Box, Inner, btn, group, Gtk, Gdk, GLib, Pango, PangoCairo, say, fill, edge, rgb, cairo, BLACK, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW, fill_list
from pages import text, check, radio, edit, combo, spin, lst, box, area
from excelcells import Pages, Pad, Colors, dots, grey_items, words, STYLES, SIZES, UNDERLINE, number, shown, split
from wordboxes import Font as WordFont, PageSetup as WordPage, PAPERS

CODES = {'P': 'Page', 'N': 'Pages', 'D': 'Date', 'T': 'Time', 'F': 'File', 'A': 'Tab'}
FIELD = re.compile(r'&\[(Page|Pages|Date|Time|File|Tab)\]|&([PNDTFApndtfa])|&&')
MARGINS = ('top', 'bottom', 'left', 'right', 'header', 'footer')
LIGHT = (192, 192, 192)
TOOLS = ('font', 'page', 'pages', 'date', 'time', 'file', 'tab')


def filled(t, names):
    """a section as it will be printed"""
    def one(m):
        k = m.group(1) or CODES.get((m.group(2) or '').upper())
        return names[k] if k else '&'
    return FIELD.sub(one, t)


def plain(sections):
    return [[[t, {}]] if t else [] for t in sections]


class ExcelPageSetup(Pages):
    title, W, H = 'Page Setup', 442, 267
    GAP, FAR = 7, 7
    pads = ('#areab', '#rowsb', '#colsb')

    def __init__(self, data, xid, keys):
        v = data['values']
        self.parts = {'header': v.pop('head'), 'footer': v.pop('foot')}
        v.update({k: shown(v[k], '') for k in MARGINS})
        v['adjust'], v['wide'], v['tall'] = str(v['adjust']), str(v['wide'] or ''), str(v['tall'] or '')
        v.update(head=-1, foot=-1)
        w, h = v.pop('width'), v.pop('height')
        if v['turned']:
            w, h = h, w
        v['paper'] = next((i for i, (_t, a, b) in enumerate(PAPERS) if abs(a - w) < 0.02 and abs(b - h) < 0.02), -1)
        self.size = (w, h)
        self.names = dict(data['names'], Page='1', Pages='?')
        for k in MARGINS:
            self.stepper(k, 0.25, '', 0, 48)
        self.stepper('adjust', 5, '', 10, 400); self.stepper('wide', 1, '', 1, 32767); self.stepper('tall', 1, '', 1, 32767)
        self.small = None
        super().__init__(data, xid, keys)

    def content(self):
        side = [btn('!print', 341, 19, 97, '&Print...'), btn('!preview', 341, 48, 97, 'Print Previe&w'), btn('!options', 341, 77, 97, '&Options...')]
        sp = lambda k, x, y, w=57: spin(k, x, y, w, 0, 0, turn='turn_' + k)
        papers = [(i, p[0]) for i, p in enumerate(PAPERS)] + ([(-1, 'Custom')] if self.old['paper'] == -1 else [])
        rng = self.data['ranges']
        side2 = [btn('!print', 341, 19, 97, '&Print...'), btn('!preview', 341, 48, 97, 'Print Previe&w'), btn('!options', 341, 77, 97, 'O&ptions...')]
        return {
            'Page': [
                group(12, 'Orientation', 1, 330), area('#upright', 19, 26, 26, 32), radio('turned', 66, 41, 'Por&trait', False), area('#lying', 152, 28, 32, 26),
                radio('turned', 202, 41, '&Landscape', True, same=True), group(77, 'Scaling', 1, 330),
                radio('scale', 19, 101, '&Adjust to:', 'adjust'), sp('adjust', 97, 101, 54), text(153, 101, '% normal size'),
                radio('scale', 19, 130, '&Fit to:', 'fit', same=True), sp('wide', 74, 130, 54), text(133, 130, 'page(s) wide by'), sp('tall', 227, 130, 54), text(285, 130, 'tall'),
                group(154, '', 1, 330), text(4, 180, 'Paper si&ze:'), combo('paper', 80, 180, 251, papers),
                text(4, 209, 'Print &quality:', off=True), combo('', 80, 209, 251, (), shown=''), text(4, 245, 'Fi&rst page number:'), edit('first', 116, 244, 63)] + side,
            'Margins': [
                text(118, 14, '&Top:'), sp('top', 118, 33), text(221, 14, 'He&ader:'), sp('header', 221, 33), area('#sheet', 98, 47, 96, 130),
                text(19, 97, '&Left:'), sp('left', 19, 116), text(221, 97, '&Right:'), sp('right', 221, 116), text(118, 188, '&Bottom:'), sp('bottom', 118, 207),
                text(221, 188, '&Footer:'), sp('footer', 221, 207), group(228, 'Center on page', 1, 330), check('hcenter', 19, 248, 'Hori&zontally'), check('vcenter', 128, 248, '&Vertically')] + side,
            'Header/Footer': [
                area('#head', 4, 6, 323, 49), text(4, 66, 'He&ader:'), combo('head', 4, 86, 323, self.offers('header')), btn('!header', 5, 121, 152, '&Custom Header...'),
                btn('!footer', 174, 121, 152, 'C&ustom Footer...'), text(4, 149, '&Footer:'), combo('foot', 4, 169, 323, self.offers('footer')), area('#foot', 4, 188, 323, 48)] + side,
            'Sheet': [
                text(4, 17, 'Print &area:', key='#areal'), edit('area' if rng else '', 68, 16, 260), area('#areab', 310, 8, 16, 16), group(39, 'Print titles', 1, 330),
                text(19, 63, '&Rows to repeat at top:', key='#rowsl'), edit('rows' if rng else '', 169, 62, 159), area('#rowsb', 310, 54, 16, 16),
                text(19, 88, '&Columns to repeat at left:', key='#colsl'), edit('cols' if rng else '', 169, 88, 159), area('#colsb', 310, 80, 16, 16), group(109, 'Print', 1, 330),
                check('grid', 19, 129, '&Gridlines'), check('', 19, 149, '&Black and white'), check('draft', 19, 168, 'Draft &quality'), check('heads', 133, 129, 'Row and co&lumn headings'),
                text(133, 153, 'Co&mments:'), combo('comments', 199, 154, 129, [(0, '(None)'), (1, 'At end of sheet'), (2, 'As displayed on sheet')]), group(194, 'Page order', 1, 330),
                radio('down', 20, 220, '&Down, then over', True), radio('down', 20, 239, 'O&ver, then down', False, same=True), area('#order', 197, 206, 74, 49)] + side2}

    # -- the lines of the lists Header and Footer
    def offers(self, which):
        """what Excel offers by itself, and before it the present one"""
        user = self.data['user']
        self.ready_made = [
            ['', '', ''], ['', 'Page &[Page]', ''], ['', 'Page &[Page] of &[Pages]', ''], ['', '&[Tab]', ''], ['Confidential', '&[Date]', 'Page &[Page]'], ['', '&[File]', ''],
            ['', '&[Tab]', 'Page &[Page]'], ['&[Tab]', 'Confidential', 'Page &[Page]'], ['', '&[File]', 'Page &[Page]'], ['', 'Page &[Page]', '&[Tab]'], ['', 'Page &[Page]', '&[File]'],
            [user, 'Page &[Page]', '&[Date]'], ['', 'Prepared by ' + user + ' &[Date]', 'Page &[Page]']]
        return [(i, self.one_line(plain(s))) for i, s in enumerate(self.ready_made)]

    def one_line(self, sections):
        t = [filled(''.join(x for x, _f in s), self.names).replace('\n', ' ').strip() for s in sections]
        return ', '.join(x for x in t if x) or '(none)'

    def show_part(self, which):
        """the line of the list that says what the header is now"""
        cb, key = self.w[which[:4]], which[:4]
        now = [''.join(x for x, _f in s) for s in self.parts[which]]
        simple = all(not f for s in self.parts[which] for _x, f in s)
        i = self.ready_made.index(now) if simple and now in self.ready_made else -1
        self.quiet = True
        if cb._values and cb._values[0] == -1:
            cb.remove(0)
            cb._values.pop(0)
        if i < 0:
            cb.insert_text(0, self.one_line(self.parts[which]))
            cb._values.insert(0, -1)
        self.show_value(key, i)
        self.quiet = False
        self.queue_draw()

    def picked_part(self, which):
        i = self.value(which[:4])
        if not self.quiet and i is not None and i >= 0:
            self.parts[which] = plain(self.ready_made[i])
            self.show_part(which)

    def made(self):
        super().made()
        self.quiet = False
        self.was = {k: [list(map(list, s)) for s in v] for k, v in self.parts.items()}
        for which in ('header', 'footer'):
            self.show_part(which)
            self.changed([which[:4]], lambda which=which: self.picked_part(which))
        by = dict(self.w['scale'])
        for k, r in (('adjust', 'adjust'), ('wide', 'fit'), ('tall', 'fit')):
            self.w[k].connect('changed', lambda *_, r=r: by[r].set_active(True))
        by['fit'].connect('toggled', lambda b: [self.w[k].set_text('1') for k in ('wide', 'tall') if b.get_active() and not self.w['wide'].get_text() and not self.w['tall'].get_text()])
        grey_items(self.w['comments'], {2})
        for k in ('#areab', '#rowsb', '#colsb', '#areal', '#rowsl', '#colsl'):
            self.w[k].set_sensitive(self.data['ranges'])
        for w in self.outs['!options']:
            w.set_sensitive(bool(self.data['printer']))
        if self.data.get('from_preview'):
            for w in self.outs['!preview']:
                w.set_sensitive(False)
        self.changed(['turned', 'hcenter', 'vcenter', 'down'], self.queue_draw)
        for k in MARGINS:                                   # the line that the field moves is black in the picture
            self.w[k].connect('focus-in-event', lambda *_: self.queue_draw() or False)
        self.start = self.collect()

    # -- pictures
    @staticmethod
    def letter(cr, w, h):
        fill(cr, 0, 0, w, h, BLACK); fill(cr, 1, 1, w - 2, h - 2, WINDOW)
        for i in range(7):                                  # the turned corner
            fill(cr, w - 7 + i, max(0, i - 1), 7 - i, 1, FACE)
            fill(cr, w - 7 + i, i, 1, 1, BLACK)
        fill(cr, w - 7, 0, 1, 7, BLACK); fill(cr, w - 7, 6, 7, 1, BLACK)
        cx, by = w // 2, h - 6
        for i in range(16):                                 # the letter A, thin on the left and thick on the right
            fill(cr, cx - 1 - i // 2, by - 15 + i, 1, 1, BLACK)
            fill(cr, cx - 1 + (i + 1) // 2, by - 15 + i, 3, 1, BLACK)
        fill(cr, cx - 5, by - 5, 9, 1, BLACK); fill(cr, cx - 10, by + 1, 5, 1, BLACK); fill(cr, cx + 4, by + 1, 7, 1, BLACK)

    def draw_upright(self, _w, cr):
        self.letter(cr, 26, 31)

    def draw_lying(self, _w, cr):
        self.letter(cr, 32, 24)

    def draw_sheet(self, _w, cr):
        """a sheet with its margins and a table on it"""
        turned = self.value('turned') if 'turned' in self.w else False
        w, h = (91, 70) if turned else (91, 125)
        x, y = 4, (128 - h) // 2
        fill(cr, x + 2, y + 2, w, h, BLACK); fill(cr, x, y, w, h, BLACK); fill(cr, x + 1, y + 1, w - 2, h - 2, WINDOW)
        now = next((k for k in MARGINS if k in self.w and self.w[k].has_focus()), None)
        l, r, t, b, hd, ft = x + 11, x + w - 11, y + 15, y + h - 15, y + 6, y + h - 6
        gw, gh = 65, 29 if turned else 61
        gx = l + (r - l - gw) // 2 if self.value('hcenter') else l
        gy = t + (b - t - gh) // 2 if self.value('vcenter') else t
        for i in range(0, gh, 4):
            fill(cr, gx, gy + i, gw, 1, LIGHT)
        for i in range(0, gw, 16):
            fill(cr, gx + i, gy, 1, gh, LIGHT)
        for k, q in sorted({'left': (l, y + 1, 1, h - 2), 'right': (r, y + 1, 1, h - 2), 'top': (x + 1, t, w - 2, 1), 'bottom': (x + 1, b, w - 2, 1), 'header': (x + 1, hd, w - 2, 1),
                            'footer': (x + 1, ft, w - 2, 1)}.items(), key=lambda i: i[0] == now):
            fill(cr, *q, BLACK if k == now else LIGHT)

    def draw_part(self, w, cr, which):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        edge(cr, 0, 0, W, H, 'sunken')
        cr.rectangle(2, 2, W - 4, H - 4); cr.clip()
        for s, al in zip(self.parts[which], (Pango.Alignment.LEFT, Pango.Alignment.CENTER, Pango.Alignment.RIGHT)):
            if not s:
                continue
            lay = w.create_pango_layout('')
            mk = ''
            for t, f in s:
                a = ' font_family="%s"' % GLib.markup_escape_text(f.get('font') or self.data['face']) + ' size="%d"' % ((f.get('size') or 10) * 0.8 * 1024)
                a += ' weight="bold"' * bool(f.get('bold')) + ' style="italic"' * bool(f.get('italic')) + ' strikethrough="true"' * bool(f.get('strike'))
                a += {1: ' underline="single"', 2: ' underline="double"'}.get(f.get('line'), '')
                mk += '<span%s>%s</span>' % (a, GLib.markup_escape_text(filled(t, self.names)))
            lay.set_markup(mk, -1)
            lay.set_width((W - 12) * Pango.SCALE); lay.set_alignment(al)
            th = lay.get_pixel_size()[1]
            rgb(cr, BLACK)
            cr.move_to(6, 6 if which == 'header' else H - 6 - th)
            PangoCairo.show_layout(cr, lay)

    def draw_head(self, w, cr):
        self.draw_part(w, cr, 'header')

    def draw_foot(self, w, cr):
        self.draw_part(w, cr, 'footer')

    def draw_order(self, _w, cr):
        """four pages and the way through them"""
        down = self.value('down') if 'down' in self.w else True
        fill(cr, 0, 0, 74, 49, BLACK); fill(cr, 1, 1, 72, 47, WINDOW)
        for x in (4, 38):
            for y in (5, 26):
                fill(cr, x, y, 30, 17, SHADOW); fill(cr, x + 1, y + 1, 28, 4, WINDOW); fill(cr, x + 1, y + 6, 28, 10, WINDOW)
                for i in range(3):
                    if i:
                        fill(cr, x + 1 + 9 * i, y + 6, 1, 10, SHADOW)
                    fill(cr, x + 3 + 9 * i, y + 2, 5, 2, BLACK)
                    for j in (8, 11, 14):
                        fill(cr, x + 3 + 9 * i, y + j, 5, 1, BLACK)
        way = [(23, 6), (23, 40), (52, 8), (52, 36)] if down else [(10, 13), (62, 13), (10, 34), (56, 34)]
        tip = [(46, 36), (58, 36), (52, 43)] if down else [(56, 28), (56, 40), (64, 34)]
        for d, c in ((-2, BLACK), (0, (0, 128, 128))):
            rgb(cr, c)
            cr.set_line_width(4)
            cr.set_line_join(cairo.LINE_JOIN_BEVEL)
            cr.move_to(way[0][0] + d, way[0][1] - d)
            for x, y in way[1:]:
                cr.line_to(x + d, y - d)
            cr.stroke()
            cr.move_to(tip[0][0] + d, tip[0][1] - d)
            for x, y in tip[1:]:
                cr.line_to(x + d, y - d)
            cr.fill()

    # -- the buttons that let one point at cells
    waits = 0

    def range_button(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        edge(cr, 0, 0, W, H, 'raised')
        x, y = (W - 11) // 2, (H - 10) // 2
        fill(cr, x, y, 11, 10, WINDOW); fill(cr, x, y, 6, 2, (0, 0, 128))
        for i in range(0, 11, 5):
            fill(cr, x + i, y, 1, 10, SHADOW)
        for i in range(2, 11, 4):
            fill(cr, x, y + i, 11, 1, SHADOW)
        red = (255, 0, 0) if w.is_sensitive() else SHADOW
        fill(cr, x + 3, y + 3, 4, 1, red); fill(cr, x + 3, y + 3, 1, 5, red)
        for i in range(4):
            fill(cr, x + 3 + i, y + 3 + i, 2, 1, red)
        if w.marked():
            dots(cr, 2, 2, W - 4, H - 4)

    def point(self, key):
        """the box makes itself small, Office may be used, and the marked cells stand in the field"""
        if self.small:
            return
        s = Gtk.Window(title='Page Setup - ' + {'area': 'Print area:', 'rows': 'Rows to repeat at top:', 'cols': 'Columns to repeat at left:'}[key])
        s.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        s.set_resizable(False)
        s.set_icon_name('msoffice-excel')
        s.set_keep_above(True)
        s.set_skip_taskbar_hint(True)
        s.connect('realize', self.on_office)
        row = Gtk.Box()
        for a in ('start', 'end', 'top', 'bottom'):
            getattr(row, 'set_margin_' + a)(3)
        e = Gtk.Entry(text=self.value(key))
        e.get_style_context().add_class('w2k-tahoma')
        e.set_size_request(290, 20)
        self.draw_back = lambda w, cr: self.range_button(w, cr)
        self.click_back = lambda _x, _y, moved: None if moved else s.destroy()
        b = Pad(self, 'back')
        b.set_size_request(19, 20)
        row.pack_start(e, True, True, 0); row.pack_start(b, False, False, 0)
        s.add(row)
        e.connect('activate', lambda *_: s.destroy())
        s.connect('key-press-event', lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (s.destroy() or True))

        def back(*_):
            if self.small is None:
                return
            self.w[key].set_text(e.get_text())
            self.small = None
            say({'ask': {'point': None}})
            self.set_modal(True)
            self.show()
            self.present()
            self.w[key].grab_focus()
        s.connect('destroy', back)
        self.small = (s, e)
        x, y = self.get_position()
        self.set_modal(False)
        self.hide()
        s.show_all()
        s.move(x, y)
        say({'ask': {'point': key}})

    def on_office(self, w):
        g = w.get_window()
        g.set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE)
        try:
            g.set_transient_for(GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), self.xid))
        except TypeError:
            pass

    def told(self, m):
        if 'cells' in m and self.small:
            self.small[1].set_text(m['cells'])
            self.small[1].set_position(-1)
            if self.waits:
                GLib.source_remove(self.waits)
            self.waits = GLib.timeout_add(150, self.take_keys)

    def take_keys(self):
        """the mouse button is up again: Enter now ends the pointing"""
        if self.small:
            g = Gdk.get_default_root_window()
            if g.get_device_position(Gdk.Display.get_default().get_default_seat().get_pointer())[3] & Gdk.ModifierType.BUTTON1_MASK:
                return True
            s, e = self.small
            s.present_with_time(GdkX11.x11_get_server_time(s.get_window()))
            e.grab_focus_without_selecting()
            e.set_position(-1)
        self.waits = 0
        return False

    def cells(self, t):
        self.told({'cells': t})

    # -- buttons
    def press_header(self):
        self.custom('header')

    def press_footer(self):
        self.custom('footer')

    def custom(self, which):
        got = PartEdit.open(self, {'values': {}, 'which': which, 'sections': self.parts[which], 'names': self.names, 'fonts': self.data['fonts'], 'face': self.data['face']})
        if got is not None:
            self.parts[which] = got['sections']
            self.show_part(which)

    def leave(self, then):
        self.then = then
        self.on_ok()

    then = None

    def press_print(self):
        self.leave('print')

    def press_preview(self):
        self.leave('preview')

    def press_options(self):
        say({'options': True})

    def right(self, v):
        c = v['changed']
        for k in ('head', 'foot'):
            v.pop(k)
            if k in c:
                c.remove(k)
        v['then'] = self.then
        self.then = None
        v['parts'] = {}
        for k in ('header', 'footer'):
            if self.parts[k] != self.was[k]:
                v['parts'][k] = self.parts[k]
        for k in MARGINS:
            n = number(v[k], '')
            if k not in c:
                v[k] = n
            elif n is None or not 0 <= n <= 48:
                return self.wrong(k, 'Margins do not fit page size.' if n is not None else 'This is not a valid number.')
            v[k] = n
        i = v['paper']
        w, h = PAPERS[i][1:] if i is not None and i >= 0 else self.size
        v['width'], v['height'] = (h, w) if v['turned'] else (w, h)
        if v['left'] + v['right'] >= v['width'] or v['top'] + v['bottom'] >= v['height']:
            return self.wrong('left' if v['left'] + v['right'] >= v['width'] else 'top', 'Margins do not fit page size.')
        if v['scale'] == 'adjust':
            if ('adjust' in c or 'scale' in c) and not self.whole('adjust', v, 10, 400):
                return False
            if 'wide' in c:
                c.remove('wide')
            if 'tall' in c:
                c.remove('tall')
        else:
            for k in ('wide', 'tall'):                      # an empty field: as many pages as it takes
                if v[k].strip() == '':
                    v[k] = 0
                elif not self.whole(k, v, 1, 32767):
                    return False
        t = v['first'].strip()
        if t.lower() in ('auto', ''):
            v['first'] = 0
        elif 'first' in c and not self.whole('first', v, 1, 32767):
            return False
        for k in ('area', 'rows', 'cols'):
            if k in c:
                v[k] = v[k].strip()
                if not self.data_ok(k, v[k]):
                    return self.wrong(k, 'Reference is not valid.')
        return True

    ONE = {'area': r'\$?[A-Z]{1,3}\$?\d+(:\$?[A-Z]{1,3}\$?\d+)?', 'rows': r'\$?\d+(:\$?\d+)?|\$?[A-Z]{1,3}\$?\d+(:\$?[A-Z]{1,3}\$?\d+)?',
           'cols': r'\$?[A-Z]{1,3}(:\$?[A-Z]{1,3})?|\$?[A-Z]{1,3}\$?\d+(:\$?[A-Z]{1,3}\$?\d+)?'}

    def data_ok(self, k, t):
        def fits(p):
            cols = [x for x in re.findall(r'[A-Z]+', p)]
            nums = [int(x) for x in re.findall(r'\d+', p)]
            col = lambda x: sum((ord(ch) - 64) * 26 ** i for i, ch in enumerate(x[::-1]))
            return all(col(x) <= self.data['columns'] for x in cols) and all(1 <= n <= self.data['rows'] for n in nums)
        parts = [p.strip().upper() for p in t.lstrip('=').split(',')] if k == 'area' else [t.lstrip('=').strip().upper()]
        return not t or all(re.fullmatch(self.ONE[k], p) and fits(p) for p in parts)


for _k in ('area', 'rows', 'cols'):
    setattr(ExcelPageSetup, 'draw_%sb' % _k, lambda self, w, cr: self.range_button(w, cr))
    setattr(ExcelPageSetup, 'click_%sb' % _k, lambda self, _x, _y, moved, k=_k: None if moved else self.point(k))


class PartEdit(Inner):
    """Header or Footer: three fields and seven buttons"""
    title, W, H = 'Header', 599, 216

    def __init__(self, data, xid, keys):
        self.title = data['which'].capitalize()
        super().__init__(data, xid, keys)

    def content(self):
        o = [text(5, 13, 'To format text:  select the text, then choose the font button.'),
             text(5, 28, 'To insert a page number, date, time, filename, or tab name:  position the insertion point'), text(17, 42, 'in the edit box, then choose the appropriate button.')]
        for i, (t, x) in enumerate((('&Left section:', 5), ('&Center section:', 202), ('&Right section:', 398))):
            o += [text(x, 113, t, key='#t%d' % i), lst('s%d' % i, x, 120, 196, 82, edit=True)]
        o += [btn('!ok', 520, 18, 74, 'OK'), btn('!cancel', 520, 47, 74, 'Cancel')]
        return o + [area('#' + k, x, 70, 25, 24) for k, x in zip(TOOLS, (189, 227, 255, 293, 321, 359, 387))]

    def has(self, key):
        return key[:1] == 's' or super().has(key)

    def area(self, key, o):
        k = key[1:]
        p = Pad(self, k)
        p.set_tooltip_text({'font': 'Font', 'page': 'Page Number', 'pages': 'Total Pages', 'date': 'Date', 'time': 'Time', 'file': 'File Name', 'tab': 'Sheet Name'}[k])
        return p

    def made(self):
        self.last = self.w['s0']
        for i in range(3):
            tv = self.w['s%d' % i]
            tv.set_accepts_tab(False)
            tv.get_parent().set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
            tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            tv.set_justification((Gtk.Justification.LEFT, Gtk.Justification.CENTER, Gtk.Justification.RIGHT)[i])
            tv.connect('focus-in-event', lambda w, _e: setattr(self, 'last', w) or False)
            b = tv.get_buffer()
            for t, f in self.data['sections'][i]:
                self.put(b, t, f)
            self.w['#t%d' % i].set_mnemonic_widget(tv)

    def put(self, b, t, f):
        a = b.get_end_iter().get_offset()
        b.insert(b.get_end_iter(), t)
        if f:
            b.apply_tag(self.tag(b, f), b.get_iter_at_offset(a), b.get_end_iter())

    def tag(self, b, f):
        t = b.create_tag(None)
        t.form = dict(f)
        if f.get('font'):
            t.set_property('family', f['font'])
        if f.get('size'):
            t.set_property('size-points', f['size'] * 0.8)
        t.set_property('weight', 700 if f.get('bold') else 400)
        t.set_property('style', Pango.Style.ITALIC if f.get('italic') else Pango.Style.NORMAL)
        t.set_property('underline', {1: Pango.Underline.SINGLE, 2: Pango.Underline.DOUBLE}.get(f.get('line'), Pango.Underline.NONE))
        t.set_property('strikethrough', bool(f.get('strike')))
        return t

    @staticmethod
    def form_at(it):
        f = [t.form for t in it.get_tags() if hasattr(t, 'form')]
        return f[-1] if f else {}

    def runs(self, b):
        out, it = [], b.get_start_iter()
        while not it.is_end():
            f, c = self.form_at(it), it.get_char()
            if out and out[-1][1] == f:
                out[-1][0] += c
            else:
                out.append([c, dict(f)])
            it.forward_char()
        return out

    def good(self, v):
        secs = [self.runs(self.w['s%d' % i].get_buffer()) for i in range(3)]
        v.clear()
        v['sections'] = secs
        return True

    def insert(self, what, moved):
        if not moved:
            b = self.last.get_buffer()
            b.delete_selection(True, True)
            b.insert_at_cursor('&[%s]' % what)
            self.last.grab_focus()

    def click_font(self, _x, _y, moved):
        if moved:
            return
        b = self.last.get_buffer()
        ends = b.get_selection_bounds() or (b.get_start_iter(), b.get_end_iter())
        f = self.form_at(ends[0])
        got = PartFont.open(self, {'fonts': self.data['fonts'], 'values': {
            'font': f.get('font') or self.data['face'], 'fstyle': STYLES[(2 if f.get('bold') else 0) + (1 if f.get('italic') else 0)], 'size': '%g' % (f.get('size') or 10),
            'line': f.get('line') or 0, 'strike': bool(f.get('strike'))}})
        if got is not None:
            new = {'font': got['font'], 'size': got['size'], 'bold': 'Bold' in got['fstyle'], 'italic': 'Italic' in got['fstyle'], 'line': got['line'], 'strike': got['strike']}
            for t in {t for i in range(ends[0].get_offset(), ends[1].get_offset()) for t in b.get_iter_at_offset(i).get_tags() if hasattr(t, 'form')}:
                b.remove_tag(t, *ends)
            b.apply_tag(self.tag(b, {k: x for k, x in new.items() if x}), *ends)
        self.last.grab_focus()

    def tool(self, w, cr, k):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        edge(cr, 0, 0, W, H, 'raised')
        blue, green = (0, 0, 128), (0, 128, 0)

        def dotted(rows, x, y, c):
            for j, row in enumerate(rows):
                for i, ch in enumerate(row):
                    if ch != ' ':
                        fill(cr, x + i, y + j, 1, 1, c)

        def paper(x, y, w, h, left=True):
            """a sheet with a folded corner"""
            fill(cr, x, y, w, h, BLACK); fill(cr, x + 1, y + 1, w - 2, h - 2, WINDOW)
            c = x if left else x + w - 3
            for i in range(3):
                n = 3 - i
                fill(cr, x if left else x + w - n, y + i, n, 1, FACE)
                fill(cr, x + n if left else x + w - n - 1, y + i, 1, 1, BLACK)
            fill(cr, c, y + 3, 3, 1, BLACK); fill(cr, x + 3 if left else c - 1, y, 1, 4, BLACK)

        def leaf(x, y, n, over):
            """a day of the calendar"""
            fill(cr, x, y, 11, 13, BLACK); fill(cr, x + 1, y + 1, 9, 2, blue); fill(cr, x + 1, y + 3, 9, 9, WINDOW)
            dotted(n, x + 3, y + 4, (128, 0, 0)); fill(cr, x + 2, y + 10, 7, 1, over)
        if k == 'font':
            lay, f = w.create_pango_layout('A'), Pango.FontDescription()
            f.set_family('Times New Roman')
            f.set_weight(Pango.Weight.BOLD)
            f.set_absolute_size(17 * Pango.SCALE)
            lay.set_font_description(f)
            rgb(cr, blue)
            tw, th = lay.get_pixel_size()
            cr.move_to((W - tw) // 2, (H - th) // 2)
            PangoCairo.show_layout(cr, lay)
        elif k == 'page':
            paper(6, 4, 12, 14); dotted(('  #  # ', '  #  # ', '#######', ' #  #  ', ' #  #  ', '#######', '#  #   ', '#  #   '), 8, 7, blue)
        elif k == 'pages':
            paper(6, 4, 12, 15); dotted(('  #     ', '  #     ', '#####   ', '  #  #  ', '  #  #  ', '   #####', '     #  ', '     #  '), 8, 8, blue)
        elif k == 'date':
            leaf(4, 4, ('#### ', '#  # ', '#### ', '#  # ', '#### '), BLACK); leaf(9, 6, ('#####', '   ##', '  ## ', ' ##  ', ' ##  '), LIGHT)
        elif k == 'time':
            for r, c in ((7.5, BLACK), (6.4, (255, 255, 0))):
                rgb(cr, c); cr.arc(11.5, 11.5, r, 0, 7); cr.fill()
            fill(cr, 11, 11, 6, 1, BLACK); dotted(('  #', ' # ', '#  '), 8, 12, BLACK); fill(cr, 11, 6, 1, 1, BLACK)
        elif k == 'file':
            paper(7, 4, 12, 15, False); dotted(('##    ##', ' ##  ## ', '  ####  ', '   ##   ', '  ####  ', ' ##  ## ', '##    ##'), 4, 8, green)
        else:
            fill(cr, 4, 5, 15, 11, BLACK); fill(cr, 5, 6, 13, 9, WINDOW)
            for y in (8, 10, 12):
                fill(cr, 6, y, 11, 1, LIGHT) if y == 8 else [fill(cr, x, y, 3, 1, LIGHT) for x in (6, 10, 14)]
            for x, c in ((5, WINDOW), (9, FACE), (13, FACE)):
                fill(cr, x, 15, 4, 3, BLACK); fill(cr, x + 1, 15, 2, 2, c)
        if w.marked():
            dots(cr, 3, 3, W - 6, H - 6)


for _k in TOOLS:
    setattr(PartEdit, 'draw_' + _k, lambda self, w, cr, k=_k: self.tool(w, cr, k))
    if _k != 'font':
        setattr(PartEdit, 'click_' + _k, lambda self, _x, _y, moved, k=_k.capitalize(): self.insert(k, moved))


class PartFont(Inner):
    """the font of a piece of the header"""
    title, W, H = 'Font', 372, 252

    def content(self):
        return [text(8, 13, '&Font:'), edit('font', 8, 31, 155), lst('#fonts', 13, 41, 150, 55), text(173, 13, 'F&ont style:'), edit('fstyle', 173, 31, 96), lst('#styles', 178, 41, 91, 55),
                text(280, 13, '&Size:'), edit('size', 280, 31, 60), lst('#sizes', 284, 41, 56, 55), text(8, 108, '&Underline:'), combo('line', 8, 128, 155, UNDERLINE),
                box('', 8, 145, 154, 73, 'Effects'), check('strike', 16, 168, 'Stri&kethrough'), check('', 16, 187, 'Sup&erscript'), check('', 16, 206, 'Su&bscript'),
                box('', 173, 145, 192, 73, 'Preview'), area('#look', 181, 160, 176, 50), btn('!ok', 210, 235, 74, 'OK'), btn('!cancel', 291, 235, 74, 'Cancel')]

    def made(self):
        w = self.w
        for lk, ek, items in (('#fonts', 'font', self.data['fonts']), ('#styles', 'fstyle', STYLES), ('#sizes', 'size', SIZES)):
            fill_list(w[lk], items, -1)
            WordFont.pair(self, w[lk], w[ek], items)
        grey_items(w['line'], {3, 4})
        self.changed(['font', 'fstyle', 'size', 'line', 'strike'], w['#look'].queue_draw)

    def draw_look(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, BLACK); fill(cr, 1, 1, W - 2, H - 2, WINDOW)
        v = {k: self.value(k) for k in ('font', 'fstyle', 'size', 'line', 'strike')}
        cr.rectangle(1, 1, W - 2, H - 2); cr.clip()
        lay = w.create_pango_layout('')
        lay.set_markup('<span font_family="%s" size="%d"%s%s%s%s>AaBbCcYyZz</span>' % (
            GLib.markup_escape_text(v['font'] or 'Arial'), (number(v['size'] or '') or 10) * 1024, ' weight="bold"' * ('Bold' in v['fstyle']), ' style="italic"' * ('Italic' in v['fstyle']),
            ' strikethrough="true"' * bool(v['strike']), {1: ' underline="single"', 2: ' underline="double"'}.get(v['line'], '')), -1)
        tw, th = lay.get_pixel_size()
        rgb(cr, BLACK)
        cr.move_to((W - tw) // 2, (H - th) // 2)
        PangoCairo.show_layout(cr, lay)

    def good(self, v):
        s = next((x for x in STYLES if x.lower() == v['fstyle'].strip().lower()), None)
        if s is None:
            return self.wrong('fstyle', 'This is not a valid font style.')
        n = number(v['size'])
        if n is None or not 1 <= n <= 409:
            return self.wrong('size', 'Font size must be between 1 and 409 points.')
        v['fstyle'], v['size'] = s, n
        return True
