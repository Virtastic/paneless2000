"""Registry Editor, regedt32.exe: one window per hive, "name : type : data" lines, and editors that work on the bytes of a value.

The registry itself is regedit.py's: the same keys, the same places that can be changed, the same writing. Only the window is another one.
Menus, their letters, texts, which command is greyed when, and how a value is written in the list come from regedt32.exe of the CD
(menu 1, strings, and its code: 512 letters of a text, 8 bytes of anything else)."""
import configparser
import os
import re
import struct
import subprocess
import sys
import threading

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

import hives  # noqa: E402
import mdi  # noqa: E402
import mmc  # noqa: E402
import regedit  # noqa: E402
import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2klist  # noqa: E402
import w2kui  # noqa: E402

TITLE = 'Registry Editor'
ORDER = ('HKEY_LOCAL_MACHINE', 'HKEY_USERS', 'HKEY_CURRENT_CONFIG', 'HKEY_CLASSES_ROOT', 'HKEY_CURRENT_USER')     # as the original opens them
FIXED = ('HKEY_LOCAL_MACHINE', 'HKEY_USERS')            # no key can be added right below these
ROW, LEVEL = 16, 22
SEP = ' : '
SHOWN = ('REG_NONE', 'REG_SZ', 'REG_EXPAND_SZ', 'REG_BINARY', 'REG_DWORD', 'REG_MULTI_SZ', 'REG_RESOURCE_LIST', 'REG_FULL_RESOURCE_DESCRIPTOR',
         'REG_RESOURCE_REQUIREMENTS_LIST')              # all others are REG_UNKNOWN here
FILE = os.path.join(GLib.get_user_config_dir(), 'paneless', 'regedt32.ini')
CSS = b"""
.w2k-regedt32 paned > separator, paned.w2k-regedt32 > separator { min-width: 3px; padding: 0; margin: 0; border: 0 solid #000000; border-width: 0 1px; border-image: none; box-shadow: none; outline: none;
    background-image: linear-gradient(to top, #000000 16px, #ffffff 16px);
    background-size: 100% 100%; background-position: 0 0; background-repeat: no-repeat; }
"""


def kids(key):
    return sorted(key.subkeys(), key=lambda k: k.name.lower())


def raw_of(v):
    if isinstance(v.data, (bytes, bytearray)):
        return bytes(v.data)
    return b'' if v.data is None else hives.to_bytes(v.type, v.data)


def data_of(kind, raw):
    """The data of regedit.Value for these bytes"""
    n = hives.NUMBER.get(kind, 3)
    return hives.of_bytes(n, raw)[1] if kind in ('REG_SZ', 'REG_EXPAND_SZ', 'REG_MULTI_SZ', 'REG_DWORD') or kind == 'REG_QWORD' and len(raw) == 8 else raw


def line(v):
    """One line of the right pane"""
    kind, raw = v.type if v.type in SHOWN else 'REG_UNKNOWN', raw_of(v)
    head = (v.name or '<No Name>') + SEP + kind
    if kind == 'REG_NONE':
        return head
    head += SEP
    if kind == 'REG_DWORD':
        return head + ('%#x' % struct.unpack('<I', raw)[0] if len(raw) == 4 else '<Invalid data>')
    if kind in ('REG_SZ', 'REG_EXPAND_SZ'):
        t = v.data or ''
        return head + t[:512] + (' ...' if len(t) > 512 else '')
    if kind == 'REG_MULTI_SZ':
        return head + raw[:512].decode('utf-16-le', 'replace').replace('\0', ' ').rstrip() + (' ...' if len(raw) > 512 else '')
    t = ''.join('%02x ' % b for b in raw[:8])
    return head + (t[:-1] + '...' if len(raw) > 8 else t)


# ------------------------------------------------------------------ the two panes
class Row:
    __slots__ = ('key', 'up', 'depth', 'last', 'more', 'open')

    def __init__(self, key, up=None, last=True):
        self.key, self.up, self.depth, self.last = key, up, up.depth + 1 if up else 0, last
        self.more, self.open = bool(key.subkeys()), False


class Cell(Gtk.CellRendererText):
    """A line of either pane; `row` is a Row in the tree and None in the list of values"""
    __gtype_name__ = 'PanelessRegedt32Cell'

    def __init__(self, pane):
        super().__init__()
        self.pane, self.row = pane, None

    def do_get_preferred_width(self, w):
        return 1, 1

    def do_get_preferred_height(self, w):
        return self.pane.high, self.pane.high

    def do_render(self, cr, w, bg, _area, flags):
        x, y, wd, h, r = bg.x, bg.y, bg.width, bg.height, self.row
        sel, focus = bool(flags & Gtk.CellRendererState.SELECTED), w2klist.focused(w)
        back, fore = w2klist.colours(w)
        w2klist.fill(cr, x, y, wd, h, w2klist.WHITE)
        lo = w2klist.layout(w, self.get_property('text') or '')
        lo.set_font_description(self.pane.font)
        left = x + LEVEL * r.depth if r is not None else x
        tx = left + (22 if r is not None else 2)
        mark = tx + lo.get_pixel_size()[0] + (3 if r is not None else 7) - left     # the mark is as wide as picture and text
        if sel and focus:
            w2klist.fill(cr, left, y, mark, h, back)
        if r is not None:
            up, d, mid = r, r.depth, y + h // 2
            while up.up is not None:                    # the solid lines of the tree
                lx = x + 13 + LEVEL * (d - 1)
                if up is r:
                    w2klist.fill(cr, lx, y, 1, h if not r.last else h // 2, w2klist.BLACK)
                    w2klist.fill(cr, lx, mid, 9, 1, w2klist.BLACK)
                elif not up.last:
                    w2klist.fill(cr, lx, y, 1, h, w2klist.BLACK)
                up, d = up.up, d - 1
            w2klist.icon(cr, w2kicons.surface('rt32-minus' if r.open else 'rt32-plus' if r.more else 'rt32-closed'), left + 3, y + (h - 16) // 2)
        w2klist.put(cr, lo, tx, y + (h - lo.get_pixel_size()[1]) // 2, fore if sel and focus else w2klist.BLACK)
        if sel and focus:
            w2klist.focus_line(cr, left, y, mark, h, back, back)
        elif sel:                                       # the pane without the keyboard: a frame only
            for a, b, c, d in ((left, y, mark, 1), (left, y + h - 1, mark, 1), (left, y, 1, h), (left + mark - 1, y, 1, h)):
                w2klist.fill(cr, a, b, c, d, back)


class Pane(Gtk.TreeView):
    """One of the two lists: text and object of every line"""

    def __init__(self, win, name):
        self.store = Gtk.ListStore(str, object)
        super().__init__(model=self.store, headers_visible=False, enable_search=False)
        self.win = win
        self.get_accessible().set_name(name)
        self.cell = Cell(self)
        self.col = Gtk.TreeViewColumn('', self.cell, text=0)
        self.col.set_cell_data_func(self.cell, self._cell)
        self.col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        self.append_column(self.col)
        self.get_style_context().add_class('w2k-list')
        p = Gtk.CssProvider()
        p.load_from_data(w2klist.CSS)
        self.get_style_context().add_provider(p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self.get_selection().set_mode(Gtk.SelectionMode.BROWSE)
        for s in ('focus-in-event', 'focus-out-event'):
            self.connect(s, lambda *_: self.queue_draw())
        self.connect('size-allocate', lambda *_: self.widen())
        self.set_font(win.frame.font)

    def _cell(self, _c, cell, m, it, _d):
        o = m[it][1]
        cell.row = o if isinstance(o, Row) else None

    def set_font(self, f):
        self.font = f
        lo = self.create_pango_layout('HKEYgpj')
        lo.set_font_description(f)
        self.high = max(ROW, lo.get_pixel_size()[1] + 1)
        self.cell.set_fixed_size(-1, self.high)
        self.wide = None
        self.col.queue_resize()                         # the rows are measured again
        self.queue_resize()
        self.widen()

    def widen(self):
        """The column is as wide as its longest line: a list box with a scroll bar below it"""
        if self.wide is None:
            def indent(o):
                return LEVEL * o.depth + 25 if isinstance(o, Row) else 9
            self.wide, lo = 0, self.create_pango_layout('')
            lo.set_font_description(self.font)
            for t, o in sorted(((r[0], r[1]) for r in self.store), key=lambda r: -(indent(r[1]) + 7 * len(r[0])))[:25]:
                lo.set_text(t, -1)
                self.wide = max(self.wide, indent(o) + lo.get_pixel_size()[0] + 4)
        sw = self.get_parent()
        room = sw.get_allocated_width() - (sw.get_vscrollbar().get_allocated_width() if sw.get_vscrollbar().get_child_visible() and sw.get_vscrollbar().get_visible() else 0) if sw else 0
        n = max(self.wide, room, 1)
        if self.col.get_fixed_width() != n:
            GLib.idle_add(lambda: (self.col.set_fixed_width(n), False)[1])

    def whole_lines(self, sw):
        """The list scrolls by whole lines, as a list box does"""
        adj, bar = sw.get_vadjustment(), sw.get_hscrollbar()

        def moved(a):
            v, end = a.get_value(), a.get_upper() - a.get_page_size()
            n = min(round(v / self.high) * self.high, end // self.high * self.high)
            if n != v:
                a.set_value(max(0, n))

        def rest(_sw, a):
            h = a.height - (bar.get_allocated_height() if bar.get_visible() and bar.get_child_visible() else 0)
            n = h % self.high if len(self.store) * self.high > h else 0
            if self.get_margin_bottom() != n:
                GLib.idle_add(lambda: (self.set_margin_bottom(n), False)[1])
        adj.connect('value-changed', moved)
        sw.connect_after('size-allocate', rest)

    def current(self):
        m, it = self.get_selection().get_selected()
        return m[it][1] if it else None

    def at(self):
        m, it = self.get_selection().get_selected()
        return m.get_path(it)[0] if it else -1

    def pick(self, i):
        if 0 <= i < len(self.store):
            self.set_cursor(Gtk.TreePath(i), None, False)
            self.scroll_to_cell(Gtk.TreePath(i), None, False, 0, 0)


class Hive:
    """What a window shows: a tree of keys and the values of the marked one"""

    def __init__(self, frame, name):
        self.frame, self.name, self.mode = frame, name, 'both'
        self.root = frame.hive_root(name)
        self.box = Gtk.Paned()
        self.box.get_style_context().add_class('w2k-regedt32')
        self.tree, self.list = Pane(self, name), Pane(self, 'Values')
        for w, first in ((self.tree, True), (self.list, False)):
            sw = Gtk.ScrolledWindow()
            sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            sw.set_size_request(20, 20)
            sw.add(w)
            w.whole_lines(sw)
            self.box.pack1(sw, False, True) if first else self.box.pack2(sw, True, True)
            w.connect('button-press-event', self._mouse)
        self.box.show_all()
        self.placed = False

        def place(_w, a):                               # a position set before the window has its size is cut to nothing
            if not self.placed and a.width > 250:
                self.placed = True

                def begin():
                    self.box.set_position(235)
                    if self.tree.at() == 0:             # the first line was shown in a window without its size yet
                        self.tree.get_vadjustment().set_value(0)
                    return False
                GLib.idle_add(begin)
        self.box.connect('size-allocate', place)
        self.fill([Row(self.root)])
        self.expand(0)
        self.tree.pick(0)
        self.tree.get_selection().connect('changed', lambda *_: self.values())
        self.values()

    # ---- the tree
    def fill(self, rows, at=0):
        self.tree.set_model(None)
        s = self.tree.store = Gtk.ListStore(str, object)
        for r in rows:
            s.append([r.key.name, r])
        self.tree.set_model(s)
        self.tree.wide = None
        self.tree.widen()
        self.tree.pick(at)

    def rows(self):
        return [r[1] for r in self.tree.store]

    def below(self, r, deep=False):
        """The lines below r when it is open; deep: with everything below them"""
        r.open, out = True, []
        ks = kids(r.key)
        for i, k in enumerate(ks):
            c = Row(k, r, i == len(ks) - 1)
            out.append(c)
            if deep and c.more:
                out += self.below(c, True)
        return out

    def end(self, i):
        """The line behind the branch that begins at line i"""
        s, d, i = self.tree.store, self.tree.store[i][1].depth, i + 1
        while i < len(s) and s[i][1].depth > d:
            i += 1
        return i

    def expand(self, i=None, deep=False):
        i = self.tree.at() if i is None else i
        if i < 0 or not self.tree.store[i][1].more:
            return
        r = self.tree.store[i][1]
        if r.open:
            if not deep:
                return
            self.collapse(i)
        with self.frame.hourglass(deep):
            new = self.below(r, deep)
            if len(new) > 300:
                rows = self.rows()
                self.fill(rows[:i + 1] + new + rows[i + 1:], i)
            else:
                for n, c in enumerate(new):
                    self.tree.store.insert(i + 1 + n, [c.key.name, c])
                self.tree.wide = None
                self.tree.widen()
        self.tree.queue_draw()

    def collapse(self, i=None):
        i = self.tree.at() if i is None else i
        if i < 0 or not self.tree.store[i][1].open:
            return
        self.tree.store[i][1].open, n = False, self.end(i) - i - 1
        if n > 300:
            rows = self.rows()
            self.fill(rows[:i + 1] + rows[i + 1 + n:], i)
        else:
            for _n in range(n):
                self.tree.store.remove(self.tree.store.get_iter(i + 1))
            self.tree.wide = None
            self.tree.widen()
        self.tree.queue_draw()

    def turn(self):
        """Enter or a double click: opens the branch or closes it"""
        r = self.tree.current()
        if r:
            self.collapse() if r.open else self.expand()

    def again(self, r):
        """The keys below r are others now"""
        i = self.rows().index(r)
        was = r.open
        self.collapse(i)
        r.more = bool(r.key.subkeys())
        if was and r.more:
            self.expand(i)
        return i

    def reveal(self, path):
        """Go to the key of this path (without the hive's name)"""
        i = 0
        for part in path:
            self.expand(i)
            for j in range(i + 1, self.end(i)):
                r = self.tree.store[j][1]
                if r.up is self.tree.store[i][1] and r.key.name.lower() == part.lower():
                    i = j
                    break
            else:
                break
        self.tree.pick(i)

    @staticmethod
    def path(key):
        return key.path().split('\\')[2:]               # without My Computer and the hive

    def reload(self):
        """Read again; what is open stays open"""
        opened = [self.path(r.key) for r in self.rows() if r.open]
        here, val, v = self.path(self.key), self.list.at(), self.tree.get_vadjustment().get_value()
        self.root = self.frame.hive_root(self.name)
        top = Row(self.root)
        want = {tuple(p.lower() for p in o) for o in opened}

        def walk(r):
            out = [r]
            if r.more and tuple(p.lower() for p in self.path(r.key)) in want:
                for c in self.below(r):
                    out += walk(c)
            return out
        self.fill(walk(top))
        self.reveal(here)
        self.values()
        self.list.pick(min(val, len(self.list.store) - 1))
        self.tree.get_vadjustment().set_value(v)

    # ---- the values
    @property
    def key(self):
        r = self.tree.current()
        return r.key if r else self.root

    def values(self, name=None):
        s = self.list.store
        s.clear()
        vals = regedit.RegEdit._in_order(v for v in self.key.values() if v.data is not None or v.type == 'REG_DWORD' or v.name)
        for v in vals:
            s.append([line(v), v])
        self.list.wide = None
        self.list.widen()
        if name is not None:
            self.list.pick(next((i for i, v in enumerate(vals) if v.name.lower() == name.lower()), 0))

    def value(self):
        return self.list.current()

    # ---- keyboard and mouse
    def in_list(self):
        return self.list.is_focus() or self.mode == 'data'

    def focus(self, other=False):
        go_list = self.mode == 'data' or self.mode == 'both' and (self.list.is_focus() != other)
        w = self.list if go_list else self.tree
        w.grab_focus()
        if w is self.list and w.at() < 0:
            w.pick(0)

    def _mouse(self, w, ev):
        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1 and w.get_path_at_pos(int(ev.x), int(ev.y)):
            GLib.idle_add(lambda: ((self.frame.edit() if w is self.list else self.turn()), False)[1])
            return True
        return False

    def show_mode(self, mode):
        self.mode = mode
        a, b = self.box.get_child1(), self.box.get_child2()
        a.set_visible(mode != 'data')
        b.set_visible(mode != 'tree')
        self.focus()


# ------------------------------------------------------------------ the editors
FIX = Pango.FontDescription.from_string('Courier New')
FIX.set_absolute_size(13 * Pango.SCALE)


class Digits:
    """The field of the Binary Editor: digits only, 64 in a line, their places at the left"""

    def __init__(self, page, raw):
        self.p, self.tv, self.busy = page, page.w[705], False
        self.places, self.ruler = page.w[710], page.w[709]
        self.tv.set_wrap_mode(Gtk.WrapMode.NONE)
        self.tv.set_accepts_tab(False)
        for w in (self.tv, self.places, self.ruler):
            w.override_font(FIX)
        self.places.set_yalign(0)
        self.places.set_xalign(1)
        self.buf = self.tv.get_buffer()
        self.buf.connect('insert-text', self._typed)
        self.buf.connect('changed', self._changed)
        page.check(706, True)
        self.put(''.join('{:08b}'.format(b) for b in raw))
        page.w[706].connect('toggled', self._radix)

    def binary(self):
        return self.p.check(706)

    def text(self):
        return self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), False).replace('\n', '')

    def _typed(self, buf, _at, new, _n):
        if not self.busy and not re.fullmatch('[01\\s]*' if self.binary() else '[0-9a-fA-F\\s]*', new):
            buf.stop_emission_by_name('insert-text')
            self.tv.error_bell()

    def put(self, digits, at=0):
        self.busy = True
        self.buf.set_text('\n'.join(digits[i:i + 64] for i in range(0, len(digits), 64)))
        self.buf.place_cursor(self.buf.get_iter_at_offset(at + max(0, at - 1) // 64 if at else 0))
        self.busy = False
        step = 8 if self.binary() else 32
        n = max(1, -(-len(digits) // 64))
        self.places.set_text('\n'.join('%04x' % (i * step) for i in range(min(n, 9))))
        self.ruler.set_text(regedt32_ruler[not self.binary()])

    def _changed(self, buf):
        if not self.busy:
            t = buf.get_text(buf.get_start_iter(), buf.get_iter_at_mark(buf.get_insert()), False)
            at = len(re.sub(r'\s', '', t))
            GLib.idle_add(lambda: (self.put(re.sub(r'\s', '', self.text()), at), False)[1] if self.tv.get_realized() else False)

    def _radix(self, _w):
        """The digits in the other form; what does not fill a byte is filled with noughts"""
        t = self.text()
        if self.binary():
            t += '0' * (-len(t) % 2)
            self.put(''.join('{:08b}'.format(b) for b in bytes.fromhex(t)))
        else:
            t += '0' * (-len(t) % 8)
            self.put(''.join('%02x' % int(t[i:i + 8], 2) for i in range(0, len(t), 8)))

    def raw(self, parent):
        """The bytes, or None: the user wants to correct the digits"""
        t, n = self.text(), 8 if self.binary() else 2
        if len(t) % n:
            if ask(parent, 'The binary data entered does not represent a whole number of bytes. \n Registry Editor will pad the binary data with 0s.') != 0:
                return None
            t += '0' * (-len(t) % n)
        return bytes(int(t[i:i + n], 2 if n == 8 else 16) for i in range(0, len(t), n))


regedt32_ruler = ('0       1       2       3       4       5       6       7        \n' + '|   ' * 16,
                  '0       4       8       c       10      14      18      1c        \n' + '|   ' * 16)


def ask(parent, text, title=TITLE):
    """MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2, the only kind of question the original has"""
    return w2kui.msgbox(parent, text, title, 'question', ('_Yes', '_No'), 1)


def warn(parent, text, title=TITLE):
    w2kui.msgbox(parent, text, title, 'warning')


def tell(parent, text, title=TITLE):
    w2kui.msgbox(parent, text, title, 'info')


def help_button(d):
    d.page.click(109, show_help)


def edit_binary(parent, raw):
    d = tpl.dlg(parent, 'regedt32', 700)
    g = Digits(d.page, raw)
    help_button(d)
    d.show_all()
    g.tv.grab_focus()
    out = None
    while out is None and d.run() == tpl.OK:
        out = g.raw(d)
    d.destroy()
    return out


def edit_string(parent, raw):
    d = tpl.dlg(parent, 'regedt32', 800)
    e = d.page.w[705]
    e.set_text(raw[:len(raw) & ~1].decode('utf-16-le', 'replace').split('\0')[0])
    help_button(d)
    d.show_all()
    e.grab_focus()
    out = (e.get_text() + '\0').encode('utf-16-le', 'surrogatepass') if d.run() == tpl.OK else None
    d.destroy()
    return out


def edit_multi(parent, raw):
    d = tpl.dlg(parent, 'regedt32', 400)
    tv = d.page.w[401]
    tv.set_wrap_mode(Gtk.WrapMode.NONE)
    tv.set_accepts_tab(False)
    buf = tv.get_buffer()
    buf.set_text('\n'.join(x for x in raw[:len(raw) & ~1].decode('utf-16-le', 'replace').split('\0') if x))
    buf.place_cursor(buf.get_start_iter())
    help_button(d)
    d.show_all()
    tv.grab_focus()
    out = None
    while out is None and d.run() == tpl.OK:
        lines = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).split('\n')
        while lines and not lines[-1]:
            lines.pop()
        n = sum(not x for x in lines)
        if n:
            warn(d, 'Data of type MULTI_SZ cannot contain empty strings. \n Registry Editor will remove ' + (
                'the empty string found.' if n == 1 else 'all empty strings found.'), 'Warning')
        out = (''.join(x + '\0' for x in lines if x) + '\0').encode('utf-16-le', 'surrogatepass')
    d.destroy()
    return out


def edit_dword(parent, raw):
    d = tpl.dlg(parent, 'regedt32', 200)
    p, e = d.page, d.page.w[705]
    bases = {706: (2, '01', 32, 'b'), 707: (10, '0123456789', 10, 'd'), 708: (16, '0123456789abcdefABCDEF', 8, 'x')}
    st = {'base': 708}
    p.check(708, True)
    e.set_text('%x' % int.from_bytes(raw[:4], 'little'))

    def number(full=False):
        base, _s, _n, _f = bases[st['base']]
        n = int(e.get_text() or '0', base)
        return n if full else min(n, 0xffffffff)

    def typed(ed, new, _n, _p):
        _b, signs, most, _f = bases[st['base']]
        sel = ed.get_selection_bounds()
        if any(c not in signs for c in new) or len(ed.get_text()) - (sel[1] - sel[0] if sel else 0) + len(new) > most:
            ed.stop_emission_by_name('insert-text')
            ed.error_bell()

    def radix(w, cid):
        if w.get_active() and cid != st['base']:
            too_big()
            n = number()
            st['base'] = cid
            e.set_text(format(n, bases[cid][3]))

    def too_big():
        if number(True) > 0xffffffff:
            warn(d, 'The decimal value entered is greater than the maximum value of a DWORD. \n Registry Editor will truncate the value entered.', 'Overflow')
            e.set_text(format(0xffffffff, bases[st['base']][3]))
    e.connect('insert-text', typed)
    for cid in bases:
        p.w[cid].connect('toggled', radix, cid)
    help_button(d)
    d.show_all()
    e.grab_focus()
    out = None
    if d.run() == tpl.OK:
        too_big()
        out = number().to_bytes(4, 'little')
    d.destroy()
    return out


EDITORS = {'REG_SZ': edit_string, 'REG_EXPAND_SZ': edit_string, 'REG_DWORD': edit_dword, 'REG_MULTI_SZ': edit_multi}


def dump(raw, size):
    """The lines of Binary Data: places, 16 bytes as bytes, words or double words"""
    out = []
    for i in range(0, len(raw), 16):
        part = raw[i:i + 16]
        if size == 1:
            t = ' '.join('%02x' % b for b in part)
            if len(part) > 8:
                t = t[:23] + ' - ' + t[24:]
            t = t.ljust(49) + '  ' + ''.join(chr(b) if 32 <= b < 127 else '.' for b in part)
        else:
            whole = part + b'\0' * (-len(part) % size)
            t = ' '.join('%0*x' % (2 * size, int.from_bytes(whole[k:k + size], 'little')) for k in range(0, len(whole), size))
        out.append('%08x   %s' % (i, t))
    return out


def show_binary(parent, v):
    """View > Display Binary Data"""
    d = tpl.dlg(parent, 'regedt32', 500 if v.type == 'REG_BINARY' else 900)
    p = d.page
    tv, raw = p.w[501], raw_of(v)
    for c in tv.get_columns():
        for r in c.get_cells():
            if isinstance(r, Gtk.CellRendererText):
                r.set_property('font-desc', FIX)
    p.text(901, v.type)
    sizes = {504: 1, 505: 2, 506: 4}

    def fill(*_):
        tpl.listbox(p, 501, dump(raw, next(n for c, n in sizes.items() if p.check(c))))
    p.check(504, True)
    for cid in sizes:
        p.w[cid].connect('toggled', lambda w: w.get_active() and fill())
    fill()
    d.show_all()
    d.run()
    d.destroy()


def add_dialog(parent):
    """Add Value: (name, type)"""
    d = tpl.dlg(parent, 'regedt32', 300)
    kinds = ['REG_BINARY', 'REG_DWORD', 'REG_EXPAND_SZ', 'REG_MULTI_SZ', 'REG_SZ']
    d.page.combo(301, kinds, 'REG_SZ')
    help_button(d)
    d.show_all()
    d.page.w[302].grab_focus()
    out = (d.page.text(302), kinds[max(0, d.page.w[301].get_active())]) if d.run() == tpl.OK else None
    d.destroy()
    return out


# ------------------------------------------------------------------ the text of a subtree
def report(key, depth=0, top=True):
    """Save Subtree As and Print Subtree: every key with its values, as the original writes them"""
    out = []
    path = '\\'.join(key.path().split('\\')[2:]) or key.name
    out.append('Key Name:          ' + path)
    out.append('Class Name:        <NO CLASS>')
    t = getattr(next((n for _p, n in key.nodes()), None), 'time', None) if isinstance(key, regedit.Both) else None
    if t:
        out.append('Last Write Time:   %s - %s' % (w2kui.win_date(t), short_time(t)))
    vals = [v for v in regedit.RegEdit._in_order(key.values()) if v.data is not None or v.type == 'REG_DWORD']
    for i, v in enumerate(vals):
        raw = raw_of(v)
        out += ['Value %d' % i, '  Name:            ' + (v.name or '<NO NAME>'), '  Type:            ' + (v.type if v.type in SHOWN else 'REG_UNKNOWN')]
        head = '  Data:            '
        if v.type in ('REG_SZ', 'REG_EXPAND_SZ'):
            out.append(head + (v.data or ''))
        elif v.type == 'REG_MULTI_SZ':
            out += [(' ' * len(head) if n else head) + s for n, s in enumerate(v.data or [''])]
        elif v.type == 'REG_DWORD':
            out.append(head + ('%#x' % struct.unpack('<I', raw)[0] if len(raw) == 4 else '<Invalid data>'))
        else:
            out += [head.rstrip()] + dump(raw, 1)
        out.append('')
    if not vals:
        out.append('')
    if depth < 60:
        for k in kids(key):
            out += report(k, depth + 1, False)
    return out if not top else '\n'.join(out) + '\n'


def short_time(t):
    import time
    return time.strftime('%I:%M %p', time.localtime(t)).lstrip('0')


# ------------------------------------------------------------------ Security > Permissions
RIGHTS = (('Query Value', 1), ('Set Value', 2), ('Create Subkey', 4), ('Enumerate Subkeys', 8), ('Notify', 0x10), ('Create Link', 0x20), ('Delete', 0x10000),
          ('Write DAC', 0x40000), ('Write Owner', 0x80000), ('Read Control', 0x20000))
READ, FULL = 0x20019, 0xf003f


def readable_by_all(fn):
    """May every account read this file: its own mode and the way to it"""
    try:
        if not os.stat(fn).st_mode & 0o004:
            return False
        d = os.path.dirname(os.path.abspath(fn))
        while True:
            if not os.stat(d).st_mode & 0o001:
                return False
            if d == '/':
                return True
            d = os.path.dirname(d)
    except OSError:
        return False


def access(key):
    """What really holds for a key: [(who, rights)], owner. What is kept in the user's own files can be changed by the user and by the
    system; what the running system says of itself can only be read here."""
    me = 'user:' + GLib.get_user_name()
    if not isinstance(key, regedit.Both):
        return [('Everyone', READ), ('group:sudo', READ)], 'group:sudo'
    own, mine = key.own, FULL
    if own is not None or key.parent is None or key.parent.parent is None:
        mine &= ~0x10000                                # a key of the system cannot be deleted
        if own is not None and own.values() and not isinstance(own, (regedit.EnvKey, regedit.RunKey, regedit.SettingsKey)):
            mine &= ~2                                  # nor its values be changed
    files = [os.path.join(hives.PFX, f) for f in {hives.HIVES[p.partition('\\')[0]] for p in key.places}]
    out = [('Everyone', READ)] if files and all(os.path.exists(f) and readable_by_all(f) for f in files) else []
    return out + [('group:sudo', mine), (me, mine)], me


def permissions(parent, key):
    import aclui
    import cplbase
    import w2kdlg
    S = w2kdlg.S
    who, owner = access(key)
    entries = [aclui.Entry(w, r) for w, r in who]
    w2kui.msgbox(parent, S('aclui', 16).replace('%1', key.name), 'Security', 'info')

    class Sheet(cplbase.Sheet):
        def on_apply(self):
            return True

        def on_ok(self):
            self.destroy()

    def sheet(title, up):
        s = Sheet(title, 'regedt32', parent=up, apply_cb=lambda *_: True)
        s.set_icon_list(w2kicons.window_icons('regedt32'))
        return s

    def words(r):
        return 'Full Control' if r & FULL == FULL else 'Read' if r == READ else 'Special'

    def view(up, e):
        """Permission Entry for: every right by its name"""
        s = sheet(S('aclui', 34).replace('%1', key.name), up)
        store = Gtk.ListStore(str, bool)
        for t, b in RIGHTS:
            store.append([t, bool(e.allow & b)])

        def box(_c):
            tv = Gtk.TreeView(model=store, headers_visible=False, enable_search=False)
            col = Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0)
            col.set_expand(True)
            tv.append_column(col)
            for n in (1, None):
                r = Gtk.CellRendererToggle(sensitive=False)
                col = Gtk.TreeViewColumn('', r, **({'active': n} if n else {}))
                col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
                col.set_fixed_width(w2kdlg.mx(32))
                tv.append_column(col)
            return cplbase.sunken(tv)
        p = w2kdlg.DlgPage('aclui', '106', custom={4004: box})
        p.hide(4012)
        p.text(4001, e.name)
        p.combo(4002, ['This key only' if not key.subkeys() else 'This key and subkeys'], 0)
        for c in (4000, 4002, 4003, 4009):
            p.sensitive(c, False)
        w2kdlg.add_page(s, p)
        w2kdlg.fit_sheet(s)
        s.show_all()

    def advanced():
        s = sheet(S('aclui', 33).replace('%1', key.name), main)
        store = Gtk.ListStore(object, object, str, str, str, str)
        for e in entries:
            store.append([e, aclui.picture(e.who), 'Allow', e.name, words(e.allow), 'This key and subkeys' if key.subkeys() else 'This key only'])
        tv = aclui.names_view(store, [('Type', 60), ('Name', 160), ('Permission', 110), ('Apply to', 110)])
        p = w2kdlg.DlgPage('aclui', '104', custom={2001: lambda _c: cplbase.sunken(tv)})
        for c in (2005, 2006, 2008):
            p.hide(c)
        for c in (2002, 2003):
            p.sensitive(c, False)
        p.w[2007].get_buffer().set_text(S('aclui', 66))

        def look(*_):
            m, it = tv.get_selection().get_selected()
            if it:
                view(s, m[it][0])
        p.click(2004, look)
        tv.connect('row-activated', look)
        tv.get_selection().select_path(0)
        w2kdlg.add_page(s, p)
        o = w2kdlg.DlgPage('aclui', '108', custom={5002: lambda _c: cplbase.sunken(aclui.names_view(Gtk.ListStore(str, object, str), [('Name', 0)]))})
        o.text(5001, aclui.shown(owner))
        o.hide(5003)
        for c in (5002, 5004, 5006):
            o.sensitive(c, False)
        w2kdlg.add_page(s, o)
        w2kdlg.fit_sheet(s)
        s.show_all()

    main = sheet(S('aclui', 32).replace('%1', key.name), parent)
    page = aclui.AclPage([('Read', READ), ('Full Control', FULL)], entries, 0, lambda: None, editable=False)
    for c, on in ((1005, True), (1006, any(words(e.allow) == 'Special' for e in entries))):
        w = page.outer.get(c)
        if w is not None and on:
            w.set_no_show_all(False)
            w.show()
    page.click(1005, advanced)
    w2kdlg.add_page(main, page)
    w2kdlg.fit_sheet(main)
    main.show_all()
    return main


# ------------------------------------------------------------------ the frame
class Glass:
    """The hourglass while something takes long"""

    def __init__(self, win, on=True):
        self.w = win.get_window() if on else None

    def __enter__(self):
        if self.w:
            self.w.set_cursor(Gdk.Cursor.new_from_name(self.w.get_display(), 'wait'))
            self.w.get_display().flush()

    def __exit__(self, *_):
        if self.w:
            self.w.set_cursor(None)


class Regedt32(Gtk.Window):
    def __init__(self):
        super().__init__(title=TITLE)
        w2kui.init_css()
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        self.set_icon_list(w2kicons.window_icons('regedt32'))
        self.icon_name = 'regedt32'
        self.query, self.finder, self.busy, self.fresh, self.watch = ('', False, False, True), None, False, 0, []
        self.read_settings()
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(vb)
        bar = Gtk.Box()
        self.sysicon = Gtk.EventBox()
        self.sysicon.add(w2kicons.image('regedt32'))
        self.sysicon.get_child().show()
        self.sysicon.set_no_show_all(True)
        self.sysicon.set_margin_start(2)
        self.sysicon.connect('button-press-event', self._sysicon)
        self.menubar = Gtk.MenuBar()
        self._menus()
        self.desk = mdi.Desk(self)
        self.maxed = mdi.MaxButtons(self.desk)
        bar.pack_start(self.sysicon, False, False, 0)
        bar.pack_start(self.menubar, True, True, 0)
        bar.pack_start(self.maxed, False, False, 2)
        vb.pack_start(bar, False, False, 0)
        fr = Gtk.Frame(shadow_type=Gtk.ShadowType.IN)
        fr.add(self.desk)
        vb.pack_start(fr, True, True, 0)
        self.connect('key-press-event', self._key)
        self.connect('delete-event', lambda *_: self.leave())
        self.root = regedit.build_root()
        vb.show_all()
        self._opened = False
        self.desk.connect('size-allocate', self._first)
        self.auto(self.set_['AutoRefresh'])

    def _first(self, *_):
        if not self._opened and self.desk.get_allocated_width() > 100:
            self._opened = True
            GLib.idle_add(lambda: (self.open_local(), False)[1])

    # ---- settings (regedt32.ini, the original's names)
    def read_settings(self):
        c = self.ini = configparser.ConfigParser(interpolation=None)
        c.optionxform = str
        try:
            c.read(FILE, encoding='utf-8')
        except (OSError, configparser.Error):
            pass
        s = c['Settings'] if c.has_section('Settings') else {}
        self.set_ = {k: s.get(k, d) == 'yes' for k, d in (('AutoRefresh', 'yes'), ('ReadOnly', 'no'), ('ConfirmOnDelete', 'yes'), ('SaveSettings', 'yes'))}

        def num(k, d):
            try:
                return int(s.get(k, d))
            except ValueError:
                return d
        self.set_default_size(max(200, num('Width', 600)), max(150, num('Height', 410)))
        if 'Left' in s and 'Top' in s:
            m, x, y = Gdk.Display.get_default(), num('Left', 0), num('Top', 0)
            areas = [m.get_monitor(i).get_workarea() for i in range(m.get_n_monitors())]
            if any(a.x - 8 <= x < a.x + a.width - 60 and a.y - 8 <= y < a.y + a.height - 30 for a in areas):
                self.move(x, y)
        if s.get('Maximized') == 'yes':
            self.maximize()
        self.face = {'Font': s.get('FaceName', 'Arial'), 'Size': num('Font', 10), 'Bold': s.get('Bold') == 'yes', 'Italic': s.get('Italic') == 'yes'}
        self.font = self.make_font()

    def make_font(self):
        f = Pango.FontDescription()
        f.set_family(self.face['Font'])
        f.set_absolute_size(self.face['Size'] * 96 // 72 * Pango.SCALE)
        f.set_weight(Pango.Weight.BOLD if self.face['Bold'] else Pango.Weight.NORMAL)
        f.set_style(Pango.Style.ITALIC if self.face['Italic'] else Pango.Style.NORMAL)
        return f

    def leave(self):
        """The settings are kept if Save Settings on Exit has its mark; the mark itself always"""
        yes = {True: 'yes', False: 'no'}
        if not self.ini.has_section('Settings'):
            self.ini.add_section('Settings')
        s = self.ini['Settings']
        if self.set_['SaveSettings']:
            for k, v in self.set_.items():
                s[k] = yes[v]
            s['Maximized'] = yes[bool(self.is_maximized())]
            if not self.is_maximized():
                (w, h), (x, y) = self.get_size(), self.get_position()
                s['Width'], s['Height'], s['Left'], s['Top'] = str(w), str(h), str(x), str(y)
            s['FaceName'], s['Font'], s['Bold'], s['Italic'] = self.face['Font'], str(self.face['Size']), yes[self.face['Bold']], yes[self.face['Italic']]
        s['SaveSettings'] = yes[self.set_['SaveSettings']]
        try:
            os.makedirs(os.path.dirname(FILE), exist_ok=True)
            with open(FILE + '.new', 'w', encoding='utf-8') as f:
                self.ini.write(f)
            os.replace(FILE + '.new', FILE)
        except OSError:
            pass
        self.destroy()
        return True

    # ---- windows
    def hive_root(self, name):
        return next(k for k in self.root.subkeys() if k.name == name)

    def hourglass(self, on=True):
        return Glass(self, on)

    @property
    def cur(self):
        """The Hive in front, or None"""
        return self.desk.active.hive if self.desk.active else None

    def open_local(self):
        """Registry > Open Local: the five windows of this computer"""
        if self.desk.kids:                              # they are there: the first one comes to the front
            return
        W, H = self.desk.size()
        with self.hourglass():
            for i, name in enumerate(ORDER):
                h = Hive(self, name)
                c = h.child = mdi.Child(self.desk, name + ' on Local Machine', 'regedt32', h.box)
                c.hive = h
                g = c.gesture = Gtk.GestureMultiPress.new(c)
                g.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
                g.set_button(0)
                g.connect('pressed', lambda *_a, c=c: self.desk.activate(c))
                self.desk.add_child(c, [22 * i, 22 * i, max(300, W * 4 // 5), max(180, H * 2 // 3)])
        self.cur.tree.grab_focus()

    def close_registry(self):
        """Registry > Close: all windows of this registry"""
        for c in list(self.desk.kids):
            self.desk.drop(c)
        self.arranged()

    def activated(self, child):
        f = self.get_focus()
        if f is None or not f.is_ancestor(child):
            child.hive.focus()
        self.retitle()

    def retitle(self):
        a = self.desk.active
        self.set_title('%s - [%s]' % (TITLE, a.title) if a and a.state == 'max' else TITLE)

    def arranged(self):
        big = bool(self.desk.active and self.desk.active.state == 'max')
        self.maxed.set_visible(big)
        self.sysicon.set_visible(big)
        self.maxed.queue_draw()
        self.retitle()

    def closable(self, _child):
        return False                                    # only all together, with Registry > Close

    def close_child(self, _child):
        pass

    def sysmenu(self, c):
        s = c.state
        return mmc.build_menu([('_Restore', lambda: c.set('normal' if s == 'max' else c.before), s != 'normal'), ('Mi_nimize', lambda: c.set('min'), s != 'min'),
                               ('Ma_ximize', lambda: c.set('max'), s != 'max'), mmc.SEP, ('_Close\tCtrl+F4', None, False), mmc.SEP,
                               ('Nex_t\tCtrl+F6', self.desk.next, len(self.desk.kids) > 1)])

    def _sysicon(self, _w, ev):
        import paneless_menu
        m = self.sysmenu(self.desk.active)
        m.attach_to_widget(self.sysicon, None)
        paneless_menu.popup_at(m, self.sysicon, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, ev)
        return True

    # ---- menus
    def _menus(self):
        for title, fill in (('_Registry', self.registry_items), ('_Edit', self.edit_items), ('_Tree', self.tree_items), ('_View', self.view_items),
                            ('_Security', self.security_items), ('_Options', self.option_items), ('_Window', self.window_items), ('_Help', self.help_items)):
            mi = Gtk.MenuItem.new_with_mnemonic(title)
            mi.fill = fill
            mi.set_submenu(Gtk.Menu())
            mi.get_submenu().append(Gtk.SeparatorMenuItem())
            mi.get_submenu().connect('show', self._fill)
            mi.connect('button-press-event', self._fill_all)
            self.menubar.append(mi)
        self.menubar.connect('button-press-event', self._fill_all)

    def _fill(self, m):
        self._fill_all()

    def _fill_all(self, *_):
        for mi in self.menubar.get_children():
            m = mi.get_submenu()
            if not m.get_visible():
                for c in m.get_children():
                    c.destroy()
                mmc.build_menu(mi.fill(), menu=m)
        return False

    def registry_items(self):
        h, ro = self.cur, self.set_['ReadOnly']
        there = h is not None
        return [('_Open Local', self.open_local, True), ('_Close', self.close_registry, there), mmc.SEP,
                ('_Load Hive...', None, False), ('_Unload Hive', None, False), ('R_estore...', self.restore, there and not ro),
                ('Sa_ve Key...', self.save_key, there), mmc.SEP, ('_Select Computer...', self.select_computer, True), mmc.SEP,
                ('_Print Subtree', self.print_subtree, there), ('P_rinter Setup...', self.printer_setup, True),
                ('Save Subtree _As...', self.save_subtree, there), mmc.SEP, ('E_xit', self.leave, True)]

    def edit_items(self):
        h, ro = self.cur, self.set_['ReadOnly']
        inside = h is not None and h.in_list()
        v = h.value() if inside else None
        r = h.tree.current() if h else None
        top = r is not None and r.up is None
        return [('Add _Key...', self.add_key, bool(r) and not ro and not (top and h.name in FIXED)),
                ('Add _Value...', self.add_value, bool(r) and not ro),
                ('_Delete\tDelete', self.delete, bool(h) and not ro and (v is not None if inside else not top)), mmc.SEP,
                ('_Binary...', lambda: self.edit(edit_binary), v is not None), ('_String....', lambda: self.edit(edit_string), v is not None),
                ('D_WORD...', lambda: self.edit(edit_dword), v is not None), ('_Multi String...', lambda: self.edit(edit_multi), v is not None)]

    def tree_items(self):
        h = self.cur
        r = h.tree.current() if h and not h.in_list() else None
        return [('E_xpand One Level\tplus', lambda: h.expand(), bool(r) and r.more and not r.open), ('Expand _Branch\tasterisk', lambda: h.expand(deep=True), bool(r) and r.more),
                ('Expand _All\tCtrl+asterisk', self.expand_all, bool(r)), ('_Collapse Branch\tminus', lambda: h.collapse(), bool(r) and r.open)]

    def view_items(self):
        h, auto = self.cur, self.set_['AutoRefresh']
        there, m = h is not None, h.mode if h else None

        def mode(name, label):
            return label, lambda *_: h.show_mode(name), there, 'radio-on' if m == name else 'radio'
        return [mode('both', 'Tree _and Data'), mode('tree', '_Tree Only'), mode('data', '_Data Only'), mmc.SEP,
                ('_Split', self.split, there and m == 'both'), mmc.SEP, ('Display _Binary Data', self.display_binary, there and h.in_list() and h.value() is not None), mmc.SEP,
                ('R_efresh All\tShift+F6', self.refresh_all, there and not auto), ('_Refresh Active\tF6', self.refresh_active, there and not auto), mmc.SEP,
                ('_Find Key...', self.find, there)]

    def security_items(self):
        return [('_Permissions...', self.security, self.cur is not None)]

    def option_items(self):
        def tick(label, name, on=True):
            return label, lambda v, n=name: self.option(n, v), on, 'check-on' if self.set_[name] else 'check'
        return [('_Font...', self.choose_font, True), mmc.SEP, tick('_Auto Refresh', 'AutoRefresh'), tick('_Read Only Mode', 'ReadOnly'),
                tick('_Confirm on Delete', 'ConfirmOnDelete', not self.set_['ReadOnly']), tick('_Save Settings on Exit', 'SaveSettings')]

    def window_items(self):
        d, n = self.desk, bool(self.desk.kids)
        items = [('_Cascade\tShift+F5', d.cascade, n), ('_Tile\tShift+F4', d.tile, n), ('Arrange _Icons', d.arrange, n)]
        return items + ([mmc.SEP] if n else []) + [('_%d %s' % (i + 1, c.title.replace('_', '__')), lambda _on, c=c: self._to(c), True,
                                                    'check-on' if c is d.active else 'check') for i, c in enumerate(d.kids)]

    def _to(self, c):
        self.desk.activate(c)
        if c.state == 'min':
            c.set(c.before)

    def help_items(self):
        return [('_Contents', show_help, True), mmc.SEP, ('_About Registry Editor...', self.about, True)]

    def option(self, name, on):
        self.set_[name] = on
        if name == 'AutoRefresh':
            self.auto(on)

    # ---- keys
    def _key(self, _w, ev):
        ctrl, shift, alt = (bool(ev.state & m) for m in (Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.MOD1_MASK))
        k, h = ev.keyval, self.cur
        if k in (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_F10) or alt:
            self._fill_all()
            return False
        if k == Gdk.KEY_F1:
            self.about() if shift else show_help()
            return True
        if k == Gdk.KEY_F4 and shift:
            self.desk.tile()
        elif k == Gdk.KEY_F5 and shift:
            self.desk.cascade()
        elif k in (Gdk.KEY_F6, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) and ctrl:
            self.desk.next(-1 if shift else 1)
        elif k == Gdk.KEY_F4 and ctrl:
            pass
        elif h is None:
            return False
        elif isinstance(self.get_focus(), Gtk.Paned):   # View > Split
            step = {Gdk.KEY_Left: -8, Gdk.KEY_Right: 8}.get(k)
            if step is None:
                return False
            h.box.set_position(max(0, min(h.box.get_position() + step, h.box.get_allocated_width() - 5)))
        elif k == Gdk.KEY_F6:
            if not self.set_['AutoRefresh']:
                self.refresh_all() if shift else self.refresh_active()
        elif k in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            h.focus(True)
        elif k in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
            self.press(self.edit_items()[2])
        elif k in (Gdk.KEY_Insert, Gdk.KEY_KP_Insert):
            self.press(self.edit_items()[1 if h.in_list() else 0])
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.edit() if h.in_list() else h.turn()
        elif h.in_list():
            return False
        elif k in (Gdk.KEY_plus, Gdk.KEY_KP_Add):
            h.expand()
        elif k in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            h.collapse()
        elif k in (Gdk.KEY_asterisk, Gdk.KEY_KP_Multiply) or ctrl and k == Gdk.KEY_8:
            self.expand_all() if ctrl else h.expand(deep=True)
        else:
            return False
        return True

    @staticmethod
    def press(item):
        if item[2]:
            item[1]()

    # ---- changes: everything is written by regedit.py's keys
    def _try(self, work, denied):
        """True if it was written; else the original's message"""
        self.busy = True
        try:
            with self.hourglass():
                work()
            return True
        except PermissionError:
            tell(self, denied, 'Access Denied')
        except OSError:
            tell(self, 'Registry Editor could not accomplish the requested operation.', 'Unknown Error')
        finally:
            GLib.timeout_add(1500, self._free)
        return False

    def _free(self):
        self.busy = False
        return False

    def add_key(self):
        h = self.cur
        r = h.tree.current()
        d = tpl.dlg(self, 'regedt32', 100)
        d.page.sensitive(106, False)                    # the class of a key: no program here has one
        help_button(d)
        d.show_all()
        d.page.w[104].grab_focus()
        name = None
        while d.run() == tpl.OK:
            t = d.page.text(104)
            if not t:
                tell(d, 'Registry Editor cannot create a key without a name. \n Please enter a key name.', 'Invalid Name')
            elif '\\' in t:
                tell(d, 'The key name specified is not valid. \n A key name cannot contain \\.', 'Invalid Name')
            elif any(k.name.lower() == t.lower() for k in r.key.subkeys()):
                warn(d, 'Registry Editor could not create the key. \n The key already exists.')
            else:
                name = t
                break
            d.page.w[104].grab_focus()
        d.destroy()
        if name and self._try(lambda: r.key.add_key(name), 'Registry Editor could not create the subkey. \nThe key currently selected does not give you access to create a subkey.'):
            i = h.again(r)
            h.expand(i)
            h.tree.pick(i)

    def add_value(self):
        h = self.cur
        got = add_dialog(self)
        if got is None:
            return
        name, kind = got
        if any(v.name.lower() == name.lower() and (v.data is not None or v.name) for v in h.key.values()):
            warn(self, 'Registry Editor could not create the value entry. \n The value entry already exists. \nPlease enter a new name.')
            return
        raw = EDITORS.get(kind, edit_binary)(self, b'')
        if raw is None:
            return
        v = regedit.Value(name, kind, data_of(kind, raw))

        def work():                                     # set_value also puts a variable or a start-up program at its real place
            h.key.values()
            h.key.set_value(v, v.data) if isinstance(h.key, regedit.Both) else h.key.add_value(v)
        if self._try(work, 'Registry Editor could not add the value entry. \nThe key currently selected does not give you access to create a value entry.'):
            h.values(name)

    def edit(self, editor=None):
        h = self.cur
        v = h.value() if h and h.in_list() else None
        if v is None:
            return
        if self.set_['ReadOnly']:
            warn(self, 'Registry Editor is operating in the Read Only Mode. \n Changes made to this value entry will not be saved in the registry.', 'Warning')
        old = raw_of(v)
        raw = (editor or EDITORS.get(v.type, edit_binary))(self, old)
        if raw is None or self.set_['ReadOnly'] or raw == old:
            return
        if self._try(lambda: h.key.set_value(v, data_of(v.type, raw)),
                     'Registry Editor could not save the value entry. \nThe key currently selected does not give you access to set a value entry.'):
            h.values(v.name)

    def delete(self):
        h = self.cur
        if h.in_list():
            v, i = h.value(), h.list.at()
            if self.set_['ConfirmOnDelete'] and ask(self, 'Registry Editor will delete the currently selected value entry. \n Do you want to continue the operation?', 'Warning') != 0:
                return
            if self._try(lambda: h.key.reset_value(v),
                         'Registry Editor could not delete the value entry. \nThe Key currently selected does not give you access to delete a value entry.'):
                h.key.invalidate()
                h.values()
                h.list.pick(min(i, len(h.list.store) - 1))
            return
        r = h.tree.current()
        if self.set_['ConfirmOnDelete'] and ask(self, 'Registry Editor will delete the currently selected key and all its subkeys. \n Do you want to continue the operation?', 'Warning') != 0:
            return
        if self._try(r.key.remove, 'Registry Editor could not delete the key currently selected. \n The key, or one of its subkeys does not give you DELETE access.'):
            h.again(r.up)
            h.tree.pick(min(self._row(h, r.up) + 1, len(h.tree.store) - 1) if r.up.more else self._row(h, r.up))

    @staticmethod
    def _row(h, r):
        return h.rows().index(r)

    # ---- tree, view
    def expand_all(self):
        h = self.cur
        here = h.path(h.key)
        with self.hourglass():
            top = Row(h.root)
            h.fill([top] + (h.below(top, True) if top.more else []))
        h.reveal(here)

    def split(self):
        """The bar goes with the arrow keys now; Enter keeps the place, Esc takes it back"""
        self.cur.box.emit('cycle-handle-focus', False)

    def display_binary(self):
        show_binary(self, self.cur.value())

    def refresh_active(self):
        with self.hourglass():
            hives.forget()
            self.root = regedit.build_root()
            self.cur.reload()

    def refresh_all(self):
        with self.hourglass():
            hives.forget()
            self.root = regedit.build_root()
            for c in self.desk.kids:
                c.hive.reload()

    def auto(self, on):
        """Auto Refresh: the files the registry is kept in are watched"""
        for m in self.watch:
            m.cancel()
        self.watch = []
        if not on:
            return
        names = [os.path.join(hives.PFX, f) for f in hives.HIVES.values()] + [regedit.EnvKey.FILE, regedit.RunKey.DIR,
                                                                              os.path.join(GLib.get_user_config_dir(), 'xfce4/xfconf/xfce-perchannel-xml')]
        for n in names:
            try:
                m = Gio.File.new_for_path(n).monitor(Gio.FileMonitorFlags.WATCH_MOVES, None)
            except GLib.Error:
                continue
            m.connect('changed', self._stale)
            self.watch.append(m)

    def _stale(self, *_):
        if self.fresh:
            GLib.source_remove(self.fresh)
        self.fresh = GLib.timeout_add(800, self._read_again)

    def _read_again(self):
        self.fresh = 0
        if self.busy or Gtk.grab_get_current() is not None or any(w.get_modal() and w.get_visible() for w in Gtk.Window.list_toplevels()):
            self.fresh = GLib.timeout_add(1500, self._read_again)       # not below somebody's hands
            return False

        def work():
            new = hives.read_all()
            GLib.idle_add(done, new)

        def done(new):
            if not self.desk.kids or self.busy:
                return False
            hives.take(new)
            self.root = regedit.build_root()
            for c in self.desk.kids:
                c.hive.reload()
            return False
        threading.Thread(target=work, daemon=True).start()
        return False

    # ---- find
    def find(self):
        """The common Find box: it stays open"""
        import w2kdlg
        if self.finder:
            self.finder.present()
            return
        d = self.finder = w2kdlg.dialog(self, 'comdlg32', 1540)
        d.set_modal(False)
        p = d.page
        p.hide(1038)
        text, whole, case, down = self.query
        p.text(1152, text)
        p.check(1040, whole)
        p.check(1041, case)
        p.check(1057 if down else 1056, True)

        def able(*_):
            p.sensitive(1, bool(p.text(1152)))

        def said(_d, r):
            if r != tpl.OK:
                self.finder = None
                d.destroy()
            elif p.text(1152):
                self.query = p.text(1152), p.check(1040), p.check(1041), p.check(1057)
                self.find_next(d)
        p.w[1152].connect('changed', able)
        p.w[1152].set_activates_default(True)
        d.set_default_response(tpl.OK)
        d.connect('response', said)
        d.show_all()
        able()
        p.w[1152].grab_focus()

    def find_next(self, d):
        h = self.cur
        if h is None:
            return
        text, whole, case, down = self.query
        flags = 0 if case else re.I
        want = re.compile(r'(?<!\w)%s(?!\w)' % re.escape(text) if whole else re.escape(text), flags)

        def after(k):
            """All keys behind k, as the tree lists them"""
            stack = [iter(kids(k))]
            while k is not h.root:
                sib = kids(k.parent)
                stack.insert(0, iter(sib[[s is k for s in sib].index(True) + 1:]))
                k = k.parent
            while stack:
                n = next(stack[-1], None)
                if n is None:
                    stack.pop()
                else:
                    yield n
                    stack.append(iter(kids(n)))

        def deep(k):
            for s in reversed(kids(k)):
                yield from deep(s)
            yield k

        def before(k):
            while k is not h.root:
                sib = kids(k.parent)
                for s in reversed(sib[:[s is k for s in sib].index(True)]):
                    yield from deep(s)
                k = k.parent
                yield k
        with self.hourglass(), Glass(d):
            hit = next((k for k in (after if down else before)(h.key) if want.search(k.name)), None)
        if hit is None:
            tell(d, 'Registry Editor cannot find the desired key', 'Warning')
        else:
            h.reveal(h.path(hit))

    # ---- files and printer
    def _file(self, save, title, filters, name=None):
        sys.path.append('/usr/lib/paneless-accessories')
        from w2k import filetools
        a = filetools.file_dialog(self, save, filters, title=title, name=name)
        return a.path if a else None

    def save_subtree(self):
        fn = self._file(True, 'Save As', [('Text files', ['*.txt']), ('All files', ['*'])])
        if not fn:
            return
        fn += '' if '.' in os.path.basename(fn) else '.txt'
        try:
            with self.hourglass():
                with open(fn, 'w', encoding='utf-8', newline='\r\n') as f:
                    f.write(report(self.cur.key))
        except OSError as e:
            import errno
            full = e.errno in (errno.ENOSPC, errno.EDQUOT)
            tell(self, 'Registry Editor could not save the subtree into a file.' + (' \nDelete some files from the disk and retry the operation.' if full else ''),
                 'Disk Full' if full else TITLE)

    def save_key(self):
        """Save Key: a file that Restore puts back (the format of registration files, as Registry Editor writes them)"""
        fn = self._file(True, 'Save Key', [('All files', ['*'])])
        if not fn:
            return
        try:
            with self.hourglass():
                regedit.save_file(fn, [self.cur.key])
        except OSError:
            tell(self, 'Registry Editor could not save the key. \nThe key currently selected is not accessible.')

    def restore(self):
        """The marked key becomes what the file holds"""
        h = self.cur
        r = h.tree.current()
        fn = self._file(False, 'Restore Key', [('All files', ['*'])])
        if not fn:
            return
        try:
            with open(fn, 'rb') as f:
                ops = [o for o in hives.parse(f.read()) if o[1]]
            top = ops[0][0]
            if any(p.lower() != top.lower() and not p.lower().startswith(top.lower() + '\\') for p, _w, _v in ops):
                raise ValueError
        except (OSError, ValueError, IndexError):
            tell(self, 'Registry Editor could not load the key. \n The file is not a valid registry file.', 'Invalid Registry File.')
            return
        if ask(self, 'Registry Editor will restore a key on top of the currently selected key. \n All value entries and subkeys of this key will be deleted.\n'
               ' Do you want to continue the operation?', 'Warning') != 0:
            return
        k = r.key

        def work():
            if not isinstance(k, regedit.Both) or r.up is None or k.own is not None and (k.own.values() or k.own.subkeys()):
                raise PermissionError                   # something of the system stands there
            to = k.place()
            regedit.write([(p, False, []) for p, _n in k.nodes()] + [(to + p[len(top):], True, v) for p, _w, v in ops])
        if self._try(work, 'The key cannot be restored; either you have insufficient privilege, or the key or one of its subkeys is in use by another process.'):
            k._sub = None
            k.invalidate()
            i = h.again(r)
            h.tree.pick(i)
            h.values()

    def print_subtree(self):
        import mmcprint
        k = self.cur.key
        mmcprint.print_text(self, TITLE, lambda: report(k))

    def printer_setup(self):
        try:
            subprocess.Popen(['control', 'printers'], start_new_session=True)
        except OSError:
            pass

    # ---- the rest
    def select_computer(self):
        import selcomp
        name = selcomp.net_dialog(self)
        if name is None:
            return
        if selcomp.is_local(name):
            self.open_local()
        else:
            warn(self, 'Registry Editor cannot connect to the remote machine', 'Server Unavailable')

    def security(self):
        permissions(self, self.cur.key)

    def choose_font(self):
        sys.path.append('/usr/lib/paneless-accessories')
        from w2k import fontdlg
        f = fontdlg.choose(self, self.face, effects=False)
        if f:
            self.face = {k: f[k] for k in ('Font', 'Size', 'Bold', 'Italic')}
            self.font = self.make_font()
            for c in self.desk.kids:
                c.hive.tree.set_font(self.font)
                c.hive.list.set_font(self.font)

    def about(self):
        try:
            subprocess.Popen(['winver', '--app', TITLE, '--icon', 'paneless-admin-regedt32'], start_new_session=True)
        except OSError:
            pass


def show_help(*_):
    try:
        subprocess.Popen(['paneless-help', 'regedt32.htm'], start_new_session=True)
    except OSError:
        pass


def main(*_args):
    win = Regedt32()
    win.connect('destroy', Gtk.main_quit)
    win.show_all()
    Gtk.main()
