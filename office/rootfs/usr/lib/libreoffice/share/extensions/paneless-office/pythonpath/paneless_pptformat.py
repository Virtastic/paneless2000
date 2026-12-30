# The work behind the boxes of PowerPoint 2000's Format menu and Insert > Symbol (/usr/lib/paneless/office-options/pptformatboxes.py).  Everything is done with
# LibreOffice's own functions.  Impress notes nothing in its Undo list for a change made through its API, and such a change is lost while the pointer stands in a text;
# so every step here leaves the text, lets LibreOffice note the whole text (Words.note), does the work and puts the pointer back where it was.
import re

import uno
import unohelper

from paneless_boxes import Box, Step, log, props, show
from paneless_options import first_thread
from paneless_word import MIXED, SLANT, Taken, read

LEFT, RIGHT, HOME, ESCAPE, F2 = 1026, 1027, 1028, 1281, 769
SHIFT, CTRL = 1, 2
FACES = {"Regular": (False, False), "Bold": (True, False), "Italic": (False, True), "Bold Italic": (True, True)}
MM = 2540 / 72                                  # one point in 1/100 mm
AUTO = -1


class Part:
    """a paragraph of a table's cell, or a piece of one: LibreOffice's own list of them is broken for cells and ends the program"""
    TextPortionType = "Text"
    LOOK = ("CharFontName", "CharHeight", "CharColor", "CharWeight", "CharPosture", "CharUnderline", "CharShadowed", "CharRelief", "CharEscapement")

    def __init__(self, cell, a, b, whole):
        self.__dict__.update(cell=cell, a=a, b=b, whole=whole, c=span(cell, a, b))

    def __getattr__(self, n):
        return getattr(self.c, n)

    def __setattr__(self, n, v):
        setattr(self.c, n, v)

    def pieces(self):
        at, last = self.a, None
        for i in range(self.a, self.b):
            c = span(self.cell, i, i + 1)
            look = [c.getPropertyValue(n) for n in self.LOOK]
            if last is not None and look != last:
                yield Part(self.cell, at, i, False)
                at = i
            last = look
        if self.b > self.a:
            yield Part(self.cell, at, self.b, False)


def each(x):
    if isinstance(x, Part):
        yield from x.pieces()
        return
    if hasattr(x, "createTextCursor") and not hasattr(x, "getShapeType"):          # a cell
        at = 0
        for line in x.getString().split("\n"):
            yield Part(x, at, at + len(line), True)
            at += len(line) + 1
        return
    e = x.createEnumeration()
    while e.hasMoreElements():
        yield e.nextElement()


def length(p):
    """how many places of the pointer a paragraph has: a field is one"""
    return sum(1 if q.TextPortionType == "TextField" else len(q.getString()) for q in each(p))


def go(c, n, mark=False):
    while n > 0:
        c.goRight(min(n, 30000), mark)
        n -= 30000


def leaves(shapes):
    """the shapes with a text, those inside groups too"""
    for s in shapes:
        if s.supportsService("com.sun.star.drawing.GroupShape"):
            yield from leaves([s.getByIndex(i) for i in range(s.getCount())])
        elif s.getShapeType().endswith(".TableShape"):
            t = s.Model
            for r in range(t.RowCount):
                for c in range(t.ColumnCount):
                    yield t.getCellByPosition(c, r)
        elif hasattr(s, "createTextCursor") and s.getShapeType().rpartition(".")[2] not in ("GraphicObjectShape", "OLE2Shape", "ChartShape", "MediaShape"):
            yield s


def keep(objects, names):
    """what these objects have now; put_back() gives it to them again"""
    out = []
    for o in objects:
        for n in names:
            try:
                st = o.getPropertyState(n).value
                if st != "AMBIGUOUS_VALUE":
                    out.append((o, n, st == "DEFAULT_VALUE", o.getPropertyValue(n)))
            except Exception:
                pass
    return out


def put_back(kept):
    for o, n, default, v in kept:
        try:
            if default:
                o.setPropertyToDefault(n)
            else:
                o.setPropertyValue(n, v)
        except Exception as e:
            log("undo", n, type(e).__name__, e)


class Words:
    """the text a box is for: what is marked in a text, the word at the pointer, or everything in the selected shapes; in the master, its styles"""
    need_text = True

    def __init__(self, s):
        self.s, self.ctrl, self.edit, self.styles = s, s.ctrl, None, []
        sel = self.ctrl.getSelection()
        if sel is None:
            self.shapes, self.texts = [], []
            self.styles = [s.doc.StyleFamilies.getByName("graphics").getByName("standard")]             # nothing is selected: what new objects get
            return
        if hasattr(sel, "getString") and not hasattr(sel, "getCount"):
            self.inside(sel)
        elif sel.supportsService("com.sun.star.drawing.Shapes") or hasattr(sel, "getCount"):
            self.shapes = [sel.getByIndex(i) for i in range(sel.getCount())]
            self.texts = list(leaves(self.shapes))
            if len(self.shapes) == 1 and self.texts == self.shapes and self.texts[0].getString():
                self.pointer()
        else:
            raise ValueError("no text and no shape")
        if not self.texts and self.need_text:
            raise ValueError("a selection without text")
        if self.master():
            self.styles = self.master_styles()

    # -- the pointer
    def surface(self):
        """the window that shows the slide"""
        w = self.s.frame.getComponentWindow()
        for _ in range(3):
            w = max(w.getWindows(), key=lambda x: x.PosSize.Width * x.PosSize.Height)
        return w

    def key(self, code, mod=0, n=1):
        w = self.surface()
        tk = self.s.new("com.sun.star.awt.Toolkit")
        e = uno.createUnoStruct("com.sun.star.awt.KeyEvent")
        e.KeyCode, e.Modifiers, e.Source = code, mod, w
        for _ in range(n):
            tk.keyPress(e)
            tk.keyRelease(e)
            tk.reschedule()                     # on Office's own thread keys wait until it looks for them

    def pointer(self):
        """LibreOffice does not tell whether the pointer stands in the text of the selected shape.  Ctrl+Shift+Left marks a word there; else it does nothing but scroll"""
        at = self.ctrl.ViewOffset
        for k, back in ((LEFT, RIGHT), (RIGHT, LEFT)):
            self.key(k, SHIFT | CTRL)
            sel = self.ctrl.getSelection()
            if sel is not None and hasattr(sel, "getString") and not hasattr(sel, "getCount"):
                self.inside(sel, end=k == LEFT)
                return
        self.ctrl.ViewOffset = at

    def inside(self, sel, end=None):
        """sel: the marked text; end: only its end (True) or its beginning (False) counts"""
        spots = sel.getStart(), sel.getEnd()
        self.leave()
        got = self.ctrl.getSelection()
        self.shapes = [got.getByIndex(i) for i in range(got.getCount())]
        t = self.shapes[0]
        if len(self.shapes) != 1 or t.getShapeType().endswith(".TableShape"):
            self.cell(sel, t)
            return
        self.texts = [t]
        a, b = self.place(t, spots[0]), self.place(t, spots[1])
        if a > b:
            a, b = b, a
        self.edit = (a, b) if end is None else (b, b) if end else (a, a)
        self.enter()

    def cell(self, sel, t):
        """a text in a table's cell: the whole cell is meant"""
        self.shapes = [t]
        text = sel.getText().getString()
        self.texts = [c for c in leaves([t]) if c.getString() == text][:1]

    @staticmethod
    def place(t, spot):
        """how many steps of the pointer a place lies behind the beginning"""
        c, n = t.createTextCursorByRange(spot), 0
        c.collapseToStart()
        while c.goLeft(1, False):
            n += 1
        return n

    def leave(self):
        """out of the text: until then the shape does not know what was typed"""
        self.key(ESCAPE)

    def enter(self):
        """back into the text, to the same place"""
        if self.edit is None:
            return
        a, b = self.edit
        self.ctrl.select(self.shapes[0])
        self.key(F2)
        if hasattr(self.ctrl.getSelection(), "getCount") and self.texts and self.texts[0].getString() and not self.caret():
            return                                              # still the object itself: the arrow keys would move it
        self.key(HOME, CTRL)
        self.key(RIGHT, 0, a)
        self.key(RIGHT, SHIFT, b - a)

    def caret(self):
        """is a text open?  Its pointer tells more than the selection, which is the object as long as nothing is marked"""
        self.key(HOME, CTRL)
        self.key(RIGHT, SHIFT)
        return not hasattr(self.ctrl.getSelection(), "getCount")

    def word(self):
        """the place that is meant: with nothing marked the word around the pointer"""
        a, b = self.edit
        if a != b:
            return a, b
        t = self.texts[0].getString()
        while a > 0 and a <= len(t) and (t[a - 1].isalnum() or t[a - 1] in "'\u2019"):
            a -= 1
        while b < len(t) and (t[b].isalnum() or t[b] in "'\u2019"):
            b += 1
        return a, b

    # -- the master
    def master(self):
        try:
            return self.ctrl.IsMasterPageMode and all(hasattr(t, "getShapeType") and t.getShapeType() in ("com.sun.star.presentation.TitleTextShape", "com.sun.star.presentation.OutlinerShape")
                                                      for t in self.texts)
        except Exception:
            return False

    def master_styles(self):
        """the title of the master and its five levels are styles"""
        fam = self.s.doc.StyleFamilies.getByName(self.ctrl.CurrentPage.Name)
        out = []
        for t in self.texts:
            if t.getShapeType().endswith("TitleTextShape"):
                out.append("title")
            else:
                levels = {min(4, p.NumberingLevel or 0) for p in self.paragraphs()} if self.edit else range(5)
                out += ["outline%d" % (n + 1) for n in sorted(levels)]
        return [fam.getByName(n) for n in out]

    # -- characters and paragraphs
    def cursors(self):
        out = []
        for t in self.texts:
            c = t.createTextCursor()
            if self.edit is None:
                c.gotoStart(False)
                c.gotoEnd(True)
            else:
                a, b = self.word()
                c.gotoStart(False)
                go(c, a)
                go(c, b - a, True)
            out.append(c)
        return out

    def readers(self):
        """what tells the present values"""
        if self.styles:
            return self.styles
        cs = [c for c in self.cursors() if c.getString() or self.edit]
        return cs or self.texts

    def writers(self):
        """what takes the new ones: a whole shape keeps them for text that is typed later, too"""
        if self.styles:
            return self.styles
        return self.cursors() if self.edit else [x for x in self.cursors() if x.getString()] + self.texts

    def paragraphs(self):
        for t in self.texts:
            at = 0
            for p in each(t):
                n = length(p)
                if self.edit is None or at <= self.edit[1] and at + n >= self.edit[0]:
                    yield p
                at += n + 1

    def blocks(self):
        """what a paragraph format goes to"""
        if self.styles:
            return self.styles
        return list(self.paragraphs()) + (self.texts if self.edit is None else [])

    def string(self):
        return " ".join(c.getString() for c in self.cursors()) if self.texts else ""

    # -- one line in the Undo list
    NOTES = (("CharShadowed", ".uno:Shadowed", "Shadowed"), ("CharContoured", ".uno:OutlineFont", "OutlineFont"))

    def note(self):
        """LibreOffice notes a shape with its whole text as soon as one of its own commands changes it: such a command sets here what the text has already"""
        for t in self.shapes:
            self.ctrl.select(t)
            inner = list(leaves([t]))
            for name, cmd, arg in self.NOTES:
                cs = []
                for x in inner:
                    c = x.createTextCursor()
                    c.gotoStart(False); c.gotoEnd(True)
                    cs.append(c)
                v = read(cs, name)
                if v is not MIXED:
                    self.s.run(cmd, **{arg: bool(v)})
                    break
            else:                               # both differ inside the text: the pieces get their own back
                was = [(q, q.getPropertyValue("CharShadowed")) for x in inner for p in each(x) for q in each(p)]
                self.s.run(".uno:Shadowed", Shadowed=False)
                for q, v in was:
                    q.setPropertyValue("CharShadowed", v)
        if len(self.shapes) > 1:
            got = self.s.new("com.sun.star.drawing.ShapeCollection")
            for t in self.shapes:
                got.add(t)
            self.ctrl.select(got)

    def step(self, title, work, names=()):
        """names: the properties that work() may change in styles"""
        um = self.s.doc.UndoManager
        if self.edit:
            self.leave()
        um.enterUndoContext(title)
        try:
            if self.styles:
                before = keep(self.styles, names)
                work()
                after = keep(self.styles, names)
                um.addUndoAction(Step(title, lambda: put_back(before), lambda: put_back(after)))
            else:
                self.note()
                work()
        finally:
            um.leaveUndoContext()
            self.enter()


def scheme(s):
    """the eight colours of the slide's scheme, as they are in the design: background, text, shadows, title, fills, accent, hyperlink, followed hyperlink"""
    out = [0xFFFFFF, 0, 0x808080, 0, 0x00CC99, 0x3333CC, 0xCCCCFF, 0xB2B2B2]
    try:
        page = s.ctrl.CurrentPage
        m = page.MasterPage if hasattr(page, "MasterPage") and page.MasterPage is not None else page
        fam, std = s.doc.StyleFamilies.getByName(m.Name), s.doc.StyleFamilies.getByName("graphics").getByName("standard")
        back = page.Background if getattr(page, "Background", None) is not None else fam.getByName("background")
        solid = lambda c, d: d if c in (None, -1) else c & 0xFFFFFF
        if back.FillStyle.value == "SOLID":
            out[0] = back.FillColor
        out[1], out[3] = solid(fam.getByName("outline1").CharColor, 0), solid(fam.getByName("title").CharColor, 0)
        out[2], out[4] = solid(std.ShadowColor, out[2]), solid(std.FillColor, out[4])
        t = {p.Name: p.Value for p in m.ThemeUnoRepresentation or ()}
        c = t.get("ColorScheme")
        if c and t.get("ColorSchemeName") != "LibreOffice":
            out[5], out[6], out[7] = c[5], c[10], c[11]
    except Exception as e:
        log("scheme", type(e).__name__, e)
    return out


def fonts_of(s):
    dev = s.new("com.sun.star.awt.Toolkit").createScreenCompatibleDevice(1, 1)
    return sorted({f.Name for f in dev.getFontDescriptors() if f.Name and not f.Name.startswith("PANELESS")}, key=str.lower)


class Ppt(Box):
    ctrl = property(lambda self: self.s.ctrl)


class Format(Ppt):
    """Preview does the work and takes it back when another one follows or the box is cancelled"""
    title = ""
    seen = False

    def values(self):
        self.mixed = []
        self.at = Words(self.s)
        self.ts = self.at.readers()
        v, more = self.look()
        return dict({"values": v, "mixed": self.mixed, "scheme": scheme(self.s)}, **more)

    def get(self, name, key=None, turn=lambda x: x):
        v = read(self.ts, name)
        if v is MIXED:
            if key:
                self.mixed.append(key)
            return None
        return turn(v)

    def answer(self, m):
        if "preview" in m:
            self.back()
            v = m["preview"]
            if v["changed"] and not self.doc.isReadonly():
                self.seen = self.make(v) is not False
        else:
            super().answer(m)

    def back(self):
        if self.seen:
            self.seen = False
            if self.at.edit:
                self.at.leave()
            self.doc.UndoManager.undo()
            self.doc.UndoManager.clearRedo()
            self.at.enter()

    def closed(self):
        try:
            self.back()
        except Exception as e:
            log("box", self.kind, type(e).__name__, e)
        super().closed()

    def done(self, v):
        if v["changed"] and not self.doc.isReadonly():
            self.make(v)

    def make(self, v):
        self.at.step(self.title or self.kind, lambda: self.work(v, set(v["changed"])), self.NAMES)

    NAMES = ()


class Font(Format):
    kind, title = "PptFont", "Font"
    NAMES = ("CharFontName", "CharFontStyleName", "CharHeight", "CharWeight", "CharPosture", "CharUnderline", "CharShadowed", "CharRelief", "CharEscapement", "CharEscapementHeight", "CharColor")

    def look(self):
        g = self.get
        bold, slant, h, esc, line, relief, color = g("CharWeight"), g("CharPosture"), g("CharHeight"), g("CharEscapement"), g("CharUnderline"), g("CharRelief"), g("CharColor")
        style = "" if bold is None or slant is None else next(k for k, x in FACES.items() if x == (bold > 100, slant.value != "NONE"))
        if esc is None:
            self.mixed += ["super", "sub"]
        if line is None:
            self.mixed.append("under")
        if relief is None:
            self.mixed.append("emboss")
        esc = {14000: 30, -14000: -25}.get(esc, esc)
        if color is not None and (color == -1 or color & 0xFF000000):
            color = -1
        return ({"font": g("CharFontName") or "", "fstyle": style, "size": "" if h is None else "%g" % round(h, 1), "under": bool(line), "shadow": g("CharShadowed", "shadow", bool), "emboss": relief == 1,
                 "super": bool(esc and esc > 0), "sub": bool(esc and esc < 0), "offset": esc, "default": False},
                {"fonts": fonts_of(self.s), "color": color})

    def make(self, v):
        if v["default"]:
            v["changed"] = [c for c in v["changed"] if c != "default"]
        super().make(v)
        if v["default"]:
            self.default(v)
        a = self.at
        if a.edit and a.edit[0] == a.edit[1] and a.word()[0] == a.word()[1]:
            self.typed(v, set(v["changed"]))

    def typed(self, v, c):
        """the pointer stands in no word: what is typed next has the new look"""
        run = self.s.run
        if "font" in c:
            run(".uno:CharFontName", **{"CharFontName.FamilyName": v["font"].strip()})
        if "size" in c:
            run(".uno:FontHeight", **{"FontHeight.Height": float(v["size"])})
        if "fstyle" in c:
            bold, slant = FACES[v["fstyle"]]
            run(".uno:Bold", Bold=bold)
            run(".uno:Italic", Italic=slant)
        if "under" in c:
            run(".uno:Underline", **{"Underline.LineStyle": uno.Any("short", 1 if v["under"] else 0)})
        if "shadow" in c:
            run(".uno:Shadowed", Shadowed=bool(v["shadow"]))
        if "color" in c:
            run(".uno:Color", Color=v["color"])

    def work(self, v, c, to=None):
        ts = to or self.at.writers()

        def p(name, value):
            for t in ts:
                t.setPropertyValue(name, value)
        if "font" in c:
            p("CharFontName", v["font"].strip())
            p("CharFontStyleName", "")
        if "fstyle" in c:
            bold, slant = FACES[v["fstyle"]]
            p("CharWeight", 150.0 if bold else 100.0)
            p("CharPosture", SLANT(slant))
        if "size" in c:
            p("CharHeight", float(v["size"]))
        if "under" in c and v["under"] is not None:
            p("CharUnderline", 1 if v["under"] else 0)
        if "shadow" in c and v["shadow"] is not None:
            p("CharShadowed", v["shadow"])
        if "emboss" in c and v["emboss"] is not None:
            p("CharRelief", 1 if v["emboss"] else 0)
        if "offset" in c:
            n = v["offset"] if v["super"] or v["sub"] else 0
            p("CharEscapement", n)
            p("CharEscapementHeight", 58 if n else 100)
        if "color" in c:
            p("CharColor", v["color"])

    def default(self, v):
        """Default for new objects"""
        std = self.doc.StyleFamilies.getByName("graphics").getByName("standard")
        c = {k for k in ("font", "fstyle", "size") if v[k]} | {k for k in ("under", "shadow", "emboss") if v[k] is not None} | ({"color"} if v["color"] is not None else set())
        before = keep([std], self.NAMES)
        self.work(v, c, [std])
        after = keep([std], self.NAMES)
        self.doc.UndoManager.addUndoAction(Step(self.title, lambda: put_back(before), lambda: put_back(after)))


class LineSpacing(Format):
    kind, title = "PptLineSpacing", "Line Spacing"
    NAMES = ("ParaLineSpacing", "ParaTopMargin", "ParaBottomMargin")

    def look(self):
        h = self.get("CharHeight") or max([t.getPropertyValue("CharHeight") for t in self.ts] or [18])
        self.high = h * 1.2                     # one line in points, as PowerPoint reckons
        self.ts = [p for p in self.at.blocks() if not self.at.styles] or self.at.readers()
        v, sp = {}, self.get("ParaLineSpacing")
        n = lambda x: ("%.2f" % x).rstrip("0").rstrip(".") or "0"
        if sp is None:
            v["line"], v["lineby"] = "", "lines"
        elif sp.Mode == 0:
            v["line"], v["lineby"] = n(sp.Height / 100), "lines"
        elif sp.Mode in (1, 3):
            v["line"], v["lineby"] = n(sp.Height / MM), "points"
        else:
            v["line"], v["lineby"] = n(1 + sp.Height / MM / self.high), "lines"
        for k, name in (("before", "ParaTopMargin"), ("after", "ParaBottomMargin")):
            d = self.get(name)
            if d is None:
                v[k], v[k + "by"] = "", "lines"
                continue
            lines = d / MM / self.high
            even = abs(lines * 20 - round(lines * 20)) < .05                    # 0.2 lines were typed, or 12 points
            v[k], v[k + "by"] = (n(round(lines * 20) / 20), "lines") if even else (n(round(d / MM, 1)), "points")
        return v, {"high": self.high}

    def work(self, v, c):
        for t in self.at.blocks():
            if "line" in c:
                sp = uno.createUnoStruct("com.sun.star.style.LineSpacing")
                sp.Mode, sp.Height = (0, round(v["line"] * 100)) if v["lineby"] == "lines" else (3, round(v["line"] * MM))
                t.setPropertyValue("ParaLineSpacing", sp)
            for k, name in (("before", "ParaTopMargin"), ("after", "ParaBottomMargin")):
                if k in c:
                    h = t.getPropertyValue("CharHeight") * 1.2 if k + "by" and v[k + "by"] == "lines" else 1
                    t.setPropertyValue(name, round(v[k] * h * MM))


KINDS = {4: "number", 0: "number", 1: "number", 2: "number", 3: "number", 6: "bullet", 8: "picture"}


def rule(p):
    """how the paragraph is numbered: a dict, or None"""
    r, level = p.getPropertyValue("NumberingRules"), None
    try:
        level = p.getPropertyValue("NumberingLevel")
    except Exception:
        pass
    if r is None or level is None or level < 0:
        return None
    d = {x.Name: x.Value for x in r.getByIndex(min(level, r.getCount() - 1))}
    try:
        if p.getPropertyValue("NumberingIsNumber") is False:
            return None
    except Exception:
        pass
    return d


class Bullets(Format):
    kind, title = "PptBullets", "Bullets and Numbering"
    NAMES = ("NumberingRules", "ParaLeftMargin", "ParaFirstLineIndent")

    def look(self):
        if self.at.styles:
            if self.at.texts:
                rs = [self.level(st) for st in self.at.styles]
            else:
                raise ValueError("no text is selected")
        else:
            rs = [rule(p) for p in self.at.paragraphs()]
        kinds = {KINDS.get(r["NumberingType"], "none") if r else "none" for r in rs}
        one = kinds.pop() if len(kinds) == 1 else None
        r = next((x for x in rs if x), None) or {}
        color = r.get("BulletColor", -1)
        f = r.get("BulletFont")
        same = lambda k: len({str(x.get(k)) for x in rs if x}) < 2
        return {}, {"kind": one, "char": r.get("BulletChar") if one == "bullet" and same("BulletChar") else None, "font": f.Name if f is not None else "", "ntype": r.get("NumberingType"), "suffix": r.get("Suffix"),
                    "size": r.get("BulletRelSize") or 100, "start": r.get("StartWith") or 1, "color": -1 if color in (-1, None) else color & 0xFFFFFF, "fonts": fonts_of(self.s)}

    @staticmethod
    def number_of(st):
        n = st.getName()
        return int(n[-1]) - 1 if n[-1].isdigit() else 0

    def level(self, st):
        r = st.getPropertyValue("NumberingRules")
        return {x.Name: x.Value for x in r.getByIndex(self.number_of(st))} if r is not None else None

    def work(self, v, c):
        pic = None
        if v["kind"] == "picture" and v.get("picture"):
            pic = self.s.new("com.sun.star.graphic.GraphicProvider").queryGraphic(props(URL=uno.systemPathToFileUrl(v["picture"])))
        for p in self.at.styles or list(self.at.paragraphs()):
            style = p in self.at.styles
            on = self.level(p) if style else rule(p)
            if v["kind"] == "none" and "kind" in c:
                if style:
                    self.put(p, self.number_of(p), {"NumberingType": uno.Any("short", 5)})
                elif on:
                    p.setPropertyValue("NumberingIsNumber", False)
                continue
            if on is None and "kind" not in c:
                continue
            new = {}
            if "kind" in c:
                if v["kind"] == "number":
                    new = {"NumberingType": uno.Any("short", v["ntype"]), "Suffix": v["suffix"], "Prefix": ""}
                elif v["kind"] == "bullet":
                    f = uno.createUnoStruct("com.sun.star.awt.FontDescriptor")
                    f.Name = v["font"] or ""
                    if v["char"] >= "\uf000":
                        f.CharSet = 10          # a font of signs
                    new = {"NumberingType": uno.Any("short", 6), "BulletChar": v["char"], "BulletFont": f, "Suffix": "", "Prefix": ""}
                elif pic is not None:
                    size = uno.createUnoStruct("com.sun.star.awt.Size")
                    side = round(p.getPropertyValue("CharHeight") * MM * .8)
                    s = pic.SizePixel
                    size.Width, size.Height = (round(side * s.Width / s.Height), side) if s.Height else (side, side)
                    new = {"NumberingType": uno.Any("short", 8), "GraphicBitmap": pic.queryInterface(uno.getTypeByName("com.sun.star.awt.XBitmap")) or pic, "GraphicSize": size}
            if "size" in c or on is None:
                new["BulletRelSize"] = uno.Any("short", v["size"])
            if "color" in c:
                new["BulletColor"] = v["color"]
            if "start" in c or "kind" in c and v["kind"] == "number":
                new["StartWith"] = uno.Any("short", v["start"])
            level = self.number_of(p) if style else p.getPropertyValue("NumberingLevel")
            if level is None or level < 0:
                level = 0
                p.setPropertyValue("NumberingLevel", 0)
            now = {x.Name: x.Value for x in p.getPropertyValue("NumberingRules").getByIndex(level)}
            if not now.get("LeftMargin") and not (p.getPropertyValue("ParaLeftMargin") or 0):       # a text without room for a sign
                room = round(p.getPropertyValue("CharHeight") * MM * (1.4 if v["kind"] == "number" else 1))
                new.update(LeftMargin=room, FirstLineOffset=-room)
            self.put(p, level, new)
            if not style:
                p.setPropertyValue("NumberingIsNumber", True)

    @staticmethod
    def put(p, level, new):
        r = p.getPropertyValue("NumberingRules")
        d = {x.Name: x.Value for x in r.getByIndex(level) if x.Value is not None and x.Name not in ("GraphicURL",)}
        for k, t in (("NumberingType", "short"), ("Adjust", "short"), ("BulletRelSize", "short"), ("StartWith", "short")):
            if k in d:
                d[k] = uno.Any(t, d[k])
        if "BulletChar" in new:
            d.pop("BulletId", None)
        d.update(new)
        uno.invoke(r, "replaceByIndex", (level, uno.Any("[]com.sun.star.beans.PropertyValue", props(**d))))
        p.setPropertyValue("NumberingRules", r)


class Case(Format):
    kind, title = "PptCase", "Change Case"

    def look(self):
        if self.at.styles and not self.at.texts:
            raise ValueError("no text is selected")
        return {"case": "sentence"}, {}

    def done(self, v):
        if not self.doc.isReadonly():
            self.at.styles = []                 # the letters themselves, also in the master
            self.at.step(self.title, lambda: self.work(v))

    def work(self, v):
        for t in self.at.texts:
            a, b = self.at.word() if self.at.edit else (0, 1 << 30)
            new = self.turn(t, a, b, v["case"])

            def put(i, t=t, new=new):
                for x, y, *text in new:
                    span(t, x, y).setString(text[i])
            put(1)
            if not hasattr(t, "getShapeType"):                      # LibreOffice does not remember the text of a table's cell
                self.doc.UndoManager.addUndoAction(Step(self.title, lambda put=put: put(0), lambda put=put: put(1)))

    @staticmethod
    def turn(t, a, b, how):
        """the letters change piece by piece, so every piece keeps its look"""
        new, at = [], 0
        for p in each(t):
            first, word = True, False
            for q in each(p):
                if q.TextPortionType == "TextField":
                    at += 1
                    continue
                was, out = q.getString(), []
                for i, ch in enumerate(was):
                    if not a <= at + i < b:
                        c = ch
                    elif how == "lower":
                        c = ch.lower()
                    elif how == "upper":
                        c = ch.upper()
                    elif how == "toggle":
                        c = ch.lower() if ch.isupper() else ch.upper()
                    elif how == "title":
                        c = ch.lower() if word else ch.upper()
                    else:
                        c = ch.upper() if first and ch.isalnum() else ch.lower()
                    first = ch in ".!?" or first and not ch.isalnum()
                    word = ch.isalnum() or word and ch in "'\u2019"
                    out.append(c if len(c) == 1 else ch)                        # the German sharp s stays: the places of the text must not move
                if "".join(out) != was:
                    new.append((at, at + len(was), was, "".join(out)))
                at += len(was)
            at += 1
        return new


# ---- fills

INCH = 2540
FILL = ("FillStyle", "FillColor", "FillTransparence", "FillGradient", "FillBitmap", "FillBitmapName", "FillBitmapMode", "FillBitmapSizeX", "FillBitmapSizeY", "FillUseSlideBackground", "FillHatch", "FillBackground")
LINE = ("LineStyle", "LineColor", "LineTransparence", "LineWidth", "LineDash", "LineCap", "LineStart", "LineEnd", "LineStartName", "LineEndName", "LineStartWidth", "LineEndWidth", "LineStartCenter", "LineEndCenter")
SOB = "/usr/lib/libreoffice/share/palette/standard.sob"
enum = lambda t, v: uno.Enum("com.sun.star." + t, v)


def struct(name, **k):
    s = uno.createUnoStruct("com.sun.star." + name)
    for n, v in k.items():
        setattr(s, n, v)
    return s


def png(bits, fg, bg):
    """an 8 x 8 pattern as the bytes of a PNG file"""
    import struct as st
    import zlib
    rows = b"".join(b"\0" + b"".join((fg if b >> (7 - x) & 1 else bg).to_bytes(3, "big") for x in range(8)) for b in bytes.fromhex(bits))
    part = lambda t, d: st.pack(">I", len(d)) + t + d + st.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", st.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")


class Fills:
    """what the boxes with fills have in common"""
    folder = None

    def graphic(self, data=None, path=None):
        gp = self.s.new("com.sun.star.graphic.GraphicProvider")
        if data is None:
            return gp.queryGraphic(props(URL=uno.systemPathToFileUrl(path)))
        st = self.s.ctx.ServiceManager.createInstanceWithArgumentsAndContext("com.sun.star.io.SequenceInputStream", (uno.ByteSequence(data),), self.s.ctx)
        return gp.queryGraphic(props(InputStream=st))

    def bitmap(self, name, data=None, path=None):
        """the name of a picture in the presentation's own table of bitmaps"""
        t = self.doc.createInstance("com.sun.star.drawing.BitmapTable")
        if not t.hasByName(name):
            t.insertByName(name, self.graphic(data, path).queryInterface(uno.getTypeByName("com.sun.star.awt.XBitmap")))
        return name

    def prepare(self, f):
        """everything that may fail, before the presentation is touched: the properties for a fill"""
        t = f["t"]
        if t == "auto":
            return {}
        if t == "none":
            return {"FillStyle": enum("drawing.FillStyle", "NONE")}
        if t == "solid":
            return {"FillStyle": enum("drawing.FillStyle", "SOLID"), "FillColor": f["color"]}
        if t == "slide":
            return {"FillStyle": enum("drawing.FillStyle", "NONE"), "FillUseSlideBackground": True}
        if t == "gradient":
            return {"FillStyle": enum("drawing.FillStyle", "GRADIENT"), "FillGradient": self.gradient(f)}
        if t == "pattern":
            name = self.bitmap("%s %06X %06X" % (f["name"], f["fg"], f["bg"]), png(f["bits"], f["fg"], f["bg"]))
        elif f.get("inside"):
            import zipfile
            name = self.bitmap(f["name"], zipfile.ZipFile(SOB).read("Pictures/" + f["inside"]))
        elif f.get("bitmap"):
            name = f["bitmap"]
        else:
            name = self.bitmap(f["path"].rpartition("/")[2], None, f["path"])
        return {"FillStyle": enum("drawing.FillStyle", "BITMAP"), "FillBitmapName": name, "FillBitmapMode": enum("drawing.BitmapMode", "STRETCH" if t == "picture" else "REPEAT")}

    @staticmethod
    def gradient(f):
        stops, style, n = [(c, p) for c, p in f["stops"]], f["style"], f["variant"]
        turned = lambda s: [(c, 1 - p) for c, p in s[::-1]]
        g = struct("awt.Gradient2", StartIntensity=100, EndIntensity=100, XOffset=50, YOffset=50)
        if style in ("corner", "title"):                    # the last colour lies in the middle
            g.Style = enum("awt.GradientStyle", "RECT")
            if style == "corner":
                g.XOffset, g.YOffset = ((0, 0), (100, 0), (0, 100), (100, 100))[n]
            if style == "corner" or n == 0:
                stops = turned(stops)
        else:
            g.Angle = {"horizontal": 0, "vertical": 900, "up": 450, "down": 1350}[style]
            g.Style = enum("awt.GradientStyle", "LINEAR" if n < 2 else "AXIAL")
            if (n in (1, 2)) != (style == "down" and n < 2):
                stops = turned(stops)
        g.StartColor, g.EndColor = stops[0][0], stops[-1][0]
        if len(stops) > 2:
            rgb = lambda c: struct("rendering.RGBColor", Red=(c >> 16) / 255, Green=(c >> 8 & 255) / 255, Blue=(c & 255) / 255)
            g.ColorStops = tuple(struct("awt.ColorStop", StopOffset=float(p), StopColor=rgb(c)) for c, p in stops)
        return g

    def pour(self, o, f, ready):
        if f["t"] == "auto":
            for n in FILL:
                try:
                    o.setPropertyToDefault(n)
                except Exception:
                    pass
            return
        for n, v in ready.items():
            o.setPropertyValue(n, v)
        if f["t"] != "slide":
            try:
                o.setPropertyValue("FillUseSlideBackground", False)
            except Exception:
                pass

    def fill_of(self, o):
        """how something is filled, as the window wants to know it"""
        get = o.getPropertyValue
        try:
            if get("FillUseSlideBackground"):
                return {"t": "slide"}
        except Exception:
            pass
        st = get("FillStyle").value
        if st == "NONE":
            return {"t": "none"}
        if st == "GRADIENT":
            g = get("FillGradient")
            a, b, ang = g.StartColor, g.EndColor, g.Angle % 1800
            kind = g.Style.value
            style = min((("horizontal", 0), ("vertical", 900), ("up", 450), ("down", 1350), ("horizontal", 1800)), key=lambda x: abs(x[1] - ang))[0]
            if g.Angle >= 1800:
                a, b = b, a
            if kind in ("LINEAR", "AXIAL"):
                n = 0 if kind == "LINEAR" else 2
                a, b = (b, a) if (kind == "AXIAL") != (style == "down" and kind == "LINEAR") else (a, b)
            else:
                at = {(0, 0): 0, (100, 0): 1, (0, 100): 2, (100, 100): 3}.get((g.XOffset, g.YOffset))
                style, n, (a, b) = ("title", 0, (b, a)) if at is None else ("corner", at, (b, a))
            return {"t": "gradient", "style": style, "variant": n, "c1": a, "c2": b, "stops": [[a, 0], [b, 1]]}
        if st == "BITMAP":
            name = get("FillBitmapName")
            m = re.fullmatch(r"(.+) ([0-9A-F]{6}) ([0-9A-F]{6})", name)
            t = "picture" if get("FillBitmapMode").value == "STRETCH" else "texture"
            f = {"t": t, "name": name, "bitmap": name, "path": self.shown_as(get("FillBitmap"))}
            return dict(f, pattern_of=[m[1], int(m[2], 16), int(m[3], 16)]) if m else f
        return {"t": "solid", "color": get("FillColor")}

    def shown_as(self, bitmap):
        """a file with the picture, for the window to show"""
        import os
        import tempfile
        try:
            if self.folder is None:
                self.folder = tempfile.mkdtemp(prefix="fill-")
            p = os.path.join(self.folder, "%d.png" % len(os.listdir(self.folder)))
            self.s.new("com.sun.star.graphic.GraphicProvider").storeGraphic(bitmap, props(URL=uno.systemPathToFileUrl(p), MimeType="image/png"))
            return p
        except Exception as e:
            log("picture", type(e).__name__, e)
            return ""

    def closed(self):
        if self.folder:
            import shutil
            shutil.rmtree(self.folder, True)
        super().closed()


# ---- Format AutoShape, Picture, Text Box, Placeholder, Object

class Things(Words):
    """the selected objects themselves; a text that is being typed is left first"""
    need_text = False

    def inside(self, sel, end=None):
        super().inside(sel, end)
        self.edit = None if self.edit is None else self.edit


GEO = ("Transformation",)
TEXTBOX = ("TextVerticalAdjust", "TextHorizontalAdjust", "TextLeftDistance", "TextRightDistance", "TextUpperDistance", "TextLowerDistance", "TextWordWrap", "TextAutoGrowHeight", "TextAutoGrowWidth", "TextWritingMode",
           "WritingMode", "TextRotateAngle")
PICTURE = ("GraphicCrop", "AdjustLuminance", "AdjustContrast", "GraphicColorMode")
DASH = {"solid": None, "sysdot": (1, 100, 0, 0, 100, 0), "rounddot": (1, 100, 0, 0, 300, 1), "dash": (0, 0, 1, 400, 300, 0), "dashdot": (1, 100, 1, 400, 300, 0), "longdash": (0, 0, 1, 800, 300, 0),
        "longdashdot": (1, 100, 1, 800, 300, 0), "longdashdotdot": (2, 100, 1, 800, 300, 0)}
HEADS = {"triangle": "msArrowEnd", "open": "msArrowOpenEnd", "stealth": "msArrowStealthEnd", "diamond": "msArrowDiamondEnd", "oval": "msArrowOvalEnd"}


def dash_name(d, width):
    """which of PowerPoint's eight lines this is"""
    w = max(width, 1)
    rel = d.Style.value.endswith("RELATIVE")
    n = lambda x: x if rel else x * 100 / w
    if d.Dashes and d.Dots:
        long = max(n(d.DashLen), n(d.DotLen)) > 600
        few = min(d.Dashes, d.Dots) if max(d.Dashes, d.Dots) == 1 else 2
        return "longdashdotdot" if few == 2 else "longdashdot" if long else "dashdot"
    k = n(d.DashLen if d.Dashes else d.DotLen)
    return "longdash" if k > 600 else "dash" if k > 220 else "rounddot" if d.Style.value.startswith("ROUND") or n(d.Distance) > 200 else "sysdot"


class Object(Fills, Format):
    kind, title = "PptObject", "Format Object"
    page = None

    def values(self):
        self.mixed = []
        self.at = Things(self.s)
        self.shapes = self.at.shapes
        if self.at.styles and not self.shapes:
            raise ValueError("nothing is selected")
        flat = []

        def walk(ss):
            for s in ss:
                if s.supportsService("com.sun.star.drawing.GroupShape"):
                    walk([s.getByIndex(i) for i in range(s.getCount())])
                else:
                    flat.append(s)
        walk(self.shapes)
        self.flat = flat
        types = {s.getShapeType().rpartition(".")[2] for s in flat}
        if "TableShape" in types:
            raise ValueError("a table")
        self.pics = [s for s in flat if s.getShapeType().endswith("GraphicObjectShape")]
        self.words = [s for s in leaves(flat) if s.getShapeType().rpartition(".")[2] not in ("ConnectorShape", "LineShape", "PolyLineShape", "OpenBezierShape")]
        self.open = [s for s in flat if s.getShapeType().rpartition(".")[2] in ("ConnectorShape", "LineShape", "PolyLineShape", "OpenBezierShape", "OpenFreeHandShape", "MeasureShape")]
        self.filled = [s for s in flat if s not in self.open and self.has(s, "FillStyle")]
        name = self.title = named(flat)
        off = ([] if self.pics else ["Picture"]) + ([] if self.words else ["Text Box"])
        one = self.shapes[0] if len(self.shapes) == 1 else None
        self.size = (one.Size.Width, one.Size.Height) if one else None
        same = lambda ss, n: (lambda v: None if v is MIXED else v)(read(ss, n)) if ss else None
        inch = lambda n: "" if n is None else ("%.2f" % (n / INCH)).rstrip("0").rstrip(".") + '"'
        w = same([s for s in flat if self.has(s, "LineStyle")], "LineWidth")
        text = lambda n: same(self.words, n)
        va, ha = text("TextVerticalAdjust"), text("TextHorizontalAdjust")
        turned = text("RotateAngle") if False else None
        angle = same(self.shapes, "RotateAngle") if all(self.has(s, "RotateAngle") for s in self.shapes) else None
        v = {"semi": self.tick("semi", self.filled, "FillTransparence", lambda x: x > 0), "weight": "" if w is None else self.points(w), "default": False,
             "height": inch(self.size and self.size[1]), "width": inch(self.size and self.size[0]), "rotation": "" if angle is None else "%g\u00b0" % (-angle / 100 % 360),
             "sheight": "100%", "swidth": "100%", "lock": bool(self.pics), "relative": bool(self.pics), "best": False, "resolution": 640,
             "left": inch(one and one.Position.X), "top": inch(one and one.Position.Y), "hfrom": "corner", "vfrom": "corner",
             "cleft": '0"', "cright": '0"', "ctop": '0"', "cbottom": '0"', "mode": "STANDARD", "light": "50%", "contrast": "50%",
             "anchor": self.anchor(va, ha), "mleft": inch(text("TextLeftDistance")), "mright": inch(text("TextRightDistance")), "mtop": inch(text("TextUpperDistance")), "mbottom": inch(text("TextLowerDistance")),
             "wrap": self.tick("wrap", self.words, "TextWordWrap", bool), "grow": self.tick("grow", self.words, "TextAutoGrowHeight", bool), "turned": self.standing(), "connector": ""}
        cons = [s for s in flat if s.getShapeType().endswith("ConnectorShape")]
        if cons and len(cons) == len(flat):
            v["connector"] = {"STANDARD": "elbow", "CURVE": "curved"}.get(getattr(same(cons, "EdgeKind"), "value", None), "straight")
        original = pixels = None
        if self.pics:
            p = self.pics[0]
            g = p.Graphic
            pix, mm = g.SizePixel, g.Size100thMM
            pixels = [pix.Width, pix.Height]
            original = [mm.Width / INCH, mm.Height / INCH] if mm.Width else [pix.Width / 96, pix.Height / 96]
            c = same(self.pics, "GraphicCrop")
            if c is not None:
                v.update(cleft=inch(c.Left), cright=inch(c.Right), ctop=inch(c.Top), cbottom=inch(c.Bottom))
            for k, n in (("light", "AdjustLuminance"), ("contrast", "AdjustContrast")):
                x = same(self.pics, n)
                v[k] = "" if x is None else "%d%%" % round(50 + x / 2)
            m = same(self.pics, "GraphicColorMode")
            v["mode"] = m.value if m is not None else None
            if self.size and original[0] and original[1]:
                v["sheight"], v["swidth"] = "%d%%" % round(self.size[1] / INCH / original[1] * 100), "%d%%" % round(self.size[0] / INCH / original[0] * 100)
        lined = [s for s in flat if self.has(s, "LineStyle")]
        ls, lc, d = same(lined, "LineStyle"), same(lined, "LineColor"), same(lined, "LineDash")
        line = None if ls is None or lc is None else -2 if ls.value == "NONE" else lc
        dash = None if ls is None else "solid" if ls.value != "DASH" or d is None else dash_name(d, w or 0)
        ends = {}
        for k, n in (("begin", "LineStart"), ("end", "LineEnd")):
            ends[k], ends[k + "size"] = self.head(self.open, n, same)
        fills = [self.fill_of(s) for s in self.filled]
        fill = fills[0] if fills and all(f == fills[0] or f["t"] == fills[0]["t"] == "none" for f in fills) else None
        alts = {s.Description for s in self.shapes}
        self.data = {"values": v, "mixed": self.mixed, "scheme": scheme(self.s), "title": name, "off": off, "fill": fill, "line": line, "dash": dash, "open": bool(self.open), "fillable": bool(self.filled),
                     "picture": bool(self.pics), "original": original, "size": [n / INCH for n in self.size] if self.size else None, "pixels": pixels, "page_width": self.ctrl.CurrentPage.Width / INCH,
                     "alt": alts.pop() if len(alts) == 1 else "", "page": self.page or ("Picture" if len(self.pics) == len(flat) else None), **ends}
        return self.data

    @staticmethod
    def has(s, n):
        return s.getPropertySetInfo().hasPropertyByName(n)

    @staticmethod
    def points(w):
        n = round(w / MM * 4) / 4 if abs(w / MM * 4 - round(w / MM * 4)) < .12 else round(w / MM, 2)
        return "%g pt" % n

    def tick(self, key, ss, name, turn):
        if not ss:
            return False
        v = {bool(turn(s.getPropertyValue(name))) for s in ss}
        if len(v) > 1:
            self.mixed.append(key)
        return v.pop() if len(v) == 1 else False

    def standing(self):
        """is the text turned by 90 degrees?  LibreOffice writes it so in its shapes' own geometry, or as a direction of writing"""
        v = {self.is_standing(s) for s in self.words}
        if len(v) > 1:
            self.mixed.append("turned")
        return v == {True}

    @staticmethod
    def is_standing(s):
        try:
            return s.getPropertyValue("WritingMode") in (2, 3, 4, 5) or s.getPropertyValue("TextWritingMode").value == "TB_RL"
        except Exception:
            return False

    @staticmethod
    def anchor(v, h):
        if v is None:
            return None
        return {"CENTER": "middle", "BOTTOM": "bottom"}.get(v.value, "top") + ("c" if h is not None and h.value == "CENTER" else "")

    @staticmethod
    def head(ss, n, same):
        if not ss:
            return "", 4
        name = same(ss, n + "Name")
        if not name:
            return "", 4
        m = re.fullmatch(r"(ms\w+End)\s*(\d)", name)
        if m:
            return next((k for k, x in HEADS.items() if x == m[1]), "triangle"), int(m[2]) - 1
        low = name.lower()
        return ("oval" if "circle" in low else "diamond" if "diamond" in low or "45" in low else "stealth" if "concave" in low else "open" if "line" in low or "open" in low else "triangle"), 4

    # -- the work
    def make(self, v):
        c = set(v["changed"])
        if "fill" in c:
            self.ready = self.prepare(v["fill"])
        a = self.at
        if a.edit:
            a.leave()
        names = FILL + LINE + TEXTBOX + PICTURE + ("EdgeKind", "Description") + GEO
        whole = [s for s in self.shapes if s not in self.flat]
        objs = self.flat + whole
        ctl = self.doc.UndoManager
        before = keep(objs, names)
        for o in objs:                                      # where it is goes back last, and always as a value
            before.append((o, "Transformation", False, o.getPropertyValue("Transformation")))
        std = None
        ctl.lock()                                          # a description would make a line of its own in the Undo list
        self.doc.lockControllers()
        try:
            self.work(v, c)
            if v["default"]:
                std = self.doc.StyleFamilies.getByName("graphics").getByName("standard")
                first = keep([std], FILL + LINE)
                one = next((s for s in self.flat if s in self.filled), self.flat[0])
                for n in ("FillStyle", "FillColor", "FillGradient", "FillBitmapName", "FillTransparence", "LineStyle", "LineColor", "LineWidth", "LineDash"):
                    try:
                        std.setPropertyValue(n, one.getPropertyValue(n))
                    except Exception as e:
                        log("default", n, type(e).__name__)
                before += first
        finally:
            self.doc.unlockControllers()
            ctl.unlock()
        after = keep(objs, names) + [(o, "Transformation", False, o.getPropertyValue("Transformation")) for o in objs] + (keep([std], FILL + LINE) if std else [])
        ctl.addUndoAction(Step(self.title, lambda: put_back(before), lambda: put_back(after)))
        a.enter()

    def work(self, v, c):
        for s in self.filled:
            if "fill" in c:
                self.pour(s, v["fill"], self.ready)
            if "semi" in c and v["semi"] is not None:
                s.FillTransparence = 50 if v["semi"] else 0
        for s in self.flat:
            if self.has(s, "LineStyle"):
                self.line(s, v, c)
        if "connector" in c:
            for s in self.flat:
                s.EdgeKind = enum("drawing.ConnectorType", {"elbow": "STANDARD", "curved": "CURVE"}.get(v["connector"], "LINE"))
        self.place(v, c)
        for s in self.pics:
            if {"cleft", "cright", "ctop", "cbottom"} & c:
                old, n = s.GraphicCrop, lambda k, o: round(v[k] * INCH) if k in c else o
                new = struct("text.GraphicCrop", Left=n("cleft", old.Left), Right=n("cright", old.Right), Top=n("ctop", old.Top), Bottom=n("cbottom", old.Bottom))
                g = s.Graphic
                full, z = g.Size100thMM, s.Size
                if not full.Width:
                    full = struct("awt.Size", Width=round(g.SizePixel.Width * INCH / 96), Height=round(g.SizePixel.Height * INCH / 96))
                kx, ky = z.Width / max(1, full.Width - old.Left - old.Right), z.Height / max(1, full.Height - old.Top - old.Bottom)
                p = s.Position
                s.GraphicCrop = new
                if not {"width", "height"} & c:             # the rest of the picture stays as large as it was
                    s.Size = struct("awt.Size", Width=max(1, round((full.Width - new.Left - new.Right) * kx)), Height=max(1, round((full.Height - new.Top - new.Bottom) * ky)))
                    s.Position = struct("awt.Point", X=round(p.X + (new.Left - old.Left) * kx), Y=round(p.Y + (new.Top - old.Top) * ky))
            if "light" in c:
                s.AdjustLuminance = round(v["light"] * 2 - 100)
            if "contrast" in c:
                s.AdjustContrast = round(v["contrast"] * 2 - 100)
            if "mode" in c:
                s.GraphicColorMode = enum("drawing.ColorMode", v["mode"])
        for s in self.words:
            if "anchor" in c and v["anchor"]:
                a = v["anchor"]
                s.TextVerticalAdjust = enum("drawing.TextVerticalAdjust", {"t": "TOP", "m": "CENTER", "b": "BOTTOM"}[a[0]])
                s.TextHorizontalAdjust = enum("drawing.TextHorizontalAdjust", "CENTER" if a.endswith("c") else "BLOCK")
            for k, n in (("mleft", "TextLeftDistance"), ("mright", "TextRightDistance"), ("mtop", "TextUpperDistance"), ("mbottom", "TextLowerDistance")):
                if k in c:
                    s.setPropertyValue(n, round(v[k] * INCH))
            if "wrap" in c and v["wrap"] is not None:
                s.TextWordWrap = v["wrap"]
                if s.getShapeType().endswith(".TextShape"):
                    s.TextAutoGrowWidth = not v["wrap"]
            if "grow" in c and v["grow"] is not None:
                s.TextAutoGrowHeight = v["grow"]
            if "turned" in c and v["turned"] is not None:
                if s.getShapeType().endswith(".CustomShape"):
                    s.setPropertyValue("WritingMode", 5 if v["turned"] else 0)
                if not s.getShapeType().endswith(".CustomShape") or not v["turned"]:       # a text box takes no notice of WritingMode
                    s.setPropertyValue("TextWritingMode", enum("text.WritingMode", "TB_RL" if v["turned"] else "LR_TB"))
        if "alt" in c:
            for s in self.shapes:
                s.Description = v["alt"]

    def line(self, s, v, c):
        if "line" in c:
            if v["line"] == -2:
                s.LineStyle = enum("drawing.LineStyle", "NONE")
            else:
                if s.LineStyle.value == "NONE":
                    s.LineStyle = enum("drawing.LineStyle", "SOLID")
                if v["line"] == -1:
                    s.setPropertyToDefault("LineColor")
                else:
                    s.LineColor = v["line"]
        if "weight" in c:
            s.LineWidth = round(v["weight"] * MM)
        if "dashed" in c:
            d = DASH[v["dashed"]]
            if d is None:
                s.LineStyle = enum("drawing.LineStyle", "SOLID")
            else:
                s.LineDash = struct("drawing.LineDash", Style=enum("drawing.DashStyle", "ROUNDRELATIVE" if d[5] else "RECTRELATIVE"), Dots=d[0], DotLen=d[1], Dashes=d[2], DashLen=d[3], Distance=d[4])
                s.LineStyle = enum("drawing.LineStyle", "DASH")
        if s in self.open:
            for k, n in (("begin", "LineStart"), ("end", "LineEnd")):
                if {k, k + "size"} & c or v[k] and "weight" in c:
                    if not v[k]:
                        s.setPropertyValue(n + "Name", "")
                        continue
                    size = v[k + "size"] if v[k + "size"] is not None else 4
                    s.setPropertyValue(n + "Name", self.marker(v[k], size))
                    s.setPropertyValue(n + "Width", round(max(s.LineWidth, 70) * (2, 3, 5)[size // 3]))
                    s.setPropertyValue(n + "Center", v[k] in ("diamond", "oval"))

    def marker(self, kind, size):
        """an arrow head, by the name under which LibreOffice knows those of PowerPoint files: 1 to 9 = width, then length"""
        name = "%s %d" % (HEADS[kind], size + 1)
        t = self.doc.createInstance("com.sun.star.drawing.MarkerTable")
        if not t.hasByName(name):
            w, l = (200, 300, 500)[size // 3], (200, 300, 500)[size % 3]
            import math
            pts = {"triangle": ((.5, 0), (1, 1), (0, 1)), "stealth": ((.5, 0), (1, 1), (.5, .6), (0, 1)), "diamond": ((.5, 0), (1, .5), (.5, 1), (0, .5)),
                   "open": ((.5, 0), (1, .91), (.85, 1), (.5, .36), (.15, 1), (0, .91)), "oval": tuple((.5 + .5 * math.sin(i * math.pi / 16), .5 - .5 * math.cos(i * math.pi / 16)) for i in range(32))}[kind]
            pts += pts[:1]
            co = struct("drawing.PolyPolygonBezierCoords")
            co.Coordinates = (tuple(struct("awt.Point", X=round(x * w), Y=round(y * l)) for x, y in pts),)
            co.Flags = (tuple(enum("drawing.PolygonFlags", "NORMAL") for _ in pts),)
            t.insertByName(name, co)
        return name

    def place(self, v, c):
        page = self.ctrl.CurrentPage
        for s in self.shapes:
            if "rotation" in c and self.has(s, "RotateAngle"):
                s.RotateAngle = round(-v["rotation"] % 360 * 100)
            if {"width", "height"} & c:
                turned = self.has(s, "RotateAngle") and s.RotateAngle
                p, z = s.Position, s.Size
                if turned:
                    s.RotateAngle = 0
                    p, z = s.Position, s.Size
                s.Size = struct("awt.Size", Width=round(v["width"] * INCH) if "width" in c else z.Width, Height=round(v["height"] * INCH) if "height" in c else z.Height)
                s.Position = p
                if turned:
                    s.RotateAngle = turned
            if {"left", "top"} & c:
                p = s.Position
                x = round(v["left"] * INCH) if "left" in c and v["left"] is not None else p.X
                y = round(v["top"] * INCH) if "top" in c and v["top"] is not None else p.Y
                if v["hfrom"] == "center" and "left" in c:
                    x += page.Width // 2
                if v["vfrom"] == "center" and "top" in c:
                    y += page.Height // 2
                s.Position = struct("awt.Point", X=x, Y=y)


class ObjectLines(Object):
    """Format > Colors and Lines: that page, for a picture too"""
    page = "Colors and Lines"


class ObjectText(Object):
    page = "Text Box"


# ---- Format Table

BORDERS = {"top": "TopBorder", "bottom": "BottomBorder", "left": "LeftBorder", "right": "RightBorder"}
STYLES = {"solid": 0, "sysdot": 1, "dash": 2, "dashdot": 16, "longdashdotdot": 17}
CELL = FILL + ("TopBorder", "BottomBorder", "LeftBorder", "RightBorder", "TextVerticalAdjust", "TextLeftDistance", "TextRightDistance", "TextUpperDistance", "TextLowerDistance", "RotateAngle")


class Table(Fills, Format):
    """the whole table: LibreOffice does not tell which of its cells are marked"""
    kind, title = "PptTable", "Format Table"

    def values(self):
        self.mixed = []
        self.at = Things(self.s)
        self.shapes = self.at.shapes
        if len(self.shapes) != 1 or not self.shapes[0].getShapeType().endswith(".TableShape"):
            raise ValueError("no table")
        m = self.m = self.shapes[0].Model
        self.rows, self.cols = m.RowCount, m.ColumnCount
        self.cells = [(r, c, m.getCellByPosition(c, r)) for r in range(self.rows) for c in range(self.cols)]
        cs = [x for _r, _c, x in self.cells]
        same = lambda n: (lambda v: None if v is MIXED else v)(read(cs, n))
        inch = lambda n: "" if n is None else ("%.2f" % (n / INCH)).rstrip("0").rstrip(".") + '"'
        fills = [self.fill_of(x) for x in cs]
        fill = fills[0] if all(f == fills[0] for f in fills) else None
        semi = {x.FillTransparence > 0 for x in cs}
        if len(semi) > 1:
            self.mixed.append("semi")
        va = same("TextVerticalAdjust")
        turned = None
        try:
            turned = {x.RotateAngle for x in cs} <= {9000, 27000}
        except Exception:
            pass
        v = {"filled": fill is None or fill["t"] != "none", "semi": semi == {True}, "anchor": None if va is None else {"CENTER": "middle", "BOTTOM": "bottom"}.get(va.value, "top"), "mleft": inch(same("TextLeftDistance")),
             "mright": inch(same("TextRightDistance")), "mtop": inch(same("TextUpperDistance")), "mbottom": inch(same("TextLowerDistance")), "turned": turned}
        sides = {}
        for k in ("top", "bottom", "left", "right", "inner_h", "inner_v"):
            sides[k] = self.side(k)
        one = next((x for x in sides.values() if x), None)
        weight = one[1] if one and one[1] in (.25, .5, .75, 1, 1.5, 2.25, 3, 4.5, 6) else 1
        return {"values": v, "mixed": self.mixed, "scheme": scheme(self.s), "fill": fill, "line": one[0] if one else 0, "weight": weight, "sides": sides}

    def on_side(self, k):
        """(cell, property) of every piece of a side of the table, from both sides of the line"""
        R, C = self.rows - 1, self.cols - 1
        for r, c, x in self.cells:
            if k == "top" and r == 0 or k == "inner_h" and r > 0:
                yield x, "TopBorder"
            if k == "bottom" and r == R or k == "inner_h" and r < R:
                yield x, "BottomBorder"
            if k == "left" and c == 0 or k == "inner_v" and c > 0:
                yield x, "LeftBorder"
            if k == "right" and c == C or k == "inner_v" and c < C:
                yield x, "RightBorder"

    def side(self, k):
        for x, n in self.on_side(k):
            b = x.getPropertyValue(n)
            if b is not None and b.LineWidth:
                return [b.Color & 0xFFFFFF, round(b.LineWidth / MM * 4) / 4 or .25, next((s for s, i in STYLES.items() if i == b.LineStyle), "solid")]
        return None

    def make(self, v):
        c = set(v["changed"])
        ready = self.prepare(v["fill"]) if "fill" in c else None
        cs = [x for _r, _c, x in self.cells]
        if self.at.edit:
            self.at.leave()
        before = keep(cs, CELL)
        for k, b in v["sides"].items():
            n = struct("table.BorderLine2")
            if b:
                n.Color, n.LineStyle = b[0], STYLES[b[2]]
                n.LineWidth = n.OuterLineWidth = max(9, round(b[1] * MM))
            for x, name in self.on_side(k):
                x.setPropertyValue(name, n)
        for x in cs:
            if ready is not None:
                self.pour(x, v["fill"], ready)
            if "semi" in c and v["semi"] is not None:
                x.FillTransparence = 50 if v["semi"] else 0
            if "anchor" in c and v["anchor"]:
                x.TextVerticalAdjust = enum("drawing.TextVerticalAdjust", {"t": "TOP", "m": "CENTER", "b": "BOTTOM"}[v["anchor"][0]])
            for k, n in (("mleft", "TextLeftDistance"), ("mright", "TextRightDistance"), ("mtop", "TextUpperDistance"), ("mbottom", "TextLowerDistance")):
                if k in c:
                    x.setPropertyValue(n, round(v[k] * INCH))
            if "turned" in c and v["turned"] is not None:
                x.RotateAngle = 27000 if v["turned"] else 0
        after = keep(cs, CELL)
        self.doc.UndoManager.addUndoAction(Step(self.title, lambda: put_back(before), lambda: put_back(after)))
        self.at.enter()


# ---- Background, Color Scheme

def pages(doc):
    return [doc.DrawPages.getByIndex(i) for i in range(doc.DrawPages.Count)]


def masters(doc):
    return [doc.MasterPages.getByIndex(i) for i in range(doc.MasterPages.Count)]


def in_master(ctrl):
    p = ctrl.CurrentPage
    return not hasattr(p, "MasterPage") or bool(getattr(ctrl, "IsMasterPageMode", False))


class Slide(Fills, Format):
    """boxes for the slide or for all of them"""
    def values(self):
        self.edit = None
        self.page = self.ctrl.CurrentPage
        self.master = in_master(self.ctrl)
        self.m = self.page if self.master else self.page.MasterPage
        self.style = self.doc.StyleFamilies.getByName(self.m.Name).getByName("background")
        return self.look()

    def back(self):
        if self.seen:
            self.seen = False
            self.doc.UndoManager.undo()
            self.doc.UndoManager.clearRedo()

    def own(self, page):
        """a slide's own background as [(property, value)], or None when it follows the master"""
        b = page.Background
        if b is None:
            return None
        return [(n, b.getPropertyValue(n)) for n in FILL if b.getPropertySetInfo().hasPropertyByName(n) and b.getPropertyState(n).value != "DEFAULT_VALUE"]

    def give(self, page, what):
        if what is None:
            page.Background = None
            return
        b = self.doc.createInstance("com.sun.star.drawing.Background")
        for n, v in what:
            if v is not None:
                try:
                    b.setPropertyValue(n, v)
                except Exception as e:
                    log("background", n, type(e).__name__)
        page.Background = b


class Background(Slide):
    kind, title = "PptBackground", "Background"

    def look(self):
        b = self.page.Background if not self.master else None
        omit = False if self.master else not self.page.IsBackgroundObjectsVisible
        return {"values": {"omit": omit}, "fill": self.fill_of(b) if b is not None else self.fill_of(self.style) if self.master else {"t": "auto"}, "auto": self.fill_of(self.style), "scheme": scheme(self.s), "master": self.master,
                "slidefill": True}

    def make(self, v):
        c = set(v["changed"])
        every = v.get("all") or self.master
        ps = pages(self.doc) if every else [self.page]
        styles = [self.doc.StyleFamilies.getByName(m.Name).getByName("background") for m in (masters(self.doc) if v.get("all") else [self.m])] if every else []
        ready = self.prepare(v["fill"]) if v["fill"] else {}

        def now():
            return [(p, self.own(p), p.IsBackgroundObjectsVisible) for p in ps], keep(styles, FILL)

        def put(state):
            for p, b, seen in state[0]:
                self.give(p, b)
                p.IsBackgroundObjectsVisible = seen
            put_back(state[1])
        before = now()
        if v["fill"] and ("fill" in c or v.get("all")):
            if every:
                if v["fill"]["t"] != "auto":
                    for st in styles:
                        self.pour(st, v["fill"], ready)
                for p in ps:
                    if v.get("all"):
                        p.Background = None
            elif v["fill"]["t"] == "auto":
                self.page.Background = None
            else:
                self.give(self.page, list(ready.items()))
        if not self.master and ("omit" in c or v.get("all")):
            for p in ps:
                p.IsBackgroundObjectsVisible = not v["omit"]
        after = now()
        self.doc.UndoManager.addUndoAction(Step(self.title, lambda: put(before), lambda: put(after)))


SCHEMES = "~/.config/paneless/ppt-schemes.json"
COLORS = ("FillColor", "LineColor", "CharColor", "ShadowColor")
DEFAULTS = [[int(c, 16) for c in x.split()] for x in (
    "FFFFFF 000000 808080 000000 00CC99 3333CC CCCCFF B2B2B2", "0000FF FFFFFF 000000 FFFF00 FF9900 00FFFF FF0000 969696", "FFFFCC 000000 808000 666633 339933 800000 0033CC FFCC66",
    "FFFFFF 000000 333333 000000 DDDDDD 808080 4D4D4D EAEAEA", "FFFFFF 000000 808080 000000 FFCC66 0000FF CC00CC C0C0C0", "FFFFFF 000000 808080 000000 C0C0C0 0066FF FF0000 009900",
    "FFFFFF 000000 808080 000000 3399FF 99FFCC CC00CC B2B2B2")]


class Scheme(Slide):
    kind, title = "PptScheme", "Color Scheme"

    def look(self):
        import json
        import os
        try:
            with open(os.path.expanduser(SCHEMES)) as f:
                lists = [[int(c) & 0xFFFFFF for c in x] for x in json.load(f) if len(x) == 8]
        except (OSError, ValueError, TypeError):
            lists = None
        self.now = scheme(self.s)
        return {"values": {}, "schemes": lists or DEFAULTS, "scheme": self.now, "master": self.master}

    def answer(self, m):
        if "schemes" in m:
            import json
            import os
            p = os.path.expanduser(SCHEMES)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p + ".new", "w") as f:
                json.dump(m["schemes"], f)
            os.replace(p + ".new", p)
        else:
            super().answer(m)

    def done(self, v):
        if (v["changed"] or v.get("all")) and not self.doc.isReadonly():
            self.make(v)

    def make(self, v):
        c, old = v["scheme"], self.now
        every = v.get("all") or self.master
        ps, ms = (pages(self.doc), masters(self.doc)) if every else ([self.page], [])
        turn = {a: b for a, b in reversed(list(zip(old, c)))}
        styles = []
        if every:
            std = self.doc.StyleFamilies.getByName("graphics").getByName("standard")
            styles.append((std, {"FillColor": c[4], "LineColor": c[1], "ShadowColor": c[2], "CharColor": c[1]}))
            for m in ms:
                fam = self.doc.StyleFamilies.getByName(m.Name)
                styles.append((fam.getByName("background"), {"FillStyle": enum("drawing.FillStyle", "SOLID"), "FillColor": c[0]}))
                styles.append((fam.getByName("title"), {"CharColor": c[3]}))
                for n in ["subtitle"] + ["outline%d" % i for i in range(1, 10)]:
                    styles.append((fam.getByName(n), {"CharColor": c[1]}))
        names = COLORS + ("FillStyle", "FillGradient")
        before = keep([s for s, _v in styles], names)
        slides = [(p, self.own(p)) for p in ps]
        themes = [(m, m.ThemeUnoRepresentation) for m in ms]
        pieces, new = [], []                                # (shape, from, to, property, value): colours inside the texts
        shapes = [x for p in ps + ms for x in self.all_shapes(p)]
        for x in shapes:
            kind = x.getShapeType().rpartition(".")[2]
            hard = {} if every else {"CharColor": c[3] if kind == "TitleTextShape" else c[1]}
            if not every and not kind.startswith(("Title", "Outliner", "Subtitle")):
                hard.update(FillColor=c[4], LineColor=c[1])
            for n in COLORS:
                try:
                    direct = x.getPropertyState(n).value == "DIRECT_VALUE"
                    val = x.getPropertyValue(n)
                except Exception:
                    continue
                if direct and val in turn:
                    new.append((x, n, turn[val]))
                elif not direct and n in hard:
                    new.append((x, n, hard[n]))
            if hasattr(x, "createEnumeration"):
                for a, b, q in spans(x):
                    if q.getPropertyState("CharColor").value == "DIRECT_VALUE" and q.CharColor in turn:
                        pieces.append((x, a, b, q.CharColor, turn[q.CharColor]))
        was = keep([x for x, _n, _v in new], COLORS)
        backs = {id(p): dict(b) if b else None for p, b in slides}

        def do():
            for st, vals in styles:
                for n, val in vals.items():
                    st.setPropertyValue(n, val)
            for x, n, val in new:
                x.setPropertyValue(n, val)
            for x, a, b, _old, val in pieces:
                span(x, a, b).CharColor = val
            for p, b in slides:
                if not every:
                    self.give(p, [("FillStyle", enum("drawing.FillStyle", "SOLID")), ("FillColor", c[0])])
                elif b and dict(b).get("FillColor") in turn:
                    self.give(p, [(n, turn[val] if n == "FillColor" else val) for n, val in b])
            for m, t in themes:
                self.theme(m, t, c)

        def undo():
            for x, a, b, val, _new in pieces:
                span(x, a, b).CharColor = val
            put_back(was)
            put_back(before)
            for p, b in slides:
                self.give(p, b)
            for m, t in themes:
                try:
                    m.ThemeUnoRepresentation = t
                except Exception as e:
                    log("theme", type(e).__name__, e)
        do()
        self.doc.UndoManager.addUndoAction(Step(self.title, undo, do))

    @staticmethod
    def all_shapes(page):
        def walk(o):
            for i in range(o.getCount()):
                s = o.getByIndex(i)
                if s.supportsService("com.sun.star.drawing.GroupShape"):
                    yield from walk(s)
                elif s.getShapeType().rpartition(".")[2] not in ("TableShape", "GraphicObjectShape", "OLE2Shape", "ChartShape", "MediaShape"):
                    yield s
        yield from walk(page)

    def theme(self, m, t, c):
        """the colours of the design's theme: LibreOffice's own lists of colours show them"""
        try:
            d = {p.Name: p.Value for p in t or ()}
            d["ColorScheme"] = uno.Any("[]long", (c[1], c[0], c[3], c[2], c[4], c[5], c[6], c[7], c[4], c[5], c[6], c[7]))
            d["ColorSchemeName"] = "Color Scheme"
            d.setdefault("Name", "Color Scheme")
            uno.invoke(m, "setPropertyValue", ("ThemeUnoRepresentation", uno.Any("[]com.sun.star.beans.PropertyValue", props(**d))))
        except Exception as e:
            log("theme", type(e).__name__, e)


def spans(t):
    """(from, to, piece) of a shape's text"""
    at = 0
    for p in each(t):
        for q in each(p):
            n = 1 if q.TextPortionType == "TextField" else len(q.getString())
            if n:
                yield at, at + n, q
            at += n
        at += 1


def span(t, a, b):
    c = t.createTextCursor()
    c.gotoStart(False)
    go(c, a)
    go(c, b - a, True)
    return c


# ---- Replace Font

class ReplaceFont(Ppt):
    kind, title = "PptReplaceFont", "Replace Fonts"

    def styles(self):
        """the styles in which a font is named, not those that take it from another one"""
        fams = self.doc.StyleFamilies
        for name in ["graphics"] + [m.Name for m in masters(self.doc)]:
            fam = fams.getByName(name)
            for i in range(fam.getCount()):
                st = fam.getByIndex(i)
                if name != "graphics" or st.isInUse() or st.getName() == "standard":
                    yield st

    def texts(self):
        for p in pages(self.doc) + masters(self.doc):
            for page in (p, p.getNotesPage() if hasattr(p, "getNotesPage") else None):
                if page is not None:
                    yield from leaves([page.getByIndex(i) for i in range(page.getCount())])

    def fonts(self):
        used = {st.CharFontName for st in self.styles()}
        for t in self.texts():
            used |= {q.CharFontName for _a, _b, q in spans(t)}
        return sorted((f for f in used if f), key=str.lower)

    def begin_text(self):
        """out of a text that is being typed"""
        try:
            sel = self.ctrl.getSelection()
            if sel is not None:
                Things(self.s)
        except Exception:
            pass

    def values(self):
        self.begin_text()
        used, now = self.fonts(), None
        sel = self.ctrl.getSelection()
        try:
            now = sel.getByIndex(0).CharFontName
        except Exception:
            pass
        return {"values": {}, "used": used, "now": now if now in used else used[0], "fonts": fonts_of(self.s)}

    def answer(self, m):
        if "replace" in m:
            a, b = m["replace"]
            if a and b and a != b and not self.doc.isReadonly():
                self.replace(a, b)
            used = self.fonts()
            self.tell({"used": used, "now": b if b in used else used[0]})
        else:
            super().answer(m)

    def replace(self, a, b):
        sts = [st for st in self.styles() if st.CharFontName == a and st.getPropertyState("CharFontName").value == "DIRECT_VALUE"]
        whole = [t for t in self.texts() if t.getPropertyState("CharFontName").value == "DIRECT_VALUE" and t.CharFontName == a]
        bits = [(t, x, y) for t in self.texts() for x, y, q in spans(t) if q.CharFontName == a and q.getPropertyState("CharFontName").value == "DIRECT_VALUE"]
        before = keep(sts + whole, ("CharFontName", "CharFontStyleName"))

        def do(name=b):
            for o in sts + whole:
                o.CharFontName = name
            for t, x, y in bits:
                span(t, x, y).CharFontName = name

        def undo():
            put_back(before)
            for t, x, y in bits:
                span(t, x, y).CharFontName = a
        do()
        self.doc.UndoManager.addUndoAction(Step(self.title, undo, do))


# ---- Slide Layout

class Layout(Ppt):
    kind, title = "PptLayout", "Slide Layout"
    AS = {"tm": 10, "mt": 13}

    def values(self):
        p = self.ctrl.CurrentPage
        if in_master(self.ctrl):
            raise ValueError("the master has no layout")
        Things(self.s)
        self.page = p
        return {"values": {}, "now": p.Layout}

    def done(self, v):
        if self.doc.isReadonly():
            return
        n = self.AS.get(v["layout"], v["layout"])
        um = self.doc.UndoManager
        if n != self.page.Layout:
            self.s.run(".uno:AssignLayout?WhatLayout:long=%d" % n)
            return
        um.enterUndoContext(self.title)                     # Reapply: the places and the look of the master again
        try:
            self.s.run(".uno:AssignLayout?WhatLayout:long=%d" % n)
            for i in range(self.page.getCount()):
                s = self.page.getByIndex(i)
                if s.getShapeType().startswith("com.sun.star.presentation.") and hasattr(s, "createTextCursor") and not s.IsEmptyPresentationObject:
                    self.ctrl.select(s)
                    self.s.run(".uno:SetDefault")
            self.ctrl.select(None)
        finally:
            um.leaveUndoContext()


# ---- Symbol

class Symbol(Ppt):
    """stays open: every Insert puts one sign into the text"""
    kind, title = "PptSymbol", "Symbol"

    def values(self):
        self.at = Words(self.s)
        if not self.at.shapes:
            raise ValueError("no text")
        a = self.at
        if a.edit is None:                                  # a whole object: behind its text
            n = len(a.texts[0].getString())
            a.edit = (n, n)
            a.enter()
        now = read(a.cursors(), "CharFontName")
        return {"values": {}, "fonts": fonts_of(self.s), "now": "Times New Roman" if now is MIXED else now}

    def answer(self, m):
        if "insert" in m:
            args = {"Symbols": m["insert"]}
            if m["font"]:
                args["FontName"] = m["font"]
            else:
                args["FontName"] = ""
            self.s.run(".uno:InsertSymbol", **args)
        else:
            super().answer(m)


# ---- Apply Design Template

STYLE_KEEP = ("IsPhysical", "FollowStyle", "DisplayName", "IsAutoUpdate", "Category")
DESIGNS = "/usr/lib/libreoffice/share/template/common/presnt"


def design(ctx, frame):
    """the Open window with the design templates; the chosen one gives its looks to the master of the presentation"""
    from paneless_options import Settings
    from com.sun.star.ui.dialogs.ExecutableDialogResults import OK
    s = Settings(ctx, frame, "powerpoint")
    import os
    if s.doc.isReadonly():
        return
    fp = s.new("com.sun.star.ui.dialogs.FilePicker")
    fp.setTitle("Apply Design Template")
    fp.appendFilter("Design Templates (*.pot;*.ppt;*.pps;*.otp;*.odp)", "*.pot;*.ppt;*.pps;*.potx;*.pptx;*.otp;*.odp")
    fp.appendFilter("All Files (*.*)", "*.*")
    if os.path.isdir(DESIGNS):
        fp.setDisplayDirectory(uno.systemPathToFileUrl(DESIGNS))
    if fp.execute() == OK:
        files = fp.getSelectedFiles() if hasattr(fp, "getSelectedFiles") else fp.getFiles()
        if files:
            Design(s, files[0]).apply()


LOOKS = ("CustomShapeEngine", "CustomShapeGeometry", "PolyPolygonBezier", "Graphic", "GraphicCrop", "GraphicColorMode", "AdjustLuminance", "AdjustContrast", "Transparency", "CornerRadius", "CircleKind", "CircleStartAngle", "CircleEndAngle",
         "FillStyle", "FillColor", "FillTransparence", "FillGradient", "FillTransparenceGradient", "FillBitmap", "FillBitmapMode", "FillBitmapSizeX", "FillBitmapSizeY", "FillHatch", "FillBackground",
         "LineStyle", "LineColor", "LineTransparence", "LineWidth", "LineDash", "LineJoint", "LineCap", "Shadow", "ShadowColor", "ShadowTransparence", "ShadowXDistance", "ShadowYDistance", "ShadowBlur",
         "TextVerticalAdjust", "TextHorizontalAdjust", "TextLeftDistance", "TextRightDistance", "TextUpperDistance", "TextLowerDistance", "TextWordWrap", "TextAutoGrowHeight", "CharFontName", "CharHeight", "CharColor", "CharWeight",
         "RotateAngle", "ShearAngle")


class Design:
    title = "Apply Design Template"

    def __init__(self, s, url):
        self.s, self.doc, self.ctrl, self.url = s, s.doc, s.ctrl, url

    def apply(self):
        desk = self.s.new("com.sun.star.frame.Desktop")
        other = desk.loadComponentFromURL(self.url, "_blank", 0, props(Hidden=True, ReadOnly=True))
        if other is None:
            return
        try:
            if not other.supportsService("com.sun.star.presentation.PresentationDocument"):
                return
            src = other.DrawPages.getByIndex(0).MasterPage if other.DrawPages.Count else other.MasterPages.getByIndex(0)
            page = self.ctrl.CurrentPage
            m = page if in_master(self.ctrl) else page.MasterPage
            self.bring(other, src, m)
        finally:
            other.close(True)

    def bring(self, other, src, m):
        doc = self.doc
        mine, theirs = doc.StyleFamilies.getByName(m.Name), other.StyleFamilies.getByName(src.Name)
        kx, ky = m.Width / src.Width, m.Height / src.Height
        styles = [mine.getByName(n) for n in mine.getElementNames()]
        names = sorted({p.Name for st in styles for p in st.getPropertySetInfo().getProperties() if not p.Attributes & 16 and p.Name not in STYLE_KEEP})
        before = keep(styles, names)
        frames = {self.kind(x): x for x in self.shapes(m) if self.holder(x)}
        follow = []                                         # what stands on a slide where the master had it goes along
        for p in pages(doc):
            if p.MasterPage.Name == m.Name:
                for x in self.shapes(p):
                    f = frames.get(self.kind(x))
                    if f is not None and self.at(f) == self.at(x):
                        follow.append((x, self.kind(x)))
        where = [(x, self.at(x)) for x in list(frames.values()) + [x for x, _k in follow]]
        old = [x for x in self.shapes(m) if not self.holder(x)]
        name = m.Name
        for n in mine.getElementNames():
            if theirs.hasByName(n):
                self.copy(theirs.getByName(n), mine.getByName(n), names)
        plans = []
        for x in self.shapes(src):
            if self.holder(x):
                f = frames.get(self.kind(x))
                if f is not None:
                    self.put(f, self.scaled(x, kx, ky))
            else:
                plans.append(self.plan(x, kx, ky))
        added = []

        def draw():
            for i, p in enumerate(plans):
                y = self.build(p, m)
                if y is not None:
                    y.ZOrder = len(added)
                    added.append(y)
        for x, k in follow:
            self.put(x, self.at(frames[k]))
        after = keep(styles, names)
        then = [(x, self.at(x)) for x, _w in where]
        from urllib.parse import unquote
        title = unquote(self.url).rpartition("/")[2].rpartition(".")[0].replace("_", " ")
        taken = {x.Name for x in masters(doc)} - {name}
        new = title if title not in taken else name
        m.Name = new

        def state(values, places, called):
            m.Name = called
            put_back(values)
            for x, w in places:
                self.put(x, w)

        def undo():
            while added:
                m.remove(added.pop())
            state(before, where, name)

        def redo():
            state(after, then, new)
            draw()
        um = doc.UndoManager
        um.enterUndoContext(self.title)
        try:
            for x in old:                                       # LibreOffice itself remembers what is taken away
                m.remove(x)
            um.addUndoAction(Step(self.title, undo, redo))
        finally:
            um.leaveUndoContext()
        um.lock()
        try:
            draw()
        finally:
            um.unlock()

    shapes = staticmethod(lambda p: [p.getByIndex(i) for i in range(p.getCount())])
    kind = staticmethod(lambda x: x.getShapeType().rpartition(".")[2])
    holder = staticmethod(lambda x: x.getShapeType().startswith("com.sun.star.presentation."))
    at = staticmethod(lambda x: (x.Position.X, x.Position.Y, x.Size.Width, x.Size.Height))

    @staticmethod
    def scaled(x, kx, ky):
        p, z = x.Position, x.Size
        return round(p.X * kx), round(p.Y * ky), round(z.Width * kx), round(z.Height * ky)

    @staticmethod
    def put(x, w):
        x.Size = struct("awt.Size", Width=w[2], Height=w[3])
        x.Position = struct("awt.Point", X=w[0], Y=w[1])

    @staticmethod
    def copy(a, b, names):
        for n in names:
            try:
                if a.getPropertyState(n).value == "DIRECT_VALUE":
                    v = a.getPropertyValue(n)
                    if n.endswith("Name") and n.startswith(("Fill", "Line")):
                        continue                            # a name from the other file's table: the value itself comes too
                    b.setPropertyValue(n, v)
                elif b.getPropertyState(n).value == "DIRECT_VALUE":
                    b.setPropertyToDefault(n)
            except Exception:
                pass

    def plan(self, x, kx, ky):
        """all that is needed to draw an object of the other file again"""
        look = {}
        for n in LOOKS:                                         # only what makes the look: some of the others end Office
            try:
                look[n] = x.getPropertyValue(n)
            except Exception:
                pass
        inner = [self.plan(c, kx, ky) for c in self.shapes(x)] if x.supportsService("com.sun.star.drawing.GroupShape") else None
        return x.getShapeType(), self.scaled(x, kx, ky), look, x.getString() if hasattr(x, "getString") else "", inner

    def build(self, plan, into):
        kind, where, look, text, inner = plan
        try:
            y = self.doc.createInstance(kind)
            into.add(y)
            if inner is not None:
                for p in inner:
                    self.build(p, y)
                return y
            self.put(y, where)
            for n, v in look.items():
                try:
                    if v is not None:
                        y.setPropertyValue(n, v)
                except Exception:
                    pass
            if text:
                y.setString(text)
            self.put(y, where)
            return y
        except Exception as e:
            log("design", kind, type(e).__name__, e)
            return None


def ours(frame):
    """is this a window of PowerPoint with a presentation?"""
    c = frame.getController() if frame else None
    m = c.getModel() if c else None
    return m is not None and m.supportsService("com.sun.star.presentation.PresentationDocument")


def take(ctx, frame, url, real):
    """the dispatch for a command in one of PowerPoint's windows, or real"""
    what = TAKEN.get(url.Complete)
    if what is None or real is None or not ours(frame):
        return real
    t = (TakenDesign if what is Design else TakenObject if what in (Object, ObjectLines) else Taken)(ctx, frame, what, real)
    t.app = "powerpoint"
    return t


class TakenDesign(Taken):
    def dispatch(self, _url, _args):
        first_thread(self.ctx, lambda: design(self.ctx, self.frame))


class TakenObject(Taken):
    def open(self, url, args):
        if table_chosen(self.frame):
            self.what = Table
        super().open(url, args)


def table_chosen(frame):
    sel = frame.getController().getSelection()
    return sel is not None and hasattr(sel, "getCount") and sel.getCount() == 1 and sel.getByIndex(0).getShapeType().endswith(".TableShape")


def menu(ctx, frame, name):
    """paneless.office:PptFormat?NAME, the lines of the menu that LibreOffice has no command for"""
    if not ours(frame):
        return
    if name == "Design":
        design(ctx, frame)
        return
    if name == "Object":                        # one line of the menu for every kind of object
        if table_chosen(frame):
            name = "Table"
    show(ctx, frame, "powerpoint", OPENS[name])


def may(frame, name):
    """(can this line of the menu be chosen now?, its text if that changes): the last line of Format is named after what is selected"""
    if not ours(frame):
        return False, None
    sel = frame.getController().getSelection()
    if name == "Layout":
        return not in_master(frame.getController()), None
    if name != "Object":
        return name != "Case" or sel is not None, None
    if sel is None:
        return False, "Aut~oShape..."
    if not hasattr(sel, "getCount"):                            # an open text: the object around it
        return True, "Pla~ceholder..."
    return True, NAMED[named([sel.getByIndex(i) for i in range(sel.getCount())])]


NAMED = {"Format Placeholder": "Pla~ceholder...", "Format Picture": "P~icture...", "Format Text Box": "Text B~ox...", "Format Object": "~Object...", "Format AutoShape": "Aut~oShape...", "Format Table": "~Table..."}


def named(shapes):
    """what PowerPoint calls the box for these"""
    types = {s.getShapeType() for s in shapes}
    last = {t.rpartition(".")[2] for t in types}
    if "TableShape" in last:
        return "Format Table" if len(shapes) == 1 else "Format AutoShape"
    if types and all(t.startswith("com.sun.star.presentation.") for t in types):
        return "Format Placeholder"
    if last == {"GraphicObjectShape"}:
        return "Format Picture"
    if last == {"TextShape"}:
        return "Format Text Box"
    return "Format Object" if last & {"OLE2Shape", "ChartShape", "MediaShape"} else "Format AutoShape"


TAKEN = {".uno:PresentationLayout": Design, ".uno:ThemeDialog": Scheme, ".uno:FormatArea": ObjectLines, ".uno:FormatLine": ObjectLines, ".uno:TransformDialog": Object, ".uno:TableDialog": Table, ".uno:TextAttributes": ObjectText, ".uno:InsertSymbol": Symbol,
         ".uno:FontDialog": Font, ".uno:FontDialog?PanelessKey:bool=true": Font, ".uno:ParagraphDialog": LineSpacing, ".uno:OutlineBullet": Bullets}
OPENS = {"Font": Font, "LineSpacing": LineSpacing, "Bullets": Bullets, "Case": Case, "Object": Object, "ReplaceFont": ReplaceFont, "Layout": Layout, "Background": Background, "Scheme": Scheme, "Symbol": Symbol, "Design": Design, "Table": Table}
