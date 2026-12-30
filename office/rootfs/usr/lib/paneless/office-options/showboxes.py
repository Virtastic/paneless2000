"""PowerPoint 2000's boxes of the menus File, Edit, View, Insert and Slide Show (boxes.py opens them, share/extensions/paneless-office/pythonpath/paneless_ppt.py
does the work).  Places, texts and underlined letters were read from pictures of the original windows; every picture here is drawn by our own code."""
import base64
import math
import os
import random

from boxes import (Box, Inner, Tabs, BLACK, btn, fill_list, picked, message, w2kdlg, rows, say,
                   text, check, radio, edit, combo, spin, lst, box, area, CHECK, RADIO, EDIT, COMBO, SPIN,
                   Gtk, Gdk, GLib, GdkPixbuf, Pango, PangoCairo, cairo, fill, edge, rgb, FACE, SHADOW, DKSHADOW, HILIGHT, WINDOW)
from gi.repository import GdkX11
from pages import TEXT, BOX, BUTTON
from cplbase import SELBG as SEL, SELTEXT, TEXT as INK, WINTEXT as TEXTCOLOR
try:
    import pptformatboxes as formatboxes       # the grid of Slide Layout: there is one for both boxes
except ImportError:
    formatboxes = None

HEAD = 0
PP = 'Microsoft PowerPoint'


def frame(x, line, w, h, t):
    """a group box: line = its upper line, h = down to its lower one"""
    return area('#group ' + t, x, line - 6, w, h + 6)


class Group(w2kdlg.GroupBox):
    """a group box whose letter is underlined; Alt with the letter goes to its first control"""
    def __init__(self, text):
        super().__init__(w2kdlg.plain(text))
        at = text.replace('&&', '\0').find('&')
        self.at = at if at >= 0 else None
        self.letter = self.text[at].lower() if at >= 0 else ''

    def create_pango_layout(self, text):
        lay = super().create_pango_layout(text)
        if self.at is not None and text:
            a = Pango.attr_underline_new(Pango.Underline.SINGLE)
            a.start_index = len(text[:self.at].encode())
            a.end_index = len(text[:self.at + 1].encode())
            l = Pango.AttrList(); l.insert(a)
            lay.set_attributes(l)
        return lay


class Placed:
    """the whole window is one page with places in its own pixels; BOOK = (x, y, w, h) of a tab control on it, whose pages content() gives by name"""
    BOOK = None
    LETTERS = {}

    def __init__(self, data, xid, keys):
        from window import Frame
        Frame.__init__(self, self.title, data['app'], xid, keys)
        self.data, self.old, self.ready = data, data['values'], False
        self.mixed = [k for k, v in self.old.items() if v is None]
        for k in self.mixed:
            self.old[k] = ''
        self.w, self.kind, self.info, self.page_of, self.groups = {}, {}, {}, {}, []
        c = self.content()
        self.tabs = None
        if isinstance(c, dict):
            x, y, w, h = self.BOOK
            book = Gtk.Stack()
            for name, page in c.items():
                if name:
                    moved = [(k, key, cx - x - 4, cy - y - 22, cw, ch, t, o) for k, key, cx, cy, cw, ch, t, o in page]
                    book.add_named(self.page(name, moved, w - 8, h - 25), name)
            self.tabs = Tabs([[n for n in c if n]], book, self.first)
        self.body = self.page('', c[''] if isinstance(c, dict) else c, self.W, self.H)
        if self.tabs is not None:
            self.tabs.set_size_request(w, h)
            self.tabs._w2k_rect = (x, y, w, h)
            self.body.put(self.tabs, x, y)
        self.add(self.body)
        if '!ok' in self.w:
            self.ok = self.w['!ok']
            self.ok.grab_default()
        self.fill_in()
        for k in self.mixed:
            w = self.w.get(k)
            if self.kind.get(k) == COMBO:
                i = w._values.index('')
                w.remove(i); w._values.pop(i)
                w.set_active(-1)
            elif self.kind.get(k) == CHECK:
                w.set_inconsistent(True)
                w.connect('toggled', lambda b: b.set_inconsistent(False))
        self.shown = self.collect()
        self.ready = True
        self.made()
        self.connect('map', lambda *_: GLib.idle_add(self.first))

    def page(self, name, content, W, H):
        p = super().page(name, content, W, H)
        for (kind, key, _x, _y, _w, _h, _t, o), w in zip([c for c in content if c[0] == RADIO], [w for w in p.w.values() if isinstance(w, Gtk.RadioButton)]):
            if not self.has(key) and o.get('val') is not True:  # greyed, and alone in its group: not chosen
                other = Gtk.RadioButton()
                w.join_group(other)
                other.set_active(True)
                w._other = other
        return p

    def area(self, key, o):
        if key.startswith('#group '):
            g = Group(key[7:])
            g.get_style_context().add_class('w2k-tahoma')
            self.groups.append(g)
            return g
        return super().area(key, o)

    def key(self, w, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and isinstance(self.get_focus(), Gtk.TreeView):
            self.activate_default()                         # a list has no use for Enter: OK
            return True
        if ev.state & Gdk.ModifierType.MOD1_MASK:
            c = chr(Gdk.keyval_to_unicode(ev.keyval) or 32).lower()
            for g in self.groups:
                if g.letter == c and g.get_mapped():
                    a, inside = g.get_allocation(), []
                    for k in self.w.values():
                        k = k[0][1] if isinstance(k, list) else k
                        b = k.get_allocation()
                        if k.get_mapped() and k.is_sensitive() and a.x <= b.x < a.x + a.width and a.y <= b.y < a.y + a.height and not isinstance(k, (Gtk.DrawingArea, Gtk.Label)):
                            inside.append((b.y // 8, b.x, k))
                    if inside:
                        min(inside, key=lambda i: i[:2])[2].child_focus(Gtk.DirectionType.TAB_FORWARD)
                        self.set_focus_visible(True)
                    return True
        return super().key(w, ev)

    def first(self):
        if self.get_mapped() and (self.get_focus() is None or self.tabs is not None and not self.get_focus().get_mapped()):
            self.body.child_focus(Gtk.DirectionType.TAB_FORWARD)
            self.set_focus_visible(self._keys)
        return False

    def collect(self):
        v = super().collect()
        for k in v:
            if self.kind.get(k) == CHECK and self.w[k].get_inconsistent():
                v[k] = None
        return v

    def ask(self, text, buttons=Gtk.ButtonsType.YES_NO, kind=Gtk.MessageType.QUESTION):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=kind, buttons=buttons, text=text)
        d.set_title(PP)
        a = d.run()
        d.destroy()
        return a in (Gtk.ResponseType.YES, Gtk.ResponseType.OK)

    # -- sounds
    def sound_box(self, key):
        """the last line of a list of sounds looks for another file"""
        w = self.w[key]
        w._was = w.get_active()

        def chosen(_w):
            i = w.get_active()
            if i < 0 or w._values[i] != 'other':
                w._was = i
                return
            w.set_active(w._was)
            f = self.sound_file()
            if f:
                if f not in w._values:
                    w.insert_text(len(w._values) - 1, os.path.splitext(GLib.filename_from_uri(f)[0].rpartition('/')[2])[0])
                    w._values.insert(len(w._values) - 1, f)
                w.set_active(w._values.index(f))
        w.connect('changed', chosen)

    def sound_file(self):
        d = Gtk.FileChooserDialog(title='Add Sound', transient_for=self, modal=True, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.ACCEPT)
        f = Gtk.FileFilter()
        f.set_name('Audio Files (*.wav)')
        for p in ('*.wav', '*.WAV', '*.Wav'):
            f.add_pattern(p)
        d.add_filter(f)
        d.set_current_folder(os.path.expanduser('~'))
        got = d.get_uri() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        return got

    def play(self, url):
        """the sound that was chosen is heard, as in PowerPoint"""
        if url and url not in ('stop', 'other'):
            say({'ask': {'play': url}})


class Pbox(Placed, Box):
    pass


class Pinner(Placed, Inner):
    pass


def pixbuf(data):
    p = GdkPixbuf.PixbufLoader()
    try:
        p.write(base64.b64decode(data)); p.close()
        return p.get_pixbuf()
    except (GLib.Error, TypeError):
        return None


def paint_pixbuf(cr, pb, x, y, w, h):
    cr.save()
    cr.translate(x, y); cr.scale(w / pb.get_width(), h / pb.get_height())
    Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.paint()
    cr.restore()


# ---- effects, drawn: what the previews play

OFF = {'left': (-1, 0), 'right': (1, 0), 'top': (0, -1), 'bottom': (0, 1), 'topleft': (-1, -1), 'topright': (1, -1), 'bottomleft': (-1, 1), 'bottomright': (1, 1)}


def cells(n, seed=7):
    order = list(range(n))
    random.Random(seed).shuffle(order)
    return order


def clip(cr, kind, sub, t, W, H):
    """the part of the picture that is seen after the share t of the time"""
    R = cr.rectangle
    if kind == 'blinds':
        n = 6
        for i in range(n):
            R(0, H * i / n, W, H / n * t) if sub == 'h' else R(W * i / n, 0, W / n * t, H)
    elif kind == 'box':
        if sub == 'out':
            R(W * (1 - t) / 2, H * (1 - t) / 2, W * t, H * t)
        else:
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            R(0, 0, W, H); R(W * t / 2, H * t / 2, W * (1 - t), H * (1 - t))
    elif kind == 'checker':
        for r in range(6):
            for c in range(-1, 8):
                if sub == 'across':
                    x = W / 4 * (c / 1.0) + (W / 8 if r % 2 else 0)
                    R(x, H * r / 6, W / 4 * t, H / 6)
                else:
                    y = H / 3 * c + (H / 6 if r % 2 else 0)
                    R(W * r / 6, y, W / 6, H / 3 * t)
    elif kind == 'dissolve':
        nx, ny = 24, 18
        for k in cells(nx * ny)[:int(nx * ny * t)]:
            R(W * (k % nx) / nx, H * (k // nx) / ny, W / nx + .5, H / ny + .5)
    elif kind == 'bars':
        n = 48
        for k in cells(n)[:int(n * t)]:
            R(0, H * k / n, W, H / n + .5) if sub == 'h' else R(W * k / n, 0, W / n + .5, H)
    elif kind == 'split':
        s = t / 2
        if sub == 'hin':
            R(0, 0, W, H * s); R(0, H - H * s, W, H * s)
        elif sub == 'hout':
            R(0, H / 2 - H * s, W, H * t)
        elif sub == 'vin':
            R(0, 0, W * s, H); R(W - W * s, 0, W * s, H)
        else:
            R(W / 2 - W * s, 0, W * t, H)
    elif kind == 'strips':
        n = 12                                              # stairs that go on in the corner's direction
        for i in range(n):
            w = max(0, min(W, W * (2 * t - i / n)))
            y = H * i / n if sub.endswith('down') else H * (n - 1 - i) / n
            R(0 if sub.startswith('right') else W - w, y, w, H / n + .5)
    elif kind == 'wipe':
        {'down': lambda: R(0, 0, W, H * t), 'up': lambda: R(0, H - H * t, W, H * t), 'right': lambda: R(0, 0, W * t, H), 'left': lambda: R(W - W * t, 0, W * t, H)}[sub]()
    else:
        R(0, 0, W, H)
    cr.clip()


def between(cr, kind, sub, t, W, H, old, new):
    """a change of slides"""
    cr.save()
    cr.rectangle(0, 0, W, H); cr.clip()
    if t >= 1 or kind in ('', 'cut'):
        new()
    elif kind in ('cover', 'uncover'):
        dx, dy = sub
        (old if kind == 'cover' else new)()
        k = 1 - t if kind == 'cover' else -t
        cr.translate(-dx * W * k, -dy * H * k)
        (new if kind == 'cover' else old)()
    elif kind == 'cutblack':
        fill(cr, 0, 0, W, H, BLACK)
    elif kind == 'fadeblack':
        (old if t < .5 else new)()
        cr.set_source_rgba(0, 0, 0, 2 * t if t < .5 else 2 - 2 * t)
        cr.paint()
    else:
        old()
        clip(cr, kind, sub, t, W, H)
        new()
    cr.restore()


def enter(cr, kind, sub, t, r, whole, draw):
    """an object comes in: r = its place, whole = the slide's size, draw(cr) paints the object at its place"""
    if t <= 0:
        return
    x, y, w, h = r
    cr.save()
    cx, cy = x + w / 2, y + h / 2

    def scaled(a, b, ox=cx, oy=cy):
        cr.translate(ox, oy); cr.scale(max(a, .001), max(b, .001)); cr.translate(-ox, -oy)
    if t < 1:
        if kind in ('fly', 'crawl'):
            dx, dy = OFF[sub]
            cr.translate((1 - t) * (0 if not dx else -x - w if dx < 0 else whole[0] - x), (1 - t) * (0 if not dy else -y - h if dy < 0 else whole[1] - y))
        elif kind == 'peek':
            dx, dy = OFF[sub]
            cr.rectangle(x, y, w, h); cr.clip()
            cr.translate(dx * w * (1 - t), dy * h * (1 - t))
        elif kind == 'stretch':
            if sub == 'across':
                scaled(t, 1)
            else:
                dx, dy = OFF[sub]
                scaled(t if dx else 1, t if dy else 1, x if dx < 0 else x + w, y if dy < 0 else y + h)
        elif kind == 'swivel':
            scaled(abs(math.cos(4 * math.pi * t)), 1)
        elif kind == 'zoom':
            a = {'in': t, 'incenter': t, 'inslightly': .7 + .3 * t, 'out': 4 - 3 * t, 'outbottom': 4 - 3 * t, 'outslightly': 1.35 - .35 * t}[sub]
            if sub == 'incenter':
                cr.translate((1 - t) * (whole[0] / 2 - cx), (1 - t) * (whole[1] / 2 - cy))
            elif sub == 'outbottom':
                cr.translate((1 - t) * (whole[0] / 2 - cx), (1 - t) * (whole[1] - cy))
            scaled(a, a)
        elif kind == 'spiral':
            f = (1 - t) * whole[0] * .6
            cr.translate(-f * math.cos(2 * math.pi * (1 - t)), f * math.sin(2 * math.pi * (1 - t)))
            scaled(t, t)
        elif kind not in ('appear', 'flash', 'random'):
            cr.translate(x, y)
            clip(cr, kind, {'horizontal': 'h', 'vertical': 'v'}.get(sub, sub), t, w, h)
            cr.translate(-x, -y)
    draw(cr)
    cr.restore()


# ---- Slide Transition

_T = lambda k, *subs: [(k + ' ' + s, k.capitalize() + ' ' + n) for s, n in subs]
FOUR = (('down', 'Down'), ('left', 'Left'), ('right', 'Right'), ('up', 'Up'))
CORNERS = (('leftdown', 'Left-Down'), ('leftup', 'Left-Up'), ('rightdown', 'Right-Down'), ('rightup', 'Right-Up'))
HV = (('h', 'Horizontal'), ('v', 'Vertical'))
TRANSITIONS = [('', 'No Transition')] + _T('blinds', *HV) + _T('box', ('in', 'In'), ('out', 'Out')) + [('checker across', 'Checkerboard Across'), ('checker down', 'Checkerboard Down')] + \
    _T('cover', *FOUR, *CORNERS) + [('cut', 'Cut'), ('cutblack', 'Cut Through Black'), ('dissolve', 'Dissolve'), ('fadeblack', 'Fade Through Black'),
                                    ('bars h', 'Random Bars Horizontal'), ('bars v', 'Random Bars Vertical')] + \
    [('split hin', 'Split Horizontal In'), ('split hout', 'Split Horizontal Out'), ('split vin', 'Split Vertical In'), ('split vout', 'Split Vertical Out')] + \
    _T('strips', *CORNERS) + _T('uncover', *FOUR, *CORNERS) + _T('wipe', *FOUR) + [('random', 'Random Transition')]
WAY = {'down': (0, 1), 'up': (0, -1), 'left': (-1, 0), 'right': (1, 0), 'leftdown': (-1, 1), 'leftup': (-1, -1), 'rightdown': (1, 1), 'rightup': (1, -1)}


def picture_sun(cr, W, H):
    """the two pictures between which the box plays: a hill by day and a house at night"""
    fill(cr, 0, 0, W, H, (120, 180, 255))
    rgb(cr, (255, 224, 64)); cr.arc(W * .76, H * .27, H * .13, 0, 7); cr.fill()
    rgb(cr, (0, 128, 64)); cr.move_to(0, H); cr.line_to(0, H * .75); cr.curve_to(W * .3, H * .35, W * .5, H * .5, W, H * .8); cr.line_to(W, H); cr.fill()
    fill(cr, W * .2, H * .48, W * .035, H * .2, (128, 64, 0))
    rgb(cr, (0, 96, 0)); cr.arc(W * .22, H * .42, H * .14, 0, 7); cr.fill()


def picture_house(cr, W, H):
    fill(cr, 0, 0, W, H, (0, 0, 128))
    for x, y in ((.1, .15), (.3, .3), (.55, .1), (.72, .28), (.9, .12), (.15, .45), (.87, .47)):
        fill(cr, W * x, H * y, 2, 2, (255, 255, 192))
    fill(cr, 0, H * .8, W, H * .2, (0, 64, 0))
    fill(cr, W * .3, H * .45, W * .4, H * .38, (192, 192, 192))
    rgb(cr, (192, 0, 0)); cr.move_to(W * .25, H * .47); cr.line_to(W * .5, H * .2); cr.line_to(W * .75, H * .47); cr.fill()
    fill(cr, W * .36, H * .54, W * .09, H * .12, (255, 255, 0)); fill(cr, W * .54, H * .56, W * .09, H * .27, (96, 48, 0))


class PptTransition(Pbox):
    title, W, H = 'Slide Transition', 307, 282

    def content(self):
        return [frame(7, 10, 177, 167, '&Effect'), area('#look', 40, 30, 110, 80), combo('effect', 15, 129, 158, TRANSITIONS),
                radio('speed', 17, 158, '&Slow', 'SLOW'), radio('speed', 69, 158, '&Medium', 'MEDIUM'), radio('speed', 135, 158, '&Fast', 'FAST'),
                frame(7, 188, 129, 88, 'Advance'), check('', 16, 215, '&On mouse click', True), check('auto', 16, 236, 'Automati&cally after'),
                spin('after', 35, 255, 87, 0, 0, turn='turn_after'),
                frame(145, 188, 155, 88, 'So&und'), combo('sound', 154, 217, 136, self.data['sounds']), check('loop', 154, 241, '&Loop until next sound'),
                btn('!all', 235, 21, 66, 'Apply &to All'), btn('!ok', 235, 49, 66, '&Apply'), btn('!cancel', 235, 77, 66, 'Cancel')]

    def made(self):
        self.t, self.now, self.timer = 1, 0, 0
        self.sound_box('sound')
        self.changed(['effect', 'speed'], self.start)
        self.changed(['sound'], self.heard)
        self.changed(['auto'], self.links)
        self.w['after'].connect('changed', self.typed)
        self.links()
        self.heard(False)

    def typed(self, _w):
        if self.w['after'].is_focus() and not self.value('auto'):
            self.w['auto'].set_active(True)

    def links(self):
        if self.value('auto') and seconds(self.value('after')) is None:
            self.w['after'].set_text('00:00')

    def heard(self, loud=True):
        s = self.value('sound')
        self.on('loop', s not in ('', 'stop', None))
        if loud:
            self.play(s)

    def turn_after(self, d):
        self.w['auto'].set_active(True)
        self.w['after'].set_text(clock(max(0, min(5999, (seconds(self.value('after')) or 0) + d))))

    def start(self):
        if not self.ready:
            return
        if self.timer:
            GLib.source_remove(self.timer)
        self.t, self.now = 0, 1 - self.now
        self.for_ = {'SLOW': 1.8, 'MEDIUM': 1.1, 'FAST': .6}.get(self.value('speed'), .6)
        self.at = GLib.get_monotonic_time()
        e = self.value('effect') or ''
        if e == 'random':
            e = random.choice([k for k, _ in TRANSITIONS[1:-1]])
        self.play_ = e.partition(' ')[::2]
        self.timer = GLib.timeout_add(30, self.tick)

    def tick(self):
        self.t = min(1, (GLib.get_monotonic_time() - self.at) / 1e6 / self.for_)
        self.w['#look'].queue_draw()
        if self.t >= 1:
            self.timer = 0
        return self.t < 1

    def draw_look(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        pics = [lambda: picture_sun(cr, W, H), lambda: picture_house(cr, W, H)]
        if self.now:
            pics.reverse()
        if not getattr(self, 'ready', False) or self.t >= 1:
            pics[0]()
        else:
            k, sub = self.play_
            between(cr, k, WAY.get(sub, sub) if k in ('cover', 'uncover') else sub, self.t, W, H, pics[1], pics[0])
        return False

    def good(self, v):
        n = seconds(v['after'])
        if v['auto'] and n is None:
            return self.wrong('after', 'The number is invalid. Type a time as minutes and seconds, for example 00:05.')
        v['after'] = n or 0
        v['all'] = self.all
        v['changed'] = [k for k in v if k not in ('all',) and v[k] is not None and (k in self.mixed or v[k] != self.shown.get(k) and k != 'after' or k == 'after' and n != seconds(self.shown['after']))]
        return True

    all = False

    def press_all(self):
        self.all = True
        self.on_ok()
        self.all = False


def clock(n):
    return '%02d:%02d' % divmod(int(round(n)), 60)


def seconds(t):
    t = (t or '').strip()
    try:
        parts = [float(x or 0) for x in t.split(':')]
    except ValueError:
        return None
    if not t or len(parts) > 3 or min(parts) < 0:
        return None
    n = 0
    for p in parts:
        n = n * 60 + p
    return n if n < 86400 else None


# ---- Custom Animation

EFFECTS = [('', 'No Effect'), ('appear', 'Appear'), ('fly', 'Fly'), ('blinds', 'Blinds'), ('box', 'Box'), ('checker', 'Checkerboard'), ('crawl', 'Crawl'), ('dissolve', 'Dissolve'),
           ('flash', 'Flash Once'), ('peek', 'Peek'), ('bars', 'Random Bars'), ('spiral', 'Spiral'), ('split', 'Split'), ('stretch', 'Stretch'), ('strips', 'Strips'), ('swivel', 'Swivel'),
           ('wipe', 'Wipe'), ('zoom', 'Zoom'), ('random', 'Random Effects')]
FROM = [('bottom', 'From Bottom'), ('left', 'From Left'), ('right', 'From Right'), ('top', 'From Top')]
WAYS = {'fly': FROM + [('bottomleft', 'From Bottom-Left'), ('bottomright', 'From Bottom-Right'), ('topleft', 'From Top-Left'), ('topright', 'From Top-Right')],
        'blinds': HV, 'box': [('in', 'In'), ('out', 'Out')], 'checker': [('across', 'Across'), ('down', 'Down')], 'crawl': FROM, 'peek': FROM,
        'flash': [('fast', 'Fast'), ('medium', 'Medium'), ('slow', 'Slow')], 'bars': HV,
        'split': [('hin', 'Horizontal In'), ('hout', 'Horizontal Out'), ('vin', 'Vertical In'), ('vout', 'Vertical Out')],
        'stretch': [('across', 'Across')] + FROM, 'strips': CORNERS, 'wipe': FOUR,
        'zoom': [('in', 'In'), ('incenter', 'In From Screen Center'), ('inslightly', 'In Slightly'), ('out', 'Out'), ('outbottom', 'Out From Screen Bottom'), ('outslightly', 'Out Slightly')]}
FIRST = {'fly': 'left', 'crawl': 'left', 'peek': 'bottom', 'wipe': 'right'}
AFTER = [('none', "Don't Dim"), ('hide', 'Hide After Animation'), ('next', 'Hide on Next Mouse Click')]
DIM = (('White', 0xFFFFFF), ('Black', 0), ('Gray', 0x808080), ('Silver', 0xC0C0C0), ('Red', 0xFF0000), ('Yellow', 0xFFFF00), ('Blue', 0x0000FF), ('Teal', 0x008080))
NEWBORN = {'effect': 'fly', 'way': 'left', 'sound': '', 'after': 'none', 'intro': 0, 'group': 0, 'shape': True, 'reverse': False, 'start': 'click', 'secs': 0}


def ticks(tv, items, flip, high=16):
    """a list with a box to tick before each line"""
    from checklist import Box as Tick
    for c in tv.get_columns():
        tv.remove_column(c)
    m = Gtk.ListStore(bool, str)
    for on, t in items:
        m.append([on, t])
    col, r, t = Gtk.TreeViewColumn(), Tick(False), Gtk.CellRendererText(ypad=0)
    r.set_fixed_size(16, high)
    col.pack_start(r, False); col.pack_start(t, True)
    col.add_attribute(r, 'active', 0); col.add_attribute(t, 'text', 1)
    tv.append_column(col)
    tv.set_model(m)
    tv.set_enable_search(False)
    rows(tv, high)

    def turn(path):
        m[path][0] = not m[path][0]
        tv.set_cursor(path)
        flip(path.get_indices()[0], m[path][0])
    r.set_activatable(True)
    r.connect('toggled', lambda _r, path: turn(Gtk.TreePath.new_from_string(path)))

    def space(_w, ev):
        path = tv.get_cursor()[0]
        if ev.keyval == Gdk.KEY_space and path:
            turn(path)
            return True
        return False
    tv.connect('key-press-event', space)


def arrow_picture(b, up):
    """an arrow on a button"""
    a = Gtk.DrawingArea()

    def draw(w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        on = b.is_sensitive()
        for d, c in (((1, HILIGHT), (0, SHADOW)) if not on else ((0, INK),)):
            x, y = W // 2 + d, H // 2 - 5 + d
            for i in range(5):
                fill(cr, x - i, y + (i if up else 9 - i), 2 * i + 1, 1, c)
            fill(cr, x - 1, y + (5 if up else 0), 3, 5, c)
    a.connect('draw', draw)
    for k in b.get_children():
        b.remove(k)
    b.add(a)
    a.show()


class PptAnimation(Pbox):
    title, W, H = 'Custom Animation', 495, 323
    BOOK = (6, 138, 483, 178)

    def content(self):
        d = self.data
        self.old.update({k: v for k, v in NEWBORN.items()})
        self.objects = d['objects']
        group = [(n, t) for n, t in ((1, '1st'), (2, '2nd'), (3, '3rd'), (4, '4th'), (5, '5th'))]
        no = {'off': True}
        return {
            '': [text(6, 17, 'Chec&k to animate slide objects:'), lst('objects', 6, 26, 175, 99), area('#look', 231, 11, 148, 113),
                 btn('!ok', 429, 21, 60, 'OK'), btn('!cancel', 429, 49, 60, 'Cancel'), btn('!preview', 429, 85, 60, '&Preview')],
            'Order & Timing': [text(15, 171, 'Animation &order:'), lst('order', 15, 180, 205, 120), btn('!up', 230, 209, 35, ''), text(234, 233, 'Move'), btn('!down', 230, 256, 35, ''),
                               frame(274, 165, 205, 135, 'Start animation'), radio('start', 285, 192, 'On &mouse click', 'click'), radio('start', 285, 213, 'A&utomatically,', 'auto'),
                               spin('secs', 302, 234, 65, 0, 0, turn='turn_secs'), text(302, 254, 'seconds after previous'), text(302, 270, 'event')],
            'Effects': [frame(15, 171, 296, 73, '&Entry animation and sound'), combo('effect', 24, 194, 123, EFFECTS), combo('way', 157, 194, 145, [('', '')]),
                        combo('sound', 24, 225, 278, d['sounds']), frame(15, 263, 296, 42, '&After animation'),
                        combo('after', 24, 287, 278, AFTER[:1] + [(c, n) for n, c in DIM] + AFTER[1:]),
                        frame(321, 171, 159, 134, '&Introduce text'), combo('intro', 330, 194, 140, [(0, 'All at once'), (1, 'By Word'), (2, 'By Letter')]),
                        check('grouped', 330, 223, '&Grouped by'), combo('group', 410, 223, 59, group), text(348, 244, 'level paragraphs'),
                        check('shape', 330, 266, 'A&nimate attached shape'), check('reverse', 330, 289, 'In &reverse order')],
            'Chart Effects': [text(15, 171, '&Introduce chart elements:', **no), combo('', 15, 194, 170, shown='All at once'), check('', 15, 223, 'Animate &grid and legend'),
                              frame(196, 171, 284, 73, 'Entry animation and sound'), combo('', 205, 194, 123, shown='No Effect'), combo('', 338, 194, 132), combo('', 205, 225, 265, shown='[No Sound]'),
                              frame(196, 263, 284, 42, 'After animation'), combo('', 205, 287, 265, shown="Don't Dim")],
            'Multimedia Settings': [check('', 15, 177, 'P&lay using animation order'), text(24, 199, 'While playing:', **no), radio('', 100, 199, 'Pau&se slide show', True), radio('', 100, 218, 'Con&tinue slide show'),
                                    text(24, 240, 'Stop playing:', **no), radio('', 100, 240, 'After &current slide', True), radio('', 100, 259, 'After'), spin('', 150, 259, 45, 1, 999, shown='1'), text(203, 259, 'slides', **no),
                                    btn('', 24, 288, 80, 'More options...', off=True), text(300, 177, 'Object action:', **no), combo('', 300, 197, 140), check('', 300, 223, 'Hide while not playing')]}

    def has(self, key):
        return super().has(key) or key in ('objects', 'order', 'grouped')

    def made(self):
        self.at, self.quiet, self.timer = -1, False, 0
        self.slide, self.empty = pixbuf(self.data.get('picture')), pixbuf(self.data.get('background'))
        self.order = [i for i in self.data['order']]
        ticks(self.w['objects'], [(bool(o.get('v')), o['name']) for o in self.objects], self.flipped)
        self.w['objects'].get_selection().connect('changed', lambda *_: self.chosen(picked(self.w['objects'])))
        self.w['order'].get_selection().connect('changed', lambda *_: self.quiet or self.from_order())
        arrow_picture(self.w['!up'], True); arrow_picture(self.w['!down'], False)
        self.sound_box('sound')
        self.w['effect'].connect('changed', lambda *_: self.new_effect())
        self.w['sound'].connect('changed', lambda *_: self.quiet or self.play(self.value('sound')))
        self.changed(['way', 'sound', 'after', 'intro', 'grouped', 'group', 'shape', 'reverse', 'start'], self.take)
        self.w['secs'].connect('changed', lambda *_: self.take())
        self.show_order()
        at = self.data.get('at', 0)
        if self.objects:
            self.w['objects'].set_cursor(Gtk.TreePath(max(0, at)))
        self.chosen(max(0, at) if self.objects else -1)
        if self.objects and self.objects[self.at].get('v'):
            self.tabs.choose('Effects')

    # -- one object's values in the controls
    def chosen(self, i):
        self.at = i
        o = self.objects[i] if i >= 0 else None
        v = o.get('v') if o else None
        self.quiet = True
        on, txt = bool(v), bool(o and o['text'])
        for k in ('way', 'sound', 'after', 'start', 'secs'):
            self.on(k, on)
        self.on('effect', o is not None)
        for k in ('intro', 'grouped', 'shape', 'reverse'):
            self.on(k, on and txt)
        x = v or NEWBORN
        if x['sound'] not in self.w['sound']._values:
            self.w['sound'].insert_text(2, x.get('soundname') or x['sound'].rpartition('/')[2].rpartition('.')[0]); self.w['sound']._values.insert(2, x['sound'])
        if x['after'] not in self.w['after']._values:
            self.w['after'].insert_text(1, 'Custom'); self.w['after']._values.insert(1, x['after'])
        self.show_value('effect', v['effect'] if v else '')
        self.ways(v['effect'] if v else '', x['way'])
        for k in ('sound', 'after', 'intro', 'shape', 'reverse', 'start'):
            self.show_value(k, x[k])
        self.show_value('grouped', bool(x['group']))
        self.show_value('group', x['group'] or 1)
        self.w['secs'].set_text(clock(x['secs']))
        self.quiet = False
        self.links()
        if i in self.order:
            self.quiet = True
            self.w['order'].set_cursor(Gtk.TreePath(self.order.index(i)))
            self.quiet = False
        self.arrows()
        self.w['#look'].queue_draw()

    def links(self):
        v = self.objects[self.at].get('v') if self.at >= 0 else None
        txt = bool(v and self.objects[self.at]['text'])
        self.on('group', txt and bool(v['group']))
        self.on('shape', txt and bool(v['group']) and self.objects[self.at]['filled'])
        self.on('reverse', txt and bool(v['group']))
        self.on('secs', bool(v) and v['start'] == 'auto')

    def ways(self, effect, way):
        w = self.w['way']
        items = WAYS.get(effect, ())
        w.remove_all()
        w._values = [k for k, _ in items]
        for _k, t in items:
            w.append_text(t)
        self.on('way', bool(items))
        self.show_value('way', way)

    def flipped(self, i, on):
        if on:
            self.objects[i]['v'] = dict(NEWBORN, group=1 if self.objects[i].get('outline') else 0)
            self.order.append(i)
        else:
            self.objects[i]['v'] = None
            self.order.remove(i)
        self.show_order()
        self.chosen(i)

    def new_effect(self):
        if self.quiet or self.at < 0:
            return
        e, o = self.value('effect'), self.objects[self.at]
        if bool(e) != bool(o.get('v')):
            m = self.w['objects'].get_model()
            m[self.at][0] = bool(e)
            self.flipped(self.at, bool(e))
        if e:
            v = o['v']
            v['effect'] = e
            keys = [k for k, _ in WAYS.get(e, ())]
            v['way'] = v['way'] if v['way'] in keys else FIRST.get(e, keys[0] if keys else '')
            self.quiet = True
            self.show_value('effect', e)
            self.ways(e, v['way'])
            self.quiet = False
            self.press_preview([self.at])

    def take(self):
        if self.quiet or self.at < 0 or not self.objects[self.at].get('v'):
            return
        v = self.objects[self.at]['v']
        was = v['way']
        for k in ('way', 'sound', 'after', 'intro', 'shape', 'reverse', 'start'):
            x = self.value(k)
            if x is not None and x != 'other':
                v[k] = x
        v['group'] = self.value('group') if self.value('grouped') else 0
        n = seconds(self.value('secs'))
        if n is not None:
            v['secs'] = n
        self.links()
        if v['way'] != was:
            self.press_preview([self.at])

    def turn_secs(self, d):
        self.w['secs'].set_text(clock(max(0, (seconds(self.value('secs')) or 0) + d)))

    # -- the order
    def show_order(self):
        self.quiet = True
        fill_list(self.w['order'], ['%d. %s' % (n + 1, self.objects[i]['name']) for n, i in enumerate(self.order)], self.order.index(self.at) if self.at in self.order else 0, 16)
        self.quiet = False
        self.arrows()

    def arrows(self):
        i = self.order.index(self.at) if self.at in self.order else -1
        self.w['!up'].set_sensitive(i > 0)
        self.w['!down'].set_sensitive(0 <= i < len(self.order) - 1)

    def from_order(self):
        i = picked(self.w['order'])
        if 0 <= i < len(self.order) and self.order[i] != self.at:
            self.w['objects'].set_cursor(Gtk.TreePath(self.order[i]))

    def shift(self, d):
        i = self.order.index(self.at)
        self.order[i], self.order[i + d] = self.order[i + d], self.order[i]
        self.show_order()

    def press_up(self):
        self.shift(-1)

    def press_down(self):
        self.shift(1)

    # -- the picture
    def press_preview(self, only=None):
        if self.timer:
            GLib.source_remove(self.timer)
        run_ = [i for i in (only or self.order) if self.objects[i].get('v')]
        self.plan, t = {}, 0.0
        for i in run_:
            v = self.objects[i]['v']
            n = {'crawl': 1.6, 'appear': .1, 'flash': .6}.get(v['effect'], .7)
            e, s = v['effect'], v['way']
            if e == 'random':
                e = random.choice([k for k, _ in EFFECTS[2:-1]])
                s = random.choice([k for k, _ in WAYS[e]]) if e in WAYS else ''
            self.plan[i] = (t, n, e, s)
            t += n + .15
        self.only, self.end, self.t0 = only, t, GLib.get_monotonic_time()
        self.timer = GLib.timeout_add(30, self.tick) if run_ else 0

    def tick(self):
        self.w['#look'].queue_draw()
        if (GLib.get_monotonic_time() - self.t0) / 1e6 < self.end:
            return True
        self.timer = 0
        self.w['#look'].queue_draw()
        return False

    def draw_look(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        edge(cr, 0, 0, W, H, 'sunken')
        if not self.ready or getattr(self, 'slide', None) is None:
            return False
        k = min((W - 2) / self.slide.get_width(), (H - 2) / self.slide.get_height())
        sw, sh = self.slide.get_width() * k, self.slide.get_height() * k
        cr.translate(round((W - sw) / 2), round((H - sh) / 2))
        cr.rectangle(0, 0, sw, sh); cr.clip()
        full = lambda c: paint_pixbuf(c, self.slide, 0, 0, sw, sh)
        spot = lambda i: [a * b for a, b in zip(self.objects[i]['rect'], (sw, sh, sw, sh))]

        def part(i):
            def draw(c):
                x, y, a, b = spot(i)
                c.rectangle(x - 1, y - 1, a + 2, b + 2); c.clip()
                full(c)
            return draw
        if not self.timer or self.empty is None:
            full(cr)
        else:
            now = (GLib.get_monotonic_time() - self.t0) / 1e6
            paint_pixbuf(cr, self.empty, 0, 0, sw, sh)
            for i in range(len(self.objects)):
                cr.save()
                if i in self.plan:
                    t0, n, e, s = self.plan[i]
                    enter(cr, e, s, max(0, min(1, (now - t0) / n)), spot(i), (sw, sh), part(i))
                else:
                    part(i)(cr)
                cr.restore()
        if self.at >= 0 and not self.timer:
            x, y, a, b = [round(q) for q in spot(self.at)]
            cr.save()
            rgb(cr, SHADOW); cr.set_line_width(3); cr.set_dash([1, 1])
            cr.rectangle(x - .5, y - .5, a, b); cr.stroke()
            cr.restore()
            for hx in (x, x + a // 2, x + a):
                for hy in (y, y + b // 2, y + b):
                    if (hx, hy) != (x + a // 2, y + b // 2):
                        fill(cr, hx - 3, hy - 3, 6, 6, BLACK); fill(cr, hx - 2, hy - 2, 4, 4, WINDOW)
        return False

    def good(self, v):
        for i, o in enumerate(self.objects):
            if o.get('v') and o['v']['start'] == 'auto' and i == self.at and seconds(self.value('secs')) is None:
                return self.wrong('secs', 'The number is invalid. Type a time as minutes and seconds, for example 00:05.')
        v.clear()
        v['effects'] = [dict(self.objects[i]['v'], i=i) for i in self.order]
        return True


# ---- Action Settings

LINKS = [('NEXTPAGE', 'Next Slide'), ('PREVPAGE', 'Previous Slide'), ('FIRSTPAGE', 'First Slide'), ('LASTPAGE', 'Last Slide'), ('STOPPRESENTATION', 'End Show'),
         ('slide', 'Slide...'), ('url', 'URL...'), ('show', 'Other PowerPoint Presentation...'), ('file', 'Other File...')]


class PptAction(Pbox):
    title, W, H = 'Action Settings', 340, 386
    BOOK = (6, 11, 328, 336)

    def content(self):
        o = self.data
        self.old['link'] = 'NEXTPAGE'

        def page(k, head):
            mine = k == 'c'
            have = lambda key, yes=True: key if mine and yes else ''
            macros = bool(o['macros'])
            verbs = bool(o['verbs'])
            r = lambda y, t, v, yes=True, **m: radio(have('what', yes), 25, y, t, v if mine else v == 'none', **m)
            return [frame(15, 39, 309, 226, head), r(66, '&None', 'none'), r(87, '&Hyperlink to:', 'link', same=True),
                    combo(have('link'), 43, 108, 272, LINKS, shown=''), r(132, '&Run program:', 'program', same=True), edit(have('program'), 43, 154, 203),
                    btn('!browse' if mine else '', 256, 154, 60, '&Browse...', off=not mine),
                    r(179, 'Run &macro:', 'macro', macros, same=True), combo(have('macro', macros), 43, 200, 272, o['macros'], shown=''),
                    r(224, 'Object &action:', 'verb', verbs, same=True), combo(have('verb', verbs), 43, 245, 272, o['verbs'], shown=''),
                    check(have('playing'), 25, 284, '&Play sound:'), combo(have('sound'), 43, 305, 272, [s for s in o['sounds'] if s[0] != 'stop'], shown='[No Sound]'), check('', 25, 329, 'Highlight &click' if mine else 'Highlight when mouse &over')]
        return {'': [btn('!ok', 205, 368, 60, 'OK'), btn('!cancel', 274, 368, 60, 'Cancel')], 'Mouse Click': page('c', 'Action on click'), 'Mouse Over': page('o', 'Action on mouse over')}

    def made(self):
        d = self.data.get('link') or {}
        self.link = {'kind': 'NEXTPAGE', 'to': '', 'name': ''}
        self.sound_box('sound')
        if d:
            self.put(d['kind'], d.get('to', ''), d.get('name', ''))
        self.w['link'].connect('changed', self.linked)
        self.changed(['what', 'playing'], self.links)
        self.w['sound'].connect('changed', lambda *_: self.play(self.value('sound')))
        self.links()

    def put(self, kind, to='', name=''):
        """the list shows where the link leads"""
        w = self.w['link']
        self.quiet = True
        if w._values[0] == 'now':
            w.remove(0); w._values.pop(0)
        self.link = {'kind': kind, 'to': to, 'name': name}
        if kind in ('slide', 'url', 'show', 'file'):
            w.insert_text(0, name or to); w._values.insert(0, 'now')
            w.set_active(0)
        else:
            w.set_active(w._values.index(kind))
        self.quiet = False

    quiet = False

    def linked(self, w):
        v = self.value('link')
        if self.quiet or v is None or v == 'now':
            return
        was = self.link
        if v not in ('slide', 'url', 'show', 'file'):
            self.put(v)
            return
        GLib.idle_add(self.pick, v, was)

    def pick(self, v, was):
        self.put(was['kind'], was['to'], was['name'])
        if v == 'slide':
            r = PptToSlide.open(self, {'values': {}, 'slides': self.data['slides'], 'at': was['to'] if was['kind'] == 'slide' else '', 'pictures': {}})
            if r:
                self.put('slide', r['to'], r['name'])
        elif v == 'url':
            r = PptToUrl.open(self, {'values': {'url': was['to'] if was['kind'] == 'url' else 'http://'}})
            if r:
                self.put('url', r['url'], r['url'])
        else:
            d = Gtk.FileChooserDialog(title='Hyperlink to Other PowerPoint Presentation' if v == 'show' else 'Hyperlink to Other File', transient_for=self, modal=True, action=Gtk.FileChooserAction.OPEN)
            d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.ACCEPT)
            if v == 'show':
                f = Gtk.FileFilter(); f.set_name('Presentations and Shows (*.ppt; *.pps; *.pot)')
                for p in ('ppt', 'pps', 'pot', 'pptx', 'ppsx', 'odp'):
                    f.add_pattern('*.' + p); f.add_pattern('*.' + p.upper())
                d.add_filter(f)
            d.set_current_folder(os.path.expanduser('~'))
            u = d.get_uri() if d.run() == Gtk.ResponseType.ACCEPT else None
            d.destroy()
            if u:
                from window import shown_path
                self.put(v, u, shown_path(u))
        return False

    def links(self):
        k = self.value('what')
        for key, v in (('link', 'link'), ('program', 'program'), ('macro', 'macro'), ('verb', 'verb')):
            if key in self.w:
                self.on(key, k == v)
        self.w['!browse'].set_sensitive(k == 'program')
        alone = k == 'none'                                 # one click does one thing in LibreOffice: an action or a sound
        self.on('playing', alone)
        self.on('sound', alone and bool(self.value('playing')))

    def press_browse(self):
        d = Gtk.FileChooserDialog(title='Select a Program to Run', transient_for=self, modal=True, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.ACCEPT)
        d.set_current_folder('/usr/share/applications')
        f = Gtk.FileFilter(); f.set_name('Programs'); f.add_pattern('*.desktop'); f.add_mime_type('application/x-executable'); f.add_mime_type('application/x-shellscript')
        g = Gtk.FileFilter(); g.set_name('All Files (*.*)'); g.add_pattern('*')
        d.add_filter(f); d.add_filter(g)
        p = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if p:
            from window import shown_path
            self.w['program'].set_text(shown_path(GLib.filename_to_uri(p)))

    def good(self, v):
        k = v['what']
        if k == 'link':
            v['link'] = self.link
        elif k == 'program':
            from window import real_path
            t = v['program'].strip().strip('"')
            p = real_path(t) if t else ''
            if p and '/' not in p:
                p = GLib.find_program_in_path(p) or p
            if not p or not os.path.exists(p):
                return self.wrong('program', 'PowerPoint cannot find the program "%s".' % t if t else 'Type the name of the program you want to run.')
            v['program'] = GLib.filename_to_uri(p)
        v['sound'] = v['sound'] if k == 'none' and v['playing'] and v['sound'] else ''
        return True


class PptToSlide(Pinner):
    title, W, H = 'Hyperlink to Slide', 356, 178

    def content(self):
        return [text(6, 14, '&Slide title:'), lst('list', 6, 23, 175, 147), area('#look', 191, 23, 96, 72), btn('!ok', 290, 122, 60, 'OK'), btn('!cancel', 290, 150, 60, 'Cancel')]

    def has(self, key):
        return True

    def made(self):
        s = self.data['slides']
        at = [x[0] for x in s].index(self.data['at']) if self.data['at'] in [x[0] for x in s] else 0
        fill_list(self.w['list'], [x[1] for x in s], at)
        self.w['list'].get_selection().connect('changed', lambda *_: self.look())
        self.w['list'].connect('row-activated', lambda *_: self.on_ok())
        self.up = self.data.get('parent')
        self.look()

    def look(self):
        """the picture of a slide comes from Office"""
        i = picked(self.w['list'])
        self.i = i
        if 0 <= i and i not in PICS:
            asker(self, i)
        self.w['#look'].queue_draw()

    def draw_look(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        pb = PICS.get(getattr(self, 'i', -1))
        if pb:
            paint_pixbuf(cr, pb, 0, 0, W, H)
        edge(cr, 0, 0, W, H, 'sunken')
        return False

    def good(self, v):
        i = picked(self.w['list'])
        v.clear()
        v['to'], v['name'] = self.data['slides'][i]
        return i >= 0


PICS = {}                                                   # number of a slide -> its picture
_wait = []


def asker(win, i):
    """asks Office for the picture of slide i; the answer is told to the box Office knows and lands in PICS"""
    say({'ask': {'slide': i}})
    _wait.append(win)


def got(m):
    PICS[m['slide']] = pixbuf(m['picture'])
    for w in _wait:
        try:
            w.w['#look'].queue_draw()
        except Exception:
            pass
    del _wait[:]


def _told(self, m):
    if 'slide' in m:
        got(m)


Placed.told = _told
Pbox.told = _told


class PptToUrl(Pinner):
    title, W, H = 'Hyperlink To URL', 320, 72

    def content(self):
        return [text(6, 14, '&URL:'), edit('url', 6, 33, 240), btn('!ok', 254, 21, 60, 'OK'), btn('!cancel', 254, 49, 60, 'Cancel')]

    def good(self, v):
        v['url'] = v['url'].strip()
        if v['url'] in ('', 'http://'):
            return self.wrong('url', 'Type the address of the page the link leads to.')
        if '://' not in v['url'] and not v['url'].startswith('mailto:'):
            v['url'] = ('mailto:' if '@' in v['url'] else 'http://') + v['url']
        return True


# ---- Custom Shows

class PptShows(Pbox):
    title, W, H = 'Custom Shows', 325, 186

    def content(self):
        return [text(6, 17, 'C&ustom shows:'), lst('list', 6, 26, 243, 120), btn('!new', 259, 21, 60, '&New...'), btn('!edit', 259, 49, 60, '&Edit...'),
                btn('!remove', 259, 77, 60, '&Remove'), btn('!copy', 259, 105, 60, 'Cop&y'), btn('!cancel', 190, 168, 60, '&Close'), btn('!show', 259, 168, 60, '&Show')]

    def has(self, key):
        return True

    def made(self):
        self.shows = [list(x) for x in self.data['shows']]       # [name, [numbers of slides]]
        self.was = [list(x) for x in self.data['shows']]
        self.w['list'].get_selection().connect('changed', lambda *_: self.links())
        self.w['list'].connect('row-activated', lambda *_: self.press_edit())
        self.then = None
        self.connect('delete-event', lambda *_: self.press_cancel() or True)
        self.show_all_(0)
        self.w['!new'].grab_default()

    def key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.press_cancel()
            return True
        return super().key(w, ev)

    def show_all_(self, at):
        fill_list(self.w['list'], [x[0] for x in self.shows], at)
        self.links()

    def links(self):
        i = picked(self.w['list'])
        for k in ('!edit', '!remove', '!copy', '!show'):
            self.w[k].set_sensitive(0 <= i < len(self.shows))

    def names(self, but=-1):
        return [x[0].lower() for i, x in enumerate(self.shows) if i != but]

    def press_new(self):
        n = 1
        while 'custom show %d' % n in self.names():
            n += 1
        r = PptDefine.open(self, {'values': {'name': 'Custom Show %d' % n}, 'slides': self.data['slides'], 'show': [], 'names': self.names()})
        if r:
            self.shows.append([r['name'], r['show']])
            self.show_all_(len(self.shows) - 1)

    def press_edit(self):
        i = picked(self.w['list'])
        r = PptDefine.open(self, {'values': {'name': self.shows[i][0]}, 'slides': self.data['slides'], 'show': self.shows[i][1], 'names': self.names(i)})
        if r:
            self.shows[i] = [r['name'], r['show']]
            self.show_all_(i)

    def press_remove(self):
        i = picked(self.w['list'])
        del self.shows[i]
        self.show_all_(min(i, len(self.shows) - 1))

    def press_copy(self):
        i = picked(self.w['list'])
        name = 'Copy of ' + self.shows[i][0]
        n = 2
        while name.lower() in self.names():
            name, n = 'Copy (%d) of %s' % (n, self.shows[i][0]), n + 1
        self.shows.append([name, list(self.shows[i][1])])
        self.show_all_(len(self.shows) - 1)

    def press_cancel(self):
        """Close: what was changed stays, as in PowerPoint"""
        if self.shows != self.was or self.then:
            say({'ok': {'shows': self.shows, 'start': self.then}})
        self.destroy()

    def press_show(self):
        self.then = self.shows[picked(self.w['list'])][0]
        self.press_cancel()


class PptDefine(Pinner):
    title, W, H = 'Define Custom Show', 470, 216

    def content(self):
        return [text(6, 20, 'Slide show &name:'), edit('name', 92, 20, 185), text(6, 47, 'Slides in &presentation:'), lst('all', 6, 56, 167, 121),
                btn('!add', 183, 102, 60, '&Add >>'), btn('!remove', 183, 130, 60, '&Remove'), text(252, 47, 'Sl&ides in custom show:'), lst('mine', 252, 56, 167, 121),
                btn('!up', 429, 102, 35, ''), btn('!down', 429, 130, 35, ''), btn('!ok', 335, 198, 60, 'OK'), btn('!cancel', 404, 198, 60, 'Cancel')]

    def has(self, key):
        return True

    def made(self):
        self.mine = list(self.data['show'])
        fill_list(self.w['all'], ['%s %s' % ('(%d)' % (i + 1) if hidden else '%d.' % (i + 1), t) for i, (t, hidden) in enumerate(self.data['slides'])])
        self.w['all'].get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.w['all'].set_rubber_banding(False)
        self.w['all'].connect('row-activated', lambda *_: self.press_add())
        arrow_picture(self.w['!up'], True); arrow_picture(self.w['!down'], False)
        self.w['mine'].get_selection().connect('changed', lambda *_: self.links())
        self.w['name'].set_max_length(31)
        self.fill_mine(0)

    def fill_mine(self, at):
        fill_list(self.w['mine'], ['%d. %s' % (n + 1, self.data['slides'][i][0]) for n, i in enumerate(self.mine)], at)
        self.links()

    def links(self):
        i = picked(self.w['mine'])
        n = len(self.mine)
        self.w['!remove'].set_sensitive(0 <= i < n)
        self.w['!up'].set_sensitive(0 < i < n)
        self.w['!down'].set_sensitive(0 <= i < n - 1)
        self.w['!ok'].set_sensitive(n > 0)

    def press_add(self):
        _m, paths = self.w['all'].get_selection().get_selected_rows()
        for p in paths:
            self.mine.append(p.get_indices()[0])
        self.fill_mine(len(self.mine) - 1)

    def press_remove(self):
        i = picked(self.w['mine'])
        del self.mine[i]
        self.fill_mine(min(i, len(self.mine) - 1))

    def swap(self, d):
        i = picked(self.w['mine'])
        self.mine[i], self.mine[i + d] = self.mine[i + d], self.mine[i]
        self.fill_mine(i + d)

    def press_up(self):
        self.swap(-1)

    def press_down(self):
        self.swap(1)

    def good(self, v):
        name = v['name'].strip()
        if not name:
            return self.wrong('name', 'Type a name for the custom show.')
        if name.lower() in self.data['names']:
            return self.wrong('name', 'A custom show named "%s" already exists. Type another name.' % name)
        v.clear()
        v['name'], v['show'] = name, self.mine
        return bool(self.mine)


# ---- Set Up Show

class PptSetUp(Pbox):
    title, W, H = 'Set Up Show', 412, 278

    def content(self):
        d = self.data
        n = d['count']
        shows = d['shows']
        return [frame(7, 12, 398, 122, 'Show type'), radio('type', 16, 32, 'Presented by a &speaker (full screen)', 'speaker'), radio('type', 16, 52, '&Browsed by an individual (window)', 'window'),
                radio('type', 16, 72, 'Browsed at a &kiosk (full screen)', 'kiosk'), check('', 232, 52, 'Sho&w scrollbar'),
                check('loop', 16, 95, "&Loop continuously until 'Esc'"), check('', 16, 115, 'Show without &narration'), check('still', 232, 95, 'Show without anima&tion'),
                text(232, 117, 'P&en color:'), combo('pen', 290, 117, 104, [(c, t) for t, c in PENS], swatch=False),
                frame(7, 147, 196, 90, 'Slides'), radio('slides', 16, 166, '&All', 'all'), radio('slides', 16, 188, '&From:', 'range', same=True), spin('from', 66, 188, 42, 1, n), text(116, 188, 'T&o:'), spin('to', 140, 188, 42, 1, n),
                radio('slides' if shows else '', 16, 213, '&Custom show:', 'show', same=True), combo('show' if shows else '', 106, 213, 88, [(x, x) for x in shows]),
                frame(212, 147, 193, 90, 'Advance slides'), radio('advance', 221, 166, '&Manually', 'hand'), radio('advance', 221, 188, '&Using timings, if present', 'time'),
                btn('', 7, 257, 118, 'P&rojector Wizard...', off=True), btn('!ok', 276, 257, 60, 'OK'), btn('!cancel', 345, 257, 60, 'Cancel')]

    def made(self):
        self.changed(['type', 'slides'], self.links)
        for k in ('from', 'to'):
            self.w[k].connect('button-press-event', lambda *_: self.show_value('slides', 'range'))
        self.links()

    def links(self):
        kiosk = self.value('type') == 'kiosk'               # a kiosk goes on for ever
        if kiosk:
            self.w['loop'].set_active(True)
        self.on('loop', not kiosk)
        self.on('pen', self.value('type') == 'speaker')
        if 'show' in self.w:
            self.on('show', self.value('slides') == 'show')

    def good(self, v):
        if v['slides'] == 'range' and v['from'] > v['to']:
            v['from'], v['to'] = v['to'], v['from']
        return True


PENS = (('Red', 0xFF0000), ('Black', 0), ('White', 0xFFFFFF), ('Green', 0x008000), ('Blue', 0x0000FF), ('Cyan', 0x00FFFF), ('Magenta', 0xFF00FF), ('Yellow', 0xFFFF00), ('Gray', 0x808080))


# ---- Header and Footer

class PptHeader(Pbox):
    title, W, H = 'Header and Footer', 411, 340
    BOOK = (6, 11, 400, 323)

    def content(self):
        d = self.data

        def page(k, notes):
            y = -1
            add = 26 if notes else 0
            c = [frame(15, 45, 275, 234 if not notes else 247, 'Include on slide' if not notes else 'Include on page'), check(k + 'date', 24, 66, '&Date and time'),
                 radio(k + 'auto', 44, 87, '&Update automatically', True), combo(k + 'format', 62, 108, 176, d['formats']),
                 text(80, 131, '&Language:', off=True), combo('', 81, 150, 95, shown='English (U.S.)'), text(186, 131, '&Calendar type:', off=True), combo('', 186, 150, 95, shown='Western'),
                 radio(k + 'auto', 44, 174, 'Fi&xed', False, same=True), edit(k + 'fixed', 62, 194, 219)]
            if notes:
                c += [check(k + 'header', 24, 215, '&Header'), edit(k + 'headertext', 43, 233, 238), check(k + 'number', 24, 252, '&Page number'),
                      check(k + 'footer', 24, 269, '&Footer') if False else check(k + 'footer', 24, 269, '&Footer'), edit(k + 'footertext', 84, 269, 197)]
            else:
                c += [check(k + 'number', 24, 218, 'Slide &number'), check(k + 'footer', 24, 239, '&Footer'), edit(k + 'footertext', 43, 260, 238),
                      check('notitle', 24, 298, "Don't show on title &slide")]
            c += [btn('!all' if not notes else '!allnotes', 315, 49, 66, 'Appl&y to All'), btn('!ok' if not notes else '', 315, 77, 66, '&Apply', off=notes), btn('!cancel' if not notes else '!cancel2', 315, 105, 66, 'Cancel'),
                  frame(300, 185, 96, 94, 'Preview'), area('#s' if not notes else '#n', 307, 196, 82, 75)]
            return c
        return {'': [], 'Slide': page('s_', False), 'Notes and Handouts': page('n_', True)}

    def made(self):
        for k in ('s_', 'n_'):
            self.changed([k + x for x in ('date', 'auto', 'number', 'footer')] + ([k + 'header'] if k == 'n_' else []), self.links)
        self.w['!all'].grab_default()
        if not self.data.get('one', True):                  # a master is open: only for all
            self.w['!ok'].set_sensitive(False)
        self.links()

    def links(self):
        for k in ('s_', 'n_'):
            on, auto = self.value(k + 'date') or self.w[k + 'date'].get_inconsistent(), self.value(k + 'auto')
            self.on(k + 'auto', bool(on))
            self.on(k + 'format', bool(on and auto)); self.on(k + 'fixed', bool(on and not auto))
            self.on(k + 'footertext', bool(self.value(k + 'footer')))
        self.on('n_headertext', bool(self.value('n_header')))
        self.queue_draw()

    def draw_s(self, w, cr):
        self.draw_page(w, cr, ((6, 4, 66, 11), (8, 21, 64, 42)), (('s_date', 6), ('s_footer', 28), ('s_number', 57)), 67)

    def draw_n(self, w, cr):
        self.draw_page(w, cr, ((24, 14, 34, 22), (20, 40, 42, 22)), (('n_footer', 10), ('n_number', 56)), 67)
        for key, x in (('n_header', 10), ('n_date', 56)):
            self.mark(cr, x, 6, self.ready and self.value(key))

    def mark(self, cr, x, y, on):
        fill(cr, x, y, 16, 4, TEXTCOLOR)
        if not on:
            fill(cr, x + 1, y + 1, 14, 2, WINDOW)

    def draw_page(self, w, cr, frames, marks, y):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        edge(cr, 0, 0, W, H, 'sunken')
        rgb(cr, TEXTCOLOR)
        cr.set_line_width(1); cr.set_dash([3, 3])
        for x, t, a, b in frames:
            cr.rectangle(x + .5, t + .5, a, b); cr.stroke()
        cr.set_dash([])
        for key, x in marks:
            self.mark(cr, x, y, self.ready and self.value(key))
        return False

    def send(self, what):
        v = self.collect()
        v['notitle'] = self.value('notitle')
        v['what'] = what
        say({'ok': v})
        self.destroy()

    def press_all(self):
        self.send('all')

    def press_allnotes(self):
        self.send('notes')

    def press_ok(self):
        self.send('one')

    on_ok = press_ok

    def press_cancel2(self):
        self.destroy()


# ---- Page Setup

SIZES = [('screen', 'On-screen Show', 10, 7.5), ('letter', 'Letter Paper (8.5x11 in)', 10, 7.5), ('a4', 'A4 Paper (210x297 mm)', 10.83, 7.5), ('35mm', '35mm Slides', 11.25, 7.5),
         ('overhead', 'Overhead', 10, 7.5), ('banner', 'Banner', 8, 1), ('custom', 'Custom', 0, 0)]


def inches(t):
    t = t.strip().lower().rstrip('"').replace('in.', '').replace('in', '').strip()
    k = 1
    for unit, f in (('cm', 1 / 2.54), ('mm', 1 / 25.4), ('pt', 1 / 72)):
        if t.endswith(unit):
            t, k = t[:-2], f
    try:
        return round(float(t.replace(',', '.')) * k, 2)
    except ValueError:
        return None


def short(n):
    return ('%.2f' % n).rstrip('0').rstrip('.')


class PptPage(Pbox):
    title, W, H = 'Page Setup', 398, 191

    def content(self):
        return [text(6, 17, '&Slides sized for:'), combo('size', 6, 36, 146, [s[:2] for s in SIZES]), text(6, 64, '&Width:'), spin('width', 6, 83, 53, 0, 0, turn='turn_width'), text(62, 84, 'Inches'),
                text(6, 110, 'H&eight:'), spin('height', 6, 129, 53, 0, 0, turn='turn_height'), text(62, 130, 'Inches'),
                text(6, 156, '&Number slides from:', off=True), spin('', 6, 175, 53, 0, 9999, shown='1'),
                frame(162, 17, 160, 166, 'Orientation'), frame(171, 37, 142, 59, 'Slides'), area('#s', 180, 56, 32, 32), radio('slides', 221, 58, '&Portrait', 'p'), radio('slides', 221, 79, '&Landscape', 'l'),
                frame(171, 114, 142, 59, 'Notes, handouts && outline'), area('#n', 180, 130, 32, 32), radio('notes', 221, 135, 'P&ortrait', 'p'), radio('notes', 221, 156, 'L&andscape', 'l'),
                btn('!ok', 331, 21, 60, 'OK'), btn('!cancel', 331, 49, 60, 'Cancel')]

    def made(self):
        self.quiet = False
        self.w['size'].connect('changed', lambda *_: self.sized())
        for k in ('width', 'height'):
            self.w[k].connect('changed', lambda *_: self.typed())
        self.changed(['slides'], self.turned)
        self.changed(['notes'], self.queue_draw)

    def set2(self, w, h):
        self.quiet = True
        self.w['width'].set_text(short(w)); self.w['height'].set_text(short(h))
        self.show_value('slides', 'l' if w >= h else 'p')
        self.quiet = False
        self.queue_draw()

    def sized(self):
        s = next((x for x in SIZES if x[0] == self.value('size')), None)
        if self.quiet or not s or not s[2]:
            return
        w, h = s[2:]
        self.set2(*(sorted((w, h)) if self.value('slides') == 'p' else (w, h)))

    def typed(self):
        if self.quiet:
            return
        w, h = inches(self.value('width')), inches(self.value('height'))
        self.quiet = True
        self.show_value('size', 'custom')
        if w and h:
            self.show_value('slides', 'l' if w >= h else 'p')
        self.quiet = False
        self.queue_draw()

    def turned(self):
        w, h = inches(self.value('width')), inches(self.value('height'))
        if not self.quiet and w and h and (w >= h) != (self.value('slides') == 'l') and w != h:
            self.set2(h, w)

    def turn(self, key, d):
        n = inches(self.value(key)) or 0
        self.w[key].set_text(short(max(1, min(56, round((n + d * .1) * 10) / 10))))

    def turn_width(self, d):
        self.turn('width', d)

    def turn_height(self, d):
        self.turn('height', d)

    def sheet(self, cr, tall):
        w, h = (26, 32) if tall else (31, 25)
        x, y = (32 - w) // 2, (32 - h) // 2
        fill(cr, x, y, w, h, TEXTCOLOR); fill(cr, x + 1, y + 1, w - 2, h - 2, WINDOW)
        for i in range(7):                                  # the folded corner
            fill(cr, x + w - 7 + i, y, 7 - i, 1 + i - i, FACE)
            fill(cr, x + w - 7 + i, y + i, 7 - i, 1, FACE)
            fill(cr, x + w - 7 + i, y + i, 1, 1, TEXTCOLOR)
        fill(cr, x + w - 7, y, 1, 7, TEXTCOLOR); fill(cr, x + w - 7, y + 6, 7, 1, TEXTCOLOR)
        lay = self.create_pango_layout('A')
        f = Pango.FontDescription()
        f.set_family('Times New Roman'); f.set_weight(Pango.Weight.BOLD); f.set_absolute_size(20 * Pango.SCALE)
        lay.set_font_description(f)
        tw, th = lay.get_pixel_size()
        rgb(cr, TEXTCOLOR)
        cr.move_to(x + (w - tw) // 2, y + (h - th) // 2 + 1)
        PangoCairo.show_layout(cr, lay)

    def draw_s(self, _w, cr):
        self.sheet(cr, self.value('slides') == 'p')

    def draw_n(self, _w, cr):
        self.sheet(cr, self.value('notes') == 'p')

    def good(self, v):
        for k in ('width', 'height'):
            n = inches(v[k])
            if n is None or not 1 <= n <= 56:
                return self.wrong(k, 'The number must be between 1 and 56.')
            v[k] = n
        return True


# ---- Date and Time, Insert Table

class PptDate(Pbox):
    title, W, H = 'Date and Time', 294, 238

    def content(self):
        return [text(6, 17, '&Available formats:'), lst('list', 6, 26, 176, 173), text(191, 17, '&Language:', off=True), combo('', 191, 36, 96, shown='English (U.S.)'),
                text(191, 64, '&Calendar type:', off=True), combo('', 191, 83, 96, shown='Western'), check('auto', 6, 217, '&Update automatically'),
                btn('!ok', 159, 220, 60, 'OK'), btn('!cancel', 228, 220, 60, 'Cancel')]

    def has(self, key):
        return True if key == 'list' else super().has(key)

    def made(self):
        self.fill(self.data.get('at', 0))
        self.w['list'].connect('row-activated', lambda *_: self.on_ok())
        self.changed(['auto'], lambda: self.fill(self.at()))

    def at(self):
        i = picked(self.w['list'])
        return self.seen[i][0] if 0 <= i < len(self.seen) else 0

    def fill(self, at):
        """with Update automatically only what LibreOffice can keep up to date"""
        self.seen = [f for f in self.data['formats'] if f[2] >= 0 or not self.value('auto')]
        keys = [f[0] for f in self.seen]
        fill_list(self.w['list'], [f[1] for f in self.seen], keys.index(at) if at in keys else 0)

    def good(self, v):
        v['format'] = self.at()
        return True


class PptInsertTable(Pbox):
    title, W, H = 'Insert Table', 212, 112

    def content(self):
        return [text(6, 17, 'Number of &columns:'), spin('cols', 6, 36, 60, 1, 25), text(6, 64, 'Number of &rows:'), spin('rows', 6, 83, 60, 1, 25),
                btn('!ok', 145, 21, 60, 'OK'), btn('!cancel', 145, 49, 60, 'Cancel')]


# ---- Find, Replace

class PptFind(Pbox):
    title, W, H = 'Find', 329, 104
    both = False

    def content(self):
        v = self.data
        c = [text(6, 18, 'Fi&nd what:'), combo('find', 6, 36, 240, [(x, x) for x in v['found']], edit=True)]
        y = 65
        if self.both:
            c += [text(6, 58, 'Re&place with:'), combo('with', 6, 76, 240, [(x, x) for x in v['replaced']], edit=True)]
            y = 105
        c += [check('case', 6, y, 'Match &case'), check('word', 6, y + 21, 'Find whole words onl&y'), btn('!next', 257, 21, 66, '&Find Next'), btn('!cancel', 257, 49, 66, 'Close')]
        if self.both:
            c += [btn('!replace', 257, 77, 66, '&Replace'), btn('!rest', 257, 105, 66, 'Replace &All')]
        else:
            c += [btn('!change', 257, 77, 66, '&Replace...')]
        return c

    def made(self):
        self.set_modal(False)
        self.w['!next'].grab_default()
        e = self.w['find'].get_child()
        e.connect('changed', lambda *_: self.links())
        e.connect('activate', lambda *_: self.press_next())
        e.select_region(0, -1)
        self.links()

    def links(self):
        for k in ('!next', '!replace', '!rest'):
            if k in self.w:
                self.w[k].set_sensitive(bool(self.value('find')))

    def send(self, act):
        v = self.collect()
        v['act'] = act
        for k in ('find', 'with'):
            if k in v and v[k]:
                w = self.w[k]
                if v[k] not in w._values:
                    w._values.insert(0, v[k]); w.prepend_text(v[k])
        say({'ask': v})

    def press_next(self):
        self.send('next')

    def press_replace(self):
        self.send('replace')

    def press_rest(self):
        self.send('all')

    def press_change(self):
        self.send('change')

    def hold(self):
        """LibreOffice brings its window forward when it has searched; here the box, or its message, keeps the keyboard"""
        w = next((t for t in Gtk.Window.list_toplevels() if t is not self and t.get_visible() and t.get_transient_for() is self), self)
        if self.get_window() is not None and w.get_window() is not None and not w.is_active():
            w.present_with_time(GdkX11.x11_get_server_time(w.get_window()))
        return False

    def told(self, m):
        if not m.get('quit'):
            for ms in (60, 250, 600):
                GLib.timeout_add(ms, self.hold)
        if 'say' in m:
            message(self, m['say'], Gtk.MessageType.INFO, PP)
        if m.get('quit'):
            self.destroy()

    def key(self, w, ev):
        return super().key(w, ev)


class PptReplace(PptFind):
    title, W, H = 'Replace', 329, 144
    both = True


# ---- Print

WHAT = [('s', 'Slides'), ('h', 'Handouts'), ('n', 'Notes Pages'), ('o', 'Outline View')]


class PptPrint(Pbox):
    title, W, H = 'Print', 414, 441

    def content(self):
        d, D = self.data, 43
        names = [(p['name'], p['title']) for p in d['printers']]
        shows = d['shows']
        return [frame(6, 17, 402, 107, 'Printer'), text(14, 41, '&Name:'), combo('printer', 73, 41, 242, names), btn('!properties', 331, 41, 61, '&Properties'),
                text(14, 61, 'Status:'), text(73, 61, ' ', 250, key='#status'), text(14, 77, 'Type:'), text(73, 77, ' ', 250, key='#type'),
                text(14, 93, 'Where:'), text(73, 93, ' ', 250, key='#where'), text(14, 109, 'Comment:'), text(73, 109, ' ', 230, key='#comment'), check('tofile', 326, 107, 'Print to fi&le'),
                frame(6, 99 + D, 277, 137, 'Print range'), radio('range', 16, 120 + D, '&All', 'all'), radio('range', 102, 120 + D, 'Curr&ent slide', 'one'),
                radio('range' if d['chosen'] else '', 193, 120 + D, '&Selection', 'chosen'), radio('range' if shows else '', 16, 148 + D, 'Custo&m Show:', 'show', same=True),
                combo('show' if shows else '', 114, 148 + D, 159, [(x, x) for x in shows]), radio('range', 16, 179 + D, 'Sl&ides:', 'list', same=True), edit('list', 76, 179 + D, 197),
                text(14, 206 + D, 'Enter slide numbers and/or slide ranges. For example,'), text(14, 219 + D, '1,3,5-12'),
                frame(292, 99 + D, 117, 137, 'Copies'), text(305, 119 + D, 'Number of &copies:'), spin('copies', 320, 138 + D, 59, 1, 9999), area('#collate', 305, 162 + D, 94, 42), check('collate', 323, 219 + D, 'Colla&te'),
                text(6, 254 + D, 'Print &what:'), combo('what', 6, 273 + D, 127, WHAT),
                frame(144, 254 + D, 264, 69, 'Handouts'), text(153, 278 + D, 'Slides pe&r page:'), combo('per', 239, 278 + D, 38, [(n, str(n)) for n in (2, 3, 4, 6, 9)]),
                text(153, 306 + D, 'Order:'), radio('order', 198, 306 + D, 'Hori&zontal', True), radio('order', 278, 306 + D, '&Vertical', False), area('#sheet', 348, 262 + D, 44, 57),
                check('grays', 6, 342 + D, '&Grayscale'), check('black', 6, 363 + D, 'P&ure black and white'), check('', 6, 384 + D, 'Include an&imations'),
                check('fit', 143, 342 + D, 'Scale to &fit paper'), check('frame', 143, 363 + D, 'Fra&me slides'), check('hidden' if d['hidden'] else '', 143, 384 + D, 'Print &hidden slides'),
                btn('!ok', 279, 380 + D, 60, 'OK'), btn('!cancel', 348, 380 + D, 60, 'Cancel')]

    def made(self):
        self.changed(['printer', 'tofile'], self.told_printer)
        self.changed(['what'], lambda: self.w['frame'].set_active(self.value('what') != 's'))
        self.changed(['what', 'range', 'per', 'order', 'collate'], self.links)
        for a, b in (('grays', 'black'), ('black', 'grays')):
            self.w[a].connect('toggled', lambda c, b=b: self.w[b].set_active(False) if c.get_active() else None)
        e = self.w['list']
        for s in ('button-press-event', 'key-press-event'):
            e.connect(s, lambda _w, ev: None if ev.type == Gdk.EventType.KEY_PRESS and ev.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Escape) else self.show_value('range', 'list'))
        self.w['copies'].connect('changed', lambda *_: self.links())
        self.told_printer()
        self.links()

    def first(self):
        if self.get_mapped() and self.get_focus() is None:
            self.w['copies'].grab_focus()                   # the number of copies stands marked, as in PowerPoint
            self.set_focus_visible(self._keys)
        return False

    def told_printer(self):
        p = next((p for p in self.data['printers'] if p['name'] == self.value('printer')), {})
        for k in ('status', 'type', 'where', 'comment'):
            self.w['#' + k].set_text(p.get(k, ''))
        self.w['!ok'].set_sensitive(bool(p) or bool(self.value('tofile')))
        if not p:
            self.w['#status'].set_text('No printer is installed.')
        self.w['!properties'].set_sensitive(bool(p))

    def links(self):
        h = self.value('what') == 'h'
        self.on('per', h)
        self.on('order', h and self.value('per') in (4, 6, 9))
        self.on('collate', self.value('copies') not in ('', '1'))
        if 'show' in self.w:
            self.on('show', self.value('range') == 'show')
        self.queue_draw()

    def press_properties(self):
        say({'ask': {'printer': self.value('printer')}})

    def leaf(self, cr, x, y, n, on=True):
        fill(cr, x + 1, y + 1, 18, 23, TEXTCOLOR); fill(cr, x, y, 18, 23, TEXTCOLOR); fill(cr, x + 1, y + 1, 16, 21, WINDOW)
        lay = self.create_pango_layout(str(n))
        rgb(cr, TEXTCOLOR)
        cr.move_to(x + 9, y + 8)
        PangoCairo.show_layout(cr, lay)

    def draw_collate(self, _w, cr):
        together = self.value('collate')
        for i in range(2 if together else 3):
            for n in range(3 if together else 2, 0, -1):
                if together:
                    self.leaf(cr, i * 50 + (n - 1) * 12, 17 - (n - 1) * 8, n)
                else:
                    self.leaf(cr, i * 32 + (n - 1) * 8, 14 - (n - 1) * 8, i + 1)

    def draw_sheet(self, _w, cr):
        fill(cr, 1, 1, 43, 56, TEXTCOLOR); fill(cr, 0, 0, 43, 56, TEXTCOLOR); fill(cr, 1, 1, 41, 54, WINDOW)
        n = self.value('per') or 6
        c, r = {2: (1, 2), 3: (1, 3), 4: (2, 2), 6: (2, 3), 9: (3, 3)}[n]
        w, h = {1: 22, 2: 15, 3: 11}[c], {2: 16, 3: 12}[r]
        on = self.w['per'].get_sensitive() if 'per' in self.w else False
        for i in range(n):
            a, b = divmod(i, c)
            k = i + 1 if self.value('order') or n < 4 else b * r + a + 1
            x = (4 if n == 3 else (43 - c * w - (c - 1) * 3) // 2) + b * (w + 3)
            y = (56 - r * h - (r - 1) * 3) // 2 + a * (h + 3)
            fill(cr, x, y, w, h, TEXTCOLOR); fill(cr, x + 1, y + 1, w - 2, h - 2, WINDOW)
            lay = self.create_pango_layout(str(k))
            tw, th = lay.get_pixel_size()
            rgb(cr, TEXTCOLOR if on else SHADOW)
            cr.move_to(x + w - tw - 2, y + (h - th) // 2)
            PangoCairo.show_layout(cr, lay)
            if n == 3:
                for q in range(3):
                    fill(cr, 29, y + 2 + q * 4, 11, 1, SHADOW)

    def good(self, v):
        if v['range'] == 'list':
            n = self.data['count']
            out = []
            for p in v['list'].replace(';', ',').split(','):
                a, dash, b = p.strip().partition('-')
                try:
                    if p.strip():
                        a = int(a or 1); b = int(b or n) if dash else a
                        if not 1 <= a <= n or not 1 <= b <= n:
                            raise ValueError
                        out += range(a, b + 1) if a <= b else range(a, b - 1, -1)
                except ValueError:
                    return self.wrong('list', 'PowerPoint cannot print the slides you typed. Type the numbers of slides between 1 and %d, for example 1,3,5-12.' % n)
            if not out:
                return self.wrong('list', 'Type the numbers of the slides you want to print, for example 1,3,5-12.')
            v['pages'] = out
        if v['tofile']:
            d = Gtk.FileChooserDialog(title='Print to File', transient_for=self, modal=True, action=Gtk.FileChooserAction.SAVE)
            d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'Save', Gtk.ResponseType.ACCEPT)
            d.set_do_overwrite_confirmation(True)
            d.set_current_folder(os.path.expanduser('~'))
            d.set_current_name(self.data['name'] + '.prn')
            f = d.get_uri() if d.run() == Gtk.ResponseType.ACCEPT else None
            d.destroy()
            if not f:
                return False
            v['file'] = f
        return True


# ---- during a show

class PptNavigator(Pbox):
    title, W, H = 'Slide Navigator', 336, 236

    def content(self):
        return [text(6, 17, 'Slide &titles:'), lst('list', 6, 26, 246, 144), text(6, 192, 'Last slide viewed:'), text(100, 192, self.data['last'], w=150), text(6, 215, '&Show:'),
                combo('show', 44, 215, 208, [('', 'All Slides')] + [(x, x) for x in self.data['shows']]), btn('!ok', 264, 26, 66, '&Go To'), btn('!cancel', 264, 54, 66, 'Cancel')]

    def has(self, key):
        return True if key == 'list' else super().has(key)

    def made(self):
        self.fill()
        self.w['list'].connect('row-activated', lambda *_: self.on_ok())
        self.changed(['show'], self.fill)

    def fill(self):
        s = self.value('show')
        self.numbers = self.data['shows'][s] if s else list(range(len(self.data['slides'])))
        rows_ = [('%d. %s' if self.data['slides'][n][1] else '(%d) %s') % (n + 1, self.data['slides'][n][0]) for n in self.numbers]
        fill_list(self.w['list'], rows_, self.numbers.index(self.data['at']) if self.data['at'] in self.numbers else 0)

    def good(self, v):
        i = picked(self.w['list'])
        if not 0 <= i < len(self.numbers):
            return False
        v['go'] = self.numbers[i] + 1
        return True


class PptNotes(Pbox):
    title, W, H = 'Speaker Notes', 330, 240

    def content(self):
        return [text(6, 15, 'Slide: %d' % self.data['slide']), area('notes', 6, 26, 318, 176), btn('!ok', 257, 211, 67, '&Close')]

    def has(self, key):
        return True if key == 'notes' else super().has(key)

    def area(self, key, o):
        if key != 'notes':
            return super().area(key, o)
        self.words = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=3, right_margin=3, accepts_tab=False)
        self.words.get_buffer().set_text(self.data['notes'])
        self.words.get_buffer().place_cursor(self.words.get_buffer().get_start_iter())
        s = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        s.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.ALWAYS)
        s.add(self.words)
        return s

    def good(self, v):
        b = self.words.get_buffer()
        v['notes'] = b.get_text(b.get_start_iter(), b.get_end_iter(), True)
        return True


class PptShowHelp(Pbox):
    title, W, H = 'Slide Show Help', 540, 356

    def content(self):
        c = [frame(8, 14, 524, 300, 'During the slide show:')]
        for i, (k, what) in enumerate(self.data['lines']):
            c += [text(18, 34 + i * 15, k.replace('&', '&&'), w=306), text(330, 34 + i * 15, what, w=196)]
        return c + [btn('!ok', 232, 336, 75, 'OK')]


# ---- Slides from Files

class PptFinder(Pbox):
    title, W, H = 'Slide Finder', 487, 330
    BOOK = (6, 6, 475, 288)

    def content(self):
        return {'': [btn('!insert', 250, 312, 73, '&Insert'), btn('!all', 329, 312, 73, 'I&nsert All'), btn('!cancel', 408, 312, 73, 'Close')],
                'Find Presentation': [text(16, 45, '&File:'), edit('file', 44, 45, 262), btn('!browse', 316, 45, 73, '&Browse...'), btn('!display', 397, 45, 73, '&Display'),
                                      text(16, 73, '&Select slides:'), area('slides', 16, 82, 454, 172), btn('!add', 16, 272, 130, '&Add to Favorites...'),
                                      check('titles', 330, 273, 'Show &titles only')],
                'List of Favorites': [lst('favorites', 16, 36, 370, 246), btn('!open', 397, 46, 73, '&Display'), btn('!remove', 397, 74, 73, '&Remove')]}

    def has(self, key):
        return True

    def area(self, key, o):
        if key != 'slides':
            return super().area(key, o)
        self.look = Gtk.DrawingArea()
        self.look.set_can_focus(True)
        self.look.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.look.connect('draw', self.draw_slides)
        self.look.connect('button-press-event', self.clicked)
        self.look.connect('key-press-event', self.arrows)
        self.look.connect('focus-in-event', lambda *_: self.look.queue_draw())
        self.look.connect('focus-out-event', lambda *_: self.look.queue_draw())
        s = self.scroll = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        s.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.AUTOMATIC)
        s.set_overlay_scrolling(False)
        s.add(self.look)
        return s

    def made(self):
        self.slides, self.pictures, self.marked, self.at = [], {}, set(), 0
        self.favorites = list(self.data['favorites'])
        self.w['titles'].connect('toggled', lambda *_: self.laid())
        self.w['file'].connect('changed', lambda *_: self.links())
        self.w['favorites'].connect('row-activated', lambda *_: self.press_open())
        self.show_favorites()
        self.links()
        self.w['file'].grab_focus()

    def links(self):
        self.w['!display'].set_sensitive(bool(self.value('file').strip()))
        self.w['!add'].set_sensitive(bool(self.slides))
        self.w['!insert'].set_sensitive(bool(self.marked))
        self.w['!all'].set_sensitive(bool(self.slides))
        for k in ('!open', '!remove'):
            self.w[k].set_sensitive(bool(self.favorites))
        (self.w['!insert'] if self.marked else self.w['!display'] if self.value('file').strip() else self.w['!cancel']).grab_default()

    def show_favorites(self, at=0):
        fill_list(self.w['favorites'], [self.name_of(f) for f in self.favorites], at)

    @staticmethod
    def name_of(path):
        import shellns
        return shellns.to_win(path)

    @staticmethod
    def path_of(name):
        import shellns
        name = name.strip().strip('"')
        try:
            return shellns.from_win(name) if ':' in name[:3] or '\\' in name else os.path.join(os.path.expanduser('~'), name)
        except Exception:
            return name

    def press_browse(self):
        d = Gtk.FileChooserDialog(title='Browse', transient_for=self, modal=True, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'Open', Gtk.ResponseType.ACCEPT)
        f = Gtk.FileFilter()
        f.set_name('Presentations and Shows (*.ppt; *.pps; *.pptx; *.odp)')
        for p in ('ppt', 'pps', 'pot', 'pptx', 'ppsx', 'odp', 'otp'):
            f.add_pattern('*.' + p); f.add_pattern('*.' + p.upper())
        d.add_filter(f)
        d.set_current_folder(os.path.expanduser('~'))
        got = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if got:
            self.w['file'].set_text(self.name_of(got))
            self.press_display()

    def press_display(self):
        self.file = self.path_of(self.value('file'))
        say({'ask': {'display': self.file}})

    def press_open(self):
        i = picked(self.w['favorites'])
        if 0 <= i < len(self.favorites):
            self.w['file'].set_text(self.name_of(self.favorites[i]))
            self.tabs.choose('Find Presentation')
            self.press_display()

    def press_remove(self):
        i = picked(self.w['favorites'])
        if 0 <= i < len(self.favorites):
            del self.favorites[i]
            self.keep(min(i, len(self.favorites) - 1))

    def press_add(self):
        if self.file not in self.favorites:
            self.favorites.append(self.file)
            self.keep(len(self.favorites) - 1)

    def keep(self, at):
        say({'ask': {'favorites': self.favorites}})
        self.show_favorites(at)
        self.links()

    def press_insert(self):
        say({'ask': {'insert': sorted(self.marked)}})

    def press_all(self):
        say({'ask': {'insert': list(range(len(self.slides)))}})

    def on_ok(self, *_):
        self.press_insert() if self.marked else self.press_display() if self.value('file').strip() else self.destroy()

    def told(self, m):
        if 'slides' in m:
            self.slides, self.pictures, self.marked, self.at = m['slides'], {}, {0} if m['slides'] else set(), 0
            self.laid()
            if self.slides:
                say({'ask': {'picture': 0}})
                self.look.grab_focus()
        if 'picture' in m:
            self.pictures[m['picture']] = pixbuf(m['data'])
            self.look.queue_draw()
            if m['picture'] + 1 < len(self.slides):
                say({'ask': {'picture': m['picture'] + 1}})
        if 'done' in m:
            self.marked = set()
            self.laid()
        if 'say' in m:
            message(self, m['say'], Gtk.MessageType.WARNING, PP)

    # -- the slides
    PW, PH, STEP = 132, 99, 147

    def laid(self):
        n = len(self.slides)
        if self.value('titles'):
            self.look.set_size_request(10, max(10, n * 16 + 4))
        else:
            self.look.set_size_request(max(10, n * self.STEP + 12), 10)
        self.links()
        self.look.queue_draw()

    def place(self, i):
        return (2, 2 + i * 16, 400, 16) if self.value('titles') else (12 + i * self.STEP, 12, self.PW, self.PH)

    def draw_slides(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        lay = w.create_pango_layout('')
        lay.set_ellipsize(Pango.EllipsizeMode.END)
        for i, t in enumerate(self.slides):
            x, y, a, b = self.place(i)
            on = i in self.marked
            lay.set_text('%d. %s' % (i + 1, t), -1)
            if self.value('titles'):
                lay.set_width(-1)
                tw = lay.get_pixel_size()[0] + 6
                if on:
                    fill(cr, x, y, tw, b, SEL)
                rgb(cr, SELTEXT if on else TEXTCOLOR); cr.move_to(x + 3, y + 1); PangoCairo.show_layout(cr, lay)
                continue
            if on:
                fill(cr, x - 5, y - 5, a + 10, b + 10, SEL); fill(cr, x - 3, y - 3, a + 6, b + 6, WINDOW)
            fill(cr, x - 1, y - 1, a + 2, b + 2, TEXTCOLOR); fill(cr, x, y, a, b, WINDOW)
            p = self.pictures.get(i)
            if p:
                paint_pixbuf(cr, p, x, y, a, b)
            lay.set_width(a * Pango.SCALE)
            rgb(cr, TEXTCOLOR); cr.move_to(x, y + b + 10); PangoCairo.show_layout(cr, lay)
        return False

    def clicked(self, w, ev):
        w.grab_focus()
        i = next((i for i in range(len(self.slides)) for x, y, a, b in (self.place(i),) if x <= ev.x < x + a and y <= ev.y < y + b), None)
        if i is None:
            return True
        self.at = i
        self.marked ^= {i}                                  # each click takes a slide in or out, as in PowerPoint
        self.links()
        w.queue_draw()
        return True

    def arrows(self, _w, ev):
        if not self.slides:
            return False
        d = {Gdk.KEY_Right: 1, Gdk.KEY_Down: 1, Gdk.KEY_Left: -1, Gdk.KEY_Up: -1}.get(ev.keyval)
        if d:
            self.at = max(0, min(len(self.slides) - 1, self.at + d))
            self.marked = self.marked | {self.at} if ev.state & Gdk.ModifierType.SHIFT_MASK else {self.at}
        elif ev.keyval == Gdk.KEY_space:
            self.marked ^= {self.at}
        else:
            return False
        x, y, a, b = self.place(self.at)
        self.scroll.get_hadjustment().clamp_page(x - 12, x + a + 12)
        self.scroll.get_vadjustment().clamp_page(y, y + b)
        self.links()
        self.look.queue_draw()
        return True


# ---- Record Sound

class PptRecord(Pbox):
    title, W, H = 'Record Sound', 268, 92

    def content(self):
        return [text(8, 19, '&Name:'), edit('name', 46, 19, 132), text(8, 47, 'Total sound length:'), text(112, 47, '0', key='#length', w=60),
                btn('!play', 40, 74, 40, ''), btn('!stop', 86, 74, 40, ''), btn('!record', 132, 74, 40, ''), btn('!ok', 190, 19, 70, 'OK'), btn('!cancel', 190, 47, 70, 'Cancel')]

    def has(self, key):
        return True

    def made(self):
        import tempfile
        self.file = os.path.join(tempfile.mkdtemp(prefix='sound', dir=os.environ.get('XDG_RUNTIME_DIR')), 'Recorded Sound.wav')
        self.child, self.kept, self.sent, self.new = None, 0.0, False, False
        for k in ('play', 'stop', 'record'):
            a = Gtk.DrawingArea()
            a.connect('draw', self.sign, k)
            b = self.w['!' + k]
            for c in b.get_children():
                b.remove(c)
            b.add(a); a.show()
        self.links()
        self.connect('destroy', lambda *_: self.clean())

    def sign(self, w, cr, k):
        x, y = w.get_allocated_width() // 2, w.get_allocated_height() // 2
        on = w.get_parent().is_sensitive()
        rgb(cr, (INK if k != 'record' else (255, 0, 0)) if on else SHADOW)
        if k == 'play':
            cr.move_to(x - 3, y - 5); cr.line_to(x + 4, y); cr.line_to(x - 3, y + 5)
        elif k == 'stop':
            cr.rectangle(x - 4, y - 4, 8, 8)
        else:
            cr.arc(x, y, 4.5, 0, 7)
        cr.fill()
        return False

    def links(self):
        busy = self.child is not None
        self.w['!stop'].set_sensitive(busy)
        self.w['!record'].set_sensitive(not busy)
        self.w['!play'].set_sensitive(not busy and self.kept > 0)
        self.w['!ok'].set_sensitive(self.kept > 0 and not (busy and self.new))

    def begin(self, cmd, new):
        import subprocess
        try:
            self.child = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            message(self, 'The sound device could not be opened.', Gtk.MessageType.WARNING, PP)
            return
        self.new, self.t0 = new, GLib.get_monotonic_time()
        GLib.timeout_add(100, self.tick)
        self.links()

    def press_record(self):
        self.begin(['pw-record', '--rate', '22050', '--channels', '1', self.file], True)

    def press_play(self):
        self.begin(['pw-play', self.file], False)

    def press_stop(self):
        if self.child:
            import signal
            self.child.send_signal(signal.SIGINT)

    def tick(self):
        s = (GLib.get_monotonic_time() - self.t0) / 1e6
        if self.new:
            self.w['#length'].set_text('%.1f' % s)
        if self.child.poll() is None:
            return True
        self.child = None
        if self.new:
            self.kept = s if os.path.isfile(self.file) and os.path.getsize(self.file) > 100 else 0
            if not self.kept:
                message(self, 'Nothing was recorded. Make sure that a microphone is connected.', Gtk.MessageType.WARNING, PP)
        self.links()
        return False

    def good(self, v):
        self.press_stop()                                       # still being played
        v['file'], self.sent = self.file, True
        return True

    def clean(self):
        self.press_stop()
        if not self.sent:
            import shutil
            shutil.rmtree(os.path.dirname(self.file), ignore_errors=True)


# ---- Insert ClipArt

class Clips(Gtk.DrawingArea):
    """the clips of one page, four in a row: [picture, name, clip]"""
    CW, CH, ROW = 97, 76, 4

    def __init__(self, box):
        super().__init__()
        self.box, self.lines, self.at, self.scroll = box, [], 0, None
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('draw', self.paint)
        self.connect('button-press-event', self.clicked)
        self.connect('key-press-event', self.arrows)
        for s in ('focus-in-event', 'focus-out-event'):
            self.connect(s, lambda *_: self.queue_draw())

    def give(self, lines):
        self.lines, self.at = lines, 0
        self.set_size_request(10, (len(lines) + self.ROW - 1) // self.ROW * self.CH + 4)
        self.scroll.get_vadjustment().set_value(0)
        self.queue_draw()

    def now(self):
        return self.lines[self.at][2] if self.lines else None

    def paint(self, w, cr):
        fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), WINDOW)
        lay = w.create_pango_layout('')
        lay.set_width((self.CW - 6) * Pango.SCALE); lay.set_alignment(Pango.Alignment.CENTER)
        lay.set_ellipsize(Pango.EllipsizeMode.END)
        _x1, top, _x2, end = cr.clip_extents()
        for i, (pic, name, _c) in enumerate(self.lines):
            x, y = i % self.ROW * self.CW + 1, i // self.ROW * self.CH + 2
            if y > end or y + self.CH < top:
                continue
            on = i == self.at
            if on:
                fill(cr, x, y, self.CW - 2, self.CH - 2, SEL); fill(cr, x + 22, y + 3, 52, 52, WINDOW)
            paint_pixbuf(cr, pic, x + 24, y + 5, 48, 48)
            lay.set_text(name, -1)
            rgb(cr, SELTEXT if on else TEXTCOLOR); cr.move_to(x + 2, y + 57); PangoCairo.show_layout(cr, lay)
        return False

    def go(self, i):
        if self.lines:
            self.at = max(0, min(len(self.lines) - 1, i))
            y = self.at // self.ROW * self.CH
            self.scroll.get_vadjustment().clamp_page(y, y + self.CH + 2)
            self.queue_draw()
            self.box.links()

    def clicked(self, _w, ev):
        self.grab_focus()
        c, r = int(ev.x) // self.CW, int(ev.y) // self.CH
        if c < self.ROW and r * self.ROW + c < len(self.lines):
            self.go(r * self.ROW + c)
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                self.box.press_insert()
        return True

    def arrows(self, _w, ev):
        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        step = {Gdk.KEY_Right: 1, Gdk.KEY_Left: -1, Gdk.KEY_Down: self.ROW, Gdk.KEY_Up: -self.ROW, Gdk.KEY_Page_Down: 3 * self.ROW, Gdk.KEY_Page_Up: -3 * self.ROW,
                Gdk.KEY_Home: -10 ** 6, Gdk.KEY_End: 10 ** 6}.get(ev.keyval)
        if step is not None:
            if 0 <= self.at + step < len(self.lines) or abs(step) > self.ROW:
                self.go(self.at + step)
            return True
        c = chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower()
        if c.isalnum():                                         # a letter: the next name that begins with it
            n = len(self.lines)
            self.go(next((k % n for k in range(self.at + 1, self.at + n + 1) if self.lines[k % n][1].lower().startswith(c)), self.at))
            return True
        return False


class PptClips(Pbox):
    """no picture of the real window was found; the names of its parts are from Office 2000's help"""
    title, W, H = 'Insert ClipArt', 436, 346
    BOOK = (6, 36, 424, 274)
    PAGES = (('p', 'Pictures'), ('s', 'Sounds'), ('m', 'Motion Clips'))

    WHO = {'word': 'Word', 'excel': 'Excel', 'powerpoint': 'PowerPoint'}

    def content(self):
        self.PAGES = tuple(p for p in PptClips.PAGES if p[0] in self.data['pages'])
        c = {'': [text(6, 18, '&Search for clips:'), edit('find', 92, 18, 200), btn('!bring', 330, 18, 100, '&Import Clips...'),
                  btn('!back', 6, 328, 100, '&All Categories'), btn('!insert', 276, 328, 73, 'I&nsert'), btn('!cancel', 357, 328, 73, 'Close')]}
        for k, name in self.PAGES:
            c[name] = [area('#' + k, 14, 64, 408, 238)]
        return c

    def has(self, key):
        return True

    def area(self, key, o):
        if len(key) != 2:
            return super().area(key, o)
        v = Clips(self)
        s = v.scroll = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        s.set_overlay_scrolling(False)
        s.add(v)
        self.views = getattr(self, 'views', {})
        self.views[key[1]] = v
        return s

    def made(self):
        self.clips, self.wait, self.kept, self.at = self.data['clips'], [], {}, dict.fromkeys('psm')
        for k, _name in self.PAGES:
            self.fill(k)
        self.w['find'].connect('activate', lambda *_: self.search())
        self.tabs.book.connect('notify::visible-child', lambda *_: self.links())
        self.connect('map', lambda *_: GLib.idle_add(lambda: self.tabs.choose(dict(self.PAGES)[self.data['start']]) and False))
        self.links()

    def now(self):
        name = self.tabs.book.get_visible_child_name()
        return next((k for k, n in self.PAGES if n == name), self.data['start'])     # there is no page before the window is on the screen

    def fill(self, k, theme=None, words=None):
        """the categories, the clips of one of them, or what was found"""
        self.at[k] = theme or words
        mine = [c for c in self.clips if c[0] == k]
        if words:
            lines = [(c[3], c) for c in mine if all(w in (c[3] + ' ' + c[1]).lower() for w in words.lower().split())]
        elif theme:
            lines = [(c[3], c) for c in mine if c[1] == theme]
        else:
            first = {}
            for c in mine:
                first.setdefault(c[1], c)
            lines = [(n, [k, n, first[n][2], None]) for n in sorted(first)]
        v = self.views[k]
        self.wait = [x for x in self.wait if x[0] != k]
        rows = []
        for name, c in lines:
            rows.append([self.kept.get((c[1], c[2])) or self.sign(k), name, c])
            if k == 'p' and (c[1], c[2]) not in self.kept:
                self.wait.append((k, c[1], c[2]))
        v.give(rows)
        self.more()
        return len(lines)

    def more(self):
        if self.wait:
            say({'ask': {'thumb': self.wait[0][1:]}})

    def sign(self, k):
        """a picture for what has none: a loudspeaker, a strip of film"""
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 48, 48)
        cr = cairo.Context(s)
        if k == 's':
            fill(cr, 12, 18, 8, 12, TEXTCOLOR)
            cr.move_to(20, 18); cr.line_to(30, 9); cr.line_to(30, 39); cr.line_to(20, 30); cr.fill()
            cr.set_line_width(2)
            for r in (6, 11):
                cr.arc(31, 24, r, -.8, .8); cr.stroke()
        elif k == 'm':
            fill(cr, 6, 10, 36, 28, TEXTCOLOR); fill(cr, 10, 17, 28, 14, WINDOW)
            for x in range(9, 40, 6):
                fill(cr, x, 12, 3, 3, WINDOW); fill(cr, x, 33, 3, 3, WINDOW)
        return Gdk.pixbuf_get_from_surface(s, 0, 0, 48, 48)

    def chosen(self):
        return self.views[self.now()].now()

    def links(self):
        if not self.ready:
            return
        c = self.chosen()
        self.w['!insert'].set_sensitive(c is not None)
        self.w['!insert'].set_label('I&nsert'.replace('&', '_') if c is None or c[3] is not None else '_Open'); self.w['!insert'].set_use_underline(True)
        self.w['!back'].set_sensitive(self.at[self.now()] is not None)

    def press_insert(self):
        c = self.chosen()
        if c is None:
            return
        if c[3] is None:
            self.fill(self.now(), theme=c[1])
            self.views[self.now()].grab_focus()
            self.links()
        else:
            auto = None
            if c[0] != 'p':
                d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, title=PP,
                                      text='Do you want your %s to play automatically in the slide show? If not, it will play when you click it.' % ('sound' if c[0] == 's' else 'movie'))
                for name, a in (('_Cancel', Gtk.ResponseType.CANCEL), ('_No', Gtk.ResponseType.NO), ('_Yes', Gtk.ResponseType.YES)):
                    d.add_button(name, a)
                d.set_default_response(Gtk.ResponseType.YES)
                a = d.run()
                d.destroy()
                if a not in (Gtk.ResponseType.YES, Gtk.ResponseType.NO):
                    return
                auto = a == Gtk.ResponseType.YES
            say({'ask': {'insert': c, 'auto': auto}})

    def press_back(self):
        self.w['find'].set_text('')
        self.fill(self.now())
        self.views[self.now()].grab_focus()
        self.links()

    def search(self):
        words = self.value('find').strip()
        if not self.fill(self.now(), words=words or None):
            message(self, 'No clips match your search. Type another word, or click All Categories.', Gtk.MessageType.INFO, 'Microsoft ' + self.WHO[self.app])
        self.links()

    def press_bring(self):
        d = Gtk.FileChooserDialog(title='Add clip to Clip Gallery', transient_for=self, modal=True, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'Import', Gtk.ResponseType.ACCEPT)
        d.set_current_folder(os.path.expanduser('~'))
        got = d.get_uri() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if got:
            say({'ask': {'import': got}})

    def on_ok(self, *_):
        self.search() if self.get_focus() is self.w['find'] else self.press_insert()

    def told(self, m):
        if 'thumb' in m:
            p = pixbuf(m['data']) if m['data'] else None
            if p is not None:
                w, h = p.get_width(), p.get_height()
                f = min(96 / w, 96 / h, 2)                        # twice the size on the screen: sharp at 2x
                p = p.scale_simple(max(1, int(w * f)), max(1, int(h * f)), GdkPixbuf.InterpType.BILINEAR)
                q = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 96, 96)
                q.fill(0)
                p.copy_area(0, 0, p.get_width(), p.get_height(), q, (96 - p.get_width()) // 2, (96 - p.get_height()) // 2)
                self.kept[tuple(m['thumb'])] = q
                for row in self.views['p'].lines:
                    if row[2][1:3] == m['thumb']:
                        row[0] = q
                self.views['p'].queue_draw()
            self.wait = [x for x in self.wait if list(x[1:]) != m['thumb']]
            self.more()
        if 'clips' in m:
            self.clips = [c for c in self.clips if c[1] != m['theme']] + m['clips']
            k = m['clips'][-1][0]
            self.tabs.choose(dict(self.PAGES)[k])
            self.fill(k, theme=m['theme'])
            self.views[k].go(10 ** 6)
        if 'say' in m:
            message(self, m['say'], Gtk.MessageType.WARNING, 'Microsoft ' + self.WHO[self.app])


class PptSoundClips(PptClips):
    pass


class PptMovieClips(PptClips):
    pass


# ---- Send To > Microsoft Word

class PptWriteUp(Pbox):
    title, W, H = 'Write-Up', 312, 302

    def content(self):
        c = [frame(8, 14, 296, 198, 'Page layout in Microsoft Word')]
        for i, (v, t) in enumerate((('notesside', '&Notes next to slides'), ('linesside', 'Bl&ank lines next to slides'), ('notesbelow', 'Notes &below slides'), ('linesbelow', 'Blank &lines below slides'),
                                    ('outline', '&Outline only'))):
            c.insert(0, area('#pic' + v, 22, 28 + i * 36, 40, 30))
            c.append(radio('layout', 76, 43 + i * 36, t, v))
        return c + [frame(8, 226, 296, 40, 'Add slides to Microsoft Word document'), radio('link', 22, 247, '&Paste', 'no'), radio('link', 100, 247, 'Paste l&ink', 'yes', off=True), btn('!ok', 152, 284, 73, 'OK'), btn('!cancel', 231, 284, 73, 'Cancel')]

    def has(self, key):
        return key == 'layout' or super().has(key)

    def made(self):
        self.w['link'][1][1].set_sensitive(False)

    def small(self, cr, v):
        fill(cr, 8, 0, 24, 30, BLACK); fill(cr, 9, 1, 22, 28, (255, 255, 255))
        if v == 'outline':
            for i in range(6):
                fill(cr, 11 + 3 * (i % 3 > 0), 4 + i * 4, 14 - 3 * (i % 3 > 0), 1, BLACK)
            return
        for i in range(3 if v.endswith('side') else 1):
            if v.endswith('side'):
                fill(cr, 11, 4 + i * 8, 8, 6, (0, 0, 128))
                for j in range(3):
                    fill(cr, 21, 4 + i * 8 + j * 2, 8 if v.startswith('lines') or j < 2 else 4, 1, (128, 128, 128))
            else:
                fill(cr, 13, 4, 14, 10, (0, 0, 128))
                for j in range(5):
                    fill(cr, 12, 17 + j * 2, 16 if v.startswith('lines') or j < 4 else 9, 1, (128, 128, 128))

    def area(self, key, o):
        if not key.startswith('#pic'):
            return super().area(key, o)
        a = Gtk.DrawingArea()
        a.connect('draw', lambda _w, cr: self.small(cr, key[4:]) and False)
        return a


# ---- Animation Preview

class PptPreview(PptAnimation):
    """the slide's effects once more; a click plays them again"""
    title, W, H = 'Animation Preview', 200, 150
    BOOK = None

    def content(self):
        self.objects = self.data['objects']
        return [area('#look', 0, 0, 200, 150)]

    def has(self, key):
        return Pbox.has(self, key)

    def made(self):
        self.at, self.quiet, self.timer = -1, False, 0
        self.slide, self.empty = pixbuf(self.data.get('picture')), pixbuf(self.data.get('background'))
        self.order = list(self.data['order'])
        self.w['#look'].add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.w['#look'].connect('button-press-event', lambda *_: self.press_preview() or True)
        GLib.timeout_add(400, lambda: self.press_preview() and False)

    def good(self, v):
        return True


# ---- New Slide

if formatboxes is not None:
    class PptNewSlide(formatboxes.PptLayout):
        """Slide Layout's grid under another caption (places from office-ppt/refs/csun-new-slide.gif, which is reduced to 96 %)"""
        title, W, H = 'New Slide', 464, 256

        def content(self):
            self.paint = formatboxes.startup().draw_layout
            push = formatboxes.push
            return [text(6, 17, 'Choose an &AutoLayout:', key='#head'), area('#grid', 6, 28, 311, 202), push('!ok', 362, 23, 'OK'), push('!cancel', 362, 51, 'Cancel'),
                    area('#name', 326, 153, 132, 53), check('dont', 6, 242, "&Don't show this dialog box again")]

        def look(self):
            super().look()
            self.w['!ok'].set_label('OK')
