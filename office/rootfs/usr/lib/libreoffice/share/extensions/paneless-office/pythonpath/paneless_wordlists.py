# The work behind Word 2000's Bullets and Numbering (/usr/lib/paneless/office-options/wordlists.py, where a list is described).  TAKEN: see paneless_word.py, "take".
import copy
import json
import os
import re

import uno

from paneless_boxes import Box
from paneless_word import INCH, Step, targets
from paneless_wordformat import OneFont
from paneless_wordmore import body, each, fonts

FILE = os.path.expanduser("~/.config/paneless/lists.json")            # the pictures the user has changed
SIGNS = [("\uf0b7", "Symbol"), ("o", "Courier New"), ("\uf0a7", "Wingdings"), ("\uf071", "Wingdings"), ("\uf076", "Wingdings"), ("\uf0d8", "Wingdings"), ("\uf0fc", "Wingdings")]
ALIKE = {"\u2022": 0, "\u25cf": 0, "\u25e6": 1, "\u25cb": 1, "\u25aa": 2, "\u25a0": 2, "\u2751": 3, "\u2756": 4, "\u27a2": 5, "\u2714": 6, "\u2713": 6}         # LibreOffice's own signs
NUMBER, NONE, BITMAP = 4, 5, 8                                     # com.sun.star.style.NumberingType; 6 = a sign
ADJUST = {"left": 3, "center": 2, "right": 1}


def sign(char, font, at, text):
    return {"k": "b", "char": char, "font": font, "type": NUMBER, "pre": "", "post": "", "up": 0, "start": 1, "align": "left", "at": at, "text": text}


def num(kind, pre, post, at, text, up=0, align="left"):
    return dict(sign("\uf0b7", "Symbol", at, text), k="n", type=kind, pre=pre, post=post, up=up, align=align)


def bullets(i):
    ring = [SIGNS[i]] + [SIGNS[(1, 2, 0)[j % 3]] for j in range(8)]
    return {"heads": False, "levels": [sign(c, f, 0.25 + 0.5 * j, 0.5 + 0.5 * j) for j, (c, f) in enumerate(ring)]}


def numbers(kind, post):
    ring = [(kind, post)] + [((1, "."), (3, "."), (4, "."))[j % 3] for j in range(8)]
    return {"heads": False, "levels": [num(k, "", p, 0.25 + 0.5 * j, 0.5 + 0.5 * j) for j, (k, p) in enumerate(ring)]}


def standard():
    """the seven lists of each page as Word 2000 has them"""
    steps = [(0.25 * j, 0.25 * j + 0.25) for j in range(9)]
    legal = [(0, .25), (.25, .55), (.5, .85), (.75, 1.2), (1, 1.55), (1.25, 1.9), (1.5, 2.25), (1.75, 2.6), (2, 3)]
    o = [[num(k, a, b, *s) for (k, a, b), s in zip([(4, "", ")"), (1, "", ")"), (3, "", ")"), (4, "(", ")"), (1, "(", ")"), (3, "(", ")"), (4, "", "."), (1, "", "."), (3, "", ".")], steps)],
         [num(4, "", ".", a, t, up=j) for j, (a, t) in enumerate(legal)],
         [sign(*SIGNS[i], *s) if i != 7 else sign("\uf0a8", "Symbol", *s) for i, s in zip((4, 5, 2, 0, 7, 5, 2, 0, 7), steps)]]
    heads = [[num(2, "Article ", ".", 0, 0), num(64, "Section ", "", 0, 0, up=1), num(1, "(", ")", .2, .5), num(3, "(", ")", .5, .6), num(4, "", ")", .6, .7), num(1, "", ")", .7, .8), num(3, "", ")", .8, .9), num(1, "", ".", .9, 1),
              num(3, "", ".", 1, 1.1)],
             [num(4, "", "", 0, .3 + .1 * j, up=j) for j in range(9)],
             [num(k, a, b, .5 * j, .5 * j) for j, (k, a, b) in enumerate([(2, "", "."), (0, "", "."), (4, "", "."), (1, "", ")"), (4, "(", ")"), (1, "(", ")"), (3, "(", ")"), (1, "(", ")"), (3, "(", ")")])],
             [num(4, "Chapter ", "", 0, 0)] + [num(NONE, "", "", 0, 0) for _ in range(8)]]
    return {"b": [bullets(i) for i in range(7)], "n": [numbers(*x) for x in ((4, "."), (4, ")"), (2, "."), (0, "."), (1, ")"), (1, "."), (3, "."))],
            "o": [{"heads": False, "levels": x} for x in o] + [{"heads": True, "levels": x} for x in heads]}


def same(a, b, n=1):
    for x, y in list(zip(a["levels"], b["levels"]))[:n]:
        if x["k"] != y["k"] or any(x[k] != y[k] for k in (("char", "font") if x["k"] == "b" else ("type", "pre", "post", "up"))):
            return False
    return True


def read(rules):
    """a list of LibreOffice in our words"""
    out = []
    for i in range(9):
        p = {x.Name: x.Value for x in rules.getByIndex(i)}
        text = p.get("IndentAt", 0) / INCH if p.get("PositionAndSpaceMode") == 1 else p.get("LeftMargin", 0) / INCH
        at = text + (p.get("FirstLineIndent", 0) if p.get("PositionAndSpaceMode") == 1 else p.get("FirstLineOffset", 0)) / INCH
        kind = p.get("NumberingType", NUMBER)
        if kind == 6:
            c, f = p.get("BulletChar") or " ", p.get("BulletFontName") or ""
            if c in ALIKE and f not in ("Courier New",):
                c, f = SIGNS[ALIKE[c]]
            lv = sign(c, f, at, text)
        else:
            form = p.get("ListFormat")
            parts = re.findall(r"%\d+%", form or "")
            if parts:
                pre, post = form[:form.index(parts[0])], form[form.rindex(parts[-1]) + len(parts[-1]):]
            else:
                pre, post = p.get("Prefix", ""), p.get("Suffix", "")
            lv = num(kind, pre, post, at, text, up=max(0, len(parts) - 1) if parts else max(0, p.get("ParentNumbering", 1) - 1))
            lv["start"] = p.get("StartWith", 1)
        lv["align"] = {2: "center", 1: "right"}.get(p.get("Adjust"), "left")
        lv["style"] = p.get("CharStyleName", "")
        out.append(lv)
    return {"heads": False, "levels": out}


def props(d):
    out = []
    for k, v in d.items():
        p = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        p.Name, p.Value = k, v
        out.append(p)
    return uno.Any("[]com.sun.star.beans.PropertyValue", tuple(out))


class Lists(Box):
    kind = "Bullets"

    def paragraphs(self):
        """the paragraphs the list goes to; with only the pointer in a list, all of that list"""
        ts = targets(self.s)
        out = []
        for t in ts:
            e = t.getText().createTextCursorByRange(t).createEnumeration()          # (the pointer itself lists nothing)
            while e.hasMoreElements():
                p = e.nextElement()
                if p.supportsService("com.sun.star.text.Paragraph"):
                    out.append(p)
        if len(out) == 1 and out[0].NumberingIsNumber and out[0].ListId and self.s.ctrl.getViewCursor().isCollapsed():
            one = out[0].ListId
            return [p for p in body(self.doc) if p.NumberingIsNumber and p.ListId == one] or out
        return out

    def before(self, first):
        """the last numbered paragraph above, not of this list"""
        last, text = None, first.getText()
        for p in each(text):
            if not p.supportsService("com.sun.star.text.Paragraph"):
                continue
            if text.compareRegionStarts(p.getStart(), first.getStart()) <= 0:
                break
            if p.NumberingIsNumber and p.NumberingRules is not None and p.ListLabelString:
                last = p
        return last

    def values(self):
        std = standard()
        lists = copy.deepcopy(std)
        try:
            with open(FILE) as f:
                for k, more in json.load(f).items():
                    for i, x in more.items():
                        lists[k][int(i)] = x
        except (OSError, ValueError, KeyError, IndexError):
            pass
        ps = self.paragraphs()
        at, tab, go = {"b": 0, "n": 0, "o": 0}, "Bulleted", False
        now = ps[0].NumberingRules if ps and ps[0].NumberingIsNumber else None
        prev = self.before(ps[0]) if ps else None
        if now is not None:
            one, lv = read(now), ps[0].NumberingLevel
            heads = bool(ps[0].OutlineLevel and self.doc.getChapterNumberingRules().Name == now.Name)
            one["heads"] = heads
            k = "o" if heads or any(same(one, x, 3) for x in lists["o"]) else one["levels"][min(lv, 8)]["k"]
            if k != "o" and lv and k != one["levels"][0]["k"]:
                k = "o"
            tab = {"b": "Bulleted", "n": "Numbered", "o": "Outline Numbered"}[k]
            hit = next((i for i, x in enumerate(lists[k]) if x["heads"] == heads and same(one, x, 3 if k == "o" else 1)), None)
            if hit is None:
                hit = 6                                             # a list of its own: in the last place, for this time
                lists[k][6] = one
            at = {"b": -1, "n": -1, "o": -1}                        # None on the other pages can then be chosen
            at[k] = hit + 1
            go = prev is not None and prev.ListId == ps[0].ListId
        g = OneFont(self.s, self.doc.StyleFamilies.getByName("CharacterStyles").getByName("Numbering Symbols"))
        v, more = g.look()
        vc = self.s.ctrl.getViewCursor()
        try:
            normal = vc.CharFontName
        except Exception:
            normal = "Times New Roman"
        self.shown = copy.deepcopy(lists)
        return {"values": {"num": "go" if go else "restart"}, "lists": lists, "std": std, "at": at, "tab": tab, "prev": read(prev.NumberingRules) if prev is not None else None,
                "fonts": more.pop("fonts"), "look": dict(more, values=v), "normal": normal or "Times New Roman"}

    def done(self, v):
        self.keep(v["lists"])
        if self.doc.isReadonly():
            return
        if v["picture"]:
            return self.picture()
        if not v["new"] and "num" not in v["changed"]:
            return
        self.step("Bullets and Numbering", self.work, v)

    def keep(self, lists):
        std, out = standard(), {}
        for k, xs in lists.items():
            for i, x in enumerate(xs):
                if x != std[k][i] and (x != self.shown[k][i] or os.path.exists(FILE) and str(i) in self.kept().get(k, {})):
                    out.setdefault(k, {})[str(i)] = x
        if out != self.kept():
            os.makedirs(os.path.dirname(FILE), exist_ok=True)
            with open(FILE + ".new", "w") as f:
                json.dump(out, f)
            os.replace(FILE + ".new", FILE)

    @staticmethod
    def kept():
        try:
            with open(FILE) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def level(self, lv, i, heads):
        d = {"Adjust": uno.Any("short", ADJUST[lv["align"]]), "PositionAndSpaceMode": uno.Any("short", 1), "LabelFollowedBy": uno.Any("short", 0 if lv["text"] > lv["at"] else 1), "ListtabStopPosition": round(lv["text"] * INCH),
             "IndentAt": round(lv["text"] * INCH), "FirstLineIndent": round((lv["at"] - lv["text"]) * INCH)}
        if lv["k"] == "b":
            f = uno.createUnoStruct("com.sun.star.awt.FontDescriptor")
            f.Name, f.CharSet = lv["font"], 10 if lv["font"] in ("Symbol", "Wingdings", "Webdings") else 0
            d.update(NumberingType=uno.Any("short", 6), BulletChar=lv["char"], BulletFont=f, CharStyleName="Bullet Symbols", Prefix="", Suffix="")
        else:
            up = min(lv["up"], i)
            d.update(NumberingType=uno.Any("short", lv["type"]), Prefix=lv["pre"], Suffix=lv["post"], StartWith=uno.Any("short", lv.get("start", 1)), ParentNumbering=uno.Any("short", up + 1), CharStyleName="Numbering Symbols",
                     ListFormat=lv["pre"] + ("" if lv["type"] == NONE else ".".join("%%%d%%" % (j + 1) for j in range(i - up, i + 1))) + lv["post"])
        if lv.get("look"):
            d["CharStyleName"] = self.look(lv["look"])
        elif lv.get("style"):
            d["CharStyleName"] = lv["style"]
        if heads:
            d["HeadingStyleName"] = "Heading %d" % (i + 1)
        return props(d)

    def look(self, got):
        chars, n = self.doc.StyleFamilies.getByName("CharacterStyles"), 1
        while chars.hasByName("List Mark %d" % n):
            n += 1
        chars.insertByName("List Mark %d" % n, self.doc.createInstance("com.sun.star.style.CharacterStyle"))
        st = chars.getByName("List Mark %d" % n)
        for g in got:
            OneFont(self.s, st).work(g, set(g["changed"]))
        return st.Name

    def fill(self, rules, one):
        for i, lv in enumerate(one["levels"]):
            uno.invoke(rules, "replaceByIndex", (i, self.level(lv, i, one["heads"])))

    def work(self, v):
        ps = self.paragraphs()
        one = v["list"]
        if one is None:
            for p in ps:
                p.NumberingStyleName = ""
                if p.OutlineLevel and p.NumberingIsNumber:
                    p.NumberingIsNumber = False
            return
        if one["heads"]:
            return self.headings(ps, one)
        prev = self.before(ps[0]) if v["kind"] == "n" else None
        if v["new"] or v["num"] == "go":
            if v["num"] == "go" and prev is not None:
                rules, first = prev.NumberingRules, None
            else:
                rules = self.doc.createInstance("com.sun.star.text.NumberingRules")
                self.fill(rules, one)
            self.put(ps, rules)
            if v["num"] == "go":
                ps[0].ParaIsNumberingRestart = False
            else:
                self.keep_for_redo(ps, lambda r: self.fill(r, one))
        else:                                                       # the same list, but its numbers begin here anew: this paragraph and those behind it
            vc = self.s.ctrl.getViewCursor()
            p = next((q for q in ps if self.holds(q, vc)), ps[0])
            p.ParaIsNumberingRestart = True
            p.NumberingStartValue = one["levels"][min(p.NumberingLevel, 8)].get("start", 1)

    def keep_for_redo(self, ps, fill):
        """LibreOffice's Redo brings the list back, but as its plain 1. 2. 3.: the levels are written once more"""
        rows = list(body(self.doc))
        at = [i for i, q in enumerate(rows) if q in ps]

        def forth():
            now = list(body(self.doc))
            if at and at[-1] < len(now):
                r = now[at[0]].NumberingRules
                fill(r)
                for i in at:
                    now[i].NumberingRules = r
        self.doc.UndoManager.addUndoAction(Step("Bullets and Numbering", lambda: None, forth))

    @staticmethod
    def holds(p, vc):
        try:
            t = p.getText()
            return t.compareRegionStarts(p.getStart(), vc.getStart()) >= 0 and t.compareRegionEnds(p.getEnd(), vc.getStart()) <= 0
        except Exception:
            return False

    @staticmethod
    def put(ps, rules):
        for p in ps:
            p.NumberingRules = rules
            p.NumberingIsNumber = True
            for n in ("ParaLeftMargin", "ParaFirstLineIndent"):         # the list says where the text stands
                p.setPropertyToDefault(n)

    def headings(self, ps, one):
        """a list that belongs to the styles Heading 1 to Heading 9"""
        rules = self.doc.getChapterNumberingRules()
        was = [rules.getByIndex(i) for i in range(9)]
        new = [self.level(lv, i, True) for i, lv in enumerate(one["levels"])]

        def put(what):
            r = self.doc.getChapterNumberingRules()
            for i, x in enumerate(what):
                uno.invoke(r, "replaceByIndex", (i, x if isinstance(x, uno.Any) else uno.Any("[]com.sun.star.beans.PropertyValue", tuple(x))))
        put(new)
        self.doc.UndoManager.addUndoAction(Step("Bullets and Numbering", lambda: put(was), lambda: put(new)))
        for p in ps:
            if not p.OutlineLevel:
                p.NumberingStyleName = ""
                p.ParaStyleName = "Heading 1"

    def picture(self):
        """Picture...: a picture file as the sign"""
        pick = self.s.new("com.sun.star.ui.dialogs.FilePicker")
        pick.setTitle("Insert Picture")
        pick.appendFilter("All Pictures", "*.gif;*.png;*.jpg;*.jpeg;*.bmp;*.wmf;*.emf;*.svg")
        if not pick.execute():
            return
        p = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        p.Name, p.Value = "URL", pick.getFiles()[0]
        g = self.s.new("com.sun.star.graphic.GraphicProvider").queryGraphic((p,))
        if g is None:
            return
        size = g.SizePixel
        high = 318                                                  # nine points
        dim = uno.createUnoStruct("com.sun.star.awt.Size")
        dim.Width, dim.Height = max(1, round(high * size.Width / max(1, size.Height))), high

        def fill_pictures(rules):
            for i in range(9):
                text = 0.5 + 0.5 * i
                uno.invoke(rules, "replaceByIndex", (i, props({"NumberingType": uno.Any("short", BITMAP), "GraphicBitmap": g, "GraphicSize": dim, "Adjust": uno.Any("short", 3), "PositionAndSpaceMode": uno.Any("short", 1), "LabelFollowedBy": uno.Any("short", 0),
                                                              "ListtabStopPosition": round(text * INCH), "IndentAt": round(text * INCH), "FirstLineIndent": -round(0.25 * INCH)})))
        def work():
            rules, ps = self.doc.createInstance("com.sun.star.text.NumberingRules"), self.paragraphs()
            fill_pictures(rules)
            self.put(ps, rules)
            self.keep_for_redo(ps, fill_pictures)
        self.step("Bullets and Numbering", work)


TAKEN = {".uno:BulletsAndNumberingDialog": Lists}
