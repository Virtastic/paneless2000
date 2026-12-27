# MENT2K office/: Office 2000 window titles for LibreOffice.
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
from com.sun.star.frame import FeatureStateEvent, XDispatch, XDispatchProvider
from com.sun.star.lang import XInitialization
from com.sun.star.task import XJob

KINDS = (
    ("com.sun.star.text.TextDocument", "Document", "{} - Microsoft Word"),
    ("com.sun.star.sheet.SpreadsheetDocument", "Book", "Microsoft Excel - {}"),
    ("com.sun.star.presentation.PresentationDocument", "Presentation", "Microsoft PowerPoint - [{}]"),
)
APP = {"Document": "word", "Book": "excel", "Presentation": "powerpoint"}
_counters = {}
_last = [{"excel": "Book", "powerpoint": "Presentation"}.get(os.environ.get("MENT2K_OFFICE_APP"), "Document")]            # the program whose document was opened last: what New means in the window without a document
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
    url = model.getURL() or ""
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
            if model.isReadonly():
                title += " (Read-Only)" if prefix != "Presentation" else ""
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
            if model is not None:
                _apply(model)
                self.catch(model)
        except Exception:
            pass
        return None

    def catch(self, model):
        """LibreOffice's own ways to its Customize window lead to ours"""
        ctrl = model.getCurrentController()
        if ctrl is None or ctrl.getFrame() is None or not _kind(model):
            return
        from ment2k_customize import watch
        c = Commands(self.ctx)
        c.frame = ctrl.getFrame()
        watch(c.frame, c)


class Commands(unohelper.Base, XInitialization, XDispatchProvider, XDispatch):
    """ment2k.office:New (a blank document: toolbar), vnd.sun.star.script.ment2k:PowerPoint (start without a file; soffice only takes
    commands that begin with .uno, slot, macro or vnd.sun.star.script from its command line) and ment2k.office:Options, ment2k.office:NewDialog (Tools > Options,
    File > New: pythonpath/ment2k_options.py), ment2k.office:Customize (Tools > Customize) and ment2k.office:AutoText?GROUP&NAME (an AutoText entry on a
    toolbar; both pythonpath/ment2k_customize.py); any other name is a greyed command"""
    def __init__(self, ctx):
        self.ctx, self.frame = ctx, None

    def initialize(self, args):
        self.frame = args[0] if args else None

    def queryDispatch(self, url, target, flags):
        return self if url.Complete in ("ment2k.office:New", "ment2k.office:NewDialog", "ment2k.office:Options", "ment2k.office:Customize",
                                         "vnd.sun.star.script.ment2k:PowerPoint") or url.Complete.startswith("ment2k.office:AutoText?") else None

    def queryDispatches(self, requests):
        return tuple(self.queryDispatch(r.FeatureURL, r.FrameName, r.SearchFlags) for r in requests)

    def dispatch(self, url, args):
        try:
            desk = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
            name = url.Complete.partition(":")[2]
            if name == "PowerPoint":
                import ment2k_options
                _last[0] = "Presentation"
                ment2k_options.powerpoint(self.ctx)
                return
            if name.startswith("AutoText?"):
                from ment2k_customize import autotext
                autotext(self.ctx, self.frame or desk.getCurrentFrame(), url.Complete.partition("?")[2])
                return
            if name.startswith("ConfigureDialog"):                  # LibreOffice's own rows, see ment2k_customize.py
                name = "Customize"
            self.window(self.frame or desk.getCurrentFrame(), name)
        except Exception as e:
            print("ment2k office:", type(e).__name__, e, file=sys.stderr)

    def window(self, frame, name):
        ctrl = frame.getController() if frame else None
        kind = _kind(ctrl.getModel()) if ctrl and ctrl.getModel() else None
        app = APP[kind[0] if kind else _last[0]]
        try:
            from ment2k_options import New, Window, blank, ctrl_held, named, show
            if not kind:
                app = named(app)
            if name == "New" or name == "NewDialog" and ctrl_held():
                blank(self.ctx, frame, app)
                return
            what = New if name == "NewDialog" else Window
            if name == "Customize":
                from ment2k_customize import Customize as what
            if show(self.ctx, frame, app, what):
                return
        except Exception as e:
            print("ment2k office:", type(e).__name__, e, file=sys.stderr)
        if name == "Customize":
            from ment2k_customize import original
            original(self.ctx, frame)
            return
        self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.DispatchHelper", self.ctx).executeDispatch(
            frame, ".uno:NewDoc" if name != "Options" else ".uno:OptionsTreeDialog", "", 0, ())

    def addStatusListener(self, listener, url):
        try:
            ev = FeatureStateEvent()
            ev.Source, ev.FeatureURL, ev.IsEnabled, ev.Requery = self, url, True, False
            listener.statusChanged(ev)
        except Exception:
            pass

    def removeStatusListener(self, listener, url):
        pass


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(Titles, "org.ment2k.office.Titles", ("com.sun.star.task.Job",))
g_ImplementationHelper.addImplementation(Commands, "org.ment2k.office.Commands", ("com.sun.star.frame.ProtocolHandler",))
try:
    from ment2k_status import Bar
    g_ImplementationHelper.addImplementation(Bar, "org.ment2k.office.Status", ("com.sun.star.frame.StatusbarController",))
except Exception as e:
    print("ment2k office:", type(e).__name__, e, file=sys.stderr)
