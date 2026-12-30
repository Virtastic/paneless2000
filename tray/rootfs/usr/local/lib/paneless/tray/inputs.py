"""PANELESS: the input locales of a user: which language with which keyboard layout or input method (IME), as Windows 2000 names them.

The list is kept in ~/.config/paneless/inputlocales, one "locale:layout" a line, the default one first. It is written when the owner changes
the list in Regional Options or Keyboard Properties; before that (no file) the list is what the keyboard settings say, as ever.
The layouts themselves stay where they were: channel keyboard-layout, one XKB group for each input locale. Used by langicon.py, ime.py and
the two control panel sheets; no toolkit in here."""
import os
import re

DIR = "/usr/share/paneless/input"
PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "paneless", "inputlocales")
KEYS = PATH + ".keys"
MAXGROUPS = 4                                           # XKB knows no more
_tables = {}


def _table(name):
    if name not in _tables:
        rows = {}
        try:
            with open(os.path.join(DIR, name + ".tsv"), encoding="utf-8") as f:
                for line in f:
                    p = line.rstrip("\n").split("\t")
                    if len(p) > 2 and not line.startswith("#"):
                        rows[p[0]] = p[1:]
        except OSError:
            pass
        _tables[name] = rows
    return _tables[name]


def locales():
    """{'00000411': (letters, language group, name, [its layouts])}"""
    return {k: (r[0], r[1], r[2], r[3].split()) for k, r in _table("locales").items()}


def layouts():
    """{'00000407': (name, 'de'), 'e0010411': (name, '@mozc')}"""
    return {k: (r[0], r[1]) for k, r in _table("layouts").items()}


def split(work):
    m = re.match(r"([\w-]+)(?:\(([\w-]+)\))?\Z", work)
    return (m[1], m[2] or "") if m else ("us", "")


# An entry is (locale, layout). A keyboard Windows 2000 did not have (chosen here before) has no locale: ('', 'at(nodeadkeys)').
def engine(e):
    """The input method behind the entry, or None for a plain keyboard."""
    w = layouts().get(e[1], ("", ""))[1]
    return w[1:] if w.startswith("@") else None


def keyboard(e):
    """(XKB layout, variant) for the entry"""
    eng = engine(e)
    if eng:
        return ("kr", "kr104") if eng == "hangul" else ("us", "")       # right Alt and right Ctrl are the Han/Eng and Hanja keys
    return split(layouts()[e[1]][1] if e[1] in layouts() else e[1])


def entry_of(layout, variant=""):
    """The Windows 2000 entry for an XKB layout: the locale that has it as its own usual one."""
    work = "%s(%s)" % (layout, variant) if variant else layout
    if work == "us":
        return "00000409", "00000409"
    ids = [k for k, (_n, w) in layouts().items() if w == work]
    for k in sorted(ids):
        if k in locales() and k in locales()[k][3]:
            return k, k
    for k in sorted(ids):
        for loc, r in sorted(locales().items()):
            if k in r[3] and k[4:] == loc[4:]:
                return loc, k
    for k in sorted(ids):
        if "0000" + k[4:] in locales():
            return "0000" + k[4:], k
    return "", work


def plan(entries):
    """The XKB groups for the entries and which group each one uses: ([(layout, variant)], [group]); None when they need too many.
    Entries with the same keyboard share its group: the X server drops a group that says the same as the one before."""
    want = [("us", "") if keyboard(e) == ("kr", "") else keyboard(e) for e in entries]      # these two say the same
    groups = sorted(dict.fromkeys(want), key=lambda g: g == ("kr", "kr104"))    # last: before "us" its two keys would count for both
    return (groups, [groups.index(k) for k in want]) if len(groups) <= MAXGROUPS else None


def load(current):
    """(entries, kept): the list; kept is False when it only follows from CURRENT, the XKB groups in use [(layout, variant)]."""
    try:
        with open(PATH, encoding="utf-8") as f:
            out = [tuple(x.strip().split(":", 1)) for x in f if ":" in x]
        out = [e for e in out if (not e[0] and re.match(r"[\w-]+(\([\w-]+\))?\Z", e[1])) or (e[0] in locales() and e[1] in layouts())]
        p = plan(out) if out else None
        if p and p[0] == list(current):                 # else the layouts were changed elsewhere, and those count
            return out, True
    except OSError:
        pass
    return [entry_of(*c) for c in current] or [entry_of("us")], False


def save(entries):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines("%s:%s\n" % e for e in entries)
    os.replace(tmp, PATH)


def has_ime():
    """Cheap: does this user's list hold an input method? (the ids of input methods begin with e)"""
    try:
        with open(PATH, encoding="utf-8") as f:
            return any(re.match(r"\w{8}:e", x) for x in f)
    except OSError:
        return False


# ---------------------------------------------------------------- key sequences
# "switch" = alt, ctrl or none; "00000411:e0010411" = ctrl+1, alt+grave ... (Shift goes without saying); the rest: IME_KEYS
IME_KEYS = {"cht.onoff": (2306, "ctrl+space"), "cht.shape": (2308, "shift+space"), "cht.symbol": (2310, "ctrl+period"),
            "chs.onoff": (2312, "ctrl+space"), "chs.shape": (2314, "shift+space"), "chs.symbol": (2316, "ctrl+period")}


def load_keys():
    d = {k: v for k, (_s, v) in IME_KEYS.items()}
    try:
        with open(KEYS, encoding="utf-8") as f:
            for line in f:
                k, eq, v = line.strip().partition("=")
                if eq:
                    d[k] = v
    except OSError:
        pass
    return d


def save_keys(d):
    os.makedirs(os.path.dirname(KEYS), exist_ok=True)
    with open(KEYS + ".tmp", "w", encoding="utf-8") as f:
        f.writelines("%s=%s\n" % kv for kv in sorted(d.items()) if IME_KEYS.get(kv[0], ("", ""))[1] != kv[1])
    os.replace(KEYS + ".tmp", KEYS)


def family(e):
    """cht, chs, jp, ko or '' : whose key sequences and status bar the entry has"""
    return {"mozc": "jp", "hangul": "ko", "mspy": "chs", "quanpin": "chs", "shuangpin": "chs", "zhengma": "chs"}.get(engine(e)) or (
        "cht" if engine(e) else "")
