# The status bars of Word, Excel and PowerPoint 2000, measured on real screenshots (office-word/refs, office-excel/refs, office-ppt/refs).
# LibreOffice's own bar has no At/Ln/Col, no REC TRK EXT OVR and no sunken boxes, so the bar is one single item that draws everything.
# Every word on it comes from Office itself: the pointer in the text, the state of the commands, the keyboard's own lights.
# Nothing here may raise into Office, and nothing runs while nobody types (one timer, only after a change).
import locale as _locale
import re
import sys
import threading
import time

import uno
import unohelper
from com.sun.star.awt import FontDescriptor, Point, XCallback, XKeyHandler, XWindowListener
from com.sun.star.beans import PropertyValue
from com.sun.star.frame import XStatusbarController, XStatusListener
from com.sun.star.util import URL, XModifyListener
from com.sun.star.view import XSelectionChangeListener

import paneless_layout

last = ["Document"]                              # paneless_titles puts its own list here: the kind of document that was open last
PARTS = ("ButtonFace", 0xD4D0C8), ("ButtonShadow", 0x808080), ("ButtonHilight", 0xFFFFFF), ("ButtonText", 0)
MODULES = {"com.sun.star.text.TextDocument": "word", "com.sun.star.sheet.SpreadsheetDocument": "excel",
           "com.sun.star.presentation.PresentationDocument": "powerpoint"}
LANGUAGES = {"en-US": "English (U.S.)", "en-GB": "English (U.K.)", "en-AU": "English (Australia)", "en-CA": "English (Canada)"}
WATCH = {"word": ("StatePageNumber", "TrackChanges", "SelectionMode", "InsertMode", "LanguageStatus", "SpellOnline"),
         "excel": ("StateTableCell", "StatusSelectionMode", "InsertMode", "StatusBarFunc", "StatusDocPos"),
         "powerpoint": ("PageStatus", "LayoutStatus", "SpellOnline", "DiaMode", "OutlineMode", "SlideMasterPage")}
# boxes from the left edge of the bar: (name, first pixel, width)
WORD = (("page", 5, 188), ("at", 198, 162), ("REC", 365, 27), ("TRK", 397, 24), ("EXT", 426, 25), ("OVR", 456, 26), ("lang", 487, 65), ("book", 557, 45))
PPT = (("slide", 3, 196), ("design", 202, 196), ("book", 402, 25))
EXCEL = (("calc", 379, 34), ("sum", 343, 130), ("EXT", 211, 28), ("CAPS", 181, 35), ("NUM", 144, 30), ("SCRL", 112, 34), ("OVR", 76, 29), ("FIX", 45, 23))   # from the right edge
WIDTHS = "34486b72446844446666666666448885a7677667745658786876676a666444866665664662352866664546686655458"   # Tahoma 8: space to ~, pixels in base 16
GRIP = 18                                       # the corner that sizes the window: boxes end before it
BAR = "private:resource/statusbar/statusbar"
MARGIN = 501                                    # LibreOffice's grey edge around a page, and between two (1/100 mm)
BOOK = ("..kkkkk.kkkkk...", ".kwwwwwkwwwwwk..", ".kwsssskwsssswk.", ".kwwwwwkwwwwwk..", ".kwsssskwsssswk.", ".kwwwwwkwwwwwk..", ".kwsssskwsssswk.",
        ".kwwwwwkwwwwwk..", ".kkkkkkkkkkkkk..", "..ggggggggggggg.")
TICK = ("..............r.", ".............rr.", "............rr..", "...........rr...", ".......r..rr....", ".......rrrr.....", "........rr......")
CROSS = (".........rr..rr.", "..........rrrr..", "...........rr...", "..........rrrr..", ".........rr..rr.")
INK = {"k": 0x000000, "w": 0xFFFFFF, "s": 0xC0C0C0, "g": 0x808080, "r": 0xC00000}


_asked = []


def empty(ctx, frame):
    """LibreOffice makes no status bar for the window without a document; Office's has one"""
    if frame is None or any(f == frame for f in _asked):
        return
    _asked.append(frame)

    def look():
        _asked.remove(frame)
        try:
            ctrl = frame.getController()
            if ctrl is not None and ctrl.getModel() is None and frame.LayoutManager.getElement(BAR) is None:
                frame.LayoutManager.createElement(BAR)
        except Exception as e:
            log("empty", type(e).__name__, e)
    ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", ctx).addCallback(_Later(look), None)


def palette():
    """Face, shadow, light and text in the colour scheme in use (Display Properties > Appearance); Windows Standard when there is none."""
    try:
        import paneless_scheme
        c = paneless_scheme.colors()
        return tuple(int(c[name][1:], 16) for name, _ in PARTS)
    except Exception:
        return tuple(standard for _, standard in PARTS)


def log(*a):
    print("paneless status:", *a, file=sys.stderr, flush=True)


class _Later(unohelper.Base, XCallback):
    def __init__(self, fn):
        self.fn = fn

    def notify(self, _data):
        try:
            self.fn()
        except Exception as e:
            log(type(e).__name__, e)


class _Commands(unohelper.Base, XStatusListener):
    def __init__(self, bar):
        self.bar = bar

    def statusChanged(self, ev):
        if self.bar:
            self.bar.state(ev.FeatureURL.Complete.partition(":")[2], ev.IsEnabled, ev.State)

    def disposing(self, _ev):                   # a command went away with its part of Office (a click into a text): ask for all of them again
        bar, self.bar = self.bar, None
        if bar and not bar.dead:
            bar.lost = True
            bar.soon()


class _Changes(unohelper.Base, XSelectionChangeListener, XModifyListener):
    def __init__(self, bar):
        self.bar = bar

    def selectionChanged(self, _ev):
        if self.bar:
            self.bar.changed()

    modified = selectionChanged

    def disposing(self, _ev):
        self.bar = None


class _Height(unohelper.Base, XWindowListener):
    def __init__(self, bar):
        self.bar = bar

    def windowResized(self, _ev):
        if not self.bar.dead and self.bar.window.getPosSize().Height != self.bar.tall_as():
            self.bar.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", self.bar.ctx).addCallback(_Later(self.bar.height), None)

    def windowMoved(self, _ev):
        pass

    windowShown = windowHidden = disposing = windowMoved


class _Keys(unohelper.Base, XKeyHandler):
    """Excel says Enter while a new value is typed and Edit while the old one is changed (F2 or a double click)"""
    typed = False                               # the last key was a letter or a digit

    def keyPressed(self, ev):
        c = getattr(ev.KeyChar, "value", "")
        self.typed = c >= " " and c != "\x7f" or ev.KeyCode == 1283           # 1283 = Backspace in com.sun.star.awt.Key
        return False

    def keyReleased(self, _ev):
        return False

    def disposing(self, _ev):
        pass


class Bar(unohelper.Base, XStatusbarController):
    def __init__(self, ctx, *args):             # Office hands the values over here; an error in here ends the whole program
        self.ctx, self.frame, self.item, self.app, self.ctrl, self.doc = ctx, None, None, None, None, None
        self.states, self.commands, self.changes, self.keys, self.listeners = {}, None, None, None, []
        self.texts, self.shown, self.pending, self.timer, self.dead = {}, None, False, None, False
        self.busy = False                       # asking the pointer for its page tells of a changed selection: that must not ask again
        self.line = None                        # (page, top of the line, its number)
        self.moved = True                       # the pointer went elsewhere or the text changed since it was asked last
        self.words, self.checked, self.last = {}, None, 0.0
        self.mode, self.keymap, self.breaks, self.metric = "Ready", None, None, None
        self.doubled, self.window, self.lost, self.sheets, self.tall, self.again = False, None, False, None, None, False
        try:
            import gi
            gi.require_version("Gdk", "3.0")
            from gi.repository import Gdk
            self.doubled = Gdk.Display.get_default().get_monitor(0).get_scale_factor() > 1
        except Exception as e:
            log("scale", type(e).__name__, e)
        if args:
            self.initialize(args)

    # ---- what Office calls ----
    def initialize(self, args):
        for a in args:
            if getattr(a, "Name", "") == "Frame":
                self.frame = a.Value
            elif getattr(a, "Name", "") == "ParentWindow":
                self.window = a.Value           # the bar itself
            elif getattr(a, "Name", "") == "StatusbarItem":
                self.item = a.Value
        try:
            self.soon()
            if self.window is not None:
                self.tall = _Height(self)
                self.window.addWindowListener(self.tall)
                self.height()
        except Exception as e:
            log(type(e).__name__, e)

    def tall_as(self):
        return paneless_layout.POWERPOINT if self.app == "powerpoint" else paneless_layout.BAR

    def height(self):
        """LibreOffice makes the bar higher than Office's"""
        try:
            if not self.dead and self.window is not None and self.window.getPosSize().Height != self.tall_as():
                self.window.setPosSize(0, 0, 0, self.tall_as(), 8)
                if self.frame is not None and self.frame.LayoutManager is not None:
                    self.frame.LayoutManager.doLayout()
        except Exception as e:
            log("height", type(e).__name__, e)

    def update(self):
        self.soon()

    def statusChanged(self, _ev):
        pass

    def disposing(self, _ev):
        self.dispose()

    def addEventListener(self, listener):
        self.listeners.append(listener)

    def removeEventListener(self, listener):
        if listener in self.listeners:
            self.listeners.remove(listener)

    def dispose(self):
        if self.dead:
            return
        self.dead = True
        self.unwatch()
        if self.sheets:
            self.sheets.close()
        if self.tall:
            try:
                self.window.removeWindowListener(self.tall)
            except Exception:
                pass
        self.frame = self.item = self.ctrl = self.doc = None

    def mouseButtonDown(self, ev):
        """The size grip in the corner"""
        try:
            r = self.item.ItemRect
            if ev.Buttons != 1 or ev.X < r.X + r.Width - GRIP or self.full():
                return False
            import gi
            gi.require_version("Gtk", "3.0")
            from gi.repository import Gdk, Gtk
            w = next(w for w in Gtk.Window.list_toplevels() if w.is_active())
            _screen, x, y = Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
            w.begin_resize_drag(Gdk.WindowEdge.SOUTH_EAST, 1, x, y, Gtk.get_current_event_time())
            return True
        except Exception as e:
            log("grip", type(e).__name__, e)
        return False

    def mouseMove(self, _ev):
        return False

    def mouseButtonUp(self, _ev):
        return False

    def click(self, _pos):
        pass

    def command(self, pos, _command, _mouse, _data):
        try:
            if self.app == "excel" and self.hit(pos) == "sum":
                self.functions(pos)
        except Exception as e:
            log("menu", type(e).__name__, e)

    def doubleClick(self, pos):
        try:
            name = self.hit(pos)
            if self.app == "word":
                if name in ("page", "at"):
                    self.run("GotoPage")
                elif name == "TRK":
                    self.run("TrackChanges")
                elif name == "EXT":
                    self.run("SelectionMode", SelectionMode=uno.Any("short", 0 if self.states.get("SelectionMode") else 1))
                elif name == "OVR":
                    self.run("InsertMode")
                elif name == "lang":
                    self.run("FontDialog")
                elif name == "book" and self.texts.get("book"):
                    self.run("SpellingAndGrammarDialog")
            elif self.app == "powerpoint" and name == "book" and self.texts.get("book"):
                self.run("SpellDialog")
            elif self.app == "powerpoint" and name == "design":
                self.run("PresentationLayout")
        except Exception as e:
            log("click", type(e).__name__, e)

    def paint(self, g, _rect, _style):
        """LibreOffice's place for the item leaves lines free above and below and six pixels at each side, so the bar itself is drawn on right after it"""
        try:
            self.draw(g, self.window.getPosSize().Width, -6, -2)
            if not self.again:
                self.again = True
                self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", self.ctx).addCallback(_Later(self.whole), None)
        except Exception as e:
            log("paint", type(e).__name__, e)

    def whole(self):
        self.again = False
        try:
            if not self.dead:
                self.draw(self.window.createGraphics(), self.window.getPosSize().Width, 0, 1)
        except Exception as e:
            log("paint", type(e).__name__, e)

    # ---- listening ----
    def soon(self, *_):
        if not self.pending and not self.dead and not self.busy:
            self.pending = True
            self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", self.ctx).addCallback(_Later(self.refresh), None)

    def changed(self):
        self.moved = True
        self.last = time.monotonic()
        self.soon()
        if self.timer is None and self.app in ("word", "powerpoint"):
            self.wait(1.0)

    def wait(self, seconds):
        self.timer = threading.Timer(seconds, self.fired)
        self.timer.daemon = True
        self.timer.start()

    def fired(self):
        left = 1.0 - (time.monotonic() - self.last)
        if self.dead:
            return
        if left > 0.05:
            self.wait(left)
            return
        self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", self.ctx).addCallback(_Later(self.spelling), None)

    def dispatcher(self, name):
        url = URL()
        url.Complete = ".uno:" + name
        url = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.URLTransformer", self.ctx).parseStrict(url)[1]
        return self.frame.queryDispatch(url, "", 0), url

    def run(self, name, **args):
        d, url = self.dispatcher(name)
        if d is not None:
            values = []
            for k, v in args.items():
                p = PropertyValue()
                p.Name, p.Value = k, v
                values.append(p)
            if values:                          # a value with a type of its own needs uno.invoke
                uno.invoke(d, "dispatch", (url, tuple(values)))
            else:
                d.dispatch(url, ())

    def watch(self):
        """The document may come after the bar: called at every refresh until there is one"""
        ctrl = self.frame.getController() if self.frame else None
        doc = ctrl.getModel() if ctrl else None
        if doc is not None and doc.supportsService("com.sun.star.chart2.ChartDocument") and doc.getParent() is not None:
            doc = doc.getParent()               # a chart that is open in the document: the bar stays the program's
            ctrl = doc.getCurrentController()
        if doc is None and self.doc is None:    # the window without a document: the bar of its program, empty
            self.app = {"Book": "excel", "Presentation": "powerpoint"}.get(last[0], "word")
            if self.app == "excel" and self.keymap is None:
                self.lights()
            self.height()
        if doc is None or self.ctrl is not None and ctrl == self.ctrl and not self.lost:
            return
        self.unwatch()
        self.lost = False
        self.ctrl, self.doc, self.line, self.checked, self.moved = ctrl, doc, None, None, True
        self.app = next((a for s, a in MODULES.items() if doc.supportsService(s)), None)
        self.height()
        if self.sheets:
            self.sheets.close()
        self.sheets = paneless_layout.Sheets(self.ctx, ctrl.getFrame() if ctrl is not None else self.frame, log) if self.app == "excel" else None
        self.commands, self.changes = _Commands(self), _Changes(self)
        for name in WATCH.get(self.app, ()):
            try:
                d, url = self.dispatcher(name)
                if d is not None:
                    d.addStatusListener(self.commands, url)
            except Exception as e:
                log(name, type(e).__name__, e)
        for what, add in ((ctrl, "addSelectionChangeListener"), (doc, "addModifyListener")):
            try:
                getattr(what, add)(self.changes)
            except Exception:
                pass
        if self.app == "excel":
            self.keys = _Keys()
            try:
                ctrl.addKeyHandler(self.keys)
            except Exception:
                pass
            self.lights()
        else:
            self.changed()

    def unwatch(self):
        for name in WATCH.get(self.app, ()) if self.commands and self.frame else ():
            try:
                d, url = self.dispatcher(name)
                if d is not None:
                    d.removeStatusListener(self.commands, url)
            except Exception:
                pass
        for what, remove, who in ((self.ctrl, "removeSelectionChangeListener", self.changes), (self.doc, "removeModifyListener", self.changes),
                                  (self.ctrl, "removeKeyHandler", self.keys)):
            try:
                if what is not None and who is not None:
                    getattr(what, remove)(who)
            except Exception:
                pass
        for l in (self.commands, self.changes):
            if l:
                l.bar = None
        if self.keymap:
            try:
                self.keymap[0].disconnect(self.keymap[1])
            except Exception:
                pass
            self.keymap = None
        self.commands = self.changes = self.keys = None

    def lights(self):
        """CAPS, NUM and SCRL are the lights of the keyboard"""
        try:
            import gi
            gi.require_version("Gdk", "3.0")
            from gi.repository import Gdk
            k = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
            self.keymap = (k, k.connect("state-changed", self.soon))
        except Exception as e:
            log("lights", type(e).__name__, e)

    def state(self, name, enabled, value):
        was = self.states.get(name)
        now = value if enabled else None
        if now is None and name in ("PageStatus", "LayoutStatus", "SpellOnline"):
            return                              # PowerPoint's notes say nothing about the slide: it is still the same one
        if name == "InsertMode" and self.app == "excel" and (was is None) != (now is None):
            self.mode = "Ready" if now is None else "Enter" if self.keys and self.keys.typed else "Edit"
        self.states[name] = now
        if was != now:                          # refresh() itself makes Office say the same again after 0.3 s: answering that never ended, and Office
            self.soon()                         # never got to its other commands (Undo stayed grey, the ruler stood in the wrong place)

    # ---- the texts ----
    def refresh(self):
        self.pending = False
        if self.dead:
            return
        self.watch()
        self.busy = True
        try:
            if self.doc is None and self.app != "excel":
                self.texts = {}
            else:
                {"word": self.word, "excel": self.excel, "powerpoint": self.powerpoint}.get(self.app, dict)()
        except Exception as e:
            log("refresh", type(e).__name__, e)
        finally:
            self.busy = False
        now = repr(sorted(self.texts.items()))
        if now != self.shown and self.item is not None:
            self.shown = now
            self.item.AccessibleName = " ".join(v if isinstance(v, str) else k for k, v in self.texts.items() if v)        # for Narrator
            self.item.repaint()

    def word(self):
        t = self.texts
        numbers = re.findall(r"\d+", (self.states.get("StatePageNumber") or ("",))[0])
        t["TRK"], t["OVR"] = bool(self.states.get("TrackChanges")), self.states.get("InsertMode") is False
        t["EXT"] = bool(self.states.get("SelectionMode"))
        lang = self.states.get("LanguageStatus")
        lang = lang[0] if isinstance(lang, tuple) and lang else lang if isinstance(lang, str) else ""
        t["lang"] = {"English (USA)": "English (U.S.)", "English (UK)": "English (U.K.)", "*": ""}.get(lang, lang)
        if (self.states.get("StatePageNumber") or ("",))[0].startswith("Pages"):       # several side by side: "Pages 1 and 2 of 4"
            numbers = numbers[:1] + numbers[-1:]
        if numbers and not self.moved:          # only scrolled: asking the pointer for its page would bring the view back to it
            t["page"], t["of"] = numbers[2 if len(numbers) > 2 else 0], "/".join((numbers * 2)[:2])
            return
        for k in ("page", "sec", "of", "at", "ln", "col"):
            t[k] = ""
        if not numbers:
            return
        if not hasattr(self.ctrl, "getViewCursor"):          # Print Preview has no pointer in the text
            t["page"], t["sec"], t["of"] = numbers[0], "1", "/".join((numbers * 2)[:1] + numbers[-1:])
            return
        self.moved = False
        cur = self.ctrl.getViewCursor()
        page, pages = cur.getPage(), self.ctrl.PageCount
        # "Page 5 of 9 (Page 3)": the number printed on the page, if the author changed it
        t["page"], t["of"] = numbers[2] if len(numbers) > 2 and int(numbers[0]) == page else str(page), "%d/%d" % (page, max(page, pages))
        t["sec"] = str(self.section(cur))
        self.place(cur, page)

    def section(self, cur):
        """Word's sections are LibreOffice's changes of the page style: how many begin before the pointer"""
        n = 1
        if self.breaks is None:
            self.breaks = []
            used = [s for s in self.doc.StyleFamilies.getByName("PageStyles") if s.isInUse()]
            if len(used) > 1 and self.doc.WordCount < 60000:
                e = self.doc.Text.createEnumeration()
                while e.hasMoreElements():
                    p = e.nextElement()
                    try:
                        if p.PageDescName:
                            self.breaks.append(p.getStart() if p.supportsService("com.sun.star.text.Paragraph") else p.getAnchor())
                    except Exception:
                        pass
        body = self.doc.Text
        first = True
        for b in self.breaks:
            try:
                if first and body.compareRegionStarts(b, body.getStart()) == 0:
                    continue                    # the first paragraph's own style is section 1
                if body.compareRegionStarts(b, cur.getStart()) >= 0:
                    n += 1
            except Exception:
                break
            finally:
                first = False
        return n

    def place(self, cur, page):
        pos = cur.getPosition()
        style = self.doc.StyleFamilies.getByName("PageStyles").getByName(cur.PageStyleName)
        top = pos.Y - (page - 1) * (style.Height + MARGIN) + style.TopMargin         # from the edge of the paper
        if not 0 <= top <= style.Height:
            return                              # pages of different sizes: Word leaves the numbers out while it does not know them
        self.texts["at"] = self.measure(top)
        seen = self.ctrl.getViewData().split(";")
        zoom, left, up = int(seen[2]), int(seen[3]) * 2540 / 1440, int(seen[4]) * 2540 / 1440       # the view is in twips
        info = self.frame.getComponentWindow().getInfo()
        unit = info.PixelPerMeterX / 100000 * zoom / 100
        x0, y0 = style.LeftMargin + MARGIN, style.TopMargin + MARGIN

        def at(x, y):
            return self.ctrl.createTextRangeByPixelPosition(Point(round((x + x0 - left) * unit), round((y + y0 - up) * unit)))

        def same(a, b):
            try:
                return a.getText().compareRegionStarts(a, b) == 0
            except Exception:
                return False                    # another cell or frame

        # Col: the letters from the beginning of the line
        try:
            k = cur.getText().createTextCursorByRange(at(-100, pos.Y + 100))
            k.gotoRange(cur.getEnd() if cur.isCollapsed() else cur.getStart(), True)
            s = k.getString()
            if "\n" in s.rstrip("\n") or "\r" in s:
                raise ValueError
        except Exception:                       # a table or columns: from the beginning of the paragraph
            k = cur.getText().createTextCursorByRange(cur.getStart())
            k.gotoStartOfParagraph(True)
            s = k.getString().rpartition("\n")[2]
        self.texts["col"] = str(len(s.strip("\n")) + 1)
        # Ln: the lines from the top of the page; from the last known line on if it is the same page
        if self.line and self.line[0] == page:
            if self.line[1] != pos.Y:
                a, b = sorted((self.line[1], pos.Y))
                n = self.count(at, same, pos.X, a, b)
                self.line = (page, pos.Y, max(1, self.line[2] + (n if pos.Y > self.line[1] else -n)))
        else:
            head = (page - 1) * (style.Height + MARGIN)
            self.line = (page, pos.Y, 1 + self.count(at, same, pos.X, head, pos.Y))
        if abs(pos.Y - (page - 1) * (style.Height + MARGIN)) < 60:
            self.line = (page, pos.Y, 1)
        self.texts["ln"] = str(self.line[2])

    @staticmethod
    def count(at, same, x, a, b):
        """How many lines lie between two heights: the text under a point that moves down in steps smaller than a line"""
        n, y, was = 0, a + 60, at(x, a + 60)
        while y < b + 60:
            y = min(y + 200, b + 60)
            now = at(x, y)
            if not same(was, now):
                n, was = n + 1, now
        return n

    def measure(self, mm100):
        if self.metric is None:
            try:
                p = PropertyValue()
                p.Name, p.Value = "nodepath", "/org.openoffice.Office.Writer/Layout/Other"
                unit = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.configuration.ConfigurationProvider", self.ctx) \
                    .createInstanceWithArguments("com.sun.star.configuration.ConfigurationAccess", (p,)).MeasureUnit
            except Exception:
                unit = 8
            self.metric = unit
        mark, size = {1: (" mm", 100), 2: (" cm", 1000), 6: (" pt", 2540 / 72), 7: (" pi", 2540 / 6)}.get(self.metric, ('"', 2540))
        return ("%.1f" % (mm100 / size)).removesuffix(".0") + mark

    def excel(self):
        t = self.texts
        s = self.states.get("StateTableCell")
        if isinstance(s, tuple):
            s = next((p.Value for p in s if p.Name == "Value"), "")
        t["sum"] = re.sub(r"\s*:\s+", "=", re.sub(r"\bCount:", "Count Nums:", s or "").replace("CountA:", "Count:")).replace("; ", "  ")
        t["mode"], t["EXT"] = self.mode, bool(self.states.get("StatusSelectionMode"))
        t["OVR"] = self.states.get("InsertMode") is False
        t["FIX"] = False
        if self.keymap:
            k = self.keymap[0]
            t["CAPS"], t["NUM"], t["SCRL"] = k.get_caps_lock_state(), k.get_num_lock_state(), k.get_scroll_lock_state()
        if self.ctrl is None:
            return
        if not hasattr(self.ctrl, "getSelection"):           # Print Preview has no cells
            n = re.findall(r"\d+", self.states.get("StatusDocPos") or "")
            t["mode"], t["sum"] = "Preview: Page %s of %s" % tuple(n[:2]) if len(n) > 1 else "Preview", ""
            return
        cells = self.ctrl.getSelection()
        try:                                    # one cell alone has no sum in Excel
            a = cells.getRangeAddress()
            if a.StartColumn == a.EndColumn and a.StartRow == a.EndRow:
                t["sum"] = ""
        except Exception:
            pass

    def powerpoint(self):
        t = self.texts
        view = next((n for c, n in (("DiaMode", "Slide Sorter"), ("OutlineMode", "Outline"), ("SlideMasterPage", "Slide Master"))
                     if self.states.get(c) is True), None)
        t["slide"] = view or self.states.get("PageStatus") or ""
        name = self.states.get("LayoutStatus") or ""
        t["design"] = "Default Design" if name == "Default" else name

    # ---- the book: a tick when every word is known, a cross when one is not ----
    def spelling(self):
        self.timer = None
        if self.dead or self.doc is None:
            return
        self.breaks = None
        try:
            if self.app == "word":
                text = self.doc.Text.getString()
            else:
                text = "\n".join(s.getString() for i in range(self.doc.DrawPages.Count) for s in self.doc.DrawPages.getByIndex(i)
                                 if hasattr(s, "getString") and not getattr(s, "IsEmptyPresentationObject", False))
            key = (hash(text), bool(self.states.get("SpellOnline")))
            if key != self.checked:
                self.checked = key
                self.texts["book"] = self.verdict(text)
        except Exception as e:
            log("spelling", type(e).__name__, e)
        self.soon()

    def verdict(self, text):
        found = set(re.findall(r"[^\W\d_]+(?:['\u2019][^\W\d_]+)*", text))
        if not found:
            return ""
        if not self.states.get("SpellOnline"):
            return "plain"
        speller = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.linguistic2.LinguServiceManager", self.ctx).getSpellChecker()
        try:
            locale = self.doc.CharLocale
        except Exception:
            locale = self.doc.StyleFamilies.getByName("graphics").getByName("standard").CharLocale
        # isValid() exists twice, with a Locale and with Windows' number of the language: Python always gets the second one
        name = "%s_%s" % (locale.Language, locale.Country)
        number = next((n for n, l in _locale.windows_locale.items() if l == name), None)
        if number is None or not speller.hasLanguage(number):
            return "plain"
        left = 300                              # words asked at a time, so that a long document never stops the typing
        bad = False
        for w in found:
            ok = self.words.get(w)
            if ok is None:
                if not left:
                    self.checked = None
                    self.wait(0.2)
                    break
                left -= 1
                ok = self.words[w] = speller.isValid(w, number, ())
            bad = bad or not ok
        return "cross" if bad else "tick"

    # ---- Excel's list of functions ----
    def functions(self, pos):
        names = ((0, "~None"), (1, "~Average"), (3, "~Count"), (2, "C~ount Nums"), (4, "~Max"), (5, "M~in"), (9, "~Sum"))
        now = self.states.get("StatusBarFunc") or 512
        menu = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.PopupMenu", self.ctx)
        for i, (_n, label) in enumerate(names):
            menu.insertItem(i + 1, label, 9, i)
            menu.checkItem(i + 1, now == (1 << _n if _n else 0))
        choice = menu.execute(self.window or self.frame.getContainerWindow(), uno.createUnoStruct("com.sun.star.awt.Rectangle", pos.X, pos.Y, 1, 1), 0)
        if choice:
            n = names[choice - 1][0]
            self.run("StatusBarFunc", StatusBarFunc=uno.Any("unsigned long", 1 << n if n else 0))

    # ---- drawing ----
    def full(self):
        try:
            return (self.ctrl.getFrame() if self.ctrl is not None else self.frame).getContainerWindow().IsMaximized     # an opened chart has a frame inside it
        except Exception:
            return True

    def boxes(self, width):
        if self.app == "excel":
            return [(n, width - right + 17 * self.full(), w) for n, right, w in EXCEL]
        return [(n, x, w) for n, x, w in (WORD if self.app == "word" else PPT if self.app == "powerpoint" else ())]

    def hit(self, pos):
        r = self.item.ItemRect                  # the boxes count from the bar's own edge
        return next((n for n, x, w in self.boxes(r.X + r.Width) if x <= pos.X < x + w), None)

    def draw(self, g, width, x0, y0):
        FACE, SHADOW, LIGHT, BLACK = palette()

        def fill(x, y, w, h, colour):
            g.setLineColor(colour)
            g.setFillColor(colour)
            g.drawRect(x0 + x, y0 + y, w, h)

        ppt = self.app == "powerpoint"
        fill(0, -1, width, self.tall_as(), FACE)
        if ppt:
            fill(0, -1, width, 1, SHADOW)
        else:
            fill(0, 0, width, 1, LIGHT)
        d = FontDescriptor()
        d.Name, d.Height = "Tahoma", 11
        font = g.getDevice().getFont(d)
        g.setFont(font)
        top = 3
        t = self.texts

        def advance(c):
            return int(WIDTHS[ord(c) - 32], 16) if " " <= c <= "~" else font.getCharWidth(c)

        def text(x, s, colour=BLACK, dy=0):
            if not s:
                return
            g.setTextColor(colour)
            if self.doubled:                    # at twice the size the letters have widths of their own
                g.drawText(x0 + x, y0 + top + 4 + dy, s)
                return
            for c in s:                         # letter by letter in whole pixels, as Windows sets its text
                g.drawText(x0 + x, y0 + top + 4 + dy, c)
                x += advance(c)

        def wide(s):
            return font.getStringWidth(s) if self.doubled else sum(map(advance, s))

        boxes = self.boxes(width)
        if self.app == "excel":
            line = width - 387 + 17 * self.full()
            fill(line, 2, 1, 18, SHADOW)
            fill(line + 1, 2, 1, 18, LIGHT)
            text(6, t.get("mode"))
        for name, x, w in boxes:
            room = width - (5 if self.full() else GRIP)
            left = x
            if x < 0 or x >= room:
                continue
            fill(x, top, min(w, room - x), 1, SHADOW)
            fill(x, top, 1, 17 + ppt, SHADOW)
            fill(x, top + 16 + ppt, min(w, room - x), 1, LIGHT)
            if x + w <= room:
                fill(x + w - 1, top, 1, 17 + ppt, LIGHT)
            elif name == "book":
                continue                        # half a box stays empty
            if name in ("REC", "TRK", "EXT", "OVR") and self.app == "word":
                at = left + (4 if name == "REC" else 2)
                if t.get(name):
                    text(at, name)
                else:
                    text(at + 1, name, LIGHT, 1)
                    text(at, name, SHADOW)
            elif name in ("EXT", "CAPS", "NUM", "SCRL", "OVR", "FIX"):
                if t.get(name):
                    text(left + (w - wide(name)) // 2, name)
            elif name == "sum":
                text(left + 4, t.get("sum"))
            elif name in ("slide", "design"):
                s = t.get(name) or ""
                text(left + max(3, (w - wide(s) + x - left) // 2), s)
            elif name == "page" and t.get("page"):
                text(left + 6, "Page  " + t["page"])
                text(left + 74, "Sec  " + t["sec"])
                text(left + 149, t["of"])
            elif name == "at" and t.get("at"):
                text(left + 4, "At  " + t["at"])
                text(left + 67, "Ln  " + t["ln"])
                text(left + 110, "Col  " + t["col"])
            elif name == "lang" and t.get("lang"):
                s = t["lang"]
                while s and wide(s) > w - 5:
                    s = s[:-1]
                text(left + 3, s)
            elif name == "book" and t.get("book"):
                left = x + (w - 16) // 2
                for rows, dy in ((BOOK, 4),) + (((TICK, 3),) if t["book"] == "tick" else ((CROSS, 7),) if t["book"] == "cross" else ()):
                    for j, row in enumerate(rows):
                        for m in re.finditer(r"([a-z])\1*", row):
                            fill(left + m.start(), top + dy + j, len(m.group()), 1, INK[m.group(1)])
        if not self.full():
            for i in range(12):                 # three grooves: white, two grey, one free
                for j in range(12 - i):
                    c = (LIGHT, SHADOW, SHADOW, None)[j % 4]
                    if c is not None:
                        fill(width - 12 + i + j, top + 16 - i, 1, 1, c)
