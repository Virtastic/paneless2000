# PowerPoint 2000's Insert menu and what else brings things in or out: Slides from Files (Slide Finder), Slides from Outline, Movies and Sounds, Record Sound,
# Action Buttons, Send To > Microsoft Word (Write-Up), Animation Preview, and the lines of its Window menu.
import base64
import os
import re
import tempfile
import time
import urllib.parse

import uno
import unohelper
from com.sun.star.beans import NamedValue, PropertyValue
from com.sun.star.datatransfer import XTransferable

from paneless_boxes import Step, props
from paneless_options import Settings, log, show
from paneless_word import Locked
from paneless_ppt import AN, PR, C, Pbox, PptAnimation, here, paneless_ini, picture, say, scale_slides, shapes, slide_title, slides, sorted_

MOVIES = "*.avi;*.mpg;*.mpeg;*.mpe;*.m1v;*.mov;*.wmv;*.asf;*.mp4;*.m4v;*.mkv;*.webm;*.ogv;*.gif"
MUSIC = "*.wav;*.mid;*.midi;*.rmi;*.aif;*.aiff;*.aifc;*.au;*.snd;*.mp3;*.m3u;*.wma;*.ogg;*.oga;*.opus;*.flac;*.m4a"


def pick(s, title, filters):
    """Office's own Open window; the address of the file, or None"""
    p = s.new("com.sun.star.ui.dialogs.FilePicker")
    p.setTitle(title)
    for name, what in filters:
        p.appendFilter(name, what)
    p.setCurrentFilter(filters[0][0])
    return p.getSelectedFiles()[0] if p.execute() == 1 else None


# ---- the clipboard is only borrowed

class Kept(unohelper.Base, XTransferable):
    """what stood in the clipboard, really copied"""
    def __init__(self, t):
        self.data, size = [], 0
        for f in t.getTransferDataFlavors():
            if f.MimeType.startswith(("text/", "image/", "application/x-openoffice", "application/rtf")) and size < 30 << 20:
                try:
                    d = t.getTransferData(f)
                    size += len(d.value if isinstance(d, uno.ByteSequence) else d)
                    self.data.append((f, d))
                except Exception:
                    pass

    def getTransferDataFlavors(self):
        return tuple(f for f, _d in self.data)

    def isDataFlavorSupported(self, flavor):
        return any(f.MimeType == flavor.MimeType for f, _d in self.data)

    def getTransferData(self, flavor):
        return next((d for f, d in self.data if f.MimeType == flavor.MimeType), None)


def clipboard(s):
    return s.new("com.sun.star.datatransfer.clipboard.SystemClipboard")


# ---- Slides from Files

class PptFinder(Pbox):
    kind = "PptFinder"
    other = None

    def values(self):
        if here(self.s) is None:
            raise RuntimeError("no slide")
        return {"values": {"file": ""}, "favorites": [f for f in paneless_ini().get("finder", "favorites", "").split("|") if f]}

    def close_other(self):
        if self.other is not None:
            try:
                self.other.close(True)
            except Exception as e:
                log("finder", type(e).__name__, e)
            self.other = None

    def closed(self):
        self.close_other()
        super().closed()

    def asked(self, m):
        if "favorites" in m:
            paneless_ini().put("finder", "favorites", "|".join(m["favorites"]))
        if "display" in m:
            return self.display(m["display"])
        if "picture" in m and self.other is not None:
            n = m["picture"]
            return {"picture": n, "data": picture(self.s, self.other.DrawPages.getByIndex(n), 160)}
        if "insert" in m and self.other is not None:
            try:
                self.insert(m["insert"])
            except Exception as e:
                log("finder", type(e).__name__, e)
                return {"say": "PowerPoint could not insert the slides."}
            return {"done": len(m["insert"])}
        return {}

    def display(self, path):
        self.close_other()
        path = os.path.expanduser(path)
        try:
            if os.path.isfile(path):
                self.other = self.s.new("com.sun.star.frame.Desktop").loadComponentFromURL(uno.systemPathToFileUrl(path), "_blank", 0, props(Hidden=True, ReadOnly=True, MacroExecutionMode=uno.Any("short", 0)))
        except Exception as e:
            log("finder", type(e).__name__, e)
        if self.other is not None and not self.other.supportsService("com.sun.star.presentation.PresentationDocument"):
            self.close_other()
        if self.other is None:
            return {"slides": [], "say": "PowerPoint can't open this file. Type the name of a presentation, or click Browse."}
        return {"slides": [slide_title(p, i + 1) for i, p in enumerate(slides(self.other))]}

    def insert(self, numbers):
        o, doc = self.other, self.doc
        a, b = o.DrawPages.getByIndex(0), doc.DrawPages.getByIndex(0)
        if (a.Width, a.Height) != (b.Width, b.Height):
            scale_slides(o, (b.Width, b.Height))
        kit, before = self.s.new("com.sun.star.awt.Toolkit"), doc.DrawPages.Count

        def go(f, c):
            self.s.new("com.sun.star.frame.DispatchHelper").executeDispatch(f, c, "", 0, ())
            kit.processEventsToIdle()                           # a change of view takes a few turns
        at = here(self.s).Number if sorted_(self.s) is None else None
        clip = clipboard(self.s)
        kept = Kept(clip.getContents())
        f = o.CurrentController.Frame
        go(f, ".uno:DiaMode")
        c = f.getController()
        uno.invoke(c, "select", (uno.Any("[]com.sun.star.drawing.XDrawPage", tuple(o.DrawPages.getByIndex(n) for n in numbers)),))
        kit.processEventsToIdle()
        go(f, ".uno:Copy")
        try:
            go(self.frame, ".uno:Paste")
        finally:
            if kept.data:
                clip.setContents(kept, None)
        n = doc.DrawPages.Count - before
        if n != len(numbers):
            raise RuntimeError("%d of %d slides came" % (n, len(numbers)))
        if at is not None:                                      # the last one that came is shown: the next ones come behind it
            self.s.ctrl.setCurrentPage(doc.DrawPages.getByIndex(at + n - 1))


# ---- Slides from Outline

def outline_lines(s, url):
    """[(level, text)]: level 0 = a title.  Word's headings, or the tabs at the beginning of a line"""
    d = s.new("com.sun.star.frame.Desktop").loadComponentFromURL(url, "_blank", 0, props(Hidden=True, ReadOnly=True, MacroExecutionMode=uno.Any("short", 0)))
    if d is None or not hasattr(d, "Text"):
        if d is not None:
            d.close(True)
        return []
    try:
        out, heads = [], False
        e = d.Text.createEnumeration()
        while e.hasMoreElements():
            p = e.nextElement()
            if not p.supportsService("com.sun.star.text.Paragraph") or not p.String.strip():
                continue
            t, level = p.String, p.OutlineLevel
            m = re.match(r"Heading (\d)$", p.ParaStyleName or "")
            level = level or (int(m[1]) if m else 0)
            heads = heads or level > 0
            out.append((level, len(t) - len(t.lstrip("\t")), " ".join(t.split())))
        if heads:
            return [(level - 1, t) for level, _tabs, t in out if level]
        return [(tabs, t) for _level, tabs, t in out]
    finally:
        d.close(True)


def from_outline(ctx, frame):
    s = Settings(ctx, frame, "powerpoint")
    url = pick(s, "Insert Outline", (("All Outlines", "*.txt;*.rtf;*.doc;*.docx;*.odt;*.wri;*.htm;*.html"), ("All Files", "*.*")))
    if not url:
        return
    try:
        lines = outline_lines(s, url)
    except Exception as e:
        log("outline", type(e).__name__, e)
        lines = []
    if not lines:
        say(s, "PowerPoint found no text in this file that could become slides.")
        return
    put_outline(s, lines)


def put_outline(s, lines):
    decks = []
    for level, t in lines:
        if level == 0 or not decks:
            decks.append((t, []))
        else:
            decks[-1][1].append((min(level - 1, 4), t))
    doc = s.doc
    p = here(s)
    at = p.Number if p is not None else doc.DrawPages.Count

    def forth():
        for i, (title, body) in enumerate(decks):
            q = doc.DrawPages.insertNewByIndex(at + i - 1)
            q.Layout = 1
            q.getByIndex(0).String = title
            if body:
                x = q.getByIndex(1)
                x.String = "\n".join(t for _l, t in body)
                e = x.createEnumeration()
                for level, _t in body:
                    e.nextElement().NumberingLevel = level

    def back():
        for i in reversed(range(len(decks))):
            doc.DrawPages.remove(doc.DrawPages.getByIndex(at + i))
    with Locked(doc):                                           # LibreOffice does not record new slides made in this way
        forth()
    doc.UndoManager.addUndoAction(Step("Slides from Outline", back, forth))
    doc.setModified(True)
    s.ctrl.setCurrentPage(doc.DrawPages.getByIndex(at))


# ---- Movies and Sounds

def tag(n, **k):
    n.UserData = tuple(NamedValue(a.replace("_", "-"), v) for a, v in k.items())
    return n


def on_click_only(s, sh):
    """the sound or movie waits for its click: LibreOffice would begin it with the slide.  Gives the nodes"""
    short = lambda t, x: uno.Any("short", C(PR + t + "." + x))
    par = lambda begin: _with(s.new(AN + "ParallelTimeContainer"), Begin=begin)

    def order(begin, what, name, kind):
        a, b, c, m = par(begin), par(0.0), par(0.0), s.new(AN + "Command")
        c.Fill = C(AN + "AnimationFill.HOLD")
        tag(c, node_type=short("EffectNodeType", kind), preset_id=name, preset_class=short("EffectPresetClass", "MEDIACALL"), group_id=0)
        _with(m, Command=short("EffectCommands", what), Target=sh, Begin=0.0, Duration=0.001)
        c.appendChild(m); b.appendChild(c); a.appendChild(b)
        return a
    e = uno.createUnoStruct(AN + "Event")
    e.Source, e.Trigger = sh, C(AN + "EventTrigger.ON_CLICK")
    seq = tag(s.new(AN + "SequenceTimeContainer"), node_type=short("EffectNodeType", "INTERACTIVE_SEQUENCE"))
    seq.appendChild(order(e, "TOGGLEPAUSE", "ooo-media-toggle-pause", "ON_CLICK"))
    return [order(0.0, "STOP", "ooo-media-stop", "WITH_PREVIOUS"), seq]


def _with(n, **k):
    for a, v in k.items():
        setattr(n, a, v)
    return n


def put_media(s, url, sound, auto, name=""):
    """the object on the slide, one line in the Undo list"""
    page = here(s)
    if page is None:
        return None
    before = page.Count
    um = s.doc.UndoManager
    um.enterUndoContext("Insert Sound" if sound else "Insert Movie")
    try:
        s.run(".uno:InsertAVMedia", URL=url, IsLink=False)
        if page.Count == before:
            return None
        sh = page.getByIndex(page.Count - 1)
        if sound:                                               # PowerPoint's sounds are a small picture in the middle of the slide
            z, p = sh.Size, sh.Position
            z.Width = z.Height = 1000
            p.X, p.Y = (page.Width - 1000) // 2, (page.Height - 1000) // 2
            sh.setSize(z); sh.setPosition(p)
        if name:
            sh.Name = name
        if not auto:
            root, nodes = page.AnimationNode, on_click_only(s, sh)
            forth = lambda: [root.appendChild(n) for n in nodes]
            forth()
            um.addUndoAction(Step("Play when clicked", lambda: [root.removeChild(n) for n in nodes], forth))
        return sh
    finally:
        um.leaveUndoContext()


def media(ctx, frame, sound):
    s = Settings(ctx, frame, "powerpoint")
    if here(s) is None:
        return
    kind = "Sound" if sound else "Movie"
    url = pick(s, "Insert " + kind, (("%s Files" % kind, MUSIC if sound else MOVIES), ("All Files", "*.*")))
    if not url:
        return
    if not sound and url.lower().endswith(".gif"):              # a moving picture goes on by itself, as in PowerPoint
        s.run(".uno:InsertGraphic", FileName=url)
        return
    a = say(s, "Do you want your %s to play automatically in the slide show? If not, it will play when you click it." % kind.lower(), "QUERYBOX", 4)
    if a in (2, 3) and put_media(s, url, sound, a == 2) is None:
        say(s, "PowerPoint cannot insert this file. Make sure that it is a %s that this computer can play." % kind.lower())


# ---- Insert ClipArt

MINE = "My Clips"


class PptClips(Pbox):
    """the pictures and sounds that come with LibreOffice, and what the user puts beside them; LibreOffice shows them in its sidebar only"""
    kind = "PptClips"
    start = "p"
    pages = "psm"                                               # Word and Excel lose sounds and films when they save: paneless_clips.py
    who = "PowerPoint"

    def values(self):
        self.shop, self.themes = self.s.new("com.sun.star.gallery.GalleryThemeProvider"), {}
        out = []
        for n in self.shop.ElementNames:
            t = self.theme(n)
            out += [x for x in (self.clip(n, t, i) for i in range(t.Count)) if x and x[0] in self.pages]
        return {"values": {"find": ""}, "clips": out, "start": self.start, "pages": self.pages}

    def theme(self, name):
        """held as long as the box is open: its clips die with it"""
        if name not in self.themes:
            self.themes[name] = self.shop.getByName(name)
        return self.themes[name]

    @staticmethod
    def clip(name, theme, i):
        try:
            x = theme.getByIndex(i)
            kind = x.GalleryItemType
            url = x.URL or ""
            end = "*." + url.rpartition(".")[2].lower()
            p = {1: "p", 3: "p"}.get(kind) or ("m" if kind == 2 and end in MOVIES.split(";") else "s" if kind == 2 else None)
            title = x.Title or urllib.parse.unquote(url.rpartition("/")[2]).rpartition(".")[0]
            title = re.sub(r"[-_]+", " ", title).strip()
            return p and [p, name, i, title[:1].upper() + title[1:]]
        except Exception as e:
            log("clip", type(e).__name__, e)

    def asked(self, m):
        if "thumb" in m:
            n, i = m["thumb"]
            return {"thumb": [n, i], "data": self.small(n, i)}
        if "insert" in m:
            kind, n, i, _title = m["insert"]
            x = self.theme(n).getByIndex(i)
            try:
                self.put(kind, x, m.get("auto"))
            except Exception as e:
                log("clip", type(e).__name__, e)
                return {"say": self.who + " cannot insert this clip."}
        if "import" in m:
            if not self.shop.hasByName(MINE):
                self.shop.insertNewByName(MINE)
                self.themes.pop(MINE, None)
            t = self.theme(MINE)
            n = t.Count
            t.insertURLByIndex(m["import"], n)
            got = self.clip(MINE, t, n) if t.Count > n else None
            if got is None or got[0] not in self.pages:
                if t.Count > n:
                    t.removeByIndex(n)
                return {"say": "This file cannot be added. Make sure that it is a picture%s." % (", sound, or movie that this computer can show or play" if "s" in self.pages else " that this computer can show")}
            return {"clips": [x for x in (self.clip(MINE, t, i) for i in range(t.Count)) if x and x[0] in self.pages], "theme": MINE}
        return {}

    def small(self, name, i):
        try:
            g = self.theme(name).getByIndex(i).Thumbnail
            if g is None:
                return ""
            with tempfile.TemporaryDirectory(dir=os.environ.get("XDG_RUNTIME_DIR")) as d:
                f = os.path.join(d, "clip.png")
                self.s.new("com.sun.star.graphic.GraphicProvider").storeGraphic(g, props(URL=uno.systemPathToFileUrl(f), MimeType="image/png"))
                with open(f, "rb") as p:
                    return base64.b64encode(p.read()).decode()
        except Exception as e:
            log("clip", type(e).__name__, e)
            return ""

    def put(self, kind, x, auto):
        if kind != "p":
            if put_media(self.s, x.URL, kind == "s", auto) is None:
                raise ValueError(x.URL)
        elif x.GalleryItemType == 1:
            self.s.run(".uno:InsertGraphic", FileName=x.URL)
        else:                                                   # a drawing: as a metafile, which is what PowerPoint's clip art is
            with tempfile.TemporaryDirectory(dir=os.environ.get("XDG_RUNTIME_DIR")) as d:
                f = uno.systemPathToFileUrl(os.path.join(d, "clip.emf"))
                self.s.new("com.sun.star.graphic.GraphicProvider").storeGraphic(x.Graphic, props(URL=f, MimeType="image/x-emf"))
                self.s.run(".uno:InsertGraphic", FileName=f)


class PptSoundClips(PptClips):
    start = "s"


class PptMovieClips(PptClips):
    start = "m"


class PptRecord(Pbox):
    """Record Sound: the window records, the slide gets the sound"""
    kind = "PptRecord"

    def values(self):
        if here(self.s) is None:
            raise RuntimeError("no slide")
        return {"values": {"name": "Recorded Sound"}}

    def done(self, v):
        try:
            put_media(self.s, uno.systemPathToFileUrl(v["file"]), True, False, v["name"])
        finally:
            try:
                os.remove(v["file"])
                os.rmdir(os.path.dirname(v["file"]))
            except OSError:
                pass


# ---- Action Buttons

BUTTONS = {"Custom": (189, None), "Home": (190, "FIRSTPAGE"), "Help": (191, None), "Information": (192, None), "Previous": (194, "PREVPAGE"), "Next": (193, "NEXTPAGE"),
           "Beginning": (196, "FIRSTPAGE"), "End": (195, "LASTPAGE"), "Return": (197, None), "Document": (198, None), "Sound": (199, None), "Movie": (200, None)}


def button(ctx, frame, name):
    """the button in the middle of the slide, and Action Settings for it"""
    s = Settings(ctx, frame, "powerpoint")
    page = here(s)
    if page is None or name not in BUTTONS:
        return
    kind, click = BUTTONS[name]
    doc = s.doc

    def work():
        sh = doc.createInstance("com.sun.star.drawing.CustomShape")
        page.add(sh)
        z, p = sh.Size, sh.Position
        z.Width = z.Height = 2540
        p.X, p.Y = (page.Width - 2540) // 2, (page.Height - 2540) // 2
        sh.setSize(z); sh.setPosition(p)
        g = PropertyValue()
        g.Name, g.Value = "Type", "mso-spt%d" % kind
        sh.CustomShapeGeometry = (g,)
        sh.FillColor = 0xD4D0C8
        sh.Name = "AutoShape %d" % page.Count
        if click:
            sh.OnClick = uno.Enum(PR + "ClickAction", click)
        return sh
    um = doc.UndoManager
    um.enterUndoContext("AutoShape")
    try:
        sh = work()
    finally:
        um.leaveUndoContext()
    s.ctrl.select(sh)
    s.run(".uno:AnimationEffects")


# ---- Send To > Microsoft Word

class PptWriteUp(Pbox):
    kind = "PptWriteUp"

    def values(self):
        return {"values": {"layout": "notesside", "link": "no"}}

    def done(self, v):
        write_up(self.s, v["layout"])


def write_up(s, layout, hidden=False):
    """layout: notesside, linesside, notesbelow, linesbelow, outline.  A new document of Word with the slides"""
    doc = s.doc
    d = s.new("com.sun.star.frame.Desktop").loadComponentFromURL("private:factory/swriter", "_blank", 0, props(Hidden=hidden))
    text, pages = d.Text, slides(doc)
    c = text.createTextCursor()
    if layout == "outline":
        first = True
        for i, p in enumerate(pages):
            rows = [("Heading 1", slide_title(p, i + 1))]
            for sh in shapes(p):
                if sh.ShapeType in (PR + "OutlinerShape", PR + "SubtitleShape") and not sh.IsEmptyPresentationObject:
                    e = sh.createEnumeration()
                    while e.hasMoreElements():
                        x = e.nextElement()
                        if x.String.strip():
                            rows.append(("Heading %d" % min(9, max(0, getattr(x, "NumberingLevel", 0) or 0) + 2), x.String))
            for style, t in rows:
                if not first:
                    text.insertControlCharacter(c, 0, False)
                first = False
                c.ParaStyleName = style
                text.insertString(c, t, False)
        return d
    notes = []
    for p in pages:
        n = next((sh for sh in shapes(p.NotesPage) if sh.ShapeType == PR + "NotesShape"), None)
        notes.append(n.String if n is not None and not n.IsEmptyPresentationObject else "")
    lines = "\n".join(["_" * 22] * 8)
    side = layout.endswith("side")
    graphics = s.new("com.sun.star.graphic.GraphicProvider")

    def photo(at, cell, p, w):
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            f.write(base64.b64decode(picture(s, p, 640)))
            f.flush()
            g = d.createInstance("com.sun.star.text.TextGraphicObject")
            g.Graphic = graphics.queryGraphic(props(URL=uno.systemPathToFileUrl(f.name)))
        g.AnchorType = uno.Enum("com.sun.star.text.TextContentAnchorType", "AS_CHARACTER")
        g.Width, g.Height = w, round(w * p.Height / p.Width)
        cell.insertTextContent(at, g, False)
    if side:
        t = d.createInstance("com.sun.star.text.TextTable")
        t.initialize(len(pages), 3)
        text.insertTextContent(c, t, False)
        sep = t.TableColumnSeparators
        full = t.TableColumnRelativeSum
        sep[0].Position, sep[1].Position = round(full * .14), round(full * .57)
        t.TableColumnSeparators = sep
        for i, p in enumerate(pages):
            for k in range(3):                                  # LibreOffice gives the first row the look of a heading
                t.getCellByPosition(k, i).createTextCursor().ParaStyleName = "Table Contents"
            t.getCellByPosition(0, i).String = "Slide %d" % (i + 1)
            cell = t.getCellByPosition(1, i)
            photo(cell.createTextCursor(), cell, p, 6200)
            t.getCellByPosition(2, i).String = notes[i] if layout == "notesside" else lines
    else:
        for i, p in enumerate(pages):
            if i:
                text.insertControlCharacter(c, 0, False)
                c.BreakType = uno.Enum("com.sun.star.style.BreakType", "PAGE_BEFORE")
            text.insertString(c, "Slide %d" % (i + 1), False)
            text.insertControlCharacter(c, 0, False)
            if i:
                c.BreakType = uno.Enum("com.sun.star.style.BreakType", "NONE")
            photo(c, text, p, 14000)
            text.insertControlCharacter(c, 0, False)
            text.insertString(c, notes[i] if layout == "notesbelow" else "\n".join(["_" * 60] * 12), False)
    d.getCurrentController().getViewCursor().gotoStart(False)
    return d


# ---- Animation Preview

class PptPreview(PptAnimation):
    kind = "PptPreview"

    def done(self, _v):
        pass


# ---- Window > Arrange All, Cascade

def windows(ctx, how):
    """Arrange All: side by side; Cascade: one behind the other"""
    from gi.repository import Gdk, GLib, Gtk
    big = Gdk.WindowState.MAXIMIZED
    tops = [w for w in Gtk.Window.list_toplevels() if w.get_mapped() and w.get_window_type() == Gtk.WindowType.TOPLEVEL and w.get_decorated() and w.get_transient_for() is None
            and not (w.get_window().get_state() & Gdk.WindowState.ICONIFIED)]
    if not tops:
        return
    tops.sort(key=lambda w: not w.is_active())
    r = Gdk.Display.get_default().get_monitor_at_window(tops[0].get_window()).get_workarea()
    n = len(tops)
    for w in tops:
        w.unmaximize()
    left, spots = [20], []

    def place():
        here_ = [w for w in tops if w.get_window() is not None]
        left[0] -= 1
        if left[0] and any(w.get_window().get_state() & big for w in here_):     # the window manager is not done yet
            return True
        for i, w in enumerate(tops):
            if w not in here_:
                continue
            g = w.get_window()
            e, o = g.get_frame_extents(), g.get_origin()
            fx, fy = 2 * max(0, o.x - e.x), max(0, e.height - g.get_height())
            if how == "Arrange":
                x, y, a, b = r.x + r.width * i // n, r.y, r.width // n, r.height
            else:
                k = 22 * (n - 1 - i)
                x, y, a, b = r.x + k, r.y + k, r.width * 3 // 4, r.height * 3 // 4
            w.resize(max(300, a - fx), max(200, b - fy))
            spots.append((w, x, y))
        left[0] = 12
        GLib.timeout_add(150, move)
        return False

    def move():                                                 # a window that is still as big as the screen is not let go anywhere: again until all stand right
        left[0] -= 1
        wrong = False
        for w, x, y in spots[::-1]:
            g = w.get_window()
            if g is None:
                continue
            e, o = g.get_frame_extents(), g.get_origin()
            if (e.x, e.y) != (x, y):
                w.move(x + o.x - e.x, y + o.y - e.y)            # Office's windows are placed by what is inside the frame
                wrong = True
            if left[0] == 11:
                w.present_with_time(Gdk.CURRENT_TIME)
        return wrong and left[0] > 0
    GLib.timeout_add(100, place)


# ---- the names in the menus

def command(ctx, frame, name):
    if name in ("Movie", "Sound"):
        media(ctx, frame, name == "Sound")
    elif name == "Record":
        show(ctx, frame, "powerpoint", PptRecord)
    elif name == "Finder":
        show(ctx, frame, "powerpoint", PptFinder)
    elif name in CLIPS:
        show(ctx, frame, "powerpoint", CLIPS[name])
    elif name == "Outline":
        from_outline(ctx, frame)
    elif name == "WriteUp":
        show(ctx, frame, "powerpoint", PptWriteUp)
    elif name == "Preview":
        show(ctx, frame, "powerpoint", PptPreview)
    elif name.startswith("Button="):
        button(ctx, frame, name[7:])
    elif name in ("Arrange", "Cascade"):
        windows(ctx, name)


CLIPS = {"Clips": PptClips, "SoundClips": PptSoundClips, "MovieClips": PptMovieClips}


NEEDS_SLIDE = ("Clips", "SoundClips", "MovieClips", "Movie", "Sound", "Record", "Finder", "Outline", "Preview")


def state(ctx, frame, name):
    if name in NEEDS_SLIDE or name.startswith("Button="):
        s = Settings(ctx, frame, "powerpoint")
        return here(s) is not None and (name == "Preview" or not s.doc.isReadonly()), None
    return True, None
