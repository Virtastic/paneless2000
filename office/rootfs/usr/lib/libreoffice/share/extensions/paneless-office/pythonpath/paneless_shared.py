# Office 2000's boxes that Word, Excel and PowerPoint share: Zoom, Spelling, Language, AutoCorrect, Insert Hyperlink, Properties, Macros and the others in BOXES.
# The windows are /usr/lib/paneless/office-options/sharedboxes.py and spellboxes.py; watch() puts them in the place of LibreOffice's own.
import uno
import unohelper
from com.sun.star.frame import XDispatch, XDispatchProviderInterceptor, XInterceptorInfo, XStatusListener

from paneless_boxes import Box, log
from paneless_options import FACTORY, first_thread, show

PLAIN = {"KeyModifier", "Referer", "SynchronMode", "PanelessKey"}


class Zoom(Box):
    kind = "Zoom"
    TYPES = {"page": 1, "text": 0, "whole": 2}

    def views(self):
        return self.s.ctrl.getViewSettings() if self.app == "word" else self.s.ctrl

    def values(self):
        v = self.views()
        how = {x: k for k, x in self.TYPES.items()}.get(v.ZoomType, "") if self.app == "word" else ""
        now = {"how": how or v.ZoomValue, "percent": v.ZoomValue}
        out = {"values": now}
        if self.app == "word":
            out["fits"] = self.fits()
            out["web"] = self.doc.CurrentController.ViewSettings.ShowOnlineLayout
        if self.app == "excel":
            out["fit"] = self.fit_cells()
        if self.app == "powerpoint":
            out["fit"] = v.ZoomValue if v.ZoomType == 2 else None
        return out

    def room(self):
        """the size of the document's window in pixels, without the scroll bars and rulers"""
        w = self.s.frame.ComponentWindow.PosSize
        return w.Width - 40, w.Height - 40

    def page(self):
        st = self.doc.StyleFamilies.getByName("PageStyles").getByName(self.s.ctrl.ViewCursor.PageStyleName)
        return st.Width, st.Height, st.LeftMargin, st.RightMargin

    def fits(self):
        """what each of the ways would come to, for the preview"""
        (w, h), (pw, ph, left, right) = self.room(), self.page()
        k = 2540 / 96 * 100
        def cut(x): return max(20, min(600, int(x)))
        return {"page": cut(w * k / pw), "text": cut(w * k / max(1, pw - left - right)), "whole": cut(min(w * k / pw, h * k / ph)), "w": w * k, "h": h * k, "pw": pw, "ph": ph}

    def fit_cells(self):
        try:
            s = self.doc.CurrentSelection.Size
            w, h = self.room()
            k = 2540 / 96 * 100
            return max(20, min(400, int(min(w * k / s.Width, h * k / s.Height) * .95)))
        except Exception:
            return None

    def done(self, v):
        c, how, n = self.views(), v["how"], v["percent"]
        if self.app == "word":
            if how == "many":
                self.s.run(".uno:ViewLayout", **{"ViewLayout.Columns": uno.Any("short", v["pages"][0]), "ViewLayout.BookMode": False})
                many.add(self.doc.RuntimeUID)
            elif self.doc.RuntimeUID in many:                   # back to as many pages beside each other as there is room for
                many.discard(self.doc.RuntimeUID)
                self.s.run(".uno:ViewLayout", **{"ViewLayout.Columns": uno.Any("short", 0), "ViewLayout.BookMode": False})
            if how in self.TYPES:
                c.ZoomType = self.TYPES[how]
                return
        elif how == "fit" and self.app == "powerpoint":
            c.ZoomType = 2
            return
        c.ZoomType = 3
        c.ZoomValue = n


many = set()                                    # documents whose pages stand beside each other by Many pages


def boxes():
    """command -> box, for each program; a name without a colon is a box LibreOffice has no command for: paneless.office:Shared?NAME"""
    from paneless_autocorrect import AutoCorrect, AutoText
    from paneless_compare import Compare, Merge, MergeBooks
    from paneless_docs import Changes, HighlightChanges, PasteSpecial, Properties, Protect
    from paneless_link import Hyperlink
    from paneless_macros import Macros
    from paneless_objects import InsertObject, Links, TrackExcel
    from paneless_spell import Language, Spelling
    from paneless_xlchanges import SelectChanges
    return {"all": {".uno:Zoom": Zoom, ".uno:SpellDialog": Spelling, ".uno:SpellingAndGrammarDialog": Spelling, ".uno:SpellingAndGrammarDialog?PanelessKey:bool=true": Spelling,
                    ".uno:AutoCorrectDlg": AutoCorrect, ".uno:HyperlinkDialog": Hyperlink, ".uno:EditHyperlink": Hyperlink, ".uno:InsertObject": InsertObject,
                    ".uno:SetDocumentProperties": Properties, ".uno:MacroDialog": Macros, ".uno:RunMacro": Macros},
            "word": {"Language": Language, "AutoText": AutoText, ".uno:EditGlossary": AutoText, ".uno:PasteSpecial": PasteSpecial, ".uno:LinkDialog": Links,
                     "HighlightChanges": HighlightChanges, ".uno:AcceptTrackedChanges": Changes, ".uno:ProtectTraceChangeMode": Protect, ".uno:CompareDocuments": Compare, ".uno:MergeDocuments": Merge},
            "excel": {".uno:EditLinks": Links, ".uno:TraceChangeMode": TrackExcel, ".uno:AcceptChanges": SelectChanges, ".uno:MergeDocuments": MergeBooks},
            "powerpoint": {"Language": Language, ".uno:PasteSpecial": PasteSpecial, ".uno:ManageLinks": Links}}


def program(frame):
    m = frame.getController().getModel() if frame is not None and frame.getController() else None
    if m is None or m.supportsService("com.sun.star.text.WebDocument"):
        return None
    return next((a for a, k in FACTORY.items() if m.supportsService(k)), None)


def box_for(app, command):
    t = boxes()
    return t[app].get(command) or t["all"].get(command)


def able(frame, name):
    return program(frame) is not None


def command(ctx, frame, name):
    """paneless.office:Shared?NAME: a box that LibreOffice has no command for"""
    app = program(frame)
    what = app and box_for(app, name)
    if what:
        show(ctx, frame, app, what)


class _Can(unohelper.Base, XStatusListener):
    on = True

    def statusChanged(self, ev):
        self.on = ev.IsEnabled

    def disposing(self, ev):
        pass


class Taken(unohelper.Base, XDispatch):
    """a command of LibreOffice whose box is Office's; with values (toolbars, macros) it stays LibreOffice's"""
    def __init__(self, ctx, frame, app, what, real):
        self.ctx, self.frame, self.app, self.what, self.real = ctx, frame, app, what, real

    def dispatch(self, url, args):
        def go():
            try:
                self.open(url, args)
            except Exception as e:                              # an error that came back to LibreOffice would end the program
                log("shared", url.Complete, type(e).__name__, e)
        first_thread(self.ctx, go)

    def open(self, url, args):
        import paneless_xlchanges
        if not paneless_xlchanges._real and not [a for a in args if a.Name not in PLAIN]:
            can = _Can()
            self.real.addStatusListener(can, url)
            self.real.removeStatusListener(can, url)
            if not can.on:
                return
            if hasattr(self.what, "start"):
                self.what.start(self.ctx, self.frame, self.app)
                return
            if show(self.ctx, self.frame, self.app, self.what):
                return
        self.real.dispatch(url, args)

    def addStatusListener(self, listener, url):
        self.real.addStatusListener(listener, url)

    def removeStatusListener(self, listener, url):
        self.real.removeStatusListener(listener, url)


class Instead(unohelper.Base, XDispatchProviderInterceptor, XInterceptorInfo):
    """these commands of a document's window open our boxes, from wherever they come: menu, key, toolbar, right click"""
    def __init__(self, handler, app):
        self.handler, self.app, self.slave, self.master = handler, app, None, None
        t = boxes()
        self.mine = {k: v for k, v in dict(t["all"], **t[app]).items() if ":" in k}

    def getInterceptedURLs(self):
        return tuple(self.mine)

    def queryDispatch(self, url, target, flags):
        real = self.slave.queryDispatch(url, target, flags) if self.slave is not None else None
        what = self.mine.get(url.Complete)
        if what is None or real is None:
            return real
        return Taken(self.handler.ctx, self.handler.frame, self.app, what, real)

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


_frames = []


def watch(frame, handler):
    """once for every frame"""
    app = program(frame)
    if app is None or any(f == frame for f, _ in _frames):
        return
    try:
        i = Instead(handler, app)
    except Exception as e:
        log("shared", type(e).__name__, e)
        return
    frame.registerDispatchProviderInterceptor(i)
    _frames.append((frame, i))
    del _frames[:-200]
