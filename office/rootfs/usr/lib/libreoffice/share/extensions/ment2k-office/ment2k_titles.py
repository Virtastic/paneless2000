# MENT2K office/: Office 2000 window titles for LibreOffice.
#   new documents   -> Document1 / Book1 / Presentation1 (per-session counters, like Office)
#   saved documents -> file name without extension (Win2K hides known extensions)
#   frame title     -> "Document1 - Microsoft Word", "Microsoft Excel - Book1",
#                      "Microsoft PowerPoint - [Presentation1]" (Office 2000 formats)
# UNO job bound to OnNew/OnLoad/OnSaveAsDone/... in Jobs.xcu. Never raises into the office.
import os
import re
import threading
import urllib.parse

import uno
import unohelper
from com.sun.star.task import XJob

KINDS = (
    ("com.sun.star.text.TextDocument", "Document", "{} - Microsoft Word"),
    ("com.sun.star.sheet.SpreadsheetDocument", "Book", "Microsoft Excel - {}"),
    ("com.sun.star.presentation.PresentationDocument", "Presentation", "Microsoft PowerPoint - [{}]"),
)
_counters = {}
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
        except Exception:
            pass
        return None


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(Titles, "org.ment2k.office.Titles", ("com.sun.star.task.Job",))
