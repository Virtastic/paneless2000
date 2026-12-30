# The work behind Word 2000's Index and Tables and Mark Index Entry (/usr/lib/paneless/office-options/wordindex.py).  TAKEN: see paneless_word.py, "take".
import uno

from paneless_boxes import Box, log
from paneless_options import _open, first_thread
from paneless_word import SLANT
from paneless_wordformat import Open
from paneless_wordmore import BUILT, Caption, body, each

SERVICE = {"x": "DocumentIndex", "c": "ContentIndex", "f": "IllustrationsIndex"}
LANGS = [("en-US", "English (U.S.)"), ("en-GB", "English (U.K.)"), ("fr-FR", "French"), ("de-DE", "German"), ("el-GR", "Greek"), ("it-IT", "Italian"), ("es-ES", "Spanish")]
# the looks of Word's formats: (bold, italic, underlined, capitals: 1 all, 4 small, size, inches before, after) of the first three levels
LOOKS = {"Classic": ((1, 0, 0, 1, 10, 6, 6), (0, 0, 0, 4, 10, 0, 0), (0, 1, 0, 0, 10, 0, 0)), "Distinctive": ((1, 1, 0, 0, 12, 6, 0), (1, 0, 0, 0, 11, 6, 0), (0, 0, 0, 0, 10, 0, 0)),
         "Fancy": ((1, 0, 1, 1, 11, 18, 18), (1, 0, 0, 4, 11, 0, 0), (0, 0, 0, 4, 11, 0, 0)), "Modern": ((1, 0, 0, 1, 12, 18, 0), (1, 0, 0, 0, 10, 12, 0), (0, 0, 0, 0, 10, 0, 0)),
         "Formal": ((1, 0, 0, 1, 10, 6, 6), (0, 0, 0, 4, 10, 0, 0), (0, 1, 0, 0, 10, 0, 0)), "Simple": ((1, 0, 0, 0, 12, 6, 0), (0, 1, 0, 0, 10, 0, 0), (0, 0, 0, 0, 10, 0, 0)),
         "Bulleted": ((1, 0, 0, 0, 10, 0, 0), (0, 0, 0, 0, 10, 0, 0), (0, 0, 0, 0, 10, 0, 0))}


def token(**d):
    out = []
    for k, v in d.items():
        p = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        p.Name, p.Value = k, v
        out.append(p)
    return tuple(out)


def kind_of(o):
    return next((k for k, n in SERVICE.items() if o.supportsService("com.sun.star.text." + n)), None)


class IndexTables(Box):
    kind = "IndexTables"

    def here(self):
        """the index or table the pointer stands in"""
        vc = self.s.ctrl.getViewCursor()
        sec = vc.TextSection
        while sec is not None:
            for i in range(self.doc.getDocumentIndexes().getCount()):
                o = self.doc.getDocumentIndexes().getByIndex(i)
                a = o.getAnchor()
                try:
                    if vc.getText().compareRegionStarts(a, vc.getStart()) >= 0 and vc.getText().compareRegionEnds(a, vc.getStart()) <= 0:
                        return o
                except Exception:
                    pass
            sec = sec.getParentSection()
        return None

    def values(self):
        loc = self.doc.CharLocale
        lang = "%s-%s" % (loc.Language, loc.Country)
        v = {"x_type": "in", "x_cols": 2, "x_lang": lang if lang in dict(LANGS) else "en-US", "x_right": False, "x_lead": "", "x_form": "From template",
             "c_page": True, "c_right": True, "c_lead": ".", "c_form": "From template", "c_levels": 3,
             "f_page": True, "f_right": True, "f_lead": ".", "f_form": "From template", "f_label": "Figure", "f_whole": True}
        seq = Caption.sequences(self)
        labels = sorted(set(BUILT) | {k for k, m in seq.items() if m.DependentTextFields}, key=str.lower)
        tab = "Index"
        o = self.here()
        if o is not None:
            k = kind_of(o)
            if k == "x":
                v.update(x_type="run" if o.IsCommaSeparated else "in", x_cols=max(1, o.TextColumns.getColumnCount()))
                f = o.LevelFormat.getByIndex(2)
                tab = "Index"
            elif k:
                tab = "Table of Contents" if k == "c" else "Table of Figures"
                f = o.LevelFormat.getByIndex(1)
                if k == "c":
                    v["c_levels"] = o.Level
                else:
                    v.update(f_label=o.LabelCategory if o.LabelCategory in labels else "Figure", f_whole=o.LabelDisplayType != 6)
            if k:
                parts = [{p.Name: p.Value for p in t} for t in f]
                stop = next((t for t in parts if t.get("TokenType") == "TokenTabStop"), None)
                v[k + "_right"] = stop is not None
                if stop:
                    fill = stop.get("TabStopFillCharacter", " ")
                    v[k + "_lead"] = fill if fill in ".-_" else ""
                if k != "x":
                    v[k + "_page"] = any(t.get("TokenType") == "TokenPageNumber" for t in parts)
        heads = {"Heading %d" % i: i for i in range(1, 10)}
        std = {n: (i if i <= v["c_levels"] else 0) for n, i in heads.items()}
        used = [s.Name for s in self.doc.StyleFamilies.getByName("ParagraphStyles") if s.isInUse() and s.Name not in heads and not s.Name.startswith("Contents")]
        styles = dict(std, **{n: 0 for n in sorted(used, key=str.lower)})
        if o is not None and kind_of(o) == "c" and o.CreateFromLevelParagraphStyles:
            styles = {n: 0 for n in styles}
            for i in range(9):
                for n in o.LevelParagraphStyles.getByIndex(i):
                    styles[n] = i + 1
        return {"values": v, "tab": tab, "labels": labels, "langs": LANGS, "styles": styles, "std": std, "old": kind_of(o) if o is not None else None, "locked": self.doc.isReadonly()}

    def done(self, v):
        if v["act"] == "mark":
            first_thread(self.ctx, lambda: MarkEntry.opened(self.s.frame) or MarkEntry(self.ctx, self.s.frame, "word"))
            return
        if self.doc.isReadonly():
            return
        if v["act"] == "auto":
            return self.auto()
        old = self.here()
        if old is not None and kind_of(old) == v["page"]:
            old = old if v["replace"] else None
        else:
            old = None
        self.step({"x": "Insert Index", "c": "Insert Table of Contents", "f": "Insert Table of Figures"}[v["page"]], self.work, v, old)

    def work(self, v, old):
        k, doc = v["page"], self.doc
        if old is not None:
            o = old
        else:
            o = doc.createInstance("com.sun.star.text." + SERVICE[k])
        o.Title = ""
        if k == "c":
            o.Level = v["c_levels"]
            st = v["styles"]
            own = bool(st) and st != {n: (int(n[8:]) if n.startswith("Heading ") and n[8:].isdigit() and int(n[8:]) <= v["c_levels"] else 0) for n in st}
            o.CreateFromOutline, o.CreateFromLevelParagraphStyles, o.CreateFromMarks = not own, own, False
            if own:
                for i in range(9):
                    uno.invoke(o.LevelParagraphStyles, "replaceByIndex", (i, uno.Any("[]string", tuple(n for n, lv in st.items() if lv == i + 1))))
        elif k == "f":
            o.CreateFromLabels, o.LabelCategory, o.LabelDisplayType = True, v["f_label"], 2 if v["f_whole"] else 6         # com.sun.star.text.ReferenceFieldPart
        else:
            o.IsCommaSeparated = v["x_type"] == "run"
            o.UseCombinedEntries, o.UsePP, o.UseDash, o.IsCaseSensitive, o.UseAlphabeticalSeparators = True, False, False, True, False
            loc = uno.createUnoStruct("com.sun.star.lang.Locale")
            loc.Language, loc.Country = v["x_lang"].split("-")
            o.Locale = loc
        self.format(o, k, v)
        if old is None:
            vc = self.s.ctrl.getViewCursor()
            c = vc.getText().createTextCursorByRange(vc.getStart())
            if not c.isStartOfParagraph():
                c.getText().insertControlCharacter(c, 0, False)
            c.getText().insertTextContent(c, o, False)
        if k == "x":
            cols = doc.createInstance("com.sun.star.text.TextColumns")
            cols.setColumnCount(v["x_cols"])
            if v["x_cols"] > 1:
                cols.AutomaticDistance = 1270
            o.TextColumns = cols
        self.look(k, v[k + "_form"])
        o.update()

    def format(self, o, k, v):
        """number, leader and place of the page number in every level"""
        f = o.LevelFormat
        number = token(TokenType="TokenPageNumber", CharacterStyleName="")
        deep = k == "x" and self.subs()                             # a main entry without a page would end with the comma
        right = v[k + "_right"] and v[k + "_form"] != "Simple" and not (k == "x" and v["x_type"] == "run")
        for i in range(1, f.getCount()):
            if k == "x" and i == 1:
                continue                                            # the letters between the groups
            row = [token(TokenType="TokenEntryText", CharacterStyleName="")]
            if k == "c":
                row = [token(TokenType="TokenEntryNumber", CharacterStyleName=""), *row]
            link = k != "x"
            if link:                                                # as in Word 2000: a click on the entry leads there
                row = [token(TokenType="TokenHyperlinkStart", CharacterStyleName=""), *row]
            if k == "x" or v[k + "_page"]:
                if right:
                    row.append(token(TokenType="TokenTabStop", TabStopRightAligned=True, TabStopFillCharacter=v[k + "_lead"] or " ", CharacterStyleName="", WithTab=True))
                else:
                    row.append(token(TokenType="TokenText", Text=", " if k == "x" and not deep else "  ", CharacterStyleName=""))
                row.append(number)
            if link:
                row.append(token(TokenType="TokenHyperlinkEnd"))
            uno.invoke(f, "replaceByIndex", (i, uno.Any("[][]com.sun.star.beans.PropertyValue", tuple(row))))

    def subs(self):
        """is there a subentry in the document?"""
        for p in body(self.doc):
            e = p.createEnumeration()
            while e.hasMoreElements():
                q = e.nextElement()
                if q.TextPortionType == "DocumentIndexMark" and q.DocumentIndexMark.PrimaryKey:
                    return True
        return False

    def look(self, k, name):
        looks = LOOKS.get(name)
        if not looks:
            return
        ps = self.doc.StyleFamilies.getByName("ParagraphStyles")
        for i, n in enumerate({"c": ["Contents %d" % j for j in range(1, 10)], "x": ["Index 1", "Index 2", "Index 3"], "f": ["Figure Index 1"]}[k]):
            if ps.hasByName(n):
                bold, slant, line, case, size, before, after = looks[min(i, 2)]
                if k != "c":
                    bold, before, after = bold if name in ("Fancy",) else 0, 0, 0
                st = ps.getByName(n)
                st.CharWeight, st.CharPosture, st.CharUnderline, st.CharCaseMap, st.CharHeight = 150.0 if bold else 100.0, SLANT(bool(slant)), line, case, float(size)
                st.ParaTopMargin, st.ParaBottomMargin = round(before * 35.28), round(after * 35.28)

    def auto(self):
        """AutoMark...: a document with a table, the words to look for on the left, their entries on the right"""
        pick = self.s.new("com.sun.star.ui.dialogs.FilePicker")
        pick.setTitle("Open Index AutoMark File")
        pick.appendFilter("Word Documents", "*.doc;*.dot;*.docx;*.rtf;*.odt")
        if not pick.execute():
            return
        d = self.s.new("com.sun.star.frame.Desktop").loadComponentFromURL(pick.getFiles()[0], "_blank", 0, token(Hidden=True, ReadOnly=True))
        rows = []
        try:
            for i in range(d.getTextTables().getCount()):
                t = d.getTextTables().getByIndex(i)
                for r in range(t.getRows().getCount()):
                    a, b = t.getCellByPosition(0, r).getString().strip(), t.getCellByPosition(1, r).getString().strip() if t.getColumns().getCount() > 1 else ""
                    if a:
                        rows.append((a, b or a))
        finally:
            d.close(True)

        def work():
            for a, b in rows:
                main, _, sub = b.partition(":")
                mark_all(self.doc, a, main.strip(), sub.strip(), False)
        if rows:
            self.step("AutoMark Index Entries", work)


def mark(doc, where, main, sub, bold, chosen=False):
    m = doc.createInstance("com.sun.star.text.DocumentIndexMark")
    if sub:
        m.PrimaryKey, m.AlternativeText = main, sub
    else:
        m.AlternativeText = main
    m.IsMainEntry = bold
    where.getText().insertTextContent(where, m, False)


def mark_all(doc, what, main, sub, bold):
    """as Word: the first place in every paragraph where the words stand, written the same way"""
    for p in list(body(doc)):
        i = p.getString().find(what)
        if i >= 0 and not p.ParaStyleName.startswith(("Contents", "Index", "Figure Index")):
            c = p.getText().createTextCursorByRange(p.getStart())
            q = 0
            while c.getString() != what and q < 32000:              # (letters are counted as LibreOffice counts them)
                c.collapseToStart()
                c.goRight(1 if q else i, False)
                c.goRight(len(what), True)
                q += 1
                if q > 40:
                    break
            if c.getString() == what:
                c.collapseToEnd()
                mark(doc, c, main, sub, bold)


class MarkEntry(Open):
    kind = "MarkEntry"

    def chosen(self):
        try:
            t = self.s.ctrl.getViewCursor().getString()
        except Exception:
            return ""
        return t.strip() if "\n" not in t.strip() and len(t) < 200 else ""

    def values(self):
        t = self.chosen()
        return {"values": {"main": t, "sub": "", "where": "page", "bold": False}, "chosen": t, "locked": self.doc.isReadonly()}

    def answer(self, m):
        d = m.get("ask")
        if not d:
            return
        if _open:
            _open[0].tell({"show": True})
            return
        try:
            if d["act"] == "look":
                self.tell({"chosen": self.chosen()})
            elif not self.doc.isReadonly():
                self.step("Mark Index Entry", self.work, d)
        except Exception as e:
            log("index", type(e).__name__, e)

    def work(self, d):
        if d["act"] == "all" and d["text"]:
            return mark_all(self.doc, d["text"], d["main"], d["sub"], d["bold"])
        vc = self.s.ctrl.getViewCursor()
        mark(self.doc, vc.getText().createTextCursorByRange(vc.getEnd()), d["main"], d["sub"], d["bold"])


TAKEN = {".uno:InsertMultiIndex": IndexTables}
