#!/usr/bin/python3 -I
"""Tools > Customize of Word 2000, Excel 2000 and PowerPoint 2000.  Started by Office (pythonpath/paneless_customize.py), which does everything
that is asked for here; see there.

  customize.py [XID [--keys]]     a line of JSON on standard input: {"app": "word", "toolbars": [...], "categories": [...], "options": {...}}

Measured on real windows of Word 2000 and Excel 2000 (qa/round21/customize/refs): 372x337 outside in every program.  Places are written as
in those pictures, from the corner of the window; inner() turns them into places of the page.
"""
import json
import os
import select
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
from window import (Frame, Tabs, Heading, Page, Px, OPEN, say, width, w2kdlg, Gtk, Gdk, GdkX11, GLib, GdkPixbuf, PangoCairo, cairo, cpl,  # noqa: E402
                    fill, edge, rgb, message, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW)
from cplbase import SELBG, SELTEXT, TEXT, GRAY  # noqa: E402
import paneless_menu  # noqa: E402
from descriptions import DESCRIPTIONS, WHATS  # noqa: E402

TITLE = {'word': 'Microsoft Word', 'excel': 'Microsoft Excel', 'powerpoint': 'Microsoft PowerPoint'}
W, H = 366, 312                                 # inside the frame
EDGE, CAPTION = 3, 22                           # what the frame takes at the left and at the top
ANIMATIONS = (('none', '(None)'), ('random', 'Random'), ('unfold', 'Unfold'), ('slide', 'Slide'))


class Office:
    """asks Office and waits for the answer; what Office says by itself goes to told()"""
    def __init__(self):
        self.told, self.n, self.rest, self.lines = lambda m: None, 0, b'', []

    def read(self, wait=True):
        """False: Office has gone"""
        if not wait and not select.select([0], [], [], 0)[0]:       # an ask() of the same round has read it already
            return True
        got = os.read(0, 1 << 20)
        if not got:
            return False
        *whole, self.rest = (self.rest + got).split(b'\n')
        self.lines += [json.loads(x) for x in whole if x.strip()]
        return True

    def ask(self, what, **args):
        self.n += 1
        say(dict(args, ask=self.n, what=what))
        while True:
            for i, m in enumerate(self.lines):
                if m.get('reply') == self.n:
                    del self.lines[i]
                    if self.lines:
                        GLib.idle_add(self.pump)
                    return m['is']
            if not self.read():
                os._exit(0)

    def pump(self):
        while self.lines:
            self.told(self.lines.pop(0))
        return False


office = Office()


def inner(x, y):
    return x - 13, y - 53


def underlined(widget, text):
    """a layout with the letter behind & underlined, and that letter"""
    lay = widget.create_pango_layout(w2kdlg.plain(text))
    i = text.replace('&&', '\0').find('&')
    if i >= 0:
        from gi.repository import Pango
        a = Pango.AttrList()
        u = Pango.attr_underline_new(Pango.Underline.SINGLE)
        plain = text.replace('&&', '\0').replace('&', '')
        u.start_index, u.end_index = len(plain[:i].encode()), len(plain[:i + 1].encode())
        a.insert(u)
        lay.set_attributes(a)
    return lay


class PageTabs(Tabs):
    """Office's tabs of this window: 19 px high, 15 px wider than their names, with underlined letters"""
    H = 19
    DROP = 1

    def __init__(self, names, book, changed):
        self.letters = {w2kdlg.plain(n): n for n in names}
        super().__init__([[w2kdlg.plain(n) for n in names]], book, changed)

    def create_pango_layout(self, text):
        if text in self.letters and not getattr(self, '_in', False):
            self._in = True
            try:
                return underlined(self, self.letters[text])
            finally:
                self._in = False
        return super().create_pango_layout(text)

    def places(self):
        x = 2
        for n in self.rows[0]:
            w = self.create_pango_layout(n).get_pixel_size()[0] + 15
            yield n, x, 2, w
            x += w

    def letter(self, key):
        for n, t in self.letters.items():
            if t[t.index('&') + 1].lower() == key:
                self.choose(n)
                return True
        return False


def explain(widget, name):
    """the text for the "?" of the title bar"""
    if w2kdlg.paneless_helpbtn:
        w2kdlg.paneless_helpbtn.set_help(widget, WHATS[name])


class Sheet:
    """collects the controls of a page or a window; every add_...() gives the number of the control"""
    def __init__(self, shift=lambda x, y: (x - EDGE, y - CAPTION)):
        self.ctrls, self.custom, self.n, self.shift = [], {}, 1000, shift

    def add(self, cls, x, y, w, h, text='', style=0, ex=0):
        self.n += 1
        x, y = self.shift(x, y)
        c = Px(cls, self.n, x, y, w, h, OPEN | style, ex, '')
        c.text = text
        self.ctrls.append(c)
        return self.n

    def label(self, x, y, text, w=0):
        return self.add('STATIC', x, y, w or width(text) + 4, 14, text, 0x20000)

    def button(self, x, y, w, h, text):
        return self.add('BUTTON', x, y, w, h, text, 0x10000)

    def check(self, x, y, text):
        return self.add('BUTTON', x, y, width(text) + 20, 16, text, 0x10003)

    def edit(self, x, y, w, h):
        return self.add('EDIT', x, y, w, h, '', 0x810080, 0x200)

    def combo(self, x, y, w):
        return self.add('COMBOBOX', x, y, w, 21, '', 0x210003)

    def own(self, x, y, w, h, make):
        i = self.add('PREVIEW', x, y, w, h)
        self.custom[i] = lambda _c: make()
        return i

    def heading(self, x, y, text, right):
        i = self.add('STATIC', x, y, right - x, 14, '', 0x20000)
        self.custom[i] = lambda _c: Heading(w2kdlg.plain(text))
        return i

    def group(self, x, y, w, h, text):
        return self.add('BUTTON', x, y, w, h, text, 7)

    def page(self, w, h):
        head = w2kdlg.Head((0, 0, ''))
        head.style = 0x48
        p = Page('office', (head, self.ctrls), custom=self.custom)
        p.size = (w, h)
        p.set_size_request(w, h)
        p.set_halign(Gtk.Align.START); p.set_valign(Gtk.Align.START)
        said = None
        for c in self.ctrls:
            text = w2kdlg.plain(c.text) if c.text else None
            said = text or said
            if said in WHATS and c.id in p.w:
                explain(p.w[c.id], said)
        return p


class Lines(Gtk.DrawingArea):
    """A list box: lines of one height, drawn here.  face: Office's list of commands, grey with pictures and a frame round the chosen line.
    rows: dicts with 'l' (words), 'p' (file of the picture), 'm' (a menu: arrow at the right) and, for check boxes, 'on'."""
    def __init__(self, height, face=False, checks=False):
        super().__init__()
        self.row, self.face, self.checks = height, face, checks
        self.rows, self.at, self.typed, self.offset = [], None, ('', 0), 0
        self.chosen = self.ticked = self.opened = self.pulled = lambda *_: None
        self.press_at, self.cache = None, {}
        self.set_can_focus(True)
        self.get_style_context().add_class('w2k-tahoma')
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK
                        | Gdk.EventMask.FOCUS_CHANGE_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', self.release)
        self.connect('motion-notify-event', self.motion)
        self.connect('key-press-event', self.key)
        for s in ('focus-in-event', 'focus-out-event'):
            self.connect(s, lambda *_: self.queue_draw())

    def boxed(self):
        """in its sunken frame, with the scroll bar"""
        f = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        f.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS if self.face else Gtk.PolicyType.AUTOMATIC)
        f.set_overlay_scrolling(False)
        f.add(self)
        self.scroll = f
        return f

    def fill(self, rows, at=None):
        self.rows, self.at = rows, at
        self.set_size_request(-1, max(1, len(rows) * self.row))
        self.queue_draw()
        if at is not None:
            GLib.idle_add(lambda: self.reveal() and False)
        else:
            self.scroll.get_vadjustment().set_value(0)
        self.chosen()

    def now(self):
        return self.rows[self.at] if self.at is not None and self.at < len(self.rows) else None

    def select(self, i, tell=True):
        if not self.rows:
            return
        self.at = max(0, min(i, len(self.rows) - 1))
        self.reveal()
        self.queue_draw()
        if tell:
            self.chosen()

    def reveal(self):
        a = self.scroll.get_vadjustment()
        y = (self.at or 0) * self.row
        if y < a.get_value():
            a.set_value(y)
        elif y + self.row > a.get_value() + a.get_page_size():
            a.set_value(y + self.row - a.get_page_size())

    def picture(self, path):
        if path not in self.cache:
            k = self.get_scale_factor()
            try:
                p = GdkPixbuf.Pixbuf.new_from_file(path)
                if (p.get_width(), p.get_height()) != (16 * k, 16 * k):
                    p = p.scale_simple(16 * k, 16 * k, GdkPixbuf.InterpType.NEAREST)
                self.cache[path] = Gdk.cairo_surface_create_from_pixbuf(p, k, None)
            except GLib.Error:
                self.cache[path] = None
        return self.cache[path]

    def draw(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        width_, on = self.get_allocated_width(), self.is_sensitive()
        fill(cr, 0, 0, width_, self.get_allocated_height(), FACE if self.face or not on else WINDOW)
        got, clip = Gdk.cairo_get_clip_rectangle(cr)
        first = clip.y // self.row if got else 0
        last = (clip.y + clip.height) // self.row + 1 if got else len(self.rows)
        for i in range(max(0, first), min(last, len(self.rows))):
            r, y, sel = self.rows[i], i * self.row, i == self.at
            lay = self.create_pango_layout(r['l'])
            tw = lay.get_pixel_size()[0]
            if self.face:
                if sel:
                    fill(cr, 0, y, width_, self.row, SELBG)
                    if self.has_focus():
                        self.dots(cr, 2, y + 2, width_ - 4, self.row - 4)
                s = self.picture(r['p']) if r.get('p') else None
                if s is not None:
                    cr.set_source_surface(s, 3, y + 3)
                    cr.paint()
                x, ty = 22, y + (self.row - 13) // 2
                if r.get('m'):
                    rgb(cr, SELTEXT if sel else TEXT)
                    for k in range(4):
                        cr.rectangle(width_ - 12 + k, y + 7 + k, 1, 7 - 2 * k)
                    cr.fill()
            else:
                x, ty = 2, y + (self.row - 13) // 2
                if self.checks:
                    self.box(cr, 1, y, r['on'], on)
                    x = 17
                if sel:
                    a = x - 1 if self.checks else 0
                    b = width_ - a
                    fill(cr, a, y, b, self.row, SELBG)
                    if self.has_focus():
                        self.dots(cr, a, y, b, self.row)
            rgb(cr, SELTEXT if sel else TEXT if on else GRAY)
            cr.move_to(x, ty)
            PangoCairo.show_layout(cr, lay)
        return False

    @staticmethod
    def box(cr, x, y, ticked, on):
        """a check box of 13 px, as Windows draws it"""
        fill(cr, x, y, 13, 13, HILIGHT)
        fill(cr, x, y, 12, 12, SHADOW)
        fill(cr, x + 1, y + 1, 11, 11, FACE)
        fill(cr, x + 1, y + 1, 10, 10, DKSHADOW)
        fill(cr, x + 2, y + 2, 9, 9, WINDOW)
        if ticked:
            for i, (dy, n) in enumerate(((2, 3), (3, 3), (4, 3), (3, 3), (2, 3), (1, 3), (0, 3))):
                fill(cr, x + 3 + i, y + 3 + dy, 1, n, TEXT if on else SHADOW)

    @staticmethod
    def dots(cr, x, y, w, h):
        rgb(cr, [255 - v for v in SELBG])
        for px, py in [(i, j) for i in range(w) for j in (0, h - 1)] + [(i, j) for j in range(1, h - 1) for i in (0, w - 1)]:
            if (px + py) % 2:
                cr.rectangle(x + px, y + py, 1, 1)
        cr.fill()

    def press(self, _w, ev):
        self.grab_focus()
        i = int(ev.y // self.row)
        if not 0 <= i < len(self.rows) or ev.button != 1:
            return True
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            self.press_at = None
            if not (self.checks and ev.x < 15):
                self.opened()
            return True
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        self.select(i)
        if self.checks and ev.x < 15:
            self.ticked()
        self.press_at = (ev.x_root, ev.y_root)
        return True

    def motion(self, _w, ev):
        if self.press_at and (abs(ev.x_root - self.press_at[0]) > 4 or abs(ev.y_root - self.press_at[1]) > 4 or self.press_at == 'pulling'):
            self.press_at = (-999, -999)
            self.pulled('over', ev)
        return True

    def release(self, _w, ev):
        if self.press_at == (-999, -999):
            self.pulled('drop', ev)
        self.press_at = None
        return True

    def key(self, _w, ev):
        page = max(1, int(self.scroll.get_vadjustment().get_page_size()) // self.row - 1)
        at = self.at if self.at is not None else -1
        to = {Gdk.KEY_Up: at - 1, Gdk.KEY_Down: at + 1, Gdk.KEY_Home: 0, Gdk.KEY_End: len(self.rows) - 1, Gdk.KEY_Page_Up: at - page,
              Gdk.KEY_Page_Down: at + page}.get(ev.keyval)
        if to is not None:
            self.select(to)
            return True
        if ev.keyval == Gdk.KEY_space and self.checks:
            self.ticked()
            return True
        c = Gdk.keyval_to_unicode(ev.keyval)
        if c > 32 and not ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            c = chr(c).lower()
            before, when = self.typed
            t = before + c if ev.time - when < 900 else c
            self.typed = (t, ev.time)
            n = len(self.rows)
            same = len(set(t)) == 1
            for k in range(n):
                i = (at + k + (1 if same else 0)) % n
                if self.rows[i]['l'].lower().startswith(t[0] if same else t):
                    self.select(i)
                    break
            return True
        return False


class Small(Gtk.Window):
    """a window over the Customize window; run() waits until it is closed"""
    def __init__(self, parent, title, w, h):
        super().__init__(title=title, transient_for=parent, modal=True, resizable=False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        self.get_style_context().add_class('w2k-tahoma')
        self.app, self.sheet, self.size, self.result = parent.app, Sheet(), (w - 2 * EDGE, h - CAPTION - EDGE), None
        if w2kdlg.paneless_helpbtn:
            w2kdlg.paneless_helpbtn.enable(self)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.connect('key-press-event', self.keyed)
        self.connect('map', lambda w: w.set_mnemonics_visible(True))
        self.connect('notify::mnemonics-visible', lambda w, _p: None if w.get_mnemonics_visible() else w.set_mnemonics_visible(True))
        self.loop = GLib.MainLoop()
        self.connect('destroy', lambda *_: self.loop.quit())

    def keyed(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    def build(self, default=None):
        self.p = self.sheet.page(*self.size)
        self.add(self.p)
        if default:
            self.p.w[default].grab_default()
        return self.p

    def wait(self):
        self.show_all()
        self.loop.run()
        return self.result

    def finish(self, result):
        self.result = result
        self.destroy()


class NameBox(Small):
    """New Toolbar, Rename Toolbar"""
    def __init__(self, parent, title, name, others, new):
        word = new and parent.app == 'word'
        super().__init__(parent, title, 268 if word else 270, 147 if word else 108)
        s, self.others = self.sheet, [o.lower() for o in others]
        s.label(11, 29, '&Toolbar name:')
        self.name = s.edit(11, 45, 246, 21)
        if word:
            s.label(11, 71, '&Make toolbar available to:')
            where = s.combo(11, 87, 246)
        ok = s.button(100 if word else 102, 115 if word else 77, 75, 23, 'OK')
        cancel = s.button(183, 115 if word else 77, 75, 23, 'Cancel')
        p = self.build(ok)
        if word:
            p.combo(where, ['Normal.dot'], 0)
        p.click(ok, self.on_ok); p.click(cancel, self.destroy)
        p.w[self.name].set_text(name)
        p.w[self.name].set_activates_default(True)
        p.w[self.name].set_max_length(50)
        p.w[self.name].grab_focus()

    def on_ok(self):
        t = self.p.w[self.name].get_text().strip()
        if not t:
            message(self, 'The toolbar name cannot be blank. Type a name.', Gtk.MessageType.WARNING, TITLE[self.app])
        elif t.lower() in self.others:
            message(self, 'A toolbar named \'%s\' already exists. Type a different name.' % t, Gtk.MessageType.WARNING, TITLE[self.app])
        else:
            self.finish(t)
            return
        self.p.w[self.name].grab_focus()


class ResetBox(Small):
    """Word asks where; what is kept is kept in Normal.dot"""
    def __init__(self, parent, name):
        super().__init__(parent, 'Reset Toolbar', 241, 110)
        s = self.sheet
        t = s.add('STATIC', 11, 30, 220, 27, "Reset changes made to '%s' toolbar for:" % name.replace('&', '&&'), 0x20000)
        where = s.combo(11, 59 if width("Reset changes made to '%s' toolbar for:" % name) > 216 else 47, 220)
        ok = s.button(71, 80, 75, 23, 'OK')
        cancel = s.button(155, 80, 75, 23, 'Cancel')
        p = self.build(ok)
        p.w[t].set_max_width_chars(1)
        p.combo(where, ['Normal.dot'], 0)
        p.click(ok, lambda: self.finish(True)); p.click(cancel, self.destroy)


def question(parent, text, kind=Gtk.MessageType.WARNING):
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=kind, text=text)
    d.set_title(TITLE[parent.app])
    d.add_button('Cancel', Gtk.ResponseType.CANCEL); d.add_button('OK', Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.OK


# -- keys: GDK's names -> com.sun.star.awt.Key and what Word writes
KEYS = {'Return': (1280, 'Return'), 'KP_Enter': (1280, 'Return'), 'Tab': (1282, 'Tab'), 'ISO_Left_Tab': (1282, 'Tab'), 'BackSpace': (1283, 'Backspace'),
        'space': (1284, 'Space'), 'Insert': (1285, 'Insert'), 'KP_Insert': (1285, 'Insert'), 'Delete': (1286, 'Del'), 'KP_Delete': (1286, 'Del'),
        'Escape': (1281, 'Esc'),
        'Down': (1024, 'Down'), 'Up': (1025, 'Up'), 'Left': (1026, 'Left'), 'Right': (1027, 'Right'), 'Home': (1028, 'Home'), 'End': (1029, 'End'),
        'Prior': (1030, 'Page Up'), 'Page_Up': (1030, 'Page Up'), 'Next': (1031, 'Page Down'), 'Page_Down': (1031, 'Page Down'),
        'KP_Add': (1287, 'Num +'), 'KP_Subtract': (1288, 'Num -'), 'KP_Multiply': (1289, 'Num *'), 'KP_Divide': (1290, 'Num /'),
        'period': (1291, '.'), 'comma': (1292, ','), 'less': (1293, '<'), 'greater': (1294, '>'), 'equal': (1295, '='), 'asciitilde': (1310, '~'),
        'grave': (1311, '`'), 'bracketleft': (1315, '['), 'bracketright': (1316, ']'), 'semicolon': (1317, ';'), 'apostrophe': (1318, "'"),
        'minus': (1288, '-'), 'plus': (1287, '+'), 'slash': (1290, '/'), 'asterisk': (1289, '*')}
for _i in range(26):
    KEYS[chr(97 + _i)] = KEYS[chr(65 + _i)] = (512 + _i, chr(65 + _i))
for _i in range(10):
    KEYS[str(_i)] = KEYS['KP_%d' % _i] = (256 + _i, str(_i))
for _i in range(26):
    KEYS['F%d' % (_i + 1)] = (768 + _i, 'F%d' % (_i + 1))
CODES = {}
for _k, (_c, _t) in KEYS.items():
    CODES.setdefault(_c, _t)
CODES.update({1296: 'Open', 1297: 'Cut', 1298: 'Copy', 1299: 'Paste', 1300: 'Undo', 1301: 'Repeat', 1302: 'Find', 1303: 'Properties'})
SHIFT, CTRL, ALT = 1, 2, 4


def key_name(key):
    code, mods = key
    return ('Alt+' if mods & ALT else '') + ('Ctrl+' if mods & CTRL else '') + ('Shift+' if mods & SHIFT else '') + CODES.get(code, 'Key %d' % code)


class Keyboard(Small):
    """Customize Keyboard: Word's window behind Keyboard..."""
    def __init__(self, parent):
        super().__init__(parent, 'Customize Keyboard', 382, 244)
        s, self.data = self.sheet, parent.data
        s.label(15, 36, '&Categories:')
        self.cats = Lines(13)
        s.own(15, 52, 102, 76, self.cats.boxed)
        s.label(125, 36, 'C&ommands:')
        self.cmds = Lines(13)
        s.own(125, 52, 139, 76, self.cmds.boxed)
        s.label(15, 131, 'Press &new shortcut key:')
        self.new = s.edit(15, 144, 134, 19)
        s.label(158, 131, 'C&urrent keys:')
        self.keys = Lines(13)
        s.own(158, 144, 106, 42, self.keys.boxed)
        self.used = s.label(15, 167, 'Currently assigned to:')
        self.user = s.label(15, 178, '[unassigned]', 138)
        s.group(15, 192, 249, 41, 'Description')
        self.about = s.add('STATIC', 23, 205, 234, 27, '', 0x20080)
        close = s.button(291, 48, 75, 22, 'Close')
        self.b_assign = s.button(291, 91, 75, 22, '&Assign')
        self.b_remove = s.button(291, 116, 75, 22, '&Remove')
        self.b_reset = s.button(291, 141, 75, 22, 'Re&set All...')
        s.label(273, 197, 'Sa&ve changes in:')
        where = s.combo(273, 212, 98)
        p = self.build(close)
        p.combo(where, ['Normal.dot'], 0)
        for a, b in (('Categories:', self.cats), ('Commands:', self.cmds), ('Current keys:', self.keys)):
            for w in p.get_children():
                if isinstance(w, Gtk.Label) and w.get_text() == a:
                    w.set_mnemonic_widget(b)
        p.click(close, self.destroy)
        p.click(self.b_assign, self.assign); p.click(self.b_remove, self.remove_key); p.click(self.b_reset, self.reset)
        p.w[self.about].set_line_wrap(True)
        self.key = None
        e = p.w[self.new]
        e.set_editable(False)
        e.connect('key-press-event', self.typed)
        self.cats.chosen, self.cmds.chosen, self.keys.chosen = self.category, self.command, self.buttons
        self.buttons()
        self.cats.fill([{'l': c} for c in self.data['categories'] if c not in ('Built-in Menus', 'New Menu')], 0)
        self.cats.grab_focus()

    def category(self):
        rows = office.ask('commands', category=self.cats.now()['l'])
        cat = self.cats.now()['l']
        out = []
        for r in rows:
            if r['m']:
                continue
            out.append(dict(r, l=r['l'] if cat in ('All Commands', 'Macros', 'Fonts', 'AutoText', 'Styles') else word_name(cat, r['l']), full=r['l']))
        self.cmds.fill(sorted(out, key=lambda r: r['l'].lower()), 0 if out else None)

    def command(self):
        r = self.cmds.now()
        self.show_keys(office.ask('keys', command=r['c']) if r else [])
        self.p.w[self.about].set_text(describe(r) if r else '')

    def show_keys(self, keys):
        self.keys.fill([{'l': key_name(k), 'k': k} for k in sorted(keys)])
        self.buttons()

    def buttons(self):
        p = self.p
        p.sensitive(self.b_remove, self.keys.now() is not None)
        p.sensitive(self.b_assign, self.key is not None and self.cmds.now() is not None)
        for i in (self.used, self.user):
            p.w[i].set_visible(self.key is not None)
            p.w[i].set_no_show_all(True)

    def typed(self, e, ev):
        name = Gdk.keyval_name(ev.keyval)
        mods = (SHIFT if ev.state & Gdk.ModifierType.SHIFT_MASK else 0) | (CTRL if ev.state & Gdk.ModifierType.CONTROL_MASK else 0) \
            | (ALT if ev.state & Gdk.ModifierType.MOD1_MASK else 0)
        if name in ('Tab', 'ISO_Left_Tab') and not mods & (CTRL | ALT) or name in ('Escape', 'Return') and not mods and not self.key:
            return False
        if name == 'BackSpace' and not mods:
            self.key = None
            e.set_text('')
            self.buttons()
            return True
        if mods & SHIFT:                                                # the key itself, not what Shift makes of it (Ctrl+Shift+5, not Ctrl+%)
            ok, plain, *_ = Gdk.Keymap.get_default().translate_keyboard_state(ev.hardware_keycode, Gdk.ModifierType(0), ev.group)
            name = Gdk.keyval_name(plain) if ok and Gdk.keyval_name(plain) in KEYS else name
        if name not in KEYS:
            return True
        code = KEYS[name][0]
        if not mods & (CTRL | ALT) and not 768 <= code < 800 and code not in (1285, 1286):     # a letter alone is text
            e.error_bell()
            return True
        self.key = [code, mods]
        e.set_text(key_name(self.key))
        e.set_position(-1)
        self.p.w[self.user].set_text(office.ask('who', key=self.key) or '[unassigned]')
        self.buttons()
        return True

    def assign(self):
        r = self.cmds.now()
        self.show_keys(office.ask('assign', key=self.key, command=r['c']))
        self.key = None
        self.p.w[self.new].set_text('')
        self.buttons()
        self.p.w[self.new].grab_focus()

    def remove_key(self):
        self.show_keys(office.ask('unassign', key=self.keys.now()['k'], command=self.cmds.now()['c']))

    def reset(self):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, text='Do you want to reset all of the shortcut keys to their default assignments?')
        d.set_title(TITLE[self.app])
        d.add_button('_No', Gtk.ResponseType.NO); d.add_button('_Yes', Gtk.ResponseType.YES)
        d.set_default_response(Gtk.ResponseType.NO)
        if d.run() == Gtk.ResponseType.YES:
            office.ask('keyreset')
            self.command()
        d.destroy()


def word_name(cat, label):
    """Word's name of a command: FilePageSetup"""
    import re
    c, n = ("".join(w[:1].upper() + w[1:] for w in re.findall(r'[A-Za-z0-9]+', t)) for t in (cat, label))
    return n if n.startswith(c) else c + n


def describe(r):
    c = r['c']
    if c in DESCRIPTIONS:
        return DESCRIPTIONS[c]
    if c.startswith('vnd.sun.star.script:'):
        return 'Runs the macro %s.' % r['l']
    if c.startswith('.uno:CharFontName?'):
        return 'Applies the font %s to the selection.' % r['l']
    if c.startswith('.uno:StyleApply?'):
        return 'Applies the style %s to the selection.' % r['l']
    if c.startswith('paneless.office:AutoText'):
        return 'Inserts the AutoText entry %s.' % r['l']
    if r.get('m'):
        return 'Adds a menu to the menu bar.' if c == 'newmenu' else 'Contains the commands of the %s menu.' % r['l']
    return w2kdlg.paneless_helpbtn and 'No Help topic is associated with this item.' or ''


class Customize(Frame):
    def __init__(self, data, xid, keys):
        super().__init__('Customize', data['app'], xid, keys)
        self.data, self.selected, self.busy, self.clip = data, None, False, None
        book = Gtk.Stack()
        self.pages = {}
        for name, make in (('Toolbars', self.page_toolbars), ('Commands', self.page_commands), ('Options', self.page_options)):
            self.pages[name] = make()
            book.add_named(self.pages[name], name)
        self.tabs = PageTabs(('Tool&bars', '&Commands', '&Options'), book, self.first)
        self.tabs.set_size_request(354, 267)
        area = Gtk.Fixed()
        area.set_size_request(W, H)
        area.put(self.tabs, 6, 8)
        q = Gtk.Button()
        q.get_style_context().add_class('paneless-button'); q.get_style_context().add_class('paneless-cpl2-sized')
        q.set_size_request(24, 23)
        q.get_style_context().add_class('w2k-small-button')
        q.add(HelpMark())
        q.connect('clicked', lambda b: self.help(b, TOPIC[self.tabs.at]))
        area.put(q, 6, 283)
        explain(q, 'Help')
        self.closer = cpl.button('Close', self.destroy)
        explain(self.closer, 'Close')
        row = [(self.closer, 286, 74)]
        if self.app == 'word':
            k = cpl.button('_Keyboard...', self.keyboard)
            k.set_use_underline(True)
            explain(k, 'Keyboard...')
            row.insert(0, (k, 205, 74))
            where = Sheet()
            where.label(49, 307, '&Save in:')
            c = where.combo(101, 303, 99)
            p = where.page(200, 24)
            for w in p.get_children():                                  # Word keeps toolbars and menus in Normal.dot
                w._w2k_rect = (w._w2k_rect[0] - 40, w._w2k_rect[1] - 276, *w._w2k_rect[2:])
            p.combo(c, ['Normal.dot'], 0)
            area.put(p, 40, 276)
            book.connect('notify::visible-child-name', lambda b, _p: p.set_visible(b.get_visible_child_name() == 'Commands'))
            p.show_all(); p.set_no_show_all(True); p.set_visible(False)
        for b, x, w in row:
            b.set_size_request(w, 22)
            b.get_style_context().add_class('paneless-cpl2-sized')
            b.set_can_default(True)
            area.put(b, x, 284)
        self.add(area)
        self.closer.grab_default()
        office.told = self.told
        self.connect('map', lambda *_: GLib.idle_add(self.first))

    def key(self, w, ev):
        if ev.state & Gdk.ModifierType.MOD1_MASK and self.tabs.letter((Gdk.keyval_name(Gdk.keyval_to_lower(ev.keyval)) or '')):
            self._keys = True
            return True
        return super().key(w, ev)

    def told(self, m):
        if m.get('show'):
            Gdk.beep()
            self.present_with_time(GdkX11.x11_get_server_time(self.get_window()))
        if 'selected' in m:
            self.selected = m['selected']
            self.may_modify()
        if 'toolbars' in m:                                             # one was put away or came back by the mouse
            r = self.bars.now()
            self.show_bars(m['toolbars'], r['url'] if r else 0)
        if 'menu' in m:                                                 # right click on a button of Office's toolbar
            self.menu_at = m['menu']
            self.modify(True)

    def help(self, button, text):
        """the yellow box with an explanation, under the button"""
        a, o = button.get_allocation(), button.get_window().get_origin()
        if w2kdlg.paneless_helpbtn:
            self._paneless_helpbtn.show_popup(text, o[-2] + a.x + a.width // 2, o[-1] + a.y + a.height)

    def keyboard(self):
        Keyboard(self).wait()

    # -- Toolbars
    def page_toolbars(self):
        s = Sheet(inner)
        s.label(17, 60, 'Toolb&ars:')
        self.bars = Lines(14, checks=True)
        s.own(17, 75, 226, 212, self.bars.boxed)
        b = {}
        for name, text, y in (('new', '&New...', 75), ('rename', 'R&ename...', 104), ('delete', '&Delete', 134), ('reset', '&Reset...', 163)):
            b[name] = s.button(252, y, 104, 22, text)
        if self.app == 'excel':
            b['attach'] = s.button(252, 192, 104, 22, 'Attac&h...')
        p = s.page(346, 241)
        for w in p.get_children():
            if isinstance(w, Gtk.Label):
                w.set_mnemonic_widget(self.bars)
        for name, i in b.items():
            if name != 'attach':
                p.click(i, getattr(self, 'press_' + name))
        self.b_bars, self.p_bars = b, p
        self.bars.chosen, self.bars.ticked = self.bar_chosen, self.bar_ticked
        self.show_bars(self.data['toolbars'], 0)
        return p

    def show_bars(self, rows, at):
        """at: number or address"""
        self.data['toolbars'] = rows
        if isinstance(at, str):
            at = next((i for i, r in enumerate(rows) if r['url'] == at), 0)
        self.bars.fill([dict(r, l=r['name']) for r in rows], min(at, len(rows) - 1))

    def bar_chosen(self):
        r = self.bars.now()
        for name, on in (('rename', r and r['own']), ('delete', r and r['own']), ('reset', r and not r['own'])):
            self.p_bars.sensitive(self.b_bars[name], bool(on))

    def bar_ticked(self):
        r = self.bars.now()
        if r and not r['url'].endswith('menubar/menubar'):              # the menu bar cannot be put away
            self.show_bars(office.ask('show', url=r['url'], on=not r['on']), r['url'])

    def names(self):
        return [r['name'] for r in self.data['toolbars']]

    def press_new(self):
        n, have = 1, [x.lower() for x in self.names()]
        while 'custom %d' % n in have:
            n += 1
        name = NameBox(self, 'New Toolbar', 'Custom %d' % n, self.names(), True).wait()
        if name:
            e = self.get_window().get_frame_extents()
            got = office.ask('new', name=name, beside=[e.x, e.y, e.width, e.height])
            if got:
                self.newest = got['url']
                self.show_bars(got['toolbars'], got['url'])
        self.bars.grab_focus()

    def press_rename(self):
        r = self.bars.now()
        name = NameBox(self, 'Rename Toolbar', r['name'], [n for n in self.names() if n != r['name']], False).wait()
        if name and name != r['name']:
            self.show_bars(office.ask('rename', url=r['url'], name=name), r['url'])
        self.bars.grab_focus()

    def press_delete(self):
        r = self.bars.now()
        if question(self, "Are you sure you want to delete the '%s' toolbar?" % r['name']):
            self.show_bars(office.ask('delete', url=r['url']), max(0, self.bars.at - 1))
        self.bars.grab_focus()

    def press_reset(self):
        r = self.bars.now()
        if ResetBox(self, r['name']).wait() if self.app == 'word' else \
                question(self, "Are you sure you want to reset the changes made to the '%s' toolbar?" % r['name']):
            self.show_bars(office.ask('reset', url=r['url']), r['url'])
        self.bars.grab_focus()

    # -- Commands
    def page_commands(self):
        s = Sheet(inner)
        s.label(17, 60, 'Cate&gories:')
        self.cats = Lines(13)
        s.own(17, 75, 120, 133, self.cats.boxed)
        s.label(143, 60, 'Comman&ds:')
        self.cmds = Lines(22, face=True)
        s.own(143, 75, 214, 134, self.cmds.boxed)
        self.sel = s.label(17, 215, 'Selected command:')
        self.b_about = s.button(33, 229, 119, 22, 'Descri&ption')
        self.b_modify = s.button(158, 228, 120, 23, '&Modify Selection')
        p = s.page(346, 241)
        for w in p.get_children():
            if isinstance(w, Gtk.Label) and w.get_text() in ('Categories:', 'Commands:'):
                w.set_mnemonic_widget(self.cats if w.get_text() == 'Categories:' else self.cmds)
        p.click(self.b_about, self.description); p.click(self.b_modify, self.modify)
        m = p.w[self.b_modify]
        m.remove(m.get_child())
        box = Gtk.Box(spacing=5, halign=Gtk.Align.CENTER)
        lab = Gtk.Label.new_with_mnemonic('_Modify Selection')
        lab.set_mnemonic_widget(m)
        box.pack_start(lab, False, False, 0); box.pack_start(Arrow(), False, False, 0)
        m.add(box)
        self.p_cmds = p
        self.cats.chosen, self.cmds.chosen = self.category, self.command
        self.cmds.opened, self.cmds.pulled = self.add_command, self.pull
        self.cats.fill([{'l': c} for c in self.data['categories']], 0)
        return p

    def category(self):
        self.cmds.fill(office.ask('commands', category=self.cats.now()['l']) or [])

    def command(self):
        self.p_cmds.sensitive(self.b_about, self.cmds.now() is not None)
        self.may_modify()

    def may_modify(self):
        self.p_cmds.sensitive(self.b_modify, self.selected is not None)
        self.p_cmds.sensitive(self.sel, self.selected is not None or self.cmds.now() is not None)

    def description(self):
        r = self.cmds.now()
        if r:
            self.help(self.p_cmds.w[self.b_about], describe(r))

    def add_command(self):
        if not office.ask('add', row=self.cmds.now(), toolbar=getattr(self, 'newest', None)):
            Gdk.beep()

    def pull(self, what, ev):
        r = self.cmds.now()
        if r is None:
            return
        x, y = ev.x_root, ev.y_root
        g = self.cmds.get_window()
        if what == 'drop':
            g.set_cursor(None)
            self.shape = None
            office.ask('drop', x=x, y=y, row=r)
            return
        shape = 'dnd-copy' if office.ask('drag', x=x, y=y, menu=r['m']) else 'dnd-no-drop'
        if shape != getattr(self, 'shape', None):
            self.shape = shape
            g.set_cursor(Gdk.Cursor.new_from_name(g.get_display(), shape))

    # -- Modify Selection
    def op(self, op, **args):
        self.selected = office.ask('modify', op=op, **args)
        self.may_modify()

    def modify(self, by_click=False):
        t = self.selected
        if not t:
            return
        m = Gtk.Menu()
        m.attach_to_widget(self, None)
        m.get_style_context().add_class('w2k-office-menu')
        m.connect('map', lambda *_: GLib.idle_add(lambda: m.get_toplevel().set_mnemonics_visible(True) and False))        # Office's menus always underline the letters

        def item(text, op=None, on=True, tick=None, sub=None, **args):
            i = Gtk.MenuItem.new_with_mnemonic(text)
            if tick:
                i.connect_after('draw', pressed_tick)
            i.set_sensitive(on)
            if sub:
                i.set_submenu(sub)
            elif callable(op):
                i.connect('activate', lambda *_: GLib.idle_add(lambda: op() and False))
            elif op:
                i.connect('activate', lambda *_: GLib.idle_add(lambda: self.op(op, **args) and False))
            m.append(i)
            return i

        def line():
            m.append(Gtk.SeparatorMenuItem())
        bar, pic = t['menu'], not t['menu'] and t['command'].startswith('.uno:')
        item('_Reset', 'reset'); item('_Delete', 'delete'); line()
        name = Gtk.MenuItem()
        box, e = Gtk.Box(spacing=4), Gtk.Entry()
        lab = Gtk.Label.new_with_mnemonic('_Name:')
        e.set_text(t['name']); e.set_width_chars(0); e.set_has_frame(False)
        box.pack_start(lab, False, False, 0); box.pack_start(e, True, True, 0)
        box.set_margin_start(0)
        name.add(box)
        name.get_style_context().add_class('w2k-name-row')
        m.append(name)
        self.name_row(m, name, e, t)
        line()
        item('_Copy Button Image', self.copy_image, on=pic and bool(t['picture']))
        item('_Paste Button Image', self.paste_image, on=pic and Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_is_image_available())
        item('Re_set Button Image', 'nopicture', on=pic)
        item('_Edit Button Image...', self.edit_image, on=pic)
        item('Change _Button Image', on=pic, sub=self.palette() if pic else None)
        line()
        for text, k in (('Defa_ult Style', 'default'), ('_Text Only (Always)', 'text'), ('Text _Only (in Menus)', 'textmenu'), ('Image _and Text', 'both')):
            item(text, 'style', on=not bar, tick=t['style'] == k, style=k)
        line()
        g = item('Begin a _Group', on=not bar and (t['begin'] or not t['first']), tick=t['begin'])
        g.connect('activate', lambda *_: GLib.idle_add(lambda: self.op('begin', on=not t['begin']) and False))
        line()
        item('Assign _Hyperlink', on=False)
        if self.app != 'word':
            item('Assign _Macro...', on=False)
        m.show_all()
        m.connect('selection-done', lambda *_: GLib.timeout_add(500, lambda: m.destroy() and False))
        self.menu = m
        if by_click:
            x, y = (int(v) for v in self.menu_at)
            r = Gdk.Rectangle()
            root = Gdk.Screen.get_default().get_root_window()
            r.x, r.y, r.width, r.height = x, y, 1, 1
            m.popup_at_rect(root, r, Gdk.Gravity.NORTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        else:
            paneless_menu.popup_at(m, self.p_cmds.w[self.b_modify], Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST)

    def name_row(self, menu, row, e, t):
        """the field in the menu: a click puts the cursor into it, Enter takes the new name"""
        def take():
            new = e.get_text()
            if new and new != t['name']:
                self.op('name', name=new)
            return False

        def keys(_m, ev):
            if menu.get_selected_item() is not row:
                if ev.keyval in (Gdk.KEY_n, Gdk.KEY_N):
                    menu.select_item(row)
                    e.grab_focus()
                    e.select_region(0, -1)
                    return True
                return False
            if ev.keyval in (Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Escape):
                return False
            if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                menu.popdown() if hasattr(menu, 'popdown') else None
                menu.deactivate()
                GLib.idle_add(take)
                return True
            e.grab_focus_without_selecting()
            e.event(ev)
            return True
        menu.connect('key-press-event', keys)

        def press(_w, ev):
            menu.select_item(row)
            e.grab_focus()
            e.event(ev)
            return True
        row.connect('button-press-event', press)
        row.connect('button-release-event', lambda _w, ev: True)

    # -- pictures
    def folder(self):
        if not getattr(self, 'tmp', None):
            self.tmp = tempfile.TemporaryDirectory(prefix='office-picture-')
        return self.tmp.name

    def picture_now(self):
        t = self.selected
        p = GdkPixbuf.Pixbuf.new_from_file(t['picture']) if t.get('picture') else None
        if p is None:
            p = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 16, 16)
            p.fill(0)
        return p if p.get_width() == 16 and p.get_height() == 16 else p.scale_simple(16, 16, GdkPixbuf.InterpType.NEAREST)

    def set_picture(self, p):
        if p.get_width() != 16 or p.get_height() != 16:
            p = p.scale_simple(16, 16, GdkPixbuf.InterpType.BILINEAR)
        small, large = (os.path.join(self.folder(), n) for n in ('small.png', 'large.png'))
        p.savev(small, 'png', [], []); p.scale_simple(32, 32, GdkPixbuf.InterpType.NEAREST).savev(large, 'png', [], [])
        self.op('picture', small=small, large=large)

    def copy_image(self):
        c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        c.set_image(self.picture_now())
        c.set_can_store(None)                                   # else store() does nothing
        c.store()

    def paste_image(self):
        p = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_image()
        if p is not None:
            self.set_picture(p)

    def edit_image(self):
        from buttoneditor import Editor
        p = Editor(self, self.picture_now()).wait()
        if p is not None:
            self.set_picture(p)

    def palette(self):
        from buttoneditor import PALETTE, drawn
        m = Gtk.Menu()
        for i, name in enumerate(PALETTE):
            it = Gtk.MenuItem()
            it.get_style_context().add_class('w2k-picture-row')
            face = Gtk.DrawingArea()                                                    # no Gtk.Image: the menus of the look give one no room
            face.set_size_request(16, 16)
            face.connect('draw', self.draw_face, Gdk.cairo_surface_create_from_pixbuf(big(drawn(name), self.get_scale_factor()), self.get_scale_factor(), None))
            it.add(face)
            it.connect('activate', lambda _i, n=name: GLib.idle_add(lambda: self.set_picture(drawn(n)) and False))
            m.attach(it, i % 6, i % 6 + 1, i // 6, i // 6 + 1)
            it.show_all()
        return m

    @staticmethod
    def draw_face(_w, cr, face):
        cr.set_source_surface(face, 0, 0)
        cr.paint()
        return False

    # -- Options
    def page_options(self):
        o, s = self.data['options'], Sheet(inner)
        s.heading(17, 59, 'Personalized Menus and Toolbars', 340)
        w = {}
        w['onerow'] = s.check(23, 79, 'Standard and Formatting toolbars &share one row')
        w['recent'] = s.check(23, 98, 'Me&nus show recently used commands first')
        w['full'] = s.check(39, 118, 'Show f&ull menus after a short delay')
        usage = s.button(31, 138, 120, 22, '&Reset my usage data')
        s.heading(17, 168, 'Other', 340)
        w['large'] = s.check(23, 188, '&Large icons')
        w['fonts'] = s.check(23, 207, 'List &font names in their font')
        w['tips'] = s.check(23, 227, 'Show Screen&Tips on toolbars')
        if self.app != 'excel':
            w['keys'] = s.check(39, 246, 'Show s&hortcut keys in ScreenTips')
        s.label(29, 270, '&Menu animations:')
        anim = s.combo(138, 266, 95)
        p = s.page(346, 241)
        for k, i in w.items():
            c = p.w[i]
            if k in o:
                c.set_active(bool(o[k]))
                c.connect('toggled', lambda c, k=k: self.option(k, c.get_active()))
            else:                                                       # nothing like it in the program behind: all commands always show
                c.set_sensitive(False)
        p.sensitive(usage, False)
        if 'keys' in w:
            tips, keys = p.w[w['tips']], p.w[w['keys']]
            keys.set_sensitive(tips.get_active())
            tips.connect('toggled', lambda *_: keys.set_sensitive(tips.get_active()))
        items = ANIMATIONS
        p.combo(anim, [t for _, t in items], [k for k, _ in items].index(o['animation']))
        p.w[anim].connect('changed', lambda c: self.option('animation', items[c.get_active()][0]) if c.get_active() >= 0 else None)
        return p

    def option(self, key, value):
        office.ask('option', key=key, value=value)


def big(p, k):
    return p if k == 1 else p.scale_simple(16 * k, 16 * k, GdkPixbuf.InterpType.NEAREST)


def pressed_tick(w, cr):
    """what is chosen has a pressed button with a tick in front of it, 19 px, as in every menu of Office 2000"""
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    lit = w.get_state_flags() & Gtk.StateFlags.PRELIGHT
    h = w.get_allocated_height()
    fill(cr, 0, 0, h, h, FACE)
    if not lit:
        for x in range(1, h - 1):
            for y in range(1, h - 1):
                if (x + y) % 2:
                    fill(cr, x, y, 1, 1, HILIGHT)
    for b, c in (((0, 0, h, 1), SHADOW), ((0, 0, 1, h), SHADOW), ((0, h - 1, h, 1), HILIGHT), ((h - 1, 0, 1, h), HILIGHT)):
        fill(cr, *b, c)
    for i, (dy, n) in enumerate(((2, 2), (3, 2), (4, 2), (3, 2), (2, 2), (1, 2), (0, 2))):
        fill(cr, 6 + i, 6 + dy, 1, n, TEXT)
    return False


class Arrow(Gtk.DrawingArea):
    """the small arrow of Modify Selection"""
    def __init__(self):
        super().__init__()
        self.set_size_request(5, 13)
        self.connect('draw', self.draw)

    def draw(self, w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        on = w.is_sensitive()
        for dx, c in ((0, TEXT),) if on else ((1, HILIGHT), (0, SHADOW)):
            for k in range(3):
                fill(cr, k + dx, 5 + k + dx, 5 - 2 * k, 1, c)


class HelpMark(Gtk.DrawingArea):
    """the balloon with the question mark on the button at the left"""
    MARK = ('..XXXXXXXXXXXX..', '.XWWWWWWWWWWWWX.', '.XWWWBBBBBWWWWX.', '.XWWBBWWWBBWWWX.', '.XWWBBWWWBBWWWX.', '.XWWWWWWBBWWWWX.', '.XWWWWWBBWWWWWX.',
            '.XWWWWWBBWWWWWX.', '.XWWWWWWWWWWWWX.', '.XWWWWWBBWWWWWX.', '.XWWWWWWWWWWWWX.', '..XXXXXXXWWXXX..', '.........XWWX...', '..........XWX...',
            '...........XX...')

    def __init__(self):
        super().__init__()
        self.set_size_request(16, 15)
        self.set_halign(Gtk.Align.CENTER); self.set_valign(Gtk.Align.CENTER)
        self.connect('draw', self.draw)

    def draw(self, _w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        ink = {'X': (0, 0, 0), 'W': (255, 255, 225), 'B': (0, 0, 128)}
        for y, r in enumerate(self.MARK):
            for x, c in enumerate(r):
                if c in ink:
                    fill(cr, x, y, 1, 1, ink[c])


TOPIC = {'Toolbars': 'To show or hide a toolbar, select or clear its check box. Click New to make a toolbar of your own.',
         'Commands': 'Drag a command from the Commands box to a toolbar. To move or remove a button, drag it on the toolbar or off the toolbar while this window is open.',
         'Options': 'Click the options you want for menus and toolbars.'}
CSS = b'''
menu.w2k-office-menu menuitem { min-height: 13px; padding: 3px 17px 3px 20px; }
menu.w2k-office-menu separator { margin: 4px 12px 4px 12px; }
menu.w2k-office-menu menuitem.w2k-name-row, menu.w2k-office-menu menuitem.w2k-name-row:hover { background: none; background-color: transparent; color: black; padding: 1px 1px 3px 1px; }
menuitem.w2k-name-row entry { min-width: 98px; min-height: 14px; padding: 1px 3px; margin: 0; background: white; color: black; border: none; box-shadow: none; }
button.w2k-small-button { min-width: 0; min-height: 0; padding: 0; }
menu.w2k-office-menu menu menuitem.w2k-picture-row, menu.w2k-office-menu menuitem.w2k-picture-row, menuitem.w2k-picture-row { padding: 3px; }
'''


def main():
    GLib.set_prgname('paneless-office-customize')
    for css, prio in ((cpl.CSS, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION), (CSS, Gtk.STYLE_PROVIDER_PRIORITY_USER + 5)):
        prov = Gtk.CssProvider()
        prov.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, prio)
    while not office.lines:
        if not office.read():
            return
    win = Customize(office.lines.pop(0), int(sys.argv[1]) if len(sys.argv) > 1 else 0, '--keys' in sys.argv)
    win.show_all()
    gone = []

    def bye(_w):
        """Office goes on at once: GTK keeps this program for some seconds more when a button's picture was copied (it hands it to the clipboard's keeper)"""
        gone.append(True)
        sys.stdout.flush()
        null = os.open(os.devnull, os.O_WRONLY)
        os.dup2(null, 1)
        os.close(null)
    win.connect('destroy', bye)

    def ready(_fd, _cond):
        if gone:
            return False
        if not office.read(False):
            os._exit(0)                                         # Office has gone: away with every window, a question too
        office.pump()
        return True
    mother = os.getppid()
    GLib.timeout_add_seconds(3, lambda: os.getppid() == mother or os._exit(0))      # once a window was left behind after Office had ended
    GLib.io_add_watch(GLib.IOChannel.unix_new(0), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP, ready)
    Gtk.main()


if __name__ == '__main__':
    main()
