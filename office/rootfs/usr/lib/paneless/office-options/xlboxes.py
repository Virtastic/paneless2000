"""Boxes of Excel 2000 over a workbook (see boxes.py; the work is done by Office, share/extensions/paneless-office, pythonpath/paneless_xl.py).
Written by us; places, sizes and underlined letters were read from pictures of the original windows, no file of Office is used."""
from window import GdkX11, digits
from boxes import (Box, Inner, btn, group, fill_list, picked, Frame, Tabs, rows, message, say, w2kdlg, Gtk, Gdk, GLib, Pango, PangoCairo, cairo,
                   fill, edge, rgb, BLACK, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW)
from pages import text, check, radio, edit, combo, spin, lst, box, area, PALETTE

EXCEL = 'Microsoft Excel'
NAVY = (10, 36, 106)
PLAIN = {'!', '#'}

prov = Gtk.CssProvider()
prov.load_from_data(b'entry.xl-ref { padding-right: 19px; }')
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 6)


def ref(key, x, y, w, **o):
    """a field for a reference with its button; one = a single cell, how = what a click in the sheet writes"""
    return [edit(key, x, y, w, **dict({'how': 'abs'}, **o)), area('#ref_' + key, x + w - 19, y - 8, 17, 16)]


def lines(w, cr, t, x, y, room=0, bold=False, color=BLACK, right=False):
    """text from the upper edge y; gives its height"""
    lay = w.create_pango_layout(t)
    if room:
        lay.set_width(room * Pango.SCALE)
        lay.set_wrap(Pango.WrapMode.WORD_CHAR)
    if bold:
        a = Pango.AttrList(); a.insert(Pango.attr_weight_new(Pango.Weight.BOLD)); lay.set_attributes(a)
    tw, th = lay.get_pixel_size()
    rgb(cr, color)
    cr.move_to(x - tw if right else x, y)
    PangoCairo.show_layout(cr, lay)
    return th


def colour(v):
    return v >> 16 & 255, v >> 8 & 255, v & 255


def picked(tv):
    """the row that is chosen, -1 = none"""
    m, it = tv.get_selection().get_selected()
    return m.get_path(it).get_indices()[0] if it is not None else -1


class RefButton(Gtk.EventBox):
    """the little button at the end of a field for a reference: the box shrinks to this field"""
    def __init__(self, cb):
        super().__init__()
        self.set_visible_window(False)
        self.set_above_child(True)
        self.down, self.cb = False, cb
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', self.let_go)

    def draw(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        a, b = (SHADOW, HILIGHT) if self.down else (HILIGHT, DKSHADOW)
        fill(cr, 0, 0, W, 1, a); fill(cr, 0, 0, 1, H, a); fill(cr, 0, H - 1, W, 1, b); fill(cr, W - 1, 0, 1, H, b)
        if not self.down:
            fill(cr, 1, H - 2, W - 2, 1, SHADOW); fill(cr, W - 2, 1, 1, H - 2, SHADOW)
        d = 1 if self.down else 0
        on = self.is_sensitive()
        x, y = 3 + d, 3 + d
        if not on:
            fill(cr, x + 1, y + 1, 10, 9, HILIGHT)
        fill(cr, x, y, 10, 9, DKSHADOW if on else SHADOW)
        fill(cr, x + 1, y + 1, 8, 7, WINDOW if on else FACE)
        if on:
            fill(cr, x + 1, y + 1, 8, 1, (0, 0, 128)); fill(cr, x + 1, y + 1, 1, 7, (0, 0, 128))
            for i in range(5):
                fill(cr, x + 3 + i, y + 3 + i, 2, 1, (255, 0, 0))
            fill(cr, x + 3, y + 3, 4, 1, (255, 0, 0)); fill(cr, x + 3, y + 3, 1, 4, (255, 0, 0))

    def press(self, _w, ev):
        if ev.button == 1:
            self.down = True
            self.queue_draw()
        return True

    def let_go(self, _w, ev):
        inside = self.down and 0 <= ev.x < self.get_allocated_width() and 0 <= ev.y < self.get_allocated_height()
        self.down = False
        self.queue_draw()
        if inside:
            self.cb()
        return True


class Strip(Gtk.Window):
    """a box shrunk to one of its fields, as long as cells are chosen"""
    def __init__(self, win, key):
        super().__init__(title=win.get_title())
        self.win, self.key, self.back = win, key, False
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        self.set_icon_name('msoffice-excel')
        self.get_style_context().add_class('w2k-tahoma')
        W = win.get_size()[0]
        f = Gtk.Fixed()
        f.set_size_request(W, 24)
        self.field = Gtk.Entry()
        self.field.set_has_frame(True)
        self.field.get_style_context().add_class('xl-ref')
        self.field.set_size_request(W - 4, 20)
        self.field.set_text(win.w[key].get_text())
        b = RefButton(self.leave)
        b.set_size_request(17, 16)
        f.put(self.field, 2, 2); f.put(b, W - 21, 4)
        self.add(f)
        self.connect('realize', win.over)
        self.connect('key-press-event', self.pressed)
        self.connect('delete-event', lambda *_: self.leave() or True)
        x, y = win.get_position()
        self.show_all()
        self.move(x, y)
        self.field.grab_focus()
        self.field.set_position(-1)

    def pressed(self, _w, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Escape):
            self.leave()
            return True
        return False

    def leave(self):
        if self.back:
            return
        self.back = True
        w = self.win
        w.w[self.key].set_text(self.field.get_text())
        w.strip = None
        w.show()
        w.w[self.key].grab_focus()
        w.w[self.key].set_position(-1)
        self.destroy()


class XBox(Box):
    """an Excel box: fields for references that cells can be clicked into, and an OK that asks Office whether everything is right"""
    asks = True                                             # OK: Office looks at it first, and says what is wrong
    bottom = None                                           # [(key, text), ...] at the left, for a box with tabs
    start = None                                            # the field that has the focus at first, if it is not the first one

    def __init__(self, data, xid, keys):
        Frame.__init__(self, self.title, data['app'], xid, keys)
        self.data, self.old, self.strip, self.last = data, data['values'], None, None
        self.before()
        self.together()
        self.connect('map', lambda *_: GLib.idle_add(self.first))
        self.connect('set-focus', lambda _w, f: self.moved(f))
        if self.start:
            self.w[self.start].grab_focus()

    def before(self):
        """before the controls are made"""

    def together(self):
        """makes the inside of the window from content()"""
        for c in self.get_children():
            self.remove(c)
            c.destroy()
        self.ready = False
        self.w, self.kind, self.info, self.page_of = {}, {}, {}, {}
        content = self.content()
        if isinstance(content, dict):
            book = Gtk.Stack()
            for name, c in content.items():
                book.add_named(self.page(name, c, self.W, self.H), name)
            self.tabs = self.tabs_class(self.tab_rows(list(content)), book, self.first)
            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            for side in ('start', 'end', 'top', 'bottom'):
                getattr(outer, 'set_margin_' + side)(7)
            outer.pack_start(self.tabs, False, False, 0)
            row = self.buttons(6)
            if self.bottom:
                line = Gtk.Box()
                for key, t in self.bottom:
                    b = Gtk.Button.new_with_mnemonic(w2kdlg.mnemonic(t))
                    b.set_size_request(75, 24)
                    b.get_style_context().add_class('paneless-cpl2-sized')
                    b.connect('clicked', lambda _b, k=key: self.do(k))
                    line.pack_start(b, False, False, 0)
                    self.w['!' + key] = b
                line.pack_end(row, False, False, 0)
                row = line
            outer.pack_start(row, False, False, 0)
            self.add(outer)
        else:
            self.tabs = None
            self.body = self.page('', content, self.W, self.H)
            self.add(self.body)
            self.ok = self.w.get('!ok') or self.w['!next']
        self.ok.set_can_default(True)
        for k in self.w:
            if isinstance(self.w[k], Gtk.Entry):
                self.w[k].set_activates_default(True)
            if '#ref_' + k in self.w:
                self.w[k].get_style_context().add_class('xl-ref')
                self.w[k].connect('changed', lambda *_, k=k: self.w['#ref_' + k].queue_draw())
                self.w[k].connect('notify::sensitive', lambda e, _p, k=k: self.w['#ref_' + k].set_sensitive(e.get_sensitive()))
        self.fill_in()
        self.shown = self.collect()
        self.ready = True
        self.made()
        if self.get_visible():
            self.get_child().show_all()
        self.ok.grab_default()

    def tab_rows(self, names):
        return [names]

    def area(self, key, o):
        if key.startswith('#ref_'):
            return RefButton(lambda k=key[5:]: self.shrink(k))
        if key.startswith('#help'):
            b = Assistant()
            b.connect('clicked', lambda *_: say({'help': True}))
            return b
        return super().area(key, o)

    # -- references
    def field_of(self, w):
        return next((k for k in self.w if '#ref_' + k in self.w and self.w[k] is w), None)

    def moved(self, w):
        k = self.field_of(w)
        if k != self.last:
            self.last = k
            if self.in_destruction():
                return
            say({'ref': k, 'one': bool(k and self.info[k].get('one'))})

    def shrink(self, key):
        if not self.w[key].is_sensitive():
            return
        self.w[key].grab_focus()
        self.strip = Strip(self, key)
        self.hide()

    def reference(self, r, how):
        t = r['rel' if how == 'formula_part' else 'abs']
        if how == 'full' or not r['here']:
            t = r['sheet'] + '!' + t
        return t

    def take(self, r):
        """cells were chosen in the sheet"""
        k = self.last
        if k is None:
            return
        e, how = self.strip.field if self.strip else self.w[k], self.info[k]['how']
        t, old = self.reference(r, how), e.get_text()
        span = getattr(e, 'span', None)
        if how in ('abs', 'list'):
            new = (0, len(old), t)
        elif how == 'full':
            new = (0, len(old), '=' + t)
        else:                                               # a formula: at the place of the caret, the last choice is replaced
            if span and old[span[0]:span[1]] == span[2]:
                new = (span[0], span[1], t)
            elif e.get_selection_bounds():
                a, b = e.get_selection_bounds()
                new = (a, b, t)
            else:
                p = e.get_position()
                new = (p, p, t)
            if how == 'formula' and not (old[:new[0]] or '').strip():
                new = (new[0], new[1], '=' + t)
        a, b, t = new
        e.set_text(old[:a] + t + old[b:])
        s = a + (1 if t.startswith('=') else 0)
        e.span = (s, a + len(t), t[s - a:])
        if how in ('abs', 'full', 'list'):
            e.select_region(0, -1)
        else:
            e.set_position(a + len(t))

    def told(self, m):
        if 'range' in m:
            self.take(m['range'])
        if 'front' in m or 'range' in m:
            w = self.strip or self
            if w.get_window():
                w.present_with_time(GdkX11.x11_get_server_time(w.get_window()))
        if 'tried' in m:
            t = m['tried']
            if t is None:
                self.destroy()
            else:
                self.refused(t)
        if 'told' in m:
            self.answer(m['told'])

    def answer(self, m):
        """something Office was asked for"""

    def refused(self, t):
        key = t.get('key')
        if key in self.w:
            self.wrong(key, t['text'])
        else:
            message(self, t['text'], Gtk.MessageType.WARNING, EXCEL)

    def on_ok(self):
        v = self.collect()
        for key in v:
            if self.kind.get(key) == 7 and self.w[key].get_sensitive() and not self.number(key, v):     # pages.SPIN
                return
        if self.good(v):
            if self.asks:
                say({'try': v})
            else:
                say({'ok': v})
                self.destroy()

    press_ok = on_ok

    def do(self, what):
        getattr(self, 'press_' + what)()

    def ask(self, question, buttons, default=0, kind=Gtk.MessageType.WARNING):
        """a question with buttons of its own: the number of the one that was pressed, -1 = Esc"""
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=kind, text=question)
        d.set_title(EXCEL)
        for i, t in enumerate(buttons):
            d.add_button(w2kdlg.mnemonic(t), i)
        d.set_default_response(default)
        r = d.run()
        d.destroy()
        return r if r >= 0 else -1


class Assistant(Gtk.Button):
    """the button with the question mark at the lower left"""
    def __init__(self):
        super().__init__()
        self.connect_after('draw', self.sign)
        self.set_can_focus(True)
        self.get_style_context().add_class('paneless-cpl2-sized')

    @staticmethod
    def sign(w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        x, y = (w.get_allocated_width() - 13) // 2, (w.get_allocated_height() - 13) // 2
        fill(cr, x, y, 13, 11, BLACK); fill(cr, x + 1, y + 1, 11, 9, (255, 255, 225))
        fill(cr, x + 3, y + 10, 4, 1, (255, 255, 225)); fill(cr, x + 3, y + 11, 1, 2, BLACK); fill(cr, x + 4, y + 11, 2, 1, BLACK)
        for px, py, pw in ((5, 2, 3), (4, 3, 2), (7, 3, 2), (7, 4, 2), (6, 5, 2), (6, 6, 1), (6, 8, 1)):
            fill(cr, x + px, y + py, pw, 1, (0, 0, 192))


class Fixed(XBox):
    """a small box whose OK needs no look from Office"""
    asks = False


# ---- Edit

class PasteSpecial(Fixed):
    title, W, H = 'Paste Special', 285, 254

    def content(self):
        what = [('all', '&All'), ('formulas', '&Formulas'), ('values', '&Values'), ('formats', 'Forma&ts'),
                ('comments', '&Comments'), ('validation', 'Validatio&n'), ('noborder', 'All e&xcept borders'), ('widths', 'Column &widths')]
        o = [group(11, 'Paste', 4, 276)]
        o += [radio('what', 15 if i < 4 else 116, 28 + 19 * (i % 4), t, v) for i, (v, t) in enumerate(what)]
        o += [group(107, 'Operation', 4, 276)]
        o += [radio('op', 15 if i < 3 else 116, 124 + 19 * (i % 3), t, v, same=i > 0) for i, (v, t) in enumerate(
            ((0, 'N&one'), (1, 'A&dd'), (2, '&Subtract'), (3, '&Multiply'), (4, 'D&ivide')))]
        return o + [area('#line', 14, 184, 266, 2), check('skip', 15, 202, 'Skip &blanks'), check('turn', 116, 202, 'Transpos&e'),
                    btn('!link', 5, 235, 75, 'Paste &Link'), btn('!ok', 120, 235, 75, 'OK'), btn('!cancel', 204, 235, 75, 'Cancel')]

    def draw_line(self, _w, cr):
        fill(cr, 0, 0, 266, 1, SHADOW); fill(cr, 0, 1, 266, 1, HILIGHT)

    def made(self):
        for v, b in self.w['what']:
            if v in self.data['grey']:
                b.set_sensitive(False)
        self.changed(['what', 'op', 'skip', 'turn'], self.links)
        self.links()

    def links(self):
        """Paste Link only for everything and as it is; no sums with formats, comments, widths"""
        what = self.value('what')
        self.on('op', what in ('all', 'formulas', 'values', 'noborder'))
        plain = what in ('all', 'noborder') and not self.value('op') and not self.value('skip') and not self.value('turn')
        self.w['!link'].set_sensitive(plain and self.data['link'])

    def press_link(self):
        say({'ok': dict(self.collect(), link=True)})
        self.destroy()


class PasteSpecialAs(Fixed):
    """what comes from another program"""
    title, W, H = 'Paste Special', 392, 214

    def content(self):
        return [text(8, 14, 'Source:'), text(56, 14, self.data['source'].replace('&', '&&'), 230), radio('how', 8, 44, '&Paste:', 'paste'),
                radio('' if not self.data['links'] else 'how', 8, 66, 'Paste &link:', 'link', same=bool(self.data['links'])), text(98, 32, '&As:'), lst('#as', 98, 40, 196, 110),
                btn('!ok', 308, 17, 75, 'OK'), btn('!cancel', 308, 45, 75, 'Cancel'), box('', 8, 156, 288, 50, 'Result'), area('#says', 20, 172, 268, 28)]

    def made(self):
        fill_list(self.w['#as'], [x[1] for x in self.data['formats']])
        self.w['#as'].get_selection().connect('changed', lambda *_: self.queue_draw())
        self.w['#as'].connect('row-activated', lambda *_: self.on_ok())
        self.w['#as'].grab_focus()

    def draw_says(self, w, cr):
        i = picked(self.w['#as']) if '#as' in self.w else -1
        if i >= 0:
            lines(w, cr, 'Inserts the contents of the Clipboard into your worksheet as %s.' % self.data['formats'][i][2], 0, 0, 268)

    def good(self, v):
        v['as'] = self.data['formats'][max(0, picked(self.w['#as']))][0]
        return True


class InsertCells(Fixed):
    title, W, H = 'Insert', 176, 142
    ROWS = ((('right', 'Shift cells r&ight'), ('down', 'Shift cells &down'), ('row', 'Entire &row'), ('column', 'Entire &column')))

    def content(self):
        return [box('', 7, 6, 162, 98, self.title)] + [radio('how', 17, 28 + 19 * i, t, v) for i, (v, t) in enumerate(self.ROWS)] + [
            btn('!ok', 13, 123, 72, 'OK'), btn('!cancel', 92, 123, 72, 'Cancel')]


class DeleteCells(InsertCells):
    title = 'Delete'
    ROWS = ((('left', 'Shift cells &left'), ('up', 'Shift cells &up'), ('row', 'Entire &row'), ('column', 'Entire &column')))


class GoTo(XBox):
    title, W, H, start = 'Go To', 344, 205, 'where'

    def content(self):
        return [text(8, 14, '&Go to:'), lst('#list', 8, 23, 242, 137), btn('!ok', 262, 21, 75, 'OK'), btn('!cancel', 262, 49, 75, 'Cancel'), btn('!special', 262, 87, 75, '&Special...'),
                text(8, 184, '&Reference:')] + ref('where', 74, 184, 263)

    def made(self):
        tv = self.w['#list']
        fill_list(tv, self.data['names'])
        tv.get_selection().unselect_all()
        tv.get_selection().connect('changed', self.chosen)
        tv.connect('row-activated', lambda *_: self.on_ok())
        self.w['where'].set_activates_default(True)

    def chosen(self, sel):
        m, it = sel.get_selected()
        if it is not None and self.ready:
            self.w['where'].set_text(m[it][1])

    def press_special(self):
        got = GoToSpecial.open(self, {'values': {'what': 'comments', 'kinds': [True] * 4, 'num': True, 'text': True, 'logic': True, 'error': True, 'deep': False, 'same': False}, 'array': self.data['array']})
        if got is not None:
            say({'try': {'special': got}})


class GoToSpecial(Inner):
    title, W, H = 'Go To Special', 230, 280
    LEFT = (('comments', '&Comments', 0), ('constants', 'C&onstants', 1), ('formulas', '&Formulas', 2), ('blanks', 'Blan&ks', 7), ('region', 'Current &region', 8), ('array', 'Current &array', 9),
            ('objects', 'O&bjects', 10))
    RIGHT = (('rowdiff', 'Ro&w differences', 0), ('coldiff', 'Colu&mn differences', 1), ('precedents', '&Precedents', 2), ('dependents', '&Dependents', 3), ('last', 'La&st cell', 6),
             ('visible', 'Visible cells onl&y', 7), ('conditional', 'Condi&tional formats', 8), ('validation', 'Data &validation', 9))

    def content(self):
        o = [group(11, 'Select', 4, 221)]
        o += [radio('what', x, 28 + 19 * r, t, v, same=True) for x, part in ((13, self.LEFT), (117, self.RIGHT)) for v, t, r in part]
        o += [check(k, 30, 85 + 19 * i, t) for i, (k, t) in enumerate((('num', 'N&umbers'), ('text', 'Te&xt'), ('logic', 'Lo&gicals'), ('error', '&Errors')))]
        o += [radio('deep', 134, 104, 'D&irect only', False), radio('deep', 134, 123, 'A&ll levels', True), radio('same', 134, 218, 'A&ll', False), radio('same', 134, 237, 'Sam&e', True)]
        return o + [btn('!ok', 67, 259, 73, 'OK'), btn('!cancel', 151, 259, 73, 'Cancel')]

    def made(self):
        self.changed(['what'], self.links)
        if not self.data['array']:
            dict(self.w['what'])['array'].set_sensitive(False)
        self.links()

    def links(self):
        what = self.value('what')
        for k in ('num', 'text', 'logic', 'error'):
            self.w[k].set_sensitive(what in ('constants', 'formulas'))
        self.on('deep', what in ('precedents', 'dependents'))
        self.on('same', what in ('conditional', 'validation'))


class Find(XBox):
    """Find, and Replace once its button was pressed.  The workbook can be worked on meanwhile."""
    title, W, H = 'Find', 404, 107

    def before(self):
        self.big = self.data['big']
        self.shape()

    def shape(self):
        self.title, self.H = ('Replace', 142) if self.big else ('Find', 107)
        self.set_title(self.title)

    def content(self):
        o, y = [text(8, 14, 'Fi&nd what:'), edit('find', 8, 32, 300)], 66
        after = [btn('!next', 322, 18, 75, '&Find Next'), btn('!cancel', 322, 46, 75, 'Close')]
        if self.big:
            o += [text(8, 52, 'R&eplace with:'), edit('with', 8, 70, 300)]
            after += [btn('!replace', 322, 74, 75, '&Replace'), btn('!all', 322, 102, 75, 'Replace &All')]
            y = 100
        else:
            after += [btn('!more', 322, 84, 75, '&Replace...')]
        o += [text(8, y, '&Search:'), combo('way', 55, y, 88, [('rows', 'By Rows'), ('columns', 'By Columns')])]
        if self.big:
            return o + [check('case', 162, y - 8, 'Match &case'), check('whole', 162, y + 12, 'Find entire cells &only')] + after
        return o + [text(8, y + 25, '&Look in:'), combo('where', 55, y + 25, 88, [('formulas', 'Formulas'), ('values', 'Values'), ('comments', 'Comments')]),
                    check('case', 162, y, 'Match &case'), check('whole', 162, y + 23, 'Find entire cells &only')] + after

    def made(self):
        self.set_modal(False)
        self.set_skip_taskbar_hint(True)
        self.ok = self.w['!next']
        self.w['find'].set_activates_default(True)
        self.w['find'].select_region(0, -1)
        self.w['find'].connect('changed', lambda *_: self.links())
        self.links()

    def links(self):
        for k in ('!next', '!replace', '!all'):
            if k in self.w:
                self.w[k].set_sensitive(bool(self.value('find')))

    def now(self, act):
        v = dict(self.old, **self.collect())
        self.old = v
        say({'ask': dict(v, act=act)})

    def press_next(self):
        self.now('next')

    def press_replace(self):
        self.now('replace')

    def press_all(self):
        self.now('all')

    def press_more(self):
        self.old = dict(self.old, **self.collect())
        say({'ask': dict(self.old, act='big')})
        self.big = True
        self.shape()
        self.together()
        self.first()

    def told(self, m):
        if 'say' in m:
            message(self, m['say'], Gtk.MessageType.WARNING if m.get('bad') else Gtk.MessageType.INFO, EXCEL)
        super().told(m)


class Series(Fixed):
    title, W, H = 'Series', 320, 152

    def content(self):
        o = [box('', 7, 5, 91, 62, 'Series in'), radio('across', 15, 25, '&Rows', True), radio('across', 15, 45, '&Columns', False), check('trend', 9, 82, '&Trend')]
        o += [box('', 106, 5, 97, 100, 'Type')] + [radio('type', 114, 25 + 20 * i, t, v) for i, (v, t) in enumerate((('LINEAR', '&Linear'), ('GROWTH', '&Growth'), ('DATE', '&Date'), ('AUTO', 'Auto&Fill')))]
        o += [box('', 211, 5, 102, 100, 'Date unit')] + [radio('unit', 219, 25 + 20 * i, t, v) for i, (v, t) in enumerate((('FILL_DATE_DAY', 'D&ay'), ('FILL_DATE_WEEKDAY', '&Weekday'), ('FILL_DATE_MONTH', '&Month'), ('FILL_DATE_YEAR', '&Year')))]
        return o + [text(8, 120, '&Step value:'), edit('step', 70, 120, 46), text(127, 120, 'St&op value:'), edit('stop', 188, 120, 126), btn('!ok', 157, 148, 75, 'OK'), btn('!cancel', 238, 148, 75, 'Cancel')]

    H = 165

    def made(self):
        self.changed(['type', 'trend'], self.links)
        self.links()

    def links(self):
        t = self.value('type')
        self.on('unit', t == 'DATE')
        self.on('trend', t in ('LINEAR', 'GROWTH'))
        for k in ('step', 'stop'):
            self.on(k, t != 'AUTO' and not self.value('trend'))

    def good(self, v):
        for k in ('step', 'stop'):
            if self.w[k].is_sensitive() and v[k].strip():
                n = plain_number(v[k])
                if n is None and not (k == 'stop' and v['type'] == 'DATE'):
                    return self.wrong(k, 'The number is not valid.')
        return True


def plain_number(t):
    try:
        return float(t.strip().replace(',', ''))
    except ValueError:
        return None


class MoveCopy(Fixed):
    title, W, H = 'Move or Copy', 262, 184

    def content(self):
        return [text(4, 13, 'Move selected sheets'), text(4, 31, '&To book:'), combo('book', 4, 48, 170, self.data['books']), text(4, 69, '&Before sheet:'), lst('#before', 4, 77, 170, 84),
                check('copy', 4, 173, '&Create a copy'), btn('!ok', 183, 19, 75, 'OK'), btn('!cancel', 183, 47, 75, 'Cancel')]

    def made(self):
        self.changed(['book'], self.fill)
        self.fill()

    def fill(self):
        b = self.value('book')
        names = self.data['sheets'].get(str(b), [])
        fill_list(self.w['#before'], names + (['(move to end)'] if names else []), self.data['at'] if b == self.data['here'] else 0)

    def good(self, v):
        v['before'] = max(0, picked(self.w['#before']))
        return True


# ---- Insert > Name

class DefineName(XBox):
    title, W, H = 'Define Name', 397, 220

    def content(self):
        return [text(4, 14, 'Names in &workbook:'), edit('name', 4, 32, 301), lst('#names', 4, 43, 301, 132), btn('!ok', 321, 34, 75, 'OK'), btn('!close', 321, 64, 75, 'Close'),
                btn('!add', 321, 93, 75, '&Add'), btn('!delete', 321, 122, 75, '&Delete'), text(4, 187, '&Refers to:')] + ref('to', 4, 206, 391, how='full')

    def made(self):
        self.names = {n: t for n, t in self.data['names']}
        self.fill()
        self.w['#names'].get_selection().connect('changed', self.chosen)
        self.w['name'].connect('changed', lambda *_: self.links())
        self.w['name'].set_activates_default(True)
        self.links()

    def fill(self):
        self.ready = False
        self.order = sorted(self.names, key=str.lower)
        fill_list(self.w['#names'], self.order)
        self.w['#names'].get_selection().unselect_all()
        self.ready = True

    def chosen(self, sel):
        m, it = sel.get_selected()
        if it is not None and self.ready:
            n = m[it][1]
            self.w['name'].set_text(n)
            self.w['to'].set_text(self.names[n])

    def links(self):
        n = self.value('name').strip()
        self.w['!add'].set_sensitive(bool(n))
        self.w['!delete'].set_sensitive(n.lower() in [x.lower() for x in self.names])

    def press_add(self):
        say({'ask': {'add': self.value('name').strip(), 'to': self.value('to')}})

    def press_delete(self):
        n = next(x for x in self.names if x.lower() == self.value('name').strip().lower())
        say({'ask': {'delete': n}})

    def press_close(self):
        self.destroy()

    def answer(self, m):
        if 'names' in m:
            self.names = {n: t for n, t in m['names']}
            self.fill()
            self.links()
            self.w['name'].grab_focus()

    def press_ok(self):
        if not self.value('name').strip():
            self.destroy()
        else:
            say({'try': {'name': self.value('name').strip(), 'to': self.value('to')}})

    on_ok = press_ok


class CreateNames(Fixed):
    title, W, H = 'Create Names', 200, 134

    def content(self):
        return [box('', 7, 5, 186, 97, 'Create names in')] + [check(k, 17, 27 + 19 * i, t) for i, (k, t) in enumerate((('top', '&Top row'), ('left', '&Left column'), ('bottom', '&Bottom row'), ('right', '&Right column')))] + [
            btn('!ok', 37, 117, 75, 'OK'), btn('!cancel', 118, 117, 75, 'Cancel')]


class PasteName(Fixed):
    title, W, H = 'Paste Name', 288, 158

    def content(self):
        return [text(7, 13, 'Paste &name'), lst('#names', 7, 22, 190, 128), btn('!ok', 206, 32, 75, 'OK'), btn('!cancel', 206, 60, 75, 'Cancel'), btn('!list', 206, 138, 75, 'Paste &List')]

    def made(self):
        fill_list(self.w['#names'], self.data['names'])
        self.w['#names'].connect('row-activated', lambda *_: self.on_ok())
        self.w['!list'].set_sensitive(not self.data['typing'])

    def good(self, v):
        v['name'] = self.data['names'][max(0, picked(self.w['#names']))]
        return True

    def press_list(self):
        say({'ok': {'list': True}})
        self.destroy()


class ApplyNames(XBox):
    title, W, H = 'Apply Names', 288, 192

    def before(self):
        self.big, self.marked = False, None

    def content(self):
        self.H = 288 if self.big else 192
        o = [text(7, 13, 'Apply &names:'), lst('#names', 7, 22, 190, 120), check('kind', 7, 157, '&Ignore Relative/Absolute'), check('use', 7, 176, '&Use row and column names'),
             btn('!ok', 206, 32, 75, 'OK'), btn('!cancel', 206, 60, 75, 'Cancel')]
        if self.big:
            return o + [check('omitcol', 24, 196, 'Omit &column name if same column'), check('omitrow', 24, 215, 'Omit &row name if same row'), box('', 7, 230, 190, 52, 'Name order'),
                        radio('order', 17, 247, 'R&ow Column', 'row'), radio('order', 17, 266, 'Co&lumn Row', 'column')]
        return o + [btn('!options', 206, 88, 75, '&Options >>')]

    def made(self):
        tv = self.w['#names']
        tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        fill_list(tv, self.data['names'])
        tv.get_selection().unselect_all()
        for i, n in enumerate(self.data['names']):
            if n in (self.data['chosen'] if self.marked is None else self.marked):
                tv.get_selection().select_path(Gtk.TreePath(i))
        tv.connect('button-press-event', self.pressed)
        self.changed(['use'], self.links)
        self.links()

    def pressed(self, tv, ev):
        """each click turns a name on or off, as in Excel"""
        at = tv.get_path_at_pos(int(ev.x), int(ev.y))
        if ev.button == 1 and at:
            s = tv.get_selection()
            (s.unselect_path if s.path_is_selected(at[0]) else s.select_path)(at[0])
            tv.grab_focus()
        return True

    def links(self):
        for k in ('omitcol', 'omitrow', 'order'):
            if k in self.w:
                self.on(k, self.value('use'))

    def names_now(self):
        m, paths = self.w['#names'].get_selection().get_selected_rows()
        return [m[p][1] for p in paths]

    def press_options(self):
        self.old = dict(self.old, **self.collect())
        self.marked = self.names_now()
        self.big = True
        self.together()

    def good(self, v):
        for k in ('omitcol', 'omitrow', 'order'):
            v.setdefault(k, self.old[k])
        v['names'] = self.names_now()
        return True


class LabelRanges(XBox):
    title, W, H = 'Label Ranges', 352, 216

    def content(self):
        return [text(7, 13, 'Add l&abel range:')] + ref('range', 7, 31, 250) + [radio('kind', 24, 54, '&Row labels', 'row'), radio('kind', 130, 54, '&Column labels', 'column'),
                text(7, 75, 'E&xisting label ranges:'), lst('#ranges', 7, 84, 250, 124), btn('!ok', 270, 30, 75, 'OK'), btn('!cancel', 270, 58, 75, 'Cancel'), btn('!add', 270, 95, 75, 'A&dd'), btn('!remove', 270, 123, 75, 'Re&move')]

    def made(self):
        self.list = [tuple(x) for x in self.data['ranges']]
        self.fill()
        self.w['#ranges'].get_selection().connect('changed', lambda *_: self.links())

    def fill(self):
        fill_list(self.w['#ranges'], ['%s (%s labels)' % x for x in self.list])
        self.links()

    def links(self):
        self.w['!remove'].set_sensitive(picked(self.w['#ranges']) >= 0)

    def press_add(self):
        say({'ask': {'range': self.value('range')}})

    def answer(self, m):
        if m.get('bad'):
            self.wrong('range', 'Reference is not valid.')
            return
        x = (m['range'], self.value('kind'))
        if x not in self.list:
            self.list.append(x)
        self.w['range'].set_text('')
        self.fill()

    def press_remove(self):
        i = picked(self.w['#ranges'])
        if i >= 0:
            del self.list[i]
            self.fill()

    def good(self, v):
        v['ranges'] = self.list
        return True


# ---- Data

class CustomFilter(Fixed):
    title, W, H = 'Custom AutoFilter', 443, 226
    OPS = [('', ''), ('EQUAL', 'equals'), ('NOT_EQUAL', 'does not equal'), ('GREATER', 'is greater than'), ('GREATER_EQUAL', 'is greater than or equal to'), ('LESS', 'is less than'),
           ('LESS_EQUAL', 'is less than or equal to'), ('BEGINS_WITH', 'begins with'), ('DOES_NOT_BEGIN_WITH', 'does not begin with'), ('ENDS_WITH', 'ends with'), ('DOES_NOT_END_WITH', 'does not end with'),
           ('CONTAINS', 'contains'), ('DOES_NOT_CONTAIN', 'does not contain')]

    def content(self):
        return [text(6, 13, 'Show rows where:'), group(30, self.data['name'], 6, 432), combo('op0', 7, 50, 212, self.OPS[1:]), combo('v0', 227, 50, 212, (), edit=True),
                radio('and', 78, 92, '&And', True), radio('and', 126, 92, '&Or', False), combo('op1', 7, 121, 212, self.OPS), combo('v1', 227, 121, 212, (), edit=True),
                text(6, 155, 'Use ? to represent any single character'), text(6, 171, 'Use * to represent any series of characters'),
                btn('!ok', 281, 204, 75, 'OK'), btn('!cancel', 364, 204, 75, 'Cancel')]

    def made(self):
        for k in ('v0', 'v1'):
            cb = self.w[k]
            t = cb.get_child().get_text()
            cb.remove_all()
            for x in self.data['items']:
                cb.append_text(x)
            cb._values = list(self.data['items'])
            cb.get_child().set_text(t)
            cb.get_child().set_activates_default(True)


class FilterList(Gtk.Window):
    """what hangs below the arrow of a filtered column: (All), (Top 10...), (Custom...), the values"""
    ROW = 13

    def __init__(self, data, xid, _keys):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.data, self.items, self.at = data, data['list'], data['now']
        self.xid = xid
        n = min(len(self.items), 19)
        h = n * self.ROW + 2
        w = max([self.create_pango_layout(t).get_pixel_size()[0] for t, _v in self.items[:400]] + [0]) + 8 + (18 if len(self.items) > n else 0)
        self.wide = max(data['wide'], min(w, 420))
        self.list = lst_ = Gtk.TreeView(model=Gtk.ListStore(str), headers_visible=False)
        c = Gtk.TreeViewColumn('', Gtk.CellRendererText(ypad=0, xpad=2), text=0)
        lst_.append_column(c)
        for t, _v in self.items:
            lst_.get_model().append([t])
        sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.ALWAYS if len(self.items) > n else Gtk.PolicyType.NEVER, overlay_scrolling=False)
        sw.add(lst_)
        lst_.set_hover_selection(True)
        self.get_style_context().add_class('w2k-tahoma')
        lst_.get_style_context().add_class('w2k-office')
        c.get_cells()[0].set_fixed_size(-1, self.ROW)
        f = Gtk.Fixed()
        sw.set_size_request(self.wide - 2, h - 2)
        f.put(sw, 1, 1)
        f.connect('draw', self.rim)
        f.set_size_request(self.wide, h)
        self.add(f)
        lst_.connect('button-release-event', self.let_go)
        self.connect('button-press-event', self.press)
        self.connect('key-press-event', self.key)
        self.connect('realize', self.over)
        self.connect('map-event', self.hold)
        self.connect('destroy', lambda *_: Gtk.main_quit())
        self.over(None)

    def rim(self, w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        W, H = w.get_allocated_width(), w.get_allocated_height()
        for x, y, a, b in ((0, 0, W, 1), (0, 0, 1, H), (0, H - 1, W, 1), (W - 1, 0, 1, H)):
            fill(cr, x, y, a, b, BLACK)

    def over(self, _w):
        up = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), self.xid)
        _, x, y = up.get_origin()
        base = y + up.get_height() - self.data['under']                       # the upper edge of the sheet's window
        g = Gdk.Display.get_default().get_monitor_at_point(x, y).get_geometry()
        self.move(max(g.x, min(x + self.data['x'] + self.data['w'] - self.wide if self.data['wide'] < self.wide and False else x + self.data['x'], g.x + g.width - self.wide)), base + self.data['y'])

    def hold(self, *_):
        s = Gdk.Display.get_default().get_default_seat()
        s.grab(self.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None)
        self.grab_add()
        if self.at is not None:
            self.list.get_selection().select_path(Gtk.TreePath(self.at))
            self.list.scroll_to_cell(Gtk.TreePath(self.at))
        return False

    def end(self, i=None):
        Gdk.Display.get_default().get_default_seat().ungrab()
        self.grab_remove()
        if i is not None:
            say({'ok': {'pick': self.items[i][1]}})
        self.destroy()

    def let_go(self, _w, ev):
        got = self.list.get_path_at_pos(int(ev.x), int(ev.y))
        if got and ev.button == 1:
            self.end(got[0].get_indices()[0])
        return True

    def press(self, _w, ev):
        x, y = self.get_position()
        if not (x <= ev.x_root < x + self.get_allocated_width() and y <= ev.y_root < y + self.get_allocated_height()):
            self.end()
            return True
        return False

    def key(self, _w, ev):
        now = picked(self.list)
        step = {Gdk.KEY_Down: 1, Gdk.KEY_Up: -1, Gdk.KEY_Page_Down: 18, Gdk.KEY_Page_Up: -18, Gdk.KEY_Home: -10 ** 6, Gdk.KEY_End: 10 ** 6}.get(ev.keyval)
        if ev.keyval == Gdk.KEY_Escape or ev.keyval in (Gdk.KEY_Up, Gdk.KEY_Down) and ev.state & Gdk.ModifierType.MOD1_MASK:
            self.end()
        elif ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Tab):
            self.end(now if now >= 0 else None)
        elif step:
            i = max(0, min(len(self.items) - 1, now + step))
            self.list.get_selection().select_path(Gtk.TreePath(i))
            self.list.scroll_to_cell(Gtk.TreePath(i))
        else:
            c = chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower()
            n = len(self.items)
            i = next((j % n for j in range(now + 1, now + 1 + n) if self.items[j % n][0].lower().startswith(c)), None) if c.isprintable() else None
            if i is not None:
                self.list.get_selection().select_path(Gtk.TreePath(i))
                self.list.scroll_to_cell(Gtk.TreePath(i))
        return True


class TopTen(Fixed):
    title, W, H = 'Top 10 AutoFilter', 298, 77

    def content(self):
        return [group(12, 'Show', 6, 286), combo('top', 13, 32, 66, [(True, 'Top'), (False, 'Bottom')]), spin('n', 88, 32, 55, 1, 500), combo('percent', 152, 32, 82, [(False, 'Items'), (True, 'Percent')]),
                btn('!ok', 136, 61, 75, 'OK'), btn('!cancel', 217, 61, 75, 'Cancel')]


class AdvancedFilter(XBox):
    title, W, H = 'Advanced Filter', 257, 172

    def content(self):
        return [group(10, 'Action', 6, 246), radio('copy', 15, 27, '&Filter the list, in-place', False), radio('copy', 15, 44, 'C&opy to another location', True), text(6, 73, '&List range:')] + ref('list', 100, 73, 146) + [
            text(6, 96, '&Criteria range:')] + ref('criteria', 100, 96, 146) + [text(6, 119, 'Copy &to:')] + ref('to', 100, 119, 146) + [
            check('unique', 6, 142, 'Unique &records only'), btn('!ok', 90, 160, 75, 'OK'), btn('!cancel', 172, 160, 75, 'Cancel')]

    H = 178

    def made(self):
        self.changed(['copy'], self.links)
        self.links()

    def links(self):
        self.on('to', self.value('copy'))


FUNCTIONS = [('SUM', 'Sum'), ('COUNT', 'Count'), ('AVERAGE', 'Average'), ('MAX', 'Max'), ('MIN', 'Min'), ('PRODUCT', 'Product'), ('COUNTNUMS', 'Count Nums'), ('STDEV', 'StdDev'), ('STDEVP', 'StdDevp'),
             ('VAR', 'Var'), ('VARP', 'Varp')]


class Subtotal(Fixed):
    title, W, H = 'Subtotal', 263, 275

    def content(self):
        return [text(6, 14, '&At each change in:'), combo('by', 6, 33, 184, list(enumerate(self.data['names']))), text(6, 60, '&Use function:'), combo('fn', 6, 79, 184, FUNCTIONS),
                text(6, 105, 'A&dd subtotal to:'), lst('#to', 6, 114, 184, 47), check('replace', 6, 188, 'Replace &current subtotals'), check('breaks', 6, 206, '&Page break between groups'),
                check('below', 6, 224, '&Summary below data'), btn('!remove', 6, 251, 75, '&Remove All'), btn('!ok', 100, 251, 75, 'OK'), btn('!cancel', 181, 251, 75, 'Cancel')]

    def made(self):
        self.boxes = checklist(self.w['#to'], [(n, i in self.data['to']) for i, n in enumerate(self.data['names'])])
        first = next(iter(self.data['to']), 0)
        self.w['#to'].set_cursor(Gtk.TreePath(first))
        self.w['#to'].connect('map', lambda tv: GLib.idle_add(lambda: tv.scroll_to_cell(Gtk.TreePath(first)) and False))

    def good(self, v):
        v['to'] = [i for i, r in enumerate(self.boxes) if r[0]]
        if not v['to']:
            message(self, 'You must select at least one field to subtotal.', Gtk.MessageType.WARNING, EXCEL)
            return False
        return True

    def press_remove(self):
        say({'ok': {'remove': True}})
        self.destroy()


def checklist(tv, items):
    """a list with a little box before each line; gives the model"""
    from checklist import Box as Tick
    m = Gtk.ListStore(bool, str)
    for t, on in items:
        m.append([on, t])
    for c in tv.get_columns():
        tv.remove_column(c)
    col, r, t = Gtk.TreeViewColumn(), Tick(False), Gtk.CellRendererText(ypad=0)
    r.set_fixed_size(16, 14)
    col.pack_start(r, False); col.pack_start(t, True)
    col.add_attribute(r, 'active', 0); col.add_attribute(t, 'text', 1)
    tv.append_column(col)
    tv.set_model(m)
    tv.set_enable_search(False)
    rows(tv, 14)

    def flip(path):
        m[path][0] = not m[path][0]
    r.set_activatable(True)
    r.connect('toggled', lambda _r, p: flip(p))

    def key(_w, ev):
        p = tv.get_cursor()[0]
        if ev.keyval == Gdk.KEY_space and p:
            flip(p)
            return True
        return False
    tv.connect('key-press-event', key)
    return m


class GoalSeek(XBox):
    title, W, H = 'Goal Seek', 221, 115

    def content(self):
        return [text(5, 17, 'S&et cell:')] + ref('cell', 110, 17, 105, one=True) + [text(5, 40, 'To &value:'), edit('value', 110, 40, 105), text(5, 62, 'By &changing cell:')] + ref('by', 110, 62, 105, one=True) + [
            btn('!ok', 60, 97, 75, 'OK'), btn('!cancel', 141, 97, 75, 'Cancel')]

    def made(self):
        for k in ('cell', 'value', 'by'):
            self.w[k].set_activates_default(True)


class GoalStatus(Fixed):
    title, W, H = 'Goal Seek Status', 304, 116

    def content(self):
        d = self.data
        return [text(7, 15, 'Goal Seeking with Cell %s' % d['cell']), text(7, 28, 'found a solution.' if d['found'] else 'may not have found a solution.'), text(7, 60, 'Target value:'), text(82, 60, d['target']),
                text(7, 76, 'Current value:'), text(82, 76, d['now']), btn('!ok', 222, 18, 75, 'OK'), btn('!cancel', 222, 46, 75, 'Cancel'), btn('!step', 222, 74, 75, '&Step', off=True), btn('!pause', 222, 102, 75, '&Pause', off=True)]

    def made(self):
        self.w['!step'].set_sensitive(False); self.w['!pause'].set_sensitive(False)     # LibreOffice is done at once


class Consolidate(XBox):
    title, W, H, start = 'Consolidate', 394, 266, 'ref'

    def content(self):
        return [text(7, 14, '&Function:'), combo('fn', 7, 32, 144, FUNCTIONS), text(7, 58, '&Reference:')] + ref('ref', 7, 76, 296) + [btn('!browse', 314, 76, 75, '&Browse...'), text(7, 101, 'All r&eferences:'),
                lst('#all', 7, 110, 296, 56), btn('!add', 314, 118, 75, '&Add'), btn('!delete', 314, 146, 75, '&Delete'), box('', 7, 176, 104, 53, 'Use labels in'), check('top', 15, 196, '&Top row'), check('left', 15, 213, '&Left column'),
                check('link', 122, 212, 'Create links to &source data'), btn('!ok', 233, 246, 75, 'OK'), btn('!cancel', 314, 246, 75, 'Close')]

    def made(self):
        self.list = list(self.data['refs'])
        self.fill()
        self.w['!browse'].set_sensitive(False)                  # LibreOffice takes only cells of this workbook
        self.w['#all'].get_selection().connect('changed', self.chosen)

    def fill(self, at=0):
        self.ready = False
        fill_list(self.w['#all'], self.list, at)
        self.ready = True
        self.w['!delete'].set_sensitive(bool(self.list))

    def chosen(self, sel):
        m, it = sel.get_selected()
        if it is not None and self.ready:
            self.w['ref'].set_text(m[it][1])

    def press_add(self):
        say({'ask': {'ref': self.value('ref')}})


    def answer(self, m):
        if m.get('bad'):
            self.wrong('ref', 'Reference is not valid.')
            return
        if m['ref'] not in self.list:
            self.list.append(m['ref'])
        self.fill(self.list.index(m['ref']))
        self.w['ref'].grab_focus()
        self.w['ref'].select_region(0, -1)

    def press_delete(self):
        i = picked(self.w['#all'])
        if 0 <= i < len(self.list):
            del self.list[i]
            self.fill(max(0, i - 1))
            self.w['ref'].set_text('')

    def good(self, v):
        v['refs'] = list(self.list)
        return True


# ---- Tools > Protection

class Password(Inner):
    title, W, H = 'Confirm Password', 268, 172

    def content(self):
        return [text(7, 14, '&Reenter password to proceed.'), edit('again', 7, 32, 254), area('#note', 7, 50, 254, 80), btn('!ok', 105, 154, 75, 'OK'), btn('!cancel', 186, 154, 75, 'Cancel')]

    def made(self):
        self.w['again'].set_visibility(False)
        self.w['again'].set_activates_default(True)

    def draw_note(self, w, cr):
        lines(w, cr, 'Caution: If you lose or forget the password, it cannot be recovered. It is advisable to keep a list of passwords and their corresponding workbook and sheet names in a safe place.  '
              '(Remember that passwords are case-sensitive.)', 0, 0, 254)

    def good(self, v):
        if v['again'] != self.data['password']:
            return self.wrong('again', 'Confirmation password is not identical.')
        return True


class ProtectSheet(Fixed):
    title, W, H = 'Protect Sheet', 242, 157
    WHAT = (('contents', '&Contents'), ('objects', '&Objects'), ('scenarios', '&Scenarios'))
    HEAD = 'Protect worksheet for'

    def content(self):
        n = len(self.WHAT)
        return [box('', 7, 6, 144, 19 * n + 20, self.HEAD)] + [check(k, 16, 28 + 19 * i, t) for i, (k, t) in enumerate(self.WHAT)] + [
            text(7, 43 + 19 * n, '&Password (optional):'), edit('password', 7, 61 + 19 * n, 144), btn('!ok', 160, 19, 75, 'OK'), btn('!cancel', 160, 47, 75, 'Cancel')]

    H = 136

    def made(self):
        self.w['password'].set_visibility(False)
        self.w['password'].set_activates_default(True)

    def good(self, v):
        if v['password'] and Password.open(self, {'values': {'again': ''}, 'password': v['password']}) is None:
            return False
        return True


class ProtectBook(ProtectSheet):
    title, H = 'Protect Workbook', 117
    WHAT = (('structure', '&Structure'), ('windows', '&Windows'))
    HEAD = 'Protect workbook for'

    def made(self):
        super().made()
        self.w['windows'].set_sensitive(False)


class Unprotect(Fixed):
    W, H = 268, 80

    def before(self):
        self.title = self.data['title']
        self.set_title(self.title)

    def content(self):
        return [text(7, 20, '&Password:'), edit('password', 66, 20, 195), btn('!ok', 105, 58, 75, 'OK'), btn('!cancel', 186, 58, 75, 'Cancel')]

    def made(self):
        self.w['password'].set_visibility(False)
        self.w['password'].set_activates_default(True)


class Say(Frame):
    """a message of Excel's own"""
    def __init__(self, data, xid, keys):
        Frame.__init__(self, EXCEL, data['app'], xid, keys)
        self.data = data

    def show_all(self):
        self.realize()
        d = Gtk.MessageDialog(modal=True, message_type={'warning': Gtk.MessageType.WARNING, 'info': Gtk.MessageType.INFO, 'question': Gtk.MessageType.QUESTION}[self.data['icon']], text=self.data['text'])
        d.set_title(EXCEL)
        d.connect('realize', self.over)
        for i, t in enumerate(self.data['buttons']):
            d.add_button(w2kdlg.mnemonic(t), i)
        d.set_default_response(self.data['default'])
        d.show_all()
        self.asked_in = d

        def done(_d, r):
            say({'ok': {'button': r if r >= 0 else -1}})
            d.destroy()
            self.destroy()
        d.connect('response', done)

    def told(self, _m):
        self.asked_in.present()



# ---- Insert > Function

class PasteFunction(Fixed):
    title, W, H, start = 'Paste Function', 385, 272, '#name'
    USER = 'User Defined'

    def before(self):
        import xlfuncs
        self.f = xlfuncs
        self.groups = ['Most Recently Used', 'All'] + list(xlfuncs.GROUPS)

    def content(self):
        return [text(7, 14, 'Function &category:'), lst('#group', 7, 23, 166, 148), text(181, 14, 'Function &name:'), lst('#name', 181, 23, 197, 148), area('#says', 7, 177, 371, 54),
                area('#help', 7, 240, 25, 24), btn('!ok', 222, 252, 75, 'OK'), btn('!cancel', 303, 252, 75, 'Cancel')]

    def made(self):
        g, n = self.w['#group'], self.w['#name']
        fill_list(g, self.groups, 0)
        g.get_selection().connect('changed', lambda *_: self.fill())
        n.get_selection().connect('changed', lambda *_: self.queue_draw())
        n.connect('row-activated', lambda *_: self.on_ok())
        self.fill()

    def names(self):
        i = max(0, picked(self.w['#group']))
        return self.data['recent'] if i == 0 else sorted(self.f.ARGS) if i == 1 else sorted(self.f.GROUPS[self.groups[i]])

    def fill(self):
        fill_list(self.w['#name'], self.names())
        self.w['#name'].scroll_to_cell(Gtk.TreePath(0))
        self.queue_draw()

    def name(self):
        n, i = self.names(), picked(self.w['#name'])
        return n[i] if 0 <= i < len(n) else None

    def draw_says(self, w, cr):
        n = self.name() if '#name' in self.w else None
        if n:
            h = lines(w, cr, self.f.syntax(n), 0, 0, 371, bold=True)
            lines(w, cr, self.data['says'].get(n, ''), 0, h + 4, 371)

    def good(self, v):
        v['name'] = self.name()
        return v['name'] is not None


class Palette(XBox):
    """the arguments of a function, under the formula bar"""
    title, W = 'Function', 476

    def before(self):
        import xlfuncs
        self.f, self.name_ = xlfuncs, self.data['name']
        self.n = len(self.data['args'])
        if self.name_ in xlfuncs.MORE:
            self.n = max(self.n, len(xlfuncs.ARGS[self.name_]), 1)
        else:
            self.n = max(self.n, len(xlfuncs.ARGS[self.name_]))
        self.top, self.got, self.result, self.wait, self.now = 0, [], '', 0, 0
        self.old = {'a%d' % i: t for i, t in enumerate(self.data['args'])}
        for i in range(self.n):
            self.old.setdefault('a%d' % i, '')
        self.start = 'a0' if self.n else None
        self.set_decorated(False)
        self.connect('button-press-event', self.drag)
        self.connect_after('draw', self.rim)

    ROOM = 5

    def content(self):
        n = min(self.n, self.ROOM)
        o = [box('', 6, 4, 463, 22 * n + 18 if n else 22, self.name_)]
        for i in range(self.top, self.top + n):
            y = 26 + 22 * (i - self.top)
            o += [area('#name%d' % i, 14, y - 8, 94, 16)] + ref('a%d' % i, 110, y, 222, how='formula_part') + [area('#val%d' % i, 336, y - 8, 118, 16)]
        y = 22 * n + 26
        self.H = y + 128
        o += [area('#result', 330, y, 138, 16), area('#says', 12, y + 14, 452, 80), area('#help', 8, y + 96, 25, 24), text(44, y + 110, 'Formula result ='), area('#shown', 136, y + 102, 160, 16),
              btn('!ok', 312, y + 110, 75, 'OK'), btn('!cancel', 394, y + 110, 75, 'Cancel')]
        return o

    def made(self):
        for i in range(self.top, min(self.n, self.top + self.ROOM)):
            e = self.w['a%d' % i]
            e.connect('changed', lambda *_: self.later())
            e.connect('focus-in-event', lambda *_, i=i: self.at(i))
            e.set_activates_default(True)
            e.connect('key-press-event', self.keys, i)
        if self.n > self.ROOM and not getattr(self, 'bar', None):
            self.connect('scroll-event', lambda _w, ev: self.roll(-1 if ev.direction == Gdk.ScrollDirection.UP else 1) or True)
            self.add_events(Gdk.EventMask.SCROLL_MASK)
            self.bar = True
        self.later()

    def rim(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        W, H = self.get_allocated_width(), self.get_allocated_height()
        for x, y, w, h, c in ((0, 0, W, 1, FACE), (0, 0, 1, H, FACE), (1, 1, W - 2, 1, HILIGHT), (1, 1, 1, H - 2, HILIGHT), (0, H - 1, W, 1, DKSHADOW), (W - 1, 0, 1, H, DKSHADOW), (1, H - 2, W - 2, 1, SHADOW), (W - 2, 1, 1, H - 2, SHADOW)):
            fill(cr, x, y, w, h, c)

    def over(self, _w):
        super().over(_w)
        at = self.data.get('under')
        if at and self.xid:
            up = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), self.xid)
            _, x, y = up.get_origin()
            self.move(x, y + up.get_height() - at)

    def drag(self, _w, ev):
        """the panel is taken anywhere, as Excel's"""
        if ev.button == 1:
            self.begin_move_drag(1, int(ev.x_root), int(ev.y_root), ev.time)
            return True
        return False

    def keys(self, _e, ev, i):
        back = ev.keyval == Gdk.KEY_ISO_Left_Tab
        if ev.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            j = i + (-1 if back else 1)
            if 0 <= j < self.n and not self.top <= j < self.top + self.ROOM:
                self.show_from(self.top + (-1 if back else 1), j)
                return True
        return False

    def roll(self, d):
        self.show_from(max(0, min(self.n - self.ROOM, self.top + d)), max(self.now, 0))

    def show_from(self, top, focus):
        if top == self.top:
            return
        self.old = dict(self.old, **self.collect())
        self.top = top
        self.together()
        focus = min(max(focus, self.top), self.top + self.ROOM - 1)
        self.w['a%d' % focus].grab_focus()

    def at(self, i):
        self.now = i
        if self.name_ in self.f.MORE and i == self.n - 1 and self.n < 30 and len(self.f.ARGS[self.name_]) <= self.n:      # the last one: one more comes
            GLib.idle_add(self.more)
        self.queue_draw()
        return False

    def more(self):
        if self.now == self.n - 1 and (self.value('a%d' % self.now) or self.n < 2):
            self.old = dict(self.old, **self.collect())
            self.old['a%d' % self.n] = ''
            self.n += 1
            now, e = self.now, self.w['a%d' % self.now]
            span_ = getattr(e, 'span', None)
            p = e.get_position()
            if now >= self.top + self.ROOM - 1:
                self.top = now - self.ROOM + 2
            self.together()
            self.last = 'a%d' % now
            self.w['a%d' % now].grab_focus()
            self.w['a%d' % now].set_position(p)
            self.w['a%d' % now].span = span_
        return False

    def arguments(self):
        v = dict(self.old, **self.collect())
        return [v.get('a%d' % i, '') for i in range(self.n)]

    def later(self):
        if self.wait:
            GLib.source_remove(self.wait)
        self.wait = GLib.timeout_add(150, self.calc)

    def calc(self):
        self.wait = 0
        if self.name_ in self.f.MORE and self.now == self.n - 1 and self.n < 30 and self.value('a%d' % self.now):
            self.more()
        say({'ask': {'args': self.arguments()}})
        return False

    def answer(self, m):
        self.got, self.result = m.get('values', []), m.get('result', '')
        self.queue_draw()

    def area(self, key, o):
        if key.startswith(('#name', '#val')):
            a = Gtk.DrawingArea()
            a.set_has_window(False)
            a.get_style_context().add_class('w2k-tahoma')
            i = int(key.lstrip('#nameval'))
            a.connect('draw', (self.draw_name if key.startswith('#name') else self.draw_val), i)
            return a
        return super().area(key, o)

    def draw_name(self, w, cr, i):
        n, free = self.f.argument(self.name_, i)
        lines(w, cr, n, w.get_allocated_width() - 3, 1, bold=not free, right=True)

    def draw_val(self, w, cr, i):
        cr.rectangle(0, 0, w.get_allocated_width(), 16); cr.clip()
        t = self.got[i] if i < len(self.got) else ''
        lines(w, cr, '=', 2, 1)
        if t:
            lines(w, cr, t, 13, 1)
        else:
            lines(w, cr, self.f.kind(self.f.argument(self.name_, i)[0]), 13, 1, color=SHADOW)

    def draw_result(self, w, cr):
        lines(w, cr, '= ' + self.result, 6, 1)

    def draw_shown(self, w, cr):
        lines(w, cr, self.result, 0, 1)

    def draw_says(self, w, cr):
        h = lines(w, cr, self.data['says'], 0, 0, 452)
        if self.n:
            n, _free = self.f.argument(self.name_, self.now)
            t = self.data['about']
            t = t[min(self.now, len(t) - 1)] if t else ''
            lay = w.create_pango_layout(n)
            a = Pango.AttrList(); a.insert(Pango.attr_weight_new(Pango.Weight.BOLD)); lay.set_attributes(a)
            nw = lay.get_pixel_size()[0]
            x = max(96, nw)
            y = max(h + 10, 38)
            lines(w, cr, n, x, y, bold=True, right=True)
            lines(w, cr, t, x + 5, y, 452 - x - 5)
        else:
            lines(w, cr, 'This function takes no arguments.', 0, h + 10)

    def good(self, v):
        a = self.arguments()
        need = [i for i, (_n, free) in enumerate(self.f.ARGS[self.name_]) if not free]
        while a and not a[-1].strip():
            a.pop()
        if len(a) <= max(need, default=-1):
            message(self, "You've entered too few arguments for this function.", Gtk.MessageType.WARNING, EXCEL)
            k = 'a%d' % len(a)
            if k in self.w:
                self.w[k].grab_focus()
            return False
        v.clear()
        v['args'] = a
        return True


# ---- colours, as the 56 of a workbook

class Colours(Gtk.EventBox):
    """the field of colours of Format Cells; value None = No Color / nothing chosen"""
    def __init__(self, cb, rows=7, step=18):
        super().__init__()
        self.rows, self.step, self.v, self.cb = rows, step, None, cb
        self.set_visible_window(False)
        self.set_above_child(True)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)

    def y(self, r):
        return r * self.step + (6 if r > 4 else 0)

    def draw(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        s = self.step
        for r in range(self.rows):
            for c, v in enumerate(PALETTE[r]):
                x, y = c * s, self.y(r)
                fill(cr, x + 3, y + 3, s - 6, s - 6, SHADOW); fill(cr, x + 4, y + 4, s - 8, s - 8, colour(v))
                if v == self.v and (r < 5 or not any(v in q for q in PALETTE[:5])):
                    fill(cr, x, y, s, 1, SHADOW); fill(cr, x, y, 1, s, SHADOW); fill(cr, x, y + s - 1, s, 1, HILIGHT); fill(cr, x + s - 1, y, 1, s, HILIGHT)
        if self.rows > 5:
            fill(cr, 2, 5 * s + 2, 8 * s - 4, 1, SHADOW); fill(cr, 2, 5 * s + 3, 8 * s - 4, 1, HILIGHT)

    def press(self, _w, ev):
        for r in range(self.rows):
            if self.y(r) <= ev.y < self.y(r) + self.step and 0 <= ev.x < 8 * self.step:
                self.v = PALETTE[r][int(ev.x) // self.step]
                self.queue_draw()
                self.cb(self.v)
        return True


class ColourList(Gtk.Button):
    """a field that shows a colour; its list is the field of colours with "Automatic" above"""
    def __init__(self, cb, auto='Automatic'):
        super().__init__()
        self.v, self.cb, self.auto = None, cb, auto
        a = Gtk.DrawingArea()
        a.set_has_window(False)
        a.connect('draw', self.show_it)
        self.add(a)
        self.set_relief(Gtk.ReliefStyle.NONE)
        self.get_style_context().add_class('paneless-cpl2-sized')
        self.connect('clicked', self.open)

    def show_it(self, w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        o = w.get_allocation()
        W, H = self.get_allocated_width(), self.get_allocated_height()
        q = self.get_allocation()
        cr.reset_clip()
        cr.translate(q.x - o.x, q.y - o.y)
        fill(cr, 0, 0, W, H, WINDOW if self.is_sensitive() else FACE)
        edge(cr, 0, 0, W, H, 'sunken')
        if self.v is None:
            lines(w, cr, self.auto, 5, 4)
        else:
            fill(cr, 5, 5, W - 27, H - 10, SHADOW); fill(cr, 6, 6, W - 29, H - 12, colour(self.v))
        x = W - 18
        fill(cr, x, 2, 16, H - 4, FACE); edge(cr, x, 2, 16, H - 4, 'raised')
        for i in range(4):
            fill(cr, x + 5 + i, H // 2 - 1 + i, 7 - 2 * i, 1, BLACK if self.is_sensitive() else SHADOW)
        return False

    def open(self, _b):
        pop = Gtk.Window(type=Gtk.WindowType.POPUP)
        pop.set_transient_for(self.get_toplevel())
        pop.set_attached_to(self)
        f = Gtk.Fixed()
        f.set_size_request(154, 154 + 6)

        def done(v, chosen=True):
            pop.grab_remove()
            Gdk.Display.get_default().get_default_seat().ungrab()
            pop.destroy()
            if chosen:
                self.v = v
                self.queue_draw()
                self.cb(v)
        auto = Gtk.EventBox()
        auto.set_visible_window(False)

        def draw_auto(_w, cr):
            cr.set_antialias(cairo.ANTIALIAS_NONE)
            fill(cr, 0, 0, 144, 20, SHADOW); fill(cr, 1, 1, 142, 18, FACE)
            t = auto.create_pango_layout(self.auto)
            lines(auto, cr, self.auto, (144 - t.get_pixel_size()[0]) // 2, 3)
        auto.set_size_request(144, 20)
        auto.connect('draw', draw_auto)
        c = Colours(done)
        c.v = self.v
        c.set_size_request(144, 132)

        def frame(_w, cr):
            cr.set_antialias(cairo.ANTIALIAS_NONE)
            fill(cr, 0, 0, 154, 166, FACE); edge(cr, 0, 0, 154, 166, 'raised')
        f.set_size_request(154, 166)
        f.connect('draw', frame)
        f.put(auto, 5, 5); f.put(c, 5, 29)
        pop.add(f)
        _, x, y = self.get_window().get_origin()
        a = self.get_allocation()
        pop.move(x + a.x, y + a.y + a.height)

        def press(_w, ev):
            px, py = pop.get_position()
            dx, dy = ev.x_root - px - 5, ev.y_root - py
            if 5 <= dy < 25 and 0 <= dx < 144:
                done(None)
            elif 29 <= dy < 161 and 0 <= dx < 144:
                ev2 = type('E', (), {'x': dx, 'y': dy - 29})
                c.press(None, ev2)
            else:
                done(None, False)
            return True
        pop.connect('button-press-event', press)
        pop.connect('key-press-event', lambda _w, ev: (done(None, False), True)[1] if ev.keyval == Gdk.KEY_Escape else True)
        pop.show_all()
        pop.grab_add()
        Gdk.Display.get_default().get_default_seat().grab(pop.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None)


# ---- Format > Conditional Formatting

OPERATORS = [('BETWEEN', 'between'), ('NOT_BETWEEN', 'not between'), ('EQUAL', 'equal to'), ('NOT_EQUAL', 'not equal to'), ('GREATER', 'greater than'), ('LESS', 'less than'),
             ('GREATER_EQUAL', 'greater than or equal to'), ('LESS_EQUAL', 'less than or equal to')]


def sample_text(w, cr, f, W, H, t='AaBbCcYyZz', ground=True):
    """a piece of text in a format, with its ground and frame"""
    if ground:
        fill(cr, 0, 0, W, H, colour(f['ground']) if f.get('ground') is not None else WINDOW)
    lay = w.create_pango_layout(t)
    a = Pango.AttrList()
    if f.get('bold'):
        a.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
    if f.get('italic'):
        a.insert(Pango.attr_style_new(Pango.Style.ITALIC))
    if f.get('line'):
        a.insert(Pango.attr_underline_new(Pango.Underline.DOUBLE if f['line'] == 2 else Pango.Underline.SINGLE))
    if f.get('strike'):
        a.insert(Pango.attr_strikethrough_new(True))
    lay.set_attributes(a)
    tw, th = lay.get_pixel_size()
    rgb(cr, colour(f['color']) if f.get('color') is not None else BLACK)
    cr.move_to((W - tw) // 2, (H - th) // 2)
    PangoCairo.show_layout(cr, lay)


def rule(cr, x, y, n, line, down=False):
    """a line of a border in its style: hair, dots, dashes ..."""
    style, c = line
    on, off = {'solid': (1, 0), 'dots': (1, 1), 'dashes': (3, 1), 'dashdot': (0, 0), 'dashdotdot': (0, 0)}.get(style, (1, 0))
    pat = {'dashdot': [1] * 9 + [0] * 3 + [1] * 3 + [0] * 3, 'dashdotdot': [1] * 9 + [0] * 3 + [1] * 3 + [0] * 3 + [1] * 3 + [0] * 3}.get(style) or [1] * on + [0] * off
    for i in range(n):
        if pat[i % len(pat)]:
            fill(cr, x + (0 if down else i), y + (i if down else 0), 1, 1, c)


class CondFormat(Inner):
    """Format... of Conditional Formatting: Font, Border, Patterns; what is not touched stays as the cell has it"""
    title, W, H = 'Format Cells', 386, 296
    STYLES = (('Regular', False, False), ('Italic', False, True), ('Bold', True, False), ('Bold Italic', True, True))
    LINES = ('none', 'dots', 'dashdotdot', 'dashdot', 'dashes', 'solid')

    def content(self):
        see = []
        font = [text(8, 14, '&Font:', off=True), edit('', 8, 31, 160), lst('#fonts', 8, 42, 160, 82), text(178, 14, 'F&ont style:'), edit('style', 178, 31, 96), lst('#styles', 178, 42, 96, 82),
                text(284, 14, '&Size:', off=True), edit('', 284, 31, 88), lst('#sizes', 284, 42, 88, 82), text(8, 140, '&Underline:'), combo('line', 8, 158, 160, [(None, ''), (0, 'None'), (1, 'Single'), (2, 'Double')]),
                text(178, 140, '&Color:'), area('#color', 178, 148, 96, 22), box('', 8, 178, 160, 84, 'Effects'), check('strike', 18, 200, 'Stri&kethrough'), check('', 18, 219, 'Sup&erscript'), check('', 18, 238, 'Su&bscript'),
                box('', 178, 178, 194, 60, 'Preview'), area('#preview', 188, 194, 174, 36), text(178, 246, 'For Conditional Formatting you can'), text(178, 259, 'set Font Style, Underline, Color, and'), text(178, 272, 'Strikethrough.'), btn('!clear', 297, 284, 75, 'Clea&r')]
        border = [box('', 8, 6, 252, 84, 'Presets'), area('#none', 60, 26, 34, 34), text(64, 72, '&None'), area('#outline', 150, 26, 34, 34), text(147, 72, '&Outline'), box('', 8, 96, 252, 130, 'Border'),
                  area('#edges', 20, 114, 228, 102), box('', 270, 6, 104, 220, 'Line'), text(280, 28, '&Style:'), area('#lines', 278, 36, 88, 128), text(280, 178, '&Color:'), area('#linecolor', 280, 188, 84, 22),
                  text(8, 242, 'The selected border style can be applied by clicking the presets, preview'), text(8, 256, 'diagram or the buttons above.'), btn('!clear', 297, 284, 75, 'Clea&r')]
        patterns = [text(8, 14, 'Cell shading'), text(8, 30, '&Color:'), area('#nocolor', 8, 40, 144, 20), area('#ground', 8, 64, 144, 134), text(8, 212, '&Pattern:', off=True), combo('', 56, 212, 96, ()),
                    box('', 190, 160, 184, 66, 'Sample'), area('#sample', 200, 178, 164, 40), btn('!clear', 297, 284, 75, 'Clea&r')]
        return {'Font': font + see, 'Border': border, 'Patterns': patterns}

    def __init__(self, data, xid, keys):
        self.f = dict(data['format'])
        self.pen = ['solid', None]
        data['values'] = {'style': '', 'line': self.f.get('line'), 'strike': bool(self.f.get('strike'))}
        super().__init__(data, xid, keys)

    def area(self, key, o):
        if key == '#color':
            return ColourList(lambda v: self.put('color', v))
        if key == '#linecolor':
            return ColourList(lambda v: self.pen.__setitem__(1, v) or self.queue_draw())
        if key == '#ground':
            return Colours(lambda v: self.put('ground', v))
        a = super().area(key, o)
        if key in ('#none', '#outline', '#edges', '#lines', '#nocolor'):
            e = Gtk.EventBox()
            e.set_visible_window(False)
            e.add(a)
            e.connect('button-press-event', lambda _w, ev: getattr(self, 'hit_' + key[1:])(ev.x, ev.y) or True)
            return e
        return a

    def put(self, k, v):
        self.f[k] = v
        self.queue_draw()

    def made(self):
        fill_list(self.w['#styles'], [x[0] for x in self.STYLES])
        fill_list(self.w['#sizes'], [str(x) for x in (8, 9, 10, 11, 12, 14)]); fill_list(self.w['#fonts'], [])
        self.w['#styles'].get_selection().unselect_all(); self.w['#sizes'].get_selection().unselect_all()
        for k in ('#sizes', '#fonts'):
            self.w[k].set_sensitive(False)
        self.w['style'].set_editable(False)
        self.w['style'].set_activates_default(True)
        self.w['style'].connect('key-press-event', self.style_key)
        self.show_()
        self.w['#styles'].get_selection().connect('changed', self.styled)
        self.changed(['line'], lambda: self.put('line', self.value('line')))
        self.w['strike'].connect('toggled', lambda *_: self.put('strike', self.value('strike')))

    def style_key(self, _e, ev):
        """a letter: the next style that begins with it; up and down: the one before and the next"""
        names, now = [x[0] for x in self.STYLES], picked(self.w['#styles'])
        c = chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower()
        i = now - 1 if ev.keyval == Gdk.KEY_Up else now + 1 if ev.keyval == Gdk.KEY_Down else next((j % 4 for j in range(now + 1, now + 5) if names[j % 4].lower().startswith(c)), None) if c.isalpha() and not ev.state & 12 else None
        if i is None:
            return False
        self.w['#styles'].get_selection().select_path(Gtk.TreePath(max(0, min(3, i))))
        return True

    def show_(self):
        f = self.f
        i = next((i for i, x in enumerate(self.STYLES) if f.get('bold') is not None and x[1:] == (bool(f['bold']), bool(f.get('italic')))), None)
        self.quiet = True
        if i is not None:
            self.w['#styles'].get_selection().select_path(Gtk.TreePath(i))
            self.w['style'].set_text(self.STYLES[i][0])
        else:
            self.w['#styles'].get_selection().unselect_all()
            self.w['style'].set_text('')
        self.show_value('line', f.get('line')); self.show_value('strike', bool(f.get('strike')))
        self.w['#color'].v, self.w['#ground'].v = f.get('color'), f.get('ground')
        self.quiet = False
        self.queue_draw()

    def styled(self, sel):
        m, it = sel.get_selected()
        if it is None or self.quiet:
            return
        n, b, i = self.STYLES[m.get_path(it).get_indices()[0]]
        self.w['style'].set_text(n)
        self.f['bold'], self.f['italic'] = b, i
        self.queue_draw()

    def draw_preview(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        sample_text(w, cr, dict(self.f, ground=None), W, H)
        edge(cr, 0, 0, W, H, 'sunken')

    def draw_sample(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, colour(self.f['ground']) if self.f.get('ground') is not None else FACE)

    def draw_nocolor(self, w, cr):
        on = self.f.get('ground') is None
        if on:
            fill(cr, 0, 0, 144, 20, SHADOW); fill(cr, 1, 1, 143, 19, HILIGHT); fill(cr, 1, 1, 142, 18, FACE)
        t = w.create_pango_layout('No Color')
        lines(w, cr, 'No Color', (144 - t.get_pixel_size()[0]) // 2, 3)

    def hit_nocolor(self, _x, _y):
        self.w['#ground'].v = None
        self.put('ground', None)

    # the page Border
    def border(self, side):
        return (self.f.get('border') or {}).get(side)

    def set_border(self, sides, line):
        b = dict(self.f.get('border') or {})
        for s in sides:
            b[s] = line
        self.f['border'] = b
        self.queue_draw()

    def line_now(self):
        return None if self.pen[0] == 'none' else list(self.pen)

    def button_(self, cr, x, y, W, H, down=False):
        fill(cr, x, y, W, H, FACE)
        a, b = (SHADOW, HILIGHT) if down else (HILIGHT, DKSHADOW)
        fill(cr, x, y, W, 1, a); fill(cr, x, y, 1, H, a); fill(cr, x, y + H - 1, W, 1, b); fill(cr, x + W - 1, y, 1, H, b)

    def draw_none(self, _w, cr):
        self.button_(cr, 0, 0, 34, 34)
        for i in range(0, 20, 2):
            for x, y in ((i, 0), (i, 18), (0, i), (18, i), (i, 9), (9, i)):
                fill(cr, 8 + x, 8 + y, 1, 1, SHADOW)

    def draw_outline(self, _w, cr):
        self.button_(cr, 0, 0, 34, 34)
        for i in range(0, 18, 2):
            fill(cr, 8 + i, 17, 1, 1, SHADOW); fill(cr, 17, 8 + i, 1, 1, SHADOW)
        fill(cr, 8, 8, 19, 1, BLACK); fill(cr, 8, 26, 19, 1, BLACK); fill(cr, 8, 8, 1, 19, BLACK); fill(cr, 26, 8, 1, 19, BLACK)

    def hit_none(self, _x, _y):
        self.set_border(('top', 'bottom', 'left', 'right'), None)

    def hit_outline(self, _x, _y):
        self.set_border(('top', 'bottom', 'left', 'right'), self.line_now())

    BUTTONS = {'top': (0, 8), 'bottom': (0, 44), 'left': (62, 78), 'right': (122, 78)}

    def draw_edges(self, w, cr):
        for s, (x, y) in self.BUTTONS.items():
            self.button_(cr, x, y, 24, 22, bool(self.border(s)))
            for i in range(0, 12, 2):
                for px, py in ((i, 0), (i, 10), (0, i), (10, i)):
                    fill(cr, x + 6 + px, y + 5 + py, 1, 1, SHADOW)
            px, py, pw, ph = {'top': (6, 5, 11, 1), 'bottom': (6, 15, 11, 1), 'left': (6, 5, 1, 11), 'right': (16, 5, 1, 11)}[s]
            fill(cr, x + px, y + py, pw, ph, BLACK)
        x, y, W, H = 34, 0, 190, 72
        fill(cr, x, y, W, H, WINDOW); edge(cr, x, y, W, H, 'sunken')
        for a, b in ((x + 8, y + 8), (x + W - 13, y + 8), (x + 8, y + H - 13), (x + W - 13, y + H - 13)):
            right, low = a > x + 20, b > y + 20
            fill(cr, a, b + (0 if low else 4), 5, 1, SHADOW); fill(cr, a + (0 if right else 4), b, 1, 5, SHADOW)
        lines(w, cr, 'Text', x + W // 2 - 10, y + H // 2 - 7)
        for s, (px, py, n, down) in {'top': (x + 14, y + 12, W - 28, False), 'bottom': (x + 14, y + H - 13, W - 28, False), 'left': (x + 13, y + 13, H - 26, True), 'right': (x + W - 14, y + 13, H - 26, True)}.items():
            b = self.border(s)
            if b:
                rule(cr, px, py, n, (b[0], colour(b[1]) if b[1] is not None else BLACK), down)

    def hit_edges(self, x, y):
        side = next((s for s, (px, py) in self.BUTTONS.items() if px <= x < px + 24 and py <= y < py + 22), None)
        if side is None and 34 <= x < 224 and y < 72:
            side = 'top' if y < 20 else 'bottom' if y > 52 else 'left' if x < 60 else 'right' if x > 198 else None
        if side:
            new = self.line_now()
            self.set_border((side,), None if self.border(side) == new else new)

    def draw_lines(self, w, cr):
        fill(cr, 0, 0, 88, 128, WINDOW); edge(cr, 0, 0, 88, 128, 'sunken')
        for i, s in enumerate(self.LINES):
            y = 14 + 20 * i
            if s == 'none':
                lines(w, cr, 'None', 30, y - 7)
            else:
                rule(cr, 10, y, 68, (s, colour(self.pen[1]) if self.pen[1] is not None else BLACK))
            if self.pen[0] == s:
                for q in range(0, 80, 2):
                    fill(cr, 4 + q, y - 8, 1, 1, BLACK); fill(cr, 4 + q, y + 8, 1, 1, BLACK)
                for q in range(0, 17, 2):
                    fill(cr, 4, y - 8 + q, 1, 1, BLACK); fill(cr, 83, y - 8 + q, 1, 1, BLACK)

    def hit_lines(self, _x, y):
        self.pen[0] = self.LINES[max(0, min(5, int(y - 4) // 20))]
        self.queue_draw()

    def press_clear(self):
        for k in {'Font': ('bold', 'italic', 'line', 'strike', 'color'), 'Border': ('border',), 'Patterns': ('ground',)}[self.tabs.at]:
            self.f[k] = None
        self.show_()

    def good(self, v):
        v.clear()
        v['format'] = {k: x for k, x in self.f.items() if x is not None and not (k == 'strike' and not x)}
        return True


class DeleteCondition(Inner):
    title, W, H = 'Delete Conditional Format', 204, 135

    def content(self):
        return [text(4, 13, 'Select the condition(s) to delete:')] + [check('c%d' % i, 12, 35 + 19 * i, 'Condition &%d' % (i + 1)) for i in range(3)] + [btn('!ok', 43, 106, 72, 'OK'), btn('!cancel', 124, 106, 72, 'Cancel')]

    def made(self):
        for i in range(3):
            self.w['c%d' % i].set_sensitive(i < self.data['n'])


class ConditionalFormatting(XBox):
    title, W = 'Conditional Formatting', 545
    BLANK = {'kind': 'cell', 'op': 'BETWEEN', 'a': '', 'b': '', 'format': {}}

    def before(self):
        self.c = [dict(x) for x in self.data['conditions']] or [dict(self.BLANK)]

    def content(self):
        o = []
        self.old = {}
        for i, c in enumerate(self.c):
            y = 84 * i
            for k in ('kind', 'op', 'a', 'b'):
                self.old['%s%d' % (k, i)] = c[k]
            f = c['kind'] == 'formula'
            two = c['op'] in ('BETWEEN', 'NOT_BETWEEN')
            o += [box('', 7, y + 5, 530, 80, 'Condition &%d' % (i + 1)), combo('kind%d' % i, 16, y + 31, 85, [('cell', 'Cell Value Is'), ('formula', 'Formula Is')])]
            if f:
                o += ref('a%d' % i, 110, y + 31, 415, how='formula')
            else:
                o += [combo('op%d' % i, 110, y + 31, 145, OPERATORS)]
                if two:
                    o += ref('a%d' % i, 264, y + 31, 118, how='full') + [text(388, y + 31, 'and')] + ref('b%d' % i, 412, y + 31, 113, how='full')
                else:
                    o += ref('a%d' % i, 264, y + 31, 261, how='full')
            o += [text(16, y + 56, 'Preview of format to use'), text(16, y + 69, 'when condition is true:'), area('#see%d' % i, 166, y + 46, 254, 32), btn('!format%d' % i, 437, y + 62, 74, '&Format...')]
        y = 84 * len(self.c)
        self.H = y + 38
        return o + [area('#help', 7, y + 8, 25, 24), btn('!more', 199, y + 20, 74, '&Add >>'), btn('!delete', 280, y + 20, 74, '&Delete...'), btn('!ok', 370, y + 20, 74, 'OK'), btn('!cancel', 451, y + 20, 74, 'Cancel')]

    def made(self):
        for i in range(len(self.c)):
            for k in ('kind', 'op'):
                if '%s%d' % (k, i) in self.w:
                    self.changed(['%s%d' % (k, i)], lambda: GLib.idle_add(self.again))
        self.w['!more'].set_sensitive(len(self.c) < 3)
        self.shape = self.form()

    def form(self):
        return [(c['kind'], c['op'] in ('BETWEEN', 'NOT_BETWEEN')) for c in self.c]

    def read(self):
        v = self.collect()
        for i, c in enumerate(self.c):
            for k in ('kind', 'op', 'a', 'b'):
                if '%s%d' % (k, i) in self.w and '%s%d' % (k, i) in v:
                    c[k] = v['%s%d' % (k, i)]

    def again(self):
        self.read()
        if self.form() != self.shape:
            f = self.get_focus()
            at = next((k for k, w in self.w.items() if k and k[0] not in '!#' and not isinstance(w, list) and f is not None and (f is w or f.is_ancestor(w))), None)
            self.together()
            if at in self.w:
                w = self.w[at]
                w.child_focus(Gtk.DirectionType.TAB_FORWARD) if isinstance(w, Gtk.ComboBox) else w.grab_focus()
        return False

    def area(self, key, o):
        if key.startswith('#see'):
            a = Gtk.DrawingArea()
            a.set_has_window(False)
            a.get_style_context().add_class('w2k-tahoma')
            a.connect('draw', self.see, int(key[4:]))
            return a
        return super().area(key, o)

    def see(self, w, cr, i):
        f = self.c[i]['format']
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, BLACK); fill(cr, 1, 1, W - 2, H - 2, WINDOW)
        cr.save(); cr.translate(3, 3)
        if any(v is not None for v in f.values()):
            sample_text(w, cr, f, W - 6, H - 6)
            for s, (x, y, n, down) in {'top': (0, 0, W - 6, False), 'bottom': (0, H - 7, W - 6, False), 'left': (0, 0, H - 6, True), 'right': (W - 7, 0, H - 6, True)}.items():
                b = (f.get('border') or {}).get(s)
                if b:
                    rule(cr, x, y, n, (b[0], colour(b[1]) if b[1] is not None else BLACK), down)
        else:
            t = 'No Format Set'
            lay = w.create_pango_layout(t)
            tw, th = lay.get_pixel_size()
            lines(w, cr, t, (W - 6 - tw) // 2, (H - 6 - th) // 2)
        cr.restore()

    def do(self, what):
        if what.startswith('format'):
            i = int(what[6:])
            got = CondFormat.open(self, {'values': {}, 'format': self.c[i]['format']})
            if got is not None:
                self.c[i]['format'] = got['format']
                self.queue_draw()
        else:
            super().do(what)

    def press_more(self):
        self.read()
        self.c.append(dict(self.BLANK, format={}))
        self.together()
        self.w['a%d' % (len(self.c) - 1)].grab_focus()

    def press_delete(self):
        got = DeleteCondition.open(self, {'values': {'c0': False, 'c1': False, 'c2': False}, 'n': len(self.c)})
        if got is not None and any(got.values()):
            self.read()
            self.c = [c for i, c in enumerate(self.c) if not got['c%d' % i]] or [dict(self.BLANK, format={})]
            self.together()

    def good(self, v):
        self.read()
        v.clear()
        v['conditions'] = [c for c in self.c if c['a'].strip() or c['format']]
        for i, c in enumerate(self.c):
            if c not in v['conditions']:
                continue
            two = c['kind'] == 'cell' and c['op'] in ('BETWEEN', 'NOT_BETWEEN')
            for k in ('a', 'b') if two else ('a',):
                if not c[k].strip():
                    return self.wrong('%s%d' % (k, i), 'You cannot leave this field empty.')
        return True


# ---- Data > Validation

class Validation(XBox):
    title, W, H = 'Data Validation', 344, 236
    bottom = [('clearall', '&Clear All')]
    KINDS = [('ANY', 'Any value'), ('WHOLE', 'Whole number'), ('DECIMAL', 'Decimal'), ('LIST', 'List'), ('DATE', 'Date'), ('TIME', 'Time'), ('TEXT_LEN', 'Text length'), ('CUSTOM', 'Custom')]
    WORDS = {'WHOLE': ('&Minimum:', 'Ma&ximum:', '&Value:'), 'DATE': ('&Start date:', 'E&nd date:', '&Date:'), 'TIME': ('&Start time:', 'E&nd time:', '&Time:'), 'TEXT_LEN': ('&Minimum:', 'Ma&ximum:', '&Length:'), 'LIST': ('&Source:',), 'CUSTOM': ('&Formula:',)}

    def content(self):
        sign = [text(22, 48, 'St&yle:'), combo('style', 22, 66, 95, [('STOP', 'Stop'), ('WARNING', 'Warning'), ('INFO', 'Information')]), area('#sign', 50, 86, 40, 40), text(127, 48, '&Title:'), edit('etitle', 127, 66, 208),
                text(127, 88, '&Error message:'), lst('emessage', 127, 98, 208, 84, edit=True)]
        return {'Settings': [group(14, 'Validation criteria', 7, 330), text(22, 34, '&Allow:'), combo('type', 22, 52, 137, self.KINDS), check('blank', 178, 52, 'Ignore &blank'), text(22, 74, '&Data:', key='#data'), combo('op', 22, 92, 137, OPERATORS),
                             check('list', 178, 70, '&In-cell dropdown'), text(22, 114, '&Minimum:', 90, key='#one')] + ref('a', 22, 132, 304, how='full') + [text(22, 154, 'Ma&ximum:', 90, key='#two')] + ref('b', 22, 172, 304, how='full') + [
                             check('same', 14, 218, 'A&pply these changes to all other cells with the same settings')],
                'Input Message': [check('show', 7, 16, '&Show input message when cell is selected'), group(38, 'When cell is selected, show this input message:', 7, 330), text(22, 58, '&Title:'), edit('ititle', 22, 76, 304),
                                  text(22, 98, '&Input message:'), lst('imessage', 22, 108, 304, 84, edit=True)],
                'Error Alert': [check('alert', 7, 16, '&Show error alert after invalid data is entered'), group(34, 'When user enters invalid data, show this error alert:', 7, 330)] + sign}

    def made(self):
        self.w['ititle'].set_max_length(32); self.w['etitle'].set_max_length(32)
        for k in ('imessage', 'emessage'):
            self.w[k].get_buffer().set_text(self.old[k])
            self.w[k].set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.changed(['type', 'op'], self.links)
        self.changed(['show', 'alert'], self.links)
        self.changed(['style'], self.queue_draw)
        self.w['same'].set_sensitive(self.data['others'])
        self.links()

    def links(self):
        t, op = self.value('type'), self.value('op')
        k = 'WHOLE' if t == 'DECIMAL' else t
        two = op in ('BETWEEN', 'NOT_BETWEEN')
        self.on('blank', t != 'ANY'); self.on('op', t not in ('ANY', 'LIST', 'CUSTOM')); self.w['#data'].set_sensitive(t not in ('ANY', 'LIST', 'CUSTOM'))
        self.seen('list', t == 'LIST')
        words = self.WORDS.get(k)
        first = None if words is None else words[0] if len(words) == 1 or two else words[2] if op in ('EQUAL', 'NOT_EQUAL') else words[0] if op in ('GREATER', 'GREATER_EQUAL') else words[1]
        second = words[1] if words and len(words) == 3 and two else None
        for lab, key, t in (('#one', 'a', first), ('#two', 'b', second)):
            self.seen(lab, t is not None); self.seen(key, t is not None); self.seen('#ref_' + key, t is not None)
            if t:
                self.w[lab].set_text_with_mnemonic(w2kdlg.mnemonic(t))
                self.w[lab].set_mnemonic_widget(self.w[key])
        for on, keys in (('show', ('ititle', 'imessage')), ('alert', ('style', 'etitle', 'emessage'))):
            for x in keys:
                self.w[x].set_sensitive(self.value(on))
        self.queue_draw()

    def seen(self, key, on):
        w = self.w[key]
        p = w.get_parent()
        w.set_no_show_all(not on)
        w.set_visible(on)
        if p is not None and isinstance(p, Gtk.ScrolledWindow):
            p.set_visible(on)

    def collect(self):
        v = super().collect()
        for k in ('imessage', 'emessage'):
            if k in self.w:
                v[k] = self.value(k)
        return v

    def draw_sign(self, w, cr):
        name = {'STOP': 'dialog-error', 'WARNING': 'dialog-warning', 'INFO': 'dialog-information'}.get(self.value('style') if 'style' in self.w else 'STOP')
        s = self.get_scale_factor()
        try:
            sf = Gtk.IconTheme.get_default().load_surface(name, 32, s, None, Gtk.IconLookupFlags.FORCE_SIZE)
            cr.set_source_surface(sf, 0, 2)
            cr.paint()
        except GLib.Error:
            pass

    def press_clearall(self):
        for k, v in dict(type='ANY', op='BETWEEN', blank=True, list=True, a='', b='', show=True, ititle='', alert=True, style='STOP', etitle='').items():
            self.show_value(k, v)
        for k in ('imessage', 'emessage'):
            self.w[k].get_buffer().set_text('')
        self.links()

    def good(self, v):
        t, two = v['type'], v['op'] in ('BETWEEN', 'NOT_BETWEEN')
        for k in ('a', 'b') if two and t not in ('ANY', 'LIST', 'CUSTOM') else ('a',) if t != 'ANY' else ():
            if not v[k].strip():
                return self.wrong(k, 'You must enter both a %s and a %s.' % tuple(w2kdlg.plain(x).rstrip(':') for x in self.WORDS['WHOLE' if t == 'DECIMAL' else t][:2]) if two and t not in ('LIST', 'CUSTOM')
                                  else 'You must enter a %s.' % {'LIST': 'Source', 'CUSTOM': 'Formula'}.get(t, 'value'))
        return True


# ---- Data > Text to Columns

class Preview(Gtk.EventBox):
    """the text in columns, in letters of one width; kind = raw, fixed (lines one can move), cut (columns one can choose)"""
    def __init__(self, box, kind_):
        super().__init__()
        self.box, self.kind, self.x0, self.y0, self.hold = box, kind_, 0, 0, None
        self.set_visible_window(False)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('motion-notify-event', self.motion)
        self.connect('button-release-event', self.let_go)
        self.connect('scroll-event', lambda _w, ev: self.roll(-3 if ev.direction == Gdk.ScrollDirection.UP else 3 if ev.direction == Gdk.ScrollDirection.DOWN else 0) or True)
    CW, CH = 8, 13

    def size(self):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        head_ = {'raw': 0, 'fixed': 18, 'cut': 0, 'cutout': 15}[self.kind]
        return W - 16, H - 16, head_

    def roll(self, d):
        _w, h, head_ = self.size()
        self.y0 = max(0, min(self.y0 + d, max(0, len(self.box.lines) - (h - head_ - 4) // self.CH)))
        self.queue_draw()

    def slide(self, d):
        self.x0 = max(0, min(self.x0 + d, max(0, self.box.wide() - (self.size()[0] - 8) // self.CW + 2)))
        self.queue_draw()

    def write(self, cr, t, x, y, color=BLACK):
        lay = self.create_pango_layout(t)
        lay.set_font_description(Pango.FontDescription('Courier New 8'))
        rgb(cr, color)
        n = max(1, len(t))
        cr.save()
        cr.move_to(x, y)
        w = lay.get_pixel_size()[0] / n
        a = Pango.AttrList(); a.insert(Pango.attr_letter_spacing_new(int((self.CW - w) * Pango.SCALE))); lay.set_attributes(a)
        PangoCairo.show_layout(cr, lay)
        cr.restore()

    def draw(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        W, H, head_ = self.size()
        TW, TH = W + 16, H + 16
        ground = FACE if self.kind == 'raw' else WINDOW
        fill(cr, 0, 0, TW, TH, FACE)
        fill(cr, 0, head_, W, H - head_, ground); edge(cr, 0, head_, W, H - head_, 'sunken')
        cr.save(); cr.rectangle(2, 0, W - 4, H - 2); cr.clip()
        rows_ = self.box.lines[self.y0:self.y0 + (H - head_) // self.CH + 1]
        ox = 4 - self.x0 * self.CW
        if self.kind in ('raw', 'fixed'):
            num = 24 if self.kind == 'raw' else 0
            for i, t in enumerate(rows_):
                y = head_ + 4 + i * self.CH
                if num:
                    fill(cr, 2, y - 1, 20, self.CH, FACE); fill(cr, 21, y - 1, 1, self.CH, SHADOW)
                    self.write(cr, str(self.y0 + i + 1).rjust(2), 3, y - 1)
                self.write(cr, t.replace('\t', ' '), num + ox, y - 1)
            if self.kind == 'fixed':
                fill(cr, 0, 0, W, head_, FACE)
                for c in range(0, W // self.CW + self.x0 + 1):
                    x = ox + c * self.CW
                    if c % 10 == 0 and c:
                        lines(self, cr, str(c), x - 5, -1)
                    fill(cr, x, head_ - (6 if c % 10 == 0 else 4 if c % 5 == 0 else 2), 1, 6 if c % 10 == 0 else 4 if c % 5 == 0 else 2, BLACK)
                for c in self.box.breaks:
                    x = ox + c * self.CW
                    fill(cr, x, head_ + 2, 1, H - head_ - 4, BLACK)
                    for k in range(4):
                        fill(cr, x - k, head_ - 5 + k, 2 * k + 1, 1, BLACK)
        else:
            cols = self.box.columns()
            x = ox
            for j, (w, cells_) in enumerate(cols):
                pw = (w + 1) * self.CW
                on = self.kind == 'cutout' and j == self.box.col
                if self.kind == 'cutout':
                    fill(cr, x - 2, 0, pw, 15, FACE); fill(cr, x - 2, 14, pw, 1, BLACK); fill(cr, x + pw - 3, 0, 1, 14, BLACK)
                    lines(self, cr, {'GENERAL': 'General', 'TEXT': 'Text', 'SKIP': 'Skip Column'}.get(self.box.formats.get(j, 'GENERAL'), self.box.formats.get(j)), x, 1)
                if on:
                    fill(cr, x - 2, head_ + 2, pw, H - head_ - 4, BLACK)
                for i, t in enumerate(cells_[self.y0:self.y0 + len(rows_)]):
                    self.write(cr, t[:w], x, head_ + 3 + i * self.CH, WINDOW if on else BLACK)
                x += pw
                fill(cr, x - 2, head_, 1, H - head_, BLACK)
        cr.restore()
        self.bars(cr, W, H)

    def bars(self, cr, W, H):
        """the two scroll bars, as those of Windows"""
        top = {'cutout': 0, 'fixed': 0}.get(self.kind, 0)
        n, see = len(self.box.lines), max(1, (H - self.size()[2] - 4) // self.CH)
        wide, seex = self.box.wide() + 2, max(1, (W - 8) // self.CW)
        for x, y, L, at, all_, part, down in ((W, top, H, self.y0, n, see, True), (0, H, W, self.x0, wide, seex, False)):
            for i in range(L):
                for k in range(16):
                    if (i + k) % 2:
                        fill(cr, x + (k if down else i), y + (i if down else k), 1, 1, HILIGHT)
            for end in (0, L - 16):
                bx, by = (x, y + end) if down else (x + end, y)
                fill(cr, bx, by, 16, 16, FACE); edge(cr, bx, by, 16, 16, 'raised')
                for k in range(4):
                    q = k if end == 0 else 3 - k
                    c = BLACK if all_ > part else SHADOW
                    if down:
                        fill(cr, bx + 7 - q, by + 6 + k, 2 * q + 1, 1, c)
                    else:
                        fill(cr, bx + 6 + k, by + 7 - q, 1, 2 * q + 1, c)
            if all_ > part:
                room = L - 32
                t = max(8, room * part // all_)
                p = 16 + (room - t) * at // max(1, all_ - part)
                p = min(p, L - 16 - t)
                bx, by, bw, bh = (x, y + p, 16, t) if down else (x + p, y, t, 16)
                fill(cr, bx, by, bw, bh, FACE); edge(cr, bx, by, bw, bh, 'raised')

    def press(self, _w, ev):
        W, H, head_ = self.size()
        if ev.x >= W and ev.y < H:
            self.roll(-1 if ev.y < 16 else 1 if ev.y > H - 16 else -5 if ev.y < H * (self.y0 + 1) / (len(self.box.lines) + 1) else 5)
        elif ev.y >= H and ev.x < W:
            self.slide(-1 if ev.x < 16 else 1 if ev.x > W - 16 else -10 if ev.x < W / 2 else 10)
        elif self.kind == 'fixed' and ev.x < W:
            c = max(0, round((ev.x - 4) / self.CW) + self.x0)
            near = next((b for b in self.box.breaks if abs(b - c) <= 0), None)
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                if near is not None:
                    self.box.breaks.remove(near)
                    self.fresh = None
            elif near is None and c > 0:
                self.box.breaks.append(c)
                self.hold = c
            else:
                self.hold = near
            self.box.breaks.sort()
            self.queue_draw()
        elif self.kind == 'cutout':
            x = 4 - self.x0 * self.CW
            for j, (w, _c) in enumerate(self.box.columns()):
                pw = (w + 1) * self.CW
                if x - 2 <= ev.x < x + pw - 2:
                    self.box.choose(j)
                x += pw
        return True

    def motion(self, _w, ev):
        if self.kind == 'fixed' and self.hold is not None:
            c = max(1, round((ev.x - 4) / self.CW) + self.x0)
            if c != self.hold and c not in self.box.breaks:
                self.box.breaks[self.box.breaks.index(self.hold)] = self.hold = c
                self.box.breaks.sort()
                self.queue_draw()
        return True

    def let_go(self, _w, _ev):
        self.hold = None
        return True


class TextToColumns(XBox):
    W, H = 500, 326
    PLACES = [('MDY', 'MDY'), ('DMY', 'DMY'), ('YMD', 'YMD'), ('MYD', 'MYD'), ('DYM', 'DYM'), ('YDM', 'YDM')]
    title = 'Convert Text to Columns Wizard - Step 1 of 3'

    def before(self):
        self.step_, self.lines, self.breaks, self.formats, self.col = 1, self.data['lines'], list(self.data['breaks']), {}, 0

    def content(self):
        self.title = 'Convert Text to Columns Wizard - Step %d of 3' % self.step_
        self.set_title(self.title)
        kind_ = self.old['kind']
        o = []
        if self.step_ == 1:
            o = [text(7, 14, 'The Text Wizard has determined that your data is %s.' % ('Delimited' if self.data['guess'] == 'delimited' else 'Fixed Width')), text(7, 28, 'If this is correct, choose Next, or choose the data type that best describes your data.'),
                 box('', 7, 40, 486, 68, 'Original data type'), text(14, 63, 'Choose the file type that best describes your data:'), radio('kind', 26, 80, '&Delimited', 'delimited'), text(112, 80, '- Characters such as commas or tabs separate each field.'),
                 radio('kind', 26, 96, 'Fixed &width', 'fixed', same=True), text(112, 96, '- Fields are aligned in columns with spaces between each field.'), text(7, 166, 'Preview of selected data:'), area('#raw', 7, 176, 486, 104)]
        elif self.step_ == 2 and kind_ == 'delimited':
            o = [text(7, 14, 'This screen lets you set the delimiters your data contains.  You can see'), text(7, 28, 'how your text is affected in the preview below.'), box('', 7, 54, 248, 62, 'Delimiters'),
                 check('tab', 22, 80, '&Tab'), check('semicolon', 88, 80, 'Se&micolon'), check('comma', 184, 80, '&Comma'), check('space', 22, 100, '&Space'), check('other', 88, 100, '&Other:'), edit('char', 146, 100, 20),
                 check('one', 270, 68, 'T&reat consecutive delimiters as one'), text(285, 101, 'Text &qualifier:'), combo('quote', 370, 97, 82, [('"', '"'), ("'", "'"), ('', '{none}')]), box('', 7, 146, 486, 138, 'Data &preview'), area('#cut', 14, 180, 474, 98)]
        elif self.step_ == 2:
            o = [text(7, 14, 'This screen lets you set field widths (column breaks).'), text(7, 32, 'Lines with arrows signify a column break.'), text(22, 58, 'To CREATE a break line, click at the desired position.'),
                 text(22, 74, 'To DELETE a break line, double click on the line.'), text(22, 90, 'To MOVE a break line, click and drag it.'), box('', 7, 120, 486, 164, 'Data &preview'), area('#fixed', 14, 142, 474, 136)]
        else:
            o = [text(7, 14, 'This screen lets you select each column and set'), text(7, 28, 'the Data Format.'), text(18, 56, "'General' converts numeric values to numbers, date"), text(18, 70, 'values to dates, and all remaining values to text.'),
                 btn('!advanced', 76, 104, 78, '&Advanced...'), box('', 268, 6, 225, 92, 'Column data format'), radio('format', 278, 27, '&General', 'GENERAL'), radio('format', 278, 46, '&Text', 'TEXT'), radio('format', 278, 65, '&Date:', 'DATE'),
                 combo('date', 336, 65, 66, self.PLACES), radio('format', 278, 84, 'Do not &import column (skip)', 'SKIP', same=True), text(292, 117, 'D&estination:')] + ref('to', 366, 117, 127) + [box('', 7, 130, 486, 154, 'Data &preview'), area('#cutout', 14, 152, 474, 126)]
        return o + [btn('!cancel', 199, 306, 72, 'Cancel'), btn('!back', 277, 306, 72, '< &Back'), btn('!next', 349, 306, 72, '&Next >'), btn('!ok', 427, 306, 66, '&Finish')]

    def area(self, key, o):
        if key in ('#raw', '#cut', '#fixed', '#cutout'):
            return Preview(self, key[1:])
        return super().area(key, o)

    def made(self):
        self.w['!back'].set_sensitive(self.step_ > 1); self.w['!next'].set_sensitive(self.step_ < 3)
        if self.step_ < 3:
            self.ok = self.w['!next']
        k = [x for x in ('tab', 'semicolon', 'comma', 'space', 'other', 'char', 'one', 'quote') if x in self.w]
        if k:
            self.w['char'].set_max_length(1)
            self.w['char'].connect('changed', lambda e: self.w['other'].set_active(bool(e.get_text())))
            self.changed(k, self.redo)
        if self.step_ == 3:
            self.changed(['format', 'date'], self.formatted)
            self.choose(self.col)

    def redo(self):
        self.old = dict(self.old, **self.collect())
        self.queue_draw()

    def move(self, *a):
        super().move(*a)

    def turn(self, d):
        self.old = dict(self.old, **self.collect())
        self.step_ += d
        self.together()
        if self.step_ == 1:
            next(b for v, b in self.w['kind'] if v == self.old['kind']).grab_focus()
        else:
            (self.w['!next'] if self.step_ < 3 else self.w['!ok']).grab_focus()

    def press_next(self):
        if self.step_ < 3:
            self.turn(1)

    def press_back(self):
        self.turn(-1)

    def press_advanced(self):
        got = NumberSigns.open(self, {'values': {'point': self.old['point'], 'comma_': self.old['comma_']}})
        if got:
            self.old.update(got)

    def wide(self):
        if self.step_ == 1 or self.step_ == 2 and self.old['kind'] == 'fixed':
            return max((len(t) for t in self.lines), default=0)
        return sum(w + 1 for w, _ in self.columns())

    def cut(self):
        o = self.old
        if o['kind'] == 'fixed':
            b = [0] + sorted(self.breaks)
            return [[t[x:y].strip() for x, y in zip(b, b[1:] + [None])] for t in self.lines]
        marks = [c for k, c in (('tab', '\t'), ('semicolon', ';'), ('comma', ','), ('space', ' ')) if o[k]] + ([o['char']] if o['other'] and o['char'] else [])
        return [split(t, marks, o['quote'], o['one']) for t in self.lines]

    def columns(self):
        key_ = (str(self.old), tuple(self.breaks), self.step_)
        if getattr(self, '_cut', (None,))[0] != key_:
            got = self.cut()
            n = max((len(r) for r in got), default=1)
            cols = []
            for j in range(n):
                c = [r[j] if j < len(r) else '' for r in got]
                cols.append((max(8 if self.step_ == 3 else 1, min(255, max(map(len, c)))), c))
            self._cut = (key_, cols)
        return self._cut[1]

    def choose(self, j):
        self.col = j
        f = self.formats.get(j, 'GENERAL')
        self.ready = False
        self.show_value('format', f if f in ('GENERAL', 'TEXT', 'SKIP') else 'DATE')
        if f not in ('GENERAL', 'TEXT', 'SKIP'):
            self.show_value('date', f)
        self.ready = True
        self.queue_draw()

    def formatted(self):
        if not self.ready:
            return
        f = self.value('format')
        self.formats[self.col] = self.value('date') if f == 'DATE' else f
        self.queue_draw()

    def good(self, v):
        o = dict(self.old, **v)
        v.clear()
        v.update({k: o[k] for k in ('kind', 'tab', 'semicolon', 'comma', 'space', 'other', 'char', 'one', 'quote', 'to', 'point', 'comma_')})
        self.old = o
        v['breaks'] = sorted(self.breaks)
        v['formats'] = [self.formats.get(j, 'GENERAL') for j in range(len(self.columns()))]
        return True

    def key(self, w, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not isinstance(self.get_focus(), Gtk.Button):
            self.press_next() if self.step_ < 3 else self.on_ok()
            return True
        return super().key(w, ev)


class NumberSigns(Inner):
    title, W, H = 'Advanced Text Import Settings', 300, 154

    def content(self):
        return [text(8, 14, 'Settings used to recognize numeric data'), text(8, 44, '&Decimal separator:'), combo('point', 130, 44, 60, [('.', '.'), (',', ',')]), text(8, 70, '&Thousands separator:'),
                combo('comma_', 130, 70, 60, [(',', ','), ('.', '.'), ("'", "'"), (' ', ' ')]), text(8, 100, 'Note: Numbers will be displayed using the numeric settings'), text(8, 113, 'specified in the Regional Settings control panel.'), btn('!ok', 134, 137, 75, 'OK'), btn('!cancel', 217, 137, 75, 'Cancel')]

    def good(self, v):
        if v['point'] == v['comma_']:
            message(self, 'The decimal separator and the thousands separator must be different.', Gtk.MessageType.WARNING, EXCEL)
            return False
        return True


def split(t, marks, quote, one):
    """a line into its fields (the same rules in paneless_xl.py)"""
    out, now, i, inside = [], '', 0, False
    while i < len(t):
        c = t[i]
        if inside:
            if c == quote and t[i + 1:i + 2] == quote:
                now += c
                i += 1
            elif c == quote:
                inside = False
            else:
                now += c
        elif quote and c == quote and not now:
            inside = True
        elif c in marks:
            out.append(now)
            now = ''
            while one and t[i + 1:i + 2] and t[i + 1] in marks:
                i += 1
        else:
            now += c
        i += 1
    return out + [now]


BOXES = {'Excel.FilterList': FilterList} | {'Excel.' + c.__name__: c for c in list(globals().values()) if isinstance(c, type) and issubclass(c, Frame) and c.__module__ == __name__}
