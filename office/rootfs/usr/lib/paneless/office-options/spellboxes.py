"""Spelling and Grammar of Word 2000, Spelling of Excel 2000 and PowerPoint 2000, and Language.  Written by us; places and letters after pictures of the original
windows (Excel's and Language's after Microsoft's descriptions).  Started through boxes.py; the words come from Office (paneless_spell.py)."""
import json
import os
import sys

import window
from boxes import (Box, Gtk, Gdk, GLib, Pango, btn, check, combo, edit, fill_list, lst, message, picked, say, text)

NOTHING = '(No Spelling Suggestions)'
NAMES = {'word': 'Microsoft Word', 'excel': 'Microsoft Excel', 'powerpoint': 'Microsoft PowerPoint'}


def tell(parent, t, app):
    message(parent, t, Gtk.MessageType.INFO, NAMES[app])


def question(d, app, *buttons):
    """a message box: the letter of a button answers it without Alt too, as in Windows; the last button is the default"""
    d.set_title(NAMES[app])
    keys = {}
    for name, r in buttons:
        d.add_button(name, r)
        if '_' in name:
            keys[name[name.index('_') + 1].lower()] = r
    d.set_default_response(buttons[-1][1])

    def letter(_w, ev):
        r = keys.get(chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower())
        if r is not None and not ev.state & Gdk.ModifierType.CONTROL_MASK:
            d.response(r)
            return True
    d.connect('key-press-event', letter)
    r = d.run()
    d.destroy()
    return r


YESNO = ('_No', Gtk.ResponseType.NO), ('_Yes', Gtk.ResponseType.YES)


def yes(parent, t, app):
    return question(Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.QUESTION, text=t), app, *YESNO) == Gtk.ResponseType.YES


class SpellBox(Box):
    """what the three windows have in common: a word, what to do with it, the next word"""
    def __init__(self, data, xid, keys):
        self.wait, self.state = False, data['state']
        super().__init__(data, xid, keys)

    def made(self):
        GLib.idle_add(self.come, self.state)

    def act(self, what, **more):
        if self.wait:
            return
        self.wait = True
        say({'ask': dict(more, act=what)})

    def told(self, m):
        self.wait = False
        if 'suggestions' in m:
            self.suggest(m['suggestions'])
        elif 'options' in m:
            self.options(m['options'])
        elif m.get('locked'):
            tell(self, 'This text cannot be changed: the document, sheet or slide is protected.', self.app)
        elif 'state' in m:
            self.come(m['state'])

    def come(self, st):
        for q in ('top', 'more'):
            if q in st:
                if yes(self, st[q], self.app):
                    self.act(q)
                else:
                    self.destroy()
                return False
        if 'end' in st:
            self.hide()                                     # the box is gone before the message comes, as in Office
            tell(None, st['end'], self.app)
            self.destroy()
            return False
        self.state = st
        self.show_word(st)
        return False

    def suggest(self, items):
        tv = self.w['#list']
        fill_list(tv, items or [NOTHING], 0)
        self.none = not items
        if self.none:
            tv.get_selection().unselect_all()

    none = True

    def chosen(self):
        i = picked(self.w['#list'])
        m = self.w['#list'].get_model()
        return '' if self.none or i < 0 else m[i][1]

    def options(self, data):
        w = window.Options(data, 0, self._keys)
        w.set_transient_for(self)
        w.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        page = 'Spelling & Grammar'
        if page in w.tabs.names:
            w.tabs.choose(page)
        w.show_all()
        Gtk.main()
        self.act('again')

    def on_ok(self):
        pass

    def press_ignore(self): self.act('ignore')
    def press_ignoreall(self): self.act('ignoreall')
    def press_undo(self): self.act('undo')
    def press_close(self): self.destroy()


class WordSpelling(SpellBox):
    title, W, H = 'Spelling and Grammar', 453, 277

    def content(self):
        return [text(6, 13, 'Not in Dictionary&:', 200, key='#what'), lst('sentence', 7, 22, 328, 81, edit=True), btn('!ignore', 346, 32, 101, '&Ignore'),
                btn('!ignoreall', 346, 61, 101, 'I&gnore All'), btn('!add', 346, 92, 101, '&Add'),
                text(6, 112, 'Suggestio&ns:', key='#sugg'), lst('#list', 7, 121, 328, 80), btn('!change', 346, 132, 101, '&Change'), btn('!changeall', 346, 162, 101, 'Change A&ll'),
                btn('!autocorrect', 346, 191, 101, 'AutoCo&rrect'), check('grammar' if self.data['grammar'] else '', 7, 236, 'Chec&k grammar'),
                btn('!options', 148, 259, 89, '&Options...'), btn('!undo', 247, 259, 89, '&Undo'), btn('!close', 346, 259, 101, 'Cancel')]

    def has(self, key):
        return key in ('sentence', 'grammar') or super().has(key)

    def made(self):
        tv, b = self.w['sentence'], self.w['sentence'].get_buffer()
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.set_accepts_tab(False)
        b.create_tag('all', family='Times New Roman', size=10 * Pango.SCALE)
        b.create_tag('red', foreground='#FF0000', weight=Pango.Weight.BOLD)
        self.filling = False
        b.connect('changed', self.typed)
        b.connect_after('insert-text', lambda b, _i, _t, _n: b.apply_tag_by_name('all', b.get_start_iter(), b.get_end_iter()))
        self.w['#list'].connect('row-activated', lambda *_: self.press_change())
        self.w['#what'].set_mnemonic_widget(tv); self.w['#sugg'].set_mnemonic_widget(self.w['#list'])
        super().made()

    def show_word(self, st):
        b, (x, y) = self.w['sentence'].get_buffer(), st['at']
        self.set_title('Spelling and Grammar: ' + st['name'])
        self.filling = True
        b.set_text(st['sentence'])
        b.apply_tag_by_name('red', b.get_iter_at_offset(x), b.get_iter_at_offset(y))
        self.filling = False
        self.w['sentence'].set_editable(st['clean'])
        b.place_cursor(b.get_iter_at_offset(y))
        self.w['sentence'].scroll_to_iter(b.get_iter_at_offset(y), 0, False, 0, 0)
        self.w['#what'].set_text_with_mnemonic('Repeated Word_:' if st['repeated'] else 'Not in Dictionary_:')
        self.edited = False
        self.suggest([] if st['repeated'] else st['suggestions'])
        if st['repeated']:
            self.w['#list'].get_model().clear()
        self.label('!change', '_Delete' if st['repeated'] else '_Change')
        self.links()
        self.set_default(self.w['!ignore'])
        (self.w['#list'] if not self.none else self.w['!ignore']).grab_focus()

    def label(self, key, t):
        b = self.w[key]
        lab = b.get_child()
        while isinstance(lab, Gtk.Bin):
            lab = lab.get_child()
        if isinstance(lab, Gtk.Label):
            lab.set_text_with_mnemonic(t)
        else:
            b.set_label(t)

    edited = False

    def typed(self, _b):
        if not self.filling and not self.edited:
            self.edited = True
            self.links()

    def links(self):
        st, e = self.state, self.edited
        self.label('!ignore', '_Undo Edit' if e else '_Ignore')
        rep = st['repeated']
        for key, on in (('!ignoreall', not e and not rep), ('!add', not e and not rep), ('!change', e or rep or not self.none), ('!changeall', not e and not rep and not self.none),
                        ('!autocorrect', not e and not rep and not self.none), ('!undo', st['undo'] and not e), ('#list', not e)):
            self.w[key].set_sensitive(on)
        if self.data['readonly']:
            for key in ('!change', '!changeall', '!autocorrect'):
                self.w[key].set_sensitive(False)

    def press_ignore(self):
        if self.edited:
            self.show_word(self.state)
        else:
            self.act('ignore')

    def press_change(self):
        if self.edited:
            self.act('sentence', to=self.value('sentence').replace('\n', ' '))
        elif self.state['repeated']:
            self.act('delete')
        elif self.chosen():
            self.act('change', to=self.chosen())

    def press_changeall(self):
        if self.chosen():
            self.act('changeall', to=self.chosen())

    def press_autocorrect(self):
        if self.chosen():
            self.act('autocorrect', to=self.chosen())

    def press_add(self): self.act('add', dictionary=self.data['dictionaries'][0][0])
    def press_options(self): self.act('options')


class PowerPointSpelling(SpellBox):
    title, W, H = 'Spelling', 404, 182

    def content(self):
        return [text(8, 20, 'Not in Dictionar&y:', 92, key='#what'), edit('word', 101, 20, 294), text(8, 49, 'Change &to:', key='#to'), edit('to', 101, 49, 134),
                text(8, 73, 'Suggestio&ns:', key='#sugg'), lst('#list', 107, 64, 126, 55), btn('!ignore', 245, 50, 71, '&Ignore'), btn('!ignoreall', 325, 50, 71, 'I&gnore All'),
                btn('!change', 245, 78, 71, '&Change'), btn('!changeall', 325, 78, 71, 'Change A&ll'), btn('!add', 245, 106, 71, '&Add'), btn('!suggest', 325, 106, 71, '&Suggest'),
                text(8, 161, 'Add &words to:'), combo('dictionary', 101, 160, 134, [tuple(x) for x in self.data['dictionaries']]),
                btn('!autocorrect', 245, 161, 71, 'AutoCo&rrect'), btn('!close', 325, 161, 71, 'Close')]

    def has(self, key):
        return key in ('word', 'to') or super().has(key)

    def made(self):
        self.w['word'].set_editable(False)
        self.w['#sugg'].set_mnemonic_widget(self.w['#list'])
        self.w['to'].connect('changed', lambda *_: self.links())
        self.w['#list'].get_selection().connect('changed', lambda *_: self.w['to'].set_text(self.chosen()) if self.chosen() and self.w['#list'].has_focus() else None)
        self.w['#list'].connect('row-activated', lambda *_: self.press_change())
        super().made()

    def show_word(self, st):
        self.w['#what'].set_text_with_mnemonic('Repeated Word:' if st['repeated'] else 'Not in Dictionar_y:')
        self.w['word'].set_text(st['word'])
        self.suggest(st['suggestions'])
        self.w['to'].set_text('' if st['repeated'] else st['suggestions'][0] if st['suggestions'] else st['word'])
        WordSpelling.label(self, '!change', '_Delete' if st['repeated'] else '_Change')
        self.links()
        self.set_default(self.w['!ignore'])
        self.w['to'].grab_focus()

    def links(self):
        st, t = self.state, self.value('to')
        rep = st.get('repeated')
        lock = self.data['readonly']
        for key, on in (('!ignoreall', not rep), ('!add', not rep), ('!suggest', bool(t.strip())), ('!change', not lock), ('!changeall', not rep and bool(t) and not lock),
                        ('!autocorrect', not rep and bool(t.strip()) and t != st.get('word') and not lock)):
            self.w[key].set_sensitive(on)

    def press_change(self):
        if self.state['repeated'] and not self.value('to').strip():
            self.act('delete')
        else:
            self.act('change', to=self.value('to'))

    def press_changeall(self): self.act('changeall', to=self.value('to'))
    def press_autocorrect(self): self.act('autocorrect', to=self.value('to'))
    def press_add(self): self.act('add', dictionary=self.value('dictionary'))
    def press_suggest(self): self.act('suggest', word=self.value('to'))

    def suggest(self, items):
        super().suggest(items)
        if items and self.w['#list'].get_mapped() and not self.wait:
            self.w['#list'].grab_focus() if self.w['!suggest'].has_focus() else None


class ExcelSpelling(PowerPointSpelling):
    title, W, H = 'Spelling', 404, 236

    def content(self):
        return [text(8, 16, 'Not in Dictionary:', 92, key='#what'), text(101, 16, '', 290, key='#word'), text(8, 42, 'Change &to:', key='#to'), edit('to', 101, 42, 134),
                text(8, 66, 'Suggestio&ns:', key='#sugg'), lst('#list', 101, 57, 134, 68), btn('!ignore', 245, 43, 71, '&Ignore'), btn('!ignoreall', 325, 43, 71, 'I&gnore All'),
                btn('!change', 245, 71, 71, '&Change'), btn('!changeall', 325, 71, 71, 'Change A&ll'), btn('!add', 245, 99, 71, '&Add'), btn('!suggest', 325, 99, 71, '&Suggest'),
                text(8, 141, 'Add &words to:'), combo('dictionary', 101, 140, 134, [tuple(x) for x in self.data['dictionaries']]), btn('!autocorrect', 245, 141, 71, 'AutoCo&rrect'),
                check('always', 8, 168, 'Alwa&ys suggest'), check('upper', 112, 168, 'Ignor&e UPPERCASE'), btn('!undo', 245, 169, 71, '&Undo Last'),
                btn('!close', 325, 169, 71, 'Cancel'), text(8, 200, 'Cell Value:'), text(68, 200, '', 328, key='#cell')]

    def has(self, key):
        return key == 'always' or super().has(key)

    def made(self):
        self.w['word'] = Gtk.Entry()                        # never shown: Excel has a line of text there
        self.w['always'].set_active(True)
        for key in ('#cell', '#word'):
            self.w[key].set_ellipsize(Pango.EllipsizeMode.END)
        self.w['upper'].connect('toggled', self.upper)
        super().made()

    def upper(self, w):
        say({'upper': w.get_active()})
        self.act('again')

    def show_word(self, st):
        if not self.w['always'].get_active():
            st = dict(st, suggestions=[])
        super().show_word(st)
        self.w['#word'].set_text(st['word'])
        self.w['#cell'].set_text(' '.join(st['cell'].split()))
        self.w['!undo'].set_sensitive(st['undo'])


class Spelling(SpellBox):
    """a name for boxes.py: the window of the program that asks"""
    def __new__(cls, data, xid, keys):
        while 'word' not in data['state']:                  # nothing wrong so far: no box yet
            st = data['state']
            if 'end' in st:
                over(st['end'], data['app'], xid, Gtk.MessageType.INFO, ('OK', Gtk.ResponseType.OK))
                sys.exit(0)
            q = 'top' if 'top' in st else 'more'
            if over(st[q], data['app'], xid, Gtk.MessageType.QUESTION, *YESNO) != Gtk.ResponseType.YES:
                sys.exit(0)
            say({'ask': {'act': q}})
            m = {}
            while 'state' not in m:
                m = json.loads(window.read_line() or sys.exit(0))
            data['state'] = m['state']
        return {'word': WordSpelling, 'excel': ExcelSpelling, 'powerpoint': PowerPointSpelling}[data['app']](data, xid, keys)


def over(t, app, xid, kind, *buttons):
    """a message over Office's window"""
    d = Gtk.MessageDialog(modal=True, message_type=kind, text=t)
    d.app, d.xid = app, xid
    d.connect('realize', lambda w: window.Frame.over(w, w))
    GLib.io_add_watch(sys.stdin.fileno(), GLib.PRIORITY_DEFAULT, GLib.IOCondition.HUP, lambda *_: os._exit(0))      # Office has gone
    return question(d, app, *buttons)


class Language(Box):
    title, W, H = 'Language', 305, 245

    def __init__(self, data, xid, keys):
        if data['app'] != 'word':
            self.H = 216
        super().__init__(data, xid, keys)

    def content(self):
        return [text(7, 14, '&Mark selected text as:', key='#mark'), lst('#list', 7, 24, 205, 145)] + (
            [text(7, 182, 'The spelling checker and other proofing tools automatically'), text(7, 195, 'use dictionaries of the selected language, if available.'),
             check('none', 7, 218, 'Do not check &spelling or grammar')] if self.app_now() == 'word' else
            [text(7, 186, 'The speller automatically uses dictionaries of the'), text(7, 199, 'selected language, if available.')]) + [
            btn('!ok', 223, 34, 75, 'OK'), btn('!cancel', 223, 62, 75, 'Cancel'), btn('!default', 223, 157, 75, '&Default...')]

    def app_now(self):
        return self.data['app']

    def made(self):
        self.rows = sorted(self.data['languages'], key=lambda x: (not x[2], x[0].lower()))
        tv = self.w['#list']
        m = Gtk.ListStore(bool, str, str)
        for name, tag, there in self.rows:
            m.append([there, name, tag])
        for c in tv.get_columns():
            tv.remove_column(c)
        c, pic, t = Gtk.TreeViewColumn(), Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        c.pack_start(pic, False); c.pack_start(t, True)
        mark = tick()
        c.set_cell_data_func(pic, lambda _c, r, m, it, *_a: r.set_property('surface', mark if m[it][0] else None))
        c.add_attribute(t, 'text', 1)
        tv.append_column(c)
        window.rows(tv, 13)
        pic.set_fixed_size(24, 13)
        tv.set_model(m)
        tv.set_enable_search(True); tv.set_search_column(1)
        at = next((i for i, x in enumerate(self.rows) if x[1] == self.old['language']), None)
        if at is not None:
            tv.set_cursor(Gtk.TreePath(at)); tv.scroll_to_cell(Gtk.TreePath(at), None, True, 0.4, 0)
        else:
            tv.get_selection().unselect_all()
        self.w['#mark'].set_mnemonic_widget(tv)
        tv.connect('row-activated', lambda *_: self.on_ok())

    def tag(self):
        m, it = self.w['#list'].get_selection().get_selected()
        return m[it][2] if it is not None else None

    def collect(self):
        out = super().collect()
        if self.ready:
            out['language'] = self.tag()
        return out

    def press_default(self):
        m, it = self.w['#list'].get_selection().get_selected()
        if it is None:
            return
        if yes(self, 'Do you want to change the default language to %s?\n\nThis change will affect all new documents.' % m[it][1], self.app):
            say({'default': m[it][2]})


def tick():
    """ABC with a tick: the language has a spelling checker"""
    import cairo
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 20, 11)
    cr = cairo.Context(s)
    window.rgb(cr, window.INK)
    rows = ('.#..##..##', '#.#.#.#.#.', '###.##..#.', '#.#.#.#.#.', '#.#.##..##')
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c == '#':
                cr.rectangle(x, y, 1, 1)
    cr.fill()
    cr.set_source_rgb(0, 0, .5)
    for x, y in ((8, 7), (9, 8), (10, 9), (11, 8), (12, 7), (13, 6), (14, 5), (9, 7), (10, 8), (11, 7), (12, 6), (13, 5), (14, 4)):
        cr.rectangle(x, y, 1, 1)
    cr.fill()
    return s
