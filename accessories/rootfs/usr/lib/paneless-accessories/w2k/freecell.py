"""FreeCell - a replica of Windows 2000 freecell.exe in GTK3.

Uses Microsoft's exact deal generator, so game #N deals the same cards as on
Windows (game 1: JD 2D 9H JC 5D 7H 7C 5H ...).  Click-to-select with inverted
card, supermoves, safe auto-play to the home cells, "Cards Left" in the menu
bar, Select Game / Restart / Statistics / Options / Undo.
"""
import random
import sys

from .common import Gtk, Gdk, GLib, install_css, MenuBuilder, about, help_topics, load_ini, save_ini, app_window, message
import paneless_a11y as a11y
from .cards import Deck, CW, CH, card_id, is_red
from .res import surface, blit, dialog

ICON = "aisleriot"     # Win2K theme maps aisleriot to freecell.exe 601
GREEN = (0.0, 0.5, 0.0)
TAB_Y = CH + 12      # measured from a Win2K/ME screenshot
DY = 18


def ms_deal(seed):
    """Microsoft FreeCell deal: returns 8 columns of (rank, suit)."""
    if seed in (-1, -2):                # freecell.exe's two hidden games nobody can win, dealt by its own two loops
        if seed == -1:
            left = [range(i, i + 4) for i in range(0, 56, 8)]
            right = [range(i, i + 4) for i in range(44, 0, -8)]
        else:
            left = [range(3, -1, -1)] + [range(i, i - 4, -1) for i in range(51, 27, -4)]
            right = [range(i, i - 4, -1) for i in range(27, 3, -4)]
        return [[divmod(row[c], 4) for row in half] for half in (left, right) for c in range(4)]
    state = seed

    def rnd():
        nonlocal state
        state = (state * 214013 + 2531011) & 0x7FFFFFFF
        return state >> 16
    n = 52
    cards = list(range(n - 1, -1, -1))
    for i in range(n):
        j = (n - 1) - rnd() % (n - i)
        cards[i], cards[j] = cards[j], cards[i]
    cols = [[] for _ in range(8)]
    for k, c in enumerate(cards):
        rank, suit = divmod(c, 4)       # suits C D H S
        cols[k % 8].append((rank, suit))
    return cols


def card_name(rank, suit):
    """for screen readers"""
    r = ("Ace", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Jack", "Queen", "King")[rank]
    return "%s of %s" % (r, ("Clubs", "Diamonds", "Hearts", "Spades")[suit])


class FreeCell:
    def __init__(self):
        self.ini = load_ini("freecell")
        s = self.ini["freecell"]
        self.msgs = s.get("Messages", "1") == "1"
        self.quick = s.get("QuickPlay", "0") == "1"
        self.dbl_free = s.get("DblClick", "1") == "1"
        self.stats = {k: int(s.get(k, "0")) for k in ("won", "lost", "streak", "wstreak", "lstreak", "stype")}
        self.session = [0, 0]
        self.fate = None                # Ctrl+Shift+F10
        self.deck = Deck()

        self.win = app_window("FreeCell", ICON, resizable=True)
        # "Cards Left" sits in the menu bar in black text, like freecell.exe
        install_css(b"#cards-left, #cards-left label, #cards-left:disabled label { color: #000000; }")
        self.win.set_default_size(632, 460)
        self.win.connect("delete-event", lambda *_: not self.resign())
        self.win.connect("destroy", self.quit)
        self.win.connect("key-press-event", self.on_key)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(box)
        mb = MenuBuilder(self.win)
        self.mb = mb
        bar = mb.build([
            ("_Game", [("_New Game", "F2", self.new_random), ("_Select Game", "F3", self.select_game),
                       ("_Restart Game", None, self.restart), "-",
                       ("S_tatistics...", "F4", self.statistics), ("_Options...", "F5", self.options), "-",
                       ("_Undo", "F10", self.undo), "-", ("E_xit", None, lambda: self.resign() and self.win.destroy())]),
            ("_Help", [("_Contents", "F1", lambda: help_topics(self.win, "freecell")),
                       ("_Search for Help on...", None, lambda: help_topics(self.win, "freecell", "FreeCell")),
                       ("_How to Use Help", None, lambda: help_topics(self.win, "start")), "-",
                       ("_About FreeCell...", None, lambda: about(self.win, "FreeCell", ICON, "by Jim Horne"))]),
        ])
        self.left_item = Gtk.MenuItem(label="")
        self.left_item.set_sensitive(False)
        self.left_item.set_right_justified(True)
        self.left_item.set_name("cards-left")
        bar.append(self.left_item)
        box.pack_start(bar, False, False, 0)
        self.da = Gtk.DrawingArea()
        self.da.set_size_request(8 * CW + 9 * 2, 300)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                           Gdk.EventMask.POINTER_MOTION_MASK)
        self.da.connect("button-release-event", self.on_release)
        self.da.connect("draw", self.draw)
        self.da.connect("button-press-event", self.on_press)
        self.da.connect("motion-notify-event", self.on_motion)
        box.pack_start(self.da, True, True, 0)
        a11y.items(self.da, self.names, None, "panel", "FreeCell")
        self.king_dir = "left"
        self.game = None
        self.cols = [[] for _ in range(8)]
        self.free = [None] * 4
        self.home = [[] for _ in range(4)]
        self.sel = None
        self.peek = None
        self.finished = False
        self.moved = False
        self.history = []
        self.update_menu()
        self.win.show_all()
        self.update_left()

    def names(self):
        """For screen readers: the cells and every card"""
        W, out = self.da.get_allocated_width(), []
        for i, c in enumerate(self.free):
            out.append(a11y.item("f%d" % i, "list item", "Free cell %d: %s" % (i + 1, card_name(*c) if c else "empty"), i * CW, 0, CW, CH, "s" + ("S" if self.sel == ("free", i) else "")))
        for i, h in enumerate(self.home):
            out.append(a11y.item("h%d" % i, "list item", "Home cell %d: %s" % (i + 1, card_name(*h[-1]) if h else "empty"), W - 4 * CW + i * CW, 0, CW, CH))
        for i, col in enumerate(self.cols):
            dy = self.col_dy(i)
            for k, c in enumerate(col):
                last = k == len(col) - 1
                out.append(a11y.item("c%d.%d" % (i, k), "list item", "Column %d: %s" % (i + 1, card_name(*c)), self.colx(i), TAB_Y + k * dy, CW, CH if last else dy,
                                     "s" + ("S" if last and self.sel == ("col", i) else "")))
        return out

    def update_menu(self):
        """Restart Game and Undo are grey until there is something to restart or undo."""
        self.mb.items["Restart Game"].set_sensitive(self.game is not None)
        self.mb.items["Undo"].set_sensitive(bool(self.history) and not self.finished)

    # ------------------------------------------------------------ game
    def resign(self):
        """A game in progress counts as lost: freecell.exe asks first."""
        if self.game is None or self.finished or not self.moved:
            return True
        if message(self.win, "FreeCell", "Do you want to resign this game?", "question", ("Yes", "No")) != "Yes":
            return False
        self.record(False)
        self.moved = False
        return True

    def start_game(self, num):
        if not self.resign():
            return
        self.game = num
        self.cols = [list(c) for c in ms_deal(num)]
        self.free = [None] * 4
        self.home = [[] for _ in range(4)]
        self.sel = None
        self.history = []
        self.finished = False
        self.fate = None
        self.moved = False
        self.update_menu()
        self.win.set_title("FreeCell Game #%d" % num)
        self.update_left()
        self.da.queue_draw()

    def new_random(self):
        self.start_game(random.randint(1, 32000))

    def restart(self):
        if self.game is not None:
            self.start_game(self.game)

    def select_game(self):
        d = dialog(self.win, "freecell", "GAMENUM")
        e = d.page.w[203]
        e.set_text(str(random.randint(1, 32000)))
        e.select_region(0, -1)
        e.grab_focus()
        d.show_all()
        while True:                     # a number that is no game: the box asks again, as freecell.exe does
            r = d.run()
            text = e.get_text().strip()
            if r != Gtk.ResponseType.OK:
                n = None
                break
            n = int(text) if text.lstrip("-").isdecimal() and text.isascii() else 0
            if n in (-1, -2) or 1 <= n <= 32000:
                break
            e.set_text(str(random.randint(1, 32000)))
            e.select_region(0, -1)
            e.grab_focus()
        d.destroy()
        if n is not None:
            self.start_game(n)

    def update_left(self):
        n = 52 - sum(len(h) for h in self.home)
        self.left_item.set_label("Cards Left: %d" % n if self.game is not None else "")
        a11y.name(self.left_item, "Cards Left")

    def snapshot(self):
        # freecell.exe takes back one move (with the cards it sent home)
        self.history = [([list(c) for c in self.cols], list(self.free), [list(h) for h in self.home])]

    def undo(self):
        if self.history and not self.finished:
            self.cols, self.free, self.home = self.history.pop()
            self.sel = None
            self.update_left()
            self.update_menu()
            self.da.queue_draw()

    # ------------------------------------------------------------ rules
    @staticmethod
    def stacks_on(a, b):
        """a can go on b in the tableau."""
        return a[0] == b[0] - 1 and is_red(a[1]) != is_red(b[1])

    def home_index(self, card):
        r, s = card
        for i, h in enumerate(self.home):
            if r == 0 and not h:
                return i          # aces go to the first empty home cell
            if r > 0 and h and h[-1][1] == s and h[-1][0] == r - 1:
                return i
        return None

    def max_move(self, to_empty_col):
        free = sum(c is None for c in self.free)
        empty = sum(1 for c in self.cols if not c) - (1 if to_empty_col else 0)
        return (free + 1) * (2 ** max(0, empty))

    def run_length(self, col):
        c = self.cols[col]
        if not c:
            return 0
        n = 1
        while n < len(c) and self.stacks_on(c[-n], c[-n - 1]):
            n += 1
        return n

    def safe_home(self, card):
        r, s = card
        if r <= 1:
            return True
        opp = [k for k in range(4) if is_red(k) != is_red(s)]
        tops = {}
        for h in self.home:
            if h:
                tops[h[-1][1]] = h[-1][0]
        return all(tops.get(k, -1) >= r - 1 for k in opp)

    def auto_play(self):
        changed = True
        while changed:
            changed = False
            for i in range(8):
                if self.cols[i] and self.safe_home(self.cols[i][-1]):
                    h = self.home_index(self.cols[i][-1])
                    if h is not None:
                        self.home[h].append(self.cols[i].pop())
                        changed = True
            for i in range(4):
                if self.free[i] and self.safe_home(self.free[i]):
                    h = self.home_index(self.free[i])
                    if h is not None:
                        self.home[h].append(self.free[i])
                        self.free[i] = None
                        changed = True
        self.update_left()
        if sum(len(h) for h in self.home) == 52 and not self.finished:
            self.finished = True
            self.da.queue_draw()
            GLib.idle_add(self.on_win)
        elif not self.finished and not self.any_moves():
            GLib.idle_add(self.on_lose)

    def any_moves(self):
        if any(c is None for c in self.free) or any(not c for c in self.cols):
            return True
        tops = [c[-1] for c in self.cols] + [f for f in self.free if f]
        for t in tops:
            if self.home_index(t) is not None:
                return True
            for c in self.cols:
                if c and self.stacks_on(t, c[-1]):
                    return True
        return False

    # ------------------------------------------------------------ moves
    def illegal(self):
        if self.msgs:
            message(self.win, "FreeCell", "That move is not allowed.", "info")

    def do_move(self, src, dst, force_single=False):
        """src/dst: ('col', i) | ('free', i) | ('home', i)."""
        sk, si = src
        dk, di = dst
        if sk == "free":
            card = self.free[si]
            cards = [card]
        else:
            col = self.cols[si]
            if not col:
                return False
            cards = None
        if dk == "free":
            if self.free[di] is not None:
                return False
            self.snapshot()
            self.free[di] = self.free[si] if sk == "free" else self.cols[si].pop()
            if sk == "free":
                self.free[si] = None
            return True
        if dk == "home":
            card = self.free[si] if sk == "free" else self.cols[si][-1]
            h = self.home_index(card)
            if h is None:
                return False
            self.snapshot()
            self.home[h].append(card)
            if sk == "free":
                self.free[si] = None
            else:
                self.cols[si].pop()
            return True
        # destination column
        dest = self.cols[di]
        if sk == "free":
            if dest and not self.stacks_on(self.free[si], dest[-1]):
                return False
            self.snapshot()
            dest.append(self.free[si])
            self.free[si] = None
            return True
        run = self.run_length(si)
        if dest:
            target = dest[-1]
            n = None
            for k in range(1, run + 1):
                if self.stacks_on(self.cols[si][-k], target):
                    n = k
                    break
            if n is None:
                return False
            if n > self.max_move(False):
                if self.msgs:
                    message(self.win, "FreeCell",
                            "That move requires moving %d cards.\nYou only have enough free space to move %d."
                            % (n, self.max_move(False)), "info")
                return None
        else:
            n = min(run, self.max_move(True))
            if n > 1 and not force_single:
                d = dialog(self.win, "freecell", "MOVECOL", closers=(201, 202))
                d.page.w[201].grab_focus()
                d.show_all()
                r = d.run()
                d.destroy()
                if r not in (201, 202):
                    return None
                if r == 202:
                    n = 1
            elif force_single:
                n = 1
        self.snapshot()
        moving = self.cols[si][-n:]
        del self.cols[si][-n:]
        dest.extend(moving)
        return True

    def after(self):
        self.sel = None
        self.moved = True
        if self.fate:
            GLib.idle_add(self.on_win if self.fate == "win" else self.on_lose)
            self.finished = self.fate == "win"
            self.fate = None
        else:
            self.auto_play()
        self.update_menu()
        self.da.queue_draw()

    # ------------------------------------------------------------ geometry
    def colx(self, i):
        w = self.da.get_allocated_width()
        g = max(1, (w - 8 * CW) // 9)
        return g + i * (CW + g)

    def col_dy(self, i):
        h = self.da.get_allocated_height()
        n = len(self.cols[i])
        if n <= 1:
            return DY
        return max(4, min(DY, (h - TAB_Y - CH) // (n - 1)))

    def hit(self, x, y):
        w = self.da.get_allocated_width()
        if 0 <= y < CH:
            if x < 4 * CW:
                return ("free", int(x // CW))
            if x >= w - 4 * CW:
                return ("home", int((x - (w - 4 * CW)) // CW))
            return None
        for i in range(8):
            cx = self.colx(i)
            if cx <= x < cx + CW and y >= TAB_Y:
                return ("col", i)
        return None

    # ------------------------------------------------------------ input
    def on_motion(self, w, ev):
        d = "left" if ev.x < self.da.get_allocated_width() / 2 else "right"
        if d != self.king_dir:
            self.king_dir = d
            self.da.queue_draw()
        return True

    def on_press(self, w, ev):
        if self.game is None or self.finished:
            return True
        h = self.hit(ev.x, ev.y)
        if ev.button == 3 and h and h[0] == "col" and self.cols[h[1]]:
            # hold the right button on a covered card to see all of it
            n = len(self.cols[h[1]])
            self.peek = (h[1], min(n - 1, int((ev.y - TAB_Y) // self.col_dy(h[1]))))
            self.da.queue_draw()
            return True
        if ev.button != 1:
            return True
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            if h and h[0] == "col" and self.cols[h[1]] and self.dbl_free:
                for i in range(4):
                    if self.free[i] is None:
                        self.sel = None
                        if self.do_move(h, ("free", i)):
                            self.after()
                        break
            return True
        if not h:
            self.sel = None
            self.da.queue_draw()
            return True
        if self.sel is None:
            if h[0] == "col" and self.cols[h[1]] or h[0] == "free" and self.free[h[1]] is not None:
                self.sel = h
            self.da.queue_draw()
            return True
        if h == self.sel:
            self.sel = None
            self.da.queue_draw()
            return True
        r = self.do_move(self.sel, h)
        if r:
            self.after()
        else:
            if r is False:
                self.illegal()
            self.sel = None
            self.da.queue_draw()
        return True

    def on_release(self, w, ev):
        if self.peek:
            self.peek = None
            self.da.queue_draw()
        return True

    def on_key(self, w, ev):
        name = Gdk.keyval_name(ev.keyval) or ""
        both = Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.CONTROL_MASK
        if name == "F10" and ev.state & both == both and self.game is not None and not self.finished:
            r = message(self.win, "User-Friendly User Interface", "Choose Abort to Win,\nRetry to Lose,\nor Ignore to Cancel.",
                        "question", ("Abort", "Retry", "Ignore"))
            self.fate = {"Abort": "win", "Retry": "lose"}.get(r)       # the next move settles it
            return True
        if name == "Escape" and self.sel:
            self.sel = None
            self.da.queue_draw()
            return True
        return False

    # ------------------------------------------------------------ drawing
    def slot(self, cr, x, y):
        cr.set_source_rgb(0, 0, 0)
        cr.rectangle(x, y, CW - 1, 1)
        cr.rectangle(x, y, 1, CH - 1)
        cr.fill()
        cr.set_source_rgb(0, 1, 0)
        cr.rectangle(x + 1, y + CH - 1, CW - 1, 1)
        cr.rectangle(x + CW - 1, y + 1, 1, CH - 1)
        cr.fill()

    def draw_king(self, cr, x, y):
        # 32x32 king between the cells: he looks towards the mouse, and smiles when you win
        for rgb, rects in (((0, 1, 0), ((x - 3, y - 3, 37, 1), (x - 3, y - 3, 1, 37))),
                           ((0, 0, 0), ((x - 2, y + 34, 37, 1), (x + 34, y - 2, 1, 37)))):
            cr.set_source_rgb(*rgb)
            for r in rects:
                cr.rectangle(*r)
            cr.fill()
        blit(cr, surface("freecell/king-%s.png" % self.king_dir), x, y)

    def draw(self, w, cr):
        W = w.get_allocated_width()
        cr.set_source_rgb(*GREEN)
        cr.paint()
        for i in range(4):
            x = i * CW
            self.slot(cr, x, 0)
            if self.free[i]:
                self.deck.paint_face(cr, *self.free[i], x, 0, invert=self.sel == ("free", i))
        for i in range(4):
            x = W - 4 * CW + i * CW
            self.slot(cr, x, 0)
            if self.home[i]:
                self.deck.paint_face(cr, *self.home[i][-1], x, 0)
        self.draw_king(cr, (W - 32) // 2, 21)
        if self.finished and not any(self.cols) and not any(self.free):
            side = 320 if Gdk.Screen.height() > 350 else 192
            blit(cr, surface("freecell/king-smile.png"), 10, TAB_Y + 10 - 12, zoom=side / 32)
        for i in range(8):
            dy = self.col_dy(i)
            for k, c in enumerate(self.cols[i]):
                last = k == len(self.cols[i]) - 1
                self.deck.paint_face(cr, *c, self.colx(i), TAB_Y + k * dy,
                                     invert=last and self.sel == ("col", i))
        if self.peek:
            i, k = self.peek
            self.deck.paint_face(cr, *self.cols[i][k], self.colx(i), TAB_Y + k * self.col_dy(i))
        return True

    # ------------------------------------------------------------ results
    def record(self, won):
        st = self.stats
        if won:
            st["won"] += 1
            self.session[0] += 1
            st["streak"] = st["streak"] + 1 if st["stype"] == 1 else 1
            st["stype"] = 1
            st["wstreak"] = max(st["wstreak"], st["streak"])
        else:
            st["lost"] += 1
            self.session[1] += 1
            st["streak"] = st["streak"] + 1 if st["stype"] == 2 else 1
            st["stype"] = 2
            st["lstreak"] = max(st["lstreak"], st["streak"])
        self.save()

    def play_again(self, dlg, check):
        d = dialog(self.win, "freecell", dlg, closers=(6, 7))
        d.page.check(check, dlg == "YOULOSE")
        d.show_all()
        r, same = d.run(), d.page.check(check)
        d.destroy()
        return r == 6, same

    def on_win(self):
        self.record(True)
        self.update_menu()
        yes, select = self.play_again("YOUWIN", 208)
        if yes:
            self.select_game() if select else self.new_random()
        return False

    def on_lose(self):
        if self.finished:
            return False
        self.finished = True
        self.record(False)
        self.update_menu()
        yes, same = self.play_again("YOULOSE", 205)
        if yes:
            self.restart() if same else self.new_random()
        return False

    def statistics(self):
        d = dialog(self.win, "freecell", "STATS")
        p = d.page

        def fill_in():
            st = self.stats
            tot, ses = st["won"] + st["lost"], sum(self.session)
            cur = ("%d %s%s" % (st["streak"], ("win", "loss")[st["stype"] - 1], "" if st["streak"] == 1 else
                                ("s", "es")[st["stype"] - 1])) if st["stype"] else "0"
            rows = {212: ("This session", "\t\t\t%d%%" % (100 * self.session[0] // ses if ses else 0),
                          (("won:", self.session[0]), ("lost:", self.session[1]))),
                    213: ("Total", "\t\t\t\t%d%%" % (100 * st["won"] // tot if tot else 0),
                          (("won:", st["won"]), ("lost:", st["lost"]))),
                    214: ("Streaks", "", (("wins:", st["wstreak"]), ("losses:", st["lstreak"]), ("current:", cur)))}
            for cid, (head, pct, lines) in rows.items():       # strings 319-321
                p.w[cid].set_text("\n".join([head + pct] + ["\t%s\t\t%s" % ln for ln in lines]))
        from gi.repository import Pango
        tabs = Pango.TabArray.new(8, True)                      # DrawText's default tab stop: 8 average characters, 40 px in Tahoma 8
        for k in range(8):
            tabs.set_tab(k, Pango.TabAlign.LEFT, 40 * (k + 1))
        for cid in (212, 213, 214):
            p.w[cid].set_line_wrap(False)
            p.w[cid].connect("draw", lambda w, cr: w.get_layout().set_tabs(tabs) and False)
        fill_in()

        def clear():
            if message(d, "FreeCell", "Are you sure you want to delete all statistics?", "question",
                       ("Yes", "No")) == "Yes":
                for k in self.stats:
                    self.stats[k] = 0
                self.session = [0, 0]
                self.save()
                fill_in()
        p.click(207, clear)
        d.show_all()
        d.run()
        d.destroy()

    def options(self):
        d = dialog(self.win, "freecell", 505)
        p = d.page
        for cid, v in ((209, self.msgs), (210, self.quick), (211, self.dbl_free)):
            p.check(cid, v)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.msgs, self.quick, self.dbl_free = p.check(209), p.check(210), p.check(211)
            self.save()
        d.destroy()

    def save(self):
        s = self.ini["freecell"]
        s["Messages"] = "1" if self.msgs else "0"
        s["QuickPlay"] = "1" if self.quick else "0"
        s["DblClick"] = "1" if self.dbl_free else "0"
        for k, v in self.stats.items():
            s[k] = str(v)
        try:
            save_ini("freecell", self.ini)
        except OSError:
            pass

    def quit(self, *_):
        if self.game is not None and not self.finished and self.moved:
            self.record(False)
        self.save()
        Gtk.main_quit()


def main(argv=None):
    app = FreeCell()
    if len(argv or []) > 1 and argv[1].lstrip("-").isdigit():
        app.start_game(int(argv[1]) if argv[1] in ("-1", "-2") else int(argv[1].lstrip("-")))
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
