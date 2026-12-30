"""Imaging - a replica of Windows 2000's kodakimg.exe ("Imaging for Windows") in GTK3.

Menus, toolbars, dialogs and texts come from kodakimg.exe and its controls (imgcmn, imgedit, imgthumb, imgscan, oiui400);
commands carry the original command numbers. imgdoc.py holds the documents and annotations, imgscan.py the scanner."""
import json
import os
import subprocess
import sys
import tempfile
import time

import cairo
from PIL import Image

from .common import (Gtk, Gdk, GLib, about, app_window, message, load_ini, save_ini, FACE, WHITE, BLACK, SHADOW, DKSHADOW, HILIGHT,
                     NAVY, fill, edge, sunken, thin_sunken, draw_text)
import paneless_a11y as a11y
from .res import surface, blit, dialog, w2kdlg, fix_page
from . import filetools, imgdoc as D

ICON, APP = "kodakimg", "Imaging"
ZOOMS = [(32794, 25), (32795, 50), (32799, 75), (32796, 100), (32797, 200), (32798, 400)]
FITS = {32791: "width", 32790: "height", 32792: "best", 32793: "actual"}
TOOL = {32832: "select", 32833: "free", 32834: "high", 32835: "line", 32836: "hollow", 32837: "filled", 32838: "text", 32839: "note",
        32840: "file", 32841: "stamp"}
MARK = {"free": D.FREE, "high": D.FILLED, "line": D.LINE, "hollow": D.HOLLOW, "filled": D.FILLED, "text": D.TEXT, "note": D.NOTE,
        "file": D.TEXTFILE, "stamp": D.STAMP}
SHIFT, CTRL = Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.CONTROL_MASK
ROT = [("&Left", 32917), ("&Right", 32919), ("&180\u00b0", 32908)]
ROTALL = [("&Left", 32910), ("&Right", 32911), ("&180\u00b0", 32912)]
ZOOM_MENU = [("Zoom &In", 32787, "<Control>Up"), ("Zoom &Out", 32788, "<Control>Down"), ("Zoom to &Selection", 32789), None,
             ("Fit to &Height", 32790), ("Fit to &Width", 32791), ("&Best Fit", 32792), ("&Actual Size", 32793), None,
             ("&25%", 32794), ("&50%", 32795), ("&75%", 32799), ("&100%", 32796), ("2&00%", 32797), ("&400%", 32798),
             ("&Custom...", 32800)]
MENU = [
    ("&File", [("&New...", 32776, "<Control>n"), ("&Open...", 32771, "<Control>o"), ("&Save", 32772, "<Control>s"),
               ("Save &As...", 32773), None, ("Ac&quire Image...", 32775), ("Se&lect Device...", 32864), None,
               ("Properti&es", 32777), None, ("&Print...", 32774, "<Control>p"), ("Color &Management...", 32962), ("Sen&d...", 57612),
               None, ("Recent File", 57616), None, ("E&xit", 57665)]),
    ("&Edit", [("&Undo ", 57643, "<Control>z"), ("&Redo ", 57644, "<Control>y"), None, ("Cu&t", 57635, "<Control>x"),
               ("&Copy", 57634, "<Control>c"), ("Cop&y Page", 32844), ("&Paste", 57637, "<Control>v"), ("Cle&ar", 57632, "Delete"),
               ("&Delete Page", 32809), None, ("Dra&g", 32822), ("&Select Image", 32821, "<Control>space"),
               ("S&elect Annotations", 32832)]),
    ("&View", [("Scale to &Gray", 32781), None, ("&One Page", 32782), ("&Thumbnails", 32783), ("&Page and Thumbnails", 32784), None,
               ("&Full Screen", 32785, "<Control>f"), None, ("Tool&bars...", 11015)]),
    ("&Page", [("Pre&vious", 32805, "<Control>Page_Up"), ("&Next", 32804, "<Control>Page_Down"), ("&First", 32806), ("&Last", 32807),
               None, ("&Go To...", 32808), ("Go &Back", 32829), None, ("Prin&t Page", 32828), None, ("&Rotate Page", ROT),
               ("Rotat&e All Pages", ROTALL), None, ("&Insert", [("&Acquire Image...", 32812), ("&Existing Page...", 32813)]),
               ("&Append", [("&Acquire Image...", 32815), ("&Existing Page...", 32816)]), None, ("Reac&quire...", 32819), None,
               ("Pr&operties", 32818)]),
    ("&Zoom", ZOOM_MENU),
    ("&Tools", [("&General Options...", 32922), ("&Scan Options...", 32935), ("&Thumbnail Size...", 32843)]),
    ("&Annotation", [("Sho&w Annotations", 32801), ("&Make Annotations Permanent", 32802), None, ("S&elect Annotations", 32832),
                     ("&Freehand Line", 32833), ("High&lighter", 32834), ("&Straight Line", 32835), ("Hollow &Rectangle", 32836),
                     ("Filled Rectan&gle", 32837), ("T&yped Text", 32838), ("&Attach-a-Note", 32839), ("Te&xt From File", 32840),
                     ("R&ubber Stamps...", 32841)]),
    ("&Help", [("&Help Topics", 57666), None, ("&About Imaging", 57664)]),
]
CTX_PAGE = [("Cop&y Page", 32844), ("&Paste", 57637), ("&Delete Page", 32809), None, ("Prin&t Page", 32828), None, ("Zoom &In", 32787),
            ("Zoom &Out", 32788), None, ("Fit to &Height", 32790), ("Fit to &Width", 32791), ("&Best Fit", 32792), None,
            ("Properti&es", 32818)]
CTX_THUMB = [("&Show Page", 32939), None, ("Cop&y Page", 32844), ("&Delete Page", 32809), None, ("&Print Page", 32828), None,
             ("Properti&es", 32818), None, ("&Refresh", 32830)]
CTX_SEL = [("Cu&t", 57635), ("&Copy", 57634), ("&Paste", 57637), ("Cle&ar", 57632), None, ("Zoom to &Selection", 32789)]
CTX_ANN = [("Cu&t", 57635), ("&Copy", 57634), ("Cle&ar", 57632), None, ("&Edit", 32860), None, ("&Properties", 32861)]
CTX_BARS = [("&Standard", 59392), ("&Imaging", 59398), ("&Annotation", 59397), ("S&canning", 59399), ("&Full Screen", 59400), None,
            ("Tool&bars...", 11015)]
CHECKS = {32781, 32782, 32783, 32784, 32785, 32801, 32822, 32821, 59392, 59398, 59397, 59399, 59400} | set(TOOL) | set(FITS) | \
    {i for i, _ in ZOOMS}
# toolbar: name, picture strip, buttons (command, picture number), None = gap, "zoom" and "page" = the fields
BARS = {
    "std": ("std", [(32776, 0), (32771, 1), (32772, 2), None, (32774, 3), None, (57635, 4), (57634, 5), (57637, 6), None, (57643, 7),
                    (57644, 8), None, (32787, 9), (32788, 10), (32789, 11), (32792, 12), (32791, 13), None, "zoom"]),
    "scan": ("scan", [(32775, 0), None, (32812, 1), (32815, 2), (32819, 3)]),
    "img": ("img", [(32822, 0), (32821, 1), (32832, 2), None, (32803, 3), None, (32917, 4), (32919, 5), None, (32805, 6), "page",
                    (32804, 7), None, (32782, 8), (32783, 9), (32784, 10)]),
    "ann": ("ann", [(i, n) for n, i in enumerate(TOOL)]),
}
BAR_IDS = {59392: "std", 59398: "img", 59397: "ann", 59399: "scan", 59400: "full"}
PALETTE = [(0, 0, 0), (128, 0, 0), (0, 128, 0), (128, 128, 0), (0, 0, 128), (128, 0, 128), (0, 128, 128), (128, 128, 128),
           (192, 192, 192), (255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 0, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255)]
FONT = {"face": "Arial", "size": 12, "bold": False, "italic": False, "underline": False, "strike": False}
MARKS = {"free": {"c1": (255, 0, 0), "w": 2}, "high": {"c1": (255, 255, 0)}, "line": {"c1": (255, 0, 0), "w": 2},
         "hollow": {"c1": (255, 0, 0), "w": 2, "tr": False}, "filled": {"c1": (0, 0, 0)}, "text": {"c1": (0, 0, 0), "font": FONT},
         "note": {"c1": (255, 255, 128), "c2": (0, 0, 0), "font": FONT}, "file": {"c1": (0, 0, 0), "font": FONT}}
STAMPS = [{"name": "Approved", "text": "Approved %x"}, {"name": "DRAFT", "text": "DRAFT"},
          {"name": "Received", "text": "Received %x"}, {"name": "Rejected", "text": "Rejected %x"}]
UNITS = {"in": 1.0, "mm": 25.4}


def S(sid, module="kodakimg", *a):
    s = w2kdlg().S(module, sid)
    for n, v in enumerate(a):
        s = s.replace("%" + str(n + 1), str(v))
    return s


def mn(s):
    return s.replace("_", "__").replace("&", "_")


def sheet(parent, title, pages):
    """A Win2K property sheet with OK and Cancel. pages: [(title, DlgPage)]. True = OK; the caller destroys it."""
    d = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    d.set_resizable(False)
    nb = Gtk.Notebook()
    for t, p in pages:
        fix_page(p)
        p.set_margin_start(1)
        nb.append_page(p, Gtk.Label(label=t))
    d.nb = nb
    box = d.get_content_area()
    box.set_border_width(6)
    box.pack_start(nb, True, True, 0)
    for t, r in (("OK", Gtk.ResponseType.OK), ("Cancel", Gtk.ResponseType.CANCEL)):
        d.add_button(t, r).set_size_request(75, 23)
    d.get_action_area().set_layout(Gtk.ButtonBoxStyle.END)
    d.set_default_response(Gtk.ResponseType.OK)
    d.show_all()
    return d


class Bar(Gtk.DrawingArea):
    """One toolbar: raised buttons as an MFC 4 CToolBar draws them, small (16 x 15) or large (24 x 23) pictures, in colour or not."""

    def __init__(self, app, name):
        super().__init__()
        self.app, self.name, self.down, self.in_ = app, name, None, False
        self.strip, self.spec = BARS[name]
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK |
                        Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("draw", self.draw_)
        self.connect("button-press-event", self.press)
        self.connect("button-release-event", self.release)
        self.connect("motion-notify-event", self.motion)
        self.connect("leave-notify-event", lambda *_: app.menu_help(None))
        self.connect("query-tooltip", self.tip)
        self.gaps = {}
        self.cells = []

        def names():
            return [a11y.item(b[0], "push button", self.title(b), x, y, w, h, "p" + ("P" if app.checked(b[0]) else "") + ("" if app.enabled(b[0]) else "d"))
                    for b, x, y, w, h in self.cells if not isinstance(b, str)]
        a11y.items(self, names, lambda k: app.enabled(int(k)) and app.run(int(k)), "tool bar", {"std": "Standard", "img": "Imaging", "ann": "Annotation"}.get(name, "Toolbar"))

    def layout(self):
        big = self.app.opt("large")
        bw, bh = (31, 30) if big else (23, 22)
        x, self.cells = 6, []
        for b in self.spec:
            if b is None:
                x += 8
            elif isinstance(b, str):
                w = self.gaps.get(b, 40)
                self.cells.append((b, x, 3, w, bh))
                x += w
            else:
                self.cells.append((b, x, 3, bw, bh))
                x += bw
        self.set_size_request(x + 7, bh + 6)
        self.set_has_tooltip(self.app.opt("tips"))
        self.queue_draw()

    def draw_(self, _w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, FACE)
        edge(cr, 0, 0, W, H, HILIGHT, SHADOW)
        big = self.app.opt("large")
        pw, ph = (24, 23) if big else (16, 15)
        suffix = {(0, 0): "-g", (0, 1): "", (1, 0): "-lg", (1, 1): "-l"}[int(big), int(self.app.opt("color"))]
        for b, x, y, w, h in self.cells:
            if isinstance(b, str):
                continue
            cid, pic = b
            on, ck = self.app.enabled(cid), self.app.checked(cid)
            push = ck or (self.down == b and self.in_)
            if push:
                edge(cr, x, y, w, h, SHADOW, HILIGHT)
                edge(cr, x + 1, y + 1, w - 2, h - 2, DKSHADOW, FACE)
                if ck and not (self.down == b and self.in_):
                    cr.set_source_rgb(*WHITE)
                    for j in range(2, h - 2):
                        for i in range(2 + j % 2, w - 2, 2):
                            cr.rectangle(x + i, y + j, 1, 1)
                    cr.fill()
            else:
                edge(cr, x, y, w, h, HILIGHT, DKSHADOW)
                edge(cr, x + 1, y + 1, w - 2, h - 2, FACE, SHADOW)
            k = 1 if push else 0
            blit(cr, surface("imaging/%s%s%s.png" % (self.strip, suffix, "" if on else "-off")), x + (w - pw) // 2 + k,
                 y + (h - ph) // 2 + k, pic * pw, 0, pw, ph)
        return False

    def at(self, ev):
        for b, x, y, w, h in self.cells:
            if x <= ev.x < x + w and y <= ev.y < y + h and not isinstance(b, str):
                return b
        return None

    def press(self, _w, ev):
        b = self.at(ev)
        if ev.button == 3:
            if self.name == "ann" and b and b[0] != 32832 and self.app.enabled(b[0]):
                self.app.popup([("Pr&operties", lambda: self.app.tool_properties(TOOL[b[0]]))], ev)
            elif not b:
                self.app.popup(CTX_BARS, ev)
            return True
        if ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS and b and self.app.enabled(b[0]):
            self.down, self.in_ = b, True
            self.queue_draw()
        return True

    def release(self, _w, ev):
        b, self.down = self.down, None
        self.queue_draw()
        if b and self.at(ev) == b:
            self.app.run(b[0])
        return True

    def motion(self, _w, ev):
        b = self.at(ev)
        if self.down:
            self.in_ = b == self.down
            self.queue_draw()
        self.app.menu_help(b[0] if b else None)

    @staticmethod
    def title(b):
        t = S(b[0]).split("\n")
        return (t[1] if len(t) > 1 else t[0]).replace("\\", "/")

    def tip(self, _w, x, y, _k, tip):
        for b, bx, by, w, h in self.cells:
            if bx <= x < bx + w and by <= y < by + h and not isinstance(b, str):
                tip.set_text(self.title(b))
                r = Gdk.Rectangle()
                r.x, r.y, r.width, r.height = bx, by, w, h
                tip.set_tip_area(r)
                return True
        return False


class Imaging:
    def __init__(self, path=None):
        self.ini = load_ini("imaging")
        self.sec = self.ini["imaging"]
        self.doc, self.n, self.back = None, 0, None
        self.view, self.tool, self.fit = "one", None, None
        self.zoom = 1.0
        self.sel = None                 # selected part of the page (x, y, w, h), page pixels
        self.float = None               # a pasted picture that still lies on top: [PIL, x, y]
        self.mark = None                # selected annotation
        self.drag = None
        self.clip = None                # a copied annotation
        self.edit = None                # text being typed
        self.show_ann = True
        self.full = None
        self.stamp = None
        self.view_cache = {}
        self.thumbs = {}
        self.page_setup = None
        try:
            self.marks = {k: {**v, **json.loads(self.sec.get("tool_" + k, "{}"))} for k, v in MARKS.items()}
        except ValueError:
            self.marks = {k: dict(v) for k, v in MARKS.items()}
        for m in self.marks.values():
            for c in ("c1", "c2"):
                if c in m:
                    m[c] = tuple(m[c])

        self.win = app_window(APP, ICON, resizable=True)
        filetools.restore_place(self.win, self.sec, 640, 500)
        self.win.connect("delete-event", self.on_close)
        self.win.connect("key-press-event", self.on_key)
        self.win.connect("window-state-event", self.on_state)
        filetools.accept_files(self.win, lambda p: self.confirm() and self.load(p))
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(vb)
        self.accel = Gtk.AccelGroup()
        self.win.add_accel_group(self.accel)
        self.items, self.busy = {}, False
        self.menubar = Gtk.MenuBar()
        for t, spec in MENU:
            top = Gtk.MenuItem.new_with_mnemonic(mn(t))
            top.set_submenu(self.build(spec, self.items))
            top.connect("select", lambda *_: self.update_menus())
            self.menubar.append(top)
        vb.pack_start(self.menubar, False, False, 0)
        self.bars, self.bar_box = {}, {}
        self.row1, self.row2, self.row3 = Gtk.Box(), Gtk.Box(), Gtk.Box()
        for n, row in (("std", self.row1), ("scan", self.row2), ("img", self.row2), ("ann", self.row3)):
            fx = Gtk.Fixed()
            self.bars[n] = b = Bar(self, n)
            fx.put(b, 0, 0)
            self.bar_box[n] = fx
            row.pack_start(fx, False, False, 0)
        self.zoom_box = Gtk.ComboBoxText.new_with_entry()
        e = self.zoom_box.get_child()
        e.set_width_chars(1)
        e.connect("activate", lambda e: self.zoom_text(e.get_text()))
        e.connect("focus-out-event", lambda *_: self.show_zoom())
        self.zoom_box.connect("changed", lambda c: c.get_active() >= 0 and not self.busy and self.zoom_text(c.get_active_text()))
        self.page_box = Gtk.Entry()
        self.page_box.set_width_chars(1)
        self.page_box.connect("activate", lambda e: self.goto_text(e.get_text()))
        for name, w, n, wid in (("zoom", self.zoom_box, "std", 78), ("page", self.page_box, "img", 31)):
            self.bars[n].gaps[name] = wid
            self.bar_box[n].put(w, 0, 0)
        for r in (self.row1, self.row2):
            vb.pack_start(r, False, False, 0)
        # work area: thumbnails on the left, the page on the right
        self.panes = Gtk.Box()
        vb.pack_start(self.panes, True, True, 0)
        self.tarea = Gtk.DrawingArea()
        self.tarea.set_can_focus(True)
        self.tarea.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.tarea.connect("draw", self.draw_thumbs)
        self.tarea.connect("button-press-event", self.thumb_press)
        self.tsw = self.scroller(self.tarea)
        self.tsw.connect("size-allocate", lambda *_: GLib.idle_add(self.layout_thumbs))
        self.area = Gtk.DrawingArea()
        self.area.set_can_focus(True)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.area.connect("draw", self.draw_page)
        self.area.connect("button-press-event", self.press)
        self.area.connect("button-release-event", self.release)
        self.area.connect("motion-notify-event", self.motion)
        self.over = Gtk.Overlay()
        self.over.add(self.area)
        self.sw = self.scroller(self.over)
        self.sw.connect("size-allocate", lambda *_: self.fit and GLib.idle_add(self.refit))
        self.sw.connect("scroll-event", self.wheel)
        self.frames = {}
        for sw, k in ((self.tsw, "t"), (self.sw, "p")):
            sw.set_border_width(2)
            f = Gtk.EventBox()
            f.connect("draw", lambda w, cr: sunken(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), WHITE))
            f.add(sw)
            self.frames[k] = f
            self.panes.pack_start(f, k == "p", True, 0)
        vb.pack_start(self.row3, False, False, 0)
        self.status = Gtk.DrawingArea()
        self.status.set_size_request(-1, 22)
        self.status.connect("draw", self.draw_status)
        vb.pack_start(self.status, False, False, 0)
        self.help_id = None
        a11y.live(self.area, lambda: ("canvas", "Page", ""))
        a11y.live(self.tarea, lambda: ("canvas", "Thumbnails", ""))
        a11y.text(self.status, lambda: getattr(self, "said", ""))
        for w, n in ((self.zoom_box, "Zoom"), (self.zoom_box.get_child(), "Zoom"), (self.page_box, "Page")):
            a11y.name(w, n)
        self.can_paste = False
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).connect("owner-change", self.clip_changed)
        self.clip_changed()
        self.win.show_all()
        self.apply_bars()
        self.set_view("one")
        if path:
            self.load(path)
        self.area.grab_focus()
        self.update()

    def scroller(self, w):
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.add(w)
        return sw

    # ------------------------------------------------------------ settings
    def opt(self, k):
        return self.sec.get(k, {"color": "1", "large": "0", "tips": "1", "std": "1", "img": "1", "ann": "1", "scan": "1", "full": "1",
                                "gray": "1", "bars": "1"}.get(k, "0")) == "1"

    def put(self, k, v):
        self.sec[k] = "1" if v is True else "0" if v is False else str(v)
        try:
            save_ini("imaging", self.ini)
        except OSError:
            pass

    def num(self, k, d):
        try:
            return int(self.sec.get(k, d))
        except ValueError:
            return d

    # ------------------------------------------------------------ menus and commands
    def build(self, spec, items):
        m = Gtk.Menu()
        m.set_accel_group(self.accel)
        for e in spec:
            if e is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            label, act = e[0], e[1]
            if isinstance(act, list):
                it = Gtk.MenuItem.new_with_mnemonic(mn(label))
                it.set_submenu(self.build(act, items))
                it.connect("select", lambda *_: self.menu_help(None))
                items.setdefault("sub", []).append((it, act))
            else:
                it = (Gtk.CheckMenuItem if act in CHECKS else Gtk.MenuItem).new_with_mnemonic(mn(label))
                it.connect("activate", lambda _w, act=act: not self.busy and (act() if callable(act) else self.run(act)))
                if not callable(act):
                    it.connect("select", lambda _w, i=act: self.menu_help(i))
                    it.connect("deselect", lambda _w: self.menu_help(None))
                    items.setdefault(act, []).append(it)
                if len(e) > 2:
                    k, mods = Gtk.accelerator_parse(e[2])
                    it.add_accelerator("activate", self.accel, k, mods, Gtk.AccelFlags.VISIBLE)
            m.append(it)
        return m

    def update_menus(self, items=None):
        items = self.items if items is None else items
        self.busy = True
        for cid, wl in items.items():
            if cid == "sub":
                for it, act in wl:
                    it.set_sensitive(any(self.enabled(a[1]) for a in act if a))
                continue
            for it in wl:
                it.set_sensitive(self.enabled(cid))
                if isinstance(it, Gtk.CheckMenuItem):
                    it.set_active(self.checked(cid))
        if items is self.items:
            self.fill_recent()
        self.busy = False

    def popup(self, spec, ev):
        items = {}
        m = self.build(spec, items)
        self.update_menus(items)
        m.attach_to_widget(self.win, None)
        m.connect("deactivate", lambda m: GLib.idle_add(m.destroy))
        m.show_all()
        m.popup_at_pointer(ev)

    def fill_recent(self):
        it = self.items[57616][0]
        menu = it.get_parent()
        for w in getattr(self, "recent_items", []):
            menu.remove(w)
        self.recent_items = []
        files = [f for f in self.sec.get("recent", "").split("\t") if f]
        it.set_visible(not files)
        pos = menu.get_children().index(it)
        for k, f in enumerate(files):
            w = Gtk.MenuItem.new_with_mnemonic("_%d %s" % (k + 1, os.path.basename(f).replace("_", "__")))
            w.connect("activate", lambda _w, f=f: self.confirm() and self.load(f))
            menu.insert(w, pos + 1 + k)
            w.show()
            self.recent_items.append(w)

    def add_recent(self, fn):
        files = [f for f in self.sec.get("recent", "").split("\t") if f and f != fn]
        self.put("recent", "\t".join([fn] + files[:3]))

    @property
    def page(self):
        return self.doc.pages[self.n] if self.doc else None

    def enabled(self, i):
        d, p = self.doc, self.page
        if i in (32776, 32771, 32775, 32864, 57665, 32785, 11015, 32922, 32935, 32843, 57666, 57664, 59392, 59397, 59398, 59399, 59400,
                 32803):
            return True
        if p is None or i in (32962, 57616):        # Color Management has nothing behind it here
            return False
        one, many = self.view != "thumbs", len(d.pages) > 1
        if i in (57643, 57644):
            return bool(p.undo if i == 57643 else p.redo) and one
        if i in (57635, 57634, 57632):
            return one and bool(self.sel or self.float or self.mark)
        if i == 57637:
            return one and (self.clip is not None or self.can_paste)
        if i == 32809:
            return many
        if i in (32804, 32807):
            return self.n + 1 < len(d.pages)
        if i in (32805, 32806):
            return self.n > 0
        if i == 32808:
            return many
        if i == 32829:
            return self.back is not None and self.back < len(d.pages)
        if i == 32777:
            return bool(d.path)
        if i == 32772:
            return d.dirty or not d.path
        if i in (32812, 32813, 32815, 32816):
            return d.multi
        if i == 32781:
            return any(q.kind == "bw" for q in d.pages)
        if i == 32789:
            return one and self.sel is not None
        if i in (32860, 32861):
            return self.mark is not None and (i == 32861 or self.mark["t"] in D.WORDS)
        if i in TOOL or i == 32802:
            return one and self.show_ann and (i != 32802 or bool(p.anns))
        if i in (32822, 32821, 32801, 32787, 32788) or i in FITS or i in dict(ZOOMS) or i == 32800:
            return one
        return True

    def checked(self, i):
        if i in TOOL:
            return self.tool == TOOL[i] and self.doc is not None
        if i in FITS:
            return self.doc is not None and self.fit == FITS[i] and self.view != "thumbs"
        if i in dict(ZOOMS):
            return self.doc is not None and not self.fit and abs(self.zoom * 100 - dict(ZOOMS)[i]) < .5
        return {32822: self.tool == "drag" and self.doc is not None, 32821: self.tool == "image" and self.doc is not None,
                32781: self.opt("gray"), 32782: self.view == "one" and self.doc is not None, 32783: self.view == "thumbs",
                32784: self.view == "both", 32785: self.full is not None, 32801: self.show_ann, 32803: self.opt("ann"),
                59392: self.opt("std"), 59398: self.opt("img"), 59397: self.opt("ann"), 59399: self.opt("scan"),
                59400: self.opt("full")}.get(i, False)

    def run(self, i):
        if not self.enabled(i):
            return
        if i not in (57637, 57634, 57635, 57632):
            self.end_text()
        if i in BAR_IDS or i == 32803:
            k = BAR_IDS.get(i, "ann")
            self.put(k, not self.opt(k))
            self.apply_bars()
        elif i in TOOL:
            self.set_tool(TOOL[i])
        elif i in (32821, 32822):
            self.set_tool("image" if i == 32821 else "drag")
        elif i in FITS:
            self.set_fit(FITS[i])
        elif i in dict(ZOOMS):
            self.set_zoom(dict(ZOOMS)[i] / 100)
        elif i in (32782, 32783, 32784, 32939):
            self.set_view({32783: "thumbs", 32784: "both"}.get(i, "one"))
        elif i in (32917, 32919, 32908):
            self.change(lambda p: p.rotate({32917: 270, 32919: 90, 32908: 180}[i]))
        else:
            {32776: self.new, 32771: self.open, 32772: self.save, 32773: self.save_as, 32775: lambda: self.acquire("new"),
             32864: self.select_device, 32777: self.properties, 32774: self.print_, 57612: self.send, 57665: self.quit,
             57643: self.undo, 57644: self.redo, 57635: self.cut, 57634: self.copy, 32844: self.copy_page, 57637: self.paste,
             57632: self.clear, 32809: self.delete_page, 32781: self.gray, 32785: self.toggle_full, 11015: self.toolbars,
             32805: lambda: self.goto(self.n - 1), 32804: lambda: self.goto(self.n + 1), 32806: lambda: self.goto(0),
             32807: lambda: self.goto(len(self.doc.pages) - 1), 32808: self.goto_dialog, 32829: lambda: self.goto(self.back),
             32828: self.print_page, 32910: lambda: self.rotate_all(270), 32911: lambda: self.rotate_all(90),
             32912: lambda: self.rotate_all(180), 32812: lambda: self.acquire("insert"), 32815: lambda: self.acquire("append"),
             32813: lambda: self.existing(False), 32816: lambda: self.existing(True), 32819: lambda: self.acquire("again"),
             32818: self.page_properties, 32787: lambda: self.step_zoom(2), 32788: lambda: self.step_zoom(.5),
             32789: self.zoom_selection, 32800: self.zoom_custom, 32922: self.options, 32935: self.scan_options,
             32843: self.thumb_size, 32801: self.toggle_ann, 32802: self.permanent, 57666: self.help,
             57664: lambda: about(self.win, APP, ICON), 32830: self.refresh_thumbs, 32860: self.edit_mark,
             32861: self.mark_properties}[i]()
        self.update()

    def help(self):
        tool = GLib.find_program_in_path("paneless-help")
        if tool:
            subprocess.Popen([tool, "imgtasks.htm"] if os.path.exists("/usr/share/paneless/help/topics/imgtasks.htm") else
                             [tool, "--index", "Imaging"], start_new_session=True)

    # ------------------------------------------------------------ status bar, toolbars
    def menu_help(self, i):
        if i != self.help_id:
            self.help_id = i
            self.status.queue_draw()

    def draw_status(self, w, cr):
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, 22, FACE)
        t = S(self.help_id).split("\n")[0] if self.help_id else S(57345)
        pg = S(228).replace("%", "\0", 1).replace("%", "\1").replace("\0", str(self.n + 1)).replace("\1", str(len(self.doc.pages))) \
            if self.doc else ""
        kind = {"bw": 4000, "gray16": 4002, "gray256": 4004, "color16": 4009, "color256": 4015, "rgb": 4020}
        info = ""
        if self.page:
            c = next((c.text for c in w2kdlg().load("imgcmn", 3102)[1] if c.id == kind[self.page.kind]), "")
            info = c.replace("&", "")
        self.said = ", ".join(x for x in (t, pg, info) if x)
        for x, pw, s in ((W - 236, 98, pg), (W - 136, 118, info)):
            thin_sunken(cr, x, 2, pw, 19)
            draw_text(cr, w, s, x + 3, 5, BLACK)
        cr.rectangle(0, 0, W - 240, 22)
        cr.save()
        cr.clip()
        draw_text(cr, w, t, 2, 5, BLACK)
        cr.restore()
        for k in range(3):
            for i in range(12 - 4 * k):
                x, y = W - 13 + 4 * k + i, 20 - i
                fill(cr, x, y - 1, 2, 1, SHADOW)
                fill(cr, x - 1, y - 1, 1, 1, HILIGHT)
        return True

    def apply_bars(self):
        for n, b in self.bars.items():
            b.layout()
            for c, x, y, w, h in b.cells:
                if isinstance(c, str):
                    f = self.zoom_box if c == "zoom" else self.page_box
                    f.set_size_request(w, 21)
                    self.bar_box[n].move(f, x, y + (h - 21) // 2)
            vis = self.opt(n) and self.full is None
            self.bar_box[n].set_visible(vis)
        for r, ns in ((self.row1, ("std",)), (self.row2, ("scan", "img")), (self.row3, ("ann",))):
            r.set_visible(any(self.opt(n) for n in ns) and self.full is None)
        if self.full:
            self.full.set_visible(self.opt("full"))

    def clip_changed(self, *_):
        def got(_c, targets, *_a):
            self.can_paste = any(t.name().startswith("image/") for t in targets or [])
            self.update()
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).request_targets(got)

    def update(self):
        """After anything changed: title, fields, toolbars."""
        if getattr(self, "closed", False):
            return
        d = self.doc
        t = APP
        if d:
            name = os.path.basename(d.path) if d.path else S(128).split("\n")[1]
            t = "%s%s - %s" % (S(131) if d.read_only else "", name, APP)
        self.win.set_title(t)
        self.busy = True
        self.page_box.set_text(str(self.n + 1) if d else "1")
        self.page_box.set_sensitive(bool(d))
        self.zoom_box.set_sensitive(bool(d) and self.view != "thumbs")
        self.busy = False
        self.show_zoom()
        self.update_menus()                             # the shortcut keys follow the menu items' state
        for b in self.bars.values():
            b.queue_draw()
        self.status.queue_draw()
        self.area.queue_draw()

    # ------------------------------------------------------------ documents
    def confirm(self):
        """Save changes? True = go on."""
        self.end_text()
        d = self.doc
        if not d or not d.dirty:
            return True
        name = d.path and filetools.shown_path(d.path) or S(128).split("\n")[1]
        flat = d.path and d.fmt != "TIFF" and any(p.anns for p in d.pages)
        r = message(self.win, APP, S(4071 if flat else 4063, "kodakimg", name), "warning", ("Yes", "No", "Cancel"))
        return r == "No" or (r == "Yes" and self.save(asked=bool(flat)))

    def set_doc(self, d, dirty=False):
        self.drop_edit()
        self.doc, self.n, self.back = d, 0, None
        self.sel = self.float = self.mark = None
        self.thumbs, self.view_cache = {}, {}
        d.dirty = dirty
        if self.view == "thumbs":
            self.set_view("one")
        self.default_zoom()
        self.show_page()

    def default_zoom(self):
        z = self.num("open_zoom", 208)
        names = {206: "width", 207: "height", 208: "best", 209: "actual"}
        if z in names:
            self.set_fit(names[z])
        else:
            self.set_zoom({200: .25, 201: .5, 202: .75, 203: 1, 204: 2, 205: 4}.get(z, 1))

    def load(self, path, quiet=False):
        path = os.path.abspath(path)
        if not os.path.exists(path):
            message(self.win, APP, S(238, "kodakimg", filetools.shown_path(path)), "warning")
            return False
        self.wait(True)
        try:
            d = D.load(path)
            if not d.pages:
                raise ValueError("empty")
        except MemoryError:
            message(self.win, APP, S(11447), "error")
            return False
        except Exception:                               # whatever a damaged file makes the readers stumble over
            message(self.win, APP, S(11446) + "\n" + S(4025), "error")
            return False
        finally:
            self.wait(False)
        self.set_doc(d)
        self.add_recent(path)
        self.sec["folder"] = os.path.dirname(path)
        self.update()
        return True

    def wait(self, on):
        w = self.win.get_window()
        if w:
            w.set_cursor(Gdk.Cursor.new_from_name(w.get_display(), "wait") if on else None)
            while on and Gtk.events_pending():
                Gtk.main_iteration_do(False)

    def folder(self):
        f = self.sec.get("folder", "")
        return f if os.path.isdir(f) else self.sec.get("default_folder", "") or None

    OPEN = [("All Image Files", "*.tif *.tiff *.jfx *.bmp *.dib *.jpg *.jpe *.jpeg *.gif *.png *.pcx *.dcx *.webp *.svg *.ico *.tga "
             "*.ppm *.pgm *.pbm *.heic *.heif *.avif *.jp2 *.psd"),
            ("TIFF Document (*.tif, *.tiff, *.jfx)", "*.tif *.tiff *.jfx"), ("Bitmap Image (*.bmp)", "*.bmp *.dib"),
            ("JPG File (*.jpg, *.jpe, *.jpeg)", "*.jpg *.jpe *.jpeg"), ("GIF File (*.gif)", "*.gif"), ("PNG File (*.png)", "*.png"),
            ("PCX/DCX Document (*.pcx, *.dcx)", "*.pcx *.dcx"), ("All Files (*.*)", "*")]

    def ask_open(self, title=None, filters=None):
        a = filetools.file_dialog(self.win, False, [(n, p.split()) for n, p in filters or self.OPEN], title=title, folder=self.folder())
        return a.path if a else None

    def open(self):
        if self.confirm():
            p = self.ask_open()
            if p:
                self.load(p)

    def save(self, asked=False):
        d = self.doc
        self.end_text()
        self.drop_float()
        if not d.path or d.fmt not in D.SAVES.values() or d.read_only:
            return self.save_as()
        return self.write(d.path, d.fmt, asked)

    def save_as(self):
        self.end_text()
        self.drop_float()
        d = self.doc
        types = [("TIFF Document (*.tif)", ["*.tif", "*.tiff"], ".tif", "TIFF"), ("Bitmap Image (*.bmp)", ["*.bmp"], ".bmp", "BMP"),
                 ("JPG File (*.jpg)", ["*.jpg", "*.jpe", "*.jpeg"], ".jpg", "JPEG"), ("PNG File (*.png)", ["*.png"], ".png", "PNG")]
        if len(d.pages) > 1:
            types = types[:1]                           # the others hold a single page
        cur = next((n for n, t in enumerate(types) if t[3] == d.fmt), 0)
        base = os.path.splitext(os.path.basename(d.path))[0] if d.path else S(128).split("\n")[1]
        a = filetools.file_dialog(self.win, True, [(t[0], t[1]) for t in types], folder=os.path.dirname(d.path) if d.path else self.folder(),
                                  name=base + types[cur][2], current=cur)
        if not a:
            return False
        ext = os.path.splitext(a.path)[1].lower()
        fmt = types[a.index][3] if a.index < len(types) else "TIFF"
        path = a.path
        if D.SAVES.get(ext) != fmt:
            path = (os.path.splitext(path)[0] if ext in D.SAVES else path) + types[a.index][2]
            if os.path.exists(path) and message(self.win, "Save As", S(13134, "oiui400").replace("%s", filetools.shown_path(path)),
                                                "warning", ("Yes", "No"), "No") != "Yes":
                return False
        if fmt != d.fmt:
            for p in d.pages:
                if fmt == "BMP" or p.comp not in D.ALLOWED[p.kind]:
                    p.comp = "none" if fmt == "BMP" else D.STANDARD[p.kind]
        return self.write(path, fmt, False)

    def write(self, path, fmt, asked):
        d = self.doc
        if fmt != "TIFF" and any(p.anns for p in d.pages):
            if not asked and message(self.win, APP, S(4062), "question", ("Yes", "No")) != "Yes":
                return False
            for p in d.pages:
                p.burn()
            self.mark = None
        self.wait(True)
        try:
            D.save(d, path, fmt, filetools.write_file)
        except Exception as e:
            full = isinstance(e, OSError) and e.errno == 28
            message(self.win, APP, S(4055 if full else 4068 if isinstance(e, OSError) else 11451), "error")
            return False
        finally:
            self.wait(False)
        d.path, d.fmt, d.dirty = path, fmt, False
        self.add_recent(path)
        self.sec["folder"] = os.path.dirname(path)
        self.redraw()
        self.update()
        return True

    # -- New and page properties: File Type, Color, Compression, Resolution, Size
    def setup_sheet(self, title, kind, comp, dpi, size, quality, ftype=None):
        w = w2kdlg()
        pg = {n: w.DlgPage("imgcmn", i) for n, i in (("type", 3108), ("color", 3102), ("comp", 3103), ("res", 3107), ("size", 3105))}
        st = {"kind": kind, "comp": comp, "q": quality}
        kinds = dict(zip((4000, 4002, 4004, 4009, 4015, 4020), D.KINDS))
        types = {4003: "TIFF", 4006: "BMP", 4007: "JPEG"}
        cn = {"none": 2003, "g3": 2004, "mh": 2005, "g4": 2006, "packbits": 2007, "lzw": 2002, "jpeg": 2008}
        for i, k in kinds.items():
            pg["color"].w[i].set_active(k == kind)
        for i, t in types.items():
            pg["type"].w[i].set_active(t == ftype)

        def cur_type():
            return next((t for i, t in types.items() if pg["type"].w[i].get_active()), "TIFF") if ftype else self.doc.fmt

        def fill_comp(*_):
            t = cur_type()
            for i, k in kinds.items():
                pg["color"].sensitive(i, t != "JPEG" or k in ("gray256", "rgb"))
            if t == "JPEG" and st["kind"] not in ("gray256", "rgb"):
                pg["color"].w[4020].set_active(True)
                return
            ok = ("jpeg",) if t == "JPEG" else ("none",) if t in ("BMP", "PNG") else D.ALLOWED[st["kind"]]
            if st["comp"] not in ok:
                st["comp"] = D.STANDARD[st["kind"]] if D.STANDARD[st["kind"]] in ok else ok[0]
            st["busy"] = True
            pg["comp"].combo(4001, [(c, S(cn[c], "imgcmn")) for c in ok], st["comp"])
            st["busy"] = False
            for i in (4034, 4018, 4035, 4022):
                pg["comp"].sensitive(i, st["comp"] == "jpeg")

        def comp_picked(cb):
            if cb.get_active_id() and not st.get("busy"):
                st["comp"] = cb.get_active_id()
                for i in (4034, 4018, 4035, 4022):
                    pg["comp"].sensitive(i, st["comp"] == "jpeg")
        pg["comp"].sensitive(4012, False)                # the bit order inside the file is never of use to a reader today
        pg["comp"].combo(4018, [(i, S(i, "imgcmn")) for i in (2009, 2010, 2011)], 2010)
        pg["comp"].combo(4022, [(q, S(i, "imgcmn")) for i, q in ((2012, 50), (2013, 75), (2014, 90))],
                         min((50, 75, 90), key=lambda q: abs(q - quality)))
        pg["comp"].w[4001].connect("changed", comp_picked)
        for i, k in kinds.items():
            pg["color"].w[i].connect("toggled", lambda b, k=k: b.get_active() and (st.update(kind=k), fill_comp()))
        for i in types:
            pg["type"].w[i].connect("toggled", lambda b: b.get_active() and fill_comp())
        fill_comp()
        # resolution
        res = [(2020, 100), (2019, 200), (2017, 300), (2018, 75)]
        r0 = next((i for i, v in res if abs(dpi[0] - v) < .6 and abs(dpi[1] - v) < .6), 2021)
        pg["res"].combo(4029, [(i, S(i, "imgcmn")) for i, _ in res] + [(2021, S(2021, "imgcmn"))], r0)

        def show_res(*_):
            i = int(pg["res"].w[4029].get_active_id() or 2021)
            if i != 2021:
                for e in (4031, 4033):
                    pg["res"].text(e, str(dict(res)[i]))
            for e in (4011, 4031, 4014, 4033):
                pg["res"].sensitive(e, i == 2021)
        pg["res"].text(4031, "%g" % round(dpi[0], 2))
        pg["res"].text(4033, "%g" % round(dpi[1], 2))
        pg["res"].w[4029].connect("changed", show_res)
        show_res()
        # size
        paper = [(2015, 8.5, 11), (2016, 8.5, 14), (2029, 11, 17), (2030, 17, 11), (2031, 5.5, 8.5), (2032, 7.25, 10.5),
                 (2033, 297 / 25.4, 420 / 25.4), (2034, 210 / 25.4, 297 / 25.4), (2035, 148 / 25.4, 210 / 25.4),
                 (2036, 257 / 25.4, 364 / 25.4), (2037, 182 / 25.4, 257 / 25.4), (2038, 8.5, 13), (2039, 215 / 25.4, 275 / 25.4),
                 (2040, 10, 14), (2041, 250 / 25.4, 353 / 25.4), (2042, 176 / 25.4, 250 / 25.4)]
        inch = [size[0] / dpi[0], size[1] / dpi[1]]
        s0 = next((i for i, a, b in paper if abs(a - inch[0]) < .01 and abs(b - inch[1]) < .01), 2022)
        pg["size"].combo(4025, [(i, S(i, "imgcmn")) for i, _a, _b in paper] + [(2022, S(2022, "imgcmn"))], s0)
        pg["size"].combo(4008, [("in", S(2026, "imgcmn")), ("mm", S(2027, "imgcmn")), ("px", S(2028, "imgcmn"))], "in")
        pg["size"].text(4036, "")
        st["busy2"] = False

        def res_now():
            out = []
            for e in (4031, 4033):
                try:
                    out.append(float(pg["res"].text(e).replace(",", ".")))
                except ValueError:
                    out.append(0)
            return out

        def show_size(*_):
            u, r = pg["size"].w[4008].get_active_id(), res_now()
            st["busy2"] = True
            for k, e in enumerate((4027, 4028)):
                pg["size"].text(e, str(round(inch[k] * r[k])) if u == "px" else "%.2f" % (inch[k] * UNITS[u]))
            st["busy2"] = False

        def pick_size(cb):
            i = int(cb.get_active_id() or 2022)
            for n, a, b in paper:
                if n == i:
                    inch[:] = [a, b]
                    show_size()

        def typed(k, e):
            if st["busy2"]:
                return
            try:
                v = float(e.get_text().replace(",", "."))
            except ValueError:
                return
            u = pg["size"].w[4008].get_active_id()
            inch[k] = v / max(1, res_now()[k]) if u == "px" else v / UNITS[u]
            pg["size"].w[4025].set_active_id("2022")
        for k, e in enumerate((4027, 4028)):
            pg["size"].w[e].set_editable(True)
            pg["size"].w[e].connect("changed", lambda w, k=k: typed(k, w))
        pg["size"].w[4025].connect("changed", pick_size)
        pg["size"].w[4008].connect("changed", show_size)
        show_size()
        names = (("type", "File Type"),) * bool(ftype) + (("color", "Color"), ("comp", "Compression"), ("res", "Resolution"), ("size", "Size"))
        d = sheet(self.win, title, [(t, pg[n]) for n, t in names])
        try:
            while d.run() == Gtk.ResponseType.OK:
                r = res_now()
                px = [round(inch[k] * r[k]) for k in (0, 1)]
                if not all(20 <= v <= 1200 for v in r) and list(r) != [float("%g" % round(v, 2)) for v in dpi]:
                    message(d, title, S(2050, "imgcmn"), "warning")
                elif not all(1 <= v <= 18000 for v in px):
                    message(d, title, S(2056, "imgcmn"), "warning")
                else:
                    return dict(type=cur_type(), kind=st["kind"], comp=st["comp"], dpi=r, size=px,
                                quality=int(pg["comp"].w[4022].get_active_id() or quality))
            return None
        finally:
            d.destroy()

    def new(self):
        if not self.confirm():
            return
        a = self.setup_sheet(S(230), "bw", "g4", (200, 200), (1700, 2200), 90, ftype="TIFF")
        if a:
            p = D.blank(a["kind"], *a["size"], a["dpi"], a["comp"])
            p.quality = a["quality"]
            self.set_doc(D.Document(None, [p], a["type"]), True)

    def page_properties(self):
        p = self.page
        a = self.setup_sheet("Page Properties", p.kind, p.comp, p.dpi, p.size, p.quality)
        if not a:
            return
        same = a["kind"] == p.kind and tuple(a["size"]) == p.size and all(abs(x - y) < .01 for x, y in zip(a["dpi"], p.dpi))
        if same and (a["comp"], a["quality"]) == (p.comp, p.quality):
            return

        def go(p):
            if not same:
                p.convert(a["kind"], a["dpi"], a["size"])
            p.comp, p.quality = a["comp"], a["quality"]
        self.change(go)

    def properties(self):
        """File > Properties: General and, for a TIFF, the Summary its author wrote into it."""
        d, w = self.doc, w2kdlg()
        g = w.DlgPage("imgadmin", 219)
        st = os.stat(d.path)
        when = lambda t: time.strftime("%A, %B %d, %Y %X", time.localtime(t))
        size = st.st_size
        for i, t in ((260, os.path.basename(d.path)), (261, {"TIFF": "TIFF Image Document", "BMP": "Bitmap Image", "JPEG": "JPG Image"}.get(
                d.fmt, "%s Image" % os.path.splitext(d.path)[1][1:].upper())),
                (262, filetools.shown_path(os.path.dirname(d.path))),
                (263, ("%.1fMB" % (size / 1048576) if size >= 1048576 else "%.1fKB" % (size / 1024)) + " ({:,} bytes)".format(size)),
                (265, when(getattr(st, "st_birthtime", st.st_ctime))), (266, when(st.st_mtime)), (267, when(st.st_atime))):
            g.text(i, t)
        g.hide(278)
        g.hide(264)
        img = g.w[274]
        img.set_from_icon_name("image-x-generic", Gtk.IconSize.DND)
        g.check(283, d.read_only)
        g.check(285, os.path.basename(d.path).startswith("."))
        for i in (283, 284, 285, 286):
            g.sensitive(i, False)
        pages = [("General", g)]
        if d.fmt == "TIFF":
            s = w.DlgPage("imgadmin", 2000)
            tag = lambda k: str(d.pages[0].tags.get(k, "") or "")
            for i, v in ((2100, tag(315)), (2104, tag(285)), (2103, tag(270))):
                s.text(i, v)
                s.w[i].set_editable(False)
            s.w[2102].set_editable(False)
            s.w[2101].set_editable(False)
            pages.append(("TIFF Summary", s))
        dl = sheet(self.win, os.path.basename(d.path) + " Properties", pages)
        dl.run()
        dl.destroy()

    def send(self):
        if (not self.doc.path or self.doc.dirty) and not self.save():
            return
        try:
            subprocess.Popen(["xdg-email", "--attach", self.doc.path])
        except OSError:
            message(self.win, APP, S(61842), "error")

    # ------------------------------------------------------------ pages
    def goto(self, n):
        if self.doc and 0 <= n < len(self.doc.pages) and n != self.n:
            self.end_text()
            self.drop_float()
            self.back, self.n = self.n, n
            self.show_page()
            self.update()

    def show_page(self):
        self.sel = self.float = self.mark = None
        self.view_cache = {}
        self.refit()
        for a in (self.sw.get_vadjustment(), self.sw.get_hadjustment()):
            a.set_value(0)
        self.layout_thumbs()
        self.show_thumb()

    def goto_text(self, t):
        n = len(self.doc.pages)
        if t.strip().isdigit() and 1 <= int(t) <= n:
            self.goto(int(t) - 1)
        else:
            message(self.win, APP, S(4066, "kodakimg", n), "warning")
        self.update()
        self.area.grab_focus()

    def goto_dialog(self):
        n = len(self.doc.pages)
        d = dialog(self.win, "kodakimg", 133)
        p = d.page
        p.text(1003, str(self.n + 1))
        p.w[1000].set_active(True)
        p.updown(1004, 1003, 1, n)
        p.w[1003].connect("changed", lambda *_: p.w[1000].set_active(True))
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            t = p.text(1003).strip()
            to = 0 if p.check(1002) else n - 1 if p.check(1001) else int(t) - 1 if t.isdigit() else -1
            if 0 <= to < n:
                d.destroy()
                self.goto(to)
                return
            message(d, APP, S(4066, "kodakimg", n), "warning")
        d.destroy()

    def change(self, fn):
        """A change of this page that Undo takes back."""
        p = self.page
        self.drop_float()
        before = p.state()
        self.wait(True)
        try:
            fn(p)
        except MemoryError:
            p.restore(before)
            message(self.win, APP, S(11447), "error")
            return
        finally:
            self.wait(False)
        p.undo = p.undo[-9:] + [before]
        p.redo = []
        self.touched()

    def touched(self, look=True):
        self.doc.dirty = True
        self.sel = None
        if self.mark is not None and not any(a is self.mark for a in self.page.anns):
            self.mark = None
        self.redraw()

    def redraw(self):
        self.view_cache = {}
        self.thumbs.pop(id(self.page), None)
        self.refit()
        self.layout_thumbs()
        self.update()

    def undo(self, redo=False):
        self.float = None
        p = self.page
        a, b = (p.redo, p.undo) if redo else (p.undo, p.redo)
        b.append(p.state())
        p.restore(a.pop())
        self.mark = None
        self.touched()

    def redo(self):
        self.undo(True)

    def rotate_all(self, deg):
        if message(self.win, APP, S(17617), "question", ("Yes", "No")) != "Yes":
            return
        self.drop_float()
        for p in self.doc.pages:
            p.undo, p.redo = [], []
            p.rotate(deg)
        self.thumbs = {}
        self.touched()
        if self.doc.path and self.doc.fmt in D.SAVES.values():
            self.save()

    def delete_page(self):
        if message(self.win, APP, S(4078), "question", ("Yes", "No")) == "Yes":
            self.float = None
            del self.doc.pages[self.n]
            self.n, self.back = min(self.n, len(self.doc.pages) - 1), None
            self.show_page()
            self.touched()

    def add_pages(self, pages, append):
        at = len(self.doc.pages) if append else self.n
        self.drop_float()
        self.doc.pages[at:at] = pages
        self.back, self.n = None, at
        self.show_page()
        self.touched()

    def existing(self, append):
        path = self.ask_open(S(231 if append else 232))
        if not path:
            return
        if self.doc.path and os.path.exists(path) and os.path.samefile(path, self.doc.path):
            message(self.win, APP, S(4032 if append else 4031), "warning")
            return
        try:
            src = D.load(path)
        except Exception:
            message(self.win, APP, S(4038 if append else 4040), "error")
            return
        n, a, b = len(src.pages), 1, len(src.pages)
        if n > 1:
            d = dialog(self.win, "kodakimg", 134, title=S(231 if append else 232))
            p = d.page
            p.text(1006, S(240 if append else 239, "kodakimg", filetools.shown_path(path)))
            p.w[1006].set_line_wrap(True)
            p.w[1007].set_active(True)
            p.text(1009, "1")
            p.text(1010, str(n))
            for i in (1009, 1010):
                p.w[i].connect("changed", lambda *_: p.w[1008].set_active(True))
            d.show_all()
            ok = False
            while not ok and d.run() == Gtk.ResponseType.OK:
                if p.check(1007):
                    a, b, ok = 1, n, True
                    continue
                f, t = p.text(1009).strip(), p.text(1010).strip()
                if not (f.isdigit() and t.isdigit() and 1 <= int(f) <= n and 1 <= int(t) <= n):
                    message(d, APP, S(4066, "kodakimg", n), "warning")
                elif int(f) > int(t):
                    message(d, APP, S(4067), "warning")
                else:
                    a, b, ok = int(f), int(t), True
            d.destroy()
            if not ok:
                return
        self.add_pages(src.pages[a - 1:b], append)

    # ------------------------------------------------------------ zoom
    def px(self):
        """Screen pixels for one page pixel, across and down (a fax is 200 x 100 dots to the inch and still looks right)."""
        p = self.page
        return self.zoom, self.zoom * p.dpi[0] / p.dpi[1]

    def refit(self):
        p = self.page
        if p is None:
            self.area.set_size_request(1, 1)
            return False
        w, h = p.size
        a = self.sw.get_allocation()
        aw, ah = max(20, a.width - 4), max(20, a.height - 4)
        k = p.dpi[0] / p.dpi[1]
        if self.fit:
            fw, fh = aw / w, ah / (h * k)
            z = {"width": fw, "height": fh, "best": min(fw, fh), "actual": 96 / p.dpi[0]}[self.fit]
            if self.fit == "width" and h * k * z > ah:
                z = (aw - 17) / w
            elif self.fit == "height" and w * z > aw:
                z = (ah - 17) / (h * k)
            z = min(max(z, .02), 65)
            if abs(z - self.zoom) > 1e-6:
                self.zoom, self.view_cache = z, {}
                self.show_zoom()
        zx, zy = self.px()
        W, H = max(1, int(w * zx)), max(1, int(h * zy))
        if self.area.get_size_request() != (W, H):
            self.area.set_size_request(W, H)
            if self.edit:
                self.place_edit()
        self.area.queue_draw()
        return False

    def set_fit(self, k):
        self.fit = k
        self.refit()

    def set_zoom(self, z, at=None):
        if not .02 <= z <= 65:
            return
        p = self.page
        ha, va = self.sw.get_hadjustment(), self.sw.get_vadjustment()
        if at is None and p:
            zx, zy = self.px()
            at = ((ha.get_value() + ha.get_page_size() / 2) / zx, (va.get_value() + va.get_page_size() / 2) / zy)
        self.fit, self.zoom, self.view_cache = None, z, {}
        self.refit()
        if p:
            def centre():
                zx, zy = self.px()
                ha.set_value(at[0] * zx - ha.get_page_size() / 2)
                va.set_value(at[1] * zy - va.get_page_size() / 2)
                return False
            GLib.timeout_add(40, centre)
        self.show_zoom()

    def step_zoom(self, k):
        z = self.zoom * k
        if .02 <= z <= 65:
            self.set_zoom(z)
        else:
            message(self.win, APP, S(4076), "warning")

    def zoom_selection(self):
        x, y, w, h = self.sel
        a, k = self.sw.get_allocation(), self.page.dpi[0] / self.page.dpi[1]
        z = min((a.width - 20) / w, (a.height - 20) / (h * k))
        self.set_zoom(min(max(z, .02), 65), (x + w / 2, y + h / 2))

    def zoom_text(self, t):
        for i, k in ((206, "width"), (207, "height"), (208, "best"), (209, "actual")):
            if t == S(i):
                self.set_fit(k)
                self.update()
                return
        try:
            v = float(t.replace("%", "").replace(",", ".").strip())
        except ValueError:
            v = 0
        if 2 <= v <= 6500:
            self.set_zoom(v / 100)
        else:
            message(self.win, APP, S(4059), "warning")
        self.update()
        self.area.grab_focus()

    def zoom_custom(self):
        d = dialog(self.win, "kodakimg", 136)
        d.page.text(1023, "%g%%" % round(self.zoom * 100, 1))
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            try:
                v = float(d.page.text(1023).replace("%", "").replace(",", ".").strip())
            except ValueError:
                v = 0
            if 2 <= v <= 6500:
                self.set_zoom(v / 100)
                break
            message(d, APP, S(4059), "warning")
        d.destroy()

    def show_zoom(self):
        self.busy = True
        c = self.zoom_box
        if not getattr(c, "filled", False):
            for i in list(range(200, 210)):
                c.append(str(i), S(i))
            c.filled = True
        if self.doc is None:
            c.set_active(-1)
            c.get_child().set_text("")
        elif not c.get_child().has_focus():
            c.set_active(-1)
            c.get_child().set_text("%g%%" % round(self.zoom * 100, 1 if self.zoom < .1 else 0))
        self.busy = False
        return False

    def wheel(self, _w, ev):
        if not ev.state & CTRL or not self.doc:
            return False
        ok, _dx, dy = ev.get_scroll_deltas()
        up = ev.direction == Gdk.ScrollDirection.UP or (ok and dy < 0)
        if ok and dy or ev.direction in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.DOWN):
            z = self.zoom * (1.25 if up else .8)
            if .02 <= z <= 65:
                self.set_zoom(z)
                self.update()
        return True

    # ------------------------------------------------------------ drawing the page
    def shown(self):
        """The page at this zoom. Smaller than life it is averaged once and kept; larger it is drawn pixel by pixel."""
        p, sc = self.page, self.area.get_scale_factor()
        zx, zy = self.px()
        if zx * sc >= 1:
            return p.surface(), zx, zy
        key = (id(p), id(p.im), round(zx, 5), sc)
        if self.view_cache.get("key") != key:
            w, h = p.size
            size = (max(1, round(w * zx * sc)), max(1, round(h * zy * sc)))
            im = p.im
            if p.kind == "bw" and not self.opt("gray"):
                im = im.resize(size, Image.Resampling.NEAREST)
            else:
                im = D.flat(im)
                im = im.convert("L" if im.mode in ("1", "L") else "RGB")
                im = im.resize(size, Image.Resampling.BOX if min(w, h) > 3000 else Image.Resampling.LANCZOS, reducing_gap=2.0)
            self.view_cache = {"key": key, "s": D.to_surface(im)}
        s = self.view_cache["s"]
        w, h = p.size
        return s, w * zx / s.get_width(), h * zy / s.get_height()

    def draw_page(self, w, cr):
        fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), SHADOW if self.doc else WHITE)
        p = self.page
        if p is None:
            return True
        s, kx, ky = self.shown()
        zx, zy = self.px()
        cr.save()
        cr.rectangle(0, 0, int(p.size[0] * zx) or 1, int(p.size[1] * zy) or 1)
        cr.clip()
        cr.save()
        cr.scale(kx, ky)
        cr.set_source_surface(s, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST if kx >= 1 or kx * self.area.get_scale_factor() > .99 else cairo.FILTER_GOOD)
        cr.paint()
        cr.restore()
        cr.save()
        cr.scale(zx, zy)
        if self.show_ann:
            for a in p.anns:
                if not (self.edit and self.edit["a"] is a):
                    D.paint(cr, a, p.dpi[1])
        if self.float:
            f = self.float
            if len(f) < 4:
                f.append(D.to_surface(f[0]))
            cr.set_source_surface(f[3], f[1], f[2])
            cr.get_source().set_filter(cairo.FILTER_NEAREST if zx >= 1 else cairo.FILTER_GOOD)
            cr.paint()
        if self.drag and self.drag.get("new"):
            D.paint(cr, self.drag["new"], p.dpi[1])
        cr.restore()
        r = self.sel or (self.float and (self.float[1], self.float[2]) + self.float[0].size)
        if r:
            self.dashes(cr, r[0] * zx, r[1] * zy, r[2] * zx, r[3] * zy)
        if self.mark and self.show_ann:
            l, t, rr, b = self.box_of(self.mark)
            self.dashes(cr, l, t, rr - l, b - t)
            for x, y in self.handles(self.mark).values():
                fill(cr, x - 3, y - 3, 7, 7, BLACK)
                fill(cr, x - 2, y - 2, 5, 5, WHITE)
        cr.restore()
        return True

    @staticmethod
    def dashes(cr, x, y, w, h):
        x, y = int(x), int(y)
        w, h = max(1, int(w)), max(1, int(h))
        cr.set_line_width(1)
        for off, c in ((0, BLACK), (3, WHITE)):
            cr.set_source_rgb(*c)
            cr.set_dash([3, 3], off)
            cr.rectangle(x + .5, y + .5, w - 1, h - 1)
            cr.stroke()
        cr.set_dash([])

    def box_of(self, a):
        zx, zy = self.px()
        m = a.get("w", 1) / 2 if a["t"] in (D.LINE, D.FREE) else 0
        l, t, r, b = a["r"]
        return int((l - m) * zx) - 2, int((t - m) * zy) - 2, int((r + m) * zx) + 3, int((b + m) * zy) + 3

    def handles(self, a):
        l, t, r, b = self.box_of(a)
        r, b = r - 1, b - 1
        return {"nw": (l, t), "n": ((l + r) // 2, t), "ne": (r, t), "e": (r, (t + b) // 2), "se": (r, b), "s": ((l + r) // 2, b),
                "sw": (l, b), "w": (l, (t + b) // 2)}

    # ------------------------------------------------------------ pointer
    def set_tool(self, t):
        self.drop_float()
        if t == "stamp" and not self.choose_stamp():
            return
        self.tool = None if t == self.tool and t in ("drag", "image", "select") else t
        self.sel = self.mark = None
        self.cursor()

    def cursor(self, name=None):
        w = self.area.get_window()
        if w:
            name = name or {"drag": "grab", None: None, "select": None, "text": "text"}.get(self.tool, "crosshair")
            w.set_cursor(Gdk.Cursor.new_from_name(w.get_display(), name) if name else None)

    def pt(self, ev):
        zx, zy = self.px()
        w, h = self.page.size
        return min(max(ev.x / zx, 0), w - 1), min(max(ev.y / zy, 0), h - 1)

    def hit(self, ev):
        if not self.show_ann:
            return None
        for a in reversed(self.page.anns):
            l, t, r, b = self.box_of(a)
            if l <= ev.x < r and t <= ev.y < b:
                return a
        return None

    def press(self, _w, ev):
        self.area.grab_focus()
        if self.page is None:
            return True
        self.end_text()
        x, y = self.pt(ev)
        a = self.hit(ev)
        if ev.button == 3:
            inside = self.sel and self.sel[0] <= x < self.sel[0] + self.sel[2] and self.sel[1] <= y < self.sel[1] + self.sel[3]
            if self.tool == "select" and a is not None:
                self.mark = a
                self.update()
                self.popup(CTX_ANN, ev)
            else:
                self.popup(CTX_SEL if inside or self.float else CTX_PAGE, ev)
            return True
        if ev.button != 1:
            return False
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            if self.tool == "select" and a is not None and a["t"] in D.WORDS and a["t"] != D.STAMP:
                self.mark, self.drag = a, None
                self.edit_mark()
            return True
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        if self.float:
            f = self.float
            if f[1] <= x < f[1] + f[0].width and f[2] <= y < f[2] + f[0].height:
                self.drag = {"float": (x - f[1], y - f[2])}
                return True
            self.drop_float()
            self.update()
        k = self.tool
        if k == "drag":
            ha, va = self.sw.get_hadjustment(), self.sw.get_vadjustment()
            self.drag = {"hand": (ev.x_root, ev.y_root, ha.get_value(), va.get_value())}
            self.cursor("grabbing")
        elif k == "image":
            self.sel, self.drag = None, {"sel": (x, y)}
        elif k == "select":
            if self.mark is not None:
                for n, (hx, hy) in self.handles(self.mark).items():
                    if abs(ev.x - hx) < 5 and abs(ev.y - hy) < 5:
                        self.drag = {"size": n, "from": (x, y), "r": list(self.mark["r"]), "pts": self.mark.get("pts"),
                                     "before": self.page.state()}
                        return True
            self.mark = a
            if a is not None:
                self.drag = {"move": (x, y), "r": list(a["r"]), "pts": a.get("pts"), "before": self.page.state()}
        elif k == "stamp":
            self.put_stamp(x, y)
        elif k == "file":
            self.text_file(x, y)
        elif k:
            m = self.marks[k]
            n = {"t": MARK[k], "r": [x, y, x, y], "time": time.time(), **{c: v for c, v in m.items() if c != "font"}}
            if "font" in m:
                n["font"] = dict(m["font"])
            if k == "high":
                n["hl"] = True
            if k in ("free", "line"):
                n["pts"] = [(x, y), (x, y)]
            self.drag = {"new": n, "from": (x, y)}
        self.update()
        return True

    def motion(self, _w, ev):
        d = self.drag
        if not d or self.page is None:
            if self.page and self.tool == "select" and self.mark is not None:
                for n, (hx, hy) in self.handles(self.mark).items():
                    if abs(ev.x - hx) < 5 and abs(ev.y - hy) < 5:
                        self.cursor({"n": "ns-resize", "s": "ns-resize", "e": "ew-resize", "w": "ew-resize", "nw": "nwse-resize",
                                     "se": "nwse-resize", "ne": "nesw-resize", "sw": "nesw-resize"}[n])
                        return True
                self.cursor("move" if self.hit(ev) is self.mark else None)
            return True
        x, y = self.pt(ev)
        if "hand" in d:
            x0, y0, h, v = d["hand"]
            self.sw.get_hadjustment().set_value(h - ev.x_root + x0)
            self.sw.get_vadjustment().set_value(v - ev.y_root + y0)
            return True
        if "float" in d:
            self.float[1], self.float[2] = round(x - d["float"][0]), round(y - d["float"][1])
        elif "sel" in d:
            x0, y0 = d["sel"]
            l, t = int(min(x, x0)), int(min(y, y0))
            r, b = int(max(x, x0)) + 1, int(max(y, y0)) + 1
            self.sel = (l, t, r - l, b - t) if r - l > 1 and b - t > 1 else None
        elif "move" in d:
            dx, dy = x - d["move"][0], y - d["move"][1]
            m, r = self.mark, d["r"]
            m["r"] = [r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy]
            if d["pts"]:
                m["pts"] = [(a + dx, b + dy) for a, b in d["pts"]]
            d["did"] = True
        elif "size" in d:
            m, r, n = self.mark, list(d["r"]), d["size"]
            dx, dy = x - d["from"][0], y - d["from"][1]
            if "w" in n:
                r[0] = min(r[0] + dx, r[2] - 2)
            if "e" in n:
                r[2] = max(r[2] + dx, r[0] + 2)
            if "n" in n:
                r[1] = min(r[1] + dy, r[3] - 2)
            if "s" in n:
                r[3] = max(r[3] + dy, r[1] + 2)
            o = d["r"]
            if d["pts"]:
                fx, fy = (r[2] - r[0]) / max(1, o[2] - o[0]), (r[3] - r[1]) / max(1, o[3] - o[1])
                m["pts"] = [(r[0] + (a - o[0]) * fx, r[1] + (b - o[1]) * fy) for a, b in d["pts"]]
            m["r"], d["did"] = r, True
        elif "new" in d:
            n, (x0, y0) = d["new"], d["from"]
            if n["t"] == D.FREE:
                n["pts"].append((x, y))
            elif n["t"] == D.LINE:
                n["pts"][1] = (x, y)
            if n.get("pts"):
                xs, ys = [p[0] for p in n["pts"]], [p[1] for p in n["pts"]]
                n["r"] = [min(xs), min(ys), max(xs), max(ys)]
            else:
                n["r"] = [min(x, x0), min(y, y0), max(x, x0), max(y, y0)]
        self.area.queue_draw()
        return True

    def release(self, _w, ev):
        d, self.drag = self.drag, None
        if not d or ev.button != 1:
            return True
        if "hand" in d:
            self.cursor()
        elif d.get("did"):
            self.push(d["before"])
        elif "new" in d:
            n = d["new"]
            l, t, r, b = n["r"]
            z = self.px()[0]
            if n["t"] in D.WORDS:
                if (r - l) * z < 8 or (b - t) * z < 8:          # a click: a field of ordinary size
                    k = self.page.dpi[1] / 96
                    n["r"] = [l, t, min(l + 200 * k, self.page.size[0]), min(t + (80 if n["t"] == D.NOTE else 24) * k, self.page.size[1])]
                self.type_text(n, True)
            elif n.get("pts") and len(n["pts"]) > 1 and (r - l) + (b - t) > 0 or (r - l) * z > 2 and (b - t) * z > 2:
                self.change(lambda p: p.anns.append(n))
        self.update()
        return True

    def push(self, before):
        self.page.undo = self.page.undo[-9:] + [before]
        self.page.redo = []
        m = self.mark
        self.touched()
        self.mark = m

    # ------------------------------------------------------------ text annotations
    def type_text(self, a, new):
        tv = Gtk.TextView()
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.set_accepts_tab(False)
        f, z = a["font"], self.px()[1] * self.page.dpi[1] / 72
        css = Gtk.CssProvider()
        c = a.get("c2", (0, 0, 0)) if a["t"] == D.NOTE else a["c1"]
        bg = a["c1"] if a["t"] == D.NOTE else (255, 255, 255)
        css.load_from_data(("textview, textview text { font-family: '%s'; font-size: %.2fpx; font-weight: %s; font-style: %s; color: "
                            "rgb%s; background-color: rgb%s; caret-color: rgb%s; }" % (
                                f["face"].replace("'", ""), max(4, f["size"] * z), "bold" if f.get("bold") else "normal",
                                "italic" if f.get("italic") else "normal", tuple(c), tuple(bg), tuple(c))).encode())
        tv.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 10)
        tv.get_buffer().set_text(a.get("text", ""))
        fr = Gtk.Frame()
        fr.set_shadow_type(Gtk.ShadowType.NONE)
        fr.add(tv)
        fr.set_halign(Gtk.Align.START)
        fr.set_valign(Gtk.Align.START)
        self.edit = {"a": a, "tv": tv, "w": fr, "new": new}
        self.over.add_overlay(fr)
        self.place_edit()
        fr.show_all()
        tv.grab_focus()
        self.area.queue_draw()

    def place_edit(self):
        e = self.edit
        zx, zy = self.px()
        l, t, r, b = e["a"]["r"]
        e["w"].set_margin_start(int(l * zx))
        e["w"].set_margin_top(int(t * zy))
        e["w"].set_size_request(max(20, int((r - l) * zx)), max(16, int((b - t) * zy)))

    def drop_edit(self):
        e, self.edit = self.edit, None
        if e:
            self.over.remove(e["w"])
            e["w"].destroy()
        return e

    def end_text(self):
        if not self.edit:
            return
        b = self.edit["tv"].get_buffer()
        text = b.get_text(b.get_start_iter(), b.get_end_iter(), False).rstrip()
        e = self.drop_edit()
        a = e["a"]
        self.area.grab_focus()
        if text == a.get("text", "") or (e["new"] and not text):
            self.area.queue_draw()
            return

        def go(p):
            if e["new"]:
                p.anns.append(a)
            a["text"] = text
            rot = a.get("rot", 0)
            l, t, r, b_ = a["r"]
            if a["t"] != D.NOTE and rot in (0, 180):
                a["r"][3] = max(t + D.measure(a, p.dpi[1], r - l)[1], b_ if a["t"] == D.NOTE else t + 1)
        if not text:
            self.change(lambda p: p.anns.remove(a))
        else:
            self.change(go)

    def edit_mark(self):
        a = self.mark
        if a["t"] == D.STAMP:
            return
        self.type_text(a, False)

    def text_file(self, x, y):
        path = self.ask_open(S(531, "imgedit"), [(S(532, "imgedit"), "*.txt"), (S(533, "imgedit"), "*")])
        if not path:
            return
        try:
            with open(path, "rb") as f:
                text = filetools.decode_text(f.read(32768))[0]
        except OSError:
            message(self.win, APP, S(11446), "error")
            return
        m, p = self.marks["file"], self.page
        a = {"t": D.TEXTFILE, "text": text.rstrip().replace("\0", ""), "time": time.time(), "c1": m["c1"], "font": dict(m["font"]),
             "r": [x, y, x, y]}
        w, h = D.measure(a, p.dpi[1])
        if x + w > p.size[0]:
            w = max(20, p.size[0] - x)
            w, h = w, D.measure(a, p.dpi[1], w)[1]
        a["r"] = [x, y, x + w, y + h]
        if a["text"]:
            self.change(lambda p: p.anns.append(a))

    # ------------------------------------------------------------ rubber stamps
    def stamps(self):
        try:
            v = json.loads(self.sec.get("stamps", ""))
            if isinstance(v, list):
                return [s for s in v if isinstance(s, dict) and s.get("name")]
        except ValueError:
            pass
        return [dict(s) for s in STAMPS]

    def choose_stamp(self):
        d = dialog(self.win, "oiui400", "RUBBERSTAMPATTRIBDLG", closers=())
        p, st = d.page, self.stamps()
        tv = p.w[752]
        model = tv.get_model()

        def fill_(sel=0):
            model.clear()
            for s in st:
                model.append([None, s["name"], None])
            if st:
                tv.set_cursor(Gtk.TreePath(max(0, min(sel, len(st) - 1))))
            show()

        def cur():
            path = tv.get_cursor()[0]
            return path[0] if path and path[0] < len(st) else None

        def show(*_):
            k = cur()
            if k is not None:
                s = st[k]
                p.text(753, S(34, "oiui400") + filetools.shown_path(s["file"]) if s.get("file") else
                       S(35, "oiui400") + D.stamp_text(s["text"]))
            else:
                p.text(753, "")
            for i in (745, 746, 1):
                p.sensitive(i, k is not None)

        def make(old, image):
            s = self.stamp_dialog(d, old, image, [x["name"] for x in st if x is not old])
            if s:
                if old:
                    st[st.index(old)] = s
                else:
                    st.append(s)
                st.sort(key=lambda x: x["name"].lower())
                self.put("stamps", json.dumps(st))
                fill_(next(n for n, x in enumerate(st) if x is s))

        def delete():
            k = cur()
            if message(d, S(10, "oiui400"), S(11, "oiui400"), "warning", ("Yes", "No"), "No") == "Yes":
                del st[k]
                self.put("stamps", json.dumps(st))
                fill_(k)
        p.w[753].set_line_wrap(True)
        tv.connect("cursor-changed", show)
        tv.connect("row-activated", lambda *_: d.response(Gtk.ResponseType.OK))
        p.click(769, lambda: make(None, False))
        p.click(767, lambda: make(None, True))
        p.click(745, delete)
        p.click(746, lambda: make(st[cur()], bool(st[cur()].get("file"))))
        last = self.stamp["name"] if self.stamp else None
        fill_(next((n for n, s in enumerate(st) if s["name"] == last), 0))
        d.show_all()
        tv.grab_focus()
        r = d.run()
        k = cur()
        d.destroy()
        if r != Gtk.ResponseType.OK or k is None:
            return False
        self.stamp = st[k]
        return True

    def stamp_dialog(self, parent, old, image, others):
        s = dict(old or {"font": dict(FONT, size=24, bold=True), "c1": (255, 0, 0)})
        d = dialog(parent, "oiui400", "IMAGESTAMPEDITDLG" if image else "RUBBERSTAMPEDITDLG",
                   title=S({(0, 0): 37, (1, 0): 38, (0, 1): 61, (1, 1): 59}[int(bool(old)), int(image)], "oiui400"))
        p = d.page
        p.text(751, s.get("name", ""))
        field = 772 if image else 770
        p.text(field, filetools.shown_path(s["file"]) if image and s.get("file") else s.get("file" if image else "text", ""))
        if image:
            def browse():
                f = self.ask_open(S(52, "oiui400"))
                if f:
                    p.text(772, filetools.shown_path(f))
            p.click(1005, browse)
        else:
            def ins(t):
                e = p.w[770]
                e.insert_text(t, e.get_position())
                e.set_position(e.get_position() + 2)
            p.click(763, lambda: ins("%x"))
            p.click(762, lambda: ins("%X"))

            def font():
                f = self.ask_font(d, s.get("font") or FONT, S(42, "oiui400"))
                if f:
                    s["font"] = f
            p.click(743, font)
        d.show_all()
        out = None
        while out is None and d.run() == Gtk.ResponseType.OK:
            name, v = p.text(751).strip(), p.text(field).strip()
            bad = 13062 if not name else 13064 if name in others else (13073 if image else 13063) if not v else 0
            if not bad and image:
                v = filetools.real_path(v)
                try:
                    D.load(v)
                except Exception:
                    bad = 13073
            if bad:
                message(d, APP, S(bad, "oiui400").strip(), "warning")
                continue
            s["name"] = name
            s["file" if image else "text"] = v
            out = s
        d.destroy()
        return out

    def put_stamp(self, x, y):
        s, p = self.stamp, self.page
        if not s:
            return
        if s.get("file"):
            try:
                im = D.flat(D.load(s["file"]).pages[0].im).convert("RGB")
            except Exception:
                message(self.win, APP, S(11513), "warning")
                return
            a = {"t": D.IMAGE, "dib": D.dib_of(im), "name": os.path.basename(s["file"]), "r": [x, y, x + im.width, y + im.height]}
        else:
            a = {"t": D.STAMP, "text": D.stamp_text(s["text"]), "c1": tuple(s.get("c1", (255, 0, 0))),
                 "font": dict(s.get("font") or dict(FONT, size=24, bold=True)), "r": [x, y, x, y]}
            w, h = D.measure(a, p.dpi[1])
            a["r"] = [x, y, x + w, y + h]
        a["time"] = time.time()
        self.change(lambda p: p.anns.append(a))

    # ------------------------------------------------------------ colours, widths and fonts of annotations
    def ask_font(self, parent, font, title=None):
        from . import fontdlg
        return fontdlg.choose(parent, font)

    def ask_mark(self, kind, m):
        """The properties dialog of one kind of annotation; changes m. False = Cancel."""
        name = {"line": "LINEDIA", "free": "LINEDIA", "hollow": "LINEDIATR", "high": "RECTDIA", "filled": "RECTDIATR"}.get(kind, "NOTEDIA")
        title = S({"line": 1, "free": 3, "hollow": 5, "filled": 6, "high": 7, "text": 39, "file": 40}.get(kind, 0), "oiui400")
        col = [tuple(m["c1"])]
        cells = Gtk.DrawingArea()

        def draw(w, cr):
            W, H = w.get_allocated_width() // 8, w.get_allocated_height() // 2
            for n, c in enumerate(PALETTE):
                x, y = n % 8 * W, n // 8 * H
                sunken(cr, x + 3, y + 3, W - 6, H - 6, tuple(v / 255 for v in c))
                if c == col[0]:
                    edge(cr, x + 1, y + 1, W - 2, H - 2, BLACK, BLACK)
            return True

        def pick(w, ev):
            W, H = w.get_allocated_width() // 8, w.get_allocated_height() // 2
            n = min(7, int(ev.x // W)) + 8 * min(1, int(ev.y // H))
            col[0] = PALETTE[n]
            w.queue_draw()
            return True
        cells.connect("draw", draw)
        cells.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        cells.connect("button-press-event", pick)
        d = dialog(self.win, "oiui400", name, title=title or None, custom={764: lambda c: cells})
        p = d.page
        if kind in ("text", "file"):
            p.text(749, "&Color:".replace("&", ""))
        if 1001 in p.w:
            p.text(1001, str(m.get("w", 1)))
            p.updown(1003, 1001, 1, 999)
        if 1010 in p.w:
            p.check(1010, m.get("tr", False))
        font = [dict(m["font"])] if "font" in m else None

        def palette():
            from .colordlg import choose
            c = choose(d, tuple(v / 255 for v in col[0]))
            if c:
                col[0] = tuple(round(v * 255) for v in c[:3])
                cells.queue_draw()
        p.click(742, palette)
        if 743 in p.w and font:
            def f():
                n = self.ask_font(d, font[0])
                if n:
                    font[0] = n
            p.click(743, f)
        d.show_all()
        ok = False
        while not ok and d.run() == Gtk.ResponseType.OK:
            t = p.text(1001).strip() if 1001 in p.w else "1"
            if not t.isdigit() or not 1 <= int(t) <= 999:
                message(d, APP, S(108, "imgedit"), "warning")
                continue
            ok = True
            m["c1"] = col[0]
            if 1001 in p.w:
                m["w"] = int(t)
            if 1010 in p.w:
                m["tr"] = p.check(1010)
            if font:
                m["font"] = font[0]
        d.destroy()
        return ok

    def tool_properties(self, kind):
        if kind == "stamp":
            self.choose_stamp()
        elif self.ask_mark(kind, self.marks[kind]):
            self.put("tool_" + kind, json.dumps(self.marks[kind]))

    def mark_properties(self):
        a = self.mark
        kind = {D.LINE: "line", D.FREE: "free", D.HOLLOW: "hollow", D.FILLED: "high" if a.get("hl") else "filled", D.TEXT: "text",
                D.NOTE: "note", D.TEXTFILE: "file", D.STAMP: "text"}.get(a["t"])
        if kind is None:
            return
        before = self.page.state()
        if self.ask_mark(kind, a):
            if a["t"] in (D.TEXT, D.STAMP, D.TEXTFILE) and a.get("rot", 0) == 0:
                l, t, r, _b = a["r"]
                w, h = D.measure(a, self.page.dpi[1], 0 if a["t"] == D.STAMP else r - l)
                a["r"] = [l, t, l + w if a["t"] == D.STAMP else r, t + h]
            self.push(before)

    def toggle_ann(self):
        self.show_ann = not self.show_ann
        if not self.show_ann:
            self.mark = None
            if self.tool not in ("drag", "image"):
                self.tool = None

    def permanent(self):
        self.mark = None
        self.change(lambda p: p.burn())

    # ------------------------------------------------------------ clipboard
    def to_clip(self, im):
        from gi.repository import GdkPixbuf
        im = D.flat(im).convert("RGB")
        pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(im.tobytes()), GdkPixbuf.Colorspace.RGB, False, 8, *im.size, im.width * 3)
        c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        c.set_image(pb)
        c.set_can_store(None)                    # else store() does nothing
        c.store()
        self.clip = None

    def copy(self):
        if self.edit:
            self.edit["tv"].emit("copy-clipboard")
        elif self.mark is not None:
            self.clip = dict(self.mark)
        elif self.float:
            self.to_clip(self.float[0])
        elif self.sel:
            x, y, w, h = self.sel
            self.to_clip(self.page.im.crop((x, y, x + w, y + h)))

    def copy_page(self):
        self.to_clip(self.page.im)

    def cut(self):
        if self.edit:
            self.edit["tv"].emit("cut-clipboard")
            return
        self.copy()
        self.clear()

    def clear(self):
        if self.edit:
            return
        if self.float:
            self.float = None
        elif self.mark is not None:
            m, self.mark = self.mark, None
            self.change(lambda p: p.anns.__setitem__(slice(None), [a for a in p.anns if a is not m]))
        elif self.sel:
            x, y, w, h = self.sel

            def go(p):
                im = p.im.copy()
                if p.kind in ("bw", "gray16", "gray256") and im.mode in ("1", "L"):
                    im.paste(255, (x, y, x + w, y + h))
                else:
                    im = D.flat(im).convert("RGB")
                    im.paste((255, 255, 255), (x, y, x + w, y + h))
                    im = D.to_kind(im, p.kind)
                p.im = im
                p.changed()
            self.change(go)

    def paste(self):
        if self.edit:
            self.edit["tv"].emit("paste-clipboard")
            return
        if self.clip is not None:
            a = dict(self.clip)
            l, t, r, b = a["r"]
            a["r"] = [0, 0, r - l, b - t]
            if a.get("pts"):
                a["pts"] = [(x - l, y - t) for x, y in a["pts"]]
            self.change(lambda p: p.anns.append(a))
            self.tool, self.mark = "select", a
            return
        pb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_image()
        if pb is None:
            message(self.win, APP, S(4016), "warning")
            return
        im = D.from_pixbuf(pb)
        w, h = self.page.size
        if im.width > w or im.height > h:
            r = message(self.win, APP, S(101), "question", ("Yes", "No", "Cancel"))
            if r not in ("Yes", "No"):
                return
            if r == "Yes":
                p = self.page
                self.change(lambda p: p.convert(p.kind, p.dpi, (max(w, im.width), max(h, im.height))))
        self.drop_float()
        zx, zy = self.px()
        self.sel = self.mark = None
        self.float = [im, int(self.sw.get_hadjustment().get_value() / zx), int(self.sw.get_vadjustment().get_value() / zy)]
        self.tool = "image"

    def drop_float(self):
        """The pasted picture becomes part of the page."""
        f, self.float = self.float, None
        if not f:
            return

        def go(p):
            im = D.flat(p.im)
            im = im.copy() if im.mode in ("RGB", "L") else im.convert("RGB")
            im.paste(f[0] if im.mode == "RGB" else f[0].convert("L"), (f[1], f[2]))
            p.im = D.to_kind(im, p.kind)
            p.changed()
        self.change(go)

    # ------------------------------------------------------------ thumbnails
    def thumb_wh(self):
        return self.num("thumb_w", 85), self.num("thumb_h", 110)

    def set_view(self, v):
        self.end_text()
        self.view = v
        self.mark = self.sel = None
        self.frames["t"].set_visible(v != "one" and self.doc is not None)
        self.frames["p"].set_visible(v != "thumbs" or self.doc is None)
        self.panes.child_set_property(self.frames["t"], "expand", v == "thumbs")
        self.tsw.set_size_request(self.thumb_wh()[0] + 46 if v == "both" else -1, -1)
        self.layout_thumbs()
        self.show_thumb()
        GLib.idle_add(self.refit)

    def cell(self, n):
        w, h = self.thumb_wh()
        W, H = w + 24, h + 34
        per = max(1, (self.tsw.get_allocated_width() - 4) // W)
        return n % per * W, n // per * H, W, H, per

    def layout_thumbs(self):
        if self.doc and self.view != "one":
            _x, _y, W, H, per = self.cell(0)
            size = (W, H * ((len(self.doc.pages) + per - 1) // per))
            if self.tarea.get_size_request() != size:
                self.tarea.set_size_request(*size)
            self.tarea.queue_draw()
        return False

    def show_thumb(self):
        if self.doc and self.view != "one":
            _x, y, _w, H, _p = self.cell(self.n)
            self.tsw.get_vadjustment().clamp_page(y, y + H)

    def refresh_thumbs(self):
        self.thumbs = {}
        self.tarea.queue_draw()

    def thumb(self, p):
        w, h = self.thumb_wh()
        key = id(p)
        if key not in self.thumbs:
            sc = self.tarea.get_scale_factor()
            k = p.dpi[0] / p.dpi[1]
            f = min(w / p.size[0], h / (p.size[1] * k))
            size = max(1, int(p.size[0] * f)), max(1, int(p.size[1] * k * f))
            im = D.flat(p.im)
            im = im.convert("L" if im.mode in ("1", "L") else "RGB").resize((size[0] * sc, size[1] * sc), Image.Resampling.BOX, reducing_gap=2)
            s = D.to_surface(im)
            if p.anns:
                cr = cairo.Context(s)
                cr.scale(size[0] * sc / p.size[0], size[1] * sc / p.size[1])
                for a in p.anns:
                    D.paint(cr, a, p.dpi[1])
            self.thumbs[key] = (s, size)
        return self.thumbs[key]

    def draw_thumbs(self, w, cr):
        fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), WHITE)
        if not self.doc:
            return True
        ok, clip = Gdk.cairo_get_clip_rectangle(cr)
        tw, th = self.thumb_wh()
        for n, p in enumerate(self.doc.pages):
            x, y, W, H, _per = self.cell(n)
            if ok and (y > clip.y + clip.height or y + H < clip.y):
                continue
            s, size = self.thumb(p)
            bx, by = x + 12 + (tw - size[0]) // 2, y + 8 + (th - size[1]) // 2
            if n == self.n:
                fill(cr, bx - 4, by - 4, size[0] + 8, size[1] + 8, NAVY)
            fill(cr, bx - 1, by - 1, size[0] + 2, size[1] + 2, BLACK)
            cr.save()
            cr.translate(bx, by)
            cr.scale(size[0] / s.get_width(), size[1] / s.get_height())
            cr.set_source_surface(s, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
            cr.restore()
            draw_text(cr, w, str(n + 1), x + 12, y + th + 15, BLACK, align="center", w=tw)
        return True

    def thumb_press(self, _w, ev):
        self.tarea.grab_focus()
        for n in range(len(self.doc.pages)):
            x, y, W, H, _p = self.cell(n)
            if x <= ev.x < x + W and y <= ev.y < y + H:
                self.goto(n)
                if ev.button == 3:
                    self.popup(CTX_THUMB, ev)
                elif ev.type == Gdk.EventType._2BUTTON_PRESS:
                    self.set_view("one")
                    self.update()
                break
        self.tarea.queue_draw()
        return True

    def thumb_size(self):
        w, h = self.thumb_wh()
        st = {"w": w, "h": h, "busy": False}
        box = Gtk.DrawingArea()

        def draw(a, cr):
            sunken(cr, 0, 0, a.get_allocated_width(), a.get_allocated_height(), WHITE)
            cr.rectangle(2, 2, a.get_allocated_width() - 4, a.get_allocated_height() - 4)
            cr.clip()
            fill(cr, 6, 6, st["w"], st["h"], FACE)
            edge(cr, 6, 6, st["w"], st["h"], BLACK, BLACK)
            fill(cr, 6 + st["w"] - 3, 6 + st["h"] - 3, 6, 6, BLACK)
            return True
        d = dialog(self.win, "imgthumb", 201, custom={221: lambda c: box})
        p = d.page
        ratios = [(i, S(i, "imgthumb").split("\t")) for i in range(102, 113)]
        p.combo(204, [(i, t[0]) for i, t in ratios], 104)

        def ratio():
            i = int(p.w[204].get_active_id() or 104)
            if i == 102 and self.page:
                q = self.page
                return q.size[0] / (q.size[1] * q.dpi[0] / q.dpi[1])
            if i == 103:
                return w / h
            t = dict(ratios)[i]
            if len(t) > 1:
                a, b = t[1].split("x")
                return int(a) / int(b)
            return None

        def show(skip=None):
            st["busy"] = True
            for i, k in ((205, "w"), (206, "h")):
                if i != skip:
                    p.text(i, str(st[k]))
            st["busy"] = False
            box.queue_draw()

        def typed(i, k):
            t = p.text(i).strip()
            if st["busy"] or not t.isdigit():
                return
            st[k] = min(500, int(t))
            r = ratio()
            if r and st[k]:
                o = "h" if k == "w" else "w"
                st[o] = max(1, round(st[k] / r if k == "w" else st[k] * r))
            show(i)

        def drag(_w, ev):
            if ev.state & Gdk.ModifierType.BUTTON1_MASK or ev.type == Gdk.EventType.BUTTON_PRESS:
                st["w"], st["h"] = (min(500, max(50, int(v) - 6)) for v in (ev.x, ev.y))
                r = ratio()
                if r:
                    st["h"] = max(1, round(st["w"] / r))
                show()
            return True
        box.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
        box.connect("draw", draw)
        box.connect("motion-notify-event", drag)
        p.w[205].connect("changed", lambda *_: typed(205, "w"))
        p.w[206].connect("changed", lambda *_: typed(206, "h"))

        def ratio_picked(*_):
            r = ratio()
            if r:
                st["h"] = max(50, min(500, round(st["w"] / r)))
                show()
        p.w[204].connect("changed", ratio_picked)
        show()
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            if not 50 <= st["w"] <= 500:
                message(d, APP, S(148, "imgthumb").replace("ThumbWidth", "Width"), "warning")
            elif not 50 <= st["h"] <= 500:
                message(d, APP, S(149, "imgthumb").replace("ThumbHeight", "Height"), "warning")
            else:
                self.put("thumb_w", st["w"])
                self.put("thumb_h", st["h"])
                self.thumbs = {}
                self.set_view(self.view)
                break
        d.destroy()

    # ------------------------------------------------------------ view and options
    def gray(self):
        self.put("gray", not self.opt("gray"))
        self.view_cache = {}

    def toolbars(self):
        d = dialog(self.win, "kodakimg", 175)
        p = d.page
        rows = {1065: "std", 1061: "img", 1063: "ann", 1062: "scan", 1059: "full", 1027: "color", 1029: "large", 1060: "tips"}
        for i, k in rows.items():
            p.check(i, self.opt(k))
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            for i, k in rows.items():
                self.put(k, p.check(i))
            self.apply_bars()
        d.destroy()

    def options(self):
        d = dialog(self.win, "kodakimg", 152)
        p = d.page
        p.combo(1025, [(i, S(i)) for i in range(200, 210)], self.num("open_zoom", 208))
        p.check(1030, self.opt("bars"))
        cur = self.sec.get("default_folder", "") or GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or GLib.get_home_dir()
        p.text(1082, filetools.shown_path(cur))
        p.hide(1084)                                    # Imaging Preview is not part of this system: there is nothing to choose
        for i in (3, 4):
            p.hide(i)
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            t = p.text(1082).strip()
            path = filetools.real_path(t)
            if not os.path.isdir(path):
                message(d, APP, S(61485, "kodakimg", t), "warning")
                continue
            self.put("default_folder", path)
            self.sec["folder"] = path
            self.put("open_zoom", p.w[1025].get_active_id())
            self.put("bars", p.check(1030))
            break
        d.destroy()
        pol = Gtk.PolicyType.AUTOMATIC if self.opt("bars") else Gtk.PolicyType.EXTERNAL
        self.sw.set_policy(pol, pol)

    def toggle_full(self):
        if self.full:
            self.win.unfullscreen()
            self.full.destroy()
            self.full = None
        else:
            self.win.fullscreen()
            w = self.full = Gtk.Window(title=S(246), transient_for=self.win)
            w.set_type_hint(Gdk.WindowTypeHint.UTILITY)
            w.set_resizable(False)
            w.set_skip_taskbar_hint(True)
            w.set_accept_focus(False)
            b = Gtk.Button(label="Close " + S(246))
            b.connect("clicked", lambda *_: (self.toggle_full(), self.update()))
            w.add(b)
            w.connect("delete-event", lambda *_: (self.toggle_full(), self.update()) and True)
            w.show_all()
            g = self.win.get_screen()
            w.move(g.get_width() - 160, 8)
        on = self.full is None
        self.menubar.set_visible(on)
        self.status.set_visible(on)
        self.apply_bars()

    def on_state(self, _w, ev):
        if self.full and ev.changed_mask & Gdk.WindowState.FULLSCREEN and not ev.new_window_state & Gdk.WindowState.FULLSCREEN:
            GLib.idle_add(lambda: self.full and self.toggle_full())
        return False

    def on_key(self, _w, ev):
        k, st = Gdk.keyval_name(ev.keyval) or "", ev.state & (SHIFT | CTRL)
        f = self.win.get_focus()
        if self.edit and f is self.edit["tv"]:
            if k == "Escape":
                self.end_text()
                return True
            return False if st & CTRL and k in ("s", "p") else f.event(ev)
        if isinstance(f, Gtk.Entry) and not (st & CTRL and k in ("o", "s", "p", "n")):
            if k == "Escape":
                self.area.grab_focus()
                self.update()
                return True
            return f.event(ev)
        if k == "F1":
            self.help()
        elif k == "Escape":
            if self.full:
                self.toggle_full()
            else:
                self.drag = None
                self.drop_float()
                self.sel = self.mark = self.tool = None
                self.cursor()
            self.update()
        elif (k, st) in ((("Insert"), CTRL), (("Insert"), SHIFT), (("Delete"), SHIFT)):
            self.run({("Insert", CTRL): 57634, ("Insert", SHIFT): 57637}.get((k, st), 57635))
        elif self.doc and not st and k in ("Page_Down", "Page_Up", "Up", "Down", "Left", "Right", "Home", "End"):
            sw = self.tsw if self.view == "thumbs" else self.sw
            if self.view == "thumbs" and k in ("Left", "Right", "Up", "Down"):
                per = self.cell(0)[4]
                self.goto(self.n + {"Left": -1, "Right": 1, "Up": -per, "Down": per}[k])
                return True
            a = sw.get_hadjustment() if k in ("Left", "Right") else sw.get_vadjustment()
            v, pg = a.get_value(), a.get_page_size()
            a.set_value({"Page_Down": v + pg * .9, "Page_Up": v - pg * .9, "Home": 0, "End": a.get_upper()}.get(
                k, v + (40 if k in ("Down", "Right") else -40)))
        else:
            return False
        return True

    def on_close(self, *_):
        if not self.confirm():
            return True
        filetools.remember_place(self.win, self.sec)
        self.put("used", "1")
        self.closed = True
        Gtk.main_quit()
        return False

    def quit(self):
        if not self.on_close():
            self.win.destroy()

    # ------------------------------------------------------------ printing
    def print_(self, one=None):
        d = self.doc
        op = Gtk.PrintOperation()
        op.set_job_name("%s - Imaging" % (os.path.basename(d.path) if d.path else S(128).split("\n")[1]))
        pages = d.pages if one is None else [d.pages[one]]
        op.set_n_pages(len(pages))
        op.set_current_page(self.n if one is None else 0)
        op.set_use_full_page(False)
        op.set_embed_page_setup(True)
        if self.page_setup:
            op.set_default_page_setup(self.page_setup)
        st = {"ann": self.show_ann, "fmt": self.num("print_format", 62)}
        op.set_custom_tab_label("Image Options")
        w = {}

        def tab(_op):
            p = w2kdlg().DlgPage("oiui400", 102)
            fix_page(p)
            p.check(1021, st["ann"])
            p.combo(1024, [(i, S(i, "oiui400")) for i in (66, 64, 62)], st["fmt"])
            w["p"] = p
            p.show_all()
            return p

        def apply(_op, _w):
            st["ann"], st["fmt"] = w["p"].check(1021), int(w["p"].w[1024].get_active_id() or 62)
            self.put("print_format", st["fmt"])

        def draw(_op, ctx, n):
            p = pages[n]
            cr = ctx.get_cairo_context()
            W, H = ctx.get_width(), ctx.get_height()
            k = p.dpi[0] / p.dpi[1]
            if st["fmt"] == 64:                         # actual size
                sx = ctx.get_dpi_x() / p.dpi[0]
            elif st["fmt"] == 66:                       # a dot for a dot
                sx = 1
            else:
                sx = min(W / p.size[0], H / (p.size[1] * k))
            cr.scale(sx, sx if st["fmt"] == 66 else sx * k)
            cr.set_source_surface(p.surface(), 0, 0)
            cr.paint()
            if st["ann"]:
                for a in p.anns:
                    D.paint(cr, a, p.dpi[1])
        op.connect("create-custom-widget", tab)
        op.connect("custom-widget-apply", apply)
        op.connect("draw-page", draw)
        op.connect("request-page-setup", lambda _o, _c, n, ps: ps.set_orientation(
            Gtk.PageOrientation.LANDSCAPE if pages[n].size[0] / pages[n].dpi[0] > pages[n].size[1] / pages[n].dpi[1] * 1.05
            and st["fmt"] == 62 else ps.get_orientation()))
        try:
            op.run(Gtk.PrintOperationAction.PRINT_DIALOG if one is None else Gtk.PrintOperationAction.PRINT, self.win)
        except GLib.Error:
            message(self.win, APP, S(4035), "error")

    def print_page(self):
        """Page > Print Page prints this page at once on the default printer, or asks when there is none."""
        try:
            has = subprocess.run(["lpstat", "-d"], capture_output=True, text=True, timeout=5, env={**os.environ, "LC_ALL": "C"}).stdout
        except (OSError, subprocess.SubprocessError):
            has = ""
        if "destination:" in has:
            self.print_(self.n)
        else:
            message(self.win, APP, S(4045), "warning")

    # ------------------------------------------------------------ scanner and camera
    def scanner(self, *args):
        lib = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env = {**os.environ, "PYTHONPATH": lib}
        return subprocess.Popen([sys.executable or "/usr/bin/python3", "-m", "w2k.imgscan", *args], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, env=env)

    def ask_scanner(self, *args):
        """Run the helper, windows stay alive. -> (json or None, error text)"""
        p = self.scanner(*args)
        out = []
        loop = GLib.MainLoop()
        ch = GLib.IOChannel.unix_new(p.stdout.fileno())

        def got(_c, cond):
            s = p.stdout.readline()
            if s:
                out.append(s.rstrip("\n"))
                return True
            loop.quit()
            return False
        GLib.io_add_watch(ch, GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP, got)
        guard = Gtk.Invisible()
        guard.show()
        guard.grab_add()
        self.wait(True)
        loop.run()
        self.wait(False)
        guard.grab_remove()
        guard.destroy()
        p.wait()
        if out and out[-1].startswith("error "):
            return None, out[-1][6:]
        try:
            return json.loads(out[-1]), ""
        except (IndexError, ValueError):
            return None, S(4017)

    def devices(self):
        lst, err = self.ask_scanner("list")
        if not lst:
            message(self.win, APP, err or S(2752, "imgcmn").split(".")[0] + ".\nMake sure that the scanner or camera is connected "
                    "and turned on.", "warning")
            return None
        return lst

    def select_device(self):
        lst = self.devices()
        if not lst:
            return None
        d = dialog(self.win, "imgscan", 211)
        p = d.page
        p.text(275, "Devices")
        tv = p.w[234]
        for n, t in lst:
            tv.get_model().append([None, t, n])
        cur = next((k for k, (n, _t) in enumerate(lst) if n == self.sec.get("device")), 0)
        tv.set_cursor(Gtk.TreePath(cur))
        tv.connect("row-activated", lambda *_: d.response(Gtk.ResponseType.OK))
        d.show_all()
        r = d.run()
        path = tv.get_cursor()[0]
        d.destroy()
        if r != Gtk.ResponseType.OK or path is None:
            return None
        self.put("device", lst[path[0]][0])
        self.put("device_text", lst[path[0]][1])
        return lst[path[0]][0]

    def scan_options(self):
        d = dialog(self.win, "imgscan", 213)
        p = d.page
        rows = {263: 0, 264: 1, 265: 2, 266: 3}
        cur = self.num("scan_quality", 1)
        kinds = [("bw", 2001), ("gray256", 2002), ("rgb", 2003)]

        def told(*_):
            k = next(v for i, v in rows.items() if p.check(i))
            p.text(268, ("Scanned pages are kept without loss. The files are large.", "Black and white pages are kept without loss, "
                         "gray and color pages with a little loss.", "Gray and color pages lose some quality. The files are small.",
                         "Scanned pages are compressed as you choose in Settings.")[k])
            p.sensitive(267, k == 3)
        for i, v in rows.items():
            p.w[i].set_active(v == cur)
            p.w[i].connect("toggled", told)

        def settings():
            w, cn = w2kdlg(), {"none": 2003, "g3": 2004, "mh": 2005, "g4": 2006, "packbits": 2007, "lzw": 2002, "jpeg": 2008}
            pages, st = [], self.scan_custom()
            for kind, i in kinds:
                pg = w.DlgPage("imgscan", i)
                pg.combo(2015, [(c, S(cn[c], "imgcmn")) for c in D.ALLOWED[kind]], st[kind][0])
                if 2019 in pg.w:
                    pg.combo(2019, [(q, S(k, "imgcmn")) for k, q in ((2012, 50), (2013, 75), (2014, 90))], st[kind][1])
                    pg.combo(2017, [(k, S(k, "imgcmn")) for k in (2009, 2010, 2011)], 2010)
                    pg.sensitive(2017, False)
                if 2016 in pg.w:
                    pg.sensitive(2016, False)
                pages.append((kind, pg))
            dl = sheet(d, S(558, "imgscan"), [(pg.title, pg) for _k, pg in pages])
            if dl.run() == Gtk.ResponseType.OK:
                self.put("scan_custom", json.dumps({k: [pg.w[2015].get_active_id(), int(pg.w[2019].get_active_id()) if 2019 in pg.w else 90]
                                                    for k, pg in pages}))
            dl.destroy()
        p.click(267, settings)
        told()
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.put("scan_quality", next(v for i, v in rows.items() if p.check(i)))
        d.destroy()

    def scan_custom(self):
        st = {"bw": ["g4", 90], "gray256": ["jpeg", 90], "rgb": ["jpeg", 90]}
        try:
            for k, v in json.loads(self.sec.get("scan_custom", "{}")).items():
                if k in st and v[0] in D.ALLOWED[k]:
                    st[k] = [v[0], int(v[1])]
        except (ValueError, TypeError, IndexError):
            pass
        return st

    def acquire(self, how):
        if how == "new" and not self.confirm():
            return
        dev = self.sec.get("device") or None
        if not dev:
            lst = self.devices()
            if not lst:
                return
            if len(lst) == 1:
                dev = lst[0][0]
                self.put("device", dev)
                self.put("device_text", lst[0][1])
            else:
                dev = self.select_device()
                if not dev:
                    return
        opts, err = self.ask_scanner("options", dev)
        if opts is None:                                # it is not there any more: choose again next time
            self.sec.pop("device", None)
            message(self.win, APP, err, "warning")
            return
        pages = ScanDialog(self, dev, self.sec.get("device_text", dev), opts, how == "again").run()
        if not pages:
            return
        q = self.num("scan_quality", 1)
        for p in pages:
            if q == 3:
                p.comp, p.quality = self.scan_custom()[p.kind]
            else:
                p.comp = (("lzw", "g4") if q == 0 else ("jpeg", "g4"))[p.kind == "bw"]
                p.quality = {1: 90, 2: 50}.get(q, 90)
        if how == "new":
            self.set_doc(D.Document(None, pages, "TIFF"), True)
        elif how == "again":
            self.doc.pages[self.n:self.n + len(pages)] = pages
            self.show_page()
            self.touched()
        else:
            self.add_pages(pages, how == "append")


class ScanDialog:
    """What a scanner's own program shows on Windows 2000: source, kind of picture, resolution, paper, Preview and Scan."""
    MODES = (("Color photo", ("color", "24bit color", "24 bit color")), ("Grayscale photo", ("gray", "grayscale", "8-bit gray", "true gray")),
             ("Black and white text", ("lineart", "binary", "black & white", "halftone", "monochrome")))

    def __init__(self, app, dev, text, opts, one):
        self.app, self.dev, self.opts, self.one = app, dev, opts, one
        self.proc, self.pages, self.prev, self.area = None, [], None, None
        d = self.d = Gtk.Dialog(title="Scan using " + text, transient_for=app.win, modal=True)
        d.set_resizable(False)
        box = d.get_content_area()
        box.set_border_width(8)
        row = Gtk.Box(spacing=10)
        box.pack_start(row, True, True, 0)
        g = Gtk.Grid(row_spacing=6, column_spacing=6)
        g.set_valign(Gtk.Align.START)
        row.pack_start(g, False, False, 0)
        self.c = {}

        def add(k, label, items, active):
            lb = Gtk.Label.new_with_mnemonic(label)
            lb.set_xalign(0)
            c = Gtk.ComboBoxText()
            for i, t in items:
                c.append(str(i), t)
            if not c.set_active_id(str(active)):
                c.set_active(0)
            c.set_sensitive(len(items) > 1)
            c.set_size_request(170, 21)
            lb.set_mnemonic_widget(c)
            n = len(self.c)
            g.attach(lb, 0, n * 2, 1, 1)
            g.attach(c, 0, n * 2 + 1, 1, 1)
            self.c[k] = c
        src = opts.get("source", {}).get("values") or []
        add("source", "Paper so_urce:", [(s, s) for s in src] or [("", "Flatbed")], app.sec.get("scan_source", ""))
        modes = []
        for v in opts.get("mode", {}).get("values") or []:
            name = next((t for t, l in self.MODES if v.lower() in l), None)
            if name and name not in [m[1] for m in modes]:
                modes.append((v, name))
        modes.sort(key=lambda m: [t for t, _l in self.MODES].index(m[1]))
        add("mode", "_Type of picture:", modes or [("", "As the device chooses")], app.sec.get("scan_mode", ""))
        r = opts.get("resolution", opts.get("x-resolution", {}))
        have = [int(v) for v in r.get("values") or [] if 50 <= v <= 1200] or \
            [v for v in (75, 100, 150, 200, 300, 600, 1200) if r.get("range") and r["range"][0] <= v <= r["range"][1]]
        add("resolution", "_Resolution (dpi):", [(v, str(v)) for v in have] or [("", "Standard")], app.sec.get("scan_dpi", "300" if 300 in have else ""))
        self.bed = [opts.get(k, {}).get("range", [0, 0])[1] for k in ("br-x", "br-y")]
        self.mm = opts.get("br-x", {}).get("unit") == 3 and all(self.bed)
        papers = [("bed", "Whole scanning area")]
        if self.mm:
            papers += [(k, t) for k, t, w, h in self.PAPER if w <= self.bed[0] + 3 and h <= self.bed[1] + 3]
        add("paper", "Pa_ge size:", papers, app.sec.get("scan_paper", "bed"))
        self.c["paper"].connect("changed", lambda *_: self.set_paper())
        self.view = Gtk.DrawingArea()
        h = 280
        self.view.set_size_request(int(h * self.bed[0] / self.bed[1]) if self.mm else 210, h)
        self.view.connect("draw", self.draw)
        self.view.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
        self.view.connect("button-press-event", self.press)
        self.view.connect("motion-notify-event", self.motion)
        row.pack_start(self.view, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        row.pack_start(col, False, False, 0)
        self.b = {}
        for k, t, cb in (("scan", "_Scan", lambda: self.start(False)), ("preview", "_Preview", lambda: self.start(True)),
                         ("cancel", "Cancel", self.cancel)):
            b = Gtk.Button.new_with_mnemonic(t)
            b.set_size_request(75, 23)
            b.connect("clicked", lambda _b, cb=cb: cb())
            col.pack_start(b, False, False, 0)
            self.b[k] = b
        self.b["scan"].set_can_default(True)
        self.bar = Gtk.ProgressBar()
        self.bar.set_no_show_all(True)
        box.pack_start(self.bar, False, False, 6)
        d.connect("delete-event", lambda *_: self.cancel() or True)
        self.set_paper()

    PAPER = (("letter", "Letter", 215.9, 279.4), ("legal", "Legal", 215.9, 355.6), ("a4", "A4", 210, 297), ("a5", "A5", 148, 210),
             ("4x6", "Photo 4 x 6 in", 101.6, 152.4), ("5x7", "Photo 5 x 7 in", 127, 177.8))

    def run(self):
        self.d.show_all()
        self.b["scan"].grab_default()
        self.d.run()
        self.d.destroy()
        return self.pages

    def set_paper(self):
        k = self.c["paper"].get_active_id()
        w, h = next(((min(a, self.bed[0]), min(b, self.bed[1])) for i, _t, a, b in self.PAPER if i == k), self.bed)
        self.area = [0, 0, w, h]
        self.view.queue_draw()

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        sunken(cr, 0, 0, W, H, WHITE)
        if self.prev:
            s = self.prev
            cr.save()
            cr.rectangle(2, 2, W - 4, H - 4)
            cr.clip()
            cr.translate(2, 2)
            cr.scale((W - 4) / s.get_width(), (H - 4) / s.get_height())
            cr.set_source_surface(s, 0, 0)
            cr.paint()
            cr.restore()
        if self.mm:
            x0, y0, x1, y1 = self.area
            fx, fy = (W - 4) / self.bed[0], (H - 4) / self.bed[1]
            Imaging.dashes(cr, 2 + x0 * fx, 2 + y0 * fy, (x1 - x0) * fx, (y1 - y0) * fy)
        return True

    def at(self, ev):
        a = self.view.get_allocation()
        return (min(max((ev.x - 2) / (a.width - 4), 0), 1) * self.bed[0], min(max((ev.y - 2) / (a.height - 4), 0), 1) * self.bed[1])

    def press(self, _w, ev):
        self.from_ = self.at(ev) if self.mm and not self.proc else None
        return True

    def motion(self, _w, ev):
        if getattr(self, "from_", None):
            x, y = self.at(ev)
            a, b = self.from_
            if abs(x - a) > 3 and abs(y - b) > 3:
                self.area = [min(x, a), min(y, b), max(x, a), max(y, b)]
                self.view.queue_draw()
        return True

    def start(self, preview):
        o = {k: c.get_active_id() for k, c in self.c.items()}
        want = {}
        for k in ("source", "mode"):
            if o[k]:
                want[k] = o[k]
        if o["resolution"]:
            r = int(o["resolution"])
            if preview:
                r = min(int(row[1]) for row in self.c["resolution"].get_model())
            want["resolution"] = r
            if "resolution" not in self.opts:
                want["x-resolution"], want["y-resolution"] = r, r
        if self.mm:
            a = [0, 0] + self.bed if preview else self.area
            want.update({"tl-x": a[0], "tl-y": a[1], "br-x": a[2], "br-y": a[3]})
        want["*many"] = not preview and not self.one and any(s in (o["source"] or "").lower() for s in ("adf", "feeder", "duplex"))
        for k, v in (("scan_source", o["source"]), ("scan_mode", o["mode"]), ("scan_dpi", o["resolution"]), ("scan_paper", o["paper"])):
            self.app.put(k, v or "")
        self.tmp = tempfile.TemporaryDirectory(prefix="imaging-")
        self.preview, self.error, self.got = preview, "", []
        for w in (self.b["scan"], self.b["preview"], *self.c.values()):
            w.set_sensitive(False)
        self.bar.set_fraction(0)
        self.bar.show()
        self.proc = self.app.scanner("scan", self.dev, json.dumps(want), self.tmp.name)
        GLib.io_add_watch(GLib.IOChannel.unix_new(self.proc.stdout.fileno()), GLib.PRIORITY_DEFAULT,
                          GLib.IOCondition.IN | GLib.IOCondition.HUP, self.line)

    def line(self, _c, _cond):
        if self.proc is None:
            return False
        s = self.proc.stdout.readline().rstrip("\n")
        if s.startswith("progress "):
            self.bar.set_fraction(int(s[9:]) / 100)
        elif s.startswith("page "):
            self.got.append(s.split(" ", 2)[2])
        elif s.startswith("error "):
            self.error = s[6:]
        if s:
            return True
        self.proc.wait()
        self.proc = None
        pages = []
        for f in self.got:
            try:
                pages += D.load(f).pages
            except (OSError, ValueError):
                self.error = self.error or S(4017)
        self.tmp.cleanup()
        self.bar.hide()
        for w in (self.b["scan"], self.b["preview"]):
            w.set_sensitive(True)
        for c in self.c.values():
            c.set_sensitive(len(c.get_model()) > 1)
        if self.error or not pages:
            message(self.d, APP, self.error or S(4017), "warning")
        if pages and self.preview:
            self.prev = pages[0].surface()
            self.view.queue_draw()
        elif pages:
            self.pages = pages
            self.d.response(Gtk.ResponseType.OK)
        return False

    def cancel(self):
        if self.proc:
            p, self.proc = self.proc, None
            p.terminate()
            self.tmp.cleanup()
        self.pages = []
        self.d.response(Gtk.ResponseType.CANCEL)


def main(argv=None):
    a = [x for x in (argv or [])[1:] if x and not x.startswith("--")]
    for extra in a[1:]:                                 # one window for each document
        subprocess.Popen([argv[0], extra], start_new_session=True)
    Imaging(a[0] if a else None)
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
