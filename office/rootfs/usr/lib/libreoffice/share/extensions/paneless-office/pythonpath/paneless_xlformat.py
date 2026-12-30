# Excel's format boxes for the parts of a chart (/usr/lib/paneless/office-options/xlformat.py): Format Axis, Data Series, Chart Area ...
import re

import uno
import unohelper
from com.sun.star.awt import Size
from com.sun.star.frame import XFrameActionListener
from com.sun.star.lang import Locale

from paneless_boxes import Step, chart_now, open_chart, shape_of
from paneless_options import log, show
from paneless_xl import Instead, Own, XBox
from paneless_xlchart import BAR, BUBBLE, FILL, LINE, MARKS, NET, PEN, PIE, RING, STOCK, XY, chart_types

SOLID, NONE, DASH = (uno.Enum("com.sun.star.drawing.LineStyle", x) for x in ("SOLID", "NONE", "DASH"))
FULL, EMPTY = (uno.Enum("com.sun.star.drawing.FillStyle", x) for x in ("SOLID", "NONE"))
BOLD, ITALIC = 150.0, uno.Enum("com.sun.star.awt.FontSlant", "ITALIC")
UPRIGHT = uno.Enum("com.sun.star.awt.FontSlant", "NONE")
WEIGHTS = (0, 26, 53, 79)                                       # hairline, thin, medium, thick in 1/100 mm
# name: Dots, DotLen, Dashes, DashLen, Distance
DASHES = {"dashes": (0, 0, 1, 150, 75), "dots": (1, 30, 0, 0, 50), "dashdot": (1, 30, 1, 150, 75), "dashdotdot": (2, 30, 1, 150, 75)}
US = Locale("en", "US", "")
AXES = {(0, 0): "XAxis", (1, 0): "YAxis", (2, 0): "ZAxis", (0, 1): "SecondaryXAxis", (1, 1): "SecondaryYAxis"}
TITLES = {(0, 0): "XAxisTitle", (1, 0): "YAxisTitle", (2, 0): "ZAxisTitle", (0, 1): "SecondXAxisTitle", (1, 1): "SecondYAxisTitle"}
NAMES = {0: "Category", 1: "Value", 2: "Series"}
ERRORS = {0: "none", 2: "deviation", 3: "fixed", 4: "percent", 6: "error", 7: "custom"}


def number_in(cid, name):
    a = re.search(r"\b%s=(\d+)(?:,(\d+))?" % name, cid)
    return (int(a[1]), int(a[2] or 0)) if a else None


def kind_of(m):
    return m.getDiagram().getDiagramType().rpartition(".")[2][:-7]


class Part:
    """what is chosen in the chart: .o has its properties, .what says what it is"""
    def __init__(self, m, cid):
        self.m, self.cid = m, cid
        d, last = m.getDiagram(), cid.rpartition("/")[2].rpartition(":")[2].partition("=")[0]
        self.axis, self.series, self.point = number_in(cid, "Axis"), number_in(cid, "Series"), number_in(cid, "Point")
        flat = cid.rpartition("/")[2]
        self.kind = kind_of(m)
        self.auto_line, self.auto_fill = 0, 0xFFFFFF
        if last == "Page":
            self.what, self.title, self.o = "area", "Chart Area", m.Area
        elif last == "Title":
            self.what, self.title = "title", "Chart Title" if self.axis is None else "Axis Title"
            self.o = m.Title if self.axis is None else getattr(d, TITLES[self.axis])
        elif last == "Legend":
            self.what, self.title, self.o = "legend", "Legend", m.Legend
        elif last in ("Grid", "SubGrid"):
            self.what, self.title = "grid", "Gridlines"
            self.o = getattr(d, "XYZ"[self.axis[0]] + ("MainGrid" if last == "Grid" else "HelpGrid"))
        elif last == "Axis":
            self.what, self.title, self.o = "axis", "Axis", getattr(d, AXES[self.axis])
        elif last == "DiagramFloor":
            self.what, self.title, self.o = "wall", "Floor", d.Floor
        elif last == "DiagramWall" or re.fullmatch(r"D=\d+", flat):
            self.what, self.title, self.o = "wall", "Walls" if getattr(d, "Dim3D", False) else "Plot Area", d.Wall
            self.auto_line, self.auto_fill = 0x808080, 0xC0C0C0
        elif last in ("Series", "Point"):
            t = chart_types(m)[number_in(cid, "CT")[0]]
            before = [s for x in chart_types(m) for s in x.getDataSeries()]
            self.ser = t.getDataSeries()[self.series[0]]
            self.place = next(i for i, s in enumerate(before) if s == self.ser)
            self.what, self.title, self.o = "series", "Data Series", self.ser
            i = self.place
            if last == "Point":
                self.title, self.o = "Data Point", self.ser.getDataPointByIndex(self.point[0])
                if self.kind in (PIE, RING):
                    i = self.point[0]
            self.type = t
            name = t.getChartType()
            self.pen = name.endswith(("LineChartType", "ScatterChartType")) or name.endswith("NetChartType") and not name.endswith("FilledNetChartType")
            if name.endswith("CandleStickChartType"):
                raise ValueError("a series of a stock chart")
            self.pen = self.pen and not getattr(d, "Dim3D", False)
            self.auto_line, self.auto_fill = (PEN if self.pen else [0] * 16)[i % 16], FILL[i % 16]
        else:
            raise ValueError("a part without a box of ours: " + last)

    # -- lines and grounds; a series names its frame "Border...", and its own line has the colour of the series
    def names(self):
        if self.what == "series" and not self.pen:
            return "BorderStyle", "BorderColor", "BorderWidth", "BorderDashName"
        return "LineStyle", "Color" if self.what == "series" else "LineColor", "LineWidth", "LineDashName"

    def line(self):
        style, c, w, dash = (getattr(self.o, x) for x in self.names())
        style, c, w = style or NONE, self.auto_line if c is None else c, w or 0       # the title of an axis has none of them as long as nobody gave it one
        name = "solid" if style.value != "DASH" else dash[6:] if dash and dash[6:] in DASHES else "dashes"
        weight = min(range(4), key=lambda i: abs(WEIGHTS[i] - w))
        auto = style.value == "SOLID" and c == self.auto_line and weight == (1 if self.what == "series" and self.pen else 0)
        return {"mode": "none" if style.value == "NONE" else "auto" if auto and self.what != "title" else "custom", "style": name, "color": c, "weight": weight}

    def set_line(self, v):
        n = self.names()
        if v["mode"] == "none":
            setattr(self.o, n[0], NONE)
            return
        auto = v["mode"] == "auto"
        style = "solid" if auto else v["style"]
        if style != "solid":
            table = self.m.createInstance("com.sun.star.drawing.DashTable")
            if not table.hasByName("Excel " + style):
                x = uno.createUnoStruct("com.sun.star.drawing.LineDash")
                x.Style = uno.Enum("com.sun.star.drawing.DashStyle", "RECT")
                x.Dots, x.DotLen, x.Dashes, x.DashLen, x.Distance = DASHES[style]
                table.insertByName("Excel " + style, x)
            setattr(self.o, n[3], "Excel " + style)
        setattr(self.o, n[1], self.auto_line if auto or v["color"] is None else v["color"])
        setattr(self.o, n[2], WEIGHTS[(1 if self.what == "series" and self.pen else 0) if auto else v["weight"]])
        setattr(self.o, n[0], SOLID if style == "solid" else DASH)

    def fill(self):
        c = self.o.Color if self.what == "series" else self.o.FillColor
        s = self.o.FillStyle.value if self.o.FillStyle else "NONE"
        c = self.auto_fill if c is None else c
        return {"mode": "none" if s == "NONE" else "auto" if s == "SOLID" and c == self.auto_fill and self.what != "title" else "custom", "color": c}

    def set_fill(self, v):
        if v["mode"] == "none":
            self.o.FillStyle = EMPTY
            return
        setattr(self.o, "Color" if self.what == "series" else "FillColor", self.auto_fill if v["mode"] == "auto" else v["color"])
        self.o.FillStyle = FULL

    def marker(self):
        q = self.o.Symbol
        i, auto = q.StandardSymbol, MARKS[self.place % len(MARKS)]
        plain = q.Style.value in ("STANDARD", "AUTO")
        points = round(q.Size.Width / 35.28)
        same = q.FillColor == q.BorderColor == self.auto_line and points == 5 and (i == auto or q.Style.value == "AUTO")
        return {"mode": "none" if q.Style.value == "NONE" else "auto" if plain and same else "custom", "style": i if plain else auto, "front": q.BorderColor, "back": q.FillColor, "size": points or 5}

    def set_marker(self, v):
        q = self.o.Symbol
        if v["mode"] == "none":
            q.Style = uno.Enum("com.sun.star.chart2.SymbolStyle", "NONE")
        else:
            auto = v["mode"] == "auto"
            q.Style = uno.Enum("com.sun.star.chart2.SymbolStyle", "STANDARD")
            q.StandardSymbol = MARKS[self.place % len(MARKS)] if auto else v["style"]
            w = round((5 if auto else v["size"]) * 35.28)
            q.Size = Size(w, w)
            q.BorderColor = self.auto_line if auto or v["front"] is None else v["front"]
            q.FillColor = self.auto_line if auto or v["back"] is None else v["back"]
        self.o.Symbol = q


# ---- letters

def font_of(objects):
    """the letters of these parts; what is not the same in all of them is None"""
    def one(o):
        return {"name": o.CharFontName, "size": round(o.CharHeight, 1), "bold": o.CharWeight > 120, "italic": o.CharPosture.value in ("ITALIC", "OBLIQUE"),
                "line": {0: 0, 1: 1, 2: 2}.get(o.CharUnderline, 1), "color": max(0, o.CharColor), "strike": o.CharStrikeout not in (0, 3)}
    all_ = [one(o) for o in objects]
    return {k: all_[0][k] if all(x[k] == all_[0][k] for x in all_) else None for k in all_[0]}


def set_font(objects, v, was):
    for o in objects:
        for k, x in v.items():
            if x is None or was.get(k) == x:
                continue
            if k == "name":
                o.CharFontName = x
            elif k == "size":
                o.CharHeight = float(x)
            elif k == "bold":
                o.CharWeight = BOLD if x else 100.0
            elif k == "italic":
                o.CharPosture = ITALIC if x else UPRIGHT
            elif k == "line":
                o.CharUnderline = x
            elif k == "color":
                o.CharColor = x
            elif k == "strike":
                o.CharStrikeout = 1 if x else 0


def writing(m):
    """every part of the chart that has letters"""
    d, out = m.getDiagram(), []
    if m.HasMainTitle:
        out.append(m.Title)
    if m.HasLegend:
        out.append(m.Legend)
    for has, name in (("HasXAxis", "XAxis"), ("HasYAxis", "YAxis"), ("HasZAxis", "ZAxis"), ("HasSecondaryXAxis", "SecondaryXAxis"), ("HasSecondaryYAxis", "SecondaryYAxis"),
                      ("HasXAxisTitle", "XAxisTitle"), ("HasYAxisTitle", "YAxisTitle"), ("HasZAxisTitle", "ZAxisTitle")):
        try:
            if getattr(d, has):
                out.append(getattr(d, name))
        except Exception:
            pass
    return out + [s for t in chart_types(m) for s in t.getDataSeries()]


# ---- Undo: the diagram as a whole, and what lies outside it

def state(m):
    out = {}
    for name in ["Area"] + (["Title"] if m.HasMainTitle else []):
        o = getattr(m, name)
        out[name] = {p.Name: o.getPropertyValue(p.Name) for p in o.PropertySetInfo.Properties
                     if p.Name.startswith(("Fill", "Line", "Char", "TextRotation")) and "Complex" not in p.Name and "Bitmap" not in p.Name and "Gradient" not in p.Name and "Hatch" not in p.Name and not p.Name.startswith("Chart")}
    return m.getFirstDiagram().createClone(), out


def put(m, s):
    m.lockControllers()
    try:
        m.setFirstDiagram(s[0].createClone())
        for name, props in s[1].items():
            o = getattr(m, name)
            for k, v in props.items():
                try:
                    if o.getPropertyValue(k) != v:
                        o.setPropertyValue(k, v)
                except Exception:
                    pass
    finally:
        m.unlockControllers()


class ChartFormat(XBox):
    """the box for the part that is chosen"""
    page = ""

    def values(self):
        self.model_ = m = chart_now(self.ctx)[2]
        cid = m.getCurrentController().getSelection()
        if not isinstance(cid, str):
            raise ValueError("nothing of the chart is chosen")
        self.p = p = Part(m, cid)
        self.sheet = self.ctrl.ActiveSheet.RangeAddress.Sheet
        v, d = {"line": p.line()}, m.getDiagram()
        if p.what in ("area", "wall", "legend", "title") or p.what == "series" and not p.pen:
            v["fill"] = p.fill()
        if p.what == "series" and p.pen:
            v["marker"] = p.marker()
            if p.type.PropertySetInfo.hasPropertyByName("CurveStyle") and not p.point:
                v["smooth"] = p.type.CurveStyle.value != "LINES"
        self.letters = writing(m) if p.what == "area" else [p.o] if p.what in ("axis", "legend", "title") else []
        if self.letters:
            v["font"] = font_of(self.letters)
        if p.what in ("axis", "title"):
            r = p.o.TextRotation / 100 % 360
            v["turn"] = round(r - 360 if r > 180 else r)
        if p.what == "axis":
            v["marks"], v["small"] = p.o.Marks, p.o.HelpMarks
            v["words"] = "none" if not p.o.DisplayLabels else {"OUTSIDE_START": "low", "OUTSIDE_END": "high"}.get(p.o.LabelPosition.value, "next")
            v["number"] = self.number(p.o)
        if p.what in ("axis", "grid") and self.kind_() not in (NET, "FilledNet"):
            v["scale"] = self.scale()
        if p.what == "legend":
            now = m.getFirstDiagram().getLegend().RelativePosition
            v["place"] = "" if now is not None and not (now.Primary > .95 and now.Secondary < .05) else "CORNER" if now is not None else {"BOTTOM": "BOTTOM", "TOP": "TOP", "LEFT": "LEFT"}.get(m.Legend.Alignment.value, "RIGHT")
        if p.what == "area" and open_chart(self.doc) is not None:
            sheet, chart, _m = open_chart(self.doc)
            self.shape = shape_of(sheet, chart)
            v["move"] = "none" if not self.shape.Anchor.supportsService("com.sun.star.sheet.SheetCell") else "both" if self.shape.ResizeWithCell else "move"
            v["print"] = bool(self.shape.Printable)
        if p.what == "series":
            v.update(self.of_series(d))
        self.was = v
        return {"values": {}, "v": v, "what": p.what, "title": "Format " + p.title, "auto": {"line": p.auto_line, "fill": p.auto_fill}, "pen": getattr(p, "pen", False),
                "axis": list(p.axis) if p.axis else None, "point": bool(p.point), "page": self.page}

    def kind_(self):
        return self.p.kind

    def number(self, o):
        nf = self.model_.getNumberFormats()
        try:
            code = nf.getByKey(o.NumberFormat).FormatString
        except Exception:
            code = "General"
        return {"code": code, "linked": bool(o.LinkNumberFormatToSource)}

    def scale(self):
        d, (dim, second) = self.model_.getDiagram(), self.p.axis
        ax = getattr(d, AXES[dim, second])
        self.ax = ax
        self.other = getattr(d, AXES[1 - dim, second if second and getattr(d, "HasSecondary%sAxis" % "XY"[1 - dim], False) else 0]) if dim < 2 else None
        words = dim != 1 and self.kind_() not in (XY, BUBBLE)
        out = {"words": words, "reverse": bool(ax.ReverseDirection)}
        if self.other is not None:                              # where this axis is crossed is written down at the other one
            c = self.other.CrossoverPosition.value
            out["cross"] = {"START": "start", "END": "end", "VALUE": "value"}.get(c, "auto")
            out["crossat"] = self.other.CrossoverValue if c == "VALUE" else 1.0 if words else 0.0
        else:
            out["cross"], out["crossat"] = None, 0.0
        if words:
            real = self.model_.getFirstDiagram().getCoordinateSystems()[0].getAxisByDimension(dim, second)
            out["between"] = bool(real.getScaleData().ShiftedCategoryPosition) or self.kind_() == BAR
            out["fixed"] = self.kind_() == BAR or dim == 2
        else:
            out.update(min=ax.Min, max=ax.Max, major=ax.StepMain, minor=ax.StepMain / max(1, ax.StepHelpCount), automin=bool(ax.AutoMin), automax=bool(ax.AutoMax),
                       automajor=bool(ax.AutoStepMain), autominor=bool(ax.AutoStepHelp), log=bool(ax.Logarithmic))
        return out

    def of_series(self, d):
        p, v = self.p, {}
        x = p.o.Label
        v["labels"] = "both" if x.ShowNumberInPercent and x.ShowCategoryName else "percent" if x.ShowNumberInPercent else "label" if x.ShowCategoryName else "value" if x.ShowNumber else "none"
        v["key"] = bool(x.ShowLegendSymbol)
        if p.point:
            return v
        round_ = p.kind in (PIE, RING)
        if not round_ and p.kind not in (NET, "FilledNet") and not getattr(d, "Dim3D", False):
            v["second"] = p.ser.AttachedAxisIndex == 1
            v["alone"] = len([s for t in chart_types(self.model_) for s in t.getDataSeries() if s.AttachedAxisIndex != 1]) < 2 and not v["second"]
            v["errors"] = self.errors(p.ser.ErrorBarY)
            if p.kind in (XY, BUBBLE):
                v["xerrors"] = self.errors(p.ser.ErrorBarX)
        names = []
        for s in p.type.getDataSeries():
            q = next((x.getLabel() for x in s.getDataSequences() if x.getLabel() is not None), None)
            names.append(" ".join(str(x) for x in q.getData()) if q is not None else "Series%d" % (len(names) + 1))
        v["order"], self.names = list(range(len(names))), names
        v["names"], v["mine"] = names, p.series[0]
        if p.kind == BAR and not p.pen:
            ax = d.SecondaryYAxis if p.ser.AttachedAxisIndex == 1 and d.HasSecondaryYAxis else d.YAxis
            v["overlap"], v["gap"] = ax.Overlap, ax.GapWidth
        v["vary"] = bool(p.ser.VaryColorsByPoint)
        return v

    @staticmethod
    def errors(e):
        v = {"show": "none", "how": "fixed", "fixed": 1.0, "percent": 5.0, "deviation": 1.0}
        if e is not None and e.ErrorBarStyle:
            how = ERRORS.get(e.ErrorBarStyle, "custom")
            v.update(show={(True, True): "both", (True, False): "plus", (False, True): "minus"}.get((bool(e.ShowPositiveError), bool(e.ShowNegativeError)), "none"), how=how)
            if how in ("fixed", "percent"):
                v[how] = e.PositiveError
            elif how == "deviation":
                v[how] = e.Weight
        return v

    def asked(self, q):
        """how a number looks in this format"""
        try:
            f = self.s.new("com.sun.star.util.NumberFormatter")
            f.attachNumberFormatsSupplier(self.model_)
            return {"sample": f.convertNumberToString(self.format(q["format"]), float(q["value"]))}
        except Exception:
            return {"sample": ""}

    def format(self, code):
        nf = self.model_.getNumberFormats()
        k = nf.queryKey(code, US, False)
        return k if k != -1 else nf.addNew(code, US)

    def check(self, v):
        n = v.get("number")
        if n and n != self.was["number"]:
            try:
                self.format(n["code"])
            except Exception:
                return {"key": "code", "text": "Microsoft Excel cannot use the number format you typed."}
        return None

    def done(self, v):
        if v == self.was:
            return
        m, p, was = self.model_, self.p, self.was
        new = {k: x for k, x in v.items() if was.get(k) != x}
        if "move" in new or "print" in new:
            self.placed(v, was)
            new.pop("move", None); new.pop("print", None)
        if not new:
            return
        before = state(m)
        m.lockControllers()
        try:
            self.write(m, p, new, was)
        except Exception:
            m.unlockControllers()
            put(m, before)                                      # all of it or nothing
            raise
        m.unlockControllers()
        after = state(m)
        try:
            m.UndoManager.addUndoAction(Step("Format " + p.title, lambda: put(m, before), lambda: put(m, after)))
        except Exception as e:
            log("chart undo", type(e).__name__, e)

    def placed(self, v, was):
        """the page Properties: the chart as an object of the sheet"""
        s, doc = self.shape, self.doc

        def give(x):
            rect = s.Position, s.Size
            sheet = open_sheet(doc, s)
            s.Anchor = sheet if x["move"] == "none" else cell_under(sheet, s)
            s.ResizeWithCell = x["move"] == "both"
            s.Printable = x["print"]
            if s.Position != rect[0]:
                s.Position = rect[0]
            if s.Size != rect[1]:
                s.Size = rect[1]
        give(v)
        doc.UndoManager.addUndoAction(Step("Format Chart Area", lambda: give(was), lambda: give(v)))

    def write(self, m, p, new, was):
        d = m.getDiagram()
        for key, give in (("line", p.set_line), ("fill", p.set_fill), ("marker", p.set_marker)):
            if key in new:
                give(new[key])
        if "font" in new:
            set_font(self.letters, new["font"], was["font"])
        if "turn" in new:
            p.o.TextRotation = new["turn"] % 360 * 100
        if "marks" in new:
            p.o.Marks = new["marks"]
        if "small" in new:
            p.o.HelpMarks = new["small"]
        if "words" in new:
            p.o.DisplayLabels = new["words"] != "none"
            if new["words"] != "none":
                p.o.LabelPosition = uno.Enum("com.sun.star.chart.ChartAxisLabelPosition", {"low": "OUTSIDE_START", "high": "OUTSIDE_END", "next": "NEAR_AXIS"}[new["words"]])
        if "number" in new:
            n = new["number"]
            if n["code"] != was["number"]["code"]:
                p.o.NumberFormat = self.format(n["code"])
            p.o.LinkNumberFormatToSource = n["linked"]
        if "scale" in new:
            self.write_scale(m, new["scale"], was["scale"])
        if "place" in new and new["place"]:
            l = m.getFirstDiagram().getLegend()
            if new["place"] == "CORNER":
                r = uno.createUnoStruct("com.sun.star.chart2.RelativePosition")
                r.Primary, r.Secondary, r.Anchor = 1.0, 0.0, uno.Enum("com.sun.star.drawing.Alignment", "TOP_RIGHT")
                l.RelativePosition = r
            else:
                l.setPropertyValue("RelativePosition", None)
                m.Legend.Alignment = uno.Enum("com.sun.star.chart.ChartLegendPosition", new["place"])
        if "labels" in new or "key" in new:
            x, how = p.o.Label, new.get("labels", was["labels"])
            x.ShowNumber, x.ShowNumberInPercent, x.ShowCategoryName = how == "value", how in ("percent", "both"), how in ("label", "both")
            x.ShowLegendSymbol = new.get("key", was["key"]) and how != "none"
            p.o.Label = x
        if "smooth" in new:
            p.type.CurveStyle = uno.Enum("com.sun.star.chart2.CurveStyle", "CUBIC_SPLINES" if new["smooth"] else "LINES")
        for a, name in (("errors", "ErrorBarY"), ("xerrors", "ErrorBarX")):
            if a in new:
                self.write_errors(p.ser, name, new[a])
        if "vary" in new:
            p.ser.VaryColorsByPoint = new["vary"]
        if "second" in new:
            if new["second"]:
                d.HasSecondaryYAxis = True
            p.ser.AttachedAxisIndex = 1 if new["second"] else 0
            if not any(s.AttachedAxisIndex == 1 for t in chart_types(m) for s in t.getDataSeries()):
                d.HasSecondaryYAxis = False
        if "overlap" in new or "gap" in new:
            ax = d.SecondaryYAxis if p.ser.AttachedAxisIndex == 1 and d.HasSecondaryYAxis else d.YAxis
            ax.Overlap, ax.GapWidth = new.get("overlap", was["overlap"]), new.get("gap", was["gap"])
        if "order" in new:                                      # the colours belong to the series and go with it, as in Excel
            ss = p.type.getDataSeries()
            p.type.setDataSeries(tuple(ss[i] for i in new["order"]))

    def write_scale(self, m, s, was):
        ax = self.ax
        diff = {k: x for k, x in s.items() if was.get(k) != x}
        if "log" in diff:
            ax.Logarithmic = s["log"]
        for name, auto, prop, flag in (("min", "automin", "Min", "AutoMin"), ("max", "automax", "Max", "AutoMax"), ("major", "automajor", "StepMain", "AutoStepMain")):
            if auto in diff or name in diff and not s[auto]:
                if s[auto]:
                    setattr(ax, flag, True)
                else:
                    setattr(ax, prop, s[name])
        if "autominor" in diff or not s.get("autominor", True) and ("minor" in diff or "major" in diff):
            if s["autominor"]:
                ax.AutoStepHelp = True
            else:
                ax.StepHelpCount = max(1, round(s["major"] / s["minor"]))
        if "reverse" in diff:
            ax.ReverseDirection = s["reverse"]
        if self.other is not None and ("cross" in diff or s["cross"] == "value" and "crossat" in diff):
            where = lambda x: uno.Enum("com.sun.star.chart.ChartAxisPosition", x)
            if s["cross"] == "value":
                self.other.CrossoverValue = s["crossat"]
            self.other.CrossoverPosition = where({"auto": "ZERO", "start": "START", "end": "END", "value": "VALUE"}[s["cross"]])
        if "between" in diff:
            real = m.getFirstDiagram().getCoordinateSystems()[0].getAxisByDimension(0, 0)
            x = real.getScaleData()
            x.ShiftedCategoryPosition = s["between"]
            real.setScaleData(x)

    def write_errors(self, ser, name, v):
        if v["show"] == "none":
            ser.setPropertyValue(name, None)
            return
        e = ser.getPropertyValue(name) or self.s.new("com.sun.star.chart2.ErrorBar")
        how = v["how"]
        if how != "custom":
            e.ErrorBarStyle = {b: a for a, b in ERRORS.items()}[how]
        if how in ("fixed", "percent"):
            e.PositiveError = e.NegativeError = float(v[how])
        elif how == "deviation":
            e.Weight = float(v[how])
        e.ShowPositiveError, e.ShowNegativeError = v["show"] in ("both", "plus"), v["show"] in ("both", "minus")
        ser.setPropertyValue(name, e)


def open_sheet(doc, shape):
    for i in range(doc.Sheets.Count):
        page = doc.Sheets.getByIndex(i).DrawPage
        if any(page.getByIndex(k) == shape for k in range(page.Count)):
            return doc.Sheets.getByIndex(i)
    raise ValueError("no sheet for this chart")


def cell_under(sheet, shape):
    """the cell at the upper left corner"""
    p = shape.Position
    col = row = 0
    while sheet.getCellByPosition(col + 1, 0).Position.X <= p.X:
        col += 1
    while sheet.getCellByPosition(0, row + 1).Position.Y <= p.Y:
        row += 1
    return sheet.getCellByPosition(col, row)


# ---- LibreOffice's commands in an opened chart: menu, toolbar, right click

PARTS = {"FormatSelection": None, "FormatChartArea": "area", "FormatWall": "wall", "FormatFloor": "wall", "FormatTitle": "title", "FormatLegend": "legend", "FormatAxis": "axis",
         "FormatMajorGrid": "grid", "FormatMinorGrid": "grid", "FormatDataSeries": "series", "FormatDataPoint": "point"}


ADD = {"DiagramData": "AddData", "InsertMenuTrendlines": "AddTrendline", "InsertTrendline": "AddTrendline", "View3D": "View3D"}
PAGES = {"InsertMenuYErrorBars": "Y Error Bars", "InsertYErrorBars": "Y Error Bars", "InsertMenuXErrorBars": "X Error Bars", "InsertXErrorBars": "X Error Bars"}


def comes(name):
    """what one of LibreOffice's commands does now; False: LibreOffice's own box opens"""
    def go(ctx, _frame):
        now = chart_now(ctx)
        if now is None or now[1] != "excel" or open_chart(now[0].getController().getModel()) is None:
            return False
        import paneless_xlchart
        if name in ("DiagramType", "DataRanges"):
            return show(ctx, now[0], "excel", paneless_xlchart.ChartType if name == "DiagramType" else paneless_xlchart.SourceData)
        if name in ADD:
            import paneless_xladd
            return show(ctx, now[0], "excel", getattr(paneless_xladd, ADD[name]))
        p = Part(now[2], now[2].getCurrentController().getSelection())
        if name in PAGES:
            if p.what != "series" or p.point or PAGES[name][0] == "X" and p.kind not in (XY, BUBBLE):
                return False
            return show(ctx, now[0], "excel", type("ChartFormat", (ChartFormat,), {"page": PAGES[name]}))
        if PARTS[name] not in (None, "point" if p.point else p.what):
            return False                                        # the grid of an axis that is chosen, the series of a point
        return show(ctx, now[0], "excel", ChartFormat)
    return go


COMMANDS = {".uno:" + n: comes(n) for n in ["DiagramType", "DataRanges"] + list(PARTS) + list(ADD) + list(PAGES)}


class Always(Own):
    """Add Data: LibreOffice's command is for charts with data of their own and greyed for cells of the sheet"""
    def addStatusListener(self, listener, url):
        try:
            listener.statusChanged(self.event(url, None))
        except Exception as e:
            log("chart", self.name, type(e).__name__, e)

    def removeStatusListener(self, listener, url):
        pass


COMMANDS[".uno:DiagramData"].free = True


class InChart(Instead):
    def getInterceptedURLs(self):
        return tuple(COMMANDS)

    def queryDispatch(self, url, target, flags):
        real = self.slave.queryDispatch(url, target, flags) if self.slave is not None else None
        what = COMMANDS.get(url.Complete)
        return real if what is None or real is None else (Always if url.Complete == ".uno:DiagramData" else Own)(self.ctx, self.frame, what, real, url.Complete)


class Opened(unohelper.Base, XFrameActionListener):
    """at the frame of a workbook: a chart in it was opened, and has a frame of its own now"""
    def __init__(self, ctx):
        self.ctx, self.last = ctx, None

    def frameAction(self, ev):
        try:
            if ev.Action.value != "FRAME_UI_DEACTIVATING":
                return
            now = chart_now(self.ctx)
            frame = now[2].getCurrentController().getFrame() if now is not None and now[1] == "excel" else None
            if frame is not None and frame != self.last:
                self.last = frame
                frame.registerDispatchProviderInterceptor(InChart(self.ctx, frame))
        except Exception as e:
            log("chart", type(e).__name__, e)

    def disposing(self, ev):
        self.last = None


# ---- a double click on a part of an opened chart, and Ctrl+1: the chart does both by itself and asks nobody

_seen = []                                                      # [(window, its gesture, its look at the keys)]


def catch(ctx, frame):
    """after a window of a workbook has come: it gets a gesture that sees a second click before the chart does, and a look at the keys.
    (Not with GObject.add_emission_hook: that ended the whole program)"""
    from paneless_options import first_thread
    frame.addFrameActionListener(Opened(ctx))
    first_thread(ctx, lambda: windows(ctx))


def windows(ctx):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk

    def clicked(g, n, _x, _y):
        try:
            if n == 2 and opens(ctx):
                g.set_state(Gtk.EventSequenceState.CLAIMED)
        except Exception as e:
            log("chart click", type(e).__name__, e)

    def key(_c, k, _code, state):
        try:
            mods = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.MOD1_MASK
            return k in (Gdk.KEY_1, Gdk.KEY_KP_1) and state & mods == Gdk.ModifierType.CONTROL_MASK and opens(ctx)
        except Exception as e:
            log("chart key", type(e).__name__, e)
            return False
    try:
        now = [w for w in Gtk.Window.list_toplevels() if w.get_window_type() == Gtk.WindowType.TOPLEVEL and w.get_type_hint() == Gdk.WindowTypeHint.NORMAL]
        _seen[:] = [x for x in _seen if x[0] in now]
        for w in now:
            if any(x[0] == w for x in _seen):
                continue
            g, c = Gtk.GestureMultiPress.new(w), Gtk.EventControllerKey.new(w)
            g.set_button(1)
            for x in (g, c):
                x.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            g.connect("pressed", clicked)
            c.connect("key-pressed", key)
            _seen.append((w, g, c))
    except Exception as e:
        log("chart clicks", type(e).__name__, e)


def opens(ctx):
    """True: a chart of a workbook is open, a part of it is chosen that has a box of ours, and the box comes"""
    now = chart_now(ctx)
    if now is None or now[1] != "excel":
        return False
    cid = now[2].getCurrentController().getSelection()
    if not isinstance(cid, str):
        return False
    Part(now[2], cid)
    from paneless_boxes import chart
    from paneless_options import first_thread
    first_thread(ctx, lambda: chart(ctx, "Format"))
    return True
