"""Pictures and the Clipboard for WordPad: RTF \\pict groups <-> pixbufs, and RTF on the Clipboard."""
import re
import struct

from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk

from . import rtf

TW = 15                                                    # twips per pixel at 96 dpi
RTF_TARGETS = ("text/rtf", "application/rtf", "text/richtext", "Rich Text Format")
FILES, WAVE = "x-special/gnome-copied-files", "audio/x-wav"
IMAGE_TARGETS = ("image/png", "image/bmp", "image/x-bmp", "image/x-MS-bmp", "image/tiff", "image/jpeg")


# ---------------------------------------------------------------- pictures
def _load(data):
    ld = GdkPixbuf.PixbufLoader()
    try:
        ld.write(data)
        ld.close()
        return ld.get_pixbuf()
    except GLib.Error:
        try:
            ld.close()
        except GLib.Error:
            pass
        return None


def _dib(data):
    """A device independent bitmap is a .bmp file without its file header."""
    if len(data) < 40:
        return None
    size, _w, _h, _pl, bits, comp, _img, _x, _y, used, _imp = struct.unpack_from("<IiiHHIIiiII", data)
    if size < 40 or bits not in (1, 4, 8, 16, 24, 32):
        return None
    off = 14 + size + 4 * (used or (1 << bits if bits <= 8 else 0)) + (12 if comp == 3 and size == 40 else 0)
    return _load(b"BM" + struct.pack("<IHHI", 14 + len(data), 0, 0, off) + data)


def _wmf(data):
    """The bitmap in a Windows metafile that only shows one (what Windows programs write for a picture)."""
    if data[:4] == b"\xd7\xcd\xc6\x9a":
        data = data[22:]
    pos = 18
    while pos + 6 <= len(data):
        words, fn = struct.unpack_from("<IH", data, pos)
        skip = {0x0F43: 28, 0x0B41: 26, 0x0940: 22}.get(fn)      # StretchDIBits, DibStretchBlt, DibBitBlt
        if skip:
            return _dib(data[pos + skip:pos + words * 2])
        if fn == 0 or words < 3:
            break
        pos += words * 2
    return None


def decode(raw):
    """RTF group -> (pixbuf or None, width, height in pixels)."""
    def num(k, src, d=0):
        m = re.search(r"\\%s(-?\d+)" % k, src)
        return int(m.group(1)) if m else d
    i = raw.find("{\\pict")
    if i < 0:
        m = re.search(r"\{\s*(?:\\\*)?\s*\\(?:shp)?pict(?![a-z])", raw)
        i = m.start() if m else -1
    if i < 0:                                              # an object that has no picture of itself
        return None, max(32, num("objw", raw) // TW), max(32, num("objh", raw) // TW)
    if raw[i:].startswith("{\\*\\shppict"):
        i = raw.find("{\\pict", i + 1)
    g = raw[i:rtf.group_end(raw, i) - 1]
    m = re.search(r"\\bin(\d+) ?", g)
    if m:
        head, data = g[:m.start()], g[m.end():m.end() + int(m.group(1))].encode("latin-1", "replace")
    else:
        g = re.sub(r"\{[^{}]*\}", "", g[1:])               # {\*\picprop ...}, {\*\blipuid ...}
        m = re.match(r"(?:\\[a-zA-Z*]+-?\d*\s?|\s)*", g)
        head, h = m.group(), re.sub(r"[^0-9a-fA-F]", "", g[m.end():])
        data = bytes.fromhex(h[:len(h) & ~1])
    pb = _wmf(data) if "\\wmetafile" in head else _dib(data) if "\\dibitmap" in head else _load(data)
    w, h = num("picwgoal", head) / TW, num("pichgoal", head) / TW
    if not w or not h:
        w, h = (pb.get_width(), pb.get_height()) if pb else (num("picw", head) / 26.46, num("pich", head) / 26.46)
    w, h = w * num("picscalex", head, 100) / 100, h * num("picscaley", head, 100) / 100
    return pb, max(1, min(4000, round(w))), max(1, min(4000, round(h)))


def encode(pb):
    """pixbuf -> RTF group, as PNG (Word, LibreOffice and this WordPad read it), shown at its own size."""
    ok, data = pb.save_to_bufferv("png", [], [])
    h, w, hh = data.hex(), pb.get_width(), pb.get_height()
    return "{\\pict\\pngblip\\picw%d\\pich%d\\picwgoal%d\\pichgoal%d\n%s}" % (
        w, hh, w * TW, hh * TW, "\n".join(h[i:i + 128] for i in range(0, len(h), 128)))


class Pictures:
    """The pictures of one document. A GtkTextBuffer hands back the pixbuf it was given; its number leads to the RTF."""

    def __init__(self):
        self.raw, self.full, self.pix = {}, {}, {}

    def pixbuf(self, pic):
        """What to put in the text buffer for a rtf.Pic."""
        key = str(hash(pic.raw))
        if key not in self.pix:
            pb, w, h = decode(pic.raw)
            self.full[key] = pb
            if pb is None:
                show = self.blank(w, h)
            elif (pb.get_width(), pb.get_height()) == (w, h):
                show = pb.copy()
            else:
                show = pb.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
            show.set_option("w2k-pic", key)
            self.raw[key], self.pix[key] = pic.raw, show
        return self.pix[key]

    def pic(self, pb):
        key = pb.get_option("w2k-pic")
        return rtf.Pic(self.raw[key]) if key in self.raw else rtf.Pic(encode(pb))

    def image(self, pic):
        """The picture at its full size, or None for an object nothing here can draw."""
        self.pixbuf(pic)
        return self.full[str(hash(pic.raw))]

    @staticmethod
    def blank(w, h):
        """An empty frame: the object is kept, but there is no picture of it."""
        import cairo
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr = cairo.Context(s)
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        cr.set_source_rgb(.5, .5, .5)
        cr.set_line_width(1)
        cr.rectangle(.5, .5, w - 1, h - 1)
        cr.move_to(0, 0)
        cr.line_to(w, h)
        cr.move_to(w, 0)
        cr.line_to(0, h)
        cr.stroke()
        return Gdk.pixbuf_get_from_surface(s, 0, 0, w, h)


# ---------------------------------------------------------------- Clipboard
class Clip:
    """Owns the Clipboard with several formats at once (GtkClipboard cannot do that from Python)."""

    def __init__(self):
        self.w = Gtk.Invisible()
        self.w.show()
        self.data = {}
        self.w.connect("selection-get", self._get)

    def put(self, rtf_text, text, image=None):
        self.data = {"rtf": rtf_text.encode("latin-1", "replace"), "text": text, "image": image}
        sel = Gdk.SELECTION_CLIPBOARD
        Gtk.selection_clear_targets(self.w, sel)
        if not Gtk.selection_owner_set(self.w, sel, Gtk.get_current_event_time()):
            return
        for n in RTF_TARGETS:
            Gtk.selection_add_target(self.w, sel, Gdk.Atom.intern(n, False), 0)
        if image is not None:
            for n in IMAGE_TARGETS:
                Gtk.selection_add_target(self.w, sel, Gdk.Atom.intern(n, False), 1)
        if text:
            for n in ("UTF8_STRING", "text/plain;charset=utf-8", "text/plain", "TEXT", "STRING", "COMPOUND_TEXT"):
                Gtk.selection_add_target(self.w, sel, Gdk.Atom.intern(n, False), 2)

    def _get(self, _w, sel, info, _t):
        if info == 0:
            sel.set(sel.get_target(), 8, self.data["rtf"])
        elif info == 1:
            sel.set_pixbuf(self.data["image"])
        elif info == 2:
            sel.set_text(self.data["text"], -1)

    def keep(self):
        """Before the program ends: give the Clipboard's contents to the desktop, so they can still be pasted."""
        if Gdk.selection_owner_get(Gdk.SELECTION_CLIPBOARD) != self.w.get_window() or not self.data:
            return
        man = Gdk.Atom.intern("CLIPBOARD_MANAGER", False)
        if not Gdk.Display.get_default().supports_clipboard_persistence():
            return
        loop = GLib.MainLoop()
        h = self.w.connect("selection-received", lambda *_: loop.quit())
        t = GLib.timeout_add(3000, lambda: loop.quit() or True)
        if Gtk.selection_convert(self.w, man, Gdk.Atom.intern("SAVE_TARGETS", False), Gdk.CURRENT_TIME):
            loop.run()
        GLib.source_remove(t)
        self.w.disconnect(h)


def offers(cb):
    """What the Clipboard has: a set of "rtf", "text", "image", "files" (copied in Explorer), "wave" (copied in Sound Recorder)."""
    ok, atoms = cb.wait_for_targets()
    names = {a.name() for a in atoms or ()} if ok else set()
    out = set()
    if names & set(RTF_TARGETS):
        out.add("rtf")
    if any(n.startswith("image/") for n in names):
        out.add("image")
    if names & {"UTF8_STRING", "STRING", "TEXT", "text/plain", "text/plain;charset=utf-8"}:
        out.add("text")
    if FILES in names:
        out.add("files")
    if WAVE in names:
        out.add("wave")
    return out


def read_files(cb):
    """The files on this computer that Explorer has put on the Clipboard"""
    sd = cb.wait_for_contents(Gdk.Atom.intern(FILES, False))
    uris = (sd.get_data() or b"").decode("utf-8", "replace").split("\n")[1:] if sd is not None else []
    return [p for p in (Gio.File.new_for_uri(u.strip()).get_path() for u in uris if u.strip()) if p]


def read_wave(cb):
    sd = cb.wait_for_contents(Gdk.Atom.intern(WAVE, False))
    d = sd.get_data() if sd is not None else None
    return d if d and d[:4] == b"RIFF" and d[8:12] == b"WAVE" else None


def read_rtf(cb):
    for n in RTF_TARGETS:
        sd = cb.wait_for_contents(Gdk.Atom.intern(n, False))
        if sd is not None and sd.get_data() and sd.get_data()[:5] == b"{\\rtf":
            return rtf.parse(sd.get_data(), fragment=True)
    return None
