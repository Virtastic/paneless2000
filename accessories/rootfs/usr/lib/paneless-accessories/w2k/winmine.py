"""Minesweeper - a pixel-faithful replica of Windows 2000 winmine.exe (GTK3).

Geometry follows winmine: 16x16 squares, grid at (12, 55), 13x23 LED digits,
26x26 face button, light-grey (#C0C0C0) client drawn by the game itself.
"""
import random
import sys
import time

from .common import (Gtk, Gdk, GLib, MenuBuilder, about, help_topics, load_ini, save_ini,
                     app_window, message)
import paneless_a11y as a11y
from .filetools import remember_place, restore_place
from .res import surface, blit, dialog

ICON = "gnome-mines"   # Win2K theme maps org.gnome.Mines / gnome-mines / sgt-mines to winmine.exe 100

GREY = (0xC0 / 255,) * 3
DARK = (0x80 / 255,) * 3
WHITE = (1.0, 1.0, 1.0)
BLACK = (0.0, 0.0, 0.0)
RED = (1.0, 0.0, 0.0)
LEDON = (1.0, 0.0, 0.0)
LEDOFF = (0x80 / 255, 0.0, 0.0)
YELLOW = (1.0, 1.0, 0.0)
NUMCOL = [None, (0, 0, 1), (0, 0.5, 0), (1, 0, 0), (0, 0, 0.5), (0.5, 0, 0), (0, 0.5, 0.5), (0, 0, 0), (0.5, 0.5, 0.5)]

LEVELS = {0: (8, 8, 10),   # Win2K beginner is 8x8 (XP made it 9x9)
          1: (16, 16, 40), 2: (16, 30, 99)}   # rows, cols, mines
LEVEL_NAMES = ["Beginner", "Intermediate", "Expert"]

# 16x16 glyphs: '#'=colour A, 'w'=white, '.'=transparent
NUMBERS = {
    1: ["", "", "", "", "      ##", "     ###", "    ####", "   #####", "     ###", "     ###", "     ###",
        "     ###", "   #######", "   #######"],
    2: ["", "", "", "", "   ########", "  ##########", "  ###    ###", "        ####", "      #####",
        "    #####", "   ####", "  ####", "  ##########", "  ##########"],
    3: ["", "", "", "", "  #########", "  ##########", "         ###", "    #######", "    #######",
        "         ###", "         ###", "         ###", "  ##########", "  #########"],
    4: ["", "", "", "", "    ###  ###", "    ###  ###", "   ###   ###", "   ###   ###", "  ###    ###",
        "  ###########", "  ###########", "         ###", "         ###", "         ###"],
    5: ["", "", "", "", "  ##########", "  ##########", "  ###", "  #########", "  ##########",
        "         ###", "         ###", "         ###", "  ##########", "  #########"],
    6: ["", "", "", "", "   #########", "  ##########", "  ###", "  #########", "  ##########",
        "  ###    ###", "  ###    ###", "  ###    ###", "  ##########", "   ########"],
    7: ["", "", "", "", "  ##########", "  ##########", "         ###", "        ###", "        ###",
        "       ###", "       ###", "      ###", "      ###", "      ###"],
    8: ["", "", "", "", "   ########", "  ##########", "  ###    ###", "   ########", "   ########",
        "  ###    ###", "  ###    ###", "  ###    ###", "  ##########", "   ########"],
}
MINE = ["", "", "        #", "        #", "    # ##### #", "     #######", "    ##ww#####", "    ##ww#####",
        "  #############", "    #########", "    #########", "     #######", "    # ##### #", "        #",
        "        #"]
FLAG = ["", "", "", "       ##", "     ###", "    ####", "     ###", "       ##", "        #", "        #",
        "      ####", "    ########", "    ########"]
FLAG_RED_ROWS = range(3, 8)
QUESTION = ["", "", "", "     ####", "    ##  ##", "    ##  ##", "        ##", "       ##", "      ##",
            "      ##", "", "      ##", "      ##"]
CROSS = [(3, 3), (4, 4), (5, 5), (6, 6), (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
         (4, 3), (5, 4), (6, 5), (7, 6), (8, 7), (9, 8), (10, 9), (11, 10), (12, 11), (13, 12),
         (12, 3), (11, 4), (10, 5), (9, 6), (8, 7), (7, 8), (6, 9), (5, 10), (4, 11), (3, 12),
         (13, 3), (12, 4), (11, 5), (10, 6), (9, 7), (8, 8), (7, 9), (6, 10), (5, 11), (4, 12)]

# 13x23 seven-segment LED
SEG = {
    "a": [(r, c) for r, (c0, c1) in ((1, (2, 10)), (2, (3, 9)), (3, (4, 8))) for c in range(c0, c1 + 1)],
    "d": [(r, c) for r, (c0, c1) in ((21, (2, 10)), (20, (3, 9)), (19, (4, 8))) for c in range(c0, c1 + 1)],
    "g": [(r, c) for r, (c0, c1) in ((10, (3, 9)), (11, (2, 10)), (12, (3, 9))) for c in range(c0, c1 + 1)],
    "f": [(r, c) for c, (r0, r1) in ((1, (2, 10)), (2, (3, 9)), (3, (4, 8))) for r in range(r0, r1 + 1)],
    "b": [(r, c) for c, (r0, r1) in ((11, (2, 10)), (10, (3, 9)), (9, (4, 8))) for r in range(r0, r1 + 1)],
    "e": [(r, c) for c, (r0, r1) in ((1, (12, 20)), (2, (13, 19)), (3, (14, 18))) for r in range(r0, r1 + 1)],
    "c": [(r, c) for c, (r0, r1) in ((11, (12, 20)), (10, (13, 19)), (9, (14, 18))) for r in range(r0, r1 + 1)],
}
DIGIT_SEGS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
              "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", " ": ""}

HIDDEN, REVEALED, FLAGGED, QUESTIONED = 0, 1, 2, 3
FACE_SMILE, FACE_OH, FACE_DEAD, FACE_COOL = range(4)


def px(cr, x, y, c):
    cr.set_source_rgb(*c)
    cr.rectangle(x, y, 1, 1)
    cr.fill()


def rect(cr, x, y, w, h, c):
    cr.set_source_rgb(*c)
    cr.rectangle(x, y, w, h)
    cr.fill()


def glyph(cr, x, y, rows, color, white=WHITE):
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch == "#":
                cr.rectangle(x + c, y + r, 1, 1)
    cr.set_source_rgb(*color)
    cr.fill()
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch == "w":
                cr.rectangle(x + c, y + r, 1, 1)
    cr.set_source_rgb(*white)
    cr.fill()


def border(cr, x, y, w, h, n, tl, br):
    """n-pixel bevel inside (x, y, w, h), winmine style (diagonal corners)."""
    for i in range(n):
        rect(cr, x + i, y + i, w - 2 * i - 1, 1, tl)          # top
        rect(cr, x + i, y + i, 1, h - 2 * i - 1, tl)          # left
        rect(cr, x + i + 1, y + h - 1 - i, w - 2 * i - 1, 1, br)  # bottom
        rect(cr, x + w - 1 - i, y + i + 1, 1, h - 2 * i - 1, br)  # right


class Minesweeper:
    def __init__(self):
        self.ini = load_ini("winmine")
        self.xyzzy, self.pixel = 0, None
        s = self.ini["winmine"]
        self.level = int(s.get("Difficulty", "0"))
        self.rows = int(s.get("Height", "8"))
        self.cols = int(s.get("Width", "8"))
        self.nmines = int(s.get("Mines", "10"))
        self.marks = s.get("Mark", "1") == "1"
        self.color = s.get("Color", "1") == "1"
        self.sound = s.get("Sound", "0") == "1"
        self.best = [(int(s.get("Time%d" % (i + 1), "999")), s.get("Name%d" % (i + 1), "Anonymous"))
                     for i in range(3)]
        if self.level in LEVELS:
            self.rows, self.cols, self.nmines = LEVELS[self.level]

        self.win = app_window("Minesweeper", ICON)
        self.win.connect("destroy", self.quit)
        self.win.connect("key-press-event", self.on_key)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(box)
        mb = MenuBuilder(self.win)
        self.mb = mb
        bar = mb.build([
            ("_Game", [("_New", "F2", self.new_game), "-",
                       ("radio", "lvl", "_Beginner", None, lambda: self.set_level(0), self.level == 0),
                       ("radio", "lvl", "_Intermediate", None, lambda: self.set_level(1), self.level == 1),
                       ("radio", "lvl", "_Expert", None, lambda: self.set_level(2), self.level == 2),
                       ("radio", "lvl", "_Custom...", None, self.custom, self.level == 3), "-",
                       ("check", "_Marks (?)", None, self.set_marks, self.marks),
                       ("check", "Co_lor", None, self.set_color, self.color),
                       ("check", "_Sound", None, self.set_sound, self.sound), "-",
                       ("Best _Times...", None, self.best_times), "-",
                       ("E_xit", None, lambda: (remember_place(self.win, s), self.win.destroy()))]),
            ("_Help", [("_Contents", "F1", lambda: help_topics(self.win, "winmine")),
                       ("_Search for Help on...", None, lambda: help_topics(self.win, "winmine", "Minesweeper")),
                       ("Using _Help", None, lambda: help_topics(self.win, "start")), "-",
                       ("_About Minesweeper...", None, lambda: about(self.win, "Minesweeper", ICON,
                                                                      "by Robert Donner and Curt Johnson"))]),
        ])
        # the Custom radio must re-open the dialog even when already selected
        mb.items["Custom..."].connect("button-release-event", lambda *a: (self.custom(), True)[1]
                                      if mb.items["Custom..."].get_active() else False)
        box.pack_start(bar, False, False, 0)
        self.da = Gtk.DrawingArea()
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                           Gdk.EventMask.POINTER_MOTION_MASK)
        self.da.connect("draw", self.draw)
        self.da.connect("button-press-event", self.on_press)
        self.da.connect("button-release-event", self.on_release)
        self.da.connect("motion-notify-event", self.on_motion)
        box.pack_start(self.da, True, True, 0)
        a11y.items(self.da, self.names, self.pressed_by_reader, "panel", "Minesweeper")
        self.timer_id = None
        self.new_game()
        restore_place(self.win, s, self.W, self.H)              # winmine.exe keeps Xpos and Ypos
        self.win.show_all()
        self.win.connect("delete-event", lambda *_: remember_place(self.win, s))

    # ------------------------------------------------------------ geometry
    @property
    def W(self):
        return self.cols * 16 + 20

    @property
    def H(self):
        return self.rows * 16 + 63

    def face_rect(self):
        return ((self.W - 24) // 2, 16, 24, 24)

    def cell_at(self, x, y):
        c = int((x - 12) // 16)
        r = int((y - 55) // 16)
        if x >= 12 and y >= 55 and 0 <= r < self.rows and 0 <= c < self.cols:
            return r, c
        return None

    def names(self):
        """For screen readers: what the player can see, never where a mine lies"""
        def cell(r, c):
            s = self.state[r][c]
            if s == REVEALED:
                n = self.count(r, c)
                return str(n) if n else "empty"
            if self.over and self.mine[r][c] and s != FLAGGED:
                return "mine"
            return {HIDDEN: "covered", FLAGGED: "flag", QUESTIONED: "question mark"}[s]
        out = [a11y.item("mines", "label", "Mines left: %d" % (self.nmines - self.flags), 16, 15, 41, 25),
               a11y.item("time", "label", "Time: %d" % self.seconds, self.W - 54, 15, 41, 25),
               a11y.item("face", "push button", "New Game" + (", won" if self.won else ", lost" if self.over else ""), *self.face_rect(), "p")]
        return out + [a11y.item("%d,%d" % (r, c), "push button", "Row %d, column %d: %s" % (r + 1, c + 1, cell(r, c)), 12 + 16 * c, 55 + 16 * r, 16, 16, "p" + ("d" if self.over else ""))
                      for r in range(self.rows) for c in range(self.cols)]

    def pressed_by_reader(self, key):
        if key == "face":
            self.new_game()
        elif "," in key and not self.over:
            self.reveal(*map(int, key.split(",")))
        self.da.queue_draw()

    # ------------------------------------------------------------ game state
    def new_game(self):
        if self.timer_id:
            GLib.source_remove(self.timer_id)
            self.timer_id = None
        self.state = [[HIDDEN] * self.cols for _ in range(self.rows)]
        self.mine = [[False] * self.cols for _ in range(self.rows)]
        cells = random.sample(range(self.rows * self.cols), self.nmines)
        for i in cells:
            self.mine[i // self.cols][i % self.cols] = True
        self.started = False
        self.over = False
        self.won = False
        self.exploded = None
        self.seconds = 0
        self.flags = 0
        self.face = FACE_SMILE
        self.face_down = False
        self.left = self.right = self.middle = False
        self.pressed = set()
        self.da.set_size_request(self.W, self.H)
        self.win.resize(1, 1)
        self.da.queue_draw()

    def set_level(self, lvl):
        self.level = lvl
        self.rows, self.cols, self.nmines = LEVELS[lvl]
        self.new_game()

    def neighbours(self, r, c):
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if (dr or dc) and 0 <= r + dr < self.rows and 0 <= c + dc < self.cols:
                    yield r + dr, c + dc

    def count(self, r, c):
        return sum(self.mine[a][b] for a, b in self.neighbours(r, c))

    def start_timer(self):
        self.started = True
        self.seconds = 1
        self.tick_sound()
        self.timer_id = GLib.timeout_add(1000, self.tick)

    def tick(self):
        if self.over or not self.started:
            return False
        if self.seconds < 999:
            self.seconds += 1
            self.tick_sound()
        self.da.queue_draw()
        return True

    def tick_sound(self):
        if self.sound:
            self.play("clock-tick", "Tick")

    def play(self, event_id, desc):
        try:
            gi_play = getattr(self, "_canberra", None)
            if gi_play is None:
                import subprocess
                self._canberra = lambda e: subprocess.Popen(
                    ["canberra-gtk-play", "-i", e], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._canberra(event_id)
        except OSError:
            pass

    def reveal(self, r, c):
        if self.state[r][c] != HIDDEN and self.state[r][c] != QUESTIONED:
            return
        if not self.started:
            if self.mine[r][c]:
                # winmine moves the mine to the first free square, scanning from the top-left
                self.mine[r][c] = False
                for i in range(self.rows * self.cols):
                    a, b = divmod(i, self.cols)
                    if not self.mine[a][b] and (a, b) != (r, c):
                        self.mine[a][b] = True
                        break
            self.start_timer()
        if self.mine[r][c]:
            self.lose(r, c)
            return
        stack = [(r, c)]
        while stack:
            a, b = stack.pop()
            if self.state[a][b] in (REVEALED, FLAGGED):
                continue
            self.state[a][b] = REVEALED
            if self.count(a, b) == 0:
                for n in self.neighbours(a, b):
                    if self.state[n[0]][n[1]] in (HIDDEN, QUESTIONED):
                        stack.append(n)
        self.check_win()

    def chord(self, r, c):
        if self.state[r][c] != REVEALED:
            return
        n = self.count(r, c)
        f = sum(self.state[a][b] == FLAGGED for a, b in self.neighbours(r, c))
        if n != f:
            return
        for a, b in self.neighbours(r, c):
            if self.state[a][b] in (HIDDEN, QUESTIONED):
                if self.mine[a][b]:
                    self.lose(a, b)
                    return
                self.reveal(a, b)
                if self.over:
                    return

    def lose(self, r, c):
        self.over = True
        self.exploded = (r, c)
        self.face = FACE_DEAD
        if self.sound:
            self.play("dialog-error", "Explode")

    def check_win(self):
        hidden = sum(self.state[r][c] != REVEALED for r in range(self.rows) for c in range(self.cols))
        if hidden != self.nmines or self.over:
            return
        self.over = True
        self.won = True
        self.face = FACE_COOL
        for r in range(self.rows):
            for c in range(self.cols):
                if self.mine[r][c]:
                    self.state[r][c] = FLAGGED
        self.flags = self.nmines
        self.da.queue_draw()
        if self.sound:
            self.play("complete", "Win")
        if self.level in LEVELS and self.seconds < self.best[self.level][0]:
            GLib.idle_add(self.ask_name)

    def toggle_mark(self, r, c):
        s = self.state[r][c]
        if s == REVEALED:
            return
        if s == HIDDEN:
            self.state[r][c] = FLAGGED
            self.flags += 1
        elif s == FLAGGED:
            self.flags -= 1
            self.state[r][c] = QUESTIONED if self.marks else HIDDEN
        else:
            self.state[r][c] = HIDDEN

    # ------------------------------------------------------------ input
    def pressed_cells(self, x, y):
        cell = self.cell_at(x, y)
        if not cell:
            return set()
        r, c = cell
        out = set()
        chording = self.middle or (self.left and self.right)
        targets = [cell] + (list(self.neighbours(r, c)) if chording else [])
        for a, b in targets:
            if self.state[a][b] in (HIDDEN, QUESTIONED):
                out.add((a, b))
        return out

    def in_face(self, x, y):
        fx, fy, fw, fh = self.face_rect()
        return fx <= x < fx + fw and fy <= y < fy + fh

    def on_press(self, w, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        x, y = ev.x, ev.y
        if ev.button == 1 and self.in_face(x, y):
            self.face_down = True
            self.face_tracking = True
            self.da.queue_draw()
            return True
        self.face_tracking = False
        if self.over:
            return True
        if ev.button == 1:
            self.left = True
        elif ev.button == 3:
            self.right = True
            if not self.left:
                cell = self.cell_at(x, y)
                if cell:
                    self.toggle_mark(*cell)
                self.da.queue_draw()
                return True
        elif ev.button == 2:
            self.middle = True
        if self.left or self.middle:
            self.face = FACE_OH
            self.pressed = self.pressed_cells(x, y)
        self.da.queue_draw()
        return True

    def on_motion(self, w, ev):
        if self.xyzzy > 5 or self.xyzzy == 5 and ev.state & Gdk.ModifierType.CONTROL_MASK:
            self.cheat(self.cell_at(ev.x, ev.y))
        if getattr(self, "face_tracking", False):
            d = self.in_face(ev.x, ev.y)
            if d != self.face_down:
                self.face_down = d
                self.da.queue_draw()
            return True
        if (self.left or self.middle) and not self.over:
            p = self.pressed_cells(ev.x, ev.y)
            if p != self.pressed:
                self.pressed = p
                self.da.queue_draw()
        return True

    def on_release(self, w, ev):
        if getattr(self, "face_tracking", False):
            if ev.button == 1:
                self.face_tracking = False
                if self.face_down:
                    self.face_down = False
                    self.new_game()
                self.da.queue_draw()
            return True
        if self.over:
            self.left = self.right = self.middle = False
            return True
        cell = self.cell_at(ev.x, ev.y)
        chording = self.middle or (self.left and self.right)
        if ev.button == 1:
            if cell and not chording:
                if self.state[cell[0]][cell[1]] in (HIDDEN, QUESTIONED):
                    self.reveal(*cell)
            elif cell and chording:
                self.chord(*cell)
            self.left = False
            if chording:
                self.right = False   # winmine eats the other button of a chord
        elif ev.button == 3:
            if cell and chording:
                self.chord(*cell)
                self.left = False
            self.right = False
        elif ev.button == 2:
            if cell:
                self.chord(*cell)
            self.middle = False
        self.pressed = set()
        if not self.over:
            self.face = FACE_SMILE
        self.da.queue_draw()
        return True

    def on_key(self, w, ev):
        # x y z z y, then Shift: the pixel in the top left corner of the screen is white over a safe square and black over
        # a mine. Without Shift only while Ctrl is held down.
        k = (Gdk.keyval_name(ev.keyval) or "").lower()
        if k in ("shift_l", "shift_r"):
            if self.xyzzy >= 5:
                self.xyzzy ^= 20
                if self.xyzzy == 5:
                    self.cheat(None)
        elif self.xyzzy < 5:
            self.xyzzy = self.xyzzy + 1 if k == "xyzzy"[self.xyzzy] else int(k == "x")
        return False

    def cheat(self, cell):
        if cell is None:
            if self.pixel:
                self.pixel.hide()
            return
        if self.pixel is None:
            self.pixel = Gtk.Window(type=Gtk.WindowType.POPUP)
            self.pixel.set_default_size(1, 1)
            self.pixel.set_app_paintable(True)
            self.pixel.move(0, 0)
            self.pixel.connect("draw", lambda _w, cr: rect(cr, 0, 0, 1, 1, BLACK if self.pixel.mine else WHITE) or True)
        self.pixel.mine = self.mine[cell[0]][cell[1]]
        self.pixel.show()
        self.pixel.queue_draw()

    # ------------------------------------------------------------ drawing
    def col(self, c):
        if self.color:
            return c
        if c in (WHITE, BLACK, GREY, DARK):
            return c
        if c == LEDON:
            return WHITE
        if c == LEDOFF:
            return BLACK
        return BLACK

    def draw(self, w, cr):
        W, H = self.W, self.H
        rect(cr, 0, 0, W, H, GREY)
        # outer raised client edge: 3px white on top/left only (winmine)
        rect(cr, 0, 0, W, 3, WHITE)
        rect(cr, 0, 0, 3, H, WHITE)
        # status panel: 2px sunken
        border(cr, 9, 9, W - 15, 38, 2, DARK, WHITE)
        # board: 3px sunken
        border(cr, 9, 52, W - 15, H - 57, 3, DARK, WHITE)
        # LEDs
        mines_left = self.nmines - self.flags
        self.draw_led(cr, 16, 15, mines_left)
        self.draw_led(cr, W - 54, 15, self.seconds)
        self.draw_face(cr)
        # squares
        for r in range(self.rows):
            for c in range(self.cols):
                self.draw_cell(cr, 12 + c * 16, 55 + r * 16, r, c)
        return True

    def bits(self, name):
        """winmine.exe's bitmap strips: 410-430, or the black-and-white 411-431 when Color is off."""
        return surface("winmine/%s%s.png" % (name, "" if self.color else "-bw"))

    def draw_led(self, cr, x, y, n):
        # 1px sunken border around the three digits
        rect(cr, x, y, 41, 1, DARK)
        rect(cr, x, y, 1, 25, DARK)
        rect(cr, x + 1, y + 24, 40, 1, WHITE)
        rect(cr, x + 40, y + 1, 1, 24, WHITE)
        if n < 0:
            s = "-" + ("%02d" % min(-n, 99))
        else:
            s = "%03d" % min(n, 999)
        strip = self.bits("led")
        if strip:
            for i, ch in enumerate(s):
                blit(cr, strip, x + 1 + i * 13, y + 1, 0, 23 * (0 if ch == "-" else 11 - int(ch)), 13, 23)
            return
        for i, ch in enumerate(s):
            dx = x + 1 + i * 13
            rect(cr, dx, y + 1, 13, 23, BLACK)
            on = set(DIGIT_SEGS[ch])
            for seg, pts in SEG.items():
                lit = seg in on
                cr.set_source_rgb(*self.col(LEDON if lit else LEDOFF))
                for (r, c) in pts:
                    # unlit segments are a 50% checker of #800000 on black (measured from winmine.exe)
                    if lit or (r + c) % 2 == 1:
                        cr.rectangle(dx + c, y + 1 + r, 1, 1)
                cr.fill()

    def draw_face(self, cr):
        fx, fy, fw, fh = self.face_rect()
        # 1px dark frame, then a 2px raised (or 1px sunken when pressed) button
        border(cr, fx - 1, fy - 1, fw + 2, fh + 2, 1, DARK, DARK)
        rect(cr, fx, fy, fw, fh, GREY)
        down = self.face_down
        strip = self.bits("faces")
        if strip:
            k = 0 if down else {FACE_COOL: 1, FACE_DEAD: 2, FACE_OH: 3, FACE_SMILE: 4}[self.face]
            blit(cr, strip, fx, fy, 0, 24 * k, 24, 24)
            return
        if down:
            border(cr, fx, fy, fw, fh, 1, DARK, GREY)
        else:
            border(cr, fx, fy, fw, fh, 2, WHITE, DARK)
        ox = fx + 3 + (1 if down else 0)
        oy = fy + 3 + (1 if down else 0)
        face = FACE_SMILE if down else self.face
        # 17x17 yellow disc with black outline
        r2 = 8.5 ** 2
        for yy in range(17):
            for xx in range(17):
                d = (xx - 8) ** 2 + (yy - 8) ** 2
                if d <= 8.6 ** 2:
                    inside = d <= 7.6 ** 2
                    px(cr, ox + xx, oy + yy, self.col(YELLOW) if inside else BLACK)
        del r2
        B = BLACK
        dots = []
        if face == FACE_DEAD:
            dots += [(4, 4), (6, 4), (5, 5), (4, 6), (6, 6), (10, 4), (12, 4), (11, 5), (10, 6), (12, 6)]
            dots += [(5, 12), (6, 11), (7, 11), (8, 11), (9, 11), (10, 11), (11, 12), (4, 13), (12, 13)]
        else:
            if face == FACE_COOL:
                dots += [(x, 5) for x in range(3, 14)]
                dots += [(x, 6) for x in (4, 5, 6, 7, 9, 10, 11, 12)]
                dots += [(5, 7), (6, 7), (10, 7), (11, 7), (2, 6), (14, 6)]
            else:
                dots += [(5, 5), (6, 5), (5, 6), (6, 6), (10, 5), (11, 5), (10, 6), (11, 6)]
            if face == FACE_OH:
                dots += [(7, 10), (8, 10), (9, 10), (6, 11), (10, 11), (6, 12), (10, 12), (7, 13), (8, 13), (9, 13)]
            else:
                dots += [(4, 10), (5, 11), (6, 12), (7, 12), (8, 12), (9, 12), (10, 12), (11, 11), (12, 10)]
        for (xx, yy) in dots:
            px(cr, ox + xx, oy + yy, B)

    def draw_cell(self, cr, x, y, r, c):
        s = self.state[r][c]
        pressed = (r, c) in self.pressed
        strip = self.bits("tiles")
        if strip:
            # order in the bitmap: hidden, flag, ?, blown-up mine, wrong flag, mine, pressed ?, 8 .. 1, empty
            if s == REVEALED:
                k = 15 - self.count(r, c)
                if self.mine[r][c]:
                    k = 3 if self.exploded == (r, c) else 5
            elif self.over and s == FLAGGED and not self.mine[r][c]:
                k = 4
            elif self.over and not self.won and self.mine[r][c] and s != FLAGGED:
                k = 3 if self.exploded == (r, c) else 5
            elif s == QUESTIONED:
                k = 6 if pressed else 2
            elif s == FLAGGED:
                k = 1
            else:
                k = 15 if pressed else 0
            blit(cr, strip, x, y, 0, 16 * k, 16, 16)
            return
        if s == REVEALED or pressed or (self.over and not self.won and self.mine[r][c] and s != FLAGGED) \
                or (self.over and s == FLAGGED and not self.mine[r][c]):
            # sunken square: 1px dark line on top and left
            bg = RED if self.exploded == (r, c) else GREY
            rect(cr, x, y, 16, 16, self.col(bg) if bg != RED else (RED if self.color else GREY))
            rect(cr, x, y, 16, 1, DARK)
            rect(cr, x, y, 1, 16, DARK)
            if s == REVEALED:
                n = self.count(r, c)
                if n:
                    # glyphs are stored from row 4/col 2; winmine draws them one pixel lower-right
                    glyph(cr, x + 1, y - 1, NUMBERS[n], self.col(NUMCOL[n]))
            elif self.over and self.mine[r][c]:
                glyph(cr, x, y, MINE, BLACK)
            elif self.over and s == FLAGGED:
                glyph(cr, x, y, MINE, BLACK)
                cr.set_source_rgb(*self.col(RED))
                for (cx, cy) in CROSS:
                    cr.rectangle(x + cx, y + cy, 1, 1)
                cr.fill()
            return
        rect(cr, x, y, 16, 16, GREY)
        border(cr, x, y, 16, 16, 2, WHITE, DARK)
        if s == FLAGGED:
            red = [line if i in FLAG_RED_ROWS else "" for i, line in enumerate(FLAG)]
            blk = ["" if i in FLAG_RED_ROWS else line for i, line in enumerate(FLAG)]
            glyph(cr, x, y, red, self.col(RED))
            glyph(cr, x, y, blk, BLACK)
        elif s == QUESTIONED:
            glyph(cr, x, y, QUESTION, BLACK)

    # ------------------------------------------------------------ dialogs
    def custom(self):
        d = dialog(self.win, "winmine", 80)
        ents = [d.page.w[k] for k in (141, 142, 143)]
        for e, v in zip(ents, (self.rows, self.cols, self.nmines)):
            e.set_text(str(v))
        ents[0].grab_focus()
        d.show_all()
        r = d.run()
        if r == Gtk.ResponseType.OK:
            def num(e, lo, hi, dflt):
                try:
                    return max(lo, min(hi, int(e.get_text())))
                except ValueError:
                    return dflt
            rows = num(ents[0], 8, 24, self.rows)
            cols = num(ents[1], 8, 30, self.cols)
            mines = num(ents[2], 10, (rows - 1) * (cols - 1), self.nmines)
            self.rows, self.cols, self.nmines = rows, cols, mines
            self.level = 3
            self.new_game()
        else:
            if self.level in LEVELS:
                self.mb.items[LEVEL_NAMES[self.level]].set_active(True)
        d.destroy()

    def best_times(self):
        d = dialog(self.win, "winmine", 700)
        p = d.page

        def fill_in():
            for i, (t, n) in enumerate(self.best):
                p.text(701 + 2 * i, "%d seconds" % t)
                p.text(702 + 2 * i, n)

        def do_reset():
            self.best = [(999, "Anonymous")] * 3
            fill_in()
            self.save()
        fill_in()
        p.click(707, do_reset)
        d.show_all()
        d.run()
        d.destroy()

    def ask_name(self):
        lvl = LEVEL_NAMES[self.level].lower()
        d = dialog(self.win, "winmine", 600, closers=(100,))
        d.set_decorated(False)                      # the original has a dialog frame but no caption
        d.page.text(601, "You have the fastest time\nfor %s level.\nPlease enter your name." % lvl)
        e = d.page.w[602]
        e.set_text(self.best[self.level][1])
        e.connect("activate", lambda *_: d.response(100))
        e.select_region(0, -1)
        e.grab_focus()
        d.show_all()
        d.run()
        name = e.get_text().strip()[:32] or "Anonymous"
        d.destroy()
        self.best[self.level] = (self.seconds, name)
        self.save()
        self.best_times()
        return False

    # ------------------------------------------------------------ settings
    def set_marks(self, on):
        self.marks = on
        if not on:
            for r in range(self.rows):
                for c in range(self.cols):
                    if self.state[r][c] == QUESTIONED:
                        self.state[r][c] = HIDDEN
        self.da.queue_draw()

    def set_color(self, on):
        self.color = on
        self.da.queue_draw()

    def set_sound(self, on):
        self.sound = on

    def save(self):
        s = self.ini["winmine"]
        s["Difficulty"] = str(self.level)
        s["Height"] = str(self.rows)
        s["Width"] = str(self.cols)
        s["Mines"] = str(self.nmines)
        s["Mark"] = "1" if self.marks else "0"
        s["Color"] = "1" if self.color else "0"
        s["Sound"] = "1" if self.sound else "0"
        for i, (t, n) in enumerate(self.best):
            s["Time%d" % (i + 1)] = str(t)
            s["Name%d" % (i + 1)] = n
        try:
            save_ini("winmine", self.ini)
        except OSError:
            pass

    def quit(self, *_):
        self.save()
        Gtk.main_quit()


def main(argv=None):
    Minesweeper()
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
