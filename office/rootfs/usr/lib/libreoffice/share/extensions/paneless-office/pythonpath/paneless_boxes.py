# Office 2000's boxes over a document: the window is /usr/lib/paneless/office-options/boxes.py, the work is done here with LibreOffice's own functions.
# A box gets its values at the start ("values") and sends back {"ok": values}; until then nothing in the document changes, so Cancel changes nothing.
import base64
import os
import tempfile

import uno
import unohelper
from com.sun.star.beans import PropertyValue
from com.sun.star.document import XUndoAction

from paneless_options import FACTORY, Settings, Window, log, show

BOXES = "/usr/lib/paneless/office-options/boxes.py"


def props(**k):
    out = []
    for name, v in k.items():
        p = PropertyValue()
        p.Name, p.Value = name, v
        out.append(p)
    return tuple(out)


class Step(unohelper.Base, XUndoAction):
    """a line of the Undo list for a change LibreOffice does not record by itself"""
    def __init__(self, title, back, forth):
        self.Title, self.back, self.forth = title, back, forth

    def undo(self):
        self.back()

    def redo(self):
        self.forth()


class Box(Window):
    program = BOXES
    kind = ""
    then = None

    def begin(self, frame, app):
        self.app = app
        self.s = Settings(self.ctx, frame, app)
        self.doc = self.s.doc
        out = {"app": app, "box": self.kind}
        out.update(self.values())
        return out

    def values(self):
        return {"values": {}}

    def answer(self, m):
        if "ok" in m:
            self.then = m["ok"]                                 # done when the window is gone and Office has its keys again
        elif "ask" in m:
            self.tell(self.asked(m["ask"]))

    def asked(self, what):
        return {}

    def closed(self):
        super().closed()
        if self.then is not None:
            try:
                self.done(self.then)
            except Exception as e:
                log("box", self.kind, type(e).__name__, e)

    def step(self, title, work, *a):
        """one line in the Undo list for everything work() does"""
        um = self.doc.UndoManager
        um.enterUndoContext(title)
        try:
            return work(*a)
        finally:
            um.leaveUndoContext()


# ---- charts

def chart_now(ctx):
    """(the document's frame, the program, the chart's own document): the chart that is open for editing"""
    desk = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    frame = desk.getCurrentFrame()
    m = frame.getController().getModel() if frame and frame.getController() else None
    if m is None or not m.supportsService("com.sun.star.chart2.ChartDocument"):
        return None
    up = m.getParent()
    if up is None:
        return None
    for app, kind in FACTORY.items():
        if up.supportsService(kind):
            return up.getCurrentController().getFrame(), app, m
    return None


def open_chart(doc):
    """(sheet, the name of its chart, the chart's own document) in a workbook"""
    if not doc.supportsService(FACTORY["excel"]):
        return None
    sheets = [doc.CurrentController.ActiveSheet] + [doc.Sheets.getByIndex(i) for i in range(doc.Sheets.Count)]
    for sh in sheets:
        for name in sh.Charts.ElementNames:
            m = sh.Charts.getByName(name).EmbeddedObject
            if m is not None and m.CurrentController is not None:
                return sh, name, m
    return None


TITLES = (("title", "HasMainTitle", "Title", True), ("xtitle", "HasXAxisTitle", "XAxisTitle", False), ("ytitle", "HasYAxisTitle", "YAxisTitle", False),
          ("ztitle", "HasZAxisTitle", "ZAxisTitle", False), ("x2title", "HasSecondaryXAxisTitle", "SecondXAxisTitle", False),
          ("y2title", "HasSecondaryYAxisTitle", "SecondYAxisTitle", False))
FLAGS = (("xaxis", "HasXAxis"), ("yaxis", "HasYAxis"), ("zaxis", "HasZAxis"), ("x2axis", "HasSecondaryXAxis"), ("y2axis", "HasSecondaryYAxis"),
         ("xgrid", "HasXAxisGrid"), ("xsub", "HasXAxisHelpGrid"), ("ygrid", "HasYAxisGrid"), ("ysub", "HasYAxisHelpGrid"),
         ("zgrid", "HasZAxisGrid"), ("zsub", "HasZAxisHelpGrid"))
LEGEND = ("LEFT", "TOP", "RIGHT", "BOTTOM")
ROUND = ("PieDiagram", "DonutDiagram", "NetDiagram", "FilledNetDiagram")


def chart_read(m):
    """what Chart Options shows; a part the chart cannot have is missing"""
    d, out = m.Diagram, {}
    kind = d.getDiagramType().rpartition(".")[2]
    out["kind"] = kind
    pie = kind in ("PieDiagram", "DonutDiagram")
    for key, has, name, main in TITLES:
        if not main and (kind in ROUND or key == "ztitle" and not d.Dim3D or key == "x2title" and not d.HasSecondaryXAxis or key == "y2title" and not d.HasSecondaryYAxis):
            continue
        try:
            o = m if main else d
            out[key] = getattr(o, name).String if getattr(o, has) else ""
        except Exception:
            pass
    for key, name in FLAGS:
        if pie or key[0] == "z" and not (d.Dim3D and getattr(d, "Deep", False)):
            continue
        try:
            out[key] = bool(getattr(d, name))
        except Exception:
            pass
    if "xaxis" in out and kind not in ROUND and kind not in ("XYDiagram", "BubbleDiagram"):
        try:
            out["xkind"] = d.XAxis.AxisType                      # 0 automatic, 1 category, 2 time-scale
        except Exception:
            pass
    out["legend"] = bool(m.HasLegend)
    place = m.Legend.Alignment.value if m.HasLegend else "RIGHT"
    legend2 = m.getFirstDiagram().getLegend() if hasattr(m, "getFirstDiagram") else None
    if legend2 is not None and legend2.RelativePosition is not None:
        r = legend2.RelativePosition
        place = "CORNER" if r.Primary > .95 and r.Secondary < .05 else ""
    out["place"] = place if place in LEGEND or not place else "CORNER" if place == "CORNER" else "RIGHT"
    v = d.DataCaption
    out["labels"], out["key"] = v & 7 if v & 7 in (0, 1, 2, 4, 6) else -1, bool(v & 8)
    if kind in ("BarDiagram", "LineDiagram", "AreaDiagram"):
        t = m.getFirstDiagram().getDataTable()
        out["table"], out["tablekeys"] = t is not None, bool(t is not None and t.Keys)
    return out


def chart_write(ctx, m, v):
    """gives the chart these values; only what is different is touched"""
    d, now = m.Diagram, chart_read(m)
    v = {k: x for k, x in v.items() if k in now and now[k] != x}
    for key, name in FLAGS:
        if key in v:
            setattr(d, name, v[key])
    for key, has, name, main in TITLES:
        if key in v:
            o, text = m if main else d, v[key]
            setattr(o, has, bool(text))
            if text:
                getattr(o, name).String = text
    if "xkind" in v:
        d.XAxis.AxisType = v["xkind"]
    if "legend" in v:
        m.HasLegend = v["legend"]
    place = v.get("place")
    if place and m.HasLegend:
        l2 = m.getFirstDiagram().getLegend()
        if place == "CORNER":
            r = uno.createUnoStruct("com.sun.star.chart2.RelativePosition")
            r.Primary, r.Secondary, r.Anchor = 1.0, 0.0, uno.Enum("com.sun.star.drawing.Alignment", "TOP_RIGHT")
            l2.RelativePosition = r
        else:
            l2.setPropertyValue("RelativePosition", None)
            m.Legend.Alignment = uno.Enum("com.sun.star.chart.ChartLegendPosition", place)
    if "labels" in v or "key" in v:
        labels = v.get("labels", now["labels"])
        if labels >= 0:
            d.DataCaption = labels | (8 if v.get("key", now["key"]) and labels else 0)
    if "table" in v or "tablekeys" in v:
        on = v.get("table", now.get("table"))
        d2 = m.getFirstDiagram()
        if not on:
            d2.setDataTable(None)
        else:
            t = d2.getDataTable()
            if t is None:
                t = ctx.ServiceManager.createInstanceWithContext("com.sun.star.chart2.DataTable", ctx)
                t.HBorder = t.VBorder = t.Outline = True
                t.Keys = v.get("tablekeys", now.get("tablekeys", False))
                d2.setDataTable(t)
            else:
                t.Keys = v.get("tablekeys", now.get("tablekeys", False))


class ChartOptions(Box):
    kind = "ChartOptions"

    def values(self):
        self.model = chart_now(self.ctx)[2]
        self.old = chart_read(self.model)
        self.copy = None
        return {"values": self.old, "picture": self.picture(self.old)}

    def picture(self, v):
        """how the chart would look: a copy of it gets the values and is drawn; the chart itself is not touched"""
        try:
            new = self.s.new
            if self.copy is None:
                store = new("com.sun.star.embed.StorageFactory").createInstance()
                self.model.storeToStorage(store, props(FilterName="chart8"))
                self.copy = new("com.sun.star.chart2.ChartDocument")
                self.copy.loadFromStorage(store, ())
                self.copy.setVisualAreaSize(1, self.model.getVisualAreaSize(1))
            chart_write(self.ctx, self.copy, v)
            r = self.copy.getPreferredVisualRepresentation(1)
            s = new("com.sun.star.io.SequenceInputStream")
            s.initialize((r.Data,))
            g = new("com.sun.star.graphic.GraphicProvider")
            with tempfile.TemporaryDirectory(dir=os.environ.get("XDG_RUNTIME_DIR")) as d:
                f = os.path.join(d, "chart.png")                # LibreOffice writes no picture into a stream
                g.storeGraphic(g.queryGraphic(props(InputStream=s)), props(URL=uno.systemPathToFileUrl(f), MimeType="image/png"))
                with open(f, "rb") as p:
                    return base64.b64encode(p.read()).decode()
        except Exception as e:
            log("chart picture", type(e).__name__, e)
            return ""

    def asked(self, v):
        return {"picture": self.picture(v)}

    def closed(self):
        if self.copy is not None:
            try:
                self.copy.close(True)
            except Exception:
                pass
            self.copy = None
        super().closed()

    def done(self, v):
        old, m, ctx = self.old, self.model, self.ctx
        if all(old.get(k) == x for k, x in v.items()):
            return
        chart_write(ctx, m, v)
        new = dict(old, **v)
        try:
            m.UndoManager.addUndoAction(Step("Chart Options", lambda: chart_write(ctx, m, old), lambda: chart_write(ctx, m, new)))
        except Exception as e:
            log("chart undo", type(e).__name__, e)


def leave_chart(doc, sheet):
    """ends editing inside the chart: a cell is chosen"""
    ctrl = doc.CurrentController
    now = ctrl.getSelection()
    ctrl.select(now if now is not None and now.supportsService("com.sun.star.sheet.SheetCellRange") else sheet.getCellByPosition(0, 0))


def shape_of(sheet, name):
    for i in range(sheet.DrawPage.Count):
        s = sheet.DrawPage.getByIndex(i)
        if s.supportsService("com.sun.star.drawing.OLE2Shape") and s.PersistName == name:
            return s
    return None


class ChartLocation(Box):
    kind = "ChartLocation"

    def values(self):
        self.sheet, self.chart, self.model = open_chart(self.doc)
        names = list(self.doc.Sheets.ElementNames)
        n = 1
        while "chart%d" % n in [x.lower() for x in names]:
            n += 1
        seen = [x for x in names if self.doc.Sheets.getByName(x).IsVisible]
        return {"values": {"where": "in", "new": "Chart%d" % n, "sheet": self.sheet.Name}, "sheets": seen, "names": names}

    def done(self, v):
        new = v["where"] == "new"
        if not new and v["sheet"] == self.sheet.Name:
            return
        doc, ctrl = self.doc, self.doc.CurrentController
        shape = shape_of(self.sheet, self.chart)
        leave_chart(doc, self.sheet)

        shape_name, place = shape.Name, shape.Position

        def work():
            ctrl.select(shape)
            data = ctrl.getTransferable()                       # not through the clipboard: what lies there stays
            if new:
                at = list(doc.Sheets.ElementNames).index(self.sheet.Name)
                doc.Sheets.insertNewByName(v["new"], at)
            sheet = doc.Sheets.getByName(v["new"] if new else v["sheet"])
            before = sheet.DrawPage.Count
            ctrl.setActiveSheet(sheet)
            ctrl.insertTransferable(data)
            if sheet.DrawPage.Count <= before:
                raise RuntimeError("the chart did not arrive")
            there = sheet.DrawPage.getByIndex(sheet.DrawPage.Count - 1)
            if new:                                             # as large as the window, as a chart sheet
                p, z = there.Position, there.Size
                p.X = p.Y = 0
                there.Position = p
                w = ctrl.getVisibleRange()
                r = sheet.getCellRangeByPosition(0, 0, max(1, w.EndColumn - w.StartColumn - 1), max(1, w.EndRow - w.StartRow - 1))
                z.Width, z.Height = r.Size.Width, r.Size.Height
                there.setSize(z)
            else:
                there.Position = place
            self.sheet.DrawPage.remove(shape)
            there.Name = shape_name
            ctrl.select(there)
        self.step("Chart Location", work)


def chart_clear(ctx, doc, m):
    """Clear in a chart: what is chosen goes. The chart area is the chart itself, the plot area loses its colour and its frame"""
    what = m.CurrentController.getSelection()
    what = what if isinstance(what, str) else ""
    last = what.rpartition("/")[2]
    part = "DiagramWall" if last.startswith("D=") and ":" not in last else last.partition("=")[0]
    if part == "Page":
        if open_chart(doc) is None:                             # in a text or on a slide the object is taken away there
            return
        sheet, chart, _m = open_chart(doc)
        leave_chart(doc, sheet)
        doc.CurrentController.select(shape_of(sheet, chart))
        Settings(ctx, doc.CurrentController.Frame, "excel").run(".uno:Delete")
        return
    if part in ("DiagramWall", "DiagramFloor"):
        o = m.Diagram.Wall if part == "DiagramWall" else m.Diagram.Floor
        old = o.FillStyle, o.LineStyle
        none = uno.Enum("com.sun.star.drawing.FillStyle", "NONE"), uno.Enum("com.sun.star.drawing.LineStyle", "NONE")

        def put(v):
            o.FillStyle, o.LineStyle = v
        put(none)
        m.UndoManager.addUndoAction(Step("Clear", lambda: put(old), lambda: put(none)))
        return
    press_delete()


def press_delete():
    """LibreOffice's own way: the Delete key"""
    press("Delete", 119)


def press(name, code, ctrl=False):
    """a key, as if it was pressed in the window in front; code: where it is on a PC's keyboard"""
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk
    top = next((w for w in Gtk.Window.list_toplevels() if w.is_active()), None)
    if top is None:
        return
    keymap = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
    ok, keys = keymap.get_entries_for_keyval(getattr(Gdk, "KEY_" + name))
    for kind in (Gdk.EventType.KEY_PRESS, Gdk.EventType.KEY_RELEASE):
        ev = Gdk.Event.new(kind)
        ev.window, ev.send_event, ev.time, ev.keyval = top.get_window(), False, Gtk.get_current_event_time(), getattr(Gdk, "KEY_" + name)
        ev.hardware_keycode = keys[0].keycode if ok and keys else code
        ev.state = Gdk.ModifierType.CONTROL_MASK if ctrl else Gdk.ModifierType(0)
        ev.set_device(Gdk.Display.get_default().get_default_seat().get_keyboard())
        Gtk.main_do_event(ev)


def chart_order(doc, front):
    sheet, chart, _m = open_chart(doc)
    s = shape_of(sheet, chart)
    s.ZOrder = sheet.DrawPage.Count - 1 if front else 0


def chart(ctx, what):
    """paneless.office:Chart?... from the menus of an opened chart"""
    now = chart_now(ctx)
    if now is None:
        return
    frame, app, m = now
    doc = frame.getController().getModel()
    if what == "Options":
        show(ctx, frame, app, ChartOptions)
    elif what == "Clear":
        chart_clear(ctx, doc, m)
    elif app != "excel" or open_chart(doc) is None:
        return
    elif what == "Location":
        show(ctx, frame, app, ChartLocation)
    elif what == "Format":                   # Format > Selected Object
        import paneless_xlformat
        if not show(ctx, frame, app, paneless_xlformat.ChartFormat):         # LibreOffice's own box
            ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.DispatchHelper", ctx).executeDispatch(m.getCurrentController().getFrame(), ".uno:FormatSelection", "", 0, ())
    elif what in ("Type", "Source"):         # the first two pages of the Chart Wizard
        import paneless_xlchart
        show(ctx, frame, app, {"Type": paneless_xlchart.ChartType, "Source": paneless_xlchart.SourceData}[what])
    else:
        chart_order(doc, what == "Front")
