# Boxes of Office 2000 about the document itself: Properties, Paste Special, Highlight Changes, Accept or Reject Changes, Protect Document.
# The windows are in /usr/lib/paneless/office-options/docboxes.py.
import hashlib

import uno
from com.sun.star.util import DateTime

from paneless_boxes import Box

FIELDS = {"title": "Title", "subject": "Subject", "author": "Author", "comments": "Description"}
EXTRA = {"manager": "Manager", "company": "Company", "category": "Category"}          # LibreOffice keeps these among the custom ones, and writes them into .doc, .xls and .ppt
HIDDEN = set(EXTRA.values()) | {"AppVersion", "HyperlinksChanged", "LinksUpToDate", "ScaleCrop", "ShareDoc", "DocSecurity"}


def stamp(d):
    return [d.Year, d.Month, d.Day, d.Hours, d.Minutes, d.Seconds] if d is not None and d.Year else None


class Properties(Box):
    kind = "Properties"

    def values(self):
        p = self.doc.DocumentProperties
        own = p.UserDefinedProperties
        have = {x.Name for x in own.PropertySetInfo.Properties}
        v = {k: getattr(p, n) for k, n in FIELDS.items()}
        v.update({k: str(own.getPropertyValue(n)) if n in have else "" for k, n in EXTRA.items()})
        v["keywords"] = ", ".join(p.Keywords)
        v["preview"] = False
        custom = []
        for x in own.PropertySetInfo.Properties:
            if x.Name in HIDDEN:
                continue
            y = own.getPropertyValue(x.Name)
            if isinstance(y, bool):
                custom.append([x.Name, "bool", y])
            elif isinstance(y, (int, float)):
                custom.append([x.Name, "number", y])
            elif hasattr(y, "Year"):
                custom.append([x.Name, "date", [y.Year, y.Month, y.Day]])
            else:
                custom.append([x.Name, "text", str(y)])
        return {"values": v, "custom": custom, "url": self.doc.URL, "name": self.doc.Title, "created": stamp(p.CreationDate), "modified": stamp(p.ModificationDate), "printed": stamp(p.PrintDate),
                "by": p.ModifiedBy, "revision": p.EditingCycles, "minutes": p.EditingDuration // 60, "template": p.TemplateName, "readonly": self.doc.isReadonly(),
                "count": getattr(self, "count_" + self.app)(p), "contents": getattr(self, "contents_" + self.app)()}

    def count_word(self, p):
        c, d = self.s.ctrl, self.doc
        words, chars, paras = d.WordCount, d.CharacterCount, d.ParagraphCount
        st = {x.Name: x.Value for x in p.DocumentStatistics}
        return [["Pages:", c.PageCount], ["Paragraphs:", paras], ["Lines:", c.LineCount], ["Words:", words], ["Characters:", st.get("NonWhitespaceCharacterCount", 0)], ["Characters (with spaces):", chars]]

    def count_excel(self, p):
        return []

    def count_powerpoint(self, p):
        ps, words, paras, hidden, clips, notes = self.doc.DrawPages, 0, 0, 0, 0, 0
        for i in range(ps.Count):
            q = ps.getByIndex(i)
            hidden += not q.Visible
            for k in range(q.Count):
                x = q.getByIndex(k)
                if getattr(x, "IsEmptyPresentationObject", False):
                    continue
                if x.ShapeType.endswith("MediaShape"):
                    clips += 1
                t = getattr(x, "String", "")
                words += len(t.split())
                paras += len([r for r in t.split("\n") if r.strip()])
            n = q.NotesPage
            notes += any(getattr(n.getByIndex(k), "String", "").strip() and not getattr(n.getByIndex(k), "IsEmptyPresentationObject", False) for k in range(n.Count))
        return [["Slides:", ps.Count], ["Paragraphs:", paras], ["Words:", words], ["Notes:", notes], ["Hidden slides:", hidden], ["Multimedia clips:", clips]]

    def contents_word(self):
        out = [[0, self.doc.DocumentProperties.Title or self.doc.Title]]
        e = self.doc.Text.createEnumeration()
        while e.hasMoreElements():
            x = e.nextElement()
            if x.supportsService("com.sun.star.text.Paragraph") and x.OutlineLevel and x.String.strip():
                out.append([x.OutlineLevel, x.String.strip()[:120]])
        return out

    def contents_excel(self):
        names = [n for n in self.doc.NamedRanges.ElementNames]
        return [[0, "Worksheets"]] + [[1, n] for n in self.doc.Sheets.ElementNames] + ([[0, "Named Ranges"]] + [[1, n] for n in names] if names else [])

    def contents_powerpoint(self):
        from paneless_link import Hyperlink
        h = Hyperlink.__new__(Hyperlink)
        h.doc, h.shape = self.doc, None
        slides = h.places_powerpoint()[-1][2]
        fonts = set()
        ps = self.doc.DrawPages
        for i in range(ps.Count):
            for k in range(ps.getByIndex(i).Count):
                fonts.add(getattr(ps.getByIndex(i).getByIndex(k), "CharFontName", None))
        return [[0, "Fonts Used"]] + [[1, f] for f in sorted(x for x in fonts if x)] + [[0, "Design Template"], [1, ps.getByIndex(0).MasterPage.Name], [0, "Slide Titles"]] + [[1, x[0].partition(". ")[2]] for x in slides]

    def done(self, v):
        p, old = self.doc.DocumentProperties, self.values()["values"]
        own = p.UserDefinedProperties

        def put(name, value):
            if own.PropertySetInfo.hasPropertyByName(name):
                own.removeProperty(name)
            if value is not None and value != "":
                own.addProperty(name, 128, value)
        for k, n in FIELDS.items():
            if v[k] != old[k]:
                setattr(p, n, v[k])
        if v["keywords"] != old["keywords"]:
            p.Keywords = tuple(x.strip() for x in v["keywords"].replace(";", ",").split(",") if x.strip())
        for k, n in EXTRA.items():
            if v[k] != old[k]:
                put(n, v[k])
        if v["custom"] is not None:
            for n in [x.Name for x in own.PropertySetInfo.Properties if x.Name not in HIDDEN]:
                own.removeProperty(n)
            for name, kind, x in v["custom"]:
                put(name, DateTime(0, 0, 0, 0, x[2], x[1], x[0], False) if kind == "date" else float(x) if kind == "number" else x)
        self.doc.setModified(True)


# ---- Paste Special

NAMES = {145: "rtf", 10: "rtf", 1: "text", 51: "html", 149: None, 2: "bitmap", 3: "meta", 59: "link"}


class PasteSpecial(Box):
    kind = "PasteSpecial"

    def values(self):
        st = self.s.state(".uno:ClipboardFormatItems")
        rows, seen = [], set()
        for i, name in zip(st.Identifiers, st.Names):
            what = NAMES.get(i, "other" if name else None)
            if what and (what, name) not in seen and not (what == "rtf" and what in seen):
                seen |= {what, (what, name)}
                rows.append([i, what, name])
        if not rows:
            raise ValueError("nothing to paste")
        return {"values": {"how": "paste"}, "rows": rows}

    def done(self, v):
        self.s.run(".uno:ClipboardFormatItems", SelectedFormat=uno.Any("unsigned long", v["format"]))


# ---- changes

class HighlightChanges(Box):
    kind = "HighlightChanges"

    def values(self):
        return {"values": {"track": self.doc.RecordChanges, "show": self.doc.ShowChanges}, "options": self.s.read(), "locked": bool(self.key())}

    def key(self):
        return self.doc.RedlineProtectionKey

    def done(self, v):
        if not self.key():
            self.doc.RecordChanges = v["track"]
        if v["show"] != self.doc.ShowChanges:
            self.s.run(".uno:ShowTrackedChanges")


class Changes(Box):
    """Accept or Reject Changes: everything happens at once, as in Word; each is a line of the Undo list"""
    kind = "Changes"

    def values(self):
        self.at, self.count = None, 0
        out = self.now()
        out["values"] = {"view": "with"}
        return out

    def all(self):
        e, out = self.doc.Redlines.createEnumeration(), []
        while e.hasMoreElements():
            out.append(e.nextElement())
        return out

    def now(self):
        rs = self.all()
        cur = None
        if self.at is not None and rs:
            self.at = min(self.at, len(rs) - 1)
            r = rs[self.at]
            d = r.RedlineDateTime
            cur = {"author": r.RedlineAuthor, "kind": r.RedlineType, "date": stamp(d)}
            self.show(r)
        return {"now": cur, "any": bool(rs), "undo": self.count > 0, "locked": self.doc.isReadonly() or bool(self.doc.RedlineProtectionKey)}

    def show(self, r):
        v = self.s.ctrl.ViewCursor
        try:
            v.gotoRange(r.RedlineStart, False)
            v.gotoRange(r.RedlineEnd, True)
        except Exception:
            pass                                                # a change of a table row has no text

    def asked(self, act):
        rs = self.all()
        um = self.doc.UndoManager
        if act in ("next", "prev"):
            n = len(rs)
            if n:
                if self.at is None:
                    self.at = self.near(rs, act)
                else:
                    self.at = (self.at + (1 if act == "next" else -1)) % n
        elif act == "undo" and self.count:
            um.undo()
            self.count -= 1
        elif act in ("acceptall", "rejectall"):
            before = len(um.getAllUndoActionTitles())
            self.s.run(".uno:AcceptAllTrackedChanges" if act == "acceptall" else ".uno:RejectAllTrackedChanges")
            self.count += len(um.getAllUndoActionTitles()) > before
            self.at = None
        elif self.at is not None and rs:
            self.show(rs[self.at])
            self.s.run(".uno:AcceptTrackedChange" if act == "accept" else ".uno:RejectTrackedChange")
            self.count += 1
        return self.now()

    def near(self, rs, act):
        """the first change after (before) the cursor"""
        v = self.s.ctrl.ViewCursor
        try:
            text = v.Text
            rows = [text.compareRegionStarts(v, r.RedlineStart) for r in rs]
            if act == "next":
                return next((i for i, x in enumerate(rows) if x >= 0), 0)
            return next((i for i in reversed(range(len(rows))) if rows[i] <= 0), len(rs) - 1)
        except Exception:
            return 0 if act == "next" else len(rs) - 1


# ---- Protect Document

def key_of(password):
    """as LibreOffice keeps it: SHA-1 of the UTF-16 signs"""
    return hashlib.sha1(password.encode("utf-16-le")).digest()


class Protect(Box):
    kind = "Protect"

    def setting(self):
        return self.s.settings

    def state(self):
        key = bytes(self.doc.RedlineProtectionKey)
        return key, bool(self.setting().getPropertyValue("ProtectForm"))

    def values(self):
        key, forms = self.state()
        self.key = key
        if key or forms:
            return {"values": {"password": ""}, "box": "Unprotect", "ask": bool(key) and key != key_of("")}
        return {"values": {"what": "changes", "password": ""}}

    def asked(self, m):
        ok = self.key in (key_of(m["try"]), hashlib.sha1(m["try"].encode("utf-16-be")).digest())
        return {"right": ok}

    def done(self, v):
        if "what" not in v:
            self.doc.RedlineProtectionKey = uno.ByteSequence(b"")
            self.setting().setPropertyValue("ProtectForm", False)
        elif v["what"] == "forms":
            self.setting().setPropertyValue("ProtectForm", True)
        else:
            self.doc.RecordChanges = True
            self.doc.RedlineProtectionKey = uno.ByteSequence(key_of(v["password"]))
        self.doc.setModified(True)
