# AutoCorrect: the lists LibreOffice uses while one types.  It offers no programming interface for them, only its own window; so the functions that window
# calls are called here by their names in LibreOffice's library.  If a later LibreOffice has other ones, Lists() fails and LibreOffice's window opens instead.
import ctypes
import os
import re
import zipfile
import xml.etree.ElementTree as ET

import uno
from com.sun.star.lang import Locale

from paneless_boxes import Box

BL = "{http://openoffice.org/2001/block-list}"
LANG = "N4o3tl10strong_intIt15LanguageTypeTagEE"
STR = "N3rtl8OUStringE"
_lib = []


def lib():
    if not _lib:
        path = os.path.join(os.path.dirname(os.path.realpath("/proc/self/exe")), "libmergedlo.so")
        L = ctypes.CDLL(path)
        S = ctypes.CDLL(os.path.join(os.path.dirname(path), "libuno_sal.so.3"))
        P, I = ctypes.c_void_p, ctypes.c_uint16
        for name, res, args in (("_ZN14SvxAutoCorrCfg3GetEv", P, []), ("_ZN14SvxAutoCorrect16GetLanguageList_E" + LANG, P, [P, I]),
                                ("_ZN14SvxAutoCorrect7PutTextERK%sS3_" % STR + LANG, ctypes.c_bool, [P, P, P, I]),
                                ("_ZN14SvxAutoCorrect19MakeCombinedChangesERSt6vectorI15SvxAutocorrWordSaIS1_EES4_" + LANG, ctypes.c_bool, [P, P, P, I]),
                                ("_ZN14SvxAutoCorrect18AddCplSttExceptionERK" + STR + LANG, ctypes.c_bool, [P, P, I]),
                                ("_ZN14SvxAutoCorrect21AddWordStartExceptionERK" + STR + LANG, ctypes.c_bool, [P, P, I]),
                                ("_ZN14SvxAutoCorrect20SaveCplSttExceptListE" + LANG, None, [P, I]),
                                ("_ZN14SvxAutoCorrect23SaveWordStartExceptListE" + LANG, None, [P, I]),
                                ("_ZN27SvxAutoCorrectLanguageLists19GetCplSttExceptListEv", P, [P]), ("_ZN27SvxAutoCorrectLanguageLists22GetWordStartExceptListEv", P, [P])):
            f = getattr(L, name)                                # not there: AttributeError
            f.restype, f.argtypes = res, args
        S.rtl_uString_newFromStr_WithLength.argtypes = [ctypes.POINTER(P), ctypes.c_char_p, ctypes.c_int32]
        S.rtl_uString_newFromStr_WithLength.restype = None
        S.rtl_uString_release.argtypes, S.rtl_uString_release.restype = [P], None
        _lib[:] = [L, S]
    return _lib


class Text:
    """a string of LibreOffice's own kind"""
    def __init__(self, t):
        self.p = ctypes.c_void_p()
        raw = t.encode("utf-16-le")
        lib()[1].rtl_uString_newFromStr_WithLength(ctypes.byref(self.p), raw, len(raw) // 2)

    def ref(self):
        return ctypes.addressof(self.p)

    def __del__(self):
        if self.p:
            lib()[1].rtl_uString_release(self.p)


def text_at(p):
    """what stands in a rtl_uString: a counter, the length, the signs"""
    n = ctypes.cast(p + 4, ctypes.POINTER(ctypes.c_int32))[0]
    return ctypes.string_at(p + 8, 2 * n).decode("utf-16-le", "replace")


class Entry(ctypes.Structure):                                  # SvxAutocorrWord
    _fields_ = [("short", ctypes.c_void_p), ("long", ctypes.c_void_p), ("plain", ctypes.c_bool)]


class Vector(ctypes.Structure):                                 # std::vector
    _fields_ = [("begin", ctypes.c_void_p), ("end", ctypes.c_void_p), ("room", ctypes.c_void_p)]


def number(s, loc):
    """Windows' number of a language"""
    return NUMBERS[(loc.Language, loc.Country)]


def known(loc):
    return (loc.Language, loc.Country) in NUMBERS


NUMBERS = {("en", "US"): 0x409, ("en", "GB"): 0x809, ("en", "AU"): 0xC09, ("en", "ZA"): 0x1C09, ("de", "DE"): 0x407, ("fr", "FR"): 0x40C, ("es", "ES"): 0xC0A, ("it", "IT"): 0x410,
           ("nl", "NL"): 0x413, ("pt", "PT"): 0x816, ("pt", "BR"): 0x416, ("el", "GR"): 0x408, ("sv", "SE"): 0x41D, ("da", "DK"): 0x406, ("fi", "FI"): 0x40B, ("pl", "PL"): 0x415,
           ("cs", "CZ"): 0x405, ("hu", "HU"): 0x40E, ("ru", "RU"): 0x419, ("tr", "TR"): 0x41F, ("de", "AT"): 0xC07, ("de", "CH"): 0x807, ("fr", "CA"): 0xC0C, ("en", "CA"): 0x1009}


class Lists:
    def __init__(self, s):
        self.s = s
        L = lib()[0]
        cfg = L._ZN14SvxAutoCorrCfg3GetEv()
        self.ac = ctypes.cast(cfg, ctypes.POINTER(ctypes.c_void_p))[0]     # its first member: the AutoCorrect object
        if not self.ac:
            raise RuntimeError("no AutoCorrect")

    def call(self, name, *a):
        return getattr(lib()[0], name)(self.ac, *a)

    # -- the pairs
    def file(self, loc):
        """the list in use: the user's own, or the one that came with LibreOffice"""
        subst = self.s.new("com.sun.star.util.PathSubstitution").substituteVariables
        for place in ("$(user)/autocorr", "$(inst)/share/autocorr"):
            for tag in (loc.Language + "-" + loc.Country, loc.Language):
                p = uno.fileUrlToSystemPath(subst("%s/acor_%s.dat" % (place, tag), True))
                if os.path.exists(p):
                    return p
        return None

    def pairs(self, loc):
        f = self.file(loc)
        out = {}
        if f:
            with zipfile.ZipFile(f) as z:
                if "DocumentList.xml" in z.namelist():
                    for b in ET.fromstring(z.read("DocumentList.xml")).iter(BL + "block"):
                        out[b.get(BL + "abbreviated-name")] = b.get(BL + "name")
        return out

    def change(self, new, gone, loc):
        """new: [(short, long)], gone: [short]; all in one step, as LibreOffice's window does it"""
        keep = []

        def vector(rows):
            a = (Entry * max(1, len(rows)))()
            for i, (x, y) in enumerate(rows):
                x, y = Text(x), Text(y)
                keep.extend((x, y))
                a[i].short, a[i].long, a[i].plain = x.p.value, y.p.value, True
            keep.append(a)
            at = ctypes.addressof(a)
            return Vector(at, at + len(rows) * ctypes.sizeof(Entry), at + len(rows) * ctypes.sizeof(Entry))
        v, w = vector(new), vector([(x, "") for x in gone])
        return self.call("_ZN14SvxAutoCorrect19MakeCombinedChangesERSt6vectorI15SvxAutocorrWordSaIS1_EES4_" + LANG, ctypes.addressof(v), ctypes.addressof(w), number(self.s, loc))

    def put(self, short, long, loc):
        a, b = Text(short), Text(long)
        return self.call("_ZN14SvxAutoCorrect7PutTextERK%sS3_" % STR + LANG, a.ref(), b.ref(), number(self.s, loc))

    # -- the exceptions: abbreviations ("first"), and words that begin with two capitals ("caps")
    NAMES = {"first": ("_ZN27SvxAutoCorrectLanguageLists19GetCplSttExceptListEv", "_ZN14SvxAutoCorrect18AddCplSttExceptionERK" + STR + LANG, "_ZN14SvxAutoCorrect20SaveCplSttExceptListE" + LANG),
             "caps": ("_ZN27SvxAutoCorrectLanguageLists22GetWordStartExceptListEv", "_ZN14SvxAutoCorrect21AddWordStartExceptionERK" + STR + LANG,
                      "_ZN14SvxAutoCorrect23SaveWordStartExceptListE" + LANG)}

    def words(self, which, loc):
        """LibreOffice's own list in memory: a sorted std::vector of strings"""
        L = lib()[0]
        lists = self.call("_ZN14SvxAutoCorrect16GetLanguageList_E" + LANG, number(self.s, loc))
        v = ctypes.cast(getattr(L, self.NAMES[which][0])(lists), ctypes.POINTER(Vector))[0]
        n = ((v.end or 0) - (v.begin or 0)) // 8
        if not 0 <= n < 100000:
            raise RuntimeError("no list of exceptions")
        return v, [ctypes.cast(v.begin, ctypes.POINTER(ctypes.c_void_p))[i] for i in range(n)]

    def exceptions(self, which, loc):
        return sorted((text_at(p) for p in self.words(which, loc)[1]), key=str.lower)

    def set_exceptions(self, which, want, loc):
        have = self.exceptions(which, loc)
        num = number(self.s, loc)
        for w in want:
            if w not in have:
                t = Text(w)
                self.call(self.NAMES[which][1], t.ref(), num)
        gone = set(have) - set(want)
        if gone:
            lists = self.call("_ZN14SvxAutoCorrect16GetLanguageList_E" + LANG, num)
            at = getattr(lib()[0], self.NAMES[which][0])(lists)
            v = ctypes.cast(at, ctypes.POINTER(Vector))[0]
            a = ctypes.cast(v.begin, ctypes.POINTER(ctypes.c_void_p))
            keep, n = [], ((v.end or 0) - (v.begin or 0)) // 8
            for i in range(n):
                if text_at(a[i]) in gone:
                    lib()[1].rtl_uString_release(a[i])
                else:
                    keep.append(a[i])
            for i, p in enumerate(keep):
                a[i] = p
            v.end = v.begin + 8 * len(keep)
            self.call(self.NAMES[which][2], num)


# ---- the box

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
FRACTIONS = {"1/2": "\u00bd", "1/4": "\u00bc", "3/4": "\u00be"}
COMMON, TYPED, LATER = "Common/AutoCorrect", "Writer/AutoFunction/Format/ByInput", "Writer/AutoFunction/Format/Option"
FLAGS = {"twocaps": (COMMON, "TwoCapitalsAtStart"), "sentence": (COMMON, "CapitalAtStartSentence"), "capslock": (COMMON, "CorrectAccidentalCapsLock"), "replace": (COMMON, "UseReplacementTable"),
         "auto.first": (COMMON + "/Exceptions", "CapitalAtStartSentence"), "auto.caps": (COMMON + "/Exceptions", "TwoCapitalsAtStart")}
WORDS = {"t_headings": (TYPED, "ReplaceStyle"), "t_borders": (TYPED, "ChangeToBorders"), "t_tables": (TYPED, "ChangeToTable"), "t_bullets": (TYPED + "/ApplyNumbering", "Enable"),
         "t_quotes": (COMMON, "ReplaceDoubleQuote"), "t_ordinals": (COMMON, "ChangeOrdinalNumber"), "t_symbols": (COMMON, "ChangeDash"), "t_bold": (COMMON, "ChangeUnderlineWeight"),
         "t_links": (COMMON, "SetInetAttribute"),
         "f_headings": (LATER, "ReplaceStyle"), "f_bullets": (LATER + "/ChangeToBullets", "Enable"), "f_ordinals": (LATER, "ChangeOrdinalNumber"), "f_symbols": (LATER, "ChangeDash"),
         "f_bold": (LATER, "ChangeUnderlineWeight"), "f_links": (LATER, "SetInetAttribute"), "tip": ("Writer/AutoFunction/Text", "ShowToolTip")}
GROUP = "mytexts"                                               # where a new AutoText entry goes


class AutoCorrect(Box):
    kind, page = "AutoCorrect", "AutoCorrect"

    def values(self):
        from paneless_spell import name_of
        s, word = self.s, self.app == "word"
        self.lists, self.loc = Lists(s), self.language()
        v = {k: bool(s.get(*x)) for k, x in dict(FLAGS, **(WORDS if word else {})).items()}
        auto = {k: v.pop("auto." + k) for k in ("first", "caps")}
        pairs = self.lists.pairs(self.loc)
        v["days"] = all(pairs.get(d.lower()) == d for d in DAYS)
        out = {"values": v, "name": name_of(s, self.loc), "first": self.lists.exceptions("first", self.loc), "caps": self.lists.exceptions("caps", self.loc), "auto": auto}
        hidden = {d.lower() for d in DAYS if pairs.get(d.lower()) == d}
        if word:
            v["t_fractions"] = all(pairs.get(k) == x for k, x in FRACTIONS.items())
            v["t_numbers"] = v["t_bullets"]                     # one setting for both in LibreOffice
            v["f_styles"] = not s.get(LATER, "ReplaceUserStyle")
            v["entry"] = ""
            out["texts"] = [[t, g + "&" + n] for t, g, n in self.texts()]
            out["selected"] = self.chosen()
            out["page"] = self.page
            hidden |= {k for k, x in FRACTIONS.items() if pairs.get(k) == x}
        self.before = {k: x for k, x in pairs.items() if x is not None}
        self.real = {}                                          # ".*(c)": LibreOffice's sign for "also in the middle of a word"
        for k in self.before:
            t = re.sub(r"^\.\*|\.\*$", "", k)
            self.real[t if t and t not in self.before and t not in self.real else k] = k
        out["pairs"] = [[t, self.before[k]] for t, k in self.real.items() if k not in hidden]
        return out

    def language(self):
        """the language of the text at the cursor, if LibreOffice keeps a list for it that can be reached"""
        loc = None
        try:
            if self.app == "word":
                loc = self.s.ctrl.ViewCursor.CharLocale
            else:
                loc = self.doc.CharLocale if self.app == "excel" else self.doc.StyleFamilies.getByName("graphics").getByName("standard").CharLocale
        except Exception:
            pass
        if loc is None or not known(loc):
            loc = Locale("en", "US", "")
        return loc

    # -- AutoText
    def box(self):
        return self.s.new("com.sun.star.text.AutoTextContainer")

    def texts(self):
        c, out = self.box(), []
        for g in c.ElementNames:
            grp = c.getByName(g)
            out += [(t, g, n) for n, t in zip(grp.ElementNames, grp.Titles)]
        return sorted(out, key=lambda x: x[0].lower())

    def chosen(self):
        try:
            return self.s.ctrl.ViewCursor.String.strip()
        except Exception:
            return ""

    def asked(self, m):
        g, _, n = m["text"].partition("&")
        try:
            return {"text": self.box().getByName(g).getByName(n).String[:2000]}
        except Exception:
            return {"text": ""}

    # -- OK
    def done(self, v):
        s = self.s
        for k, x in dict(FLAGS, **(WORDS if self.app == "word" else {})).items():
            if k in v:
                s.put(x[0], x[1], v[k])
        if "t_quotes" in v:
            s.put(COMMON, "ReplaceSingleQuote", v["t_quotes"])
        if "f_styles" in v:
            s.put(LATER, "ReplaceUserStyle", not v["f_styles"])
        for k in ("first", "caps"):
            s.put(FLAGS["auto." + k][0], FLAGS["auto." + k][1], v["auto"][k])
            if v[k] is not None:
                self.lists.set_exceptions(k, v[k], self.loc)
        new, gone = {self.real.get(k, k): x for k, x in v["new"].items()}, {self.real.get(k, k) for k in v["gone"]}
        extra = {d.lower(): d for d in DAYS} if v["days"] != self.has_all({d.lower(): d for d in DAYS}) else {}
        self.turn(extra, v["days"], new, gone)
        if "t_fractions" in v and v["t_fractions"] != self.has_all(FRACTIONS):
            self.turn(FRACTIONS, v["t_fractions"], new, gone)
        new = [(k, x) for k, x in new.items() if self.before.get(k) != x]
        gone = [k for k in gone if k in self.before]
        if new or gone:
            self.lists.change(new, gone, self.loc)
        if self.app == "word":
            self.do_texts(v)

    def has_all(self, pairs):
        return all(self.before.get(k) == x for k, x in pairs.items())

    @staticmethod
    def turn(pairs, on, new, gone):
        for k, x in pairs.items():
            if on:
                new.setdefault(k, x)
                gone.discard(k)
            else:
                gone.add(k)

    def do_texts(self, v):
        c = self.box()
        for x in v["texts_gone"]:
            g, _, n = x.partition("&")
            c.getByName(g).removeByName(n)
        if v["texts_new"]:
            g = next((x for x in c.ElementNames if x.partition("*")[0] == GROUP), None)
            grp = c.getByName(g) if g else c.insertNewByName(GROUP)
            for t in v["texts_new"]:
                n = short_name(t, grp.ElementNames)
                grp.insertNewByName(n, t, self.s.ctrl.ViewCursor)
        c.store() if hasattr(c, "store") else None
        if v.get("insert"):
            t = v["insert"]
            hit = next(((g, n) for x, g, n in self.texts() if x == t), None)
            if hit:
                self.step("AutoText", c.getByName(hit[0]).getByName(hit[1]).applyTo, self.s.ctrl.ViewCursor)


class AutoText(AutoCorrect):
    """Insert > AutoText > AutoText...: the same box, with this page in front"""
    page = "AutoText"


def short_name(t, there):
    """the letters LibreOffice files an entry under"""
    n = "".join(w[0] for w in re.findall(r"\w+", t))[:4] or "AT"
    out, i = n, 0
    while out in there:
        i += 1
        out = n + str(i)
    return out
