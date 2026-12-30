# Three boxes of Excel's Chart menu (/usr/lib/paneless/office-options/xladd.py): Add Data, Add Trendline, 3-D View
import uno

from paneless_boxes import Step, chart_now
from paneless_options import log
from paneless_xl import BAD, XBox, one_ref
from paneless_xlchart import BUBBLE, FILL, LINE, MARKS, NET, PEN, PIE, RING, STOCK, XY, chart_types, labelled, pieces, read_back, series_of
from paneless_xlformat import kind_of, put, state

CURVES = {"linear": "Linear", "log": "Logarithmic", "poly": "Polynomial", "power": "Potential", "exp": "Exponential", "average": "MovingAverage"}


class InChart(XBox):
    def begin(self, frame, app):
        self.model_ = chart_now(self.ctx)[2]
        self.sheet = frame.getController().ActiveSheet.RangeAddress.Sheet
        return super().begin(frame, app)

    def change(self, title, work, *a):
        """one line in the chart's Undo list; all of it or nothing"""
        m = self.model_
        before = state(m)
        m.lockControllers()
        try:
            work(*a)
        except Exception:
            m.unlockControllers()
            put(m, before)
            raise
        m.unlockControllers()
        after = state(m)
        try:
            m.UndoManager.addUndoAction(Step(title, lambda: put(m, before), lambda: put(m, after)))
        except Exception as e:
            log("chart undo", type(e).__name__, e)


class AddData(InChart):
    def values(self):
        m = self.model_
        self.now = v = read_back(self.doc, m)
        if kind_of(m) in (STOCK, BUBBLE) or not v["series"] or any(not s["values"].startswith("=") for s in v["series"]):
            raise ValueError("a chart whose data come in groups, or with data of its own")
        return {"values": {"range": ""}}

    def check(self, v):
        parts = pieces(v["range"])
        self.areas = [one_ref(self.doc, t, self.sheet) for t in parts]
        return {"key": "range", "text": BAD} if not parts or None in self.areas else None

    def done(self, v):
        m, kind = self.model_, kind_of(self.model_)
        first = one_ref(self.doc, self.now["series"][0]["values"], self.sheet)
        rows = first.StartRow == first.EndRow and first.StartColumn != first.EndColumn
        ser, _cats = series_of(self.doc, self.areas, rows, "")
        x = self.now["series"][0].get("x") if kind == XY else None

        def work():
            t, p = chart_types(m)[-1], m.getDataProvider()
            have = list(t.getDataSeries())
            n = sum(len(q.getDataSeries()) for q in chart_types(m))
            for i, s in enumerate(ser):
                new = self.s.new("com.sun.star.chart2.DataSeries")
                parts = [labelled(self.ctx, p, x, "values-x") if x else None, labelled(self.ctx, p, s["values"], "values-y", s["name"].strip() or "Series%d" % (n + i + 1))]
                new.setData(tuple(q for q in parts if q is not None))
                have.append(new)
            t.setDataSeries(tuple(have))
            old = have[0]
            for i, s in enumerate(have[-len(ser):] if ser else []):        # it looks like its neighbours, in the next colour
                for k in ("BorderStyle", "BorderColor", "BorderWidth", "LineStyle", "LineWidth", "AttachedAxisIndex", "Label"):
                    try:
                        s.setPropertyValue(k, old.getPropertyValue(k))
                    except Exception:
                        pass
                line = kind in (LINE, XY, NET) and not getattr(m.getDiagram(), "Dim3D", False)
                s.Color = (PEN if line else FILL)[(n + i) % 16]
                if line:
                    y = old.Symbol
                    if y.Style.value != "NONE":
                        y.Style, y.StandardSymbol = uno.Enum("com.sun.star.chart2.SymbolStyle", "STANDARD"), MARKS[(n + i) % len(MARKS)]
                        y.FillColor = y.BorderColor = s.Color
                    s.Symbol = y
        self.change("Add Data", work)


class AddTrendline(InChart):
    def values(self):
        m = self.model_
        d = m.getDiagram()
        if getattr(d, "Dim3D", False) or getattr(d, "Stacked", False) or getattr(d, "Percent", False) or kind_of(m) in (PIE, RING, NET, "FilledNet", STOCK):
            raise ValueError("no trend for this kind of chart")
        self.all, names, low, most = [], [], [], 0
        for t in chart_types(m):
            for s in t.getDataSeries():
                parts = {q.getValues().Role: q for q in s.getDataSequences() if q.getValues() is not None}
                label = next((q.getLabel() for q in parts.values() if q.getLabel() is not None), None)
                self.all.append(s)
                names.append(" ".join(str(x) for x in label.getData()) if label is not None else "Series%d" % len(self.all))
                num = lambda r: [x for x in parts[r].getValues().getData() if isinstance(x, float) and x == x] if r in parts else []
                most = max(most, len(num("values-y")))
                low.append((min(num("values-y"), default=0) <= 0, min(num("values-x"), default=1) <= 0))
        at = 0
        cid = m.getCurrentController().getSelection()
        if isinstance(cid, str) and "Series=" in cid:
            from paneless_xlformat import Part
            at = Part(m, cid).place
        y, x = low[at]                                          # no logarithm of zero
        return {"values": {"order": 2, "period": 2, "own": False, "name": "", "forward": "0", "backward": "0", "force": False, "intercept": "0", "equation": False, "square": False},
                "series": names, "at": at, "points": most, "grey": ["log"] * x + ["power"] * (x or y) + ["exp"] * y}

    def done(self, v):
        k = v["kind"]

        def work():
            c = self.s.new("com.sun.star.chart2.%sRegressionCurve" % CURVES[k])
            c.CurveName = v["name"].strip() if v["own"] and v["name"].strip() else v["auto"]
            if k == "poly":
                c.PolynomialDegree = int(v["order"])
            if k == "average":
                c.MovingAveragePeriod = int(v["period"])
            else:
                c.ExtrapolateForward, c.ExtrapolateBackward = v["forward"], v["backward"]
                if v["force"] and k in ("linear", "poly", "exp"):
                    c.ForceIntercept, c.InterceptValue = True, v["intercept"]
            c.LineStyle, c.LineColor, c.LineWidth = uno.Enum("com.sun.star.drawing.LineStyle", "SOLID"), 0, 53
            self.all[v["series"]].addRegressionCurve(c)
            if k != "average" and (v["equation"] or v["square"]):
                e = c.getEquationProperties()
                e.ShowEquation, e.ShowCorrelationCoefficient = v["equation"], v["square"]
                c.setEquationProperties(e)
        self.change("Add Trendline", work)


class View3D(InChart):
    def values(self):
        d = self.model_.getDiagram()
        if not getattr(d, "Dim3D", False) or kind_of(self.model_) in (PIE, RING):
            raise ValueError("not a chart that is turned this way")
        self.was = v = {"elevation": d.RotationHorizontal, "rotation": d.RotationVertical % 360, "perspective": d.Perspective, "right": bool(d.RightAngledAxes)}
        return {"values": {k: x if k == "right" else "%d" % x for k, x in v.items()}, "right": kind_of(self.model_) == "Bar"}

    def asked(self, v):
        self.done(v)                                            # Apply
        return {}

    def done(self, v):
        v = {k: v[k] if k == "right" else int(v[k]) for k in self.was}
        if v == self.was:
            return

        def work():
            d = self.model_.getDiagram()
            d.RightAngledAxes = v["right"]
            d.RotationHorizontal, d.RotationVertical = v["elevation"], v["rotation"] - 360 if v["rotation"] > 180 else v["rotation"]
            if not v["right"]:
                d.Perspective = v["perspective"]
        self.change("3-D View", work)
        self.was = v
