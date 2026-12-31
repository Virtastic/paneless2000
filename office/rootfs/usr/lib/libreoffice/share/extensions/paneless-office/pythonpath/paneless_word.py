# The work behind Word 2000's boxes (/usr/lib/paneless/office-options/wordboxes.py): Word Count, Break, Insert Table, Page Numbers, Date and Time,
# Find and Replace, Font, Paragraph, Tabs.  Everything is done with LibreOffice's own functions; "take" opens our box in place of LibreOffice's for a command without values.
import datetime
import functools
import re

import uno
import unohelper
from com.sun.star.frame import XDispatch, XStatusListener
from com.sun.star.document import XEventListener

from paneless_boxes import Box, log, props, show
from paneless_boxes import Step as Plain
from paneless_customize import Ini
from paneless_options import _open, blank, first_thread, renewed

HOME = "Section "                               # names of the page styles that stand for Word's sections
ALL, RIGHT, LEFT = (uno.Enum("com.sun.star.style.PageStyleLayout", n) for n in ("ALL", "RIGHT", "LEFT"))


def note_texts(doc):
    for notes in (doc.getFootnotes(), doc.getEndnotes()):
        for i in range(notes.getCount()):
            yield notes.getByIndex(i)


def paragraphs(text):
    e = text.createEnumeration()
    while e.hasMoreElements():
        p = e.nextElement()
        if p.supportsService("com.sun.star.text.Paragraph"):
            yield p


def lines_of(ctrl, first, last, most=20000):
    """how many lines of the screen lie between two places of one text"""
    vc, n = ctrl.getViewCursor(), 1
    vc.gotoRange(first, False)
    while n < most:
        vc.gotoEndOfLine(False)
        try:
            if vc.getText().compareRegionEnds(vc.getEnd(), last) <= 0:
                break
        except Exception:                       # the pointer has left the text
            break
        if not vc.goRight(1, False):
            break
        n += 1
    return n


class Step(Plain):
    """a line of the Undo list; Locked knows while it is undone or done again"""
    running = False

    def undo(self):
        self.go(self.back)

    def redo(self):
        self.go(self.forth)

    @staticmethod
    def go(fn):
        Step.running = True
        try:
            fn()
        finally:
            Step.running = False


class Quiet:
    """the picture on the screen stands still, and the selection is afterwards what it was"""
    def __init__(self, doc):
        self.doc, self.ctrl = doc, doc.getCurrentController()

    def __enter__(self):
        self.was, self.place = self.ctrl.getSelection(), self.ctrl.getViewData()
        self.doc.lockControllers()

    def __exit__(self, *_):
        self.doc.unlockControllers()
        self.ctrl.restoreViewData(self.place)   # where the page is scrolled to
        self.ctrl.select(self.was)


class WordCount(Box):
    kind = "WordCount"

    def split(self, t):
        more = self.s.get("Writer/WordCount", "AdditionalSeparators") or ""
        return len([w for w in re.split(r"[\s\u200b%s]+" % re.escape(more), t) if w])

    def values(self):
        doc, ctrl = self.doc, self.s.ctrl
        sel = ctrl.getSelection()
        chosen = [sel.getByIndex(i) for i in range(sel.getCount())] if sel is not None and sel.supportsService("com.sun.star.text.TextRanges") else []
        chosen = [r for r in chosen if r.getString()]
        notes = list(note_texts(doc))
        if chosen:
            with Quiet(doc):
                rows = self.part(ctrl, chosen)
        else:
            rows = self.whole(ctrl, notes)
        return {"values": {"notes": bool(notes) and Ini().get("word", "notes", "no") == "yes"}, "counts": rows, "any": bool(notes)}

    def whole(self, ctrl, notes):
        doc = self.doc
        words, marks, paras = doc.WordCount, doc.CharacterCount - len(notes), doc.ParagraphCount       # LibreOffice counts the notes and their signs
        solid = {p.Name: p.Value for p in doc.getDocumentProperties().DocumentStatistics}["NonWhitespaceCharacterCount"] - len(notes)
        pages, lines = ctrl.PageCount, ctrl.LineCount
        less, single = [0, 0, 0, 0, 0], 0
        for n in notes:
            texts = [p.getString() for p in paragraphs(n)]
            for t in texts:
                less[0] += self.split(t); less[1] += len(re.sub(r"\s", "", t)); less[2] += len(t); less[3] += bool(t)
                less[4] += self.wrapped(n, t)
            single += self.alone(n)
        words -= single                     # the signs that stand alone count as words
        with_notes = [words, solid, marks, paras, lines]
        return [[pages] + [max(0, a - b) for a, b in zip(with_notes, less)], [pages] + with_notes]

    @staticmethod
    def alone(note):
        a = note.getAnchor()
        c = a.getText().createTextCursorByRange(a.getStart())
        before = c.goLeft(1, True) and c.getString().strip()
        c.gotoRange(a.getEnd(), False)
        after = c.goRight(1, True) and c.getString().strip()
        return not before and not after

    def wrapped(self, note, t):
        """the lines of a note's paragraph, measured: the pointer would have to go there to count them, and the page would move"""
        c = note.createTextCursor()
        d = uno.createUnoStruct("com.sun.star.awt.FontDescriptor")
        d.Name, d.Height = c.CharFontName, round(c.CharHeight * 96 / 7.2)
        font = self.s.new("com.sun.star.awt.Toolkit").createScreenCompatibleDevice(1, 1).getFont(d)
        st = self.doc.StyleFamilies.getByName("PageStyles").getByName(self.s.ctrl.getViewCursor().PageStyleName)
        room = (st.Width - st.LeftMargin - st.RightMargin) * 960 / 2540
        n, x, blank = 1, font.getStringWidth("0"), font.getStringWidth(" ")
        for w in t.split(" "):
            wide = font.getStringWidth(w)
            if x + wide > room:
                n, x = n + 1, 0
            x += wide + blank
        return n

    def part(self, ctrl, chosen):
        out, pages, vc = [0, 0, 0, 0, 0], set(), ctrl.getViewCursor()
        for r in chosen:
            t = r.getString()
            ps = [x for x in t.split("\n") if x]
            out[0] += self.split(t); out[1] += len(re.sub(r"\s", "", t)); out[2] += len(t.replace("\n", "")); out[3] += len(ps)
            vc.gotoRange(r.getEnd(), False); last = vc.getPage()
            vc.gotoRange(r.getStart(), False); pages.update(range(vc.getPage(), last + 1))
            out[4] += lines_of(ctrl, r.getStart(), r.getEnd())
        return [[len(pages)] + out] * 2

    def answer(self, m):
        if "notes" in m:
            Ini().put("word", "notes", "yes" if m["notes"] else "no")


# ---- sections

def new_section(s, layout=ALL):
    """a page style like the one the pointer stands on; its name"""
    doc = s.doc
    styles = doc.StyleFamilies.getByName("PageStyles")
    now = styles.getByName(s.ctrl.getViewCursor().PageStyleName)
    n = 2
    while styles.hasByName(HOME + str(n)):
        n += 1
    name = HOME + str(n)
    styles.insertByName(name, doc.createInstance("com.sun.star.style.PageStyle"))
    new = styles.getByName(name)
    if layout == ALL and not (now.HeaderIsOn or now.FooterIsOn) and same(now, new):
        return name                             # nothing to copy.  Every other way makes LibreOffice forget the steps before this one
    styles.removeByName(name)
    s.run(".uno:StyleNewByExample", Param=name, Family=uno.Any("short", 8))         # LibreOffice's own copy, with headers and footers
    if not styles.hasByName(name):
        raise RuntimeError("no page style")
    new = styles.getByName(name)
    new.FollowStyle = name
    if new.PageStyleLayout != ALL:
        new.PageStyleLayout = ALL
    if layout != ALL:                           # an odd page: this style for one page, then the plain one
        first = name + " first page"
        s.run(".uno:StyleNewByExample", Param=first, Family=uno.Any("short", 8))
        p = styles.getByName(first)
        p.FollowStyle, p.PageStyleLayout = name, layout
        return first
    return name


def same(a, b):
    for p in a.getPropertySetInfo().getProperties():
        if p.Name in ("FollowStyle", "DisplayName", "ParentStyle", "Hidden", "IsPhysical", "UserDefinedAttributes", "FirstIsShared", "HeaderIsShared", "FooterIsShared", "GridDisplay", "GridPrint") \
                or "Header" in p.Name or "Footer" in p.Name or "ComplexColor" in p.Name:
            continue
        try:
            x, y = getattr(a, p.Name), getattr(b, p.Name)
        except Exception:
            continue
        if p.Name == "TextColumns":
            if x.getColumnCount() > 1 or y.getColumnCount() > 1:
                return False
        elif x != y and not hasattr(x, "getImplementationName"):
            return False
    return True


class Break(Box):
    kind = "Break"
    TITLE = "Break"

    def values(self):
        return {"values": {"kind": "page"}}

    def done(self, v):
        k = v["kind"]
        if k == "page":
            self.s.run(".uno:InsertPagebreak")
        elif k == "column":
            self.s.run(".uno:InsertColumnBreak")
        elif k == "wrap":
            self.step(self.TITLE, self.wrap)
        elif k == "continuous":
            self.step(self.TITLE, self.go_on)
        else:
            style = new_section(self.s, {"next": ALL, "even": LEFT, "odd": RIGHT}[k])
            self.s.run(".uno:InsertBreak", Kind=uno.Any("short", 3), TemplateName=style)

    def wrap(self):
        b = self.doc.createInstance("com.sun.star.text.LineBreak")
        b.Clear = 3                             # below every picture
        vc = self.s.ctrl.getViewCursor()
        vc.getText().insertTextContent(vc.getStart(), b, False)

    def go_on(self):
        """the text from here to the next section becomes a section of its own"""
        vc = self.s.ctrl.getViewCursor()
        text = vc.getText()
        c = text.createTextCursorByRange(vc.getStart())
        if not c.isStartOfParagraph():
            text.insertControlCharacter(c, 0, False)                # a new paragraph
        here = text.createTextCursorByRange(c)
        c.gotoEndOfParagraph(False)
        while True:
            x = text.createTextCursorByRange(c)
            if not x.gotoNextParagraph(False) or x.PageDescName or x.TextSection != here.TextSection:
                break
            x.gotoEndOfParagraph(False)
            c = x
        c.gotoRange(here, True)
        part = self.doc.createInstance("com.sun.star.text.TextSection")
        names, n = self.doc.getTextSections(), 2
        while names.hasByName(HOME + str(n)):
            n += 1
        part.setName(HOME + str(n))
        text.insertTextContent(c, part, True)
        vc.gotoRange(here, False)


# ---- tables

class InsertTable(Box):
    kind = "InsertTable"
    ROLES = (("first-row-start-column", "first-row", "first-row-even-column", "first-row-end-column"), ("first-column", "even-rows", "even-columns", "last-column"),
             ("odd-rows", "odd-columns", "body", "background"), ("last-row-start-column", "last-row", "last-row-even-column", "last-row-end-column"))

    def values(self):
        ini = Ini()
        style = self.doc.StyleFamilies.getByName("PageStyles").getByName(self.s.ctrl.getViewCursor().PageStyleName)
        self.names = self.doc.StyleFamilies.getByName("TableStyles")
        fmt = ini.get("word", "table.style", "")
        return {"values": {"columns": int(ini.get("word", "table.columns", "5")), "rows": int(ini.get("word", "table.rows", "2")), "fit": ini.get("word", "table.fit", "fixed"),
                           "width": ini.get("word", "table.width", "Auto"), "default": False},
                "style": fmt if fmt and self.names.hasByName(fmt) else "", "contents": False, "widest": round((style.Width - style.LeftMargin - style.RightMargin) / 2540, 1),
                "formats": [[n, self.look(self.names.getByName(n))] for n in self.names.getElementNames() if n != "Default Style"]}

    def look(self, st):
        """how a format draws five rows and five columns"""
        out = []
        for r in range(5):
            row = []
            for c in range(5):
                x = st.getByName(self.ROLES[(0, 1, 2, 1, 3)[r]][(0, 1, 2, 1, 3)[c]])
                color = x.CharColor
                row.append({"back": None if x.BackColor in (-1, None) else x.BackColor & 0xFFFFFF, "color": 0 if color in (-1, None) else color & 0xFFFFFF, "bold": x.CharWeight > 100,
                            "italic": x.CharPosture.value != "NONE", "lines": {k: b.Color & 0xFFFFFF if b.OuterLineWidth or b.LineWidth else None for k, b in
                                                                              (("l", x.LeftBorder), ("t", x.TopBorder), ("r", x.RightBorder), ("b", x.BottomBorder))}})
            out.append(row)
        return out

    def done(self, v):
        if v["default"]:
            for k in ("columns", "rows", "fit", "width", "style"):
                Ini().put("word", "table." + k, str(v[k]))
        tables = self.doc.getTextTables()
        before = set(tables.getElementNames())
        n = 1
        while "Table%d" % n in before:
            n += 1
        name = "Table%d" % n

        def work():
            args = {"TableName": name, "Columns": uno.Any("short", v["columns"]), "Rows": uno.Any("short", v["rows"]), "Flags": 5}
            if v["style"]:
                args["AutoFormat"] = v["style"]
            self.s.run(".uno:InsertTable", **args)
            new = [x for x in tables.getElementNames() if x not in before]
            if not new:
                return
            t = tables.getByName(new[0])
            if v["fit"] == "window":
                t.HoriOrient = 6                # as wide as the page, also when the page changes
            elif v["inches"]:
                t.HoriOrient = 3
                t.Width = round(v["inches"] * 2540) * v["columns"]
        self.step("Insert Table", work)


# ---- page numbers

STYLES = {"arabic": 4, "dashes": 4, "lower": 1, "upper": 0, "roman": 3, "ROMAN": 2}
ADJUST = {"left": 0, "center": 3, "right": 1}


def adjust(name):
    return uno.Enum("com.sun.star.style.ParagraphAdjust", name.upper())


def number_in(text):
    """(paragraph, field) of a page number that stands alone in its paragraph"""
    if text is None:
        return None
    for p in paragraphs(text):
        got, rest = None, ""
        e = p.createEnumeration()
        while e.hasMoreElements():
            q = e.nextElement()
            if q.TextPortionType == "TextField" and q.TextField.supportsService("com.sun.star.text.TextField.PageNumber"):
                got = q.TextField
            else:
                rest += q.getString()
        if got is not None and not rest.strip(" -"):
            return p, got, "-" in rest
    return None


class PageNumbers(Box):
    kind = "PageNumbers"

    def values(self):
        self.styles = self.doc.StyleFamilies.getByName("PageStyles")
        self.name = self.s.ctrl.getViewCursor().PageStyleName
        st = self.styles.getByName(self.name)
        now = {"where": "footer", "align": "right", "first": True, "format": {"style": "arabic", "go": "on", "start": ""}}
        for where in ("footer", "header"):
            w = where.capitalize()
            if not getattr(st, w + "IsOn"):
                continue
            right = getattr(st, w + ("Text" if getattr(st, w + "IsShared") else "TextRight"))
            got = number_in(right)
            if got:
                p, f, dash = got
                a = p.ParaAdjust.value.lower() if hasattr(p.ParaAdjust, "value") else {0: "left", 3: "center", 1: "right"}.get(p.ParaAdjust, "left")
                a = a if a in ADJUST else "left"
                if not getattr(st, w + "IsShared"):
                    a = {"left": "inside", "right": "outside"}.get(a, a)
                now["where"], now["align"] = where, a
                now["format"]["style"] = "dashes" if dash else {v: k for k, v in STYLES.items() if k != "dashes"}.get(f.NumberingType, "arabic")
                now["first"] = bool(st.FirstIsShared or number_in(getattr(st, w + "TextFirst")))
                break
        par = self.start()
        if par is not None and par.PageNumberOffset is not None and par.PageDescName:
            now["format"].update(go="at", start=par.PageNumberOffset)
        self.was = now
        out = {k: now[k] for k in ("where", "align", "first")}
        return {"values": out, "format": now["format"]}

    def start(self):
        """the paragraph this section begins with"""
        text, vc = self.doc.getText(), self.s.ctrl.getViewCursor()
        first = None
        for p in paragraphs(text):
            if first is None:
                first = p
            elif p.PageDescName:
                try:
                    if text.compareRegionStarts(p.getStart(), vc.getStart()) < 0:       # behind the pointer
                        break
                except Exception:
                    break
                first = p
        return first

    def done(self, v):
        self.step("Page Numbers", self.work, v)

    def work(self, v):
        st, w, f = self.styles.getByName(self.name), v["where"].capitalize(), v["format"]
        with Quiet(self.doc):
            if not getattr(st, w + "IsOn"):
                self.s.run(".uno:InsertPage" + w, PageStyle=st.DisplayName, On=True)    # LibreOffice's command can be undone, the property can not
                st = self.styles.getByName(self.name)
                if not getattr(st, w + "IsOn"):
                    setattr(st, w + "IsOn", True)
            two = v["align"] in ("inside", "outside")
            if getattr(st, w + "IsShared") == two:
                setattr(st, w + "IsShared", not two)
            if v["first"] is False and st.FirstIsShared:
                st.FirstIsShared = False
            a = {"inside": "left", "outside": "right"}.get(v["align"], v["align"])
            if two:
                self.put(getattr(st, w + "TextRight"), w, a, f["style"])
                self.put(getattr(st, w + "TextLeft"), w, {"left": "right", "right": "left"}[a], f["style"])
            else:
                self.put(getattr(st, w + "Text"), w, a, f["style"])
            if not st.FirstIsShared:
                one = getattr(st, w + "TextFirst")
                if v["first"]:
                    self.put(one, w, a, f["style"])
                else:
                    got = number_in(one)
                    if got:
                        self.clear(got[0])
            old = self.was["format"]
            if (f["go"], str(f.get("start") or 0)) != (old["go"], str(old.get("start") or 0)):
                par = self.start()
                if f["go"] == "at":
                    if not par.PageDescName:
                        par.PageDescName = self.name
                    par.PageNumberOffset = uno.Any("short", int(f["start"]))
                elif par.PageDescName:
                    uno.invoke(par, "setPropertyValue", ("PageNumberOffset", uno.Any("void", None)))

    def clear(self, par):
        c = par.getText().createTextCursorByRange(par.getStart())
        c.gotoEndOfParagraph(True)
        c.setString("")
        return c

    def put(self, text, where, align, style):
        got = number_in(text)
        if got:
            c = self.clear(got[0])
        else:
            c = text.createTextCursor()
            c.gotoStart(False)
            if text.getString():                # what stands there stays: the number gets a line of its own
                if where == "Footer":
                    c.gotoEnd(False)
                    text.insertControlCharacter(c, 0, False)
                else:
                    text.insertControlCharacter(c, 0, False)
                    c.gotoStart(False)
        c.ParaAdjust = adjust(align)
        f = self.doc.createInstance("com.sun.star.text.TextField.PageNumber")
        f.NumberingType = STYLES[style]
        f.SubType = uno.Enum("com.sun.star.text.PageNumberType", "CURRENT")
        if style == "dashes":
            text.insertString(c, "- ", False)
        text.insertTextContent(c, f, False)
        if style == "dashes":
            text.insertString(c, " -", False)


# ---- date and time

DATES = ("M/D/YYYY", 'DDDD", "MMMM DD", "YYYY', 'MMMM D", "YYYY', "M/D/YY", "YYYY-MM-DD", "D-MMM-YY", "M.D.YYYY", 'MMM". "D", "YY', "D MMMM YYYY", "MMMM YY", "MMM-YY",
         "M/D/YYYY H:MM AM/PM", "M/D/YYYY H:MM:SS AM/PM", "H:MM AM/PM", "H:MM:SS AM/PM", "HH:MM", "HH:MM:SS")
LANGS = (("409", "en", "US", "English (U.S.)"), ("809", "en", "GB", "English (U.K.)"), ("C0C", "fr", "CA", "French (Canada)"), ("40C", "fr", "FR", "French (France)"),
         ("407", "de", "DE", "German (Germany)"), ("410", "it", "IT", "Italian (Italy)"), ("C0A", "es", "ES", "Spanish (Spain)"), ("80A", "es", "MX", "Spanish (Mexico)"))


def days():
    """now, in days since LibreOffice's day zero"""
    d = datetime.datetime.now() - datetime.datetime(1899, 12, 30)
    return d.days + d.seconds / 86400


class DateTime(Box):
    kind = "DateTime"

    def code(self, lang, i):
        return ("" if lang == "409" else "[$-%s]" % lang) + DATES[i]

    def values(self):
        us = uno.createUnoStruct("com.sun.star.lang.Locale")
        us.Language, us.Country = "en", "US"
        self.us = us
        loc = self.s.ctrl.getViewCursor().CharLocale
        lang = next((x[0] for x in LANGS if (x[1], x[2]) == (loc.Language, loc.Country)), "409")
        have = [x for x in LANGS if x[0] in ("409", "809", lang)]
        sup = self.s.new("com.sun.star.util.NumberFormatsSupplier")
        f = self.s.new("com.sun.star.util.NumberFormatter")
        f.attachNumberFormatsSupplier(sup)
        now, shown = days(), {}
        for x in have:
            shown[x[0]] = [f.convertNumberToString(self.key(sup, self.code(x[0], i)), now) for i in range(len(DATES))]
        ini = Ini()
        return {"values": {"lang": lang, "auto": ini.get("word", "date.auto", "no") == "yes"}, "format": min(int(ini.get("word", "date.format", "0")), len(DATES) - 1),
                "langs": [[x[0], x[3]] for x in have], "shown": shown}

    def key(self, sup, code):
        nf = sup.getNumberFormats()
        k = nf.queryKey(code, self.us, False)
        return k if k != -1 else nf.addNew(code, self.us)

    def answer(self, m):
        if "default" in m:
            Ini().put("word", "date.format", str(m["default"]))
        super().answer(m)

    def done(self, v):
        Ini().put("word", "date.auto", "yes" if v["auto"] else "no")
        self.step("Date and Time", self.work, v)

    def work(self, v):
        vc = self.s.ctrl.getViewCursor()
        text = vc.getText()
        if v["auto"]:
            f = self.doc.createInstance("com.sun.star.text.TextField.DateTime")
            f.IsFixed, f.IsDate = False, v["format"] < 13
            f.NumberFormat = self.key(self.doc, self.code(v["lang"], v["format"]))
            text.insertTextContent(vc, f, not bool(vc.isCollapsed()))
        else:
            sup = self.s.new("com.sun.star.util.NumberFormatsSupplier")
            f = self.s.new("com.sun.star.util.NumberFormatter")
            f.attachNumberFormatsSupplier(sup)
            text.insertString(vc, f.convertNumberToString(self.key(sup, self.code(v["lang"], v["format"])), days()), not bool(vc.isCollapsed()))
        vc.collapseToEnd()


# ---- Find and Replace

SIGNS = {"t": "\t", "s": "\u00a0", "~": "\u2011", "-": "\u00ad", "+": "\u2014", "=": "\u2013", "^": "^"}


class Wrong(Exception):
    """a sentence for the person"""


def pattern(v):
    """(what LibreOffice looks for, True = a regular expression) for Word's text with its ^ signs or wildcards"""
    t, out, i, special = v["find"], "", 0, v["wild"]
    while i < len(t):
        c = t[i]
        if c == "^" and i + 1 < len(t):
            k = t[i + 1]
            i += 2
            if k in SIGNS:
                out += re.escape(SIGNS[k])
            elif k in "?#$lw":
                out += {"?": ".", "#": "[0-9]", "$": "\\p{L}", "l": "\\n", "w": "[ \\t\u00a0]+"}[k]; special = True
            elif k.isdigit():
                n = re.match(r"\d+", t[i - 1:]).group()
                i += len(n) - 1
                out += re.escape(chr(int(n)))
            else:
                raise Wrong("%s is not a valid special character for the Find What box." % ("^" + k))
            continue
        i += 1
        if not v["wild"]:
            out += re.escape(c)
        elif c == "\\" and i < len(t):
            out += re.escape(t[i]); i += 1
        elif c == "?":
            out += "."
        elif c == "*":
            out += ".*?"
        elif c == "@":
            out += "+"
        elif c == "<":
            out += "\\b(?=\\w)"
        elif c == ">":
            out += "(?<=\\w)\\b"
        elif c in "(){}":
            out += c
        elif c == "[":
            end = t.find("]", i + 1)
            if end < 0:
                raise Wrong("The Find What text contains a Pattern Match expression which is not valid.")
            inside = t[i:end]
            out += "[" + ("^" + inside[1:] if inside[:1] == "!" else inside).replace("\\", "\\\\") + "]"
            i = end + 1
        else:
            out += re.escape(c)
    if not special:
        return "".join(SIGNS.get(x[1], x) if x[:1] == "^" and len(x) == 2 else x for x in re.findall(r"\^.|[^^]|\^", t)), False
    if v["wild"]:
        try:
            re.compile(out.replace("\\p{L}", "\\w"))
        except re.error:
            raise Wrong("The Find What text contains a Pattern Match expression which is not valid.")
    if v["word"]:
        out = "\\b" + out + "\\b"
    return out, True


def codes(v):
    return re.findall(r"\^.", v["find"])


def fits(r, v):
    """the letters of a place are what Format asks for, whether they have it from themselves or from their style"""
    f = v["font"]
    try:
        return not ((f.get("name") and r.CharFontName.split(";")[0].lower() != f["name"].lower()) or (f.get("size") and r.CharHeight != float(f["size"])) or
                    (f.get("line") and not r.CharUnderline) or
                    (f.get("style") and ((r.CharWeight or 0) > 100, r.CharPosture.value != "NONE") != ("Bold" in f["style"], "Italic" in f["style"])))
    except AttributeError:                      # letters of several kinds
        return False


def join(a, b):
    c = a.getText().createTextCursorByRange(a.getStart())
    c.gotoRange(b.getEnd(), True)
    return c


def runs(doc, v):
    """a format without a text: every stretch of letters that has it"""
    out = []
    for p in paragraphs(doc.getText()):
        e, last = p.createEnumeration(), None
        while e.hasMoreElements():
            q = e.nextElement()
            if q.TextPortionType == "Text" and q.getString() and fits(q, v):
                last = join(last, q) if last is not None else join(q, q)
            elif last is not None:
                out.append(last)
                last = None
        if last is not None:
            out.append(last)
    return out


def across(doc, v):
    """a text with ^p in it: LibreOffice looks into one paragraph at a time, so the paragraphs are put together here"""
    parts = [pattern(dict(v, find=x, wild=v["wild"], word=False)) for x in v["find"].split("^p")]
    parts = [(s if rx else re.escape(s)).replace("\\p{L}", "[^\\W\\d_]") for s, rx in parts]
    how = 0 if v["case"] or v["wild"] else re.I
    ps, out, k = list(paragraphs(doc.getText())), [], 0
    texts, n = [p.getString() for p in ps], len(parts) - 1
    while k + n < len(ps):
        first = re.search("(?:%s)$" % parts[0], texts[k], how)
        last = re.match(parts[-1], texts[k + n], how)
        if first and last and all(re.fullmatch(parts[x], texts[k + x], how) for x in range(1, n)):
            a, b = ps[k].getText().createTextCursorByRange(ps[k].getEnd()), ps[k + n].getText().createTextCursorByRange(ps[k + n].getStart())
            a.goLeft(len(first.group()), False); b.goRight(len(last.group()), False)
            r = join(a, b)
            if fits(r, v):
                out.append(r)
            k += n
        else:
            k += 1
    return out


def pieces(v):
    """the replacement as (kind, text)"""
    out = []
    for x in re.findall(r"\^\d+|\^.|\\\d|[^^\\]+|.", v["with"], re.S):
        if x[:1] == "^" and len(x) > 1:
            k = x[1]
            if k in SIGNS:
                out.append(("text", SIGNS[k]))
            elif k in "pmnl&":
                out.append((k, ""))
            elif k.isdigit():
                out.append(("text", chr(int(x[1:]))))
            else:
                raise Wrong("%s is not a valid special character for the Replace With box." % x)
        elif v["wild"] and re.fullmatch(r"\\\d", x):
            out.append(("group", x[1]))
        else:
            out.append(("text", x))
    return out


def font_props(f):
    from com.sun.star.beans import PropertyValue
    d = {}
    if f.get("name"):
        d["CharFontName"] = f["name"]
    if f.get("size"):
        d["CharHeight"] = float(f["size"])
    if f.get("style"):
        d["CharWeight"] = 150.0 if "Bold" in f["style"] else 100.0
        d["CharPosture"] = uno.Enum("com.sun.star.awt.FontSlant", "ITALIC" if "Italic" in f["style"] else "NONE")
    if f.get("line"):
        d["CharUnderline"] = uno.Any("short", 1)
    return tuple(PropertyValue(k, 0, v, 0) for k, v in d.items())


class _Gone(unohelper.Base, XEventListener):
    def __init__(self, box):
        self.box = box

    def notifyEvent(self, ev):
        pass

    def disposing(self, _ev):
        self.box.tell({"quit": True})


class Find(Box):
    """stays open: the document can be worked on, and the window tells with every button what to do"""
    kind = "Find"
    tab = "Find"
    memory = {"find": "", "with": "", "way": "all", "case": False, "word": False, "wild": False, "font": {}, "wfont": {}}      # as long as Word runs
    found, replaced = [], []

    def __init__(self, ctx, frame, app, top=None):
        super().__init__(ctx, frame, app, top)
        for wall in self.walls:                             # Word is not held
            wall.grab_remove()
            wall.destroy()
        self.walls = []
        _open.remove(self)
        self.hit = self.origin = None
        self.round = False
        for gone in (frame, self.doc):                      # the window stays when only the document is closed
            try:
                gone.addEventListener(_Gone(self))
            except Exception:
                self.child.kill()
                raise
        _finds.append(self)

    def values(self):
        fonts = sorted({f.Name for f in self.s.new("com.sun.star.awt.Toolkit").createScreenCompatibleDevice(1, 1).getFontDescriptors() if f.Name and not f.Name.startswith("PANELESS")}, key=str.lower)
        return {"values": self.memory, "tab": self.tab, "found": self.found, "replaced": self.replaced, "fonts": fonts}

    def closed(self):
        super().closed()
        if self in _finds:
            _finds.remove(self)

    def answer(self, m):
        v = m.get("ask") or {}
        if _open:                                           # another window waits for an answer
            _open[0].tell({"show": True})
            return
        try:
            if "find" in v:
                self.remember(v)
            if v["act"] in ("replace", "all", "rest") and self.doc.isReadonly():
                raise Wrong("This modification is not allowed because the document is locked.")
            {"next": self.next, "replace": self.replace, "all": self.all, "rest": self.rest, "goto": self.goto, "names": self.names, "on": self.go_round, "bye": lambda v: None}[v["act"]](v)
        except Wrong as e:
            self.tell({"say": str(e)})
        except Exception as e:
            log("find", type(e).__name__, e)

    def remember(self, v):
        Find.memory = {k: v[k] for k in self.memory}
        for kept, t in ((self.found, v["find"]),) + (((self.replaced, v["with"]),) if v["act"] in ("replace", "all") else ()):
            if t:
                if t in kept:
                    kept.remove(t)
                kept.insert(0, t)
                del kept[7:]

    # -- looking
    def order(self, v, up=False):
        if "^p" in codes(v) or v["font"] and not v["find"]:
            return up
        d = self.doc.createSearchDescriptor()
        d.SearchString, d.SearchRegularExpression = pattern(v)
        d.SearchCaseSensitive = v["case"] or v["wild"]
        d.SearchWords = v["word"] and not d.SearchRegularExpression
        d.SearchBackwards = up
        return d

    def listed(self, v):
        """the places LibreOffice's own search does not find; None: it does"""
        return across(self.doc, v) if "^p" in codes(v) else runs(self.doc, v) if v["font"] and not v["find"] else None

    def here(self):
        s = self.s.ctrl.getSelection()
        if s is not None and s.supportsService("com.sun.star.text.TextRanges") and s.getCount():
            return s.getByIndex(0)
        return self.s.ctrl.getViewCursor()

    @staticmethod
    def equal(a, b):
        try:
            t = a.getText()
            return t.compareRegionStarts(a, b) == 0 and t.compareRegionEnds(a, b) == 0
        except Exception:
            return False

    @staticmethod
    def before(a, b):
        """a begins in front of b; None: not in the same text"""
        try:
            return a.getText().compareRegionStarts(a, b) > 0
        except Exception:
            return None

    def seek(self, start, d, v):
        if isinstance(d, bool):
            all_ = self.listed(v)
            if start is None:
                return next(iter(all_), None)
            if d:
                return next((x for x in all_[::-1] if self.before(x, start) and not self.before(start, x.getEnd())), None)
            return next((x for x in all_ if not self.before(x, start)), None)
        r = self.doc.findNext(start, d) if start is not None else self.doc.findFirst(d)
        while r is not None and not fits(r, v):
            r = self.doc.findNext(r.getStart() if d.SearchBackwards else r.getEnd(), d)
        return r

    def next(self, v):
        up = v["way"] == "up"
        at, d = self.here(), self.order(v, up)
        if self.hit is None or not self.equal(at, self.hit):
            self.origin, self.round = at.getText().createTextCursorByRange(at.getEnd() if up else at.getStart()), False           # the person has moved: a new search
        if self.hit is None and at.getString() and not up:
            r = self.seek(at.getStart(), d, v)         # a chosen word can be the first one
            if r is not None and self.equal(r, at):
                r = self.seek(at.getEnd(), d, v)
        else:
            r = self.seek(at.getStart() if up else at.getEnd(), d, v)
        if r is None and v["way"] == "all" and not self.round:
            self.round = True
            r = self.seek(None, d, v)
        if r is not None and self.round and self.origin is not None and self.before(r, self.origin) is False:
            r = None
        if r is None:
            never = self.seek(None, self.order(v), v) is None
            if v["way"] != "all" and not self.round and not never:
                self.tell({"question": "Word has reached the %s of the document. Do you want to continue searching %s?" %
                                       (("beginning", "from the end") if up else ("end", "at the beginning")), "then": "on"})
                return False
            self.hit, self.round = None, False
            self.tell({"say": "Word has finished searching the document." + (" The search item was not found." if never else "")})
            return False
        self.show(r)
        return True

    def go_round(self, v):
        """from the other end"""
        up = v["way"] == "up"
        self.round = True
        vc = self.s.ctrl.getViewCursor()
        d = self.order(v, up)
        r = self.seek(self.doc.getText().getEnd(), d, v) if up else self.seek(None, d, v)
        if r is not None:
            self.show(r)
        else:
            self.tell({"say": "Word has finished searching the document."})

    def show(self, r):
        self.s.ctrl.select(r)
        self.hit = r

    # -- replacing
    def change(self, r, v, parts):
        """one place gets its new text; returns where it ends"""
        t, was = r.getText(), r.getString()
        groups = None
        if any(k == "group" for k, _ in parts):
            groups = re.match(pattern(v)[0].replace("\\p{L}", "[^\\W\\d_]"), was, re.S)
        flat = "".join(x if k == "text" else was if k == "&" else (groups.group(int(x)) or "") if k == "group" and groups and int(x) <= groups.re.groups else "" for k, x in parts)
        c = t.createTextCursorByRange(r)
        if not any(k in "pmnl" for k, _ in parts):
            c.setString(flat)
        else:
            c.setString("")
            start = t.createTextCursorByRange(c)
            for k, x in parts:
                if k in ("p", "m", "n"):
                    t.insertControlCharacter(c, 0, False)
                    if k != "p":
                        c.BreakType = uno.Enum("com.sun.star.style.BreakType", "PAGE_BEFORE" if k == "m" else "COLUMN_BEFORE")
                elif k == "l":
                    t.insertControlCharacter(c, 1, False)
                else:
                    t.insertString(c, x if k == "text" else was if k == "&" else groups.group(int(x)) or "" if groups else "", False)
            start.gotoRange(c, True)
            c = start
        for p in font_props(v["wfont"]):
            setattr(c, p.Name, p.Value)
        return c

    def replace(self, v):
        at = self.here()
        parts = pieces(v)
        if self.hit is not None and self.equal(at, self.hit):
            first = self.origin is not None and self.before(at, self.origin) is False and self.before(self.origin, at) is False
            c = self.step("Replace", self.change, at, v, parts)
            if first:                                       # the search began here: the new text has pushed the mark behind itself
                self.origin = c.getText().createTextCursorByRange(c.getStart())
            back = v["way"] == "up"
            self.s.ctrl.getViewCursor().gotoRange(c.getStart() if back else c.getEnd(), False)
            self.hit = self.here()                          # the search goes on, it does not begin anew
        self.next(v)

    def count(self, n):
        return "%s replacement%s" % (format(n, ","), "" if n == 1 else "s")

    def all(self, v):
        at = self.here()
        chosen = at.getString() and not (self.hit is not None and self.equal(at, self.hit))
        if chosen:
            n = self.step("Replace All", self.every, v, at)
            self.tell({"question": "Word has finished searching the selection. %s %s made. Do you want to search the remainder of the document?" %
                                   (self.count(n), "was" if n == 1 else "were"), "then": "rest"})
        else:
            self.rest(v)

    def rest(self, v):
        n = self.step("Replace All", self.every, v, None)
        self.hit = None
        self.tell({"say": "Word has completed its search of the document and has made %s." % self.count(n) if n else
                   "Word has finished searching the document. The search item was not found."})

    def every(self, v, inside):
        d, parts = self.order(v), pieces(v)
        self.doc.lockControllers()
        try:
            if inside is None and not isinstance(d, bool) and not d.SearchRegularExpression and not v["font"] and all(k == "text" for k, _ in parts):
                d.ReplaceString = "".join(x for _k, x in parts)
                if v["wfont"]:
                    d.setReplaceAttributes(font_props(v["wfont"]))
                return self.doc.replaceAll(d)
            n = 0
            if inside is not None:
                end = inside.getText().createTextCursorByRange(inside.getEnd())
                r = self.seek(inside.getStart(), d, v)
                while r is not None and self.before(end, r) is False and n < 100000:
                    if inside.getText().compareRegionEnds(r, end) < 0:
                        break
                    c = self.change(r, v, parts)
                    n += 1
                    r = self.seek(c.getEnd(), d, v)
                return n
            hits = self.listed(v)                           # places that stay right while others change
            if hits is None:
                hits = self.doc.findAll(d)
                hits = [r for r in (hits.getByIndex(i) for i in range(hits.getCount())) if fits(r, v)]
            for r in hits:
                self.change(r, v, parts)
                n += 1
            return n
        finally:
            self.doc.unlockControllers()

    # -- Go To
    def spots(self, what, name=""):
        doc, out = self.doc, []
        if what == "bookmark":
            b = doc.getBookmarks()
            return [b.getByName(name).getAnchor()] if b.hasByName(name) else []
        if what in ("footnote", "endnote"):
            c = doc.getFootnotes() if what == "footnote" else doc.getEndnotes()
            return [c.getByIndex(i).getAnchor() for i in range(c.getCount())]
        if what in ("comment", "field"):
            e = doc.getTextFields().createEnumeration()
            while e.hasMoreElements():
                f = e.nextElement()
                if f.supportsService("com.sun.star.text.TextField.Annotation") == (what == "comment"):
                    if name and name != (f.Author if what == "comment" else self.field_name(f)):
                        continue
                    out.append(f.getAnchor())
        elif what == "table":
            c = doc.getTextTables()
            out = [t.getCellByName("A1").getStart() if t.getCellByName("A1") else t.getAnchor() for t in (c.getByIndex(i) for i in range(c.getCount()))]
        elif what == "graphic":
            c = doc.getGraphicObjects()
            out = [c.getByIndex(i).getAnchor() for i in range(c.getCount())]
        elif what in ("equation", "object"):
            c = doc.getEmbeddedObjects()
            for i in range(c.getCount()):
                o = c.getByIndex(i)
                math = o.CLSID.lower() == "078b7aba-54fc-457f-8551-6147e776a997"
                if (math if what == "equation" else not math):
                    out.append(o.getAnchor())
        elif what in ("heading", "section"):
            for i, p in enumerate(paragraphs(doc.getText())):
                if (p.OutlineLevel > 0 if what == "heading" else i == 0 or p.PageDescName):
                    out.append(p.getStart())
            if what == "section":
                c = doc.getTextSections()
                out += [c.getByIndex(i).getAnchor().getStart() for i in range(c.getCount()) if c.getByIndex(i).getName().startswith(HOME)]

        def cmp(a, b):
            try:
                return -doc.getText().compareRegionStarts(a, b)
            except Exception:
                return 0
        if what != "section" and what != "table" or len(out) > 1:
            out.sort(key=functools.cmp_to_key(cmp))
        return out

    @staticmethod
    def field_name(f):
        return f.getPresentation(True).split(" ")[0].strip() or "Field"

    def names(self, v):
        what = v["what"]
        if what == "bookmark":
            out = [n for n in self.doc.getBookmarks().getElementNames() if not n.startswith("_")]
        elif what == "object":
            out = ["Any Object"]
        else:
            seen = set()
            e = self.doc.getTextFields().createEnumeration()
            while e.hasMoreElements():
                f = e.nextElement()
                if f.supportsService("com.sun.star.text.TextField.Annotation") == (what == "comment"):
                    seen.add(f.Author if what == "comment" else self.field_name(f))
            out = [{"comment": "Any Reviewer"}.get(what, "Any Field")] + sorted(x for x in seen if x)
        self.tell({"names": out})

    def goto(self, v):
        what, to, back = v["what"], v["to"], v.get("back")
        vc = self.s.ctrl.getViewCursor()
        self.hit = None
        if what == "bookmark":
            at = self.spots(what, to)
            if not at:
                raise Wrong("The bookmark does not exist.")
            self.s.ctrl.select(at[0])
            return
        name = "" if to.startswith("Any ") else to if what in ("comment", "field") else ""
        t = "" if to.startswith("Any ") or name else to.replace("\u2013", "-").replace(" ", "")
        if t and not re.fullmatch(r"[+-]?\d+%?", t):
            raise Wrong("This is not a valid number.")
        move = -1 if back else 1 if not t else int(t) if t[0] in "+-" else None
        number = None if move is not None else int(t.rstrip("%"))
        if what == "page":
            pages = self.s.ctrl.PageCount
            if t.endswith("%"):
                number = max(1, round(pages * number / 100))
            vc.jumpToPage(max(1, min(pages, number if move is None else self.page() + move)))
            vc.jumpToStartOfPage()
            return
        if what == "line":
            if move is None:
                vc.gotoStart(False)
                move = number - 1
            for i in range(0, abs(move), 30000):
                (vc.goDown if move > 0 else vc.goUp)(min(30000, abs(move) - i), False)
            vc.gotoStartOfLine(False)
            return
        at = self.spots(what, name)
        if not at:
            return
        if move is None:
            i = max(1, min(len(at), number)) - 1
        else:
            here = vc.getStart()
            less = [k for k, a in enumerate(at) if self.before(a, here)]
            more = [k for k, a in enumerate(at) if self.before(here, a)]
            if not (less if move < 0 else more):
                return
            i = max(0, less[-1] + move + 1) if move < 0 else min(len(at) - 1, more[0] + move - 1)
        vc.gotoRange(at[i].getStart(), False)

    def page(self):
        """the page counted from the beginning, not its printed number"""
        n = self.s.state(".uno:StatePageNumber")
        m = re.search(r"(\d+)\s*(?:/|of)\s*\d+", n) if isinstance(n, str) else None
        return int(m.group(1)) if m else self.s.ctrl.getViewCursor().getPage()


class Replace(Find):
    tab = "Replace"


class GoTo(Find):
    tab = "Go To"


_finds = []


def find(ctx, frame, what):
    """the window that is open already changes to its other page"""
    for f in _finds:
        if f.frame == frame:
            f.tell({"tab": what.tab})
            return True
    return show(ctx, frame, "word", what)


# ---- Font, Paragraph, Tabs

INCH, POINT = 2540, 2540 / 72
MIXED = object()
SLANT = lambda on: uno.Enum("com.sun.star.awt.FontSlant", "ITALIC" if on else "NONE")
FACES = {"Regular": (False, False), "Italic": (False, True), "Bold": (True, False), "Bold Italic": (True, True)}


def targets(s):
    """what a character or paragraph format goes to: cursors with the properties of the selection.  A picture, a frame or a shape has none: LibreOffice's box opens"""
    sel = s.ctrl.getSelection()
    if sel is not None and sel.supportsService("com.sun.star.text.TextRanges"):
        rs = [sel.getByIndex(i) for i in range(sel.getCount())]
        if len(rs) < 2:
            return [s.ctrl.getViewCursor()]
        rs = [r for r in rs if r.getString()] or rs[:1]
        return [r.getText().createTextCursorByRange(r) for r in rs]
    if sel is not None and sel.supportsService("com.sun.star.text.TextTableCursor"):
        r, out = s.ctrl.getViewCursor().TextTable.getCellRangeByName(sel.getRangeName()), []        # a table with joined cells: an error, and LibreOffice's box
        for y in range(len(r.getDataArray())):
            for x in range(len(r.getDataArray()[0])):
                c = r.getCellByPosition(x, y).createTextCursor()
                c.gotoEnd(True)
                out.append(c)
        return out
    raise ValueError("no text is selected")


def read(ts, name):
    """the value all the text has, or MIXED"""
    first = MIXED
    for t in ts:
        if t.getPropertyState(name).value == "AMBIGUOUS_VALUE":
            return MIXED
        v = t.getPropertyValue(name)
        if first is not MIXED and v != first:
            return MIXED
        first = v
    return first


def sample(ts):
    t = ts[0].getString() if hasattr(ts[0], "getString") else ""
    return " ".join(t[:400].split())


def inches(n):
    s = ("%.2f" % (n / INCH)).rstrip("0").rstrip(".")
    return ("0" if s in ("-0", "") else s) + '"'


def points(n):
    s = ("%.1f" % n).rstrip("0").rstrip(".")
    return ("0" if s in ("-0", "") else s) + " pt"


class Format(Box):
    """reads with get(), writes with put(); LibreOffice keeps one line in the Undo list"""
    name = ""

    def values(self):
        self.ts = targets(self.s)
        self.mixed = []
        v, more = self.look()
        return dict({"values": v, "mixed": self.mixed, "text": self.text()}, **more)

    def text(self):
        return sample(self.ts)

    def get(self, name, key=None, turn=lambda x: x):
        v = read(self.ts, name)
        if v is MIXED:
            if key:
                self.mixed.append(key)
            return None
        return turn(v)

    def put(self, name, value):
        for t in self.ts:
            t.setPropertyValue(name, value)

    def done(self, v):
        if not v["changed"]:
            return
        if self.doc.isReadonly():
            return
        self.ts = targets(self.s)
        self.step(self.name or self.kind, self.work, v, set(v["changed"]))


def own_normal(s, give):
    """the user's own Normal template: a copy of the one in use, changed by give(document)"""
    path = "Setup/Office/Factories/com.sun.star.text.TextDocument"
    now = s.get(path, "ooSetupFactoryTemplateFile")
    own = s.new("com.sun.star.util.PathSubstitution").substituteVariables("$(user)/paneless/Normal.ott", True)
    old = s.new("com.sun.star.frame.Desktop").loadComponentFromURL(now, "_blank", 0, props(Hidden=True, AsTemplate=False))
    try:
        from paneless_normal import tidy
        tidy(old)
        give(old)
        old.storeToURL(own, props(FilterName="writer8_template", Overwrite=True))
    finally:
        old.close(True)
    s.put(path, "ooSetupFactoryTemplateFile", own)
    renewed["word"] = own


class Font(Format):
    kind = "Font"

    def look(self):
        g = self.get
        bold, slant, h = g("CharWeight"), g("CharPosture"), g("CharHeight")
        style = "" if bold is None or slant is None else next(k for k, x in FACES.items() if x == (bold > 100, slant.value != "NONE"))
        strike, esc, small = g("CharStrikeout"), g("CharEscapement"), g("CharEscapementHeight")
        raised = esc is not None and small == 100 and esc != 0
        line = g("CharUnderline")
        kern = g("CharKerning")
        case, relief, flash = g("CharCaseMap"), g("CharRelief"), g("CharFlash")
        out = {"font": g("CharFontName") or "", "fstyle": style, "size": "" if h is None else "%g" % h,
               "line": "words" if line == 1 and g("CharWordMode") else line,
               "strike": strike in (1, 4, 5, 6), "dstrike": strike == 2, "super": bool(esc and esc > 0 and small != 100), "sub": bool(esc and esc < 0 and small != 100),
               "shadow": g("CharShadowed", "shadow", bool), "outline": g("CharContoured", "outline", bool), "emboss": relief == 1, "engrave": relief == 2,
               "smallcaps": case == 4, "allcaps": case == 1, "hidden": g("CharHidden", "hidden", bool),
               "scale": g("CharScaleWidth"), "spacing": None if kern is None else "normal" if not kern else "expanded" if kern > 0 else "condensed",
               "spaceby": points(abs(kern) / POINT) if kern else "", "position": None if esc is None else "normal" if not raised else "raised" if esc > 0 else "lowered",
               "posby": points(abs(esc) * h / 100) if raised and h else "", "kern": g("CharAutoKerning", "kern", bool)}
        for v, keys in ((strike, ("strike", "dstrike")), (None if esc is None or small is None else 0, ("super", "sub")), (relief, ("emboss", "engrave")), (case, ("smallcaps", "allcaps"))):
            if v is None:
                self.mixed += keys
        own = g("CharUnderlineHasColor")
        color = g("CharColor")
        dev = self.s.new("com.sun.star.awt.Toolkit").createScreenCompatibleDevice(1, 1)
        fonts = sorted({f.Name for f in dev.getFontDescriptors() if f.Name and not f.Name.startswith("PANELESS")}, key=str.lower)
        return out, {"fonts": fonts, "colors": {"color": color, "linecolor": None if own is None else -1 if not own else g("CharUnderlineColor")},
                     "flash": None if flash is None else int(flash)}

    def work(self, v, c):
        p = self.put
        if "font" in c:
            p("CharFontName", v["font"].strip())
            p("CharFontStyleName", "")
        if "fstyle" in c:
            bold, slant = FACES[v["fstyle"]]
            p("CharWeight", 150.0 if bold else 100.0)
            p("CharPosture", SLANT(slant))
        if "size" in c:
            p("CharHeight", float(v["size"]))
        if "color" in c:
            p("CharColor", v["color"])
        if "line" in c and v["line"] is not None:
            p("CharUnderline", 1 if v["line"] == "words" else v["line"])
            p("CharWordMode", v["line"] == "words")
        if "linecolor" in c:
            p("CharUnderlineHasColor", v["linecolor"] != -1)
            if v["linecolor"] != -1:
                p("CharUnderlineColor", v["linecolor"])
        if c & {"strike", "dstrike"}:
            p("CharStrikeout", 1 if v["strike"] else 2 if v["dstrike"] else 0)
        if c & {"super", "sub", "position", "posby"}:
            if v["super"] or v["sub"]:
                p("CharEscapement", 14000 if v["super"] else -14000)            # LibreOffice's own "automatic"
                p("CharEscapementHeight", 58)
            else:
                for t in self.ts:
                    by = 0
                    if v["position"] in ("raised", "lowered"):
                        by = max(1, min(100, round(float(v["posby"]) * 100 / t.getPropertyValue("CharHeight")))) if float(v["posby"]) else 0
                    t.setPropertyValue("CharEscapement", by if v["position"] == "raised" else -by)
                    t.setPropertyValue("CharEscapementHeight", 100)
        for k, n in (("shadow", "CharShadowed"), ("outline", "CharContoured"), ("hidden", "CharHidden"), ("kern", "CharAutoKerning")):
            if k in c:
                p(n, bool(v[k]))
        if c & {"emboss", "engrave"}:
            p("CharRelief", 1 if v["emboss"] else 2 if v["engrave"] else 0)
        if c & {"smallcaps", "allcaps"}:
            p("CharCaseMap", 4 if v["smallcaps"] else 1 if v["allcaps"] else 0)
        if "scale" in c:
            p("CharScaleWidth", v["scale"])
        if c & {"spacing", "spaceby"} and v["spacing"] is not None:
            p("CharKerning", 0 if v["spacing"] == "normal" else round((1 if v["spacing"] == "expanded" else -1) * float(v["spaceby"]) * POINT))
        if "flash" in c:
            p("CharFlash", v["flash"] == 1)

    # -- Default...
    def answer(self, m):
        if "default" in m:
            self.default = m["default"]
        super().answer(m)

    default = None

    def closed(self):
        super().closed()
        if self.default is not None:
            try:
                self.make_default(self.default)
            except Exception as e:
                log("box", "default font", type(e).__name__, e)

    def make_default(self, d):
        def give(doc):
            st = doc.getStyleFamilies().getByName("ParagraphStyles").getByName("Standard")
            bold, slant = FACES[d["fstyle"]]
            st.CharFontName, st.CharHeight, st.CharWeight, st.CharPosture = d["font"], float(d["size"]), 150.0 if bold else 100.0, SLANT(slant)
        own_normal(self.s, give)
        if not self.doc.isReadonly():
            self.step(self.kind, give, self.doc)


SPACING = {(0, 100): "single", (0, 150): "half", (0, 200): "double"}


class Paragraph(Format):
    kind = "Paragraph"

    def text(self):
        """the paragraph itself stands in the preview"""
        t = self.ts[0]
        c = t.getText().createTextCursorByRange(t.getStart())
        c.gotoStartOfParagraph(False)
        c.gotoEndOfParagraph(True)
        return sample([c])

    def look(self):
        g = self.get
        left, first = g("ParaLeftMargin"), g("ParaFirstLineIndent")
        t = self.ts[0]
        try:                                                                    # a list: its indents come from the list, as long as the paragraph has none of its own
            rules = t.getPropertyValue("NumberingRules")
            if rules is not None and t.getPropertyValue("NumberingIsNumber") and t.getPropertyState("ParaLeftMargin").value != "DIRECT_VALUE":
                lv = {p.Name: p.Value for p in rules.getByIndex(t.getPropertyValue("NumberingLevel"))}
                left, first = lv.get("IndentAt", left), lv.get("FirstLineIndent", first)
        except Exception:
            pass
        ls, br = g("ParaLineSpacing"), g("BreakType")
        kind, at = None, ""
        if ls is not None:
            kind = SPACING.get((ls.Mode, ls.Height)) or {0: "multiple", 1: "least", 3: "exact"}.get(ls.Mode)
            at = "" if kind in ("single", "half", "double", None) else "%g" % (ls.Height / 100) if kind == "multiple" else points(ls.Height / POINT)
        level, widows, orphans = g("OutlineLevel"), g("ParaWidows", "widow"), g("ParaOrphans")
        up, down, right = g("ParaTopMargin"), g("ParaBottomMargin"), g("ParaRightMargin")
        if br is None:
            self.mixed.append("break")
        hang = first is not None and first < 0
        out = {"align": g("ParaAdjust"), "level": level, "left": "" if left is None or first is None else inches(left + (first if hang else 0)),
               "right": "" if right is None else inches(right), "special": None if first is None else "hanging" if hang else "first" if first else "none",
               "by": inches(abs(first)) if first else "", "before": "" if up is None else points(up / POINT), "after": "" if down is None else points(down / POINT),
               "spacing": kind, "at": at, "widow": bool(widows and orphans and widows > 1 and orphans > 1), "keep": g("ParaSplit", "keep", lambda x: not x),
               "next": g("ParaKeepTogether", "next", bool), "break": br is not None and br.value in ("PAGE_BEFORE", "PAGE_BOTH"),
               "nonumber": g("ParaLineNumberCount", "nonumber", lambda x: not x), "nohyphen": g("ParaIsHyphenation", "nohyphen", lambda x: not x)}
        if out["align"] == 4:
            out["align"] = 2
        return out, {"stops": self.stops(), "default": inches(self.doc.createInstance("com.sun.star.text.Defaults").TabStopDistance)}

    def shift(self, t):
        """LibreOffice may count tab stops from the indent; Word's box counts from the margin"""
        return t.getPropertyValue("ParaLeftMargin") if self.s.settings is not None and self.s.settings.TabsRelativeToIndent else 0

    def stops(self):
        v = self.get("ParaTabStops")
        if v is None:
            return []
        more = self.shift(self.ts[0])
        fill = lambda c: c if c in (".", "-", "_") else ""
        return [[round((x.Position + more) / INCH, 2), x.Alignment.value, fill(x.FillChar.value)] for x in v if x.Alignment.value != "DEFAULT"]

    def work(self, v, c):
        p = self.put
        if "align" in c and v["align"] is not None:
            p("ParaAdjust", v["align"])
        if "level" in c and v["level"] is not None:
            p("OutlineLevel", v["level"])
        if c & {"left", "special", "by"} and v["left"] != "":
            left = v["left"] if isinstance(v["left"], float) else float(str(v["left"]).strip().rstrip('"'))
            by = float(v["by"] or 0)
            hang = v["special"] == "hanging"
            p("ParaFirstLineIndent", round((-by if hang else by if v["special"] == "first" else 0) * INCH))
            p("ParaLeftMargin", round((left + (by if hang else 0)) * INCH))
        if "right" in c:
            p("ParaRightMargin", round(v["right"] * INCH))
        for k, n in (("before", "ParaTopMargin"), ("after", "ParaBottomMargin")):
            if k in c:
                p(n, round(v[k] * POINT))
        if c & {"spacing", "at"} and v["spacing"]:
            ls = uno.createUnoStruct("com.sun.star.style.LineSpacing")
            k = v["spacing"]
            ls.Mode = {"least": 1, "exact": 3}.get(k, 0)
            ls.Height = {"single": 100, "half": 150, "double": 200}.get(k) or round(v["at"] * (100 if k == "multiple" else POINT))
            p("ParaLineSpacing", ls)
        if "widow" in c:
            for n in ("ParaWidows", "ParaOrphans"):
                p(n, 2 if v["widow"] else 0)
        for k, n, no in (("keep", "ParaSplit", True), ("next", "ParaKeepTogether", False), ("nonumber", "ParaLineNumberCount", True), ("nohyphen", "ParaIsHyphenation", True)):
            if k in c:
                p(n, bool(v[k]) != no)
        if "break" in c:
            p("BreakType", uno.Enum("com.sun.star.style.BreakType", "PAGE_BEFORE" if v["break"] else "NONE"))
        if "stops" in c:
            self.set_stops(v)

    def set_stops(self, v):
        if [list(x) for x in v["stops"]] != self.stops() or self.get("ParaTabStops") is None:
            for t in self.ts:
                less, out = self.shift(t), []
                for at, how, fill in v["stops"]:
                    x = uno.createUnoStruct("com.sun.star.style.TabStop")
                    x.Position, x.Alignment = round(at * INCH) - less, uno.Enum("com.sun.star.style.TabAlign", how)
                    x.DecimalChar, x.FillChar = uno.Char("."), uno.Char(fill or " ")
                    out.append(x)
                if out:
                    uno.invoke(t, "setPropertyValue", ("ParaTabStops", uno.Any("[]com.sun.star.style.TabStop", tuple(out))))
                else:
                    t.setPropertyToDefault("ParaTabStops")
                    if any(x.Alignment.value != "DEFAULT" for x in t.getPropertyValue("ParaTabStops")):         # the style has some of its own
                        x = uno.createUnoStruct("com.sun.star.style.TabStop")
                        x.Position, x.Alignment = self.doc.createInstance("com.sun.star.text.Defaults").TabStopDistance, uno.Enum("com.sun.star.style.TabAlign", "DEFAULT")
                        uno.invoke(t, "setPropertyValue", ("ParaTabStops", uno.Any("[]com.sun.star.style.TabStop", (x,))))
        d = self.doc.createInstance("com.sun.star.text.Defaults")
        n = round(v["default"] * INCH)
        if inches(d.TabStopDistance) != inches(n):
            d.TabStopDistance = n


class TabStops(Paragraph):
    kind, name = "Tabs2", "Tabs"

    def look(self):
        _v, more = super().look()
        self.mixed = []
        return {"at": "", "default": more["default"], "align": "LEFT", "leader": ""}, more


def tabs(ctx, frame):
    """Format > Tabs"""
    show(ctx, frame, "word", TabStops)


# ---- Page Setup

MM = 2540.0                                     # an inch in LibreOffice's hundredths of a millimetre
SIDES = {"left": "LeftMargin", "right": "RightMargin", "gutter": "GutterMargin", "width": "Width", "height": "Height"}


def rim(st, side):
    from paneless_wordformat import rim as r
    return r(st, side)


class PageSetup(Box):
    """the page style the pointer stands on.  LibreOffice forgets its Undo list when a program changes a page style, so the list is locked meanwhile and gets a
    line of ours.  Not for "odd and even" and "first page": these make new texts inside the document, and older steps would no longer fit"""
    kind = "PageSetup"
    default = lines = None
    border = False

    def style(self, name, doc=None):
        return (doc or self.doc).StyleFamilies.getByName("PageStyles").getByName(name)

    def used(self):
        """the page styles of this section, those of the whole document, and how many sections there are"""
        now = self.s.ctrl.getViewCursor().PageStyleName
        starts, names = [], []
        for i, p in enumerate(paragraphs(self.doc.getText())):
            if p.PageDescName or not i:
                starts.append(p.PageDescName or "Standard")
        for n in starts + [now]:
            while n and n not in names:
                names.append(n)
                n = self.style(n).FollowStyle
        root = now.replace(" first page", "")
        here = [n for n in names if n.replace(" first page", "") == root]
        return here or [now], names, max(1, len({n.replace(" first page", "") for n in names}))

    @staticmethod
    def look(st, doc):
        inch = lambda n: round((n or 0) / MM, 2)
        head, foot = st.HeaderIsOn, st.FooterIsOn
        out = {k: inch(getattr(st, p)) for k, p in SIDES.items()}
        up, down, left, right = (rim(st, n) for n in ("Top", "Bottom", "Left", "Right"))        # a border of the page stands inside Word's margin
        out.update(left=inch(st.LeftMargin + left), right=inch(st.RightMargin + right))
        out.update(top=inch(st.TopMargin + up + (st.HeaderHeight if head else 0)), bottom=inch(st.BottomMargin + down + (st.FooterHeight if foot else 0)),
                   header=inch(st.TopMargin + up) if head else 0.5, footer=inch(st.BottomMargin + down) if foot else 0.5,
                   mirror=st.PageStyleLayout.value == "MIRRORED", turned=bool(st.IsLandscape), gutterat="top" if doc.createInstance("com.sun.star.document.Settings").GutterAtTop else "left",
                   oddeven=bool(head and not st.HeaderIsShared or foot and not st.FooterIsShared), firstpage=bool((head or foot) and not st.FirstIsShared))
        return out

    def values(self):
        self.here, self.all, sections = self.used()
        st = self.style(self.here[-1])
        v = self.look(st, self.doc)
        v["apply"] = "whole" if sections == 1 else "section"
        v["start"] = {"LEFT": "even", "RIGHT": "odd"}.get(self.style(self.here[0]).PageStyleLayout.value, "new")
        n = self.doc.getLineNumberingProperties()
        return {"values": v, "sections": sections, "head": bool(st.HeaderIsOn), "foot": bool(st.FooterIsOn), "single": st.PageStyleLayout.value in ("ALL", "MIRRORED"),
                "body": self.s.ctrl.getViewCursor().getText() == self.doc.getText(), "tray": st.PrinterPaperTray if not st.PrinterPaperTray.startswith("[") else "",
                "lines": {"on": bool(n.IsOn), "from": n.Distance / MM if n.Distance else 0, "by": n.Interval, "again": "page" if n.RestartAtEachPage else "go"}}

    def answer(self, m):
        self.border = "border" in m
        if "default" in m:
            self.default = m["default"]
        super().answer(m)

    def closed(self):
        super().closed()
        if self.default is not None:
            try:
                own_normal(self.s, lambda doc: self.put(self.style("Standard", doc), self.default, list(self.default), doc))
            except Exception as e:
                log("box", "default page", type(e).__name__, e)
        if self.border:
            from paneless_wordformat import PageBorders
            show(self.ctx, self.frame, "word", PageBorders)

    @staticmethod
    def put(st, v, changed, doc=None):
        """some of the values into a page style"""
        mm = lambda k: int(round(v[k] * MM))
        for k in ("width", "height", "left", "right", "gutter"):
            if k in changed:
                setattr(st, SIDES[k], max(0, mm(k) - (rim(st, k.capitalize()) if k in ("left", "right") else 0)))
        if "turned" in changed:
            st.IsLandscape = v["turned"]
        for a, b, w, on in (("top", "header", "Header", st.HeaderIsOn), ("bottom", "footer", "Footer", st.FooterIsOn)):
            edge = {"Header": "TopMargin", "Footer": "BottomMargin"}[w]
            less = rim(st, edge[:-6])
            if a in changed and not on:
                setattr(st, edge, max(0, mm(a) - less))
            elif on and (a in changed or b in changed):         # as in Word's own files: the text begins at "top", the header stands inside that margin
                room = max(100, mm(a) - mm(b))
                setattr(st, edge, max(0, mm(b) - less))
                setattr(st, w + "IsDynamicHeight", True)
                setattr(st, w + "BodyDistance", max(0, room - 100))
                setattr(st, w + "Height", room)
        if "mirror" in changed and st.PageStyleLayout.value in ("ALL", "MIRRORED"):
            st.PageStyleLayout = uno.Enum("com.sun.star.style.PageStyleLayout", "MIRRORED" if v["mirror"] else "ALL")

    KEEP = ("Width", "Height", "IsLandscape", "LeftMargin", "RightMargin", "TopMargin", "BottomMargin", "GutterMargin", "PageStyleLayout")
    PART = ("IsDynamicHeight", "BodyDistance", "Height")

    def state(self, names):
        """what one step back needs: the values of the styles, the place of the gutter and the numbers of the lines"""
        out = []
        for n in names:
            st = self.style(n)
            ps = list(self.KEEP) + [w + p for w in ("Header", "Footer") if getattr(st, w + "IsOn") for p in self.PART]
            out.append((n, [(p, getattr(st, p)) for p in ps]))
        n = self.doc.getLineNumberingProperties()
        return out, self.doc.createInstance("com.sun.star.document.Settings").GutterAtTop, [(p, getattr(n, p)) for p in ("IsOn", "Distance", "Interval", "RestartAtEachPage")]

    def restore(self, state):
        styles, top, lines = state
        with Locked(self.doc):
            for name, ps in styles:
                st = self.style(name)
                for _ in range(2):              # a margin is refused as long as the page is too narrow for it
                    for p, v in ps:
                        setattr(st, p, v)
            self.doc.createInstance("com.sun.star.document.Settings").GutterAtTop = top
            n = self.doc.getLineNumberingProperties()
            for p, v in lines:
                setattr(n, p, v)

    def done(self, v):
        changed = v["changed"]
        if "apply" in changed:
            changed.remove("apply")
        if not changed and v["lines"] is None:
            return
        names = {"whole": self.all, "section": self.here}.get(v["apply"])
        new = None if names else new_section(self.s)            # "This point forward": a section of its own begins here
        for name in names or [new]:                             # before the step begins: this empties the Undo list
            st = self.style(name)
            if "oddeven" in changed:
                for w in ("Header", "Footer"):
                    if getattr(st, w + "IsOn"):
                        setattr(st, w + "IsShared", not v["oddeven"])
            if "firstpage" in changed and (st.HeaderIsOn or st.FooterIsOn):
                st.FirstIsShared = not v["firstpage"]
        self.step("Page Setup", self.work, v, changed, names or [new], new)

    def work(self, v, changed, names, new):
        if new:
            self.s.run(".uno:InsertBreak", Kind=uno.Any("short", 3), TemplateName=new)
        before = self.state(names)
        with Locked(self.doc):
            for name in names:
                self.put(self.style(name), v, changed)
            if "gutterat" in changed:
                self.doc.createInstance("com.sun.star.document.Settings").GutterAtTop = v["gutterat"] == "top"
            if v["lines"] is not None:
                n, d = self.doc.getLineNumberingProperties(), v["lines"]
                n.IsOn = d["on"]
                if d["on"]:
                    n.Interval, n.RestartAtEachPage, n.Distance = d["by"], d["again"] == "page", int(d["from"] * MM)
        after = self.state(names)
        if after != before:
            self.doc.UndoManager.addUndoAction(Step("Page Setup", lambda: self.restore(before), lambda: self.restore(after)))


class Locked:
    """LibreOffice keeps its Undo list and writes nothing into it"""
    def __init__(self, doc):
        self.um = doc.UndoManager

    def __enter__(self):
        self.now = not Step.running             # while LibreOffice undoes a step it writes nothing anyway; unlock() would switch the writing on
        if self.now:                            # in the middle, and the other parts of the same step were recorded anew (or crashed)
            self.um.lock()

    def __exit__(self, *_):
        if self.now:
            self.um.unlock()


# ---- LibreOffice's commands open these boxes

TAKEN = {".uno:WordCountDialog": WordCount, ".uno:InsertBreak": Break, ".uno:InsertTable": InsertTable, ".uno:PageNumberWizard": PageNumbers, ".uno:InsertDateField": DateTime,
         ".uno:SearchDialog": Find, "slot:5961": Replace, ".uno:GotoPage": GoTo, ".uno:GotoPage?PanelessKey:bool=true": GoTo,
         ".uno:FontDialog": Font, ".uno:FontDialog?PanelessKey:bool=true": Font, ".uno:ParagraphDialog": Paragraph, ".uno:PageDialog": PageSetup, ".uno:PageFormatDialog": PageSetup, ".uno:AddDirect": "new"}
PLAIN = {"KeyModifier", "Referer", "SynchronMode", "PanelessKey"}


class _Can(unohelper.Base, XStatusListener):
    on = True

    def statusChanged(self, ev):
        self.on = ev.IsEnabled

    def disposing(self, ev):
        pass


class Taken(unohelper.Base, XDispatch):
    """a command of LibreOffice whose box is Word's; with values (toolbars, macros) it stays LibreOffice's"""
    app = "word"

    def __init__(self, ctx, frame, what, real):
        self.ctx, self.frame, self.what, self.real = ctx, frame, what, real

    def dispatch(self, url, args):
        first_thread(self.ctx, lambda: self.open(url, args))

    def open(self, url, args):
        if not [a for a in args if a.Name not in PLAIN]:
            can = _Can()
            self.real.addStatusListener(can, url)
            self.real.removeStatusListener(can, url)
            if not can.on:
                return
            self.what.real = self.real                          # Page Setup > Borders...
            if hasattr(self.what, "opened") and self.what.opened(self.frame):       # a window that stays open
                return
            if find(self.ctx, self.frame, self.what) if issubclass(self.what, Find) else show(self.ctx, self.frame, self.app, self.what):
                return
        self.real.dispatch(url, args)

    def addStatusListener(self, listener, url):
        self.real.addStatusListener(listener, url)

    def removeStatusListener(self, listener, url):
        self.real.removeStatusListener(listener, url)


class Fresh(Taken):
    """the button New Blank Document"""
    def dispatch(self, url, args):
        if "word" in renewed:
            blank(self.ctx, self.frame, "word")
        else:
            self.real.dispatch(url, args)


class Own(Taken):
    """a command LibreOffice does not have as a box, or greys where Word does not: there in every document that can be changed"""
    def open(self, url, args):
        if not self.frame.getController().getModel().isReadonly() and not show(self.ctx, self.frame, self.app, self.what) and self.real is not None:
            self.real.dispatch(url, args)

    def addStatusListener(self, listener, url):
        e = uno.createUnoStruct("com.sun.star.frame.FeatureStateEvent")
        e.Source, e.FeatureURL, e.IsEnabled = self, url, not self.frame.getController().getModel().isReadonly()
        listener.statusChanged(e)

    def removeStatusListener(self, listener, url):
        pass


def take(ctx, frame, url, real):
    """the dispatch for a command in one of Word's windows, or real"""
    import paneless_wordformat
    import paneless_wordindex
    import paneless_wordlists
    import paneless_wordmail
    import paneless_wordmore
    what = next((t[url.Complete] for t in (TAKEN, paneless_wordformat.TAKEN, paneless_wordmore.TAKEN, paneless_wordlists.TAKEN, paneless_wordindex.TAKEN, paneless_wordmail.TAKEN) if url.Complete in t), None)
    m = frame.getController().getModel() if frame.getController() else None
    if url.Complete == ".uno:DataSort" and real is not None and m is not None and m.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
        from paneless_excel import Sort
        t = Taken(ctx, frame, Sort, real)
        t.app = "excel"
        return t
    if m is not None and m.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
        from paneless_excelcells import take as cells
        return cells(ctx, frame, url, real)
    own = url.Complete in paneless_wordmore.OWN
    if what is None or real is None and not own:
        return real
    if m is None or not m.supportsService("com.sun.star.text.TextDocument") or m.supportsService("com.sun.star.text.WebDocument"):
        return real
    return (Fresh if what == "new" else Own if own else Taken)(ctx, frame, what, real)
