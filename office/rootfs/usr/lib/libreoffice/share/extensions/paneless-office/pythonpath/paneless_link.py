# Insert Hyperlink and Edit Hyperlink of Office 2000, over what LibreOffice has: a link of the text (Word), a field in the cell or =HYPERLINK() (Excel),
# a field in the text or the action of a shape (PowerPoint).  The window is /usr/lib/paneless/office-options/linkboxes.py.
import re

import uno

from paneless_boxes import Box, Step, props

FILTER = {"doc": "MS Word 97", "docx": "MS Word 2007 XML", "rtf": "Rich Text Format", "odt": "writer8", "txt": "Text", "htm": "HTML (StarWriter)", "html": "HTML (StarWriter)",
          "xls": "MS Excel 97", "xlsx": "Calc MS Excel 2007 XML", "ods": "calc8", "ppt": "MS PowerPoint 97", "pptx": "Impress MS PowerPoint 2007 XML", "odp": "impress8"}
MAKER = {"xls": "scalc", "xlsx": "scalc", "ods": "scalc", "ppt": "simpress", "pptx": "simpress", "odp": "simpress"}
OWN = {"word": "doc", "excel": "xls", "powerpoint": "ppt"}
JUMPS = {"jump:first": "FIRSTPAGE", "jump:last": "LASTPAGE", "jump:next": "NEXTPAGE", "jump:prev": "PREVPAGE"}
FORMULA = re.compile(r'^=HYPERLINK\("((?:[^"]|"")*)";(.*)\)$', re.S | re.I)


class Hyperlink(Box):
    kind = "Hyperlink"

    def values(self):
        text, url = getattr(self, "at_" + self.app)()
        return {"values": {"text": text if text is not None else "", "link": url, "ref": "A1", "newname": "", "when": "now", "mail": "", "subject": ""},
                "fixed": text is None, "url": url, "places": getattr(self, "places_" + self.app)(), "recent": self.recent(), "links": self.links(), "folder": self.folder(),
                "saved": self.doc.URL, "ext": OWN[self.app],
                "sheet": list(self.doc.Sheets.ElementNames).index(self.s.ctrl.ActiveSheet.Name) if self.app == "excel" else 0}

    # -- what is there now: (the text or None if it cannot be changed here, the address)
    def at_word(self):
        sel = self.s.ctrl.getSelection()
        if sel is None or not sel.supportsService("com.sun.star.text.TextRanges"):
            raise ValueError("no text is selected")
        rs = [sel.getByIndex(i) for i in range(sel.Count)]      # after an Undo LibreOffice has the same place twice
        rs = [r for r in rs if r.String] or [self.s.ctrl.ViewCursor]
        if len(rs) > 1 and any(r.getText().compareRegionStarts(r, rs[0]) for r in rs):
            raise ValueError("more than one text is selected")
        r = rs[0]
        text = r.getText()
        self.range = c = text.createTextCursorByRange(r)
        url = c.HyperLinkURL or ""
        if not url and not c.isCollapsed():                     # a link is only a part of what is chosen, or LibreOffice says nothing after an Undo
            e = c.createEnumeration()
            p = e.nextElement()
            if not e.hasMoreElements() and p.supportsService("com.sun.star.text.Paragraph"):
                q = p.createEnumeration()
                while q.hasMoreElements() and not url:
                    url = q.nextElement().HyperLinkURL or ""
        if url:
            self.whole(text, c, url)
        t = c.String
        return (None if "\n" in t or "\r" in t else t), url

    def whole(self, text, c, url):
        """the cursor grows to the whole link it stands in"""
        p = text.createTextCursorByRange(c.getStart())
        p.gotoStartOfParagraph(False)
        p.gotoEndOfParagraph(True)
        e = p.createEnumeration().nextElement().createEnumeration()
        run = None
        while e.hasMoreElements():
            x = e.nextElement()
            if x.HyperLinkURL != url:
                if run is not None and text.compareRegionStarts(x, c) <= 0:
                    break
                run = None
                continue
            if run is None:
                run = text.createTextCursorByRange(x.getStart())
            run.gotoRange(x.getEnd(), True)
        if run is not None:
            c.gotoRange(run.getStart(), False)
            c.gotoRange(run.getEnd(), True)

    def at_excel(self):
        sel = self.s.ctrl.getSelection()
        if sel is None or not sel.supportsService("com.sun.star.sheet.SheetCellRange"):
            raise ValueError("no cell is selected")
        a = sel.RangeAddress
        cur = self.s.ctrl.ActiveSheet
        self.cell = c = cur.getCellByPosition(a.StartColumn, a.StartRow)
        m = FORMULA.match(c.Formula)
        if m:
            return None, m.group(1).replace('""', '"')
        f = self.field(c)
        if f is not None:
            return c.String, f.URL
        return (c.String if c.Type.value in ("TEXT", "EMPTY") else None), ""

    @staticmethod
    def field(text):
        try:
            e = text.TextFields.createEnumeration()
        except Exception:
            return None
        while e.hasMoreElements():
            f = e.nextElement()
            if hasattr(f, "URL"):
                return f
        return None

    def at_powerpoint(self):
        sel = self.s.ctrl.getSelection()
        self.shape = None
        if sel is None:
            return "", ""
        if hasattr(sel, "Count"):                               # shapes: the link is what happens on a mouse click
            if sel.Count != 1:
                raise ValueError("not one shape")
            self.shape = sel.getByIndex(0)
            act = self.shape.OnClick.value
            url = {v: k for k, v in JUMPS.items()}.get(act, "")
            if act in ("DOCUMENT", "BOOKMARK"):
                url = ("#" if act == "BOOKMARK" else "") + self.shape.Bookmark
            return None, url
        t = sel.String
        e = sel.Text.createEnumeration()
        while e.hasMoreElements() and t:
            p = e.nextElement().createEnumeration()
            while p.hasMoreElements():
                x = p.nextElement()
                if x.TextPortionType == "TextField" and hasattr(x.TextField, "URL") and x.TextField.Representation == t:
                    return t, x.TextField.URL
        return (None if "\n" in t else t), ""

    # -- the places in this document: [label, address, [places below]]
    def places_word(self):
        heads, marks, stack = [], [], [(0, None)]
        stack[0] = (0, heads)
        e, i = self.doc.Text.createEnumeration(), -1
        while e.hasMoreElements():
            p, i = e.nextElement(), i + 1
            if p.supportsService("com.sun.star.text.Paragraph") and p.OutlineLevel > 0 and p.String.strip():
                row = [p.String.strip()[:80], "heading:%d" % i, []]
                while stack[-1][0] >= p.OutlineLevel:
                    stack.pop()
                stack[-1][1].append(row)
                stack.append((p.OutlineLevel, row[2]))
        for n in self.doc.Bookmarks.ElementNames:
            if n[:1] != "_":
                marks.append([n, "#" + n, []])
        return [["Top of the Document", "top:", []], ["Headings", "", heads], ["Bookmarks", "", sorted(marks, key=lambda x: x[0].lower())]]

    def places_excel(self):
        def quoted(n): return n if re.fullmatch(r"\w+", n) else "'" + n.replace("'", "''") + "'"
        names = self.doc.NamedRanges
        return [["Cell Reference", "", [[n, "#%s." % quoted(n), []] for n in self.doc.Sheets.ElementNames]],
                ["Defined Names", "", [[n, "#" + n, []] for n in sorted(names.ElementNames, key=str.lower)]]]

    def places_powerpoint(self):
        ps, out = self.doc.DrawPages, []
        for i in range(ps.Count):
            p = ps.getByIndex(i)
            title = next((x.String for x in (p.getByIndex(k) for k in range(p.Count)) if x.ShapeType == "com.sun.star.presentation.TitleTextShape" and not x.IsEmptyPresentationObject), "")
            out.append(["%d. %s" % (i + 1, " ".join(title.split()) or "Slide %d" % (i + 1)), "#" + p.Name, []])
        if self.shape is None and ps.Count:                     # in a text LibreOffice only knows slides
            jump = {"First Slide": out[0][1], "Last Slide": out[-1][1]}
        else:
            jump = {"First Slide": "jump:first", "Last Slide": "jump:last", "Next Slide": "jump:next", "Previous Slide": "jump:prev"}
        return [[k, v, []] for k, v in jump.items()] + [["Slide Titles", "", out]]

    def recent(self):
        out = []
        try:
            h = self.s.conf("Histories/Histories").getByName("PickList")
            order, items = h.getByName("OrderList"), h.getByName("ItemList")
            for k in sorted(order.ElementNames, key=int):
                u = order.getByName(k).HistoryItemRef
                if items.hasByName(u) and u.startswith("file:"):
                    out.append(u)
        except Exception:
            pass
        return out

    def links(self):
        out = []
        if self.app == "word":
            e = self.doc.Text.createEnumeration()
            while e.hasMoreElements() and len(out) < 100:
                p = e.nextElement()
                if p.supportsService("com.sun.star.text.Paragraph"):
                    q = p.createEnumeration()
                    while q.hasMoreElements():
                        u = q.nextElement().HyperLinkURL
                        if u and u not in out:
                            out.append(u)
        return [u for u in out if not u.startswith("#")]

    def folder(self):
        if self.doc.URL.startswith("file:"):
            return self.doc.URL.rpartition("/")[0]
        return self.s.new("com.sun.star.util.PathSettings").Work

    # -- OK
    def done(self, v):
        url, text = v["url"], v["text"]
        if v.get("create"):
            self.create(v["create"], v["when"] == "now")
        if self.app == "word":
            self.step("Hyperlink", self.do_word, url, text)
        elif self.app == "excel":
            self.step("Hyperlink", self.do_excel, url, text)
        else:
            self.do_powerpoint(url, text)

    def mark(self, r, name):
        name = name[:40]
        have = self.doc.Bookmarks
        if not have.hasByName(name):
            b = self.doc.createInstance("com.sun.star.text.Bookmark")
            b.Name = name
            r.getText().insertTextContent(r, b, False)
        return "#" + name

    def do_word(self, url, text):
        c = self.range
        if url == "top:":                                       # as Word does it: a bookmark with this name
            url = self.mark(self.doc.Text.getStart(), "_top")
        elif url.startswith("heading:"):
            e = self.doc.Text.createEnumeration()
            for _ in range(int(url[8:]) + 1):
                p = e.nextElement()
            url = self.mark(p.getStart(), "_" + re.sub(r"\W+", "_", p.String.strip()))
        if text is not None and text != c.String:
            c.String = text
        c.HyperLinkURL = url
        if not url:
            c.HyperLinkTarget = ""

    def do_excel(self, url, text):
        c = self.cell
        q = url.replace('"', '""')
        m = FORMULA.match(c.Formula)
        if m:
            c.Formula = '=HYPERLINK("%s";%s)' % (q, m.group(2)) if url else "=" + m.group(2)
        elif text is None:                                      # a number or a formula stays what it is
            c.Formula = '=HYPERLINK("%s";%s)' % (q, c.Formula.lstrip("=")) if url else c.Formula
        else:
            c.String = text if not url else ""
            if url:
                f = self.doc.createInstance("com.sun.star.text.TextField.URL")
                f.URL, f.Representation = url, text
                c.insertTextContent(c.createTextCursor(), f, False)

    def do_powerpoint(self, url, text):
        if self.shape is not None:
            sh = self.shape
            act = JUMPS.get(url) or ("BOOKMARK" if url[:1] == "#" else "DOCUMENT" if url else "NONE")
            old, new = (sh.OnClick.value, sh.Bookmark), (act, url[1:] if act == "BOOKMARK" else url if act == "DOCUMENT" else "")

            def put(x):
                sh.OnClick = uno.Enum("com.sun.star.presentation.ClickAction", x[0])
                sh.Bookmark = x[1]
            put(new)
            self.doc.UndoManager.addUndoAction(Step("Hyperlink", lambda: put(old), lambda: put(new)))
            return
        if url[:1] == "#":                                      # a slide without a name of its own: LibreOffice's text knows it as "Slide 3"
            n = re.fullmatch(r"#page(\d+)", url)
            url = "#Slide " + n.group(1) if n else url
        self.s.run(".uno:SetHyperlink", **{"Hyperlink.Text": text or url, "Hyperlink.URL": url, "Hyperlink.Target": "", "Hyperlink.Name": "", "Hyperlink.Type": uno.Any("short", 1)})

    def create(self, url, now):
        ext = url.rpartition(".")[2].lower()
        desk = self.s.new("com.sun.star.frame.Desktop")
        d = desk.loadComponentFromURL("private:factory/" + MAKER.get(ext, "swriter"), "_blank", 0, props(Hidden=True))
        try:
            d.storeToURL(url, props(FilterName=FILTER.get(ext, "MS Word 97"), Overwrite=False))
        finally:
            d.close(True)
        if now:
            desk.loadComponentFromURL(url, "_blank", 0, ())
