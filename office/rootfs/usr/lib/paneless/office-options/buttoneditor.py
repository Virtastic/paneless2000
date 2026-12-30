"""Button Editor (Edit Button Image...) and the pictures of Change Button Image, drawn for this program.
Measured on Microsoft's own picture of the window (qa/round21/customize/refs/office2000-button-editor-microsoft.gif): 367x328 outside."""
from customize import (Small, underlined, Gtk, Gdk, GLib, GdkPixbuf, PangoCairo, cairo, cpl, fill, edge, rgb, FACE, SHADOW, DKSHADOW, HILIGHT)

COLORS = ('FFFFFF FFFF00 00FF00 00FFFF', 'C0C0C0 808000 008000 008080', '0000FF FF00FF FF0000 808080', '000080 800080 800000 000000')
COLORS = [[tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in row.split()] for row in COLORS]
INK = {'k': (0, 0, 0), 'w': (255, 255, 255), 'y': (255, 255, 0), 'r': (255, 0, 0), 'b': (0, 0, 255), 'n': (0, 0, 128), 'g': (0, 128, 0), 'o': (128, 128, 0),
       's': (128, 128, 128), 'l': (192, 192, 192), 't': (0, 128, 128), 'm': (128, 0, 0), 'c': (0, 255, 255), 'L': (0, 255, 0)}


def spans(rows, dx=0, dy=0):
    return [r.ljust(16, '.')[:16] for r in ['.' * 16] * dy + ['.' * dx + r for r in rows]] + ['.' * 16] * (16 - dy - len(rows))


def turned(rows):
    return [''.join(r[i] for r in rows) for i in range(16)]


def flipped(rows):
    return [r[::-1] for r in rows]


FACE_ = ['....kkkkkkk', '..kkyyyyyyykk', '.kyyyyyyyyyyyk', '.kyyyyyyyyyyyk', 'kyyyykyyykyyyyk', 'kyyyykyyykyyyyk', 'kyyyyyyyyyyyyyk', 'kyyyyyyyyyyyyyk']
RIGHT = ['........b', '........bb', '.bbbbbbbbbb', '.bbbbbbbbbbb', '.bbbbbbbbbb', '........bb', '........b']
PICTURES = {
    'smile': spans(FACE_ + ['kyykyyyyyyykyyk', 'kyyykyyyyykyyyk', 'kyyyykkkkkyyyyk', '.kyyyyyyyyyyyk', '.kyyyyyyyyyyyk', '..kkyyyyyyykk', '....kkkkkkk']),
    'sad': spans(FACE_ + ['kyyyyyyyyyyyyyk', 'kyyyykkkkkyyyyk', 'kyyykyyyyykyyyk', '.kykyyyyyyykyk', '.kyyyyyyyyyyyk', '..kkyyyyyyykk', '....kkkkkkk']),
    'heart': spans(['..rrr...rrr', '.rrrrr.rrrrr', 'rrrrrrrrrrrrr', 'rrrrrrrrrrrrr', 'rrrrrrrrrrrrr', '.rrrrrrrrrrr', '..rrrrrrrrr', '...rrrrrrr', '....rrrrr', '.....rrr', '......r'], 1, 2),
    'diamond': spans(['......r', '.....rrr', '....rrrrr', '...rrrrrrr', '..rrrrrrrrr', '.rrrrrrrrrrr', '..rrrrrrrrr', '...rrrrrrr', '....rrrrr', '.....rrr', '......r'], 1, 2),
    'spade': spans(['......k', '.....kkk', '....kkkkk', '...kkkkkkk', '..kkkkkkkkk', '.kkkkkkkkkkk', '.kkkkkkkkkkk', '..kkk.k.kkk', '......k', '.....kkk', '....kkkkk'], 1, 2),
    'club': spans(['.....kkk', '....kkkkk', '....kkkkk', '.....kkk', '..kkk.k.kkk', '.kkkkkkkkkkk', '.kkkkkkkkkkk', '..kkk.k.kkk', '......k', '.....kkk', '....kkkkk'], 1, 2),
    'right': spans(RIGHT, 1, 4), 'left': flipped(spans(RIGHT, 1, 4)), 'down': turned(spans(RIGHT, 1, 4)), 'up': turned(flipped(spans(RIGHT, 1, 4))),
    'note': spans(['.....kkkkkkkk', '.....kkkkkkkk', '.....k......k', '.....k......k', '.....k......k', '.....k......k', '.....k......k', '..kkkk...kkkk', '.kkkkk..kkkkk', '.kkkkk..kkkkk', '..kkk....kkk'], 1, 2),
    'bell': spans(['......k', '.....kyk', '....kyyyk', '...kyyyyok', '...kyyyyok', '...kyyyyok', '..kyyyyyyok', '..kyyyyyyok', '.kyyyyyyyyok', 'kkkkkkkkkkkkk', '.....kkk', '......k'], 1, 2),
    'key': spans(['...kkkk', '..koooyk', '.koyk.kyk', '.koyk.kyk', '..koyyyk', '...kykk', '....kyk', '....kyk', '....kyykk', '....kyk.k', '....kyykk', '....kyk', '.....k'], 3, 1),
    'cup': spans(['..s...s', '...s...s', '..s...s', '', 'kkkkkkkkkk', 'kwwwwwwwwkkk', 'kwwwwwwwlk..k', 'kwwwwwwwlk..k', 'kwwwwwwwlkkk', 'kwwwwwwllk', '.kwwwwllk', '..kkkkkk'], 2, 2),
    'pencil': spans(['..........kk', '.........kyyk', '........kyyok', '.......kyyok', '......kyyok', '.....kyyok', '....kyyok', '...kyyok', '...kwok', '..kwwk', '..kkk', '..k'], 1, 2),
    'book': spans(['kkkkkk.kkkkkk', 'kwwwwwkwwwwwk', 'kwsswwkwwsswk', 'kwwwwwkwwwwwk', 'kwssswkwssswk', 'kwwwwwkwwwwwk', 'kwssswkwssswk', 'kwwwwwkwwwwwk', 'kkkkkkkkkkkkk', '.....kkk'], 1, 3),
    'eye': spans(['....kkkkk', '..kkwwwwwkk', '.kwwwkkkwwwk', 'kwwwkbbbkwwwk', 'kwwwkbkbkwwwk', 'kwwwkbbbkwwwk', '.kwwwkkkwwwk', '..kkwwwwwkk', '....kkkkk'], 1, 3),
    'hourglass': spans(['kkkkkkkkkkk', '.kwwwwwwwk', '.kwwwwwwwk', '..kyyyyyk', '...kyyyk', '....kyk', '....kyk', '...kwywk', '..kwwywwk', '.kwwyyywwk', '.kyyyyyyyk', 'kkkkkkkkkkk'], 2, 2),
    'phone': spans(['..kkkkkkkkk', '.krrrrrrrrrk', 'krrkkkkkkkrrk', 'krk.krrrk.krk', '.k..krrrk..k', '...krkkkrk', '..krrkwkrrk', '..krrkkkrrk', '..krrrrrrrk', '..kkkkkkkkk'], 1, 3),
    'speaker': spans(['.....kk', '....kyk..s', '...kyyk...s', 'kkkkyyk.s..s', 'kyykyyk..s.s', 'kyykyyk..s.s', 'kyykyyk..s.s', 'kkkkyyk.s..s', '...kyyk...s', '....kyk..s', '.....kk'], 2, 2),
    'question': spans(['...yyyyy', '..yykkkyy', '..yk...kyy', '.......kyy', '......kyy', '.....kyy', '....kyy', '....kyy', '....yy', '', '....kyy', '....kyy'], 2, 2),
    'pig': spans(['.........k', '...kkkkkkkk', '..kllllllllk', '.kllllllllllk', 'kkllllllllklk', '.klllllllllllk', '.kllllllllllsk', '.kllllllllllk', '..klllllllsk', '..kkskkkkskk', '..kk.k..k.kk'], 1, 3),
    'ink': spans(['.....kk', '.....kk', '....kkkk', '....kkkk', '..kkkkkkkk', '..klkkkklk', '.kllkwwkllk', '.kllkwwkllk', '.klllkkllsk', '.kllllllssk', '.kllllllssk', '..kkkkkkkk'], 2, 2),
    'send': spans(['.........bbbb', '..........bbb', '.........bbbb', 'kkkkk...bbb.b', 'kokkw..bbbkk', 'kokwwwbbwkok', 'kokwwwwwwkok', 'kookkkkkkook', 'kooooooooook', 'kookkkkkkook', 'kookwwkkkook', 'kookwwkkkook', '.kkkkkkkkkk'], 1, 1),
    'fetch': spans(['bb', 'bbb', '.bbb..b', 'kkbbb.bk.kkk', 'kokbbbbkkkok', 'kokwbbbbwkok', 'kokbbbbbwkok', 'kookkkkkkook', 'kooooooooook', 'kookkkkkkook', 'kookwwkkkook', 'kookwwkkkook', '.kkkkkkkkkk'], 2, 1),
    'microphone': spans(['........kkkk', '.......kwlsk', '.......kllsk', '......kbkssk', '.....kbbbkk', '....kbbbk', '...kbbbk', '..kbbbk', '.kbbbk', '.kbbk', '..kk..kk', '..k..k..k', '...kk....kk'], 1, 1),
    'balloon': spans(['....kkkkkk', '..kkwwwwwwkk', '.kwwwwwwwwwwk', 'kwwwwwwwwwwwwk', 'kwwwwwwwwwwwwk', '.kwwwwwwwwwwk', '..kkwwwwwwkk', '...kwwkkkk', '...kwk', '..kwk', '..kk'], 1, 2),
    'camera': spans(['.kkk.kkk', 'k...k...k', 'k.k.k.k.k', 'k...k...k..k', '.kkkkkkk..kk', '.kssssssskwk', '.ksllllllkwk', '.kslkkkllkwk', '.ksllllllkwk', '.ksssssssk.kk', '.kkkkkkkkk..k'], 2, 2),
    'calculator': spans(['kkkkkkkkkk', 'kssssssssk', 'ksccccccsk', 'ksccccccsk', 'kssssssssk', 'kswswswrsk', 'kssssssssk', 'kswswswrsk', 'kssssssssk', 'kswswswnsk', 'kssssssssk', 'kswswswnsk', 'kssssssssk', 'kkkkkkkkkk'], 3, 1),
    'bucket': spans(['....kkkk', '..kk....kk', '.k........k', '.kkkkkkkkkk', 'kkrwrrwrrrkk', '.kkkkkkkkkk', '.kbbbbbbbnk', '.kbcbbbbbnk', '.kbcbbbbbnk', '..kbbbbbnk', '..kbcbbbnk', '..kbbbbbnk', '...kkkkkk'], 2, 1),
    'dustbin': spans(['....kkk', '.kkkkkkkkk', 'kwwwwwwwwwk', '.kkkkkkkkk', '.kwksksksk', '.kwksksksk', '.kwksksksk', '.kwksksksk', '.kwksksksk', '.kwksksksk', '.kwksksksk', '..kkkkkkk'], 3, 2),
    'feet': spans(['.sss', 'sssss', 'sssss...sss', 'sssss..sssss', '.sss...sssss', '.sss...sssss', '........sss', '.sss....sss', '.sss', '........sss', '........sss'], 2, 2),
    'pin': spans(['.......kk', '......krrk', '.....krrrrk', '....kkrrrrrk', '...krrkrrrmk', '...krrrkrmk', '....krrrkk', '...skkrrk', '..s..kkk', '.s', 's'], 2, 2),
    'keyboard': spans(['..........k', '.........k', '....kkkkkk', '...k', 'kkkkkkkkkkkkkk', 'kooooooooooook', 'kowowowowowook', 'kooooooooooook', 'koowowowowowok', 'kooooooooooook', 'koowwwwwwwoook', 'kkkkkkkkkkkkkk'], 1, 2),
    'fish': spans(['......kkk', 'kk...kyyykk', 'kyk.kynyynyk', '.kykynyynyywk', '.kyyynyynyykyk', '.kyyynyynyyyyk', '.kykynyynyyyk', 'kyk.kynyynyk', 'kk...kyyykk', '......kkk'], 1, 3),
    'gears': spans(['...k.k', '.kkskskk', '.kslllsk', 'ksl.k.lsk', '.sl...ls', 'ksl.k.lskk.k', '.kslllskskks', '.kkskskkslllsk', '...k.k.ksl.lsk', '.......kslllsk', '........kskks', '.........k.k'], 1, 2),
    'scales': spans(['......k', '.kkkkkkkkkkk', '.k....k....k', 'k.k...k...k.k', 'k.k...k...k.k', 'kkkk..k..kkkk', 'oookk.k.kkooo', '.oo...k...oo', '......k', '......k', '.....kkk', '...kkkkkkk'], 1, 2),
    'person': spans(['..kkk', '..kkk', '..kkk', '...k', '.kkkkk', 'kkkkkkk', 'k.kkk.k', 'k.kkk.k', 'k.kkk.k', '..k.k', '..k.k', '..k.k', '..k.k', '.kk.kk'], 4, 1),
    'head': spans(['...kkkkk', '..kkkkkkkk', '.kkkkwwwwwk', '.kkkwwwwwwk', '.kkkwwwwkwwk', '.kkwkwwwwwwwk', '.kkwkwwwwwwk', '.kkkwwwwwkkk', '..kkwwwwwwk', '..kwwwwwkkk', '..kwwwkkk', '.kwwwwk'], 1, 2),
    'runner': spans(['..........kk', 'ss.......kkk', '.....kkkkkk', 's...k...kk.k', '.......kk..kk', 'sss...kkk', '......kkkk', 's....kk..kk', '..kkkk...k', '..k......k', '.........kk'], 1, 2),
    'ball': spans(['....kkkkk', '..kkkkkkkkk', '.kkkwwwkkkkk', '.kkwwkwwkkkk', 'kkkwwkwwkkkkk', 'kkkkwwwkkkkkk', 'kkkwwkwwkkkkk', 'kkkwwkwwkkkkk', '.kkkwwwkkkkk', '.kkkkkkkkksk', '..kkkkkkksk', '....kkkkk'], 1, 2),
    'empty': spans(['ssssssssssss'] + ['s..........s'] * 10 + ['ssssssssssss'], 2, 2),
}


# in the order of the original's palette, six in a row
PALETTE = ('smile', 'sad', 'pig', 'ink', 'send', 'fetch', 'microphone', 'speaker', 'bell', 'note', 'phone', 'balloon', 'camera', 'calculator', 'heart', 'diamond',
           'spade', 'club', 'bucket', 'cup', 'dustbin', 'pencil', 'empty', 'feet', 'left', 'right', 'up', 'down', 'pin', 'keyboard', 'book', 'fish', 'key', 'gears',
           'scales', 'hourglass', 'person', 'head', 'runner', 'eye', 'ball', 'question')


def drawn(name):
    p = bytearray()
    for r in PICTURES[name]:
        for c in r:
            p += bytes(INK[c] + (255,)) if c in INK else b'\0\0\0\0'
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(p)), GdkPixbuf.Colorspace.RGB, True, 8, 16, 16, 64)


def hatched(cr, x, y, w, h):
    """what stands for "no colour": white with grey lines from the lower left to the upper right"""
    fill(cr, x, y, w, h, HILIGHT)
    for i in range(w):
        for j in range(h):
            if (i + j) % 4 == 3:
                fill(cr, x + i, y + j, 1, 1, SHADOW if (i + j) % 8 == 3 else (192, 192, 192))


class Editor(Small):
    def __init__(self, parent, picture):
        super().__init__(parent, 'Button Editor', 367, 328)
        s = self.sheet
        self.cells = [[None] * 16 for _ in range(16)]
        px, step, n = picture.get_pixels(), picture.get_rowstride(), picture.get_n_channels()
        for y in range(16):
            for x in range(16):
                o = y * step + x * n
                if n == 3 or px[o + 3] >= 128:
                    self.cells[y][x] = tuple(px[o:o + 3])
        self.color, self.paint = (0, 0, 0), None
        s.label(13, 37, 'Picture')
        self.big = s.own(14, 51, 133, 133, lambda: self.area(self.draw_big, self.press_big, self.move_big))
        s.group(166, 37, 108, 140, 'Colors')
        self.pal = s.own(181, 58, 77, 109, lambda: self.area(self.draw_colors, self.press_colors))
        s.label(197, 150, 'Erase:')
        ok = s.button(294, 42, 60, 22, 'OK')
        cancel = s.button(294, 69, 60, 23, 'Cancel')
        clear = s.button(294, 105, 60, 23, '&Clear')
        s.group(14, 213, 92, 102, 'Move')
        moves = [s.button(x, y, 23, 22, '') for x, y in ((48, 235), (36, 257), (60, 257), (48, 279))]
        s.group(166, 213, 113, 52, 'Preview')
        self.small = s.own(181, 231, 23, 23, lambda: self.area(self.draw_small))
        p = self.build(ok)
        for i, name, d in zip(moves, ('up', 'left', 'right', 'down'), ((0, -1), (-1, 0), (1, 0), (0, 1))):
            b = p.w[i]
            b.remove(b.get_child())
            a = Gtk.DrawingArea()
            a.set_size_request(11, 11); a.set_halign(Gtk.Align.CENTER); a.set_valign(Gtk.Align.CENTER)
            a.connect('draw', self.draw_arrow, name)
            b.add(a)
            p.click(i, lambda d=d: self.shift_by(*d))
        p.click(ok, lambda: self.finish(self.made())); p.click(cancel, self.destroy); p.click(clear, self.clear)
        p.w[ok].grab_focus()

    def area(self, draw, press=None, move=None):
        a = Gtk.DrawingArea()
        a.connect('draw', draw)
        a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
        if press:
            a.connect('button-press-event', press)
        if move:
            a.connect('motion-notify-event', move)
        return a

    def changed(self):
        self.queue_draw()

    # -- the large picture: 16x16 cells of 8 px
    def draw_big(self, w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        fill(cr, 0, 0, 133, 133, HILIGHT)
        fill(cr, 0, 0, 132, 132, SHADOW)
        fill(cr, 1, 1, 131, 131, (0, 0, 0))
        for y in range(16):
            for x in range(16):
                c = self.cells[y][x]
                if c is None:
                    hatched(cr, 3 + 8 * x, 3 + 8 * y, 7, 7)
                else:
                    fill(cr, 3 + 8 * x, 3 + 8 * y, 7, 7, c)

    def cell(self, ev):
        x, y = int(ev.x - 3) // 8, int(ev.y - 3) // 8
        return (x, y) if 0 <= x < 16 and 0 <= y < 16 else None

    def press_big(self, _w, ev):
        at = self.cell(ev)
        if at and ev.button == 1:
            x, y = at
            self.paint = 'none' if self.color is None or self.cells[y][x] == self.color else self.color      # a second click takes the colour out
            self.move_big(_w, ev)
        return True

    def move_big(self, _w, ev):
        at = self.cell(ev)
        if at:
            self.cells[at[1]][at[0]] = None if self.paint == 'none' else self.paint
            self.changed()
        return True

    # -- colours
    def draw_colors(self, w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        for r, row in enumerate(COLORS + [[None, None, None, 'erase']]):
            for c, v in enumerate(row):
                if v is None:
                    continue
                x, y = c * 20 - (c > 2), r * 21 + (5 if r == 4 else 0)
                edge(cr, x, y, 18, 19, 'sunken')
                if v == 'erase':
                    hatched(cr, x + 2, y + 2, 14, 15)
                else:
                    fill(cr, x + 2, y + 2, 14, 15, v)
                if (None if v == 'erase' else v) == self.color:
                    for b in ((x + 2, y + 2, 14, 1), (x + 2, y + 16, 14, 1), (x + 2, y + 2, 1, 15), (x + 15, y + 2, 1, 15)):
                        fill(cr, *b, HILIGHT if self.color != (255, 255, 255) else (0, 0, 0))

    def press_colors(self, _w, ev):
        c, r = min(3, int(ev.x) // 20), int(ev.y) // 21
        if r < 4:
            self.color = COLORS[r][c]
        elif c == 3:
            self.color = None
        self.changed()
        return True

    # -- the rest
    def draw_small(self, w, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        edge(cr, 0, 0, 23, 23, 'raised')
        for y in range(16):
            for x in range(16):
                if self.cells[y][x]:
                    fill(cr, 3 + x, 3 + y, 1, 1, self.cells[y][x])

    def draw_arrow(self, w, cr, name):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        rows = ['.....k.....', '....ksk....', '...kssk....'.replace('kssk.', 'ksssk'), '..ksssssk..', '.kkksssKkk.'.replace('K', 'k'), '...ksssk...', '...ksssk...', '...kkkkk...']
        rows = [r.ljust(11, '.') for r in rows] + ['.' * 11] * 3
        if name == 'down':
            rows = rows[:8][::-1] + rows[8:]
        if name in ('left', 'right'):
            rows = [''.join(r[i] for r in rows) for i in range(11)]
            if name == 'right':
                rows = [r[:8][::-1] + r[8:] for r in rows]
        dx, dy = (2, 0) if name in ('left', 'right') else (0, 2)
        for y, r in enumerate(rows):
            for x, c in enumerate(r):
                if c in 'ks' and x + dx < 12 and y + dy < 12:
                    fill(cr, x + dx - (1 if dx else 0), y + dy - (1 if dy else 0), 1, 1, (0, 0, 0) if c == 'k' else SHADOW)

    def shift_by(self, dx, dy):
        """only as far as nothing falls off"""
        old = self.cells
        edge_ = [old[y][x] for y in range(16) for x in range(16) if not (0 <= x + dx < 16 and 0 <= y + dy < 16)]
        if any(edge_):
            self.error_bell()
            return
        self.cells = [[old[y - dy][x - dx] if 0 <= y - dy < 16 and 0 <= x - dx < 16 else None for x in range(16)] for y in range(16)]
        self.changed()

    def clear(self):
        self.cells = [[None] * 16 for _ in range(16)]
        self.changed()

    def made(self):
        p = bytearray()
        for row in self.cells:
            for c in row:
                p += bytes(c + (255,)) if c else b'\0\0\0\0'
        return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(p)), GdkPixbuf.Colorspace.RGB, True, 8, 16, 16, 64)
