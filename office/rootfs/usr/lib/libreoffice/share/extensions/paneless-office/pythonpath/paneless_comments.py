# Comments as in Word 2000 (release 25): the text below a comment is yellow, resting the pointer on it shows who wrote what, and View > Comments, Insert > Comment, a double click or
# the right button open the pane at the bottom of the window with all of them.  LibreOffice's own notes at the edge of the page stay hidden; its comments (fields in the text) are what
# is shown and changed here, so every file format, printing and Undo are LibreOffice's.
# The pane is made of GTK widgets of ours below LibreOffice's window, as the rows of Print Preview are (paneless_preview.py); the yellow is painted over the page.
# An error in here must never get back to LibreOffice.
import time

import uno
import unohelper
from com.sun.star.awt import Point
from com.sun.star.frame import FeatureStateEvent, XDispatch, XDispatchProviderInterceptor, XInterceptorInfo, XStatusListener
from com.sun.star.document import XDocumentEventListener
from com.sun.star.ui import XContextMenuInterceptor
from com.sun.star.util import DateTime, XModifyListener

from paneless_options import first_thread
from paneless_previewart import colors, edge, fill, log, safe
from paneless_preview import of as preview_of, program, window_of

ANNOTATION = "com.sun.star.text.textfield.Annotation"
YELLOW = (1, 1, 0)
OWN = "paneless.office:Comments?"
INSERT = (".uno:InsertAnnotation", ".uno:InsertAnnotation?PanelessKey:bool=true")
SHOW = ".uno:ShowAnnotations"
STEPS = (".uno:Undo", ".uno:Redo")
EVERYONE = "All Reviewers"
STEP = 6                                        # pixels between two looks for a line
_frames = []


def of(frame):
    return next((c for f, c in _frames if f == frame), None)


def user(ctx, frame, app):
    """name and initials: Tools > Options > User Information, else the name of the account"""
    from paneless_options import Settings
    s = Settings(ctx, frame, app)
    first, last, short = (s.get("UserProfile/Data", n) or "" for n in ("givenname", "sn", "initials"))
    name = " ".join(x for x in (first, last) if x)
    if not name:
        import getpass
        import pwd
        name = pwd.getpwnam(getpass.getuser()).pw_gecos.split(",")[0] or getpass.getuser()
    return name, short or "".join(w[0] for w in name.split()).upper()


def later(ms, fn):
    from gi.repository import GLib

    def go():
        safe(fn)()
        return False
    return GLib.timeout_add(ms, go)


def shut(n):
    from gi.repository import GLib
    if n:
        GLib.source_remove(n)


class Changed(unohelper.Base, XModifyListener, XDocumentEventListener):
    def __init__(self, c):
        self.c = c

    def modified(self, _ev):
        c = self.c
        if c is not None:
            c.touched()

    def documentEventOccured(self, ev):
        if self.c is not None and ev.EventName in ("OnSave", "OnSaveAs", "OnSaveTo", "OnCopyTo", "OnPrint") and not self.c.busy:
            safe(self.c.settle)()

    def disposing(self, _ev):
        c, self.c = self.c, None
        if c is not None:
            safe(c.gone)()


class Menu(unohelper.Base, XContextMenuInterceptor):
    """the right button upon a comment: Edit Comment, Delete Comment"""
    def __init__(self, c):
        self.c = c

    def notifyContextMenuExecute(self, ev):
        mode = uno.Enum("com.sun.star.ui.ContextMenuInterceptorAction", "IGNORED")
        try:
            c = self.c
            c.clicked = c.here()
            if c.clicked is not None:
                box = ev.ActionTriggerContainer
                at = next((i for i in range(box.getCount()) if box.getByIndex(i).supportsService("com.sun.star.ui.ActionTriggerSeparator")), box.getCount())
                for i, (text, name) in enumerate((("", ""), ("~Edit Comment", "Edit"), ("Delete Co~mment", "Delete"))):
                    if name:
                        t = box.createInstance("com.sun.star.ui.ActionTrigger")
                        t.setPropertyValue("Text", text)
                        t.setPropertyValue("CommandURL", OWN + name)
                    else:
                        t = box.createInstance("com.sun.star.ui.ActionTriggerSeparator")
                    box.insertByIndex(at + i, t)
                mode = uno.Enum("com.sun.star.ui.ContextMenuInterceptorAction", "CONTINUE_MODIFIED")
        except Exception as e:
            log("comment menu", type(e).__name__, e)
        return mode


class One:
    """a comment of the document"""
    def __init__(self, f):
        self.f, self.range = f, f.getAnchor()
        self.who, self.text = f.Author or "", f.Content or ""
        self.short = f.Initials or "".join(w[0] for w in self.who.split())
        self.key = self.who, self.text, self.short


class Comments:
    """the comments of one window"""
    def __init__(self, ctx, frame):
        self.ctx, self.frame, self.ctrl = ctx, frame, frame.getController()
        self.doc = self.ctrl.getModel()
        self.all, self.marks, self.pane, self.busy, self.timer, self.place_timer, self.clicked = [], [], None, False, 0, 0, None
        self.links, self.tip, self.tip_timer, self.over, self.seen, self.who = [], None, 0, None, None, EVERYONE
        self.burst, self.burst_timer, self.ears = None, 0, []
        self.news = Changed(self)
        self.doc.addModifyListener(self.news)
        self.doc.addDocumentEventListener(self.news)
        self.menu = Menu(self)
        self.adopt()
        self.top = None
        later(50, self.fresh)

    def adopt(self):
        """the view of the text: no notes of LibreOffice's at the edge"""
        v = self.view = self.ctrl.getViewSettings()
        if v.ShowAnnotations:
            changed = self.doc.isModified()
            v.ShowAnnotations = False
            if not changed and self.doc.isModified():
                self.doc.setModified(False)
        self.ctrl.registerContextMenuInterceptor(self.menu)

    def ready(self):
        """Print Preview takes the view of the text away, and a new one comes after it"""
        now = self.frame.getController()
        if preview_of(self.frame) is not None or now is None or not hasattr(now, "createTextRangeByPixelPosition"):
            if self.pane is not None and now is not None:
                self.close()
            self.marks, self.seen = [], None
            return False
        if now != self.ctrl:
            self.ctrl = now
            self.adopt()
        return True

    # -- GTK's window
    def window(self):
        if self.top is not None:
            return True
        from gi.repository import Gtk
        try:
            self.top = window_of(self.frame)
        except StopIteration:
            return False
        self.grid = self.top.get_child()
        self.inside = next(w for w in self.grid.get_children() if isinstance(w, Gtk.EventBox) and w.get_name() != "paneless-preview")
        self.links = [(self.inside, self.inside.connect_after("draw", safe(self.draw))), (self.inside, self.inside.connect("event", safe(self.event)))]
        return True

    def gone(self):
        """the document is closed"""
        for n in (self.timer, self.place_timer, self.tip_timer, self.burst_timer):
            shut(n)
        self.timer = self.place_timer = self.tip_timer = self.burst_timer = 0
        self.untip()
        for w, n in self.links:
            try:
                w.disconnect(n)
            except Exception:
                pass
        self.links = []
        if self.pane is not None:
            p, self.pane = self.pane, None
            p.destroy()
        _frames[:] = [(f, c) for f, c in _frames if c is not self]

    # -- which there are
    def read(self):
        e, out = self.doc.getTextFields().createEnumeration(), []
        while e.hasMoreElements():
            f = e.nextElement()
            if f.supportsService(ANNOTATION) and not f.ParentName:
                try:
                    out.append(One(f))
                except Exception:
                    pass
        body = self.doc.getText()

        def order(c):
            """where a comment stands: those of tables, notes and the like at the place in the text they belong to"""
            r = c.range
            for _ in range(8):
                try:
                    body.compareRegionStarts(r, r)
                    return r
                except Exception:
                    pass
                try:
                    t = r.getText()
                    x = getattr(r, "TextTable", None) or getattr(r, "TextFrame", None) or t
                    r = x.getAnchor()
                except Exception:
                    return None
            return None
        import functools
        rows = [(order(c), i, c) for i, c in enumerate(out)]

        def compare(a, b):
            if a[0] is None or b[0] is None:
                return (a[0] is None) - (b[0] is None) or a[1] - b[1]
            return -body.compareRegionStarts(a[0], b[0]) or a[1] - b[1]
        return [c for _r, _i, c in sorted(rows, key=functools.cmp_to_key(compare))]

    def touched(self):
        """the document was changed; by us or by its writer"""
        if not self.busy:
            shut(self.timer)
            self.timer = later(300, self.fresh)

    def fresh(self):
        self.timer = 0
        if self.burst is not None:
            return                                              # the pane is written in: it knows better
        old, self.all = [c.key for c in self.all], self.read()
        if self.all and not self.window():
            self.timer = later(300, self.fresh)
            return
        now = [c.key for c in self.all]
        if self.pane is not None and old != now:
            new = [c for c in self.all if c.key not in old]
            self.pane.show_all_of(self.shown(), new[0] if len(new) == 1 else None)
        self.seen = None
        self.soon()

    def shown(self):
        return [c for c in self.all if self.who in (EVERYONE, c.who)]

    # -- where they are
    def view_now(self):
        """zoom, left and upper edge of what is seen (1/100 mm), pixels in 1/100 mm; the size of the window for text"""
        s = self.ctrl.getViewData().split(";")
        w = self.frame.getComponentWindow()
        unit = w.getInfo().PixelPerMeterX / 100000 * int(s[2]) / 100
        r = w.getPosSize()
        v = self.view
        dy = 26 if v.ShowRulers and v.ShowHoriRuler else 0
        wide = round((int(s[5]) - int(s[3])) * 127 / 72 * unit)
        dx = max(0, r.Width - (17 if v.ShowVertScrollBar else 0) - wide) if v.ShowRulers and v.ShowVertRuler else 0       # ruler and frame
        return int(s[2]), int(s[3]) * 127 / 72, int(s[4]) * 127 / 72, unit, r.X + dx, r.Y + dy, wide, r.Height - dy

    def soon(self, ms=60):
        if self.all and not self.place_timer:
            self.place_timer = later(ms, self.find)
        elif not self.all and self.marks:
            self.marks = []
            self.inside.queue_draw()

    def find(self):
        """the rectangles of the comments that are in sight, in 1/100 mm of the document: LibreOffice tells only which letter is at a point, so the points are looked for"""
        self.place_timer = 0
        if self.top is None or not self.ready():
            return
        zoom, left, up, unit, _ox, _oy, W, H = now = self.view_now()
        self.seen = now[:3] + now[6:]
        at = lambda x, y: self.ctrl.createTextRangeByPixelPosition(Point(int(x), int(y)))
        paper = self.paper()
        bottoms = [(z - up) * unit for z in paper[3]]
        out, body, lines, until = [], self.doc.getText(), None, time.time() + .4
        for c in self.all:
            try:
                t = c.range.getText()
                a, b = c.range.getStart(), c.range.getEnd()
                try:
                    body.compareRegionStarts(a, a)
                    if lines is None:
                        lines = self.lines(body, at, max(1, (paper[0] + paper[2] - left) * unit - 2), 0, H, W)
                    use = lines
                except Exception:                               # in a table, a frame, a note
                    if time.time() > until:
                        continue
                    use = self.lines_of(t, at, W, H)
                for x, y, w, h in self.boxes(use[0], a, b, at, use[1], use[2], bottoms, unit):
                    out.append((x / unit + left, y / unit + up, w / unit, h / unit, c))
            except Exception as e:                              # taken away a moment ago: fresh() is on its way
                if "disposed" not in str(e):
                    log("mark", type(e).__name__, e)
        if [m[:4] for m in out] != [m[:4] for m in self.marks]:
            self.marks = out
            self.inside.queue_draw()
        else:
            self.marks = out

    def paper(self):
        """the left and right edge of the paper (1/100 mm): LibreOffice puts it in the middle; and the lower ends of the pages' text"""
        s = [int(x) for x in self.ctrl.getViewData().split(";")[:7]]
        st = self.doc.StyleFamilies.getByName("PageStyles").getByName(self.ctrl.getViewCursor().PageStyleName or "Standard")
        x = max(501, ((s[5] - s[3]) * 127 / 72 - st.Width) / 2)
        n = int(s[4] * 127 / 72 // (st.Height + 501))
        return x, x + st.Width, st.LeftMargin, [501 + st.Height - st.BottomMargin + k * (st.Height + 501) for k in range(max(0, n - 1), n + 5)]

    @staticmethod
    def lines(text, at, x, ya, yb, right):
        """[(upper edge, lower edge, first letter)] of the lines between two heights"""
        def there(y):
            r = at(x, y)
            try:
                text.compareRegionStarts(r, r)
                return r.getStart()
            except Exception:
                return None
        same = lambda p, q: (p is None) == (q is None) and (p is None or text.compareRegionStarts(p, q) == 0)
        out, y, was, first = [], ya, there(ya), ya
        while y < yb:
            n = min(y + STEP, yb)
            r = there(n)
            if not same(r, was):
                lo, hi = y, n
                while hi - lo > 1:
                    m = (lo + hi) // 2
                    if same(there(m), was):
                        lo = m
                    else:
                        hi = m
                if was is not None:
                    out.append((first, hi, was))
                first, was = hi, there(hi)
                n = hi
            y = n
        if was is not None:
            out.append((first, yb, was))
        return out, x, right

    def lines_of(self, text, at, W, H):
        hits = []
        for y in range(4, int(H), 12):
            for x in range(4, int(W), 24):
                r = at(x, y)
                try:
                    text.compareRegionStarts(r, r)
                    hits.append((x, y))
                except Exception:
                    pass
        if not hits:
            return [], 0, 0
        a, b, c, d = min(x for x, _ in hits), max(x for x, _ in hits), min(y for _, y in hits), max(y for _, y in hits)
        while a > 1:                                            # the left edge of the cell
            try:
                r = at(a - 1, c)
                text.compareRegionStarts(r, r)
                a -= 1
            except Exception:
                break
        return self.lines(text, at, a, max(0, c - 11), min(H, d + 11), b + 24)

    def boxes(self, lines, a, b, at, left, right, bottoms, unit):
        """the rectangles of the letters from a to b.  Only what a point hits is known, so the height of the letters is that of their font: they stand at the lower end of
        their line, or at the upper one if the rest of the page is empty below them"""
        if not lines:
            return
        text = a.getText()
        before = lambda p, q: text.compareRegionStarts(p, q) == 1       # p stands before q
        same = lambda p, q: text.compareRegionStarts(p, q) == 0

        def flip(p, y):
            """the first x whose letter is not before p"""
            lo, hi = int(left), int(right)
            if before(at(hi, y).getStart(), p):
                return hi
            while hi - lo > 1:
                m = (lo + hi) // 2
                if before(at(m, y).getStart(), p):
                    lo = m
                else:
                    hi = m
            return hi

        def next_to(p, y, x):
            """where LibreOffice changes to the letter after p; a comment is a letter without a width"""
            k = text.createTextCursorByRange(p)
            while k.goRight(1, False):
                n = flip(k.getStart(), y)
                if n > x + 1 or k.isEndOfParagraph():
                    return n
            return x

        def edge_at(p, y, start):
            """a letter's left edge: LibreOffice changes to it in the middle of the letter before, and from it in its own middle"""
            u = flip(p, y)
            v = next_to(p, y, u)
            if same(start, p):                                  # nothing before it: as wide as half of the next letter
                k = text.createTextCursorByRange(p)
                k.goRight(1, False)
                w = next_to(k.getStart(), y, v)
                return max(int(left), v - max(2, min(12, (w - v) // 2 + 1)))
            return (u + v) // 2 if v < right and v - u < 60 else u + 4
        point = same(a, b)
        high = max(4, (getattr(a, "CharHeight", None) or 12) * 35.28 * unit * 1.17)
        for i, (y0, y1, start) in enumerate(lines):
            after = lines[i + 1][2] if i + 1 < len(lines) else None
            if after is not None and not before(a, after):
                continue                                        # above it
            if before(b, start) or not point and same(b, start):
                break
            h = min(high, y1 - y0)
            if after is None or any(y0 + h < z < y1 for z in bottoms):
                y1 = y0 + h
            else:
                y0 = y1 - h
            y = int(y0 + h / 2)
            if after is None and before(at(right, y).getStart(), a):
                break                                           # below what is in sight
            x0 = edge_at(start if before(a, start) else a, y, start)
            if point:
                x0, x1 = x0 - 1, x0 + 2
            elif after is not None and not before(b, after):    # goes on in the next line: to the last letter
                x1 = flip(at(right, y).getStart(), y) + 3
            else:
                x1 = edge_at(b, y, start)
            hit = at((x0 + x1) // 2, y)
            if x1 > x0 and not before(hit.getStart(), a) and not before(b, hit.getStart()):       # surely the right place
                yield x0, y0, x1 - x0, h

    # -- on the page
    def draw(self, w, g):
        if not self.all or w is not self.inside:
            return False
        on = self.ready()
        if not on and preview_of(self.frame) is None:
            return False
        zoom, left, up, unit, ox, oy, W, H = now = self.view_now()
        self.cover(g, ox, oy, left, unit, W)
        if not on:
            return False
        if self.seen is None or now[:3] + now[6:] != self.seen:
            self.soon()
        import cairo
        g.save()
        g.rectangle(ox, oy, W, H - 1)
        g.clip()
        g.set_operator(cairo.OPERATOR_MULTIPLY)
        g.set_source_rgb(*YELLOW)
        for x, y, w_, h, _c in self.marks:
            a, b = round((x - left) * unit), round((y - up) * unit)
            g.rectangle(ox + a, oy + b, max(1, round((x + w_ - left) * unit) - a), max(1, round((y + h - up) * unit) - b))
        g.fill()
        g.restore()
        return False

    def cover(self, g, ox, oy, left, unit, W):
        """LibreOffice's switch for its own notes, right of the ruler"""
        if oy <= self.frame.getComponentWindow().getPosSize().Y:
            return
        try:
            x = round((self.paper()[1] - left) * unit)
        except Exception:
            return
        if x < W:
            fill(g, ox + x + 1, oy - 26, W + 1 - x, 24, 0x808080)

    def mark_at(self, x, y):
        zoom, left, up, unit, ox, oy, W, H = self.view_now()
        x, y = (x - ox) / unit + left, (y - oy) / unit + up
        return next((m for m in self.marks if m[0] <= x < m[0] + m[2] and m[1] <= y < m[1] + m[3]), None)

    def event(self, w, ev):
        from gi.repository import Gdk
        t = ev.type
        if t not in (Gdk.EventType.MOTION_NOTIFY, Gdk.EventType._2BUTTON_PRESS, Gdk.EventType.BUTTON_PRESS, Gdk.EventType.LEAVE_NOTIFY, Gdk.EventType.SCROLL, Gdk.EventType.KEY_PRESS):
            return False
        if t == Gdk.EventType.MOTION_NOTIFY and ev.any.window == w.get_window():
            m = self.mark_at(ev.motion.x, ev.motion.y) if self.marks else None
            c = m[4] if m else None
            if c is not self.over:
                self.untip()
                self.over = c
                if c is not None:
                    x, y = ev.motion.x_root, ev.motion.y_root
                    self.tip_timer = later(400, lambda: self.show_tip(c, x, y))
            return False
        self.untip()
        if not self.ready():
            return False
        if self.burst is not None and t in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.KEY_PRESS):
            self.settle()
        if t == Gdk.EventType._2BUTTON_PRESS and ev.button.button == 1 and ev.any.window == w.get_window():
            m = self.mark_at(ev.button.x, ev.button.y) if self.marks else None
            if m:
                later(300, lambda: self.edit(m[4]))        # LibreOffice takes the keyboard back when the button comes up
        if t in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType._2BUTTON_PRESS) and self.all and ev.any.window == w.get_window():
            x, y = ev.button.x, ev.button.y                     # the switch that is painted over
            zoom, left, up, unit, ox, oy, W, H = self.view_now()
            if oy - 26 <= y < oy - 2 and x > ox:
                return x - ox > (self.paper()[1] - left) * unit
        return False

    def untip(self):
        shut(self.tip_timer)
        self.tip_timer, self.over = 0, None
        if self.tip is not None:
            t, self.tip = self.tip, None
            t.destroy()

    def show_tip(self, c, x, y):
        from gi.repository import Gdk, Gtk, Pango, PangoCairo
        self.tip_timer = 0
        win = self.tip = Gtk.Window(type=Gtk.WindowType.POPUP)
        win.set_type_hint(Gdk.WindowTypeHint.TOOLTIP)
        win.set_transient_for(self.top)
        win.set_app_paintable(True)
        l = win.create_pango_layout("%s:\n%s" % (c.who or "Unknown Author", c.text))
        l.set_width(300 * Pango.SCALE)
        l.set_wrap(Pango.WrapMode.WORD_CHAR)
        w, h = l.get_pixel_size()
        h = min(h, 400)

        def paint(_w, g):
            k = colors()
            fill(g, 0, 0, w + 8, h + 6, k["WindowFrame"])
            fill(g, 1, 1, w + 6, h + 4, k.get("InfoWindow", 0xFFFFE1))
            a = k.get("InfoText", 0)
            g.set_source_rgb((a >> 16) / 255, (a >> 8 & 255) / 255, (a & 255) / 255)
            g.move_to(4, 3)
            PangoCairo.show_layout(g, l)
            return True
        win.connect("draw", safe(paint))
        win.set_size_request(w + 8, h + 6)
        win.resize(w + 8, h + 6)
        area = Gdk.Display.get_default().get_monitor_at_point(int(x), int(y)).get_workarea()
        win.move(int(min(x, area.x + area.width - w - 8)), int(y + 20 if y + 26 + h < area.y + area.height else y - h - 12))
        win.show_all()

    # -- the commands
    def run(self, name):
        """a command of LibreOffice in this window"""
        u = uno.createUnoStruct("com.sun.star.util.URL")
        u.Complete = ".uno:" + name
        u = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.URLTransformer", self.ctx).parseStrict(u)[1]
        d = self.frame.queryDispatch(u, "", 0)
        if d is not None:
            d.dispatch(u, ())

    def here(self):
        """the comment at the insertion point"""
        try:
            v = self.ctrl.getViewCursor()
            t = v.getText()
            for c in self.all:
                try:
                    a, b = c.range.getStart(), c.range.getEnd()
                    if t.compareRegionStarts(a, v) >= 0 and t.compareRegionStarts(v, b) >= 0:
                        return c
                except Exception:
                    pass                                        # another text
        except Exception:
            pass
        return None

    def open(self, at=None, new=False):
        if not self.window() or not self.ready():
            return
        if self.pane is None:
            from paneless_commentpane import Pane
            self.pane = Pane(self)
            line = self.grid.child_get_property(self.inside, "top-attach") + 1
            self.grid.insert_row(line)
            self.grid.attach(self.pane, 0, line, self.grid.child_get_property(self.inside, "width"), 1)
            self.pane.show_all()
        self.pane.show_all_of(self.shown())
        self.pane.go(at if at is not None else self.here())
        self.told()

    def close(self):
        if self.pane is not None:
            self.settle()
            p, self.pane = self.pane, None
            p.destroy()
            self.who = EVERYONE
            self.frame.getComponentWindow().setFocus()
            self.told()

    def told(self):
        """the tick in the menu"""
        for l, u in self.ears[:]:
            self.tell(l, u)

    def tell(self, listener, url):
        try:
            ev = FeatureStateEvent()
            ev.Source, ev.FeatureURL, ev.IsEnabled, ev.State = self.menu, url, True, self.pane is not None
            listener.statusChanged(ev)
        except Exception:
            self.ears = [x for x in self.ears if x[0] != listener]

    def insert(self):
        """on the chosen text, else on the word at the insertion point"""
        self.settle()
        v = self.ctrl.getViewCursor()
        t = v.getText()
        c = t.createTextCursorByRange(v)
        if c.isCollapsed():
            k = t.createTextCursorByRange(c)
            try:
                if not k.isStartOfWord():
                    k.gotoPreviousWord(False)
                    if not k.isStartOfWord():
                        k.gotoStartOfWord(False)
                k.gotoEndOfWord(True)
                if k.getString().strip() and "\n" not in k.getString():
                    k2 = t.createTextCursorByRange(k.getStart())
                    k2.goRight(len(k.getString().rstrip()), True)
                    c = k2
            except Exception:
                pass
        f = self.doc.createInstance(ANNOTATION)
        f.Author, f.Initials = user(self.ctx, self.frame, "word")
        n = time.localtime()
        f.DateTimeValue = DateTime(0, n.tm_sec, n.tm_min, n.tm_hour, n.tm_mday, n.tm_mon, n.tm_year, False)
        f.Content = ""
        um = self.doc.getUndoManager()
        before = {str(x.f.Name) + repr(x.key) for x in self.all}
        self.busy = True
        um.enterUndoContext("Insert Comment")
        try:
            t.insertTextContent(c, f, not c.isCollapsed())
        finally:
            um.leaveUndoContext()
            self.busy = False
        self.who = EVERYONE
        self.all = self.read()
        mine = next((x for x in self.all if self.is_at(x, t, c)), None) or next((x for x in self.all if str(x.f.Name) + repr(x.key) not in before), None)
        self.seen = None
        self.soon()
        self.open(mine)

    @staticmethod
    def is_at(x, t, c):
        try:
            return not x.text and t.compareRegionStarts(x.range, c) == 0
        except Exception:
            return False

    def edit(self, c=None):
        self.open(c or self.clicked)

    def delete(self, c=None):
        c = c or self.clicked or self.here()
        if c is None or self.doc.isReadonly():
            return
        self.settle()
        um = self.doc.getUndoManager()
        um.enterUndoContext("Delete Comment")
        try:
            c.f.getAnchor().getText().removeTextContent(c.f)
        finally:
            um.leaveUndoContext()
        self.fresh()

    def goto(self, c):
        """the page shows the place"""
        try:
            self.ctrl.getViewCursor().gotoRange(c.range.getStart(), False)
        except Exception as e:
            log("goto", type(e).__name__, e)

    # -- what is typed in the pane goes into the document at every key; one Undo step for all of it
    def write(self, c, text):
        if text == c.text:
            return
        if self.burst is None or self.burst[0] is not c:
            self.settle()
            self.burst = c, c.text
        um = self.doc.getUndoManager()
        self.busy = True
        um.lock()
        try:
            c.f.Content = text
        finally:
            um.unlock()
            self.busy = False
        c.text, c.key = text, (c.who, text, c.short)
        if not self.doc.isModified():
            self.doc.setModified(True)
        shut(self.burst_timer)
        self.burst_timer = later(2000, self.settle)

    def settle(self):
        shut(self.burst_timer)
        self.burst_timer = 0
        if self.burst is None:
            return
        (c, old), self.burst = self.burst, None
        if c.text == old:
            return
        um, changed = self.doc.getUndoManager(), self.doc.isModified()
        self.busy = True
        try:
            um.lock()
            try:
                c.f.Content = old
            finally:
                um.unlock()
            um.enterUndoContext("Edit Comment")
            try:
                self.renew(c)
            finally:
                um.leaveUndoContext()
            if not changed:                                     # it was saved meanwhile, with this text
                self.doc.setModified(False)
        finally:
            self.busy = False


    def renew(self, c):
        """The comment with its new text.  A text set at a comment that is in the document already is missing in an .rtf (LibreOffice 25 writes only one that the comment was born
        with), so a new comment takes its place.  The new range is counted out: with a pointer made from the old comment's own range LibreOffice loses the marks"""
        old, tracked = c.f, self.doc.RecordChanges
        r = old.getAnchor()
        t = r.getText()
        try:
            if tracked:
                self.doc.RecordChanges = False
            if self.answers(old.Name):
                raise ValueError                                # others are answers to it
            new = self.doc.createInstance(ANNOTATION)
            for n in ("Author", "Initials", "DateTimeValue", "Resolved"):
                setattr(new, n, getattr(old, n))
            new.TextRange.setString(c.text)
            k = t.createTextCursorByRange(r.getStart())
            text = r.getString()
            if text:
                k.goRight(len(text), True)
            if k.getString() != text:
                raise ValueError                                # something in it that is no letter
        except Exception:
            old.Content = c.text
        else:
            a = t.createTextCursorByRange(k.getStart())
            t.removeTextContent(old)
            k = t.createTextCursorByRange(a)
            if text:
                k.goRight(len(text), True)
            t.insertTextContent(k, new, bool(text))
            c.f, c.range = new, new.getAnchor()
        finally:
            if tracked:
                self.doc.RecordChanges = True

    def answers(self, name):
        e = self.doc.getTextFields().createEnumeration()
        while name and e.hasMoreElements():
            f = e.nextElement()
            if f.supportsService(ANNOTATION) and f.ParentName == name:
                return True
        return False


def possible(real, url):
    """LibreOffice has no comments in headers and footers, as Word"""
    s = _State()
    try:
        real.addStatusListener(s, url)
        real.removeStatusListener(s, url)
    except Exception:
        return True
    return s.on


class _State(unohelper.Base, XStatusListener):
    on = True

    def statusChanged(self, ev):
        self.on = ev.IsEnabled

    def disposing(self, _ev):
        pass


class Do(unohelper.Base, XDispatch):
    def __init__(self, c, name, real):
        self.c, self.name, self.real = c, name, real

    def dispatch(self, url, args):
        c, name = self.c, self.name
        if name in STEPS:                                       # what is being typed becomes a step first
            safe(c.settle)()
            self.real.dispatch(url, args)
            return
        if name in INSERT + (SHOW,) and preview_of(c.frame) is not None or name in INSERT and not possible(self.real, url):
            return
        fn = {SHOW: lambda: c.close() if c.pane is not None else c.open(), OWN + "Edit": c.edit, OWN + "Delete": c.delete}.get(name, c.insert)
        first_thread(c.ctx, safe(fn))

    def addStatusListener(self, listener, url):
        if self.name in STEPS or self.name in INSERT:
            self.real.addStatusListener(listener, url)
            return
        if self.name == SHOW:
            self.c.ears.append((listener, url))
        self.c.tell(listener, url) if self.name == SHOW else self.on(listener, url)

    def on(self, listener, url):
        try:
            ev = FeatureStateEvent()
            ev.Source, ev.FeatureURL, ev.IsEnabled = self, url, not (self.name == OWN + "Delete" and self.c.doc.isReadonly())
            listener.statusChanged(ev)
        except Exception:
            pass

    def removeStatusListener(self, listener, url):
        if self.name in STEPS or self.name in INSERT:
            self.real.removeStatusListener(listener, url)
        else:
            self.c.ears = [x for x in self.c.ears if x[0] != listener]


class Instead(unohelper.Base, XDispatchProviderInterceptor, XInterceptorInfo):
    MINE = INSERT + (SHOW, OWN + "Edit", OWN + "Delete") + STEPS

    def __init__(self, c):
        self.c, self.slave, self.master = c, None, None

    def getInterceptedURLs(self):
        return self.MINE

    def queryDispatch(self, url, target, flags):
        real = self.slave.queryDispatch(url, target, flags) if self.slave is not None else None
        name = url.Complete
        if name in self.MINE and (real is not None or name.startswith(OWN)):
            return Do(self.c, name, real)
        return real

    def queryDispatches(self, requests):
        return tuple(self.queryDispatch(r.FeatureURL, r.FrameName, r.SearchFlags) for r in requests)

    def getSlaveDispatchProvider(self):
        return self.slave

    def setSlaveDispatchProvider(self, p):
        self.slave = p

    def getMasterDispatchProvider(self):
        return self.master

    def setMasterDispatchProvider(self, p):
        self.master = p


def watch(frame, handler):
    """once for every window of Word"""
    if program(frame) != "word" or of(frame) is not None:
        return
    try:
        c = Comments(handler.ctx, frame)
        frame.registerDispatchProviderInterceptor(Instead(c))
        _frames.append((frame, c))
    except Exception as e:
        log("comments", type(e).__name__, e)
