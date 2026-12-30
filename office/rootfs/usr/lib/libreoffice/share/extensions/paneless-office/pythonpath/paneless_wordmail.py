# The work behind Word 2000's Envelopes and Labels (/usr/lib/paneless/office-options/wordmail.py).  TAKEN: see paneless_word.py, "take".
import uno

from paneless_boxes import Box
from paneless_word import INCH, Locked, MM
from paneless_wordformat import OneFont
from paneless_wordindex import token
from paneless_wordmore import each, fonts

STYLE = "Envelope"                                                  # the page style
BACK, TO = "Envelope Return", "Envelope Address"                     # Word's own names of the two paragraph styles


class Mail(Box):
    kind = "Mail"
    last = {}                                                       # what was chosen in this session

    def address(self):
        """the chosen text, or the first few short lines that look like the address of a letter"""
        try:
            t = self.s.ctrl.getViewCursor().getString().strip()
        except Exception:
            t = ""
        if t and len(t) < 400:
            return t.replace("\r", "\n")
        rows, n = [], 0
        for p in each(self.doc.getText()):
            n += 1
            if n > 60:
                break
            x = p.getString().strip() if p.supportsService("com.sun.star.text.Paragraph") and p.ParaStyleName not in (BACK, TO) else ""
            if x and len(x) <= 48 and not x.endswith((".", ":")):
                rows += x.split("\n")
                continue
            if 3 <= len(rows) <= 6 and any(c.isdigit() for c in "".join(rows)):
                return "\n".join(rows)
            rows = []
        return "\n".join(rows) if 3 <= len(rows) <= 6 and any(c.isdigit() for c in "".join(rows)) else ""

    def there(self):
        ps = self.doc.StyleFamilies.getByName("PageStyles")
        return ps.hasByName(STYLE) and ps.getByName(STYLE).isInUse()

    def owner(self):
        name = " ".join(x for x in (self.s.get("UserProfile/Data", n) or "" for n in ("givenname", "sn")) if x)
        text = self.s.address()
        return "\n".join(x for x in (name, text) if x) if text else ""

    def looks(self):
        styles = self.doc.StyleFamilies.getByName("ParagraphStyles")
        out, names = {}, None
        for k, n in (("to", TO), ("back", BACK)):
            st = styles.getByName(n if styles.hasByName(n) else "Standard")
            v, more = OneFont(self.s, st).look()
            names = more.pop("fonts")
            if not styles.hasByName(n):
                v.update(font="Arial", size="12" if k == "to" else "10")
            out[k] = dict(more, values=v)
        return out, names

    def values(self):
        looks, names = self.looks()
        label = self.last.get("product") or {"name": "5160", "kind": "Address", "top": .5, "side": .19, "vp": 1, "hp": 2.75, "h": 1, "w": 2.63, "across": 3, "down": 10, "pw": 8.5, "ph": 11, "maker": "Avery standard"}
        return {"values": {"omit": False, "use": False, "one": "all", "row": 1, "col": 1}, "to": self.address(), "back": self.owner(), "there": self.there(), "locked": self.doc.isReadonly(),
                "envelope": self.last.get("envelope") or {"size": 0, "w": 9.5, "h": 4.125}, "label": label, "looks": looks, "fonts": names,
                "printers": bool(self.s.new("com.sun.star.awt.PrinterServer").getPrinterNames())}

    def done(self, v):
        self.last.update(envelope=v["envelope"], product=v["product"])
        if v["keep"]:
            rows = v["back"].split("\n")
            name = " ".join(x for x in (self.s.get("UserProfile/Data", n) or "" for n in ("givenname", "sn")) if x)
            self.s.set_address("\n".join(rows[1:] if name and rows[0].strip() == name else rows))
        if v["page"] == "e" and v["act"] == "make":
            if not self.doc.isReadonly():
                self.step("Envelope", self.envelope, self.doc, v)
            return
        desk = self.s.new("com.sun.star.frame.Desktop")
        printing = v["act"] == "print"
        d = desk.loadComponentFromURL("private:factory/swriter", "_blank", 0, token(Hidden=True) if printing else ())
        try:
            (self.envelope if v["page"] == "e" else self.labels)(d, v)
            if printing:
                d.print(token(Wait=True))
            else:
                d.getUndoManager().clear()
        finally:
            if printing:
                d.close(True)

    def styles(self, doc, v):
        ps = doc.StyleFamilies.getByName("ParagraphStyles")
        for k, n, font, size in (("back", BACK, "Arial", 10.0), ("to", TO, "Arial", 12.0)):
            if not ps.hasByName(n):
                st = doc.createInstance("com.sun.star.style.ParagraphStyle")
                ps.insertByName(n, st)
                st.ParentStyle = "Standard"
                st.CharFontName, st.CharHeight = font, size
                st.ParaTopMargin = st.ParaBottomMargin = 0
            for g in v["look"].get(k, []):
                OneFont(self.s, ps.getByName(n)).work(g, set(g["changed"]))

    def envelope(self, doc, v):
        e = v["envelope"]
        pages = doc.StyleFamilies.getByName("PageStyles")
        text = doc.getText()
        side, top = 0.4 if e.get("bleft") is None else e["bleft"], 0.4 if e.get("btop") is None else e["btop"]
        with Locked(doc):                                           # LibreOffice can not take back a change of a page
            if not pages.hasByName(STYLE):
                pages.insertByName(STYLE, doc.createInstance("com.sun.star.style.PageStyle"))
            st = pages.getByName(STYLE)
            st.IsLandscape = True
            st.Width, st.Height = round(e["w"] * MM), round(e["h"] * MM)
            st.LeftMargin, st.TopMargin, st.RightMargin, st.BottomMargin = round(side * MM), round(top * MM), round(min(side, .4) * MM), round(.25 * MM)
        self.styles(doc, v)
        kept = False
        if doc is self.doc and self.there():                        # Change Document: the old envelope goes
            for f in [doc.getTextFrames().getByIndex(i) for i in range(doc.getTextFrames().getCount())]:
                if f.getName().startswith(STYLE):
                    f.dispose()
            olds = []
            for p in each(text):
                if p.supportsService("com.sun.star.text.Paragraph") and p.ParaStyleName in (BACK, TO):
                    olds.append(p)
                else:
                    break
            for p in olds[1:]:
                p.dispose()
            if olds:
                olds[0].setString("")
                kept = True
        c = text.createTextCursor()
        c.gotoStart(False)
        first = next(iter(each(text)))
        if doc is self.doc and not kept:
            name = first.PageDescName
            if not name or name == STYLE:
                name = "Standard"
            if first.supportsService("com.sun.star.text.TextTable"):
                q = doc.createInstance("com.sun.star.text.Paragraph")
                text.insertTextContentBefore(q, first)
                c.gotoStart(False)
            else:
                text.insertControlCharacter(c, 0, False)
            first.PageDescName = name                               # the letter begins on a page of its own
            c.gotoStart(False)
        rows = [] if v["omit"] else [x.strip() for x in v["back"].split("\n")]
        for i, x in enumerate(rows or [""]):
            if i:
                text.insertControlCharacter(c, 0, False)
            c.ParaStyleName = BACK
            for n in ("ParaLeftMargin", "ParaFirstLineIndent", "ParaAdjust", "CharFontName", "CharHeight", "CharWeight", "CharPosture"):
                c.setPropertyToDefault(n)
            text.insertString(c, x, False)
        c.gotoStart(False)
        if not kept:
            c.PageDescName = STYLE
        if v["to"]:
            f = doc.createInstance("com.sun.star.text.TextFrame")
            left, down = e["w"] * .42 if e.get("left") is None else e["left"], e["h"] * .47 if e.get("top") is None else e["top"]
            f.AnchorType = uno.Enum("com.sun.star.text.TextContentAnchorType", "AT_PARAGRAPH")
            f.Width, f.Height = round(max(1, e["w"] - left - .3) * MM), round(max(.4, e["h"] - down - .3) * MM)
            f.setName(STYLE)
            text.insertTextContent(c, f, False)
            f.HoriOrient, f.HoriOrientRelation, f.HoriOrientPosition = 0, 7, round(left * MM)            # 7 = the page
            f.VertOrient, f.VertOrientRelation, f.VertOrientPosition = 0, 7, round(down * MM)
            f.TextWrap = uno.Enum("com.sun.star.text.WrapTextMode", "THROUGH")
            line = uno.createUnoStruct("com.sun.star.table.BorderLine2")
            for n in ("Left", "Right", "Top", "Bottom"):
                setattr(f, n + "Border", line)
                setattr(f, n + "BorderDistance", 0)
            f.BackTransparent = True
            t = f.getText()
            k = t.createTextCursor()
            for i, x in enumerate(v["to"].split("\n")):
                if i:
                    t.insertControlCharacter(k, 0, False)
                k.ParaStyleName = TO
                t.insertString(k, x.strip(), False)

    def labels(self, doc, v):
        p = v["product"]
        st = doc.StyleFamilies.getByName("PageStyles").getByName("Standard")
        st.IsLandscape = p["pw"] > p["ph"]
        st.Width, st.Height = round(p["pw"] * MM), round(p["ph"] * MM)
        gap = p["hp"] - p["w"]
        n = p["across"] + (p["across"] - 1 if gap > .01 else 0)
        wide = p["w"] * p["across"] + (gap * (p["across"] - 1) if gap > .01 else 0)
        st.LeftMargin, st.TopMargin, st.BottomMargin = round(p["side"] * MM), round(p["top"] * MM), 0
        st.RightMargin = max(0, st.Width - st.LeftMargin - round(wide * MM))
        t = doc.createInstance("com.sun.star.text.TextTable")
        t.initialize(p["down"], n)
        text = doc.getText()
        text.insertTextContent(text.createTextCursor(), t, False)
        t.HoriOrient, t.LeftMargin, t.RightMargin = 6, 0, 0
        if n > 1:
            seps, at = t.TableColumnSeparators, 0
            for i, s in enumerate(seps):
                at += p["w"] if n == p["across"] or i % 2 == 0 else gap
                s.Position = round(at / wide * t.TableColumnRelativeSum)
            t.TableColumnSeparators = seps
        b = t.TableBorder2
        for x in ("TopLine", "BottomLine", "LeftLine", "RightLine", "HorizontalLine", "VerticalLine"):
            setattr(b, x, uno.createUnoStruct("com.sun.star.table.BorderLine2"))
        t.TableBorder2 = b
        rest = p["ph"] - p["top"] - p["vp"] * p["down"]             # the paragraph after the table needs a little room on the page
        high = p["vp"] - (max(0, .06 - rest) / p["down"] if rest < .06 else 0)
        rows = t.getRows()
        lines = [x.strip() for x in v["label"].split("\n")]
        one = (int(v["row"]) - 1, int(v["col"]) - 1) if v["one"] == "one" else None
        size = min(12.0, max(5.0, p["h"] * 72 * .9 / max(1, len(lines)) / 1.2))
        for r in range(p["down"]):
            rows.getByIndex(r).Height, rows.getByIndex(r).SizeType, rows.getByIndex(r).IsSplitAllowed = round(high * MM), 1, False
            for c in range(p["across"]):
                if one is not None and one != (r, c):
                    continue
                cell = t.getCellByPosition(c * (2 if n > p["across"] else 1), r)
                cell.VertOrient, cell.LeftBorderDistance, cell.RightBorderDistance = 2, round(.12 * MM), round(.08 * MM)
                k = cell.createTextCursor()
                for i, x in enumerate(lines):
                    if i:
                        cell.insertControlCharacter(k, 0, False)
                    cell.insertString(k, x, False)
                k.gotoStart(False); k.gotoEnd(True)
                k.CharHeight = size
        end = text.createTextCursor()
        end.gotoEnd(False)
        end.CharHeight, end.ParaTopMargin, end.ParaBottomMargin = 1.0, 0, 0


TAKEN = {".uno:InsertEnvelope": Mail}
