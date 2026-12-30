"""Card faces for Solitaire / FreeCell, in the 71x96 cards.dll format.

The deck is the original Windows 2000 art, as PNG in /usr/share/paneless/cards/ (or the user's own import from
`paneless-import-cards` in ~/.local/share/paneless/cards/). Without either, a drawn deck of the same size is used.

File numbers are cards.dll's bitmap ids: suit*13 + rank + 1 (rank 0=Ace..12=King, suit 0=clubs, 1=diamonds,
2=hearts, 3=spades), 53 = "ghost" (empty pile), 54..65 = the 12 backs, 67 = X, 68 = O, 678..684 = the moving
parts of the animated backs.
"""
import math
import os

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Pango, PangoCairo, GdkPixbuf, Gdk  # noqa: E402

CW, CH = 71, 96
CLUBS, DIAMONDS, HEARTS, SPADES = range(4)
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
GHOST, FIRST_BACK, LAST_BACK, MARK_X, MARK_O = 53, 54, 65, 67, 68
BACKS = [54, 55, 60, 61, 58, 59, 56, 57, 62, 63, 64, 65]       # order of the buttons in sol.exe's Deck dialog

# cdtAnimate's table: back -> (width, height, [(bitmap, x, y) per frame]); the back's own id = restore that area
ANIM = {65: (32, 22, [(678, 32, 32), (679, 32, 32), (678, 32, 32), (65, 32, 32)]),      # the ace up the sleeve
        63: (26, 12, [(680, 42, 12), (63, 42, 12)]),                                    # bats at the castle
        64: (14, 12, [(681, 47, 1), (682, 47, 1), (681, 47, 1), (64, 47, 1)]),          # the sun pulls a face
        56: (24, 7, [(683, 24, 40), (684, 24, 40), (683, 24, 40), (56, 24, 40)])}       # the robot's meter


def anim_frame(back, t):
    """Frame of an animated back at tick t (sol.exe ticks every 250 ms), or None: the plain back."""
    if back == 56:
        return t % 4
    if back == 63:
        return t % 2
    if back in (64, 65):
        k = (t + 4) % (200 if back == 64 else 60)
        return k if k < 4 else None
    return None

DIRS = [os.path.expanduser("~/.local/share/paneless/cards"), "/usr/share/paneless/cards"]


def card_id(rank, suit):
    return suit * 13 + rank + 1


def is_red(suit):
    return suit in (DIAMONDS, HEARTS)


# ---------------------------------------------------------------- vector pips

def _heart(cr, cx, cy, s):
    cr.move_to(cx, cy + s * 0.55)
    cr.curve_to(cx - s * 0.9, cy - s * 0.05, cx - s * 0.55, cy - s * 0.75, cx, cy - s * 0.3)
    cr.curve_to(cx + s * 0.55, cy - s * 0.75, cx + s * 0.9, cy - s * 0.05, cx, cy + s * 0.55)
    cr.close_path()


def _diamond(cr, cx, cy, s):
    cr.move_to(cx, cy - s * 0.62)
    cr.line_to(cx + s * 0.45, cy)
    cr.line_to(cx, cy + s * 0.62)
    cr.line_to(cx - s * 0.45, cy)
    cr.close_path()


def _spade(cr, cx, cy, s):
    cr.move_to(cx, cy - s * 0.6)
    cr.curve_to(cx + s * 0.25, cy - s * 0.25, cx + s * 0.95, cy + s * 0.05, cx + s * 0.4, cy + s * 0.32)
    cr.curve_to(cx + s * 0.2, cy + s * 0.42, cx + s * 0.05, cy + s * 0.3, cx + s * 0.04, cy + s * 0.22)
    cr.line_to(cx + s * 0.18, cy + s * 0.6)
    cr.line_to(cx - s * 0.18, cy + s * 0.6)
    cr.line_to(cx - s * 0.04, cy + s * 0.22)
    cr.curve_to(cx - s * 0.05, cy + s * 0.3, cx - s * 0.2, cy + s * 0.42, cx - s * 0.4, cy + s * 0.32)
    cr.curve_to(cx - s * 0.95, cy + s * 0.05, cx - s * 0.25, cy - s * 0.25, cx, cy - s * 0.6)
    cr.close_path()


def _club(cr, cx, cy, s):
    r = s * 0.24
    cr.new_sub_path()
    cr.arc(cx, cy - s * 0.3, r, 0, 2 * math.pi)
    cr.new_sub_path()
    cr.arc(cx - s * 0.29, cy + s * 0.07, r, 0, 2 * math.pi)
    cr.new_sub_path()
    cr.arc(cx + s * 0.29, cy + s * 0.07, r, 0, 2 * math.pi)
    cr.new_sub_path()
    cr.move_to(cx - s * 0.06, cy - s * 0.1)
    cr.line_to(cx + s * 0.06, cy - s * 0.1)
    cr.line_to(cx + s * 0.2, cy + s * 0.6)
    cr.line_to(cx - s * 0.2, cy + s * 0.6)
    cr.close_path()


PIP = {CLUBS: _club, DIAMONDS: _diamond, HEARTS: _heart, SPADES: _spade}


def pip(cr, suit, cx, cy, s, flip=False):
    cr.save()
    if flip:
        cr.translate(cx, cy)
        cr.rotate(math.pi)
        cr.translate(-cx, -cy)
    cr.set_source_rgb(*((1, 0, 0) if is_red(suit) else (0, 0, 0)))
    PIP[suit](cr, cx, cy, s)
    cr.fill()
    cr.restore()


# pip centres per rank (x, y, flipped) for the 71x96 face
L, C, R = 21, 35.5, 50
T, B = 17, 79
LAYOUT = {
    1: [(C, 48, False)],
    2: [(C, T, False), (C, B, True)],
    3: [(C, T, False), (C, 48, False), (C, B, True)],
    4: [(L, T, False), (R, T, False), (L, B, True), (R, B, True)],
    5: [(L, T, False), (R, T, False), (C, 48, False), (L, B, True), (R, B, True)],
    6: [(L, T, False), (R, T, False), (L, 48, False), (R, 48, False), (L, B, True), (R, B, True)],
    7: [(L, T, False), (R, T, False), (C, 32, False), (L, 48, False), (R, 48, False), (L, B, True), (R, B, True)],
    8: [(L, T, False), (R, T, False), (C, 32, False), (L, 48, False), (R, 48, False), (C, 64, True),
        (L, B, True), (R, B, True)],
    9: [(L, T, False), (R, T, False), (L, 38, False), (R, 38, False), (C, 48, False), (L, 58, True),
        (R, 58, True), (L, B, True), (R, B, True)],
    10: [(L, T, False), (R, T, False), (C, 28, False), (L, 38, False), (R, 38, False), (L, 58, True),
         (R, 58, True), (C, 68, True), (L, B, True), (R, B, True)],
}


def _outline(cr, fill=(1, 1, 1)):
    """White card with a 1px black border and cards.dll's clipped corners."""
    cr.set_source_rgb(*fill)
    cr.rectangle(1, 1, CW - 2, CH - 2)
    cr.fill()
    cr.set_source_rgb(0, 0, 0)
    cr.rectangle(2, 0, CW - 4, 1)
    cr.rectangle(2, CH - 1, CW - 4, 1)
    cr.rectangle(0, 2, 1, CH - 4)
    cr.rectangle(CW - 1, 2, 1, CH - 4)
    for x, y in ((1, 1), (CW - 2, 1), (1, CH - 2), (CW - 2, CH - 2)):
        cr.rectangle(x, y, 1, 1)
    cr.fill()


def _text(cr, s, x, y, color, size=11, bold=True, center=False, flip=False):
    lay = PangoCairo.create_layout(cr)
    fd = Pango.FontDescription.from_string("Tahoma Bold")
    fd.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.NORMAL)
    fd.set_absolute_size(size * Pango.SCALE)
    lay.set_font_description(fd)
    lay.set_text(s, -1)
    w, h = lay.get_pixel_size()
    cr.save()
    if flip:
        cr.translate(CW, CH)
        cr.rotate(math.pi)
    cr.set_source_rgb(*color)
    cr.move_to(x - (w / 2 if center else 0), y)
    PangoCairo.show_layout(cr, lay)
    cr.restore()
    return w, h


def _court(cr, rank, suit):
    red = is_red(suit)
    ink = (1, 0, 0) if red else (0, 0, 0)
    # picture frame like cards.dll (thin coloured frame, gold/blue/red robes)
    x0, y0, x1, y1 = 13, 10, 58, 86
    gold = (1.0, 0.85, 0.0)
    blue = (0.0, 0.0, 0.75)
    robe = (0.85, 0.0, 0.0)
    cr.save()
    cr.rectangle(x0, y0, x1 - x0, y1 - y0)
    cr.clip()
    cr.set_source_rgb(*gold)
    cr.paint()
    mid = (y0 + y1) / 2
    for flip in (False, True):
        cr.save()
        if flip:
            cr.translate(CW, CH)
            cr.rotate(math.pi)
        # robe diagonal bands
        cr.set_source_rgb(*robe)
        cr.move_to(x0, mid)
        cr.line_to(x0, mid - 12)
        cr.line_to(x1 - 18, y0 + 14)
        cr.line_to(x1, y0 + 14)
        cr.line_to(x1, mid)
        cr.close_path()
        cr.fill()
        cr.set_source_rgb(*blue)
        cr.move_to(x0, mid - 4)
        cr.line_to(x1 - 10, y0 + 22)
        cr.line_to(x1, y0 + 22)
        cr.line_to(x1, mid - 2)
        cr.line_to(x0, mid)
        cr.close_path()
        cr.fill()
        # face
        cr.set_source_rgb(1.0, 0.92, 0.8)
        cr.arc(35.5, y0 + 13, 7, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(0, 0, 0)
        cr.set_line_width(1)
        cr.arc(35.5, y0 + 13, 7, 0, 2 * math.pi)
        cr.stroke()
        cr.rectangle(32, y0 + 11, 1, 1)
        cr.rectangle(38, y0 + 11, 1, 1)
        cr.rectangle(33, y0 + 16, 5, 1)
        cr.fill()
        if rank == 12:   # crown
            cr.set_source_rgb(*gold)
            cr.move_to(28, y0 + 6)
            for i, yy in enumerate((y0, y0 + 4, y0 - 1, y0 + 4, y0)):
                cr.line_to(28 + i * 3.75, yy)
            cr.line_to(43, y0 + 6)
            cr.close_path()
            cr.fill_preserve()
            cr.set_source_rgb(0, 0, 0)
            cr.stroke()
        elif rank == 11:  # queen's veil
            cr.set_source_rgb(*robe)
            cr.rectangle(28, y0 + 2, 15, 3)
            cr.fill()
        else:             # jack's cap
            cr.set_source_rgb(*blue)
            cr.rectangle(29, y0 + 3, 13, 3)
            cr.fill()
        pip(cr, suit, x0 + 7, y0 + 30, 9)
        cr.restore()
    cr.restore()
    cr.set_source_rgb(*ink)
    cr.set_line_width(1)
    cr.rectangle(x0 + 0.5, y0 + 0.5, x1 - x0 - 1, y1 - y0 - 1)
    cr.stroke()
    cr.set_source_rgb(0, 0, 0)
    cr.move_to(x0, mid + 0.5)
    cr.line_to(x1, mid + 0.5)
    cr.stroke()


def draw_face(cr, rank, suit):
    _outline(cr)
    color = (1, 0, 0) if is_red(suit) else (0, 0, 0)
    txt = RANKS[rank]
    for flip in (False, True):
        _text(cr, txt, 3 if txt != "10" else 1, 3, color, 11, bold=False, flip=flip)
        cr.save()
        if flip:
            cr.translate(CW, CH)
            cr.rotate(math.pi)
        pip(cr, suit, 7, 21, 8)
        cr.restore()
    n = rank + 1
    if n == 1:
        pip(cr, suit, C, 48, 26 if suit == SPADES else 18)
    elif n <= 10:
        for x, y, f in LAYOUT[n]:
            pip(cr, suit, x, y, 13, f)
    else:
        _court(cr, rank, suit)


def draw_back(cr, back):
    _outline(cr)
    x0, y0, w, h = 3, 3, CW - 6, CH - 6
    cr.save()
    cr.rectangle(x0, y0, w, h)
    cr.clip()
    palettes = {53: ((0, 0, 0.75), (1, 1, 1)), 54: ((0, 0, 0.6), (0.4, 0.6, 1)),
                55: ((0.6, 0, 0), (1, 0.5, 0.5)), 56: ((0.5, 0.5, 0.5), (0.75, 0.75, 0.75)),
                57: ((0, 0.4, 0), (1, 0.4, 0.6)), 58: ((0, 0, 0), (0, 0.6, 0)), 59: ((0, 0, 0.6), (0, 0.6, 0)),
                60: ((0, 0.6, 0.6), (1, 1, 0)), 61: ((0, 0, 0.6), (1, 0.6, 0)), 62: ((0, 0.5, 0.5), (1, 0.9, 0.7)),
                63: ((0.5, 0.25, 0), (0.75, 0.75, 0.75)), 64: ((0, 0.5, 1), (0, 0.6, 0))}
    bg, fg = palettes.get(back, palettes[53])
    cr.set_source_rgb(*bg)
    cr.paint()
    cr.set_source_rgb(*fg)
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    if back in (53, 54, 55, 56, 58, 59):
        # crosshatch / weave: 1px diagonal lattice every 4px
        step = 4 if back == 53 else 6
        for i in range(-CH, CW + CH, step):
            cr.rectangle(0, 0, 0, 0)
            for t in range(0, CH):
                cr.rectangle(i + t, t, 1, 1)
                cr.rectangle(i + CH - t, t, 1, 1)
        cr.fill()
    else:
        for yy in range(y0 + 4, y0 + h, 10):
            for xx in range(x0 + 4 + ((yy // 10) % 2) * 5, x0 + w, 10):
                cr.arc(xx, yy, 2.5, 0, 2 * math.pi)
                cr.fill()
    cr.restore()


def draw_mark(cr, cid):
    """Fallback for the ghost, X and O bitmaps."""
    cr.set_source_rgb(0, 0, 0)
    cr.rectangle(0.5, 0.5, CW - 1, CH - 1)
    cr.set_line_width(1)
    cr.stroke()
    cr.set_line_width(5)
    if cid == MARK_O:
        cr.set_source_rgb(0, 1, 0)
        cr.arc(CW / 2, CH / 2, 27, 0, 2 * math.pi)
        cr.stroke()
    elif cid == MARK_X:
        cr.set_source_rgb(1, 0, 0)
        cr.move_to(9, 21); cr.line_to(CW - 9, CH - 21)
        cr.move_to(CW - 9, 21); cr.line_to(9, CH - 21)
        cr.stroke()


class Deck:
    """Caches card surfaces (71x96, logical pixels)."""

    def __init__(self):
        self.cache = {}
        self.dll_dir = next((d for d in DIRS if os.path.exists(os.path.join(d, "1.png"))), None)

    @property
    def authentic(self):
        return self.dll_dir is not None

    def surface(self, cid):
        s = self.cache.get(cid)
        if s is not None:
            return s
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, CW, CH)
        cr = cairo.Context(s)
        path = os.path.join(self.dll_dir, "%d.png" % cid) if self.dll_dir else None
        if path and os.path.exists(path):
            pb = GdkPixbuf.Pixbuf.new_from_file(path)
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.paint()
            if cid > MARK_O:                 # moving parts of the backs: drawn as they are
                self.cache[cid] = s
                return s
            if cid == GHOST:                 # cdtDraw ANDs it with the felt: white is see-through
                self._drop_white(s)
            # cards.dll faces are rectangles; cdtDraw keeps the 12 corner pixels of what is below
            cr.set_operator(cairo.OPERATOR_CLEAR)
            for x, y in ((0, 0), (1, 0), (0, 1), (CW - 1, 0), (CW - 2, 0), (CW - 1, 1),
                         (0, CH - 1), (1, CH - 1), (0, CH - 2), (CW - 1, CH - 1), (CW - 2, CH - 1), (CW - 1, CH - 2)):
                cr.rectangle(x, y, 1, 1)
            cr.fill()
        elif cid in (GHOST, MARK_X, MARK_O):
            draw_mark(cr, cid)
        elif cid >= FIRST_BACK:
            draw_back(cr, cid - 1)
        else:
            suit, rank = divmod(cid - 1, 13)
            draw_face(cr, rank, suit)
        self.cache[cid] = s
        return s

    @staticmethod
    def _drop_white(s):
        s.flush()
        d, st = s.get_data(), s.get_stride()
        for y in range(s.get_height()):
            for x in range(s.get_width()):
                o = y * st + 4 * x
                if d[o] > 200 and d[o + 1] > 200 and d[o + 2] > 200:
                    d[o:o + 4] = b"\0\0\0\0"
        s.mark_dirty()

    def squeezed(self, cid, w, h):
        """The card StretchBlt'ed down to w x h the way GDI does it by default (BLACKONWHITE: the pixels
        that fall together are ANDed)."""
        k = (cid, w, h)
        if k in self.cache:
            return self.cache[k]
        src = self.surface(cid)
        src.flush()
        d, st, sw, sh = src.get_data(), src.get_stride(), src.get_width(), src.get_height()
        out = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        o, ost = out.get_data(), out.get_stride()
        for y in range(h):
            for x in range(w):
                px = [255] * 4
                for j in range(y * sh // h, max(y * sh // h + 1, (y + 1) * sh // h)):
                    for i in range(x * sw // w, max(x * sw // w + 1, (x + 1) * sw // w)):
                        q = j * st + 4 * i
                        if d[q + 3]:
                            for c in range(3):
                                px[c] &= d[q + c]
                o[y * ost + 4 * x:y * ost + 4 * x + 4] = bytes(px)
        out.mark_dirty()
        self.cache[k] = out
        return out

    def paint_back(self, cr, back, x, y, tick=None):
        """The card back at x, y, with its animation frame for this 250 ms tick."""
        self.paint(cr, back, x, y)
        f = anim_frame(back, tick) if tick is not None and self.authentic else None
        if f is None:
            return
        w, h, frames = ANIM[back]
        cid, dx, dy = frames[f]
        if cid == back:
            return
        cr.save()
        cr.rectangle(x + dx, y + dy, w, h)
        cr.clip()
        self.paint(cr, cid, x + dx, y + dy)
        cr.restore()

    def paint(self, cr, cid, x, y, invert=False):
        s = self.surface(cid)
        cr.save()
        cr.set_source_surface(s, x, y)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        if invert:
            # FreeCell shows the selected card inverted (PATINVERT)
            cr.set_operator(cairo.OPERATOR_DIFFERENCE)
            cr.set_source_rgb(1, 1, 1)
            cr.mask_surface(s, x, y)
        cr.restore()

    def paint_face(self, cr, rank, suit, x, y, invert=False):
        self.paint(cr, card_id(rank, suit), x, y, invert)
