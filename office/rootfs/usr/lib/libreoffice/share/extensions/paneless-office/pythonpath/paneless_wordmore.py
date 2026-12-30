# The work behind still more of Word 2000's boxes (/usr/lib/paneless/office-options/wordmore.py): Drop Cap, Footnote and Endnote, Bookmark, Caption,
# Cross-reference, Change Case, Table Properties.  TAKEN (at the end) says which command opens which box (see paneless_word.py, "take").
import uno

from paneless_boxes import Box, log, show
from paneless_options import _open
from paneless_word import INCH, Locked, Step, inches
from paneless_wordformat import Borders, Open, rim


def fonts(s):
    dev = s.new("com.sun.star.awt.Toolkit").createScreenCompatibleDevice(1, 1)
    return sorted({f.Name for f in dev.getFontDescriptors() if f.Name and not f.Name.startswith("PANELESS")}, key=str.lower)


def the_paragraph(s):
    """a cursor over the paragraph the pointer stands in"""
    vc = s.ctrl.getViewCursor()
    c = vc.getText().createTextCursorByRange(vc.getStart())
    c.gotoStartOfParagraph(False)
    c.gotoEndOfParagraph(True)
    return c


def each(text):
    e = text.createEnumeration()
    while e.hasMoreElements():
        yield e.nextElement()


def body(doc):
    """the paragraphs of the document, those in tables too"""
    for p in each(doc.getText()):
        if p.supportsService("com.sun.star.text.TextTable"):
            for n in p.getCellNames():
                yield from (q for q in each(p.getCellByName(n)) if q.supportsService("com.sun.star.text.Paragraph"))
        else:
            yield p


# ---- Drop Cap

class DropCap(Box):
    kind = "DropCap"
    STYLE = "Drop Cap"

    def values(self):
        c = the_paragraph(self.s)
        f = c.DropCapFormat
        on = f.Lines > 1
        name = c.DropCapCharStyleName
        chars = self.doc.StyleFamilies.getByName("CharacterStyles")
        first = c.getText().createTextCursorByRange(c.getStart())
        first.goRight(1, True)
        font = chars.getByName(name).CharFontName if on and name and chars.hasByName(name) else first.CharFontName
        self.was = font
        return {"values": {"font": font, "lines": f.Lines if on else 3, "gap": inches(f.Distance) if on else '0"'}, "on": on, "fonts": fonts(self.s)}

    def done(self, v):
        if self.doc.isReadonly() or not v["changed"] and v["where"] == 0:
            return
        self.step("Drop Cap", self.work, v)

    def work(self, v):
        c = the_paragraph(self.s)
        f = uno.createUnoStruct("com.sun.star.style.DropCapFormat")
        if v["where"]:
            f.Lines, f.Count, f.Distance = int(v["lines"]), 1, round(v["gap"] * INCH)
            f.Lines = max(2, f.Lines)                               # one line would be no initial for LibreOffice
        c.DropCapFormat = f
        name = ""
        if v["where"] and v["font"] != self.was:                    # the letter gets its font from a character style
            chars, n = self.doc.StyleFamilies.getByName("CharacterStyles"), 1
            while chars.hasByName(self.STYLE + (" %d" % n if n > 1 else "")) and chars.getByName(self.STYLE + (" %d" % n if n > 1 else "")).CharFontName != v["font"]:
                n += 1
            name = self.STYLE + (" %d" % n if n > 1 else "")
            if not chars.hasByName(name):
                chars.insertByName(name, self.doc.createInstance("com.sun.star.style.CharacterStyle"))
                chars.getByName(name).CharFontName = v["font"]
        if name or not v["where"]:
            if name:
                c.DropCapCharStyleName = name
            else:
                c.setPropertyToDefault("DropCapCharStyleName")


# ---- Footnote and Endnote

COUNT = {"page": 0, "chapter": 1, "go": 2}


class Footnote(Box):
    kind = "Footnote"

    def values(self):
        f, e = self.doc.FootnoteSettings, self.doc.EndnoteSettings
        notes = {"f_place": "end" if f.PositionEndOfDoc else "page", "f_type": f.NumberingType, "f_start": f.StartAt + 1, "f_again": {v: k for k, v in COUNT.items()}.get(f.FootnoteCounting, "go"),
                 "e_place": "end", "e_type": e.NumberingType, "e_start": e.StartAt + 1}
        vc = self.s.ctrl.getViewCursor()
        return {"values": {"kind": "foot", "mark": "auto", "own": ""}, "foot": f.NumberingType, "end": e.NumberingType, "footplace": "End of document" if f.PositionEndOfDoc else "Bottom of page",
                "notes": notes, "fonts": fonts(self.s), "normal": getattr(vc, "CharFontName", "") or "Times New Roman"}

    def done(self, v):
        if self.doc.isReadonly():
            return
        self.step("Insert Footnote" if v["kind"] == "foot" else "Insert Endnote", self.work, v)

    def settings(self):
        f, e = self.doc.FootnoteSettings, self.doc.EndnoteSettings
        return [(f, p, getattr(f, p)) for p in ("PositionEndOfDoc", "NumberingType", "StartAt", "FootnoteCounting")] + [(e, p, getattr(e, p)) for p in ("NumberingType", "StartAt")]

    def work(self, v):
        n = v["notes"]
        if n:
            before = self.settings()
            f, e = self.doc.FootnoteSettings, self.doc.EndnoteSettings

            def put(what):
                for o, p, x in what:
                    setattr(o, p, x)
            f.PositionEndOfDoc = n["f_place"] == "end"
            f.FootnoteCounting = COUNT["go" if n["f_place"] == "end" else n["f_again"]]
            f.NumberingType, f.StartAt, e.NumberingType, e.StartAt = n["f_type"], n["f_start"] - 1, n["e_type"], n["e_start"] - 1
            after = self.settings()
            self.doc.UndoManager.addUndoAction(Step("Note Options", lambda: put(before), lambda: put(after)))
        vc = self.s.ctrl.getViewCursor()
        note = self.doc.createInstance("com.sun.star.text." + ("Footnote" if v["kind"] == "foot" else "Endnote"))
        if v["mark"] == "own":
            note.setLabel(v["own"].strip())
        c = vc.getText().createTextCursorByRange(vc.getEnd())
        vc.getText().insertTextContent(c, note, False)
        if v["font"]:
            c = note.getAnchor()
            c.CharFontName = v["font"]
        vc.gotoRange(note.getText().getEnd(), False)                # the note is typed next


# ---- Bookmark

class Bookmark(Box):
    kind = "Bookmark"

    def marks(self):
        """the names in the order of the text"""
        b, text = self.doc.getBookmarks(), self.doc.getText()
        out = []
        for i in range(b.getCount()):
            m = b.getByIndex(i)
            out.append(m)

        def place(m):
            try:
                return sum(1 for x in out if text.compareRegionStarts(x.getAnchor(), m.getAnchor()) > 0)
            except Exception:
                return len(out)                                     # in a table, a note
        return [m.getName() for m in sorted(out, key=lambda m: (place(m), m.getName())) if not m.getName().startswith("__")]

    def values(self):
        vc = self.s.ctrl.getViewCursor()
        here = ""
        for n in self.marks():
            try:
                a = self.doc.getBookmarks().getByName(n).getAnchor()
                t = vc.getText()
                if t.compareRegionStarts(a, vc) >= 0 and t.compareRegionEnds(a, vc) <= 0 and not n.startswith("_"):
                    here = n
            except Exception:
                pass
        return {"values": {"name": here, "sort": "name", "hidden": False}, "marks": self.marks(), "locked": self.doc.isReadonly()}

    def asked(self, d):
        b = self.doc.getBookmarks()
        if b.hasByName(d["name"]):
            if d["act"] == "goto":
                a = b.getByName(d["name"]).getAnchor()
                self.s.ctrl.getViewCursor().gotoRange(a, False)
                return {}
            if not self.doc.isReadonly():
                b.getByName(d["name"]).dispose()
        return {"marks": self.marks()}

    def done(self, v):
        if self.doc.isReadonly():
            return

        def work():
            b = self.doc.getBookmarks()
            if b.hasByName(v["name"]):                              # Word moves the name to the new place
                b.getByName(v["name"]).dispose()
            m = self.doc.createInstance("com.sun.star.text.Bookmark")
            m.setName(v["name"])
            vc = self.s.ctrl.getViewCursor()
            vc.getText().insertTextContent(vc.getText().createTextCursorByRange(vc), m, not vc.isCollapsed())
        self.step("Bookmark", work)


# ---- Change Case

class ChangeCase(Box):
    kind = "ChangeCase"
    last = "ToSentenceCase"

    def values(self):
        return {"values": {"case": "ToSentenceCase"}}

    def done(self, v):
        self.s.run(".uno:ChangeCase" + v["case"])


# ---- Caption

MASTER = "com.sun.star.text.fieldmaster.SetExpression."
BUILT = ("Equation", "Figure", "Table")
HIDE = ("Drawing", "Illustration", "Text")


class Caption(Box):
    kind = "Caption"
    more = []                                                       # labels made as long as Word runs

    def sequences(self):
        """{label: its field master}"""
        ms, out = self.doc.getTextFieldMasters(), {}
        for n in ms.ElementNames:
            if n.startswith(MASTER):
                m = ms.getByName(n)
                if m.SubType == 1:
                    out[n[len(MASTER):]] = m
        return out

    def values(self):
        seq = self.sequences()
        used = {k for k, m in seq.items() if m.DependentTextFields}
        labels = sorted(set(BUILT) | (set(seq) - set(HIDE)) | used | set(self.more), key=str.lower)
        self.item = self.chosen()
        numbers = {}
        for k in labels:
            m = seq.get(k)
            fields = list(m.DependentTextFields) if m is not None else []
            n = {"next": self.before(fields) + 1, "type": fields[0].NumberingType if fields else 4}
            if m is not None and m.ChapterNumberingLevel >= 0:
                n.update(level=m.ChapterNumberingLevel + 1, sep=m.NumberingSeparator or "-", chapter=(self.chapters().get(str(m.ChapterNumberingLevel + 1), "0")) + (m.NumberingSeparator or "-"))
            numbers[k] = n
        table = self.item and self.item[0] == "table"
        return {"values": {"text": "", "label": "Table" if table else "Figure", "place": "above" if table else "below"}, "item": bool(self.item), "labels": labels, "numbers": numbers, "chapters": self.chapters()}

    def chapters(self):
        """{level: the number of the heading of that level before the pointer}"""
        out, vc = {}, self.s.ctrl.getViewCursor()
        for p in each(self.doc.getText()):
            if not p.supportsService("com.sun.star.text.Paragraph"):
                continue
            try:
                if self.doc.getText().compareRegionStarts(p.getAnchor(), vc.getStart()) < 0:
                    break
            except Exception:
                break
            if p.OutlineLevel:
                out[str(p.OutlineLevel)] = p.ListLabelString.strip(". ") or "0"
        return out

    def before(self, fields):
        """how many of them stand before the pointer"""
        vc, n = self.s.ctrl.getViewCursor(), 0
        text = self.doc.getText()
        for f in fields:
            try:
                n += text.compareRegionStarts(f.getAnchor(), vc.getStart()) > 0
            except Exception:
                n += 1
        return n

    def chosen(self):
        """("table", it) or ("object", it) that the caption belongs to"""
        sel = self.s.ctrl.getSelection()
        vc = self.s.ctrl.getViewCursor()
        if sel is not None and (sel.supportsService("com.sun.star.text.TextGraphicObject") or sel.supportsService("com.sun.star.text.TextEmbeddedObject") or sel.supportsService("com.sun.star.text.TextFrame")):
            return "object", sel
        if sel is not None and sel.supportsService("com.sun.star.text.TextTableCursor"):
            return "table", vc.TextTable
        return None

    def done(self, v):
        if self.doc.isReadonly():
            return
        for g in v["gone"]:
            if g in self.more:
                self.more.remove(g)
        if v["label"] not in BUILT and v["label"] not in self.more:
            Caption.more = self.more + [v["label"]]
        self.item = self.chosen()
        self.step("Insert Caption", self.work, v)

    def work(self, v):
        doc = self.doc
        seq = self.sequences()
        m = seq.get(v["label"])
        if m is None:
            m = doc.createInstance("com.sun.star.text.fieldmaster.SetExpression")
            m.Name, m.SubType = v["label"], 1
        n = v["number"]
        if n.get("level"):
            m.ChapterNumberingLevel, m.NumberingSeparator = n["level"] - 1, n.get("sep") or "-"
        elif m.ChapterNumberingLevel >= 0 and "level" in n:
            m.ChapterNumberingLevel = -1
        above = v.get("place") == "above"
        if self.item:
            what, o = self.item
            if what == "table":
                host = doc.getText()                                # (the anchor of a table has none)
                near, hit = None, False
                for p in each(host):
                    if hit:
                        near = p
                        break
                    if p.supportsService("com.sun.star.text.TextTable") and p.getName() == o.getName():
                        if above:
                            break
                        hit = True
                    near = p
                if above and (near is None or not near.supportsService("com.sun.star.text.Paragraph")):
                    q = doc.createInstance("com.sun.star.text.Paragraph")
                    host.insertTextContentBefore(q, o)
                    del q                                           # its own object is spent
                    row = list(each(host))
                    c = host.createTextCursorByRange(row[next(i for i, t in enumerate(row) if t.supportsService("com.sun.star.text.TextTable") and t.getName() == o.getName()) - 1].getStart())
                else:
                    c = host.createTextCursorByRange(near.getEnd() if above else near.getStart())
                    host.insertControlCharacter(c, 0, False)
                    if not above:
                        c.goLeft(1, False)
            else:
                a = o.getAnchor()
                host = a.getText()
                c = host.createTextCursorByRange(a.getStart())
                if above:
                    c.gotoStartOfParagraph(False)
                    host.insertControlCharacter(c, 0, False)
                    c.goLeft(1, False)
                else:
                    c.gotoEndOfParagraph(False)
                    host.insertControlCharacter(c, 0, False)
        else:
            vc = self.s.ctrl.getViewCursor()
            host = vc.getText()
            c = host.createTextCursorByRange(vc.getStart())
            c.gotoStartOfParagraph(False)
            e = host.createTextCursorByRange(c)
            e.gotoEndOfParagraph(True)
            if e.getString():                                       # as Word: a paragraph of its own
                c.gotoEndOfParagraph(False)
                host.insertControlCharacter(c, 0, False)
        c.gotoStartOfParagraph(False)
        c.ParaStyleName = "Caption"
        if v["before"] is not None:
            host.insertString(c, v["label"] + " ", False)
            f = doc.createInstance("com.sun.star.text.TextField.SetExpression")
            f.NumberingType, f.Content = n.get("type", 4), v["label"] + "+1"
            f.attachTextFieldMaster(m)
            host.insertTextContent(c, f, False)
        host.insertString(c, v["after"], False)
        doc.getTextFields().refresh()
        if not self.item:
            self.s.ctrl.getViewCursor().gotoRange(c, False)


# ---- Cross-reference

PAGE, TEXT, UPDOWN, CATNUM, ONLYCAP, NUMBER, NOCONTEXT, FULL = 0, 2, 3, 5, 6, 8, 9, 10


class CrossReference(Open):
    kind = "CrossReference"

    def values(self):
        k = self.kinds()
        return {"values": {}, "types": list(k), "kinds": k, "locked": self.doc.isReadonly()}

    def kinds(self):
        doc = self.doc
        self.ps = list(body(doc))
        short = lambda t: " ".join(t.split())[:120]
        out = {"Numbered item": {"parts": [(TEXT, "Paragraph text"), (PAGE, "Page number"), (NUMBER, "Paragraph number"), (NOCONTEXT, "Paragraph number (no context)"), (FULL, "Paragraph number (full context)"), (UPDOWN, "Above/below")],
                                 "items": [(i, (p.ListLabelString + " " if p.ListLabelString else "") + short(p.getString())) for i, p in enumerate(self.ps) if p.NumberingIsNumber and p.ListLabelString]},
               "Heading": {"parts": [(TEXT, "Heading text"), (PAGE, "Page number"), (NUMBER, "Heading number"), (NOCONTEXT, "Heading number (no context)"), (FULL, "Heading number (full context)"), (UPDOWN, "Above/below")],
                           "items": [(i, "   " * (p.OutlineLevel - 1) + (p.ListLabelString + " " if p.ListLabelString else "") + short(p.getString())) for i, p in enumerate(self.ps) if p.OutlineLevel and p.getString()]}}
        b = doc.getBookmarks()
        out["Bookmark"] = {"parts": [(TEXT, "Bookmark text"), (PAGE, "Page number"), (NUMBER, "Paragraph number"), (NOCONTEXT, "Paragraph number (no context)"), (FULL, "Paragraph number (full context)"), (UPDOWN, "Above/below")],
                           "items": [(n, n) for n in sorted(b.ElementNames, key=str.lower) if not n.startswith("_")]}
        for name, notes in (("Footnote", doc.getFootnotes()), ("Endnote", doc.getEndnotes())):
            ns = [notes.getByIndex(i) for i in range(notes.getCount())]
            out[name] = {"parts": [(TEXT, name + " number"), (PAGE, "Page number"), (UPDOWN, "Above/below")], "items": [(i, (n.getAnchor().getString() or n.getLabel()) + " " + short(n.getText().getString())) for i, n in enumerate(ns)]}
        seq = Caption.sequences(self)
        for k in sorted(set(BUILT) | {x for x, m in seq.items() if m.DependentTextFields}):
            fs = sorted(seq[k].DependentTextFields, key=lambda f: f.SequenceValue) if k in seq else []
            items = []
            for f in fs:
                c = f.getAnchor().getText().createTextCursorByRange(f.getAnchor())
                c.gotoStartOfParagraph(False)
                c.gotoEndOfParagraph(True)
                items.append((f.SequenceValue, short(c.getString())))
            out[k] = {"parts": [(TEXT, "Entire caption"), (CATNUM, "Only label and number"), (ONLYCAP, "Only caption text"), (PAGE, "Page number"), (UPDOWN, "Above/below")], "items": items}
        return out

    def answer(self, m):
        d = m.get("ask")
        if not d:
            return
        if _open:
            _open[0].tell({"show": True})
            return
        try:
            if not self.doc.isReadonly():
                self.step("Insert Cross-reference", self.insert, d)
        except Exception as e:
            log("reference", type(e).__name__, e)

    def insert(self, d):
        doc = self.doc
        f = doc.createInstance("com.sun.star.text.TextField.GetReference")
        t, i = d["type"], d["item"]
        if t in ("Numbered item", "Heading"):
            f.ReferenceFieldSource, f.SourceName = 2, self.mark(self.ps[i])
        elif t == "Bookmark":
            f.ReferenceFieldSource, f.SourceName = 2, i
        elif t in ("Footnote", "Endnote"):
            n = (doc.getFootnotes() if t == "Footnote" else doc.getEndnotes()).getByIndex(i)
            f.ReferenceFieldSource, f.SequenceNumber, f.SourceName = 3 if t == "Footnote" else 4, n.ReferenceId, ""
        else:
            f.ReferenceFieldSource, f.SequenceNumber, f.SourceName = 1, i, t
        f.ReferenceFieldPart = d["part"]
        vc = self.s.ctrl.getViewCursor()
        text = vc.getText()
        text.insertTextContent(text.createTextCursorByRange(vc), f, not vc.isCollapsed())
        doc.getTextFields().refresh()

    def mark(self, p):
        """Word's hidden bookmark around a paragraph"""
        b, text = self.doc.getBookmarks(), p.getText()
        for n in b.ElementNames:
            if n.startswith("_Ref"):
                a = b.getByName(n).getAnchor()
                try:
                    if text.compareRegionStarts(a, p.getAnchor()) == 0 and text.compareRegionEnds(a, p.getAnchor()) == 0:
                        return n
                except Exception:
                    pass
        n = 466880000
        while b.hasByName("_Ref%d" % n):
            n += 1
        m = self.doc.createInstance("com.sun.star.text.Bookmark")
        m.setName("_Ref%d" % n)
        c = text.createTextCursorByRange(p.getAnchor())
        text.insertTextContent(c, m, True)
        return m.getName()


# ---- Table Properties

LEFT, CENTER, RIGHT = 3, 2, 1                                       # com.sun.star.text.HoriOrientation; 0 NONE, 6 FULL, 7 LEFT_AND_WIDTH


class TableProperties(Box):
    kind = "TableProperties"
    borders = False

    def table(self):
        t = self.s.ctrl.getViewCursor().TextTable
        if t is None:
            raise ValueError("no table")
        return t

    def room(self, t):
        """the width of the text around the table"""
        st = self.doc.StyleFamilies.getByName("PageStyles").getByName(self.s.ctrl.getViewCursor().PageStyleName)
        w = st.Width - st.LeftMargin - st.RightMargin - rim(st, "Left") - rim(st, "Right")
        c = st.TextColumns
        n = c.getColumnCount()
        if n > 1:
            x = c.getColumns()[0]
            return w * x.Width / c.getReferenceValue() - x.LeftMargin - x.RightMargin
        return w

    def width(self, t):
        room = self.room(t)
        if t.HoriOrient == 6:
            return room - t.LeftMargin - t.RightMargin
        return room * t.RelativeWidth / 100 if t.IsWidthRelative and t.RelativeWidth else min(t.Width, 10 * room)

    def spans(self, t):
        """the widths of the columns, or [] when lines have different ones"""
        try:
            s, all_ = [x.Position for x in t.TableColumnSeparators], t.TableColumnRelativeSum
        except Exception:
            return []
        if len(s) + 1 != t.getColumns().getCount() or len(t.getCellNames()) != t.getColumns().getCount() * t.getRows().getCount():
            return []
        w, edges = self.width(t), [0] + s + [all_]
        return [(b - a) / all_ * w for a, b in zip(edges, edges[1:])]

    def here(self, t):
        """rows and columns of the selection: (r0, c0, rows, cols)"""
        return Borders.cells(self, False)[1:]

    def values(self):
        t = self.table()
        room, w = self.room(t), self.width(t)
        r0, c0, _r, _c = self.here(t)
        rows, head = [], t.HeaderRowCount if t.RepeatHeadline else 0
        for i in range(t.getRows().getCount()):
            r = t.getRows().getByIndex(i)
            # SizeType: 0 as high as needed, 1 exactly, 2 at least
            rows.append({"on": r.SizeType != 0, "height": r.Height / INCH, "kind": "exact" if r.SizeType == 1 else "least", "split": bool(r.IsSplitAllowed), "head": i < head})
        cell = t.getCellByPosition(c0, r0)
        vert = {2: 1, 3: 2}.get(cell.VertOrient, 0)
        on = t.HoriOrient != 6
        rel = t.IsWidthRelative and on
        m = {k: getattr(t.getCellByPosition(0, 0), n + "BorderDistance") / INCH for k, n in (("top", "Top"), ("bottom", "Bottom"), ("left", "Left"), ("right", "Right"))}
        return {"values": {"t_on": on, "t_width": ("%d%%" % t.RelativeWidth if rel else inches(w)) if on else '0"', "t_unit": "%" if rel else "in", "t_indent": inches(t.LeftMargin if t.HoriOrient not in (CENTER, RIGHT) else 0),
                           "r_on": False, "r_height": "", "r_kind": "least", "r_split": True, "r_head": False, "c_width": ""},
                "rows": rows, "row": r0, "cols": [x / INCH for x in self.spans(t)], "col": c0, "room": room / INCH, "wide": w / INCH, "align": {CENTER: 1, RIGHT: 2}.get(t.HoriOrient, 0), "vert": vert, "margins": m}

    def done(self, v):
        if not self.doc.isReadonly():
            c = set(v["changed"])
            if c - {"t_unit"} or v["cols"] or v["margins"] or any(r.get("changed") for r in v["rows"]):
                self.step("Table Properties", self.work, v, c)
        if v["borders"]:
            show(self.ctx, self.s.frame, "word", Borders)

    def work(self, v, c):
        t = self.table()
        room, was = self.room(t), self.width(t)
        r0, c0, nr, nc = self.here(t)
        spans = [round(x * INCH) for x in v["cols"]] if v["cols"] else None
        if c & {"t_on", "t_width", "align", "t_indent"} or spans:
            want = (v["t_width"] * room / 100 if v["t_unit"] == "%" else v["t_width"] * INCH) if v["t_on"] else room if "t_on" in c else was
            if spans:
                want = sum(spans)
            shift = round(v["t_indent"] * INCH) if v["align"] == 0 else 0
            if v["align"] == 0 and not shift and not v["t_on"] and not spans:
                t.HoriOrient = 6
                t.LeftMargin = t.RightMargin = 0
            else:
                t.HoriOrient = {1: CENTER, 2: RIGHT}.get(v["align"], 7 if shift else LEFT)
                if shift or v["align"] == 0:
                    t.LeftMargin = shift
                if v["t_on"] and v["t_unit"] == "%" and not spans:
                    t.RelativeWidth, t.IsWidthRelative = max(1, min(100, round(v["t_width"]))), True
                else:
                    t.IsWidthRelative = False
                    t.Width = round(want)
        if spans:
            seps, all_, at = t.TableColumnSeparators, t.TableColumnRelativeSum, 0
            for s, x in zip(seps, spans):
                at += x
                s.Position = round(at * all_ / sum(spans))
            t.TableColumnSeparators = seps
        head, was, new = 0, {}, {}
        for i, r in enumerate(v["rows"]):
            if r["head"] and head == i:
                head = i + 1
            if r.get("changed"):
                o = t.getRows().getByIndex(i)
                was[i] = o.SizeType, o.Height, o.IsSplitAllowed
                new[i] = 0 if not r["on"] else 1 if r["kind"] == "exact" else 2, round(r["height"] * INCH) if r["on"] else 0, bool(r["split"])
        if new:                                                     # LibreOffice does not note a change of a row for Undo
            name = t.getName()

            def put(what):
                rows = self.doc.getTextTables().getByName(name).getRows()
                for i, (kind, high, split) in what.items():
                    o = rows.getByIndex(i)
                    o.Height, o.IsSplitAllowed = high, split
                    o.SizeType = kind
            put(new)
            self.doc.UndoManager.addUndoAction(Step("Table Properties", lambda: put(was), lambda: put(new)))
        if head != (t.HeaderRowCount if t.RepeatHeadline else 0):
            t.RepeatHeadline = head > 0
            t.HeaderRowCount = head
        if "vert" in c:
            for y in range(nr):
                for x in range(nc):
                    t.getCellByPosition(c0 + x, r0 + y).VertOrient = {1: 2, 2: 3}.get(v["vert"], 0)
        if v["margins"]:
            for n in t.getCellNames():
                cell = t.getCellByName(n)
                for k, p in (("top", "Top"), ("bottom", "Bottom"), ("left", "Left"), ("right", "Right")):
                    setattr(cell, p + "BorderDistance", round(v["margins"][k] * INCH))


# ---- Background

class Background(Box):
    kind = "Background"
    NAMES = ("FillStyle", "FillColor", "BackgroundFullSize")

    def pages(self):
        return [s for s in self.doc.StyleFamilies.getByName("PageStyles") if s.isInUse()]

    def values(self):
        st = self.doc.StyleFamilies.getByName("PageStyles").getByName(self.s.ctrl.getViewCursor().PageStyleName)
        return {"values": {}, "now": st.FillColor if st.FillStyle.value == "SOLID" else None}

    def done(self, v):
        if not self.doc.isReadonly():
            self.step("Background", self.work, v)

    def work(self, v):
        """every page of the document; LibreOffice does not take back a change of a page by itself"""
        family = self.doc.StyleFamilies.getByName("PageStyles")
        names = [s.Name for s in self.pages()]
        was = {n: [getattr(family.getByName(n), k) for k in self.NAMES] for n in names}
        fill = uno.Enum("com.sun.star.drawing.FillStyle", "NONE" if v["color"] is None else "SOLID")

        def put(what):
            with Locked(self.doc):
                for n, (style, color, whole) in what.items():
                    st = family.getByName(n)
                    st.FillStyle = style
                    if style.value == "SOLID":
                        st.FillColor = color
                    st.BackgroundFullSize = whole
        new = {n: [fill, v["color"] or 0, True] for n in names}
        put(new)
        self.doc.UndoManager.addUndoAction(Step("Background", lambda: put(was), lambda: put(new)))


TAKEN = {".uno:FormatDropcap": DropCap, ".uno:InsertFootnoteDialog": Footnote, ".uno:InsertBookmark": Bookmark, ".uno:ChangeCaseMenu": ChangeCase, ".uno:InsertCaptionDialog": Caption,
         ".uno:InsertReferenceField": CrossReference, ".uno:TableDialog": TableProperties, ".uno:BackgroundMenu": Background}
OWN = (".uno:ChangeCaseMenu", ".uno:InsertCaptionDialog", ".uno:BackgroundMenu")
