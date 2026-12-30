# The Zoom box of Excel 2000's Standard toolbar: 200%, 100%, 75%, 50%, 25%, Selection, or a number that is typed.  A toolbar controller for .uno:Zoom.
# LibreOffice's own combo box is not drawn in this theme (an empty field without its button), so the field is an edit field in a window that is
# painted here; the list is the one of AutoFilter (FilterList in office-options/xlboxes.py).
import functools

import uno
import unohelper
from com.sun.star.awt import Rectangle, WindowDescriptor, XFocusListener, XKeyListener, XMouseListener, XPaintListener
from com.sun.star.awt.WindowClass import SIMPLE
from com.sun.star.frame import XStatusListener, XToolbarController
from com.sun.star.lang import XComponent, XInitialization
from com.sun.star.util import XUpdatable

from paneless_options import first_thread, log

ITEMS = ("200%", "100%", "75%", "50%", "25%", "Selection")
LEAST, MOST = 20, 400                                          # LibreOffice does not go below 20
W, H, BUTTON = 58, 22, 16


def safe(f):
    """LibreOffice calls this; an error that came back to it would end the whole program (a window that is just being closed)"""
    @functools.wraps(f)
    def g(*a):
        try:
            return f(*a)
        except Exception as e:
            log("zoom", f.__name__, type(e).__name__, e)
    return g


class Zoom(unohelper.Base, XToolbarController, XStatusListener, XInitialization, XUpdatable, XComponent, XKeyListener, XFocusListener, XMouseListener, XPaintListener):
    def __init__(self, ctx, *args):             # Office hands the values over here; an error in here ends the whole program
        self.ctx, self.frame, self.box, self.url, self.real, self.window, self.down, self.spot = ctx, None, None, None, None, None, False, None
        self.initialize(args)

    def initialize(self, args):
        for a in args:
            if getattr(a, "Name", "") == "Frame":
                self.frame = a.Value

    # -- the box
    def createItemWindow(self, parent):
        try:
            tk = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.Toolkit", self.ctx)

            def make(kind, parent, *place):
                d = WindowDescriptor()
                d.Type, d.WindowServiceName, d.Parent, d.ParentIndex, d.WindowAttributes, d.Bounds = SIMPLE, kind, parent, -1, 0, Rectangle(*place)
                return tk.createWindow(d)
            w = make("window", parent, 0, 0, W, H)
            b = make("edit", w, 4, 4, W - BUTTON - 8, H - 8)
            b.setMaxTextLen(9)
            b.addKeyListener(self)
            b.addFocusListener(self)
            b.setVisible(True)
            w.addPaintListener(self)
            w.addMouseListener(self)
            self.box, self.window = b, w
            self.show()
            return w
        except Exception as e:
            log("zoom", type(e).__name__, e)
            return None

    def now(self):
        c = self.frame.getController()
        return "%d%%" % c.ZoomValue if c is not None and hasattr(c, "ZoomValue") else ""

    def show(self):
        if self.box is None:
            return
        try:
            t = self.now()
            if self.box.getText() != t:
                self.box.setText(t)
        except Exception as e:
            log("zoom", type(e).__name__, e)

    def take(self, text, back=True):
        text = text.strip()
        c = self.frame.getController()
        try:
            if text.lower() == "selection":
                c.ZoomType = 0                                 # OPTIMAL: what is selected fills the window
            else:
                n = int(round(float(text.rstrip("% ").replace(",", "."))))
                if not 10 <= n <= MOST:
                    raise ValueError
                c.ZoomType, c.ZoomValue = 3, max(LEAST, n)
        except ValueError:
            import paneless_xl
            first_thread(self.ctx, lambda: paneless_xl.tell_user(self.ctx, self.frame, "Zoom must be between 10 and 400 percent."))
        except Exception as e:
            log("zoom", type(e).__name__, e)
        self.show()
        if back:
            self.frame.getComponentWindow().setFocus()

    # -- how it looks
    def windowPaint(self, _ev):
        try:
            g = self.window.createGraphics()
            s = self.window.StyleSettings
            on = self.box.isEnabled()

            def fill(x, y, w, h, c):
                g.setLineColor(c)
                g.setFillColor(c)
                g.drawRect(x, y, w, h)

            def edge(x, y, w, h, *four):
                a, b, c, d = four                              # left and top: outside, inside; right and bottom: outside, inside
                for k, (one, two) in enumerate(((a, c), (b, d))):
                    fill(x + k, y + k, w - 2 * k, 1, one)
                    fill(x + k, y + k, 1, h - 2 * k, one)
                    fill(x + k, y + h - 1 - k, w - 2 * k, 1, two)
                    fill(x + w - 1 - k, y + k, 1, h - 2 * k, two)
            c = s.FieldColor if on else s.FaceColor
            for q in ((2, 2, W - BUTTON - 4, 2), (2, H - 4, W - BUTTON - 4, 2), (2, 4, 2, H - 8), (W - BUTTON - 4, 4, 2, H - 8)):     # around the edit field
                fill(*q, c)
            edge(0, 0, W, H, s.ShadowColor, s.DarkShadowColor, s.LightColor, s.FaceColor)
            x = W - BUTTON - 2
            fill(x, 2, BUTTON, H - 4, s.FaceColor)
            if self.down:
                edge(x, 2, BUTTON, H - 4, s.ShadowColor, s.FaceColor, s.ShadowColor, s.FaceColor)
            else:
                edge(x, 2, BUTTON, H - 4, s.FaceColor, s.LightColor, s.DarkShadowColor, s.ShadowColor)
            k = 1 if self.down else 0
            for i in range(4):
                fill(x + 4 + i + k, H // 2 - 2 + i + k, 7 - 2 * i, 1, s.ButtonTextColor if on else s.ShadowColor)
        except Exception as e:
            log("zoom paint", type(e).__name__, e)

    @safe
    def press(self, down):
        self.down = down
        if self.window is not None:
            self.windowPaint(None)

    @safe
    def mousePressed(self, ev):
        if ev.X >= W - BUTTON - 2 and self.box.isEnabled():
            self.press(True)
            self.spot = self.pointer(ev)
            first_thread(self.ctx, self.drop)

    def pointer(self, ev):
        """where the box is in the program's window: LibreOffice only tells its place in the toolbar, so the pointer is asked"""
        try:
            import gi
            gi.require_version("Gtk", "3.0")
            from gi.repository import Gdk, Gtk
            top = next(w for w in Gtk.Window.list_toplevels() if w.is_active() and w.get_window() is not None)
            _, x, y, _m = top.get_window().get_device_position(Gdk.Display.get_default().get_default_seat().get_pointer())
            return x - ev.X, y - ev.Y
        except Exception as e:
            log("zoom place", type(e).__name__, e)
            return None

    def guess(self):
        """the same with the keyboard: the toolbar stands in the last row above the sheet, as Excel has it"""
        bar = self.frame.LayoutManager.getElement("private:resource/toolbar/standardbar").RealInterface.getPosSize()
        at, low = self.window.getPosSize(), self.frame.ComponentWindow.getPosSize()
        return bar.X + at.X, low.Y - bar.Height + at.Y

    def mouseReleased(self, ev):
        pass

    def mouseEntered(self, ev):
        pass

    def mouseExited(self, ev):
        pass

    # -- the list, the keys, the focus
    def drop(self):
        try:
            self.open_list()
        except Exception as e:
            log("zoom list", type(e).__name__, e)
            self.press(False)

    def open_list(self):
        import paneless_xl
        x, y = self.spot or self.guess()
        now = self.box.getText()
        data = {"values": {}, "list": [[t, t] for t in ITEMS], "now": ITEMS.index(now) if now in ITEMS else None, "x": x, "y": H, "w": W, "wide": W,
                "under": self.frame.ContainerWindow.getPosSize().Height - y}
        me = self

        class List(paneless_xl.FilterList):
            def values(self):
                return data

            def done(self, v):
                me.take(v["pick"])

            def closed(self):
                me.press(False)
                super().closed()
        if not paneless_xl.show(self.ctx, self.frame, "excel", List):
            self.press(False)

    @safe
    def keyPressed(self, ev):
        if ev.KeyCode == 1024 and ev.Modifiers & 4:            # Alt+Down
            self.press(True)
            first_thread(self.ctx, self.drop)
        elif ev.KeyCode == 1280:                               # Enter
            t = self.box.getText()
            first_thread(self.ctx, lambda: self.take(t))
        elif ev.KeyCode == 1281:                               # Esc
            self.show()
            self.frame.getComponentWindow().setFocus()

    def keyReleased(self, ev):
        pass

    def focusGained(self, ev):
        try:
            s = uno.createUnoStruct("com.sun.star.awt.Selection")
            s.Min, s.Max = 0, 20
            self.box.setSelection(s)
        except Exception:
            pass

    @safe
    def focusLost(self, ev):
        self.show()

    # -- the state of the sheet
    @safe
    def update(self):
        try:
            u = uno.createUnoStruct("com.sun.star.util.URL")
            u.Complete = ".uno:Zoom"
            _, u = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.URLTransformer", self.ctx).parseStrict(u)
            d = self.frame.queryDispatch(u, "", 0)
            if self.real is not None:
                self.real.removeStatusListener(self, self.url)
            self.real, self.url = d, u
            if d is not None:
                d.addStatusListener(self, u)
        except Exception as e:
            log("zoom", type(e).__name__, e)
        self.show()

    @safe
    def statusChanged(self, ev):
        if self.box is not None and self.box.isEnabled() != ev.IsEnabled:
            self.box.setEnable(ev.IsEnabled)
            self.press(False)
        first_thread(self.ctx, self.show)

    def execute(self, _modifiers):
        pass

    def click(self):
        pass

    def doubleClick(self):
        pass

    def createPopupWindow(self):
        return None

    def dispose(self):
        try:
            if self.real is not None:
                self.real.removeStatusListener(self, self.url)
        except Exception:
            pass
        self.real = self.box = self.window = None

    def addEventListener(self, _l):
        pass

    def removeEventListener(self, _l):
        pass

    def disposing(self, _ev):
        pass
