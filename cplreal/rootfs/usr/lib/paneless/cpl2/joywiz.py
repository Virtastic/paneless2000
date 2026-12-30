"""Device Calibration Wizard (gcdef.dll 10, 11, 12): first the middle, then the ends of the two main axes, the middle once more, and one
page for every other axis.  A press of a button on the controller goes on, as Next does."""
import os

import cairo

from cplbase import Gtk, Gdk, GLib, cpl, fill, edge
import w2kdlg  # noqa: F401
from w2kdlg import DlgPage, S, mx, my

PICS = '/usr/share/paneless/cpl2/joywiz/'
NAVY, BLACK, WHITE, FACE = (0, 0, 128), (0, 0, 0), (255, 255, 255), (212, 208, 200)
TITLE = S('gcdef', 12358, 'Game Device Calibration')
HEAD = {'center': S('gcdef', 12367, ''), 'range': S('gcdef', 12369, ''), 'verify': S('gcdef', 12368, ''), 'axis': S('gcdef', 12369, ''),
        'end': S('gcdef', 12370, '')}


def picture(name):
    s = cairo.ImageSurface.create_from_png(PICS + name + '.png')
    a = Gtk.DrawingArea()

    def draw(_w, cr):
        cr.set_source_surface(s, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        return True
    a.connect('draw', draw)
    a._fixed_w, a._fixed_h = s.get_width(), s.get_height()
    return a


def white():
    a = Gtk.DrawingArea()
    a.connect('draw', lambda w, cr: fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), WHITE) or True)
    return a


def canvas(paint):
    a = Gtk.DrawingArea()
    a.connect('draw', lambda w, cr: paint(cr, w.get_allocated_width(), w.get_allocated_height()) or True)
    return a


def heading(text, big):
    lab = Gtk.Label(xalign=0, yalign=0)
    lab.set_markup(('<span font_family="Verdana" weight="bold" size="12288" foreground="black">%s</span>' if big else '<span foreground="black"><b>%s</b></span>')
                   % GLib.markup_escape_text(text))
    if big:
        lab.set_line_wrap(True)
        lab.set_max_width_chars(1)
    return lab


def plain(text):
    lab = Gtk.Label(xalign=0, yalign=0)
    lab.set_markup('<span foreground="black">%s</span>' % GLib.markup_escape_text(text))
    lab.set_line_wrap(True)
    lab.set_max_width_chars(1)
    return lab


class Wizard(Gtk.Dialog):
    def __init__(self, parent, dev, names, done):
        super().__init__(title=TITLE, transient_for=parent, modal=True)
        self.dev, self.done, self.raw = dev, done, False
        self.own = {c: dev.info(c) for c in dev.kinds if not 16 <= c < 24}      # a hat has eight places, nothing to measure
        self.rest = {c: [] for c in self.own}
        self.ends = {c: None for c in self.own}
        self.xy = [c for c in (0, 1) if c in self.own]
        wheel = any(c in self.own for c in (8, 9, 10))
        self.steps = [('start', None)] + ([('center', None), ('range', None), ('verify', None)] if self.xy else []) + \
            [('axis', c) for c in self.own if c not in (0, 1)] + [('end', None)]
        if not self.xy:                                         # the ends of the other axes need to know where they rest, too
            self.steps.insert(1, ('center', None))
        self.text = {'center': S('gcdef', 1206 if wheel else 1208, ''), 'range': S('gcdef', 1210 if wheel else 1212, ''),
                     'verify': S('gcdef', 1206 if wheel else 1208, ''), 'end': S('gcdef', 10063, '')}
        self.names = names
        self.set_resizable(False)
        root = Gtk.Fixed()
        self.w, self.h = mx(331), my(192)
        self.stack = Gtk.Stack()
        self.pages = [self.page(i, *s) for i, s in enumerate(self.steps)]
        for i, p in enumerate(self.pages):
            self.stack.add_named(p, str(i))
        root.put(self.stack, 0, 0)
        ln = canvas(lambda cr, w, h: (fill(cr, 0, 0, w, 1, (128, 128, 128)), fill(cr, 0, 1, w, 1, WHITE)))
        ln.set_size_request(self.w, 2)
        root.put(ln, 0, self.h)
        self.b_back, self.b_next, self.b_cancel = (Gtk.Button.new_with_mnemonic(t) for t in ('< _Back', '_Next >', 'Cancel'))
        for b, x, fn in ((self.b_back, 252, lambda: self.go(-1)), (self.b_next, 327, lambda: self.go(1)), (self.b_cancel, 412, self.destroy)):
            b.set_size_request(75, 23)
            root.put(b, x, self.h + 13)
            b.connect('clicked', lambda _b, f=fn: f())
        pad = Gtk.Box()
        pad.set_size_request(self.w, 1)
        root.put(pad, 0, self.h + 46)
        self.b_next.set_can_default(True)
        self.get_content_area().set_border_width(0)
        self.get_content_area().pack_start(root, False, False, 0)
        bar = self.get_action_area()
        self.connect('show', lambda w: bar.hide())
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.connect('key-press-event', lambda w, e: e.keyval == Gdk.KEY_Escape and (w.destroy() or True))
        self.connect('destroy', self.gone)
        self.pos = 0
        self.pressed()                                          # the first states the kernel reports are no presses
        self.timer = GLib.timeout_add(40, self.look)
        self.show_all()
        self.show_step()

    def gone(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
            self.done()

    # ------------------------------------------------------------------ pages
    def page(self, i, kind, axis):
        if kind == 'start':
            p = DlgPage('gcdef', '10', custom={65535: lambda c: picture('side'), 1051: lambda c: white(), 1052: lambda c: heading(c.text, True),
                                               1055: lambda c: plain(c.text)}, skip=(65535, 4294967295))
            pic = picture('side')
            pic.set_size_request(pic._fixed_w, pic._fixed_h)
            Gtk.Fixed.put(p, pic, 0, 0)
            p.move_ctrl(1052, h=my(40))
            return p
        head = {1045: lambda c: white(), 12366: lambda c: picture('head'), 12358: lambda c: heading(HEAD[kind], False),
                12357: lambda c: plain(S('gcdef', 10054, '%s').replace('%s', self.names.get(axis, 'slider')) if kind == 'axis' else self.text[kind])}
        if kind == 'axis':
            p = DlgPage('gcdef', '12', custom={**head, 12365: lambda c: canvas(lambda cr, w, h: self.draw_bar(cr, w, h, axis)),
                                               1071: lambda c: Gtk.Label(label=self.names.get(axis, 'Slider'))})
            shown = [(1047, 1049, axis)]
        else:
            p = DlgPage('gcdef', '11', custom={**head, 1036: lambda c: canvas(self.draw_xy) if kind != 'end' else Gtk.Box(),
                                               1037: lambda c: Gtk.Label(label='X Axis / Y Axis' if kind != 'end' else '', yalign=0)})
            shown = [(1047, 1049, 0), (1048, 1050, 1)] if kind != 'end' else []
            if kind == 'end':
                p.outer[1046].set_no_show_all(True); p.outer[1046].hide()
        for cid in (12358, 12357, 12366):                       # over the white field, which comes before or after them in the template
            o = p.outer[cid]
            x, y = o._w2k_rect[:2]
            Gtk.Fixed.remove(p, o); Gtk.Fixed.put(p, o, x, y)
        p.fields = [(self.field(p, a), self.field(p, b), c) for a, b, c in shown]
        p.w[1046].connect('toggled', self.show_raw)
        return p

    @staticmethod
    def field(p, cid):
        """The two texts of the raw data are hidden in the template"""
        c = next(c for c in p.ctrls if c.id == cid)
        x, y, w, h = c.px()
        lab = Gtk.Label(xalign=0, yalign=0)
        lab.set_size_request(w, h)
        lab._w2k_rect = (x, y, w, h)
        Gtk.Fixed.put(p, lab, x, y)
        return lab

    def show_raw(self, b):
        self.raw = b.get_active()
        for p in self.pages[1:]:
            if p.w[1046].get_active() != self.raw:
                p.w[1046].set_active(self.raw)
        self.look()

    # ------------------------------------------------------------------ drawing
    def share(self, c):
        """0..1 of the range the controller names itself, or of what was seen when that is wider"""
        v, lo, hi = self.own[c][:3]
        if self.ends[c]:
            lo, hi = min(lo, self.ends[c][0]), max(hi, self.ends[c][1])
        return min(1.0, max(0.0, (self.now[c] - lo) / float(hi - lo or 1)))

    def draw_xy(self, cr, w, h):
        fill(cr, 0, 0, w, h, WHITE)
        edge(cr, 0, 0, w, h, 'sunken')
        x, y = (self.share(c) if c in self.own else 0.5 for c in (0, 1))
        cx, cy = 5 + int(x * (w - 11)), 5 + int(y * (h - 11))
        fill(cr, cx - 3, cy, 7, 1, BLACK)
        fill(cr, cx, cy - 3, 1, 7, BLACK)

    def draw_bar(self, cr, w, h, axis):
        fill(cr, 0, 0, w, h, FACE)
        edge(cr, 0, 0, w, h, 'sunken')
        fill(cr, 2, 2, int(self.share(axis) * (w - 4)), h - 4, NAVY)

    # ------------------------------------------------------------------ measuring
    def pressed(self):
        """Was a button of the controller pressed since the last look?"""
        hit = False
        while True:
            try:
                data = os.read(self.dev.js, 8 * 64)
            except BlockingIOError:
                return hit
            if not data:
                return hit
            hit = hit or any(data[i + 6] == 1 and data[i + 4:i + 6] != b'\0\0' for i in range(0, len(data) - 7, 8))

    def look(self):
        try:
            hit = self.pressed()
            self.now = {c: self.dev.info(c)[0] for c in self.own}
        except OSError:
            self.timer = 0
            cpl.message(self, S('gcdef', 10053, ''), Gtk.MessageType.ERROR, S('gcdef', 10052, ''))
            self.done()
            self.destroy()
            return False
        kind, axis = self.steps[self.pos]
        for c in self.xy if kind == 'range' else [axis] if kind == 'axis' else []:
            lo, hi = self.ends[c] or (self.now[c], self.now[c])
            self.ends[c] = (min(lo, self.now[c]), max(hi, self.now[c]))
        p = self.pages[self.pos]
        for name, value, c in getattr(p, 'fields', []):
            name.set_text((self.names.get(c, '') if c not in (0, 1) else 'XY'[c] + ' Axis') if self.raw and c in self.own else '')
            value.set_text(str(self.now[c]) if self.raw and c in self.own else '')
        p.queue_draw()
        if hit and kind not in ('start', 'end'):
            self.go(1)
        return True

    # ------------------------------------------------------------------ going on
    def go(self, by):
        kind, axis = self.steps[self.pos]
        if by > 0:
            if kind == 'center':
                self.rest = {c: [v] for c, v in self.now.items()}
            elif kind == 'verify':
                for c in self.xy:
                    self.rest[c] = self.rest[c][:1] + [self.now[c]]
            elif kind == 'end':
                return self.finish()
        self.pos = max(0, self.pos + by)
        kind, axis = self.steps[self.pos]
        for c in self.xy if kind == 'range' else [axis] if kind == 'axis' else []:      # measured anew, also on coming back
            self.ends[c] = None
        self.show_step()

    def show_step(self):
        self.stack.set_visible_child_name(str(self.pos))
        last = self.pos == len(self.steps) - 1
        self.b_back.set_sensitive(self.pos > 0)
        self.b_next.set_label('Finish' if last else '_Next >')
        self.b_next.set_use_underline(not last)
        self.b_next.grab_default()
        self.b_next.grab_focus()
        self.look()

    def finish(self):
        import joycal
        got = {}
        for c, e in self.ends.items():
            own = self.own[c]
            if e and self.rest[c] and e[1] - e[0] >= (own[2] - own[1]) * 0.1:           # not moved: keeps what it has
                r = joycal.span(sum(self.rest[c]) / len(self.rest[c]), *e)
                if r:
                    got[c] = r
        if got:
            self.dev.save(got)
        self.destroy()
