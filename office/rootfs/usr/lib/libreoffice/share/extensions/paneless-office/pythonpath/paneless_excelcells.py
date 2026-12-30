# The work behind Excel 2000's Format Cells, Page Setup, Style, AutoFormat, Row Height, Column Width and Standard Width
# (/usr/lib/paneless/office-options/excelcells.py and excelpage.py), done with LibreOffice's own functions.
# One OK is one line in the Undo list.  LibreOffice records no change of a cell style or a page style, so these get a line of ours (Step).
import os
import re
import subprocess

import uno
import unohelper
from com.sun.star.awt.FontSlant import ITALIC, NONE as UPRIGHT
from com.sun.star.table.CellOrientation import STACKED, STANDARD as ALONG
from com.sun.star.view import XSelectionChangeListener

from paneless_boxes import Box, Step, props
from paneless_options import log

MM = 2540.0
INDENT = 353                                    # one step of Excel's indent, 10 points
GROUPS = {                                      # the six ticks of the box Style
    "number": ("NumberFormat",),
    "align": ("HoriJustify", "HoriJustifyMethod", "ParaIndent", "VertJustify", "VertJustifyMethod", "IsTextWrapped", "ShrinkToFit", "RotateAngle", "Orientation"),
    "font": ("CharFontName", "CharHeight", "CharWeight", "CharPosture", "CharUnderline", "CharStrikeout", "CharColor"),
    "border": ("TopBorder2", "BottomBorder2", "LeftBorder2", "RightBorder2", "DiagonalTLBR2", "DiagonalBLTR2"),
    "pattern": ("CellBackColor",),
    "protect": ("CellProtection",)}
LINES = {"hair": (0, 2), "thin": (0, 26), "medium": (0, 62), "thick": (0, 88), "dotted": (1, 26), "dashed": (14, 26), "m-dashed": (2, 62), "dashdot": (16, 26), "m-dashdot": (16, 62),
         "dashdotdot": (17, 26), "m-dashdotdot": (17, 62), "double": (15, 88)}
removed = {}                                    # codes that Delete took out of the list, by document
tabs = {}                                       # the page that was in front the last time


def en():
    loc = uno.createUnoStruct("com.sun.star.lang.Locale")
    loc.Language, loc.Country = "en", "US"
    return loc


# ---- number formats: LibreOffice's code <-> Excel's

def excel_code(doc, key):
    nf = doc.NumberFormats
    try:
        f = nf.getByKey(nf.getFormatForLocale(key, en()) if key < 10000 else key)
    except Exception:
        f = nf.getByKey(key)
    s, kind = f.FormatString, f.Type
    if s in ("General", "Standard"):
        return "General"
    out = []
    for p in re.split(r'("[^"]*"|\\.|\[[^\]]*\])', s):
        if p[:1] == "[":
            p = {"[RED]": "[Red]", "[BLACK]": "[Black]", "[BLUE]": "[Blue]", "[GREEN]": "[Green]", "[CYAN]": "[Cyan]", "[MAGENTA]": "[Magenta]", "[YELLOW]": "[Yellow]",
                 "[WHITE]": "[White]", "[$$-409]": "$", "[$-409]": "", "[HH]": "[hh]", "[H]": "[h]", "[MM]": "[mm]", "[SS]": "[ss]"}.get(p.upper(), p)
        elif p[:1] not in ('"', "\\") and kind & 6:              # a date or a time: Excel writes small letters
            p = re.sub(r"AM/PM|A/P|[MDYHSN]+", lambda m: m.group() if "/" in m.group() else m.group().lower(), p)
        out.append(p)
    return "".join(out)


def key_of(doc, code):
    nf, loc = doc.NumberFormats, en()
    if code == "General":
        return nf.getStandardIndex(loc)
    k = nf.queryKey(code, loc, False)
    return k if k >= 0 else nf.addNew(code, loc)


def own_codes(doc):
    """the formats that were made in this workbook"""
    nf, out = doc.NumberFormats, []
    for k in nf.queryKeys(0, en(), False):
        try:
            if nf.getByKey(k).UserDefined:
                c = excel_code(doc, k)
                if c not in out and c not in removed.get(doc.RuntimeUID, ()):
                    out.append(c)
        except Exception:
            pass
    return out


# ---- borders

def line(v):
    b = uno.createUnoStruct("com.sun.star.table.BorderLine2")
    if v:
        b.LineStyle, w = LINES[v[0]]
        b.LineWidth, b.Color = w, v[1]
        if v[0] == "double":
            b.OuterLineWidth = b.InnerLineWidth = 18
            b.LineDistance = 52
        else:
            b.OuterLineWidth = w
    return b


def kind_of(b):
    """[name of Excel's line, colour], or [] for none"""
    w = max(b.LineWidth, b.OuterLineWidth)
    if not w:
        return []
    s = b.LineStyle
    if b.InnerLineWidth or s in (3, 4, 5, 6, 7, 8, 9, 10, 15):
        n = "double"
    elif s in (1, 14, 2, 16, 17):
        big = w >= 45
        n = {1: "m-dashdot" if big else "dotted", 14: "m-dashed" if big else "dashed", 2: "m-dashed" if big else "dashed", 16: "m-dashdot" if big else "dashdot",
             17: "m-dashdotdot" if big else "dashdotdot"}[s]
    else:
        n = "hair" if w < 15 else "thin" if w < 45 else "medium" if w < 75 else "thick"
    return [n, b.Color if b.Color >= 0 else 0]


def merged_all(values):
    first, any_ = None, False
    for v in values:
        if not any_:
            first, any_ = v, True
        elif v != first:
            return None
    return first if any_ else []


def sides_of(rs):
    """the lines around and inside the chosen cells; None = not the same everywhere"""
    seen = {k: [] for k in "ltrbhvud"}
    for r in rs:
        a, sh = r.RangeAddress, r.Spreadsheet
        cols, rows = a.EndColumn - a.StartColumn + 1, a.EndRow - a.StartRow + 1
        seen["d"].append(None if r.getPropertyState("DiagonalTLBR2").value == "AMBIGUOUS_VALUE" else kind_of(r.DiagonalTLBR2))
        seen["u"].append(None if r.getPropertyState("DiagonalBLTR2").value == "AMBIGUOUS_VALUE" else kind_of(r.DiagonalBLTR2))
        if cols * rows <= 600:
            cell = {}

            def look(c, w, name):
                if c < 0 or w < 0 or c >= sh.Columns.Count or w >= sh.Rows.Count:
                    return []
                if (c, w) not in cell:
                    x = sh.getCellByPosition(c, w)
                    cell[c, w] = {n: kind_of(getattr(x, n + "Border2")) for n in ("Left", "Top", "Right", "Bottom")}
                return cell[c, w][name]
            for y in range(a.StartRow, a.EndRow + 1):
                seen["l"].append(look(a.StartColumn, y, "Left") or look(a.StartColumn - 1, y, "Right"))
                seen["r"].append(look(a.EndColumn, y, "Right") or look(a.EndColumn + 1, y, "Left"))
                for x in range(a.StartColumn, a.EndColumn):
                    seen["v"].append(look(x, y, "Right") or look(x + 1, y, "Left"))
            for x in range(a.StartColumn, a.EndColumn + 1):
                seen["t"].append(look(x, a.StartRow, "Top") or look(x, a.StartRow - 1, "Bottom"))
                seen["b"].append(look(x, a.EndRow, "Bottom") or look(x, a.EndRow + 1, "Top"))
                for y in range(a.StartRow, a.EndRow):
                    seen["h"].append(look(x, y, "Bottom") or look(x, y + 1, "Top"))
        else:
            t = r.TableBorder2
            for k, n in (("l", "Left"), ("t", "Top"), ("r", "Right"), ("b", "Bottom"), ("h", "Horizontal"), ("v", "Vertical")):
                seen[k].append(kind_of(getattr(t, n + "Line")) if getattr(t, "Is%sLineValid" % n) else None)
    return {k: None if None in v else merged_all(v) for k, v in seen.items()}


def put_sides(rs, sides):
    for r in rs:
        a, sh = r.RangeAddress, r.Spreadsheet
        t = uno.createUnoStruct("com.sun.star.table.TableBorder2")
        for k, n in (("l", "Left"), ("t", "Top"), ("r", "Right"), ("b", "Bottom"), ("h", "Horizontal"), ("v", "Vertical")):
            if k in sides:
                setattr(t, n + "Line", line(sides[k])); setattr(t, "Is%sLineValid" % n, True)
        if any(k in sides for k in "ltrbhv"):
            r.TableBorder2 = t
        for k, n, area in (("l", "RightBorder2", (a.StartColumn - 1, a.StartRow, a.StartColumn - 1, a.EndRow)), ("r", "LeftBorder2", (a.EndColumn + 1, a.StartRow, a.EndColumn + 1, a.EndRow)),
                           ("t", "BottomBorder2", (a.StartColumn, a.StartRow - 1, a.EndColumn, a.StartRow - 1)), ("b", "TopBorder2", (a.StartColumn, a.EndRow + 1, a.EndColumn, a.EndRow + 1))):
            # two cells share the line between them: what the neighbour had there goes
            if k in sides and area[0] >= 0 and area[1] >= 0 and area[2] < sh.Columns.Count and area[3] < sh.Rows.Count:
                nb = sh.getCellRangeByPosition(*area)
                if nb.getPropertyState(n).value == "AMBIGUOUS_VALUE" or kind_of(getattr(nb, n)):
                    setattr(nb, n, line(()))
        if "d" in sides:
            r.DiagonalTLBR2 = line(sides["d"])
        if "u" in sides:
            r.DiagonalBLTR2 = line(sides["u"])


# ---- cells: read and write.  "o" is a range, several ranges, or a cell style

def ranges_of(sel):
    if hasattr(sel, "RangeAddress"):
        return [sel]
    if sel is not None and sel.supportsService("com.sun.star.sheet.SheetCellRanges"):
        return [sel.getByIndex(i) for i in range(sel.Count)]
    raise ValueError("no cells")


def look_at(doc, o, rs=None):
    """what Format Cells shows for these cells, and the names of what differs among them"""
    mixed = []

    def get(name, key=None, turn=lambda x: x):
        if o.getPropertyState(name).value == "AMBIGUOUS_VALUE":
            if key:
                mixed.append(key)
            return None
        return turn(getattr(o, name))
    bold, slant = get("CharWeight"), get("CharPosture")
    fstyle = "" if bold is None or slant is None else ("Regular", "Italic", "Bold", "Bold Italic")[(2 if bold > 110 else 0) + (slant.value != "NONE")]
    turn, up = get("RotateAngle"), get("Orientation")
    turn = None if turn is None or up is None else round((turn if turn <= 18000 else turn - 36000) / 100)
    p = get("CellProtection")
    v = {"horizontal": get("HoriJustify", turn=lambda x: x.value), "indent": get("ParaIndent", turn=lambda n: round(n / INDENT)),
         "vertical": get("VertJustify", turn=lambda n: n if n else 3),
         "wrap": get("IsTextWrapped", "wrap", bool), "shrink": get("ShrinkToFit", "shrink", bool), "merge": False,
         "font": get("CharFontName") or "", "fstyle": fstyle, "size": get("CharHeight", turn=lambda n: round(n, 1)), "line": get("CharUnderline", turn=lambda n: n if n in (0, 1, 2) else 1),
         "strike": get("CharStrikeout", "strike", lambda n: n != 0),
         "locked": None if p is None else bool(p.IsLocked), "hidden": None if p is None else bool(p.IsFormulaHidden or p.IsHidden)}
    if p is None:
        mixed += ["locked", "hidden"]
    if rs is None:
        sides = {k: kind_of(getattr(o, n)) for k, n in (("l", "LeftBorder2"), ("t", "TopBorder2"), ("r", "RightBorder2"), ("b", "BottomBorder2"), ("d", "DiagonalTLBR2"), ("u", "DiagonalBLTR2"))}
        sides.update(h=[], v=[])
    else:
        sides = sides_of(rs)
    return {"values": v, "mixed": mixed, "code": get("NumberFormat", turn=lambda k: excel_code(doc, k)), "angle": turn if up is None or up != STACKED else 0,
            "stacked": up is not None and up == STACKED, "back": get("CellBackColor"), "color": get("CharColor"), "sides": sides}


def write_to(doc, o, v, c, rs=None):
    """gives cells or a style the values named in c"""
    def put(name, x):
        o.setPropertyValue(name, x)
    if "code" in c:
        put("NumberFormat", key_of(doc, v["code"]))
    if "horizontal" in c and v["horizontal"]:
        put("HoriJustify", uno.Enum("com.sun.star.table.CellHoriJustify", v["horizontal"]))
        if v["horizontal"] != "LEFT" and "indent" not in c:
            put("ParaIndent", 0)
    if "indent" in c:
        put("ParaIndent", INDENT * v["indent"])
    if "vertical" in c and v["vertical"] is not None:
        put("VertJustify", v["vertical"])
    for k, n in (("wrap", "IsTextWrapped"), ("shrink", "ShrinkToFit")):
        if k in c and v[k] is not None:
            put(n, v[k])
    if "angle" in c:
        put("Orientation", STACKED if v["stacked"] else ALONG)
        put("RotateAngle", (v["angle"] or 0) * 100 % 36000)
    if "font" in c:
        put("CharFontName", v["font"].strip())
    if "fstyle" in c:
        put("CharWeight", 150.0 if "Bold" in v["fstyle"] else 100.0)
        put("CharPosture", ITALIC if "Italic" in v["fstyle"] else UPRIGHT)
    if "size" in c:
        put("CharHeight", float(v["size"]))
    if "line" in c and v["line"] is not None:
        put("CharUnderline", v["line"])
    if "strike" in c and v["strike"] is not None:
        put("CharStrikeout", 1 if v["strike"] else 0)
    if "color" in c and v["color"] is not None:
        put("CharColor", v["color"])
    if "back" in c and v["back"] is not None:
        put("CellBackColor", v["back"])
    if "locked" in c or "hidden" in c:
        for r in rs or [o]:                                 # one at a time: the other of the two may differ among them
            p = r.CellProtection
            if v["locked"] is not None:
                p.IsLocked = v["locked"]
            if v["hidden"] is not None:
                p.IsFormulaHidden = v["hidden"]
            r.CellProtection = p
    if "sides" in c:
        if rs is not None:
            put_sides(rs, v["sides"])
        else:
            for k, n in (("l", "LeftBorder2"), ("t", "TopBorder2"), ("r", "RightBorder2"), ("b", "BottomBorder2"), ("d", "DiagonalTLBR2"), ("u", "DiagonalBLTR2")):
                if v["sides"].get(k) is not None:
                    put(n, line(v["sides"][k]))


def fonts_of(s):
    dev = s.new("com.sun.star.awt.Toolkit").createScreenCompatibleDevice(1, 1)
    return sorted({f.Name for f in dev.getFontDescriptors() if f.Name and not f.Name.startswith("PANELESS")}, key=str.lower)


def normal_font(doc):
    v = look_at(doc, doc.StyleFamilies.getByName("CellStyles").getByName("Default"))
    return dict({k: v["values"][k] for k in ("font", "fstyle", "size", "line")}, color=v["color"])


class Sampled(Box):
    """answers the question how a value looks with a number format"""
    value, text = 0.0, ""

    def asked(self, m):
        if "sample" not in m:
            return {}
        code, out = m["sample"], {"code": m["sample"], "sample": None, "color": None}
        try:
            f = self.s.new("com.sun.star.util.NumberFormatter")
            f.attachNumberFormatsSupplier(self.doc)
            if self.text:                                   # a text: only the fourth part of the code matters
                part = code.split(";")
                out["sample"] = part[3].replace("@", self.text).replace('"', "") if len(part) > 3 and "@" in part[3] else self.text
                out["sample"] = re.sub(r"_.", " ", out["sample"])
                self.known(code)
            elif code == "General":
                out["sample"] = "" if self.value is None else f.convertNumberToPreviewString("General", self.value, en(), True)
            else:
                t = f.convertNumberToPreviewString(code, self.value or 0.0, en(), True)
                c = f.queryPreviewColorForNumber(code, self.value or 0.0, en(), True, -1)
                self.known(code)
                out["sample"], out["color"] = "" if self.value is None else t, c
        except Exception:
            pass
        return out

    def known(self, code):
        """raises for a code LibreOffice does not understand"""
        f = self.s.new("com.sun.star.util.NumberFormatter")
        f.attachNumberFormatsSupplier(self.doc)
        f.convertNumberToPreviewString(code, 1.0, en(), True)


class FormatCells(Sampled):
    kind = "FormatCells"

    def values(self):
        self.sel = self.doc.CurrentSelection
        self.rs = rs = ranges_of(self.sel)
        d = look_at(self.doc, self.sel, rs)
        a = rs[0].RangeAddress
        cell = self.s.ctrl.getViewData() and self.active()
        self.value, self.text = None, ""
        if cell.Type.value == "VALUE" or cell.Type.value == "FORMULA" and cell.FormulaResultType2 == 1:
            self.value = cell.Value
        elif cell.String:
            self.text = cell.String
        whole = [self.is_merged(r) for r in rs]
        d["values"]["merge"] = True if all(x is True for x in whole) else None if any(whole) else False
        if d["values"]["merge"] is None:
            d["mixed"].append("merge")
        texts = self.texts()
        if texts:                                           # raised and lowered letters belong to the text of a cell in LibreOffice, not to the cell
            ups = {(c.createTextCursor().CharEscapement > 0) - (c.createTextCursor().CharEscapement < 0) for c in texts}
            d["values"]["super"], d["values"]["sub"] = ups == {1}, ups == {-1}
            if len(ups) > 1:
                d["values"]["super"] = d["values"]["sub"] = None
                d["mixed"] += ["super", "sub"]
        d.update(custom=own_codes(self.doc), fonts=fonts_of(self.s), normal=normal_font(self.doc), rows=max(r.Rows.Count for r in rs), cols=max(r.Columns.Count for r in rs),
                 many=any(self.filled(r) > 1 for r in rs), tab=tabs.get("FormatCells", "Number"))
        return d

    def active(self):
        """the cell with the frame around it"""
        a = self.rs[0].RangeAddress
        try:
            parts = self.s.ctrl.getViewData().split(";")
            sheet = parts[3 + a.Sheet] if ":" not in parts[3 + a.Sheet] else ""
            x, y = [int(n) for n in re.split(r"[/+]", sheet)[:2]]
            if any(r.RangeAddress.StartColumn <= x <= r.RangeAddress.EndColumn and r.RangeAddress.StartRow <= y <= r.RangeAddress.EndRow for r in self.rs):
                return self.rs[0].Spreadsheet.getCellByPosition(x, y)
        except Exception:
            pass
        return self.rs[0].getCellByPosition(0, 0)

    @staticmethod
    def is_merged(r):
        """True: this is one merged cell; "some": there is one among them"""
        if not r.IsMerged:
            return False
        c = r.Spreadsheet.createCursorByRange(r.getCellByPosition(0, 0))
        c.collapseToMergedArea()
        a, b = c.RangeAddress, r.RangeAddress
        return True if (a.StartColumn, a.StartRow, a.EndColumn, a.EndRow) == (b.StartColumn, b.StartRow, b.EndColumn, b.EndRow) else "some"

    @staticmethod
    def filled(r):
        q = r.queryContentCells(1 | 2 | 4 | 16)
        return sum((a.EndColumn - a.StartColumn + 1) * (a.EndRow - a.StartRow + 1) for a in q.RangeAddresses)

    def texts(self):
        """the cells, if every one that is not empty holds a text; [] if not"""
        out = []
        for r in self.rs:
            if r.queryContentCells(1 | 2 | 16).Count:
                return []
            for a in r.queryContentCells(4).RangeAddresses:
                if (a.EndColumn - a.StartColumn + 1) * (a.EndRow - a.StartRow + 1) + len(out) > 500:
                    return []
                out += [r.Spreadsheet.getCellByPosition(x, y) for x in range(a.StartColumn, a.EndColumn + 1) for y in range(a.StartRow, a.EndRow + 1)]
        return out

    def answer(self, m):
        if "tab" in m:
            tabs[self.kind] = m["tab"]
        super().answer(m)

    def done(self, v):
        if (v["changed"] or v["gone"]) and not self.doc.isReadonly():
            self.step("Format Cells", self.work, v, set(v["changed"]))

    def work(self, v, c):
        if v["gone"]:
            self.forget(v["gone"])
        write_to(self.doc, self.sel, v, c, self.rs)
        if "super" in c or "sub" in c:
            up = v.get("super") or False, v.get("sub") or False
            for x in self.texts():
                t = x.createTextCursor()
                t.gotoStart(False); t.gotoEnd(True)
                t.CharEscapement, t.CharEscapementHeight = (33, 58) if up[0] else (-33, 58) if up[1] else (0, 100)
        if "merge" in c and v["merge"] is not None:
            for r in self.rs:
                if v["merge"]:
                    self.merge(r)
                else:
                    r.merge(False)

    def merge(self, r):
        """as Excel: the text of the upper left cell stays, or the first one there is; the others go"""
        r.merge(False)
        a = r.queryContentCells(1 | 2 | 4 | 16).RangeAddresses
        first = r.getCellByPosition(0, 0)
        sh, home = r.Spreadsheet, first.CellAddress
        if a and first.Type.value == "EMPTY":
            q = min((x.StartRow, x.StartColumn) for x in a)
            src = sh.getCellByPosition(q[1], q[0]).RangeAddress
            sh.moveRange(home, src)
        for x in r.queryContentCells(1 | 2 | 4 | 16).RangeAddresses:
            for part in ((x.StartColumn, x.StartRow, x.EndColumn, x.EndRow),):
                for area in ((max(part[0], home.Column + 1), part[1], part[2], part[3]), (part[0], max(part[1], home.Row + 1), part[2], part[3])):
                    if area[0] <= area[2] and area[1] <= area[3]:
                        sh.getCellRangeByPosition(*area).clearContents(1 | 2 | 4 | 16)
        r.merge(True)

    def forget(self, codes):
        """Delete in the category Custom: the cells that had such a format get General"""
        gone = removed.setdefault(self.doc.RuntimeUID, set())
        for code in codes:
            gone.add(code)
            k = self.doc.NumberFormats.queryKey(code, en(), False)
            for i in range(self.doc.Sheets.Count) if k >= 0 else ():
                q = self.doc.Sheets.getByIndex(i).getUniqueCellFormatRanges()
                for n in range(q.Count):
                    if q.getByIndex(n).NumberFormat == k:
                        q.getByIndex(n).NumberFormat = key_of(self.doc, "General")


# ---- styles

BUILT_IN = {"Comma": '_(* #,##0.00_);_(* (#,##0.00);_(* "-"??_);_(@_)', "Comma [0]": '_(* #,##0_);_(* (#,##0);_(* "-"_);_(@_)',
            "Currency": '_($* #,##0.00_);_($* (#,##0.00);_($* "-"??_);_(@_)', "Currency [0]": '_($* #,##0_);_($* (#,##0);_($* "-"_);_(@_)', "Percent": "0%"}


def in_lo(name):
    return "Default" if name == "Normal" else name


class CellStyles(Sampled):
    kind = "CellStyles"

    def family(self, doc=None):
        return (doc or self.doc).StyleFamilies.getByName("CellStyles")

    def read(self, doc):
        """the styles of a workbook as Excel's box needs them.  Of LibreOffice's own ones only those that are in use"""
        out, fam = {}, self.family(doc)
        for n in fam.ElementNames:
            st = fam.getByName(n)
            if n != "Default" and not st.isUserDefined() and not st.isInUse():
                continue
            d = look_at(doc, st)
            d["includes"] = [g for g, ps in GROUPS.items() if n == "Default" or any(st.getPropertyState(p).value == "DIRECT_VALUE" for p in ps)]
            out["Normal" if n == "Default" else n] = self.packed(d)
        for n, code in BUILT_IN.items():
            if n not in out:
                out[n] = dict(out["Normal"], code=code, includes=["number"])
        return out

    @staticmethod
    def packed(d):
        d.pop("mixed")
        d["values"]["size"] = "%g" % d["values"]["size"] if d["values"]["size"] else ""
        d["values"]["indent"] = d["values"]["indent"] or 0
        return d

    def values(self):
        self.sel = self.doc.CurrentSelection
        self.rs = ranges_of(self.sel)
        now = {r.CellStyle for r in self.rs}
        now = now.pop() if len(now) == 1 else ""
        desk = self.s.new("com.sun.star.frame.Desktop")
        self.others, e = [], desk.Components.createEnumeration()
        while e.hasMoreElements():
            m = e.nextElement()
            if hasattr(m, "RuntimeUID") and m.RuntimeUID != self.doc.RuntimeUID and m.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
                self.others.append(m)
        self.value = 1234.567
        return {"values": {}, "styles": self.read(self.doc), "now": "Normal" if now in ("Default", "") else now, "books": [m.Title for m in self.others],
                "more": {"custom": own_codes(self.doc), "fonts": fonts_of(self.s), "normal": normal_font(self.doc)}}

    def asked(self, m):
        if "styles" in m:
            return {"styles": self.read(self.others[m["styles"]])}
        return super().asked(m)

    def done(self, v):
        if not self.doc.isReadonly() and (v["ops"] or v["apply"]):
            self.step("Style", self.work, v)

    def state(self, names):
        """what a style says by itself, to go back to: None = there is no such style"""
        fam, out = self.family(), {}
        for n in names:
            out[n] = None
            if fam.hasByName(n):
                st = fam.getByName(n)
                out[n] = [(p, getattr(st, p) if st.getPropertyState(p).value == "DIRECT_VALUE" else None) for ps in GROUPS.values() for p in ps]
        return out

    def restore(self, state):
        fam = self.family()
        for n, ps in state.items():
            if ps is None:
                if fam.hasByName(n):
                    fam.removeByName(n)
                continue
            st = self.style(n)
            for p, x in ps:
                if x is None:
                    st.setPropertyToDefault(p)
                else:
                    st.setPropertyValue(p, x)

    def style(self, n):
        fam = self.family()
        if not fam.hasByName(n):
            fam.insertByName(n, self.doc.createInstance("com.sun.star.style.CellStyle"))
        return fam.getByName(n)

    def write(self, name, s):
        st = self.style(in_lo(name))
        all_ = dict(s["values"], code=s["code"], angle=s["angle"], stacked=s["stacked"], back=s["back"], color=s["color"], sides=s["sides"])
        all_["size"], all_["indent"] = float(all_["size"] or 10), int(all_["indent"] or 0)
        for g, ps in GROUPS.items():
            if g not in s["includes"] and name != "Normal":
                for p in ps:
                    st.setPropertyToDefault(p)
        keys = {"number": {"code"}, "align": {"horizontal", "indent", "vertical", "wrap", "shrink", "angle"}, "font": {"font", "fstyle", "size", "line", "strike", "color"}, "border": {"sides"},
                "pattern": {"back"}, "protect": {"locked", "hidden"}}
        want = set().union(*(keys[g] for g in s["includes"])) if s["includes"] else set()
        if name == "Normal":                                # only what is different: the program's own style stays as it is
            now = self.packed(look_at(self.doc, st))
            now = dict(now["values"], **{k: x for k, x in now.items() if k != "values"})
            want = {k for k in want if now.get(k) != s["values"].get(k, s.get(k)) or k == "angle" and now["stacked"] != s["stacked"]}
        write_to(self.doc, st, all_, want)

    def work(self, v):
        names = {in_lo(o["name"]) for o in v["ops"]}
        if v["apply"] in BUILT_IN and not self.family().hasByName(v["apply"]):
            names.add(v["apply"])
            v["ops"].append({"do": "write", "name": v["apply"], "style": self.read(self.doc)[v["apply"]]})
        used = {}
        for o in v["ops"]:
            if o["do"] == "delete":                         # the cells go back to Normal: LibreOffice's list of steps knows that, if we do it
                self.release(o["name"])
        before = self.state(names)
        for o in v["ops"]:
            if o["do"] == "write":
                self.write(o["name"], o["style"])
            elif self.family().hasByName(o["name"]):
                self.family().removeByName(o["name"])
        after = self.state(names)
        if before != after:
            self.doc.UndoManager.addUndoAction(Step("Style", lambda: self.restore(before), lambda: self.restore(after)))
        if v["apply"]:
            for r in self.rs:
                if v["apply"] == "Normal":
                    r.clearContents(32)                     # what the cells have by themselves
                else:
                    inc = set(self.read(self.doc)[v["apply"]]["includes"])
                    for g in inc:                           # what the style says counts
                        for p in GROUPS[g]:
                            r.setPropertyToDefault(p)
                r.CellStyle = in_lo(v["apply"])

    def release(self, name):
        for i in range(self.doc.Sheets.Count):
            q = self.doc.Sheets.getByIndex(i).getUniqueCellFormatRanges()
            for n in range(q.Count):
                if q.getByIndex(n).CellStyle == name:
                    q.getByIndex(n).CellStyle = "Default"


# ---- AutoFormat.  Zones: h = first row, b = rows of data (b2 = every second), t = last row with totals; 0 = first column, 1 = columns of data, 2 = last column with totals

BLACK_, WHITE_, GREY, DARK = 0, 0xFFFFFF, 0xC0C0C0, 0x808080
NAVY, TEAL, PLUM, WINE, YELLOW, AQUA, PINK = 0x000080, 0x008080, 0x800080, 0x800000, 0xFFFF00, 0x00FFFF, 0xFF00FF


def look_of(name, r, c, last_r, last_c):
    """how one cell of the table looks.  r/c: "h" first, "t" total, or the number of the row / column of data; last_*: the total is there"""
    q, L = {}, {}
    head, foot, first, end = r == "h", r == "t", c == "h", c == "t"
    n = name

    def font(bold=False, italic=False, color=None, size=None):
        q.update({k: x for k, x in (("bold", bold), ("italic", italic), ("color", color), ("size", size)) if x or x == 0 and k == "color" and x is not None and x is not False})
    if head and not first:
        q["align"] = "CENTER" if n not in ("Accounting 1", "Accounting 3") else "RIGHT"
    if n == "None":
        q.pop("align", None)
        return q
    if n == "Simple":
        if head or foot and first:
            font(bold=True)
        if head:
            L.update(t=("medium", 0), b=("thin", 0))
        if foot:
            L.update(t=("thin", 0), b=("medium", 0))
    elif n == "Classic 1":
        if head and not first:
            font(italic=True, bold=end)
        if foot and first:
            font(bold=True)
        if head:
            L.update(t=("medium", 0), b=("thin", 0))
        if foot:
            L.update(t=("thin", 0), b=("medium", 0))
        if first:
            L["r"] = ("thin", 0)
    elif n == "Classic 2":
        if head:
            q["back"] = PLUM
            font(bold=end, color=WHITE_, size=9)
            L.update(t=("medium", 0), b=("thin", 0))
        elif first:
            q["back"] = GREY
            font(bold=True, color=NAVY if foot else None)
        if foot:
            L.update(t=("thin", 0), b=("thin", 0))
    elif n == "Classic 3":
        if head:
            q["back"] = NAVY
            font(bold=True, italic=True, color=WHITE_, size=9)
            L["t"] = ("medium", 0)
        elif not foot:
            q["back"] = GREY
        if not head:
            font(bold=first, color=None if first else NAVY)
        if foot:
            L.update(t=("medium", 0), b=("medium", 0))
        if first:
            L["l"] = ("medium", 0)
        if end:
            L["r"] = ("medium", 0)
    elif n in ("Accounting 1", "Accounting 2", "Accounting 3", "Accounting 4"):
        q["money"] = r in (1, "t") and not first
        q["comma"] = not head and not first
        if n == "Accounting 1":
            if head and not first:
                font(italic=True, bold=end, color=None if end else DARK, size=9)
            if head:
                L["b"] = ("thin", 0)
            if foot:
                font(italic=first)
                L.update(t=("thin", 0), b=("thin", 0))
        elif n == "Accounting 2":
            if head:
                L.update(t=("thick", PLUM), b=("thin", PLUM))
            if foot:
                L.update(t=("thin", PLUM), b=("thick", PLUM))
        elif n == "Accounting 3":
            if head:
                if not first:
                    font(italic=True, bold=end, size=9)
                L["b"] = ("medium", NAVY)
            elif first:
                font(bold=foot, italic=not foot)
            if foot and not first:
                L.update(t=("thin", 0), b=("thin", 0))
        elif not first:
            if head:
                L["b"] = ("thin", 0)
            if foot:
                L.update(t=("thin", 0), b=("double", 0))
    elif n == "Colorful 1":
        q["back"] = BLACK_ if head else NAVY if first else TEAL
        font(bold=head or first, italic=head or first and not foot, color=WHITE_, size=9 if head else None)
        L["b"] = ("thin", AQUA)
        if head:
            L["t"] = ("medium", TEAL)
        if foot:
            L["b"] = ("medium", TEAL)
        if first:
            L["l"] = ("medium", TEAL)
        if end:
            L["r"] = ("medium", TEAL)
    elif n == "Colorful 2":
        if head:
            q["back"] = WINE
            font(bold=True, italic=True, color=WHITE_)
            L["b"] = ("medium", 0)
        else:
            q["back"] = GREY if end else 0xFFFF99       # Excel's yellow dots on white
            font(bold=first, italic=first and not foot)
        if foot:
            L.update(t=("thin", 0), b=("medium", 0))
    elif n == "Colorful 3":
        q["back"] = BLACK_
        font(bold=(head or first), italic=head or first and not foot, color=(AQUA if end else GREY) if head else (GREY if foot else PINK) if first else WHITE_)
    elif n == "List 1":
        if head:
            q["back"] = GREY
            font(bold=True, italic=True, color=WINE)
            L.update(t=("medium", TEAL), b=("thin", 0))
        elif foot:
            font(bold=first)
            L.update(t=("thin", 0), b=("medium", TEAL))
        elif r % 2:
            q["back"] = GREY
    elif n == "List 2":
        if head:
            q["back"] = TEAL
            font(bold=True, color=WHITE_)
        elif foot:
            font(bold=first)
            L.update(t=("thin", DARK), b=("medium", DARK))
        elif (r - 1) % 4 < 2:
            q["back"] = 0xCCFFCC
    elif n == "List 3":
        if head:
            font(bold=True, color=NAVY)
            L.update(t=("medium", DARK), b=("medium", DARK))
        elif foot:
            if first:
                font(italic=True, color=NAVY)
            L.update(t=("medium", DARK), b=("medium", DARK))
        elif r == 1 or r % 2:
            L["b"] = ("thin", DARK)
    elif n == "3D Effects 1":
        q["back"] = GREY
        if head:
            font(bold=True, color=PLUM, size=9)
        elif first:
            font(bold=True, color=NAVY if foot else None)
        if foot:
            L["b"] = ("thin", DARK)
        if end or c == last_c and not end:
            pass
        if end:
            L["r"] = ("thin", DARK)
        if head and not first and not end:
            L["b"] = ("thin", DARK)
        if first and not head and not foot:
            L["r"] = ("thin", DARK)
        if not head and not foot and not first and not end:
            if c == last_c:
                L["r"] = ("thin", WHITE_)
            if r == last_r:
                L["b"] = ("thin", WHITE_)
    elif n == "3D Effects 2":
        q["back"] = GREY
        if head or foot and first:
            font(bold=True)
        if not first:
            if head:
                L["b"] = ("thin", DARK)
            elif not foot and (r % 2 or r == last_r):
                L["b"] = ("thin", WHITE_)
    if L:
        q["lines"] = L
    return q


FORMATS = ("Simple", "Classic 1", "Classic 2", "Classic 3", "Accounting 1", "Accounting 2", "Accounting 3", "Accounting 4", "Colorful 1", "Colorful 2", "Colorful 3", "List 1", "List 2", "List 3",
           "3D Effects 1", "3D Effects 2", "None")
TITLES = {"Sum", "Total"}


class SheetFormat(Box):
    kind = "SheetFormat"

    def values(self):
        rs = ranges_of(self.doc.CurrentSelection)
        if len(rs) != 1:
            raise ValueError("more than one range")
        r = rs[0]
        a = r.RangeAddress
        if (a.StartColumn, a.StartRow) == (a.EndColumn, a.EndRow):
            c = r.Spreadsheet.createCursorByRange(r)
            c.collapseToCurrentRegion()
            a = c.RangeAddress
        used = r.Spreadsheet.createCursor()                 # whole columns: only as far as something stands in them
        used.gotoEndOfUsedArea(False)
        e = used.RangeAddress
        if a.EndRow == r.Spreadsheet.Rows.Count - 1:
            a.EndRow = max(a.StartRow, min(a.EndRow, e.EndRow))
        if a.EndColumn == r.Spreadsheet.Columns.Count - 1:
            a.EndColumn = max(a.StartColumn, min(a.EndColumn, e.EndColumn))
        if (a.StartColumn, a.StartRow) == (a.EndColumn, a.EndRow):
            raise ValueError("no table")
        self.r = r.Spreadsheet.getCellRangeByPosition(a.StartColumn, a.StartRow, a.EndColumn, a.EndRow)
        zones = ["h", 1, 2, 3, "t"]
        out = []
        for n in FORMATS:
            wide = [38, 30, 30, 30, 30] if n.startswith("Acc") else [33, 28, 30, 30, 36]
            out.append([n, [[look_of(n, y, x, 3, 3) for x in zones] for y in zones], wide])
        return {"values": {}, "formats": out}

    def zones(self):
        """which rows and columns are titles, data and totals"""
        r = self.r
        rows, cols = r.Rows.Count, r.Columns.Count

        def total(cells):
            return any(c.Formula.upper().startswith(("=SUM(", "=SUBTOTAL(", "=AVERAGE(")) for c in cells[1:]) or bool(re.match(r"(grand )?total", cells[0].String.strip(), re.I))
        foot = rows > 2 and total([r.getCellByPosition(x, rows - 1) for x in range(min(cols, 60))])
        end = cols > 2 and total([r.getCellByPosition(cols - 1, y) for y in range(min(rows, 60))])
        ys = ["h"] + list(range(1, rows - foot)) + ["t"] * foot
        xs = ["h"] + list(range(1, cols - end)) + ["t"] * end
        return ys, xs

    def done(self, v):
        if not self.doc.isReadonly():
            self.step("AutoFormat", self.work, v)

    def work(self, v):
        r, name, sh = self.r, FORMATS[v["format"]], self.r.Spreadsheet
        ys, xs = self.zones()
        last_r, last_c = max([y for y in ys if isinstance(y, int)] or [0]), max([x for x in xs if isinstance(x, int)] or [0])
        if v["border"]:
            t = uno.createUnoStruct("com.sun.star.table.TableBorder2")
            for n in ("Left", "Top", "Right", "Bottom", "Horizontal", "Vertical"):
                setattr(t, n + "Line", line(())); setattr(t, "Is%sLineValid" % n, True)
            r.TableBorder2 = t
        if v["pattern"]:
            r.CellBackColor = -1
        if v["font"]:
            for p in GROUPS["font"]:
                r.setPropertyToDefault(p)
        if v["align"]:
            for p in GROUPS["align"]:
                r.setPropertyToDefault(p)
        if v["number"] and name.startswith("Acc"):
            pass
        # runs of rows and columns that look the same are written at once
        def runs(zs):
            out, at = [], 0
            while at < len(zs):
                n = at + 1
                z = zs[at]
                out.append((z, at, n - 1))
                at = n
            return out
        same = {}
        for x, x0, x1 in runs(xs):
            before = None
            for y, y0, y1 in runs(ys):
                q = look_of(name, y, x, last_r, last_c)
                if before and before[0] == q and y0 == before[2] + 1:
                    before[2] = y1
                else:
                    before = [q, y0, y1]
                    same.setdefault((x0, x1), []).append(before)
        for (x0, x1), parts in same.items():
            for q, y0, y1 in parts:
                if q:
                    self.dress(r.getCellRangeByPosition(x0, y0, x1, y1), q, v)
        if v["width"]:
            for i in range(r.Columns.Count):
                self.fit(r, i)
            r.Rows.OptimalHeight = True

    def dress(self, p, q, v):
        if v["pattern"] and q.get("back") is not None:
            p.CellBackColor = q["back"]
        if v["font"]:
            if q.get("bold"):
                p.CharWeight = 150.0
            if q.get("italic"):
                p.CharPosture = ITALIC
            if q.get("color") is not None:
                p.CharColor = q["color"]
            if q.get("size"):
                p.CharHeight = float(q["size"])
        if v["align"] and q.get("align"):
            p.HoriJustify = uno.Enum("com.sun.star.table.CellHoriJustify", q["align"])
        if v["number"] and q.get("comma"):
            p.NumberFormat = key_of(self.doc, BUILT_IN["Currency" if q.get("money") else "Comma"])
        if v["border"] and q.get("lines"):
            for s, x in q["lines"].items():
                n = {"l": "LeftBorder2", "t": "TopBorder2", "r": "RightBorder2", "b": "BottomBorder2"}[s]
                setattr(p, n, line(x))

    def fit(self, r, i):
        """the width that the cells of the table need, as Excel's AutoFit for a selection"""
        c = r.Columns.getByIndex(i)
        c.OptimalWidth = True


# ---- sizes of rows and columns.  Excel counts a column in characters of the Normal font: 7 pixels each and 5 more at 96 dots per inch

PX = 2540 / 96


def chars(mm):
    px = round(mm / PX)
    return round((px - 5) / 7 if px >= 12 else px / 12, 2)


def from_chars(n):
    return int(round((n * 7 + 5 if n >= 1 else n * 12) * PX + 0.49)) if n else 0


def plain(n):
    return ("%.2f" % n).rstrip("0").rstrip(".")


class RowHeight(Box):
    kind, title = "RowHeight", "Row Height"

    def lines(self):
        self.rs = ranges_of(self.doc.CurrentSelection)
        return [r.Rows for r in self.rs]

    @staticmethod
    def size(o):
        """in the unit of the box; None: not all the same"""
        n = o.getCount()
        first = o.getByIndex(0)
        if n > 1:                                           # LibreOffice says the size of the first one only
            last = o.getByIndex(n - 1)
            a, b = (first.getCellByPosition(0, 0), last.getCellByPosition(0, 0))
            if last.Height != first.Height or b.Position.Y - a.Position.Y != (n - 1) * first.Height and any(o.getByIndex(i).Height != first.Height for i in range(min(n, 1500))):
                return None
        n = first.Height * 72 / 2540
        dots = round(n / 0.75) * 0.75                       # Excel's heights are whole dots of the screen: 12.75, not 12.76
        return (dots if abs(n - dots) < 0.04 else round(n, 2)) if first.IsVisible else 0

    def values(self):
        got = {self.size(o) for o in self.lines()}
        v = got.pop() if len(got) == 1 else None
        return {"values": {"n": "" if v is None else plain(v)}}

    def done(self, v):
        if v["n"] is not None and not self.doc.isReadonly():
            self.step(self.title, self.work, v["n"])

    def work(self, n):
        for o in self.lines():
            if n == 0:
                o.IsVisible = False
            else:
                o.IsVisible = True
                o.Height = int(round(n * 2540 / 72))


class ColumnWidth(RowHeight):
    kind, title = "ColumnWidth", "Column Width"

    def lines(self):
        self.rs = ranges_of(self.doc.CurrentSelection)
        return [r.Columns for r in self.rs]

    @staticmethod
    def size(o):
        n, first = o.getCount(), o.getByIndex(0)
        if n > 1:
            a, z = first.getCellByPosition(0, 0), o.getByIndex(n - 1)
            if z.Width != first.Width or z.getCellByPosition(0, 0).Position.X - a.Position.X != (n - 1) * first.Width and any(o.getByIndex(i).Width != first.Width for i in range(min(n, 1024))):
                return None
        return chars(first.Width) if first.IsVisible else 0

    def work(self, n):
        for o in self.lines():
            if n == 0:
                o.IsVisible = False
            else:
                o.IsVisible = True
                o.Width = from_chars(n)


class StandardWidth(ColumnWidth):
    """the width of all columns that nobody has given one of their own"""
    kind, title = "StandardWidth", "Standard Width"
    DEFAULT = 1693

    def now(self):
        sh = self.s.ctrl.ActiveSheet
        return sh, self.standard(sh)

    def standard(self, sh):
        return sh.Columns.getByIndex(sh.Columns.Count - 1).Width    # the last column: nobody goes there

    def values(self):
        return {"values": {"n": plain(chars(self.now()[1]))}}

    def work(self, n):
        sh, old = self.now()
        new = from_chars(n) or 1
        cols, at, total = sh.Columns, 0, sh.Columns.Count
        found = []

        def width(i):
            return cols.getByIndex(i).Width

        def same(a, b):
            """are all columns from a to b as wide as the standard and seen?"""
            x = cols.getByIndex(b).getCellByPosition(0, 0).Position.X - cols.getByIndex(a).getCellByPosition(0, 0).Position.X
            return width(a) == old == width(b) and abs(x - (b - a) * old) <= (b - a) * 0.02 + 1
        while at < total:                                   # columns with the standard width, in pieces as long as possible
            if width(at) != old:
                at += 1
                continue
            lo, hi = at, min(total - 1, at + 16383)
            if not same(at, hi):
                hi, step = at, 1
                while hi + step < total and same(at, hi + step):
                    hi += step
                    step *= 2
                while step > 1:
                    step //= 2
                    if hi + step < total and same(at, hi + step):
                        hi += step
            found.append((lo, hi))
            at = hi + 1
        for a, b in found:
            sh.getCellRangeByPosition(a, 0, b, 0).Columns.Width = new


# ---- Page Setup

SERVICE = {"Page": "PageNumber", "Pages": "PageCount", "Date": "Date", "Time": "Time", "File": "FileName", "Tab": "SheetName"}
FIELD = re.compile(r"&\[(Page|Pages|Date|Time|File|Tab)\]|&([PNDTFApndtfa])|&&")
SHORT = {"P": "Page", "N": "Pages", "D": "Date", "T": "Time", "F": "File", "A": "Tab"}


def form_of(p, face):
    """the form of a piece of a header, {} = the usual one"""
    f = {}
    if p.CharFontName != face:
        f["font"] = p.CharFontName
    if abs(p.CharHeight - 10) > 0.05:
        f["size"] = round(p.CharHeight, 1)
    if p.CharWeight > 110:
        f["bold"] = True
    if p.CharPosture.value != "NONE":
        f["italic"] = True
    if p.CharUnderline:
        f["line"] = 2 if p.CharUnderline == 2 else 1
    if p.CharStrikeout:
        f["strike"] = True
    return f


def section(text, face):
    """a section of a header: [[text, form], ...] with fields written as &[Page]"""
    out, first, e = [], True, text.createEnumeration()
    while e.hasMoreElements():
        lines_ = e.nextElement().createEnumeration()
        if not first and out:
            out[-1][0] += "\n"
        first = False
        while lines_.hasMoreElements():
            p = lines_.nextElement()
            if p.TextPortionType == "TextField":
                x = p.TextField
                names = {n.rpartition(".")[2] for n in x.SupportedServiceNames}
                k = ("Date" if x.IsDate else "Time") if names & {"DateTime", "Date", "Time"} else next((k for k, s in SERVICE.items() if s in names), None)
                t = "&[%s]" % k if k else p.String.replace("&", "&&")
            else:
                t = p.String.replace("&", "&&")
            if not t:
                continue
            f = form_of(p, face)
            if out and out[-1][1] == f:
                out[-1][0] += t
            else:
                out.append([t, f])
    return out


def put_section(doc, text, runs, face):
    text.String = ""
    for t, f in runs:
        at = 0

        def add(x=None, field=None):
            c = text.createTextCursor()
            c.gotoEnd(False)
            start = text.createTextCursorByRange(c)
            if field:
                o = doc.createInstance("com.sun.star.text.TextField." + SERVICE[field])
                if field == "File":
                    o.FileFormat = 2                        # the name with its ending
                text.insertTextContent(c, o, False)
            else:
                text.insertString(c, x, False)
            start.gotoEnd(True)
            start.CharFontName, start.CharHeight = f.get("font") or face, float(f.get("size") or 10)
            start.CharWeight, start.CharPosture = 150.0 if f.get("bold") else 100.0, ITALIC if f.get("italic") else UPRIGHT
            start.CharUnderline, start.CharStrikeout = f.get("line") or 0, 1 if f.get("strike") else 0
        for m in FIELD.finditer(t):
            if m.start() > at:
                add(t[at:m.start()])
            k = m.group(1) or SHORT.get((m.group(2) or "").upper())
            add(None if k else "&", k)
            at = m.end()
        if at < len(t):
            add(t[at:])


class Follow(unohelper.Base, XSelectionChangeListener):
    def __init__(self, fn):
        self.fn = fn

    def selectionChanged(self, _ev):
        try:
            self.fn()
        except Exception as e:
            log("page setup", type(e).__name__, e)

    def disposing(self, _ev):
        pass


class ExcelPageSetup(Box):
    kind, tab = "ExcelPageSetup", None
    follow = None
    KEEP = ("turned", "scale", "adjust", "wide", "tall", "width", "height", "first", "hcenter", "vcenter", "grid", "heads", "draft", "comments", "down", "area", "rows", "cols",
            "top", "bottom", "left", "right", "header", "footer")

    def sheet_now(self):
        """the sheet in front, also behind Print Preview"""
        try:
            return self.s.ctrl.ActiveSheet, False
        except Exception:
            pass
        v = self.doc.getViewData()                          # the view of Print Preview still says which sheet it shows
        for i in range(v.Count):
            n = next((p.Value for p in v.getByIndex(i) if p.Name == "ActiveTable"), None)
            if n and self.doc.Sheets.hasByName(n):
                return self.doc.Sheets.getByName(n), True
        return self.doc.Sheets.getByIndex(0), True

    @property
    def styles(self):
        return self.doc.StyleFamilies.getByName("PageStyles")

    def style(self):
        return self.styles.getByName(self.sheet.PageStyle)

    def values(self):
        self.sheet, preview = self.sheet_now()
        self.face = self.doc.StyleFamilies.getByName("CellStyles").getByName("Default").CharFontName
        v = self.read()
        import datetime
        now = datetime.datetime.now()
        names = {"Date": "%d/%d/%d" % (now.month, now.day, now.year), "Time": now.strftime("%I:%M %p").lstrip("0"), "File": self.doc.Title, "Tab": self.sheet.Name}
        user = ""
        try:
            user = self.s.user() or ""
        except Exception:
            pass
        self.printer = next((p.Value for p in self.doc.Printer if p.Name == "Name"), "")
        real = bool(self.printer) and subprocess.run(["lpstat", "-p", self.printer], capture_output=True).returncode == 0
        return {"values": v, "names": names, "user": user, "face": self.face, "fonts": fonts_of(self.s), "printer": self.printer if real else "", "ranges": not preview, "from_preview": preview,
                "columns": self.sheet.Columns.Count, "rows": self.sheet.Rows.Count, "tab": self.tab or tabs.get(self.kind, "Page")}

    # -- reading
    def read(self):
        st, sh = self.style(), self.sheet
        inch = lambda n: round((n or 0) / MM, 2)
        v = {"turned": bool(st.IsLandscape), "width": inch(st.Width), "height": inch(st.Height), "left": inch(st.LeftMargin), "right": inch(st.RightMargin),
             "hcenter": bool(st.CenterHorizontally), "vcenter": bool(st.CenterVertically), "grid": bool(st.PrintGrid), "heads": bool(st.PrintHeaders), "down": bool(st.PrintDownFirst),
             "comments": 1 if st.PrintAnnotations else 0, "draft": not (st.PrintCharts or st.PrintDrawing or st.PrintObjects)}
        fit = bool(st.ScaleToPagesX or st.ScaleToPagesY or st.ScaleToPages)
        v.update(scale="fit" if fit else "adjust", adjust=st.PageScale or 100, wide=st.ScaleToPagesX if fit else 1, tall=st.ScaleToPagesY if fit else 1)
        own = st.getPropertyState("FirstPageNumber").value == "DIRECT_VALUE" and st.FirstPageNumber
        v["first"] = str(own) if own and own != 1 else "Auto"
        for a, b, w in (("top", "header", "Header"), ("bottom", "footer", "Footer")):
            edge = st.TopMargin if w == "Header" else st.BottomMargin
            on = getattr(st, w + "IsOn")
            v[a] = inch(edge + (getattr(st, w + "Height") if on else 0))
            v[b] = inch(edge) if on else 0.5
        for k, w in (("head", "Header"), ("foot", "Footer")):
            c = getattr(st, "RightPage%sContent" % w)
            v[k] = [section(getattr(c, p + "Text"), self.face) for p in ("Left", "Center", "Right")] if getattr(st, w + "IsOn") else [[], [], []]
        v["area"] = ",".join(self.short(a) for a in sh.getPrintAreas())
        r, c = sh.getTitleRows(), sh.getTitleColumns()
        v["rows"] = "$%d:$%d" % (r.StartRow + 1, r.EndRow + 1) if sh.getPrintTitleRows() else ""
        name = lambda i: sh.Columns.getByIndex(i).Name
        v["cols"] = "$%s:$%s" % (name(c.StartColumn), name(c.EndColumn)) if sh.getPrintTitleColumns() else ""
        return v

    def short(self, a):
        """A1:D10; whole columns or rows without the other half"""
        sh = self.sheet
        name = lambda i: sh.Columns.getByIndex(i).Name
        if a.StartRow == 0 and a.EndRow == sh.Rows.Count - 1:
            return "%s:%s" % (name(a.StartColumn), name(a.EndColumn))
        if a.StartColumn == 0 and a.EndColumn == sh.Columns.Count - 1:
            return "%d:%d" % (a.StartRow + 1, a.EndRow + 1)
        one = "%s%d" % (name(a.StartColumn), a.StartRow + 1)
        two = "%s%d" % (name(a.EndColumn), a.EndRow + 1)
        return one if one == two else one + ":" + two

    # -- pointing at cells while the box is small
    def asked(self, m):
        if "point" in m:
            if m["point"]:
                self.begin_point(m["point"])
            else:
                self.end_point()
        return {}

    def begin_point(self, what):
        self.saved = self.doc.CurrentSelection
        self.idle = self.walls
        for w in self.walls:
            w.grab_remove()
        self.walls = []
        self.what = what
        self.follow = Follow(self.pointed)
        self.s.ctrl.addSelectionChangeListener(self.follow)

    def pointed(self):
        rs = ranges_of(self.doc.CurrentSelection)
        name = lambda i: self.sheet.Columns.getByIndex(i).Name
        a = rs[0].RangeAddress
        if self.what == "rows":
            t = "$%d:$%d" % (a.StartRow + 1, a.EndRow + 1)
        elif self.what == "cols":
            t = "$%s:$%s" % (name(a.StartColumn), name(a.EndColumn))
        else:
            t = ",".join(self.short(r.RangeAddress) for r in rs)
        self.tell({"cells": t})

    def end_point(self):
        if self.follow is None:
            return
        self.s.ctrl.removeSelectionChangeListener(self.follow)
        self.follow = None
        self.s.ctrl.select(self.saved)
        for w in self.idle:
            w.grab_add()
        self.walls = self.idle

    def answer(self, m):
        if "tab" in m:
            tabs[self.kind] = m["tab"]
        elif "options" in m:
            subprocess.Popen(["paneless-cpl2", "printerprefs", self.printer], start_new_session=True,
                             env={k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH", "SAL_USE_VCLPLUGIN")})
        else:
            super().answer(m)

    def closed(self):
        if self.follow is not None:
            self.end_point()
        super().closed()

    # -- writing
    def done(self, v):
        c = set(v["changed"])
        if c & {"paper", "turned"}:
            c |= {"width", "height"}
        if "scale" in c or c & {"adjust", "wide", "tall"}:
            c |= {"scale", "adjust", "wide", "tall"}
        if "top" in c or "bottom" in c or "header" in c or "footer" in c:
            c |= {"top", "bottom", "header", "footer"}
        c &= set(self.KEEP)
        if (c or v["parts"]) and not self.doc.isReadonly():
            self.change(v, c)
        if v["then"]:
            self.s.run(".uno:Print" if v["then"] == "print" else ".uno:PrintPreview")

    def change(self, v, c):
        """the sheet gets a page style of its own if others share its one"""
        old = self.sheet.PageStyle
        before = self.read()
        new = dict(before, **{k: v[k] for k in c})
        new.update({k[:4]: x for k, x in v["parts"].items()})
        parts = {k[:4] for k in v["parts"]}
        name = self.sheet.Name
        RANGES = {"area", "rows", "cols"}
        others = parts | (c - RANGES) and [n for n in self.doc.Sheets.ElementNames if n != name and self.doc.Sheets.getByName(n).PageStyle == old]
        mine = old
        if others:
            mine, i = "PageStyle_" + name, 2
            while self.styles.hasByName(mine):
                mine, i = "PageStyle_%s_%d" % (name, i), i + 1

        def forth():
            self.sheet = self.doc.Sheets.getByName(name)
            if mine != old:
                self.copy_style(old, mine)
                self.sheet.PageStyle = mine
            self.write(new, c, parts)

        def back():
            self.sheet = self.doc.Sheets.getByName(name)
            self.write(before, c, parts)
            if mine != old:
                self.sheet.PageStyle = old
                self.styles.removeByName(mine)

        um = self.doc.UndoManager
        um.enterUndoContext("Page Setup")
        try:
            if parts or c - RANGES:
                forth()
                um.addUndoAction(Step("Page Setup", back, forth))
            self.write_ranges(new, c)                       # these LibreOffice records itself; they must never be set inside a Step
        finally:
            um.leaveUndoContext()

    def copy_style(self, old, new):
        fam = self.styles
        if fam.hasByName(new):
            return
        fam.insertByName(new, self.doc.createInstance("com.sun.star.style.PageStyle"))
        a, b = fam.getByName(old), fam.getByName(new)
        names = [p.Name for p in a.PropertySetInfo.Properties if not p.Attributes & 16 and p.Name not in ("DisplayName", "Hidden", "UserDefinedAttributes")]
        names.sort(key=lambda n: (not n.endswith("IsOn"), n.startswith("ScaleTo")))
        for n in names:
            if n.endswith(("On", "Shared")) or not n.endswith("Content"):
                try:
                    x = getattr(a, n)
                    if x is not None and getattr(b, n) != x and not (n.startswith("ScaleTo") and not x):
                        setattr(b, n, x)
                except Exception:
                    pass
        for w in ("Header", "Footer"):
            if getattr(a, w + "IsOn"):
                for side in ("RightPage", "LeftPage"):
                    src, dst = getattr(a, side + w + "Content"), getattr(b, side + w + "Content")
                    for p in ("Left", "Center", "Right"):
                        put_section(self.doc, getattr(dst, p + "Text"), section(getattr(src, p + "Text"), self.face), self.face)
                    setattr(b, side + w + "Content", dst)

    def write(self, v, c, parts):
        st = self.style()
        mm = lambda k: int(round(v[k] * MM))
        if "turned" in c:
            st.IsLandscape = v["turned"]
        for _ in range(2):                                  # a margin is refused as long as the page is too narrow for it
            for k, p in (("width", "Width"), ("height", "Height"), ("left", "LeftMargin"), ("right", "RightMargin")):
                if k in c:
                    setattr(st, p, mm(k))
        if "scale" in c:
            if v["scale"] == "fit":
                st.ScaleToPagesX, st.ScaleToPagesY = v["wide"], v["tall"]
            else:
                st.ScaleToPagesX = st.ScaleToPagesY = 0
                st.PageScale = v["adjust"]
        for k, p in (("hcenter", "CenterHorizontally"), ("vcenter", "CenterVertically"), ("grid", "PrintGrid"), ("heads", "PrintHeaders"), ("down", "PrintDownFirst")):
            if k in c:
                setattr(st, p, v[k])
        if "comments" in c:
            st.PrintAnnotations = v["comments"] == 1
        if "draft" in c:
            st.PrintCharts = st.PrintDrawing = st.PrintObjects = not v["draft"]
        if "first" in c:
            st.FirstPageNumber = int(v["first"]) if str(v["first"]).isdigit() and int(v["first"]) else 1
        for k, w, edge, a, b in (("head", "Header", "TopMargin", "top", "header"), ("foot", "Footer", "BottomMargin", "bottom", "footer")):
            if k not in parts and a not in c:
                continue
            on = any(v[k]) or abs(v[b] - 0.5) > 0.004       # a header without text keeps its place
            if getattr(st, w + "IsOn") != on:
                setattr(st, w + "IsOn", on)
            if on:
                room = max(100, mm(a) - mm(b))
                setattr(st, edge, mm(b))
                setattr(st, w + "IsDynamicHeight", True)
                setattr(st, w + "BodyDistance", 0)
                setattr(st, w + "Height", room)
                setattr(st, w + "IsShared", True)
                h = getattr(st, "RightPage%sContent" % w)
                if k in parts or not any(v[k]):
                    for p, runs in zip(("Left", "Center", "Right"), v[k]):
                        put_section(self.doc, getattr(h, p + "Text"), runs, self.face)
                    setattr(st, "RightPage%sContent" % w, h)
            else:
                setattr(st, edge, mm(a))

    def write_ranges(self, v, c):
        sh = self.sheet
        if "area" in c:
            sh.setPrintAreas(tuple(self.address(p) for p in v["area"].lstrip("=").split(",") if p.strip()))
        if "rows" in c:
            if v["rows"]:
                sh.setTitleRows(self.address(v["rows"].lstrip("=")))
            sh.setPrintTitleRows(bool(v["rows"]))
        if "cols" in c:
            if v["cols"]:
                sh.setTitleColumns(self.address(v["cols"].lstrip("=")))
            sh.setPrintTitleColumns(bool(v["cols"]))

    def address(self, t):
        sh = self.sheet
        a = [x.strip().replace("$", "").upper() for x in t.split(":")]
        a = a * 2 if len(a) == 1 else a
        def part(x):
            m = re.fullmatch(r"([A-Z]*)(\d*)", x)
            n = 0
            for ch in m.group(1):
                n = n * 26 + ord(ch) - 64
            return (n - 1 if n else None), (int(m.group(2)) - 1 if m.group(2) else None)
        (x0, y0), (x1, y1) = part(a[0]), part(a[1])
        x0, x1 = sorted((x0, x1)) if x0 is not None else (0, sh.Columns.Count - 1)
        y0, y1 = sorted((y0, y1)) if y0 is not None else (0, sh.Rows.Count - 1)
        return sh.getCellRangeByPosition(x0, y0, x1, y1).RangeAddress


class HeaderFooter(ExcelPageSetup):
    """View > Header and Footer: the same box, that page in front"""
    tab = "Header/Footer"


TAKEN = {".uno:FormatCellDialog": FormatCells, ".uno:PageFormatDialog": ExcelPageSetup, ".uno:DesignerDialog": CellStyles, ".uno:AutoFormat": SheetFormat, ".uno:RowHeight": RowHeight,
         ".uno:ColumnWidth": ColumnWidth}
NAMES = {"StandardWidth": StandardWidth, "HeaderFooter": HeaderFooter}


def warn(ctx, frame, text):
    tk = ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.Toolkit", ctx)
    tk.createMessageBox(frame.getContainerWindow(), uno.Enum("com.sun.star.awt.MessageBoxType", "WARNINGBOX"), 1, "Microsoft Excel", text).execute()


def is_protected(frame):
    """a protected sheet: Excel greys everything here but Page Setup. LibreOffice's API would write all the same, so nothing may even open"""
    try:
        return frame.getController().ActiveSheet.isProtected()
    except Exception:
        return False                                            # Print Preview has no ActiveSheet, and only Page Setup


def take(ctx, frame, url, real):
    """the dispatch for a command in one of Excel's windows, or real"""
    what = TAKEN.get(url.Complete)
    if what is None or real is None:
        return real
    from paneless_options import show
    from paneless_word import Taken

    class Open(Taken):
        """greyed on a protected sheet, whatever LibreOffice says of its own command"""
        def open(self, url, args):
            if not is_protected(frame):
                Taken.open(self, url, args)

        def addStatusListener(self, listener, url):
            if not is_protected(frame):
                Taken.addStatusListener(self, listener, url)
                return
            e = uno.createUnoStruct("com.sun.star.frame.FeatureStateEvent")
            e.Source, e.FeatureURL, e.IsEnabled = self, url, False
            listener.statusChanged(e)

    class Table(Taken):
        """AutoFormat: LibreOffice greys it for less than three rows and columns, Excel looks for the table around the cell"""
        def open(self, url, args):
            if is_protected(frame):
                return
            r = frame.getController().getModel().CurrentSelection
            if not hasattr(r, "RangeAddress"):
                warn(ctx, frame, "That command cannot be used on multiple selections.")
                return
            a, c = r.RangeAddress, r.Spreadsheet.createCursorByRange(r)
            c.collapseToCurrentRegion()
            b = c.RangeAddress
            if (a.StartColumn, a.StartRow, b.StartColumn, b.StartRow) == (a.EndColumn, a.EndRow, b.EndColumn, b.EndRow):
                warn(ctx, frame, "Microsoft Excel cannot detect a table around the active cell.\n\nTo format a table, select at least two cells of it, and then click AutoFormat again.")
            elif not show(ctx, frame, "excel", SheetFormat):
                self.real.dispatch(url, args)

        def addStatusListener(self, listener, url):
            e = uno.createUnoStruct("com.sun.star.frame.FeatureStateEvent")
            e.Source, e.FeatureURL = self, url
            try:
                e.IsEnabled = not frame.getController().ActiveSheet.isProtected()
            except Exception:
                e.IsEnabled = False
            listener.statusChanged(e)

        def removeStatusListener(self, listener, url):
            pass
    t = (Table if what is SheetFormat else Taken if what is ExcelPageSetup else Open)(ctx, frame, what, real)
    t.app = "excel"
    return t


def by_name(ctx, frame, name):
    """paneless.office:StandardWidth and paneless.office:HeaderFooter"""
    from paneless_options import show
    m = frame.getController().getModel() if frame and frame.getController() else None
    if m is not None and m.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
        if name == "StandardWidth" and is_protected(frame):
            return
        show(ctx, frame, "excel", NAMES[name])
