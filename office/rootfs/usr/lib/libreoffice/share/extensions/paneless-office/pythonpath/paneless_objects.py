# Insert > Object and Edit > Links of Office 2000.  The windows are in /usr/lib/paneless/office-options/objectboxes.py.
import uno
from com.sun.star.awt import Point, Size

from paneless_boxes import Box, Step, props

CLASS = {"equation": "078B7ABA-54FC-457F-8551-6147E776A997", "chart": "12DCAE26-281F-416F-A234-C3086127382E", "sheet": "47BBB4CB-CE4C-4E80-A591-42D9AE74950F",
         "show": "9176E48A-637A-4D1F-803B-99D9BFAC1047", "drawing": "4BAB8970-8A3B-45B3-991C-CBEEAC6BD5E3", "document": "8BC6B165-B1B2-4EDD-AA47-DAE2EE689DD6"}
KIND = {**dict.fromkeys(("doc", "docx", "rtf", "odt", "dot", "txt", "htm", "html"), "document"), **dict.fromkeys(("xls", "xlsx", "ods", "csv", "xlt"), "sheet")}


class InsertObject(Box):
    kind = "InsertObject"

    def values(self):
        if self.doc.isReadonly():
            raise ValueError("the document cannot be changed")
        return {"values": {"file": "", "link": False}, "folder": self.s.new("com.sun.star.util.PathSettings").Work, "kinds": sorted(KIND)}

    def done(self, v):
        if self.app == "word":
            self.step("Insert Object", self.put, v)
        else:                                                   # LibreOffice does not record a drawing that is put in from here
            self.put(v)
            self.doc.UndoManager.addUndoAction(Step("Insert Object", lambda: self.page.remove(self.made), lambda: self.put(v)))
        if v["do"] == "new":
            self.s.ctrl.select(self.made)
            self.s.run(".uno:ObjectMenue", VerbID=uno.Any("short", 0))

    def put(self, v):
        url = v.get("file")
        what = v.get("type") or KIND.get(url.rpartition(".")[2].lower())
        if self.app == "word":
            o = self.made = self.doc.createInstance("com.sun.star.text.TextEmbeddedObject")
            o.CLSID = CLASS[what]
            c = self.s.ctrl.ViewCursor
            c.Text.insertTextContent(c, o, True)
            inner = o.ExtendedControlOverEmbeddedObject
            if url:
                inner.changeState(1)
                self.fill(inner.Component, url, what)
            return
        page = self.page = self.s.ctrl.ActiveSheet.DrawPage if self.app == "excel" else self.s.ctrl.CurrentPage
        o = self.made = self.doc.createInstance("com.sun.star.drawing.OLE2Shape")
        page.add(o)
        o.Size = Size(3000, 1000) if what == "equation" else Size(10000, 7000)
        if self.app == "excel":
            sel = self.s.ctrl.Selection
            o.Position = sel.Position if hasattr(sel, "Position") else Point(0, 0)
        else:
            o.Position = Point((page.Width - o.Size.Width) // 2, (page.Height - o.Size.Height) // 2)
        if v.get("link"):
            o.LinkURL = url
        else:
            o.CLSID = CLASS[what]
            if url:
                self.fill(o.Model, url, what)

    def fill(self, m, url, what):
        """the file's contents go into the new object"""
        if what == "document":
            m.Text.createTextCursor().insertDocumentFromURL(url, ())
            return
        src = self.s.new("com.sun.star.frame.Desktop").loadComponentFromURL(url, "_blank", 0, props(Hidden=True))
        try:
            old = list(m.Sheets.ElementNames)
            for i, n in enumerate(old):
                m.Sheets.getByName(n).Name = "paneless%d" % i
            for i, n in enumerate(src.Sheets.ElementNames):
                m.Sheets.importSheet(src, n, i)
            for i in range(len(old)):
                m.Sheets.removeByName("paneless%d" % i)
        finally:
            src.close(True)


class Links(Box):
    kind = "Links"

    def values(self):
        rows = self.rows()
        if not rows:
            raise ValueError("no link that can be changed here")
        return {"values": {}, "rows": rows, "folder": self.s.new("com.sun.star.util.PathSettings").Work, "locked": self.doc.isReadonly()}

    def found(self):
        """[(what, the thing, its address, the part of the file)]"""
        out, d = [], self.doc
        if self.app == "excel":
            if d.ExternalDocLinks.ElementNames or d.DDELinks.ElementNames:
                raise ValueError("links in formulas")           # only LibreOffice's own box can break those
            for n in d.Sheets.ElementNames:
                sh = d.Sheets.getByName(n)
                if sh.LinkMode.value != "NONE":
                    out.append(("Worksheet", sh, sh.LinkUrl, sh.LinkSheetName))
            for i in range(d.AreaLinks.Count):
                a = d.AreaLinks.getByIndex(i)
                out.append(("Worksheet", a, a.Url, a.SourceArea))
            pages = [d.Sheets.getByIndex(i).DrawPage for i in range(d.Sheets.Count)]
        elif self.app == "word":
            secs = d.TextSections
            for n in secs.ElementNames:
                s = secs.getByName(n)
                if s.FileLink.FileURL:
                    out.append(("Document", s, s.FileLink.FileURL, s.LinkRegion))
            pages = [d.GraphicObjects]
        else:
            pages = [d.DrawPages.getByIndex(i) for i in range(d.DrawPages.Count)]
        for p in pages:
            for i in range(p.Count):
                x = p.getByIndex(i)
                g = getattr(x, "Graphic", None)
                if g is not None and getattr(g, "Linked", False):
                    out.append(("Picture", x, g.OriginURL, ""))
                elif getattr(x, "LinkURL", ""):
                    out.append(("Object", x, x.LinkURL, ""))
        return out

    def rows(self):
        return [[u, item, what] for what, _x, u, item in self.found()]

    def asked(self, m):
        what, x, url, item = self.found()[m["row"]]
        act = m["act"]
        if act == "open":
            self.s.new("com.sun.star.system.SystemShellExecute").execute(url, "", 1)                # 1: addresses only, never a program
        elif act == "update":
            self.renew(what, x, url)
        elif act == "change":
            self.step("Links", self.change, what, x, m["url"])
        elif act == "break":
            self.step("Links", self.cut, what, x)
        return {"rows": self.rows()}

    def renew(self, what, x, url):
        if what == "Worksheet":
            (x if hasattr(x, "refresh") else self.doc.SheetLinks.getByName(url)).refresh()
        elif what == "Document":
            self.s.run(".uno:UpdateAllLinks")
        else:
            self.change(what, x, url)

    def graphic(self, url, linked):
        return self.s.new("com.sun.star.graphic.GraphicProvider").queryGraphic(props(URL=url, LoadAsLink=linked))

    def change(self, what, x, url):
        if what == "Worksheet" and hasattr(x, "LinkMode"):
            x.link(url, x.LinkSheetName, "", "", x.LinkMode)
        elif what == "Worksheet":
            x.Url = url
        elif what == "Document":
            f = x.FileLink
            f.FileURL, f.FilterName = url, ""
            x.FileLink = f
        elif what == "Picture":
            self.set_picture(x, self.graphic(url, True))
        else:
            x.LinkURL = url

    def cut(self, what, x):
        if what == "Worksheet" and hasattr(x, "LinkMode"):
            x.LinkMode = uno.Enum("com.sun.star.sheet.SheetLinkMode", "NONE")
        elif what == "Worksheet":
            links = self.doc.AreaLinks
            for i in range(links.Count):
                if links.getByIndex(i).Url == x.Url and links.getByIndex(i).SourceArea == x.SourceArea:
                    links.removeByIndex(i)
                    break
        elif what == "Document":
            f = x.FileLink
            f.FileURL = ""
            x.FileLink = f
        elif what == "Picture":
            self.set_picture(x, self.graphic(x.Graphic.OriginURL, False))
        else:
            raise ValueError("an object")

    def set_picture(self, x, g):
        old = x.Graphic
        x.Graphic = g
        if self.app != "word":                                  # a drawing's own picture is not recorded by LibreOffice
            self.doc.UndoManager.addUndoAction(Step("Links", lambda: setattr(x, "Graphic", old), lambda: setattr(x, "Graphic", g)))


class TrackExcel(Box):
    """Highlight Changes of Excel"""
    kind = "TrackExcel"

    def values(self):
        return {"values": {"track": self.doc.RecordChanges}, "locked": self.doc.IsRecordChangesProtected}

    def done(self, v):
        if v["track"] != self.doc.RecordChanges and not self.doc.IsRecordChangesProtected:
            self.doc.RecordChanges = v["track"]
