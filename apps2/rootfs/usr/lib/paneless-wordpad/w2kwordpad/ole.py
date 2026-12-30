"""Objects in WordPad's documents: files packed by Object Packager ("Package") and sounds ("Wave Sound").

In RTF an object is {\\object\\objemb ... {\\*\\objclass NAME}{\\*\\objdata HEX}{\\result PICTURE}}. The data is the stream of OLE 1
(MS-OLEDS 2.2.5): version, 2 = embedded, class, topic, item, native data. A package's native data is what packager.exe wrote:
2, label, file name, 0, 3, the place it had, the file itself. WordPad and Word of Windows read and write exactly this.
"""
import os
import re
import struct
import tempfile

from gi.repository import Gdk, GdkPixbuf, Gio, Gtk, Pango, PangoCairo
import cairo

from . import rich, rtf

LIMIT = 64 << 20                                           # a document holds every byte of a file as two letters
KINDS = {"package": "Package", "soundrec": "Wave Sound"}
# what runs by itself when it is opened (the list Windows calls executable), and what does so here
PROGRAMS = set("ade adp app appimage bas bat bash chm cmd com cpl crt csh deb desktop dll exe flatpakref fish hlp hta inf ins isp jar js jse ksh lnk mdb mde "
               "msc msi msp mst ocx pcd php pif pl ps1 py pyc pyw rb reg rpm run scf scr sct sh shb shs so sys url vb vbe vbs vxd wsc wsf wsh zsh".split())


class Obj:
    __slots__ = ("cls", "name", "label", "data")

    def __init__(self, cls, name, label, data):
        self.cls, self.name, self.label, self.data = cls, name, label, data

    @property
    def kind(self):
        return KINDS[self.cls.lower()]


def _str(b):
    """A name as Windows wrote it: in the code page of the west, ours in UTF-8 when that has no such letter"""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


def _bytes(s):
    try:
        return s.encode("cp1252")
    except UnicodeEncodeError:
        return s.encode("utf-8")


def safe_name(name):
    """Only the last part of the name, without anything that could lead out of the folder it is written to"""
    name = re.sub(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", "", re.split(r"[\\/]", name)[-1]).strip().lstrip(".")
    root, ext = os.path.splitext(name)
    return (root[:100] + ext[:20]) or "Package"


def package(name, label, data):
    n = _bytes(name)
    return (struct.pack("<H", 2) + _bytes(label) + b"\0" + n + b"\0" + struct.pack("<HHI", 0, 3, len(n) + 1) + n + b"\0" +
            struct.pack("<I", len(data)) + data)


def _unpack(d):
    if d[:2] != b"\2\0":
        return None
    a = d.index(b"\0", 2)
    b = d.index(b"\0", a + 1)
    kind, n = struct.unpack_from("<HI", d, b + 3)
    if kind != 3:                                          # 1: a command line. It is not run
        return None
    at = b + 9 + n
    size = struct.unpack_from("<I", d, at)[0]
    if at + 4 + size > len(d):
        return None
    return safe_name(_str(d[a + 1:b])), _str(d[2:a]), d[at + 4:at + 4 + size]


def native(obj):
    return package(obj.name, obj.label, obj.data) if obj.cls == "Package" else obj.data


def read(raw):
    """The RTF group of a picture or object -> Obj, or None for a picture and for any object that is not one of ours"""
    if "\\objdata" not in raw[:4096] or "\\objemb" not in raw[:4096]:
        return None
    m = re.search(r"\{\\\*\\objdata(?![a-z])", raw)
    if m is None:
        return None
    h = re.sub(r"[^0-9a-fA-F]", "", raw[m.end():rtf.group_end(raw, m.start()) - 1])
    d = bytes.fromhex(h[:len(h) & ~1])
    try:
        if struct.unpack_from("<I", d, 4)[0] != 2:
            return None
        pos, part = 8, []
        for _ in range(3):
            n = struct.unpack_from("<I", d, pos)[0]
            part.append(d[pos + 4:pos + 4 + n].rstrip(b"\0"))
            pos += 4 + n
        size = struct.unpack_from("<I", d, pos)[0]
        body = d[pos + 4:pos + 4 + size]
        if len(body) != size:
            return None
        cls = part[0].decode("latin-1")
        if cls.lower() == "package":
            got = _unpack(body)
            return Obj("Package", *got) if got else None
        if cls.lower() == "soundrec" and body[:4] == b"RIFF" and body[8:12] == b"WAVE":
            return Obj("SoundRec", "Wave Sound.wav", "Wave Sound", body)
    except (struct.error, ValueError):
        pass
    return None


def write(obj, pb):
    """Obj and the picture that stands for it -> RTF group"""
    cls, d = obj.cls.encode("latin-1") + b"\0", native(obj)
    h = (struct.pack("<III", 0x501, 2, len(cls)) + cls + struct.pack("<III", 0, 0, len(d)) + d + struct.pack("<II", 0x501, 0)).hex()
    w, hh = pb.get_width() * rich.TW, pb.get_height() * rich.TW
    return "{\\object\\objemb\\objw%d\\objh%d{\\*\\objclass %s}{\\*\\objdata \n%s\n}{\\result %s}}" % (
        w, hh, obj.cls, "\n".join(h[i:i + 128] for i in range(0, len(h), 128)), rich.encode(pb))


def picture_of(raw):
    """The picture an object shows, alone"""
    return rich.decode(raw)[0]


# ---------------------------------------------------------------- how it looks
def icon_of(name, data=b""):
    """The icon Explorer shows for such a file, 32x32"""
    if isinstance(name, Gio.Icon):
        gicon = name
    else:
        ctype, _sure = Gio.content_type_guess(name, data[:4096] or None)
        gicon = Gio.content_type_get_icon(ctype)
    theme = Gtk.IconTheme.get_default()
    for g in (gicon, Gio.ThemedIcon.new("text-x-generic")):
        info = theme.lookup_by_gicon(g, 32, Gtk.IconLookupFlags.FORCE_SIZE)
        if info is not None:
            try:
                return info.load_icon()
            except Exception:                              # a damaged picture: the next one
                continue
    return rich.Pictures.blank(32, 32)


def picture(icon, label):
    """As packager.exe draws it: the icon and its label below, in the middle"""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1)
    lay = PangoCairo.create_layout(cairo.Context(s))
    lay.set_font_description(Pango.FontDescription("Microsoft Sans Serif 8"))
    lay.set_alignment(Pango.Alignment.CENTER)
    lay.set_text(label if len(label) <= 60 else label[:57] + "...", -1)
    tw, th = lay.get_pixel_size() if label else (0, 0)
    w, h = max(tw + 4, icon.get_width() + 8), icon.get_height() + 2 + (th + 1 if label else 0)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(s)
    cr.set_source_rgb(1, 1, 1)
    cr.paint()
    Gdk.cairo_set_source_pixbuf(cr, icon, (w - icon.get_width()) // 2, 1)
    cr.paint()
    if label:
        opt = cairo.FontOptions()
        opt.set_antialias(cairo.ANTIALIAS_NONE)
        cr.set_source_rgb(0, 0, 0)
        PangoCairo.context_set_font_options(lay.get_context(), opt)
        lay.context_changed()
        cr.move_to((w - tw) // 2, icon.get_height() + 2)
        PangoCairo.show_layout(cr, lay)
    return Gdk.pixbuf_get_from_surface(s, 0, 0, w, h)


# ---------------------------------------------------------------- files
class TooLarge(Exception):
    pass


def from_file(path):
    """A file on the disk -> Obj: a .wav is a sound, anything else a package. OSError, TooLarge"""
    with open(path, "rb") as f:
        if os.fstat(f.fileno()).st_size > LIMIT:
            raise TooLarge
        data = f.read(LIMIT + 1)
    name = os.path.basename(path)
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return Obj("SoundRec", name, name, data)
    return Obj("Package", safe_name(name), name, data)


def group(obj, icon=None):
    """Obj -> RTF with the icon of its file"""
    if obj.kind == "Wave Sound":
        return write(obj, picture(icon or icon_of(Gio.ThemedIcon.new_from_names(["sndrec32", "paneless-sndrec32", "audio-x-generic"])), ""))
    return write(obj, picture(icon or icon_of(obj.name, obj.data), obj.label))


def is_program(obj):
    """Would opening it run something? By its name, by the kind Linux finds in it, and by how it begins"""
    ext = os.path.splitext(obj.name)[1][1:].lower()
    ctype = Gio.content_type_guess(None, obj.data[:4096] or b" ")[0]
    return ext in PROGRAMS or obj.data[:2] in (b"MZ", b"#!") or obj.data[:4] == b"\x7fELF" or Gio.content_type_is_a(ctype, "application/x-executable")


def lay_out(obj):
    """The contents as a file of its own, in a new folder only this user can look into; it is never marked as a program -> path"""
    folder = tempfile.mkdtemp(prefix="paneless-package-")
    path = os.path.join(folder, safe_name(obj.name))
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(obj.data)
    return path
