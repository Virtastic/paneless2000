"""Solitaire - a replica of Windows 2000 sol.exe (Klondike) in GTK3.

Green felt, the original 71x96 cards, Draw One/Three, Standard/Vegas/None
scoring with sol.exe's point values, timed game, status bar with menu hints, Deck
and Options dialogs from sol.exe's own templates, the animated backs, Undo,
right-click auto-play and the bouncing-cards finale.
"""
import random
import sys
import time

import cairo

from .common import (Gtk, Gdk, GLib, MenuBuilder, about, help_topics, load_ini, save_ini, app_window,
                     message, fill, FACE, BLACK, WHITE, NAVY)
import paneless_a11y as a11y
from .cards import Deck, CW, CH, BACKS, GHOST, MARK_X, MARK_O, ANIM, card_id, is_red
from .res import SysFont, dialog

ICON = "sgt-solo"     # Win2K theme maps sgt-solo to sol.exe 500
GREEN = (0.0, 0.5, 0.0)
DY_DOWN, DY_UP, DX_WASTE = 3, 15, 14
TOP_Y = 5
STATUS_H = 17         # black line + one row of the System font, inside the client edge
HINTS = {"Deal": "Deal a new game", "Undo": "Undo last action", "Deck...": "Choose new deck back",
         "Options...": "Change Solitaire options", "Exit": "Exit Solitaire", "Contents": "Index of Solitaire help topics",
         "Search for Help on...": "Search the Help Engine for a specific topic", "How to Use Help": "Help using help",
         "About Solitaire": "About Solitaire"}         # sol.exe strings 1000-1004, 2000, 65506-65508


def card_name(rank, suit):
    """for screen readers"""
    r = ("Ace", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Jack", "Queen", "King")[rank]
    return "%s of %s" % (r, ("Clubs", "Diamonds", "Hearts", "Spades")[suit])


class Solitaire:
    def __init__(self):
        self.ini = load_ini("sol")
        s = self.ini["sol"]
        self.draw3 = s.get("DrawThree", "1") == "1"
        self.scoring = s.get("Scoring", "standard")        # standard | vegas | none
        self.timed = s.get("Timed", "1") == "1"
        self.statusbar = s.get("StatusBar", "1") == "1"
        self.outline = s.get("Outline", "0") == "1"
        self.keep_score = s.get("KeepScore", "0") == "1"
        back = int(s.get("Back", "0"))
        if back == GHOST:                       # saved by the first version, which offered the wrong bitmap
            back = BACKS[0]
        # sol.exe picks a random back until one is chosen in the Deck dialog
        self.back_chosen = back in BACKS
        self.back = back if self.back_chosen else random.choice(BACKS)
        self.vegas_bank = int(s.get("VegasBank", "0")) if self.keep_score else 0
        self.deck = Deck()

        self.win = app_window("Solitaire", ICON, resizable=True)
        self.win.set_default_size(585 + 0, 390 + 19 + 20)
        self.win.connect("destroy", self.quit)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(box)
        mb = MenuBuilder(self.win)
        self.mb = mb
        bar = mb.build([
            ("_Game", [("_Deal", "F2", self.deal), "-", ("_Undo", None, self.undo),
                       ("De_ck...", None, self.deck_dialog), ("_Options...", None, self.options), "-",
                       ("E_xit", None, self.win.destroy)]),
            ("_Help", [("_Contents", "F1", lambda: help_topics(self.win, "sol")),
                       ("_Search for Help on...", None, lambda: help_topics(self.win, "sol", "Solitaire")),
                       ("_How to Use Help", None, lambda: help_topics(self.win, "start")), "-",
                       ("_About Solitaire", None, lambda: about(self.win, "Solitaire", ICON,
                                                                "Developed for Microsoft by Wes Cherry"))]),
        ])
        for label, hint in HINTS.items():
            mb.items[label].connect("select", lambda w, h=hint: self.set_hint(h))
            mb.items[label].connect("deselect", lambda w: self.set_hint(""))
        box.pack_start(bar, False, False, 0)
        self.da = Gtk.DrawingArea()
        self.da.set_size_request(400, 300)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                           Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.da.set_can_focus(True)
        self.da.connect("draw", self.draw)
        self.da.connect("button-press-event", self.on_press)
        self.da.connect("button-release-event", self.on_release)
        self.da.connect("motion-notify-event", self.on_motion)
        # sol.exe has a sunken client edge (WS_EX_CLIENTEDGE) around the felt
        frame = Gtk.Frame()
        frame.set_shadow_type(Gtk.ShadowType.IN)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        frame.add(inner)
        inner.pack_start(self.da, True, True, 0)
        box.pack_start(frame, True, True, 0)
        self.sysfont = SysFont()
        self.sb = Gtk.DrawingArea()
        self.sb.set_size_request(-1, STATUS_H)
        self.sb.connect("draw", self.draw_status)
        a11y.items(self.da, self.names, lambda k: k == "stock" and not self.anim and self.click_stock(), "panel", "Solitaire")
        a11y.text(self.sb, lambda: " ".join(t for t in (self.status_text, "" if self.scoring == "none" else "Score: %d" % self.score, "Time: %d" % self.seconds if self.timed else "") if t))
        inner.pack_start(self.sb, False, False, 0)
        self.win.connect("key-press-event", self.on_key)
        self.status_text = ""
        self.timer_id = None
        self.ticks = 0
        self.anim = None
        self.drag = None
        self.deal()
        self.win.show_all()
        self.sb.set_visible(self.statusbar)

    def names(self):
        """For screen readers: the piles as they lie; a card that is face down keeps its secret"""
        if self.anim:
            return []
        out = [a11y.item("stock", "push button", "Deck: %s" % ("%d cards" % len(self.stock) if self.stock else "empty"), self.colx(0), TOP_Y, CW, CH, "p")]
        if self.waste:
            out.append(a11y.item("waste", "list item", "Dealt: " + card_name(*self.waste[-1][0]), self.waste_positions()[-1], TOP_Y, CW, CH))
        for i, f in enumerate(self.found):
            out.append(a11y.item("f%d" % i, "list item", "Suit stack %d: %s" % (i + 1, card_name(*f[-1][0]) if f else "empty"), self.colx(3 + i), TOP_Y, CW, CH))
        for i, p in enumerate(self.tab):
            ys = self.tab_positions(i)
            if not p:
                out.append(a11y.item("t%d" % i, "list item", "Row stack %d: empty" % (i + 1), self.colx(i), self.tab_y(), CW, CH))
            for k, (c, up) in enumerate(p):
                h = CH if k == len(p) - 1 else ys[k + 1] - ys[k]
                out.append(a11y.item("t%d.%d" % (i, k), "list item", "Row stack %d: %s" % (i + 1, card_name(*c) if up else "card face down"), self.colx(i), ys[k], CW, h))
        return out

    def set_hint(self, text):
        self.status_text = text
        self.sb.queue_draw()

    def update_undo(self):
        self.mb.items["Undo"].set_sensitive(bool(self.undo_state))

    def on_key(self, w, ev):
        alt_shift = Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SHIFT_MASK
        if self.anim and ev.keyval == Gdk.KEY_Escape:
            self.stop_anim()
            self.ask_deal_again()
            return True
        if ev.keyval in (Gdk.KEY_2, Gdk.KEY_at) and ev.state & alt_shift == alt_shift and not self.anim:
            self.force_win()                    # sol.exe's hidden accelerator
            return True
        return False

    def force_win(self):
        self.stock, self.waste, self.waste_fan, self.undo_state = [], [], 0, None
        self.tab = [[] for _ in range(7)]
        self.found = [[[(r, s), True] for r in range(13)] for s in range(4)]
        self.after_move()

    # ------------------------------------------------------------ game
    def deal(self):
        self.stop_anim()
        cards = [(r, s) for s in range(4) for r in range(13)]
        random.shuffle(cards)
        self.tab = []
        for i in range(7):
            pile = []
            for j in range(i + 1):
                pile.append([cards.pop(), j == i])
            self.tab.append(pile)
        self.stock = [[c, False] for c in cards]
        self.waste = []
        self.waste_fan = 0       # how many waste cards are fanned (draw three)
        self.found = [[] for _ in range(4)]
        self.passes = 0
        self.bonus = 0
        self.undo_state = None
        self.update_undo()
        self.seconds = 0
        self.ticks = 0
        self.started = False
        if self.scoring == "vegas":
            self.vegas_bank = (self.vegas_bank if self.keep_score else 0) - 52
            self.score = self.vegas_bank
        else:
            self.score = 0
        if self.timer_id:
            GLib.source_remove(self.timer_id)
            self.timer_id = None
        self.da.queue_draw()
        self.sb.queue_draw()

    def snapshot(self):
        import copy
        self.undo_state = copy.deepcopy((self.tab, self.stock, self.waste, self.waste_fan, self.found,
                                         self.passes, self.score))
        self.update_undo()

    def undo(self):
        if not self.undo_state:
            return
        (self.tab, self.stock, self.waste, self.waste_fan, self.found, self.passes, self.score) = self.undo_state
        self.undo_state = None
        if self.scoring == "vegas":
            self.vegas_bank = self.score            # else the taken-back $5 would stay in the kept score
        self.update_undo()
        self.da.queue_draw()
        self.sb.queue_draw()

    def start(self):
        if not self.started:
            self.started = True
            if self.timed:
                self.timer_id = GLib.timeout_add(250, self.tick)       # sol.exe's timer: also moves the backs

    def tick(self):
        if not self.started:
            return False
        self.ticks += 1
        if self.back in ANIM and self.stock:
            x, y = self.stock_top()
            self.da.queue_draw_area(x, y, CW, CH)
        if self.ticks % 4:
            return True
        self.seconds += 1
        if self.scoring == "standard" and self.seconds % 10 == 0:
            self.score = max(0, self.score - 2)
        self.sb.queue_draw()
        return True

    def add(self, pts):
        if self.scoring == "standard":
            self.score = max(0, self.score + pts)
        self.sb.queue_draw()

    def vegas(self, pts):
        if self.scoring == "vegas":
            self.score += pts
            self.vegas_bank = self.score
        self.sb.queue_draw()

    def max_passes(self):
        if self.scoring != "vegas":
            return None
        return 3 if self.draw3 else 1

    def click_stock(self):
        self.start()
        if self.stock:
            self.snapshot()
            n = 3 if self.draw3 else 1
            moved = 0
            for _ in range(n):
                if self.stock:
                    c = self.stock.pop()
                    c[1] = True
                    self.waste.append(c)
                    moved += 1
            self.waste_fan = moved
        else:
            mp = self.max_passes()
            if mp is not None and self.passes + 1 >= mp:
                return
            if not self.waste:
                return
            self.snapshot()
            self.passes += 1
            self.stock = [[c, False] for c, _ in reversed(self.waste)]
            self.waste = []
            self.waste_fan = 0
            if self.scoring == "standard" and (not self.draw3 or self.passes >= 3):
                self.add(-100 if not self.draw3 else -20)
        self.da.queue_draw()

    def can_found(self, card, fi):
        r, s = card
        f = self.found[fi]
        if not f:
            return r == 0
        tr, ts = f[-1][0]
        return ts == s and r == tr + 1

    def can_tab(self, card, ti):
        r, s = card
        p = self.tab[ti]
        if not p:
            return r == 12
        (tr, ts), up = p[-1]
        return up and r == tr - 1 and is_red(s) != is_red(ts)

    def found_for(self, card):
        for i in range(4):
            if self.can_found(card, i):
                return i
        return None

    def remove_from(self, src, n):
        kind, i = src
        pile = self.pile(src)
        cards = pile[-n:]
        del pile[-n:]
        if kind == "waste":
            self.waste_fan = max(1 if self.waste else 0, self.waste_fan - 1) if self.draw3 else 0
        return cards

    def pile(self, ref):
        kind, i = ref
        return {"tab": lambda: self.tab[i], "found": lambda: self.found[i], "waste": lambda: self.waste,
                "stock": lambda: self.stock}[kind]()

    def move(self, src, n, dst):
        """Validated move of n cards from src to dst. Returns True on success."""
        pile = self.pile(src)
        if n <= 0 or n > len(pile):
            return False
        moving = pile[-n:]
        if not all(up for _, up in moving):
            return False
        kind, j = dst
        if kind == "found":
            if n != 1 or not self.can_found(moving[0][0], j):
                return False
        elif kind == "tab":
            if not self.can_tab(moving[0][0], j):
                return False
        else:
            return False
        self.snapshot()
        cards = self.remove_from(src, n)
        self.pile(dst).extend(cards)
        self.start()
        sk = src[0]
        if kind == "found":
            self.add(10)
            self.vegas(5)
        elif sk == "waste":
            self.add(5)
        elif sk == "found":
            self.add(-15)
            self.vegas(-5)
        self.after_move()
        return True

    def after_move(self):
        self.da.queue_draw()
        self.sb.queue_draw()
        if sum(len(f) for f in self.found) == 52:
            self.won()

    def flip(self, ti):
        p = self.tab[ti]
        if p and not p[-1][1]:
            self.snapshot()
            p[-1][1] = True
            self.add(5)
            self.start()
            self.da.queue_draw()

    def autoplay(self):
        moved = True
        while moved:
            moved = False
            if self.waste:
                f = self.found_for(self.waste[-1][0])
                if f is not None:
                    self.move(("waste", 0), 1, ("found", f))
                    moved = True
                    continue
            for i, p in enumerate(self.tab):
                if p and p[-1][1]:
                    f = self.found_for(p[-1][0])
                    if f is not None:
                        self.move(("tab", i), 1, ("found", f))
                        moved = True
                        break

    # ------------------------------------------------------------ layout
    def xgap(self):
        w = self.da.get_allocated_width()
        return max(2, (w - 7 * CW) // 8)

    def colx(self, i):
        g = self.xgap()
        return g + i * (CW + g)

    def tab_y(self):
        return TOP_Y + CH + 6       # measured: tableau 107px below the client top

    def tab_positions(self, i):
        y = self.tab_y()
        out = []
        for c, up in self.tab[i]:
            out.append(y)
            y += DY_UP if up else DY_DOWN
        return out

    def waste_positions(self):
        """x positions of the visible waste cards (last up to 3 fanned)."""
        x = self.colx(1)
        n = len(self.waste)
        fan = min(self.waste_fan, n) if self.draw3 else 0
        res = []
        for k in range(n):
            off = 0
            idx_from_top = n - 1 - k
            if fan and idx_from_top < fan:
                off = (fan - 1 - idx_from_top) * DX_WASTE
            res.append(x + off)
        return res

    def hit(self, x, y):
        """Return (pile ref, index) under the point."""
        if TOP_Y <= y < TOP_Y + CH:
            if self.colx(0) <= x < self.colx(0) + CW:
                return ("stock", 0), len(self.stock) - 1
            if self.waste:
                wx = self.waste_positions()[-1]
                if wx <= x < wx + CW:
                    return ("waste", 0), len(self.waste) - 1
            for i in range(4):
                fx = self.colx(3 + i)
                if fx <= x < fx + CW:
                    return ("found", i), len(self.found[i]) - 1
        for i in range(7):
            cx = self.colx(i)
            if cx <= x < cx + CW:
                ys = self.tab_positions(i)
                if not ys:
                    if self.tab_y() <= y < self.tab_y() + CH:
                        return ("tab", i), -1
                    return None
                for k in range(len(ys) - 1, -1, -1):
                    if ys[k] <= y < ys[k] + CH:
                        return ("tab", i), k
        return None

    def drop_target(self, x, y):
        """Pile whose card rect overlaps the dragged card the most."""
        best, area = None, 0
        cands = [(("found", i), self.colx(3 + i), TOP_Y) for i in range(4)]
        for i in range(7):
            ys = self.tab_positions(i)
            cands.append((("tab", i), self.colx(i), ys[-1] if ys else self.tab_y()))
        for ref, px, py in cands:
            ox = max(0, min(x + CW, px + CW) - max(x, px))
            oy = max(0, min(y + CH, py + CH) - max(y, py))
            if ox * oy > area:
                best, area = ref, ox * oy
        return best

    # ------------------------------------------------------------ input
    def on_press(self, w, ev):
        self.da.grab_focus()
        if self.anim:
            self.stop_anim()
            self.ask_deal_again()
            return True
        h = self.hit(ev.x, ev.y)
        if ev.button == 3:
            self.autoplay()
            return True
        if ev.button != 1 or not h:
            return True
        ref, k = h
        kind, i = ref
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            pile = self.pile(ref)
            if kind in ("tab", "waste") and pile and k == len(pile) - 1 and pile[-1][1]:
                f = self.found_for(pile[-1][0])
                if f is not None:
                    self.move(ref, 1, ("found", f))
            self.drag = None
            return True
        if kind == "stock":
            self.click_stock()
            return True
        pile = self.pile(ref)
        if not pile or k < 0:
            return True
        if kind == "tab" and k == len(pile) - 1 and not pile[k][1]:
            self.flip(i)
            return True
        if not pile[k][1]:
            return True
        if kind in ("waste", "found"):
            k = len(pile) - 1
        n = len(pile) - k
        if kind == "waste":
            ox = self.waste_positions()[-1]
            oy = TOP_Y
        elif kind == "found":
            ox, oy = self.colx(3 + i), TOP_Y
        else:
            ox, oy = self.colx(i), self.tab_positions(i)[k]
        self.drag = {"src": ref, "n": n, "cards": [c for c, _ in pile[-n:]], "dx": ev.x - ox, "dy": ev.y - oy,
                     "x": ox, "y": oy, "moved": False, "x0": ev.x, "y0": ev.y}
        return True

    def on_motion(self, w, ev):
        d = self.drag
        if not d:
            return True
        if abs(ev.x - d["x0"]) + abs(ev.y - d["y0"]) > 2:
            d["moved"] = True
        d["x"] = ev.x - d["dx"]
        d["y"] = ev.y - d["dy"]
        self.da.queue_draw()
        return True

    def on_release(self, w, ev):
        d = self.drag
        self.drag = None
        if not d or ev.button != 1:
            return True
        if d["moved"]:
            tgt = self.drop_target(d["x"], d["y"])
            if tgt and tgt != d["src"]:
                self.move(d["src"], d["n"], tgt)
        self.da.queue_draw()
        return True

    # ------------------------------------------------------------ drawing
    def stock_top(self):
        k = (len(self.stock) - 1) // 10
        return self.colx(0) + 2 * k, TOP_Y + k

    def draw(self, w, cr):
        if self.anim:
            cr.set_source_surface(self.anim["surf"], 0, 0)
            cr.paint()
            return True
        cr.set_source_rgb(*GREEN)
        cr.paint()
        self.draw_table(cr)
        return True

    def draw_table(self, cr, skip_drag=True):
        deck = self.deck
        drag = self.drag if (self.drag and self.drag["moved"]) else None
        hide = (drag["src"], drag["n"]) if drag and not self.outline else None
        # stock
        x0 = self.colx(0)
        if self.stock:
            layers = (len(self.stock) - 1) // 10
            for k in range(layers):
                deck.paint(cr, self.back, x0 + 2 * k, TOP_Y + k)
            deck.paint_back(cr, self.back, x0 + 2 * layers, TOP_Y + layers,
                            self.ticks if self.started and self.timed else None)
        else:
            mp = self.max_passes()
            deck.paint(cr, MARK_X if mp is not None and self.passes + 1 >= mp else MARK_O, x0, TOP_Y)
        # waste
        if self.waste:
            xs = self.waste_positions()
            n = len(self.waste)
            upto = n - (hide[1] if hide and hide[0][0] == "waste" else 0)
            start = max(0, upto - 3)
            for k in range(start, upto):
                deck.paint(cr, card_id(*self.waste[k][0]), xs[k], TOP_Y)
        # foundations
        for i in range(4):
            fx = self.colx(3 + i)
            f = self.found[i]
            cnt = len(f) - (1 if hide and hide[0] == ("found", i) else 0)
            if cnt > 0:
                deck.paint(cr, card_id(*f[cnt - 1][0]), fx, TOP_Y)
            else:
                deck.paint(cr, GHOST, fx, TOP_Y)
        # tableau
        for i in range(7):
            p = self.tab[i]
            ys = self.tab_positions(i)
            cnt = len(p) - (hide[1] if hide and hide[0] == ("tab", i) else 0)
            for k in range(cnt):
                c, up = p[k]
                deck.paint(cr, card_id(*c) if up else self.back, self.colx(i), ys[k])
        if drag:
            if self.outline:
                cr.set_source_rgb(0, 0, 0)
                cr.set_line_width(1)
                hgt = CH + DY_UP * (drag["n"] - 1)
                cr.rectangle(drag["x"] + 0.5, drag["y"] + 0.5, CW - 1, hgt - 1)
                cr.stroke()
            else:
                for k, c in enumerate(drag["cards"]):
                    deck.paint(cr, card_id(*c), drag["x"], drag["y"] + k * DY_UP)

    def draw_status(self, w, cr):
        """sol.exe's status bar: a black line, white, the System font; score and time at the right."""
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, STATUS_H, WHITE)
        fill(cr, 0, 0, W, 1, BLACK)
        f = self.sysfont
        f.draw(cr, self.status_text, 4, 1)
        parts = []
        if self.bonus:
            parts.append(("Bonus: %d " % self.bonus, False))
        if self.scoring == "vegas":
            parts.append(("Score: ", False))
            parts.append(("%s$%d " % ("-" if self.score < 0 else "", abs(self.score)), self.score < 0))
        elif self.scoring == "standard":
            parts.append(("Score: %d " % self.score, False))
        if self.timed:
            parts.append(("Time: %d" % self.seconds, False))
        x = W - 4 - sum(f.width(t) for t, _ in parts)
        fill(cr, x - 4, 1, W - x + 4, STATUS_H - 1, WHITE)
        for t, red in parts:
            if red:
                cr.push_group()
                nx = f.draw(cr, t, x, 1)
                mask = cr.pop_group()
                cr.set_source_rgb(1, 0, 0)
                cr.mask(mask)
                x = nx
            else:
                x = f.draw(cr, t, x, 1)
        return True

    # ------------------------------------------------------------ finale
    def won(self):
        if self.timer_id:
            GLib.source_remove(self.timer_id)
            self.timer_id = None
        self.started = False
        self.undo_state = None                      # a finished game cannot be taken back and won again
        self.update_undo()
        if self.scoring == "standard" and self.timed and self.seconds >= 30:
            self.bonus = 700000 // self.seconds
            self.add(self.bonus)
        self.save()
        self.set_hint("Press Esc or a mouse button to stop...")
        a = self.da.get_allocation()
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, a.width, a.height)
        cr = cairo.Context(surf)
        cr.set_source_rgb(*GREEN)
        cr.paint()
        self.draw_table(cr)
        queue = []
        for rank in range(12, -1, -1):
            for i in range(4):
                queue.append((self.found[i][rank][0], self.colx(3 + i)))
        self.anim = {"surf": surf, "queue": queue, "cur": None, "W": a.width, "H": a.height}
        GLib.timeout_add(12, self.anim_step)

    def anim_step(self):
        an = self.anim
        if not an:
            return False
        cr = cairo.Context(an["surf"])
        if an["cur"] is None:
            if not an["queue"]:
                self.stop_anim()
                self.ask_deal_again()
                return False
            card, x = an["queue"].pop(0)
            vx = random.choice([-1, 1]) * random.randint(2, 6)
            an["cur"] = [card, float(x), float(TOP_Y), vx, -random.uniform(0, 8)]
        c = an["cur"]
        for _ in range(2):
            c[4] += 0.98
            c[1] += c[3]
            c[2] += c[4]
            if c[2] > an["H"] - CH:
                c[2] = an["H"] - CH
                c[4] = -c[4] * 0.75
            self.deck.paint(cr, card_id(*c[0]), int(c[1]), int(c[2]))
            if c[1] < -CW or c[1] > an["W"]:
                an["cur"] = None
                break
        self.da.queue_draw()
        return True

    def stop_anim(self):
        if self.anim:
            self.set_hint("")
        self.anim = None
        self.da.queue_draw()

    def ask_deal_again(self):
        if message(self.win, "Solitaire", "Deal Again?", "question", ("Yes", "No")) == "Yes":
            self.deal()

    # ------------------------------------------------------------ dialogs
    def deck_dialog(self):
        """Select Card Back: dialog 101, twelve owner-drawn buttons with the back squeezed to 33 x 62."""
        chosen = [self.back]
        areas = []
        d = None

        def make(b):
            da = Gtk.DrawingArea()
            da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)

            def draw(w, cr):
                W, H = w.get_allocated_width(), w.get_allocated_height()
                fill(cr, 0, 0, W, H, NAVY if chosen[0] == b else FACE)
                fill(cr, 2, 2, W - 4, H - 4, FACE)
                s = self.deck.squeezed(b, W - 6, H - 6)
                cr.set_source_surface(s, 3, 3)
                cr.get_source().set_filter(cairo.FILTER_NEAREST)
                cr.paint()
                return True

            def press(w, ev):
                chosen[0] = b
                for a in areas:
                    a.queue_draw()
                if ev.type == Gdk.EventType._2BUTTON_PRESS:
                    d.response(Gtk.ResponseType.OK)
                return True
            da.connect("draw", draw)
            da.connect("button-press-event", press)
            areas.append(da)
            return da

        d = dialog(self.win, "sol", 101, custom={b: (lambda c, b=b: make(b)) for b in BACKS})

        def key(w, ev):
            step = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -6, Gdk.KEY_Down: 6}.get(ev.keyval)
            if step is None:
                return False
            chosen[0] = BACKS[(BACKS.index(chosen[0]) + step) % 12]
            for a in areas:
                a.queue_draw()
            return True
        d.connect("key-press-event", key)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.back = chosen[0]
            self.back_chosen = True
            self.save()
            self.da.queue_draw()
        d.destroy()

    def options(self):
        """Options: dialog 103."""
        d = dialog(self.win, "sol", 103)
        p = d.page
        score = {"standard": 302, "vegas": 303, "none": 304}
        p.check(301 if self.draw3 else 300, True)
        p.check(score[self.scoring], True)
        p.check(305, self.timed)
        p.check(306, self.statusbar)
        p.check(307, self.outline)
        p.check(308, self.keep_score)
        p.sensitive(308, self.scoring == "vegas")
        p.sensitive(310, self.scoring == "vegas")
        p.on(303, "toggled", lambda w: (p.sensitive(308, w.get_active()), p.sensitive(310, w.get_active())))
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            new_draw3 = p.check(301)
            new_scoring = next(k for k, i in score.items() if p.check(i))
            redeal = new_draw3 != self.draw3 or new_scoring != self.scoring or p.check(305) != self.timed
            self.draw3, self.scoring = new_draw3, new_scoring
            self.timed, self.statusbar, self.outline, self.keep_score = (p.check(i) for i in (305, 306, 307, 308))
            self.sb.set_visible(self.statusbar)
            self.save()
            if redeal:
                self.deal()
            self.da.queue_draw()
            self.sb.queue_draw()
        d.destroy()

    def save(self):
        s = self.ini["sol"]
        s["DrawThree"] = "1" if self.draw3 else "0"
        s["Scoring"] = self.scoring
        s["Timed"] = "1" if self.timed else "0"
        s["StatusBar"] = "1" if self.statusbar else "0"
        s["Outline"] = "1" if self.outline else "0"
        s["KeepScore"] = "1" if self.keep_score else "0"
        if self.back_chosen:
            s["Back"] = str(self.back)
        s["VegasBank"] = str(self.vegas_bank)
        try:
            save_ini("sol", self.ini)
        except OSError:
            pass

    def quit(self, *_):
        self.save()
        Gtk.main_quit()


def main(argv=None):
    Solitaire()
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
