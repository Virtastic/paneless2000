# Tools > Customize of Word, Excel and PowerPoint 2000: the half that runs inside Office.
# The window is /usr/lib/paneless/office-options/customize.py.  It asks with {"ask": number, "what": name, ...} and gets {"reply": number, "is": answer};
# Office tells it {"selected": {...}} when a button of a toolbar was clicked, and {"toolbars": [...]} when the list changed.
# Everything goes through Office's own parts: LayoutManager (which toolbars are there), the module's UIConfigurationManager (their contents,
# the menu bar, the pictures) and its keyboard table.  Nothing is kept beside them, except the one switch LibreOffice does not have
# (short-cut keys in ScreenTips) and the menu animation: ~/.config/paneless/office.ini, read by libpaneless-officedlg.so and libpaneless-effects.so.
import configparser
import os
import random
import re
import shutil
import tempfile

import uno
import unohelper
from com.sun.star.awt import KeyEvent, Point, Size
from com.sun.star.beans import PropertyValue
from com.sun.star.frame import XDispatchProviderInterceptor, XInterceptorInfo

from paneless_options import FACTORY, Settings, Window, log

CUSTOMIZE = "/usr/lib/paneless/office-options/customize.py"
BAR = "private:resource/toolbar/"
MENU = "private:resource/menubar/menubar"          # a menu in it: MENU#3, the menu of its fourth name; MENU#3/2, one inside that
OWN = "custom_toolbar_"
STATES = {"word": "UI.WriterWindowState", "excel": "UI.CalcWindowState", "powerpoint": "UI.ImpressWindowState"}
INI = os.path.expanduser("~/.config/paneless/office.ini")
TEXT, ICON = 2048, 128                          # com.sun.star.ui.ItemStyle
STYLES = {"default": 0, "text": TEXT, "textmenu": ICON, "both": TEXT | ICON}
NOTHING = "paneless.office:Nothing"               # a key that Word shall not know, though all three programs share it
TOP = uno.Enum("com.sun.star.ui.DockingArea", "DOCKINGAREA_TOP")

# Office's categories.  A menu's name: what stands in that menu.  A tuple: toolbars (names without ".uno:") and commands
SHAPES = ("basicshapes", "symbolshapes", "arrowshapes", "starshapes", "calloutshapes", "flowchartshapes")
WEB = (".uno:HyperlinkDialog", ".uno:EditHyperlink", ".uno:RemoveHyperlink", ".uno:SourceView", ".uno:BrowseView", ".uno:NavigateBack", ".uno:NavigateForward",
       ".uno:ReloadIntoReadonly", ".uno:Reload")
CONTROLS = ("formcontrols",)
CATEGORIES = {
    "word": (("File", None), ("Edit", None), ("View", None), ("Insert", None), ("Format", None), ("Tools", None), ("Table", None), ("Web", WEB),
             ("Window and Help", ("menu:Window", "menu:Help")), ("Drawing", ("drawbar",)), ("AutoShapes", SHAPES), ("Borders", ("tableobjectbar",)),
             ("Mail Merge", ("mailmerge",)), ("Forms", (".uno:TextFormField", ".uno:CheckBoxFormField", ".uno:DropDownFormField", ".uno:DatePickerFormField",
                                                        ".uno:ControlProperties", ".uno:ProtectFields")),
             ("Control Toolbox", CONTROLS), ("All Commands", "all"), ("Macros", "macros"), ("Fonts", "fonts"), ("AutoText", "autotext"), ("Styles", "styles"),
             ("Built-in Menus", "menus"), ("New Menu", "newmenu")),
    "excel": (("File", None), ("Edit", None), ("View", None), ("Insert", None), ("Format", None), ("Tools", None), ("Data", None),
              ("Window and Help", ("menu:Window", "menu:Help")), ("Drawing", ("drawbar",)), ("AutoShapes", SHAPES),
              ("Charting", (".uno:InsertObjectChart", ".uno:DataPilotRun", ".uno:InsertSparkline")), ("Web", WEB), ("Forms", ("formdesign",)),
              ("Control Toolbox", CONTROLS), ("Macros", "macros"), ("Built-in Menus", "menus"), ("New Menu", "newmenu")),
    "powerpoint": (("File", None), ("Edit", None), ("View", None), ("Insert", None), ("Format", None), ("Tools", None), ("Slide Show", None),
                   ("Window and Help", ("menu:Window", "menu:Help")), ("Drawing", ("drawbar", "toolbar")), ("AutoShapes", SHAPES),
                   ("Animation Effects", (".uno:CustomAnimation", ".uno:SlideChangeWindow", ".uno:InteractiveInfo", ".uno:AnimationEffects")), ("Web", WEB),
                   ("Control Toolbox", CONTROLS), ("Macros", "macros"), ("Built-in Menus", "menus"), ("New Menu", "newmenu")),
}
# what LibreOffice calls differently from Office where only a toolbar or the table of commands names it
WORDS = {".uno:SourceView": "HTML Source"}


def pvs(d):
    out = []
    for n, v in d.items():
        p = PropertyValue()
        p.Name, p.Value = n, v
        out.append(p)
    return tuple(out)


def typed(d):
    return uno.Any("[]com.sun.star.beans.PropertyValue", pvs(d))


def props(item):
    return {p.Name: p.Value for p in item}


def insert(box, at, d):
    uno.invoke(box, "insertByIndex", (at, typed(d)))


def replace(box, at, d):
    uno.invoke(box, "replaceByIndex", (at, typed(d)))


def words(label):
    """a label without its marks: "Save ~As..." -> "Save As..." """
    return (label or "").replace("~~", "\0").replace("~", "").replace("\0", "~")


def camel(label):
    return "".join(w[:1].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", label))


def way(url):
    """MENU#3/2 -> [3, 2]"""
    return [int(x) for x in url.partition("#")[2].split("/") if x]


def address(way):
    return MENU + ("#" + "/".join(str(i) for i in way) if way else "")


def shifted(url, box, at, by):
    """the address of a menu after an item came into the menu `box` at `at` (by 1) or left it (by -1); None if it was that one"""
    a, b = way(url), way(box)
    if not url.startswith(MENU) or not box.startswith(MENU) or len(a) <= len(b) or a[:len(b)] != b or a[len(b)] < at:
        return url
    if by < 0 and a[len(b)] == at:
        return None
    a[len(b)] += by
    return address(a)


class Ini:
    """[menus] animation = none | random | unfold | slide (missing: none, as Office 2000 comes), [tips] shortcuts = yes | no"""
    def get(self, sec, key, default):
        c = configparser.ConfigParser(interpolation=None)
        c.read(INI)
        return c.get(sec, key, fallback=default)

    def put(self, sec, key, value):
        c = configparser.ConfigParser(interpolation=None)
        c.read(INI)
        if not c.has_section(sec):
            c.add_section(sec)
        c.set(sec, key, value)
        os.makedirs(os.path.dirname(INI), exist_ok=True)
        with open(INI + ".new", "w") as f:
            c.write(f)
        os.replace(INI + ".new", INI)

    def drop(self, sec):
        c = configparser.ConfigParser(interpolation=None)
        c.read(INI)
        if c.remove_section(sec):
            with open(INI + ".new", "w") as f:
                c.write(f)
            os.replace(INI + ".new", INI)

    def section(self, sec):
        c = configparser.ConfigParser(interpolation=None)
        c.read(INI)
        return dict(c.items(sec)) if c.has_section(sec) else {}


class Bars:
    """the toolbars and the menu bar of one program"""
    def __init__(self, s):
        self.s, self.app, self.frame = s, s.app, s.frame
        sup = s.new("com.sun.star.ui.ModuleUIConfigurationManagerSupplier")
        self.ui = sup.getUIConfigurationManager(FACTORY[s.app])
        self.lm = self.frame.LayoutManager if s.doc is not None else None
        self.about = s.new("com.sun.star.frame.UICommandDescription").getByName(FACTORY[s.app])
        self.tmp = tempfile.mkdtemp(prefix="office-customize-")
        self.pictures, self.kept, self.marks = {}, {}, {}   # marks: Office's words for a command, with the underlined letter

    def states(self, write=False):
        return self.s.conf(STATES[self.app] + "/UIElements/States", write)

    # -- the list of toolbars
    def menu_name(self):
        return "Worksheet Menu Bar" if self.app == "excel" else "Menu Bar"

    def own(self, url):
        return url.startswith(BAR + OWN)

    def names(self):
        """{address: name}: Office's toolbars and the user's own"""
        out, st = {}, self.states()
        for url in st.ElementNames:
            if url.startswith(BAR) and not self.own(url):
                e = st.getByName(url)
                if e.UIName and not e.HideFromToolbarMenu:
                    out[url] = e.UIName
        for d in self.ui.getUIElementsInfo(3):
            d = props(d)
            if self.own(d["ResourceURL"]):
                out[d["ResourceURL"]] = d.get("UIName") or "Custom"
        return out

    def visible(self, url):
        if self.lm is not None:
            return bool(self.lm.isElementVisible(url))
        try:
            st = self.state(url)
            return bool(st["Visible"] and (not st["ContextSensitive"] or self.steady(url)))    # WordArt: "visible" there means as soon as one is selected
        except Exception:
            return False

    def state(self, url, **new):
        """what a toolbar will be like in the next document.  Through LibreOffice's own service: it keeps a copy of the configuration in memory
        and would not see a change made there"""
        box = self.s.new("com.sun.star.ui.WindowStateConfiguration").getByName(FACTORY[self.app])
        if not new and not box.hasByName(url):
            return {"Visible": False, "ContextSensitive": False, "DockPos": Point(0, 0)}
        st = props(box.getByName(url)) if box.hasByName(url) else {}
        if new:
            st.update(new)
            uno.invoke(box, "replaceByName" if box.hasByName(url) else "insertByName", (url, typed(st)))
        return st

    def steady(self, url):
        return self.names().get(url) in ("Standard", "Formatting")

    def toolbars(self):
        first = {"Standard": 0, "Formatting": 1}
        rows = [{"url": u, "name": n, "on": self.visible(u), "own": self.own(u)} for u, n in self.names().items()]
        rows.append({"url": MENU, "name": self.menu_name(), "on": True, "own": False})
        rows.sort(key=lambda r: (first.get(r["name"], 2), r["name"].lower()))
        return rows

    def show(self, url, on):
        if url == MENU:
            return
        if self.lm is not None:
            if on:
                self.lm.createElement(url)
                self.lm.showElement(url)
            else:
                self.lm.hideElement(url)
        else:
            self.state(url, Visible=bool(on), **({"ContextSensitive": False} if on and not self.steady(url) else {}))

    def new(self, name, beside=None):
        while True:
            url = "%s%s%08x" % (BAR, OWN, random.getrandbits(32))
            if not self.ui.hasSettings(url):
                break
        s = self.ui.createSettings()
        s.UIName = name
        self.ui.insertSettings(url, s)
        self.ui.store()
        if self.lm is not None:
            self.show(url, True)
            self.lm.floatWindow(url)
            if beside:
                self.put_beside(url, beside)
        return url

    def put_beside(self, url, beside):
        """next to the Customize window, as Office does: `beside` = its place on the screen, x, y, width, height"""
        from gi.repository import Gdk
        x, y, w, h = beside
        g = Gdk.Display.get_default().get_monitor_at_point(x + w // 2, y + h // 2).get_geometry()
        want = (x + w + 8 if x + w + 8 + 120 <= g.x + g.width else max(g.x, x - 128), y + 24)
        top = self.free_window(url)
        office = top and top.get_transient_for()
        o = office.get_window().get_origin() if office and office.get_window() else (0, 0)          # LibreOffice counts from its own window
        self.lm.setElementPos(url, Point(want[0] - o[-2], want[1] - o[-1]))

    def free_window(self, url):
        from gi.repository import Gdk, Gtk
        name = self.names().get(url)
        return next((t for t in Gtk.Window.list_toplevels() if t.get_type_hint() == Gdk.WindowTypeHint.TOOLBAR and t.get_mapped() and t.get_title() == name), None)

    def on_top(self, url):
        if not self.lm.isElementVisible(url) or not self.lm.isElementDocked(url):
            return False
        try:
            return self.states().getByName(url).DockingArea in (0, TOP)
        except Exception:
            return self.own(url)

    def rename(self, url, name):
        s = self.ui.getSettings(url, True)
        s.UIName = name
        self.ui.replaceSettings(url, s)
        self.ui.store()
        if self.lm is not None and self.visible(url):       # the title of a toolbar that lies free
            self.lm.hideElement(url)
            self.lm.destroyElement(url)
            self.show(url, True)

    def delete(self, url):
        if not self.own(url):
            return
        if self.lm is not None:
            self.lm.hideElement(url)
            self.lm.destroyElement(url)
        self.ui.removeSettings(url)
        self.ui.store()
        c = self.states(True)
        if c.hasByName(url):
            c.removeByName(url)
            c.commitChanges()

    def reset(self, url):
        """Office's own contents again, their pictures too"""
        if self.own(url) or not self.ui.hasSettings(url):
            return
        used = {c["c"] for c in self.flat(self.ui.getSettings(url, False))}
        if not self.ui.isDefaultSettings(url):
            self.ui.removeSettings(url)
            self.ui.store()
        self.picture_reset([c for c in used if c])

    # -- contents
    def flat(self, box, deep=True):
        """[{c: command, l: label, m: opens a menu, t: no picture}]"""
        out = []
        for i in range(box.getCount()):
            d = props(box.getByIndex(i))
            if d.get("Type") or not d.get("CommandURL"):
                continue
            sub = d.get("ItemDescriptorContainer")
            if d.get("Label"):
                self.marks.setdefault(d["CommandURL"], d["Label"])
            out.append({"c": d["CommandURL"], "l": words(d.get("Label")) or self.label(d["CommandURL"]), "m": sub is not None,
                        "t": bool(d.get("Style", 0) & TEXT) and not d.get("Style", 0) & ICON})
            if deep and sub is not None:
                out += self.flat(sub)
        return out

    def label(self, command):
        try:
            d = props(self.about.getByName(command.partition("?")[0]))
        except Exception:
            return ""
        return WORDS.get(command) or words(d.get("Label") or d.get("Name") or "")

    def save(self, url, s):
        """s: what get() gave.  A menu inside the menu bar is part of it: the whole is written"""
        if "#" in url:
            url, s = MENU, self.whole
        self.ui.replaceSettings(url, s)
        self.ui.store()

    def get(self, url, write=True):
        s = self.ui.getSettings(url.partition("#")[0], write)
        if write:
            self.whole = s
        for i in way(url):
            s = props(s.getByIndex(i))["ItemDescriptorContainer"]
        return s

    def has_menu(self, url, at):
        try:
            return props(self.get(url, False).getByIndex(at)).get("ItemDescriptorContainer") is not None
        except Exception:
            return False

    def menubar(self):
        """[(name, command, container)] of the menu bar as it is now"""
        s = self.ui.getSettings(MENU, False)
        out = []
        for i in range(s.getCount()):
            d = props(s.getByIndex(i))
            if not d.get("Type"):
                out.append((words(d.get("Label")) or self.label(d["CommandURL"]), d["CommandURL"], d.get("ItemDescriptorContainer")))
        return out

    # -- categories and commands
    def commands(self, category):
        if category in self.kept:
            return self.kept[category]
        what = dict(CATEGORIES[self.app]).get(category)
        rows = []
        if what is None:
            what = ("menu:" + category,)
        if isinstance(what, str):
            rows = getattr(self, "list_" + what)()
        else:
            menus = {n: box for n, _, box in self.menubar()}
            for w in what:
                if w.startswith("menu:"):
                    box = menus.get(w[5:])
                    rows += [r for r in self.flat(box) if not r["m"]] if box is not None else []
                elif w.startswith(".uno:"):
                    if self.label(w):
                        rows.append({"c": w, "l": self.label(w), "m": False, "t": False})
                elif self.ui.hasSettings(BAR + w):
                    rows += self.flat(self.ui.getSettings(BAR + w, False))
        seen, out = set(), []
        for r in rows:
            if r["c"] not in seen and r["l"]:
                seen.add(r["c"])
                out.append(r)
        if category not in ("Macros", "Styles", "AutoText"):
            self.kept[category] = out
        return out

    def list_all(self):
        """Word's own command names: the menu and the words of the command (FilePageSetup); the rest by the name it has in Office"""
        out = {}
        for name, _, box in self.menubar():
            if box is None or name not in dict(CATEGORIES["word"]):
                continue
            for r in self.flat(box):
                if not r["m"]:
                    n = camel(r["l"])
                    out.setdefault(r["c"], n if n.startswith(camel(name)) else camel(name) + n)
        frame, about = self.frame, self.about
        if self.lm is not None:
            for g in frame.getSupportedCommandGroups():
                for i in frame.getConfigurableDispatchInformation(g):
                    c = i.Command
                    if c.startswith(".uno:") and c not in out and about.hasByName(c) and self.label(c):
                        out[c] = c[5:]
        rows, used = [], set()
        for c, n in sorted(out.items(), key=lambda x: x[1].lower()):
            if n not in used:
                used.add(n)
                rows.append({"c": c, "l": n, "m": False, "t": False})
        return rows

    def list_macros(self):
        rows = []
        lib = self.s.new("com.sun.star.script.ApplicationScriptLibraryContainer")
        if lib.hasByName("Standard"):
            lib.loadLibrary("Standard")
            mods = lib.getByName("Standard")
            for m in mods.ElementNames:
                for sub in re.findall(r"^[ \t]*(?:public[ \t]+)?sub[ \t]+(\w+)", mods.getByName(m), re.I | re.M):
                    rows.append({"c": "vnd.sun.star.script:Standard.%s.%s?language=Basic&location=application" % (m, sub),
                                 "l": ("Normal.%s.%s" if self.app == "word" else "%s.%s") % (m, sub), "m": False, "t": False})
        return sorted(rows, key=lambda r: r["l"].lower())

    def list_fonts(self):
        try:
            all = {f.Name for f in self.frame.getContainerWindow().getFontDescriptors()}
        except Exception:
            all = set()
        return [{"c": ".uno:CharFontName?CharFontName.FamilyName:string=" + n, "l": n, "m": False, "t": True}
                for n in sorted(all, key=str.lower) if n and n[0] not in ".@" and "paneless" not in n.lower() and "&" not in n]

    def list_styles(self):
        if self.s.doc is None:
            return []
        fam, out = self.s.doc.StyleFamilies, {}
        for f in ("ParagraphStyles", "CharacterStyles"):
            box = fam.getByName(f)
            for n in box.ElementNames:
                st = box.getByName(n)
                if (st.isInUse() or st.isUserDefined() or re.fullmatch(r"Heading [1-3]", n)) and "&" not in n:
                    out.setdefault(st.DisplayName, ".uno:StyleApply?Style:string=%s&FamilyName:string=%s" % (n, f))
        return [{"c": c, "l": n, "m": False, "t": True} for n, c in sorted(out.items(), key=lambda x: x[0].lower())]

    def list_autotext(self):
        box, out = self.s.new("com.sun.star.text.AutoTextContainer"), []
        for g in ("standard", "mytexts"):
            for name in box.ElementNames:
                if name.partition("*")[0] == g:
                    grp = box.getByName(name)
                    out += [{"c": "paneless.office:AutoText?" + name + "&" + n, "l": t, "m": False, "t": True} for n, t in zip(grp.ElementNames, grp.Titles)]
        return sorted(out, key=lambda r: r["l"].lower())

    def list_menus(self):
        """the menus as the program came: each can be put back into the menu bar"""
        out = []
        for n, c, box in self.default_menus():
            if box is not None:
                out.append({"c": c, "l": n, "m": True, "t": True})
        return out

    def default_menus(self):
        s = self.ui.getDefaultSettings(MENU) if hasattr(self.ui, "getDefaultSettings") else self.ui.getSettings(MENU, False)
        out = []
        for i in range(s.getCount()):
            d = props(s.getByIndex(i))
            out.append((words(d.get("Label")) or self.label(d["CommandURL"]), d["CommandURL"], d.get("ItemDescriptorContainer")))
        return out

    def list_newmenu(self):
        return [{"c": "newmenu", "l": "New Menu", "m": True, "t": True}]

    # -- pictures
    def picture(self, commands):
        """{command: file}: the pictures as Office draws them on its toolbars"""
        want = [c for c in commands if c not in self.pictures and c.startswith(".uno:")]
        if want:
            im, gp = self.ui.getImageManager(), self.s.new("com.sun.star.graphic.GraphicProvider")
            for c, g in zip(want, im.getImages(0, tuple(want))):
                self.pictures[c] = self.write_picture(gp, g) if g is not None else ""
        return {c: self.pictures[c] for c in commands if self.pictures.get(c)}

    def write_picture(self, gp, g):
        fd, path = tempfile.mkstemp(".png", dir=self.tmp)
        os.close(fd)
        gp.storeGraphic(g, pvs({"URL": uno.systemPathToFileUrl(path), "MimeType": "image/png"}))
        return path

    def own_picture(self, command):
        im = self.ui.getImageManager()
        try:
            return command in im.getAllImageNames(0) and not im.isDefault() and self.user_image(command)
        except Exception:
            return False

    def user_image(self, command):
        return command in self.marked()

    def marked(self):
        """the commands with a picture of the user's: LibreOffice keeps the file, but gives no list of it"""
        v = Ini().get("pictures", self.app, "")
        return [c for c in v.split() if c]

    def mark(self, commands, on):
        now = [c for c in self.marked() if c not in commands] + (list(commands) if on else [])
        Ini().put("pictures", self.app, " ".join(now))

    def picture_set(self, command, small, large):
        im, gp = self.ui.getImageManager(), self.s.new("com.sun.star.graphic.GraphicProvider")
        for kind, path in ((0, small), (1, large)):
            g = gp.queryGraphic(pvs({"URL": uno.systemPathToFileUrl(path)}))
            if command in self.marked():
                im.replaceImages(kind, (command,), (g,))
            else:
                im.insertImages(kind, (command,), (g,))
        im.store()
        self.mark([command], True)
        self.pictures.pop(command, None)

    def picture_reset(self, commands):
        mine = [c for c in commands if c in self.marked()]
        if not mine:
            return
        im = self.ui.getImageManager()
        for kind in (0, 1):
            try:
                im.removeImages(kind, tuple(mine))
            except Exception as e:
                log("picture", type(e).__name__, e)
        im.store()
        self.mark(mine, False)
        for c in mine:
            self.pictures.pop(c, None)

    # -- one item of a toolbar or of the menu bar
    def item(self, url, at):
        s = self.get(url, False)
        if not 0 <= at < s.getCount():
            return None
        d = props(s.getByIndex(at))
        if d.get("Type"):
            return None
        c = d["CommandURL"]
        style = d.get("Style", 0) & (TEXT | ICON)
        return {"url": url, "at": at, "command": c, "menu": url == MENU or d.get("ItemDescriptorContainer") is not None,
                "name": (d.get("Label") or self.raw_label(c)).replace("&", "&&").replace("~", "&"),
                "style": next(k for k, v in STYLES.items() if v == style), "begin": at > 0 and bool(props(s.getByIndex(at - 1)).get("Type")),
                "first": at == 0, "picture": self.picture([c]).get(c, "")}

    def raw_label(self, c):
        try:
            return props(self.about.getByName(c.partition("?")[0])).get("Label") or ""
        except Exception:
            return ""

    def add(self, url, at, r):
        """a command of the list onto a toolbar or into a menu, in front of item `at`; returns its place"""
        s = self.get(url) if url.startswith(MENU) or not r["m"] else None
        if s is None:                                       # LibreOffice's toolbars hold no menus of one's own
            return None
        at = min(max(at, 0), s.getCount())
        if r["m"]:
            have = self.menu_names(self.whole)
            n = 1
            while "vnd.openoffice.org:CustomMenu%d" % n in have:
                n += 1
            c, label, box = "vnd.openoffice.org:CustomMenu%d" % n, "New Menu", None
            if r["c"] == "newmenu":
                box = self.ui.createSettings()
            else:
                name, _, box = next(m for m in self.default_menus() if m[1] == r["c"])
                label = self.menu_label(r["c"]) or name
                if r["c"] not in have:                      # else the same menu a second time
                    c = r["c"]
            insert(s, at, {"CommandURL": c, "Label": label, "Type": 0, "Style": 0, "HelpURL": "", "ItemDescriptorContainer": box})
        elif url.startswith(MENU):
            insert(s, at, self.for_menu({"CommandURL": r["c"], "Label": self.office_words(r) if url != MENU else r["l"], "Style": self.first_style(r)}, url))
        else:
            insert(s, at, {"CommandURL": r["c"], "Label": self.office_words(r), "Type": 0, "Style": self.first_style(r), "IsVisible": True})
        self.save(url, s)
        return at

    def menu_names(self, s):
        """the commands of all menus, one inside another too"""
        out = set()
        for i in range(s.getCount()):
            d = props(s.getByIndex(i))
            if d.get("ItemDescriptorContainer") is not None:
                out |= {d["CommandURL"]} | self.menu_names(d["ItemDescriptorContainer"])
        return out

    def for_menu(self, d, url):
        """a button as a line of a menu"""
        new = {"CommandURL": d["CommandURL"], "Label": d.get("Label") or self.raw_label(d["CommandURL"]), "Type": 0, "HelpURL": d.get("HelpURL", ""),
               "Style": TEXT if d.get("Style", 0) & TEXT and not d.get("Style", 0) & ICON and url != MENU else 0}
        if d.get("ItemDescriptorContainer") is not None:
            new["ItemDescriptorContainer"] = d["ItemDescriptorContainer"]
        return new

    def for_bar(self, d):
        """a line of a menu as a button; None: a menu cannot go there"""
        c = d["CommandURL"]
        if d.get("ItemDescriptorContainer") is not None:
            return None
        row = {"c": c, "l": words(d.get("Label")) or self.label(c), "t": bool(d.get("Style", 0) & TEXT), "m": False}
        return {"CommandURL": c, "Label": "" if row["l"] == self.label(c) else d.get("Label", ""), "Type": 0, "Style": self.first_style(row), "IsVisible": True}

    def first_style(self, r):
        plain = not r["c"].startswith(".uno:") or "?" in r["c"]
        return TEXT if plain or r["t"] and not self.picture([r["c"]]) else 0

    def office_words(self, r):
        """the name of the new button; empty where LibreOffice calls the command as Office does"""
        c = r["c"]
        if not c.startswith(".uno:") or "?" in c:
            return self.marks.get(c) or r["l"]
        mark = self.marks.get(c)
        return mark if mark and words(mark) != self.label(c) else ""

    def menu_label(self, c):
        s = self.ui.getDefaultSettings(MENU) if hasattr(self.ui, "getDefaultSettings") else self.ui.getSettings(MENU, False)
        for i in range(s.getCount()):
            d = props(s.getByIndex(i))
            if d["CommandURL"] == c:
                return d.get("Label") or ""
        return ""

    def tidy(self, s):
        """no line at an end, no two lines side by side"""
        i = 0
        while i < s.getCount():
            if props(s.getByIndex(i)).get("Type") and (i in (0, s.getCount() - 1) or props(s.getByIndex(i - 1)).get("Type")):
                s.removeByIndex(i)
                i = max(0, i - 1)
            else:
                i += 1

    def take(self, url, at):
        s = self.get(url)
        d = props(s.getByIndex(at))
        s.removeByIndex(at)
        if url != MENU:
            self.tidy(s)
        self.save(url, s)
        return d

    def move(self, url, at, to, place, copy):
        """a button or a line of a menu dragged to another place; returns (address, number) of the new place"""
        s = self.get(url)
        d = props(s.getByIndex(at))
        if url == to:
            if not copy and place in (at, at + 1):
                return url, at
            insert(s, place, d)
            if not copy:
                s.removeByIndex(at + (place <= at))
                place -= place > at
            self.save(url, s)
            return url, place
        if to.startswith(MENU) != url.startswith(MENU):
            d = self.for_menu(d, to) if to.startswith(MENU) else self.for_bar(d)
        elif to.startswith(MENU) and not copy and (to + "/").startswith(address(way(url) + [at]) + "/"):        # a menu into itself
            return None
        if d is None:
            return None
        if copy and d.get("ItemDescriptorContainer") is not None:
            return None
        t = self.get(to)
        insert(t, place, d)
        self.save(to, t)
        if not copy:
            url, at = shifted(url, to, place, 1), at
            self.take(url, at)
            to = shifted(to, url, at, -1)
            place = min(place, self.get(to, False).getCount() - 1)
        return to, place

    def change(self, url, at, **new):
        s = self.get(url)
        d = props(s.getByIndex(at))
        if "name" in new:
            d["Label"] = new["name"].replace("&&", "\0").replace("&", "~").replace("\0", "&")
        if "style" in new:
            style = STYLES[new["style"]]
            d["Style"] = d.get("Style", 0) & ~(TEXT | ICON) | (TEXT if style == ICON and url.startswith(MENU) else style)       # no picture there either way
        replace(s, at, d)
        self.save(url, s)

    def as_new(self, url, at, c):
        """Reset of one button: name and style as in the built-in toolbar or menu, else as when it was dragged out of the list.  A menu: its
        own lines again too, as in Office"""
        s = self.get(url)
        d = props(s.getByIndex(at))
        was = None
        if not self.own(url):
            try:
                was = self.first_seen(self.ui.getDefaultSettings(url.partition("#")[0]), c, d.get("ItemDescriptorContainer") is not None)
            except Exception as e:
                log("customize", "default", type(e).__name__, e)
        if d.get("ItemDescriptorContainer") is not None:
            if was is None:                                 # a menu of the user's own
                return
            d = was
        else:
            d["Label"], d["Style"] = "", 0
            if was is not None:
                d["Label"], d["Style"] = was.get("Label", ""), was.get("Style", 0)
            else:
                row = next((r for n, what in CATEGORIES[self.app] if what not in ("all", "newmenu", "menus") for r in self.commands(n) if r["c"] == c), None)
                if row is not None:
                    d["Label"], d["Style"] = self.office_words(row), self.first_style(row)
                if url.startswith(MENU):
                    d = self.for_menu(d, url)
        replace(s, at, d)
        self.save(url, s)

    def first_seen(self, s, c, menu):
        for i in range(s.getCount()):
            d = props(s.getByIndex(i))
            box = d.get("ItemDescriptorContainer")
            if d.get("CommandURL") == c and (box is not None) == menu:
                return d
            if box is not None:
                d = self.first_seen(box, c, menu)
                if d is not None:
                    return d
        return None

    def begin(self, url, at, on):
        s = self.get(url)
        if on:
            insert(s, at, {"CommandURL": "", "Type": 1})
            at += 1
        elif at and props(s.getByIndex(at - 1)).get("Type"):
            s.removeByIndex(at - 1)
            at -= 1
        self.save(url, s)
        return at


class Keys:
    """Word's keyboard table.  LibreOffice's own reset() of it does nothing (26.2, tried through UNO: the keys stay), so what a key did before
    its first change is written down in [keys] of office.ini, and Reset All puts that back"""
    def __init__(self, bars):
        self.bars, self.ini = bars, Ini()
        self.mine = bars.ui.getShortCutManager()
        self.all = bars.s.new("com.sun.star.ui.GlobalAcceleratorConfiguration")

    def table(self):
        out = {}
        for t in (self.all, self.mine):
            for e in t.getAllKeyEvents():
                out[(e.KeyCode, e.Modifiers)] = t.getCommandByKeyEvent(e)
        return {k: c for k, c in out.items() if c != NOTHING}

    @staticmethod
    def event(key):
        e = KeyEvent()
        e.KeyCode, e.Modifiers = key
        return e

    def of(self, command):
        return [list(k) for k, c in self.table().items() if c == command]

    def who(self, key):
        return self.table().get(tuple(key), "")

    def keep(self, key):
        name = "%d,%d" % tuple(key)
        if self.ini.get("keys", name, None) is None:
            try:
                was = self.mine.getCommandByKeyEvent(self.event(key))
            except Exception:
                was = ""
            self.ini.put("keys", name, was)

    def assign(self, key, command):
        self.keep(key)
        self.mine.setKeyEvent(self.event(key), command)
        self.mine.store()

    def remove(self, key):
        self.keep(key)
        e = self.event(key)
        try:
            self.mine.removeKeyEvent(e)
        except Exception:
            pass
        try:
            self.all.getCommandByKeyEvent(e)
            self.mine.setKeyEvent(e, NOTHING)               # Excel and PowerPoint keep the key
        except Exception:
            pass
        self.mine.store()

    def reset(self):
        for name, was in self.ini.section("keys").items():
            e = self.event([int(x) for x in name.split(",")])
            if was:
                self.mine.setKeyEvent(e, was)
            else:
                try:
                    self.mine.removeKeyEvent(e)
                except Exception:
                    pass
        self.mine.store()
        self.ini.drop("keys")


class Customize(Window):
    program = CUSTOMIZE
    selected = drag = mark = None
    order = 0

    def begin(self, frame, app):
        self.s = Settings(self.ctx, frame, app)
        self.app = app
        self.bars, self.ini = Bars(self.s), Ini()
        self.keys = Keys(self.bars)
        return {"app": app, "toolbars": self.bars.toolbars(), "categories": [c for c, _ in CATEGORIES[app]], "options": self.options(),
                "document": self.s.doc is not None}

    def __init__(self, ctx, frame, app, top=None):
        super().__init__(ctx, frame, app, top)
        self.painted = []
        self.opened = []                                    # the menus that are open, the outer one first: [Opened]
        for wall in self.walls:
            wall.connect("motion-notify-event", self.moved)
            wall.connect("button-release-event", self.released)

    def closed(self):
        self.close_menus()
        self.pick(None)
        for w, h in self.painted:
            if w.handler_is_connected(h):
                w.disconnect(h)
            w.queue_draw()
        self.painted = []
        shutil.rmtree(self.bars.tmp, ignore_errors=True)
        super().closed()

    def answer(self, m):
        reply = None
        try:
            self.let_go()
            reply = getattr(self, "ask_" + m["what"])(m)
        except Exception as e:
            log("customize", m.get("what"), type(e).__name__, e)
        if m.get("ask"):
            self.tell({"reply": m["ask"], "is": reply})

    # -- Options
    def two(self):
        """Standard and Formatting: their names inside LibreOffice are not the same in the three programs"""
        by = {n: u for u, n in self.bars.names().items()}
        return by.get("Standard", BAR + "standardbar"), by.get("Formatting", BAR + "textobjectbar")

    def one_row(self):
        lm = self.bars.lm
        a, b = self.two()
        if lm is not None:
            return lm.getElementPos(a).Y == lm.getElementPos(b).Y
        return self.bars.state(a)["DockPos"].Y == self.bars.state(b)["DockPos"].Y

    def set_one_row(self, on):
        lm, (a, b) = self.bars.lm, self.two()
        if lm is not None:
            y = lm.getElementPos(a).Y
            lm.dockWindow(b, TOP, Point(1, y) if on else Point(0, y + 1))
            return
        y = self.bars.state(a)["DockPos"].Y
        self.bars.state(b, DockPos=Point(1, y) if on else Point(0, y + 1))

    def options(self):
        s = self.s
        return {"onerow": self.one_row(), "large": s.get("Common/Misc", "SymbolSet") in (1, 2, 3), "fonts": s.get("Common/Font/View", "ShowFontBoxWYSIWYG"),
                "tips": s.get("Common/Help", "Tip"), "keys": self.ini.get("tips", "shortcuts", "no") == "yes",
                "animation": self.ini.get("menus", "animation", "none")}

    def ask_option(self, m):
        k, v = m["key"], m["value"]
        if k == "onerow":
            self.set_one_row(v)
        elif k == "large":
            self.s.put("Common/Misc", "SymbolSet", 1 if v else 0)
        elif k == "fonts":
            self.s.put("Common/Font/View", "ShowFontBoxWYSIWYG", v)
        elif k == "tips":
            self.s.put("Common/Help", "Tip", v)
        elif k == "keys":
            self.ini.put("tips", "shortcuts", "yes" if v else "no")
        elif k == "animation":
            self.ini.put("menus", "animation", v)
        self.repaint()

    # -- Toolbars
    def ask_show(self, m):
        self.pick(None)
        self.bars.show(m["url"], m["on"])
        return self.bars.toolbars()

    def ask_new(self, m):
        url = self.bars.new(m["name"], m.get("beside"))
        return {"url": url, "toolbars": self.bars.toolbars()}

    def ask_rename(self, m):
        self.bars.rename(m["url"], m["name"])
        return self.bars.toolbars()

    def ask_delete(self, m):
        self.pick(None)
        self.bars.delete(m["url"])
        return self.bars.toolbars()

    def ask_reset(self, m):
        self.pick(None)
        self.bars.reset(m["url"])
        return self.bars.toolbars()

    # -- Commands
    def ask_commands(self, m):
        rows = self.bars.commands(m["category"])
        pics = self.bars.picture([r["c"] for r in rows if not r["t"] and not r["m"]]) if m["category"] != "All Commands" or m.get("pictures") else {}
        return [dict(r, p=pics.get(r["c"], "")) for r in rows]

    def ask_drag(self, m):
        """a command of the list is over (x, y); says whether it may be let go there"""
        self.hover(m["x"], m["y"])
        at = self.where(m["x"], m["y"], m["menu"])
        self.show_mark(at)
        return at is not None

    def ask_drop(self, m):
        at = self.where(m["x"], m["y"], m["row"]["m"])
        self.show_mark(None)
        return self.put_command(at, m["row"]) if at else False

    def ask_add(self, m):
        """a double click: to the right of the marked button, else at the end of the user's newest toolbar, else of Standard"""
        r = m["row"]
        if r["m"]:
            at = (MENU, self.bars.ui.getSettings(MENU, False).getCount(), False)
        elif self.selected and (self.selected["url"] != MENU):
            at = (self.selected["url"], self.selected["at"] + 1, False)
        else:
            own = [t["url"] for t in self.bars.toolbars() if t["own"] and t["on"]]
            url = m.get("toolbar") if m.get("toolbar") in own else own[-1] if own else BAR + "standardbar"
            at = (url, self.bars.ui.getSettings(url, False).getCount(), False)
        return self.put_command(at, r)

    def put_command(self, at, r):
        url, i, inside = at
        if inside:                                          # let go on the name of a menu: at the end of that menu
            url = address(way(url) + [i])
            i = self.bars.get(url, False).getCount()
        i = self.bars.add(url, i, r)
        if i is None:
            return False
        self.follow(url, i, 1)
        self.pick((url, i))
        self.fit(url)
        return True

    def ask_modify(self, m):
        if not self.selected:
            return None
        url, at, b = self.selected["url"], self.selected["at"], self.bars
        op, c = m["op"], self.selected["command"]
        if op == "delete":
            b.take(url, at)
            self.follow(url, at, -1)
            self.pick(None)
            self.fit(url)
            return None
        if op == "reset":
            b.as_new(url, at, c)
            if not self.selected["menu"]:
                b.picture_reset([c])
        elif op == "name":
            b.change(url, at, name=m["name"])
        elif op == "style":
            b.change(url, at, style=m["style"])
        elif op == "begin":
            at = b.begin(url, at, m["on"])
        elif op == "picture":
            b.picture_set(c, m["small"], m["large"])
        elif op == "nopicture":
            b.picture_reset([c])
        self.follow()
        self.pick((url, at))
        self.fit(url)
        return self.selected

    # -- Keyboard
    def ask_keys(self, m):
        return self.keys.of(m["command"])

    def ask_who(self, m):
        c = self.keys.who(m["key"])
        if not c:
            return ""
        for r in self.bars.commands("All Commands"):
            if r["c"] == c:
                return r["l"]
        return camel(self.bars.label(c)) or (c.rpartition(".")[2].partition("?")[0] if c.startswith("vnd.") else c[5:] if c.startswith(".uno:") else c.rpartition("=")[2])

    def ask_assign(self, m):
        self.keys.assign(m["key"], m["command"])
        return self.keys.of(m["command"])

    def ask_unassign(self, m):
        self.keys.remove(m["key"])
        return self.keys.of(m["command"])

    def ask_keyreset(self, _m):
        self.keys.reset()

    # -- the toolbars on the screen
    def surfaces(self):
        """[(address, sheet, [(item, x, y, w, h)], bar)]: where every button lies on its sheet (the GTK widget LibreOffice paints on).
        The toolbars tell it themselves through their accessibility side; the number of an item there is its number in the settings."""
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Atk", "1.0")
        from gi.repository import Atk, Gdk, Gtk
        out, names = [], {}
        if self.bars.lm is None:
            return out
        for u, n in self.bars.names().items():
            if self.bars.visible(u):
                names.setdefault(n, u)

        def size(a):
            e = a.get_extents(Atk.CoordType.SCREEN)
            return e.x, e.y, e.width, e.height

        def find(a, root, sheet, depth=0):
            if a is None or depth > 9:
                return
            if a.get_role() == Atk.Role.TOOL_BAR:
                url = names.get(a.get_name())
                if url and a.get_n_accessible_children() == self.bars.ui.getSettings(url, False).getCount() or url and self.bars.own(url):
                    dx, dy = root[0], root[1]
                    x, y, w, h = size(a)
                    items = []
                    for i in range(a.get_n_accessible_children()):
                        c = a.ref_accessible_child(i)
                        cx, cy, cw, ch = size(c)
                        if cw > 0 and ch > 0:
                            items.append((i, cx - dx, cy - dy, cw, ch))
                    out.append((url, sheet, items, (x - dx, y - dy, w, h)))
                return
            for i in range(min(a.get_n_accessible_children(), 60)):
                find(a.ref_accessible_child(i), root, sheet, depth + 1)

        for o in reversed(self.opened):
            out.append((o.url, o.menu, o.rows(), (0, 0, o.menu.get_allocated_width(), o.menu.get_allocated_height())))
        tops = Gtk.Window.list_toplevels()                                        # a toolbar that lies free is over the window
        for t in sorted(tops, key=lambda t: t.get_type_hint() != Gdk.WindowTypeHint.TOOLBAR):
            if not t.get_mapped() or t.get_window_type() != Gtk.WindowType.TOPLEVEL or t in self.walls:
                continue
            for sheet in self.sheets(t):
                acc = sheet.get_accessible()
                for i in range(acc.get_n_accessible_children() if acc else 0):
                    root = acc.ref_accessible_child(i)
                    if root is not None and isinstance(root, Atk.Component):
                        find(root, size(root), sheet)
        if self.menus():
            bar, items = self.menus()
            out.append((MENU, bar, items, (0, 0, bar.get_allocated_width(), bar.get_allocated_height())))
        return out

    def sheets(self, top):
        """the widgets LibreOffice paints on"""
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        out = []

        def walk(w, d=0):
            if type(w).__name__ == "EventBox" and w.get_child() is not None and "Fixed" in w.get_child().get_name():
                out.append(w)
            elif isinstance(w, Gtk.Container) and d < 6:
                w.forall(lambda c: walk(c, d + 1))
        walk(top)
        return out

    def menus(self):
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        got = []

        def walk(w, d=0):
            if isinstance(w, Gtk.MenuBar):
                got.append(w)
            elif isinstance(w, Gtk.Container) and d < 7 and not got:
                w.forall(lambda c: walk(c, d + 1))
        if self.top is None:
            return None
        walk(self.top)
        if not got:
            return None
        items = []
        for i, w in enumerate(c for c in got[0].get_children() if c.get_visible()):
            a, o = w.get_allocation(), got[0].get_allocation()
            items.append((i, a.x - o.x, a.y - o.y, a.width, a.height))
        return got[0], items

    @staticmethod
    def origin(w):
        """where the widget lies on the screen"""
        win = w.get_window()
        if win is None:
            return 0, 0
        o = win.get_origin()
        x, y = o[-2], o[-1]
        if not w.get_has_window():
            a = w.get_allocation()
            x, y = x + a.x, y + a.y
        return x, y

    def hit(self, x, y):
        """(address, item or None, items, bar, sheet) at a place on the screen"""
        all = self.surfaces()
        for more, (url, sheet, items, bar) in [(0, s) for s in all] + [(40, s) for s in all if not s[0].startswith(MENU)]:     # then the free place right of a toolbar
            ox, oy = self.origin(sheet)
            px, py = x - ox, y - oy
            if bar[0] <= px < bar[0] + bar[2] + more and bar[1] <= py < bar[1] + bar[3]:
                at = next((i for i, ix, iy, iw, ih in items if ix <= px < ix + iw and iy <= py < iy + ih), None)
                return url, at, items, bar, sheet, px, py
        return None

    def where(self, x, y, menu):
        """the place between two buttons nearest to (x, y): (address, number, into the menu)"""
        h = self.hit(x, y)
        if h is None:
            return None
        url, at, items, bar, _sheet, px, py = h
        if menu and not url.startswith(MENU):
            return None
        if url == MENU and not menu:
            return (url, at, True) if at is not None and self.bars.has_menu(MENU, at) else None
        up = "#" in url or bar[3] > bar[2]
        for i, ix, iy, iw, ih in items:
            if (py < iy + ih / 2) if up else (py < iy + ih and px < ix + iw / 2):
                return url, i, False
        return url, items[-1][0] + 1 if items else self.bars.get(url, False).getCount(), False

    # -- open menus.  LibreOffice's own ones leave out what is not possible just now and close at every click; these show the lines as they stand in
    # the settings, one for one
    def close_menus(self, keep=0):
        while len(self.opened) > keep:
            self.opened.pop().close()

    def open_menu(self, url):
        """opens the menu at that address and those it lies in"""
        w = way(url)
        for n in range(1, len(w) + 1):
            u = address(w[:n])
            if len(self.opened) >= n and self.opened[n - 1].url == u:
                continue
            self.close_menus(n - 1)
            if n == 1:
                bar, items = self.menus()
                spot = next((r for r in items if r[0] == w[0]), None)
                ox, oy = self.origin(bar)
                area = spot and (ox + spot[1], oy + spot[2], spot[3], spot[4])
            else:
                o = self.opened[-1]
                spot = next((r for r in o.rows() if r[0] == w[n - 1]), None)
                ox, oy = self.origin(o.menu)
                area = spot and (ox + spot[1], oy + spot[2], spot[3], spot[4])
            if not area or not self.bars.has_menu(address(w[:n - 1]), w[n - 1]):
                break
            self.opened.append(Opened(self, u, area))
        self.repaint()

    def follow(self, box=None, at=0, by=0):
        """after a change: the same menus again, with their new lines"""
        if not self.opened:
            return
        url = self.opened[-1].url
        if box:
            u = shifted(url, box, at, by)
            url = u if u else box
        self.close_menus()
        if "#" in url:
            self.open_menu(url)
            self.settle(url)

    def settle(self, url):
        """LibreOffice builds its menu bar anew a moment after a change: then the names lie elsewhere"""
        from gi.repository import GLib

        def again():
            if self.opened and self.opened[-1].url == url:
                self.close_menus()
                self.open_menu(url)
            return False
        GLib.timeout_add(350, again)

    def hover(self, x, y):
        """a dragged command opens the menu it is over"""
        h = self.hit(x, y)
        if h is None or not h[0].startswith(MENU) or h[1] is None:
            return
        url, at = h[0], h[1]
        if self.bars.has_menu(url, at):
            self.open_menu(address(way(url) + [at]))
            self.close_menus(len(way(url)) + 1)
        else:
            self.close_menus(len(way(url)))

    def fit(self, *urls):
        """a toolbar of the user's own that lies free gets as wide as its buttons: LibreOffice would put the new ones below each other"""
        from gi.repository import Gdk, GLib
        lm = self.bars.lm
        free = [u for u in urls if self.bars.own(u) and lm is not None and lm.isElementFloating(u)]

        def now():
            for url, sheet, items, _bar in self.surfaces():
                if url in free:
                    width = sum(w for _i, _x, _y, w, _h in items)
                    screen = Gdk.Display.get_default().get_monitor_at_window(sheet.get_window()).get_geometry().width
                    if len({y for _i, _x, y, _w, _h in items}) > 1 or width + 40 < sheet.get_allocated_width():
                        lm.setElementSize(url, Size(max(24, min(width + 2, screen * 2 // 3)), 24))
            self.repaint()
            return False
        if free:
            GLib.timeout_add(120, now)

    def pick(self, what):
        """marks a button (black frame) and tells the window"""
        old = self.selected
        self.selected = self.bars.item(*what) if what else None
        if self.selected != old:
            self.tell({"selected": self.selected})
        self.repaint()

    def let_go(self):
        """a button of a toolbar that was put away meanwhile (its cross) or is no longer there is not marked any more: new commands would go there unseen"""
        if not self.selected or self.selected["url"].startswith(MENU):
            return
        try:
            if self.bars.visible(self.selected["url"]) and self.bars.item(self.selected["url"], self.selected["at"]):
                return
        except Exception:                                   # NoSuchElementException: the toolbar is gone
            pass
        self.pick(None)

    def repaint(self):
        """the frame of the marked button and the mark of the place where a dragged one would go are painted over LibreOffice's own picture"""
        known = [w for w, _ in self.painted]
        for t in [self.top] if self.top else []:
            for w in self.sheets(t) + ([self.menus()[0]] if self.menus() else []):
                if w not in known:
                    self.painted.append((w, w.connect_after("draw", self.paint)))
        self.painted = [(w, h) for w, h in self.painted if w.get_toplevel().is_toplevel()]          # menus that are closed again
        for url, sheet, _i, _b in self.surfaces():
            if sheet not in [w for w, _ in self.painted]:
                self.painted.append((sheet, sheet.connect_after("draw", self.paint)))
        for w, _ in self.painted:
            w.queue_draw()

    def paint(self, w, cr):
        if not self.selected and not self.mark:
            return False
        try:
            for url, sheet, items, bar in self.surfaces():
                if sheet is not w:
                    continue
                cr.set_source_rgb(0, 0, 0)
                if self.selected and self.selected["url"] == url:
                    for i, x, y, iw, ih in items:
                        if i == self.selected["at"]:
                            for r in ((x, y, iw, 2), (x, y + ih - 2, iw, 2), (x, y, 2, ih), (x + iw - 2, y, 2, ih)):
                                cr.rectangle(*r)
                            cr.fill()
                if self.mark and self.mark[0] == url:
                    self.paint_mark(cr, items, bar)
        except Exception as e:
            log("paint", type(e).__name__, e)
        return False

    def paint_mark(self, cr, items, bar):
        _, at, inside = self.mark
        spot = next((r for r in items if r[0] >= at), None)
        if inside:
            i, x, y, w, h = spot
            for r in ((x, y, w, 2), (x, y + h - 2, w, 2), (x, y, 2, h), (x + w - 2, y, 2, h)):
                cr.rectangle(*r)
        elif "#" in self.mark[0] or bar[3] > bar[2]:
            y = spot[2] if spot else items[-1][2] + items[-1][4] if items else bar[1] + 10
            for r in ((bar[0] + 2, y - 1, bar[2] - 4, 2), (bar[0] + 2, y - 3, 2, 6), (bar[0] + bar[2] - 4, y - 3, 2, 6)):
                cr.rectangle(*r)
        else:
            x = spot[1] if spot else items[-1][1] + items[-1][3] if items else bar[0] + 12
            top, h = (spot or items[-1])[2::2] if items else (bar[1] + 2, bar[3] - 4)
            for r in ((x - 1, top, 2, h), (x - 3, top, 6, 2), (x - 3, top + h - 2, 6, 2)):
                cr.rectangle(*r)
        cr.fill()

    def show_mark(self, at):
        if at != self.mark:
            self.mark = at
            self.repaint()

    # -- the mouse on Office's own window: mark, move (Ctrl: copy), pull off
    def pressed(self, _w, ev):
        if ev.type.value_nick != "button-press":
            return True
        if ev.button == 1 and self.let_through(ev):
            return True
        h = self.hit(ev.x_root, ev.y_root)
        if h is None:
            self.close_menus()
            self.tell({"show": True})
            return True
        url, at = h[0], h[1]
        if not url.startswith(MENU):
            self.close_menus()
        if at is None or self.bars.item(url, at) is None:
            return True
        inner = address(way(url) + [at])
        if url.startswith(MENU) and ev.button == 1:                     # a click on a menu opens it, another one closes it
            there = len(self.opened) > len(way(url)) and self.opened[len(way(url))].url == inner
            self.close_menus(len(way(url)))
            if self.bars.has_menu(url, at) and not there:
                self.open_menu(inner)
        self.pick((url, at))
        if ev.button == 1:
            self.drag = [url, at, ev.x_root, ev.y_root, False]
        elif ev.button == 3:
            self.tell({"menu": [ev.x_root, ev.y_root]})
        return True

    # -- a toolbar as a whole: LibreOffice moves, docks and frees it itself, as when this window is not there
    def let_through(self, ev):
        """a click on the title of a toolbar that lies free, or on the handle of one in its row"""
        import gi
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk, GLib
        for url, sheet, items, bar in self.surfaces():
            if url.startswith(MENU):
                continue
            ox, oy = self.origin(sheet)
            px, py = ev.x_root - ox, ev.y_root - oy
            free = sheet.get_toplevel().get_type_hint() == Gdk.WindowTypeHint.TOOLBAR
            if free:
                if not (0 <= px < sheet.get_allocated_width() and 0 <= py < 20):
                    continue
            elif not (bar[0] <= px < bar[0] + 9 and bar[1] <= py < bar[1] + bar[3] and not (items and px >= items[0][1])):
                continue
            for wall in self.walls:
                wall.grab_remove()
            press = ev.copy()
            pointer = ev.device or Gdk.Display.get_default().get_default_seat().get_pointer()

            def start():
                from gi.repository import Gtk
                Gtk.main_do_event(press)
                GLib.timeout_add(60, wait)
                return False

            def wait():
                _w, _x, _y, mask = Gdk.Screen.get_default().get_root_window().get_device_position(pointer)
                if mask & Gdk.ModifierType.BUTTON1_MASK:
                    return True
                GLib.timeout_add(150, back)
                return False

            def back():
                for wall in self.walls:
                    wall.grab_add()
                if self.walls:
                    self.let_go()
                    self.tell({"toolbars": self.bars.toolbars()})
                    self.repaint()
                return False
            self.close_menus()
            GLib.idle_add(start)
            return True
        return False

    def moved(self, _w, ev):
        d = self.drag
        if not d:
            return True
        if not d[4] and abs(ev.x_root - d[2]) < 5 and abs(ev.y_root - d[3]) < 5:
            return True
        d[4] = True
        if self.bars.has_menu(d[0], d[1]):                               # a menu: into the menu bar or another menu, never into itself
            own = address(way(d[0]) + [d[1]])
            if self.opened and (self.opened[-1].url + "/").startswith(own + "/"):
                self.close_menus(len(way(d[0])))
            at = self.where(ev.x_root, ev.y_root, True)
        else:
            self.hover(ev.x_root, ev.y_root)
            at = self.where(ev.x_root, ev.y_root, False)
        self.show_mark(at)
        self.pointer(ev, "move" if self.mark and not ev.state & 4 else "copy" if self.mark else "remove")
        return True

    def pointer(self, ev, kind):
        import gi
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk
        if getattr(self, "shape", None) == kind:
            return
        self.shape = kind
        name = {"move": "dnd-move", "copy": "dnd-copy", "remove": "dnd-no-drop"}.get(kind)
        cur = Gdk.Cursor.new_from_name(ev.window.get_display(), name) if name else None
        w = ev.window
        while w is not None and w.get_window_type() == Gdk.WindowType.CHILD:
            w.set_cursor(cur)
            w = w.get_parent()
        if w is not None:
            w.set_cursor(cur)

    def released(self, _w, ev):
        d, self.drag = self.drag, None
        if not d or not d[4]:
            return True
        self.pointer(ev, None)
        at, copy = self.mark, bool(ev.state & 4)
        self.show_mark(None)
        if at is None:
            if not copy:
                self.bars.take(d[0], d[1])
                self.follow(d[0], d[1], -1)
                self.pick(None)
                self.fit(d[0])
            return True
        url, i, inside = at
        if inside:
            url = address(way(url) + [i])
            i = self.bars.get(url, False).getCount()
        open_ = self.opened[-1].url if self.opened else None
        new = self.bars.move(d[0], d[1], url, i, copy)
        if new is not None:
            if open_:
                self.close_menus()
                self.open_menu(new[0] if "#" in new[0] else open_)
                if self.opened:
                    self.settle(self.opened[-1].url)
            self.pick(new)
            self.fit(d[0], new[0])
        return True


class Opened:
    """one open menu: GTK's own menu, shown without its grabs, so that every click still goes to Customize.  libpaneless-officedlg.so knows it by its
    name and leaves its lines alone"""
    def __init__(self, owner, url, area):
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, GdkPixbuf, GObject, Gtk
        self.owner, self.url = owner, url
        bars, s = owner.bars, owner.bars.get(url, False)
        self.menu = m = Gtk.Menu()
        m.set_name("office-customize-menu")
        live = {}

        def look(menu):
            for r in menu.get_children():
                if r.find_property("accel"):
                    live.setdefault(r.get_property("text").replace("_", ""), (r.get_property("accel"), r.get_property("toggled")))
                if isinstance(r, Gtk.MenuItem) and r.get_submenu() is not None:
                    look(r.get_submenu())
        got = owner.menus()
        names = [c for c in got[0].get_children() if c.get_visible()] if got else []
        if way(url)[0] < len(names) and names[way(url)[0]].get_submenu() is not None:
            look(names[way(url)[0]].get_submenu())
        ds = [props(s.getByIndex(i)) for i in range(s.getCount())]
        pics = bars.picture([d["CommandURL"] for d in ds if d.get("CommandURL")])
        row = GObject.type_from_name("GtkModelMenuItem")
        for d in ds:
            if d.get("Type"):
                m.append(Gtk.SeparatorMenuItem())
                continue
            c, label = d["CommandURL"], d.get("Label") or bars.raw_label(d["CommandURL"])
            accel, ticked = live.get(words(label), ("", False))
            has = {"text": label.replace("_", "__").replace("~~", "\0").replace("~", "_").replace("\0", "~"), "accel": accel}
            if ticked:
                has.update({"action-role": 1, "toggled": True})
            if pics.get(c) and not d.get("Style", 0) & TEXT and d.get("ItemDescriptorContainer") is None:
                has["icon"] = GdkPixbuf.Pixbuf.new_from_file(pics[c])
            r = GObject.new(row, **{k.replace("-", "_"): v for k, v in has.items()})
            if d.get("ItemDescriptorContainer") is not None:
                r.set_submenu(Gtk.Menu())
            m.append(r)
        m.show_all()                                        # its lines; not itself
        m.show()
        top = self.top = m.get_toplevel()
        owner.top.get_group().add_window(top)               # where the grab is: no click reaches GTK's menu
        w, h = m.get_preferred_size()[1].width, m.get_preferred_size()[1].height
        if not ds:                                          # an empty menu: a small square, as in Office
            m.set_size_request(24, 24)
            w = h = 24
        x, y, aw, ah = area
        g = Gdk.Display.get_default().get_monitor_at_point(x, y).get_geometry()
        if len(way(url)) == 1:
            x, y = x, y + ah if y + ah + h <= g.y + g.height or y - h < g.y else y - h
        else:
            x, y = x + aw - 3 if x + aw - 3 + w <= g.x + g.width else x - w + 3, y - 3
        x, y = max(g.x, min(x, g.x + g.width - w)), max(g.y, min(y, g.y + g.height - h))
        top.resize(w, h)
        top.move(x, y)
        top.show()

    def rows(self):
        """[(number, x, y, w, h)] on the menu"""
        out = []
        o = self.menu.get_window().get_origin() if self.menu.get_window() else (0, 0)
        for i, r in enumerate(self.menu.get_children()):
            a, win = r.get_allocation(), r.get_window()
            if win is not None:
                p = win.get_origin()
                out.append((i, a.x + p[-2] - o[-2], a.y + p[-1] - o[-1], a.width, a.height))
        return out

    def close(self):
        self.top.hide()
        self.menu.destroy()


COMMANDS = (".uno:WordCountDialog", ".uno:InsertBreak", ".uno:InsertTable", ".uno:PageNumberWizard", ".uno:InsertDateField",
            ".uno:SearchDialog", "slot:5961", ".uno:GotoPage", ".uno:GotoPage?PanelessKey:bool=true",
            ".uno:FontDialog", ".uno:FontDialog?PanelessKey:bool=true", ".uno:ParagraphDialog", ".uno:AddDirect",
            ".uno:PageDialog", ".uno:PageFormatDialog", ".uno:DataSort")
COMMANDS += (".uno:FormatCellDialog", ".uno:RowHeight", ".uno:ColumnWidth", ".uno:AutoFormat")                         # paneless_excelcells.py; .uno:DesignerDialog is Word's, too
COMMANDS += (".uno:FormatColumns", ".uno:InsertSymbol", ".uno:BorderDialog", ".uno:DesignerDialog",            # paneless_wordformat.py
             ".uno:FormatDropcap", ".uno:InsertFootnoteDialog", ".uno:InsertBookmark", ".uno:ChangeCaseMenu", ".uno:InsertCaptionDialog", ".uno:InsertReferenceField",
             ".uno:TableDialog", ".uno:BulletsAndNumberingDialog", ".uno:InsertMultiIndex", ".uno:InsertEnvelope", ".uno:BackgroundMenu")                                                                    # paneless_wordmore.py
COMMANDS += (".uno:OutlineBullet", ".uno:PresentationLayout", ".uno:ThemeDialog", ".uno:FormatArea", ".uno:FormatLine", ".uno:TransformDialog", ".uno:TextAttributes")      # paneless_pptformat.py


# PowerPoint's boxes and its show (paneless_ppt.py, paneless_show.py)
SHOW_COMMANDS = (".uno:SlideChangeWindow", ".uno:CustomAnimation", ".uno:AnimationEffects", ".uno:PresentationDialog", ".uno:CustomShowDialog", ".uno:HeaderAndFooter", ".uno:InsertPageNumber",
                 ".uno:InsertDateAndTime", ".uno:InsertDateFieldVar", ".uno:InsertSlideField", ".uno:InsertTable", ".uno:SearchDialog", "slot:5961", ".uno:Print", ".uno:Presentation",
                 ".uno:PresentationCurrentSlide", ".uno:RehearseTimings", ".uno:ImportSlideFromFile", ".uno:InsertAVMedia", ".uno:HideSlide", ".uno:InsertPage", ".uno:InsertSlide", ".uno:Gallery",
                 ".uno:Sidebar*", ".uno:DesignerDialog", ".uno:ModifyPage", ".uno:MasterSlidesPanel")     # the last ones open LibreOffice's sidebar


class Instead(unohelper.Base, XDispatchProviderInterceptor, XInterceptorInfo):
    """.uno:ConfigureDialog of a document's window opens ours: it stands behind the last row of LibreOffice's own list of toolbars and in the
    menu of a toolbar's arrow, where no menu file of ours reaches.  In the same way commands of Word open Word 2000's boxes (paneless_word.py)"""
    def __init__(self, handler):
        self.handler, self.slave, self.master, self.off = handler, None, None, False

    def getInterceptedURLs(self):
        return (".uno:ConfigureDialog*",) + COMMANDS + tuple(c for c in SHOW_COMMANDS if c not in COMMANDS)

    def queryDispatch(self, url, target, flags):
        if url.Complete.startswith(".uno:ConfigureDialog") and not self.off:
            return self.handler
        real = self.slave.queryDispatch(url, target, flags) if self.slave is not None else None
        if (url.Complete in SHOW_COMMANDS or url.Complete.startswith(".uno:Sidebar")) and not self.off:
            try:
                from paneless_ppt import take as show_take
                mine = show_take(self.handler.ctx, self.handler.frame, url, real)
                if mine is not None:
                    return mine
            except Exception as e:
                log("powerpoint", type(e).__name__, e)
        if url.Complete in COMMANDS and not self.off:
            try:
                from paneless_word import take
                from paneless_pptformat import take as ppt_format
                return ppt_format(self.handler.ctx, self.handler.frame, url, take(self.handler.ctx, self.handler.frame, url, real))
            except Exception as e:
                log("word", type(e).__name__, e)
        return real

    def queryDispatches(self, requests):
        return tuple(self.queryDispatch(r.FeatureURL, r.FrameName, r.SearchFlags) for r in requests)

    def getSlaveDispatchProvider(self):
        return self.slave

    def setSlaveDispatchProvider(self, p):
        self.slave = p

    def getMasterDispatchProvider(self):
        return self.master

    def setMasterDispatchProvider(self, p):
        self.master = p


_frames = []                                    # [(frame, Instead)]


def free_delete(ctx):
    """Releases 18 to 20: a click on "Use the INS key for paste" gave its command to the Delete key.  Once for every user it is taken away from there;
    Word has no command on Delete itself"""
    ini = Ini()
    if ini.get("repairs", "delete", "no") == "yes":
        return
    ini.put("repairs", "delete", "yes")
    keys = ctx.ServiceManager.createInstanceWithContext("com.sun.star.ui.ModuleUIConfigurationManagerSupplier", ctx) \
        .getUIConfigurationManager(FACTORY["word"]).getShortCutManager()
    e = Keys.event((1286, 0))
    try:
        c = keys.getCommandByKeyEvent(e)
    except Exception:                                            # nothing there: as it should be
        return
    if c in (".uno:Paste", ".uno:InsertMode"):
        keys.removeKeyEvent(e)
        keys.store()


def watch(frame, handler):
    """once for every frame"""
    if not _frames:
        try:
            free_delete(handler.ctx)
        except Exception as e:
            log("customize", "delete key", type(e).__name__, e)
    for f, _ in _frames:
        if f == frame:
            return
    i = Instead(handler)
    frame.registerDispatchProviderInterceptor(i)
    try:
        from paneless_ppt import is_ppt, no_sidebar
        if is_ppt(frame):
            no_sidebar(handler.ctx, frame)
    except Exception as e:
        log("powerpoint", type(e).__name__, e)
    _frames.append((frame, i))
    del _frames[:-200]


def original(ctx, frame):
    """LibreOffice's own window, if ours cannot open"""
    mine = [i for f, i in _frames if f == frame]
    for i in mine:
        i.off = True
    try:
        ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.DispatchHelper", ctx).executeDispatch(frame, ".uno:ConfigureDialog", "", 0, ())
    finally:
        for i in mine:
            i.off = False


def autotext(ctx, frame, what):
    """an AutoText entry on a toolbar"""
    group, _, name = what.partition("&")
    box = ctx.ServiceManager.createInstanceWithContext("com.sun.star.text.AutoTextContainer", ctx)
    box.getByName(group).getByName(name).applyTo(frame.getController().getViewCursor())
