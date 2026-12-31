# Excel 2000's comments (release 25): Insert > Comment writes the user's name in bold above an empty line, in Tahoma 8, and is called Edit Comment in a cell that has a comment.
# The comments are LibreOffice's (sheet.Annotations and their drawn boxes), so Undo, files and printing are too.
# An error in here must never get back to LibreOffice.
import uno
import unohelper
from com.sun.star.awt import Size
from com.sun.star.frame import FeatureStateEvent, XDispatch, XDispatchProviderInterceptor, XInterceptorInfo, XStatusListener
from com.sun.star.ui import XContextMenuInterceptor
from com.sun.star.view import XSelectionChangeListener

from paneless_comments import later, user
from paneless_options import first_thread
from paneless_preview import program
from paneless_previewart import log, safe

MINE = ".uno:InsertAnnotation", ".uno:InsertAnnotation?PanelessKey:bool=true"      # the second is Shift+F2 (paneless-excel.xcd)
SIZE = Size(3810, 2090)                                         # 108 x 59.25 points
_frames = []


class Notes(unohelper.Base, XSelectionChangeListener, XContextMenuInterceptor):
    def __init__(self, ctx, frame):
        self.ctx, self.frame, self.ears, self.was = ctx, frame, [], None
        self.view = frame.getController()
        self.view.addSelectionChangeListener(self)
        self.view.registerContextMenuInterceptor(self)

    def notifyContextMenuExecute(self, ev):
        """the right button's Insert Comment is not there in a cell that has a comment"""
        mode = "IGNORED"
        try:
            if self.has():
                box = ev.ActionTriggerContainer
                for i in range(box.getCount())[::-1]:
                    t = box.getByIndex(i)
                    if not t.supportsService("com.sun.star.ui.ActionTriggerSeparator") and t.getPropertyValue("CommandURL") == MINE[0]:
                        box.removeByIndex(i)
                        mode = "CONTINUE_MODIFIED"
        except Exception as e:
            log("notes", type(e).__name__, e)
        return uno.Enum("com.sun.star.ui.ContextMenuInterceptorAction", mode)

    # -- the name in the menu
    def cell(self):
        """the active cell"""
        c = self.frame.getController()
        i, x, y = c.getActiveSheet().getRangeAddress().Sheet, *place(c)
        return c.getModel().getSheets().getByIndex(i).getCellByPosition(x, y)

    def has(self):
        """by the places: the text of a comment from an .xlsx is empty until it was shown once"""
        try:
            c = self.cell()
            at, notes = c.getCellAddress(), c.getSpreadsheet().getAnnotations()
            for i in range(notes.getCount()):
                a = notes.getByIndex(i).getPosition()
                if (a.Column, a.Row) == (at.Column, at.Row):
                    return True
        except Exception as e:
            log("notes", type(e).__name__, e)
        return False

    def selectionChanged(self, _ev):
        try:
            for l, u, real in self.ears[:]:
                self.tell(l, u, real)
        except Exception as e:
            log("notes", type(e).__name__, e)

    def disposing(self, ev):
        self.ears = []
        _frames[:] = [(f, n) for f, n in _frames if n is not self]

    def tell(self, listener, url, real):
        try:
            has = self.has()
            ev = FeatureStateEvent()
            ev.Source, ev.FeatureURL, ev.IsEnabled = self, url, has or real.on
            if has or real.renamed:                             # a text is the menu's new name for it
                ev.State, real.renamed = "Edit Co~mment" if has else "Co~mment", has
            listener.statusChanged(ev)
        except Exception:
            self.ears = [x for x in self.ears if x[0] != listener]

    # -- the command
    def write(self, edit):
        cell, new = self.cell(), not self.has()
        if new:
            sheet, name = cell.getSpreadsheet(), user(self.ctx, self.frame, "excel")[0]
            um = self.frame.getController().getModel().getUndoManager()
            um.enterUndoContext("Insert Comment")
            try:
                sheet.getAnnotations().insertNew(cell.getCellAddress(), name + ":\n ")          # an empty line would not stay
                self.look(cell.getAnnotation().getAnnotationShape(), name)
            finally:
                um.leaveUndoContext()
        edit()

        def end():                                              # behind what is there, and the space goes
            from paneless_boxes import press
            press("End", 115, True)
            if new:
                press("BackSpace", 22)
        later(150, end)

    @staticmethod
    def look(s, name):
        """by a pointer only: after setString LibreOffice kept this text in .ods files, whatever was typed later"""
        s.CharFontName, s.CharHeight = "Tahoma", 8
        k = s.createTextCursor()
        k.gotoStart(False)
        k.goRight(len(name) + 1, True)
        k.CharWeight = 150
        k.gotoEnd(False)
        k.CharWeight = 100
        s.LineColor = 0
        s.LineStartWidth = 130
        s.TextAutoGrowHeight = False
        s.setSize(SIZE)


def place(controller):
    """column and row of the active cell, from the view's data: "zoom;n;tab;...;sheet/..." has them first in the part of the sheet"""
    d = controller.getViewData().split(";")
    part = d[3 + controller.getActiveSheet().getRangeAddress().Sheet]
    x, y = part.replace("+", "/").split("/")[:2]
    return int(x), int(y)


class State(unohelper.Base, XStatusListener):
    on, renamed = True, False

    def __init__(self, tell=None):
        self.told = tell

    def statusChanged(self, ev):
        self.on = ev.IsEnabled
        if self.told is not None:
            safe(self.told)()

    def disposing(self, _ev):
        self.told = None


class Do(unohelper.Base, XDispatch):
    def __init__(self, notes, real, edit, edit_url):
        self.n, self.real, self.edit, self.edit_url, self.states = notes, real, edit, edit_url, []

    def dispatch(self, url, args):
        n, s = self.n, State()
        try:
            self.real.addStatusListener(s, url)
            self.real.removeStatusListener(s, url)
        except Exception:
            pass
        if s.on or n.has():                                     # a protected sheet: LibreOffice says no to both
            first_thread(n.ctx, safe(lambda: n.write(lambda: self.edit.dispatch(self.edit_url, ()))))

    def addStatusListener(self, listener, url):
        s = State(lambda: self.n.tell(listener, url, s))
        self.states.append((listener, s))
        self.n.ears.append((listener, url, s))
        self.real.addStatusListener(s, url)

    def removeStatusListener(self, listener, url):
        self.n.ears = [x for x in self.n.ears if x[0] != listener]
        for l, s in self.states:
            if l == listener:
                self.real.removeStatusListener(s, url)
        self.states = [x for x in self.states if x[0] != listener]


class Instead(unohelper.Base, XDispatchProviderInterceptor, XInterceptorInfo):
    def __init__(self, notes):
        self.n, self.slave, self.master = notes, None, None

    def getInterceptedURLs(self):
        return MINE

    def queryDispatch(self, url, target, flags):
        real = self.slave.queryDispatch(url, target, flags) if self.slave is not None else None
        if url.Complete in MINE and real is not None:
            try:
                u = uno.createUnoStruct("com.sun.star.util.URL")
                u.Complete = ".uno:EditAnnotation"
                u = self.n.ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.URLTransformer", self.n.ctx).parseStrict(u)[1]
                edit = self.slave.queryDispatch(u, target, flags)
                if edit is not None:
                    return Do(self.n, real, edit, u)
            except Exception as e:
                log("notes", type(e).__name__, e)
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
    """once for every window of Excel"""
    if program(frame) != "excel" or any(f == frame for f, _ in _frames):
        return
    try:
        n = Notes(handler.ctx, frame)
        frame.registerDispatchProviderInterceptor(Instead(n))
        _frames.append((frame, n))
    except Exception as e:
        log("notes", type(e).__name__, e)
