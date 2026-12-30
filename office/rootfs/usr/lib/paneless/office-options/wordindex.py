"""Word 2000's Index and Tables with Mark Index Entry and Table of Contents Options (see boxes.py; the work is done by Office, pythonpath/paneless_wordindex.py).
The pages Index and Table of Contents and Mark Index Entry were measured in pictures of the original windows."""
from boxes import Box, Inner, btn, group, say, Gtk, Gdk, GLib, Pango, PangoCairo, fill, edge, rgb, BLACK, SHADOW, HILIGHT, WINDOW
from pages import text, check, radio, edit, combo, spin, area
from wordboxes import WordTabs, GdkX11
from wordformat import More
from wordmore import ask

LEADERS = [('', '(none)'), ('.', '.......'), ('-', '-------'), ('_', '_______')]
FORMATS = [(t, t) for t in ('From template', 'Classic', 'Distinctive', 'Fancy', 'Modern', 'Formal', 'Simple')]
OTHERS = [(t, t) for t in ('From template', 'Classic', 'Distinctive', 'Fancy', 'Modern', 'Bulleted')]


class IndexTabs(WordTabs):
    LETTERS = {'Index': 'x', 'Table of Contents': 'C', 'Table of Figures': 'F', 'Table of Authorities': 'A'}


PAGES = {'Index': 'x', 'Table of Contents': 'c', 'Table of Figures': 'f', 'Table of Authorities': 'a'}


class IndexTables(More):
    title, W, H = 'Index and Tables', 495, 294
    letters, tabs_class, wide = IndexTabs.LETTERS, IndexTabs, 75

    def content(self):
        lead = lambda k: [check(k + '_right', 12, 180, '&Right align page numbers'), text(12, 205, 'Ta&b leader:'), combo(k + '_lead', 69, 205, 76, LEADERS)]
        views = lambda k: [text(2, 13, 'Print Pre&view'), area('#p_' + k, 3, 21, 238, 122), text(255, 13, '&Web Preview'), area('#w_' + k, 255, 21, 233, 122), area('#line', 248, 13, 2, 203)]
        return {'Index': [text(2, 13, 'Print Pre&view'), area('#p_x', 3, 21, 238, 122), text(254, 26, 'Type:'), radio('x_type', 332, 26, 'In&dented', 'in'), radio('x_type', 413, 26, 'Ru&n-in', 'run'),
                          text(254, 54, 'C&olumns:'), spin('x_cols', 328, 54, 75, 1, 4), text(254, 80, '&Language:'), combo('x_lang', 328, 80, 157, [(c, n) for c, n in self.data['langs']]),
                          check('x_right', 9, 180, '&Right align page numbers'), text(9, 205, 'Ta&b leader:', key='#x_lead'), combo('x_lead', 67, 205, 76, LEADERS), text(9, 235, 'Forma&ts:'), combo('x_form', 67, 235, 99, OTHERS),
                          btn('!mark', 222, 273, 100, 'Mar&k Entry...'), btn('!auto', 331, 273, 75, 'A&utoMark...'), btn('', 412, 273, 75, '&Modify...')],
                'Table of Contents': views('c') + [check('c_page', 12, 156, '&Show page numbers')] + lead('c') + [group(229, 'General', 2, 490), text(12, 248, 'Forma&ts:'), combo('c_form', 69, 248, 99, FORMATS), text(188, 248, 'Show &levels:'),
                          spin('c_levels', 254, 248, 75, 1, 9), btn('!options', 330, 276, 75, '&Options...'), btn('', 412, 276, 75, '&Modify...')],
                'Table of Figures': views('f') + [check('f_page', 12, 156, '&Show page numbers')] + lead('f') + [group(229, 'General', 2, 490), text(12, 248, 'Forma&ts:'), combo('f_form', 69, 248, 99, FORMATS[:-2] + FORMATS[-2:]), text(188, 248, 'Caption &label:'),
                          combo('f_label', 265, 248, 99, [(x, x) for x in self.data['labels']]), check('f_whole', 12, 275, 'I&nclude label and number'), btn('', 330, 276, 75, '&Options...'), btn('', 412, 276, 75, '&Modify...')],
                'Table of Authorities': [text(2, 13, 'Print Pre&view', off=True), area('#p_a', 3, 21, 238, 122), text(255, 13, 'Cate&gory:', off=True), combo('', 255, 31, 233, (), shown='All'), check('', 255, 60, 'Use &passim', on=True),
                          check('', 255, 82, 'Keep original fo&rmatting', on=True), text(12, 205, 'Ta&b leader:', off=True), combo('', 69, 205, 76, (), shown='.......'), text(12, 248, 'Forma&ts:', off=True),
                          combo('', 69, 248, 99, (), shown='From template'), btn('', 222, 276, 100, 'Mar&k Citation...'), btn('', 412, 276, 75, '&Modify...')]}

    def __init__(self, data, xid, keys):
        super().__init__(data, xid, keys)

    def made(self):
        super().made()
        self.tabs.show_all()
        self.tabs.choose(self.data['tab'])
        self.tabs.book.connect('notify::visible-child', lambda *_: self.turned())
        self.changed(list(self.data['values']), self.turned)
        for k in ('c_levels', 'x_cols'):
            self.w[k].connect('changed', lambda *_: self.turned())
        self.styles = None
        self.turned()

    def draw_line(self, _w, cr):
        fill(cr, 0, 0, 1, 203, SHADOW); fill(cr, 1, 0, 1, 203, HILIGHT)

    def turned(self):
        for k in 'xcf':
            if k != 'x':
                self.on(k + '_right', bool(self.value(k + '_page')))
            go = bool(self.value(k + '_right')) and (k == 'x' or bool(self.value(k + '_page')))
            self.on(k + '_lead', go)
        self.w['!mark'].set_sensitive(not self.data['locked']); self.w['!auto'].set_sensitive(not self.data['locked'])
        self.on('x_right', self.value('x_type') == 'in')
        for k in ('#p_x', '#p_c', '#w_c', '#p_f', '#w_f'):
            self.w[k].queue_draw()

    def sheet(self, cr, w, h):
        fill(cr, 0, 0, w, h, WINDOW)
        edge(cr, 0, 0, w, h, 'sunken')
        cr.rectangle(2, 2, w - 4, h - 4); cr.clip()

    LOOKS = {'Classic': ('caps', 'small', 'italic'), 'Distinctive': ('bold italic', 'bold', ''), 'Fancy': ('bold', 'bold small', 'small'), 'Modern': ('bold caps', 'bold', ''), 'Formal': ('caps', '', 'italic'), 'Simple': ('bold', 'italic', '')}

    def row(self, w, cr, t, x, y, look='', color=BLACK, under=False):
        t = t.upper() if 'caps' in look or 'small' in look else t
        lay = w.create_pango_layout(t)
        d = Pango.FontDescription()
        d.set_family('Times New Roman'); d.set_absolute_size((11 if 'small' in look else 13) * Pango.SCALE)
        if 'bold' in look:
            d.set_weight(Pango.Weight.BOLD)
        if 'italic' in look:
            d.set_style(Pango.Style.ITALIC)
        lay.set_font_description(d)
        rgb(cr, color)
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, lay)
        n = lay.get_pixel_size()[0]
        if under:
            fill(cr, x, y + 14, n, 1, color)
        return n

    def lines(self, w, cr, rows, k, web):
        W = 233 if web else 238
        page, right, lead = self.value(k + '_page'), self.value(k + '_right'), self.value(k + '_lead') or ''
        looks = self.LOOKS.get(self.value(k + '_form'), ('', '', ''))
        step = min(33, (112 // max(1, len(rows))))
        for i, (t, n, deep) in enumerate(rows):
            y = 8 + i * step
            x = 15 + 16 * deep
            r = x + self.row(w, cr, t, x, y, looks[min(deep, 2)] if self.value(k + '_form') != 'From template' else '', under=web)
            if web or not page:
                continue
            m = w.create_pango_layout(n).get_pixel_size()[0]
            if right and self.value(k + '_form') != 'Simple':
                end = W - 26
                self.row(w, cr, n, end, y)
                for q in range(r + 3, end - 3, 3 if lead == '.' else 5 if lead == '-' else 1) if lead else ():
                    fill(cr, q, y + (11 if lead != '-' else 8), 1 if lead != '-' else 3, 1, BLACK)
            else:
                self.row(w, cr, n, r + 5, y)

    def contents_rows(self):
        n = self.value('c_levels')
        n = int(n) if str(n).isdigit() else 3
        return [('Heading %d' % (i + 1), str(2 * i + 1), i) for i in range(max(1, min(9, n)))]

    def draw_p_c(self, w, cr):
        self.sheet(cr, 238, 122)
        self.lines(w, cr, self.contents_rows(), 'c', False)

    def draw_w_c(self, w, cr):
        self.sheet(cr, 233, 122)
        self.lines(w, cr, self.contents_rows(), 'c', True)

    def figure_rows(self):
        k = '%s ' % self.value('f_label')
        return [((k + '%d: Text' % n) if self.value('f_whole') else 'Text', str(2 * n - 1), 0) for n in (1, 2, 3, 4, 5)]

    def draw_p_f(self, w, cr):
        self.sheet(cr, 238, 122)
        self.lines(w, cr, self.figure_rows(), 'f', False)

    def draw_w_f(self, w, cr):
        self.sheet(cr, 233, 122)
        self.lines(w, cr, self.figure_rows(), 'f', True)

    def draw_p_a(self, _w, cr):
        self.sheet(cr, 238, 122)

    def draw_p_x(self, w, cr):
        self.sheet(cr, 238, 122)
        right, lead = self.value('x_right') and self.value('x_type') == 'in', self.value('x_lead') or ''
        rows = [('Aristotle', '2', 0), ('Asteroid belt', '', 0), ('Atmosphere', '', 0), ('Earth', '4', 1), ('exosphere', '4', 2)] if self.value('x_type') == 'in' else [('Aristotle, 2', '', 0), ('Asteroid belt. See Jupiter', '', 0), ('Atmosphere: Earth 4; Mars 5', '', 0)]
        for i, (t, n, deep) in enumerate(rows):
            y, x = 6 + 24 * i, 4 + 16 * deep
            r = x + self.row(w, cr, t + ('' if right or not n else ', ' + n), x, y)
            if t == 'Asteroid belt':
                self.row(w, cr, 'See', r + 4, y, 'italic'); self.row(w, cr, 'Jupiter', r + 26, y)
            if right and n:
                self.row(w, cr, n, 212, y)
                for q in range(r + 3, 209, 3 if lead == '.' else 5 if lead == '-' else 1) if lead else ():
                    fill(cr, q, y + (11 if lead != '-' else 8), 1 if lead != '-' else 3, 1, BLACK)

    def press_options(self):
        got = ContentsOptions.open(self, {'values': {'styles': True, 'fields': False}, 'styles': self.styles or self.data['styles'], 'std': self.data['std'], 'marks': True})
        if got is not None:
            self.styles = got['levels']
            top = max(self.styles.values(), default=3)
            self.w['c_levels'].set_text(str(top))
            self.turned()

    def press_mark(self):
        say({'ok': {'act': 'mark'}})
        self.destroy()

    def press_auto(self):
        say({'ok': {'act': 'auto'}})
        self.destroy()

    def right(self, v):
        k = PAGES[self.tabs.at]
        for key, lo, hi in (('c_levels', 1, 9), ('x_cols', 1, 4)):
            t = str(v[key])
            if not t.isdigit() or not lo <= int(t) <= hi:
                return self.wrong(key, 'The number must be between %d and %d.' % (lo, hi))
            v[key] = int(t)
        if k == 'a':
            self.destroy()
            return False
        old = self.data['old'] == k
        v.update(act='make', page=k, styles=self.styles, replace=old and ask(self, 'Do you want to replace the selected %s?' % {'x': 'index', 'c': 'table of contents', 'f': 'table of figures'}[k]))
        return True


class ContentsOptions(Inner):
    title, W, H = 'Table of Contents Options', 300, 268

    def content(self):
        return [text(8, 14, 'Build table of contents from:'), check('styles', 8, 36, '&Styles'), text(28, 58, 'Available styles:'), text(196, 58, 'TOC &level:'), area('#grid', 28, 68, 262, 126),
                check('', 8, 210, 'Table &entry fields'), btn('!reset', 8, 247, 75, '&Reset'), btn('!ok', 134, 247, 75, 'OK'), btn('!cancel', 216, 247, 75, 'Cancel')]

    def area(self, key, o):
        if key != '#grid':
            return super().area(key, o)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        sw.set_overlay_scrolling(False)
        sw.set_shadow_type(Gtk.ShadowType.IN)
        g, self.levels = Gtk.Grid(), {}
        for r, (n, lv) in enumerate(self.data['styles'].items()):
            tick = Gtk.Label(label='\u2713' if lv else '')
            tick.set_size_request(18, -1)
            la = Gtk.Label(label=n, xalign=0)
            la.set_hexpand(True)
            e = Gtk.Entry(text=str(lv or ''))
            e.set_width_chars(4); e.set_max_length(1)
            for q in (tick, la, e):
                q.get_style_context().add_class('w2k-tahoma')
            e.connect('changed', lambda e, t=tick: t.set_text('\u2713' if e.get_text().strip() else ''))
            g.attach(tick, 0, r, 1, 1); g.attach(la, 1, r, 1, 1); g.attach(e, 2, r, 1, 1)
            self.levels[n] = e
        sw.add(g)
        return sw

    def press_reset(self):
        for n, e in self.levels.items():
            e.set_text(str(self.data['std'].get(n) or ''))

    def good(self, v):
        v['levels'] = {}
        for n, e in self.levels.items():
            t = e.get_text().strip()
            if t and t not in '123456789':
                e.grab_focus()
                from boxes import message
                message(self, 'This is not a valid number.')
                return False
            v['levels'][n] = int(t or 0)
        return True


class MarkEntry(Box):
    title, W, H = 'Mark Index Entry', 407, 303

    def content(self):
        return [group(14, 'Index', 5, 397), text(20, 37, 'Main &entry:'), edit('main', 95, 37, 111), text(20, 70, '&Subentry:'), edit('sub', 95, 70, 111), group(93, 'Options', 5, 397),
                radio('', 20, 115, '&Cross-reference:', 'see'), edit('', 165, 115, 200, shown='See'), radio('where', 20, 137, 'Current &page', 'page'), radio('', 20, 159, 'Page ra&nge', 'range'), text(39, 180, 'Bookmark:', off=True),
                combo('', 165, 180, 200, ()), group(208, 'Page number format', 5, 397), check('bold', 20, 229, '&Bold'), check('', 20, 249, '&Italic'),
                text(5, 270, 'This dialog box stays open so that you can mark multiple index entries.', 395), btn('!ok', 157, 290, 75, '&Mark'), btn('!all', 239, 290, 75, 'Mark &All'), btn('!cancel', 326, 290, 75, 'Cancel')]

    def made(self):
        super().made()
        self.set_modal(False)
        self.set_skip_taskbar_hint(True)
        self.chosen = self.data['chosen']
        self.w['main'].connect('changed', lambda *_: self.able())
        self.connect('focus-in-event', lambda *_: say({'ask': {'act': 'look'}}) and False)
        self.able()

    def able(self):
        t = bool(self.value('main').strip()) and not self.data['locked']
        self.w['!ok'].set_sensitive(t)
        self.w['!all'].set_sensitive(t and bool(self.chosen))

    def told(self, m):
        if 'front' in m:
            self.present_with_time(GdkX11.x11_get_server_time(self.get_window()))
        if 'chosen' in m and m['chosen'] != self.chosen:
            self.chosen = m['chosen']
            if self.chosen:
                self.w['main'].set_text(self.chosen); self.w['sub'].set_text('')
            self.able()
        if 'quit' in m:
            self.destroy()

    def mark(self, act):
        say({'ask': {'act': act, 'main': self.value('main').strip(), 'sub': self.value('sub').strip(), 'bold': bool(self.value('bold')), 'text': self.chosen}})
        self.w['!cancel'].set_label('Close')

    def on_ok(self):
        if self.w['!ok'].get_sensitive():
            self.mark('mark')

    press_ok = on_ok

    def press_all(self):
        self.mark('all')
