"""Object (Word 2000, Excel 2000), Insert Object (PowerPoint 2000), Links, and Excel's Highlight Changes.  Written by us after Microsoft's descriptions; the work is done
by Office (paneless_objects.py)."""
import os
import re

import window
from boxes import Box, Gtk, GLib, area, box, btn, check, combo, edit, fill_list, group, lst, picked, radio, say, text
from docboxes import columns
from spellboxes import tell, yes

TYPES = [('Microsoft Drawing', 'drawing'), ('Microsoft Equation 3.0', 'equation'), ('Microsoft Excel Chart', 'chart'), ('Microsoft Excel Worksheet', 'sheet'), ('Microsoft PowerPoint Presentation', 'show'),
         ('Microsoft Word Document', 'document')]
DATE = re.compile(r'(0?[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])/(\d\d|\d{4})')
PLACE = re.compile(r"(.+!)?\$?([A-Za-z]{1,3}\$?\d+(:\$?[A-Za-z]{1,3}\$?\d+)?|[A-Za-z]{1,3}:\$?[A-Za-z]{1,3}|\d+:\$?\d+)")
OWNER = {'word': 'document', 'excel': 'worksheet', 'powerpoint': 'presentation'}


def pick_file(parent, title, folder, kinds=None):
    d = Gtk.FileChooserDialog(title=title, transient_for=parent, modal=True, action=Gtk.FileChooserAction.OPEN)
    d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.ACCEPT)
    d.set_current_folder_uri(folder)
    if kinds:
        f = Gtk.FileFilter()
        f.set_name('All files that can be inserted')
        for k in kinds:
            f.add_pattern('*.' + k); f.add_pattern('*.' + k.upper())
        d.add_filter(f)
    u = d.get_uri() if d.run() == Gtk.ResponseType.ACCEPT else None
    d.destroy()
    return u


class ObjectBox(Box):
    def file_good(self, v):
        t = v['file'].strip()
        p = window.real_path(t)
        if not p.startswith('/'):
            p = os.path.join(GLib.filename_from_uri(self.data['folder'])[0], p)
        if not os.path.isfile(p):
            return self.wrong('file', 'The file could not be found. Check the spelling of the file name and the path.')
        if p.rpartition('.')[2].lower() not in self.data['kinds'] and not v['link']:
            return self.wrong('file', 'The program needed to put this file into an object cannot be found.')
        v['file'], v['do'] = GLib.filename_to_uri(p), 'file'
        return True

    def press_browse(self):
        u = pick_file(self, 'Browse', self.data['folder'], self.data['kinds'])
        if u:
            self.w['file'].set_text(window.shown_path(u))
        self.w['file'].grab_focus()

    def kind_now(self):
        i = picked(self.w['#list'])
        return TYPES[i] if 0 <= i < len(TYPES) else TYPES[0]

    def result(self):
        self.w['#one'].set_text('Inserts a new %s object into' % self.kind_now()[0])
        self.w['#two'].set_text('your %s.' % OWNER[self.app])


class InsertObject(ObjectBox):
    title, W, H = 'Object', 420, 250

    def __new__(cls, data, xid, keys):
        if data['app'] == 'powerpoint' and cls is InsertObject:
            return PowerPointObject(data, xid, keys)
        return super().__new__(cls)

    def content(self):
        res = lambda one, two: [box('', 8, 174, 404, 66, 'Result'), text(20, 198, one, 380, key='#one' if not one else ''), text(20, 212, two, 380, key='#two' if not two else '')]
        new = [text(8, 14, '&Object type:', key='#t'), lst('#list', 8, 24, 280, 140), check('', 300, 140, 'Displ&ay as icon')] + res('', '')
        frm = [text(8, 14, 'File &name:', key='#f'), edit('file', 8, 34, 280), btn('!browse', 300, 34, 90, '&Browse...'), check('link' if self.app == 'excel' else '', 300, 66, 'Lin&k to file'),
               check('', 300, 86, 'Displ&ay as icon')] + res('Inserts the contents of the file into your %s so that' % OWNER[self.app], 'you can edit it later using the application which created the source file.')
        return {'Create New': new, 'Create from File': frm}

    def made(self):
        self.w['#t'].set_mnemonic_widget(self.w['#list']); self.w['#f'].set_mnemonic_widget(self.w['file'])
        fill_list(self.w['#list'], [t for t, _k in TYPES])
        self.w['#list'].get_selection().connect('changed', lambda *_: self.result())
        self.w['#list'].connect('row-activated', lambda *_: self.on_ok())
        self.w['file'].set_activates_default(True)
        self.result()

    def good(self, v):
        if self.tabs.at == 'Create New':
            v.update(do='new', type=self.kind_now()[1], file='')
            return True
        return self.file_good(v)


class PowerPointObject(ObjectBox):
    title, W, H = 'Insert Object', 460, 230

    def __init__(self, data, xid, keys):
        data['values']['how'] = 'new'
        super().__init__(data, xid, keys)

    def content(self):
        return [radio('how', 10, 40, 'Create &new', 'new'), radio('how', 10, 64, 'Create from &file', 'file'), text(122, 14, 'Object &type:', key='#t'), lst('#list', 122, 24, 236, 128),
                text(122, 28, 'Fil&e:', key='#f'), edit('file', 122, 46, 236), btn('!browse', 122, 74, 80, '&Browse...'), check('link', 214, 74, '&Link'), check('', 366, 140, '&Display as icon'),
                btn('!ok', 374, 17, 78, 'OK'), btn('!cancel', 374, 45, 78, 'Cancel'), box('', 8, 160, 444, 60, 'Result'), text(20, 182, '', 420, key='#one'), text(20, 196, '', 420, key='#two')]

    def made(self):
        self.w['#t'].set_mnemonic_widget(self.w['#list']); self.w['#f'].set_mnemonic_widget(self.w['file'])
        fill_list(self.w['#list'], [t for t, _k in TYPES])
        self.w['#list'].get_selection().connect('changed', lambda *_: self.links())
        self.w['#list'].connect('row-activated', lambda *_: self.on_ok())
        self.w['file'].set_activates_default(True)
        self.changed(['how'], self.links)
        self.get_child().show_all()
        for k in ('#t', '#list', '#f', 'file', '!browse', 'link'):
            self.w[k].set_no_show_all(True)
        self.links()

    def links(self):
        new = self.value('how') == 'new'
        for k in ('#t', '#list'):
            self.frame(self.w[k]).set_visible(new)
        for k in ('#f', 'file', '!browse', 'link'):
            self.w[k].set_visible(not new)
        if new:
            self.result()
        else:
            self.w['#one'].set_text('Inserts the contents of the file as an object into your presentation')
            self.w['#two'].set_text('so that you can activate it using the application which created it.')

    @staticmethod
    def frame(w):
        """a list sits in the frame with its scroll bar"""
        while isinstance(w.get_parent(), (Gtk.ScrolledWindow, Gtk.Frame, Gtk.Overlay)):
            w = w.get_parent()
        return w

    def good(self, v):
        if v['how'] == 'new':
            v.update(do='new', type=self.kind_now()[1], file='', link=False)
            return True
        return self.file_good(v)


class Links(Box):
    title, W, H = 'Links', 470, 236

    def content(self):
        return [text(8, 14, '&Source file:', key='#s'), text(196, 14, 'Item:'), text(270, 14, 'Type:'), text(326, 14, 'Update:'), lst('#list', 8, 24, 362, 112), text(8, 154, 'Source file:'),
                text(84, 154, '', 286, key='#file'), text(8, 172, 'Item in file:'), text(84, 172, '', 286, key='#item'), text(8, 190, 'Link type:'), text(84, 190, '', 286, key='#kind'), text(8, 216, 'Update:'),
                radio('', 84, 216, '&Automatic', False), radio('', 176, 216, '&Manual', True), btn('!ok', 380, 17, 84, 'OK'), btn('!cancel', 380, 45, 84, 'Cancel'), btn('!update', 380, 84, 84, '&Update Now'),
                btn('!open', 380, 112, 84, '&Open Source'), btn('!change', 380, 140, 84, 'Cha&nge Source...'), btn('!break', 380, 168, 84, '&Break Link')]

    def made(self):
        self.w['#s'].set_mnemonic_widget(self.w['#list'])
        self.model = columns(self.w['#list'], (186, 74, 56, 40))
        self.w['#list'].get_selection().connect('changed', lambda *_: self.links())
        self.show_rows(self.data['rows'])

    def show_rows(self, rows):
        at = max(0, picked(self.w['#list']))
        self.rows = rows
        self.model.clear()
        for u, item, kind in rows:
            self.model.append([window.shorter(window.shown_path(u), 180), item, kind, 'Manual'])
        if rows:
            self.w['#list'].set_cursor(Gtk.TreePath(min(at, len(rows) - 1)))
        self.links()

    def links(self):
        i = picked(self.w['#list'])
        r = self.rows[i] if 0 <= i < len(self.rows) else None
        self.w['#file'].set_text(window.shown_path(r[0]) if r else '')
        self.w['#item'].set_text(r[1] if r else '')
        self.w['#kind'].set_text(r[2] if r else '')
        for k in ('!update', '!open', '!change', '!break'):
            self.w[k].set_sensitive(r is not None and (k == '!open' or not self.data['locked']) and not (k == '!break' and r[2] == 'Object'))

    def told(self, m):
        self.show_rows(m['rows'])

    def act(self, what, **more):
        say({'ask': dict(more, act=what, row=picked(self.w['#list']))})

    def press_update(self): self.act('update')
    def press_open(self): self.act('open')

    def press_change(self):
        u = pick_file(self, 'Change Source', self.rows[picked(self.w['#list'])][0].rpartition('/')[0] or self.data['folder'])
        if u:
            self.act('change', url=u)

    def press_break(self):
        if yes(self, 'Are you sure you want to break the selected link?', self.app):
            self.act('break')


class TrackExcel(Box):
    title, W, H = 'Highlight Changes', 356, 226

    def content(self):
        return [check('track', 8, 16, '&Track changes while editing.  This also shares your workbook.'), box('', 8, 36, 340, 104, 'Highlight which changes'), check('', 18, 60, 'Whe&n:', True),
                combo('', 84, 60, 252, shown='All'), check('', 18, 86, 'Wh&o:'), combo('', 84, 86, 252, shown='Everyone'), check('', 18, 112, 'Whe&re:'), edit('', 84, 112, 252),
                check('', 8, 156, 'Highlight changes on &screen', True), check('', 8, 176, '&List changes on a new sheet'), btn('!ok', 192, 206, 75, 'OK'), btn('!cancel', 273, 206, 75, 'Cancel')]

    def made(self):
        self.w['track'].set_sensitive(not self.data['locked'])


class SelectChanges(Box):
    """after a picture of the original window (qa/round28/office/compare-changes.png)"""
    title, W, H = 'Select Changes to Accept or Reject', 318, 142

    def content(self):
        return [group(16, 'Which changes', 6, 306), check('when_on', 14, 40, 'Whe&n:'), combo('when', 74, 40, 232, [(t, t) for t in ('Not yet reviewed', 'Since date...')], edit=True),
                check('who_on', 14, 65, 'Wh&o:'), combo('who', 74, 65, 232, [(t, t) for t in self.data['names']]), check('where_on', 14, 90, 'Whe&re:'), edit('where', 74, 90, 232),
                btn('!ok', 154, 122, 75, 'OK'), btn('!cancel', 235, 122, 75, 'Cancel')]

    def made(self):
        c = self.w['when']
        c.connect('changed', lambda *_: c.get_active() == 1 and GLib.idle_add(self.today))
        self.w['where'].connect('changed', lambda e: self.w['where_on'].set_active(bool(e.get_text().strip())))
        for k in ('when', 'who'):
            self.changed([k], lambda k=k: self.ready and self.w[k + '_on'].set_active(True))

    def today(self):
        d = GLib.DateTime.new_now_local()
        self.w['when'].get_child().set_text('%d/%d/%d' % (d.get_month(), d.get_day_of_month(), d.get_year()))
        return False

    def good(self, v):
        t = v['when'].strip()
        if v['when_on'] and t != 'Not yet reviewed' and not DATE.fullmatch(t):
            return self.wrong('when', 'The date is not valid. Type it as in 12/31/2000.')
        if v['where_on'] and not PLACE.fullmatch(v['where'].strip()):
            return self.wrong('where', 'The reference is not valid.')
        return True


class ExcelChanges(Box):
    title, W, H = 'Accept or Reject Changes', 419, 152

    def content(self):
        return [text(5, 14, '', 400, key='#head'), area('#what', 5, 24, 409, 88)] + [
            btn(k, x, 131, 74, t) for k, x, t in (('!accept', 9, '&Accept'), ('!reject', 90, '&Reject'), ('!acceptall', 174, 'A&ccept All'), ('!rejectall', 255, 'Re&ject All'), ('!cancel', 339, 'Close'))]

    def area(self, key, o):
        self.what = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, editable=False, cursor_visible=False, can_focus=False)
        css = Gtk.CssProvider()
        css.load_from_data(b'textview, textview text { background-color: @theme_bg_color; color: @theme_fg_color; }')
        self.what.get_style_context().add_provider(css, 900)
        s = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN, overlay_scrolling=False)
        s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        s.add(self.what)
        self.room = s
        self.store = Gtk.ListStore(str)
        self.values = Gtk.TreeView(model=self.store, headers_visible=False)
        self.values.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0))
        self.values.connect('row-activated', lambda *a: self.ask('accept'))
        self.values.connect('map', lambda *a: GLib.timeout_add(50, lambda: self.values.grab_focus() and False))      # when the box opens with it, the box itself chooses the first button
        return s

    def made(self):
        self.set_default(self.w['!accept'])
        self.told(self.data)

    def told(self, m):
        if not m['of']:
            if m['n'] == 1:                                     # nothing there from the beginning
                GLib.idle_add(self.none)
            else:
                self.destroy()
            return
        several = m.get('several')
        want = self.values if several else self.what
        if self.room.get_child() is not want:
            self.room.remove(self.room.get_child())
            self.room.add(want)
            want.show()
        if several:                                             # a cell that was changed more than once: one of its values is chosen
            self.w['#head'].set_text('Select a value for cell %s:' % m['cell'])
            self.store.clear()
            for v in several:
                self.store.append([v])
            self.busy(False)
            self.w['!reject'].set_sensitive(False)              # the original value is one of the list
            self.values.set_cursor(Gtk.TreePath(len(several) - 1), None, False)
            self.values.grab_focus()
            return
        self.w['#head'].set_text('Change %d of %d made to this document:' % (m['n'], m['of']))
        self.what.get_buffer().set_text('%s, %s:\n\n%s' % (m['who'], m['when'], m['text']))
        self.busy(False)
        self.w['!accept'].grab_focus()

    def none(self):
        tell(self, 'No changes were found with the specified properties.', self.app)
        self.destroy()

    def busy(self, on):
        for k in ('!accept', '!reject', '!acceptall', '!rejectall'):
            self.w[k].set_sensitive(not on)

    def ask(self, what):
        self.busy(True)
        m = {'ask': what}
        if what == 'accept' and self.room.get_child() is self.values:
            m['value'] = self.values.get_cursor()[0].get_indices()[0]
        say(m)

    def press_accept(self): self.ask('accept')
    def press_reject(self): self.ask('reject')
    def press_acceptall(self): self.ask('acceptall')
    def press_rejectall(self): self.ask('rejectall')
    def on_ok(self): pass
