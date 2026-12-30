# Where the parts of a window lie: the status bar's height in all three programs, and Excel's row of sheet tabs, which LibreOffice puts below the
# scroll bar.  Measured on office/refs/wikipedia-office2000-win2000.png: bar 21 or 22 lines, tabs and scroll bar side by side in 15 lines.
# LibreOffice lays its window out first; afterwards this puts the windows inside it (com.sun.star.awt.XWindow) in their places.
import unohelper
from com.sun.star.awt import XCallback, XMouseListener, XMouseMotionListener, XWindowListener

BAR = 21                                        # a free line, a white one, two free ones, boxes of 17
POWERPOINT = 22                                 # a grey line, three free ones, boxes of 18
ROW = 15                                        # the sheet tabs
LONG = 0.6                                      # the part of the row that belongs to the tabs, until the box between them is dragged
SIZE, PLACE = 12, 15                            # com.sun.star.awt.PosSize


def box(w):
    r = w.getPosSize()
    return r.X, r.Y, r.Width, r.Height


class Later(unohelper.Base, XCallback):
    def __init__(self, fn):
        self.fn = fn

    def notify(self, _data):
        self.fn()


class Sheets(unohelper.Base, XWindowListener, XMouseListener, XMouseMotionListener):
    """one worksheet window"""
    def __init__(self, ctx, frame, log):
        self.ctx, self.frame, self.log, self.heard, self.waits = ctx, frame, log, [], False
        self.part, self.view, self.drag, self.left, self.width, self.under = LONG, None, None, 0, 0, []
        self.soon()

    def soon(self):
        if not self.waits and self.frame is not None:
            self.waits = True
            self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", self.ctx).addCallback(Later(self.now), None)

    def now(self):
        self.waits = False
        try:
            self.place()
        except Exception as e:
            self.log("sheet row", type(e).__name__, e)

    def place(self):
        """tabs at the bottom, the scroll bar beside them, and the sheet gets the lines that are free now"""
        if self.frame is None:
            return
        view = next((w for w in self.frame.getComponentWindow().getWindows() if w.isVisible()), None)
        parts = [w for w in view.getWindows()] if view is not None else []
        for w in parts:
            if w not in self.heard:
                w.addWindowListener(self)
                self.heard.append(w)
        W, H = box(view)[2:] if view is not None else (0, 0)
        if view is not None and view != self.view:
            self.leave()
            self.view = view
            view.addMouseListener(self)
            view.addMouseMotionListener(self)
        at = [(w, box(w)) for w in parts if w.isVisible()]
        tabs = next(((w, b) for w, b in ((w, box(w)) for w in parts) if hasattr(w, "getWindows") and w.getWindows() and b[0] == 0 and b[1] + b[3] == H and 14 <= b[3] <= 40), None)
        if tabs is None:
            return
        tab, b = tabs
        shown = tab.isVisible()                 # Tools > Options > View, "Sheet tabs"
        end = b[0] + b[2]                       # the vertical scroll bar's column begins here
        # LibreOffice's own row above the tabs: the scroll bars (two when the window is split) and the box that splits it
        row = [(w, r) for w, r in at if w is not tab and r[1] + r[3] == b[1] and 14 <= r[3] <= 24 and r[1] > 40]
        if not row and any(r[1] == b[1] for w, r in at if w is not tab) or not row and b[3] == ROW:
            return                              # done already, or no scroll bar and nothing to do
        top = row[0][1][1] if row else b[1]
        y = H - ROW
        for w, r in at:
            if w is tab or any(w is q for q, _ in row):
                continue
            if r[1] + r[3] == top or r[1] == top or r[1] + r[3] == b[1] and r[2] == 5:     # the bar of a split window goes down to the tabs
                w.setPosSize(r[0], r[1], r[2], y - r[1], PLACE)
        if not shown:                           # the scroll bar has the whole row
            for w, r in row:
                w.setPosSize(r[0], y, r[2], ROW, PLACE)
            self.left = self.width = 0
            return
        self.left, self.width = max(80, min(int(end * self.part), end - 60)) if row else end, end
        left = self.left
        first = left + 6 if row else end
        for w, r in row:
            x0 = first + r[0] * (end - 5 - first) // max(1, end - 5) if r[2] > 5 else r[0]
            x1 = first + (r[0] + r[2]) * (end - 5 - first) // max(1, end - 5) if r[2] > 5 else r[0] + r[2]
            w.setPosSize(x0, y, x1 - x0, ROW, PLACE)
        tab.setPosSize(0, y, left, ROW, PLACE)

    def close(self):
        for w in self.heard:
            try:
                w.removeWindowListener(self)
            except Exception:
                pass
        self.leave()
        self.heard, self.frame = [], None

    def leave(self):
        if self.view is not None:
            try:
                self.view.removeMouseListener(self)
                self.view.removeMouseMotionListener(self)
            except Exception:
                pass
            self.view = None

    # the small box between the tabs and the scroll bar: dragging it gives one of them more room
    def mousePressed(self, ev):
        if ev.Source == self.view and ev.Buttons == 1 and self.width > self.left <= ev.X < self.left + 6 and ev.Y >= box(self.view)[3] - ROW:
            self.drag = ev.X - self.left
            for w in self.view.getWindows():    # the pointer runs over them while it drags
                if w.isVisible():
                    w.addMouseListener(self)
                    w.addMouseMotionListener(self)
                    self.under.append(w)

    def mouseDragged(self, ev):
        if self.drag is not None and self.width:
            x = ev.X + next((box(w)[0] for w in self.under if w == ev.Source), 0)
            self.part = (x - self.drag) / self.width
            self.move()

    def mouseReleased(self, _ev):
        self.drag = None
        for w in self.under:
            w.removeMouseListener(self)
            w.removeMouseMotionListener(self)
        self.under = []

    def mouseEntered(self, _ev):
        pass

    mouseExited = mouseMoved = mouseEntered

    def move(self):
        """the row again after the box was moved"""
        end, old = self.width, self.left
        left = max(80, min(int(end * self.part), end - 60))
        y = box(self.view)[3] - ROW
        for w in self.view.getWindows():
            r = box(w)
            if not w.isVisible() or r[1] != y or r[3] != ROW:
                continue
            if r[0] == 0 and r[2] == old:
                w.setPosSize(0, y, left, ROW, PLACE)
            elif r[2] > 5:
                x0, x1 = (left + 6 + (x - old - 6) * (end - 11 - left) // max(1, end - 11 - old) for x in (r[0], r[0] + r[2]))
                w.setPosSize(x0, y, x1 - x0, ROW, PLACE)
        self.left = left

    def windowResized(self, _ev):
        self.soon()

    def windowMoved(self, _ev):
        self.soon()

    def windowShown(self, _ev):
        self.soon()

    def windowHidden(self, _ev):
        self.soon()

    def disposing(self, ev):
        self.heard = [w for w in self.heard if w != ev.Source]
