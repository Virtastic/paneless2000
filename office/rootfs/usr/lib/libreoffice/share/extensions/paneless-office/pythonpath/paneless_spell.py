# The work behind Spelling (Word, Excel, PowerPoint) and Language: the windows are /usr/lib/paneless/office-options/spellboxes.py.
# Words, languages and suggestions come from LibreOffice's own spelling checker and dictionaries, so the box and the wavy lines always agree.
import re

import uno
from com.sun.star.lang import Locale

from paneless_boxes import Box, Step, log

OBJECT = "\ufffc"
KIND = "com.sun.star.linguistic2.SpellChecker"
NONE = ("zxx", "und", "")                       # text without a language: "Do not check spelling"
IGNORED = "List of Ignored Words"               # LibreOffice's name for Ignore All; it is empty again at the next start
TEXTS = {"word": "The spelling and grammar check is complete.", "excel": "The spell check is complete for the entire sheet.",
         "powerpoint": "The spelling check is complete."}


def units(t):
    """one sign for each step of LibreOffice's text cursor"""
    return "".join(c if ord(c) < 65536 else OBJECT * 2 for c in t)


class Checker:
    """LibreOffice's spelling checkers and its dictionaries.  The object that brings both together has each method twice, with a number and with a name for the
    language, and Python only reaches the ones with the number; so the parts are asked one by one, in the same order as there"""
    def __init__(self, new):
        self.new, self.lsm = new, new("com.sun.star.linguistic2.LinguServiceManager")
        self.dicts = new("com.sun.star.linguistic2.DictionaryList")
        self.known = {}

    def tools(self, loc):
        key = (loc.Language, loc.Country, loc.Variant)
        if key not in self.known:
            names = () if loc.Language in NONE else self.lsm.getConfiguredServices(KIND, loc) or self.lsm.getAvailableServices(KIND, loc)
            self.known[key] = [x for x in (self.new(n) for n in names) if x is not None and x.hasLocale(loc)]
        return self.known[key]

    def has(self, loc):
        return bool(self.tools(loc))

    def valid(self, word, loc):
        if self.dicts.queryDictionaryEntry(word, loc, False, True) is not None:      # a word that is never to be used
            return False
        if self.dicts.queryDictionaryEntry(word, loc, True, True) is not None:
            return True
        return any(t.isValid(word, loc, ()) for t in self.tools(loc))

    def suggest(self, word, loc):
        out = []
        for t in self.tools(loc):
            r = t.spell(word, loc, ())
            out += [x for x in (r.getAlternatives() if r is not None else ()) if x not in out]
        return out[:20]


class Paragraph:
    """the text of a paragraph with the language of each part, and a way from a place in it back to the document"""
    def __init__(self, text, p):
        self.owner, self.p = text, p
        self.read()

    def read(self):
        self.parts, s = [], []
        at = 0
        e = self.p.createEnumeration()
        while e.hasMoreElements():
            r = e.nextElement()
            kind = r.TextPortionType if hasattr(r, "TextPortionType") else "Text"
            if kind == "Text":
                t = units(r.getString())
                self.parts.append((at, at + len(t), r.getStart(), r.CharLocale))
            elif kind in ("Bookmark", "ReferenceMark", "SoftPageBreak", "Redline", "DocumentIndexMark", "InContentMetadata"):
                continue
            else:
                t = OBJECT
            s.append(t)
            at += len(t)
        self.text = "".join(s)
        return self

    def locale(self, at):
        return next((loc for a, b, _r, loc in self.parts if a <= at < b), None)

    def range(self, a, b):
        """a cursor over the signs a to b; None if the document does not agree"""
        first = next((x for x in self.parts if x[0] <= a < x[1]), None)
        last = next((x for x in self.parts if x[0] < b <= x[1]), None)
        if first is None or last is None:
            return None
        c = self.owner.createTextCursorByRange(first[2])
        c.goRight(a - first[0], False)
        if first is last:
            c.goRight(b - a, True)
        else:
            end = self.owner.createTextCursorByRange(last[2])
            end.goRight(b - last[0], False)
            c.gotoRange(end, True)
        return c if units(c.getString()) == self.text[a:b] else None


def paragraphs(text):
    """the paragraphs of a text, those in its tables too"""
    e = text.createEnumeration()
    while e.hasMoreElements():
        p = e.nextElement()
        if p.supportsService("com.sun.star.text.TextTable"):
            for name in p.CellNames:
                yield from paragraphs(p.getCellByName(name))
        elif hasattr(p, "createEnumeration"):
            yield text, p


def shapes(page):
    for i in range(page.Count):
        s = page.getByIndex(i)
        if s.supportsService("com.sun.star.drawing.GroupShape"):
            yield from shapes(s)
        else:
            yield s


def shape_texts(s):
    if s.supportsService("com.sun.star.drawing.TableShape"):
        m = s.Model
        for y in range(m.RowCount):
            for x in range(m.ColumnCount):
                yield m.getCellByPosition(x, y)
    elif hasattr(s, "createEnumeration") and s.getString() and not getattr(s, "IsEmptyPresentationObject", False):
        yield s


class Places:
    """every paragraph the check visits, in the program's order; each with what shows it on the screen"""
    def __init__(self, box):
        self.box, self.doc, self.ctrl = box, box.doc, box.s.ctrl
        self.start, self.only, self.rows, self.all = (0, 0), None, [], None
        getattr(self, box.app)()

    def add(self, text, p, show=None):
        self.rows.append((text, p, show))

    def word(self):
        doc, vc, sel = self.doc, self.ctrl.getViewCursor(), self.ctrl.getSelection()
        chosen = sel is not None and sel.supportsService("com.sun.star.text.TextRanges") and [r for r in (sel.getByIndex(i) for i in range(sel.getCount())) if r.getString()]
        texts = [doc.Text]
        for notes in (doc.Footnotes, doc.Endnotes):
            texts += [notes.getByIndex(i) for i in range(notes.Count)]
        frames = doc.TextFrames
        texts += [frames.getByIndex(i) for i in range(frames.Count)]
        styles = doc.StyleFamilies.getByName("PageStyles")
        for i in range(styles.Count):
            st = styles.getByIndex(i)
            if st.isInUse():
                for on, name in (("HeaderIsOn", "HeaderText"), ("FooterIsOn", "FooterText")):
                    if getattr(st, on):
                        texts.append(getattr(st, name))
        for t in texts:
            for text, p in paragraphs(t):
                self.add(text, p)
        for s in shapes(doc.DrawPage):
            if not s.supportsService("com.sun.star.text.TextFrame"):
                for t in shape_texts(s):
                    for text, p in paragraphs(t):
                        self.add(text, p, lambda s=s: self.ctrl.select(s))
        at = chosen[0] if chosen else vc
        here, mine = self.find(at)
        if chosen:                                              # a selection: only its paragraphs, from its first to its last word
            rows, limits = [], {}
            for r in chosen:
                for i, (text, p, show) in enumerate(self.rows):
                    try:
                        if text.compareRegionStarts(p.getEnd(), r.getStart()) > 0 or text.compareRegionStarts(p.getStart(), r.getEnd()) < 0:
                            continue
                        a = self.offset(text, p, r.getStart()) if text.compareRegionStarts(p.getStart(), r.getStart()) > 0 else 0
                        b = self.offset(text, p, r.getEnd()) if text.compareRegionStarts(p.getEnd(), r.getEnd()) < 0 else None
                    except Exception:                           # another text of the document
                        continue
                    limits[len(rows)] = (a, b)
                    rows.append((text, p, show))
            if rows:
                self.all = self.rows, self.find(chosen[-1].getEnd())
                self.rows, self.only = rows, limits
                return
        self.start = (here, mine)

    def rest(self):
        """after a selection: the rest of the document, from the end of the selection"""
        self.rows, self.start = self.all
        self.only = self.all = None

    def find(self, r):
        for i, (text, p, _show) in enumerate(self.rows):
            try:
                if text.compareRegionStarts(p.getStart(), r.getStart()) >= 0 and text.compareRegionStarts(p.getEnd(), r.getStart()) <= 0:
                    n = self.offset(text, p, r.getStart())
                    t = units(p.getString())
                    while 0 < n <= len(t) and not t[n - 1].isspace():
                        n -= 1                                  # the word the pointer stands in is looked at as well
                    return i, n
            except Exception:                                   # another text of the document
                continue
        return 0, 0

    @staticmethod
    def offset(text, p, r):
        c = text.createTextCursorByRange(p.getStart())
        c.gotoRange(r, True)
        return len(units(c.getString()))

    def excel(self):
        doc = self.doc
        sel = doc.CurrentSelection
        many = sel if sel.supportsService("com.sun.star.sheet.SheetCellRanges") else None
        ranges = [many.getByIndex(i) for i in range(many.Count)] if many else [sel] if hasattr(sel, "RangeAddress") else []
        one = len(ranges) == 1 and ranges[0].supportsService("com.sun.star.sheet.SheetCell")
        sheet = self.ctrl.ActiveSheet
        if not ranges or one:
            area = sheet.createCursor()
            area.gotoEndOfUsedArea(False)
            a = area.RangeAddress
            whole = sheet.getCellRangeByPosition(0, 0, a.EndColumn, a.EndRow)
            at = (ranges[0].CellAddress.Row, ranges[0].CellAddress.Column) if one else (0, 0)
            ranges = [whole]
        else:
            self.only, at = {}, (0, 0)
        cells = []
        for r in ranges:
            found = r.queryContentCells(4)                      # texts, no numbers and no formulas
            for i in range(found.Count):
                q = found.getByIndex(i)
                a = q.RangeAddress
                cells += [(y, x) for y in range(a.StartRow, a.EndRow + 1) for x in range(a.StartColumn, a.EndColumn + 1)]
        for y, x in sorted(set(cells)):
            c = sheet.getCellByPosition(x, y)
            first = len(self.rows)
            for text, p in paragraphs(c):
                self.add(text, p, lambda c=c: self.ctrl.select(c))
            if self.only is None and (y, x) >= at and self.start == (0, 0) and at != (0, 0):
                self.start = (first, 0)
        if self.only is None and cells and at > max(cells):
            self.start = (len(self.rows), 0)

    def powerpoint(self):
        pages = self.doc.DrawPages
        now = self.ctrl.getCurrentPage()
        for i in range(pages.Count):
            page = pages.getByIndex(i)
            if page == now:
                self.start = (len(self.rows), 0)
            for sheet in (page, page.NotesPage):
                for s in shapes(sheet):
                    for t in shape_texts(s):
                        for text, p in paragraphs(t):
                            self.add(text, p, lambda s=s, page=page, notes=sheet is not page: self.show_slide(s, page, notes))

    def show_slide(self, shape, page, notes):
        if self.ctrl.getCurrentPage() != page:
            self.ctrl.setCurrentPage(page)
        if not notes:
            self.ctrl.select(shape)


class Spelling(Box):
    kind = "Spelling"

    def values(self):
        s, app = self.s, self.app
        self.check = Checker(s.new)
        self.breaks = s.new("com.sun.star.i18n.BreakIterator")
        self.dicts = s.new("com.sun.star.linguistic2.DictionaryList")
        self.places = Places(self)
        self.at = self.places.start
        self.around, self.now, self.back, self.always = False, None, [], {}
        first = self.next()
        names = [[n, self.shown(n)] for n in self.own()] or [["standard.dic", "CUSTOM.DIC"]]
        return {"values": {"dictionary": names[0][0], "upper": not s.get("Linguistic/SpellChecking", "IsSpellUpperCase")}, "dictionaries": names, "state": first,
                "grammar": s.proof(), "readonly": self.doc.isReadonly()}

    # -- the dictionaries
    @staticmethod
    def shown(name):
        """the dictionary LibreOffice makes for the first added word is Office's CUSTOM.DIC"""
        return "CUSTOM.DIC" if name == "standard.dic" else name.upper()

    def own(self):
        out = []
        for d in self.dicts.Dictionaries:
            if d.DictionaryType.value == "POSITIVE" and d.Name != IGNORED and not (hasattr(d, "isReadonly") and d.isReadonly()):
                out.append(d.Name)
        return sorted(out, key=lambda n: (n != "standard.dic", n))

    def dictionary(self, name):
        d = self.dicts.getDictionaryByName(name)
        if d is None:
            subst = self.s.new("com.sun.star.util.PathSubstitution")
            url = subst.substituteVariables("$(user)/wordbook/" + name, True)
            try:
                self.s.new("com.sun.star.ucb.SimpleFileAccess").createFolder(url.rpartition("/")[0])
            except Exception:
                pass                                            # it is there
            d = self.dicts.createDictionary(name, Locale("", "", ""), uno.Enum("com.sun.star.linguistic2.DictionaryType", "POSITIVE"), url)
            self.dicts.addDictionary(d)
            d.setActive(True)
        return d

    # -- looking
    def limit(self, i):
        only = self.places.only
        return only[i] if only is not None and i in only else (0, None)

    def next(self):
        """goes on to the next word that is wrong; None at the end"""
        rows = self.places.rows
        i, at = self.at
        while True:
            if i >= len(rows):
                if self.around or self.places.only is not None or self.places.start == (0, 0):
                    return self.end()
                if self.app == "excel" and not self.asked_top:
                    self.at = (i, 0)
                    return {"top": "Do you want to continue checking at the beginning of the sheet?"}
                self.around, i, at = True, 0, 0
            if self.around and (i, at) >= self.places.start:
                return self.end()
            text, p, show = rows[i]
            try:
                para = Paragraph(text, p)
            except Exception as e:                              # it is gone
                log("spelling", type(e).__name__, e)
                i, at = i + 1, 0
                continue
            low, high = self.limit(i)
            hit = self.look(para, max(at, low), high)
            if hit is None:
                i, at = i + 1, 0
                continue
            a, b, repeated, loc = hit
            if self.around and (i, a) >= self.places.start:
                return self.end()
            self.now = (i, a, b, para)
            self.at = (i, a)
            word = para.text[a:b]
            if word in self.always and not repeated:            # Change All
                self.put(a, b, self.always[word])
                i, at = i, a + len(units(self.always[word]))
                self.at = (i, at)
                continue
            return self.about(a, b, repeated, loc, show)

    asked_top, names = False, None

    def name(self, loc):
        self.names = self.names or {}
        key = (loc.Language, loc.Country)
        if key not in self.names:
            self.names[key] = name_of(self.s, loc)
        return self.names[key]

    def end(self):
        self.now = None
        if self.places.all is not None:
            return {"more": "Word finished checking the selection.  Do you want to continue checking the remainder of the document?"}
        return {"end": TEXTS[self.app] if self.places.only is None or self.app != "excel" else "The spell check is complete for the selection."}

    def look(self, para, at, high):
        t, n = para.text, len(para.text)
        before = None
        if at:
            m = re.search(r"([^\W\d_]+)\s+$", t[:at])
            before = m and (m.group(1), at)
        while at < n:
            loc = para.locale(at)
            if loc is None:
                at += 1
                before = None
                continue
            b = self.breaks.getWordBoundary(t, at, loc, 1, True)
            a, e = b.startPos, b.endPos
            if e <= at:
                at += 1
                continue
            a = max(a, at)
            word = t[a:e]
            at = e
            if high is not None and a >= high:
                return None
            if not any(c.isalpha() for c in word):
                if word.strip():
                    before = None
                continue
            if self.address(t, a, e):
                before = None
                continue
            if self.app != "excel" and before and before[0].lower() == word.lower() and t[before[1]:a].isspace():
                return a, e, True, loc
            before = (word, e)
            if self.check.has(loc) and not self.check.valid(word, loc):
                stem = word.rstrip(".")
                if stem != word and (not stem or self.check.valid(stem, loc)):
                    continue
                return a, a + len(stem), False, loc
        return None

    @staticmethod
    def address(t, a, e):
        """an Internet or file address is no word"""
        s, z = a, e
        while s > 0 and not t[s - 1].isspace():
            s -= 1
        while z < len(t) and not t[z].isspace():
            z += 1
        x = t[s:z].lower()
        return "@" in x or "://" in x or x.startswith(("www.", "mailto:")) or "\\" in x

    def about(self, a, b, repeated, loc, show):
        i, _a, _b, para = self.now
        t = para.text
        word = t[a:b]
        r = para.range(a, b)
        if r is None:                                           # the document counts in another way here: go on behind it
            self.at = (i, b)
            return self.next()
        try:
            show() if show else self.s.ctrl.select(r)
        except Exception as e:
            log("spelling show", type(e).__name__, e)
        out = {"word": word, "repeated": repeated, "suggestions": [] if repeated else self.check.suggest(word, loc),
               "name": self.name(loc), "undo": bool(self.back)}
        if self.app == "word":
            s = max(0, self.breaks.beginOfSentence(t, a, loc))
            e = self.breaks.endOfSentence(t, a, loc)
            e = len(t) if e < b else e
            out.update(sentence=t[s:e], at=[a - s, b - s], clean=OBJECT not in t[s:e])
            self.sentence = (s, e)
        if self.app == "excel":
            out["cell"] = t
        return out

    # -- doing
    def put(self, a, b, new):
        """writes over a part of the present paragraph; True: it is done"""
        i, _a, _b, para = self.now
        r = para.range(a, b)
        if r is None or self.doc.isReadonly():
            return False
        old = r.getString()
        if old == new:
            return True
        self.record(para, a, r, old, new)
        para.read()
        return True

    def record(self, para, a, r, old, new):
        um = self.doc.UndoManager
        many = len(um.getAllUndoActionTitles())
        um.enterUndoContext("Spelling Change")
        try:
            r.setString(new)
            if self.app == "powerpoint":                        # Impress keeps no step for a text changed by a program

                def over(was, now):
                    x = para.read().range(a, a + len(units(was)))
                    if x is not None and x.getString() == was:
                        x.setString(now)
                um.addUndoAction(Step("Spelling Change", lambda: over(new, old), lambda: over(old, new)))
        finally:
            um.leaveUndoContext()
        self.steps = len(um.getAllUndoActionTitles()) - many

    steps = 0

    def asked(self, m):
        act, was = m["act"], (self.at, self.around, dict(self.always))
        if act == "undo":
            if not self.back:
                return {"state": self.next()}
            place, undo = self.back.pop()
            try:
                undo()
            except Exception as e:
                log("spelling undo", type(e).__name__, e)
            self.at, self.around, self.always = place
            return {"state": self.next()}
        if act == "suggest":
            return {"suggestions": self.guess(m["word"])}
        if act == "more":
            self.places.rest()
            self.at, self.around = self.places.start, False
            return {"state": self.next()}
        if act == "top":
            self.asked_top = True
            return {"state": self.next()}
        if act == "options":
            return {"options": self.s.read()}
        if act == "again":                                      # the settings are others now
            return {"state": self.next()}
        if self.now is None:
            return {"state": self.end()}
        i, a, b, para = self.now
        word, undo = para.text[a:b], lambda: None
        self.steps = 0
        if act == "ignore":
            self.at = (i, b)
        elif act == "ignoreall":
            d = self.dicts.getDictionaryByName(IGNORED)
            if d is not None and d.add(word, False, ""):
                undo = lambda: d.remove(word)
            self.at = (i, b)
        elif act == "add":
            d = self.dictionary(m["dictionary"])
            new = d.add(word, False, "")
            if hasattr(d, "store"):
                d.store()

            def undo():
                if new:
                    d.remove(word)
                    d.store()
            self.at = (i, b)
        elif act == "delete":                                   # a repeated word, with the space before it
            s = a
            while s > 0 and para.text[s - 1].isspace():
                s -= 1
            if not self.put(s, b, ""):
                return self.stuck()
            undo = self.undo_doc
            self.at = (i, s)
        elif act == "sentence":                                 # typed in the box itself: only what is different is written
            s, e = self.sentence
            old, new = para.text[s:e], m["to"]
            x = 0
            while x < min(len(old), len(new)) and old[x] == new[x]:
                x += 1
            y = 0
            while y < min(len(old), len(new)) - x and old[-1 - y] == new[-1 - y]:
                y += 1
            if old != new:
                if s + x == e - y:                              # only something new: written together with the sign before or after it
                    if x:
                        x -= 1
                    elif y:
                        y -= 1
                if not self.put(s + x, e - y, new[x:len(new) - y]):
                    return self.stuck()
                undo = self.undo_doc
            self.at = (i, s)
        else:                                                   # change, changeall, autocorrect
            new = m["to"]
            if act == "autocorrect":
                from paneless_autocorrect import Lists
                Lists(self.s).put(word, new, para.locale(a))
            if not self.put(a, b, new):
                return self.stuck()
            undo = self.undo_doc
            if act == "changeall":
                self.always[word] = new
            self.at = (i, a + len(units(new)))
        self.back.append((was, undo))
        return {"state": self.next()}

    def undo_doc(self):
        self.doc.UndoManager.undo()

    def stuck(self):
        return {"locked": True}

    def guess(self, word):
        loc = self.now[3].locale(self.now[1])
        return self.check.suggest(word, loc) if word.strip() else []

    def answer(self, m):
        if "upper" in m:                                        # Excel: Ignore UPPERCASE, a setting of the program
            self.s.put("Linguistic/SpellChecking", "IsSpellUpperCase", not m["upper"])
            return
        super().answer(m)


# ---- languages

def languages(s, checked=False):
    """[name, "en-US", with a spelling checker] of every language LibreOffice knows by name"""
    have = {(x.Language, x.Country) for x in s.new("com.sun.star.linguistic2.LinguServiceManager").getSpellChecker().getLocales()}
    out = []
    for loc in s.new("com.sun.star.i18n.LocaleData").getAllInstalledLocaleNames():
        out.append([name_of(s, loc), loc.Language + ("-" + loc.Country if loc.Country else ""), (loc.Language, loc.Country) in have])
    out.sort(key=lambda x: x[0].lower())
    return [x for x in out if x[2]] if checked else out


OFFICE = {"English (USA)": "English (U.S.)", "English (UK)": "English (U.K.)", "English (United States)": "English (U.S.)", "English (United Kingdom)": "English (U.K.)"}


def name_of(s, loc):
    d = s.new("com.sun.star.i18n.LocaleData").getLanguageCountryInfo(loc)
    name = d.LanguageDefaultName + (" (%s)" % d.CountryDefaultName if d.CountryDefaultName and loc.Country else "")
    return OFFICE.get(name, name)


class Language(Box):
    """Word: Tools > Language > Set Language; PowerPoint: Tools > Language"""
    kind = "Language"

    def values(self):
        self.ts = self.targets()
        seen = {(t.CharLocale.Language, t.CharLocale.Country) if t.getPropertyState("CharLocale").value != "AMBIGUOUS_VALUE" else None for t in self.ts}
        one = seen.pop() if len(seen) == 1 else None
        now = None if one is None else "-".join(x for x in one if x)
        if self.app == "word" and one and one[0] in NONE:
            now = ""
        return {"values": {"language": now, "none": now == ""}, "languages": languages(self.s), "mixed": one is None}

    def targets(self):
        if self.app == "word":
            from paneless_word import targets
            return targets(self.s)
        sel = self.s.ctrl.getSelection()
        if sel is None:
            raise ValueError("nothing is selected")
        out = []
        if hasattr(sel, "createTextCursorByRange") and hasattr(sel, "getString") and not hasattr(sel, "Count"):
            return [sel]
        for i in range(sel.Count):
            for t in shape_texts(sel.getByIndex(i)):
                c = t.createTextCursor()
                c.gotoStart(False)
                c.gotoEnd(True)
                out.append(c)
        if not out:
            raise ValueError("no text is selected")
        return out

    def done(self, v):
        if self.doc.isReadonly():
            return
        tag = "zxx" if v.get("none") else v["language"]
        if tag is None:
            return
        a, _, b = tag.partition("-")
        loc = Locale(a, b, "")

        def work():
            old = [(t, t.CharLocale) for t in self.ts]
            for t in self.ts:
                t.CharLocale = loc
            if self.app == "powerpoint":
                def put(rows):
                    for t, x in rows:
                        t.CharLocale = x
                self.doc.UndoManager.addUndoAction(Step("Language", lambda: put(old), lambda: put([(t, loc) for t, _x in old])))
        self.step("Language", work)

    def answer(self, m):
        if "default" in m:
            self.default = m["default"]
        super().answer(m)

    default = None

    def closed(self):
        super().closed()
        if self.default:
            self.s.put("Linguistic/General", "DefaultLocale", self.default)
