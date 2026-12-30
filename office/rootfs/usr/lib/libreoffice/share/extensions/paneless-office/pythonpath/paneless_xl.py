# The work behind Excel 2000's boxes (/usr/lib/paneless/office-options/xlboxes.py), done with LibreOffice's own functions, and the way of
# LibreOffice's commands to them.  Charts: paneless_xlchart.py.
import contextlib
import re

import uno
import unohelper
from com.sun.star.awt import XEnhancedMouseClickHandler
from com.sun.star.frame import XDispatch, XDispatchProviderInterceptor, XInterceptorInfo, XStatusListener
from com.sun.star.sheet import XRangeSelectionChangeListener, XRangeSelectionListener
from com.sun.star.table import CellAddress, CellRangeAddress

from paneless_boxes import Box, Step, props
from paneless_options import _open, first_thread, log, show

CELLS = "com.sun.star.sheet.SheetCellRange"
CONTENT = 1 | 2 | 4 | 16                                       # numbers, dates, text, formulas
NOTES, FORMATS = 8, 32 | 256 | 512
WIDTH = 1693                                                   # 8.43 characters: 64 pixels
BAD = "Reference is not valid."


# ---- references and formulas, as Excel writes them

def number(letters):
    n = 0
    for c in letters.upper():
        n = n * 26 + ord(c) - 64
    return n - 1


def letters(n):
    t = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        t = chr(65 + r) + t
    return t


def quoted(name):
    return name if re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name) and not re.fullmatch(r"[A-Za-z]{1,3}\d+|[RrCc]\d*", name) else "'%s'" % name.replace("'", "''")


def span(a, most, fixed=True):
    """$A$1:$B$2; whole columns and rows as $A:$B and $1:$2.  most = (last column, last row)"""
    d = "$" if fixed else ""
    c0, c1 = letters(a.StartColumn), letters(a.EndColumn)
    if a.StartRow == 0 and a.EndRow == most[1]:
        return "%s%s:%s%s" % (d, c0, d, c1)
    if a.StartColumn == 0 and a.EndColumn == most[0]:
        return "%s%d:%s%d" % (d, a.StartRow + 1, d, a.EndRow + 1)
    one = "%s%s%s%d" % (d, c0, d, a.StartRow + 1)
    return one if (a.StartColumn, a.StartRow) == (a.EndColumn, a.EndRow) else "%s:%s%s%s%d" % (one, d, c1, d, a.EndRow + 1)


def size(doc):
    s = doc.Sheets.getByIndex(0)
    return s.Columns.Count - 1, s.Rows.Count - 1


def named(doc, name, sheet):
    """the name of the sheet comes before the one of the workbook"""
    for box in (doc.Sheets.getByIndex(sheet).NamedRanges, doc.NamedRanges):
        for n in box.ElementNames:
            if n.lower() == name.lower():
                return box.getByName(n)
    for n in doc.DatabaseRanges.ElementNames:
        if n.lower() == name.lower():
            return doc.DatabaseRanges.getByName(n)
    return None


PART = re.compile(r"(?:(?:'((?:[^']|'')+)'|([^'!:,;()\s]+))[!.])?(?:\$?([A-Za-z]{1,3})\$?(\d+)(?::\$?([A-Za-z]{1,3})\$?(\d+))?|\$?([A-Za-z]{1,3}):\$?([A-Za-z]{1,3})|\$?(\d+):\$?(\d+))$")


def split(text):
    """at the commas outside of quotes and brackets"""
    out, deep, quote, now = [], 0, "", ""
    for c in text:
        if quote:
            quote = "" if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c in "({":
            deep += 1
        elif c in ")}":
            deep -= 1
        elif c in ",;" and not deep:
            out.append(now)
            now = ""
            continue
        now += c
    return out + [now]


def one_ref(doc, text, sheet):
    t = text.strip().lstrip("=").strip()
    m = PART.match(t)
    most = size(doc)
    if m:
        where = (m[1] or "").replace("''", "'") or (m[2] or "").lstrip("$")
        if where:
            names = [n.lower() for n in doc.Sheets.ElementNames]
            if where.lower() not in names:
                return None
            sheet = names.index(where.lower())
        if m[3]:
            c = [number(m[3]), number(m[5] or m[3])]
            r = [int(m[4]) - 1, int(m[6] or m[4]) - 1]
        elif m[7]:
            c, r = [number(m[7]), number(m[8])], [0, most[1]]
        else:
            c, r = [0, most[0]], [int(m[9]) - 1, int(m[10]) - 1]
        c.sort(); r.sort()
        if r[0] < 0 or c[1] > most[0] or r[1] > most[1]:
            return None
        return CellRangeAddress(sheet, c[0], r[0], c[1], r[1])
    n = named(doc, t.rpartition("!")[2], sheet) if t else None
    cells = n.getReferredCells() if n is not None else None
    return cells.RangeAddress if cells is not None and hasattr(cells, "RangeAddress") else None


def refs(doc, text, sheet):
    """the ranges of a text such as $A$1:$B$2,Sheet2!C3 or a name; None: not a reference"""
    if not text.strip():
        return None
    out = [one_ref(doc, t, sheet) for t in split(text)]
    return None if None in out else out


def ref(doc, text, sheet, one=False):
    a = refs(doc, text, sheet)
    if not a or len(a) > 1 or one and (a[0].StartColumn, a[0].StartRow) != (a[0].EndColumn, a[0].EndRow):
        return None
    return a[0]


def shown(doc, a, here=None, fixed=True):
    t = span(a, size(doc), fixed)
    return t if here is not None and a.Sheet == here else quoted(doc.Sheets.ElementNames[a.Sheet]) + "!" + t


def cells(doc, a):
    return doc.Sheets.getByIndex(a.Sheet).getCellRangeByPosition(a.StartColumn, a.StartRow, a.EndColumn, a.EndRow)


def first_of(a):
    return CellAddress(a.Sheet, a.StartColumn, a.StartRow)


def same(a, b):
    return (a.Sheet, a.StartColumn, a.StartRow, a.EndColumn, a.EndRow) == (b.Sheet, b.StartColumn, b.StartRow, b.EndColumn, b.EndRow)


def _parser(doc, english, way):
    p = doc.createInstance("com.sun.star.sheet.FormulaParser")
    p.CompileEnglish, p.FormulaConvention = english, way
    return p


def tokens(doc, text, at):
    """a formula as Excel writes it (A1, Sheet1!A1, commas), with or without =; at = CellAddress"""
    return _parser(doc, False, 1).parseFormula(text.strip()[1:] if text.strip().startswith("=") else text.strip(), at)


def excel_text(doc, toks, at):
    return _parser(doc, False, 1).printFormula(toks, at)


def api(doc, text, at):
    """the same formula as LibreOffice's API takes it, without ="""
    return _parser(doc, True, 0).printFormula(tokens(doc, text, at), at)


def from_api(doc, text, at):
    t = text[1:] if text.startswith("=") else text
    return excel_text(doc, _parser(doc, True, 0).parseFormula(t, at), at) if t else ""


# ---- the boxes over a workbook

class _Range(unohelper.Base, XRangeSelectionListener, XRangeSelectionChangeListener):
    """cells chosen in the sheet while a field for a reference has the keys"""
    def __init__(self, box):
        self.box = box

    def descriptorChanged(self, ev):
        self.box.chosen(ev.RangeDescriptor)

    def done(self, ev):
        self.box.choosing = False

    def aborted(self, ev):
        self.box.choosing = False

    def disposing(self, ev):
        self.box.choosing = False


_starting = []


def _hide_little_window():
    """LibreOffice's own little window for a reference is never seen: ours shows it"""
    from gi.repository import GObject, Gtk

    def seen(w, *_):
        try:
            if isinstance(w, Gtk.Window) and w.get_window_type() == Gtk.WindowType.TOPLEVEL and w.get_window() is not None:
                _starting.clear()
                w.get_window().set_override_redirect(True)
                w.set_accept_focus(False)
                w.set_focus_on_map(False)
                w.move(-3000, -3000)
        except Exception as e:
            log("reference", type(e).__name__, e)
        return bool(_starting)                                 # False: the hook goes
    if not _starting:
        _starting.append(GObject.add_emission_hook(Gtk.Widget, "realize", seen))


class XBox(Box):
    """one of Excel's boxes: self.sel the selection, self.sheet the number of its sheet"""
    many = False                                               # works on more than one range
    choosing = False
    pick = None

    def begin(self, frame, app):
        self.kind = "Excel." + type(self).__name__
        self.next = None
        self.ctrl = frame.getController()
        out = super().begin(frame, app)
        return out

    def look(self):
        """the selection; an exception opens LibreOffice's own box"""
        sel = self.doc.CurrentSelection
        self.sel = sel
        self.ranges = list(sel.RangeAddresses) if hasattr(sel, "RangeAddresses") else [sel.RangeAddress] if hasattr(sel, "RangeAddress") else []
        if not self.ranges or len(self.ranges) > 1 and not self.many:
            raise ValueError("no range of cells")
        self.at = self.ranges[0]
        self.sheet = self.at.Sheet
        self.sh = self.doc.Sheets.getByIndex(self.sheet)
        a = self.active()
        self.cell = self.sh.getCellByPosition(a.Column, a.Row)
        return self.at

    def active(self):
        """the active cell"""
        a = re.match(r".*?\$?([A-Z]+)\$?(\d+)$", self.cursor() or "")
        if a:
            return CellAddress(self.sheet, number(a[1]), int(a[2]) - 1)
        return first_of(self.at)

    def cursor(self):
        """the end of the selection: LibreOffice does not tell its cell, so it is asked from the view's data"""
        try:
            v = self.ctrl.getViewData()
            part = [x for x in v.split(";") if "/" in x]
            x = part[self.sheet].split("/")
            c, r = int(x[0]), int(x[1])
            if any(q.StartColumn <= c <= q.EndColumn and q.StartRow <= r <= q.EndRow for q in self.ranges):
                return "%s%d" % (letters(c), r + 1)
        except Exception:
            pass
        return ""

    def region(self):
        """the list around the selection, or the selection itself if it is more than a cell"""
        a = self.at
        c = self.sh.createCursorByRange(self.sel if hasattr(self.sel, "RangeAddress") else cells(self.doc, a))
        one = (a.StartColumn, a.StartRow) == (a.EndColumn, a.EndRow)
        if one:
            c.collapseToCurrentRegion()
            return c.RangeAddress
        return self.used(a)

    def used(self, a):
        """whole columns and rows: only as far as something stands in them"""
        u = self.doc.Sheets.getByIndex(a.Sheet).createCursor()
        u.gotoEndOfUsedArea(False)
        e = u.RangeAddress
        return CellRangeAddress(a.Sheet, a.StartColumn, a.StartRow, max(a.StartColumn, min(a.EndColumn, e.EndColumn)), max(a.StartRow, min(a.EndRow, e.EndRow)))

    # -- cells chosen for a field
    def answer(self, m):
        if "ref" in m:
            self.choose(m["ref"], m.get("one"))
        elif "try" in m:
            bad = self.check(m["try"])
            if bad is None:
                self.then = m["try"]
            self.tell({"tried": bad})
        elif "ask" in m:
            self.tell({"told": self.asked(m["ask"])})
        elif "help" in m:
            self.s.run(".uno:HelpIndex")
        else:
            super().answer(m)

    def check(self, v):
        """None: everything is right; else {"key": field, "text": what is wrong}"""
        return None

    def choose(self, key, one):
        if key is None:
            self.stop()
            return
        if self.choosing:
            return
        _hide_little_window()
        if self.pick is None:
            self.pick = _Range(self)
            self.ctrl.addRangeSelectionListener(self.pick)
            self.ctrl.addRangeSelectionChangeListener(self.pick)
        for w in self.walls:
            w.grab_remove()
        self.choosing = True
        self.ctrl.startRangeSelection(props(Title="Excel", InitialValue="", CloseOnMouseRelease=False))

    def stop(self):
        if self.choosing:
            self.ctrl.abortRangeSelection()
            self.choosing = False
            for w in self.walls:
                w.grab_add()

    def chosen(self, text):
        a = refs(self.doc, text, self.sheet)
        if a:
            a = a[-1]
            most = size(self.doc)
            self.tell({"range": {"abs": span(a, most), "rel": span(a, most, False), "sheet": quoted(self.doc.Sheets.ElementNames[a.Sheet]), "here": a.Sheet == self.sheet}})

    def closed(self):
        try:
            self.stop()
            if self.pick is not None:
                self.ctrl.removeRangeSelectionListener(self.pick)
                self.ctrl.removeRangeSelectionChangeListener(self.pick)
        except Exception as e:
            log("reference", type(e).__name__, e)
        super().closed()

    def quiet(self, work, *a):
        """something that must leave no line in the Undo list and no mark of a change"""
        was = self.doc.isModified()
        try:
            return work(*a)
        finally:
            self.doc.setModified(was)

    def still(self, change, *a):
        """one change without a line in the Undo list: LibreOffice opens the lock itself after each change"""
        return still(self.doc, change, *a)

    def put_away(self, c, t=None):
        """a cell gets this formula, or is emptied, for a moment"""
        self.still(c.clearContents, 1023)
        if t is not None:
            self.still(c.setTokens, t)

    def select(self, a):
        self.ctrl.select(cells(self.doc, a))


class Say(XBox):
    """a message of Excel's own over the workbook; then = what follows, with the number of the button"""
    def __init__(self, ctx, frame, app, top=None):
        super().__init__(ctx, frame, app, top)

    text, icon, buttons, default, after = "", "warning", ["OK"], 0, None

    def values(self):
        return {"values": {}, "text": self.text, "icon": self.icon, "buttons": self.buttons, "default": self.default}

    def closed(self):
        self.after_ok, self.then = (self.then or {}).get("button", -1), None
        super().closed()
        if self.after:
            type(self).after(self.after_ok)


def tell_user(ctx, frame, text, icon="warning", buttons=("OK",), default=0, after=None):
    k = type("Say", (Say,), {"text": text, "icon": icon, "buttons": list(buttons), "default": default, "after": staticmethod(after) if after else None})
    show(ctx, frame, "excel", k)


# ---- Edit

def link_source(ctx, doc):
    """(document, CellRangeAddress) the cells on the clipboard came from, or None"""
    clip = ctx.ServiceManager.createInstanceWithContext("com.sun.star.datatransfer.clipboard.SystemClipboard", ctx).getContents()
    if clip is None:
        return None
    kinds = clip.getTransferDataFlavors()
    f = next((x for x in kinds if x.MimeType.startswith("application/x-openoffice-link;")), None)
    if f is None or not any("Star Object Descriptor" in x.MimeType and "Spreadsheet" in x.MimeType for x in kinds):
        return None
    data = clip.getTransferData(f)
    part = bytes(getattr(data, "value", data)).split(b"\0")
    title, item = part[1].decode("utf-8", "replace"), part[2].decode("utf-8", "replace")
    docs, e = [], ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx).Components.createEnumeration()
    while e.hasMoreElements():
        d = e.nextElement()
        if hasattr(d, "supportsService") and d.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
            path = uno.fileUrlToSystemPath(d.URL) if d.URL.startswith("file:") else d.URL
            if title in (d.URL, path) or not d.URL and "/" not in title:
                a = one_ref(d, item, 0)
                if a is not None:
                    docs.append((d, a))
    if len(docs) > 1:                                          # several workbooks without a file: this one first
        docs.sort(key=lambda x: x[0] != doc)
    return docs[0] if docs else None


@contextlib.contextmanager
def no_question(ctx):
    """LibreOffice asks before it pastes over cells that hold something (Tools > Options > Edit, "Alert before overwriting cells"); Excel's box never does"""
    p = ctx.ServiceManager.createInstanceWithContext("com.sun.star.configuration.ConfigurationProvider", ctx)
    g = p.createInstanceWithArguments("com.sun.star.configuration.ConfigurationUpdateAccess", props(nodepath="/org.openoffice.Office.Calc/Input"))
    was = g.ReplaceCellsWarning
    try:
        if was:
            g.ReplaceCellsWarning = False
            g.commitChanges()
        yield
    finally:
        if was:
            g.ReplaceCellsWarning = True
            g.commitChanges()


class PasteSpecial(XBox):
    many = False

    def __new__(cls, ctx, frame, app, top=None):
        doc = frame.getController().getModel()
        cls.src = link_source(ctx, doc)
        return object.__new__(PasteSpecial if cls.src else PasteSpecialAs)

    def values(self):
        self.look()
        same_doc = self.src[0] == self.doc
        grey = []
        return {"values": {"what": "all", "op": 0, "skip": False, "turn": False}, "grey": grey, "link": True, "same": same_doc}

    def target(self):
        """the cells the source fills here: the source's size, or the selection if it is a multiple of it"""
        s, a = self.src[1], self.at
        w, h = s.EndColumn - s.StartColumn + 1, s.EndRow - s.StartRow + 1
        if self.turn:
            w, h = h, w
        W, H = a.EndColumn - a.StartColumn + 1, a.EndRow - a.StartRow + 1
        if W % w or H % h:
            W, H = w, h
        most = size(self.doc)
        return CellRangeAddress(a.Sheet, a.StartColumn, a.StartRow, min(most[0], a.StartColumn + W - 1), min(most[1], a.StartRow + H - 1)), w, h

    def done(self, v):
        self.turn = v["turn"]
        a, w, h = self.target()
        src, s = self.src
        what, link = v["what"], v.get("link", False)

        def insert(flags):
            with no_question(self.ctx):
                self.s.run(".uno:InsertContents", Flags=flags, FormulaCommand=uno.Any("short", v["op"] if what in ("all", "formulas", "values", "noborder") else 0),
                           SkipEmptyCells=v["skip"], Transpose=v["turn"], AsLink=link, MoveMode=uno.Any("short", 4))

        def work():
            if what == "widths":
                n = w if not self.turn else 0
                for i in range(a.EndColumn - a.StartColumn + 1):
                    c = src.Sheets.getByIndex(s.Sheet).Columns.getByIndex(s.StartColumn + (i % n if n else i))
                    self.sh.Columns.getByIndex(a.StartColumn + i).Width = c.Width
            elif what == "validation":
                self.validation(src, s, a, w, h)
            elif what == "noborder":
                old = self.borders(a)
                insert("A")
                for r, b in old:
                    x = cells(self.doc, r)
                    for k, line in b.items():
                        setattr(x, k, line)
            else:
                insert({"all": "A", "formulas": "SVDF", "values": "SVD", "formats": "T", "comments": "N"}[what])
        self.step("Paste Special", work)
        self.select(a)

    BORDERS = ("TopBorder", "BottomBorder", "LeftBorder", "RightBorder", "DiagonalTLBR", "DiagonalBLTR")

    def borders(self, a):
        x, out = cells(self.doc, a), []
        e = x.getCellFormatRanges().createEnumeration()
        while e.hasMoreElements():
            r = e.nextElement()
            out.append((r.RangeAddress, {k: getattr(r, k) for k in self.BORDERS}))
        return out

    def validation(self, src, s, a, w, h):
        sheet = src.Sheets.getByIndex(s.Sheet)
        for i in range(h):
            for j in range(w):
                c = sheet.getCellByPosition(s.StartColumn + (i if self.turn else j), s.StartRow + (j if self.turn else i))
                for y in range(a.StartRow + i, a.EndRow + 1, h):
                    for x in range(a.StartColumn + j, a.EndColumn + 1, w):
                        copy_validation(c, self.sh.getCellByPosition(x, y))


RULE = ("Type", "IgnoreBlankCells", "ShowList", "ShowInputMessage", "InputTitle", "InputMessage", "ShowErrorMessage", "ErrorTitle", "ErrorMessage", "ErrorAlertStyle")


def copy_validation(c, d):
    old, new = c.Validation, d.Validation
    for k in RULE:
        setattr(new, k, getattr(old, k))
    new.setOperator(old.getOperator())
    new.setFormula1(old.getFormula1())
    new.setFormula2(old.getFormula2())
    new.setSourcePosition(c.CellAddress)
    d.Validation = new


class PasteSpecialAs(XBox):
    """the clipboard holds something of another program"""
    NAMES = (("html", "HTML"), ("unformatted", "Unicode Text"), ("rich text", "Text (RTF)"), ("rtf", "Text (RTF)"), ("bitmap", "Bitmap"), ("png", "Picture (PNG)"), ("metafile", "Picture (Enhanced Metafile)"),
             ("svg", "Picture (SVG)"))

    def values(self):
        self.look()
        got = self.s.state(".uno:ClipboardFormatItems")
        out = []
        for i, n in zip(got.Identifiers, got.Names):
            t = next((b for a, b in self.NAMES if a in n.lower()), n)
            what = {"HTML": "HTML format", "Unicode Text": "text without any formatting", "Text (RTF)": "text with its formatting"}.get(t, "a picture" if t.startswith(("Pic", "Bit")) else t)
            out.append((int(i), t, what))
        if not out:
            raise ValueError("nothing on the clipboard")
        out.sort(key=lambda x: x[1] != "HTML")
        return {"values": {"how": "paste"}, "formats": out, "links": False, "source": "Unknown Source"}

    def done(self, v):
        self.s.run(".uno:ClipboardFormatItems", SelectedFormat=uno.Any("unsigned long", v["as"]))


def whole(doc, a):
    most = size(doc)
    return "row" if a.StartColumn == 0 and a.EndColumn == most[0] else "column" if a.StartRow == 0 and a.EndRow == most[1] else ""


class InsertCells(XBox):
    COMMAND, FLAGS = ".uno:InsertCell", {"right": ">", "down": "V", "row": "R", "column": "C"}
    FIRST = "right", "down"

    def values(self):
        a = self.look()
        tall = a.EndRow - a.StartRow > a.EndColumn - a.StartColumn
        return {"values": {"how": self.FIRST[0 if tall else 1]}}

    def done(self, v):
        self.s.run(self.COMMAND, Flags=self.FLAGS[v["how"]])

    @classmethod
    def open(cls, ctx, frame):
        """whole rows and columns: no question"""
        doc = frame.getController().getModel()
        sel = doc.CurrentSelection
        w = {whole(doc, a) for a in (sel.RangeAddresses if hasattr(sel, "RangeAddresses") else [sel.RangeAddress] if hasattr(sel, "RangeAddress") else [])}
        if len(w) == 1 and "" not in w:
            from paneless_options import Settings
            Settings(ctx, frame, "excel").run(cls.COMMAND, Flags=cls.FLAGS[w.pop()])
            return True
        return show(ctx, frame, "excel", cls)


class DeleteCells(InsertCells):
    COMMAND, FLAGS = ".uno:DeleteCell", {"left": "L", "up": "U", "row": "R", "column": "C"}
    FIRST = "left", "up"

    def values(self):
        a = self.look()
        return {"values": {"how": "up" if a.EndColumn - a.StartColumn > a.EndRow - a.StartRow else "left"}}


places = {}                                                    # workbook -> the places Go To left, the newest first


class GoTo(XBox):
    many = True

    def values(self):
        self.look()
        self.been = places.setdefault(self.doc.RuntimeUID, [])
        names = sorted((n for n in list(self.doc.NamedRanges.ElementNames) + list(self.sh.NamedRanges.ElementNames) if named(self.doc, n, self.sheet).getReferredCells() is not None), key=str.lower)
        self.block = self.array()
        return {"values": {"where": self.been[0] if self.been else ""}, "names": self.been + names, "array": self.block is not None}

    def array(self):
        try:
            c = self.sh.createCursorByRange(self.cell)
            if not self.cell.getArrayFormula():
                return None
            c.collapseToCurrentArray()
            return c.RangeAddress
        except Exception:
            return None

    def check(self, v):
        if "special" in v:
            self.found = self.special(v["special"])
            return None if self.found else {"text": "No cells were found."}
        self.found = refs(self.doc, v["where"], self.sheet)
        return None if self.found else {"key": "where", "text": BAD}

    def done(self, v):
        old = shown(self.doc, self.at)
        for t in (old,):
            if t in self.been:
                self.been.remove(t)
            self.been.insert(0, t)
        del self.been[4:]
        if self.found == "objects":
            page = self.sh.DrawPage
            all_ = self.s.new("com.sun.star.drawing.ShapeCollection")
            for i in range(page.Count):
                all_.add(page.getByIndex(i))
            self.ctrl.select(all_)
            return
        a = self.found
        if a[0].Sheet != self.ctrl.ActiveSheet.RangeAddress.Sheet:
            self.ctrl.setActiveSheet(self.doc.Sheets.getByIndex(a[0].Sheet))
        if len(a) == 1:
            self.select(a[0])
        else:
            box = self.doc.createInstance("com.sun.star.sheet.SheetCellRanges")
            box.addRangeAddresses(tuple(a), False)
            self.ctrl.select(box)

    def special(self, v):
        """the ranges of Go To Special; within the selection if it is more than a cell"""
        what, doc = v["what"], self.doc
        one = len(self.ranges) == 1 and (self.at.StartColumn, self.at.StartRow) == (self.at.EndColumn, self.at.EndRow)
        u = self.sh.createCursor()
        u.gotoStartOfUsedArea(False)
        u.gotoEndOfUsedArea(True)
        used = u.RangeAddress
        if one:
            here = cells(doc, CellRangeAddress(self.sheet, 0, 0, used.EndColumn, used.EndRow))
        else:
            here = doc.createInstance("com.sun.star.sheet.SheetCellRanges")
            here.addRangeAddresses(tuple(self.ranges), False)
        out = None
        kinds = (1 | 2 if v["num"] else 0) | (4 if v["text"] else 0)
        if what == "comments":
            out = here.queryContentCells(8)
        elif what == "constants":
            out = here.queryContentCells(kinds) if kinds else None
        elif what == "formulas":
            f = (1 if v["num"] or v["logic"] else 0) | (2 if v["text"] else 0) | (4 if v["error"] else 0)
            out = here.queryFormulaCells(f) if f else None
            if out is not None and v["num"] != v["logic"]:     # LibreOffice counts TRUE and FALSE as numbers
                keep = []
                for r in out.RangeAddresses:
                    for y in range(r.StartRow, r.EndRow + 1):
                        for x in range(r.StartColumn, r.EndColumn + 1):
                            c = self.sh.getCellByPosition(x, y)
                            if c.FormulaResultType2 != 1 or logical(doc, c) == v["logic"]:
                                keep.append(CellRangeAddress(self.sheet, x, y, x, y))
                return keep
        elif what == "blanks":
            out = here.queryEmptyCells()
            out = out.queryIntersection(used)
        elif what == "region":
            c = self.sh.createCursorByRange(self.cell)
            c.collapseToCurrentRegion()
            return [c.RangeAddress]
        elif what == "array":
            return [self.block] if self.block is not None else []
        elif what == "objects":
            return "objects" if self.sh.DrawPage.Count else []
        elif what == "rowdiff":
            out = here.queryRowDifferences(self.cell.CellAddress)
        elif what == "coldiff":
            out = here.queryColumnDifferences(self.cell.CellAddress)
        elif what in ("precedents", "dependents"):
            x = cells(doc, self.at) if len(self.ranges) == 1 else here
            out = getattr(x, "queryPrecedents" if what == "precedents" else "queryDependents")(v["deep"])
            mine = self.ranges
            got = [r for r in out.RangeAddresses if not any(same(r, m) for m in mine)]
            return got
        elif what == "last":
            return [CellRangeAddress(self.sheet, used.EndColumn, used.EndRow, used.EndColumn, used.EndRow)]
        elif what == "visible":
            out = here.queryVisibleCells() if not one else self.sh.queryVisibleCells()
        elif what == "conditional":
            return self.conditional(v["same"], here)
        elif what == "validation":
            return self.valid(v["same"], here)
        return list(out.RangeAddresses) if out is not None else []

    def conditional(self, same_, here):
        got = []
        for f in self.sh.ConditionalFormats.getConditionalFormats():
            r = f.Range.RangeAddresses
            c = self.cell.CellAddress
            if same_ and not any(q.StartColumn <= c.Column <= q.EndColumn and q.StartRow <= c.Row <= q.EndRow for q in r):
                continue
            for q in r:
                got += list(here.queryIntersection(q).RangeAddresses)
        return got

    def valid(self, same_, here):
        def rule(x):
            d = x.Validation
            return (d.Type.value, d.getOperator().value, d.getFormula1(), d.getFormula2(), d.IgnoreBlankCells, d.ShowList, d.InputTitle, d.InputMessage, d.ErrorTitle, d.ErrorMessage, d.ErrorAlertStyle.value)
        want, got = rule(self.cell), []
        e = here.getCellFormatRanges().createEnumeration() if hasattr(here, "getCellFormatRanges") else None
        parts = []
        if e is not None:
            while e.hasMoreElements():
                parts.append(e.nextElement())
        else:
            for a in here.RangeAddresses:
                e = cells(self.doc, a).getCellFormatRanges().createEnumeration()
                while e.hasMoreElements():
                    parts.append(e.nextElement())
        for x in parts:
            r = rule(x)
            if r[0] == "ANY" and not r[7]:
                continue
            if not same_ or r == want:
                got.append(x.RangeAddress)
        return got


def logical(doc, c):
    f = doc.NumberFormats.getByKey(c.NumberFormat)
    return bool(f.Type & 1024) or bool(re.match(r"=\s*(TRUE|FALSE|AND|OR|NOT|XOR|IS[A-Z]+|EXACT)\s*\(", c.Formula))


class _Gone(unohelper.Base, XStatusListener):
    def statusChanged(self, ev):
        pass


_finds = []


class Find(XBox):
    """stays open: the workbook can be worked on meanwhile"""
    many = True
    big = False
    memory = {"find": "", "with": "", "way": "rows", "where": "formulas", "case": False, "whole": False}

    def __init__(self, ctx, frame, app, top=None):
        super().__init__(ctx, frame, app, top)
        for w in self.walls:
            w.grab_remove()
            w.destroy()
        self.walls = []
        _open.remove(self)
        _finds.append(self)

    def values(self):
        self.look()
        return {"values": dict(Find.memory), "big": self.big}

    def closed(self):
        super().closed()
        if self in _finds:
            _finds.remove(self)

    def answer(self, m):
        v = m.get("ask")
        if not v:
            return
        if _open:
            _open[0].tell({"show": True})
            return
        Find.memory = {k: v[k] for k in Find.memory}
        if v["act"] == "big":
            self.big = True
            return
        try:
            self.look()
            if v["act"] != "next" and self.sh.isProtected():
                self.tell({"say": "The cell or chart you are trying to change is protected and therefore read-only.", "bad": True})
                return
            getattr(self, "do_" + v["act"])(v)
        except Exception as e:
            log("find", type(e).__name__, e)
            self.tell({"say": self.NONE, "bad": True})

    NONE = "Microsoft Excel cannot find the data you're searching for. Check your search options, location and formatting."
    NONE = "Microsoft Excel cannot find a match."

    def order(self, v, replace=False):
        d = self.sh.createReplaceDescriptor() if replace else self.sh.createSearchDescriptor()
        t = v["find"]
        wild = bool(re.search(r"[*?~]", t))
        d.SearchWildcard = wild
        d.setSearchString(t)
        d.SearchCaseSensitive, d.SearchWords, d.SearchByRow = v["case"], v["whole"], v["way"] == "rows"
        d.SearchType = 0 if replace else {"formulas": 0, "values": 1, "comments": 2}[v["where"]]
        if replace:
            d.setReplaceString(v["with"])
        return d

    def place(self):
        """the whole sheet, or the selection if it is more than a cell"""
        a = self.at
        if len(self.ranges) > 1:
            box = self.doc.createInstance("com.sun.star.sheet.SheetCellRanges")
            box.addRangeAddresses(tuple(self.ranges), False)
            return box
        return self.sh if (a.StartColumn, a.StartRow) == (a.EndColumn, a.EndRow) else cells(self.doc, a)

    def do_next(self, v):
        d = self.order(v)
        d.SearchBackwards = bool(v.get("back"))
        many = self.place() is not self.sh and self.place() != self.sh
        if many:                                               # inside of a selection: it stays, the active cell moves
            hit = self.inside(d, v)
        else:
            hit = self.sh.findNext(self.cell, d)
            if hit is None:
                hit = self.sh.findFirst(d)
        if hit is None:
            self.tell({"say": self.NONE, "bad": True})
            return
        a = hit.RangeAddress if hasattr(hit, "RangeAddress") else hit.RangeAddresses[0]
        self.ctrl.select(self.sh.getCellByPosition(a.StartColumn, a.StartRow))

    def inside(self, d, v):
        got = self.place().findAll(d)
        if got is None:
            return None
        spots = sorted(((y, x) if v["way"] == "rows" else (x, y)) for r in got.RangeAddresses for y in range(r.StartRow, r.EndRow + 1) for x in range(r.StartColumn, r.EndColumn + 1))
        c = self.cell.CellAddress
        now = (c.Row, c.Column) if v["way"] == "rows" else (c.Column, c.Row)
        nxt = next((s for s in spots if s > now), spots[0]) if not v.get("back") else next((s for s in spots[::-1] if s < now), spots[-1])
        y, x = nxt if v["way"] == "rows" else nxt[::-1]
        return self.sh.getCellByPosition(x, y)

    def do_replace(self, v):
        c = self.cell.CellAddress
        one = self.sh.getCellRangeByPosition(c.Column, c.Row, c.Column, c.Row)
        self.step("Replace", lambda: one.replaceAll(self.order(v, True)))
        self.look()
        d = self.order(dict(v, where="formulas"))
        hit = self.sh.findNext(self.cell, d) or self.sh.findFirst(d)
        if hit is not None:
            self.ctrl.select(hit)

    def do_all(self, v):
        n = self.step("Replace", lambda: self.place().replaceAll(self.order(v, True)))
        if n:
            self.tell({"quit": True})
        else:
            self.tell({"say": self.NONE, "bad": True})

    @classmethod
    def open(cls, ctx, frame):
        for f in _finds:
            if f.frame == frame:
                f.tell({"big": cls.big})
                return True
        return show(ctx, frame, "excel", cls)


class Replace(Find):
    big = True

    def begin(self, frame, app):
        out = super().begin(frame, app)
        out["box"] = "Excel.Find"
        return out


class Series(XBox):
    free = True                                                # LibreOffice greys its box for one cell

    def values(self):
        a = self.look()
        if self.sh.isProtected():
            raise ValueError("protected")
        c = self.first = self.sh.getCellByPosition(a.StartColumn, a.StartRow)
        date = bool(self.doc.NumberFormats.getByKey(c.NumberFormat).Type & 2)
        across = a.EndColumn - a.StartColumn > a.EndRow - a.StartRow
        return {"values": {"across": across, "type": "DATE" if date else "LINEAR", "unit": "FILL_DATE_DAY", "step": "1", "stop": "", "trend": False}}

    def stop_value(self, t):
        t = t.strip()
        if not t:
            return None
        try:
            return float(t.replace(",", ""))
        except ValueError:
            pass
        n = self.s.new("com.sun.star.util.NumberFormatter")
        n.attachNumberFormatsSupplier(self.doc)
        try:
            return n.convertStringToNumber(self.doc.NumberFormats.getStandardFormat(2, self.doc.CharLocale), t)
        except Exception:
            return None

    def done(self, v):
        E = lambda t, n: uno.Enum("com.sun.star.sheet." + t, n)
        a = self.at
        rows = v["across"]
        way = E("FillDirection", "TO_RIGHT" if rows else "TO_BOTTOM")
        n = a.EndColumn - a.StartColumn + 1 if rows else a.EndRow - a.StartRow + 1
        if v["type"] == "AUTO":
            lines = a.EndRow - a.StartRow + 1 if rows else a.EndColumn - a.StartColumn + 1
            full = max(sum(1 for _ in self.leading(i, rows)) for i in range(lines))
            if 0 < full < n:
                self.step("Series", lambda: cells(self.doc, a).fillAuto(way, full))
            return
        step = float((v["step"] or "1").replace(",", "")) if not v["trend"] else 1.0
        stop = self.stop_value(v["stop"]) if not v["trend"] else None
        if v["trend"]:
            self.step("Series", self.trend, rows, v["type"] == "GROWTH")
            return
        if n == 1 and stop is not None:                        # one cell and an end: as many as needed
            x, k, most = self.first.Value, 1, size(self.doc)[0 if rows else 1] - (a.StartColumn if rows else a.StartRow) + 1
            up = stop >= x
            if v["type"] != "DATE":
                while k < most and (step != 1 if v["type"] == "GROWTH" else step):
                    x = x * step if v["type"] == "GROWTH" else x + step
                    if (x > stop + 1e-9) if up else (x < stop - 1e-9):
                        break
                    k += 1
            else:
                day = {"FILL_DATE_DAY": 1, "FILL_DATE_WEEKDAY": 1, "FILL_DATE_MONTH": 28, "FILL_DATE_YEAR": 365}[v["unit"]]
                k = min(most, int(abs(stop - x) / (day * abs(step) or 1)) + 1)
            a = CellRangeAddress(a.Sheet, a.StartColumn, a.StartRow, a.StartColumn + (k - 1 if rows else 0), a.StartRow + (0 if rows else k - 1))
        end = stop if stop is not None else 1.7e307 * (1 if step >= 0 or v["type"] == "GROWTH" else -1)
        self.step("Series", lambda: cells(self.doc, a).fillSeries(way, E("FillMode", v["type"]), E("FillDateMode", v["unit"]), step, end))
        self.select(a)

    def leading(self, i, rows):
        a = self.at
        for k in range(a.EndColumn - a.StartColumn + 1 if rows else a.EndRow - a.StartRow + 1):
            c = self.sh.getCellByPosition(a.StartColumn + (k if rows else i), a.StartRow + (i if rows else k))
            if c.Type.value == "EMPTY":
                return
            yield c

    def trend(self, rows, growth):
        """the best straight line (or curve) through the values takes their place, as Excel does with Trend"""
        import math
        a = self.at
        for i in range(a.EndRow - a.StartRow + 1 if rows else a.EndColumn - a.StartColumn + 1):
            y = [c.Value for c in self.leading(i, rows)]
            if not y or growth and min(y) <= 0:
                continue
            if growth:
                y = [math.log(t) for t in y]
            n = len(y)
            mx, my = (n + 1) / 2, sum(y) / n
            d = sum((k + 1 - mx) ** 2 for k in range(n))
            b = sum((k + 1 - mx) * (y[k] - my) for k in range(n)) / d if d else 0
            for k in range(a.EndColumn - a.StartColumn + 1 if rows else a.EndRow - a.StartRow + 1):
                z = my + b * (k + 1 - mx)
                z = math.exp(z) if growth else z
                self.sh.getCellByPosition(a.StartColumn + (k if rows else i), a.StartRow + (i if rows else k)).Value = float("%.15g" % round(z, 12))


class MoveCopy(XBox):
    many = True

    def values(self):
        self.look()
        books, self.docs, sheets = [], [], {}
        e = self.s.new("com.sun.star.frame.Desktop").Components.createEnumeration()
        while e.hasMoreElements():
            d = e.nextElement()
            if hasattr(d, "supportsService") and d.supportsService("com.sun.star.sheet.SpreadsheetDocument") and d.CurrentController is not None:
                self.docs.append(d)
        self.docs.sort(key=lambda d: d != self.doc)
        for i, d in enumerate(self.docs):
            books.append((i, name_of(d)))
            sheets[str(i)] = [n for n in d.Sheets.ElementNames if d.Sheets.getByName(n).IsVisible]
        seen = sheets["0"]
        return {"values": {"book": 0, "copy": False}, "books": [(-1, "(new book)")] + books, "sheets": sheets, "here": 0, "at": seen.index(self.sh.Name) if self.sh.Name in seen else 0}

    def done(self, v):
        d = self.docs[v["book"]] if v["book"] >= 0 else None
        names = []
        at = 0
        if d is not None:
            names = list(d.Sheets.ElementNames)
            seen = [n for n in names if d.Sheets.getByName(n).IsVisible]
            at = names.index(seen[v["before"]]) if v["before"] < len(seen) else len(names)
        chosen = [n for n in self.ctrl_sheets()]
        if d is not None and d == self.doc:
            def work():
                pos = at
                last = None
                for n in chosen:
                    if v["copy"]:
                        k = 2
                        while "%s (%d)" % (n, k) in self.doc.Sheets.ElementNames:
                            k += 1
                        last = "%s (%d)" % (n[:31 - len(" (%d)" % k)], k)
                        self.doc.Sheets.copyByName(n, last, pos)
                        pos += 1
                    else:
                        self.doc.Sheets.moveByName(n, pos)
                        pos = list(self.doc.Sheets.ElementNames).index(n) + 1
                        last = n
                self.ctrl.setActiveSheet(self.doc.Sheets.getByName(last))
            self.step("Move or Copy", work)
            return
        if not v["copy"] and len(chosen) == self.doc.Sheets.Count:
            tell_user(self.ctx, self.frame, "A workbook must contain at least one visible worksheet.\n\nTo hide, delete, or move the selected sheet(s), you must first insert a new sheet or unhide a sheet that is already hidden.")
            return
        if d is None:                                          # a new workbook with nothing but these sheets
            new = self.s.new("com.sun.star.frame.Desktop").loadComponentFromURL("private:factory/scalc", "_default", 0, ())
            old = list(new.Sheets.ElementNames)
        else:
            new, old = d, []
        got = [new.Sheets.importSheet(self.doc, n, at + i if d is not None else i) for i, n in enumerate(chosen)]
        got = [new.Sheets.getByIndex(i) for i in got]
        if d is None:
            for n in old:
                x = next((new.Sheets.getByName(m) for m in new.Sheets.ElementNames if m == n and new.Sheets.getByName(m) not in got), None)
                if x is not None:
                    new.Sheets.removeByName(n)
            for n, x in zip(chosen, got):
                if x.Name != n and n not in new.Sheets.ElementNames:
                    x.Name = n
        new.CurrentController.setActiveSheet(got[0])
        if not v["copy"]:
            self.step("Move or Copy", lambda: [self.doc.Sheets.removeByName(n) for n in chosen])
        new.CurrentController.Frame.ContainerWindow.toFront()

    def ctrl_sheets(self):
        """the names of the sheets that are chosen together"""
        try:
            v = [x for x in self.ctrl.getViewData().split(";")]
            tabs = [x for x in v if "/" in x]
            got = [self.doc.Sheets.ElementNames[i] for i, x in enumerate(tabs) if x.split("/")[0].startswith("s")]
            if self.sh.Name in got:
                return got
        except Exception:
            pass
        got = sorted({a.Sheet for a in self.ranges} | {self.ctrl.ActiveSheet.RangeAddress.Sheet})
        return [self.doc.Sheets.ElementNames[i] for i in got]


def name_of(d):
    if d.URL:
        return uno.fileUrlToSystemPath(d.URL).rpartition("/")[2] if d.URL.startswith("file:") else d.URL.rpartition("/")[2]
    return d.CurrentController.Frame.Title.rpartition(" - ")[2] or d.Title


# ---- Insert > Name

def good_name(t):
    return bool(re.fullmatch(r"[^\W\d]([\w.\\?]*)|[\\_][\w.\\?]*", t)) and len(t) <= 255 and not PART.match(t) and not re.fullmatch(r"(?i)r\d*c?\d*|c\d*", t)


def label(t):
    """a text of the sheet as a name, or nothing"""
    t = re.sub(r"[^\w.\\?]", "_", t.strip())
    t = "_" + t if t[:1].isdigit() else t
    return t if t and good_name(t) else ("_" + t if t and good_name("_" + t) else "")


class DefineName(XBox):
    many = True

    def names(self):
        at = first_of(self.at)
        out = {}
        for box in (self.doc.NamedRanges, self.sh.NamedRanges):
            for n in box.ElementNames:
                out[n] = "=" + excel_text(self.doc, box.getByName(n).getTokens(), at)
        return sorted(out.items(), key=lambda x: x[0].lower())

    def values(self):
        a = self.look()
        c = self.cell.CellAddress
        guess = ""
        for x, y in ((c.Column, c.Row), (c.Column - 1, c.Row), (c.Column, c.Row - 1)):
            if x >= 0 and y >= 0:
                q = self.sh.getCellByPosition(x, y)
                if q.Type.value == "TEXT":
                    guess = label(q.String)
                    break
        got = self.names()
        if guess.lower() in [n.lower() for n, _ in got]:
            guess = ""
        for n, t in got:                                       # the selection has a name already
            if t == "=" + shown(self.doc, a):
                guess = n
        return {"values": {"name": guess, "to": "=" + ",".join(shown(self.doc, r) for r in self.ranges)}, "names": got}

    def wrong(self, v):
        if not good_name(v["name"]):
            return {"key": "name", "text": "That name is not valid."}
        if not v["to"].strip().lstrip("="):
            return {"key": "to", "text": "You must enter a formula."}
        return None

    def put(self, v):
        to = v["to"].strip()
        if not to.startswith("="):
            try:
                float(to)
            except ValueError:
                to = '"%s"' % to.replace('"', '""')
        at = first_of(self.at)
        text = api(self.doc, to, at)
        box = next((b for b in (self.sh.NamedRanges, self.doc.NamedRanges) if v["name"].lower() in [n.lower() for n in b.ElementNames]), self.doc.NamedRanges)

        def work():
            old = next((n for n in box.ElementNames if n.lower() == v["name"].lower()), None)
            if old is not None:
                box.getByName(old).setContent(text)
            else:
                box.addNewByName(v["name"], text, at, 0)
        self.step("Define Name", work)

    def asked(self, v):
        if "add" in v:
            v = {"name": v["add"], "to": v["to"]}
            bad = self.wrong(v)
            if bad:
                self.tell({"tried": bad})
                return {}
            self.put(v)
        elif "delete" in v:
            box = next((b for b in (self.sh.NamedRanges, self.doc.NamedRanges) if v["delete"] in b.ElementNames), None)
            if box is not None:
                self.step("Define Name", lambda: box.removeByName(v["delete"]))
        return {"names": self.names()}

    def check(self, v):
        return self.wrong(v)

    def done(self, v):
        old = dict(self.names())
        if old.get(v["name"]) != v["to"]:
            self.put(v)


class CreateNames(XBox):
    def values(self):
        a = self.look()
        self.a = a = self.used(a)
        w, h = a.EndColumn - a.StartColumn, a.EndRow - a.StartRow
        if not w and not h:
            raise ValueError("one cell")
        text = lambda x, y: self.sh.getCellByPosition(x, y).Type.value == "TEXT"
        top = h > 0 and all(text(x, a.StartRow) or x == a.StartColumn and w for x in range(a.StartColumn, a.EndColumn + 1))
        left = w > 0 and all(text(a.StartColumn, y) or y == a.StartRow and h for y in range(a.StartRow, a.EndRow + 1))
        return {"values": {"top": top, "left": left, "bottom": False, "right": False}}

    def done(self, v):
        a, sh = self.a, self.sh
        new = {}

        def add(c, r):
            n = label(c.String) if c.Type.value == "TEXT" else ""
            if n and r[0] <= r[2] and r[1] <= r[3]:
                new.setdefault(n, CellRangeAddress(a.Sheet, *r))
        y0, y1 = a.StartRow + v["top"], a.EndRow - v["bottom"]
        x0, x1 = a.StartColumn + v["left"], a.EndColumn - v["right"]
        for on, y in ((v["top"], a.StartRow), (v["bottom"], a.EndRow)):
            if on:
                for x in range(x0, x1 + 1):
                    add(sh.getCellByPosition(x, y), (x, y0, x, y1))
        for on, x in ((v["left"], a.StartColumn), (v["right"], a.EndColumn)):
            if on:
                for y in range(y0, y1 + 1):
                    add(sh.getCellByPosition(x, y), (x0, y, x1, y))
                corner = sh.getCellByPosition(x, a.StartRow if v["top"] else a.EndRow) if v["top"] or v["bottom"] else None
                if corner is not None:                         # the corner names everything
                    add(corner, (x0, y0, x1, y1))
        if not new:
            return
        box, at = self.doc.NamedRanges, first_of(a)
        there = {n.lower(): n for n in box.ElementNames}

        def put(names):
            def work():
                for n in names:
                    text = api(self.doc, shown(self.doc, new[n]), at)
                    if n.lower() in there:
                        box.getByName(there[n.lower()]).setContent(text)
                    else:
                        box.addNewByName(n, text, at, 0)
            if names:
                self.step("Create Names", work)
        clash = [n for n in new if n.lower() in there]
        if not clash:
            put(list(new))
        else:
            tell_user(self.ctx, self.frame, "Replace existing definition of '%s'?" % clash[0], "question", ("&Yes", "&No", "Cancel"), 0,
                      lambda b: put(list(new)) if b == 0 else put([n for n in new if n not in clash]) if b == 1 else None)


class PasteName(XBox):
    def values(self):
        self.look()
        names = sorted(set(self.doc.NamedRanges.ElementNames) | set(self.sh.NamedRanges.ElementNames), key=str.lower)
        if not names:
            raise ValueError("no names")
        return {"values": {}, "names": names, "typing": False}

    def done(self, v):
        if v.get("list"):
            a, at = self.cell.CellAddress, first_of(self.at)
            rows = [(n, "'=" + excel_text(self.doc, named(self.doc, n, self.sheet).getTokens(), at)) for n in sorted(set(self.doc.NamedRanges.ElementNames) | set(self.sh.NamedRanges.ElementNames), key=str.lower)]
            self.step("Paste Name", lambda: cells(self.doc, CellRangeAddress(a.Sheet, a.Column, a.Row, a.Column + 1, a.Row + len(rows) - 1)).setFormulaArray(tuple(rows)))
        else:
            self.step("Paste Name", lambda: self.cell.setTokens(tokens(self.doc, v["name"], self.cell.CellAddress)))


class ApplyNames(XBox):
    many = True

    def values(self):
        self.look()
        self.names = {}
        for box in (self.doc.NamedRanges, self.sh.NamedRanges):
            for n in box.ElementNames:
                c = box.getByName(n).getReferredCells()
                if c is not None and hasattr(c, "RangeAddress"):
                    self.names[n] = c.RangeAddress
        if not self.names:
            raise ValueError("no names")
        order = sorted(self.names, key=str.lower)
        return {"values": {"kind": True, "use": True, "omitcol": True, "omitrow": True, "order": "row"}, "names": order, "chosen": order}

    def check(self, v):
        self.work = self.changes(v)
        return None if self.work else {"text": "Microsoft Excel cannot find any references to replace."}

    REF = re.compile(r"""("(?:[^"]|"")*")|((?:(?:'(?:[^']|'')+'|[A-Za-z_][\w.]*)!)?\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?)(?![\w(!.])""")

    def changes(self, v):
        one = len(self.ranges) == 1 and (self.at.StartColumn, self.at.StartRow) == (self.at.EndColumn, self.at.EndRow)
        place = self.sh if one else self.sel
        out = []
        for r in place.queryContentCells(16).RangeAddresses:
            for y in range(r.StartRow, r.EndRow + 1):
                for x in range(r.StartColumn, r.EndColumn + 1):
                    c = self.sh.getCellByPosition(x, y)
                    if c.getArrayFormula():
                        continue
                    old = excel_text(self.doc, c.getTokens(), c.CellAddress)
                    new = self.REF.sub(lambda m: m[1] or self.swap(m[2], c.CellAddress, v), old)
                    if new != old:
                        out.append((c, new))
        return out

    def swap(self, t, at, v):
        a = one_ref(self.doc, t, self.sheet)
        if a is None or not v["kind"] and t.replace("$", "") != t and "$" not in t or not v["kind"] and t.count("$") < (4 if ":" in t else 2):
            return t
        for n in v["names"]:
            if same(self.names[n], a):
                return n
        if not v["use"] or (a.StartColumn, a.StartRow) != (a.EndColumn, a.EndRow):
            return t
        inside = lambda b: b.Sheet == a.Sheet and b.StartColumn <= a.StartColumn <= b.EndColumn and b.StartRow <= a.StartRow <= b.EndRow
        row = next((n for n in v["names"] if inside(self.names[n]) and self.names[n].StartRow == self.names[n].EndRow and self.names[n].StartColumn < self.names[n].EndColumn), None)
        col = next((n for n in v["names"] if inside(self.names[n]) and self.names[n].StartColumn == self.names[n].EndColumn and self.names[n].StartRow < self.names[n].EndRow), None)
        if row and at.Column == a.StartColumn and (v["omitcol"] or not col):
            return row
        if col and at.Row == a.StartRow and (v["omitrow"] or not row):
            return col
        if row and col:
            return "%s %s" % ((row, col) if v["order"] == "row" else (col, row))
        return t

    def done(self, v):
        self.step("Apply Names", lambda: [c.setTokens(tokens(self.doc, t, c.CellAddress)) for c, t in self.work])


class LabelRanges(XBox):
    def values(self):
        a = self.look()
        self.was = [(k, i) for k in ("row", "column") for i in range(self.box(k).Count)]
        one = (a.StartColumn, a.StartRow) == (a.EndColumn, a.EndRow)
        return {"values": {"range": shown(self.doc, a, self.sheet), "kind": "row" if a.EndRow > a.StartRow or one else "column"},
                "ranges": [(shown(self.doc, self.box(k).getByIndex(i).LabelArea), k) for k, i in self.was]}

    def box(self, k):
        return self.doc.RowLabelRanges if k == "row" else self.doc.ColumnLabelRanges

    def asked(self, v):
        a = ref(self.doc, v["range"], self.sheet)
        return {"bad": True} if a is None else {"range": shown(self.doc, a)}

    def done(self, v):
        new = [(ref(self.doc, t, self.sheet), k) for t, k in v["ranges"]]

        def work():
            for k in ("row", "column"):
                b = self.box(k)
                for i in reversed(range(b.Count)):
                    if not any(q == k and same(a, b.getByIndex(i).LabelArea) for a, q in new):
                        b.removeByIndex(i)
                for a, q in new:
                    if q == k and not any(same(a, b.getByIndex(i).LabelArea) for i in range(b.Count)):
                        c = self.doc.Sheets.getByIndex(a.Sheet).createCursorByRange(cells(self.doc, a))
                        c.collapseToCurrentRegion()
                        r = c.RangeAddress
                        data = CellRangeAddress(a.Sheet, a.EndColumn + 1, a.StartRow, max(a.EndColumn + 1, r.EndColumn), a.EndRow) if k == "row" else \
                            CellRangeAddress(a.Sheet, a.StartColumn, a.EndRow + 1, a.EndColumn, max(a.EndRow + 1, r.EndRow))
                        b.addNew(a, data)
        self.step("Label Ranges", work)


# ---- Data

FN = ("SUM", "COUNT", "AVERAGE", "MAX", "MIN", "PRODUCT", "COUNTNUMS", "STDEV", "STDEVP", "VAR", "VARP")
subtotals = {}


class Subtotal(XBox):
    def values(self):
        self.look()
        self.a = a = self.region()
        if a.StartRow == a.EndRow or self.sh.isProtected() or self.sel.IsMerged:
            raise ValueError("no list")
        self.select(a)
        first = [self.sh.getCellByPosition(x, a.StartRow) for x in range(a.StartColumn, min(a.EndColumn, a.StartColumn + 1023) + 1)]
        n = len(first)
        number_ = self.sh.getCellByPosition(a.StartColumn + n - 1, a.StartRow + 1).Type.value != "TEXT"
        v = {"by": 0, "fn": "SUM" if number_ else "COUNT", "replace": True, "breaks": False, "below": True}
        to = [n - 1]
        old = subtotals.get(self.key())
        if old:
            v, to = dict(old[0]), [i for i in old[1] if i < n] or to
        return {"values": v, "names": [c.String or "(Column %s)" % letters(a.StartColumn + i) for i, c in enumerate(first)], "to": to}

    def key(self):
        return self.doc.RuntimeUID, self.a.Sheet, self.a.StartColumn, self.a.StartRow

    def done(self, v):
        x = cells(self.doc, self.a)
        if v.get("remove"):
            self.step("Subtotal", x.removeSubTotals)
            return
        subtotals[self.key()] = {k: v[k] for k in ("by", "fn", "replace", "breaks", "below")}, v["to"]
        d = x.createSubTotalDescriptor(True)
        cols = []
        for i in v["to"]:
            c = uno.createUnoStruct("com.sun.star.sheet.SubTotalColumn")
            c.Column, c.Function = i, uno.Enum("com.sun.star.sheet.GeneralFunction", v["fn"])
            cols.append(c)
        d.addNew(tuple(cols), v["by"])
        d.EnableSort, d.InsertPageBreaks, d.BindFormatsToContent = False, v["breaks"], True

        def work():
            if self.sh.TotalsRowBelow != v["below"]:
                self.sh.TotalsRowBelow = v["below"]
            x.applySubTotals(d, v["replace"])
        self.step("Subtotal", work)


class AdvancedFilter(XBox):
    def values(self):
        self.look()
        a = self.region()
        self.found = a if a.EndRow > a.StartRow else None
        crit = named(self.doc, "Criteria", self.sheet)
        crit = crit.getReferredCells() if crit is not None else None
        return {"values": {"copy": False, "list": shown(self.doc, a, self.sheet) if self.found else "", "criteria": shown(self.doc, crit.RangeAddress, self.sheet) if crit is not None else "", "to": "", "unique": False}}

    def check(self, v):
        self.list = ref(self.doc, v["list"], self.sheet)
        if self.list is None:
            return {"key": "list", "text": BAD}
        self.list = self.used(self.list)
        self.crit = None
        if v["criteria"].strip():
            self.crit = ref(self.doc, v["criteria"], self.sheet)
            if self.crit is None:
                return {"key": "criteria", "text": BAD}
            self.crit = self.used(self.crit)
        self.to = None
        if v["copy"]:
            self.to = ref(self.doc, v["to"], self.sheet)
            if self.to is None:
                return {"key": "to", "text": "The extract range has a missing or illegal field name." if v["to"].strip() and False else BAD}
            if self.to.Sheet != self.ctrl.ActiveSheet.RangeAddress.Sheet:
                return {"key": "to", "text": "You can only copy filtered data to the active sheet."}
        if self.crit is not None:
            heads = {cells(self.doc, self.list).getCellByPosition(i, 0).String.strip().lower() for i in range(self.list.EndColumn - self.list.StartColumn + 1)}
            c = cells(self.doc, self.crit)
            if self.crit.StartRow == self.crit.EndRow or not any(c.getCellByPosition(i, 0).String.strip().lower() in heads for i in range(self.crit.EndColumn - self.crit.StartColumn + 1)):
                return {"key": "criteria", "text": "The extract range has a missing or illegal field name."}
        return None

    def fields(self):
        """the criteria: a row = all of them, one below the other = one of them; plain text means "begins with" """
        F, C = "com.sun.star.sheet.FilterOperator2.", "com.sun.star.sheet.FilterConnection"
        const = uno.getConstantByName
        lst, crit = cells(self.doc, self.list), cells(self.doc, self.crit)
        heads = [lst.getCellByPosition(i, 0).String.strip().lower() for i in range(self.list.EndColumn - self.list.StartColumn + 1)]
        out = []
        for r in range(1, self.crit.EndRow - self.crit.StartRow + 1):
            begin = True
            for k in range(self.crit.EndColumn - self.crit.StartColumn + 1):
                h, c = crit.getCellByPosition(k, 0).String.strip().lower(), crit.getCellByPosition(k, r)
                if h not in heads or c.Type.value == "EMPTY":
                    continue
                f = uno.createUnoStruct("com.sun.star.sheet.TableFilterField3")
                f.Connection = uno.Enum(C, "OR" if begin and out else "AND")
                f.Field = heads.index(h)
                v = uno.createUnoStruct("com.sun.star.sheet.FilterFieldValue")
                if c.Type.value == "VALUE" or c.Type.value == "FORMULA" and c.FormulaResultType2 == 1:
                    op, v.IsNumeric, v.NumericValue, v.StringValue = "EQUAL", True, c.Value, c.String
                else:
                    t = c.String
                    m = re.match(r"(<=|>=|<>|<|>|=)?(.*)$", t, re.S)
                    op = {"<=": "LESS_EQUAL", ">=": "GREATER_EQUAL", "<>": "NOT_EQUAL", "<": "LESS", ">": "GREATER", "=": "EQUAL", None: "EQUAL"}[m[1]]
                    rest = m[2]
                    if not rest and m[1] in ("=", "<>"):
                        op = "EMPTY" if m[1] == "=" else "NOT_EMPTY"
                    n = value_of(self, rest)
                    if n is not None and m[1]:
                        v.IsNumeric, v.NumericValue, v.StringValue = True, n, rest
                    else:
                        v.IsNumeric, v.StringValue = False, rest
                        if op in ("EQUAL", "NOT_EQUAL"):
                            v.StringValue = pattern(rest + ("*" if m[1] is None else ""))
                f.Operator = const(F + op)
                v.FilterType = 0 if v.IsNumeric else 1         # com.sun.star.sheet.FilterFieldType
                f.Values = (v,)
                out.append(f)
                begin = False
            if begin:                                          # an empty row lets everything through
                return []
        return out

    def done(self, v):
        x = cells(self.doc, self.list)
        d = x.createFilterDescriptor(True)
        if self.crit is not None:
            d.setFilterFields3(tuple(self.fields()))
        d.ContainsHeader, d.SkipDuplicates, d.IsCaseSensitive = True, v["unique"], False
        d.UseRegularExpressions = True                         # the only way to have * and ? in a filter: see pattern()
        d.CopyOutputData = v["copy"]
        if v["copy"]:
            d.OutputPosition = first_of(self.to)
        self.step("Advanced Filter", lambda: x.filter(d))


def pattern(t):
    """Excel's * ? ~ as the regular expression of a filter"""
    out, i = "", 0
    while i < len(t):
        c = t[i]
        if c == "~" and t[i + 1:i + 2] in ("*", "?", "~"):
            i += 1
            out += re.escape(t[i])
        else:
            out += {"*": ".*", "?": "."}.get(c) or re.escape(c)
        i += 1
    return "^" + out + "$"


def unpattern(t):
    """and back"""
    if not (t.startswith("^") and t.endswith("$")):
        return t
    t = re.sub(r"\\(.)|(\.\*)|(\.)", lambda m: "*" if m[2] else "?" if m[3] else ("~" + m[1] if m[1] in "*?~" else m[1]), t[1:-1])
    return t


# ---- Data > Filter > AutoFilter: the list below an arrow, Custom and Top 10

ARROW = 18                                                     # as wide as LibreOffice draws it, in pixels


def filter_area(doc, sheet):
    """the range that carries the arrows"""
    free = doc.getPropertyValue("UnnamedDatabaseRanges")
    for r in [free.getByTable(sheet)] if free.hasByTable(sheet) else []:
        if r.AutoFilter:
            return r.getDataArea()
    for n in doc.DatabaseRanges.ElementNames:
        r = doc.DatabaseRanges.getByName(n)
        if r.AutoFilter and r.getDataArea().Sheet == sheet:
            return r.getDataArea()
    return None


OPS = {}
for _n in ("EMPTY", "NOT_EMPTY", "EQUAL", "NOT_EQUAL", "GREATER", "GREATER_EQUAL", "LESS", "LESS_EQUAL", "TOP_VALUES", "TOP_PERCENT", "BOTTOM_VALUES", "BOTTOM_PERCENT", "CONTAINS", "DOES_NOT_CONTAIN",
           "BEGINS_WITH", "DOES_NOT_BEGIN_WITH", "ENDS_WITH", "DOES_NOT_END_WITH"):
    OPS[uno.getConstantByName("com.sun.star.sheet.FilterOperator2." + _n)] = _n
NUMBERS = {n: i for i, n in OPS.items()}


class Conditions:
    """what each column of the list asks for: {column: ("AND" or "OR", [(operator, [(is number, number, text), ...]), ...])}"""
    def __init__(self, doc, area):
        self.doc, self.area = doc, area
        self.d = cells(doc, area).createFilterDescriptor(False)
        self.by = {}
        first = None
        for i, f in enumerate(self.d.getFilterFields3()):
            if i == 0 or f.Connection.value == "OR":
                group = {}
            c = (OPS[f.Operator], [(v.IsNumeric, v.NumericValue, v.StringValue) for v in f.Values])
            how, have = self.by.get(f.Field, ("AND", []))
            if c not in have:
                have.append(c)
                how = "AND" if f.Field in group else "OR" if len(have) > 1 else how
            group[f.Field] = 1
            self.by[f.Field] = (how, have)

    def put(self, box, field, how=None, conditions=None):
        if conditions:
            self.by[field] = (how or "AND", conditions)
        else:
            self.by.pop(field, None)
        rows_ = [[]]                                           # "or" binds weaker in LibreOffice: every combination is a group of its own
        for f in sorted(self.by):
            how, have = self.by[f]
            rows_ = [r + [(f, c)] for r in rows_ for c in have] if how == "OR" else [r + [(f, c) for c in have] for r in rows_]
        out = []
        for r in rows_:
            for i, (f, (op, vals)) in enumerate(r):
                x = uno.createUnoStruct("com.sun.star.sheet.TableFilterField3")
                x.Connection = uno.Enum("com.sun.star.sheet.FilterConnection", "OR" if i == 0 and out else "AND")
                x.Field, x.Operator = f, NUMBERS[op]
                vs = []
                for num, n, t in vals:
                    v = uno.createUnoStruct("com.sun.star.sheet.FilterFieldValue")
                    v.IsNumeric, v.NumericValue, v.StringValue, v.FilterType = num, n, t, 0 if num else 1
                    vs.append(v)
                x.Values = tuple(vs)
                out.append(x)
        self.d.setFilterFields3(tuple(out))
        self.d.ContainsHeader, self.d.CopyOutputData = True, False
        self.d.UseRegularExpressions = any(t.startswith("^") for _h, have in self.by.values() for _op, vals in have for num, _n, t in vals if not num)
        sel = self.doc.CurrentSelection
        box.step("AutoFilter", lambda: cells(self.doc, self.area).filter(self.d))
        box.ctrl.select(sel)


def column_items(doc, area, col, seen_only=True):
    """(shown text, is number, number) of a column, each once: numbers first, then words; and whether cells are empty.  Rows that another column hides do not count"""
    a = CellRangeAddress(area.Sheet, area.StartColumn + col, area.StartRow + 1, area.StartColumn + col, area.EndRow)
    if a.StartRow > a.EndRow:
        return [], False
    x = cells(doc, a)
    data = x.getDataArray()
    got, empty = {}, False
    parts = x.queryVisibleCells().RangeAddresses if seen_only else [a]
    for p in parts:
        for y in range(p.StartRow, p.EndRow + 1):
            v = data[y - a.StartRow][0]
            if v == "":
                empty = True
                continue
            if (type(v), v) in got:
                continue
            got[(type(v), v)] = x.getCellByPosition(0, y - a.StartRow).String
            if len(got) > 5000:
                break
    out = {}
    for (k, v), t in sorted(got.items(), key=lambda i: (i[0][0] is str, i[0][1] if i[0][0] is not str else i[0][1].lower())):
        out.setdefault(t.lower(), (t, k is not str, v if k is not str else 0.0))
    return list(out.values()), empty


def still(doc, change, *a):
    """one change without a line in the Undo list: LibreOffice opens the lock itself after each change"""
    um = doc.UndoManager
    um.lock()
    try:
        return change(*a)
    finally:
        um.unlock()


def auto_filter(ctx, frame):
    """the arrows on and off.  LibreOffice does the second only for the columns that are selected, and leaves the rows hidden"""
    ctrl = frame.getController()
    doc, sheet = ctrl.getModel(), ctrl.ActiveSheet
    if sheet.isProtected():
        return False
    sel = doc.CurrentSelection
    a = filter_area(doc, sheet.RangeAddress.Sheet)
    if a is None:
        if not hasattr(sel, "RangeAddress"):
            return False
        a = sel.RangeAddress
        if (a.StartColumn, a.StartRow) == (a.EndColumn, a.EndRow):
            c = sheet.createCursorByRange(sel)
            c.collapseToCurrentRegion()
            a = c.RangeAddress
        if not cells(doc, a).queryContentCells(CONTENT).RangeAddresses:
            tell_user(ctx, frame, "No list was found. Select a single cell within your list, and then Microsoft Excel can select the list for you.")
            return True
        e = sheet.createCursor()
        e.gotoEndOfUsedArea(False)
        a.EndRow, a.EndColumn = max(a.StartRow, min(a.EndRow, e.RangeAddress.EndRow)), max(a.StartColumn, min(a.EndColumn, e.RangeAddress.EndColumn))
    ctrl.select(cells(doc, a))
    settings(ctx, frame).run(".uno:DataFilterAutoFilter", PanelessReal=True)
    ctrl.select(sel)
    return True


def filter_column(cls, col):
    return type(cls.__name__, (cls,), {"col": col})


class FilterList(XBox):
    col = 0

    def begin(self, frame, app):
        out = super().begin(frame, app)
        out["box"] = "Excel.FilterList"
        return out

    def values(self):
        self.look()
        self.area_ = filter_area(self.doc, self.sheet)
        self.c = Conditions(self.doc, self.area_)
        seen, me = self.c.by, self.c.by.get(self.col)
        items, empty = column_items(self.doc, self.area_, self.col, me is None)
        out = [["(All)", "all"], ["(Top 10...)", "top"], ["(Custom...)", "custom"]] + [[t, [num, n, t]] for t, num, n in items] + ([["(Blanks)", "blanks"], ["(NonBlanks)", "full"]] if empty else [])
        now = 0
        if me:
            now = 2
            if me[1][0][0].startswith(("TOP", "BOTTOM")):
                now = 1
            elif me[1][0][0] in ("EMPTY", "NOT_EMPTY"):
                now = next((i for i, x in enumerate(out) if x[1] == ("blanks" if me[1][0][0] == "EMPTY" else "full")), 2)
            elif len(me[1]) == 1 and me[1][0][0] == "EQUAL" and len(me[1][0][1]) == 1:
                want = unpattern(me[1][0][1][0][2]).lower()
                now = next((i for i, x in enumerate(out) if isinstance(x[1], list) and x[0].lower() == want), 2)
        x, y, w = spot(self.ctrl, self.area_.StartColumn + self.col, self.area_.StartRow)
        return {"values": {}, "list": out, "now": now, "x": x, "y": y, "w": w, "wide": w, "under": under(self.frame)}

    def done(self, v):
        p = v["pick"]
        if p in ("top", "custom"):
            show(self.ctx, self.frame, "excel", filter_column(TopTen if p == "top" else CustomFilter, self.col))
            return
        self.c.put(self, self.col, "AND", {"all": None, "blanks": [("EMPTY", [(False, 0.0, "")])], "full": [("NOT_EMPTY", [(False, 0.0, "")])]}[p] if isinstance(p, str) else [("EQUAL", [(bool(p[0]), float(p[1]), p[2])])])


class TopTen(XBox):
    col = 0
    lowest = {}                                                 # a column that shows the lowest rows by per cent: (rows, per cent)

    def values(self):
        self.look()
        self.area_ = filter_area(self.doc, self.sheet)
        self.c = Conditions(self.doc, self.area_)
        op, vals = self.c.by.get(self.col, ("", [("", [])]))[1][0]
        was = op.startswith(("TOP", "BOTTOM"))
        n = 10
        if was:
            try:
                n = int(float(vals[0][2] or vals[0][1]))
            except ValueError:
                pass
        count, per_cent = self.lowest.get(self.key(), (0, 0))
        if op == "BOTTOM_VALUES" and n == count:
            return {"values": {"top": False, "n": per_cent, "percent": True}}
        return {"values": {"top": not op.startswith("BOTTOM"), "n": n, "percent": op.endswith("PERCENT")}}

    def key(self):
        return self.doc.RuntimeUID, self.sheet, self.col

    def done(self, v):
        op, n = ("TOP_" if v["top"] else "BOTTOM_") + ("PERCENT" if v["percent"] else "VALUES"), int(v["n"])
        self.lowest.pop(self.key(), None)
        if op == "BOTTOM_PERCENT":                              # LibreOffice shows one row too many (25 % of 4: 2): counted here
            a = self.area_
            x = cells(self.doc, CellRangeAddress(a.Sheet, a.StartColumn + self.col, min(a.StartRow + 1, a.EndRow), a.StartColumn + self.col, a.EndRow))
            many = sum(1 for (y,) in x.getDataArray() if not isinstance(y, str))
            op, n = "BOTTOM_VALUES", max(1, many * n // 100)
            self.lowest[self.key()] = n, int(v["n"])
        self.c.put(self, self.col, "AND", [(op, [(False, 0.0, str(n))])])


class CustomFilter(XBox):
    col = 0
    WAYS = {"BEGINS_WITH": (False, "%s*"), "DOES_NOT_BEGIN_WITH": (True, "%s*"), "ENDS_WITH": (False, "*%s"), "DOES_NOT_END_WITH": (True, "*%s"), "CONTAINS": (False, "*%s*"), "DOES_NOT_CONTAIN": (True, "*%s*")}

    def values(self):
        self.look()
        self.area_ = filter_area(self.doc, self.sheet)
        self.c = Conditions(self.doc, self.area_)
        items, _empty = column_items(self.doc, self.area_, self.col, False)
        how, have = self.c.by.get(self.col, ("AND", []))
        rows_ = [self.shown_(*c) for c in have] if len(have) < 3 and not any(c[0].startswith(("TOP", "BOTTOM")) or len(c[1]) != 1 for c in have) else []
        if len(have) == 1 and len(have[0][1]) == 2 and have[0][0] == "EQUAL":     # two values chosen in LibreOffice's list
            how, rows_ = "OR", [self.shown_("EQUAL", [x]) for x in have[0][1]]
        rows_ += [("EQUAL", ""), ("", "")][len(rows_):]
        name = cells(self.doc, self.area_).getCellByPosition(self.col, 0).String or "(Column %s)" % letters(self.area_.StartColumn + self.col)
        return {"values": {"op0": rows_[0][0], "v0": rows_[0][1], "and": how == "AND", "op1": rows_[1][0], "v1": rows_[1][1]}, "name": name, "items": [t for t, _num, _n in items]}

    def shown_(self, op, vals):
        if op in ("EMPTY", "NOT_EMPTY"):
            return ("EQUAL" if op == "EMPTY" else "NOT_EQUAL"), ""
        t = vals[0][2]
        if t.startswith("^"):
            t = unpattern(t)
            for w, (no, mask) in self.WAYS.items():
                a, b = mask.split("%s")
                body = t[len(a):len(t) - len(b)]
                if no == (op == "NOT_EQUAL") and t.startswith(a) and t.endswith(b) and len(t) > len(a + b) and not re.search(r"[*?~]", body):
                    if w in ("CONTAINS", "DOES_NOT_CONTAIN") or t.count("*") == 1:
                        return w, body
        elif not t and vals[0][0]:
            t = "%.15g" % vals[0][1]
        return op, t

    def condition(self, op, t):
        t = t.strip()
        if op in self.WAYS:
            no, mask = self.WAYS[op]
            return "NOT_EQUAL" if no else "EQUAL", [(False, 0.0, pattern(mask % t))]
        if not t and op in ("EQUAL", "NOT_EQUAL"):
            return "EMPTY" if op == "EQUAL" else "NOT_EMPTY", [(False, 0.0, "")]
        n = value_of(self, t)
        if n is not None:
            return op, [(True, n, t)]
        if op in ("EQUAL", "NOT_EQUAL") and re.search(r"[*?~]", t):
            t = pattern(t)
        return op, [(False, 0.0, t)]

    def done(self, v):
        have = [self.condition(v["op%d" % i], v["v%d" % i]) for i in (0, 1) if v["op%d" % i] and (v["v%d" % i].strip() or v["op%d" % i] in ("EQUAL", "NOT_EQUAL") and (i == 0 or v["op1"]))]
        pat = any(t.startswith("^") for _op, vals in have for num, _n, t in vals if not num)
        if pat:                                                # one switch for all of them
            have = [(op, [(num, n, t if num or t.startswith("^") or op not in ("EQUAL", "NOT_EQUAL") else pattern(t)) for num, n, t in vals]) for op, vals in have]
        self.c.put(self, self.col, "AND" if v["and"] else "OR", have)


def under(frame):
    """from the lower edge of the window up to the upper edge of the sheet's cells"""
    w = frame.ComponentWindow
    grid = grid_of(frame).getPosSize()
    return frame.ContainerWindow.getPosSize().Height - w.getPosSize().Y - grid.Y


def grid_of(frame):
    return max((k for k in frame.ComponentWindow.getWindows() if hasattr(k, "getWindows")), key=lambda k: k.getPosSize().Height * k.getPosSize().Width)


def head(ctrl):
    """the row and column headings, in pixels"""
    if not ctrl.ColumnRowHeaders:
        return 0, 0
    return HEAD_W, HEAD_H


HEAD_W, HEAD_H = 31, 17


def spot(ctrl, col, row):
    """where a cell is in the sheet's window: x, the lower edge, how wide"""
    v, sh = ctrl.VisibleRange, ctrl.ActiveSheet
    dpi = ctrl.Frame.ContainerWindow.getInfo().PixelPerMeterX * 0.0254
    zoom = ctrl.ZoomValue / 100 if ctrl.ZoomType == 3 else 1.0
    px = lambda n: int(n / 2540 * dpi * zoom + .5)
    c0, r0 = (0 if ctrl.hasFrozenPanes() and col < ctrl.SplitColumn else v.StartColumn), (0 if ctrl.hasFrozenPanes() and row < ctrl.SplitRow else v.StartRow)
    x = sum(px(sh.Columns.getByIndex(i).Width) for i in range(c0, col) if sh.Columns.getByIndex(i).IsVisible)
    y = sum(px(sh.Rows.getByIndex(i).Height) for i in range(r0, row + 1) if sh.Rows.getByIndex(i).IsVisible)
    a, b = head(ctrl)
    return x + a, y + b, px(sh.Columns.getByIndex(col).Width)


def filter_open(ctx, frame, col, row):
    """opens the list if this cell carries an arrow"""
    ctrl = frame.getController()
    sheet = ctrl.ActiveSheet
    a = filter_area(ctrl.getModel(), sheet.RangeAddress.Sheet)
    if a is None or row != a.StartRow or not a.StartColumn <= col <= a.EndColumn or sheet.isProtected():
        return False
    return show(ctx, frame, "excel", filter_column(FilterList, col - a.StartColumn))


def pick(ctx, frame):
    """Alt+Down on a cell with an arrow"""
    c = frame.getController().getModel().CurrentSelection
    return hasattr(c, "CellAddress") and filter_open(ctx, frame, c.CellAddress.Column, c.CellAddress.Row)


class Clicks(unohelper.Base, XEnhancedMouseClickHandler):
    """a press on an arrow"""
    def __init__(self, ctx, frame):
        self.ctx, self.frame = ctx, frame

    def mousePressed(self, ev):
        try:
            if ev.Buttons != 1 or ev.Modifiers or not hasattr(ev.Target, "CellAddress") or _open:
                return True
            at, ctrl = ev.Target.CellAddress, self.frame.getController()
            a = filter_area(ctrl.getModel(), at.Sheet)
            if a is None or at.Row != a.StartRow or not a.StartColumn <= at.Column <= a.EndColumn or ctrl.ActiveSheet.isProtected():
                return True
            x, low, w = spot(ctrl, at.Column, at.Row)
            hx, hy = head(ctrl)
            if not (x - hx + w - ARROW - 1 <= ev.X <= x - hx + w and low - hy - ARROW - 2 <= ev.Y <= low - hy):
                return True
            first_thread(self.ctx, lambda: filter_open(self.ctx, self.frame, at.Column, at.Row))
            return False
        except Exception as e:
            log("filter", type(e).__name__, e)
            return True

    def mouseReleased(self, ev):
        return True

    def disposing(self, ev):
        pass




def value_of(box, t):
    try:
        return float(t.strip().replace(",", ""))
    except ValueError:
        pass
    if not re.search(r"\d", t):
        return None
    n = box.s.new("com.sun.star.util.NumberFormatter")
    n.attachNumberFormatsSupplier(box.doc)
    try:
        return n.convertStringToNumber(box.doc.NumberFormats.getStandardFormat(1, box.doc.CharLocale), t)
    except Exception:
        return None


class GoalSeek(XBox):
    def values(self):
        self.look()
        c = self.cell.CellAddress
        return {"values": {"cell": letters(c.Column) + str(c.Row + 1), "value": "", "by": ""}}

    def check(self, v):
        self.goal, self.by = ref(self.doc, v["cell"], self.sheet, True), ref(self.doc, v["by"], self.sheet, True)
        if self.goal is None:
            return {"key": "cell", "text": BAD}
        self.target = value_of(self, v["value"])
        if self.target is None:
            return {"key": "value", "text": "Your entry cannot be used. An integer or decimal number may be required."}
        if self.by is None:
            return {"key": "by", "text": BAD}
        if self.one(self.goal).Type.value != "FORMULA":
            return {"key": "cell", "text": "Cell must contain a formula."}
        if self.one(self.by).Type.value in ("FORMULA", "TEXT"):
            return {"key": "by", "text": "Cell must contain a value."}
        return None

    def one(self, a):
        return self.doc.Sheets.getByIndex(a.Sheet).getCellByPosition(a.StartColumn, a.StartRow)

    def done(self, v):
        r = self.doc.seekGoal(first_of(self.goal), first_of(self.by), repr(self.target))
        by, goal = self.one(self.by), self.one(self.goal)
        old, was = by.Value, self.doc.isModified()
        empty = by.Type.value == "EMPTY"
        try:
            now = float(r.Result)
        except (TypeError, ValueError):
            now = old
        put = lambda n: self.still(by.setFormula, "") if n is None else self.still(by.setValue, n)
        put(now)
        found = abs(goal.Value - self.target) < 0.001

        def back():
            put(None if empty else old)
            self.doc.setModified(was)

        class Status(GoalStatus):
            data = {"cell": span(self.goal, size(self.doc), False), "found": found, "target": "%.10g" % self.target, "now": goal.String}

            def closed(me):
                keep, me.then = me.then is not None, None
                back()
                XBox.closed(me)
                if keep:
                    self.step("Goal Seek", lambda: setattr(by, "Value", now))
        if not show(self.ctx, self.frame, "excel", Status):
            back()


class GoalStatus(XBox):
    data = {}

    def begin(self, frame, app):
        out = super().begin(frame, app)
        out["box"] = "Excel.GoalStatus"
        return out

    def values(self):
        return dict(self.data, values={})


class Consolidate(XBox):
    def values(self):
        self.look()
        self.d = d = self.doc.createConsolidationDescriptor(True)
        fn = d.getFunction().value
        return {"values": {"fn": fn if fn in FN else "SUM", "ref": "", "top": d.getUseColumnHeaders(), "left": d.getUseRowHeaders(), "link": d.getInsertLinks()},
                "refs": [shown(self.doc, a) for a in d.getSources()]}

    def asked(self, v):
        a = ref(self.doc, v["ref"], self.sheet)
        return {"bad": True} if a is None else {"ref": shown(self.doc, a)}

    def check(self, v):
        if v["ref"].strip():
            a = ref(self.doc, v["ref"], self.sheet)
            if a is None:
                return {"key": "ref", "text": BAD}
            if shown(self.doc, a) not in v["refs"]:
                v["refs"].append(shown(self.doc, a))
        if not v["refs"]:
            return {"key": "ref", "text": "No data was consolidated."}
        src = [ref(self.doc, t, self.sheet) for t in v["refs"]]
        here = self.at
        if any(a.Sheet == here.Sheet and a.StartColumn <= here.StartColumn <= a.EndColumn and a.StartRow <= here.StartRow <= a.EndRow for a in src):
            return {"key": "ref", "text": "Source reference overlaps destination area."}
        if v["link"] and any(a.Sheet == here.Sheet and a.EndRow >= here.StartRow for a in src):       # LibreOffice adds rows for the links: they must not push the source down
            return {"key": "ref", "text": "References can not be inserted above the source data."}
        self.src = src
        return None

    def done(self, v):
        d = self.d
        d.setFunction(uno.Enum("com.sun.star.sheet.GeneralFunction", v["fn"]))
        d.setSources(tuple(self.src))
        d.setStartOutputPosition(first_of(self.at))
        d.setUseColumnHeaders(v["top"]); d.setUseRowHeaders(v["left"]); d.setInsertLinks(v["link"])
        self.step("Consolidate", lambda: self.doc.consolidate(d))


# ---- Tools > Protection

WRONG_WORD = "The password you supplied is not correct. Verify that the CAPS LOCK key is off and be sure to use the correct capitalization."


def free(ctrl):
    """LibreOffice: when a protected sheet was saved, its charts and pictures cannot be chosen any more after the protection is off, until the view is set again"""
    try:
        ctrl.restoreViewData(ctrl.getViewData())
    except Exception as e:
        log("unprotect", type(e).__name__, e)


class ProtectSheet(XBox):
    many = True

    def values(self):
        return {"values": {"contents": True, "objects": True, "scenarios": True, "password": ""}}

    def what(self):
        return self.ctrl.ActiveSheet

    def done(self, v):
        if v.get("contents", v.get("structure")):
            self.what().protect(v["password"])

    @classmethod
    def open(cls, ctx, frame):
        ctrl = frame.getController()
        what = ctrl.ActiveSheet if cls is ProtectSheet else ctrl.getModel()
        if not what.isProtected():
            return show(ctx, frame, "excel", cls)
        try:                                                   # without a password at once
            what.unprotect("")
        except Exception:
            pass
        if not what.isProtected():
            free(ctrl)
            return True
        k = type("Unprotect", (Unprotect,), {"what": what, "title": "Unprotect Sheet" if cls is ProtectSheet else "Unprotect Workbook"})
        return show(ctx, frame, "excel", k)


class ProtectBook(ProtectSheet):
    def values(self):
        return {"values": {"structure": True, "windows": False, "password": ""}}

    def what(self):
        return self.doc


class Unprotect(XBox):
    def values(self):
        return {"values": {"password": ""}, "title": self.title}

    def done(self, v):
        try:
            self.what.unprotect(v["password"])
        except Exception:
            pass
        if self.what.isProtected():
            tell_user(self.ctx, self.frame, WRONG_WORD)
        else:
            free(self.ctrl)


# ---- Insert > Function

recent = ["SUM", "AVERAGE", "IF", "HYPERLINK", "COUNT", "MAX", "SIN", "SUMIF", "PMT", "STDEV"]
_about = {}


def functions(ctx):
    """name -> (what it does, [what each argument is])"""
    if not _about:
        d = ctx.ServiceManager.createInstanceWithContext("com.sun.star.sheet.FunctionDescriptions", ctx)
        for i in range(d.Count):
            f = {p.Name: p.Value for p in d.getByIndex(i)}
            _about[f["Name"]] = f["Description"], [a.Description for a in f["Arguments"] or ()]
    return _about


def table():
    """Excel's functions with their arguments: the list is the window's (/usr/lib/paneless/office-options/xlfuncs.py)"""
    if "paneless_xlfuncs" not in globals():
        import runpy
        globals()["paneless_xlfuncs"] = runpy.run_path("/usr/lib/paneless/office-options/xlfuncs.py")["ARGS"]
    return globals()["paneless_xlfuncs"]


def one_function(text):
    """("SUM", ["A1", "B2"]) for =SUM(A1,B2); None: something else"""
    m = re.match(r"=([A-Z][A-Z0-9.]*)\((.*)\)$", text, re.S)
    if not m:
        return None
    deep, quote = 0, ""
    for c in m[2]:
        if quote:
            quote = "" if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c in "({":
            deep += 1
        elif c in ")}":
            deep -= 1
            if deep < 0:
                return None
    return m[1], split(m[2]) if m[2].strip() else []


class PasteFunction(XBox):
    def values(self):
        self.look()
        f = functions(self.ctx)
        return {"values": {}, "recent": list(recent), "says": {n: f[n][0] for n in table() if n in f}}

    def done(self, v):
        self.next = lambda: palette(self.ctx, self.frame, v["name"], [])

    def closed(self):
        super().closed()                                       # done() says what comes next, after the window is gone
        if self.then is not None and self.next is not None:
            n, self.next = self.next, None
            n()

    @classmethod
    def open(cls, ctx, frame):
        s = settings(ctx, frame)
        if s.state(".uno:InsertMode") is not None:             # in the middle of a formula: LibreOffice's own puts it at the caret
            return False
        ctrl = frame.getController()
        doc = ctrl.getModel()
        if ctrl.ActiveSheet.isProtected():
            tell_user(ctx, frame, "The cell or chart you are trying to change is protected and therefore read-only.")
            return True
        sel = doc.CurrentSelection
        if not hasattr(sel, "RangeAddress"):
            return False
        c = sel.getCellByPosition(0, 0)
        if c.Type.value == "FORMULA":
            f = one_function("=" + excel_text(doc, c.getTokens(), c.CellAddress))
            if f is None or f[0] not in table() or c.getArrayFormula():
                return False
            return palette(ctx, frame, *f)
        return show(ctx, frame, "excel", cls)


def palette(ctx, frame, name, args):
    return show(ctx, frame, "excel", type("Palette", (Palette,), {"name": name, "args": args}))


class Palette(XBox):
    name, args = "SUM", []

    def values(self):
        self.look()
        says, about = functions(self.ctx).get(self.name, ("", []))
        if self.name in recent:
            recent.remove(self.name)
        recent.insert(0, self.name)
        del recent[10:]
        w = self.frame.ComponentWindow
        grid = max((k.getPosSize() for k in w.getWindows() if hasattr(k, "getWindows")), key=lambda r: r.Height * r.Width)
        under = self.frame.ContainerWindow.getPosSize().Height - w.getPosSize().Y - grid.Y
        return {"values": {}, "name": self.name, "args": self.args, "says": says, "about": about, "under": under}

    def asked(self, v):
        """what the arguments and the whole come to: worked out in an empty cell at the end of the row, which is cleared again"""
        args = v["args"]
        while args and not args[-1].strip():
            args.pop()
        most = size(self.doc)
        c = self.sh.getCellByPosition(most[0], self.cell.CellAddress.Row)
        if c.Type.value != "EMPTY":
            return {"values": [], "result": ""}

        def work():
            out = []
            for a in args:
                out.append(self.worth(c, a) if a.strip() else "")
            need = sum(1 for _n, free in table()[self.name] if not free)
            whole_ = self.worth(c, "%s(%s)" % (self.name, ",".join(args)), True) if len(args) >= need else ""
            self.put_away(c)
            return out, whole_
        out, whole_ = self.quiet(work)
        return {"values": out, "result": whole_}

    def worth(self, c, text, final=False):
        at = self.cell.CellAddress
        a = ref(self.doc, text, self.sheet)
        if a is not None and not final:
            if (a.StartColumn, a.StartRow) != (a.EndColumn, a.EndRow):
                r = cells(self.doc, self.used(a)).getDataArray()
                return "{" + ";".join(",".join('"%s"' % x if isinstance(x, str) and x else "%.15g" % x if x != "" else "0" for x in row[:8]) for row in r[:12]) + ("}" if len(r) <= 12 and len(r[0]) <= 8 else "")
        try:
            t = tokens(self.doc, text, at)
        except Exception:
            return "Invalid"
        if not t:
            return ""
        self.put_away(c, tokens(self.doc, text, c.CellAddress) if final or a is None else t)
        if c.getError():
            return "Invalid" if c.getError() in (508, 509, 510, 511, 512) else c.String
        if c.FormulaResultType2 == 2:
            return c.String if final else '"%s"' % c.String
        return c.String if final or logical(self.doc, c) or text.strip().upper() in ("TRUE", "FALSE") else "%.10g" % c.Value

    def check(self, v):
        text = "=%s(%s)" % (self.name, ",".join(v["args"]))
        ok = [0]

        def work():
            most = size(self.doc)
            c = self.sh.getCellByPosition(most[0], self.cell.CellAddress.Row)
            if c.Type.value == "EMPTY":
                self.put_away(c, tokens(self.doc, text, c.CellAddress))
                ok[0] = c.getError()
                self.put_away(c)
        self.quiet(work)
        return {"text": "The formula you typed contains an error."} if 501 <= ok[0] <= 512 else None

    def done(self, v):
        text = "=%s(%s)" % (self.name, ",".join(v["args"]))
        self.step("Paste Function", lambda: setattr(self.cell, "FormulaLocal", text))


# ---- Format > Conditional Formatting

ENTRY = {0: "EQUAL", 1: "LESS", 2: "GREATER", 3: "LESS_EQUAL", 4: "GREATER_EQUAL", 5: "NOT_EQUAL", 6: "BETWEEN", 7: "NOT_BETWEEN", 10: "FORMULA"}
SIDES = {"top": "TopBorder", "bottom": "BottomBorder", "left": "LeftBorder", "right": "RightBorder"}
DASH = {"solid": 0, "dots": 1, "dashes": 2, "dashdot": 16, "dashdotdot": 17}
HEAD = "Excel_CondFormat_"                                     # as LibreOffice names the styles of an .xls file


def style_read(st):
    from com.sun.star.beans.PropertyState import DIRECT_VALUE
    has = lambda n: st.getPropertyState(n) == DIRECT_VALUE
    f = {}
    if has("CharWeight") or has("CharPosture"):
        f["bold"], f["italic"] = st.CharWeight > 110, st.CharPosture.value != "NONE"
    if has("CharUnderline"):
        f["line"] = {0: 0, 2: 2}.get(st.CharUnderline, 1)
    if has("CharStrikeout"):
        f["strike"] = st.CharStrikeout != 0
    if has("CharColor") and st.CharColor >= 0:
        f["color"] = st.CharColor
    if has("CellBackColor") and st.CellBackColor >= 0:
        f["ground"] = st.CellBackColor
    b = {}
    for k, n in SIDES.items():
        if has(n):
            x = getattr(st, n)
            if x.OuterLineWidth or x.LineWidth:
                b[k] = [next((d for d, i in DASH.items() if i == x.LineStyle), "solid"), x.Color if x.Color > 0 else None]
            else:
                b[k] = None
    if b:
        f["border"] = b
    return f


def style_write(st, f):
    if f.get("bold") is not None:
        st.CharWeight = 150.0 if f["bold"] else 100.0
        st.CharPosture = uno.Enum("com.sun.star.awt.FontSlant", "ITALIC" if f.get("italic") else "NONE")
    if f.get("line") is not None:
        st.CharUnderline = f["line"]
    if f.get("strike"):
        st.CharStrikeout = 1
    if f.get("color") is not None:
        st.CharColor = f["color"]
    if f.get("ground") is not None:
        st.CellBackColor = f["ground"]
    for k, x in (f.get("border") or {}).items():
        b = uno.createUnoStruct("com.sun.star.table.BorderLine2")
        if x:
            b.OuterLineWidth = b.LineWidth = 26
            b.LineStyle, b.Color = DASH[x[0]], x[1] or 0
        setattr(st, SIDES[k], b)


class ConditionalFormatting(XBox):
    many = True

    def values(self):
        self.look()
        if self.sh.isProtected():
            raise ValueError("protected")
        self.styles = self.doc.StyleFamilies.getByName("CellStyles")
        c = self.cell.CellAddress
        got = []
        for f in self.sh.ConditionalFormats.getConditionalFormats():
            r = f.Range.RangeAddresses
            if any(a.StartColumn <= q.EndColumn and q.StartColumn <= a.EndColumn and a.StartRow <= q.EndRow and q.StartRow <= a.EndRow for a in r for q in self.ranges):
                got.append((f, r))
        cond = []
        if len(got) == 1 and any(a.StartColumn <= c.Column <= a.EndColumn and a.StartRow <= c.Row <= a.EndRow for a in got[0][1]):
            f, r = got[0]
            base = CellAddress(self.sheet, min(a.StartColumn for a in r), min(a.StartRow for a in r))
            if f.Count > 3:
                raise ValueError("more than Excel's three")
            for i in range(f.Count):
                e = f.getByIndex(i)
                if e.getType() != 0 or e.Operator not in ENTRY:
                    raise ValueError("not one of Excel's conditions")
                op = ENTRY[e.Operator]
                text = [self.show_(e.Formula1, base), self.show_(e.Formula2, base) if op in ("BETWEEN", "NOT_BETWEEN") else ""]
                if op == "FORMULA":
                    text[0] = "=" + text[0].lstrip("=")
                cond.append({"kind": "formula" if op == "FORMULA" else "cell", "op": "BETWEEN" if op == "FORMULA" else op, "a": text[0], "b": text[1],
                             "format": style_read(self.styles.getByName(e.StyleName)) if self.styles.hasByName(e.StyleName) else {}})
        self.was, self.touched = cond, [f for f, _r in got]
        return {"values": {}, "conditions": cond}

    def show_(self, text, base):
        """constants as they are, everything else as a formula; it is told from the active cell's place"""
        if not text:
            return ""
        p = _parser(self.doc, True, 0)
        t = excel_text(self.doc, p.parseFormula(text.lstrip("="), base), self.cell.CellAddress)
        try:
            float(t)
            return t
        except ValueError:
            return "=" + t

    def formula(self, text, must=False):
        t = text.strip()
        if not t.startswith("="):
            n = value_of(self, t)
            t = repr(n) if n is not None else t if t[:1] == '"' and t[-1:] == '"' else '"%s"' % t.replace('"', '""')
            t = t[:-2] if t.endswith(".0") else t
        return api(self.doc, t, self.cell.CellAddress)

    def check(self, v):
        for i, c in enumerate(v["conditions"]):
            for k in ("a", "b"):
                if c[k].strip().startswith("=") and bad_formula(self, c[k]):
                    return {"key": "%s%d" % (k, i), "text": "The formula you typed contains an error."}
        return None

    def style(self, f):
        """an own style for every format, the same one for the same format"""
        for n in self.styles.ElementNames:
            if n.startswith(HEAD) and style_read(self.styles.getByName(n)) == f:
                return n
        i = 1
        while HEAD + "%d_1_1" % i in self.styles.ElementNames:
            i += 1
        st = self.doc.createInstance("com.sun.star.style.CellStyle")
        self.styles.insertByName(HEAD + "%d_1_1" % i, st)
        style_write(self.styles.getByName(HEAD + "%d_1_1" % i), f)
        return HEAD + "%d_1_1" % i

    def done(self, v):
        if v["conditions"] == self.was:
            return
        sel = self.sel

        def work():
            e = sel.ConditionalFormat
            e.clear()
            for c in v["conditions"]:
                op = "FORMULA" if c["kind"] == "formula" else c["op"]
                e.addNew(props(Operator=uno.Enum("com.sun.star.sheet.ConditionOperator", op), Formula1=self.formula(c["a"]), Formula2=self.formula(c["b"]) if op in ("BETWEEN", "NOT_BETWEEN") else "",
                               StyleName=self.style(c["format"]), SourcePosition=self.cell.CellAddress))
            sel.ConditionalFormat = e
        if v["conditions"]:
            self.step("Conditional Formatting", work)
        else:                                                  # LibreOffice does not record that a format goes away
            parts = [(cells_of(self.doc, f.Range.RangeAddresses), entries(f, f.Range)) for f in self.touched]

            def back():
                for r, have in parts:
                    e = r.ConditionalFormat
                    e.clear()
                    for x in have:
                        e.addNew(x)
                    r.ConditionalFormat = e
            work()
            self.doc.UndoManager.addUndoAction(Step("Conditional Formatting", back, work))


def entries(f, r):
    """the conditions of a format, as addNew() takes them"""
    a = r.RangeAddresses
    at = CellAddress(a[0].Sheet, min(q.StartColumn for q in a), min(q.StartRow for q in a))
    out = []
    for i in range(f.Count):
        e = f.getByIndex(i)
        if e.getType() == 0:
            out.append(props(Operator=uno.Enum("com.sun.star.sheet.ConditionOperator", ENTRY[e.Operator]), Formula1=e.Formula1, Formula2=e.Formula2, StyleName=e.StyleName, SourcePosition=at))
    return out


def cells_of(doc, addresses):
    x = doc.createInstance("com.sun.star.sheet.SheetCellRanges")
    x.addRangeAddresses(tuple(addresses), False)
    return x


def bad_formula(box, text):
    ok = [0]

    def work():
        most = size(box.doc)
        c = box.sh.getCellByPosition(most[0], box.cell.CellAddress.Row)
        if c.Type.value == "EMPTY":
            box.put_away(c, tokens(box.doc, text, c.CellAddress))
            ok[0] = c.getError()
            box.put_away(c)
    box.quiet(work)
    return 501 <= ok[0] <= 512


# ---- Data > Validation

def rule_of(x):
    d = x.Validation
    return (d.Type.value, d.getOperator().value, d.getFormula1(), d.getFormula2(), d.IgnoreBlankCells, d.ShowList, d.ShowInputMessage, d.InputTitle, d.InputMessage, d.ShowErrorMessage, d.ErrorTitle, d.ErrorMessage,
            d.ErrorAlertStyle.value)


def rule_parts(doc, x):
    """[(address, rule)] of a range or of several"""
    out = []
    for r in ([x] if hasattr(x, "RangeAddress") else [cells(doc, a) for a in x.RangeAddresses]):
        e = r.getCellFormatRanges().createEnumeration()
        while e.hasMoreElements():
            p = e.nextElement()
            out.append((p.RangeAddress, rule_of(p)))
    return out


NO_RULE = lambda r: r[0] == "ANY" and not r[7] and not r[8]


class Validation(XBox):
    many = True
    erase = False

    @classmethod
    def open(cls, ctx, frame):
        doc = frame.getController().getModel()
        sel = doc.CurrentSelection
        if not hasattr(sel, "getCellFormatRanges") and not hasattr(sel, "RangeAddresses") or frame.getController().ActiveSheet.isProtected():
            return False
        kinds = {r for _a, r in rule_parts(doc, sel)}
        real = {r for r in kinds if not NO_RULE(r)}
        if len(real) > 1:
            tell_user(ctx, frame, "The selection contains more than one type of validation.\nErase current settings and continue?", buttons=("OK", "Cancel"),
                      after=lambda b: show(ctx, frame, "excel", type("Validation", (cls,), {"erase": True})) if b == 0 else None)
            return True
        if real and len(kinds) > 1:
            def go(b):
                if b == 0:
                    show(ctx, frame, "excel", type("Validation", (cls,), {"use": real.pop()}))
                elif b == 1:
                    show(ctx, frame, "excel", type("Validation", (cls,), {"erase": True}))
            tell_user(ctx, frame, "The selection contains some cells without Data Validation settings. Do you want to extend Data Validation to these cells?", buttons=("&Yes", "&No", "Cancel"), after=go)
            return True
        return show(ctx, frame, "excel", cls)

    use = None

    def values(self):
        self.look()
        self.rule = r = self.use or rule_of(self.cell)
        if self.erase:
            r = ("ANY", "BETWEEN", "", "", True, 1, True, "", "", True, "", "", "STOP")
        base = self.cell.CellAddress
        a, b = r[2], r[3]
        kind = r[0]
        if kind not in ("ANY", "WHOLE", "DECIMAL", "LIST", "DATE", "TIME", "TEXT_LEN", "CUSTOM"):
            raise ValueError("not one of Excel's kinds")
        if kind == "LIST" and a.startswith('"'):
            parts = split(a)
            a = ",".join(x.strip().strip('"') for x in parts) if len(parts) > 1 else a.strip('"').replace("\n", ",")
        else:
            a, b = self.text(kind, a, base), self.text(kind, b, base)
        others = not NO_RULE(r) and any(q == r and not any(same(x, s) for s in self.ranges) for x, q in rule_parts(self.doc, self.everything()))
        return {"values": {"type": kind, "op": r[1] if r[1] not in ("NONE", "FORMULA") else "BETWEEN", "blank": r[4], "list": r[5] != 0, "a": a if kind != "ANY" else "", "b": b if kind != "ANY" else "", "same": False,
                           "show": r[6] or kind == "ANY" and not r[8], "ititle": r[7], "imessage": r[8], "alert": r[9] or kind == "ANY" and not r[11], "style": r[12] if r[12] != "MACRO" else "STOP", "etitle": r[10], "emessage": r[11]},
                "others": others}

    def everything(self):
        u = self.sh.createCursor()
        u.gotoStartOfUsedArea(False)
        u.gotoEndOfUsedArea(True)
        e = u.RangeAddress
        return self.sh.getCellRangeByPosition(0, 0, max(e.EndColumn, self.at.EndColumn), max(e.EndRow, min(self.at.EndRow, 4000)))

    def text(self, kind, t, base):
        """a limit as Excel shows it: dates and times written out, formulas with ="""
        if not t:
            return ""
        t = from_api(self.doc, t, base)
        try:
            n = float(t)
        except ValueError:
            return "=" + t
        if kind in ("DATE", "TIME"):
            f = self.s.new("com.sun.star.util.NumberFormatter")
            f.attachNumberFormatsSupplier(self.doc)
            return f.convertNumberToString(self.doc.NumberFormats.getStandardFormat(2 if kind == "DATE" else 4, self.doc.CharLocale), n)
        return t

    def limit(self, kind, t):
        """the same way back; None: neither a number nor a formula"""
        t = t.strip()
        if t.startswith("="):
            return None if bad_formula(self, t) else api(self.doc, t, self.cell.CellAddress)
        if kind == "CUSTOM":
            return None if bad_formula(self, "=" + t) else api(self.doc, t, self.cell.CellAddress)
        n = value_of(self, t)
        return None if n is None else ("%.15g" % n)

    def check(self, v):
        t = v["type"]
        self.a = self.b = ""
        if t == "ANY":
            return None
        if t == "LIST":
            s = v["a"].strip()
            if s.startswith("="):
                a = ref(self.doc, s, self.sheet)
                if a is not None and a.StartColumn != a.EndColumn and a.StartRow != a.EndRow:
                    return {"key": "a", "text": "The list source must be a delimited list, or a reference to single row or column."}
                if bad_formula(self, s):
                    return {"key": "a", "text": "The formula you typed contains an error."}
                self.a = api(self.doc, s, self.cell.CellAddress)
            else:
                self.a = ";".join('"%s"' % x.strip().replace('"', '""') for x in s.split(","))
            return None
        for k in ("a", "b") if v["op"] in ("BETWEEN", "NOT_BETWEEN") and t != "CUSTOM" else ("a",):
            x = self.limit(t, v[k])
            if x is None:
                return {"key": k, "text": "The formula you typed contains an error." if v[k].strip().startswith("=") or t == "CUSTOM" else
                        "You must enter a number, date, time, or formula."}
            setattr(self, k, x)
        if self.b:
            try:
                if float(self.a) > float(self.b):
                    return {"key": "b", "text": "The Maximum must be greater than or equal to the Minimum."}
            except ValueError:
                pass
        return None

    def done(self, v):
        E = lambda t, n: uno.Enum("com.sun.star.sheet." + t, n)

        def put(x):
            d = x.Validation
            d.Type = E("ValidationType", v["type"])
            d.setOperator(E("ConditionOperator", v["op"] if v["type"] not in ("ANY", "LIST", "CUSTOM") else "EQUAL" if v["type"] == "LIST" else "NONE" if v["type"] == "ANY" else "FORMULA"))
            d.setSourcePosition(self.cell.CellAddress)
            d.setFormula1(self.a); d.setFormula2(self.b)
            d.IgnoreBlankCells, d.ShowList = v["blank"], 1 if v["list"] else 0
            d.ShowInputMessage, d.InputTitle, d.InputMessage = v["show"], v["ititle"], v["imessage"]
            d.ShowErrorMessage, d.ErrorTitle, d.ErrorMessage, d.ErrorAlertStyle = v["alert"], v["etitle"], v["emessage"], E("ValidationAlertStyle", v["style"])
            x.Validation = d

        def work():
            if v["same"]:
                for a, r in rule_parts(self.doc, self.everything()):
                    if r == self.rule:
                        put(cells(self.doc, a))
            for a in self.ranges:
                put(cells(self.doc, a))
        self.step("Data Validation", work)


# ---- Data > Text to Columns

def fields_of(t, marks, quote, one):
    """a line into its fields (the same rules as split() in xlboxes.py)"""
    out, now, i, inside = [], "", 0, False
    while i < len(t):
        c = t[i]
        if inside:
            if c == quote and t[i + 1:i + 2] == quote:
                now += c
                i += 1
            elif c == quote:
                inside = False
            else:
                now += c
        elif quote and c == quote and not now:
            inside = True
        elif c in marks:
            out.append(now)
            now = ""
            while one and t[i + 1:i + 2] and t[i + 1] in marks:
                i += 1
        else:
            now += c
        i += 1
    return out + [now]


last_text = {"tab": True, "semicolon": False, "comma": False, "space": False, "other": False, "char": "", "one": False, "quote": '"', "point": ".", "comma_": ","}


class TextToColumns(XBox):
    def values(self):
        a = self.look()
        if a.StartColumn != a.EndColumn:
            self.many_columns = True
            raise ValueError("more than one column")
        if self.sh.isProtected():
            raise ValueError("protected")
        self.a = a = self.used(a)
        self.rows = [r[0] if isinstance(r[0], str) else self.sh.getCellByPosition(a.StartColumn, a.StartRow + i).String for i, r in enumerate(cells(self.doc, a).getDataArray())]
        if not any(self.rows):
            raise NoData()
        see = self.rows[:500]
        full = [t for t in see if t]
        counts = {c: [t.count(c) for t in full] for c in "\t;,"}
        cut = any(min(n) and max(n) == min(n) for n in counts.values()) or any(sum(1 for x in n if x) > len(n) / 2 for n in counts.values())
        breaks = self.breaks(full)
        guess = "delimited" if cut or not breaks else "fixed"
        v = dict(last_text)
        return {"values": dict(v, kind=guess, format="GENERAL", date="MDY", to=shown(self.doc, CellRangeAddress(a.Sheet, a.StartColumn, a.StartRow, a.StartColumn, a.StartRow), self.sheet)), "lines": see, "guess": guess, "breaks": breaks}

    @staticmethod
    def breaks(lines_):
        """where every line has a space and the next column of letters begins"""
        w = max(map(len, lines_), default=0)
        blank = [all(t[i:i + 1] in ("", " ") for t in lines_) for i in range(w)]
        return [i for i in range(1, w) if blank[i - 1] and not blank[i] and not all(blank[:i])]

    @classmethod
    def open(cls, ctx, frame):
        sel = frame.getController().getModel().CurrentSelection
        if not hasattr(sel, "RangeAddress") or sel.RangeAddress.StartColumn != sel.RangeAddress.EndColumn:
            tell_user(ctx, frame, "Microsoft Excel can convert only one column at a time. The range can be many rows tall but no more than one column wide. Try again by selecting cells in one column only.")
            return True
        a = sel.RangeAddress
        if not sel.queryContentCells(CONTENT).RangeAddresses:
            tell_user(ctx, frame, "No data was selected to parse.")
            return True
        return show(ctx, frame, "excel", cls)

    def check(self, v):
        self.to = ref(self.doc, v["to"], self.sheet) if v["to"].strip() else self.a
        if self.to is None:
            return {"key": "to", "text": BAD}
        if self.to.Sheet != self.sheet:
            return {"key": "to", "text": "The destination reference is not valid."}
        return None

    def done(self, v):
        for k in last_text:
            last_text[k] = v[k]
        if v["kind"] == "fixed":
            b = [0] + v["breaks"]
            got = [[t[x:y].strip() for x, y in zip(b, b[1:] + [None])] for t in self.rows]
        else:
            marks = [c for k, c in (("tab", "\t"), ("semicolon", ";"), ("comma", ","), ("space", " ")) if v[k]] + ([v["char"]] if v["other"] and v["char"] else [])
            got = [fields_of(t, marks, v["quote"], v["one"]) for t in self.rows]
        n = max(map(len, got))
        kinds = (v["formats"] + ["GENERAL"] * n)[:n]
        keep = [j for j in range(n) if kinds[j] != "SKIP"]
        x0, y0 = self.to.StartColumn, self.to.StartRow
        if not keep:
            return
        out = cells(self.doc, CellRangeAddress(self.sheet, x0, y0, min(size(self.doc)[0], x0 + len(keep) - 1), y0 + len(got) - 1))
        src = self.a

        def work():
            for k, j in enumerate(keep):
                for i, r in enumerate(got):
                    self.enter(self.sh.getCellByPosition(x0 + k, y0 + i), r[j] if j < len(r) else "", kinds[j], v)
            self.select(out.RangeAddress)
        full = [a for a in out.queryContentCells(CONTENT).RangeAddresses if not (a.StartColumn == a.EndColumn == src.StartColumn and a.StartRow >= src.StartRow and a.EndRow <= src.EndRow)]
        if full:
            self.next2 = lambda: tell_user(self.ctx, self.frame, "Do you want to replace the contents of the destination cells?", "warning", ("OK", "Cancel"), 0, lambda b: self.step("Text to Columns", work) if b == 0 else None)
            self.next2()
        else:
            self.step("Text to Columns", work)

    def enter(self, c, t, kind, v):
        if kind == "TEXT":
            c.NumberFormat = self.doc.NumberFormats.getStandardFormat(256, self.doc.CharLocale)
            c.String = t
            return
        if kind != "GENERAL":
            d = date_of(t, kind)
            if d is not None:
                c.NumberFormat = self.doc.NumberFormats.getStandardFormat(2, self.doc.CharLocale)
                c.Value = d
            else:
                c.String = t
            return
        s = t.strip()
        m = s.replace(v["comma_"], "").replace(v["point"], ".")
        if re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?", m) and re.fullmatch(r"[-+]?[\d%s%s]*([eE][-+]?\d+)?" % (re.escape(v["point"]), re.escape(v["comma_"])), s):
            c.Value = float(m)
        elif re.search(r"\d", s) and not s.startswith("="):
            c.FormulaLocal = s                                 # dates, times, per cent: as if typed
        else:
            c.String = t


class NoData(Exception):
    pass


def date_of(t, order):
    """a date written in this order -> its number"""
    import datetime
    m = re.fullmatch(r"\s*(\d+|[A-Za-z]+)[-/. ,]+(\d+|[A-Za-z]+)[-/. ,]+(\d+)\s*", t)
    p = list(m.groups()) if m else None
    if p is None:
        d = re.fullmatch(r"\s*(\d{6}|\d{8})\s*", t)
        if not d:
            return None
        s, p = d[1], []
        for k in order:
            n = 4 if k == "Y" and len(s) + sum(map(len, p)) == 8 else 2
            p.append(s[:n])
            s = s[n:]
    q = dict(zip(order, p))
    months = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    try:
        month = months.index(q["M"][:3].lower()) + 1 if q["M"].isalpha() else int(q["M"])
        y = int(q["Y"])
        y += (2000 if y < 30 else 1900) if y < 100 else 0
        return float((datetime.date(y, month, int(q["D"])) - datetime.date(1899, 12, 30)).days)
    except (ValueError, KeyError):
        return None


# ---- at once

def empty_cell(ctx, frame):
    """Backspace: the active cell is emptied and waits for something new"""
    s = settings(ctx, frame)
    if s.state(".uno:InsertMode") is not None:
        return False
    s.run(".uno:EnterString", StringName="", DontCommit=True)
    return True


def chart_wizard(ctx, frame):
    from paneless_xlchart import ChartWizard
    return show(ctx, frame, "excel", ChartWizard)


def settings(ctx, frame):
    from paneless_options import Settings
    return Settings(ctx, frame, "excel")


def in_step(doc, title, work):
    doc.UndoManager.enterUndoContext(title)
    try:
        return work()
    finally:
        doc.UndoManager.leaveUndoContext()


def clear_all(ctx, frame):
    """Edit > Clear > All"""
    doc = frame.getController().getModel()
    sel = doc.CurrentSelection
    if not hasattr(sel, "clearContents"):
        return False
    if any(doc.Sheets.getByIndex(a.Sheet).isProtected() for a in (sel.RangeAddresses if hasattr(sel, "RangeAddresses") else [sel.RangeAddress])):
        return False
    in_step(doc, "Clear", lambda: sel.clearContents(CONTENT | NOTES | FORMATS))
    return True


def new_sheets(ctx, frame):
    """Insert > Worksheet: as many as are chosen, before the active one, with Excel's columns"""
    ctrl = frame.getController()
    doc = ctrl.getModel()
    if doc.isProtected():
        return False
    at = ctrl.ActiveSheet.RangeAddress.Sheet
    n, names = 1, []
    count = len(ctrl_tabs(ctrl)) or 1
    while len(names) < count:
        if "sheet%d" % n not in [x.lower() for x in doc.Sheets.ElementNames]:
            names.append("Sheet%d" % n)
        n += 1

    def work():
        for t in names:
            doc.Sheets.insertNewByName(t, at)
            doc.Sheets.getByName(t).Columns.Width = WIDTH
    in_step(doc, "Insert Worksheet", work)
    ctrl.setActiveSheet(doc.Sheets.getByName(names[-1]))
    return True


def ctrl_tabs(ctrl):
    """the sheets chosen together"""
    sel = ctrl.getSelection()
    return {a.Sheet for a in sel.RangeAddresses} if hasattr(sel, "RangeAddresses") else ()


# ---- LibreOffice's commands

ASIS = {"KeyModifier", "Referer", "SynchronMode", "PanelessKey"}
TAKEN = {".uno:PasteSpecial": PasteSpecial, "slot:5311": PasteSpecial, ".uno:InsertCell": InsertCells, ".uno:DeleteCell": DeleteCells, ".uno:FocusCellAddress": GoTo, ".uno:SearchDialog": Find, "slot:5961": Replace,
         ".uno:FillSeries": Series, ".uno:Move": MoveCopy, ".uno:DefineName": DefineName, ".uno:CreateNames": CreateNames, ".uno:InsertName": PasteName, ".uno:ApplyNames": ApplyNames,
         ".uno:DefineLabelRange": LabelRanges, ".uno:DataSubTotals": Subtotal, ".uno:DataFilterSpecialFilter": AdvancedFilter, ".uno:GoalSeekDialog": GoalSeek, ".uno:DataConsolidate": Consolidate,
         ".uno:Protect": ProtectSheet, ".uno:ToolProtectionDocument": ProtectBook, ".uno:FunctionDialog": PasteFunction, ".uno:ConditionalFormatDialog": ConditionalFormatting, ".uno:ConditionalFormatManagerDialog": ConditionalFormatting, ".uno:Validation": Validation,
         ".uno:TextToColumns": TextToColumns, ".uno:Delete": clear_all, ".uno:Insert": new_sheets, ".uno:Add": new_sheets, ".uno:DataSelect": pick, ".uno:DataFilterAutoFilter": auto_filter, ".uno:Delete?PanelessBack:bool=true": empty_cell, ".uno:InsertObjectChart": chart_wizard}
KEY = "?PanelessKey:bool=true"


class _Can(unohelper.Base, XStatusListener):
    on = True

    def statusChanged(self, ev):
        self.on = ev.IsEnabled

    def disposing(self, ev):
        pass


class Own(unohelper.Base, XDispatch):
    """a command of LibreOffice whose box is Excel's; with values (toolbars, macros) it stays LibreOffice's"""
    def __init__(self, ctx, frame, what, real, name):
        self.ctx, self.frame, self.what, self.real, self.name = ctx, frame, what, real, name

    def dispatch(self, url, args):
        def go():
            try:
                self.open(url, args)
            except Exception as e:
                log("excel", self.name, type(e).__name__, e)
        first_thread(self.ctx, go)

    def open(self, url, args):
        if not [a for a in args if a.Name not in ASIS]:
            if self.real is not None and not getattr(self.what, "free", False):
                can = _Can()
                self.real.addStatusListener(can, url)
                self.real.removeStatusListener(can, url)
                if not can.on:
                    return
            try:
                if _open:
                    _open[0].tell({"show": True})
                    return
                if (self.what if not isinstance(self.what, type) else getattr(self.what, "open", None) or (lambda c, f: show(c, f, "excel", self.what)))(self.ctx, self.frame):
                    return
            except Exception as e:
                log("excel", self.name, type(e).__name__, e)
        if self.real is not None:
            self.real.dispatch(url, args)

    def addStatusListener(self, listener, url):
        """an error that came back to LibreOffice from here would end the whole program: the window may just be closing"""
        try:
            label_ = LABELS.get(self.name)
            if label_ is not None:
                listener.statusChanged(self.event(url, label_[bool(label_[2](self.frame.getController()))]))
            elif self.real is not None:
                self.real.addStatusListener(listener, url)
            else:
                listener.statusChanged(self.event(url, None))
        except Exception as e:
            log("excel", self.name, type(e).__name__, e)

    def event(self, url, state):
        ev = uno.createUnoStruct("com.sun.star.frame.FeatureStateEvent")
        ev.Source, ev.FeatureURL, ev.IsEnabled, ev.Requery, ev.State = self, url, True, False, state
        return ev

    def removeStatusListener(self, listener, url):
        try:
            if self.real is not None and self.name not in LABELS:
                self.real.removeStatusListener(listener, url)
        except Exception as e:
            log("excel", self.name, type(e).__name__, e)


LABELS = {".uno:Protect": ("~Protect Sheet...", "Un~protect Sheet...", lambda c: c.ActiveSheet.isProtected()),
          ".uno:ToolProtectionDocument": ("Protect ~Workbook...", "Unprotect ~Workbook...", lambda c: c.getModel().isProtected())}


class Instead(unohelper.Base, XDispatchProviderInterceptor, XInterceptorInfo):
    def __init__(self, ctx, frame):
        self.ctx, self.frame, self.slave, self.master = ctx, frame, None, None

    def getInterceptedURLs(self):
        return tuple(TAKEN) + tuple(k + KEY for k in TAKEN)

    def queryDispatch(self, url, target, flags):
        real = self.slave.queryDispatch(url, target, flags) if self.slave is not None else None
        name = url.Complete[:-len(KEY)] if url.Complete.endswith(KEY) else url.Complete
        what = TAKEN.get(name)
        if what is None or real is None and name != ".uno:ApplyNames":
            return real
        try:
            m = self.frame.getController().getModel()
            if m is None or not m.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
                return real
        except Exception:
            return real
        return Own(self.ctx, self.frame, what, real, name)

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


def watch(ctx, frame):
    """once for every window of a workbook"""
    if any(f == frame for f, _ in _frames):
        return
    i = Instead(ctx, frame)
    frame.registerDispatchProviderInterceptor(i)
    try:
        frame.getController().addEnhancedMouseClickHandler(Clicks(ctx, frame))
    except Exception as e:
        log("clicks", type(e).__name__, e)
    try:
        from paneless_xlformat import catch
        catch(ctx, frame)
    except Exception as e:
        log("chart clicks", type(e).__name__, e)
    _frames.append((frame, i))
    del _frames[:-200]
