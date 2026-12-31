# Tools > Track Changes > Accept or Reject Changes of Excel 2000 (release 25): the office side.  The windows are SelectChanges and ExcelChanges in office-options/objectboxes.py.
# LibreOffice tells the changes of a workbook to nobody but its own window Manage Changes, and only that window accepts and rejects them.  So that window does the work: it is opened,
# taken off the screen, its list is read and its Accept and Reject are pressed.  If anything about it is not as expected, it is shown, and the user has LibreOffice's window.
import re

from paneless_boxes import Box
from paneless_options import Settings, log, show

EVERYONE, NOT_ME = "Everyone", "Everyone but Me"
_real = []                                      # while LibreOffice's own window is asked for


class Manager:
    """LibreOffice's window Manage Changes"""
    def __init__(self, s):
        self.s, self.win, self.tree, self.buttons = s, None, None, {}

    def open(self):
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        from paneless_preview import window_of
        top = window_of(self.s.frame)
        if self.find(Gtk, top):                                 # LibreOffice brings it back itself if it was open when Excel ended
            return True
        _real.append(1)
        try:
            self.s.run(".uno:AcceptChanges")
        finally:
            _real.clear()
        return self.find(Gtk, top)

    def find(self, Gtk, top):
        for w in Gtk.Window.list_toplevels():
            if w is not top and w.get_transient_for() in (top, None) and w.get_window_type() == Gtk.WindowType.TOPLEVEL:
                parts = list(self.walk(w, Gtk))
                named = {Gtk.Buildable.get_name(x): x for x in parts if isinstance(x, Gtk.Button)}
                trees = [x for x in parts if isinstance(x, Gtk.TreeView) and x.get_model() is not None and len(x.get_columns()) >= 5]
                if trees and all(k in named for k in ("accept", "reject", "close")):
                    self.win, self.tree, self.buttons = w, trees[0], named
                    w.hide()
                    return True
        return False

    def walk(self, w, Gtk):
        yield w
        if isinstance(w, Gtk.Container):
            for c in w.get_children():
                yield from self.walk(c, Gtk)

    def rows(self):
        """[(path, action, position, author, date, text)]: the changes nobody has decided about"""
        m, out = self.tree.get_model(), []
        cols = [i for i in range(m.get_n_columns()) if m.get_column_type(i).name == "gchararray"]
        it = m.get_iter_first()
        while it is not None:
            v = [m.get_value(it, i) or "" for i in cols][:5]
            if len(v) == 5 and v[1].strip() and v[3].strip():               # not the heads "Accepted" and "Rejected"
                out.append((m.get_path(it), *v))
            it = m.iter_next(it)
        return out

    def values(self, path):
        """[(path, value, author, date)] of a cell that was changed more than once, the original value first; [] for every other change"""
        m, out = self.tree.get_model(), []
        cols = [i for i in range(m.get_n_columns()) if m.get_column_type(i).name == "gchararray"]
        it = m.iter_children(m.get_iter(path))
        while it is not None:
            v = [m.get_value(it, i) or "" for i in cols][:5]
            if v[1].strip():                                    # not yet filled in while it is closed
                out.append((m.get_path(it), v[0].strip().strip("'"), v[2], v[3]))
            it = m.iter_next(it)
        return out

    def unfold(self, then):
        """LibreOffice fills in the values of a cell only when its line is unfolded"""
        self.tree.expand_all()
        wait(150, then)

    def choose(self, path):
        sel = self.tree.get_selection()
        sel.unselect_all()
        self.tree.set_cursor(path, None, False)

    def close(self):
        w, self.win = self.win, None
        if w is not None:
            try:
                self.buttons["close"].clicked()
            except Exception as e:
                log("changes", type(e).__name__, e)


def number(letters):
    n = 0
    for c in letters:
        n = n * 26 + ord(c) - 64
    return n


def area(t):
    """'Sheet1!B2:C3', '(Sheet1.G:G)', '2:2' -> (sheet or '', left, top, right, bottom)"""
    t = t.strip().strip("()").replace("$", "")
    sheet, _, ref = t.rpartition("!") if "!" in t else t.rpartition(".")
    m = re.fullmatch(r"([A-Z]*)(\d*)(?::([A-Z]*)(\d*))?", ref.upper())
    if m is None or not ref:
        return None
    a, b, c, d = m.groups()
    if c is None and d is None:
        if not a or not b:
            return None
        c, d = a, b
    return sheet.strip("'"), number(a) if a else 1, int(b) if b else 1, number(c) if c else 1 << 20, int(d) if d else 1 << 24


def day(t):
    """12/31/2026 (a time may follow) -> (2026, 12, 31)"""
    m = re.match(r"\s*(\d{1,2})/(\d{1,2})/(\d{2,4})", t)
    if m is None:
        return None
    mo, d, y = map(int, m.groups())
    return y + (2000 if y < 50 else 1900 if y < 100 else 0), mo, d


class SelectChanges(Box):
    kind = "SelectChanges"
    manager = None

    @classmethod
    def start(cls, ctx, frame, app):
        """LibreOffice's window first: the names under Who are those of its list"""
        m = Manager(Settings(ctx, frame, app))
        if not m.open():
            return                                              # LibreOffice's window is there

        def ready(tries=0):
            if m.rows() or tries > 8:
                cls.manager = m
                if not show(ctx, frame, app, cls):
                    m.win.show()
            else:
                wait(80, lambda: ready(tries + 1))
        ready()

    def values(self):
        self.m, names = self.manager, []
        for r in self.m.rows():
            if r[3] not in names:
                names.append(r[3])
        where = ""
        sel = self.doc.getCurrentSelection()
        if sel is not None and hasattr(sel, "getRangeAddress"):
            where = sel.AbsoluteName.rpartition(".")[2]
        return {"values": {"when_on": True, "when": "Not yet reviewed", "who_on": False, "who": EVERYONE, "where_on": False, "where": where}, "names": [EVERYONE, NOT_ME] + names}

    def done(self, v):
        ExcelChanges.manager, ExcelChanges.which = self.m, v

        def go():
            if not show(self.ctx, self.frame, self.app, ExcelChanges):
                self.m.win.show()
        self.m.unfold(go)

    def closed(self):
        super().closed()
        if self.then is None:
            self.m.close()


def wait(ms, fn):
    from gi.repository import GLib

    def go():
        try:
            fn()
        except Exception as e:
            log("changes", type(e).__name__, e)
        return False
    GLib.timeout_add(ms, go)


class ExcelChanges(Box):
    kind = "ExcelChanges"
    manager = which = None

    def values(self):
        self.m, self.v, self.at, self.busy = self.manager, self.which, 1, False
        self.sheet = self.s.ctrl.getActiveSheet().getName()
        return dict(self.now(), values={})

    def mine(self):
        """the changes that were asked for"""
        v, out = self.v, []
        since = day(v["when"]) if v["when_on"] else None
        where = area(v["where"]) if v["where_on"] else None
        me = " ".join(x for x in (self.s.get("UserProfile/Data", n) or "" for n in ("givenname", "sn")) if x) or "Unknown Author"
        for r in self.m.rows():
            if since and (day(r[4]) or since) < since or v["who_on"] and (v["who"] == NOT_ME and r[3] == me or v["who"] not in (EVERYONE, NOT_ME, r[3])):
                continue
            if where:
                a = area(r[2])
                if a is None or (where[0] or self.sheet).lower() != a[0].lower() or a[1] > where[3] or where[1] > a[3] or a[2] > where[4] or where[2] > a[4]:
                    continue
            out.append(r)
        return out

    def now(self):
        rows = self.mine()
        if not rows:
            return {"n": self.at, "of": 0}
        p, action, place, who, when, text = rows[0]
        self.show(place)
        several = self.m.values(p)
        if several:
            when = [short(v[3]) for v in several]
            return {"n": self.at, "of": self.at + len(rows) - 1, "cell": place.strip().rpartition("!")[2],
                    "several": ["'%s' (original value)" % several[0][1]] + ["'%s' (%s, %s)" % (v[1], v[2], w) for v, w in zip(several[1:], when[1:])]}
        return {"n": self.at, "of": self.at + len(rows) - 1, "who": who, "when": short(when), "text": said(action, place, text)}

    def show(self, place):
        """the cell is chosen, as in Excel"""
        a = area(place)
        try:
            sheet = self.doc.getSheets().getByName(a[0] or self.sheet)
            end = sheet.getRangeAddress()
            self.s.ctrl.select(sheet.getCellRangeByPosition(a[1] - 1, a[2] - 1, min(a[3] - 1, end.EndColumn), min(a[4] - 1, end.EndRow)))
        except Exception:
            pass                                                # it was deleted

    def answer(self, m):
        if m.get("ask") in ("accept", "reject", "acceptall", "rejectall") and not self.busy:
            self.busy = True
            self.act(m["ask"][:6], m["ask"].endswith("all"), m.get("value"))

    def act(self, which, everything, value=None):
        rows = self.mine()
        if not rows:
            return self.after()
        count = len(self.m.rows())
        several, path = self.m.values(rows[0][0]), rows[0][0]
        if several:                                             # one of the values is accepted: the last one for Accept All, the original one for Reject All
            path = several[value if value is not None and 0 <= value < len(several) else 0 if which == "reject" else -1][0]
            which_now = "accept"
        else:
            which_now = which
        self.m.choose(path)

        def press(tries=0):
            b = self.m.buttons[which_now]
            if b.get_sensitive():
                b.clicked()
                wait(60, look)
            elif tries < 20:
                wait(50, lambda: press(tries + 1))
            else:
                self.after()

        def look(tries=0):
            if len(self.m.rows()) < count:
                self.at += 1
                if everything and self.mine():
                    self.m.unfold(lambda: self.act(which, True))
                else:
                    self.after()
            elif tries < 40:
                wait(50, lambda: look(tries + 1))
            else:
                self.after()
        wait(120, press)                                        # LibreOffice takes a moment to see what is chosen

    def after(self):
        def go():
            self.busy = False
            self.tell(self.now())
        self.m.unfold(go)

    def closed(self):
        super().closed()
        self.m.close()


def short(when):
    return re.sub(r"(\d+:\d\d):\d\d", r"\1", when)


def said(action, place, text):
    """LibreOffice's words in Excel's order: Changed cell C3 from '18' to '100'."""
    t = text.strip()
    note, _, t = t.rpartition("(") if t.endswith(")") and not t.startswith("(") else ("", "", t[1:] if t.startswith("(") else t)
    t = t[:-1] if t.endswith(")") else t
    m = re.fullmatch(r"Cell (\S+) changed from (.*)", t, re.S)
    if m:
        t = "Changed cell %s from %s" % m.groups()
    return (t or action.strip()).replace("'<empty>'", "'<blank>'") + "."
