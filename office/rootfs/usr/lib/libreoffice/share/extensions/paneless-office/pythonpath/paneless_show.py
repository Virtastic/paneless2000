# A running slide show answers as PowerPoint 2000's does: its keys, its right-click menu, the button at the lower left, the Slide Navigator, Speaker Notes and
# Rehearse Timings.  The show itself is LibreOffice's; this file listens to it (Show) and gives it orders through its controller.
import sys
import time

import uno
import unohelper
from com.sun.star.awt import XKeyHandler

from paneless_boxes import Step
from paneless_options import PPT_INI, Settings, first_thread, log, show          # noqa: F401
from paneless_word import Locked

now = []                                                    # the show that runs
WAITS = 3.0                                                 # seconds until the pointer goes away by itself
PENS = (("Blac_k", 0), ("_White", 0xFFFFFF), ("_Red", 0xFF0000), ("_Green", 0x008000), ("_Blue", 0x0000FF), ("_Cyan", 0x00FFFF), ("_Magenta", 0xFF00FF), ("_Yellow", 0xFFFF00), ("Gr_ay", 0x808080))
HELP = (("'N', left click, space, right or down arrow, enter, or page down", "Advance to the next slide"), ("'P', backspace, left or up arrow, or page up", "Return to the previous slide"),
        ("Number followed by Enter", "Go to that slide"), ("'B' or '.'", "Blacks/Unblacks the screen"), ("'W' or ','", "Whites/Unwhites the screen"), ("'A' or '='", "Show/Hide the arrow pointer"),
        ("'S' or '+'", "Stop/Restart automatic show"), ("Esc, Ctrl+Break, or '-'", "End slide show"), ("'E'", "Erase drawing on screen"), ("'H'", "Go to hidden slide"),
        ("'T'", "Rehearse - Use new time"), ("'O'", "Rehearse - Use original time"), ("'M'", "Rehearse - Advance on mouse click"), ("Ctrl+P", "Change pointer to pen"), ("Ctrl+A", "Change pointer to arrow"),
        ("Ctrl+H", "Hide pointer and button"), ("Ctrl+U", "Automatically show/hide arrow"), ("Right mouse click or Shift+F10", "Popup menu/Previous slide"), ("Hold both buttons for 2 secs.", "Return to first slide"))


def gtk():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, GLib, Gtk
    return Gtk, Gdk, GLib


def option(key, default="yes"):
    import configparser
    c = configparser.ConfigParser()
    c.read(PPT_INI)
    return c.get("show", key, fallback=default) != "no"


class Keys(unohelper.Base, XKeyHandler):
    """gets every key of Office before its windows do, as long as a show runs"""
    def __init__(self, show_):
        self.show = show_

    def keyPressed(self, ev):
        try:
            return self.show.key(ev)
        except Exception as e:
            log("show key", type(e).__name__, e)
            return False

    def keyReleased(self, _ev):
        return False

    def disposing(self, _ev):
        pass


K = {n: uno.getConstantByName("com.sun.star.awt.Key." + n) for n in
     ("N", "P", "B", "W", "A", "S", "E", "H", "T", "O", "M", "U", "L", "RETURN", "SPACE", "BACKSPACE", "PAGEDOWN", "PAGEUP", "LEFT", "RIGHT", "UP", "DOWN", "HOME", "END", "ESCAPE", "F1", "F5", "F10", "POINT", "COMMA",
      "EQUAL", "ADD", "SUBTRACT", "TAB", "CONTEXTMENU", "NUM0", "NUM9")}


class Show:
    def __init__(self, ctx, frame, rehearse=False):
        self.ctx, self.frame = ctx, frame
        self.s = Settings(ctx, frame, "powerpoint")
        self.doc = self.s.doc
        self.pres = self.doc.Presentation
        self.rehearsal = None
        self.wish = rehearse
        self.panel = option("button")
        self.top = self.c = self.button = None
        self.pointer, self.moved, self.at_ = "auto", 0.0, None
        self.number, self.black = "", None
        self.last, self.before, self.last_slide, self.before_slide = -1, -1, 0, 0
        self.menu_open, self.both, self.ears, self.halted = False, 0, [], False
        self.shown, self.slides = 0, []
        self.tries = 0
        Gtk, Gdk, GLib = gtk()
        self.tops = set(w for w in Gtk.Window.list_toplevels() if w.get_mapped())
        GLib.timeout_add(100, self.attach)

    def attach(self):
        """waits until the show stands on the screen"""
        self.tries += 1
        Gtk, Gdk, GLib = gtk()
        try:
            c = self.pres.getController() if self.pres.isRunning() else None
        except Exception:
            c = None
        if c is None:
            if self.tries > 100:
                self.gone()
                return False
            return True
        self.c = c
        full = [w for w in Gtk.Window.list_toplevels() if w.get_mapped() and w not in self.tops and w.get_window_type() == Gtk.WindowType.TOPLEVEL]
        self.top = full[0] if full else next((w for w in self.tops if w.is_active()), None)
        self.full = bool(full)
        self.kiosk = bool(self.pres.IsEndless and not self.pres.IsTransitionOnClick)
        try:
            from paneless_ppt import pen_color
            self.c.PenColor = pen_color()
            self.c.UsePen = False                           # the colour alone turns the pen on
        except Exception as e:
            log("pen", type(e).__name__, e)
        self.handler = Keys(self)
        self.kit = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.Toolkit", self.ctx)
        self.kit.addKeyHandler(self.handler)
        if self.top is not None and not self.kiosk:
            def every(w):                                   # "event" comes before what LibreOffice listens to
                self.ears.append((w, w.connect("event", self.event)))
                if isinstance(w, Gtk.Container):
                    w.forall(every)
            every(self.top)
        self.slides = [self.doc.DrawPages.getByIndex(i) for i in range(self.doc.DrawPages.Count)]
        self.moved = time.monotonic()
        if self.begin_at:
            self.go(self.begin_at)
        if self.wish:
            self.rehearsal = Rehearsal(self)
        GLib.timeout_add(200, self.tick)
        return False

    def gone(self):
        if self in now:
            now.remove(self)
        for w in (self.button, self.rehearsal and self.rehearsal.win):
            if w:
                w.destroy()
        self.button = None
        try:
            self.kit.removeKeyHandler(self.handler)
        except Exception:
            pass
        for w, h in self.ears:
            try:
                w.disconnect(h)
            except Exception:
                pass
        self.ears = []
        if 0 < self.shown <= len(self.slides):              # PowerPoint goes on with the slide the show ended at
            later(self.ctx, self.stay)
        if self.rehearsal:
            r, self.rehearsal = self.rehearsal, None
            later(self.ctx, r.finish)

    def stay(self):
        try:
            from paneless_ppt import sorted_
            p = self.slides[self.shown - 1]
            if sorted_(self.s) is not None:
                uno.invoke(self.s.ctrl, "select", (uno.Any("[]com.sun.star.drawing.XDrawPage", (p,)),))
            elif self.s.ctrl.CurrentPage != p:
                self.s.ctrl.setCurrentPage(p)
        except Exception as e:
            log("show", "end", type(e).__name__, e)

    def at(self):
        """the place in the show; a hidden slide has -10 - its number, the black end -1"""
        i = self.c.getCurrentSlideIndex()
        if self.c.isPaused() and not self.halted:           # nobody stopped it: LibreOffice's last black picture
            return -1
        n = self.number_now() if i < 0 else 0
        return -10 - n if n else i

    # -- while it runs
    def alive(self):
        try:
            return self.pres.isRunning() and self.c is not None and self.c.isRunning()
        except Exception:
            return False

    def tick(self):
        try:
            if not self.alive():
                self.gone()
                return False
            i = self.at()
            if i != self.last:
                if self.rehearsal:
                    self.rehearsal.changed(i)
                if self.last >= 0:
                    self.before = self.last
                self.before_slide, self.last_slide = self.last_slide or self.before_slide, self.number_now()
                self.shown = self.last_slide or self.shown
                self.last = i
                if i == -1 and not option("blackend"):
                    self.end()
                    return True
            self.look_at_pointer()
            if self.rehearsal:
                self.rehearsal.draw()
        except Exception as e:
            log("show", type(e).__name__, e)
            if not self.alive():
                self.gone()
                return False
        return True

    def look_at_pointer(self):
        """Automatic: the arrow and the button come with the first movement and go after three seconds"""
        Gtk, Gdk, GLib = gtk()
        if not self.full or self.kiosk:
            return
        mouse = Gdk.Display.get_default().get_default_seat().get_pointer()
        _s, x, y = mouse.get_position()
        t = time.monotonic()
        held = self.top.get_window().get_device_position(mouse)[3]
        if held & Gdk.ModifierType.BUTTON1_MASK and held & Gdk.ModifierType.BUTTON3_MASK:
            self.both = self.both or t                      # both buttons for two seconds: the first slide
            if t - self.both > 2:
                self.both = t + 3600
                self.c.gotoFirstSlide()
        elif self.both and not (held & (Gdk.ModifierType.BUTTON1_MASK | Gdk.ModifierType.BUTTON3_MASK)):
            self.both = 0
        if self.at_ is None:
            self.at_ = (x, y)
            self.moved = t - WAITS if self.pointer == "auto" else t
        if (x, y) != self.at_:
            self.at_, self.moved = (x, y), t
        if self.menu_open:
            return
        on = {"auto": t - self.moved < WAITS, "hidden": False, "arrow": True, "pen": True}[self.pointer]
        if bool(self.c.MouseVisible) != on:
            self.c.MouseVisible = on
        want = on and self.panel
        if want and self.button is None:
            self.make_button()
        elif self.button is not None and self.button.get_visible() != want:
            self.button.set_visible(want)

    def make_button(self):
        """the button at the lower left: a pen, and an arrow for the menu"""
        Gtk, Gdk, GLib = gtk()
        w = self.button = Gtk.Window(type=Gtk.WindowType.POPUP)
        w.set_name("paneless-show-button")
        w.set_transient_for(self.top)
        a = Gtk.DrawingArea()
        a.set_size_request(58, 24)
        a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        a.connect("draw", draw_button)
        a.connect("button-press-event", lambda _a, ev: self.menu(ev, True) or True)
        w.add(a)
        a.show()
        _z, x, y = self.top.get_window().get_origin()
        w.move(x + 12, y + self.top.get_allocated_height() - 24 - 12)
        w.show()

    # -- orders
    def awake(self):
        """a stopped show, or a black screen, goes on; gives the place"""
        i = self.at()
        if self.halted:
            self.black, self.halted = None, False
            if self.c.isPaused():
                self.c.resume()
        return i

    def next(self):
        i = self.awake()
        n = self.number_now() if i < -1 else 0              # LibreOffice does not know its way on from a hidden slide
        if n and self.go(next((k for k in range(n + 1, len(self.slides) + 1) if self.slides[k - 1].Visible), 0)):
            return
        self.c.gotoNextEffect()

    def back(self):
        i = self.awake()
        if i < -1 and self.go(next((k for k in range(self.number_now() - 1, 0, -1) if self.slides[k - 1].Visible), 0)):
            return
        self.c.gotoPreviousEffect() if i != -1 else self.c.gotoLastSlide()

    def end(self):
        try:
            self.pres.end()
        except Exception as e:
            log("end", type(e).__name__, e)

    def go(self, n):
        """to the slide with this number of the presentation, a hidden one too"""
        self.awake()
        if 1 <= n <= len(self.slides):
            self.c.gotoSlide(self.slides[n - 1])
            return True
        return False

    def screen(self, color):
        if self.black == color:
            self.awake()
        elif self.at() != -1:
            self.halted = True
            self.c.blankScreen(color)
            self.black = color

    def pause(self):
        """stops and restarts an automatic show"""
        if self.at() == -1:
            return
        if self.halted:
            self.awake()
        else:
            self.halted = True
            self.c.pause()

    def set_pointer(self, kind):
        self.pointer = kind
        self.c.UsePen = kind == "pen"
        self.moved = time.monotonic()
        self.look_at_pointer()

    def pen(self, color):
        self.c.PenColor = color
        self.set_pointer("pen")

    def erase(self):
        try:
            self.c.EraseAllInk = True
            if not self.c.isPaused():                       # LibreOffice paints it with its next step
                self.c.pause()
                self.c.resume()
        except Exception as e:
            log("erase", type(e).__name__, e)

    def hidden(self):
        n = self.number_now()
        for i in range(n, len(self.slides)):
            if not self.slides[i].Visible:
                self.go(i + 1)
                return
        self.next()

    def number_now(self):
        """the number of the slide on the screen"""
        try:
            p = self.c.getCurrentSlide()
            return self.slides.index(p) + 1
        except Exception:
            return 0

    # -- keys
    def key(self, ev):
        if not self.alive() or self.menu_open:
            return False
        Gtk, _Gdk, _GLib = gtk()
        from paneless_options import _open
        if _open or self.top is not None and not self.top.is_active() and not self.rehearsal:
            return False                                    # one of our boxes, or another window of Office
        k, m, ch = ev.KeyCode, ev.Modifiers & 7, ev.KeyChar.value if ev.KeyChar else ""
        if self.kiosk:
            if k == K["ESCAPE"]:
                self.end()
            return True
        if m & 2:
            what = {K["P"]: lambda: self.set_pointer("pen"), K["A"]: lambda: self.set_pointer("arrow"), K["H"]: lambda: self.set_pointer("hidden"), K["L"]: lambda: self.set_pointer("hidden"),
                    K["U"]: lambda: self.set_pointer("auto")}.get(k)
            if what:
                what()
            return True
        if m & 4:
            return False
        if ch.isdigit():
            self.number = (self.number + ch)[-4:]
            return True
        number, self.number = self.number, ""
        if m & 1 and k == K["F10"] or k == K["CONTEXTMENU"]:
            self.menu(None)
        elif k == K["RETURN"] and number:
            self.go(int(number))
        elif k == K["ESCAPE"] or ch == "-" or k == K["SUBTRACT"]:
            self.end()
        elif self.rehearsal and k in (K["T"], K["O"], K["M"]):
            self.rehearsal.use({K["T"]: "new", K["O"]: "old", K["M"]: "click"}[k])
            self.next()
        elif k in (K["N"], K["RETURN"], K["SPACE"], K["PAGEDOWN"], K["RIGHT"], K["DOWN"]):
            self.next()
        elif k in (K["P"], K["BACKSPACE"], K["PAGEUP"], K["LEFT"], K["UP"]):
            self.back()
        elif k == K["HOME"]:
            self.c.gotoFirstSlide()
        elif k == K["END"]:
            self.c.gotoLastSlide()
        elif k == K["B"] or ch == ".":
            self.screen(0)
        elif k == K["W"] or ch == ",":
            self.screen(0xFFFFFF)
        elif k == K["A"] or ch == "=":
            self.set_pointer("hidden" if self.c.MouseVisible else "arrow")
        elif k == K["S"] or ch == "+" or k == K["ADD"]:
            self.pause()
        elif k == K["E"]:
            self.erase()
        elif k == K["H"]:
            self.hidden()
        elif k == K["F1"]:
            self.open_box("PptShowHelp")
        elif k == K["TAB"]:
            return False                                    # LibreOffice goes through the links
        return True

    # -- the menu
    def event(self, _w, ev):
        """the right button is ours: the menu when it is let go, or the slide before"""
        _Gtk, Gdk, _GLib = gtk()
        if ev.type == Gdk.EventType.BUTTON_RELEASE and ev.get_button()[1] == 1 and self.both:
            return True                                     # both buttons were held: letting go is no click, or the show goes on to the second slide
        if ev.type not in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.BUTTON_RELEASE, Gdk.EventType._2BUTTON_PRESS, Gdk.EventType._3BUTTON_PRESS) or ev.get_button()[1] != 3 or not self.alive():
            return False
        if ev.type == Gdk.EventType.BUTTON_RELEASE and not self.both:
            if option("rightmenu"):
                self.menu(ev.copy())
            else:
                self.back()
        return True

    def menu(self, ev, at_button=False):
        Gtk, Gdk, GLib = gtk()
        i = self.at()
        n = self.number_now()

        def line(m, t, do=None, on=True, tick=None, key=None):
            if tick is None:
                w = Gtk.MenuItem.new_with_mnemonic(t)
            else:
                w = Gtk.CheckMenuItem.new_with_mnemonic(t)
                w.set_draw_as_radio(True)
                w.set_active(tick)
            if key:
                w.get_child().set_accel(*key)
            w.set_sensitive(on)
            if do:
                w.connect("activate", lambda _w: later(self.ctx, do))
            m.append(w)
            return w

        def sub(m, t, on=True):
            k = Gtk.Menu()
            line(m, t, on=on).set_submenu(k)
            return k
        rule = lambda m: m.append(Gtk.SeparatorMenuItem())
        CTRL, NO = Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType(0)
        m = Gtk.Menu()
        m.get_style_context().add_class("paneless-show-menu")
        line(m, "_Next", self.next, i != -1)
        line(m, "_Previous", self.back, i != 0)
        go = sub(m, "_Go")
        line(go, "_Slide Navigator...", lambda: self.open_box("PptNavigator"))
        by = sub(go, "By _Title")
        from paneless_ppt import RANGE, shows_of, slide_title
        for j, p in enumerate(self.slides):
            t = slide_title(p, j + 1).replace("_", "__")
            line(by, (("_%d %s" if j < 9 else "%d %s") if p.Visible else "(_%d) %s" if j < 9 else "(%d) %s") % (j + 1, t[:60]), lambda j=j: self.go(j + 1), tick=j + 1 == n)
        shows = [x[0] for x in shows_of(self.doc) if not RANGE.match(x[0])]
        c = sub(go, "_Custom Show", bool(shows))
        for x in shows:
            line(c, x.replace("_", "__"), lambda x=x: self.custom(x))
        line(go, "_Previously Viewed", lambda: self.go(self.before_slide), self.before_slide > 0)
        rule(m)
        line(m, "Meeting _Minder...", on=False)
        line(m, "Speaker No_tes", lambda: self.open_box("PptNotes"), n > 0)
        rule(m)
        p = sub(m, "P_ointer Options")
        line(p, "A_utomatic", lambda: self.set_pointer("auto"), tick=self.pointer == "auto", key=(Gdk.KEY_U, CTRL))
        line(p, "_Hidden", lambda: self.set_pointer("hidden"), tick=self.pointer == "hidden", key=(Gdk.KEY_H, CTRL))
        rule(p)
        line(p, "_Arrow", lambda: self.set_pointer("arrow"), tick=self.pointer == "arrow", key=(Gdk.KEY_A, CTRL))
        line(p, "_Pen", lambda: self.set_pointer("pen"), tick=self.pointer == "pen", key=(Gdk.KEY_P, CTRL))
        colors = sub(p, "Pen _Color")
        color = self.c.PenColor
        for t, v in PENS:
            line(colors, t, lambda v=v: self.pen(v), tick=color == v)
        rule(colors)
        from paneless_ppt import pen_color
        line(colors, "Reset", lambda: setattr(self.c, "PenColor", pen_color()))
        s = sub(m, "S_creen")
        stopped = self.c.isPaused()
        line(s, "_Pause" if not stopped or self.black is not None else "Re_sume", self.pause)
        line(s, "_Black Screen" if self.black != 0 else "Un_black Screen", lambda: self.screen(0))
        line(s, "_Erase Pen", self.erase, key=(Gdk.KEY_E, NO))
        rule(m)
        line(m, "_Help", lambda: self.open_box("PptShowHelp"))
        rule(m)
        line(m, "_End Show", self.end)
        m.show_all()
        m.attach_to_widget(self.top, None)
        self.menu_open = True
        self.c.MouseVisible = True

        def closed(_m):
            self.menu_open = False
            self.moved = time.monotonic()
            GLib.idle_add(m.destroy)
        m.connect("deactivate", closed)
        if at_button and self.button is not None:
            r = Gdk.Rectangle()
            r.x = r.y = 0
            r.width, r.height = 58, 24
            m.popup_at_rect(self.button.get_window(), r, Gdk.Gravity.NORTH_WEST, Gdk.Gravity.SOUTH_WEST, ev)
        elif ev is not None:
            m.popup_at_pointer(ev)
        else:
            r = Gdk.Rectangle()
            r.x, r.y, r.width, r.height = 0, 0, 1, 1
            m.popup_at_rect(self.top.get_window(), r, Gdk.Gravity.NORTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def custom(self, name, slide=0):
        """the rest of the show is this custom show"""
        self.end()

        def again(tries=[0]):
            tries[0] += 1
            if now and tries[0] < 50:
                return True
            start(self.ctx, self.frame, custom=name, slide=slide)
            return False
        gtk()[2].timeout_add(100, again)

    def open_box(self, name):
        from paneless_ppt import PptNavigator, PptNotes, PptShowHelp
        what = {"PptNavigator": PptNavigator, "PptNotes": PptNotes, "PptShowHelp": PptShowHelp}[name]
        show(self.ctx, self.frame, "powerpoint", what, self.top)


def draw_button(w, cr):
    """drawn by us: a raised button, a pen on its left half, an arrow up on its right"""
    W, H = w.get_allocated_width(), w.get_allocated_height()

    def box(x, y, a, b, c):
        cr.set_source_rgb(*[v / 255 for v in c])
        cr.rectangle(x, y, a, b)
        cr.fill()
    box(0, 0, W, H, (212, 208, 200))
    for x, y, a, b, c in ((0, 0, W, 1, (255,) * 3), (0, 0, 1, H, (255,) * 3), (0, H - 1, W, 1, (64,) * 3), (W - 1, 0, 1, H, (64,) * 3), (1, H - 2, W - 2, 1, (128,) * 3), (W - 2, 1, 1, H - 2, (128,) * 3)):
        box(x, y, a, b, c)
    cr.set_source_rgb(0, 0, 0)
    cr.set_line_width(1)
    for a, b in (((9, 17), (11, 13)), ((11, 13), (18, 6)), ((18, 6), (21, 9)), ((21, 9), (14, 16)), ((14, 16), (9, 17))):
        cr.move_to(a[0] + .5, a[1] + .5)
        cr.line_to(b[0] + .5, b[1] + .5)
    cr.stroke()
    cr.move_to(34, 17); cr.line_to(42, 8); cr.line_to(50, 17); cr.close_path()
    cr.fill()
    return False


# ---- Rehearse Timings

class Rehearsal:
    """the toolbar "Rehearsal": next, pause, the time of this slide, again, the time of all"""
    def __init__(self, show_):
        Gtk, Gdk, GLib = gtk()
        self.show, self.doc, self.ctx, self.s = show_, show_.doc, show_.ctx, show_.s
        self.times, self.slide, self.t0, self.stopped = {}, show_.c.getCurrentSlideIndex(), time.monotonic(), None
        self.how = "new"
        w = self.win = Gtk.Window(type=Gtk.WindowType.POPUP)
        w.set_name("paneless-rehearsal")
        w.set_transient_for(show_.top)
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t = Gtk.DrawingArea()
        t.set_size_request(-1, 16)
        t.connect("draw", self.title)
        b.pack_start(t, False, False, 0)
        row = Gtk.Box(spacing=2)
        for side in ("start", "end", "top", "bottom"):
            getattr(row, "set_margin_" + side)(3)
        self.buttons = {}
        for kind, tip in (("next", "Next"), ("pause", "Pause"), ("time", "Slide Time"), ("again", "Repeat")):
            if kind == "time":
                self.now = Gtk.Label(label="0:00:00")
                f = Gtk.EventBox()
                f.set_size_request(58, 20)
                f.connect("draw", self.sunken)
                f.add(self.now)
                f.set_tooltip_text(tip)
                row.pack_start(f, False, False, 2)
                continue
            x = self.buttons[kind] = Gtk.DrawingArea()
            x.set_size_request(23, 22)
            x.over = x.down = False
            x.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            x.connect("draw", self.picture, kind)
            x.connect("event", self.pressed, kind)
            x.set_tooltip_text(tip)
            row.pack_start(x, False, False, 0)
        self.all = Gtk.Label(label="0:00:00")
        row.pack_start(self.all, False, False, 4)
        b.pack_start(row, False, False, 0)
        w.add(b)
        w.show_all()
        _z, x, y = show_.top.get_window().get_origin()
        w.move(x + 4, y + 4)

    def sunken(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        for x, y, a, b, c in ((0, 0, W, H, 1), (0, 0, W, 1, .5), (0, 0, 1, H, .5)):
            cr.set_source_rgb(c, c, c)
            cr.rectangle(x, y, a, b)
            cr.fill()
        return False

    def title(self, w, cr):
        gtk()
        import gi
        gi.require_version("PangoCairo", "1.0")
        from gi.repository import Pango, PangoCairo
        W, H = w.get_allocated_width(), w.get_allocated_height()
        cr.set_source_rgb(.04, .14, .42)
        cr.rectangle(1, 1, W - 2, H - 1)
        cr.fill()
        lay = w.create_pango_layout("Rehearsal")
        f = Pango.FontDescription("Tahoma Bold 8")
        lay.set_font_description(f)
        cr.set_source_rgb(1, 1, 1)
        cr.move_to(4, 2)
        PangoCairo.show_layout(cr, lay)
        return False

    def pressed(self, w, ev, kind):
        _Gtk, Gdk, _GLib = gtk()
        k = ev.type
        if k == Gdk.EventType.ENTER_NOTIFY:
            w.over = True
        elif k == Gdk.EventType.LEAVE_NOTIFY:
            w.over = False
        elif k == Gdk.EventType.BUTTON_PRESS:
            w.down = True
        elif k == Gdk.EventType.BUTTON_RELEASE:
            if w.down and w.over:
                getattr(self, kind)()
            w.down = False
        else:
            return False
        w.queue_draw()
        return k in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.BUTTON_RELEASE)

    def picture(self, w, cr, kind):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        x, y = W // 2, H // 2
        down = w.down and w.over or kind == "pause" and self.stopped
        if down or w.over:
            for a, b, c, d, v in ((0, 0, W, 1, not down), (0, 0, 1, H, not down), (0, H - 1, W, 1, down), (W - 1, 0, 1, H, down)):
                cr.set_source_rgb(*((1, 1, 1) if v else (.5, .5, .5)))
                cr.rectangle(a, b, c, d)
                cr.fill()
        if down:
            x, y = x + 1, y + 1
        cr.set_source_rgb(0, 0, 0)
        if kind == "next":
            cr.move_to(x - 3, y - 5); cr.line_to(x + 4, y); cr.line_to(x - 3, y + 5); cr.fill()
        elif kind == "pause":
            for d in (-4, 1):
                cr.rectangle(x + d, y - 4, 3, 9)
            cr.fill()
        else:
            cr.set_line_width(1.5)
            cr.arc(x, y, 4.5, -2.6, 2.2); cr.stroke()
            cr.move_to(x - 7, y - 4); cr.line_to(x - 1, y - 4); cr.line_to(x - 5, y + 1); cr.fill()
        return False

    # -- the time
    def spent(self):
        return (self.stopped or time.monotonic()) - self.t0

    def draw(self):
        t = lambda n: "%d:%02d:%02d" % (n // 3600, n // 60 % 60, n % 60)
        self.now.set_text(t(int(self.spent())))
        self.all.set_text(t(int(sum(self.times.values()) + self.spent())))

    def changed(self, i):
        """another slide stands on the screen"""
        if self.slide >= 0 and self.how is not None:
            try:
                p = self.show.c.getSlideByIndex(self.slide)
                n = self.show.slides.index(p)
                self.times[n] = max(1, round(self.spent())) if self.how == "new" else round(p.HighResDuration) if self.how == "old" else -1
            except Exception as e:
                log("rehearsal", type(e).__name__, e)
        self.slide, self.t0, self.how = i, time.monotonic(), "new"
        if self.stopped:
            self.stopped = self.t0

    def use(self, how):
        self.how = how

    def next(self):
        self.show.next()

    def pause(self):
        if self.stopped:
            self.t0 += time.monotonic() - self.stopped
            self.stopped = None
        else:
            self.stopped = time.monotonic()

    def again(self):
        self.t0 = time.monotonic()
        self.stopped = None

    def finish(self):
        """the show is over: are the times to be kept?"""
        if self.slide >= 0:
            n = self.slide
            self.times.setdefault(n, max(1, round(self.spent())))
        if not self.times:
            return
        total = sum(t for t in self.times.values() if t > 0)
        from paneless_ppt import say, slides
        t = "%d:%02d:%02d" % (total // 3600, total // 60 % 60, total % 60)
        if say(self.s, "The total time for the slide show was %s. Do you want to record the new slide timings and use them when you view the slide show?" % t, "QUERYBOX", 3) != 2:
            return
        pages = slides(self.doc)
        rows = [(pages[n], (1, float(x)) if x >= 0 else (0, pages[n].HighResDuration)) for n, x in self.times.items() if n < len(pages)]
        back = [(p, (p.Change, p.HighResDuration)) for p, _x in rows]
        by_hand = self.doc.Presentation.IsAutomatic

        def give(rs, hand):
            for p, (c, d) in rs:
                p.Change, p.HighResDuration = c, d
            self.doc.Presentation.IsAutomatic = hand
        with Locked(self.doc):
            give(rows, False)
        self.doc.UndoManager.addUndoAction(Step("Rehearse Timings", lambda: give(back, by_hand), lambda: give(rows, False)))
        self.doc.setModified(True)
        self.s.run(".uno:DiaMode")


def later(ctx, fn):
    from paneless_options import _Later
    ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", ctx).addCallback(_Later(fn), None)


from paneless_ppt import here as shown         # noqa: E402


def start(ctx, frame, custom=None, here=False, rehearse=False, slide=0):
    """View Show; here: with the slide that is shown; custom: only this custom show"""
    if now:
        return
    s = Settings(ctx, frame, "powerpoint")
    if s.doc is None or not s.doc.DrawPages.Count:
        return
    Gtk, Gdk, GLib = gtk()
    sh = Show(ctx, frame, rehearse)
    sh.begin_at = slide
    now.append(sh)
    path = "Impress/Misc/Start"
    try:
        if s.get(path, "ShowNavigationPanel"):              # our button stands in its place
            s.put(path, "ShowNavigationPanel", False)
    except Exception as e:
        log("panel", type(e).__name__, e)
    p = s.doc.Presentation
    args = []

    def arg(n, v):
        x = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        x.Name, x.Value = n, v
        args.append(x)
    if custom:
        arg("CustomShow", custom)
    elif here and shown(s) is not None:
        arg("FirstPage", shown(s).Name)
    elif not p.CustomShow:                                  # without it LibreOffice begins with the slide that is shown
        arg("FirstPage", s.doc.DrawPages.getByIndex(0).Name if p.IsShowAll or not p.FirstPage else p.FirstPage)
    if rehearse:
        arg("IsAutomatic", True)
    if args:
        p.startWithArguments(tuple(args))
    else:
        p.start()
