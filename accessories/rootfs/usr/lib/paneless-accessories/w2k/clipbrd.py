"""ClipBook Viewer - a replica of Windows 2000's clipbrd.exe in GTK3.

Menus, texts, toolbar and command numbers come from clipbrd.exe. The Clipboard window shows the desktop's clipboard; the Local ClipBook keeps
pages in the user's own data folder. Sharing pages with other computers and page permissions went through NetDDE, which has no counterpart
here: greyed."""
import io
import json
import os
import shutil
import struct
import tempfile

import cairo
from PIL import Image
from gi.repository import GdkPixbuf
import paneless_a11y as a11y  # noqa: E402

from .common import (Gtk, Gdk, GLib, about, app_window, help_topics, message, load_ini, save_ini, FACE, WHITE, BLACK, SHADOW, DKSHADOW, HILIGHT,
                     fill, edge, thin_sunken, draw_text)
from .res import surface, blit, dialog, w2kdlg
from . import filetools

APP, MOD, SEL = "ClipBook Viewer", "clipbrd", Gdk.SELECTION_CLIPBOARD
STORE = os.path.join(GLib.get_user_data_dir(), "paneless", "clipbook")
MAX = 64 << 20                                                  # bytes of one format that are kept
KINDS = {"text": ("UTF8_STRING", "text/plain;charset=utf-8"), "image": ("image/png", "image/bmp", "image/x-bmp", "image/tiff", "image/jpeg"),
         "rtf": ("text/rtf", "application/rtf", "text/richtext"), "html": ("text/html",), "files": ("text/uri-list",)}
MENU = [
    ("&File", [("&Open...", 27), ("Save &As...", 28), None, ("&Share...", 24), ("S&top Sharing", 36), None, ("&Connect...", 30),
               ("&Disconnect", 31), None, ("E&xit", 21)]),
    ("&Edit", [("&Copy", 22, "<Control>c"), ("&Paste...", 35, "<Control>v"), ("Paste to Pa&ge", 52, "<Control>g"), ("&Delete", 23, "Delete")]),
    ("&Security", [("&Permissions...", 49), ("&Auditing...", 50), ("&Owner...", 51)]),
    ("&View", [("T&oolbar", 37), ("&Status Bar", 38), None, ("Table of &Contents", 45), ("Thumb&nails", 46), ("Full Pa&ge", 47)]),
    ("&Window", [("&Cascade", 40, "<Shift>F5"), ("Tile &Horizontally", 48), ("&Tile Vertically", 39, "<Shift>F4"), ("&Arrange Icons", 41),
                 ("&Refresh", 44, "F5")]),
    ("&Help", [("&Contents", 32, "F1"), None, ("&About ClipBook Viewer...", 20)]),
]
CHECKS = (37, 38, 45, 46, 47)
TOOLS = [None, (30, 0), (31, 1), None, (24, 2), (36, 3), None, (22, 5), (35, 6), (23, 7), None, (45, 8), (46, 9), (47, 10)]
CTRL = Gdk.ModifierType.CONTROL_MASK


def S(n, *a):
    s = w2kdlg().strings(MOD).get(n, "")
    return s % a if a else s


def mn(s):
    return s.replace("_", "__").replace("&", "_")


def picture(raw):
    im = Image.open(io.BytesIO(raw))
    if "A" in im.getbands() or "transparency" in im.info:
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 255)), im)
    return im.convert("RGB")


def narrow(b):
    """a button as small as its picture"""
    css = Gtk.CssProvider()
    css.load_from_data(b"button { min-width: 0; min-height: 0; padding: 0; }")
    b.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 5)
    b.set_size_request(17, 17)


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def thumb_surface(im):
    im = im.convert("RGB")
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, *im.size)
    r, g, b = im.split()
    raw = Image.merge("RGBA", (b, g, r, Image.new("L", im.size, 255))).tobytes()
    buf, st = s.get_data(), s.get_stride()
    if st == im.width * 4:
        buf[:] = raw
    s.mark_dirty()
    return s


# ---------------------------------------------------------------- .CLP files
def html_to_cf(raw):
    head = "Version:0.9\r\nStartHTML:%010d\r\nEndHTML:%010d\r\nStartFragment:%010d\r\nEndFragment:%010d\r\n"
    n = len(head % (0, 0, 0, 0))
    a, z = b"<html><body><!--StartFragment-->", b"<!--EndFragment--></body></html>"
    return (head % (n, n + len(a) + len(raw) + len(z), n + len(a), n + len(a) + len(raw))).encode() + a + raw + z


def cf_to_html(raw):
    pos = {}
    for line in raw[:400].split(b"\n"):
        k, _, v = line.strip().partition(b":")
        if v.strip().isdigit():
            pos[k] = int(v)
    a, z = pos.get(b"StartFragment", 0), pos.get(b"EndFragment", 0)
    return raw[a:z] if 0 < a < z <= len(raw) else b""


def write_clp(data, old):
    """The two layouts clipbrd.exe writes: Windows NT (172 byte headers) and Windows 3.1 (89 byte headers)."""
    out = []
    if "text" in data:
        t = data["text"].decode("utf-8", "replace").replace("\r\n", "\n").replace("\n", "\r\n")
        out.append((1, "", t.encode("cp1252", "replace") + b"\0"))
        out.append((7, "", t.encode("cp437", "replace") + b"\0"))
        if not old:
            out += [(13, "", t.encode("utf-16-le") + b"\0\0"), (16, "", struct.pack("<I", 0x409))]
    if "image" in data:
        b = io.BytesIO()
        picture(data["image"]).save(b, "BMP")
        out.append((8, "", b.getvalue()[14:]))
    if "rtf" in data:
        out.append((0xC001, "Rich Text Format", data["rtf"] + b"\0"))
    if "html" in data:
        out.append((0xC002, "HTML Format", html_to_cf(data["html"]) + b"\0"))
    size = 89 if old else 172
    pos, head, body = 4 + size * len(out), struct.pack("<HH", 0xC350 if old else 0xC351, len(out)), b""
    for f, name, d in out:
        if old:
            head += struct.pack("<HII79s", f, len(d), pos + len(body), name.encode("ascii"))
        else:
            head += struct.pack("<III160s", f, len(d), pos + len(body), name.encode("utf-16-le"))
        body += d
    return head + body


def read_clp(raw):
    magic, n = struct.unpack_from("<HH", raw)
    if magic not in (0xC350, 0xC351) or not 0 < n < 200:
        raise ValueError("no Clipboard file")
    got = {}
    for k in range(n):
        if magic == 0xC350:
            f, ln, off, name = struct.unpack_from("<HII79s", raw, 4 + 89 * k)
            name = name.split(b"\0")[0].decode("cp1252", "replace")
        else:
            f, ln, off, name = struct.unpack_from("<III158s", raw, 4 + 172 * k)
            name = name.decode("utf-16-le", "replace").split("\0")[0]
        if off + ln > len(raw):
            raise ValueError("damaged Clipboard file")
        got[name.lower() if f >= 0xC000 else f] = raw[off:off + ln]
    out = {}
    if 13 in got:
        out["text"] = got[13].decode("utf-16-le", "replace").split("\0")[0]
    elif 1 in got:
        out["text"] = got[1].split(b"\0")[0].decode("cp1252", "replace")
    elif 7 in got:
        out["text"] = got[7].split(b"\0")[0].decode("cp437", "replace")
    if "text" in out:
        out["text"] = out["text"].replace("\r\n", "\n").encode()
    if 8 in got:
        out["image"] = png(Image.open(io.BytesIO(got[8]), formats=["DIB"]).convert("RGB"))
    if "rich text format" in got:
        out["rtf"] = got["rich text format"].rstrip(b"\0")
    if "html format" in got and cf_to_html(got["html format"]):
        out["html"] = cf_to_html(got["html format"])
    if not out:
        raise ValueError("nothing in it that can be shown")
    return out


# ---------------------------------------------------------------- the clipboard itself
class Clip:
    """What is on the desktop's clipboard, as {kind: bytes}, and the way back."""

    def __init__(self, changed):
        self.changed, self.data, self.others, self.turn, self.mine = changed, {}, [], 0, None
        self.cb = Gtk.Clipboard.get(SEL)
        self.cb.connect("owner-change", lambda *_: self.read())
        self.inv = Gtk.Invisible()
        self.inv.connect("selection-get", self.give)
        self.inv.connect("selection-clear-event", self.lost)
        self.read()

    def read(self):
        self.turn += 1
        turn = self.turn

        def targets(_c, atoms, *_a):
            if turn != self.turn:
                return
            names = [a.name() for a in atoms or []]
            data, todo = {}, []
            for kind, wanted in KINDS.items():
                t = next((w for w in wanted if w in names), None)
                if t:
                    todo.append((kind, t))
            self.others = [n for n in names if "/" in n and not any(n in w for w in KINDS.values()) and "charset" not in n and
                           not n.startswith(("text/plain", "image/", "application/x-qt"))]

            def step(_c=None, sel=None, *_a):
                if turn != self.turn:
                    return
                if sel is not None:
                    raw = sel.get_data()
                    if raw and len(raw) <= MAX:
                        k = todo.pop(0)[0]
                        try:
                            data[k] = png(picture(raw)) if k == "image" else bytes(raw)
                        except Exception:                       # a picture nobody can read is no picture
                            pass
                    else:
                        todo.pop(0)
                if todo:
                    self.cb.request_contents(Gdk.Atom.intern(todo[0][1], False), step)
                else:
                    self.data = data
                    self.changed()
            step()
        self.cb.request_targets(targets)

    def put(self, data):
        self.mine = dict(data)
        Gtk.selection_clear_targets(self.inv, SEL)
        self.offer = []
        for kind in data:
            ts = {"text": ("UTF8_STRING", "text/plain;charset=utf-8", "text/plain", "STRING", "TEXT"), "image": ("image/png", "image/bmp"),
                  "files": ("text/uri-list", "x-special/gnome-copied-files")}.get(kind, KINDS[kind])
            for t in ts:
                Gtk.selection_add_target(self.inv, SEL, Gdk.Atom.intern(t, False), len(self.offer))
                self.offer.append((kind, t))
        Gtk.selection_owner_set(self.inv, SEL, Gtk.get_current_event_time())
        self.read()

    def give(self, _w, sel, info, _t):
        kind, t = self.offer[info]
        raw = self.mine[kind]
        if t == "image/bmp":
            b = io.BytesIO()
            picture(raw).save(b, "BMP")
            raw = b.getvalue()
        elif t.startswith("x-special"):
            raw = b"copy\n" + b"\n".join(raw.split())
        elif t == "STRING":
            raw = raw.decode("utf-8", "replace").encode("latin-1", "replace")
        sel.set(Gdk.Atom.intern(t, False), 8, raw)

    def lost(self, *_):
        self.mine = None
        return False

    def clear(self):
        if self.mine is not None:
            Gtk.selection_owner_set(None, SEL, Gtk.get_current_event_time())
            self.mine = None
        else:
            self.cb.set_text("", 0)
            self.cb.clear()
        self.read()

    def keep(self):
        """On exit: hand what we put there to the desktop, so that it can still be pasted."""
        if not self.mine:
            return
        if "text" in self.mine:
            self.cb.set_text(self.mine["text"].decode("utf-8", "replace"), -1)
        elif "image" in self.mine:
            ld = GdkPixbuf.PixbufLoader()
            ld.write(self.mine["image"])
            ld.close()
            self.cb.set_image(ld.get_pixbuf())
        else:
            return
        self.cb.set_can_store(None)              # else store() does nothing
        self.cb.store()


# ---------------------------------------------------------------- pages of the Local ClipBook
class Book:
    def __init__(self):
        self.pages = []
        try:
            ids = sorted(os.listdir(STORE))
        except OSError:
            ids = []
        for i in ids:
            try:
                with open(os.path.join(STORE, i, "page.json"), encoding="utf-8") as f:
                    self.pages.append((i, str(json.load(f)["name"])))
            except (OSError, ValueError, KeyError, TypeError):
                continue
        self.pages.sort(key=lambda p: p[1].lower())

    def load(self, i):
        out = {}
        for k in KINDS:
            try:
                with open(os.path.join(STORE, i, k), "rb") as f:
                    out[k] = f.read()
            except OSError:
                pass
        return out

    def add(self, name, data):
        os.makedirs(STORE, mode=0o700, exist_ok=True)
        old = next((i for i, n in self.pages if n.lower() == name.lower()), None)
        tmp = tempfile.mkdtemp(prefix=".new-", dir=STORE)
        try:
            for k, raw in data.items():
                filetools.write_file(os.path.join(tmp, k), raw)
            filetools.write_file(os.path.join(tmp, "page.json"), json.dumps({"name": name}).encode())
            i = "page-" + os.path.basename(tmp)[5:]
            os.rename(tmp, os.path.join(STORE, i))
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        if old:
            self.remove(old)
        self.pages.append((i, name))
        self.pages.sort(key=lambda p: p[1].lower())
        return i

    def remove(self, i):
        shutil.rmtree(os.path.join(STORE, i))
        self.pages = [p for p in self.pages if p[0] != i]


# ---------------------------------------------------------------- a window inside the window
class Child(Gtk.EventBox):
    """An MDI child: caption with icon, minimize, maximize and a greyed close box; moved and sized with the mouse."""
    CAP, B = 18, 4

    def __init__(self, app, title, body):
        super().__init__()
        self.app, self.title, self.state, self.drag, self.down = app, title, "normal", None, None
        self.rect, self.wh, self.fix = [0, 0, 300, 200], (300, 200), Gtk.Fixed()
        self.frame = Gtk.DrawingArea()
        self.frame.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.frame.connect("draw", self.paint)
        a11y.items(self.frame, lambda: [a11y.item(n, "push button", {"min": "Minimize", "max": "Maximize", "close": "Close"}[n], x, 6, 16, 14, "d" if n == "close" else "") for n, x in self.boxes()], None, "title bar", title)
        self.frame.connect("button-press-event", self.press)
        self.frame.connect("button-release-event", self.release)
        self.frame.connect("motion-notify-event", self.motion)
        self.body = body
        self.fix.put(self.frame, 0, 0)
        self.fix.put(body, self.B, self.B + self.CAP + 1)
        self.add(self.fix)
        self.connect("button-press-event", lambda *_: app.activate(self) and False)

    def place(self):
        W, H = self.app.desk_size()
        if self.state == "max":
            x, y, w, h = -self.B, -self.B - self.CAP - 1, W + 2 * self.B, H + 2 * self.B + self.CAP + 1
        elif self.state == "min":
            k = [c for c in self.app.kids if c.state == "min"].index(self)
            w, h = 160, self.CAP + 2 * self.B
            x, y = (k * w) % max(w, W - w + 1), H - h
        else:
            x, y, w, h = self.rect
        self.wh = w, h
        self.app.desk.move(self, x, y)
        self.set_size_request(w, h)
        self.frame.set_size_request(w, h)
        self.body.set_visible(self.state != "min")
        self.body.set_size_request(max(1, w - 2 * self.B), max(1, h - 2 * self.B - self.CAP - 1))
        self.queue_draw()

    def boxes(self):
        w = self.wh[0]
        return [("close", w - self.B - 18), ("max", w - self.B - 36), ("min", w - self.B - 52)]

    def paint(self, w, cr):
        W, H = self.wh
        fill(cr, 0, 0, W, H, FACE)
        edge(cr, 0, 0, W, H, FACE, DKSHADOW)
        edge(cr, 1, 1, W - 2, H - 2, HILIGHT, SHADOW)
        act = self.app.active is self
        g = cairo.LinearGradient(self.B, 0, W - self.B, 0)
        for p, c in ((0, (10, 36, 106) if act else (128, 128, 128)), (1, (166, 202, 240) if act else (192, 192, 192))):
            g.add_color_stop_rgb(p, *(v / 255 for v in c))
        cr.rectangle(self.B, self.B, W - 2 * self.B, self.CAP)
        cr.set_source(g)
        cr.fill()
        pb = self.app.icon16
        if pb:
            Gdk.cairo_set_source_pixbuf(cr, pb, self.B + 2, self.B + 1)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
        cr.save()
        cr.rectangle(self.B, self.B, W - 2 * self.B - 56, self.CAP)
        cr.clip()
        draw_text(cr, w, self.title, self.B + 21, self.B + 2, WHITE if act else (0xD4 / 255, 0xD0 / 255, 0xC8 / 255), bold=True)
        cr.restore()
        for n, x in self.boxes():
            box(cr, x, self.B + 2, n if n != "max" or self.state != "min" else "restore", self.down == n, n != "close")
        return False

    def zone(self, x, y):
        W, H = self.wh
        if self.state == "normal":
            z = ("n" if y < self.B else "s" if y >= H - self.B else "") + ("w" if x < self.B else "e" if x >= W - self.B else "")
            if z:
                return z
        for n, bx in self.boxes():
            if bx <= x < bx + 16 and self.B + 2 <= y < self.B + 16:
                return "#" + n
        return "move"

    def press(self, _w, ev):
        self.app.activate(self)
        z = self.zone(ev.x, ev.y)
        if ev.button != 1:
            return True
        if ev.type == Gdk.EventType._2BUTTON_PRESS and z == "move":
            self.set("normal" if self.state == "min" else "max")
        elif z[0] == "#":
            self.down = z[1:] if z != "#close" else None
            self.queue_draw()
        elif self.state == "normal":
            self.drag = (z, ev.x_root, ev.y_root, list(self.rect))
        return True

    def motion(self, _w, ev):
        if self.drag:
            z, x0, y0, (x, y, w, h) = self.drag
            dx, dy = int(ev.x_root - x0), int(ev.y_root - y0)
            W, H = self.app.desk_size()
            if z == "move":
                x, y = min(max(x + dx, 40 - w), W - 40), min(max(y + dy, 0), H - 20)
            if "e" in z and z != "move":
                w = max(140, w + dx)
            if "s" in z:
                h = max(60, h + dy)
            if "w" in z:
                dx = min(dx, w - 140)
                x, w = x + dx, w - dx
            if "n" in z:
                dy = min(max(dy, -y), h - 60)
                y, h = y + dy, h - dy
            self.rect = [x, y, w, h]
            self.place()
        else:
            z = self.zone(ev.x, ev.y)
            self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), z + "-resize" if z[0] in "nsew" else "default"))
        return True

    def release(self, _w, ev):
        self.drag = None
        if self.down:
            n, self.down = self.down, None
            if self.zone(ev.x, ev.y) == "#" + n:
                self.set("min" if n == "min" else "normal" if self.state != "normal" else "max")
            self.queue_draw()
        return True

    def set(self, state):
        self.state = state
        self.app.arrange()


def box(cr, x, y, kind, down, on=True):
    """One caption button, 16 x 14"""
    fill(cr, x, y, 16, 14, FACE)
    if down:
        edge(cr, x, y, 16, 14, DKSHADOW, HILIGHT)
        edge(cr, x + 1, y + 1, 14, 12, SHADOW, FACE)
    else:
        edge(cr, x, y, 16, 14, HILIGHT, DKSHADOW)
        edge(cr, x + 1, y + 1, 14, 12, FACE, SHADOW)

    def glyph(ox, oy, c):
        if kind == "min":
            fill(cr, ox + 4, oy + 9, 6, 2, c)
        elif kind == "max":
            fill(cr, ox + 3, oy + 2, 9, 2, c)
            edge(cr, ox + 3, oy + 2, 9, 9, c, c)
        elif kind == "restore":
            for a, b in ((5, 2), (3, 5)):
                fill(cr, ox + a, oy + b, 6, 2, c)
                edge(cr, ox + a, oy + b, 6, 6, c, c)
            fill(cr, ox + 4, oy + 7, 4, 3, FACE)
        else:
            for i in range(7):
                fill(cr, ox + 4 + i, oy + 3 + i, 2, 1, c)
                fill(cr, ox + 10 - i, oy + 3 + i, 2, 1, c)
    k = int(down)
    if not on:
        glyph(x + 1, y + 1, HILIGHT)
    glyph(x + k, y + k, BLACK if on else SHADOW)


class View(Gtk.Box):
    """The contents of one clipboard item: text in lines, a picture, or Windows' sentence that it cannot be shown."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.sw.set_overlay_scrolling(False)
        self.sw.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.ALWAYS)        # greyed while there is nothing to scroll
        for b in (self.sw.get_hscrollbar(), self.sw.get_vscrollbar()):
            b.get_adjustment().connect("changed", lambda j, b: b.set_sensitive(j.get_upper() - j.get_lower() > j.get_page_size()), b)
        self.pack_start(self.sw, True, True, 0)

    def show_item(self, data, fmt=None, waiting=False):
        c = self.sw.get_child()
        if c:
            self.sw.remove(c)
        kind = fmt or ("text" if "text" in data else "image" if "image" in data else None)
        if kind == "image" and "image" in data:
            ld = GdkPixbuf.PixbufLoader()
            ld.write(data["image"])
            ld.close()
            pb = ld.get_pixbuf()
            w = Gtk.DrawingArea()
            w.set_size_request(pb.get_width(), pb.get_height())

            def paint(_w, cr):
                fill(cr, 0, 0, _w.get_allocated_width(), _w.get_allocated_height(), WHITE)
                Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
                cr.get_source().set_filter(cairo.FILTER_NEAREST)
                cr.paint()
            w.connect("draw", paint)
        else:
            w = Gtk.TextView(editable=False, cursor_visible=False, left_margin=2, wrap_mode=Gtk.WrapMode.WORD_CHAR)
            t = data["text"].decode("utf-8", "replace") if kind == "text" and "text" in data else S(202) if data or waiting else ""
            w.get_buffer().set_text(t[:2000000])
        self.sw.add(w)
        self.sw.show_all()


class Viewer:
    def __init__(self, path=None):
        self.cfg = load_ini(MOD)
        self.sec = self.cfg[MOD]
        self.win = app_window(APP, "paneless-clipbrd", resizable=True)
        filetools.restore_place(self.win, self.sec, 600, 420)
        try:                                            # the inner windows carry the Windows logo, not the program's icon
            self.icon16 = GdkPixbuf.Pixbuf.new_from_file("/usr/share/paneless-accessories/clipbrd/flag.png")
        except GLib.Error:
            self.icon16 = None
        self.book, self.view, self.sel, self.fmt, self.help_id, self.quiet = Book(), self.sec.getint("view", 45), None, None, None, False
        self.opts = {37: self.sec.get("toolbar", "1") == "1", 38: self.sec.get("statusbar", "1") == "1"}
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(root)
        self.accel = Gtk.AccelGroup()
        self.win.add_accel_group(self.accel)
        self.items = {}
        row = Gtk.Box()
        self.bar = Gtk.MenuBar()
        for title, entries in MENU:
            top = Gtk.MenuItem.new_with_mnemonic(mn(title))
            m = Gtk.Menu()
            for e in entries:
                if e is None:
                    it = Gtk.SeparatorMenuItem()
                else:
                    it = (Gtk.CheckMenuItem if e[1] in CHECKS else Gtk.MenuItem).new_with_mnemonic(mn(e[0]))
                    it.connect("activate", lambda _w, i=e[1]: self.run(i))
                    it.connect("select", lambda _w, i=e[1]: self.hint(S(10000 + i)))
                    it.connect("deselect", lambda _w: self.hint(None))
                    if len(e) > 2:
                        key, mods = Gtk.accelerator_parse(e[2])
                        it.add_accelerator("activate", self.accel, key, mods, Gtk.AccelFlags.VISIBLE)
                    self.items[e[1]] = it
                m.append(it)
            top.set_submenu(m)
            self.bar.append(top)
            if title == "&View":
                self.view_menu = m
            elif title == "&Window":
                self.win_menu = m
        for key, mods, i in ((Gdk.KEY_Insert, Gdk.ModifierType.SHIFT_MASK, 35), (Gdk.KEY_Insert, CTRL, 22)):
            self.items[i].add_accelerator("activate", self.accel, key, mods, 0)
        self.extra = []
        row.pack_start(self.bar, True, True, 0)
        self.mdi = Gtk.DrawingArea(no_show_all=True)
        self.mdi.set_size_request(54, 18)
        self.mdi.connect("draw", lambda _w, cr: [box(cr, x, 2, n, False, n != "close") for n, x in (("min", 0), ("restore", 16), ("close", 34))] and False)
        self.mdi.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.mdi.connect("button-press-event", lambda _w, ev: self.active.set("min" if ev.x < 16 else "normal") if ev.x < 32 else None)
        row.pack_end(self.mdi, False, False, 2)
        root.pack_start(row, False, False, 0)
        self.tools = Gtk.DrawingArea(has_tooltip=True, no_show_all=True)
        self.tools.set_size_request(-1, 28)
        self.tools.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.tdown = None
        self.tools.connect("draw", self.draw_tools)
        self.tools.connect("button-press-event", self.tool_press)
        self.tools.connect("button-release-event", self.tool_release)
        self.tools.connect("query-tooltip", self.tool_tip)
        root.pack_start(self.tools, False, False, 0)
        a11y.items(self.tools, lambda: [a11y.item(i, "push button", S(4608 + i), x, 3, 23, 22, "p" + ("" if self.enabled(i) else "d") + ("P" if i in (45, 46, 47) and self.view == i else ""))
                                        for (i, _p), x in self.tool_cells()], lambda i: self.enabled(int(i)) and self.run(int(i)), "tool bar", "Toolbar")
        self.desk = Gtk.Layout()
        self.desk.connect("draw", lambda w, cr: fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), SHADOW))
        sunk = Gtk.Frame(shadow_type=Gtk.ShadowType.IN)
        sunk.add(self.desk)
        root.pack_start(sunk, True, True, 0)
        self.status = Gtk.DrawingArea(no_show_all=True)
        self.status.set_size_request(-1, 21)
        self.status.connect("draw", self.draw_status)
        a11y.text(self.status, self.said)
        root.pack_start(self.status, False, False, 0)
        self.cview = View()
        self.bview = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.kids = [Child(self, S(27), self.bview), Child(self, S(28), self.cview)]
        self.active = self.kids[1]
        for c in self.kids:
            self.desk.put(c, 0, 0)
        self.placed = None
        self.desk.connect("size-allocate", self.sized)
        self.win.connect("delete-event", lambda *_: self.quit() or True)
        self.win.connect("key-press-event", self.key)
        self.show_book()
        self.clip = Clip(self.clip_changed)
        self.win.show_all()
        self.bars()
        if path:
            GLib.idle_add(lambda: self.load(path) and False)

    # -- windows inside
    def desk_size(self):
        a = self.desk.get_allocation()
        return a.width, a.height

    def sized(self, _w, a):
        if self.placed != (a.width, a.height):
            first, self.placed = self.placed is None, (a.width, a.height)
            if first:
                self.tile(40)
            else:
                GLib.idle_add(self.arrange)

    def tile(self, how):
        W, H = self.desk_size()
        kids = [c for c in self.kids if c.state != "min"] or self.kids
        for c in kids:
            c.state = "normal"
        room = H - (28 if len(kids) < len(self.kids) else 0)
        order = [c for c in kids if c is not self.active] + [c for c in kids if c is self.active]
        for k, c in enumerate(order if how == 40 else reversed(order)):
            n = len(kids)
            if how == 40:
                c.rect = [22 * k, 22 * k, max(160, W * 3 // 4), max(80, room * 3 // 4)]
            elif how == 39:
                c.rect = [W * k // n, 0, W // n, room]
            else:
                c.rect = [0, room * k // n, W, room // n]
        GLib.idle_add(self.arrange)

    def arrange(self):
        for c in self.kids:
            c.place()
        self.update()
        return False

    def activate(self, c):
        if self.active is not c:
            if self.active.state == "max":
                self.active.state, c.state = "normal", "max"
            self.active = c
            self.arrange()
        if c.get_window():
            c.get_window().raise_()
        return False

    # -- state
    def clip_changed(self):
        self.fmt = None
        self.cview.show_item(self.clip.data, None, bool(self.clip.others))
        self.update()

    def formats(self):
        """[(menu text, kind or None)] of the active window's item"""
        d = self.clip.data if self.active is self.kids[1] else self.item() if self.view == 47 else None
        if not d:
            return []
        out = [(S(34), "")]
        if "text" in d:
            out += [(S(501), "text"), (S(513), "text"), (S(507), "text"), (S(516), None)]
        if "image" in d:
            out += [(S(502), "image"), (S(508), "image")]
        out += [(n, None) for k, n in (("rtf", "Rich Text Format"), ("html", "HTML Format"), ("files", "FileNameW")) if k in d]
        return out

    def item(self):
        return self.book.load(self.sel) if self.sel else {}

    def enabled(self, i):
        book = self.active is self.kids[0]
        if i in (24, 36, 30, 31, 49, 50, 51):
            return False
        return {28: not book and bool(self.clip.data), 22: book and bool(self.sel), 35: book and bool(self.clip.data),
                52: book and bool(self.sel) and bool(self.clip.data), 23: bool(self.sel) if book else bool(self.clip.data or self.clip.others),
                45: book, 46: book, 47: book and bool(self.book.pages)}.get(i, True)

    def update(self):
        self.quiet = True
        for i, it in self.items.items():
            it.set_sensitive(self.enabled(i))
            if i in CHECKS:
                it.set_active(self.opts[i] if i in self.opts else self.view == i)
        for m, it in self.extra:
            m.remove(it)
        self.extra = []

        def add(m, label, on, cb, check):
            it = Gtk.CheckMenuItem.new_with_mnemonic(label) if label else Gtk.SeparatorMenuItem()
            if label:
                it.set_draw_as_radio(False)
                it.set_active(check)
                it.set_sensitive(on)
                it.connect("activate", lambda *_: None if self.quiet else cb())
            m.append(it)
            it.show()
            self.extra.append((m, it))
        fs = self.formats()
        for k, (label, kind) in enumerate(fs):
            if k < 2:
                add(self.view_menu, None, 0, 0, 0)
            add(self.view_menu, mn(label), kind is not None, lambda k=k: self.set_format(k), k == (self.fmt or 0))
        add(self.win_menu, None, 0, 0, 0)
        for k, c in enumerate(self.kids):
            add(self.win_menu, "_%d %s" % (k + 1, c.title), True, lambda c=c: self.activate(c), c is self.active)
        mx = self.active.state == "max"
        self.mdi.set_visible(mx)
        self.win.set_title("%s - [%s]" % (APP, self.active.title) if mx else APP)
        self.quiet = False
        for w in (self.tools, self.status):
            w.queue_draw()

    def set_format(self, k):
        self.fmt = k
        kind = self.formats()[k][1] or None
        if self.active is self.kids[1]:
            self.cview.show_item(self.clip.data, kind)
        else:
            self.page_view.show_item(self.item(), kind)
        self.update()

    def bars(self):
        self.tools.set_visible(self.opts[37])
        self.status.set_visible(self.opts[38])

    # -- the Local ClipBook
    def show_book(self):
        for c in self.bview.get_children():
            self.bview.remove(c)
        if self.view == 47 and self.book.pages:
            ids = [i for i, _n in self.book.pages]
            if self.sel not in ids:
                self.sel = ids[0]
            k = ids.index(self.sel)
            self.page_view = View()
            self.page_view.show_item(self.item())
            self.bview.pack_start(self.page_view, True, True, 0)
            foot = Gtk.Box(spacing=6)
            foot.pack_start(Gtk.Label(label=self.book.pages[k][1], xalign=0, margin_start=4), True, True, 0)
            foot.pack_start(Gtk.Label(label=S(43, k + 1, len(ids))), False, False, 0)
            for arrow, d in ((Gtk.ArrowType.UP, -1), (Gtk.ArrowType.DOWN, 1)):
                b = Gtk.Button()
                b.add(Gtk.Arrow(arrow_type=arrow, shadow_type=Gtk.ShadowType.NONE))
                narrow(b)
                b.set_sensitive(0 <= k + d < len(ids))
                b.connect("clicked", lambda _b, d=d: self.turn(d))
                foot.pack_start(b, False, False, 0)
            self.bview.pack_start(foot, False, False, 0)
            self.kids[0].title = "%s - %s" % (S(27), self.book.pages[k][1])
        else:
            self.kids[0].title = S(27)
            store = Gtk.ListStore(str, str)
            for i, n in self.book.pages:
                store.append([i, n])
            sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
            sw.set_overlay_scrolling(False)
            sw.add(self.contents(store) if self.view != 46 else self.thumbs())
            self.bview.pack_start(sw, True, True, 0)
        self.bview.show_all()

    def contents(self, store):
        tv = Gtk.TreeView(model=store, headers_visible=False, enable_search=False)
        col = Gtk.TreeViewColumn()
        pic = Gtk.CellRendererPixbuf()
        col.pack_start(pic, False)
        col.set_cell_data_func(pic, lambda _c, r, *_a: r.set_property("icon-name", "paneless-clipbrd"))
        txt = Gtk.CellRendererText()
        col.pack_start(txt, True)
        col.add_attribute(txt, "text", 1)
        tv.append_column(col)
        for r in store:
            if r[0] == self.sel:
                tv.get_selection().select_iter(r.iter)

        def moved(s):
            m, it = s.get_selected()
            self.sel = m[it][0] if it else None
            self.update()
        tv.get_selection().connect("changed", moved)
        tv.connect("row-activated", lambda *_: self.run(47))
        tv.connect("button-press-event", lambda *_: self.activate(self.kids[0]))
        self.list = tv
        return tv

    def thumbs(self):
        """Pages as 64 x 64 pictures with their names"""
        pics = []
        for i, n in self.book.pages:
            d = self.book.load(i)
            im = None
            if "image" in d:
                try:
                    im = picture(d["image"])
                    im.thumbnail((60, 60))
                    im = thumb_surface(im)
                except Exception:
                    im = None
            pics.append((i, n, im, d.get("text", b"").decode("utf-8", "replace")))
        w = Gtk.DrawingArea(can_focus=True)
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        CW, CH = 88, 100

        def paint(_w, cr):
            W = _w.get_allocated_width()
            fill(cr, 0, 0, W, _w.get_allocated_height(), WHITE)
            per = max(1, W // CW)
            w.set_size_request(-1, ((len(pics) + per - 1) // per) * CH + 4)
            for k, (i, n, im, t) in enumerate(pics):
                x, y = (k % per) * CW + 12, (k // per) * CH + 8
                on = i == self.sel
                fill(cr, x, y, 64, 64, (10 / 255, 36 / 255, 106 / 255) if on else BLACK)
                fill(cr, x + 2, y + 2, 60, 60, WHITE)
                cr.save()
                cr.rectangle(x + 2, y + 2, 60, 60)
                cr.clip()
                if im:
                    cr.set_source_surface(im, x + 2 + (60 - im.get_width()) // 2, y + 2 + (60 - im.get_height()) // 2)
                    cr.paint()
                else:
                    for q, line in enumerate(t.split("\n")[:5]):
                        draw_text(cr, _w, line[:16], x + 4, y + 3 + 12 * q, BLACK)
                cr.restore()
                if on:
                    fill(cr, x - 8, y + 67, 80, 15, (10 / 255, 36 / 255, 106 / 255))
                cr.save()
                cr.rectangle(x - 8, y + 67, 80, 15)
                cr.clip()
                draw_text(cr, _w, n, x - 8, y + 68, WHITE if on else BLACK, align="center", w=80)
                cr.restore()

        def press(_w, ev):
            self.activate(self.kids[0])
            w.grab_focus()
            per = max(1, w.get_allocated_width() // CW)
            k = int(ev.y // CH) * per + int(ev.x // CW)
            self.sel = pics[k][0] if ev.x < per * CW and 0 <= k < len(pics) else None
            w.queue_draw()
            self.update()
            if ev.type == Gdk.EventType._2BUTTON_PRESS and self.sel:
                self.run(47)
        w.connect("draw", paint)
        w.connect("button-press-event", press)
        return w

    def turn(self, d):
        ids = [i for i, _n in self.book.pages]
        if self.sel in ids and 0 <= ids.index(self.sel) + d < len(ids):
            self.sel, self.fmt = ids[ids.index(self.sel) + d], None
            self.show_book()
            self.arrange()

    # -- commands
    def run(self, i):
        if self.quiet or not self.enabled(i):
            return
        if i in self.opts:
            self.opts[i] = not self.opts[i]
            self.sec["toolbar" if i == 37 else "statusbar"] = str(int(self.opts[i]))
            self.bars()
            self.update()
        elif i in (45, 46, 47):
            self.view, self.fmt = i, None
            self.show_book()
            self.arrange()
        elif i in (39, 40, 48):
            self.tile(i)
        elif i in (41, 44):
            self.arrange()
            if i == 44:
                self.clip.read()
                self.show_book()
        else:
            {27: self.open, 28: self.save_as, 21: self.quit, 22: lambda: self.clip.put(self.item()), 35: self.paste, 52: self.paste_page,
             23: self.delete, 32: lambda: help_topics(self.win, "clipbrd"),
             20: lambda: about(self.win, APP, "paneless-clipbrd")}[i]()

    FILTERS = [("NT Clipboard File (*.CLP)", ["*.clp", "*.CLP"]), ("Win 3.1 Clipbrd (*.CLP)", ["*.clp", "*.CLP"]), ("All Files (*.*)", ["*"])]

    def open(self):
        a = filetools.file_dialog(self.win, False, self.FILTERS[:1] + self.FILTERS[2:], folder=self.sec.get("folder"))
        if a:
            self.load(a.path)

    def load(self, path):
        if (self.clip.data or self.clip.others) and message(self.win, S(212), S(213), "question", ("Yes", "No")) != "Yes":
            return
        try:
            if os.path.getsize(path) > 4 * MAX:
                raise ValueError("too big")
            with open(path, "rb") as f:
                data = read_clp(f.read())
        except Exception:
            message(self.win, APP, S(26), "error")
            return
        self.sec["folder"] = os.path.dirname(path)
        self.clip.put(data)
        self.activate(self.kids[1])

    def save_as(self):
        a = filetools.file_dialog(self.win, True, self.FILTERS[:2], folder=self.sec.get("folder"), name="*.clp")
        if not a:
            return
        path = a.path if a.path.lower().endswith(".clp") else a.path + ".clp"
        try:
            filetools.write_file(path, write_clp(self.clip.data, a.index == 1))
        except Exception:
            message(self.win, APP, S(26), "error")
            return
        self.sec["folder"] = os.path.dirname(path)

    def paste(self):
        d = dialog(self.win, MOD, 300, "Paste")
        d.page.sensitive(304, False)                            # sharing: greyed, see the top of this file
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            name = d.page.text(301).strip()
            if not name or len(name) > 47:
                continue
            if any(c in name for c in "=,\\"):
                message(d, S(47), S(49), "warning")
                continue
            if any(n.lower() == name.lower() for _i, n in self.book.pages) and \
                    message(d, S(47), S(36), "question", ("Yes", "No"), "No") != "Yes":
                continue
            self.store(name)
            break
        d.destroy()

    def paste_page(self):
        self.store(dict(self.book.pages)[self.sel])

    def store(self, name):
        try:
            self.sel = self.book.add(name, self.clip.data)
        except OSError:
            message(self.win, APP, S(26), "error")
        self.show_book()
        self.arrange()

    def delete(self):
        if self.active is self.kids[1]:
            if message(self.win, S(212), S(213), "question", ("Yes", "No")) == "Yes":
                self.clip.clear()
            return
        if message(self.win, S(44), S(45).replace("\\'", "'") % dict(self.book.pages)[self.sel], "question", ("OK", "Cancel")) == "OK":
            try:
                self.book.remove(self.sel)
            except OSError:
                message(self.win, APP, S(26), "error")
            self.sel = None
            if not self.book.pages and self.view == 47:
                self.view = 45
            self.show_book()
            self.arrange()

    def key(self, _w, ev):
        if self.active is self.kids[0]:
            if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self.sel and self.view != 47:
                self.run(47)
                return True
            if ev.state & CTRL and ev.keyval in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down) and self.view == 47:
                self.turn(-1 if ev.keyval == Gdk.KEY_Page_Up else 1)
                return True
        if ev.state & CTRL and ev.keyval in (Gdk.KEY_F6, Gdk.KEY_Tab):
            self.activate(self.kids[1 - self.kids.index(self.active)])
            return True
        return False

    def quit(self):
        self.sec["view"] = str(self.view)
        filetools.remember_place(self.win, self.sec)
        save_ini(MOD, self.cfg)
        self.clip.keep()
        self.win.hide()
        GLib.timeout_add(200, Gtk.main_quit)

    # -- toolbar and status bar
    def tool_cells(self):
        x = 0
        for t in TOOLS:
            if t is None:
                x += 8
            else:
                yield t, x
                x += 23

    def draw_tools(self, w, cr):
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, 28, FACE)
        edge(cr, 0, 0, W, 28, HILIGHT, SHADOW)
        for (i, pic), x in self.tool_cells():
            on = self.enabled(i)
            ck = i in (45, 46, 47) and self.view == i and on
            if ck or self.tdown == i:
                edge(cr, x, 3, 23, 22, SHADOW, HILIGHT)
                edge(cr, x + 1, 4, 21, 20, DKSHADOW, FACE)
            else:
                edge(cr, x, 3, 23, 22, HILIGHT, DKSHADOW)
                edge(cr, x + 1, 4, 21, 20, FACE, SHADOW)
            k = int(ck or self.tdown == i)
            blit(cr, surface("clipbrd/tools%s.png" % ("" if on else "-off")), x + 3 + k, 6 + k, pic * 16, 0, 16, 15)
        return False

    def tool_at(self, x, y):
        return next((t[0] for t, bx in self.tool_cells() if bx <= x < bx + 23 and 3 <= y < 25), None)

    def tool_press(self, _w, ev):
        i = self.tool_at(ev.x, ev.y)
        self.tdown = i if i and ev.button == 1 and self.enabled(i) else None
        self.tools.queue_draw()

    def tool_release(self, _w, ev):
        i, self.tdown = self.tdown, None
        self.tools.queue_draw()
        if i and self.tool_at(ev.x, ev.y) == i:
            self.run(i)

    def tool_tip(self, _w, x, y, _k, tip):
        i = self.tool_at(x, y)
        tip.set_text(S(4608 + i) if i else "")
        return bool(i)

    def hint(self, s):
        self.help_id = s
        self.status.queue_draw()

    def said(self):
        n = len(self.book.pages)
        return self.help_id if self.help_id is not None else (S(41) if n == 1 else S(42, n)) if self.active is self.kids[0] else self.active.title

    def draw_status(self, w, cr):
        W = w.get_allocated_width()
        n = len(self.book.pages)
        fill(cr, 0, 0, W, 21, FACE)
        if self.help_id is not None:                    # a menu is open: its sentence has the whole bar
            draw_text(cr, w, self.help_id, 4, 5, BLACK)
        else:
            thin_sunken(cr, 0, 2, 86, 19)
            thin_sunken(cr, 88, 2, max(1, W - 88 - 60), 19)
            draw_text(cr, w, (S(41) if n == 1 else S(42, n)) if self.active is self.kids[0] else self.active.title, 4, 5, BLACK)
        for k in range(3):
            for i in range(12 - 4 * k):
                x, y = W - 13 + 4 * k + i, 19 - i
                fill(cr, x, y - 1, 2, 1, SHADOW)
                fill(cr, x - 1, y - 1, 1, 1, HILIGHT)
        return True


def main(argv=None):
    a = [x for x in (argv or [])[1:] if x and not x.startswith("--")]
    Viewer(a[0] if a else None)
    Gtk.main()
