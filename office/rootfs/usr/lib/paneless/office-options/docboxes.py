"""Boxes of Office 2000 about the document: Properties, Paste Special, Highlight Changes, Accept or Reject Changes, Protect Document.  Written by us after Microsoft's
descriptions; the work is done by Office (paneless_docs.py)."""
import datetime
import os
import re

import window
from boxes import Box, Inner, Gtk, GLib, area, box, btn, check, combo, edit, fill, fill_list, lst, message, picked, radio, say, text, HILIGHT, SHADOW
from spellboxes import NAMES, yes

DOC = {'word': 'Microsoft Word Document', 'excel': 'Microsoft Excel Worksheet', 'powerpoint': 'Microsoft PowerPoint Presentation'}
ICON = {'word': 'application-msword', 'excel': 'application-vnd.ms-excel', 'powerpoint': 'application-vnd.ms-powerpoint'}
KINDS = {'text': 'Text', 'date': 'Date', 'number': 'Number', 'bool': 'Yes or no'}
SUGGESTED = ('Checked by', 'Client', 'Date completed', 'Department', 'Destination', 'Disposition', 'Division', 'Document number', 'Editor', 'Forward to', 'Group', 'Language', 'Mailstop', 'Matter',
             'Office', 'Owner', 'Project', 'Publisher', 'Purpose', 'Received from', 'Recorded by', 'Recorded date', 'Reference', 'Source', 'Status', 'Telephone number', 'Typist')


def when(d):
    if not d:
        return ''
    if not isinstance(d, datetime.datetime):
        d = datetime.datetime(*d)
    return d.strftime('%A, %B ') + '%d, %d %d:%s' % (d.day, d.year, d.hour % 12 or 12, d.strftime('%M:%S %p'))


def columns(tv, widths, high=13):
    for c in tv.get_columns():
        tv.remove_column(c)
    for i, w in enumerate(widths):
        c = Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=i)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(w)
        tv.append_column(c)
    m = Gtk.ListStore(*[str] * len(widths))
    tv.set_model(m); tv.set_enable_search(False)
    window.rows(tv, high)
    return m


class Properties(Box):
    W, H = 354, 344

    def __init__(self, data, xid, keys):
        self.title = data['name'] + ' Properties'
        self.path = GLib.filename_from_uri(data['url'])[0] if data['url'].startswith('file:') else ''
        try:
            self.stat = os.stat(self.path) if self.path else None
        except OSError:
            self.stat = None
        data['values'].update(cname='', ctype='text', cvalue='', cyes=True)
        self.custom, self.touched = [list(x) for x in data['custom']], False
        super().__init__(data, xid, keys)

    def content(self):
        d, st, app = self.data, self.stat, self.app
        name = os.path.basename(self.path) or d['name']
        size = '%s (%s bytes)' % (('%.1fKB' % (st.st_size / 1024)) if st.st_size < 1 << 20 else '%.1fMB' % (st.st_size / (1 << 20)), format(st.st_size, ',')) if st else ''
        stem, ext = os.path.splitext(name)
        clean = re.sub(r'[^A-Z0-9_~!#$%&\'()@^`{}-]', '', stem.upper())
        dos = (clean if len(stem) <= 8 and clean == stem.upper() else clean[:6] + '~1') + ext.upper()[:4] if st else ''
        stamp = lambda x: when(datetime.datetime.fromtimestamp(x)) if st else ''
        esc = lambda t: t.replace('&', '&&')
        gen = [area('#icon', 12, 12, 32, 32), text(60, 28, esc(name), 280), area('#l1', 8, 56, 338, 2), text(12, 74, 'Type:'), text(84, 74, DOC[app] if st else '', 260), text(12, 92, 'Location:'),
               text(84, 92, esc(window.shown_path(GLib.filename_to_uri(os.path.dirname(self.path)))) if st else '', 260, key='#where'), text(12, 110, 'Size:'), text(84, 110, size, 260), area('#l2', 8, 126, 338, 2),
               text(12, 144, 'MS-DOS name:'), text(84, 144, esc(dos), 260), text(12, 162, 'Created:'), text(84, 162, when(d['created']) if st else '', 260), text(12, 180, 'Modified:'),
               text(84, 180, stamp(st.st_mtime) if st else '', 260), text(12, 198, 'Accessed:'), text(84, 198, stamp(st.st_atime) if st else '', 260), area('#l3', 8, 216, 338, 2), text(12, 236, 'Attributes:'),
               check('', 84, 236, 'Read only', bool(st) and not os.access(self.path, os.W_OK)), check('', 84, 256, 'Archive', bool(st)), check('', 190, 236, 'Hidden', name[:1] == '.'), check('', 190, 256, 'System')]
        x, w = 84, 262
        summ = [text(8, 18, '&Title:'), edit('title', x, 18, w), text(8, 42, '&Subject:'), edit('subject', x, 42, w), text(8, 66, '&Author:'), edit('author', x, 66, w), text(8, 96, '&Manager:'),
                edit('manager', x, 96, w), text(8, 120, 'C&ompany:'), edit('company', x, 120, w), text(8, 150, 'Cat&egory:'), edit('category', x, 150, w), text(8, 174, '&Keywords:'),
                edit('keywords', x, 174, w), text(8, 198, '&Comments:', key='#c'), lst('comments', x, 188, w, 66, edit=True), text(8, 270, '&Hyperlink base:', off=True), edit('', x, 270, w),
                text(8, 298, 'Template:'), text(x, 298, esc(d['template'] or {'word': 'Normal', 'powerpoint': ''}.get(app, '')), w), check('', 8, 324, 'Sa&ve preview picture')]
        stats = []
        for i, (a, b) in enumerate((('Created:', when(d['created'])), ('Modified:', when(d['modified']) or stamp(st.st_mtime) if st else ''), ('Accessed:', stamp(st.st_atime) if st else ''), ('Printed:', when(d['printed'])),
                                    ('Last saved by:', d['by']), ('Revision number:', str(d['revision'])), ('Total editing time:', '%d Minute%s' % (d['minutes'], '' if d['minutes'] == 1 else 's')))):
            stats += [text(8, 16 + 19 * i + (8 if i > 3 else 0), a), text(104, 16 + 19 * i + (8 if i > 3 else 0), esc(b), 244)]
        if d['count']:
            stats += [text(8, 172, 'Statistics:'), lst('#stats', 104, 166, 242, 120)]
        cont = [text(8, 16, '&Document contents:', key='#dc'), lst('#contents', 8, 28, 338, 306)]
        cust = [text(8, 16, '&Name:', key='#cn'), edit('cname', 84, 16, 176), lst('#names', 84, 26, 176, 66), btn('!cadd', 270, 17, 76, '&Add'), btn('!cdel', 270, 44, 76, '&Delete'),
                text(8, 110, '&Type:'), combo('ctype', 84, 110, 176, list(KINDS.items())), text(8, 137, '&Value:', key='#cv'), edit('cvalue', 84, 137, 176), radio('cyes', 90, 137, '&Yes', True),
                radio('cyes', 150, 137, 'N&o', False), check('', 264, 137, '&Link to content'), text(8, 166, '&Properties:', key='#cp'), lst('#props', 8, 176, 338, 158)]
        return {'General': gen, 'Summary': summ, 'Statistics': stats, 'Contents': cont, 'Custom': cust}

    def fill_in(self):
        super().fill_in()
        self.w['comments'].get_buffer().set_text(self.old['comments'])

    def line(self, w, cr):
        fill(cr, 0, 0, 338, 1, SHADOW); fill(cr, 0, 1, 338, 1, HILIGHT)

    draw_l1 = draw_l2 = draw_l3 = line

    def draw_icon(self, _w, cr):
        s = self.get_scale_factor()
        try:
            sf = Gtk.IconTheme.get_default().load_surface(ICON[self.app], 32, s, None, Gtk.IconLookupFlags.FORCE_SIZE)
            cr.set_source_surface(sf, 0, 0); cr.paint()
        except GLib.Error:
            pass

    def made(self):
        w = self.w
        w['comments'].set_wrap_mode(Gtk.WrapMode.WORD)
        for a, b in (('#c', 'comments'), ('#dc', '#contents'), ('#cn', 'cname'), ('#cv', 'cvalue'), ('#cp', '#props')):
            w[a].set_mnemonic_widget(w[b])
        if '#stats' in w:
            m = columns(w['#stats'], (150, 80), 15)
            for a, b in self.data['count']:
                m.append([a, format(b, ',')])
            w['#stats'].get_selection().unselect_all()
        m = columns(w['#contents'], (330,))
        for depth, t in self.data['contents']:
            m.append(['    ' * depth + t])
        w['#contents'].get_selection().unselect_all()
        fill_list(w['#names'], SUGGESTED)
        w['#names'].get_selection().unselect_all()
        w['#names'].get_selection().connect('changed', lambda *_: w['cname'].set_text(SUGGESTED[picked(w['#names'])]) if w['#names'].has_focus() and picked(w['#names']) >= 0 else None)
        columns(w['#props'], (130, 110, 90))
        self.busy = False
        self.show_custom()
        w['#props'].get_selection().connect('changed', self.taken)
        w['cname'].connect('changed', lambda *_: self.links())
        w['cvalue'].connect('changed', lambda *_: self.links())
        w['ctype'].connect('changed', lambda *_: self.links())
        self.links()
        if self.data['readonly']:
            for k in ('title', 'subject', 'author', 'manager', 'company', 'category', 'keywords', 'comments', '!cadd', '!cdel'):
                w[k].set_sensitive(False)
        self.get_child().show_all()
        for _v, r in w['cyes']:
            r.hide(); r.set_no_show_all(True)
        self.links()
        self.tabs.choose('Summary')

    # -- Custom
    def as_text(self, kind, x):
        return ('Yes' if x else 'No') if kind == 'bool' else '%d/%d/%d' % (x[1], x[2], x[0]) if kind == 'date' else '%.12g' % x if kind == 'number' else x

    def show_custom(self):
        m = self.w['#props'].get_model()
        self.busy = True
        m.clear()
        for name, kind, x in sorted(self.custom, key=lambda r: r[0].lower()):
            m.append([name, self.as_text(kind, x), KINDS[kind]])
        self.w['#props'].get_selection().unselect_all()
        self.busy = False

    def row(self):
        n = self.value('cname').strip().lower()
        return next((r for r in self.custom if r[0].lower() == n), None) if n else None

    def taken(self, sel):
        m, it = sel.get_selected()
        if it is None or self.busy:
            return
        r = next(r for r in self.custom if r[0] == m[it][0])
        self.w['cname'].set_text(r[0])
        self.show_value('ctype', r[1])
        if r[1] == 'bool':
            self.show_value('cyes', r[2])
        else:
            self.w['cvalue'].set_text(self.as_text(r[1], r[2]))
        self.links()

    def links(self):
        if self.busy:
            return
        flag = self.value('ctype') == 'bool'
        for _v, r in self.w['cyes']:
            r.set_visible(flag)
        self.w['cvalue'].set_visible(not flag)
        r = self.row()
        lab = self.w['!cadd'].get_child()
        while isinstance(lab, Gtk.Bin):
            lab = lab.get_child()
        if isinstance(lab, Gtk.Label):
            lab.set_text_with_mnemonic('_Modify' if r else '_Add')
        ok = bool(self.value('cname').strip()) and (flag or bool(self.value('cvalue').strip())) and not self.data['readonly']
        self.w['!cadd'].set_sensitive(ok)
        self.w['!cdel'].set_sensitive(r is not None and not self.data['readonly'])

    def press_cadd(self):
        kind, t = self.value('ctype'), self.value('cvalue').strip()
        try:
            if kind == 'bool':
                x = bool(self.value('cyes'))
            elif kind == 'number':
                x = float(t.replace(',', ''))
            elif kind == 'date':
                a, b, c = (int(v) for v in re.split(r'[/.-]', t))
                c += 2000 if c < 30 else 1900 if c < 100 else 0
                datetime.date(c, a, b)
                x = [c, a, b]
            else:
                x = t
        except ValueError:
            # Office asks the same: the value does not fit its type, so it becomes a text
            self.w['cvalue'].grab_focus()
            message(self, 'The value entered does not match the specified type. The value will be stored as text.', Gtk.MessageType.WARNING, NAMES[self.app])
            kind, x = 'text', t
        r = self.row()
        if r is not None:
            r[1:] = [kind, x]
        else:
            self.custom.append([self.value('cname').strip(), kind, x])
        self.after()

    def press_cdel(self):
        self.custom.remove(self.row())
        self.after()

    def after(self):
        self.touched = True
        self.show_custom()
        self.w['cname'].set_text(''); self.w['cvalue'].set_text('')
        self.w['cname'].grab_focus()

    def good(self, v):
        v['comments'] = self.value('comments')
        v['custom'] = self.custom if self.touched else None
        return True


class PasteSpecial(Box):
    title, W, H = 'Paste Special', 412, 228
    TEXT = {'rtf': ('Formatted Text (RTF)', 'as text with font and table formatting.'), 'text': ('Unformatted Text', 'as text without any formatting.'), 'html': ('HTML Format', 'as HTML format.'),
            'bitmap': ('Bitmap', 'as a bitmap picture.'), 'meta': ('Picture (Enhanced Metafile)', 'as a picture (enhanced metafile format).')}

    def content(self):
        self.pastes = []
        for i, what, name in self.data['rows']:
            if what == 'link':
                continue
            if what == 'other':
                name = re.sub(r'^Microsoft Office [\d.]+ Text Document$', 'Microsoft Word Document', re.sub(r'^Microsoft Office [\d.]+ Spreadsheet$', 'Microsoft Excel Worksheet',
                              re.sub(r'^Microsoft Office [\d.]+ (Presentation|Drawing)$', r'Microsoft PowerPoint \1', name)))
                self.pastes.append((i, name + (' Object' if name.startswith('Microsoft') else ''), 'so that you can edit it using %s.' % name))
            else:
                self.pastes.append((i,) + self.TEXT[what])
        self.linked = [(i, 'Formatted Text (RTF)', 'as text with font and table formatting.') for i, what, _n in self.data['rows'] if what == 'link']
        src = next((n for _i, n, _t in self.pastes if n.startswith('Microsoft')), '').removesuffix(' Object')
        return [text(8, 14, 'Source:'), text(52, 14, src or 'Unknown', 260), radio('how', 10, 42, '&Paste:', 'paste'), radio('how', 10, 66, 'Paste &link:', 'link'), text(92, 32, '&As:', key='#as'),
                lst('#list', 92, 41, 222, 94), check('', 318, 104, '&Display as icon'), btn('!ok', 324, 17, 80, 'OK'), btn('!cancel', 324, 45, 80, 'Cancel'), box('', 8, 146, 396, 72, 'Result'),
                text(24, 168, '', 370, key='#one'), text(24, 182, '', 370, key='#two')]

    def made(self):
        by = dict(self.w['how'])
        by['link'].set_sensitive(bool(self.linked))
        by['paste'].set_sensitive(bool(self.pastes))
        if not self.pastes:
            by['link'].set_active(True)
        self.w['#as'].set_mnemonic_widget(self.w['#list'])
        self.changed(['how'], self.show_list)
        self.w['#list'].get_selection().connect('changed', lambda *_: self.result())
        self.w['#list'].connect('row-activated', lambda *_: self.on_ok())
        self.show_list()

    def rows(self):
        return self.pastes if self.value('how') == 'paste' else self.linked

    def show_list(self):
        rows = self.rows()
        fill_list(self.w['#list'], [r[1] for r in rows], next((i for i, r in enumerate(rows) if r[1].startswith('Formatted')), 0))
        self.result()

    def result(self):
        i = picked(self.w['#list'])
        t = self.rows()[i][2] if 0 <= i < len(self.rows()) else ''
        link = self.value('how') == 'link'
        self.w['#one'].set_text('Inserts the contents of the Clipboard ' + (t if len(t) < 32 else t.rpartition(' using')[0] + ' using' if ' using' in t else 'as text with font and'))
        self.w['#two'].set_text(('' if len(t) < 32 else t.rpartition(' using ')[2] if ' using' in t else 'table formatting.') + (' Paste Link creates a link to the source file.' if link else ''))

    def good(self, v):
        v['format'] = self.rows()[picked(self.w['#list'])][0]
        return True


class HighlightChanges(Box):
    title, W, H = 'Highlight Changes', 268, 114

    def content(self):
        return [check('track', 8, 16, '&Track changes while editing'), check('show', 8, 36, '&Highlight changes on screen'), check('', 8, 56, 'Highlight changes in &printed document', self.old['show']),
                btn('!options', 12, 94, 76, '&Options...'), btn('!ok', 98, 94, 76, 'OK'), btn('!cancel', 184, 94, 76, 'Cancel')]

    def made(self):
        if self.data['locked']:
            self.w['track'].set_sensitive(False)

    def press_options(self):
        w = window.Options(self.data['options'], 0, self._keys)
        w.set_transient_for(self); w.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        w.get_child().show_all()
        w.tabs.choose('Track Changes')
        w.show_all()
        Gtk.main()


class Changes(Box):
    title, W, H = 'Accept or Reject Changes', 430, 116

    def content(self):
        return [box('', 6, 4, 196, 76, 'Changes'), text(16, 26, 'No changes selected.', 180, key='#who'), text(16, 42, '', 180, key='#kind'), text(16, 58, '', 180, key='#when'),
                box('', 210, 4, 214, 76, 'View'), radio('', 220, 24, 'Changes with highli&ghting', True), radio('', 220, 43, 'Changes with&out highlighting', False), radio('', 220, 62, 'Origina&l', False),
                btn('!accept', 6, 98, 54, '&Accept'), btn('!reject', 63, 98, 54, '&Reject'), btn('!acceptall', 122, 98, 60, 'A&ccept All'), btn('!rejectall', 185, 98, 60, 'Re&ject All'),
                btn('!prev', 250, 98, 28, '\u2190'), btn('!next', 281, 98, 50, '\u2192 &Find'), btn('!undo', 334, 98, 42, '&Undo'), btn('!cancel', 379, 98, 45, 'Close')]

    def made(self):
        self.show_now(self.data)
        self.set_default(self.w['!next'])

    def show_now(self, m):
        n = m['now']
        self.w['#who'].set_text(n['author'] or 'Unknown Author' if n else 'No changes selected.' if m['any'] else 'The document contains no changes.')
        self.w['#kind'].set_text({'Insert': 'Inserted', 'Delete': 'Deleted', 'Format': 'Formatted', 'ParagraphFormat': 'Formatted', 'TextTable': 'Table changed'}.get(n['kind'], n['kind']) if n else '')
        d = n and n['date']
        self.w['#when'].set_text('%d/%d/%d %d:%02d %s' % (d[1], d[2], d[0], d[3] % 12 or 12, d[4], 'PM' if d[3] > 11 else 'AM') if d else '')
        self.set_default(self.w['!accept' if n else '!next'])
        lock = m['locked']
        for k, on in (('!accept', n and not lock), ('!reject', n and not lock), ('!acceptall', m['any'] and not lock), ('!rejectall', m['any'] and not lock), ('!next', m['any']), ('!prev', m['any']), ('!undo', m['undo'])):
            self.w[k].set_sensitive(bool(on))

    def told(self, m):
        self.show_now(m)

    def press_accept(self): say({'ask': 'accept'})
    def press_reject(self): say({'ask': 'reject'})
    def press_next(self): say({'ask': 'next'})
    def press_prev(self): say({'ask': 'prev'})
    def press_undo(self): say({'ask': 'undo'})
    def on_ok(self): pass

    def press_acceptall(self):
        if self.sure('Do you want to accept all remaining changes without reviewing them?'):
            say({'ask': 'acceptall'})

    def press_rejectall(self):
        if self.sure('Do you want to reject all remaining changes without reviewing them?'):
            say({'ask': 'rejectall'})

    def sure(self, t):
        return yes(self, t, self.app)


class Protect(Box):
    title, W, H = 'Protect Document', 256, 158

    def content(self):
        return [box('', 7, 6, 160, 84, 'Protect document for'), radio('what', 17, 28, '&Tracked changes', 'changes'), radio('', 17, 48, '&Comments', False), radio('what', 17, 68, '&Forms', 'forms', same=True),
                btn('!sections', 88, 68, 70, '&Sections...'), text(8, 110, '&Password (optional):'), edit('password', 8, 130, 158), btn('!ok', 176, 17, 74, 'OK'), btn('!cancel', 176, 45, 74, 'Cancel')]

    def made(self):
        self.w['password'].set_visibility(False)
        self.w['password'].set_activates_default(True)
        self.w['!sections'].set_sensitive(False)                # LibreOffice protects the whole document
        self.changed(['what'], self.links)
        self.links()

    def links(self):
        self.w['password'].set_sensitive(self.value('what') == 'changes')        # LibreOffice keeps none for forms

    def good(self, v):
        if v['what'] != 'changes':
            v['password'] = ''
        if v['password']:

            class Again(Inner):
                title, W, H = 'Confirm Password', 256, 96

                def content(self):
                    return [text(8, 14, '&Reenter password:'), edit('again', 8, 32, 240), btn('!ok', 92, 76, 74, 'OK'), btn('!cancel', 174, 76, 74, 'Cancel')]

                def made(self):
                    self.w['again'].set_visibility(False); self.w['again'].set_activates_default(True)
            r = Again.open(self, {'values': {'again': ''}})
            if r is None:
                return False
            if r['again'] != v['password']:
                return self.wrong('password', 'The password confirmation does not match.')
        return True


class Unprotect(Box):
    title, W, H = 'Unprotect Document', 256, 96

    def __new__(cls, data, xid, keys):
        if not data['ask']:                                     # protected without a password: at once
            say({'ok': {'password': ''}})
            raise SystemExit(0)
        return super().__new__(cls)

    def content(self):
        return [text(8, 14, '&Password:'), edit('password', 8, 32, 240), btn('!ok', 92, 76, 74, 'OK'), btn('!cancel', 174, 76, 74, 'Cancel')]

    def made(self):
        self.w['password'].set_visibility(False)
        self.w['password'].set_activates_default(True)

    def on_ok(self):
        say({'ask': {'try': self.value('password')}})

    press_ok = on_ok

    def told(self, m):
        if m['right']:
            say({'ok': {'password': ''}})
            self.destroy()
        else:
            self.wrong('password', 'The password is incorrect.')
            self.w['password'].set_text('')
