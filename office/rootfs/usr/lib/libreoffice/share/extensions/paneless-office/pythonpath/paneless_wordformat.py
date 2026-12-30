# The work behind more of Word 2000's boxes (/usr/lib/paneless/office-options/wordformat.py): Columns, Symbol, Borders and Shading, Style.
# Everything is done with LibreOffice's own functions; TAKEN (at the end) says which command opens which box (see paneless_word.py, "take").
import uno

from paneless_boxes import Box, log, props
from paneless_options import _open
from paneless_word import (HOME, INCH, POINT, MIXED, Font, Locked, PageSetup, Paragraph, Quiet, Step, _Gone, inches, own_normal, points, read, targets)


# ---- Columns

def cols_of(tc, room):
    """[[width, space after it] ...] in inches"""
    cs = tc.getColumns()
    if len(cs) < 2:
        return [[room, 0.5]]
    k = room / max(1, tc.getReferenceValue())
    out = []
    for i, c in enumerate(cs):
        gap = (c.RightMargin + cs[i + 1].LeftMargin) / INCH if i + 1 < len(cs) else 0
        out.append([c.Width * k - (c.LeftMargin + c.RightMargin) / INCH, gap])
    out[-1][1] = out[-2][1]
    return out


def make_cols(doc, cols, line, equal):
    tc = doc.createInstance("com.sun.star.text.TextColumns")
    n = len(cols)
    tc.setColumnCount(n)
    if n > 1:
        if equal:
            tc.AutomaticDistance = round(cols[0][1] * INCH)
        else:
            out = []
            for i, (w, s) in enumerate(cols):
                c = uno.createUnoStruct("com.sun.star.text.TextColumn")
                c.LeftMargin = round(cols[i - 1][1] * INCH / 2) if i else 0
                c.RightMargin = round(s * INCH / 2) if i < n - 1 else 0
                c.Width = round(w * INCH) + c.LeftMargin + c.RightMargin
                out.append(c)
            tc.setColumns(tuple(out))
        if line:
            tc.SeparatorLineIsOn, tc.SeparatorLineStyle, tc.SeparatorLineWidth, tc.SeparatorLineColor, tc.SeparatorLineRelativeHeight = True, 1, 18, 0, 100
    return tc


def many(tc):
    return max(1, tc.getColumnCount())


class Columns(Box):
    """columns belong to the page style; for a part of its text LibreOffice has sections (areas inside the text)"""
    kind = "Columns"

    def style(self, name):
        return self.doc.StyleFamilies.getByName("PageStyles").getByName(name)

    def parts(self):
        """the paragraphs and tables of the body with the page style each one stands on"""
        e, out, now = self.doc.getText().createEnumeration(), [], "Standard"
        while e.hasMoreElements():
            p = e.nextElement()
            if p.PageDescName:
                now = p.PageDescName
            out.append((p, now))
        return out

    @staticmethod
    def own(sec):
        """a section that only stands for Word's sections"""
        return sec is not None and sec.getName().startswith(HOME) and sec.getParentSection() is None

    def values(self):
        vc = self.s.ctrl.getViewCursor()
        self.here = vc.PageStyleName
        body = self.doc.getText()
        root = vc.TextTable.getAnchor().getText() if vc.TextTable is not None else vc.getText()
        sel = self.s.ctrl.getSelection()
        chosen = body == vc.getText() and sel is not None and sel.supportsService("com.sun.star.text.TextRanges") and sel.getCount() == 1 and not vc.isCollapsed()
        sec = vc.TextSection
        while sec is not None and sec.getParentSection() is not None:
            sec = sec.getParentSection()
        self.sec = sec.getName() if self.own(sec) else ""
        st = self.style(self.here)
        room = (st.Width - st.LeftMargin - st.RightMargin - st.GutterMargin - rim(st, "Left") - rim(st, "Right")) / INCH
        tc = sec.TextColumns if self.sec else st.TextColumns
        names = PageSetup.used(self)[1]
        parts = len(names) > 1 or bool(self.sections())
        places = ([("sel", "Selected text")] if chosen else [("section", "This section")] if parts else []) + ([] if chosen or body != vc.getText() else [("on", "This point forward")]) + [("whole", "Whole document")]
        if body != root and not parts:
            places = [("whole", "Whole document")]
        cols = cols_of(tc, room)
        return {"values": {"count": len(cols), "line": bool(tc.SeparatorLineIsOn) and len(cols) > 1, "equal": len(cols) < 2 or bool(tc.IsAutomatic), "apply": places[0][0] if chosen or parts else "whole",
                           "start": False, "cols": cols}, "room": room, "places": places}

    def sections(self):
        s = self.doc.getTextSections()
        return [x for x in (s.getByIndex(i) for i in range(s.getCount())) if self.own(x)]

    def set_page(self, names, tc):
        """the page style's columns: LibreOffice would forget its Undo list, so the list is locked and gets a line of ours"""
        old = [(n, self.style(n).TextColumns) for n in names]

        def put(pairs):
            with Locked(self.doc):
                for n, c in pairs:
                    self.style(n).TextColumns = c
        new = [(n, tc) for n in names]
        put(new)
        self.doc.UndoManager.addUndoAction(Step("Columns", lambda: put(old), lambda: put(new)))

    def done(self, v):
        c = v["changed"]
        if not set(c) - {"apply", "start"} and v["apply"] != "on" or self.doc.isReadonly():
            return
        if v["apply"] == "on" and v["start"] and not set(c) - {"apply", "start"}:
            self.s.run(".uno:InsertColumnBreak")
            return
        if v["apply"] == "on" and not set(c) - {"apply", "start"}:
            return
        self.step("Columns", self.work, v)

    def work(self, v):
        tc = make_cols(self.doc, v["cols"], v["line"], v["equal"])
        names = PageSetup.used(self)
        where = v["apply"]
        if where == "whole":
            for s in self.sections():
                if many(s.TextColumns) > 1:
                    s.TextColumns = make_cols(self.doc, [[1, 0]], False, True)
            self.set_page(names[1], tc)
        elif where == "section" and (self.sec or not self.sections()):
            if self.sec:
                self.doc.getTextSections().getByName(self.sec).TextColumns = tc
            else:
                self.set_page(names[0], tc)
        else:
            self.divide(v, tc, where)

    def divide(self, v, tc, where):
        doc, text = self.doc, self.doc.getText()
        vc = self.s.ctrl.getViewCursor()
        if where != "section":                                      # paragraphs end where the new columns begin and end
            a, b = text.createTextCursorByRange(vc.getStart()), text.createTextCursorByRange(vc.getEnd())
            if where == "sel":
                b2 = text.createTextCursorByRange(b)
                if not b.isEndOfParagraph() and not b.isStartOfParagraph():
                    text.insertControlCharacter(b, 0, False)
                    b2.goLeft(1, False) if b2.isStartOfParagraph() else None
                elif b.isStartOfParagraph() and text.compareRegionStarts(a, b) > 0:
                    b2.goLeft(1, False)
                b = b2
            if not a.isStartOfParagraph():
                text.insertControlCharacter(a, 0, False)
            if where == "on" and v["start"]:
                a.BreakType = uno.Enum("com.sun.star.style.BreakType", "PAGE_BEFORE")
        parts = self.parts()
        page = next((n for p, n in parts if n == self.here), self.here)
        group = lambda n: n.replace(" first page", "")

        def inside(p):
            if where == "section":
                return group(p[1]) == group(self.here) and not self.own(p[0].TextSection)
            r = p[0].getAnchor()
            if text.compareRegionStarts(a, r) < 0 and text.compareRegionEnds(a, r) != 0 and text.compareRegionStarts(a, r.getStart()) < 0:
                return False
            return where == "on" and self.after(text, a, r) or where == "sel" and self.after(text, a, r) and text.compareRegionStarts(r, b) >= 0
        mine = [i for i, p in enumerate(parts) if group(p[1]) == group(page) and inside(p)]
        if not mine:
            return
        area = [i for i, p in enumerate(parts) if group(p[1]) == group(page)]
        style_cols = self.style(self.here).TextColumns
        base = lambda p: p.TextSection.TextColumns if self.own(p.TextSection) else style_cols
        if where == "on":                                           # up to the end of the section the point is in
            first = parts[mine[0]][0].TextSection
            if self.own(first):
                mine = [i for i in mine if parts[i][0].TextSection == first]
        plan = [(tc if i in mine else base(parts[i][0]), (-1,) if i in mine else self.name_of(parts[i][0])) for i in area]
        if len(mine) == len(area):
            self.set_page([n for n in PageSetup.used(self)[0]], tc)
            for s in {parts[i][0].TextSection.getName() for i in area if self.own(parts[i][0].TextSection)}:
                self.doc.getTextSections().getByName(s).dispose()
            return
        groups, last = [], None
        for i, (c, key) in zip(area, plan):
            if key != last:
                groups.append((c, []))
                last = key
            groups[-1][1].append(parts[i][0])
        for s in {parts[i][0].TextSection.getName() for i in area if self.own(parts[i][0].TextSection)}:
            self.doc.getTextSections().getByName(s).dispose()
        if many(style_cols) > 1:
            self.set_page([n for n in PageSetup.used(self)[0]], make_cols(doc, [[1, 0]], False, True))
        with Quiet(doc):
            for c, ps in groups:
                if many(c) > 1:
                    self.wrap(text, ps, c)

    def name_of(self, p):
        return (p.TextSection.getName(),) if self.own(p.TextSection) else ("",)

    @staticmethod
    def after(text, a, r):
        return text.compareRegionStarts(a, r) >= 0

    def wrap(self, text, ps, c):
        """a section with these columns around some paragraphs and tables"""
        for end, at in ((ps[0], 0), (ps[-1], -1)):
            if end.supportsService("com.sun.star.text.TextTable"):      # a section begins and ends with a paragraph
                q = self.doc.createInstance("com.sun.star.text.Paragraph")
                (text.insertTextContentBefore if at == 0 else text.insertTextContentAfter)(q, end)
                ps.insert(0, q) if at == 0 else ps.append(q)
        cur = text.createTextCursorByRange(ps[0].getAnchor().getStart())
        cur.gotoRange(ps[-1].getAnchor().getEnd(), True)
        names, n = self.doc.getTextSections(), 2
        while names.hasByName(HOME + str(n)):
            n += 1
        s = self.doc.createInstance("com.sun.star.text.TextSection")
        s.setName(HOME + str(n))
        s.TextColumns = c
        text.insertTextContent(cur, s, True)


# ---- Symbol

SPECIAL = {"\u2011": ".uno:InsertHardHyphen", "\u00ad": ".uno:InsertSoftHyphen", "\u00a0": ".uno:InsertNonBreakingSpace"}


def command(d):
    """the command that a shortcut key gets for a sign or a style"""
    from urllib.parse import quote
    if "style" in d:
        return ".uno:StyleApply?Style:string=%s&FamilyName:string=%s" % (quote(d["style"]), d["family"])
    if d.get("font"):
        return ".uno:InsertSymbol?Symbols:string=%s&FontName:string=%s" % (quote(d["char"]), quote(d["font"]))
    return SPECIAL.get(d["char"]) or ".uno:InsertText?Text:string=" + quote(d["char"])


class KeysBox:
    """boxes that show and give shortcut keys (Tools > Customize > Keyboard keeps them too)"""
    keys_ = None

    @property
    def shortcuts(self):
        if self.keys_ is None:
            from paneless_customize import Bars, Keys
            self.keys_ = Keys(Bars(self.s))
        return self.keys_

    def key_ask(self, d):
        """an answer for the window Customize Keyboard, or None"""
        k, act = self.shortcuts, d.get("act")
        if act == "who":
            c = k.who(d["key"])
            return {"who": self.words(c) if c else ""}
        if act in ("assign", "unassign", "keys"):
            c = command(d)
            if act == "assign":
                k.assign(d["key"], c)
            elif act == "unassign":
                k.remove(d["key"])
            return dict({"mine": k.of(c)}, **self.key_news())
        return None

    def key_news(self):
        return {}

    def words(self, c):
        from urllib.parse import unquote
        for start in (".uno:InsertText?Text:string=", ".uno:InsertSymbol?Symbols:string=", ".uno:StyleApply?Style:string="):
            if c.startswith(start):
                return unquote(c[len(start):].partition("&")[0])
        try:
            about = self.shortcuts.bars.about.getByName(c)
            d = {p.Name: p.Value for p in about}
            return (d.get("Name") or d.get("Label") or c).replace("~", "").rstrip(".")
        except Exception:
            return c.replace(".uno:", "")


class Open(Box):
    """a window that stays open beside the document"""
    windows = []

    def __init__(self, ctx, frame, app, top=None):
        super().__init__(ctx, frame, app, top)
        for wall in self.walls:                                     # Word is not held
            wall.grab_remove()
            wall.destroy()
        self.walls = []
        _open.remove(self)
        for gone in (frame, self.doc):
            try:
                gone.addEventListener(_Gone(self))
            except Exception:
                self.child.kill()
                raise
        self.windows.append(self)

    def closed(self):
        super().closed()
        if self in self.windows:
            self.windows.remove(self)

    @classmethod
    def opened(cls, frame):
        """the window that is there already comes to the front"""
        for w in cls.windows:
            if isinstance(w, cls) and w.frame == frame:
                w.tell({"front": True})
                return True
        return False


class Symbol(Open, KeysBox):
    kind = "Symbol"
    last = {}

    def values(self):
        dev = self.s.new("com.sun.star.awt.Toolkit").createScreenCompatibleDevice(1, 1)
        fonts = sorted({f.Name for f in dev.getFontDescriptors() if f.Name and not f.Name.startswith("PANELESS")}, key=str.lower)
        try:
            normal = self.s.ctrl.getViewCursor().CharFontName
        except Exception:
            normal = "Times New Roman"
        return dict({"values": {"font": self.last.get("font", "")}, "char": self.last.get("code"), "fonts": fonts, "normal": normal or "Times New Roman"}, **self.key_news())

    def key_news(self):
        """{sign or sign|font: its key}"""
        from urllib.parse import unquote
        out, back = {}, {c: s for s, c in SPECIAL.items()}
        for key, c in sorted(self.shortcuts.table().items()):
            sign = back.get(c)
            if c.startswith(".uno:InsertText?Text:string="):
                sign = unquote(c.partition("=")[2])
            elif c.startswith(".uno:InsertSymbol?Symbols:string="):
                a, _x, b = c.partition("=")[2].partition("&FontName:string=")
                sign = unquote(a) + "|" + unquote(b)
            if sign and sign not in out:
                out[sign] = list(key)
        return {"keys": out}

    def asked(self, d):
        return {}

    def answer(self, m):
        d = m.get("ask")
        if not d:
            return
        if _open:
            _open[0].tell({"show": True})
            return
        try:
            self.act(d)
        except Exception as e:
            log("symbol", type(e).__name__, e)

    def act(self, d):
        got = self.key_ask(d)
        if got is not None:
            self.tell(got)
        elif d["act"] == "insert":
            if self.doc.isReadonly():
                return
            Symbol.last = {"font": d["font"], "code": ord(d["char"])}
            if d["font"]:
                self.s.run(".uno:InsertSymbol", Symbols=d["char"], FontName=d["font"])
            elif d["char"] in SPECIAL:
                self.s.run(SPECIAL[d["char"]])
            else:
                self.s.run(".uno:InsertText", Text=d["char"])
        elif d["act"] == "auto":
            self.s.run(".uno:AutoCorrectDlg")


# ---- Borders and Shading

SIDES = {"top": "TopBorder", "bottom": "BottomBorder", "left": "LeftBorder", "right": "RightBorder"}
TW = 2540 / 1440
# how Word's width of a line becomes the thickness of the whole border (as LibreOffice reads and writes Word's files): (times, plus)
THICK = {3: (3, 0), 4: (1, 30 * TW), 7: (1, 30 * TW), 5: (2, 0), 8: (2, 0), 6: (1, 45 * TW), 9: (1, 45 * TW), 10: (2, 0), 11: (2, 0), 12: (2, 15 * TW), 13: (2, 15 * TW)}
TURN = {4: 7, 7: 4, 5: 8, 8: 5, 6: 9, 9: 6}


def line_of(b):
    """[kind, points, colour] of a border, or None"""
    w = b.LineWidth or b.OuterLineWidth + b.InnerLineWidth + b.LineDistance
    if not w:
        return None
    style = 3 if b.LineStyle == 15 else b.LineStyle
    k, plus = THICK.get(style, (1, 0))
    return [style, max(0.25, round((w - plus) / k / POINT * 4) / 4), -1 if b.Color in (0, -1) else b.Color]


def border(line, back=False):
    b = uno.createUnoStruct("com.sun.star.table.BorderLine2")
    if line:
        style, pt, color = line
        style = TURN.get(style, style) if back else style
        k, plus = THICK.get(style, (1, 0))
        b.LineStyle, b.LineWidth, b.Color = style, max(2, round(pt * POINT * k + plus)), 0 if color == -1 else color
        b.OuterLineWidth = b.LineWidth
        if style not in THICK or style > 9:
            return b
        b.OuterLineWidth = b.InnerLineWidth = 0
    return b


def rim(st, side, line=True):
    """what a border of the page takes from its margin"""
    b = getattr(st, side + "Border")
    if not b.LineWidth:
        return 0
    return getattr(st, side + "BorderDistance") + (b.LineWidth if line else 0)


class Borders(Box):
    kind = "Borders"
    toolbar, tab = False, "Borders"

    def answer(self, m):
        self.toolbar = self.toolbar or "toolbar" in m
        super().answer(m)

    def style(self, name):
        return self.doc.StyleFamilies.getByName("PageStyles").getByName(name)

    def cells(self, whole):
        """[[cell ...] ...] of the selection or of the table"""
        t = self.s.ctrl.getViewCursor().TextTable
        sel = self.s.ctrl.getSelection()
        if whole:
            r = t
            rows, cols = t.getRows().getCount(), t.getColumns().getCount()
            if len(t.getCellNames()) != rows * cols:
                raise ValueError("cells are joined")
            return t, 0, 0, rows, cols
        if sel.supportsService("com.sun.star.text.TextTableCursor"):
            a, _x, b = sel.getRangeName().partition(":")
        else:
            a = b = self.s.ctrl.getViewCursor().Cell.CellName
        (x1, y1), (x2, y2) = place(a), place(b or a)
        return t, min(y1, y2), min(x1, x2), abs(y2 - y1) + 1, abs(x2 - x1) + 1

    def values(self):
        s, vc = self.s, self.s.ctrl.getViewCursor()
        self.ts = targets(s)
        places, at, shades = [], {}, []
        cells = s.ctrl.getSelection().supportsService("com.sun.star.text.TextTableCursor")
        if any(t.getString() for t in self.ts if hasattr(t, "getString")) and not cells:
            places.append(("text", "Text"))
            at["text"] = self.look_text()
        places.append(("paragraph", "Paragraph"))
        at["paragraph"] = self.look_paragraph()
        first = "text" if at.get("text") and self.inside() else "paragraph"
        if vc.TextTable is not None:
            try:
                at["cell"], at["table"] = self.look_cells(False), self.look_table()
                places += [("cell", "Cell"), ("table", "Table")]
                first = "cell" if cells else "table"
            except Exception as e:
                log("borders", "table", e)
                if cells:
                    raise
        here, every, n = PageSetup.used(self)
        at["whole"] = at["section"] = self.look_page(self.style(here[-1]))
        pages = [("whole", "Whole document")] + ([("section", "This section")] if n > 1 else [])
        return {"values": {"applyb": first, "applyp": pages[0][0], "applyf": first, "widthb": 0.5, "widthp": 0.5, "pattern": 0}, "places": places, "pages": pages, "shades": places, "at": at, "tab": self.tab}

    def inside(self):
        """does the selection stay inside one paragraph and not hold all of it?"""
        if len(self.ts) != 1:
            return False
        t = self.ts[0]
        text = t.getText()
        a, b = text.createTextCursorByRange(t.getStart()), text.createTextCursorByRange(t.getEnd())
        whole = a.isStartOfParagraph() and b.isEndOfParagraph()
        a.gotoEndOfParagraph(False)
        return not whole and text.compareRegionEnds(b, a) >= 0

    def one(self, name, turn=lambda x: x, no=""):
        v = read(self.ts, name)
        return no if v is MIXED else turn(v)

    def look_text(self):
        return {"lines": {k: self.one("Char" + n, line_of) for k, n in SIDES.items()}, "shadow": self.one("CharShadowFormat", shadow, False), "back": self.one("CharBackColor", no=None)}

    def look_paragraph(self):
        d = [self.one(n + "Distance", lambda x: round(x / POINT, 1), 1) for n in SIDES.values()]
        lines = {k: self.one(n, line_of) for k, n in SIDES.items()}
        if not any(lines.values()):
            d = [1, 1, 4, 4]                                        # Word's own distances
        return {"lines": lines, "shadow": self.one("ParaShadowFormat", shadow, False), "dist": d, "back": self.one("ParaBackColor", no=None)}

    def look_table(self):
        t = self.s.ctrl.getViewCursor().TextTable
        got = self.look_cells(True)
        got["back"] = got["back"] if got["back"] != -1 else t.BackColor
        return got

    def look_cells(self, whole):
        t, r0, c0, rows, cols = self.cells(whole)
        out, back = {k: [] for k in ("top", "bottom", "left", "right") + (("h",) if rows > 1 else ()) + (("v",) if cols > 1 else ())}, []
        lost = t.getRows().getCount(), t.getColumns().getCount()
        for r in range(rows):
            for c in range(cols):
                cell = t.getCellByPosition(c0 + c, r0 + r)
                near = lambda x, y, n: line_of(getattr(t.getCellByPosition(x, y), n)) if 0 <= x < lost[1] and 0 <= y < lost[0] else None
                x, y = c0 + c, r0 + r
                top, left = line_of(cell.TopBorder) or near(x, y - 1, "BottomBorder"), line_of(cell.LeftBorder) or near(x - 1, y, "RightBorder")
                out["h" if r else "top"].append(top)
                out["v" if c else "left"].append(left)
                if r == rows - 1:
                    out["bottom"].append(line_of(cell.BottomBorder) or near(x, y + 1, "TopBorder"))
                if c == cols - 1:
                    out["right"].append(line_of(cell.RightBorder) or near(x + 1, y, "LeftBorder"))
                back.append(cell.BackColor)
        return {"lines": {k: v[0] if all(x == v[0] for x in v) else "" for k, v in out.items()}, "back": back[0] if len(set(back)) == 1 else None}

    def look_page(self, st):
        """measured from the text, or from the edge of the page"""
        lines = {k: line_of(getattr(st, n)) for k, n in SIDES.items()}
        have = [k for k in lines if lines[k]]
        edge, d = True, [24, 24, 24, 24]
        if have:
            out = [st.TopMargin, st.BottomMargin, st.LeftMargin, st.RightMargin]
            dist = [getattr(st, n + "Distance") for n in SIDES.values()]
            on = [list(SIDES).index(k) for k in have]
            edge = all(out[i] <= 31.5 * POINT for i in on)
            d = [round((out if edge else dist)[i] / POINT, 1) if i in on else 24 if edge else 1 if i < 2 else 4 for i in range(4)]
        return {"lines": lines, "shadow": shadow(st.ShadowFormat), "dist": d, "edge": edge}

    # -- OK
    def done(self, v):
        if self.toolbar:
            lm = self.s.frame.LayoutManager
            url = "private:resource/toolbar/tableobjectbar"
            lm.createElement(url)
            lm.showElement(url)
        if not v or self.doc.isReadonly():
            return
        self.ts = targets(self.s)
        self.step("Borders and Shading", self.work, v)

    def work(self, v):
        if "border" in v:
            b = v["border"]
            {"text": self.put_text, "paragraph": self.put_paragraph, "cell": self.put_cells, "table": self.put_cells}[b["where"]](b)
        if "shade" in v:
            self.shade(v["shade"]["where"], v["shade"]["color"])
        if "page" in v:
            self.put_page(v["page"])

    def lines(self, b):
        """{side: line} without the sides that differ and were not touched"""
        out = {}
        for k, l in b["lines"].items():
            if l != "":
                out[k] = border(l, back=k in ("bottom", "right") and bool(l) and l[0] in TURN)
        return out

    def give(self, name, value):
        for t in self.ts:
            t.setPropertyValue(name, value)

    def put_text(self, b):
        for k, l in self.lines(b).items():
            self.give("Char" + SIDES[k], l)
        self.give("CharShadowFormat", make_shadow(b))

    def put_paragraph(self, b):
        for k, l in self.lines(b).items():
            self.give(SIDES[k], l)
        for (k, n), d in zip(SIDES.items(), b["dist"]):
            self.give(n + "Distance", round(d * POINT) if b["lines"].get(k) else 0)
        self.give("ParaShadowFormat", make_shadow(b))

    def put_cells(self, b):
        t, r0, c0, rows, cols = self.cells(b["where"] == "table")
        ls = self.lines(b)
        R, C = t.getRows().getCount(), t.getColumns().getCount()

        def put(x, y, name, l):
            if 0 <= x < C and 0 <= y < R:
                setattr(t.getCellByPosition(x, y), name, l)
        for r in range(rows):
            for c in range(cols):
                x, y = c0 + c, r0 + r
                for side, name, last, inner, (nx, ny), other in (("top", "TopBorder", r == 0, "h", (x, y - 1), "BottomBorder"), ("bottom", "BottomBorder", r == rows - 1, "h", (x, y + 1), "TopBorder"),
                                                                 ("left", "LeftBorder", c == 0, "v", (x - 1, y), "RightBorder"), ("right", "RightBorder", c == cols - 1, "v", (x + 1, y), "LeftBorder")):
                    k = side if last else inner
                    if k in ls:
                        put(x, y, name, ls[k])
                        if last:                                    # the neighbour's line at the same place
                            put(nx, ny, other, ls[k] if b["where"] != "table" else ls[k])

    def shade(self, where, color):
        if where in ("text", "paragraph"):
            self.give("CharBackColor" if where == "text" else "ParaBackColor", color)
            return
        t, r0, c0, rows, cols = self.cells(where == "table")
        if where == "table" and t.BackColor != -1:
            t.BackColor = -1
        for r in range(rows):
            for c in range(cols):
                t.getCellByPosition(c0 + c, r0 + r).BackColor = color

    KEEP = [s + m for s in ("Top", "Bottom", "Left", "Right") for m in ("Border", "BorderDistance", "Margin")] + ["ShadowFormat"]

    def put_page(self, b):
        here, every, _n = PageSetup.used(self)
        names = every if b["where"] == "whole" else here
        state = lambda: [(n, [(p, getattr(self.style(n), p)) for p in self.KEEP]) for n in names]

        def restore(st):
            with Locked(self.doc):
                for n, ps in st:
                    for p, x in ps:
                        setattr(self.style(n), p, x)
        before = state()
        with Locked(self.doc):
            ls = self.lines(b)
            for n in names:
                st = self.style(n)
                for i, (k, p) in enumerate(SIDES.items()):
                    side = p[:-6]
                    all_ = getattr(st, side + "Margin") + rim(st, side)
                    if k in ls:
                        setattr(st, p, ls[k])
                    w = getattr(st, p).LineWidth
                    if not w:
                        setattr(st, p + "Distance", 0)
                        setattr(st, side + "Margin", all_)
                        continue
                    d = round(b["dist"][i] * POINT)
                    gap = max(0, all_ - w - d) if b["edge"] else d
                    setattr(st, side + "Margin", max(0, all_ - w - gap))
                    setattr(st, p + "Distance", gap)
                st.ShadowFormat = make_shadow(b)
        after = state()
        self.doc.UndoManager.addUndoAction(Step("Borders and Shading", lambda: restore(before), lambda: restore(after)))


class PageBorders(Borders):
    """from Page Setup"""
    tab = "Page Border"


def place(name):
    """A1 -> (0, 0)"""
    letters = name.rstrip("0123456789")
    x = 0
    for ch in letters:
        x = x * 52 + (ord(ch) - 64 if ch < "a" else ord(ch) - 70)
    return x - 1, int(name[len(letters):]) - 1


def shadow(f):
    return f.Location.value != "NONE" and f.ShadowWidth > 0


def make_shadow(b):
    f = uno.createUnoStruct("com.sun.star.table.ShadowFormat")
    on = b["shadow"] and any(b["lines"].values())
    f.Location = uno.Enum("com.sun.star.table.ShadowLocation", "BOTTOM_RIGHT" if on else "NONE")
    if on:
        f.ShadowWidth, f.Color = round(2.25 * POINT), 0
    return f


# ---- Style

FAMILY = {"p": "ParagraphStyles", "c": "CharacterStyles"}


class OneFont(Font):
    """the look of a style in the words of the box Font"""
    def __init__(self, s, style):
        self.s, self.doc, self.ts, self.mixed = s, s.doc, [style], []


class OneParagraph(Paragraph):
    __init__ = OneFont.__init__


class Style(Box, KeysBox):
    kind = "StyleBox"

    def family(self, kind, doc=None):
        return (doc or self.doc).StyleFamilies.getByName(FAMILY[kind])

    def names(self):
        """{Office's name: the name that is shown}"""
        self.shown = {}
        for kind in "pc":
            f = self.family(kind)
            plain = f.hasByName("Normal") if kind == "p" else False
            for n in f.ElementNames:
                st = f.getByName(n)
                name = st.DisplayName
                if n == "Standard":
                    if plain and not self.starts(n):
                        continue
                    name = "Normal" if kind == "p" and not plain else "Default Paragraph Font" if kind == "c" else name
                if not st.Hidden or st.isInUse():
                    self.shown[kind, n] = name
        return self.shown

    def up(self, st, kind, doc=None):
        """the style it is based on.  Our Normal lies upon LibreOffice's Standard, which Word does not know: Normal has no parent, and what lies upon Standard is based on Normal"""
        if kind == "p" and st.ParentStyle == "Standard" and self.family(kind, doc).hasByName("Normal") and not self.starts("Standard"):
            return "" if st.Name == "Normal" else "Normal"
        return st.ParentStyle

    def starts(self, name):
        vc = self.s.ctrl.getViewCursor()
        return getattr(vc, "ParaStyleName", "") == name

    def values(self):
        out = []
        for (kind, n), name in sorted(self.names().items(), key=lambda x: x[1].lower()):
            st = self.family(kind).getByName(n)
            out.append({"kind": kind, "id": n, "name": name, "used": st.isInUse(), "own": st.isUserDefined() and (kind, n) != ("p", "Normal"),          # Normal is Word's: neither renamed nor deleted
                         "parent": self.up(st, kind), "auto": bool(kind == "p" and st.IsAutoUpdate),
                        "follow": st.FollowStyle if kind == "p" else ""})
        vc = self.s.ctrl.getViewCursor()
        now = ["p", vc.ParaStyleName]
        try:
            if vc.CharStyleName and not vc.isCollapsed():
                now = ["c", vc.CharStyleName]
        except Exception:
            pass
        return {"values": {"list": "used"}, "styles": out, "now": now, "fonts": sorted({f.Name for f in self.s.new("com.sun.star.awt.Toolkit").createScreenCompatibleDevice(1, 1).getFontDescriptors()
                                                                                    if f.Name and not f.Name.startswith("PANELESS")}, key=str.lower)}

    def look(self, kind, name):
        """what the boxes Font, Paragraph (and Borders) show for a style"""
        st = self.family(kind).getByName(name)
        v, more = OneFont(self.s, st).look()
        more.pop("fonts")
        out = {"font": dict(more, values=v)}
        if kind == "p":
            v, more = OneParagraph(self.s, st).look()
            out["para"] = dict(more, values=v)
            b = Borders.__new__(Borders)
            b.ts = [st]
            out["border"] = b.look_paragraph()
        return out

    def asked(self, d):
        try:
            got = self.key_ask(d)
            if got is not None:
                return got
            if d["act"] == "look":
                return {"look": self.look(d["kind"], d["id"]), "of": [d["kind"], d["id"]]}
            if d["act"] == "put":
                name = self.put(d)
                return dict(self.values(), fresh=[d["kind"], name], refresh=True)
            if d["act"] == "delete":
                def work():
                    self.family(d["kind"]).removeByName(d["id"])
                self.step("Delete Style", work)
                return dict(self.values(), refresh=True)
        except Exception as e:
            log("style", type(e).__name__, e)
            return {"say": "The style could not be changed."}
        return {}

    def put(self, d):
        if self.doc.isReadonly():
            return d["id"]
        name = self.step("New Style" if d["new"] else "Modify Style", self.write, d, self.doc)
        if d["template"]:
            own_normal(self.s, lambda doc: self.write(dict(d, new=not self.family(d["kind"], doc).hasByName(name), whole=True), doc))
        return name

    def write(self, d, doc):
        f, name = self.family(d["kind"], doc), d["id"]
        if d["new"]:
            name = d["name"]
            f.insertByName(name, doc.createInstance("com.sun.star.style.ParagraphStyle" if d["kind"] == "p" else "com.sun.star.style.CharacterStyle"))
        st = f.getByName(name)
        if d["name"] != name and not d["new"] and st.isUserDefined() and doc is self.doc:
            st.setName(d["name"])
            name = d["name"]
            st = f.getByName(name)
        if d["based"] != self.up(st, d["kind"], doc) and (not d["based"] or f.hasByName(d["based"])):
            st.ParentStyle = d["based"]
        if d["kind"] == "p":
            if d["follow"] and f.hasByName(d["follow"] if d["follow"] != d["id"] else name):
                st.FollowStyle = d["follow"] if d["follow"] != d["id"] else name
            if st.IsAutoUpdate != d["auto"]:
                st.IsAutoUpdate = d["auto"]
        for v in d["font"]:
            OneFont(self.s, st).work(v, set(v["changed"]))
        for v in d["para"]:
            OneParagraph(self.s, st).work(v, set(v["changed"]))
        for v in d["border"]:
            b = Borders.__new__(Borders)
            b.ts, b.doc = [st], doc
            b.work(v)
        return name

    def done(self, v):
        """Apply"""
        self.s.run(".uno:StyleApply", Style=v["id"], FamilyName=FAMILY[v["kind"]])


TAKEN = {".uno:FormatColumns": Columns, ".uno:InsertSymbol": Symbol, ".uno:BorderDialog": Borders, ".uno:DesignerDialog": Style}
