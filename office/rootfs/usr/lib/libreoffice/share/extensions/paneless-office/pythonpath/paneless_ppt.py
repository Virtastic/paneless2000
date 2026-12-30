# PowerPoint 2000's boxes of the menus File, Edit, View, Insert and Slide Show: Office's side.  The windows are in
# /usr/lib/paneless/office-options/showboxes.py; a running show is paneless_show.py's.
import base64
import glob
import os
import re
import subprocess
import tempfile
import time

import uno
import unohelper
from com.sun.star.awt import Size
from com.sun.star.beans import NamedValue
from com.sun.star.frame import XDispatch

import paneless_options
from paneless_boxes import Box, Step, props
from paneless_options import Settings, log, show
from paneless_word import PLAIN, Locked, Taken, _Can

C = uno.getConstantByName
AN, PR = "com.sun.star.animations.", "com.sun.star.presentation."
MEDIA, SOUNDS, GALLERY = "/usr/share/paneless/media", "/usr/share/paneless/media/office", "/usr/lib/libreoffice/share/gallery/sounds"
MM100 = 2540


# ---- slides, objects, pictures

def slides(doc):
    return [doc.DrawPages.getByIndex(i) for i in range(doc.DrawPages.Count)]


def sorted_(s):
    """the marked slides of the Slide Sorter; None in another view"""
    try:
        s.ctrl.CurrentPage
        return None
    except Exception:
        sel = s.ctrl.getSelection()
        return sorted((p for p in sel if hasattr(p, "Number")), key=lambda p: p.Number) if isinstance(sel, tuple) else []


def here(s):
    """the slide that is shown, or None (a master, the handout)"""
    marked_ = sorted_(s)
    if marked_ is not None:
        return marked_[0] if marked_ else None
    try:
        p = s.ctrl.CurrentPage
        n = p.Number - 1
        return p if 0 <= n < s.doc.DrawPages.Count and s.doc.DrawPages.getByIndex(n) == p else None
    except Exception:
        return None


def chosen_slides(s):
    """the marked slides of the Slide Sorter, else the one that is shown"""
    many = sorted_(s)
    if many is not None:
        return many
    p = here(s)
    return [p] if p is not None else []


def shapes(page):
    return [page.getByIndex(i) for i in range(page.Count)]


def empty(sh):
    try:
        return bool(sh.IsEmptyPresentationObject)
    except Exception:
        return False


def slide_title(page, n):
    for sh in shapes(page):
        if sh.ShapeType == PR + "TitleTextShape" and not empty(sh) and sh.String.strip():
            return " ".join(sh.String.split())
    return "Slide %d" % n


KIND = (("TitleTextShape", "Title"), ("SubtitleShape", "Text"), ("OutlinerShape", "Text"), ("NotesShape", "Text"), ("GraphicObjectShape", "Picture"), ("OLE2Shape", "Object"), ("ChartShape", "Chart"),
        ("TableShape", "Table"), ("MediaShape", "Media"), ("GroupShape", "Group"), ("ConnectorShape", "Line"), ("LineShape", "Line"), ("TextShape", "Text Box"), ("RectangleShape", "Rectangle"),
        ("EllipseShape", "Oval"), ("CustomShape", "AutoShape"))


def object_name(sh, n):
    if sh.Name:
        return sh.Name
    t = sh.ShapeType.rpartition(".")[2]
    k = next((name for part, name in KIND if t.endswith(part)), "Freeform")
    if k == "AutoShape":
        try:
            g = {p.Name: p.Value for p in sh.CustomShapeGeometry}.get("Type", "")
            k = {"rectangle": "Rectangle", "ellipse": "Oval"}.get(g, k)
        except Exception:
            pass
    return "%s %d" % (k, n)


def png(s, what, w):
    """a slide as a picture, w pixels wide"""
    page = what if hasattr(what, "Width") else None
    h = round(w * page.Height / page.Width) if page is not None else w
    with tempfile.TemporaryDirectory(dir=os.environ.get("XDG_RUNTIME_DIR")) as d:
        f = os.path.join(d, "slide.png")
        e = s.new("com.sun.star.drawing.GraphicExportFilter")
        e.setSourceDocument(what)
        e.filter(props(URL=uno.systemPathToFileUrl(f), MediaType="image/png", FilterData=uno.Any("[]com.sun.star.beans.PropertyValue", props(PixelWidth=w, PixelHeight=h))))
        with open(f, "rb") as p:
            return base64.b64encode(p.read()).decode()


def picture(s, page, w=296, without=()):
    try:
        if not without:
            return png(s, page, w)
        doc, was, seen = s.doc, s.doc.isModified(), []
        with Locked(doc):
            try:
                for sh in without:
                    seen.append((sh, sh.Visible))
                    sh.Visible = False
                return png(s, page, w)
            finally:
                for sh, v in seen:
                    sh.Visible = v
                doc.setModified(was)
    except Exception as e:
        log("slide picture", type(e).__name__, e)
        return ""


# ---- sounds

NAMES = (("Applause", "applause"), ("Breaking Glass", "glasses"), ("Camera", "camera"), ("Cash Register", "cashregister"), ("Chime", "chime"), ("Clapping", "clapping"), ("Drive By", "driveby"),
         ("Drum Roll", "drumroll"), ("Explosion", "explos"), ("Gunshot", "gunshot"), ("Laser", "laser"), ("Ricochet", "ricochet"), ("Screeching Brakes", "brakes"), ("Slide Projector", "projector"),
         ("Typewriter", "typewriter"), ("Whoosh", "whoosh"))


def sound_list(now=()):
    """[address, name]: PowerPoint's sounds that are there, and those the presentation has"""
    out = []
    for name, f in NAMES:
        p = next((p for d in (SOUNDS, GALLERY) for p in (os.path.join(d, f + ".wav"),) if os.path.isfile(p)), None)
        if p:
            out.append([uno.systemPathToFileUrl(p), name])
    have = {u for u, _ in out}
    for u in now:
        if isinstance(u, str) and u and u != "stop" and u not in have:
            out.append([u, sound_name(u)])
            have.add(u)
    return [["", "[No Sound]"], ["stop", "[Stop Previous Sound]"]] + out + [["other", "Other Sound..."]]


def sound_name(url):
    n = re.sub(r"\.wav$", "", url.rpartition("/")[2], flags=re.I)
    try:
        n = os.path.splitext(os.path.basename(uno.fileUrlToSystemPath(url)))[0]
    except Exception:
        pass
    return dict((f, name) for name, f in NAMES).get(n, n)


_player = []


def play(url):
    """lets a chosen sound be heard once"""
    try:
        for p in _player:
            if p.poll() is None:
                p.terminate()
        del _player[:]
        f = uno.fileUrlToSystemPath(url)
        if os.path.isfile(f):
            _player.append(subprocess.Popen(["pw-play", f] if os.path.exists("/usr/bin/pw-play") else ["paplay", f], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    except Exception as e:
        log("sound", type(e).__name__, e)


# ---- properties with one line in the Undo list: LibreOffice records none for a slide's own properties

def put_all(rows):
    for o, vals in rows:
        for k, v in vals.items():
            o.setPropertyValue(k, v)


def change(doc, title, rows):
    """rows = [(slide, {property: value})]"""
    back = [(o, {k: o.getPropertyValue(k) for k in vals}) for o, vals in rows]
    if all(b == v for (_o, b), (_p, v) in zip(back, rows)):
        return False
    with Locked(doc):
        put_all(rows)
    doc.UndoManager.addUndoAction(Step(title, lambda: put_all(back), lambda: put_all(rows)))
    doc.setModified(True)
    return True


class Pbox(Box):
    """a box of PowerPoint; what every one of them can be asked for"""
    def asked(self, what):
        if "play" in what:
            play(what["play"])
        if "slide" in what:
            return {"slide": what["slide"], "picture": picture(self.s, slides(self.doc)[what["slide"]], 192)}
        return {}

    def answer(self, m):
        if "ask" in m:
            r = self.asked(m["ask"])
            if r:
                self.tell(r)
        else:
            super().answer(m)


# ---- Slide Transition

def _t(kind, sub="DEFAULT", forward=True, color=None):
    return kind, sub, forward, color


WIPES = {"down": ("TOPTOBOTTOM", True), "up": ("TOPTOBOTTOM", False), "right": ("LEFTTORIGHT", True), "left": ("LEFTTORIGHT", False)}
SLIDE = {"down": "FROMTOP", "up": "FROMBOTTOM", "left": "FROMRIGHT", "right": "FROMLEFT", "leftdown": "FROMTOPRIGHT", "leftup": "FROMBOTTOMRIGHT", "rightdown": "FROMTOPLEFT", "rightup": "FROMBOTTOMLEFT"}
TRANSITIONS = {
    "blinds h": _t("BLINDSWIPE", "HORIZONTAL"), "blinds v": _t("BLINDSWIPE", "VERTICAL"), "box in": _t("IRISWIPE", "RECTANGLE", False), "box out": _t("IRISWIPE", "RECTANGLE"),
    "checker across": _t("CHECKERBOARDWIPE", "ACROSS"), "checker down": _t("CHECKERBOARDWIPE", "DOWN"), "cutblack": _t("BARWIPE", "FADEOVERCOLOR", True, 0), "dissolve": _t("DISSOLVE"),
    "fadeblack": _t("FADE", "FADEOVERCOLOR", True, 0), "bars h": _t("RANDOMBARWIPE", "HORIZONTAL"), "bars v": _t("RANDOMBARWIPE", "VERTICAL"),
    "split hin": _t("BARNDOORWIPE", "HORIZONTAL", False), "split hout": _t("BARNDOORWIPE", "HORIZONTAL"), "split vin": _t("BARNDOORWIPE", "VERTICAL", False), "split vout": _t("BARNDOORWIPE", "VERTICAL"),
    "strips leftdown": _t("WATERFALLWIPE", "HORIZONTALRIGHT"), "strips leftup": _t("WATERFALLWIPE", "HORIZONTALLEFT", False), "strips rightdown": _t("WATERFALLWIPE", "HORIZONTALLEFT"),
    "strips rightup": _t("WATERFALLWIPE", "HORIZONTALRIGHT", False), "random": _t("RANDOM")}
for _k, _v in SLIDE.items():
    TRANSITIONS["cover " + _k], TRANSITIONS["uncover " + _k] = _t("SLIDEWIPE", _v), _t("SLIDEWIPE", _v, False)
for _k, (_v, _f) in WIPES.items():
    TRANSITIONS["wipe " + _k] = _t("BARWIPE", _v, _f)
CUT = "paneless:cut"                                          # Cut looks like no transition at all; LibreOffice has no name for it


def marked(page):
    try:
        return page.UserDefinedAttributes.hasByName(CUT)
    except Exception:
        return False


def transition(page):
    """PowerPoint's name for a slide's transition; "other" if it has none"""
    t = page.TransitionType
    if not t:
        return "cut" if marked(page) else ""
    now = t, page.TransitionSubtype, bool(page.TransitionDirection)
    near = ""
    for k, (kind, sub, fwd, color) in TRANSITIONS.items():
        if t != C(AN + "TransitionType." + kind):
            continue
        if kind in ("RANDOM", "DISSOLVE") or now[1:] == (C(AN + "TransitionSubType." + sub), fwd) and (color is None or page.TransitionFadeColor == color):
            return k
        near = near or "other"
    return "other"


def transition_props(key):
    if key in ("", "cut"):
        return {"TransitionType": uno.Any("short", 0), "TransitionSubtype": uno.Any("short", 0)}
    kind, sub, fwd, color = TRANSITIONS[key]
    out = {"TransitionType": uno.Any("short", C(AN + "TransitionType." + kind)), "TransitionSubtype": uno.Any("short", C(AN + "TransitionSubType." + sub)), "TransitionDirection": fwd}
    if color is not None:
        out["TransitionFadeColor"] = color
    return out


def plain(v):
    return v.value if isinstance(v, uno.Any) else v


SECONDS = {"SLOW": 1.0, "MEDIUM": .75, "FAST": .5}              # what a .ppt file's slow, medium and fast are for LibreOffice


def speed(p):
    d = p.TransitionDuration
    return "FAST" if d < .62 else "MEDIUM" if d < .88 or p.Speed.value == "MEDIUM" else "SLOW"


class PptTransition(Pbox):
    kind = "PptTransition"

    def values(self):
        self.pages = chosen_slides(self.s)
        if not self.pages:
            raise RuntimeError("no slide")
        rows = []
        for p in self.pages:
            snd = p.Sound
            rows.append({"effect": transition(p), "speed": speed(p) if p.TransitionType else "FAST", "auto": p.Change == 1, "after": "%02d:%02d" % divmod(int(round(p.HighResDuration)), 60) if p.Change == 1 else "",
                         "sound": snd if isinstance(snd, str) else "stop" if snd else "", "loop": bool(p.LoopSound)})
        v = {k: rows[0][k] if all(r[k] == rows[0][k] for r in rows) else None for k in rows[0]}
        if v["after"] is None:
            v["after"] = ""
        if v["effect"] == "other":                              # one of LibreOffice's own: its box shows it
            v["effect"] = None
        return {"values": v, "sounds": sound_list([r["sound"] for r in rows])}

    def done(self, v):
        every = v["all"]
        keys = [k for k in ("effect", "speed", "auto", "after", "sound", "loop") if v[k] is not None and (every or k in v["changed"])]
        if not keys:
            return
        new = {}
        if "effect" in keys:
            new.update(transition_props(v["effect"]))
            keys.append("speed")
        if "speed" in keys and v["speed"]:
            new["TransitionDuration"] = SECONDS[v["speed"]]
        if "auto" in keys or "after" in keys:
            new["Change"] = 1 if v["auto"] else 0
            if v["auto"]:
                new["HighResDuration"] = float(v["after"])
        if "sound" in keys:
            new["Sound"] = True if v["sound"] == "stop" else v["sound"]
        if "loop" in keys or "sound" in keys:
            new["LoopSound"] = bool(v["loop"]) and v["sound"] not in ("", "stop")
        pages = slides(self.doc) if every else self.pages
        put(self.doc, "Slide Transition", pages, new, v["effect"] == "cut" if "effect" in keys else None)


def put(doc, title, pages, new, cut=None):
    """properties of slides, with one line of the Undo list"""
    names = list(new)

    def state():
        return [({k: p.getPropertyValue(k) for k in names}, marked(p)) for p in pages]

    def give(rows):
        for p, (vals, m) in zip(pages, rows):
            for k, x in vals.items():
                if k == "Sound" and x is None:
                    x = ""
                uno.invoke(p, "setPropertyValue", (k, uno.Any("short", x) if k in ("TransitionType", "TransitionSubtype") else x))
            if m != marked(p):
                a = p.UserDefinedAttributes
                if m:
                    d = uno.createUnoStruct("com.sun.star.xml.AttributeData")
                    d.Type, d.Value = "CDATA", "1"
                    a.insertByName(CUT, d)
                else:
                    a.removeByName(CUT)
                p.UserDefinedAttributes = a
    before = state()
    after = [(dict({k: plain(x) for k, x in new.items()}), m if cut is None else cut) for _v, m in before]
    if before == after:
        return
    with Locked(doc):
        give(after)
    doc.UndoManager.addUndoAction(Step(title, lambda: give(before), lambda: give(after)))
    doc.setModified(True)


# ---- Custom Animation

_same = lambda *k: {x: x for x in k}
FROM = {"bottom": "from-bottom", "left": "from-left", "right": "from-right", "top": "from-top"}
PRESETS = {                                                 # PowerPoint's effect: (LibreOffice's, {direction: sub-type})
    "appear": ("appear", {}), "fly": ("fly-in", dict(FROM, bottomleft="from-bottom-left", bottomright="from-bottom-right", topleft="from-top-left", topright="from-top-right")),
    "blinds": ("venetian-blinds", {"h": "horizontal", "v": "vertical"}), "box": ("box", _same("in", "out")), "checker": ("checkerboard", {"across": "across", "down": "downward"}),
    "crawl": ("fly-in-slow", FROM), "dissolve": ("dissolve-in", {}), "flash": ("flash-once", {}), "peek": ("peek-in", FROM), "bars": ("random-bars", {"h": "horizontal", "v": "vertical"}),
    "spiral": ("spiral-in", {}), "split": ("split", {"hin": "horizontal-in", "hout": "horizontal-out", "vin": "vertical-in", "vout": "vertical-out"}),
    "stretch": ("stretchy", dict(FROM, across="across")), "strips": ("diagonal-squares", {"leftdown": "right-to-bottom", "leftup": "right-to-top", "rightdown": "left-to-bottom", "rightup": "left-to-top"}),
    "swivel": ("swivel", {}), "wipe": ("wipe", {"down": "from-top", "up": "from-bottom", "right": "from-left", "left": "from-right"}),
    "zoom": ("zoom", {"in": "in", "incenter": "in-from-screen-center", "inslightly": "in-slightly", "out": "out", "outbottom": "out-from-screen-center", "outslightly": "out-slightly"}),
    "random": ("random", {})}
FLASH = {"fast": .3, "medium": .75, "slow": 1.5}
HEAD = "ooo-entrance-"
_cache = {}


def node_kids(n):
    try:
        e = n.createEnumeration()
    except Exception:
        return []
    out = []
    while e.hasMoreElements():
        out.append(e.nextElement())
    return out


def data(n):
    return {u.Name: u.Value for u in n.UserData}


def put_data(n, d):
    out = []
    for k, v in d.items():
        x = NamedValue()
        x.Name, x.Value = k, v
        out.append(x)
    n.UserData = tuple(out)


def load_presets(ctx):
    """LibreOffice's own descriptions of the effects: {(name, sub-type): node}"""
    if _cache:
        return _cache
    new = lambda n: ctx.ServiceManager.createInstanceWithContext(n, ctx)
    imp = new("com.sun.star.comp.Xmloff.AnimationsImport")
    src = uno.createUnoStruct("com.sun.star.xml.sax.InputSource")
    base = new("com.sun.star.util.PathSubstitution").substituteVariables("$(inst)/share/config/soffice.cfg/simpress/effects.xml", True)
    src.aInputStream = new("com.sun.star.ucb.SimpleFileAccess").openFileRead(base)
    imp.parseStream(src)
    m = new("com.sun.star.reflection.CoreReflection").forName(AN + "XAnimationNodeSupplier").getMethod("getAnimationNode")
    stack = [m.invoke(imp, ())[0]]
    while stack:
        n = stack.pop()
        d = data(n)
        if d.get("preset-id", "").startswith(HEAD):
            _cache[d["preset-id"][len(HEAD):], d.get("preset-sub-type", "")] = n
        else:
            stack += node_kids(n)
    return _cache


class Unknown(Exception):
    """an animation PowerPoint 2000 does not have"""


TYPES = {k: C(AN + "AnimationNodeType." + k) for k in ("PAR", "SEQ", "ITERATE", "ANIMATE", "SET", "ANIMATECOLOR", "TRANSITIONFILTER", "AUDIO", "COMMAND")}
CLICK, WITH, NEXT, MAIN = (C(PR + "EffectNodeType." + k) for k in ("ON_CLICK", "WITH_PREVIOUS", "AFTER_PREVIOUS", "MAIN_SEQUENCE"))


def main_sequence(page):
    root = page.AnimationNode
    for n in node_kids(root):
        if data(n).get("node-type") == MAIN:
            return root, n
    return root, None


def target(e):
    """(shape, number of the paragraph or None) of an effect"""
    t = None
    if e.Type == TYPES["ITERATE"]:
        t = e.Target
    if t is None:
        for k in node_kids(e):
            try:
                t = k.Target
            except AttributeError:
                continue
            if t is not None:
                break
    if t is None:
        return None, None
    if hasattr(t, "Paragraph"):
        return t.Shape, t.Paragraph
    return t, None


def length(e):
    m = 0.0
    for k in node_kids(e):
        b = k.Begin if isinstance(k.Begin, (int, float)) else 0
        d = k.Duration if isinstance(k.Duration, (int, float)) else 0
        r = k.RepeatCount if isinstance(k.RepeatCount, (int, float)) and k.RepeatCount else 1
        if d < 1e6 and k.Type not in (TYPES["AUDIO"], TYPES["COMMAND"]):
            m = max(m, b + d * r)
    return m


NAME_OF = {(p, s): (k, w) for k, (p, ways) in PRESETS.items() for w, s in (ways.items() or [("", "")])}


def levels(sh):
    """the outline levels of a shape's paragraphs, None for an empty one"""
    out = []
    try:
        e = sh.createEnumeration()
    except Exception:
        return out
    while e.hasMoreElements():
        p = e.nextElement()
        out.append(max(0, p.NumberingLevel) if p.String.strip() else None)
    return out


def read_effects(page):
    """[(shape, values)] in the order of the show, in PowerPoint 2000's words"""
    root, main = main_sequence(page)
    if len(node_kids(root)) > (1 if main is not None else 0):
        if any(node_kids(n) for n in node_kids(root) if main is None or n != main):
            raise Unknown("an animation that a click on an object starts")
    out, nodes, later = [], [], []
    for click in node_kids(main) if main is not None else []:
        for par in node_kids(click):
            for e in node_kids(par):
                d = data(e)
                if "master-element" in d:
                    later.append((d["master-element"], e, click))
                    continue
                if "preset-id" not in d and not d:
                    raise Unknown("no preset")
                name = d.get("preset-id", "")
                if d.get("preset-class") != C(PR + "EffectPresetClass.ENTRANCE") or not name.startswith(HEAD):
                    raise Unknown(name)
                name, sub = name[len(HEAD):], d.get("preset-sub-type", "")
                kind = NAME_OF.get((name, sub)) or NAME_OF.get((name, "")) or (("swivel", "") if name == "swivel" else None)
                if kind is None:
                    raise Unknown(name + " " + sub)
                sh, para = target(e)
                if sh is None:
                    if name == "random":
                        raise Unknown("random without an object")
                    continue
                v = {"effect": kind[0], "way": kind[1], "sound": "", "after": "none", "intro": 0, "group": 0, "shape": False, "reverse": False,
                     "start": "click" if d.get("node-type") == CLICK else "auto", "secs": e.Begin if isinstance(e.Begin, (int, float)) else 0}
                if kind[0] == "flash":
                    n = length(e)
                    v["way"] = min(FLASH, key=lambda k: abs(FLASH[k] - n))
                if e.Type == TYPES["ITERATE"]:
                    v["intro"] = {1: 1, 2: 2}.get(e.IterateType, 0)
                for k in node_kids(e):
                    if k.Type == TYPES["AUDIO"] and isinstance(k.Source, str):
                        v["sound"] = k.Source
                    elif k.Type == TYPES["COMMAND"] and k.Command == C(PR + "EffectCommands.STOPAUDIO"):
                        v["sound"] = "stop"
                nodes.append((e, click, len(out)))
                out.append([sh, para, v, d.get("node-type"), e.SubItem if e.Type == TYPES["ITERATE"] else 0])
    for master, e, click in later:
        at = next(((i, c) for n, c, i in nodes if n == master), None)
        if at is None:
            continue
        name = (e.AttributeName or "").lower()
        out[at[0]][2]["after"] = e.To if "color" in name and isinstance(e.To, int) else "hide" if click == at[1] else "next"
    # the paragraphs of one text, one after another, are one line of the box
    grouped = []
    for sh, para, v, node, sub in out:
        last = grouped[-1] if grouped else None
        if last and last[0] == sh and para is not None:
            last[1].append((para, node))
            last[2]["sound"] = last[2]["sound"] or v["sound"]
            continue
        if any(g[0] == sh for g in grouped):
            raise Unknown("an object with two effects")
        grouped.append((sh, [(para, node)], v))
    res = []
    for sh, paras, v in grouped:
        ps = [p for p in paras if p[0] is not None]
        if ps:
            lv = levels(sh)
            v["shape"] = len(ps) < len(paras)
            v["reverse"] = len(ps) > 1 and ps[0][0] > ps[-1][0] and ps[-1][0] == min(p for p, _ in ps)
            steps = [lv[p] or 0 for p, n in ps[1:] if n != WITH and p < len(lv)] + [0]
            v["group"] = min(5, max(steps) + 1)
        res.append((sh, v))
    return res


class Builder:
    """makes LibreOffice's timing tree from PowerPoint's values"""
    def __init__(self, ctx):
        self.ctx, self.presets = ctx, load_presets(ctx)

    def new(self, name):
        return self.ctx.ServiceManager.createInstanceWithContext(AN + name, self.ctx)

    def paragraph(self, sh, n):
        t = uno.createUnoStruct(PR + "ParagraphTarget")
        t.Shape, t.Paragraph = sh, n
        return t

    def effect(self, v, sh, para, sub, node, delay, count):
        import random
        kind, ways = PRESETS[v["effect"]]
        if v["effect"] == "random":                             # drawn now: LibreOffice's own "random" does the same when it is chosen
            k = random.choice([k for k in PRESETS if k not in ("random", "appear", "flash")])
            kind, ways = PRESETS[k]
            s = random.choice(list(ways.values())) if ways else ""
        else:
            s = ways.get(v["way"], next(iter(ways.values()), ""))
        src = self.presets.get((kind, s)) or next(n for (k, _s), n in self.presets.items() if k == kind)
        e = src.createClone()
        d = data(e)
        t = sh if para is None else self.paragraph(sh, para)
        intro = v["intro"] if para is not None or sub != C(PR + "ShapeAnimationSubType.ONLY_BACKGROUND") else 0
        if intro or sub:
            it = self.new("IterateContainer")
            for k in node_kids(e):
                e.removeChild(k)
                it.appendChild(k)
            it.Fill, it.Duration, it.Acceleration, it.Decelerate = e.Fill, e.Duration, e.Acceleration, e.Decelerate
            it.Target, it.SubItem = uno.Any(t.typeName if hasattr(t, "typeName") else "com.sun.star.drawing.XShape", t) if False else t, sub
            it.IterateType = C(PR + "TextAnimationType." + ("BY_WORD" if intro == 1 else "BY_LETTER" if intro == 2 else "BY_PARAGRAPH"))
            it.IterateInterval = {0: 0.0, 1: .1, 2: .05}[intro] * (1 if length(it) < 1 else 2)
            e = it
        else:
            for k in node_kids(e):
                try:
                    k.Target, k.SubItem = t, sub
                except AttributeError:
                    pass
        if v["effect"] == "flash":
            f = FLASH[v["way"] if v["way"] in FLASH else "medium"] / (length(e) or 1)
            for k in node_kids(e):
                for a in ("Duration", "Begin"):
                    x = getattr(k, a)
                    if isinstance(x, float) and x > .01:
                        setattr(k, a, x * f)
        d["node-type"] = uno.Any("short", node)
        e.Begin = float(delay)
        put_data(e, d)
        if v["sound"] == "stop":
            c = self.new("Command")
            c.Command = uno.Any("short", C(PR + "EffectCommands.STOPAUDIO"))
            c.Begin = 0.0
            e.appendChild(c)
        elif v["sound"]:
            a = self.new("Audio")
            a.Source, a.Volume, a.Begin = v["sound"], 1.0, 0.0
            e.appendChild(a)
        n = length(e)
        if intro:
            text = sh.String
            n += e.IterateInterval * max(0, (len(text.split()) if intro == 1 else len(text)) - 1)
        return e, n

    def after(self, v, e, sh, para, sub):
        a = v["after"]
        t = sh if para is None else self.paragraph(sh, para)
        if a in ("hide", "next"):
            n = self.new("AnimateSet")
            n.AttributeName, n.To = "Visibility", False
        else:
            n = self.new("AnimateColor")
            n.AttributeName, n.To = "DimColor", int(a)
        n.Begin, n.Fill, n.Target, n.SubItem = 0.0, uno.Any("short", C(AN + "AnimationFill.HOLD")), t, sub
        n.Duration = .001
        put_data(n, {"master-element": e})
        return n

    def par(self, begin):
        p = self.new("ParallelTimeContainer")
        p.Begin, p.Fill = begin, uno.Any("short", C(AN + "AnimationFill.HOLD"))
        return p

    def clicked(self):
        ev = uno.createUnoStruct(AN + "Event")
        ev.Trigger, ev.Repeat = uno.Any("short", C(AN + "EventTrigger.ON_NEXT")).value, 0
        return ev

    def units(self, sh, v):
        """(paragraph or None, part of the shape, kind of start, seconds before)"""
        first = CLICK if v["start"] == "click" else NEXT
        lv = levels(sh) if v["group"] else []
        if not any(x is not None for x in lv):
            return [(None, 0, first, v["secs"] if first == NEXT else 0)]
        out, groups = [], []
        for i, x in enumerate(lv):
            if x is None:
                continue
            if x < v["group"] or not groups:
                groups.append([i])
            else:
                groups[-1].append(i)
        if v["reverse"]:
            groups.reverse()
        if v["shape"]:
            out.append((None, C(PR + "ShapeAnimationSubType.ONLY_BACKGROUND"), first, v["secs"] if first == NEXT else 0))
        for g in groups:
            for i in g:
                node = WITH if out and (i != g[0] or len(out) == 1 and v["shape"]) else first
                out.append((i, 0, node, v["secs"] if node == NEXT else 0))
        return out

    def sequence(self, effects):
        """effects = [(shape, values)]"""
        main = self.new("SequenceTimeContainer")
        put_data(main, {"node-type": uno.Any("short", MAIN)})
        click = inner = None
        begin = end = 0.0
        waiting = []                                            # what happens at the next click
        for sh, v in effects:
            for para, sub, node, delay in self.units(sh, v):
                if node == CLICK or click is None:
                    click = self.par(self.clicked() if node == CLICK else 0.0)
                    main.appendChild(click)
                    inner = self.par(0.0)
                    click.appendChild(inner)
                    begin = end = 0.0
                    if node == CLICK:
                        for w in waiting:
                            inner.appendChild(w)
                        waiting = []
                elif node == NEXT:
                    begin, inner = end, self.par(end)
                    click.appendChild(inner)
                e, n = self.effect(v, sh, para, sub, node, delay, 0)
                inner.appendChild(e)
                end = max(end, begin + delay + n)
                if v["after"] == "hide":
                    p = self.par(begin + delay + n)
                    click.appendChild(p)
                    p.appendChild(self.after(v, e, sh, para, sub))
                elif v["after"] != "none":
                    waiting.append(self.after(v, e, sh, para, sub))
        if waiting:
            click = self.par(self.clicked())
            main.appendChild(click)
            inner = self.par(0.0)
            click.appendChild(inner)
            for w in waiting:
                inner.appendChild(w)
        return main


def animate(ctx, doc, page, title, effects):
    """gives the slide these effects, with one line in the Undo list"""
    root, old = main_sequence(page)
    new = Builder(ctx).sequence(effects)

    def swap(a, b):
        kids = node_kids(root)
        at = next((k for k in kids if a is not None and k == a), None)
        if at is not None:
            root.replaceChild(b, at)
        elif kids:
            root.insertBefore(b, kids[0])
        else:
            root.appendChild(b)
    empty_ = Builder(ctx).sequence([])
    old = old if old is not None else empty_
    with Locked(doc):
        swap(main_sequence(page)[1], new)
    doc.UndoManager.addUndoAction(Step(title, lambda: swap(new, old), lambda: swap(old, new)))
    doc.setModified(True)


def has_text(sh):
    try:
        return bool(sh.String.strip()) and sh.supportsService("com.sun.star.drawing.Text")
    except Exception:
        return False


def filled(sh):
    try:
        return sh.FillStyle.value != "NONE" or sh.LineStyle.value != "NONE"
    except Exception:
        return False


class PptAnimation(Pbox):
    kind = "PptAnimation"

    def values(self):
        page = self.page = here(self.s)
        if page is None:
            raise RuntimeError("no slide")
        done = read_effects(page)
        self.shapes = [sh for sh in shapes(page) if not empty(sh) and not sh.ShapeType.endswith(("DateTimeShape", "FooterShape", "SlideNumberShape", "HeaderShape"))]
        W, H = page.Width, page.Height
        objs, used = [], {}
        for i, sh in enumerate(self.shapes):
            n = object_name(sh, i + 1)
            p, z = sh.Position, sh.Size
            v = next((v for s, v in done if s == sh), None)
            if v and v["sound"] and v["sound"] != "stop":
                v["soundname"] = sound_name(v["sound"])
            objs.append({"name": n, "text": has_text(sh), "filled": filled(sh), "outline": sh.ShapeType.endswith("OutlinerShape"), "v": v,
                         "rect": [p.X / W, p.Y / H, z.Width / W, z.Height / H]})
        order = [self.shapes.index(s) for s, _ in done if s in self.shapes]
        self.was = [dict(v, i=i) for i, (_s, v) in zip(order, done)]
        at = 0
        sel = self.s.ctrl.getSelection()
        if sel is not None and hasattr(sel, "Count") and sel.Count and sel.getByIndex(0) in self.shapes:
            at = self.shapes.index(sel.getByIndex(0))
        moving = [sh for sh in self.shapes]
        return {"values": {}, "objects": objs, "order": order, "at": at, "sounds": sound_list([v["sound"] for _s, v in done]),
                "picture": picture(self.s, page), "background": picture(self.s, page, 296, moving) if moving else ""}

    def done(self, v):
        new = [{k: x for k, x in e.items() if k != "soundname"} for e in v["effects"]]
        if new == [{k: x for k, x in e.items() if k != "soundname"} for e in self.was]:
            return
        animate(self.ctx, self.doc, self.page, "Custom Animation", [(self.shapes[e["i"]], e) for e in new])


# Slide Show > Preset Animation: (name, effect, direction, sound, text by letters)
PRESET_ANIMATIONS = (("Drive-In", "fly", "right", "Drive By", 0), ("Flying", "fly", "left", "Whoosh", 0), ("Camera", "box", "out", "Camera", 0), ("Flash Once", "flash", "medium", "", 0),
                     ("Laser Text", "fly", "topright", "Laser", 2), ("Typewriter", "wipe", "right", "Typewriter", 2), ("Reverse Order", "wipe", "right", "", 0), ("Drop-In", "fly", "top", "", 1),
                     ("Fly From Top", "fly", "top", "", 0), ("Animate Chart", "wipe", "right", "", 0), ("Wipe Up", "wipe", "up", "", 0), ("Dissolve", "dissolve", "", "", 0),
                     ("Split Vertical Out", "split", "vout", "", 0), ("Appear", "appear", "", "", 0))


def selected(s):
    try:
        sel = s.ctrl.getSelection()
        return [sel.getByIndex(i) for i in range(sel.Count)] if sel is not None and sel.supportsService("com.sun.star.drawing.ShapeCollection") else []
    except Exception:
        return []


def preset_targets(s):
    """[(slide, its objects)]: what is marked; in the Slide Sorter the text of the marked slides"""
    many = sorted_(s)
    if many is None:
        page, sel = here(s), selected(s)
        return [(page, sel)] if page is not None and sel else []
    out = [(p, [sh for sh in shapes(p) if sh.ShapeType in (PR + "OutlinerShape", PR + "SubtitleShape") and not empty(sh)]) for p in many]
    return [x for x in out if x[1]]


def preset_now(s):
    """the preset the selection has; "Off" without any effect, "" with another"""
    page, sel = (preset_targets(s) or [(None, None)])[0]
    if page is None:
        return None
    try:
        v = next((v for sh, v in read_effects(page) if sh == sel[0]), None)
    except Unknown:
        return ""
    if v is None:
        return "Off"
    for name, effect, way, sound, intro in PRESET_ANIMATIONS:
        if (v["effect"], v["way"], v["intro"]) == (effect, way, intro) and bool(v["sound"]) == bool(sound) and v["reverse"] == (name == "Reverse Order"):
            return name
    return ""


def preset(ctx, frame, name):
    s = Settings(ctx, frame, "powerpoint")
    todo = preset_targets(s)
    if len(todo) > 1:
        s.doc.UndoManager.enterUndoContext("Preset Animation")
    try:
        for page, sel in todo:
            preset_on(ctx, s, page, sel, name)
    finally:
        if len(todo) > 1:
            s.doc.UndoManager.leaveUndoContext()


def preset_on(ctx, s, page, sel, name):
    try:
        now = read_effects(page)
    except Unknown:
        s.run(".uno:CustomAnimation")
        return
    p = next((p for p in PRESET_ANIMATIONS if p[0] == name), None)
    out = [(sh, v) for sh, v in now if p is not None or sh not in sel]
    if p is not None:
        have = {n: u for u, n in sound_list()}
        for sh in sel:
            v = {"effect": p[1], "way": p[2], "sound": have.get(p[3], "") if p[3] else "", "after": "none", "intro": p[4] if has_text(sh) else 0,
                 "group": 1 if sh.ShapeType.endswith("OutlinerShape") else 0, "shape": filled(sh), "reverse": name == "Reverse Order", "start": "click", "secs": 0}
            old = next((i for i, (x, _v) in enumerate(out) if x == sh), None)
            if old is None:
                out.append((sh, v))
            else:
                out[old] = (sh, v)
    animate(ctx, s.doc, page, "Preset Animation", out)


# ---- Action Settings

CLICKS = ("NONE", "PREVPAGE", "NEXTPAGE", "FIRSTPAGE", "LASTPAGE", "BOOKMARK", "DOCUMENT", "SOUND", "VERB", "PROGRAM", "MACRO", "STOPPRESENTATION")


def macros(s):
    """[address, name] of the Basic macros of the presentation and of the user"""
    out = []
    try:
        where = [(s.doc.BasicLibraries, "document")]
        if s.doc.BasicLibraries is not None:
            for lib in s.doc.BasicLibraries.ElementNames:
                l = s.doc.BasicLibraries.getByName(lib)
                for m in l.ElementNames:
                    for x in re.findall(r"(?mi)^\s*(?:public\s+)?sub\s+(\w+)", l.getByName(m)):
                        out.append(["vnd.sun.star.script:%s.%s.%s?language=Basic&location=document" % (lib, m, x), x])
        u = s.new("com.sun.star.script.ApplicationScriptLibraryContainer")
        for lib in u.ElementNames:
            if u.isLibraryLink(lib) or u.isLibraryReadOnly(lib):
                continue
            u.loadLibrary(lib)
            l = u.getByName(lib)
            for m in l.ElementNames:
                for x in re.findall(r"(?mi)^\s*(?:public\s+)?sub\s+(\w+)", l.getByName(m)):
                    out.append(["vnd.sun.star.script:%s.%s.%s?language=Basic&location=application" % (lib, m, x), x])
    except Exception as e:
        log("macros", type(e).__name__, e)
    return out


class PptAction(Pbox):
    kind = "PptAction"

    def values(self):
        sel = selected(self.s)
        if len(sel) != 1:
            raise RuntimeError("one object")
        sh = self.sh = sel[0]
        on = self.on = sh.OnClick.value
        if on not in CLICKS:
            raise RuntimeError("an action of LibreOffice's own")
        titles = [[p.Name, slide_title(p, i + 1)] for i, p in enumerate(slides(self.doc))]
        v = {"what": "none", "program": "", "playing": False, "sound": ""}
        link, mark = None, sh.Bookmark if on not in ("NONE",) else ""
        ms = macros(self.s)
        verbs = [["1", "Edit"], ["0", "Open"]] if sh.ShapeType.endswith("OLE2Shape") else []
        if on in ("PREVPAGE", "NEXTPAGE", "FIRSTPAGE", "LASTPAGE", "STOPPRESENTATION"):
            v["what"], link = "link", {"kind": on}
        elif on == "BOOKMARK":
            v["what"], link = "link", {"kind": "slide", "to": mark, "name": dict(titles).get(mark, mark)}
        elif on == "DOCUMENT":
            v["what"] = "link"
            url = mark
            if url.startswith("file:"):
                kind = "show" if re.search(r"\.(pp[st]x?|pot|odp)(#|$)", url, re.I) else "file"
                link = {"kind": kind, "to": url, "name": self.shown(url)}
            else:
                link = {"kind": "url", "to": url, "name": url}
        elif on == "PROGRAM":
            v["what"], v["program"] = "program", self.shown(mark)
        elif on == "MACRO":
            v["what"], v["macro"] = "macro", mark
            if mark not in [m[0] for m in ms]:
                ms.append([mark, mark.partition(":")[2].partition("?")[0] or mark])
        elif on == "VERB":
            v["what"], v["verb"] = "verb", str(sh.Verb)
        elif on == "SOUND":
            v["playing"], v["sound"] = True, mark
        if ms:
            v.setdefault("macro", ms[0][0])
        if verbs:
            v.setdefault("verb", "1")
        return {"values": v, "link": link, "slides": titles, "macros": ms, "verbs": verbs, "sounds": sound_list([v["sound"]])}

    @staticmethod
    def shown(url):
        """C:\\home\\user\\... for a file"""
        try:
            import sys
            if "/usr/lib/paneless-explorer" not in sys.path:
                sys.path.append("/usr/lib/paneless-explorer")
            import shellns
            p = uno.fileUrlToSystemPath(url.partition("#")[0])
            return shellns.to_win(p) or p
        except Exception:
            return url

    def done(self, v):
        k, mark, verb = v["what"], "", None
        if k == "none":
            on = "SOUND" if v["sound"] else "NONE"
            mark = v["sound"]
        elif k == "link":
            kind = v["link"]["kind"]
            on = {"slide": "BOOKMARK", "url": "DOCUMENT", "show": "DOCUMENT", "file": "DOCUMENT"}.get(kind, kind)
            mark = v["link"]["to"] if on in ("BOOKMARK", "DOCUMENT") else ""
        elif k == "program":
            on, mark = "PROGRAM", v["program"]
        elif k == "macro":
            on, mark = "MACRO", v["macro"]
        else:
            on, verb = "VERB", int(v["verb"])
        sh = self.sh

        def state():
            now = sh.OnClick.value
            return now, sh.Bookmark if now in ("BOOKMARK", "DOCUMENT", "PROGRAM", "MACRO", "SOUND") else "", sh.Verb if now == "VERB" else None

        def give(st):
            sh.OnClick = uno.Enum(PR + "ClickAction", st[0])
            if st[1]:
                sh.Bookmark = st[1]
            if st[2] is not None:
                sh.Verb = st[2]
        before, after = state(), (on, mark, verb)
        if before == after:
            return
        with Locked(self.doc):
            give(after)
        self.doc.UndoManager.addUndoAction(Step("Action Settings", lambda: give(before), lambda: give(after)))
        self.doc.setModified(True)


# ---- Custom Shows, Set Up Show

RANGE = re.compile(r"^Slides (\d+) to (\d+)$")                 # Set Up Show > From ... To: LibreOffice keeps a last slide only as a custom show


def shows_of(doc):
    """[[name, [numbers of slides]]]"""
    c, pages = doc.CustomPresentations, slides(doc)
    out = []
    for n in c.ElementNames:
        x = c.getByName(n)
        out.append([n, [pages.index(x.getByIndex(i)) for i in range(x.Count) if x.getByIndex(i) in pages]])
    return out


def choose_show(doc, name):
    """the custom show that View Show gives; None = all slides.  Never set CustomShow to a name that does not exist, "" included, and never take away a show while one is
    chosen: LibreOffice then looks behind the end of its list (SdCustomShowList::GetCurObject) and dies at the next save"""
    p = doc.Presentation
    p.IsShowAll = False                                         # only the change to True lets go of a chosen show
    p.IsShowAll = True
    if name and name in doc.CustomPresentations.ElementNames:
        p.CustomShow = name


def put_shows(doc, want):
    """the custom shows of the presentation; none is chosen afterwards"""
    c, pages = doc.CustomPresentations, slides(doc)
    choose_show(doc, None)
    for n in list(c.ElementNames):
        c.removeByName(n)
    for n, nums in want:
        x = c.createInstance()
        for k in nums:
            if k < len(pages):
                x.insertByIndex(x.Count, pages[k])
        c.insertByName(n, x)


PRES = ("AllowAnimations", "CustomShow", "FirstPage", "IsAutomatic", "IsEndless", "IsFullScreen", "IsMouseVisible", "IsShowAll", "IsTransitionOnClick", "Pause", "UsePen")


def pres_state(doc):
    p = doc.Presentation
    return shows_of(doc), {k: getattr(p, k) for k in PRES}


def give_pres(doc, st):
    put_shows(doc, st[0])
    p, v = doc.Presentation, st[1]
    for k in PRES:
        if k in ("CustomShow", "FirstPage", "IsShowAll"):
            continue
        setattr(p, k, v[k])
    choose(doc, v)


def choose(doc, v):
    """the choice of slides as in pres_state()"""
    choose_show(doc, v["CustomShow"])
    if not v["CustomShow"] and not v["IsShowAll"] and v["FirstPage"] in [q.Name for q in slides(doc)]:
        doc.Presentation.FirstPage = v["FirstPage"]


def pres_step(doc, title, before):
    after = pres_state(doc)
    if after == before:
        return
    doc.UndoManager.addUndoAction(Step(title, lambda: give_pres(doc, before), lambda: give_pres(doc, after)))
    doc.setModified(True)


class PptShows(Pbox):
    kind = "PptShows"

    def values(self):
        return {"values": {}, "shows": [x for x in shows_of(self.doc) if not RANGE.match(x[0])],
                "slides": [[slide_title(p, i + 1), not p.Visible] for i, p in enumerate(slides(self.doc))]}

    def done(self, v):
        before = pres_state(self.doc)
        hidden = [x for x in before[0] if RANGE.match(x[0])]
        if v["shows"] != [x for x in before[0] if not RANGE.match(x[0])]:
            with Locked(self.doc):
                put_shows(self.doc, v["shows"] + hidden)
                choose(self.doc, before[1])
            pres_step(self.doc, "Custom Shows", before)
        if v.get("start"):
            from paneless_show import start
            start(self.ctx, self.s.frame, custom=v["start"])


def pen_color():
    try:
        return int(paneless_ini().get("show", "pen", str(0xFF0000)))
    except ValueError:
        return 0xFF0000


def paneless_ini():
    from paneless_customize import Ini
    return Ini()


class PptSetUp(Pbox):
    kind = "PptSetUp"

    def values(self):
        p, pages = self.doc.Presentation, slides(self.doc)
        shows = [x[0] for x in shows_of(self.doc)]
        m = RANGE.match(p.CustomShow or "")
        first = next((i + 1 for i, q in enumerate(pages) if q.Name == p.FirstPage), 1)
        v = {"type": "window" if not p.IsFullScreen else "kiosk" if p.IsEndless and not p.IsTransitionOnClick else "speaker", "loop": bool(p.IsEndless), "still": not p.AllowAnimations, "pen": pen_color(),
             "slides": "range" if m else "show" if p.CustomShow else "all" if p.IsShowAll else "range", "from": int(m[1]) if m else first if not p.IsShowAll and not p.CustomShow else 1,
             "to": min(int(m[2]), len(pages)) if m else len(pages), "advance": "hand" if p.IsAutomatic else "time"}
        shows = [n for n in shows if not RANGE.match(n)]
        if shows:
            v["show"] = p.CustomShow if p.CustomShow in shows else shows[0]
        return {"values": v, "shows": shows, "count": len(pages)}

    def done(self, v):
        doc, p = self.doc, self.doc.Presentation
        before = pres_state(doc)
        count = doc.DrawPages.Count
        with Locked(doc):
            p.IsFullScreen = v["type"] != "window"
            p.IsEndless = v["type"] == "kiosk" or v["loop"]
            p.IsTransitionOnClick = v["type"] != "kiosk"
            p.Pause = 0
            p.AllowAnimations = not v["still"]
            p.IsAutomatic = v["advance"] == "hand"
            shows = [x for x in shows_of(doc) if not RANGE.match(x[0])]
            name = ""
            if v["slides"] == "range" and v["to"] < count:
                name = "Slides %d to %d" % (v["from"], v["to"])
                shows.append([name, list(range(v["from"] - 1, v["to"]))])
            elif v["slides"] == "show":
                name = v["show"]
            if shows != shows_of(doc):
                put_shows(doc, shows)
            choose_show(doc, name)
            if not name and v["slides"] == "range" and v["from"] > 1:
                p.FirstPage = doc.DrawPages.getByIndex(v["from"] - 1).Name
        paneless_ini().put("show", "pen", str(v["pen"]))
        pres_step(doc, "Set Up Show", before)


# ---- Header and Footer

DATES = ((4, "%-m/%-d/%y"), (9, "%A, %B %-d, %Y"), (7, "%B %-d, %Y"), (6, "%b %-d, %Y"), (5, "%-m/%-d/%Y"))      # LibreOffice's numbers of what it keeps up to date


def fields_of(page, notes=False):
    v = {"date": bool(page.IsDateTimeVisible), "auto": not page.IsDateTimeFixed, "fixed": page.DateTimeText, "format": page.DateTimeFormat, "number": bool(page.IsPageNumberVisible),
         "footer": bool(page.IsFooterVisible), "footertext": page.FooterText}
    if notes:
        v["header"], v["headertext"] = bool(page.IsHeaderVisible), page.HeaderText
    return v


def shown_date(n, now=None):
    """how LibreOffice writes today in its date format n (dates in the low half byte, times in the high one)"""
    now = now or time.localtime()
    d, t = n & 15, n >> 4 & 15
    out = []
    if d > 1:
        out.append(time.strftime({2: "%m/%d/%y", 3: "%A, %B %-d, %Y", 4: "%m/%d/%y", 5: "%m/%d/%Y", 6: "%b %-d, %Y", 7: "%B %-d, %Y", 8: "%a, %B %-d, %Y", 9: "%A, %B %-d, %Y"}.get(d, "%x"), now))
    if t > 1:
        out.append(time.strftime({2: "%H:%M", 3: "%H:%M", 4: "%H:%M:%S", 5: "%H:%M:%S", 6: "%-I:%M %p", 7: "%-I:%M:%S %p", 8: "%-I:%M:%S %p"}.get(t, "%X"), now))
    return " ".join(out)


AUTO_FORMATS = (4, 9, 7, 6, 4 | 6 << 4, 4 | 7 << 4, 3 << 4, 4 << 4, 6 << 4, 7 << 4)


class PptHeader(Pbox):
    kind = "PptHeader"

    def values(self):
        s = self.s
        self.page = here(s)
        pages = slides(self.doc)
        p = self.page if self.page is not None else pages[0]
        a, b = fields_of(p), fields_of(p.NotesPage, True)
        titles = [q for q in pages if q.Layout == 0]
        rest = [q for q in pages if q.Layout != 0]
        some = lambda q: q.IsDateTimeVisible or q.IsPageNumberVisible or q.IsFooterVisible
        no = bool(titles) and not any(some(q) for q in titles) and any(some(q) for q in rest)
        if no and p.Layout == 0:
            a = fields_of(next(q for q in rest if some(q)))
        formats = [[n, shown_date(n)] for n in AUTO_FORMATS]
        for x in (a, b):
            if x["format"] not in [f[0] for f in formats]:
                if x["format"] & 15 < 2 and x["format"] >> 4 < 2:
                    x["format"] = 4
                else:
                    formats.append([x["format"], shown_date(x["format"])])
        return {"values": dict([("s_" + k, x) for k, x in a.items()] + [("n_" + k, x) for k, x in b.items()], notitle=no), "formats": formats, "one": self.page is not None}

    def done(self, v):
        def row(x, notes):
            out = {"IsDateTimeVisible": x["date"], "IsDateTimeFixed": not x["auto"], "IsPageNumberVisible": x["number"], "IsFooterVisible": x["footer"], "FooterText": x["footertext"]}
            if x["auto"]:
                out["DateTimeFormat"] = x["format"]
            else:
                out["DateTimeText"] = x["fixed"]
            if notes:
                out["IsHeaderVisible"], out["HeaderText"] = x["header"], x["headertext"]
            return out
        pages = slides(self.doc)
        s, n = ({k[2:]: x for k, x in v.items() if k.startswith(c)} for c in ("s_", "n_"))
        if v["what"] == "notes":
            new = row(n, True)
            rows_ = [(p.NotesPage, new) for p in pages]
            try:
                rows_.append((self.doc.HandoutMasterPage, new))
            except Exception:
                pass
        else:
            new = row(s, False)
            off = dict(new, IsDateTimeVisible=False, IsPageNumberVisible=False, IsFooterVisible=False)
            rows_ = [(p, off if v["notitle"] and p.Layout == 0 else new) for p in (pages if v["what"] == "all" else [self.page])]
        change(self.doc, "Header and Footer", rows_)


# ---- Page Setup

class PptPage(Pbox):
    kind = "PptPage"

    def sizes(self):
        p = self.doc.DrawPages.getByIndex(0)
        n = p.NotesPage
        return round(p.Width / MM100, 2), round(p.Height / MM100, 2), n.Width > n.Height

    def values(self):
        w, h, n = self.sizes()
        a, b = max(w, h), min(w, h)
        kind = next((k for k, x, y in (("screen", 10, 7.5), ("a4", 10.83, 7.5), ("35mm", 11.25, 7.5), ("banner", 8, 1)) if abs(a - x) < .015 and abs(b - y) < .015), "custom")
        t = lambda x: ("%.2f" % x).rstrip("0").rstrip(".")
        return {"values": {"size": kind, "width": t(w), "height": t(h), "slides": "l" if w >= h else "p", "notes": "l" if n else "p"}}

    def done(self, v):
        w, h, n = self.sizes()
        new = v["width"], v["height"], v["notes"] == "l"
        if (w, h, n) == new:
            return
        doc = self.doc
        first = doc.DrawPages.getByIndex(0)
        was = (first.Width, first.Height)
        want = (round(new[0] * MM100), round(new[1] * MM100)) if (w, h) != new[:2] else was

        def give(size, turned):
            now = doc.DrawPages.getByIndex(0)
            if (now.Width, now.Height) != size:
                scale_slides(doc, size)
            m = doc.DrawPages.getByIndex(0).NotesPage
            if (m.Width > m.Height) != turned:
                turn_notes(doc)
        with Locked(doc):
            give(want, new[2])
        doc.UndoManager.addUndoAction(Step("Page Setup", lambda: give(was, n), lambda: give(want, new[2])))
        doc.setModified(True)


def scale_page(page, old, w, h, fit):
    """the page gets a new size and its objects go with it; fit: they keep their proportions.  LibreOffice gives a new size to all slides at once"""
    kx, ky = w / old[0], h / old[1]
    k = min(kx, ky)
    rows_ = []
    for sh in shapes(page):
        p, z = sh.Position, sh.Size
        rows_.append((sh, p.X, p.Y, z.Width, z.Height))
    page.Width, page.Height = w, h
    for sh, x, y, a, b in rows_:
        try:
            p, z = sh.Position, sh.Size
            a2, b2 = (a * k, b * k) if fit(sh) else (a * kx, b * ky)
            z.Width, z.Height = round(a2), round(b2)
            sh.setSize(z)
            p.X, p.Y = round(x * kx + (a * kx - a2) / 2), round(y * ky + (b * ky - b2) / 2)
            sh.setPosition(p)
        except Exception as e:
            log("page size", type(e).__name__, e)


def scale_slides(doc, size):
    keep = lambda sh: sh.ShapeType.endswith(("GraphicObjectShape", "OLE2Shape", "MediaShape", "GroupShape"))
    for page, old in [(p, (p.Width, p.Height)) for p in [doc.MasterPages.getByIndex(i) for i in range(doc.MasterPages.Count)] + slides(doc)]:
        scale_page(page, old, size[0], size[1], keep)


def turn_notes(doc):
    pages = [doc.MasterPages.getByIndex(i).NotesPage for i in range(doc.MasterPages.Count)] + [p.NotesPage for p in slides(doc)]
    try:
        pages.append(doc.HandoutMasterPage)
    except Exception:
        pass
    for p, old in [(p, (p.Width, p.Height)) for p in pages]:
        scale_page(p, old, old[1], old[0], lambda sh: sh.ShapeType.endswith("PageShape"))


# ---- Date and Time, Insert Table

class PptDate(Pbox):
    kind = "PptDate"
    # (how it is written, LibreOffice's number when it is to be kept up to date, or -1)
    FORMATS = (("%-m/%-d/%y", 4), ("%A, %B %-d, %Y", 9), ("%-d %B %Y", -1), ("%B %-d, %Y", 7), ("%-d-%b-%y", -1), ("%B %y", -1), ("%b-%y", -1), ("%-m/%-d/%y %-I:%M %p", -1),
               ("%-m/%-d/%y %-I:%M:%S %p", -1), ("%H:%M", 3 << 4), ("%H:%M:%S", 4 << 4), ("%-I:%M %p", 6 << 4), ("%-I:%M:%S %p", 7 << 4))

    def values(self):
        self.now = time.localtime()
        return {"values": {"auto": False}, "formats": [[i, time.strftime(f, self.now), n] for i, (f, n) in enumerate(self.FORMATS)], "at": 0}

    def cursor(self):
        """the text being typed in, or the chosen object's"""
        sel = self.s.ctrl.getSelection()
        if sel is not None and sel.supportsService("com.sun.star.text.TextCursor"):
            return sel
        c = selected(self.s)
        return c[0].createTextCursorByRange(c[0].End) if len(c) == 1 and hasattr(c[0], "createTextCursorByRange") else None

    def done(self, v):
        f, n = self.FORMATS[v["format"]]

        n = n if v["auto"] else -1
        doc, c = self.doc, self.cursor()
        sel = self.s.ctrl.getSelection()
        if n < 0 and sel is not None and sel.supportsService("com.sun.star.text.TextCursor"):
            self.s.run(".uno:InsertText", Text=time.strftime(f, self.now))      # as if it were typed
            return
        if c is None:                                           # PowerPoint makes a text box of its own in the middle
            page = self.s.ctrl.CurrentPage

            def work():
                sh = doc.createInstance("com.sun.star.drawing.TextShape")
                page.add(sh)
                sh.TextAutoGrowWidth, sh.TextAutoGrowHeight = True, True
                self.write(sh, sh.createTextCursor(), f, n)
                z, p = sh.Size, sh.Position
                p.X, p.Y = (page.Width - z.Width) // 2, (page.Height - z.Height) // 2
                sh.setPosition(p)
                self.s.ctrl.select(sh)
            self.step("Insert Date and Time", work)
            return
        text = c.Text
        c.String = ""
        at = text.createTextCursorByRange(text.Start)
        at.gotoRange(c.Start, True)
        at = len(at.String)

        def place(n_):
            k = text.createTextCursorByRange(text.Start)
            if at:
                k.goRight(at, False)
            if n_:
                k.goRight(n_, True)
            return k

        def forth():
            self.write(text, place(0), f, n)

        def back():
            place(1 if n >= 0 else len(time.strftime(f, self.now))).String = ""
        with Locked(doc):
            forth()
        doc.UndoManager.addUndoAction(Step("Insert Date and Time", back, forth))
        doc.setModified(True)

    def write(self, text, c, f, n):
        if n < 0:
            text.insertString(c, time.strftime(f, self.now), True)
            return
        x = self.doc.createInstance("com.sun.star.text.TextField.DateTime")
        x.IsFixed, x.IsDate, x.NumberFormat = False, n < 16, n if n < 16 else n >> 4
        text.insertTextContent(c, x, True)


class PptInsertTable(Pbox):
    kind = "PptInsertTable"

    def values(self):
        return {"values": {"cols": 2, "rows": 2}}

    def done(self, v):
        self.s.run(".uno:InsertTable", Columns=v["cols"], Rows=v["rows"])


# ---- Find, Replace

_finds = []


class PptFind(Pbox):
    """stays open while the presentation is worked on"""
    kind = "PptFind"
    memory = {"find": "", "with": "", "case": False, "word": False}
    found, replaced = [], []

    def __init__(self, ctx, frame, app, top=None):
        super().__init__(ctx, frame, app, top)
        for wall in self.walls:
            wall.grab_remove()
            wall.destroy()
        self.walls = []
        paneless_options._open.remove(self)
        from paneless_word import _Gone
        for gone in (frame, self.doc):
            gone.addEventListener(_Gone(self))
        _finds.append(self)

    def values(self):
        v = dict(self.memory)
        try:                                                    # marked words are looked for
            sel = self.s.ctrl.getSelection()
            if sel is not None and sel.supportsService("com.sun.star.text.TextCursor") and 0 < len(sel.String) < 100 and "\n" not in sel.String:
                v["find"] = sel.String
        except Exception:
            pass
        return {"values": v, "found": self.found or [""], "replaced": self.replaced or [""]}

    def closed(self):
        super().closed()
        if self in _finds:
            _finds.remove(self)

    def asked(self, v):
        if paneless_options._open:
            paneless_options._open[0].tell({"show": True})
            return {}
        for k in ("find", "with", "case", "word"):
            if k in v:
                PptFind.memory[k] = v[k]
        for kept, k in ((self.found, "find"), (self.replaced, "with")):
            if v.get(k):
                if v[k] in kept:
                    kept.remove(v[k])
                kept.insert(0, v[k])
                del kept[7:]
        if v["act"] == "change":
            self.tell({"quit": True})
            frame, ctx = self.frame, self.ctx
            self.closed()
            show(ctx, frame, "powerpoint", PptReplace)
            return {}
        if v["act"] != "next" and self.doc.isReadonly():
            return {"say": "This modification is not allowed because the presentation is read-only."}
        return getattr(self, v["act"])(v) or {}

    # -- the texts of all slides in their order, then the notes
    def texts(self):
        out = []

        def walk(page, sh):
            if sh.ShapeType.endswith("GroupShape"):
                for k in shapes(sh):
                    walk(page, k)
            elif sh.ShapeType.endswith("TableShape"):
                m = sh.Model
                for r in range(m.RowCount):
                    for c in range(m.ColumnCount):
                        out.append((page, sh, m.getCellByPosition(c, r)))
            elif has_text(sh):
                out.append((page, sh, sh))
        for p in slides(self.doc):
            for sh in shapes(p):
                walk(p, sh)
        return out

    @staticmethod
    def hits(t, v):
        flags = 0 if v["case"] else re.I
        e = re.escape(v["find"])
        if v["word"]:
            e = r"(?<!\w)" + e + r"(?!\w)"
        return [(m.start(), m.end()) for m in re.finditer(e, t, flags)]

    def places(self, v):
        return sum(len(self.hits(x.String, v)) for _p, _sh, x in self.texts())

    def search(self, v, what):
        """LibreOffice's own search: it marks what it finds and keeps the Undo list.  what: 0 find, 2 replace, 3 replace all"""
        sh = lambda n: uno.Any("short", n)
        k = {"StyleFamily": sh(2), "CellType": sh(0), "RowDirection": True, "AllTables": False, "Backward": False, "Pattern": False, "Content": False, "AsianOptions": False,
             "AlgorithmType": sh(0), "SearchFlags": 0x10000 | (0x10 if v["word"] else 0), "SearchString": v["find"], "ReplaceString": v.get("with", ""),
             "TransliterateFlags": 0x400 if v["case"] else 0x500, "Command": sh(what)}
        self.s.run(".uno:ExecuteSearch", **dict({"SearchItem." + a: b for a, b in k.items()}, Quiet=True))

    NONE = "PowerPoint has finished searching the presentation. The search item wasn't found."

    def next(self, v):
        if not self.places(v):
            return {"say": self.NONE}
        self.search(v, 0)
        return {"found": True}

    def replace(self, v):
        sel = self.s.ctrl.getSelection()
        t = getattr(sel, "String", None) if sel is not None and sel.supportsService("com.sun.star.text.TextCursor") else None
        if t and self.hits(t, v) == [(0, len(t))]:
            self.search(v, 2)                                   # replaces what is marked and goes on
            return {"found": True}
        return self.next(v)

    def all(self, v):
        n = self.places(v)
        if not n:
            return {"say": self.NONE}
        self.step("Replace All", lambda: self.search(v, 3))
        return {"say": "PowerPoint has finished searching the presentation. %d replacement%s made." % (n, " was" if n == 1 else "s were")}


class PptReplace(PptFind):
    kind = "PptReplace"


def find(ctx, frame, what):
    """one of these windows at a time"""
    for f in list(_finds):
        if f.kind == what.kind and f.frame == frame:
            f.tell({"show": True})
            return True
        try:
            f.child.terminate()
        except OSError:
            pass
    return show(ctx, frame, "powerpoint", what)


# ---- Print

def cupsinfo():
    """the project's own module about CUPS (Explorer's Printers folder uses it)"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("paneless_cupsinfo", "/usr/lib/paneless/cpl2/cupsinfo.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def printers(_s):
    """the printers of the Printers folder, the default one first (LibreOffice's own list knows none that was added since it was started)"""
    try:
        have = cupsinfo().printers()
    except Exception as e:
        log("printers", type(e).__name__, e)
        return []
    return [{"name": p.queue, "title": p.name, "status": "Idle" if p.status == "Ready" else p.status, "type": p.model or p.name, "where": p.location or p.uri, "comment": p.comment}
            for p in sorted(have, key=lambda p: not p.default)]


class PptPrint(Pbox):
    kind = "PptPrint"

    def values(self):
        s, doc = self.s, self.doc
        ps = printers(s)
        try:
            now = {p.Name: p.Value for p in doc.getPrinter()}.get("Name", "")
        except Exception:
            now = ""
        names = [p["name"] for p in ps]
        o = s.settings
        what = "h" if o.IsPrintHandout else "n" if o.IsPrintNotes else "o" if o.IsPrintOutline else "s"
        self.shows = [x for x in shows_of(doc)]
        v = {"printer": now if now in names else names[0] if names else "", "tofile": False, "range": "all", "list": "", "copies": 1, "collate": True, "what": what,
             "per": o.SlidesPerHandout if o.SlidesPerHandout in (2, 3, 4, 6, 9) else 6, "order": bool(o.HandoutsHorizontal), "grays": o.PrintQuality == 1, "black": o.PrintQuality == 2,
             "fit": bool(o.IsPrintFitPage), "frame": what != "s", "hidden": bool(o.IsPrintHiddenPages)}
        names2 = [x[0] for x in self.shows if not RANGE.match(x[0])]
        if names2:
            v["show"] = names2[0]
        return {"values": v, "printers": ps, "shows": names2, "count": doc.DrawPages.Count, "chosen": len(chosen_slides(s)) > 1, "name": doc.getTitle(),
                "hidden": any(not p.Visible for p in slides(doc))}

    def asked(self, m):
        if "printer" in m:
            try:
                subprocess.Popen(cupsinfo().cmd_preferences(m["printer"]), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            except Exception as e:
                log("printer properties", e)
            return {}
        return super().asked(m)

    def done(self, v):
        s, doc, o = self.s, self.doc, self.s.settings
        n = doc.DrawPages.Count
        pages = v.get("pages")
        if v["range"] == "one":
            p = here(s)
            pages = [p.Number] if p is not None else None
        elif v["range"] == "chosen":
            pages = [p.Number for p in chosen_slides(s)]
        elif v["range"] == "show":
            pages = [i + 1 for i in next(x[1] for x in self.shows if x[0] == v["show"])]
        was = doc.isModified()
        o.IsPrintHandout, o.IsPrintNotes, o.IsPrintOutline, o.IsPrintDrawing = v["what"] == "h", v["what"] == "n", v["what"] == "o", v["what"] == "s"
        o.SlidesPerHandout, o.HandoutsHorizontal = v["per"], v["order"]
        o.PrintQuality = 2 if v["black"] else 1 if v["grays"] else 0
        o.IsPrintFitPage, o.IsPrintHiddenPages = v["fit"], v.get("hidden", o.IsPrintHiddenPages)
        if v["printer"]:
            try:
                doc.setPrinter(props(Name=v["printer"]))
            except Exception as e:                              # new since Office was started: printed on all the same
                log("printer", v["printer"], e)
        doc.setModified(was)
        import paneless_pptprint
        try:
            paneless_pptprint.out(s, v, pages)
        except Exception as e:
            log("print", type(e).__name__, e)
            say(s, "PowerPoint could not print. Check the printer, or the place for the file, and try again.")


def say(s, text, kind="ERRORBOX", buttons=1):
    """a message box of Office; its answer"""
    k = s.new("com.sun.star.awt.Toolkit")
    return k.createMessageBox(s.frame.getContainerWindow(), uno.Enum("com.sun.star.awt.MessageBoxType", kind), buttons, "Microsoft PowerPoint", text).execute()


# ---- during a show (paneless_show.py)

class PptNavigator(Pbox):
    kind = "PptNavigator"

    def values(self):
        from paneless_show import now
        self.show = now[0]
        pages = slides(self.doc)
        name = lambda i: "%d. %s" % (i + 1, slide_title(pages[i], i + 1)) if 0 <= i < len(pages) else ""
        return {"values": {"show": ""}, "slides": [[slide_title(p, i + 1), p.Visible] for i, p in enumerate(pages)], "at": max(0, self.show.number_now() - 1),
                "last": name(self.show.before_slide - 1), "shows": {n: [x for x in p] for n, p in shows_of(self.doc) if not RANGE.match(n)}}

    def done(self, v):
        if self.show.alive():
            self.show.custom(v["show"], v["go"]) if v["show"] else self.show.go(v["go"])


class PptNotes(Pbox):
    kind = "PptNotes"

    def values(self):
        from paneless_show import now
        n = now[0].number_now()
        self.page = slides(self.doc)[n - 1]
        self.field = next((sh for sh in shapes(self.page.NotesPage) if sh.ShapeType == PR + "NotesShape"), None)
        return {"values": {}, "slide": n, "notes": "" if self.field is None or empty(self.field) else self.field.String}

    def done(self, v):
        f, old = self.field, "" if self.field is None or empty(self.field) else self.field.String
        if f is None or v["notes"] == old:
            return

        def give(t):
            f.String = t
        with Locked(self.doc):
            give(v["notes"])
        self.doc.UndoManager.addUndoAction(Step("Speaker Notes", lambda: give(old), lambda: give(v["notes"])))
        self.doc.setModified(True)


class PptShowHelp(Pbox):
    kind = "PptShowHelp"

    def values(self):
        from paneless_show import HELP
        return {"values": {}, "lines": HELP}

    def done(self, _v):
        pass


# ---- LibreOffice's commands open these boxes

BOXES = {".uno:SlideChangeWindow": PptTransition, ".uno:CustomAnimation": PptAnimation, ".uno:AnimationEffects": PptAction, ".uno:PresentationDialog": PptSetUp, ".uno:CustomShowDialog": PptShows,
         ".uno:HeaderAndFooter": PptHeader, ".uno:InsertPageNumber": PptHeader, ".uno:InsertSlideField": PptHeader, ".uno:InsertDateFieldVar": PptDate, ".uno:InsertDateAndTime": PptDate,
         ".uno:InsertTable": PptInsertTable, ".uno:SearchDialog": PptFind, "slot:5961": PptReplace, ".uno:Print": PptPrint}


def is_ppt(frame):
    c = frame.getController() if frame is not None else None
    m = c.getModel() if c is not None else None
    return m is not None and m.supportsService("com.sun.star.presentation.PresentationDocument")


def typing(frame):
    sel = frame.getController().getSelection()
    return sel is not None and sel.supportsService("com.sun.star.text.TextCursor")


class PptTaken(Taken):
    app = "powerpoint"

    def open(self, url, args):
        if [a for a in args if a.Name not in PLAIN] or url.Complete in (".uno:InsertPageNumber", ".uno:InsertSlideField") and typing(self.frame):
            if url.Complete == ".uno:InsertSlideField":
                Settings(self.ctx, self.frame, "powerpoint").run(".uno:InsertPageField")
            else:
                self.real.dispatch(url, args)
            return
        can = _Can()
        self.real.addStatusListener(can, url)
        self.real.removeStatusListener(can, url)
        if not can.on and url.Complete != ".uno:InsertSlideField":
            return
        if (find if issubclass(self.what, PptFind) else lambda c, f, w: show(c, f, "powerpoint", w))(self.ctx, self.frame, self.what):
            return
        self.real.dispatch(url, args)


def take(ctx, frame, url, real):
    """the dispatch for a command in one of PowerPoint's windows, or None"""
    if not is_ppt(frame):
        return None
    if url.Complete in (".uno:InsertPage", ".uno:InsertSlide"):     # there is nothing of LibreOffice's behind the second
        return NewTaken(ctx, frame, real)
    if url.Complete.startswith(SIDEBAR):
        return real if url.Complete == ".uno:Sidebar" and sidebar(frame) else Nothing()     # an open one may be closed: no_sidebar() goes this way too
    if real is None:
        return None
    what = BOXES.get(url.Complete)
    if what is not None:
        return PptTaken(ctx, frame, what, real)
    if url.Complete == ".uno:HideSlide":
        return Hide(ctx, frame)
    if url.Complete in STARTS:
        return ShowTaken(ctx, frame, STARTS[url.Complete], real)
    if url.Complete in FILES:
        return FileTaken(ctx, frame, FILES[url.Complete], real)
    return None


STARTS = {".uno:Presentation": {}, ".uno:PresentationCurrentSlide": {"here": True}, ".uno:RehearseTimings": {"rehearse": True}}


FILES = {".uno:ImportSlideFromFile": "Finder", ".uno:InsertAVMedia": "Movie", ".uno:Gallery": "Clips"}
# LibreOffice's sidebar: PowerPoint 2000 has none, and once it is open every new window has it
SIDEBAR = (".uno:Sidebar", ".uno:SidebarShow", ".uno:SidebarMenu", ".uno:DesignerDialog", ".uno:ModifyPage", ".uno:MasterSlidesPanel", ".uno:SidebarDeck.")


class Nothing(unohelper.Base, XDispatch):
    """a greyed command"""
    def dispatch(self, url, args):
        pass

    def addStatusListener(self, listener, url):
        e = uno.createUnoStruct("com.sun.star.frame.FeatureStateEvent")
        e.Source, e.FeatureURL, e.IsEnabled = self, url, False
        listener.statusChanged(e)

    def removeStatusListener(self, listener, url):
        pass


def sidebar(frame):
    """LibreOffice's sidebar, if it is on the screen"""
    c = frame.getController()
    bar = c.getSidebar() if c is not None else None
    return bar if bar is not None and bar.isVisible() else None


def no_sidebar(ctx, frame):
    """a profile may still have it open from an earlier release"""
    def look():
        try:
            bar = sidebar(frame)
            if bar is not None:
                bar.setVisible(False)
        except Exception as e:
            log("sidebar", type(e).__name__, e)
    paneless_options.first_thread(ctx, look)


class PptNewSlide(Pbox):
    """New Slide: which AutoLayout?"""
    kind = "PptNewSlide"

    def values(self):
        return {"values": {"dont": False}, "now": 1}

    def done(self, v):
        if v.get("dont"):
            self.s.set_ini("show_new_slide_dialog", False)
        new_slide(self.s, v["layout"])


def new_slide(s, layout):
    """behind the slide that is shown, as one step of LibreOffice's own Undo"""
    s.run(".uno:InsertPage", PageName="", WhatLayout=uno.Any("long", {"tm": 10, "mt": 13}.get(layout, layout)), IsPageBack=True, IsPageObj=True)


class NewTaken(unohelper.Base, XDispatch):
    """Insert > New Slide, its button, the right click and Ctrl+M: .uno:InsertPage, and .uno:InsertSlide, which is only a name for it in LibreOffice's menus"""
    def __init__(self, ctx, frame, real):
        self.ctx, self.frame, self.real = ctx, frame, real
        self.url = uno.createUnoStruct("com.sun.star.util.URL")
        self.url.Complete = ".uno:InsertPage"
        self.url = ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.URLTransformer", ctx).parseStrict(self.url)[1]

    def page(self):
        """LibreOffice's own command"""
        d = self.real or self.frame.queryDispatch(self.url, "", 0)
        return d.real if isinstance(d, NewTaken) else d

    def can(self):
        d, can = self.page(), _Can()
        if d is None:
            return False
        d.addStatusListener(can, self.url)
        d.removeStatusListener(can, self.url)
        return bool(can.on)

    def dispatch(self, url, args):
        if [a for a in args if a.Name not in PLAIN]:            # new_slide(), a macro
            d = self.page()
            if d is not None:
                d.dispatch(self.url, args)
        else:
            paneless_options.first_thread(self.ctx, self.open)

    def open(self):
        if self.can():
            s = Settings(self.ctx, self.frame, "powerpoint")
            if not s.ini("show_new_slide_dialog") or not show(self.ctx, self.frame, "powerpoint", PptNewSlide):
                new_slide(s, 1)

    def addStatusListener(self, listener, url):
        if self.real is not None:
            self.real.addStatusListener(listener, url)
            return
        e = uno.createUnoStruct("com.sun.star.frame.FeatureStateEvent")
        e.Source, e.FeatureURL, e.IsEnabled = self, url, self.can()
        listener.statusChanged(e)

    def removeStatusListener(self, listener, url):
        if self.real is not None:
            self.real.removeStatusListener(listener, url)


class Hide(unohelper.Base, XDispatch):
    """Hide Slide: LibreOffice knows it in the Slide Sorter only"""
    def __init__(self, ctx, frame):
        self.ctx, self.frame, self.ears = ctx, frame, []

    def pages(self):
        return chosen_slides(Settings(self.ctx, self.frame, "powerpoint"))

    def dispatch(self, url, args):
        paneless_options.first_thread(self.ctx, self.toggle)

    def toggle(self):
        pages = self.pages()
        if pages:
            on = not pages[0].Visible
            change(self.frame.getController().getModel(), "Hide Slide", [(p, {"Visible": on}) for p in pages])
            for listener, url in self.ears:
                self.tell(listener, url)

    def tell(self, listener, url):
        e = uno.createUnoStruct("com.sun.star.frame.FeatureStateEvent")
        try:
            pages = self.pages()
            e.Source, e.FeatureURL, e.IsEnabled, e.Requery = self, url, bool(pages), False
            e.State = bool(pages) and not pages[0].Visible
            listener.statusChanged(e)
        except Exception:
            pass

    def addStatusListener(self, listener, url):
        self.ears.append((listener, url))
        self.tell(listener, url)

    def removeStatusListener(self, listener, url):
        self.ears = [x for x in self.ears if x[0] != listener]


class FileTaken(PptTaken):
    """Slides from Files, Movie from File"""
    def open(self, url, args):
        if [a for a in args if a.Name not in PLAIN]:
            self.real.dispatch(url, args)
        else:
            command(self.ctx, self.frame, self.what)


class ShowTaken(PptTaken):
    """View Show, the button at the lower left, Rehearse Timings"""
    def open(self, url, args):
        if args and [a for a in args if a.Name not in PLAIN]:
            self.real.dispatch(url, args)
            return
        import paneless_show
        try:
            paneless_show.start(self.ctx, self.frame, **self.what)
        except Exception as e:
            log("show", type(e).__name__, e)
            self.real.dispatch(url, args)


OWN = {"PageSetup": PptPage}


def command(ctx, frame, name):
    """paneless.office:Show?NAME"""
    if not is_ppt(frame):
        return
    if name in OWN:
        show(ctx, frame, "powerpoint", OWN[name])
    elif name.startswith("Preset="):
        preset(ctx, frame, name[7:])
    else:
        import paneless_pptinsert
        paneless_pptinsert.command(ctx, frame, name)


def state(ctx, frame, name):
    """(can it be used now, is it ticked)"""
    if not is_ppt(frame):
        return False, None
    if name.startswith("Preset="):
        now = preset_now(Settings(ctx, frame, "powerpoint"))
        return now is not None, now == name[7:] if now is not None else None
    if name in OWN:
        return True, None
    import paneless_pptinsert
    return paneless_pptinsert.state(ctx, frame, name)
