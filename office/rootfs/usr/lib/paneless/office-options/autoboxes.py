"""AutoCorrect of Word 2000 (four pages), Excel 2000 and PowerPoint 2000 (one), and AutoCorrect Exceptions.  Written by us: the first page after a picture of the original
window, the others after Microsoft's descriptions.  Started through boxes.py; the work is done by Office (paneless_autocorrect.py)."""
import window
from boxes import Box, Inner, Gtk, GLib, box, btn, check, combo, edit, fill_list, head, lst, radio, say, text
from spellboxes import yes


def two_columns(tv, first):
    """a list of pairs with a line between them, 15 pixels each, as in the original"""
    for c in tv.get_columns():
        tv.remove_column(c)
    m = Gtk.ListStore(str, str)
    for i in range(2):
        r = Gtk.CellRendererText()
        c = Gtk.TreeViewColumn('', r, text=i)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c.set_fixed_width(first if i == 0 else 200)
        tv.append_column(c)
    window.rows(tv, 15)
    tv.set_fixed_height_mode(True)
    tv.set_grid_lines(Gtk.TreeViewGridLines.BOTH)
    tv.set_enable_search(False)
    tv.set_model(m)
    return m


class Words(Inner):
    """AutoCorrect Exceptions"""
    title, W, H = 'AutoCorrect Exceptions', 268, 208
    KEYS = {'first': ('Don\'t &capitalize after:', 'First Letter'), 'caps': ('Do&n\'t correct:', 'INitial CAps')}

    def content(self):
        out = {}
        for k, (t, page) in self.KEYS.items():
            out[page] = [text(6, 13, t, key='#l' + k), edit('e_' + k, 6, 32, 168), lst('#' + k, 6, 42, 168, 134), btn('!add_' + k, 184, 32, 78, '&Add'), btn('!del_' + k, 184, 61, 78, '&Delete'),
                         check('a_' + k, 6, 190, 'A&utomatically add words to list')]
        if self.app == 'word':
            out['Other Corrections'] = [text(6, 13, 'Do&n\'t correct:', off=True), edit('', 6, 32, 168), lst('#other', 6, 42, 168, 134), btn('!add_other', 184, 32, 78, '&Add'),
                                        btn('!del_other', 184, 61, 78, '&Delete'), check('', 6, 190, 'A&utomatically add words to list')]
        return out

    def made(self):
        self.lists = {k: list(self.data[k]) for k in self.KEYS}
        for k in self.KEYS:
            self.show_list(k, -1)
            self.w['#l' + k].set_mnemonic_widget(self.w['e_' + k])
            self.w['e_' + k].connect('changed', lambda _w, k=k: self.links(k, True))
            self.w['#' + k].get_selection().connect('changed', lambda _s, k=k: self.taken(k))
            self.links(k)
        if '#other' in self.w:
            for x in ('#other', '!add_other', '!del_other'):
                self.w[x].set_sensitive(False)

    busy = False

    def show_list(self, k, at):
        self.busy = True
        fill_list(self.w['#' + k], self.lists[k], at)
        if at < 0:
            self.w['#' + k].get_selection().unselect_all()
        self.busy = False

    def at(self, k):
        m, it = self.w['#' + k].get_selection().get_selected()
        return m.get_path(it).get_indices()[0] if it is not None else -1

    def taken(self, k):
        i = self.at(k)
        if not self.busy and i >= 0:
            self.busy = True
            self.w['e_' + k].set_text(self.lists[k][i])
            self.busy = False
            self.links(k)

    def links(self, k, typed=False):
        t = self.value('e_' + k).strip()
        if typed and not self.busy:
            self.busy = True
            hit = next((i for i, x in enumerate(self.lists[k]) if t and x.lower().startswith(t.lower())), None)
            if hit is not None and self.lists[k][hit] == t:
                self.w['#' + k].set_cursor(Gtk.TreePath(hit))
            else:
                self.w['#' + k].get_selection().unselect_all()
                if hit is not None:
                    self.w['#' + k].scroll_to_cell(Gtk.TreePath(hit), None, True, 0, 0)
            self.busy = False
        self.w['!add_' + k].set_sensitive(bool(t) and t not in self.lists[k])
        self.w['!del_' + k].set_sensitive(t in self.lists[k])
        if self.tabs is not None:
            self.set_default(self.w['!add_' + k] if self.w['!add_' + k].get_sensitive() and self.w['e_' + k].has_focus() else self.ok)

    def add_word(self, k):
        t = self.value('e_' + k).strip()
        if k == 'first' and not t.endswith('.'):
            t += '.'
        if t not in self.lists[k]:
            self.lists[k] = sorted(self.lists[k] + [t], key=str.lower)
        self.w['e_' + k].set_text('')
        self.show_list(k, self.lists[k].index(t))
        self.w['#' + k].get_selection().unselect_all()
        self.w['e_' + k].grab_focus()
        self.links(k)

    def del_word(self, k):
        i = self.lists[k].index(self.value('e_' + k).strip())
        del self.lists[k][i]
        self.show_list(k, -1)
        self.w['e_' + k].set_text('')
        self.w['e_' + k].grab_focus()

    def press_add_first(self): self.add_word('first')
    def press_del_first(self): self.del_word('first')
    def press_add_caps(self): self.add_word('caps')
    def press_del_caps(self): self.del_word('caps')

    def good(self, v):
        v['lists'] = self.lists
        return True


class AutoCorrect(Box):
    title, W, H = 'AutoCorrect', 392, 359

    def __init__(self, data, xid, keys):
        self.title = 'AutoCorrect: ' + data['name']
        self.pairs = sorted(([a, b] for a, b in data['pairs']), key=lambda x: x[0].lower())
        self.begun = dict(self.pairs)
        self.lists, self.auto = None, dict(data['auto'])
        self.texts, self.added, self.gone = list(data.get('texts', [])), [], []
        if data['app'] != 'word':
            self.H = 379
        super().__init__(data, xid, keys)

    def first_page(self, x, y, more):
        """x, y: where the page begins"""
        o = [check('twocaps', x + 14, y + 22, 'C&orrect TWo INitial CApitals'), check('sentence', x + 14, y + 46, 'Capitalize first letter of &sentences'), check('days', x + 14, y + 71, 'Capitalize &names of days'),
             check('capslock', x + 14, y + 95, 'Correct accidental usage of cAPS &LOCK key'), btn('!exceptions', x + 298, y + 23, 89, '&Exceptions...'),
             box('', x + 4, y + 118, 384, 237 if more else 220), check('replace', x + 14, y + 118, 'Replace &text as you type'), text(x + 14, y + 137, '&Replace:', key='#rep'),
             text(x + 95, y + 137, '&With:', key='#with')]
        if more:
            o += [radio('', x + 133, y + 137, '&Plain text', True), radio('', x + 219, y + 137, '&Formatted text', False)]
        return o + [edit('short', x + 14, y + 154, 81), edit('long', x + 95, y + 154, 284), lst('#pairs', x + 16, y + 186, 365, 108), btn('!add', x + 191, y + 317, 89, '&Add'),
                    btn('!delete', x + 289, y + 317, 89, '&Delete')] + ([check('', x + 14, y + 340, 'Automatically use su&ggestions from the spelling checker')] if more else [])

    def content(self):
        if self.app != 'word':
                return self.first_page(0, -6, False) + [btn('!ok', 232, 360, 75, 'OK'), btn('!cancel', 313, 360, 75, 'Cancel')]
        def col(x, y, items): return [check(k, x, y + 19 * i, t, on) for i, (k, t, on) in enumerate(items)]
        typed = [head(14, 'Apply as you type')] + col(13, 34, (('t_headings', 'He&adings', False), ('t_borders', '&Borders', False), ('t_tables', '&Tables', False), ('t_bullets', 'A&utomatic bulleted lists', False),
                                                          ('t_numbers', 'Automatic &numbered lists', False)))
        typed += [head(136, 'Replace as you type')] + col(13, 156, (('t_quotes', '"Straight quotes" with \u201c&smart quotes\u201d', False), ('t_ordinals', '&Ordinals (1st) with superscript', False),
                                                               ('t_fractions', '&Fractions (1/2) with fraction character (\u00bd)', False), ('t_symbols', 'Symbol &characters (--) with symbols (\u2014)', False),
                                                               ('t_bold', '*Bold* and _italic_ with &real formatting', False), ('t_links', '&Internet and network paths with hyperlinks', False)))
        typed += [head(277, 'Automatically as you type')] + col(13, 297, (('', 'Format beginning of &list item like the one before it', False), ('', '&Define styles based on your formatting', False)))
        later = [head(14, 'Apply')] + col(13, 34, (('f_headings', 'He&adings', False), ('', '&Lists', False), ('f_bullets', 'A&utomatic bulleted lists', False), ('', 'Other &paragraphs', False)))
        later += [head(117, 'Replace')] + col(13, 137, (('', '"Straight quotes" with \u201csmart &quotes\u201d', False), ('f_ordinals', '&Ordinals (1st) with superscript', False),
                                                  ('', '&Fractions (1/2) with fraction character (\u00bd)', False), ('f_symbols', 'Symbol &characters (--) with symbols (\u2014)', False),
                                                  ('f_bold', '*Bold* and _italic_ with &real formatting', False), ('f_links', '&Internet and network paths with hyperlinks', False)))
        later += [head(258, 'Preserve')] + col(13, 278, (('f_styles', '&Styles', False),)) + [head(304, 'Always AutoFormat')] + col(13, 324, (('', 'Plain &text WordMail documents', False),))
        texts = [check('tip', 8, 14, '&Show AutoComplete tip for AutoText and dates'), text(8, 38, 'To accept the AutoComplete tip, press Enter'),
                 text(8, 62, 'Enter AutoTe&xt entries here:', key='#entry'), edit('entry', 8, 81, 272), lst('#texts', 8, 91, 272, 124), btn('!t_add', 290, 81, 94, '&Add'), btn('!t_delete', 290, 110, 94, '&Delete'),
                 btn('!t_insert', 290, 139, 94, '&Insert'), btn('!t_toolbar', 290, 168, 94, 'Sho&w Toolbar'), text(8, 229, 'Preview'), lst('look', 8, 238, 376, 82, edit=True),
                 text(8, 338, 'Loo&k in:', off=True), combo('', 64, 338, 320, shown='All active templates')]
        return {'AutoCorrect': self.first_page(0, 0, True), 'AutoFormat As You Type': typed, 'AutoText': texts, 'AutoFormat': later}

    def has(self, key):
        return key in ('short', 'long', 'look') or super().has(key)

    def made(self):
        w = self.w
        self.model = two_columns(w['#pairs'], 85)
        self.show_pairs()
        w['#rep'].set_mnemonic_widget(w['short']); w['#with'].set_mnemonic_widget(w['long'])
        w['short'].set_max_length(31); w['long'].set_max_length(255)
        self.busy = False
        w['short'].connect('changed', lambda *_: self.typed())
        w['long'].connect('changed', lambda *_: self.links())
        w['#pairs'].get_selection().connect('changed', self.pair_taken)
        w['long'].set_text(self.data.get('selected', '')[:255])
        self.links()
        if self.app == 'word':
            for a, b in (('t_bullets', 't_numbers'), ('t_numbers', 't_bullets')):       # one setting in LibreOffice
                w[a].connect('toggled', lambda c, b=b: w[b].set_active(c.get_active()))
            w['look'].set_editable(False)
            w['#entry'].set_mnemonic_widget(w['entry'])
            w['!t_toolbar'].set_sensitive(False)                # LibreOffice has no such toolbar
            w['entry'].set_text(' '.join(self.data['selected'].split())[:32])
            self.show_texts()
            w['entry'].connect('changed', lambda *_: self.entry_typed())
            w['#texts'].get_selection().connect('changed', self.text_taken)
            w['#texts'].connect('row-activated', lambda *_: self.press_t_insert())
            self.text_links()
            if self.data['page'] != 'AutoCorrect':
                self.get_child().show_all()                 # a page that is not visible cannot be chosen
                self.tabs.choose(self.data['page'])
                GLib.idle_add(lambda: w['entry'].grab_focus() and False)
            else:
                GLib.idle_add(lambda: w['long' if self.data['selected'] else 'short'].grab_focus() and False)
        else:
            GLib.idle_add(lambda: w['short'].grab_focus() and False)

    # -- the pairs
    def show_pairs(self, at=None):
        self.busy = True
        tv = self.w['#pairs']
        tv.set_model(None)
        self.model.clear()
        for a, b in self.pairs:
            self.model.append([a, b])
        tv.set_model(self.model)
        tv.get_selection().unselect_all()
        if at is not None:
            tv.scroll_to_cell(Gtk.TreePath(at), None, True, 0, 0)
        self.busy = False

    def hit(self):
        t = self.value('short')
        return next((i for i, x in enumerate(self.pairs) if x[0] == t), None) if t else None

    def typed(self):
        if self.busy:
            return
        t = self.value('short').lower()
        i = self.hit()
        if i is None and t:
            i = next((n for n, x in enumerate(self.pairs) if x[0].lower() >= t), len(self.pairs) - 1)
        if i is not None and i >= 0 and self.pairs:
            self.busy = True
            self.w['#pairs'].scroll_to_cell(Gtk.TreePath(i), None, True, 0, 0)
            if self.hit() is not None:
                self.w['#pairs'].get_selection().select_path(Gtk.TreePath(i))
                self.w['long'].set_text(self.pairs[i][1])
            else:
                self.w['#pairs'].get_selection().unselect_all()
            self.busy = False
        self.links()

    def pair_taken(self, sel):
        m, it = sel.get_selected()
        if it is None or self.busy:
            return
        self.busy = True
        self.w['short'].set_text(m[it][0]); self.w['long'].set_text(m[it][1])
        self.busy = False
        self.links()

    def links(self):
        a, b, i = self.value('short').strip(), self.value('long'), self.hit()
        self.w['!add'].set_sensitive(bool(a and b) and (i is None or self.pairs[i][1] != b))
        self.label(self.w['!add'], '_Replace' if i is not None and self.pairs[i][1] != b and b else '_Add')
        self.w['!delete'].set_sensitive(i is not None)
        self.set_default(self.w['!add'] if self.w['!add'].get_sensitive() and self.w['long'].has_focus() else self.ok)

    @staticmethod
    def label(b, t):
        lab = b.get_child()
        while isinstance(lab, Gtk.Bin):
            lab = lab.get_child()
        lab.set_text_with_mnemonic(t) if isinstance(lab, Gtk.Label) else b.set_label(t)

    def press_add(self):
        a, b, i = self.value('short').strip(), self.value('long'), self.hit()
        if i is not None:
            self.pairs[i][1] = b
        else:
            self.pairs = sorted(self.pairs + [[a, b]], key=lambda x: x[0].lower())
        self.clear(next(n for n, x in enumerate(self.pairs) if x[0] == a))

    def press_delete(self):
        i = self.hit()
        del self.pairs[i]
        self.clear(min(i, len(self.pairs) - 1) if self.pairs else None)

    def clear(self, at):
        self.show_pairs(at)
        self.busy = True
        self.w['short'].set_text(''); self.w['long'].set_text('')
        self.busy = False
        self.links()
        self.w['short'].grab_focus()

    def press_exceptions(self):
        now = self.lists or {k: self.data[k] for k in ('first', 'caps')}
        v = Words.open(self, dict(now, values={'e_first': '', 'e_caps': '', 'a_first': self.auto['first'], 'a_caps': self.auto['caps']}))
        if v is not None:
            self.lists, self.auto = v['lists'], {'first': v['a_first'], 'caps': v['a_caps']}

    # -- AutoText
    def show_texts(self):
        self.busy = True
        fill_list(self.w['#texts'], [x[0] for x in self.texts], 0)
        self.w['#texts'].get_selection().unselect_all()
        self.busy = False

    def text_hit(self):
        t = self.value('entry').strip().lower()
        return next((i for i, x in enumerate(self.texts) if x[0].lower() == t), None) if t else None

    def entry_typed(self):
        if self.busy:
            return
        t = self.value('entry').strip().lower()
        i = next((n for n, x in enumerate(self.texts) if t and x[0].lower().startswith(t)), None)
        self.busy = True
        if i is None:
            self.w['#texts'].get_selection().unselect_all()
        else:
            self.w['#texts'].scroll_to_cell(Gtk.TreePath(i), None, False, 0, 0)
            if self.text_hit() is not None:
                self.w['#texts'].get_selection().select_path(Gtk.TreePath(self.text_hit()))
        self.busy = False
        self.text_links()

    def text_taken(self, sel):
        m, it = sel.get_selected()
        if it is None or self.busy:
            return
        self.busy = True
        self.w['entry'].set_text(m[it][1])
        self.busy = False
        self.text_links()

    def text_links(self):
        i = self.text_hit()
        self.w['!t_add'].set_sensitive(bool(self.data['selected'] and self.value('entry').strip()))
        self.w['!t_delete'].set_sensitive(i is not None)
        self.w['!t_insert'].set_sensitive(i is not None)
        b = self.w['look'].get_buffer()
        if i is None:
            b.set_text('')
        elif self.texts[i][1]:
            say({'ask': {'text': self.texts[i][1]}})
        else:
            b.set_text(self.data['selected'])

    def told(self, m):
        if 'text' in m:
            self.w['look'].get_buffer().set_text(m['text'])

    def press_t_add(self):
        t, i = self.value('entry').strip(), self.text_hit()
        if i is not None:
            if not yes(self, 'Do you want to redefine the AutoText entry?', self.app):
                return
            if self.texts[i][1]:
                self.gone.append(self.texts[i][1])
            t = self.texts[i][0]
            del self.texts[i]
        self.added = [x for x in self.added if x != t] + [t]
        self.texts = sorted(self.texts + [[t, '']], key=lambda x: x[0].lower())
        self.show_texts()
        self.entry_typed()

    def press_t_delete(self):
        i = self.text_hit()
        t, key = self.texts.pop(i)
        if key:
            self.gone.append(key)
        self.added = [x for x in self.added if x != t]
        self.show_texts()
        self.w['entry'].set_text('')

    def press_t_insert(self):
        self.insert = self.texts[self.text_hit()][0]
        self.on_ok()

    insert = None

    def good(self, v):
        now = dict(self.pairs)
        v['new'] = {a: b for a, b in now.items() if self.begun.get(a) != b}
        v['gone'] = [a for a in self.begun if a not in now]
        v['auto'] = self.auto
        for k in ('first', 'caps'):
            v[k] = self.lists[k] if self.lists else None
        v.update(texts_new=self.added, texts_gone=self.gone, insert=self.insert)
        return True
