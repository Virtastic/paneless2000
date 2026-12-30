"""Macros of Word 2000, Macro of Excel 2000 and PowerPoint 2000, and Excel's Macro Options.  Written by us after pictures of the original windows (PowerPoint's and
Macro Options after Microsoft's descriptions).  The work is done by Office (paneless_macros.py)."""
import re

from boxes import Box, Inner, Gtk, btn, combo, edit, fill_list, head, lst, picked, say, text
from spellboxes import yes

ALL, OWN, HERE = 'all', 'application', 'document'


class MacroOptions(Inner):
    title, W, H = 'Macro Options', 330, 196

    def content(self):
        return [text(8, 16, 'Macro name:'), text(8, 34, self.data['name'].replace('&', '&&'), 310), text(8, 62, 'Shortcut &key:', key='#k'), text(24, 84, 'Ctrl+', key='#ctrl'), edit('key', 82, 84, 28),
                text(8, 108, '&Description:', key='#d'), lst('text', 8, 117, 314, 38, edit=True), btn('!ok', 166, 177, 75, 'OK'), btn('!cancel', 247, 177, 75, 'Cancel')]

    def made(self):
        self.w['#k'].set_mnemonic_widget(self.w['key']); self.w['#d'].set_mnemonic_widget(self.w['text'])
        self.w['text'].get_buffer().set_text(self.old['text'])
        self.w['text'].set_wrap_mode(Gtk.WrapMode.WORD)
        self.w['key'].set_max_length(1)
        self.w['key'].connect('changed', lambda *_: self.shift())
        self.shift()

    def shift(self):
        self.w['#ctrl'].set_text('Ctrl+Shift+' if self.value('key').isupper() else 'Ctrl+')

    def good(self, v):
        v['text'] = self.value('text')
        if v['key'] and not re.fullmatch('[A-Za-z]', v['key']):
            return self.wrong('key', 'Shortcut keys must be a letter.')
        return True

    def has(self, key):
        return key == 'text' or super().has(key)

    def fill_in(self):
        self.show_value('key', self.old['key'])


class Macros(Box):
    def __init__(self, data, xid, keys):
        word = data['app'] == 'word'
        self.title, self.W, self.H = ('Macros', 447, 301) if word else ('Macro', 396, 287)
        data = dict(data, values=dict(data['values'], where=ALL))
        super().__init__(data, xid, keys)

    def places(self):
        d = self.data['document']
        return {'word': [(ALL, 'All active templates and documents'), (OWN, 'Normal (global template)'), (HERE, d + ' (document)')],
                'excel': [(ALL, 'All Open Workbooks'), (HERE, 'This Workbook'), (OWN, 'PERSONAL.XLS')],
                'powerpoint': [(ALL, 'All open presentations'), (HERE, d), (OWN, 'Personal macros')]}[self.app]

    def content(self):
        if self.app == 'word':
            x, w = 337, 104
            return [text(6, 16, '&Macro name:', key='#n'), edit('name', 6, 35, 315), lst('#list', 14, 45, 307, 158), text(6, 224, 'M&acros in:'), combo('where', 66, 224, 255, self.places()),
                    text(6, 247, 'Descri&ption:', key='#d'), lst('about', 6, 255, 315, 38, edit=True)] + [
                btn(k, x, y, w, t) for k, y, t in (('!run', 35, '&Run'), ('!cancel', 61, 'Cancel'), ('!step', 97, '&Step Into'), ('!edit', 123, '&Edit'), ('!create', 160, '&Create'),
                                                   ('!delete', 186, '&Delete'), ('!organize', 212, 'Or&ganizer...'))]
        x, w = 307, 84
        rows = [('!run', 36, '&Run'), ('!cancel', 66, 'Cancel'), ('!step', 101, '&Step Into'), ('!edit', 131, '&Edit'), ('!create', 166, '&Create'), ('!delete', 196, '&Delete')]
        if self.app == 'excel':
            rows.append(('!options', 225, '&Options...'))
        return [text(6, 16, '&Macro name:', key='#n'), edit('name', 6, 35, 290), lst('#list', 6, 45, 290, 160), text(6, 221, 'M&acros in:' if self.app == 'excel' else 'M&acro in:'),
                combo('where', 90, 221, 206, self.places()), head(243, 'Description', 6), text(6, 259, '', 380, key='#about')] + [btn(k, x, y, w, t) for k, y, t in rows]

    def made(self):
        w = self.w
        w['#n'].set_mnemonic_widget(w['name'])
        w['!step'].set_sensitive(False)                         # LibreOffice's editor cannot start a macro halted at its first line
        if '#d' in w:
            w['#d'].set_mnemonic_widget(w['about'])
            w['about'].set_wrap_mode(Gtk.WrapMode.WORD)
        self.changed(['where'], self.show_list)
        w['name'].connect('changed', lambda *_: self.links())
        w['#list'].get_selection().connect('changed', self.taken)
        w['#list'].connect('row-activated', lambda *_: self.press_run())
        self.show_list()

    busy = False

    def show_list(self):
        at = self.value('where')
        self.rows = [r for r in self.data['macros'] if at in (ALL, r['where'])]
        names = [r['name'].lower() for r in self.rows]
        for r in self.rows:
            r['shown'] = r['name'] if names.count(r['name'].lower()) == 1 else r['module'] + '.' + r['name']
            if self.app == 'excel' and r['where'] == OWN:
                r['shown'] = 'PERSONAL.XLS!' + r['shown']
        self.rows.sort(key=lambda r: r['shown'].lower())
        self.busy = True
        fill_list(self.w['#list'], [r['shown'] for r in self.rows])
        self.busy = False
        self.w['name'].set_text(self.rows[0]['shown'] if self.rows else '')
        self.w['name'].grab_focus()
        self.links()

    def taken(self, _sel):
        if not self.busy and self.rows:
            i = picked(self.w['#list'])
            if 0 <= i < len(self.rows):
                self.w['name'].set_text(self.rows[i]['shown'])

    def macro(self):
        t = self.value('name').strip().lower()
        return next((r for r in self.rows if r['shown'].lower() == t), None)

    def links(self):
        r, t = self.macro(), self.value('name').strip()
        for k in ('!run', '!edit', '!options'):
            if k in self.w:
                self.w[k].set_sensitive(r is not None)
        self.w['!delete'].set_sensitive(r is not None and not r['locked'])
        self.w['!create'].set_sensitive(r is None and bool(re.fullmatch(r'[A-Za-z]\w*', t)) and not (self.value('where') == HERE and self.data['locked']))
        self.set_default(self.w['!run'] if r is not None else self.w['!create'])
        about = r['text'] if r is not None else ''
        if '#about' in self.w:
            self.w['#about'].set_text(about)
        elif r is not None or not self.w['about'].get_editable():
            self.w['about'].get_buffer().set_text(about)
        if 'about' in self.w:
            self.w['about'].set_editable(r is None)
        if r is not None:
            i = self.rows.index(r)
            if picked(self.w['#list']) != i:
                self.busy = True
                self.w['#list'].set_cursor(Gtk.TreePath(i))
                self.busy = False

    def told(self, m):
        self.data['macros'] = m['macros']
        self.show_list()

    def leave(self, **v):
        say({'ok': v})
        self.destroy()

    def on_ok(self):
        self.press_run() if self.macro() is not None else self.press_create()

    def press_run(self):
        if self.macro() is not None:
            self.leave(act='run', macro=self.macro())

    def press_edit(self): self.leave(act='edit', macro=self.macro())
    def press_organize(self): self.leave(act='organize')

    def press_create(self):
        if self.w['!create'].get_sensitive():
            self.leave(act='create', name=self.value('name').strip(), about=self.value('about') or '', where=HERE if self.value('where') == HERE or self.app != 'word' and self.value('where') == ALL else OWN)

    def press_delete(self):
        r = self.macro()
        if yes(self, 'Do you want to delete macro %s?' % r['shown'], self.app):
            say({'ask': {'delete': r}})

    def press_options(self):
        r = self.macro()
        v = MacroOptions.open(self, {'name': r['shown'], 'values': {'key': r['key'], 'text': r['text']}})
        if v is not None:
            say({'ask': {'options': r, 'key': v['key'], 'text': v['text']}})
