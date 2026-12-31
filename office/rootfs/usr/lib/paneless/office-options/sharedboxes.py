"""Boxes that Word 2000, Excel 2000 and PowerPoint 2000 share.  Written by us; which of them were laid out after pictures of the original windows and which after
Microsoft's descriptions says qa/round24/office-shared/TABLE.tsv.  Started through boxes.py; the work is done by Office (paneless_shared.py)."""
from boxes import (Box, Inner, Gtk, Gdk, GLib, Pango, PangoCairo, area, box, btn, button, check, combo, edit, edge, fill, fill_list, group, head, lst, message, picked, radio, rgb,
                   say, spin, text, width, BLACK, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW)
from autoboxes import AutoCorrect  # noqa: F401
from docboxes import Changes, HighlightChanges, PasteSpecial, Properties, Protect, Unprotect  # noqa: F401
from linkboxes import Hyperlink  # noqa: F401
from macroboxes import Macros  # noqa: F401
from objectboxes import ExcelChanges, InsertObject, Links, SelectChanges, TrackExcel  # noqa: F401
from spellboxes import Language, Spelling  # noqa: F401  (boxes.py looks for them here)
from wordboxes import etched, words


# ---- Zoom

def screen(cr, x, y, w, h):
    """a monitor, as Office draws it in its previews: the glass is w x h"""
    fill(cr, x, y, w + 16, h + 16, FACE)
    fill(cr, x, y, w + 16, 1, HILIGHT); fill(cr, x, y, 1, h + 16, HILIGHT)
    fill(cr, x + w + 15, y, 1, h + 16, DKSHADOW); fill(cr, x, y + h + 15, w + 16, 1, DKSHADOW)
    fill(cr, x + w + 14, y + 1, 1, h + 14, SHADOW); fill(cr, x + 1, y + h + 14, w + 14, 1, SHADOW)
    fill(cr, x + 7, y + 7, w + 2, h + 2, DKSHADOW)
    fill(cr, x + 8, y + 8, w, h, WINDOW)
    c = x + (w + 16) // 2
    for i, (d, e) in enumerate(((16, 4), (26, 3))):
        fill(cr, c - d, y + h + 16 + 4 * i, 2 * d, e, FACE)
        fill(cr, c - d, y + h + 16 + 4 * i + e - 1, 2 * d, 1, DKSHADOW)
        fill(cr, c + d - 1, y + h + 16 + 4 * i, 1, e, DKSHADOW)


class PercentBox(Box):
    """a field with a percent sign, and radio buttons that follow it"""
    LO, HI = 20, 600

    def percent(self, t=None):
        t = (self.value('percent') if t is None else t).strip().rstrip('%').strip()
        return int(t) if t.isdigit() else None

    def turn(self, d):
        self.w['percent'].set_text('%d%%' % max(self.LO, min(self.HI, (self.percent() or 100) + 10 * d if self.STEP else 0)))

    STEP = 10

    def put(self, n):
        self.quiet = True
        self.w['percent'].set_text(('%d%%' if self.app != 'excel' else '%d') % n)
        self.quiet = False

    quiet = False

    def made(self):
        self.put(self.old['percent'])
        self.w['percent'].connect('changed', self.typed)
        self.changed(['how'], self.chosen)
        self.chosen(True)

    def good(self, v):
        n = self.percent()
        if n is None or not self.LO <= n <= self.HI:
            return self.wrong('percent', 'The number must be between %d and %d.' % (self.LO, self.HI) if n is not None or self.app == 'excel' else 'This is not a valid number.')
        v['percent'] = n
        return True


class FreeNumber(PercentBox):
    """a number that belongs to none of the buttons takes the mark away from all"""
    none = None

    def on_many(self, on):
        pass

    def typed(self, _w):
        if not self.quiet:
            n = self.percent()
            hit = [r for v, r in self.w['how'] if v == n]
            if hit:
                self.quiet = True; hit[0].set_active(True); self.quiet = False
            else:
                self.free()
        self.queue_draw()

    def free(self):
        """a number of its own: none of the buttons is on"""
        if self.none is None:
            self.none = Gtk.RadioButton.new_from_widget(self.w['how'][0][1])
        self.quiet = True
        self.none.set_active(True)
        self.quiet = False
        self.on_many(False)

    def show_value(self, key, v):
        super().show_value(key, v)
        if key == 'how' and v not in [x for x, _r in self.w['how']]:
            self.free()


class WordZoom(FreeNumber):
    title, W, H = 'Zoom', 385, 254

    def content(self):
        o = [box('', 6, 6, 373, 96, 'Zoom to')]
        o += [radio('how', 17, 28 + 19 * i, t, v) for i, (t, v) in enumerate((('&200%', 200), ('&100%', 100), ('&75%', 75)))]
        o += [radio('how', 120, 28 + 19 * i, t, v, same=True) for i, (t, v) in enumerate((('&Page width', 'page'), ('&Text width', 'text'), ('&Whole page', 'whole')))]
        o += [radio('how', 236, 28, '&Many pages:', 'many', same=True), btn('!many', 254, 60, 42, ''), text(17, 87, 'P&ercent:'), spin('percent', 62, 86, 54, 0, 0, turn='turn'),
              box('', 6, 108, 373, 107, 'Preview'), area('#screen', 20, 124, 132, 88), area('#letters', 164, 124, 206, 82),
              btn('!ok', 220, 234, 75, 'OK'), btn('!cancel', 304, 234, 75, 'Cancel')]
        return o

    pages = (2, 1)

    def has(self, key):
        return super().has(key)

    def made(self):
        b = self.w['!many']
        a = Gtk.DrawingArea(); a.set_has_window(False); a.set_size_request(24, 14)
        a.connect('draw', lambda w, cr: self.little(cr))
        for c in b.get_children():
            b.remove(c)
        b.add(a); a.show()
        for v, r in self.w['how']:
            if self.data['web'] and v in ('page', 'text', 'whole', 'many'):
                r.set_sensitive(False)                          # Web Layout has no pages
        self.on_many(False)
        super().made()

    def on_many(self, on):
        self.w['!many'].set_sensitive(on)

    def little(self, cr):
        fill(cr, 2, 0, 20, 12, DKSHADOW); fill(cr, 3, 1, 18, 10, (0, 0, 128))
        fill(cr, 9, 12, 6, 1, DKSHADOW); fill(cr, 6, 13, 12, 1, DKSHADOW)
        for i in range(2):
            fill(cr, 5 + 8 * i, 3, 6, 6, WINDOW)

    def fitting(self, how):
        f = self.data['fits']
        if how == 'many':
            c, r = self.pages
            return max(self.LO, min(self.HI, int(min(f['w'] / (c * (f['pw'] + 300)), f['h'] / (r * (f['ph'] + 300))))))
        return f.get(how, how)

    def chosen(self, start=False):
        how = self.value('how')
        self.on_many(how == 'many')
        if how is not None and not start:
            self.put(self.fitting(how))
        self.queue_draw()

    def press_many(self):
        """Many pages: a sheet of little pages; the pointer marks how many columns and rows"""
        self.pages = PagePicker.pick(self, self.w['!many'], self.pages)
        self.put(self.fitting('many'))
        self.queue_draw()

    def good(self, v):
        ok = super().good(v)
        v['pages'] = self.pages
        return ok

    def draw_screen(self, _w, cr):
        gw, gh = 108, 62
        screen(cr, 4, 0, gw, gh)
        f = self.data['fits']
        n = self.percent()
        if n is None:
            return
        k = gw / (f['w'] / max(1, n)) * 1.0                     # dots of the little screen for a hundredth of a millimetre
        pw, ph = f['pw'] * k, f['ph'] * k
        c, r = self.pages if self.value('how') == 'many' else (1, 1)
        cr.save()
        cr.rectangle(12, 8, gw, gh); cr.clip()
        fill(cr, 12, 8, gw, gh, SHADOW)
        gap = 3
        x0 = 12 + (gw - (pw * c + gap * (c - 1))) / 2
        for i in range(c):
            for j in range(r):
                x, y = int(x0 + i * (pw + gap)), int(10 + j * (ph + gap))
                fill(cr, x, y, int(pw), int(ph), BLACK); fill(cr, x + 1, y + 1, int(pw) - 2, int(ph) - 2, WINDOW)
                step = max(2, int(4 * n / 100) + 1)
                m = int(pw * .14)
                yy = y + int(ph * .1)
                while yy < y + ph * .9 and yy < 8 + gh:
                    fill(cr, x + m, yy, int(pw) - 2 * m, 1, SHADOW)
                    yy += step
        cr.restore()

    def draw_letters(self, w, cr):
        etched(cr, 0, 0, 206, 82)
        n = self.percent()
        words(w, cr, '12 pt Times New Roman', 8, 12)
        if not n:
            return
        cr.save()
        cr.rectangle(3, 22, 200, 57); cr.clip()
        lay = w.create_pango_layout('AaBbCcDdEeXxYyZz')
        d = Pango.FontDescription(); d.set_family('Times New Roman')
        d.set_absolute_size(max(1, 16 * n / 100) * Pango.SCALE)
        lay.set_font_description(d)
        h = lay.get_pixel_size()[1]
        y = 24
        rgb(cr, BLACK)
        for _ in range(5):
            cr.move_to(8, y)
            PangoCairo.show_layout(cr, lay)
            y += h
            if y > 80:
                break
        cr.restore()


class PagePicker(Gtk.Window):
    """the little window under Many pages; it grows while the mouse is held down over its edge, up to 6 x 4"""
    CW, CH = 22, 26

    @classmethod
    def pick(cls, parent, at, now):
        w = cls(parent, now)
        ok, x, y = at.get_window().get_origin()
        a = at.get_allocation()
        w.move(x + a.x, y + a.y + a.height)
        w.show_all()
        seat = Gdk.Display.get_default().get_default_seat()

        def take():                                         # until the window is really there and the button has let go of the mouse
            return seat.grab(w.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None) != Gdk.GrabStatus.SUCCESS
        if take():
            GLib.timeout_add(20, take)
        Gtk.main()
        seat.ungrab()
        w.destroy()
        return w.got or now

    def __init__(self, parent, now):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.set_transient_for(parent)
        self.now, self.got, self.size = tuple(now), None, (3, 2)
        a = self.a = Gtk.DrawingArea()
        a.get_style_context().add_class('w2k-tahoma')
        a.connect('draw', self.draw)
        self.add(a)
        self.fit()
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('motion-notify-event', self.over)
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', self.up)
        self.connect('key-press-event', self.key)

    def fit(self):
        c, r = self.size
        self.a.set_size_request(8 + c * self.CW, 8 + r * self.CH + 18)
        self.resize(8 + c * self.CW, 8 + r * self.CH + 18)

    def place(self, ev):
        return int((ev.x - 4) // self.CW) + 1, int((ev.y - 4) // self.CH) + 1

    def over(self, _w, ev):
        c, r = self.place(ev)
        if ev.state & Gdk.ModifierType.BUTTON1_MASK:
            self.size = max(3, min(6, c)), max(2, min(4, r))
            self.fit()
        self.now = (max(1, min(c, self.size[0])), max(1, min(r, self.size[1]))) if ev.x > 0 and ev.y > 0 else self.now
        self.a.queue_draw()

    def inside(self, ev):
        return 0 <= ev.x < self.a.get_allocated_width() and 0 <= ev.y < self.a.get_allocated_height()

    def press(self, _w, ev):
        if not self.inside(ev):
            Gtk.main_quit()
        return True

    def up(self, _w, ev):
        if self.inside(ev):
            self.got = self.now
            Gtk.main_quit()

    def key(self, _w, ev):
        d = {Gdk.KEY_Left: (-1, 0), Gdk.KEY_Right: (1, 0), Gdk.KEY_Up: (0, -1), Gdk.KEY_Down: (0, 1)}.get(ev.keyval)
        if d:
            self.now = max(1, min(6, self.now[0] + d[0])), max(1, min(4, self.now[1] + d[1]))
            self.size = max(self.size[0], self.now[0]), max(self.size[1], self.now[1])
            self.fit(); self.a.queue_draw()
        elif ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self.got = self.now
            Gtk.main_quit()
        elif ev.keyval == Gdk.KEY_Escape:
            Gtk.main_quit()
        return True

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        edge(cr, 0, 0, W, H, 'raised')
        for j in range(self.size[1]):
            for i in range(self.size[0]):
                on = i < self.now[0] and j < self.now[1]
                x, y = 4 + i * self.CW, 4 + j * self.CH
                fill(cr, x + 1, y + 1, self.CW - 2, self.CH - 2, BLACK)
                fill(cr, x + 2, y + 2, self.CW - 4, self.CH - 4, (10, 36, 106) if on else WINDOW)
                fill(cr, x + 5, y + 5, 12, 16, BLACK); fill(cr, x + 6, y + 6, 10, 14, WINDOW)
                for k in range(5):
                    fill(cr, x + 7, y + 8 + 2 * k, 8, 1, SHADOW)
        t = '%d x %d Pages' % (self.now[1], self.now[0])
        words(w, cr, t, (W - width(t)) // 2, H - 11)


class ExcelZoom(PercentBox):
    title, W, H = 'Zoom', 166, 204
    LO, HI = 20, 400

    def content(self):
        o = [box('', 7, 6, 152, 157, 'Magnification')]
        rows = (('2&00%', 200), ('&100%', 100), ('&75%', 75), ('&50%', 50), ('&25%', 25), ('&Fit selection', 'fit'), ('&Custom:', 'custom'))
        o += [radio('how', 17, 29 + 19 * i, t, v) for i, (t, v) in enumerate(rows)]
        return o + [edit('percent', 84, 143, 40), text(127, 144, '%'), btn('!ok', 7, 184, 72, 'OK'), btn('!cancel', 87, 184, 72, 'Cancel')]

    def made(self):
        by = dict(self.w['how'])
        if not self.data.get('fit'):
            by['fit'].set_sensitive(False)
        if self.value('how') != self.old['percent']:
            by['custom'].set_active(True)
        self.w['percent'].set_activates_default(True)
        super().made()
        by['custom'].connect('clicked', lambda *_: self.w['percent'].grab_focus())

    def chosen(self, start=False):
        how = self.value('how')
        if how != 'custom' and how is not None and not start:
            self.put(self.data['fit'] if how == 'fit' else how)

    def typed(self, _w):
        if not self.quiet:
            self.quiet = True
            dict(self.w['how'])['custom'].set_active(True)
            self.quiet = False


class PowerPointZoom(FreeNumber):
    title, W, H = 'Zoom', 218, 176
    LO, HI = 10, 400

    def content(self):
        rows = (('&Fit', 'fit'), ('&400%', 400), ('&200%', 200), ('&100%', 100), ('&66%', 66), ('&50%', 50), ('&33%', 33))
        return [box('', 7, 6, 124, 161, 'Zoom to')] + [radio('how', 17, 27 + 19 * i, t, v) for i, (t, v) in enumerate(rows)] + [
            text(72, 27, '&Percent:'), spin('percent', 72, 47, 50, 0, 0, turn='turn'), btn('!ok', 138, 18, 73, 'OK'), btn('!cancel', 138, 46, 73, 'Cancel')]

    def chosen(self, start=False):
        how = self.value('how')
        if how not in (None, 'fit') and not start:
            self.put(how)


class Zoom(Box):
    """a name for boxes.py: the window of the program that asks"""
    def __new__(cls, data, xid, keys):
        return {'word': WordZoom, 'excel': ExcelZoom, 'powerpoint': PowerPointZoom}[data['app']](data, xid, keys)
