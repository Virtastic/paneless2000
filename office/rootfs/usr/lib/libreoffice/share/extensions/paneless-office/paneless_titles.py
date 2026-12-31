# PANELESS office/: Office 2000 window titles for LibreOffice.
#   new documents   -> Document1 / Book1 / Presentation1 (per-session counters, like Office)
#   saved documents -> file name without extension (Win2K hides known extensions)
#   frame title     -> "Document1 - Microsoft Word", "Microsoft Excel - Book1",
#                      "Microsoft PowerPoint - [Presentation1]" (Office 2000 formats)
# UNO job bound to OnNew/OnLoad/OnSaveAsDone/... in Jobs.xcu. Never raises into the office.
import os
import re
import sys
import threading
import urllib.parse

import uno
import unohelper
from com.sun.star.frame import DispatchResultEvent, FeatureStateEvent, XDispatchProvider, XNotifyingDispatch
from com.sun.star.lang import XInitialization
from com.sun.star.task import XJob

KINDS = (
    ("com.sun.star.text.TextDocument", "Document", "{} - Microsoft Word"),
    ("com.sun.star.sheet.SpreadsheetDocument", "Book", "Microsoft Excel - {}"),
    ("com.sun.star.presentation.PresentationDocument", "Presentation", "Microsoft PowerPoint - [{}]"),
)
APP = {"Document": "word", "Book": "excel", "Presentation": "powerpoint"}
_counters = {}
_last = [{"excel": "Book", "powerpoint": "Presentation"}.get(os.environ.get("PANELESS_OFFICE_APP"), "Document")]            # the program whose document was opened last: what New means in the window without a document
_lock = threading.Lock()


def _kind(model):
    for svc, prefix, fmt in KINDS:
        try:
            if model.supportsService(svc):
                # Writer/Web and master documents are TextDocuments too: leave them alone
                if svc.endswith("TextDocument") and (model.supportsService("com.sun.star.text.WebDocument")
                                                    or model.supportsService("com.sun.star.text.GlobalDocument")):
                    return None
                return prefix, fmt
        except Exception:
            return None
    return None


def _doc_name(model, prefix):
    from paneless_readonly import of
    url = model.getURL() or ""
    if not url and of(model):
        return of(model)[0]
    if not url:
        # already named by an earlier event (PyUNO proxies differ per call: keep the name
        # on the model itself)
        try:
            cur = model.getTitle() or ""
        except Exception:
            cur = ""
        if re.fullmatch(prefix + r"[0-9]+", cur):
            return cur
        with _lock:
            n = _counters.get(prefix, 0) + 1
            _counters[prefix] = n
            return "%s%d" % (prefix, n)
    path = urllib.parse.unquote(url.split("?")[0].rstrip("/"))
    base = path.rsplit("/", 1)[-1]
    stem, ext = os.path.splitext(base)
    return stem if stem and ext else base


def _apply(model, tries=0):
    try:
        k = _kind(model)
        if not k:
            return
        prefix, fmt = k
        _last[0] = prefix
        name = _doc_name(model, prefix)
        try:
            model.setTitle(name)
        except Exception:
            pass
        ctrl = model.getCurrentController()
        frame = ctrl.getFrame() if ctrl else None
        if frame is None:
            if tries < 20:
                threading.Timer(0.25, _apply, (model, tries + 1)).start()
            return
        title = fmt.format(name)
        try:
            from paneless_readonly import of
            if model.isReadonly() or of(model):
                title = fmt.format(name + {"Document": " (Read-Only)", "Presentation": " [Read-Only]"}.get(prefix, "  [Read-Only]"))
        except Exception:
            pass
        try:
            from paneless_preview import title as shown           # "(Preview)" in Word
            title = shown(frame, title)
        except Exception:
            pass
        frame.setTitle(title)
    except Exception:
        pass


class Titles(unohelper.Base, XJob):
    def __init__(self, ctx):
        self.ctx = ctx

    def execute(self, args):
        try:
            env = {}
            for a in args:
                if a.Name == "Environment":
                    env = {x.Name: x.Value for x in a.Value}
            model = env.get("Model")
            try:                                    # Regional Options, changed while Office runs
                if "/usr/lib/paneless/cpl2" not in sys.path:
                    sys.path.append("/usr/lib/paneless/cpl2")
                import formats
                formats.live(self.ctx)
            except Exception:
                pass
            if model is not None:
                if env.get("EventName") in ("OnNew", "OnLoad") and (_kind(model) or ("",))[0] == "Document":
                    from paneless_normal import tidy                    # documents of releases 1 to 24: "Normal1"
                    tidy(model)
                _apply(model)
                self.catch(model)
                if model.isReadonly() and _kind(model):
                    from paneless_readonly import opened
                    opened(self.ctx, model, _doc_name(model, _kind(model)[0]), lambda: _apply(model))
        except Exception:
            pass
        return None

    def catch(self, model):
        """LibreOffice's own ways to its Customize window lead to ours"""
        ctrl = model.getCurrentController()
        if ctrl is None or ctrl.getFrame() is None or not _kind(model):
            return
        from paneless_customize import watch
        c = Commands(self.ctx)
        c.frame = ctrl.getFrame()
        watch(c.frame, c)
        import paneless_shared
        paneless_shared.watch(c.frame, c)
        import paneless_preview                    # Print Preview
        paneless_preview.again = _apply
        paneless_preview.watch(c.frame, c)
        if _kind(model)[0] == "Book":        # Excel's boxes (pythonpath/paneless_xl.py)
            import paneless_xl
            paneless_xl.watch(self.ctx, c.frame)
        import paneless_comments                  # Word's comments
        paneless_comments.watch(c.frame, c)
        import paneless_notes                     # Excel's comments
        paneless_notes.watch(c.frame, c)
        import paneless_clips                     # Insert ClipArt, and no sidebar in any program: after the others, it is asked first
        paneless_clips.watch(c.frame, c)


class Commands(unohelper.Base, XInitialization, XDispatchProvider, XNotifyingDispatch):
    """paneless.office:New (a blank document: toolbar), vnd.sun.star.script.paneless:PowerPoint (start without a file; soffice only takes
    commands that begin with .uno, slot, macro or vnd.sun.star.script from its command line) and paneless.office:Options, paneless.office:NewDialog (Tools > Options,
    File > New: pythonpath/paneless_options.py), paneless.office:Customize (Tools > Customize) and paneless.office:AutoText?GROUP&NAME (an AutoText entry on a
    toolbar; both pythonpath/paneless_customize.py), paneless.office:StandardWidth and paneless.office:HeaderFooter (Excel: pythonpath/paneless_excelcells.py), paneless.office:Chart?... (menus of an opened chart: pythonpath/paneless_boxes.py), paneless.office:Show?... (PowerPoint: pythonpath/paneless_ppt.py); any other name is a greyed command"""
    def __init__(self, ctx):
        self.ctx, self.frame = ctx, None

    def initialize(self, args):
        self.frame = args[0] if args else None
        try:                                    # the toolbar of the window without a document asks for its commands: that window has a status bar, too
            from paneless_status import empty
            empty(self.ctx, self.frame)
            from paneless_preview import no_document
            no_document(self.frame)
        except Exception:
            pass

    def queryDispatch(self, url, target, flags):
        return self if url.Complete in ("paneless.office:New", "paneless.office:NewDialog", "paneless.office:Options", "paneless.office:Customize", "paneless.office:Tabs",
                                         "paneless.office:StandardWidth", "paneless.office:HeaderFooter",
                                         "vnd.sun.star.script.paneless:PowerPoint") or url.Complete.startswith(("paneless.office:AutoText?", "paneless.office:Chart?", "paneless.office:PptFormat?", "paneless.office:Shared?", "paneless.office:Show?")) else None

    def queryDispatches(self, requests):
        return tuple(self.queryDispatch(r.FeatureURL, r.FrameName, r.SearchFlags) for r in requests)

    def dispatch(self, url, args):
        from paneless_options import first_thread
        first_thread(self.ctx, lambda: self.open(url, args))

    def dispatchWithNotification(self, url, args, listener):
        """The start command (PowerPoint) comes this way. Office counts it as work that is still to be done until it hears of the end, and does not quit before:
        with dispatch() alone the whole program stayed in memory, without a window, after PowerPoint had been closed"""
        from paneless_options import first_thread

        def go():
            self.open(url, args)
            if listener is not None:
                listener.dispatchFinished(DispatchResultEvent(self, 1, None))              # 1: SUCCESS
        first_thread(self.ctx, go)

    def open(self, url, args):
        try:
            desk = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
            name = url.Complete.partition(":")[2]
            if name == "PowerPoint":
                import paneless_options
                _last[0] = "Presentation"
                paneless_options.powerpoint(self.ctx)
                return
            if name == "Tabs":
                from paneless_word import tabs
                tabs(self.ctx, self.frame or desk.getCurrentFrame())
                return
            if name in ("StandardWidth", "HeaderFooter"):
                from paneless_excelcells import by_name
                by_name(self.ctx, self.frame or desk.getCurrentFrame(), name)
                return
            if name.startswith("AutoText?"):
                from paneless_customize import autotext
                autotext(self.ctx, self.frame or desk.getCurrentFrame(), url.Complete.partition("?")[2])
                return
            if name.startswith("Shared?"):
                from paneless_shared import command
                command(self.ctx, self.frame or desk.getCurrentFrame(), name[7:])
                return
            if name.startswith("Show?"):                            # PowerPoint: pythonpath/paneless_ppt.py
                from paneless_ppt import command
                command(self.ctx, self.frame or desk.getCurrentFrame(), name[5:])
                return
            if name.startswith("PptFormat?"):
                from paneless_pptformat import menu
                menu(self.ctx, self.frame or desk.getCurrentFrame(), name[10:])
                return
            if name.startswith("Chart?"):
                from paneless_boxes import chart
                chart(self.ctx, name[6:])
                return
            if name.startswith("ConfigureDialog"):                  # LibreOffice's own rows, see paneless_customize.py
                name = "Customize"
            self.window(self.frame or desk.getCurrentFrame(), name)
        except Exception as e:
            print("paneless office:", type(e).__name__, e, file=sys.stderr)

    def window(self, frame, name):
        ctrl = frame.getController() if frame else None
        kind = _kind(ctrl.getModel()) if ctrl and ctrl.getModel() else None
        app = APP[kind[0] if kind else _last[0]]
        try:
            from paneless_options import New, Window, blank, ctrl_held, named, show
            if not kind:
                app = named(app)
            if name == "New" or name == "NewDialog" and ctrl_held():
                blank(self.ctx, frame, app)
                return
            what = New if name == "NewDialog" else Window
            if name == "Customize":
                from paneless_customize import Customize as what
            if show(self.ctx, frame, app, what):
                return
        except Exception as e:
            print("paneless office:", type(e).__name__, e, file=sys.stderr)
        if name == "Customize":
            from paneless_customize import original
            original(self.ctx, frame)
            return
        self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.DispatchHelper", self.ctx).executeDispatch(
            frame, ".uno:NewDoc" if name != "Options" else ".uno:OptionsTreeDialog", "", 0, ())

    def addStatusListener(self, listener, url):
        try:
            ev = FeatureStateEvent()
            on = True
            if url.Complete == "paneless.office:Tabs":
                c = self.frame.getController() if self.frame else None
                m = c.getModel() if c else None
                on = m is not None and m.supportsService("com.sun.star.text.TextDocument")
            if url.Complete == "paneless.office:StandardWidth":
                from paneless_excelcells import is_protected
                on = not is_protected(self.frame)
            if url.Complete.startswith("paneless.office:Chart?") and not url.Complete.endswith(("Options", "Clear")):
                from paneless_boxes import chart_now
                on = (chart_now(self.ctx) or ("", ""))[1] == "excel"
            if url.Complete.startswith("paneless.office:Shared?"):
                from paneless_shared import able
                on = able(self.frame, url.Complete[21:])
            if url.Complete.startswith("paneless.office:Show?"):
                from paneless_ppt import state
                on, ev.State = state(self.ctx, self.frame, url.Complete.partition("?")[2])
            if url.Complete.startswith("paneless.office:PptFormat?"):
                from paneless_pptformat import may
                on, ev.State = may(self.frame, url.Complete.partition("?")[2])
            ev.Source, ev.FeatureURL, ev.IsEnabled, ev.Requery = self, url, on, False
            listener.statusChanged(ev)
        except Exception:
            pass

    def removeStatusListener(self, listener, url):
        pass


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(Titles, "org.paneless.office.Titles", ("com.sun.star.task.Job",))
g_ImplementationHelper.addImplementation(Commands, "org.paneless.office.Commands", ("com.sun.star.frame.ProtocolHandler",))
try:
    import paneless_status
    from paneless_status import Bar
    paneless_status.last = _last
    g_ImplementationHelper.addImplementation(Bar, "org.paneless.office.Status", ("com.sun.star.frame.StatusbarController",))
except Exception as e:
    print("paneless office:", type(e).__name__, e, file=sys.stderr)
try:                                         # Excel's Zoom box
    from paneless_zoom import Zoom
    g_ImplementationHelper.addImplementation(Zoom, "org.paneless.office.Zoom", ("com.sun.star.frame.ToolbarController",))
except Exception as e:
    print("paneless office:", type(e).__name__, e, file=sys.stderr)
