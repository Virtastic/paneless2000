# Insert > Picture > Clip Art in Word, in Excel and in an opened chart, in the box PowerPoint has (paneless_pptinsert.py; its window is PptClips in
# /usr/lib/paneless/office-options/showboxes.py), instead of LibreOffice's sidebar.  And no sidebar in any of the programs: Office 2000 has none, and an open one
# would come back in every new window.  Sounds and films are left out in Word and Excel: LibreOffice takes them, but .doc, .docx, .xls and .xlsx lose them when saved.
import uno
import unohelper
from com.sun.star.awt import Point, Size
from com.sun.star.frame import XDispatch, XDispatchProviderInterceptor, XFrameActionListener, XInterceptorInfo, XStatusListener

from paneless_boxes import Step, chart_now, props
from paneless_options import _Later, first_thread, log, show
from paneless_ppt import Nothing, no_sidebar, sidebar
from paneless_pptinsert import PptClips

SIDEBAR = (".uno:Sidebar", ".uno:ElementsDockingWindow")     # the second: the signs of an equation; they are in its menu Insert (tools/make-mathmenu.py)
DECKS = (".uno:Navigator",)                     # Excel's opens the sidebar; Word's is a window of its own (View > Document Map)
CLIP_ART = ".uno:Gallery"
WHO = {"word": "Word", "excel": "Excel", "powerpoint": "PowerPoint"}


def soon(ctx, fn):
    ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", ctx).addCallback(_Later(fn), None)


class Clips(PptClips):
    """at the insertion point of a document, at the chosen cell of a worksheet"""
    pages = "p"

    @property
    def who(self):
        return WHO[self.app]

    def put(self, kind, x, auto):
        if self.app == "word":
            self.beside(self.s.ctrl.Selection)
        self.step("Insert Clip Art", super().put, kind, x, auto)
        if self.app == "word":
            self.beside(self.s.ctrl.Selection)

    def beside(self, sel):
        """a picture that is selected: the insertion point goes behind it, for the next clip and for typing on"""
        if sel is not None and sel.supportsService("com.sun.star.text.TextContent") and hasattr(sel, "Anchor"):
            self.s.ctrl.select(sel.Anchor.End)


class ChartClips(Clips):
    """in the middle of a chart, no more than half as large"""
    def values(self):
        now = chart_now(self.ctx)
        if now is None:
            raise ValueError("no chart is open")
        self.chart = now[2]
        return super().values()

    def put(self, kind, x, auto):
        g, room = x.Graphic, self.chart.getVisualAreaSize(1)
        z = g.Size100thMM
        w, h = z.Width or g.SizePixel.Width * 2540 // 96, z.Height or g.SizePixel.Height * 2540 // 96
        f = min(1, room.Width / 2 / w, room.Height / 2 / h)
        s = self.chart.createInstance("com.sun.star.drawing.GraphicObjectShape")
        s.Graphic = g
        page = self.chart.DrawPage

        def lay():
            page.add(s)
            s.Size = Size(int(w * f), int(h * f))
            s.Position = Point((room.Width - s.Size.Width) // 2, (room.Height - s.Size.Height) // 2)
        lay()
        ctx, um = self.ctx, self.chart.UndoManager

        def quiet(work):
            """a moment later, and not written into the Undo list: a chart notes by itself that a shape goes, and in the middle of its own Undo that stops the whole program"""
            def go():
                um.lock()
                try:
                    work()
                finally:
                    um.unlock()
            soon(ctx, go)
        um.addUndoAction(Step("Insert Clip Art", lambda: quiet(lambda: page.remove(s)), lambda: quiet(lay)))


class _State(unohelper.Base, XStatusListener):
    """Clip Art can be used where a picture from a file can"""
    def __init__(self, owner, listener, url):
        self.owner, self.listener, self.url = owner, listener, url

    def statusChanged(self, ev):
        e = uno.createUnoStruct("com.sun.star.frame.FeatureStateEvent")
        e.Source, e.FeatureURL, e.IsEnabled = self.owner, self.url, ev.IsEnabled
        self.listener.statusChanged(e)

    def disposing(self, ev):
        pass


class _Can(unohelper.Base, XStatusListener):
    on = False

    def statusChanged(self, ev):
        self.on = ev.IsEnabled

    def disposing(self, ev):
        pass


def address(ctx, name):
    u = uno.createUnoStruct("com.sun.star.util.URL")
    u.Complete = name
    return ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.URLTransformer", ctx).parseStrict(u)[1]


class ClipArt(unohelper.Base, XDispatch):
    def __init__(self, ctx, frame, app, picture):
        self.ctx, self.frame, self.app, self.picture = ctx, frame, app, picture
        self.url, self.heard = address(ctx, ".uno:InsertGraphic"), []

    def dispatch(self, url, args):
        first_thread(self.ctx, self.open)

    def open(self):
        can = _Can()
        self.picture.addStatusListener(can, self.url)
        self.picture.removeStatusListener(can, self.url)
        if can.on:
            show(self.ctx, self.frame, self.app, Clips)

    def addStatusListener(self, listener, url):
        s = _State(self, listener, url)
        self.heard.append(s)
        self.picture.addStatusListener(s, self.url)

    def removeStatusListener(self, listener, url):
        for s in [s for s in self.heard if s.listener == listener]:
            self.heard.remove(s)
            self.picture.removeStatusListener(s, self.url)


class ChartClipArt(unohelper.Base, XDispatch):
    """LibreOffice has no command for pictures in a chart"""
    def __init__(self, ctx, frame, app, doc):
        self.ctx, self.frame, self.app, self.doc = ctx, frame, app, doc

    def can(self):
        try:
            return not self.doc.isReadonly() and not (self.app == "excel" and self.doc.CurrentController.ActiveSheet.isProtected())
        except Exception:
            return False

    def dispatch(self, url, args):
        first_thread(self.ctx, lambda: self.can() and show(self.ctx, self.frame, self.app, ChartClips))

    def addStatusListener(self, listener, url):
        e = uno.createUnoStruct("com.sun.star.frame.FeatureStateEvent")
        e.Source, e.FeatureURL, e.IsEnabled = self, url, self.can()
        listener.statusChanged(e)

    def removeStatusListener(self, listener, url):
        pass


class Instead(unohelper.Base, XDispatchProviderInterceptor, XInterceptorInfo):
    def __init__(self, ctx, frame, app, chart=None):
        self.ctx, self.frame, self.app, self.chart, self.slave, self.master = ctx, frame, app, chart, None, None

    def getInterceptedURLs(self):
        return tuple(x + "*" for x in SIDEBAR) + (CLIP_ART,) + DECKS

    def queryDispatch(self, url, target, flags):
        real = self.slave.queryDispatch(url, target, flags) if self.slave is not None else None
        try:
            return self.take(url, target, flags, real)
        except Exception as e:                                  # nothing may go back to LibreOffice from here
            log("clips", type(e).__name__, e)
            return real

    def take(self, url, target, flags, real):
        c = url.Complete
        if self.app == "powerpoint" and self.chart is None:     # paneless_ppt.py
            return real
        if c.startswith(SIDEBAR) or c in DECKS and self.app == "excel":
            return real if c == ".uno:Sidebar" and self.chart is None and sidebar(self.frame) else Nothing()     # an open one may be closed
        if c == CLIP_ART:
            if self.chart is not None:
                return ChartClipArt(self.ctx, self.chart, self.app, self.chart.getController().getModel())
            picture = self.slave.queryDispatch(address(self.ctx, ".uno:InsertGraphic"), target, flags)
            return ClipArt(self.ctx, self.frame, self.app, picture) if picture is not None else Nothing()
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


class Opened(unohelper.Base, XFrameActionListener):
    """at the frame of a document: a chart or an equation in it was opened, and has a frame of its own now"""
    def __init__(self, ctx, app):
        self.ctx, self.app, self.last = ctx, app, None

    def frameAction(self, ev):
        try:
            if ev.Action.value != "FRAME_UI_DEACTIVATING":
                return
            now = chart_now(self.ctx)
            if now is not None:
                frame, i = now[2].getCurrentController().getFrame(), (now[1], now[0])
            else:
                frame, i = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx).getCurrentFrame(), ("equation",)
                m = frame.getController().getModel() if frame is not None and frame.getController() else None
                if m is None or not m.supportsService("com.sun.star.formula.FormulaProperties"):
                    return
            if frame != self.last:
                self.last = frame
                frame.registerDispatchProviderInterceptor(Instead(self.ctx, frame, *i))
                no_sidebar(self.ctx, frame)
                soon(self.ctx, lambda: no_sidebar(self.ctx, frame))     # an equation's comes a moment after its frame
        except Exception as e:
            log("chart", type(e).__name__, e)

    def disposing(self, ev):
        self.last = None


def document_map(ctx):
    """where Word's Document Map stood as a window of its own (before it became a pane: paneless-word.xcd), it was too small to be seen, and that is remembered"""
    node = ctx.ServiceManager.createInstanceWithContext("com.sun.star.configuration.ConfigurationProvider", ctx).createInstanceWithArguments(
        "com.sun.star.configuration.ConfigurationUpdateAccess", props(nodepath="/org.openoffice.Office.Views/Windows"))
    if node.hasByName("swriter/10366"):
        n = node.getByName("swriter/10366")
        if "AL:(16," in str(n.UserData.getByName("Data")) and any(0 < int(x or 0) < 60 for x in (n.WindowState or "").split(";")[0].split(",")[2:4]):
            n.WindowState = ""
            n.UserData.replaceByName("Data", "V2,H,0,AL:(4,16,0/0/230/500,230;500)")
            node.commitChanges()


_frames = []


def watch(frame, handler):
    """once for every window of a document"""
    from paneless_shared import program
    app = program(frame)
    if app is None or any(f == frame for f, _ in _frames):
        return
    i = Instead(handler.ctx, frame, app)
    frame.registerDispatchProviderInterceptor(i)
    frame.addFrameActionListener(Opened(handler.ctx, app))
    if app != "powerpoint":
        no_sidebar(handler.ctx, frame)
    if app == "word":
        try:
            document_map(handler.ctx)
        except Exception as e:
            log("document map", type(e).__name__, e)
    _frames.append((frame, i))
    del _frames[:-200]
