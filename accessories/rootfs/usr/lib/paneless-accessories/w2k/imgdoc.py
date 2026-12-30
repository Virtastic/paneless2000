"""Imaging's documents: pages of a TIFF, BMP, JPG or other picture file, their colours, compression and resolution, and the
annotations that lie on top of a page. Annotations are kept in a TIFF the way Imaging for Windows keeps them (private tag 32932,
the published "Kodak/Wang annotation" layout), so the picture below stays as it is."""
import io
import math
import os
import struct
import subprocess
import tempfile
import time

import cairo
from PIL import Image, ImageChops, ImageOps, TiffImagePlugin

from .common import Pango, PangoCairo

Image.MAX_IMAGE_PIXELS = 400_000_000                    # a scanned A3 page at 1200 dpi still opens; a "picture bomb" does not
TAG = 32932
# OIAN_MARK_ATTRIBUTES.uType
IMAGE, IMAGEREF, LINE, FREE, HOLLOW, FILLED, TEXT, TEXTFILE, STAMP, NOTE = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
WORDS = (TEXT, TEXTFILE, STAMP, NOTE)
# page kinds, in the order of the Color page; and what each may be compressed with
KINDS = ("bw", "gray16", "gray256", "color16", "color256", "rgb")
COMPRESSION = {"none": "raw", "g3": "group3", "mh": "tiff_ccitt", "g4": "group4", "packbits": "packbits", "lzw": "tiff_lzw",
               "jpeg": "jpeg"}
ALLOWED = {"bw": ("g3", "mh", "g4", "packbits", "none"), "gray16": ("none", "packbits", "lzw"),
           "gray256": ("none", "jpeg", "lzw"), "color16": ("none", "packbits", "lzw"), "color256": ("none", "lzw"),
           "rgb": ("none", "jpeg", "lzw")}
STANDARD = {"bw": "g4", "gray16": "lzw", "gray256": "jpeg", "color16": "lzw", "color256": "lzw", "rgb": "jpeg"}
KEEP = (269, 270, 285, 305, 315, 316, 700, 33432, 34665, 34675)         # what a page says about itself and must not lose
SAVES = {".tif": "TIFF", ".tiff": "TIFF", ".jfx": "TIFF", ".bmp": "BMP", ".dib": "BMP", ".jpg": "JPEG", ".jpeg": "JPEG",
         ".jpe": "JPEG", ".png": "PNG"}


class Page:
    def __init__(self, im, dpi=(96, 96), comp=None, anns=None, tags=None, kind=None):
        self.im, self.anns, self.tags = im, anns or [], tags or {}
        x, y = (float(d or 0) for d in dpi)
        if min(x, y) < 20 or max(x, y) > 4800:           # no real measure, at best the shape of a dot
            x, y = (96, 96 * y / x) if x > 0 and .2 < y / x < 5 else (96, 96)
        self.dpi = (x, y)
        self.kind = kind or kind_of(im)
        self.comp = comp if comp in ALLOWED[self.kind] else STANDARD[self.kind]
        self.quality = 90
        self.info = {}
        self.undo, self.redo = [], []
        self._surf = None

    @property
    def size(self):
        return self.im.size

    def surface(self):
        """The page as a cairo picture, made when it is first shown."""
        if self._surf is None:
            self._surf = to_surface(self.im)
        return self._surf

    def changed(self):
        self._surf = None

    def state(self):
        return (self.im, self.dpi, self.kind, self.comp, self.quality, [dict(a) for a in self.anns])

    def restore(self, s):
        self.im, self.dpi, self.kind, self.comp, self.quality, self.anns = s[0], s[1], s[2], s[3], s[4], [dict(a) for a in s[5]]
        self.changed()

    # -- turning
    def rotate(self, deg):
        """deg: 90 = to the right, -90 (270) = to the left, 180. The annotations turn with the page."""
        deg %= 360
        w, h = self.im.size
        self.im = self.im.transpose({90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
                                     270: Image.Transpose.ROTATE_90}[deg])
        if deg != 180:
            self.dpi = (self.dpi[1], self.dpi[0])

        def pt(x, y):
            return {90: (h - y, x), 180: (w - x, h - y), 270: (y, w - x)}[deg]
        for a in self.anns:
            l, t, r, b = a["r"]
            p, q = pt(l, t), pt(r, b)
            a["r"] = [min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])]
            if a.get("pts"):
                a["pts"] = [pt(*z) for z in a["pts"]]
            a["rot"] = (a.get("rot", 0) + deg) % 360
        self.changed()

    # -- other colours, resolution and size
    def convert(self, kind, dpi=None, size=None):
        w, h = self.im.size
        if dpi and size is None:                        # another resolution keeps the paper size
            size = (max(1, round(w * dpi[0] / self.dpi[0])), max(1, round(h * dpi[1] / self.dpi[1])))
        if size and tuple(size) != self.im.size:
            fx, fy = (dpi[0] / self.dpi[0], dpi[1] / self.dpi[1]) if dpi else (1, 1)
            src = self.im
            if (fx, fy) != (1, 1):
                src = (src if src.mode in ("L", "RGB") else src.convert("RGB" if self.kind not in ("bw", "gray16") else "L")).resize(
                    (max(1, round(w * fx)), max(1, round(h * fy))), Image.Resampling.LANCZOS)
            if src.size != tuple(size):                 # a larger page gets white paper, a smaller one is cut
                paper = Image.new("RGB", size, "white")
                paper.paste(flat(src), (0, 0))
                src = paper
            self.im = src
            for a in self.anns:
                a["r"] = [a["r"][0] * fx, a["r"][1] * fy, a["r"][2] * fx, a["r"][3] * fy]
                if a.get("pts"):
                    a["pts"] = [(x * fx, y * fy) for x, y in a["pts"]]
        if dpi:
            self.dpi = tuple(float(d) for d in dpi)
        self.im, self.kind = to_kind(self.im, kind), kind
        if self.comp not in ALLOWED[kind]:
            self.comp = STANDARD[kind]
        self.changed()

    # -- annotations
    def burn(self):
        """Make Annotations Permanent."""
        if not self.anns:
            return
        s = to_surface(self.im)
        cr = cairo.Context(s)
        for a in self.anns:
            paint(cr, a, self.dpi[1])
        s.flush()
        w, h = self.im.size
        im = Image.frombuffer("RGB", (w, h), bytes(s.get_data()), "raw", "BGRX", s.get_stride(), 1)
        self.im, self.anns = to_kind(im, self.kind), []
        self.changed()


def kind_of(im):
    if im.mode == "1":
        return "bw"
    if im.mode in ("L", "I;16", "I", "F"):
        return "gray256"
    if im.mode == "P":
        n = len(im.getpalette() or b"") // 3
        return "color16" if n <= 16 else "color256"
    return "rgb"


def flat(im):
    """Without transparency: on white paper."""
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im = im.convert("RGBA")
        paper = Image.new("RGB", im.size, "white")
        paper.paste(im, mask=im.getchannel("A"))
        return paper
    if im.mode in ("I;16", "I;16B", "I;16L", "I", "F"):
        lo, hi = im.getextrema()
        return im.convert("F").point(lambda v: v * (255 / max(1, hi if hi > 255 else 255))).convert("L")
    return im if im.mode in ("1", "L", "RGB", "P") else im.convert("RGB")


def to_kind(im, kind):
    im = flat(im)
    if kind == "bw":
        return im if im.mode == "1" else im.convert("L").convert("1")
    if kind == "gray16":
        return im.convert("L").point(lambda v: (v * 15 + 127) // 255 * 17)
    if kind == "gray256":
        return im.convert("L")
    if kind in ("color16", "color256"):
        n = 16 if kind == "color16" else 256
        if im.mode == "P" and len(im.getpalette() or b"") // 3 <= n:
            return im
        return im.convert("RGB").quantize(n)
    return im.convert("RGB")


def to_surface(im):
    im = flat(im).convert("RGB")
    w, h = im.size
    st = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_RGB24, w)
    buf = bytearray(im.tobytes("raw", "BGRX", st, 1))
    return cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_RGB24, w, h, st)


# ---------------------------------------------------------------- opening
class Document:
    def __init__(self, path=None, pages=None, fmt="TIFF"):
        self.path, self.pages, self.fmt = path, pages or [], fmt
        self.dirty = False

    @property
    def multi(self):
        return self.fmt == "TIFF"

    @property
    def read_only(self):
        return bool(self.path) and os.path.exists(self.path) and not os.access(self.path, os.W_OK)


def load(path):
    """-> Document. Raises OSError or ValueError when it is no picture that can be read."""
    try:
        im = Image.open(path)
    except Image.UnidentifiedImageError:
        return Document(path, [Page(by_pixbuf(path))], "OTHER")
    except Image.DecompressionBombError as e:
        raise ValueError(str(e))
    fmt = im.format
    if fmt == "WMF":                                    # drawings (.wmf, .emf) need a program that draws them
        im.close()
        return Document(path, [Page(by_office(path))], "OTHER")
    pages = []
    with im:
        if fmt == "TIFF":
            for n in range(getattr(im, "n_frames", 1)):
                im.seek(n)
                pages.append(tiff_page(im))
        else:
            im.load()
            info = dict(im.info)
            exif = im.getexif()
            pic = ImageOps.exif_transpose(im) if exif.get(274, 1) != 1 else im.copy()
            pic.info = {k: v for k, v in info.items() if k in ("transparency",)}
            if fmt not in ("JPEG", "PNG", "BMP", "MPO"):
                pic = flat(pic)
            p = Page(pic, info.get("dpi") or (96, 96))
            if exif:
                exif[274] = 1
                p.info["exif"] = exif.tobytes()
            if info.get("icc_profile"):
                p.info["icc_profile"] = info["icc_profile"]
            pages.append(p)
    return Document(path, pages, {"MPO": "JPEG", "DIB": "BMP"}.get(fmt, fmt))


def by_office(path):
    """A Windows metafile, drawn by the office program without a window."""
    with tempfile.TemporaryDirectory(prefix="imaging-") as t:
        try:
            subprocess.run(["soffice", "-env:UserInstallation=file://" + t + "/p", "--headless", "--norestore", "--convert-to", "png",
                            "--outdir", t, os.path.abspath(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=90)
            out = [n for n in os.listdir(t) if n.endswith(".png")]
            with Image.open(os.path.join(t, out[0])) as im:
                im = flat(im.copy()).convert("RGB")
                box = ImageChops.invert(im).getbbox()       # the drawing without the sheet of paper around it
                return im.crop(box) if box else im
        except (IndexError, subprocess.SubprocessError) as e:
            raise ValueError(str(e))


def tiff_page(im):
    tags = dict(im.tag_v2)
    comp = {1: "none", 2: "mh", 3: "g3", 4: "g4", 5: "lzw", 6: "jpeg", 7: "jpeg", 32773: "packbits"}.get(tags.get(259, 1), "lzw")
    dpi = im.info.get("dpi") or (96, 96)
    im.load()
    pic = im.copy()
    if tags.get(274, 1) != 1:
        pic = ImageOps.exif_transpose(pic) or pic
    pic.info = {}
    if pic.mode in ("CMYK", "YCbCr", "LAB", "RGBX"):
        pic = pic.convert("RGB")
    raw = tags.get(TAG)
    try:
        anns = decode(raw) if isinstance(raw, bytes) else []
    except (struct.error, ValueError, IndexError):
        anns = []
    kind = None
    if pic.mode == "L" and comp != "jpeg":
        few = pic.getcolors(16)
        kind = "gray16" if few and all(v % 17 == 0 for _n, v in few) else None
    elif pic.mode == "P" and pic.getextrema()[1] < 16:
        pic.putpalette(pic.getpalette()[:48])
        kind = "color16"
    return Page(pic, dpi, comp, anns, {k: v for k, v in tags.items() if k in KEEP}, kind)


def by_pixbuf(path):
    """Pictures that only the desktop's own loaders know: SVG, HEIC, JPEG XL, XPM ..."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
    except GLib.Error as e:
        raise ValueError(e.message)
    return from_pixbuf(pb)


def from_pixbuf(pb):
    m = "RGBA" if pb.get_has_alpha() else "RGB"
    return flat(Image.frombuffer(m, (pb.get_width(), pb.get_height()), pb.get_pixels(), "raw", m, pb.get_rowstride(), 1).copy())


# ---------------------------------------------------------------- saving
def save(doc, path, fmt, write_file):
    """Write the whole document; the old file stays until the new one is complete. fmt: TIFF, BMP, JPEG or PNG. For a format
    without layers the caller has made the annotations permanent."""
    out = io.BytesIO()
    if fmt == "TIFF":
        with TiffImagePlugin.AppendingTiffWriter(out, True) as tf:
            for n, p in enumerate(doc.pages):
                write_tiff(tf, p, n, len(doc.pages))
                tf.newFrame()
    else:
        p = doc.pages[0]
        dpi = tuple(round(d) for d in p.dpi)
        extra = {k: v for k, v in p.info.items() if k in ("exif", "icc_profile") and fmt != "BMP"}
        if fmt == "JPEG":
            im = flat(p.im)
            im = im if im.mode in ("L", "RGB") else im.convert("L" if p.kind in ("bw", "gray16") else "RGB")
            im.save(out, "JPEG", quality=p.quality, dpi=dpi, **extra)
        elif fmt == "BMP":
            flat(p.im).save(out, "BMP", dpi=dpi)
        else:
            p.im.save(out, "PNG", dpi=dpi, **extra)
    data = out.getvalue()
    if fmt == "TIFF":                                   # never replace a good file by one that cannot be read back
        with Image.open(io.BytesIO(data)) as chk:
            if getattr(chk, "n_frames", 1) != len(doc.pages):
                raise OSError("the pages could not be written")
    write_file(path, data)


def write_tiff(tf, p, n, count):
    ifd = TiffImagePlugin.ImageFileDirectory_v2()
    for k, v in p.tags.items():
        if k not in (34665,):
            try:
                ifd[k] = v
            except (ValueError, TypeError):
                pass
    if count > 1:
        ifd[254] = 2
        ifd[297] = (n, count)
    if p.anns:
        ifd.tagtype[TAG] = 1
        ifd[TAG] = encode(p.anns, p.dpi[1])
    im = flat(p.im)
    comp = p.comp
    kw = {"quality": p.quality} if comp == "jpeg" else {}
    out = io.BytesIO()
    im.save(out, "TIFF", compression=COMPRESSION[comp], tiffinfo=ifd, dpi=p.dpi, **kw)
    data = bytearray(out.getvalue())
    if im.mode == "P":
        colour_map(data, im)
    tf.write(bytes(data))


def colour_map(data, im):
    """Pillow 12 writes a wrong ColorMap (tag 320) when libtiff compresses the page: put the right one in its place."""
    e = "<" if data[:2] == b"II" else ">"
    o, = struct.unpack_from(e + "I", data, 4)
    for n in range(struct.unpack_from(e + "H", data, o)[0]):
        tag, _ty, count, at = struct.unpack_from(e + "HHII", data, o + 2 + 12 * n)
        if tag == 320 and count == 768:
            pal = (im.getpalette("RGB") or []) + [0] * 768
            struct.pack_into(e + "768H", data, at, *[pal[3 * i + c] * 257 for c in range(3) for i in range(256)])


# ---------------------------------------------------------------- annotations in the file
_ATTR = struct.Struct("<I4i4B4BiiIII5i8B32sIiiI10i")                    # 164 bytes: OIAN_MARK_ATTRIBUTES


def named(name, data):
    return struct.pack("<II", 6, 12) + struct.pack("<8sI", name, len(data)) + data


def encode(anns, vres):
    out = struct.pack("<II", 0, 1)                                       # reserved; 1 = 32-bit little-endian
    out += struct.pack("<II", 2, 12) + struct.pack("<8sI", b"OiGroup", 11) + b"[Untitled]\0"
    for n, a in enumerate(anns):
        f = a.get("font") or {}
        c1, c2 = a.get("c1", (0, 0, 0)), a.get("c2", (0, 0, 0))
        l, t, r, b = (int(round(v)) for v in a["r"])
        size = int(f.get("size", 12))
        out += struct.pack("<II", 5, _ATTR.size) + _ATTR.pack(
            a["t"], l, t, r, b, c1[2], c1[1], c1[0], 0, c2[2], c2[1], c2[0], 0, bool(a.get("hl")), bool(a.get("tr")),
            int(a.get("w", 1)), 0, 0, size, 0, 0, 0, 700 if f.get("bold") else 400, bool(f.get("italic")),
            bool(f.get("underline")), bool(f.get("strike")), 0, 0, 0, 0, 0,
            f.get("face", "Arial").encode("cp1252", "replace")[:31], 0, int(a.get("time", 0)) & 0x7fffffff, 1, 0x0FF83F, *[0] * 10)
        out += named(b"OiGroup", b"[Untitled]\0") + named(b"OiIndex", b"%d\0" % (n + 1))
        if a.get("pts"):
            # the points count from the mark's own corner
            out += named(b"OiAnoDat", struct.pack("<ii", len(a["pts"]), len(a["pts"])) +
                         b"".join(struct.pack("<ii", int(round(x)) - l, int(round(y)) - t) for x, y in a["pts"]))
        if a["t"] in WORDS:
            s = a.get("text", "").replace("\n", "\r\n").encode("cp1252", "replace") + b"\0"
            out += named(b"OiAnText", struct.pack("<iIII", a.get("rot", 0) * 10, 1000, int(72000 / max(1, vres)), len(s)) + s)
        if a["t"] == IMAGE:
            out += named(b"OiFilNam", a.get("name", "stamp").encode("cp1252", "replace") + b"\0") + named(b"OiDIB", a["dib"])
            out += named(b"OiAnoDat", struct.pack("<8i6i", a.get("rot", 0) * 10, 1000, int(vres), int(vres), int(vres), int(vres), 0, 0,
                                                  *[0] * 6))
    return out


def decode(raw):
    if len(raw) < 8 or struct.unpack_from("<I", raw, 4)[0] != 1:
        return []
    o, anns, cur = 8, [], None
    while o + 8 <= len(raw):
        ty, n = struct.unpack_from("<II", raw, o)
        o += 8
        if o + n > len(raw):
            break
        if ty == 5:
            v = _ATTR.unpack_from(raw, o)
            o += n
            cur = {"t": v[0], "r": [float(x) for x in v[1:5]], "c1": (v[7], v[6], v[5]), "c2": (v[11], v[10], v[9]),
                   "hl": bool(v[13]), "tr": bool(v[14]), "w": max(1, v[15]), "time": v[33],
                   "font": {"size": min(400, abs(v[18])) or 12, "bold": v[22] >= 600, "italic": bool(v[23]), "underline": bool(v[24]),
                            "strike": bool(v[25]), "face": v[31].split(b"\0")[0].decode("cp1252", "replace") or "Arial"}}
            if v[34]:                                   # bVisible
                anns.append(cur)
        elif ty in (2, 6):
            name, size = struct.unpack_from("<8sI", raw, o)
            name = name.split(b"\0")[0].strip()
            o += n
            d = raw[o:o + size]
            o += size
            if ty == 2 or cur is None:
                continue
            if name == b"OiAnText" and len(d) >= 16:
                rot, _x, _s, ln = struct.unpack_from("<iIII", d)
                cur["rot"] = rot // 10 % 360 // 90 * 90
                cur["text"] = d[16:16 + ln].split(b"\0")[0].decode("cp1252", "replace").replace("\r\n", "\n")
            elif name == b"OiAnoDat" and cur["t"] in (LINE, FREE) and len(d) >= 8:
                k = min(struct.unpack_from("<i", d, 4)[0], (len(d) - 8) // 8)
                cur["pts"] = [(x + cur["r"][0], y + cur["r"][1]) for x, y in struct.iter_unpack("<ii", d[8:8 + 8 * k])]
            elif name == b"OiAnoDat" and len(d) >= 4:
                cur["rot"] = struct.unpack_from("<i", d)[0] // 10 % 360 // 90 * 90
            elif name == b"OiDIB":
                cur["dib"] = d
            elif name == b"OiFilNam":
                cur["name"] = d.split(b"\0")[0].decode("cp1252", "replace")
        else:
            o += n
    return [a for a in anns if a["t"] in (LINE, FREE) and len(a.get("pts", ())) > 1 or a["t"] in (HOLLOW, FILLED) or
            a["t"] in WORDS and a.get("text") or a["t"] == IMAGE and a.get("dib")]


def dib_of(im):
    b = io.BytesIO()
    flat(im).convert("RGB").save(b, "BMP")
    return b.getvalue()[14:]


def im_of(dib):
    hs, = struct.unpack_from("<I", dib)
    bpp, = struct.unpack_from("<H", dib, 14)
    used = struct.unpack_from("<I", dib, 32)[0] or (1 << bpp if bpp <= 8 else 0)
    return Image.open(io.BytesIO(b"BM" + struct.pack("<IHHI", 14 + len(dib), 0, 0, 14 + hs + used * 4) + dib))


# ---------------------------------------------------------------- drawing annotations (in the page's own pixels)
def text_layout(cr, a, vres, width):
    f = a.get("font") or {}
    lay = PangoCairo.create_layout(cr)
    fd = Pango.FontDescription()
    fd.set_family(f.get("face", "Arial"))
    fd.set_absolute_size(max(1, f.get("size", 12) * vres / 72) * Pango.SCALE)
    fd.set_weight(Pango.Weight.BOLD if f.get("bold") else Pango.Weight.NORMAL)
    fd.set_style(Pango.Style.ITALIC if f.get("italic") else Pango.Style.NORMAL)
    lay.set_font_description(fd)
    al = Pango.AttrList()
    if f.get("underline"):
        al.insert(Pango.attr_underline_new(Pango.Underline.SINGLE))
    if f.get("strike"):
        al.insert(Pango.attr_strikethrough_new(True))
    lay.set_attributes(al)
    if width:
        lay.set_width(int(width * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.WORD_CHAR)
    lay.set_text(a.get("text", ""), -1)
    return lay


def paint(cr, a, vres):
    l, t, r, b = a["r"]
    c = [v / 255 for v in a.get("c1", (0, 0, 0))]
    cr.save()
    k = a["t"]
    if a.get("tr") or a.get("hl"):
        cr.set_operator(cairo.OPERATOR_MULTIPLY)
    cr.set_source_rgb(*c)
    if k in (LINE, FREE):
        cr.set_line_width(a.get("w", 1))
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        for n, (x, y) in enumerate(a["pts"]):
            (cr.line_to if n else cr.move_to)(x + .5, y + .5)
        cr.stroke()
    elif k == HOLLOW:
        w = min(a.get("w", 1), (r - l) / 2 or 1, (b - t) / 2 or 1)
        cr.set_line_width(w)
        cr.rectangle(l + w / 2, t + w / 2, r - l - w, b - t - w)
        cr.stroke()
    elif k == FILLED:
        cr.rectangle(l, t, r - l, b - t)
        cr.fill()
    elif k in WORDS:
        rot = a.get("rot", 0)
        if k == NOTE:
            cr.rectangle(l, t, r - l, b - t)
            cr.fill()
            cr.set_source_rgb(0, 0, 0)
            cr.set_line_width(max(1, vres / 96))
            cr.rectangle(l + .5, t + .5, r - l - 1, b - t - 1)
            cr.stroke()
            cr.set_source_rgb(*[v / 255 for v in a.get("c2", (0, 0, 0))])
        cr.rectangle(l, t, r - l, b - t)
        cr.clip()
        cr.translate(*{0: (l, t), 90: (r, t), 180: (r, b), 270: (l, b)}[rot])
        cr.rotate(math.radians(rot))
        W = r - l if rot in (0, 180) else b - t
        m = 3 * vres / 96 if k == NOTE else 0
        cr.move_to(m, m)
        PangoCairo.show_layout(cr, text_layout(cr, a, vres, W - 2 * m if k != STAMP else 0))
    elif k == IMAGE:
        s = a.get("_s")
        if s is None:
            s = a["_s"] = to_surface(im_of(a["dib"]))
        rot = a.get("rot", 0)
        cr.translate(*{0: (l, t), 90: (r, t), 180: (r, b), 270: (l, b)}[rot])
        cr.rotate(math.radians(rot))
        W, H = (r - l, b - t) if rot in (0, 180) else (b - t, r - l)
        cr.scale(W / s.get_width(), H / s.get_height())
        cr.set_source_surface(s, 0, 0)
        cr.paint()
    cr.restore()


def measure(a, vres, width=0):
    """Size of a text mark in the page's pixels."""
    cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))
    w, h = text_layout(cr, a, vres, width).get_pixel_size()
    return w + 1, h + 1


def blank(kind, w, h, dpi, comp=None):
    mode = {"bw": "1", "gray16": "L", "gray256": "L"}.get(kind, "RGB")
    im = Image.new(mode, (w, h), 1 if mode == "1" else 255 if mode == "L" else (255, 255, 255))
    if kind in ("color16", "color256"):
        im = im.quantize(2)
        im.putpalette([255] * 3 + [0] * 3 + [128] * (3 * (14 if kind == "color16" else 254)))
    return Page(im, dpi, comp, kind=kind)


def stamp_text(text):
    """%x is the date, %X the time, in the format of Regional Options."""
    return time.strftime(text) if "%" in text else text
