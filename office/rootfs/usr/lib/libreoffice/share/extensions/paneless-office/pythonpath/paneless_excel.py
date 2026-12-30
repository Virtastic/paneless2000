# The work behind Excel 2000's Sort box (/usr/lib/paneless/office-options/excelboxes.py), done with LibreOffice's own sort of a range of cells.
import uno

from paneless_boxes import Box, props

last = {}                                       # what was chosen for a list the last time, until the program ends


class Sort(Box):
    kind = "Sort"

    def begin(self, frame, app):
        self.was = None
        return super().begin(frame, app)

    def values(self):
        sel = self.doc.CurrentSelection
        if not hasattr(sel, "RangeAddress"):
            raise ValueError("more than one range")             # LibreOffice says so itself
        sheet = sel.Spreadsheet
        c = sheet.createCursorByRange(sel)
        c.collapseToCurrentRegion()
        a, b = sel.RangeAddress, c.RangeAddress
        one = (a.StartColumn, a.StartRow) == (a.EndColumn, a.EndRow) or sel.IsMerged
        self.region = sheet.getCellRangeByPosition(b.StartColumn, b.StartRow, b.EndColumn, b.EndRow)
        used = sheet.createCursor()                              # whole columns: only as far as something stands in them
        used.gotoEndOfUsedArea(False)
        end = used.RangeAddress
        self.chosen = self.region if one else sheet.getCellRangeByPosition(a.StartColumn, a.StartRow, max(a.StartColumn, min(a.EndColumn, max(end.EndColumn, b.EndColumn))),
                                                                          max(a.StartRow, min(a.EndRow, max(end.EndRow, b.EndRow))))
        r, q = self.region.RangeAddress, self.chosen.RangeAddress
        more = not one and (r.StartColumn < q.StartColumn or r.EndColumn > q.EndColumn)
        for x in (self.region, self.chosen):
            if x.IsMerged or sheet.isProtected():
                raise ValueError("merged or protected")          # LibreOffice says so itself
        if q.StartRow == q.EndRow and q.StartColumn == q.EndColumn and not self.chosen.getCellByPosition(0, 0).String:
            raise ValueError("no list")
        lists = self.s.new("com.sun.star.sheet.GlobalSheetSettings").UserLists
        return {"values": {}, "warn": more, "lists": [x.replace(",", ", ") for x in lists], "ranges": {"region": self.about(self.region), "chosen": self.about(self.chosen)}}

    def key(self, x):
        a = x.RangeAddress
        return self.doc.RuntimeUID, a.Sheet, a.StartColumn, a.StartRow, a.EndColumn

    def about(self, x):
        """names of the columns and rows, whether the first row looks like a header, and what was chosen before"""
        a = x.RangeAddress
        rows, cols = a.EndRow - a.StartRow + 1, a.EndColumn - a.StartColumn + 1
        letters = [self.s.doc.Sheets.getByIndex(a.Sheet).Columns.getByIndex(a.StartColumn + i).Name for i in range(min(cols, 1024))]
        first = [x.getCellByPosition(i, 0) for i in range(len(letters))]
        header = False
        if rows > 1:
            texts = [c.Type.value == "TEXT" or (c.Type.value == "FORMULA" and c.FormulaResultType2 == 2) for c in first]
            below = [x.getCellByPosition(i, 1) for i in range(len(letters))]
            other = any(t and b.Type.value == "VALUE" for t, b in zip(texts, below))
            bold = any(c.CharWeight != b.CharWeight or c.CellBackColor != b.CellBackColor for c, b in zip(first, below) if c.String)
            header = all(t or not c.String for t, c in zip(texts, first)) and any(texts) and (other or bold)
        return {"heads": [c.String or "(Column %s)" % n for c, n in zip(first, letters)], "columns": ["Column " + n for n in letters],
                "rows": ["Row %d" % (a.StartRow + i + 1) for i in range(min(rows, 1000))], "header": header, "before": last.get(self.key(x))}

    def done(self, v):
        x = self.region if v["range"] == "region" else self.chosen
        last[self.key(x)] = {k: v[k] for k in ("keys", "header", "case", "list", "across")}
        fields = []
        for i, up in v["keys"]:
            f = uno.createUnoStruct("com.sun.star.table.TableSortField")
            f.Field, f.IsAscending, f.IsCaseSensitive = i, up, v["case"]
            fields.append(f)
        d = props(IsSortColumns=v["across"], ContainsHeader=v["header"] and not v["across"], BindFormatsToContent=True, IsUserListEnabled=v["list"] >= 0,
                  UserListIndex=max(0, v["list"]))
        fs = props(SortFields=None)[0]
        fs.Value = uno.Any("[]com.sun.star.table.TableSortField", tuple(fields))
        x.sort(d + (fs,))
        self.doc.CurrentController.select(x)
