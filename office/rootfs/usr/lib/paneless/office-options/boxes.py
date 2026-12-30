#!/usr/bin/python3 -I
"""Boxes of Word 2000 and Excel 2000 over a document.  Started by Office itself (share/extensions/paneless-office, pythonpath/paneless_boxes.py),
which sends the values as a line of JSON and does the work with what comes back.

  boxes.py XID [--keys]      {"app": "excel", "box": "ChartOptions", "values": {...}, ...}; answer {"ok": values}, nothing = cancelled
"""
import base64
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
from window import (Frame, Options, Tabs, rows, run, say, width, digits, w2kdlg, message, Gtk, Gdk, GLib, GdkPixbuf, Pango, PangoCairo, cairo,  # noqa: E402
                    fill, edge, rgb, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW)
from paneless_scheme import color  # noqa: E402
from pages import head, text, check, radio, edit, combo, button, spin, lst, box, area, CHECK, RADIO, EDIT, COMBO, SPIN  # noqa: E402

BLACK = color('WindowText', 255)                        # black in Windows Standard


def group(y, t, x=4, w=170):
    return (0, '', x, y, w, 13, t, {})                      # pages.HEAD with a line of its own length


def btn(key, x, y, w, t, **o):
    """a button as high as Word's, 22 with its black line; y is its middle"""
    return (6, key, x, y + 1, w, 22, t, o)                  # pages.BUTTON


def fill_list(tv, items, at=0, high=13):
    """the lines of a list; high = the distance from one to the next"""
    for c in tv.get_columns():
        for r in c.get_cells():
            if isinstance(r, Gtk.CellRendererPixbuf):
                r.set_visible(False)
    tv.set_enable_search(False)                            # GTK's own little search field
    if not getattr(tv, 'letters', False):
        tv.letters = tv.connect('key-press-event', letters)
    rows(tv, high)
    m = tv.get_model()
    m.clear()
    for t in items:
        m.append([None, t, None])
    if len(m):
        tv.set_cursor(Gtk.TreePath(max(0, at)))


def letters(tv, ev):
    """a letter chooses the next line that begins with it, as in every list of Windows"""
    c = chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower()
    if not c.strip() or not c.isprintable() or ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
        return False
    m, at = tv.get_model(), picked(tv)
    for k in range(1, len(m) + 1):
        i = (at + k) % len(m)
        if (m[i][1] or '').lower().startswith(c):
            tv.set_cursor(Gtk.TreePath(i))
            break
    return True


def picked(tv):
    path = tv.get_cursor()[0]
    return path.get_indices()[0] if path else -1


class Box(Options):
    """a box from its description: content() gives the controls of its page, or of each page behind a tab"""
    title, W, H = '', 100, 100
    tabs_class = Tabs

    def __init__(self, data, xid, keys):
        Frame.__init__(self, self.title, data['app'], xid, keys)
        self.data, self.old, self.ready = data, data['values'], False
        self.w, self.kind, self.info, self.page_of = {}, {}, {}, {}
        content = self.content()
        if isinstance(content, dict):
            book = Gtk.Stack()
            for name, c in content.items():
                book.add_named(self.page(name, c, self.W, self.H), name)
            self.tabs = self.tabs_class([list(content)], book, self.first)
            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            for side in ('start', 'end', 'top', 'bottom'):
                getattr(outer, 'set_margin_' + side)(7)
            outer.pack_start(self.tabs, False, False, 0)
            outer.pack_start(self.buttons(6), False, False, 0)
            self.add(outer)
            self.ok.grab_default()
        else:
            self.tabs = None
            self.body = self.page('', content, self.W, self.H)
            self.add(self.body)
            if '!ok' in self.w:
                self.ok = self.w['!ok']
                self.ok.grab_default()
        self.fill_in()
        self.shown = self.collect()
        self.ready = True
        self.made()
        self.connect('map', lambda *_: GLib.idle_add(self.first))

    def content(self):
        return []

    def made(self):
        """after everything has its value"""

    def first(self):
        if self.tabs is not None:
            return super().first()
        if self.get_mapped() and self.get_focus() is None:
            self.body.child_focus(Gtk.DirectionType.TAB_FORWARD)
            self.set_focus_visible(self._keys)
        return False

    def key(self, w, ev):
        if self.tabs is None and ev.state & Gdk.ModifierType.CONTROL_MASK and ev.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Page_Down, Gdk.KEY_Page_Up):
            return True
        return Frame.key(self, w, ev)

    def has(self, key):
        return bool(key) and (key[0] in '!#' or key in self.old)

    def area(self, key, o):
        a = Gtk.DrawingArea()
        a.set_has_window(False)
        a.get_style_context().add_class('w2k-tahoma')
        a.connect('draw', getattr(self, 'draw_' + key[1:]))
        return a

    def on(self, key, on):
        for w in ([b for _v, b in self.w[key]] if self.kind[key] == RADIO else [self.w[key]]):
            w.set_sensitive(on)
        if key + '.arrows' in self.w:
            self.w[key + '.arrows'].set_sensitive(on)

    def changed(self, keys, cb):
        for k in keys:
            for w in ([b for _v, b in self.w[k]] if self.kind[k] == RADIO else [self.w[k]]):
                w.connect('toggled' if isinstance(w, Gtk.ToggleButton) else 'changed', lambda *_: cb())

    def wrong(self, key, text):
        if self.tabs is not None:
            self.tabs.choose(self.page_of[key])
        self.w[key].grab_focus()
        message(self, text, Gtk.MessageType.WARNING, {'word': 'Microsoft Word', 'excel': 'Microsoft Excel', 'powerpoint': 'Microsoft PowerPoint'}[self.app])
        self.w[key].grab_focus()
        return False

    def good(self, v):
        """a last look at the values; False: the box stays"""
        return True

    def on_ok(self):
        v = self.collect()
        for key in v:
            if self.kind.get(key) == SPIN and 'turn' not in self.info[key] and self.w[key].get_sensitive() and not self.number(key, v):
                return
        if self.good(v):
            say({'ok': v})
            self.destroy()

    press_ok = on_ok

    def press_cancel(self):
        self.destroy()

    def told(self, m):
        """an answer to say({'ask': ...})"""


class Inner(Box):
    """a box that opens over another one: open(parent, data) gives its values, or None"""
    result = None

    @classmethod
    def open(cls, parent, data):
        w = cls(dict(data, app=parent.app), 0, parent._keys)
        w.set_transient_for(parent)
        w.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        w.show_all()
        Gtk.main()                                          # ends with the box (Frame)
        return w.result

    def on_ok(self):
        v = self.collect()
        for key in v:
            if self.kind.get(key) == SPIN and 'turn' not in self.info[key] and self.w[key].get_sensitive() and not self.number(key, v):
                return
        if self.good(v):
            self.result = v
            self.destroy()

    press_ok = on_ok


# ---- charts

class ChartOptions(Box):
    title, W, H = 'Chart Options', 453, 221

    def content(self):
        o, pages = self.old, {}
        see = [area('#chart', 185, 10, 264, 195)]
        names = [('title', 'Chart &title:'), ('xtitle', '&Category (X) axis:'), ('ytitle', '&Value (Y) axis:'), ('x2title', 'Second category (X) a&xis:'),
                 ('y2title', 'Second value (&Y) axis:')]
        if 'ztitle' in o:
            names[2] = ('ytitle', '&Series (Y) axis:')
            names[3:] = [('ztitle', '&Value (Z) axis:')]
        if 'xaxis' not in o:
            names = names[:1]
        page = []
        for i, (key, t) in enumerate(names):
            grey = {} if key in o else {'off': True}
            page += [text(4, 13 + 41 * i, t, **grey), edit(key if key in o else '', 20, 29 + 41 * i, 150)]
        pages['Titles'] = page + see
        if 'xaxis' in o:
            page = [group(13, 'Primary axis'), check('xaxis', 12, 33, '&Category (X) axis')]
            for i, (v, t) in enumerate(((0, 'A&utomatic'), (1, 'C&ategory'), (2, '&Time-scale'))):
                page.append(radio('xkind' if 'xkind' in o else '', 28, 53 + 19 * i, t, v))
            page.append(check('yaxis', 12, 112, '&Value (Y) axis' if 'zaxis' not in o else '&Series (Y) axis'))
            if 'zaxis' in o:
                page.append(check('zaxis', 12, 133, 'Va&lue (Z) axis'))
            elif o.get('x2axis') or o.get('y2axis'):
                page += [group(139, 'Secondary axis'), check('x2axis', 12, 159, 'Category (&X) axis'),
                         check('y2axis', 12, 179, 'Value (&Y) axis')]
            pages['Axes'] = page + see
            page = [group(13, 'Category (X) axis'), check('xgrid', 12, 33, '&Major gridlines'), check('xsub', 12, 53, 'M&inor gridlines'),
                    group(78, 'Value (Y) axis'), check('ygrid', 12, 98, 'Maj&or gridlines'), check('ysub', 12, 118, 'Mi&nor gridlines')]
            if 'zgrid' in o:
                page += [group(143, 'Value (Z) axis'), check('zgrid', 12, 163, 'Majo&r gridlines'), check('zsub', 12, 183, 'Mino&r gridlines')]
            pages['Gridlines'] = page + see
        pages['Legend'] = [check('legend', 4, 17, '&Show legend'), box('', 4, 33, 170, 117, 'Placement')] + [
            radio('place', 14, 54 + 19 * i, t, v) for i, (v, t) in enumerate((('BOTTOM', '&Bottom'), ('CORNER', '&Corner'), ('TOP', '&Top'), ('RIGHT', '&Right'), ('LEFT', '&Left')))] + see
        round_ = o['kind'] in ('PieDiagram', 'DonutDiagram')
        page = [box('', 4, 6, 170, 124, 'Data labels')]
        for i, (v, t) in enumerate(((0, 'N&one'), (1, 'Show &value'), (2, 'Show &percent'), (4, 'Show &label'), (6, 'Show label a&nd percent'))):
            page.append(radio('labels' if round_ or v not in (2, 6) else '', 14, 28 + 19 * i, t, v))
        pages['Data Labels'] = page + [check('key', 4, 144, 'Legend &key next to label')] + see
        if 'table' in o:
            pages['Data Table'] = [check('table', 4, 17, 'Show &data table'), check('tablekeys', 20, 37, 'Show &legend keys')] + see
        return pages

    def made(self):
        self.wait = 0
        self.show_picture(self.data.get('picture'))
        w = self.w
        keys = [k for k in self.kind if k and k[0] not in '#!']
        self.changed(keys, self.look)
        self.links()

    def links(self):
        on = lambda a, b, yes: self.on(b, yes) if b in self.w and a in self.w else None
        if 'xkind' in self.w:
            on('xaxis', 'xkind', self.value('xaxis'))
        on('legend', 'place', self.value('legend'))
        on('labels', 'key', self.value('labels') not in (0, None))
        if 'table' in self.w:
            on('table', 'tablekeys', self.value('table'))

    def look(self):
        self.links()
        if self.wait:
            GLib.source_remove(self.wait)
        self.wait = GLib.timeout_add(350, self.ask)

    def ask(self):
        self.wait = 0
        say({'ask': self.collect()})
        return False

    def told(self, m):
        if 'picture' in m:
            self.show_picture(m['picture'])

    def show_picture(self, data):
        self.pic = None
        if data:
            p = GdkPixbuf.PixbufLoader()
            try:
                p.write(base64.b64decode(data)); p.close()
                self.pic = p.get_pixbuf()
            except GLib.Error:
                pass
        self.queue_draw()

    def draw_chart(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        edge(cr, 0, 0, W, H, 'sunken')
        if self.pic is None:
            return
        pw, ph = self.pic.get_width(), self.pic.get_height()
        k = min((W - 6) / pw, (H - 6) / ph)
        s = self.get_scale_factor()
        pb = self.pic.scale_simple(max(1, int(pw * k * s)), max(1, int(ph * k * s)), GdkPixbuf.InterpType.HYPER)
        sf = Gdk.cairo_surface_create_from_pixbuf(pb, s, None)
        cr.set_source_surface(sf, (W - int(pw * k)) // 2, (H - int(ph * k)) // 2)
        cr.paint()


def little_chart(cr, x, y, sheet):
    """the two pictures of Chart Location, drawn: a chart on a sheet of its own, and one in a worksheet"""
    fill(cr, x, y, 40, 32, BLACK); fill(cr, x + 1, y + 1, 38, 27, WINDOW)
    for i in range(3):
        fill(cr, x + 6 + i * 8, y + 28, 8, 3, WINDOW if i == 0 else FACE)
        fill(cr, x + 13 + i * 8, y + 28, 1, 4, BLACK)
    if sheet:
        for i in range(1, 7):
            fill(cr, x + 1, y + i * 4, 38, 1, BLACK)
        for i in range(1, 5):
            fill(cr, x + i * 8, y + 1, 1, 27, BLACK)
        fill(cr, x + 6, y + 6, 27, 19, BLACK); fill(cr, x + 7, y + 7, 25, 17, WINDOW)
    b = y + (23 if sheet else 25)
    for i, (h, c) in enumerate(((7, (0, 0, 255)), (12, (255, 0, 255)), (9, (255, 255, 0)))):
        fill(cr, x + 11 + i * 7, b - h, 5, h, c)
    fill(cr, x + 9, b, 23, 1, BLACK); fill(cr, x + 9, b - 14, 1, 14, BLACK)


class ChartLocation(Box):
    title, W, H = 'Chart Location', 440, 163

    def content(self):
        return [head(14, 'Place chart:', 7),
                area('#new', 27, 30, 41, 33), radio('where', 84, 46, 'As new &sheet:', 'new'), edit('new', 192, 46, 236),
                area('#in', 27, 82, 41, 33), radio('where', 84, 98, 'As &object in:', 'in', same=True), combo('sheet', 192, 98, 236, [(x, x) for x in self.data['sheets']]),
                button('!ok', 274, 142, 75, 'OK'), button('!cancel', 355, 142, 75, 'Cancel')]

    def draw_new(self, _w, cr):
        little_chart(cr, 0, 0, False)

    def draw_in(self, _w, cr):
        little_chart(cr, 0, 0, True)

    def made(self):
        by = dict(self.w['where'])
        self.w['new'].connect('changed', lambda *_: by['new'].set_active(True))
        self.w['new'].connect('button-press-event', lambda *_: by['new'].set_active(True))
        self.w['sheet'].connect('changed', lambda *_: by['in'].set_active(True))

    def good(self, v):
        if v['where'] == 'in':
            return True
        n = v['new'].strip()
        if n.lower() in [x.lower() for x in self.data['names']]:
            return self.wrong('new', 'Cannot rename a sheet to the same name as another sheet, a referenced object library, or a workbook referenced by Visual Basic.')
        if not n or len(n) > 31 or any(c in n for c in ':\\/?*[]') or n[0] == "'" or n[-1] == "'":
            return self.wrong('new', 'While renaming a sheet or chart, you entered an invalid name. Try one of the following:\n\n'
                              '\u2022 Make sure the name you entered does not exceed 31 characters.\n\u2022 Make sure the name does not contain any of the following characters: '
                              ':  \\  /  ?  *  [  or  ].\n\u2022 Make sure you did not leave the name blank.')
        v['new'] = n
        return True


def main():
    sys.modules['boxes'] = sys.modules['__main__']                  # wordboxes.py asks for this file by its name
    import excelboxes
    import excelcells
    import excelpage
    import pptformatboxes
    import wordboxes
    import sharedboxes
    import wordformat
    import wordindex
    import wordlists
    import wordmail
    import wordmore
    BOXES = {c.__name__: c for m in (globals(), vars(wordboxes), vars(excelboxes), vars(excelcells), vars(excelpage), vars(pptformatboxes), vars(wordformat), vars(wordmore), vars(wordlists), vars(wordindex), vars(wordmail), vars(sharedboxes)) for c in list(m.values()) if isinstance(c, type) and issubclass(c, Box) and c is not Box}
    import xladd
    import xlboxes
    import xlcharts
    import xlformat
    BOXES.update(xlboxes.BOXES | xlcharts.BOXES | xlformat.BOXES | xladd.BOXES)
    GLib.set_prgname('paneless-office-options')
    import showboxes                                                # PowerPoint's show, Insert, File and Edit menus
    BOXES.update({n: c for n, c in vars(showboxes).items() if isinstance(c, type) and issubclass(c, Box) and c is not Box})
    run(lambda data, xid, keys: BOXES[data['box']](data, xid, keys))


if __name__ == '__main__':
    main()
