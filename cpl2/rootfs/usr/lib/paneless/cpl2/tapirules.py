"""Dialing rules on the pages of tapiui.dll: Location Information (115), New/Edit Location (102 General, 103 Area Code Rules, 104 Calling
Card), the area code rule (109) and New/Edit Calling Card (105 to 108 with its boxes 110 to 112).  What they set is kept by tapi.py and used
by every program that dials."""
import copy
import re

import tapi
import w2kdlg
from cplbase import Gtk, Gdk, GLib, Sheet, cpl, surface
from mouse import BareCell
from w2kdlg import DlgPage, S, add_page, fit_sheet

M = 'tapiui'
OK = Gtk.ResponseType.OK


def T(n, *a):
    s = S(M, n)
    for i, v in enumerate(a, 1):
        s = s.replace('%%%d!d!' % i, str(v)).replace('%%%d' % i, str(v))
    return s


def dialog(*a, **k):
    d = w2kdlg.dialog(*a, **k)
    d.page.show_all()
    return d


def warn(win, n, title=59):
    cpl.message(win, T(n), Gtk.MessageType.WARNING, T(title) if title else None)


def ask(win, n):
    d = Gtk.MessageDialog(transient_for=win, modal=True, message_type=Gtk.MessageType.QUESTION, text=T(n))
    d.set_title(T(77))
    d.add_button('_No', Gtk.ResponseType.NO)
    d.add_button('_Yes', Gtk.ResponseType.YES)
    d.set_default_response(Gtk.ResponseType.YES)
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.YES


def only(entry, chars, n):
    """a field that takes these characters only and says so (strings 12 to 15 and 87)"""
    def insert(e, text, _len, _pos):
        if text and not all(c in chars for c in text):
            e.stop_emission_by_name('insert-text')
            GLib.idle_add(lambda: cpl.message(e.get_toplevel(), T(n), Gtk.MessageType.WARNING) and False)
    entry.connect('insert-text', insert)


def table(tv, heads, rows=(), picture=False):
    """a report list; picture: the round mark of the chosen location or card stands before the name"""
    for col in tv.get_columns():
        tv.remove_column(col)
    st = Gtk.ListStore(*([object] + [str] * len(heads)))
    tv.set_model(st)
    for r in rows:
        st.append(r)
    marks = [surface('tapiui-301-%d' % i) for i in (0, 1)] if picture else None
    for i, (head, width) in enumerate(heads):
        text = Gtk.CellRendererText()
        col = Gtk.TreeViewColumn(head)
        if picture and i == 0:
            pic = Gtk.CellRendererPixbuf()
            pic.set_property('cell-background', '#ffffff')
            col.pack_start(pic, False)
            col.set_cell_data_func(pic, lambda _c, cell, m, it, _d: cell.set_property('surface', marks[bool(m[it][0])]))
        col.pack_start(text, True)
        col.add_attribute(text, 'text', i + 1)
        col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        col.set_fixed_width(width)
        col.set_resizable(True)
        tv.append_column(col)
    rest = Gtk.TreeViewColumn('')                                  # GTK would make the last column wider
    rest.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
    rest.set_fixed_width(1)
    rest.set_expand(True)
    rest.pack_start(BareCell(), True)
    tv.append_column(rest)
    return st


def row_of(tv):
    m, it = tv.get_selection().get_selected()
    return m.get_path(it).get_indices()[0] if it is not None else None


def pick(tv, i):
    n = len(tv.get_model())
    if n:
        p = Gtk.TreePath(max(0, min(i, n - 1)))
        tv.get_selection().select_path(p)
        tv.set_cursor(p)
        tv.scroll_to_cell(p)


def country_list(page, cid, chosen):
    page.combo(cid, [(c.id, c.name) for c in tapi.countries()], chosen)


# ------------------------------------------------------------------------------------------------ the first question
def first_location(parent):
    """Location Information: asked before the first use of a modem, as in Windows 2000.  -> the location, None when it was cancelled"""
    d = dialog(parent, M, 115)
    p = d.page
    p.icon(302, 'tapiui-302', 'img')
    country_list(p, 1006, tapi.home_country())
    only(p.w[1034], '0123456789', 14)
    only(p.w[1010], '0123456789*#,', 12)
    p.check(1036, True)
    p.w[1034].grab_focus()
    while True:
        r = d.run()
        if r == OK:
            c = tapi.country(int(p.w[1006].get_active_id() or 1))
            if not p.text(1034).strip() and 'F' in c.far + c.same:
                warn(d, 56)
                p.w[1034].grab_focus()
                continue
            data = tapi.load()
            loc = tapi.new_location(id=1, name=T(85), country=c.id, area=p.text(1034).strip(), local=p.text(1010), far=p.text(1010), tone=p.check(1036))
            data['locations'], data['current'] = [loc], 1
            tapi.save(data)
            d.destroy()
            return loc
        q = Gtk.MessageDialog(transient_for=d, modal=True, message_type=Gtk.MessageType.WARNING, text=S(M, 83))
        q.set_title(T(84))
        q.add_button('_No', Gtk.ResponseType.NO)
        q.add_button('_Yes', Gtk.ResponseType.YES)
        q.set_default_response(Gtk.ResponseType.YES)
        a = q.run()
        q.destroy()
        if a == Gtk.ResponseType.YES:
            d.destroy()
            return None


def ensure_location(parent=None):
    """for the programs that dial: the location in use; the user is asked for one the first time"""
    return tapi.current() or first_location(parent)


# ------------------------------------------------------------------------------------------------ area code rules
def rule_text(r):
    """the third column of the list"""
    if r['dial_on'] and r['dial']:
        return T(17 if r['with_area'] else 16, r['dial'])
    return T(18 if r['with_area'] else 19)


def rule_words(r):
    n = 24 if r['dial_on'] and r['dial'] and r['with_area'] else 25 if r['dial_on'] and r['dial'] else 26 if r['with_area'] else 27
    return T(n + (0 if r['all'] else 4), r['area'], r['dial'])


def digits_box(parent, title, words, label, chars, bad, empty):
    """box 110: one line of digits or prefixes"""
    d = dialog(parent, M, 110, title=T(title))
    p = d.page
    p.text(1003, T(words))
    p.w[1039].set_text_with_mnemonic(T(label).replace('&', '_'))
    p.w[1039].set_mnemonic_widget(p.w[1031])
    only(p.w[1031], chars, bad)
    out = None
    while d.run() == OK:
        out = p.text(1031).strip()
        if out:
            break
        warn(d, empty)
        out = None
    d.destroy()
    return out


def edit_rule(parent, rule, area):
    d = dialog(parent, M, 109, title=T(22) if rule else None)
    r = copy.deepcopy(rule) or {'area': '', 'all': True, 'prefixes': [], 'dial_on': False, 'dial': '1', 'with_area': False}
    p = d.page
    only(p.w[1034], '0123456789', 14)
    only(p.w[1007], '0123456789*#,', 12)
    p.text(1034, r['area'])
    p.check(1014 if r['all'] else 1015, True)
    st = table(p.w[1033], [('', 80)], [(None, x) for x in r['prefixes']])
    p.w[1033].set_headers_visible(False)
    p.check(1012, r['dial_on'])
    p.text(1007, r['dial'])
    p.check(1029, r['with_area'])

    def look(*_):
        listed = p.check(1015)
        for c in (1033, 1005):
            p.sensitive(c, listed)
        p.sensitive(1024, listed and row_of(p.w[1033]) is not None)
        p.sensitive(1007, p.check(1012))

    def more():
        t = digits_box(d, 33, 34, 75, '0123456789 ,', 76, 73)
        for x in re.findall(r'\d+', t or ''):
            if x not in [q[1] for q in st]:
                st.append((None, x))
        look()

    def less():
        i = row_of(p.w[1033])
        if i is not None:
            st.remove(st.get_iter(i))
        look()
    p.click(1005, more)
    p.click(1024, less)
    for c in (1012, 1015):
        p.w[c].connect('toggled', look)
    p.w[1033].get_selection().connect('changed', look)
    d.show_all()
    look()
    out = None
    while d.run() == OK:
        new = {'area': p.text(1034).strip(), 'all': p.check(1014), 'prefixes': [x[1] for x in st], 'dial_on': p.check(1012), 'dial': p.text(1007),
               'with_area': p.check(1029)}
        if not new['area'] and 'F' in tapi.country(area).far:
            warn(d, 56)
        elif not new['all'] and not new['prefixes']:
            warn(d, 73)
        elif new['dial_on'] and not new['dial']:
            warn(d, 81)
        else:
            out = new
            break
    d.destroy()
    return out


# ------------------------------------------------------------------------------------------------ calling cards
def step_text(kind, s):
    n = len(s)
    return {'access': T(39), 'account': T(40), 'pin': T(41), 'tone': T(42), 'voice': T(43), 'wait': T(38, 2 * n)}.get(kind) or (
        T({'EFG': 44, 'EG': 45, 'FG': 46, 'E': 47, 'F': 48, 'G': 49}.get(re.sub('I', 'F', s), 44)) if kind == 'number' else T(16, s))


class Steps:
    """a page with the access number and the steps of one kind of call (106, 107, 108)"""

    def __init__(self, sheet, page, card, kind, access):
        self.sheet, self.p, self.kind = sheet, page, kind
        self.access = page.w[access]
        only(self.access, '0123456789*#, ', 13)
        self.access.set_text(card[kind + '_no'])
        self.tv = page.w[1033]
        self.steps = tapi.steps(card[kind])
        table(self.tv, [('', 260)])
        self.tv.set_headers_visible(False)
        self.tv.get_selection().connect('changed', self.look)
        for cid, s in ((1025, 'J'), (1018, 'K'), (1019, 'H')):
            page.click(cid, lambda s=s: self.more(s))
        page.click(1020, self.number)
        page.click(1017, self.wait)
        page.click(1021, self.digits)
        page.click(1022, lambda: self.move(-1))
        page.click(1023, lambda: self.move(1))
        page.click(1024, self.less)
        self.fill()

    def fill(self, at=None):
        st = self.tv.get_model()
        st.clear()
        for k, s in self.steps:
            st.append((None, step_text(k, s)))
        if at is not None and self.steps:
            pick(self.tv, at)
        self.look()

    def look(self, *_):
        i = row_of(self.tv)
        self.p.sensitive(1022, bool(i))
        self.p.sensitive(1023, i is not None and i < len(self.steps) - 1)
        self.p.sensitive(1024, i is not None)

    def more(self, s):
        self.steps += tapi.steps(s)
        self.fill(len(self.steps) - 1)
        self.sheet.changed()

    def less(self):
        i = row_of(self.tv)
        del self.steps[i]
        self.fill(i)
        self.sheet.changed()

    def move(self, d):
        i = row_of(self.tv)
        self.steps[i], self.steps[i + d] = self.steps[i + d], self.steps[i]
        self.fill(i + d)
        self.sheet.changed()

    def digits(self):
        t = digits_box(self.sheet, 35, 36, 74, '0123456789*#', 12, 81)
        if t:
            self.more(t)

    def number(self):
        d = dialog(self.sheet, M, 112)
        p = d.page
        for c, on in ((1027, self.kind == 'abroad'), (1034, self.kind != 'local'), (1008, True)):
            p.check(c, on)
        if d.run() == OK:
            s = ('E' if p.check(1027) else '') + ('F' if p.check(1034) else '') + 'G'
            self.more(s)
        d.destroy()

    def wait(self):
        d = dialog(self.sheet, M, 111)
        p = d.page
        p.check(1009, True)
        p.updown(1049, 1050, 2, 60)
        p.text(1050, '10')
        look = lambda *_: [p.sensitive(c, p.check(1048)) for c in (1049, 1050)]  # noqa: E731
        p.w[1048].connect('toggled', look)
        look()
        if d.run() == OK:
            sec = tapi.digits(p.text(1050)) or '2'
            self.more('W' if p.check(1009) else '@' if p.check(1016) else ',' * max(1, min(30, (int(sec) + 1) // 2)))
        d.destroy()

    @property
    def rule(self):
        return ''.join(s for _k, s in self.steps)


class CardSheet(Sheet):
    def __init__(self, parent, card, taken, done):
        super().__init__(T(8 if card else 7), 'phone', apply_cb=self.store, parent=parent)
        self.taken, self.done, self.valid = taken, done, True
        self.card = dict(card) if card else {'id': None, 'name': '', 'account': '', 'pin': '', 'local': '', 'far': '', 'abroad': '', 'local_no': '', 'far_no': '',
                                             'abroad_no': ''}
        g = self.g = add_page(self, DlgPage(M, 105))
        g.text(1047, self.card['name'])
        g.text(1018, self.card['account'])
        g.text(1019, self.card['pin'])
        g.w[1019].set_visibility(False)
        g.w[1019].get_style_context().add_class('paneless-no-letter-keys')
        only(g.w[1018], '0123456789 ', 37)
        only(g.w[1019], '0123456789 ', 37)
        self.pages = [Steps(self, add_page(self, DlgPage(M, n)), self.card, k, a) for n, k, a in ((106, 'far', 1044), (107, 'abroad', 1045), (108, 'local', 1008))]
        g.watch(self.changed)
        for s in self.pages:
            s.p.watch(self.changed)
        self.notebook.connect_after('switch-page', self.uses)
        self.uses()
        fit_sheet(self)
        self.show_all()
        for s in self.pages:
            s.look()

    def uses(self, *_):
        """This calling card will be used when: dialing long distance calls. ..."""
        used = [T(n) for s, n in zip(self.pages, (50, 51, 52)) if s.steps]
        self.g.w[1056].set_visible(bool(used))
        self.g.w[1056].set_no_show_all(not used)
        for c, t in zip((1000, 1001, 1002), (used or [T(53)]) + ['', '', '']):
            self.g.text(c, t)

    def wrong(self):
        """the string that says what is missing, and the page it is on"""
        g = self.g
        name = g.text(1047).strip()
        if not name:
            return 63, 0
        if any(c['name'].lower() == name.lower() and c['id'] != self.card['id'] for c in self.taken):
            return 82, 0
        rules = ''.join(s.rule for s in self.pages)
        if not rules:
            return 66, 1
        if 'K' in rules and not g.text(1018).strip():
            return 64, 0
        if 'H' in rules and not g.text(1019).strip():
            return 65, 0
        for i, (s, n) in enumerate(zip(self.pages, (67, 68, 69)), 1):
            if 'J' in s.rule and not s.access.get_text().strip():
                return n, i
        return None

    def store(self):
        w = self.wrong()
        self.valid = w is None
        if w:
            self.notebook.set_current_page(w[1])
            warn(self, w[0])
            return
        g = self.g
        self.card.update(name=g.text(1047).strip(), account=tapi.digits(g.text(1018)), pin=tapi.digits(g.text(1019)))
        for s in self.pages:
            self.card[s.kind], self.card[s.kind + '_no'] = s.rule, s.access.get_text().replace(' ', '')
        self.card['id'] = self.done(dict(self.card))
        self.changed_here = False

    def on_apply(self):
        self.store()
        self.apply.set_sensitive(not self.valid)

    def on_ok(self):
        self.store()
        if self.valid:
            self.destroy()


# ------------------------------------------------------------------------------------------------ a location
class LocationSheet(Sheet):
    def __init__(self, parent, loc, done, number=None, data=None):
        super().__init__(T(6 if loc else 5), 'phone', apply_cb=self.store, parent=parent)
        self.data, self.done, self.valid, self.number = copy.deepcopy(data) if data else tapi.load(), done, True, number
        self.cards = copy.deepcopy(self.data['cards'])
        if loc is None:
            names = [x['name'] for x in self.data['locations']]
            n = next(i for i in range(1, 999) if (T(5) if i == 1 else '%s (%d)' % (T(5), i)) not in names)
            old = tapi.current(self.data)
            loc = tapi.new_location(id=None, name=T(5) if n == 1 else '%s (%d)' % (T(5), n), country=old['country'] if old else tapi.home_country())
        self.loc = copy.deepcopy(loc)
        self.general()
        self.area_rules()
        self.card_page()
        fit_sheet(self)
        self.show_all()
        self.preview()

    def general(self):
        p = self.p = add_page(self, DlgPage(M, 102))
        loc = self.loc
        p.text(1038, loc['name'])
        country_list(p, 1006, loc['country'])
        p.text(1034, loc['area'])
        only(p.w[1034], '0123456789', 14)
        for c, k in ((1010, 'local'), (1011, 'far')):
            p.text(c, loc[k])
            only(p.w[c], '0123456789*#,', 12)
        p.combo(1013, list(tapi.WAITING))
        p.w[1013].get_child().set_text(loc['wait'])
        only(p.w[1013].get_child(), '0123456789*#,', 12)
        p.check(1035, loc['wait_on'])
        p.sensitive(1013, loc['wait_on'])
        p.w[1035].connect('toggled', lambda b: p.sensitive(1013, b.get_active()))
        p.check(1036 if loc['tone'] else 1037, True)
        p.watch(self.touched)

    def area_rules(self):
        p = self.r = add_page(self, DlgPage(M, 103))
        self.rules = self.loc['rules']
        tv = p.w[1033]
        table(tv, [(T(9), 75), (T(10), 85), (T(11), 185)])
        tv.get_selection().connect('changed', self.rule_look)
        tv.connect('row-activated', lambda *_: self.rule_edit())
        p.click(1030, self.rule_new)
        p.click(1031, self.rule_edit)
        p.click(1032, self.rule_delete)
        self.rule_fill()

    def rule_fill(self, at=None):
        st = self.r.w[1033].get_model()
        st.clear()
        for r in self.rules:
            st.append((None, r['area'], T(20 if r['all'] else 21), rule_text(r)))
        if at is not None:
            pick(self.r.w[1033], at)
        self.rule_look()

    def rule_look(self, *_):
        i = row_of(self.r.w[1033])
        for c in (1031, 1032):
            self.r.sensitive(c, i is not None)
        self.r.text(1039, T(23) if i is None else rule_words(self.rules[i]))

    def rule_new(self):
        r = edit_rule(self, None, int(self.p.w[1006].get_active_id() or 1))
        if r:
            self.rules.append(r)
            self.rule_fill(len(self.rules) - 1)
            self.touched()

    def rule_edit(self):
        i = row_of(self.r.w[1033])
        r = edit_rule(self, self.rules[i], int(self.p.w[1006].get_active_id() or 1)) if i is not None else None
        if r:
            self.rules[i] = r
            self.rule_fill(i)
            self.touched()

    def rule_delete(self):
        i = row_of(self.r.w[1033])
        if i is not None and ask(self, 80):
            del self.rules[i]
            self.rule_fill(i if self.rules else None)
            self.touched()

    def card_page(self):
        p = self.c = add_page(self, DlgPage(M, 104))
        tv = p.w[1033]
        table(tv, [('', 330)], picture=True)
        tv.set_headers_visible(False)
        tv.get_selection().connect('changed', self.card_look)
        only(p.w[1018], '0123456789 ', 37)
        only(p.w[1019], '0123456789 ', 37)
        p.w[1019].set_visibility(False)
        p.w[1019].get_style_context().add_class('paneless-no-letter-keys')
        self.filling = False
        for c, k in ((1018, 'account'), (1019, 'pin')):
            p.w[c].connect('changed', self.card_typed, k)
        p.click(1030, lambda: CardSheet(self, None, self.cards, self.card_done))
        p.click(1031, self.card_edit)
        tv.connect('row-activated', lambda *_: self.card_edit())
        p.click(1032, self.card_delete)
        self.card_fill(self.loc['card'])

    def card_fill(self, cid):
        st = self.c.w[1033].get_model()
        self.filling = True
        st.clear()
        for k in self.cards:
            st.append((k['id'] == cid, k['name']))
        self.filling = False
        pick(self.c.w[1033], next((i for i, k in enumerate(self.cards) if k['id'] == cid), 0))

    def card_look(self, *_):
        i = row_of(self.c.w[1033])
        if self.filling or i is None:
            return
        k, p = self.cards[i], self.c
        st = p.w[1033].get_model()
        for n, row in enumerate(st):
            row[0] = n == i
        self.filling = True
        for c, key in ((1018, 'account'), (1019, 'pin')):
            p.text(c, k[key])
            p.sensitive(c, bool(k['id']))
        self.filling = False
        for c, key in ((1042, 'far_no'), (1043, 'abroad_no'), (1051, 'local_no')):
            p.text(c, k[key])
        for c in (1031, 1032):
            p.sensitive(c, bool(k['id']))
        if k['id'] != self.loc['card']:
            self.loc['card'] = k['id']
            self.touched()
        if hasattr(self, 'number'):
            self.preview()

    def card_typed(self, e, key):
        i = row_of(self.c.w[1033])
        if not self.filling and i is not None:
            self.cards[i][key] = tapi.digits(e.get_text())
            self.touched()

    def card_done(self, card):
        if card['id'] is None:
            card['id'] = max(k['id'] for k in self.cards) + 1
            self.cards.append(card)
        else:
            self.cards[next(i for i, k in enumerate(self.cards) if k['id'] == card['id'])] = card
        self.card_fill(card['id'])
        self.touched()
        return card['id']

    def card_edit(self):
        i = row_of(self.c.w[1033])
        if i:
            CardSheet(self, self.cards[i], self.cards, self.card_done)

    def card_delete(self):
        i = row_of(self.c.w[1033])
        if i and ask(self, 79):
            del self.cards[i]
            self.card_fill(self.cards[min(i, len(self.cards) - 1)]['id'])
            self.touched()

    def touched(self, *_):
        self.changed()
        self.preview()

    def read(self):
        p = self.p
        self.loc.update(name=p.text(1038).strip(), country=int(p.w[1006].get_active_id() or 1), area=p.text(1034).strip(), local=p.text(1010), far=p.text(1011),
                        wait_on=p.check(1035), wait=p.w[1013].get_child().get_text().strip(), tone=p.check(1036))
        return self.loc

    def preview(self):
        """Phone number will be dialed as: only when a program gave a number, as in Windows"""
        for c in (1052, 1053):
            if not self.number:
                self.p.hide(c)
        if self.number:
            self.p.text(1053, tapi.translate(self.number, self.read(), self.cards).shown)

    def store(self):
        loc = self.read()
        names = [x['name'].lower() for x in self.data['locations'] if x['id'] != loc['id']]
        card = next((k for k in self.cards if k['id'] == loc['card']), None)
        n, page = ((55, 0) if not loc['name'] else (60, 0) if loc['name'].lower() in names else
                   (56, 0) if not loc['area'] and 'F' in tapi.country(loc['country']).far + tapi.country(loc['country']).same else
                   (57, 0) if loc['wait_on'] and not loc['wait'] else
                   (61, 2) if card and any(('H' in card[k] and not card['pin']) or ('K' in card[k] and not card['account']) or ('J' in card[k] and not card[k + '_no'])
                                           for k in ('local', 'far', 'abroad')) else (0, 0))
        self.valid = not n
        if n:
            self.notebook.set_current_page(page)
            warn(self, n)
            return
        if loc['id'] is None:
            loc['id'] = max([x['id'] for x in self.data['locations']] or [0]) + 1
            self.data['locations'].append(copy.deepcopy(loc))
        else:
            self.data['locations'] = [copy.deepcopy(loc) if x['id'] == loc['id'] else x for x in self.data['locations']]
        self.data['cards'] = copy.deepcopy(self.cards)
        self.done(self.data, loc['id'])

    def on_apply(self):
        self.store()
        self.apply.set_sensitive(not self.valid)

    def on_ok(self):
        self.store()
        if self.valid:
            self.destroy()


class DialingRules:
    """the first page of Phone and Modem Options"""

    def __init__(self, sheet, page, number=None):
        self.sheet, self.p, self.number = sheet, page, number
        self.data = tapi.load()
        self.tv = page.w[1033]
        table(self.tv, [(T(3), 230), (T(9), 115)], picture=True)
        self.filling = False
        self.tv.get_selection().connect('changed', self.look)
        self.tv.connect('row-activated', lambda *_: self.edit())
        page.click(1030, lambda: LocationSheet(sheet, None, self.done, number, self.data))
        page.click(1031, self.edit)
        page.click(1032, self.delete)
        self.fill()

    def fill(self):
        self.filling = True
        st = self.tv.get_model()
        st.clear()
        for x in self.data['locations']:
            st.append((x['id'] == self.data['current'], x['name'], x['area']))
        self.filling = False
        pick(self.tv, next((i for i, x in enumerate(self.data['locations']) if x['id'] == self.data['current']), 0))
        self.look()

    def look(self, *_):
        i = row_of(self.tv)
        if self.filling:
            return
        for c in (1031, 1032):
            self.p.sensitive(c, i is not None and (c == 1031 or len(self.data['locations']) > 1))
        if not self.number:                                       # shown only when a program gave a number, as in Windows
            for c in (1052, 1053):
                self.p.hide(c)
        if i is None:
            return
        loc = self.data['locations'][i]
        for n, row in enumerate(self.tv.get_model()):
            row[0] = n == i
        if loc['id'] != self.data['current']:
            self.data['current'] = loc['id']
            self.sheet.changed()
        if self.number:
            self.p.text(1053, tapi.translate(self.number, loc, self.data['cards']).shown)

    def done(self, data, lid):
        data['current'] = self.data['current'] if any(x['id'] == self.data['current'] for x in data['locations']) else lid
        if not any(x['id'] == lid for x in self.data['locations']):
            data['current'] = lid                                   # a new location is the one that is chosen
        # what was deleted here and not applied yet stays deleted
        self.data = data
        self.fill()
        self.sheet.changed()

    def edit(self):
        i = row_of(self.tv)
        if i is not None:
            LocationSheet(self.sheet, self.data['locations'][i], self.done, self.number, self.data)

    def delete(self):
        i = row_of(self.tv)
        if i is not None and len(self.data['locations']) > 1 and ask(self.sheet, 78):
            del self.data['locations'][i]
            self.data['current'] = self.data['locations'][min(i, len(self.data['locations']) - 1)]['id']
            self.fill()
            self.sheet.changed()

    def store(self):
        tapi.save(self.data)
