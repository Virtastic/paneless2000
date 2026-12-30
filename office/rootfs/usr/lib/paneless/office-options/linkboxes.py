"""Insert Hyperlink and Edit Hyperlink of Office 2000 with its four pages, and Select Place in Document.  Written by us; the first page after a picture of the original
window, the others after Microsoft's descriptions; the little pictures are drawn here.  The work is done by Office (paneless_link.py)."""
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from urllib.parse import quote, unquote

import window
from boxes import Box, Inner, Gtk, Gdk, GLib, Pango, PangoCairo, area, btn, edit, fill, lst, radio, rgb, text, BLACK, FACE, SHADOW, HILIGHT, WINDOW

STORE = os.path.join(GLib.get_user_config_dir(), 'paneless', 'office-links.json')
BLUE, YELLOW, GREEN, TEAL = (0, 0, 128), (255, 255, 0), (0, 128, 0), (0, 128, 128)


# ---- pictures, 32 x 32 or 16 x 16

def sheet(cr, x, y, w, h, corner=5, lines=0):
    fill(cr, x, y, w, h, BLACK); fill(cr, x + 1, y + 1, w - 2, h - 2, WINDOW)
    for i in range(corner):
        fill(cr, x + w - corner + i, y, corner - i, 1, FACE)
        fill(cr, x + w - corner + i, y + i, 1, 1, BLACK)
    fill(cr, x + w - corner, y, 1, corner, BLACK); fill(cr, x + w - corner, y + corner, corner, 1, BLACK)
    for i in range(lines):
        fill(cr, x + 3, y + corner + 3 + 3 * i, w - 6, 1, SHADOW)


def globe(cr, x, y, d):
    cr.save()
    cr.arc(x + d / 2, y + d / 2, d / 2, 0, 6.3); rgb(cr, BLUE); cr.fill_preserve(); cr.clip()
    rgb(cr, (0, 160, 160)); cr.rectangle(x + d * .15, y + d * .2, d * .35, d * .35); cr.rectangle(x + d * .5, y + d * .5, d * .35, d * .3); cr.fill()
    cr.restore()


def chain(cr, x, y):
    cr.save()
    cr.set_line_width(2); rgb(cr, SHADOW)
    for i in (0, 5):
        cr.rectangle(x + i, y + (0 if i == 0 else 3), 7, 4); cr.stroke()
    cr.restore()


def pic_file(cr, x, y):
    sheet(cr, x + 2, y, 20, 26, 6, 4); fill(cr, x + 10, y + 8, 20, 20, BLACK); fill(cr, x + 11, y + 9, 18, 18, YELLOW); globe(cr, x + 13, y + 11, 14)


def pic_place(cr, x, y):
    sheet(cr, x + 7, y, 21, 27, 6, 5)
    rgb(cr, BLUE); cr.set_line_width(3)
    cr.arc(x + 9, y + 19, 6, 1.5, 4.4); cr.stroke()
    cr.move_to(x + 9, y + 20); cr.line_to(x + 17, y + 25); cr.line_to(x + 9, y + 30); cr.close_path(); cr.fill()


def pic_new(cr, x, y):
    sheet(cr, x + 6, y + 4, 20, 25, 6, 0)
    rgb(cr, YELLOW); cr.set_line_width(2)
    for a, b, c, d in ((6, 0, 6, 12), (0, 6, 12, 6), (2, 2, 10, 10), (10, 2, 2, 10)):
        cr.move_to(x + a, y + b); cr.line_to(x + c, y + d)
    cr.stroke()


def pic_mail(cr, x, y):
    sheet(cr, x + 10, y, 18, 22, 5, 3)
    fill(cr, x + 1, y + 11, 24, 17, BLACK); fill(cr, x + 2, y + 12, 22, 15, YELLOW)
    rgb(cr, BLACK); cr.set_line_width(1)
    cr.move_to(x + 2, y + 12.5); cr.line_to(x + 13, y + 21); cr.line_to(x + 24, y + 12.5); cr.stroke()


def pic_recent(cr, x, y):
    sheet(cr, x, y, 10, 13, 3); sheet(cr, x + 5, y + 3, 10, 13, 3, 2)


def pic_pages(cr, x, y):
    sheet(cr, x, y, 10, 13, 3); fill(cr, x + 4, y + 4, 12, 12, BLACK); fill(cr, x + 5, y + 5, 10, 10, YELLOW); globe(cr, x + 6, y + 6, 8)


def pic_links(cr, x, y):
    globe(cr, x + 2, y, 10); chain(cr, x + 2, y + 9)


class Place(Gtk.EventBox):
    """one field of a bar: a picture, a name; it stays pressed"""
    def __init__(self, bar, i, name, pic, w, h):
        super().__init__(visible_window=False)
        self.bar, self.i, self.pic, self.name = bar, i, pic, name
        self.set_size_request(w, h)
        self.set_can_focus(True)
        self.get_style_context().add_class('w2k-tahoma')
        self.connect('draw', self.draw)
        self.connect('button-press-event', lambda *_: bar.choose(i, True))
        self.connect('mnemonic-activate', lambda *_: bar.choose(i, True))
        self.connect('focus-in-event', lambda *_: self.queue_draw())
        self.connect('focus-out-event', lambda *_: self.queue_draw())
        self.connect('key-press-event', self.key)

    def key(self, _w, ev):
        d = {Gdk.KEY_Up: -1, Gdk.KEY_Down: 1}.get(ev.keyval)
        if d:
            self.bar.choose((self.i + d) % len(self.bar.items))
        return bool(d)

    def draw(self, w, cr):
        W, H, on, big = w.get_allocated_width(), w.get_allocated_height(), self.bar.at == self.i, self.bar.big
        if on:
            fill(cr, 0, 0, W, H, SHADOW if big else [(a + b) // 2 for a, b in zip(FACE, HILIGHT)])
            fill(cr, 0, 0, W, 1, BLACK if big else SHADOW); fill(cr, 0, 0, 1, H, BLACK if big else SHADOW); fill(cr, 0, H - 1, W, 1, HILIGHT); fill(cr, W - 1, 0, 1, H, HILIGHT)
        lay = w.create_pango_layout('')
        ok, attrs, plain, _k = Pango.parse_markup(re.sub('\x01(.)', r'<u>\1</u>', GLib.markup_escape_text(self.name.replace('&', '\x01')).replace('&#x1;', '\x01')), -1, '\0')
        lay.set_text(plain); lay.set_attributes(attrs); lay.set_alignment(Pango.Alignment.CENTER if big else Pango.Alignment.LEFT)
        tw, th = lay.get_pixel_size()
        if big:
            self.pic(cr, (W - 32) // 2, 9)
            rgb(cr, WINDOW); cr.move_to((W - tw) // 2, 43)
        else:
            self.pic(cr, 12, (H - 16) // 2)
            rgb(cr, BLACK); cr.move_to(33, (H - th) // 2)
        PangoCairo.show_layout(cr, lay)
        if w.has_focus() and w.get_toplevel().get_focus_visible():
            rgb(cr, WINDOW if big else BLACK); cr.set_line_width(1); cr.set_dash([1, 1])
            cr.rectangle(3.5, 3.5, W - 7, H - 7); cr.stroke()


class Bar(Gtk.EventBox):
    def __init__(self, win, items, w, h, big, cb):
        super().__init__()
        self.items, self.at, self.big, self.cb = items, 0, big, cb
        self.set_visible_window(False)
        self.set_size_request(w, h)
        self.connect('draw', self.draw)
        f = Gtk.Fixed()
        self.add(f)
        self.each = []
        step = (h - 2) // len(items)
        for i, (name, pic) in enumerate(items):
            p = Place(self, i, name, pic, w - 2, step)
            f.put(p, 1, 1 + i * step)
            self.each.append(p)
            win.add_mnemonic(Gdk.unicode_to_keyval(ord(name[name.index('&') + 1].lower())), p)

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, SHADOW if self.big else FACE)
        fill(cr, 0, 0, W, 1, SHADOW); fill(cr, 0, 0, 1, H, SHADOW); fill(cr, 0, H - 1, W, 1, HILIGHT); fill(cr, W - 1, 0, 1, H, HILIGHT)

    def choose(self, i, go=False):
        self.at = i
        self.each[i].grab_focus()
        self.queue_draw()
        self.cb(i, go)
        return True


# ---- what the person used before

def kept():
    try:
        return [x for x in json.load(open(STORE)) if isinstance(x, str)]
    except (OSError, ValueError):
        return []


def keep(url):
    rows = [url] + [x for x in kept() if x != url]
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    with open(STORE, 'w') as f:
        json.dump(rows[:50], f)


def browsed(limit=100):
    """[(title, address, when)] of the browser, the last one first; its file is read from a copy, as the browser may be running"""
    out = []
    base = os.path.expanduser('~/.mozilla/firefox')
    for d in sorted(os.listdir(base)) if os.path.isdir(base) else ():
        f = os.path.join(base, d, 'places.sqlite')
        if not os.path.exists(f):
            continue
        with tempfile.TemporaryDirectory() as t:
            try:
                for end in ('', '-wal'):
                    if os.path.exists(f + end):
                        shutil.copy(f + end, os.path.join(t, 'p.sqlite' + end))
                c = sqlite3.connect(os.path.join(t, 'p.sqlite'))
                out += c.execute("select coalesce(title, ''), url, last_visit_date from moz_places where last_visit_date is not null and url like 'http%' order by last_visit_date desc limit ?",
                                 (limit,)).fetchall()
                c.close()
            except (OSError, sqlite3.Error):
                pass
    return sorted(out, key=lambda x: -x[2])[:limit]


def tree(tv, rows):
    m = Gtk.TreeStore(str, str)

    def add(up, rs):
        for name, url, below in rs:
            add(m.append(up, [name, url]), below)
    add(None, rows)
    for c in tv.get_columns():
        tv.remove_column(c)
    tv.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0))
    tv.set_model(m)
    tv.set_enable_search(False)
    tv.set_show_expanders(True)
    window.rows(tv, 13)
    tv.expand_all()
    return m


def in_tree(tv):
    m, it = tv.get_selection().get_selected()
    return m[it][1] if it is not None else ''


class Spot(Inner):
    title, W, H = 'Select Place in Document', 284, 246

    def content(self):
        return [text(8, 13, 'Select an existing pla&ce in the document:', key='#t'), lst('#tree', 8, 24, 268, 180), btn('!ok', 120, 226, 75, 'OK'), btn('!cancel', 201, 226, 75, 'Cancel')]

    def made(self):
        tv = self.w['#tree']
        tree(tv, self.data['places'])
        self.w['#t'].set_mnemonic_widget(tv)
        tv.get_selection().connect('changed', lambda *_: self.w['!ok'].set_sensitive(bool(in_tree(tv))))
        self.w['!ok'].set_sensitive(bool(in_tree(tv)))
        tv.connect('row-activated', lambda *_: self.on_ok() if in_tree(tv) else None)

    def good(self, v):
        v['at'] = in_tree(self.w['#tree'])
        return bool(v['at'])


class Hyperlink(Box):
    title, W, H = 'Insert Hyperlink', 534, 345
    ITEMS = [('E&xisting File or\nWeb Page', pic_file), ('Pl&ace in This\nDocument', pic_place), ('Create &New\nDocument', pic_new), ('E-&mail Address', pic_mail)]
    WHERE = [('Re&cent\nFiles', pic_recent), ('&Browsed\nPages', pic_pages), ('&Inserted\nLinks', pic_links)]

    def __init__(self, data, xid, keys):
        self.edits = bool(data['url'])
        if self.edits:
            self.title = 'Edit Hyperlink'
        self.place, self.want = '', None
        super().__init__(data, xid, keys)

    def content(self):
        o = [text(20, 17, 'Link to:'), area('#bar', 5, 32, 80, 308), text(90, 17, '&Text to display:', key='#tt'), edit('text', 174, 17, 260), btn('!tip', 442, 17, 86, 'ScreenTi&p...'),
             area('#pages', 86, 40, 444, 262)]
        if self.edits:
            o.append(btn('!remove', 442, 290, 86, '&Remove Link'))
        return o + [btn('!ok', 349, 327, 86, 'OK'), btn('!cancel', 442, 327, 86, 'Cancel')]

    def area(self, key, o):
        if key == '#bar':
            self.bar = Bar(self, self.ITEMS, 80, 308, True, self.turn)
            return self.bar
        if key == '#where':
            self.where = Bar(self, self.WHERE, 82, 134, False, self.fill_where)
            return self.where
        self.book = Gtk.Stack()
        app = self.app
        file_ = [text(4, 9, 'Type the fil&e or Web page name:', key='#ta'), edit('link', 4, 26, 344), text(4, 45, 'Or select from list:'), area('#where', 4, 55, 82, 134),
                 lst('#list', 88, 55, 260, 133), text(362, 45, 'Browse for:'), btn('!file', 356, 66, 86, '&File...'), btn('!web', 356, 92, 86, '&Web Page...'), btn('!spot', 356, 177, 86, 'B&ookmark...')]
        if app == 'excel':
            here = [text(4, 9, 'Type the c&ell reference:', key='#tr'), edit('ref', 4, 26, 344), text(4, 45, 'Or sele&ct a place in this document:', key='#tp'), lst('#tree', 4, 55, 344, 190)]
        else:
            here = [text(4, 9, 'Sele&ct a place in this document:', key='#tp'), lst('#tree', 4, 19, 344 if app == 'word' else 200, 226)]
        new = [text(4, 9, 'Name of new &document:', key='#tn'), edit('newname', 4, 26, 344), text(4, 52, 'Full path:'), text(4, 68, '', 340, key='#path'), btn('!change', 356, 68, 86, 'Chan&ge...'),
               text(4, 100, 'When to edit:'), radio('when', 14, 119, 'Edit the new document &later', 'later'), radio('when', 14, 138, 'Edit the new document n&ow', 'now')]
        mail = [text(4, 9, '&E-mail address:', key='#te'), edit('mail', 4, 26, 344), text(4, 47, 'S&ubject:', key='#ts'), edit('subject', 4, 64, 344), text(4, 85, 'Re&cently used e-mail addresses:', key='#tm'),
                lst('#mails', 4, 95, 344, 110)]
        for i, c in enumerate((file_, here, new, mail)):
            self.book.add_named(self.page('', c, 444, 262), str(i))
        return self.book

    def made(self):
        w, d = self.w, self.data
        for a, b in (('#tt', 'text'), ('#ta', 'link'), ('#tr', 'ref'), ('#tp', '#tree'), ('#tn', 'newname'), ('#te', 'mail'), ('#ts', 'subject'), ('#tm', '#mails')):
            if a in w:
                w[a].set_mnemonic_widget(w[b])
        w['!tip'].set_sensitive(False)                          # LibreOffice shows the address and has no text of its own for it
        if d['fixed']:
            w['text'].set_text('<<Selection in Document>>'); w['text'].set_sensitive(False)
        self.folder = d['folder']
        self.own = d['fixed'] or bool(d['values']['text'])
        self.quiet = False
        w['text'].connect('changed', lambda *_: None if self.quiet else setattr(self, 'own', bool(self.value('text'))))
        tree(w['#tree'], d['places'])
        w['#tree'].get_selection().connect('changed', lambda *_: self.follow())
        w['#tree'].connect('row-activated', lambda *_: self.on_ok())
        w['newname'].connect('changed', lambda *_: self.follow())
        w['link'].connect('changed', lambda *_: self.follow())
        w['mail'].connect('changed', self.mailto)
        w['subject'].connect('changed', lambda *_: self.follow())
        self.names(w['#list']); self.names(w['#mails'])
        self.mails = [u for u in kept() if u.startswith('mailto:')]
        self.rows_in(w['#mails'], [(unquote(u[7:]), u) for u in self.mails])
        w['#list'].get_selection().connect('changed', lambda s: self.taken(s, 'link'))
        w['#list'].connect('row-activated', lambda *_: self.on_ok())
        w['#mails'].get_selection().connect('changed', lambda s: self.taken(s, 'mail'))
        self.fill_where(0)
        self.connect('focus-in-event', self.back)
        self.get_child().show_all()
        self.open_at(d['url'])
        self.follow()

    def open_at(self, url):
        """the page the present link belongs to"""
        page, w = 0, self.w
        if url.startswith('mailto:'):
            a, _, q = url[7:].partition('?')
            w['mail'].set_text('mailto:' + unquote(a)); w['subject'].set_text(unquote(q.partition('subject=')[2].partition('&')[0]))
            page = 3
        elif url[:1] == '#' or url.startswith('jump:'):
            page = 1
            m = w['#tree'].get_model()
            a, dot, cell = url.rpartition('.')

            def look(_m, path, it):
                if m[it][1] and m[it][1] in (url, a + dot):
                    w['#tree'].set_cursor(path)
                    return True
                return False
            m.foreach(look)
            if self.app == 'excel' and dot:
                w['ref'].set_text(cell)
        elif url:
            w['link'].set_text(shown(url))
        self.turn(page)

    def turn(self, i, go=True):
        self.bar.at = i
        self.bar.queue_draw()
        self.book.set_visible_child_name(str(i))
        if i == 1 and self.w['#tree'].get_selection().get_selected()[1] is None:
            self.w['#tree'].set_cursor(Gtk.TreePath([0, self.data['sheet']] if self.app == 'excel' else [0]))
        if go:
            GLib.idle_add(lambda: self.w[('link', '#tree', 'newname', 'mail')[i]].grab_focus() and False)
        self.follow()

    def names(self, tv):
        for c in tv.get_columns():
            tv.remove_column(c)
        r = Gtk.CellRendererText(); r.set_property('ellipsize', Pango.EllipsizeMode.END)
        tv.append_column(Gtk.TreeViewColumn('', r, text=0))
        tv.set_model(Gtk.ListStore(str, str)); tv.set_enable_search(False)
        window.rows(tv, 13)

    def rows_in(self, tv, rows):
        m = tv.get_model()
        m.clear()
        for r in rows:
            m.append(r)
        tv.get_selection().unselect_all()

    def fill_where(self, i, _go=False):
        self.where.at = i
        self.where.queue_draw()
        if i == 0:
            rows = [(shown(u), u) for u in self.data['recent']]
        elif i == 1:
            rows = [(t or u, u) for t, u, _x in browsed()]
        else:
            rows = [(shown(u), u) for u in dict.fromkeys(self.data['links'] + kept()) if not u.startswith(('#', 'mailto:'))]
        self.rows_in(self.w['#list'], rows)

    def taken(self, sel, key):
        m, it = sel.get_selected()
        if it is not None:
            u = m[it][1]
            if key == 'mail':
                a, _, q = u[7:].partition('?')
                self.w['subject'].set_text(unquote(q.partition('subject=')[2]))
                self.w['mail'].set_text('mailto:' + unquote(a))
            else:
                self.w['link'].set_text(shown(u))

    def mailto(self, e):
        t = e.get_text()
        if t and not 'mailto:'.startswith(t[:7]) and not t.startswith('mailto:'):
            GLib.idle_add(lambda: (e.set_text('mailto:' + t), e.set_position(-1)) and False)
        self.follow()

    # -- the address as it stands now
    def address(self):
        i, w = self.bar.at, self.w
        if i == 0:
            t = self.value('link').strip()
            return (full(t, self.folder) if t else '') + (self.place if not t or '#' not in t else '')
        if i == 1:
            u = in_tree(w['#tree'])
            if self.app == 'excel':
                if u.endswith('.'):
                    return u + (self.value('ref').strip().upper() or 'A1')
                if not u and re.fullmatch(r"\$?[A-Za-z]{1,3}\$?\d+(:\$?[A-Za-z]{1,3}\$?\d+)?", self.value('ref').strip()):
                    return self.data['places'][0][2][0][1] + self.value('ref').strip().upper()
            return u
        if i == 2:
            t = self.value('newname').strip()
            if not t:
                return ''
            if '.' not in t.replace('\\', '/').rpartition('/')[2]:
                t += '.' + self.data['ext']
            return full(t, self.folder)
        t = self.value('mail').strip().removeprefix('mailto:').strip()
        s = self.value('subject').strip()
        return 'mailto:' + quote(t, safe='@.,;+-_') + ('?subject=' + quote(s) if s else '') if t else ''

    def follow(self):
        u = self.address()
        self.w['!ok'].set_sensitive(bool(u))
        if self.bar.at == 2:
            self.w['#path'].set_text(shown(u) if u else shown(self.folder))
        self.w['!spot'].set_sensitive(not self.value('link').strip())
        if not self.own:
            i, t = self.bar.at, ''
            if u:
                m, it = self.w['#tree'].get_selection().get_selected()
                t = {0: self.value('link').strip(), 1: (u[1:].replace('.', '!') if self.app == 'excel' else m[it][0]) if it is not None or self.app == 'excel' else '',
                     2: self.value('newname').strip(), 3: self.value('mail').strip()}[i]
            self.quiet = True
            self.w['text'].set_text(t)
            self.quiet = False

    # -- the buttons
    def choose_file(self, title, action, ok):
        d = Gtk.FileChooserDialog(title=title, transient_for=self, modal=True, action=action)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, ok, Gtk.ResponseType.ACCEPT)
        d.set_current_folder_uri(self.folder)
        u = d.get_uri() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        return u

    def press_file(self):
        u = self.choose_file('Link to File', Gtk.FileChooserAction.OPEN, 'OK')
        if u:
            self.w['link'].set_text(shown(u))
        self.w['link'].grab_focus()

    def press_change(self):
        u = self.choose_file('Create New Document', Gtk.FileChooserAction.SELECT_FOLDER, 'OK')
        if u:
            self.folder = u
            self.follow()

    def press_web(self):
        """the browser opens; the page one is on when coming back is the one that is meant"""
        self.want = time.time() * 1e6
        Gtk.show_uri_on_window(self, self.home(), Gdk.CURRENT_TIME)

    @staticmethod
    def home():
        return next((u for _t, u, _w in browsed(1)), 'http://www.microsoft.com/')

    def back(self, *_):
        if self.want:
            row = next(iter(browsed(1)), None)
            if row and row[2] > self.want:
                self.want = row[2]
                self.w['link'].set_text(row[1])
        return False

    def press_spot(self):
        v = Spot.open(self, {'values': {}, 'places': self.data['places']})
        if v is not None:
            self.place = v['at'] + ('A1' if v['at'].endswith('.') else '')
            self.follow()

    def press_remove(self):
        window.say({'ok': {'url': '', 'text': None if self.data['fixed'] else self.old['text']}})
        self.destroy()

    def good(self, v):
        u = self.address()
        if not u:
            return False
        v['url'] = u
        v['text'] = None if self.data['fixed'] else self.value('text') or shown(u)
        if self.bar.at == 2:
            p = GLib.filename_from_uri(u)[0]
            if os.path.exists(p):
                return self.wrong('newname', '%s already exists.' % window.shown_path(u))
            if not os.path.isdir(os.path.dirname(p)):
                return self.wrong('newname', 'The folder does not exist.')
            v['create'] = u
        if not u.startswith(('#', 'top:', 'heading:', 'jump:')):
            keep(u)
        return True


def shown(u):
    return window.shown_path(u) if u.startswith('file:') else u


def full(t, folder):
    """what a typed address means"""
    if re.match(r'(https?|ftp|file|mailto|news|telnet):', t, re.I):
        return t
    if re.match(r'www\.', t, re.I):
        return 'http://' + t
    if re.match(r'ftp\.', t, re.I):
        return 'ftp://' + t
    if re.fullmatch(r'[^@\s\\/]+@[^@\s\\/]+\.\w+', t):
        return 'mailto:' + t
    p = window.real_path(t)
    if not p.startswith('/'):
        p = os.path.join(GLib.filename_from_uri(folder)[0], p.replace('\\', '/'))
    a, hash_, b = p.partition('#')
    return GLib.filename_to_uri(os.path.normpath(a)) + hash_ + b
