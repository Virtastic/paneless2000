# Print Preview as Word and Excel 2000 have it; PowerPoint 2000 has none.
# Word: not LibreOffice's preview, which shows neither rulers nor a pointer in the text, but the ordinary page view, made small enough for whole pages, without
# marks and grid lines, below Word's Print Preview toolbar.  So the text can be edited there, as in Word.
# Excel: LibreOffice's preview of the sheet without its menu bar and toolbars, under Excel's one row of buttons.
# Both rows are GTK widgets of ours between the menu bar and LibreOffice's window (paneless_previewart.py paints Word's), so nothing of them gets into the profile;
# the toolbars are taken down and put back without LibreOffice writing that down.  An error in here must never get back to LibreOffice.
import re

import uno
import unohelper
from com.sun.star.awt import XKeyHandler
from com.sun.star.beans import PropertyValue
from com.sun.star.frame import (FeatureStateEvent, XDispatchProviderInterceptor, XFrameActionListener, XInterceptorInfo, XLayoutManagerListener, XNotifyingDispatch,
                                XStatusListener)
from com.sun.star.frame.LayoutManagerEvents import UIELEMENT_VISIBLE

from paneless_options import first_thread
from paneless_previewart import LEAST, TALL, TOP, List, Note, Pages, Row, cursor, log, safe

BAR = "private:resource/toolbar/"
MENU = "private:resource/menubar/menubar"
STATUS = "private:resource/statusbar/statusbar"
GAP = 284                                       # LibreOffice's grey around a page (1/1440 inch)
OUT = (".uno:BrowseView", ".uno:PrintLayout")                                  # another view ends the preview
KEYS = {1024: "Down", 1025: "Up", 1026: "Left", 1027: "Right", 1028: "Home", 1029: "End", 1030: "Page_Up", 1031: "Page_Down", 1280: "Return", 1281: "Escape"}   # com.sun.star.awt.Key
KEYS.update((512 + i, chr(97 + i)) for i in range(26))
_on = []                                        # the windows that show a preview now
_frames = []


def of(frame):
    return next((p for p in _on if p.frame == frame), None)


def again(_model):
    """writes the title bar anew; paneless_titles.py puts its own function here"""


def title(frame, text):
    """what stands in the title bar of a document (paneless_titles.py): Document1 (Preview) - Microsoft Word"""
    p = of(frame)
    return text.replace(" - Microsoft Word", " (Preview) - Microsoft Word") if p is not None and p.app == "word" else text


def pvs(**k):
    out = []
    for n, v in k.items():
        p = PropertyValue()
        p.Name, p.Value = n.replace("_", "."), v
        out.append(p)
    return tuple(out)


def program(frame):
    try:
        m = frame.getController().getModel()
        return next((a for a, s in (("word", "text.TextDocument"), ("excel", "sheet.SpreadsheetDocument"), ("powerpoint", "presentation.PresentationDocument"))
                     if m.supportsService("com.sun.star." + s)), None)
    except Exception:
        return None


def next_turn(fn):
    """when GTK is back in its loop, but before it draws"""
    from gi.repository import GLib
    GLib.idle_add(lambda: safe(fn)() and False, priority=GLib.PRIORITY_HIGH)


def window_of(frame):
    """GTK's window of a frame"""
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    tops = [t for t in Gtk.Window.list_toplevels() if t.get_window() is not None and t.get_mapped() and isinstance(t.get_child(), Gtk.Grid)]
    try:
        gi.require_version("GdkX11", "3.0")
        from gi.repository import GdkX11
        x = frame.getContainerWindow().getWindowHandle(uno.ByteSequence(b""), 6).WindowHandle              # 6: an X11 window
        top = next((t for t in tops if GdkX11.X11Window.get_xid(t.get_window()) == x), None)
    except Exception as e:
        log("window", type(e).__name__, e)
        top = None
    return top or next(t for t in tops if t.is_active())


class Hear(unohelper.Base, XStatusListener):
    """what LibreOffice says of one of its commands"""
    def __init__(self, ctx, frame, name, tell=None):
        self.tell, self.on, self.now, self.real = tell, False, None, None
        u = uno.createUnoStruct("com.sun.star.util.URL")
        u.Complete = ".uno:" + name
        self.url = ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.URLTransformer", ctx).parseStrict(u)[1]
        self.real = frame.queryDispatch(self.url, "", 0)
        if self.real is not None:
            self.real.addStatusListener(self, self.url)

    @safe
    def statusChanged(self, ev):
        self.on, self.now = ev.IsEnabled, ev.State
        if self.tell:
            self.tell()

    def close(self):
        self.tell = None
        try:
            if self.real is not None:
                self.real.removeStatusListener(self, self.url)
        except Exception:
            pass
        self.real = None

    def disposing(self, _ev):
        self.real = None


class Watch(unohelper.Base, XFrameActionListener, XLayoutManagerListener, XKeyHandler):
    """LibreOffice's news for one preview"""
    def __init__(self, p):
        self.p, self.names = p, []

    def frameAction(self, _ev):
        p = self.p
        if p is not None and not p.busy:
            next_turn(p.look)

    def layoutEvent(self, _src, what, info):
        """a click into a table or the like makes LibreOffice put up its toolbars again: all together, the status bar with them.  One that comes
        alone was picked by the user (View > Toolbars) and may stay"""
        p = self.p
        if p is None or p.busy or what != UIELEMENT_VISIBLE:
            return
        try:
            self.names.append(str(info))
            if len(self.names) == 1:
                next_turn(self.sort)
        except Exception as e:
            log("layout", type(e).__name__, e)

    @safe
    def sort(self):
        names, self.names = self.names, []
        p = self.p
        if p is None or p.busy:
            return
        if STATUS in names or p.app == "excel":                 # Excel's preview has no menu to pick one from
            p.bare()
        else:
            p.picked.update(n for n in names if n.startswith(BAR))
            p.resized()

    def keyPressed(self, ev):
        try:
            if self.p is None:
                return False
            name = KEYS.get(ev.KeyCode)
            return name is not None and bool(self.p.key(name, bool(ev.Modifiers & 2), bool(ev.Modifiers & 4), bool(ev.Modifiers & 1)))
        except Exception as e:
            log("key", type(e).__name__, e)
            return False

    def keyReleased(self, _ev):
        return False

    def disposing(self, ev):
        p = self.p
        if p is not None and ev.Source == p.frame:
            p.gone()


class Preview:
    app = ""

    def __init__(self, handler, frame):
        self.ctx, self.frame, self.busy, self.picked, self.ears, self.links, self.row = handler.ctx, frame, True, set(), {}, [], None
        self.lm, self.ctrl = frame.LayoutManager, frame.getController()

    # -- LibreOffice's parts
    def run(self, name, **args):
        u = uno.createUnoStruct("com.sun.star.util.URL")
        u.Complete = ".uno:" + name
        u = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.URLTransformer", self.ctx).parseStrict(u)[1]
        d = self.frame.queryDispatch(u, "", 0)
        if d is not None:
            uno.invoke(d, "dispatch", (u, uno.Any("[]com.sun.star.beans.PropertyValue", pvs(**args))))

    def bars(self):
        return [e.ResourceURL for e in self.lm.Elements if e.ResourceURL.startswith(BAR) and self.lm.isElementVisible(e.ResourceURL)]

    def bare(self):
        """no toolbar but those that the user has asked for since"""
        was, self.busy = self.busy, True
        self.lm.lock()
        try:
            for b in self.bars():
                if b not in self.picked:
                    self.lm.destroyElement(b)
        finally:
            self.lm.unlock()
            self.busy = was

    def dress(self):
        """the toolbars of before"""
        self.lm.lock()
        try:
            for b in self.bars():
                if b in self.picked and b not in self.had:
                    self.lm.hideElement(b)
            for b in self.had:
                if not self.lm.isElementVisible(b):
                    self.lm.createElement(b)
                    self.lm.showElement(b)
        finally:
            self.lm.unlock()

    def say(self, text, app):
        tk = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.Toolkit", self.ctx)
        tk.createMessageBox(self.frame.getContainerWindow(), uno.Enum("com.sun.star.awt.MessageBoxType", "WARNINGBOX"), 1, app, text).execute()

    # -- GTK's
    def window(self):
        """GTK's window of this frame, the table in it and LibreOffice's own part of that"""
        self.top = window_of(self.frame)
        self.grid = self.top.get_child()
        from gi.repository import Gtk
        self.inside = next(w for w in self.grid.get_children() if isinstance(w, Gtk.EventBox) and w.get_name() != "paneless-preview")

    def put(self, row):
        self.row = row
        at = self.grid.child_get_property(self.inside, "top-attach")
        self.grid.insert_row(at)
        self.grid.attach(row, 0, at, self.grid.child_get_property(self.inside, "width"), 1)
        row.show_all()

    def link(self, what, signal, fn):
        self.links.append((what, what.connect(signal, safe(fn))))

    def slider(self, upright=True):
        """the scroll bar of the page that is shown now"""
        from gi.repository import Gtk
        found = []

        def walk(w):
            if isinstance(w, Gtk.Scrollbar) and w.get_mapped() and w.get_name() != "paneless-preview" and (w.get_orientation() == Gtk.Orientation.VERTICAL) == upright:
                found.append(w)
            elif isinstance(w, Gtk.Container):
                w.forall(walk)
        walk(self.inside)
        return max(found, key=lambda w: w.get_allocated_height() + w.get_allocated_width()).get_adjustment() if found else None

    def scroll(self, by=None, to=None, upright=True):
        a = self.slider(upright)
        if a is None:
            return False
        old = a.get_value()
        a.set_value(max(a.get_lower(), min(a.get_upper() - a.get_page_size(), to if to is not None else old + by)))
        return a.get_value() != old

    # -- in and out
    def listen(self):
        w = self.ear = Watch(self)
        self.frame.addFrameActionListener(w)
        self.lm.addLayoutManagerEventListener(w)
        self.ctrl.addKeyHandler(w)

    def deaf(self):
        w, self.ear = getattr(self, "ear", None), None
        if w is not None:
            w.p = None
            for f in (lambda: self.frame.removeFrameActionListener(w), lambda: self.lm.removeLayoutManagerEventListener(w), lambda: self.ctrl.removeKeyHandler(w)):
                try:
                    f()
                except Exception:
                    pass
        for e in self.ears.values():
            e.close()
        self.ears = {}
        for what, n in self.links:
            try:
                what.disconnect(n)
            except Exception:
                pass
        self.links = []

    def off(self):
        """the row goes, and everything that listens"""
        if self in _on:
            _on.remove(self)
        self.deaf()
        if self.row is not None:
            row, self.row = self.row, None
            try:
                row.destroy()
            except Exception as e:
                log("row", type(e).__name__, e)

    def gone(self):
        """the window was closed"""
        self.busy = True
        safe(self.off)()

    def retitle(self):
        try:
            again(self.ctrl.getModel())
        except Exception as e:
            log("title", type(e).__name__, e)

    def look(self):
        pass

    def resized(self):
        """a toolbar more: the pages have less room"""

    def key(self, name, ctrl, alt, shift):
        return False


# ---- Excel

class Excel(Preview):
    app = "excel"
    BUTTONS = (("next", "_Next"), ("previous", "_Previous"), ("zoom", "_Zoom"), ("print", "Prin_t..."), ("setup", "_Setup..."), ("margins", "_Margins"),
               ("breaks", "Page Break Pre_view"), ("close", "_Close"), ("help", "_Help"))
    LETTERS = {"n": "next", "p": "previous", "z": "zoom", "t": "print", "s": "setup", "m": "margins", "v": "breaks", "c": "close", "h": "help"}

    def cells(self):
        return hasattr(self.frame.getController(), "ActiveSheet")

    def when(self, ready, then, tries=300):
        """LibreOffice changes the view after its command has come back"""
        from gi.repository import GLib

        @safe
        def ask():
            nonlocal tries
            tries -= 1
            if not ready() and tries > 0:
                return True
            then()
            return False
        GLib.timeout_add(5, ask)

    def start(self, real, url):
        self.window()
        one = Hear(self.ctx, self.frame, "PagebreakMode")
        self.in_breaks = one.now is True
        one.close()
        try:
            style = self.ctrl.getModel().StyleFamilies.getByName("PageStyles").getByName(self.ctrl.ActiveSheet.PageStyle)
            self.paper = style.Width * 96 / 2540, style.Height * 96 / 2540
        except Exception:
            self.paper = 816, 1056
        self.had, self.down = self.bars(), None
        self.glass = cursor(True), cursor(False)
        self.lm.lock()                                          # until the row is there: nothing of LibreOffice's preview is seen
        _on.append(self)
        try:
            real.dispatch(url, ())
        except Exception:
            _on.remove(self)
            self.lm.unlock()
            raise
        self.when(lambda: not self.cells() and self.pages() is not None, self.started)

    def started(self):
        try:
            self.ctrl, pages = self.frame.getController(), self.pages()
            if self.cells() or not pages or not pages[1]:
                self.nothing = bool(pages) and not self.cells()
                self.end(lambda: self.nothing and self.say("Microsoft Excel did not find anything to print.", "Microsoft Excel"))
                return
            self.bare()
            self.lm.hideElement(MENU)
            self.put(self.make())
        finally:
            self.lm.unlock()
        for n in ("NextPage", "PreviousPage", "StatusDocPos"):
            self.ears[n] = Hear(self.ctx, self.frame, n, self.fresh)
        self.listen()
        self.lines = False
        self.link(self.inside, "size-allocate", lambda *_: self.later(self.roll))
        self.link(self.inside, "event", self.event)
        self.busy = False
        self.bare()
        self.fresh()
        self.focus("next")

    def make(self):
        from gi.repository import Gtk
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.set_name("paneless-preview")
        css = Gtk.CssProvider()
        css.load_from_data(b"box { padding: 3px 5px; } button { min-width: 38px; min-height: 0; padding: 0 5px; margin: 0; }")
        box.get_style_context().add_provider(css, 900)
        self.buttons = {}
        for name, text in self.BUTTONS:
            if name == "breaks" and self.in_breaks:
                text = "Normal _View"
            b, l = Gtk.Button(), Gtk.Label()
            l.set_markup(re.sub("_(.)", r"<u>\1</u>", text))           # always underlined, as in Excel; the letters are read in key()
            b.add(l)
            b.get_accessible().set_name(text.replace("_", ""))
            b.get_style_context().add_class("paneless-button")
            b.connect("focus-in-event", self.ring)
            b.get_style_context().add_provider(css, 900)
            b.set_size_request(-1, 22)
            b.connect("clicked", lambda _b, n=name: self.later(lambda: self.do(n)))
            b.connect("key-press-event", self.pressed)
            box.pack_start(b, False, False, 0)
            self.buttons[name] = b
        return box

    def ring(self, b, _ev):
        """the button that was used last keeps the black frame"""
        for o in self.buttons.values():
            (o.get_style_context().add_class if o is b else o.get_style_context().remove_class)("default")
        return False

    def later(self, fn):
        from gi.repository import GLib
        GLib.idle_add(lambda: safe(fn)() and False)

    def pages(self):
        """(this page, all pages), from LibreOffice's "Page 1 / 3" """
        e = self.ears.get("StatusDocPos")
        one = e or Hear(self.ctx, self.frame, "StatusDocPos")
        n = [int(x) for x in re.findall(r"\d+", str(one.now or ""))]
        if e is None:
            one.close()
        return (n[0], n[1]) if len(n) > 1 else None

    def whole(self):
        """the whole page is shown"""
        return self.slider() is None

    def fresh(self):
        if self.row is None:
            return
        for name, n in (("next", "NextPage"), ("previous", "PreviousPage")):
            b = self.buttons[name]
            if n in self.ears and b.get_sensitive() != self.ears[n].on:
                had = b.has_focus()
                b.set_sensitive(self.ears[n].on)
                if had and not self.ears[n].on:
                    self.focus("previous" if name == "next" else "next")
        self.roll()

    def roll(self):
        """Excel's scroll bar goes through the pages while they are shown whole; LibreOffice has none then"""
        from gi.repository import Gtk
        if self.row is None or not self.inside.get_children():
            return
        fixed, pages = self.inside.get_children()[0], self.pages()
        bar = getattr(self, "bar", None)
        if bar is None:
            bar = self.bar = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=Gtk.Adjustment(value=1, lower=1, upper=2, step_increment=1, page_increment=1, page_size=1))
            bar.set_name("paneless-preview")
            fixed.put(bar, 0, 0)
            bar.get_adjustment().connect("value-changed", safe(self.rolled))
        if pages is None or not self.whole():
            bar.hide()
            return
        r = self.frame.getComponentWindow().getPosSize()
        x, y, h = (r.X + r.Width) - 16, r.Y, r.Height
        if (x, y, h) != getattr(self, "bar_at", None):
            self.bar_at = x, y, h
            bar.set_size_request(16, h)
            fixed.move(bar, x, y)
        a = bar.get_adjustment()
        self.rolling = True
        a.configure(pages[0], 1, pages[1] + 1, 1, 1, 1)
        self.rolling = False
        bar.show()

    def rolled(self, a):
        if self.rolling:
            return
        want = int(round(a.get_value()))
        self.later(lambda: self.turn(want))

    def turn(self, want):
        for _ in range(2000):
            now = self.pages()
            if now is None or now[0] == want or not self.step(1 if want > now[0] else -1):
                break
        self.roll()

    def step(self, by):
        n = "NextPage" if by > 0 else "PreviousPage"
        if not self.ears[n].on:
            return False
        was = self.pages()
        self.run(n)
        for e in ("StatusDocPos", "NextPage", "PreviousPage"):          # LibreOffice tells of the new page a moment later
            old = self.ears[e]
            self.ears[e] = Hear(self.ctx, self.frame, e, self.fresh)
            old.close()
        self.fresh()
        return self.pages() != was

    def focus(self, name):
        for n in (name, "close"):
            if self.buttons[n].get_sensitive():
                self.buttons[n].grab_focus()
                self.top.set_focus_visible(True)
                return

    def pressed(self, _b, ev):
        from gi.repository import Gdk
        try:
            s = ev.state
            name = Gdk.keyval_name(Gdk.keyval_to_lower(ev.keyval)) or ""
            if name in ("Return", "KP_Enter", "space"):
                return False
            return bool(self.key(name.replace("KP_", ""), bool(s & Gdk.ModifierType.CONTROL_MASK), bool(s & Gdk.ModifierType.MOD1_MASK), bool(s & Gdk.ModifierType.SHIFT_MASK)))
        except Exception as e:
            log("key", type(e).__name__, e)
            return False

    def key(self, name, ctrl, alt, shift):
        if name in self.LETTERS and not ctrl:
            b = self.buttons[self.LETTERS[name]]
            if b.get_sensitive():
                self.later(lambda: self.do(self.LETTERS[name]))
            return True
        if alt:
            return False
        if name == "Escape":
            self.later(self.leave)
            return True
        if name in ("Page_Down", "Next", "Page_Up", "Prior"):
            by = 1 if name in ("Page_Down", "Next") else -1
            self.later(lambda: self.whole() and self.step(by) or not self.whole() and (self.scroll(by * self.slider().get_page_size()) or self.step(by)))
            return True
        if name in ("Home", "End") or ctrl and name in ("Up", "Left", "Down", "Right"):
            self.later(lambda: self.turn(1 if name in ("Home", "Up", "Left") else 10 ** 6))
            return True
        if name in ("Up", "Down", "Left", "Right"):
            by = 1 if name in ("Down", "Right") else -1

            def go():
                if self.whole():
                    self.step(by)
                else:
                    a = self.slider(name in ("Up", "Down"))
                    if a is not None:
                        self.scroll(by * a.get_page_size() / 10, upright=name in ("Up", "Down"))
            self.later(go)
            return True
        if name == "Return":
            self.later(lambda: self.do(next((n for n, b in self.buttons.items() if b.has_focus()), "next")))
            return True
        return False

    def do(self, name):
        if self.row is None or self.busy:
            return
        if self.buttons[name].get_sensitive():
            self.buttons[name].grab_focus()
        if name == "next":
            self.step(1)
        elif name == "previous":
            self.step(-1)
        elif name == "zoom":
            self.zoom()
        elif name == "print":
            self.leave(lambda: self.run("Print"))
        elif name == "setup":
            self.run("PageFormatDialog")
        elif name == "margins":
            self.lines = not self.lines
            self.run("Margins")
        elif name == "breaks":
            self.leave(lambda: self.run("NormalViewMode" if self.in_breaks else "PagebreakMode"))
        elif name == "close":
            self.leave()
        elif name == "help":
            self.run("HelpIndex")

    def spot(self, x, y):
        """where on the page a point of the window is, in parts of its width and height; None beside it"""
        r = self.frame.getComponentWindow().getPosSize()
        z = Hear(self.ctx, self.frame, "Zoom")
        size = next((p.Value for p in z.now if p.Name == "Value"), 100) / 100 if isinstance(z.now, tuple) else 1
        z.close()
        out = []
        for at, room, paper, upright in ((x - r.X, r.Width, self.paper[0] * size, False), (y - r.Y, r.Height, self.paper[1] * size, True)):
            if not 0 <= at < room - 16:
                return None
            a = self.slider(upright)
            part = (at - (room - 16 - paper) / 2) / paper if a is None or paper < room else 0.5
            if not 0 <= part <= 1:
                return None
            out.append(part)
        return out

    def event(self, w, ev):
        """a click on the page is Zoom at that place; LibreOffice still gets it, for the lines of Margins are drawn with the mouse"""
        from gi.repository import Gdk
        t = ev.type
        if self.busy or ev.any.window != w.get_window():
            return False
        if t == Gdk.EventType.MOTION_NOTIFY and self.down is None:
            on = not self.lines and self.spot(ev.motion.x, ev.motion.y) is not None
            w.get_window().set_cursor(self.glass[0 if self.whole() else 1] if on else None)
        elif t == Gdk.EventType.BUTTON_PRESS and ev.button.button == 1:
            self.down = ev.button.x, ev.button.y
        elif t == Gdk.EventType.BUTTON_RELEASE and self.down is not None:
            (x, y), self.down = self.down, None
            if abs(ev.button.x - x) < 3 and abs(ev.button.y - y) < 3:
                at = self.spot(x, y)
                if at is not None:
                    self.later(lambda: self.zoom(at))
            self.later(lambda: self.focus("zoom"))
        return False

    def zoom(self, at=None):
        self.inside.get_window().set_cursor(None)
        if at and self.whole():
            from gi.repository import GLib

            def go():
                for part, upright in zip(at, (False, True)):
                    a = self.slider(upright)
                    if a is not None:
                        self.scroll(to=a.get_lower() + part * (a.get_upper() - a.get_lower()) - a.get_page_size() / 2, upright=upright)
            GLib.timeout_add(120, lambda: safe(go)() and False)
        if self.whole():
            self.run("Zoom", Zoom_Value=100, Zoom_ValueSet=uno.Any("short", 28703), Zoom_Type=uno.Any("short", 0))
        else:
            self.run("Zoom", Zoom_Value=100, Zoom_ValueSet=uno.Any("short", 28703), Zoom_Type=uno.Any("short", 2))
        self.later(self.roll)

    # -- the way out
    def leave(self, then=None):
        if self.busy:
            return
        self.busy = True
        self.end(then)

    def end(self, then=None):
        self.lm.lock()

        def done():
            try:
                self.back()
            finally:
                self.lm.unlock()
            if then is not None:                                # the sheet takes no command before it has been drawn
                from gi.repository import GLib
                GLib.timeout_add(150, lambda: safe(then)() and False)
        if not self.cells():
            self.run("ClosePreview")
        self.when(self.cells, done)

    def back(self):
        self.busy = True
        self.inside.get_window().set_cursor(None)
        bar, self.bar = getattr(self, "bar", None), None
        if bar is not None:
            bar.destroy()
        self.off()
        self.lm.showElement(MENU)
        self.dress()
        try:
            self.frame.getComponentWindow().setFocus()
        except Exception:
            pass

    def look(self):
        """LibreOffice went back to the sheet by a way of its own"""
        if self in _on and not self.busy and hasattr(self.frame.getController(), "ActiveSheet"):
            self.back()


# ---- Word

PLAIN = {"ShowOnlineLayout": False, "ShowNonprintingCharacters": False, "ShowTableBoundaries": False, "ShowTextFieldBackground": False, "ShowFootnoteBackground": False,
         "ShowIndexMarkBackground": False, "ShowAnnotations": False, "ShowHiddenText": False, "ShowHiddenParagraphs": False, "ShowFieldCommands": False,
         "HideWhitespace": False, "ShowRulers": True, "ShowHoriRuler": True, "ShowVertRuler": True, "ShowVertScrollBar": True, "ShowHoriScrollBar": True}


NOTES = {                                                       # our own words
    "print": "Prints the active document with the current print settings.",
    "magnifier": "Switches between looking and editing. While it is on, click a page to see it larger or smaller; turn it off to change the text.",
    "one": "Shows one whole page.",
    "many": "Shows several pages at once. Click it and choose how many.",
    "zoom": "Enter or choose how large the pages are shown.",
    "ruler": "Shows or hides the rulers.",
    "shrink": "Makes the text a little smaller so that a short last page is no longer needed.",
    "full": "Hides everything but the pages and this toolbar. Click it again or press Esc to go back.",
    "close": "Closes Print Preview and returns to the document.",
    "help": "Click this button and then a button of this toolbar to read what it does.",
    "more": "Adds or removes buttons of this toolbar.",
}


class Word(Preview):
    app = "word"

    def start(self, _real=None, _url=None):
        from paneless_customize import Ini
        self.window()
        c = self.ctrl
        v = self.view = c.getViewSettings()
        self.doc = c.getModel()
        changed = self.doc.isModified()
        was = Hear(self.ctx, self.frame, "ViewLayout")
        s = {p.Name: p.Value for p in was.now} if isinstance(was.now, tuple) else {}
        was.close()
        self.columns = int(s.get("Columns", 0) or 0), bool(s.get("BookMode", False))
        self.old = {n: getattr(v, n) for n in PLAIN if hasattr(v, n)}
        self.zoomed = v.ZoomType, v.ZoomValue
        self.marks = getattr(c, "IsHideSpellMarks", None)
        a = self.slider()
        self.place = a.get_value() if a is not None else None
        self.had, self.fit, self.glass, self.full, self.popup, self.hand, self.asked = self.bars(), (1, 1), True, False, None, 0, False
        hidden = [n for n in Ini().get("preview", "hidden", "").split() if n]
        self.lm.lock()
        try:
            _on.append(self)
            self.bare()
            self.row = None
            self.put(Row(self.click, self.state, hidden))
            for n, x in PLAIN.items():
                if n in self.old and self.old[n] != x:
                    setattr(v, n, x)
            if self.marks is False:
                c.IsHideSpellMarks = True
        finally:
            self.lm.unlock()
        self.glasses = cursor(True), cursor(False)
        self.ears["PrintDefault"] = Hear(self.ctx, self.frame, "PrintDefault", self.row.queue_draw)
        self.listen()
        self.link(self.inside, "event", self.event)
        self.link(self.inside, "size-allocate", lambda *_: self.refit())
        self.retitle()
        self.show_pages()
        self.same(changed)
        self.busy = False

    def same(self, changed):
        """another view is no change of the document"""
        if not changed and self.doc.isModified():
            self.doc.setModified(False)

    # -- the size of the pages
    def paper(self):
        """a page of the document, in 1/1440 inch"""
        try:
            s = self.doc.StyleFamilies.getByName("PageStyles").getByName(self.ctrl.getViewCursor().PageStyleName or "Standard")
            return s.Width * 0.566929, s.Height * 0.566929
        except Exception:
            return 12240, 15840

    def room(self):
        """the window's room for pages, in 1/1440 inch at 100 %"""
        r = self.frame.getComponentWindow().getPosSize()
        rulers = 0 if self.full or not self.view.ShowRulers else 1
        bars = 0 if self.full else 1
        return (r.Width - 20 * rulers - 16 * bars) * 15, (r.Height - 24 * rulers) * 15

    def zoom_for(self, rows, columns):
        w, h = self.paper()
        rw, rh = self.room()
        return min(rw / (columns * w + (columns + 1) * GAP), rh / (rows * h + (rows + 1) * GAP)) * 100

    def most(self):
        """how many rows and columns of pages can be shown: no page smaller than LibreOffice's least"""
        r = c = 1
        while r < 9 and self.zoom_for(r + 1, 1) >= LEAST:
            r += 1
        while c < 9 and self.zoom_for(1, c + 1) >= LEAST:
            c += 1
        return r, c

    def layout(self, columns, book=False):
        self.run("ViewLayout", ViewLayout_Columns=uno.Any("short", columns), ViewLayout_BookMode=book)

    def show_pages(self, rows=None, columns=None):
        if rows:
            self.fit = rows, columns
        r, c = self.fit = self.fit or (1, 1)
        changed = self.doc.isModified()
        self.layout(c)
        z = max(LEAST, int(self.zoom_for(r, c)))
        self.view.ZoomType = 3
        self.view.ZoomValue = z
        self.told = z
        self.same(changed)
        self.box()

    def resized(self):
        self.soon(lambda: self.row is not None and self.fit and self.show_pages())

    def refit(self):
        """the window has another size"""
        size = self.inside.get_allocated_width(), self.inside.get_allocated_height()
        if size == getattr(self, "size", None):
            return
        self.size = size
        self.soon(lambda: self.row is not None and self.fit and not self.busy and self.show_pages())

    def box(self):
        if self.row is not None:
            if not self.row.entry.has_focus():
                self.row.entry.set_text("%d%%" % self.view.ZoomValue)
            self.row.queue_draw()

    def zoom_to(self, z, spot=None):
        """spot: the place of the page that shall stand in the middle"""
        changed = self.doc.isModified()
        self.last_fit = self.fit or getattr(self, "last_fit", (1, 1))
        self.fit = None
        self.layout(1)
        self.view.ZoomType, self.view.ZoomValue = 3, z
        self.told = z
        self.same(changed)
        self.box()
        if spot:
            def go():
                b = self.slider(False)
                if b is not None:
                    self.scroll(to=spot[0] - b.get_page_size() / 2, upright=False)
            self.soon(go)
            self.hold(lambda a: spot[1] - a.get_page_size() / 2)

    def hold(self, where):
        """scrolls there, and again when LibreOffice, still busy with the new size, goes back to the insertion point; until the user does something"""
        from gi.repository import GLib
        me = self.hand

        def go():
            a = self.slider()
            if self.row is not None and self.hand == me and a is not None:
                to = max(0, min(where(a), a.get_upper() - a.get_page_size()))
                if abs(a.get_value() - to) > 60:
                    self.scroll(to=to)
        for ms in (60, 200, 400, 700, 1100):
            GLib.timeout_add(ms, lambda: safe(go)() and False)

    def soon(self, fn):
        from gi.repository import GLib
        GLib.timeout_add(60, lambda: safe(fn)() and False)

    # -- the toolbar
    def state(self, name):
        if name == "print":
            return self.ears["PrintDefault"].on if "PrintDefault" in self.ears else True, False
        if name == "magnifier":
            return True, self.glass
        if name == "ruler":
            return True, bool(self.view.ShowRulers) and not self.full
        if name == "full":
            return True, self.full
        return True, False

    def click(self, name, value):
        first_thread(self.ctx, safe(lambda: self.row is not None and not self.busy and self.do(name, value)))

    def do(self, name, value=None):
        row = self.row
        if name == "print":
            self.run("PrintDefault")
        elif name == "magnifier":
            self.glass = not self.glass
            self.inside.get_window().set_cursor(None)
        elif name == "one":
            self.show_pages(1, 1)
        elif name == "many":
            self.drop("many", lambda: Pages(row, row.x_of("many"), self.dropped, self.most(), lambda v: self.click("pages", v)))
        elif name == "pages":
            self.show_pages(*value)
        elif name == "zoom" and value is None:
            self.drop("zoom", lambda: List(row, row.x_of("zoom") + 1, 64, self.dropped, row.entry.get_text(), lambda v: self.click("zoom", v)))
        elif name == "zoom":
            self.typed(value)
        elif name == "ruler":
            on = not self.view.ShowRulers
            self.view.ShowRulers = on
            if self.fit:
                self.soon(self.show_pages)
        elif name == "shrink":
            self.shrink()
        elif name == "full":
            self.screen(not self.full)
        elif name == "close":
            self.leave()
            return
        elif name == "help":
            row.ask(True)
            self.inside.get_window().set_cursor(self.question())
            return
        elif name == "explain":
            self.done()
            if value in NOTES:
                self.drop(value, lambda: Note(row, row.x_of(value), self.dropped, NOTES[value]))
                return
        elif name == "more":
            self.more()
        elif name == "back":
            self.box()
        if name not in ("many", "more") and not (name == "zoom" and value is None) and self.row is not None:
            self.frame.getComponentWindow().setFocus()
        self.row and self.row.queue_draw()

    def drop(self, name, make):
        self.row.open = name
        self.popup = make()

    def dropped(self):
        self.popup = None
        if self.row is not None:
            self.row.open = None
            self.row.queue_draw()

    def typed(self, text):
        text = text.strip()
        if text in ("Page Width", "Whole Page", "Two Pages"):
            if text == "Page Width":
                w, _h = self.paper()
                self.zoom_to(max(LEAST, int(self.room()[0] / (w + 2 * GAP) * 100)))
            else:
                self.show_pages(1, 1 if text == "Whole Page" else 2)
            return
        try:
            n = int(round(float(text.rstrip("% ").replace(",", "."))))
            if not LEAST <= n <= 500:
                raise ValueError
        except ValueError:
            self.say("The number must be between %d and 500." % LEAST, "Microsoft Word")
            self.box()
            return
        self.zoom_to(n)

    def more(self):
        """Add or Remove Buttons"""
        from gi.repository import Gdk, Gtk
        from paneless_customize import Ini
        row = self.row
        menu, sub = Gtk.Menu(), Gtk.Menu()
        first = Gtk.MenuItem.new_with_mnemonic("_Add or Remove Buttons")
        first.set_submenu(sub)
        menu.append(first)

        def keep():
            Ini().put("preview", "hidden", " ".join(sorted(row.hidden)))
            row.arrange()

        def turn(item, name):
            (row.hidden.discard if item.get_active() else row.hidden.add)(name)
            keep()
        for it in row.ITEMS:
            if it != "|":
                m = Gtk.CheckMenuItem.new_with_label({"close": "Close Preview"}.get(it[0], it[1]))
                m.set_active(it[0] not in row.hidden)
                m.connect("toggled", safe(turn), it[0])
                sub.append(m)
        sub.append(Gtk.SeparatorMenuItem())
        m = Gtk.MenuItem.new_with_mnemonic("_Reset Toolbar")
        m.set_sensitive(bool(row.hidden))
        m.connect("activate", safe(lambda _m: (row.hidden.clear(), keep())))
        sub.append(m)
        m = Gtk.MenuItem.new_with_mnemonic("_Customize...")
        m.connect("activate", safe(lambda _m: first_thread(self.ctx, lambda: self.run("ConfigureDialog"))))
        sub.append(m)
        menu.attach_to_widget(row, None)
        menu.show_all()
        row.open = "more"

        def shut(_m):
            self.dropped()
        menu.connect("deactivate", safe(shut))
        r = Gdk.Rectangle()
        r.x, r.y, r.width, r.height = row.x_of("more"), TOP, 13, TALL
        self.popup = menu
        menu.popup_at_rect(row.get_window(), r, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    # -- the pages under the mouse
    def top_of(self, row):
        """where the view begins for a row of pages: nothing of the row before is seen"""
        return max(0, row * (self.paper()[1] + GAP) + GAP / 2) if row > 0 else 0

    def spot(self, x, y):
        """the place of the document under a point of the window (1/1440 inch), None outside the pages"""
        r = self.frame.getComponentWindow().getPosSize()
        rulers = 0 if self.full or not self.view.ShowRulers else 1
        x, y = x - r.X - 20 * rulers, y - r.Y - 24 * rulers
        w, h = r.Width - 20 * rulers - (0 if self.full else 16), r.Height - 24 * rulers
        if not (0 <= x < w and 0 <= y < h):
            return None
        t = 15 * 100 / self.view.ZoomValue
        a, b = self.slider(), self.slider(False)
        pw, ph = self.paper()
        n = min(self.fit[1], max(1, self.ctrl.PageCount)) if self.fit else 1
        wide = n * pw + (n - 1) * GAP
        dx = x * t + b.get_value() - GAP if b is not None else x * t - (w * t - wide) / 2
        dy = y * t + (a.get_value() if a is not None else 0) - GAP
        if not (0 <= dx < wide and dy >= 0) or dy % (ph + GAP) > ph or dx % (pw + GAP) > pw:
            return None
        row, col = int(dy // (ph + GAP)), int(dx // (pw + GAP))
        page = row * n + col
        if page >= self.ctrl.PageCount:
            return None
        return dx % (pw + GAP) + GAP, page * (ph + GAP) + dy % (ph + GAP) + GAP

    def event(self, w, ev):
        """the Magnifier: LibreOffice does not see the clicks on the pages"""
        from gi.repository import Gdk
        t = ev.type
        if t in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.SCROLL, Gdk.EventType.KEY_PRESS):
            self.hand += 1
        if self.row is not None and self.row.asking and ev.any.window == w.get_window():
            if t == Gdk.EventType.MOTION_NOTIFY:
                w.get_window().set_cursor(self.question())
            elif t == Gdk.EventType.BUTTON_PRESS:
                self.done()
                self.asked = True
            return t in (Gdk.EventType.MOTION_NOTIFY, Gdk.EventType.BUTTON_PRESS)
        if t == Gdk.EventType.BUTTON_RELEASE and self.asked:
            self.asked = False
            return True
        if not self.glass or self.busy or ev.any.window != w.get_window() or t not in (Gdk.EventType.MOTION_NOTIFY, Gdk.EventType.BUTTON_PRESS, Gdk.EventType.BUTTON_RELEASE,
                                                                                        Gdk.EventType._2BUTTON_PRESS, Gdk.EventType._3BUTTON_PRESS):
            return False
        if t == Gdk.EventType.MOTION_NOTIFY:
            on = self.spot(ev.motion.x, ev.motion.y) is not None
            w.get_window().set_cursor(self.glasses[0 if self.fit else 1] if on else None)
            return on
        if ev.button.button != 1:
            return False
        at = self.spot(ev.button.x, ev.button.y)
        if at is None:                                          # beside the pages: the insertion point stays where it is; the scroll bars are LibreOffice's
            r = self.frame.getComponentWindow().getPosSize()
            return not self.edge(ev.button.x - r.X, ev.button.y - r.Y, r.Width, r.Height)
        if t == Gdk.EventType.BUTTON_PRESS:
            if self.fit:
                self.zoom_to(100, at)
            else:
                rows, columns = getattr(self, "last_fit", (1, 1))
                self.show_pages(rows, columns)
                ph = self.paper()[1] + GAP
                self.hold(lambda _a: self.top_of(int(at[1] // ph) // columns))
            w.get_window().set_cursor(self.glasses[0 if self.fit else 1])
        return True

    def edge(self, x, y, w, h):
        """the rulers and scroll bars around the pages"""
        ruler = 24 if self.view.ShowRulers else 0
        return not (ruler <= x < w - 17 and ruler <= y < h - 17)

    # -- What's This: LibreOffice's own has nothing to say about the pages or this toolbar
    def question(self):
        from gi.repository import Gdk
        return Gdk.Cursor.new_from_name(self.inside.get_display(), "help")

    def done(self):
        self.row.ask(False)
        self.inside.get_window().set_cursor(None)

    # -- keys
    def key(self, name, ctrl, alt, shift):
        self.hand += 1
        if name == "Escape" and self.row is not None and self.row.asking:
            first_thread(self.ctx, safe(self.done))
            return True
        if name == "Escape" and not (ctrl or alt or shift):
            first_thread(self.ctx, safe(lambda: self.screen(False) if self.full else self.leave()))
            return True
        if name in ("Page_Up", "Page_Down") and not (ctrl or alt or shift) and (self.fit or self.glass):
            by = 1 if name == "Page_Down" else -1
            step = self.fit[0] * (self.paper()[1] + GAP) if self.fit else self.slider().get_page_size() * 0.9
            a = self.slider()
            if self.fit and a is not None:
                one = self.paper()[1] + GAP
                self.scroll(to=self.top_of(round(a.get_value() / one) + by * self.fit[0]))
            elif a is not None:
                self.scroll(by * step)
            return True
        return False

    # -- Full Screen: nothing but the pages and this toolbar
    def screen(self, on):
        if on == self.full:
            return
        self.busy = True
        v = self.view
        try:
            if on:
                self.kept = {n: getattr(v, n) for n in ("ShowRulers", "ShowVertScrollBar", "ShowHoriScrollBar")}
            self.full = on
            self.lm.lock()
            try:
                if on:
                    self.lm.hideElement(MENU)
                    self.lm.destroyElement(STATUS)
                else:
                    self.lm.showElement(MENU)
                    self.lm.createElement(STATUS)
                    self.lm.showElement(STATUS)
                for n, x in self.kept.items():
                    setattr(v, n, False if on else x)
            finally:
                self.lm.unlock()
            self.top.fullscreen() if on else self.top.unfullscreen()
        finally:
            self.busy = False
        self.soon(lambda: self.row is not None and self.fit and self.show_pages())
        self.row.queue_draw()

    def bare(self):
        super().bare()
        if self.full:
            self.busy = True
            self.lm.destroyElement(STATUS)
            self.busy = False

    # -- Shrink to Fit
    def shrink(self):
        c, doc = self.ctrl, self.doc
        pages = c.PageCount
        if pages < 2:
            self.say("Word is unable to shrink the document by one page because the document is already only one page.", "Microsoft Word")
            return
        styles = []
        family = doc.StyleFamilies.getByName("ParagraphStyles")
        for i in range(family.Count):
            s = family.getByIndex(i)
            if s.isInUse() or s.Name == "Standard":
                if s.getPropertyState("CharHeight").value == "DIRECT_VALUE" or not s.ParentStyle:
                    styles.append((s, s.CharHeight))
        runs = []

        def walk(text):
            e = text.createEnumeration()
            while e.hasMoreElements():
                p = e.nextElement()
                if p.supportsService("com.sun.star.text.TextTable"):
                    for n in p.CellNames:
                        walk(p.getCellByName(n))
                elif p.supportsService("com.sun.star.text.Paragraph"):
                    q = p.createEnumeration()
                    while q.hasMoreElements():
                        r = q.nextElement()
                        if r.getPropertyState("CharHeight").value == "DIRECT_VALUE" and r.String:
                            runs.append((r, r.CharHeight))
        walk(doc.Text)
        um = doc.UndoManager
        done = False
        um.enterUndoContext("Shrink to Fit")
        try:
            for k in (0.96, 0.92, 0.88, 0.84, 0.8, 0.75, 0.7, 0.65, 0.6):
                for o, h in styles + runs:
                    o.CharHeight = max(min(h, 5), int(h * k * 2) / 2)
                if c.PageCount < pages:
                    done = True
                    break
        finally:
            um.leaveUndoContext()
        if not done:
            um.undo()
            self.say("After several attempts, Word was unable to shrink the document by one page.", "Microsoft Word")
        if self.fit:
            self.show_pages()

    # -- the way out
    def leave(self, then=None):
        if self.busy:
            return
        if self.full:
            self.screen(False)
        self.busy = True
        v, changed = self.view, self.doc.isModified()
        self.inside.get_window().set_cursor(None)
        if self.popup is not None and hasattr(self.popup, "close"):
            self.popup.close()
        self.lm.lock()
        try:
            self.off()
            for n, x in self.old.items():
                if getattr(v, n) != x:
                    setattr(v, n, x)
            if self.marks is False:
                self.ctrl.IsHideSpellMarks = False
            self.layout(*self.columns)
            kind, z = self.zoomed
            v.ZoomType = kind
            if kind == 3:
                v.ZoomValue = z
            self.dress()
        finally:
            self.lm.unlock()
        self.same(changed)
        self.retitle()
        self.frame.getComponentWindow().setFocus()
        if self.place is not None:
            self.soon(lambda: self.scroll(to=self.place))
        if then is not None:
            then()

    def look(self):
        """another document or view came into the window"""
        if self in _on and not self.busy and self.frame.getController() != self.ctrl:
            self.busy = True
            self.off()
            self.lm.showElement(MENU)
            self.dress()


# ---- the commands

class Take(unohelper.Base, XNotifyingDispatch):
    """File > Print Preview, the button, Ctrl+F2 and what else leads there or away"""
    def __init__(self, me, name, app, real):
        self.me, self.name, self.app, self.real, self.ears = me, name, app, real, []

    def dispatch(self, url, args):
        first_thread(self.me.handler.ctx, lambda: self.go(url, args))

    def dispatchWithNotification(self, url, args, listener):
        def do():
            self.go(url, args)
            if listener is not None:
                r = uno.createUnoStruct("com.sun.star.frame.DispatchResultEvent")
                r.Source, r.State = self, 1
                listener.dispatchFinished(r)
        first_thread(self.me.handler.ctx, safe(do))

    @safe
    def go(self, url, args):
        frame = self.me.frame
        p = of(frame)
        if self.name in OUT:
            if p is not None:
                p.leave(lambda: self.name == OUT[0] and self.real.dispatch(url, args))
            else:
                self.real.dispatch(url, args)
        elif self.name == ".uno:FullScreen":
            p.screen(not p.full) if p is not None else self.real.dispatch(url, args)
        elif self.name == ".uno:Ruler":
            p.do("ruler") if p is not None else self.real.dispatch(url, args)
        elif p is not None:
            p.leave()
        elif self.name == ".uno:PrintPreview":
            p = (Word if self.app == "word" else Excel)(self.me.handler, frame)
            try:
                p.start(self.real, url)
            except Exception:
                if p in _on:                                    # half of it is worse than none
                    p.busy = False
                    p.leave()
                raise

    def addStatusListener(self, listener, url):
        if self.name != ".uno:PrintPreview" and self.real is not None:
            self.real.addStatusListener(listener, url)
            return
        try:
            ev = FeatureStateEvent()
            ev.Source, ev.FeatureURL, ev.IsEnabled, ev.State = self, url, True, of(self.me.frame) is not None
            listener.statusChanged(ev)
        except Exception:
            pass

    def removeStatusListener(self, listener, url):
        if self.name != ".uno:PrintPreview" and self.real is not None:
            self.real.removeStatusListener(listener, url)


class Instead(unohelper.Base, XDispatchProviderInterceptor, XInterceptorInfo):
    WORD = (".uno:PrintPreview", ".uno:ClosePreview", ".uno:FullScreen", ".uno:Ruler") + OUT

    def __init__(self, handler, frame):
        self.handler, self.frame, self.slave, self.master = handler, frame, None, None

    def getInterceptedURLs(self):
        return self.WORD

    def queryDispatch(self, url, target, flags):
        real = self.slave.queryDispatch(url, target, flags) if self.slave is not None else None
        name = url.Complete
        if name not in self.WORD:
            return real
        try:
            app = program(self.frame)
            if app == "powerpoint":                             # PowerPoint 2000 has no Print Preview
                return None if name in (".uno:PrintPreview", ".uno:ClosePreview") else real
            p = of(self.frame)
            if name == ".uno:ClosePreview":
                return Take(self, name, app, real) if p is not None and not p.busy else real
            if name == ".uno:PrintPreview" and (p is not None or real is not None or app == "word") or app == "word" and real is not None:
                return Take(self, name, app, real)
        except Exception as e:
            log("dispatch", type(e).__name__, e)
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
    """once for every window of a document"""
    if any(f == frame for f in _frames):
        return
    frame.registerDispatchProviderInterceptor(Instead(handler, frame))
    _frames.append(frame)
    del _frames[:-200]


_empty = []


def no_document(frame):
    """The window without a document is the same for all three programs (modules/StartModule); PowerPoint's has no Print Preview.
    The two bars get that menu and that button taken out for this window alone; the menu bar is built anew by that, so the menus of the other
    programs, which libpaneless-officedlg.so has hidden already, are taken out with it"""
    from gi.repository import GLib
    if frame is None or any(f == frame for f in _empty):
        return
    _empty.append(frame)
    tries = 30

    def cut(box):
        n = i = 0
        while i < box.getCount():
            p = {x.Name: x.Value for x in box.getByIndex(i)}
            if p.get("CommandURL") == ".uno:PrintPreview" or p.get("Label", "").replace("~", "") in ("Table", "Data") and p.get("ItemDescriptorContainer") is not None:
                box.removeByIndex(i)
                n += p["CommandURL"] == ".uno:PrintPreview"
                continue
            inner = p.get("ItemDescriptorContainer")
            n += cut(inner) if inner is not None else 0
            i += 1
        return n

    @safe
    def look():
        nonlocal tries
        tries -= 1
        c = frame.getController()
        if tries < 0 or c is None or c.getModel() is not None:
            _empty.remove(frame)
            return False
        top = window_of(frame)
        if top.get_name() != "paneless-powerpoint" and top.get_title() != "Microsoft PowerPoint":
            return True
        _empty.remove(frame)
        for name in (BAR + "standardbar", MENU):
            e = frame.LayoutManager.getElement(name)
            s = e.getSettings(True) if e is not None else None
            if s is not None and cut(s):
                e.Persistent = False                            # nothing of this goes into the profile
                e.setSettings(s)
        return False
    GLib.timeout_add(100, look)
