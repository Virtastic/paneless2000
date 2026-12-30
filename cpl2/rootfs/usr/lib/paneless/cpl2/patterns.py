"""Display Properties > Background > Pattern (shell32 dialogs 29955 and 29956): the desktop patterns of Windows 2000, with its own list
(HIVEDEF.INF, Control Panel\\Patterns) and the Pattern Editor.
A pattern is 8 x 8 points: a set bit has the colour of window text, the others the desktop's (Windows 2000
registry reference, "Pattern"). The desktop program knows only
pictures, so a pattern is a tile it repeats; the file's name holds the pattern and the colour, so nothing else has to be stored."""
import json
import os
import re

from cplbase import Gtk, Gdk, GLib, GdkPixbuf, DRY, log, fill, edge, message, color, scale_factor
import w2kdlg
from w2kdlg import S

TILES = os.path.expanduser('~/.local/share/paneless/pattern')
OWN = os.path.expanduser('~/.config/paneless/patterns.json')               # {name: bits, or null for one that was removed}
STOCK = {'50% Gray': '170 85 170 85 170 85 170 85', 'Boxes': '127 65 65 65 65 65 127 0', 'Critters': '0 80 114 32 0 5 39 2',
         'Diamonds': '32 80 136 80 32 0 0 0', 'Paisley': '2 7 7 2 32 80 80 32', 'Pattern': '224 128 142 136 234 10 14 0',
         'Quilt': '130 68 40 17 40 68 130 1', 'Scottie': '64 192 200 120 120 72 0 0', 'Spinner': '20 12 200 121 158 19 48 40',
         'Thatches': '248 116 34 71 143 23 34 113', 'Tulip': '0 0 84 124 124 56 146 124', 'Waffle': '0 0 0 0 128 128 128 240',
         'Weave': '136 84 34 69 136 21 34 81'}
NONE = S('shell32', 30300, '(None)')


def bits(text):
    return tuple(int(x) & 255 for x in text.split())


def own():
    try:
        with open(OWN, encoding='utf-8') as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if v is None or (isinstance(v, str) and re.fullmatch(r'\d{1,3}( \d{1,3}){7}', v))}
    except (OSError, ValueError, AttributeError):
        return {}


def patterns():
    """{name: (8 numbers)}"""
    d = dict(STOCK, **own())
    return {k: bits(d[k]) for k in sorted(d, key=str.lower) if d[k]}


def store(name, pat):
    d = own()
    d[name] = ' '.join(map(str, pat)) if pat else None
    if not pat and name not in STOCK:
        del d[name]
    if DRY:
        return log('would keep patterns', d)
    os.makedirs(os.path.dirname(OWN), exist_ok=True)
    with open(OWN + '.new', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(OWN + '.new', OWN)


def of(path):
    """The pattern a wallpaper file stands for, or None: it is a picture"""
    m = re.fullmatch(re.escape(TILES) + r'/([0-9a-f]{16})-[0-9a-f]{6}(?:@2)?\.png', path or '')
    return tuple(bytes.fromhex(m.group(1))) if m else None


def pixels(pat, on, k=1):
    """A pixbuf of 8K x 8K points"""
    on, ink = (tuple(int(round(v)) for v in c) for c in (on, color('WindowText', 255)))
    rows = b''.join(b''.join(bytes(ink if b >> (7 - x) & 1 else on) * k for x in range(8)) * k for b in pat)
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(rows), GdkPixbuf.Colorspace.RGB, False, 8, 8 * k, 8 * k, 24 * k)


def tile(pat, on):
    """Write the tile -> its path"""
    k = scale_factor()
    on = tuple(int(round(v)) for v in on)
    path = '%s/%s-%s%s.png' % (TILES, bytes(pat).hex(), '%02x%02x%02x' % on, '@2' if k > 1 else '')
    if DRY:
        log('would write', path)
        return path
    os.makedirs(TILES, exist_ok=True)
    pixels(pat, on, k).savev(path, 'png', [], [])
    return path


def paint(cr, pat, on, x, y, w, h):
    """Fill a rectangle with the pattern, point for point as on the desktop."""
    cr.save()
    cr.rectangle(x, y, w, h)
    cr.clip()
    k = scale_factor()
    s = Gdk.cairo_surface_create_from_pixbuf(pixels(pat, on, k), k, None)
    for yy in range(int(y), int(y + h), 8):
        for xx in range(int(x), int(x + w), 8):
            cr.set_source_surface(s, xx, yy)
            cr.paint()
    cr.restore()


class Field(Gtk.DrawingArea):
    """The sample, or (EDIT: a function) the eight times eight points to click."""

    def __init__(self, dlg, edit=None):
        super().__init__()
        self.dlg, self.edit = dlg, edit
        self.connect('draw', self.draw)
        if edit:
            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            self.connect('button-press-event', self.press)

    def draw(self, _w, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        pat, on = self.dlg['pat'], self.dlg['on']
        if self.edit:
            for y in range(8):
                for x in range(8):
                    x0, y0 = 2 + (w - 4) * x // 8, 2 + (h - 4) * y // 8
                    fill(cr, x0, y0, 2 + (w - 4) * (x + 1) // 8 - x0, 2 + (h - 4) * (y + 1) // 8 - y0,
                         color('WindowText', 255) if pat and pat[y] >> (7 - x) & 1 else on)
        elif pat:
            paint(cr, pat, on, 2, 2, w - 4, h - 4)
        else:
            fill(cr, 0, 0, w, h, on)
        edge(cr, 0, 0, w, h, 'sunken')
        return True

    def press(self, _w, ev):
        x = int((ev.x - 2) * 8 / max(1, self.get_allocated_width() - 4))
        y = int((ev.y - 2) * 8 / max(1, self.get_allocated_height() - 4))
        if ev.button == 1 and 0 <= x < 8 and 0 <= y < 8:
            self.edit(x, y)
        return True


def ask(parent, text, title, no=False):
    q = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=text)
    q.set_title(title)
    if no:
        q.set_default_response(Gtk.ResponseType.NO)
    r = q.run() == Gtk.ResponseType.YES
    q.destroy()
    return r


def editor(parent, name, pat, on):
    """The Pattern Editor -> the name it was left with"""
    st = {'pat': tuple(pat), 'on': on}
    was = dict(st)
    fields = [Field(st), Field(st, lambda x, y: point(x, y))]
    d = w2kdlg.dialog(parent, 'shell32', '29956', custom={30038: lambda c: fields[0], 30039: lambda c: fields[1]})
    p, ent = d.page, d.page.w[30037].get_child()

    def show():
        n, have = ent.get_text().strip(), patterns()
        p.sensitive(30040, bool(n) and n not in have and n != NONE)
        p.sensitive(30041, n in have and st['pat'] != have[n])
        p.sensitive(30042, n in have)
        for f in fields:
            f.queue_draw()

    def names(active):
        p.combo(30037, list(patterns()), active)
        ent.set_text(active)

    def point(x, y):
        rows = list(st['pat'])
        rows[y] ^= 128 >> x
        st['pat'] = tuple(rows)
        show()

    def picked(*_):
        n = p.w[30037].get_active_id()
        if n:
            st['pat'] = was['pat'] = patterns()[n]
        show()

    def put(*_):
        n = ent.get_text().strip()
        if n and len(n) < 64:
            store(n, st['pat'])
            was['pat'] = st['pat']
            names(n)
            show()

    def remove(*_):
        n = ent.get_text().strip()
        if ask(d, S('shell32', 30242).replace('%s', n), S('shell32', 30241), True):
            store(n, None)
            left = list(patterns())
            names(left[0] if left else '')
            picked()
    names(name)
    p.w[30037].connect('changed', picked)
    p.click(30040, put); p.click(30041, put); p.click(30042, remove)
    show()
    d.show_all()
    d.run()
    n = ent.get_text().strip()
    if n and st['pat'] != was['pat'] and ask(d, S('shell32', 30244 if n in patterns() else 30245).replace('%s', n), S('shell32', 30243)):
        store(n, st['pat'])
    d.destroy()
    return n


def choose(parent, pat, on):
    """The Pattern dialog. PAT: 8 numbers or None -> the same, or False for Cancel"""
    st = {'pat': pat, 'on': on}
    field = Field(st)
    d = w2kdlg.dialog(parent, 'shell32', '29955', custom={30033: lambda c: field})
    p = d.page
    tv = p.w[30032]
    tv.set_headers_visible(False)
    sel = tv.get_selection()

    def rows(name=None):
        m, have = tv.get_model(), patterns()
        m.clear()
        now = m.append(['', NONE, None])
        if name is None and st['pat']:
            name = next((n for n, b in have.items() if b == st['pat']), None)
            if name is None:
                now = m.append(['', S('shell32', 30240), st['pat']])       # Unlisted Pattern
        for n, b in have.items():
            it = m.append(['', n, b])
            now = it if n == name else now
        sel.select_iter(now)
        tv.scroll_to_cell(m.get_path(now))

    def picked(*_):
        m, it = sel.get_selected()
        if it:
            st['pat'] = m[it][2]
            p.sensitive(30034, st['pat'] is not None)
            field.queue_draw()

    def edit(*_):
        m, it = sel.get_selected()
        rows(editor(d, m[it][1], st['pat'], on))
    rows()
    sel.connect('changed', picked)
    tv.connect('row-activated', lambda *_: d.response(Gtk.ResponseType.OK))
    p.click(30034, edit)
    picked()
    d.show_all()
    tv.grab_focus()
    ok = d.run() == Gtk.ResponseType.OK
    d.destroy()
    return st['pat'] if ok else False
