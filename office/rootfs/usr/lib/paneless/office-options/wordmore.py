"""Still more boxes of Word 2000: Drop Cap, Footnote and Endnote, Bookmark, Caption, Cross-reference, Change Case, Table Properties (see boxes.py; the
work is done by Office, pythonpath/paneless_wordmore.py).  Drop Cap, the first page of Table Properties, Table Options and Footnote and Endnote were
measured in pictures of the original windows; the others follow Microsoft's descriptions."""
from boxes import (Box, Inner, btn, group, fill_list, picked, message, say, Gtk, Gdk, GLib, Pango, PangoCairo,
                   fill, edge, rgb, BLACK, FACE, SHADOW, HILIGHT, WINDOW)
from pages import text, check, radio, edit, combo, spin, lst, box, area
from wordboxes import WordTabs, number, shown, COLORS, RGB, WORD, GdkX11
from wordformat import Choice, More, OneSymbol, caption, GREY, dark, frame_ink

NUMBERS = [(4, '1, 2, 3, ...'), (1, 'a, b, c, ...'), (0, 'A, B, C, ...'), (3, 'i, ii, iii, ...'), (2, 'I, II, III, ...')]


def ask(owner, t, kind=Gtk.MessageType.QUESTION):
    d = Gtk.MessageDialog(transient_for=owner, modal=True, message_type=kind, text=t)
    d.set_title(WORD)
    d.add_button('_Yes', Gtk.ResponseType.YES); d.add_button('_No', Gtk.ResponseType.NO)
    d.set_default_response(Gtk.ResponseType.YES)
    yes = d.run() == Gtk.ResponseType.YES
    d.destroy()
    return yes


def tile(cr, x, y, w, h, on):
    """a white picture with a sunken edge, the chosen one with a blue frame"""
    fill(cr, x, y, w, h, WINDOW)
    edge(cr, x, y, w, h, 'sunken')
    if on:
        for d in range(2):
            for q in ((3 + d, 3 + d, w - 6 - 2 * d, 1), (3 + d, h - 4 - d, w - 6 - 2 * d, 1), (3 + d, 3 + d, 1, h - 6 - 2 * d), (w - 4 - d, 3 + d, 1, h - 6 - 2 * d)):
                fill(cr, x + q[0], y + q[1], q[2], q[3], frame_ink())


def letter(w, cr, t, font, px, x, y, color=BLACK):
    lay = w.create_pango_layout(t)
    d = Pango.FontDescription()
    d.set_family(font)
    d.set_absolute_size(px * Pango.SCALE)
    lay.set_font_description(d)
    rgb(cr, color)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lay)
    return lay.get_pixel_size()


class Pictures(More):
    """boxes with one row of pictures: TILES = (area, [(x, y)], size, [text], [middle of the text])"""
    def tiles(self, key, places, size, names, below, paint, at, changed=None):
        def draw(cr, i, on):
            x, y = places[i]
            tile(cr, x, y, size, size, on)
            cr.save()
            cr.rectangle(x + 2, y + 2, size - 4, size - 4); cr.clip()
            cr.translate(x, y)
            paint(cr, i)
            cr.restore()
            caption(self, cr, names[i], x + size / 2 - 2, y + below, i in c.off)
        c = Choice(self, [(x, y, size, size) for x, y in places], draw, at, 1, changed, self.on_ok)
        c.names = names
        self.rows_ = getattr(self, 'rows_', []) + [c]
        return c

    def pictures(self):
        out = {}
        for c in self.rows_:
            if c.get_mapped():
                for i, t in enumerate(c.names):
                    if i not in c.off:
                        out[t[t.index('&') + 1].lower()] = lambda c=c, i=i: (c.grab_focus(), c.choose(i))
        return out


# ---- Drop Cap

class DropCap(Pictures):
    title, W, H = 'Drop Cap', 229, 258

    def __init__(self, data, xid, keys):
        self.stepper('gap', 0.1, '"', 0, 22)
        super().__init__(data, xid, keys)

    def content(self):
        return [group(11, 'Position', 5, 220), area('#where', 19, 21, 190, 70), group(106, 'Options', 5, 220), text(12, 124, '&Font:'),
                combo('font', 12, 142, 211, [(f, f) for f in self.data['fonts']]), text(12, 172, '&Lines to drop:'), spin('lines', 152, 171, 71, 1, 10),
                text(12, 198, 'Distance from te&xt:'), spin('gap', 152, 197, 71, 0, 0, turn='turn_gap'), area('#rule', 5, 219, 220, 2),
                btn('!ok', 55, 241, 80, 'OK'), btn('!cancel', 144, 241, 80, 'Cancel')]

    def draw_rule(self, _w, cr):
        fill(cr, 0, 0, 220, 1, SHADOW); fill(cr, 0, 1, 220, 1, HILIGHT)

    def area(self, key, o):
        if key == '#where':
            self.where = self.tiles(key, [(0, 0), (65, 0), (131, 0)], 53, ('&None', '&Dropped', 'In &Margin'), 62, self.paint, 1 if self.data['on'] else 0, self.placed)
            self.where.off = {2}                                # LibreOffice has no initial beside the text
            return self.where
        return super().area(key, o)

    def paint(self, cr, i):
        if i == 0:
            letter(self, cr, 'w', 'Times New Roman', 10, 8, 3)
            for r in range(6):
                fill(cr, 8 if r else 17, 10 + 6 * r, 37 if r else 28, 4, GREY)
        else:
            letter(self, cr, 'W', 'Times New Roman', 22, 8, 2)
            x = 33
            for r in range(6):
                a = x if i == 2 or r < 3 else 8
                fill(cr, a, 10 + 6 * r, 45 - a, 4, GREY)

    def made(self):
        super().made()
        self.first_ = self.where.at
        self.placed(self.where.at)

    def placed(self, i):
        for k in ('font', 'lines', 'gap'):
            self.on(k, i > 0)

    def right(self, v):
        if self.where.at != self.first_:
            v['changed'].append('where')
        v['where'] = self.where.at
        return self.where.at == 0 or self.measure('gap', v, '"', 0, 22)


# ---- Footnote and Endnote

class Footnote(More):
    title, W, H = 'Footnote and Endnote', 247, 205

    def content(self):
        d = self.data
        ends = {k: '%s, ...' % ', '.join(dict(NUMBERS).get(d[k], '1, 2, 3, ...').split(', ')[:3]) for k in ('foot', 'end')}
        self.marks = ends
        return [group(14, 'Insert', 5, 237), radio('kind', 15, 31, '&Footnote', 'foot'), radio('kind', 15, 53, '&Endnote', 'end'),
                text(138, 31, d['footplace'], 100, key='#place'), text(138, 53, 'End of document', 100), group(83, 'Numbering', 5, 237),
                radio('mark', 15, 101, '&AutoNumber', 'auto'), radio('mark', 15, 121, '&Custom mark:', 'own'), text(138, 101, ends['foot'], 100, key='#auto'), edit('own', 139, 121, 93),
                btn('!symbol', 158, 146, 75, '&Symbol...'), area('#rule', 5, 170, 237, 2), btn('!ok', 6, 189, 75, 'OK'), btn('!cancel', 87, 189, 75, 'Cancel'), btn('!options', 168, 189, 75, '&Options...')]

    def draw_rule(self, _w, cr):
        fill(cr, 0, 0, 237, 1, SHADOW); fill(cr, 0, 1, 237, 1, HILIGHT)

    def made(self):
        super().made()
        self.changed(['kind'], lambda: self.w['#auto'].set_text(self.marks[self.value('kind')]))
        self.w['own'].connect('changed', lambda e: e.get_text() and self.show_value('mark', 'own'))

    def press_symbol(self):
        got = OneSymbol.open(self, {'values': {'font': ''}, 'fonts': self.data['fonts'], 'normal': self.data['normal'], 'keys': {}})
        if got is not None:
            self.w['own'].set_text(got['char'])
            self.font = got['font']

    font = ''

    def right(self, v):
        if v['mark'] == 'own' and not v['own'].strip():
            return self.wrong('own', 'You must type a custom mark.')
        v['font'] = self.font if v['mark'] == 'own' else ''
        v['notes'] = self.notes
        return True

    notes = None

    def press_options(self):
        d = dict(self.data['notes'], **(self.notes or {}))
        got = NoteOptions.open(self, {'values': d, 'tab': 'All Endnotes' if self.value('kind') == 'end' else 'All Footnotes'})
        if got is not None:
            self.notes = got
            self.marks = {'foot': dict(NUMBERS)[got['f_type']], 'end': dict(NUMBERS)[got['e_type']]}
            self.w['#auto'].set_text(self.marks[self.value('kind')])
            self.w['#place'].set_text('End of document' if got['f_place'] == 'end' else 'Bottom of page')


class NoteTabs(WordTabs):
    LETTERS = {'All Footnotes': 'F', 'All Endnotes': 'E'}


class NoteOptions(Inner, More):
    title, W, H = 'Note Options', 262, 178
    letters, tabs_class = NoteTabs.LETTERS, NoteTabs

    def content(self):
        out = {}
        for k, name, places in (('f', 'All Footnotes', [('page', 'Bottom of page'), ('end', 'End of document')]), ('e', 'All Endnotes', [('end', 'End of document')])):
            c = [text(9, 18, '&Place at:'), combo(k + '_place', 96, 18, 156, places), text(9, 46, '&Number format:'), combo(k + '_type', 96, 46, 156, NUMBERS),
                 text(9, 74, '&Start at:'), spin(k + '_start', 96, 74, 60, 1, 9999), text(9, 100, 'Numbering:'),
                 radio(k + '_again' if k == 'f' else '', 96, 100, '&Continuous', 'go')]
            c += [radio('f_again' if k == 'f' else '', 96, 119, 'Restart each se&ction', 'chapter'), radio('f_again' if k == 'f' else '', 96, 138, '&Restart each page', 'page')]
            out[name] = c
        return out

    def made(self):
        super().made()
        self.tabs.show_all()                                    # a page that is not shown yet can not be chosen
        self.tabs.choose(self.data['tab'])

    def good(self, v):
        for k in 'fe':
            t = str(v[k + '_start'])
            if not t.isdigit() or not 1 <= int(t) <= 9999:
                return self.wrong(k + '_start', 'The number must be between 1 and 9999.')
            v[k + '_start'] = int(t)
        return True


# ---- Bookmark

class Bookmark(More):
    title, W, H = 'Bookmark', 330, 246

    def content(self):
        return [text(7, 14, '&Bookmark name:'), edit('name', 7, 32, 236), lst('#list', 7, 43, 236, 140), text(7, 200, 'Sort by:'), radio('sort', 58, 200, '&Name', 'name'), radio('sort', 124, 200, '&Location', 'place'),
                check('hidden', 7, 224, '&Hidden bookmarks'), btn('!add', 249, 32, 75, '&Add'), btn('!delete', 249, 59, 75, '&Delete'), btn('!goto', 249, 86, 75, '&Go To'), btn('!cancel', 249, 229, 75, 'Cancel')]

    def made(self):
        super().made()
        self.marks, self.busy = self.data['marks'], False
        tv, e = self.w['#list'], self.w['name']
        fill_list(tv, [], 0)
        self.rows()
        tv.get_selection().connect('changed', self.chosen)
        tv.connect('row-activated', lambda *_: self.press_goto())
        e.connect('changed', self.typed)
        self.changed(['sort', 'hidden'], self.rows)
        self.w['!add'].grab_default()
        self.typed()

    def rows(self):
        self.names = [m for m in (sorted(self.marks, key=str.lower) if self.value('sort') == 'name' else self.marks) if self.value('hidden') or not m.startswith('_')]
        self.busy = True
        fill_list(self.w['#list'], self.names, self.names.index(self.value('name')) if self.value('name') in self.names else -1)
        if self.value('name') not in self.names:
            self.w['#list'].get_selection().unselect_all()
        self.busy = False

    def chosen(self, sel):
        if not self.busy and sel.count_selected_rows():
            self.busy = True
            self.w['name'].set_text(self.names[picked(self.w['#list'])])
            self.busy = False
            self.typed()

    def typed(self, *_):
        t = self.value('name')
        good = bool(t) and (t[0].isalpha() or t[0] == '_') and all(c.isalnum() or c == '_' for c in t) and len(t) <= 40
        have = t in self.marks
        self.w['!add'].set_sensitive(good and not self.data['locked'])
        self.w['!delete'].set_sensitive(have and not self.data['locked'])
        self.w['!goto'].set_sensitive(have)
        if not self.busy:
            self.rows()

    def press_add(self):
        say({'ok': {'act': 'add', 'name': self.value('name')}})
        self.destroy()

    def on_ok(self):
        if self.w['!add'].get_sensitive():
            self.press_add()

    def press_goto(self):
        say({'ask': {'act': 'goto', 'name': self.value('name')}})
        self.w['!cancel'].set_label('Close')

    def press_delete(self):
        say({'ask': {'act': 'delete', 'name': self.value('name')}})
        self.w['!cancel'].set_label('Close')

    def told(self, m):
        if 'marks' in m:
            self.marks = m['marks']
            self.w['name'].set_text('')
            self.rows()


# ---- Change Case

class ChangeCase(Box):
    title, W, H = 'Change Case', 190, 153
    CASES = (('ToSentenceCase', '&Sentence case.'), ('ToLower', '&lowercase'), ('ToUpper', '&UPPERCASE'), ('ToTitleCase', '&Title Case'), ('ToToggleCase', 't&OGGLE cASE'))

    def content(self):
        return [radio('case', 14, 17 + 20 * i, t, v) for i, (v, t) in enumerate(self.CASES)] + [btn('!ok', 27, 134, 75, 'OK'), btn('!cancel', 109, 134, 75, 'Cancel')]


# ---- Caption

class Caption(More):
    title, W, H = 'Caption', 340, 178
    BUILT = ('Equation', 'Figure', 'Table')

    def content(self):
        return [text(7, 14, '&Caption:'), edit('text', 7, 32, 326), group(58, 'Options', 5, 329), text(14, 77, '&Label:'), combo('label', 68, 77, 166, [(x, x) for x in self.data['labels']]),
                text(14, 104, '&Position:'), combo('place' if self.data['item'] else '', 68, 104, 166, [('above', 'Above selected item'), ('below', 'Below selected item')], **({} if self.data['item'] else {'shown': 'Below selected item'})),
                btn('!new', 241, 77, 92, '&New Label...'), btn('!drop', 241, 104, 92, '&Delete Label'), btn('!numbering', 241, 131, 92, 'N&umbering...'),
                btn('', 7, 160, 92, '&AutoCaption...'), btn('!ok', 176, 160, 75, 'OK'), btn('!cancel', 258, 160, 75, 'Cancel')]

    def made(self):
        super().made()
        self.numbers = self.data['numbers']
        self.last = self.head()
        self.w['text'].set_text(self.last)
        self.connect('map-event', lambda *_: GLib.idle_add(lambda: self.w['text'].set_position(-1) and False))      # the text is not chosen
        self.changed(['label'], self.labelled)
        self.labelled()
        self.w['!drop'].set_sensitive(self.value('label') not in self.BUILT)

    def head(self):
        k = self.value('label')
        n = self.numbers.get(k) or {'next': 1, 'type': 4}
        return '%s %s%s' % (k, n.get('chapter', ''), roman(n['next'], n['type']))

    def labelled(self):
        t, new = self.value('text'), self.head()
        self.w['text'].set_text(new + t[len(self.last):] if t.startswith(self.last) else new)
        self.last = new
        self.w['text'].set_position(-1)
        self.w['!drop'].set_sensitive(self.value('label') not in self.BUILT)

    def press_new(self):
        got = NewLabel.open(self, {'values': {'label': ''}})
        if got is not None and got['label'].strip():
            t = got['label'].strip()
            cb = self.w['label']
            if t not in cb._values:
                cb._values.append(t)
                cb.append_text(t)
            cb.set_active(cb._values.index(t))

    def press_drop(self):
        cb = self.w['label']
        i = cb.get_active()
        self.gone = getattr(self, 'gone', []) + [cb._values.pop(i)]
        cb.remove(i)
        cb.set_active(0)

    def press_numbering(self):
        k = self.value('label')
        n = self.numbers.get(k) or {'next': 1, 'type': 4}
        got = CaptionNumbering.open(self, {'values': {'type': n['type'], 'with': bool(n.get('level')), 'level': n.get('level') or 1, 'sep': n.get('sep') or '-'}, 'chapters': self.data['chapters']})
        if got is not None:
            c = self.data['chapters'].get(str(got['level']), '0')
            self.numbers[k] = dict(n, type=got['type'], level=got['level'] if got['with'] else 0, sep=got['sep'], chapter=c + got['sep'] if got['with'] else '')
            self.labelled()

    def right(self, v):
        t = v['text']
        head = self.last
        v['before'], v['after'] = ('', t[len(head):]) if t.startswith(head) else (None, t)
        v['number'] = self.numbers.get(v['label']) or {'next': 1, 'type': 4}
        v['gone'] = getattr(self, 'gone', [])
        return True


def roman(n, kind):
    if kind in (0, 1):
        t = chr(65 + (n - 1) % 26) * ((n - 1) // 26 + 1)
        return t if kind == 0 else t.lower()
    if kind in (2, 3):
        t = ''
        for v, s in ((1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'), (90, 'XC'), (50, 'L'), (40, 'XL'), (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')):
            while n >= v:
                t, n = t + s, n - v
        return t if kind == 2 else t.lower()
    return str(n)


class NewLabel(Inner):
    title, W, H = 'New Label', 240, 88

    def content(self):
        return [text(7, 14, '&Label:'), edit('label', 7, 32, 226), btn('!ok', 76, 69, 75, 'OK'), btn('!cancel', 158, 69, 75, 'Cancel')]


class CaptionNumbering(Inner):
    title, W, H = 'Caption Numbering', 280, 150

    def content(self):
        return [text(7, 17, '&Format:'), combo('type', 118, 17, 155, NUMBERS), check('with', 7, 44, 'Include &chapter number'), text(20, 68, 'Chapter starts with &style:', key='#a'),
                combo('level', 150, 68, 123, [(i, 'Heading %d' % i) for i in range(1, 10)]), text(20, 94, 'Use s&eparator:', key='#b'),
                combo('sep', 150, 94, 123, [('-', '-   (hyphen)'), ('.', '.   (period)'), (':', ':   (colon)'), ('\u2014', '\u2014   (em-dash)'), ('\u2013', '\u2013   (en-dash)')]),
                btn('!ok', 117, 131, 75, 'OK'), btn('!cancel', 198, 131, 75, 'Cancel')]

    def made(self):
        def follow():
            for k in ('level', 'sep', '#a', '#b'):
                self.w[k].set_sensitive(bool(self.value('with')))
        self.changed(['with'], follow)
        follow()


# ---- Cross-reference

class CrossReference(More):
    title, W, H = 'Cross-reference', 392, 306

    def content(self):
        return [text(7, 14, 'Reference &type:'), combo('type', 7, 32, 184, [(t, t) for t in self.data['types']]), text(200, 14, 'Insert &reference to:'), combo('part', 200, 32, 185, [(0, '')]),
                check('', 7, 60, 'Insert as &hyperlink', on=True), check('', 200, 60, 'I&nclude above/below'), text(7, 84, 'For &which numbered item:', 250, key='#which'), lst('#list', 7, 94, 378, 172),
                btn('!ok', 228, 288, 75, '&Insert'), btn('!cancel', 310, 288, 75, 'Cancel')]

    def __init__(self, data, xid, keys):
        data['values'].update(type=data['types'][0], part=0)
        super().__init__(data, xid, keys)

    def made(self):
        super().made()
        self.set_modal(False)
        self.set_skip_taskbar_hint(True)
        fill_list(self.w['#list'], [], 0)
        self.changed(['type'], self.typed)
        self.w['#list'].connect('row-activated', lambda *_: self.press_ok())
        self.typed()

    def typed(self):
        t = self.value('type')
        d = self.data['kinds'][t]
        cb = self.w['part']
        cb.remove_all()
        cb._values = [v for v, _n in d['parts']]
        for _v, n in d['parts']:
            cb.append_text(n)
        cb.set_active(0)
        self.w['#which'].set_text('For which %s:' % (t[0].lower() + t[1:] if t in ('Numbered item', 'Heading', 'Bookmark', 'Footnote', 'Endnote') else 'caption'))
        fill_list(self.w['#list'], [n for _k, n in d['items']], 0)
        self.w['!ok'].set_sensitive(bool(d['items']) and not self.data['locked'])

    def on_ok(self):
        t, i = self.value('type'), picked(self.w['#list'])
        if 0 <= i < len(self.data['kinds'][t]['items']):
            say({'ask': {'act': 'insert', 'type': t, 'item': self.data['kinds'][t]['items'][i][0], 'part': self.value('part')}})
            self.w['!cancel'].set_label('Close')

    press_ok = on_ok

    def told(self, m):
        if 'front' in m:
            self.present_with_time(GdkX11.x11_get_server_time(self.get_window()))
        if 'kinds' in m:
            self.data['kinds'] = m['kinds']
        if 'quit' in m:
            self.destroy()


# ---- Table Properties

class TableTabs(WordTabs):
    LETTERS = {'Table': 'T', 'Row': 'R', 'Column': 'u', 'Cell': 'e'}


class TableProperties(Pictures):
    title, W, H = 'Table Properties', 335, 319
    letters, tabs_class, wide = TableTabs.LETTERS, TableTabs, 74

    def __init__(self, data, xid, keys):
        for k in ('t_width', 't_indent', 'r_height', 'c_width', 'e_width'):
            self.stepper(k, 0.1, '"', 0, 22)
        self.data = data
        self.rows_all, self.cols_all = data['rows'], data['cols']
        self.row, self.col = data['row'], data['col']
        super().__init__(data, xid, keys)

    def content(self):
        units = [('in', 'Inches'), ('%', 'Percent')]
        more = [btn('!options', 255, 301, 75, '&Options...')]
        pages = {'Table': [group(13, 'Size', 2, 330), check('t_on', 11, 34, 'Preferred &width:'), spin('t_width', 113, 34, 57, 0, 0, turn='step_width'), text(192, 34, '&Measure in:'), combo('t_unit', 255, 34, 75, units),
                           group(58, 'Alignment', 2, 330), area('#align', 12, 71, 215, 74), text(242, 79, '&Indent from left:'), spin('t_indent', 255, 101, 75, 0, 0, turn='turn_t_indent'),
                           group(162, 'Text wrapping', 2, 330), area('#wrap', 12, 175, 215, 74), btn('', 255, 238, 75, '&Positioning...'), area('#rule', 2, 260, 330, 2),
                           btn('!borders', 122, 301, 127, '&Borders and Shading...'), btn('!options', 255, 301, 75, '&Options...')],
                 'Row': [group(13, 'Size', 2, 330), text(11, 32, '', 200, key='#row'), check('r_on', 24, 54, '&Specify height:'), spin('r_height', 124, 54, 60, 0, 0, turn='turn_r_height'), text(192, 54, 'Row height &is:'),
                         combo('r_kind', 264, 54, 66, [('least', 'At least'), ('exact', 'Exactly')]), group(84, 'Options', 2, 330), check('r_split', 11, 104, 'Allow row to brea&k across pages'),
                         check('r_head', 11, 125, 'Repeat as &header row at the top of each page'), btn('!before', 11, 158, 104, '&Previous Row'), btn('!after', 121, 158, 104, '&Next Row')],
                 'Column': [group(13, 'Size', 2, 330), text(11, 32, '', 200, key='#col'), check('', 24, 54, 'Preferred &width:', on=True), spin('c_width', 131, 54, 57, 0, 0, turn='turn_c_width'), text(196, 54, '&Measure in:', off=True),
                            combo('', 262, 54, 68, (), shown='Inches'), btn('!left', 11, 90, 114, '&Previous Column'), btn('!right', 131, 90, 104, '&Next Column')],
                 'Cell': [group(13, 'Size', 2, 330), check('', 11, 34, 'Preferred &width:', on=True), spin('', 113, 34, 57, 0, 0, turn='turn_e_width', shown=''), text(192, 34, '&Measure in:', off=True), combo('', 255, 34, 75, (), shown='Inches'),
                          group(58, 'Vertical alignment', 2, 330), area('#vert', 12, 71, 215, 74)]}
        return pages

    def draw_rule(self, _w, cr):
        fill(cr, 0, 0, 330, 1, SHADOW); fill(cr, 0, 1, 330, 1, HILIGHT)

    def area(self, key, o):
        three = [(0, 0), (79, 0), (159, 0)]
        if key == '#align':
            self.align = self.tiles(key, three, 53, ('&Left', '&Center', 'Rig&ht'), 65, lambda cr, i: self.page_picture(cr, (11, 18, 24)[i], (8, 18)[0], [(0, 0), (0, 0)], i), self.data['align'], self.aligned)
            return self.align
        if key == '#wrap':
            self.wrap = self.tiles(key, three[:2], 53, ('&None', '&Around'), 65, lambda cr, i: self.page_picture(cr, 11, 8, None, 3 + i), 0)
            self.wrap.off = {1}                                 # a table with text around it: LibreOffice needs a frame for that
            return self.wrap
        if key == '#vert':
            self.vert = self.tiles(key, three, 53, ('To&p', '&Center', '&Bottom'), 65, self.cell_picture, self.data['vert'])
            return self.vert
        return super().area(key, o)

    def page_picture(self, cr, x, _y, _z, i):
        """a small table in a small text"""
        ink = SHADOW
        for r in range(9):
            y = 12 + 3 * r
            if r < 6:
                if i in (0, 4):
                    fill(cr, x + 21, y, 42 - x - 21, 1, ink)
                elif i == 1:
                    fill(cr, 11, y, x - 13, 1, ink); fill(cr, x + 21, y, 42 - x - 21, 1, ink)
                elif i == 2:
                    fill(cr, 11, y, x - 13, 1, ink)
            else:
                fill(cr, 11, y + 1, 31 if r < 8 else 20, 1, ink)
        for q in ((x, 12, 19, 2), (x, 28, 19, 2), (x, 12, 2, 18), (x + 17, 12, 2, 18), (x, 20, 19, 1), (x + 9, 12, 1, 18)):
            fill(cr, *q, BLACK)

    def cell_picture(self, cr, i):
        for q in ((9, 10, 33, 1), (9, 41, 33, 1), (9, 10, 1, 32), (41, 10, 1, 32)):
            fill(cr, *q, BLACK)
        for r in range(4):
            fill(cr, 13, (13, 21, 29)[i] + 3 * r, 25 if r < 3 else 14, 1, SHADOW)

    def made(self):
        super().made()
        self.first_ = (self.align.at, self.vert.at)
        self.opts = None
        self.changed(['t_on'], self.sized)
        self.changed(['t_unit'], self.unit)
        self.changed(['r_on'], self.rowed)
        self.was_unit = self.value('t_unit')
        self.sized(); self.aligned(self.align.at); self.line_now(); self.column_now()

    def sized(self):
        for k in ('t_width', 't_unit'):
            self.on(k, bool(self.value('t_on')))
        if self.value('t_on') and self.w['t_width'].get_text() in ('', '0"'):
            self.w['t_width'].set_text(shown(self.data['wide'], '"') if self.value('t_unit') == 'in' else '100%')

    def unit(self):
        u, t = self.value('t_unit'), self.value('t_width')
        n = number(t.rstrip('%'), '"')
        if u != self.was_unit and n is not None:
            room = self.data['room']
            self.w['t_width'].set_text(shown(n / room * 100, '%') if u == '%' else shown(n / 100 * room, '"'))
        self.was_unit = u

    def step_width(self, d):
        pc = self.value('t_unit') == '%'
        n = number(self.value('t_width').rstrip('%'), '"') or 0
        self.w['t_width'].set_text(shown(max(0, n + d * (1 if pc else 0.1)), '%' if pc else '"'))

    def aligned(self, i):
        self.on('t_indent', i == 0)
        if i:
            self.w['t_indent'].set_text('0"')

    # -- rows
    def line_now(self):
        r = self.rows_all[self.row]
        self.w['#row'].set_text('Row %d:' % (self.row + 1))
        for k in ('on', 'split', 'head'):
            self.w['r_' + k].set_active(bool(r[k]))
        self.show_value('r_kind', r['kind'])
        self.w['r_height'].set_text(shown(r['height'], '"') if r['on'] else '0"')
        self.w['!before'].set_sensitive(self.row > 0); self.w['!after'].set_sensitive(self.row < len(self.rows_all) - 1)
        self.on('r_head', self.row <= max([i for i, x in enumerate(self.rows_all) if x['head']], default=-1) + 1)
        self.rowed()

    def rowed(self):
        for k in ('r_height', 'r_kind'):
            self.on(k, bool(self.value('r_on')))

    def keep_row(self):
        v = {'r_height': self.value('r_height')}
        if self.value('r_on') and not self.measure('r_height', v, '"', 0, 22):
            return False
        r = self.rows_all[self.row]
        new = {'on': self.value('r_on'), 'kind': self.value('r_kind'), 'split': self.value('r_split'), 'head': self.value('r_head'), 'height': v['r_height'] if self.value('r_on') else r['height']}
        if new['on'] and shown(new['height'], '') == shown(r['height'], ''):
            new['height'] = r['height']
        if any(new[k] != r[k] for k in new):
            self.rows_all[self.row] = dict(new, changed=True)
        return True

    def press_before(self, d=-1):
        if self.keep_row():
            self.row += d
            self.line_now()

    def press_after(self):
        self.press_before(1)

    # -- columns
    def column_now(self):
        self.w['#col'].set_text('Column %d:' % (self.col + 1))
        c = self.cols_all
        self.w['c_width'].set_text(shown(c[self.col], '"') if c else '')
        self.on('c_width', bool(c))
        self.w['!left'].set_sensitive(self.col > 0); self.w['!right'].set_sensitive(self.col < len(c) - 1)

    def keep_col(self):
        if not self.cols_all:
            return True
        v = {'c_width': self.value('c_width')}
        if not self.measure('c_width', v, '"', 0.1, 22):
            return False
        if shown(v['c_width'], '') != shown(self.cols_all[self.col], ''):
            self.cols_all[self.col] = v['c_width']
            self.cols_new = True
        return True

    cols_new = False

    def press_left(self, d=-1):
        if self.keep_col():
            self.col += d
            self.column_now()

    def press_right(self):
        self.press_left(1)

    def press_options(self):
        got = TableOptions.open(self, {'values': {k: shown(x, '"') for k, x in (self.opts or self.data['margins']).items()}})
        if got is not None:
            self.opts = {k: got[k] for k in ('top', 'bottom', 'left', 'right')}

    def press_borders(self):
        self.borders = True
        self.on_ok()

    borders = False

    def right(self, v):
        c = v['changed']
        if not self.keep_row() or not self.keep_col():
            return False
        if v['t_on']:
            t = v['t_width']
            pc = v['t_unit'] == '%'
            v['t_width'] = t.replace('%', '"') if pc else t
            if not self.measure('t_width', v, '"', 1 if pc else 0.1, 600 if pc else 22):
                return False
            if t != self.start['t_width'] and 't_width' not in c:
                c.append('t_width')
        if self.align.at == 0 and not self.measure('t_indent', v, '"', -22, 22):
            return False
        v.update(align=self.align.at, vert=self.vert.at, rows=self.rows_all, cols=self.cols_all if self.cols_new else None, margins=self.opts, borders=self.borders)
        if self.align.at != self.first_[0]:
            c.append('align')
        if self.vert.at != self.first_[1]:
            c.append('vert')
        return True


class TableOptions(Inner, More):
    title, W, H = 'Table Options', 285, 234

    def __init__(self, data, xid, keys):
        for k in ('top', 'bottom', 'left', 'right'):
            self.stepper(k, 0.01, '"', 0, 22)
        super().__init__(data, xid, keys)

    def content(self):
        return [group(12, 'Default cell margins', 5, 273), text(13, 37, '&Top:'), spin('top', 72, 37, 73, 0, 0, turn='turn_top'), text(13, 61, '&Bottom:'), spin('bottom', 72, 61, 73, 0, 0, turn='turn_bottom'),
                text(157, 37, '&Left:'), spin('left', 203, 37, 73, 0, 0, turn='turn_left'), text(157, 61, '&Right:'), spin('right', 203, 61, 73, 0, 0, turn='turn_right'),
                group(96, 'Default cell spacing', 5, 273), check('', 13, 115, 'Allow &spacing between cells'), spin('', 203, 115, 73, 0, 0, shown='0"'),
                group(146, 'Options', 5, 273), check('', 13, 165, 'Automatically resi&ze to fit contents'), btn('!ok', 122, 215, 75, 'OK'), btn('!cancel', 203, 215, 75, 'Cancel')]

    def good(self, v):
        return all(self.measure(k, v, '"', 0, 22) for k in ('top', 'bottom', 'left', 'right'))


# ---- Background

class Background(Box):
    """the palette of Format > Background; Word shows it beside its menu, here it is a small window with the same rows, as Word's palette is when it has been pulled off"""
    title, W, H = 'Background', 152, 178

    def content(self):
        return [area('#none', 4, 4, 144, 22), area('#colors', 4, 30, 144, 92), btn('!more', 4, 137, 144, '&More Colors...'), btn('', 4, 163, 144, '&Fill Effects...')]

    def area(self, key, o):
        now = self.data['now']
        flat = [(n, RGB[n]) for names in COLORS for n in names]

        def square(cr, x, y, w, h, on):
            if on:
                fill(cr, x, y, w, h, FACE if dark() else HILIGHT)
                for q, c in (((x, y, w, 1), SHADOW), ((x, y, 1, h), SHADOW), ((x, y + h - 1, w, 1), HILIGHT), ((x + w - 1, y, 1, h), HILIGHT)):
                    fill(cr, *q, c)
        if key == '#none':
            def draw(cr, _i, on):
                square(cr, 0, 0, 144, 22, on)
                for q in ((3, 3, 138, 1), (3, 18, 138, 1), (3, 3, 1, 16), (140, 3, 1, 16)):
                    fill(cr, *q, SHADOW)
                lay = self.create_pango_layout('No Fill')
                rgb(cr, BLACK)
                cr.move_to((144 - lay.get_pixel_size()[0]) // 2, 4)
                PangoCairo.show_layout(cr, lay)
            self.none = Choice(self, [(0, 0, 144, 22)], draw, 0 if now is None else -1, 1, lambda _i: self.pick(None))
            self.none.connect('key-press-event', lambda _w, ev: ev.keyval in (Gdk.KEY_Return, Gdk.KEY_space) and (self.pick(None) or True))
            return self.none

        def draw(cr, i, on):
            x, y = 18 * (i % 8), 18 * (i // 8)
            square(cr, x, y, 18, 18, on)
            c = flat[i][1]
            fill(cr, x + 3, y + 3, 12, 12, SHADOW); fill(cr, x + 4, y + 4, 10, 10, (c >> 16, c >> 8 & 255, c & 255))
        c = Choice(self, [(18 * (i % 8), 18 * (i // 8), 18, 18) for i in range(40)], draw, next((i for i, (_n, v) in enumerate(flat) if v == now), -1), 8)
        c.connect('key-press-event', lambda _w, ev: ev.keyval in (Gdk.KEY_Return, Gdk.KEY_space) and (c.at < 0 or self.pick(flat[c.at][1]) or True))
        c.connect('button-release-event', lambda _w, ev: c.at >= 0 and self.pick(flat[c.at][1]))
        c.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
        c.set_has_tooltip(True)

        def tip(_w, x, y, _k, t):
            i = int(y) // 18 * 8 + int(x) // 18
            if 0 <= i < 40 and x < 144:
                t.set_text(flat[i][0])
                return True
            return False
        c.connect('query-tooltip', tip)
        self.colors = c
        return c

    def pick(self, v):
        say({'ok': {'color': v}})
        self.destroy()

    def press_more(self):
        d = Gtk.ColorChooserDialog(title='Colors', transient_for=self)
        d.set_property('show-editor', True)
        c = d.get_rgba() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if c is not None:
            self.pick(round(c.red * 255) << 16 | round(c.green * 255) << 8 | round(c.blue * 255))
