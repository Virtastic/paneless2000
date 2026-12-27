#!/usr/bin/env python3
"""Writes the guide as Markdown pages into docs/ (one page per section), from the same content.py as GUIDE.html. GitHub shows these directly;
an .html file it only shows as source. docs/README.md (the contents page), features.md, developing.md and changelog.md are not written here,
except the list between the two "pages" marks in docs/README.md."""
import re, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import content as C

DOCS = HERE.parent.parent / "docs"
KIND = {"stop": "CAUTION", "care": "WARNING", "note": "NOTE"}
MARK = re.compile(r"(`[^`]+`)|\]\(#([\w-]+)\)|<")

where = {}                                                       # id of a heading -> page
def ids(blocks, page):
    for b in blocks:
        if b[0] == "h3" and b[2]: where[b[2]] = page
        elif b[0] == "check": where["check-" + b[1][1:]] = page
        elif b[0] in ("box", "more"): ids(b[-1], page)
ids(C.INTRO, "README")
for _, sid, _, _, bl in C.SECTIONS:
    where[sid] = sid; ids(bl, sid)
here = None

def inl(t):
    def f(m):
        if m.group(1): return m.group(1)
        if m.group(2):
            i = m.group(2); p = where[i]                         # KeyError = a link to nowhere: stop
            return "](%s%s)" % ("" if p == here else p + ".md", "" if i == p else "#" + i)
        return "&lt;"
    return MARK.sub(f, t)

def pad(s, by): return "\n".join(by + l if l else l for l in s.split("\n"))

def md(blocks, level=2):
    out = []
    for b in blocks:
        k = b[0]
        if k == "h3": out.append(('<a id="%s"></a>\n\n' % b[2] if b[2] else "") + "#" * level + " " + inl(b[1]))
        elif k == "p": out.append(inl(b[1]))
        elif k == "ul": out.append("\n".join("- " + inl(x) for x in b[1]))
        elif k == "ol": out.append("\n".join("%d. %s" % (i, inl(x)) for i, x in enumerate(b[1], 1)))
        elif k == "steps": out.append("\n".join("%d. %s" % (i, inl(x)) for i, x in enumerate(b[2], 1)))
        elif k == "cmd": out.append("```bash\n%s\n```" % b[1] + ("\n\n*%s*" % inl(b[2]) if b[2] else ""))
        elif k == "out": out.append("Example:\n\n```text\n%s\n```" % b[1] + ("\n\n*%s*" % inl(b[2]) if b[2] else ""))
        elif k == "box": out.append(pad("[!%s]\n**%s**\n\n%s" % (KIND[b[1]], inl(b[2]), md(b[3], level + 1)), "> ").replace("\n\n", "\n>\n"))
        elif k == "rows": out.append("| | |\n|---|---|\n" + "\n".join("| **%s** | %s |" % (inl(a).replace("|", "\\|"), inl(c).replace("|", "\\|")) for a, c in b[1]))
        elif k == "fig":
            shutil.copy(HERE / "img" / b[1], DOCS / "img" / b[1])
            out.append('<img src="img/%s" width="600" alt="%s">\n\n*%s*' % (b[1], b[2].replace('"', "&quot;"), inl(b[3])))
        elif k == "more": out.append("<details>\n<summary><b>%s</b></summary>\n\n%s\n\n</details>" % (re.sub(r"[*`]", "", b[1]), md(b[2], level + 1)))
        elif k == "check":
            parts = ['<a id="check-%s"></a>\n\n%s Check %s: %s' % (b[1][1:], "#" * (level + 1), b[1][1:], inl(b[2]))]
            for name, x in (("Do", b[3]), ("You should get", b[4]), ("If not", b[5]), ("Undo", b[6])):
                if x: parts.append("**%s**\n\n%s" % (name, md(x, level + 2)))
            out.append("\n\n".join(parts))
        else: raise ValueError(k)
    return "\n\n".join(out)

# the file on the Releases page has another name than the owner's own copy, comes in two parts and has one list of checksums
FILES = [("`%s.sha256` (its checksum)" % C.ISO, "`SHA256SUMS` (the checksums)"), ("`%s` (about 2.8 GB)" % C.ISO, "`paneless2000-amd64.iso` (about 2.8 GB), [joined from its two parts](../README.md#download)"),
         ("sha256sum -c %s.sha256" % C.ISO, "sha256sum -c --ignore-missing SHA256SUMS"), ("shasum -a 256 -c %s.sha256" % C.ISO, "shasum -a 256 -c --ignore-missing SHA256SUMS"),
         ("Get-Content .\\%s.sha256" % C.ISO, "Get-Content .\\SHA256SUMS"), (C.ISO, "paneless2000-amd64.iso"), ("~/Downloads/xubuntu-iso", "~/Downloads")]
def names(t):
    for a, b in FILES: t = t.replace(a, b)
    return t

(DOCS / "img").mkdir(parents=True, exist_ok=True)
S = C.SECTIONS
for i, (num, sid, nav, title, bl) in enumerate(S):
    here = sid
    steps = ["[All pages](README.md)"]
    if i: steps.insert(0, "[← %s](%s.md)" % (S[i - 1][3], S[i - 1][1]))
    if i + 1 < len(S): steps.append("[%s →](%s.md)" % (S[i + 1][3], S[i + 1][1]))
    foot = "\n\n---\n\n" + " · ".join(steps) + "\n"
    top = "<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->\n\n"
    (DOCS / (sid + ".md")).write_text(top + "# %s. %s\n\n%s%s" % (num, title, names(md(bl)), foot), encoding="utf-8")
print("%d pages in docs/" % len(S))
