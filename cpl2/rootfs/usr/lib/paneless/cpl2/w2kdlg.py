"""Win2K dialog templates -> GTK.

The original Windows 2000 DIALOG resources (desk.cpl, powercfg.cpl, timedate.cpl, ...) are shipped
as text (one control per line, geometry in dialog units) in /usr/share/paneless/cpl2/dlg/<module>/.
DlgPage lays every control out on a Gtk.Fixed exactly where Windows puts it: MS Shell Dlg 8 has
dialog base units 6 x 13 px, so x px = MulDiv(x, 6, 4) and y px = MulDiv(y, 13, 8), each number for itself
(a 252 x 218 DLU property page = 378 x 354 px, like the real one). Text, mnemonics, enabled state
and radio groups come from the template; applets attach behaviour by control id.
"""
import os
import re

from cplbase import Gtk, Gdk, GLib, Pango, SHARE, edge, fill, rgb, FACE, WINDOW, SELBG, SHADOW, DKSHADOW, HILIGHT, TEXT, GRAY, sunken

WS_VISIBLE, WS_DISABLED, WS_GROUP = 0x10000000, 0x08000000, 0x00020000
WS_BORDER, WS_VSCROLL, WS_HSCROLL = 0x00800000, 0x00200000, 0x00100000
COMBO_H = 21      # Win2K 8pt combo box selection field (font height 13 + 8)

_LINE = re.compile(r"^\s+(Link Window|\S+)\s+id=(\d+)\s+(-?\d+),\s*(-?\d+)\s+(\d+)x(\d+)\s+style=([0-9a-f]+) ex=([0-9a-f]+) '(.*)'\s*$")
_HEAD = re.compile(r"^DIALOG (-?\d+),(-?\d+) (\d+)x(\d+) style=([0-9a-f]+) title='(.*)' font=")


def mx(v):
    return (v * 6 + 2) // 4 if v >= 0 else -((-v * 6 + 2) // 4)


def my(v):
    return (v * 13 + 4) // 8 if v >= 0 else -((-v * 13 + 4) // 8)


def rect(x, y, w, h):
    return mx(x), my(y), mx(w), my(h)       # width and height are rounded by themselves: measured in real screenshots


# "MS Shell Dlg" is Microsoft Sans Serif in Windows 2000 (its buttons, tabs and texts have other letters than Tahoma); only templates
# with DS_SHELLFONT (0x48) get Tahoma. The page decides for itself, the first page also for the sheet's tabs and buttons.
FONT_CSS = b"""
.w2k-mssans, .w2k-mssans * { font-family: "PANELESS MS Shell Dlg", "Tahoma"; font-size: 8pt; }
.w2k-mssans .w2k-tahoma, .w2k-mssans .w2k-tahoma * { font-family: "Tahoma"; font-size: 8pt; }
/* the 13 x 13 box lies at the control's left edge, centred; the theme's 16 px picture was squeezed into low controls */
.paneless-dlgpage checkbutton > check, .paneless-dlgpage radiobutton > radio { min-width: 13px; min-height: 13px; margin: 0; padding: 0; }
/* the text of a combo box one can type in stands 1 px higher and further left than that of a drop-down list */
.paneless-dlgpage combobox entry.combo:not(.w2k-droplist) { min-height: 15px; padding: 2px 2px 4px 3px; }
.paneless-dlgpage entry:disabled { text-shadow: none; }
/* a list whose headings cannot be clicked: flat, 17 px, a grey and a white line below and between them; 2 px white above the first row */
.paneless-dlgpage treeview.w2k-flathead header button { min-height: 15px; padding: 0 6px 2px 1px; margin: -1px 0 2px 0; border: none; border-image: none; background-image: none;
  background-color: #d4d0c8; box-shadow: inset 0 -2px #808080, inset -2px 0 #808080, inset 0 -1px #ffffff, inset -1px 0 #ffffff; }
.paneless-dlgpage treeview.w2k-flathead header button:last-child { box-shadow: inset 0 -2px #808080, inset 0 -1px #ffffff; }
/* a drop-down list with the focus: blue field, white text, 1 px inside the frame */
.paneless-dlgpage combobox entry.combo.w2k-droplist.w2k-lit { background-color: #0a246a; color: #ffffff;
  box-shadow: inset 3px 3px #ffffff, inset -1px -3px #ffffff, inset 2px 2px #404040, inset 0 -2px #d4d0c8, inset 1px 1px #808080, inset 0 -1px #ffffff; }
""" + b''.join(b'.paneless-dlgpage entry.w2k-high%d { padding: 0 3px %dpx 1px; min-height: 0; }\n' % (n, n) for n in range(2, 13)) + b"""
/* a read-only edit field without a border: plain text at the top left corner of its rectangle, which can be selected and copied */
.paneless-dlgpage entry.w2k-bare, .paneless-dlgpage entry.w2k-bare:focus,
.paneless-dlgpage textview.w2k-bare, .paneless-dlgpage textview.w2k-bare > text { border: none; border-image: none; background: none; box-shadow: none; min-height: 0; }
""" + b''.join(b'.paneless-dlgpage entry.w2k-bare%d { padding: 0 0 %dpx 0; }\n' % (n, n) for n in range(0, 21)) + b"""
.paneless-dlgpage entry.w2k-buddy { padding-right: 17px; }
/* a read-only field with an edge is grey, as USER32 paints it (WM_CTLCOLORSTATIC) */
.paneless-dlgpage entry.w2k-readonly, .paneless-dlgpage textview.w2k-readonly, .paneless-dlgpage textview.w2k-readonly > text { background-color: #d4d0c8; }
.paneless-dlgpage checkbutton > check:disabled, .paneless-dlgpage radiobutton > radio:disabled { -gtk-icon-shadow: none; }
/* the theme leaves 1 px below every button; in a template the button fills its rectangle (75 x 23), the text stays where it was */
.paneless-dlgpage button.paneless-button { margin-bottom: 0; padding-bottom: 1px; }
"""


def _box_css():
    out = []
    for node, on, off in (('check', 'checked', 'unchecked'), ('radio', 'selected', 'unselected')):
        for state, name in ((':checked', on), (':not(:checked)', off), (':indeterminate', 'mixed')):
            for dis in ('', '-insensitive'):
                pic = '%s/img/dlg-%s-%s%s' % (SHARE, node, name, dis)
                out.append('.paneless-dlgpage %sbutton > %s%s%s { -gtk-icon-source: -gtk-scaled(url("%s.png"), url("%s@2.png")); }' % (
                    node, node, state, ':disabled' if dis else '', pic, pic))
    return '\n'.join(out).encode()


def _load_font_css():
    screen = Gdk.Screen.get_default()
    if screen is not None:
        prov = Gtk.CssProvider()
        prov.load_from_data(FONT_CSS + _box_css())
        Gtk.StyleContext.add_provider_for_screen(screen, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


_load_font_css()


def unescape(s):
    return s.replace('\\r\\n', '\n').replace('\\n', '\n').replace('\\t', '\t').replace("\\'", "'")


def mnemonic(s):
    """Win32 '&File' / '&&' -> GTK '_File' / '&' (and escape literal underscores)."""
    out, i = [], 0
    s = s.replace('_', '__')
    while i < len(s):
        c = s[i]
        if c == '&':
            if i + 1 < len(s) and s[i + 1] == '&':
                out.append('&'); i += 2; continue
            out.append('_'); i += 1; continue
        out.append(c); i += 1
    return ''.join(out)


def plain(s):
    return mnemonic(s).replace('__', '\x00').replace('_', '').replace('\x00', '_')


class Ctrl:
    def __init__(self, cls, cid, x, y, w, h, style, ex, text):
        self.cls, self.id = cls, int(cid)
        if self.id >= 0xFFFF:
            self.id = -1
        self.x, self.y, self.w, self.h = x, y, w, h
        self.style, self.ex, self.text = style, ex, unescape(text)

    @property
    def visible(self):
        return bool(self.style & WS_VISIBLE)

    @property
    def kind(self):
        return self.style & 0xF

    def px(self):
        return rect(self.x, self.y, self.w, self.h)


class Head(tuple):
    """(width, height, title) of a template, and its style"""
    style = 0


def load(module, dlg_id):
    path = os.path.join(SHARE, 'dlg', module, 'DIALOG_%s.txt' % dlg_id)
    head, ctrls = None, []
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            m = _HEAD.match(line)
            if m:
                head = Head((int(m.group(3)), int(m.group(4)), m.group(6).replace('&&', '&')))
                head.style = int(m.group(5), 16)
                continue
            m = _LINE.match(line.rstrip('\n'))
            if m:
                ctrls.append(Ctrl(m.group(1), m.group(2), int(m.group(3)), int(m.group(4)), int(m.group(5)),
                                  int(m.group(6)), int(m.group(7), 16), int(m.group(8), 16), m.group(9)))
    return head, ctrls


_strings = {}


def strings(module):
    if module not in _strings:
        t = {}
        try:
            with open(os.path.join(SHARE, 'dlg', module, 'strings.txt'), encoding='utf-8', errors='replace') as f:
                for line in f:
                    m = re.match(r'\s*(\d+) (.*)$', line.rstrip('\n'))
                    if m:
                        t[int(m.group(1))] = unescape(m.group(2))
        except OSError:
            pass
        _strings[module] = t
    return _strings[module]


def S(module, sid, default=''):
    return strings(module).get(sid, default)


# ----------------------------------------------------------------------------- custom controls
import paneless_a11y as a11y                  # noqa: E402  names for screen readers


class UpDown(Gtk.DrawingArea):
    """msctls_updown32: two stacked Win2K scroll-arrow buttons."""

    def __init__(self, cb, picker=False):
        super().__init__()
        self.picker = picker                        # the up-down of a time field: its lower arrow stands 1 px higher (measured)
        self.cb, self.pressed = cb, None
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', self.release)
        self._rep = None
        a11y.items(self, self.names, lambda key: self.cb(1 if key == 'up' else -1), 'panel')

    def names(self):
        W, h = self.get_allocated_width(), self.get_allocated_height() // 2
        off = 'p' if self.is_sensitive() else 'pd'
        return [a11y.item('up', 'push button', 'Up', 0, 0, W, h, off), a11y.item('down', 'push button', 'Down', 0, h, W, h, off)]

    def draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        h1 = H // 2
        fill(cr, 0, 0, W, H, FACE)
        for i, (y, hh) in enumerate(((0, h1), (H - h1, h1))):         # an odd row stays empty between the two
            edge(cr, 0, y, W, hh, 'pressed' if self.pressed == i else 'raised')
            n = 2 if hh < 14 else 3                                  # rows of the arrow: 3 + 1 pixels in low buttons
            off = 1 if self.pressed == i else 0
            ax, ay = min((W - 3) // 2, 6) + 1 + off if n == 2 else W // 2 + off, y + ((hh - 1) // 2 if n == 2 else (hh - n) // 2) + off
            ay -= i == 1 and self.picker
            for d, col in ((0, TEXT),) if self.get_sensitive() else ((1, HILIGHT), (0, SHADOW)):
                for k in range(n):
                    half = k if i == 0 else n - 1 - k
                    fill(cr, ax - half + d, ay + k + d, 2 * half + 1, 1, col)
        return True

    def press(self, w, ev):
        self.pressed = 0 if ev.y < self.get_allocated_height() / 2 else 1
        self.queue_draw()
        self.cb(1 if self.pressed == 0 else -1)
        self._rep = GLib.timeout_add(400, self.repeat)
        return True

    def repeat(self):
        if self.pressed is None:
            return False
        self.cb(1 if self.pressed == 0 else -1)
        self._rep = GLib.timeout_add(60, self.repeat)
        return False

    def release(self, *_):
        self.pressed = None
        self.queue_draw()
        return True


class GroupBox(Gtk.DrawingArea):
    """BS_GROUPBOX as Win2K draws it: etched frame whose top edge runs through the middle of the
    caption (font height / 2), caption at x+9 with the face colour behind it."""

    def __init__(self, text):
        super().__init__()
        self.set_has_window(False)      # else it covers the controls listed before it and takes their clicks
        self.text = text or ''
        self.connect('draw', self.draw)
        a11y.live(self, lambda: ('panel', self.text, ''))

    def set_text(self, t):
        self.text = t
        self.queue_draw()
        return t

    def leave_out(self, cr, W, H, top):
        """A check box, radio button or text on the top edge paints its own background: no line behind it, over its
        whole width ("Run the program as the following user:")."""
        up, me = self.get_parent(), self.get_allocation()
        for c in up.get_children() if up is not None else ():
            if not (isinstance(c, (Gtk.CheckButton, Gtk.Label)) and c.get_visible()):
                continue
            r = c.get_allocation()
            x, y = r.x - me.x, r.y - me.y
            if y <= top < y + r.height and x < W and x + r.width > 0:
                cr.set_fill_rule(1)                 # even-odd: everything but the control
                cr.rectangle(0, 0, W, H)
                cr.rectangle(x, y, r.width, r.height)
                cr.clip()
        cr.new_path()

    def draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        lay = self.create_pango_layout(self.text)
        tw, th = lay.get_pixel_size()
        top = 6 if self.text or H > 12 else 0       # half a letter also without a caption (low ones are separators)
        cr.save()
        self.leave_out(cr, W, H, top)
        edge(cr, 0, top, W, H - top, 'etched')
        if self.text:
            fill(cr, 7, 0, tw + 4, th, FACE)        # inside the clip: a blank caption with a check box on top of it (rastls 1000)
        cr.restore()
        if self.text.strip():
            st = self.get_style_context()
            col = st.get_color(st.get_state())
            cr.set_source_rgba(col.red, col.green, col.blue, col.alpha)
            cr.move_to(9, 0)
            from gi.repository import PangoCairo
            PangoCairo.show_layout(cr, lay)
        return False


from gi.repository import GObject  # noqa: E402
try:
    import paneless_helpbtn   # Win2K "?" caption button + What's This? (helpbtn/)
except ImportError:
    paneless_helpbtn = None


def has_context_help(module, dlg_id):
    """DS_CONTEXTHELP in the Win2K dialog template's style: the caption gets "?"."""
    try:
        with open(os.path.join(SHARE, 'dlg', module, 'DIALOG_%s.txt' % dlg_id), encoding='utf-8', errors='replace') as f:
            for line in f:
                m = _HEAD.match(line)
                if m:
                    return bool(int(m.group(5), 16) & 0x2000)
    except OSError:
        pass
    return False


class Trackbar(Gtk.DrawingArea):
    """msctls_trackbar32 drawn like Win2K: 4-px sunken channel, 11 x 21 pointed thumb, ticks below.
    API like Gtk.Range: get_value / set_value / set_range / get_adjustment, signal 'value-changed'."""
    __gsignals__ = {'value-changed': (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, ticks=True):
        super().__init__()
        self.adj = Gtk.Adjustment(value=0, lower=0, upper=10, step_increment=1, page_increment=1)
        self.adj.connect('value-changed', lambda *_: (self.queue_draw(), self.emit('value-changed')))
        self.adj.connect('changed', lambda *_: self.queue_draw())
        self.ticks, self.tick_freq, self.drag = ticks, 1, False
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', lambda *_: setattr(self, 'drag', False) or True)
        self.connect('motion-notify-event', self.motion)
        self.connect('key-press-event', self.key)
        a11y.slider(self, None, lambda: (self.adj.get_value(), self.adj.get_lower(), self.adj.get_upper()))

    def get_adjustment(self):
        return self.adj

    def get_value(self):
        return self.adj.get_value()

    def set_value(self, v):
        self.adj.set_value(max(self.adj.get_lower(), min(self.adj.get_upper(), round(v))))

    def set_range(self, lo, hi):
        self.adj.set_lower(lo); self.adj.set_upper(hi)

    def set_increments(self, step, page):
        self.adj.set_step_increment(step); self.adj.set_page_increment(page)

    def set_draw_value(self, *_):
        pass

    def set_round_digits(self, *_):
        pass

    def _x(self, v):
        W = self.get_allocated_width()
        lo, hi = self.adj.get_lower(), self.adj.get_upper()
        return 13 + (W - 27) * ((v - lo) / float(hi - lo) if hi > lo else 0)

    def _v(self, x):
        W = self.get_allocated_width()
        lo, hi = self.adj.get_lower(), self.adj.get_upper()
        return lo + (x - 13) / float(max(1, W - 27)) * (hi - lo)

    def draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        top = 2                                     # thumb, channel and ticks hang on the control's top edge
        edge(cr, 8, top + 7, W - 16, 4, 'sunken')
        fill(cr, 10, top + 9, W - 20, 1, FACE)
        lo, hi = self.adj.get_lower(), self.adj.get_upper()
        tick = TEXT if self.get_sensitive() else GRAY
        if self.ticks and hi > lo:
            v = lo
            while v <= hi + 1e-9:
                x = int(round(self._x(v)))
                fill(cr, x, top + 22, 1, 4 if v in (lo, hi) else 3, tick)
                v += self.tick_freq
        x = int(round(self._x(self.adj.get_value()))) - 5
        y = top
        F, Wt, L, Sh, Dk = FACE, HILIGHT, FACE, SHADOW, DKSHADOW
        fill(cr, x, y, 11, 16, F)
        for i in range(4):
            fill(cr, x + 1 + i, y + 16 + i, 9 - 2 * i, 1, F)
        fill(cr, x, y, 10, 1, Wt); fill(cr, x, y, 1, 16, Wt)                       # light top/left
        fill(cr, x + 10, y, 1, 16, Dk); fill(cr, x + 9, y + 1, 1, 15, Sh)          # dark right
        for i in range(4):                                                         # pointed bottom
            fill(cr, x + 1 + i, y + 16 + i, 1, 1, Wt)
            fill(cr, x + 9 - i, y + 16 + i, 1, 1, Dk)
            fill(cr, x + 8 - i, y + 16 + i, 1, 1, Sh)
        fill(cr, x + 5, y + 20, 1, 1, Dk)
        if self.has_visible_focus():
            cr.set_source_rgb(0, 0, 0); cr.set_line_width(1); cr.set_dash([1, 1])
            cr.rectangle(0.5, 0.5, W - 1, H - 1); cr.stroke()
        return True

    def press(self, w, ev):
        self.grab_focus()
        x = self._x(self.adj.get_value())
        if abs(ev.x - x) <= 6:
            self.drag = True
        else:
            self.set_value(self.adj.get_value() + (self.adj.get_page_increment() * (1 if ev.x > x else -1)))
        return True

    def motion(self, w, ev):
        if self.drag:
            self.set_value(self._v(ev.x))
        return True

    def key(self, w, ev):
        d = {Gdk.KEY_Left: -1, Gdk.KEY_Up: -1, Gdk.KEY_Right: 1, Gdk.KEY_Down: 1}.get(ev.keyval)      # as TB_LINEUP/DOWN
        page = {Gdk.KEY_Page_Up: -1, Gdk.KEY_Page_Down: 1}.get(ev.keyval)
        if d or page:
            self.set_value(self.adj.get_value() + (d * self.adj.get_step_increment() if d else page * self.adj.get_page_increment()))
            return True
        if ev.keyval in (Gdk.KEY_Home, Gdk.KEY_End):
            self.set_value(self.adj.get_lower() if ev.keyval == Gdk.KEY_Home else self.adj.get_upper())
            return True
        return False


class Etched(Gtk.DrawingArea):
    """SS_ETCHEDHORZ / SS_ETCHEDFRAME / SS_SUNKEN / black frames."""

    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.connect('draw', self.draw)
        a11y.decor(self)

    def draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        if self.kind == 'horz':
            fill(cr, 0, 0, W, 1, SHADOW); fill(cr, 0, 1, W, 1, HILIGHT)
        elif self.kind == 'vert':
            fill(cr, 0, 0, 1, H, SHADOW); fill(cr, 1, 0, 1, H, HILIGHT)
        elif self.kind == 'frame':
            edge(cr, 0, 0, W, H, 'etched')
        elif self.kind == 'sunken':
            edge(cr, 0, 0, W, H, 'thin')
        elif self.kind == 'black':
            fill(cr, 0, 0, W, H, (0, 0, 0))
        elif self.kind == 'blackframe':
            rgb(cr, (0, 0, 0)); cr.rectangle(0.5, 0.5, W - 1, H - 1); cr.set_line_width(1); cr.stroke()
        return True


def white_box(draw_cb=None, edge_kind='sunken'):
    """A drawing area with a Win2K client edge; draw_cb(cr, x, y, w, h) paints the inside."""
    da = Gtk.DrawingArea()

    def draw(w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        if draw_cb:
            cr.save(); cr.rectangle(2, 2, W - 4, H - 4); cr.clip()
            draw_cb(cr, 2, 2, W - 4, H - 4)
            cr.restore()
        if edge_kind:
            edge(cr, 0, 0, W, H, edge_kind)
        return True
    da.connect('draw', draw)
    return da


# ----------------------------------------------------------------------------- the page
def focus_of(widget):
    """What the keyboard goes to: a combo box hands it to its field."""
    return widget.get_child() if isinstance(widget, Gtk.ComboBox) and widget.get_has_entry() else widget


def list_key(ent, ev, cb):
    """A drop-down list without an edit field: arrows, Home, End and the first letter choose, F4 and Alt+Down open it."""
    m, n = cb.get_model(), cb.get_active()
    count = m.iter_n_children(None) if m else 0
    alt = ev.state & Gdk.ModifierType.MOD1_MASK
    if ev.keyval == Gdk.KEY_F4 or alt and ev.keyval in (Gdk.KEY_Down, Gdk.KEY_Up):
        cb.popup()
        return True
    if alt or ev.state & Gdk.ModifierType.CONTROL_MASK or not count:
        return False
    to = {Gdk.KEY_Down: n + 1, Gdk.KEY_Right: n + 1, Gdk.KEY_Up: n - 1, Gdk.KEY_Left: n - 1, Gdk.KEY_Home: 0, Gdk.KEY_End: count - 1}.get(ev.keyval)
    if to is None:
        ch = chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower()
        if not ch.isprintable():
            return False
        col = cb.get_entry_text_column()
        hits = [i for i in range(count) if (m[i][col] or '').lower().startswith(ch)]
        to = next((i for i in hits if i > n), hits[0] if hits else n)
    cb.set_active(max(0, min(count - 1, to)))
    ent.select_region(0, -1)
    return True


def list_click(ent, ev, cb):
    """A click anywhere on the field opens the list, as on its arrow. Not before the button comes up: that would close it again."""
    if ev.button != 1:
        return False
    if ev.type == Gdk.EventType.BUTTON_PRESS:
        ent.grab_focus()
        ent.select_region(0, -1)
        ent._w2k_down = not cb.props.popup_shown
    elif ev.type == Gdk.EventType.BUTTON_RELEASE and getattr(ent, '_w2k_down', False):
        ent._w2k_down = False
        GLib.idle_add(lambda: cb.popup() and False)
    return True


def list_pointer(ent, ev=None, *_):
    """An arrow over the field, not GTK's text pointer, which it sets again with every change of state"""
    if isinstance(ev, Gdk.Event):
        ent._w2k_win = ev.window
    if getattr(ent, '_w2k_win', None) is not None:
        ent._w2k_win.set_cursor(None)
    return False


def list_only(cb):
    """Make a combo box with a field a drop-down list: nothing to type, but reached and used by keyboard (list_key) and mouse"""
    ent = cb.get_child()
    ent.set_editable(False)
    ent.connect('button-press-event', list_click, cb)
    ent.connect('button-release-event', list_click, cb)
    ent.connect_after('enter-notify-event', list_pointer)
    ent.connect('motion-notify-event', list_pointer)
    ent.connect_after('state-flags-changed', list_pointer)
    cb.connect('notify::popup-shown', lambda c, _p: (ent.select_region(0, 0 if c.props.popup_shown else -1),     # no blue in the field while the list is open
                                                     GLib.idle_add(list_pointer, ent)))
    ent.connect('focus-in-event', lambda e, _ev: GLib.idle_add(list_pointer, e) and False)
    ent.connect('key-press-event', list_key, cb)
    ent.connect('focus-in-event', lambda e, _ev: GLib.idle_add(lambda: (e.has_focus() and e.select_region(0, -1), False)[1]) and False)
    ent.connect('focus-out-event', lambda e, _ev: e.select_region(0, 0))        # blue only while the keyboard is there
    ent.set_activates_default(True)
    cb._w2k_list = True


def only_text(w):
    """A text that can be copied, but has no place in the order of the Tab key"""
    if getattr(w, '_w2k_text', False):
        return True
    if isinstance(w, Gtk.Entry):                                 # a read-only edit field without a frame
        return not w.get_editable() and not w.get_has_frame()
    return isinstance(w, Gtk.Label) and w.get_selectable() and '<a' not in (w.get_label() or '')


class DlgPage(Gtk.Fixed):
    """One Win2K dialog (or property page) from its template.

    custom: {id: callable(ctrl) -> Gtk.Widget}  replaces a control (custom classes, icons, bitmaps)
    self.w[id]     the interactive widget (Entry, ComboBoxText, CheckButton, TreeView, Scale, ...)
    self.outer[id] the widget actually placed (e.g. the scrolled window around a list)
    """

    def __init__(self, module, dlg_id, custom=None, skip=()):
        super().__init__()
        head, self.ctrls = load(module, dlg_id) if isinstance(dlg_id, (str, int)) else dlg_id      # (Head, controls): made by the program (Office's Options)
        self.dw, self.dh, self.title = head
        self.font_class = 'w2k-tahoma' if head.style & 0x48 == 0x48 else 'w2k-mssans'
        self.get_style_context().add_class(self.font_class)
        self.module = module
        self.dlg_id = dlg_id             # Win2K template ID: What's This? texts by control ID (whatsthis/)
        self.get_style_context().add_class('paneless-dlgpage')
        self.w, self.outer, self.ctrl = {}, {}, {}
        self.set_size_request(mx(self.dw), my(self.dh))
        custom = custom or {}
        radio_group, last_label = None, None
        near = None                             # the text before a field is its name, also a text of size 0 x 0 (as Windows' own Active Accessibility does it)
        prev = None
        for c in self.ctrls:
            if c.id in skip:
                continue
            if (not c.visible or (c.cls == 'STATIC' and 0 in c.px()[2:])) and c.id not in custom:     # 0x0: a name for screen readers only
                near = plain(c.text) if c.visible and c.cls == 'STATIC' and c.text.strip() else near
                prev = c
                continue
            x, y, w, h = c.px()
            widget = outer = None
            if c.id in custom and c.id != -1:
                outer = custom[c.id](c)
                widget = outer
            else:
                widget, outer = self.make(c, prev)
            if outer is None:
                prev = c
                continue
            # radio groups: WS_GROUP or any non-radio control starts a new group
            if isinstance(widget, Gtk.RadioButton):
                if radio_group is not None and not (c.style & WS_GROUP):
                    widget.join_group(radio_group)
                else:
                    radio_group = widget
            elif c.style & WS_GROUP:
                radio_group = None
            if c.style & WS_DISABLED and c.id not in custom:
                outer.set_sensitive(False)
            if c.cls == 'COMBOBOX' and not (c.id in custom):
                h = COMBO_H
            if getattr(outer, '_fixed_h', None):
                h = outer._fixed_h
            w = getattr(outer, '_fixed_w', w)
            outer.set_size_request(max(1, w), max(1, h))
            outer._w2k_rect = (x, y, max(1, w), max(1, h))
            self.put(outer, x, y)
            if c.id != -1:
                self.w[c.id], self.outer[c.id], self.ctrl[c.id] = widget, outer, c
            if isinstance(widget, GroupBox):
                near = widget.text.strip() or near
            elif isinstance(widget, Gtk.Label):
                near = widget if widget.get_text().strip() else near
            elif isinstance(widget, Gtk.CheckButton):
                near = plain(c.text).strip() or near
            elif near is not None and widget is not None and not isinstance(widget, (Gtk.Button, Gtk.Image, Etched, UpDown)):
                for w_ in {widget, focus_of(widget)}:
                    a11y.label(w_, near)
            # mnemonic labels point at the next focusable control
            if last_label is not None and widget is not None and not isinstance(widget, Gtk.Label) \
                    and (focus_of(widget).get_can_focus() or getattr(widget, '_w2k_letter', False)):    # _w2k_letter: hands the focus on itself
                last_label.set_mnemonic_widget(focus_of(widget))
                last_label = None
            if isinstance(widget, Gtk.Label) and '_' in (widget.get_label() or ''):
                last_label = widget
            # UDS_AUTOBUDDY + UDS_ALIGNRIGHT/LEFT: the up-down moves inside its buddy edit, which shrinks
            if c.cls.upper() == 'MSCTLS_UPDOWN32' and c.style & 0x20 and c.style & 0xC and prev is not None \
                    and prev.id in self.outer:
                bx, by, bw, bh = self.outer[prev.id]._w2k_rect
                uw = min(w, 16)
                if c.style & 0x4:                                # inside the edit's sunken edge: the edit keeps its width (measured)
                    uw = min(uw, 15)
                    Gtk.Fixed.remove(self, outer); self.put(outer, x, y)       # above the edit; a page may have a remove() of its own (Sharing lost its page that way)
                    self.move_ctrl(c.id, bx + bw - uw - 2, by + 2, uw, bh - 4)
                    self.outer[prev.id].set_margin_end(0)
                    self.outer[prev.id].get_style_context().add_class('w2k-buddy')
                else:
                    self.move_ctrl(c.id, bx, by, uw, bh)
                    self.move_ctrl(prev.id, x=bx + uw, w=bw - uw)
            prev = c

    def do_focus(self, direction):
        """Tab goes through the controls in the order of the template, as in Windows; GTK would go by their places.  What an applet
        has added comes after the control above it."""
        if direction in (Gtk.DirectionType.TAB_FORWARD, Gtk.DirectionType.TAB_BACKWARD):
            kids = self.get_children()
            at = lambda w: (self.child_get_property(w, 'y'), self.child_get_property(w, 'x'))
            chain = [self.outer[c.id] for c in self.ctrls if c.id in self.outer and self.outer[c.id] in kids]
            chain = [w for w in chain if not only_text(w)]
            for w in sorted((k for k in kids if k not in chain and not only_text(k)), key=at):
                before = [i for i, o in enumerate(chain) if at(o) <= at(w)]
                chain.insert(before[-1] + 1 if before else 0, w)
            self.set_focus_chain(chain)
        return Gtk.Fixed.do_focus(self, direction)

    # -- exact Win2K geometry: every control gets its template rectangle, whatever GTK's minimum
    def do_get_preferred_width(self):
        w = mx(self.dw)
        return w, w

    def do_get_preferred_height(self):
        h = my(self.dh) - self.less
        return h, h

    def do_size_allocate(self, alloc):
        self.set_allocation(alloc)
        for child in self.get_children():
            if not child.get_visible():
                continue
            child.get_preferred_size()
            r = getattr(child, '_w2k_rect', None)
            if r is None:
                x = self.child_get_property(child, 'x'); y = self.child_get_property(child, 'y')
                mw, nw = child.get_preferred_width(); mh, nh = child.get_preferred_height()
                r = (x, y, nw, nh)
            a = Gdk.Rectangle()
            a.x, a.y, a.width, a.height = alloc.x + r[0], alloc.y + r[1], r[2], r[3]
            child.size_allocate(a)

    less = 0

    def make_lower(self, n):
        """a box that is n px lower than its template"""
        self.less = n
        self.set_size_request(mx(self.dw), my(self.dh) - n)

    def move_ctrl(self, cid, x=None, y=None, w=None, h=None):
        o = self.outer[cid]
        r = list(o._w2k_rect)
        for i, v in enumerate((x, y, w, h)):
            if v is not None:
                r[i] = v
        o._w2k_rect = tuple(r)
        self.move(o, r[0], r[1])
        o.set_size_request(r[2], r[3])

    # -- factory
    def make(self, c, prev):
        x, y, w, h = c.px()
        cls, k = c.cls.upper(), c.kind
        if cls == 'BUTTON':
            if k == 7:                                              # BS_GROUPBOX
                g = GroupBox(plain(c.text))
                return g, g
            if k in (2, 3, 5, 6) and c.style & 0x1000:              # BS_PUSHLIKE: toggle button
                b = Gtk.ToggleButton.new_with_mnemonic(mnemonic(c.text.strip()))
                b.get_style_context().add_class('paneless-button')
                return b, b
            if k in (2, 3, 5, 6):                                    # check boxes
                b = Gtk.CheckButton.new_with_mnemonic(mnemonic(c.text.rstrip()))
                self.wrap_label(b, w, h)
                return b, b
            if k in (4, 9):                                          # radio buttons
                b = Gtk.RadioButton.new_with_mnemonic(None, mnemonic(c.text.rstrip()))
                self.wrap_label(b, w, h)
                return b, b
            b = Gtk.Button.new_with_mnemonic(mnemonic(c.text))
            b.get_style_context().add_class('paneless-button')
            b.set_can_default(True)                                # the button with the focus gets the black frame, as in Windows
            b.set_sensitive(False)                                 # until an applet connects it
            b._w2k_inert = True
            return b, b
        if cls == 'STATIC':
            ss = c.style & 0x1F
            if ss in (0, 1, 2, 0xB, 0xC):                             # text
                if not c.text and not (c.ex & 0x1000):
                    l = Gtk.Label(xalign=0.0, yalign=0.0)
                else:
                    l = Gtk.Label(xalign=(0.0, 0.5, 1.0)[ss] if ss < 3 else 0.0, yalign=0.0)
                    if c.style & 0x80:                               # SS_NOPREFIX
                        l.set_text(c.text)
                    else:
                        l.set_text_with_mnemonic(mnemonic(c.text))
                if ss < 3:
                    l.set_justify((Gtk.Justification.LEFT, Gtk.Justification.CENTER, Gtk.Justification.RIGHT)[ss])
                if h > 21 or '\n' in c.text or w < 1:
                    l.set_line_wrap(True)
                    l.set_line_wrap_mode(Pango.WrapMode.WORD)
                    l.set_max_width_chars(1)
                else:
                    l.set_ellipsize(Pango.EllipsizeMode.NONE)
                if 12 < h < 22:                                      # one line: the shadow of a greyed text ends with the control, as in Windows
                    l.connect('draw', lambda _l, cr, h=h: cr.rectangle(-9, 0, 9999, h) or cr.clip())
                return l, l
            if ss == 0x10:
                e = Etched('horz' if h <= w else 'vert')
                return e, e
            if ss == 0x11:
                e = Etched('vert'); return e, e
            if ss == 0x12:
                e = Etched('frame'); return e, e
            if ss in (4, 5, 6, 7, 8, 9) and c.style & 0x1000 and min(w, h) <= 2:   # 1-px sunken rect or frame = etched rule
                e = Etched('horz' if h <= w else 'vert'); e._fixed_h = 2 if h <= w else None; return e, e
            if ss in (4, 7):
                e = Etched('black' if ss == 4 else 'blackframe'); return e, e
            if ss == 3:                                              # SS_ICON: '#N' = this module's icon N
                img = Gtk.Image()
                if c.text.startswith('#') and c.text[1:].isdigit():
                    from cplbase import surface
                    sz = 16 if w <= 20 and h <= 20 and c.w < 16 else 32
                    sf = surface('%s-%s-%d' % (self.module, c.text[1:], sz), 'ico')
                    if sf is not None:
                        img.set_from_surface(sf)
                        img.set_halign(Gtk.Align.START); img.set_valign(Gtk.Align.START)
                        img._fixed_w = img._fixed_h = sz                 # the control takes the icon's size (a narrower one cut its left edge off)
                return img, img
            if ss == 0xE:
                img = Gtk.Image(); return img, img
            e = Etched('sunken' if c.style & 0x1000 else 'none'); return e, e
        if cls == 'EDIT':
            if c.style & 0x4:                                        # ES_MULTILINE
                tv = Gtk.TextView()
                tv.set_wrap_mode(Gtk.WrapMode.WORD)
                tv.set_editable(not (c.style & 0x800))
                framed = c.style & WS_BORDER or c.ex & 0x20200
                if c.style & 0x800:
                    tv.get_style_context().add_class('w2k-readonly')
                if c.style & 0x800 and not framed:                         # no edge: plain text that can be copied
                    tv.set_cursor_visible(False)
                    tv.get_style_context().add_class('w2k-bare')
                    sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.NONE)
                    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC if c.style & WS_VSCROLL else Gtk.PolicyType.NEVER)
                    sw.add(tv)
                    sw._w2k_text = True
                    return tv, sw
                sw = sunken(tv)
                sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC if c.style & WS_VSCROLL else Gtk.PolicyType.NEVER)
                return tv, sw
            e = Gtk.Entry()
            e.set_has_frame(bool(c.style & WS_BORDER or c.ex & 0x200))
            e.set_width_chars(1)
            if c.style & 0x800:                                      # ES_READONLY
                e.set_editable(False)
                if e.get_has_frame():
                    e.get_style_context().add_class('w2k-readonly')
            if c.style & 0x20:                                       # ES_PASSWORD
                e.set_visibility(False)
            if c.style & 0x2000:                                     # ES_NUMBER
                e.set_input_purpose(Gtk.InputPurpose.DIGITS)
            e.set_alignment(1.0 if c.style & 0x2 else 0.5 if c.style & 0x1 else 0.0)
            if not e.get_has_frame() and c.style & 0x800:
                e.get_style_context().add_class('w2k-bare')
                e.get_style_context().add_class('w2k-bare%d' % min(20, max(0, h - 13)))
            elif 2 <= h - 19 <= 12:                                  # a higher edit keeps its text at the top
                e.get_style_context().add_class('w2k-high%d' % (h - 19))
            return e, e
        if cls == 'COMBOBOX':
            # every Win2K combo is a sunken white field + arrow button: GTK's entry combo draws exactly
            # that; drop-down lists (CBS_DROPDOWNLIST) just make the field read-only
            cb = Gtk.ComboBoxText.new_with_entry()
            ent = cb.get_child()
            ent.set_width_chars(1)
            if (c.style & 3) == 3:
                ent.set_editable(False)
                list_only(cb)
                cb._w2k_list = True
                ent.get_style_context().add_class('w2k-droplist')
                light_up(cb, ent)
            cb.set_popup_fixed_width(True) if hasattr(cb, 'set_popup_fixed_width') else None

            def one_stop(w):                    # Tab stops once at a combo, not again at its arrow
                if isinstance(w, Gtk.ToggleButton):
                    w.set_can_focus(False)
                elif isinstance(w, Gtk.Container):
                    w.forall(one_stop)
            cb.forall(one_stop)
            cb.connect('notify::popup-shown', lambda w, _p: None if w.get_property('popup-shown') else ent.grab_focus())
            return cb, cb
        if cls in ('LISTBOX', 'SYSLISTVIEW32', 'SYSTREEVIEW32'):
            store = Gtk.ListStore(str, str, object)
            tv = Gtk.TreeView(model=store)
            tv.set_headers_visible(cls == 'SYSLISTVIEW32' and (c.style & 3) == 1 and not (c.style & 0x4000))
            tv.set_enable_search(False)
            col = Gtk.TreeViewColumn()
            pr = Gtk.CellRendererPixbuf(); tr = Gtk.CellRendererText()
            col.pack_start(pr, False); col.pack_start(tr, True)
            col.add_attribute(pr, 'icon-name', 0); col.add_attribute(tr, 'text', 1)
            tv.append_column(col)
            sw = sunken(tv)
            sw.set_policy(Gtk.PolicyType.AUTOMATIC if c.style & WS_HSCROLL or cls != 'LISTBOX' else Gtk.PolicyType.NEVER,
                          Gtk.PolicyType.ALWAYS if (cls == 'LISTBOX' and c.style & 0x1000) else Gtk.PolicyType.AUTOMATIC)
            return tv, sw
        if cls == 'MSCTLS_TRACKBAR32':
            tb = Trackbar(ticks=not (c.style & 0x10))
            return tb, tb
        if cls == 'MSCTLS_UPDOWN32':
            ud = UpDown(lambda d: None)
            if not c.style & 0xC:
                ud._fixed_w = max(w, 16)                             # never narrower than a scroll bar
            return ud, ud
        if cls == 'MSCTLS_PROGRESS32':
            pb = Gtk.ProgressBar(); return pb, pb
        # unknown / custom window class: an empty client-edge box
        b = white_box(None, 'sunken' if (c.ex & 0x200 or c.style & WS_BORDER) else None)
        return b, b

    @staticmethod
    def wrap_label(b, w, h):
        lab = b.get_child()
        if isinstance(lab, Gtk.Label):
            lab.set_xalign(0.0)
            if h < 16 and h & 1:
                lab.set_margin_bottom(1)                            # GTK rounds the half pixel down, Windows up
            if h > 17:
                lab.set_line_wrap(True)
                lab.set_max_width_chars(1)

    # -- helpers for applets
    def on(self, cid, signal, cb):
        w = self.w.get(cid)
        if w is None:
            return None
        if getattr(w, '_w2k_inert', False):
            w.set_sensitive(not (self.ctrl[cid].style & WS_DISABLED))
            w._w2k_inert = False
        return w.connect(signal, cb)

    def click(self, cid, cb):
        return self.on(cid, 'clicked', lambda *_: cb())

    def text(self, cid, s=None):
        w = self.w.get(cid)
        if w is None:
            return ''
        if isinstance(w, GroupBox):
            return w.set_text(s) if s is not None else w.text
        if s is None:
            if isinstance(w, Gtk.Entry):
                return w.get_text()
            if isinstance(w, Gtk.Label):
                return w.get_text()
            if isinstance(w, Gtk.Frame):
                return w.get_label() or ''
            if isinstance(w, Gtk.ComboBox):
                return w.get_active_text() if isinstance(w, Gtk.ComboBoxText) else ''
            return ''
        if isinstance(w, Gtk.Frame):
            w.set_label(s)
        elif isinstance(w, (Gtk.Entry, Gtk.Label)):
            w.set_text(s)
        elif isinstance(w, Gtk.Button):
            w.set_label(s)
        return s

    def combo(self, cid, items, active=None):
        """Fill a combo with [(id, text)] or [text]."""
        cb = self.w.get(cid)
        if cb is None:
            return None
        cb.remove_all()
        for it in items:
            if isinstance(it, tuple):
                cb.append(str(it[0]), it[1])
            else:
                cb.append(it, it)
        if active is not None:
            if not cb.set_active_id(str(active)):
                cb.set_active(0 if items else -1)
        return cb

    def check(self, cid, value=None):
        w = self.w.get(cid)
        if w is None:
            return False
        if value is None:
            return w.get_active()
        w.set_active(bool(value))
        return value

    def sensitive(self, cid, on):
        o = self.outer.get(cid)
        if o is not None:
            o.set_sensitive(on)

    def hide(self, cid):
        o = self.outer.get(cid)
        if o is not None:
            o.set_no_show_all(True)
            o.hide()

    def icon(self, cid, name, folder='ico'):
        """Put an original Win2K icon/bitmap (cpl2 share) into an SS_ICON / SS_BITMAP static."""
        from cplbase import surface
        w = self.w.get(cid)
        s = surface(name, folder)
        if isinstance(w, Gtk.Image) and s is not None:
            w.set_from_surface(s)
            w.set_halign(Gtk.Align.START); w.set_valign(Gtk.Align.START)

    def updown(self, cid, entry_id, lo, hi, cb=None, wrap=False, fmt='%d'):
        """Bind an up-down control to its buddy edit (numeric)."""
        ud, e = self.w.get(cid), self.w.get(entry_id)
        if ud is None or e is None:
            return

        def step(d):
            try:
                v = int(e.get_text() or lo)
            except ValueError:
                v = lo
            v += d
            if v > hi:
                v = lo if wrap else hi
            if v < lo:
                v = hi if wrap else lo
            e.set_text(fmt % v)
            if cb:
                cb(v)
        ud.cb = step
        c = self.ctrl.get(cid)
        if c is not None and c.style & 0x20:                    # UDS_ARROWKEYS: Up and Down in the box count, too
            def key(w, ev):
                d = {Gdk.KEY_Up: 1, Gdk.KEY_KP_Up: 1, Gdk.KEY_Down: -1, Gdk.KEY_KP_Down: -1}.get(ev.keyval)
                if d and w.get_sensitive() and not ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
                    step(d)
                    w.select_region(0, -1)
                    return True
                return False
            e.connect('key-press-event', key)
            e.set_activates_default(True)       # Enter is OK: the keys/ module leaves a field alone that has a handler of its own

    def watch(self, cb, ids=None):
        """Call cb() (usually sheet.changed) when any interactive control changes."""
        for cid, w in self.w.items():
            if ids is not None and cid not in ids:
                continue
            if isinstance(w, Gtk.ToggleButton):
                w.connect('toggled', lambda *_: cb())
            elif isinstance(w, Gtk.ComboBox):
                w.connect('changed', lambda *_: cb())
            elif isinstance(w, Gtk.Entry):
                w.connect('changed', lambda *_: cb())
            elif isinstance(w, Gtk.Range):
                w.connect('value-changed', lambda *_: cb())


def light_up(cb, ent):
    """The focus is on the field or the arrow button of such a list: the whole field shows it"""
    parts = [ent]

    def look(*_):
        c = ent.get_style_context()
        (c.add_class if any(p.has_focus() for p in parts) else c.remove_class)('w2k-lit')

    def find(w):
        if isinstance(w, Gtk.ToggleButton):
            parts.append(w)
        elif isinstance(w, Gtk.Container):
            w.forall(find)
    cb.forall(find)
    for p in parts:
        p.connect('notify::has-focus', look)


def add_page(sheet, page, title=None):
    """Add a DlgPage to a framework Sheet with Win2K page metrics (no extra GTK border)."""
    pages = sheet.__dict__.setdefault('_w2k_pages', [])
    pages.append(page)
    font = min(p.font_class for p in pages)                  # one page without DS_SHELLFONT: the whole sheet in MS Sans Serif (System, Display)
    for w in [sheet] + pages:
        for old in ('w2k-tahoma', 'w2k-mssans'):
            w.get_style_context().remove_class(old)
        w.get_style_context().add_class(font)
        w.font_class = font
    box = sheet.page(title or page.title.strip(), page)
    lab = sheet.notebook.get_tab_label(box)
    if isinstance(lab, Gtk.Label):
        lab.set_xalign(0.0)                                 # short names stand at the left of the narrowest tab (42 px)
    box.set_border_width(0)
    page.set_margin_start(3); page.set_margin_end(1)       # page sits 4 px inside the tab control
    page.set_margin_top(1); page.set_margin_bottom(3)
    page.set_valign(Gtk.Align.START); page.set_halign(Gtk.Align.START)
    return page


def dialog(parent, module, dlg_id, title=None, buttons=(('OK', Gtk.ResponseType.OK), ('Cancel', Gtk.ResponseType.CANCEL)),
           custom=None, button_ids=None):
    """A modal Win2K dialog from a template whose OK/Cancel are template controls (IDOK=1, IDCANCEL=2)."""
    page = DlgPage(module, dlg_id, custom=custom)
    d = Gtk.Dialog(title=title or page.title, transient_for=parent, modal=True)
    d.set_resizable(False)
    d.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    area = d.get_content_area()
    area.set_border_width(0)
    area.pack_start(page, False, False, 0)
    for cid, resp in ((1, Gtk.ResponseType.OK), (2, Gtk.ResponseType.CANCEL)):
        if cid in page.w and isinstance(page.w[cid], Gtk.Button):
            page.on(cid, 'clicked', lambda b, r=resp: d.response(r))
            if page.ctrl[cid].kind == 1:                     # BS_DEFPUSHBUTTON: black ring, Enter
                page.w[cid].set_can_default(True)
                page.w[cid].grab_default()
    bar = d.get_action_area()                                # GTK's own button row is empty here: its margins made every box 10 px too tall
    d.connect('show', lambda w: None if bar.get_children() else bar.hide())
    d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
    if paneless_helpbtn and has_context_help(module, dlg_id):
        paneless_helpbtn.enable(d)   # Win2K: "? X"
    buttons = [w for c, w in page.w.items() if isinstance(w, Gtk.Button) and page.ctrl[c].kind in (0, 1)]
    if buttons and not any(page.ctrl[c].kind == 1 for c in page.w if isinstance(page.w[c], Gtk.Button)) and len(buttons) == 1:
        buttons[0].set_can_default(True)                     # the only button has the focus and with it the black ring
        buttons[0].grab_default()
    if not getattr(parent, '_keys', True):                   # opened with the mouse: no dotted rectangle before a key is pressed
        d.connect('map', lambda w: w.set_focus_visible(False))
    d.page = page
    return d


def fit_sheet(sheet, page_w=None):
    """Win2K property-sheet metrics around template pages: tab control = page + 4 px each side,
    6 px from the window border (7 above; marco's frame adds the rest), no minimum width.
    A 252 x 218 page gives the real 404 x 448 window."""
    if page_w is None:
        page_w = max((p.get_size_request()[0] for p in sheet.notebook.get_children()), default=378)
    pages = getattr(sheet, '_w2k_pages', [])
    for p in pages:                                          # every page is as large as the largest: what lies below a small one's edge is seen
        p.set_size_request(max(q.get_size_request()[0] for q in pages), max(q.get_size_request()[1] for q in pages))
    sheet.notebook.set_size_request(page_w + 8, -1)
    box = sheet.get_child()
    box.set_border_width(5)
    box.set_margin_start(1); box.set_margin_end(1); box.set_margin_top(2); box.set_margin_bottom(1)
    if sheet.notebook.get_n_pages() == 1:                    # the lower tabs give the row its height: a single tab made it 1 px too low
        sheet.notebook.get_tab_label(sheet.notebook.get_nth_page(0)).set_margin_bottom(1)
    for b in (sheet.ok, sheet.cancel, sheet.apply):          # 50 x 14 DLU
        b.set_size_request(75, 24)                           # draws 23 rows, like Win2K's
        b.get_style_context().add_class('paneless-cpl2-sized')


def debug_overflow(sheet):
    """PANELESS_CPL2_DEBUG=1: report template controls whose GTK minimum size exceeds the Win2K rectangle."""
    if not os.environ.get('PANELESS_CPL2_DEBUG'):
        return
    import sys
    print('notebook pref', sheet.notebook.get_preferred_width(), sheet.notebook.get_preferred_height(), file=sys.stderr)
    for page in sheet.notebook.get_children():
        print('page', getattr(page, 'title', page), page.get_preferred_width(), page.get_preferred_height(), file=sys.stderr)
        if not isinstance(page, DlgPage):
            continue
        for cid, o in page.outer.items():
            c = page.ctrl[cid]
            x, y, w, h = c.px()
            mw, nw = o.get_preferred_width()
            mh, nh = o.get_preferred_height()
            if mw > w + 1 or mh > h + 1:
                print('overflow %s/%s id=%d %s want %dx%d have %dx%d' % (page.module, page.title, cid, c.cls, mw, mh, w, h),
                      file=sys.stderr)
