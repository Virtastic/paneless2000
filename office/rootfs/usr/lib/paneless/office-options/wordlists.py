"""Word 2000's Bullets and Numbering with its Customize boxes (see boxes.py; the work is done by Office, pythonpath/paneless_wordlists.py).  The first page was
measured in a picture of the original window, the two others are drawn in the same way after Microsoft's descriptions.
A list is {'heads': bool, 'levels': [nine of {k: 'b' sign | 'n' number, char, font, type, pre, post, up, start, align, at, text, look}]}, lengths in inches."""
import copy

from boxes import Inner, btn, group, fill_list, picked, message, say, Gtk, Gdk, GLib, Pango, fill, edge, rgb, BLACK, FACE, SHADOW, WINDOW
from pages import text, radio, edit, combo, spin, lst, area
from wordboxes import WordTabs, number, shown, WORD
from wordformat import Choice, More, OneSymbol, Signs, StyleFont, GREY
from wordmore import ask, letter, tile, roman

TYPES = [(4, '1, 2, 3, ...'), (2, 'I, II, III, ...'), (3, 'i, ii, iii, ...'), (0, 'A, B, C, ...'), (1, 'a, b, c, ...'), (64, '01, 02, 03, ...'), (5, '(none)')]
ALIGN = [('left', 'Left'), ('center', 'Centered'), ('right', 'Right')]


def figure(n, kind):
    return '%02d' % n if kind == 64 else '' if kind == 5 else roman(n, kind)


def label(levels, i, counts=None):
    """what stands before a paragraph of level i"""
    lv = levels[i]
    if lv['k'] == 'b':
        return lv['char']
    counts = counts or [x.get('start', 1) for x in levels]
    return lv['pre'] + '.'.join(figure(counts[j], levels[j]['type']) for j in range(i - lv['up'], i + 1) if levels[j]['k'] == 'n' and levels[j]['type'] != 5) + lv['post']


def same(a, b):
    x, y = a['levels'][0], b['levels'][0]
    return x['k'] == y['k'] and all(x[k] == y[k] for k in (('char', 'font') if x['k'] == 'b' else ('type', 'pre', 'post')))


def sign(w, cr, lv, px, cx, cy):
    """a sign of a list, its middle at (cx, cy)"""
    Signs.font = lv['font']
    lay = Signs.letter(Signs, w, ord(lv['char'][:1] or ' '), px)
    r = lay.get_pixel_extents()[0]
    rgb(cr, BLACK)
    cr.move_to(round(cx - r.x - r.width / 2), round(cy - r.y - r.height / 2))
    from gi.repository import PangoCairo
    PangoCairo.show_layout(cr, lay)


def list_picture(w, cr, lists, kind, i):
    """one of the eight pictures, 95 x 102"""
    if i == 0:
        letter(w, cr, 'None', 'Arial', 16, 29, 41)
        return
    s = lists[i - 1]
    lv = s['levels']
    if kind != 'o':
        for r in range(3):
            y, x = 18 + 28 * r, 30
            if lv[0]['k'] == 'b':
                sign(w, cr, lv[0], 14, 14, y + 1)
            else:
                x = min(80, max(30, 10 + letter(w, cr, label(lv, 0, [lv[0]['start'] + r]), 'Times New Roman', 13, 6, y - 8)[0]))
            fill(cr, x, y, 80 - x, 2, GREY); fill(cr, 30, y + 14, 50, 2, GREY)
        return
    for r in range(3):
        y, x = (18 + 28 * r, 6 + 9 * r) if not s['heads'] else (18 + 28 * r, 6)
        if lv[r]['k'] == 'b':
            sign(w, cr, lv[r], 13, x + 6, y + 1)
            n = 12
        else:
            n = letter(w, cr, label(lv, r, [1] * 9), 'Times New Roman', 12, x, y - 8)[0]
        if s['heads']:
            n += letter(w, cr, ' Heading %d' % (r + 1), 'Times New Roman', 12, x + n, y - 8, SHADOW)[0]
        if x + n + 5 < 84:
            fill(cr, x + n + 5, y, 84 - x - n - 5, 2, GREY)


class ListTabs(WordTabs):
    LETTERS = {'Bulleted': 'B', 'Numbered': 'N', 'Outline Numbered': 'u'}


KIND = {'Bulleted': 'b', 'Numbered': 'n', 'Outline Numbered': 'o'}


class Bullets(More):
    title, W, H = 'Bullets and Numbering', 404, 264
    letters, tabs_class, wide, left = ListTabs.LETTERS, ListTabs, 74, ('reset', 'Reset')

    def content(self):
        self.lists, self.std, self.cards = self.data['lists'], self.data['std'], {}
        out = {}
        for name, k in KIND.items():
            page = [area('#' + k, 5, 8, 393, 211), btn('!customize_' + k, 315, 243, 83, 'Cus&tomize...')]
            if k == 'b':
                page.append(btn('!picture', 225, 243, 83, '&Picture...'))
            elif k == 'n':
                page += [radio('num', 13, 233, '&Restart numbering', 'restart'), radio('num', 13, 252, '&Continue previous list', 'go')]
            out[name] = page
        return out

    def area(self, key, o):
        k = key[1:]
        rects = [(99 * (i % 4), 108 * (i // 4), 95, 102) for i in range(8)]

        def draw(cr, i, on):
            x, y, w, h = rects[i]
            tile(cr, x, y, w, h, on)
            cr.save()
            cr.rectangle(x + 5, y + 5, w - 10, h - 10); cr.clip()
            cr.translate(x, y)
            list_picture(self, cr, self.lists[k], k, i)
            cr.restore()
        self.cards[k] = Choice(self, rects, draw, self.data['at'][k], 4, lambda _i: self.turned(), self.on_ok)
        return self.cards[k]

    def made(self):
        super().made()
        self.tabs.show_all()
        self.tabs.choose(self.data['tab'])
        self.tabs.book.connect('notify::visible-child', lambda *_: self.turned())
        self.was = dict(self.data['at'])
        self.new = {}
        self.turned()
        GLib.idle_add(lambda: self.cards[self.kind_()].grab_focus() and False)

    def kind_(self):
        return KIND[self.tabs.at]

    def turned(self):
        k = self.kind_()
        at = self.cards[k].at
        self.w['!customize_' + k].set_sensitive(at > 0)
        self.w['!left'].set_sensitive(at > 0 and self.lists[k][at - 1] != self.std[k][at - 1])
        prev = self.data['prev']
        go = k == 'n' and at > 0 and prev is not None and same(self.lists[k][at - 1], prev)
        self.on('num', go)
        if k == 'n' and not go:
            self.show_value('num', 'restart')

    def pictures(self):
        return {}

    def press_reset(self):
        k, at = self.kind_(), self.cards[self.kind_()].at
        if ask(self, 'Do you want to reset this gallery position to the default setting?'):
            self.lists[k][at - 1] = copy.deepcopy(self.std[k][at - 1])
            self.new[k, at] = True
            self.cards[k].queue_draw()
            self.turned()

    def customize(self):
        k, at = self.kind_(), self.cards[self.kind_()].at
        one = self.lists[k][at - 1]
        cls = {'b': CustomBullets, 'n': CustomNumbers, 'o': CustomOutline}[k]
        got = cls.open(self, {'values': cls.values(one, self.data), 'list': copy.deepcopy(one), 'fonts': self.data['fonts'], 'look': self.data['look'], 'normal': self.data['normal'], 'std': self.lists['b']})
        if got is not None:
            self.lists[k][at - 1] = got['list']
            self.new[k, at] = True
            self.on_ok()                                        # as Word: the list is made at once

    press_customize_b = press_customize_n = press_customize_o = customize

    def press_picture(self):
        self.picture = True
        self.on_ok()

    picture = False

    def right(self, v):
        k = self.kind_()
        at = self.cards[k].at
        v.update(kind=k, at=at, list=self.lists[k][at - 1] if at > 0 else None, lists=self.lists, picture=self.picture,
                 new=at != self.was[k] or (k, at) in self.new or k != KIND[self.data['tab']] and at > 0)
        return True


class Custom(Inner, More):
    """what the three Customize boxes share"""
    PREVIEW = (100, 120)

    def __init__(self, data, xid, keys):
        for k in ('at', 'text'):
            self.stepper(k, 0.05, '"', 0, 22)
        self.lv, self.level = data['list']['levels'], 0
        super().__init__(data, xid, keys)

    def show_now(self):
        self.w['#preview'].queue_draw()

    def draw_preview(self, _w, cr):
        W, H = self.PREVIEW
        fill(cr, 0, 0, W, H, WINDOW); edge(cr, 0, 0, W, H, 'sunken')
        cr.rectangle(3, 3, W - 6, H - 6); cr.clip()
        rows = self.level_rows()
        for y in (8, 14):
            fill(cr, 10, y, W - 20, 2, GREY)
        for r, (i, counts) in enumerate(rows):
            y, lv = 24 + r * (H - 42) // max(1, len(rows)), self.lv[i]
            a, t = 10 + round(lv['at'] * 24), 10 + round(lv['text'] * 24)
            if lv['k'] == 'b':
                sign(self, cr, lv, 12, a + 4, y + 4)
            else:
                letter(self, cr, label(self.lv, i, counts), 'Times New Roman', 11, a, y - 3)
            n = self.create_pango_layout(label(self.lv, i, counts)).get_pixel_size()[0] if lv['k'] == 'n' else 8
            x = max(t, a + n + 3)
            fill(cr, x, y + 3, max(0, W - 10 - x), 2, BLACK if i == self.level else GREY)
            if len(rows) < 6:
                fill(cr, t, y + 10, max(0, W - 10 - t), 2, BLACK if i == self.level else GREY)

    def level_rows(self):
        s = self.lv[0].get('start', 1)
        return [(0, [s + r]) for r in range(3)]

    def lengths(self, v):
        ok = self.measure('at', v, '"', 0, 22) and self.measure('text', v, '"', 0, 22)
        return ok

    def press_font(self):
        lv = self.lv[self.level]
        look = self.data['look']
        got = StyleFont.open(self, {'values': dict(look['values'], **{k: x for g in lv.get('look') or [] for k, x in g.items() if k in look['values']}), 'mixed': [], 'text': '', 'fonts': self.data['fonts'], 'colors': dict(look['colors']), 'flash': look.get('flash')})
        if got is not None and got.get('changed'):
            lv['look'] = (lv.get('look') or []) + [got]
            self.show_now()


class CustomBullets(Custom):
    title, W, H = 'Customize Bulleted List', 340, 214

    @staticmethod
    def values(one, _data):
        x = one['levels'][0]
        return {'at': shown(x['at'], '"'), 'text': shown(x['text'], '"')}

    def content(self):
        one = self.lv[0]
        self.signs = [(one['char'], one['font'])] + [(b['levels'][0]['char'], b['levels'][0]['font']) for b in self.data['std'] if b['levels'][0]['char'] != one['char']]
        self.signs = self.signs[:6]
        return [group(12, 'Bullet character', 5, 224), area('#signs', 13, 24, 210, 38), btn('!font', 13, 81, 84, '&Font...'), btn('!bullet', 103, 81, 84, '&Bullet...'),
                group(110, 'Bullet position', 5, 224), text(13, 131, 'Indent &at:'), spin('at', 93, 131, 64, 0, 0, turn='turn_at'),
                group(160, 'Text position', 5, 224), text(13, 181, '&Indent at:'), spin('text', 93, 181, 64, 0, 0, turn='turn_text'),
                btn('!ok', 257, 14, 75, 'OK'), btn('!cancel', 257, 41, 75, 'Cancel'), text(236, 72, 'Preview'), area('#preview', 236, 81, 97, 120)]
    PREVIEW = (97, 120)

    def area(self, key, o):
        if key == '#signs':
            rects = [(35 * i, 0, 32, 36) for i in range(6)]

            def draw(cr, i, on):
                x = rects[i][0]
                tile(cr, x, 0, 32, 36, on)
                if i < len(self.signs):
                    sign(self, cr, {'char': self.signs[i][0], 'font': self.signs[i][1]}, 16, x + 16, 18)
            self.row = Choice(self, rects, draw, 0, 1, self.took, self.on_ok)
            return self.row
        return super().area(key, o)

    def made(self):
        super().made()
        for k in ('at', 'text'):
            self.w[k].connect('changed', lambda *_: self.follow())

    def follow(self):
        for k in ('at', 'text'):
            n = number(self.value(k), '"')
            if n is not None:
                self.lv[0][k] = n
        self.show_now()

    def took(self, i):
        if i < len(self.signs):
            self.lv[0].update(k='b', char=self.signs[i][0], font=self.signs[i][1])
            self.show_now()

    def press_bullet(self):
        one = self.lv[0]
        got = OneSymbol.open(self, {'values': {'font': one['font']}, 'fonts': self.data['fonts'], 'normal': self.data['normal'], 'keys': {}, 'char': one['char']})
        if got is not None:
            font = got['font'] or self.data['normal']
            self.signs[self.row.at] = (got['char'], font)
            self.took(self.row.at)
            self.row.queue_draw()

    def right(self, v):
        if not self.lengths(v):
            return False
        self.lv[0].update(at=v['at'], text=v['text'])
        v['list'] = self.data['list']
        return True


class Numbers(Custom):
    """the controls of a numbered level"""
    @staticmethod
    def values(one, _data):
        x = one['levels'][0]
        return {'format': label(one['levels'], 0), 'type': x['type'] if x['k'] == 'n' else 'b', 'start': x.get('start', 1), 'align': x['align'], 'at': shown(x['at'], '"'), 'text': shown(x['text'], '"'), 'up': 0}

    def made(self):
        super().made()
        self.busy = False
        self.fresh()
        self.changed(['type', 'align'], self.follow)
        for k in ('at', 'text', 'start'):
            self.w[k].connect('changed', lambda *_: self.follow())
        self.w['format'].connect('changed', lambda *_: self.written())

    def middle(self):
        lv = self.lv[self.level]
        return label([dict(x, pre='', post='') for x in self.lv], self.level) if lv['k'] == 'n' else ''

    def fresh(self):
        self.busy = True
        lv = self.lv[self.level]
        self.w['format'].set_text(label(self.lv, self.level) if lv['k'] == 'n' else '')
        self.on('format', lv['k'] == 'n'); self.on('start', lv['k'] == 'n' and lv['type'] != 5)
        self.busy = False
        self.show_now()

    def written(self):
        """the number in the text is LibreOffice's; what stands before and behind it is the author's"""
        if self.busy:
            return
        t, m, lv = self.value('format'), self.middle(), self.lv[self.level]
        if m and m in t:
            i = t.index(m) if lv['pre'] == '' or not t.startswith(lv['pre']) else t.find(m, len(lv['pre'])) if t.find(m, len(lv['pre'])) >= 0 else t.index(m)
            lv['pre'], lv['post'] = t[:i], t[i + len(m):]
        else:                                                   # the number has been taken out
            lv.update(type=5, up=0, pre=t, post='')
            self.busy = True
            self.show_value('type', 5)
            self.busy = False
        self.show_now()

    def follow(self):
        if self.busy:
            return
        lv = self.lv[self.level]
        kind = self.value('type')
        if kind == 'b':
            if lv['k'] != 'b':
                lv.update(k='b', char='\uf0b7', font='Symbol')
        else:
            if lv['k'] == 'b':
                lv.update(k='n', pre='', post='.', up=0)
            if lv['type'] == 5 and kind != 5 and not lv['post']:
                lv['post'] = '.' if not lv['pre'] else ''
            lv['type'] = kind
        lv['align'] = self.value('align')
        for k in ('at', 'text'):
            n = number(self.value(k), '"')
            if n is not None:
                lv[k] = n
        t = self.value('start')
        if str(t).isdigit():
            lv['start'] = max(0, int(t))
        self.fresh()

    def right(self, v):
        if not self.lengths(v):
            return False
        v['list'] = self.data['list']
        return True


class CustomNumbers(Numbers):
    title, W, H = 'Customize Numbered List', 354, 226
    PREVIEW = (97, 130)

    def content(self):
        return [group(12, 'Number format', 5, 236), edit('format', 13, 34, 130), btn('!font', 157, 34, 78, '&Font...'),
                text(13, 61, '&Number style:'), combo('type', 13, 79, 130, TYPES), text(157, 61, '&Start at:'), spin('start', 157, 79, 62, 0, 32767),
                group(110, 'Number position', 5, 236), combo('align', 13, 131, 88, ALIGN), text(116, 131, '&Aligned at:'), spin('at', 177, 131, 64, 0, 0, turn='turn_at'),
                group(163, 'Text position', 5, 236), text(13, 184, '&Indent at:'), spin('text', 77, 184, 64, 0, 0, turn='turn_text'),
                btn('!ok', 271, 14, 75, 'OK'), btn('!cancel', 271, 41, 75, 'Cancel'), text(250, 72, 'Preview'), area('#preview', 250, 81, 97, 130)]


class CustomOutline(Numbers):
    title, W, H = 'Customize Outline Numbered List', 432, 246
    PREVIEW = (118, 150)

    def content(self):
        return [group(12, 'Number format', 5, 294), text(13, 32, 'Le&vel'), lst('#levels', 13, 42, 42, 90), text(66, 32, 'Number f&ormat:'), edit('format', 66, 50, 140), btn('!font', 216, 50, 78, '&Font...'),
                text(66, 75, '&Number style:'), combo('type', 66, 93, 140, TYPES + [('b', 'Bullet')]), text(216, 75, '&Start at:'), spin('start', 216, 93, 62, 0, 32767),
                text(66, 119, 'Previous level n&umbers:'), combo('up', 194, 119, 84, [(i, 'None' if not i else str(i)) for i in range(9)]), btn('!bullet', 216, 144, 78, '&Bullet...'),
                group(166, 'Number position', 5, 294), combo('align', 13, 187, 88, ALIGN), text(116, 187, '&Aligned at:'), spin('at', 180, 187, 64, 0, 0, turn='turn_at'),
                group(210, 'Text position', 5, 294), text(13, 230, '&Indent at:'), spin('text', 77, 230, 64, 0, 0, turn='turn_text'),
                btn('!ok', 349, 14, 75, 'OK'), btn('!cancel', 349, 41, 75, 'Cancel'), text(306, 72, 'Preview'), area('#preview', 306, 81, 118, 150)]

    def level_rows(self):
        return [(i, [1] * 9) for i in range(9)]

    def made(self):
        super().made()
        fill_list(self.w['#levels'], [str(i + 1) for i in range(9)], 0)
        self.w['#levels'].get_selection().connect('changed', lambda s: s.count_selected_rows() and self.go(picked(self.w['#levels'])))
        self.changed(['up'], self.upped)
        self.go(0)

    def go(self, i):
        self.level = i
        lv = self.lv[i]
        self.busy = True
        self.show_value('type', lv['type'] if lv['k'] == 'n' else 'b')
        self.show_value('align', lv['align']); self.show_value('up', lv['up'])
        for k in ('at', 'text'):
            self.w[k].set_text(shown(lv[k], '"'))
        self.w['start'].set_text(str(lv.get('start', 1)))
        self.fresh()

    def fresh(self):
        super().fresh()
        lv = self.lv[self.level]
        self.on('up', lv['k'] == 'n' and lv['type'] != 5 and self.level > 0)
        self.w['!bullet'].set_sensitive(lv['k'] == 'b')

    def upped(self):
        if not self.busy:
            n = min(self.value('up') or 0, self.level)
            self.lv[self.level]['up'] = n
            if n != self.value('up'):
                self.busy = True
                self.show_value('up', n)
                self.busy = False
            self.fresh()

    def press_bullet(self):
        lv = self.lv[self.level]
        got = OneSymbol.open(self, {'values': {'font': lv['font']}, 'fonts': self.data['fonts'], 'normal': self.data['normal'], 'keys': {}, 'char': lv['char']})
        if got is not None:
            lv.update(char=got['char'], font=got['font'] or self.data['normal'])
            self.show_now()
