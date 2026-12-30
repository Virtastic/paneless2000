"""Boxes of Word 2000 over a document (see boxes.py; the work is done by Office, share/extensions/paneless-office, pythonpath/paneless_word.py).
Places and sizes were read from pictures of the original windows; Break, Date and Time, the page "Go To" and the second pages of Font and Paragraph
are drawn from Microsoft's descriptions."""
from window import GdkX11
from boxes import (Box, Inner, btn, group, fill_list, picked, Frame, Tabs, message, say, width, w2kdlg, Gtk, Gdk, GLib, Pango, PangoCairo, cairo,
                   fill, edge, rgb, BLACK, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW)
from pages import head, text, check, radio, edit, combo, spin, lst, box, area, PALETTE
import paneless_menu
from cplbase import SELBG, SELTEXT

NAVY = (10, 36, 106)                            # what Windows Standard has: wordformat.py compares with it; drawn is SELBG, the scheme's
WORD = 'Microsoft Word'


def etched(cr, x, y, w, h):
    """a frame of two lines, dark and light"""
    for d, c in ((1, HILIGHT), (0, SHADOW)):
        fill(cr, x + d, y + d, w - 1, 1, c); fill(cr, x + d, y + h - 2 + d, w - 1, 1, c)
        fill(cr, x + d, y + d, 1, h - 1, c); fill(cr, x + w - 2 + d, y + d, 1, h - 1, c)


def words(w, cr, t, x, y, right=False, color=BLACK):
    """a line of text, y = its middle"""
    lay = w.create_pango_layout(t)
    tw, th = lay.get_pixel_size()
    rgb(cr, color)
    cr.move_to(x - tw if right else x, y - th // 2)
    PangoCairo.show_layout(cr, lay)


class WordCount(Box):
    title, W, H = 'Word Count', 266, 186
    NAMES = ('Pages', 'Words', 'Characters (no spaces)', 'Characters (with spaces)', 'Paragraphs', 'Lines')

    def content(self):
        return [text(5, 15, 'Statistics:'), area('#count', 6, 22, 255, 107), check('notes', 6, 146, 'Include &footnotes and endnotes'), btn('!close', 187, 170, 74, 'Close')]

    def made(self):
        self.w['!close'].grab_default()
        self.w['!close'].grab_focus()
        self.w['notes'].set_sensitive(self.data['any'])
        self.w['notes'].connect('toggled', lambda *_: self.queue_draw())
        self.connect('destroy', lambda *_: say({'notes': self.w['notes'].get_active()}) if self.data['any'] else None)

    def draw_count(self, w, cr):
        etched(cr, 0, 0, 255, 107)
        fill(cr, 156, 1, 1, 104, SHADOW); fill(cr, 157, 1, 1, 104, HILIGHT)
        row = self.data['counts'][1 if self.w.get('notes') is not None and self.w['notes'].get_active() else 0]
        for i, (n, v) in enumerate(zip(self.NAMES, row)):
            y = (14, 30, 46, 62, 79, 95)[i]
            words(w, cr, n, 7, y)
            words(w, cr, format(v, ','), 244, y, True)

    def press_close(self):
        self.destroy()


class Break(Box):
    title, W, H = 'Break', 192, 226

    def content(self):
        o = [group(14, 'Break types', 6, 180)]
        rows = (('page', '&Page break', 33), ('column', '&Column break', 52), ('wrap', 'Text &wrapping break', 71))
        sect = (('next', '&Next page', 114), ('continuous', 'Con&tinuous', 133), ('even', '&Even page', 152), ('odd', '&Odd page', 171))
        o += [radio('kind', 14, y, t, v) for v, t, y in rows]
        o.append(group(95, 'Section break types', 6, 180))
        o += [radio('kind', 14, y, t, v, same=True) for v, t, y in sect]
        return o + [btn('!ok', 31, 206, 75, 'OK'), btn('!cancel', 111, 206, 75, 'Cancel')]


class InsertTable(Box):
    title, W, H = 'Insert Table', 261, 270

    def content(self):
        return [group(15, 'Table size', 5, 250),
                text(14, 34, 'Number of &columns:'), spin('columns', 173, 33, 82, 1, 63), text(14, 60, 'Number of &rows:'), spin('rows', 173, 59, 82, 1, 32767),
                group(86, 'AutoFit behavior', 5, 250),
                radio('fit', 16, 105, 'Fixed column &width:', 'fixed'), spin('width', 173, 106, 82, 0, 0, turn='turn'),
                radio('fit', 16, 124, 'Auto&Fit to contents', 'contents', same=True), radio('fit', 16, 144, 'AutoFit to win&dow', 'window', same=True),
                text(14, 169, 'Table format'), text(83, 169, '(none)', 86, key='#format'), btn('!format', 174, 168, 82, '&AutoFormat...'),
                check('default', 5, 226, '&Set as default for new tables'), btn('!ok', 85, 253, 81, 'OK'), btn('!cancel', 174, 253, 81, 'Cancel')]

    def made(self):
        by = dict(self.w['fit'])
        self.style = self.data['style']
        self.name_it()
        if not self.data['contents']:
            by['contents'].set_sensitive(False)
        self.changed(['fit'], lambda: self.on('width', self.value('fit') == 'fixed'))
        self.on('width', self.value('fit') == 'fixed')

    def name_it(self):
        self.w['#format'].set_text(self.style or '(none)')

    def turn(self, d):
        d *= 0.1
        v = self.inches(self.value('width'))
        new = self.data['widest'] if v is None else (v or self.data['widest'] - d) + d
        self.w['width'].set_text('Auto' if new < 0.1 else ('%.2f' % min(new, 22)).rstrip('0').rstrip('.') + '"')

    @staticmethod
    def inches(t):
        """0 = Auto, None = no width"""
        t = t.strip().lower()
        if t in ('', 'auto'):
            return 0
        for end, k in (('"', 1), ('in', 1), ('cm', 1 / 2.54), ('mm', 1 / 25.4), ('pt', 1 / 72), ('pi', 1 / 6), ('', 1)):
            if t.endswith(end):
                try:
                    return float(t[:len(t) - len(end)]) * k
                except ValueError:
                    return None

    def good(self, v):
        n = self.inches(v['width'])
        if v['fit'] == 'fixed' and (n is None or n and not 0.1 <= n <= 22):
            return self.wrong('width', 'This is not a valid measurement.' if n is None else 'The measurement must be between 0.1" and 22".')
        v['inches'], v['style'] = n or 0, self.style
        return True

    def press_format(self):
        got = AutoFormat.open(self, {'values': {}, 'formats': self.data['formats'], 'style': self.style})
        if got is not None:
            self.style = got['style']
            self.name_it()


class AutoFormat(Inner):
    title, W, H = 'Table AutoFormat', 393, 208

    def content(self):
        return [text(6, 15, 'Forma&ts:'), lst('#list', 6, 25, 145, 140), text(162, 15, 'Preview'), area('#look', 162, 25, 225, 140),
                btn('!ok', 226, 188, 75, 'OK'), btn('!cancel', 312, 188, 75, 'Cancel')]

    def made(self):
        self.names = ['(none)'] + [f[0] for f in self.data['formats']]
        tv = self.w['#list']
        fill_list(tv, self.names, self.names.index(self.data['style']) if self.data['style'] in self.names else 0)
        tv.get_selection().connect('changed', lambda *_: self.queue_draw())
        tv.connect('row-activated', lambda *_: self.on_ok())

    def good(self, v):
        i = picked(self.w['#list'])
        v['style'] = self.names[i] if i > 0 else ''
        return True

    def draw_look(self, w, cr):
        fill(cr, 0, 0, 225, 140, WINDOW)
        edge(cr, 0, 0, 225, 140, 'sunken')
        i = picked(self.w['#list']) if '#list' in self.w else 0
        look = self.data['formats'][i - 1][1] if i > 0 else None
        data = (('', 'Jan', 'Feb', 'Mar', 'Total'), ('East', '7', '7', '5', '19'), ('West', '6', '4', '7', '17'), ('South', '8', '7', '9', '24'), ('Total', '21', '18', '21', '60'))
        for r, line in enumerate(data):
            for c, t in enumerate(line):
                x, y = 12 + c * 40, 20 + r * 20
                cell = look[r][c] if look else {}
                if cell.get('back') is not None:
                    b = cell['back']
                    fill(cr, x, y, 40, 20, (b >> 16, b >> 8 & 255, b & 255))
                lay = w.create_pango_layout(t)
                if cell.get('bold') or cell.get('italic'):
                    a = Pango.AttrList()
                    if cell.get('bold'):
                        a.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
                    if cell.get('italic'):
                        a.insert(Pango.attr_style_new(Pango.Style.ITALIC))
                    lay.set_attributes(a)
                tw, th = lay.get_pixel_size()
                k = cell.get('color') or 0
                rgb(cr, (k >> 16, k >> 8 & 255, k & 255))
                cr.move_to(x + (4 if c == 0 else 36 - tw), y + (20 - th) // 2)
                PangoCairo.show_layout(cr, lay)
        for r in range(5):
            for c in range(5):
                x, y = 12 + c * 40, 20 + r * 20
                for side, on in (look[r][c].get('lines') if look else dict.fromkeys('ltrb', 0)).items():
                    if on is not None:
                        k = (on >> 16, on >> 8 & 255, on & 255)
                        fill(cr, *{'l': (x, y, 1, 20), 't': (x, y, 40, 1), 'r': (x + 40, y, 1, 20), 'b': (x, y + 20, 41, 1)}[side], k)


FORMATS = [('arabic', '1, 2, 3, ...'), ('dashes', '- 1 -, - 2 -, - 3 -, ...'), ('lower', 'a, b, c, ...'), ('upper', 'A, B, C, ...'), ('roman', 'i, ii, iii, ...'), ('ROMAN', 'I, II, III, ...')]


class PageNumbers(Box):
    title, W, H = 'Page Numbers', 377, 152

    def content(self):
        return [text(5, 14, '&Position:'), combo('where', 6, 32, 176, [('header', 'Top of page (Header)'), ('footer', 'Bottom of page (Footer)')]),
                text(5, 58, '&Alignment:'), combo('align', 6, 76, 176, [('left', 'Left'), ('center', 'Center'), ('right', 'Right'), ('inside', 'Inside'), ('outside', 'Outside')]),
                check('first', 6, 107, '&Show number on first page'), box('', 197, 4, 175, 107, 'Preview'), area('#page', 251, 17, 69, 89),
                btn('!ok', 115, 137, 80, 'OK'), btn('!cancel', 202, 137, 80, 'Cancel'), btn('!format', 291, 137, 80, '&Format...')]

    def made(self):
        self.format = dict(self.data['format'])
        self.changed(['where', 'align'], self.queue_draw)

    def draw_page(self, _w, cr):
        fill(cr, 2, 2, 67, 87, BLACK); fill(cr, 0, 0, 67, 87, BLACK); fill(cr, 1, 1, 65, 85, WINDOW)
        for g in range(4):
            for i, (a, b) in enumerate(((12, 59), (8, 59), (8, 59), (8, 25))):
                if g < 3 or i < 3:
                    fill(cr, a, 8 + g * 20 + i * 4, b - a, 1, BLACK)
        if 'align' in self.w:
            x = {'left': 8, 'center': 33, 'right': 59, 'inside': 8, 'outside': 59}.get(self.value('align'), 59)
            fill(cr, x, 80 if self.value('where') == 'footer' else 3, 2, 3, BLACK)

    def press_format(self):
        got = PageNumberFormat.open(self, {'values': self.format})
        if got is not None:
            self.format = got

    def good(self, v):
        v['format'] = self.format
        return True


class PageNumberFormat(Inner):
    title, W, H = 'Page Number Format', 285, 232

    def content(self):
        return [text(6, 20, 'Number &format:'), combo('style', 93, 20, 186, FORMATS), check('', 6, 45, 'Include chapter &number'),
                text(23, 67, 'Chapter starts with style', off=True), combo('', 153, 67, 126, (), shown='Heading 1'),
                text(23, 91, 'Use separator:', off=True), combo('', 153, 91, 126, (), shown='-   (hyphen)'),
                text(23, 116, 'Examples:', off=True), text(93, 116, '1-1, 1-A', off=True),
                box('', 6, 130, 273, 65, 'Page numbering'), radio('go', 15, 153, '&Continue from previous section', 'on'), radio('go', 15, 176, 'Start &at:', 'at', same=True),
                spin('start', 92, 176, 52, 0, 9999), btn('!ok', 123, 214, 75, 'OK'), btn('!cancel', 204, 214, 75, 'Cancel')]

    def made(self):
        at = dict(self.w['go'])['at']
        self.w['start'].connect('changed', lambda *_: at.set_active(True))

        def chosen(b):
            if b.get_active():
                if not self.w['start'].get_text():
                    self.w['start'].set_text('1')
                self.w['start'].grab_focus()
        at.connect('toggled', chosen)

    def good(self, v):
        if v['go'] == 'on':
            v['start'] = None
        return True

    def number(self, key, new):
        return self.value('go') == 'on' or super().number(key, new)


class DateTime(Box):
    title, W, H = 'Date and Time', 367, 236

    def content(self):
        return [text(6, 15, '&Available formats:'), lst('#list', 6, 25, 194, 172), text(211, 15, '&Language:'), combo('lang', 211, 36, 150, [tuple(x) for x in self.data['langs']]),
                check('auto', 211, 189, '&Update automatically'), btn('!default', 6, 217, 75, '&Default...'), btn('!ok', 205, 217, 75, 'OK'), btn('!cancel', 286, 217, 75, 'Cancel')]

    def made(self):
        self.show_formats(self.data['format'])
        self.changed(['lang'], lambda: self.show_formats(picked(self.w['#list'])))
        self.w['#list'].connect('row-activated', lambda *_: self.on_ok())

    def show_formats(self, at):
        fill_list(self.w['#list'], self.data['shown'][self.value('lang')], at)

    def first(self):
        self.w['#list'].grab_focus()
        self.set_focus_visible(self._keys)
        return False

    def good(self, v):
        v['format'] = picked(self.w['#list'])
        return v['format'] >= 0

    def press_default(self):
        i = picked(self.w['#list'])
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              text='Do you want to change the default date and time format to match "%s"?' % self.data['shown'][self.value('lang')][i])
        d.set_title(WORD)
        d.add_button('_No', Gtk.ResponseType.NO); d.add_button('_Yes', Gtk.ResponseType.YES)
        d.set_default_response(Gtk.ResponseType.YES)
        if d.run() == Gtk.ResponseType.YES:
            say({'default': i})
        d.destroy()


# ---- Find and Replace: stays open while the document is worked on

def double(cr, x, y, up=False):
    """the two small arrows of More and Less"""
    for k in (0, 4):
        for i in range(3):
            fill(cr, x + i, y + k + ((2 - i) if up else i), 5 - 2 * i, 1, BLACK)


class FindTabs(Tabs):
    """Word's own tabs: wider, with a letter underlined"""
    LETTERS = {'Find': 'd', 'Replace': 'p', 'Go To': 'G'}
    MORE, LEAST = 31, 0

    def places(self):
        x = 2
        for n in self.names:
            w = max(self.LEAST, self.create_pango_layout(n).get_pixel_size()[0] + self.MORE)
            yield n, x, 2, w
            x += w

    def tab(self, cr, name, x, y, w, on):
        super().tab(cr, name, x, y, w, on)
        h = self.LETTERS[name]
        lay = self.create_pango_layout(name)
        tw, th = lay.get_pixel_size()
        a, b = (lay.index_to_pos(name.index(h) + i).x // Pango.SCALE for i in (0, 1))
        if on:
            x, y, w = x - 2, y - 2, w + 4
        fill(cr, x + (w - tw) // 2 + a, y + (4 if on else 3) + self.DROP + lay.get_baseline() // Pango.SCALE + 1, b - a - 1, 1, BLACK)


SPECIAL = [('^p', '&Paragraph Mark', 3), ('^t', '&Tab Character', 3), ('^a', 'Comm&ent Mark', 0), ('^?', 'An&y Character', 1), ('^#', 'Any Di&git', 1), ('^$', 'Any &Letter', 1),
           ('^^', 'Ca&ret Character', 3), ('^&', '&Find What Text', 2), ('^n', 'Col&umn Break', 2), ('^+', 'E&m Dash', 3), ('^=', 'E&n Dash', 3), ('^e', 'Endn&ote Mark', 0),
           ('^d', 'Fiel&d', 0), ('^f', 'Footno&te Mark', 0), ('^g', 'Grap&hic', 0), ('^l', 'Manual L&ine Break', 3), ('^m', 'Manual Page Brea&k', 2), ('^~', 'Nonbreaking &Hyphen', 3),
           ('^s', 'Nonbreaking &Space', 3), ('^-', '&Optional Hyphen', 3), ('^b', 'Section &Break', 0), ('^w', '&White Space', 1)]
WILD = [('?', 'An&y Character', 1), ('[-]', 'Character in Ran&ge', 1), ('<', '&Beginning of Word', 1), ('>', '&End of Word', 1), ('()', 'E&xpression', 1), ('[!]', '&Not', 1),
        ('{,}', 'Num &Occurrences', 1), ('@', '&Previous 1 or More', 1), ('*', '&0 or More Characters', 1), ('^t', '&Tab Character', 3), ('^^', 'Ca&ret Character', 3)]
PLACES = [('page', 'Page', 'Enter page number:'), ('section', 'Section', 'Enter section number:'), ('line', 'Line', 'Enter line number:'), ('bookmark', 'Bookmark', 'Enter bookmark name:'),
          ('comment', 'Comment', "Enter reviewer's name:"), ('footnote', 'Footnote', 'Enter footnote number:'), ('endnote', 'Endnote', 'Enter endnote number:'), ('field', 'Field', 'Enter field name:'),
          ('table', 'Table', 'Enter table number:'), ('graphic', 'Graphic', 'Enter graphic number:'), ('equation', 'Equation', 'Enter equation number:'), ('object', 'Object', 'Enter object name:'),
          ('heading', 'Heading', 'Enter heading number:')]
LETTER = {'page': 'Enter &page number:'}
MORE = 134                                                  # how much higher More makes the window


class Find(Box):
    title, W, H = 'Find and Replace', 510, 140

    def content(self):
        pages = {}
        for p, name in (('f', 'Find'), ('r', 'Replace')):
            c = [text(1, 25, 'Fi&nd what:'), combo(p + '_find', 107, 25, 398, (), edit=True), text(51, 43, 'Options:', key='#%s_o' % p), text(107, 43, '', 398, key='#%s_options' % p),
                 text(51, 56, 'Format:', key='#%s_f' % p), text(107, 56, '', 398, key='#%s_format' % p)]
            if p == 'r':
                c += [text(1, 75, 'Replace w&ith:'), combo('r_with', 107, 75, 398, (), edit=True), text(51, 93, 'Format:', key='#r_wf'), text(107, 93, '', 398, key='#r_wformat')]
            c.append(btn('!more', 108, 126, 74, '&More     '))
            if p == 'r':
                c += [btn('!replace', 189, 126, 74, '&Replace'), btn('!all', 270, 126, 74, 'Replace &All')]
            c += [btn('!next', 351, 126, 74, '&Find Next'), btn('!cancel', 432, 126, 74, 'Cancel'), area('#arrows', 160, 122, 6, 9),
                  group(150, 'Search Options', 1, 504), text(9, 170, 'Search:'), combo(p + '_way', 54, 170, 88, [('down', 'Down'), ('up', 'Up'), ('all', 'All')]),
                  check(p + '_case', 9, 190, 'Matc&h case'), check(p + '_word', 9, 207, 'Find whole words onl&y'), check(p + '_wild', 9, 224, '&Use wildcards'),
                  check('', 200, 190, 'Sounds li&ke (English)'), check('', 200, 207, 'Find all &word forms (English)'),
                  group(240, name, 1, 504), btn('!plain', 108, 260, 88, 'No Forma&tting'), btn('!format', 203, 260, 74, 'F&ormat   '), btn('!special', 284, 260, 74, 'Sp&ecial   '),
                  area('#one', 262, 258, 7, 4), area('#two', 343, 258, 7, 4)]
            pages[name] = c
        pages['Go To'] = [text(1, 12, 'G&o to what:'), lst('#what', 1, 21, 100, 93), text(117, 12, 'Enter page number:', 200, key='#enter'), combo('g_to', 117, 30, 190, (), edit=True), edit('g_num', 117, 30, 190),
                          text(117, 53, 'Enter + and \u2013 to move relative to the current location. Example: +4 will', 390, key='#hint'),
                          text(117, 66, 'move forward four items.', 390, key='#hint2'),
                          btn('!back', 270, 126, 74, 'Previou&s'), btn('!goto', 351, 126, 74, 'Nex&t'), btn('!cancel', 432, 126, 74, 'Close')]
        return pages

    def __init__(self, data, xid, keys):
        v = data['values']
        data['values'] = {'f_find': v['find'], 'r_find': v['find'], 'r_with': v['with'], 'g_to': '', 'g_num': '', **{p + k: v[k[1:]] for p in 'fr' for k in ('_way', '_case', '_word', '_wild')}}
        self.font = dict(v.get('font') or {}); self.wfont = dict(v.get('wfont') or {})
        self.fresh = True                                   # the text of a field that opens is chosen
        super().__init__(data, xid, keys)

    def page(self, name, content, W, H):
        p = super().page(name, content, W, H)
        self.all = getattr(self, 'all', {})
        self.all[name] = dict(self.w)                       # the pages share names of buttons
        self.leaf = getattr(self, 'leaf', {})
        self.leaf[name] = (p, [p.outer[i] for i, c in p.ctrl.items() if c.y > 138 and i in p.outer])
        return p

    def made(self):
        self.set_modal(False)
        self.set_skip_taskbar_hint(True)
        old, book = self.tabs, self.tabs.book
        outer = self.get_child()
        old.remove(book); self.remove(outer); outer.destroy()
        self.tabs = FindTabs([['Find', 'Replace', 'Go To']], book, self.first)
        self.tabs.set_margin_start(5); self.tabs.set_margin_end(8); self.tabs.set_margin_top(6); self.tabs.set_margin_bottom(6)
        self.add(self.tabs)
        self.open_, self.last, self.menu = False, None, None
        for p in 'fr':
            self.history(self.w[p + '_find'], self.data['found'])
            w = self.w[p + '_find'].get_child()
            w.connect('changed', lambda *_: self.links())
            w.connect('focus-in-event', lambda *_: self.field_now('find'))
            for k in ('_way', '_case', '_word', '_wild'):
                self.changed([p + k], self.links)
        self.history(self.w['r_with'], self.data['replaced'])
        self.w['r_with'].get_child().connect('focus-in-event', lambda *_: self.field_now('with'))
        self.field = 'find'
        self.what = 'page'
        fill_list(self.w['#what'], [x[1] for x in PLACES])
        self.w['#what'].get_selection().connect('changed', lambda *_: self.place())
        self.w['g_to'].get_child().connect('changed', lambda *_: self.go_name()); self.w['g_num'].connect('changed', lambda *_: self.go_name())
        self.there('g_to', False)
        self.connect('delete-event', lambda *_: self.leave())
        self.tabs.show_all()                                # a page that is not shown yet can not be chosen
        self.more(False)
        self.show_tab(self.data['tab'])

    def field_now(self, which):
        self.field = which                                  # the one that Special and Format write to
        self.links()

    def there(self, key, on):
        self.w[key].set_no_show_all(not on)
        self.w[key].set_visible(on)

    @staticmethod
    def history(cb, items):
        cb._values = []
        cb.set_button_sensitivity(Gtk.SensitivityType.ON)       # Windows never greys the arrow of an empty list
        cb.remove_all()
        for t in items:
            cb.append_text(t)

    def at(self):
        return {'Find': 'f', 'Replace': 'r', 'Go To': 'g'}[self.tabs.at]

    def show_tab(self, name):
        if name == self.tabs.at:
            self.first()
        self.tabs.choose(name)

    def first(self):
        """another tab: it takes over what stands on the one before"""
        p, was = self.at(), self.last
        if was in ('f', 'r') and p in ('f', 'r') and was != p:
            self.quiet = True
            for k in ('_find', '_way', '_case', '_word', '_wild'):
                self.show_value(p + k, self.value(was + k))
            self.quiet = False
        self.last = p
        for name, ws in self.all.items():
            if name == self.tabs.at:
                self.w.update({k: v for k, v in ws.items() if k[:1] == '!' or k[:1] == '#'})
        self.more(self.open_)
        self.links()
        self.w['!goto' if p == 'g' else '!next'].grab_default()
        w = self.w[self.where() if p == 'g' else p + '_find']
        w = w.get_child() if isinstance(w, Gtk.ComboBox) else w
        w.grab_focus()
        if isinstance(w, Gtk.Entry):
            w.select_region(0, -1)
        self.fresh = False
        self.set_focus_visible(self._keys)
        return False

    def key(self, w, ev):
        if ev.state & Gdk.ModifierType.MOD1_MASK:
            n = {'d': 'Find', 'p': 'Replace', 'g': 'Go To'}.get(chr(Gdk.keyval_to_unicode(ev.keyval) or 32).lower())
            if n:
                self.tabs.choose(n)
                return True
        return Frame.key(self, w, ev)

    # -- More, options, formats
    def more(self, on):
        self.open_ = on
        for name, (p, ws) in self.leaf.items():
            p.size = (self.W, self.H + (MORE if on and name != 'Go To' else 0))
            p.set_size_request(*p.size)
            for x in ws:
                x.set_no_show_all(True)
                x.set_visible(on)
                if on and isinstance(x, Gtk.Container):
                    x.set_no_show_all(False); x.show_all()
            b = self.all[name].get('!more')
            if b is not None:
                b.set_label('_Less     ' if on else '_More     ')
        self.tabs.book.set_vhomogeneous(False)
        self.resize(1, 1)
        self.queue_draw()

    def press_more(self):
        self.more(not self.open_)

    def draw_arrows(self, _w, cr):
        double(cr, 0, 0, self.open_)

    def draw_one(self, _w, cr):
        for i in range(4):
            fill(cr, i, i, 7 - 2 * i, 1, BLACK)
    draw_two = draw_one

    @staticmethod
    def font_words(f):
        return ', '.join((['Font: ' + f['name']] if f.get('name') else []) + (['%g pt' % f['size']] if f.get('size') else []) + [f[k] for k in ('style',) if f.get(k)] +
                         (['Underline'] if f.get('line') else []))

    def links(self):
        p = self.at()
        if p == 'g' or getattr(self, 'quiet', False):
            return
        v = self.value
        said = ([] if v(p + '_way') == 'all' else ['Search ' + v(p + '_way').capitalize()]) + [t for k, t in (('_case', 'Match Case'), ('_word', 'Whole Words'), ('_wild', 'Use Wildcards')) if v(p + k) and (k == '_wild' or not v(p + '_wild'))]
        self.w['#%s_options' % p].set_text(', '.join(said))
        self.there('#%s_o' % p, bool(said))
        t = self.font_words(self.font)
        self.w['#%s_format' % p].set_text(t); self.there('#%s_f' % p, bool(t))
        any_ = bool(v(p + '_find') or self.font)
        self.w['!next'].set_sensitive(any_)
        self.on(p + '_word', not v(p + '_wild') and ' ' not in v(p + '_find')); self.on(p + '_case', not v(p + '_wild'))
        if p == 'r':
            t = self.font_words(self.wfont)
            self.w['#r_wformat'].set_text(t); self.there('#r_wf', bool(t))
            self.w['!replace'].set_sensitive(any_); self.w['!all'].set_sensitive(any_)
        self.w['!plain'].set_sensitive(bool(self.wfont if self.field == 'with' and p == 'r' else self.font))

    def drop(self, button, rows):
        m = Gtk.Menu()
        for r in rows:
            if r is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            t, on, cb = r
            i = Gtk.MenuItem.new_with_mnemonic(w2kdlg.mnemonic(t))
            i.set_sensitive(on)
            if cb:
                i.connect('activate', lambda _i, cb=cb: cb())
            m.append(i)
        m.show_all()
        m.attach_to_widget(self, None)
        self.menu = m
        m.popup_at_widget(self.w[button], Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def press_special(self):
        p = self.at()
        which = 2 if p == 'r' and self.field == 'with' else 1
        if which == 1 and self.value(p + '_wild'):
            rows = [(t, True, lambda c=c: self.type(c)) for c, t, _w in WILD]
        else:
            rows = [(t, bool(w & which), lambda c=c: self.type(c)) for c, t, w in SPECIAL if w in (0, 3) or w == which]
        self.drop('!special', rows)

    def type(self, code):
        p = self.at()
        w = self.w['r_with' if p == 'r' and self.field == 'with' else p + '_find']
        e = w.get_child()
        e.grab_focus()
        e.delete_selection()
        at = e.get_position()
        e.insert_text(code, at)
        e.set_position(at + (1 if len(code) == 3 or code == '()' else len(code)))

    def press_format(self):
        self.drop('!format', [('&Font...', True, self.pick_font), ('&Paragraph...', False, None), ('&Tabs...', False, None), ('&Language...', False, None), ('Fra&me...', False, None),
                              ('&Style...', False, None), ('&Highlight', False, None)])

    def pick_font(self):
        two = self.at() == 'r' and self.field == 'with'
        got = FindFont.open(self, {'values': {'name': '', 'size': '', 'style': '', 'line': False}, 'now': self.wfont if two else self.font, 'fonts': self.data['fonts'],
                                   'title': 'Replace Font' if two else 'Find Font'})
        if got is not None:
            if two:
                self.wfont = got
            else:
                self.font = got
            self.links()

    def press_plain(self):
        if self.at() == 'r' and self.field == 'with':
            self.wfont = {}
        else:
            self.font = {}
        self.links()

    # -- the work, done by Office
    def ask(self, act, **more):
        p = self.at()
        v = {'act': act, 'tab': self.tabs.at}
        if p != 'g':
            v.update(find=self.value(p + '_find'), way=self.value(p + '_way'), case=self.value(p + '_case'), word=self.value(p + '_word') and self.w[p + '_word'].get_sensitive(),
                     wild=self.value(p + '_wild'), font=self.font, wfont=self.wfont)
            v['with'] = self.value('r_with')
            for cb, t in ((self.w['f_find'], v['find']), (self.w['r_find'], v['find'])) + (((self.w['r_with'], v['with']),) if act in ('replace', 'all') else ()):
                self.remember(cb, t)
        v.update(more)
        say({'ask': v})

    @staticmethod
    def remember(cb, t):
        old = [r[0] for r in cb.get_model()]
        if t and (not old or old[0] != t):
            typed = cb.get_child().get_text()
            Find.history(cb, ([t] + [x for x in old if x != t])[:7])
            cb.get_child().set_text(typed)

    def press_next(self):
        self.ask('next')

    def press_replace(self):
        self.ask('replace')

    def press_all(self):
        self.ask('all')

    def told(self, m):
        if 'tab' in m:
            self.show_tab(m['tab'])
            self.present_with_time(GdkX11.x11_get_server_time(self.get_window()))
        if 'names' in m:
            typed = self.value('g_to')
            self.history(self.w['g_to'], m['names'])
            self.w['g_to'].get_child().set_text(typed)
        if 'say' in m:
            message(self, m['say'], Gtk.MessageType.INFO, WORD)
        if 'question' in m:
            d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, text=m['question'])
            d.set_title(WORD)
            d.add_button('_No', Gtk.ResponseType.NO); d.add_button('_Yes', Gtk.ResponseType.YES)
            d.set_default_response(Gtk.ResponseType.YES)
            yes = d.run() == Gtk.ResponseType.YES
            d.destroy()
            if yes:
                self.ask(m['then'])
        if 'quit' in m:
            self.destroy()

    def leave(self):
        self.ask('bye')
        return False

    def press_cancel(self):
        self.leave()
        self.destroy()

    # -- Go To
    def place(self):
        i = picked(self.w['#what'])
        if i < 0 or PLACES[i][0] == self.what:
            return
        self.what = PLACES[i][0]
        self.w['#enter'].set_text(PLACES[i][2])
        named = self.what in ('bookmark', 'comment', 'field', 'object')
        for k in ('#hint', '#hint2'):
            self.there(k, not named)
        self.there('g_to', named); self.there('g_num', not named)
        self.history(self.w['g_to'], [])
        self.w['g_num'].set_text('')
        self.w['g_to'].get_child().set_text({'comment': 'Any Reviewer', 'field': 'Any Field', 'object': 'Any Object'}.get(self.what, ''))
        self.w['!back'].set_sensitive(self.what != 'bookmark')
        if named:
            say({'ask': {'act': 'names', 'what': self.what}})
        self.go_name()

    def where(self):
        return 'g_to' if self.what in ('bookmark', 'comment', 'field', 'object') else 'g_num'

    def go_name(self):
        t = self.value(self.where()).strip()
        plain = not t or t.startswith('Any ')
        self.w['!goto'].set_label('Nex_t' if plain and self.what != 'bookmark' else 'Go _To')
        self.w['!goto'].set_sensitive(bool(t) or self.what != 'bookmark')

    def press_goto(self):
        self.ask('goto', what=self.what, to=self.value(self.where()).strip())

    def press_back(self):
        t = self.value(self.where()).strip()
        self.ask('goto', what=self.what, to=t if t.startswith('Any ') else '', back=True)


class FindFont(Inner):
    title, W, H = 'Find Font', 393, 200

    def content(self):
        self.sizes = ['8', '9', '10', '11', '12', '14', '16', '18', '20', '22', '24', '26', '28', '36', '48', '72']
        return [text(6, 15, '&Font:'), edit('name', 6, 34, 160), lst('#names', 6, 45, 160, 80), text(178, 15, 'Font st&yle:'), lst('#style', 178, 25, 110, 100),
                text(300, 15, '&Size:'), edit('size', 300, 34, 87), lst('#sizes', 300, 45, 87, 80), check('line', 6, 145, '&Underline'),
                btn('!ok', 231, 180, 75, 'OK'), btn('!cancel', 312, 180, 75, 'Cancel')]

    STYLES = ('', 'Regular', 'Italic', 'Bold', 'Bold Italic')

    def made(self):
        now = self.data['now']
        self.set_title(self.data['title'])
        fill_list(self.w['#names'], self.data['fonts'], -1); fill_list(self.w['#sizes'], self.sizes, -1)
        fill_list(self.w['#style'], ['(any)'] + list(self.STYLES[1:]), self.STYLES.index(now.get('style', '')))
        for k, box_ in (('#names', 'name'), ('#sizes', 'size')):
            self.w[k].get_selection().unselect_all()
            self.w[k].get_selection().connect('changed', lambda s, b=box_: self.w[b].set_text(s.get_selected()[0][s.get_selected()[1]][1]) if s.get_selected()[1] else None)
        self.w['name'].set_text(now.get('name', '')); self.w['size'].set_text('%g' % now['size'] if now.get('size') else ''); self.w['line'].set_active(bool(now.get('line')))

    def good(self, v):
        try:
            size = float(v['size']) if v['size'].strip() else 0
        except ValueError:
            return self.wrong('size', 'This is not a valid number.')
        v['size'], v['style'] = size, self.STYLES[max(0, picked(self.w['#style']))]
        for k in [k for k in v if not v[k]]:
            del v[k]
        return True


# ---- Font, Paragraph, Tabs

def number(t, unit=''):
    """a typed measurement in the unit asked for (points or inches), or None"""
    t = t.strip().lower()
    for end, k in (('"', 72), ('in', 72), ('cm', 72 / 2.54), ('mm', 72 / 25.4), ('pt', 1), ('pi', 12), ('li', 12), ('', {'"': 72}.get(unit, 1))):
        if t.endswith(end):
            try:
                return float(t[:len(t) - len(end)]) * k / {'"': 72}.get(unit, 1)
            except ValueError:
                return None


def shown(n, unit):
    s = ('%.2f' % n).rstrip('0').rstrip('.')
    return ('0' if s in ('-0', '') else s) + unit


TIGHT = Gtk.CssProvider()
TIGHT.load_from_data(b'button { padding-left: 2px; padding-right: 2px; }')


class Sheet(Box):
    """a property sheet of Word: a button at the left below the page, and "no answer" for what differs inside the selection"""
    left = None                                             # (key, text) of that button
    letters = {}
    wide = 80

    def buttons(self, _gap):
        row = Gtk.Box()
        self.ok = w = None
        for key, t, end, gap in (('left',) + (self.left[1], False, 0), ('cancel', 'Cancel', True, 0), ('ok', 'OK', True, 7)):
            w = Gtk.Button.new_with_mnemonic(w2kdlg.mnemonic(t))
            w.set_size_request(self.wide, 23)
            if key == 'left':
                w.get_style_context().add_provider(TIGHT, 2000)
            for c in ('w2k-tahoma', 'paneless-cpl2-sized'):
                w.get_style_context().add_class(c)
            w.set_can_default(True)
            w.connect('clicked', lambda _b, k=self.left[0] if key == 'left' else key: getattr(self, 'press_' + k)())
            (row.pack_end if end else row.pack_start)(w, False, False, 0)
            if gap:
                w.set_margin_end(gap)
            if key == 'ok':
                self.ok = w
            elif key == 'left':
                self.w['!left'] = w
        return row

    def made(self):
        for key in self.data.get('mixed', ()):
            if self.kind.get(key) == 2:                     # pages.CHECK
                self.w[key].set_inconsistent(True)
                self.w[key].connect('toggled', lambda b: b.set_inconsistent(False))
        self.start = self.collect()
        self.steps = {}

    def key(self, w, ev):
        if ev.state & Gdk.ModifierType.MOD1_MASK:
            c = chr(Gdk.keyval_to_unicode(ev.keyval) or 32).lower()
            for n, k in self.letters.items():
                if k.lower() == c:
                    self.tabs.choose(n)
                    return True
        return super().key(w, ev)

    def collect(self):
        v = super().collect()
        for k in v:
            if self.kind.get(k) == 2 and self.w[k].get_inconsistent():
                v[k] = None
        return v

    def one_of(self, *keys):
        """ticks that shut each other out"""
        def follow(b, key):
            if b.get_active():
                for k in keys:
                    if k != key:
                        self.w[k].set_active(False)
        for k in keys:
            self.w[k].connect('toggled', follow, k)

    def good(self, v):
        v['changed'] = [k for k in v if v[k] != self.start.get(k)]
        return self.right(v)

    def right(self, v):
        return True

    def stepper(self, key, step, unit, lo, hi, empty=0):
        """what the arrows of a field do; the page asks for it by the name turn_KEY"""
        def turn(d):
            n = number(self.value(key), unit)
            n = empty - d * step if n is None else n
            self.w[key].set_text(shown(max(lo, min(hi, round((n + d * step) / step) * step if step >= 1 else n + d * step)), unit if unit == '"' else (' ' + unit if unit else '')))
        setattr(self, 'turn_' + key, turn)

    def measure(self, key, v, unit, lo, hi):
        n = number(v[key], unit)
        u = unit if unit == '"' else ' ' + unit if unit else ''
        if n is None:
            return self.wrong(key, 'This is not a valid measurement.')
        if not lo - 0.001 <= n <= hi + 0.001:
            return self.wrong(key, 'The measurement must be between %s and %s.' % (shown(lo, u), shown(hi, u)))
        v[key] = n
        return True


class WordTabs(FindTabs):
    MORE, LEAST = 16, 51


class FontTabs(WordTabs):
    LETTERS = {'Font': 'n', 'Character Spacing': 'r', 'Text Effects': 'x'}


STYLES = ['Regular', 'Italic', 'Bold', 'Bold Italic']
SIZES = ['8', '9', '10', '11', '12', '14', '16', '18', '20', '22', '24', '26', '28', '36', '48', '72']
COLORS = (('Black', 'Brown', 'Olive Green', 'Dark Green', 'Dark Teal', 'Dark Blue', 'Indigo', 'Gray-80%'),
          ('Dark Red', 'Orange', 'Dark Yellow', 'Green', 'Teal', 'Blue', 'Blue-Gray', 'Gray-50%'),
          ('Red', 'Light Orange', 'Lime', 'Sea Green', 'Aqua', 'Light Blue', 'Violet', 'Gray-40%'),
          ('Pink', 'Gold', 'Yellow', 'Bright Green', 'Turquoise', 'Sky Blue', 'Plum', 'Gray-25%'),
          ('Rose', 'Tan', 'Light Yellow', 'Light Green', 'Light Turquoise', 'Pale Blue', 'Lavender', 'White'))
RGB = {n: c for names, values in zip(COLORS, PALETTE) for n, c in zip(names, values)}
# LibreOffice's kind of line, how it is drawn: (thickness, pattern of dashes and gaps, second line, wave)
UNDER = [(1, 1, None, 0, 0), (2, 1, None, 1, 0), (12, 2, None, 0, 0), (3, 1, (1, 2), 0, 0), (13, 2, (2, 2), 0, 0), (5, 1, (4, 2), 0, 0), (14, 2, (4, 2), 0, 0), (6, 1, (8, 3), 0, 0),
         (15, 2, (8, 3), 0, 0), (7, 1, (6, 2, 2, 2), 0, 0), (16, 2, (6, 2, 2, 2), 0, 0), (8, 1, (6, 2, 2, 2, 2, 2), 0, 0), (17, 2, (6, 2, 2, 2, 2, 2), 0, 0),
         (10, 1, None, 0, 1), (18, 2, None, 0, 1), (11, 1, None, 1, 1)]


def draw_line(cr, kind, x, y, w, color):
    """one of the kinds of underlining, y = its first line"""
    _k, thick, dash, second, wave = next(u for u in UNDER if u[0] == kind)
    for n in range(1 + second):
        top = y + n * (thick + 1) * (2 if wave else 1)
        if wave:
            for i in range(w):
                fill(cr, x + i, top + (0, 1, 2, 1)[i % 4], 1, thick, color)
        elif dash:
            at, i = 0, 0
            while at < w:
                if i % 2 == 0:
                    fill(cr, x + at, top, min(dash[i % len(dash)], w - at), thick, color)
                at += dash[i % len(dash)]
                i += 1
        else:
            fill(cr, x, top, w, thick, color)


def line_picture(kind):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 80, 9)
    if kind and kind != 'words':
        draw_line(cairo.Context(s), kind, 0, 3, 80, BLACK)
    return Gdk.pixbuf_get_from_surface(s, 0, 0, 80, 9)


SQUARE = Gtk.CssProvider()
SQUARE.load_from_data(b'''menuitem { padding: 2px; margin: 0; min-height: 12px; min-width: 12px; border: 1px solid #D4D0C8; background: none; }
menuitem:hover { background: none; border-color: #FFFFFF #808080 #808080 #FFFFFF; }''')
WIDE = Gtk.CssProvider()
WIDE.load_from_data(b'menuitem { padding: 3px 4px; }')


class ColorBox(Gtk.EventBox):
    """a list of colours that opens as Office's palette"""
    def __init__(self, owner, value, changed):
        super().__init__()
        self.owner, self.v, self.cb = owner, value, changed
        self.set_can_focus(True)
        self.get_style_context().add_class('w2k-tahoma')
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', lambda *_: self.grab_focus() or self.drop() or True)
        self.connect('key-press-event', self.keys)
        for s in ('focus-in-event', 'focus-out-event', 'state-flags-changed'):
            self.connect(s, lambda *_: self.queue_draw())

    def draw(self, _w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        on = self.is_sensitive()
        fill(cr, 0, 0, W, H, WINDOW if on else FACE)
        edge(cr, 0, 0, W, H, 'sunken')
        fill(cr, W - 18, 2, 16, H - 4, FACE)
        edge(cr, W - 18, 2, 16, H - 4, 'raised')
        for i in range(4):
            if not on:
                fill(cr, W - 13 + i + 1, H // 2 - 1 + i + 1, 7 - 2 * i, 1, HILIGHT)
            fill(cr, W - 13 + i, H // 2 - 1 + i, 7 - 2 * i, 1, BLACK if on else SHADOW)
        ink = BLACK
        if self.has_focus() and self.owner.get_focus_visible():
            fill(cr, 3, 3, W - 22, H - 6, SELBG)
            ink = SELTEXT
        if self.v == -1:
            lay = self.create_pango_layout('Automatic')
            tw, th = lay.get_pixel_size()
            for d, c in ((1, HILIGHT), (0, SHADOW)) if not on else ((0, ink),):
                rgb(cr, c)
                cr.move_to((W - 18 - tw) // 2 + d, (H - th) // 2 + d)
                PangoCairo.show_layout(cr, lay)
        elif self.v is not None:
            fill(cr, 5, 5, W - 27, H - 10, SHADOW)
            fill(cr, 6, 6, W - 29, H - 12, (self.v >> 16, self.v >> 8 & 255, self.v & 255))
        return False

    def keys(self, _w, ev):
        if ev.keyval in (Gdk.KEY_space, Gdk.KEY_F4) or ev.keyval in (Gdk.KEY_Down, Gdk.KEY_Up):
            self.drop()
            return True
        return False

    def pick(self, v):
        self.v = v
        self.queue_draw()
        self.cb()

    def drop(self):
        m = Gtk.Menu()
        auto = Gtk.MenuItem(label='Automatic')
        auto.connect('activate', lambda _i: self.pick(-1))
        m.attach(auto, 0, 8, 0, 1)
        for y, names in enumerate(COLORS):
            for x, n in enumerate(names):
                i = Gtk.MenuItem()
                a = Gtk.DrawingArea()
                a.set_size_request(12, 12)

                def square(w, cr, c=RGB[n]):
                    ox = (w.get_allocated_width() - 12) // 2
                    fill(cr, ox, 0, 12, 12, SHADOW)
                    fill(cr, ox + 1, 1, 10, 10, (c >> 16, c >> 8 & 255, c & 255))
                a.connect('draw', square)
                i.add(a)
                i.set_tooltip_text(n)
                i.get_style_context().add_provider(SQUARE, 2000)
                i.connect('activate', lambda _i, c=RGB[n]: self.pick(c))
                m.attach(i, x, x + 1, y + 1, y + 2)
        more = Gtk.MenuItem.new_with_mnemonic('_More Colors...')
        more.connect('activate', lambda _i: self.more())
        m.attach(more, 0, 8, 6, 7)
        for i in (auto, more):
            i.get_style_context().add_provider(WIDE, 2000)
            i.get_child().set_halign(Gtk.Align.CENTER)
            i.get_child().set_hexpand(True)
        m.show_all()
        m.attach_to_widget(self, None)
        paneless_menu.popup_at(m, self, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST)

    def more(self):
        d = Gtk.ColorChooserDialog(title='Colors', transient_for=self.owner)
        d.set_property('show-editor', True)
        if d.run() == Gtk.ResponseType.OK:
            c = d.get_rgba()
            self.pick(round(c.red * 255) << 16 | round(c.green * 255) << 8 | round(c.blue * 255))
        d.destroy()


class Font(Sheet):
    title, W, H = 'Font', 391, 362
    left, letters, tabs_class = ('default', '&Default...'), FontTabs.LETTERS, FontTabs

    def __init__(self, data, xid, keys):
        self.stepper('spaceby', 0.1, 'pt', 0, 1584, 1)
        self.stepper('posby', 0.5, 'pt', 0, 1584, 3)
        super().__init__(data, xid, keys)

    def content(self):
        see = [group(275, 'Preview', 2, 384), area('#look', 8, 281, 380, 65), text(4, 354, 'This is a TrueType font. This font will be used on both printer and screen.', 384)]
        C = check
        return {
            'Font': [text(2, 12, '&Font:'), edit('font', 2, 30, 194), lst('#fonts', 8, 39, 188, 69), text(201, 12, 'Font st&yle:'), edit('fstyle', 201, 30, 106), lst('#styles', 208, 39, 99, 69),
                     text(313, 12, '&Size:'), edit('size', 313, 30, 75), lst('#sizes', 319, 39, 69, 69),
                     text(8, 129, 'Font &color:'), area('#color', 8, 137, 123, 21), text(137, 129, '&Underline style:'),
                     combo('line', 137, 147, 123, [(0, '(none)'), ('words', 'Words only')] + [(u[0], '') for u in UNDER]),
                     text(265, 129, 'Underl&ine color:', key='#lc'), area('#linecolor', 266, 137, 122, 21), group(179, 'Effects', 2, 384),
                     C('strike', 8, 197, 'Stri&kethrough'), C('dstrike', 8, 213, 'Doub&le strikethrough'), C('super', 8, 229, 'Su&perscript'), C('sub', 8, 246, 'Su&bscript'),
                     C('shadow', 167, 197, 'Shado&w'), C('outline', 167, 213, '&Outline'), C('emboss', 167, 229, '&Emboss'), C('engrave', 167, 246, 'En&grave'),
                     C('smallcaps', 266, 197, 'S&mall caps'), C('allcaps', 266, 213, '&All caps'), C('hidden', 266, 231, '&Hidden')] + see,
            'Character Spacing': [text(8, 25, 'S&cale:'), combo('scale', 72, 25, 100, [(n, '%d%%' % n) for n in (200, 150, 100, 90, 80, 66, 50, 33)]),
                                  text(8, 53, '&Spacing:'), combo('spacing', 72, 53, 100, [('normal', 'Normal'), ('expanded', 'Expanded'), ('condensed', 'Condensed')]),
                                  text(190, 53, '&By:'), spin('spaceby', 216, 53, 66, 0, 0, turn='turn_spaceby'),
                                  text(8, 81, '&Position:'), combo('position', 72, 81, 100, [('normal', 'Normal'), ('raised', 'Raised'), ('lowered', 'Lowered')]),
                                  text(190, 81, 'B&y:'), spin('posby', 216, 81, 66, 0, 0, turn='turn_posby'),
                                  C('kern', 8, 113, '&Kerning for fonts:'), spin('', 142, 113, 58, 0, 0), text(206, 113, 'P&oints and above', off=True)] + see,
            'Text Effects': [text(8, 14, '&Animations:'), lst('#moves', 8, 24, 374, 121)] + see}

    MOVES = ['(none)', 'Blinking Background', 'Las Vegas Lights', 'Marching Black Ants', 'Marching Red Ants', 'Shimmer', 'Sparkle Text']

    def area(self, key, o):
        if key not in ('#color', '#linecolor'):
            return super().area(key, o)
        b = ColorBox(self, self.data['colors'][key[1:]], self.look)
        setattr(self, key[1:], b)
        return b

    def page(self, name, content, W, H):
        p = super().page(name, content, W, H)
        self.looks = getattr(self, 'looks', []) + [self.w['#look']]             # one for each page
        return p

    def made(self):
        w = self.w
        r = Gtk.CellRendererPixbuf()
        cb = w['line']
        cb.pack_start(r, False)
        cb.reorder(r, 0)

        def line(_c, r, m, it, *_a):
            i = m.get_path(it).get_indices()[0]
            r.set_property('visible', i > 1)
            r.set_property('pixbuf', line_picture(cb._values[i]) if i > 1 else None)
        cb.set_cell_data_func(r, line)
        words_ = next(q for q in cb.get_cells() if isinstance(q, Gtk.CellRendererText))
        cb.set_cell_data_func(words_, lambda _c, q, m, it, *_a: q.set_property('visible', m.get_path(it).get_indices()[0] < 2))

        def field(*_):
            v = self.value('line')
            e = cb.get_child()
            e.set_icon_from_pixbuf(Gtk.EntryIconPosition.PRIMARY, line_picture(v) if v not in (None, 0, 'words') else None)
            e.set_icon_activatable(Gtk.EntryIconPosition.PRIMARY, False)
        cb.connect('changed', field)
        field()
        super().made()
        self.first_colors = (self.color.v, self.linecolor.v)
        for lk, ek, items in (('#fonts', 'font', self.data['fonts']), ('#styles', 'fstyle', STYLES), ('#sizes', 'size', SIZES)):
            fill_list(w[lk], items, -1)
            self.pair(w[lk], w[ek], items)
        fill_list(w['#moves'], self.MOVES, self.data['flash'] if self.data['flash'] is not None else -1)
        w['#moves'].get_selection().set_select_function(lambda _s, _m, path, _c: path.get_indices()[0] < 2)
        cell = w['#moves'].get_columns()[-1].get_cells()[-1]
        for c in w['#moves'].get_columns():
            for q in c.get_cells():
                if isinstance(q, Gtk.CellRendererText):
                    c.set_cell_data_func(q, lambda _c, q, m, it, *_a: q.set_property('foreground', None if m.get_path(it).get_indices()[0] < 2 else '#808080'))
        self.one_of('strike', 'dstrike'); self.one_of('super', 'sub'); self.one_of('emboss', 'engrave', 'shadow'); self.one_of('emboss', 'engrave', 'outline'); self.one_of('smallcaps', 'allcaps')
        self.changed([k for k in self.kind if k and k[0] not in '#!'], self.look)
        self.changed(['spacing'], lambda: self.by('spacing', 'spaceby', '1 pt'))
        self.changed(['position'], lambda: self.by('position', 'posby', '3 pt'))
        for a, b, v in (('spaceby', 'spacing', 'expanded'), ('posby', 'position', 'raised')):
            w[a].connect('changed', lambda e, b=b, v=v: self.show_value(b, v) if e.get_text() and self.value(b) in ('normal', None) else None)
        self.look()

    def by(self, kind, field, start):
        if self.value(kind) == 'normal':
            self.w[field].set_text('')
        elif not self.w[field].get_text():
            self.w[field].set_text(start)

    def pair(self, tv, e, items):
        """a field and the list below it"""
        self.busy = False
        low = [x.lower() for x in items]

        def typed(*_):
            if self.busy:
                return
            self.busy = True
            t = e.get_text().strip().lower()
            i = low.index(t) if t in low else next((n for n, x in enumerate(low) if t and x.startswith(t)), -1)
            if i >= 0:
                tv.set_cursor(Gtk.TreePath(i))
                tv.scroll_to_cell(Gtk.TreePath(i), None, t not in low, 0, 0)
                if t not in low:
                    tv.get_selection().unselect_all()
            else:
                tv.get_selection().unselect_all()
            self.busy = False

        def chosen(sel):
            m, it = sel.get_selected()
            if it is not None and not self.busy:
                self.busy = True
                e.set_text(m[it][1])
                self.busy = False
        e.connect('changed', typed)
        tv.get_selection().connect('changed', chosen)
        tv.connect('row-activated', lambda *_: self.on_ok())
        tv.connect('map', lambda *_: GLib.idle_add(typed))
        typed()

    def look(self):
        on = self.value('line') not in (0, None)
        self.linecolor.set_sensitive(on); self.w['#lc'].set_sensitive(on)
        for a in self.looks:
            a.queue_draw()

    def draw_look(self, w, cr):
        W, H = 380, 65
        fill(cr, 0, 0, W, H, BLACK); fill(cr, 1, 1, W - 2, H - 2, WINDOW)
        if not hasattr(self, 'color'):
            return
        v = self.value
        size = number(v('size') or '') or 10
        t = self.data['text'] or v('font') or 'Times New Roman'
        if v('allcaps'):
            t = t.upper()
        lay = w.create_pango_layout(t)
        f = Pango.FontDescription()
        f.set_family(v('font') or 'Times New Roman')
        px = size * 96 / 72 * (0.58 if v('super') or v('sub') else 1)
        f.set_absolute_size(px * Pango.SCALE)
        f.set_weight(Pango.Weight.BOLD if 'Bold' in v('fstyle') else Pango.Weight.NORMAL)
        f.set_style(Pango.Style.ITALIC if 'Italic' in v('fstyle') else Pango.Style.NORMAL)
        lay.set_font_description(f)
        a = Pango.AttrList()
        by = number(v('spaceby') or '') or 0
        if v('spacing') in ('expanded', 'condensed') and by:
            a.insert(Pango.attr_letter_spacing_new(int((1 if v('spacing') == 'expanded' else -1) * by * 96 / 72 * Pango.SCALE)))
        if v('smallcaps'):
            a.insert(Pango.attr_variant_new(Pango.Variant.SMALL_CAPS))
        lay.set_attributes(a)
        wide, _h = lay.get_pixel_size()
        k = (v('scale') or 100) / 100
        base, low = lay.get_baseline() / Pango.SCALE, 38
        x = max(8, round((W - wide * k) / 2))
        up = (number(v('posby') or '') or 0) * 96 / 72 * {'raised': 1, 'lowered': -1}.get(v('position'), 0) + (size * 0.44 if v('super') else -size * 0.18 if v('sub') else 0)
        for a, b in ((2, 71), (W - 71, W - 2)):
            fill(cr, a, low, b - a, 1, BLACK)
        if v('hidden'):
            return
        c = self.color.v if self.color.v not in (None, -1) else 0
        ink = (c >> 16, c >> 8 & 255, c & 255) if c else BLACK             # automatic: white where the paper is black
        cr.save()
        cr.rectangle(1, 1, W - 2, H - 2); cr.clip()

        def put(dx, dy, col):
            cr.save()
            rgb(cr, col)
            cr.translate(x + dx, round(low - up - base) + dy); cr.scale(k, 1)
            PangoCairo.show_layout(cr, lay)
            cr.restore()
        if v('shadow'):
            put(1, 1, SHADOW)
        if v('emboss') or v('engrave'):
            d = 1 if v('emboss') else -1
            put(d, d, SHADOW); put(-d, -d, (224, 224, 224)); put(0, 0, WINDOW)
        elif v('outline'):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                put(dx, dy, ink)
            put(0, 0, WINDOW)
        else:
            put(0, 0, ink)
        line = v('line')
        if line not in (0, None):
            lc = self.linecolor.v if self.linecolor.v not in (None, -1) else c
            draw_line(cr, 1 if line == 'words' else line, x, round(low - up) + 2, round(wide * k), (lc >> 16, lc >> 8 & 255, lc & 255))
        for i in range((1 if v('strike') else 2 if v('dstrike') else 0)):
            fill(cr, x, round(low - up - px * 0.25) + 2 * i, round(wide * k), 1, ink)
        cr.restore()

    def right(self, v):
        c = v['changed']
        for i, k in enumerate(('color', 'linecolor')):
            v[k] = getattr(self, k).v
            if v[k] != self.first_colors[i]:
                c.append(k)
        i = picked(self.w['#moves']) if self.w['#moves'].get_selection().count_selected_rows() else None
        if i is not None and i != self.data['flash']:
            v['flash'] = i
            c.append('flash')
        if 'fstyle' in c:
            s = next((x for x in STYLES if x.lower() == v['fstyle'].strip().lower()), None)
            if s is None:
                return self.wrong('fstyle', 'This is not a valid font style.')
            v['fstyle'] = s
        if 'size' in c:
            try:
                n = float(v['size'])
            except ValueError:
                return self.wrong('size', 'This is not a valid number.')
            if not 1 <= n <= 1638:
                return self.wrong('size', 'The number must be between 1 and 1638.')
            v['size'] = round(n * 2) / 2
        if 'font' in c and not v['font'].strip():
            c.remove('font')
        for kind, field in (('spacing', 'spaceby'), ('position', 'posby')):
            if (kind in c or field in c) and v[kind] not in ('normal', None):
                if not self.measure(field, v, 'pt', 0, 1584):
                    return False
        return True

    def press_default(self):
        v = self.collect()
        v['changed'] = []
        try:
            size = float(v['size'])
        except ValueError:
            return self.wrong('size', 'This is not a valid number.')
        if not v['font'].strip() or v['fstyle'] not in STYLES or not 1 <= size <= 1638:
            return self.wrong('font', 'This is not a valid font style.')
        name = '%s, %g pt%s' % (v['font'], size, '' if v['fstyle'] == 'Regular' else ', ' + v['fstyle'])
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              text='Do you want to change the default font to %s?\nThis change will affect all new documents based on the NORMAL template.' % name)
        d.set_title(WORD)
        d.add_button('_No', Gtk.ResponseType.NO); d.add_button('_Yes', Gtk.ResponseType.YES)
        d.set_default_response(Gtk.ResponseType.YES)
        yes = d.run() == Gtk.ResponseType.YES
        d.destroy()
        if yes:
            say({'default': {'font': v['font'].strip(), 'size': size, 'fstyle': v['fstyle']}})
            self.destroy()


class ParagraphTabs(WordTabs):
    LETTERS = {'Indents and Spacing': 'I', 'Line and Page Breaks': 'P'}


class Paragraph(Sheet):
    title, W, H = 'Paragraph', 377, 338
    left, letters, tabs_class = ('tabs', '&Tabs...'), ParagraphTabs.LETTERS, ParagraphTabs

    def __init__(self, data, xid, keys):
        for k in ('left', 'right', 'by'):
            self.stepper(k, 0.1, '"', -22 if k != 'by' else 0, 22)
        for k in ('before', 'after'):
            self.stepper(k, 6, 'pt', 0, 1584)
        self.stops = None
        super().__init__(data, xid, keys)

    def content(self):
        see = [group(229, 'Preview', 7, 369), area('#look', 17, 238, 336, 90)]
        C, T = check, lambda k: 'turn_' + k
        return {
            'Indents and Spacing': [
                text(5, 34, 'Ali&gnment:'), combo('align', 95, 36, 73, [(0, 'Left'), (3, 'Centered'), (1, 'Right'), (2, 'Justified')]),
                text(208, 34, '&Outline level:'), combo('level', 293, 36, 72, [(0, 'Body text')] + [(n, 'Level %d' % n) for n in range(1, 10)]),
                group(54, 'Indentation', 5, 374), text(14, 75, '&Left:'), spin('left', 94, 74, 71, 0, 0, turn=T('left')), text(14, 99, '&Right:'), spin('right', 94, 98, 71, 0, 0, turn=T('right')),
                text(208, 70, '&Special:'), combo('special', 208, 91, 76, [('none', '(none)'), ('first', 'First line'), ('hanging', 'Hanging')]), text(293, 70, 'B&y:'),
                spin('by', 293, 90, 71, 0, 0, turn=T('by')),
                group(142, 'Spacing', 4, 372), text(14, 163, '&Before:'), spin('before', 94, 161, 71, 0, 0, turn=T('before')), text(14, 189, 'Aft&er:'), spin('after', 94, 187, 71, 0, 0, turn=T('after')),
                text(206, 164, 'Li&ne spacing:'),
                combo('spacing', 206, 185, 74, [('single', 'Single'), ('half', '1.5 lines'), ('double', 'Double'), ('least', 'At least'), ('exact', 'Exactly'), ('multiple', 'Multiple')]),
                text(290, 164, '&At:'), spin('at', 290, 184, 71, 0, 0, turn='turn_at')] + see,
            'Line and Page Breaks': [
                group(18, 'Pagination', 5, 374), C('widow', 14, 39, '&Widow/Orphan control'), C('keep', 14, 60, '&Keep lines together'), C('next', 200, 39, 'Keep with ne&xt'),
                C('break', 200, 60, 'Page &break before'), C('nonumber', 14, 96, '&Suppress line numbers'), C('nohyphen', 14, 117, '&Don\'t hyphenate')] + see}

    def page(self, name, content, W, H):
        p = super().page(name, content, W, H)
        self.looks = getattr(self, 'looks', []) + [self.w['#look']]
        return p

    def turn_at(self, d):
        kind = self.value('spacing')
        n = number(self.value('at'))
        if kind in ('least', 'exact'):
            self.w['at'].set_text(shown(max(0, (12 if n is None else n) + d), ' pt'))
        else:
            if kind != 'multiple':
                self.show_value('spacing', 'multiple')
            self.w['at'].set_text(shown(max(0.5, (3 if n is None else n) + d * 0.5), ''))

    def made(self):
        super().made()
        self.changed(['special'], self.indent)
        self.changed(['spacing'], self.spaced)
        self.w['by'].connect('changed', lambda e: self.show_value('special', 'first') if e.get_text() and self.value('special') in ('none', None) else None)
        self.changed([k for k in self.kind if k and k[0] not in '#!'], self.queue_draw)

    def indent(self):
        if self.value('special') == 'none':
            self.w['by'].set_text('')
        elif not self.w['by'].get_text():
            self.w['by'].set_text('0.5"')

    def spaced(self):
        k = self.value('spacing')
        self.w['at'].set_text({'least': '12 pt', 'exact': '12 pt', 'multiple': '3'}.get(k, ''))

    def draw_look(self, w, cr):
        W, H = 336, 90
        fill(cr, 0, 0, W, H, BLACK); fill(cr, 1, 1, W - 2, H - 2, WINDOW)
        v = self.value
        cr.save()
        cr.rectangle(1, 1, W - 2, H - 2); cr.clip()
        y = 8

        def lines(t, left, right, first, align, color, pitch, most):
            nonlocal y
            lay = w.create_pango_layout(t)
            f = Pango.FontDescription()
            f.set_family('Times New Roman')
            f.set_absolute_size(5.4 * Pango.SCALE)
            lay.set_font_description(f)
            lay.set_width(max(20, int(268 - left - right)) * Pango.SCALE)
            lay.set_wrap(Pango.WrapMode.WORD)
            lay.set_indent(int(first * Pango.SCALE))
            lay.set_alignment({3: Pango.Alignment.CENTER, 1: Pango.Alignment.RIGHT}.get(align, Pango.Alignment.LEFT))
            lay.set_justify(align == 2)
            rgb(cr, color)
            for i in range(min(most, lay.get_line_count())):
                l = lay.get_line_readonly(i)
                cr.move_to(25 + left + lay.index_to_pos(l.start_index).x / Pango.SCALE, y + 4)
                PangoCairo.show_layout_line(cr, l)
                y += pitch
        inch = lambda k: (number(v(k) or '', '"') or 0) * 45
        grey = (192, 192, 192)
        lines('Previous Paragraph ' * 30, 0, 0, 0, 0, grey, 6, 2)
        by = inch('by') * {'first': 1, 'hanging': -1}.get(v('special'), 0)
        left = inch('left') + (inch('by') if v('special') == 'hanging' else 0)
        n = number(v('at') or '')
        pitch = {'half': 9, 'double': 12, 'multiple': 6 * (n or 1), 'exact': (n or 12) / 2, 'least': max(6, (n or 0) / 2)}.get(v('spacing'), 6)
        y += (number(v('before') or '') or 0) / 2
        lines(self.data['text'] or 'Sample Text ' * 22, left, inch('right'), by, v('align'), BLACK, min(60, pitch), 4)
        y += (number(v('after') or '') or 0) / 2
        lines('Following Paragraph ' * 30, 0, 0, 0, 0, grey, 6, 3)
        cr.restore()

    def right(self, v):
        c = v['changed']
        for k, unit, lo, hi in (('left', '"', -22, 22), ('right', '"', -22, 22), ('before', 'pt', 0, 1584), ('after', 'pt', 0, 1584)):
            if k in c and not self.measure(k, v, unit, lo, hi):
                return False
        if 'special' in c or 'by' in c or 'left' in c:
            v['by'] = v['by'] if v['special'] in ('first', 'hanging') else '0'
            if not self.measure('by', v, '"', 0, 22):
                return False
        if ('spacing' in c or 'at' in c) and v['spacing'] in ('least', 'exact', 'multiple'):
            unit = '' if v['spacing'] == 'multiple' else 'pt'
            if not self.measure('at', v, unit, 0.06 if not unit else 0.7 if v['spacing'] == 'exact' else 0, 132 if not unit else 1584):
                return False
        if self.stops is not None:
            v.update(self.stops)
            c.append('stops')
        return True

    def press_tabs(self):
        """Word closes the box for this one; its OK does what both say"""
        v = self.collect()
        if not self.good(v):
            return
        self.hide()
        got = TabStops.open(self, {'values': {'at': '', 'default': self.data['default'], 'align': 'LEFT', 'leader': ''}, 'stops': self.data['stops']})
        if got is not None:
            self.stops = got
            v.update(got)
            v['changed'].append('stops')
            say({'ok': v})
        self.destroy()


class TabStops(Inner):
    title, W, H = 'Tabs', 332, 287

    def __init__(self, data, xid, keys):
        Sheet.stepper(self, 'default', 0.1, '"', 0.1, 22)
        super().__init__(data, xid, keys)

    measure = Sheet.measure

    def content(self):
        return [text(6, 17, '&Tab stop position:'), edit('at', 6, 35, 109), lst('#list', 12, 45, 103, 123), text(137, 22, 'De&fault tab stops:'), spin('default', 254, 22, 72, 0, 0, turn='turn_default'),
                group(45, 'Alignment', 125, 204), radio('align', 134, 60, '&Left', 'LEFT'), radio('align', 134, 78, '&Center', 'CENTER'), radio('align', 134, 97, '&Right', 'RIGHT'),
                radio('align', 238, 60, '&Decimal', 'DECIMAL'), radio('', 238, 78, '&Bar'),
                group(120, 'Leader', 125, 204), radio('leader', 134, 135, '&1 None', ''), radio('leader', 134, 153, '&2 .......', '.'), radio('leader', 238, 135, '&3 -------', '-'),
                radio('leader', 238, 153, '&4 ____', '_'), text(12, 186, 'Tab stops to be cleared:'), text(12, 201, '', 310, key='#gone'),
                btn('!set', 70, 225, 82, '&Set'), btn('!clear', 157, 225, 82, 'Cl&ear'), btn('!none', 246, 225, 81, 'Clear &All'), group(248, '', 0, 327),
                btn('!ok', 157, 270, 82, 'OK'), btn('!cancel', 246, 270, 81, 'Cancel')]

    def made(self):
        self.list = [list(x) for x in self.data['stops'] or []]
        self.gone, self.busy = [], False
        self.show_list(0 if self.list else -1)
        self.w['#list'].get_selection().connect('changed', lambda *_: self.chosen())
        self.chosen()

    def show_list(self, at):
        self.busy = True
        fill_list(self.w['#list'], [shown(x[0], '"') for x in self.list], at)
        if at < 0:
            self.w['#list'].get_selection().unselect_all()
        self.busy = False
        self.w['#gone'].set_text(self.gone if isinstance(self.gone, str) else ', '.join(shown(x, '"') for x in self.gone))

    def now(self):
        return picked(self.w['#list']) if self.w['#list'].get_selection().count_selected_rows() else -1

    def chosen(self):
        i = self.now()
        if self.busy or not 0 <= i < len(self.list):
            return
        x = self.list[i]
        self.w['at'].set_text(shown(x[0], '"')); self.show_value('align', x[1]); self.show_value('leader', x[2])

    def press_set(self, quiet=False):
        v = {'at': self.value('at')}
        if not v['at'].strip():
            return True
        if not self.measure('at', v, '"', -22, 22):
            return False
        n = round(v['at'], 2)
        self.list = sorted([x for x in self.list if abs(x[0] - n) > 0.005] + [[n, self.value('align'), self.value('leader') or '']])
        if not isinstance(self.gone, str):
            self.gone = [g for g in self.gone if g != n]
        self.show_list(next(i for i, x in enumerate(self.list) if x[0] == n))
        self.w['at'].grab_focus(); self.w['at'].select_region(0, -1)
        return True

    def press_clear(self):
        n = number(self.value('at'), '"')
        i = next((i for i, x in enumerate(self.list) if n is not None and abs(x[0] - n) < 0.006), -1)
        if i < 0:
            return
        if not isinstance(self.gone, str):
            self.gone.append(self.list[i][0])
        del self.list[i]
        self.w['at'].set_text('')
        self.show_list(min(i, len(self.list) - 1))
        self.chosen()

    def press_none(self):
        self.list, self.gone = [], 'All'
        self.w['at'].set_text('')
        self.show_list(-1)

    def good(self, v):
        if self.value('at').strip() and not (self.now() < 0 and isinstance(self.gone, str) and not self.value('at').strip()) and not self.press_set():
            return False
        if not self.measure('default', v, '"', 0.01, 22):
            return False
        v['stops'] = self.list
        return True


class PageTabs(WordTabs):
    LETTERS = {'Margins': 'M', 'Paper Size': 'S', 'Paper Source': 'P', 'Layout': 'L'}


PAPERS = [('Letter 8 1/2 x 11 in', 8.5, 11), ('Legal 8 1/2 x 14 in', 8.5, 14), ('Executive 7 1/4 x 10 1/2 in', 7.25, 10.5), ('A4 210 x 297 mm', 8.27, 11.69),
          ('A5 148 x 210 mm', 5.83, 8.27), ('B5 (JIS) 182 x 257 mm', 7.17, 10.12), ('Envelope #10 4 1/8 x 9 1/2 in', 4.13, 9.5), ('Envelope DL 110 x 220 mm', 4.33, 8.66),
          ('Envelope C5 162 x 229 mm', 6.38, 9.02), ('Envelope B5 176 x 250 mm', 6.93, 9.84), ('Envelope Monarch 3 7/8 x 7 1/2 in', 3.88, 7.5)]
LENGTHS = ('top', 'bottom', 'left', 'right', 'gutter', 'header', 'footer', 'width', 'height')


class PageSetup(Sheet):
    title, W, H = 'Page Setup', 435, 236
    wide = 76
    left, letters, tabs_class = ('default', '&Default...'), PageTabs.LETTERS, PageTabs

    def __init__(self, data, xid, keys):
        self.lines = None
        v = data['values']
        for k in LENGTHS:
            self.stepper(k, 0.1, '"', 0, 22)
        v.update({k: shown(v[k], '"') for k in LENGTHS})
        v.update(paper=self.paper(v), where=v['apply'], look3=v['apply'], look4=v['apply'], first='', other='')
        super().__init__(data, xid, keys)

    @staticmethod
    def paper(v):
        w, h = (number(v[k], '"') or 0 for k in ('width', 'height'))
        if v['turned']:
            w, h = h, w
        return next((i for i, (_t, a, b) in enumerate(PAPERS) if abs(a - w) < 0.02 and abs(b - h) < 0.02), -1)

    def content(self):
        d, T = self.data, lambda k: 'turn_' + k
        to = [('whole', 'Whole document')]
        if d['sections'] > 1:
            to.insert(0, ('section', 'This section'))
        if d['body']:
            to.append(('forward', 'This point forward'))
        see = lambda key: [box('', 230, 7, 197, 159, 'Preview'), area('#look', 232, 22, 192, 139), text(230, 184, 'Appl&y to:'), combo(key, 290, 184, 136, to)]
        spin_ = lambda k, x, y: spin(k, x, y, 71, 0, 0, turn=T(k))
        left, right = ('&Inside:', '&Outside:') if self.old['mirror'] else ('Le&ft:', 'Rig&ht:')
        self.tray = d['tray'] or 'Default tray (Automatically Select)'
        return {
            'Margins': [
                text(11, 20, '&Top:'), spin_('top', 75, 20), text(11, 44, '&Bottom:'), spin_('bottom', 75, 44), text(11, 68, left, key='#left'), spin_('left', 75, 69),
                text(11, 93, right, key='#right'), spin_('right', 75, 93), text(11, 117, 'G&utter:'), spin_('gutter', 75, 118),
                box('', 2, 131, 158, 65, 'From edge'), text(11, 153, 'He&ader:'), spin_('header', 75, 153), text(11, 179, 'Foote&r:'), spin_('footer', 75, 179),
                check('mirror', 12, 207, 'M&irror margins'), check('', 12, 223, '&2 pages per sheet')] + see('where') + [
                group(207, 'Gutter position', 230, 197), radio('gutterat', 237, 223, 'L&eft', 'left'), radio('gutterat', 301, 223, 'To&p', 'top', same=True)],
            'Paper Size': [
                text(8, 13, 'Pape&r size:'), combo('paper', 8, 32, 157, [(i, p[0]) for i, p in enumerate(PAPERS)] + [(-1, 'Custom size')]),
                text(8, 62, '&Width:'), spin_('width', 93, 62), text(8, 86, 'H&eight:'), spin_('height', 93, 87),
                box('', 8, 101, 157, 65, 'Orientation'), area('#turned', 24, 122, 31, 32), radio('turned', 69, 127, 'Portra&it', False), radio('turned', 69, 149, 'Lands&cape', True, same=True)]
                + see('apply'),
            'Paper Source': [
                text(8, 13, '&First page:'), lst('#first', 8, 22, 100, 139), text(118, 13, '&Other pages:'), lst('#other', 118, 22, 100, 139)] + see('look3'),
            'Layout': [
                text(8, 13, 'Section sta&rt:'), combo('start', 8, 32, 157, [('new', 'New page'), ('even', 'Even page'), ('odd', 'Odd page')]),
                box('', 8, 46, 157, 57, 'Headers and footers'), check('oddeven', 16, 70, 'Different &odd and even'), check('firstpage', 16, 88, 'Different &first page'),
                text(8, 117, '&Vertical alignment:'), combo('', 8, 136, 157, [('top', 'Top')], show='Top'), check('', 8, 161, 'S&uppress endnotes', off=True),
                btn('!numbers', 8, 184, 95, 'Line &Numbers...'), btn('!borders', 8, 211, 95, '&Borders...')] + see('look4')}

    def page(self, name, content, W, H):
        p = super().page(name, content, W, H)
        self.looks = getattr(self, 'looks', []) + [self.w['#look']]
        return p

    def made(self):
        d = self.data
        for k in ('#first', '#other'):
            fill_list(self.w[k], [self.tray])
        for k, on in (('header', d['head']), ('footer', d['foot']), ('mirror', d['single']), ('oddeven', (d['head'] or d['foot']) and d['single']), ('firstpage', d['head'] or d['foot'])):
            self.on(k, on)
        self.on('start', False)
        super().made()
        self.busy = False
        self.changed(['where', 'apply', 'look3', 'look4'], self.same)
        self.changed(['paper'], self.sized)
        self.changed(['width', 'height'], self.measured)
        self.changed(['turned'], self.turn_page)
        self.changed(['mirror'], self.named)
        self.changed([k for k in self.kind if k and k[0] not in '#!'], lambda: [a.queue_draw() for a in self.looks])

    def same(self):
        """Apply to stands on every page and is one answer"""
        if not self.busy:
            now = next((self.value(k) for k in ('where', 'apply', 'look3', 'look4') if self.value(k) != self.to), self.to)
            self.busy, self.to = True, now
            for k in ('where', 'apply', 'look3', 'look4'):
                self.show_value(k, now)
            self.busy = False

    @property
    def to(self):
        return getattr(self, '_to', self.old['apply'])

    @to.setter
    def to(self, v):
        self._to = v

    def sized(self):
        i = self.value('paper')
        if not self.busy and i is not None and i >= 0:
            self.busy = True
            _t, w, h = PAPERS[i]
            if self.value('turned'):
                w, h = h, w
            self.w['width'].set_text(shown(w, '"')); self.w['height'].set_text(shown(h, '"'))
            self.busy = False

    def measured(self):
        if not self.busy:
            self.busy = True
            self.show_value('paper', self.paper({k: self.value(k) for k in ('width', 'height', 'turned')}))
            self.busy = False

    def turn_page(self):
        """width and height change places, and the margins go round with the paper, as in Word"""
        on = self.value('turned')
        if self.busy or on == getattr(self, 'turned', self.old['turned']):
            return
        self.busy, self.turned = True, on
        v = {k: self.value(k) for k in LENGTHS}
        go = dict(top='left', bottom='right', left='bottom', right='top') if on else dict(left='top', right='bottom', bottom='left', top='right')
        go.update(width='height', height='width')
        for k, other in go.items():
            self.w[k].set_text(v[other])
        self.busy = False

    def named(self):
        a, b = ('_Inside:', '_Outside:') if self.value('mirror') else ('Le_ft:', 'Rig_ht:')
        self.w['#left'].set_text_with_mnemonic(a); self.w['#right'].set_text_with_mnemonic(b)

    def draw_turned(self, _w, cr):
        """a sheet with a letter on it, drawn"""
        on = self.value('turned')
        w, h = (31, 25) if on else (25, 31)
        x, y = 0, 3 if on else 0
        fill(cr, x, y, w, h, BLACK); fill(cr, x + 1, y + 1, w - 2, h - 2, WINDOW)
        for i in range(7):                                  # the turned corner
            fill(cr, x + w - 7 + i, y, 7 - i, 1, FACE) if i == 0 else fill(cr, x + w - 7 + i, y + i - 1, 7 - i, 1, FACE)
            fill(cr, x + w - 7 + i, y + i, 1, 1, BLACK)
        fill(cr, x + w - 7, y, 1, 7, BLACK); fill(cr, x + w - 7, y + 6, 7, 1, BLACK)
        cx, by = x + w // 2, y + h - 6
        for i in range(16):                                 # the letter A, thin on the left and thick on the right
            fill(cr, cx - 1 - i // 2, by - 15 + i, 1, 1, BLACK)
            fill(cr, cx - 1 + (i + 1) // 2, by - 15 + i, 3, 1, BLACK)
        fill(cr, cx - 5, by - 5, 9, 1, BLACK); fill(cr, cx - 10, by + 1, 5, 1, BLACK); fill(cr, cx + 4, by + 1, 7, 1, BLACK)

    def draw_look(self, w, cr):
        v = {k: number(self.value(k), '"') for k in LENGTHS}
        if None in v.values() or v['width'] <= 0 or v['height'] <= 0:
            return
        W, H = 192, 139
        pages = 2 if self.value('mirror') else 1
        k = min(131 / v['height'], (W - 16) / pages / v['width'])
        pw, ph = int(v['width'] * k), int(v['height'] * k)
        x0 = 47 + (101 - pw) // 2 if pages == 1 else (W - 2 * pw) // 2
        y = max(1, (133 - ph) // 2)
        for n in range(pages):
            x = x0 + n * (pw - 1)
            fill(cr, x + 2, y + 2, pw, ph, BLACK); fill(cr, x, y, pw, ph, BLACK); fill(cr, x + 1, y + 1, pw - 2, ph - 2, WINDOW)
        gut = v['gutter'] if self.value('gutterat') == 'left' else 0
        for n in range(pages):
            x = x0 + n * (pw - 1)
            inner, outer = v['left'] + gut, v['right']
            a, b = (outer, inner) if pages == 2 and n == 0 else (inner, outer)
            left, right = x + max(2, int(a * k)), x + pw - max(2, int(b * k))
            top, low = y + max(2, int((abs(v['top']) + v['gutter'] - gut) * k)), y + ph - max(2, int(abs(v['bottom']) * k))
            line = top
            while line < low and right - left > 6:          # paragraphs of four lines
                i = (line - top) // 4 % 5
                if i < 4:
                    fill(cr, left + (4 if i == 0 else 0), line, (right - left - (4 if i == 0 else 0)) if i < 3 else (right - left) // 3, 1, BLACK)
                line += 4

    def right(self, v):
        for k in LENGTHS:
            lo = 0.1 if k in ('width', 'height') else 0
            if k in v['changed']:
                if not self.measure(k, v, '"', lo, 22):
                    return False
            else:
                v[k] = number(v[k], '"')
        gut = v['gutter']
        if v['left'] + v['right'] + (gut if v['gutterat'] == 'left' else 0) > v['width'] - 0.5:
            return self.wrong('left', 'The settings for the left and right margins, column spacing, or paragraph indents are too large for the page width in some sections.')
        if abs(v['top']) + abs(v['bottom']) + (gut if v['gutterat'] == 'top' else 0) > v['height'] - 0.5:
            return self.wrong('top', 'The top/bottom margins are too large for the page height in some sections.')
        v['lines'], v['apply'] = self.lines, self.to
        v['changed'] = [k for k in v['changed'] if k in LENGTHS + ('mirror', 'turned', 'gutterat', 'oddeven', 'firstpage')]
        return True

    def press_numbers(self):
        got = LineNumbers.open(self, {'values': dict(self.lines or self.data['lines'])})
        if got is not None:
            self.lines = got

    def press_borders(self):
        say({'border': True})
        self.destroy()

    def press_default(self):
        v = self.collect()
        v['changed'] = list(LENGTHS)
        if not self.right(v):
            return
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              text='Do you want to change the default settings for page setup?\nThis change will affect all new documents based on the NORMAL template.')
        d.set_title(WORD)
        d.add_button('_No', Gtk.ResponseType.NO); d.add_button('_Yes', Gtk.ResponseType.YES)
        d.set_default_response(Gtk.ResponseType.YES)
        yes = d.run() == Gtk.ResponseType.YES
        d.destroy()
        if yes:
            say({'default': {k: v[k] for k in LENGTHS + ('mirror', 'turned')}})
            self.on_ok()


class LineNumbers(Inner):
    title, W, H = 'Line Numbers', 207, 224

    def content(self):
        return [check('on', 9, 16, 'Add &line numbering'), text(20, 42, 'Start &at:', off=True), spin('', 97, 42, 71, 0, 0, shown='1'), text(20, 68, 'From &text:'), spin('from', 97, 68, 71, 0, 0, turn='turn'),
                text(20, 94, 'Count &by:'), spin('by', 97, 94, 71, 1, 100), box('', 9, 107, 189, 78, 'Numbering'), radio('again', 18, 132, 'Restart each &page', 'page'),
                radio('', 18, 151, 'Restart each &section', 'section'), radio('again', 18, 170, '&Continuous', 'go', same=True), btn('!ok', 42, 206, 75, 'OK'), btn('!cancel', 124, 206, 75, 'Cancel')]

    def made(self):
        self.show_value('from', shown(self.old['from'], '"') if self.old['from'] else 'Auto')
        self.changed(['on'], self.links)
        self.links()

    def links(self):
        for k in ('from', 'by', 'again'):
            self.on(k, self.value('on'))

    def turn(self, d):
        n = (number(self.value('from'), '"') or 0) + d * 0.1
        self.w['from'].set_text(shown(n, '"') if n > 0.05 else 'Auto')

    def good(self, v):
        t = v['from'].strip().lower()
        n = 0 if t in ('', 'auto') else number(t, '"')
        if n is None or not 0 <= n <= 22:
            return self.wrong('from', 'This is not a valid measurement.')
        v['from'] = n or 0.2                                # Word's Auto: a quarter of an inch or less
        return True


class Tabs2(TabStops):
    """Format > Tabs: the box alone"""

    def on_ok(self):
        v = self.collect()
        if self.good(v):
            say({'ok': dict(v, changed=['stops'])})
            self.destroy()

    press_ok = on_ok
