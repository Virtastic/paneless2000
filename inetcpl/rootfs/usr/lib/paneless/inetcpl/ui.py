"""Controls for the Internet Options dialogs, on top of the cpl2 dialog framework (w2kdlg / cplbase).

A dialog is a Python list of controls in Windows dialog units; Page puts them where Windows does.
"""
import os
import sys

import w2kdlg
from cplbase import Gtk, Gdk, GLib, Pango, cairo, edge, fill, rgb, scale_factor, FACE, WINDOW, SELBG, sunken
from gi.repository import GdkPixbuf, PangoCairo

try:
    import paneless_helpbtn
except ImportError:
    paneless_helpbtn = None

SHARE = os.environ.get('PANELESS_INETCPL_SHARE', '/usr/share/paneless/inetcpl')
VIS, GRP, DIS = 0x50000000, 0x00020000, 0x08000000


# ----------------------------------------------------------------------------- control list
def _c(cls, cid, x, y, w, h, style, text='', ex=0):
    return w2kdlg.Ctrl(cls, cid, x, y, w, h, VIS | style, ex, text)


def text(x, y, w, h, s, cid=-1):
    return _c('STATIC', cid, x, y, w, h, GRP, s)


def icon(x, y, name, cid=-1):
    return _c('STATIC', cid, x, y, 21, 20, 3, '@' + name)


def group(x, y, w, h, s, cid=-1):
    return _c('BUTTON', cid, x, y, w, h, 7, s)


def push(cid, x, y, w, h, s):
    return _c('BUTTON', cid, x, y, w, h, 0, s)


def check(cid, x, y, w, h, s):
    return _c('BUTTON', cid, x, y, w, h, 3, s)


def radio(cid, x, y, w, h, s, first=False):
    return _c('BUTTON', cid, x, y, w, h, 9 | (GRP if first else 0), s)


def edit(cid, x, y, w, h, number=False, password=False, multi=False, readonly=False):
    st = 0x00810080 | (0x2000 if number else 0) | (0x20 if password else 0) | (0x200004 if multi else 0) | (0x800 if readonly else 0)
    return _c('EDIT', cid, x, y, w, h, st)


def updown(cid, x, y, w, h):
    return _c('MSCTLS_UPDOWN32', cid, x, y, w, h, 0x36)


def combo(cid, x, y, w):
    return _c('COMBOBOX', cid, x, y, w, 60, 0x00210003)


def listbox(cid, x, y, w, h):
    return _c('LISTBOX', cid, x, y, w, h, 0x00a10001)


def trackbar(cid, x, y, w, h):
    return _c('MSCTLS_TRACKBAR32', cid, x, y, w, h, 1)


def custom(cid, x, y, w, h):
    return _c('CUSTOM', cid, x, y, w, h, 0)


# ----------------------------------------------------------------------------- icons
def surface(name, size=32):
    sf = scale_factor()
    base = os.path.join(SHARE, 'ico', '%s-%d' % (name, size))
    try:
        if sf >= 2 and os.path.exists(base + '@2.png'):
            pb = GdkPixbuf.Pixbuf.new_from_file(base + '@2.png')
        else:
            pb = GdkPixbuf.Pixbuf.new_from_file(base + '.png')
            if sf >= 2:
                pb = pb.scale_simple(size * sf, size * sf, GdkPixbuf.InterpType.NEAREST)
    except GLib.Error:
        return None
    return Gdk.cairo_surface_create_from_pixbuf(pb, sf, None)


def draw_icon(cr, name, x, y, size=32):
    s = surface(name, size)
    if s is not None:
        cr.set_source_surface(s, x, y)
        cr.paint()


# ----------------------------------------------------------------------------- page and dialog
_DIALOGS = {}
_load = w2kdlg.load


def _load_ours(module, dlg_id):
    return _DIALOGS[dlg_id] if module == 'inetcpl' else _load(module, dlg_id)


w2kdlg.load = _load_ours


class Page(w2kdlg.DlgPage):
    """One dialog or property page from a control list."""

    def __init__(self, name, title, w, h, ctrls, custom=None):
        head = w2kdlg.Head((w, h, title))
        head.style = 0x48                                         # every dialog of inetcplc.dll has 0xC8: Tahoma
        _DIALOGS[name] = (head, ctrls)
        super().__init__('inetcpl', name, custom=custom)
        for w in self.w.values():
            if isinstance(w, Gtk.Entry):
                w.set_activates_default(True)                 # Enter in a text box presses OK
            elif isinstance(w, Gtk.ComboBox) and getattr(w, '_w2k_list', False):
                w.get_child().connect('button-press-event', self._drop, w)      # a click anywhere opens the list, not only the arrow

    @staticmethod
    def _drop(_entry, ev, cb):
        if ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS:
            cb.grab_focus()
            GLib.idle_add(cb.popup)
        return ev.button == 1

    def make(self, c, prev):
        if c.cls == 'STATIC' and c.kind == 3 and c.text.startswith('@'):
            img = Gtk.Image()
            img.set_halign(Gtk.Align.START)
            img.set_valign(Gtk.Align.START)
            s = surface(c.text[1:])
            if s is not None:
                img.set_from_surface(s)
            return img, img
        return super().make(c, prev)

    def set_icon(self, cid, name):
        s = surface(name)
        if s is not None:
            self.w[cid].set_from_surface(s)

    def help(self, texts):
        """{control id: What's This? text}"""
        if paneless_helpbtn:
            for cid, t in texts.items():
                if cid in self.outer:
                    paneless_helpbtn.set_help(self.outer[cid], t)
                    paneless_helpbtn.set_help(self.w[cid], t)


def plain_content(d, area):
    """No empty button row below the content: our buttons are part of it."""
    acts = d.get_action_area()
    for w in (acts, acts.get_parent()):
        if w is not None and w is not area:
            w.set_no_show_all(True)
            w.hide()


def dialog(parent, page, title=None):
    """A modal dialog around a Page; its buttons 1 and 2 are OK and Cancel."""
    d = Gtk.Dialog(title=title or page.title, transient_for=parent, modal=True)
    d.set_resizable(False)
    d.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    area = d.get_content_area()
    area.set_border_width(0)
    area.set_spacing(0)
    plain_content(d, area)
    area.pack_start(page, False, False, 0)
    for cid, resp in ((1, Gtk.ResponseType.OK), (2, Gtk.ResponseType.CANCEL)):
        if cid in page.w:
            page.on(cid, 'clicked', lambda b, r=resp: d.response(r))
    if 1 in page.w:
        page.w[1].set_can_default(True)
        d.set_default(page.w[1])
    d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
    if paneless_helpbtn:
        paneless_helpbtn.enable(d)
    d.page = page
    return d


def run(d, accept=None):
    """Run a dialog. accept() may return False to keep it open. True if OK was chosen."""
    d.show_all()
    while True:
        ok = d.run() == Gtk.ResponseType.OK
        if not ok or accept is None or accept() is not False:
            break
    d.destroy()
    return ok


def box(parent, s, buttons, kind, title=None, extra=None):
    """A Windows message box: 32 px icon, text, 75 x 23 buttons centred below. Returns the button's label."""
    d = Gtk.Dialog(title=title or (parent.get_title() if parent else 'Internet Options'), transient_for=parent, modal=True)
    d.set_resizable(False)
    d.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    d.set_position(Gtk.WindowPosition.CENTER_ON_PARENT if parent else Gtk.WindowPosition.CENTER)
    d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
    area = d.get_content_area()
    area.set_border_width(0)
    area.set_spacing(0)
    plain_content(d, area)
    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    col.set_border_width(11)
    top = Gtk.Box(spacing=12)
    img = Gtk.Image.new_from_icon_name({Gtk.MessageType.WARNING: 'dialog-warning', Gtk.MessageType.QUESTION: 'dialog-question',
                                        Gtk.MessageType.ERROR: 'dialog-error'}.get(kind, 'dialog-information'), Gtk.IconSize.DIALOG)
    img.set_pixel_size(32)
    img.set_valign(Gtk.Align.START)
    top.pack_start(img, False, False, 0)
    words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    words.set_valign(Gtk.Align.CENTER)
    lab = Gtk.Label(label=s, xalign=0.0)
    lab.set_line_wrap(True)
    lab.set_max_width_chars(64)
    words.pack_start(lab, False, False, 0)
    if extra is not None:
        words.pack_start(extra, False, False, 0)
    top.pack_start(words, True, True, 0)
    col.pack_start(top, False, False, 0)
    row = Gtk.Box(spacing=6)
    row.set_halign(Gtk.Align.CENTER)
    for n, b in enumerate(buttons):
        w = Gtk.Button.new_with_mnemonic(b)
        w.get_style_context().add_class('paneless-button')
        w.get_style_context().add_class('paneless-cpl2-sized')
        w.set_size_request(75, 23)
        w.connect('clicked', lambda _w, n=n: d.response(n))
        row.pack_start(w, False, False, 0)
        if n == 0:
            first = w
    first.set_can_default(True)
    d.set_default(first)
    col.pack_start(row, False, False, 0)
    area.pack_start(col, False, False, 0)
    d.show_all()
    first.grab_focus()
    r = d.run()
    d.destroy()
    return buttons[r if 0 <= r < len(buttons) else -1].replace('_', '')


OK, OK_CANCEL, YES_NO = ('OK',), ('OK', 'Cancel'), ('_Yes', '_No')


def ask(parent, s, buttons=OK_CANCEL, kind=Gtk.MessageType.QUESTION, title=None, extra=None):
    return box(parent, s, buttons, kind, title, extra) in ('OK', 'Yes')


def tell(parent, s, kind=Gtk.MessageType.INFO, title=None):
    box(parent, s, OK, kind, title)


# ----------------------------------------------------------------------------- colour button
class Swatch(Gtk.Button):
    """A push button showing a colour; opens the colour chooser."""

    def __init__(self, color='#000000'):
        super().__init__()
        self.get_style_context().add_class('paneless-button')
        self.color = color
        da = Gtk.DrawingArea()
        da.connect('draw', self.paint)
        self.add(da)
        self.connect('clicked', self.pick)

    def set(self, color):
        self.color = color
        self.queue_draw()

    def paint(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        c = Gdk.RGBA()
        c.parse(self.color if self.get_sensitive() else '#d4d0c8')
        fill(cr, 2, 1, W - 4, H - 2, (0, 0, 0) if self.get_sensitive() else (128, 128, 128))
        cr.set_source_rgb(c.red, c.green, c.blue)
        cr.rectangle(3, 2, W - 6, H - 4)
        cr.fill()
        return True

    def pick(self, *_):
        c = Gdk.RGBA()
        c.parse(self.color)
        try:                        # the common Color dialog (accessories2/, comdlg32 CHOOSECOLOR), else GTK's own
            if '/usr/lib/paneless-accessories' not in sys.path:
                sys.path.append('/usr/lib/paneless-accessories')
            from w2k.colordlg import ColorDialog
            d = ColorDialog(self.get_toplevel(), (c.red, c.green, c.blue))
        except Exception as e:
            print('paneless-inetcpl: Color dialog: %s' % e, file=sys.stderr)
            d = None
        if d is not None:
            v = d.run()
            if v is not None:
                self.set('#%02x%02x%02x' % tuple(int(round(x * 255)) for x in v))
            return
        d = Gtk.ColorChooserDialog(title='Color', transient_for=self.get_toplevel())
        d.set_property('use-alpha', False)
        d.set_rgba(c)
        if d.run() == Gtk.ResponseType.OK:
            c = d.get_rgba()
            self.set('#%02x%02x%02x' % tuple(int(round(v * 255)) for v in (c.red, c.green, c.blue)))
        d.destroy()


# ----------------------------------------------------------------------------- vertical slider
class VTrackbar(Gtk.DrawingArea):
    """The security level slider: channel, ticks on both sides, flat 21 x 11 thumb. 0 is the top."""

    def __init__(self, steps, on_change):
        super().__init__()
        self.steps, self.value, self.on_change, self.drag = steps, 0, on_change, False
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('draw', self.paint)
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', lambda *_: setattr(self, 'drag', False) or True)
        self.connect('motion-notify-event', self.motion)
        self.connect('key-press-event', self.key)
        self.connect('focus-in-event', lambda *_: self.queue_draw())
        self.connect('focus-out-event', lambda *_: self.queue_draw())

    def _y(self, v):
        return int(round(8 + (self.get_allocated_height() - 17) * v / float(self.steps - 1)))

    def set_value(self, v, tell=False):
        v = max(0, min(self.steps - 1, int(v)))
        if v != self.value:
            self.value = v
            self.queue_draw()
            if tell:
                self.on_change(v)

    def paint(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        cx = W // 2
        edge(cr, cx - 2, 3, 4, H - 6, 'sunken')
        for i in range(self.steps):
            y = self._y(i)
            fill(cr, cx - 16, y, 4, 1, (0, 0, 0))
            fill(cr, cx + 12, y, 4, 1, (0, 0, 0))
        y = self._y(self.value) - 5
        fill(cr, cx - 10, y, 21, 11, FACE)
        edge(cr, cx - 10, y, 21, 11, 'raised')
        if self.has_focus():
            cr.set_source_rgb(0, 0, 0)
            cr.set_line_width(1)
            cr.set_dash([1, 1])
            cr.rectangle(0.5, 0.5, W - 1, H - 1)
            cr.stroke()
        return True

    def press(self, w, ev):
        self.grab_focus()
        y = self._y(self.value)
        if abs(ev.y - y) <= 6:
            self.drag = True
        else:
            self.set_value(self.value + (1 if ev.y > y else -1), True)
        return True

    def motion(self, w, ev):
        if self.drag:
            self.set_value(round((ev.y - 8) / float(self.get_allocated_height() - 17) * (self.steps - 1)), True)
        return True

    def key(self, w, ev):
        d = {Gdk.KEY_Up: -1, Gdk.KEY_Left: -1, Gdk.KEY_Page_Up: -1, Gdk.KEY_Down: 1, Gdk.KEY_Right: 1, Gdk.KEY_Page_Down: 1,
             Gdk.KEY_Home: -99, Gdk.KEY_End: 99}.get(ev.keyval)
        if d is None:
            return False
        self.set_value(self.value + d, True)
        return True


# ----------------------------------------------------------------------------- tree with check boxes
GREY = (128, 128, 128)


class Node:
    """kind: 'group' (icon), 'check' or 'radio' (nodes with the same radio name exclude each other).
    grey: nothing in the browser can be changed by it; the mark shows what the browser does."""

    def __init__(self, kind, label, level, key=None, icon=None, radio=None, on=False, grey=False):
        self.kind, self.label, self.level, self.key = kind, label, level, key
        self.icon, self.radio, self.on, self.grey = icon, radio, on, grey


class CheckTree(Gtk.DrawingArea):
    """The Advanced tab's tree: 16 px rows, no lines or buttons, only the label is highlighted."""
    ROW, STEP = 16, 19

    def __init__(self, nodes, on_toggle):
        super().__init__()
        self.nodes, self.on_toggle, self.sel = nodes, on_toggle, 0
        self.set_can_focus(True)
        self.set_size_request(-1, self.ROW * len(nodes))
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('draw', self.paint)
        self.connect('button-press-event', self.press)
        self.connect('key-press-event', self.key)
        self.connect('focus-in-event', lambda *_: self.queue_draw())
        self.connect('focus-out-event', lambda *_: self.queue_draw())

    def scrolled(self):
        self.sw = sunken(self)
        self.sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        return self.sw

    def paint(self, w, cr):
        W = self.get_allocated_width()
        ok, clip = Gdk.cairo_get_clip_rectangle(cr)
        first, last = (clip.y // self.ROW, (clip.y + clip.height) // self.ROW + 1) if ok else (0, len(self.nodes))
        fill(cr, 0, 0, W, self.get_allocated_height(), WINDOW)
        for i in range(max(0, first), min(len(self.nodes), last)):
            n, y = self.nodes[i], i * self.ROW
            x = 3 + n.level * self.STEP
            if n.kind == 'group':
                draw_icon(cr, n.icon, x, y, 16)
            elif n.kind == 'check':
                self.box(cr, x + 1, y + 1, n.on, GREY if n.grey else (0, 0, 0))
            else:
                self.dot(cr, x + 2, y + 2, n.on, GREY if n.grey else (0, 0, 0))
            lay = self.create_pango_layout(n.label)
            tw, th = lay.get_pixel_size()
            tx = x + self.STEP
            if i == self.sel:
                fill(cr, tx - 2, y, tw + 4, self.ROW, SELBG if self.has_focus() else FACE)
            rgb(cr, (255, 255, 255) if i == self.sel and self.has_focus() else GREY if n.grey else (0, 0, 0))
            cr.move_to(tx, y + (self.ROW - th) // 2)
            PangoCairo.show_layout(cr, lay)
        return True

    @staticmethod
    def box(cr, x, y, on, ink=(0, 0, 0)):
        """flat 13 px check box as the tree draws it: black frame, black tick"""
        fill(cr, x, y, 13, 13, ink)
        fill(cr, x + 1, y + 1, 11, 11, WINDOW)
        if on:
            for i, h in enumerate((5, 6, 7, 6, 5, 4, 3)):
                fill(cr, x + 3 + i, y + h, 1, 3, ink)

    @staticmethod
    def dot(cr, x, y, on, ink=(0, 0, 0)):
        cr.save()
        cr.translate(x + 6, y + 6)
        cr.set_line_width(1)
        rgb(cr, WINDOW)
        cr.new_path()                            # the label drawn before left a current point
        cr.arc(0, 0, 5.5, 0, 6.2832)
        cr.fill_preserve()
        rgb(cr, ink)
        cr.stroke()
        if on:
            cr.arc(0, 0, 2.2, 0, 6.2832)
            cr.fill()
        cr.restore()

    def toggle(self, i):
        n = self.nodes[i]
        if n.kind != 'group' and (n.grey or not (n.kind == 'radio' and n.on)):
            self.on_toggle(n)                    # the owner decides, then sets n.on
            self.queue_draw()

    def press(self, w, ev):
        self.grab_focus()
        i = int(ev.y // self.ROW)
        if ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS and 0 <= i < len(self.nodes):
            self.sel = i
            self.queue_draw()
            x = 3 + self.nodes[i].level * self.STEP
            if x <= ev.x < x + self.STEP + self.create_pango_layout(self.nodes[i].label).get_pixel_size()[0] + 4:
                self.toggle(i)
        return ev.button == 1

    def key(self, w, ev):
        page = max(1, int(self.sw.get_vadjustment().get_page_size()) // self.ROW - 1)
        d = {Gdk.KEY_Up: -1, Gdk.KEY_Down: 1, Gdk.KEY_Page_Up: -page, Gdk.KEY_Page_Down: page,
             Gdk.KEY_Home: -len(self.nodes), Gdk.KEY_End: len(self.nodes)}.get(ev.keyval)
        if d is not None:
            self.sel = max(0, min(len(self.nodes) - 1, self.sel + d))
            self.sw.get_vadjustment().clamp_page(self.sel * self.ROW, (self.sel + 1) * self.ROW)
            self.queue_draw()
            return True
        if ev.keyval == Gdk.KEY_space:
            self.toggle(self.sel)
            return True
        return False


def fill_list(tv, rows, select=0):
    """Rows for a list box made by the framework: [(text, data)]."""
    m = tv.get_model()
    m.clear()
    for t, data in rows:
        m.append([None, t, data])
    if rows and select is not None:
        tv.get_selection().select_path(max(0, min(len(rows) - 1, select)))


def selected(tv):
    """(index, data) of the selected row, or (None, None)."""
    m, it = tv.get_selection().get_selected()
    return (m.get_path(it).get_indices()[0], m[it][2]) if it else (None, None)
