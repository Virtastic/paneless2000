# PANELESS Explorer - where the icons stand in Large Icons and Small Icons view: what comctl32's list view does with and without
# Auto Arrange.  Without it an icon stays where it is put down; with it the icons stand in rows, and dragging changes their order.
# As long as nobody has moved an icon the rows follow the width of the window.
import os, re, time
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, Gio, GLib

ROWS = ('icons', 'smallicons')           # the views with places; Thumbnails always stands in rows


class Places:
    def places_init(self):
        self.auto = False                # Auto Arrange
        self.placed = {}                 # view: {address of the item: (x, y)}
        self.order = None                # Auto Arrange with an order of the user's own: [address]
        self._arrive = None              # dropped, pasted or new items that are on their way, and where they go

    # ---- what is kept for each folder
    def places_restore(self, st):
        self.places_init()
        self.auto = st.get('auto') is True
        if not self.auto and isinstance(st.get('pos'), dict):
            for mode, pos in st['pos'].items():
                if mode in ROWS and isinstance(pos, dict):
                    self.placed[mode] = {u: (int(p[0]), int(p[1])) for u, p in pos.items()
                                         if isinstance(p, list) and len(p) == 2 and all(isinstance(v, (int, float)) for v in p)}
        if self.auto and isinstance(st.get('order'), list):
            self.order = [u for u in st['order'] if isinstance(u, str)]

    def places_state(self):
        return {'auto': True if self.auto else None, 'order': self.order if self.auto and self.order else None,
                'pos': {m: {u: list(p) for u, p in pos.items()} for m, pos in self.placed.items() if pos} or None}

    def places_loaded(self):
        """the folder has been read: forget the places of files that are gone"""
        now = {it.uri for it in self.items}
        self.placed = {m: {u: p for u, p in pos.items() if u in now} for m, pos in self.placed.items()}
        if self.order:
            self.order = [u for u in self.order if u in now] or None
        if self.loose() and not self.sel and self.rects and self.focus >= 0:      # the keyboard starts at the first icon
            self.focus = self.anchor = min(range(len(self.rects)), key=lambda i: (self.rects[i][1], self.rects[i][0]))
            self.queue_draw()

    def places_renamed(self, old, new):
        for pos in self.placed.values():
            if old in pos:
                pos[new] = pos.pop(old)
        if self.order:
            self.order = [new if u == old else u for u in self.order]

    # ---- layout
    def loose(self):
        """the items do not simply stand in rows in the order of the list"""
        return self.mode in ROWS and bool(self.order if self.auto else self.mode in self.placed)

    def place(self, rects, cw, ch, cols):
        """rects: the plain rows.  Returns where the items really stand."""
        if self.mode not in ROWS or not rects:
            return rects
        if self.auto:
            if not self.order:
                return rects
            rank = {u: k for k, u in enumerate(self.order)}
            turn = sorted(range(len(rects)), key=lambda i: (rank.get(self.items[i].uri, len(rank)), i))
            out = list(rects)
            for slot, i in enumerate(turn):
                out[i] = rects[slot]
            return out
        pos = self.placed.get(self.mode)
        if self._arrive and time.monotonic() > self._arrive['until']:
            self._arrive = None
        if self._arrive:
            snap = self._arrive['snap'] if pos is None else pos
            for it in self.items:
                if it.uri not in snap:
                    p = self._arrival(it)
                    if p:
                        if pos is None:                 # the first one is here: from now on everything stays where it is
                            pos = self.placed[self.mode] = snap
                        pos[it.uri] = p
        if pos is None:
            return rects
        taken = set()
        for x, y in pos.values():
            for r in range((y - rects[0][1]) // ch, (y - rects[0][1] + ch - 1) // ch + 1):
                for c in range((x - 2) // cw, (x - 2 + cw - 1) // cw + 1):
                    taken.add((r, c))
        out, slot = [], 0
        for it in self.items:
            if it.uri not in pos:                       # a new one goes to the first empty place
                while divmod(slot, cols) in taken:
                    slot += 1
                r, c = divmod(slot, cols)
                slot += 1
                pos[it.uri] = (2 + c * cw, rects[0][1] + r * ch)
            x, y = pos[it.uri]
            out.append((x, y, cw, ch))
        return out

    # ---- commands
    def _here(self):
        return {it.uri: (int(r[0]), int(r[1])) for it, r in zip(self.items, self.rects)}

    def _by_place(self):
        ch = max(1, self.rects[0][3]) if self.rects else 1
        return [self.items[i].uri for i in sorted(range(len(self.rects)), key=lambda i: (
            (self.rects[i][1] + ch // 2) // ch, self.rects[i][0], i))]

    def set_auto(self, on):
        if on == self.auto:
            return
        if on:
            self.order = self._by_place() if self.loose() else None
            self.placed = {}
        elif self.loose():
            self.placed = {self.mode: self._here()}
            self.order = None
        self.auto = on
        self._relayout()

    def rows_again(self):
        """Arrange Icons > by ...: every icon back into its row"""
        self.placed, self.order = {}, None

    def line_up(self):
        """Line Up Icons: every icon to the nearest place of the grid that is still empty"""
        if self.auto or not self.loose():
            return
        top = 2 if self.mode == 'icons' else 1
        pos, taken = {}, set()
        for i in sorted(range(len(self.rects)), key=lambda i: (self.rects[i][1], self.rects[i][0])):
            x, y, cw, ch = self.rects[i]
            r0, c0 = max(0, round((y - top) / ch)), max(0, round((x - 2) / cw))
            ring = 0
            while True:
                near = [(r, c) for r in range(max(0, r0 - ring), r0 + ring + 1) for c in range(max(0, c0 - ring), c0 + ring + 1)
                        if (r, c) not in taken]
                if near:
                    break
                ring += 1
            r, c = min(near, key=lambda s: ((2 + s[1] * cw - x) ** 2 + (top + s[0] * ch - y) ** 2, s))
            taken.add((r, c))
            pos[self.items[i].uri] = (2 + c * cw, top + r * ch)
        self.placed[self.mode] = pos
        self._relayout()

    def move_selected(self, dx, dy):
        """the selected icons were dragged to another place of their own window"""
        if self.mode not in ROWS or not self.sel or not dx and not dy:
            return
        here = self._here()
        moved = {self.items[i].uri for i in self.sel}
        if self.auto:
            ch = self.rects[0][3]
            turn = sorted(range(len(self.items)), key=lambda i: (
                (int(self.rects[i][1] + (dy if self.items[i].uri in moved else 0)) + ch // 2) // ch,
                self.rects[i][0] + (dx if self.items[i].uri in moved else 0), i))
            self.order = [self.items[i].uri for i in turn]
        else:
            # as a group they stop at the upper left corner
            dx = max(dx, -min(here[u][0] for u in moved))
            dy = max(dy, -min(here[u][1] for u in moved))
            for u in moved:
                here[u] = (int(here[u][0] + dx), int(here[u][1] + dy))
            self.placed[self.mode] = here
        self._relayout()
        self.emit('columns-changed')                    # the window remembers it

    # ---- things that come from outside
    def expect(self, names, x, y, away=None):
        """names: files that will turn up in this folder in a moment, put down at (x, y).  away: distance of every icon from the pointer"""
        if self.auto or self.mode not in ROWS or not names:
            return
        cw, ch = self._cell()
        where = {}
        for k, name in enumerate(names):
            dx, dy = (away or {}).get(name, (k * cw, 0) if not away else (0, 0))
            where[name] = (max(0, int(x + dx - cw // 2)), max(0, int(y + dy - (18 if self.mode == 'icons' else ch // 2))))
        self._arrive = {'names': where, 'snap': self._here(), 'until': time.monotonic() + 60}

    def _cell(self):
        return (int(self.rects[0][2]), int(self.rects[0][3])) if self.rects else (75, 75) if self.mode == 'icons' else (120, 17)

    def _arrival(self, it):
        names = self._arrive['names']
        name = os.path.basename(it.gfile.get_path() or it.name) if it.gfile is not None else it.name
        if name in names:
            return names.pop(name)
        m = re.match(r'(?:Copy(?: \(\d+\))? of |Shortcut(?: \(\d+\))? to )(.*)$', name)
        for n in list(names) if m else ():
            if os.path.splitext(n)[0] and m.group(1).startswith(os.path.splitext(n)[0]):
                return names.pop(n)
        return None

    def _dnd_place(self, ctx, dest, act, x, y, uris):
        if dest != self.folder_uri or self.mode not in ROWS:
            return False
        if Gtk.drag_get_source_widget(ctx) is self:
            if act == Gdk.DragAction.MOVE:
                self.move_selected(x - self._grab[0], y - self._grab[1])
                return True
            if act == Gdk.DragAction.ASK:
                self._asked = (x - self._grab[0], y - self._grab[1])        # Move Here may be chosen
        self.expect([os.path.basename(Gio.File.new_for_uri(u).get_path() or u) for u in uris], x, y, _distances(uris))
        return False

    def move_here(self, uris, dest):
        """Move Here in the menu of a right-drag inside this window: True when that is what it was"""
        d, self._asked = getattr(self, '_asked', None), None
        if not d or dest != self.folder_uri or set(uris) != set(self.drag_uris()):
            return False
        self._arrive = None
        self.move_selected(*d)
        return True

    # ---- keyboard and Shift
    def _near(self, i, dx, dy):
        """the next icon in that direction (arrow keys)"""
        x, y, w, h = self.rects[i]
        best, at = None, i
        far = abs(dy) > 1
        for j, r in enumerate(self.rects):
            if j == i:
                continue
            ex, ey = r[0] - x, r[1] - y
            if far:                                     # Page Up, Page Down
                if ey * dy <= 0:
                    continue
                d = ex * ex + (ey - dy * h) ** 2
            else:
                along, across = (ex * dx, abs(ey)) if dx else (ey * dy, abs(ex))
                if along <= 0 or across > along and across >= (h if dx else w):
                    continue
                d = along * along + 4 * across * across
            if best is None or d < best:
                best, at = d, j
        return at

    def span(self, a, b):
        """what Shift selects between two items: the rows of the list, but with icons everything inside the rectangle"""
        if self.mode in ('list', 'details') or max(a, b) >= len(self.rects):
            return set(range(min(a, b), max(a, b) + 1))
        ra, rb = self.rects[a], self.rects[b]
        x0, y0 = min(ra[0], rb[0]), min(ra[1], rb[1])
        x1, y1 = max(ra[0] + ra[2], rb[0] + rb[2]), max(ra[1] + ra[3], rb[1] + rb[3])
        return {i for i, (x, y, w, h) in enumerate(self.rects) if x0 <= x + w // 2 < x1 and y0 <= y + h // 2 < y1}


def _distances(uris):
    """how far every dragged icon was from the pointer: ShellView._drag_begin wrote it down"""
    out, want = {}, set(uris)
    try:
        with open(os.path.join(GLib.get_user_runtime_dir(), 'paneless-drag-offsets')) as f:
            for line in f:
                dx, dy, u = line.rstrip('\n').split(' ', 2)
                if u in want:
                    out[os.path.basename(Gio.File.new_for_uri(u).get_path() or u)] = (int(dx), int(dy))
    except (OSError, ValueError):
        return None
    return out if len(out) == len(want) else None
