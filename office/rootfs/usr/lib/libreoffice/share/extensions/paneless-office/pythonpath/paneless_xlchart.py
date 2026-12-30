# The Chart Wizard of Excel 2000 (/usr/lib/paneless/office-options/xlcharts.py), done with LibreOffice's charts.
import base64
import os
import tempfile

import uno
from com.sun.star.awt import Rectangle, Size
from com.sun.star.table import CellRangeAddress

from paneless_boxes import Step, chart_now, chart_read, chart_write, props, shape_of
from paneless_options import log
from paneless_xl import BAD, CONTENT, XBox, cells, good_name, one_ref, quoted, shown, tell_user, ref

# ---- the types of Excel: the diagram of LibreOffice, its settings, marks, what the series are
BAR, LINE, PIE, XY, AREA, RING, NET, STOCK, BUBBLE = "Bar", "Line", "Pie", "XY", "Area", "Donut", "Net", "Stock", "Bubble"
FLAT = ({}, {"Stacked": True}, {"Percent": True})
D3 = {"Dim3D": True}
DEEP = {"Dim3D": True, "Deep": True}


def solids(n, turned=False):
    s = dict(D3, SolidType=n)
    return ([(BAR, dict(s, **f)) for f in FLAT] + [(BAR, dict(s, Vertical=True, **f)) for f in FLAT] + [(BAR, dict(s, Deep=True))])


TYPES = {
    "Column": [(BAR, f) for f in FLAT] + [(BAR, dict(D3, **f)) for f in FLAT] + [(BAR, DEEP)],
    "Bar": [(BAR, dict(f, Vertical=True)) for f in FLAT] + [(BAR, dict(D3, Vertical=True, **f)) for f in FLAT],
    "Line": [(LINE, f) for f in FLAT] + [(LINE, dict(f, marks=True)) for f in FLAT] + [(LINE, DEEP)],
    "Pie": [(PIE, {}), (PIE, D3), (PIE, {"sub": 1}), (PIE, {"out": 25}), (PIE, dict(D3, out=25)), (PIE, {"sub": 2})],
    "XY (Scatter)": [(XY, {"marks": True, "Lines": False}), (XY, {"marks": True, "SplineType": 1}), (XY, {"SplineType": 1}), (XY, {"marks": True}), (XY, {})],
    "Area": [(AREA, f) for f in FLAT] + [(AREA, DEEP), (AREA, dict(D3, Stacked=True)), (AREA, dict(D3, Percent=True))],
    "Doughnut": [(RING, {}), (RING, {"out": 25})],
    "Radar": [(NET, {}), (NET, {"marks": True}), ("FilledNet", {})],
    "Surface": [None] * 4,
    "Bubble": [(BUBBLE, {}), None],
    "Stock": [(STOCK, {"roles": "hlc"}), (STOCK, {"roles": "ohlc"}), (STOCK, {"roles": "vhlc"}), (STOCK, {"roles": "vohlc"})],
    "Cylinder": solids(1), "Cone": solids(2), "Pyramid": solids(3),
}
ROLES = {"o": "values-first", "h": "values-max", "l": "values-min", "c": "values-last", "v": "values-y"}
CUSTOM = {
    "B&W Column": (BAR, {"grey": True}),
    "Columns with Depth": (BAR, dict(D3, right=False)),
    "Line - Column": (BAR, {"lines": True}),
    "Line - Column on 2 Axes": (BAR, {"lines": True, "second": True}),
    "Lines on 2 Axes": (LINE, {"marks": True, "second": True}),
    "Pie Explosion": (PIE, dict(D3, out=25, labels=True)),
    "Smooth Lines": (LINE, {"SplineType": 1}),
    "Stack of Colors": (BAR, {"Percent": True, "gap": 0}),
}
FILL = [0x9999FF, 0x993366, 0xFFFFCC, 0xCCFFFF, 0x660066, 0xFF8080, 0x0066CC, 0xCCCCFF, 0x000080, 0xFF00FF, 0xFFFF00, 0x00FFFF, 0x800080, 0x800000, 0x008080, 0x0000FF]
PEN = [0x000080, 0xFF00FF, 0xFFFF00, 0x00FFFF, 0x800080, 0x800000, 0x008080, 0x0000FF, 0x00CCFF, 0xCCFFFF, 0xCCFFCC, 0xFFFF99, 0x99CCFF, 0xFF99CC, 0xCC99FF, 0xFFCC99]
GREY = [0x000000, 0xFFFFFF, 0x808080, 0xC0C0C0, 0x333333, 0x969696]
MARKS = [1, 0, 3, 7, 10, 8, 6, 5]                              # diamond, square, triangle, x, star, circle, plus, bar: LibreOffice's numbers


def what(v):
    """(diagram, settings) of what is chosen in the first step"""
    return CUSTOM[v["custom"]] if v.get("custom") else TYPES[v["type"]][v["sub"]]


# ---- from cells to series

def is_label(c):
    """a cell that names something: text, a date, or nothing"""
    if c.Type.value in ("TEXT", "EMPTY"):
        return True
    return c.Type.value == "FORMULA" and c.FormulaResultType2 == 4


def is_date(doc, c):
    return c.Type.value == "VALUE" and doc.NumberFormats.getByKey(c.NumberFormat).Type & 2 != 0


def heads(doc, a):
    """(the first row names, the first column names) in this range"""
    sh = doc.Sheets.getByIndex(a.Sheet)
    at = sh.getCellByPosition
    w, h = a.EndColumn - a.StartColumn + 1, a.EndRow - a.StartRow + 1
    empty = at(a.StartColumn, a.StartRow).Type.value == "EMPTY" and w > 1 and h > 1
    n = min(h, 50)
    left = w > 1 and all(is_label(at(a.StartColumn, a.StartRow + i)) or is_date(doc, at(a.StartColumn, a.StartRow + i)) for i in range(1 if h > 1 else 0, n))
    top = h > 1 and all(is_label(at(a.StartColumn + j, a.StartRow)) or is_date(doc, at(a.StartColumn + j, a.StartRow)) for j in range(1 if w > 1 else 0, min(w, 50)))
    return top or empty, left or empty


def full(doc, a):
    return "=" + shown(doc, a)


def series_of(doc, areas, rows, points):
    """the series and the labels of the categories in these cells; points: the first series gives the x values (XY, bubble)"""
    a = areas[0]
    top, left = heads(doc, a)
    if len(areas) > 1:                                         # columns that do not touch: as one list, each with its own cells
        return several(doc, areas, rows, points)
    lines_, names, cat = [], [], None
    c0, r0, c1, r1 = a.StartColumn, a.StartRow, a.EndColumn, a.EndRow
    area = lambda *p: full(doc, CellRangeAddress(a.Sheet, *p))
    if rows:
        x0 = c0 + 1 if left else c0
        if top:
            cat, r0 = area(x0, r0, c1, r0), r0 + 1
        for r in range(r0, r1 + 1):
            names.append(area(c0, r, c0, r) if left else "")
            lines_.append(area(x0, r, c1, r))
    else:
        y0 = r0 + 1 if top else r0
        if left:
            cat, c0 = area(c0, y0, c0, r1), c0 + 1
        for c in range(c0, c1 + 1):
            names.append(area(c, r0, c, r0) if top else "")
            lines_.append(area(c, y0, c, r1))
    return arranged(lines_, names, cat, points)


def several(doc, areas, rows, points):
    lines_, names, cat = [], [], None
    for i, a in enumerate(areas):
        s, c = series_of(doc, [a], rows, "")
        if i == 0 and c:
            cat = c
        elif i == 0 and heads(doc, a)[0 if not rows else 1] and (a.StartColumn == a.EndColumn if not rows else a.StartRow == a.EndRow):
            cells_ = one_ref(doc, s[0]["values"], a.Sheet)
            if is_label(doc.Sheets.getByIndex(cells_.Sheet).getCellByPosition(cells_.StartColumn, cells_.StartRow)):
                cat = s[0]["values"]                           # a column of names by itself
                continue
        lines_ += [x["values"] for x in s]
        names += [x["name"] for x in s]
    return arranged(lines_, names, cat, points)


def arranged(lines_, names, cat, points):
    if points == "xy":
        if cat is None and len(lines_) > 1:
            cat, lines_, names = lines_[0], lines_[1:], names[1:]
        return [{"name": n, "values": v, "x": cat or ""} for n, v in zip(names, lines_)], cat or ""
    if points == "bubble":
        if cat is None and len(lines_) > 2:
            cat, lines_, names = lines_[0], lines_[1:], names[1:]
        return [{"name": names[i], "values": lines_[i], "x": cat or "", "size": lines_[i + 1] if i + 1 < len(lines_) else ""} for i in range(0, len(lines_), 2) if i == 0 or i + 1 < len(lines_)], cat or ""
    return [{"name": n, "values": v} for n, v in zip(names, lines_)], cat or ""


def points_of(v):
    return {XY: "xy", BUBBLE: "bubble"}.get(what(v)[0], "")


# ---- the chart

def sequence(p, text, role):
    t = text.strip().lstrip("=")
    q = p.createDataSequenceByRangeRepresentation(t) if t else None
    if q is not None:
        q.Role = role
    return q


def labelled(ctx, p, text, role, name=None):
    q = sequence(p, text, role)
    if q is None:
        return None
    s = ctx.ServiceManager.createInstanceWithContext("com.sun.star.chart2.data.LabeledDataSequence", ctx)
    s.setValues(q)
    if name:
        n = name.strip()
        if not n.startswith("="):
            n = '"%s"' % n.replace('"', '""')
        k = sequence(p, n, "label")
        if k is not None:
            s.setLabel(k)
    return s


def build(ctx, m, p, v):
    """gives the chart m the type and the series of v; p = the workbook's own source of data"""
    new = lambda n: ctx.ServiceManager.createInstanceWithContext(n, ctx)
    kind, o = what(v)
    diagram = lambda: m.getDiagram()
    m.setDiagram(m.createInstance("com.sun.star.chart.%sDiagram" % kind))
    d = diagram()
    keep = {k: x for k, x in o.items() if k[0].isupper()}
    if kind == STOCK:
        if "v" in o["roles"]:
            d.Volume = True
        if "o" in o["roles"]:
            d.UpDown = True
    if o.get("lines"):
        d.NumberOfLines = 1
    for k, x in keep.items():
        if k not in ("SplineType", "Lines", "Percent"):
            setattr(d, k, x)
    if keep.get("Percent"):
        d.Stacked = True
        d.Percent = True
    d2 = m.getFirstDiagram()
    cs = d2.getCoordinateSystems()[0]
    types = list(cs.getChartTypes())
    made = []

    def one(parts):
        s = new("com.sun.star.chart2.DataSeries")
        s.setData(tuple(x for x in parts if x is not None))
        made.append(s)
        return s
    ser = [dict(s, name=s["name"].strip() or "Series%d" % (i + 1)) for i, s in enumerate(v["series"])]      # else LibreOffice writes "Column D"
    if kind == STOCK:
        roles = o["roles"]
        parts = [labelled(ctx, p, s["values"], ROLES[r], s["name"]) for r, s in zip(roles, ser)]
        if roles[0] == "v":
            types[0].setDataSeries((one(parts[:1]),))
            parts = parts[1:]
        types[-1].setDataSeries((one(parts),))
        if roles[0] == "v":
            made[-1].AttachedAxisIndex = 1
    elif kind in (XY, BUBBLE):
        out = []
        for s in ser:
            q = [labelled(ctx, p, s["x"], "values-x") if s.get("x") else None, labelled(ctx, p, s["values"], "values-y", s["name"] if kind == XY else None)]
            if kind == BUBBLE:
                q.append(labelled(ctx, p, s["size"], "values-size", s["name"]) if s.get("size") else None)
            out.append(one(q))
        types[0].setDataSeries(tuple(out))
    else:
        out = [one([labelled(ctx, p, s["values"], "values-y", s["name"])]) for s in (ser[:1] if kind == PIE else ser)]
        if o.get("lines") and len(types) > 1:
            n = max(1, (len(out) + 1) // 2)
            types[0].setDataSeries(tuple(out[:n]))
            types[1].setDataSeries(tuple(out[n:]))
        else:
            types[0].setDataSeries(tuple(out))
    if kind not in (XY, BUBBLE):
        ax = cs.getAxisByDimension(0, 0)
        if ax is not None:
            sd = ax.getScaleData()
            sd.Categories = labelled(ctx, p, v["cats"], "categories") if v.get("cats") else None
            ax.setScaleData(sd)
    d = diagram()
    for k, x in keep.items():
        setattr(d, k, x)
    if keep.get("Dim3D") and kind == BAR and o.get("right", True):
        d.RightAngledAxes = True
    if "sub" in o:
        t = d2.getCoordinateSystems()[0].getChartTypes()[0]
        t.SubPieType = uno.Enum("com.sun.star.chart2.PieChartSubType", ("NONE", "PIE", "BAR")[o["sub"]])
    if o.get("out"):
        for s in made:
            s.Offset = o["out"] / 100
    if o.get("labels"):
        d.DataCaption = 2
    dress(m, kind, o, made)
    m.HasMainTitle = False
    m.HasLegend = True
    return d


def dress(m, kind, o, made):
    """the colours of a new chart of Excel 2000"""
    solid, none, line = (uno.Enum("com.sun.star.drawing.FillStyle", "SOLID"), uno.Enum("com.sun.star.drawing.LineStyle", "NONE"), uno.Enum("com.sun.star.drawing.LineStyle", "SOLID"))
    lines_ = kind in (LINE, XY, NET) and not o.get("Dim3D")
    n_col = len(made)
    for i, s in enumerate(made):
        pen = lines_ or o.get("lines") and i >= max(1, (n_col + 1) // 2)
        table = GREY if o.get("grey") else PEN if pen or kind == STOCK else FILL
        s.Color = table[i % len(table)]
        if pen:
            s.LineStyle = none if o.get("Lines") is False else line
            s.LineWidth = 26
            q = s.Symbol
            if o.get("marks") or o.get("lines"):
                q.Style = uno.Enum("com.sun.star.chart2.SymbolStyle", "STANDARD")
                q.StandardSymbol, q.Size = MARKS[i % len(MARKS)], Size(180, 180)
                q.FillColor = q.BorderColor = table[i % len(table)]
            else:
                q.Style = uno.Enum("com.sun.star.chart2.SymbolStyle", "NONE")
            s.Symbol = q
        elif kind == STOCK:
            s.Color = 0x9999FF if n_col > 1 and i == 0 else 0
        else:
            s.BorderStyle, s.BorderColor, s.BorderWidth = line, 0, 0
        if kind in (PIE, RING):
            count = len(s.getDataSequences()[0].getValues().getData())
            for k in range(count):
                s.getDataPointByIndex(k).Color = FILL[k % len(FILL)]
        if o.get("second") and i >= max(1, (n_col + 1) // 2):
            s.AttachedAxisIndex = 1
    d = m.getDiagram()
    if o.get("second"):
        d.HasSecondaryYAxis = True
    if "gap" in o:
        d.YAxis.GapWidth = o["gap"]
    if kind == BAR and "gap" not in o:
        d.YAxis.GapWidth = 150
    if kind not in (PIE, RING, NET, "FilledNet"):
        w = d.Wall
        w.FillStyle, w.FillColor = solid, 0xC0C0C0
        w.LineStyle, w.LineColor = line, 0x808080
        for has, get in (("HasXAxis", "XAxis"), ("HasYAxis", "YAxis")):
            if getattr(d, has):
                ax = getattr(d, get)
                ax.LineStyle, ax.LineColor, ax.CharFontName, ax.CharHeight, ax.CharColor = line, 0, "Arial", 10.0, 0
        d.HasYAxisGrid, d.HasXAxisGrid = True, False
        g = d.YMainGrid
        g.LineStyle, g.LineColor, g.LineWidth = line, 0, 0
    m.HasLegend = True
    l = m.Legend
    l.FillStyle, l.FillColor, l.LineStyle, l.LineColor, l.CharFontName, l.CharHeight = solid, 0xFFFFFF, line, 0, "Arial", 10.0
    a = m.Area
    a.FillStyle, a.FillColor, a.LineStyle, a.LineColor = solid, 0xFFFFFF, line, 0


def picture_of(ctx, m, w=10000, h=6000):
    """the chart as a PNG in base64"""
    new = lambda n: ctx.ServiceManager.createInstanceWithContext(n, ctx)
    m.setVisualAreaSize(1, Size(w, h))
    r = m.getPreferredVisualRepresentation(1)
    s = new("com.sun.star.io.SequenceInputStream")
    s.initialize((r.Data,))
    g = new("com.sun.star.graphic.GraphicProvider")
    with tempfile.TemporaryDirectory(dir=os.environ.get("XDG_RUNTIME_DIR")) as d:
        f = os.path.join(d, "chart.png")
        g.storeGraphic(g.queryGraphic(props(InputStream=s)), props(URL=uno.systemPathToFileUrl(f), MimeType="image/png"))
        with open(f, "rb") as p:
            return base64.b64encode(p.read()).decode()


def sample(ctx, doc):
    """an empty chart outside of the workbook that reads the workbook's cells"""
    m = ctx.ServiceManager.createInstanceWithContext("com.sun.star.chart2.ChartDocument", ctx)
    m.createDefaultChart()
    p = doc.createInstance("com.sun.star.chart2.data.DataProvider")
    m.attachDataProvider(p)
    m.attachNumberFormatsSupplier(doc)
    return m, p


# ---- the boxes

STOCKS = {"hlc": "high, low, close", "ohlc": "open, high, low, close", "vhlc": "volume traded, high, low, close", "vohlc": "volume traded, open, high, low, close"}


def pieces(text):
    """=Sheet1!$A$1:$A$5,Sheet1!$C$1:$C$5 and =(...) in their parts"""
    from paneless_xl import split
    t = text.strip().lstrip("=").strip()
    if t.startswith("(") and t.endswith(")"):
        t = t[1:-1]
    return [x for x in split(t) if x.strip()]


class ChartWizard(XBox):
    many = True
    model = None

    def values(self):
        try:
            a = self.look()
            one = len(self.ranges) == 1 and (a.StartColumn, a.StartRow) == (a.EndColumn, a.EndRow)
            areas = [self.region()] if one else [self.used(r) for r in self.ranges]
        except ValueError:                                     # a picture or a chart is chosen
            areas, self.sheet = [], self.ctrl.ActiveSheet.RangeAddress.Sheet
            self.sh = self.doc.Sheets.getByIndex(self.sheet)
        if self.sh.isProtected():
            raise ValueError("protected")
        areas = [r for r in areas if cells(self.doc, r).queryContentCells(CONTENT).RangeAddresses]
        names = list(self.doc.Sheets.ElementNames)
        n = 1
        while "chart%d" % n in [x.lower() for x in names]:
            n += 1
        v = {"type": "Column", "sub": 0, "custom": None, "range": "=" + ",".join(full(self.doc, r)[1:] for r in areas) if areas else "", "rows": False, "own": False, "options": {},
             "where": "in", "new": "Chart%d" % n, "sheet": self.sh.Name}
        if areas:                                              # more rows than columns: the series stand in the columns
            r = areas[0]
            v["rows"] = sum(x.EndColumn - x.StartColumn + 1 for x in areas) >= r.EndRow - r.StartRow + 1 if len(areas) == 1 else r.EndRow == r.StartRow
        got = self.asked({"v": dict(v, series=[], cats="", points=""), "what": "range"})
        v.update(series=got["series"] or [], cats=got["cats"], points=got["points"])
        for s, t in zip(v["series"], got["says"]):
            s["says"] = t
        return {"values": {}, "v": v, "picture": got["picture"], "options": got["options"], "sheets": [x for x in names if self.doc.Sheets.getByName(x).IsVisible], "names": names}

    def areas(self, text):
        out = [one_ref(self.doc, x, self.sheet) for x in pieces(text)]
        return None if None in out else out

    def asked(self, q):
        """how the chart would look with these values; the series, when the range or the kind has changed"""
        v = q["v"]
        out = {"series": None, "cats": v["cats"], "options": None, "picture": "", "bad": ""}
        out["points"] = points_of(v)
        if q["what"] == "range" or out["points"] != v["points"] and not v["own"]:
            a = self.areas(v["range"])
            if a:
                a = [self.used(x) for x in a]
                out["series"], out["cats"] = series_of(self.doc, a, v["rows"], out["points"])
            elif a is None:
                out["bad"] = "range"
            else:
                out["series"], out["cats"] = [], ""
        w = dict(v, points=out["points"])
        if out["series"] is not None:
            w.update(series=out["series"], cats=out["cats"])
        out["says"] = [self.named(s, i) for i, s in enumerate(w["series"])]
        if not out["bad"] and w["series"] and not self.stock(w):
            try:
                if self.model is None:
                    self.model = sample(self.ctx, self.doc)
                build(self.ctx, *self.model, w)
                self.finish(self.model[0], w)
                out["options"] = dict(chart_read(self.model[0]))
                out["picture"] = picture_of(self.ctx, self.model[0], *self.proportion(w))
            except Exception as e:
                log("chart sample", type(e).__name__, e)
        return out

    def proportion(self, _v):
        r = self.place(self.sh)
        return r.Width, r.Height

    def finish(self, m, v):
        """titles, axes, legend...: what was changed on the third page; a chart of one series has its name as title, as in Excel"""
        if len(v["series"]) == 1 or what(v)[0] == PIE:
            t = self.named(v["series"][0], -1)
            if t:
                m.HasMainTitle = True
                m.Title.String = t
        if what(v)[0] not in (PIE, RING) and len(v["series"]) == 1 and not v["series"][0]["name"]:
            m.HasMainTitle = False
        if v["options"]:
            chart_write(self.ctx, m, {k: x for k, x in v["options"].items() if k != "kind"})
        for has, get, size_ in (("HasMainTitle", "Title", 12.0),):
            if getattr(m, has):
                t = getattr(m, get)
                t.CharFontName, t.CharHeight, t.CharWeight = "Arial", size_, 150.0
        d = m.Diagram
        for has, get in (("HasXAxisTitle", "XAxisTitle"), ("HasYAxisTitle", "YAxisTitle"), ("HasZAxisTitle", "ZAxisTitle"), ("HasSecondaryYAxisTitle", "SecondYAxisTitle")):
            try:
                if getattr(d, has):
                    t = getattr(d, get)
                    t.CharFontName, t.CharHeight, t.CharWeight = "Arial", 10.0, 150.0
            except Exception:
                pass

    def named(self, s, i):
        t = s["name"].strip()
        a = one_ref(self.doc, t, self.sheet) if t.startswith("=") else None
        if a is not None:
            t = cells(self.doc, a).getCellByPosition(0, 0).String
        elif t.startswith('="'):
            t = t[2:].rstrip('"')
        return t or ("Series%d" % (i + 1) if i >= 0 else "")

    def stock(self, v):
        """None, or what a stock chart misses"""
        o = what(v)[1]
        if what(v)[0] != STOCK or len(v["series"]) >= len(o["roles"]):
            return None
        return ("To create this stock chart, arrange the data on your sheet in this order:\n\n%s\n\nUse dates or stock names as labels." % STOCKS[o["roles"]])

    def check(self, v):
        if v["range"].strip() and not v["own"] and not self.areas(v["range"]):
            return {"key": "range", "text": BAD}
        if not v["series"]:
            return {"key": "range", "text": "There is no data for the chart. Select the cells that contain it, or add a series."}
        for s in v["series"]:
            for k in ("values", "x", "size"):
                if s.get(k, "").strip() or k == "values":
                    if one_ref(self.doc, s.get(k, ""), self.sheet) is None:
                        return {"key": k, "text": BAD}
            if s["name"].strip().startswith("=") and not s["name"].strip().startswith('="') and one_ref(self.doc, s["name"], self.sheet) is None:
                return {"key": "name", "text": BAD}
        if v["cats"].strip() and not v["points"] and one_ref(self.doc, v["cats"], self.sheet) is None:
            return {"key": "cats", "text": BAD}
        if self.stock(v):
            return {"key": None, "text": self.stock(v)}
        return None

    def place(self, sheet, all_=False):
        """in the middle of what is seen, half as wide and as high; a sheet of its own: the whole window"""
        w = self.ctrl.getVisibleRange()
        r = sheet.getCellRangeByPosition(w.StartColumn, w.StartRow, max(w.StartColumn, w.EndColumn - 1), max(w.StartRow, w.EndRow - 1))
        p, z = r.Position, r.Size
        return Rectangle(0, 0, z.Width, z.Height) if all_ else Rectangle(p.X + z.Width // 4, p.Y + z.Height // 4, max(6000, z.Width // 2), max(4000, z.Height // 2))

    def done(self, v):
        doc, ctrl = self.doc, self.ctrl
        new = v["where"] == "new"
        where = self.place(self.sh, new)
        here = self.sh.Name
        a = [self.used(x) for x in self.areas(v["range"]) or []]

        def work():
            if new:
                doc.Sheets.insertNewByName(v["new"], self.sheet)
            sheet = doc.Sheets.getByName(v["new"] if new else v["sheet"])
            if a and new:                                      # the sheets behind the new one have moved on
                for x in a:
                    x.Sheet += x.Sheet >= self.sheet
            ctrl.setActiveSheet(sheet)
            charts, page = sheet.Charts, sheet.DrawPage
            seen = [page.getByIndex(i).Name for i in range(page.Count)]
            n = k = 1
            while "Chart %d" % n in seen:
                n += 1
            used = [x for s in map(doc.Sheets.getByIndex, range(doc.Sheets.Count)) for x in s.Charts.ElementNames]
            while "Object_%d" % k in used:                     # LibreOffice wants a name that no sheet has; it is not seen
                k += 1
            inner = "Object_%d" % k
            charts.addNewByName(inner, where, tuple(a), False, False)
            m = charts.getByName(inner).EmbeddedObject
            p = m.getDataProvider()
            if p is None:
                p = doc.createInstance("com.sun.star.chart2.data.DataProvider")
                m.attachDataProvider(p)
            m.lockControllers()
            try:
                build(self.ctx, m, p, v)
                self.finish(m, v)
            finally:
                m.unlockControllers()
            m.setModified(True)
            shape = shape_of(sheet, inner)
            shape.Name = "Chart %d" % n
            if v["where"] != "new":                            # Excel's "Move and size with cells"
                from paneless_xlformat import cell_under
                at, z = shape.Position, shape.Size
                shape.Anchor, shape.ResizeWithCell = cell_under(sheet, shape), True
                shape.Position, shape.Size = at, z
            ctrl.select(shape)
        try:
            self.step("Insert Chart", work)
        except Exception:
            doc.UndoManager.undo()                             # no half chart stays
            raise

    def closed(self):
        if self.model is not None:
            try:
                self.model[0].close(True)
            except Exception:
                pass
            self.model = None
        super().closed()


# ---- the type and the cells of a chart that is there already

PARTS = (("Title", "HasMainTitle"), ("Legend", "HasLegend"), ("Area", None))
IN_DIAGRAM = (("Wall", None), ("XAxis", "HasXAxis"), ("YAxis", "HasYAxis"), ("ZAxis", "HasZAxis"), ("YMainGrid", "HasYAxisGrid"), ("XMainGrid", "HasXAxisGrid"),
              ("XAxisTitle", "HasXAxisTitle"), ("YAxisTitle", "HasYAxisTitle"))


def looks(m):
    """how the parts of the chart are drawn: {part: {property: value}}"""
    out = {}
    for o, parts in ((m, PARTS), (m.getDiagram(), IN_DIAGRAM)):
        for name, has in parts:
            try:
                if has is None or getattr(o, has):
                    x = getattr(o, name)
                    out[name] = {p.Name: x.getPropertyValue(p.Name) for p in x.PropertySetInfo.Properties
                                 if p.Name.startswith(("Fill", "Line", "CharFontName", "CharHeight", "CharWeight", "CharPosture", "CharColor", "CharUnderline")) and not p.Name.endswith(("ComplexColor", "Name")) or p.Name == "CharFontName"}
            except Exception:
                pass
    return out


def give_looks(m, was):
    for o, parts in ((m, PARTS), (m.getDiagram(), IN_DIAGRAM)):
        for name, has in parts:
            try:
                if name in was and (has is None or getattr(o, has)):
                    x = getattr(o, name)
                    for k, v in was[name].items():
                        try:
                            if x.getPropertyValue(k) != v:
                                x.setPropertyValue(k, v)
                        except Exception:
                            pass
            except Exception:
                pass


def chart_types(m):
    return [t for cs in m.getFirstDiagram().getCoordinateSystems() for t in cs.getChartTypes()]


def read_back(doc, m):
    """the type and the series of a chart, as the wizard writes them; an exception: a kind of chart that it does not know"""
    d, types = m.getDiagram(), chart_types(m)
    kind = d.getDiagramType().rpartition(".")[2][:-7]
    ser = [s for t in types for s in t.getDataSeries()]
    get = lambda k: getattr(d, k, False)
    solid = get("Dim3D") and kind == BAR and get("SolidType") or 0
    group = {BAR: {1: "Cylinder", 2: "Cone", 3: "Pyramid"}.get(solid) or ("Bar" if get("Vertical") else "Column"), LINE: "Line", PIE: "Pie", XY: "XY (Scatter)", AREA: "Area", RING: "Doughnut",
             NET: "Radar", "FilledNet": "Radar", BUBBLE: "Bubble", STOCK: "Stock"}[kind]
    marks = any(s.Symbol.Style.value != "NONE" for s in ser) if kind in (LINE, XY, NET) else False
    out = max([getattr(s, "Offset", 0) or 0 for s in ser] or [0]) > 0
    now = {"marks": marks, "out": out, "Dim3D": bool(get("Dim3D")), "Deep": bool(get("Deep")), "Vertical": bool(get("Vertical")), "Percent": bool(get("Percent")),
           "Stacked": bool(get("Stacked")) and not get("Percent"), "SplineType": bool(get("SplineType")), "Lines": True if kind != XY else bool(ser) and ser[0].LineStyle.value != "NONE"}
    now["sub"] = {"PIE": 1, "BAR": 2}.get(types[0].SubPieType.value, 0) if kind == PIE else 0
    roles = ("v" if get("Volume") else "") + ("o" if get("UpDown") else "") + "hlc"
    custom = "Line - Column" + (" on 2 Axes" if get("HasSecondaryYAxis") else "") if kind == BAR and len(types) > 1 else None

    def fits(x):
        if x is None or x[0] != kind:
            return False
        o = x[1]
        if kind == STOCK:
            return o["roles"] == roles
        return all((bool(o.get(k, k == "Lines")) if k != "sub" else o.get(k, 0)) == v for k, v in now.items() if k != "Deep" or now["Dim3D"])
    sub = next((i for i, x in enumerate(TYPES[group]) if fits(x)), 0)
    series, cats = [], ""

    def text_of(q):
        if q is None:
            return ""
        t = q.getSourceRangeRepresentation()
        if not t or t.startswith('"'):
            return t.strip('"').replace('""', '"')
        return "=" + t.replace("$", "$")
    for s in ser:
        parts = {q.getValues().Role: q for q in s.getDataSequences() if q.getValues() is not None}
        if kind == STOCK:
            for r in ("values-y",) if "values-y" in parts else [ROLES[x] for x in roles if x != "v"]:
                q = parts[r]
                series.append({"name": text_of(q.getLabel()), "values": text_of(q.getValues())})
            continue
        q = parts.get("values-y")
        big = parts.get("values-size")
        x = {"name": text_of((big or q).getLabel()) if q or big else "", "values": text_of(q.getValues()) if q else ""}
        if kind in (XY, BUBBLE):
            x["x"] = text_of(parts["values-x"].getValues()) if "values-x" in parts else ""
        if kind == BUBBLE:
            x["size"] = text_of(big.getValues()) if big else ""
        series.append(x)
    for i, s in enumerate(series):
        if s["name"] == "Series%d" % (i + 1):
            s["name"] = ""
    if kind not in (XY, BUBBLE):
        ax = m.getFirstDiagram().getCoordinateSystems()[0].getAxisByDimension(0, 0)
        c = ax.getScaleData().Categories if ax is not None else None
        cats = text_of(c.getValues()) if c is not None else ""
    return {"type": group, "sub": sub, "custom": custom, "series": series, "cats": cats}


class ChartType(ChartWizard):
    title = "Chart Type"

    def values(self):
        self.model_ = m = chart_now(self.ctx)[2]
        self.sheet = self.ctrl.ActiveSheet.RangeAddress.Sheet
        self.sh = self.doc.Sheets.getByIndex(self.sheet)
        v = {"range": "", "rows": False, "own": True, "options": {}, "where": "in", "new": "", "sheet": self.sh.Name}
        v.update(read_back(self.doc, m))
        if not v["series"] or any(not s["values"] for s in v["series"]):
            raise ValueError("a chart with data of its own")
        v["points"] = points_of(v)
        self.was, self.looks = dict(v, series=[dict(s) for s in v["series"]]), looks(m)
        self.colours = [s.Color for t in chart_types(m) for s in t.getDataSeries()]
        v["options"] = {k: x for k, x in chart_read(m).items() if k != "kind"}
        a = [one_ref(self.doc, s[k], self.sheet) for s in v["series"] for k in s if s[k].startswith("=")] + [one_ref(self.doc, v["cats"], self.sheet)]
        a = [x for x in a if x is not None]
        if a and all(x.Sheet == a[0].Sheet for x in a):        # the cells as one range, when the series are what the wizard would find in it
            r = CellRangeAddress(a[0].Sheet, min(x.StartColumn for x in a), min(x.StartRow for x in a), max(x.EndColumn for x in a), max(x.EndRow for x in a))
            bare = lambda ss: [{k: s.get(k, "") for k in ("name", "values", "x", "size")} for s in ss]
            for rows in (False, True):
                ser, cats = series_of(self.doc, [r], rows, v["points"])
                if bare(ser) == bare(v["series"]) and (cats == v["cats"] or v["points"]):
                    v.update(range=full(self.doc, r), rows=rows, own=False)
        got = self.asked({"v": v, "what": ""})
        for s, t in zip(v["series"], got["says"]):
            s["says"] = t
        return {"values": {}, "v": v, "picture": got["picture"], "options": got["options"], "sheets": [], "names": []}

    def proportion(self, _v):
        z = self.model_.getVisualAreaSize(1)
        return z.Width, z.Height

    def finish(self, m, v):
        """what the chart had, it keeps, as far as the new type has it"""
        m.HasMainTitle = False
        o = dict(v["options"])
        if (what(v)[0] in (PIE, RING)) != (what(self.was)[0] in (PIE, RING)):
            o = {k: x for k, x in o.items() if k in ("title", "legend", "place")}
        elif self.was["type"] != v["type"]:
            o.pop("table", None); o.pop("tablekeys", None)
        chart_write(self.ctx, m, o)
        give_looks(m, self.looks)
        if self.was["custom"] == v["custom"] and what(v)[0] not in (PIE, RING) and (self.was["type"] == v["type"] or {self.was["type"], v["type"]} <= {"Column", "Bar", "Cylinder", "Cone", "Pyramid", "Area"}):
            for s, c in zip([s for t in chart_types(m) for s in t.getDataSeries()], self.colours):
                if s.Color != c:
                    s.Color = c

    def done(self, v):
        m = self.model_
        bare = lambda v: ({k: v[k] for k in ("type", "sub", "custom", "cats")}, [{k: x for k, x in s.items() if k != "says"} for s in v["series"]])
        if bare(v) == bare(self.was):
            return
        before = m.getFirstDiagram().createClone()
        m.lockControllers()
        try:
            build(self.ctx, m, m.getDataProvider(), v)
            self.finish(m, v)
        finally:
            m.unlockControllers()
        after = m.getFirstDiagram().createClone()

        def put(d):
            m.setFirstDiagram(d.createClone())
        try:
            m.UndoManager.addUndoAction(Step(self.title, lambda: put(before), lambda: put(after)))
        except Exception as e:
            log("chart undo", type(e).__name__, e)


class SourceData(ChartType):
    title = "Source Data"
