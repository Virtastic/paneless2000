"""Word 2000's Envelopes and Labels with Envelope Options, Label Options and the details of a label (see boxes.py; the work is done by Office,
pythonpath/paneless_wordmail.py).  Drawn after Microsoft's descriptions: no picture of the original windows was found."""
from boxes import Inner, btn, group, fill_list, picked, message, say, Gtk, GLib, fill, edge, rgb, BLACK, SHADOW, WINDOW
from pages import text, check, radio, edit, combo, spin, lst, area
from wordboxes import WordTabs, number, shown, WORD
from wordformat import More, StyleFont
from wordmore import ask

# (name, width, height) in inches
ENVELOPES = [('Size 10        (4 1/8 x 9 1/2 in)', 9.5, 4.125), ('Size 6 3/4     (3 5/8 x 6 1/2 in)', 6.5, 3.625), ('Monarch        (3 7/8 x 7 1/2 in)', 7.5, 3.875), ('Size 9          (3 7/8 x 8 7/8 in)', 8.875, 3.875),
             ('Size 11        (4 1/2 x 10 3/8 in)', 10.375, 4.5), ('Size 12        (4 3/4 x 11 in)', 11, 4.75), ('DL               (110 x 220 mm)', 220 / 25.4, 110 / 25.4), ('C4               (229 x 324 mm)', 324 / 25.4, 229 / 25.4),
             ('C5               (162 x 229 mm)', 229 / 25.4, 162 / 25.4), ('C6               (114 x 162 mm)', 162 / 25.4, 114 / 25.4), ('C65             (114 x 229 mm)', 229 / 25.4, 114 / 25.4)]
MM = 25.4
# (number, kind, top, side, vertical pitch, horizontal pitch, height, width, across, down)
AVERY = [('5160', 'Address', .5, .19, 1, 2.75, 1, 2.63, 3, 10), ('5161', 'Address', .5, .16, 1, 4.19, 1, 4, 2, 10), ('5162', 'Address', .83, .16, 1.33, 4.19, 1.33, 4, 2, 7), ('5163', 'Shipping', .5, .16, 2, 4.19, 2, 4, 2, 5),
         ('5164', 'Shipping', .5, .16, 3.33, 4.19, 3.33, 4, 2, 3), ('5165', 'Full Sheet', 0, 0, 11, 8.5, 11, 8.5, 1, 1), ('5167', 'Return Address', .5, .3, .5, 2.06, .5, 1.75, 4, 20), ('5260', 'Address', .5, .19, 1, 2.75, 1, 2.63, 3, 10),
         ('5261', 'Address', .5, .16, 1, 4.19, 1, 4, 2, 10), ('5262', 'Address', .83, .16, 1.33, 4.19, 1.33, 4, 2, 7), ('5263', 'Shipping', .5, .16, 2, 4.19, 2, 4, 2, 5), ('5264', 'Shipping', .5, .16, 3.33, 4.19, 3.33, 4, 2, 3),
         ('5266', 'File Folder', .5, .53, .67, 4, .67, 3.44, 2, 15), ('5267', 'Return Address', .5, .3, .5, 2.06, .5, 1.75, 4, 20), ('5371', 'Business Card', .5, .75, 2, 3.5, 2, 3.5, 2, 5), ('5384', 'Name Tag', 1, .25, 3, 4, 3, 4, 2, 3),
         ('5388', 'Index Card', 1, 1.75, 3, 5, 3, 5, 1, 3), ('5389', 'Postcard', 1, 1.25, 4, 6, 4, 6, 1, 2), ('5395', 'Name Badge', .58, .69, 2.5, 3.75, 2.33, 3.38, 2, 4)]
A4 = [('L7159', 'Address', 13, 7.2, 33.9, 66, 33.9, 63.5, 3, 8), ('L7160', 'Address', 15.1, 7.2, 38.1, 66, 38.1, 63.5, 3, 7), ('L7161', 'Address', 8.8, 7.2, 46.6, 66, 46.6, 63.5, 3, 6), ('L7162', 'Address', 12.9, 4.7, 33.9, 101.6, 33.9, 99.1, 2, 8),
      ('L7163', 'Address', 15.1, 4.7, 38.1, 101.6, 38.1, 99.1, 2, 7), ('L7164', 'Shipping', 4.5, 7.2, 72, 66, 72, 63.5, 3, 4), ('L7165', 'Shipping', 13.1, 4.7, 67.7, 101.6, 67.7, 99.1, 2, 4), ('L7166', 'Shipping', 8.8, 4.7, 93.1, 101.6, 93.1, 99.1, 2, 3),
      ('L7167', 'Shipping', 4, 5, 289.1, 199.6, 289.1, 199.6, 1, 1), ('L7168', 'Shipping', 5, 5.2, 143.5, 199.6, 143.5, 199.6, 1, 2)]
KEYS = ('name', 'kind', 'top', 'side', 'vp', 'hp', 'h', 'w', 'across', 'down')
PRODUCTS = {'Avery standard': [dict(zip(KEYS, x), pw=8.5, ph=11) for x in AVERY],
            'Avery A4 and A5 sizes': [dict(zip(KEYS, x[:2] + tuple(q / MM for q in x[2:8]) + x[8:]), pw=210 / MM, ph=297 / MM) for x in A4]}


class MailTabs(WordTabs):
    LETTERS = {'Envelopes': 'E', 'Labels': 'L'}


class Mail(More):
    title, W, H = 'Envelopes and Labels', 404, 262
    letters, tabs_class = MailTabs.LETTERS, MailTabs

    def content(self):
        column = lambda k, name: [btn('!print_' + k, 303, 24, 96, '&Print'), btn('!make_' + k, 303, 51, 96, name), btn('!cancel_' + k, 303, 78, 96, 'Cancel'), btn('!options_' + k, 303, 105, 96, '&Options...')]
        return {'Envelopes': [text(8, 14, '&Delivery address:'), lst('#to', 8, 24, 283, 78, edit=True), text(8, 124, '&Return address:'), lst('#back', 8, 134, 283, 70, edit=True), check('omit', 230, 124, 'O&mit'),
                              text(303, 132, 'Preview'), area('#envelope', 303, 142, 96, 60), text(8, 224, 'When prompted by the printer, insert an envelope in your printer\'s manual feeder.', 390)]
                             + column('e', '&Change Document' if self.data['there'] else '&Add to Document'),
                'Labels': [text(8, 14, '&Address:'), lst('#label', 8, 24, 283, 78, edit=True), check('use', 160, 14, 'Use return add&ress'), group(120, 'Print', 8, 140), radio('one', 14, 140, '&Full page of the same label', 'all'),
                           radio('one', 14, 162, 'Si&ngle label', 'one'), text(32, 186, 'Ro&w:'), spin('row', 60, 186, 40, 1, 20), text(106, 186, '&Column:'), spin('col', 150, 186, 40, 1, 9),
                           group(120, 'Label', 212, 187), text(218, 140, '', 180, key='#name'), text(218, 156, '', 180, key='#kind'), area('#sheet', 218, 168, 176, 60),
                           text(8, 244, 'Before printing, insert labels in your printer\'s manual feeder.', 390)] + column('l', 'New &Document')}

    def buttons(self, _gap):
        self.ok = Gtk.Button()                                  # the buttons stand on the pages
        self.ok.set_can_default(True)
        return Gtk.Box()

    def made(self):
        super().made()
        self.tabs.show_all()
        self.envelope, self.look, self.product = self.data['envelope'], {}, self.data['label']
        self.w['#to'].get_buffer().set_text(self.data['to'])
        self.w['#back'].get_buffer().set_text(self.data['back'])
        self.w['#label'].get_buffer().set_text(self.data['to'])
        for k in ('#to', '#back', '#label'):
            self.w[k].set_accepts_tab(False)
            self.w[k].get_buffer().connect('changed', lambda *_: self.turned())
        self.tabs.book.connect('notify::visible-child', lambda *_: self.turned())
        self.changed(['omit', 'one'], self.turned)
        self.changed(['use'], self.used)
        for k in 'el':
            self.w['!print_' + k].set_can_default(True)
        self.turned()
        GLib.idle_add(lambda: self.w['#to'].grab_focus() and False)

    def on_ok(self):
        self.go('print')

    def go(self, act):
        page = 'e' if self.tabs.at == 'Envelopes' else 'l'
        if act == 'print' and not self.data['printers']:
            message(self, 'Before you can print, you need to install a printer. To do this, click Start, point to Settings, click Printers, and then double-click Add Printer.', Gtk.MessageType.WARNING, WORD)
            return
        v = self.collect()
        back = self.value('#back').strip()
        v.update(act=act, page=page, to=self.value('#to').strip(), back=back, label=self.value('#label').strip(), envelope=self.envelope, look=self.look, product=self.product, keep=False)
        if page == 'l' and v['one'] == 'one':
            for k, most in (('row', 'down'), ('col', 'across')):
                if not str(v[k]).isdigit() or not 1 <= int(v[k]) <= self.product[most]:
                    return self.wrong(k, 'The number must be between 1 and %d.' % self.product[most])
        if page == 'e' and not v['omit'] and back and back != self.data['back'].strip():
            v['keep'] = ask(self, 'The return address has been changed. Do you want to save the new return address as the default return address?')
        say({'ok': v})
        self.destroy()

    press_print_e = press_print_l = on_ok

    def press_make_e(self):
        self.go('make')

    press_make_l = press_make_e

    def press_cancel_e(self):
        self.destroy()

    press_cancel_l = press_cancel_e

    def used(self):
        self.w['#label'].get_buffer().set_text(self.value('#back' if self.value('use') else '#to'))

    def turned(self):
        self.w['#back'].set_sensitive(not self.value('omit'))
        one = self.value('one') == 'one'
        self.on('row', one); self.on('col', one)
        self.w['!make_l'].set_sensitive(not one)
        self.w['!make_e'].set_sensitive(not self.data['locked'])
        self.w['#name'].set_text('%s, %s' % ({'Avery standard': 'Avery standard', 'Avery A4 and A5 sizes': 'Avery A4/A5'}.get(self.product.get('maker'), 'Custom'), self.product['name']))
        self.w['#kind'].set_text(self.product['kind'])
        for k in ('#envelope', '#sheet'):
            self.w[k].queue_draw()

    def draw_envelope(self, _w, cr):
        e = self.envelope
        w = 94
        h = min(58, round(w * e['h'] / e['w']))
        fill(cr, 0, 0, w, h, WINDOW)
        for q in ((0, 0, w, 1), (0, h - 1, w, 1), (0, 0, 1, h), (w - 1, 0, 1, h)):
            fill(cr, *q, BLACK)
        if not self.value('omit') and self.value('#back').strip():
            for r in range(3):
                fill(cr, 5, 5 + 3 * r, 20, 1, SHADOW)
        x, y = self.place()
        for r in range(4 if self.value('#to').strip() else 0):
            fill(cr, round(x / e['w'] * w), round(y / e['h'] * h) + 3 * r, 28, 1, BLACK)
        for r in range(7):
            fill(cr, w - 14, 4 + r, 9, 1, SHADOW if r in (0, 6) else (224, 224, 224))

    def place(self):
        e = self.envelope
        return e['left'] if e.get('left') is not None else e['w'] * 0.42, e['top'] if e.get('top') is not None else e['h'] * 0.47

    def draw_sheet(self, _w, cr):
        p = self.product
        s = min(56 / p['ph'], 170 / p['pw'])
        W, H = round(p['pw'] * s), round(p['ph'] * s)
        fill(cr, 0, 0, W + 2, H + 2, BLACK); fill(cr, 1, 1, W, H, WINDOW)
        one = (int(self.value('row')) - 1, int(self.value('col')) - 1) if self.value('one') == 'one' and str(self.value('row')).isdigit() and str(self.value('col')).isdigit() else None
        for r in range(p['down']):
            for c in range(p['across']):
                x, y = 1 + round((p['side'] + c * p['hp']) * s), 1 + round((p['top'] + r * p['vp']) * s)
                fill(cr, x, y, max(1, round(p['w'] * s) - 1), max(1, round(p['h'] * s) - 1), BLACK if one is None or one == (r, c) else (192, 192, 192))

    def press_options_e(self):
        e = self.envelope
        got = EnvelopeOptions.open(self, {'values': {'size': e['size'], 'left': 'Auto' if e.get('left') is None else shown(e['left'], '"'), 'top': 'Auto' if e.get('top') is None else shown(e['top'], '"'),
                                                     'bleft': 'Auto' if e.get('bleft') is None else shown(e['bleft'], '"'), 'btop': 'Auto' if e.get('btop') is None else shown(e['btop'], '"')},
                                          'fonts': self.data['fonts'], 'looks': self.data['looks'], 'look': self.look})
        if got is not None:
            self.envelope, self.look = got['envelope'], got['look']
            self.turned()

    def press_options_l(self):
        got = LabelOptions.open(self, {'values': {'maker': self.product.get('maker') or 'Avery standard'}, 'now': self.product})
        if got is not None:
            self.product = got['product']
            self.turned()


class EnvelopeOptions(Inner, More):
    title, W, H = 'Envelope Options', 330, 240

    def content(self):
        one = lambda y, name, a, k: [group(y, name, 5, 318), btn('!font_' + k, 15, y + 28, 75, '&Font...' if k == 'to' else 'F&ont...'), text(110, y + 20, 'From &left:' if k == 'to' else 'F&rom left:'), spin(a[0], 180, y + 20, 62, 0, 0, turn='turn_' + a[0]),
                                     text(110, y + 44, 'From &top:' if k == 'to' else 'Fro&m top:'), spin(a[1], 180, y + 44, 62, 0, 0, turn='turn_' + a[1])]
        return [text(8, 16, 'Envelope &size:'), combo('size', 92, 16, 230, [(i, e[0]) for i, e in enumerate(ENVELOPES)])] + one(44, 'Delivery address', ('left', 'top'), 'to') + one(118, 'Return address', ('bleft', 'btop'), 'back') + [
            btn('!ok', 166, 222, 75, 'OK'), btn('!cancel', 248, 222, 75, 'Cancel')]

    def made(self):
        super().made()
        self.look = dict(self.data['look'])

    def turn(self, k, d):
        n = number(self.value(k), '"')
        n = (n if n is not None else 0) + d * 0.1
        self.w[k].set_text('Auto' if n <= 0 else shown(n, '"'))

    def turn_left(self, d): self.turn('left', d)
    def turn_top(self, d): self.turn('top', d)
    def turn_bleft(self, d): self.turn('bleft', d)
    def turn_btop(self, d): self.turn('btop', d)

    def font(self, k):
        look = self.data['looks'][k]
        got = StyleFont.open(self, {'values': dict(look['values'], **{a: x for g in self.look.get(k, []) for a, x in g.items() if a in look['values']}), 'mixed': [], 'text': '', 'fonts': self.data['fonts'], 'colors': dict(look['colors']), 'flash': look.get('flash')})
        if got is not None and got.get('changed'):
            self.look[k] = self.look.get(k, []) + [got]

    def press_font_to(self):
        self.font('to')

    def press_font_back(self):
        self.font('back')

    def good(self, v):
        _n, w, h = ENVELOPES[v['size']]
        e = {'size': v['size'], 'w': w, 'h': h}
        for k, most in (('left', w), ('top', h), ('bleft', w), ('btop', h)):
            t = v[k].strip()
            e[k] = None if t.lower() == 'auto' or not t else number(t, '"')
            if t and t.lower() != 'auto' and (e[k] is None or not 0 <= e[k] < most):
                return self.wrong(k, 'The measurement must be between 0" and %s.' % shown(most, '"'))
        v['envelope'], v['look'] = e, self.look
        return True


class LabelOptions(Inner, More):
    title, W, H = 'Label Options', 380, 252

    def content(self):
        return [group(12, 'Printer information', 5, 368), radio('', 15, 52, '&Laser and ink jet', 'laser'), radio('', 15, 32, 'Dot &matrix', 'dot'), text(190, 42, '&Tray:', off=True), combo('', 222, 42, 146, (), shown='Default tray'),
                text(8, 78, 'Label &products:'), combo('maker', 95, 78, 230, [(k, k) for k in PRODUCTS]), text(8, 102, 'Product n&umber:'), lst('#list', 8, 112, 170, 100),
                group(104, 'Label information', 190, 183), text(198, 124, 'Type:'), text(262, 124, '', 110, key='#kind'), text(198, 144, 'Height:'), text(262, 144, '', 110, key='#h'), text(198, 164, 'Width:'), text(262, 164, '', 110, key='#w'),
                text(198, 184, 'Page size:'), text(262, 184, '', 110, key='#page'), btn('!details', 8, 234, 75, '&Details...'), btn('', 89, 234, 80, '&New Label...'), btn('', 175, 234, 60, 'D&elete'), btn('!ok', 241, 234, 64, 'OK'), btn('!cancel', 311, 234, 64, 'Cancel')]

    def made(self):
        super().made()
        self.now = dict(self.data['now'])
        fill_list(self.w['#list'], [], 0)
        self.busy = False
        self.changed(['maker'], lambda: self.made_by(None))
        self.w['#list'].get_selection().connect('changed', lambda s: not self.busy and s.count_selected_rows() and self.took())
        self.made_by(self.now['name'])

    def made_by(self, name):
        self.busy = True
        rows = PRODUCTS[self.value('maker')]
        at = next((i for i, p in enumerate(rows) if p['name'] == name), 0)
        fill_list(self.w['#list'], ['%s - %s' % (p['name'], p['kind']) for p in rows], at)
        self.busy = False
        if name is None:
            self.took()
        else:
            self.tell_()

    def took(self):
        self.now = dict(PRODUCTS[self.value('maker')][max(0, picked(self.w['#list']))], maker=self.value('maker'))
        self.tell_()

    def tell_(self):
        p = self.now
        self.w['#kind'].set_text(p['kind']); self.w['#h'].set_text(shown(p['h'], '"')); self.w['#w'].set_text(shown(p['w'], '"'))
        self.w['#page'].set_text('Letter (8 \u00bd x 11 in)' if abs(p['pw'] - 8.5) < .01 else 'A4 (21 x 29.7 cm)')

    def press_details(self):
        got = LabelDetails.open(self, {'values': {k: shown(self.now[k], '"') for k in ('top', 'side', 'vp', 'hp', 'h', 'w')} | {k: self.now[k] for k in ('across', 'down')}, 'now': self.now})
        if got is not None:
            self.now = dict(self.now, **got['now'])
            self.tell_()

    def good(self, v):
        v['product'] = self.now
        return True


class LabelDetails(Inner, More):
    title, W, H = 'Label Details', 330, 250

    def __init__(self, data, xid, keys):
        for k in ('top', 'side', 'vp', 'hp', 'h', 'w'):
            self.stepper(k, 0.1, '"', 0, 22)
        super().__init__(data, xid, keys)

    def content(self):
        c = [text(8, 14, 'Preview'), area('#preview', 8, 24, 314, 96)]
        for i, (a, b) in enumerate(((('&Top margin:', 'top'), ('Label h&eight:', 'h')), (('&Side margin:', 'side'), ('Label &width:', 'w')), (('&Vertical pitch:', 'vp'), ('Number &across:', 'across')), (('Hori&zontal pitch:', 'hp'), ('Number &down:', 'down')))):
            y = 136 + 22 * i
            c += [text(8, y, a[0]), spin(a[1], 98, y, 58, 0, 0, turn='turn_' + a[1]), text(172, y, b[0])]
            c.append(spin(b[1], 262, y, 58, 0, 0, turn='turn_' + b[1]) if i < 2 else spin(b[1], 262, y, 58, 1, 40))
        return c + [btn('!ok', 166, 234, 75, 'OK'), btn('!cancel', 248, 234, 75, 'Cancel')]

    def draw_preview(self, _w, cr):
        fill(cr, 0, 0, 314, 96, WINDOW); edge(cr, 0, 0, 314, 96, 'sunken')
        for r in range(2):
            for c in range(3):
                x, y = 30 + c * 92, 20 + r * 40
                for q in ((x, y, 80, 1), (x, y + 32, 80, 1), (x, y, 1, 33), (x + 80, y, 1, 33)):
                    fill(cr, *q, BLACK)
        fill(cr, 12, 8, 1, 84, SHADOW); fill(cr, 12, 8, 296, 1, SHADOW)

    def good(self, v):
        for k in ('top', 'side', 'vp', 'hp', 'h', 'w'):
            if not self.measure(k, v, '"', 0, 22):
                return False
        n, p = {k: v[k] for k in ('top', 'side', 'vp', 'hp', 'h', 'w')}, self.data['now']
        n['across'], n['down'] = int(v['across']), int(v['down'])
        if n['side'] + (n['across'] - 1) * n['hp'] + n['w'] > p['pw'] + .02 or n['top'] + (n['down'] - 1) * n['vp'] + n['h'] > p['ph'] + .02 or n['h'] > n['vp'] + .001 or n['w'] > n['hp'] + .001 or not n['h'] or not n['w']:
            return self.wrong('top', 'The margins, label size, and number across or down values produce a page that is larger than the label page size.')
        v['now'] = n
        return True
