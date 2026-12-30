# Tools > Options of Word, Excel and PowerPoint 2000: the half that runs inside Office.
# The window is a program of its own (/usr/lib/paneless/office-options/window.py), so none of its style reaches Office.  It gets
# one line of JSON with the present values and answers with lines of JSON: {"set": {...}} (what was changed), {"do": "..."},
# {"cells": "A1:A5"}.  A value that is missing here has nothing behind it in Office: the window shows that control grey.
# Everything that touches Office runs on its main thread (AsyncCallback); only the reading of the pipe is a thread.
import json
import os
import re
import subprocess
import sys
import threading

import uno
import unohelper
from com.sun.star.awt import KeyEvent, XCallback
from com.sun.star.beans import PropertyValue
from com.sun.star.frame import XStatusListener
from com.sun.star.util import URL, Date

WINDOW = "/usr/lib/paneless/office-options/window.py"
NEW = "/usr/lib/paneless/office-options/new.py"
STARTUP = "/usr/local/bin/paneless-powerpoint-startup"
MODULE = {"word": "swriter", "excel": "scalc", "powerpoint": "simpress"}
STATUSBAR = "private:resource/statusbar/statusbar"
INSERT = 1285                                   # com.sun.star.awt.Key.INSERT
FACTORY = {"word": "com.sun.star.text.TextDocument", "excel": "com.sun.star.sheet.SpreadsheetDocument",
           "powerpoint": "com.sun.star.presentation.PresentationDocument"}
FILTERS = {"word": ("MS Word 97", "MS Word 2007 XML", "Rich Text Format", "writer8"),
           "excel": ("MS Excel 97", "Calc MS Excel 2007 XML", "calc8"),
           "powerpoint": ("MS PowerPoint 97", "Impress MS PowerPoint 2007 XML", "impress8")}
EXT = {"MS Word 97": " (*.doc)", "MS Word 2007 XML": " (*.docx)", "Rich Text Format": " (*.rtf)", "writer8": " (*.odt)"}      # Word names them
MARKS = (("tabs", "ShowTabstops"), ("spaces", "ShowSpaces"), ("paras", "ShowParaBreaks"), ("hidden", "ShowHiddenCharacters"),
         ("hyphens", "ShowSoftHyphens"))
PLACES = (("Documents", "Work"), ("Clipart pictures", "Graphic"), ("User templates", "Template_writable"),
          ("Workgroup templates", "Template_user"), ("User options", "UserConfig_writable"), ("AutoRecover files", "Backup"),
          ("Tools", "Dictionary_writable"), ("Startup", "AutoText_writable"))
PPT_INI = os.path.expanduser("~/.config/paneless/powerpoint.ini")
_open = []                                      # the one window that is open


def log(*a):
    print("paneless office:", *a, file=sys.stderr, flush=True)


class _Later(unohelper.Base, XCallback):
    def __init__(self, fn):
        self.fn = fn

    def notify(self, _data):
        try:
            self.fn()
        except Exception as e:
            log(type(e).__name__, e)


class _State(unohelper.Base, XStatusListener):
    value = None

    def statusChanged(self, ev):
        self.value = ev.State

    def disposing(self, _ev):
        pass


class Settings:
    """Reads and writes what the window shows"""

    def __init__(self, ctx, frame, app):
        self.ctx, self.frame, self.app = ctx, frame, app
        self.ctrl = frame.getController() if frame else None
        self.doc = self.ctrl.getModel() if self.ctrl else None
        if self.doc is not None and not self.doc.supportsService(FACTORY[app]):
            self.doc = None
        self.view = self.settings = None
        if self.doc is None:                    # the window without a document: LibreOffice crashes in text.GlobalSettings as long as
            try:                                # no Writer document has loaded its module; an empty one without a window does
                self.new(FACTORY[app]).close(True)
            except Exception as e:
                log("module", type(e).__name__, e)
        else:
            try:
                self.settings = self.doc.createInstance("com.sun.star.document.Settings")
            except Exception:
                pass
            if app == "word":
                self.view = self.ctrl.getViewSettings()

    def new(self, name):
        return self.ctx.ServiceManager.createInstanceWithContext(name, self.ctx)

    # -- the ways a setting is kept
    def conf(self, path, write=False):
        a = PropertyValue()
        a.Name, a.Value = "nodepath", "/org.openoffice." + ("" if path.startswith(("Setup/", "UserProfile/")) else "Office.") + path
        return self.new("com.sun.star.configuration.ConfigurationProvider").createInstanceWithArguments(
            "com.sun.star.configuration.Configuration%sAccess" % ("Update" if write else ""), (a,))

    def get(self, path, name):
        return self.conf(path).getPropertyValue(name)

    def put(self, path, name, value):
        if self.conf(path).getPropertyValue(name) != value:
            c = self.conf(path, True)
            c.setPropertyValue(name, value)
            c.commitChanges()

    def url(self, command):
        u = URL()
        u.Complete = command
        return self.new("com.sun.star.util.URLTransformer").parseStrict(u)[1]

    def state(self, command):
        u, s = self.url(command), _State()
        d = self.frame.queryDispatch(u, "", 0)
        if d is None:
            return None
        d.addStatusListener(s, u)
        d.removeStatusListener(s, u)
        return s.value

    def run(self, command, **args):
        ps = []
        for k, v in args.items():
            p = PropertyValue()
            p.Name, p.Value = k, v
            ps.append(p)
        self.new("com.sun.star.frame.DispatchHelper").executeDispatch(self.frame, command, "", 0, tuple(ps))

    def writer(self):
        """the views that take a setting: this document's and the one for documents opened later"""
        g = self.new("com.sun.star.text.GlobalSettings").ViewSettings
        return [g] + ([self.view] if self.view is not None else [])

    # -- tables: key -> (read, write)
    def table(self):
        t = {}

        def conf(key, path, name, inv=False, only=None):
            t[key] = (lambda: self.get(path, name) if not inv else not self.get(path, name),
                      lambda v: self.put(path, name, not v if inv else v))

        def on(key, obj, name, inv=False):
            if obj is not None:
                t[key] = (lambda: bool(getattr(obj, name)) != inv, lambda v: setattr(obj, name, bool(v) != inv))

        def value(key, obj, name):
            if obj is not None:
                t[key] = (lambda: getattr(obj, name), lambda v: setattr(obj, name, v))

        # all three
        conf("recent", "Common/History", "PickListSize")
        conf("props", "Common/Save/Document", "EditProperty")
        conf("autorec", "Recovery/AutoSave", "Enabled")
        conf("autorec_min", "Recovery/AutoSave", "TimeIntervall")
        conf("spell_type", "Linguistic/SpellChecking", "IsSpellAuto")
        conf("spell_upper", "Linguistic/SpellChecking", "IsSpellUpperCase", True)
        conf("spell_digits", "Linguistic/SpellChecking", "IsSpellWithDigits", True)
        t["user"] = (self.user, self.set_user)
        conf("initials", "UserProfile/Data", "initials")
        fac = "Setup/Office/Factories/" + FACTORY[self.app]
        conf("format", fac, "ooSetupFactoryDefaultFilter")
        paths = self.new("com.sun.star.util.PathSettings")

        def folder(p):                                          # Template_user: further folders with templates, a list
            v = getattr(paths, p)
            return v if isinstance(v, str) else (tuple(v) + ("",))[0]
        t["places"] = (lambda: [[n, p, folder(p)] for n, p in PLACES],
                       lambda v: [setattr(paths, p, (u,) if p == "Template_user" else u) for n, p, u in v if u and folder(p) != u])
        t["work"] = (lambda: paths.Work, lambda v: setattr(paths, "Work", v))
        if self.doc is not None:
            lm = self.frame.LayoutManager
            t["statusbar"] = (lambda: lm.isElementVisible(STATUSBAR),
                              lambda v: (lm.showElement if v else lm.hideElement)(STATUSBAR))
        getattr(self, "table_" + self.app)(t, conf, on, value)
        return t

    def table_word(self, t, conf, on, value):
        W = "Writer/"

        def view(key, name, inv=False):
            vs = self.writer()
            t[key] = (lambda: bool(getattr(vs[-1], name)) != inv, lambda v: [setattr(o, name, bool(v) != inv) for o in vs])
        for key, name, inv in (("tips", "ShowContentTips", False), ("hscroll", "ShowHoriScrollBar", False), ("vscroll", "ShowVertScrollBar", False),
                               ("bookmarks", "ShowBookmarks", False), ("placeholders", "ShowGraphics", True), ("codes", "ShowFieldCommands", False),
                               ("shading", "ShowTextFieldBackground", False), ("drawings", "ShowDrawings", False),
                               ("bounds", "ShowTextBoundaries", False), ("vruler", "ShowVertRuler", False)):
            view(key, name, inv)
        t["marks"] = (self.marks, self.set_marks)
        t["units"] = (lambda: self.get(W + "Layout/Other", "MeasureUnit"), self.set_units)
        t["links"] = (lambda: self.get(W + "Content/Update", "Link") == 2, lambda v: self.put(W + "Content/Update", "Link", 2 if v else 1))
        t["blue"] = (self.blue, self.set_blue)
        conf("dragdrop", W + "Cursor/Option", "AllowDragDrop")
        conf("clicktype", W + "Cursor/DirectCursor", "UseDirectCursor")
        t["inspaste"] = (lambda: self.insert_key() == ".uno:Paste", self.set_insert_key)
        if self.doc is not None:
            t["overtype"] = (lambda: self.state(".uno:InsertMode") is False,
                             lambda v: self.run(".uno:InsertMode") if (self.state(".uno:InsertMode") is False) != v else None)
        printing = [self.new("com.sun.star.text.GlobalSettings").PrintSettings] + ([self.settings] if self.settings is not None else [])

        def printed(key, names, yes=True, no=False):
            t[key] = (lambda: getattr(printing[-1], names[0]) != no, lambda v: [setattr(o, n, yes if v else no) for o in printing for n in names])
        printed("print_notes", ["PrintAnnotationMode"], 2, 0)
        printed("print_hidden", ["PrintHiddenText"])
        printed("print_drawings", ["PrintGraphics", "PrintDrawings"])
        conf("backup", "Common/Save/Document", "CreateBackup")
        on("embed", self.settings, "EmbedFonts")
        on("embed_used", self.settings, "EmbedOnlyUsedFonts")
        on("readonly", self.settings, "LoadReadonly")
        for k, n in (("ins", "Insert"), ("del", "Delete"), ("fmt", "ChangedAttribute")):
            conf(k + "_mark", W + "Revision/TextDisplay/" + n, "Attribute")
            conf(k + "_color", W + "Revision/TextDisplay/" + n, "Color")
        conf("line_mark", W + "Revision/LinesChanged", "Mark")
        conf("line_color", W + "Revision/LinesChanged", "Color")
        t["address"] = (self.address, self.set_address)
        for key, name, inv in (("c_leading", "AddExternalLeading", True), ("c_shift", "DoNotJustifyLinesWithManualBreak", False),
                               ("c_html", "AddParaTableSpacing", False), ("c_trail", "MsWordCompTrailingBlanks", True)):
            on(key, self.settings, name, inv)
        if self.settings is not None:
            s = self.settings
            t["c_printer"] = (lambda: s.PrinterIndependentLayout == 1, lambda v: setattr(s, "PrinterIndependentLayout", 1 if v else 3))
        if self.proof():
            conf("gram_type", "Linguistic/GrammarChecking", "IsAutoCheck")
            conf("gram_spell", "Linguistic/GrammarChecking", "IsInteractiveCheck")

    def table_excel(self, t, conf, on, value):
        c, d = self.ctrl if self.doc is not None else None, self.doc
        for key, name in (("breaks", "ShowPageBreaks"), ("formulas", "ShowFormulas"), ("grid", "ShowGrid"), ("headers", "HasColumnRowHeaders"),
                          ("outline", "IsOutlineSymbolsSet"), ("zeros", "ShowZeroValues"), ("hscroll", "HasHorizontalScrollBar"),
                          ("vscroll", "HasVerticalScrollBar"), ("sheettabs", "HasSheetTabs")):
            on(key, c, name)
        value("gridcolor", c, "GridColor")
        g = self.new("com.sun.star.sheet.GlobalSheetSettings")
        if d is not None:
            t["formulabar"] = (lambda: bool(self.state(".uno:InputLineVisible")),
                               lambda v: self.run(".uno:InputLineVisible") if bool(self.state(".uno:InputLineVisible")) != v else None)
            t["objects"] = (lambda: {0: 0, 2: 1, 1: 2}.get(c.ShowObjects, 0),
                            lambda v: [setattr(c, n, (0, 2, 1)[v]) for n in ("ShowObjects", "ShowCharts", "ShowDrawing")])
            t["comments"] = (self.comments, self.set_comments)
            t["auto"] = (d.isAutomaticCalculationEnabled, d.enableAutomaticCalculation)
            t["date1904"] = (lambda: d.NullDate.Year == 1904, lambda v: setattr(d, "NullDate", Date(1, 1, 1904) if v else Date(30, 12, 1899)))
        on("iterate", d, "IsIterationEnabled")
        value("iter_max", d, "IterationCount")
        value("iter_change", d, "IterationEpsilon")
        on("precision", d, "CalcAsShown")
        on("labels", d, "LookUpLabels")
        on("overwrite", g, "ReplaceCellsWarning")
        on("moveenter", g, "MoveSelection")
        value("direction", g, "MoveDirection")
        on("autocomplete", g, "DoAutoComplete")
        on("extend", g, "ExtendFormat")
        t["asklinks"] = (lambda: g.LinkUpdateMode == 2, lambda v: setattr(g, "LinkUpdateMode", 2 if v else 0))
        t["r1c1"] = (lambda: self.get("Calc/Formula/Syntax", "Grammar") == 2, lambda v: self.put("Calc/Formula/Syntax", "Grammar", 2 if v else 1))
        conf("sheets", "Calc/Defaults/Sheet", "SheetCount")
        t["lists"] = (lambda: self.lists(g.UserLists), lambda v: setattr(g, "UserLists", tuple(v)))

    def table_powerpoint(self, t, conf, on, value):
        s = self.settings
        t["startbox"] = (lambda: self.ini("show_startup_dialog"), lambda v: self.set_ini("show_startup_dialog", v))
        t["newslide"] = (lambda: self.ini("show_new_slide_dialog"), lambda v: self.set_ini("show_new_slide_dialog", v))
        if self.doc is not None:
            t["ruler"] = (lambda: bool(self.state(".uno:ShowRuler")),
                          lambda v: self.run(".uno:ShowRuler") if bool(self.state(".uno:ShowRuler")) != v else None)
        for k, name in (("popupbutton", "button"), ("rightmenu", "rightmenu"), ("blackend", "blackend")):     # a running show asks for them (paneless_show.py)
            t[k] = (lambda n=name: self.ini(n, "show"), lambda v, n=name: self.set_ini(n, v, "show"))
        conf("undo", "Common/Undo", "Steps")
        t["smartquotes"] = (lambda: self.get("Common/AutoCorrect", "ReplaceDoubleQuote"),
                            lambda v: [self.put("Common/AutoCorrect", n, v) for n in ("ReplaceDoubleQuote", "ReplaceSingleQuote")])
        if s is not None:
            t["printwhat"] = (self.printwhat, self.set_printwhat)
            t["quality"] = (lambda: s.PrintQuality, lambda v: setattr(s, "PrintQuality", v))
        on("fitpaper", s, "IsPrintFitPage")
        on("hiddenslides", s, "IsPrintHiddenPages")

    # -- settings that are kept in another way than Office 2000 shows them
    def marks(self):
        """Word: each mark by itself and All.  LibreOffice: one switch (the button with the paragraph sign) and what it shows"""
        v = self.writer()[-1]
        if not v.ShowNonprintingCharacters:
            return {"all": False, **{k: False for k, _ in MARKS}}
        m = {k: bool(getattr(v, n)) for k, n in MARKS}
        return dict(m, all=all(m.values()))

    def set_marks(self, m):
        some = m["all"] or any(m[k] for k, _ in MARKS)
        for v in self.writer():
            for k, n in MARKS:
                setattr(v, n, m["all"] or not some or bool(m[k]))      # none: the button shows them all again
            v.ShowNonprintingCharacters = bool(some)

    def set_units(self, u):
        self.put("Writer/Layout/Other", "MeasureUnit", u)
        for v in self.writer():
            v.HorizontalRulerMetric = v.VerticalRulerMetric = u

    def blue_nodes(self, write=False):
        name = self.get("UI/ColorScheme", "CurrentColorScheme")
        return self.conf("UI/ColorScheme/ColorSchemes/" + name, write)

    def blue(self):
        return self.blue_nodes().getByName("DocColor").getPropertyValue("Color") == 0x000080

    def set_blue(self, on):
        c = self.blue_nodes(True)
        c.getByName("DocColor").setPropertyValue("Color", 0x000080 if on else None)
        c.commitChanges()

    def insert_key(self, new=None):
        sup = self.new("com.sun.star.ui.ModuleUIConfigurationManagerSupplier")
        keys = sup.getUIConfigurationManager(FACTORY["word"]).getShortCutManager()
        ev = KeyEvent()
        ev.KeyCode = INSERT
        if new:
            keys.setKeyEvent(ev, new)
            keys.store()
        try:
            return keys.getCommandByKeyEvent(ev)
        except Exception:
            return ""

    def set_insert_key(self, on):
        self.insert_key(".uno:Paste" if on else ".uno:InsertMode")

    def proof(self):
        from com.sun.star.lang import Locale
        return bool(self.new("com.sun.star.linguistic2.LinguServiceManager").getAvailableServices(
            "com.sun.star.linguistic2.Proofreader", Locale("en", "US", "")))

    def user(self):
        return " ".join(x for x in (self.get("UserProfile/Data", n) for n in ("givenname", "sn")) if x)

    def set_user(self, name):
        first, _, last = name.strip().rpartition(" ")
        self.put("UserProfile/Data", "givenname", first or last)
        self.put("UserProfile/Data", "sn", last if first else "")

    def address(self):
        street, city, state, code = (self.get("UserProfile/Data", n) or "" for n in ("street", "l", "st", "postalcode"))
        tail = ", ".join(x for x in (city, " ".join(y for y in (state, code) if y)) if x)
        return "\n".join(x for x in (street, tail) if x)

    def set_address(self, text):
        lines = [x.strip() for x in text.strip().splitlines()]
        city = state = code = ""
        m = re.fullmatch(r"([^,]+), *([A-Za-z]{2}) +([0-9][0-9-]*)", lines[-1]) if len(lines) > 1 else None
        if m:
            (city, state, code), lines = m.groups(), lines[:-1]
        for n, v in (("street", "\n".join(lines)), ("l", city), ("st", state), ("postalcode", code)):
            self.put("UserProfile/Data", n, v)

    def notes(self):
        sheets = self.doc.Sheets
        for i in range(sheets.Count):
            a = sheets.getByIndex(i).Annotations
            for j in range(a.Count):
                yield a.getByIndex(j)

    def comments(self):
        if not self.ctrl.ShowNotes:
            return 0
        seen = [n.IsVisible for n in self.notes()]
        return 2 if seen and all(seen) else 1

    def set_comments(self, v):
        self.ctrl.ShowNotes = v > 0
        for n in self.notes():
            n.IsVisible = v == 2

    @staticmethod
    def lists(all):
        """Excel has the days and months; LibreOffice adds those of the Hebrew calendar by itself"""
        out = []
        for x in all:
            if x not in out and not x.startswith(("Nissan,", "Nisan,", "Tishri,")) and not x.endswith(",Shabbat"):
                out.append(x)
        return out

    def ini(self, key, part="startup"):
        import configparser
        c = configparser.ConfigParser()
        c.read(PPT_INI)
        return c.get(part, key, fallback="yes") != "no"

    def set_ini(self, key, on, part="startup"):
        import configparser
        c = configparser.ConfigParser()
        c.read(PPT_INI)
        if not c.has_section(part):
            c.add_section(part)
        c.set(part, key, "yes" if on else "no")
        os.makedirs(os.path.dirname(PPT_INI), exist_ok=True)
        with open(PPT_INI, "w") as f:
            c.write(f)

    def printwhat(self):
        s = self.settings
        if s.IsPrintHandout:
            return "h%d" % s.SlidesPerHandout
        return "n" if s.IsPrintNotes else "o" if s.IsPrintOutline else "s"

    def set_printwhat(self, v):
        s = self.settings
        s.IsPrintDrawing, s.IsPrintNotes, s.IsPrintOutline, s.IsPrintHandout = v == "s", v == "n", v == "o", v[0] == "h"
        if v[0] == "h":
            s.SlidesPerHandout = int(v[1:])

    # -- the three things the window asks for
    def read(self):
        out = {}
        for k, (get, _) in self.table().items():
            try:
                v = get()
                if v is not None:
                    out[k] = v
            except Exception as e:
                log("read", k, type(e).__name__, e)
        ff = self.new("com.sun.star.document.FilterFactory")
        names = []
        for f in FILTERS[self.app] + ((out["format"],) if out.get("format") not in FILTERS[self.app] + (None,) else ()):
            try:
                names.append([f, {p.Name: p.Value for p in ff.getByName(f)}["UIName"] + EXT.get(f, "")])
            except Exception:
                pass
        title = ""
        if self.doc is not None:
            try:
                title = self.doc.getTitle()
            except Exception:
                pass
        return {"app": self.app, "values": out, "formats": names, "document": title}

    def write(self, changes):
        t = self.table()
        for k, v in changes.items():
            try:
                t[k][1](v)
            except Exception as e:
                log("write", k, type(e).__name__, e)

    def do(self, what):
        if what == "calcnow":
            self.doc.calculateAll()
        elif what == "calcsheet":
            self.doc.calculate()
        elif what == "recheck":
            self.run(".uno:RecheckDocument")

    def cells(self, ref):
        try:
            ref = ref.strip().lstrip("=").replace("$", "")
            sheet, _, area = ref.rpartition("!")
            s = self.doc.Sheets.getByName(sheet.strip("'")) if sheet else self.ctrl.ActiveSheet
            r = s.getCellRangeByName(area)
            a = r.RangeAddress
            if (a.EndRow - a.StartRow + 1) * (a.EndColumn - a.StartColumn + 1) > 2000:
                return None
            return [r.getCellByPosition(x, y).String for x in range(a.EndColumn - a.StartColumn + 1) for y in range(a.EndRow - a.StartRow + 1)]
        except Exception:
            return None

    def chosen(self):
        """the marked cells, for Import list from cells"""
        try:
            a = self.doc.CurrentSelection.RangeAddress
            if (a.StartRow, a.StartColumn) != (a.EndRow, a.EndColumn):
                return self.doc.CurrentSelection.AbsoluteName.rpartition(".")[2]
        except Exception:
            pass
        return ""


class Window:
    program = WINDOW

    def begin(self, frame, app):
        """what the window is told at its start"""
        self.s = Settings(self.ctx, frame, app)
        first = self.s.read()
        if app == "excel" and self.s.doc is not None:
            first["selection"] = self.s.chosen()
        return first

    def __init__(self, ctx, frame, app, top=None):
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("GdkX11", "3.0")
        from gi.repository import GdkX11, Gtk
        self.ctx, self.frame = ctx, frame
        first = self.begin(frame, app)
        tops = [w for w in Gtk.Window.list_toplevels() if w.get_mapped() and w.get_window_type() == Gtk.WindowType.TOPLEVEL]
        tops.sort(key=lambda w: (w is not top, not w.is_active()))
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH", "SAL_USE_VCLPLUGIN")}
        env["GTK_THEME"] = "PANELESS"
        env["GTK3_MODULES"] = ":".join(m for m in env.get("GTK3_MODULES", "").split(":") if m and "officedlg" not in m)
        xid = 0
        if tops and isinstance(tops[0].get_window(), GdkX11.X11Window):
            xid = tops[0].get_window().get_xid()
        by_key = Gtk.get_current_event() is not None and Gtk.get_current_event().type.value_nick.startswith("key")
        self.child = subprocess.Popen([self.program, str(xid)] + (["--keys"] if by_key else []), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      env=env, text=True, start_new_session=True)
        self.tell(first)
        # The documents wait: a grab keeps keys and clicks of its window group from Office, and each window of LibreOffice is in a group of its own.
        self.walls, groups = [], []
        for t in tops:
            g = t.get_group()
            if g in groups:
                continue
            groups.append(g)
            wall = Gtk.Window(type=Gtk.WindowType.POPUP)            # never shown
            g.add_window(wall)
            wall.connect("button-press-event", self.pressed)
            wall.connect("key-press-event", lambda *_: True)
            wall.realize()
            wall.grab_add()
            self.walls.append(wall)
        self.top = tops[0] if tops else None
        _open.append(self)
        self.listener_thread = threading.Thread(target=self.listen, daemon=True)
        self.listener_thread.start()

    def pressed(self, _wall, _ev):
        """a click on Office while the window is open"""
        self.tell({"show": True})
        return True

    def tell(self, what):
        try:
            self.child.stdin.write(json.dumps(what) + "\n")
            self.child.stdin.flush()
        except (OSError, ValueError):
            pass

    def later(self, fn):
        self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", self.ctx).addCallback(_Later(fn), None)

    def listen(self):
        for line in self.child.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            self.later(lambda m=m: self.answer(m))
        threading.Thread(target=self.child.wait, daemon=True).start()     # the window is gone; its program may still hand a copied picture to the clipboard
        self.later(self.listener_done)

    def listener_done(self):
        """the listener goes first: were it the last to let go of this object, LibreOffice's text objects would be freed outside the first thread, and that ends the whole
        program now and then (free(): invalid pointer; measured 2026-12-28, stock LibreOffice too)"""
        self.listener_thread.join(1)
        if self.listener_thread.is_alive():
            log("listener", "still there")
        self.closed()

    def answer(self, m):
        if "set" in m:
            self.s.write(m["set"])
        if "do" in m:
            self.s.do(m["do"])
        if "cells" in m:
            self.tell({"cells": self.s.cells(m["cells"])})

    def closed(self):
        for wall in self.walls:
            wall.grab_remove()
            wall.destroy()
        self.walls = []
        if self in _open:
            _open.remove(self)
        try:
            self.child.stdin.close()
        except OSError:
            pass


class New(Window):
    """File > New"""
    program = NEW
    then = None
    tab = ""

    def begin(self, _frame, app):
        self.app = app
        paths = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.PathSettings", self.ctx)
        user = paths.Template_user
        urls = [paths.Template_writable] + (user.split(";") if isinstance(user, str) else list(user or ()))
        return {"app": app, "folders": [uno.fileUrlToSystemPath(u) for u in urls if u.startswith("file:")], "tab": self.tab}

    def answer(self, m):
        self.then = m

    def closed(self):
        super().closed()                                        # first the grabs: the new document takes the keys
        then = self.then
        if not then:
            return
        if then.get("open"):
            load(self.ctx, uno.systemPathToFileUrl(then["open"]), AsTemplate=True)
        elif then.get("file"):
            # 3, 2: macros and links as Tools > Macro > Security and Options say, like every other way to open a file
            load(self.ctx, uno.systemPathToFileUrl(then["file"]), MacroExecutionMode=uno.Any("short", 3), UpdateDocMode=uno.Any("short", 2),
                 InteractionHandler=self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.task.InteractionHandler", self.ctx))
        elif then.get("browse"):
            self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.DispatchHelper", self.ctx).executeDispatch(
                self.frame, ".uno:Open", "", 0, ())
        elif then.get("designs"):
            show(self.ctx, self.frame, self.app, Designs, self.top)
        else:
            blank(self.ctx, self.frame, self.app, self.top)


class Designs(New):
    """the same window at PowerPoint's designs"""
    tab = "Design Templates"


class Startup(New):
    """PowerPoint's start-up window: "Create a new presentation using" """
    program = STARTUP
    slide = False

    def begin(self, frame, app):
        self.app = app
        return {"slide": self.slide}


class Slide(Startup):
    """New Slide: the layout of the first slide"""
    slide = True


def load(ctx, url, **args):
    ps = []
    for k, v in args.items():
        p = PropertyValue()
        p.Name, p.Value = k, v
        ps.append(p)
    ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx).loadComponentFromURL(url, "_default", 0, tuple(ps))


renewed = {}                                                   # app -> its template, changed since the program started: LibreOffice looks for it only once


def blank(ctx, frame, app, top=None):
    """a new document; PowerPoint asks for the layout of its first slide"""
    if app != "powerpoint" or not show(ctx, frame, app, Slide, top):
        if app in renewed:
            load(ctx, renewed[app], AsTemplate=True)
        else:
            load(ctx, "private:factory/" + MODULE[app])


def powerpoint(ctx):
    """PowerPoint was started without a file: its window without a presentation, the start-up window over it"""
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    before = Gtk.Window.list_toplevels()
    desk = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    frame = desk.findFrame("_blank", 0)
    inside = frame.getContainerWindow()
    mine = [w for w in Gtk.Window.list_toplevels() if w not in before and w.get_window_type() == Gtk.WindowType.TOPLEVEL]
    for w in mine:
        w.set_name("paneless-powerpoint")                         # tells libpaneless-officedlg.so whose window without a document this is
    start = ctx.ServiceManager.createInstanceWithArgumentsAndContext("com.sun.star.frame.StartModule", (inside,), ctx)
    frame.setComponent(start, start)
    start.attachFrame(frame)
    inside.setVisible(True)

    def over(tries=0):
        top = [w for w in mine if w.get_mapped()]
        if top:
            show(ctx, frame, "powerpoint", Startup, top[0])
        elif tries < 100:
            again(tries + 1)

    def again(tries):
        later = ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", ctx)
        threading.Timer(0.1, lambda: later.addCallback(_Later(lambda: over(tries)), None)).start()
    again(0)


def named(last):
    """the program a window without a document belongs to: the one in its title"""
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    for w in Gtk.Window.list_toplevels():
        if w.is_active() and (w.get_title() or "").startswith("Microsoft "):
            return w.get_title()[10:].lower() if w.get_title()[10:].lower() in MODULE else last
    return last


def ctrl_held():
    """Ctrl+N was pressed: the shortcut stands beside New... in the menu, but means a blank document, as in Office"""
    import gi
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk
    return bool(Gdk.Keymap.get_default().get_modifier_state() & Gdk.ModifierType.CONTROL_MASK)


def first_thread(ctx, fn):
    """GTK belongs to the program's first thread; a command that another program sends (automation, our tests) comes in one of its own"""
    if threading.get_native_id() == os.getpid():
        return fn()
    ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.AsyncCallback", ctx).addCallback(_Later(fn), None)


def show(ctx, frame, app, what=Window, top=None):
    """True: the window is there.  Anything else: LibreOffice's own window opens"""
    if _open:
        _open[0].tell({"show": True})
        return True
    if not os.access(what.program, os.X_OK):
        return False
    try:
        what(ctx, frame, app, top)
        return True
    except Exception as e:
        log("window", type(e).__name__, e)
        return False
