# Tools > Macro > Macros of Office 2000 over LibreOffice's Basic: the macros of the person (Word's Normal, Excel's PERSONAL.XLS) and of the document.
# The window is /usr/lib/paneless/office-options/macroboxes.py.
import datetime
import re

import uno
from com.sun.star.awt import KeyEvent

from paneless_boxes import Box
from paneless_options import FACTORY

SUB = re.compile(r"^[ \t]*(?:public[ \t]+)?sub[ \t]+(\w+)", re.I | re.M)
END = re.compile(r"^[ \t]*end[ \t]+sub\b.*$", re.I | re.M)
LETTER = 512                                                    # com.sun.star.awt.Key.A


class Macros(Box):
    kind = "Macros"

    def libraries(self):
        """(where, container)"""
        yield "application", self.s.new("com.sun.star.script.ApplicationScriptLibraryContainer")
        if self.doc is not None and hasattr(self.doc, "BasicLibraries"):
            yield "document", self.doc.BasicLibraries

    def find(self):
        out = []
        for where, box in self.libraries():
            for lib in box.ElementNames:
                if box.isLibraryLink(lib):                      # those that came with LibreOffice
                    continue
                if not box.isLibraryLoaded(lib):
                    box.loadLibrary(lib)
                mods = box.getByName(lib)
                for m in mods.ElementNames:
                    src = mods.getByName(m)
                    for hit in SUB.finditer(src):
                        out.append({"name": hit.group(1), "module": m, "library": lib, "where": where, "text": self.about(src, hit), "line": src.count("\n", 0, hit.start()) + 1,
                                    "locked": box.isLibraryReadOnly(lib)})
        return out

    @staticmethod
    def about(src, hit):
        """the remark at the head of a macro, as the recorder writes it"""
        rows = []
        for r in src[hit.end():].split("\n")[1:12]:
            r = r.strip()
            if r[:1] != "'" and r[:4].lower() != "rem ":
                break
            r = r.lstrip("'").strip()
            if r and r.lower() != hit.group(1).lower() + " macro":
                rows.append(r)
        return " ".join(rows)

    def values(self):
        keys = self.shortcuts() if self.app == "excel" else {}
        rows = self.find()
        for r in rows:
            r["key"] = keys.get(self.uri(r), "")
        return {"values": {"name": "", "about": ""}, "macros": rows, "document": self.title(), "locked": self.doc.isReadonly()}

    def title(self):
        return self.doc.Title if hasattr(self.doc, "Title") else "Document1"

    @staticmethod
    def uri(r):
        return "vnd.sun.star.script:%s.%s.%s?language=Basic&location=%s" % (r["library"], r["module"], r["name"], r["where"])

    def container(self, where):
        return dict(self.libraries())[where]

    # -- at once, while the box is open
    def asked(self, m):
        if "delete" in m:
            r = m["delete"]
            mods = self.container(r["where"]).getByName(r["library"])
            src = mods.getByName(r["module"])
            for hit in SUB.finditer(src):
                if hit.group(1).lower() == r["name"].lower():
                    e = END.search(src, hit.end())
                    mods.replaceByName(r["module"], src[:hit.start()] + (src[e.end():].lstrip("\r\n") if e else ""))
                    break
            self.keep(r["where"])
        elif "options" in m:
            r = m["options"]
            self.set_key(self.uri(r), m["key"])
            if m["text"] != r["text"]:
                self.describe(r, m["text"])
        return self.values()

    def keep(self, where):
        if where == "application":
            self.container(where).storeLibraries()
        else:
            self.doc.setModified(True)

    def describe(self, r, text):
        mods = self.container(r["where"]).getByName(r["library"])
        src = mods.getByName(r["module"])
        for hit in SUB.finditer(src):
            if hit.group(1).lower() == r["name"].lower():
                end = src.find("\n", hit.end())
                head, rest = src[:end + 1], src[end + 1:]
                while re.match(r"[ \t]*('|rem )", rest, re.I):
                    rest = rest.partition("\n")[2]
                mods.replaceByName(r["module"], head + self.remark(hit.group(1), text) + rest)
                self.keep(r["where"])
                return

    @staticmethod
    def remark(name, text):
        return "'\n' %s Macro\n%s'\n" % (name, "".join("' %s\n" % x for x in text.split("\n") if x.strip()))

    # -- Excel: Ctrl and a letter
    def short(self):
        return self.s.new("com.sun.star.ui.ModuleUIConfigurationManagerSupplier").getUIConfigurationManager(FACTORY[self.app]).getShortCutManager()

    def shortcuts(self):
        sc, out = self.short(), {}
        for k in sc.getAllKeyEvents():
            if LETTER <= k.KeyCode < LETTER + 26 and k.Modifiers in (2, 3):
                c = sc.getCommandByKeyEvent(k)
                if c.startswith("vnd.sun.star.script:"):
                    out[c] = chr((65 if k.Modifiers == 3 else 97) + k.KeyCode - LETTER)
        return out

    def set_key(self, uri, letter):
        sc = self.short()
        try:
            sc.removeCommandFromAllKeyEvents(uri)
        except Exception:
            pass                                                # it had none
        if letter:
            k = KeyEvent()
            k.Modifiers, k.KeyCode = (3 if letter.isupper() else 2), LETTER + ord(letter.lower()) - 97
            sc.setKeyEvent(k, uri)
        sc.store()

    # -- after the box
    def done(self, v):
        act, r = v["act"], v.get("macro")
        if act == "run":
            self.s.run(self.uri(r))
        elif act == "organize":
            self.s.run(".uno:MacroOrganizer")
        elif act == "edit":
            self.show_code(r)
        elif act == "create":
            self.create(v["name"], v["about"], v["where"])

    def create(self, name, about, where):
        box = self.container(where)
        if not box.hasByName("Standard"):
            box.createLibrary("Standard")
        if not box.isLibraryLoaded("Standard"):
            box.loadLibrary("Standard")
        mods = box.getByName("Standard")
        mod = "NewMacros" if self.app == "word" else "Module1"
        d = datetime.date.today()
        about = about or "Macro created %d/%d/%d" % (d.month, d.day, d.year)
        old = mods.getByName(mod).rstrip() + "\n\n" if mods.hasByName(mod) else ""
        src = old + "Sub %s\n%s\nEnd Sub\n" % (name, self.remark(name, about))
        (mods.replaceByName if mods.hasByName(mod) else mods.insertByName)(mod, src)
        self.keep(where)
        self.show_code({"library": "Standard", "module": mod, "where": where, "line": src.count("\n", 0, len(old)) + 6})

    def show_code(self, r):
        where = "application" if r["where"] == "application" else self.doc.URL or self.title()
        self.s.run(".uno:BasicIDEAppear", Document=where, LibName=r["library"], Name=r["module"], Type="Module", Line=uno.Any("unsigned long", r["line"]))
