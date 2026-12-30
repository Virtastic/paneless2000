#!/usr/bin/python3 -I
"""File > New of Word 2000, Excel 2000 and PowerPoint 2000 ("New", "New Presentation").  Started by Office (pythonpath/paneless_options.py)
and by PowerPoint's start-up window (paneless-powerpoint-startup).

  new.py [XID [--keys]]       a line of JSON on standard input: {"app": "word", "folders": [the user's template folders], "tab": the page to open}
                              answer: {"blank": true} or {"open": FILE}; nothing = cancelled

Measured on a real Word 2000: 578x380 outside, 75 px squares for the icons.
"""
import os
import re
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
from window import (Frame, Tabs, Px, OPEN, run, say, width, w2kdlg, Gtk, Gdk, GLib, GdkPixbuf, Pango, PangoCairo, cairo,  # noqa: E402
                    fill, edge, rgb, FACE, DKSHADOW, HILIGHT, WINDOW)
from cplbase import SELBG as SELECT, SELTEXT, TEXT, WINTEXT  # noqa: E402

SHARED = '/usr/lib/libreoffice/share/template/common/'
# page -> (name, file): LibreOffice's own templates that belong into Office's pages.  Left out: those of its wizards (raw marks such as
# "#to#" in them), the Asian ones and the business card with its own logo.
WORD = (('Letters & Faxes', (('Modern Letter', 'officorr/Modern_business_letter_sans_serif.ott'), ('Elegant Letter', 'officorr/Modern_business_letter_serif.ott'))),
        ('Other Documents', (('Resume', 'personal/Resume1page.ott'), ('Curriculum Vitae', 'personal/CV.ott'))))
BLANK = {'word': 'Blank Document', 'excel': 'Workbook', 'powerpoint': 'Blank Presentation'}
KINDS = {'word': ('.ott', '.stw', '.dot', '.dotx', '.dotm'), 'excel': ('.ots', '.stc', '.xlt', '.xltx', '.xltm'),
         'powerpoint': ('.otp', '.sti', '.pot', '.potx', '.potm')}
ICONS = {'word': ('msoffice-winword-doc', 'application-msword-template'), 'excel': ('msoffice-excel-doc', 'application-vnd.openxmlformats-officedocument.spreadsheetml.template'),
         'powerpoint': ('msoffice-powerpnt-doc', 'application-vnd.openxmlformats-officedocument.presentationml.template')}
TYPE = {'word': 'Microsoft Word Template', 'excel': 'Microsoft Excel Template', 'powerpoint': 'Microsoft PowerPoint Template'}
CELL, ICON = 75, 32


class Item:
    def __init__(self, name, path=''):
        self.name, self.path, self.size, self.when = name, path, '', ''
        try:
            st = os.stat(path)
            self.size = '%d KB' % ((st.st_size + 1023) // 1024)
            self.when = re.sub(r'\b0(\d[/:])', r'\1', time.strftime('%m/%d/%Y %I:%M %p', time.localtime(st.st_mtime)))
        except OSError:
            pass


def found(app, folders):
    """[(page, [Item])]: General first, then Office's pages, then one page for every folder the user made, as in Office"""
    out = [('General', [Item(BLANK[app])])]

    def add(page, items):
        if items:
            for n, have in out:
                if n == page:
                    have += items
                    return
            out.append((page, items))
    if app == 'word':
        for page, files in WORD:
            add(page, [Item(n, SHARED + f) for n, f in files if os.path.exists(SHARED + f)])
    if app == 'powerpoint':
        d = SHARED + 'presnt'
        add('Design Templates', [Item(os.path.splitext(f)[0].replace('_', ' '), os.path.join(d, f)) for f in sorted(listing(d)) if f.endswith('.otp')])
    for d in folders:
        names = sorted(listing(d), key=str.lower)
        mine = lambda d, names: [Item(os.path.splitext(f)[0], os.path.join(d, f)) for f in names if f.lower().endswith(KINDS[app]) and f[0] not in '.~']
        add('General', mine(d, names))
        for sub in names:
            if os.path.isdir(os.path.join(d, sub)) and sub[0] != '.':
                add(sub, mine(os.path.join(d, sub), sorted(listing(os.path.join(d, sub)), key=str.lower)))
    return out


def listing(d):
    try:
        return os.listdir(d)
    except OSError:
        return []


def picture(name, size, scale):
    try:
        return Gdk.cairo_surface_create_from_pixbuf(Gtk.IconTheme.get_default().load_icon_for_scale(name, size, scale, Gtk.IconLookupFlags.FORCE_SIZE), scale, None)
    except GLib.Error:
        return None


def thumbnail(path):
    """the small picture of the first page that the file itself carries"""
    try:
        with zipfile.ZipFile(path) as z:
            info = next(i for i in z.infolist() if i.filename in ('Thumbnails/thumbnail.png', 'docProps/thumbnail.jpeg', 'docProps/thumbnail.png'))
            if info.file_size > 4 << 20:
                return None
            data = z.read(info)
        p = GdkPixbuf.PixbufLoader()
        p.write(data); p.close()
        return p.get_pixbuf()
    except (OSError, zipfile.BadZipFile, StopIteration, GLib.Error, RuntimeError, NotImplementedError):
        return None


class IconList(Gtk.DrawingArea):
    """the list view: large icons, list or details"""
    def __init__(self, app, chosen, start):
        super().__init__()
        self.app, self.chosen, self.start = app, chosen, start
        self.items, self.at, self.mode, self.typed = [], None, 'icons', ('', 0)
        self.set_can_focus(True)
        self.get_style_context().add_class('w2k-tahoma')
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('key-press-event', self.key)
        self.connect('size-allocate', self.placed)
        self.top, self.want = None, False                           # the scrolled window's adjustment: the headings stay in sight
        for s in ('focus-in-event', 'focus-out-event'):
            self.connect(s, lambda *_: self.queue_draw())

    def show_items(self, items, at=None):
        self.items, self.at = items, at
        self.fit(); self.queue_draw(); self.chosen()

    def show_mode(self, mode):
        self.mode, self.want = mode, True
        self.fit(); self.queue_draw(); self.queue_resize()

    def placed(self, *_):
        self.fit()
        if self.want:
            self.want = False
            GLib.idle_add(self.reveal, priority=GLib.PRIORITY_LOW)

    def scrolled(self, adj):
        self.top = adj
        adj.connect('value-changed', lambda *_: self.queue_draw())

    # -- places
    def across(self):
        W = max(self.get_allocated_width(), CELL)
        if self.mode == 'icons':
            return max(1, W // CELL)
        if self.mode == 'list':                                     # down first, then to the right
            return max(1, max(self.get_allocated_height(), 17) // 17)
        return 1

    def column(self):
        return max([self.wide(i.name) for i in self.items] or [0]) + 30

    def place(self, i):
        n = self.across()
        if self.mode == 'icons':
            return i % n * CELL, 2 + i // n * CELL, CELL, CELL
        if self.mode == 'list':
            w = self.column()
            return i // n * w, i % n * 17, w, 17
        return 0, 18 + i * 17, self.get_allocated_width(), 17

    def fit(self):
        last = self.place(len(self.items) - 1) if self.items else (0, 0, 0, 0)
        if self.mode == 'icons':
            size = (-1, last[1] + last[3])
        elif self.mode == 'list':
            size = (last[0] + last[2], -1)
        else:
            size = (sum(self.heads()), last[1] + last[3])
        if size != self.get_size_request():
            GLib.idle_add(lambda: self.set_size_request(*size) and False)

    def heads(self):
        return max(120, min(self.column(), 200)), 50, 160, 120

    def wide(self, text):
        return self.create_pango_layout(text).get_pixel_size()[0]

    def label(self, text):
        lay = self.create_pango_layout(text)
        lay.set_width((CELL - 6) * Pango.SCALE)
        lay.set_wrap(Pango.WrapMode.WORD_CHAR)
        lay.set_alignment(Pango.Alignment.CENTER)
        lay.set_height(-2)
        lay.set_ellipsize(Pango.EllipsizeMode.END)
        return lay

    # -- drawing
    def icon(self, cr, item, x, y, size, on):
        s = picture(ICONS[self.app][1 if item.path else 0], size, self.get_scale_factor())
        if s is None:
            return
        cr.set_source_surface(s, x, y)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        if on:                                                      # half navy, only where the picture is
            cr.push_group()
            cr.set_source_rgb(*[v / 255 for v in SELECT])
            cr.mask_surface(s, x, y)
            cr.pop_group_to_source()
            cr.paint_with_alpha(0.5)

    def text(self, cr, lay, x, y, w, h, on):
        """a name with its navy field and dotted edge"""
        live = self.has_focus()
        if on:
            fill(cr, x, y, w, h, SELECT if live else FACE)
        rgb(cr, SELTEXT if on and live else WINTEXT)
        cr.move_to(x + 2 - lay.get_pixel_extents()[1].x, y)
        PangoCairo.show_layout(cr, lay)
        if on and live:
            for px, py in [(i, j) for i in range(w) for j in (0, h - 1)] + [(i, j) for j in range(h) for i in (0, w - 1)]:
                if (px + py) % 2 == 0:
                    fill(cr, x + px, y + py, 1, 1, [255 - v for v in SELECT])

    def draw(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        fill(cr, 0, 0, self.get_allocated_width(), self.get_allocated_height(), WINDOW)
        for i, item in enumerate(self.items):
            x, y, w, h = self.place(i)
            on = i == self.at
            if self.mode == 'icons':
                self.icon(cr, item, x + 20, y, ICON, on)
                lay = self.label(item.name)
                tw, th = lay.get_pixel_size()
                self.text(cr, lay, x + (w - tw - 4) // 2 - 1, y + 36, tw + 4, th, on)
                continue
            self.icon(cr, item, x + 2, y, 16, on)
            lay = self.create_pango_layout(item.name)
            heads = self.heads()
            if self.mode == 'details' and lay.get_pixel_size()[0] > heads[0] - 26:
                lay.set_width((heads[0] - 26) * Pango.SCALE); lay.set_ellipsize(Pango.EllipsizeMode.END)
            tw, th = lay.get_pixel_size()
            self.text(cr, lay, x + 20, y + 1, tw + 5, 15, on)
            if self.mode == 'details':
                rgb(cr, WINTEXT)
                at = heads[0]
                for k, t in enumerate((item.size, TYPE[self.app] if item.path else '', item.when)):
                    lay = self.create_pango_layout(t)
                    cr.move_to(at + (heads[1] - 6 - lay.get_pixel_size()[0] if k == 0 else 6), y + 1)
                    PangoCairo.show_layout(cr, lay)
                    at += heads[k + 1]
        if self.mode == 'details':
            at, top = 0, int(self.top.get_value()) if self.top else 0
            for t, w in zip(('Name', 'Size', 'Type', 'Modified'), self.heads()):
                fill(cr, at, top, w, 17, FACE); edge(cr, at, top, w, 17, 'raised')
                lay = self.create_pango_layout(t)
                rgb(cr, TEXT)
                cr.move_to(at + (w - 8 - lay.get_pixel_size()[0] if t == 'Size' else 6), top + 2)
                PangoCairo.show_layout(cr, lay)
                at += w

    # -- the user
    def choose(self, i):
        self.at = i
        self.queue_draw(); self.chosen()
        if i is not None:
            self.reveal()

    def reveal(self):
        port = self.get_parent()
        while port is not None and not isinstance(port, Gtk.ScrolledWindow):
            port = port.get_parent()
        if port is not None and self.at is not None:
            x, y, w, h = self.place(self.at)
            port.get_vadjustment().clamp_page(max(0, y - (18 if self.mode == 'details' else 2)), y + h)
            port.get_hadjustment().clamp_page(x, x + min(w, port.get_allocated_width() - 4))
        return False

    def press(self, _w, ev):
        self.grab_focus()
        at = None
        if self.mode == 'details' and self.top and ev.y < self.top.get_value() + 17:
            return True
        for i in range(len(self.items)):
            x, y, w, h = self.place(i)
            if x <= ev.x < x + w and y <= ev.y < y + h:
                at = i
        if ev.type == Gdk.EventType.BUTTON_PRESS:
            self.choose(at)
        elif ev.type == Gdk.EventType.DOUBLE_BUTTON_PRESS and at is not None:
            self.start()
        return True

    def key(self, _w, ev):
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK) or not self.items:
            return False
        n = self.across()
        side, down = (1, n) if self.mode == 'icons' else (n, 1)
        if self.mode == 'details':
            side = 0
        last = len(self.items) - 1
        step = {Gdk.KEY_Left: -side, Gdk.KEY_Right: side, Gdk.KEY_Up: -down, Gdk.KEY_Down: down}.get(ev.keyval)
        if step is not None:
            to = 0 if self.at is None else self.at + step
            if 0 <= to <= last:
                self.choose(to)
            return True
        if ev.keyval in (Gdk.KEY_Home, Gdk.KEY_End):
            self.choose(0 if ev.keyval == Gdk.KEY_Home else last)
            return True
        c = chr(Gdk.keyval_to_unicode(ev.keyval) or 0)
        if c.isprintable() and c != ' ' or c == ' ' and self.typed[0] and ev.time - self.typed[1] < 1000:
            t = (self.typed[0] if ev.time - self.typed[1] < 1000 else '') + c.lower()
            self.typed = (t, ev.time)
            first = 0 if self.at is None else self.at + (len(t) == 1)
            for i in list(range(first, last + 1)) + list(range(0, first)):
                if self.items[i].name.lower().startswith(t):
                    self.choose(i)
                    break
            return True
        return False


# the three pictures: X black, B navy, W white, G grey, . nothing; 16x15
VIEWS = {'icons': ('XXXXXXXXXXXXXXXX', 'XBBBBBBBBBBBBBBX', 'XXXXXXXXXXXXXXXX', 'XWWWWWWWWWWWWWWX', 'XWWBBBWWWWWWWWWX', 'XWWBWBBWWWWWWWWX', 'XWWBWWBWWBBBWWWX', 'XWWBBBBWWBWBBWWX',
                   'XWWWWWWWWBWWBWWX', 'XWWXXXXWWBBBBWWX', 'XWWWWWWWWWWWWWWX', 'XWWWWWWWWXXXXWWX', 'XWWWWWWWWWWWWWWX', 'XXXXXXXXXXXXXXXX'),
         'list': ('XXXXXXXXXXXXXXXX', 'XBBBBBBBBBBBBBBX', 'XXXXXXXXXXXXXXXX', 'XWWWWWWWWWWWWWWX', 'XWGBWXXWWGBWXXWX', 'XWBBWWWWWBBWWWWX', 'XWWWWWWWWWWWWWWX', 'XWGBWXXWWGBWXXWX',
                  'XWBBWWWWWBBWWWWX', 'XWWWWWWWWWWWWWWX', 'XWGBWXXWWGBWXXWX', 'XWBBWWWWWBBWWWWX', 'XWWWWWWWWWWWWWWX', 'XXXXXXXXXXXXXXXX'),
         'details': ('XXXXXXXXXXXXXXXX', 'XBBBBBBBBBBBBBBX', 'XXXXXXXXXXXXXXXX', 'XWWWWWWWWWWWWWWX', 'XWWWWWXXXWXXXWWX', 'XWWWWWWWWWWWWWWX', 'XWWBBBBBBBBBBWWX', 'XWWWWWWWWWWWWWWX',
                     'XWWBWWXXXWXXXWWX', 'XWWWWWWWWWWWWWWX', 'XWWBWWXXXWXXXWWX', 'XWWWWWWWWWWWWWWX', 'XWWWWWWWWWWWWWWX', 'XXXXXXXXXXXXXXXX')}
INK = {'X': (0, 0, 0), 'B': (0, 0, 128), 'W': (255, 255, 255), 'G': (128, 128, 128)}
TIPS = {'icons': 'Large Icons', 'list': 'List', 'details': 'Details'}


class Views(Gtk.EventBox):
    """three buttons of which one is down"""
    def __init__(self, changed):
        super().__init__()
        self.at, self.changed, self.over = 'icons', changed, None
        self.set_has_tooltip(True)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('query-tooltip', self.tip)

    def draw(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        for i, (name, rows) in enumerate(VIEWS.items()):
            x, on = i * 23, name == self.at
            fill(cr, x, 0, 23, 22, FACE)
            if on:
                for px in range(x + 2, x + 21):
                    for py in range(2, 20):
                        if (px + py) % 2:
                            fill(cr, px, py, 1, 1, HILIGHT)
            edge(cr, x, 0, 23, 22, 'sunken' if on else 'raised')
            for r, row in enumerate(rows):
                for c, k in enumerate(row):
                    fill(cr, x + 3 + c + on, 4 + r + on, 1, 1, INK[k])

    def press(self, _w, ev):
        i = int(ev.x // 23)
        if ev.button == 1 and i < 3:
            self.at = list(VIEWS)[i]
            self.queue_draw(); self.changed(self.at)
        return True

    def tip(self, _w, x, _y, _k, tip):
        if x // 23 > 2:
            return False
        tip.set_text(TIPS[list(VIEWS)[x // 23]])
        return True


class Single(Gtk.Stack):
    """all pages show the same controls, only the list changes"""
    def set_visible_child_name(self, _name):
        pass


class New(Frame):
    def __init__(self, data, xid, keys):
        app = data['app']
        super().__init__('New Presentation' if app == 'powerpoint' else 'New', app, xid, keys)
        folders = data.get('folders') or [os.path.expanduser('~/.config/libreoffice/4/user/template')]
        self.pages = dict(found(app, folders))
        names = list(self.pages)
        rows, row = [], []
        for n in names:                                             # as many tabs in a row as fit
            if row and sum(width(x.replace('&', '&&')) + 14 for x in row + [n]) > 548:
                rows.append(row); row = []
            row.append(n)
        rows.append(row)
        self.list = IconList(app, self.chosen, self.on_ok)
        self.views = Views(self.list.show_mode)
        page = self.page(app)
        book = Single()
        book.add(page)
        self.tabs = Tabs(rows, book, self.turned)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        outer.set_margin_start(6); outer.set_margin_end(9); outer.set_margin_top(8); outer.set_margin_bottom(7)
        outer.pack_start(self.tabs, False, False, 0)
        row = self.buttons(14)
        row.set_margin_end(6)
        outer.pack_start(row, False, False, 0)
        self.add(outer)
        self.ok.grab_default()
        if data.get('tab') in names:
            self.tabs.choose(data['tab'])
        else:
            self.list.show_items(self.pages['General'], 0)
        self.connect('map', lambda *_: GLib.idle_add(self.list.grab_focus))

    def page(self, app):
        ctrls, custom = [], {}

        def put(cls, x, y, w, h, style, text='', ex=0):
            c = Px(cls, 1000 + len(ctrls), x, y, w, h, OPEN | style, ex, '')
            c.text = text
            ctrls.append(c)
            return c.id
        self.view = Gtk.DrawingArea()
        self.view.set_has_window(False)
        self.view.get_style_context().add_class('w2k-tahoma')
        self.view.connect('draw', self.draw_preview)
        port = self.port = Gtk.ScrolledWindow()
        port.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        port.set_overlay_scrolling(False)
        port.set_shadow_type(Gtk.ShadowType.IN)
        port.add(self.list)
        self.list.scrolled(port.get_vadjustment())
        custom[put('LIST', 13, 8, 353, 252, 0x10000)] = lambda _c: port
        custom[put('VIEWS', 376, 9, 69, 22, 0)] = lambda _c: self.views
        tall = 179 if app == 'word' else 220
        put('BUTTON', 376, 34, 164, tall + 6, 7, 'Preview')
        custom[put('PICTURE', 382, 50, 152, tall - 16, 0)] = lambda _c: self.view
        if app == 'word':
            put('BUTTON', 376, 221, 164, 39, 7, 'Create New')
            put('BUTTON', 384, 237, width('&Document') + 20, 16, 0x30009, '&Document')
            put('BUTTON', 468, 237, width('&Template') + 20, 16, 0x08000009, '&Template')     # LibreOffice cannot start a file as a template
        head = w2kdlg.Head((0, 0, 'New'))
        head.style = 0x48
        p = w2kdlg.DlgPage('office', (head, ctrls), custom=custom)
        for c in ctrls:
            if c.text == '&Document':
                p.w[c.id].set_active(True)
        p.set_size_request(549, 263)
        p.set_halign(Gtk.Align.START); p.set_valign(Gtk.Align.START)
        return p

    # -- what is chosen
    def turned(self):
        self.list.show_items(self.pages[self.tabs.at], 0 if self.tabs.at == 'General' else None)
        self.port.get_vadjustment().set_value(0); self.port.get_hadjustment().set_value(0)

    def first(self):
        return False

    def chosen(self):
        self.seen = None
        at = self.list.at
        if hasattr(self, 'ok'):
            self.ok.set_sensitive(at is not None)
        if at is not None and self.list.items[at].path:
            self.seen = thumbnail(self.list.items[at].path)
        self.view.queue_draw() if hasattr(self, 'view') else None

    def draw_preview(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        if self.seen is not None:
            pw, ph = self.seen.get_width(), self.seen.get_height()
            k = min((W - 8) / pw, (H - 8) / ph)
            tw, th = max(1, int(pw * k)), max(1, int(ph * k))
            x, y, s = (W - tw) // 2, (H - th) // 2, w.get_scale_factor()
            fill(cr, x - 1, y - 1, tw + 2, th + 2, DKSHADOW)
            pic = self.seen.scale_simple(tw * s, th * s, GdkPixbuf.InterpType.BILINEAR)
            cr.set_source_surface(Gdk.cairo_surface_create_from_pixbuf(pic, s, None), x, y)
            cr.paint()
            return
        lay = w.create_pango_layout('Select an icon to see a preview.' if self.list.at is None else 'Preview not available.')
        lay.set_width(W * Pango.SCALE); lay.set_alignment(Pango.Alignment.CENTER); lay.set_wrap(Pango.WrapMode.WORD)
        rgb(cr, TEXT)
        cr.move_to(0, (H - lay.get_pixel_size()[1]) // 2)
        PangoCairo.show_layout(cr, lay)

    def on_ok(self, *_):
        at = self.list.at
        if at is None:
            return
        path = self.list.items[at].path
        say({'open': path} if path else {'blank': True})
        self.destroy()


if __name__ == '__main__':
    GLib.set_prgname('paneless-office-new')
    run(New)
