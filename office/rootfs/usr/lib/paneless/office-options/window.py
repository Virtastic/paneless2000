#!/usr/bin/python3 -I
"""Tools > Options of Word 2000, Excel 2000 and PowerPoint 2000.  Started by Office itself (share/extensions/paneless-office,
pythonpath/paneless_options.py), which sends the present settings as a line of JSON and applies what comes back; see there.

  window.py XID [--keys]      over window XID; --keys: opened with the keyboard, so the dotted rectangle shows at once
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.environ.get('PANELESS_CPL2_LIB', '/usr/lib/paneless/cpl2'), '/usr/lib/paneless-explorer']

import w2kdlg  # noqa: E402  (brings the styles and cplbase with it)
from cplbase import Gtk, Gdk, GLib, GdkPixbuf, Pango, cpl, message, fill, edge, rgb, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW, TEXT as INK  # noqa: E402
import gi  # noqa: E402
gi.require_version('GdkX11', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import GdkX11, PangoCairo  # noqa: E402
import cairo  # noqa: E402
import pages  # noqa: E402
from pages import HEAD, TEXT, CHECK, RADIO, EDIT, COMBO, BUTTON, SPIN, LIST, BOX, AREA  # noqa: E402

NEW = 'NEW LIST'
OPEN = 0x50000000


def say(what):
    print(json.dumps(what), flush=True)


def shown_path(url):
    p = GLib.filename_from_uri(url)[0] if url.startswith('file:') else url
    try:
        import shellns
        return shellns.to_win(p) or p
    except Exception:
        return p


def real_path(t):
    if t.startswith('/'):
        return t
    try:
        import shellns
        return shellns.from_win(t) or t
    except Exception:
        return t


class Px(w2kdlg.Ctrl):
    """a control whose place is given in pixels"""
    def px(self):
        return self.x, self.y, self.w, self.h


class Page(w2kdlg.DlgPage):
    size = (0, 0)

    def do_get_preferred_width(self):
        return self.size[0], self.size[0]

    def do_get_preferred_height(self):
        return self.size[1], self.size[1]


def width(text):
    lab = Gtk.Label()
    lab.get_style_context().add_class('w2k-tahoma')
    return lab.create_pango_layout(w2kdlg.plain(text)).get_pixel_size()[0]


def shorter(path, room):
    """C:\\...\\ and as many of the last folders as there is room for, as Word shows them"""
    parts = path.split('\\')
    for i in range(1, len(parts) - 1):
        if width(path.replace('&', '&&')) <= room:
            break
        path = '\\'.join([parts[0], '...'] + parts[i + 1:])
    return path


def rows(tv, height):
    """a list box of the original: lines without room between them"""
    tv.get_style_context().add_class('w2k-office')
    for c in tv.get_columns():
        for r in c.get_cells():
            r.set_property('ypad', 0)
            r.set_fixed_size(16 if isinstance(r, Gtk.CellRendererToggle) else -1, height)


class Heading(Gtk.DrawingArea):
    """a title with a line up to the right edge, Office's way of making groups"""
    def __init__(self, text):
        super().__init__()
        self.set_has_window(False)
        self.text = text
        self.get_style_context().add_class('w2k-tahoma')
        self.connect('draw', self.draw)

    def draw(self, _w, cr):
        lay = self.create_pango_layout(self.text)
        tw = lay.get_pixel_size()[0]
        rgb(cr, INK)
        cr.move_to(0, 0)
        PangoCairo.show_layout(cr, lay)
        x, w = tw + 6, self.get_allocated_width()
        fill(cr, x, 6, w - x, 1, SHADOW)
        fill(cr, x, 7, w - x, 1, HILIGHT)


class Tabs(Gtk.EventBox):
    """A tab control whose tabs stand in rows, each as wide as the page.  The row of the chosen tab comes to the page."""
    H = 18
    DROP = 0                                        # how much lower the names stand than usual

    def __init__(self, rows, book, changed):
        super().__init__()
        self.rows, self.book, self.changed = [list(r) for r in rows], book, changed
        self.names = [n for r in rows for n in r]
        self.at = self.names[0]
        self.get_style_context().add_class('w2k-tahoma')
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.top = 2 + self.H * len(rows)
        book.set_margin_top(self.top + 2)
        book.set_margin_bottom(3); book.set_margin_start(4); book.set_margin_end(4)
        self.add(book)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('key-press-event', self.key)
        for s in ('focus-in-event', 'focus-out-event'):
            self.connect(s, lambda *_: self.queue_draw())

    def do_focus(self, direction):
        """Tab: the tab, then the controls of its page.  GTK's own rule gives a container that can take the focus back to it at every step."""
        back = direction in (Gtk.DirectionType.TAB_BACKWARD, Gtk.DirectionType.UP, Gtk.DirectionType.LEFT)
        inside = self.get_focus_child() is not None
        if not inside and (self.has_focus() if back else not self.has_focus()):
            if back:
                return False
            self.grab_focus()
            return True
        if self.book.child_focus(direction):
            return True
        if back:
            self.grab_focus()
        return back

    def places(self):
        W = self.get_allocated_width() - 4
        for i, row in enumerate(self.rows[::-1]):                   # the first row stands at the page, the others above it
            need = [self.create_pango_layout(n).get_pixel_size()[0] + 12 for n in row]
            more = W - sum(need) if len(self.rows) > 1 else 0       # one row alone keeps the tabs as narrow as their names
            x = 2
            for j, n in enumerate(row):
                w = need[j] + more * (j + 1) // len(row) - more * j // len(row)
                yield n, x, 2 + self.H * i, w
                x += w

    def tab(self, cr, name, x, y, w, on):
        h = self.H + (1 if on else 0)
        if on:
            x, y, w, h = x - 2, y - 2, w + 4, h + 2
        fill(cr, x, y + 2, w, h - 2, FACE); fill(cr, x + 2, y, w - 4, 2, FACE)
        fill(cr, x, y + 2, 1, h - 2, HILIGHT); fill(cr, x + 1, y + 1, 1, 1, HILIGHT); fill(cr, x + 2, y, w - 4, 1, HILIGHT)
        fill(cr, x + w - 1, y + 2, 1, h - 2, DKSHADOW); fill(cr, x + w - 2, y + 1, 1, 1, DKSHADOW); fill(cr, x + w - 2, y + 2, 1, h - 2, SHADOW)
        lay = self.create_pango_layout(name)
        tw, th = lay.get_pixel_size()
        rgb(cr, INK)
        tx, ty = x + (w - tw) // 2, y + (4 if on else 3) + self.DROP
        cr.move_to(tx, ty)
        PangoCairo.show_layout(cr, lay)
        if on and self.has_focus() and self.get_toplevel().get_focus_visible():
            rgb(cr, INK)
            cr.set_line_width(1); cr.set_dash([1, 1], 0.5)
            cr.rectangle(x + 4.5, y + 3.5, w - 9, th + 1)
            cr.stroke()
            cr.set_dash([])

    def draw(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        W, H = self.get_allocated_width(), self.get_allocated_height()
        chosen = None
        for n, x, y, w in self.places():
            if n == self.at:
                chosen = (n, x, y, w)
            else:
                self.tab(cr, n, x, y, w, False)
        t = self.top
        fill(cr, 0, t, W, H - t, FACE)
        fill(cr, 0, t, W - 1, 1, HILIGHT); fill(cr, 0, t, 1, H - t - 1, HILIGHT)
        fill(cr, W - 1, t, 1, H - t, DKSHADOW); fill(cr, 0, H - 1, W, 1, DKSHADOW)
        fill(cr, W - 2, t + 1, 1, H - t - 2, SHADOW); fill(cr, 1, H - 2, W - 2, 1, SHADOW)
        if chosen:
            self.tab(cr, *chosen, True)
        return False

    def choose(self, name, focus=False):
        if name not in self.names:
            return
        self.at = name
        i = next(i for i, r in enumerate(self.rows) if name in r)
        self.rows = self.rows[i:] + self.rows[:i]
        self.book.set_visible_child_name(name)
        self.queue_draw()
        if focus:
            self.grab_focus()
        else:
            self.changed()

    def press(self, _w, ev):
        for n, x, y, w in self.places():
            if ev.button == 1 and x <= ev.x < x + w and y <= ev.y < y + self.H:
                self.choose(n, focus=n == self.at)
                return True
        return False

    def step(self, d, focus=False):
        self.choose(self.names[(self.names.index(self.at) + d) % len(self.names)], focus)

    def key(self, _w, ev):
        d = {Gdk.KEY_Left: -1, Gdk.KEY_Up: -1, Gdk.KEY_Right: 1, Gdk.KEY_Down: 1}.get(ev.keyval)
        if d and self.has_focus():
            self.step(d, True)
            return True
        return False


class Frame(Gtk.Window):
    """what Options and New have in common: the frame, its place over Office, the keys, OK and Cancel"""
    def __init__(self, title, app, xid, keys):
        super().__init__(title=title)
        self.app, self.xid, self._keys = app, xid, keys
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        self.set_modal(True)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name({'word': 'msoffice-winword', 'excel': 'msoffice-excel', 'powerpoint': 'msoffice-powerpnt'}[self.app])
        self.get_style_context().add_class('w2k-tahoma')
        if w2kdlg.paneless_helpbtn:
            w2kdlg.paneless_helpbtn.enable(self)
        self.connect('realize', self.over)
        self.connect('key-press-event', self.key)
        self.connect('button-press-event', lambda *_: setattr(self, '_keys', False) or False)
        self.connect('destroy', lambda *_: Gtk.main_quit())
        self.connect('map', lambda w: w.set_mnemonics_visible(True))            # Office's own windows always underline the letters
        self.connect('notify::mnemonics-visible', lambda w, _p: None if w.get_mnemonics_visible() else w.set_mnemonics_visible(True))

    def buttons(self, gap):
        row = Gtk.Box(spacing=gap)
        row.set_halign(Gtk.Align.END)
        self.ok = cpl.button('OK', self.on_ok)
        cancel = cpl.button('Cancel', self.destroy)
        for b in (self.ok, cancel):
            b.set_size_request(75, 24)
            b.get_style_context().add_class('paneless-cpl2-sized')
            b.set_can_default(True)
            row.pack_start(b, False, False, 0)
        return row

    # -- the window
    def over(self, _w):
        g = self.get_window()
        g.set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE)
        if not self.xid:
            return
        try:
            up = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), self.xid)
        except TypeError:
            up = None
        if up is None:
            return
        g.set_transient_for(up)
        _, x, y = up.get_origin()
        w, h = self.get_size()
        work = Gdk.Display.get_default().get_monitor_at_window(up).get_workarea()
        self.move(max(work.x, min(x + (up.get_width() - w) // 2, work.x + work.width - w - 8)),
                  max(work.y, min(y + (up.get_height() - h) // 2 - 12, work.y + work.height - h - 30)))

    def first(self):
        """a page that opens gives the focus to its first control"""
        p = self.tabs.book.get_visible_child()
        if self.get_mapped():
            old = self.get_focus()
            if old is None or not old.is_ancestor(p):
                if not p.child_focus(Gtk.DirectionType.TAB_FORWARD):
                    self.tabs.grab_focus()
                self.set_focus_visible(self._keys)
        return False

    def key(self, _w, ev):
        self._keys = True
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        if ev.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        if ctrl and ev.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Page_Down, Gdk.KEY_Page_Up):
            back = ev.keyval == Gdk.KEY_Page_Up or ev.state & Gdk.ModifierType.SHIFT_MASK
            self.tabs.step(-1 if back else 1)
            return True
        return False

class Options(Frame):
    def __init__(self, data, xid, keys):
        super().__init__('Options', data['app'], xid, keys)
        self.old, self.data, self.ready = data['values'], data, False
        self.w, self.kind, self.info, self.page_of = {}, {}, {}, {}
        W, H, rows, content = pages.APPS[self.app]
        book = Gtk.Stack()                  # not a Gtk.Notebook: the keys/ module turns the pages of one with Ctrl+Tab by itself
        for row in rows:
            for name in row:
                book.add_named(self.page(name, content[name], W, H), name)
        self.tabs = Tabs(rows, book, self.first)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        outer.set_margin_start(6); outer.set_margin_end(6); outer.set_margin_top(7); outer.set_margin_bottom(7)
        outer.pack_start(self.tabs, False, False, 0)
        outer.pack_start(self.buttons(6), False, False, 0)
        self.add(outer)
        self.ok.grab_default()
        self.fill_in()
        self.shown = self.collect()
        self.ready = True
        self.connect('map', lambda *_: GLib.idle_add(self.first))

    def key(self, w, ev):
        if self.app == 'excel' and ev.keyval == Gdk.KEY_F9 and self.tabs.at == 'Calculation':
            self.do('calcnow')
            return True
        return super().key(w, ev)

    # -- a page from its description
    def page(self, name, content, W, H):
        ctrls, custom, note, n = [], {}, [], 1000
        doc = self.data.get('document') or {'word': 'Document1'}.get(self.app, '')

        def put(cls, x, y, w, h, style, text='', ex=0):
            nonlocal n
            n += 1
            c = Px(cls, n, x, y, w, h, OPEN | style, ex, '')
            c.text = text
            ctrls.append(c)
            return n
        for kind, key, x, y, w, h, text, o in content:
            if '%s' in text:
                text = text % doc.replace('&', '&&')
            top = y - h // 2
            grey = 0x08000000 if o.get('off') else 0
            if kind == HEAD:
                custom[put('STATIC', x, y - 7, w or W - 5 - x, 14, 0x20000)] = lambda _c, t=text: Heading(w2kdlg.plain(t))
                continue
            if kind == TEXT:
                i = put('STATIC', x, y - 7, w or width(text) + 4, 14, 0x20000 | grey, text)
            elif kind == CHECK:
                i = put('BUTTON', x, top, w or width(text) + 20, o.get('h', h), 0x10003, text)
            elif kind == RADIO:
                before = note and note[-1][1] == RADIO or o.get('same')
                i = put('BUTTON', x, top, width(text) + 20, h, 0x10009 | (0 if before else 0x20000), text)
            elif kind == EDIT:
                i = put('EDIT', x, top, w, h, 0x810080, ex=0x200)
            elif kind == COMBO:
                i = put('COMBOBOX', x, top, w, h, 0x210002 if o.get('edit') else 0x210003)      # edit: a field one can type in
            elif kind == BUTTON:
                i = put('BUTTON', x, y - 12, w, h, 0x10000, text)
            elif kind == SPIN:
                i = put('EDIT', x, top, w, h, 0x810080, ex=0x200)
                o = dict(o, arrows=put('MSCTLS_UPDOWN32', x + w - 16, top, 16, h, 0x36))
            elif kind == LIST:
                i = put('EDIT' if o.get('edit') else 'LISTBOX', x, y, w, h, 0x810004 | 0x200000 | 0x1000 if o.get('edit') else 0xA10001, ex=0x200)
            elif kind == BOX:
                i = put('BUTTON', x, y, w, h, 7, text)
            else:
                i = put('PREVIEW', x, y, w, h, 0)
                custom[i] = lambda _c, k=key, o=o: self.area(k, o)
            note.append((i, kind, key, o))
        head = w2kdlg.Head((0, 0, name))
        head.style = 0x48
        p = Page('office', (head, ctrls), custom=custom)
        p.size = (W, H)
        p.set_size_request(W, H)
        p.set_halign(Gtk.Align.START); p.set_valign(Gtk.Align.START)
        for i, kind, key, o in note:
            self.join(p, name, i, kind, key, o)
        return p

    def join(self, p, name, i, kind, key, o):
        w = p.w[i]
        have = self.has(key)
        if kind in (CHECK, RADIO):
            if not have:
                if o.get('on') or o.get('val') is True:
                    w.set_active(True)
                w.set_sensitive(False)
        elif kind == EDIT and not have:
            w.set_text(o.get('shown', '')); w.set_sensitive(False)
        elif kind == SPIN:
            if have and 'turn' in o:                            # no plain number: the page's own method takes the steps
                p.w[o['arrows']].cb = getattr(self, o['turn'])
                w.connect('key-press-event', lambda _w, ev: {Gdk.KEY_Up: 1, Gdk.KEY_Down: -1}.get(ev.keyval) and (getattr(self, o['turn'])({Gdk.KEY_Up: 1, Gdk.KEY_Down: -1}[ev.keyval]) or True) or False)
                w.set_activates_default(True)
            elif have:
                p.updown(o['arrows'], i, o['lo'], o['hi'])
                w.set_max_length(max(2, len(str(o['hi']))))
                w.connect('changed', digits)
            else:
                w.set_text(o.get('shown', '4' if key == 'recent' else '')); w.set_sensitive(False); p.sensitive(o['arrows'], False)
        elif kind == COMBO:
            items = [tuple(x) for x in self.data['formats']] if o['items'] == 'formats' else list(o['items'])
            if have:
                now = self.old[key]
                if items and now not in [v for v, _ in items] and not isinstance(now, bool) and not o.get('edit'):
                    items.append((now, 'Custom' if isinstance(now, int) else str(now)))
                w._values = [v for v, _ in items]
                for _v, t in items:
                    w.append_text(t)
                if o.get('swatch'):
                    swatches(w)
            else:
                w.append_text(o.get('shown', items[0][1] if items else '')); w.set_active(0); w.set_sensitive(False)
        elif kind == BUTTON:
            if key:
                p.click(i, lambda k=key[1:]: self.do(k))
                if key in ('!calcnow', '!calcsheet', '!recheck', '!import') and not self.data.get('document'):
                    w.set_sensitive(False)
        if not key:
            return
        if kind == RADIO:
            if o.get('same') and key in self.w:                 # a heading in between begins a new group of the dialog
                w.join_group(self.w[key][0][1])
            self.w.setdefault(key, []).append((o['val'], w))
        else:
            self.w[key] = w
            if kind == SPIN:
                self.w[key + '.arrows'] = p.outer[o['arrows']]
        self.kind.setdefault(key, kind); self.info[key] = o; self.page_of[key] = name

    def has(self, key):
        """is there something real behind this control?"""
        if key[:1] == '!' or key in ('entries', 'placehead', 'compat'):
            return True
        if key == 'importfrom':
            return 'selection' in self.data
        if key in ('gray', 'blackwhite'):
            return 'quality' in self.old
        if key.endswith('_preview'):
            return True
        return bool(key) and key.partition('.')[0] in self.old

    # -- pictures
    def area(self, key, o):
        a = Gtk.DrawingArea()
        a.set_has_window(False)
        a.get_style_context().add_class('w2k-tahoma')
        a.connect('draw', self.draw_palette if key == 'palette' else lambda w, cr: self.draw_sample(w, cr, key.partition('_')[0], o['sample']))
        return a

    def draw_palette(self, _w, cr):
        for r, row in enumerate(pages.PALETTE):
            y = r * 18 + (10 if r > 4 else 0)
            for c, v in enumerate(row):
                fill(cr, c * 18, y, 12, 12, SHADOW)
                fill(cr, c * 18 + 1, y + 1, 10, 10, (v >> 16, v >> 8 & 255, v & 255))
        fill(cr, 0, 92, 146, 1, SHADOW); fill(cr, 0, 93, 146, 1, HILIGHT)

    def draw_sample(self, w, cr, k, text):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        edge(cr, 0, 0, W, H, 'sunken')
        if not self.ready and k + '_mark' not in self.w:
            return
        mark, color = self.value(k + '_mark'), self.value(k + '_color')
        if mark is None:
            return
        color = (0xFF0000 if k != 'line' else 0) if color in (-1, None) else color
        c = (color >> 16, color >> 8 & 255, color & 255)
        if k == 'line':
            for side in (0, 1):                                         # an even and an odd page
                x0 = 6 + side * (W // 2 - 2)
                for r in range(5):
                    fill(cr, x0 + 6, 6 + r * 5, W // 2 - 24, 1, SHADOW)
                at = {1: x0 + 2, 2: x0 + W // 2 - 15, 3: x0 + 2 if side == 0 else x0 + W // 2 - 15}.get(mark)
                if at:
                    fill(cr, at, 6, 1, 11, c)
            fill(cr, W // 2, 2, 1, H - 4, DKSHADOW)
            return
        lay = w.create_pango_layout(text)
        attrs = Pango.AttrList()
        a = {1: lambda: Pango.attr_weight_new(Pango.Weight.BOLD), 2: lambda: Pango.attr_style_new(Pango.Style.ITALIC),
             3: lambda: Pango.attr_strikethrough_new(True) if k == 'del' else Pango.attr_underline_new(Pango.Underline.SINGLE),
             4: lambda: Pango.attr_underline_new(Pango.Underline.DOUBLE)}.get(mark)
        if a:
            attrs.insert(a())
        lay.set_attributes(attrs)
        tw, th = lay.get_pixel_size()
        rgb(cr, c)
        cr.move_to((W - tw) // 2, (H - th) // 2)
        PangoCairo.show_layout(cr, lay)

    # -- values
    def fill_in(self):
        o, w = self.old, self.w
        for key in list(w):
            if self.has(key) and self.kind.get(key) in (CHECK, RADIO, EDIT, COMBO, SPIN):
                name, _, part = key.partition('.')
                if part == 'on':
                    v = bool(o[name])
                    if key == 'printwhat.on':
                        v = True
                elif part:
                    v = o[name][part]
                else:
                    v = {'gray': o.get('quality') == 1, 'blackwhite': o.get('quality') == 2}.get(key, o.get(key))
                self.show_value(key, v)
        if 'recent' in o and 'recent' in w:
            w['recent'].set_text(str(min(o['recent'], 9) or 4))
        if 'work' in w and 'work' in o:
            w['work'].set_text(shown_path(o['work']))
        if 'importfrom' in w:
            w['importfrom'].set_text(self.data.get('selection', ''))
        if 'address' in w:
            w['address'].get_buffer().set_text(o.get('address', ''))
        for a, b in (('recent.on', 'recent'), ('autorec', 'autorec_min'), ('moveenter', 'direction'), ('embed', 'embed_used')):
            if a in w and b in w and self.has(a) and self.has(b):
                def follow(*_, a=a, b=b):
                    on = w[a].get_active()
                    w[b].set_sensitive(on)
                    if b + '.arrows' in w:
                        w[b + '.arrows'].set_sensitive(on)
                w[a].connect('toggled', follow); follow()
        if 'gray' in w and self.has('gray'):                                # one or the other
            for a, b in (('gray', 'blackwhite'), ('blackwhite', 'gray')):
                w[a].connect('toggled', lambda c, b=b: w[b].set_active(False) if c.get_active() else None)
        for k in ('ins', 'del', 'fmt', 'line'):
            if k + '_preview' in w:
                for x in ('_mark', '_color'):
                    w[k + x].connect('changed', lambda *_, k=k: w[k + '_preview'].queue_draw())
        if 'compat' in w:
            self.checks(w['compat'])
        if 'places' in w:
            self.places(w['places'])
        if 'lists' in w:
            self.custom_lists()

    def show_value(self, key, v):
        kind, w = self.kind[key], self.w[key]
        if kind == CHECK:
            w.set_active(bool(v))
        elif kind == RADIO:
            for val, b in w:
                if val == v:
                    b.set_active(True)
        elif kind == COMBO and self.info[key].get('edit'):
            w.get_child().set_text(v or '')
        elif kind == COMBO:
            w.set_active(w._values.index(v) if v in w._values else -1)
        elif isinstance(v, float):
            w.set_text(('%f' % v).rstrip('0').rstrip('.') or '0')
        elif key != 'work':
            w.set_text('' if v is None else str(v))

    def value(self, key):
        kind, w = self.kind.get(key), self.w.get(key)
        if w is None:
            return None
        if kind == CHECK:
            return w.get_active()
        if kind == RADIO:
            return next((val for val, b in w if b.get_active()), None)
        if kind == COMBO and self.info[key].get('edit'):
            return w.get_child().get_text()
        if kind == COMBO:
            i = w.get_active()
            return w._values[i] if hasattr(w, '_values') and i >= 0 else None
        if isinstance(w, Gtk.TextView):
            b = w.get_buffer()
            return b.get_text(b.get_start_iter(), b.get_end_iter(), False)
        return w.get_text()

    def collect(self):
        """what the window says now, in Office's terms"""
        out = {}
        for key, kind in self.kind.items():
            name, _, part = key.partition('.')
            if kind not in (CHECK, RADIO, EDIT, COMBO, SPIN) or part == 'on' or not self.has(key) or key in ('gray', 'blackwhite', 'importfrom'):
                continue
            v = self.value(key)
            if part:
                out.setdefault(name, {})[part] = v
            else:
                out[key] = v
        if 'recent' in out:
            out['recent'] = out['recent'] if self.value('recent.on') else '0'
        if 'gray' in self.w and self.has('gray'):
            out['quality'] = 1 if self.value('gray') else 2 if self.value('blackwhite') else 0
        if 'address' in self.w:
            out['address'] = self.value('address')
        if 'compat' in self.w:
            for r in self.w['compat'].get_model():
                out[r[2]] = r[0]
        if 'places' in self.w:
            out['places'] = [list(r[2]) for r in self.w['places'].get_model()]
        if 'lists' in self.w:
            out['lists'] = list(self.lists)
        return out

    def wrong(self, key, text):
        self.tabs.choose(self.page_of[key])
        self.w[key].grab_focus()
        title = {'word': 'Microsoft Word', 'excel': 'Microsoft Excel', 'powerpoint': 'Microsoft PowerPoint'}[self.app]
        message(self, text, Gtk.MessageType.WARNING, title)
        self.w[key].grab_focus()
        return False

    def number(self, key, new):
        """checks a typed number and turns it into one"""
        o, t = self.info[key], new[key].strip()
        if self.kind[key] == SPIN:
            lo, hi = o['lo'], o['hi']
            if key == 'recent' and t == '0' and not self.value('recent.on'):
                new[key] = 0
                return True
        else:
            lo, hi = o['num']
        try:
            v = type(lo)(t)
        except ValueError:
            v = None
        if v is None or not lo <= v <= hi:
            return self.wrong(key, 'The number must be between %s and %s.' % (lo, hi) if isinstance(lo, int) else 'This is not a valid number.')
        new[key] = v
        return True

    def on_ok(self):
        self.set_focus(None)
        now = self.collect()
        new = {k: v for k, v in now.items() if v != self.shown.get(k)}
        for key in new:
            if (self.kind.get(key) == SPIN or 'num' in self.info.get(key, {})) and not self.number(key, new):
                return
        if 'work' in new:
            p = real_path(new['work'].strip())
            if not os.path.isdir(p):
                self.wrong('work', 'The folder \'%s\' does not exist.' % new['work'].strip())
                return
            new['work'] = GLib.filename_to_uri(os.path.realpath(p))
        if new:
            say({'set': new})
        self.destroy()

    def do(self, what):
        if hasattr(self, 'press_' + what):
            getattr(self, 'press_' + what)()
        else:
            say({'do': what})

    # -- Compatibility
    def checks(self, tv):
        m = Gtk.ListStore(bool, str, str)
        for key, t in pages.COMPAT:
            if key in self.old:
                m.append([bool(self.old[key]), t, key])
        for c in tv.get_columns():
            tv.remove_column(c)
        from checklist import Box
        col, r, t = Gtk.TreeViewColumn(), Box(False), Gtk.CellRendererText(ypad=0)
        r.set_fixed_size(16, 14)
        col.pack_start(r, False); col.pack_start(t, True)
        col.add_attribute(r, 'active', 0); col.add_attribute(t, 'text', 1)
        tv.append_column(col)
        tv.set_model(m)
        tv.set_sensitive(len(m) > 0)
        rows(tv, 14)

        def flip(path):
            m[path][0] = not m[path][0]
        r.set_activatable(True)
        r.connect('toggled', lambda _r, path: flip(path))

        def space(_w, ev):
            path = tv.get_cursor()[0]
            if ev.keyval == Gdk.KEY_space and path:
                flip(path)
                return True
            return False
        tv.connect('key-press-event', space)
        if len(m):
            tv.set_cursor(Gtk.TreePath(0))

    # -- File Locations
    def places(self, tv):
        m = Gtk.ListStore(str, str, object)
        for n, prop, url in self.old.get('places', ()):
            m.append([n, shorter(shown_path(url), 180) if url else '', (n, prop, url)])
        for c in tv.get_columns():
            tv.remove_column(c)
        for i, w in ((0, 189), (1, -1)):
            r = Gtk.CellRendererText()
            c = Gtk.TreeViewColumn('', r, text=i)
            if w > 0:
                c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(w)
            tv.append_column(c)
        rows(tv, 13)
        tv.set_model(m)
        tv.get_selection().connect('changed', lambda sel: self.w['!modify'].set_sensitive(self.movable(sel)))
        if len(m):
            tv.set_cursor(Gtk.TreePath(0))
        tv.connect('row-activated', lambda *_: self.press_modify())

    @staticmethod
    def movable(sel):
        m, it = sel.get_selected()
        return it is not None and m[it][2][1] != 'UserConfig_writable'      # Office's own settings lie there

    def press_modify(self):
        m, it = self.w['places'].get_selection().get_selected()
        if not self.movable(self.w['places'].get_selection()):
            return
        n, prop, url = m[it][2]
        d = Gtk.FileChooserDialog(title='Modify Location', transient_for=self, modal=True, action=Gtk.FileChooserAction.SELECT_FOLDER)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.ACCEPT)
        old = GLib.filename_from_uri(url)[0] if url.startswith('file:') else ''
        while old and not os.path.isdir(old):
            old = os.path.dirname(old)
        d.set_current_folder(old or os.path.expanduser('~'))
        if d.run() == Gtk.ResponseType.ACCEPT and d.get_filename():
            new = GLib.filename_to_uri(d.get_filename())
            m[it][1], m[it][2] = shorter(shown_path(new), 180), (n, prop, new)
        d.destroy()

    # -- Custom Lists
    def custom_lists(self):
        self.lists = list(self.old.get('lists', ()))
        tv = self.w['lists']
        self.fixed = 4                                          # days and months, short and long: Excel's own, they stay
        self.w['entries'].set_wrap_mode(Gtk.WrapMode.NONE)
        tv.get_selection().connect('changed', self.list_chosen)
        rows(tv, 13)
        self.show_lists(0)

    def show_lists(self, at):
        m = self.w['lists'].get_model()
        m.clear()
        for t in [NEW] + [x.replace(',', ', ') for x in self.lists]:
            m.append([None, t, None])
        self.w['lists'].set_cursor(Gtk.TreePath(at))
        self.w['lists'].scroll_to_cell(Gtk.TreePath(at))

    def list_at(self):
        path = self.w['lists'].get_cursor()[0]
        return path.get_indices()[0] if path else 0

    def list_chosen(self, sel):
        m, it = sel.get_selected()
        if it is None:
            return
        i = m.get_path(it).get_indices()[0]
        own = i > self.fixed
        self.w['!delete'].set_sensitive(own)
        self.w['!add'].set_sensitive(i == 0 or own)
        self.w['entries'].set_editable(i == 0 or own)
        self.w['entries'].get_buffer().set_text('' if i == 0 else '\n'.join(self.lists[i - 1].split(',')))

    def press_add(self):
        t = [x.strip().replace(',', ' ') for x in self.value('entries').splitlines() if x.strip()]
        if not t:
            return
        i = self.list_at()
        if i > self.fixed:
            self.lists[i - 1] = ','.join(t)
        else:
            self.lists.append(','.join(t))
            i = len(self.lists)
        self.show_lists(i)

    def press_delete(self):
        i = self.list_at()
        if i <= self.fixed:
            return
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING, text='List will be permanently deleted.')
        d.set_title('Microsoft Excel')
        d.add_button('Cancel', Gtk.ResponseType.CANCEL); d.add_button('OK', Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            del self.lists[i - 1]
            self.show_lists(min(i, len(self.lists)))
        d.destroy()

    def press_import(self):
        say({'cells': self.value('importfrom')})

    def cells(self, got):
        got = [x.strip().replace(',', ' ') for x in got or () if x.strip()]
        if not got:
            self.wrong('importfrom', 'Reference is not valid.')
            return
        self.lists.append(','.join(got))
        self.show_lists(len(self.lists))


def digits(e):
    t = e.get_text()
    if t and not t.isdigit():
        e.set_text(''.join(c for c in t if c.isdigit()))
        e.error_bell()


def swatch(v, name=''):
    """a coloured field and the gap to its name"""
    if name == 'Auto':                                          # the colour of the text; "By author" shows two colours
        v = 0
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 21, 13)
    cr = cairo.Context(s)
    fill(cr, 0, 0, 17, 13, (0, 0, 0))
    for x, w, c in ((1, 15, v),) if v >= 0 else ((1, 15, 0xFF0000), (8, 8, 0x0000FF)):
        fill(cr, x, 1, w, 11, (c >> 16, c >> 8 & 255, c & 255))
    return Gdk.pixbuf_get_from_surface(s, 0, 0, 21, 13)


def swatches(cb):
    """the colour stands before its name, in the field and in the list"""
    r = Gtk.CellRendererPixbuf()
    cb.pack_start(r, False)
    cb.reorder(r, 0)
    cb.set_cell_data_func(r, lambda _c, r, m, it: r.set_property('pixbuf', swatch(cb._values[m.get_path(it).get_indices()[0]], m[it][0])))

    def field(*_):
        i = cb.get_active()
        cb.get_child().set_icon_from_pixbuf(Gtk.EntryIconPosition.PRIMARY, swatch(cb._values[i], cb.get_active_text()) if i >= 0 else None)
        cb.get_child().set_icon_activatable(Gtk.EntryIconPosition.PRIMARY, False)
    cb.connect('changed', field)


_rest = [b'']                                   # what Office has sent and nobody has read yet


def read_line():
    """the next line of Office, waiting for it; None when Office has gone"""
    while b'\n' not in _rest[0]:
        more = os.read(0, 1 << 16)
        if not more:
            return None
        _rest[0] += more
    line, _rest[0] = _rest[0].split(b'\n', 1)
    return line


def run(make):
    """draws make(data) and listens to Office, which sends its lines on standard input"""
    prov = Gtk.CssProvider()
    prov.load_from_data(cpl.CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    prov = Gtk.CssProvider()
    prov.load_from_data(b'treeview.w2k-office { -GtkTreeView-vertical-separator: 0; -GtkTreeView-expander-size: 8; -GtkTreeView-horizontal-separator: 0; }')
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 5)
    data = json.loads(read_line() or sys.exit(1))
    win = make(data, int(sys.argv[1]) if len(sys.argv) > 1 else 0, '--keys' in sys.argv)
    # The box is gone: the program ends, even if a menu or a question of the box still waits in a loop of its own.  Office is locked as long as it runs.
    win.connect_after('destroy', lambda *_: (sys.stdout.flush(), os._exit(0)))
    win.show_all()

    def told(_fd, _cond):
        more = os.read(0, 1 << 16)
        if not more:                                            # Office has gone
            win.destroy()
            return False
        _rest[0] += more
        lines()
        return True

    def lines():
        """every line that is there: two answers may come at once"""
        while b'\n' in _rest[0]:
            line = read_line()                                  # taken off first: an answer may open a box with a loop of its own
            if line.strip():
                answer(json.loads(line))
        return False

    def answer(m):
        if m.get('show'):
            Gdk.beep()
            top = next((w for w in Gtk.Window.list_toplevels() if w.is_active()), None)
            if win.get_window() is not None and top is None:
                win.present_with_time(GdkX11.x11_get_server_time(win.get_window()))
        elif 'cells' in m:
            win.cells(m['cells'])
        elif hasattr(win, 'told'):                              # boxes.py
            win.told(m)
    os.set_blocking(0, True)
    GLib.idle_add(lines)
    GLib.io_add_watch(0, GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP, told)
    Gtk.main()


def main():
    GLib.set_prgname('paneless-office-options')
    run(Options)


if __name__ == '__main__':
    main()
