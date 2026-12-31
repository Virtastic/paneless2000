# PANELESS office/: one style "Normal" in Word (release 25).
# Up to release 24 Normal.ott had a paragraph style "Normal" of its own upon LibreOffice's default style ("Standard"). Word's file formats know the default style itself
# as Normal, so ours had to give way at every save and came back as "Normal1". Now the default style is shown as Normal (sw.mo) and new documents have no second one.
# This part takes the second one out of documents and templates that were written before: without a mark of a change, without an undo step, without a changed look.
import re
import sys
import uno

NAMES = ("Normal", "Normal1")
SKIP = {"FollowStyle", "LinkStyle", "ParentStyle", "DisplayName", "Name", "Hidden", "IsPhysical", "IsAutoUpdate", "ParaStyleConditions", "ParaInteropGrabBag", "StyleInteropGrabBag", "Rsid"}


def direct(st):
    """{property: value} of what a style says itself"""
    info = [p for p in st.getPropertySetInfo().getProperties() if p.Name not in SKIP and not p.Attributes & 16]                     # 16: read-only
    names = [p.Name for p in info]
    return {n: st.getPropertyValue(n) for n, s in zip(names, st.getPropertyStates(tuple(names))) if s.value == "DIRECT_VALUE"}


def used(doc, st):
    """how many paragraphs have this style, everywhere in the document (isInUse() counts what is based on it, too)"""
    d = doc.createSearchDescriptor()
    d.SearchStyles, d.SearchString = True, st.DisplayName
    return doc.findAll(d).getCount()


def follows(doc, styles, name):
    """Normal.ott also named it as the style that follows its headings; no style that a user made is that. LibreOffice writes this into an .rtf, but does not read it"""
    if any(styles.getByName("Heading %d" % i).FollowStyle == name for i in (1, 2, 3)):
        return True
    if not any(p.Name == "FilterName" and "Rich Text" in str(p.Value) for p in doc.getArgs()) or not doc.getURL().startswith("file:"):
        return False
    with open(uno.fileUrlToSystemPath(doc.getURL()), "rb") as f:
        head = f.read(1 << 20).decode("latin-1")
    number = re.search(r"\{\\s(\d+)\\[^{};]* %s;\}" % name, head)
    return bool(number and re.search(r"\{\\s\d+\\[^{};]*\\snext%s\\[^{};]* heading [123];\}" % number[1], head))


def ours(doc, styles, name):
    """what it says beside the default style, or None: a style of the user's own, or there is text in the default style that must not change its look"""
    st, plain = styles.getByName(name), styles.getByName("Standard")
    if not st.isUserDefined() or st.ParentStyle != "Standard" or st.FollowStyle != name or not follows(doc, styles, name):
        return None
    more = {n: v for n, v in direct(st).items() if v != plain.getPropertyValue(n)}
    return more if not more or not used(doc, plain) else None


def merge(styles, name, more):
    """what the user changed in Normal goes to the default style; what is based on that keeps its look"""
    plain = styles.getByName("Standard")
    before = {n: plain.getPropertyValue(n) for n in more}
    done = []
    try:
        for n in styles.getElementNames() if more else ():
            st = styles.getByName(n)
            if n in ("Standard", name) or not st.IsPhysical or st.ParentStyle != "Standard":
                continue
            for p, s in zip(more, st.getPropertyStates(tuple(more))):
                if s.value != "DIRECT_VALUE":
                    done.append((st, p))
                    st.setPropertyValue(p, before[p])
        for p, v in more.items():
            done.append((plain, p))
            plain.setPropertyValue(p, v)
    except Exception:
        for st, p in done[::-1]:                    # as it was
            st.setPropertyValue(p, before[p]) if st is plain else st.setPropertyToDefault(p)
        raise
    for n in styles.getElementNames():              # Enter behind a heading: Normal again
        st = styles.getByName(n)
        if n != name and st.FollowStyle == name:
            st.FollowStyle = "Standard"
    styles.removeByName(name)                       # its paragraphs, and the styles based on it, go to the style below it


def tidy(doc):
    try:
        styles = doc.getStyleFamilies().getByName("ParagraphStyles")
        for name in NAMES:
            if not styles.hasByName(name):
                continue
            more = ours(doc, styles, name)
            if more is None:
                continue
            changed, undo = doc.isModified(), doc.getUndoManager()
            undo.lock()
            try:
                merge(styles, name, more)
            finally:
                undo.unlock()
                if not changed and doc.isModified():
                    doc.setModified(False)
    except Exception as e:                          # the document stays as it is
        print("paneless normal:", type(e).__name__, e, file=sys.stderr)
