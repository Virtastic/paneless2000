"""Small RTF reader/writer for the PANELESS WordPad replica.

Covers what Windows 2000 WordPad itself writes and what it shows: font table, colour table,
\\fs sizes, bold/italic/underline/strike, colours, paragraph alignment and indents, WordPad
bullets (\\pn...\\pnlvlblt), tabs and tab stops. Pictures and embedded objects (\\pict, \\object) are kept
as the text they were read as and written back unchanged. Unknown destinations ({\\* ...}, \\info,
\\stylesheet, ...) are skipped; text inside unknown groups is kept.

Document model:
  Document.paras = [Para]
  Para:  align ('left'|'center'|'right'|'justify'), bullet (bool), li/fi/ri (twips), tabs (twips, ...), runs [(text, Fmt)]
  Pic:   the text of a run that is one picture or object: U+FFFC with its RTF group in .raw
  Fmt:   namedtuple(font, size_pt, bold, italic, underline, strike, color) (color = (r, g, b) or None)
"""
import re
from collections import namedtuple

Fmt = namedtuple("Fmt", "font size bold italic underline strike color")
DEFAULT_FMT = Fmt("Arial", 10.0, False, False, False, False, None)


class Pic(str):
    """One picture or object in the text."""
    def __new__(cls, raw):
        s = str.__new__(cls, "\ufffc")
        s.raw = raw
        return s


class Para:
    __slots__ = ("align", "bullet", "li", "fi", "ri", "tabs", "runs")

    def __init__(self, align="left", bullet=False, li=0, fi=0, ri=0, tabs=()):
        self.align, self.bullet, self.li, self.fi, self.ri, self.tabs = align, bullet, li, fi, ri, tuple(tabs)
        self.runs = []

    def text(self):
        return "".join(t for t, _ in self.runs if not isinstance(t, Pic))

    def add(self, text, fmt):
        if not text:
            return
        if self.runs and self.runs[-1][1] == fmt and not isinstance(text, Pic) and not isinstance(self.runs[-1][0], Pic):
            self.runs[-1] = (self.runs[-1][0] + text, fmt)
        else:
            self.runs.append((text, fmt))


class Document:
    def __init__(self):
        self.paras = [Para()]

    def plain_text(self):
        return "\n".join(p.text() for p in self.paras)


SKIP_DESTS = {
    "fonttbl", "colortbl", "stylesheet", "info", "pict", "object", "header", "footer", "headerl",
    "headerr", "footerl", "footerr", "headerf", "footerf", "footnote", "listtable", "listoverridetable",
    "rsidtbl", "generator", "themedata", "colorschememapping", "latentstyles", "datastore", "xmlnstbl",
    "fldinst", "pntext", "pntxtb", "pntxta", "filetbl", "revtbl", "mmathPr", "pgdsctbl", "bkmkstart",
    "bkmkend", "nonshppict", "wgrffmtfilter", "fchars", "lchars", "operator", "author", "title",
    "comment", "category", "keywords", "company", "doccomm", "userprops", "ftnsep", "ftnsepc",
    "aftnsep", "aftnsepc", "template", "protusertbl", "listtext",
}

CP1252 = "cp1252"


class _State:
    __slots__ = ("font", "size", "bold", "italic", "underline", "strike", "color", "skip", "uc",
                 "dest", "charset")

    def __init__(self):
        self.font, self.size = 0, 12.0  # RTF default \fs24
        self.bold = self.italic = self.underline = self.strike = False
        self.color = 0
        self.skip = False
        self.uc = 1
        self.dest = None
        self.charset = None

    def copy(self):
        s = _State()
        for k in self.__slots__:
            setattr(s, k, getattr(self, k))
        s.dest = None
        return s


_PICT = re.compile(r"\{\s*(?:\\\*)?\s*\\(shppict|pict|object|nonshppict)(?![a-z])")
_BRACE = re.compile(r"\\bin(\d+) ?|\\[^a-zA-Z]|[{}]", re.S)


def group_end(data, i):
    """Index just after the group that starts at data[i] == "{"."""
    depth = 0
    while True:
        m = _BRACE.search(data, i)
        if m is None:
            return len(data)
        i = m.end() + int(m.group(1) or 0)
        if m.group() == "{":
            depth += 1
        elif m.group() == "}":
            depth -= 1
            if depth <= 0:
                return i


def _tokens(data):
    i, n = 0, len(data)
    while i < n:
        c = data[i]
        if c == "{":
            m = _PICT.match(data, i)
            if m:
                j = group_end(data, i)
                if m.group(1) != "nonshppict":          # the same picture again, for older programs
                    yield ("pict", data[i:j].rstrip("\0"), None)
                i = j
                continue
            yield ("{", None, None); i += 1
        elif c == "}":
            yield ("}", None, None); i += 1
        elif c == "\\":
            i += 1
            if i >= n:
                break
            c = data[i]
            if c.isalpha():
                j = i
                while j < n and data[j].isalpha():
                    j += 1
                word = data[i:j]
                k = j
                if k < n and (data[k] == "-" or data[k].isdigit()):
                    k += 1
                    while k < n and data[k].isdigit():
                        k += 1
                    param = int(data[j:k])
                else:
                    param = None
                if k < n and data[k] == " ":
                    k += 1
                i = k
                yield ("cw", word, param)
            elif c == "'":
                hx = data[i + 1:i + 3]
                i += 3
                try:
                    yield ("hex", int(hx, 16), None)
                except ValueError:
                    pass
            else:
                i += 1
                yield ("sym", c, None)
        elif c in "\r\n":
            i += 1
        else:
            j = i
            while j < n and data[j] not in "{}\\\r\n":
                j += 1
            yield ("text", data[i:j], None)
            i = j


def parse(data, fragment=False):
    """fragment: the Clipboard's RTF; an empty last paragraph there is a line end that was copied."""
    if isinstance(data, bytes):
        data = data.decode("latin-1")
    doc = Document()
    fonts, font_charset, colors = {}, {}, []
    st = _State()
    stack = []
    para = doc.paras[0]
    pfmt = {"align": "left", "bullet": False, "li": 0, "fi": 0, "ri": 0, "tabs": ()}
    pending_hex = bytearray()
    font_entry = {"num": None, "name": "", "charset": None}
    color_cur = [0, 0, 0, False]
    uc_skip = 0
    star = False
    first_group = [True]
    deff = 0
    pntext_seen = [False]

    def cur_fmt():
        name = fonts.get(st.font, fonts.get(deff, "Arial"))
        col = colors[st.color] if 0 < st.color < len(colors) else None
        return Fmt(name, st.size, st.bold, st.italic, st.underline, st.strike, col)

    def flush_hex():
        if pending_hex:
            cs = font_charset.get(st.font)
            enc = {0: "cp1252", 161: "cp1253", 162: "cp1254", 177: "cp1255", 178: "cp1256", 186: "cp1257",
                   204: "cp1251", 238: "cp1250", 222: "cp874", 128: "cp932", 134: "gbk", 136: "big5",
                   129: "cp949", 2: "cp1252"}.get(cs, CP1252)
            try:
                s = pending_hex.decode(enc)
            except (UnicodeDecodeError, LookupError):
                s = pending_hex.decode("latin-1")
            pending_hex.clear()
            emit(s)

    def emit(text):
        nonlocal para
        if st.skip or not text:
            return
        if st.dest == "fonttbl":
            font_entry["name"] += text
            return
        if st.dest == "colortbl":
            for ch in text:
                if ch == ";":
                    colors.append(tuple(color_cur[:3]) if color_cur[3] else None)
                    color_cur[:] = [0, 0, 0, False]
            return
        if st.dest:
            return
        para.add(text, cur_fmt())

    def new_para():
        nonlocal para
        para.align, para.bullet = pfmt["align"], pfmt["bullet"] or pntext_seen[0]
        pntext_seen[0] = False
        para.li, para.fi, para.ri, para.tabs = pfmt["li"], pfmt["fi"], pfmt["ri"], pfmt["tabs"]
        para = Para()
        doc.paras.append(para)

    for kind, val, param in _tokens(data):
        if kind != "hex":
            flush_hex()
        if uc_skip and kind in ("text", "hex", "sym"):
            if kind == "text":
                take = min(uc_skip, len(val))
                val = val[take:]
                uc_skip -= take
                if not val:
                    continue
            else:
                uc_skip -= 1
                continue
        if kind == "{":
            stack.append(st)
            parent_dest = st.dest
            st = st.copy()
            if parent_dest in ("fonttbl",):
                st.dest = "fonttbl"
                font_entry.update(num=None, name="", charset=None)
            elif parent_dest:
                st.dest = parent_dest
            star = False
            continue
        if kind == "}":
            if st.dest == "fonttbl" and font_entry["num"] is not None:
                fonts[font_entry["num"]] = font_entry["name"].strip().rstrip(";").strip() or "Arial"
                font_charset[font_entry["num"]] = font_entry["charset"]
                font_entry["num"] = None
            if stack:
                st = stack.pop()
            continue
        if kind == "pict":
            if not st.skip and not st.dest:
                para.add(Pic(val), cur_fmt())
            continue
        if kind == "hex":
            if not st.skip:
                pending_hex.append(val)
            continue
        if kind == "text":
            emit(val)
            continue
        if kind == "sym":
            if val == "*":
                star = True
                continue
            if val in "{}\\":
                emit(val)
            elif val == "~":
                emit("\u00a0")
            elif val == "-":
                pass
            elif val == "_":
                emit("\u2011")
            elif val in "\n\r":
                if not st.skip and not st.dest:
                    new_para()
            continue
        # control word
        w, p = val, param
        if star:
            star = False
            if w not in ("pn",):
                st.skip = True
                continue
        if w in SKIP_DESTS:
            if w == "pntext":
                pntext_seen[0] = True
            if w == "fonttbl":
                st.dest = "fonttbl"
                font_entry.update(num=None, name="", charset=None)
            elif w == "colortbl":
                st.dest = "colortbl"
            else:
                st.skip = True
            continue
        if st.dest == "fonttbl":
            if w == "f":
                if font_entry["num"] is not None and font_entry["name"]:
                    fonts[font_entry["num"]] = font_entry["name"].strip().rstrip(";").strip()
                    font_charset[font_entry["num"]] = font_entry["charset"]
                font_entry.update(num=p, name="", charset=None)
            elif w == "fcharset":
                font_entry["charset"] = p
            continue
        if st.dest == "colortbl":
            if w in ("red", "green", "blue"):
                color_cur[("red", "green", "blue").index(w)] = p or 0
                color_cur[3] = True
            continue
        if w == "pn":
            st.dest = "pn"
            continue
        if st.dest == "pn":
            if w == "pnlvlblt":
                pfmt["bullet"] = True
            continue
        if w == "deff":
            deff = p or 0
        elif w == "f":
            st.font = p or 0
        elif w == "fs":
            st.size = (p or 24) / 2.0
        elif w == "b":
            st.bold = p != 0
        elif w == "i":
            st.italic = p != 0
        elif w == "ul":
            st.underline = p != 0
        elif w in ("ulnone",):
            st.underline = False
        elif w in ("uld", "uldb", "ulw", "ulth", "uldash"):
            st.underline = True
        elif w == "strike":
            st.strike = p != 0
        elif w == "cf":
            st.color = p or 0
        elif w == "plain":
            st.bold = st.italic = st.underline = st.strike = False
            st.size, st.color, st.font = 12.0, 0, deff
        elif w == "pard":
            pfmt.update(align="left", bullet=False, li=0, fi=0, ri=0, tabs=())
        elif w == "ql":
            pfmt["align"] = "left"
        elif w == "qc":
            pfmt["align"] = "center"
        elif w == "qr":
            pfmt["align"] = "right"
        elif w == "qj":
            pfmt["align"] = "justify"
        elif w == "li":
            pfmt["li"] = p or 0
        elif w == "fi":
            pfmt["fi"] = p or 0
        elif w == "ri":
            pfmt["ri"] = p or 0
        elif w == "tx":
            pfmt["tabs"] = tuple(sorted(set(pfmt["tabs"] + (p or 0,))))
        elif w in ("par", "line", "sect"):
            if not st.skip and not st.dest:
                new_para()
        elif w == "page":
            if not st.skip and not st.dest:
                new_para()
        elif w == "tab":
            emit("\t")
        elif w == "uc":
            st.uc = p if p is not None else 1
        elif w == "u":
            cp = p if p >= 0 else p + 65536
            emit(chr(cp))
            uc_skip = st.uc
        elif w == "bullet":
            emit("\u2022")
        elif w == "emdash":
            emit("\u2014")
        elif w == "endash":
            emit("\u2013")
        elif w == "lquote":
            emit("\u2018")
        elif w == "rquote":
            emit("\u2019")
        elif w == "ldblquote":
            emit("\u201c")
        elif w == "rdblquote":
            emit("\u201d")
        elif w == "emspace" or w == "enspace":
            emit(" ")
    flush_hex()
    # the last paragraph takes the current paragraph format
    para.align, para.bullet = pfmt["align"], pfmt["bullet"] or pntext_seen[0]
    para.li, para.fi, para.ri, para.tabs = pfmt["li"], pfmt["fi"], pfmt["ri"], pfmt["tabs"]
    # RTF from WordPad ends with \par: drop the trailing empty paragraph
    if len(doc.paras) > 1 and not doc.paras[-1].runs and not fragment:
        doc.paras.pop()
    return doc


# ------------------------------------------------------------------ writer

FAMILY = {"Times New Roman": "froman", "Courier New": "fmodern", "Arial": "fswiss", "Tahoma": "fswiss",
          "Verdana": "fswiss", "MS Sans Serif": "fswiss", "Symbol": "ftech", "Wingdings": "fnil"}


def _esc(text):
    out = []
    for ch in text:
        o = ord(ch)
        if ch in "\\{}":
            out.append("\\" + ch)
        elif ch == "\t":
            out.append("\\tab ")
        elif o < 0x80:
            out.append(ch)
        else:
            try:
                b = ch.encode("cp1252")
                out.append("\\'%02x" % b[0])
            except UnicodeEncodeError:
                s = o if o < 0x8000 else o - 0x10000
                if o > 0xFFFF:  # surrogate pair
                    hi = 0xD800 + ((o - 0x10000) >> 10)
                    lo = 0xDC00 + ((o - 0x10000) & 0x3FF)
                    out.append("\\u%d?\\u%d?" % (hi - 0x10000, lo - 0x10000))
                else:
                    out.append("\\u%d?" % s)
    return "".join(out)


def write(doc, fragment=False):
    """fragment: for the Clipboard, without a line end after the last paragraph."""
    fonts, colors = [], []
    for p in doc.paras:
        for _, f in p.runs:
            if f.font not in fonts:
                fonts.append(f.font)
            if f.color and f.color not in colors:
                colors.append(f.color)
    if not fonts:
        fonts.append(DEFAULT_FMT.font)
    any_bullet = any(p.bullet for p in doc.paras)
    sym = None
    if any_bullet:
        if "Symbol" not in fonts:
            fonts.append("Symbol")
        sym = fonts.index("Symbol")
    o = ["{\\rtf1\\ansi\\ansicpg1252\\deff0\\deflang1033{\\fonttbl"]
    for i, name in enumerate(fonts):
        cs = 2 if name == "Symbol" else 0
        o.append("{\\f%d\\%s\\fcharset%d %s;}" % (i, FAMILY.get(name, "fnil"), cs, name))
    o.append("}\n")
    if colors:
        o.append("{\\colortbl ;" + "".join("\\red%d\\green%d\\blue%d;" % c for c in colors) + "}\n")
    o.append("\\viewkind4\\uc1")
    prev = None
    cur = Fmt(None, None, False, False, False, False, None)
    for idx, p in enumerate(doc.paras):
        pf = (p.align, p.bullet, p.li, p.fi, p.ri, p.tabs)
        if pf != prev:
            s = "\\pard"
            if p.bullet:
                s += "{\\pntext\\f%d\\'b7\\tab}{\\*\\pn\\pnlvlblt\\pnf%d\\pnindent0{\\pntxtb\\'b7}}" % (sym, sym)
                li, fi = p.li or 720, p.fi or -720
            else:
                li, fi = p.li, p.fi
            if fi:
                s += "\\fi%d" % fi
            if li:
                s += "\\li%d" % li
            if p.ri:
                s += "\\ri%d" % p.ri
            s += {"left": "", "center": "\\qc", "right": "\\qr", "justify": "\\qj"}[p.align]
            s += "".join("\\tx%d" % t for t in p.tabs)
            o.append(s + " ")
            prev = pf
        elif p.bullet:
            o.append("{\\pntext\\f%d\\'b7\\tab}" % sym)
        runs = p.runs or [("", cur if cur.font else DEFAULT_FMT)]
        for text, f in runs:
            s = ""
            if f.font != cur.font:
                s += "\\f%d" % fonts.index(f.font)
            if f.color != cur.color:
                s += "\\cf%d" % (colors.index(f.color) + 1 if f.color else 0)
            if f.bold != cur.bold:
                s += "\\b" if f.bold else "\\b0"
            if f.italic != cur.italic:
                s += "\\i" if f.italic else "\\i0"
            if f.underline != cur.underline:
                s += "\\ul" if f.underline else "\\ulnone"
            if f.strike != cur.strike:
                s += "\\strike" if f.strike else "\\strike0"
            if f.size != cur.size:
                s += "\\fs%d" % round(f.size * 2)
            cur = f
            if s:
                o.append(s + " ")
            o.append(text.raw if isinstance(text, Pic) else _esc(text))
        if not fragment or idx < len(doc.paras) - 1:
            o.append("\\par\n")
    o.append("}\n\x00")
    return "".join(o).rstrip("\x00")
